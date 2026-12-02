# -*- coding: utf-8 -*-
"""
monitor.py — kompyuter holatini kuzatish.

Jonli monitor (CPU, RAM, disk, tarmoq), jarayonlar ro'yxati, tizim haqida
to'liq ma'lumot va salomatlik tahlili. Buning uchun `psutil` kutubxonasi kerak
(dastur uni o'zi o'rnatishni taklif qiladi).
"""
import getpass
import importlib
import os
import platform
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from . import ui

try:
    import psutil
except ImportError:
    psutil = None


def psutil_tayyor():
    """psutil bormi tekshiradi; yo'q bo'lsa o'rnatishni taklif qiladi."""
    global psutil
    if psutil is not None:
        return True
    ui.ogoh("Monitoring uchun 'psutil' kutubxonasi kerak, lekin u hali o'rnatilmagan.")
    if not ui.ha_yoq("Hozir avtomatik o'rnatamizmi? (internet kerak)", True):
        print("  Qo'lda o'rnatish uchun buyruq:  pip install psutil")
        return False
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "psutil"])
        importlib.invalidate_caches()
        psutil = importlib.import_module("psutil")
        ui.muvaffaqiyat("psutil o'rnatildi!")
        return True
    except Exception as e:
        ui.xato(f"O'rnatib bo'lmadi: {e}")
        print("  Qo'lda urinib ko'ring:  pip install psutil")
        print("  Linuxda:  sudo apt install python3-psutil")
        return False


# ------------------------------------------------------------ Yordamchilar
def _foydalanuvchi():
    try:
        return getpass.getuser()
    except Exception:
        return os.environ.get("USERNAME") or os.environ.get("USER") or "noma'lum"


def _os_nomi():
    tizim = platform.system()
    try:
        if tizim == "Windows":
            build = sys.getwindowsversion().build
            nom = "Windows 11" if build >= 22000 else "Windows " + platform.release()
            return f"{nom} (build {build})"
        if tizim == "Darwin":
            return f"macOS {platform.mac_ver()[0]}"
        if tizim == "Linux" and hasattr(platform, "freedesktop_os_release"):
            return platform.freedesktop_os_release().get("PRETTY_NAME", "Linux")
    except Exception:
        pass
    return f"{tizim} {platform.release()}"


def _cpu_nomi():
    try:
        if os.name == "nt":
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                return winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
        if sys.platform == "darwin":
            return subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"],
                                           text=True, timeout=3).strip()
        with open("/proc/cpuinfo", encoding="utf-8", errors="ignore") as f:
            for satr in f:
                if satr.lower().startswith("model name"):
                    return satr.split(":", 1)[1].strip()
    except Exception:
        pass
    return platform.processor() or platform.machine() or "Noma'lum"


def _disklar():
    """[(mount, fayl_tizimi, usage)] — faqat haqiqiy disklar."""
    natija, korilgan = [], set()
    try:
        bolimlar = psutil.disk_partitions(all=False)
    except Exception:
        return natija
    for p in bolimlar:
        if p.fstype == "" or "cdrom" in p.opts.lower() or p.mountpoint in korilgan:
            continue
        if sys.platform.startswith("linux") and (
                p.fstype in ("squashfs", "overlay") or p.device.startswith("/dev/loop")
                or p.mountpoint.startswith(("/snap", "/var/lib/snapd"))):
            continue
        try:
            u = psutil.disk_usage(p.mountpoint)
        except OSError:
            continue
        korilgan.add(p.mountpoint)
        natija.append((p.mountpoint, p.fstype, u))
    return natija


def _haroratlar():
    """[(nom, joriy, yuqori_chegara)] — Windows/macOS da odatda bo'sh bo'ladi."""
    natija = []
    try:
        funk = getattr(psutil, "sensors_temperatures", None)
        if funk:
            for chip, yozuvlar in (funk() or {}).items():
                for y in yozuvlar:
                    natija.append((f"{chip}: {y.label}" if y.label else chip, y.current, y.high))
    except Exception:
        pass
    return natija


def _batareya_matni():
    try:
        b = psutil.sensors_battery()
    except Exception:
        return None
    if b is None:
        return None
    holat = "quvvat olmoqda" if b.power_plugged else "batareyada ishlamoqda"
    matn = f"{b.percent:.0f}% ({holat})"
    if (not b.power_plugged and b.secsleft is not None
            and b.secsleft not in (psutil.POWER_TIME_UNKNOWN, psutil.POWER_TIME_UNLIMITED)):
        matn += f", ~{ui.davomiylik(b.secsleft)} qoldi"
    return matn


def _tarmoq_interfeyslari():
    natija = []
    try:
        manzillar = psutil.net_if_addrs()
        holatlar = psutil.net_if_stats()
    except Exception:
        return natija
    for nom, addrs in manzillar.items():
        ipv4 = [a.address for a in addrs if a.family == socket.AF_INET]
        st = holatlar.get(nom)
        if not ipv4 or ipv4[0].startswith("127.") or not (st and st.isup):
            continue
        natija.append((nom, ipv4[0], st.speed))
    return natija


def _tezlik(bayt_sekundiga):
    return ui.hajm(bayt_sekundiga) + "/s"


def qisqa_holat():
    """Asosiy menyu uchun bir qatorli holat."""
    if psutil is None:
        return ""
    try:
        cpu = psutil.cpu_percent(interval=0.2)
        ram = psutil.virtual_memory().percent
        disk = psutil.disk_usage(Path.home().anchor or "/").percent
    except Exception:
        return ""
    def qism(nom, foiz):
        return f"{nom} " + ui.rang(f"{foiz:.0f}%", ui.foiz_rangi(foiz), ui.QALIN)
    return "  " + "   │   ".join([qism("Protsessor", cpu), qism("Xotira", ram), qism("Disk", disk)])


# -------------------------------------------------------------- Jarayonlar
_HOLATLAR = {"running": "ishlamoqda", "sleeping": "kutmoqda", "idle": "bo'sh",
             "stopped": "to'xtatilgan", "zombie": "zombi", "disk-sleep": "disk kutmoqda"}


def _jarayonlarni_ol():
    nc = psutil.cpu_count() or 1
    royxat = []
    atributlar = ["pid", "name", "cpu_percent", "memory_info", "username", "status"]
    for p in psutil.process_iter(atributlar):
        try:
            i = p.info
            if not i.get("pid"):  # 0 — "System Idle Process"
                continue
            mem = i.get("memory_info")
            royxat.append({"pid": i["pid"], "nom": i.get("name") or "?",
                           "cpu": (i.get("cpu_percent") or 0.0) / nc,
                           "ram": mem.rss if mem else 0,
                           "holat": i.get("status") or "",
                           "user": i.get("username") or ""})
        except psutil.Error:
            continue
    return royxat


def _jarayonlar_olish(kutish=0.8):
    """CPU foizi to'g'ri chiqishi uchun avval o'lchab, biroz kutib, qayta o'lchaydi."""
    for p in psutil.process_iter():
        try:
            p.cpu_percent(None)
        except psutil.Error:
            pass
    time.sleep(kutish)
    return _jarayonlarni_ol()


def _guruhla(royxat):
    g = {}
    for j in royxat:
        e = g.setdefault(j["nom"].lower(), {"nom": j["nom"], "soni": 0, "cpu": 0.0, "ram": 0})
        e["soni"] += 1
        e["cpu"] += j["cpu"]
        e["ram"] += j["ram"]
    return list(g.values())


HIMOYALANGAN_JARAYONLAR = {
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "winlogon.exe",
    "services.exe", "lsass.exe", "lsaiso.exe", "svchost.exe", "dwm.exe", "fontdrvhost.exe",
    "memory compression", "secure system", "spoolsv.exe", "audiodg.exe", "sihost.exe",
    "msmpeng.exe", "init", "systemd", "kthreadd", "launchd", "kernel_task", "loginwindow",
    "windowserver", "xorg", "gnome-shell", "sshd",
}


def jarayonni_toxtat(pid):
    """Jarayonni yopadi (avval muloyim, 3 soniyadan keyin majburan). Qaytaradi: (muvaffaqiyat, xabar)."""
    if psutil is None:
        return False, "psutil o'rnatilmagan."
    if pid <= 4 or pid == os.getpid():
        return False, "Bu jarayonni to'xtatib bo'lmaydi."
    try:
        p = psutil.Process(pid)
        nom = p.name()
        if nom.lower() in HIMOYALANGAN_JARAYONLAR:
            return False, f"«{nom}» — tizim uchun muhim jarayon, uni to'xtatish xavfli."
        p.terminate()
        try:
            p.wait(timeout=3)
        except psutil.TimeoutExpired:
            p.kill()
            p.wait(timeout=3)
        return True, f"«{nom}» (PID {pid}) to'xtatildi."
    except psutil.NoSuchProcess:
        return True, "Jarayon allaqachon yopilgan."
    except psutil.AccessDenied:
        return False, "Ruxsat yo'q — Administrator sifatida urinib ko'ring."
    except psutil.Error as e:
        return False, f"To'xtatib bo'lmadi: {e}"


def _jarayon_toxtatish_dialogi():
    pid = ui.butun_son_kirit("To'xtatiladigan jarayon PID raqami (bekor qilish: 0)", 0, 0)
    if not pid:
        return
    try:
        nom = psutil.Process(pid).name()
    except psutil.Error:
        ui.xato("Bunday jarayon topilmadi.")
        return
    ui.ogoh("Saqlanmagan ma'lumotlar yo'qolishi mumkin!")
    if ui.ha_yoq(f"«{nom}» (PID {pid}) to'xtatilsinmi?"):
        ok, xabar = jarayonni_toxtat(pid)
        (ui.muvaffaqiyat if ok else ui.xato)(xabar)
        ui.enter_kuting()


def jarayonlar_menyusi():
    if not psutil_tayyor():
        return
    saralash, guruhlash = "cpu", False
    while True:
        ui.sarlavha("JARAYONLAR (ISHLAYOTGAN DASTURLAR)")
        print("  O'lchanmoqda...")
        royxat = _jarayonlar_olish()
        kalit = "cpu" if saralash == "cpu" else "ram"
        ui.bolim(f"Jami {ui.son(len(royxat))} ta jarayon. Eng ko'p "
                 f"{'protsessor' if saralash == 'cpu' else 'xotira'} ishlatayotganlar:")
        if guruhlash:
            qatorlar = [[e["nom"], e["soni"], f"{e['cpu']:.1f}%", ui.hajm(e["ram"])]
                        for e in sorted(_guruhla(royxat), key=lambda x: x[kalit], reverse=True)[:20]]
            ui.jadval(["Dastur", "Jarayonlar", "CPU", "RAM (taxminiy)"], qatorlar,
                      ["c", "o", "o", "o"], moslash=0)
        else:
            qatorlar = [[j["pid"], j["nom"], f"{j['cpu']:.1f}%", ui.hajm(j["ram"]),
                         _HOLATLAR.get(j["holat"], j["holat"]), ui.qisqartir(j["user"], 18)]
                        for j in sorted(royxat, key=lambda x: x[kalit], reverse=True)[:20]]
            ui.jadval(["PID", "Nomi", "CPU", "RAM", "Holati", "Foydalanuvchi"], qatorlar,
                      ["o", "c", "o", "o", "c", "c"], moslash=1)
        tanlov = ui.menyu([
            ("1", "CPU bo'yicha saralash"),
            ("2", "RAM bo'yicha saralash"),
            ("3", "Dastur nomi bo'yicha guruhlashni almashtirish (Chrome kabilar uchun qulay)"),
            ("4", "Yangilash"),
            ("5", "Jarayonni to'xtatish (dasturni yopish)"),
            ("0", "Orqaga"),
        ])
        if tanlov == "0":
            return
        if tanlov == "5":
            _jarayon_toxtatish_dialogi()
        elif tanlov == "1":
            saralash = "cpu"
        elif tanlov == "2":
            saralash = "ram"
        elif tanlov == "3":
            guruhlash = not guruhlash


# ------------------------------------------------------------ Jonli monitor
def _kichik_bar(foiz, uzunlik=8):
    return ui.bar(foiz, uzunlik)


def _jarayon_blok(nom, royxat, kalit, soni=5):
    satrlar = [ui.rang(f" {nom}", ui.QALIN, ui.HAVO)]
    for j in sorted(royxat, key=lambda x: x[kalit], reverse=True)[:soni]:
        satrlar.append(f"   {j['pid']:>7}  {ui.tekisla(ui.qisqartir(j['nom'], 26), 26)} "
                       f"{j['cpu']:5.1f}%   {ui.tekisla(ui.hajm(j['ram']), 10, 'o')}")
    return satrlar


def _boshlangich_holat():
    psutil.cpu_percent(interval=None)
    psutil.cpu_percent(interval=None, percpu=True)
    try:
        net = psutil.net_io_counters()
    except Exception:
        net = None
    try:
        dio = psutil.disk_io_counters()
    except Exception:
        dio = None
    return {"vaqt": time.time(), "net": net, "dio": dio, "n": 0, "jarayonlar": []}


def _kadr(h):
    """Jonli monitorning bitta kadri uchun satrlar ro'yxatini tayyorlaydi."""
    hozir = time.time()
    dt = max(hozir - h["vaqt"], 0.001)
    h["vaqt"] = hozir
    h["n"] += 1
    olcham = shutil.get_terminal_size((100, 30))
    kenglik, balandlik = olcham.columns - 1, olcham.lines - 1
    uzun = max(10, min(36, kenglik - 50))

    cpu = psutil.cpu_percent(interval=None)
    yadrolar = psutil.cpu_percent(interval=None, percpu=True)
    vm = psutil.virtual_memory()
    try:
        sw = psutil.swap_memory()
    except Exception:
        sw = None
    try:
        chastota = psutil.cpu_freq()
        chastota = f"{chastota.current / 1000:.2f} GHz" if chastota else ""
    except Exception:
        chastota = ""

    asosiy = [
        ui.rang(" JONLI MONITOR", ui.QALIN, ui.HAVO)
        + ui.rang("   (to'xtatish: Ctrl+C)   ", ui.KULRANG) + datetime.now().strftime("%H:%M:%S"),
        ui.rang(" " + "─" * max(10, kenglik - 2), ui.KULRANG),
        f" CPU   {ui.bar(cpu, uzun)} {cpu:5.1f}%   {len(yadrolar)} yadro  {chastota}",
        f" RAM   {ui.bar(vm.percent, uzun)} {vm.percent:5.1f}%   "
        f"{ui.hajm(vm.total - vm.available)} / {ui.hajm(vm.total)}",
    ]
    if sw is not None and sw.total:
        asosiy.append(f" Swap  {ui.bar(sw.percent, uzun)} {sw.percent:5.1f}%   "
                      f"{ui.hajm(sw.used)} / {ui.hajm(sw.total)}")
    disklar = _disklar()[:4]
    for mount, _, u in disklar:
        asosiy.append(f" Disk  {ui.bar(u.percent, uzun)} {u.percent:5.1f}%   "
                      f"{ui.qisqartir(mount, 12)}  {ui.hajm(u.free)} bo'sh")

    # Disk va tarmoq tezligi
    qismlar = []
    try:
        dio = psutil.disk_io_counters()
        if dio and h["dio"]:
            o = (dio.read_bytes - h["dio"].read_bytes) / dt
            y = (dio.write_bytes - h["dio"].write_bytes) / dt
            qismlar.append(f"Disk: o'qish {_tezlik(o)}, yozish {_tezlik(y)}")
        h["dio"] = dio
    except Exception:
        pass
    try:
        net = psutil.net_io_counters()
        if net and h["net"]:
            yuk = (net.bytes_recv - h["net"].bytes_recv) / dt
            yub = (net.bytes_sent - h["net"].bytes_sent) / dt
            qismlar.append(f"Tarmoq: ↓ {_tezlik(yuk)}  ↑ {_tezlik(yub)}")
        h["net"] = net
    except Exception:
        pass
    if qismlar:
        asosiy.append(" " + "   │   ".join(qismlar))

    qator = []
    batareya = _batareya_matni()
    if batareya:
        qator.append("Batareya: " + batareya)
    harorat = _haroratlar()
    if harorat:
        qator.append(f"Harorat: {max(x[1] for x in harorat):.0f}°C")
    qator.append(f"Jarayonlar: {len(psutil.pids())}")
    asosiy.append(" " + "   │   ".join(qator))

    # Qo'shimcha bloklar — ekranga sig'sa qo'shiladi
    bloklar = []
    ustun = max(1, min(5, (kenglik - 2) // 18))
    yadro_satrlari = [ui.rang(" Protsessor yadrolari", ui.QALIN, ui.HAVO)]
    for bosh in range(0, len(yadrolar), ustun):
        yadro_satrlari.append(" " + "  ".join(
            f"{i:>2} {_kichik_bar(f)} {f:3.0f}%" for i, f in enumerate(yadrolar[bosh:bosh + ustun], bosh)))
    bloklar.append(yadro_satrlari)

    if h["n"] % 2 == 1 or not h["jarayonlar"]:
        try:
            h["jarayonlar"] = _jarayonlarni_ol()
        except Exception:
            pass
    if h["jarayonlar"]:
        bloklar.append(_jarayon_blok("Eng ko'p CPU ishlatayotganlar", h["jarayonlar"], "cpu"))
        bloklar.append(_jarayon_blok("Eng ko'p RAM ishlatayotganlar", h["jarayonlar"], "ram"))

    satrlar = list(asosiy)
    for blok in bloklar:
        if len(satrlar) + len(blok) + 1 <= balandlik:
            satrlar.append("")
            satrlar += blok
    return [s if ui.korinadigan_kenglik(s) <= kenglik else ui._ANSI.sub("", s)[:kenglik] for s in satrlar]


def jonli_monitor(oraliq=1.0):
    if not psutil_tayyor():
        return
    h = _boshlangich_holat()
    if not ui.konsol_mi():  # fayl/quvur — bitta kadr yetarli
        time.sleep(0.5)
        print("\n".join(_kadr(h)))
        return
    ui.ekranni_tozala()
    sys.stdout.write("\033[?25l")  # kursorni yashirish
    try:
        time.sleep(oraliq)
        while True:
            satrlar = _kadr(h)
            sys.stdout.write("\033[H" + "".join(s + "\033[K\n" for s in satrlar) + "\033[J")
            sys.stdout.flush()
            time.sleep(oraliq)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout.write("\033[?25h\n")
        sys.stdout.flush()
    ui.info("Monitor to'xtatildi.")


# ------------------------------------------------- Tizim ma'lumoti va tahlil
def _q(nom, qiymat):
    print("  " + ui.rang(ui.tekisla(nom, 24), ui.KULRANG) + str(qiymat))


def salomatlik_tahlili():
    """[(daraja, matn)] — daraja: 'ok' | 'ogoh' | 'xavf'."""
    xabarlar = []
    cpu = psutil.cpu_percent(interval=1.0)
    vm = psutil.virtual_memory()
    royxat = []
    try:
        royxat = _jarayonlarni_ol()
    except Exception:
        pass
    def eng_kop(kalit):  # bir xil nomli jarayonlar (masalan, 10 ta chrome.exe) bir marta yoziladi
        nomlar = dict.fromkeys(j["nom"] for j in sorted(royxat, key=lambda x: x[kalit], reverse=True))
        return ", ".join(list(nomlar)[:3])

    eng_cpu, eng_ram = eng_kop("cpu"), eng_kop("ram")

    if cpu >= 90:
        xabarlar.append(("xavf", f"Protsessor juda band ({cpu:.0f}%). Eng og'ir dasturlar: {eng_cpu}"))
    elif cpu >= 70:
        xabarlar.append(("ogoh", f"Protsessor ancha band ({cpu:.0f}%)."))
    if vm.percent >= 90:
        xabarlar.append(("xavf", f"Operativ xotira deyarli to'lgan ({vm.percent:.0f}%). "
                                 f"Ko'p yeyotganlar: {eng_ram}. Keraksiz dasturlarni yoping."))
    elif vm.percent >= 80:
        xabarlar.append(("ogoh", f"Operativ xotira {vm.percent:.0f}% band. Ko'p yeyotganlar: {eng_ram}"))
    try:
        sw = psutil.swap_memory()
        if sw.total and sw.percent >= 50:
            xabarlar.append(("ogoh", f"Swap (almashtirish fayli) {sw.percent:.0f}% ishlatilmoqda — "
                                     f"RAM yetishmayotgan bo'lishi mumkin."))
    except Exception:
        pass
    for mount, _, u in _disklar():
        if u.percent >= 95:
            xabarlar.append(("xavf", f"{mount} diski {u.percent:.0f}% to'lgan (bo'sh: {ui.hajm(u.free)}). "
                                     f"Zudlik bilan tozalash tavsiya etiladi."))
        elif u.percent >= 85:
            xabarlar.append(("ogoh", f"{mount} diski {u.percent:.0f}% to'lgan (bo'sh: {ui.hajm(u.free)}). "
                                     f"Tozalash tavsiya etiladi."))
    ishlash = time.time() - psutil.boot_time()
    if ishlash > 7 * 86400:
        xabarlar.append(("ogoh", f"Kompyuter {ui.davomiylik(ishlash)} dan beri o'chirilmagan. "
                                 f"Qayta ishga tushirish tezlikni oshirishi mumkin."))
    try:
        b = psutil.sensors_battery()
        if b and not b.power_plugged and b.percent <= 15:
            xabarlar.append(("xavf", f"Batareya quvvati past ({b.percent:.0f}%). Zaryadlang."))
    except Exception:
        pass
    for nom, joriy, yuqori in _haroratlar():
        if joriy >= 90:
            xabarlar.append(("xavf", f"{nom} harorati juda yuqori: {joriy:.0f}°C."))
        elif joriy >= 80:
            xabarlar.append(("ogoh", f"{nom} harorati yuqori: {joriy:.0f}°C."))
    if not xabarlar:
        xabarlar.append(("ok", "Hammasi yaxshi — kompyuter normal holatda ishlayapti."))
    return xabarlar


def tizim_malumoti():
    if not psutil_tayyor():
        return
    ui.sarlavha("KOMPYUTER HAQIDA TO'LIQ MA'LUMOT")

    ui.bolim("Umumiy")
    _q("Kompyuter nomi:", socket.gethostname())
    _q("Foydalanuvchi:", _foydalanuvchi())
    _q("Operatsion tizim:", _os_nomi())
    _q("Arxitektura:", platform.machine())
    boot = psutil.boot_time()
    _q("Yoqilgan vaqt:", ui.sana(boot))
    _q("Ishlash davomiyligi:", ui.davomiylik(time.time() - boot))
    _q("Python versiyasi:", platform.python_version())

    ui.bolim("Protsessor (CPU)")
    _q("Model:", _cpu_nomi())
    _q("Yadrolar:", f"{psutil.cpu_count(logical=False) or '?'} jismoniy, "
                    f"{psutil.cpu_count(logical=True) or '?'} mantiqiy")
    try:
        f = psutil.cpu_freq()
        if f:
            matn = f"{f.current / 1000:.2f} GHz"
            if f.max:
                matn += f" (maksimal {f.max / 1000:.2f} GHz)"
            _q("Chastota:", matn)
    except Exception:
        pass
    cpu = psutil.cpu_percent(interval=0.7)
    _q("Hozirgi yuklama:", f"{ui.bar(cpu, 20)} {cpu:.1f}%")

    ui.bolim("Operativ xotira (RAM)")
    vm = psutil.virtual_memory()
    _q("Jami:", ui.hajm(vm.total))
    _q("Ishlatilgan:", f"{ui.bar(vm.percent, 20)} {vm.percent:.1f}%  ({ui.hajm(vm.total - vm.available)})")
    _q("Bo'sh (mavjud):", ui.hajm(vm.available))
    try:
        sw = psutil.swap_memory()
        if sw.total:
            _q("Swap (almashtirish):", f"{ui.hajm(sw.used)} / {ui.hajm(sw.total)} ({sw.percent:.0f}%)")
    except Exception:
        pass

    ui.bolim("Disklar")
    qatorlar = []
    for mount, fs, u in _disklar():
        qatorlar.append([mount, fs, ui.hajm(u.total), ui.hajm(u.used), ui.hajm(u.free),
                         f"{ui.bar(u.percent, 12)} {u.percent:.0f}%"])
    if qatorlar:
        ui.jadval(["Disk", "Turi", "Jami", "Band", "Bo'sh", "To'lganlik"], qatorlar,
                  ["c", "c", "o", "o", "o", "c"], moslash=0)
    else:
        ui.info("Disk ma'lumotlarini olib bo'lmadi.")

    ui.bolim("Tarmoq")
    interfeyslar = _tarmoq_interfeyslari()
    for nom, ip, tezlik in interfeyslar:
        _q(f"{ui.qisqartir(nom, 20)}:", f"{ip}" + (f"  ({tezlik} Mbit/s)" if tezlik else ""))
    if not interfeyslar:
        ui.info("Faol tarmoq ulanishi topilmadi.")
    try:
        net = psutil.net_io_counters()
        _q("Yuklab olingan (jami):", ui.hajm(net.bytes_recv))
        _q("Yuborilgan (jami):", ui.hajm(net.bytes_sent))
    except Exception:
        pass

    batareya = _batareya_matni()
    harorat = _haroratlar()
    if batareya or harorat:
        ui.bolim("Batareya va harorat")
        if batareya:
            _q("Batareya:", batareya)
        for nom, joriy, yuqori in harorat[:6]:
            _q(ui.qisqartir(nom, 22) + ":", f"{joriy:.0f}°C")

    ui.bolim("Salomatlik tahlili")
    for daraja, matn in salomatlik_tahlili():
        {"ok": ui.muvaffaqiyat, "ogoh": ui.ogoh, "xavf": ui.diqqat}[daraja](matn)
