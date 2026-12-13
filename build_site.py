"""Build a static release from explicit public inputs and verified demo runs."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
version = '0.2.2'
archive = f'provepatch-{version}.zip'
files = ['.github/workflows/check.yml', '.gitignore', 'LICENSE', 'README.md', 'DEPLOY.md',
         'pyproject.toml', 'provepatch.py', 'http_adapter.py', 'test_provepatch.py',
         'demo.py', 'demo/checkout.py', 'demo/contract.json', 'demo/pin',
         'build_site.py', 'site/index.html', 'test_site.js', 'publish.py', 'test_publish.py']
out = ROOT / 'public'
out.mkdir(exist_ok=True)
runs = {}
with tempfile.TemporaryDirectory() as temp:
    for mode, expected in [('fixed', []), ('base', ['missing change']), ('leak', ['regression'])]:
        args = [sys.executable,'provepatch.py','demo/contract.json','--pin',
                Path('demo/pin').read_text().strip(),'--out',temp]
        for role, variant in [('before','base'),('after',mode),('fault','broken')]:
            args.extend(['--'+role, json.dumps([sys.executable,'demo/checkout.py',variant])])
        process = subprocess.run(args, capture_output=True, text=True)
        if process.returncode != int(bool(expected)):
            raise RuntimeError(process.stderr or process.stdout)
        report = json.loads((Path(process.stdout.splitlines()[-1])/'report.json').read_text())
        if [i for c in report['cases'] for i in c['issues']] != expected:
            raise ValueError('unexpected demo outcome')
        runs[mode] = report
html = Path('site/index.html').read_text(encoding='utf8')
if html.count('RUN_DATA') != 1 or archive not in html:
    raise ValueError('template mismatch')
html = html.replace('RUN_DATA',json.dumps(runs).replace('<',r'\u003c'))
(out/'index.html').write_text(html,encoding='utf8')
for src, dst in [('LICENSE','LICENSE.txt'),('README.md','README.txt')]:
    (out/dst).write_bytes(Path(src).read_bytes())
with zipfile.ZipFile(out/archive,'w') as z:
    for name in files:
        info = zipfile.ZipInfo('provepatch-'+version+'/'+name)
        info.external_attr = 0o100644 << 16
        z.writestr(info,Path(name).read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
names = ['index.html', archive, 'LICENSE.txt', 'README.txt']
(out/'SHA256SUMS.txt').write_text(''.join(
    hashlib.sha256((out/f).read_bytes()).hexdigest()+'  '+f+'\n' for f in names))
print('Built',out)
