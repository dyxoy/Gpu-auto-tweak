@echo off
rem gpu-tuner : partie 2 de TESTS_PC.md (tests 6 et 7) en un double-clic.
rem Installe les outils de test. AUCUN reglage de la carte n'est modifie.
rem Lance outils_pc\partie2_installation.ps1 (PAS en administrateur : winget refuse alors
rem d'installer PresentMon), qui ecrit C:\gpu-tuner-tests\resultats_partie2.txt.
rem Statut : non teste sur Windows (ecrit sur un serveur sans GPU). A tester sur le PC.
rem Fichier en ASCII avec fins de ligne Windows (CRLF), voir .gitattributes.

title gpu-tuner - partie 2 : installation des outils de test
cd /d "%~dp0"

if exist "outils_pc\partie2_installation.ps1" goto script_present
echo.
echo Le fichier outils_pc\partie2_installation.ps1 est introuvable.
echo Decompresse TOUT le ZIP dans un dossier, par exemple C:\gpu-tuner,
echo puis double-clique sur LANCER_PARTIE2.bat dans le dossier decompresse.
echo.
pause
exit /b 1

:script_present
echo.
echo Partie 2 : installation des outils de test (aucun reglage de la carte modifie).
echo Rien a faire : reponds juste Oui si Windows le demande pour FurMark,
echo puis accepte la licence de Cinebench quand il s'ouvre, et ferme-le.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0outils_pc\partie2_installation.ps1"
echo.
echo ============================================================
echo  Termine. Le Bloc-notes s'est ouvert sur le fichier :
echo      C:\gpu-tuner-tests\resultats_partie2.txt
echo  Fais Ctrl+A puis Ctrl+C dans le Bloc-notes,
echo  et colle tout dans la conversation avec Claude.
echo ============================================================
echo.
pause
