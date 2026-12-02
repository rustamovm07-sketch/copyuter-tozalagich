# -*- coding: utf-8 -*-
import os

from tozalagich import dublikat, skaner


def _yoz(yol, malumot):
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(malumot)


def test_dublikatlar_topiladi(tmp_path):
    katta = os.urandom(300 * 1024)  # 2 * 64 KB dan katta — to'liq xesh bosqichi ham tekshiriladi
    _yoz(tmp_path / "a" / "video.bin", katta)
    _yoz(tmp_path / "b" / "video (1).bin", katta)
    # hajmi bir xil, boshi va oxiri bir xil, faqat o'rtasi farq qiladi — dublikat EMAS
    ortasi_boshqa = bytearray(katta)
    ortasi_boshqa[150 * 1024] ^= 0xFF
    _yoz(tmp_path / "c" / "boshqa.bin", bytes(ortasi_boshqa))
    kichik = b"x" * 2048
    _yoz(tmp_path / "kichik1.txt", kichik)
    _yoz(tmp_path / "kichik2.txt", kichik)

    guruhlar = dublikat.dublikatlarni_top([str(tmp_path)], min_bayt=1)
    nomlar = sorted(sorted(os.path.basename(f.yol) for f in g["fayllar"]) for g in guruhlar)
    assert nomlar == [["kichik1.txt", "kichik2.txt"], ["video (1).bin", "video.bin"]]

    # minimal hajm chegarasi kichik fayllarni chiqarib tashlaydi
    guruhlar = dublikat.dublikatlarni_top([str(tmp_path)], min_bayt=10 * 1024)
    assert len(guruhlar) == 1


def test_aqlli_tanlov_asl_nusxani_saqlaydi(tmp_path):
    asl = dublikat.Fayl(str(tmp_path / "rasm.jpg"), 10, 2000.0)
    nusxa = dublikat.Fayl(str(tmp_path / "rasm (1).jpg"), 10, 1000.0)  # eskiroq bo'lsa ham
    ochiriladi = dublikat._avtomatik([{"hajm": 10, "fayllar": [nusxa, asl]}], "aqlli")
    assert ochiriladi == [nusxa]
    ochiriladi = dublikat._avtomatik([{"hajm": 10, "fayllar": [nusxa, asl]}], "eski")
    assert ochiriladi == [asl]


def test_bosh_papkalar(tmp_path):
    (tmp_path / "bosh" / "ichki" / "yana").mkdir(parents=True)
    (tmp_path / "toliq").mkdir()
    (tmp_path / "toliq" / "fayl.txt").write_text("x")
    (tmp_path / ".yashirin").mkdir()

    topilgan = {os.path.relpath(p, tmp_path) for p in skaner.bosh_papkalarni_top([str(tmp_path)])}
    assert topilgan == {"bosh", os.path.join("bosh", "ichki"), os.path.join("bosh", "ichki", "yana")}


def test_skaner_chetlash_papkalarini_otkazadi(tmp_path):
    _yoz(tmp_path / "node_modules" / "paket.js", b"1")
    _yoz(tmp_path / ".git" / "obj", b"1")
    _yoz(tmp_path / "hujjat.txt", b"1")
    topilgan = [os.path.basename(y) for y, _ in skaner.fayllarni_aylan([str(tmp_path)])]
    assert topilgan == ["hujjat.txt"]
