# -*- coding: utf-8 -*-
"""2.0 versiyadagi yangi imkoniyatlar: RAM, avtozagruzka, papkalar hajmi, jarayonlar, umumiy tozalash."""
import os

import pytest

from tozalagich import avtozagruzka, monitor, skaner, tozalash, xotira
from tozalagich.tozalash import Fayl


def test_xotira_holati():
    h = xotira.xotira_holati()
    assert h is not None
    assert h["jami"] > 0 and 0 <= h["bosh"] <= h["jami"]
    assert 0 <= h["foiz"] <= 100


def test_ramni_tozala_natija_tuzilishi():
    n = xotira.ramni_tozala(chuqur=False)
    for kalit in ("oldin", "keyin", "bushadi", "jarayonlar", "rad", "tizim", "xabarlar"):
        assert kalit in n
    assert n["bushadi"] >= 0
    if os.name == "nt":
        assert n["jarayonlar"] > 0  # hech bo'lmaganda o'zimizning jarayonlarimiz


def test_eng_kop_ram_yeyotganlar():
    royxat = xotira.eng_kop_ram_yeyotganlar(5)
    if xotira.psutil is None:
        assert royxat == []
    else:
        assert 0 < len(royxat) <= 5
        hajmlar = [r for _, _, r in royxat]
        assert hajmlar == sorted(hajmlar, reverse=True)


def test_avtozagruzka_royxati():
    royxat = avtozagruzka.elementlar()
    assert isinstance(royxat, list)
    for e in royxat:
        assert {"nom", "buyruq", "joy", "yoqilgan"} <= set(e)
        assert isinstance(e["yoqilgan"], bool)


def test_papka_hajmlari(tmp_path):
    (tmp_path / "katta").mkdir()
    (tmp_path / "katta" / "a.bin").write_bytes(b"0" * 5000)
    (tmp_path / "katta" / ".yashirin").write_bytes(b"0" * 1000)  # yashirinlar ham hisobga olinadi
    (tmp_path / "kichik").mkdir()
    (tmp_path / "kichik" / "b.txt").write_bytes(b"0" * 10)
    (tmp_path / "ildizdagi.txt").write_bytes(b"0" * 100)

    royxat = skaner.papka_hajmlari(str(tmp_path))
    assert [x["nom"] for x in royxat] == ["katta", skaner.SHU_PAPKA, "kichik"]
    assert royxat[0]["hajm"] == 6000 and royxat[0]["soni"] == 2
    assert sum(x["hajm"] for x in royxat) == 6110


def test_papka_hajmlari_toxtatish(tmp_path):
    for i in range(3):
        (tmp_path / f"p{i}").mkdir()
    royxat = skaner.papka_hajmlari(str(tmp_path), toxtat=lambda: True)
    assert len(royxat) == 1  # birinchi papkadan keyin to'xtadi


@pytest.mark.skipif(monitor.psutil is None, reason="psutil kerak")
def test_muhim_jarayonlar_toxtatilmaydi():
    ok, _ = monitor.jarayonni_toxtat(os.getpid())
    assert not ok
    ok, _ = monitor.jarayonni_toxtat(4)
    assert not ok


def test_fayllarni_tozala_butunlay_va_tarix(tmp_path):
    yol = tmp_path / "keraksiz.tmp"
    yol.write_bytes(b"12345")
    oldingi = len(tozalash.tarix())
    n = tozalash.fayllarni_tozala([Fayl(str(yol), 5, 0), Fayl(str(yol), 5, 0)], "test", "butunlay")
    assert n["ok"] == 1 and n["hajm"] == 5  # takrorlangan yozuv bir marta hisoblanadi
    assert not yol.exists()
    assert len(tozalash.tarix()) == oldingi + 1


def test_fayllarni_tozala_himoyani_hurmat_qiladi(tmp_path):
    n = tozalash.fayllarni_tozala([Fayl(str(tmp_path / "pagefile.sys"), 1, 0)], "test", "karantin")
    assert n["ok"] == 0 and n["rad"] == 1
