#!/usr/bin/env bash
# Application pour les naturalistes (macOS : double-clic dans le Finder ; Linux : depuis un
# terminal). Ouvre le dernier projet dans le navigateur, ou la page d'accueil au premier lancement.
# Les options passent à l'application : « Ouvrir les exemples.command » s'en sert (--demo).
# Cette fenêtre reste ouverte tant que l'application tourne : la fermer arrête l'application.
# Ce fichier reste à sa place : la racine du dépôt est deux dossiers au-dessus de lui.
TITRE="Application pour les naturalistes"

RACINE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"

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
echo "Dépôt    : \"$RACINE\""
echo "Commande : python -m kit.naturaliste $*"
echo
uv run --project "$RACINE" python -m kit.naturaliste "$@"
CODE=$?
echo
if [ "$CODE" -eq 0 ]; then
  echo "Application fermée."
else
  echo "Échec : code de sortie $CODE. Le message d'erreur est au-dessus."
fi
attendre
exit "$CODE"
