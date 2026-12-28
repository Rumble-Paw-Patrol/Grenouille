@echo off
setlocal EnableExtensions DisableDelayedExpansion
for /f "tokens=2 delims=:." %%a in ('chcp') do set "CP_AVANT=%%a"
chcp 65001 >nul
rem Page de codes d'origine (CP_AVANT) remise à la sortie : sans effet pour un double-clic,
rem utile quand le lanceur est appelé depuis une invite de commandes déjà ouverte.
rem Application pour les naturalistes (Windows : double-clic). Ouvre le dernier projet dans le
rem navigateur, ou la page d'accueil au premier lancement. Les options passent à l'application :
rem « Ouvrir les exemples.cmd » s'en sert (--demo).
rem Cette fenêtre reste ouverte tant que l'application tourne : la fermer arrête l'application.
rem Ce fichier reste à sa place : la racine du dépôt est deux dossiers au-dessus de lui.
set "TITRE=Application pour les naturalistes"

rem Racine du dépôt, sans barre finale (une barre finale avant un guillemet fermant casserait
rem l'argument).
for %%i in ("%~dp0..\..") do set "RACINE=%%~fi"
title %TITRE%

rem uv : sur le PATH, sinon là où son installeur le met.
where uv >nul 2>nul
if not errorlevel 1 goto uv_trouve
if not exist "%USERPROFILE%\.local\bin\uv.exe" goto uv_absent
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
goto uv_trouve

:uv_absent
echo.
echo uv est introuvable (ni sur le PATH, ni dans le dossier .local\bin de l'utilisateur).
echo uv fait tourner le code du dépôt et installe son environnement au premier lancement.
echo Installation : https://docs.astral.sh/uv/getting-started/installation/
echo Puis fermer cette fenêtre et relancer ce fichier.
echo.
pause
if defined CP_AVANT chcp %CP_AVANT% >nul 2>nul
exit /b 9009

:uv_trouve
echo %TITRE%
echo Dépôt    : "%RACINE%"
echo Commande : python -m kit.naturaliste %*
echo.
uv run --project "%RACINE%" python -m kit.naturaliste %*
set "CODE=%ERRORLEVEL%"
echo.
if "%CODE%"=="0" goto termine
echo Échec : code de sortie %CODE%. Le message d'erreur est au-dessus.
goto fin

:termine
echo Application fermée.

:fin
echo.
pause
if defined CP_AVANT chcp %CP_AVANT% >nul 2>nul
exit /b %CODE%
