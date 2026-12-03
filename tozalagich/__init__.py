# -*- coding: utf-8 -*-
"""Kompyuter nazoratchisi va xavfsiz tozalagich — o'zbek tilidagi dastur (konsol va Windows ilovasi)."""
import sys

if sys.version_info < (3, 8):
    raise SystemExit("Bu dastur uchun Python 3.8 yoki undan yangi versiya kerak.")

VERSIYA = "3.0.0"
__version__ = VERSIYA
