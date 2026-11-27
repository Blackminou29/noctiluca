# -*- coding: utf-8 -*-
"""Apprendre : ce que l'utilisateur a déjà dit vouloir.

« C'est voulu » fait deux choses. Dans **ce** morceau, le constat ne revient
plus : sa signature est rangée dans le projet (``Project.guide_ok``), et
suit le brouillon. D'un morceau à l'autre, le guide compte le genre de
constat qu'on vient de contredire ; passé quelques fois, il en doute moins
fort — ses « erreurs probables » de ce genre deviennent « à écouter ».
Quelqu'un qui joue volontiers une note hors du ton n'a pas à s'en justifier
à chaque morceau.

Le compte tient dans ``guide.json``, dans le dossier de configuration. Il ne
contient que des nombres par genre de constat : aucune note, aucun nom de
morceau. Un fichier absent ou abîmé repart de zéro, sans rien lever — la
mémoire du guide n'est jamais une raison de ne pas ouvrir l'atelier.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from ...i18n import tr
from .verdict import ERROR, LISTEN

log = logging.getLogger(__name__)

__all__ = ["Memory", "accept", "HALF_LIFE", "FLOOR"]

#: Après tant de « C'est voulu » d'un même genre, le détecteur doute deux
#: fois moins ; il ne descend jamais sous ``FLOOR``.
HALF_LIFE = 5
FLOOR = 0.25

_VERSION = 1


class Memory:
    """Les habitudes de l'utilisateur, par genre de constat."""

    def __init__(self, path=None) -> None:
        self.path = Path(path) if path else None
        self._counts: dict[str, int] = {}
        self._load()

    def _load(self) -> None:
        if self.path is None:
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            counts = data["voulus"]
            self._counts = {str(kind): max(0, int(count))
                            for kind, count in counts.items()}
        except FileNotFoundError:
            self._counts = {}
        except Exception as exc:      # noqa: BLE001 - abîmé : on repart de zéro
            log.warning("mémoire du guide illisible (%s) : elle repart de "
                        "zéro", exc)
            self._counts = {}

    def count(self, kind: str) -> int:
        """Combien de fois ce genre de constat a été déclaré voulu."""
        return int(self._counts.get(str(kind), 0))

    def weight(self, kind: str) -> float:
        """Ce qui reste des doutes de ce détecteur, de 1 (intacts) à
        :data:`FLOOR` : deux fois moins tous les :data:`HALF_LIFE` « C'est
        voulu »."""
        return max(FLOOR, 0.5 ** (self.count(kind) / float(HALF_LIFE)))

    def note(self, kind: str) -> str:
        """La phrase qui dit pourquoi le guide doute moins."""
        return tr("vous avez déjà dit %d fois que c'était voulu") \
            % self.count(kind)

    def accept_kind(self, kind: str) -> None:
        self._counts[str(kind)] = self.count(kind) + 1

    def accept(self, finding) -> None:
        """« C'est voulu » : le genre de ce constat compte une fois de
        plus — s'il s'agissait bien d'un doute, pas d'un procédé déjà
        reconnu."""
        if getattr(finding, "verdict", ERROR) in (ERROR, LISTEN):
            self.accept_kind(finding.kind)

    def save(self) -> None:
        """Range la mémoire ; un disque plein ou un dossier absent se
        notent au journal, sans plus."""
        if self.path is None:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_name(self.path.name + ".tmp")
            temporary.write_text(json.dumps(
                {"version": _VERSION, "voulus": dict(sorted(
                    self._counts.items()))}, ensure_ascii=False, indent=1),
                encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError as exc:
            log.warning("mémoire du guide non rangée : %s", exc)


def accept(project, finding, memory: Memory | None = None) -> None:
    """« C'est voulu » : le constat ne reviendra pas dans ce projet, et la
    mémoire, si on la donne, s'en souvient."""
    if not hasattr(project, "guide_ok") or project.guide_ok is None:
        project.guide_ok = set()
    project.guide_ok.add(finding.ident)
    if memory is not None:
        memory.accept(finding)
        memory.save()
