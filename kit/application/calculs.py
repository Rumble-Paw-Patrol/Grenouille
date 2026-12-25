"""Un calcul de l'application dans son propre processus, qu'on suit et qu'on arrête (n° 225).

La page lance `python -m kit <dossier> pipeline <étapes>` (la commande des lanceurs) par un petit
gardien, ce module exécuté (`python -m kit.application.calculs <dossier> <demande>`), détaché du
serveur : fermer l'onglet, l'application ou sa fenêtre n'arrête pas un calcul de plusieurs heures,
et l'application rouverte reprend le suivi. Tout passe par des fichiers, sous
`<reports>/application/` :

- `calcul.json` : l'état (titre, étapes, début, fin, code de sortie), écrit par le gardien seul ;
- `calcul.lock` : tenu verrouillé par le gardien tant qu'il vit. C'est le verrou, rendu par le
  système à la mort du processus, qui dit si le calcul tourne, pas un numéro de processus (un
  autre programme peut le reprendre après un redémarrage). Il garantit aussi un seul calcul à la
  fois par projet ;
- `calcul.arret` : l'identifiant du calcul à arrêter, écrit par la page, lu par le gardien, qui
  arrête la commande et tout ce qu'elle a lancé (l'encodage tourne dans un sous-processus) ;
- `calcul_<date>_<heure>.log` : la sortie de la commande, un fichier par calcul.

Le poste d'annotation passe par le même gardien (`poste.*`), mais reste attaché à la fenêtre de
l'application : la fermer le ferme.

Sous Windows, tout ce que le gardien lance meurt avec lui (`_die_together`), même s'il est tué
seul : un verrou libre veut bien dire que plus rien ne tourne.

Limites : sous macOS et Linux, un gardien tué seul (`kill -9`) laisse sa commande finir sans
suivi ; un calcul lancé hors de l'application (lanceurs, terminal) n'est pas vu ; l'arrêt est
immédiat, l'étape interrompue n'écrit pas son entrée dans `pipeline.md` (ce que les étapes et les
sous-processus ont déjà rangé reste, la reprise ne refait que le reste). N'importe ni Streamlit ni
les cibles.
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, BinaryIO

from kit.core.detecteurs import PROJECT_ROOT

FOLDER_NAME = "application"
CALCUL, POSTE = "calcul", "poste"
RUNNING, DONE, FAILED, STOPPED, LOST = "en cours", "terminé", "échec", "arrêté", "interrompu"
# Code de sortie du gardien quand un autre tient déjà le verrou.
BUSY_CODE = 3
POLL_S = 0.5
# Attente du démarrage du gardien (Python à froid sur un PC chargé : quelques secondes).
START_TIMEOUT_S = 60.0
_START = threading.Lock()  # deux onglets du même serveur qui lancent au même instant


@dataclass(frozen=True)
class Job:
    """Un calcul, en cours ou fini : ce que `<genre>.json` en dit, `state` corrigé d'après le
    verrou (« en cours » sans verrou : `LOST`, le PC s'est éteint ou le gardien a été tué)."""

    id: str
    title: str
    steps: tuple[str, ...]
    state: str
    started: str
    ended: str | None
    code: int | None
    log: Path
    extra: dict[str, Any]

    @property
    def running(self) -> bool:
        return self.state == RUNNING

    @property
    def seconds(self) -> float:
        end = datetime.fromisoformat(self.ended) if self.ended else datetime.now()
        return max(0.0, (end - datetime.fromisoformat(self.started)).total_seconds())


# --- Fichiers -------------------------------------------------------------------------------


@contextlib.contextmanager
def _locked(path: Path, wait_s: float = 0.0) -> Iterator[bool]:
    """Tient le verrou `path` pendant le bloc et dit s'il l'a obtenu (essais pendant
    `wait_s`). Verrou du système : rendu à la mort du processus, quelle qu'elle soit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as handle:
        until = time.monotonic() + wait_s
        while not (held := _lock(handle)) and time.monotonic() < until:
            time.sleep(0.05)
        try:
            yield held
        finally:
            if held:
                _unlock(handle)


def _lock(handle: BinaryIO) -> bool:
    try:
        if sys.platform == "win32":
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return False
    return True


def _unlock(handle: BinaryIO) -> None:
    if sys.platform == "win32":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        import fcntl

        fcntl.flock(handle, fcntl.LOCK_UN)


def _retry(action: Any, tries: int = 40) -> Any:
    """Sous Windows, remplacer un fichier qu'un autre lit (ou lire un fichier qu'on remplace)
    échoue un instant : quelques essais avant de laisser passer l'erreur."""
    for _ in range(tries - 1):
        try:
            return action()
        except PermissionError:
            time.sleep(0.05)
    return action()


def _write_state(folder: Path, kind: str, state: dict[str, Any]) -> None:
    path = folder / f"{kind}.json"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    _retry(lambda: os.replace(tmp, path))


def _read_state(folder: Path, kind: str) -> dict[str, Any] | None:
    try:
        raw = _retry(lambda: (folder / f"{kind}.json").read_text(encoding="utf-8"))
        state = json.loads(raw)
    except (OSError, ValueError):
        return None
    return state if isinstance(state, dict) and state.get("id") else None


def tail(path: Path, lines: int = 15, size: int = 65536) -> str:
    """Les dernières lignes d'un journal, sans le lire en entier ; vide s'il n'existe pas."""
    try:
        with path.open("rb") as handle:
            handle.seek(0, os.SEEK_END)
            handle.seek(max(0, handle.tell() - size))
            text = handle.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(text.splitlines()[-lines:])


# --- Côté page --------------------------------------------------------------------------------


def busy(folder: Path, kind: str = CALCUL) -> bool:
    """Un gardien tient-il le verrou ?"""
    if not (folder / f"{kind}.lock").exists():
        return False
    with _locked(folder / f"{kind}.lock") as free:
        return not free


def status(folder: Path, kind: str = CALCUL) -> Job | None:
    """Le dernier calcul du projet, ou None s'il n'y en a jamais eu."""
    state = _read_state(folder, kind)
    if state is None:
        return None
    if state["state"] == RUNNING and not busy(folder, kind):
        state = _read_state(folder, kind) or state  # fini entre les deux lectures ?
        if state["state"] == RUNNING:
            state = {**state, "state": LOST}
    return Job(
        id=state["id"],
        title=state.get("title", ""),
        steps=tuple(state.get("steps", ())),
        state=state["state"],
        started=state["started"],
        ended=state.get("ended"),
        code=state.get("code"),
        log=Path(state["log"]),
        extra=state.get("extra") or {},
    )


def chain_command(detector: str | Path, steps: tuple[str, ...] | list[str]) -> list[str]:
    """La commande des lanceurs : `python -m kit <dossier> pipeline <étapes>`."""
    return [sys.executable, "-m", "kit", str(detector), "pipeline", *steps]


def start(
    folder: Path,
    argv: list[str],
    title: str,
    steps: tuple[str, ...] | list[str] = (),
    kind: str = CALCUL,
    extra: dict[str, Any] | None = None,
) -> Job:
    """Lance `argv` par un gardien et rend le calcul dès que le gardien l'a pris en charge.
    `RuntimeError` si un calcul tourne déjà, ou si le gardien ne démarre pas."""
    with _START:
        if busy(folder, kind):
            raise RuntimeError("un calcul de ce projet tourne déjà : l'attendre, ou l'arrêter")
        folder.mkdir(parents=True, exist_ok=True)
        now = datetime.now()
        run = f"{now:%Y%m%d_%H%M%S_%f}"
        request = {
            "id": run,
            "title": title,
            "steps": list(steps),
            "argv": [str(a) for a in argv],
            "log": str(folder / f"{kind}_{run[:15]}.log"),
            "extra": extra or {},
        }
        worker = subprocess.Popen(
            [sys.executable, "-m", __name__, str(folder), kind, json.dumps(request)],
            cwd=PROJECT_ROOT,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            **_detached(kind),
        )
        until = time.monotonic() + START_TIMEOUT_S
        while time.monotonic() < until:
            state = _read_state(folder, kind)
            if state is not None and state["id"] == run:
                job = status(folder, kind)
                assert job is not None
                return job
            if worker.poll() is not None:
                break
            time.sleep(0.1)
        if worker.poll() == BUSY_CODE:
            raise RuntimeError("un calcul de ce projet tourne déjà : l'attendre, ou l'arrêter")
        raise RuntimeError(f"le calcul n'a pas démarré (code {worker.poll()}) : {folder}")


def _detached(kind: str) -> dict[str, Any]:
    """Options de lancement du gardien : un calcul a sa propre console invisible (la fermeture
    de la fenêtre de l'application ne l'atteint pas) ; le poste garde celle de l'application."""
    if kind == POSTE:
        return {}
    if sys.platform == "win32":
        return {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def stop(folder: Path, kind: str = CALCUL) -> None:
    """Demande l'arrêt du calcul en cours ; le gardien l'exécute dans la demi-seconde."""
    state = _read_state(folder, kind)
    if state is not None:
        (folder / f"{kind}.arret").write_text(state["id"], encoding="utf-8")


# --- Le gardien ---------------------------------------------------------------------------------


def _stop_asked(folder: Path, kind: str, run: str) -> bool:
    try:
        return (folder / f"{kind}.arret").read_text(encoding="utf-8").strip() == run
    except OSError:
        return False


def _kill_tree(proc: subprocess.Popen) -> None:
    """Arrête la commande et ses sous-processus (`kit … embed`, Streamlit du poste)."""
    if sys.platform == "win32":
        subprocess.call(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGTERM)
        try:
            proc.wait(10)
        except subprocess.TimeoutExpired:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
    proc.wait()


def _die_together() -> bool:
    """Windows : met le gardien, et donc tout ce qu'il lancera, dans un groupe de processus (job
    object) que le système arrête en entier dès que le gardien disparaît, tué seul compris.
    Appelé avant de lancer la commande : l'y mettre après laisserait dehors ce qu'elle aurait déjà
    lancé (le python.exe d'un environnement virtuel en lance aussitôt un second). Rend False si
    le système refuse, ou hors de Windows."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):  # JOBOBJECT_BASIC_LIMIT_INFORMATION
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class Extended(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
        _fields_ = [
            ("Basic", Basic),
            ("IoInfo", ctypes.c_uint64 * 6),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = wintypes.HANDLE
    kernel.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD
    ]  # fmt: skip
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        return False
    limits = Extended()
    limits.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    # 9 : JobObjectExtendedLimitInformation. Le groupe n'est jamais refermé ici : il l'est par le
    # système, à la fin du gardien.
    return bool(
        kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits))
        and kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess())
    )


def guard(folder: Path, kind: str, request: dict[str, Any]) -> int:
    """Le gardien : prend le verrou (sinon `BUSY_CODE`), lance la commande, attend sa fin ou une
    demande d'arrêt, écrit l'état. Rend le code de la commande. Toujours dans son propre
    processus : sous Windows, ce qu'il lance s'arrête quand il finit."""
    with _locked(folder / f"{kind}.lock", wait_s=2.0) as held:
        if not held:
            return BUSY_CODE
        argv = request.pop("argv")
        state = {**request, "state": RUNNING, "code": None, "ended": None,
                 "started": datetime.now().isoformat(timespec="seconds")}  # fmt: skip
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
        asked = threading.Event()
        for name in ("SIGINT", "SIGTERM", "SIGHUP"):  # fenêtre de l'application fermée (poste)
            if hasattr(signal, name) and threading.current_thread() is threading.main_thread():
                signal.signal(getattr(signal, name), lambda *_: asked.set())
        stopped = False
        with Path(state["log"]).open("ab") as log:
            log.write(f"--- {' '.join(argv)}\n".encode())
            if not _die_together() and sys.platform == "win32":
                log.write("--- attention : gardien tué seul, la commande continuerait\n".encode())
            log.flush()
            try:
                proc = subprocess.Popen(
                    argv, cwd=PROJECT_ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log,
                    stderr=subprocess.STDOUT, start_new_session=sys.platform != "win32",
                )  # fmt: skip
            except OSError as error:
                log.write(f"lancement impossible : {error}\n".encode())
                code = 127
                _write_state(folder, kind, state)
            else:
                _write_state(folder, kind, state)
                while (code := proc.poll()) is None:
                    if asked.is_set() or _stop_asked(folder, kind, state["id"]):
                        stopped = True
                        _kill_tree(proc)
                        code = proc.returncode
                        log.write("--- arrêté à la demande\n".encode())
                        break
                    time.sleep(POLL_S)
        state |= {
            "state": STOPPED if stopped else DONE if code == 0 else FAILED,
            "code": code,
            "ended": datetime.now().isoformat(timespec="seconds"),
        }
        _write_state(folder, kind, state)
    return code


if __name__ == "__main__":
    raise SystemExit(guard(Path(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3])))
