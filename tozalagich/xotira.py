# -*- coding: utf-8 -*-
"""
xotira.py — operativ xotirani (RAM) tozalash.

Windows:
  • Oddiy rejim — har bir dasturning "ishchi to'plami" (working set) qisqartiriladi:
    ishlatilmay turgan sahifalar RAMdan chiqariladi. Administrator huquqi shart emas
    (faqat o'zingizning dasturlaringizga ta'sir qiladi).
  • Chuqur rejim (Administrator) — qo'shimcha ravishda tizimning barcha ishchi
    to'plamlari bo'shatiladi, o'zgartirilgan sahifalar diskka yoziladi va
    "standby" (kutish) keshi tozalanadi.
Linux:  sahifa keshi tozalanadi (drop_caches) — root huquqi kerak.
macOS:  `purge` buyrug'i — root huquqi kerak.

Eslatma: bu dasturlarni yopmaydi va ma'lumot yo'qotmaydi. Dasturlar kerakli
sahifalarni keyin qayta yuklaydi, shuning uchun natija vaqtinchalik bo'lishi mumkin.
"""
import os
import subprocess
import sys
import time

try:
    import psutil
except ImportError:
    psutil = None

WINDOWS = os.name == "nt"

if WINDOWS:
    import ctypes
    from ctypes import wintypes

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _psapi = ctypes.WinDLL("psapi", use_last_error=True)
    _advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    _ntdll = ctypes.WinDLL("ntdll")

    class _MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    class _LUID(ctypes.Structure):
        _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]

    class _LUID_AND_ATTRIBUTES(ctypes.Structure):
        _fields_ = [("Luid", _LUID), ("Attributes", wintypes.DWORD)]

    class _TOKEN_PRIVILEGES(ctypes.Structure):
        _fields_ = [("PrivilegeCount", wintypes.DWORD), ("Privileges", _LUID_AND_ATTRIBUTES * 1)]

    _kernel32.OpenProcess.restype = wintypes.HANDLE
    _kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    _kernel32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(_MEMORYSTATUSEX)]
    _psapi.EmptyWorkingSet.argtypes = [wintypes.HANDLE]
    _psapi.EmptyWorkingSet.restype = wintypes.BOOL
    _psapi.EnumProcesses.argtypes = [ctypes.POINTER(wintypes.DWORD), wintypes.DWORD,
                                     ctypes.POINTER(wintypes.DWORD)]
    _advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                           ctypes.POINTER(wintypes.HANDLE)]
    _advapi32.LookupPrivilegeValueW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR,
                                                ctypes.POINTER(_LUID)]
    _advapi32.AdjustTokenPrivileges.argtypes = [wintypes.HANDLE, wintypes.BOOL,
                                                ctypes.POINTER(_TOKEN_PRIVILEGES), wintypes.DWORD,
                                                ctypes.c_void_p, ctypes.c_void_p]
    _ntdll.NtSetSystemInformation.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
    _ntdll.NtSetSystemInformation.restype = ctypes.c_long

    _PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    _PROCESS_SET_QUOTA = 0x0100
    _TOKEN_ADJUST_PRIVILEGES = 0x0020
    _TOKEN_QUERY = 0x0008
    _SE_PRIVILEGE_ENABLED = 0x0002
    _SYSTEM_MEMORY_LIST_INFORMATION = 80
    # SYSTEM_MEMORY_LIST_COMMAND qiymatlari
    _MEMORY_EMPTY_WORKING_SETS = 2
    _MEMORY_FLUSH_MODIFIED_LIST = 3
    _MEMORY_PURGE_STANDBY_LIST = 4


def admin_mi():
    try:
        if WINDOWS:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        return os.geteuid() == 0
    except Exception:
        return False


# ------------------------------------------------------------- Holat
def xotira_holati():
    """{'jami', 'bosh', 'band', 'foiz'} (baytlarda) yoki aniqlab bo'lmasa None."""
    if psutil is not None:
        try:
            vm = psutil.virtual_memory()
            return {"jami": vm.total, "bosh": vm.available,
                    "band": vm.total - vm.available, "foiz": vm.percent}
        except Exception:
            pass
    if WINDOWS:
        ms = _MEMORYSTATUSEX()
        ms.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
        if _kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            band = ms.ullTotalPhys - ms.ullAvailPhys
            return {"jami": ms.ullTotalPhys, "bosh": ms.ullAvailPhys, "band": band,
                    "foiz": band * 100.0 / ms.ullTotalPhys if ms.ullTotalPhys else 0.0}
        return None
    try:
        qiymatlar = {}
        with open("/proc/meminfo", encoding="ascii", errors="ignore") as f:
            for satr in f:
                nom, _, qolgan = satr.partition(":")
                qiymatlar[nom] = int(qolgan.split()[0]) * 1024
        jami = qiymatlar["MemTotal"]
        bosh = qiymatlar.get("MemAvailable", qiymatlar.get("MemFree", 0))
        return {"jami": jami, "bosh": bosh, "band": jami - bosh,
                "foiz": (jami - bosh) * 100.0 / jami if jami else 0.0}
    except (OSError, KeyError, ValueError, IndexError):
        return None


def eng_kop_ram_yeyotganlar(soni=10):
    """[(pid, nom, rss)] — eng ko'p RAM ishlatayotgan jarayonlar (psutil kerak)."""
    if psutil is None:
        return []
    royxat = []
    for p in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            mem = p.info.get("memory_info")
            if p.info.get("pid") and mem:
                royxat.append((p.info["pid"], p.info.get("name") or "?", mem.rss))
        except psutil.Error:
            continue
    royxat.sort(key=lambda x: x[2], reverse=True)
    return royxat[:soni]


# ------------------------------------------------------------- Windows
def _jarayon_idlari():
    if psutil is not None:
        try:
            return psutil.pids()
        except Exception:
            pass
    hajm = 4096
    while True:
        massiv = (wintypes.DWORD * hajm)()
        qaytgan = wintypes.DWORD()
        if not _psapi.EnumProcesses(massiv, ctypes.sizeof(massiv), ctypes.byref(qaytgan)):
            return []
        soni = qaytgan.value // ctypes.sizeof(wintypes.DWORD)
        if soni < hajm:
            return list(massiv[:soni])
        hajm *= 2


def _ishchi_toplamlarni_qisqartir():
    """Har bir jarayonning ishchi to'plamini bo'shatadi. Qaytaradi: (muvaffaqiyatli, rad_etilgan)."""
    ok = rad = 0
    huquq = _PROCESS_QUERY_LIMITED_INFORMATION | _PROCESS_SET_QUOTA
    for pid in _jarayon_idlari():
        if pid in (0, 4):  # System Idle va System
            continue
        h = _kernel32.OpenProcess(huquq, False, pid)
        if not h:
            rad += 1
            continue
        try:
            if _psapi.EmptyWorkingSet(h):
                ok += 1
            else:
                rad += 1
        finally:
            _kernel32.CloseHandle(h)
    return ok, rad


def _imtiyozni_yoq(nom):
    token = wintypes.HANDLE()
    if not _advapi32.OpenProcessToken(_kernel32.GetCurrentProcess(),
                                      _TOKEN_ADJUST_PRIVILEGES | _TOKEN_QUERY, ctypes.byref(token)):
        return False
    try:
        luid = _LUID()
        if not _advapi32.LookupPrivilegeValueW(None, nom, ctypes.byref(luid)):
            return False
        tp = _TOKEN_PRIVILEGES()
        tp.PrivilegeCount = 1
        tp.Privileges[0].Luid = luid
        tp.Privileges[0].Attributes = _SE_PRIVILEGE_ENABLED
        ctypes.set_last_error(0)
        if not _advapi32.AdjustTokenPrivileges(token, False, ctypes.byref(tp), 0, None, None):
            return False
        return ctypes.get_last_error() == 0  # 1300 = imtiyoz berilmagan
    finally:
        _kernel32.CloseHandle(token)


def _xotira_royxati_buyrugi(buyruq):
    qiymat = ctypes.c_int(buyruq)
    return _ntdll.NtSetSystemInformation(_SYSTEM_MEMORY_LIST_INFORMATION,
                                         ctypes.byref(qiymat), ctypes.sizeof(qiymat)) == 0


def _windows_chuqur():
    """Tizim darajasidagi tozalash. Qaytaradi: bajarilgan amallar nomlari ro'yxati."""
    if not _imtiyozni_yoq("SeProfileSingleProcessPrivilege"):
        return []
    bajarildi = []
    for buyruq, nom in ((_MEMORY_EMPTY_WORKING_SETS, "tizim ishchi to'plamlari"),
                        (_MEMORY_FLUSH_MODIFIED_LIST, "o'zgartirilgan sahifalar ro'yxati"),
                        (_MEMORY_PURGE_STANDBY_LIST, "standby (kutish) keshi")):
        if _xotira_royxati_buyrugi(buyruq):
            bajarildi.append(nom)
    return bajarildi


# ------------------------------------------------------------- Asosiy funksiya
def ramni_tozala(chuqur=True):
    """
    Operativ xotirani tozalaydi va natijani qaytaradi:
    {'oldin', 'keyin' — xotira_holati(), 'bushadi' — bayt,
     'jarayonlar', 'rad' — qisqartirilgan/ochib bo'lmagan jarayonlar soni,
     'tizim' — bajarilgan tizim amallari, 'xabarlar' — foydalanuvchi uchun izohlar}
    """
    oldin = xotira_holati()
    natija = {"oldin": oldin, "keyin": None, "bushadi": 0, "jarayonlar": 0, "rad": 0,
              "tizim": [], "xabarlar": []}
    admin = admin_mi()

    if WINDOWS:
        natija["jarayonlar"], natija["rad"] = _ishchi_toplamlarni_qisqartir()
        if chuqur:
            if admin:
                natija["tizim"] = _windows_chuqur()
                if not natija["tizim"]:
                    natija["xabarlar"].append("Tizim keshini tozalab bo'lmadi (imtiyoz berilmadi).")
            else:
                natija["xabarlar"].append(
                    "Chuqur tozalash (standby keshi) uchun dasturni Administrator sifatida ishga tushiring.")
    elif sys.platform.startswith("linux"):
        if admin:
            try:
                os.sync()
                with open("/proc/sys/vm/drop_caches", "w") as f:
                    f.write("3\n")
                natija["tizim"].append("sahifa keshi (drop_caches)")
            except OSError as e:
                natija["xabarlar"].append(f"Keshni tozalab bo'lmadi: {e}")
        else:
            natija["xabarlar"].append("Linuxda RAM keshini tozalash uchun root kerak: sudo python main.py")
    elif sys.platform == "darwin":
        if admin:
            try:
                subprocess.run(["purge"], check=True, timeout=120)
                natija["tizim"].append("purge")
            except (OSError, subprocess.SubprocessError) as e:
                natija["xabarlar"].append(f"purge bajarilmadi: {e}")
        else:
            natija["xabarlar"].append("macOSda RAMni tozalash uchun root kerak: sudo python3 main.py")
    else:
        natija["xabarlar"].append("Bu operatsion tizimda RAMni tozalash qo'llab-quvvatlanmaydi.")

    time.sleep(0.7)  # hisoblagichlar yangilanishi uchun
    keyin = xotira_holati()
    natija["keyin"] = keyin
    if oldin and keyin:
        natija["bushadi"] = max(0, keyin["bosh"] - oldin["bosh"])
    return natija
