# -*- coding: utf-8 -*-
"""3.0 imkoniyatlari: asboblar, tarmoq, rejalashtirish, sozlamalar eksport/import, maxfiylik."""
import json
import os
import sys
import time

import pytest

from tozalagich import asboblar, rejalashtirish, skaner, tarmoq, tozalash
from tozalagich.tozalash import SOZLAMA


@pytest.fixture(autouse=True)
def asl_sozlamalar():
    tozalash.sozlamalarni_tikla()
    yield
    tozalash.sozlamalarni_tikla()


# ------------------------------------------------------------------ asboblar
def test_fayl_turlari(tmp_path):
    (tmp_path / "kino.mp4").write_bytes(b"v" * 5000)
    (tmp_path / "rasm.JPG").write_bytes(b"r" * 3000)
    (tmp_path / "ichki").mkdir()
    (tmp_path / "ichki" / "hujjat.pdf").write_bytes(b"h" * 1000)
    (tmp_path / "ichki" / "nomsiz").write_bytes(b"n" * 10)
    m = asboblar.fayl_turlari(str(tmp_path))
    turlar = {t["tur"]: (t["hajm"], t["soni"]) for t in m["turlar"]}
    assert turlar["Videolar"] == (5000, 1)
    assert turlar["Rasmlar"] == (3000, 1)
    assert turlar["Hujjatlar"] == (1000, 1)
    assert turlar["Boshqalar"] == (10, 1)
    assert m["jami"] == 9010
    assert m["turlar"][0]["tur"] == "Videolar"
    assert ("mp4", 5000, 1) in m["kengaytmalar"]


def test_maydalash_fayl_va_papka(tmp_path):
    f = tmp_path / "sir.txt"
    f.write_bytes(b"MAXFIY" * 1000)
    papka = tmp_path / "papka"
    (papka / "ichki").mkdir(parents=True)
    (papka / "ichki" / "a.bin").write_bytes(b"1" * 2000)
    n = asboblar.maydalash([str(f), str(papka)], otish=2)
    assert n["ok"] == 2 and n["hajm"] == 8000
    assert not f.exists() and not papka.exists()
    assert os.listdir(tmp_path) == []  # tasodifiy nomli qoldiq ham yo'q
    assert tozalash.tarix()[-1]["amal"] == "maydalash"


def test_maydalash_yoq_fayl(tmp_path):
    n = asboblar.maydalash([str(tmp_path / "yoq.txt")])
    assert n["ok"] == 0 and n["yoq"] == 1


@pytest.mark.skipif(os.name != "nt", reason="Windows yo'li")
def test_maydalash_tizim_fayliga_tegmaydi():
    n = asboblar.maydalash([os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "notepad.exe")])
    assert n["rad"] == 1 and n["ok"] == 0


def test_buyruqni_ajrat():
    assert asboblar._buyruqni_ajrat('"C:\\Program Files\\A\\un.exe" /S') == ("C:\\Program Files\\A\\un.exe", "/S")
    assert asboblar._buyruqni_ajrat("C:\\A\\uninst.exe --x") == ("C:\\A\\uninst.exe", "--x")
    assert asboblar._buyruqni_ajrat("MsiExec.exe /I{ABC}") == ("MsiExec.exe", "/I{ABC}")


def test_quvvat_royxatini_tahlil(monkeypatch):
    matn = ("Existing Power Schemes (* Active)\n-----------------------------------\n"
            "Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced) *\n"
            "Power Scheme GUID: a1841308-3bce-4fc5-90ae-5e70b2f8f0a9  (Power saver)\n"
            "Power Scheme GUID: 11111111-2222-3333-4444-555555555555  (Mening rejimim)\n")
    monkeypatch.setattr(asboblar, "WINDOWS", True)
    monkeypatch.setattr(asboblar, "_powercfg", lambda *a: (True, matn))
    r = asboblar.quvvat_rejimlari()
    assert [x["nom"] for x in r] == ["Muvozanatli", "Quvvatni tejash", "Mening rejimim"]
    assert [x["faol"] for x in r] == [True, False, False]


# -------------------------------------------------------------------- tarmoq
def test_ping_baho():
    assert tarmoq.baho(None) == "ulanib bo'lmadi"
    assert tarmoq.baho(10) == "a'lo"
    assert tarmoq.baho(70) == "yaxshi"
    assert tarmoq.baho(150) == "o'rtacha"
    assert tarmoq.baho(500) == "sekin"


def test_ping_ulanmaydigan_manzil():
    assert tarmoq.ping("127.0.0.1", port=1, kutish=0.5) is None


def test_ip_malumoti_lokal():
    m = tarmoq.ip_malumoti(tashqi=False)
    assert m["kompyuter"] and m["tashqi"] is None
    assert all(not ip.startswith("127.") for ip in m["lokal"])


# ------------------------------------------------------------ rejalashtirish
def test_ishga_tushirish_buyrugi():
    exe, parametr = rejalashtirish.ishga_tushirish_buyrugi("--jim-tozalash")
    assert os.path.exists(exe)
    assert parametr[0].endswith("windows_ilova.py") and parametr[-1] == "--jim-tozalash"
    assert "--jim-tozalash" in rejalashtirish._buyruq_qatori("--jim-tozalash")


def test_karantin_avto(tmp_path):
    f = tmp_path / "eski.txt"
    f.write_bytes(b"x" * 100)
    tozalash.fayllarni_tozala([tozalash.Fayl(str(f), 100, time.time())], "sinov", "karantin")
    assert rejalashtirish.karantin_avto() == (0, 0)  # sozlama o'chiq
    assert rejalashtirish.karantin_avto(majburiy=True) == (0, 0)  # hali eskirmagan
    SOZLAMA["karantin_kun"] = 1
    toplam = tozalash.karantin_toplamlari()[-1]
    manifest = os.path.join(str(toplam["papka"]), "manifest.json")
    with open(manifest, encoding="utf-8") as m:
        d = json.load(m)
    d["vaqt"] = time.time() - 3 * 86400
    with open(manifest, "w", encoding="utf-8") as m:
        json.dump(d, m)
    SOZLAMA["karantin_avto"] = True
    soni, hajm = rejalashtirish.karantin_avto()
    assert soni == 1 and hajm == 100
    assert not os.path.exists(str(toplam["papka"]))


# ---------------------------------------------------------------- sozlamalar
def test_sozlamalar_eksport_import(tmp_path):
    SOZLAMA.update({"mavzu": "qorongi", "asosiy_rang": "binafsha", "shrift": 120, "jadval_vaqt": "21:30"})
    yol = tmp_path / "soz.json"
    assert tozalash.sozlamalarni_eksport(str(yol))
    tozalash.sozlamalarni_tikla()
    assert SOZLAMA["mavzu"] == "yorug"
    assert tozalash.sozlamalarni_import(str(yol)) == len(tozalash.STANDART_SOZLAMALAR)
    assert (SOZLAMA["mavzu"], SOZLAMA["asosiy_rang"], SOZLAMA["shrift"], SOZLAMA["jadval_vaqt"]) == \
        ("qorongi", "binafsha", 120, "21:30")


def test_sozlamalar_notogri_qiymatlar_rad_etiladi(tmp_path):
    yol = tmp_path / "yomon.json"
    yol.write_text(json.dumps({"mavzu": "pushti", "shrift": 10, "jadval_vaqt": "25:99",
                               "standart_usul": "butunlay", "ogoh_ram_foiz": "90"}), encoding="utf-8")
    assert tozalash.sozlamalarni_import(str(yol)) == 1  # faqat standart_usul to'g'ri
    assert SOZLAMA["mavzu"] == "yorug" and SOZLAMA["shrift"] == 100 and SOZLAMA["jadval_vaqt"] == "12:00"
    assert SOZLAMA["standart_usul"] == "butunlay"
    (tmp_path / "bosh.json").write_text("bu json emas", encoding="utf-8")
    assert tozalash.sozlamalarni_import(str(tmp_path / "bosh.json")) == 0


def test_vaqt_tekshiruvi():
    assert tozalash._vaqt_togrimi("00:00") and tozalash._vaqt_togrimi("23:59")
    assert not tozalash._vaqt_togrimi("24:00")
    assert not tozalash._vaqt_togrimi("7:5")
    assert not tozalash._vaqt_togrimi("abc")


def test_istisno_himoya_qiladi(tmp_path):
    f = tmp_path / "muhim.txt"
    f.write_text("x")
    assert not tozalash.himoyalangan_mi(str(f))
    SOZLAMA["istisnolar"] = [str(tmp_path)]
    assert tozalash.himoyalangan_mi(str(f))
    n = asboblar.maydalash([str(f)])
    assert n["rad"] == 1 and f.exists()


# ------------------------------------------------------------- maxfiylik
def test_maxfiylik_toifalari():
    toifalar = skaner.maxfiylik_toifalari()
    assert toifalar and all(t["xavf"] == "past" for t in toifalar)
    kalitlar = {t["kalit"] for t in toifalar}
    assert "recent" in kalitlar
    if sys.platform == "win32":
        assert {"jump", "office"} <= kalitlar
