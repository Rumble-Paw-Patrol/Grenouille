@echo off
setlocal EnableExtensions DisableDelayedExpansion
for /f "tokens=2 delims=:." %%a in ('chcp') do set "CP_AVANT=%%a"
chcp 65001 >nul
rem Page de codes d'origine (CP_AVANT) remise à la sortie : sans effet pour un double-clic,
rem utile quand le lanceur est appelé depuis une invite de commandes déjà ouverte.
rem Application des détecteurs, prototype Streamlit (Windows : double-clic ; DECISIONS n° 225).
rem Ouvre le dernier projet dans le navigateur, ou le menu des projets au premier lancement.
rem Cette fenêtre reste ouverte tant que l'application tourne : la fermer arrête l'application.
rem La racine du dépôt est le dossier de ce fichier.
set "TITRE=Application"

rem Racine du dépôt, sans barre finale (une barre finale avant un guillemet fermant casserait
rem l'argument).
set "RACINE=%~dp0"
set "RACINE=%RACINE:~0,-1%"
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
echo Commande : python -m kit.application
echo.
uv run --project "%RACINE%" python -m kit.application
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
