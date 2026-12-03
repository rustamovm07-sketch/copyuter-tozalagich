# 🧹 Kompyuter Nazoratchisi va Tozalagich 3.0

Kompyuterni **tezlashtirish**, **operativ xotirani (RAM) tozalash**, diskni **xavfsiz** tozalash va
kompyuter holatini kuzatish uchun to'liq o'zbek tilidagi dastur. Fayllarni skanerlash **C++ da yozilgan
ko'p oqimli dvigatel** bilan ishlaydi — Python versiyasidan 3–5 barobar tezroq.

| Versiya | Fayl | Kim uchun |
|---|---|---|
| 🪟 **Windows ilovasi** (oynali, sichqoncha bilan) | `windows_ilova.py` | Oddiy foydalanuvchilar uchun |
| ⌨️ **Konsol versiyasi** (terminal menyusi) | `main.py` | Tezkor ishlash, serverlar, Linux/macOS |

Ikkalasi ham bitta `tozalagich/` paketidan foydalanadi, shuning uchun himoya qoidalari, karantin,
tarix va sozlamalar umumiy.

> Dastur hech narsani sizning tasdig'ingizsiz o'chirmaydi. O'chirilgan fayllar avval
> **karantinga** olinadi va xohlagan paytda qayta tiklanishi mumkin.

## ⬇️ Yuklab olish va o'rnatish

Microsoft Store'dagi ilovalar kabi: avval o'rnatuvchi (setup) bilan o'rnatiladi, keyin kompyuterda
haqiqiy dastur sifatida turadi. Python o'rnatish shart emas.

### 👉 [**KompyuterTozalagich_Setup_3.0.0.exe ni yuklab olish**](https://github.com/rustamovm07-sketch/copyuter-tozalagich/raw/main/tayyor_dastur/KompyuterTozalagich_Setup_3.0.0.exe)

| | |
|---|---|
| Versiya | 3.0.0 (C++ tezkor skaner ichida) |
| Tizim | Windows 10 / 11 (64-bit) |
| Hajmi | 20.7 MB |
| SHA256 | `8B342CACE7A977BFBC6302654E17C94CACB9D290D8FC5BCD8F710C19B44C1782` |

**O'rnatish (3 qadam):**
1. Yuklab olingan `KompyuterTozalagich_Setup_3.0.0.exe` ni ikki marta bosing va Windows
   so'raganda **«Ha»** ni bosing (Administrator huquqi kerak).
2. «Keyingi» → kerakli belgilarni qoldiring: **Ish stolida yorliq** va
   **Windows bilan birga fonda ishga tushirish** (tavsiya etiladi) → «O'rnatish».
3. «Tugatish» — dastur darhol ochiladi.

**O'rnatilgandan keyin:**
- **Start menyusi** va **Ish stolida** o'z ikonkasi bilan «Kompyuter Tozalagich» paydo bo'ladi
  (Start yoki vazifalar paneliga qadab qo'yish mumkin).
- 🛡 Dastur **faqat Administrator sifatida ishlaydi**: har ochilganda Windows ruxsat so'raydi
  («Ha» ni bosing). Shu tufayli RAM, Windows keshi va tizim fayllari to'liq tozalanadi.
- Kompyuter yoqilganda dastur **o'zi fonda, Administrator sifatida ishga tushadi** (UAC so'ramasdan) —
  soat yonidagi 🧹 ikonkada. Buning uchun Vazifalar rejalashtiruvchisidagi
  `KompyuterTozalagich_Avtostart` vazifasi ishlatiladi.
- Dastur `C:\Program Files\Kompyuter Tozalagich` ga o'rnatiladi va
  «Sozlamalar → Ilovalar → O'rnatilgan ilovalar» ro'yxatida ko'rinadi, u yerdan **o'chiriladi**.
- Yangi versiyani o'rnatish uchun yangi setup'ni ishga tushirish kifoya — eski versiya ustidan yangilanadi.

**Fonda ishlash:**
- Oynani ✕ bilan yopsangiz, dastur yopilmaydi — soat yonidagi 🧹 ikonkada ishlashda davom etadi.
- Ikonkani ikki marta bosing — oyna qaytadi. O'ng tugma menyusi: **RAMni tozalash**,
  **Bir bosishda tezlashtirish**, **Chiqish**. Ikonka ustida RAM bandligi ko'rinadi.
- Dastur doim bitta nusxada ishlaydi: yorliqni qayta bossangiz, ochiq oyna oldinga chiqadi.
- Butunlay yopish uchun: ikonka → **Chiqish**. ✕ ni bosganda to'liq yopilishi uchun
  «Sozlamalar → Oyna yopilganda fonda ishlashda davom etish» belgisini olib tashlang.

Dastur doim Administrator sifatida ishlagani uchun RAMni chuqur tozalash, Windows yangilanishlari
keshi va tiklash nuqtasi kabi imkoniyatlar har doim ochiq.

> **Windows ogohlantirsa:** fayl raqamli imzoga ega bo'lmagani uchun Windows SmartScreen
> «Windows kompyuteringizni himoya qildi» deb chiqarishi mumkin. **«Batafsil» → «Baribir ishga
> tushirish»** ni bosing. Fayl haqiqiyligini tekshirish uchun PowerShell'da:
> `Get-FileHash KompyuterTozalagich_Setup_3.0.0.exe` — natija yuqoridagi SHA256 bilan bir xil bo'lishi kerak.

---

## ✨ Imkoniyatlar

### Asosiy
| Bo'lim | Nima qiladi |
|---|---|
| 🏠 **Bosh sahifa** | CPU, RAM, disk ko'rsatkichlari va **salomatlik balli (0–100)**; bir bosishda tezlashtirish tugmasi |
| 🚀 **Bir bosishda tezlashtirish** *(3.0)* | RAM + vaqtinchalik fayllar + DirectX/GPU keshi + DNS keshi + (ixtiyoriy) «Yuqori unumdorlik» quvvat rejimi — bitta tugma bilan |
| ⚡ **RAMni tozalash** | Ishlatilmayotgan xotirani bo'shatadi (Administrator rejimida standby keshi ham). Dasturlar yopilmaydi. **Avtomatik rejim** |

### Tozalash
| Bo'lim | Nima qiladi |
|---|---|
| 🧹 **Keraksiz fayllar** | Temp, brauzer keshi, eskiz keshi, crash-dump, pip/npm keshi, savat, **DirectX/GPU shader keshi** *(3.0)*; Administrator rejimida **Windows yangilanishlari keshi, Delivery Optimization, eski tizim jurnallari va xato hisobotlari** *(3.0)* |
| 🕵 **Maxfiylik izlari** *(3.0)* | Oxirgi ochilgan fayllar ro'yxati, jump list, Office va Explorer keshlari (fayllarning o'ziga tegilmaydi) |
| 🗂 **Dublikatlar** | Mazmuni 100% bir xil fayllar (hajm → qisman xesh → to'liq BLAKE2 xesh), aqlli tanlov bilan |
| 📦 **Katta / eski fayllar** | Belgilangan hajmdan katta yoki uzoq vaqt ishlatilmagan fayllar |
| 📊 **Papkalar hajmi** | Diskda nima ko'p joy egallayotganini ko'rsatadi; papkalar ichiga kirib borish mumkin |
| 🧩 **Fayl turlari tahlili** *(3.0)* | Joyni video, rasm, arxiv, dastur va boshqalar qanchadan egallayotgani — grafik bilan |
| 🔥 **Fayl maydalagich** *(3.0)* | Fayl ustiga 1/3/7 marta tasodifiy ma'lumot yozib o'chiradi — qayta tiklab bo'lmaydi |

### Asboblar
| Bo'lim | Nima qiladi |
|---|---|
| 📀 **O'rnatilgan dasturlar** *(3.0)* | Barcha dasturlar hajmi va sanasi bilan; qidirish va o'chirish |
| ⏻ **Avtozagruzka** | Kompyuter yoqilganda ishga tushadigan dasturlarni o'chirish/yoqish (qaytariladi) |
| ⚙ **Jarayonlar** | CPU/RAM bo'yicha saralash, qidirish va yopish (muhim tizim jarayonlari himoyalangan) |
| 🌐 **Internet va tarmoq** *(3.0)* | Yuklab olish tezligi, 5 ta saytgacha ping, DNS keshini tozalash, lokal/tashqi IP |
| 💽 **Disk salomatligi** *(3.0)* | SSD/HDD holati (SMART), harorat, eskirish, ishlagan soat; bo'limlar to'lganligi |
| 🔋 **Quvvat rejimi** *(3.0)* | Muvozanatli / Yuqori unumdorlik / Tejash rejimlarini almashtirish, batareya holati |
| ↩ **Tiklash nuqtasi** *(3.0)* | Windows tizimni tiklash nuqtasini yaratish va ro'yxati |
| ♻ **Karantin va tarix** | O'chirilganlarni qayta tiklash, karantinni bo'shatish, barcha amallar tarixi |

## ⚙️ Sozlamalar

Konsolda **15 — Sozlamalar**, Windows ilovasida **🔧 Sozlamalar** bo'limida (umumiy):

| Sozlama | Standart | Ma'nosi |
|---|---|---|
| 🎨 Mavzu *(3.0)* | yorug' | Yorug' yoki **qorong'i** ko'rinish |
| 🎨 Asosiy rang *(3.0)* | ko'k | 6 ta rang: ko'k, yashil, binafsha, to'q sariq, qizil, moviy |
| 🔠 Shrift o'lchami *(3.0)* | 100% | 80–140% — ko'zi charchaganlar uchun |
| 🪟 Windows bilan ishga tushirish *(3.0)* | o'chiq | Kompyuter yoqilganda kichraytirilgan holda ochiladi |
| ⏰ Rejalashtirilgan tozalash *(3.0)* | o'chiq | Har kuni yoki har haftada belgilangan soatda xavfsiz tozalash (Windows vazifalar rejalashtiruvchisi), natija ekran burchagida xabar qilinadi |
| 🚫 Istisnolar *(3.0)* | — | Bu papka va fayllarga dastur hech qachon tegmaydi |
| 🧹 Standart tozalash usuli *(3.0)* | aqlli | Aqlli / doim karantinga / doim butunlay |
| ♻ Karantinni avtomatik bo'shatish *(3.0)* | o'chiq | Muddati o'tgan karantin dastur ochilganda o'chiriladi |
| 🔔 Ogohlantirishlar *(3.0)* | yoqiq, 90%, 10 GB | RAM to'lsa yoki diskda joy kam qolsa ekran burchagida xabar |
| 💾 Eksport / import *(3.0)* | — | Sozlamalarni faylga saqlash va boshqa kompyuterga ko'chirish |
| Eski / katta fayl chegarasi | 180 kun / 200 MB | Qidiruvlar uchun |
| Dublikat minimal hajmi | 10 KB | Bundan kichik fayllar hisobga olinmaydi |
| Karantin muddati | 30 kun | Eslatma va avtomatik bo'shatish uchun |
| Qo'shimcha papkalar | — | Shaxsiy papkalardan tashqari skanerlanadigan papkalar |
| Avtomatik RAM tozalash | o'chiq, 85%, 10 daqiqa | Windows ilovasi ochiq turganda ishlaydi |

## ⚡ C++ tezkor skaner

Fayl tizimini aylanib chiqish `cpp/tez.cpp` da yozilgan va `tozalagich/_tez.dll` ga yig'ilgan.
U bir nechta oqimda (8 tagacha) `FindFirstFileExW` (katta buferli rejim) bilan ishlaydi, uzun yo'llarni
(`\\?\`) qo'llab-quvvatlaydi va symlink/junction'larga kirmaydi. Python `ctypes` orqali chaqiradi —
qo'shimcha kutubxona kerak emas. DLL topilmasa, dastur avtomatik ravishda Python skaneriga o'tadi
(natija bir xil, testlar buni tekshiradi).

| Amal (uy papkasi, ~110 000 fayl) | Python | C++ | Tezlik |
|---|---|---|---|
| Barcha fayllarni aylanish | 1.58 s | 0.36 s | **4.4×** |
| Eng katta 300 ta fayl | 1.59 s | 0.35 s | **4.5×** |
| Eski fayllar | 1.65 s | 0.33 s | **5.0×** |
| Papkalar hajmi (uy papkasi) | 15.4 s | 5.7 s | **2.7×** |
| Papkalar hajmi (`C:\`) | 15.5 s | 3.6 s | **4.3×** |

DLL ni qayta yig'ish (MinGW-w64 kerak): `cpp\yigish.bat`.
C++ skanerni o'chirish (taqqoslash uchun): `KOMPYUTER_TOZALAGICH_TEZ=0` muhit o'zgaruvchisi.

## 🛡️ Xavfsizlik

- Tizim papkalari (`Windows`, `Program Files`, `ProgramData`, `/usr`, `/etc`, `/System` …) **hech qachon** tekshirilmaydi va o'chirilmaydi. Istisno: Administrator rejimida aniq belgilangan keshlar (`Windows\Temp`, `SoftwareDistribution\Download` va h.k.).
- Siz qo'shgan **istisnolar** hamma joyda (C++ skaner, maydalagich, karantin) hisobga olinadi.
- `pagefile.sys`, `hiberfil.sys`, `ntuser.dat`, `desktop.ini` kabi muhim fayllar himoyalangan.
- `node_modules`, `.git`, `venv`, `AppData` kabi dasturiy papkalar oddiy skanerlashda o'tkazib yuboriladi.
- Brauzer tozalashda faqat kesh o'chiriladi — **parollar, tarix va xatcho'plarga tegilmaydi**.
- `csrss.exe`, `lsass.exe`, `svchost.exe`, `winlogon.exe` kabi muhim jarayonlarni yopib bo'lmaydi.
- Rejalashtirilgan va bir bosishli tozalash faqat **«past» xavfli** (butunlay xavfsiz) toifalarga tegadi.
- Tarmoq funksiyalari faqat siz tugmani bosganingizda ishlaydi; dastur hech qanday ma'lumot yubormaydi.

## 📦 O'rnatish

**Talab:** Python 3.8 yoki undan yangi (Windows ilovasi uchun Python bilan birga keladigan `tkinter` yetarli).

```bash
pip install -r requirements.txt
```

## 🪟 Windows ilovasini ishga tushirish

Eng oson yo'li — **`windows_ilova.bat`** faylini ikki marta bosing (u `psutil` ni o'zi o'rnatadi).

```bash
pythonw windows_ilova.py                  # konsol oynasisiz
python  windows_ilova.py --kichik         # oynasiz, faqat soat yonidagi ikonkada ishga tushirish
python  windows_ilova.py --jim-tozalash   # oynasiz xavfsiz tozalash + bildirishnoma
```

### .exe va o'rnatuvchi (setup) yasash

**`exe_yasash.bat`** ni ishga tushiring. U:
1. kutubxonalarni o'rnatadi (`psutil`, `pystray`, `pillow`, `pyinstaller`);
2. MinGW bo'lsa, C++ DLL ni qayta yig'adi;
3. PyInstaller orqali ikonkali, bitta faylli `dist\KompyuterTozalagich.exe` yasaydi;
4. [Inno Setup 6](https://jrsoftware.org/isinfo.php) bo'lsa (`winget install JRSoftware.InnoSetup`),
   `installer\setup.iss` dan `dist\KompyuterTozalagich_Setup_3.0.0.exe` o'rnatuvchisini yasaydi.

Ikonka va o'rnatuvchi rasmlari `assets\ikonka_yasash.py` bilan chiziladi. Tarqatish uchun
`dist\KompyuterTozalagich_Setup_3.0.0.exe` ni `tayyor_dastur\` ga ko'chiring.

## ⌨️ Konsol versiyasi

```bash
python main.py                  # asosiy menyu (17 — qo'shimcha asboblar)
python main.py --tezlash        # bir bosishda tezlashtirish
python main.py --ram            # RAMni darhol tozalash, savol bermasdan
python main.py --jim-tozalash   # savolsiz xavfsiz tozalash (skriptlar uchun)
python main.py --monitor        # jonli monitor
python main.py --malumot        # kompyuter haqida ma'lumot va salomatlik tahlili
python main.py --tozalash       # to'liq tozalash yordamchisi
python main.py --rangsiz        # ranglarsiz rejim
python main.py --help           # barcha parametrlar
python -m tozalagich            # main.py bilan bir xil
```

Windowsda `ishga_tushirish.bat` ni ikki marta bosish ham mumkin. Paket sifatida o'rnatilsa
(`pip install .`), `kompyuter-tozalagich` (konsol) va `kompyuter-tozalagich-oyna` (Windows ilovasi)
buyruqlari paydo bo'ladi.

### RAM tozalash qanday ishlaydi?

| Tizim | Oddiy rejim | Administrator / root |
|---|---|---|
| Windows | Har bir dasturning ishchi to'plami qisqartiriladi (`EmptyWorkingSet`) | + tizim ishchi to'plamlari, o'zgartirilgan sahifalar va **standby keshi** tozalanadi |
| Linux | — | Sahifa keshi tozalanadi (`drop_caches`) |
| macOS | — | `purge` buyrug'i |

Dasturlar kerakli xotirani keyin qayta yuklaydi, shuning uchun samara vaqtinchalik bo'lishi mumkin.
Doimiy samara uchun og'ir dasturlarni yoping va avtozagruzkani kamaytiring.

### Ma'lumotlar papkasi

```
~/.kompyuter_tozalagich/        (Windowsda: C:\Users\<siz>\.kompyuter_tozalagich)
├── sozlamalar.json
├── tarix.json
├── xatolar.log
└── karantin/<sana_vaqt>/manifest.json
```

Boshqa joy kerak bo'lsa, `KOMPYUTER_TOZALAGICH_PAPKA` muhit o'zgaruvchisini o'rnating.

## 🗂️ Loyiha tuzilishi

```
kompyuter_tozalagich/
├── tayyor_dastur/
│   └── KompyuterTozalagich_Setup_3.0.0.exe   # ⬇️ o'rnatuvchi (setup)
├── windows_ilova.py        # 🪟 grafik Windows ilovasi (tkinter): 20 bo'lim, mavzular, fon rejimi (tray)
├── assets/                 # ilova ikonkasi, o'rnatuvchi rasmlari va ularni chizuvchi skript
├── installer/              # Inno Setup o'rnatuvchisi (setup.iss), o'zbekcha tarjima, .exe ma'lumotlari
├── main.py                 # ⌨️ konsol versiyasi
├── cpp/
│   ├── tez.cpp             # ⚡ C++ ko'p oqimli skaner
│   └── yigish.bat          #    uni _tez.dll ga yig'ish (MinGW-w64)
├── tozalagich/             # umumiy paket (ikkala versiya uchun)
│   ├── _tez.dll            # yig'ilgan C++ skaner
│   ├── tez.py              # C++ skanerga ctypes ko'prigi
│   ├── ilova.py            # konsol menyusi, buyruq qatori
│   ├── konsol_asboblar.py  # konsol: qo'shimcha asboblar menyusi (17)
│   ├── asboblar.py         # disk salomatligi, dasturlar, quvvat, tiklash nuqtasi, fayl turlari, maydalagich
│   ├── tarmoq.py           # internet tezligi, ping, DNS, IP
│   ├── rejalashtirish.py   # tezlashtirish, rejalashtirilgan tozalash, Windows bilan ishga tushirish
│   ├── xotira.py           # RAM tozalash
│   ├── avtozagruzka.py     # avtomatik ishga tushadigan dasturlar
│   ├── monitor.py          # monitoring, jarayonlar, salomatlik tahlili
│   ├── skaner.py           # keraksiz/katta/eski fayllar, maxfiylik izlari, papkalar hajmi
│   ├── dublikat.py         # takroriy fayllar
│   ├── tozalash.py         # himoya, karantin, o'chirish, tarix, sozlamalar
│   └── ui.py               # konsol: ranglar, jadvallar, kiritish
├── tests/                  # pytest testlari (49 ta)
├── windows_ilova.bat, ishga_tushirish.bat, exe_yasash.bat
├── requirements.txt, requirements-dev.txt
└── pyproject.toml
```

Barcha fayl o'chirish amallari `tozalash.py` dagi himoya tekshiruvidan o'tadi.

## 🧪 Testlar

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Testlar vaqtinchalik papkada ishlaydi va sizning haqiqiy fayllaringiz yoki sozlamalaringizga tegmaydi.

## 📝 O'zgarishlar

**3.0.0**
- 🛡 Windows ilovasi **faqat Administrator sifatida ishlaydi** (.exe manifesti; Python orqali ochilsa — UAC bilan o'zini qayta ishga tushiradi). Windows bilan birga ishga tushirish va rejalashtirilgan tozalash endi «eng yuqori huquqli» vazifalar orqali — UAC so'ramasdan. Eski sozlamalar avtomatik ko'chiriladi.
- 📦 **O'rnatuvchi (setup)** — Microsoft Store ilovalari kabi: Program Files ga o'rnatiladi, Start menyusi va Ish stoli yorliqlari, «Sozlamalar → Ilovalar» da nashriyotchi, versiya va ikonka bilan ko'rinadi, u yerdan o'chiriladi, Windows bilan birga fonda ishga tushadi. Dastur endi faqat setup orqali tarqatiladi.
- 🧹 O'z **ikonkasi** (oyna, vazifalar paneli, yorliqlar va .exe).
- 🔔 **Fon rejimi**: ✕ bosilganda soat yonidagi ikonkaga yashirinadi; ikonka menyusidan RAM tozalash va tezlashtirish; dastur faqat bitta nusxada ishlaydi.
- 🛠 `exe_yasash.bat` tuzatildi — C++ DLL yig'ilgandan keyin .exe yaratilmay qolayotgan edi.
- ⚡ **C++ ko'p oqimli skaner** — fayl qidirish 3–5 barobar tezlashdi (DLL bo'lmasa Python skaneri ishlaydi).
- 🎨 Yangi dizayn: **qorong'i mavzu**, 6 ta asosiy rang, shrift o'lchami, guruhlangan yon menyu, ekran burchagidagi **bildirishnomalar**, bosh sahifada **salomatlik balli**.
- 10 ta yangi funksiya: bir bosishda tezlashtirish, disk salomatligi, o'rnatilgan dasturlar, fayl maydalagich, maxfiylik izlari, internet va tarmoq, fayl turlari tahlili, quvvat rejimi, tiklash nuqtasi, kengaytirilgan Windows tozalash (yangilanishlar keshi, DirectX keshi, tizim jurnallari).
- 10 ta yangi sozlama: mavzu, asosiy rang, shrift o'lchami, Windows bilan ishga tushirish, rejalashtirilgan tozalash, istisnolar, standart tozalash usuli, karantinni avtomatik bo'shatish, RAM/disk ogohlantirishlari, eksport/import.
- Konsol: **17 — Qo'shimcha asboblar** menyusi, `--tezlash` va `--jim-tozalash` parametrlari.

**2.0.0**
- 🪟 Yangi **Windows ilovasi**, tayyor `.exe`, **RAMni tozalash**, avtozagruzka, papkalar hajmi, jarayonlarni yopish.

**1.1.0**
- Loyiha `tozalagich/` paketiga ajratildi; buyruq qatori parametrlari, testlar va README qo'shildi.
