import json
import subprocess
import sys
import unittest
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
from unittest.mock import patch
import provepatch as pr

case = dict(id="fee", input={}, before=500, after=0, fault=500)
cmds = dict(before=["base"], after=["head"], fault=["bad"])


class Checks(unittest.TestCase):
    def evaluate(self, values):
        with patch.object(pr,"probe",side_effect=values):
            return pr.evaluate(case, cmds, 2, 1)["issues"]

    def test_pass(self):
        self.assertEqual(self.evaluate([500,500,0,0,500,500]), [])

    def test_bool_is_not_zero(self):
        self.assertEqual(self.evaluate([500,500,False,False,500,500]), ["missing change"])

    def test_unstable(self):
        self.assertEqual(self.evaluate([500,500,0,1,500,500]), ["after unstable"])

    def test_false_control(self):
        self.assertEqual(self.evaluate([500,500,0,0,0,0]), ["fault not reproduced"])

    def test_drift(self):
        self.assertEqual(self.evaluate([0,0,0,0,500,500]), ["baseline drift"])

    def test_error(self):
        self.assertIn("fault error",self.evaluate([500,500,0,0,ValueError("timeout")])[0])

    def test_invalid(self):
        for cases in ([],[case,case],[dict(case,fault=0)],[dict(case,foo=0)]):
            with self.assertRaises(ValueError):
                pr.validate(dict(version=1,cases=cases))

    def test_json(self):
        for data in (b'{"a":1,"a":2}',b'NaN',b'1e9999',b'null null'):
            with self.assertRaises(ValueError):
                pr.parse(data)

    def test_subprocess(self):
        for src in ("import time; time.sleep(3)", "print('bad')", "exit(1)", "print('x'*1048577)"):
            with self.assertRaises(ValueError):
                pr.probe([sys.executable,"-c",src],{},.3)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            args=[sys.executable,"provepatch.py","demo/contract.json","--out",d]
            for role,mode in zip(cmds,["base","leak","broken"]):
                args.extend(["--"+role,json.dumps([sys.executable,"demo/checkout.py",mode])])
            def run(pin):
                return subprocess.run(args+["--pin",pin],capture_output=True).returncode
            self.assertEqual(run("wrong"),2)
            self.assertFalse(list(Path(d).iterdir()))
            self.assertEqual(run(Path("demo/pin").read_text().strip()),1)
            folder=next(Path(d).iterdir())
            self.assertEqual(ET.parse(folder/"junit.xml").getroot().get("failures"),"1")
            self.assertEqual(json.loads((folder/"report.json").read_text())["cases"][2]["issues"],["regression"])

    def test_http(self):
        import threading
        from http.server import HTTPServer, BaseHTTPRequestHandler
        class Echo(BaseHTTPRequestHandler):
            def do_POST(self):
                data = self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200 if self.path == "/echo" else 400)
                self.end_headers()
                self.wfile.write(data)
            def log_message(self, *args):
                pass
        with HTTPServer(("127.0.0.1",0), Echo) as srv:
            t=threading.Thread(target=srv.serve_forever,daemon=True)
            t.start()
            try:
                cmd=[sys.executable,"http_adapter.py",str(srv.server_port)]
                self.assertEqual(pr.probe(cmd+["/echo"],case,3),case)
                with self.assertRaises(ValueError):
                    pr.probe(cmd+["/bad"],case,3)
            finally:
                srv.shutdown()
                t.join()
