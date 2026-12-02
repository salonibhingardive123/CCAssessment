import sys

from .cli import main as _main
from .handlers import make_handlers


def main() -> None:
    # Deterministic bytes on every OS: UTF-8, "\n" line endings.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace", newline="\n")
        except (AttributeError, ValueError):
            pass
    sys.exit(_main(sys.argv[1:], handlers=make_handlers()))


if __name__ == "__main__":
    main()
