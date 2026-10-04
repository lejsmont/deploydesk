#!/usr/bin/env bash
# Installs what the checker needs: Mermaid (draws the diagrams), Puppeteer
# (drives the browser), and a headless Chrome (a browser with no window).
set -euo pipefail
# Work in the skill's own folder, wherever this script was called from.
cd "$(dirname "$0")"

# Stop with a clear message when Node is missing or older than Puppeteer needs.
command -v node >/dev/null || { echo "Node.js 22.12+ is required."; exit 1; }
node -e "const [major, minor] = process.versions.node.split('.').map(Number); process.exit(major > 22 || (major === 22 && minor >= 12) ? 0 : 1)" || { echo "Node.js 22.12+ is required."; exit 1; }
npm install --no-audit --no-fund

# First, try Puppeteer's own Chrome download.
if npx puppeteer browsers install chrome-headless-shell >/dev/null 2>&1; then
  echo "Chromium installed via puppeteer."
  exit 0
fi

# Some networks and CI machines block Google's download server. If so, install
# a Chromium build published on npm instead and unpack it into .chrome/.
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
