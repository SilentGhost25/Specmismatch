# Agent skills: what to install and when they help

Skills install on your machine via `npx`; run `tools/setup_skills.ps1` (Windows) or
`tools/setup_skills.sh`. The repos were checked on 2026-11-23. Installers can change, so read what
they ask before accepting.

| Skill | Source | Useful here? |
|---|---|---|
| Impeccable | github.com/pbakaus/impeccable (`npx impeccable install`; lists Google Antigravity as supported) | Only for UI polish (Streamlit/HTML report). Skip its auto-hook if it slows you down. |
| Unslop | github.com/theclaymethod/unslop (`npx skills add theclaymethod/unslop`) | Yes, for README, report and viva notes. Several repos use the name "unslop"; this is the one I inspected. Replace it if you meant another. |
| ECC (Everything Claude Code) | github.com/affaan-m/ECC (`npx ecc-universal@2.2.3 ...`) | General workflow (review, TDD). Large; install the minimal profile only, after a `--dry-run`. Antigravity is listed as an adapter with limited parity. |
| Modern Web Guidance | github.com/GoogleChrome/modern-web-guidance | Marginal: web-platform guidance. Only if the UI moves from Streamlit to custom HTML. |
| AI Design Skills | github.com/elayadesign/ai-design-skills | Marginal: landing-page and Figma skills. Not needed for this project. |

Too many skills dilute the agent's context. Start with Unslop and ECC minimal; add Impeccable when
you reach the UI task.
