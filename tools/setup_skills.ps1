# Run from the repo root in PowerShell. Requires Node.js. Read each prompt before accepting.
$ErrorActionPreference = "Stop"

Write-Host "1/3 Unslop (writing quality for README, report, viva notes)"
npx skills add theclaymethod/unslop

Write-Host "2/3 ECC minimal profile for Antigravity: dry run first"
npx ecc-universal@2.2.3 install --profile minimal --target antigravity --dry-run
Write-Host "If the dry run looks right, rerun without --dry-run:"
Write-Host "  npx ecc-universal@2.2.3 install --profile minimal --target antigravity"

Write-Host "3/3 Impeccable (UI polish; do this when you reach the Streamlit/report UI task)"
Write-Host "  npx impeccable install"

Write-Host "Optional, marginal for this project:"
Write-Host "  npx modern-web-guidance@latest install"
Write-Host "  npx skills add elayadesign/ai-design-skills"
