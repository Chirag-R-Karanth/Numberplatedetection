"""Single-photo mobile wrapper, served on the developer's computer."""
from __future__ import annotations

import argparse
import hmac
import json
import re
import secrets
import socket
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"python"))
from pipeline import BACKENDS, MAX_BYTES, process_file, read_image

JOB = re.compile(r"[A-Za-z0-9_-]{1,120}")
ARTIFACTS = {"annotated.png": "image/png", "pipeline.png": "image/png",
             "enhanced.png": "image/png", "result.json": "application/json"}
FORMATS={"image/jpeg":".jpg","image/png":".png","image/webp":".webp","image/bmp":".bmp"}
PROCESS_LOCK = threading.Lock()


def handler(workspace: Path, backend: str, token: str):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(30)

        def log_message(self, *_):
            # Do not print the private URL token or registration text.
            pass

        def send(self, status, body: bytes, content_type):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body)

        def reply(self, status, obj):
            self.send(status,json.dumps(obj).encode(),"application/json")

        def route(self):
            parts = urlsplit(self.path).path.split("/")
            if len(parts)<3 or not hmac.compare_digest(parts[1],token):
                return None
            return parts[2:]

        def do_GET(self):
            route = self.route()
            if route == [""]:
                return self.send(200,(ROOT/"mobile/index.html").read_bytes(),"text/html; charset=utf-8")
            if (route and len(route)==3 and route[0]=="result" and JOB.fullmatch(route[1])
                    and route[2] in ARTIFACTS):
                path = workspace/"results"/route[1]/route[2]
                if path.is_file():
                    return self.send(200,path.read_bytes(),ARTIFACTS[route[2]])
            self.reply(404,{"error":"Not found"})

        def do_POST(self):
            if self.route()!=["upload"]:
                return self.reply(404,{"error":"Not found"})
            ctype = self.headers.get("Content-Type","").split(";")[0].lower()
            if ctype not in FORMATS:
                return self.reply(415,{"error":"Use JPEG, PNG, WebP or BMP"})
            try:
                size = int(self.headers.get("Content-Length","0"))
            except ValueError:
                return self.reply(400,{"error":"Invalid content length"})
            if not 0 < size <= MAX_BYTES:
                return self.reply(413,{"error":"Photo must be between 1 byte and 20 MiB"})
            try:
                data = self.rfile.read(size)
                if len(data)!=size:
                    raise ValueError("Incomplete upload")
                read_image(data) # Decode/validate before keeping anything.
            except Exception:
                return self.reply(400,{"error":"Invalid, incomplete or oversized photo"})
            if not PROCESS_LOCK.acquire(blocking=False):
                return self.reply(503,{"error":"One job is already running. Try again."})
            try:
                inbox = workspace/"inbox"
                inbox.mkdir(parents=True,exist_ok=True)
                name = "capture-"+uuid.uuid4().hex+FORMATS[ctype]
                path = inbox/name
                temporary = inbox/("."+name+".part")
                temporary.write_bytes(data)
                temporary.rename(path)
                out,result=process_file(path,workspace,backend=backend)
                self.reply(200,{"job":out.name,"result":result,
                                "annotated":f"result/{out.name}/annotated.png",
                                "pipeline":f"result/{out.name}/pipeline.png",
                                "json":f"result/{out.name}/result.json"})
            except Exception as exc:
                print(f"Photo processing failed: {exc}",file=sys.stderr,flush=True)
                self.reply(500,{"error":"Host processing failed. Check the server terminal; photo remains in inbox."})
            finally:
                PROCESS_LOCK.release()

    return Handler


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bind",default="127.0.0.1")
    p.add_argument("--port",type=int,default=8765)
    p.add_argument("--backend",choices=BACKENDS,default="matlab")
    p.add_argument("--workspace",type=Path,default=Path("output/jobs"))
    args=p.parse_args()
    token=secrets.token_urlsafe(24)
    server=ThreadingHTTPServer((args.bind,args.port),handler(args.workspace,args.backend,token))
    host=args.bind
    if host=="0.0.0.0":
        try:
            host=socket.gethostbyname(socket.gethostname())
        except OSError:
            host="YOUR_COMPUTER_LAN_IP"
    print(f"Open http://{host}:{server.server_port}/{token}/",flush=True)
    if args.bind!="127.0.0.1":
        print("Trusted local Wi-Fi only: HTTP is unencrypted; do not expose the port publicly.",flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__=="__main__":
    main()
