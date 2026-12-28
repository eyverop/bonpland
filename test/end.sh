# shellcheck shell=bash
# Sourced. end PID: stops a GNOME Shell of the tests. The one of Ubuntu 22.04 sometimes never ends after SIGTERM, with every test passed,
# and the job waited until GitHub cancelled it. In a newer one that is a failure: logging out would hang too.
end() {
  local _; kill "$1" 2>/dev/null || true
  for _ in $(seq 60); do kill -0 "$1" 2>/dev/null || { wait "$1" 2>/dev/null || true; return 0; }; sleep 0.25; done
  echo "GNOME Shell did not end in 15 s:"; cat "/proc/$1/wchan" 2>/dev/null || true; echo
  kill -9 "$1" 2>/dev/null || true; wait "$1" 2>/dev/null || true
  [[ $(gnome-shell --version) == *' 42.'* ]] || { echo "FAIL: GNOME Shell does not end" >&2; return 1; }
}
