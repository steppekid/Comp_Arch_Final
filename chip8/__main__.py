"""Entry point for: py -m chip8 ROM [--trace] [--cycles N] [--no-halt]"""

import sys

from .cli import main

sys.exit(main())
