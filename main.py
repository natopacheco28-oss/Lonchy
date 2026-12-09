"""LONCHI — punto de venta para loncherías, fondas y cocinas económicas.

Uso:
    python main.py

Todo se guarda en esta computadora. No necesita internet.
"""

from __future__ import annotations

import sys


def main() -> int:
    from lonchi.app import run

    return run()


if __name__ == "__main__":
    sys.exit(main())
