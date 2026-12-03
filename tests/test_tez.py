# -*- coding: utf-8 -*-
"""C++ tezkor skaner (tez.py / _tez.dll) Python varianti bilan bir xil natija berishini tekshiradi."""
import os
import time

import pytest

from tozalagich import skaner, tez, tozalash

pytestmark = pytest.mark.skipif(not tez.MAVJUD, reason="C++ skaner (_tez.dll) yig'ilmagan")


@pytest.fixture
def daraxt(tmp_path):
    fayllar = {
        "a.txt": 10, "b/c.bin": 3000, "b/d/e.log": 7, "b/d/bosh.dat": 0,
        "node_modules/x.js": 50, ".git/obj": 60, ".yashirin/f.txt": 70,
        "o'zbekcha_ñame/файл.txt": 80, "uzun/" + "p" * 120 + "/" + "q" * 120 + "/g.dat": 90,
    }
    for nom, hajm in fayllar.items():
        yol = tmp_path / nom
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_bytes(b"0" * hajm)
    eski = tmp_path / "b" / "c.bin"
    os.utime(eski, (time.time() - 400 * 86400,) * 2)
    return tmp_path


def _ikkala(monkeypatch, funk):
    cpp = funk()
    monkeypatch.setattr(tez, "MAVJUD", False)
    py = funk()
    monkeypatch.setattr(tez, "MAVJUD", True)
    return cpp, py


def _toplam(oqim):
    return sorted((os.path.normcase(y), st.st_size, round(st.st_mtime)) for y, st in oqim)


@pytest.mark.parametrize("yashirin, chetlash", [(True, None), (False, set()), (True, {"b"})])
def test_aylanish_bir_xil(monkeypatch, daraxt, yashirin, chetlash):
    cpp, py = _ikkala(monkeypatch, lambda: _toplam(
        skaner.fayllarni_aylan([str(daraxt)], chetlash=chetlash, yashirin_otkaz=yashirin)))
    assert cpp == py and len(cpp) > 0


def test_istisno_va_himoya(monkeypatch, daraxt):
    monkeypatch.setitem(tozalash.SOZLAMA, "istisnolar", [str(daraxt / "b")])
    cpp, py = _ikkala(monkeypatch, lambda: _toplam(skaner.fayllarni_aylan([str(daraxt)])))
    assert cpp == py
    assert not any(os.sep + "b" + os.sep in y for y, _, _ in cpp)


def test_eng_kattalar_bir_xil(monkeypatch, daraxt):
    cpp, py = _ikkala(monkeypatch, lambda: skaner.eng_kattalar([str(daraxt)], 3))
    assert [(os.path.normcase(f.yol), f.hajm) for f in cpp] == [(os.path.normcase(f.yol), f.hajm) for f in py]
    assert [f.hajm for f in cpp] == [3000, 90, 80]

    chegara = time.time() - 100 * 86400
    cpp, py = _ikkala(monkeypatch, lambda: skaner.eng_kattalar([str(daraxt)], 10, eski_chegara=chegara))
    assert [f.hajm for f in cpp] == [f.hajm for f in py] == [3000]


def test_papka_hajmlari_bir_xil(monkeypatch, daraxt):
    cpp, py = _ikkala(monkeypatch, lambda: skaner.papka_hajmlari(str(daraxt)))
    kalit = lambda r: sorted((x["nom"], x["hajm"], x["soni"]) for x in r)  # noqa: E731
    assert kalit(cpp) == kalit(py)


def test_kengaytmalar(daraxt):
    stat = tez.kengaytmalar([str(daraxt)], tozalash.himoya_royxati(), tozalash.RUXSAT_ILDIZLARI)
    assert stat["txt"] == (10 + 70 + 80, 3)
    assert stat["bin"] == (3000, 1)
    assert stat[""] == (60, 1)  # .git/obj — kengaytmasiz
