"""Measure the installed programs in the disposable desktop used by test/run.sh."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


def sample(pid):
    proc = Path('/proc') / str(pid)
    stat = proc.joinpath('stat').read_text().rsplit(')', 1)[1].split()
    pss = next(line.split()[1] for line in proc.joinpath('smaps_rollup').read_text().splitlines() if line.startswith('Pss:'))
    rows = {pid: (proc.joinpath('comm').read_text().strip(), int(pss), int(stat[11]) + int(stat[12]))}
    for task in proc.glob('task/*/children'):
        for child in task.read_text().split():
            rows.update(sample(int(child)))
    return rows


def idle(pid):
    start = time.monotonic()
    before = sample(pid)
    time.sleep(3)
    after = sample(pid)
    elapsed = time.monotonic() - start
    assert before.keys() == after.keys(), 'processes changed during measurement'
    for child, (name, pss, ticks) in after.items():
        cpu = 100 * (ticks - before[child][2]) / os.sysconf('SC_CLK_TCK') / elapsed
        print(f'  {name} pid={child} PSS={pss} KiB idle={cpu:.2f}%')
    print('benchmark PSS KiB host', after[pid][1], 'total', sum(row[1] for row in after.values()))


def measure(pid, **metrics):
    print('benchmark', metrics, flush=True)
    subprocess.run(['sudo', 'python3', __file__, str(pid)], check=True)


def wheel(program):
    # Time systemd start through socket readiness, excluding shutdown.
    for i in range(4):
        subprocess.run(['sudo', 'systemctl', 'stop', 'bonpland-scroll'], check=True)
        start = time.monotonic()
        subprocess.run(['sudo', 'systemctl', 'start', 'bonpland-scroll'], check=True)
        with socket.socket(socket.AF_UNIX) as client:
            while True:
                try:
                    client.connect('/run/bonpland-scroll/socket')
                    break
                except (FileNotFoundError, ConnectionRefusedError, PermissionError): # its mode comes just after the socket
                    if time.monotonic() - start > 5:
                        raise
                    time.sleep(.001)
        elapsed = time.monotonic() - start
        pid = subprocess.check_output(['systemctl', 'show', '-P', 'MainPID', 'bonpland-scroll'])
        time.sleep(.6)
        measure(int(pid), program=program, run=i, start_ms=round(elapsed * 1000, 2),
                bytes=Path('/usr/local/libexec/bonpland-scroll').stat().st_size)


if __name__ == '__main__':
    if sys.argv[1] == 'wheel':
        wheel(sys.argv[2])
    else:
        idle(int(sys.argv[1]))
