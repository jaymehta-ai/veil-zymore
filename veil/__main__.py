"""CLI / python -m veil entry point."""

from __future__ import annotations

import sys

from veil.win32.dpi import ensure_dpi_aware
from veil.ui.app import VeilApplication


def main() -> int:
    ensure_dpi_aware()
    app = VeilApplication(sys.argv)
    return app.run()


if __name__ == "__main__":
    raise SystemExit(main())
