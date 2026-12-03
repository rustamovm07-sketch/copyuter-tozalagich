; Kompyuter Tozalagich — Windows o'rnatuvchisi (Inno Setup 6)
; Yig'ish:  exe_yasash.bat  (yoki:  ISCC installer\setup.iss  — avval dist\KompyuterTozalagich.exe bo'lishi kerak)

#define Nomi "Kompyuter Tozalagich"
#define Versiya "3.0.0"
#define Exe "KompyuterTozalagich.exe"

[Setup]
AppId={{6F1B7C2E-4A3D-4E8B-9C51-7D2A0E9B3F41}
AppName={#Nomi}
AppVersion={#Versiya}
AppVerName={#Nomi} {#Versiya}
AppPublisher=rustamovm07
AppPublisherURL=https://github.com/rustamovm07-sketch/copyuter-tozalagich
AppSupportURL=https://github.com/rustamovm07-sketch/copyuter-tozalagich/issues
DefaultDirName={autopf}\{#Nomi}
DefaultGroupName={#Nomi}
; Microsoft Store ilovalari kabi sodda: xush kelibsiz -> qo'shimchalar -> o'rnatish -> tugatish
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=yes
; Dastur faqat Administrator sifatida ishlaydi, shuning uchun Program Files ga
; (barcha foydalanuvchilar uchun) Administrator huquqi bilan o'rnatiladi
PrivilegesRequired=admin
OutputDir=..\dist
OutputBaseFilename=KompyuterTozalagich_Setup_{#Versiya}
SetupIconFile=..\assets\ikonka.ico
UninstallDisplayIcon={app}\{#Exe}
UninstallDisplayName={#Nomi}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
WizardImageFile=..\assets\ornatuvchi_katta.bmp,..\assets\ornatuvchi_katta@2x.bmp
WizardSmallImageFile=..\assets\ornatuvchi_kichik.bmp,..\assets\ornatuvchi_kichik@2x.bmp
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; Dastur ochiq bo'lsa, o'rnatuvchi uni yopishni so'raydi (dastur shu nomli mutex yaratadi)
AppMutex=KompyuterTozalagich_Mutex
CloseApplications=yes
VersionInfoVersion={#Versiya}
VersionInfoDescription={#Nomi} o'rnatuvchisi
VersionInfoCompany=rustamovm07
VersionInfoProductName={#Nomi}
VersionInfoProductVersion={#Versiya}

[Languages]
Name: "uzbek"; MessagesFile: "Uzbek.isl"

[Tasks]
Name: "ishstoli"; Description: "Ish stolida yorliq yaratish"; GroupDescription: "Qo'shimcha:"
Name: "avtostart"; Description: "Windows bilan birga fonda ishga tushirish (tavsiya etiladi)"; GroupDescription: "Qo'shimcha:"

[Files]
Source: "..\dist\{#Exe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion skipifsourcedoesntexist

[Icons]
; AppUserModelID dastur ichidagisi bilan bir xil: vazifalar panelida yorliq va oyna bitta ikonka bo'ladi
Name: "{group}\{#Nomi}"; Filename: "{app}\{#Exe}"; Comment: "Kompyuterni tezlashtirish va tozalash"; AppUserModelID: "KompyuterTozalagich.Ilova"
Name: "{group}\{#Nomi}ni o'chirish"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#Nomi}"; Filename: "{app}\{#Exe}"; Comment: "Kompyuterni tezlashtirish va tozalash"; AppUserModelID: "KompyuterTozalagich.Ilova"; Tasks: ishstoli

[Run]
; Administrator dasturini Windows reyestrdagi "Run" dan ishga tushirmaydi - shuning uchun dastur o'zi
; Vazifalar rejalashtiruvchisida "eng yuqori huquqli" vazifa yaratadi (tizimga kirishda UAC so'ramaydi)
Filename: "{app}\{#Exe}"; Parameters: "--avtostart-yoq"; Tasks: avtostart; Flags: runhidden waituntilterminated; StatusMsg: "Avtomatik ishga tushirish sozlanmoqda..."
Filename: "{app}\{#Exe}"; Parameters: "--avtostart-ochir"; Tasks: not avtostart; Flags: runhidden waituntilterminated
Filename: "{app}\{#Exe}"; Description: "{#Nomi}ni hozir ishga tushirish"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM {#Exe} /F"; Flags: runhidden; RunOnceId: "Yopish"
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /TN KompyuterTozalagich /F"; Flags: runhidden; RunOnceId: "Vazifa"
Filename: "{sys}\schtasks.exe"; Parameters: "/Delete /TN KompyuterTozalagich_Avtostart /F"; Flags: runhidden; RunOnceId: "AvtostartVazifa"
Filename: "{sys}\reg.exe"; Parameters: "delete HKCU\Software\Microsoft\Windows\CurrentVersion\Run /v KompyuterTozalagich /f"; Flags: runhidden; RunOnceId: "Avtostart"

[UninstallDelete]
Type: dirifempty; Name: "{app}"
