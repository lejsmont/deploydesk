#!/usr/bin/env bash
# Installs what the check needs: mermaid, puppeteer, and a Chromium binary.
set -euo pipefail
cd "$(dirname "$0")"

command -v node >/dev/null || { echo "Node.js 18+ is required."; exit 1; }
npm install --no-audit --no-fund

# Puppeteer's own download is the happy path.
if npx puppeteer browsers install chrome-headless-shell >/dev/null 2>&1; then
  echo "Chromium installed via puppeteer."
  exit 0
fi

# Some networks and CI images block Google's download host. Fall back to a
# Chromium published on the npm registry instead.
echo "Puppeteer's download failed; falling back to an npm-hosted Chromium."
npm install --no-audit --no-fund @sparticuz/chromium
mkdir -p .chrome
node -e "
const zlib=require('zlib'),fs=require('fs');
fs.writeFileSync('.chrome/chromium',
  zlib.brotliDecompressSync(fs.readFileSync('node_modules/@sparticuz/chromium/bin/chromium.br')));
"
chmod +x .chrome/chromium
echo "Chromium at .chrome/chromium — export CHROME_PATH=\$PWD/.chrome/chromium"
