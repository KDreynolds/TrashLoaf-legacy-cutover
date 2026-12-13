"""POST one fixture to an explicitly configured local test service."""
import http.client
import sys

port = int(sys.argv[1])
path = sys.argv[2]
if not path.startswith("/"):
    sys.exit(2)
conn = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
try:
    conn.request("POST", path, sys.stdin.buffer.read(), {"Content-Type":"application/json"})
    result = conn.getresponse()
    if result.status != 200:
        sys.exit(1)
    sys.stdout.buffer.write(result.read(1048577))
finally:
    conn.close()
