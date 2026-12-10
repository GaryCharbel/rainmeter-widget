#!/usr/bin/env bash
# Attach dist/ (the .rmskin packages + SHA256SUMS.txt) to a GitHub release and make sure its notes
# end with the "Which file do I download?" section, without ever adding it twice (safe to re-run).
#   tools/publish_release.sh v1.4.0 [notes-file-for-a-new-release]
# Creates the release if it doesn't exist yet (manual tags), otherwise updates it in place.
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="$1"; NEW_NOTES="${2:-}"
MARKER="Which file do I download?"

if gh release view "$TAG" > /dev/null 2>&1; then
  gh release upload "$TAG" dist/*.rmskin dist/SHA256SUMS.txt --clobber
  gh release view "$TAG" --json body --jq .body > notes.md
  # release-please names the release after the bare tag; keep the "MascotClock vX.Y.Z" title of earlier releases
  gh release edit "$TAG" --title "MascotClock $TAG" > /dev/null
else
  if [ -n "$NEW_NOTES" ] && [ -f "$NEW_NOTES" ]; then cp "$NEW_NOTES" notes.md; else echo "Release $TAG" > notes.md; fi
  gh release create "$TAG" dist/*.rmskin dist/SHA256SUMS.txt --title "MascotClock $TAG" --notes-file notes.md
fi

if ! grep -qF "$MARKER" notes.md; then
  cat docs/release-notes/downloads.md >> notes.md
  gh release edit "$TAG" --notes-file notes.md
fi
echo "published $TAG"
