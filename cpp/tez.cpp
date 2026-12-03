// tez.cpp — Kompyuter Tozalagichning tezkor (C++) ko'p oqimli disk skaneri.
//
// Nega tezroq:
//   Windowsda papkani o'qishning asosiy vaqti yadroda (fayl tizimi va antivirus /
//   OneDrive filtr drayverlarida) o'tadi. Bitta oqimda C++ ham Python'dan deyarli
//   tez emas. Bu skaner esa papkalarni BIR VAQTDA bir nechta oqimda o'qiydi
//   (FindFirstFileExW + FIND_FIRST_EX_LARGE_FETCH), hisob-kitoblarni (hajm yig'indisi,
//   eng katta fayllar, kengaytmalar) har bir oqim o'zida bajaradi va oxirida birlashtiradi.
//
// DLL Python'ga ctypes orqali ulanadi (tozalagich/tez.py), shuning uchun Python
// sarlavha fayllari kerak emas va istalgan Python 3 versiyasi bilan ishlaydi.
//
// Yig'ish:  cpp\yigish.bat   (natija: tozalagich\_tez.dll)
//
// Qoidalar Python versiyasi (skaner.fayllarni_aylan) bilan bir xil:
//   • ramziy havolalar (symlink) va junction'lar kuzatilmaydi;
//   • "chetlash" ro'yxatidagi papka nomlari o'tkazib yuboriladi (node_modules, .git ...);
//   • yashirin_otkaz = 1 bo'lsa "." bilan boshlanuvchi papkalar o'tkazib yuboriladi;
//   • tekshir_himoya = 1 bo'lsa himoyalangan papkalarga kirilmaydi
//     ("ruxsat" ro'yxatidagilar bundan mustasno).
// Ro'yxatlar "|" bilan ajratilgan qatorlar; himoya/ruxsat yo'llari kichik harflarda.

#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#include <algorithm>
#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <functional>
#include <memory>
#include <mutex>
#include <queue>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

#define EKSPORT extern "C" __declspec(dllexport)

namespace {

const int VERSIYA = 2;
const wchar_t AJRATGICH = L'\x1f';  // maydonlar orasida
const wchar_t QATOR = L'\n';        // yozuvlar orasida
const size_t NAVBAT_CHEGARASI = 1 << 16;  // iterator navbatidagi eng ko'p yozuvlar

int oqimlar_soni() {
    unsigned n = std::thread::hardware_concurrency();
    if (n == 0) n = 4;
    return static_cast<int>(std::min(8u, std::max(2u, n)));
}

std::wstring kichik(std::wstring s) {
    if (!s.empty()) CharLowerBuffW(&s[0], static_cast<DWORD>(s.size()));
    return s;
}

std::vector<std::wstring> ajrat(const wchar_t* s, bool kichiklashtir) {
    std::vector<std::wstring> natija;
    if (!s) return natija;
    std::wstring joriy;
    for (const wchar_t* p = s;; ++p) {
        if (*p == L'|' || *p == 0) {
            if (!joriy.empty()) natija.push_back(kichiklashtir ? kichik(joriy) : joriy);
            joriy.clear();
            if (*p == 0) break;
        } else {
            joriy += *p;
        }
    }
    return natija;
}

// Python: yol == ildiz or yol.startswith(ildiz + "\\")
bool ichida(const std::wstring& yol, const std::wstring& ildiz) {
    if (yol.size() < ildiz.size() || yol.compare(0, ildiz.size(), ildiz) != 0) return false;
    return yol.size() == ildiz.size() || yol[ildiz.size()] == L'\\';
}

// 260 belgidan uzun yo'llar uchun "\\?\" prefiksi.
std::wstring uzun_yol(const std::wstring& p) {
    if (p.compare(0, 4, L"\\\\?\\") == 0) return p;
    if (p.compare(0, 2, L"\\\\") == 0) return L"\\\\?\\UNC\\" + p.substr(2);
    return L"\\\\?\\" + p;
}

bool havolami(const WIN32_FIND_DATAW& fd) {
    return (fd.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT) &&
           (fd.dwReserved0 == IO_REPARSE_TAG_SYMLINK || fd.dwReserved0 == IO_REPARSE_TAG_MOUNT_POINT);
}

double unix_vaqt(const FILETIME& ft) {
    ULARGE_INTEGER u;
    u.LowPart = ft.dwLowDateTime;
    u.HighPart = ft.dwHighDateTime;
    return (static_cast<double>(u.QuadPart) - 116444736000000000.0) / 1e7;
}

struct Sozlama {
    std::vector<std::wstring> chetlash, himoya, ruxsat;
    bool yashirin_otkaz = false;
    bool tekshir_himoya = true;

    bool himoyalangan(const std::wstring& yol) const {
        if (himoya.empty()) return false;
        std::wstring k = kichik(yol);
        for (const auto& r : ruxsat)
            if (ichida(k, r)) return false;
        for (const auto& r : himoya)
            if (ichida(k, r)) return true;
        return false;
    }

    bool papka_otkazilsinmi(const wchar_t* nom, const std::wstring& yol) const {
        std::wstring n = kichik(nom);
        if (std::find(chetlash.begin(), chetlash.end(), n) != chetlash.end()) return true;
        if (yashirin_otkaz && !n.empty() && n[0] == L'.') return true;
        return tekshir_himoya && himoyalangan(yol);
    }
};

Sozlama sozlama_yarat(const wchar_t* chetlash, const wchar_t* himoya, const wchar_t* ruxsat,
                      int yashirin_otkaz, int tekshir_himoya) {
    Sozlama s;
    s.chetlash = ajrat(chetlash, true);
    s.himoya = ajrat(himoya, true);
    s.ruxsat = ajrat(ruxsat, true);
    s.yashirin_otkaz = yashirin_otkaz != 0;
    s.tekshir_himoya = tekshir_himoya != 0;
    return s;
}

struct Yozuv {
    std::wstring yol;
    uint64_t hajm = 0;
    double vaqt = 0;
};

// ---------------------------------------------------------- Ko'p oqimli aylanish
// Papkalar umumiy stekda turadi; har bir oqim bittasini olib o'qiydi, ichidagi
// papkalarni stekka qaytaradi, fayllar uchun `ishlov(yozuv, oqim_raqami)` chaqiriladi.
class ParallelAylanish {
public:
    using Ishlov = std::function<void(Yozuv&&, int)>;

    ParallelAylanish(std::vector<std::wstring> ildizlar, Sozlama s, std::atomic<bool>* toxta)
        : s_(std::move(s)), stek_(std::move(ildizlar)), toxta_(toxta) {}

    void bajar(int oqimlar, const Ishlov& ishlov) {
        std::vector<std::thread> iplar;
        for (int i = 1; i < oqimlar; ++i) iplar.emplace_back([this, &ishlov, i] { ishchi(ishlov, i); });
        ishchi(ishlov, 0);
        for (auto& t : iplar) t.join();
    }

    void toxtat() {
        std::lock_guard<std::mutex> l(m_);
        cv_.notify_all();
    }

private:
    bool toxtadimi() const { return toxta_ && toxta_->load(std::memory_order_relaxed); }

    void ishchi(const Ishlov& ishlov, int raqam) {
        std::vector<std::wstring> yangi;
        WIN32_FIND_DATAW fd;
        for (;;) {
            std::wstring papka;
            {
                std::unique_lock<std::mutex> l(m_);
                cv_.wait(l, [&] { return !stek_.empty() || faol_ == 0 || toxtadimi(); });
                if (toxtadimi() || (stek_.empty() && faol_ == 0)) {
                    cv_.notify_all();
                    return;
                }
                papka = std::move(stek_.back());
                stek_.pop_back();
                ++faol_;
            }
            yangi.clear();
            HANDLE h = FindFirstFileExW((uzun_yol(papka) + L"\\*").c_str(), FindExInfoBasic, &fd,
                                        FindExSearchNameMatch, nullptr, FIND_FIRST_EX_LARGE_FETCH);
            if (h != INVALID_HANDLE_VALUE) {
                do {
                    const wchar_t* n = fd.cFileName;
                    if (n[0] == L'.' && (n[1] == 0 || (n[1] == L'.' && n[2] == 0))) continue;
                    if (havolami(fd)) continue;
                    std::wstring yol = papka;
                    if (!yol.empty() && yol.back() != L'\\') yol += L'\\';
                    yol += n;
                    if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) {
                        if (!s_.papka_otkazilsinmi(n, yol)) yangi.push_back(std::move(yol));
                    } else {
                        Yozuv z;
                        z.yol = std::move(yol);
                        z.hajm = (static_cast<uint64_t>(fd.nFileSizeHigh) << 32) | fd.nFileSizeLow;
                        z.vaqt = unix_vaqt(fd.ftLastWriteTime);
                        ishlov(std::move(z), raqam);
                    }
                } while (!toxtadimi() && FindNextFileW(h, &fd));
                FindClose(h);
            }
            {
                std::lock_guard<std::mutex> l(m_);
                for (auto& y : yangi) stek_.push_back(std::move(y));
                --faol_;
            }
            cv_.notify_all();
        }
    }

    Sozlama s_;
    std::vector<std::wstring> stek_;
    std::atomic<bool>* toxta_;
    int faol_ = 0;
    std::mutex m_;
    std::condition_variable cv_;
};

// ------------------------------------------------- Iterator (Python generatori uchun)
// Fonda ParallelAylanish ishlaydi va yozuvlarni chegaralangan navbatga qo'yadi;
// Python tez_keyingi() orqali ularni bo'laklab oladi.
class Iterator {
public:
    Iterator(std::vector<std::wstring> ildizlar, Sozlama s)
        : aylanish_(std::move(ildizlar), std::move(s), &toxta_) {
        fon_ = std::thread([this] {
            aylanish_.bajar(oqimlar_soni(), [this](Yozuv&& z, int) {
                std::unique_lock<std::mutex> l(m_);
                joy_bor_.wait(l, [&] { return navbat_.size() < NAVBAT_CHEGARASI || toxta_; });
                if (toxta_) return;
                navbat_.push_back(std::move(z));
                yozuv_bor_.notify_one();
            });
            std::lock_guard<std::mutex> l(m_);
            tugadi_ = true;
            yozuv_bor_.notify_all();
        });
    }

    ~Iterator() {
        {
            std::lock_guard<std::mutex> l(m_);
            toxta_ = true;
            joy_bor_.notify_all();
        }
        aylanish_.toxtat();
        if (fon_.joinable()) fon_.join();
    }

    // Kamida bitta yozuv olinguncha kutadi; tugagan bo'lsa false.
    bool ol(std::deque<Yozuv>& chiqish, size_t eng_kop) {
        std::unique_lock<std::mutex> l(m_);
        yozuv_bor_.wait(l, [&] { return !navbat_.empty() || tugadi_; });
        if (navbat_.empty()) return false;
        while (!navbat_.empty() && chiqish.size() < eng_kop) {
            chiqish.push_back(std::move(navbat_.front()));
            navbat_.pop_front();
        }
        joy_bor_.notify_all();
        return true;
    }

    std::deque<Yozuv> kutilgan;  // buferga sig'may qolgan yozuvlar

private:
    std::atomic<bool> toxta_{false};
    ParallelAylanish aylanish_;
    std::thread fon_;
    std::mutex m_;
    std::condition_variable yozuv_bor_, joy_bor_;
    std::deque<Yozuv> navbat_;
    bool tugadi_ = false;
};

std::wstring yozuv_matni(const Yozuv& y) {
    wchar_t raqam[64];
    swprintf(raqam, 64, L"%c%llu%c%.6f%c", AJRATGICH, static_cast<unsigned long long>(y.hajm), AJRATGICH,
             y.vaqt, QATOR);
    return y.yol + raqam;
}

// Matnni buferga yozadi. Sig'masa false.
bool buferga(wchar_t* buf, int sig, int& yozildi, const std::wstring& m) {
    if (yozildi + static_cast<int>(m.size()) >= sig) return false;
    std::copy(m.begin(), m.end(), buf + yozildi);
    yozildi += static_cast<int>(m.size());
    return true;
}

// Python'dagi toxtat bayrog'ini (int*) atomik bayroqqa uzatuvchi kuzatuvchi.
class Bayroq {
public:
    explicit Bayroq(volatile int* manba) : manba_(manba) {
        if (manba_) ip_ = std::thread([this] {
            while (!tugadi_) {
                if (*manba_) {
                    toxta.store(true);
                    return;
                }
                Sleep(50);
            }
        });
    }
    ~Bayroq() {
        tugadi_ = true;
        if (ip_.joinable()) ip_.join();
    }
    std::atomic<bool> toxta{false};

private:
    volatile int* manba_;
    std::atomic<bool> tugadi_{false};
    std::thread ip_;
};

bool katta(const Yozuv& a, const Yozuv& b) { return a.hajm != b.hajm ? a.hajm > b.hajm : a.yol > b.yol; }

}  // namespace

// ------------------------------------------------------------------ Eksport
EKSPORT int tez_versiya() { return VERSIYA; }

EKSPORT int tez_oqimlar() { return oqimlar_soni(); }

// Fayllar iteratori. tez_keyingi bilan bo'laklab o'qiladi, oxirida tez_yopish chaqiriladi.
EKSPORT void* tez_ochish(const wchar_t* ildizlar, const wchar_t* chetlash, const wchar_t* himoya,
                         const wchar_t* ruxsat, int yashirin_otkaz, int tekshir_himoya) {
    try {
        return new Iterator(ajrat(ildizlar, false),
                            sozlama_yarat(chetlash, himoya, ruxsat, yashirin_otkaz, tekshir_himoya));
    } catch (...) {
        return nullptr;
    }
}

// Buferni "yo'l\x1fhajm\x1fvaqt\n" yozuvlari bilan to'ldiradi. Qaytaradi: yozilgan belgilar soni (0 — tugadi).
EKSPORT int tez_keyingi(void* h, wchar_t* buf, int sig) {
    auto* it = static_cast<Iterator*>(h);
    if (!it || !buf || sig <= 0) return 0;
    int yozildi = 0;
    try {
        for (;;) {
            while (!it->kutilgan.empty()) {
                if (!buferga(buf, sig, yozildi, yozuv_matni(it->kutilgan.front())))
                    return yozildi > 0 ? yozildi : -1;  // -1: bufer bitta yozuvga ham kichik
                it->kutilgan.pop_front();
            }
            if (yozildi > sig / 2) return yozildi;  // bufer deyarli to'ldi
            if (!it->ol(it->kutilgan, 4096)) return yozildi;
        }
    } catch (...) {
        return yozildi;
    }
}

EKSPORT void tez_yopish(void* h) { delete static_cast<Iterator*>(h); }

// Papkaning to'liq hajmi (bayt). soni — fayllar soni. *toxtat != 0 bo'lsa to'xtaydi.
EKSPORT long long tez_papka_hajmi(const wchar_t* yol, const wchar_t* himoya, const wchar_t* ruxsat,
                                  long long* soni, volatile int* toxtat) {
    const int n = oqimlar_soni();
    std::vector<long long> hajm(n, 0), son(n, 0);
    try {
        Bayroq b(toxtat);
        ParallelAylanish a(ajrat(yol, false), sozlama_yarat(L"", himoya, ruxsat, 0, 1), &b.toxta);
        a.bajar(n, [&](Yozuv&& z, int i) {
            hajm[i] += static_cast<long long>(z.hajm);
            ++son[i];
        });
    } catch (...) {
    }
    long long jami = 0, jami_son = 0;
    for (int i = 0; i < n; ++i) {
        jami += hajm[i];
        jami_son += son[i];
    }
    if (soni) *soni = jami_son;
    return jami;
}

// Shartga mos eng katta `soni` ta fayl (hajm kamayish tartibida) buferga yoziladi.
// min_hajm — minimal hajm; max_vaqt > 0 bo'lsa faqat shundan eski fayllar;
// bosh_emas != 0 bo'lsa 0 baytli fayllar olinmaydi.
EKSPORT int tez_eng_kattalar(const wchar_t* ildizlar, const wchar_t* chetlash, const wchar_t* himoya,
                             const wchar_t* ruxsat, int yashirin_otkaz, int tekshir_himoya,
                             long long min_hajm, double max_vaqt, int bosh_emas, int soni, wchar_t* buf,
                             int sig) {
    if (soni <= 0 || !buf) return 0;
    using Uyum = std::priority_queue<Yozuv, std::vector<Yozuv>, decltype(&katta)>;
    const int n = oqimlar_soni();
    std::vector<std::unique_ptr<Uyum>> uyumlar;
    for (int i = 0; i < n; ++i) uyumlar.emplace_back(new Uyum(&katta));  // eng kichigi tepada
    try {
        ParallelAylanish a(ajrat(ildizlar, false),
                           sozlama_yarat(chetlash, himoya, ruxsat, yashirin_otkaz, tekshir_himoya), nullptr);
        a.bajar(n, [&](Yozuv&& z, int i) {
            if (static_cast<long long>(z.hajm) < min_hajm) return;
            if (bosh_emas && z.hajm == 0) return;
            if (max_vaqt > 0 && z.vaqt >= max_vaqt) return;
            Uyum& u = *uyumlar[i];
            if (static_cast<int>(u.size()) < soni) {
                u.push(std::move(z));
            } else if (katta(z, u.top())) {
                u.pop();
                u.push(std::move(z));
            }
        });
    } catch (...) {
    }
    std::vector<Yozuv> royxat;
    for (auto& u : uyumlar)
        while (!u->empty()) {
            royxat.push_back(u->top());
            u->pop();
        }
    std::sort(royxat.begin(), royxat.end(), katta);
    if (static_cast<int>(royxat.size()) > soni) royxat.resize(soni);
    int yozildi = 0;
    for (const auto& z : royxat)
        if (!buferga(buf, sig, yozildi, yozuv_matni(z))) break;
    return yozildi;
}

// Kengaytmalar statistikasi: "kengaytma\x1fhajm\x1fsoni\n" (kengaytma kichik harfda, nuqtasiz).
EKSPORT int tez_kengaytmalar(const wchar_t* ildizlar, const wchar_t* chetlash, const wchar_t* himoya,
                             const wchar_t* ruxsat, int yashirin_otkaz, int tekshir_himoya, wchar_t* buf,
                             int sig, volatile int* toxtat) {
    if (!buf) return 0;
    using Stat = std::unordered_map<std::wstring, std::pair<unsigned long long, unsigned long long>>;
    const int n = oqimlar_soni();
    std::vector<Stat> statlar(n);
    try {
        Bayroq b(toxtat);
        ParallelAylanish a(ajrat(ildizlar, false),
                           sozlama_yarat(chetlash, himoya, ruxsat, yashirin_otkaz, tekshir_himoya), &b.toxta);
        a.bajar(n, [&](Yozuv&& z, int i) {
            size_t chiziq = z.yol.find_last_of(L'\\');
            size_t bosh = chiziq == std::wstring::npos ? 0 : chiziq + 1;
            size_t nuqta = z.yol.find_last_of(L'.');
            std::wstring kengaytma;
            if (nuqta != std::wstring::npos && nuqta > bosh) kengaytma = kichik(z.yol.substr(nuqta + 1));
            auto& e = statlar[i][kengaytma];
            e.first += z.hajm;
            e.second += 1;
        });
    } catch (...) {
    }
    Stat jami;
    for (auto& s : statlar)
        for (auto& kv : s) {
            auto& e = jami[kv.first];
            e.first += kv.second.first;
            e.second += kv.second.second;
        }
    int yozildi = 0;
    for (const auto& kv : jami) {
        wchar_t raqam[80];
        swprintf(raqam, 80, L"%c%llu%c%llu%c", AJRATGICH, kv.second.first, AJRATGICH, kv.second.second, QATOR);
        if (!buferga(buf, sig, yozildi, kv.first + raqam)) break;
    }
    return yozildi;
}
