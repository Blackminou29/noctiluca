# -*- coding: utf-8 -*-
"""Proposer la suite : ce qui manque à l'étape, et de quoi l'écouter.

Le guide ne se contente pas de relever. Devant une boucle faite en voyage —
quatre pistes, une mesure, un accord —, il dit ce qui en ferait un morceau,
et le **fait entendre** : chaque conseil porte jusqu'à trois propositions
(:class:`~.fixes.Fix`), qu'on écoute sur une copie avant d'en garder une.

* **Développer** : une partie absente — batterie, basse, accords, mélodie —
  composée sur les accords **lus** dans le morceau, dans le ton **entendu**
  (pas la gamme d'usine qu'il déclare) ; des variations quand chaque piste
  n'a qu'un clip ; une suite de quatre accords pour sortir d'une boucle
  d'une mesure.
* **Structurer** : la structure du genre pour une boucle d'une section ;
  alléger l'entrée et la sortie quand tout joue partout.

Les propositions viennent des générateurs de l'application (``accomp``,
``variation``, ``rhythm``, ``sketch``) : le guide choisit quoi leur
demander, il n'invente pas une seconde manière de composer.
"""

from __future__ import annotations

import dataclasses
import random
from dataclasses import dataclass, field
from typing import Callable

from ...i18n import N_, decimal, plural, tr
from .. import genres, theory
from ..accomp import STEPS_PER_BAR
from .findings import key_name
from .fixes import Fix
from .mixing import OK, SEE, WAITING
from .reading import Reading, read
from .verdict import ERROR, LISTEN

__all__ = ["Advice", "advise", "stage_status", "STAGES"]

#: Les six étapes du studio, dans l'ordre.
STAGES: tuple[str, ...] = (N_("Idée"), N_("Développer"), N_("Structurer"),
                           N_("Mixer"), N_("Masteriser"), N_("Sortir"))

#: Les parties qu'un morceau attend, dans l'ordre où le guide les propose.
_WANTED: tuple[str, ...] = ("Batterie", "Basse", "Accords", "Mélodie")

#: Suites de quatre accords, en degrés de la gamme depuis l'accord de la
#: boucle — vers le bas quand c'est plus près, pour que la basse ne saute
#: pas d'une sixte : en mineur i–VI–III–VII, i–iv–VI–v, i–VII–VI–VII ; en
#: majeur I–V–vi–IV, I–vi–IV–V, I–IV–I–V.
_SUITES_MINOR = ((0, -2, 2, -1), (0, 3, -2, -3), (0, -1, -2, -1))
_SUITES_MAJOR = ((0, -3, -2, 3), (0, -2, 3, -3), (0, 3, 0, -3))


@dataclass
class Advice:
    """Un conseil du guide : ce qui manque, pourquoi, et quoi écouter."""

    ident: str
    #: 1 : Développer ; 2 : Structurer.
    stage: int
    title: str
    text: str
    why: str
    #: Trois propositions au plus, à écouter sur une copie.
    options: list[Fix] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# Composer dans le ton entendu
# --------------------------------------------------------------------------- #

def _usable_scale(scale: str) -> str:
    """Une gamme de sept notes sur laquelle bâtir des accords : celle du
    ton, ou sa parente la plus proche pour une gamme plus courte."""
    intervals = theory.SCALES.get(scale, ())
    if len(intervals) == 7:
        return scale
    return "mineur" if 3 in intervals else "majeur"


def _loop_bars(project) -> int:
    """La longueur, en mesures, de ce que joue la section la plus pleine :
    celle d'une partie qu'on y ajoute."""
    from .. import atelier

    index = atelier.fullest_section(project)
    if index < 0:
        return 4
    section = project.sections[index]
    longest = 1
    for track in project.tracks:
        clip = track.clip(section.cells.get(track.uid) or "")
        if clip is not None:
            longest = max(longest, int(clip.bars))
    return max(1, min(8, longest))


def _heard_progression(project, reading: Reading, bars: int) -> list[dict]:
    """Les accords du morceau, lus dans la section la plus pleine, dans le
    ton entendu."""
    from .. import atelier

    root = 48 + int(reading.key.root)
    scale = _usable_scale(reading.key.scale)
    events = []
    index = atelier.fullest_section(project)
    if index >= 0:
        section = project.sections[index]
        for track in project.tracks:
            clip = track.clip(section.cells.get(track.uid) or "")
            if clip is None or track.is_drums or clip.pattern is not None:
                continue
            span = max(1, int(clip.steps))
            for offset in range(0, bars * STEPS_PER_BAR, span):
                for event in clip.events:
                    if float(event.start) + offset < bars * STEPS_PER_BAR:
                        events.append(type(event)(
                            float(event.start) + offset, float(event.length),
                            int(event.note), int(event.velocity)))
    progression = atelier.infer_progression(events, root, scale, bars) \
        if events else []
    return progression or theory.progression(root, scale, seed=1, bars=4)


def _in_heard_key(project, run: Callable) -> None:
    """Fait ``run(project)`` le temps que le projet porte le ton entendu
    et les accords lus — puis lui rend sa gamme : la régler est un autre
    geste, que le guide propose à part."""
    reading = read(project)
    bars = _loop_bars(project)
    saved = (project.style.root, project.style.scale,
             list(project.progression))
    project.style.root = 48 + int(reading.key.root)
    project.style.scale = _usable_scale(reading.key.scale)
    project.progression = _heard_progression(project, reading, bars)
    try:
        run(project, bars)
    finally:
        project.style.root, project.style.scale = saved[0], saved[1]
        project.progression = saved[2]


def _place_everywhere(project, track, clip) -> None:
    """La partie neuve joue dans chaque section où le morceau joue."""
    for section in project.sections:
        if any(section.cells.values()):
            section.cells[track.uid] = clip.key


def _add_part(part: str, feel: str, seed: int) -> Callable:
    def run(project) -> None:
        from .. import atelier

        def build(target, bars: int) -> None:
            track = atelier.add_track(target, "kit" if part == "Batterie"
                                      else "synth", part, seed=seed,
                                      clip=False)
            track.feel = feel
            clip = atelier.generate_clip(target, track.uid, bars=bars,
                                         seed=seed)
            _place_everywhere(target, track, clip)

        _in_heard_key(project, build)
    return run


def _missing_parts(project, reading: Reading) -> list[Advice]:
    from .. import accomp, atelier

    present = {reading.roles.get(t.uid) for t in project.tracks if t.clips}
    if not present:
        return []
    out: list[Advice] = []
    heard = key_name(reading.key.root, reading.key.scale)
    styles = accomp.genre_styles(project.style.genre)
    for part in _WANTED:
        if part in present or (part == "Accords" and "Arpège" in present):
            continue
        if part == "Basse":
            # Celle du genre, puis les plus simples — pas la basse « qui
            # marche » ni l'acide, sauf si le genre les demande.
            feels = [styles[1]] + [f for f in ("fondamentale", "pulsée",
                                               "octaves", "contretemps")
                                   if f != styles[1]]
            options = [(f, tr("Basse « %s »") % tr(f)) for f in feels[:3]]
            title = tr("Il manque une basse")
            text = tr("Rien ne joue dans le grave : la basse porte les "
                      "accords et donne son poids au morceau.")
        elif part == "Accords":
            feels = [styles[0]] + [f for f in accomp.CHORD_STYLES
                                   if f != styles[0]]
            options = [(f, tr("Accords « %s »") % tr(f)) for f in feels[:3]]
            title = tr("Il manque des accords")
            text = tr("Une nappe ou des accords plaqués lient la basse et "
                      "la mélodie.")
        elif part == "Mélodie":
            options = [("", tr("Mélodie %d") % (n + 1)) for n in range(3)]
            title = tr("Il manque une mélodie")
            text = tr("Le morceau tourne, mais rien ne s'y chante encore.")
        else:
            options = [("", tr("Batterie %d") % (n + 1)) for n in range(3)]
            title = tr("Il manque une batterie")
            text = tr("Sans batterie, le morceau flotte : un rythme du "
                      "genre choisi lui donne son allure.")
        seeds = [random.Random("%s|%s|%d" % (
            project.ident, part, n)).randrange(1 << 30) for n in range(3)]
        out.append(Advice(
            ident="partie:%s" % part, stage=1, title=title, text=text,
            why=(tr("composée sur les accords lus dans le morceau, en %s")
                 % heard) if part != "Batterie"
            else tr("dans le genre du morceau, à son tempo"),
            options=[Fix("option%d" % (n + 1), label, n == 0,
                         _add_part(part, feel, seeds[n]))
                     for n, (feel, label) in enumerate(options)]))
    return out


# --------------------------------------------------------------------------- #
# Des variations, une suite d'accords
# --------------------------------------------------------------------------- #

def _vary_all(kinds_drums: tuple, kinds_notes: tuple) -> Callable:
    def run(project) -> None:
        from .. import atelier

        for track in list(project.tracks):
            if not track.clips:
                continue
            first = track.clips[0]
            for how in (kinds_drums if track.is_drums else kinds_notes):
                if track.is_drums and first.pattern is None:
                    continue
                if not track.is_drums and not first.events:
                    continue
                try:
                    atelier.vary_clip(project, track.uid, first.key, how)
                except ValueError:
                    continue
    return run


def _variations(project, reading: Reading) -> list[Advice]:
    playing = [t for t in project.tracks if t.clips]
    if len(playing) < 2 or any(len(t.clips) > 1 for t in playing):
        return []
    return [Advice(
        ident="variations", stage=1,
        title=tr("Une seule version de chaque clip"),
        text=tr("Chaque piste rejoue le même clip d'un bout à l'autre. Une "
                "fin de phrase, une version allégée : c'est avec elles "
                "qu'on bâtit des sections qui ne se ressemblent pas."),
        why=tr("les variations gardent le dessin de vos clips : mêmes "
               "accords, même caractère"),
        options=[
            Fix("fins", tr("Des fins de phrase"), True,
                _vary_all(("remplissage",), ("fin",))),
            Fix("jeu", tr("Le jeu complet : fins, versions légères, "
                          "réponses"), False,
                _vary_all(("remplissage", "légère", "cassure"),
                          ("fin", "moins", "réponse"))),
        ])]


def _degrees(reading: Reading) -> tuple[int, list[int]]:
    """``(tonique, intervalles)`` de la gamme de sept notes du ton
    entendu : l'échelle sur laquelle une boucle se promène."""
    return int(reading.key.root), list(
        theory.SCALES[_usable_scale(reading.key.scale)])


def _ladder(reading: Reading) -> list[int]:
    root, intervals = _degrees(reading)
    classes = {(root + i) % 12 for i in intervals}
    return [pitch for pitch in range(128) if pitch % 12 in classes]


def _suite_name(reading: Reading, start: int, shifts) -> str:
    """Les accords d'une suite, par leur nom : « Lam – Fa – Do – Sol »."""
    root, intervals = _degrees(reading)
    triads = theory.diatonic_chords(48 + root, _usable_scale(
        reading.key.scale))
    home = (int(start) - root) % 12
    first = intervals.index(home) if home in intervals else 0
    names = []
    for shift in shifts:
        _roman, notes = triads[(first + int(shift)) % len(triads)]
        names.append(theory.chord_symbol(int(notes[0]) % 12,
                                         theory.chord_quality(notes)))
    return " – ".join(names)


def _by_degrees(pitch: int, degrees: int, ladder: list[int]) -> int:
    """``pitch`` déplacé de ``degrees`` degrés de la gamme ; une note hors
    de la gamme suit sa voisine du dessous."""
    below = max((p for p in ladder if p <= pitch), default=ladder[0])
    index = ladder.index(below) + int(degrees)
    index = max(0, min(len(ladder) - 1, index))
    return ladder[index] + (pitch - below)


def _suite(degrees: tuple[int, ...]) -> Callable:
    def run(project) -> None:
        from .. import atelier

        reading = read(project)
        index = atelier.fullest_section(project)
        if index < 0:
            return
        source = project.sections[index]
        ladder = _ladder(reading)
        cells = dict(source.cells)
        for track in project.tracks:
            clip = track.clip(source.cells.get(track.uid) or "")
            if clip is None or track.is_drums or clip.pattern is not None \
                    or not clip.events:
                continue
            steps = int(clip.steps)
            twin = atelier.AtelierClip(
                key=atelier.next_key(track), bars=int(clip.bars) * len(
                    degrees), origin=N_("suite"), parent=clip.key)
            for turn, shift in enumerate(degrees):
                for event in clip.events:
                    twin.events.append(dataclasses.replace(
                        event, start=float(event.start) + turn * steps,
                        note=_by_degrees(int(event.note), shift, ladder),
                        raw_velocity=0))
            track.clips.append(twin)
            cells[track.uid] = twin.key
        bars = max((int(project.track(uid).clip(key).bars)
                    for uid, key in cells.items()
                    if project.track(uid) is not None
                    and project.track(uid).clip(key) is not None),
                   default=4)
        section = atelier.AtelierSection(name=N_("Suite"), kind="montée",
                                         bars=max(8, bars * 2), cells=cells)
        project.sections.insert(index + 1, section)
    return run


def _four_chords(project, reading: Reading) -> list[Advice]:
    from .. import atelier

    index = atelier.fullest_section(project)
    if index < 0:
        return []
    section = project.sections[index]
    pitched = [clip for track in project.tracks
               for clip in [track.clip(section.cells.get(track.uid) or "")]
               if clip is not None and not track.is_drums
               and clip.pattern is None and clip.events]
    if not pitched or any(int(clip.bars) > 1 for clip in pitched):
        return []
    if any(clip.origin == "suite" for track in project.tracks
           for clip in track.clips):
        return []
    minor = 3 in theory.SCALES.get(reading.key.scale, ())
    suites = _SUITES_MINOR if minor else _SUITES_MAJOR
    # L'accord de la boucle : celui de sa première mesure, la tonique à
    # défaut.
    chords = reading.chords[index] if index < len(reading.chords) else []
    start = chords[0].root if chords and chords[0] is not None \
        else reading.key.root
    return [Advice(
        ident="suite", stage=1,
        title=tr("La boucle tourne sur une mesure"),
        text=tr("Tout tient sur un accord. La même boucle, promenée sur "
                "quatre accords du ton, devient une phrase — sans rien "
                "changer à ce que vous avez joué."),
        why=tr("chaque piste garde son dessin ; seule sa hauteur suit "
               "l'accord, dans %s") % key_name(reading.key.root,
                                               reading.key.scale),
        options=[Fix("suite%d" % (n + 1), _suite_name(reading, start,
                                                      degrees),
                     n == 0, _suite(degrees))
                 for n, degrees in enumerate(suites)])]


# --------------------------------------------------------------------------- #
# Structurer
# --------------------------------------------------------------------------- #

def _structure(template) -> Callable:
    def run(project) -> None:
        from .. import atelier

        project.sections = atelier.default_sections(project, template)
    return run


def _one_section(project, reading: Reading) -> list[Advice]:
    from .. import sketch

    if len(project.sections) != 1 or not any(t.clips
                                             for t in project.tracks):
        return []
    genre = sketch.plan(project.style.genre)
    options = [Fix("genre", " · ".join(tr(s.name) for s in genre), True,
                   _structure(None))]
    if tuple((s.name, s.bars) for s in genre) != tuple(sketch._BOUCLE):
        options.append(Fix("courte", " · ".join(
            tr(name) for name, _bars in sketch._BOUCLE), False,
            _structure(sketch._BOUCLE)))
    return [Advice(
        ident="structure", stage=2,
        title=tr("Une boucle, pas encore un morceau"),
        text=tr("Tout joue dans une seule section. Un morceau se raconte : "
                "une entrée, une montée, un sommet, une sortie — les mêmes "
                "clips, qui n'entrent pas tous en même temps."),
        why=tr("c'est la structure habituelle du genre ; chaque section "
               "reçoit les pistes que son rôle appelle"),
        options=options)]


def _lighten(project) -> None:
    """L'entrée et la sortie ne gardent que la batterie et l'harmonie."""
    keep = ("Accords", "Arpège")
    harmonic = [t for t in project.tracks if not t.is_drums
                and t.part in keep]
    for section in (project.sections[0], project.sections[-1]):
        for track in project.tracks:
            if track.is_drums or track in harmonic:
                continue
            if not harmonic and track.part == "Mélodie":
                continue            # sans accords : la mélodie ouvre
            section.cells.pop(track.uid, None)


def _everywhere(project, reading: Reading) -> list[Advice]:
    if len(project.sections) < 3:
        return []
    playing = [frozenset(uid for uid, key in s.cells.items() if key)
               for s in project.sections]
    if len(playing[0]) < 3 or len(set(playing)) != 1:
        return []
    return [Advice(
        ident="partout", stage=2,
        title=tr("Tout joue partout"),
        text=tr("Les mêmes pistes jouent dans toutes les sections : le "
                "morceau n'a ni entrée ni sortie. Retirer la basse et la "
                "mélodie au début et à la fin suffit à lui donner un "
                "relief."),
        why=tr("un sommet ne s'entend que si quelque chose manquait avant "
               "lui"),
        options=[Fix("alleger", tr("Alléger l'entrée et la sortie"), True,
                     _lighten)])]


# --------------------------------------------------------------------------- #
# Conseiller, et dire où en est chaque étape
# --------------------------------------------------------------------------- #

def advise(project, reading: Reading, stage: int) -> list[Advice]:
    """Les conseils de l'étape ``stage`` (1 : Développer, 2 : Structurer) ;
    aucun aux autres."""
    if not any(t.clips for t in project.tracks):
        return []
    if int(stage) == 1:
        return (_missing_parts(project, reading)
                + _four_chords(project, reading)
                + _variations(project, reading))
    if int(stage) == 2:
        return _one_section(project, reading) + _everywhere(project, reading)
    return []


def _duration(project) -> str:
    seconds = sum(int(s.bars) for s in project.sections) * 4 * 60.0 \
        / max(20.0, float(project.style.tempo()))
    # Arrondie comme ``units.human_duration`` : le ruban et la zone du
    # morceau disent la même durée.
    minutes, reste = divmod(int(round(seconds)), 60)
    return tr("%d min %02d") % (minutes, reste)


def _measured(points) -> bool:
    """Ces points ont-ils été mesurés ?"""
    return bool(points) and any(point.state != WAITING for point in points)


def stage_status(project, reading: Reading, findings: list, mix=None,
                 master=None, song=None) -> list[tuple[str, bool]]:
    """Où en est chacune des six étapes : ``(une ligne, faite ?)``.

    ``mix`` et ``master`` : les points du mixage et du mastering
    (:mod:`.mixing`) ; ``song`` : la mesure du morceau entier, dont le
    ruban dit le niveau."""
    has_music = any(t.clips for t in project.tracks)
    # Un morceau composé n'a pas de nom : l'idée porte celui de son genre.
    idea = (tr("%s · %d BPM · %s") % (
        project.song_name or genres.genre(project.style.genre).label,
        round(project.style.tempo()),
        key_name(reading.key.root, reading.key.scale)), True) \
        if has_music else (tr("à commencer"), False)

    pressing = [f for f in findings if f.stage == 1
                and f.verdict in (ERROR, LISTEN)]
    missing = _missing_parts(project, reading) if has_music else []
    if not has_music:
        develop = (tr("à faire"), False)
    elif pressing:
        develop = (plural(len(pressing), N_("%d point à voir"),
                          N_("%d points à voir")) % len(pressing), False)
    elif missing:
        develop = (plural(len(missing), N_("%d partie à ajouter"),
                          N_("%d parties à ajouter")) % len(missing), False)
    else:
        develop = (tr("rien n'accroche"), True)

    count = len(project.sections)
    if not has_music or not count:
        structure = (tr("à faire"), False)
    elif count == 1:
        structure = (tr("une seule section"), False)
    else:
        structure = (plural(count, N_("%d section · %s"),
                            N_("%d sections · %s"))
                     % (count, _duration(project)), True)

    if not has_music:
        mixing = mastering = (tr("à faire"), False)
    else:
        mixing = mastering = (tr("à mesurer"), False)
        if _measured(mix):
            # Réglé, ou déclaré voulu : c'est tout un.
            settled = sum(1 for point in mix if point.state == OK)
            mixing = (plural(settled, N_("%d point sur 5"),
                             N_("%d points sur 5")) % settled,
                      settled == len(mix))
        if _measured(master) and song is not None:
            # Les deux masterings : la sortie du Deluge, puis le fichier.
            output = next((point for point in master
                           if point.key == "sortie"), None)
            # Un point qui attend sa mesure n'est pas « à voir ».
            left = sum(1 for point in master
                       if point.key != "sortie" and point.state == SEE)
            if output is None or output.state == WAITING:
                deluge = tr("Deluge à mesurer")
            elif output.state == OK:
                deluge = tr("Deluge prêt")
            else:
                deluge = tr("Deluge à voir")
            audio = tr("fichier %s LUFS") % decimal(song.integrated, 1) \
                if not left else plural(left, N_("fichier %d point à voir"),
                                        N_("fichier %d points à voir")) % left
            mastering = (deluge + " · " + audio,
                         output is not None and output.state == OK
                         and not left)

    written = bool(getattr(project, "written", None))
    exported = bool(getattr(project, "exported", ""))
    if written and exported:
        release = tr("écrit et exporté")
    elif written:
        release = tr("écrit sur la carte")
    elif exported:
        release = tr("audio exporté")
    else:
        release = tr("à écrire")
    return [idea, develop, structure, mixing, mastering,
            (release, written or exported)]
