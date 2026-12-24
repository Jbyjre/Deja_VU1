#!/usr/bin/env python3
"""A pretend Moonraker (tests/fake_moonraker.py) for trying Deja Vu1 without a
printer, and for the browser checks.

    python3 tools/stand-in-printer.py

It prints an address such as http://127.0.0.1:41873 and answers like a U1 until
you press Ctrl+C. In Deja Vu1, open Printers, add a printer and paste that
address.
"""

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "backend"))

from tests.fake_moonraker import FakeMoonraker


def main():
    fake = FakeMoonraker()
    print(fake.url, flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        fake.close()


if __name__ == "__main__":
    main()
