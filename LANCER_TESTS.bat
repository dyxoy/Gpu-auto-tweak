@echo off
rem gpu-tuner : tests 1 a 5 de TESTS_PC.md en un double-clic.
rem LECTURE SEULE : aucun reglage de la carte n'est modifie, pas besoin d'administrateur.
rem Lance outils_pc\partie1_lecture.ps1, qui ecrit C:\gpu-tuner-tests\resultats_partie1.txt
rem et l'ouvre dans le Bloc-notes.
rem Statut : non teste sur Windows (ecrit sur un serveur sans GPU). A tester sur le PC.
rem Fichier en ASCII avec fins de ligne Windows (CRLF), voir .gitattributes.

title gpu-tuner - tests en lecture seule
cd /d "%~dp0"

if exist "outils_pc\partie1_lecture.ps1" goto script_present
echo.
echo Le fichier outils_pc\partie1_lecture.ps1 est introuvable.
echo Decompresse TOUT le ZIP dans un dossier, par exemple C:\gpu-tuner,
echo puis double-clique sur LANCER_TESTS.bat dans le dossier decompresse.
echo Ne le lance pas directement depuis l'interieur du ZIP.
echo.
pause
exit /b 1

:script_present
where py >nul 2>nul
if not errorlevel 1 goto python_present
echo.
echo ATTENTION : Python n'est pas installe sur ce PC.
echo Les tests 1 a 4 vont tourner quand meme, mais le test 5 sera saute.
echo Pour le test 5 : installe Python 3.12 depuis python.org, le site officiel
echo (pas la version du Microsoft Store, qui n'a pas la commande py),
echo puis double-clique a nouveau sur LANCER_TESTS.bat.
echo.
pause

:python_present
echo.
echo Lancement des tests en lecture seule. Cela prend environ une minute.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0outils_pc\partie1_lecture.ps1"
echo.
echo ============================================================
echo  Termine. Le Bloc-notes s'est ouvert sur le fichier :
echo      C:\gpu-tuner-tests\resultats_partie1.txt
echo  Fais Ctrl+A puis Ctrl+C dans le Bloc-notes,
echo  et colle tout dans la conversation avec Claude.
echo ============================================================
echo.
pause
