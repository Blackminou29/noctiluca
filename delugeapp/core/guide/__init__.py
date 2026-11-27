# -*- coding: utf-8 -*-
"""Le guide du studio : il lit le morceau, relève ce qui accroche, juge —
erreur probable, à écouter, voulu, ou simple réglage — et propose la suite.

Le compositeur qu'il accompagne débute : il lui faut quelqu'un qui entende
ce qu'il a fait, qui sache dire « cette note frotte » **et** « celle-ci sort
du ton, mais c'est ta figure, déplacée d'un ton : c'est voulu », et qui ne
confonde pas les deux. Tout repose sur des règles lisibles, sur les motifs
du morceau lui-même et sur ce que l'utilisateur a déjà dit vouloir — pas sur
un modèle en ligne.

::

    reading.py    lire : ton, accords, rôles, motifs, jeu
    findings.py   relever : les détecteurs, chacun avec ses preuves
    verdict.py    juger : erreur probable, à écouter, voulu, réglage
    fixes.py      proposer : les corrections d'un constat, sur une copie
    advice.py     avancer : ce qui manque à l'étape, à écouter aussi
    mixing.py     mixer, masteriser : cinq points, puis trois, mesurés
    memory.py     apprendre : « C'est voulu », ici et d'un morceau à l'autre

:func:`analyse` réunit le tout en un :class:`Bilan`, que l'écran montre.

Paquet sans Qt.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from . import fixes as _fixes
from .advice import STAGES, Advice, advise, stage_status
from .findings import Finding, facts, find, key_name
from .fixes import Fix, apply, listen_span, preview
from .memory import Memory, accept
from .mixing import (MASTER_POINTS, MIX_POINTS, Point, master_points,
                     mix_points, sound_wets)
from .reading import Chord, Key, Motif, Reading, read
from .verdict import ERROR, LISTEN, MEANT, SETTING, VERDICTS

__all__ = ["Key", "Chord", "Motif", "Reading", "read", "Finding", "find",
           "facts", "key_name", "ERROR", "LISTEN", "MEANT", "SETTING",
           "VERDICTS",
           "Fix", "apply", "preview", "listen_span", "Advice", "advise",
           "stage_status", "STAGES", "Memory", "accept", "Bilan", "analyse",
           "Point", "MIX_POINTS", "MASTER_POINTS", "mix_points",
           "master_points", "sound_wets"]


@dataclass
class Bilan:
    """Ce que le guide a à dire d'un morceau, à un instant."""

    reading: Reading
    #: Les constats, les plus pressants d'abord, chacun avec ses
    #: corrections.
    findings: list[Finding] = field(default_factory=list)
    #: Les conseils de l'étape demandée, chacun avec ses propositions.
    advice: list[Advice] = field(default_factory=list)
    #: Où en est chacune des six étapes : ``(une ligne, faite ?)``.
    status: list[tuple[str, bool]] = field(default_factory=list)
    #: Les points de l'étape — les cinq du mixage à l'étape Mixer, les
    #: trois du mastering à l'étape Masteriser, aucun ailleurs. Le constat
    #: d'un point à voir est aussi dans :attr:`findings`.
    points: list[Point] = field(default_factory=list)


def analyse(project, stage: int = 1, memory=None, measure=None, song=None,
            reference=None, drive=None) -> Bilan:
    """Lit le projet, relève, juge, attache à chaque constat ses
    corrections, et dit ce que l'étape ``stage`` (0 à 5, :data:`STAGES`)
    appelle ensuite.

    ``measure`` — ce que :func:`..mixanalysis.measure` a lu de la section
    la plus pleine — et ``song`` — ce que :func:`..mixer.measure_song` a lu
    du morceau entier — font les points du mixage et du mastering
    (:mod:`.mixing`) : ceux de l'étape sont rendus, avec leurs constats ;
    le ruban, lui, dit où en sont les deux à toutes les étapes. Sans
    mesure, les points attendent. ``reference`` et ``drive`` : voir
    :func:`.mixing.master_points`."""
    reading = read(project)
    findings = find(project, reading, memory)
    _fixes.attach(project, reading, findings)
    mix = mix_points(project, reading, measure, memory)
    master = master_points(project, song, reference, memory, drive)
    # Les constats des points portent déjà leurs propositions : ils
    # rejoignent les autres après qu'on a attaché les leurs à ceux-ci.
    points = {3: mix, 4: master}.get(int(stage), [])
    findings = findings + [point.finding for point in points
                           if point.finding is not None]
    return Bilan(reading=reading, findings=findings,
                 advice=advise(project, reading, stage),
                 status=stage_status(project, reading, findings, mix,
                                     master, song),
                 points=list(points))
