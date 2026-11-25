Vendored from https://github.com/Royalvice/DocDiff commit f422a3af10657eeabeca90f2e862d88c72725845 (MIT, Copyright (c) 2023 Zongyuan Yang).
Files: model.py (= model/DocDiff.py, one import path changed), sobel.py (= src/sobel.py), LICENSE.
Pretrained weights are NOT vendored: run  python tools/fetch_docdiff.py  to download init.pth and denoiser.pth (~33 MB).
Paper: Yang et al., DocDiff: Document Enhancement via Residual Diffusion Models, ACM MM 2023.

Local patches to model.py: (1) UNet.forward default `t` no longer calls `.cuda()` at import (it crashed on machines without CUDA); `t=None` becomes zeros on the input's device. (2) Swish docstring made a raw string (invalid escape warning). No change to the network or math.
