#!/usr/bin/env bash
# Run in Ubuntu 22.04 on the target architecture, with the runner's stable Rust toolchain.
set -Eeuo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq --no-install-recommends build-essential ca-certificates >/dev/null
cargo fmt --all --check
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked
cargo build --release --locked
mkdir -p dist
for program in "$@"; do
  asset=$program-$(uname -m)
  install -m 755 "target/release/$program" "dist/$asset"
  (cd dist && sha256sum "$asset" | tee "$asset.sha256")
done
