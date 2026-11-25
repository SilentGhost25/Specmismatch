"""Download DocDiff pretrained weights (init.pth, denoiser.pth; ~33 MB) into models/docdiff/.

  python tools/fetch_docdiff.py

Source: https://github.com/Royalvice/DocDiff (MIT). The weights live in the repo's checksave/
folder. Needs git. Re-run safely; existing files are kept.
"""

import shutil
import subprocess
import tempfile
from pathlib import Path

DEST = Path("models/docdiff")
WANT = ("init.pth", "denoiser.pth")


def main() -> None:
    DEST.mkdir(parents=True, exist_ok=True)
    if all((DEST / f).exists() for f in WANT):
        print("weights already present in", DEST)
        return
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/Royalvice/DocDiff", tmp],
                       check=True)
        for f in WANT:
            shutil.copy(Path(tmp) / "checksave" / f, DEST / f)
    print("saved", [str(DEST / f) for f in WANT])


if __name__ == "__main__":
    main()
