# -*- coding: utf-8 -*-
"""
tarmoq.py — internet va tarmoq asboblari (3.0):

  • internet_testi()   — mashhur saytlargacha kechikish (ping) va DNS tezligi
  • yuklash_tezligi()  — internetdan yuklab olish tezligi (Mbit/s)
  • dns_tozala()       — DNS keshini tozalash (sayt ochilmay qolganda yordam beradi)
  • ip_malumoti()      — lokal va tashqi IP manzil

Bu funksiyalar faqat foydalanuvchi tugmani bosganda tarmoqqa murojaat qiladi.
"""
import os
import socket
import subprocess
import sys
import time
import urllib.request

WINDOWS = os.name == "nt"
_YASHIRIN = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}
_UA = {"User-Agent": "KompyuterTozalagich/3.0"}

SERVERLAR = [
    ("Google", "www.google.com"),
    ("Cloudflare", "1.1.1.1"),
    ("YouTube", "www.youtube.com"),
    ("Telegram", "api.telegram.org"),
    ("Microsoft", "www.microsoft.com"),
]
TEZLIK_MANZILI = "https://speed.cloudflare.com/__down?bytes={bayt}"


def ping(xost, port=443, kutish=3.0):
    """TCP ulanish vaqti (ms) yoki ulanib bo'lmasa None. Oddiy ping'dan farqli, administrator talab qilmaydi."""
    t = time.perf_counter()
    try:
        with socket.create_connection((xost, port), timeout=kutish):
            return (time.perf_counter() - t) * 1000.0
    except OSError:
        return None


def dns_vaqti(xost):
    t = time.perf_counter()
    try:
        socket.getaddrinfo(xost, 443)
        return (time.perf_counter() - t) * 1000.0
    except OSError:
        return None


def internet_testi():
    """[{'nom', 'xost', 'dns_ms', 'ping_ms'}] — har biri uchun uch o'lchovning eng yaxshisi."""
    natija = []
    for nom, xost in SERVERLAR:
        dns = dns_vaqti(xost)
        olchovlar = [p for p in (ping(xost) for _ in range(3)) if p is not None]
        natija.append({"nom": nom, "xost": xost, "dns_ms": dns,
                       "ping_ms": min(olchovlar) if olchovlar else None})
    return natija


def baho(ping_ms):
    if ping_ms is None:
        return "ulanib bo'lmadi"
    if ping_ms < 40:
        return "a'lo"
    if ping_ms < 100:
        return "yaxshi"
    if ping_ms < 200:
        return "o'rtacha"
    return "sekin"


def yuklash_tezligi(bayt=25_000_000, vaqt_chegarasi=20.0):
    """
    Qaytaradi: {'mbit': Mbit/s, 'bayt': yuklangan, 'soniya'} yoki xato bo'lsa {'xato': matn}.
    Juda sekin ulanishda vaqt_chegarasi soniyadan keyin to'xtaydi va shu paytgacha o'lchangani hisoblanadi.
    """
    so_rov = urllib.request.Request(TEZLIK_MANZILI.format(bayt=int(bayt)), headers=_UA)
    yuklandi = 0
    try:
        with urllib.request.urlopen(so_rov, timeout=10) as javob:
            t = time.perf_counter()
            while True:
                blok = javob.read(256 * 1024)
                if not blok:
                    break
                yuklandi += len(blok)
                if time.perf_counter() - t > vaqt_chegarasi:
                    break
            soniya = max(time.perf_counter() - t, 1e-6)
    except OSError as e:
        return {"xato": f"Tezlikni o'lchab bo'lmadi: {getattr(e, 'reason', e)}"}
    if yuklandi < 100_000:
        return {"xato": "Yetarli ma'lumot yuklab olinmadi."}
    return {"mbit": yuklandi * 8 / soniya / 1e6, "bayt": yuklandi, "soniya": soniya}


def dns_tozala():
    """Qaytaradi: (muvaffaqiyat, xabar)."""
    if WINDOWS:
        buyruq = ["ipconfig", "/flushdns"]
    elif sys.platform == "darwin":
        buyruq = ["dscacheutil", "-flushcache"]
    else:
        buyruq = ["resolvectl", "flush-caches"]
    try:
        r = subprocess.run(buyruq, capture_output=True, timeout=20, **_YASHIRIN)
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"DNS keshini tozalab bo'lmadi: {e}"
    if r.returncode == 0:
        return True, "DNS keshi tozalandi. Saytlar manzili qaytadan aniqlanadi."
    return False, "DNS keshini tozalab bo'lmadi (Administrator kerak bo'lishi mumkin)."


def ip_malumoti(tashqi=True):
    """{'kompyuter', 'lokal': [ip...], 'tashqi': ip yoki None}"""
    lokal = []
    try:
        import psutil
        for nom, manzillar in psutil.net_if_addrs().items():
            for a in manzillar:
                if a.family == socket.AF_INET and not a.address.startswith(("127.", "169.254.")):
                    lokal.append(f"{a.address}  ({nom})")
    except Exception:  # noqa: BLE001
        try:
            lokal.append(socket.gethostbyname(socket.gethostname()))
        except OSError:
            pass
    tashqi_ip = None
    if tashqi:
        try:
            with urllib.request.urlopen(urllib.request.Request("https://api.ipify.org", headers=_UA),
                                        timeout=8) as j:
                tashqi_ip = j.read(64).decode("ascii", "replace").strip()
        except OSError:
            pass
    return {"kompyuter": socket.gethostname(), "lokal": lokal, "tashqi": tashqi_ip}
