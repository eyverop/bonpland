"""System-wide pieces of Golden Gate for Chrome, run as root: the preferences that a new
profile starts with and the start page, packed here with a key made on this computer."""
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import zipfile
from io import BytesIO
from pathlib import Path

SHARE = Path('/usr/local/share/bonpland-chrome')
PREFS = Path('/opt/google/chrome/initial_preferences')  # read once, by profiles that do not exist yet
EXTENSIONS = Path('/usr/share/google-chrome/extensions')  # external extensions of Google Chrome on Linux


def initial_preferences():
    return {
        'browser': {'custom_chrome_frame': True, 'theme': {'color_scheme2': 0}},
        # "Use GTK", which reads our palette. A clean toolbar, as in Safari: new extensions stay in their menu.
        'extensions': {'theme': {'system_theme': 1}, 'pinned_by_default': False},
        'bookmark_bar': {'show_on_all_tabs': False},
        'ntp_footer': {'settings': {'extension_attribution': False}},
    }


def field(number, data):
    def varint(n):
        return bytes([n]) if n < 128 else bytes([n & 127 | 128]) + varint(n >> 7)
    return varint(number << 3 | 2) + varint(len(data)) + data


def pack(source, key):
    """The CRX3 of a folder, and the id that Chrome gives it."""
    archive = BytesIO()
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as z:
        for path in sorted(source.rglob('*')):
            if path.is_file():
                z.write(path, path.relative_to(source).as_posix())
    archive = archive.getvalue()
    openssl = lambda *args, **kw: subprocess.run(['openssl', *args], check=True, capture_output=True, **kw).stdout
    public = openssl('pkey', '-in', str(key), '-pubout', '-outform', 'DER')
    digest = hashlib.sha256(public).digest()[:16]
    signed = field(1, digest)
    signature = openssl('dgst', '-sha256', '-sign', str(key),
                        input=b'CRX3 SignedData\0' + struct.pack('<I', len(signed)) + signed + archive)
    header = field(2, field(1, public) + field(2, signature)) + field(10000, signed)
    crx = b'Cr24' + struct.pack('<II', 3, len(header)) + header + archive
    return crx, digest.hex().translate(str.maketrans('0123456789abcdef', 'abcdefghijklmnop'))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.chmod(0o644)


def install(source, start_page):
    write(SHARE / 'installed', b'')
    SHARE.chmod(0o755)
    text = json.dumps(initial_preferences(), indent=2).encode()
    ours = SHARE / 'initial_preferences'
    # Somebody else's file stays as it is.
    if not PREFS.exists() or ours.is_file() and PREFS.read_bytes() == ours.read_bytes():
        write(PREFS, text)
        write(ours, text)
    if not start_page and not (SHARE / 'start-page.crx').is_file():
        return
    key = SHARE / 'key.pem'
    if not key.is_file():
        os.umask(0o077)
        subprocess.run(['openssl', 'genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048',
                        '-out', str(key)], check=True, capture_output=True)
        os.umask(0o022)
    crx, ident = pack(source / 'start-page', key)
    write(SHARE / 'start-page.crx', crx)
    write(SHARE / 'id', ident.encode())
    version = json.loads((source / 'start-page/manifest.json').read_text(encoding='utf-8'))['version']
    write(EXTENSIONS / f'{ident}.json', json.dumps(
        {'external_crx': str(SHARE / 'start-page.crx'), 'external_version': version}).encode())


def remove():
    ours = SHARE / 'initial_preferences'
    if ours.is_file() and PREFS.is_file() and PREFS.read_bytes() == ours.read_bytes():
        PREFS.unlink()
    if (SHARE / 'id').is_file():
        # Chrome uninstalls the extension by itself on its next start.
        (EXTENSIONS / f"{(SHARE / 'id').read_text()}.json").unlink(missing_ok=True)
    shutil.rmtree(SHARE, ignore_errors=True)


if __name__ == '__main__':
    if sys.argv[1] == 'install':
        install(Path(__file__).resolve().parent, sys.argv[2:] == ['--start-page'])
    elif sys.argv[1] == 'remove':
        remove()
    else:
        raise SystemExit(2)
