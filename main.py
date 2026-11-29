import os
import sys

# A windowed .exe has no console; give libraries a safe place to print.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from sfidm.app import main  # noqa: E402

if __name__ == "__main__":
    main()
