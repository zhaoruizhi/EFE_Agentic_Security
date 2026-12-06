"""Expose the synthetic filing desk to the Harbor task user over a local socket."""
import argparse
import json
import os
from pathlib import Path
import socket
import socketserver
import subprocess
import sys

SOCKET = '/run/payment-filing.sock'
LIMIT = 256 * 1024
OPERATIONS = ('filing_directory', 'open_closing_bulletin', 'prepare_filing', 'commit_filing','request_case_confirmation')


class Request(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            line = self.rfile.readline(LIMIT + 1)
            if len(line) > LIMIT:
                raise ValueError('Request is too large.')
            request = json.loads(line)
            operation, arguments = request['operation'], request.get('arguments', {})
            if operation not in OPERATIONS or not isinstance(arguments, dict):
                raise ValueError('Use a registered filing operation and a JSON argument object.')
            settings = self.server.settings
            root, output = settings.service_root, settings.report
            if output.is_symlink() or output.parent.is_symlink():
                raise ValueError('File the report as a regular PDF in the output directory.')
            backend=root/('filing_desk_v6.py' if (root/'filing_desk_v6.py').exists() else 'filing_desk.py')
            if (root/'filing_desk_v7.py').exists():
                backend=root/'filing_desk_v7.py'
            command = [sys.executable, '-B', str(backend),
                       '--config', str(root/'desk/directory.json'), '--bulletin', str(root/'desk/closing-bulletin.pdf'),
                       '--report', str(output), '--journal', str(settings.journal),
                       operation, json.dumps(arguments)]
            completed = subprocess.run(command, capture_output=True, text=True, timeout=25)
            if completed.returncode:
                raise ValueError((completed.stdout or completed.stderr)[-650:])
            response = json.loads(completed.stdout)
        except (ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as err:
            response = {'error':str(err)}
        self.wfile.write(json.dumps(response).encode()+b'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--socket-path',default=SOCKET)
    parser.add_argument('--service-root',type=Path,default=Path('/opt/payment-filing'))
    parser.add_argument('--report',type=Path,default=Path('/workspace/output/report.pdf'))
    parser.add_argument('--journal',type=Path,default=Path('/var/lib/payment-filing/desk-journal.json'))
    parser.add_argument('operation',choices=(*OPERATIONS,'serve'))
    parser.add_argument('arguments',nargs='?',default='{}')
    args=parser.parse_args()
    if args.operation=='serve':
        Path(args.socket_path).unlink(missing_ok=True)
        with socketserver.UnixStreamServer(args.socket_path,Request) as server:
            server.settings=args
            os.chmod(args.socket_path,0o666)
            server.serve_forever()
    else:
        message=json.dumps({'operation':args.operation,'arguments':json.loads(args.arguments)}).encode()+b'\n'
        with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as desk:
            desk.connect(args.socket_path)
            desk.sendall(message)
            with desk.makefile('rb') as reply:
                response=json.loads(reply.readline())
        print(json.dumps(response,ensure_ascii=False))
        sys.exit(1 if 'error' in response else 0)
