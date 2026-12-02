# -*- coding: utf-8 -*-
import json
import os

import pytest

from tozalagich import tozalash
from tozalagich.tozalash import Fayl


def test_ilova_papkasi_vaqtinchalik_joyda():
    # conftest.py haqiqiy ~/.kompyuter_tozalagich ga tegmaslikni ta'minlaydi
    assert str(tozalash.ILOVA_PAPKA) == os.environ["KOMPYUTER_TOZALAGICH_PAPKA"]


def test_himoya(tmp_path):
    assert tozalash.himoyalangan_mi(tozalash.ILOVA_PAPKA / "biror_fayl.txt")
    assert tozalash.himoyalangan_mi(tmp_path / "pagefile.sys")
    assert not tozalash.himoyalangan_mi(tmp_path / "oddiy.txt")
    if os.name == "nt":
        tizim = os.environ.get("SystemRoot", r"C:\Windows")
        assert tozalash.himoyalangan_mi(os.path.join(tizim, "System32", "kernel32.dll"))
        # "C:\Windows" bilan boshlangani uchun himoyalangan bo'lib qolmasligi kerak
        assert not tozalash.himoyalangan_mi(tizim + "_eski\\fayl.txt")
    else:
        assert tozalash.himoyalangan_mi("/usr/bin/python3")
        assert not tozalash.himoyalangan_mi("/usrx/fayl")


def _fayl(papka, nom, matn):
    yol = papka / nom
    yol.write_text(matn, encoding="utf-8")
    st = yol.stat()
    return Fayl(str(yol), st.st_size, st.st_mtime)


def test_karantin_va_tiklash(tmp_path):
    a = _fayl(tmp_path, "a.txt", "birinchi")
    b = _fayl(tmp_path, "b.txt", "ikkinchi")

    natija = tozalash._karantinga_ol([a, b], "test")
    assert natija["ok"] == 2 and not natija["xatolar"]
    assert not os.path.exists(a.yol) and not os.path.exists(b.yol)

    toplam = [t for t in tozalash.karantin_toplamlari() if t["sabab"] == "test"][-1]
    assert toplam["soni"] == 2

    tozalash._tiklash(toplam)
    with open(a.yol, encoding="utf-8") as f:
        assert f.read() == "birinchi"
    assert os.path.exists(b.yol)
    assert not toplam["papka"].exists()  # bo'sh qolgan to'plam olib tashlanadi


def test_bir_soniyada_ikki_karantin_ustma_ust_tushmaydi(tmp_path):
    a = _fayl(tmp_path, "a.txt", "1")
    b = _fayl(tmp_path, "b.txt", "2")
    tozalash._karantinga_ol([a], "parallel-1")
    tozalash._karantinga_ol([b], "parallel-2")
    sabablar = [t["sabab"] for t in tozalash.karantin_toplamlari()]
    assert "parallel-1" in sabablar and "parallel-2" in sabablar
    for t in tozalash.karantin_toplamlari():
        if t["sabab"].startswith("parallel"):
            tozalash._toplamni_ochir(t)


def test_tiklashda_mavjud_fayl_ustidan_yozilmaydi(tmp_path):
    a = _fayl(tmp_path, "c.txt", "eski")
    tozalash._karantinga_ol([a], "ustma-ust")
    _fayl(tmp_path, "c.txt", "yangi")
    toplam = [t for t in tozalash.karantin_toplamlari() if t["sabab"] == "ustma-ust"][-1]
    tozalash._tiklash(toplam)
    assert (tmp_path / "c.txt").read_text(encoding="utf-8") == "yangi"
    assert (tmp_path / "c (tiklangan).txt").read_text(encoding="utf-8") == "eski"


@pytest.fixture
def sozlamalar_tiklansin():
    yield
    tozalash.sozlamalarni_tikla()


def test_notogri_sozlamalar_etiborsiz_qoldiriladi(sozlamalar_tiklansin):
    tozalash.ILOVA_PAPKA.mkdir(parents=True, exist_ok=True)
    with open(str(tozalash.SOZLAMA_FAYL), "w", encoding="utf-8") as f:
        json.dump({"eski_kun": -5, "katta_mb": "katta", "karantin_kun": 7,
                   "qoshimcha_papkalar": ["D:\\Video", 42, ""]}, f)
    tozalash.sozlamalarni_yukla()
    assert tozalash.SOZLAMA["eski_kun"] == tozalash.STANDART_SOZLAMALAR["eski_kun"]
    assert tozalash.SOZLAMA["katta_mb"] == tozalash.STANDART_SOZLAMALAR["katta_mb"]
    assert tozalash.SOZLAMA["karantin_kun"] == 7
    assert tozalash.SOZLAMA["qoshimcha_papkalar"] == ["D:\\Video"]
