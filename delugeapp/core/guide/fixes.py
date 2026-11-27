# -*- coding: utf-8 -*-
"""Proposer les corrections d'un constat — et les faire entendre sans rien
changer.

Chaque constat qui n'est pas « voulu » reçoit une à trois corrections
(:func:`attach`), dont **une** que le guide conseille (``opinion``). Une
correction ne se décrit pas : elle s'écoute. :func:`preview` l'applique à
une **copie** du projet, que l'écran fait jouer à côté de l'original ;
:func:`apply` la pose sur le projet lui-même — un geste comme un autre, que
[Défaire] rend.

Une correction désigne ses notes par leur piste, leur clip, leur hauteur et
leur début : elle s'applique donc à la copie comme à l'original.
"""

from __future__ import annotations

import copy
import dataclasses
from dataclasses import dataclass
from typing import Callable

from ...i18n import tr
from .. import theory
from ..accomp import STEPS_PER_BAR
from .findings import Finding, _label, _note, key_name
from .reading import Reading, ident
from .verdict import MEANT

__all__ = ["Fix", "attach", "preview", "apply", "listen_span"]


@dataclass
class Fix:
    """Une correction d'un constat."""

    key: str
    label: str
    #: Celle que le guide conseille : une seule par constat.
    opinion: bool = False
    #: Ce qu'elle fait à un projet — l'original, ou une copie.
    apply: Callable | None = None
    #: Pourquoi le guide la conseille, en une phrase.
    why: str = ""


# --------------------------------------------------------------------------- #
# Retrouver les notes d'un constat dans un projet
# --------------------------------------------------------------------------- #

def _clip(project, uid, key):
    track = project.track(uid) if uid is not None else None
    return track.clip(key) if track is not None else None


def _events(project, uid, key, names) -> list:
    clip = _clip(project, uid, key)
    if clip is None:
        return []
    wanted = set(names)
    return [e for e in clip.events if ident(e) in wanted]


def _shift(uid, key, names, semitones: int) -> Callable:
    def run(project) -> None:
        for event in _events(project, uid, key, names):
            event.note = max(0, min(127, int(event.note) + int(semitones)))
    return run


def _remove(uid, key, names) -> Callable:
    def run(project) -> None:
        clip = _clip(project, uid, key)
        if clip is not None:
            gone = set(names)
            clip.events = [e for e in clip.events if ident(e) not in gone]
    return run


def _remove_hits(uid, key, names) -> Callable:
    def run(project) -> None:
        clip = _clip(project, uid, key)
        if clip is None or clip.pattern is None:
            return
        for row, position in names:
            hits = clip.pattern.tracks.get(row, [])
            clip.pattern.tracks[row] = [
                h for h in hits if abs(float(h.pos) - float(position)) > 1e-3]
    return run


# --------------------------------------------------------------------------- #
# Les corrections de chaque genre de constat
# --------------------------------------------------------------------------- #

def _for_key(project, reading: Reading, finding: Finding) -> list[Fix]:
    root, scale = int(finding.data["root"]), finding.data["scale"]

    def run(target) -> None:
        # La tonique garde son octave : seule la gamme change, aucune note.
        target.style.root = int(target.style.root) \
            - int(target.style.root) % 12 + root
        target.style.scale = scale

    return [Fix("regler", tr("Régler la gamme sur %s") % key_name(root,
                                                                   scale),
                True, run,
                tr("aucune note ne change : seule la machine saura dans "
                   "quelle gamme vous jouez"))]


def _for_stray(project, reading: Reading, finding: Finding) -> list[Fix]:
    """Une note hors du ton, ou deux versions d'un degré : la ramener dans
    le ton (vers l'accord de la mesure, si l'on peut), ramener l'autre
    piste à elle, ou la retirer."""
    names = list(finding.notes)
    events = _events(project, finding.uid, finding.clip, names)
    if not events:
        return []
    classes = reading.key.classes
    pitch_class = int(events[0].note) % 12
    against = finding.data.get("against")
    fixes: list[Fix] = []
    up, down = (pitch_class + 1) % 12 in classes, \
        (pitch_class - 1) % 12 in classes
    # Vers où ? La note de l'accord de la mesure, sinon celle que joue
    # l'autre piste, sinon la plus proche de la note d'avant.
    chord = _chord_at(project, reading, finding.uid, finding.clip,
                      float(events[0].start))
    prefer = 0
    if chord is not None:
        prefer = next((s for s in (-1, 1)
                       if (pitch_class + s) % 12 in chord.classes), 0)
    if not prefer and against is not None:
        prefer = next((s for s in (-1, 1)
                       if (pitch_class + s) % 12 == int(against) % 12), 0)
    if not prefer:
        prefer = -1 if down else 1
    if not (up if prefer > 0 else down):
        prefer = -prefer
    heard = key_name(reading.key.root, reading.key.scale)
    for step in (prefer, -prefer):
        if not (up if step > 0 else down):
            continue
        target = _note(pitch_class + step)
        fixes.append(Fix(
            "ton" if step == prefer else "ton2",
            tr("Jouer %s") % target, step == prefer,
            _shift(finding.uid, finding.clip, names, step),
            tr("%s est dans %s") % (target, heard) if step == prefer
            else ""))
    if finding.kind == "degre_double" and against is not None \
            and finding.other is not None:
        # L'autre version : c'est l'autre piste qui suit celle-ci.
        other_clip = finding.data.get("other_clip", "")
        theirs = [ident(e) for e in (_clip(
            project, finding.other, other_clip).events
            if _clip(project, finding.other, other_clip) is not None else [])
            if int(e.note) % 12 == int(against) % 12]
        if theirs:
            step = ((pitch_class - int(against)) % 12)
            step = step - 12 if step > 6 else step
            fixes.append(Fix(
                "autre", tr("Jouer %s dans %s aussi") % (
                    _note(pitch_class), _label(project, finding.other)),
                False, _shift(finding.other, other_clip, theirs, step)))
    if len(names) <= 2:
        fixes.append(Fix("retirer", tr("Retirer la note"), False,
                         _remove(finding.uid, finding.clip, names)))
    return fixes


def _chord_at(project, reading: Reading, uid, key, start: float):
    """L'accord que le morceau joue sous une note d'un clip."""
    for section, chords in zip(project.sections, reading.chords):
        if section.cells.get(uid) == key and chords:
            return chords[int(start // STEPS_PER_BAR) % len(chords)]
    return None


def _for_bass(project, reading: Reading, finding: Finding) -> list[Fix]:
    names = list(finding.notes)
    events = _events(project, finding.uid, finding.clip, names)
    chord = finding.data.get("chord")
    if not events or not chord:
        return []
    root, quality = int(chord[0]), chord[1]
    classes = sorted({(root + i) % 12 for i in theory.CHORDS[quality]})
    pitch = int(events[0].note)

    def nearest(pitch_class: int) -> int:
        step = (pitch_class - pitch) % 12
        return step - 12 if step > 6 else step

    fixes = [Fix("fondamentale",
                 tr("Jouer la fondamentale, %s") % _note(root), True,
                 _shift(finding.uid, finding.clip, names, nearest(root)),
                 tr("c'est la note qui porte l'accord"))]
    close = min((c for c in classes if c != root),
                key=lambda c: abs(nearest(c)), default=None)
    if close is not None:
        fixes.append(Fix("voisine", tr("Jouer %s, la note de l'accord la "
                                       "plus proche") % _note(close), False,
                         _shift(finding.uid, finding.clip, names,
                                nearest(close))))
    return fixes


def _for_brush(project, reading: Reading, finding: Finding) -> list[Fix]:
    names = list(finding.notes)
    clip = _clip(project, finding.uid, finding.clip)
    if clip is None:
        return []
    lengths = sorted(float(e.length) for e in clip.events)
    median = lengths[len(lengths) // 2] if lengths else 1.0

    def lengthen(target) -> None:
        for event in _events(target, finding.uid, finding.clip, names):
            event.length = max(float(event.length), median)

    return [Fix("retirer", tr("Retirer la note"), True,
                _remove(finding.uid, finding.clip, names),
                tr("elle est trop brève pour avoir été voulue")),
            Fix("allonger", tr("La tenir comme les autres"), False,
                lengthen)]


def _for_double(project, reading: Reading, finding: Finding) -> list[Fix]:
    names = list(finding.notes)
    clip = _clip(project, finding.uid, finding.clip)
    if clip is None:
        return []
    run = _remove_hits(finding.uid, finding.clip, names) \
        if clip.pattern is not None \
        else _remove(finding.uid, finding.clip, names)
    return [Fix("retirer", tr("Retirer la seconde attaque"), True, run,
                tr("la machine ne joue de toute façon que la première"))]


def _for_grid(project, reading: Reading, finding: Finding) -> list[Fix]:
    names = list(finding.notes)

    def snap(target) -> None:
        for event in _events(target, finding.uid, finding.clip, names):
            event.start = float(round(float(event.start)))

    return [Fix("caler", tr("La caler sur la grille"), True, snap,
                tr("le reste du clip y est"))]


def _for_seam(project, reading: Reading, finding: Finding) -> list[Fix]:
    loop = float(finding.data.get("loop") or 0.0)
    if loop <= 0:
        return []
    # La plus petite boucle ronde qui garde toutes les notes : 8 pas pour
    # 5, deux mesures pour 20.
    size = next(n for n in (4, 8, 16, 32, 64, 128, 256) if n >= loop)

    def run(target) -> None:
        clip = _clip(target, finding.uid, finding.clip)
        if clip is None:
            return
        cell = [e for e in clip.events if float(e.start) < loop - 1e-6]
        bars = max(1, size // STEPS_PER_BAR)
        clip.events = [dataclasses.replace(e, start=float(e.start) + turn)
                       for turn in range(0, bars * STEPS_PER_BAR, size)
                       for e in cell]
        clip.bars = bars
        clip.loop = float(size) if size < STEPS_PER_BAR else 0.0

    return [Fix("arrondir", tr("En faire une boucle de %d pas") % size, True,
                run, tr("elle tombe juste avec les autres pistes, et garde "
                        "toutes ses notes"))]


def _for_register(project, reading: Reading, finding: Finding) -> list[Fix]:
    track = project.track(finding.uid)
    if track is None:
        return []
    pitches = sorted(int(e.note) for clip in track.clips
                     if clip.pattern is None for e in clip.events)
    if not pitches:
        return []
    # Assez d'octaves pour ramener la basse autour du do1 – do2.
    octaves = max(1, (pitches[len(pitches) // 2] - 36) // 12)
    octaves = min(octaves, pitches[0] // 12)

    def run(target) -> None:
        mine = target.track(finding.uid)
        for clip in (mine.clips if mine is not None else ()):
            for event in clip.events:
                event.note = int(event.note) - 12 * octaves

    label = (tr("Descendre la basse d'une octave") if octaves == 1
             else tr("Descendre la basse de %d octaves") % octaves)
    return [Fix("octave", label, True, run,
                tr("elle laisse leur place aux autres pistes"))]


def _for_structure(project, reading: Reading, finding: Finding) -> list[Fix]:
    index = int(finding.data.get("section", -1))
    if not 0 <= index < len(project.sections):
        return []
    bars = int(project.sections[index].bars)
    # 4, 8, 16… le plus proche ; à égalité, le plus long.
    rounded = min((4, 8, 12, 16, 24, 32), key=lambda n: (abs(n - bars), -n))

    def run(target) -> None:
        if 0 <= index < len(target.sections):
            target.sections[index].bars = rounded

    return [Fix("arrondir", tr("Porter la section à %d mesures") % rounded,
                True, run, tr("le morceau avance alors par carrures "
                              "régulières"))]


_BUILDERS = {
    "gamme": _for_key, "hors_ton": _for_stray, "degre_double": _for_stray,
    "basse_accord": _for_bass, "effleurement": _for_brush,
    "double": _for_double, "hors_grille": _for_grid, "couture": _for_seam,
    "registre": _for_register, "structure": _for_structure,
}


# --------------------------------------------------------------------------- #
# Attacher, écouter, garder
# --------------------------------------------------------------------------- #

def attach(project, reading: Reading, findings: list[Finding]) -> None:
    """Donne à chaque constat ses corrections. Un constat « voulu » n'en a
    pas : il n'y a rien à corriger."""
    for finding in findings:
        if finding.verdict == MEANT:
            finding.fixes = []
            continue
        builder = _BUILDERS.get(finding.kind)
        finding.fixes = builder(project, reading, finding) if builder else []


def _fix(item, fix_key: str) -> Fix:
    """La correction ``fix_key`` d'un constat — ou la proposition d'un
    conseil (:class:`.advice.Advice`), qui s'écoute et se garde pareil."""
    for fix in (getattr(item, "fixes", None)
                or getattr(item, "options", None) or ()):
        if fix.key == fix_key:
            return fix
    raise ValueError(tr("correction inconnue : %s") % fix_key)


def apply(project, finding, fix_key: str) -> None:
    """Pose la correction — ou la proposition — sur le projet lui-même."""
    fix = _fix(finding, fix_key)
    if fix.apply is not None:
        fix.apply(project)


def preview(project, finding, fix_key: str):
    """Une copie du projet, corrigée — l'original ne bouge pas."""
    fix = _fix(finding, fix_key)
    twin = copy.deepcopy(project)
    if fix.apply is not None:
        fix.apply(twin)
    return twin


def listen_span(project, finding: Finding) -> tuple[int, int, int]:
    """Où faire entendre un constat : ``(section, première mesure,
    mesures)`` — la section où son clip joue, la mesure de sa première note
    et celle d'avant, quatre mesures au plus. ``(-1, 0, 0)`` sans section."""
    if finding.kind == "structure":
        index = int(finding.data.get("section", 0))
        bars = int(project.sections[index].bars) \
            if 0 <= index < len(project.sections) else 0
        return index, max(0, bars - 4), min(4, bars)
    index = next((i for i, s in enumerate(project.sections)
                  if finding.uid is not None
                  and s.cells.get(finding.uid) == finding.clip), -1)
    if index < 0:
        from .. import atelier

        index = atelier.fullest_section(project)
    if index < 0:
        return -1, 0, 0
    total = max(1, int(project.sections[index].bars))
    starts = [float(start) for _pitch, start in finding.notes
              if isinstance(start, (int, float))]
    first = int(min(starts) // STEPS_PER_BAR) if starts else 0
    last = int(max(starts) // STEPS_PER_BAR) if starts else 0
    clip = _clip(project, finding.uid, finding.clip)
    span = max(1, int(clip.bars)) if clip is not None else total
    first, last = first % span, last % span
    begin = max(0, min(first, last) - 1)
    count = max(2, min(4, max(first, last) - begin + 1))
    count = min(count, total - begin) if total > begin else min(count, total)
    return index, begin, max(1, count)
