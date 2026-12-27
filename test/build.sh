#!/usr/bin/env bash
# Run in Ubuntu 22.04 on the target architecture, with the runner's stable Rust toolchain.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends build-essential ca-certificates pkg-config libsqlite3-dev libgtk-4-dev libwebkitgtk-6.0-dev >/dev/null
cargo fmt --all --check
cargo clippy --workspace --locked --all-targets --all-features -- -D warnings
cargo test --workspace --locked --release
cargo build --release -p bonpland-notes -p bonpland-photos --locked
cargo build --profile compact -p bonpland-scroll -p bonpland-setup -p bonpland-files -p bonpland-files-old -p bonpland-appearance --locked
cp target/compact/bonpland-{scroll,setup} target/release/
cp target/compact/libbonpland_files.so target/release/bonpland-files
cp target/compact/libbonpland_files_old.so target/release/bonpland-files-old
cp target/compact/libbonpland_appearance.so target/release/bonpland-appearance
mkdir -p dist
for program in "$@"; do
  asset=$program-$(uname -m)
  install -m 755 "target/release/$program" "dist/$asset"
  (cd dist && sha256sum "$asset" | tee "$asset.sha256")
done
if [[ $(uname -m) == x86_64 ]]; then
  # Keep the pipe interface, fault injection and JS test hooks out of the shipped executable.
  cargo build --release --locked -p bonpland-notes -p bonpland-photos --features test-driver
  for program in bonpland-notes bonpland-photos; do
    install -m 755 "target/release/$program" "dist/$program-test"
  done
fi
