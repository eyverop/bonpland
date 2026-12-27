"""The pieces of Golden Gate for Chrome that need no browser: the package of the start page and its permissions."""
import hashlib
import json
import struct
import subprocess
import sys
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path

root = Path(__file__).resolve().parent.parent / 'chrome'
sys.path.insert(0, str(root))
import system

manifest = json.loads((root / 'start-page/manifest.json').read_text(encoding='utf-8'))
assert set(manifest['permissions']) == {'bookmarks', 'topSites', 'favicon'}
assert 'host_permissions' not in manifest

with tempfile.TemporaryDirectory() as tmp:
    key = Path(tmp) / 'key.pem'
    subprocess.run(['openssl', 'genpkey', '-algorithm', 'RSA', '-out', str(key)], check=True, capture_output=True)
    crx, ident = system.pack(root / 'start-page', key)
    magic, version, size = struct.unpack('<4sII', crx[:12])
    assert (magic, version) == (b'Cr24', 3)
    assert len(ident) == 32 and set(ident) <= set('abcdefghijklmnop')
    assert zipfile.ZipFile(BytesIO(crx[12 + size:])).testzip() is None
    assert 'manifest.json' in zipfile.ZipFile(BytesIO(crx[12 + size:])).namelist()
print('OK chrome')
