#!/usr/bin/env bash
# Build the paper PDF from paper.md and paper.bib.
# Needs pandoc 2.19 or later and Node.js with Playwright and its Chromium browser.
# Usage: paper/build.sh [output.pdf]
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="${1:-$here/deidentified-memory.pdf}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
(cd "$here" && pandoc paper.md --citeproc --mathml --standalone --embed-resources \
  --css style.css --metadata pagetitle="De-identified Memory" -o "$work/paper.html")
node "$here/print.cjs" "$work/paper.html" "$out"
echo "wrote $out"
