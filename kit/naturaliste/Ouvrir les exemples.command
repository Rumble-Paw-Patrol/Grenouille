#!/usr/bin/env bash
# Ouvre l'application sur des projets d'exemple : sons et positions inventés, rien n'est mesuré.
# Ils sont fabriqués au premier lancement, en quelques minutes.
exec bash "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/Ouvrir.command" --demo "$@"
