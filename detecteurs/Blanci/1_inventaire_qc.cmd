@echo off
setlocal EnableExtensions DisableDelayedExpansion
for /f "tokens=2 delims=:." %%a in ('chcp') do set "CP_AVANT=%%a"
chcp 65001 >nul
rem Page de codes d'origine (CP_AVANT) remise à la sortie : sans effet pour un double-clic,
rem utile quand le lanceur est appelé depuis une invite de commandes déjà ouverte.
rem Lanceur en un clic d'un détecteur du gabarit (Windows : double-clic). Mode d'emploi :
rem README.md de ce dossier et detecteurs/README.md.
rem Étape : 1_inventaire_qc = inventaire de audio/, import des bases annotées de
rem annotations_recues/, contrôles de qualité choisis dans detecteur.yaml (qc.checks, qc.exclude),
rem rapport d'inventaire.
rem Identique dans chaque dossier de detecteurs/ : le détecteur est le dossier de ce fichier,
rem la racine du dépôt est deux niveaux au-dessus. Copier un dossier de détecteur suffit.
set "ETAPE=pipeline inventaire"
set "TITRE=1. Inventaire et contrôle qualité"
set "NOTE=Résultats : la base et le rapport d'inventaire sous data/ de ce dossier."

rem Dossier du détecteur, sans barre finale (une barre finale avant un guillemet fermant
rem casserait l'argument), et racine du dépôt.
set "DET=%~dp0"
set "DET=%DET:~0,-1%"
for %%I in ("%DET%\..\..") do set "RACINE=%%~fI"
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
echo Détecteur : "%DET%"
echo Dépôt     : "%RACINE%"
echo Commande  : blanci --detecteur ^<ce dossier^> %ETAPE%
if defined NOTE echo %NOTE%
echo.
uv run --project "%RACINE%" blanci --detecteur "%DET%" %ETAPE%
set "CODE=%ERRORLEVEL%"
echo.
if "%CODE%"=="0" goto termine
echo Échec : code de sortie %CODE%. Le message d'erreur est au-dessus.
goto fin

:termine
echo Terminé : code de sortie 0.

:fin
echo.
pause
if defined CP_AVANT chcp %CP_AVANT% >nul 2>nul
exit /b %CODE%
