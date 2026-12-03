#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
windows_ilova.py — Kompyuter Tozalagichning grafik (oynali) Windows ilovasi.

Ishga tushirish:
    pythonw windows_ilova.py     — konsol oynasisiz
    python  windows_ilova.py
    windows_ilova.bat            — ikki marta bosish

Konsol versiyasi alohida va o'zgarmagan holda qoladi:  python main.py
Ikkala versiya ham bitta `tozalagich` paketidan foydalanadi, shuning uchun
xavfsizlik qoidalari (himoyalangan papkalar, karantin, tarix) bir xil.
"""
import contextlib
import importlib
import io
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

if sys.version_info < (3, 8):
    raise SystemExit("Bu dastur uchun Python 3.8 yoki undan yangi versiya kerak.")

# pythonw bilan ishga tushganda stdout/stderr bo'lmaydi; konsoldan ishga tushganda esa
# skanerlarning matnli xabarlari kerak emas — hammasini jimgina tashlab yuboramiz.
_JIM = open(os.devnull, "w", encoding="utf-8")
sys.stdout = _JIM
if sys.stderr is None:
    sys.stderr = _JIM

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from tozalagich import VERSIYA, avtozagruzka, dublikat, monitor, skaner, tez, tozalash, ui, xotira
from tozalagich.tozalash import SOZLAMA

ui.rangsiz_qil()
WINDOWS = os.name == "nt"
LOYIHA_PAPKA = Path(__file__).resolve().parent

RANG = {
    "fon": "#f3f4f6", "karta": "#ffffff", "chegara": "#e5e7eb",
    "yon": "#111827", "yon_hover": "#1f2937", "yon_tanlangan": "#2563eb", "yon_matn": "#d1d5db",
    "matn": "#111827", "kul": "#6b7280", "asosiy": "#2563eb", "asosiy_hover": "#1d4ed8",
    "yashil": "#16a34a", "sariq": "#d97706", "qizil": "#dc2626",
}
SHRIFT = "Segoe UI" if WINDOWS else "TkDefaultFont"
MONO = "Consolas" if WINDOWS else "TkFixedFont"


# =============================================================== Yordamchilar
def foiz_rangi(foiz):
    return RANG["yashil"] if foiz < 60 else RANG["sariq"] if foiz < 85 else RANG["qizil"]


def foiz_uslubi(foiz):
    return ("Yashil" if foiz < 60 else "Sariq" if foiz < 85 else "Qizil") + ".Horizontal.TProgressbar"


def admin_mi():
    return tozalash.admin_mi()


def python_konsol():
    """pythonw.exe o'rniga python.exe (konsol oynasi kerak bo'lganda)."""
    exe = sys.executable
    if exe.lower().endswith("pythonw.exe"):
        nomzod = exe[:-len("pythonw.exe")] + "python.exe"
        if os.path.exists(nomzod):
            return nomzod
    return exe


def papkani_ochish(yol, tanlash=False):
    try:
        if WINDOWS:
            if tanlash:
                subprocess.Popen(f'explorer /select,"{os.path.normpath(yol)}"')
            else:
                os.startfile(yol)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", yol] if tanlash else ["open", yol])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(yol) if tanlash else yol])
    except OSError as e:
        messagebox.showerror("Xato", f"Ochib bo'lmadi:\n{e}")


def ram_natija_matni(n):
    qatorlar = []
    if n["bushadi"] > 0:
        qatorlar.append(f"✔ {ui.hajm(n['bushadi'])} operativ xotira bo'shatildi.")
    else:
        qatorlar.append("Xotira allaqachon yaxshi holatda — sezilarli bo'shatiladigan joy topilmadi.")
    if n["oldin"] and n["keyin"]:
        qatorlar.append(f"Band edi: {n['oldin']['foiz']:.0f}%  →  hozir: {n['keyin']['foiz']:.0f}%")
    if n["jarayonlar"]:
        qatorlar.append(f"{ui.son(n['jarayonlar'])} ta dasturning ishchi xotirasi qisqartirildi.")
    if n["tizim"]:
        qatorlar.append("Tizim darajasida: " + ", ".join(n["tizim"]) + ".")
    return "\n".join(qatorlar)


def ram_ogohlar_matni(n):
    return "\n".join("⚠ " + x for x in n["xabarlar"])


def tozalash_natija_matni(n, usul):
    qatorlar = []
    if n["ok"]:
        if usul == "karantin":
            qatorlar.append(f"{ui.son(n['ok'])} ta fayl ({ui.hajm(n['hajm'])}) karantinga ko'chirildi.\n"
                            f"Kerak bo'lsa «Karantin» bo'limidan qayta tiklashingiz mumkin.")
        else:
            qatorlar.append(f"{ui.son(n['ok'])} ta fayl o'chirildi — {ui.hajm(n['hajm'])} joy bo'shatildi.")
    else:
        qatorlar.append("Hech qanday fayl o'zgartirilmadi.")
    if n.get("rad"):
        qatorlar.append(f"{ui.son(n['rad'])} ta tizim fayli himoya sababli o'tkazib yuborildi.")
    if n["yoq"]:
        qatorlar.append(f"{ui.son(n['yoq'])} ta fayl allaqachon yo'q edi.")
    if n["xatolar"]:
        qatorlar.append(f"{ui.son(sum(n['xatolar'].values()))} ta faylni tozalab bo'lmadi:")
        for sabab, soni in n["xatolar"].most_common(4):
            qatorlar.append(f"   • {ui.son(soni)} ta — {sabab}")
    return "\n".join(qatorlar)


def papkalar_matni(ildizlar):
    nomlar = [os.path.basename(p.rstrip("\\/")) or p for p in ildizlar]
    return ", ".join(nomlar) if len(nomlar) <= 6 else ", ".join(nomlar[:6]) + f" va yana {len(nomlar) - 6} ta"


# ================================================================ Vidjetlar
class Jadval(ttk.Frame):
    """Aylantirish chizig'i va ustun bo'yicha saralash bor Treeview."""

    def __init__(self, ota, ustunlar, balandlik=12, tanlash="extended", daraxt=False, daraxt_nomi=""):
        super().__init__(ota, style="Sahifa.TFrame")
        self.xom = {}
        self._teskari = {}
        self.tv = ttk.Treeview(self, columns=[u[0] for u in ustunlar], height=balandlik,
                               show="tree headings" if daraxt else "headings", selectmode=tanlash)
        if daraxt:
            self.tv.heading("#0", text=daraxt_nomi, anchor="w")
            self.tv.column("#0", width=420, stretch=True)
        for kalit, nom, kenglik, joy in ustunlar:
            self.tv.heading(kalit, text=nom, anchor=joy, command=lambda k=kalit: self.sarala(k))
            self.tv.column(kalit, width=kenglik, minwidth=40, anchor=joy, stretch=(joy == "w"))
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.tv.tag_configure("qizil", foreground=RANG["qizil"])
        self.tv.tag_configure("yashil", foreground=RANG["yashil"])
        self.tv.tag_configure("kul", foreground=RANG["kul"])
        self.tv.tag_configure("qalin", font=(SHRIFT, 10, "bold"))

    def tozala(self):
        self.tv.delete(*self.tv.get_children())
        self.xom.clear()

    def qosh(self, qiymatlar, xom=None, ota="", **kw):
        iid = self.tv.insert(ota, "end", values=qiymatlar, **kw)
        if xom is not None:
            self.xom[iid] = xom
        return iid

    def sarala(self, kalit):
        elementlar = list(self.tv.get_children(""))
        raqamli = any(kalit in self.xom.get(i, {}) for i in elementlar)
        teskari = self._teskari.get(kalit, raqamli)  # raqamlar — avval kattasi, matn — A→Z
        self._teskari[kalit] = not teskari

        def qiymat(iid):
            x = self.xom.get(iid, {})
            if kalit in x:
                return (0, x[kalit], "")
            return (1, 0, str(self.tv.set(iid, kalit)).lower())

        for i, iid in enumerate(sorted(elementlar, key=qiymat, reverse=teskari)):
            self.tv.move(iid, "", i)

    def tanlangan(self):
        return list(self.tv.selection())


class Karta(ttk.Frame):
    def __init__(self, ota, nom):
        super().__init__(ota, style="Karta.TFrame", padding=16)
        ttk.Label(self, text=nom, style="KartaNom.TLabel").pack(anchor="w")
        self.qiymat = ttk.Label(self, text="—", style="KartaQiymat.TLabel")
        self.qiymat.pack(anchor="w", pady=(2, 0))
        self.bar = ttk.Progressbar(self, maximum=100, style="Yashil.Horizontal.TProgressbar")
        self.bar.pack(fill="x", pady=(6, 6))
        self.tafsil = ttk.Label(self, text="", style="KartaTafsil.TLabel")
        self.tafsil.pack(anchor="w")

    def yangila(self, foiz, tafsil=""):
        if foiz is None:
            self.qiymat.configure(text="—")
            self.bar.configure(value=0)
        else:
            self.qiymat.configure(text=f"{foiz:.0f}%")
            self.bar.configure(value=foiz, style=foiz_uslubi(foiz))
        self.tafsil.configure(text=tafsil)


def tugmalar_qatori(ota, **kw):
    f = ttk.Frame(ota, style=kw.pop("style", "Sahifa.TFrame"))
    f.pack(fill="x", **kw)
    return f


# ================================================================== Sahifalar
class Sahifa(ttk.Frame):
    sarlavha = ""
    izoh = ""

    def __init__(self, ota, ilova):
        super().__init__(ota, style="Sahifa.TFrame", padding=(26, 20, 26, 14))
        self.ilova = ilova
        self._birinchi = True
        ttk.Label(self, text=self.sarlavha, style="Sarlavha.TLabel").pack(anchor="w")
        if self.izoh:
            ttk.Label(self, text=self.izoh, style="Izoh.TLabel", wraplength=860,
                      justify="left").pack(anchor="w", pady=(2, 14))
        self.qur()

    def qur(self):
        pass

    def korsatildi(self):
        if self._birinchi:
            self._birinchi = False
            self.birinchi_marta()

    def birinchi_marta(self):
        pass

    def tik(self):
        """Sahifa ko'rinib turganda har 1.5 soniyada chaqiriladi."""


# ----------------------------------------------------------------- Bosh sahifa
class BoshSahifa(Sahifa):
    sarlavha = "Bosh sahifa"
    izoh = "Kompyuteringiz holati bir qarashda. Ko'rsatkichlar har 1.5 soniyada yangilanadi."

    def qur(self):
        kartalar = ttk.Frame(self, style="Sahifa.TFrame")
        kartalar.pack(fill="x")
        self.kartalar = {}
        for i, (kalit, nom) in enumerate([("cpu", "Protsessor (CPU)"), ("ram", "Operativ xotira (RAM)"),
                                          ("disk", "Tizim diski")]):
            k = Karta(kartalar, nom)
            k.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 12, 0))
            kartalar.columnconfigure(i, weight=1, uniform="karta")
            self.kartalar[kalit] = k

        amallar = tugmalar_qatori(self, pady=(18, 6))
        ttk.Button(amallar, text="⚡  RAMni tozalash", style="Asosiy.TButton",
                   command=self.ram).pack(side="left")
        ttk.Button(amallar, text="🧹  Keraksiz fayllarni topish",
                   command=lambda: self.ilova.korsat("keraksiz", "tizim")).pack(side="left", padx=8)
        ttk.Button(amallar, text="🩺  Salomatlik tahlili", command=self.tahlil).pack(side="left")
        ttk.Button(amallar, text="🚀  Avtozagruzka",
                   command=lambda: self.ilova.korsat("avto")).pack(side="left", padx=8)
        self.natija = ttk.Label(self, text="", style="Natija.TLabel", justify="left")
        self.natija.pack(anchor="w", pady=(4, 0))

        ttk.Label(self, text="Salomatlik tahlili", style="Bolim.TLabel").pack(anchor="w", pady=(14, 6))
        self.matn = tk.Text(self, height=8, wrap="word", relief="flat", font=(SHRIFT, 10),
                            bg=RANG["karta"], fg=RANG["matn"], padx=14, pady=12,
                            highlightthickness=1, highlightbackground=RANG["chegara"])
        self.matn.pack(fill="both", expand=True)
        for teg, rang in (("ok", RANG["yashil"]), ("ogoh", RANG["sariq"]), ("xavf", RANG["qizil"])):
            self.matn.tag_configure(teg, foreground=rang)
        self._matn_yoz([("", "Tahlil qilinmoqda...")])

    def _matn_yoz(self, qatorlar):
        self.matn.configure(state="normal")
        self.matn.delete("1.0", "end")
        belgilar = {"ok": "✔ ", "ogoh": "⚠ ", "xavf": "✖ ", "": ""}
        for daraja, matn in qatorlar:
            self.matn.insert("end", belgilar.get(daraja, "") + matn + "\n\n", daraja)
        self.matn.configure(state="disabled")

    def birinchi_marta(self):
        self.tik()
        self.ilova.after(400, lambda: self.tahlil(navbatga=True))

    def tik(self):
        p = monitor.psutil
        if p is not None:
            cpu = p.cpu_percent(None)
            self.kartalar["cpu"].yangila(cpu, f"{p.cpu_count() or '?'} ta mantiqiy yadro\n"
                                              f"{len(p.pids())} ta jarayon")
        else:
            self.kartalar["cpu"].yangila(None, "psutil o'rnatilmagan")
        h = xotira.xotira_holati()
        if h:
            self.kartalar["ram"].yangila(h["foiz"], f"{ui.hajm(h['band'])} / {ui.hajm(h['jami'])}\n"
                                                    f"bo'sh: {ui.hajm(h['bosh'])}")
        try:
            anchor = Path.home().anchor or "/"
            d = shutil.disk_usage(anchor)
            self.kartalar["disk"].yangila(d.used * 100.0 / d.total,
                                          f"{anchor}  {ui.hajm(d.total)}\nbo'sh: {ui.hajm(d.free)}")
        except OSError:
            self.kartalar["disk"].yangila(None, "")

    def tahlil(self, navbatga=False):
        if monitor.psutil is None:
            self._matn_yoz([("ogoh", "Salomatlik tahlili uchun psutil kutubxonasi kerak.")])
            return
        self.ilova.fonda(monitor.salomatlik_tahlili, self._matn_yoz, "Kompyuter tahlil qilinmoqda...",
                         navbatga=navbatga)

    def ram(self):
        self.ilova.ram_tozala(lambda n: self.natija.configure(
            text=ram_natija_matni(n).split("\n")[0] + ("   " + ram_ogohlar_matni(n) if n["xabarlar"] else "")))


# ---------------------------------------------------------------- RAM sahifasi
class RamSahifa(Sahifa):
    sarlavha = "Operativ xotirani (RAM) tozalash"
    izoh = ("Dasturlar ishlatmay turgan xotira sahifalari RAMdan bo'shatiladi. Hech bir dastur yopilmaydi "
            "va ma'lumot yo'qolmaydi. Administrator rejimida tizim keshi (standby ro'yxati) ham tozalanadi.")

    def qur(self):
        yuqori = ttk.Frame(self, style="Sahifa.TFrame")
        yuqori.pack(fill="x")

        karta = ttk.Frame(yuqori, style="Karta.TFrame", padding=16)
        karta.pack(side="left", fill="y")
        self.kanvas = tk.Canvas(karta, width=200, height=200, bg=RANG["karta"], highlightthickness=0)
        self.kanvas.pack()
        self.malumot = ttk.Label(karta, text="", style="KartaTafsil.TLabel", justify="center")
        self.malumot.pack(pady=(6, 0))

        b = ttk.Frame(yuqori, style="Karta.TFrame", padding=18)
        b.pack(side="left", fill="both", expand=True, padx=(12, 0))
        ttk.Button(b, text="⚡  RAMni hozir tozalash", style="Katta.TButton",
                   command=self.tozala).pack(anchor="w")
        self.chuqur = tk.BooleanVar(value=True)
        ttk.Checkbutton(b, text="Chuqur tozalash — tizim keshi ham (Administrator kerak)",
                        variable=self.chuqur, style="Karta.TCheckbutton").pack(anchor="w", pady=(10, 0))
        if WINDOWS and not admin_mi():
            q = ttk.Frame(b, style="Karta.TFrame")
            q.pack(anchor="w", pady=(4, 0))
            ttk.Label(q, text="Hozir oddiy rejimdasiz.", style="KartaTafsil.TLabel").pack(side="left")
            ttk.Button(q, text="🛡  Administrator sifatida qayta ochish", style="Kichik.TButton",
                       command=self.ilova.admin_qilib_och).pack(side="left", padx=8)
        self.natija = ttk.Label(b, text="", style="KartaNatija.TLabel", wraplength=640, justify="left")
        self.natija.pack(anchor="w", pady=(12, 0))
        self.ogohlar = ttk.Label(b, text="", style="KartaOgoh.TLabel", wraplength=640, justify="left")
        self.ogohlar.pack(anchor="w", pady=(2, 8))

        ttk.Separator(b).pack(fill="x", pady=6)
        ttk.Label(b, text="Avtomatik tozalash", style="KartaNom.TLabel").pack(anchor="w")
        q = ttk.Frame(b, style="Karta.TFrame")
        q.pack(anchor="w", pady=(6, 2))
        il = self.ilova
        ttk.Checkbutton(q, text="Yoqish:  RAM band bo'lishi", variable=il.avto_ram,
                        command=il.avto_saqla, style="Karta.TCheckbutton").pack(side="left")
        for var, dan, gacha, qadam, keyin in ((il.avto_foiz, 30, 98, 5, "% dan oshsa, har"),
                                              (il.avto_daqiqa, 1, 240, 1, "daqiqada tekshirilsin")):
            s = ttk.Spinbox(q, from_=dan, to=gacha, increment=qadam, width=5, textvariable=var,
                            command=il.avto_saqla)
            s.bind("<FocusOut>", lambda e: il.avto_saqla())
            s.pack(side="left", padx=4)
            ttk.Label(q, text=keyin, style="Karta.TLabel").pack(side="left")
        ttk.Label(b, text="Ilova ochiq turganda ishlaydi (oynani kichraytirib qo'yish mumkin).",
                  style="KartaTafsil.TLabel").pack(anchor="w")
        self.avto_holat = ttk.Label(b, text="", style="KartaTafsil.TLabel")
        self.avto_holat.pack(anchor="w")

        ttk.Label(self, text="Eng ko'p RAM ishlatayotgan dasturlar", style="Bolim.TLabel").pack(
            anchor="w", pady=(16, 6))
        t = tugmalar_qatori(self, side="bottom", pady=(8, 0))
        ttk.Button(t, text="↻  Yangilash", command=self.jadvalni_yangila).pack(side="left")
        ttk.Button(t, text="✖  Tanlangan dasturni yopish", command=self.yop).pack(side="left", padx=8)
        ttk.Label(t, text="Doimiy samara uchun keraksiz og'ir dasturlarni yoping.",
                  style="Izoh.TLabel").pack(side="left", padx=8)
        self.jadval = Jadval(self, [("pid", "PID", 80, "e"), ("nom", "Dastur", 360, "w"),
                                    ("ram", "RAM", 130, "e")], balandlik=7, tanlash="browse")
        self.jadval.pack(fill="both", expand=True)

    def birinchi_marta(self):
        self.tik()
        self.jadvalni_yangila()

    def _chiz(self, h):
        k = self.kanvas
        k.delete("all")
        k.create_oval(18, 18, 182, 182, outline=RANG["chegara"], width=18)
        if not h:
            k.create_text(100, 100, text="—", font=(SHRIFT, 26, "bold"), fill=RANG["kul"])
            return
        foiz = h["foiz"]
        k.create_arc(18, 18, 182, 182, start=90, extent=-min(359.9, 3.6 * foiz), style="arc",
                     outline=foiz_rangi(foiz), width=18)
        k.create_text(100, 88, text=f"{foiz:.0f}%", font=(SHRIFT, 26, "bold"), fill=RANG["matn"])
        k.create_text(100, 130, text="band", font=(SHRIFT, 10), fill=RANG["kul"])

    def tik(self):
        h = xotira.xotira_holati()
        self._chiz(h)
        if h:
            self.malumot.configure(text=f"Jami: {ui.hajm(h['jami'])}\nBand: {ui.hajm(h['band'])}   "
                                        f"Bo'sh: {ui.hajm(h['bosh'])}")
        self.avto_holat.configure(text=self.ilova.avto_oxirgi_matn)

    def tozala(self):
        self.ilova.ram_tozala(self._tugadi, chuqur=self.chuqur.get())

    def _tugadi(self, n):
        self.natija.configure(text=ram_natija_matni(n))
        self.ogohlar.configure(text=ram_ogohlar_matni(n))
        self.tik()
        self.jadvalni_yangila()

    def jadvalni_yangila(self):
        self.jadval.tozala()
        for pid, nom, rss in xotira.eng_kop_ram_yeyotganlar(25):
            self.jadval.qosh([pid, nom, ui.hajm(rss)], {"pid": pid, "ram": rss})

    def yop(self):
        tanlov = self.jadval.tanlangan()
        if not tanlov:
            messagebox.showinfo("Jarayon", "Avval ro'yxatdan dasturni tanlang.")
            return
        pid = self.jadval.xom[tanlov[0]]["pid"]
        nom = self.jadval.tv.set(tanlov[0], "nom")
        self.ilova.jarayonni_yop(pid, nom, self.jadvalni_yangila)


# ----------------------------------------------------------------- Jarayonlar
class JarayonlarSahifa(Sahifa):
    sarlavha = "Jarayonlar"
    izoh = "Qaysi dastur protsessor va xotirani ko'p ishlatayotganini ko'ring. Ustun nomini bosib saralang."

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        ttk.Label(t, text="Qidirish:", style="Sahifa.TLabel").pack(side="left")
        self.qidiruv = tk.StringVar()
        self.qidiruv.trace_add("write", lambda *a: self._toldir())
        ttk.Entry(t, textvariable=self.qidiruv, width=28).pack(side="left", padx=6)
        ttk.Button(t, text="↻  Yangilash", command=self.yangila).pack(side="left", padx=4)
        ttk.Button(t, text="✖  Tanlangan jarayonni to'xtatish", command=self.toxtat).pack(side="left", padx=4)
        self.soni = ttk.Label(t, text="", style="Izoh.TLabel")
        self.soni.pack(side="right")
        self.jadval = Jadval(self, [("pid", "PID", 80, "e"), ("nom", "Nomi", 280, "w"),
                                    ("cpu", "CPU", 80, "e"), ("ram", "RAM", 110, "e"),
                                    ("holat", "Holati", 110, "w"), ("user", "Foydalanuvchi", 200, "w")],
                             balandlik=20, tanlash="browse")
        self.jadval.pack(fill="both", expand=True)
        self.royxat = []

    def birinchi_marta(self):
        self.yangila(navbatga=True)

    def yangila(self, navbatga=False):
        if monitor.psutil is None:
            messagebox.showwarning("psutil", "Bu bo'lim uchun psutil kutubxonasi kerak.")
            return
        self.ilova.fonda(monitor._jarayonlar_olish, self._keldi, "Jarayonlar o'lchanmoqda...", navbatga=navbatga)

    def _keldi(self, royxat):
        self.royxat = sorted(royxat, key=lambda j: j["cpu"], reverse=True)
        self._toldir()

    def _toldir(self):
        matn = self.qidiruv.get().strip().lower()
        self.jadval.tozala()
        korsatildi = 0
        for j in self.royxat:
            if matn and matn not in j["nom"].lower() and matn != str(j["pid"]):
                continue
            korsatildi += 1
            self.jadval.qosh([j["pid"], j["nom"], f"{j['cpu']:.1f}%", ui.hajm(j["ram"]),
                              monitor._HOLATLAR.get(j["holat"], j["holat"]), j["user"]],
                             {"pid": j["pid"], "cpu": j["cpu"], "ram": j["ram"]})
        self.soni.configure(text=f"{korsatildi} / {len(self.royxat)} ta jarayon")

    def toxtat(self):
        tanlov = self.jadval.tanlangan()
        if not tanlov:
            messagebox.showinfo("Jarayon", "Avval ro'yxatdan jarayonni tanlang.")
            return
        self.ilova.jarayonni_yop(self.jadval.xom[tanlov[0]]["pid"], self.jadval.tv.set(tanlov[0], "nom"),
                                 self.yangila)


# ------------------------------------------------------------ Keraksiz fayllar
class KeraksizSahifa(Sahifa):
    sarlavha = "Keraksiz fayllar"
    izoh = ("Vaqtinchalik fayllar, brauzer keshi, savat, eski jurnallar va boshqalar. Qatorni bosib "
            "belgilang yoki belgini olib tashlang. Brauzerdagi parollar, tarix va xatcho'plarga tegilmaydi.")

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        ttk.Button(t, text="🖥  Tizim keraksizlarini skanerlash", style="Asosiy.TButton",
                   command=lambda: self.skanerla("tizim")).pack(side="left")
        ttk.Button(t, text="📁  Shaxsiy papkalarni skanerlash",
                   command=lambda: self.skanerla("papka")).pack(side="left", padx=6)
        ttk.Button(t, text="Boshqa papka...", command=self.boshqa_papka).pack(side="left")

        p = tugmalar_qatori(self, side="bottom", pady=(10, 0))
        self.usul = tk.StringVar(value="karantin")
        ttk.Radiobutton(p, text="Karantinga (qayta tiklash mumkin)", value="karantin",
                        variable=self.usul).pack(side="left")
        ttk.Radiobutton(p, text="Butunlay o'chirish (joy darhol bo'shaydi)", value="butunlay",
                        variable=self.usul).pack(side="left", padx=12)
        ttk.Button(p, text="🧹  Tanlanganlarni tozalash", style="Asosiy.TButton",
                   command=self.tozala).pack(side="right")
        self.jami = ttk.Label(p, text="", style="Natija.TLabel")
        self.jami.pack(side="right", padx=12)

        self.jadval = Jadval(self, [("belgi", "✓", 40, "center"), ("toifa", "Toifa", 330, "w"),
                                    ("soni", "Fayllar", 90, "e"), ("hajm", "Hajmi", 100, "e"),
                                    ("xavf", "Xavf", 70, "center"), ("izoh", "Izoh", 380, "w")],
                             balandlik=14, tanlash="none")
        self.jadval.pack(fill="both", expand=True)
        self.jadval.tv.bind("<Button-1>", self._bosildi)
        self.toifalar = {}
        self.belgi = {}

    def _bosildi(self, e):
        if self.jadval.tv.identify_region(e.x, e.y) == "heading":
            return None
        iid = self.jadval.tv.identify_row(e.y)
        if iid in self.belgi:
            self.belgi[iid] = not self.belgi[iid]
            self.jadval.tv.set(iid, "belgi", "☑" if self.belgi[iid] else "☐")
            self._hisobla()
        return "break"

    def _hisobla(self):
        tanlangan = [self.toifalar[i] for i, b in self.belgi.items() if b]
        soni = sum(len(t["fayllar"]) for t in tanlangan)
        self.jami.configure(text=f"Tanlandi: {ui.son(soni)} ta fayl, {ui.hajm(sum(t['hajm'] for t in tanlangan))}")
        if tanlangan:  # hammasi xavfsiz bo'lsa — butunlay o'chirish tavsiya etiladi
            self.usul.set("butunlay" if all(t["xavf"] == "past" for t in tanlangan) else "karantin")

    def skanerla(self, tur, ildizlar=None):
        if tur == "tizim":
            ish, matn = skaner._tizim_toifalarini_skanerla, "Tizim keraksiz fayllari skanerlanmoqda..."
        else:
            ildizlar = ildizlar or skaner.standart_papkalar()
            ish = lambda: skaner._papka_toifalari(ildizlar)  # noqa: E731
            matn = f"Skanerlanmoqda: {papkalar_matni(ildizlar)}..."
        self.ilova.fonda(ish, self._keldi, matn)

    def boshqa_papka(self):
        yol = filedialog.askdirectory(title="Skanerlanadigan papkani tanlang")
        if not yol:
            return
        if tozalash.himoyalangan_mi(yol):
            messagebox.showwarning("Himoya", "Bu tizim papkasi — himoya uchun tekshirilmaydi.")
            return
        self.skanerla("papka", [os.path.normpath(yol)])

    def _keldi(self, toifalar):
        self.jadval.tozala()
        self.toifalar.clear()
        self.belgi.clear()
        toifalar = [t for t in toifalar if t["fayllar"]]
        for t in sorted(toifalar, key=lambda x: x["hajm"], reverse=True):
            belgi = t["xavf"] == "past"
            iid = self.jadval.qosh(["☑" if belgi else "☐", t["nom"], ui.son(len(t["fayllar"])),
                                    ui.hajm(t["hajm"]), t["xavf"], t["izoh"]],
                                   {"soni": len(t["fayllar"]), "hajm": t["hajm"]},
                                   tags=("yashil",) if belgi else ())
            self.toifalar[iid] = t
            self.belgi[iid] = belgi
        self._hisobla()
        if not toifalar:
            self.jami.configure(text="Keraksiz fayl topilmadi — kompyuteringiz toza!")

    def tozala(self):
        tanlangan = [(i, self.toifalar[i]) for i, b in self.belgi.items() if b]
        if not tanlangan:
            messagebox.showinfo("Tozalash", "Avval tozalanadigan toifalarni belgilang.")
            return
        fayllar = [f for _, t in tanlangan for f in t["fayllar"]]
        hajm = sum(t["hajm"] for _, t in tanlangan)
        usul = self.usul.get()
        if usul == "butunlay":
            ok = messagebox.askyesno("Butunlay o'chirish", f"{ui.son(len(fayllar))} ta fayl ({ui.hajm(hajm)}) "
                                     "BUTUNLAY o'chiriladi va qayta tiklab bo'lmaydi.\n\nDavom etamizmi?",
                                     icon="warning")
        else:
            ok = messagebox.askyesno("Karantin", f"{ui.son(len(fayllar))} ta fayl ({ui.hajm(hajm)}) "
                                     "karantinga ko'chiriladi.\n\nDavom etamizmi?")
        if not ok:
            return
        nomlar = ", ".join(dict.fromkeys(t["nom"].split(" (")[0] for _, t in tanlangan))
        iidlar = [i for i, _ in tanlangan]

        def tugadi(n):
            for i in iidlar:
                self.jadval.tv.delete(i)
                self.toifalar.pop(i, None)
                self.belgi.pop(i, None)
            self._hisobla()
            messagebox.showinfo("Natija", tozalash_natija_matni(n, usul))

        self.ilova.fonda(lambda: tozalash.fayllarni_tozala(fayllar, "Keraksiz fayllar: " + nomlar, usul),
                         tugadi, "Tozalanmoqda...")


# ------------------------------------------------------------------ Dublikatlar
class PapkaTanlovchi(ttk.Frame):
    """«Shaxsiy papkalar» yoki tanlangan papka."""

    def __init__(self, ota):
        super().__init__(ota, style="Sahifa.TFrame")
        self.ildizlar = None
        ttk.Label(self, text="Papkalar:", style="Sahifa.TLabel").pack(side="left")
        self.matn = ttk.Label(self, text="", style="Qalin.TLabel")
        self.matn.pack(side="left", padx=6)
        ttk.Button(self, text="Shaxsiy papkalar", style="Kichik.TButton",
                   command=self.shaxsiy).pack(side="left", padx=(8, 4))
        ttk.Button(self, text="Boshqa papka...", style="Kichik.TButton",
                   command=self.tanla).pack(side="left")
        self.shaxsiy()

    def shaxsiy(self):
        self.ildizlar = skaner.standart_papkalar()
        self.matn.configure(text=papkalar_matni(self.ildizlar))

    def tanla(self):
        yol = filedialog.askdirectory(title="Papkani tanlang")
        if not yol:
            return
        if tozalash.himoyalangan_mi(yol):
            messagebox.showwarning("Himoya", "Bu tizim papkasi — himoya uchun tekshirilmaydi.")
            return
        self.ildizlar = [os.path.normpath(yol)]
        self.matn.configure(text=self.ildizlar[0])


class DublikatSahifa(Sahifa):
    sarlavha = "Dublikat (takroriy) fayllar"
    izoh = ("Mazmuni 100% bir xil fayllar topiladi. Har guruhda kamida bitta nusxa albatta qoladi. "
            "Faylni ikki marta bosib «saqlanadi / o'chiriladi» holatini almashtirish mumkin. "
            "Dasturlash loyihalari va dastur papkalaridagi dublikatlarni o'chirmang.")
    USULLAR = {"Aqlli: «(1)», «copy» nomlilar o'chadi (tavsiya)": "aqlli",
               "Har guruhda eng ESKI nusxa qoladi": "eski",
               "Har guruhda eng YANGI nusxa qoladi": "yangi"}

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        self.papkalar = PapkaTanlovchi(t)
        self.papkalar.pack(side="left")
        ttk.Button(t, text="🔍  Qidirish", style="Asosiy.TButton", command=self.qidir).pack(side="right")

        p = tugmalar_qatori(self, side="bottom", pady=(10, 0))
        ttk.Label(p, text="Qaysi nusxa qoladi:", style="Sahifa.TLabel").pack(side="left")
        self.usul = tk.StringVar(value=list(self.USULLAR)[0])
        cb = ttk.Combobox(p, textvariable=self.usul, values=list(self.USULLAR), state="readonly", width=46)
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", lambda e: self.belgila())
        ttk.Button(p, text="🧹  Ortiqcha nusxalarni karantinga", style="Asosiy.TButton",
                   command=self.tozala).pack(side="right")
        self.jami = ttk.Label(p, text="", style="Natija.TLabel")
        self.jami.pack(side="right", padx=12)

        self.jadval = Jadval(self, [("hajm", "Hajmi", 100, "e"), ("vaqt", "O'zgargan", 140, "w"),
                                    ("holat", "Holati", 120, "w")],
                             balandlik=16, tanlash="browse", daraxt=True, daraxt_nomi="Guruh / fayl")
        self.jadval.pack(fill="both", expand=True)
        self.jadval.tv.bind("<Double-1>", self._almashtir)
        self.guruhlar = []
        self.fayl = {}           # iid -> (guruh_raqami, Fayl)
        self.guruh_iidlari = {}  # guruh_raqami -> [iid, ...]
        self.ochirilsin = set()

    def qidir(self):
        ildizlar = self.papkalar.ildizlar
        min_bayt = SOZLAMA["dublikat_min_kb"] * 1024
        self.ilova.fonda(lambda: dublikat.dublikatlarni_top(ildizlar, min_bayt), self._keldi,
                         f"Dublikatlar qidirilmoqda ({papkalar_matni(ildizlar)}) — biroz vaqt olishi mumkin...")

    def _keldi(self, guruhlar):
        self.guruhlar = guruhlar[:1500]
        self.jadval.tozala()
        self.fayl.clear()
        self.guruh_iidlari = {}
        for gi, g in enumerate(self.guruhlar):
            ortiqcha = g["hajm"] * (len(g["fayllar"]) - 1)
            ota = self.jadval.qosh([ui.hajm(g["hajm"]), "", f"ortiqcha {ui.hajm(ortiqcha)}"],
                                   {"hajm": ortiqcha}, text=f"{len(g['fayllar'])} ta nusxa — "
                                   f"{os.path.basename(g['fayllar'][0].yol)}", tags=("qalin",), open=gi < 30)
            for f in g["fayllar"]:
                iid = self.jadval.qosh(["", ui.sana(f.vaqt), ""], ota=ota, text=f.yol)
                self.fayl[iid] = (gi, f)
                self.guruh_iidlari.setdefault(gi, []).append(iid)
        self.belgila()
        if not guruhlar:
            self.jami.configure(text="Dublikat fayllar topilmadi.")
        elif len(guruhlar) > len(self.guruhlar):
            messagebox.showinfo("Dublikatlar", f"{len(guruhlar)} ta guruh topildi; eng kattalari "
                                               f"{len(self.guruhlar)} tasi ko'rsatilmoqda.")

    def belgila(self):
        usul = self.USULLAR[self.usul.get()]
        self.ochirilsin.clear()
        for gi, g in enumerate(self.guruhlar):
            saqla = min(g["fayllar"], key=lambda f: dublikat._saqlash_kaliti(f, usul))
            for iid in self.guruh_iidlari.get(gi, []):
                if self.fayl[iid][1] is not saqla:
                    self.ochirilsin.add(iid)
        self._yangila()

    def _yangila(self):
        for iid in self.fayl:
            o = iid in self.ochirilsin
            self.jadval.tv.set(iid, "holat", "o'chiriladi" if o else "saqlanadi")
            self.jadval.tv.item(iid, tags=("qizil",) if o else ("yashil",))
        fayllar = [self.fayl[i][1] for i in self.ochirilsin]
        self.jami.configure(text=f"{len(self.guruhlar)} ta guruh  •  o'chiriladi: {ui.son(len(fayllar))} ta, "
                                 f"{ui.hajm(sum(f.hajm for f in fayllar))}")

    def _almashtir(self, e):
        iid = self.jadval.tv.identify_row(e.y)
        if iid not in self.fayl:
            return
        if iid in self.ochirilsin:
            self.ochirilsin.discard(iid)
        else:
            guruhdagi = self.guruh_iidlari[self.fayl[iid][0]]
            if sum(1 for i in guruhdagi if i not in self.ochirilsin) <= 1:
                messagebox.showinfo("Dublikat", "Har guruhda kamida bitta nusxa qolishi kerak.")
                return
            self.ochirilsin.add(iid)
        self._yangila()

    def tozala(self):
        fayllar = [self.fayl[i][1] for i in self.ochirilsin]
        if not fayllar:
            messagebox.showinfo("Dublikat", "O'chiriladigan nusxa yo'q.")
            return
        if not messagebox.askyesno("Karantin", f"{ui.son(len(fayllar))} ta ortiqcha nusxa "
                                   f"({ui.hajm(sum(f.hajm for f in fayllar))}) karantinga ko'chiriladi.\n\n"
                                   "Davom etamizmi?"):
            return

        def tugadi(n):
            messagebox.showinfo("Natija", tozalash_natija_matni(n, "karantin"))
            self.qidir()

        self.ilova.fonda(lambda: tozalash.fayllarni_tozala(fayllar, "Dublikat fayllar", "karantin"),
                         tugadi, "Karantinga ko'chirilmoqda...")


# ---------------------------------------------------------- Katta / eski fayllar
class KattaSahifa(Sahifa):
    sarlavha = "Katta va eski fayllar"
    izoh = ("Diskda eng ko'p joy egallayotgan yoki uzoq vaqt ishlatilmagan fayllar. Bir nechta faylni "
            "Ctrl yoki Shift bilan tanlang. Eski fayl — keraksiz degani emas, ehtiyot bo'ling.")

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 6))
        self.rejim = tk.StringVar(value="Katta fayllar")
        cb = ttk.Combobox(t, textvariable=self.rejim, values=["Katta fayllar", "Eski fayllar"],
                          state="readonly", width=14)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self._rejim())
        self.chegara_matn = ttk.Label(t, text="", style="Sahifa.TLabel")
        self.chegara_matn.pack(side="left", padx=(10, 4))
        self.chegara = tk.IntVar(value=SOZLAMA["katta_mb"])
        ttk.Spinbox(t, from_=1, to=1000000, width=8, textvariable=self.chegara).pack(side="left")
        self.birlik = ttk.Label(t, text="", style="Sahifa.TLabel")
        self.birlik.pack(side="left", padx=4)
        ttk.Button(t, text="🔍  Qidirish", style="Asosiy.TButton", command=self.qidir).pack(side="right")
        t2 = tugmalar_qatori(self, pady=(0, 8))
        self.papkalar = PapkaTanlovchi(t2)
        self.papkalar.pack(side="left")
        self._rejim()

        p = tugmalar_qatori(self, side="bottom", pady=(10, 0))
        ttk.Button(p, text="📂  Papkada ko'rsatish", command=self.korsat).pack(side="left")
        ttk.Button(p, text="Butunlay o'chirish", command=lambda: self.tozala("butunlay")).pack(side="right")
        ttk.Button(p, text="🧹  Karantinga ko'chirish", style="Asosiy.TButton",
                   command=lambda: self.tozala("karantin")).pack(side="right", padx=8)
        self.jami = ttk.Label(p, text="", style="Natija.TLabel")
        self.jami.pack(side="left", padx=12)

        self.jadval = Jadval(self, [("hajm", "Hajmi", 100, "e"), ("vaqt", "O'zgargan", 140, "w"),
                                    ("yol", "Joylashuvi", 640, "w")], balandlik=16)
        self.jadval.pack(fill="both", expand=True)
        self.jadval.tv.bind("<Double-1>", lambda e: self.korsat())
        self.fayllar = {}

    def _rejim(self):
        if self.rejim.get() == "Katta fayllar":
            self.chegara_matn.configure(text="Minimal hajm:")
            self.birlik.configure(text="MB")
            self.chegara.set(SOZLAMA["katta_mb"])
        else:
            self.chegara_matn.configure(text="O'zgarmaganiga:")
            self.birlik.configure(text="kundan ko'p")
            self.chegara.set(SOZLAMA["eski_kun"])

    def qidir(self):
        try:
            qiymat = max(1, int(self.chegara.get()))
        except (tk.TclError, ValueError):
            messagebox.showwarning("Qiymat", "Iltimos, butun son kiriting.")
            return
        ildizlar = self.papkalar.ildizlar
        if self.rejim.get() == "Katta fayllar":
            ish = lambda: skaner.eng_kattalar(ildizlar, 300, min_hajm=qiymat * 1024 * 1024)  # noqa: E731
        else:
            chegara = time.time() - qiymat * 86400
            ish = lambda: skaner.eng_kattalar(ildizlar, 300, eski_chegara=chegara)  # noqa: E731
        self.ilova.fonda(ish, self._keldi, f"Qidirilmoqda: {papkalar_matni(ildizlar)}...")

    def _keldi(self, fayllar):
        self.jadval.tozala()
        self.fayllar.clear()
        for f in fayllar:
            iid = self.jadval.qosh([ui.hajm(f.hajm), ui.sana(f.vaqt), f.yol], {"hajm": f.hajm, "vaqt": f.vaqt})
            self.fayllar[iid] = f
        self.jami.configure(text=f"{len(fayllar)} ta fayl, jami {ui.hajm(sum(f.hajm for f in fayllar))}"
                            if fayllar else "Bunday fayl topilmadi.")

    def korsat(self):
        tanlov = self.jadval.tanlangan()
        if tanlov:
            papkani_ochish(self.fayllar[tanlov[0]].yol, tanlash=True)

    def tozala(self, usul):
        tanlov = self.jadval.tanlangan()
        if not tanlov:
            messagebox.showinfo("Tozalash", "Avval ro'yxatdan fayllarni tanlang (Ctrl/Shift bilan bir nechtasini).")
            return
        fayllar = [self.fayllar[i] for i in tanlov]
        hajm = ui.hajm(sum(f.hajm for f in fayllar))
        if usul == "butunlay":
            ok = messagebox.askyesno("Butunlay o'chirish", f"{len(fayllar)} ta fayl ({hajm}) BUTUNLAY o'chiriladi "
                                     "va qayta tiklab bo'lmaydi.\n\nDavom etamizmi?", icon="warning")
        else:
            ok = messagebox.askyesno("Karantin", f"{len(fayllar)} ta fayl ({hajm}) karantinga ko'chiriladi."
                                     "\n\nDavom etamizmi?")
        if not ok:
            return

        def tugadi(n):
            for i in tanlov:
                if not os.path.lexists(self.fayllar[i].yol):
                    self.jadval.tv.delete(i)
                    self.fayllar.pop(i)
            messagebox.showinfo("Natija", tozalash_natija_matni(n, usul))

        self.ilova.fonda(lambda: tozalash.fayllarni_tozala(fayllar, self.rejim.get(), usul), tugadi,
                         "Tozalanmoqda...")


# --------------------------------------------------------------- Papkalar hajmi
class HajmSahifa(Sahifa):
    sarlavha = "Papkalar hajmi"
    izoh = "Diskda nima ko'p joy egallayotganini toping. Papkani ikki marta bosib ichiga kiring."

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        ttk.Button(t, text="⬆", width=3, command=self.yuqoriga).pack(side="left")
        self.yol = tk.StringVar(value=str(Path.home()))
        e = ttk.Entry(t, textvariable=self.yol)
        e.pack(side="left", fill="x", expand=True, padx=6)
        e.bind("<Return>", lambda ev: self.tahlil())
        ttk.Button(t, text="Tanlash...", command=self.tanla).pack(side="left")
        if WINDOWS:
            ttk.Button(t, text="C:\\", command=lambda: self.ochil(os.environ.get("SystemDrive", "C:") + "\\")
                       ).pack(side="left", padx=4)
        ttk.Button(t, text="📊  Tahlil qilish", style="Asosiy.TButton", command=self.tahlil).pack(side="left", padx=4)

        p = tugmalar_qatori(self, side="bottom", pady=(10, 0))
        ttk.Button(p, text="📂  Explorerda ochish", command=self.explorer).pack(side="left")
        self.jami = ttk.Label(p, text="", style="Natija.TLabel")
        self.jami.pack(side="left", padx=12)

        self.jadval = Jadval(self, [("nom", "Nomi", 360, "w"), ("hajm", "Hajmi", 110, "e"),
                                    ("ulush", "Ulushi", 260, "w"), ("soni", "Fayllar", 100, "e")],
                             balandlik=18, tanlash="browse")
        self.jadval.pack(fill="both", expand=True)
        self.jadval.tv.bind("<Double-1>", self._ichiga)
        self.yozuvlar = {}

    def ochil(self, yol):
        self.yol.set(yol)
        self.tahlil()

    def tanla(self):
        yol = filedialog.askdirectory(title="Tahlil qilinadigan papka", initialdir=self.yol.get())
        if yol:
            self.ochil(os.path.normpath(yol))

    def yuqoriga(self):
        yol = os.path.abspath(self.yol.get())
        yuqori = os.path.dirname(yol)
        if yuqori and yuqori != yol:
            self.ochil(yuqori)

    def tahlil(self):
        yol = os.path.abspath(os.path.expanduser(self.yol.get().strip().strip('"')))
        if not os.path.isdir(yol):
            messagebox.showwarning("Papka", "Bunday papka topilmadi.")
            return
        self.yol.set(yol)
        toxtat = self.ilova.toxtat_signal
        self.ilova.fonda(lambda: skaner.papka_hajmlari(yol, toxtat=toxtat.is_set), self._keldi,
                         f"Hisoblanmoqda: {yol} ...", toxtatsa_boladi=True)

    def _keldi(self, royxat):
        self.jadval.tozala()
        self.yozuvlar.clear()
        jami = sum(x["hajm"] for x in royxat) or 1
        for x in royxat:
            foiz = x["hajm"] * 100.0 / jami
            ulush = "█" * int(round(foiz / 4)) + f"  {foiz:.1f}%"
            nom = ("📁 " if x["papka"] else "📄 ") + x["nom"]
            iid = self.jadval.qosh([nom, ui.hajm(x["hajm"]), ulush, ui.son(x["soni"])],
                                   {"hajm": x["hajm"], "ulush": x["hajm"], "soni": x["soni"]})
            self.yozuvlar[iid] = x
        self.jami.configure(text=f"Jami: {ui.hajm(sum(x['hajm'] for x in royxat))}"
                            + ("  (to'xtatildi — natija to'liq emas)" if self.ilova.toxtat_signal.is_set() else ""))

    def _ichiga(self, e):
        iid = self.jadval.tv.identify_row(e.y)
        x = self.yozuvlar.get(iid)
        if x and x["papka"]:
            self.ochil(x["yol"])

    def explorer(self):
        tanlov = self.jadval.tanlangan()
        x = self.yozuvlar.get(tanlov[0]) if tanlov else None
        papkani_ochish(x["yol"] if x and x["papka"] else self.yol.get())


# ----------------------------------------------------------------- Avtozagruzka
class AvtoSahifa(Sahifa):
    sarlavha = "Avtozagruzka"
    izoh = ("Kompyuter yoqilganda avtomatik ishga tushadigan dasturlar. Ular qancha ko'p bo'lsa, kompyuter "
            "shuncha sekin yonadi va RAM band bo'ladi. O'chirish dasturni o'chirib yubormaydi — faqat avtomatik "
            "ishga tushishini to'xtatadi (Vazifalar dispetcheri bilan bir xil usul, istalgan payt qaytarish mumkin).")

    def qur(self):
        p = tugmalar_qatori(self, side="bottom", pady=(10, 0))
        ttk.Button(p, text="⏻  Yoqish / o'chirish", style="Asosiy.TButton", command=self.almashtir).pack(side="left")
        ttk.Button(p, text="↻  Yangilash", command=self.yangila).pack(side="left", padx=8)
        self.jami = ttk.Label(p, text="", style="Natija.TLabel")
        self.jami.pack(side="left", padx=12)
        self.jadval = Jadval(self, [("nom", "Dastur", 240, "w"), ("holat", "Holati", 110, "w"),
                                    ("joy", "Joylashuvi", 270, "w"), ("buyruq", "Buyruq", 420, "w")],
                             balandlik=18, tanlash="browse")
        self.jadval.pack(fill="both", expand=True)
        self.jadval.tv.bind("<Double-1>", lambda e: self.almashtir())
        self.elementlar = {}

    def birinchi_marta(self):
        self.yangila()

    def yangila(self):
        self.jadval.tozala()
        self.elementlar.clear()
        royxat = avtozagruzka.elementlar()
        for e in royxat:
            iid = self.jadval.qosh([e["nom"], "yoqilgan" if e["yoqilgan"] else "o'chirilgan", e["joy"], e["buyruq"]],
                                   tags=("yashil",) if e["yoqilgan"] else ("kul",))
            self.elementlar[iid] = e
        yoqilgan = sum(1 for e in royxat if e["yoqilgan"])
        self.jami.configure(text=f"Jami {len(royxat)} ta, shundan {yoqilgan} tasi yoqilgan")

    def almashtir(self):
        tanlov = self.jadval.tanlangan()
        if not tanlov:
            messagebox.showinfo("Avtozagruzka", "Avval ro'yxatdan dasturni tanlang.")
            return
        if not avtozagruzka.ozgartirish_mumkinmi():
            messagebox.showinfo("Avtozagruzka", "Bu tizimda ro'yxat faqat ko'rish uchun.")
            return
        e = self.elementlar[tanlov[0]]
        yangi = not e["yoqilgan"]
        amal = "yoqilsinmi" if yangi else "o'chirilsinmi"
        if not messagebox.askyesno("Avtozagruzka", f"«{e['nom']}» avtozagruzkada {amal}?"):
            return
        ok, xabar = avtozagruzka.holatini_ozgartir(e, yangi)
        (messagebox.showinfo if ok else messagebox.showerror)("Avtozagruzka", xabar)
        self.yangila()


# --------------------------------------------------------------------- Karantin
class KarantinSahifa(Sahifa):
    sarlavha = "Karantin va tarix"
    izoh = ("Karantinga olingan fayllar o'chirilmagan — faqat chetga olib qo'yilgan. Ularni asl joyiga "
            "qaytarishingiz yoki butunlay o'chirib, diskda joy bo'shatishingiz mumkin.")

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        ttk.Button(t, text="↩  Qayta tiklash", style="Asosiy.TButton", command=self.tikla).pack(side="left")
        ttk.Button(t, text="Butunlay o'chirish", command=self.ochir).pack(side="left", padx=6)
        ttk.Button(t, text="Karantinni bo'shatish", command=self.boshat).pack(side="left")
        ttk.Button(t, text="📂  Papkasini ochish", command=self.papka).pack(side="left", padx=6)
        self.jami = ttk.Label(t, text="", style="Natija.TLabel")
        self.jami.pack(side="right")
        self.jadval = Jadval(self, [("sana", "Sana", 150, "w"), ("sabab", "Sabab", 420, "w"),
                                    ("soni", "Fayllar", 90, "e"), ("hajm", "Hajmi", 110, "e")],
                             balandlik=9, tanlash="browse")
        self.jadval.pack(fill="both", expand=True)
        ttk.Label(self, text="Tozalash tarixi", style="Bolim.TLabel").pack(anchor="w", pady=(16, 6))
        self.tarix = Jadval(self, [("sana", "Sana", 150, "w"), ("amal", "Amal", 170, "w"),
                                   ("sabab", "Sabab", 380, "w"), ("soni", "Soni", 80, "e"),
                                   ("hajm", "Hajmi", 110, "e")], balandlik=8, tanlash="none")
        self.tarix.pack(fill="both", expand=True)
        self.toplamlar = {}

    def korsatildi(self):
        self.yangila()

    def yangila(self):
        self.jadval.tozala()
        self.toplamlar.clear()
        toplamlar = tozalash.karantin_toplamlari()
        for t in reversed(toplamlar):
            iid = self.jadval.qosh([ui.sana(t["vaqt"]), t["sabab"], ui.son(t["soni"]), ui.hajm(t["hajm"])],
                                   {"sana": t["vaqt"], "soni": t["soni"], "hajm": t["hajm"]})
            self.toplamlar[iid] = t
        self.jami.configure(text=f"Karantinda: {ui.son(sum(t['soni'] for t in toplamlar))} ta fayl, "
                                 f"{ui.hajm(sum(t['hajm'] for t in toplamlar))}")
        self.tarix.tozala()
        for x in reversed(tozalash.tarix()[-200:]):
            self.tarix.qosh([ui.sana(x.get("vaqt", 0)), tozalash._AMAL_NOMLARI.get(x.get("amal"), x.get("amal", "")),
                             x.get("sabab", ""), ui.son(x.get("soni", 0)), ui.hajm(x.get("hajm", 0))],
                            {"sana": x.get("vaqt", 0), "soni": x.get("soni", 0), "hajm": x.get("hajm", 0)})

    def _tanlangan(self):
        tanlov = self.jadval.tanlangan()
        if not tanlov:
            messagebox.showinfo("Karantin", "Avval ro'yxatdan to'plamni tanlang.")
            return None
        return self.toplamlar[tanlov[0]]

    def tikla(self):
        t = self._tanlangan()
        if not t:
            return

        def tugadi(natija):
            if natija is None:
                messagebox.showerror("Karantin", "Bu to'plamni avtomatik tiklab bo'lmaydi (manifest topilmadi).\n"
                                                 f"Fayllarni qo'lda ko'chirib olishingiz mumkin:\n{t['papka']}")
            else:
                soni, hajm, xatolar = natija
                matn = f"{ui.son(soni)} ta fayl asl joyiga qaytarildi ({ui.hajm(hajm)})."
                for sabab, k in xatolar.most_common(3):
                    matn += f"\n{k} ta faylni tiklab bo'lmadi — {sabab}"
                messagebox.showinfo("Karantin", matn)
            self.yangila()

        self.ilova.fonda(lambda: tozalash.toplamni_tikla(t), tugadi, "Qayta tiklanmoqda...")

    def ochir(self):
        t = self._tanlangan()
        if t and messagebox.askyesno("Karantin", f"{ui.son(t['soni'])} ta fayl ({ui.hajm(t['hajm'])}) butunlay "
                                     "o'chiriladi. Ishonchingiz komilmi?", icon="warning"):
            self.ilova.fonda(lambda: tozalash.toplamni_ochir(t), lambda _: self.yangila(), "O'chirilmoqda...")

    def boshat(self):
        toplamlar = list(self.toplamlar.values())
        if not toplamlar:
            messagebox.showinfo("Karantin", "Karantin bo'sh.")
            return
        hajm = sum(t["hajm"] for t in toplamlar)
        if messagebox.askyesno("Karantin", f"Karantindagi hamma narsa ({ui.hajm(hajm)}) butunlay o'chiriladi. "
                                           "Davom etamizmi?", icon="warning"):
            def ish():
                for t in toplamlar:
                    tozalash.toplamni_ochir(t)

            self.ilova.fonda(ish, lambda _: (self.yangila(), messagebox.showinfo(
                "Karantin", f"Karantin bo'shatildi — {ui.hajm(hajm)} joy ochildi.")), "Karantin bo'shatilmoqda...")

    def papka(self):
        tanlov = self.jadval.tanlangan()
        yol = self.toplamlar[tanlov[0]]["papka"] if tanlov else tozalash.KARANTIN_PAPKA
        if os.path.isdir(str(yol)):
            papkani_ochish(str(yol))
        else:
            messagebox.showinfo("Karantin", "Karantin papkasi hali yaratilmagan.")


# -------------------------------------------------------------- Tizim ma'lumoti
class MalumotSahifa(Sahifa):
    sarlavha = "Kompyuter haqida ma'lumot"
    izoh = "Protsessor, xotira, disklar, tarmoq, batareya va salomatlik tahlili."

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        ttk.Button(t, text="↻  Yangilash", command=self.yangila).pack(side="left")
        ttk.Button(t, text="📋  Nusxa olish", command=self.nusxa).pack(side="left", padx=6)
        ttk.Button(t, text="💾  Faylga saqlash", command=self.saqla).pack(side="left")
        self.matn = tk.Text(self, wrap="none", relief="flat", font=(MONO, 10), bg=RANG["karta"],
                            fg=RANG["matn"], padx=14, pady=12, highlightthickness=1,
                            highlightbackground=RANG["chegara"])
        self.matn.pack(fill="both", expand=True)

    def birinchi_marta(self):
        self.yangila(navbatga=True)

    def yangila(self, navbatga=False):
        if monitor.psutil is None:
            self._yoz("Bu bo'lim uchun psutil kutubxonasi kerak:  pip install psutil")
            return

        def ish():
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                monitor.tizim_malumoti()
            return buf.getvalue()

        self.ilova.fonda(ish, self._yoz, "Ma'lumot yig'ilmoqda...", navbatga=navbatga)

    def _yoz(self, matn):
        self.matn.configure(state="normal")
        self.matn.delete("1.0", "end")
        self.matn.insert("1.0", matn.strip("\n"))
        self.matn.configure(state="disabled")

    def nusxa(self):
        self.clipboard_clear()
        self.clipboard_append(self.matn.get("1.0", "end"))
        self.ilova.holat("Ma'lumot nusxalandi.")

    def saqla(self):
        yol = filedialog.asksaveasfilename(title="Saqlash", defaultextension=".txt",
                                           initialfile="kompyuter_malumoti.txt", filetypes=[("Matn", "*.txt")])
        if yol:
            try:
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(self.matn.get("1.0", "end"))
                self.ilova.holat(f"Saqlandi: {yol}")
            except OSError as e:
                messagebox.showerror("Xato", str(e))


# ------------------------------------------------------------------- Sozlamalar
class SozlamalarSahifa(Sahifa):
    sarlavha = "Sozlamalar"
    izoh = "Sozlamalar konsol va Windows versiyalari uchun umumiy."
    MAYDONLAR = [("eski_kun", "Eski fayl chegarasi", "kun", 1),
                 ("katta_mb", "Katta fayl chegarasi", "MB", 1),
                 ("dublikat_min_kb", "Dublikat qidirishda minimal hajm", "KB", 0),
                 ("karantin_kun", "Karantinda saqlash muddati (eslatma)", "kun", 1)]

    def qur(self):
        k = ttk.Frame(self, style="Karta.TFrame", padding=18)
        k.pack(fill="x")
        self.qiymatlar = {}
        for i, (kalit, nom, birlik, _) in enumerate(self.MAYDONLAR):
            ttk.Label(k, text=nom, style="Karta.TLabel").grid(row=i, column=0, sticky="w", pady=4)
            var = tk.IntVar(value=SOZLAMA[kalit])
            ttk.Spinbox(k, from_=0, to=1000000, width=10, textvariable=var).grid(row=i, column=1, padx=10)
            ttk.Label(k, text=birlik, style="KartaTafsil.TLabel").grid(row=i, column=2, sticky="w")
            self.qiymatlar[kalit] = var

        ttk.Label(self, text="Qo'shimcha skanerlanadigan papkalar", style="Bolim.TLabel").pack(anchor="w", pady=(16, 6))
        q = ttk.Frame(self, style="Sahifa.TFrame")
        q.pack(fill="x")
        self.papkalar = tk.Listbox(q, height=5, relief="flat", font=(SHRIFT, 10), highlightthickness=1,
                                   highlightbackground=RANG["chegara"])
        self.papkalar.pack(side="left", fill="x", expand=True)
        b = ttk.Frame(q, style="Sahifa.TFrame")
        b.pack(side="left", padx=8, anchor="n")
        ttk.Button(b, text="Qo'shish...", command=self.papka_qosh).pack(fill="x")
        ttk.Button(b, text="Olib tashlash", command=self.papka_ol).pack(fill="x", pady=4)

        t = tugmalar_qatori(self, pady=(16, 0))
        ttk.Button(t, text="💾  Saqlash", style="Asosiy.TButton", command=self.saqla).pack(side="left")
        ttk.Button(t, text="Asl holatga qaytarish", command=self.tikla).pack(side="left", padx=8)

        ttk.Label(self, text="Dastur haqida", style="Bolim.TLabel").pack(anchor="w", pady=(22, 6))
        h = ttk.Frame(self, style="Karta.TFrame", padding=16)
        h.pack(fill="x")
        ttk.Label(h, text=f"Kompyuter Tozalagich {VERSIYA}  •  to'liq o'zbekcha  •  "
                          f"{'Administrator' if admin_mi() else 'oddiy foydalanuvchi'} rejimi",
                  style="Karta.TLabel").pack(anchor="w")
        ttk.Label(h, text=f"Ma'lumotlar papkasi: {tozalash.ILOVA_PAPKA}", style="KartaTafsil.TLabel").pack(anchor="w")
        hb = ttk.Frame(h, style="Karta.TFrame")
        hb.pack(anchor="w", pady=(8, 0))
        ttk.Button(hb, text="📂  Ma'lumotlar papkasi", style="Kichik.TButton",
                   command=self.ilova_papka).pack(side="left")
        if (LOYIHA_PAPKA / "main.py").exists():
            ttk.Button(hb, text=">_  Konsol versiyasini ochish", style="Kichik.TButton",
                       command=self.konsol).pack(side="left", padx=6)
        self._papkalarni_korsat()

    def _papkalarni_korsat(self):
        self.papkalar.delete(0, "end")
        for p in SOZLAMA["qoshimcha_papkalar"]:
            self.papkalar.insert("end", p)

    def korsatildi(self):
        for kalit, var in self.qiymatlar.items():
            var.set(SOZLAMA[kalit])
        self._papkalarni_korsat()

    def papka_qosh(self):
        yol = filedialog.askdirectory(title="Qo'shimcha papka")
        if not yol:
            return
        yol = os.path.normpath(yol)
        if tozalash.himoyalangan_mi(yol):
            messagebox.showwarning("Himoya", "Bu tizim papkasi — qo'shib bo'lmaydi.")
        elif yol not in SOZLAMA["qoshimcha_papkalar"]:
            SOZLAMA["qoshimcha_papkalar"].append(yol)
            tozalash.sozlamalarni_saqla()
            self._papkalarni_korsat()

    def papka_ol(self):
        tanlov = self.papkalar.curselection()
        if tanlov:
            SOZLAMA["qoshimcha_papkalar"].pop(tanlov[0])
            tozalash.sozlamalarni_saqla()
            self._papkalarni_korsat()

    def saqla(self):
        for kalit, nom, _, minimal in self.MAYDONLAR:
            try:
                qiymat = int(self.qiymatlar[kalit].get())
            except (tk.TclError, ValueError):
                qiymat = -1
            if qiymat < minimal:
                messagebox.showwarning("Sozlamalar", f"«{nom}» uchun {minimal} yoki undan katta butun son kiriting.")
                return
            SOZLAMA[kalit] = qiymat
        if tozalash.sozlamalarni_saqla():
            self.ilova.holat("Sozlamalar saqlandi.")
        else:
            messagebox.showerror("Sozlamalar", f"Saqlab bo'lmadi: {tozalash.SOZLAMA_FAYL}")

    def tikla(self):
        if messagebox.askyesno("Sozlamalar", "Hamma sozlamalar asl holatiga qaytarilsinmi?"):
            tozalash.sozlamalarni_tikla()
            self.ilova.avto_yukla()
            self.korsatildi()
            self.ilova.holat("Sozlamalar tiklandi.")

    def ilova_papka(self):
        tozalash.ILOVA_PAPKA.mkdir(parents=True, exist_ok=True)
        papkani_ochish(str(tozalash.ILOVA_PAPKA))

    def konsol(self):
        try:
            kw = {"creationflags": subprocess.CREATE_NEW_CONSOLE} if WINDOWS else {}
            subprocess.Popen([python_konsol(), str(LOYIHA_PAPKA / "main.py")], cwd=str(LOYIHA_PAPKA), **kw)
        except OSError as e:
            messagebox.showerror("Xato", str(e))


SAHIFALAR = [
    ("bosh", "🏠  Bosh sahifa", BoshSahifa),
    ("ram", "⚡  RAMni tozalash", RamSahifa),
    ("keraksiz", "🧹  Keraksiz fayllar", KeraksizSahifa),
    ("dublikat", "🗂  Dublikatlar", DublikatSahifa),
    ("katta", "📦  Katta va eski fayllar", KattaSahifa),
    ("hajm", "📊  Papkalar hajmi", HajmSahifa),
    ("jarayon", "⚙  Jarayonlar", JarayonlarSahifa),
    ("avto", "🚀  Avtozagruzka", AvtoSahifa),
    ("karantin", "♻  Karantin va tarix", KarantinSahifa),
    ("malumot", "💻  Kompyuter haqida", MalumotSahifa),
    ("sozlama", "🔧  Sozlamalar", SozlamalarSahifa),
]


# ===================================================================== Ilova
class Ilova(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"Kompyuter Tozalagich {VERSIYA}" + ("  [Administrator]" if admin_mi() else ""))
        self.geometry("1220x780")
        self.minsize(1040, 660)
        self.configure(bg=RANG["fon"])
        self.report_callback_exception = self._kutilmagan_xato
        self._uslublar()

        self.navbat = queue.Queue()
        self.kutayotganlar = []
        self.band_mi = False
        self.toxtat_signal = threading.Event()
        self.joriy = None
        self.sahifalar = {}
        self.tugmalar = {}

        self.avto_ram = tk.BooleanVar()
        self.avto_foiz = tk.IntVar()
        self.avto_daqiqa = tk.IntVar()
        self.avto_oxirgi = time.time()
        self.avto_oxirgi_matn = ""
        self.avto_yukla()

        self._qur()
        self.korsat("bosh")
        self.after(100, self._navbatni_tekshir)
        self.after(1500, self._tik)

    # ------------------------------------------------------------- Ko'rinish
    def _uslublar(self):
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        f = RANG["fon"]
        s.configure(".", font=(SHRIFT, 10), background=f, foreground=RANG["matn"])
        s.configure("Sahifa.TFrame", background=f)
        s.configure("Karta.TFrame", background=RANG["karta"], relief="solid", borderwidth=1,
                    bordercolor=RANG["chegara"])
        s.configure("Sahifa.TLabel", background=f)
        s.configure("Qalin.TLabel", background=f, font=(SHRIFT, 10, "bold"))
        s.configure("Sarlavha.TLabel", background=f, font=(SHRIFT, 20, "bold"))
        s.configure("Izoh.TLabel", background=f, foreground=RANG["kul"])
        s.configure("Bolim.TLabel", background=f, font=(SHRIFT, 12, "bold"))
        s.configure("Natija.TLabel", background=f, foreground=RANG["yashil"], font=(SHRIFT, 10, "bold"))
        s.configure("Karta.TLabel", background=RANG["karta"])
        s.configure("KartaNom.TLabel", background=RANG["karta"], foreground=RANG["kul"], font=(SHRIFT, 10, "bold"))
        s.configure("KartaQiymat.TLabel", background=RANG["karta"], font=(SHRIFT, 24, "bold"))
        s.configure("KartaTafsil.TLabel", background=RANG["karta"], foreground=RANG["kul"])
        s.configure("KartaNatija.TLabel", background=RANG["karta"], foreground=RANG["yashil"],
                    font=(SHRIFT, 10, "bold"))
        s.configure("KartaOgoh.TLabel", background=RANG["karta"], foreground=RANG["sariq"])
        s.configure("Karta.TCheckbutton", background=RANG["karta"])
        s.map("Karta.TCheckbutton", background=[("active", RANG["karta"])])
        s.configure("TRadiobutton", background=f)
        s.configure("TButton", padding=(12, 6))
        s.configure("Kichik.TButton", padding=(8, 3))
        for nom, pad, shrift in (("Asosiy.TButton", (14, 7), (SHRIFT, 10, "bold")),
                                 ("Katta.TButton", (26, 12), (SHRIFT, 13, "bold"))):
            s.configure(nom, background=RANG["asosiy"], foreground="white", padding=pad, font=shrift,
                        bordercolor=RANG["asosiy"], lightcolor=RANG["asosiy"], darkcolor=RANG["asosiy"])
            s.map(nom, background=[("disabled", "#93c5fd"), ("active", RANG["asosiy_hover"])],
                  foreground=[("disabled", "white")])
        for nom, rang in (("Yashil", RANG["yashil"]), ("Sariq", RANG["sariq"]), ("Qizil", RANG["qizil"])):
            s.configure(f"{nom}.Horizontal.TProgressbar", background=rang, troughcolor=RANG["chegara"],
                        bordercolor=RANG["chegara"], lightcolor=rang, darkcolor=rang, thickness=10)
        s.configure("Treeview", rowheight=26, background=RANG["karta"], fieldbackground=RANG["karta"])
        s.configure("Treeview.Heading", font=(SHRIFT, 10, "bold"), padding=(6, 5))
        s.map("Treeview", background=[("selected", "#dbeafe")], foreground=[("selected", RANG["matn"])])

    def _qur(self):
        yon = tk.Frame(self, bg=RANG["yon"], width=262)
        yon.pack(side="left", fill="y")
        yon.pack_propagate(False)
        tk.Label(yon, text="🧹 Tozalagich", bg=RANG["yon"], fg="white",
                 font=(SHRIFT, 16, "bold")).pack(anchor="w", padx=18, pady=(20, 0))
        skaner_turi = "⚡ C++ tezkor" if tez.MAVJUD else "o'zbekcha"
        tk.Label(yon, text=f"v{VERSIYA}  •  {skaner_turi}",
                 bg=RANG["yon"], fg=RANG["kul"],
                 font=(SHRIFT, 9)).pack(anchor="w", padx=20, pady=(0, 16))
        for kalit, nom, _ in SAHIFALAR:
            t = tk.Label(yon, text=nom, anchor="w", bg=RANG["yon"], fg=RANG["yon_matn"],
                         font=(SHRIFT, 10), padx=18, pady=9, cursor="hand2")
            t.pack(fill="x", padx=8, pady=1)
            t.bind("<Button-1>", lambda e, k=kalit: self.korsat(k))
            t.bind("<Enter>", lambda e, k=kalit: self._hover(k, True))
            t.bind("<Leave>", lambda e, k=kalit: self._hover(k, False))
            self.tugmalar[kalit] = t
        if WINDOWS and not admin_mi():
            tk.Button(yon, text="🛡  Administrator rejimi", command=self.admin_qilib_och,
                      bg=RANG["yon_hover"], fg="white", activebackground=RANG["asosiy"], activeforeground="white",
                      relief="flat", font=(SHRIFT, 9), padx=10, pady=6, cursor="hand2"
                      ).pack(side="bottom", fill="x", padx=14, pady=14)

        ong = tk.Frame(self, bg=RANG["fon"])
        ong.pack(side="left", fill="both", expand=True)
        pastki = tk.Frame(ong, bg="#e5e7eb", height=30)
        pastki.pack(side="bottom", fill="x")
        self.holat_matni = tk.Label(pastki, text="Tayyor", bg="#e5e7eb", fg=RANG["matn"], font=(SHRIFT, 9),
                                    anchor="w")
        self.holat_matni.pack(side="left", padx=12, fill="x", expand=True)
        self.toxtat_tugma = ttk.Button(pastki, text="To'xtatish", style="Kichik.TButton", command=self.toxtat)
        self.jarayon_bar = ttk.Progressbar(pastki, mode="indeterminate", length=180,
                                           style="Yashil.Horizontal.TProgressbar")
        self.konteyner = ttk.Frame(ong, style="Sahifa.TFrame")
        self.konteyner.pack(fill="both", expand=True)

    def _hover(self, kalit, ustida):
        if kalit != self.joriy:
            self.tugmalar[kalit].configure(bg=RANG["yon_hover"] if ustida else RANG["yon"])

    def korsat(self, kalit, *amal):
        if kalit not in self.sahifalar:
            klass = next(k for kl, _, k in SAHIFALAR if kl == kalit)
            self.sahifalar[kalit] = klass(self.konteyner, self)
        if self.joriy:
            self.sahifalar[self.joriy].pack_forget()
            self.tugmalar[self.joriy].configure(bg=RANG["yon"], fg=RANG["yon_matn"], font=(SHRIFT, 10))
        self.joriy = kalit
        self.tugmalar[kalit].configure(bg=RANG["yon_tanlangan"], fg="white", font=(SHRIFT, 10, "bold"))
        sahifa = self.sahifalar[kalit]
        sahifa.pack(fill="both", expand=True)
        sahifa.korsatildi()
        if amal and kalit == "keraksiz":
            sahifa.skanerla(amal[0])

    def holat(self, matn):
        self.holat_matni.configure(text=matn)

    # --------------------------------------------------------- Fon vazifalari
    def fonda(self, ish, tayyor, matn="Ishlanmoqda...", toxtatsa_boladi=False, navbatga=False):
        """
        `ish` ni alohida oqimda bajaradi, natijani asosiy oqimda `tayyor` ga beradi.
        Bir vaqtda faqat bitta amal bajariladi. navbatga=True bo'lsa (avtomatik yuklashlar),
        band paytda rad etilmaydi — joriy amal tugagach bajariladi.
        """
        if self.band_mi:
            if navbatga:
                self.kutayotganlar.append((ish, tayyor, matn, toxtatsa_boladi))
            else:
                messagebox.showinfo("Biroz kuting", "Boshqa amal bajarilmoqda. U tugashini kuting.")
            return False
        self.band_mi = True
        self.toxtat_signal.clear()
        self.holat(matn)
        self.config(cursor="watch")
        self.jarayon_bar.pack(side="right", padx=12)
        self.jarayon_bar.start(12)
        if toxtatsa_boladi:
            self.toxtat_tugma.pack(side="right")

        def ishchi():
            try:
                self.navbat.put((tayyor, ish(), None))
            except Exception as e:  # noqa: BLE001
                tozalash.xatoni_yoz()
                self.navbat.put((tayyor, None, e))

        threading.Thread(target=ishchi, daemon=True).start()
        return True

    def toxtat(self):
        self.toxtat_signal.set()
        self.holat("To'xtatilmoqda...")

    def _navbatni_tekshir(self):
        try:
            while True:
                tayyor, natija, xato = self.navbat.get_nowait()
                self.band_mi = False
                self.config(cursor="")
                self.jarayon_bar.stop()
                self.jarayon_bar.pack_forget()
                self.toxtat_tugma.pack_forget()
                if xato is not None:
                    self.holat("Xatolik yuz berdi.")
                    messagebox.showerror("Kutilmagan xatolik", f"{xato}\n\nBatafsil: {tozalash.XATO_LOG}")
                else:
                    self.holat("Tayyor")
                    tayyor(natija)
        except queue.Empty:
            pass
        if not self.band_mi and self.kutayotganlar:
            ish, tayyor, matn, toxtatsa = self.kutayotganlar.pop(0)
            self.fonda(ish, tayyor, matn, toxtatsa)
        self.after(100, self._navbatni_tekshir)

    def _kutilmagan_xato(self, turi, qiymat, tb):
        try:
            tozalash.ILOVA_PAPKA.mkdir(parents=True, exist_ok=True)
            with open(str(tozalash.XATO_LOG), "a", encoding="utf-8") as f:
                f.write(f"\n=== {time.strftime('%Y-%m-%d %H:%M:%S')} (oyna) ===\n")
                f.write("".join(traceback.format_exception(turi, qiymat, tb)))
        except OSError:
            pass
        messagebox.showerror("Kutilmagan xatolik", f"{qiymat}\n\nBatafsil: {tozalash.XATO_LOG}")

    # ------------------------------------------------------------ Davriy ish
    def _tik(self):
        try:
            if self.joriy:
                self.sahifalar[self.joriy].tik()
            self._avto_tekshir()
        finally:
            self.after(1500, self._tik)

    # --------------------------------------------------------- RAM tozalash
    def ram_tozala(self, tayyor, chuqur=True, jim=False):
        def tugadi(n):
            self.holat(f"RAM tozalandi: {ui.hajm(n['bushadi'])} bo'shatildi.")
            tayyor(n)

        return self.fonda(lambda: xotira.ramni_tozala(chuqur=chuqur), tugadi,
                          "Operativ xotira tozalanmoqda..." if not jim else "Avtomatik RAM tozalash...")

    def avto_yukla(self):
        self.avto_ram.set(SOZLAMA["avto_ram"])
        self.avto_foiz.set(SOZLAMA["avto_ram_foiz"])
        self.avto_daqiqa.set(SOZLAMA["avto_ram_daqiqa"])

    def avto_saqla(self):
        try:
            foiz = min(98, max(30, int(self.avto_foiz.get())))
            daqiqa = min(240, max(1, int(self.avto_daqiqa.get())))
        except (tk.TclError, ValueError):
            return
        SOZLAMA.update({"avto_ram": bool(self.avto_ram.get()), "avto_ram_foiz": foiz, "avto_ram_daqiqa": daqiqa})
        tozalash.sozlamalarni_saqla()
        self.avto_oxirgi = time.time()

    def _avto_tekshir(self):
        if not SOZLAMA["avto_ram"] or self.band_mi:
            return
        if time.time() - self.avto_oxirgi < SOZLAMA["avto_ram_daqiqa"] * 60:
            return
        self.avto_oxirgi = time.time()
        h = xotira.xotira_holati()
        if not h or h["foiz"] < SOZLAMA["avto_ram_foiz"]:
            self.avto_oxirgi_matn = (f"Oxirgi tekshiruv {time.strftime('%H:%M')}: RAM {h['foiz']:.0f}% — "
                                     f"tozalash shart emas." if h else "")
            return

        def tugadi(n):
            self.avto_oxirgi_matn = (f"Oxirgi avtomatik tozalash {time.strftime('%H:%M')}: "
                                     f"{ui.hajm(n['bushadi'])} bo'shatildi.")

        self.ram_tozala(tugadi, chuqur=True, jim=True)

    # ------------------------------------------------------------- Boshqalar
    def jarayonni_yop(self, pid, nom, keyin):
        if not messagebox.askyesno("Dasturni yopish", f"«{nom}» (PID {pid}) yopilsinmi?\n\n"
                                   "Saqlanmagan ma'lumotlar yo'qolishi mumkin!", icon="warning"):
            return

        def tugadi(natija):
            ok, xabar = natija
            (messagebox.showinfo if ok else messagebox.showerror)("Jarayon", xabar)
            keyin()

        self.fonda(lambda: monitor.jarayonni_toxtat(pid), tugadi, f"«{nom}» yopilmoqda...")

    def admin_qilib_och(self):
        if not WINDOWS:
            return
        if getattr(sys, "frozen", False):
            dastur, parametr = sys.executable, ""
        else:
            dastur = sys.executable  # konsol oynasi chiqmasligi uchun pythonw afzal
            if dastur.lower().endswith("python.exe") and os.path.exists(dastur[:-10] + "pythonw.exe"):
                dastur = dastur[:-10] + "pythonw.exe"
            parametr = f'"{Path(__file__).resolve()}"'
        natija = ctypes_shell_execute(dastur, parametr, str(LOYIHA_PAPKA))
        if natija > 32:
            self.destroy()
        else:
            messagebox.showinfo("Administrator", "Administrator huquqi berilmadi.")


def ctypes_shell_execute(dastur, parametr, papka):
    import ctypes
    return ctypes.windll.shell32.ShellExecuteW(None, "runas", dastur, parametr, papka, 1)


# ====================================================================== Ishga tushirish
def _dpi_sozla():
    if not WINDOWS:
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass


def _psutil_tayyorla(ildiz):
    """psutil bo'lmasa, o'rnatishni taklif qiladi. True — psutil tayyor."""
    if monitor.psutil is not None:
        return True
    if not messagebox.askyesno("psutil kerak", "Monitoring va jarayonlar uchun «psutil» kutubxonasi kerak, "
                               "lekin u o'rnatilmagan.\n\nHozir avtomatik o'rnatamizmi? (internet kerak)",
                               parent=ildiz):
        return False
    ildiz.config(cursor="watch")
    ildiz.update()
    try:
        kw = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}
        subprocess.run([python_konsol(), "-m", "pip", "install", "psutil"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kw)
        importlib.invalidate_caches()
        modul = importlib.import_module("psutil")
        monitor.psutil = modul
        xotira.psutil = modul
        return True
    except Exception as e:  # noqa: BLE001
        messagebox.showerror("psutil", f"O'rnatib bo'lmadi: {e}\n\nQo'lda: pip install psutil", parent=ildiz)
        return False
    finally:
        ildiz.config(cursor="")


def main():
    _dpi_sozla()
    tozalash.sozlamalarni_yukla()
    if monitor.psutil is None:
        vaqtincha = tk.Tk()
        vaqtincha.withdraw()
        _psutil_tayyorla(vaqtincha)
        vaqtincha.destroy()
    if monitor.psutil is not None:
        monitor.psutil.cpu_percent(None)  # birinchi o'lchov uchun
    ilova = Ilova()
    ilova.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
