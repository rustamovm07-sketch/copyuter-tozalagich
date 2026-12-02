# -*- coding: utf-8 -*-
"""Testlar uchun umumiy sozlash: dastur ma'lumotlari vaqtinchalik papkaga yoziladi."""
import os
import sys
import tempfile

# Bu tozalagich modullari import qilinishidan OLDIN o'rnatilishi shart.
os.environ["KOMPYUTER_TOZALAGICH_PAPKA"] = tempfile.mkdtemp(prefix="tozalagich_test_")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
