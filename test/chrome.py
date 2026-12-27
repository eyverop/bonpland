"""The start page of Golden Gate for Chrome, as chrome/install.sh has just packed it, and its permissions."""
import hashlib
import json
import struct
import subprocess
import tempfile
import zipfile
from io import BytesIO
from pathlib import Path

page = Path(__file__).resolve().parent.parent / 'chrome/start-page'
share = Path('/usr/local/share/bonpland-chrome')
manifest = json.loads((page / 'manifest.json').read_text(encoding='utf-8'))
assert set(manifest['permissions']) == {'bookmarks', 'topSites', 'favicon'}
assert 'host_permissions' not in manifest

crx, ident = (share / 'start-page.crx').read_bytes(), (share / 'id').read_text()
magic, version, size = struct.unpack('<4sII', crx[:12])
assert (magic, version) == (b'Cr24', 3)
assert len(ident) == 32 and set(ident) <= set('abcdefghijklmnop')
archive = crx[12 + size:]
packed = zipfile.ZipFile(BytesIO(archive))
assert packed.testzip() is None
assert {name: packed.read(name) for name in packed.namelist()} == {p.relative_to(page).as_posix(): p.read_bytes() for p in page.rglob('*') if p.is_file()}


def fields(data):
    """The fields of a protocol buffer that only has bytes in it."""
    def varint():
        nonlocal at
        value = shift = 0
        while True:
            byte, at = data[at], at + 1
            value, shift = value | (byte & 127) << shift, shift + 7
            if byte < 128: return value
    at, found = 0, {}
    while at < len(data):
        number, length = varint() >> 3, varint()
        found[number], at = data[at:at + length], at + length
    return found


# What Chrome checks: the id is of the key, and the key signed the package.
header = fields(crx[12:12 + size])
proof, signed = fields(header[2]), header[10000]
digest = hashlib.sha256(proof[1]).digest()[:16]
assert fields(signed) == {1: digest}
assert digest.hex().translate(str.maketrans('0123456789abcdef', 'abcdefghijklmnop')) == ident
with tempfile.TemporaryDirectory() as tmp:
    (Path(tmp) / 'key').write_bytes(proof[1])
    (Path(tmp) / 'signature').write_bytes(proof[2])
    subprocess.run(['openssl', 'dgst', '-sha256', '-keyform', 'DER', '-verify', f'{tmp}/key', '-signature', f'{tmp}/signature'], check=True, stdout=subprocess.DEVNULL,
                   input=b'CRX3 SignedData\0' + struct.pack('<I', len(signed)) + signed + archive)
external = json.loads(Path(f'/usr/share/google-chrome/extensions/{ident}.json').read_text())
assert external == {'external_crx': str(share / 'start-page.crx'), 'external_version': manifest['version']}
assert json.loads(Path('/opt/google/chrome/initial_preferences').read_text())['browser']['custom_chrome_frame'] is True
print('OK chrome')
