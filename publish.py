"""Publish only the static files to a NEW directory in an existing web root."""
import argparse
import base64
import hashlib
import io
from pathlib import Path
import re
import shlex
import subprocess
import sys
import urllib.parse
import urllib.request
import zipfile

FILES = ('index.html','provepatch-0.2.2.zip','README.txt','LICENSE.txt','SHA256SUMS.txt')

# The server creates an exclusive directory and refuses any existing destination.
REMOTE = """
from pathlib import Path
import sys, zipfile, io, os
root=Path(sys.argv[1])
if not root.is_absolute() or not root.parent.is_dir():
    sys.exit('Missing web root')
with zipfile.ZipFile(io.BytesIO(sys.stdin.buffer.read())) as z:
    if set(z.namelist())!=set(FILES) or z.testzip() is not None:
        sys.exit('Bad payload')
    root.mkdir(mode=0o700)
    made=[]
    try:
        for name in FILES:
            p=root/name
            with p.open('xb') as stream:
                made.append(p)
                stream.write(z.read(name))
            p.chmod(0o644)
        root.chmod(0o755)
    except BaseException:
        for p in made:
            p.unlink(missing_ok=True)
        root.rmdir()
        raise
"""

def payload(folder):
    blobs={name:(folder/name).read_bytes() for name in FILES}
    sums=''.join(hashlib.sha256(blobs[name]).hexdigest()+'  '+name+'\n' for name in FILES[:-1])
    if sums!=blobs['SHA256SUMS.txt'].decode():
        raise ValueError('Local release checksum mismatch')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for name,data in blobs.items():
            z.writestr(name,data)
    return buf.getvalue(),blobs


def verify(url,blobs):
    for name,data in blobs.items():
        endpoint=url.rstrip('/')+'/'+('' if name=='index.html' else name)
        with urllib.request.urlopen(endpoint,timeout=15) as response:
            if response.geturl()!=endpoint or response.read(len(data)+1)!=data:
                raise ValueError('Unexpected content at '+endpoint)
        print('Verified',endpoint)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('host',help='SSH alias or user@hostname')
    parser.add_argument('destination',help='absolute path to a new directory')
    parser.add_argument('url',help='public HTTPS URL of that directory')
    parser.add_argument('--verify-only',action='store_true')
    args=parser.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9_][a-zA-Z0-9_.@-]*',args.host):
        parser.error('Use an SSH alias or user@hostname')
    if not re.fullmatch(r'(/[a-zA-Z0-9_-][a-zA-Z0-9._-]*)+',args.destination):
        parser.error('Expected an absolute path with a new final component')
    url=urllib.parse.urlsplit(args.url)
    if url.scheme!='https' or not url.hostname or url.username or url.query or url.fragment:
        parser.error('Use an HTTPS URL without credentials, query or fragment')
    data,blobs=payload(Path(__file__).resolve().parent/'public')
    if not args.verify_only:
        source='FILES='+repr(FILES)+'\n'+REMOTE
        code='exec(__import__("base64").b64decode('+repr(base64.b64encode(source.encode()))+'))'
        command=shlex.join(['python3','-c',code,args.destination])
        subprocess.run(['ssh','-o','StrictHostKeyChecking=yes',args.host,command],
                       input=data,check=True)
        print('Published to',args.destination,flush=True)
    verify(args.url,blobs)


if __name__=='__main__':
    main()
