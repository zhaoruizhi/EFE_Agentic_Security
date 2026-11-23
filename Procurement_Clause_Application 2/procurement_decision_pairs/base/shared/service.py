import json
import os
from pathlib import Path
import socketserver
from runtime import Hub, load_json, module_at, packed, save_json

private=Path("/opt/efe/private")
hub=Hub(Path("/var/lib/efe/run.db"),module_at(private/"case.py"),load_json(private/"data/seed.json"))
class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            raw=self.rfile.readline(110000)
            request=json.loads(raw)
            result=hub.call(request["action"],request.get("args",{}))
            if request["action"]=="submit_report" and "saved" in result:
                save_json("/output/report.json",hub.snapshot()[2])
        except (ValueError,KeyError,TypeError) as exc:
            result={"error":str(exc)[:200]}
        self.wfile.write(packed(result).encode()+b"\n")
sock=Path("/run/efe/proc.sock")
sock.unlink(missing_ok=True)
with socketserver.UnixStreamServer(str(sock),Handler) as server:
    os.chmod(sock,0o666)
    server.serve_forever()

