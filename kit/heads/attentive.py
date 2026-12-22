"""Attentive probing (§3) : tête d'attention sur les jetons d'un encodeur, avant agrégation.

L'embedding d'une fenêtre est la moyenne de ses jetons (morceaux de temps × fréquence). Une
note de 0,1 s dans une fenêtre de 5 s ne tient que dans un ou deux jetons : la moyenne la
dilue dans le fond. La tête d'attention apprend une requête q qui pondère les jetons :

    a_t = softmax_t(x̃_t · q / √d),  z = Σ_t a_t x̃_t,  score = w · z + b

(x̃ : jetons standardisés). Une requête, un vecteur de classement : d·2 + 1 paramètres, peu
pour ~150–200 positifs (§3 : « ≥ 150–200 annotations »). Entraînement avec torch (groupe
`research`), application en numpy ; sauvegarde JSON + npz, sans pickle (§7).

Régularisations (tri de Léonard du 26/09, DECISIONS n° 117), coupées par défaut, activées dans
le nom de la tête (`attentive+R41+R42`) :

| R | quoi |
|---|---|
| R40 | weight decay choisi par validation groupée sur une grille |
| R41 | AdamW (weight decay découplé) au lieu de la L2 d'Adam |
| R42 | arrêt précoce : époques choisies sur la courbe de validation moyenne des folds groupés |
| R43 | pénalité d'entropie de l'attention : > 0 piquée (note brève), < 0 diffuse (chœur) |
| R45 | dropout des jetons : chaque jeton masqué avec la probabilité p avant l'attention |
| R46 | dropout des dimensions de z, le vecteur agrégé |
| R47 | départ et rétrécissement vers la logistique sur la moyenne des jetons : ½λ‖w − w₀‖² |

R40, R42 et R46 valent aussi pour la sonde à portes (R85, `kit/heads/gated.py`). R40 et R42
entourent l'entraînement (`regularization.fit_with_options`) ; les autres sont des options de
`fit_attentive`, appliquées dans la boucle d'entraînement.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from kit.heads import disk_tokens
from kit.heads.disk_tokens import DiskTokens, as_tokens, block_rows, mapped_member
from kit.heads.regularization import (
    attention_entropy,
    balanced_bce,
    dropout,
    import_torch,
    keep_mask,
    l2_sp_penalty,
    logistic_start,
    optimise,
    validation_criterion,
)


def standardised_tokens(tokens: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(jetons standardisés en float32, moyenne, écart type de chaque dimension, en float32).

    B6 de l'audit de portabilité : une seule copie float32 des jetons reçus (float16 du stock,
    gardés tels quels jusqu'au fold), remplie, réduite et standardisée par blocs
    (`disk_tokens.block_rows`) ; moyenne et écart type en float64. Avant : copie float32 de tout
    le stock, écart type sur une copie de plus, puis `(jetons − moyenne) / écart` en deux
    tableaux de la taille des jetons. Écart nul → 1, comme `feature_scaling`."""
    tokens = as_tokens(tokens)
    x = np.empty(tokens.shape, dtype=np.float32)
    d = x.shape[-1]
    step = block_rows(tokens)
    total = np.zeros(d, dtype=np.float64)
    for start in range(0, len(x), step):
        block = x[start : start + step]
        block[...] = tokens[start : start + step]
        total += block.reshape(-1, d).sum(axis=0, dtype=np.float64)
    count = max(x.size // d, 1)
    mean = total / count
    squares = np.zeros(d, dtype=np.float64)
    for start in range(0, len(x), step):
        block = x[start : start + step].reshape(-1, d)
        squares += ((block - mean) ** 2).sum(axis=0)
    std = np.sqrt(squares / count)
    mean32 = mean.astype(np.float32)
    scale = np.where(std > 0, std, 1.0).astype(np.float32)
    x -= mean32
    x /= scale
    return x, mean32, scale


def _softmax(x: np.ndarray, axis: int) -> np.ndarray:
    x = x - x.max(axis=axis, keepdims=True)
    e = np.exp(x)
    return e / e.sum(axis=axis, keepdims=True)


@dataclass
class AttentiveHead:
    mean: np.ndarray  # (d,)
    scale: np.ndarray  # (d,)
    query: np.ndarray  # (d,)
    weight: np.ndarray  # (d,)
    bias: float
    meta: dict[str, Any] = field(default_factory=dict)

    def attention(self, tokens: np.ndarray) -> np.ndarray:
        """Poids d'attention (fenêtres, jetons) : quels morceaux de la fenêtre comptent."""
        x = (np.asarray(tokens, dtype=np.float32) - self.mean) / self.scale
        return _softmax(x @ self.query / np.sqrt(x.shape[-1]), axis=1)

    def decision(self, tokens: np.ndarray) -> np.ndarray:
        tokens = as_tokens(tokens)
        step = block_rows(tokens)
        if len(tokens) > step:  # B6 : jamais tout le fold testé en float32
            blocks = range(0, len(tokens), step)
            return np.concatenate([self.decision(tokens[i : i + step]) for i in blocks])
        x = (np.asarray(tokens, dtype=np.float32) - self.mean) / self.scale
        a = _softmax(x @ self.query / np.sqrt(x.shape[-1]), axis=1)
        return np.einsum("nt,ntd->nd", a, x) @ self.weight + self.bias

    def save(self, directory: Path) -> None:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        np.savez(
            directory / "weights.npz",
            mean=self.mean,
            scale=self.scale,
            query=self.query,
            weight=self.weight,
        )
        manifest = {"kind": "attentive", "bias": self.bias, "meta": self.meta}
        (directory / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> AttentiveHead:
        directory = Path(directory)
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        w = np.load(directory / "weights.npz")
        return cls(
            w["mean"], w["scale"], w["query"], w["weight"], manifest["bias"], manifest["meta"]
        )


def fit_attentive(
    tokens: np.ndarray,
    y: np.ndarray,
    weight_decay: float = 1e-3,
    epochs: int = 300,
    lr: float = 5e-2,
    seed: int = 0,
    *,
    optimizer: str = "adam",
    token_dropout: float = 0.0,
    entropy: float = 0.0,
    dim_dropout: float = 0.0,
    shrink: float = 0.0,
    shrink_C: float = 1.0,
    validation: tuple[np.ndarray, np.ndarray] | None = None,
    patience: int | None = 20,
    monitor: str = "loss",
    warmup: int = 0,
    clip_norm: float | None = None,
    average: str | None = None,
    ema_decay: float = 0.99,
    swa_start: float = 0.75,
) -> AttentiveHead:
    """Entraîne la tête (lot entier, Adam, entropie croisée à classes équilibrées).

    Options (toutes coupées par défaut) : `optimizer="adamw"` (R41), `entropy` (R43),
    `token_dropout` (R45),
    `dim_dropout` (R46), `shrink` λ > 0 (R47 : w part de w₀, logistique de C `shrink_C` sur la
    moyenne des jetons, et ½λ‖w − w₀‖² remplace le weight decay sur w), `validation`
    (jetons, labels) de micros tenus à l'écart, `patience` (None : pas d'arrêt, courbe
    complète) et `monitor` ("loss" ou "ap") pour R42 (`regularization.fit_with_options`) ;
    la courbe de validation est rangée dans `meta["validation_curve"]`. `warmup`, `clip_norm` :
    R59 ; `average`, `ema_decay`, `swa_start` : R64. Toute la mécanique de ces régularisations
    est dans `kit/heads/regularization/`."""
    torch = import_torch("l'attentive probing")
    tokens = as_tokens(tokens)
    if tokens.ndim != 3:
        raise ValueError(f"jetons attendus en (fenêtres, jetons, dim), reçu {tokens.shape}")
    y = np.asarray(y).astype(np.float32)
    standardised, mean, scale = standardised_tokens(tokens)
    x = torch.from_numpy(standardised)
    target = torch.from_numpy(y)
    n, t, d = x.shape

    torch.manual_seed(seed)
    query = torch.zeros(d, requires_grad=True)  # départ : moyenne simple des jetons
    weight = torch.zeros(d, requires_grad=True)
    bias = torch.zeros(1, requires_grad=True)
    start = None
    if shrink > 0:  # R47 : départ depuis la logistique sur la moyenne des jetons
        w0, b0 = logistic_start(x.mean(dim=1).numpy(), y, shrink_C, seed)
        start = torch.from_numpy(w0)
        with torch.no_grad():
            weight.copy_(start)
            bias.fill_(b0)
    loss_fn = balanced_bce(torch, y)

    attention = {}

    def logits(inputs, train: bool):
        scores = inputs @ query / d**0.5
        if train and token_dropout > 0:
            scores = scores.masked_fill(~keep_mask(torch, *scores.shape, token_dropout), -1e9)
        weights = torch.softmax(scores, dim=1)
        attention["weights"] = weights
        z = torch.einsum("nt,ntd->nd", weights, inputs)
        z = dropout(torch, z, dim_dropout, train)  # R46
        return z @ weight + bias

    def loss_of():
        loss = loss_fn(logits(x, True), target)
        if entropy:  # R43 : > 0 pousse vers une attention piquée, < 0 vers une attention diffuse
            loss = loss + entropy * attention_entropy(torch, attention["weights"])
        if start is not None:  # R47 = L2-SP (R62) vers la logistique
            loss = loss + l2_sp_penalty(torch, [weight], [start], shrink)
        return loss

    validation_loss = None
    if validation is not None:
        x_val = torch.from_numpy((np.asarray(validation[0], dtype=np.float32) - mean) / scale)
        validation_loss = validation_criterion(
            torch, loss_fn, lambda: logits(x_val, False), validation[1], monitor
        )
    curve: list[float] = []
    best_epoch = optimise(
        [query, weight, bias],
        [True, start is None, True],
        loss_of,
        epochs=epochs,
        lr=lr,
        weight_decay=weight_decay,
        optimizer=optimizer,
        validation_loss=validation_loss,
        patience=patience,
        curve=curve,
        warmup=warmup,
        clip_norm=clip_norm,
        average=average,
        ema_decay=ema_decay,
        swa_start=swa_start,
    )
    meta: dict[str, Any] = {
        "weight_decay": weight_decay,
        "epochs": epochs,
        "lr": lr,
        "n_tokens": tokens.shape[1],
    }
    options = {
        "optimizer": optimizer if optimizer != "adam" else None,
        "token_dropout": token_dropout or None,
        "entropy": entropy or None,
        "dim_dropout": dim_dropout or None,
        "shrink": shrink or None,
        "shrink_C": shrink_C if shrink else None,
        "best_epoch": best_epoch if validation is not None else None,
        "warmup": warmup or None,
        "clip_norm": clip_norm or None,
        "average": average,
        "validation_curve": curve or None,
    }
    meta |= {k: v for k, v in options.items() if v is not None}
    return AttentiveHead(
        mean.astype(np.float32),
        scale,
        query.detach().numpy().astype(np.float32),
        weight.detach().numpy().astype(np.float32),
        float(bias.detach().numpy()[0]),
        meta,
    )


# --- Stock de jetons -------------------------------------------------------------------------


@dataclass
class TokenStore:
    """Jetons des seules fenêtres du benchmark (étiquetées, n° 231) : un stock
    complet serait trop lourd (perch_v2 : 16 × 1 536 valeurs par fenêtre).

    Un fichier par lot écrit (`<root>/<stock>/part_<n>.npz`, float16) : B6 de l'audit de
    portabilité, avant tout le stock était relu et réécrit à chaque enregistrement (12,9 To
    écrits pour les clips de Gunshot). Un stock d'avant (`<root>/<stock>.npz`) est lu comme
    premier lot. Une fenêtre écrite deux fois : le lot le plus récent l'emporte."""

    root: Path  # data/tokens
    encoder_id: str

    @property
    def path(self) -> Path:
        """Fichier unique d'un stock écrit avant le lot 11a, lu s'il existe."""
        return Path(self.root) / f"{self.encoder_id}.npz"

    @property
    def directory(self) -> Path:
        return Path(self.root) / self.encoder_id

    def parts(self) -> list[Path]:
        """Fichiers du stock, du plus ancien au plus récent."""
        found = [self.path] if self.path.exists() else []
        if self.directory.is_dir():
            found += sorted(self.directory.glob("part_*.npz"))
        return found

    def exists(self) -> bool:
        return bool(self.parts())

    def write(self, window_ids: list[str], tokens: np.ndarray) -> Path:
        """Ajoute un lot de jetons, dans un fichier à lui ; une fenêtre déjà présente est
        remplacée (lue dans le lot le plus récent)."""
        ids, values = list(window_ids), np.asarray(tokens, dtype=np.float16)
        self.directory.mkdir(parents=True, exist_ok=True)
        done = sorted(self.directory.glob("part_*.npz"))
        n = 1 + max((int(p.stem.split("_")[1]) for p in done), default=-1)
        target = self.directory / f"part_{n:06d}.npz"
        tmp = self.directory / f"tmp_{target.name}"
        np.savez(tmp, window_ids=np.array(ids), tokens=values)
        tmp.replace(target)
        return target

    def _index(self) -> tuple[list[Path], dict[str, tuple[int, int]]]:
        """(lots, {fenêtre : (lot, ligne)}), le plus récent l'emportant ; ne lit que les noms."""
        parts, index = self.parts(), {}
        for i, part in enumerate(parts):
            with np.load(part) as data:
                for row, window in enumerate(data["window_ids"].tolist()):
                    index[window] = (i, row)
        return parts, index

    def window_ids(self) -> list[str]:
        """Fenêtres du stock (sans lire les jetons)."""
        return list(self._index()[1])

    def coverage(self, window_ids: list[str]) -> int:
        """Combien de `window_ids` ont leurs jetons (F5 : le dire quand il en manque)."""
        index = self._index()[1]
        return sum(w in index for w in window_ids)

    def read(self) -> tuple[list[str], np.ndarray]:
        ids = self.window_ids()
        tokens = self.load(ids)
        return ids, tokens if tokens is not None else np.zeros((0,), np.float32)

    @staticmethod
    def _on_disk(parts: list[Path], where: list[tuple[int, int]]) -> DiskTokens | None:
        """Jetons des lignes `where` (lot, ligne) laissés dans leurs lots, si leur taille dépasse
        `disk_tokens.DISK_TOKENS_BYTES` ; None sinon."""
        if not where:
            return None
        first = mapped_member(parts[where[0][0]], "tokens")
        tail = first.shape[1:]
        if len(where) * int(np.prod(tail)) * 2 <= disk_tokens.DISK_TOKENS_BYTES:
            return None
        part, row = np.array(where, dtype=np.int64).T
        maps = [mapped_member(p, "tokens") for p in parts]
        return DiskTokens(maps, part, row, tail)

    def load(self, window_ids: list[str]) -> np.ndarray | DiskTokens | None:
        """Jetons alignés sur `window_ids`, en float16 comme sur disque, ou None s'il en manque
        (stock absent ou partiel). Rempli lot par lot (B6 de l'audit de portabilité : avant,
        le stock entier en float16, sa sélection puis sa conversion en float32, environ 4 fois
        le fichier en mémoire). Les têtes ne convertissent en float32 que les fenêtres d'un
        fold (`standardised_tokens`, `pooling.pool` par blocs) : voir `tokens_memory_gb`.
        Au-delà de `disk_tokens.DISK_TOKENS_BYTES`, rien n'est chargé : `DiskTokens`, lus sur
        disque à la demande (Rain)."""
        parts, index = self._index()
        if not parts or any(w not in index for w in window_ids):
            return None
        lazy = self._on_disk(parts, [index[w] for w in window_ids])
        if lazy is not None:
            return lazy
        out: np.ndarray | None = None
        for i, part in enumerate(parts):
            rows = [(k, index[w][1]) for k, w in enumerate(window_ids) if index[w][0] == i]
            if not rows:
                continue
            with np.load(part) as data:
                tokens = data["tokens"]
            if out is None:
                out = np.empty((len(window_ids), *tokens.shape[1:]), dtype=np.float16)
            out[[k for k, _ in rows]] = tokens[[r for _, r in rows]]
        if out is None:  # aucune fenêtre demandée
            return np.zeros((0,), np.float16)
        return out


def tokens_memory_gb(n_windows: int, values: int) -> float:
    """Mémoire tenue par une tête à jetons sur `n_windows` fenêtres de `values` valeurs (B6).
    Jetons laissés sur disque (plus de `disk_tokens.DISK_TOKENS_BYTES`) : la seule copie float32
    du fold d'apprentissage (≈ 80 % des fenêtres), soit ≈ 1,6 fois leur taille. Sinon :
    le stock chargé en float16 (2 octets), plus, pour le fold d'apprentissage (≈ 80 % des
    fenêtres à 5 folds), sa sélection en float16 et sa copie float32 standardisée (6 octets) ;
    soit ≈ 3,4 fois la taille des jetons sur disque. Sans le réservoir de torch ni Python."""
    if n_windows * values * 2 > disk_tokens.DISK_TOKENS_BYTES:
        return n_windows * values * 0.8 * 4 / 1e9
    return n_windows * values * (2 + 0.8 * 6) / 1e9


# B7 : le stock filtré (traitement en amont) a ses propres jetons
TOKENS_HINT = (
    "kit <détecteur> tokens --encoder <entrée>, avec le même --upstream et le même --overlap "
    "que l'encodage du stock"
)


def tokens_note(cfg: dict, encoder_id: str, window_ids: list[str]) -> str | None:
    """F5 de l'audit de portabilité : jetons calculés mais pas pour toutes les fenêtres (une
    annotation de plus depuis `kit … tokens`) : les têtes à jetons sont retirées, et on le dit.
    None si le stock de jetons est absent ou complet."""
    from kit.core.config import config_path

    store = TokenStore(config_path(cfg, "tokens"), encoder_id)
    if not store.exists():
        return None
    have = store.coverage(window_ids)
    if have == len(window_ids):
        return None
    return (
        f"jetons : {have} fenêtres sur {len(window_ids)}, têtes à jetons retirées "
        f"(attentive, proto_probe, cascade, logistic:<pooling>) ; {TOKENS_HINT}"
    )
