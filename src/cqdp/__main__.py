"""Allow ``python -m cqdp``."""

from cqdp.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
