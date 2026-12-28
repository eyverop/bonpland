# shellcheck shell=bash
# Sourced. end PID: stops a GNOME Shell of the tests, and fails if it does not end. Sometimes it waits for ever for a lock of its own: seen in
# Ubuntu 22.04, with every test passed, where nobody will correct it, and in 26.04 without anything of bonpland running in it.
end() {
  local _; kill "$1" 2>/dev/null || true
  for _ in $(seq 60); do kill -0 "$1" 2>/dev/null || { wait "$1" 2>/dev/null || true; return 0; }; sleep 0.25; done
  echo "GNOME Shell did not end in 15 s, its threads:"
  command -v gdb >/dev/null || sudo DEBIAN_FRONTEND=noninteractive timeout 90 apt-get install -y -qq --no-install-recommends gdb </dev/null >/dev/null 2>&1 || true
  sudo timeout 60 gdb -p "$1" -batch -ex 'thread 1' -ex 'backtrace 40' -ex 'thread apply all backtrace 25' 2>/dev/null </dev/null | grep -E '^(.Switching|Thread|#)' | cut -c1-160 | head -150 || true
  kill -9 "$1" 2>/dev/null || true; wait "$1" 2>/dev/null || true
  [[ $(gnome-shell --version) == *' 42.'* ]]
}
