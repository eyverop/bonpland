"""bonpland-setup against the Python that it replaced (test/reference), on the desktop that run.sh has installed."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from statistics import median

reference = Path(__file__).resolve().parent / 'reference'
native = Path.home() / '.local/share/bonpland/bonpland-setup'
python = '/usr/bin/python3'
samples = {}


def run(what, command, **env):
    start = time.monotonic()
    done = subprocess.run(command, env={**os.environ, **env}, check=True, capture_output=True, text=True)
    samples.setdefault(what, ([], []))[command[0] != python].append((time.monotonic() - start) * 1000)
    return done.stdout


# Every launcher and every pixel of the icons of Settings. Ubuntu 26.10 itself keeps gvfs-metadata there.
for _ in range(3):
    drawn = []
    for command in [python, reference / 'icons.py'], [native, 'icons']:
        with tempfile.TemporaryDirectory() as tmp:
            run('icons', command, XDG_DATA_HOME=tmp)
            files = {str(p.relative_to(tmp)): p.read_bytes() for p in Path(tmp).rglob('*') if p.is_file() and 'gvfs-metadata' not in p.parts}
            assert any('sound-symbolic.png' in name for name in files), files.keys()
            drawn.append(files)
            subprocess.run([*command, '--remove'], env={**os.environ, 'XDG_DATA_HOME': tmp}, check=True, capture_output=True)
            left = [str(p.relative_to(tmp)) for p in Path(tmp).rglob('*') if p.is_file() and 'gvfs-metadata' not in p.parts]
            assert not left, f'{command[0]} --remove leaves {left}'
    assert drawn[0] == drawn[1], 'the launchers or the icons of Settings are others'
print('ok  the same', len(drawn[0]), 'launchers and icons')


def dump():
    return subprocess.run(['dconf', 'dump', '/'], check=True, capture_output=True, text=True).stdout


def load(text):
    subprocess.run(['dconf', 'reset', '-f', '/'], check=True)
    subprocess.run(['dconf', 'load', '/'], input=text, check=True, text=True)


before = dump()
keys = 'org.gnome.settings-daemon.plugins.media-keys'
custom = '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings'
mine = f"""[{custom[1:]}/custom0]
binding='<Shift><Super>9'
command='mine'
name='mine'

[{custom[1:]}/bonpland-emoji]
binding='<Super>period'
command='emoji'
name='emoji'

[org/gnome/desktop/wm/keybindings]
close=['<Primary>q', '<Super><Shift>9', '<Alt>F4']

[org/gnome/settings-daemon/plugins/media-keys]
custom-keybindings=['{custom}/custom0/']

[org/gnome/shell]
enabled-extensions=['mine@example.com', 'ubuntu-dock@ubuntu.com', 'kiwi@kemma']
disabled-extensions=['tiling-assistant@ubuntu.com', 'other@example.com']
"""
ours = ['dash2dock-lite@icedman.github.com', 'tilingshell@ferrarodomenico.com', *(['kiwi@kemma'] if (Path.home() / '.local/share/gnome-shell/extensions/kiwi@kemma/schemas').is_dir() else [])]
try:
    with tempfile.TemporaryDirectory() as tmp:
        last, new = Path(tmp, 'last'), Path(tmp, 'new')
        last.write_text(f"[{custom[1:]}/bonpland-monitor]\nbinding='x'\n\n[org/gnome/shell]\ndisabled-extensions=['old']\n\n[a/b]\nsame=1\nchanged=uint32 1\ntext='á'\n", encoding='utf-8')
        new.write_text("[a/b]\nsame=1\nchanged=uint32 2\ntext='é \\'x\\''\nadded=[(1, 'a')]\n\n[org/gnome/shell]\ndisabled-extensions=@as []\n", encoding='utf-8')
        for update in '', '1':
            left = []
            for command in [python, reference / 'enable.py'], [native, 'enable']:
                load(mine)
                run('enable', [*command, *ours], UPDATE=update, LAST=str(last))
                # A terminal that was never opened gets a profile with a random name.
                profile = subprocess.run(['dconf', 'read', '/org/gnome/Ptyxis/default-profile-uuid'], check=True, capture_output=True, text=True).stdout.strip().strip("'")
                left.append(dump().replace(profile, 'PROFILE') if profile else dump())
            assert left[0] == left[1], f'UPDATE={update!r}\n{left[0]}\n---\n{left[1]}'
            assert ('emoji' in left[0]) and left[0] != mine
        load("[a/b]\nsame=1\nchanged=uint32 1\ntext='á'\n")
        told = [run('changed', [*command, last, new]) for command in ([python, reference / 'changed.py'], [native, 'changed'])]
        assert told[0] == told[1] and 'changed=uint32 2' in told[0] and 'same' not in told[0], told
        load("[a/b]\nchanged=uint32 7\n")
        told = [run('changed', [*command, last, new]) for command in ([python, reference / 'changed.py'], [native, 'changed'])]
        assert told[0] == told[1] and 'changed' not in told[0], told
finally:
    load(before)
assert dump() == before, 'the settings of the desktop are not back'
print('ok  the same settings, on a first install and on an update')
for what, (old, fast) in samples.items():
    print(f'benchmark setup {what}: {median(old):.0f} ms in Python, {median(fast):.0f} ms in Rust')
