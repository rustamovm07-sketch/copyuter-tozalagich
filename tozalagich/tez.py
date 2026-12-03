# -*- coding: utf-8 -*-
"""
tez.py — C++ tezkor disk skaneriga (_tez.dll) ko'prik.

DLL topilmasa yoki Windows bo'lmasa MAVJUD = False bo'ladi va dastur avvalgi
Python kodi bilan ishlayveradi. Majburan o'chirish (masalan, solishtirish uchun):
    KOMPYUTER_TOZALAGICH_TEZ=0
DLL manbasi: cpp/tez.cpp, yig'ish: cpp/yigish.bat
"""
import ctypes
import os
import threading
from collections import namedtuple

# os.stat_result o'rniga yengil obyekt (skanerlar faqat shu maydonlarni ishlatadi)
TezStat = namedtuple("TezStat", ["st_size", "st_mtime", "st_uid"])

_VERSIYA = 2
_BUFER = 1 << 18  # 256 K belgi


def _yukla():
    if os.name != "nt" or os.environ.get("KOMPYUTER_TOZALAGICH_TEZ") == "0":
        return None
    yol = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_tez.dll")
    if not os.path.exists(yol):
        return None
    try:
        d = ctypes.CDLL(yol)
        if d.tez_versiya() != _VERSIYA:
            return None
    except (OSError, AttributeError):
        return None
    w, i, ll, p = ctypes.c_wchar_p, ctypes.c_int, ctypes.c_longlong, ctypes.c_void_p
    d.tez_ochish.argtypes = [w, w, w, w, i, i]
    d.tez_ochish.restype = p
    d.tez_keyingi.argtypes = [p, w, i]
    d.tez_keyingi.restype = i
    d.tez_yopish.argtypes = [p]
    d.tez_yopish.restype = None
    d.tez_papka_hajmi.argtypes = [w, w, w, ctypes.POINTER(ll), ctypes.POINTER(i)]
    d.tez_papka_hajmi.restype = ll
    d.tez_eng_kattalar.argtypes = [w, w, w, w, i, i, ll, ctypes.c_double, i, i, w, i]
    d.tez_eng_kattalar.restype = i
    d.tez_kengaytmalar.argtypes = [w, w, w, w, i, i, w, i, ctypes.POINTER(i)]
    d.tez_kengaytmalar.restype = i
    return d


_dll = _yukla()
MAVJUD = _dll is not None


def _q(royxat):
    return "|".join(royxat)


def _yozuvlar(matn):
    """'yo'l\\x1fhajm\\x1fvaqt\\n' yozuvlarini ajratadi."""
    for satr in matn.split("\n"):
        if satr:
            yol, hajm, vaqt = satr.rsplit("\x1f", 2)
            yield yol, int(hajm), float(vaqt)


class _Kuzatuvchi:
    """Python'dagi toxtat() funksiyasini C++ o'qiy oladigan bayroqqa aylantiradi."""

    def __init__(self, toxtat):
        self.bayroq = ctypes.c_int(0)
        self._tugadi = threading.Event()
        self._oqim = None
        if toxtat is not None:
            def kuzat():
                while not self._tugadi.wait(0.1):
                    if toxtat():
                        self.bayroq.value = 1
                        return
            self._oqim = threading.Thread(target=kuzat, daemon=True)
            self._oqim.start()

    def __enter__(self):
        return ctypes.byref(self.bayroq)

    def __exit__(self, *a):
        self._tugadi.set()


def aylan(ildizlar, chetlash, himoya, ruxsat, yashirin_otkaz, tekshir_himoya):
    """(yo'l, TezStat) generatori — skaner.fayllarni_aylan bilan bir xil natija."""
    h = _dll.tez_ochish(_q(ildizlar), _q(chetlash), _q(himoya), _q(ruxsat),
                        int(yashirin_otkaz), int(tekshir_himoya))
    if not h:
        return
    buf = ctypes.create_unicode_buffer(_BUFER)
    try:
        while True:
            n = _dll.tez_keyingi(h, buf, _BUFER)
            if n <= 0:
                break
            for yol, hajm, vaqt in _yozuvlar(ctypes.wstring_at(buf, n)):
                yield yol, TezStat(hajm, vaqt, 0)
    finally:
        _dll.tez_yopish(h)


def papka_hajmi(yol, himoya, ruxsat, toxtat=None):
    """Qaytaradi: (hajm_bayt, fayllar_soni)."""
    soni = ctypes.c_longlong(0)
    with _Kuzatuvchi(toxtat) as bayroq:
        hajm = _dll.tez_papka_hajmi(yol, _q(himoya), _q(ruxsat), ctypes.byref(soni), bayroq)
    return hajm, soni.value


def eng_kattalar(ildizlar, chetlash, himoya, ruxsat, soni, min_hajm=0, eski_chegara=None, bosh_emas=False):
    """Qaytaradi: [(yo'l, hajm, vaqt)] — hajm kamayish tartibida."""
    buf = ctypes.create_unicode_buffer(_BUFER * 4)
    n = _dll.tez_eng_kattalar(_q(ildizlar), _q(chetlash), _q(himoya), _q(ruxsat), 1, 1,
                              int(min_hajm), float(eski_chegara or 0), int(bosh_emas), int(soni),
                              buf, len(buf))
    return list(_yozuvlar(ctypes.wstring_at(buf, n))) if n > 0 else []


def kengaytmalar(ildizlar, himoya, ruxsat, toxtat=None):
    """Qaytaradi: {kengaytma: (hajm, soni)} — kengaytma kichik harfda, nuqtasiz ('' — kengaytmasiz)."""
    buf = ctypes.create_unicode_buffer(_BUFER * 8)
    with _Kuzatuvchi(toxtat) as bayroq:
        n = _dll.tez_kengaytmalar(_q(ildizlar), "", _q(himoya), _q(ruxsat), 0, 1, buf, len(buf), bayroq)
    natija = {}
    for satr in ctypes.wstring_at(buf, n).split("\n") if n > 0 else []:
        if satr:
            k, hajm, soni = satr.rsplit("\x1f", 2)
            natija[k] = (int(hajm), int(soni))
    return natija
