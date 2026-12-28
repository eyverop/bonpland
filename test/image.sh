#!/usr/bin/env bash
# VERSION [installed]: leaves the image "desktop" in Docker, an Ubuntu without bonpland or with it. Both are kept for a week in
# the registry, because preparing one takes two minutes and installing three. Where they are missing, or in a fork, it makes them.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
version=$1 registry=ghcr.io/${GITHUB_REPOSITORY,,}-desktop week=$(date +%G%V)
echo "$GITHUB_TOKEN" | docker login ghcr.io -u "$GITHUB_ACTOR" --password-stdin
keep() { docker tag desktop "$1"; docker push -q "$1" || true; } # a fork cannot
sum() { sha256sum | cut -c1-12; }

if [[ ${2:-} == installed ]]; then
  # Everything that is not a test or a guide decides what gets installed.
  key=$({ git ls-files -z -- . ':!test' ':!notes/tests' ':!.github' ':!*.md' | xargs -0 cat; cat dist/* test/image.sh; sed '/^# The parts of the desktop/q' test/run.sh; } | sum)
  image=$registry:$version-$week-installed-$key
  if docker pull -q "$image"; then docker tag "$image" desktop; exit; fi
fi
image=$registry:$version-$week-$(sed '/^fi$/q' test/run.sh | sum)
if docker pull -q "$image"; then docker tag "$image" desktop; else
  docker run --name setup -v "$PWD:/repo:ro" "ubuntu:$version" bash /repo/test/run.sh setup
  docker commit setup desktop; keep "$image"
fi
[[ ${2:-} == installed ]] || exit 0
docker run -d --name install --stop-signal SIGRTMIN+3 --privileged --tmpfs /run --tmpfs /tmp -v "$PWD:/repo:ro" desktop /sbin/init
docker exec -e PART=install install bash /repo/test/run.sh
docker stop install; docker commit install desktop; keep "$registry:$version-$week-installed-$key"
