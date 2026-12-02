# 🧹 Kompyuter Nazoratchisi va Tozalagich

Kompyuter holatini kuzatish, **operativ xotirani (RAM) tozalash** va diskni **xavfsiz** tozalash uchun
to'liq o'zbek tilidagi dastur. Ikki ko'rinishda keladi:

| Versiya | Fayl | Kim uchun |
|---|---|---|
| 🪟 **Windows ilovasi** (oynali, sichqoncha bilan) | `windows_ilova.py` | Oddiy foydalanuvchilar uchun |
| ⌨️ **Konsol versiyasi** (terminal menyusi) | `main.py` | Tezkor ishlash, serverlar, Linux/macOS |

Ikkalasi ham bitta `tozalagich/` paketidan foydalanadi, shuning uchun himoya qoidalari, karantin,
tarix va sozlamalar umumiy.

> Dastur hech narsani sizning tasdig'ingizsiz o'chirmaydi. O'chirilgan fayllar avval
> **karantinga** olinadi va xohlagan paytda qayta tiklanishi mumkin.

## ⬇️ Tayyor dastur (Windows .exe)

Python o'rnatish shart emas — tayyor faylni ishga tushiring:

### 👉 [**tayyor_dastur/KompyuterTozalagich.exe**](tayyor_dastur/KompyuterTozalagich.exe)

| | |
|---|---|
| Versiya | 2.0.0 |
| Tizim | Windows 10 / 11 (64-bit) |
| Hajmi | ~12.3 MB, bitta fayl, o'rnatish talab qilinmaydi |
| SHA256 | `5A44AFE642084D36454AF53CB77313DC5319D2A5D545221824CFA3ECBC4776C6` |

**Qanday ishlatiladi:**
1. `KompyuterTozalagich.exe` faylini istalgan joyga (masalan, Ish stoliga) ko'chiring.
2. Ikki marta bosing — ilova ochiladi.
3. RAMni chuqur tozalash uchun ilovadagi **«🛡 Administrator rejimi»** tugmasini bosing
   (yoki faylni o'ng tugma bilan bosib → *Administrator sifatida ishga tushirish*).

> **Windows ogohlantirsa:** fayl raqamli imzoga ega bo'lmagani uchun Windows SmartScreen
> «Windows kompyuteringizni himoya qildi» deb chiqarishi mumkin. **«Batafsil» → «Baribir ishga
> tushirish»** ni bosing. Fayl haqiqiyligini tekshirish uchun PowerShell'da:
> `Get-FileHash KompyuterTozalagich.exe` — natija yuqoridagi SHA256 bilan bir xil bo'lishi kerak.

Kodni o'zgartirgandan keyin yangi `.exe` yasash uchun `exe_yasash.bat` ni ishga tushiring
(natija `dist\` papkasida chiqadi; tarqatish uchun uni `tayyor_dastur\` ga ko'chiring).

---

## ✨ Imkoniyatlar

| Bo'lim | Nima qiladi |
|---|---|
| ⚡ **RAMni tozalash** | Dasturlar ishlatmay turgan xotirani bo'shatadi (Windows: har bir dasturning ishchi to'plami; Administrator rejimida tizimning standby keshi ham). Dasturlar yopilmaydi, ma'lumot yo'qolmaydi. **Avtomatik rejim**: RAM belgilangan foizdan oshsa, har N daqiqada o'zi tozalaydi |
| 🏠 **Bosh sahifa / jonli monitor** | CPU, RAM, disk, disk/tarmoq tezligi, batareya, harorat, eng og'ir dasturlar |
| 🩺 **Salomatlik tahlili** | Disk to'lishi, RAM yetishmasligi, uzoq vaqt o'chirilmaganlik, harorat haqida ogohlantirish |
| ⚙ **Jarayonlar** | Dasturlarni CPU/RAM bo'yicha saralash, qidirish va **yopish** (muhim tizim jarayonlari himoyalangan) |
| 🚀 **Avtozagruzka** | Kompyuter yoqilganda ishga tushadigan dasturlar; Windowsda bir bosishda o'chirish/yoqish (Task Manager usuli, qaytariladi) |
| 🧹 **Keraksiz fayllar** | Temp, brauzer keshi, eskiz keshi, crash-dump, pip/npm keshi, savat; papkalardagi `.tmp`, `.bak`, `.log`, `Thumbs.db`, bo'sh fayllar |
| 🗂 **Dublikatlar** | Mazmuni 100% bir xil fayllar (hajm → qisman xesh → to'liq BLAKE2 xesh), aqlli tanlov bilan |
| 📦 **Katta / eski fayllar** | Belgilangan hajmdan katta yoki uzoq vaqt ishlatilmagan fayllar |
| 📊 **Papkalar hajmi** | Diskda nima ko'p joy egallayotganini ko'rsatadi; papkalar ichiga kirib borish mumkin |
| 📁 **Bo'sh papkalar** | Ichida hech narsa yo'q papkalarni topib o'chiradi (konsol) |
| ♻ **Karantin va tarix** | O'chirilganlarni qayta tiklash, karantinni bo'shatish, barcha amallar tarixi |
| 🧭 **To'liq tozalash** | Hammasini qadamma-qadam bajaradigan yordamchi, oxirida RAM ham (konsol) |

## 🛡️ Xavfsizlik

- Tizim papkalari (`Windows`, `Program Files`, `ProgramData`, `/usr`, `/etc`, `/System` …) **hech qachon** tekshirilmaydi va o'chirilmaydi.
- `pagefile.sys`, `hiberfil.sys`, `ntuser.dat`, `desktop.ini` kabi muhim fayllar himoyalangan.
- `node_modules`, `.git`, `venv`, `AppData` kabi dasturiy papkalar oddiy skanerlashda o'tkazib yuboriladi.
- Brauzer tozalashda faqat kesh o'chiriladi — **parollar, tarix va xatcho'plarga tegilmaydi**.
- `csrss.exe`, `lsass.exe`, `svchost.exe`, `winlogon.exe` kabi muhim jarayonlarni yopib bo'lmaydi.
- Avtozagruzkadagi dastur o'chirilmaydi — faqat avtomatik ishga tushishi to'xtatiladi.
- Har bir tozalash alohida karantin to'plamiga saqlanadi va `manifest.json` orqali asl joyiga qaytariladi.

## 📦 O'rnatish

**Talab:** Python 3.8 yoki undan yangi (Windows ilovasi uchun Python bilan birga keladigan `tkinter` yetarli).

```bash
pip install -r requirements.txt
```

## 🪟 Windows ilovasini ishga tushirish

Eng oson yo'li — **`windows_ilova.bat`** faylini ikki marta bosing (u `psutil` ni o'zi o'rnatadi).

Yoki buyruq bilan:

```bash
pythonw windows_ilova.py     # konsol oynasisiz
python  windows_ilova.py
```

### Alohida .exe fayl yasash

Python o'rnatilmagan kompyuterlarda ishlatish uchun **`exe_yasash.bat`** ni ishga tushiring.
U PyInstaller orqali bitta faylli ilova yig'adi:

```
dist\KompyuterTozalagich.exe     (~12 MB)
```

Bu faylni istalgan Windows 10/11 kompyuterga ko'chirib ishlatish mumkin.

> **RAMni chuqur tozalash** (tizim keshi) uchun ilovani **Administrator** sifatida oching —
> ilova ichidagi «🛡 Administrator rejimi» tugmasini bosish kifoya.

## ⌨️ Konsol versiyasi

```bash
python main.py              # asosiy menyu
python main.py --ram        # RAMni darhol tozalash, savol bermasdan
python main.py --monitor    # jonli monitor
python main.py --malumot    # kompyuter haqida ma'lumot va salomatlik tahlili
python main.py --tozalash   # to'liq tozalash yordamchisi
python main.py --rangsiz    # ranglarsiz rejim
python main.py --help       # barcha parametrlar
python -m tozalagich        # main.py bilan bir xil
```

Windowsda `ishga_tushirish.bat` ni ikki marta bosish ham mumkin.

Paket sifatida o'rnatilsa (`pip install .`), ikkita buyruq paydo bo'ladi:
`kompyuter-tozalagich` (konsol) va `kompyuter-tozalagich-oyna` (Windows ilovasi).

### RAM tozalash qanday ishlaydi?

| Tizim | Oddiy rejim | Administrator / root |
|---|---|---|
| Windows | Har bir dasturning ishchi to'plami qisqartiriladi (`EmptyWorkingSet`) | + tizim ishchi to'plamlari, o'zgartirilgan sahifalar va **standby keshi** tozalanadi |
| Linux | — | Sahifa keshi tozalanadi (`drop_caches`) |
| macOS | — | `purge` buyrug'i |

Dasturlar kerakli xotirani keyin qayta yuklaydi, shuning uchun samara vaqtinchalik bo'lishi mumkin.
Doimiy samara uchun og'ir dasturlarni yoping va avtozagruzkani kamaytiring.

## ⚙️ Sozlamalar

Konsolda **15 — Sozlamalar**, Windows ilovasida **🔧 Sozlamalar** bo'limida o'zgartiriladi (umumiy):

| Sozlama | Standart | Ma'nosi |
|---|---|---|
| Eski fayl chegarasi | 180 kun | Shuncha kun o'zgarmagan fayl "eski" hisoblanadi |
| Katta fayl chegarasi | 200 MB | "Katta fayllar" qidiruvi uchun minimal hajm |
| Dublikat minimal hajmi | 10 KB | Bundan kichik fayllar dublikat qidirishda hisobga olinmaydi |
| Karantin muddati | 30 kun | Shundan keyin karantinni tozalash eslatiladi |
| Qo'shimcha papkalar | — | Shaxsiy papkalardan tashqari skanerlanadigan papkalar |
| Avtomatik RAM tozalash | o'chiq, 85%, 10 daqiqa | Windows ilovasi ochiq turganda ishlaydi |

Dastur ma'lumotlari shu papkada saqlanadi:

```
~/.kompyuter_tozalagich/        (Windowsda: C:\Users\<siz>\.kompyuter_tozalagich)
├── sozlamalar.json
├── tarix.json
├── xatolar.log
├── hisobotlar/
└── karantin/<sana_vaqt>/manifest.json
```

Boshqa joy kerak bo'lsa, `KOMPYUTER_TOZALAGICH_PAPKA` muhit o'zgaruvchisini o'rnating.

## 🗂️ Loyiha tuzilishi

```
kompyuter_tozalagich/
├── tayyor_dastur/
│   └── KompyuterTozalagich.exe   # ⬇️ tayyor Windows dasturi
├── windows_ilova.py        # 🪟 grafik Windows ilovasi (tkinter)
├── windows_ilova.bat       #    uni ikki marta bosib ochish
├── exe_yasash.bat          #    bitta .exe faylga yig'ish (PyInstaller)
├── main.py                 # ⌨️ konsol versiyasi
├── ishga_tushirish.bat     #    uni ikki marta bosib ochish
├── tozalagich/             # umumiy paket (ikkala versiya uchun)
│   ├── __init__.py         # versiya
│   ├── __main__.py         # python -m tozalagich
│   ├── ilova.py            # konsol menyusi, buyruq qatori
│   ├── xotira.py           # ⚡ RAM tozalash
│   ├── avtozagruzka.py     # 🚀 avtomatik ishga tushadigan dasturlar
│   ├── monitor.py          # monitoring, jarayonlar, salomatlik tahlili
│   ├── skaner.py           # keraksiz/katta/eski fayllar, papkalar hajmi, bo'sh papkalar
│   ├── dublikat.py         # takroriy fayllar
│   ├── tozalash.py         # himoya, karantin, o'chirish, tarix, sozlamalar
│   └── ui.py               # konsol: ranglar, jadvallar, kiritish
├── tests/                  # pytest testlari
├── requirements.txt
├── requirements-dev.txt
└── pyproject.toml
```

Barcha fayl o'chirish amallari faqat `tozalash.py` orqali bajariladi — himoya tekshiruvi bitta joyda.

## 🧪 Testlar

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Testlar vaqtinchalik papkada ishlaydi va sizning haqiqiy fayllaringiz yoki sozlamalaringizga tegmaydi.

## 📝 O'zgarishlar

**2.0.0**
- 🪟 Yangi **Windows ilovasi** (`windows_ilova.py`): 11 bo'limli oynali interfeys, fonda ishlaydigan skanerlar, ustun bo'yicha saralash, `.exe` yig'ish skripti.
- ⬇️ Tayyor `tayyor_dastur/KompyuterTozalagich.exe` loyiha bilan birga keladi.
- ⚡ **RAMni tozalash** (konsol: 4-band va `--ram`; ilova: alohida bo'lim va bosh sahifadagi tugma). Avtomatik rejim.
- 🚀 **Avtozagruzka** boshqaruvi.
- 📊 **Papkalar hajmi** tahlili.
- ⚙ Jarayonlarni **yopish** (muhim tizim jarayonlari himoyalangan).
- To'liq tozalash yordamchisiga 5-bosqich — RAM qo'shildi.
- Salomatlik tahlilida bir xil nomli jarayonlar takrorlanmaydi.
- Konsolsiz (`pythonw`) ishga tushganda chiqish oqimi yo'qligi sababli yiqilish oldi olindi.

**1.1.0**
- Loyiha `tozalagich/` paketiga ajratildi; `python -m tozalagich` va `pip install .` qo'llab-quvvatlanadi.
- Buyruq qatori parametrlari: `--monitor`, `--malumot`, `--tozalash`, `--versiya`, `--help`.
- Tuzatildi: bir soniyada ikki marta karantinga olinganda oldingi to'plam manifesti ustidan yozilishi.
- Sozlamalar fayli tekshiriladi; saqlab bo'lmasa xato ko'rsatiladi.
- `requirements.txt`, `pyproject.toml`, testlar va README qo'shildi.
