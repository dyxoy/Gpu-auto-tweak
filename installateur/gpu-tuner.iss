; Installateur unique de Gpu-auto-tweak (Inno Setup 6). À TESTER SUR LE PC.
; 100 % automatique (étape B5) : memtest_vulkan (licence zlib) est inclus dans {app}\outils (placé par
; scripts/outils_inclus.py à la publication) ; FurMark 2 et Blender Benchmark, qu'on ne peut pas redistribuer
; ou qui doivent rester à jour, sont téléchargés chez leur éditeur et vérifiés (SHA-256) pendant l'installation,
; sans question. Hors ligne, l'interface réessaie au premier lancement. Un seul raccourci de test, « Tester mon PC »,
; rangé dans « Tests avancés » : l'utilisateur n'a besoin que de « Gpu-auto-tweak ».
; Dans les 28 langues du logiciel, celle de Windows étant choisie toute seule.
; Nom affiché : Gpu-auto-tweak (21/12/2026, ancien nom gpu-tuner). AppId garde l'ancien nom : la nouvelle
; version remplace l'ancienne au lieu de s'installer à côté ; les exécutables, le dossier des résultats et les
; tâches planifiées gardent leurs noms techniques (gpu-tuner*.exe), pour retrouver résultats et réglages.

#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId=gpu-tuner
AppName=Gpu-auto-tweak
AppVersion={#Version}
AppPublisher=Gpu-auto-tweak
AppPublisherURL=https://github.com/dyxoy/Gpu-auto-tweak
DefaultDirName={autopf}\gpu-tuner
; Toujours dans Program Files, sans page de choix : le logiciel tourne en administrateur, et ailleurs (D:\Jeux…)
; n'importe quel compte du PC pourrait remplacer ses fichiers. Une ancienne installation garde son dossier.
DisableDirPage=yes
; Fenêtre ouverte ou recherche en cours : l'installateur et le désinstalleur demandent de la fermer d'abord (nom créé
; par gpu_tuner/systeme/windows.py, signaler_ouvert).
; Mise à jour faite par le logiciel (/MISEAJOUR=…) : aucun programme ne tient le nom obtenu, donc rien n'est demandé.
AppMutex=Global\Gpu-auto-tweak-ouvert{param:MISEAJOUR|}
; Qt 6 demande Windows 10 version 1809 ou plus récent, en 64 bits : le dire avant d'installer.
MinVersion=10.0.17763
ArchitecturesAllowed=x64compatible
DefaultGroupName=Gpu-auto-tweak
; Le menu Démarrer prend le nouveau nom, même en mettant à jour une ancienne installation.
UsePreviousGroup=no
LicenseFile=..\LICENSE
OutputDir=..\sortie
OutputBaseFilename=Gpu-auto-tweak-setup-{#Version}
#ifdef SansOutils
Compression=none
#else
Compression=lzma2
SolidCompression=yes
#endif
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
; La langue suit celle de Windows, sans question ; « UsePreviousLanguage » garderait le français des anciennes
; versions, qui n'avaient que cette langue.
ShowLanguageDialog=no
UsePreviousLanguage=no
WizardStyle=modern

[Languages]
; Mêmes langues que le logiciel (gpu_tuner/langue.py, docs/TRADUCTIONS.md), choisies toutes seules d'après la
; langue d'affichage de Windows. L'anglais est en premier : il sert quand Windows est dans une autre langue.
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "pt_BR"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "pt_PT"; MessagesFile: "compiler:Languages\Portuguese.isl"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl"
Name: "pl"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "uk"; MessagesFile: "compiler:Languages\Ukrainian.isl"
Name: "cs"; MessagesFile: "compiler:Languages\Czech.isl"
Name: "hu"; MessagesFile: "compiler:Languages\Hungarian.isl"
Name: "sv"; MessagesFile: "compiler:Languages\Swedish.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "ar"; MessagesFile: "compiler:Languages\Arabic.isl"
Name: "ja"; MessagesFile: "compiler:Languages\Japanese.isl"
Name: "ko"; MessagesFile: "compiler:Languages\Korean.isl"
; Absentes d'Inno Setup 6.7 ou non officielles : fichiers du dossier « langues » ; l'anglais (Default.isl), lu
; d'abord, comble ce qui y manquerait.
Name: "ro"; MessagesFile: "compiler:Default.isl,langues\Romanian.isl"
Name: "el"; MessagesFile: "compiler:Default.isl,langues\Greek.isl"
Name: "zh_Hant"; MessagesFile: "compiler:Default.isl,langues\ChineseTraditional.isl"
Name: "zh_Hans"; MessagesFile: "compiler:Default.isl,langues\ChineseSimplified.isl"
Name: "th"; MessagesFile: "compiler:Default.isl,langues\Thai.isl"
Name: "vi"; MessagesFile: "compiler:Default.isl,langues\Vietnamese.isl"
Name: "id"; MessagesFile: "compiler:Default.isl,langues\Indonesian.isl"
Name: "hi"; MessagesFile: "compiler:Default.isl,langues\Hindi.isl"
Name: "bn"; MessagesFile: "compiler:Default.isl,langues\Bengali.isl"
Name: "ur"; MessagesFile: "compiler:Default.isl,langues\Urdu.isl"

[CustomMessages]
en.TestsAvances=Advanced tests
fr.TestsAvances=Tests avancés
de.TestsAvances=Erweiterte Tests
es.TestsAvances=Pruebas avanzadas
it.TestsAvances=Test avanzati
pt_BR.TestsAvances=Testes avançados
pt_PT.TestsAvances=Testes avançados
nl.TestsAvances=Geavanceerde tests
pl.TestsAvances=Testy zaawansowane
ru.TestsAvances=Дополнительные тесты
uk.TestsAvances=Додаткові тести
cs.TestsAvances=Pokročilé testy
hu.TestsAvances=Speciális tesztek
sv.TestsAvances=Avancerade tester
tr.TestsAvances=Gelişmiş testler
ar.TestsAvances=اختبارات متقدمة
ja.TestsAvances=高度なテスト
ko.TestsAvances=고급 테스트
ro.TestsAvances=Teste avansate
el.TestsAvances=Προχωρημένες δοκιμές
zh_Hant.TestsAvances=進階測試
zh_Hans.TestsAvances=高级测试
th.TestsAvances=การทดสอบขั้นสูง
vi.TestsAvances=Kiểm tra nâng cao
id.TestsAvances=Tes lanjutan
hi.TestsAvances=एडवांस्ड टेस्ट
bn.TestsAvances=অ্যাডভান্সড টেস্ট
ur.TestsAvances=ایڈوانسڈ ٹیسٹ

en.TesterMonPC=Test my PC (read-only)
fr.TesterMonPC=Tester mon PC (lecture seule)
de.TesterMonPC=Meinen PC testen (nur lesen)
es.TesterMonPC=Probar mi PC (solo lectura)
it.TesterMonPC=Prova il mio PC (sola lettura)
pt_BR.TesterMonPC=Testar meu PC (somente leitura)
pt_PT.TesterMonPC=Testar o meu PC (só leitura)
nl.TesterMonPC=Mijn pc testen (alleen lezen)
pl.TesterMonPC=Przetestuj mój komputer (tylko odczyt)
ru.TesterMonPC=Проверить мой ПК (только чтение)
uk.TesterMonPC=Перевірити мій ПК (лише читання)
cs.TesterMonPC=Otestovat můj počítač (jen čtení)
hu.TesterMonPC=A gépem tesztelése (csak olvasás)
sv.TesterMonPC=Testa min dator (endast läsning)
tr.TesterMonPC=Bilgisayarımı test et (salt okunur)
ar.TesterMonPC=اختبار حاسوبي (للقراءة فقط)
ja.TesterMonPC=PCをテスト（読み取り専用）
ko.TesterMonPC=내 PC 테스트 (읽기 전용)
ro.TesterMonPC=Testează-mi PC-ul (doar citire)
el.TesterMonPC=Δοκιμή του υπολογιστή μου (μόνο ανάγνωση)
zh_Hant.TesterMonPC=測試我的電腦（唯讀）
zh_Hans.TesterMonPC=测试我的电脑（只读）
th.TesterMonPC=ทดสอบพีซีของฉัน (อ่านอย่างเดียว)
vi.TesterMonPC=Kiểm tra PC của tôi (chỉ đọc)
id.TesterMonPC=Tes PC saya (hanya baca)
hi.TesterMonPC=मेरे PC का टेस्ट (केवल पढ़ना)
bn.TesterMonPC=আমার পিসি টেস্ট (শুধু পড়া)
ur.TesterMonPC=میرے PC کا ٹیسٹ (صرف پڑھنا)

en.OutilsDeTest=Installing the test tools (FurMark 2, Blender Benchmark, SuperTuxKart: about 1 GB, a few minutes)…
fr.OutilsDeTest=Installation des outils de test (FurMark 2, Blender Benchmark, SuperTuxKart : environ 1 Go, quelques minutes)…
de.OutilsDeTest=Testprogramme werden installiert (FurMark 2, Blender Benchmark, SuperTuxKart: etwa 1 GB, ein paar Minuten)…
es.OutilsDeTest=Instalando los programas de prueba (FurMark 2, Blender Benchmark, SuperTuxKart: alrededor de 1 GB, unos minutos)…
it.OutilsDeTest=Installazione dei programmi di test (FurMark 2, Blender Benchmark, SuperTuxKart: circa 1 GB, pochi minuti)…
pt_BR.OutilsDeTest=Instalando os programas de teste (FurMark 2, Blender Benchmark, SuperTuxKart: cerca de 1 GB, alguns minutos)…
pt_PT.OutilsDeTest=A instalar os programas de teste (FurMark 2, Blender Benchmark, SuperTuxKart: cerca de 1 GB, alguns minutos)…
nl.OutilsDeTest=Testprogramma's installeren (FurMark 2, Blender Benchmark, SuperTuxKart: ongeveer 1 GB, een paar minuten)…
pl.OutilsDeTest=Instalowanie programów testowych (FurMark 2, Blender Benchmark, SuperTuxKart: około 1 GB, kilka minut)…
ru.OutilsDeTest=Установка программ для тестов (FurMark 2, Blender Benchmark, SuperTuxKart: около 1 ГБ, несколько минут)…
uk.OutilsDeTest=Установлення програм для тестів (FurMark 2, Blender Benchmark, SuperTuxKart: близько 1 ГБ, кілька хвилин)…
cs.OutilsDeTest=Instalace testovacích programů (FurMark 2, Blender Benchmark, SuperTuxKart: asi 1 GB, několik minut)…
hu.OutilsDeTest=Tesztprogramok telepítése (FurMark 2, Blender Benchmark, SuperTuxKart: kb. 1 GB, néhány perc)…
sv.OutilsDeTest=Installerar testprogrammen (FurMark 2, Blender Benchmark, SuperTuxKart: cirka 1 GB, några minuter)…
tr.OutilsDeTest=Test programları kuruluyor (FurMark 2, Blender Benchmark, SuperTuxKart: yaklaşık 1 GB, birkaç dakika)…
ar.OutilsDeTest=جارٍ تثبيت برامج الاختبار (FurMark 2 و Blender Benchmark و SuperTuxKart: حوالي 1 GB، بضع دقائق)…
ja.OutilsDeTest=テスト用ソフトをインストール中（FurMark 2、Blender Benchmark、SuperTuxKart：約1 GB、数分）…
ko.OutilsDeTest=테스트 프로그램 설치 중 (FurMark 2, Blender Benchmark, SuperTuxKart: 약 1 GB, 몇 분)…
ro.OutilsDeTest=Se instalează programele de test (FurMark 2, Blender Benchmark, SuperTuxKart: circa 1 GB, câteva minute)…
el.OutilsDeTest=Εγκατάσταση των προγραμμάτων δοκιμής (FurMark 2, Blender Benchmark, SuperTuxKart: περίπου 1 GB, λίγα λεπτά)…
zh_Hant.OutilsDeTest=正在安裝測試軟體（FurMark 2、Blender Benchmark、SuperTuxKart：約 1 GB，幾分鐘）…
zh_Hans.OutilsDeTest=正在安装测试软件（FurMark 2、Blender Benchmark、SuperTuxKart：约 1 GB，几分钟）…
th.OutilsDeTest=กำลังติดตั้งโปรแกรมทดสอบ (FurMark 2, Blender Benchmark, SuperTuxKart: ประมาณ 1 GB ไม่กี่นาที)…
vi.OutilsDeTest=Đang cài phần mềm kiểm tra (FurMark 2, Blender Benchmark, SuperTuxKart: khoảng 1 GB, vài phút)…
id.OutilsDeTest=Memasang program tes (FurMark 2, Blender Benchmark, SuperTuxKart: sekitar 1 GB, beberapa menit)…
hi.OutilsDeTest=टेस्ट प्रोग्राम इंस्टॉल हो रहे हैं (FurMark 2, Blender Benchmark, SuperTuxKart: लगभग 1 GB, कुछ मिनट)…
bn.OutilsDeTest=টেস্ট প্রোগ্রাম ইনস্টল হচ্ছে (FurMark 2, Blender Benchmark, SuperTuxKart: প্রায় 1 GB, কয়েক মিনিট)…
ur.OutilsDeTest=ٹیسٹ پروگرام انسٹال ہو رہے ہیں (FurMark 2، Blender Benchmark، SuperTuxKart: تقریباً 1 GB، چند منٹ)…

en.Ouverture=Opening Gpu-auto-tweak…
fr.Ouverture=Ouverture de Gpu-auto-tweak…
de.Ouverture=Gpu-auto-tweak wird geöffnet…
es.Ouverture=Abriendo Gpu-auto-tweak…
it.Ouverture=Apertura di Gpu-auto-tweak…
pt_BR.Ouverture=Abrindo o Gpu-auto-tweak…
pt_PT.Ouverture=A abrir o Gpu-auto-tweak…
nl.Ouverture=Gpu-auto-tweak openen…
pl.Ouverture=Otwieranie Gpu-auto-tweak…
ru.Ouverture=Открытие Gpu-auto-tweak…
uk.Ouverture=Відкриття Gpu-auto-tweak…
cs.Ouverture=Otevírá se Gpu-auto-tweak…
hu.Ouverture=A Gpu-auto-tweak megnyitása…
sv.Ouverture=Öppnar Gpu-auto-tweak…
tr.Ouverture=Gpu-auto-tweak açılıyor…
ar.Ouverture=جارٍ فتح Gpu-auto-tweak…
ja.Ouverture=Gpu-auto-tweakを開いています…
ko.Ouverture=Gpu-auto-tweak 여는 중…
ro.Ouverture=Se deschide Gpu-auto-tweak…
el.Ouverture=Άνοιγμα του Gpu-auto-tweak…
zh_Hant.Ouverture=正在開啟 Gpu-auto-tweak…
zh_Hans.Ouverture=正在打开 Gpu-auto-tweak…
th.Ouverture=กำลังเปิด Gpu-auto-tweak…
vi.Ouverture=Đang mở Gpu-auto-tweak…
id.Ouverture=Membuka Gpu-auto-tweak…
hi.Ouverture=Gpu-auto-tweak खुल रहा है…
bn.Ouverture=Gpu-auto-tweak খুলছে…
ur.Ouverture=Gpu-auto-tweak کھل رہا ہے…

[Files]
Source: "..\dist\gpu-tuner\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion; BeforeInstall: Ecarter
; Parties 2 et 3 de TESTS_PC.md (installer les outils de test, puis les lancer aux réglages d'origine).
Source: "..\outils_pc\partie2_installation.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
Source: "..\outils_pc\partie3_outils.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
; Partie 4 : premiers VRAIS réglages, minimes (plafond 2000 MHz, +15 MHz), par la garde de Gpu-auto-tweak.
Source: "..\outils_pc\partie4_reglages.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
Source: "..\outils_pc\partie5_outils.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
Source: "..\outils_pc\partie6_recherche.ps1"; DestDir: "{app}\outils_pc"; Flags: ignoreversion
Source: "..\donnees\LICENCES_OUTILS.txt"; DestDir: "{app}"; Flags: ignoreversion
; Licences du logiciel et de ce qu'il contient (Python, Qt, liaisons NVIDIA et AMD, polices) : NOTICE les liste.
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "..\NOTICE"; DestDir: "{app}"; DestName: "NOTICE.txt"; Flags: ignoreversion
Source: "..\donnees\licences\*.txt"; DestDir: "{app}\licences"; Flags: ignoreversion
Source: "..\donnees\polices\OFL-*.txt"; DestDir: "{app}\licences"; Flags: ignoreversion

[Icons]
Name: "{group}\Gpu-auto-tweak"; Filename: "{app}\gpu-tuner.exe"
; Tests 1 à 5 de TESTS_PC.md, en lecture seule (aucun réglage modifié) : résultat dans « tests », dans le dossier de données.
Name: "{group}\{cm:TestsAvances}\{cm:TesterMonPC}"; Filename: "{app}\gpu-tuner-cli.exe"; Parameters: "tests-pc"
Name: "{group}\{cm:UninstallProgram,Gpu-auto-tweak}"; Filename: "{uninstallexe}"

[InstallDelete]
; Ancien dossier du menu Démarrer (nom gpu-tuner, versions d'avant le 21/12/2026).
Type: filesandordirs; Name: "{commonprograms}\gpu-tuner"
; Notre dossier du menu Démarrer est refait à neuf : sinon, les raccourcis dans l'ancienne langue resteraient à
; côté des nouveaux (et les « Tests partie … », retirés le 21/12/2026 ; leurs scripts restent dans {app}\outils_pc).
Type: filesandordirs; Name: "{commonprograms}\Gpu-auto-tweak"

[Run]
; Outils de test téléchargés chez leur éditeur et vérifiés, sans question (la carte n'est pas touchée).
; Code de retour ignoré : hors ligne, l'interface réessaie au premier lancement.
; SansOutils : installateur d'essai, installé puis retiré sur les machines de GitHub (scripts/essai_installateur.ps1).
#ifndef SansOutils
Filename: "{app}\gpu-tuner-cli.exe"; Parameters: "installer-outils"; StatusMsg: "{cm:OutilsDeTest}"; Flags: runhidden waituntilterminated; Check: not LogicielOuvert
#endif
; Une fois tout téléchargé, Gpu-auto-tweak s'ouvre tout seul (pas de case à cocher à la dernière page). Pas de
; « Tester mon PC » ici : il ouvrait un terminal et le Bloc-notes (il reste dans « Tests avancés » du menu Démarrer).
Filename: "{app}\gpu-tuner.exe"; StatusMsg: "{cm:Ouverture}"; Flags: nowait skipifsilent
; Mise à jour depuis la démo 3 (/SILENT /MISEAJOUR=1) : le logiciel s'est fermé, il est rouvert ici. Les versions
; suivantes restent ouvertes et ouvrent elles-mêmes la nouvelle (gpu_tuner/systeme/mise_a_jour.py, /MISEAJOUR=2).
Filename: "{app}\gpu-tuner.exe"; StatusMsg: "{cm:Ouverture}"; Flags: nowait skipifnotsilent; Check: MiseAJour

[UninstallDelete]
; Installateur téléchargé par le logiciel pour se mettre à jour, et anciens fichiers mis de côté. Jamais rien d'autre ici : résultats et réglages restent.
Type: filesandordirs; Name: "{app}\mise_a_jour"

[Code]
var
  Anciens, Places: TStringList;  // fichiers mis de côté, et leur place d'origine
  Installe: Boolean;

function MiseAJour: Boolean;
begin
  Result := ExpandConstant('{param:MISEAJOUR|0}') = '1';
end;

function LogicielOuvert: Boolean;
begin
  Result := ExpandConstant('{param:MISEAJOUR|0}') = '2';
end;

// Windows refuse d'écraser un programme ouvert, mais accepte de le renommer : le logiciel, resté ouvert, continue avec
// ses anciens fichiers. La nouvelle version les efface à son ouverture.
procedure Ecarter;
var
  Place, Dossier, Ancien: String;
begin
  if not LogicielOuvert then
    Exit;
  Place := ExpandConstant(CurrentFileName);
  if not FileExists(Place) then
    Exit;
  Dossier := ExpandConstant('{app}\mise_a_jour\anciens');
  if Anciens = nil then
  begin
    Anciens := TStringList.Create;
    Places := TStringList.Create;
  end;
  Ancien := Dossier + '\' + GetDateTimeString('yyyymmddhhnnss', #0, #0) + '-' + IntToStr(Anciens.Count);
  if ForceDirectories(Dossier) and RenameFile(Place, Ancien) then
  begin
    Anciens.Add(Ancien);
    Places.Add(Place);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    Installe := True;
end;

// Installation interrompue (disque plein, fichier bloqué) : l'installateur a retiré les nouveaux fichiers, les anciens
// reprennent leur place.
procedure DeinitializeSetup;
var
  I: Integer;
begin
  if Installe or (Anciens = nil) then
    Exit;
  for I := 0 to Anciens.Count - 1 do
  begin
    ForceDirectories(ExtractFileDir(Places[I]));
    DeleteFile(Places[I]);
    RenameFile(Anciens[I], Places[I]);
  end;
end;

// Mise à jour : le programme qui suit la courbe des ventilateurs (gpu-tuner-ventilateurs.exe) tourne même quand la fenêtre
// est fermée, et tient les anciens fichiers. Il rend les ventilateurs à la carte, puis s'arrête ; le nouveau
// logiciel le relance. Une ancienne version ne connaît pas cette commande, et n'a pas ce programme : rien à faire.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Result := '';
  if FileExists(ExpandConstant('{app}\gpu-tuner-cli.exe')) then
    Exec(ExpandConstant('{app}\gpu-tuner-cli.exe'), 'arreter-ventilateurs', '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

[UninstallRun]
; Remet les réglages d'origine et demande quels outils garder (seuls ceux installés par Gpu-auto-tweak sont proposés).
Filename: "{app}\gpu-tuner-cli.exe"; Parameters: "desinstallation"; RunOnceId: "RestaurerOrigine"; Flags: waituntilterminated runhidden
