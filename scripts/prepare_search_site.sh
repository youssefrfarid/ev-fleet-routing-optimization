#!/usr/bin/env bash
# Assemble the same PDF viewer and search runtime locally and on Pages.
set -euo pipefail
cd "$(dirname "$0")/.."
version=6.4.299
digest=f2245eb7ef3f674c872fe568a177bfec15874f5c034613e55d8e307f93ebd86d
python3 scripts/fetch_vendor.py site/vendor
mkdir -p site/docs
cp docs/EV_Fleet_Routing_Optimization.pdf site/docs/
cp CITATION.cff site/
archive="${TMPDIR:-/tmp}/pdfjs-${version}-dist.zip"
if ! echo "${digest}  ${archive}" | sha256sum --check --status 2>/dev/null; then
  curl --fail --silent --show-error --location --output "${archive}" \
    "https://github.com/mozilla/pdf.js/releases/download/v${version}/pdfjs-${version}-dist.zip"
fi
echo "${digest}  ${archive}" | sha256sum --check
unzip -qo "${archive}" -d site/pdfjs -x '*.map' 'web/compressed.tracemonkey-pldi-09.pdf'
