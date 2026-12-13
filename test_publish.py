import functools
import http.server
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
import publish


class Deployment(unittest.TestCase):
    def test_publish_verify_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            folder = root / "public"
            folder.mkdir()
            import hashlib
            for name in publish.FILES[:-1]:
                (folder/name).write_bytes(name.encode())
            (folder/'SHA256SUMS.txt').write_text(''.join(
                hashlib.sha256(n.encode()).hexdigest()+'  '+n+'\n' for n in publish.FILES[:-1]))
            dest=root/'provepatch'
            actual_run=subprocess.run
            def local_ssh(args, input, check):
                import shlex
                self.assertEqual(args[:4],['ssh','-o','StrictHostKeyChecking=yes','droplet'])
                return actual_run(shlex.split(args[4]),input=input,check=check,capture_output=True)
            class Quiet(http.server.SimpleHTTPRequestHandler):
                def log_message(self,*args):
                    pass
            with http.server.HTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=temp)) as server:
                th=threading.Thread(target=server.serve_forever,daemon=True)
                th.start()
                try:
                    url=f'http://127.0.0.1:{server.server_port}/provepatch/'
                    original=publish.verify
                    def local_verify(address,blobs):
                        original(url,blobs)
                    with patch.object(publish,'__file__',str(root/'publish.py')), patch.object(
                        sys,'argv',['publish.py','droplet',str(dest),'https://example.org/provepatch/']), patch.object(
                        publish,'verify',local_verify), patch.object(publish.subprocess,'run',local_ssh):
                        publish.main()
                        self.assertEqual(sorted(p.name for p in dest.iterdir()),sorted(publish.FILES))
                        (dest/'index.html').write_text('existing')
                        with self.assertRaises(subprocess.CalledProcessError):
                            publish.main()
                        self.assertEqual((dest/'index.html').read_text(),'existing')
                        with self.assertRaises(ValueError):
                            original(url,publish.payload(folder)[1])
                        (folder/'index.html').write_text('corrupt')
                        with self.assertRaises(ValueError):
                            publish.payload(folder)
                finally:
                    server.shutdown()
                    th.join()
