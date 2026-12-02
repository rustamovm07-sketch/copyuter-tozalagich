# -*- coding: utf-8 -*-
"""
ui.py — konsol interfeysi yordamchilari.

Ranglar, jadvallar, progress-bar, menyular va foydalanuvchi bilan
savol-javob funksiyalari shu yerda. Dasturdagi barcha matnlar o'zbek tilida.
"""
import os
import re
import shutil
import sys
import time
import unicodedata
from datetime import datetime

# ------------------------------------------------------------------ Ranglar
QAYTA = "\033[0m"
QALIN = "\033[1m"
QIZIL = "\033[91m"
YASHIL = "\033[92m"
SARIQ = "\033[93m"
KOK = "\033[94m"
HAVO = "\033[96m"
KULRANG = "\033[90m"

def konsol_mi():
    """Chiqish haqiqiy konsolgami? (pythonw bilan ishga tushganda sys.stdout None bo'ladi.)"""
    try:
        return bool(sys.stdout) and sys.stdout.isatty()
    except (AttributeError, ValueError):
        return False


RANG_YOQIQ = konsol_mi() and not os.environ.get("NO_COLOR")
_ANSI = re.compile(r"\033\[[0-9;?]*[A-Za-z]")


def konsolni_tayyorla():
    """UTF-8 va rang (ANSI) qo'llab-quvvatlashini yoqadi (ayniqsa Windows uchun)."""
    for oqim in (sys.stdout, sys.stderr):
        try:
            oqim.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if os.name == "nt":
        os.system("")  # Windows 10+ konsolida ANSI ranglarini yoqadi


def rangsiz_qil():
    """Ranglarni o'chiradi (--rangsiz parametri uchun)."""
    global RANG_YOQIQ
    RANG_YOQIQ = False


def rang(matn, *kodlar):
    matn = str(matn)
    if not RANG_YOQIQ or not kodlar:
        return matn
    return "".join(kodlar) + matn + QAYTA


def foiz_rangi(foiz):
    if foiz < 60:
        return YASHIL
    if foiz < 85:
        return SARIQ
    return QIZIL


# ------------------------------------------------------- Matn va formatlash
def korinadigan_kenglik(matn):
    """Ekranda egallaydigan kenglik (ranglar hisobga olinmaydi)."""
    k = 0
    for belgi in _ANSI.sub("", str(matn)):
        if unicodedata.combining(belgi):
            continue
        k += 2 if unicodedata.east_asian_width(belgi) in ("W", "F") else 1
    return k


def tekisla(matn, kenglik, joy="c"):
    """joy: 'c' — chapga, 'o' — o'ngga, 'm' — markazga."""
    matn = str(matn)
    bosh = max(0, kenglik - korinadigan_kenglik(matn))
    if joy == "o":
        return " " * bosh + matn
    if joy == "m":
        chap = bosh // 2
        return " " * chap + matn + " " * (bosh - chap)
    return matn + " " * bosh


def qisqartir(matn, kenglik):
    """Uzun matnni o'rtasidan qisqartiradi: C:\\Users\\...\\fayl.txt"""
    matn = str(matn)
    if len(matn) <= kenglik:
        return matn
    if kenglik <= 6:
        return matn[:kenglik]
    chap = (kenglik - 3) // 3
    ong = kenglik - 3 - chap
    return matn[:chap] + "..." + matn[-ong:]


def hajm(bayt):
    bayt = float(bayt)
    for birlik in ("bayt", "KB", "MB", "GB", "TB"):
        if abs(bayt) < 1024 or birlik == "TB":
            if birlik == "bayt":
                return f"{int(bayt)} bayt"
            return f"{bayt:.1f} {birlik}"
        bayt /= 1024


def son(n):
    """12345 -> '12 345'"""
    return f"{int(n):,}".replace(",", " ")


def davomiylik(sekund):
    sekund = int(sekund)
    kun, sekund = divmod(sekund, 86400)
    soat, sekund = divmod(sekund, 3600)
    daqiqa, sekund = divmod(sekund, 60)
    qismlar = []
    if kun:
        qismlar.append(f"{kun} kun")
    if soat:
        qismlar.append(f"{soat} soat")
    if daqiqa:
        qismlar.append(f"{daqiqa} daqiqa")
    if not qismlar:
        qismlar.append(f"{sekund} soniya")
    return " ".join(qismlar)


def sana(vaqt):
    try:
        return datetime.fromtimestamp(vaqt).strftime("%Y-%m-%d %H:%M")
    except (OverflowError, OSError, ValueError):
        return "—"


def bar(foiz, uzunlik=24):
    foiz = max(0.0, min(100.0, float(foiz)))
    tola = int(round(uzunlik * foiz / 100.0))
    return rang("█" * tola, foiz_rangi(foiz)) + rang("░" * (uzunlik - tola), KULRANG)


def terminal_kengligi():
    return shutil.get_terminal_size((100, 30)).columns - 1


# ------------------------------------------------------------ Chiqarish
def ekranni_tozala():
    if konsol_mi():
        os.system("cls" if os.name == "nt" else "clear")


def sarlavha(matn, kenglik=60):
    kenglik = max(kenglik, korinadigan_kenglik(matn) + 6)
    ichki = kenglik - 2
    print()
    print(rang("╔" + "═" * ichki + "╗", HAVO))
    print(rang("║", HAVO) + rang(tekisla(matn, ichki, "m"), QALIN) + rang("║", HAVO))
    print(rang("╚" + "═" * ichki + "╝", HAVO))


def bolim(matn):
    print()
    print(rang("── " + matn + " ", QALIN, HAVO) + rang("─" * max(3, 56 - len(matn)), KULRANG))


def muvaffaqiyat(matn):
    print(rang("[OK] ", YASHIL, QALIN) + str(matn))


def xato(matn):
    print(rang("[XATO] ", QIZIL, QALIN) + str(matn))


def diqqat(matn):
    print(rang("[DIQQAT] ", QIZIL, QALIN) + str(matn))


def ogoh(matn):
    print(rang("[!] ", SARIQ, QALIN) + str(matn))


def info(matn):
    print(rang("[i] ", KOK, QALIN) + str(matn))


def jadval(sarlavhalar, qatorlar, tekislash=None, moslash=None):
    """
    Oddiy jadval chizadi.
    tekislash — har ustun uchun 'c' (chap) yoki 'o' (o'ng).
    moslash   — ekranga sig'masa qisqartiriladigan ustun raqami (masalan, fayl yo'li).
    """
    n = len(sarlavhalar)
    tekislash = tekislash or ["c"] * n
    qatorlar = [[str(x) for x in q] for q in qatorlar]
    kenglik = [korinadigan_kenglik(s) for s in sarlavhalar]
    for q in qatorlar:
        for i, x in enumerate(q):
            kenglik[i] = max(kenglik[i], korinadigan_kenglik(x))
    ajratgich = " │ "
    jami = 2 + sum(kenglik) + len(ajratgich) * (n - 1)
    oyna = terminal_kengligi()
    if moslash is not None and jami > oyna:
        kenglik[moslash] = max(12, kenglik[moslash] - (jami - oyna))

    def chiz(katakchalar, qalin=False):
        qismlar = []
        for i, x in enumerate(katakchalar):
            if i == moslash:
                x = qisqartir(x, kenglik[i])
            qismlar.append(tekisla(x, kenglik[i], tekislash[i]))
        satr = ("  " + ajratgich.join(qismlar)).rstrip()
        return rang(satr, QALIN) if qalin else satr

    print(chiz([str(s) for s in sarlavhalar], True))
    print(rang("  " + "─┼─".join("─" * k for k in kenglik), KULRANG))
    for q in qatorlar:
        print(chiz(q))


# ---------------------------------------------------- Holat va progress
_oxirgi_holat = [0.0]


def holat(matn, majburiy=False):
    """Bir qatorda yangilanib turadigan holat xabari (faqat haqiqiy konsolda)."""
    hozir = time.time()
    if not majburiy and hozir - _oxirgi_holat[0] < 0.1:
        return
    _oxirgi_holat[0] = hozir
    if not konsol_mi():
        return
    k = terminal_kengligi() - 1
    matn = str(matn)
    if korinadigan_kenglik(matn) > k:
        matn = qisqartir(_ANSI.sub("", matn), k)
    sys.stdout.write("\r" + tekisla(matn, k) + "\r")
    sys.stdout.flush()


def holat_tozala():
    if konsol_mi():
        sys.stdout.write("\r" + " " * terminal_kengligi() + "\r")
        sys.stdout.flush()


def progress(joriy, jami, matn="", majburiy=False):
    foiz = (joriy * 100.0 / jami) if jami else 100.0
    holat(f"{bar(foiz, 24)} {foiz:5.1f}%  {matn}", majburiy)


# ------------------------------------------------------------- Kiritish
def normallash(matn):
    """Kichik harfga o'tkazadi va turli apostrof belgilarini bittaga keltiradi."""
    for belgi in ("ʻ", "ʼ", "’", "‘", "`", "´"):
        matn = matn.replace(belgi, "'")
    return matn.strip().lower()


def _oqi():
    try:
        # Ba'zi konsollar (masalan, PowerShell quvuri) boshiga BOM belgisini qo'shadi
        return input().replace("﻿", "")
    except EOFError:
        raise KeyboardInterrupt


def kirit(savol, standart=None):
    belgi = f" [{standart}]" if standart not in (None, "") else ""
    sys.stdout.write(rang("» ", HAVO, QALIN) + savol + belgi + ": ")
    sys.stdout.flush()
    javob = _oqi().strip()
    if javob == "" and standart is not None:
        return str(standart)
    return javob


_HA = {"ha", "h", "xa", "yes", "ha."}
_YOQ = {"yoq", "yo'q", "y", "n", "no", "yoq."}


def ha_yoq(savol, standart=False):
    belgi = "[HA/yo'q]" if standart else "[ha/YO'Q]"
    while True:
        sys.stdout.write(rang("? ", SARIQ, QALIN) + savol + " " + belgi + ": ")
        sys.stdout.flush()
        javob = normallash(_oqi())
        if javob == "":
            return standart
        if javob in _HA:
            return True
        if javob in _YOQ:
            return False
        xato("Iltimos, 'ha' yoki 'yo'q' deb javob bering.")


def menyu(punktlar, savol="Tanlang"):
    """punktlar: [(kalit, matn), ...]. Tanlangan kalitni qaytaradi."""
    print()
    for kalit, matn in punktlar:
        print("  " + rang(tekisla(kalit, 2, "o"), SARIQ, QALIN) + ") " + matn)
    print()
    kalitlar = {k for k, _ in punktlar}
    while True:
        javob = kirit(savol).lower()
        if javob in kalitlar:
            return javob
        xato("Bunday band yo'q. Ro'yxatdagi raqamlardan birini kiriting.")


def butun_son_kirit(savol, standart, minimal=0):
    while True:
        javob = kirit(savol, standart)
        try:
            qiymat = int(float(javob.replace(",", ".")))
            if qiymat >= minimal:
                return qiymat
        except ValueError:
            pass
        xato(f"Iltimos, {minimal} yoki undan katta butun son kiriting.")


def raqamlarni_ol(matn, maks):
    """
    '1,3,5-8' -> {1, 3, 5, 6, 7, 8};  'hammasi' -> {1..maks}.
    Noto'g'ri kiritilsa None qaytaradi.
    """
    matn = normallash(matn)
    if matn in ("hammasi", "hamma", "all", "*"):
        return set(range(1, maks + 1))
    natija = set()
    for qism in re.split(r"[,\s;]+", matn):
        if not qism:
            continue
        if "-" in qism:
            a, _, b = qism.partition("-")
            if not (a.isdigit() and b.isdigit()):
                return None
            a, b = int(a), int(b)
            if a > b:
                a, b = b, a
            natija.update(range(a, b + 1))
        elif qism.isdigit():
            natija.add(int(qism))
        else:
            return None
    if not natija or any(n < 1 or n > maks for n in natija):
        return None
    return natija


def enter_kuting():
    print()
    kirit("Davom etish uchun Enter bosing")
