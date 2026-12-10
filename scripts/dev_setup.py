"""One command after cloning (start the core first: sadra-ako → scripts/dev_setup.py).

    python3 scripts/dev_setup.py

Creates .env from .env.dev when missing (dev-only secrets; private repository) and starts the admin panel
(:8001) with its CSS watcher. The panel has no database: all data comes from the core."""

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    if not (ROOT / ".env").exists():
        shutil.copy(ROOT / ".env.dev", ROOT / ".env")
        print("Created .env from .env.dev")
    subprocess.run(
        ["docker", "compose", "-f", "compose.yaml", "-f", "compose.dev.yaml", "up", "-d", "--build"],
        cwd=ROOT,
        check=True,
    )
    print("Admin panel: http://localhost:8101/login (test-account cards on the page)")


if __name__ == "__main__":
    main()
