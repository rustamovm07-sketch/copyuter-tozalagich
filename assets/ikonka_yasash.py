# -*- coding: utf-8 -*-
"""
Dastur ikonkasini yaratadi:  assets/ikonka.ico (16–256 px) va assets/ikonka.png (256 px).
Ishga tushirish:  python assets/ikonka_yasash.py      (Pillow kerak)
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

O = 1024  # chizish o'lchami (keyin kichraytiriladi — chiziqlar silliq chiqadi)
PAPKA = os.path.dirname(os.path.abspath(__file__))


def gradient(o, a, b):
    """Chap-yuqoridan o'ng-pastga gradient."""
    rasm = Image.new("RGB", (o, o))
    px = rasm.load()
    for y in range(o):
        for x in range(o):
            t = (x + y) / (2 * (o - 1))
            px[x, y] = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return rasm


def yulduz(d, cx, cy, r, rang):
    """To'rt uchli yaltiroq yulduzcha."""
    nuqtalar = []
    for i in range(8):
        burchak = math.pi / 4 * i - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.28
        nuqtalar.append((cx + rr * math.cos(burchak), cy + rr * math.sin(burchak)))
    d.polygon(nuqtalar, fill=rang)


def yasash():
    fon = gradient(256, (37, 99, 235), (124, 58, 237)).resize((O, O), Image.BICUBIC)
    niqob = Image.new("L", (O, O), 0)
    ImageDraw.Draw(niqob).rounded_rectangle((40, 40, O - 40, O - 40), radius=220, fill=255)

    # soya
    soya = Image.new("RGBA", (O, O), (0, 0, 0, 0))
    ImageDraw.Draw(soya).rounded_rectangle((52, 70, O - 28, O - 14), radius=220, fill=(15, 23, 42, 110))
    soya = soya.filter(ImageFilter.GaussianBlur(18))

    rasm = Image.new("RGBA", (O, O), (0, 0, 0, 0))
    rasm.alpha_composite(soya)
    asosiy = Image.new("RGBA", (O, O), (0, 0, 0, 0))
    asosiy.paste(fon, (0, 0), niqob)
    # yuqori qismdagi yengil yaltirash
    yaltiroq = Image.new("RGBA", (O, O), (0, 0, 0, 0))
    ImageDraw.Draw(yaltiroq).ellipse((-200, -620, O + 200, 430), fill=(255, 255, 255, 38))
    ichki = Image.new("RGBA", (O, O), (0, 0, 0, 0))
    ichki.paste(yaltiroq, (0, 0), niqob)
    asosiy.alpha_composite(ichki)
    rasm.alpha_composite(asosiy)

    d = ImageDraw.Draw(rasm)
    oq = (255, 255, 255, 255)
    # supurgi dastasi (diagonal)
    d.line((690, 230, 455, 560), fill=oq, width=62)
    d.ellipse((659, 199, 721, 261), fill=oq)
    # bog'lam
    d.polygon([(400, 520), (500, 590), (470, 635), (370, 565)], fill=(226, 232, 240, 255))
    # cho'tka (yelpig'ich shaklida)
    d.polygon([(380, 560), (480, 630), (360, 830), (250, 820), (180, 760), (205, 690)], fill=oq)
    for i in range(5):  # cho'tka chiziqlari
        t = i / 4
        x1, y1 = 405 + 55 * t, 590 + 30 * t
        x2, y2 = 200 + 150 * t, 745 + 75 * t
        d.line((x1, y1, x2, y2), fill=(124, 58, 237, 150), width=12)
    # yaltiroq yulduzchalar
    yulduz(d, 700, 640, 120, oq)
    yulduz(d, 805, 470, 60, (255, 255, 255, 230))
    yulduz(d, 300, 300, 70, (255, 255, 255, 220))

    png = rasm.resize((256, 256), Image.LANCZOS)
    png.save(os.path.join(PAPKA, "ikonka.png"))
    olchamlar = [(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)]
    rasm.resize((256, 256), Image.LANCZOS).save(os.path.join(PAPKA, "ikonka.ico"), sizes=olchamlar)
    print("Tayyor:", os.path.join(PAPKA, "ikonka.ico"))
    return rasm


def ornatuvchi_rasmlari(ikonka):
    """O'rnatuvchi (Inno Setup) oynasi uchun rasmlar: chapdagi katta panel va yuqoridagi kichik ikonka.
    Har biri 100% va 200% ekran masshtabi uchun (24-bitli BMP)."""
    for k in (1, 2):
        w, h = 164 * k, 314 * k
        panel = gradient(256, (37, 99, 235), (124, 58, 237)).resize((w, h), Image.BICUBIC).convert("RGBA")
        d = ImageDraw.Draw(panel)
        # orqa fondagi yaltiroq yulduzchalar
        for cx, cy, r in ((0.18, 0.12, 9), (0.82, 0.22, 6), (0.75, 0.80, 11), (0.15, 0.88, 7), (0.55, 0.06, 5)):
            yulduz(d, cx * w, cy * h, r * k, (255, 255, 255, 90))
        i = int(120 * k)
        panel.alpha_composite(ikonka.resize((i, i), Image.LANCZOS), ((w - i) // 2, int(h * 0.30)))
        panel.convert("RGB").save(os.path.join(PAPKA, f"ornatuvchi_katta{'' if k == 1 else '@2x'}.bmp"))

        s = 55 * k
        kichik = Image.new("RGBA", (s, s), (255, 255, 255, 255))
        kichik.alpha_composite(ikonka.resize((s, s), Image.LANCZOS))
        kichik.convert("RGB").save(os.path.join(PAPKA, f"ornatuvchi_kichik{'' if k == 1 else '@2x'}.bmp"))
    print("Tayyor: o'rnatuvchi rasmlari")


if __name__ == "__main__":
    ornatuvchi_rasmlari(yasash())
