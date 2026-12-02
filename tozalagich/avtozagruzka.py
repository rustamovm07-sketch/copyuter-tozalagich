# -*- coding: utf-8 -*-
"""
avtozagruzka.py — kompyuter yoqilganda avtomatik ishga tushadigan dasturlar.

Windowsda dasturni o'chirish/yoqish Vazifalar dispetcheri (Task Manager) bilan
bir xil usulda bajariladi: dastur yozuvi o'chirilmaydi, faqat "StartupApproved"
bo'limida holati belgilanadi. Shuning uchun har qanday o'zgarishni qaytarish mumkin.
Linux/macOSda ro'yxat faqat ko'rish uchun.
"""
import glob
import os
import sys
from pathlib import Path

WINDOWS = os.name == "nt"
if WINDOWS:
    import winreg

_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN32 = r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run"
_TASDIQ = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"


def _element(nom, buyruq, joy, tur, ildiz=None, tasdiq_bolimi=None):
    return {"nom": nom, "buyruq": buyruq, "joy": joy, "tur": tur, "yoqilgan": True,
            "_ildiz": ildiz, "_tasdiq": tasdiq_bolimi}


# ----------------------------------------------------------------- Windows
def _windows_elementlari():
    natija = []
    manbalar = [
        (winreg.HKEY_CURRENT_USER, _RUN, "Ro'yxatga olish kitobi (joriy foydalanuvchi)", "Run"),
        (winreg.HKEY_LOCAL_MACHINE, _RUN, "Ro'yxatga olish kitobi (barcha foydalanuvchilar)", "Run"),
        (winreg.HKEY_LOCAL_MACHINE, _RUN32, "Ro'yxatga olish kitobi (32-bit)", "Run32"),
    ]
    for ildiz, kalit, joy, tasdiq in manbalar:
        try:
            with winreg.OpenKey(ildiz, kalit) as k:
                i = 0
                while True:
                    try:
                        nom, qiymat, _ = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    i += 1
                    if nom:
                        natija.append(_element(nom, str(qiymat), joy, "reestr", ildiz, tasdiq))
        except OSError:
            continue

    papkalar = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        papkalar.append((os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs\Startup"),
                         winreg.HKEY_CURRENT_USER, "Ishga tushirish papkasi (joriy foydalanuvchi)"))
    programdata = os.environ.get("ProgramData")
    if programdata:
        papkalar.append((os.path.join(programdata, r"Microsoft\Windows\Start Menu\Programs\StartUp"),
                         winreg.HKEY_LOCAL_MACHINE, "Ishga tushirish papkasi (barcha foydalanuvchilar)"))
    for papka, ildiz, joy in papkalar:
        try:
            fayllar = sorted(os.listdir(papka))
        except OSError:
            continue
        for nom in fayllar:
            if nom.lower() == "desktop.ini":
                continue
            natija.append(_element(nom, os.path.join(papka, nom), joy, "papka", ildiz, "StartupFolder"))

    for e in natija:
        e["yoqilgan"] = _tasdiq_holati(e)
    return natija


def _tasdiq_holati(e):
    """StartupApproved qiymatining birinchi bayti toq bo'lsa — dastur o'chirilgan."""
    try:
        with winreg.OpenKey(e["_ildiz"], _TASDIQ + "\\" + e["_tasdiq"]) as k:
            qiymat, _ = winreg.QueryValueEx(k, e["nom"])
        return not (isinstance(qiymat, bytes) and qiymat and qiymat[0] & 1)
    except OSError:
        return True


def holatini_ozgartir(e, yoqilsin):
    """Dasturni avtozagruzkada yoqadi yoki o'chiradi. Qaytaradi: (muvaffaqiyat, xabar)."""
    if not WINDOWS:
        return False, "Bu amal faqat Windowsda qo'llab-quvvatlanadi."
    malumot = bytes([0x02 if yoqilsin else 0x03]) + bytes(11)
    try:
        with winreg.CreateKeyEx(e["_ildiz"], _TASDIQ + "\\" + e["_tasdiq"], 0,
                                winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, e["nom"], 0, winreg.REG_BINARY, malumot)
    except PermissionError:
        return False, "Ruxsat yo'q — barcha foydalanuvchilar uchun dasturlarni Administrator o'zgartira oladi."
    except OSError as x:
        return False, f"O'zgartirib bo'lmadi: {x}"
    e["yoqilgan"] = yoqilsin
    amal = "yoqildi" if yoqilsin else "o'chirildi"
    return True, f"«{e['nom']}» avtozagruzkada {amal}."


# ----------------------------------------------------------- Linux / macOS
def _desktop_fayl(yol):
    malumot = {}
    try:
        with open(yol, encoding="utf-8", errors="ignore") as f:
            for satr in f:
                if "=" in satr and not satr.startswith("#"):
                    k, _, v = satr.partition("=")
                    malumot.setdefault(k.strip(), v.strip())
    except OSError:
        pass
    return malumot


def _linux_elementlari():
    natija = []
    uy = Path.home()
    papkalar = [(os.path.join(os.environ.get("XDG_CONFIG_HOME") or str(uy / ".config"), "autostart"),
                 "Foydalanuvchi autostart"), ("/etc/xdg/autostart", "Tizim autostart")]
    for papka, joy in papkalar:
        for yol in sorted(glob.glob(os.path.join(papka, "*.desktop"))):
            d = _desktop_fayl(yol)
            e = _element(d.get("Name") or os.path.basename(yol), d.get("Exec", ""), joy, "desktop")
            e["yoqilgan"] = (d.get("Hidden", "").lower() != "true"
                             and d.get("X-GNOME-Autostart-enabled", "").lower() != "false")
            natija.append(e)
    return natija


def _mac_elementlari():
    natija = []
    for papka, joy in ((str(Path.home() / "Library" / "LaunchAgents"), "Foydalanuvchi LaunchAgents"),
                       ("/Library/LaunchAgents", "Tizim LaunchAgents")):
        for yol in sorted(glob.glob(os.path.join(papka, "*.plist"))):
            natija.append(_element(os.path.basename(yol)[:-6], yol, joy, "plist"))
    return natija


def elementlar():
    """Avtomatik ishga tushadigan dasturlar ro'yxati."""
    try:
        if WINDOWS:
            return _windows_elementlari()
        if sys.platform == "darwin":
            return _mac_elementlari()
        return _linux_elementlari()
    except Exception:
        return []


def ozgartirish_mumkinmi():
    return WINDOWS
