# -*- coding: utf-8 -*-
"""
rejalashtirish.py — avtomatlashtirish (3.0):

  • tezlashtir()          — bir bosishda: RAM + vaqtinchalik fayllar + DNS + (ixtiyoriy) quvvat rejimi
  • jim_tozalash()        — savolsiz xavfsiz tozalash (rejalashtirilgan vazifa uchun)
  • jadval_ornat()        — Windows Vazifalar rejalashtiruvchisida kunlik/haftalik tozalash
  • windows_bilan()       — dasturni Windows bilan birga ishga tushirish
  • karantin_avto()       — eskirgan karantin to'plamlarini o'chirish
"""
import os
import subprocess
import sys
import time
from pathlib import Path

from . import skaner, tozalash, ui, xotira
from .tozalash import SOZLAMA

WINDOWS = os.name == "nt"
_YASHIRIN = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}
VAZIFA_NOMI = "KompyuterTozalagich"
RUN_KALIT = r"Software\Microsoft\Windows\CurrentVersion\Run"
LOYIHA = Path(__file__).resolve().parent.parent
KUNLAR = {"MON": "Dushanba", "TUE": "Seshanba", "WED": "Chorshanba", "THU": "Payshanba",
          "FRI": "Juma", "SAT": "Shanba", "SUN": "Yakshanba"}
TEZ_TOIFALAR = ("temp", "sys_temp", "crash", "dx", "thumb", "do")  # tezlashtirishda tozalanadiganlar


# --------------------------------------------------------------- Ishga tushirish
def ishga_tushirish_buyrugi(*parametrlar):
    """Windows ilovasini ishga tushiradigan (dastur, [parametrlar]) — .exe yoki pythonw + windows_ilova.py."""
    if getattr(sys, "frozen", False):
        return sys.executable, list(parametrlar)
    exe = sys.executable
    if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
        exe = exe[:-10] + "pythonw.exe"
    return exe, [str(LOYIHA / "windows_ilova.py"), *parametrlar]


def _buyruq_qatori(*parametrlar):
    exe, p = ishga_tushirish_buyrugi(*parametrlar)
    return subprocess.list2cmdline([exe, *p])


# ---------------------------------------------------------------- Toifalar
def _skanerlangan_toifalar(kalitlar=None):
    toifalar = skaner.tizim_toifalari()
    korilgan = set()
    natija = []
    for t in toifalar:
        if t["xavf"] != "past" or (kalitlar and t["kalit"] not in kalitlar):
            continue
        skaner._toifani_skanerla(t, korilgan)
        natija.append(t)
    ui.holat_tozala()
    return natija


def karantin_avto(majburiy=False):
    """Sozlama yoqilgan bo'lsa, karantin_kun dan eski to'plamlarni o'chiradi. Qaytaradi: (soni, hajm)."""
    if not (majburiy or SOZLAMA.get("karantin_avto")):
        return 0, 0
    chegara = time.time() - SOZLAMA["karantin_kun"] * 86400
    soni = hajm = 0
    for t in tozalash.karantin_toplamlari():
        if t["vaqt"] and t["vaqt"] < chegara:
            tozalash.toplamni_ochir(t)
            soni += t["soni"]
            hajm += t["hajm"]
    return soni, hajm


# ------------------------------------------------------------- Tezlashtirish
def tezlashtir(quvvat=False, bosqich=None):
    """
    Bir bosishda optimallashtirish. bosqich(matn) — har qadamda chaqiriladi (ixtiyoriy).
    Qaytaradi: [(qadam_nomi, muvaffaqiyat, natija_matni)] va jami bo'shagan joy/RAM.
    """
    from . import asboblar, tarmoq
    qadamlar = []

    def xabar(matn):
        if bosqich:
            bosqich(matn)

    xabar("Operativ xotira tozalanmoqda...")
    ram = xotira.ramni_tozala(chuqur=True)
    qadamlar.append(("Operativ xotira (RAM)", True, f"{ui.hajm(ram['bushadi'])} bo'shatildi"))

    xabar("Vaqtinchalik fayllar qidirilmoqda...")
    toifalar = _skanerlangan_toifalar(TEZ_TOIFALAR)
    fayllar = [f for t in toifalar for f in t["fayllar"]]
    n = tozalash.fayllarni_tozala(fayllar, "Tezlashtirish", "butunlay") if fayllar else tozalash._yangi_natija()
    matn = f"{ui.son(n['ok'])} ta fayl, {ui.hajm(n['hajm'])} o'chirildi"
    if n["xatolar"]:
        matn += f" ({ui.son(sum(n['xatolar'].values()))} tasi band — o'tkazib yuborildi)"
    qadamlar.append(("Vaqtinchalik fayllar", True, matn))

    xabar("DNS keshi tozalanmoqda...")
    ok, matn = tarmoq.dns_tozala()
    qadamlar.append(("DNS keshi", ok, matn))

    if quvvat and WINDOWS:
        xabar("Quvvat rejimi o'zgartirilmoqda...")
        ok, matn = asboblar.quvvat_rejimini_tanla(asboblar.YUQORI_UNUMDORLIK)
        qadamlar.append(("Quvvat rejimi", ok, matn))

    k_soni, k_hajm = karantin_avto()
    if k_soni:
        qadamlar.append(("Eskirgan karantin", True, f"{ui.son(k_soni)} ta fayl, {ui.hajm(k_hajm)} o'chirildi"))
    return {"qadamlar": qadamlar, "disk": n["hajm"] + k_hajm, "ram": ram["bushadi"]}


def jim_tozalash():
    """Rejalashtirilgan vazifa uchun: savolsiz, faqat xavfsiz ("past") toifalar + karantin + RAM."""
    tozalash.sozlamalarni_yukla()
    toifalar = _skanerlangan_toifalar()
    fayllar = [f for t in toifalar for f in t["fayllar"]]
    n = tozalash.fayllarni_tozala(fayllar, "Rejalashtirilgan tozalash", "butunlay") if fayllar \
        else tozalash._yangi_natija()
    k_soni, k_hajm = karantin_avto()
    ram = xotira.ramni_tozala(chuqur=True)
    if ram["bushadi"]:
        tozalash.tarixga_yoz("ram", "Rejalashtirilgan tozalash", 0, ram["bushadi"])
    return {"fayllar": n["ok"], "disk": n["hajm"] + k_hajm, "ram": ram["bushadi"]}


# ------------------------------------------------- Vazifalar rejalashtiruvchisi
def _schtasks(*parametr):
    try:
        r = subprocess.run(["schtasks", *parametr], capture_output=True, timeout=30, **_YASHIRIN)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    return r.returncode == 0, (r.stdout or r.stderr).decode("oem" if WINDOWS else "utf-8", "replace").strip()


def jadval_ornat(davr, vaqt="12:00", kun="MON"):
    """davr: 'yoq' | 'kunlik' | 'haftalik'. Qaytaradi: (muvaffaqiyat, xabar)."""
    if not WINDOWS:
        return False, "Rejalashtirish faqat Windowsda qo'llab-quvvatlanadi (Linux/macOS da cron ishlating)."
    if davr == "yoq":
        ok, _ = _schtasks("/Delete", "/TN", VAZIFA_NOMI, "/F")
        return True, "Rejalashtirilgan tozalash o'chirildi."
    tr = _buyruq_qatori("--jim-tozalash")
    if len(tr) > 261:
        return False, "Dastur papkasining yo'li juda uzun — dasturni qisqaroq joyga ko'chiring."
    # /RL HIGHEST — dastur faqat Administrator sifatida ishlaydi, vazifa ham shunday ishga tushadi
    parametr = ["/Create", "/F", "/TN", VAZIFA_NOMI, "/TR", tr, "/ST", vaqt, "/RL", "HIGHEST"]
    parametr += ["/SC", "DAILY"] if davr == "kunlik" else ["/SC", "WEEKLY", "/D", kun]
    ok, matn = _schtasks(*parametr)
    if not ok:
        return False, f"Vazifani yaratib bo'lmadi: {matn[:200]}"
    qachon = f"har kuni {vaqt} da" if davr == "kunlik" else f"har {KUNLAR.get(kun, kun)} {vaqt} da"
    return True, f"Avtomatik tozalash yoqildi: {qachon}."


def jadval_bormi():
    return WINDOWS and _schtasks("/Query", "/TN", VAZIFA_NOMI)[0]


# --------------------------------------------- Windows bilan birga ishga tushirish
# Dastur faqat Administrator sifatida ishlaydi. Windows bunday dasturlarni reyestrdagi «Run» ro'yxatidan
# ishga tushirmaydi, shuning uchun Vazifalar rejalashtiruvchisidagi «eng yuqori huquqli» vazifa ishlatiladi:
# u tizimga kirishda UAC oynasisiz, Administrator sifatida ishga tushadi.
AVTOSTART_VAZIFA = "KompyuterTozalagich_Avtostart"


def _xml(matn):
    return (matn.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def _avtostart_xml(foydalanuvchi):
    exe, p = ishga_tushirish_buyrugi("--kichik")
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Kompyuter Tozalagich - Windows bilan birga fonda ishga tushirish</Description></RegistrationInfo>
  <Triggers>
    <LogonTrigger><Enabled>true</Enabled><UserId>{_xml(foydalanuvchi)}</UserId><Delay>PT5S</Delay></LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{_xml(foydalanuvchi)}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>HighestAvailable</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>false</StartWhenAvailable>
    <IdleSettings><StopOnIdleEnd>false</StopOnIdleEnd><RestartOnIdle>false</RestartOnIdle></IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec><Command>{_xml(exe)}</Command><Arguments>{_xml(subprocess.list2cmdline(p))}</Arguments></Exec>
  </Actions>
</Task>
"""


def _eski_run_qiymatini_ochir():
    """2.x–3.0 versiyalari yozgan reyestrdagi «Run» qiymati (endi vazifa ishlatiladi)."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KALIT, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, VAZIFA_NOMI)
    except OSError:
        pass


def windows_bilan(yoqilsin):
    """Qaytaradi: (muvaffaqiyat, xabar)."""
    if not WINDOWS:
        return False, "Faqat Windowsda qo'llab-quvvatlanadi."
    if not tozalash.admin_mi():
        return False, "Buning uchun dastur Administrator sifatida ishlashi kerak."
    _eski_run_qiymatini_ochir()
    if not yoqilsin:
        if windows_bilan_bormi():
            ok, matn = _schtasks("/Delete", "/TN", AVTOSTART_VAZIFA, "/F")
            if not ok:
                return False, f"O'chirib bo'lmadi: {matn[:200]}"
        return True, "Windows bilan birga ishga tushirish o'chirildi."
    foydalanuvchi = (f"{os.environ.get('USERDOMAIN', '')}\\{os.environ.get('USERNAME', '')}"
                     if os.environ.get("USERDOMAIN") else os.environ.get("USERNAME", ""))
    import tempfile
    fayl = Path(tempfile.gettempdir()) / f"{AVTOSTART_VAZIFA}_{os.getpid()}.xml"
    try:
        fayl.write_text(_avtostart_xml(foydalanuvchi), encoding="utf-16")
        ok, matn = _schtasks("/Create", "/F", "/TN", AVTOSTART_VAZIFA, "/XML", str(fayl))
    finally:
        try:
            fayl.unlink()
        except OSError:
            pass
    if not ok:
        return False, f"Vazifani yaratib bo'lmadi: {matn[:200]}"
    return True, "Dastur Windows bilan birga fonda (soat yonidagi ikonkada) Administrator sifatida ishga tushadi."


def windows_bilan_bormi():
    return WINDOWS and _schtasks("/Query", "/TN", AVTOSTART_VAZIFA)[0]


def eski_sozlamalarni_kochir():
    """Eski versiyalardan qolgan avtostart va rejalashtirilgan tozalashni Administrator rejimiga moslaydi."""
    if not (WINDOWS and tozalash.admin_mi()):
        return
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KALIT) as k:
            winreg.QueryValueEx(k, VAZIFA_NOMI)
        eski_run = True
    except OSError:
        eski_run = False
    if eski_run:
        windows_bilan(True)
    S = tozalash.SOZLAMA
    if S.get("jadval", "yoq") != "yoq" and jadval_bormi():
        ok, matn = _schtasks("/Query", "/TN", VAZIFA_NOMI, "/XML")
        if ok and "HighestAvailable" not in matn:
            jadval_ornat(S["jadval"], S["jadval_vaqt"], S["jadval_kun"])
