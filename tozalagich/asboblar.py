# -*- coding: utf-8 -*-
"""
asboblar.py — tizim asboblari (3.0):

  • disk_salomatligi()      — fizik disklar holati (SMART), harorat, eskirish
  • ornatilgan_dasturlar()  — o'rnatilgan dasturlar ro'yxati, dasturni_ochir() — o'chirish
  • quvvat_rejimlari()      — quvvat rejimlari va ularni almashtirish
  • tiklash_nuqtasi_yarat() — Windows tizimni tiklash nuqtasi
  • fayl_turlari()          — papkada qaysi turdagi fayllar qancha joy egallaydi
  • maydalash()             — fayllarni qayta tiklab bo'lmaydigan qilib o'chirish

Funksiyalar ekranga hech narsa chiqarmaydi: konsol va Windows ilovasi ikkalasi ham ishlatadi.
"""
import json
import os
import re
import secrets
import subprocess
from collections import Counter

from . import tez, tozalash

WINDOWS = os.name == "nt"
_YASHIRIN = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}


def _powershell(buyruq, vaqt=60):
    """PowerShell buyrug'ini bajaradi. Qaytaradi: (muvaffaqiyat, matn)."""
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command",
             "[Console]::OutputEncoding=[Text.Encoding]::UTF8; " + buyruq],
            capture_output=True, timeout=vaqt, **_YASHIRIN)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    chiqish = r.stdout.decode("utf-8", "replace").strip()
    xato = r.stderr.decode("utf-8", "replace").strip()
    return r.returncode == 0, chiqish or xato


def _json_royxat(matn):
    try:
        d = json.loads(matn) if matn else []
    except ValueError:
        return []
    return d if isinstance(d, list) else [d]


# ============================================================ Disk salomatligi
_HOLATLAR = {"healthy": "Sog'lom", "warning": "Ogohlantirish", "unhealthy": "Nosoz", "unknown": "Noma'lum"}
_TURLAR = {"ssd": "SSD", "hdd": "HDD", "scm": "SCM", "unspecified": "Noma'lum"}


def disk_salomatligi():
    """
    [{'nom', 'turi', 'holat', 'daraja' ('ok'|'ogoh'|'xavf'|'?'), 'hajm', 'ulanish',
      'harorat', 'eskirish', 'soat', 'xatolar'}]
    Harorat/eskirish/soat ba'zi disklarda faqat Administrator rejimida ko'rinadi.
    """
    if not WINDOWS:
        return []
    ok, matn = _powershell(
        "Get-PhysicalDisk | ForEach-Object { $r = $_ | Get-StorageReliabilityCounter -ErrorAction SilentlyContinue; "
        "[pscustomobject]@{Nom=$_.FriendlyName; Turi=[string]$_.MediaType; Holat=[string]$_.HealthStatus; "
        "Hajm=[int64]$_.Size; Ulanish=[string]$_.BusType; Harorat=$r.Temperature; Eskirish=$r.Wear; "
        "Soat=$r.PowerOnHours; Xatolar=$r.ReadErrorsTotal} } | ConvertTo-Json -Compress", vaqt=45)
    natija = []
    for d in _json_royxat(matn) if ok else []:
        holat = str(d.get("Holat") or "unknown").lower()
        harorat = d.get("Harorat") or None
        eskirish = d.get("Eskirish")
        daraja = {"healthy": "ok", "warning": "ogoh", "unhealthy": "xavf"}.get(holat, "?")
        if daraja == "ok" and ((harorat and harorat >= 60) or (eskirish and eskirish >= 80)):
            daraja = "ogoh"
        natija.append({
            "nom": d.get("Nom") or "Disk", "turi": _TURLAR.get(str(d.get("Turi") or "").lower(), d.get("Turi") or "?"),
            "holat": _HOLATLAR.get(holat, holat), "daraja": daraja, "hajm": int(d.get("Hajm") or 0),
            "ulanish": d.get("Ulanish") or "", "harorat": harorat, "eskirish": eskirish,
            "soat": d.get("Soat") or None, "xatolar": d.get("Xatolar"),
        })
    return natija


# ======================================================== O'rnatilgan dasturlar
def _uninstall_kalitlari():
    import winreg
    yol = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
    return [(winreg.HKEY_LOCAL_MACHINE, yol, winreg.KEY_WOW64_64KEY),
            (winreg.HKEY_LOCAL_MACHINE, yol, winreg.KEY_WOW64_32KEY),
            (winreg.HKEY_CURRENT_USER, yol, 0)]


def ornatilgan_dasturlar():
    """[{'nom', 'versiya', 'nashriyot', 'sana' (YYYY-MM-DD), 'hajm' (bayt), 'ochirish', 'joy'}] — nom bo'yicha."""
    if not WINDOWS:
        return []
    import winreg

    def qiymat(k, nom):
        try:
            return winreg.QueryValueEx(k, nom)[0]
        except OSError:
            return None

    natija, korilgan = [], set()
    for ildiz, yol, bayroq in _uninstall_kalitlari():
        try:
            asosiy = winreg.OpenKey(ildiz, yol, 0, winreg.KEY_READ | bayroq)
        except OSError:
            continue
        with asosiy:
            i = 0
            while True:
                try:
                    ichki = winreg.EnumKey(asosiy, i)
                except OSError:
                    break
                i += 1
                try:
                    k = winreg.OpenKey(asosiy, ichki)
                except OSError:
                    continue
                with k:
                    nom = qiymat(k, "DisplayName")
                    if not nom or qiymat(k, "SystemComponent") == 1 or qiymat(k, "ParentKeyName"):
                        continue
                    if str(qiymat(k, "ReleaseType") or "").lower() in ("update", "hotfix", "security update"):
                        continue
                    versiya = str(qiymat(k, "DisplayVersion") or "")
                    kalit = (nom.lower(), versiya)
                    if kalit in korilgan:
                        continue
                    korilgan.add(kalit)
                    sana = str(qiymat(k, "InstallDate") or "")
                    if re.fullmatch(r"\d{8}", sana):
                        sana = f"{sana[:4]}-{sana[4:6]}-{sana[6:]}"
                    else:
                        sana = ""
                    hajm = qiymat(k, "EstimatedSize")
                    natija.append({
                        "nom": nom, "versiya": versiya, "nashriyot": str(qiymat(k, "Publisher") or ""),
                        "sana": sana, "hajm": int(hajm) * 1024 if isinstance(hajm, int) else 0,
                        "ochirish": qiymat(k, "UninstallString"),  # oynali (jim emas) o'chirish
                        "joy": str(qiymat(k, "InstallLocation") or ""),
                    })
    natija.sort(key=lambda d: d["nom"].lower())
    return natija


def _buyruqni_ajrat(buyruq):
    """'"C:\\a b\\un.exe" /S' -> ('C:\\a b\\un.exe', '/S')."""
    buyruq = buyruq.strip()
    if buyruq.startswith('"'):
        oxiri = buyruq.find('"', 1)
        if oxiri > 0:
            return buyruq[1:oxiri], buyruq[oxiri + 1:].strip()
    m = re.match(r"(.+?\.exe)\s*(.*)$", buyruq, re.IGNORECASE)
    if m:
        return m.group(1), m.group(2)
    return buyruq, ""


def dasturni_ochir(dastur):
    """Dasturning o'z o'chirish oynasini ochadi. Qaytaradi: (muvaffaqiyat, xabar)."""
    buyruq = dastur.get("ochirish")
    if not buyruq:
        return False, "Bu dastur uchun o'chirish buyrug'i topilmadi. Windows Sozlamalar → Ilovalar orqali o'chiring."
    exe, parametr = _buyruqni_ajrat(buyruq)
    try:
        import ctypes
        kod = ctypes.windll.shell32.ShellExecuteW(None, "open", exe, parametr, None, 1)
    except Exception as e:  # noqa: BLE001
        return False, f"Ishga tushirib bo'lmadi: {e}"
    if kod <= 32:
        return False, "O'chirish dasturini ishga tushirib bo'lmadi (ruxsat berilmadi yoki fayl topilmadi)."
    return True, f"«{dastur['nom']}» o'chirish oynasi ochildi. Ko'rsatmalarga amal qiling."


# =============================================================== Quvvat rejimi
QUVVAT_NOMLARI = {
    "381b4222-f694-41f0-9685-ff5bb260df2e": "Muvozanatli",
    "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": "Yuqori unumdorlik",
    "a1841308-3bce-4fc5-90ae-5e70b2f8f0a9": "Quvvatni tejash",
    "e9a42b02-d5df-448d-aa00-03f14749eb61": "Maksimal unumdorlik",
}
YUQORI_UNUMDORLIK = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"


def _powercfg(*parametr):
    try:
        r = subprocess.run(["powercfg", *parametr], capture_output=True, timeout=20, **_YASHIRIN)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    kodlash = "oem" if WINDOWS else "utf-8"
    return r.returncode == 0, (r.stdout or r.stderr).decode(kodlash, "replace")


def quvvat_rejimlari():
    """[{'guid', 'nom', 'faol'}]"""
    if not WINDOWS:
        return []
    ok, matn = _powercfg("/list")
    natija = []
    for m in re.finditer(r"([0-9a-fA-F]{8}-[0-9a-fA-F-]{27})\s+\((.+?)\)\s*(\*)?", matn if ok else ""):
        guid = m.group(1).lower()
        natija.append({"guid": guid, "nom": QUVVAT_NOMLARI.get(guid, m.group(2)), "faol": bool(m.group(3))})
    return natija


def quvvat_rejimini_tanla(guid):
    """Qaytaradi: (muvaffaqiyat, xabar). Yuqori unumdorlik yashirin bo'lsa, uni yaratadi."""
    guid = guid.lower()
    mavjud = {r["guid"] for r in quvvat_rejimlari()}
    if guid not in mavjud:
        if guid in QUVVAT_NOMLARI:
            ok, matn = _powercfg("-duplicatescheme", guid)
            m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F-]{27})", matn)
            if not ok or not m:
                return False, "Bu kompyuterda ushbu quvvat rejimi mavjud emas (zamonaviy kutish rejimli noutbuklarda bo'lishi mumkin)."
            guid = m.group(1).lower()
        else:
            return False, "Bunday quvvat rejimi topilmadi."
    ok, matn = _powercfg("/setactive", guid)
    nom = QUVVAT_NOMLARI.get(guid) or next((r["nom"] for r in quvvat_rejimlari() if r["guid"] == guid), guid)
    return (True, f"Quvvat rejimi: «{nom}».") if ok else (False, f"Almashtirib bo'lmadi: {matn.strip()[:150]}")


# ======================================================== Tizimni tiklash nuqtasi
def tiklash_nuqtasi_yarat(tavsif="Kompyuter Tozalagich"):
    """Qaytaradi: (muvaffaqiyat, xabar). Administrator kerak."""
    if not WINDOWS:
        return False, "Faqat Windowsda mavjud."
    if not tozalash.admin_mi():
        return False, "Tiklash nuqtasi yaratish uchun dasturni Administrator sifatida ishga tushiring."
    tavsif = re.sub(r"[^\w\s.\-]", "", tavsif)[:60] or "Kompyuter Tozalagich"
    ok, matn = _powershell(
        f"Checkpoint-Computer -Description '{tavsif}' -RestorePointType MODIFY_SETTINGS -WarningVariable w "
        "-ErrorAction Stop; if ($w) { 'OGOH:' + $w }", vaqt=300)
    if not ok:
        if "disabled" in matn.lower() or "o'chirilgan" in matn.lower():
            return False, "Tizimni tiklash o'chirilgan. Uni yoqing: Boshqaruv paneli → Tizim → Tizim himoyasi."
        return False, f"Yaratib bo'lmadi: {matn[:200]}"
    if matn.startswith("OGOH:"):
        return False, ("Windows 24 soat ichida faqat bitta tiklash nuqtasi yaratishga ruxsat beradi — "
                       "bugun allaqachon yaratilgan.")
    return True, f"«{tavsif}» tiklash nuqtasi yaratildi."


def tiklash_nuqtalari():
    """[{'tavsif', 'sana', 'raqam'}] — Administrator kerak."""
    if not WINDOWS or not tozalash.admin_mi():
        return []
    ok, matn = _powershell(
        "Get-ComputerRestorePoint | ForEach-Object { [pscustomobject]@{Tavsif=$_.Description; "
        "Sana=$_.ConvertToDateTime($_.CreationTime).ToString('yyyy-MM-dd HH:mm'); Raqam=$_.SequenceNumber} } "
        "| ConvertTo-Json -Compress", vaqt=60)
    return [{"tavsif": d.get("Tavsif", ""), "sana": d.get("Sana", ""), "raqam": d.get("Raqam")}
            for d in _json_royxat(matn)] if ok else []


def tizim_tiklashni_och():
    try:
        subprocess.Popen(["rstrui.exe"])
        return True, "Tizimni tiklash oynasi ochildi."
    except OSError as e:
        return False, str(e)


# ================================================================ Fayl turlari
FAYL_TURLARI = {
    "Videolar": "mp4 mkv avi mov wmv flv webm m4v mpg mpeg 3gp ts vob",
    "Rasmlar": "jpg jpeg png gif bmp webp heic heif tif tiff raw cr2 nef svg ico psd",
    "Musiqa": "mp3 wav flac aac ogg m4a wma opus aiff",
    "Hujjatlar": "pdf doc docx xls xlsx ppt pptx txt rtf odt ods odp csv md epub djvu",
    "Arxivlar": "zip rar 7z tar gz bz2 xz tgz cab",
    "Disk obrazlari": "iso img vhd vhdx vmdk dmg",
    "Dasturlar": "exe msi msix appx apk dll sys",
    "Kod": "py js ts java c cpp h cs go rs php html css json xml sql sh bat ps1 ipynb",
}
_TUR_XARITA = {k: tur for tur, kengaytmalar in FAYL_TURLARI.items() for k in kengaytmalar.split()}


def _kengaytmalar_python(ildiz, toxtat):
    from . import skaner
    stat, n = {}, 0
    for yol, st in skaner.fayllarni_aylan([ildiz], chetlash=set(), yashirin_otkaz=False):
        k = os.path.splitext(yol)[1][1:].lower()
        h, s = stat.get(k, (0, 0))
        stat[k] = (h + st.st_size, s + 1)
        n += 1
        if toxtat and n % 2000 == 0 and toxtat():
            break
    return stat


def fayl_turlari(ildiz, toxtat=None):
    """
    Qaytaradi: {'turlar': [{'tur', 'hajm', 'soni'}] (hajm bo'yicha),
                'kengaytmalar': [(kengaytma, hajm, soni)] (eng kattasi 25 ta), 'jami': bayt}
    """
    ildiz = os.path.abspath(ildiz)
    if tez.MAVJUD:
        stat = tez.kengaytmalar([ildiz], tozalash.himoya_royxati(), tozalash.RUXSAT_ILDIZLARI, toxtat)
    else:
        stat = _kengaytmalar_python(ildiz, toxtat)
    turlar = Counter()
    sonlar = Counter()
    for k, (hajm, soni) in stat.items():
        tur = _TUR_XARITA.get(k, "Boshqalar")
        turlar[tur] += hajm
        sonlar[tur] += soni
    return {
        "turlar": [{"tur": t, "hajm": h, "soni": sonlar[t]} for t, h in turlar.most_common()],
        "kengaytmalar": sorted(((k or "(kengaytmasiz)", h, s) for k, (h, s) in stat.items()),
                               key=lambda x: x[1], reverse=True)[:25],
        "jami": sum(turlar.values()),
    }


# ================================================================== Maydalagich
def _maydala_bitta(yol, otish):
    hajm = os.path.getsize(yol)
    try:
        os.chmod(yol, 0o666)
    except OSError:
        pass
    blok = 1024 * 1024
    with open(yol, "r+b", buffering=0) as f:
        for o in range(otish):
            f.seek(0)
            qoldi = hajm
            while qoldi > 0:
                n = min(blok, qoldi)
                f.write(secrets.token_bytes(n) if o % 2 == 0 else b"\x00" * n)
                qoldi -= n
            f.flush()
            os.fsync(f.fileno())
        f.truncate(0)
    # nomini ham yashirish uchun tasodifiy nomga o'zgartiriladi
    yangi = os.path.join(os.path.dirname(yol), secrets.token_hex(8))
    os.replace(yol, yangi)
    os.remove(yangi)
    return hajm


def maydalash(yollar, otish=1, progress=None):
    """
    Fayllarni (papka berilsa — ichidagi hamma fayllarni) ustidan tasodifiy ma'lumot yozib o'chiradi.
    Qaytaradi: natija lug'ati (ok, hajm, yoq, xatolar, rad) — tozalash.fayllarni_tozala bilan bir xil.
    SSD disklarda texnik sabablarga ko'ra 100% kafolat yo'q (TRIM / wear-levelling).
    """
    fayllar, papkalar = [], []
    for y in yollar:
        if os.path.isdir(y) and not os.path.islink(y):
            papkalar.append(y)
            for ildiz, _, nomlar in os.walk(y):
                fayllar += [os.path.join(ildiz, n) for n in nomlar]
        else:
            fayllar.append(y)
    n = tozalash._yangi_natija()
    n["rad"] = 0
    for i, y in enumerate(fayllar, 1):
        if tozalash.himoyalangan_mi(y):
            n["rad"] += 1
            continue
        try:
            if not os.path.lexists(y):
                n["yoq"] += 1
            else:
                n["hajm"] += _maydala_bitta(y, max(1, int(otish)))
                n["ok"] += 1
        except OSError as e:
            n["xatolar"][tozalash._xato_sababi(e)] += 1
        if progress:
            progress(i, len(fayllar))
    for p in sorted(papkalar, key=len, reverse=True):  # bo'sh qolgan papkalar
        for ildiz, _, _ in sorted(os.walk(p, topdown=False), key=lambda x: len(x[0]), reverse=True):
            try:
                if not tozalash.himoyalangan_mi(ildiz):
                    os.rmdir(ildiz)
            except OSError:
                pass
    if n["ok"]:
        tozalash.tarixga_yoz("maydalash", "Fayl maydalagich", n["ok"], n["hajm"])
    return n
