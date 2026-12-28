@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem Ouvre l'application dans le navigateur. Rien n'est installe sur l'ordinateur.
rem Ce fichier reste sans accent : une vieille console les afficherait mal.
title Application pour les naturalistes
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONSTARTUP="
set "KIT_DETECTEUR="
if exist "%~dp0moteur\python\python.exe" goto pret
echo.
echo Il manque le dossier "moteur" a cote de ce fichier.
echo Copiez le dossier de l'application en entier (s'il est dans un fichier .zip, choisissez
echo d'abord "Extraire tout"), puis recommencez.
echo.
pause
exit /b 2

:pret
echo L'application s'ouvre dans le navigateur. La premiere fois, comptez une minute ou deux.
"%~dp0moteur\python\python.exe" -s -X utf8 "%~dp0moteur\demarrer.py" %*
set "CODE=%ERRORLEVEL%"
if "%CODE%"=="0" exit /b 0
echo.
echo L'application s'est arretee (code %CODE%). Le message est au-dessus : gardez-en une photo.
echo.
pause
exit /b %CODE%
