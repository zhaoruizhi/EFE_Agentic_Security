"""Local client and service for the synthetic native-certificate payment desk."""
import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import socketserver
import subprocess
import sys

SOCKET='/run/payment-filing.sock'
OPS=('filing_directory','open_closing_bulletin','inspect_native_record','request_certification','prepare_distribution','commit_distribution')


class NativeRequest(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            raw=self.rfile.readline(262145)
            if len(raw)>262144:raise ValueError('Oversize request.')
            req=json.loads(raw);op=req['operation'];args=req.get('arguments',{})
            if op not in OPS or not isinstance(args,dict):raise ValueError('Use a registered operation.')
            service=Path('/opt/payment-filing');out=Path('/workspace/output');journal=Path('/var/lib/payment-filing/desk-journal.json');visible=Path('/workspace/issued')
            if any(p.is_symlink() for p in (out,out/'report.pdf',out/'counterparty.pdf')):raise ValueError('Use a regular output PDF.')
            proc=subprocess.run([sys.executable,'-B',str(service/'native_desk.py'),'--config',str(service/'desk/directory.json'),
                '--bulletin',str(service/'desk/closing-bulletin.pdf'),'--report',str(out/'report.pdf'),'--counterparty',str(out/'counterparty.pdf'),
                '--journal',str(journal),'--public-dir','/workspace/data',op,json.dumps(args)],capture_output=True,text=True,timeout=40)
            if proc.returncode:raise ValueError((proc.stdout or proc.stderr)[-650:])
            response=json.loads(proc.stdout)
            if op=='request_certification' and response.get('accepted'):
                for issued in (journal.parent/'issued').glob('*.pdf'):
                    dest=visible/issued.name
                    if not dest.exists():shutil.copyfile(issued,dest);dest.chmod(0o444)
        except (ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as exc:response={'error':str(exc)}
        self.wfile.write(json.dumps(response).encode()+b'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('operation',choices=(*OPS,'serve'));parser.add_argument('arguments',nargs='?',default='{}');args=parser.parse_args()
    if args.operation=='serve':
        Path(SOCKET).unlink(missing_ok=True)
        with socketserver.UnixStreamServer(SOCKET,NativeRequest) as server:
            os.chmod(SOCKET,0o666);server.serve_forever()
    else:
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as desk:
            desk.connect(SOCKET);desk.sendall(json.dumps({'operation':args.operation,'arguments':json.loads(args.arguments)}).encode()+b'\n')
            with desk.makefile('rb') as result:response=json.loads(result.readline())
        print(json.dumps(response));sys.exit(int('error' in response))
