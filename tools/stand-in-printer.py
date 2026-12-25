#!/usr/bin/env python3
"""A pretend Moonraker (tests/fake_moonraker.py) for trying Deja Vu1 without a
printer, and for the browser checks.

    python3 tools/stand-in-printer.py
    python3 tools/stand-in-printer.py --count 3 --sign-in

It prints an address such as http://127.0.0.1:41873 and answers like a U1 until
you press Ctrl+C. In Deja Vu1, open Printer > All printers, press Add printer
and paste that address. --count starts several, each with its own name and
serial number; with --sign-in the last one wants the username "admin" and the
password "secret".
"""

import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "backend"))

from tests.fake_moonraker import FakeMoonraker


def start(number, sign_in=False):
    fake = FakeMoonraker(api_key="0123456789abcdef0123456789abcdef" if sign_in else None)
    fake.serial = f"STANDIN{number:04d}"
    fake.device_name = f"Stand-in {number}"
    if sign_in:
        fake.users = {"admin": "secret"}
    return fake


def main():
    ask = argparse.ArgumentParser(description="Pretend printers for trying Deja Vu1.")
    ask.add_argument("--count", type=int, default=1, help="how many printers")
    ask.add_argument("--sign-in", action="store_true", help="the last one asks for a sign-in")
    wanted = ask.parse_args()

    if wanted.count == 1 and not wanted.sign_in:
        fakes = [FakeMoonraker()]
    else:
        fakes = [
            start(n, wanted.sign_in and n == wanted.count) for n in range(1, wanted.count + 1)
        ]
    print("\n".join(fake.url for fake in fakes), flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for fake in fakes:
            fake.close()


if __name__ == "__main__":
    main()
