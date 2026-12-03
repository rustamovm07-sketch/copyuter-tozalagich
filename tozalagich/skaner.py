# -*- coding: utf-8 -*-
"""
skaner.py — keraksiz fayllar, katta fayllar, eski fayllar va bo'sh papkalarni
qidirish. Fayllarni o'chirish bu yerda emas: hammasi tozalash.py orqali,
foydalanuvchi tasdig'idan keyin bajariladi.
"""
import fnmatch
import glob
import heapq
import os
import string
import sys
import tempfile
import time
from pathlib import Path

from . import tez, tozalash, ui
from .tozalash import SOZLAMA, Fayl, admin_mi


# ------------------------------------------------------------ Umumiy yurish
def _chetlash_nomlari():
    """Skanerlashda o'tkazib yuboriladigan papka nomlari (kichik harflarda)."""
    nomlar = {"node_modules", ".git", ".svn", ".hg", "venv", ".venv", "site-packages",
              "__pycache__", "$recycle.bin", "system volume information", "windowsapps",
              "lost+found", ".kompyuter_tozalagich"}
    if os.name == "nt":
        nomlar.add("appdata")
    if sys.platform == "darwin":
        nomlar.add("library")
    return nomlar


CHETLASH_PAPKALAR = _chetlash_nomlari()
CHETLASH_KERAKSIZ = CHETLASH_PAPKALAR - {"__pycache__"}


def fayllarni_aylan(ildizlar, chetlash=None, yashirin_otkaz=True, tekshir_himoya=True):
    """
    Papkalarni rekursiv aylanib, har bir oddiy fayl uchun (yo'l, stat) beradi.
    Symlink'lar kuzatilmaydi, tizim papkalari va dasturiy papkalar o'tkazib yuboriladi.
    Windowsda C++ skaner (tez.py) mavjud bo'lsa, ishni o'sha bajaradi.
    """
    chetlash = CHETLASH_PAPKALAR if chetlash is None else chetlash
    korilgan, stek = set(), []
    for ildiz in ildizlar:
        kalit = os.path.normcase(os.path.abspath(ildiz))
        if kalit not in korilgan:
            korilgan.add(kalit)
            stek.append(ildiz)
    if tez.MAVJUD:
        yield from tez.aylan([os.path.abspath(p) for p in stek], chetlash, tozalash.himoya_royxati(),
                             tozalash.RUXSAT_ILDIZLARI, yashirin_otkaz, tekshir_himoya)
        return
    while stek:
        papka = stek.pop()
        try:
            with os.scandir(papka) as it:
                yozuvlar = list(it)
        except OSError:
            continue
        for e in yozuvlar:
            try:
                if e.is_symlink():
                    continue
                if e.is_dir(follow_symlinks=False):
                    nom = e.name.lower()
                    if nom in chetlash or (yashirin_otkaz and nom.startswith(".")):
                        continue
                    if tekshir_himoya and tozalash.himoyalangan_mi(e.path):
                        continue
                    kalit = os.path.normcase(os.path.abspath(e.path))
                    if kalit in korilgan:
                        continue
                    korilgan.add(kalit)
                    stek.append(e.path)
                elif e.is_file(follow_symlinks=False):
                    yield e.path, e.stat(follow_symlinks=False)
            except OSError:
                continue


# ------------------------------------------------------------ Papka tanlash
def standart_papkalar():
    """Foydalanuvchining shaxsiy papkalari (+ sozlamalardagi qo'shimcha papkalar)."""
    asoslar = [Path.home()]
    onedrive = os.environ.get("OneDrive")
    if onedrive:
        asoslar.append(Path(onedrive))
    natija, korilgan = [], set()
    for asos in asoslar:
        for nom in ("Downloads", "Documents", "Desktop", "Pictures", "Videos", "Music"):
            p = asos / nom
            kalit = os.path.normcase(str(p))
            if p.is_dir() and kalit not in korilgan:
                korilgan.add(kalit)
                natija.append(str(p))
    for p in SOZLAMA["qoshimcha_papkalar"]:
        if os.path.isdir(p) and os.path.normcase(os.path.abspath(p)) not in korilgan:
            korilgan.add(os.path.normcase(os.path.abspath(p)))
            natija.append(p)
    return natija or [str(Path.home())]


def papka_tanlash():
    """Foydalanuvchidan skanerlanadigan papkalarni so'raydi. Bekor qilinsa None qaytaradi."""
    ui.bolim("Qaysi papkalarni tekshiramiz?")
    std = standart_papkalar()
    nomlar = ", ".join(os.path.basename(p) or p for p in std)
    print(f"  1) Shaxsiy papkalar ({nomlar})")
    print("  2) Boshqa papka yoki butun disk (yo'lini o'zim yozaman)")
    print("  0) Bekor qilish")
    print()
    while True:
        tanlov = ui.kirit("Tanlang", "1")
        if tanlov == "0":
            return None
        if tanlov == "1":
            return std
        if tanlov == "2":
            break
        ui.xato("Faqat 0, 1 yoki 2 ni kiriting.")
    while True:
        yol = ui.kirit("Papka yo'li (masalan, D:\\ yoki /home/ali/Videos; bekor qilish: Enter)")
        if not yol:
            return None
        yol = os.path.abspath(os.path.expanduser(yol.strip().strip('"').strip("'")))
        if not os.path.isdir(yol):
            ui.xato("Bunday papka topilmadi. Yo'lni tekshirib qaytadan kiriting.")
            continue
        if tozalash.himoyalangan_mi(yol):
            ui.xato("Bu tizim papkasi — himoya uchun tekshirilmaydi.")
            continue
        return [yol]


# ---------------------------------------------------- Tizim keraksizlari
def _toifa(kalit, nom, izoh, ildizlar, xavf="past", min_soat=0, naqsh=None,
           egasi=False, yashirin=False):
    return {"kalit": kalit, "nom": nom, "izoh": izoh, "ildizlar": list(ildizlar),
            "xavf": xavf, "min_soat": min_soat, "naqsh": naqsh, "egasi": egasi,
            "yashirin": yashirin, "fayllar": [], "hajm": 0}


def _qattiq_disklar():
    """Windows: ichki (qattiq) disklar harflari."""
    try:
        import ctypes
        maska = ctypes.windll.kernel32.GetLogicalDrives()
        return [h for i, h in enumerate(string.ascii_uppercase)
                if maska & (1 << i) and ctypes.windll.kernel32.GetDriveTypeW(f"{h}:\\") == 3]
    except Exception:
        return [os.environ.get("SystemDrive", "C:")[0]]


def tizim_toifalari():
    """Joriy operatsion tizim uchun ma'lum xavfsiz tozalash joylari ro'yxati."""
    uy = str(Path.home())
    j = os.path.join
    T = []
    if os.name == "nt":
        local = os.environ.get("LOCALAPPDATA") or j(uy, "AppData", "Local")
        tizim = os.environ.get("SystemRoot", r"C:\Windows")
        temp = os.environ.get("TEMP") or tempfile.gettempdir()
        T.append(_toifa("temp", "Vaqtinchalik fayllar (Temp)",
                        "Dasturlar qoldirgan, 1 kundan eski vaqtinchalik fayllar.",
                        [temp, j(local, "Temp")], min_soat=24))
        if admin_mi():
            sys_temp = j(tizim, "Temp")
            tozalash.ruxsat_qosh(sys_temp)
            T.append(_toifa("sys_temp", "Tizim vaqtinchalik fayllari (Windows\\Temp)",
                            "Windows papkasidagi 1 kundan eski vaqtinchalik fayllar.",
                            [sys_temp], min_soat=24))
        bazalar = [j(local, "Google", "Chrome", "User Data"),
                   j(local, "Microsoft", "Edge", "User Data"),
                   j(local, "BraveSoftware", "Brave-Browser", "User Data"),
                   j(local, "Vivaldi", "User Data"),
                   j(local, "Yandex", "YandexBrowser", "User Data"),
                   j(local, "Opera Software", "Opera Stable"),
                   j(local, "Opera Software", "Opera GX Stable")]
        ildizlar = []
        for baza in bazalar:
            for profil in ("Default", "Profile *", ""):
                for kesh in ("Cache", "Code Cache", "GPUCache", "DawnCache"):
                    ildizlar += glob.glob(j(baza, profil, kesh))
            for kesh in ("ShaderCache", "GrShaderCache"):
                ildizlar += glob.glob(j(baza, kesh))
        ildizlar += glob.glob(j(local, "Mozilla", "Firefox", "Profiles", "*", "cache2"))
        T.append(_toifa("brauzer", "Brauzer keshi (Chrome, Edge, Firefox, Opera...)",
                        "Saytlarning vaqtinchalik fayllari. Parol, tarix va xatcho'plarga TEGILMAYDI.",
                        ildizlar))
        T.append(_toifa("thumb", "Miniatyura (eskiz) keshi",
                        "Explorer rasm eskizlari keshi; Windows uni o'zi qayta yaratadi.",
                        [j(local, "Microsoft", "Windows", "Explorer")], naqsh=("thumbcache_*.db",)))
        T.append(_toifa("crash", "Xato hisobotlari va dump fayllari",
                        "Dasturlar yiqilganda qolgan hisobotlar.",
                        [j(local, "CrashDumps"), j(local, "Microsoft", "Windows", "WER")]))
        T.append(_toifa("dev", "Dasturchi keshlari (pip, npm)",
                        "Yuklab olingan paketlar keshi; kerak bo'lsa qayta yuklanadi.",
                        [j(local, "pip", "Cache"), j(local, "npm-cache")]))
        T.append(_toifa("dx", "DirectX va grafik drayver keshi",
                        "O'yin va dasturlarning shader keshi; kerak bo'lsa qayta yaratiladi.",
                        [j(local, "D3DSCache"), j(local, "NVIDIA", "DXCache"), j(local, "NVIDIA", "GLCache"),
                         j(local, "AMD", "DxCache"), j(local, "AMD", "GLCache")], min_soat=24))
        if admin_mi():
            T += _windows_kengaytirilgan(tizim)
        savat = []
        for harf in _qattiq_disklar():
            p = f"{harf}:\\$Recycle.Bin"
            if os.path.isdir(p):
                tozalash.ruxsat_qosh(p)
                savat.append(p)
        T.append(_toifa("savat", "Savat (Recycle Bin)",
                        "Savatdagi fayllar. Tozalagandan keyin qayta tiklab bo'lmaydi!",
                        savat, xavf="o'rta"))
    elif sys.platform == "darwin":
        T.append(_toifa("temp", "Vaqtinchalik fayllar",
                        "1 kundan eski, faqat sizga tegishli vaqtinchalik fayllar.",
                        [tempfile.gettempdir()], min_soat=24, egasi=True, yashirin=True))
        T.append(_toifa("dev", "Dasturchi keshlari (pip, npm)",
                        "Yuklab olingan paketlar keshi.",
                        [j(uy, "Library", "Caches", "pip"), j(uy, ".npm", "_cacache")]))
        T.append(_toifa("log", "Dastur jurnallari (loglar)", "7 kundan eski jurnal fayllari.",
                        [j(uy, "Library", "Logs")], min_soat=24 * 7))
        T.append(_toifa("savat", "Savat (Trash)",
                        "Savatdagi fayllar. Tozalagandan keyin qayta tiklab bo'lmaydi!",
                        [j(uy, ".Trash")], xavf="o'rta"))
        T.append(_toifa("kesh", "Dastur keshlari (~/Library/Caches)",
                        "Barcha dasturlarning keshi; dasturlar o'zi qayta yaratadi.",
                        [j(uy, "Library", "Caches")], xavf="o'rta", yashirin=True))
    else:
        kesh = os.environ.get("XDG_CACHE_HOME") or j(uy, ".cache")
        T.append(_toifa("temp", "Vaqtinchalik fayllar (/tmp, /var/tmp)",
                        "1 kundan eski, faqat sizga tegishli fayllar (.pid, .lock, .sock tegilmaydi).",
                        [tempfile.gettempdir(), "/var/tmp"], min_soat=24, egasi=True, yashirin=True))
        T.append(_toifa("thumb", "Miniatyura (eskiz) keshi", "Rasm eskizlari keshi.",
                        [j(kesh, "thumbnails")]))
        T.append(_toifa("brauzer", "Brauzer keshi (Chrome, Firefox, Brave...)",
                        "Saytlarning vaqtinchalik fayllari. Parol va tarixga TEGILMAYDI.",
                        [j(kesh, x) for x in ("google-chrome", "chromium", "mozilla", "BraveSoftware",
                                              "microsoft-edge", "opera", "vivaldi")]))
        T.append(_toifa("dev", "Dasturchi keshlari (pip, npm)",
                        "Yuklab olingan paketlar keshi.",
                        [j(kesh, "pip"), j(uy, ".npm", "_cacache")]))
        T.append(_toifa("savat", "Savat (Trash)",
                        "Savatdagi fayllar. Tozalagandan keyin qayta tiklab bo'lmaydi!",
                        [j(uy, ".local", "share", "Trash", "files"),
                         j(uy, ".local", "share", "Trash", "info")], xavf="o'rta"))
        T.append(_toifa("kesh", "Boshqa dastur keshlari (~/.cache)",
                        "Dasturlar keshi (ba'zilari qayta yuklab olinishi kerak bo'ladi).",
                        [kesh], xavf="o'rta", yashirin=True))
    return T


def _windows_kengaytirilgan(tizim):
    """Administrator rejimidagi kengaytirilgan Windows tozalash (3.0)."""
    j = os.path.join
    programdata = os.environ.get("ProgramData", r"C:\ProgramData")
    joylar = {
        "wu": [j(tizim, "SoftwareDistribution", "Download")],
        "do": [j(tizim, "ServiceProfiles", "NetworkService", "AppData", "Local", "Microsoft", "Windows",
                 "DeliveryOptimization", "Cache")],
        "jurnal": [j(tizim, "Logs", "CBS"), j(tizim, "Logs", "DISM"), j(tizim, "Logs", "MeasuredBoot"),
                   j(tizim, "Panther")],
        "wer": [j(programdata, "Microsoft", "Windows", "WER", "ReportArchive"),
                j(programdata, "Microsoft", "Windows", "WER", "ReportQueue")],
    }
    for royxat in joylar.values():
        for p in royxat:
            tozalash.ruxsat_qosh(p)
    return [
        _toifa("wu", "Windows Update yuklamalari keshi",
               "O'rnatib bo'lingan yangilanishlarning yuklab olingan fayllari (7 kundan eski).",
               joylar["wu"], xavf="o'rta", min_soat=24 * 7),
        _toifa("do", "Yetkazib berishni optimallashtirish keshi",
               "Windows yangilanishlarini boshqa kompyuterlarga ulashish uchun saqlangan nusxalar.",
               joylar["do"], min_soat=24),
        _toifa("jurnal", "Windows tizim jurnallari (CBS, DISM)",
               "O'rnatish va yangilanish jurnallari, 14 kundan eski.",
               joylar["jurnal"], naqsh=("*.log", "*.cab", "*.etl", "*.xml"), min_soat=24 * 14),
        _toifa("wer", "Tizim xato hisobotlari arxivi",
               "Barcha foydalanuvchilar dasturlari yiqilganda yig'ilgan hisobotlar.",
               joylar["wer"]),
    ]


def maxfiylik_toifalari():
    """Maxfiylik izlari (3.0): oxirgi ochilgan fayllar ro'yxati, jump list va h.k. Faqat ro'yxatlar — fayllaringiz emas."""
    uy = str(Path.home())
    j = os.path.join
    T = []
    if os.name == "nt":
        appdata = os.environ.get("APPDATA") or j(uy, "AppData", "Roaming")
        local = os.environ.get("LOCALAPPDATA") or j(uy, "AppData", "Local")
        recent = j(appdata, "Microsoft", "Windows", "Recent")
        T.append(_toifa("recent", "Oxirgi ochilgan fayllar ro'yxati",
                        "Explorer va «Tezkor kirish»dagi oxirgi fayllar yorliqlari. Fayllarning o'zi o'chirilmaydi.",
                        [recent], naqsh=("*.lnk",)))
        T.append(_toifa("jump", "Dasturlarning tezkor ro'yxatlari (jump list)",
                        "Vazifalar panelida dastur ustiga o'ng tugma bosilganda chiqadigan oxirgi fayllar.",
                        [j(recent, "AutomaticDestinations"), j(recent, "CustomDestinations")]))
        T.append(_toifa("office", "Office oxirgi fayllar keshi",
                        "Word, Excel va boshqalarning oxirgi hujjatlar ro'yxati keshi.",
                        [j(appdata, "Microsoft", "Office", "Recent")]))
        T.append(_toifa("qidiruv", "Explorer qidiruv va ilova keshi",
                        "Explorer va Windows qidiruvining vaqtinchalik ma'lumotlari.",
                        [j(local, "Microsoft", "Windows", "INetCache"),
                         j(local, "Microsoft", "Windows", "WebCache.old")], min_soat=24))
        T.append(_toifa("clip", "Ekran tasvirlari keshi (Snipping Tool)",
                        "Vaqtinchalik saqlangan skrinshotlar.",
                        [j(local, "Packages", "Microsoft.ScreenSketch_8wekyb3d8bbwe", "TempState")]))
    else:
        T.append(_toifa("recent", "Oxirgi ochilgan fayllar ro'yxati",
                        "Fayl menejeridagi oxirgi fayllar ro'yxati.",
                        [j(uy, ".local", "share")], naqsh=("recently-used.xbel",), yashirin=True))
    return T


def maxfiylik_skanerla():
    toifalar = maxfiylik_toifalari()
    korilgan = set()
    for t in toifalar:
        _toifani_skanerla(t, korilgan)
    ui.holat_tozala()
    return toifalar


_POSIX_ISTISNO = (".pid", ".lock", ".sock", ".socket")


def _toifani_skanerla(t, korilgan):
    hozir = time.time()
    chegara = t["min_soat"] * 3600
    uid = getattr(os, "getuid", None)
    for ildiz in t["ildizlar"]:
        if not os.path.isdir(ildiz):
            continue
        for yol, st in fayllarni_aylan([ildiz], chetlash=set(), yashirin_otkaz=t["yashirin"]):
            kalit = os.path.normcase(yol)
            if kalit in korilgan:
                continue
            nom = os.path.basename(yol)
            if t["naqsh"] and not any(fnmatch.fnmatch(nom, p) for p in t["naqsh"]):
                continue
            if t["egasi"]:
                if uid and st.st_uid != uid():
                    continue
                if nom.startswith(".") or nom.lower().endswith(_POSIX_ISTISNO):
                    continue
            if chegara and hozir - st.st_mtime < chegara:
                continue
            if tozalash.himoyalangan_mi(yol):
                continue
            korilgan.add(kalit)
            t["fayllar"].append(Fayl(yol, st.st_size, st.st_mtime))
            t["hajm"] += st.st_size
            ui.holat(f"Skanerlanmoqda: {t['nom']} — {ui.son(len(t['fayllar']))} ta fayl")


def _tizim_toifalarini_skanerla():
    ui.bolim("Tizim keraksiz fayllari skanerlanmoqda")
    toifalar = tizim_toifalari()
    korilgan = set()
    for t in toifalar:
        _toifani_skanerla(t, korilgan)
    ui.holat_tozala()
    if os.name == "nt" and not admin_mi():
        ui.info("Dasturni Administrator sifatida ishga tushirsangiz, Windows\\Temp ham tekshiriladi.")
    return toifalar


# --------------------------------------------- Papkalardagi keraksiz fayllar
_BOSH_ISTISNO = {"__init__.py", "__init__.pyi", "py.typed", "empty", "nul"}

# (kalit, nom, izoh, xavf, shart(yol, nom_kichik, kengaytma, stat, yosh_kun))
KENGAYTMA_QOIDALARI = [
    ("thumbs", "Tizim kesh fayllari (Thumbs.db, .DS_Store)",
     "Windows/macOS avtomatik yaratadigan eskiz fayllari.", "past",
     lambda yol, nom, e, st, yosh: nom in ("thumbs.db", "ehthumbs.db", ".ds_store")),
    ("tmp", "Vaqtinchalik fayllar (*.tmp, *.temp)",
     "Dasturlar qoldirgan, 3 kundan eski .tmp/.temp fayllar.", "past",
     lambda yol, nom, e, st, yosh: e in (".tmp", ".temp") and yosh >= 3),
    ("dump", "Xato (dump) fayllari (*.dmp, *.mdmp)",
     "Dastur yiqilganda qolgan xotira nusxalari (ko'pincha juda katta).", "past",
     lambda yol, nom, e, st, yosh: e in (".dmp", ".mdmp")),
    ("log", "Eski jurnal fayllari (*.log, 30 kundan eski)",
     "30 kundan beri o'zgarmagan log fayllar.", "past",
     lambda yol, nom, e, st, yosh: e == ".log" and yosh >= 30),
    ("pyc", "Python keshi (__pycache__ ichidagi *.pyc)",
     "Python o'zi qayta yaratadigan kompilyatsiya keshi.", "past",
     lambda yol, nom, e, st, yosh: e == ".pyc"
     and os.path.basename(os.path.dirname(yol)).lower() == "__pycache__"),
    ("bak", "Eski zaxira nusxalari (*.bak, *.old, *.orig)",
     "30 kundan eski zaxira fayllar. Ba'zan kerakli bo'lishi mumkin — ko'rib chiqing.", "o'rta",
     lambda yol, nom, e, st, yosh: e in (".bak", ".old", ".orig") and yosh >= 30),
    ("yarim", "Tugallanmagan yuklamalar (*.crdownload, *.part)",
     "7 kundan eski, oxiriga yetmagan yuklab olishlar.", "o'rta",
     lambda yol, nom, e, st, yosh: e in (".crdownload", ".part", ".partial") and yosh >= 7),
    ("bosh", "Bo'sh fayllar (0 bayt)",
     "Hajmi nolga teng fayllar. Ba'zan dastur uchun kerak bo'lishi mumkin.", "o'rta",
     lambda yol, nom, e, st, yosh: st.st_size == 0 and nom not in _BOSH_ISTISNO
     and not nom.startswith(".")),
]


def _papka_toifalari(ildizlar):
    toifalar = [_toifa(k, nom, izoh, [], xavf=xavf) for k, nom, izoh, xavf, _ in KENGAYTMA_QOIDALARI]
    xarita = {t["kalit"]: t for t in toifalar}
    qoidalar = [(q[0], q[4]) for q in KENGAYTMA_QOIDALARI]
    hozir, n = time.time(), 0
    ui.bolim("Papkalar skanerlanmoqda")
    for yol, st in fayllarni_aylan(ildizlar, chetlash=CHETLASH_KERAKSIZ):
        n += 1
        if n % 200 == 0:
            ui.holat(f"Skanerlanmoqda: {ui.son(n)} ta fayl ko'rib chiqildi...")
        nom = os.path.basename(yol).lower()
        kengaytma = os.path.splitext(nom)[1]
        yosh = (hozir - st.st_mtime) / 86400.0
        for kalit, shart in qoidalar:
            if shart(yol, nom, kengaytma, st, yosh):
                t = xarita[kalit]
                t["fayllar"].append(Fayl(yol, st.st_size, st.st_mtime))
                t["hajm"] += st.st_size
                break
    ui.holat_tozala()
    ui.info(f"Jami {ui.son(n)} ta fayl ko'rib chiqildi.")
    return toifalar


# ------------------------------------------------- Toifalarni ko'rsatish/tozalash
def _toifa_fayllarini_korsat(t):
    ui.bolim(t["nom"])
    print("  " + t["izoh"])
    eng_katta = heapq.nlargest(25, t["fayllar"], key=lambda f: f.hajm)
    print(f"  (eng katta {len(eng_katta)} ta fayl ko'rsatilmoqda)\n")
    ui.jadval(["Hajmi", "O'zgargan", "Joylashuvi"],
              [[ui.hajm(f.hajm), ui.sana(f.vaqt), f.yol] for f in eng_katta],
              ["o", "c", "c"], moslash=2)


def toifalarni_boshqar(toifalar):
    """Topilgan toifalarni jadvalda ko'rsatadi, tanlanganlarini tozalaydi. Bo'shatilgan hajmni qaytaradi."""
    toifalar = [t for t in toifalar if t["fayllar"]]
    if not toifalar:
        ui.muvaffaqiyat("Keraksiz fayl topilmadi — kompyuteringiz toza!")
        return 0
    while True:
        ui.bolim("Topilgan keraksiz fayllar")
        qatorlar = []
        for i, t in enumerate(toifalar, 1):
            xavf = ui.rang(t["xavf"], ui.YASHIL if t["xavf"] == "past" else ui.SARIQ)
            qatorlar.append([i, t["nom"], ui.son(len(t["fayllar"])), ui.hajm(t["hajm"]), xavf])
        ui.jadval(["#", "Toifa", "Fayllar", "Hajmi", "Xavf"], qatorlar,
                  ["o", "c", "o", "o", "c"], moslash=1)
        jami_soni = sum(len(t["fayllar"]) for t in toifalar)
        jami_hajm = sum(t["hajm"] for t in toifalar)
        print(f"\n  JAMI: {ui.son(jami_soni)} ta fayl, {ui.hajm(jami_hajm)}")
        print("""
  Buyruqlar:
    1,3,4    — shu toifalarni tozalash (oraliq ham mumkin: 1-4)
    tavsiya  — faqat "past" xavfli (butunlay xavfsiz) toifalarni tozalash
    hammasi  — hamma toifani tozalash
    k2       — 2-toifadagi fayllarni ko'rish
    Enter    — orqaga""")
        javob = ui.normallash(ui.kirit("Tanlang"))
        if not javob:
            return 0
        if javob.startswith("k") and javob[1:].strip().isdigit():
            raqam = int(javob[1:].strip())
            if 1 <= raqam <= len(toifalar):
                _toifa_fayllarini_korsat(toifalar[raqam - 1])
            else:
                ui.xato("Bunday toifa yo'q.")
            continue
        if javob in ("tavsiya", "t"):
            tanlov = {i for i, t in enumerate(toifalar, 1) if t["xavf"] == "past"}
            if not tanlov:
                ui.info("Xavfsiz (past xavfli) toifa yo'q. Kerakli toifalarni qo'lda tanlang.")
                continue
        else:
            tanlov = ui.raqamlarni_ol(javob, len(toifalar))
            if tanlov is None:
                ui.xato("Noto'g'ri kiritildi. Masalan: 1,3  yoki  1-4  yoki  hammasi")
                continue
        tanlanganlar = [toifalar[i - 1] for i in sorted(tanlov)]
        fayllar = [f for t in tanlanganlar for f in t["fayllar"]]
        hammasi_xavfsiz = all(t["xavf"] == "past" for t in tanlanganlar)
        nomlar = ", ".join(dict.fromkeys(t["nom"].split(" (")[0] for t in tanlanganlar))
        usul = tozalash.SOZLAMA.get("standart_usul", "aqlli")
        if usul == "aqlli":
            usul = "butunlay" if hammasi_xavfsiz else "karantin"
        return tozalash.tozalash_jarayoni(fayllar, "Keraksiz fayllar: " + nomlar, usul)


def tizim_keraksizlarini_tozala():
    return toifalarni_boshqar(_tizim_toifalarini_skanerla())


def papka_keraksizlarini_tozala(ildizlar=None):
    if ildizlar is None:
        ildizlar = papka_tanlash()
        if not ildizlar:
            return 0
    return toifalarni_boshqar(_papka_toifalari(ildizlar))


def keraksiz_menyusi():
    ui.sarlavha("KERAKSIZ FAYLLARNI TOPISH VA TOZALASH")
    tanlov = ui.menyu([
        ("1", "Tizim keraksizlari: Temp, brauzer keshi, savat... (tez va xavfsiz)"),
        ("2", "Papkalardagi keraksizlar: .tmp, .bak, .log, Thumbs.db, bo'sh fayllar..."),
        ("3", "Ikkalasini birga tekshirish"),
        ("0", "Orqaga"),
    ])
    if tanlov == "0":
        return 0
    toifalar = []
    if tanlov in ("1", "3"):
        toifalar += _tizim_toifalarini_skanerla()
    if tanlov in ("2", "3"):
        ildizlar = papka_tanlash()
        if ildizlar:
            toifalar += _papka_toifalari(ildizlar)
        elif tanlov == "2":
            return 0
    return toifalarni_boshqar(toifalar)


# ----------------------------------------------------- Katta va eski fayllar
def eng_kattalar(ildizlar, soni, min_hajm=0, eski_chegara=None):
    """
    Eng katta `soni` ta fayl. min_hajm — minimal hajm (bayt);
    eski_chegara — berilsa, faqat shu vaqtdan (unix) oldin o'zgargan va bo'sh bo'lmagan fayllar.
    """
    if tez.MAVJUD:
        ui.holat("Skanerlanmoqda (C++ tezkor rejim)...", True)
        natija = tez.eng_kattalar([os.path.abspath(p) for p in ildizlar], CHETLASH_PAPKALAR,
                                  tozalash.himoya_royxati(), tozalash.RUXSAT_ILDIZLARI, soni,
                                  min_hajm=min_hajm, eski_chegara=eski_chegara,
                                  bosh_emas=eski_chegara is not None)
        ui.holat_tozala()
        return [Fayl(y, h, v) for y, h, v in natija]
    if eski_chegara is None:
        return _eng_kattalar(ildizlar, lambda st: st.st_size >= min_hajm, soni)
    return _eng_kattalar(ildizlar, lambda st: st.st_size >= min_hajm and st.st_size > 0
                         and st.st_mtime < eski_chegara, soni)


def _eng_kattalar(ildizlar, shart, soni):
    """Shartga mos fayllardan eng katta `soni` tasini qaytaradi (Python varianti)."""
    uyum, n = [], 0
    for yol, st in fayllarni_aylan(ildizlar):
        n += 1
        if n % 300 == 0:
            ui.holat(f"Skanerlanmoqda: {ui.son(n)} ta fayl ko'rib chiqildi...")
        if shart(st):
            yozuv = (st.st_size, yol, st.st_mtime)
            if len(uyum) < soni:
                heapq.heappush(uyum, yozuv)
            else:
                heapq.heappushpop(uyum, yozuv)
    ui.holat_tozala()
    return [Fayl(y, h, v) for h, y, v in sorted(uyum, reverse=True)]


def fayllarni_tanlab_tozala(fayllar, sabab):
    """Ro'yxatni jadvalda ko'rsatadi; foydalanuvchi tanlaganlarini tozalaydi."""
    qatorlar = [[i, ui.hajm(f.hajm), ui.sana(f.vaqt), f.yol] for i, f in enumerate(fayllar, 1)]
    ui.jadval(["#", "Hajmi", "O'zgargan", "Joylashuvi"], qatorlar, ["o", "o", "c", "c"], moslash=3)
    print("\n  Tozalash uchun raqamlarni kiriting (masalan: 1,3,5-8  yoki  hammasi). Enter — orqaga.")
    while True:
        javob = ui.kirit("Tanlang")
        if not javob:
            return 0
        tanlov = ui.raqamlarni_ol(javob, len(fayllar))
        if tanlov is None:
            ui.xato("Noto'g'ri kiritildi. Masalan: 1,3  yoki  2-5  yoki  hammasi")
            continue
        return tozalash.tozalash_jarayoni([fayllar[i - 1] for i in sorted(tanlov)], sabab, "karantin")


def katta_fayllar_menyusi(ildizlar=None):
    ui.sarlavha("KATTA FAYLLARNI TOPISH")
    if ildizlar is None:
        ildizlar = papka_tanlash()
        if not ildizlar:
            return 0
    mb = ui.butun_son_kirit("Minimal fayl hajmi (MB)", SOZLAMA["katta_mb"], 1)
    ui.bolim(f"{ui.son(mb)} MB dan katta fayllar qidirilmoqda")
    fayllar = eng_kattalar(ildizlar, 50, min_hajm=mb * 1024 * 1024)
    if not fayllar:
        ui.muvaffaqiyat(f"{ui.son(mb)} MB dan katta fayl topilmadi.")
        return 0
    ui.info(f"Eng katta {len(fayllar)} ta fayl (jami {ui.hajm(sum(f.hajm for f in fayllar))}):\n")
    return fayllarni_tanlab_tozala(fayllar, "Katta fayllar")


def eski_fayllar_menyusi(ildizlar=None):
    ui.sarlavha("ESKI (ISHLATILMAGAN) FAYLLAR")
    if ildizlar is None:
        ildizlar = papka_tanlash()
        if not ildizlar:
            return 0
    kun = ui.butun_son_kirit("Necha kundan beri o'zgartirilmagan fayllarni izlaymiz", SOZLAMA["eski_kun"], 1)
    chegara = time.time() - kun * 86400
    ui.bolim(f"{ui.son(kun)} kundan beri o'zgarmagan fayllar qidirilmoqda")
    fayllar = eng_kattalar(ildizlar, 100, eski_chegara=chegara)
    if not fayllar:
        ui.muvaffaqiyat("Bunday eski fayl topilmadi.")
        return 0
    ui.info(f"Eng katta {len(fayllar)} ta eski fayl (jami {ui.hajm(sum(f.hajm for f in fayllar))}):\n")
    ui.ogoh("Eski fayl — keraksiz fayl degani emas. Faqat o'zingiz ishonchingiz komil bo'lganlarini tanlang.")
    return fayllarni_tanlab_tozala(fayllar, "Eski fayllar")


# ------------------------------------------------------ Papkalar hajmi tahlili
SHU_PAPKA = "(shu papkadagi fayllar)"


def papka_hajmlari(ildiz, toxtat=None):
    """
    `ildiz` ichidagi har bir papka (va to'g'ridan-to'g'ri fayllar) qancha joy egallashini hisoblaydi.
    Qaytaradi: [{'nom', 'yol', 'hajm', 'soni', 'papka'}], hajm kamayish tartibida.
    toxtat — True qaytarsa hisoblash to'xtatiladigan funksiya (grafik ilova uchun).
    """
    natija = []
    shu = {"nom": SHU_PAPKA, "yol": ildiz, "hajm": 0, "soni": 0, "papka": False}
    try:
        with os.scandir(ildiz) as it:
            yozuvlar = list(it)
    except OSError:
        return natija
    n = 0
    for e in yozuvlar:
        try:
            if e.is_symlink():
                continue
            if e.is_file(follow_symlinks=False):
                shu["hajm"] += e.stat(follow_symlinks=False).st_size
                shu["soni"] += 1
                continue
            if not e.is_dir(follow_symlinks=False) or tozalash.himoyalangan_mi(e.path):
                continue
        except OSError:
            continue
        yozuv = {"nom": e.name, "yol": e.path, "hajm": 0, "soni": 0, "papka": True}
        if tez.MAVJUD:
            ui.holat(f"Hisoblanmoqda: {e.name}...", True)
            yozuv["hajm"], yozuv["soni"] = tez.papka_hajmi(os.path.abspath(e.path), tozalash.himoya_royxati(),
                                                         tozalash.RUXSAT_ILDIZLARI, toxtat)
            natija.append(yozuv)
            if toxtat and toxtat():
                break
            continue
        for _, st in fayllarni_aylan([e.path], chetlash=set(), yashirin_otkaz=False):
            yozuv["hajm"] += st.st_size
            yozuv["soni"] += 1
            n += 1
            if n % 500 == 0:
                ui.holat(f"Hisoblanmoqda: {e.name} — {ui.son(n)} ta fayl...")
                if toxtat and toxtat():
                    break
        natija.append(yozuv)
        if toxtat and toxtat():
            break
    ui.holat_tozala()
    if shu["soni"]:
        natija.append(shu)
    natija.sort(key=lambda x: x["hajm"], reverse=True)
    return natija


def papka_hajmi_menyusi():
    ui.sarlavha("PAPKALAR HAJMI — DISKDA NIMA KO'P JOY EGALLAYAPTI?")
    yol = ui.kirit("Qaysi papkani tahlil qilamiz? (masalan, C:\\ yoki D:\\Kinolar)", str(Path.home()))
    yol = os.path.abspath(os.path.expanduser(yol.strip().strip('"').strip("'")))
    while True:
        if not os.path.isdir(yol):
            ui.xato("Bunday papka topilmadi.")
            return 0
        ui.bolim(f"Hisoblanmoqda: {yol}")
        royxat = papka_hajmlari(yol)
        jami = sum(x["hajm"] for x in royxat) or 1
        qatorlar = []
        for i, x in enumerate(royxat[:30], 1):
            foiz = x["hajm"] * 100.0 / jami
            nom = x["nom"] + (os.sep if x["papka"] else "")
            qatorlar.append([i, ui.hajm(x["hajm"]), f"{ui.bar(foiz, 10)} {foiz:4.1f}%", ui.son(x["soni"]), nom])
        if qatorlar:
            ui.jadval(["#", "Hajmi", "Ulushi", "Fayllar", "Nomi"], qatorlar,
                      ["o", "o", "c", "o", "c"], moslash=4)
        else:
            ui.info("Papka bo'sh yoki uni o'qib bo'lmadi.")
        print(f"\n  JAMI: {ui.hajm(sum(x['hajm'] for x in royxat))}")
        print("  Raqam — papka ichiga kirish,  ..  — yuqoriga,  Enter — chiqish")
        javob = ui.kirit("Tanlang").strip()
        if not javob:
            return 0
        if javob == "..":
            yol = os.path.dirname(yol) or yol  # diskning ildizida o'z joyida qoladi
            continue
        if javob.isdigit() and 1 <= int(javob) <= len(qatorlar) and royxat[int(javob) - 1]["papka"]:
            yol = royxat[int(javob) - 1]["yol"]
            continue
        ui.xato("Noto'g'ri tanlov.")


# ----------------------------------------------------------- Bo'sh papkalar
def _bosh_rekursiv(papka, natija, uy):
    """Papka (ichidagi hamma narsa bilan) bo'sh bo'lsa True; bo'shlarini `natija`ga qo'shadi."""
    try:
        with os.scandir(papka) as it:
            yozuvlar = list(it)
    except OSError:
        return False
    bosh = True
    for e in yozuvlar:
        try:
            if e.is_symlink() or not e.is_dir(follow_symlinks=False):
                bosh = False
                continue
            nom = e.name.lower()
            if nom in CHETLASH_PAPKALAR or nom.startswith(".") or tozalash.himoyalangan_mi(e.path):
                bosh = False
                continue
            if not _bosh_rekursiv(e.path, natija, uy):
                bosh = False
        except OSError:
            bosh = False
    ota = os.path.normcase(os.path.dirname(os.path.abspath(papka)))
    if bosh and ota != uy:  # foydalanuvchi uy papkasining to'g'ridan-to'g'ri ichidagilariga tegmaymiz
        natija.append(papka)
    return bosh


def bosh_papkalarni_top(ildizlar):
    uy = os.path.normcase(str(Path.home()))
    natija = []
    for ildiz in ildizlar:
        bu = []
        try:
            _bosh_rekursiv(ildiz, bu, uy)
        except RecursionError:
            pass
        asl = os.path.normcase(os.path.abspath(ildiz))
        natija += [p for p in bu if os.path.normcase(os.path.abspath(p)) != asl]
    korilgan, tozasi = set(), []
    for p in natija:
        if p not in korilgan:
            korilgan.add(p)
            tozasi.append(p)
    return tozasi


def bosh_papkalar_menyusi(ildizlar=None):
    ui.sarlavha("BO'SH PAPKALAR")
    if ildizlar is None:
        ildizlar = papka_tanlash()
        if not ildizlar:
            return 0
    ui.bolim("Bo'sh papkalar qidirilmoqda")
    papkalar = bosh_papkalarni_top(ildizlar)
    if not papkalar:
        ui.muvaffaqiyat("Bo'sh papka topilmadi.")
        return 0
    ui.info(f"{ui.son(len(papkalar))} ta bo'sh papka topildi:\n")
    kenglik = ui.terminal_kengligi() - 6
    for p in papkalar[:30]:
        print("   • " + ui.qisqartir(p, kenglik))
    if len(papkalar) > 30:
        print(f"   ... va yana {ui.son(len(papkalar) - 30)} ta")
    print()
    if ui.ha_yoq(f"{ui.son(len(papkalar))} ta bo'sh papkani o'chiramizmi?", True):
        tozalash.bosh_papkalarni_ochir(papkalar)
    else:
        ui.info("Bekor qilindi.")
    return 0
