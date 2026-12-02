# -*- coding: utf-8 -*-
"""
dublikat.py — takroriy (bir xil) fayllarni topish va tozalash.

Qidirish usuli (tez va ishonchli):
  1) fayllar hajmi bo'yicha guruhlanadi (hajmi har xil fayl dublikat bo'la olmaydi);
  2) bir xil hajmdagilarning boshi va oxiri xeshlanadi;
  3) hali ham mos kelganlari to'liq (BLAKE2) xeshlanadi.
Natijada faqat mazmuni 100% bir xil bo'lgan fayllar "dublikat" deb topiladi.
"""
import hashlib
import os
import re
from collections import defaultdict
from datetime import datetime

from . import skaner, tozalash, ui
from .tozalash import SOZLAMA, Fayl

QISMAN = 64 * 1024
NUSXA_NAQSHI = re.compile(r"(\(\d+\)|[\s_-]copy\b|copy of|nusxa|копия)", re.IGNORECASE)


def _xesh(yol, hajm, qisman):
    h = hashlib.blake2b(digest_size=20)
    try:
        with open(yol, "rb") as f:
            if qisman:
                h.update(f.read(QISMAN))
                if hajm > 2 * QISMAN:
                    f.seek(-QISMAN, os.SEEK_END)
                    h.update(f.read(QISMAN))
            else:
                while True:
                    blok = f.read(1024 * 1024)
                    if not blok:
                        break
                    h.update(blok)
    except OSError:
        return None
    return h.digest()


def _hardlinklarsiz(fayllar):
    """Bitta faylning ikkita nomi (hard link) dublikat emas — joy bo'shatmaydi."""
    korilgan, natija = set(), []
    for f in fayllar:
        try:
            st = os.stat(f.yol)
        except OSError:
            continue
        kalit = (st.st_dev, st.st_ino)
        if st.st_ino and kalit in korilgan:
            continue
        korilgan.add(kalit)
        natija.append(f)
    return natija


def dublikatlarni_top(ildizlar, min_bayt):
    """Dublikat guruhlar ro'yxatini qaytaradi: [{'hajm': int, 'fayllar': [Fayl, ...]}, ...]"""
    # ---- 1-bosqich: yig'ish va hajm bo'yicha guruhlash
    ui.bolim("1/3: Fayllar yig'ilmoqda")
    hajm_guruhlari, n = defaultdict(list), 0
    for yol, st in skaner.fayllarni_aylan(ildizlar):
        n += 1
        if n % 200 == 0:
            ui.holat(f"Fayllar ko'rib chiqilmoqda: {ui.son(n)} ta...")
        if st.st_size >= max(min_bayt, 1):
            hajm_guruhlari[st.st_size].append(Fayl(yol, st.st_size, st.st_mtime))
    ui.holat_tozala()

    nomzodlar = {}
    for hajm, fl in hajm_guruhlari.items():
        if len(fl) > 1:
            fl = _hardlinklarsiz(fl)
            if len(fl) > 1:
                nomzodlar[hajm] = fl
    jami_nomzod = sum(len(v) for v in nomzodlar.values())
    ui.info(f"{ui.son(n)} ta fayl ko'rib chiqildi; {ui.son(jami_nomzod)} tasi boshqasi bilan bir xil hajmda.")
    if not nomzodlar:
        return []

    # ---- 2-bosqich: boshi va oxiri bo'yicha tezkor tekshiruv
    ui.bolim("2/3: Tezkor tekshiruv (fayl boshi va oxiri)")
    qisman_guruhlar, k = defaultdict(list), 0
    for hajm, fl in nomzodlar.items():
        for f in fl:
            k += 1
            ui.progress(k, jami_nomzod, os.path.basename(f.yol))
            h = _xesh(f.yol, hajm, True)
            if h:
                qisman_guruhlar[(hajm, h)].append(f)
    ui.holat_tozala()
    qolgan = {kalit: fl for kalit, fl in qisman_guruhlar.items() if len(fl) > 1}

    # ---- 3-bosqich: to'liq xesh (faqat kerak bo'lganlar uchun)
    natija = []
    tekshirish = {}
    for (hajm, h), fl in qolgan.items():
        if hajm <= QISMAN:  # kichik fayl: qisman xesh = to'liq xesh
            natija.append({"hajm": hajm, "fayllar": fl})
        else:
            tekshirish[(hajm, h)] = fl
    if tekshirish:
        jami_bayt = sum(h * len(fl) for (h, _), fl in tekshirish.items())
        ui.bolim(f"3/3: To'liq tekshiruv ({ui.hajm(jami_bayt)} o'qiladi)")
        oqilgan = 0
        for (hajm, _), fl in tekshirish.items():
            toliq = defaultdict(list)
            for f in fl:
                h = _xesh(f.yol, hajm, False)
                oqilgan += hajm
                ui.progress(oqilgan, jami_bayt, os.path.basename(f.yol))
                if h:
                    toliq[h].append(f)
            for fl2 in toliq.values():
                if len(fl2) > 1:
                    natija.append({"hajm": hajm, "fayllar": fl2})
        ui.holat_tozala()
    natija.sort(key=lambda g: g["hajm"] * (len(g["fayllar"]) - 1), reverse=True)
    return natija


# --------------------------------------------------- Qaysi nusxani saqlash
def _saqlash_kaliti(f, usul):
    """Eng kichik kalitli nusxa SAQLANADI."""
    nusxa = 1 if NUSXA_NAQSHI.search(os.path.basename(f.yol)) else 0
    if usul == "eski":
        return (f.vaqt, nusxa, len(f.yol))
    if usul == "yangi":
        return (-f.vaqt, nusxa, len(f.yol))
    return (nusxa, f.vaqt, len(f.yol))  # aqlli: "nusxa"/"(1)" nomlilar oxirida, keyin eng eskisi


def _avtomatik(guruhlar, usul):
    ochiriladi = []
    for g in guruhlar:
        saqla = min(g["fayllar"], key=lambda f: _saqlash_kaliti(f, usul))
        ochiriladi += [f for f in g["fayllar"] if f is not saqla]
    return ochiriladi


def _qolda(guruhlar):
    """Guruhma-guruh qo'lda tanlash. O'chiriladigan fayllar ro'yxatini qaytaradi."""
    ochiriladi = []
    for i, g in enumerate(guruhlar, 1):
        ui.bolim(f"Guruh {i}/{len(guruhlar)}: {len(g['fayllar'])} ta bir xil fayl, har biri {ui.hajm(g['hajm'])}")
        tavsiya = min(g["fayllar"], key=lambda f: _saqlash_kaliti(f, "aqlli"))
        tavsiya_raqam = 1
        for k, f in enumerate(g["fayllar"], 1):
            belgi = ""
            if f is tavsiya:
                tavsiya_raqam = k
                belgi = ui.rang("   ← tavsiya etiladi", ui.YASHIL)
            print(f"  {k}) {f.yol}")
            print(f"     o'zgargan: {ui.sana(f.vaqt)}{belgi}")
        while True:
            javob = ui.normallash(ui.kirit(
                "Qaysi nusxani SAQLAYSIZ? (raqam yoki 1,3; Enter = tavsiya; s = o'tkazish; q = tugatish)"))
            if javob == "q":
                return ochiriladi
            if javob == "s":
                break
            saqlanadi = {tavsiya_raqam} if javob == "" else ui.raqamlarni_ol(javob, len(g["fayllar"]))
            if not saqlanadi:
                ui.xato("Noto'g'ri kiritildi. Kamida bitta nusxani saqlash kerak.")
                continue
            ochiriladi += [f for k, f in enumerate(g["fayllar"], 1) if k not in saqlanadi]
            break
    return ochiriladi


# ----------------------------------------------------------- Hisobot va menyu
def _hisobotni_saqla(guruhlar):
    papka = tozalash.ILOVA_PAPKA / "hisobotlar"
    try:
        papka.mkdir(parents=True, exist_ok=True)
        yol = papka / f"dublikatlar_{datetime.now():%Y%m%d_%H%M%S}.txt"
        with open(str(yol), "w", encoding="utf-8") as f:
            f.write("DUBLIKAT FAYLLAR HISOBOTI\n")
            f.write(f"Sana: {datetime.now():%Y-%m-%d %H:%M}\n\n")
            for i, g in enumerate(guruhlar, 1):
                f.write(f"[{i}] {len(g['fayllar'])} ta nusxa, har biri {ui.hajm(g['hajm'])}\n")
                for fayl in g["fayllar"]:
                    f.write(f"    {fayl.yol}\n")
                f.write("\n")
        ui.muvaffaqiyat(f"Hisobot saqlandi: {yol}")
    except OSError as e:
        ui.xato(f"Hisobotni saqlab bo'lmadi: {e}")


def _jadvalni_korsat(guruhlar, soni=15):
    qatorlar = []
    for i, g in enumerate(guruhlar[:soni], 1):
        qatorlar.append([i, len(g["fayllar"]), ui.hajm(g["hajm"]),
                         ui.hajm(g["hajm"] * (len(g["fayllar"]) - 1)),
                         os.path.basename(g["fayllar"][0].yol)])
    ui.jadval(["#", "Nusxa", "Har biri", "Ortiqcha", "Fayl nomi"], qatorlar,
              ["o", "o", "o", "o", "c"], moslash=4)
    if len(guruhlar) > soni:
        print(f"  ... va yana {ui.son(len(guruhlar) - soni)} ta guruh (ortiqcha joy kamayish tartibida)")


def _tozalashni_bajar(ochiriladi, saqlanadigan):
    """Tanlangan nusxalarni ko'rsatadi va tozalaydi. Qaytaradi: (bajarildimi, bo'shagan_joy)."""
    if not ochiriladi:
        ui.info("Tozalanadigan nusxa tanlanmadi.")
        return False, 0
    ui.bolim("Tozalash rejasi")
    print(f"  Saqlanadi : {ui.son(saqlanadigan)} ta fayl (har guruhdan kamida bittasi)")
    print(f"  Tozalanadi: {ui.son(len(ochiriladi))} ta nusxa, {ui.hajm(sum(f.hajm for f in ochiriladi))}")
    kenglik = ui.terminal_kengligi() - 8
    print("\n  Misol uchun, tozalanadiganlardan ba'zilari:")
    for f in ochiriladi[:6]:
        print("   - " + ui.qisqartir(f.yol, kenglik))
    if len(ochiriladi) > 6:
        print(f"   ... va yana {ui.son(len(ochiriladi) - 6)} ta")
    joy = tozalash.tozalash_jarayoni(ochiriladi, "Dublikat fayllar", "karantin")
    bajarildi = any(not os.path.lexists(f.yol) for f in ochiriladi)
    return bajarildi, joy


def _natijalar_menyusi(guruhlar):
    while True:
        ortiqcha_soni = sum(len(g["fayllar"]) - 1 for g in guruhlar)
        ortiqcha_hajm = sum(g["hajm"] * (len(g["fayllar"]) - 1) for g in guruhlar)
        ui.bolim("Natija")
        print(f"  Dublikat guruhlar : {ui.son(len(guruhlar))} ta")
        print(f"  Ortiqcha nusxalar : {ui.son(ortiqcha_soni)} ta")
        print(f"  Behuda band joy   : {ui.rang(ui.hajm(ortiqcha_hajm), ui.QALIN, ui.SARIQ)}\n")
        _jadvalni_korsat(guruhlar)
        tanlov = ui.menyu([
            ("1", "Aqlli tozalash: har guruhda bitta asl nusxa qoladi, (1)/copy nomlilari tozalanadi (tavsiya)"),
            ("2", "Har guruhda eng ESKI nusxa qoladi, qolganlari tozalanadi"),
            ("3", "Har guruhda eng YANGI nusxa qoladi, qolganlari tozalanadi"),
            ("4", "Qo'lda tanlash (guruhma-guruh)"),
            ("5", "Guruhni batafsil ko'rish"),
            ("6", "Hisobotni faylga saqlash (.txt)"),
            ("0", "Orqaga"),
        ])
        if tanlov == "0":
            return 0
        if tanlov == "5":
            raqam = ui.butun_son_kirit("Guruh raqami", 1, 1)
            if raqam > len(guruhlar):
                ui.xato("Bunday guruh yo'q.")
                continue
            g = guruhlar[raqam - 1]
            ui.bolim(f"Guruh {raqam}: har biri {ui.hajm(g['hajm'])}")
            for f in g["fayllar"]:
                print(f"  • {f.yol}\n    o'zgargan: {ui.sana(f.vaqt)}")
            continue
        if tanlov == "6":
            _hisobotni_saqla(guruhlar)
            continue
        if tanlov == "4":
            ochiriladi = _qolda(guruhlar)
        else:
            ochiriladi = _avtomatik(guruhlar, {"1": "aqlli", "2": "eski", "3": "yangi"}[tanlov])
        bajarildi, joy = _tozalashni_bajar(ochiriladi, len(guruhlar))
        if bajarildi:
            ui.info("Natijalar eskirdi — yangi tekshiruv uchun dublikat qidirishni qaytadan ishga tushiring.")
            return joy


def dublikat_menyusi(ildizlar=None):
    ui.sarlavha("DUBLIKAT (TAKRORIY) FAYLLAR")
    if ildizlar is None:
        ildizlar = skaner.papka_tanlash()
        if not ildizlar:
            return 0
    min_kb = SOZLAMA["dublikat_min_kb"]
    ui.info(f"{ui.son(min_kb)} KB dan kichik fayllar hisobga olinmaydi (Sozlamalarda o'zgartirish mumkin).")
    ui.ogoh("Dasturlash loyihalari va dastur papkalaridagi dublikatlarni o'chirmang — ular kerak bo'lishi mumkin.")
    guruhlar = dublikatlarni_top(ildizlar, min_kb * 1024)
    if not guruhlar:
        ui.muvaffaqiyat("Dublikat fayllar topilmadi.")
        return 0
    return _natijalar_menyusi(guruhlar)
