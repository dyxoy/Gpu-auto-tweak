@echo off
rem gpu-tuner : partie 3 de TESTS_PC.md (tests 8 a 11) en un double-clic.
rem Lance les outils de test aux reglages d'ORIGINE : la carte travaille fort,
rem mais AUCUN reglage n'est modifie. A faire apres LANCER_PARTIE2.bat.
rem Lance outils_pc\partie3_outils.ps1, qui se relance en administrateur
rem et ecrit C:\gpu-tuner-tests\resultats_partie3.txt.
rem Statut : non teste sur Windows (ecrit sur un serveur sans GPU). A tester sur le PC.
rem Fichier en ASCII avec fins de ligne Windows (CRLF), voir .gitattributes.

title gpu-tuner - partie 3 : outils aux reglages d'origine
cd /d "%~dp0"

if exist "outils_pc\partie3_outils.ps1" goto script_present
echo.
echo Le fichier outils_pc\partie3_outils.ps1 est introuvable.
echo Decompresse TOUT le ZIP dans un dossier, par exemple C:\gpu-tuner,
echo puis double-clique sur LANCER_PARTIE3.bat dans le dossier decompresse.
echo.
pause
exit /b 1

:script_present
echo.
echo Partie 3 : la carte va travailler fort pendant environ 30 minutes,
echo a ses reglages d'origine (aucun reglage modifie).
echo Ferme tes autres programmes et n'utilise pas le PC pendant ce temps.
echo Windows va demander l'autorisation administrateur : reponds Oui.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0outils_pc\partie3_outils.ps1"
echo.
echo ============================================================
echo  Termine. Le Bloc-notes s'est ouvert sur le fichier :
echo      C:\gpu-tuner-tests\resultats_partie3.txt
echo  Fais Ctrl+A puis Ctrl+C dans le Bloc-notes,
echo  et colle tout dans la conversation avec Claude.
echo ============================================================
echo.
pause
