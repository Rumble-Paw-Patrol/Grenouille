"""Port d'une page Streamlit du kit (poste d'annotation, tableau des encodeurs, application) : un
port que personne d'autre ne tient, et le même d'une ouverture à l'autre autant que possible.

Pourquoi : sous Windows, plusieurs serveurs Streamlit écoutent le même port sans aucune erreur
(Streamlit pose SO_REUSEADDR, qui y a ce sens), et le navigateur arrive chez l'un d'eux. Deux
lanceurs `4_annoter` de projets différents s'ouvraient tous deux sur 8501, et des écoutes
pouvaient aller dans la base de l'autre projet (24/12/2026).

Règle (`reserved`) : 8501 s'il est libre, car le navigateur garde les réglages d'écoute (volume,
gain) par adresse et un poste seul doit retrouver les siens ; sinon le port du projet, toujours le
même, tiré du chemin de son dossier (`own_port`). Un port demandé (`--port`) et pris est refusé
(`PortPris`), jamais remplacé en silence. Limite : un onglet resté ouvert sur 8501 se reconnecte
seul au projet ouvert ensuite sur 8501 ; fermer l'onglet avec le poste.

Deux lancements au même moment : un serveur met plusieurs secondes à écouter, son port semble
libre pendant ce temps. Le lanceur tient donc un verrou de fichier par port (`~/.kit/ports/`)
tant que son serveur tourne ; le système le rend à la mort du lanceur, même tué. Limites : si le
lanceur seul est tué pendant que son serveur démarre encore, le verrou est rendu trop tôt et le
projet suivant peut prendre le même port ; un programme étranger au kit ne regarde pas ces
verrous, et un autre compte de la même machine a les siens. Seul l'essai du port voit ces
serveurs, donc une fois qu'ils écoutent.
"""

from __future__ import annotations

import contextlib
import errno
import os
import socket
import sys
import zlib
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import IO

# Port par défaut de Streamlit : celui d'un poste ou d'un tableau ouvert seul.
STREAMLIT_PORT = 8501
# Premier port essayé par l'application, loin de 8501.
APPLICATION_PORT = 8510
# Ports propres à un projet : hors de ceux que Windows et macOS donnent aux connexions sortantes.
POSTE_PORTS = 20_000
TRIES = 50
# IPv6 absent ou coupé : l'essai en IPv4 suffit.
_NO_IPV6 = {errno.EADDRNOTAVAIL, errno.EAFNOSUPPORT, errno.EINVAL, errno.ENOPROTOOPT}


class PortPris(RuntimeError):
    """Port demandé déjà tenu ou impossible, ou aucun libre ; le message se montre tel quel."""


def is_free(port: int) -> bool:
    """Personne n'écoute `port`, à aucune adresse, en IPv4 comme en IPv6. L'essai se fait en
    double pile (« :: » qui prend aussi l'IPv4), comme Streamlit : sous Windows, deux essais
    séparés, un par famille, disent libre un port qu'un poste écoute ainsi."""
    if sys.platform != "win32" and _answers(port):
        return False
    for family, host in ((socket.AF_INET6, "::"), (socket.AF_INET, "0.0.0.0")):
        ipv6 = family == socket.AF_INET6
        try:
            with socket.socket(family, socket.SOCK_STREAM) as probe:
                if sys.platform == "win32":
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                else:
                    # Un port quitté à l'instant (connexions en TIME_WAIT) est libre : sans
                    # cela, un poste rouvert aussitôt changerait d'adresse.
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                if ipv6:
                    probe.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
                probe.bind((host, port))
        except OSError as error:
            if ipv6 and error.errno in _NO_IPV6:
                continue
            return False
    return True


def _answers(port: int) -> bool:
    """Un serveur répond sur cette machine. Sous macOS, SO_REUSEADDR laisse prendre « :: » alors
    qu'un serveur écoute 127.0.0.1. Pas sous Windows : un refus y prend deux secondes."""
    for host in ("127.0.0.1", "::1"):
        with contextlib.suppress(OSError), socket.create_connection((host, port), timeout=0.5):
            return True
    return False


def locks_dir() -> Path:
    """Dossier des verrous, `~/.kit/ports` ; `KIT_PORTS` le déplace (tests)."""
    env = os.environ.get("KIT_PORTS")
    return Path(env) if env else Path.home() / ".kit" / "ports"


def _lock(file: IO[bytes]) -> bool:
    """Prend le verrou de `file` sans attendre ; faux si un autre le tient. Un système de
    fichiers sans verrou compte comme pris par personne."""
    if sys.platform == "win32":
        import msvcrt

        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    import fcntl

    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    except OSError:
        pass
    return True


def _claim(port: int) -> contextlib.AbstractContextManager | None:
    """Prend `port` : son verrou d'abord, puis l'essai du port. None s'il est tenu ; sinon ce
    qu'il faut garder ouvert tant que le serveur tourne. Dossier des verrous impossible à écrire :
    l'essai du port seul, pour ne jamais empêcher d'annoter."""
    try:
        folder = locks_dir()
        folder.mkdir(parents=True, exist_ok=True)
        file = open(folder / f"{port}.lock", "ab")  # noqa: SIM115 (gardé ouvert par l'appelant)
    except OSError:
        return contextlib.nullcontext() if is_free(port) else None
    if _lock(file) and is_free(port):
        return file
    file.close()
    return None


def own_port(folder: str | Path, page: str = "") -> int:
    """Port propre au projet `folder` (entre 20000 et 29999), tiré du chemin de son dossier, donc
    le même à chaque fois ; `page` : une autre page du même projet, qui a le sien."""
    key = os.path.normcase(os.path.abspath(folder)) + (f"|{page}" if page else "")
    return POSTE_PORTS + zlib.crc32(key.encode()) % 10_000


def candidates(folder: str | Path, page: str = "") -> list[int]:
    """Ports essayés pour une page du projet, dans l'ordre : 8501, le sien, puis les suivants."""
    own = own_port(folder, page)
    return [STREAMLIT_PORT, *range(own, own + TRIES)]


@contextlib.contextmanager
def reserved(ports: Iterable[int], asked: int | None = None) -> Iterator[int]:
    """`with reserved(candidates(dossier), port_demandé) as port:` puis lancer le serveur dans le
    bloc : le premier port libre de `ports`, ou `asked` s'il est donné, réservé jusqu'à la sortie
    du bloc. `PortPris` si `asked` est tenu ou hors de 1 à 65535, ou si aucun n'est libre."""
    # 0 laisserait le système choisir : l'adresse annoncée serait fausse.
    if asked is not None and not 1 <= asked <= 65_535:
        raise PortPris(f"le port {asked} n'existe pas : en donner un entre 1 et 65535.")
    tried = list(ports) if asked is None else [asked]
    for port in tried:
        claim = _claim(port)
        if claim is not None:
            with claim:
                yield port
            return
    if asked is not None:
        raise PortPris(
            f"le port {asked} est déjà pris, peut-être par la page d'un autre projet : en donner "
            "un autre, ou lancer sans --port pour qu'un port libre soit choisi."
        )
    raise PortPris(f"aucun port libre parmi {len(tried)} essayés ({tried[0]} à {tried[-1]}).")


def free_port(first: int = APPLICATION_PORT, tries: int = TRIES) -> int:
    """Premier port libre et non réservé à partir de `first`, sans le garder."""
    with reserved(range(first, first + tries)) as port:
        return port


def poste_port(folder: str | Path) -> int:
    """Port du poste ouvert par l'application : celui du projet, ou le premier libre après lui.
    Jamais 8501 : l'application l'annonce avant que le poste ne le réserve lui-même."""
    return free_port(own_port(folder))
