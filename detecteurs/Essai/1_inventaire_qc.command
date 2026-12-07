#!/usr/bin/env bash
# Lanceur en un clic d'un détecteur du gabarit (macOS : double-clic dans le Finder ; Linux :
# depuis un terminal). Mode d'emploi : README.md de ce dossier et detecteurs/README.md.
# Étape : 1_inventaire_qc = inventaire de audio/, import des bases annotées de annotations_recues/,
# contrôles de qualité choisis dans detecteur.yaml (qc.checks, qc.exclude), rapport d'inventaire.
# Identique dans chaque dossier de detecteurs/ : le détecteur est le dossier de ce fichier, la
# racine du dépôt est deux niveaux au-dessus. Copier un dossier de détecteur suffit.
ETAPE=(pipeline inventaire)
TITRE="1. Inventaire et contrôle qualité"
NOTE="Résultats : la base et le rapport d'inventaire sous data/ de ce dossier."

DET="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
RACINE="$(cd "$DET/../.." && pwd -P)"

attendre() {
  echo
  if [ -t 0 ]; then
    read -r -s -n 1 -p "Appuyez sur une touche pour fermer cette fenêtre..." _
    echo
  fi
}

# uv : sur le PATH, sinon là où son installeur (ou Homebrew) le met ; une fenêtre ouverte par
# le Finder ne lit pas toujours le PATH du shell.
if ! command -v uv >/dev/null 2>&1; then
  for dossier in "$HOME/.local/bin" "$HOME/.cargo/bin" /opt/homebrew/bin /usr/local/bin; do
    if [ -x "$dossier/uv" ]; then
      PATH="$dossier:$PATH"
      break
    fi
  done
fi
if ! command -v uv >/dev/null 2>&1; then
  echo
  echo "uv est introuvable (ni sur le PATH, ni dans ~/.local/bin)."
  echo "uv fait tourner le code du dépôt et installe son environnement au premier lancement."
  echo "Installation : https://docs.astral.sh/uv/getting-started/installation/"
  echo "Puis fermer cette fenêtre et relancer ce fichier."
  attendre
  exit 127
fi

echo "$TITRE"
echo "Détecteur : \"$DET\""
echo "Dépôt     : \"$RACINE\""
echo "Commande  : blanci --detecteur <ce dossier> ${ETAPE[*]}"
if [ -n "$NOTE" ]; then echo "$NOTE"; fi
echo
uv run --project "$RACINE" blanci --detecteur "$DET" "${ETAPE[@]}"
CODE=$?
echo
if [ "$CODE" -eq 0 ]; then
  echo "Terminé : code de sortie 0."
else
  echo "Échec : code de sortie $CODE. Le message d'erreur est au-dessus."
fi
attendre
exit "$CODE"
