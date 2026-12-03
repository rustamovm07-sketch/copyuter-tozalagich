# -*- coding: utf-8 -*-
"""
ilova.py — asosiy menyu, sozlamalar va buyruq qatori parametrlari.

Modullar:
  ilova.py     — asosiy menyu (shu fayl)
  ui.py        — ranglar, jadvallar, menyular
  monitor.py   — monitoring (CPU, RAM, disk, tarmoq, jarayonlar)
  skaner.py    — keraksiz / katta / eski fayllar va bo'sh papkalarni qidirish
  dublikat.py  — takroriy fayllarni topish
  tozalash.py  — xavfsiz tozalash, karantin, tarix, sozlamalar
"""
import argparse
import os
from pathlib import Path

from . import (VERSIYA, avtozagruzka, dublikat, konsol_asboblar, monitor, rejalashtirish, skaner, tez, tozalash,
               ui, xotira)


# ------------------------------------------------------------- RAM tozalash
def _ram_qatori(nom, h):
    if not h:
        return
    print(f"  {ui.tekisla(nom, 8)} {ui.bar(h['foiz'], 24)} {h['foiz']:5.1f}%   "
          f"band {ui.hajm(h['band'])}, bo'sh {ui.hajm(h['bosh'])}")


def ramni_tozalash_amali(chuqur=True, savol=True):
    """RAMni tozalaydi va natijani chiqaradi. Bo'shagan baytlarni qaytaradi."""
    holat = xotira.xotira_holati()
    if holat:
        ui.bolim("Hozirgi holat")
        _ram_qatori("RAM", holat)
    if savol and not ui.ha_yoq("Operativ xotira tozalansinmi?", True):
        return 0
    print("\n  Tozalanmoqda...")
    n = xotira.ramni_tozala(chuqur=chuqur)
    ui.bolim("Natija")
    _ram_qatori("Oldin", n["oldin"])
    _ram_qatori("Keyin", n["keyin"])
    print()
    if n["bushadi"] > 0:
        ui.muvaffaqiyat(f"{ui.hajm(n['bushadi'])} operativ xotira bo'shatildi!")
    else:
        ui.info("Xotira allaqachon yaxshi holatda — sezilarli bo'shatiladigan joy topilmadi.")
    if n["jarayonlar"]:
        ui.info(f"{ui.son(n['jarayonlar'])} ta dasturning ishchi xotirasi qisqartirildi"
                + (f" ({ui.son(n['rad'])} ta tizim jarayoniga ruxsat yo'q)." if n["rad"] else "."))
    if n["tizim"]:
        ui.info("Tizim darajasida tozalandi: " + ", ".join(n["tizim"]) + ".")
    for x in n["xabarlar"]:
        ui.ogoh(x)
    return n["bushadi"]


def ram_menyusi():
    ui.sarlavha("OPERATIV XOTIRANI (RAM) TOZALASH")
    print("""
  Dasturlar ishlatmay turgan xotira sahifalari RAMdan bo'shatiladi.
  Hech bir dastur yopilmaydi va ma'lumot yo'qolmaydi.
  Administrator rejimida tizim keshi (standby) ham tozalanadi.""")
    eng_kop = xotira.eng_kop_ram_yeyotganlar(8)
    if eng_kop:
        ui.bolim("Eng ko'p RAM ishlatayotgan dasturlar")
        ui.jadval(["PID", "Dastur", "RAM"], [[p, nom, ui.hajm(r)] for p, nom, r in eng_kop],
                  ["o", "c", "o"], moslash=1)
    ramni_tozalash_amali(chuqur=True)
    if eng_kop:
        print()
        ui.info("Doimiy samara uchun keraksiz og'ir dasturlarni yoping (asosiy menyu → 3 → Jarayonni to'xtatish).")


# ----------------------------------------------------------- Avtozagruzka
def avtozagruzka_menyusi():
    while True:
        ui.sarlavha("AVTOZAGRUZKA — KOMPYUTER YOQILGANDA ISHGA TUSHADIGAN DASTURLAR")
        royxat = avtozagruzka.elementlar()
        if not royxat:
            ui.info("Avtomatik ishga tushadigan dastur topilmadi.")
            return
        qatorlar = []
        for i, e in enumerate(royxat, 1):
            holat = ui.rang("yoqilgan", ui.YASHIL) if e["yoqilgan"] else ui.rang("o'chirilgan", ui.KULRANG)
            qatorlar.append([i, e["nom"], holat, e["joy"], e["buyruq"]])
        ui.jadval(["#", "Dastur", "Holati", "Joylashuvi", "Buyruq"], qatorlar,
                  ["o", "c", "c", "c", "c"], moslash=4)
        yoqilgan = sum(1 for e in royxat if e["yoqilgan"])
        print(f"\n  Jami: {len(royxat)} ta, shundan {yoqilgan} tasi yoqilgan.")
        print("  Ko'p dastur avtozagruzkada bo'lsa, kompyuter sekin yonadi.")
        if not avtozagruzka.ozgartirish_mumkinmi():
            ui.info("Bu tizimda ro'yxat faqat ko'rish uchun.")
            ui.enter_kuting()
            return
        javob = ui.kirit("Holatini almashtirish uchun raqam kiriting (Enter — orqaga)")
        if not javob:
            return
        if not javob.isdigit() or not 1 <= int(javob) <= len(royxat):
            ui.xato("Bunday raqam yo'q.")
            ui.enter_kuting()
            continue
        e = royxat[int(javob) - 1]
        yangi = not e["yoqilgan"]
        amal = "yoqilsinmi" if yangi else "o'chirilsinmi"
        if ui.ha_yoq(f"«{e['nom']}» avtozagruzkada {amal}?", True):
            ok, xabar = avtozagruzka.holatini_ozgartir(e, yangi)
            (ui.muvaffaqiyat if ok else ui.xato)(xabar)
            ui.enter_kuting()


# ---------------------------------------------------------------- Yordamchi
def yordam():
    ui.sarlavha("YORDAM VA XAVFSIZLIK QOIDALARI")
    print(f"""
  • Dastur hech narsani sizning tasdig'ingizsiz o'chirmaydi.
  • Tizim papkalari (Windows, Program Files, /usr va h.k.) hech qachon
    tekshirilmaydi va o'chirilmaydi.
  • KARANTIN — "o'chirilgan" fayllar vaqtincha saqlanadigan xavfsiz joy.
    Xohlagan paytda qayta tiklashingiz mumkin.
  • Karantindagi fayllar diskdan joy olib turadi. Joy bo'shatish uchun
    karantinni bo'shating yoki "Butunlay o'chirish"ni tanlang.
  • Dublikatlarni tozalashda dasturlash loyihalari va dastur
    papkalarini tanlamang.
  • Ba'zi tizim fayllarini tozalash uchun dasturni Administrator
    sifatida ishga tushiring (ixtiyoriy).
  • RAM tozalash hech bir dasturni yopmaydi va ma'lumot yo'qotmaydi.
    Dasturlar kerakli xotirani keyin qayta oladi, shuning uchun samara
    vaqtinchalik bo'lishi mumkin. Doimiy samara uchun og'ir dasturlarni
    yoping va avtozagruzkani kamaytiring.
  • Avtozagruzkadagi dasturni o'chirish uni o'chirib yubormaydi — faqat
    kompyuter yoqilganda avtomatik ishga tushishini to'xtatadi.
  • Grafik (oynali) versiya:  python windows_ilova.py
  • Ctrl+C — joriy amalni to'xtatadi.

  Dastur ma'lumotlari saqlanadigan joy:
  {tozalash.ILOVA_PAPKA}
""")


# ---------------------------------------------------------------- Sozlamalar
def _qoshimcha_papkalar_menyusi():
    S = tozalash.SOZLAMA
    while True:
        ui.bolim("Qo'shimcha papkalar")
        if S["qoshimcha_papkalar"]:
            for i, p in enumerate(S["qoshimcha_papkalar"], 1):
                print(f"  {i}. {p}")
        else:
            print("  (hozircha yo'q)")
        tanlov = ui.menyu([("1", "Papka qo'shish"), ("2", "Papkani olib tashlash"), ("0", "Orqaga")])
        if tanlov == "0":
            return
        if tanlov == "1":
            yol = ui.kirit("Papka yo'li")
            yol = yol.strip().strip('"').strip("'")
            if not yol:
                continue
            yol = os.path.abspath(os.path.expanduser(yol))
            if not os.path.isdir(yol):
                ui.xato("Bunday papka topilmadi.")
            elif tozalash.himoyalangan_mi(yol):
                ui.xato("Bu tizim papkasi — qo'shib bo'lmaydi.")
            elif yol in S["qoshimcha_papkalar"]:
                ui.info("Bu papka allaqachon ro'yxatda.")
            else:
                S["qoshimcha_papkalar"].append(yol)
                tozalash.sozlamalarni_saqla()
                ui.muvaffaqiyat("Papka qo'shildi.")
        elif tanlov == "2" and S["qoshimcha_papkalar"]:
            n = ui.butun_son_kirit("Olib tashlanadigan papka raqami", 1, 1)
            if n <= len(S["qoshimcha_papkalar"]):
                S["qoshimcha_papkalar"].pop(n - 1)
                tozalash.sozlamalarni_saqla()
                ui.muvaffaqiyat("Papka olib tashlandi.")
            else:
                ui.xato("Bunday raqam yo'q.")


def _istisnolar_menyusi():
    S = tozalash.SOZLAMA
    while True:
        ui.bolim("Istisnolar — bu papka va fayllarga hech qachon tegilmaydi")
        for i, p in enumerate(S["istisnolar"], 1):
            print(f"  {i}. {p}")
        if not S["istisnolar"]:
            print("  (hozircha yo'q)")
        tanlov = ui.menyu([("1", "Qo'shish"), ("2", "Olib tashlash"), ("0", "Orqaga")])
        if tanlov == "0":
            return
        if tanlov == "1":
            yol = konsol_asboblar._yol_kirit("Papka yoki fayl yo'li")
            if yol and os.path.lexists(yol) and yol not in S["istisnolar"]:
                S["istisnolar"].append(yol)
                tozalash.sozlamalarni_saqla()
                ui.muvaffaqiyat("Qo'shildi.")
            elif yol:
                ui.xato("Topilmadi yoki allaqachon ro'yxatda.")
        elif tanlov == "2" and S["istisnolar"]:
            n = ui.butun_son_kirit("Raqam", 1, 1)
            if n <= len(S["istisnolar"]):
                S["istisnolar"].pop(n - 1)
                tozalash.sozlamalarni_saqla()


def _jadval_sozlash():
    davr = {"1": "yoq", "2": "kunlik", "3": "haftalik"}[ui.menyu(
        [("1", "O'chirish"), ("2", "Har kuni"), ("3", "Har hafta")], "Avtomatik tozalash")]
    vaqt, kun = tozalash.SOZLAMA["jadval_vaqt"], tozalash.SOZLAMA["jadval_kun"]
    if davr != "yoq":
        vaqt = ui.kirit("Soat (SS:DD)", vaqt)
        if not tozalash._vaqt_togrimi(vaqt):
            ui.xato("Vaqt noto'g'ri. Masalan: 21:30")
            return
        if davr == "haftalik":
            kunlar = list(rejalashtirish.KUNLAR.items())
            for i, (_, nom) in enumerate(kunlar, 1):
                print(f"  {i}. {nom}")
            kun = kunlar[min(7, ui.butun_son_kirit("Kun raqami", 1, 1)) - 1][0]
    ok, xabar = rejalashtirish.jadval_ornat(davr, vaqt, kun)
    if ok:
        tozalash.SOZLAMA.update({"jadval": davr, "jadval_vaqt": vaqt, "jadval_kun": kun})
        tozalash.sozlamalarni_saqla()
    (ui.muvaffaqiyat if ok else ui.xato)(xabar)


def sozlamalar_menyusi():
    S = tozalash.SOZLAMA
    usullar = {"aqlli": "aqlli", "karantin": "doim karantinga", "butunlay": "doim butunlay"}
    while True:
        ui.sarlavha("SOZLAMALAR")
        jadval = {"yoq": "o'chirilgan", "kunlik": f"har kuni {S['jadval_vaqt']}",
                  "haftalik": f"har {rejalashtirish.KUNLAR[S['jadval_kun']]} {S['jadval_vaqt']}"}[S["jadval"]]
        tanlov = ui.menyu([
            ("1", f"Eski fayl chegarasi: {S['eski_kun']} kun"),
            ("2", f"Katta fayl chegarasi: {S['katta_mb']} MB"),
            ("3", f"Dublikat qidirishda minimal hajm: {S['dublikat_min_kb']} KB"),
            ("4", f"Karantinda saqlash muddati: {S['karantin_kun']} kun"),
            ("5", f"Qo'shimcha papkalar: {len(S['qoshimcha_papkalar'])} ta"),
            ("6", "Hamma sozlamalarni asl holatiga qaytarish"),
            ("7", f"Istisnolar: {len(S['istisnolar'])} ta"),
            ("8", f"Keraksiz fayllar uchun standart usul: {usullar[S['standart_usul']]}"),
            ("9", f"Muddati o'tgan karantinni avtomatik o'chirish: {'ha' if S['karantin_avto'] else 'yoq'}"),
            ("10", f"Rejalashtirilgan avtomatik tozalash: {jadval}"),
            ("11", f"Windows bilan birga ishga tushirish: {'ha' if rejalashtirish.windows_bilan_bormi() else 'yoq'}"),
            ("12", "Sozlamalarni faylga eksport qilish"),
            ("13", "Sozlamalarni fayldan import qilish"),
            ("0", "Orqaga"),
        ])
        if tanlov == "0":
            return
        if tanlov == "7":
            _istisnolar_menyusi()
        elif tanlov == "8":
            kalitlar = list(usullar)
            S["standart_usul"] = kalitlar[int(ui.menyu([(str(i), v) for i, v in enumerate(usullar.values(), 1)],
                                                       "Usul")) - 1]
            tozalash.sozlamalarni_saqla()
        elif tanlov == "9":
            S["karantin_avto"] = not S["karantin_avto"]
            tozalash.sozlamalarni_saqla()
        elif tanlov == "10":
            _jadval_sozlash()
            ui.enter_kuting()
        elif tanlov == "11":
            ok, xabar = rejalashtirish.windows_bilan(not rejalashtirish.windows_bilan_bormi())
            (ui.muvaffaqiyat if ok else ui.xato)(xabar)
            ui.enter_kuting()
        elif tanlov == "12":
            yol = konsol_asboblar._yol_kirit("Fayl nomi", str(Path.home() / "tozalagich_sozlamalari.json"))
            if yol:
                (ui.muvaffaqiyat if tozalash.sozlamalarni_eksport(yol) else ui.xato)(f"Eksport: {yol}")
            ui.enter_kuting()
        elif tanlov == "13":
            yol = konsol_asboblar._yol_kirit("Sozlamalar fayli")
            soni = tozalash.sozlamalarni_import(yol) if yol else 0
            (ui.muvaffaqiyat if soni else ui.xato)(f"{soni} ta sozlama yuklandi." if soni
                                                   else "Yaroqli sozlamalar topilmadi.")
            ui.enter_kuting()
        if tanlov == "1":
            S["eski_kun"] = ui.butun_son_kirit("Yangi qiymat (kun)", S["eski_kun"], 1)
        elif tanlov == "2":
            S["katta_mb"] = ui.butun_son_kirit("Yangi qiymat (MB)", S["katta_mb"], 1)
        elif tanlov == "3":
            S["dublikat_min_kb"] = ui.butun_son_kirit("Yangi qiymat (KB)", S["dublikat_min_kb"], 0)
        elif tanlov == "4":
            S["karantin_kun"] = ui.butun_son_kirit("Yangi qiymat (kun)", S["karantin_kun"], 1)
        elif tanlov == "5":
            _qoshimcha_papkalar_menyusi()
        elif tanlov == "6":
            if ui.ha_yoq("Hamma sozlamalar asl holatiga qaytarilsinmi?"):
                tozalash.sozlamalarni_tikla()
                ui.muvaffaqiyat("Sozlamalar tiklandi.")
            continue
        if tanlov in ("1", "2", "3", "4"):
            if tozalash.sozlamalarni_saqla():
                ui.muvaffaqiyat("Saqlandi.")
            else:
                ui.xato(f"Sozlamalarni saqlab bo'lmadi: {tozalash.SOZLAMA_FAYL}")


# ------------------------------------------------------------ To'liq tozalash
def toliq_tozalash():
    ui.sarlavha("TO'LIQ TOZALASH — QADAMMA-QADAM")
    print("""
  Yordamchi sizni 5 bosqichdan olib o'tadi:
    1) Tizim keraksiz fayllari (Temp, brauzer keshi, savat...)
    2) Papkalardagi keraksiz fayllar (.tmp, .bak, .log...)
    3) Dublikat (takroriy) fayllar
    4) Bo'sh papkalar
    5) Operativ xotira (RAM)
  Har bir amal faqat sizning tasdig'ingizdan keyin bajariladi.
""")
    if not ui.ha_yoq("Boshlaymizmi?", True):
        return
    joy_oldin = tozalash.bosh_joy()
    jami = 0

    ui.sarlavha("1-BOSQICH: TIZIM KERAKSIZLARI")
    jami += skaner.tizim_keraksizlarini_tozala() or 0

    ui.sarlavha("2–4 BOSQICHLAR: PAPKALAR")
    print("  Keyingi bosqichlar uchun papkalarni bir marta tanlaymiz.")
    ildizlar = skaner.papka_tanlash()
    if ildizlar:
        ui.sarlavha("2-BOSQICH: PAPKALARDAGI KERAKSIZLAR")
        jami += skaner.papka_keraksizlarini_tozala(ildizlar) or 0
        if ui.ha_yoq("3-bosqich: dublikat fayllarni qidiramizmi? (biroz vaqt olishi mumkin)", True):
            ui.sarlavha("3-BOSQICH: DUBLIKAT FAYLLAR")
            jami += dublikat.dublikat_menyusi(ildizlar) or 0
        if ui.ha_yoq("4-bosqich: bo'sh papkalarni qidiramizmi?", True):
            skaner.bosh_papkalar_menyusi(ildizlar)
    else:
        ui.info("Papkalar tanlanmadi — 2–4 bosqichlar o'tkazib yuborildi.")

    ram = 0
    if ui.ha_yoq("5-bosqich: operativ xotira (RAM) ham tozalansinmi?", True):
        ui.sarlavha("5-BOSQICH: OPERATIV XOTIRA (RAM)")
        ram = ramni_tozalash_amali(chuqur=True, savol=False)

    ui.sarlavha("YAKUNIY HISOBOT")
    ui.muvaffaqiyat(f"Butunlay o'chirib bo'shatilgan joy: {ui.hajm(jami)}")
    if ram:
        ui.muvaffaqiyat(f"Bo'shatilgan operativ xotira: {ui.hajm(ram)}")
    joy_keyin = tozalash.bosh_joy()
    if joy_oldin is not None and joy_keyin is not None:
        ui.info(f"Tizim diskidagi bo'sh joy: {ui.hajm(joy_oldin)} → {ui.hajm(joy_keyin)}")
    eslatma = tozalash.karantin_eslatma()
    toplamlar = tozalash.karantin_toplamlari()
    if toplamlar:
        ui.info(f"Karantinda {ui.hajm(sum(t['hajm'] for t in toplamlar))} fayl turibdi. "
                f"Joy bo'shatish uchun karantinni bo'shating (asosiy menyu → 13).")
    if eslatma:
        ui.ogoh(eslatma)


# --------------------------------------------------------------- Asosiy menyu
def amalni_bajar(funksiya):
    try:
        funksiya()
    except KeyboardInterrupt:
        print()
        ui.ogoh("Amal to'xtatildi.")
    except Exception as e:
        ui.holat_tozala()
        ui.xato(f"Kutilmagan xatolik: {e}")
        ui.info(f"Batafsil ma'lumot jurnalga yozildi: {tozalash.XATO_LOG}")
        tozalash.xatoni_yoz()
    ui.enter_kuting()


def asosiy_menyu():
    amallar = {
        "1": monitor.jonli_monitor,
        "2": monitor.tizim_malumoti,
        "3": monitor.jarayonlar_menyusi,
        "4": ram_menyusi,
        "5": skaner.keraksiz_menyusi,
        "6": dublikat.dublikat_menyusi,
        "7": skaner.katta_fayllar_menyusi,
        "8": skaner.eski_fayllar_menyusi,
        "9": skaner.bosh_papkalar_menyusi,
        "10": skaner.papka_hajmi_menyusi,
        "11": avtozagruzka_menyusi,
        "12": toliq_tozalash,
        "13": tozalash.karantin_menyusi,
        "14": tozalash.tarix_menyusi,
        "15": sozlamalar_menyusi,
        "16": yordam,
        "17": konsol_asboblar.asboblar_menyusi,
    }
    while True:
        ui.ekranni_tozala()
        ui.sarlavha("KOMPYUTER NAZORATCHISI va TOZALAGICH")
        rejim = "Administrator" if tozalash.admin_mi() else "oddiy foydalanuvchi"
        skaner_turi = "C++ tezkor skaner" if tez.MAVJUD else "Python skaner"
        print(ui.rang(f"  versiya {VERSIYA}  •  to'liq o'zbekcha  •  {rejim}  •  {skaner_turi}", ui.KULRANG))
        holat = monitor.qisqa_holat()
        if holat:
            print()
            print(holat)
        eslatma = tozalash.karantin_eslatma()
        if eslatma:
            print()
            ui.ogoh(eslatma)
        print()
        tanlov = ui.menyu([
            ("1", "Jonli monitor (CPU, RAM, disk, tarmoq)"),
            ("2", "Kompyuter haqida to'liq ma'lumot va salomatlik tahlili"),
            ("3", "Jarayonlar — qaysi dastur ko'p resurs yeyapti? (to'xtatish ham mumkin)"),
            ("4", ui.rang("RAMni TOZALASH — operativ xotirani bo'shatish", ui.QALIN)),
            ("5", "Keraksiz fayllarni topish va tozalash"),
            ("6", "Dublikat (takroriy) fayllarni topish va tozalash"),
            ("7", "Katta fayllarni topish"),
            ("8", "Uzoq vaqt ishlatilmagan eski fayllar"),
            ("9", "Bo'sh papkalarni topish va o'chirish"),
            ("10", "Papkalar hajmi — diskda nima ko'p joy egallayapti?"),
            ("11", "Avtozagruzka — kompyuter yoqilganda ishga tushadigan dasturlar"),
            ("12", "TO'LIQ TOZALASH — qadamma-qadam yordamchi (tavsiya etiladi)"),
            ("13", "Karantin — o'chirilganlarni qayta tiklash / joy bo'shatish"),
            ("14", "Tozalash tarixi"),
            ("15", "Sozlamalar"),
            ("16", "Yordam va xavfsizlik qoidalari"),
            ("17", ui.rang("QO'SHIMCHA ASBOBLAR — tezlashtirish, disk, internet, dasturlar...", ui.QALIN)),
            ("0", "Chiqish"),
        ])
        if tanlov == "0":
            return
        amalni_bajar(amallar[tanlov])


# ------------------------------------------------------- Buyruq qatori
def _parametrlar(argv=None):
    p = argparse.ArgumentParser(
        prog="kompyuter-tozalagich",
        description="Kompyuter nazoratchisi va xavfsiz tozalagich (o'zbek tilida).",
    )
    p.add_argument("--rangsiz", action="store_true", help="ranglarsiz rejimda ishlash")
    p.add_argument("--versiya", action="version", version=f"%(prog)s {VERSIYA}",
                   help="versiyani ko'rsatish va chiqish")
    rejim = p.add_mutually_exclusive_group()
    rejim.add_argument("--monitor", action="store_true",
                       help="to'g'ridan-to'g'ri jonli monitorni ochish")
    rejim.add_argument("--malumot", action="store_true",
                       help="kompyuter haqidagi ma'lumot va salomatlik tahlilini chiqarish")
    rejim.add_argument("--tozalash", action="store_true",
                       help="to'liq tozalash yordamchisini ishga tushirish")
    rejim.add_argument("--ram", action="store_true",
                       help="operativ xotirani (RAM) darhol tozalash, savol bermasdan")
    rejim.add_argument("--tezlash", action="store_true",
                       help="bir bosishda tezlashtirish (RAM, vaqtinchalik fayllar, DNS)")
    rejim.add_argument("--jim-tozalash", action="store_true",
                       help="savolsiz xavfsiz tozalash (rejalashtirilgan vazifa uchun)")
    return p.parse_args(argv)


def _jim_tozalash():
    n = rejalashtirish.jim_tozalash()
    ui.muvaffaqiyat(f"{ui.son(n['fayllar'])} ta fayl o'chirildi — diskda {ui.hajm(n['disk'])}, "
                    f"operativ xotirada {ui.hajm(n['ram'])} bo'shadi.")


def main(argv=None):
    ui.konsolni_tayyorla()
    args = _parametrlar(argv)
    if args.rangsiz:
        ui.rangsiz_qil()
    tozalash.sozlamalarni_yukla()

    bitta_amal = (monitor.jonli_monitor if args.monitor else
                  monitor.tizim_malumoti if args.malumot else
                  toliq_tozalash if args.tozalash else
                  (lambda: ramni_tozalash_amali(chuqur=True, savol=False)) if args.ram else
                  konsol_asboblar.tezlashtirish_menyusi if args.tezlash else
                  _jim_tozalash if args.jim_tozalash else None)
    try:
        soni, hajm = rejalashtirish.karantin_avto()
        if soni:
            ui.info(f"Muddati o'tgan karantin o'chirildi: {ui.son(soni)} ta fayl, {ui.hajm(hajm)}.")
    except OSError:
        pass
    try:
        if bitta_amal:
            bitta_amal()
        else:
            asosiy_menyu()
    except KeyboardInterrupt:
        print()
    print()
    ui.muvaffaqiyat("Dastur yakunlandi. Xayr!")
    return 0
