# -*- coding: utf-8 -*-
from tozalagich import ui


def test_hajm():
    assert ui.hajm(0) == "0 bayt"
    assert ui.hajm(512) == "512 bayt"
    assert ui.hajm(1024) == "1.0 KB"
    assert ui.hajm(5 * 1024 ** 3) == "5.0 GB"
    assert ui.hajm(3 * 1024 ** 5) == "3072.0 TB"


def test_son():
    assert ui.son(12345) == "12 345"
    assert ui.son(7) == "7"


def test_davomiylik():
    assert ui.davomiylik(5) == "5 soniya"
    assert ui.davomiylik(3600 + 120) == "1 soat 2 daqiqa"
    assert ui.davomiylik(2 * 86400) == "2 kun"


def test_raqamlarni_ol():
    assert ui.raqamlarni_ol("1,3,5-7", 10) == {1, 3, 5, 6, 7}
    assert ui.raqamlarni_ol("7-5", 10) == {5, 6, 7}
    assert ui.raqamlarni_ol("hammasi", 3) == {1, 2, 3}
    assert ui.raqamlarni_ol("11", 10) is None
    assert ui.raqamlarni_ol("0", 10) is None
    assert ui.raqamlarni_ol("abc", 10) is None
    assert ui.raqamlarni_ol("", 10) is None


def test_qisqartir_va_tekisla():
    uzun = "C:\\Users\\ali\\Documents\\juda_uzun_papka_nomi\\fayl.txt"
    q = ui.qisqartir(uzun, 20)
    assert len(q) == 20 and "..." in q and q.endswith(".txt")
    assert ui.qisqartir("qisqa", 20) == "qisqa"
    assert ui.tekisla("ab", 5, "o") == "   ab"
    assert ui.tekisla("ab", 5, "m") == " ab  "


def test_rangli_matn_kengligi():
    matn = ui.QIZIL + "salom" + ui.QAYTA
    assert ui.korinadigan_kenglik(matn) == 5


def test_normallash_apostroflar():
    assert ui.normallash("  Yoʻq ") == "yo'q"
    assert ui.normallash("YO’Q") == "yo'q"
