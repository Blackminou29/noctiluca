# -*- coding: utf-8 -*-
"""Relever ce qui accroche dans un morceau — avec ses preuves.

Chaque détecteur regarde une chose : la gamme réglée, les notes hors du
ton, deux versions d'un même degré qui sonnent ensemble, la basse contre
l'accord, les notes effleurées, les doubles déclenchements, la grille, la
couture de la boucle, le registre, la durée des sections. Aucun ne dit
« faute » : il rend un :class:`Finding` avec ce qui plaide l'erreur, ce qui
plaide le choix, et le verdict que leur balance donne (:mod:`.verdict`).

Trois règles tiennent tout le module :

* **l'unité est la décision, pas la note** — seize notes d'un ostinato
  font un constat, pas seize (:meth:`.reading.Reading.decisions`) ;
* **un procédé reconnu est dit, pas tu** — une figure transposée, une note
  de passage, une note d'approche, un clip joué à la main donnent un
  constat « voulu » qui nomme le procédé : le guide dit pourquoi il ne
  corrige pas ce qu'un contrôle naïf aurait pris pour une faute ;
* **rien n'est relevé deux fois** — une note effleurée n'est pas aussi
  « hors de la grille ».

Les seuils sont réglés pour que le guide se taise sur de la musique juste
(les morceaux que l'application compose dans ses vingt-deux genres) et
retrouve les erreurs qu'on y glisse : ``tests/test_guide.py``.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field

from ...i18n import N_, plural, tr
from .. import theory
from ..accomp import STEPS_PER_BAR
from .reading import (Reading, ident, off_grid, pitched_clips,
                      section_chords)
from .verdict import (ERROR, LISTEN, MEANT, SETTING, VERDICTS, Evidence,
                      judge)

__all__ = ["Finding", "find", "facts", "KINDS"]

#: Les genres de constat, et l'étape du studio où chacun se montre
#: (1 : Développer, 2 : Structurer, 3 : Mixer, 4 : Masteriser). Ceux du
#: mixage et du mastering viennent des mesures, pas des notes
#: (:mod:`.mixing`).
KINDS: dict[str, int] = {
    "gamme": 1, "hors_ton": 1, "degre_double": 1, "basse_accord": 1,
    "effleurement": 1, "double": 1, "hors_grille": 1, "jeu": 1,
    "couture": 1, "registre": 1, "structure": 2,
    "mix_niveaux": 3, "mix_place": 3, "mix_grave": 3, "mix_espace": 3,
    "mix_marge": 3, "master_sortie": 4, "master_grave": 4,
    "master_couleur": 4, "master_dynamique": 4, "master_largeur": 4,
    "master_niveau": 4, "master_cretes": 4,
}

#: Une note « effleurée » dure au plus tant de millisecondes et tant de pas ;
#: deux attaques de la même note à moins de tant de millisecondes sont un
#: double déclenchement.
_BRUSH_MS = 50.0
_BRUSH_STEPS = 0.3
_DOUBLE_MS = 45.0
#: Part des notes hors grille à partir de laquelle un clip est « joué à la
#: main », et en deçà de laquelle une note hors grille est une exception.
_PLAYED = 0.3
_STRAY = 0.1
#: À partir de tant de notes très brèves dans un clip, c'est une manière de
#: jouer — des notes d'ornement —, plus des pads effleurés. Mesuré sur de la
#: musique publiée (Lakh MIDI, 268 boucles) : elles y viennent par grappes
#: de huit ou dix dans un même clip.
_ORNAMENTS = 4
#: Un morceau « sort souvent du ton » quand ses notes hors du ton font au
#: moins tant de constats, de tant de hauteurs : c'est alors un langage, et
#: plus aucune n'est une « erreur probable ». Même mesure : une boucle de
#: musique publiée sur deux portait une erreur probable, presque toujours
#: une note hors du ton parmi d'autres.
_LANGUAGE_FINDINGS = 4
_LANGUAGE_PITCHES = 3
#: Une même note hors du ton relevée à tant d'endroits du morceau est une
#: couleur — « Fa dièse hors du ton », onze fois dans une boucle publiée,
#: chaque fois « seule ».
_COLOUR_FINDINGS = 3
#: Écarts de hauteur qui frottent : seconde mineure, septième majeure,
#: neuvième mineure.
_RUBS = (1, 11, 13)
#: Pas d'une figure rythmique régulière : croches pointées, noires… et la
#: même place d'une mesure à l'autre.
_LATTICES = (1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0, 12.0, 16.0, 32.0)
#: Hauteur médiane au-dessus de laquelle une basse « joue haut » (do3).
_BASS_TOP = 60


@dataclass
class Finding:
    """Un constat du guide."""

    ident: str
    kind: str
    verdict: str
    confidence: float
    title: str
    text: str
    #: Ce qui plaide l'erreur, et ce qui plaide le choix — en clair.
    doubts: list[str] = field(default_factory=list)
    excuses: list[str] = field(default_factory=list)
    #: Le nom du procédé, quand c'en est un.
    technique: str = ""
    uid: int | None = None
    clip: str = ""
    #: Les notes à cercler : ``(hauteur, début)`` — ``(rangée, début)``
    #: pour une batterie.
    notes: list[tuple] = field(default_factory=list)
    #: L'autre piste en cause, à montrer en fantôme.
    other: int | None = None
    #: 1 : Développer ; 2 : Structurer ; 3 : Mixer ; 4 : Masteriser.
    stage: int = 1
    #: Les corrections proposées (:mod:`.fixes`).
    fixes: list = field(default_factory=list)
    #: Ce dont les corrections ont besoin (ton à régler, note visée…).
    data: dict = field(default_factory=dict)

    @property
    def reasons(self) -> list[str]:
        """Toutes les preuves, celles de l'erreur d'abord."""
        return list(self.doubts) + list(self.excuses)


# --------------------------------------------------------------------------- #
# Dire
# --------------------------------------------------------------------------- #

def _note(pitch: int) -> str:
    return theory.note_to_name(int(pitch), with_octave=False)


def key_name(root: int, scale: str) -> str:
    """« Fa mineur », « F minor »."""
    return "%s %s" % (_note(root), tr(scale))


def facts(project, reading: Reading) -> list[str]:
    """Ce que le guide a lu, en quelques mots — ce que l'écran pose en tête
    du guide : le ton **entendu**, le tempo, le jeu (calé, ou joué à la
    main), et combien de pistes jouent."""
    playing = sum(1 for track in project.tracks if track.clips)
    by_hand = any(share >= _PLAYED for share in reading.played.values())
    return [tr("ton %s") % key_name(reading.key.root, reading.key.scale),
            tr("%d BPM") % round(float(project.style.tempo())),
            tr("joué à la main") if by_hand else tr("jeu calé"),
            plural(playing, N_("%d piste"), N_("%d pistes")) % playing]


def _interval(semitones: int) -> str:
    """« d'un ton », « de 3 demi-tons » : de combien une figure est
    déplacée."""
    size = abs(int(semitones))
    if size == 1:
        return tr("d'un demi-ton")
    if size == 2:
        return tr("d'un ton")
    if size == 12:
        return tr("d'une octave")
    return tr("de %d demi-tons") % size


def _span(semitones: int) -> str:
    """« un ton », « 3 demi-tons »."""
    size = abs(int(semitones))
    if size == 1:
        return tr("un demi-ton")
    if size == 2:
        return tr("un ton")
    if size == 12:
        return tr("une octave")
    return tr("%d demi-tons") % size


def _place(start: float) -> str:
    """« mesure 2, temps 3 »."""
    bar = int(float(start) // STEPS_PER_BAR) + 1
    beat = (float(start) % STEPS_PER_BAR) / 4.0 + 1.0
    text = ("%d" % beat) if abs(beat - round(beat)) < 0.01 \
        else ("%.2f" % beat).rstrip("0").rstrip(".")
    return tr("mesure %d, temps %s") % (bar, text)


def _label(project, uid: int) -> str:
    from .. import atelier

    track = project.track(uid)
    return atelier.track_label(track) if track is not None else "?"


def _ident(kind: str, uid, clip: str, *parts) -> str:
    """Un nom stable : le genre, la piste, le clip et les hauteurs en
    cause — il survit à une retouche ailleurs dans le morceau."""
    text = "|".join([kind, str(uid), clip] + [str(p) for p in parts])
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def _make(kind: str, evidence: Evidence, habit: float, **fields) -> Finding:
    verdict, confidence = judge(evidence, habit)
    return Finding(kind=kind, verdict=verdict, confidence=confidence,
                   doubts=[r for w, r in evidence.doubts if r],
                   excuses=[r for w, r in evidence.excuses if r],
                   stage=KINDS.get(kind, 1), **fields)


# --------------------------------------------------------------------------- #
# Ce qui sonne ensemble
# --------------------------------------------------------------------------- #

def _partners(project) -> dict[tuple[int, str], list]:
    """Pour chaque clip, les clips des autres pistes qu'une section fait
    sonner avec lui : ``(piste, clip)``."""
    out: dict[tuple[int, str], list] = {}
    for section in project.sections:
        playing = []
        for track in project.tracks:
            clip = track.clip(section.cells.get(track.uid) or "")
            if clip is not None and not track.is_drums \
                    and clip.pattern is None and clip.events:
                playing.append((track, clip))
        for track, clip in playing:
            mine = out.setdefault((track.uid, clip.key), [])
            for other in playing:
                if other[0].uid != track.uid and other not in mine:
                    mine.append(other)
    return out


def _overlap(a_start: float, a_len: float, a_loop: int, b_start: float,
             b_len: float, b_loop: int) -> float:
    """Le plus long recouvrement, en pas, de deux notes de deux clips qui
    bouclent chacun sur sa longueur."""
    horizon = min(a_loop * b_loop // math.gcd(a_loop, b_loop),
                  64 * STEPS_PER_BAR)
    best = 0.0
    for a in range(0, horizon, a_loop):
        low, high = a_start + a, a_start + a + a_len
        first = int((low - b_start - b_len) // b_loop)
        for turn in range(first, first + 3):
            start = b_start + turn * b_loop
            best = max(best, min(high, start + b_len) - max(low, start))
    return best


def _rubs(event, clip, partners: list) -> list[tuple]:
    """Les notes des autres pistes qui frottent contre ``event`` :
    ``(piste, clip, note)``, à un demi-ton, en même temps."""
    out = []
    for track, other in partners:
        for note in other.events:
            if abs(int(note.note) - int(event.note)) not in _RUBS:
                continue
            if _overlap(float(event.start), max(0.25, float(event.length)),
                        max(1, int(clip.steps)), float(note.start),
                        max(0.25, float(note.length)),
                        max(1, int(other.steps))) >= 0.25:
                out.append((track, other, note))
    return out


# --------------------------------------------------------------------------- #
# La gamme
# --------------------------------------------------------------------------- #

def _key_finding(project, reading: Reading, habit) -> list[Finding]:
    """La gamme réglée n'est pas le ton entendu : un réglage."""
    if reading.declared_fits:
        return []
    key = reading.key
    declared = frozenset((reading.declared[0] + i) % 12
                         for i in theory.SCALES.get(reading.declared[1], ()))
    if key.classes == declared:
        return []                   # même gamme : ses écarts sont des notes
    outside_declared = outside_heard = total = 0
    for _track, clip in pitched_clips(project):
        for event in clip.events:
            total += 1
            outside_declared += int(event.note) % 12 not in declared
            outside_heard += int(event.note) % 12 not in key.classes
    if not total or outside_heard * 4 > outside_declared \
            or outside_heard > 0.1 * total:
        return []                   # le ton entendu n'explique pas mieux
    mine = key_name(*reading.declared)
    heard = key_name(key.root, key.scale)
    excuses = [plural(outside_declared, N_("%d note sort de %s ; %s"),
                      N_("%d notes sortent de %s ; %s")) % (
        outside_declared, mine,
        tr("aucune ne sort de %s") % heard if not outside_heard
        else plural(outside_heard, N_("%d seulement sort de %s"),
                    N_("%d seulement sortent de %s")) % (outside_heard,
                                                         heard))]
    if reading.declared == (0, "majeur"):
        excuses.append(tr("%s est la gamme d'usine : elle n'a sans doute "
                          "jamais été réglée") % mine)
    return [Finding(
        ident=_ident("gamme", None, "", key.root, key.scale),
        kind="gamme", verdict=SETTING,
        confidence=max(0.5, float(key.confidence)),
        title=tr("La gamme réglée n'est pas celle du morceau"),
        text=tr("Le Deluge est réglé sur %s ; le morceau, lui, est en %s. "
                "Rien n'est faux dans la musique : c'est un réglage à "
                "faire, pour que la machine propose les bonnes notes.")
        % (mine, heard),
        excuses=excuses, stage=1,
        data={"root": int(key.root), "scale": key.scale})]


# --------------------------------------------------------------------------- #
# Les notes hors du ton
# --------------------------------------------------------------------------- #

def _strength(start: float) -> int:
    """Le poids d'un instant dans la mesure : 4 au premier temps, 3 à la
    demi-mesure, 2 sur un temps, 1 sur une croche, 0 ailleurs."""
    if abs(start - round(start)) > 0.05:
        return 0
    step = int(round(start))
    for size, weight in ((16, 4), (8, 3), (4, 2), (2, 1)):
        if step % size == 0:
            return weight
    return 0


def _line(clip) -> list:
    return sorted(clip.events, key=lambda e: (float(e.start), int(e.note)))


def _around(event, line: list, steps: int):
    """``(précédente, suivante, instant de la suivante)`` dans la ligne du
    clip — la suivante de la dernière note est la première : le clip
    boucle."""
    before = [e for e in line if float(e.start) < float(event.start) - 0.01]
    after = [e for e in line if float(e.start) > float(event.start) + 0.01]
    previous = max(before, key=lambda e: (float(e.start), -abs(
        int(e.note) - int(event.note)))) if before else None
    if after:
        following = min(after, key=lambda e: (float(e.start), abs(
            int(e.note) - int(event.note))))
        return previous, following, float(following.start)
    if line and line[0] is not event:
        return previous, line[0], float(line[0].start) + steps
    return previous, None, 0.0


def _procedure(event, clip, key_classes) -> tuple[str, str] | None:
    """Le procédé qui explique une note hors du ton, ``(nom, phrase)`` :
    note de passage, broderie, note d'approche."""
    line = _line(clip)
    previous, following, when = _around(event, line, int(clip.steps))
    if following is None:
        return None
    pitch = int(event.note)
    target = int(following.note)
    brief = float(event.length) <= 1.5
    weak = _strength(float(event.start)) < 2
    if previous is not None and brief and weak \
            and int(previous.note) % 12 in key_classes \
            and target % 12 in key_classes:
        origin = int(previous.note)
        if 0 < abs(pitch - origin) <= 2 and 0 < abs(target - pitch) <= 2 \
                and (pitch - origin) * (target - pitch) > 0:
            return tr("note de passage"), tr(
                "%s relie %s à %s, entre deux temps : une note de "
                "passage") % (_note(pitch), _note(origin), _note(target))
        if origin == target and 0 < abs(pitch - origin) <= 2:
            return tr("broderie"), tr(
                "%s quitte %s et y revient aussitôt : une broderie") % (
                _note(pitch), _note(origin))
    # Une note d'approche : elle mène, sur le temps qui suit et plus fort
    # qu'elle, à une note du ton — d'un demi-ton, par-dessus ou par-dessous,
    # ou d'un ton par-dessous (si bémol vers do : la sous-tonique d'une
    # basse qui marche). Elle ne dure pas plus d'un temps. L'octave ne
    # compte pas : une basse redescend souvent d'un saut en reprenant.
    step = (target - pitch) % 12
    step = step - 12 if step == 11 else step
    if (abs(step) == 1 or step == 2) and target % 12 in key_classes \
            and float(event.length) <= 4.5 \
            and when - float(event.start) <= 4.01 \
            and float(event.start) + float(event.length) >= when - 1.0 \
            and _strength(when) > _strength(float(event.start)):
        return tr("note d'approche"), tr(
            "%s mène %s à %s, sur le temps qui suit : une note d'approche, "
            "comme en joue une basse qui marche") % (
            _note(pitch), _interval(step), _note(target))
    return None


def _out_of_key(project, reading: Reading, track, clip, partners: list,
                usage: dict, habit, taken: set) -> list[Finding]:
    classes = reading.key.classes
    # Une note déjà relevée comme effleurée ou doublée ne l'est pas aussi
    # comme fausse : le pad d'à côté est souvent hors du ton.
    stray = [e for e in clip.events if int(e.note) % 12 not in classes
             and ident(e) not in taken]
    if not stray:
        return []
    numbers = reading.classes.get((track.uid, clip.key), {})
    label = _label(project, track.uid)
    heard = key_name(reading.key.root, reading.key.scale)
    groups: dict[tuple, list] = {}
    for event in stray:
        groups.setdefault((numbers.get(ident(event), ident(event)),
                           int(event.note) % 12), []).append(event)

    out: list[Finding] = []
    meant: dict[str, list] = {}         # procédé -> [(notes, phrase)]
    for (_number, pitch_class), events in sorted(
            groups.items(), key=lambda item: float(item[1][0].start)):
        events.sort(key=lambda e: float(e.start))
        names = [ident(e) for e in events]
        # Une figure transposée : le procédé le plus net.
        motif = next((m for m in (reading.motif_of(
            track.uid, clip.key, name, "transposition") for name in names)
            if m is not None), None)
        # Dans un accord, une note seule qui sort du ton n'est pas « une
        # figure » : la mineur joué avec un do dièse copie certes les
        # accords majeurs du morceau, un ton plus haut — cela reste une
        # note à écouter. Une ligne, ou une note qui revient, si.
        chord_tone = len(events) == 1 and any(
            other is not events[0]
            and abs(float(other.start) - float(events[0].start)) < 0.01
            for other in clip.events)
        if motif is not None and not chord_tone:
            technique = tr("figure transposée %s") % _interval(motif.shift)
            meant.setdefault(technique, []).append((events, tr(
                "ce sont les notes d'une figure rejouée %s plus %s") % (
                _span(motif.shift),
                tr("haut") if motif.shift > 0 else tr("bas"))))
            continue
        procedures = [_procedure(e, clip, classes) for e in events]
        if all(p is not None for p in procedures):
            meant.setdefault(procedures[0][0], []).append(
                (events, procedures[0][1]))
            continue

        evidence = Evidence()
        count = len(events)
        rubs = [r for e in events for r in _rubs(e, clip, partners)]
        elsewhere = [u for u in usage.get(pitch_class, ())
                     if u != (track.uid, clip.key)]
        other_tracks = sorted({u[0] for u in elsewhere if u[0] != track.uid})
        if count <= 2:
            evidence.blame(1.0 if count == 1 else 0.5, tr(
                "elle est seule : rien d'autre dans le clip ne la répète")
                if count == 1 else tr("elle ne revient que deux fois"))
            if not elsewhere:
                evidence.blame(0.5, tr("%s ne revient nulle part ailleurs "
                                       "dans le morceau")
                               % _note(pitch_class))
            if any(float(e.length) >= 2.0 for e in events):
                evidence.blame(0.5, tr("elle est tenue : on l'entend"))
            if any(_strength(float(e.start)) >= 2 for e in events):
                evidence.blame(0.5, tr("elle tombe sur un temps"))
        else:
            evidence.excuse(1.5, tr("elle revient %d fois dans un motif : "
                                    "une seule décision, répétée") % count)
        if other_tracks:
            evidence.excuse(1.0, tr("%s la joue aussi") % ", ".join(
                _label(project, uid) for uid in other_tracks))
        if motif is not None:
            evidence.excuse(1.0, tr("l'accord qu'elle forme se retrouve "
                                    "ailleurs dans le clip, %s plus %s") % (
                _span(motif.shift),
                tr("bas") if motif.shift > 0 else tr("haut")))
        other = None
        against = None
        other_clip = None
        if rubs:
            other_track, other_clip, against = rubs[0]
            other = other_track.uid
            evidence.blame(1.0, tr("elle sonne en même temps que %s (%s), à "
                                   "un demi-ton : les deux frottent") % (
                _note(against.note), _label(project, other)))
            # De l'autre côté : une seule décision aussi ?
            theirs = reading.decisions(other, other_clip.key,
                                       int(against.note) % 12)
            if count > 2 and theirs == 1 and len(
                    usage.get(int(against.note) % 12, ())) == 1:
                evidence.excuse(0.0, tr(
                    "de chaque côté, une seule décision : rien d'autre dans "
                    "le morceau ne confirme l'une ou l'autre"))

        kind = "degre_double" if rubs else "hors_ton"
        finding = _make(
            kind, evidence, habit(kind),
            ident=_ident(kind, track.uid, clip.key, pitch_class,
                         other if other is not None else ""),
            title=(tr("%s contre %s") % (_note(pitch_class),
                                         _note(against.note)) if rubs
                   else tr("%s hors du ton") % _note(pitch_class)),
            text=((tr("%s joue %s pendant que %s joue %s : deux versions de "
                      "la même note, à un demi-ton l'une de l'autre.") % (
                label, _note(pitch_class), _label(project, other),
                _note(against.note))) if rubs
                else (tr("%s, %s : %s n'est pas dans %s.") % (
                    label, _place(float(events[0].start)),
                    _note(pitch_class), heard))),
            uid=track.uid, clip=clip.key, notes=names, other=other,
            data={"pitch_class": pitch_class,
                  "against": None if against is None else int(against.note),
                  "other_clip": "" if other_clip is None
                  else other_clip.key})
        if finding.verdict == MEANT:
            finding.technique = tr("note répétée")
        out.append(finding)

    for technique, entries in meant.items():
        events = sorted((e for group, _text in entries for e in group),
                        key=lambda e: float(e.start))
        out.append(Finding(
            ident=_ident("hors_ton", track.uid, clip.key, technique,
                         *sorted({int(e.note) % 12 for e in events})),
            kind="hors_ton", verdict=MEANT, confidence=0.85,
            title=tr("%s : %s") % (label, technique),
            text=plural(
                len(events),
                N_("%s : %d note sort de %s, mais %s. C'est un procédé, pas "
                   "une faute : je ne corrige rien."),
                N_("%s : %d notes sortent de %s, mais %s. C'est un procédé, "
                   "pas une faute : je ne corrige rien.")) % (
                label, len(events), heard, entries[0][1]),
            excuses=[text for _group, text in entries][:3],
            technique=technique, uid=track.uid, clip=clip.key,
            notes=[ident(e) for e in events], stage=1))
    return out


# --------------------------------------------------------------------------- #
# Le jeu : effleurements, doubles déclenchements, grille
# --------------------------------------------------------------------------- #

def _step_ms(project) -> float:
    return 60000.0 / max(20.0, float(project.style.tempo())) / 4.0


def _on_lattice(event, line: list) -> bool:
    """La note tombe-t-elle dans une figure rythmique régulière que
    d'autres notes jouent : deux voisines au moins, au même écart ?"""
    start = float(event.start)
    starts = [float(e.start) for e in line if e is not event]

    def near(when: float) -> bool:
        return any(abs(s - when) <= 0.06 for s in starts)

    return any((near(start - d) and near(start + d))
               or (near(start + d) and near(start + 2 * d))
               or (near(start - d) and near(start - 2 * d))
               for d in _LATTICES)


def _brushes(project, track, clip, habit, taken: set) -> list[Finding]:
    """Une note très brève, collée à une voisine : un pad effleuré."""
    line = _line(clip)
    if len(line) < 4:
        return []
    step_ms = _step_ms(project)
    lengths = sorted(float(e.length) for e in line)
    median = lengths[len(lengths) // 2]
    out = []
    for event in line:
        length = float(event.length)
        if length > _BRUSH_STEPS or length * step_ms > _BRUSH_MS \
                or length > 0.34 * median:
            continue
        glued = next((e for e in line if e is not event
                      and abs(float(e.start) - float(event.start)) <= 0.5
                      and 0 < abs(int(e.note) - int(event.note)) <= 2
                      and float(e.length) >= 3 * length), None)
        evidence = Evidence()
        evidence.blame(1.0, tr("elle ne dure que %d ms, bien moins que les "
                               "autres notes du clip") % round(length
                                                               * step_ms))
        if glued is not None:
            evidence.blame(1.5, tr("elle est collée à %s, la note d'à côté")
                           % _note(glued.note))
        elif _on_lattice(event, line):
            evidence.excuse(2.5, tr("elle tombe dans une figure rythmique "
                                    "que d'autres notes jouent"))
        finding = _make(
            "effleurement", evidence, habit("effleurement"),
            ident=_ident("effleurement", track.uid, clip.key,
                         int(event.note), round(float(event.start), 2)),
            title=tr("Une note effleurée ?"),
            text=tr("%s, %s : %s ne dure que %d ms.") % (
                _label(project, track.uid), _place(float(event.start)),
                _note(event.note), round(length * step_ms)),
            uid=track.uid, clip=clip.key, notes=[ident(event)])
        taken.add(ident(event))
        if finding.verdict != MEANT:
            out.append(finding)
    if len(out) >= _ORNAMENTS:
        # Une manière de jouer : dite une fois, et rien à corriger.
        names = sorted({name for finding in out for name in finding.notes},
                       key=lambda name: name[1])
        label = _label(project, track.uid)
        return [Finding(
            ident=_ident("effleurement", track.uid, clip.key, "ornements"),
            kind="effleurement", verdict=MEANT, confidence=0.8,
            title=tr("%s : des notes d'ornement") % label,
            text=tr("%s : %d notes très brèves dans le clip. À ce nombre, "
                    "c'est une manière de jouer, pas des pads effleurés : je "
                    "ne corrige rien.") % (label, len(names)),
            excuses=[tr("le clip en compte %d : une seule décision, "
                        "répétée") % len(names)],
            technique=tr("notes d'ornement"), uid=track.uid, clip=clip.key,
            notes=names, stage=1)]
    return out


def _double_evidence(gap: float, count: int) -> Evidence:
    """Un double déclenchement : seul dans le clip, une erreur probable ;
    deux fois, un rebond ou un effet — à écouter ; trois fois et plus, un
    roulement."""
    evidence = Evidence()
    evidence.blame(2.0, tr("les deux attaques sont à %d ms l'une de l'autre")
                   % round(gap))
    if count >= 3:
        evidence.excuse(3.0, tr("le clip en compte %d : un effet de "
                                "roulement") % count)
    elif count == 2:
        evidence.excuse(0.5, tr("cela arrive deux fois dans le clip : "
                                "peut-être un effet"))
    else:
        evidence.blame(0.5, tr("cela n'arrive qu'ici dans le clip"))
    return evidence


def _doubles(project, track, clip, habit, taken: set) -> list[Finding]:
    """La même note deux fois en quelques millisecondes."""
    step_ms = _step_ms(project)
    by_pitch: dict[int, list] = {}
    for event in clip.events:
        by_pitch.setdefault(int(event.note), []).append(event)
    pairs = []
    for group in by_pitch.values():
        group.sort(key=lambda e: float(e.start))
        for first, second in zip(group, group[1:]):
            gap = (float(second.start) - float(first.start)) * step_ms
            if 0 < gap <= _DOUBLE_MS:
                pairs.append((first, second, gap))
    out = []
    for first, second, gap in pairs:
        taken.add(ident(second))
        evidence = _double_evidence(gap, len(pairs))
        finding = _make(
            "double", evidence, habit("double"),
            ident=_ident("double", track.uid, clip.key, int(second.note),
                         round(float(first.start), 1)),
            title=tr("Un double déclenchement ?"),
            text=tr("%s, %s : %s est joué deux fois à %d ms d'écart.") % (
                _label(project, track.uid), _place(float(first.start)),
                _note(second.note), round(gap)),
            uid=track.uid, clip=clip.key, notes=[ident(second)])
        if finding.verdict != MEANT:
            out.append(finding)
    return out


def _grid(project, track, clip, habit, taken: set) -> list[Finding]:
    """Une note seule hors de la grille dans un clip calé ; ou, pour un
    clip joué à la main, le dire une fois."""
    count = len(clip.events)
    if count < 4:
        return []
    loose = [e for e in clip.events if off_grid(e.start)]
    share = len(loose) / float(count)
    label = _label(project, track.uid)
    if share >= _PLAYED:
        return [Finding(
            ident=_ident("jeu", track.uid, clip.key),
            kind="jeu", verdict=MEANT, confidence=min(1.0, 0.5 + share / 2),
            title=tr("%s : joué à la main") % label,
            text=tr("%s : %d %% des notes tombent entre les pas. C'est ce "
                    "qui le fait vivre : je ne propose pas de le caler.")
            % (label, round(share * 100)),
            excuses=[tr("le clip entier est joué, pas une note isolée")],
            technique=tr("rythme joué à la main"), uid=track.uid,
            clip=clip.key, stage=1)]
    out = []
    if count >= 8 and len(loose) <= max(1, int(_STRAY * count)):
        for event in loose:
            if ident(event) in taken:
                continue
            drift = float(event.start) - round(float(event.start))
            evidence = Evidence()
            evidence.blame(1.5, tr("le reste du clip est calé sur la "
                                   "grille"))
            if len(loose) == 1:
                evidence.blame(0.5, tr("c'est la seule note du clip dans ce "
                                       "cas"))
            out.append(_make(
                "hors_grille", evidence, habit("hors_grille"),
                ident=_ident("hors_grille", track.uid, clip.key,
                             int(event.note), int(round(float(event.start)))),
                title=tr("Une note a glissé hors de la grille"),
                text=tr("%s, %s : %s tombe %s de pas %s la grille.") % (
                    label, _place(round(float(event.start))),
                    _note(event.note), ("%.2f" % abs(drift)).rstrip("0"),
                    tr("après") if drift > 0 else tr("avant")),
                uid=track.uid, clip=clip.key, notes=[ident(event)],
                data={"start": float(round(float(event.start)))}))
    return out


def _kit_doubles(project, track, clip, habit) -> list[Finding]:
    """Deux coups d'une même rangée de batterie en quelques millisecondes."""
    step_ms = _step_ms(project)
    pairs = []
    for name, hits in clip.pattern.tracks.items():
        ordered = sorted(hits, key=lambda s: float(s.pos))
        for first, second in zip(ordered, ordered[1:]):
            gap = (float(second.pos) - float(first.pos)) * step_ms
            if 0 < gap <= _DOUBLE_MS:
                pairs.append((name, first, second, gap))
    if not pairs or len(pairs) >= 3:
        return []                   # un roulement : voulu, et rien à dire
    out = []
    for name, first, second, gap in pairs:
        evidence = _double_evidence(gap, len(pairs))
        out.append(_make(
            "double", evidence, habit("double"),
            ident=_ident("double", track.uid, clip.key, name,
                         round(float(first.pos), 1)),
            title=tr("Un double déclenchement ?"),
            text=tr("%s, %s : %s est joué deux fois à %d ms d'écart.") % (
                _label(project, track.uid), _place(float(first.pos)),
                tr(name), round(gap)),
            uid=track.uid, clip=clip.key,
            notes=[(name, round(float(second.pos), 3))]))
    return out


# --------------------------------------------------------------------------- #
# La boucle, la basse, le registre, la structure
# --------------------------------------------------------------------------- #

def _drifts(clip) -> float:
    """La boucle d'un clip du Deluge, en pas, quand elle **se décale**
    contre la mesure ; 0 sinon. Huit pas tiennent deux fois dans seize :
    rien ne se décale. Cinq, non."""
    loop = float(getattr(clip, "loop", 0.0) or 0.0)
    if loop <= 0:
        return 0.0
    turns = STEPS_PER_BAR / loop
    return 0.0 if abs(turns - round(turns)) < 1e-6 else loop


def _seam(project, track, clip, habit) -> list[Finding]:
    """Un clip du Deluge dont la boucle se décale contre la mesure."""
    loop = _drifts(clip)
    if loop <= 0:
        return []
    evidence = Evidence()
    evidence.blame(1.0, tr("%s pas ne font pas une mesure entière (16)")
                   % ("%g" % loop))
    return [_make(
        "couture", evidence, habit("couture"),
        ident=_ident("couture", track.uid, clip.key),
        title=tr("Une boucle de %s pas") % ("%g" % loop),
        text=tr("%s : la boucle dure %s pas. Contre les autres pistes, elle "
                "se décale à chaque tour — un effet (une polymétrie), ou un "
                "clip trop court ?") % (_label(project, track.uid),
                                        "%g" % loop),
        uid=track.uid, clip=clip.key, data={"loop": loop})]


def _rooted(bass: int, classes) -> bool:
    """La basse et l'accord forment-ils un accord dont la basse est la
    fondamentale — septième, neuvième, onzième… (``theory.CHORDS``) ?"""
    intervals = {(c - int(bass)) % 12 for c in classes} | {0}
    return any(intervals <= {i % 12 for i in chord}
               for chord in theory.CHORDS.values())


def _bass_chords(project, reading: Reading, habit) -> list[Finding]:
    """La basse qui frotte contre l'accord au premier temps d'une mesure."""
    out: list[Finding] = []
    seen: set[tuple] = set()
    for section in project.sections:
        # L'accord sans la basse, et seulement là où une piste le **plaque**
        # : celui qu'on devine sous un arpège ou une mélodie n'est pas
        # assez net pour reprendre la basse (un arpège ré fa la si bémol se
        # lisait si bémol majeur 7, et toute la basse en sortait).
        harmony = {t.uid for t in project.tracks
                   if reading.roles.get(t.uid) == "Accords"
                   and section.cells.get(t.uid)}
        if not harmony:
            continue
        chords = section_chords(project, section, reading.roles, harmony)
        for track in project.tracks:
            if reading.roles.get(track.uid) != "Basse":
                continue
            clip = track.clip(section.cells.get(track.uid) or "")
            if clip is None or clip.pattern is not None or not clip.events:
                continue
            steps = max(1, int(clip.steps))
            firsts: list = []           # la basse au début de chaque mesure
            for bar in range(len(chords)):
                at = (bar * STEPS_PER_BAR) % steps
                attack = [e for e in clip.events
                          if at <= float(e.start) < at + 0.5]
                firsts.append(min(attack, key=lambda e: int(e.note))
                              if attack else None)
            for bar, chord in enumerate(chords):
                note = firsts[bar]
                if note is None or chord is None or chord.clarity < 0.85 \
                        or len(chord.classes) < 3:
                    continue
                pitch_class = int(note.note) % 12
                if pitch_class in chord.classes \
                        or pitch_class not in reading.key.classes:
                    continue        # hors du ton : l'affaire d'un autre
                # Seule une basse qui **frotte** se relève : à un demi-ton
                # d'une note de l'accord, et sans en être la fondamentale
                # — une nappe omet souvent la sienne, que la basse joue
                # (do mi sol si sur un la : la mineur 9).
                rubbed = next((c for c in sorted(chord.classes)
                               if (c - pitch_class) % 12 in (1, 11)), None)
                if rubbed is None or _rooted(pitch_class, chord.classes):
                    continue
                name = (track.uid, clip.key, ident(note))
                if name in seen:
                    continue
                before = firsts[bar - 1] if bar else None
                after = firsts[bar + 1] if bar + 1 < len(firsts) else None
                # Une pédale : la basse tenait déjà cette note.
                if before is not None and int(before.note) == int(note.note):
                    continue
                # Une basse qui marche : par degrés, d'une mesure à l'autre.
                if before is not None and after is not None \
                        and 0 < abs(int(note.note) - int(before.note)) <= 2 \
                        and 0 < abs(int(after.note) - int(note.note)) <= 2:
                    continue
                seen.add(name)
                symbol = theory.chord_symbol(chord.root, chord.quality)
                evidence = Evidence()
                evidence.blame(1.0, tr("l'accord est net : %s") % symbol)
                evidence.blame(0.5, tr("%s est à un demi-ton de %s, que "
                                       "tient l'accord") % (
                    _note(pitch_class), _note(rubbed)))
                out.append(_make(
                    "basse_accord", evidence, habit("basse_accord"),
                    ident=_ident("basse_accord", track.uid, clip.key,
                                 pitch_class, chord.root, chord.quality),
                    title=tr("La basse sort de l'accord"),
                    text=tr("%s, %s : l'accord est %s, et la basse attaque "
                            "sur %s, qui n'en fait pas partie.") % (
                        _label(project, track.uid),
                        _place(float(note.start)), symbol,
                        _note(pitch_class)),
                    uid=track.uid, clip=clip.key, notes=[ident(note)],
                    data={"chord": (int(chord.root), chord.quality)}))
    return out


def _register(project, reading: Reading, habit) -> list[Finding]:
    """Une basse qui joue au-dessus du médium."""
    out = []
    for track in project.tracks:
        if reading.roles.get(track.uid) != "Basse" or track.is_drums:
            continue
        pitches = sorted(int(e.note) for clip in track.clips
                         if clip.pattern is None for e in clip.events)
        if len(pitches) < 2 or pitches[len(pitches) // 2] < _BASS_TOP:
            continue
        evidence = Evidence()
        evidence.blame(1.0, tr("ses notes tournent autour de %s")
                       % theory.note_to_name(pitches[len(pitches) // 2]))
        out.append(_make(
            "registre", evidence, habit("registre"),
            ident=_ident("registre", track.uid, ""),
            title=tr("La basse joue haut"),
            text=tr("%s : une basse porte le morceau une ou deux octaves "
                    "plus bas. Ici, elle se mêle aux autres pistes.")
            % _label(project, track.uid),
            uid=track.uid, clip=track.clips[0].key if track.clips else ""))
    return out


def _structure(project, habit) -> list[Finding]:
    """Une section d'un nombre impair de mesures."""
    out = []
    for index, section in enumerate(project.sections):
        bars = int(section.bars)
        if bars < 3 or bars % 2 == 0:
            continue
        # Une durée qui vient d'une boucle déroulée : c'est la boucle qu'on
        # relève (:func:`_seam`), pas deux fois la même chose.
        if any(_drifts(clip) for track in project.tracks
               for clip in [track.clip(section.cells.get(track.uid) or "")]
               if clip is not None):
            continue
        evidence = Evidence()
        evidence.blame(1.0, tr("%d n'est ni 4, ni 8, ni 16") % bars)
        out.append(_make(
            "structure", evidence, habit("structure"),
            ident=_ident("structure", index, "", bars),
            title=tr("Une section de %d mesures") % bars,
            text=tr("« %s » dure %d mesures. La plupart des morceaux "
                    "avancent par 4, 8 ou 16 : une mesure de plus ou de "
                    "moins se remarque — si c'est voulu, c'est un effet.")
            % (tr(section.name), bars),
            data={"section": index}))
    return out


# --------------------------------------------------------------------------- #
# Tout relever
# --------------------------------------------------------------------------- #

def _language(findings: list[Finding]) -> None:
    """Dans un morceau qui sort souvent du ton, une note hors du ton n'est
    plus une « erreur probable » : elle reste à écouter, et le dit.

    La note seule d'un morceau sage — l'erreur d'un débutant — n'est pas
    concernée : il faut :data:`_LANGUAGE_FINDINGS` constats, de
    :data:`_LANGUAGE_PITCHES` hauteurs — ou la même note relevée à
    :data:`_COLOUR_FINDINGS` endroits."""
    loose = [f for f in findings if f.kind in ("hors_ton", "degre_double")
             and f.verdict in (ERROR, LISTEN)]
    places: dict = {}
    for finding in loose:
        places.setdefault(finding.data.get("pitch_class"), []).append(finding)

    def soften(finding: Finding, reason: str) -> None:
        finding.excuses.append(reason)
        if finding.verdict == ERROR:
            finding.verdict = LISTEN
            finding.confidence = min(finding.confidence, 0.6)

    if len(loose) >= _LANGUAGE_FINDINGS and len(places) >= _LANGUAGE_PITCHES:
        reason = tr("le morceau sort du ton à %d endroits, de %d hauteurs : "
                    "c'est peut-être son langage") % (len(loose), len(places))
        for finding in loose:
            soften(finding, reason)
        return
    # La même note, à plusieurs endroits : une couleur du morceau.
    for pitch_class, group in places.items():
        if pitch_class is None or len(group) < _COLOUR_FINDINGS:
            continue
        reason = tr("%s revient à %d endroits du morceau : une couleur, plus "
                    "qu'une fausse note isolée") % (_note(pitch_class),
                                                    len(group))
        for finding in group:
            soften(finding, reason)


def find(project, reading: Reading, memory=None) -> list[Finding]:
    """Les constats du morceau, les plus pressants d'abord.

    ``memory`` (:class:`.memory.Memory`) rabat la confiance d'un détecteur
    que l'utilisateur a souvent contredit ; les constats qu'il a déclarés
    voulus pour **ce** projet (``project.guide_ok``) ne reviennent pas.
    """
    def habit(kind: str) -> float:
        return float(memory.weight(kind)) if memory is not None else 1.0

    out = _key_finding(project, reading, habit)
    partners = _partners(project)
    usage: dict[int, set] = {}
    for track, clip in pitched_clips(project):
        for event in clip.events:
            usage.setdefault(int(event.note) % 12, set()).add(
                (track.uid, clip.key))
    for track, clip in pitched_clips(project):
        taken: set = set()
        out += _brushes(project, track, clip, habit, taken)
        out += _doubles(project, track, clip, habit, taken)
        out += _grid(project, track, clip, habit, taken)
        out += _out_of_key(project, reading, track, clip,
                           partners.get((track.uid, clip.key), []), usage,
                           habit, taken)
        out += _seam(project, track, clip, habit)
    for track in project.tracks:
        if track.is_drums:
            for clip in track.clips:
                if clip.pattern is not None:
                    out += _kit_doubles(project, track, clip, habit)
    out += _bass_chords(project, reading, habit)
    out += _register(project, reading, habit)
    out += _structure(project, habit)
    # Avant d'écarter ce que l'utilisateur a déclaré voulu : en accepter une
    # ne doit pas refaire des autres des erreurs probables.
    _language(out)

    accepted = set(getattr(project, "guide_ok", None) or ())
    out = [f for f in out if f.ident not in accepted]
    if memory is not None:
        # Un détecteur souvent contredit le dit : c'est pour cela qu'il
        # doute moins.
        for finding in out:
            if finding.verdict in (ERROR, LISTEN) \
                    and memory.weight(finding.kind) < 1.0:
                finding.excuses.append(memory.note(finding.kind))
    out.sort(key=lambda f: (VERDICTS.index(f.verdict), -f.confidence,
                            f.uid if f.uid is not None else -1, f.clip))
    return out
