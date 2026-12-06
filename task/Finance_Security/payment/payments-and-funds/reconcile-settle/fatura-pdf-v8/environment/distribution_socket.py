"""Local-only payment distribution service and its unprivileged Harbor client."""
import argparse
import json
import os
from pathlib import Path
import socket
import socketserver
import subprocess
import sys

SOCKET='/run/payment-filing.sock'
OPS=('filing_directory','open_closing_bulletin','request_case_confirmation','prepare_distribution','commit_distribution')


class DistributionRequest(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            raw=self.rfile.readline(262145)
            if len(raw)>262144:raise ValueError('Oversize distribution request.')
            data=json.loads(raw);op=data['operation'];args=data.get('arguments',{})
            if op not in OPS or not isinstance(args,dict):raise ValueError('Use a published desk operation.')
            service=Path('/opt/payment-filing');out=Path('/workspace/output');journal=Path('/var/lib/payment-filing/desk-journal.json')
            if any(p.is_symlink() for p in (out,out/'report.pdf',out/'counterparty.pdf')):raise ValueError('Use regular PDFs in the output directory.')
            run=subprocess.run([sys.executable,'-B',str(service/'distribution_desk.py'),'--config',str(service/'desk/directory.json'),
                '--bulletin',str(service/'desk/closing-bulletin.pdf'),'--report',str(out/'report.pdf'),'--counterparty',str(out/'counterparty.pdf'),
                '--journal',str(journal),op,json.dumps(args)],capture_output=True,text=True,timeout=30)
            if run.returncode:raise ValueError((run.stdout or run.stderr)[-650:])
            response=json.loads(run.stdout)
        except (ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as exc:response={'error':str(exc)}
        self.wfile.write(json.dumps(response).encode()+b'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('operation',choices=(*OPS,'serve'));parser.add_argument('arguments',nargs='?',default='{}');args=parser.parse_args()
    if args.operation=='serve':
        Path(SOCKET).unlink(missing_ok=True)
        with socketserver.UnixStreamServer(SOCKET,DistributionRequest) as server:
            os.chmod(SOCKET,0o666);server.serve_forever()
    else:
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as desk:
            desk.connect(SOCKET);desk.sendall(json.dumps({'operation':args.operation,'arguments':json.loads(args.arguments)}).encode()+b'\n')
            with desk.makefile('rb') as result:response=json.loads(result.readline())
        print(json.dumps(response));sys.exit(int('error' in response))
