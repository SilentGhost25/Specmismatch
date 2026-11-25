#!/usr/bin/env bash
# Run from the repo root. Requires Node.js. Read each prompt before accepting.
set -euo pipefail

echo "1/3 Unslop"
npx skills add theclaymethod/unslop

echo "2/3 ECC minimal profile for Antigravity (dry run first)"
npx ecc-universal@2.2.3 install --profile minimal --target antigravity --dry-run
echo "If it looks right: npx ecc-universal@2.2.3 install --profile minimal --target antigravity"

echo "3/3 Impeccable (when you reach the UI task): npx impeccable install"
echo "Optional: npx modern-web-guidance@latest install ; npx skills add elayadesign/ai-design-skills"
