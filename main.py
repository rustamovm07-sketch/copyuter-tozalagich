#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KOMPYUTER NAZORATCHISI va TOZALAGICH — ishga tushirish fayli.

    python main.py              # asosiy menyu
    python main.py --rangsiz    # ranglarsiz
    python main.py --monitor    # to'g'ridan-to'g'ri jonli monitor
    python main.py --help       # barcha parametrlar
"""
import sys

if sys.version_info < (3, 8):
    print("Bu dastur uchun Python 3.8 yoki undan yangi versiya kerak.")
    sys.exit(1)

from tozalagich.ilova import main

if __name__ == "__main__":
    sys.exit(main())
