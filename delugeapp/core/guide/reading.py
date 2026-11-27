# -*- coding: utf-8 -*-
"""Lire un morceau : son ton, ses accords, ses rôles, ses motifs, son jeu.

C'est la première moitié du guide du studio : avant de relever quoi que ce
soit (:mod:`.findings`), il faut avoir entendu le morceau comme un musicien
l'entend. Quatre lectures, sans jamais supposer que la gamme enregistrée
dans le fichier est la bonne — 40 morceaux de l'utilisateur sur 56 gardent
celle d'usine, do majeur, quoi qu'ils jouent :

* **le ton entendu** — tonique et gamme d'après les notes pondérées par leur
  durée, la basse comptant double ; rendu avec son second choix et sa
  confiance ;
* **les accords**, mesure par mesure, parmi toutes les fondamentales ;
* **les motifs** de chaque clip — une note tenue en ostinato, une période
  qui se répète, une figure transposée, un arpège en miroir. *L'unité
  d'intention est la décision, pas la note* : seize fa dièse d'un ostinato
  sont un seul choix (:meth:`Reading.decisions`), et un contrôle qui compte
  les notes prendrait une habitude pour seize fautes — ou seize fautes pour
  une habitude ;
* **le jeu** — calé sur la grille, ou joué à la main.

Module sans Qt, sans carte : il ne lit que le projet.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .. import theory
from ..accomp import STEPS_PER_BAR

__all__ = ["Key", "Chord", "Motif", "Reading", "read", "CANDIDATES",
           "ident", "pitched_clips", "section_chords", "off_grid",
           "PASSAGE_NOTES"]

#: Les gammes parmi lesquelles le ton s'entend, dans l'ordre où on les
#: préfère à score égal : les plus courantes d'abord. Une gamme de cinq
#: notes ne l'emporte jamais sur celle de sept qui la contient — sauf si
#: c'est elle que le morceau déclare.
CANDIDATES: tuple[str, ...] = (
    "majeur", "mineur", "dorien", "mixolydien", "phrygien", "lydien",
    "mineur harmonique", "pentatonique mineure", "pentatonique majeure")

#: Qualités d'accord essayées sur chaque fondamentale, les plus simples
#: d'abord.
_QUALITIES: tuple[str, ...] = ("maj", "min", "5", "dim", "aug", "sus4",
                               "sus2", "m7", "7", "maj7")

#: Ce qu'une note hors de la gamme coûte, rapporté à ce qu'une note dedans
#: rapporte ; et le poids des indices de tonique devant l'accord des notes.
_OUT_COST = 2.0
_TONIC_WEIGHT = 0.15
#: En deçà de cet écart, la gamme que le morceau déclare l'emporte.
_DECLARED_EDGE = 0.02
#: L'avance d'une gamme choisie (pas celle d'usine) sur toute autre : ce
#: que coûtent, hors du ton, trois à quatre pour cent de ce qu'on entend.
_CHOSEN_EDGE = 0.10

#: Un clip plus fourni se lit par passages : la recherche des motifs compare
#: chaque note à toutes les autres, et un fichier MIDI importé dans un clip
#: — 64 mesures, 2 000 notes — gelait l'écran deux secondes à chaque geste
#: (38 s pour 8 000 notes, mesuré le 25 novembre 2026).
PASSAGE_NOTES = 256

#: Écart, en pas, au-delà duquel une attaque n'est plus sur la grille : celle
#: des triples croches (un demi-pas), ou celle des triolets (un tiers de
#: pas), plus serrée parce qu'elle est plus dense.
_OFF_GRID = 0.05
_OFF_TRIPLET = 0.02


def off_grid(start: float) -> bool:
    """L'attaque tombe-t-elle **entre** les cases — ni sur une double ou
    une triple croche, ni sur un triolet ? La machine cale d'ordinaire ce
    qu'on joue : toutes les notes de la carte de l'utilisateur sont sur la
    grille, à un demi-pas près (mesuré le 25 novembre 2026)."""
    start = float(start)
    return abs(start * 2 - round(start * 2)) / 2.0 > _OFF_GRID \
        and abs(start * 3 - round(start * 3)) / 3.0 > _OFF_TRIPLET


@dataclass
class Key:
    """Le ton entendu."""

    root: int                       # 0 à 11
    scale: str                      # clé de ``theory.SCALES``
    #: 0 à 1 : l'avance sur le meilleur ton qui classerait autrement les
    #: notes jouées. Une gamme majeure et sa relative mineure ne se
    #: disputent pas la confiance ; deux tons qui se disputent une note, si.
    confidence: float = 0.0
    second: tuple[int, str] | None = None

    @property
    def classes(self) -> frozenset[int]:
        """Les douze demi-tons qui sont dans le ton."""
        return frozenset((self.root + i) % 12
                         for i in theory.SCALES.get(self.scale, ()))


@dataclass
class Chord:
    """L'accord d'une mesure."""

    root: int
    quality: str                    # clé de ``theory.CHORDS``
    #: Part de ce qui sonne dans la mesure que l'accord explique.
    clarity: float = 1.0

    @property
    def classes(self) -> frozenset[int]:
        return frozenset((self.root + i) % 12
                         for i in theory.CHORDS.get(self.quality, ()))


@dataclass
class Motif:
    """Un procédé reconnu dans un clip.

    ``kind`` : ``"ostinato"`` (une hauteur répétée à intervalle régulier),
    ``"periode"`` (le clip se répète tous les ``period`` pas),
    ``"transposition"`` (une figure rejouée ``shift`` demi-tons plus loin,
    ``period`` pas plus tard, ``count`` fois) ou ``"miroir"`` (un arpège
    qui redescend par où il est monté).
    """

    kind: str
    period: float = 0.0
    shift: int = 0
    count: int = 1
    #: Les notes du motif, ``(hauteur, début)`` — pour une transposition,
    #: celles de la figure **déplacée** ; ``source`` porte l'original.
    notes: frozenset = frozenset()
    source: frozenset = frozenset()


@dataclass
class Reading:
    """Ce que le guide a lu du morceau."""

    key: Key
    #: La gamme que le morceau déclare, et si toutes ses notes y tiennent.
    declared: tuple[int, str] = (0, "majeur")
    declared_fits: bool = True
    #: Par section, par mesure : l'accord, ou ``None`` quand rien de net.
    chords: list[list[Chord | None]] = field(default_factory=list)
    #: Piste -> « Batterie », « Basse », « Accords », « Arpège », « Mélodie ».
    roles: dict[int, str] = field(default_factory=dict)
    #: (piste, clé du clip) -> ses motifs.
    motifs: dict[tuple[int, str], list[Motif]] = field(default_factory=dict)
    #: (piste, clé du clip) -> part des notes jouées à la main, 0 à 1.
    played: dict[tuple[int, str], float] = field(default_factory=dict)
    #: (piste, clé du clip) -> {note: numéro de sa décision}.
    classes: dict[tuple[int, str], dict[tuple, int]] = field(
        default_factory=dict)

    def decisions(self, uid: int, key: str, pitch_class: int) -> int:
        """Combien de **décisions** ont posé les notes de ce demi-ton dans
        le clip : des notes qu'un motif tient ensemble n'en font qu'une."""
        classes = self.classes.get((uid, key), {})
        return len({number for (pitch, _start), number in classes.items()
                    if pitch % 12 == int(pitch_class) % 12})

    def motif_of(self, uid: int, key: str, note: tuple,
                 kind: str | None = None) -> Motif | None:
        """Le motif (du genre ``kind``, s'il est donné) qui tient la note
        ``(hauteur, début)`` — d'un côté ou de l'autre d'une
        transposition."""
        for motif in self.motifs.get((uid, key), ()):
            if kind is not None and motif.kind != kind:
                continue
            if note in motif.notes or note in motif.source:
                return motif
        return None


def ident(event) -> tuple[int, float]:
    """Ce qui désigne une note dans un clip : sa hauteur et son début."""
    return int(event.note), round(float(event.start), 3)


def pitched_clips(project):
    """``(piste, clip)`` de tout ce qui joue des hauteurs : ni les kits, ni
    les clips sans note."""
    for track in project.tracks:
        if track.is_drums:
            continue
        for clip in track.clips:
            if clip.pattern is None and clip.events:
                yield track, clip


# --------------------------------------------------------------------------- #
# Le ton
# --------------------------------------------------------------------------- #

def _scale_classes(root: int, scale: str) -> frozenset[int]:
    return frozenset((int(root) + i) % 12
                     for i in theory.SCALES.get(scale, ()))


def _heard(project) -> list:
    """Les clips qui comptent pour le ton : ceux que les sections jouent ;
    tous, quand aucune section n'en joue."""
    placed = {(uid, key) for section in project.sections
              for uid, key in section.cells.items() if key}
    clips = [(t, c) for t, c in pitched_clips(project)
             if (t.uid, c.key) in placed]
    return clips or list(pitched_clips(project))


def _weights(clips, roles: dict[int, str]) -> tuple[np.ndarray, np.ndarray]:
    """``(poids de chaque demi-ton, poids à la basse)`` : la durée des
    notes, celles d'une piste de basse comptant double."""
    total, bass = np.zeros(12), np.zeros(12)
    for track, clip in clips:
        low = roles.get(track.uid) == "Basse"
        for event in clip.events:
            weight = max(0.25, float(event.length))
            total[int(event.note) % 12] += weight * (2.0 if low else 1.0)
            if low:
                bass[int(event.note) % 12] += weight
    return total, bass


def _lowest(clips) -> tuple[np.ndarray, int | None]:
    """Sans piste de basse : ce qui sonne le plus grave dans chaque clip
    tient lieu de basse. Rend aussi le demi-ton de la note la plus grave
    du premier temps."""
    bass = np.zeros(12)
    first: tuple[int, int] | None = None
    for _track, clip in clips:
        for bar in range(int(clip.bars)):
            inside = [e for e in clip.events
                      if bar * STEPS_PER_BAR <= e.start
                      < (bar + 1) * STEPS_PER_BAR]
            if inside:
                low = min(inside, key=lambda e: e.note)
                bass[int(low.note) % 12] += max(0.25, float(low.length))
        opening = [e for e in clip.events if float(e.start) < 0.5]
        if opening:
            low = min(int(e.note) for e in opening)
            if first is None or low < first[0]:
                first = (low, low % 12)
    return bass, (first[1] if first is not None else None)


def _key(project, clips, roles: dict[int, str]) -> tuple[Key, bool]:
    declared = (int(project.style.root) % 12, project.style.scale)
    weights, bass = _weights(clips, roles)
    total = float(weights.sum())
    if total <= 0:
        return Key(declared[0], declared[1]), True
    lowest, first = _lowest(clips)
    if bass.sum() <= 0:
        bass = lowest
    share = weights / total
    bass_share = bass / bass.sum() if bass.sum() > 0 else np.zeros(12)

    # Une gamme que quelqu'un a réglée — tout sauf celle d'usine, do majeur
    # — a été juste un jour : la machine la choisit d'après les notes
    # présentes. Il faut plus qu'une note tenue pour en changer.
    chosen = declared[1] in theory.SCALES and declared != (0, "majeur")
    held = _scale_classes(*declared) if chosen else None

    def score(root: int, scale: str) -> float:
        classes = _scale_classes(root, scale)
        inside = float(sum(weights[c] for c in classes))
        fit = (inside - _OUT_COST * (total - inside)) / total
        tonic = (2.0 * share[root] + bass_share[root]
                 + (0.5 if first == root else 0.0)
                 + 0.5 * share[(root + 7) % 12])
        return fit + _TONIC_WEIGHT * tonic \
            + (_CHOSEN_EDGE if classes == held else 0.0)

    ranked = sorted(((score(root, scale), -order, root, scale)
                     for root in range(12)
                     for order, scale in enumerate(CANDIDATES)),
                    reverse=True)
    known = declared[1] in theory.SCALES
    declared_fits = all(weights[c] <= 0 for c in range(12)
                        if c not in _scale_classes(*declared)) \
        if known else True
    best_score, _order, root, scale = ranked[0]
    if known and declared_fits:
        # Rien ne sort de la gamme réglée sur la machine : le ton entendu
        # en est un **mode** — mêmes notes, la tonique qu'on entend —, pas
        # une autre gamme qui supposerait des notes que personne n'a jouées.
        same = _scale_classes(*declared)
        best_score, _order, root, scale = next(
            (entry for entry in ranked
             if _scale_classes(entry[2], entry[3]) == same),
            (score(*declared), 0, declared[0], declared[1]))
    # Elle reste aussi le ton tant que ses notes sont celles qu'on entend :
    # sa tonique a été choisie, on ne la lui dispute pas pour une basse qui
    # commence ailleurs.
    if known and (score(*declared) >= best_score - _DECLARED_EDGE or (
            chosen and _scale_classes(root, scale)
            == _scale_classes(*declared))):
        root, scale = declared
        best_score = score(*declared)
    # Le rival : le meilleur ton qui ne dit pas la même chose **des notes
    # jouées**. Quatre notes tiennent dans bien des gammes — mineur, dorien,
    # phrygien — sans que cela fasse douter du ton.
    sounding = {c for c in range(12) if weights[c] > 0}
    mine = _scale_classes(root, scale) & sounding
    other = next(((s, r, sc) for s, _o, r, sc in ranked
                  if _scale_classes(r, sc) & sounding != mine), None)
    confidence, second = 1.0, None
    if other is not None:
        confidence = max(0.0, min(1.0, (best_score - other[0]) / 0.3))
        second = (other[1], other[2])
    return Key(root, scale, confidence, second), declared_fits


# --------------------------------------------------------------------------- #
# Les accords
# --------------------------------------------------------------------------- #

def _templates() -> tuple[np.ndarray, list[tuple[int, str, int, int]]]:
    """Chaque accord essayé, en une ligne de douze cases : ``(gabarits,
    [(fondamentale, qualité, nombre de notes, rang de la qualité)])``."""
    rows, names = [], []
    for order, quality in enumerate(_QUALITIES):
        intervals = theory.CHORDS[quality]
        for root in range(12):
            row = np.zeros(12)
            for interval in intervals:
                row[(root + interval) % 12] = 1.0
            rows.append(row)
            names.append((root, quality, int(row.sum()), order))
    return np.array(rows), names


_TEMPLATES, _TEMPLATE_NAMES = _templates()
_TEMPLATE_ROOTS = np.array([name[0] for name in _TEMPLATE_NAMES])


def _chord(weights: np.ndarray, lowest: int | None) -> Chord | None:
    total = float(weights.sum())
    if total <= 0 or int((weights > 0.05 * total).sum()) < 2:
        return None
    inside = _TEMPLATES @ weights
    silent = _TEMPLATES @ (weights <= 0).astype(float)
    # À couverture égale, la fondamentale est la note qu'on entend le
    # plus : fa et la bémol font fa mineur, pas ré bémol majeur.
    scores = inside - 0.5 * (total - inside) - 0.02 * silent * total \
        + 0.1 * weights[_TEMPLATE_ROOTS]
    # Les meilleurs, à un cheveu près, se départagent : la fondamentale à
    # la basse, l'accord le plus simple, la qualité la plus courante.
    top = float(scores.max())
    index = max(np.nonzero(scores >= top - 1e-9 * max(1.0, abs(top)))[0]
                .tolist(),
                key=lambda i: (_TEMPLATE_NAMES[i][0] == lowest,
                               -_TEMPLATE_NAMES[i][2],
                               -_TEMPLATE_NAMES[i][3],
                               -_TEMPLATE_NAMES[i][0]))
    root, quality, _size, _order = _TEMPLATE_NAMES[index]
    clarity = float(inside[index]) / total
    return Chord(root, quality, clarity) if clarity >= 0.6 else None


def section_chords(project, section, roles: dict[int, str],
                   only=None) -> list[Chord | None]:
    """L'accord de chaque mesure d'une section, d'après ce qu'y jouent les
    pistes — celles de ``only`` (des ``uid``) si on le donne : pour juger
    la basse, on écoute l'accord **sans elle**."""
    bars = max(1, int(section.bars))
    weights = np.zeros((bars, 12))
    lows: list[int | None] = [None] * bars
    for track in project.tracks:
        key = section.cells.get(track.uid)
        clip = track.clip(key) if key else None
        if clip is None or track.is_drums or clip.pattern is not None \
                or not clip.events:
            continue
        if only is not None and track.uid not in only:
            continue
        factor = 2.0 if roles.get(track.uid) == "Basse" else 1.0
        span = max(1, int(clip.steps))
        for offset in range(0, bars * STEPS_PER_BAR, span):
            for event in clip.events:
                start = float(event.start) + offset
                end = start + max(0.25, float(event.length))
                bar = int(start // STEPS_PER_BAR)
                while bar < bars and bar * STEPS_PER_BAR < end:
                    low, high = bar * STEPS_PER_BAR, (bar + 1) * STEPS_PER_BAR
                    overlap = min(end, high) - max(start, low)
                    if overlap > 0:
                        weights[bar, int(event.note) % 12] += overlap * factor
                        if lows[bar] is None or int(event.note) < lows[bar]:
                            lows[bar] = int(event.note)
                    bar += 1
    return [_chord(weights[bar], None if lows[bar] is None
                   else lows[bar] % 12) for bar in range(bars)]


# --------------------------------------------------------------------------- #
# Les motifs
# --------------------------------------------------------------------------- #

class _Union:
    """Des notes réunies en décisions."""

    def __init__(self, notes) -> None:
        self.parent = {note: note for note in notes}

    def find(self, note):
        root = note
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[note] != root:
            self.parent[note], note = root, self.parent[note]
        return root

    def join(self, a, b) -> None:
        if a in self.parent and b in self.parent:
            self.parent[self.find(a)] = self.find(b)

    def numbers(self) -> dict:
        roots: dict = {}
        return {note: roots.setdefault(self.find(note), len(roots))
                for note in self.parent}


def _ostinatos(events) -> list[Motif]:
    """Une hauteur répétée quatre fois ou plus à intervalle régulier."""
    by_pitch: dict[int, list] = {}
    for event in events:
        by_pitch.setdefault(int(event.note), []).append(event)
    out: list[Motif] = []
    for pitch in sorted(by_pitch):
        group = sorted(by_pitch[pitch], key=lambda e: float(e.start))
        run = [group[0]]
        for event in group[1:] + [None]:
            gap = None if event is None else \
                float(event.start) - float(run[-1].start)
            step = float(run[1].start) - float(run[0].start) \
                if len(run) > 1 else gap
            if event is not None and gap is not None and gap > 0 \
                    and abs(gap - step) <= 0.05:
                run.append(event)
                continue
            if len(run) >= 4:
                out.append(Motif("ostinato", period=round(
                    float(run[1].start) - float(run[0].start), 3),
                    count=len(run),
                    notes=frozenset(ident(e) for e in run)))
            # La note qui rompt la série en commence une autre, avec celle
            # d'avant : trois croches puis des noires partagent une note.
            run = [run[-1], event] if event is not None and gap else \
                ([event] if event is not None else [])
    return out


def _lags(events, steps: int) -> dict[tuple[float, int], list[tuple]]:
    """Pour chaque décalage ``(pas, demi-tons)`` : les paires de notes
    ``(avant, après)`` qui se répondent — même durée à peu près, l'une
    ``pas`` plus tard et ``demi-tons`` plus haut que l'autre."""
    count = len(events)
    if count < 4:
        return {}
    starts = np.array([float(e.start) for e in events])
    pitches = np.array([int(e.note) for e in events])
    lengths = np.array([max(0.05, float(e.length)) for e in events])
    lag = np.round(starts[None, :] - starts[:, None], 2)
    shift = pitches[None, :] - pitches[:, None]
    alike = np.abs(lengths[None, :] - lengths[:, None]) \
        <= 0.34 * np.maximum(lengths[None, :], lengths[:, None]) + 0.26
    mask = (lag >= 0.5) & (lag <= steps / 2.0 + 1e-6) \
        & (np.abs(shift) <= 12) & alike
    rows, cols = np.nonzero(mask)
    out: dict[tuple[float, int], list[tuple]] = {}
    for i, j in zip(rows.tolist(), cols.tolist()):
        out.setdefault((float(lag[i, j]), int(shift[i, j])), []).append(
            (i, j))
    return {key: pairs for key, pairs in out.items() if len(pairs) >= 3}


def _figure(pairs: list[tuple], events, lag: float) -> list[int]:
    """Les notes de la figure qu'un décalage reprend : celles qui sonnent
    avant que sa reprise ne commence, ``lag`` pas après la première."""
    sources = sorted({i for i, _j in pairs},
                     key=lambda i: float(events[i].start))
    low = float(events[sources[0]].start)
    return [i for i in sources if float(events[i].start) < low + lag - 0.01]


def _covers(pairs: list[tuple], events, lag: float,
            share: float = 0.6, both: bool = False) -> bool:
    """La figure est-elle rejouée **en entier** : ``share`` des notes qui
    sonnent entre la première et la dernière note reprises le sont — et,
    avec ``both``, autant de celles qui sonnent dans la reprise en sont."""
    sources = {i for i, _j in pairs}
    low = min(float(events[i].start) for i in sources)
    high = max(float(events[i].start) for i in sources)
    # La figure ne déborde pas sur sa propre reprise.
    high = min(high, low + lag - 0.01)
    inside = [i for i, e in enumerate(events) if low <= float(e.start) <= high]
    if len(sources & set(inside)) < share * len(inside):
        return False
    if both:
        images = {j for i, j in pairs if i in inside}
        within = [j for j, e in enumerate(events)
                  if low + lag <= float(e.start) <= high + lag]
        return len(images & set(within)) >= share * len(within)
    return True


def _period(lags: dict, events, steps: int) -> tuple[float, list] | None:
    """La plus courte période sur laquelle le clip se répète. Une cellule
    d'une seule hauteur n'en est pas une : c'est un ostinato."""
    for (lag, shift), pairs in sorted(lags.items()):
        if shift != 0:
            continue
        if len({int(events[i].note)
                for i in _figure(pairs, events, lag)}) < 2:
            continue
        able = sum(1 for e in events if float(e.start) + lag < steps - 1e-6)
        if len(pairs) >= max(3, 0.6 * able) and _covers(pairs, events, lag):
            return lag, pairs
    return None


def _transpositions(lags: dict, events) -> list[tuple[float, int, list]]:
    """Les figures rejouées plus haut ou plus bas : ``(pas, demi-tons,
    paires)``, la plus fournie d'abord, sans deux lectures de la même."""
    found = []
    for (lag, shift), pairs in lags.items():
        if shift == 0:
            continue
        # Une figure : quatre notes au moins, de deux hauteurs au moins,
        # jouées **avant** que leur reprise ne commence. Les tierces d'un
        # arpège, qui se suivent d'un pas, n'en sont pas une ; ni une basse
        # qui change de note ; ni trois notes d'une basse qui marche,
        # retrouvées par hasard une quinte plus haut.
        figure = _figure(pairs, events, lag)
        if len(figure) < 4 or len({int(events[i].note) for i in figure}) < 2:
            continue
        # Reprise entière, note pour note : à quatre notes sur cinq, une
        # fausse note suffit à faire ressembler deux passages.
        if _covers(pairs, events, lag, share=0.9, both=True):
            found.append((len(pairs), -lag, lag, shift, pairs))
    kept: list[tuple[float, int, list]] = []
    taken: set[int] = set()
    for _size, _neg, lag, shift, pairs in sorted(found, reverse=True):
        images = {j for _i, j in pairs}
        if len(images & taken) > 0.5 * len(images):
            continue
        taken |= images | {i for i, _j in pairs}
        kept.append((lag, shift, pairs))
    return kept


def _mirror(events, span: float) -> list[tuple[int, int]] | None:
    """Les paires de notes qui se répondent de part et d'autre du sommet
    d'un arpège en miroir, sur les ``span`` premiers pas ; ``None`` s'il
    n'y en a pas. Une seule voix : un accord n'a pas de miroir."""
    line = sorted((i for i, e in enumerate(events)
                   if float(e.start) < span - 1e-6),
                  key=lambda i: float(events[i].start))
    count = len(line)
    starts = [round(float(events[i].start), 2) for i in line]
    if count < 6 or len(set(starts)) != count:
        return None
    pitches = [int(events[i].note) for i in line]
    if len(set(pitches)) < 3:
        return None
    for turn in range(count):
        pairs = [(line[(turn + k) % count], line[(turn - k) % count])
                 for k in range(1, (count + 1) // 2)]
        if all(pitches[(turn + k) % count] == pitches[(turn - k) % count]
               for k in range(1, (count + 1) // 2)):
            return pairs
    return None


#: Motifs déjà lus, par empreinte du clip — ou du passage d'un long clip :
#: après un geste, seul ce qu'il a touché est relu.
_CACHE: dict[tuple, tuple[list[Motif], dict]] = {}
_CACHE_SIZE = 1024


class _Moved:
    """Une note vue depuis le début de son passage."""

    __slots__ = ("start", "length", "note")

    def __init__(self, event, offset: float) -> None:
        self.start = float(event.start) - offset
        self.length = event.length
        self.note = event.note


def _passages(events, bars: int) -> list[tuple[int, int, list]]:
    """``(première mesure, mesures, notes)`` des passages d'un long clip :
    ses mesures, coupées en deux tant qu'elles portent plus de
    :data:`PASSAGE_NOTES` notes — jusqu'à la mesure seule."""
    bars = max(1, int(bars))
    by_bar: dict[int, list] = {}
    for event in events:
        bar = min(bars - 1, max(0, int(float(event.start) // STEPS_PER_BAR)))
        by_bar.setdefault(bar, []).append(event)
    out: list[tuple[int, int, list]] = []

    def cut(first: int, count: int) -> None:
        inside = [e for bar in range(first, first + count)
                  for e in by_bar.get(bar, ())]
        if len(inside) > PASSAGE_NOTES and count > 1:
            cut(first, count // 2)
            cut(first + count // 2, count - count // 2)
        elif inside:
            out.append((first, count, inside))

    cut(0, bars)
    return out


def _clip_motifs(clip) -> tuple[list[Motif], dict]:
    """Les motifs d'un clip, et la décision de chacune de ses notes. Un
    clip de plus de :data:`PASSAGE_NOTES` notes se lit par passages : ses
    motifs sont ceux de chacun, deux passages ne partagent pas de
    décision."""
    events = sorted(clip.events, key=lambda e: (float(e.start), int(e.note)))
    if len(events) <= PASSAGE_NOTES:
        return _read_motifs(events, max(1, int(clip.steps)))
    motifs: list[Motif] = []
    numbers: dict = {}
    base = 0
    for first, count, inside in _passages(events, int(clip.bars)):
        if len(inside) > PASSAGE_NOTES:
            # Une mesure seule, trop fournie : rien à y chercher, et chaque
            # note y reste sa propre décision.
            for event in inside:
                if ident(event) not in numbers:
                    numbers[ident(event)] = base
                    base += 1
            continue
        moved = [_Moved(e, float(first * STEPS_PER_BAR)) for e in inside]
        found, classes = _read_motifs(moved, count * STEPS_PER_BAR)
        back = {ident(m): ident(e) for m, e in zip(moved, inside)}
        motifs.extend(
            Motif(m.kind, m.period, m.shift, m.count,
                  frozenset(back[n] for n in m.notes),
                  frozenset(back[n] for n in m.source)) for m in found)
        for name, number in classes.items():
            numbers[back[name]] = base + number
        base += 1 + max(classes.values(), default=-1)
    return motifs, numbers


def _read_motifs(events, steps: int) -> tuple[list[Motif], dict]:
    """Les motifs de notes triées, sur ``steps`` pas, et la décision de
    chacune."""
    signature = (int(steps), tuple(
        (round(float(e.start), 3), int(e.note), round(float(e.length), 3))
        for e in events))
    cached = _CACHE.get(signature)
    if cached is not None:
        return cached
    names = [ident(e) for e in events]
    union = _Union(names)
    motifs = _ostinatos(events)
    for motif in motifs:
        ordered = sorted(motif.notes, key=lambda n: n[1])
        for other in ordered[1:]:
            union.join(ordered[0], other)

    lags = _lags(events, steps)
    period = _period(lags, events, steps)
    if period is not None:
        lag, pairs = period
        for i, j in pairs:
            union.join(names[i], names[j])
        motifs.append(Motif(
            "periode", period=lag, count=max(2, int(round(steps / lag))),
            notes=frozenset(names[k] for pair in pairs for k in pair)))
    for lag, shift, pairs in _transpositions(lags, events):
        for i, j in pairs:
            union.join(names[i], names[j])
        images = sorted({j for _i, j in pairs},
                        key=lambda j: float(events[j].start))
        # Combien de fois la figure déplacée est jouée : sa propre période,
        # lue parmi ses notes.
        inner = min((l for (l, s), found in lags.items() if s == 0
                     and sum(1 for i, j in found
                             if i in images and j in images) >= 3),
                    default=None)
        spread = float(events[images[-1]].start) \
            - float(events[images[0]].start)
        motifs.append(Motif(
            "transposition", period=lag, shift=shift,
            count=1 + int(spread // inner) if inner else 1,
            notes=frozenset(names[j] for j in images),
            source=frozenset(names[i] for i, _j in pairs)))
    span = period[0] if period is not None else float(steps)
    mirror = _mirror(events, span)
    if mirror is not None:
        for i, j in mirror:
            union.join(names[i], names[j])
        motifs.append(Motif(
            "miroir", period=span,
            notes=frozenset(names[k] for pair in mirror for k in pair)))

    result = (motifs, union.numbers())
    if len(_CACHE) >= _CACHE_SIZE:
        _CACHE.clear()
    _CACHE[signature] = result
    return result


# --------------------------------------------------------------------------- #
# Le jeu
# --------------------------------------------------------------------------- #

def _played(clip) -> float:
    """Part des notes du clip dont l'attaque tombe entre les cases
    (:func:`off_grid`) : 0 pour un clip dessiné ou calé, d'autant plus haut
    qu'il a été joué sans calage. Les durées n'y comptent pas : celles des
    morceaux que l'application compose ne sont pas rondes non plus
    (mesuré : 3,6 pas pour une noire de basse)."""
    if not clip.events:
        return 0.0
    loose = sum(1 for event in clip.events if off_grid(event.start))
    return loose / float(len(clip.events))


# --------------------------------------------------------------------------- #
# Tout lire
# --------------------------------------------------------------------------- #

def read(project) -> Reading:
    """Lit le projet. Ne lève rien sur un projet vide, un clip sans note ou
    plus court qu'une mesure : il n'y a alors, simplement, rien à en dire."""
    roles = {track.uid: ("Batterie" if track.is_drums else track.part)
             for track in project.tracks}
    key, fits = _key(project, _heard(project), roles)
    reading = Reading(key=key, declared=(int(project.style.root) % 12,
                                         project.style.scale),
                      declared_fits=fits, roles=roles)
    reading.chords = [section_chords(project, section, roles)
                      for section in project.sections]
    for track, clip in pitched_clips(project):
        motifs, classes = _clip_motifs(clip)
        reading.motifs[(track.uid, clip.key)] = motifs
        reading.classes[(track.uid, clip.key)] = classes
        reading.played[(track.uid, clip.key)] = _played(clip)
    return reading
