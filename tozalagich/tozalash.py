# -*- coding: utf-8 -*-
"""
tozalash.py — xavfsiz tozalash markazi.

Shu faylda: tizim fayllarini himoya qilish, karantin (qayta tiklash mumkin
bo'lgan o'chirish), butunlay o'chirish, tozalash tarixi va dastur sozlamalari.
Boshqa modullar fayl o'chirishni FAQAT shu yerdagi funksiyalar orqali bajaradi.
"""
import errno
import json
import os
import shutil
import stat
import string
import sys
import time
import traceback
from collections import Counter, namedtuple
from datetime import datetime
from pathlib import Path

from . import ui

# Fayl yozuvi: to'liq yo'l, hajm (bayt), oxirgi o'zgarish vaqti
Fayl = namedtuple("Fayl", ["yol", "hajm", "vaqt"])

# Dastur ma'lumotlari papkasi. KOMPYUTER_TOZALAGICH_PAPKA muhit o'zgaruvchisi
# orqali boshqa joy ko'rsatish mumkin (masalan, testlar uchun).
ILOVA_PAPKA = Path(os.environ.get("KOMPYUTER_TOZALAGICH_PAPKA")
                   or Path.home() / ".kompyuter_tozalagich")
KARANTIN_PAPKA = ILOVA_PAPKA / "karantin"
TARIX_FAYL = ILOVA_PAPKA / "tarix.json"
SOZLAMA_FAYL = ILOVA_PAPKA / "sozlamalar.json"
XATO_LOG = ILOVA_PAPKA / "xatolar.log"

# ------------------------------------------------------------- Sozlamalar
STANDART_SOZLAMALAR = {
    "eski_kun": 180,            # fayl necha kundan beri o'zgarmasa "eski" hisoblanadi
    "katta_mb": 200,            # "katta fayl" chegarasi (MB)
    "dublikat_min_kb": 10,      # shundan kichik fayllar dublikat qidirishda hisobga olinmaydi (KB)
    "karantin_kun": 30,         # karantindagi fayllar necha kundan keyin "eski" hisoblanadi
    "qoshimcha_papkalar": [],   # skanerlashga qo'shimcha papkalar
    "avto_ram": False,          # Windows ilovasi: RAMni avtomatik tozalash
    "avto_ram_foiz": 85,        # RAM shu foizdan ko'p band bo'lsa tozalanadi
    "avto_ram_daqiqa": 10,      # necha daqiqada bir tekshiriladi
    "istisnolar": [],           # hech qachon tegilmaydigan papka/fayllar
    # ---- 3.0: ko'rinish va avtomatlashtirish
    "mavzu": "yorug",           # yorug | qorongi
    "asosiy_rang": "kok",       # kok | yashil | binafsha | toq_sariq | qizil | moviy
    "shrift": 100,              # shrift o'lchami, foizda (80–140)
    "standart_usul": "aqlli",   # aqlli | karantin | butunlay — keraksiz fayllar uchun
    "karantin_avto": False,     # karantin_kun dan eski to'plamlarni ishga tushganda o'chirish
    "ogohlantirish": True,      # RAM/disk ogohlantirishlari (Windows ilovasi)
    "ogoh_ram_foiz": 90,
    "ogoh_disk_gb": 10,
    "jadval": "yoq",            # yoq | kunlik | haftalik — rejalashtirilgan tozalash
    "jadval_vaqt": "12:00",
    "jadval_kun": "MON",
    "fonda_qolish": True,       # oyna yopilganda dastur soat yonida (tray) ishlashda davom etadi
}
SOZLAMA = {k: (list(v) if isinstance(v, list) else v) for k, v in STANDART_SOZLAMALAR.items()}


def _json_oqi(yol, standart):
    try:
        with open(str(yol), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return standart


def _json_yoz(yol, malumot):
    """Atomik yozish: avval vaqtinchalik faylga, keyin almashtiriladi."""
    try:
        ILOVA_PAPKA.mkdir(parents=True, exist_ok=True)
        vaqtincha = str(yol) + ".tmp"
        with open(vaqtincha, "w", encoding="utf-8") as f:
            json.dump(malumot, f, indent=1)
        os.replace(vaqtincha, str(yol))
        return True
    except OSError:
        return False


_MINIMAL_QIYMAT = {"eski_kun": 1, "katta_mb": 1, "dublikat_min_kb": 0, "karantin_kun": 1,
                   "avto_ram_foiz": 30, "avto_ram_daqiqa": 1, "shrift": 80, "ogoh_ram_foiz": 50,
                   "ogoh_disk_gb": 1}
_TANLOVLAR = {
    "mavzu": ("yorug", "qorongi"),
    "asosiy_rang": ("kok", "yashil", "binafsha", "toq_sariq", "qizil", "moviy"),
    "standart_usul": ("aqlli", "karantin", "butunlay"),
    "jadval": ("yoq", "kunlik", "haftalik"),
    "jadval_kun": ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"),
}


def sozlamalarni_yukla():
    """Sozlamalar faylini o'qiydi. Noto'g'ri qiymatlar e'tiborsiz qoldiriladi."""
    _qollash(_json_oqi(SOZLAMA_FAYL, {}))


def _qollash(d):
    """Lug'atdagi to'g'ri qiymatlarni SOZLAMA ga yozadi. Qaytaradi: qo'llangan kalitlar soni."""
    if not isinstance(d, dict):
        return 0
    soni = 0
    for k, standart in STANDART_SOZLAMALAR.items():
        if k not in d or type(d[k]) is not type(standart):
            continue
        qiymat = d[k]
        if k in _MINIMAL_QIYMAT and qiymat < _MINIMAL_QIYMAT[k]:
            continue
        if k in _TANLOVLAR and qiymat not in _TANLOVLAR[k]:
            continue
        if k == "jadval_vaqt" and not _vaqt_togrimi(qiymat):
            continue
        if isinstance(qiymat, list):
            qiymat = [p for p in qiymat if isinstance(p, str) and p.strip()]
        SOZLAMA[k] = qiymat
        soni += 1
    return soni


def _vaqt_togrimi(matn):
    try:
        soat, daqiqa = matn.split(":")
        return len(daqiqa) == 2 and 0 <= int(soat) <= 23 and 0 <= int(daqiqa) <= 59
    except (ValueError, AttributeError):
        return False


def sozlamalarni_eksport(yol):
    """Sozlamalarni JSON faylga saqlaydi. Qaytaradi: True/False."""
    try:
        with open(str(yol), "w", encoding="utf-8") as f:
            json.dump({"dastur": "Kompyuter Tozalagich", "sozlamalar": SOZLAMA}, f, indent=1, ensure_ascii=False)
        return True
    except OSError:
        return False


def sozlamalarni_import(yol):
    """JSON fayldan sozlamalarni o'qiydi va saqlaydi. Qaytaradi: qo'llangan sozlamalar soni (0 — xato)."""
    d = _json_oqi(yol, None)
    if isinstance(d, dict) and isinstance(d.get("sozlamalar"), dict):
        d = d["sozlamalar"]
    soni = _qollash(d)
    if soni:
        sozlamalarni_saqla()
    return soni


def sozlamalarni_saqla():
    return _json_yoz(SOZLAMA_FAYL, SOZLAMA)


def sozlamalarni_tikla():
    for k, v in STANDART_SOZLAMALAR.items():
        SOZLAMA[k] = list(v) if isinstance(v, list) else v
    sozlamalarni_saqla()


def xatoni_yoz():
    """Kutilmagan xatolikni jurnal fayliga yozadi."""
    try:
        ILOVA_PAPKA.mkdir(parents=True, exist_ok=True)
        with open(str(XATO_LOG), "a", encoding="utf-8") as f:
            f.write(f"\n=== {datetime.now():%Y-%m-%d %H:%M:%S} ===\n")
            f.write(traceback.format_exc())
    except OSError:
        pass


def admin_mi():
    try:
        if os.name == "nt":
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except Exception:
        return False


# -------------------------------------------------------------- Himoya
def _norm(yol):
    return os.path.normcase(os.path.abspath(str(yol)))


def _himoya_ildizlari():
    """Hech qachon tegilmaydigan tizim papkalari."""
    r = [str(ILOVA_PAPKA)]
    if os.name == "nt":
        for kalit in ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)",
                      "ProgramW6432", "ProgramData"):
            qiymat = os.environ.get(kalit)
            if qiymat:
                r.append(qiymat)
        tizim_disk = os.environ.get("SystemDrive", "C:") + "\\"
        for nom in ("Recovery", "Boot", "Config.Msi", "Windows.old"):
            r.append(tizim_disk + nom)
        for harf in string.ascii_uppercase:
            r.append(f"{harf}:\\$Recycle.Bin")
            r.append(f"{harf}:\\System Volume Information")
    else:
        r += ["/bin", "/sbin", "/usr", "/lib", "/lib32", "/lib64", "/etc", "/boot",
              "/dev", "/proc", "/sys", "/run", "/var/lib", "/var/db", "/opt", "/snap",
              "/System", "/Library", "/Applications", "/private/etc", "/private/var/db",
              "/cdrom", "/lost+found"]
    return [_norm(x) for x in r]


HIMOYA_ILDIZLARI = _himoya_ildizlari()
RUXSAT_ILDIZLARI = []  # himoya ichidagi bilgan holda tozalanadigan joylar (masalan, Windows\Temp)
HIMOYA_FAYL_NOMLARI = {
    "pagefile.sys", "hiberfil.sys", "swapfile.sys", "dumpstack.log.tmp", "bootmgr",
    "bootnxt", "desktop.ini", "ntuser.dat", "swapfile", "swap.img", "authorized_keys",
}


def ruxsat_qosh(yol):
    """Himoyalangan hudud ichidagi ma'lum xavfsiz joyni (masalan, savat) ruxsat etadi."""
    RUXSAT_ILDIZLARI.append(_norm(yol))


def _ichida(yol, ildiz):
    return yol == ildiz or yol.startswith(ildiz + os.sep)


_istisno_kesh = [None, []]


def istisnolar():
    """Foydalanuvchi sozlamalarda ko'rsatgan, hech qachon tegilmaydigan yo'llar (normallashtirilgan)."""
    manba = tuple(SOZLAMA.get("istisnolar") or ())
    if _istisno_kesh[0] != manba:
        _istisno_kesh[:] = [manba, [_norm(p) for p in manba]]
    return _istisno_kesh[1]


def himoya_royxati():
    """Tizim himoyasi + foydalanuvchi istisnolari (C++ skaner uchun ham)."""
    return HIMOYA_ILDIZLARI + istisnolar()


def himoyalangan_mi(yol):
    """True bo'lsa — bu yo'lga tegish MUMKIN EMAS."""
    n = _norm(yol)
    if os.path.basename(n) in HIMOYA_FAYL_NOMLARI:
        return True
    for r in istisnolar():  # foydalanuvchi istisnolari ruxsatlardan ham ustun
        if _ichida(n, r):
            return True
    for r in RUXSAT_ILDIZLARI:
        if _ichida(n, r):
            return False
    for r in HIMOYA_ILDIZLARI:
        if _ichida(n, r):
            return True
    return False


def bosh_joy(yol=None):
    try:
        return shutil.disk_usage(yol or str(Path.home())).free
    except OSError:
        return None


# --------------------------------------------------------- Past darajali amallar
def _xato_sababi(e):
    kod = getattr(e, "errno", None)
    if getattr(e, "winerror", None) in (32, 33) or kod == errno.EBUSY:
        return "fayl boshqa dastur tomonidan ishlatilmoqda"
    if isinstance(e, PermissionError) or kod in (errno.EACCES, errno.EPERM):
        return "ruxsat yo'q"
    if kod == errno.ENOSPC:
        return "diskda joy yetarli emas"
    if isinstance(e, FileNotFoundError):
        return "fayl topilmadi"
    return str(e)[:80]


def _ochir(yol):
    """Bitta faylni o'chiradi. Qaytaradi: ('ok'|'yoq'|'xato', sabab)."""
    try:
        os.remove(yol)
        return "ok", ""
    except FileNotFoundError:
        return "yoq", ""
    except PermissionError:
        try:  # faqat-o'qish belgisi bo'lishi mumkin
            os.chmod(yol, stat.S_IWRITE | stat.S_IREAD)
            os.remove(yol)
            return "ok", ""
        except OSError as e2:
            return "xato", _xato_sababi(e2)
    except OSError as e:
        return "xato", _xato_sababi(e)


def _yangi_natija():
    return {"ok": 0, "hajm": 0, "yoq": 0, "xatolar": Counter(), "toxtatildi": False}


def _butunlay_ochir(fayllar):
    n = _yangi_natija()
    try:
        for i, f in enumerate(fayllar, 1):
            holat, sabab = _ochir(f.yol)
            if holat == "ok":
                n["ok"] += 1
                n["hajm"] += f.hajm
            elif holat == "yoq":
                n["yoq"] += 1
            else:
                n["xatolar"][sabab] += 1
            ui.progress(i, len(fayllar), os.path.basename(f.yol))
    except KeyboardInterrupt:
        n["toxtatildi"] = True
    ui.holat_tozala()
    return n


def _yangi_karantin_papkasi():
    """Har bir tozalash uchun alohida (takrorlanmaydigan) karantin papkasini yaratadi.

    Bir soniya ichida ikki marta tozalansa ham, avvalgi to'plamning
    manifest.json fayli ustidan yozilib ketmasligi uchun nomga raqam qo'shiladi.
    """
    KARANTIN_PAPKA.mkdir(parents=True, exist_ok=True)
    asos = datetime.now().strftime("%Y%m%d_%H%M%S")
    for i in range(1000):
        paket_id = asos if i == 0 else f"{asos}_{i}"
        papka = KARANTIN_PAPKA / paket_id
        try:
            papka.mkdir()
            return paket_id, papka
        except FileExistsError:
            continue
    raise OSError(errno.EEXIST, "karantin papkasi uchun bo'sh nom topilmadi")


def _karantinga_ol(fayllar, sabab):
    n = _yangi_natija()
    try:
        paket_id, papka = _yangi_karantin_papkasi()
    except OSError as e:
        n["xatolar"]["karantin papkasini yaratib bo'lmadi: " + _xato_sababi(e)] = len(fayllar)
        return n
    yozuvlar = []
    try:
        for i, f in enumerate(fayllar, 1):
            saqlangan = f"{i:06d}_{os.path.basename(f.yol)[-80:]}"
            maqsad = papka / saqlangan
            try:
                if not os.path.lexists(f.yol):
                    n["yoq"] += 1
                else:
                    shutil.move(f.yol, str(maqsad))
                    yozuvlar.append({"asl": f.yol, "saqlangan": saqlangan, "hajm": f.hajm})
                    n["ok"] += 1
                    n["hajm"] += f.hajm
            except OSError as e:
                n["xatolar"][_xato_sababi(e)] += 1
                # nusxa ko'chirilib, asl fayl o'chmay qolgan bo'lsa — ortiqcha nusxani olib tashlaymiz
                if os.path.lexists(f.yol) and os.path.lexists(str(maqsad)):
                    try:
                        os.remove(str(maqsad))
                    except OSError:
                        pass
            ui.progress(i, len(fayllar), os.path.basename(f.yol))
    except KeyboardInterrupt:
        n["toxtatildi"] = True
    finally:
        if yozuvlar:
            _json_yoz(papka / "manifest.json", {
                "id": paket_id, "vaqt": time.time(), "sabab": sabab, "fayllar": yozuvlar})
        else:
            try:
                papka.rmdir()
            except OSError:
                pass
    ui.holat_tozala()
    return n


def _natijani_korsat(n, usul):
    print()
    if n["toxtatildi"]:
        ui.ogoh("Amal to'xtatildi (Ctrl+C). Bajarilganlari saqlanib qoldi.")
    if n["ok"]:
        if usul == "karantin":
            ui.muvaffaqiyat(f"{ui.son(n['ok'])} ta fayl ({ui.hajm(n['hajm'])}) karantinga ko'chirildi.")
            ui.info("Diskda joy bo'shatish uchun karantinni bo'shating (asosiy menyu → Karantin).")
        else:
            ui.muvaffaqiyat(f"{ui.son(n['ok'])} ta fayl o'chirildi — {ui.hajm(n['hajm'])} joy bo'shatildi.")
    elif not n["xatolar"]:
        ui.info("Hech qanday fayl o'zgartirilmadi.")
    if n["yoq"]:
        ui.info(f"{ui.son(n['yoq'])} ta fayl allaqachon yo'q edi.")
    if n["xatolar"]:
        jami = sum(n["xatolar"].values())
        ui.ogoh(f"{ui.son(jami)} ta faylni tozalab bo'lmadi:")
        for sabab, soni in n["xatolar"].most_common(4):
            print(f"      • {ui.son(soni)} ta — {sabab}")


# ---------------------------------------------------------------- Tarix
def tarixga_yoz(amal, sabab, soni, hajm):
    t = _json_oqi(TARIX_FAYL, [])
    if not isinstance(t, list):
        t = []
    t.append({"vaqt": time.time(), "amal": amal, "sabab": sabab,
              "soni": int(soni), "hajm": int(hajm)})
    _json_yoz(TARIX_FAYL, t[-500:])


_AMAL_NOMLARI = {
    "karantin": "Karantinga",
    "ochirish": "O'chirildi",
    "tiklash": "Tiklandi",
    "papka": "Bo'sh papka",
    "karantin_ochirish": "Karantindan o'chirildi",
    "maydalash": "Maydalandi",
    "ram": "RAM tozalandi",
    "jadval": "Rejalashtirilgan",
}


def tarix_menyusi():
    ui.sarlavha("TOZALASH TARIXI")
    t = _json_oqi(TARIX_FAYL, [])
    if not isinstance(t, list) or not t:
        ui.info("Tarix hozircha bo'sh. Birorta tozalash bajarilgandan keyin shu yerda ko'rinadi.")
        return
    qatorlar = []
    for x in reversed(t[-25:]):
        qatorlar.append([ui.sana(x.get("vaqt", 0)), _AMAL_NOMLARI.get(x.get("amal"), x.get("amal", "")),
                         x.get("sabab", ""), ui.son(x.get("soni", 0)), ui.hajm(x.get("hajm", 0))])
    ui.jadval(["Sana", "Amal", "Sabab", "Soni", "Hajmi"], qatorlar, ["c", "c", "c", "o", "o"], moslash=2)
    ochirilgan = sum(x.get("hajm", 0) for x in t if x.get("amal") in ("ochirish", "karantin_ochirish"))
    soni = sum(x.get("soni", 0) for x in t if x.get("amal") in ("ochirish", "karantin_ochirish"))
    print()
    ui.info(f"Hozirgacha butunlay o'chirilgan: {ui.son(soni)} ta fayl, {ui.hajm(ochirilgan)}.")


# -------------------------------------------------- Asosiy tozalash jarayoni
def xavfsizlarini_ajrat(fayllar):
    """Takrorlarni va himoyalangan fayllarni chiqarib tashlaydi. Qaytaradi: (xavfsizlar, rad_soni)."""
    xavfsiz, rad, korilgan = [], 0, set()
    for f in fayllar:
        kalit = os.path.normcase(f.yol)
        if kalit in korilgan:
            continue
        korilgan.add(kalit)
        if himoyalangan_mi(f.yol):
            rad += 1
        else:
            xavfsiz.append(f)
    return xavfsiz, rad


def fayllarni_tozala(fayllar, sabab, usul="karantin"):
    """
    Tasdiq so'ramasdan tozalaydi (tasdiqni chaqiruvchi oladi) va tarixga yozadi.
    usul: "karantin" yoki "butunlay". Qaytaradi: natija lug'ati (ok, hajm, yoq, xatolar, rad).
    """
    xavfsiz, rad = xavfsizlarini_ajrat(fayllar)
    if usul == "karantin":
        natija = _karantinga_ol(xavfsiz, sabab) if xavfsiz else _yangi_natija()
        amal = "karantin"
    else:
        natija = _butunlay_ochir(xavfsiz)
        amal = "ochirish"
    natija["rad"] = rad
    if natija["ok"]:
        tarixga_yoz(amal, sabab, natija["ok"], natija["hajm"])
    return natija


def tarix():
    t = _json_oqi(TARIX_FAYL, [])
    return t if isinstance(t, list) else []


def tozalash_jarayoni(fayllar, sabab, tavsiya="karantin"):
    """
    Fayllarni foydalanuvchi tasdig'i bilan tozalaydi.
    tavsiya: "karantin" yoki "butunlay" — menyuda (tavsiya) deb belgilanadi.
    Qaytaradi: haqiqatda bo'shatilgan joy (bayt); karantin uchun 0.
    """
    xavfsiz, rad = xavfsizlarini_ajrat(fayllar)
    if rad:
        ui.ogoh(f"{rad} ta fayl tizim uchun muhim bo'lgani sababli ro'yxatdan chiqarildi.")
    if not xavfsiz:
        ui.info("Tozalanadigan fayl qolmadi.")
        return 0

    jami = sum(f.hajm for f in xavfsiz)
    ui.bolim("Tozalash")
    print(f"  Fayllar soni : {ui.son(len(xavfsiz))} ta")
    print(f"  Jami hajm    : {ui.hajm(jami)}")
    print(f"  Sabab        : {sabab}")
    print()
    print("  1) Karantinga ko'chirish — xavfsiz, keyin qayta tiklash mumkin"
          + (" (tavsiya)" if tavsiya == "karantin" else ""))
    print("  2) Butunlay o'chirish — qaytarib bo'lmaydi!"
          + (" (tavsiya)" if tavsiya == "butunlay" else ""))
    print("  0) Bekor qilish")
    print()
    standart = "1" if tavsiya == "karantin" else "2"
    while True:
        tanlov = ui.kirit("Tanlang", standart)
        if tanlov in ("0", "1", "2"):
            break
        ui.xato("Faqat 0, 1 yoki 2 ni kiriting.")
    if tanlov == "0":
        ui.info("Bekor qilindi. Hech narsa o'chirilmadi.")
        return 0

    if tanlov == "1":
        if not ui.ha_yoq(f"{ui.son(len(xavfsiz))} ta faylni karantinga ko'chiramizmi?", True):
            ui.info("Bekor qilindi.")
            return 0
    else:
        ui.diqqat("Bu fayllar BUTUNLAY o'chiriladi va qayta tiklab bo'lmaydi!")
        javob = ui.normallash(ui.kirit("Davom etish uchun OCHIRISH so'zini yozing (bekor qilish: Enter)"))
        if javob.replace("'", "") != "ochirish":
            ui.info("Bekor qilindi. Hech narsa o'chirilmadi.")
            return 0

    joy_oldin = bosh_joy()
    print()
    if tanlov == "1":
        natija = fayllarni_tozala(xavfsiz, sabab, "karantin")
        _natijani_korsat(natija, "karantin")
        return 0
    natija = fayllarni_tozala(xavfsiz, sabab, "butunlay")
    _natijani_korsat(natija, "butunlay")
    if natija["ok"]:
        joy_keyin = bosh_joy()
        if joy_oldin is not None and joy_keyin is not None:
            ui.info(f"Bo'sh joy: {ui.hajm(joy_oldin)} → {ui.hajm(joy_keyin)}")
    return natija["hajm"]


def bosh_papkalarni_ochir(papkalar):
    """Bo'sh papkalarni o'chiradi (ichkaridagilari oldin). os.rmdir faqat bo'sh papkani o'chiradi."""
    ok, xato = 0, 0
    for p in papkalar:
        if himoyalangan_mi(p):
            continue
        try:
            os.rmdir(p)
            ok += 1
        except OSError:
            xato += 1
    if ok:
        ui.muvaffaqiyat(f"{ui.son(ok)} ta bo'sh papka o'chirildi.")
        tarixga_yoz("papka", "Bo'sh papkalar", ok, 0)
    if xato:
        ui.ogoh(f"{ui.son(xato)} ta papkani o'chirib bo'lmadi (ichida fayl paydo bo'lgan yoki ruxsat yo'q).")
    return ok


# ------------------------------------------------------------------ Karantin
def _papka_olchami(papka):
    soni = hajm = 0
    for ildiz, _, fayllar in os.walk(str(papka)):
        for nom in fayllar:
            try:
                hajm += os.path.getsize(os.path.join(ildiz, nom))
                soni += 1
            except OSError:
                pass
    return soni, hajm


def karantin_toplamlari():
    natija = []
    try:
        if not KARANTIN_PAPKA.is_dir():
            return natija
        papkalar = sorted(p for p in KARANTIN_PAPKA.iterdir() if p.is_dir())
    except OSError:
        return natija
    for p in papkalar:
        m = _json_oqi(p / "manifest.json", None)
        if isinstance(m, dict):
            fl = m.get("fayllar", [])
            natija.append({"papka": p, "soni": len(fl), "hajm": sum(int(x.get("hajm", 0)) for x in fl),
                           "vaqt": m.get("vaqt", 0), "sabab": m.get("sabab", "")})
        else:
            soni, hajm = _papka_olchami(p)
            try:
                vaqt = p.stat().st_mtime
            except OSError:
                vaqt = 0
            natija.append({"papka": p, "soni": soni, "hajm": hajm, "vaqt": vaqt,
                           "sabab": "(manifest topilmadi)"})
    return natija


def karantin_eslatma():
    """Karantinda eskirgan fayllar bo'lsa, eslatma matnini qaytaradi."""
    chegara = time.time() - SOZLAMA["karantin_kun"] * 86400
    eski = [t for t in karantin_toplamlari() if t["vaqt"] and t["vaqt"] < chegara]
    if eski:
        soni = sum(t["soni"] for t in eski)
        hajm = sum(t["hajm"] for t in eski)
        return (f"Karantinda {SOZLAMA['karantin_kun']} kundan eski {ui.son(soni)} ta fayl "
                f"({ui.hajm(hajm)}) bor — joy bo'shatish uchun karantin bandini oching.")
    return None


def _chmod_va_qayta(funk, yol):
    try:
        os.chmod(yol, stat.S_IWRITE)
        funk(yol)
    except OSError:
        pass


def _rmtree(yol):
    if sys.version_info >= (3, 12):
        shutil.rmtree(str(yol), onexc=lambda f, p, e: _chmod_va_qayta(f, p))
    else:
        shutil.rmtree(str(yol), onerror=lambda f, p, e: _chmod_va_qayta(f, p))


def _bosh_nom(yol):
    asos, kengaytma = os.path.splitext(yol)
    i = 1
    while True:
        belgi = " (tiklangan)" if i == 1 else f" (tiklangan {i})"
        nom = asos + belgi + kengaytma
        if not os.path.lexists(nom):
            return nom
        i += 1


def toplamni_tikla(toplam):
    """
    Karantin to'plamini asl joyiga qaytaradi (ekranga hech narsa chiqarmaydi).
    Qaytaradi: (tiklangan_soni, hajm, xatolar Counter) yoki manifest bo'lmasa None.
    """
    manifest_yoli = toplam["papka"] / "manifest.json"
    m = _json_oqi(manifest_yoli, None)
    if not isinstance(m, dict):
        return None
    fayllar = m.get("fayllar", [])
    tiklangan, hajm = set(), 0
    xatolar = Counter()
    try:
        for i, y in enumerate(fayllar):
            manba = toplam["papka"] / y["saqlangan"]
            if not os.path.lexists(str(manba)):
                tiklangan.add(i)  # fayl yo'qolgan — yozuvni tashlab yuboramiz
                continue
            try:
                asl = y["asl"]
                papka = os.path.dirname(asl)
                if papka:
                    os.makedirs(papka, exist_ok=True)
                maqsad = _bosh_nom(asl) if os.path.lexists(asl) else asl
                shutil.move(str(manba), maqsad)
                tiklangan.add(i)
                hajm += int(y.get("hajm", 0))
            except OSError as e:
                xatolar[_xato_sababi(e)] += 1
            ui.progress(i + 1, len(fayllar), os.path.basename(y.get("asl", "")))
    except KeyboardInterrupt:
        ui.ogoh("Tiklash to'xtatildi.")
    ui.holat_tozala()
    qolgan = [y for i, y in enumerate(fayllar) if i not in tiklangan]
    soni = len(tiklangan)
    if qolgan:
        m["fayllar"] = qolgan
        _json_yoz(manifest_yoli, m)
    else:
        _rmtree(toplam["papka"])
    if soni:
        tarixga_yoz("tiklash", toplam["sabab"], soni, hajm)
    return soni, hajm, xatolar


def _tiklash(toplam):
    natija = toplamni_tikla(toplam)
    if natija is None:
        ui.xato("Bu to'plamni avtomatik tiklab bo'lmaydi (manifest fayli topilmadi).")
        ui.info(f"Fayllarni qo'lda ko'chirib olishingiz mumkin: {toplam['papka']}")
        return
    soni, hajm, xatolar = natija
    if soni:
        ui.muvaffaqiyat(f"{ui.son(soni)} ta fayl asl joyiga qaytarildi ({ui.hajm(hajm)}).")
    for sabab, k in xatolar.most_common(3):
        ui.ogoh(f"{k} ta faylni tiklab bo'lmadi — {sabab}")


def toplamni_ochir(toplam):
    """Karantin to'plamini butunlay o'chiradi (joy bo'shaydi)."""
    _rmtree(toplam["papka"])
    tarixga_yoz("karantin_ochirish", toplam["sabab"], toplam["soni"], toplam["hajm"])


_toplamni_ochir = toplamni_ochir  # eski nom (orqaga moslik)


def karantin_menyusi():
    while True:
        toplamlar = karantin_toplamlari()
        ui.sarlavha("KARANTIN")
        if not toplamlar:
            ui.info("Karantin bo'sh — hozircha tiklanadigan yoki o'chiriladigan fayllar yo'q.")
            return
        jami_soni = sum(t["soni"] for t in toplamlar)
        jami_hajm = sum(t["hajm"] for t in toplamlar)
        print("  Karantinga olingan fayllar o'chirilmagan, faqat chetga olib qo'yilgan.")
        print(f"  Jami: {len(toplamlar)} ta to'plam, {ui.son(jami_soni)} ta fayl, {ui.hajm(jami_hajm)}\n")
        qatorlar = [[i, ui.sana(t["vaqt"]), t["sabab"], ui.son(t["soni"]), ui.hajm(t["hajm"])]
                    for i, t in enumerate(toplamlar, 1)]
        ui.jadval(["#", "Sana", "Sabab", "Fayllar", "Hajmi"], qatorlar,
                  ["o", "c", "c", "o", "o"], moslash=2)
        tanlov = ui.menyu([
            ("1", "To'plamni asl joyiga QAYTA TIKLASH"),
            ("2", "To'plamni butunlay o'chirish (joy bo'shaydi)"),
            ("3", "Butun karantinni bo'shatish (joy bo'shaydi)"),
            ("4", f"{SOZLAMA['karantin_kun']} kundan eski to'plamlarni o'chirish"),
            ("0", "Orqaga"),
        ])
        if tanlov == "0":
            return
        if tanlov in ("1", "2"):
            raqam = ui.butun_son_kirit("To'plam raqami", 1, 1)
            if raqam > len(toplamlar):
                ui.xato("Bunday to'plam yo'q.")
                continue
            toplam = toplamlar[raqam - 1]
            if tanlov == "1":
                _tiklash(toplam)
            elif ui.ha_yoq(f"{ui.son(toplam['soni'])} ta fayl butunlay o'chiriladi. Ishonchingiz komilmi?"):
                _toplamni_ochir(toplam)
                ui.muvaffaqiyat(f"{ui.hajm(toplam['hajm'])} joy bo'shatildi.")
        elif tanlov == "3":
            if ui.ha_yoq(f"Karantindagi hamma narsa ({ui.hajm(jami_hajm)}) butunlay o'chiriladi. Davom etamizmi?"):
                for t in toplamlar:
                    _toplamni_ochir(t)
                ui.muvaffaqiyat(f"Karantin bo'shatildi — {ui.hajm(jami_hajm)} joy ochildi.")
        elif tanlov == "4":
            chegara = time.time() - SOZLAMA["karantin_kun"] * 86400
            eskilar = [t for t in toplamlar if t["vaqt"] and t["vaqt"] < chegara]
            if not eskilar:
                ui.info("Eskirgan to'plam yo'q.")
            elif ui.ha_yoq(f"{len(eskilar)} ta eski to'plam ({ui.hajm(sum(t['hajm'] for t in eskilar))}) o'chirilsinmi?"):
                for t in eskilar:
                    _toplamni_ochir(t)
                ui.muvaffaqiyat("Eski to'plamlar o'chirildi.")
        print()
