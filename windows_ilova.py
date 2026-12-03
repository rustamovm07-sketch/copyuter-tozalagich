#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
windows_ilova.py — Kompyuter Tozalagichning grafik (oynali) Windows ilovasi.

Ishga tushirish:
    pythonw windows_ilova.py     — konsol oynasisiz
    python  windows_ilova.py
    windows_ilova.bat            — ikki marta bosish

Dastur faqat Administrator sifatida ishlaydi: oddiy foydalanuvchi huquqi bilan ochilsa,
Windows UAC oynasi orqali o'zini Administrator sifatida qayta ishga tushiradi.

Parametrlar:
    --kichik          oynasiz, faqat soat yonidagi ikonkada ishga tushadi (Windows bilan birga)
    --jim-tozalash    oynasiz xavfsiz tozalash va bildirishnoma (rejalashtirilgan vazifa uchun)
    --avtostart-yoq / --avtostart-ochir   Windows bilan birga ishga tushirishni yoqish/o'chirish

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

from tozalagich import (VERSIYA, asboblar, avtozagruzka, dublikat, monitor, rejalashtirish, skaner, tarmoq, tez,
                        tozalash, ui, xotira)
from tozalagich.tozalash import SOZLAMA

ui.rangsiz_qil()
WINDOWS = os.name == "nt"
LOYIHA_PAPKA = Path(__file__).resolve().parent
MUTEX_NOMI = "KompyuterTozalagich_Mutex"  # o'rnatuvchi (setup) ham shu nom bilan ochiq dasturni aniqlaydi
NUSXA_PORTI = 47613                       # ikkinchi nusxa birinchisiga «oynani och» deb xabar beradi


def manba(nisbiy):
    """Dastur bilan birga keladigan fayl (ikonka) yo'li — .exe ichida ham, oddiy ishga tushirishda ham."""
    asos = Path(getattr(sys, "_MEIPASS", LOYIHA_PAPKA))
    return asos / nisbiy
SHRIFT = "Segoe UI" if WINDOWS else "TkDefaultFont"
MONO = "Consolas" if WINDOWS else "TkFixedFont"

# ================================================================ Mavzular
PALITRALAR = {
    "yorug": {
        "fon": "#f3f4f6", "karta": "#ffffff", "chegara": "#e5e7eb", "maydon": "#ffffff",
        "tugma": "#e5e7eb", "tugma_hover": "#d1d5db", "pastki": "#e5e7eb",
        "yon": "#111827", "yon_hover": "#1f2937", "yon_matn": "#d1d5db", "yon_bolim": "#6b7280",
        "matn": "#111827", "kul": "#6b7280",
        "yashil": "#16a34a", "sariq": "#d97706", "qizil": "#dc2626",
    },
    "qorongi": {
        "fon": "#0f172a", "karta": "#1e293b", "chegara": "#334155", "maydon": "#0f172a",
        "tugma": "#334155", "tugma_hover": "#475569", "pastki": "#1e293b",
        "yon": "#020617", "yon_hover": "#1e293b", "yon_matn": "#cbd5e1", "yon_bolim": "#64748b",
        "matn": "#e2e8f0", "kul": "#94a3b8",
        "yashil": "#22c55e", "sariq": "#f59e0b", "qizil": "#ef4444",
    },
}
URGU_RANGLARI = {  # kalit: (asosiy, hover, nomi)
    "kok": ("#2563eb", "#1d4ed8", "Ko'k"),
    "yashil": ("#16a34a", "#15803d", "Yashil"),
    "binafsha": ("#7c3aed", "#6d28d9", "Binafsha"),
    "toq_sariq": ("#ea580c", "#c2410c", "To'q sariq"),
    "qizil": ("#e11d48", "#be123c", "Qizil"),
    "moviy": ("#0891b2", "#0e7490", "Moviy"),
}
RANG = {}
_OLCHAM = [1.0]


def _aralash(a, b, t):
    """a rangidan t ulush, b rangidan (1-t) ulush."""
    a, b = a.lstrip("#"), b.lstrip("#")
    q = [round(int(a[i:i + 2], 16) * t + int(b[i:i + 2], 16) * (1 - t)) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(q)


def mavzuni_qolla():
    """SOZLAMA dagi mavzu, asosiy rang va shrift o'lchamini RANG/sh() ga qo'llaydi."""
    qorongi = SOZLAMA.get("mavzu") == "qorongi"
    RANG.clear()
    RANG.update(PALITRALAR["qorongi" if qorongi else "yorug"])
    asosiy, hover, _ = URGU_RANGLARI.get(SOZLAMA.get("asosiy_rang"), URGU_RANGLARI["kok"])
    RANG["asosiy"] = asosiy
    RANG["asosiy_hover"] = hover
    RANG["yon_tanlangan"] = asosiy
    RANG["tanlov"] = _aralash(asosiy, RANG["karta"], 0.45 if qorongi else 0.18)
    RANG["asosiy_och"] = _aralash(asosiy, RANG["fon"], 0.45)
    _OLCHAM[0] = max(0.8, min(1.4, SOZLAMA.get("shrift", 100) / 100.0))


def sh(n, *uslub):
    """Foydalanuvchi tanlagan o'lchamga moslangan shrift."""
    return (SHRIFT, max(7, round(n * _OLCHAM[0])), *uslub)


def px(n):
    return int(round(n * _OLCHAM[0]))


mavzuni_qolla()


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
        for sabab, soni in n["xatolar"].most_common(3):
            qatorlar.append(f"   • {ui.son(soni)} ta — {sabab}")
    return "\n".join(qatorlar)


def natija_darajasi(n):
    return "ok" if n["ok"] and not n["xatolar"] else "ogoh" if n["ok"] or n["xatolar"] else "info"


def papkalar_matni(ildizlar):
    nomlar = [os.path.basename(p.rstrip("\\/")) or p for p in ildizlar]
    return ", ".join(nomlar) if len(nomlar) <= 6 else ", ".join(nomlar[:6]) + f" va yana {len(nomlar) - 6} ta"


def salomatlik_bali(qatorlar):
    """Salomatlik tahlili natijasidan 0–100 ball."""
    bal = 100 - sum(20 if d == "xavf" else 8 if d == "ogoh" else 0 for d, _ in qatorlar)
    return max(0, min(100, bal))


def ball_bahosi(bal):
    if bal >= 85:
        return "A'lo", RANG["yashil"]
    if bal >= 65:
        return "Yaxshi", RANG["yashil"]
    if bal >= 40:
        return "E'tibor kerak", RANG["sariq"]
    return "Yomon", RANG["qizil"]


def doira_chiz(k, olcham, foiz, matn, pastki, rang):
    """Aylana ko'rsatkich (RAM va salomatlik balli uchun)."""
    k.delete("all")
    q = olcham * 0.09
    k.create_oval(q, q, olcham - q, olcham - q, outline=RANG["chegara"], width=q)
    if foiz is not None and foiz >= 99.5:  # Tk deyarli to'liq yoyni noto'g'ri chizadi
        k.create_oval(q, q, olcham - q, olcham - q, outline=rang, width=q)
    elif foiz is not None and foiz > 0:
        k.create_arc(q, q, olcham - q, olcham - q, start=90, extent=-min(359.9, 3.6 * foiz), style="arc",
                     outline=rang, width=q)
    k.create_text(olcham / 2, olcham * 0.45, text=matn, font=(SHRIFT, int(olcham / 8), "bold"), fill=RANG["matn"])
    k.create_text(olcham / 2, olcham * 0.66, text=pastki, font=(SHRIFT, max(8, int(olcham / 20))), fill=RANG["kul"])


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
            self.tv.column(kalit, width=px(kenglik), minwidth=40, anchor=joy, stretch=(joy == "w"))
        sb = ttk.Scrollbar(self, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        self.tv.tag_configure("qizil", foreground=RANG["qizil"])
        self.tv.tag_configure("yashil", foreground=RANG["yashil"])
        self.tv.tag_configure("sariq", foreground=RANG["sariq"])
        self.tv.tag_configure("kul", foreground=RANG["kul"])
        self.tv.tag_configure("qalin", font=sh(10, "bold"))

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


class Aylanuvchi(tk.Frame):
    """Sichqoncha g'ildiragi bilan aylantiriladigan ramka (ichidagi vidjetlar `ichki` ga joylanadi)."""

    def __init__(self, ota, bg, chiziq=True):
        super().__init__(ota, bg=bg)
        self.kanvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.ichki = tk.Frame(self.kanvas, bg=bg)
        self._oyna = self.kanvas.create_window(0, 0, window=self.ichki, anchor="nw")
        if chiziq:
            sb = ttk.Scrollbar(self, orient="vertical", command=self.kanvas.yview)
            self.kanvas.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
        self.kanvas.pack(side="left", fill="both", expand=True)
        self.ichki.bind("<Configure>", lambda e: self.kanvas.configure(scrollregion=self.kanvas.bbox("all")))
        self.kanvas.bind("<Configure>", lambda e: self.kanvas.itemconfigure(self._oyna, width=e.width))

    def aylantir(self, delta):
        if self.ichki.winfo_reqheight() > self.kanvas.winfo_height():
            self.kanvas.yview_scroll(int(-delta / 120) or (-1 if delta > 0 else 1), "units")


class Bildirishnoma(tk.Toplevel):
    """Ekranning pastki o'ng burchagida chiqadigan, o'zi yopiladigan xabar (toast)."""
    faol = []

    def __init__(self, ota, sarlavha, matn, daraja="ok", bosilsa=None, vaqt=6000):
        super().__init__(ota)
        self.withdraw()
        self.overrideredirect(True)
        try:
            self.attributes("-topmost", True)
        except tk.TclError:
            pass
        rang = {"ok": RANG["yashil"], "ogoh": RANG["sariq"], "xavf": RANG["qizil"]}.get(daraja, RANG["asosiy"])
        belgi = {"ok": "✔", "ogoh": "⚠", "xavf": "✖"}.get(daraja, "ℹ")
        k = RANG["karta"]
        self.configure(bg=rang)
        ich = tk.Frame(self, bg=k, padx=14, pady=10)
        ich.pack(fill="both", expand=True, padx=(5, 0))
        yuqori = tk.Frame(ich, bg=k)
        yuqori.pack(fill="x")
        tk.Label(yuqori, text=f"{belgi}  {sarlavha}", font=sh(10, "bold"), fg=rang, bg=k).pack(side="left")
        x = tk.Label(yuqori, text="✕", font=sh(10), fg=RANG["kul"], bg=k, cursor="hand2")
        x.pack(side="right", padx=(12, 0))
        x.bind("<Button-1>", lambda e: self.yop())
        tk.Label(ich, text=matn, font=sh(9), fg=RANG["matn"], bg=k, wraplength=px(340),
                 justify="left").pack(anchor="w", pady=(4, 0))
        if bosilsa:
            tk.Label(ich, text="Ochish uchun bosing", font=sh(8), fg=RANG["kul"], bg=k).pack(anchor="w", pady=(4, 0))

            def bos(_e):
                self.yop()
                bosilsa()

            for w in (ich, *ich.winfo_children()):
                if w is not yuqori:
                    w.bind("<Button-1>", bos)
        self.update_idletasks()
        w = max(px(360), self.winfo_reqwidth())
        h = self.winfo_reqheight()
        Bildirishnoma.faol = [t for t in Bildirishnoma.faol if t.winfo_exists()]
        siljish = sum(t.winfo_height() + 10 for t in Bildirishnoma.faol)
        x0 = self.winfo_screenwidth() - w - 20
        y0 = self.winfo_screenheight() - h - 70 - siljish
        self.geometry(f"{w}x{h}+{x0}+{max(10, y0)}")
        Bildirishnoma.faol.append(self)
        self.deiconify()
        self._shaffoflik(0.0)
        self.after(vaqt, self.yop)

    def _shaffoflik(self, a):
        try:
            self.attributes("-alpha", a)
        except tk.TclError:
            return
        if a < 0.97:
            self.after(20, lambda: self._shaffoflik(a + 0.12))

    def yop(self):
        if self in Bildirishnoma.faol:
            Bildirishnoma.faol.remove(self)
        try:
            self.destroy()
        except tk.TclError:
            pass


def tugmalar_qatori(ota, **kw):
    f = ttk.Frame(ota, style=kw.pop("style", "Sahifa.TFrame"))
    f.pack(fill="x", **kw)
    return f


def matn_maydoni(ota, **kw):
    t = tk.Text(ota, relief="flat", bg=RANG["karta"], fg=RANG["matn"], insertbackground=RANG["matn"],
                padx=14, pady=12, highlightthickness=1, highlightbackground=RANG["chegara"],
                selectbackground=RANG["asosiy"], selectforeground="white", **kw)
    return t


def royxat_maydoni(ota, **kw):
    return tk.Listbox(ota, relief="flat", font=sh(10), highlightthickness=1, highlightbackground=RANG["chegara"],
                      bg=RANG["maydon"], fg=RANG["matn"], selectbackground=RANG["asosiy"],
                      selectforeground="white", activestyle="none", **kw)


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
            ttk.Label(self, text=self.izoh, style="Izoh.TLabel", wraplength=px(880),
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

    def amal(self, *parametr):
        """Boshqa sahifadan kelgan buyruq (masalan, «skanerlash»)."""

    def bildir(self, sarlavha, matn, daraja="info", **kw):
        self.ilova.bildir(sarlavha, matn, daraja, **kw)


# ----------------------------------------------------------------- Bosh sahifa
class BoshSahifa(Sahifa):
    sarlavha = "Bosh sahifa"
    izoh = "Kompyuteringiz holati bir qarashda. Ko'rsatkichlar har 1.5 soniyada yangilanadi."

    def qur(self):
        kartalar = ttk.Frame(self, style="Sahifa.TFrame")
        kartalar.pack(fill="x")

        sk = ttk.Frame(kartalar, style="Karta.TFrame", padding=(14, 10))
        sk.grid(row=0, column=0, sticky="nsew")
        ttk.Label(sk, text="Salomatlik balli", style="KartaNom.TLabel").pack(anchor="w")
        self.kanvas = tk.Canvas(sk, width=130, height=130, bg=RANG["karta"], highlightthickness=0)
        self.kanvas.pack(pady=(4, 0))
        self.baho = ttk.Label(sk, text="tahlil qilinmoqda...", style="KartaTafsil.TLabel")
        self.baho.pack()
        doira_chiz(self.kanvas, 130, None, "—", "ball", RANG["kul"])

        self.kartalar = {}
        for i, (kalit, nom) in enumerate([("cpu", "Protsessor (CPU)"), ("ram", "Xotira (RAM)"),
                                          ("disk", "Tizim diski")], start=1):
            k = Karta(kartalar, nom)
            k.grid(row=0, column=i, sticky="nsew", padx=(12, 0))
            kartalar.columnconfigure(i, weight=1, uniform="karta")
            self.kartalar[kalit] = k

        amallar = tugmalar_qatori(self, pady=(18, 6))
        ttk.Button(amallar, text="🚀  Bir bosishda tezlashtirish", style="Katta.TButton",
                   command=lambda: self.ilova.korsat("tezlash", "boshla")).pack(side="left")
        ttk.Button(amallar, text="⚡  RAM", command=self.ram).pack(side="left", padx=(12, 6))
        ttk.Button(amallar, text="🧹  Keraksiz fayllar",
                   command=lambda: self.ilova.korsat("keraksiz", "tizim")).pack(side="left")
        ttk.Button(amallar, text="🩺  Tahlil", command=self.tahlil).pack(side="left", padx=6)
        self.natija = ttk.Label(self, text="", style="Natija.TLabel", justify="left")
        self.natija.pack(anchor="w", pady=(4, 0))

        ttk.Label(self, text="Salomatlik tahlili", style="Bolim.TLabel").pack(anchor="w", pady=(12, 6))
        self.matn = matn_maydoni(self, height=8, wrap="word", font=sh(10))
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

    def _tahlil_keldi(self, qatorlar):
        self._matn_yoz(qatorlar)
        bal = salomatlik_bali(qatorlar)
        baho, rang = ball_bahosi(bal)
        doira_chiz(self.kanvas, 130, bal, str(bal), "/ 100", rang)
        self.baho.configure(text=baho)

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
        self.ilova.fonda(monitor.salomatlik_tahlili, self._tahlil_keldi, "Kompyuter tahlil qilinmoqda...",
                         navbatga=navbatga)

    def ram(self):
        def tugadi(n):
            self.natija.configure(text=ram_natija_matni(n).split("\n")[0]
                                  + ("   " + ram_ogohlar_matni(n) if n["xabarlar"] else ""))
            self.bildir("RAM tozalandi", ram_natija_matni(n), "ok" if n["bushadi"] else "info")

        self.ilova.ram_tozala(tugadi)


# --------------------------------------------------------------- Tezlashtirish
class TezlashSahifa(Sahifa):
    sarlavha = "Bir bosishda tezlashtirish"
    izoh = ("Bitta tugma bilan kompyuter yengillashadi. Shaxsiy fayllaringiz, parollar va brauzer tarixiga "
            "tegilmaydi — faqat xavfsiz deb belgilangan vaqtinchalik ma'lumotlar o'chiriladi.")
    QADAMLAR = [
        "⚡  Operativ xotira (RAM) bo'shatiladi — hech bir dastur yopilmaydi",
        "🗑  Vaqtinchalik fayllar, xato hisobotlari, DirectX/GPU va eskiz keshlari o'chiriladi",
        "🌐  DNS keshi yangilanadi — saytlar manzili qaytadan aniqlanadi",
        "🔋  (ixtiyoriy) quvvat rejimi «Yuqori unumdorlik»ga o'tkaziladi",
        "♻  (sozlamada yoqilgan bo'lsa) eskirgan karantin o'chiriladi",
    ]

    def qur(self):
        k = ttk.Frame(self, style="Karta.TFrame", padding=20)
        k.pack(fill="x")
        chap = ttk.Frame(k, style="KartaIchi.TFrame")
        chap.pack(side="left", fill="both", expand=True)
        ttk.Label(chap, text="Nima qilinadi:", style="KartaNom.TLabel").pack(anchor="w", pady=(0, 6))
        for q in self.QADAMLAR:
            ttk.Label(chap, text=q, style="Karta.TLabel").pack(anchor="w", pady=1)
        ong = ttk.Frame(k, style="KartaIchi.TFrame")
        ong.pack(side="right", padx=(16, 0))
        ttk.Button(ong, text="🚀  Tezlashtirish", style="Katta.TButton", command=self.boshla).pack(fill="x")
        self.quvvat = tk.BooleanVar(value=False)
        ttk.Checkbutton(ong, text="Quvvat rejimini ham o'zgartirish", variable=self.quvvat,
                        style="Karta.TCheckbutton").pack(anchor="w", pady=(10, 0))
        if WINDOWS and not admin_mi():
            ttk.Label(ong, text="Administrator rejimida RAM\nchuqurroq tozalanadi.",
                      style="KartaTafsil.TLabel").pack(anchor="w", pady=(6, 0))

        self.xulosa = ttk.Label(self, text="", style="Xulosa.TLabel")
        self.xulosa.pack(anchor="w", pady=(16, 6))
        self.jadval = Jadval(self, [("qadam", "Qadam", 240, "w"), ("holat", "Holati", 90, "center"),
                                    ("natija", "Natija", 560, "w")], balandlik=6, tanlash="none")
        self.jadval.pack(fill="both", expand=True)

    def amal(self, *parametr):
        if parametr and parametr[0] == "boshla":
            self.boshla()

    def boshla(self):
        quvvat = self.quvvat.get()
        self.xulosa.configure(text="Tezlashtirilmoqda...")
        self.ilova.fonda(lambda: rejalashtirish.tezlashtir(quvvat=quvvat, bosqich=self.ilova.fon_xabar),
                         self._tugadi, "Tezlashtirilmoqda...")

    def _tugadi(self, n):
        self.jadval.tozala()
        for nom, ok, matn in n["qadamlar"]:
            self.jadval.qosh([nom, "✔ bajarildi" if ok else "✖ xato", matn], tags=("yashil",) if ok else ("qizil",))
        matn = f"✔ Tayyor!  Diskda {ui.hajm(n['disk'])}, operativ xotirada {ui.hajm(n['ram'])} bo'shadi."
        self.xulosa.configure(text=matn)
        self.bildir("Kompyuter tezlashtirildi", matn[2:], "ok")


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
            q = ttk.Frame(b, style="KartaIchi.TFrame")
            q.pack(anchor="w", pady=(4, 0))
            ttk.Label(q, text="Hozir oddiy rejimdasiz.", style="KartaTafsil.TLabel").pack(side="left")
            ttk.Button(q, text="🛡  Administrator sifatida qayta ochish", style="Kichik.TButton",
                       command=self.ilova.admin_qilib_och).pack(side="left", padx=8)
        self.natija = ttk.Label(b, text="", style="KartaNatija.TLabel", wraplength=px(640), justify="left")
        self.natija.pack(anchor="w", pady=(12, 0))
        self.ogohlar = ttk.Label(b, text="", style="KartaOgoh.TLabel", wraplength=px(640), justify="left")
        self.ogohlar.pack(anchor="w", pady=(2, 8))

        ttk.Separator(b).pack(fill="x", pady=6)
        ttk.Label(b, text="Avtomatik tozalash", style="KartaNom.TLabel").pack(anchor="w")
        q = ttk.Frame(b, style="KartaIchi.TFrame")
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

    def tik(self):
        h = xotira.xotira_holati()
        if h:
            doira_chiz(self.kanvas, 200, h["foiz"], f"{h['foiz']:.0f}%", "band", foiz_rangi(h["foiz"]))
            self.malumot.configure(text=f"Jami: {ui.hajm(h['jami'])}\nBand: {ui.hajm(h['band'])}   "
                                        f"Bo'sh: {ui.hajm(h['bosh'])}")
        else:
            doira_chiz(self.kanvas, 200, None, "—", "", RANG["kul"])
        self.avto_holat.configure(text=self.ilova.avto_oxirgi_matn)

    def tozala(self):
        self.ilova.ram_tozala(self._tugadi, chuqur=self.chuqur.get())

    def _tugadi(self, n):
        self.natija.configure(text=ram_natija_matni(n))
        self.ogohlar.configure(text=ram_ogohlar_matni(n))
        self.bildir("RAM tozalandi", ram_natija_matni(n).split("\n")[0], "ok" if n["bushadi"] else "info")
        self.tik()
        self.jadvalni_yangila()

    def jadvalni_yangila(self):
        self.jadval.tozala()
        for pid, nom, rss in xotira.eng_kop_ram_yeyotganlar(25):
            self.jadval.qosh([pid, nom, ui.hajm(rss)], {"pid": pid, "ram": rss})

    def yop(self):
        tanlov = self.jadval.tanlangan()
        if not tanlov:
            self.bildir("Jarayon", "Avval ro'yxatdan dasturni tanlang.")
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
            self.bildir("psutil", "Bu bo'lim uchun psutil kutubxonasi kerak.", "ogoh")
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
            self.bildir("Jarayon", "Avval ro'yxatdan jarayonni tanlang.")
            return
        self.ilova.jarayonni_yop(self.jadval.xom[tanlov[0]]["pid"], self.jadval.tv.set(tanlov[0], "nom"),
                                 self.yangila)


# ------------------------------------------------------------ Keraksiz fayllar
class KeraksizSahifa(Sahifa):
    sarlavha = "Keraksiz fayllar"
    izoh = ("Vaqtinchalik fayllar, brauzer keshi, savat, eski jurnallar, DirectX/GPU keshi va boshqalar. "
            "Administrator rejimida Windows yangilanishlari keshi va tizim jurnallari ham qo'shiladi. "
            "Qatorni bosib belgilang. Brauzerdagi parollar, tarix va xatcho'plarga tegilmaydi.")

    def _skaner_tugmalari(self, t):
        ttk.Button(t, text="🖥  Tizim keraksizlarini skanerlash", style="Asosiy.TButton",
                   command=lambda: self.skanerla("tizim")).pack(side="left")
        ttk.Button(t, text="📁  Shaxsiy papkalarni skanerlash",
                   command=lambda: self.skanerla("papka")).pack(side="left", padx=6)
        ttk.Button(t, text="Boshqa papka...", command=self.boshqa_papka).pack(side="left")

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        self._skaner_tugmalari(t)

        p = tugmalar_qatori(self, side="bottom", pady=(10, 0))
        su = SOZLAMA["standart_usul"]
        self.usul = tk.StringVar(value=su if su != "aqlli" else "karantin")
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

    def amal(self, *parametr):
        if parametr:
            self.skanerla(parametr[0])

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
        su = SOZLAMA["standart_usul"]
        if su != "aqlli":
            self.usul.set(su)
        elif tanlangan:  # hammasi xavfsiz bo'lsa — butunlay o'chirish tavsiya etiladi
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
            self.bildir("Himoya", "Bu tizim papkasi yoki istisno — himoya uchun tekshirilmaydi.", "ogoh")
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
            self.jami.configure(text="Hech narsa topilmadi — kompyuteringiz toza!")

    def tozala(self):
        tanlangan = [(i, self.toifalar[i]) for i, b in self.belgi.items() if b]
        if not tanlangan:
            self.bildir("Tozalash", "Avval tozalanadigan toifalarni belgilang.")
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
            self.bildir("Tozalash tugadi", tozalash_natija_matni(n, usul), natija_darajasi(n))

        self.ilova.fonda(lambda: tozalash.fayllarni_tozala(fayllar, f"{self.sarlavha}: " + nomlar, usul),
                         tugadi, "Tozalanmoqda...")


class MaxfiylikSahifa(KeraksizSahifa):
    sarlavha = "Maxfiylik izlari"
    izoh = ("Kompyuterda qaysi fayllarni ochganingiz, qaysi dasturlarda nima qilganingiz haqidagi izlar: "
            "oxirgi fayllar ro'yxati, jump list, Office va Explorer keshlari. Fayllaringizning o'zi O'CHIRILMAYDI — "
            "faqat ular haqidagi yozuvlar tozalanadi.")

    def _skaner_tugmalari(self, t):
        ttk.Button(t, text="🕵  Izlarni qidirish", style="Asosiy.TButton",
                   command=lambda: self.skanerla("maxfiylik")).pack(side="left")

    def skanerla(self, tur="maxfiylik", ildizlar=None, navbatga=False):
        self.ilova.fonda(skaner.maxfiylik_skanerla, self._keldi, "Maxfiylik izlari qidirilmoqda...",
                         navbatga=navbatga)

    def birinchi_marta(self):
        self.skanerla(navbatga=True)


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
            messagebox.showwarning("Himoya", "Bu tizim papkasi yoki istisno — himoya uchun tekshirilmaydi.")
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
            self.bildir("Dublikatlar", f"{len(guruhlar)} ta guruh topildi; eng kattalari "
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
                self.bildir("Dublikat", "Har guruhda kamida bitta nusxa qolishi kerak.", "ogoh")
                return
            self.ochirilsin.add(iid)
        self._yangila()

    def tozala(self):
        fayllar = [self.fayl[i][1] for i in self.ochirilsin]
        if not fayllar:
            self.bildir("Dublikat", "O'chiriladigan nusxa yo'q.")
            return
        if not messagebox.askyesno("Karantin", f"{ui.son(len(fayllar))} ta ortiqcha nusxa "
                                   f"({ui.hajm(sum(f.hajm for f in fayllar))}) karantinga ko'chiriladi.\n\n"
                                   "Davom etamizmi?"):
            return

        def tugadi(n):
            self.bildir("Dublikatlar tozalandi", tozalash_natija_matni(n, "karantin"), natija_darajasi(n))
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
            self.bildir("Qiymat", "Iltimos, butun son kiriting.", "ogoh")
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
            self.bildir("Tozalash", "Avval ro'yxatdan fayllarni tanlang (Ctrl/Shift bilan bir nechtasini).")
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
            self.bildir("Tozalash tugadi", tozalash_natija_matni(n, usul), natija_darajasi(n))

        self.ilova.fonda(lambda: tozalash.fayllarni_tozala(fayllar, self.rejim.get(), usul), tugadi,
                         "Tozalanmoqda...")


# --------------------------------------------------------------- Papkalar hajmi
class PapkaYoli(ttk.Frame):
    """⬆ | yo'l | Tanlash... | C:\\ | [asosiy tugma] — papka tanlash qatori."""

    def __init__(self, ota, tugma_matni, bajar):
        super().__init__(ota, style="Sahifa.TFrame")
        self.bajar = bajar
        ttk.Button(self, text="⬆", width=3, command=self.yuqoriga).pack(side="left")
        self.yol = tk.StringVar(value=str(Path.home()))
        e = ttk.Entry(self, textvariable=self.yol)
        e.pack(side="left", fill="x", expand=True, padx=6)
        e.bind("<Return>", lambda ev: self.bajar())
        ttk.Button(self, text="Tanlash...", command=self.tanla).pack(side="left")
        if WINDOWS:
            ttk.Button(self, text="C:\\", command=lambda: self.ochil(os.environ.get("SystemDrive", "C:") + "\\")
                       ).pack(side="left", padx=4)
        ttk.Button(self, text=tugma_matni, style="Asosiy.TButton", command=self.bajar).pack(side="left", padx=4)

    def ochil(self, yol):
        self.yol.set(yol)
        self.bajar()

    def tanla(self):
        yol = filedialog.askdirectory(title="Papkani tanlang", initialdir=self.yol.get())
        if yol:
            self.ochil(os.path.normpath(yol))

    def yuqoriga(self):
        yol = os.path.abspath(self.yol.get())
        yuqori = os.path.dirname(yol)
        if yuqori and yuqori != yol:
            self.ochil(yuqori)

    def tekshir(self):
        """To'g'ri papka yo'li yoki None."""
        yol = os.path.abspath(os.path.expanduser(self.yol.get().strip().strip('"')))
        if not os.path.isdir(yol):
            messagebox.showwarning("Papka", "Bunday papka topilmadi.")
            return None
        self.yol.set(yol)
        return yol


class HajmSahifa(Sahifa):
    sarlavha = "Papkalar hajmi"
    izoh = "Diskda nima ko'p joy egallayotganini toping. Papkani ikki marta bosib ichiga kiring."

    def qur(self):
        self.papka = PapkaYoli(self, "📊  Tahlil qilish", self.tahlil)
        self.papka.pack(fill="x", pady=(0, 8))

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

    def tahlil(self):
        yol = self.papka.tekshir()
        if not yol:
            return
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
            self.papka.ochil(x["yol"])

    def explorer(self):
        tanlov = self.jadval.tanlangan()
        x = self.yozuvlar.get(tanlov[0]) if tanlov else None
        papkani_ochish(x["yol"] if x and x["papka"] else self.papka.yol.get())


# ---------------------------------------------------------------- Fayl turlari
class TurlarSahifa(Sahifa):
    sarlavha = "Fayl turlari tahlili"
    izoh = "Papkadagi joyni nimalar egallayotganini ko'ring: videolar, rasmlar, arxivlar, dasturlar va boshqalar."
    RANGLAR = ["#2563eb", "#16a34a", "#d97706", "#7c3aed", "#dc2626", "#0891b2", "#db2777", "#65a30d", "#6b7280"]

    def qur(self):
        self.papka = PapkaYoli(self, "🧩  Tahlil qilish", self.tahlil)
        self.papka.pack(fill="x", pady=(0, 10))
        self.jami = ttk.Label(self, text="", style="Natija.TLabel")
        self.jami.pack(anchor="w", pady=(0, 8))
        asosiy = ttk.Frame(self, style="Sahifa.TFrame")
        asosiy.pack(fill="both", expand=True)
        k = ttk.Frame(asosiy, style="Karta.TFrame", padding=12)
        k.pack(side="left", fill="both", expand=True)
        ttk.Label(k, text="Turlar bo'yicha", style="KartaNom.TLabel").pack(anchor="w")
        self.kanvas = tk.Canvas(k, bg=RANG["karta"], highlightthickness=0, height=300)
        self.kanvas.pack(fill="both", expand=True, pady=(6, 0))
        self.kanvas.bind("<Configure>", lambda e: self._chiz())
        ong = ttk.Frame(asosiy, style="Sahifa.TFrame")
        ong.pack(side="left", fill="both", padx=(12, 0))
        ttk.Label(ong, text="Eng katta kengaytmalar", style="Qalin.TLabel").pack(anchor="w", pady=(0, 4))
        self.jadval = Jadval(ong, [("ext", "Kengaytma", 130, "w"), ("hajm", "Hajmi", 100, "e"),
                                   ("soni", "Fayllar", 90, "e")], balandlik=14, tanlash="none")
        self.jadval.pack(fill="both", expand=True)
        self.malumot = None

    def tahlil(self):
        yol = self.papka.tekshir()
        if not yol:
            return
        toxtat = self.ilova.toxtat_signal
        self.ilova.fonda(lambda: asboblar.fayl_turlari(yol, toxtat=toxtat.is_set), self._keldi,
                         f"Fayl turlari hisoblanmoqda: {yol} ...", toxtatsa_boladi=True)

    def _keldi(self, m):
        self.malumot = m
        self.jami.configure(text=f"Jami: {ui.hajm(m['jami'])}, {ui.son(sum(t['soni'] for t in m['turlar']))} ta fayl")
        self.jadval.tozala()
        for ext, hajm, soni in m["kengaytmalar"]:
            self.jadval.qosh(["." + ext if not ext.startswith("(") else ext, ui.hajm(hajm), ui.son(soni)],
                             {"hajm": hajm, "soni": soni})
        self._chiz()

    def _chiz(self):
        k = self.kanvas
        k.delete("all")
        if not self.malumot or not self.malumot["turlar"]:
            k.create_text(20, 20, anchor="nw", text="Papkani tanlab «Tahlil qilish» tugmasini bosing.",
                          fill=RANG["kul"], font=sh(10))
            return
        kenglik = max(300, k.winfo_width())
        jami = self.malumot["jami"] or 1
        eng = self.malumot["turlar"][0]["hajm"] or 1
        nom_k, qator = px(120), px(34)
        bar_k = kenglik - nom_k - px(190)
        for i, t in enumerate(self.malumot["turlar"]):
            y = 8 + i * qator
            rang = self.RANGLAR[i % len(self.RANGLAR)]
            k.create_text(0, y + qator / 2 - 4, anchor="w", text=t["tur"], fill=RANG["matn"], font=sh(10, "bold"))
            k.create_rectangle(nom_k, y + 2, nom_k + bar_k, y + qator - 10, fill=RANG["chegara"], outline="")
            k.create_rectangle(nom_k, y + 2, nom_k + max(3, bar_k * t["hajm"] / eng), y + qator - 10,
                               fill=rang, outline="")
            k.create_text(nom_k + bar_k + 10, y + qator / 2 - 4, anchor="w", fill=RANG["kul"], font=sh(9),
                          text=f"{ui.hajm(t['hajm'])}  ({t['hajm'] * 100 / jami:.0f}%)")
        k.configure(height=8 + len(self.malumot["turlar"]) * qator)


# ----------------------------------------------------------------- Maydalagich
class MaydalashSahifa(Sahifa):
    sarlavha = "Fayl maydalagich"
    izoh = ("Maxfiy fayllarni qayta tiklab BO'LMAYDIGAN qilib o'chiradi: fayl ustiga bir necha marta tasodifiy "
            "ma'lumot yoziladi, nomi o'zgartiriladi va keyin o'chiriladi. Maxsus dasturlar ham uni tiklay olmaydi. "
            "Diqqat: bu amalni ortga qaytarib bo'lmaydi!")
    OTISHLAR = {"1 marta — tez": 1, "3 marta — tavsiya etiladi": 3, "7 marta — eng ishonchli": 7}

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        ttk.Button(t, text="📄  Fayl qo'shish...", command=self.fayl_qosh).pack(side="left")
        ttk.Button(t, text="📁  Papka qo'shish...", command=self.papka_qosh).pack(side="left", padx=6)
        ttk.Button(t, text="Olib tashlash", command=self.olib_tashla).pack(side="left")
        ttk.Button(t, text="Ro'yxatni tozalash", command=self.hammasini_ol).pack(side="left", padx=6)

        p = tugmalar_qatori(self, side="bottom", pady=(10, 0))
        ttk.Label(p, text="Ustidan yozish:", style="Sahifa.TLabel").pack(side="left")
        self.otish = tk.StringVar(value=list(self.OTISHLAR)[1])
        ttk.Combobox(p, textvariable=self.otish, values=list(self.OTISHLAR), state="readonly",
                     width=26).pack(side="left", padx=6)
        ttk.Button(p, text="🔥  Butunlay yo'q qilish", style="Xavfli.TButton",
                   command=self.maydala).pack(side="right")
        self.jami = ttk.Label(p, text="", style="Natija.TLabel")
        self.jami.pack(side="right", padx=12)
        ttk.Label(self, text="ℹ SSD disklarda texnik sabablarga ko'ra (TRIM, wear-levelling) 100% kafolat yo'q, "
                             "lekin oddiy o'chirishdan ancha ishonchli.", style="Izoh.TLabel").pack(
            side="bottom", anchor="w", pady=(6, 0))
        self.jadval = Jadval(self, [("yol", "Fayl yoki papka", 640, "w"), ("turi", "Turi", 80, "w"),
                                    ("hajm", "Hajmi", 110, "e")], balandlik=14)
        self.jadval.pack(fill="both", expand=True)
        self.yollar = {}
        self._hisobla()

    def _qosh(self, yollar):
        rad = 0
        mavjud = set(self.yollar.values())
        for y in yollar:
            y = os.path.normpath(y)
            if y in mavjud:
                continue
            if tozalash.himoyalangan_mi(y):
                rad += 1
                continue
            papka = os.path.isdir(y)
            try:
                if not papka:
                    hajm = os.path.getsize(y)
                elif tez.MAVJUD:
                    hajm = tez.papka_hajmi(y, tozalash.himoya_royxati(), tozalash.RUXSAT_ILDIZLARI)[0]
                else:
                    hajm = sum(os.path.getsize(os.path.join(r, n)) for r, _, ns in os.walk(y) for n in ns)
            except OSError:
                hajm = 0
            iid = self.jadval.qosh([y, "papka" if papka else "fayl", ui.hajm(hajm)], {"hajm": hajm})
            self.yollar[iid] = y
        if rad:
            self.bildir("Himoya", f"{rad} ta tizim fayli yoki istisno ro'yxatga qo'shilmadi.", "ogoh")
        self._hisobla()

    def _hisobla(self):
        jami = sum(self.jadval.xom.get(i, {}).get("hajm", 0) for i in self.yollar)
        self.jami.configure(text=f"{len(self.yollar)} ta element, {ui.hajm(jami)}" if self.yollar else "")

    def fayl_qosh(self):
        self._qosh(filedialog.askopenfilenames(title="Maydalanadigan fayllar"))

    def papka_qosh(self):
        yol = filedialog.askdirectory(title="Maydalanadigan papka")
        if yol:
            self._qosh([yol])

    def olib_tashla(self):
        for iid in self.jadval.tanlangan():
            self.jadval.tv.delete(iid)
            self.yollar.pop(iid, None)
        self._hisobla()

    def hammasini_ol(self):
        self.jadval.tozala()
        self.yollar.clear()
        self._hisobla()

    def maydala(self):
        if not self.yollar:
            self.bildir("Maydalagich", "Avval fayl yoki papka qo'shing.")
            return
        yollar = list(self.yollar.values())
        if not messagebox.askyesno("Butunlay yo'q qilish",
                                   f"{len(yollar)} ta element QAYTA TIKLAB BO'LMAYDIGAN qilib o'chiriladi.\n"
                                   "Karantinga ham tushmaydi!\n\nIshonchingiz komilmi?", icon="warning"):
            return
        otish = self.OTISHLAR[self.otish.get()]
        fx = self.ilova.fon_xabar

        def tugadi(n):
            self.hammasini_ol()
            self.bildir("Maydalash tugadi", tozalash_natija_matni(n, "butunlay"), natija_darajasi(n))

        self.ilova.fonda(lambda: asboblar.maydalash(yollar, otish, progress=lambda i, j: fx(
            f"Maydalanmoqda: {ui.son(i)} / {ui.son(j)} ta fayl...")), tugadi, "Maydalanmoqda...")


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
            self.bildir("Avtozagruzka", "Avval ro'yxatdan dasturni tanlang.")
            return
        if not avtozagruzka.ozgartirish_mumkinmi():
            self.bildir("Avtozagruzka", "Bu tizimda ro'yxat faqat ko'rish uchun.")
            return
        e = self.elementlar[tanlov[0]]
        yangi = not e["yoqilgan"]
        amal = "yoqilsinmi" if yangi else "o'chirilsinmi"
        if not messagebox.askyesno("Avtozagruzka", f"«{e['nom']}» avtozagruzkada {amal}?"):
            return
        ok, xabar = avtozagruzka.holatini_ozgartir(e, yangi)
        self.bildir("Avtozagruzka", xabar, "ok" if ok else "xavf")
        self.yangila()


# ------------------------------------------------------------ O'rnatilgan dasturlar
class DasturlarSahifa(Sahifa):
    sarlavha = "O'rnatilgan dasturlar"
    izoh = ("Kompyuterdagi barcha dasturlar, hajmi va o'rnatilgan sanasi bilan. Ishlatmaydigan dasturlarni "
            "o'chirib, disk va RAMni bo'shating. O'chirish dasturning o'z o'chirish oynasi orqali bajariladi.")

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        ttk.Label(t, text="Qidirish:", style="Sahifa.TLabel").pack(side="left")
        self.qidiruv = tk.StringVar()
        self.qidiruv.trace_add("write", lambda *a: self._toldir())
        ttk.Entry(t, textvariable=self.qidiruv, width=30).pack(side="left", padx=6)
        ttk.Button(t, text="↻  Yangilash", command=self.yangila).pack(side="left", padx=4)
        self.soni = ttk.Label(t, text="", style="Izoh.TLabel")
        self.soni.pack(side="right")

        p = tugmalar_qatori(self, side="bottom", pady=(10, 0))
        ttk.Button(p, text="🗑  Tanlangan dasturni o'chirish", style="Asosiy.TButton",
                   command=self.ochir).pack(side="left")
        ttk.Button(p, text="📂  Joylashuvini ochish", command=self.joyi).pack(side="left", padx=8)
        if WINDOWS:
            ttk.Button(p, text="⚙  Windows «Ilovalar» sozlamasi",
                       command=lambda: os.startfile("ms-settings:appsfeatures")).pack(side="left")
        self.jadval = Jadval(self, [("nom", "Dastur", 330, "w"), ("versiya", "Versiya", 120, "w"),
                                    ("nashriyot", "Nashriyot", 220, "w"), ("sana", "O'rnatilgan", 110, "w"),
                                    ("hajm", "Hajmi", 100, "e")], balandlik=18, tanlash="browse")
        self.jadval.pack(fill="both", expand=True)
        self.jadval.tv.bind("<Double-1>", lambda e: self.joyi())
        self.royxat = []
        self.dasturlar = {}

    def birinchi_marta(self):
        self.yangila(navbatga=True)

    def yangila(self, navbatga=False):
        self.ilova.fonda(asboblar.ornatilgan_dasturlar, self._keldi, "Dasturlar ro'yxati o'qilmoqda...",
                         navbatga=navbatga)

    def _keldi(self, royxat):
        self.royxat = royxat
        self._toldir()

    def _toldir(self):
        matn = self.qidiruv.get().strip().lower()
        self.jadval.tozala()
        self.dasturlar.clear()
        n = 0
        for d in self.royxat:
            if matn and matn not in d["nom"].lower() and matn not in d["nashriyot"].lower():
                continue
            n += 1
            iid = self.jadval.qosh([d["nom"], d["versiya"], d["nashriyot"], d["sana"],
                                    ui.hajm(d["hajm"]) if d["hajm"] else "—"],
                                   {"hajm": d["hajm"], "sana": d["sana"]})
            self.dasturlar[iid] = d
        jami = sum(d["hajm"] for d in self.royxat)
        self.soni.configure(text=f"{n} / {len(self.royxat)} ta dastur  •  ma'lum hajm: {ui.hajm(jami)}")

    def _tanlangan(self):
        tanlov = self.jadval.tanlangan()
        if not tanlov:
            self.bildir("Dasturlar", "Avval ro'yxatdan dasturni tanlang.")
            return None
        return self.dasturlar[tanlov[0]]

    def ochir(self):
        d = self._tanlangan()
        if d and messagebox.askyesno("Dasturni o'chirish", f"«{d['nom']}» o'chirilsinmi?\n\n"
                                     "Dasturning o'z o'chirish oynasi ochiladi."):
            ok, xabar = asboblar.dasturni_ochir(d)
            self.bildir("Dasturni o'chirish", xabar + ("\nTugagach «Yangilash»ni bosing." if ok else ""),
                        "ok" if ok else "xavf")

    def joyi(self):
        d = self._tanlangan()
        if d:
            if d["joy"] and os.path.isdir(d["joy"]):
                papkani_ochish(d["joy"])
            else:
                self.bildir("Dasturlar", "Bu dastur o'rnatilgan papkani ko'rsatmagan.")


# ----------------------------------------------------------------- Jarayonlar va boshqa
class DiskSahifa(Sahifa):
    sarlavha = "Disk salomatligi"
    izoh = ("Qattiq disklar va SSD holati (SMART), harorati va eskirish darajasi. Disk «Ogohlantirish» yoki "
            "«Nosoz» holatda bo'lsa — muhim fayllaringizdan zudlik bilan zaxira nusxa oling!")

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        ttk.Button(t, text="↻  Tekshirish", style="Asosiy.TButton", command=self.yangila).pack(side="left")
        if WINDOWS:
            ttk.Button(t, text="🧽  Windows disk tozalash (cleanmgr)",
                       command=lambda: subprocess.Popen(["cleanmgr.exe"])).pack(side="left", padx=8)
        self.xulosa = ttk.Label(self, text="", style="Xulosa.TLabel")
        self.xulosa.pack(anchor="w", pady=(4, 8))
        ttk.Label(self, text="Fizik disklar", style="Bolim.TLabel").pack(anchor="w", pady=(0, 6))
        self.disklar = Jadval(self, [("nom", "Disk", 300, "w"), ("turi", "Turi", 70, "center"),
                                     ("ulanish", "Ulanish", 80, "center"), ("hajm", "Hajmi", 100, "e"),
                                     ("holat", "Holati", 120, "w"), ("harorat", "Harorat", 80, "e"),
                                     ("eskirish", "Eskirish", 80, "e"), ("soat", "Ishlagan", 100, "e")],
                              balandlik=4, tanlash="none")
        self.disklar.pack(fill="x")
        if WINDOWS and not admin_mi():
            ttk.Label(self, text="ℹ Harorat, eskirish va ishlagan soat ko'pincha faqat Administrator rejimida "
                                 "ko'rinadi.", style="Izoh.TLabel").pack(anchor="w", pady=(4, 0))
        ttk.Label(self, text="Bo'limlar (mantiqiy disklar)", style="Bolim.TLabel").pack(anchor="w", pady=(16, 6))
        self.bolimlar = Jadval(self, [("disk", "Disk", 120, "w"), ("fs", "Fayl tizimi", 90, "w"),
                                      ("jami", "Jami", 100, "e"), ("band", "Band", 100, "e"),
                                      ("bosh", "Bo'sh", 100, "e"), ("ulush", "To'lganlik", 300, "w")],
                               balandlik=6, tanlash="none")
        self.bolimlar.pack(fill="both", expand=True)

    def birinchi_marta(self):
        self.yangila(navbatga=True)

    def yangila(self, navbatga=False):
        def ish():
            return asboblar.disk_salomatligi(), (monitor._disklar() if monitor.psutil else [])

        self.ilova.fonda(ish, self._keldi, "Disklar tekshirilmoqda...", navbatga=navbatga)

    def _keldi(self, natija):
        disklar, bolimlar = natija
        self.disklar.tozala()
        teglar = {"ok": "yashil", "ogoh": "sariq", "xavf": "qizil"}
        for d in disklar:
            self.disklar.qosh([d["nom"], d["turi"], d["ulanish"], ui.hajm(d["hajm"]), d["holat"],
                               f"{d['harorat']}°C" if d["harorat"] else "—",
                               f"{d['eskirish']}%" if d["eskirish"] is not None else "—",
                               f"{ui.son(d['soat'])} soat" if d["soat"] else "—"],
                              {"hajm": d["hajm"]}, tags=(teglar.get(d["daraja"], "kul"),))
        yomon = [d for d in disklar if d["daraja"] in ("ogoh", "xavf")]
        if not disklar:
            self.xulosa.configure(text="Disk ma'lumotini olib bo'lmadi (faqat Windows 8+ da ishlaydi).")
        elif yomon:
            self.xulosa.configure(text=f"⚠ {len(yomon)} ta diskda muammo bor — fayllaringizni zaxiralang!")
        else:
            self.xulosa.configure(text=f"✔ Barcha {len(disklar)} ta disk sog'lom.")
        self.bolimlar.tozala()
        for mount, fs, u in bolimlar:
            ulush = "█" * int(round(u.percent / 5)) + "░" * (20 - int(round(u.percent / 5))) + f"  {u.percent:.0f}%"
            self.bolimlar.qosh([mount, fs, ui.hajm(u.total), ui.hajm(u.used), ui.hajm(u.free), ulush],
                               {"jami": u.total, "band": u.used, "bosh": u.free, "ulush": u.percent},
                               tags=("qizil",) if u.percent >= 90 else ("sariq",) if u.percent >= 80 else ())


class InternetSahifa(Sahifa):
    sarlavha = "Internet va tarmoq"
    izoh = ("Internet tezligi, mashhur saytlargacha kechikish (ping), DNS keshini tozalash va IP manzillar. "
            "Tarmoqqa faqat siz tugmani bosganingizda murojaat qilinadi.")

    def qur(self):
        kartalar = ttk.Frame(self, style="Sahifa.TFrame")
        kartalar.pack(fill="x")
        for i in range(3):
            kartalar.columnconfigure(i, weight=1, uniform="k")

        k1 = ttk.Frame(kartalar, style="Karta.TFrame", padding=16)
        k1.grid(row=0, column=0, sticky="nsew")
        ttk.Label(k1, text="Yuklab olish tezligi", style="KartaNom.TLabel").pack(anchor="w")
        self.tezlik = ttk.Label(k1, text="— Mbit/s", style="KartaQiymat.TLabel")
        self.tezlik.pack(anchor="w", pady=(2, 2))
        self.tezlik_izoh = ttk.Label(k1, text="Cloudflare serveri orqali o'lchanadi", style="KartaTafsil.TLabel",
                                     wraplength=px(240), justify="left")
        self.tezlik_izoh.pack(anchor="w")
        ttk.Button(k1, text="▶  Tezlikni o'lchash", style="Asosiy.TButton",
                   command=self.tezlik_olch).pack(anchor="w", pady=(10, 0))

        k2 = ttk.Frame(kartalar, style="Karta.TFrame", padding=16)
        k2.grid(row=0, column=1, sticky="nsew", padx=12)
        ttk.Label(k2, text="IP manzillar", style="KartaNom.TLabel").pack(anchor="w")
        self.ip = ttk.Label(k2, text="", style="Karta.TLabel", justify="left", wraplength=px(250))
        self.ip.pack(anchor="w", pady=(4, 0))
        ttk.Button(k2, text="🌍  Tashqi IPni aniqlash", style="Kichik.TButton",
                   command=self.tashqi_ip).pack(anchor="w", pady=(10, 0))

        k3 = ttk.Frame(kartalar, style="Karta.TFrame", padding=16)
        k3.grid(row=0, column=2, sticky="nsew")
        ttk.Label(k3, text="DNS keshi", style="KartaNom.TLabel").pack(anchor="w")
        ttk.Label(k3, text="Ba'zi saytlar ochilmay qolsa yoki eski manzilga ketsa — DNS keshini tozalang.",
                  style="KartaTafsil.TLabel", justify="left", wraplength=px(230)).pack(anchor="w", pady=(4, 0))
        ttk.Button(k3, text="🧹  DNS keshini tozalash", style="Kichik.TButton",
                   command=self.dns).pack(anchor="w", pady=(10, 0))

        t = tugmalar_qatori(self, pady=(18, 6))
        ttk.Label(t, text="Saytlargacha kechikish (ping)", style="Bolim.TLabel").pack(side="left")
        ttk.Button(t, text="▶  Tekshirish", command=self.ping).pack(side="left", padx=12)
        self.ping_xulosa = ttk.Label(t, text="", style="Natija.TLabel")
        self.ping_xulosa.pack(side="left")
        self.jadval = Jadval(self, [("nom", "Sayt", 160, "w"), ("xost", "Manzil", 240, "w"),
                                    ("dns", "DNS", 90, "e"), ("ping", "Ping", 90, "e"),
                                    ("baho", "Baho", 160, "w")], balandlik=6, tanlash="none")
        self.jadval.pack(fill="both", expand=True)
        self._ip_yoz(None)

    def birinchi_marta(self):
        self.ilova.fonda(lambda: tarmoq.ip_malumoti(tashqi=False), self._ip_yoz, "Tarmoq ma'lumoti o'qilmoqda...",
                         navbatga=True)

    def _ip_yoz(self, m):
        if not m:
            self.ip.configure(text="...")
            return
        lokal = "\n".join(m["lokal"][:4]) or "—"
        matn = f"Kompyuter: {m['kompyuter']}\nLokal:\n{lokal}"
        if m.get("tashqi"):
            matn += f"\nTashqi: {m['tashqi']}"
        self.ip.configure(text=matn)

    def tashqi_ip(self):
        def tugadi(m):
            self._ip_yoz(m)
            if not m["tashqi"]:
                self.bildir("Tashqi IP", "Aniqlab bo'lmadi — internet ulanishini tekshiring.", "ogoh")

        self.ilova.fonda(tarmoq.ip_malumoti, tugadi, "Tashqi IP aniqlanmoqda...")

    def tezlik_olch(self):
        def tugadi(n):
            if "xato" in n:
                self.tezlik.configure(text="— Mbit/s")
                self.tezlik_izoh.configure(text=n["xato"])
                self.bildir("Internet tezligi", n["xato"], "xavf")
                return
            baho = "a'lo" if n["mbit"] >= 100 else "yaxshi" if n["mbit"] >= 25 else "o'rtacha" if n["mbit"] >= 8 else "sekin"
            self.tezlik.configure(text=f"{n['mbit']:.1f} Mbit/s")
            self.tezlik_izoh.configure(text=f"{ui.hajm(n['bayt'])} — {n['soniya']:.1f} s  •  {baho}  "
                                            f"(≈ {n['mbit'] / 8:.1f} MB/s)")

        self.ilova.fonda(tarmoq.yuklash_tezligi, tugadi, "Internet tezligi o'lchanmoqda (~25 MB yuklanadi)...")

    def ping(self):
        def tugadi(natija):
            self.jadval.tozala()
            pinglar = []
            for x in natija:
                b = tarmoq.baho(x["ping_ms"])
                if x["ping_ms"] is not None:
                    pinglar.append(x["ping_ms"])
                teg = "qizil" if x["ping_ms"] is None or b == "sekin" else "sariq" if b == "o'rtacha" else "yashil"
                self.jadval.qosh([x["nom"], x["xost"], f"{x['dns_ms']:.0f} ms" if x["dns_ms"] is not None else "—",
                                  f"{x['ping_ms']:.0f} ms" if x["ping_ms"] is not None else "—", b],
                                 {"dns": x["dns_ms"] or 0, "ping": x["ping_ms"] or 1e9}, tags=(teg,))
            if pinglar:
                o = sum(pinglar) / len(pinglar)
                self.ping_xulosa.configure(text=f"O'rtacha {o:.0f} ms — {tarmoq.baho(o)}",
                                           foreground=RANG["yashil"] if o < 100 else RANG["sariq"])
            else:
                self.ping_xulosa.configure(text="✖ Internetga ulanish yo'q.", foreground=RANG["qizil"])

        self.ilova.fonda(tarmoq.internet_testi, tugadi, "Saytlargacha kechikish o'lchanmoqda...")

    def dns(self):
        self.ilova.fonda(tarmoq.dns_tozala, lambda r: self.bildir("DNS keshi", r[1], "ok" if r[0] else "xavf"),
                         "DNS keshi tozalanmoqda...")


class QuvvatSahifa(Sahifa):
    sarlavha = "Quvvat rejimi"
    izoh = ("Windows quvvat rejimi protsessor tezligiga bevosita ta'sir qiladi. «Yuqori unumdorlik» — o'yinlar "
            "va og'ir dasturlar uchun; «Quvvatni tejash» — batareyani uzoqroq ishlatish uchun.")

    def qur(self):
        k = ttk.Frame(self, style="Karta.TFrame", padding=16)
        k.pack(fill="x")
        ttk.Label(k, text="Batareya", style="KartaNom.TLabel").pack(anchor="w")
        self.batareya = ttk.Label(k, text="—", style="Karta.TLabel")
        self.batareya.pack(anchor="w", pady=(4, 0))

        t = tugmalar_qatori(self, pady=(16, 8))
        ttk.Button(t, text="✔  Tanlanganni yoqish", style="Asosiy.TButton", command=self.yoq).pack(side="left")
        ttk.Button(t, text="⚡  Yuqori unumdorlik", command=lambda: self._tanla(asboblar.YUQORI_UNUMDORLIK)
                   ).pack(side="left", padx=8)
        ttk.Button(t, text="↻  Yangilash", command=self.yangila).pack(side="left")
        self.jadval = Jadval(self, [("nom", "Quvvat rejimi", 360, "w"), ("holat", "Holati", 140, "w"),
                                    ("guid", "GUID", 320, "w")], balandlik=8, tanlash="browse")
        self.jadval.pack(fill="both", expand=True)
        self.jadval.tv.bind("<Double-1>", lambda e: self.yoq())
        self.rejimlar = {}

    def birinchi_marta(self):
        self.yangila(navbatga=True)

    def tik(self):
        try:
            b = monitor.psutil.sensors_battery() if monitor.psutil else None
        except Exception:  # noqa: BLE001
            b = None
        if not b:
            self.batareya.configure(text="Batareya yo'q (stol kompyuteri) yoki ma'lumot olinmadi.")
            return
        holat = "quvvatlanmoqda 🔌" if b.power_plugged else "batareyadan ishlamoqda 🔋"
        qoldi = ""
        if not b.power_plugged and b.secsleft and b.secsleft > 0:
            qoldi = f"  •  taxminan {ui.davomiylik(b.secsleft)} yetadi"
        self.batareya.configure(text=f"{b.percent:.0f}% — {holat}{qoldi}")

    def yangila(self, navbatga=False):
        self.tik()
        self.ilova.fonda(asboblar.quvvat_rejimlari, self._keldi, "Quvvat rejimlari o'qilmoqda...",
                         navbatga=navbatga)

    def _keldi(self, royxat):
        self.jadval.tozala()
        self.rejimlar.clear()
        for r in royxat:
            iid = self.jadval.qosh([r["nom"], "✔ faol" if r["faol"] else "", r["guid"]],
                                   tags=("yashil", "qalin") if r["faol"] else ())
            self.rejimlar[iid] = r
        if not royxat:
            self.bildir("Quvvat rejimi", "Quvvat rejimlarini o'qib bo'lmadi.", "ogoh")

    def yoq(self):
        tanlov = self.jadval.tanlangan()
        if not tanlov:
            self.bildir("Quvvat rejimi", "Avval ro'yxatdan rejimni tanlang.")
            return
        self._tanla(self.rejimlar[tanlov[0]]["guid"])

    def _tanla(self, guid):
        def tugadi(r):
            self.bildir("Quvvat rejimi", r[1], "ok" if r[0] else "xavf")
            self.yangila()

        self.ilova.fonda(lambda: asboblar.quvvat_rejimini_tanla(guid), tugadi, "Quvvat rejimi o'zgartirilmoqda...")


class TiklashSahifa(Sahifa):
    sarlavha = "Tizimni tiklash nuqtasi"
    izoh = ("Katta o'zgarishlardan (dastur o'rnatish, drayver yangilash, chuqur tozalash) oldin tiklash nuqtasi "
            "yarating. Biror narsa buzilsa, Windowsni shu holatga qaytarish mumkin — shaxsiy fayllaringiz "
            "o'zgarmaydi.")

    def qur(self):
        k = ttk.Frame(self, style="Karta.TFrame", padding=18)
        k.pack(fill="x")
        ttk.Label(k, text="Yangi tiklash nuqtasi", style="KartaNom.TLabel").pack(anchor="w")
        q = ttk.Frame(k, style="KartaIchi.TFrame")
        q.pack(fill="x", pady=(8, 0))
        ttk.Label(q, text="Tavsif:", style="Karta.TLabel").pack(side="left")
        self.tavsif = tk.StringVar(value=f"Kompyuter Tozalagich {time.strftime('%Y-%m-%d')}")
        ttk.Entry(q, textvariable=self.tavsif, width=44).pack(side="left", padx=8)
        ttk.Button(q, text="➕  Yaratish", style="Asosiy.TButton", command=self.yarat).pack(side="left")
        ttk.Button(q, text="↩  Tizimni tiklash oynasi", command=self.ochish).pack(side="left", padx=8)
        if WINDOWS and not admin_mi():
            a = ttk.Frame(k, style="KartaIchi.TFrame")
            a.pack(anchor="w", pady=(10, 0))
            ttk.Label(a, text="⚠ Tiklash nuqtasi yaratish va ro'yxatni ko'rish uchun Administrator kerak.",
                      style="KartaOgoh.TLabel").pack(side="left")
            ttk.Button(a, text="🛡  Administrator sifatida qayta ochish", style="Kichik.TButton",
                       command=self.ilova.admin_qilib_och).pack(side="left", padx=8)
        ttk.Label(k, text="Windows 24 soat ichida faqat bitta tiklash nuqtasi yaratishga ruxsat beradi.",
                  style="KartaTafsil.TLabel").pack(anchor="w", pady=(8, 0))

        ttk.Label(self, text="Mavjud tiklash nuqtalari", style="Bolim.TLabel").pack(anchor="w", pady=(16, 6))
        self.jadval = Jadval(self, [("sana", "Sana", 160, "w"), ("tavsif", "Tavsif", 520, "w"),
                                    ("raqam", "№", 70, "e")], balandlik=10, tanlash="none")
        self.jadval.pack(fill="both", expand=True)

    def birinchi_marta(self):
        if admin_mi():
            self.yangila()

    def yangila(self):
        def tugadi(royxat):
            self.jadval.tozala()
            for n in reversed(royxat):
                self.jadval.qosh([n["sana"], n["tavsif"], n["raqam"]])

        self.ilova.fonda(asboblar.tiklash_nuqtalari, tugadi, "Tiklash nuqtalari o'qilmoqda...", navbatga=True)

    def yarat(self):
        tavsif = self.tavsif.get().strip()

        def tugadi(r):
            self.bildir("Tiklash nuqtasi", r[1], "ok" if r[0] else "xavf")
            if r[0]:
                self.yangila()

        self.ilova.fonda(lambda: asboblar.tiklash_nuqtasi_yarat(tavsif), tugadi,
                         "Tiklash nuqtasi yaratilmoqda (1–2 daqiqa)...")

    def ochish(self):
        ok, xabar = asboblar.tizim_tiklashni_och()
        if not ok:
            self.bildir("Tizimni tiklash", xabar, "xavf")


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
            self.bildir("Karantin", "Avval ro'yxatdan to'plamni tanlang.")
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
                self.bildir("Karantin", matn, "ogoh" if xatolar else "ok")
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
            self.bildir("Karantin", "Karantin bo'sh.")
            return
        hajm = sum(t["hajm"] for t in toplamlar)
        if messagebox.askyesno("Karantin", f"Karantindagi hamma narsa ({ui.hajm(hajm)}) butunlay o'chiriladi. "
                                           "Davom etamizmi?", icon="warning"):
            def ish():
                for t in toplamlar:
                    tozalash.toplamni_ochir(t)

            self.ilova.fonda(ish, lambda _: (self.yangila(), self.bildir(
                "Karantin", f"Karantin bo'shatildi — {ui.hajm(hajm)} joy ochildi.", "ok")), "Karantin bo'shatilmoqda...")

    def papka(self):
        tanlov = self.jadval.tanlangan()
        yol = self.toplamlar[tanlov[0]]["papka"] if tanlov else tozalash.KARANTIN_PAPKA
        if os.path.isdir(str(yol)):
            papkani_ochish(str(yol))
        else:
            self.bildir("Karantin", "Karantin papkasi hali yaratilmagan.")


# -------------------------------------------------------------- Tizim ma'lumoti
class MalumotSahifa(Sahifa):
    sarlavha = "Kompyuter haqida ma'lumot"
    izoh = "Protsessor, xotira, disklar, tarmoq, batareya va salomatlik tahlili."

    def qur(self):
        t = tugmalar_qatori(self, pady=(0, 8))
        ttk.Button(t, text="↻  Yangilash", command=self.yangila).pack(side="left")
        ttk.Button(t, text="📋  Nusxa olish", command=self.nusxa).pack(side="left", padx=6)
        ttk.Button(t, text="💾  Faylga saqlash", command=self.saqla).pack(side="left")
        self.matn = matn_maydoni(self, wrap="none", font=(MONO, max(8, px(10))))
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
        self.bildir("Nusxa olindi", "Kompyuter haqidagi ma'lumot buferga nusxalandi.", "ok")

    def saqla(self):
        yol = filedialog.asksaveasfilename(title="Saqlash", defaultextension=".txt",
                                           initialfile="kompyuter_malumoti.txt", filetypes=[("Matn", "*.txt")])
        if yol:
            try:
                with open(yol, "w", encoding="utf-8") as f:
                    f.write(self.matn.get("1.0", "end"))
                self.bildir("Saqlandi", yol, "ok")
            except OSError as e:
                messagebox.showerror("Xato", str(e))


# ------------------------------------------------------------------- Sozlamalar
class SozlamalarSahifa(Sahifa):
    sarlavha = "Sozlamalar"
    izoh = "Ko'rinish, avtomatlashtirish, tozalash qoidalari va ogohlantirishlar. Konsol versiyasi bilan umumiy."
    MAYDONLAR = [("eski_kun", "Eski fayl chegarasi", "kun", 1),
                 ("katta_mb", "Katta fayl chegarasi", "MB", 1),
                 ("dublikat_min_kb", "Dublikat qidirishda minimal hajm", "KB", 0),
                 ("karantin_kun", "Karantinda saqlash muddati", "kun", 1)]
    USULLAR = {"aqlli": "Aqlli — xavfsizlari o'chiriladi, qolgani karantinga", "karantin": "Doim karantinga",
               "butunlay": "Doim butunlay o'chirish"}
    DAVRLAR = {"yoq": "O'chirilgan", "kunlik": "Har kuni", "haftalik": "Har hafta"}

    def qur(self):
        ay = Aylanuvchi(self, RANG["fon"])
        ay.pack(fill="both", expand=True)
        ich = ttk.Frame(ay.ichki, style="Sahifa.TFrame", padding=(0, 0, 14, 10))
        ich.pack(fill="both", expand=True)
        self.qiymatlar = {}

        def karta(nom):
            ttk.Label(ich, text=nom, style="Bolim.TLabel").pack(anchor="w", pady=(10, 6))
            k = ttk.Frame(ich, style="Karta.TFrame", padding=16)
            k.pack(fill="x")
            return k

        # 1) Ko'rinish
        k = karta("🎨  Ko'rinish")
        ttk.Label(k, text="Mavzu", style="Karta.TLabel").grid(row=0, column=0, sticky="w", pady=6)
        self.mavzu = tk.StringVar(value=SOZLAMA["mavzu"])
        q = ttk.Frame(k, style="KartaIchi.TFrame")
        q.grid(row=0, column=1, sticky="w", padx=12)
        for qiymat, nom in (("yorug", "☀  Yorug'"), ("qorongi", "🌙  Qorong'i")):
            ttk.Radiobutton(q, text=nom, value=qiymat, variable=self.mavzu, style="Karta.TRadiobutton",
                            command=self._korinish).pack(side="left", padx=(0, 14))
        ttk.Label(k, text="Asosiy rang", style="Karta.TLabel").grid(row=1, column=0, sticky="w", pady=6)
        q = ttk.Frame(k, style="KartaIchi.TFrame")
        q.grid(row=1, column=1, sticky="w", padx=12)
        for kalit, (rang, _, nom) in URGU_RANGLARI.items():
            tanlangan = SOZLAMA["asosiy_rang"] == kalit
            f = tk.Frame(q, bg=rang, width=px(28), height=px(28), cursor="hand2", highlightthickness=3,
                         highlightbackground=RANG["matn"] if tanlangan else RANG["karta"])
            f.pack(side="left", padx=(0, 8))
            f.bind("<Button-1>", lambda e, kl=kalit: self._rang(kl))
        ttk.Label(k, text="Shrift o'lchami", style="Karta.TLabel").grid(row=2, column=0, sticky="w", pady=6)
        self.shrift = tk.StringVar(value=f"{SOZLAMA['shrift']}%")
        cb = ttk.Combobox(k, textvariable=self.shrift, values=[f"{x}%" for x in range(80, 141, 10)],
                          state="readonly", width=8)
        cb.grid(row=2, column=1, sticky="w", padx=12)
        cb.bind("<<ComboboxSelected>>", lambda e: self._korinish())

        # 2) Avtomatlashtirish
        k = karta("⚙  Ishga tushirish va avtomatlashtirish")
        self.win = tk.BooleanVar(value=rejalashtirish.windows_bilan_bormi())
        ttk.Checkbutton(k, text="Windows bilan birga ishga tushirish (fonda, soat yonidagi ikonkada)",
                        variable=self.win, style="Karta.TCheckbutton", command=self._windows_bilan).pack(anchor="w")
        self.fonda = tk.BooleanVar(value=SOZLAMA["fonda_qolish"])
        ttk.Checkbutton(k, text="Oyna yopilganda fonda ishlashda davom etish (ogohlantirishlar, avtomatik RAM)",
                        variable=self.fonda, style="Karta.TCheckbutton",
                        command=lambda: self._bir("fonda_qolish", self.fonda.get())).pack(anchor="w", pady=(6, 0))
        q = ttk.Frame(k, style="KartaIchi.TFrame")
        q.pack(anchor="w", pady=(12, 0))
        ttk.Label(q, text="Avtomatik tozalash:", style="Karta.TLabel").pack(side="left")
        self.davr = tk.StringVar(value=self.DAVRLAR[SOZLAMA["jadval"]])
        cb = ttk.Combobox(q, textvariable=self.davr, values=list(self.DAVRLAR.values()), state="readonly", width=12)
        cb.pack(side="left", padx=6)
        ttk.Label(q, text="kuni:", style="Karta.TLabel").pack(side="left", padx=(6, 0))
        self.kun = tk.StringVar(value=rejalashtirish.KUNLAR[SOZLAMA["jadval_kun"]])
        ttk.Combobox(q, textvariable=self.kun, values=list(rejalashtirish.KUNLAR.values()), state="readonly",
                     width=11).pack(side="left", padx=6)
        ttk.Label(q, text="soat:", style="Karta.TLabel").pack(side="left")
        self.vaqt = tk.StringVar(value=SOZLAMA["jadval_vaqt"])
        ttk.Entry(q, textvariable=self.vaqt, width=7).pack(side="left", padx=6)
        ttk.Button(q, text="Qo'llash", style="Kichik.TButton", command=self._jadval).pack(side="left", padx=6)
        self.jadval_holat = ttk.Label(k, text="", style="KartaTafsil.TLabel")
        self.jadval_holat.pack(anchor="w", pady=(4, 0))
        ttk.Label(k, text="Belgilangan vaqtda faqat xavfsiz vaqtinchalik fayllar o'chiriladi va RAM bo'shatiladi; "
                          "natija ekran burchagida xabar qilinadi.", style="KartaTafsil.TLabel",
                  wraplength=px(820), justify="left").pack(anchor="w")
        self.karantin_avto = tk.BooleanVar(value=SOZLAMA["karantin_avto"])
        ttk.Checkbutton(k, text="Muddati o'tgan karantinni dastur ochilganda avtomatik o'chirish",
                        variable=self.karantin_avto, style="Karta.TCheckbutton",
                        command=lambda: self._bir("karantin_avto", self.karantin_avto.get())).pack(anchor="w",
                                                                                                    pady=(12, 0))

        # 3) Tozalash
        k = karta("🧹  Tozalash qoidalari")
        ttk.Label(k, text="Keraksiz fayllar uchun standart usul", style="Karta.TLabel").grid(row=0, column=0,
                                                                                            sticky="w", pady=4)
        self.usul = tk.StringVar(value=self.USULLAR[SOZLAMA["standart_usul"]])
        ttk.Combobox(k, textvariable=self.usul, values=list(self.USULLAR.values()), state="readonly",
                     width=46).grid(row=0, column=1, columnspan=2, sticky="w", padx=10)
        for i, (kalit, nom, birlik, _) in enumerate(self.MAYDONLAR, start=1):
            ttk.Label(k, text=nom, style="Karta.TLabel").grid(row=i, column=0, sticky="w", pady=4)
            var = tk.IntVar(value=SOZLAMA[kalit])
            ttk.Spinbox(k, from_=0, to=1000000, width=10, textvariable=var).grid(row=i, column=1, sticky="w", padx=10)
            ttk.Label(k, text=birlik, style="KartaTafsil.TLabel").grid(row=i, column=2, sticky="w")
            self.qiymatlar[kalit] = var
        ttk.Button(k, text="💾  Saqlash", style="Asosiy.TButton", command=self.saqla).grid(
            row=len(self.MAYDONLAR) + 1, column=0, sticky="w", pady=(10, 0))

        # 4) Ogohlantirishlar
        k = karta("🔔  Ogohlantirishlar")
        self.ogoh = tk.BooleanVar(value=SOZLAMA["ogohlantirish"])
        ttk.Checkbutton(k, text="RAM to'lganda yoki diskda joy kam qolganda ekran burchagida xabar berish",
                        variable=self.ogoh, style="Karta.TCheckbutton",
                        command=lambda: self._bir("ogohlantirish", self.ogoh.get())).grid(row=0, column=0,
                                                                                          columnspan=3, sticky="w")
        for i, (kalit, nom, birlik, dan, gacha) in enumerate(
                (("ogoh_ram_foiz", "RAM band bo'lsa", "% dan ko'p", 50, 99),
                 ("ogoh_disk_gb", "Tizim diskida bo'sh joy", "GB dan kam", 1, 500)), start=1):
            ttk.Label(k, text=nom, style="Karta.TLabel").grid(row=i, column=0, sticky="w", pady=4)
            var = tk.IntVar(value=SOZLAMA[kalit])
            ttk.Spinbox(k, from_=dan, to=gacha, width=10, textvariable=var).grid(row=i, column=1, sticky="w", padx=10)
            ttk.Label(k, text=birlik, style="KartaTafsil.TLabel").grid(row=i, column=2, sticky="w")
            self.qiymatlar[kalit] = var
        ttk.Button(k, text="💾  Saqlash", style="Asosiy.TButton", command=self.saqla).grid(
            row=3, column=0, sticky="w", pady=(10, 0))

        # 5) Papkalar va istisnolar
        k = karta("📁  Papkalar va istisnolar")
        self.papkalar = self._royxat(k, "Qo'shimcha skanerlanadigan papkalar:", "qoshimcha_papkalar", fayl=False)
        self.istisnolar = self._royxat(k, "Istisnolar — bu papka va fayllarga hech qachon tegilmaydi:",
                                       "istisnolar", fayl=True)

        # 6) Zaxira
        k = karta("💾  Sozlamalar zaxirasi")
        q = ttk.Frame(k, style="KartaIchi.TFrame")
        q.pack(anchor="w")
        ttk.Button(q, text="⬆  Eksport (faylga saqlash)", command=self.eksport).pack(side="left")
        ttk.Button(q, text="⬇  Import (fayldan yuklash)", command=self.import_).pack(side="left", padx=8)
        ttk.Button(q, text="Asl holatga qaytarish", command=self.tikla).pack(side="left")
        ttk.Label(k, text="Sozlamalarni boshqa kompyuterga ko'chirish yoki qayta o'rnatishdan oldin saqlab qo'yish "
                          "uchun.", style="KartaTafsil.TLabel").pack(anchor="w", pady=(8, 0))

        # 7) Dastur haqida
        k = karta("ℹ  Dastur haqida")
        ttk.Label(k, text=f"Kompyuter Tozalagich {VERSIYA}  •  to'liq o'zbekcha  •  "
                          f"{'Administrator' if admin_mi() else 'oddiy foydalanuvchi'} rejimi  •  "
                          f"skaner: {'C++ ko‘p oqimli' if tez.MAVJUD else 'Python'}",
                  style="Karta.TLabel").pack(anchor="w")
        ttk.Label(k, text=f"Ma'lumotlar papkasi: {tozalash.ILOVA_PAPKA}", style="KartaTafsil.TLabel").pack(anchor="w")
        hb = ttk.Frame(k, style="KartaIchi.TFrame")
        hb.pack(anchor="w", pady=(8, 0))
        ttk.Button(hb, text="📂  Ma'lumotlar papkasi", style="Kichik.TButton",
                   command=self.ilova_papka).pack(side="left")
        if (LOYIHA_PAPKA / "main.py").exists() and not getattr(sys, "frozen", False):
            ttk.Button(hb, text=">_  Konsol versiyasini ochish", style="Kichik.TButton",
                       command=self.konsol).pack(side="left", padx=6)
        self._jadval_holati()

    # ----------------------------------------------------------- yordamchilar
    def _royxat(self, k, sarlavha, kalit, fayl):
        ttk.Label(k, text=sarlavha, style="Karta.TLabel").pack(anchor="w", pady=(4, 4))
        q = ttk.Frame(k, style="KartaIchi.TFrame")
        q.pack(fill="x", pady=(0, 8))
        lb = royxat_maydoni(q, height=4)
        lb.pack(side="left", fill="x", expand=True)
        b = ttk.Frame(q, style="KartaIchi.TFrame")
        b.pack(side="left", padx=8, anchor="n")
        ttk.Button(b, text="Papka qo'shish...", style="Kichik.TButton",
                   command=lambda: self._qosh(kalit, lb, False)).pack(fill="x")
        if fayl:
            ttk.Button(b, text="Fayl qo'shish...", style="Kichik.TButton",
                       command=lambda: self._qosh(kalit, lb, True)).pack(fill="x", pady=(4, 0))
        ttk.Button(b, text="Olib tashlash", style="Kichik.TButton",
                   command=lambda: self._ol(kalit, lb)).pack(fill="x", pady=4)
        lb.kalit = kalit
        self._royxatni_korsat(lb)
        return lb

    @staticmethod
    def _royxatni_korsat(lb):
        lb.delete(0, "end")
        for p in SOZLAMA[lb.kalit]:
            lb.insert("end", p)

    def _qosh(self, kalit, lb, fayl):
        yol = filedialog.askopenfilename(title="Istisno fayl") if fayl else \
            filedialog.askdirectory(title="Papkani tanlang")
        if not yol:
            return
        yol = os.path.normpath(yol)
        if kalit == "qoshimcha_papkalar" and tozalash.himoyalangan_mi(yol):
            self.bildir("Himoya", "Bu tizim papkasi yoki istisno — qo'shib bo'lmaydi.", "ogoh")
            return
        if yol not in SOZLAMA[kalit]:
            SOZLAMA[kalit].append(yol)
            tozalash.sozlamalarni_saqla()
            self._royxatni_korsat(lb)

    def _ol(self, kalit, lb):
        tanlov = lb.curselection()
        if tanlov:
            SOZLAMA[kalit].pop(tanlov[0])
            tozalash.sozlamalarni_saqla()
            self._royxatni_korsat(lb)

    def _bir(self, kalit, qiymat):
        SOZLAMA[kalit] = qiymat
        tozalash.sozlamalarni_saqla()
        self.ilova.holat("Sozlama saqlandi.")

    def _korinish(self):
        try:
            shrift = int(self.shrift.get().rstrip("%"))
        except ValueError:
            shrift = 100
        SOZLAMA.update({"mavzu": self.mavzu.get(), "shrift": shrift})
        tozalash.sozlamalarni_saqla()
        self.ilova.qayta_qur("sozlama")

    def _rang(self, kalit):
        SOZLAMA["asosiy_rang"] = kalit
        tozalash.sozlamalarni_saqla()
        self.ilova.qayta_qur("sozlama")

    def _windows_bilan(self):
        ok, xabar = rejalashtirish.windows_bilan(self.win.get())
        self.bildir("Windows bilan ishga tushirish", xabar, "ok" if ok else "xavf")
        if not ok:
            self.win.set(not self.win.get())

    def _jadval_holati(self):
        bor = rejalashtirish.jadval_bormi()
        if bor and SOZLAMA["jadval"] != "yoq":
            qachon = ("har kuni" if SOZLAMA["jadval"] == "kunlik"
                      else f"har {rejalashtirish.KUNLAR[SOZLAMA['jadval_kun']]}") + f" {SOZLAMA['jadval_vaqt']} da"
            self.jadval_holat.configure(text=f"✔ Faol: {qachon}")
        elif bor:
            self.jadval_holat.configure(text="✔ Rejalashtirilgan vazifa mavjud.")
        else:
            self.jadval_holat.configure(text="Hozir rejalashtirilgan tozalash yo'q.")

    def _jadval(self):
        davr = next(k for k, v in self.DAVRLAR.items() if v == self.davr.get())
        kun = next(k for k, v in rejalashtirish.KUNLAR.items() if v == self.kun.get())
        vaqt = self.vaqt.get().strip()
        if len(vaqt) == 4 and vaqt[1] == ":":
            vaqt = "0" + vaqt
        if not tozalash._vaqt_togrimi(vaqt):
            self.bildir("Vaqt", "Vaqtni SS:DD ko'rinishida kiriting, masalan 21:30.", "ogoh")
            return

        def tugadi(r):
            ok, xabar = r
            if ok:
                SOZLAMA.update({"jadval": davr, "jadval_vaqt": vaqt, "jadval_kun": kun})
                tozalash.sozlamalarni_saqla()
            self.bildir("Avtomatik tozalash", xabar, "ok" if ok else "xavf")
            self._jadval_holati()

        self.ilova.fonda(lambda: rejalashtirish.jadval_ornat(davr, vaqt, kun), tugadi, "Vazifa sozlanmoqda...")

    # --------------------------------------------------------------- amallar
    def korsatildi(self):
        for kalit, var in self.qiymatlar.items():
            var.set(SOZLAMA[kalit])
        self.usul.set(self.USULLAR[SOZLAMA["standart_usul"]])
        self._royxatni_korsat(self.papkalar)
        self._royxatni_korsat(self.istisnolar)

    def saqla(self):
        chegaralar = {k: m for k, _, _, m in self.MAYDONLAR}
        chegaralar.update({"ogoh_ram_foiz": 50, "ogoh_disk_gb": 1})
        nomlar = {k: n for k, n, _, _ in self.MAYDONLAR}
        nomlar.update({"ogoh_ram_foiz": "RAM ogohlantirishi", "ogoh_disk_gb": "Disk ogohlantirishi"})
        yangi = {}
        for kalit, minimal in chegaralar.items():
            try:
                qiymat = int(self.qiymatlar[kalit].get())
            except (tk.TclError, ValueError):
                qiymat = -1
            if qiymat < minimal:
                self.bildir("Sozlamalar", f"«{nomlar[kalit]}» uchun {minimal} yoki undan katta butun son kiriting.",
                            "ogoh")
                return
            yangi[kalit] = qiymat
        yangi["ogoh_ram_foiz"] = min(99, yangi["ogoh_ram_foiz"])
        yangi["standart_usul"] = next(k for k, v in self.USULLAR.items() if v == self.usul.get())
        SOZLAMA.update(yangi)
        if tozalash.sozlamalarni_saqla():
            self.bildir("Sozlamalar", "Sozlamalar saqlandi.", "ok")
        else:
            messagebox.showerror("Sozlamalar", f"Saqlab bo'lmadi: {tozalash.SOZLAMA_FAYL}")

    def eksport(self):
        yol = filedialog.asksaveasfilename(title="Sozlamalarni saqlash", defaultextension=".json",
                                           initialfile="tozalagich_sozlamalari.json", filetypes=[("JSON", "*.json")])
        if yol:
            ok = tozalash.sozlamalarni_eksport(yol)
            self.bildir("Eksport", f"Saqlandi: {yol}" if ok else "Faylga yozib bo'lmadi.", "ok" if ok else "xavf")

    def import_(self):
        yol = filedialog.askopenfilename(title="Sozlamalar fayli", filetypes=[("JSON", "*.json"), ("Hammasi", "*.*")])
        if not yol:
            return
        soni = tozalash.sozlamalarni_import(yol)
        if not soni:
            self.bildir("Import", "Bu faylda yaroqli sozlamalar topilmadi.", "xavf")
            return
        self.ilova.avto_yukla()
        self.ilova.qayta_qur("sozlama")
        self.ilova.bildir("Import", f"{soni} ta sozlama yuklandi.", "ok")

    def tikla(self):
        if messagebox.askyesno("Sozlamalar", "Hamma sozlamalar (ko'rinish ham) asl holatiga qaytarilsinmi?"):
            tozalash.sozlamalarni_tikla()
            self.ilova.avto_yukla()
            self.ilova.qayta_qur("sozlama")
            self.ilova.bildir("Sozlamalar", "Sozlamalar asl holatiga qaytarildi.", "ok")

    def ilova_papka(self):
        tozalash.ILOVA_PAPKA.mkdir(parents=True, exist_ok=True)
        papkani_ochish(str(tozalash.ILOVA_PAPKA))

    def konsol(self):
        try:
            kw = {"creationflags": subprocess.CREATE_NEW_CONSOLE} if WINDOWS else {}
            subprocess.Popen([python_konsol(), str(LOYIHA_PAPKA / "main.py")], cwd=str(LOYIHA_PAPKA), **kw)
        except OSError as e:
            messagebox.showerror("Xato", str(e))


BOLIMLAR = [
    ("ASOSIY", [
        ("bosh", "🏠  Bosh sahifa", BoshSahifa),
        ("tezlash", "🚀  Tezlashtirish", TezlashSahifa),
        ("ram", "⚡  RAMni tozalash", RamSahifa),
    ]),
    ("TOZALASH", [
        ("keraksiz", "🧹  Keraksiz fayllar", KeraksizSahifa),
        ("maxfiylik", "🕵  Maxfiylik izlari", MaxfiylikSahifa),
        ("dublikat", "🗂  Dublikatlar", DublikatSahifa),
        ("katta", "📦  Katta va eski fayllar", KattaSahifa),
        ("hajm", "📊  Papkalar hajmi", HajmSahifa),
        ("turlar", "🧩  Fayl turlari", TurlarSahifa),
        ("maydala", "🔥  Fayl maydalagich", MaydalashSahifa),
    ]),
    ("ASBOBLAR", [
        ("dasturlar", "📀  O'rnatilgan dasturlar", DasturlarSahifa),
        ("avto", "⏻  Avtozagruzka", AvtoSahifa),
        ("jarayon", "⚙  Jarayonlar", JarayonlarSahifa),
        ("internet", "🌐  Internet va tarmoq", InternetSahifa),
        ("disk", "💽  Disk salomatligi", DiskSahifa),
        ("quvvat", "🔋  Quvvat rejimi", QuvvatSahifa),
        ("tiklash", "↩  Tiklash nuqtasi", TiklashSahifa),
    ]),
    ("TIZIM", [
        ("karantin", "♻  Karantin va tarix", KarantinSahifa),
        ("malumot", "💻  Kompyuter haqida", MalumotSahifa),
        ("sozlama", "🔧  Sozlamalar", SozlamalarSahifa),
    ]),
]
SAHIFALAR = [s for _, royxat in BOLIMLAR for s in royxat]


# ============================================================ Fon rejimi (tray)
class Tray:
    """Soat yonidagi (bildirishnomalar maydonidagi) ikonka. Buyruqlar ilova navbatiga yuboriladi."""

    def __init__(self, navbat):
        import pystray
        from PIL import Image
        self.navbat = navbat
        menyu = pystray.Menu(
            pystray.MenuItem("Kompyuter Tozalagichni ochish", lambda: navbat.put("och"), default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("⚡ RAMni tozalash", lambda: navbat.put("ram")),
            pystray.MenuItem("🚀 Bir bosishda tezlashtirish", lambda: navbat.put("tezlash")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Chiqish", lambda: navbat.put("chiqish")),
        )
        self.ikonka = pystray.Icon("KompyuterTozalagich", Image.open(manba("assets/ikonka.png")),
                                   "Kompyuter Tozalagich", menyu)
        self.ikonka.run_detached()

    def sarlavha(self, matn):
        try:
            self.ikonka.title = matn[:120]
        except Exception:  # noqa: BLE001
            pass

    def toxtat(self):
        try:
            self.ikonka.stop()
        except Exception:  # noqa: BLE001
            pass


def tray_yarat(navbat):
    try:
        return Tray(navbat)
    except Exception:  # noqa: BLE001 — pystray yo'q yoki tizim qo'llamasa, oddiy rejimda ishlaymiz
        tozalash.xatoni_yoz()
        return None


class YagonaNusxa:
    """Bir vaqtda faqat bitta dastur nusxasi ishlaydi; ikkinchisi birinchisining oynasini ochib yopiladi."""

    def __init__(self):
        self.mutex = None
        self.server = None

    def egalla(self, kutish=0.0):
        """True — biz yagona nusxamiz. kutish — oldingi nusxa yopilishini shuncha soniya kutish."""
        if not WINDOWS:
            return True
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        oxiri = time.time() + kutish
        while True:
            h = k32.CreateMutexW(None, False, MUTEX_NOMI)
            if h and ctypes.get_last_error() != 183:  # 183 = ERROR_ALREADY_EXISTS
                self.mutex = h
                return True
            if h:
                k32.CloseHandle(h)
            if time.time() >= oxiri:
                return False
            time.sleep(0.3)

    def tingla(self, navbat):
        """Ikkinchi nusxadan keladigan «och» xabarini kutadi."""
        import socket
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.bind(("127.0.0.1", NUSXA_PORTI))
            s.listen(2)
        except OSError:
            return
        self.server = s

        def ishchi():
            while True:
                try:
                    ulanish, _ = s.accept()
                except OSError:
                    return
                with ulanish:
                    try:
                        if ulanish.recv(16).startswith(b"och"):
                            navbat.put("och")
                    except OSError:
                        pass

        threading.Thread(target=ishchi, daemon=True).start()

    @staticmethod
    def boshqasini_och():
        import socket
        try:
            with socket.create_connection(("127.0.0.1", NUSXA_PORTI), timeout=2) as s:
                s.sendall(b"och")
        except OSError:
            pass

    def qoyib_yubor(self):
        """Mutex va portni bo'shatadi (masalan, Administrator sifatida qayta ochishdan oldin)."""
        if self.server is not None:
            try:
                self.server.close()
            except OSError:
                pass
            self.server = None
        if self.mutex and WINDOWS:
            import ctypes
            ctypes.windll.kernel32.CloseHandle(self.mutex)
            self.mutex = None


# ===================================================================== Ilova
class Ilova(tk.Tk):
    def __init__(self, nusxa=None):
        super().__init__()
        self.title(f"Kompyuter Tozalagich {VERSIYA}" + ("  [Administrator]" if admin_mi() else ""))
        self.geometry("1240x800")
        self.minsize(1060, 660)
        self.report_callback_exception = self._kutilmagan_xato
        self._ikonka_qoy()
        self.nusxa = nusxa
        self.tray_navbat = queue.Queue()
        self.tray = tray_yarat(self.tray_navbat)
        self._fonda_aytildi = False
        self._tray_vaqti = 0.0
        self.protocol("WM_DELETE_WINDOW", self.yopish)
        if nusxa is not None:
            nusxa.tingla(self.tray_navbat)

        self.navbat = queue.Queue()
        self.kutayotganlar = []
        self.band_mi = False
        self.toxtat_signal = threading.Event()
        self._fon_xabari = None
        self.joriy = None
        self.sahifalar = {}
        self.tugmalar = {}
        self._ogoh_vaqti = {"ram": 0.0, "disk": 0.0}

        self.avto_ram = tk.BooleanVar()
        self.avto_foiz = tk.IntVar()
        self.avto_daqiqa = tk.IntVar()
        self.avto_oxirgi = time.time()
        self.avto_oxirgi_matn = ""
        self.avto_yukla()

        self._uslublar()
        self._qur()
        self.korsat("bosh")
        self.bind_all("<MouseWheel>", self._gildirak, add="+")
        self.after(100, self._navbatni_tekshir)
        self.after(1500, self._tik)
        if SOZLAMA["karantin_avto"]:
            self.after(2500, self._karantin_avto)

    # ------------------------------------------------------- Fon rejimi (tray)
    def _ikonka_qoy(self):
        try:
            if WINDOWS:
                self.iconbitmap(default=str(manba("assets/ikonka.ico")))
            else:
                self.iconphoto(True, tk.PhotoImage(file=str(manba("assets/ikonka.png"))))
        except tk.TclError:
            pass

    def yopish(self):
        """Oynaning ✕ tugmasi: sozlamaga ko'ra fonga yashirinadi yoki dasturdan chiqadi."""
        if self.tray is not None and SOZLAMA["fonda_qolish"]:
            self.withdraw()
            if not self._fonda_aytildi:
                self._fonda_aytildi = True
                self.bildir("Dastur fonda ishlamoqda",
                            "Kompyuter Tozalagich soat yonidagi ikonkada ishlashda davom etadi: ogohlantirishlar "
                            "va avtomatik RAM tozalash ishlaydi. To'liq chiqish — ikonkada o'ng tugma → «Chiqish».",
                            "info", bosilsa=lambda: self._oldinga(self.joriy or "bosh"), vaqt=9000)
        else:
            self.chiqish()

    def chiqish(self):
        if self.tray is not None:
            self.tray.toxtat()
        if self.nusxa is not None:
            self.nusxa.qoyib_yubor()
        self.destroy()

    def fonga_yashir(self):
        """Ishga tushganda (--kichik) oynani ko'rsatmasdan fonda qolish."""
        if self.tray is not None:
            self.withdraw()
        else:
            self.iconify()

    def _tray_buyruqlari(self):
        while True:
            try:
                buyruq = self.tray_navbat.get_nowait()
            except queue.Empty:
                return
            if buyruq == "och":
                self._oldinga(self.joriy or "bosh")
            elif buyruq == "chiqish":
                self.chiqish()
                return
            elif buyruq == "ram":
                self.ram_tozala(lambda n: self.bildir("RAM tozalandi", ram_natija_matni(n).split("\n")[0],
                                                      "ok" if n["bushadi"] else "info"))
            elif buyruq == "tezlash":
                self.fonda(lambda: rejalashtirish.tezlashtir(bosqich=self.fon_xabar),
                           lambda n: self.bildir("Kompyuter tezlashtirildi",
                                                 f"Diskda {ui.hajm(n['disk'])}, operativ xotirada "
                                                 f"{ui.hajm(n['ram'])} bo'shadi.", "ok"),
                           "Tezlashtirilmoqda...")

    # ------------------------------------------------------------- Ko'rinish
    def _uslublar(self):
        R = RANG
        self.configure(bg=R["fon"])
        s = ttk.Style(self)
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        f, k = R["fon"], R["karta"]
        s.configure(".", font=sh(10), background=f, foreground=R["matn"], bordercolor=R["chegara"],
                    lightcolor=k, darkcolor=R["chegara"], troughcolor=R["chegara"], fieldbackground=R["maydon"],
                    selectbackground=R["asosiy"], selectforeground="white", insertcolor=R["matn"],
                    arrowcolor=R["matn"], focuscolor=R["asosiy"])
        s.map(".", foreground=[("disabled", R["kul"])])
        s.configure("Sahifa.TFrame", background=f)
        s.configure("KartaIchi.TFrame", background=k)
        s.configure("Karta.TFrame", background=k, relief="solid", borderwidth=1, bordercolor=R["chegara"])
        s.configure("Sahifa.TLabel", background=f)
        s.configure("Qalin.TLabel", background=f, font=sh(10, "bold"))
        s.configure("Sarlavha.TLabel", background=f, font=sh(20, "bold"))
        s.configure("Izoh.TLabel", background=f, foreground=R["kul"])
        s.configure("Bolim.TLabel", background=f, font=sh(12, "bold"))
        s.configure("Natija.TLabel", background=f, foreground=R["yashil"], font=sh(10, "bold"))
        s.configure("Xulosa.TLabel", background=f, foreground=R["yashil"], font=sh(13, "bold"))
        s.configure("Karta.TLabel", background=k)
        s.configure("KartaNom.TLabel", background=k, foreground=R["kul"], font=sh(10, "bold"))
        s.configure("KartaQiymat.TLabel", background=k, font=sh(24, "bold"))
        s.configure("KartaTafsil.TLabel", background=k, foreground=R["kul"])
        s.configure("KartaNatija.TLabel", background=k, foreground=R["yashil"], font=sh(10, "bold"))
        s.configure("KartaOgoh.TLabel", background=k, foreground=R["sariq"])
        for nom, fon in (("TCheckbutton", f), ("TRadiobutton", f), ("Karta.TCheckbutton", k),
                         ("Karta.TRadiobutton", k)):
            s.configure(nom, background=fon, indicatorbackground=R["maydon"], indicatorforeground=R["asosiy"],
                        upperbordercolor=R["kul"], lowerbordercolor=R["kul"])
            s.map(nom, background=[("active", fon)],
                  indicatorbackground=[("pressed", R["tanlov"]), ("selected", R["maydon"])])
        s.configure("TButton", padding=(12, 6), background=R["tugma"], foreground=R["matn"],
                    bordercolor=R["chegara"], lightcolor=R["tugma"], darkcolor=R["tugma"], focuscolor=R["tugma"])
        s.map("TButton", background=[("pressed", R["tugma_hover"]), ("active", R["tugma_hover"])],
              lightcolor=[("active", R["tugma_hover"])], darkcolor=[("active", R["tugma_hover"])])
        s.configure("Kichik.TButton", padding=(8, 3))
        for nom, pad, shrift, rang, hover in (
                ("Asosiy.TButton", (14, 7), sh(10, "bold"), R["asosiy"], R["asosiy_hover"]),
                ("Katta.TButton", (26, 12), sh(13, "bold"), R["asosiy"], R["asosiy_hover"]),
                ("Xavfli.TButton", (14, 7), sh(10, "bold"), R["qizil"], _aralash(R["qizil"], "#000000", 0.85))):
            s.configure(nom, background=rang, foreground="white", padding=pad, font=shrift,
                        bordercolor=rang, lightcolor=rang, darkcolor=rang, focuscolor=rang)
            s.map(nom, background=[("disabled", R["asosiy_och"]), ("pressed", hover), ("active", hover)],
                  lightcolor=[("active", hover)], darkcolor=[("active", hover)],
                  foreground=[("disabled", "white")])
        for nom in ("TEntry", "TSpinbox", "TCombobox"):
            s.configure(nom, fieldbackground=R["maydon"], foreground=R["matn"], bordercolor=R["chegara"],
                        lightcolor=R["maydon"], darkcolor=R["maydon"], background=R["tugma"], arrowcolor=R["matn"],
                        padding=4)
            s.map(nom, bordercolor=[("focus", R["asosiy"])], lightcolor=[("focus", R["asosiy"])],
                  fieldbackground=[("readonly", R["maydon"]), ("disabled", f)],
                  foreground=[("readonly", R["matn"])],
                  selectbackground=[("readonly", R["maydon"])], selectforeground=[("readonly", R["matn"])])
        self.option_add("*TCombobox*Listbox.background", R["maydon"])
        self.option_add("*TCombobox*Listbox.foreground", R["matn"])
        self.option_add("*TCombobox*Listbox.selectBackground", R["asosiy"])
        self.option_add("*TCombobox*Listbox.selectForeground", "white")
        self.option_add("*TCombobox*Listbox.font", sh(10))
        s.configure("TScrollbar", background=R["tugma"], troughcolor=f, bordercolor=f, arrowcolor=R["kul"],
                    lightcolor=R["tugma"], darkcolor=R["tugma"])
        s.map("TScrollbar", background=[("active", R["tugma_hover"])])
        s.configure("TSeparator", background=R["chegara"])
        for nom, rang in (("Yashil", R["yashil"]), ("Sariq", R["sariq"]), ("Qizil", R["qizil"])):
            s.configure(f"{nom}.Horizontal.TProgressbar", background=rang, troughcolor=R["chegara"],
                        bordercolor=R["chegara"], lightcolor=rang, darkcolor=rang, thickness=10)
        s.configure("Treeview", rowheight=px(26), background=k, fieldbackground=k, foreground=R["matn"],
                    bordercolor=R["chegara"], font=sh(10))
        s.configure("Treeview.Heading", font=sh(10, "bold"), padding=(6, 5), background=R["tugma"],
                    foreground=R["matn"], bordercolor=R["chegara"], lightcolor=R["tugma"], darkcolor=R["tugma"])
        s.map("Treeview.Heading", background=[("active", R["tugma_hover"])])
        s.map("Treeview", background=[("selected", R["tanlov"])], foreground=[("selected", R["matn"])])

    def _qur(self):
        R = RANG
        yon = tk.Frame(self, bg=R["yon"], width=px(250))
        yon.pack(side="left", fill="y")
        yon.pack_propagate(False)
        tk.Label(yon, text="🧹 Tozalagich", bg=R["yon"], fg="white",
                 font=sh(16, "bold")).pack(anchor="w", padx=18, pady=(18, 0))
        skaner_turi = "⚡ C++ skaner" if tez.MAVJUD else "o'zbekcha"
        tk.Label(yon, text=f"v{VERSIYA}  •  {skaner_turi}", bg=R["yon"], fg=R["yon_bolim"],
                 font=sh(9)).pack(anchor="w", padx=20, pady=(0, 8))
        if WINDOWS and not admin_mi():
            tk.Button(yon, text="🛡  Administrator rejimi", command=self.admin_qilib_och,
                      bg=R["yon_hover"], fg="white", activebackground=R["asosiy"], activeforeground="white",
                      relief="flat", font=sh(9), padx=10, pady=5, cursor="hand2", bd=0
                      ).pack(side="bottom", fill="x", padx=14, pady=12)
        ay = Aylanuvchi(yon, R["yon"], chiziq=False)
        ay.pack(fill="both", expand=True)
        for bolim, royxat in BOLIMLAR:
            tk.Label(ay.ichki, text=bolim, bg=R["yon"], fg=R["yon_bolim"], font=sh(8, "bold"),
                     anchor="w").pack(fill="x", padx=22, pady=(10, 2))
            for kalit, nom, _ in royxat:
                t = tk.Label(ay.ichki, text=nom, anchor="w", bg=R["yon"], fg=R["yon_matn"],
                             font=sh(10), padx=16, pady=px(6), cursor="hand2")
                t.pack(fill="x", padx=8, pady=0)
                t.bind("<Button-1>", lambda e, k=kalit: self.korsat(k))
                t.bind("<Enter>", lambda e, k=kalit: self._hover(k, True))
                t.bind("<Leave>", lambda e, k=kalit: self._hover(k, False))
                self.tugmalar[kalit] = t

        ong = tk.Frame(self, bg=R["fon"])
        ong.pack(side="left", fill="both", expand=True)
        pastki = tk.Frame(ong, bg=R["pastki"], height=30)
        pastki.pack(side="bottom", fill="x")
        self.holat_matni = tk.Label(pastki, text="Tayyor", bg=R["pastki"], fg=R["matn"], font=sh(9), anchor="w")
        self.holat_matni.pack(side="left", padx=12, pady=4, fill="x", expand=True)
        self.toxtat_tugma = ttk.Button(pastki, text="To'xtatish", style="Kichik.TButton", command=self.toxtat)
        self.jarayon_bar = ttk.Progressbar(pastki, mode="indeterminate", length=180,
                                           style="Yashil.Horizontal.TProgressbar")
        self.konteyner = ttk.Frame(ong, style="Sahifa.TFrame")
        self.konteyner.pack(fill="both", expand=True)

    def qayta_qur(self, sahifa=None, _kutildi=False):
        """Mavzu/rang/shrift o'zgarganda butun oynani qaytadan chizadi."""
        if self.band_mi or self.kutayotganlar:
            if not _kutildi:
                self.bildir("Biroz kuting", "Amal tugagach ko'rinish yangilanadi.", "info")
            self.after(500, lambda: self.qayta_qur(sahifa, True))
            return
        mavzuni_qolla()
        sahifa = sahifa or self.joriy or "bosh"
        for w in self.winfo_children():
            if not isinstance(w, Bildirishnoma):
                w.destroy()
        self.sahifalar, self.tugmalar, self.joriy = {}, {}, None
        self._uslublar()
        self._qur()
        self.korsat(sahifa)

    def _gildirak(self, e):
        try:
            w = self.winfo_containing(e.x_root, e.y_root)
        except (KeyError, tk.TclError):
            return
        while w is not None:
            if isinstance(w, (ttk.Treeview, tk.Text, tk.Listbox, ttk.Combobox, ttk.Spinbox)):
                return
            if isinstance(w, Aylanuvchi):
                w.aylantir(e.delta)
                return
            w = getattr(w, "master", None)

    def _hover(self, kalit, ustida):
        if kalit != self.joriy:
            self.tugmalar[kalit].configure(bg=RANG["yon_hover"] if ustida else RANG["yon"])

    def korsat(self, kalit, *amal):
        if kalit not in self.sahifalar:
            klass = next(k for kl, _, k in SAHIFALAR if kl == kalit)
            self.sahifalar[kalit] = klass(self.konteyner, self)
        if self.joriy:
            self.sahifalar[self.joriy].pack_forget()
            self.tugmalar[self.joriy].configure(bg=RANG["yon"], fg=RANG["yon_matn"], font=sh(10))
        self.joriy = kalit
        self.tugmalar[kalit].configure(bg=RANG["yon_tanlangan"], fg="white", font=sh(10, "bold"))
        sahifa = self.sahifalar[kalit]
        sahifa.pack(fill="both", expand=True)
        sahifa.korsatildi()
        if amal:
            sahifa.amal(*amal)

    def holat(self, matn):
        self.holat_matni.configure(text=matn)

    def bildir(self, sarlavha, matn, daraja="info", bosilsa=None, vaqt=None):
        """Ekran burchagida o'zi yopiladigan xabar."""
        if vaqt is None:
            vaqt = 4000 + min(6000, len(matn) * 35)
        try:
            return Bildirishnoma(self, sarlavha, matn, daraja, bosilsa, vaqt)
        except tk.TclError:
            return None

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
                self.bildir("Biroz kuting", "Boshqa amal bajarilmoqda. U tugashini kuting.", "info")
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

    def fon_xabar(self, matn):
        """Fon oqimidan holat satriga xabar (oqim uchun xavfsiz)."""
        self._fon_xabari = matn

    def toxtat(self):
        self.toxtat_signal.set()
        self.holat("To'xtatilmoqda...")

    def _navbatni_tekshir(self):
        self._tray_buyruqlari()
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return  # «Chiqish» bosilib, oyna yopildi
        try:
            if self._fon_xabari is not None and self.band_mi:
                self.holat(self._fon_xabari)
                self._fon_xabari = None
            while True:
                tayyor, natija, xato = self.navbat.get_nowait()
                self.band_mi = False
                self._fon_xabari = None
                self.config(cursor="")
                self.jarayon_bar.stop()
                self.jarayon_bar.pack_forget()
                self.toxtat_tugma.pack_forget()
                if xato is not None:
                    self.holat("Xatolik yuz berdi.")
                    messagebox.showerror("Kutilmagan xatolik", f"{xato}\n\nBatafsil: {tozalash.XATO_LOG}")
                else:
                    self.holat("Tayyor")
                    try:
                        tayyor(natija)
                    except tk.TclError:
                        pass  # natija kelguncha oyna qayta chizilgan bo'lsa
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
            if self.joriy and self.state() != "withdrawn":
                self.sahifalar[self.joriy].tik()
            self._avto_tekshir()
            self._ogoh_tekshir()
            self._tray_sarlavhasi()
        finally:
            self.after(1500, self._tik)

    def _tray_sarlavhasi(self):
        if self.tray is None or time.time() - self._tray_vaqti < 5:
            return
        self._tray_vaqti = time.time()
        h = xotira.xotira_holati()
        self.tray.sarlavha(f"Kompyuter Tozalagich {VERSIYA}" + (f"\nRAM: {h['foiz']:.0f}% band" if h else ""))

    def _ogoh_tekshir(self):
        if not SOZLAMA["ogohlantirish"]:
            return
        hozir = time.time()
        if hozir - self._ogoh_vaqti["ram"] > 15 * 60:
            h = xotira.xotira_holati()
            if h and h["foiz"] >= SOZLAMA["ogoh_ram_foiz"]:
                self._ogoh_vaqti["ram"] = hozir
                self.bildir("Operativ xotira to'lmoqda", f"RAM {h['foiz']:.0f}% band (bo'sh: {ui.hajm(h['bosh'])}). "
                            "Tozalash uchun bosing.", "ogoh", bosilsa=lambda: self._oldinga("ram"), vaqt=9000)
        if hozir - self._ogoh_vaqti["disk"] > 2 * 3600:
            try:
                d = shutil.disk_usage(Path.home().anchor or "/")
            except OSError:
                return
            if d.free < SOZLAMA["ogoh_disk_gb"] * 1024 ** 3:
                self._ogoh_vaqti["disk"] = hozir
                self.bildir("Diskda joy kam", f"Tizim diskida atigi {ui.hajm(d.free)} bo'sh joy qoldi. "
                            "Keraksiz fayllarni tozalash uchun bosing.", "xavf",
                            bosilsa=lambda: self._oldinga("keraksiz"), vaqt=9000)

    def _oldinga(self, sahifa):
        if self.state() in ("iconic", "withdrawn"):
            self.deiconify()
        self.lift()
        self.attributes("-topmost", True)  # Windows boshqa oyna ortida qoldirmasligi uchun
        self.after(300, lambda: self.attributes("-topmost", False))
        self.focus_force()
        self.korsat(sahifa)

    def _karantin_avto(self):
        def tugadi(r):
            soni, hajm = r
            if soni:
                self.bildir("Karantin", f"Muddati o'tgan {ui.son(soni)} ta fayl ({ui.hajm(hajm)}) karantindan "
                                        "o'chirildi.", "ok")

        self.fonda(rejalashtirish.karantin_avto, tugadi, "Eski karantin tekshirilmoqda...", navbatga=True)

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
            if n["bushadi"] >= 100 * 1024 * 1024:
                self.bildir("Avtomatik RAM tozalash", f"{ui.hajm(n['bushadi'])} operativ xotira bo'shatildi.", "ok")

        self.ram_tozala(tugadi, chuqur=True, jim=True)

    # ------------------------------------------------------------- Boshqalar
    def jarayonni_yop(self, pid, nom, keyin):
        if not messagebox.askyesno("Dasturni yopish", f"«{nom}» (PID {pid}) yopilsinmi?\n\n"
                                   "Saqlanmagan ma'lumotlar yo'qolishi mumkin!", icon="warning"):
            return

        def tugadi(natija):
            ok, xabar = natija
            self.bildir("Jarayon", xabar, "ok" if ok else "xavf")
            keyin()

        self.fonda(lambda: monitor.jarayonni_toxtat(pid), tugadi, f"«{nom}» yopilmoqda...")

    def admin_qilib_och(self):
        if not WINDOWS:
            return
        dastur, parametrlar = rejalashtirish.ishga_tushirish_buyrugi("--admin-qayta")
        if self.nusxa is not None:
            self.nusxa.qoyib_yubor()  # yangi (Administrator) nusxa ishga tusha olishi uchun
        natija = ctypes_shell_execute(dastur, subprocess.list2cmdline(parametrlar), str(LOYIHA_PAPKA))
        if natija > 32:
            self.chiqish()
        else:
            if self.nusxa is not None and self.nusxa.egalla():
                self.nusxa.tingla(self.tray_navbat)
            self.bildir("Administrator", "Administrator huquqi berilmadi.", "ogoh")


def ctypes_shell_execute(dastur, parametr, papka):
    import ctypes
    return ctypes.windll.shell32.ShellExecuteW(None, "runas", dastur, parametr, papka, 1)


# ====================================================================== Ishga tushirish
def _dpi_sozla():
    if not WINDOWS:
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:  # noqa: BLE001
        pass
    try:  # vazifalar panelida Python emas, dasturning o'z ikonkasi chiqishi uchun
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("KompyuterTozalagich.Ilova")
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


def jim_tozalash_rejimi():
    """Rejalashtirilgan vazifa: oynasiz tozalash, oxirida bildirishnoma."""
    ildiz = tk.Tk()
    ildiz.withdraw()
    natija = {}

    def ish():
        try:
            natija["n"] = rejalashtirish.jim_tozalash()
        except Exception as e:  # noqa: BLE001
            tozalash.xatoni_yoz()
            natija["xato"] = e

    oqim = threading.Thread(target=ish, daemon=True)
    oqim.start()

    def tekshir():
        if oqim.is_alive():
            ildiz.after(300, tekshir)
            return
        if "n" in natija:
            n = natija["n"]
            matn = (f"{ui.son(n['fayllar'])} ta keraksiz fayl o'chirildi — diskda {ui.hajm(n['disk'])}, "
                    f"operativ xotirada {ui.hajm(n['ram'])} bo'shadi.")
            Bildirishnoma(ildiz, "Avtomatik tozalash tugadi", matn, "ok", vaqt=8000)
        else:
            Bildirishnoma(ildiz, "Avtomatik tozalash", f"Xatolik: {natija.get('xato')}", "xavf", vaqt=8000)
        ildiz.after(8500, ildiz.destroy)

    ildiz.after(300, tekshir)
    ildiz.mainloop()
    return 0


def _administrator_bilan_qayta_och(argv):
    """Dastur faqat Administrator sifatida ishlaydi. .exe da buni manifest ta'minlaydi (Windows o'zi UAC
    so'raydi); Python orqali ishga tushirilganda esa shu yerda UAC bilan qayta ochiladi.
    Qaytaradi: chiqish kodi."""
    if "--jim-tozalash" not in argv and not any(a.startswith("--avtostart") for a in argv):
        # Dastur allaqachon ochiq bo'lsa — UAC so'ramasdan o'sha oynani oldinga chiqaramiz
        sinov = YagonaNusxa()
        if not sinov.egalla():
            if "--kichik" not in argv:
                YagonaNusxa.boshqasini_och()
            return 0
        sinov.qoyib_yubor()
    dastur, parametrlar = rejalashtirish.ishga_tushirish_buyrugi(
        *[a for a in argv if a != "--admin-qayta"], "--admin-qayta")
    if ctypes_shell_execute(dastur, subprocess.list2cmdline(parametrlar), str(LOYIHA_PAPKA)) > 32:
        return 0
    ildiz = tk.Tk()
    ildiz.withdraw()
    messagebox.showwarning("Kompyuter Tozalagich", "Kompyuter Tozalagich faqat Administrator sifatida ishlaydi.\n\n"
                           "Dasturni qayta oching va Windows so'raganda «Ha» ni bosing.", parent=ildiz)
    ildiz.destroy()
    return 1


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    _dpi_sozla()
    tozalash.sozlamalarni_yukla()
    mavzuni_qolla()
    if WINDOWS and not admin_mi():
        return _administrator_bilan_qayta_och(argv)
    if "--avtostart-yoq" in argv or "--avtostart-ochir" in argv:  # o'rnatuvchi chaqiradi
        ok, _ = rejalashtirish.windows_bilan("--avtostart-yoq" in argv)
        return 0 if ok else 1
    if "--jim-tozalash" in argv:
        return jim_tozalash_rejimi()
    nusxa = YagonaNusxa()
    if not nusxa.egalla(kutish=8.0 if "--admin-qayta" in argv else 0.0):
        if "--kichik" not in argv:  # Windows bilan ishga tushganda allaqachon ochiq bo'lsa — jim
            YagonaNusxa.boshqasini_och()
        return 0
    if monitor.psutil is None:
        vaqtincha = tk.Tk()
        vaqtincha.withdraw()
        _psutil_tayyorla(vaqtincha)
        vaqtincha.destroy()
    if monitor.psutil is not None:
        monitor.psutil.cpu_percent(None)  # birinchi o'lchov uchun
    threading.Thread(target=rejalashtirish.eski_sozlamalarni_kochir, daemon=True).start()
    ilova = Ilova(nusxa)
    if "--kichik" in argv:
        ilova.fonga_yashir()
    try:
        ilova.mainloop()
    finally:
        if ilova.tray is not None:
            ilova.tray.toxtat()
        nusxa.qoyib_yubor()
    return 0


if __name__ == "__main__":
    sys.exit(main())
