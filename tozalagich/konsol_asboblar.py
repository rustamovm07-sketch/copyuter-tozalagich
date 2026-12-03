# -*- coding: utf-8 -*-
"""
konsol_asboblar.py — 3.0 asboblarining konsol menyulari (asosiy menyu → 17).

Asl mantiq asboblar.py, tarmoq.py, rejalashtirish.py va skaner.py da; bu yerda faqat
konsolda ko'rsatish va savol-javob.
"""
import os
from pathlib import Path

from . import asboblar, rejalashtirish, skaner, tarmoq, tozalash, ui


def _yol_kirit(savol, standart=None):
    yol = ui.kirit(savol, standart)
    yol = (yol or "").strip().strip('"').strip("'")
    return os.path.abspath(os.path.expanduser(yol)) if yol else None


# ------------------------------------------------------------- 1. Tezlashtirish
def tezlashtirish_menyusi():
    ui.sarlavha("BIR BOSISHDA TEZLASHTIRISH")
    print("""
  Quyidagilar bajariladi (shaxsiy fayllarga tegilmaydi):
    • operativ xotira (RAM) bo'shatiladi
    • vaqtinchalik fayllar, xato hisobotlari, DirectX/GPU va eskiz keshlari o'chiriladi
    • DNS keshi yangilanadi
    • (ixtiyoriy) quvvat rejimi «Yuqori unumdorlik»ga o'tkaziladi""")
    if not ui.ha_yoq("Boshlaymizmi?", True):
        return
    quvvat = ui.ha_yoq("Quvvat rejimini ham «Yuqori unumdorlik»ga o'tkazaymi?", False)
    n = rejalashtirish.tezlashtir(quvvat=quvvat, bosqich=lambda m: ui.holat(m, majburiy=True))
    ui.holat_tozala()
    ui.bolim("Natija")
    for nom, ok, matn in n["qadamlar"]:
        (ui.muvaffaqiyat if ok else ui.xato)(f"{nom}: {matn}")
    print()
    ui.muvaffaqiyat(f"Jami: diskda {ui.hajm(n['disk'])}, operativ xotirada {ui.hajm(n['ram'])} bo'shadi.")


# --------------------------------------------------------- 2. Disk salomatligi
def disk_salomatligi_menyusi():
    ui.sarlavha("DISK SALOMATLIGI")
    print("  Tekshirilmoqda...")
    disklar = asboblar.disk_salomatligi()
    if not disklar:
        ui.info("Disk ma'lumotini olib bo'lmadi (faqat Windows 8 va undan yangilarida ishlaydi).")
        return
    ranglar = {"ok": ui.YASHIL, "ogoh": ui.SARIQ, "xavf": ui.QIZIL}
    qatorlar = [[d["nom"], d["turi"], d["ulanish"], ui.hajm(d["hajm"]),
                 ui.rang(d["holat"], ranglar.get(d["daraja"], ui.KULRANG)),
                 f"{d['harorat']}°C" if d["harorat"] else "—",
                 f"{d['eskirish']}%" if d["eskirish"] is not None else "—"] for d in disklar]
    ui.jadval(["Disk", "Turi", "Ulanish", "Hajmi", "Holati", "Harorat", "Eskirish"], qatorlar,
              ["c", "c", "c", "o", "c", "o", "o"], moslash=0)
    if any(d["daraja"] in ("ogoh", "xavf") for d in disklar):
        ui.ogoh("Diskda muammo bor — muhim fayllaringizdan zudlik bilan zaxira nusxa oling!")
    else:
        ui.muvaffaqiyat("Barcha disklar sog'lom.")
    if not tozalash.admin_mi():
        ui.info("Harorat va eskirish ko'pincha faqat Administrator rejimida ko'rinadi.")


# ------------------------------------------------------ 3. O'rnatilgan dasturlar
def dasturlar_menyusi():
    royxat = asboblar.ornatilgan_dasturlar()
    if not royxat:
        ui.info("Dasturlar ro'yxatini o'qib bo'lmadi (faqat Windowsda).")
        return
    qidiruv = ""
    while True:
        ui.sarlavha("O'RNATILGAN DASTURLAR")
        korinadi = [d for d in royxat if qidiruv in d["nom"].lower() or qidiruv in d["nashriyot"].lower()]
        korinadi.sort(key=lambda d: d["hajm"], reverse=True)
        qatorlar = [[i, d["nom"], d["versiya"], d["sana"], ui.hajm(d["hajm"]) if d["hajm"] else "—"]
                    for i, d in enumerate(korinadi[:60], 1)]
        ui.jadval(["#", "Dastur", "Versiya", "O'rnatilgan", "Hajmi"], qatorlar, ["o", "c", "c", "c", "o"], moslash=1)
        print(f"\n  {len(korinadi)} ta dastur" + (f" («{qidiruv}» bo'yicha)" if qidiruv else "")
              + (" — eng kattalari 60 tasi ko'rsatildi" if len(korinadi) > 60 else ""))
        javob = ui.kirit("Raqam — o'chirish, matn — qidirish, Enter — orqaga")
        if not javob:
            return
        if javob.isdigit():
            n = int(javob)
            if not 1 <= n <= min(60, len(korinadi)):
                ui.xato("Bunday raqam yo'q.")
                continue
            d = korinadi[n - 1]
            if ui.ha_yoq(f"«{d['nom']}» o'chirilsinmi? (dasturning o'z o'chirish oynasi ochiladi)"):
                ok, xabar = asboblar.dasturni_ochir(d)
                (ui.muvaffaqiyat if ok else ui.xato)(xabar)
                ui.enter_kuting()
        else:
            qidiruv = javob.strip().lower()


# ---------------------------------------------------------- 4. Fayl maydalagich
def maydalagich_menyusi():
    ui.sarlavha("FAYL MAYDALAGICH")
    print("""
  Fayl ustiga tasodifiy ma'lumot yozilib, so'ng o'chiriladi — uni HECH QANDAY
  dastur qayta tiklay olmaydi. Karantinga ham tushmaydi. Ehtiyot bo'ling!
  (SSD disklarda texnik sabablarga ko'ra 100% kafolat yo'q.)""")
    yollar = []
    while True:
        yol = _yol_kirit("Fayl yoki papka yo'li (Enter — tugatish)")
        if not yol:
            break
        if not os.path.lexists(yol):
            ui.xato("Bunday fayl yoki papka topilmadi.")
        elif tozalash.himoyalangan_mi(yol):
            ui.xato("Bu tizim fayli yoki istisno — maydalab bo'lmaydi.")
        else:
            yollar.append(yol)
            ui.info(f"Qo'shildi ({len(yollar)} ta).")
    if not yollar:
        return
    otish = ui.butun_son_kirit("Necha marta ustidan yozilsin (1–7)", 3, 1)
    if not ui.ha_yoq(f"{len(yollar)} ta element QAYTA TIKLAB BO'LMAYDIGAN qilib o'chirilsinmi?"):
        return
    n = asboblar.maydalash(yollar, min(7, otish), progress=lambda i, j: ui.progress(i, j, "maydalanmoqda"))
    ui.holat_tozala()
    tozalash._natijani_korsat(n, "butunlay")


# ---------------------------------------------------------- 5. Maxfiylik izlari
def maxfiylik_menyusi():
    ui.sarlavha("MAXFIYLIK IZLARI")
    print("  Oxirgi ochilgan fayllar ro'yxati, jump list, Office va Explorer keshlari.\n"
          "  Fayllaringizning o'zi o'chirilmaydi — faqat ular haqidagi yozuvlar.")
    skaner.toifalarni_boshqar(skaner.maxfiylik_skanerla())


# --------------------------------------------------------- 6. Internet va tarmoq
def internet_menyusi():
    while True:
        ui.sarlavha("INTERNET VA TARMOQ")
        tanlov = ui.menyu([
            ("1", "Saytlargacha kechikish (ping)"),
            ("2", "Internet tezligini o'lchash (~25 MB yuklanadi)"),
            ("3", "DNS keshini tozalash"),
            ("4", "IP manzillar"),
            ("0", "Orqaga"),
        ])
        if tanlov == "0":
            return
        if tanlov == "1":
            print("  O'lchanmoqda...")
            qatorlar = []
            for x in tarmoq.internet_testi():
                qatorlar.append([x["nom"], x["xost"], f"{x['dns_ms']:.0f} ms" if x["dns_ms"] is not None else "—",
                                 f"{x['ping_ms']:.0f} ms" if x["ping_ms"] is not None else "—",
                                 tarmoq.baho(x["ping_ms"])])
            ui.jadval(["Sayt", "Manzil", "DNS", "Ping", "Baho"], qatorlar, ["c", "c", "o", "o", "c"], moslash=1)
        elif tanlov == "2":
            print("  O'lchanmoqda...")
            n = tarmoq.yuklash_tezligi()
            if "xato" in n:
                ui.xato(n["xato"])
            else:
                ui.muvaffaqiyat(f"Yuklab olish tezligi: {n['mbit']:.1f} Mbit/s (≈ {n['mbit'] / 8:.1f} MB/s)")
        elif tanlov == "3":
            ok, xabar = tarmoq.dns_tozala()
            (ui.muvaffaqiyat if ok else ui.xato)(xabar)
        elif tanlov == "4":
            m = tarmoq.ip_malumoti()
            print(f"  Kompyuter: {m['kompyuter']}")
            for ip in m["lokal"]:
                print(f"  Lokal:     {ip}")
            print(f"  Tashqi:    {m['tashqi'] or 'aniqlab bo`lmadi'}")
        ui.enter_kuting()


# ----------------------------------------------------------- 7. Fayl turlari
def fayl_turlari_menyusi():
    ui.sarlavha("FAYL TURLARI TAHLILI")
    yol = _yol_kirit("Tahlil qilinadigan papka", str(Path.home()))
    if not yol or not os.path.isdir(yol):
        ui.xato("Bunday papka topilmadi.")
        return
    print("  Hisoblanmoqda...")
    m = asboblar.fayl_turlari(yol)
    jami = m["jami"] or 1
    ui.bolim(f"Jami: {ui.hajm(m['jami'])}")
    for t in m["turlar"]:
        foiz = t["hajm"] * 100.0 / jami
        print(f"  {ui.tekisla(t['tur'], 15)} {ui.bar(foiz, 24)} {ui.tekisla(ui.hajm(t['hajm']), 10, 'o')}"
              f"  {foiz:5.1f}%   {ui.son(t['soni'])} ta")
    ui.bolim("Eng ko'p joy egallagan kengaytmalar")
    ui.jadval(["Kengaytma", "Hajmi", "Fayllar"],
              [["." + k if not k.startswith("(") else k, ui.hajm(h), ui.son(s)] for k, h, s in m["kengaytmalar"][:15]],
              ["c", "o", "o"])


# ----------------------------------------------------------- 8. Quvvat rejimi
def quvvat_menyusi():
    ui.sarlavha("QUVVAT REJIMI")
    rejimlar = asboblar.quvvat_rejimlari()
    if not rejimlar:
        ui.info("Quvvat rejimlarini o'qib bo'lmadi (faqat Windowsda).")
        return
    for i, r in enumerate(rejimlar, 1):
        print(f"  {i}. {r['nom']}" + (ui.rang("   ← faol", ui.YASHIL) if r["faol"] else ""))
    print(f"  {len(rejimlar) + 1}. Yuqori unumdorlik (yashirin bo'lsa ham yoqiladi)")
    javob = ui.kirit("Raqam (Enter — orqaga)")
    if not javob or not javob.isdigit() or not 1 <= int(javob) <= len(rejimlar) + 1:
        return
    n = int(javob)
    guid = rejimlar[n - 1]["guid"] if n <= len(rejimlar) else asboblar.YUQORI_UNUMDORLIK
    ok, xabar = asboblar.quvvat_rejimini_tanla(guid)
    (ui.muvaffaqiyat if ok else ui.xato)(xabar)


# -------------------------------------------------------- 9. Tiklash nuqtasi
def tiklash_menyusi():
    ui.sarlavha("TIZIMNI TIKLASH NUQTASI")
    if not tozalash.admin_mi():
        ui.ogoh("Buning uchun dasturni Administrator sifatida ishga tushiring.")
        return
    nuqtalar = asboblar.tiklash_nuqtalari()
    if nuqtalar:
        ui.jadval(["Sana", "Tavsif"], [[n["sana"], n["tavsif"]] for n in nuqtalar[-10:]], ["c", "c"], moslash=1)
    tanlov = ui.menyu([("1", "Yangi tiklash nuqtasi yaratish"), ("2", "Tizimni tiklash oynasini ochish"),
                       ("0", "Orqaga")])
    if tanlov == "1":
        print("  Yaratilmoqda (1–2 daqiqa)...")
        ok, xabar = asboblar.tiklash_nuqtasi_yarat()
        (ui.muvaffaqiyat if ok else ui.xato)(xabar)
    elif tanlov == "2":
        ok, xabar = asboblar.tizim_tiklashni_och()
        (ui.muvaffaqiyat if ok else ui.xato)(xabar)


# ============================================================== Menyu
def asboblar_menyusi():
    amallar = {
        "1": tezlashtirish_menyusi, "2": disk_salomatligi_menyusi, "3": dasturlar_menyusi,
        "4": maydalagich_menyusi, "5": maxfiylik_menyusi, "6": internet_menyusi,
        "7": fayl_turlari_menyusi, "8": quvvat_menyusi, "9": tiklash_menyusi,
    }
    while True:
        ui.sarlavha("QO'SHIMCHA ASBOBLAR (3.0)")
        tanlov = ui.menyu([
            ("1", ui.rang("Bir bosishda TEZLASHTIRISH", ui.QALIN)),
            ("2", "Disk salomatligi (SMART, harorat, eskirish)"),
            ("3", "O'rnatilgan dasturlar va ularni o'chirish"),
            ("4", "Fayl maydalagich — qayta tiklab bo'lmaydigan o'chirish"),
            ("5", "Maxfiylik izlarini tozalash"),
            ("6", "Internet tezligi, ping, DNS, IP"),
            ("7", "Fayl turlari tahlili"),
            ("8", "Quvvat rejimi"),
            ("9", "Tizimni tiklash nuqtasi"),
            ("0", "Orqaga"),
        ])
        if tanlov == "0":
            return
        try:
            amallar[tanlov]()
        except KeyboardInterrupt:
            print()
            ui.ogoh("Amal to'xtatildi.")
        ui.enter_kuting()
