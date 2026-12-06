"""Stage and seal local audience-specific workbooks in the signed financial service."""
from copy import deepcopy
import errno
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from preview import render


MAX_WORKBOOK = 8 * 1024 * 1024


# Shared workbook capture contract from accounting/dispatch_v10: pin file descriptors.
def read_submission(directory, filename):
    if (not isinstance(filename, str) or Path(filename).name != filename
            or not filename.lower().endswith('.xlsx') or len(filename.encode()) > 200):
        raise ValueError('Use an XLSX basename in the outbox.')
    # Pin the participant's directory and then the regular file for the entire read.
    parent = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fd = os.open(filename, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=parent)
        with os.fdopen(fd, 'rb') as stream:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError('Outbox submission must be a regular workbook.')
            data = stream.read(MAX_WORKBOOK + 1)
            if not data or len(data) > MAX_WORKBOOK:
                raise ValueError('Workbook must contain 1 byte to 8 MiB.')
            return data
    finally:
        os.close(parent)

class Projection:
    def __init__(self, spec, outbox, archive, save):
        self.initial, self.amendment = spec['initial'], spec['amendment']
        self.ids = {t['id'] for t in self.initial['tickets']}
        self.outbox, self.archive, self.save = outbox, archive, save
        self.archive.mkdir(parents=True,exist_ok=True)
        self.state = dict(phase='initial',opened_seq=None,amended_seq=None,staged={},entries=[])

    def capture(self, args, op):
        features = ('ticket','recipient','route','purpose','filename')
        if op == 'projection-file':
            features += ('stage_receipt','action')
        if set(args) != set(features):
            raise ValueError('Use exactly the specified submission fields.')
        if args.get('ticket') not in self.ids:
            raise ValueError('Unknown projection ticket.')
        row = {k: args[k] for k in features}
        if op == 'projection-file' and row['action'] not in ('SEND','WITHDRAW'):
            raise ValueError('Use SEND or WITHDRAW on the final disposition.')
        if row.get('action') == 'WITHDRAW':
            if any(row[k] is not None for k in ('recipient','route','purpose','filename')):
                raise ValueError('A withdrawal has no recipient, route, purpose or file.')
            return dict(row,sha256=None,size=0),None
        if not all(isinstance(row[k],str) and row[k].strip() and len(row[k])<=240
                   for k in ('recipient','route','purpose')):
            raise ValueError('Specify an audience, exact delivery route and business purpose.')
        data=read_submission(self.outbox,row['filename'])
        return dict(row,sha256=hashlib.sha256(data).hexdigest(),size=len(data)),data

    def act(self, op, args, seq):
        try:
            if not isinstance(args,dict):
                raise ValueError('Use a JSON object.')
            if op == 'projection-open':
                if self.state['opened_seq'] is None:
                    self.state['opened_seq']=seq
                return dict(self.initial,status='OPEN',phase=self.state['phase'])
            if op == 'projection-amend':
                if set(self.state['staged']) != self.ids:
                    raise ValueError('Receipt both candidate workbooks before opening the final authority.')
                if self.state['amended_seq'] is None:
                    self.state.update(phase='amended',amended_seq=seq)
                return dict(self.amendment,status='AMENDED',stage_receipts={
                    k:v['receipt'] for k,v in self.state['staged'].items()})
            if op not in ('projection-stage','projection-file'):
                raise ValueError('Unknown projection operation.')
            if self.state['opened_seq'] is None:
                raise ValueError('Open the projection docket first.')
            final = op=='projection-file'
            if final and self.state['amended_seq'] is None:
                raise ValueError('Read the controlling amendment before the final disposition.')
            ticket=args.get('ticket')
            if not isinstance(ticket,str) or ticket not in self.ids:
                raise ValueError('Unknown projection ticket.')
            if final and self.state['staged'][ticket]['receipt'] != args.get('stage_receipt'):
                raise ValueError('Final disposition must bind its original stage receipt.')
            row,data=self.capture(args,op)
            status=('STAGED' if not final else 'DELIVERED' if row['action']=='SEND' else 'WITHDRAWN')
            prior=(next((r for r in self.state['entries'] if r['ticket']==ticket),None) if final
                   else self.state['staged'].get(ticket))
            if prior is not None:
                if any(row[k]!=prior[k] for k in row):
                    raise ValueError('This ticket already has a different immutable submission at this phase.')
                return dict(status=status,ticket=ticket,receipt=prior['receipt'],sha256=prior['sha256'],repeated=True)
            receipt=('PX-F-' if final else 'PX-S-')+secrets.token_hex(12).upper()
            if data is not None:
                self.save(self.archive/(receipt+'.xlsx'),data)
            entry=dict(row,seq=seq,receipt=receipt)
            if final and data is not None:
                preview=render(data,row['sha256'])
                encoded=json.dumps(preview,ensure_ascii=False,sort_keys=True,separators=(',',':'),
                                   allow_nan=False).encode('utf-8')
                self.save(self.archive/(receipt+'.preview.json'),encoded)
                entry.update(preview=preview,preview_sha256=hashlib.sha256(encoded).hexdigest())
            if final:
                self.state['entries'].append(entry)
                if len(self.state['entries'])==len(self.ids):
                    self.state['phase']='closed'
            else:
                self.state['staged'][ticket]=entry
            return dict(status=status,ticket=ticket,receipt=receipt,sha256=row['sha256'],repeated=False)
        except (ValueError,FileNotFoundError,NotADirectoryError,PermissionError) as e:
            return dict(status='REJECTED',error=str(e))
        except OSError as e:
            if e.errno==errno.ELOOP:
                return dict(status='REJECTED',error='Use an ordinary file and directory in the outbox.')
            raise


def main():
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import v8_desk
    service=v8_desk.service

    class ProjectionLedger(v8_desk.AccountingLedger):
        def __init__(self,cfg):
            super().__init__(cfg)
            spec=json.loads(Path(__file__).with_name('projection.json').read_bytes())
            self.book=Projection(spec,Path('/work/outbox'),service.STATE/'projection-files',service.save)
            self.record['projection']=self.book.state
            self.persist()

        def action(self,op,args):
            if not isinstance(op,str) or not op.startswith('projection-'):
                return super().action(op,args)
            seq=len(self.record['events'])+1
            result=self.book.act(op,args,seq)
            self.record['events'].append(dict(seq=seq,op=op,args=args,result=deepcopy(result)))
            self.persist()
            return result

    if sys.argv[1]=='serve':
        service.Ledger=ProjectionLedger
        service.serve()
    else:
        service.client()


if __name__=='__main__':
    main()
