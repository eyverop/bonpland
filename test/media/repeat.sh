#!/usr/bin/env bash
# Records, mounts GIFs and films with another ref:  bash test/media/repeat.sh golden-gate [media folder]
# Needs gh, ffmpeg, python, node and the skills telstar and videos. About 45 minutes.
set -euo pipefail
ref=${1:?ref to record, for example golden-gate}
out=${2:-D:/proyectos/contenido/bonpland-video/golden}
cd "$(dirname "$0")/../.."
[[ $(git branch --show-current) == golden-media ]] || { echo 'Run it from the branch golden-media.' >&2; exit 1; }
git fetch -q origin
git merge --no-edit "$ref"
git commit -q --allow-empty -m "Record $ref again"
git push -q origin golden-media
sha=$(git rev-parse HEAD) id=
for _ in $(seq 20); do sleep 5; id=$(gh run list --workflow media.yml --commit "$sha" --json databaseId -q '.[0].databaseId'); [[ -z $id ]] || break; done
echo "run $id"
gh run watch "$id" --interval 30 --exit-status >/dev/null || echo 'the run failed: whatever it recorded is downloaded anyway'
rm -rf "$out/raw"; mkdir -p "$out/raw"
gh run download "$id" -n media -D "$out/raw"
gh run view "$id" --log | grep -E 'SCENE FAILED|not on screen|recorded|install ended' | cut -c60-200 || true
cd "$out/anuncio"
python edit.py gif
python edit.py film && python edit.py sound
python edit.py film --4k && python edit.py sound --4k
