import json
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parent
mode = sys.argv[1] if len(sys.argv)>1 else "leak"
if mode not in ("fixed", "leak", "base"):
    sys.exit("choose fixed, leak or base")
def adapter(build):
    return json.dumps([sys.executable, "demo/checkout.py", build])
sys.exit(subprocess.call([sys.executable, "provepatch.py", "demo/contract.json",
                          "--pin", (root / "demo/pin").read_text().strip(),
                          "--before", adapter("base"), "--after", adapter(mode),
                          "--fault", adapter("broken")], cwd=root))
