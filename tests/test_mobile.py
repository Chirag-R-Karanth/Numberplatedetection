import http.client
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"mobile"))
from server import handler

class MobileTests(unittest.TestCase):
    def test_upload_and_download(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=ThreadingHTTPServer(("127.0.0.1",0),handler(Path(tmp),"python","test-token"))
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            conn=http.client.HTTPConnection("127.0.0.1",server.server_port,timeout=30)
            try:
                conn.request("GET","/bad/")
                response=conn.getresponse(); self.assertEqual(response.status,404);response.read()
                conn.request("GET","/test-token/")
                response=conn.getresponse(); self.assertEqual(response.status,200)
                self.assertIn(b"Process photo",response.read())
                conn.request("POST","/test-token/upload",body=b"bad",headers={"Content-Type":"image/png"})
                response=conn.getresponse();self.assertEqual(response.status,400);response.read()
                conn.request("POST","/test-token/upload",body=(ROOT/"shared/fixtures/night.png").read_bytes(),
                             headers={"Content-Type":"image/png"})
                response=conn.getresponse(); self.assertEqual(response.status,200)
                body=json.loads(response.read())
                self.assertEqual(body["result"]["text"],"MH12AB5678")
                conn.request("GET","/test-token/"+body["annotated"])
                response=conn.getresponse();self.assertEqual(response.status,200)
                self.assertTrue(response.read().startswith(b"\x89PNG"))
                self.assertEqual(len(list((Path(tmp)/"inbox").glob("*.png"))),1)
            finally:
                conn.close();server.shutdown();server.server_close();thread.join()
