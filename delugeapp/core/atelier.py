# -*- coding: utf-8 -*-
"""L'atelier du compositeur : un morceau, du choix des sons à l'arrangement.

Les outils de l'application savaient chacun une chose — un preset, un kit,
une progression, un rythme, une esquisse — et s'arrêtaient là. L'atelier les
tient ensemble autour d'**un morceau** et d'**un style** :

1. **le style** : genre, tempo, tonalité, ambiance des accords, et les six
   curseurs du générateur, communs à tous les sons — ce qui rend les sons
   d'un même morceau cohérents entre eux ;
2. **les pistes** : un kit, des synthés, des pistes MIDI (un appareil
   extérieur) ou CV (un modulaire), chacune avec sa partie — batterie,
   basse, accords, arpège, mélodie ;
3. **les clips** de chaque piste : un premier, puis ses variations
   (:mod:`delugeapp.core.variation`), toutes sur la même progression ;
4. **les sections** : quel clip chaque piste joue dans chacune, sur combien
   de mesures — le morceau, puis son arrangement.

Le projet devient un morceau du Deluge neuf (:func:`to_song_spec`,
:mod:`delugeapp.core.songwriter`) ou s'ajoute à un morceau existant, sans
rien en réécrire (:mod:`delugeapp.core.songinsert`). Il peut aussi **partir
d'un morceau de la carte** (:func:`from_song`) : ses pistes, ses clips, son
tempo et sa gamme deviennent ceux du projet, et sa progression est lue dans
ses notes (:func:`infer_progression`).

Module sans Qt ; la carte n'est lue que pour bâtir un kit ou retrouver un
preset.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import logging
import math
import pickle
import random
import re
import threading
import uuid
import xml.etree.ElementTree as ET
from collections.abc import MutableMapping
from dataclasses import dataclass, field

from ..i18n import N_, plural, tr
from . import (accomp, automation, conditions, rhythm, sketch, songmaster,
               synthgen, theory, variation)
from .accomp import STEPS_PER_BAR, NoteEvent
from .mixer import Mix

log = logging.getLogger(__name__)

__all__ = [
    "KINDS", "PARTS", "PART_ROLES", "MACROS", "Style", "AtelierClip",
    "AtelierTrack", "AtelierSection", "Project", "new_project",
    "default_sections", "add_track", "remove_track", "generate_clip",
    "vary_clip", "remove_clip", "set_cell", "add_section", "remove_section",
    "move_section", "regenerate_sound", "sound_variations", "adopt_sound",
    "to_song_spec", "section_parts", "clip_parts", "infer_progression",
    "from_song", "restore_song_sounds", "track_label", "next_key",
    "parts_for_kind", "drum_rows",
    "live_notes", "listen_sounds", "insertion_plan", "clone_project",
    "edit_sound", "FEELS", "feels_for", "toggle_hit", "groove_clip",
    "add_euclid", "fullest_section", "arrangement_parts", "export_midi",
    "part_for", "use_preset", "use_kit", "toggle_note", "move_note",
    "resize_note", "set_note_velocity", "SHORTEST_NOTE", "dump_draft",
    "load_draft", "DRAFT_FORMAT", "MAX_BARS", "LEVELS", "empty_clip",
    "duplicate_clip", "double_clip", "transpose_clip", "accent_hit",
    "accent_note", "duplicate_section", "context_parts", "track_volume",
    "set_track_volume", "describe_volume", "keep_level", "KIT_VOLUME",
    "set_hit_condition", "set_note_condition", "clip_conditions",
    "condition_at", "midi_choices", "import_midi_clip", "song_parts",
    "render_tracks", "export_master", "ExportResult", "EXPORT_BITS",
    "EXPORT_STEMS", "export_files", "mix_report", "Passage", "PassageTrack",
    "passage",
    "song_passage", "section_frames", "SongTracks",
    "raw_tracks", "sounding_tracks", "START_MARGIN_DB", "starting_mix",
    "clip_items", "tile_clip", "CONDITION_BARS",
    "SONG_ORIGIN", "source_kept",
    "clip_print", "clip_touched", "key_touched", "writing_mode",
    "writing_notes", "untouched", "WRITINGS",
]

#: Natures de piste, comme sur le Deluge.
KINDS: dict[str, str] = {
    "kit": N_("Kit"),
    "synth": N_("Synthé"),
    "midi": N_("MIDI"),
    "cv": N_("CV"),
}

#: Parties qu'une piste peut jouer (clés d'``accomp``).
PARTS: tuple[str, ...] = ("Batterie", "Basse", "Accords", "Arpège",
                          "Mélodie")

#: Rôle du son généré pour chaque partie.
PART_ROLES: dict[str, str] = {"Basse": "bass", "Accords": "pad",
                              "Arpège": "pluck", "Mélodie": "lead"}

#: Les six curseurs du générateur, partagés par tous les sons du projet.
MACROS = ("brightness", "movement", "space", "dirt", "width", "complexity")

#: ``origin`` d'un son repris d'un morceau du Deluge (:func:`from_song`).
SONG_ORIGIN = "morceau"

#: Longueur d'un premier clip, en mesures.
DEFAULT_BARS = 4

#: Longueur qu'un clip ne dépasse pas quand on le double : au-delà, sa
#: grille ne se lit plus.
MAX_BARS = 16

#: Les forces qu'un clic droit fait tourner sur un coup ou une note — fort,
#: moyen, doux —, en pourcentage comme :attr:`NoteEvent.velocity`.
LEVELS = (100, 70, 40)


def parts_for_kind(kind: str) -> tuple[str, ...]:
    """Parties possibles pour une nature de piste.

    Un kit ne joue que la batterie ; une piste CV, monophonique, ni accords
    ni batterie.
    """
    if kind == "kit":
        return ("Batterie",)
    if kind == "cv":
        return ("Basse", "Arpège", "Mélodie")
    return ("Basse", "Accords", "Arpège", "Mélodie")


# --------------------------------------------------------------------------- #
# Le projet
# --------------------------------------------------------------------------- #

@dataclass
class Style:
    """Ce qui rend les clips et les sons d'un morceau cohérents."""

    genre: str = "techno"
    #: 0 : le milieu de la plage du genre.
    bpm: float = 0.0
    root: int = 57
    scale: str = "mineur"
    #: Ambiance de la progression ; vide : celle du genre.
    ambiance: str = ""
    #: Couleur des accords ; vide : celle de l'ambiance.
    color: str = ""
    macros: dict[str, float] = field(default_factory=lambda: {
        m: 0.5 for m in MACROS})
    seed: int = 1

    def tempo(self) -> float:
        """Le tempo du morceau."""
        if self.bpm and self.bpm > 0:
            return float(self.bpm)
        from .genres import genre

        low, high = genre(self.genre).bpm
        return float(round((low + high) / 2.0))

    def mood(self) -> str:
        return self.ambiance or sketch.GENRE_AMBIANCE.get(self.genre, "pop")

    def options(self, role: str, seed: int) -> synthgen.GenOptions:
        """Les réglages du générateur pour un son de ce style."""
        opts = synthgen.GenOptions(genre=self.genre, role=role, seed=seed)
        for macro in MACROS:
            setattr(opts, macro, float(self.macros.get(macro, 0.5)))
        return opts


@dataclass
class AtelierClip:
    """Un clip d'une piste : des notes (en pas de double-croche) ou un
    motif de batterie."""

    key: str
    bars: int = DEFAULT_BARS
    events: list[NoteEvent] = field(default_factory=list)
    pattern: rhythm.Pattern | None = None
    #: Comment il est né : « généré », une variation (``fin``, ``cassure``…)
    #: ou « morceau » pour un clip lu sur la carte.
    origin: str = N_("généré")
    #: Clip d'où vient une variation.
    parent: str = ""
    seed: int = 0
    #: Index du clip dans les ``sessionClips`` du morceau importé : le clip
    #: est déjà sur le Deluge. Il se retouche comme un autre — la sortie est
    #: toujours un fichier neuf (:mod:`.songpatch`).
    existing: int | None = None
    #: Empreinte de ses notes à l'ouverture du morceau d'où il vient
    #: (:func:`clip_print`) : c'est elle qui dit si on l'a retouché
    #: (:func:`clip_touched`). Vide pour un clip neuf.
    imprint: str = ""
    #: Les rangées qu'un clip de kit venu du Deluge porte dans le morceau,
    #: dans l'ordre du fichier. Sur la machine, chaque clip a les siennes :
    #: « ATELIER BERLIN SCHOOL » a un kit de trente sons et des clips de
    #: vingt-deux rangées, jamais les mêmes (mesuré le 25 novembre 2026).
    rows: list[str] = field(default_factory=list)
    #: L'automation d'un clip de synthé (:mod:`.automation`) : ``{nom de
    #: preset: [(pas, valeur d'écran)]}`` — une coupure qui s'ouvre, un
    #: volume qui monte.
    automation: dict = field(default_factory=dict)
    #: Longueur, en pas, de la boucle d'un clip du Deluge qui ne faisait pas
    #: un nombre entier de mesures et qu'on a déroulé (:func:`_whole_bars`) ;
    #: 0 : le clip est sa propre boucle. Tant que ses tours restent
    #: identiques, il se récrit sur cette longueur.
    loop: float = 0.0

    @property
    def steps(self) -> int:
        return int(self.bars) * STEPS_PER_BAR

    @property
    def note_count(self) -> int:
        if self.pattern is not None:
            return sum(len(s) for s in self.pattern.tracks.values())
        return len(self.events)


@dataclass
class AtelierTrack:
    """Une piste du projet."""

    uid: int
    kind: str
    part: str
    name: str = ""
    #: Canal d'une piste MIDI (1 à 16) ou CV (1 ou 2).
    channel: int = 1
    #: Réglages qui ont fait le son d'un synthé généré : c'est eux que les
    #: variantes de son poussent ou tirent à nouveau.
    options: synthgen.GenOptions | None = None
    preset: object | None = None
    kit: object | None = None
    clips: list[AtelierClip] = field(default_factory=list)
    #: Instrument du morceau importé (nature, nom, dossier, canal) : la
    #: piste existe déjà sur le Deluge.
    existing: dict | None = None
    #: Le son a été retouché à la main (:func:`edit_sound`) : ``preset`` n'est
    #: plus ce que donnent ``options``, et les variantes dans le style
    #: reportent ces retouches (:func:`sound_variations`).
    edited: bool = False
    #: Le jeu des clips neufs d'une piste d'accords ou de basse — « stabs »,
    #: « contretemps »… (:data:`FEELS`) ; vide : celui du genre.
    feel: str = ""
    #: Le volume choisi pour la piste, au cran de la machine (0 à 50) ;
    #: ``None`` : celui de son son. Il suit la piste quand elle change de
    #: son (:func:`keep_level`) : un équilibre réglé ne se refait pas à
    #: chaque « Autre son ».
    level: int | None = None

    def clip(self, key: str) -> AtelierClip | None:
        for clip in self.clips:
            if clip.key == key:
                return clip
        return None

    @property
    def is_drums(self) -> bool:
        return self.kind == "kit"

    @property
    def mono(self) -> bool:
        return self.kind == "cv"


@dataclass
class AtelierSection:
    """Une section : son nom, sa durée, et le clip de chaque piste."""

    name: str
    kind: str = "montée"
    bars: int = 16
    #: Piste (``uid``) -> clé du clip joué ; une piste absente se tait.
    cells: dict[int, str] = field(default_factory=dict)
    #: Numéro de la section dans le morceau importé.
    existing: int | None = None


@dataclass
class Project:
    """Le morceau en cours."""

    style: Style = field(default_factory=Style)
    progression: list[dict] = field(default_factory=list)
    tracks: list[AtelierTrack] = field(default_factory=list)
    sections: list[AtelierSection] = field(default_factory=list)
    #: Morceau de la carte d'où part le projet, s'il y en a un.
    song_rel: str = ""
    song_name: str = ""
    #: Disposition et version du morceau importé (``songinsert``).
    song_firmware: str = ""
    #: Ce que le projet a lu dans son morceau d'origine — tempo, gamme,
    #: pistes, clips, sections (:func:`_opening`) : de quoi dire, plus tard,
    #: ce qu'on y a changé, et donc comment l'écrire
    #: (:func:`writing_mode`). Vide pour un projet neuf.
    opened: dict = field(default_factory=dict)
    #: Les constats du guide que l'utilisateur a déclarés voulus dans ce
    #: morceau (:mod:`.guide.memory`) : ils n'y reviennent pas.
    guide_ok: set = field(default_factory=set)
    #: Les réglages de la console — tranches, retours, sortie
    #: (:mod:`.mixer`). Ils vivent sur l'ordinateur : le morceau écrit pour
    #: le Deluge n'en reçoit que ce qu'on choisit d'y reporter.
    mix: Mix = field(default_factory=Mix)
    #: Morceaux que l'atelier a écrits : chemin -> empreinte SHA-256 du
    #: fichier tel qu'il l'a laissé. Tant que la carte garde ce fichier à
    #: l'octet près, l'atelier peut le remplacer par une nouvelle version au
    #: lieu de numéroter (``songwriter.write_song(replace=…)``).
    written: dict[str, str] = field(default_factory=dict)
    #: Le fichier audio fini que l'atelier a exporté en dernier — son
    #: chemin —, ou rien : le ruban du studio dit « audio exporté ».
    exported: str = ""
    #: Ce qui fait de ce morceau le même d'une séance à l'autre : son
    #: brouillon rangé le retrouve par là (:mod:`.atelierstore`).
    ident: str = field(default_factory=lambda: uuid.uuid4().hex)
    #: Gestes faits depuis sa composition : un morceau travaillé se garde
    #: plus longtemps parmi les brouillons qu'un morceau juste composé.
    edits: int = 0
    _next_uid: int = 1

    def track(self, uid: int) -> AtelierTrack | None:
        for track in self.tracks:
            if track.uid == uid:
                return track
        return None

    def index_of(self, uid: int) -> int:
        for index, track in enumerate(self.tracks):
            if track.uid == uid:
                return index
        return -1

    def new_uid(self) -> int:
        uid = self._next_uid
        self._next_uid += 1
        return uid

    @property
    def bars(self) -> int:
        return sum(int(s.bars) for s in self.sections)


def track_label(track: AtelierTrack) -> str:
    """Nom d'une piste pour l'écran : sa partie et sa nature."""
    if track.name:
        return track.name
    label = tr(track.part)
    if track.kind == "midi":
        return tr("%s (MIDI %d)") % (label, track.channel)
    if track.kind == "cv":
        return tr("%s (CV %d)") % (label, track.channel)
    return label


def next_key(track: AtelierTrack) -> str:
    """Prochaine lettre libre : A, B, C… puis A2, B2…"""
    taken = {c.key for c in track.clips}
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for round_ in range(1, 100):
        for letter in letters:
            key = letter if round_ == 1 else "%s%d" % (letter, round_)
            if key not in taken:
                return key
    return "Z%d" % (len(taken) + 1)


# --------------------------------------------------------------------------- #
# Fabriquer
# --------------------------------------------------------------------------- #

def _progression(style: Style, seed: int | None = None) -> list[dict]:
    color = style.color or theory.AMBIANCE_COLORS.get(style.mood(), "")
    return theory.progression(int(style.root), style.scale, style.mood(),
                              seed=style.seed if seed is None else seed,
                              bars=4, color=color)


def _sound_for(style: Style, part: str, seed: int):
    """Un son du style pour une partie : ses réglages et le preset."""
    role = PART_ROLES.get(part, "lead")
    if part == "Accords":
        held = accomp.genre_styles(style.genre)[0] in ("tenu", "blanches")
        role = "pad" if held else "stab"
    opts = style.options(role, seed)
    preset = _generate(opts)
    opts.name = preset.sound.name
    return opts, preset


def _generate(opts: synthgen.GenOptions):
    """Le preset que donnent ``opts``, arpégiateur éteint : l'arpège est
    écrit note par note, l'arpégiateur du son jouerait par dessus
    (``songwriter.part_presets``)."""
    preset = synthgen.generate(opts)
    _arp_off(preset.sound)
    return preset


def _arp_off(sound) -> None:
    sound.arp.mode = "off"
    sound.arp.arp_mode = "off"


def add_track(project: Project, kind: str, part: str = "", *,
              channel: int = 1, sd=None, lib=None,
              seed: int | None = None, clip: bool = True) -> AtelierTrack:
    """Ajoute une piste et, d'office, son premier clip.

    Un synthé reçoit un son généré dans le style du projet ; un kit, un kit
    bâti dans la bibliothèque de la carte si elle est là (sinon la batterie
    s'écoute avec la batterie synthétisée, et un kit se choisit avant
    d'écrire).
    """
    if kind not in KINDS:
        raise ValueError(tr("nature de piste inconnue : %s") % kind)
    allowed = parts_for_kind(kind)
    part = part if part in allowed else allowed[0]
    style = project.style
    base_seed = style.seed if seed is None else int(seed)
    track = AtelierTrack(uid=project.new_uid(), kind=kind, part=part,
                         channel=max(1, min(16 if kind == "midi" else 2,
                                            int(channel))))
    sound_seed = int(random.Random(f"{base_seed}|{part}|{track.uid}")
                     .randrange(1 << 30))
    if kind == "synth":
        track.options, track.preset = _sound_for(style, part, sound_seed)
    elif kind == "kit" and sd is not None and lib is not None:
        track.kit = _build_kit(sd, lib, style, sound_seed)
    project.tracks.append(track)
    if clip:
        generate_clip(project, track.uid, seed=sound_seed)
    return track


def _build_kit(sd, lib, style: Style, seed: int):
    from . import kitgen

    try:
        kit = kitgen.build_kit(sd, lib, tr("ATELIER"), genre=style.genre,
                               seed=seed)
    except Exception as exc:          # noqa: BLE001 - la batterie s'écoute sans
        log.debug("kit de l'atelier impossible : %s", exc)
        return None
    return kit if getattr(kit, "rows", None) else None


def remove_track(project: Project, uid: int) -> None:
    """Retire une piste, ses cases dans toutes les sections, et la tranche
    de sa console."""
    project.tracks = [t for t in project.tracks if t.uid != uid]
    for section in project.sections:
        section.cells.pop(uid, None)
    project.mix.forget(t.uid for t in project.tracks)


#: Les jeux qu'une piste d'accords ou de basse peut prendre — ceux de la
#: Boîte à outils d'autrefois, rangés par partie.
FEELS: dict[str, tuple[str, ...]] = {
    "Accords": tuple(accomp.CHORD_STYLES),
    "Basse": tuple(accomp.BASS_STYLES),
}


def feels_for(part: str) -> tuple[str, ...]:
    """Les jeux possibles d'une partie ; aucun pour l'arpège ou la mélodie,
    dont l'allure suit le genre."""
    return FEELS.get(str(part or ""), ())


def _make_events(project: Project, track: AtelierTrack, bars: int,
                 seed: int) -> list[NoteEvent]:
    style = project.style
    chords = [variation.chord_at(project.progression, b) for b in range(bars)]
    styles = accomp.genre_styles(style.genre)
    part = track.part
    feel = track.feel if track.feel in feels_for(part) else ""
    if part == "Basse":
        events = accomp.bass_part(chords, feel or styles[1])
    elif part == "Accords":
        events = accomp.chord_part(chords, feel or styles[0])
    elif part == "Arpège":
        events = accomp.arp_part(chords, rate=1 if track.mono else 2,
                                 octaves=2, seed=seed)
    else:
        events = accomp.melody_part(chords, root=style.root,
                                    scale=style.scale, genre=style.genre,
                                    seed=seed)
    return variation.clean_part(events, bars * STEPS_PER_BAR,
                                mono=track.mono)


def generate_clip(project: Project, uid: int, bars: int | None = None,
                  seed: int | None = None) -> AtelierClip:
    """Un clip neuf pour la piste, sur la progression du projet."""
    track = project.track(uid)
    if track is None:
        raise ValueError(tr("piste inconnue"))
    if not project.progression:
        project.progression = _progression(project.style)
    bars = max(1, int(bars or DEFAULT_BARS))
    seed = int(seed if seed is not None
               else random.Random(f"{project.style.seed}|{uid}|"
                                  f"{len(track.clips)}").randrange(1 << 30))
    clip = AtelierClip(key=next_key(track), bars=bars, seed=seed)
    if track.is_drums:
        clip.pattern = rhythm.genre_beat(project.style.genre, bars=bars,
                                         seed=seed)
    else:
        clip.events = _make_events(project, track, bars, seed)
    track.clips.append(clip)
    return clip


def vary_clip(project: Project, uid: int, key: str, how: str,
              seed: int | None = None) -> AtelierClip:
    """Une variation du clip ``key`` de la piste, ajoutée à ses clips."""
    track = project.track(uid)
    source = track.clip(key) if track is not None else None
    if source is None:
        raise ValueError(tr("clip inconnu"))
    seed = int(seed if seed is not None
               else random.Random(f"{project.style.seed}|{uid}|{key}|{how}|"
                                  f"{len(track.clips)}").randrange(1 << 30))
    clip = AtelierClip(key=next_key(track), bars=source.bars, origin=how,
                       parent=source.key, seed=seed)
    if track.is_drums:
        if source.pattern is None:
            raise ValueError(tr("clip sans motif"))
        clip.pattern = variation.vary_drums(source.pattern, how,
                                            genre=project.style.genre,
                                            seed=seed)
    else:
        clip.events = variation.vary_part(
            source.events, how, part=track.part, bars=source.bars,
            chords=project.progression, root=project.style.root,
            scale=project.style.scale, seed=seed, genre=project.style.genre,
            mono=track.mono)
    track.clips.append(clip)
    return clip


def remove_clip(project: Project, uid: int, key: str) -> None:
    """Retire un clip ; les sections qui le jouaient se taisent pour cette
    piste."""
    track = project.track(uid)
    if track is None:
        return
    track.clips = [c for c in track.clips if c.key != key]
    for section in project.sections:
        if section.cells.get(uid) == key:
            del section.cells[uid]


def _own_clip(project: Project, uid: int, key: str
              ) -> tuple[AtelierTrack, AtelierClip]:
    """La piste et son clip ``key`` ; ``ValueError`` s'il n'existe pas."""
    track = project.track(uid)
    clip = track.clip(key) if track is not None else None
    if clip is None:
        raise ValueError(tr("clip inconnu"))
    return track, clip


def empty_clip(project: Project, uid: int,
               bars: int | None = None) -> AtelierClip:
    """Un clip sans note, à dessiner : la grille d'une batterie, ou le
    rouleau d'un synthé, vides."""
    track = project.track(uid)
    if track is None:
        raise ValueError(tr("piste inconnue"))
    bars = max(1, min(MAX_BARS, int(bars or DEFAULT_BARS)))
    clip = AtelierClip(key=next_key(track), bars=bars, origin=N_("vide"))
    if track.is_drums:
        clip.pattern = rhythm.Pattern(name="", steps=clip.steps)
    track.clips.append(clip)
    return clip


#: Canal des percussions d'un fichier MIDI (le 10, compté de zéro).
GM_DRUM_CHANNEL = 9


def midi_choices(data, drums: bool = False) -> list[tuple[int, str, int]]:
    """Les pistes d'un fichier MIDI (:class:`midifile.MidiFileData`) qui
    peuvent faire un clip : ``(rang, nom, notes)``. Pour une batterie, celles
    du canal 10 d'abord ; pour un synthé, les autres d'abord."""
    out = []
    for index, (name, notes) in enumerate(data.tracks):
        if not notes:
            continue
        percussion = sum(1 for n in notes if n[4] == GM_DRUM_CHANNEL)
        out.append((index, name or tr("Piste %d") % (index + 1), len(notes),
                    percussion * 2 >= len(notes)))
    out.sort(key=lambda c: (c[3] != bool(drums), c[0]))
    return [(index, name, count) for index, name, count, _p in out]


def import_midi_clip(project: Project, uid: int, data, index: int
                     ) -> tuple[AtelierClip, int]:
    """Un clip neuf de la piste, fait des notes de la piste ``index`` du
    fichier MIDI ``data`` : ``(clip, notes laissées de côté)``.

    Les temps du fichier deviennent des pas de double-croche (sa résolution
    lue, son tempo ignoré : le clip prend celui du morceau) ; le clip dure
    les mesures entières que les notes occupent, :data:`MAX_BARS` au plus.
    Pour une batterie, chaque note prend le rôle que lui donne la batterie
    General MIDI (36 la grosse caisse, 42 la charley fermée…) ; une note
    sans rôle est laissée de côté, comme celle qui dépasse seize mesures.
    ``ValueError`` si rien ne reste.
    """
    from . import midifile

    track = project.track(uid)
    if track is None:
        raise ValueError(tr("piste inconnue"))
    if not 0 <= int(index) < len(data.tracks):
        raise ValueError(tr("piste MIDI inconnue"))
    notes = data.tracks[int(index)][1]
    per_tick = STEPS_PER_BAR / 4.0 / max(1, int(data.ppq))
    limit = MAX_BARS * STEPS_PER_BAR
    dropped, kept = 0, []
    for tick, pitch, velocity, duration, _channel in notes:
        start = round(int(tick) * per_tick, 3)
        if start >= limit:
            dropped += 1
            continue
        kept.append((start, max(0.25, round(int(duration) * per_tick, 3)),
                     int(pitch), max(1, min(100, int(velocity) * 100 // 127))))
    if not kept:
        raise ValueError(tr("aucune note à reprendre dans cette piste"))
    end = max(start + (length if not track.is_drums else 0.0)
              for start, length, _p, _v in kept)
    bars = max(1, min(MAX_BARS, int(-(-max(end, 0.001) // STEPS_PER_BAR))))
    clip = AtelierClip(key=next_key(track), bars=bars,
                       origin=N_("MIDI importé"))
    if track.is_drums:
        clip.pattern = rhythm.Pattern(name="", steps=clip.steps)
        taken: set[tuple[str, int]] = set()
        for start, length, pitch, velocity in kept:
            role = midifile.drum_role(pitch)
            cell = int(round(start))
            if not role or (role, cell) in taken or cell >= clip.steps:
                dropped += 1
                continue
            taken.add((role, cell))
            clip.pattern.add(role, rhythm.Step(
                pos=start, velocity=velocity,
                length=max(1, int(round(length)))))
        if not clip.note_count:
            raise ValueError(tr("aucune note de batterie General MIDI dans "
                                "cette piste"))
    else:
        events = [NoteEvent(start, length, pitch, velocity)
                  for start, length, pitch, velocity in kept]
        clip.events = variation.clean_part(events, clip.steps,
                                           mono=track.mono)
        dropped += len(kept) - len(clip.events)
    track.clips.append(clip)
    return clip, dropped


def duplicate_clip(project: Project, uid: int, key: str) -> AtelierClip:
    """Une copie du clip, ajoutée à la piste : on la retouche sans toucher à
    l'original.

    La copie d'un clip du morceau d'origine est un clip **neuf** : l'écrire
    l'ajoute au morceau, à côté de l'original.
    """
    track, source = _own_clip(project, uid, key)
    clip = AtelierClip(key=next_key(track), bars=source.bars,
                       origin=N_("copie"), parent=source.key,
                       seed=source.seed)
    clip.events = copy.deepcopy(source.events)
    clip.pattern = copy.deepcopy(source.pattern)
    if track.is_drums and clip.pattern is None:
        clip.pattern = rhythm.Pattern(name="", steps=clip.steps)
    track.clips.append(clip)
    return clip


def _editable_clip(project: Project, uid: int, key: str
                   ) -> tuple[AtelierTrack, AtelierClip]:
    """Le clip qu'un geste va retoucher. Un clip venu du Deluge se retouche
    comme un autre depuis le 25 novembre 2026 : la sortie est toujours un
    fichier neuf, et :func:`writing_mode` choisit l'écriture qui porte la
    retouche."""
    return _own_clip(project, uid, key)


def double_clip(project: Project, uid: int, key: str) -> AtelierClip:
    """Double la longueur du clip en répétant son contenu — le geste de la
    machine : quatre mesures en deviennent huit, dont on varie la seconde
    moitié. ``ValueError`` au-delà de :data:`MAX_BARS` mesures."""
    track, clip = _editable_clip(project, uid, key)
    if int(clip.bars) * 2 > MAX_BARS:
        raise ValueError(tr("un clip ne dépasse pas %d mesures") % MAX_BARS)
    steps = clip.steps
    if clip.pattern is not None:
        for hits in clip.pattern.tracks.values():
            for hit in list(hits):
                twin = copy.copy(hit)
                twin.pos = hit.pos + steps
                if hit.grid is not None:
                    twin.grid = int(hit.grid) + steps
                hits.append(twin)
        clip.pattern.steps = steps * 2
    clip.events.extend(dataclasses.replace(e, start=e.start + steps)
                       for e in list(clip.events))
    for param, nodes in list(clip.automation.items()):
        clip.automation[param] = automation.tile(nodes, steps, steps * 2)
    clip.bars = int(clip.bars) * 2
    return clip


# --------------------------------------------------------------------------- #
# L'automation d'un clip (14 novembre 2026)
# --------------------------------------------------------------------------- #

def current_value(track: AtelierTrack, param: str) -> int:
    """La valeur d'écran du réglage dans le son de la piste — là d'où part
    une courbe qu'on pose."""
    from . import soundedit

    if track.preset is None:
        return 25 if param not in automation.BIPOLAR else 0
    value = soundedit.value(track.preset.sound, param)
    lo, hi = automation.bounds(param)
    return max(lo, min(hi, int(round(float(value)))))


def set_automation(project: Project, uid: int, key: str, param: str,
                   shape: str, low: int, high: int) -> list:
    """Pose sur le clip ``key`` une courbe du réglage ``param``
    (:data:`automation.AUTOMATABLE`) : une forme de :data:`automation.SHAPES`
    entre deux valeurs d'écran. Une courbe du même réglage est remplacée.
    Rend les nœuds posés. Un clip de batterie, MIDI ou CV n'en porte pas :
    ``ValueError``."""
    track, clip = _editable_clip(project, uid, key)
    if track.kind != "synth" or clip.pattern is not None:
        raise ValueError(tr("seul un clip de synthé porte une automation"))
    if param not in automation.AUTOMATABLE:
        raise ValueError(tr("réglage inconnu : %s") % param)
    nodes = automation.shape_nodes(shape, clip.steps, low, high, param)
    clip.automation[param] = nodes
    return nodes


def clear_automation(project: Project, uid: int, key: str,
                     param: str | None = None) -> int:
    """Retire du clip la courbe de ``param``, ou toutes. Rend combien."""
    _track, clip = _editable_clip(project, uid, key)
    if param is None:
        count = len(clip.automation)
        clip.automation.clear()
        return count
    return 1 if clip.automation.pop(param, None) is not None else 0


def clip_curves(clip: AtelierClip, steps: int, offset: int = 0) -> dict:
    """Les courbes du clip bouclées sur ``steps`` pas, décalées de
    ``offset``, en entiers du fichier : ce que l'écoute lit
    (:func:`render.render_parts`)."""
    out = {}
    for param, nodes in (clip.automation or {}).items():
        tiled = automation.tile(nodes, clip.steps, steps, offset)
        if tiled:
            out[param] = [(s, automation.raw(param, v)) for s, v in tiled]
    return out


class Parts(dict):
    """Les parties d'une écoute, ``{clé: [NoteEvent]}``, leur automation
    (``.automation`` : ``{clé: {nom de preset: [(pas, entier)]}}``) et le
    motif de chaque piste de batterie (``.kits`` : ``{uid: Pattern}`` — deux
    kits d'un morceau gardent chacun le leur). Un dictionnaire comme avant
    pour tout le reste."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.automation: dict = {}
        self.kits: dict = {}

    def add_curves(self, key: str, curves: dict) -> None:
        if not curves:
            return
        mine = self.automation.setdefault(key, {})
        for param, nodes in curves.items():
            mine.setdefault(param, []).extend(nodes)


def section_rise(project: Project, index: int, param: str = "lpfFrequency",
                 depth: int = 20) -> list[tuple[int, str]]:
    """**Ouvrir le filtre sur une section** — la montée d'un morceau d'un
    seul geste : pour chaque synthé qui joue dans la section, une copie de
    son clip, allongée à la durée de la section (seize mesures au plus) en
    répétant ses notes, porte une courbe qui monte de ``depth`` crans sous
    la valeur du son jusqu'à elle ; la section joue la copie. Rend
    ``[(uid, clé du clip neuf)]``. L'original ne bouge pas : les autres
    sections le jouent toujours."""
    if not 0 <= int(index) < len(project.sections):
        raise ValueError(tr("section inconnue"))
    section = project.sections[int(index)]
    target = max(1, min(MAX_BARS, int(section.bars)))
    made = []
    for track in project.tracks:
        key = section.cells.get(track.uid)
        source = track.clip(key) if key else None
        if track.kind != "synth" or source is None or not source.events:
            continue
        clip = AtelierClip(key=next_key(track), bars=target,
                           events=[], origin=N_("montée"), parent=source.key)
        for start in range(0, target * STEPS_PER_BAR, source.steps):
            for event in source.events:
                if event.start + start < target * STEPS_PER_BAR:
                    clip.events.append(dataclasses.replace(
                        event, start=event.start + start))
        clip.events = variation.clean_part(clip.events, clip.steps,
                                           mono=track.mono)
        top = current_value(track, param)
        clip.automation = copy.deepcopy(source.automation)
        clip.automation[param] = automation.shape_nodes(
            "montée", clip.steps, top - int(depth), top, param)
        track.clips.append(clip)
        section.cells[track.uid] = clip.key
        made.append((track.uid, clip.key))
    return made


def transpose_clip(project: Project, uid: int, key: str,
                   semitones: int) -> int:
    """Déplace toutes les notes d'un clip de synthé de ``semitones``
    demi-tons — une octave vaut douze. Rend le nombre de notes déplacées.

    ``ValueError`` si une note sortirait de l'étendue MIDI (0 à 127) : le
    clip reste alors tel quel.
    """
    track, clip = _editable_clip(project, uid, key)
    if track.is_drums or clip.pattern is not None:
        raise ValueError(tr("une batterie ne se transpose pas"))
    shift = int(semitones)
    if not clip.events or not shift:
        return 0
    notes = [int(e.note) + shift for e in clip.events]
    if min(notes) < 0 or max(notes) > 127:
        raise ValueError(tr("les notes sortiraient de l'étendue du clavier"))
    for event, note in zip(clip.events, notes):
        event.note = note
    return len(notes)


def _next_level(velocity: int) -> int:
    """La force suivante d'un coup : fort, moyen, doux, puis fort."""
    for level in LEVELS:
        if int(velocity) > level:
            return level
    return LEVELS[0]


def accent_hit(project: Project, uid: int, key: str, row: str,
               step: int) -> int | None:
    """Change la force du coup de la case ``step`` de la rangée ``row`` :
    fort, moyen, doux, puis fort de nouveau (:data:`LEVELS`). Rend la force
    posée, ou ``None`` s'il n'y a pas de coup à cette case."""
    _track, clip = _editable_clip(project, uid, key)
    if clip.pattern is None:
        return None
    hits = [s for s in clip.pattern.tracks.get(str(row), [])
            if rhythm.cell(s) == int(step)]
    if not hits:
        return None
    level = _next_level(max(int(s.velocity) for s in hits))
    for hit in hits:
        hit.velocity = level
    return level


def accent_note(project: Project, uid: int, key: str, note: int,
                step: int) -> int | None:
    """Change la force de la note de hauteur ``note`` qui sonne à la case
    ``step`` — fort, moyen, doux. Rend la force posée, ou ``None`` si la
    case est vide."""
    track, clip = _editable_clip(project, uid, key)
    if track.is_drums or clip.pattern is not None:
        return None
    touched = [e for e in clip.events if int(e.note) == int(note)
               and float(e.start) <= int(step)
               < float(e.start) + float(e.length)]
    if not touched:
        return None
    level = _next_level(max(int(e.velocity) for e in touched))
    for event in touched:
        event.velocity = level
    return level


def _apply_condition(items, condition: conditions.Condition) -> None:
    for item in items:
        item.probability = int(condition.probability)
        item.iterance = int(condition.iterance)
        item.fill = int(condition.fill)


def set_hit_condition(project: Project, uid: int, key: str, row: str,
                      step: int, condition: conditions.Condition) -> bool:
    """Pose une condition (:mod:`.conditions`) sur le coup de la case
    ``step`` de la rangée ``row`` : une probabilité, une itération (« 1 sur
    2 ») ou un remplissage — une seule à la fois, comme dans un morceau
    c1.2. Rend faux s'il n'y a pas de coup à cette case."""
    _track, clip = _editable_clip(project, uid, key)
    if clip.pattern is None:
        return False
    hits = [s for s in clip.pattern.tracks.get(str(row), [])
            if rhythm.cell(s) == int(step)]
    _apply_condition(hits, condition)
    return bool(hits)


def set_note_condition(project: Project, uid: int, key: str, note: int,
                       step: int, condition: conditions.Condition) -> bool:
    """Pose une condition sur la note de hauteur ``note`` qui sonne à la
    case ``step``. Rend faux si la case est vide."""
    track, clip = _editable_clip(project, uid, key)
    if track.is_drums or clip.pattern is not None:
        return False
    touched = [e for e in clip.events if int(e.note) == int(note)
               and float(e.start) <= int(step)
               < float(e.start) + float(e.length)]
    _apply_condition(touched, condition)
    return bool(touched)


def condition_at(project: Project, uid: int, key: str, target, step: int
                 ) -> conditions.Condition | None:
    """La condition de la note — rangée ``target`` d'une batterie, hauteur
    ``target`` d'un synthé — qui sonne à la case ``step`` ; ``None`` si la
    case est vide."""
    track = project.track(uid)
    clip = track.clip(key) if track is not None else None
    if clip is None:
        return None
    if clip.pattern is not None:
        found = [s for s in clip.pattern.tracks.get(str(target), [])
                 if rhythm.cell(s) == int(step)]
    else:
        found = [e for e in clip.events if int(e.note) == int(target)
                 and float(e.start) <= int(step)
                 < float(e.start) + float(e.length)]
    return conditions.of(found[0]) if found else None


def clip_conditions(clip: AtelierClip) -> int:
    """Combien de notes du clip portent une condition."""
    return sum(1 for item in clip_items(clip)
               if conditions.has_condition(
                   item[1] if isinstance(item, tuple) else item))


def set_cell(project: Project, section_index: int, uid: int,
             key: str | None) -> None:
    """Le clip que la piste joue dans la section ; ``None`` : silence."""
    section = project.sections[int(section_index)]
    if key is None:
        section.cells.pop(uid, None)
        return
    track = project.track(uid)
    if track is None or track.clip(key) is None:
        raise ValueError(tr("clip inconnu"))
    section.cells[uid] = key


def add_section(project: Project, name: str, bars: int = 16,
                index: int | None = None) -> AtelierSection:
    """Une section neuve ; elle reprend les clips de la précédente."""
    section = AtelierSection(name=name or tr("Section"),
                             kind=sketch.section_kind(name), bars=max(1, int(bars)))
    position = len(project.sections) if index is None else max(
        0, min(len(project.sections), int(index)))
    if position:
        section.cells = dict(project.sections[position - 1].cells)
    project.sections.insert(position, section)
    return section


def remove_section(project: Project, index: int) -> None:
    if 0 <= int(index) < len(project.sections):
        del project.sections[int(index)]


def move_section(project: Project, index: int, offset: int) -> int:
    """Déplace une section ; rend sa nouvelle place."""
    index = int(index)
    target = max(0, min(len(project.sections) - 1, index + int(offset)))
    if 0 <= index < len(project.sections) and target != index:
        section = project.sections.pop(index)
        project.sections.insert(target, section)
    return target


def duplicate_section(project: Project, index: int) -> int:
    """Ajoute, juste après la section ``index``, sa copie : même durée,
    mêmes clips, et son nom numéroté (« Refrain », « Refrain 2 »…). Rend la
    place de la copie.

    La copie d'une section du morceau d'origine est une section **neuve** :
    compléter le morceau lui donnera un numéro libre.
    """
    index = int(index)
    if not 0 <= index < len(project.sections):
        raise ValueError(tr("section inconnue"))
    source = project.sections[index]
    base = re.sub(r"\s+\d+$", "", tr(source.name)).strip() or tr("Section")
    taken = {tr(s.name).casefold() for s in project.sections}
    number = 2
    while ("%s %d" % (base, number)).casefold() in taken:
        number += 1
    twin = AtelierSection(name="%s %d" % (base, number), kind=source.kind,
                          bars=int(source.bars), cells=dict(source.cells))
    project.sections.insert(index + 1, twin)
    return index + 1


# --------------------------------------------------------------------------- #
# La batterie, à la main
# --------------------------------------------------------------------------- #

def _drum_clip(project: Project, uid: int, key: str) -> AtelierClip:
    track = project.track(uid)
    clip = track.clip(key) if track is not None else None
    if clip is None or not track.is_drums:
        raise ValueError(tr("clip inconnu"))
    if clip.pattern is None:
        clip.pattern = rhythm.Pattern(name="", steps=clip.steps)
    return clip


def toggle_hit(project: Project, uid: int, key: str, row: str, step: int,
               velocity: int = 100) -> bool:
    """Ajoute ou retire un coup dans un clip de batterie, à la case ``step``
    de la rangée ``row``. Rend vrai si le coup y est désormais.

    Un coup décalé par un groove compte pour la case d'où il vient : le
    retirer se fait en cliquant là où la grille le montre.
    """
    clip = _drum_clip(project, uid, key)
    step = int(step)
    if not 0 <= step < clip.steps:
        raise ValueError(tr("case hors du clip"))
    hits = clip.pattern.tracks.setdefault(str(row), [])
    present = [s for s in hits if rhythm.cell(s) == step]
    for hit in present:
        hits.remove(hit)
    if not present:
        hits.append(rhythm.Step(pos=step, velocity=max(1, min(100,
                                                              int(velocity)))))
        hits.sort(key=lambda s: float(s.pos))
    return not present


def toggle_note(project: Project, uid: int, key: str, note: int, step: int,
                length: float = 2.0, velocity: int = 90) -> bool:
    """Ajoute ou retire une note dans un clip de synthé, à la case ``step``
    de la hauteur ``note``. Rend vrai si une note y est désormais.

    Un clic sur une note la retire, où qu'on la touche. Une note neuve dure
    une croche (``length`` pas), raccourcie s'il le faut pour ne pas
    chevaucher la suivante de même hauteur — le Deluge ignore une note qui
    chevauche la précédente sur sa rangée. Sur une piste monophonique (CV),
    les notes qu'elle recouvre sont retirées.
    """
    track = project.track(uid)
    clip = track.clip(key) if track is not None else None
    if clip is None or track.is_drums or clip.pattern is not None:
        raise ValueError(tr("clip inconnu"))
    step, note = int(step), int(note)
    if not 0 <= step < clip.steps or not 0 <= note <= 127:
        raise ValueError(tr("case hors du clip"))
    touched = [e for e in clip.events if int(e.note) == note
               and float(e.start) <= step < float(e.start) + float(e.length)]
    if touched:
        for event in touched:
            clip.events.remove(event)
        return False
    end = min(float(step) + max(0.25, float(length)), float(clip.steps))
    for event in clip.events:
        if int(event.note) == note and step < float(event.start) < end:
            end = float(event.start)
    if track.mono:
        clip.events[:] = [e for e in clip.events
                          if float(e.start) + float(e.length) <= step
                          or float(e.start) >= end]
    clip.events.append(NoteEvent(start=float(step), length=end - step,
                                 note=note,
                                 velocity=max(1, min(100, int(velocity)))))
    clip.events.sort(key=lambda e: (float(e.start), int(e.note)))
    return True


#: La plus courte note qu'on puisse laisser en la raccourcissant, en pas.
SHORTEST_NOTE = 0.25


def _synth_clip(project: Project, uid: int, key: str
                ) -> tuple[AtelierTrack, AtelierClip]:
    """La piste et son clip de notes ; ``ValueError`` pour une batterie ou
    un clip inconnu."""
    track = project.track(uid)
    clip = track.clip(key) if track is not None else None
    if clip is None or track.is_drums or clip.pattern is not None:
        raise ValueError(tr("clip inconnu"))
    return track, clip


def _note_in_cell(clip: AtelierClip, note: int, step: int):
    """La note de hauteur ``note`` présente dans la case ``step`` : celle
    qui y part, sinon celle qui y sonne encore. Une note hors de la grille
    — partie à 2,37 pas — est dans la case 2 dès son départ."""
    step = int(step)
    found = [e for e in clip.events if int(e.note) == int(note)
             and float(e.start) < step + 1
             and float(e.start) + float(e.length) > step]
    if not found:
        return None
    starting = [e for e in found if float(e.start) >= step]
    return min(starting or found, key=lambda e: float(e.start))


def _room_after(track: AtelierTrack, clip: AtelierClip, event, start: float,
                note: int) -> float:
    """Jusqu'où peut durer une note partie à ``start`` : la fin du clip, ou
    le départ de la note suivante de même hauteur — de la note suivante tout
    court sur une piste à une voix, qui n'en tient qu'une."""
    limit = float(clip.steps)
    for other in clip.events:
        if other is event or not start < float(other.start) < limit:
            continue
        if track.mono or int(other.note) == int(note):
            limit = float(other.start)
    return limit


def move_note(project: Project, uid: int, key: str, note: int, step: int,
              to_note: int, to_step: int) -> NoteEvent | None:
    """Déplace la note de hauteur ``note`` présente dans la case ``step`` :
    son départ avance de ``to_step − step`` pas entiers — une note hors de
    la grille garde son écart —, sa hauteur devient ``to_note``. Rend la
    note, ou ``None`` si rien ne bouge.

    Elle reste dans le clip (premier pas, dernier pas, hauteurs 0 à 127) ;
    sa durée est gardée, coupée à la fin du clip et au départ de la note
    suivante de même hauteur. Elle ne se pose pas **dans** une autre note de
    sa hauteur : le Deluge ignorerait la seconde. Sur une piste à une voix,
    les notes qu'elle recouvre sont retirées, comme quand on en pose une.
    """
    track, clip = _synth_clip(project, uid, key)
    event = _note_in_cell(clip, note, step)
    if event is None:
        return None
    start = float(event.start)
    offset = start - math.floor(start)
    target = start + (int(to_step) - int(step))
    target = min(max(target, offset), float(clip.steps - 1) + offset)
    pitch = min(max(int(to_note), 0), 127)
    if target == start and pitch == int(event.note):
        return None
    for other in clip.events:
        if other is not event and int(other.note) == pitch \
                and float(other.start) <= target \
                < float(other.start) + float(other.length):
            return None
    # Sur une piste à une voix, ce qui suit sera retiré : seule la fin du
    # clip et les notes de sa hauteur la raccourcissent.
    limit = float(clip.steps)
    for other in clip.events:
        if other is not event and int(other.note) == pitch \
                and target < float(other.start) < limit:
            limit = float(other.start)
    event.start, event.note = target, pitch
    event.length = min(float(event.length), limit - target)
    if track.mono:
        end = target + float(event.length)
        clip.events[:] = [e for e in clip.events if e is event
                          or float(e.start) + float(e.length) <= target
                          or float(e.start) >= end]
    clip.events.sort(key=lambda e: (float(e.start), int(e.note)))
    return event


def resize_note(project: Project, uid: int, key: str, note: int, step: int,
                length: float) -> NoteEvent | None:
    """Donne ``length`` pas à la note de hauteur ``note`` présente dans la
    case ``step`` — un quart de pas au moins, et jamais au-delà de la fin
    du clip ni du départ de la note suivante de même hauteur (de la note
    suivante, sur une piste à une voix). Rend la note, ou ``None`` s'il n'y
    en a pas là ou si sa durée ne change pas."""
    track, clip = _synth_clip(project, uid, key)
    event = _note_in_cell(clip, note, step)
    if event is None:
        return None
    start = float(event.start)
    room = _room_after(track, clip, event, start, int(event.note)) - start
    wanted = min(max(SHORTEST_NOTE, float(length)), room)
    if wanted == float(event.length):
        return None
    event.length = wanted
    return event


def set_note_velocity(project: Project, uid: int, key: str, note: int,
                      step: int, velocity: int) -> int | None:
    """Pose une force exacte, de 1 à 100, sur la note de hauteur ``note``
    présente dans la case ``step``. Rend la force posée, ou ``None`` s'il
    n'y a pas de note là."""
    _track, clip = _synth_clip(project, uid, key)
    event = _note_in_cell(clip, note, step)
    if event is None:
        return None
    event.velocity = max(1, min(100, int(velocity)))
    return event.velocity


def groove_clip(project: Project, uid: int, key: str, groove: str,
                swing: float = 0.0) -> AtelierClip:
    """Pose un groove — et un swing de 0 à 1 — sur un clip de batterie.

    Toujours depuis le motif droit : un second groove remplace le premier
    au lieu de s'y ajouter. Les coups ajoutés à la main restent.
    """
    clip = _drum_clip(project, uid, key)
    pattern = rhythm.apply_groove(rhythm.straighten(clip.pattern),
                                  groove or "droit", 1.0)
    if swing and float(swing) > 0:
        pattern = rhythm.swing(pattern, float(swing))
    pattern.name = clip.pattern.name
    clip.pattern = pattern
    return clip


def add_euclid(project: Project, uid: int, key: str, pulses: int,
               steps: int = 16, rotation: int = 0, row: str = "") -> str:
    """Ajoute à un clip de batterie une rangée euclidienne : ``pulses`` coups
    répartis au mieux sur ``steps`` pas, répétés sur toute la longueur du
    clip. Rend le nom de la rangée — « E(5,16) » à défaut d'un autre.

    Sur la carte, une rangée que le kit n'a pas reçoit une percussion de la
    bibliothèque (:func:`songwriter.drum_kit_for`).
    """
    clip = _drum_clip(project, uid, key)
    steps = max(1, int(steps))
    cells = rhythm.euclid(max(0, int(pulses)), steps, int(rotation) % steps)
    name = row or ("E(%d,%d)" % (int(pulses), steps)
                   + ("+%d" % (int(rotation) % steps) if int(rotation) % steps
                      else ""))
    hits = []
    for offset in range(0, clip.steps, steps):
        for index, on in enumerate(cells):
            if on and offset + index < clip.steps:
                hits.append(rhythm.Step(pos=offset + index, velocity=100))
    clip.pattern.tracks[name] = hits
    return name


# --------------------------------------------------------------------------- #
# La structure : du clip au morceau
# --------------------------------------------------------------------------- #

#: Variation de la batterie selon le rôle de la section.
_DRUM_FOR_KIND = {"intro": "légère", "fin": "légère", "cassure": "cassure",
                  "pic": "ornements"}


def default_sections(project: Project, template=None
                     ) -> list[AtelierSection]:
    """La structure du genre (:data:`sketch.ARRANGEMENTS`), remplie —
    ou celle de ``template``, ``((nom, mesures), …)``.

    Chaque section reçoit les parties que son rôle appelle — l'intro sans
    basse, la cassure sans grosse caisse, le sommet avec tout — et la
    batterie y joue la variation qui convient (légère, cassure, ornée). Un
    second sommet fait répondre la mélodie et relance la basse : le morceau
    se développe au lieu de se répéter.
    """
    plan = sketch.plan(project.style.genre, melody=True, template=template)
    created: dict[tuple[int, str], str] = {}

    def variant(track: AtelierTrack, how: str) -> str:
        cle = (track.uid, how)
        if cle not in created:
            base = track.clips[0].key
            clip = vary_clip(project, track.uid, base, how,
                             seed=random.Random(f"{project.style.seed}|"
                                                f"{track.uid}|{how}")
                             .randrange(1 << 30))
            created[cle] = clip.key
        return created[cle]

    peaks = 0
    sections: list[AtelierSection] = []
    for planned in plan:
        section = AtelierSection(name=planned.name, kind=planned.kind,
                                 bars=int(planned.bars))
        if planned.kind == "pic":
            peaks += 1
        for track in project.tracks:
            if not track.clips:
                continue
            first = track.clips[0].key
            if track.is_drums:
                if "Batterie" in planned.parts or \
                        "Batterie légère" in planned.parts \
                        or planned.kind == "cassure":
                    how = _DRUM_FOR_KIND.get(planned.kind)
                    section.cells[track.uid] = variant(track, how) if how \
                        else first
                continue
            if track.part not in planned.parts:
                continue
            key = first
            if planned.kind == "pic" and peaks >= 2:
                if track.part == "Mélodie":
                    key = variant(track, "réponse")
                elif track.part == "Basse":
                    key = variant(track, "plus")
            section.cells[track.uid] = key
        sections.append(section)
    return sections


#: La marge de départ d'un morceau composé ici, en dB — la sortie de sa
#: console (:class:`.mixer.Master`). L'application écrit ses notes à 80 ou
#: 90 % ; la machine pose les siennes à 50 % (la vélocité 64), et son câble
#: « vélocité → volume » met une dizaine de décibels entre les deux. Mesuré
#: sur 44 compositions, deux par genre : leur section la plus pleine sort
#: de 6 à 13 dB au-dessus du plafond, 9,8 en médiane. Sans marge, le
#: limiteur du studio écraserait chaque écoute ; avec elle, un morceau
#: composé s'entend au niveau où l'atelier le faisait entendre avant le
#: chantier 2 (son brouillon : −16 LUFS).
START_MARGIN_DB = -12.0


def starting_mix() -> Mix:
    """La console d'un morceau composé ici : au neutre, à sa marge près
    (:data:`START_MARGIN_DB`)."""
    mix = Mix()
    mix.master.gain = START_MARGIN_DB
    return mix


def new_project(style: Style, kinds: dict[str, str] | None = None, *,
                sd=None, lib=None, structure: bool = True) -> Project:
    """Un projet prêt à écouter : une progression, une piste par partie,
    un premier clip chacune, et la structure du genre.

    :param kinds: partie -> nature de piste (``{"Basse": "midi"}`` pour
        jouer la basse sur un synthé extérieur) ; par défaut, un kit et des
        synthés — batterie, basse, accords, mélodie, et l'arpège si le genre
        en a l'habitude.
    """
    project = Project(style=style)
    project.mix = starting_mix()
    project.progression = _progression(style)
    wanted = ["Batterie", "Basse", "Accords", "Mélodie"]
    if accomp.genre_styles(style.genre)[2]:
        wanted.insert(3, "Arpège")
    channel = {"midi": 1, "cv": 1}
    for part in wanted:
        kind = (kinds or {}).get(part, "kit" if part == "Batterie"
                                 else "synth")
        if part not in parts_for_kind(kind):
            continue
        number = channel.get(kind, 1)
        if kind in channel:
            channel[kind] = number + 1
        add_track(project, kind, part, channel=number, sd=sd, lib=lib)
    if structure:
        project.sections = default_sections(project)
    return project


# --------------------------------------------------------------------------- #
# Les sons
# --------------------------------------------------------------------------- #

def regenerate_sound(project: Project, uid: int,
                     seed: int | None = None) -> None:
    """Un autre son du même style pour un synthé."""
    track = project.track(uid)
    if track is None or track.kind != "synth":
        return
    new_seed = int(seed if seed is not None
                   else random.randrange(1 << 30))
    track.options, track.preset = _sound_for(project.style, track.part,
                                             new_seed)
    track.edited = False
    keep_level(track)


def sound_variations(project: Project, uid: int, n: int = 8,
                     seed: int | None = None) -> list[synthgen.Variant]:
    """Variantes du son d'un synthé, **dans le style** : un aspect tiré à
    nouveau ou un curseur poussé (:func:`synthgen.style_variations`).

    Un son retouché à la main garde ses retouches dans chaque variante
    (:func:`.soundedit.carry_edits`) : la variante lui change ce qu'elle
    change au son généré, et rien d'autre. Celle que les retouches rendent
    identique au son — la coupure déjà au maximum pour « Plus brillant » —
    est écartée, et la suivante prend sa place."""
    track = project.track(uid)
    if track is None or track.options is None:
        return []
    def prepare(sound) -> None:
        _arp_off(sound)
        _level_sound(sound, track.level)

    if not track.edited or track.preset is None:
        out = synthgen.style_variations(track.options, n, seed=seed)
        for variant in out:
            prepare(variant.preset.sound)
        return out
    return synthgen.edited_variations(track.options, track.preset.sound, n,
                                      seed=seed, prepare=prepare)


def adopt_sound(project: Project, uid: int,
                choice: synthgen.Variant) -> None:
    """La piste prend le son d'une variante — et les retouches qu'elle
    porte."""
    track = project.track(uid)
    if track is None:
        return
    track.options = choice.options
    track.preset = choice.preset
    track.edited = choice.retouched
    keep_level(track)


def edit_sound(project: Project, uid: int, sound) -> bool:
    """La piste prend le son ``sound``, retouché à la main
    (:mod:`.soundedit`). Seule une piste neuve de synthé se retouche : le
    son d'une piste du morceau d'origine lui appartient, et compléter le
    morceau ne réécrit rien de ce qu'il contient."""
    track = project.track(uid)
    if (track is None or track.kind != "synth" or track.preset is None
            or track.existing is not None):
        return False
    preset = copy.deepcopy(track.preset)
    preset.sound = copy.deepcopy(sound)
    if sound.name:
        preset.name = sound.name
    track.preset = preset
    track.edited = True
    if track.level is not None:
        # Le volume réglé dans l'éditeur devient celui de la piste.
        track.level = track_volume(track)
    return True


# --------------------------------------------------------------------------- #
# Le volume d'une piste
# --------------------------------------------------------------------------- #

#: Le volume d'un kit qui n'en dit rien : celui d'un morceau neuf
#: (``render.SONG_VOLUME``, le cran 35).
KIT_VOLUME = 0x3504F334


def track_volume(track: AtelierTrack) -> int | None:
    """Le volume de la piste, au cran de la machine (0 à 50) : celui du son
    d'un synthé, celui du kit d'une batterie. ``None`` quand la piste n'a
    pas de son à elle — MIDI, CV, batterie encore sans kit."""
    from .fixedpoint import to_display

    if track is None:
        return None
    if track.kind == "synth" and track.preset is not None:
        from . import soundedit

        return int(soundedit.value(track.preset.sound, "volume"))
    if track.kind == "kit" and track.kit is not None:
        raw = (track.kit.params or {}).get("volume", KIT_VOLUME)
        try:
            return int(to_display(int(raw)))
        except (TypeError, ValueError):
            return int(to_display(KIT_VOLUME))
    return None


def _level_sound(sound, level: int | None) -> None:
    if level is not None:
        from . import soundedit

        soundedit.set_value(sound, "volume", int(level))


def keep_level(track: AtelierTrack) -> None:
    """Rend à la piste le volume qu'on lui a choisi, après un changement de
    son : sans cela, « Autre son » défaisait l'équilibre du morceau."""
    from .fixedpoint import from_display

    if track is None or track.level is None:
        return
    level = max(0, min(50, int(track.level)))
    if track.kind == "synth" and track.preset is not None:
        _level_sound(track.preset.sound, level)
    elif track.kind == "kit" and track.kit is not None:
        track.kit.params["volume"] = from_display(level)


def set_track_volume(project: Project, uid: int, value: int) -> bool:
    """Règle le volume de la piste, au cran de la machine (0 à 50). Il
    s'entend à l'écoute et s'écrit avec le morceau ; il reste celui de la
    piste quand elle change de son. Une piste du morceau d'origine garde le
    sien : compléter un morceau n'en réécrit rien. Rend vrai si le volume a
    été posé."""
    track = project.track(uid)
    if track is None or track.existing is not None \
            or track_volume(track) is None:
        return False
    track.level = max(0, min(50, int(round(float(value)))))
    keep_level(track)
    return True


def describe_volume(track: AtelierTrack) -> str:
    """Ce que vaut le volume de la piste, en décibels sous le maximum —
    « −6,2 dB » —, ou ``""`` pour une piste sans volume."""
    from . import soundedit
    from .fixedpoint import from_display
    from .model import Sound

    level = track_volume(track)
    if level is None:
        return ""
    probe = Sound()
    probe.set_param("volume", from_display(level))
    return soundedit.describe(probe, "volume")


# --------------------------------------------------------------------------- #
# Écouter
# --------------------------------------------------------------------------- #

#: Mesures qu'une écoute de clip déroule au plus pour faire entendre ses
#: conditions (un « 1 sur 8 » sur un clip d'une mesure en demande huit).
CONDITION_BARS = 8


def clip_items(clip: AtelierClip) -> list:
    """Les notes d'un clip, une batterie en ``(rangée, coup)``."""
    if clip.pattern is not None:
        return [(name, hit) for name, hits in clip.pattern.tracks.items()
                for hit in hits]
    return list(clip.events)


def _condition_rng(project: Project, track: AtelierTrack,
                   clip: AtelierClip, salt="") -> random.Random:
    """Le hasard des probabilités d'un clip, pour l'écoute : le même d'un
    rendu à l'autre, pour qu'un geste ne rebatte pas toutes les cartes."""
    return random.Random("%s|%s|%s|%s" % (project.ident, track.uid, clip.key,
                                          salt))


def tile_clip(clip: AtelierClip, steps: int, rng=None, fill: bool = False
              ) -> tuple[list[NoteEvent], rhythm.Pattern | None]:
    """Le clip bouclé sur ``steps`` pas, chaque répétition ne jouant que ce
    que ses conditions laissent jouer (:func:`conditions.playing`) :
    ``(notes, motif)``. ``fill`` : le bouton FILL est tenu."""
    steps = max(1, int(steps))
    length = max(1, int(clip.pattern.steps if clip.pattern is not None
                        else clip.steps) or clip.steps)
    if clip.pattern is not None:
        out = rhythm.Pattern(name=clip.pattern.name, steps=steps,
                             ppq=clip.pattern.ppq)
        for name in clip.pattern.tracks:
            out.tracks[name] = []
        items = clip_items(clip)
        for repeat, offset in enumerate(range(0, steps, length)):
            for name, hit in conditions.playing(
                    items, repeat, rng, get=lambda item: item[1],
                    fill_held=fill, ending=offset + length >= steps):
                position = float(hit.pos) + offset
                if position < steps:
                    out.tracks[name].append(dataclasses.replace(
                        hit, pos=position,
                        grid=None if hit.grid is None
                        else int(hit.grid) + offset))
        return [], out
    events: list[NoteEvent] = []
    for repeat, offset in enumerate(range(0, steps, length)):
        for event in conditions.playing(clip.events, repeat, rng,
                                        fill_held=fill,
                                        ending=offset + length >= steps):
            start = event.start + offset
            if start < steps:
                events.append(dataclasses.replace(event, start=start))
    return events, None


def clip_parts(project: Project, uid: int, key: str
               ) -> tuple[dict, rhythm.Pattern | None, int]:
    """Ce qu'il faut pour écouter un clip seul : ``(parties, batterie,
    mesures)``.

    Un clip qui porte des conditions (:mod:`.conditions`) se déroule sur
    assez de répétitions pour qu'on les entende — deux pour du hasard, le
    plus petit commun multiple des itérations, :data:`CONDITION_BARS`
    mesures au plus : ``mesures`` est alors un multiple de la sienne."""
    track = project.track(uid)
    clip = track.clip(key) if track is not None else None
    if clip is None:
        return {}, None, 0
    repeats = conditions.cycle(
        [item[1] if isinstance(item, tuple) else item
         for item in clip_items(clip)],
        limit=max(1, CONDITION_BARS // max(1, int(clip.bars))))
    bars = int(clip.bars) * repeats
    events, pattern = tile_clip(clip, bars * STEPS_PER_BAR,
                                _condition_rng(project, track, clip))
    if track.is_drums:
        parts = Parts()
        if pattern is not None:
            parts.kits[track.uid] = pattern
        return parts, pattern, bars
    parts = Parts({_part_key(track): events})
    parts.add_curves(_part_key(track), clip_curves(clip,
                                                   bars * STEPS_PER_BAR))
    return parts, None, bars


def _part_key(track: AtelierTrack) -> str:
    # Deux pistes peuvent jouer la même partie : la clé d'écoute est unique.
    return "%s#%d" % (track.part, track.uid)


def section_parts(project: Project, index: int, max_bars: int = 8,
                  only=None, first: int = 0
                  ) -> tuple[dict, rhythm.Pattern | None, int]:
    """Un passage d'une section, toutes pistes ensemble : ``(parties,
    batterie, mesures)`` — son début, ou ``max_bars`` mesures à partir de
    la mesure ``first`` (0 : la première). Chaque clip boucle sur la durée
    écoutée.

    ``only`` — des ``uid`` de pistes — ne laisse sonner que celles-là : les
    pistes muettes ou hors du solo se taisent à l'écoute. Une mesure de
    départ au-delà de la section ramène à ses dernières mesures."""
    if not 0 <= int(index) < len(project.sections):
        return {}, None, 0
    section = project.sections[int(index)]
    total = max(1, int(section.bars))
    wanted = max(1, int(max_bars))
    first = max(0, int(first))
    if first >= total:
        first = max(0, total - wanted)
    bars = max(1, min(wanted, total - first))
    parts, drums = _mixed_parts(project, dict(section.cells), first + bars,
                                only)
    if first:
        parts, drums = _from_bar(parts, drums, first, bars)
    return parts, drums, bars


def _from_bar(parts: "Parts", drums: rhythm.Pattern | None, first: int,
              bars: int) -> tuple["Parts", rhythm.Pattern | None]:
    """Ne garde d'une écoute que ce qui commence à partir de la mesure
    ``first``, ramené au début. Une note tenue depuis avant n'y est pas :
    c'est le passage qu'on veut entendre, pas sa queue."""
    offset = first * STEPS_PER_BAR
    out = Parts()
    for key, events in parts.items():
        out[key] = [dataclasses.replace(e, start=float(e.start) - offset)
                    for e in events if float(e.start) >= offset]
    for key, curves in parts.automation.items():
        moved = {}
        for param, nodes in curves.items():
            # La valeur en vigueur au départ, puis les nœuds du passage.
            before = [node for node in nodes if node[0] <= offset]
            kept = [(step - offset, value) for step, value in nodes
                    if step > offset]
            if before:
                kept.insert(0, (0, max(before)[1]))
            moved[param] = kept
        out.add_curves(key, moved)
    def cut(pattern: rhythm.Pattern) -> rhythm.Pattern:
        kept_pattern = rhythm.Pattern(name=pattern.name,
                                      steps=bars * STEPS_PER_BAR,
                                      ppq=pattern.ppq)
        for name, hits in pattern.tracks.items():
            kept = [dataclasses.replace(
                        hit, pos=hit.pos - offset,
                        grid=None if hit.grid is None else hit.grid - offset)
                    for hit in hits if float(hit.pos) >= offset]
            if kept:
                kept_pattern.tracks[name] = kept
        return kept_pattern

    for uid, pattern in getattr(parts, "kits", {}).items():
        out.kits[uid] = cut(pattern)
    if drums is not None:
        drums = cut(drums)
    return out, drums


def context_parts(project: Project, uid: int, key: str,
                  section: int | None = None, max_bars: int = 8, only=None
                  ) -> tuple[dict, rhythm.Pattern | None, int, int]:
    """Un clip **avec le morceau** : ``(parties, batterie, mesures,
    section)``.

    Les autres pistes jouent ce qu'elles jouent dans la première section où
    le clip est placé ; s'il ne l'est nulle part, dans la section ``section``
    (celle qui est choisie dans la grille du morceau), à défaut la plus
    pleine. La
    durée est celle du plus long des clips entendus — chacun s'entend en
    entier —, ``max_bars`` au plus. La piste du clip sonne toujours, même
    hors de ``only``. Sans section, le clip joue seul (section -1).
    """
    track = project.track(uid)
    clip = track.clip(key) if track is not None else None
    if clip is None:
        return {}, None, 0, -1
    index = next((i for i, s in enumerate(project.sections)
                  if s.cells.get(uid) == key), -1)
    if index < 0 and section is not None \
            and 0 <= int(section) < len(project.sections):
        index = int(section)
    if index < 0:
        index = fullest_section(project)
    cells = dict(project.sections[index].cells) if index >= 0 else {}
    cells[uid] = key
    heard = None if only is None else set(only) | {uid}
    longest = int(clip.bars)
    for other in project.tracks:
        if heard is not None and other.uid not in heard:
            continue
        played = other.clip(cells.get(other.uid) or "")
        if played is not None:
            longest = max(longest, int(played.bars))
    bars = max(1, min(int(max_bars), longest))
    return _mixed_parts(project, cells, bars, heard) + (bars, index)


def _mixed_parts(project: Project, cells: dict, bars: int, only=None
                 ) -> tuple[dict, rhythm.Pattern | None]:
    """Les clips de ``cells`` (piste -> clé), bouclés sur ``bars`` mesures,
    leurs conditions jouées répétition par répétition, leur automation
    avec eux (:class:`Parts`)."""
    steps = bars * STEPS_PER_BAR
    parts = Parts()
    drums: rhythm.Pattern | None = None
    for track in project.tracks:
        if only is not None and track.uid not in only:
            continue
        key = cells.get(track.uid)
        clip = track.clip(key) if key else None
        if clip is None:
            continue
        rng = _condition_rng(project, track, clip)
        if track.is_drums and clip.pattern is not None:
            _events, looped = tile_clip(clip, steps, rng)
            # Le motif de la piste, pour elle seule ; et la batterie fondue
            # de toutes, pour qui s'en sert encore.
            parts.kits[track.uid] = looped
            if drums is None:
                drums = rhythm.Pattern(name=looped.name, steps=looped.steps,
                                       ppq=looped.ppq)
            for name, hits in looped.tracks.items():
                drums.tracks.setdefault(name, []).extend(hits)
            continue
        parts[_part_key(track)] = tile_clip(clip, steps, rng)[0]
        parts.add_curves(_part_key(track), clip_curves(clip, steps))
    return parts, drums


def fullest_section(project: Project) -> int:
    """La section où jouent le plus de pistes — la plus longue à égalité :
    celle qui donne le mieux l'idée du morceau. -1 sans section."""
    best, best_key = -1, None
    for index, section in enumerate(project.sections):
        playing = sum(1 for track in project.tracks
                      if section.cells.get(track.uid)
                      and track.clip(section.cells[track.uid]) is not None)
        key = (playing, int(section.bars), -index)
        if playing and (best_key is None or key > best_key):
            best, best_key = index, key
    return best


# --------------------------------------------------------------------------- #
# Le morceau entier, en audio (13 novembre 2026)
# --------------------------------------------------------------------------- #

def song_parts(project: Project, only=None
               ) -> tuple[dict, rhythm.Pattern | None, int]:
    """Le morceau entier, section après section : ``(parties, batterie,
    mesures)``. Dans chaque section, chaque clip boucle sur toute sa durée,
    ses conditions jouées tour par tour — leur hasard change d'une section
    à l'autre, comme sur la machine. ``only`` : les ``uid`` des pistes qui
    sonnent."""
    total = sum(int(s.bars) for s in project.sections)
    parts = Parts()
    drums: rhythm.Pattern | None = None
    offset = 0
    for number, section in enumerate(project.sections):
        steps = int(section.bars) * STEPS_PER_BAR
        for track in project.tracks:
            if only is not None and track.uid not in only:
                continue
            key = section.cells.get(track.uid)
            clip = track.clip(key) if key else None
            if clip is None:
                continue
            events, looped = tile_clip(
                clip, steps, _condition_rng(project, track, clip, number))
            if looped is not None:
                if drums is None:
                    drums = rhythm.Pattern(name="", steps=total
                                           * STEPS_PER_BAR)
                mine = parts.kits.get(track.uid)
                if mine is None:
                    mine = parts.kits[track.uid] = rhythm.Pattern(
                        name=looped.name, steps=total * STEPS_PER_BAR)
                for name, hits in looped.tracks.items():
                    moved = [dataclasses.replace(
                        hit, pos=float(hit.pos) + offset, grid=None)
                        for hit in hits]
                    drums.tracks.setdefault(name, []).extend(moved)
                    mine.tracks.setdefault(name, []).extend(moved)
                continue
            parts.setdefault(_part_key(track), []).extend(
                dataclasses.replace(e, start=e.start + offset)
                for e in events)
            parts.add_curves(_part_key(track),
                             clip_curves(clip, steps, offset))
        offset += steps
    # Une courbe ne déborde pas de sa section : là où le clip joué n'en
    # porte pas, le réglage reprend la valeur du son.
    offset = 0
    for section in project.sections:
        for track in project.tracks:
            curves = parts.automation.get(_part_key(track))
            clip = track.clip(section.cells.get(track.uid) or "")
            if not curves or clip is None:
                continue
            for param, nodes in curves.items():
                if param not in (clip.automation or {}):
                    nodes.append((float(offset), _static_raw(track, param)))
        offset += int(section.bars) * STEPS_PER_BAR
    for curves in parts.automation.values():
        for nodes in curves.values():
            nodes.sort(key=lambda node: node[0])
    return parts, drums, total


def _static_raw(track: AtelierTrack, param: str) -> int:
    """L'entier du réglage dans le son de la piste."""
    if track.preset is not None and param in track.preset.sound.params:
        return int(track.preset.sound.param(param))
    return automation.raw(param, current_value(track, param))


# --------------------------------------------------------------------------- #
# Un seul chemin d'écoute : les pistes brutes (25 novembre 2026)
# --------------------------------------------------------------------------- #
#
# Tout ce qui s'entend du projet — un clip, une section, le morceau, le
# fichier exporté — vient de là : chaque piste est rendue comme la page
# Morceaux rend celles d'un morceau de la carte (:mod:`.daw`, vérifié contre
# la machine), **avant** la sortie du Deluge, et c'est le moteur de mixage
# (:mod:`.mixer`) qui les mêle et passe le mélange par la sortie, une fois.
# Avant, la batterie passait par un autre calcul (un coup = un son joué
# 0,6 s, sorti seul) : jusqu'à 7 dB d'écart d'équilibre avec la machine.

@dataclass
class PassageTrack:
    """Une piste d'un passage à écouter : ses notes, son son."""

    uid: int
    label: str = ""
    kind: str = "synth"                 # "synth" ou "kit"
    key: str = ""                       # la clé de sa partie
    events: list = field(default_factory=list)
    curves: dict = field(default_factory=dict)
    sound: object | None = None
    pattern: object | None = None
    kit: object | None = None


@dataclass
class Passage:
    """Ce qu'il faut pour rendre, dans un fil, les pistes d'une écoute :
    des **copies** — on continue de dessiner pendant que le calcul tourne."""

    bpm: float = 120.0
    bars: int = 0
    #: ``(tonique, notes de la gamme)`` du morceau, pour les accords de
    #: l'arpégiateur.
    song_key: tuple | None = None
    tracks: list[PassageTrack] = field(default_factory=list)
    #: La piste dont le grave commande la pompe du mixage : la première
    #: batterie qui s'entend.
    source: int | None = None
    #: La réverbération du morceau — celle qu'il porte, réglée comme la
    #: sortie le veut (:mod:`.songmaster`).
    reverb: object | None = None
    #: Sa pompe, élue sur toutes les pistes du passage
    #: (:func:`.render.reverb_pump`) : chaque piste rendue seule la suit,
    #: comme la réverbération unique de la machine. ``None`` : elle ne pompe
    #: pas.
    reverb_pump: object | None = None


def passage(project: Project, parts, bars: int = 0) -> Passage:
    """Le passage que décrivent ``parts`` (:func:`section_parts`,
    :func:`clip_parts`, :func:`song_parts`…), prêt à partir dans un fil :
    notes, courbes, sons et kits y sont copiés."""
    from . import mixer, render, songwriter
    from . import strip as strip_

    def wanted(uid: int):
        """Ce que la tranche de la piste veut des réglages de la machine —
        rien pour une piste MIDI ou CV, qui sonne hors du Deluge (un
        brouillon d'avant converti peut en porter : ni l'écoute ni
        l'écriture ne les jouent)."""
        owner = project.track(uid)
        if owner is not None and owner.kind in ("midi", "cv"):
            return mixer.DelugeStrip()
        found = mix.strips.get(uid) if mix is not None else None
        return getattr(found, "deluge", None) or mixer.DelugeStrip()

    mix = getattr(project, "mix", None)
    sounds = listen_sounds(project)
    kits = getattr(parts, "kits", None) or {}
    curves = getattr(parts, "automation", None) or {}
    out = Passage(bpm=project.style.tempo(), bars=int(bars),
                  song_key=songwriter.key_of(project.style.root,
                                             project.style.scale),
                  reverb=songmaster.reverb_settings(
                      getattr(mix, "song", None) or songmaster.new(),
                      getattr(getattr(mix, "master", None), "deluge", None)))
    for track in project.tracks:
        key = _part_key(track)
        if track.is_drums:
            pattern = kits.get(track.uid)
            if pattern is None or not any(pattern.tracks.values()):
                continue
            kit = None
            if track.kit is not None:
                # Un kit dont ni les rangées ni le volume ne bougeront
                # sous le calcul.
                # … réglé comme sa tranche le veut (:mod:`.strip`).
                kit = strip_.applied(track.kit, wanted(track.uid))
            out.tracks.append(PassageTrack(
                track.uid, track_label(track), "kit", key,
                pattern=copy.deepcopy(pattern), kit=kit))
            if out.source is None:
                out.source = track.uid
        elif parts.get(key) and sounds.get(key) is not None:
            out.tracks.append(PassageTrack(
                track.uid, track_label(track), "synth", key,
                events=[_heard_note(e) for e in parts[key]],
                curves=copy.deepcopy(curves.get(key) or {}),
                # La copie réglée : ce que la tranche veut, sur le son.
                sound=strip_.applied(sounds[key], wanted(track.uid))))
    # Une tranche demande une pompe et aucune rangée de la batterie ne la
    # déclenche : la batterie source s'en charge (:func:`.strip.pump_source`)
    # — à l'écriture aussi (:func:`_armed_source`). Une pompe que le son
    # porte, la tranche n'y touchant pas, reste ce qu'elle est sur la
    # machine : sans rangée qui l'envoie, elle ne bat pas. La question se
    # pose au kit, pas aux coups du passage : une section sans coup de la
    # rangée qui envoie s'écoute comme le morceau écrit la jouera.
    if any((wanted(t.uid).duck or 0) > 0 for t in out.tracks) \
            and not any(row.sound.side_chain_send
                        for t in out.tracks
                        if t.kind == "kit" and t.kit is not None
                        for row in t.kit.rows):
        for t in out.tracks:
            if t.uid == out.source and t.kit is not None:
                t.kit = strip_.pump_source(t.kit)
    out.reverb_pump = render.reverb_pump(
        _reverberating(out), getattr(getattr(mix, "song", None),
                                     "reverb_compressor", None))
    return out


def _reverberating(passage_: Passage) -> list:
    """Ce qui peut envoyer vers la réverbération, dans l'ordre des pistes :
    le son d'un synthé — sauf si son envoi est automatisé —, l'étage d'un
    kit puis ses rangées (``getThingWithMostReverb``)."""
    out: list = []
    for track in passage_.tracks:
        if track.kind == "synth" and track.sound is not None:
            if "reverbAmount" not in (track.curves or {}):
                out.append(track.sound)
        elif track.kit is not None:
            out.append(track.kit)
            out.extend(row.sound for row in track.kit.rows
                       if getattr(row, "sound", None) is not None)
    return out


def sounding_tracks(parts) -> set[int]:
    """Les pistes (``uid``) qui ont quelque chose à jouer dans ``parts``
    (:func:`section_parts`, :func:`clip_parts`…) : celles dont la partie a
    des notes, celles dont le motif de batterie a des coups."""
    playing = {int(key.rsplit("#", 1)[1])
               for key, events in (parts or {}).items() if events}
    kits = getattr(parts, "kits", None) or {}
    return playing | {int(uid) for uid, pattern in kits.items()
                      if any(pattern.tracks.values())}


def _kit_rows(kit) -> dict:
    """Nom de piste d'un motif (en capitales) -> ``(rang, rangée)`` du
    kit : le nom de la rangée, ou celui que :func:`from_song` lui donne
    quand deux rangées portent le même (« SNARE », « SNARE 2 »)."""
    rows = list(getattr(kit, "rows", None) or [])
    labels = _unique([getattr(row, "name", "") or "" for row in rows])
    out: dict = {}
    for index, (label, row) in enumerate(zip(labels, rows)):
        out.setdefault(label.upper(), (index, row))
    return out


def _heard_note(event):
    """Une note telle que le morceau écrit la portera : sa vélocité
    (:func:`_heard_velocity`), son départ et sa longueur au tic près
    (:func:`.songwriter.events_to_rows`) — une note de 1,6 pas s'écrit 38
    tics. Sans cela, mêmes notes et mêmes réglages sonnaient jusqu'à un
    décibel autrement une fois écrits : la longueur d'une note entre dans
    la graine du hasard de sa voix (:func:`.render._voice_task`)."""
    from .songwriter import STEP

    start = round(float(event.start) * STEP) / float(STEP)
    length = max(1, int(round(float(event.length) * STEP))) / float(STEP)
    return dataclasses.replace(event, start=start, length=length,
                               velocity=_heard_velocity(event))


def _heard_velocity(item) -> int:
    """La force d'une note ou d'un coup à l'écoute, en pour-cent : celle que
    le fichier porte — ou portera (:func:`.songwriter.file_velocity`) —,
    arrondie comme le fait le chemin vérifié contre la machine
    (:mod:`.daw`). Le pour-cent de l'atelier, lui, est tronqué : 87 sur 127
    s'y lit 68 %, que la page Morceaux joue à 69 %."""
    from .songwriter import file_velocity

    return round(file_velocity(item) / 127.0 * 100)


def _hit_event(hit) -> NoteEvent:
    """Un coup de batterie en note à rendre : sa durée exacte quand il
    vient d'un morceau (``span``), son pas sinon."""
    length = float(max(1, int(hit.length)))
    span = float(getattr(hit, "span", 0.0) or 0.0)
    if span > 0 and max(1, int(round(span))) == int(hit.length):
        length = span
    return NoteEvent(float(hit.pos), length, 60, _heard_velocity(hit))


def _passage_hits(passage_: Passage) -> list[tuple[float, int]]:
    """Les coups de sidechain du passage entier, ``(secondes, force)`` :
    chaque note d'un son qui en envoie — une piste rendue seule en a besoin,
    ce qui la fait pomper joue sur une autre (:func:`.daw.sidechain_hits`)."""
    step_s = 60.0 / max(20.0, float(passage_.bpm)) / 4.0
    hits: list[tuple[float, int]] = []
    for track in passage_.tracks:
        if track.kind == "synth":
            send = int(getattr(track.sound, "side_chain_send", 0) or 0)
            if send:
                hits.extend((float(e.start) * step_s, send)
                            for e in track.events)
        elif track.kit is not None and track.pattern is not None:
            rows = _kit_rows(track.kit)
            for name, steps in track.pattern.tracks.items():
                found = rows.get(str(name).upper())
                send = int(getattr(getattr(found[1], "sound", None),
                                   "side_chain_send", 0) or 0) if found else 0
                if send:
                    hits.extend((float(s.pos) * step_s, send) for s in steps)
    hits.sort()
    return hits


def _raw_kit(track: PassageTrack, passage_: Passage, hits, sd, cache,
             should_stop, sr: int):
    """La piste brute d'une batterie : ses rangées par le calcul du
    firmware, fois l'étage du kit ; une rangée que le kit n'a pas — une
    piste euclidienne, un rôle sans échantillon — sonne quand même, par la
    batterie synthétisée."""
    import numpy as np

    from . import dsp, render

    rows = _kit_rows(track.kit) if track.kit is not None else {}
    parts: dict = {}
    sounds: dict = {}
    loose = []
    for name, steps in track.pattern.tracks.items():
        if not steps:
            continue
        found = rows.get(str(name).upper())
        if found is None:
            loose.append((name, steps))
            continue
        key = "kit#%d#%02d" % (track.uid, found[0])
        parts.setdefault(key, []).extend(_hit_event(hit) for hit in steps)
        sounds[key] = found[1].sound
    audio = None
    if parts:
        rendered = render.render_parts(
            parts, sounds, bpm=passage_.bpm, sr=sr, sd=sd,
            should_stop=should_stop, normalize=False, sidechain_hits=hits,
            cache=cache, output=False, song_key=passage_.song_key,
            split=True)
        if rendered is None:
            return None
        # Les rangées, puis l'étage du kit — son volume, ses filtres, son
        # égaliseur, son écho, sa pompe, sa place, son compresseur —, comme
        # la machine (:func:`.render.kit_stage`).
        dry, send, frames = rendered
        staged = render.kit_stage(track.kit, dry, send, passage_.bpm,
                                  hits=hits, reverb=passage_.reverb,
                                  pump=passage_.reverb_pump)
        audio = render._resampled(staged.T, frames) * dsp.OUTPUT_GAIN
    if loose:
        tempo = max(20.0, float(passage_.bpm))
        step_s = 60.0 / tempo / 4.0
        # Des mesures entières, puis 0,8 s de queue — comme les rangées du
        # kit (:func:`.accomp.total_steps`).
        last = max(float(hit.pos) for _name, steps in loose for hit in steps)
        bars = int(last // STEPS_PER_BAR) + 1
        frames = int((bars * STEPS_PER_BAR * step_s + 0.8) * sr)
        if audio is not None:
            frames = max(frames, audio.shape[0])
        extra = np.zeros((frames, 2))
        voices: dict = {}
        for name, steps in loose:
            for hit in steps:
                level = _heard_velocity(hit) // 5
                voice = voices.get((name, level))
                if voice is None:
                    voice = voices[(name, level)] = render.synth_drum(
                        name, sr, level / 20.0)
                start = int(float(hit.pos) * step_s * sr)
                end = min(frames, start + voice.shape[0])
                if end > start:
                    extra[start:end] += voice[:end - start]
        if audio is not None:
            extra[:audio.shape[0]] += audio
        audio = extra
    return audio


#: Ce que l'étage d'un kit lit hors de ses paramètres
#: (:func:`.render.kit_stage`).
_KIT_STAGE_FIELDS = ("lpf_mode", "hpf_mode", "filter_route", "mod_fx_type",
                     "mod_fx_current_param", "clipping_amount",
                     "delay_ping_pong", "delay_analog", "delay_sync_level",
                     "comp_attack", "comp_release", "comp_sync_level")


def _kit_stage_print(kit) -> tuple:
    """Les réglages de l'étage d'un kit qui ne sont pas dans ``params``."""
    if kit is None:
        return ()
    return (tuple(getattr(kit, name, None) for name in _KIT_STAGE_FIELDS),
            sorted((getattr(kit, "compressor", None) or {}).items()))


def _track_print(track: PassageTrack, passage_: Passage, hits,
                 sr: int) -> str:
    """L'empreinte de tout ce qui fait le son d'une piste brute : ses notes
    ou ses coups, son son ou son kit, ses courbes, le tempo, la gamme du
    morceau, et les coups de sidechain du passage — même sans câble, la
    réverbération d'un son les suit."""
    if track.kind == "kit":
        notes = sorted((str(name), e.start, e.length, e.velocity)
                       for name, steps in track.pattern.tracks.items()
                       for e in map(_hit_event, steps))
        content = (notes,
                   [(row.name, row.sound)
                    for row in getattr(track.kit, "rows", None) or []],
                   sorted((getattr(track.kit, "params", None) or {}).items()),
                   # L'étage du kit hors de ses paramètres : son
                   # compresseur, son écho, sa pompe, ses modes.
                   _kit_stage_print(track.kit))
    else:
        content = ([(float(e.start), float(e.length), int(e.note),
                     int(e.velocity)) for e in track.events],
                   track.sound, track.curves)
    return hashlib.sha1(pickle.dumps(
        (content, round(float(passage_.bpm), 6), passage_.song_key, hits,
         int(sr), passage_.reverb, passage_.reverb_pump),
        protocol=4)).hexdigest()


def raw_tracks(passage_: Passage, sd=None, cache=None, should_stop=None,
               progress=None, sr: int = 44100, store=None,
               only=None) -> dict | None:
    """Les pistes brutes d'un passage, ``{uid: (n, 2) float32}`` dans
    l'unité du moteur de mixage (1,0 = la pleine échelle de la sortie de la
    machine) : leur somme, passée par :func:`.dsp.output_stage`, est ce que
    jouerait le Deluge. Une piste qui n'a rien à jouer n'y est pas.

    ``cache`` : un dictionnaire gardé d'une écoute à l'autre. Une piste dont
    rien n'a changé (:func:`_track_print`) y reprend son tableau, tel quel ;
    dans une piste qui a changé, une partie ou une rangée inchangée reprend
    son rendu (:func:`.render.render_parts`). ``progress`` reçoit « Piste 2
    sur 5 : Basse ». ``None`` si l'arrêt est demandé.

    ``store(uid, audio)`` range ailleurs chaque piste qui vient d'être
    rendue — sur le disque, pour un morceau entier (:class:`SongTracks`) —
    et rend le tableau à garder à sa place. ``only`` : les seules pistes
    (``uid``) à rendre — les coups de sidechain restent ceux du passage
    entier.

    Les tableaux rendus ne s'écrivent pas : ils sont ceux du cache."""
    import numpy as np

    from . import dsp, render

    hits = _passage_hits(passage_)
    out: dict = {}
    total = len(passage_.tracks)
    for rank, track in enumerate(passage_.tracks, 1):
        if should_stop is not None and should_stop():
            return None
        if only is not None and track.uid not in only:
            continue
        if progress is not None:
            progress(tr("Piste %d sur %d : %s") % (rank, total, track.label))
        name = "piste#%d" % track.uid
        mark = _track_print(track, passage_, hits, sr) \
            if cache is not None else None
        known = cache.get(name) if cache is not None else None
        if known is not None and known[0] == mark:
            # Rien de ce qui fait son son n'a changé : la piste sert encore
            # — sans refaire sa réverbération ni la ramener à 44,1 kHz.
            out[track.uid] = known[1]
            continue
        if track.kind == "kit":
            audio = _raw_kit(track, passage_, hits, sd, cache, should_stop,
                             sr)
        else:
            audio = render.render_parts(
                {track.key: track.events}, {track.key: track.sound},
                bpm=passage_.bpm, sr=sr, sd=sd, should_stop=should_stop,
                normalize=False, sidechain_hits=hits,
                automation={track.key: track.curves} if track.curves
                else None, cache=cache, output=False,
                song_key=passage_.song_key, reverb=passage_.reverb,
                pump=passage_.reverb_pump)
            if audio is not None:
                audio = audio * dsp.OUTPUT_GAIN
        if audio is not None and audio.size:
            audio = np.array(audio, dtype=np.float32, order="C")
            if store is not None:
                audio = store(track.uid, audio)
            audio.flags.writeable = False
            out[track.uid] = audio
            if cache is not None:
                cache[name] = (mark, audio)
    # Arrêté pendant la dernière piste : rien de ce qui est fait ne se joue.
    if should_stop is not None and should_stop():
        return None
    return out


class CacheView(MutableMapping):
    """Une vue d'un cache de rendus qui y **lit tout** — chaque entrée
    porte son empreinte, que le rendu vérifie avant de la reprendre — mais
    n'**écrit que chez elle**, sous ``(préfixe, clé)`` dans le même
    dictionnaire : ce qu'elle rend ne chasse rien de ce que l'écoute garde.
    Elle lit d'abord ce qu'elle a rangé, puis le cache partagé.

    Servent ainsi : la mesure du guide (la section la plus pleine, quand la
    boucle en joue une autre — avant, l'une et l'autre refaisaient toutes
    leurs voix à chaque bouton), la copie qu'une proposition fait entendre,
    le rendu sans pompe (:func:`unpumped_tracks`). Vider le cache partagé
    vide la vue."""

    def __init__(self, shared, prefix: str) -> None:
        self._shared = shared
        self._prefix = str(prefix)

    def _own(self, key):
        return (self._prefix, key)

    def get(self, key, default=None):
        mine = self._shared.get(self._own(key))
        if mine is not None:
            return mine
        return self._shared.get(key, default)

    def __getitem__(self, key):
        found = self.get(key)
        if found is None:
            raise KeyError(key)
        return found

    def __contains__(self, key) -> bool:
        return self.get(key) is not None

    def __setitem__(self, key, value) -> None:
        self._shared[self._own(key)] = value

    def __delitem__(self, key) -> None:
        del self._shared[self._own(key)]

    def __iter__(self):
        return iter([key[1] for key in list(self._shared)
                     if isinstance(key, tuple) and len(key) == 2
                     and key[0] == self._prefix])

    def __len__(self) -> int:
        return sum(1 for _key in self)


def unpumped_tracks(passage_: Passage, sd=None, cache=None, should_stop=None,
                    sr: int = 44100) -> dict | None:
    """Les pistes du passage qui pompent, rendues sans leur pompe :
    ``{uid: (n, 2)}`` — rien quand rien ne pompe. Le guide y lit leur
    niveau (:func:`measure_mix`) : lu après la pompe, une basse se lisait
    cinq décibels trop bas, « l'équilibre » la remontait, et le grave se
    disputait de nouveau (décision 107 du chantier 2).

    ``cache`` : celui de l'écoute — les voix s'y reprennent, ce qui est
    rendu sans pompe s'y range à part (:class:`CacheView`). ``None`` si
    l'arrêt est demandé."""
    from . import mixer
    from . import strip as strip_

    if not _passage_hits(passage_):
        return {}
    silent = mixer.DelugeStrip(duck=0)
    tracks, pumping = [], set()
    for track in passage_.tracks:
        target = track.sound if track.kind == "synth" else track.kit
        if target is not None and strip_.carried(target, "duck") > 0:
            pumping.add(track.uid)
            track = dataclasses.replace(
                track, **{"sound" if track.kind == "synth" else "kit":
                          strip_.applied(target, silent)})
        tracks.append(track)
    if not pumping:
        return {}
    return raw_tracks(dataclasses.replace(passage_, tracks=tracks), sd=sd,
                      cache=CacheView(cache, "sans-pompe")
                      if cache is not None else None,
                      should_stop=should_stop, sr=sr, only=pumping)


def measure_mix(passage_: Passage, mix, sd=None, cache=None, roles=None,
                wet=None, audible=None, section: int = -1, bars: int = 0,
                should_stop=None):
    """La mesure du mélange pour le guide (:func:`.mixanalysis.measure`) :
    les pistes brutes du passage — celles de l'écoute, ``cache`` les
    garde —, passées par la console, le niveau de celles qui pompent lu
    avant leur pompe (:func:`unpumped_tracks`). ``None`` si rien ne sonne,
    ou si l'arrêt est demandé.

    La mesure lit le cache de l'écoute et range ses rendus à part
    (:class:`CacheView`) : la boucle peut jouer une autre section que la
    plus pleine, et l'une ne chasse pas l'autre."""
    from . import mixanalysis

    if cache is not None:
        cache = CacheView(cache, "guide")
    tracks = raw_tracks(passage_, sd=sd, cache=cache, should_stop=should_stop)
    if not tracks:
        return None
    unpumped = unpumped_tracks(passage_, sd=sd, cache=cache,
                               should_stop=should_stop)
    if unpumped is None:
        return None
    return mixanalysis.measure(
        tracks, mix, passage_.bpm, roles or {}, audible=audible,
        source=passage_.source, wet=wet, section=section, bars=bars,
        should_stop=should_stop, unducked=unpumped)


def song_passage(project: Project) -> Passage:
    """Le morceau entier, prêt à partir dans un fil : le passage
    (:func:`passage`) de toutes ses sections (:func:`song_parts`)."""
    parts, _drums, bars = song_parts(project)
    return passage(project, parts, bars)


def section_frames(project: Project, index: int, sr: int = 44100) -> int:
    """La trame du morceau entier où commence la section ``index`` — sa
    fin, au-delà de la dernière."""
    bars = sum(int(s.bars) for s in project.sections[:max(0, int(index))])
    return int(round(bars * 4 * 60.0 / project.style.tempo() * sr))


class _TrackCache(dict):
    """Le cache des pistes d'un morceau entier : il ne garde que les pistes
    finies. Les rendus intermédiaires — une partie, une rangée, une voix —
    pèseraient autant qu'elles, en mémoire."""

    def __setitem__(self, key, value) -> None:
        if str(key).startswith("piste#"):
            super().__setitem__(key, value)


class SongTracks:
    """Les pistes brutes du morceau entier, gardées d'une écoute à une
    mesure, d'une mesure à l'export : calculées une fois — une piste dont
    rien n'a changé n'est pas refaite —, rangées dans des fichiers et
    relues par tranches (``numpy.memmap``). Une piste de trois minutes pèse
    61 Mo : cinq pistes n'ont rien à faire en mémoire.

    ``folder`` : où ranger les fichiers ; à défaut, un dossier à elle dans
    le dossier temporaire, créé au premier rendu. :meth:`close` retire les
    fichiers."""

    PREFIX = "noctiluca-pistes-"

    def __init__(self, folder=None) -> None:
        from pathlib import Path

        self._given = Path(folder) if folder is not None else None
        self._folder = self._given
        self._cache = _TrackCache()
        self._files: dict[int, object] = {}
        #: Les fichiers à retirer dès que plus rien ne les lit.
        self._stale: list = []
        self._serial = 0
        #: Un rendu à la fois : l'écoute et la mesure ont chacune leur fil.
        self._lock = threading.Lock()

    @property
    def folder(self):
        """Le dossier des fichiers — ``None`` tant qu'il n'y en a pas."""
        return self._folder

    @classmethod
    def purge(cls, root=None, older: float = 86400.0) -> None:
        """Retire de ``root`` — le dossier temporaire, à défaut — les
        dossiers qu'une application arrêtée de force y a laissés : ceux
        d'il y a plus de ``older`` secondes."""
        import shutil
        import tempfile
        import time
        from pathlib import Path

        root = Path(root) if root is not None else Path(tempfile.gettempdir())
        for folder in root.glob(cls.PREFIX + "*"):
            try:
                if folder.is_dir() \
                        and time.time() - folder.stat().st_mtime > older:
                    shutil.rmtree(folder, ignore_errors=True)
            except OSError as exc:
                log.debug("restes non retirés (%s) : %s", folder, exc)

    def render(self, passage_: Passage, sd=None, should_stop=None,
               progress=None, sr: int = 44100) -> dict | None:
        """Les pistes de ``passage_`` — le morceau entier
        (:func:`song_passage`) —, ``{uid: (n, 2)}`` lues sur le disque ;
        ``None`` si l'arrêt est demandé (ce qui est fait reste fait)."""
        with self._lock:
            rendered = raw_tracks(passage_, sd=sd, cache=self._cache,
                                  should_stop=should_stop, progress=progress,
                                  sr=sr, store=self._keep)
            if rendered is not None:
                # Une piste qui n'est plus du morceau rend son fichier.
                for uid in [uid for uid in self._files
                            if uid not in rendered]:
                    self._stale.append(self._files.pop(uid))
                    self._cache.pop("piste#%d" % uid, None)
            self._purge()
            return rendered

    def _keep(self, uid: int, audio):
        """Écrit une piste dans son fichier, et la rend telle qu'on la
        relira."""
        import tempfile
        from pathlib import Path

        import numpy as np

        if self._folder is None:
            self.purge()
            self._folder = Path(tempfile.mkdtemp(prefix=self.PREFIX))
        # Le dossier a pu disparaître depuis — un nettoyage du dossier
        # temporaire, une autre fenêtre qui l'a pris pour des restes.
        self._folder.mkdir(parents=True, exist_ok=True)
        self._serial += 1
        path = self._folder / ("piste-%d-%d.f32" % (uid, self._serial))
        out = np.memmap(path, dtype=np.float32, mode="w+", shape=audio.shape)
        out[:] = audio
        out.flush()
        del out
        if uid in self._files:
            self._stale.append(self._files[uid])
        self._files[uid] = path
        return np.memmap(path, dtype=np.float32, mode="r", shape=audio.shape)

    def _purge(self) -> None:
        """Retire les fichiers que plus rien ne lit ; les autres attendent
        (sous Windows, un fichier lu ne se retire pas)."""
        kept = []
        for path in self._stale:
            try:
                path.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                kept.append(path)
        self._stale = kept

    def close(self) -> None:
        """Rend les fichiers. Ceux qu'un tableau lit encore attendent le
        rendu ou la fermeture suivante — au pire, le prochain lancement
        (:meth:`purge`)."""
        self._cache.clear()
        self._stale += list(self._files.values())
        self._files = {}
        self._purge()
        if self._given is None and self._folder is not None \
                and not self._stale:
            try:
                self._folder.rmdir()
            except OSError as exc:
                log.debug("dossier des pistes gardé : %s", exc)
            else:
                self._folder = None


def render_tracks(project: Project, sd=None, sr: int = 44100,
                  should_stop=None, progress=None) -> list | None:
    """Chaque piste du morceau entier : ``[(piste, audio)]``, les pistes
    brutes de :func:`raw_tracks` — leur somme est le mélange, avant la
    sortie. Une piste qui ne joue dans aucune section n'y est pas. ``None``
    si l'arrêt est demandé."""
    rendered = raw_tracks(song_passage(project), sd=sd,
                          should_stop=should_stop, progress=progress, sr=sr)
    if rendered is None:
        return None
    return [(track, rendered[track.uid]) for track in project.tracks
            if track.uid in rendered]


#: Les profondeurs du fichier fini, en bits ; et ce qu'on peut écrire de
#: ses pistes à côté de lui — rien, les pistes mixées, les pistes brutes.
EXPORT_BITS = (24, 16)
EXPORT_STEMS = ("", "mixed", "raw")
#: Le plafond d'une piste mixée, en dB : hors d'atteinte — son limiteur ne
#: retient rien, elle sort telle que sa tranche la rend.
_NO_CEILING = 60.0


@dataclass
class ExportResult:
    """Ce qu'un export a écrit : ses fichiers — le morceau d'abord, ses
    pistes ensuite — et la mesure du morceau tel qu'il est écrit.
    ``complete`` est faux quand l'arrêt est tombé pendant les pistes : le
    morceau est là, entier, ses pistes en partie."""

    files: list = field(default_factory=list)
    measure: object = None
    complete: bool = True


def _dithered(audio, bits: int):
    """``audio`` prêt à s'arrondir à ``bits`` bits. À 16 bits, un **bruit
    de dispersion** triangulaire d'un pas de part et d'autre : l'erreur
    d'arrondi devient un souffle constant, à −93 dB, au lieu d'une
    distorsion qui suit le son — une fin de note qui s'éteint ne grésille
    pas. À 24 bits le pas est à −138 dB : rien à ajouter.

    Le tirage est toujours le même : deux exports du même morceau donnent
    le même fichier."""
    import numpy as np

    if int(bits) != 16:
        return audio
    draw = np.random.default_rng(16)
    step = np.float32(1.0 / 32768.0)
    return audio + (draw.random(audio.shape, dtype=np.float32)
                    - draw.random(audio.shape, dtype=np.float32)) * step


def _stem_paths(target, tracks) -> list:
    """Le fichier de chaque piste, à côté du morceau : « NOM - Basse.wav »
    — un nom que tout disque accepte, numéroté quand deux pistes portent
    le même."""
    from .sdcard import safe_deluge_name

    names: list[str] = []
    for track in tracks:
        name = safe_deluge_name(track_label(track)) or tr("Piste")
        base, number = name, 2
        while name in names:
            name = "%s %d" % (base, number)
            number += 1
        names.append(name)
    return [target.with_name("%s - %s.wav" % (target.stem, name))
            for name in names]


def export_files(project: Project, path, stems: str = "", audible=None
                 ) -> list:
    """Les fichiers qu'écrirait :func:`export_master`, sans rien calculer :
    le morceau, puis — avec ``stems`` — une piste par fichier, pour chaque
    piste qui joue dans une section et qu'on n'a pas écartée. De quoi dire,
    avant d'écrire, ce qui serait remplacé."""
    from pathlib import Path

    target = Path(path)
    if not stems:
        return [target]
    kept = [track for track in project.tracks
            if any(s.cells.get(track.uid) for s in project.sections)
            and (audible is None or track.uid in audible)]
    return [target] + _stem_paths(target, kept)


#: Le nom de chaque module du master du fichier, dans une phrase.
_FILE_MODULES = {"clean": N_("nettoyer"), "eq": N_("égaliser"),
                 "dyn": N_("la dynamique"), "warmth": N_("la chaleur"),
                 "width": N_("la largeur"), "level": N_("le niveau")}


def file_contents(project: Project) -> str:
    """Ce que contient le fichier fini, en une phrase pour son plan : le
    mixage, la sortie du Deluge ou le mélange net, et les modules du master
    du fichier qui sont réglés (partie D)."""
    from . import mixer

    master = project.mix.master
    start = tr("la sortie du Deluge") if master.machine \
        else tr("le mélange net")
    neutral = mixer.AudioMaster()
    modules = [tr(_FILE_MODULES[module])
               for module, fields in mixer.MODULES.items()
               if any(getattr(master.audio, field) != getattr(neutral, field)
                      for field in fields)]
    if not modules:
        return tr("Contient : le mixage, %s, le master audio au neutre — le "
                  "limiteur seul.") % start
    return tr("Contient : le mixage, %s, le master audio — %s.") % (
        start, ", ".join(modules))


def export_master(project: Project, path, sd=None, bits: int = 24,
                  stems: str = "", audible=None, should_stop=None,
                  progress=None, store=None) -> ExportResult | None:
    """Écrit le **morceau fini** : mixé et masterisé par le moteur — le son
    même de l'écoute, et de la mesure de l'étape Masteriser — en WAV de
    ``bits`` bits (24, ou 16 avec un bruit de dispersion), 44,1 kHz, à
    ``path``.

    ``stems`` écrit à côté une piste par fichier (« NOM - Basse.wav ») :
    ``"mixed"``, chacune passée par sa tranche et ses retours, à la marge
    de la console mais sans le mastering — leur somme est le mélange
    d'avant la sortie ; ``"raw"``, telles que le Deluge les calcule, avant
    la console. Ce sont des fichiers de travail, en 32 bits flottants :
    rien n'y écrête, et un DAW les lit.

    ``audible`` : les pistes qui y sont (``None`` : toutes) — une piste
    muette n'est pas dans le fichier. ``store`` : les pistes du morceau
    entier que l'appelant a déjà (:class:`SongTracks`) ; à défaut elles se
    calculent ici, et leurs fichiers sont rendus à la fin.

    Rien n'est écrit sur la carte ; chaque fichier s'écrit sous un nom
    provisoire, puis prend le sien. Rend ce qui est écrit — ``None`` si
    l'arrêt est demandé avant que le morceau le soit ; ``ValueError`` si
    rien ne sonne."""
    from pathlib import Path

    from . import mixer, wav

    if int(bits) not in EXPORT_BITS:
        raise ValueError(tr("un fichier fini s'écrit en 24 ou en 16 bits"))
    if stems not in EXPORT_STEMS:
        raise ValueError(tr("pistes séparées inconnues : %r") % (stems,))
    nothing = tr("aucune piste ne sonne : placez des clips dans les sections, "
                 "ou rendez une piste à l'écoute")
    target = Path(path)
    reserve = store if store is not None else SongTracks()
    tracks = None
    try:
        passage_ = song_passage(project)
        tracks = reserve.render(passage_, sd=sd, should_stop=should_stop,
                                progress=progress)
        if tracks is None:
            return None
        kept = [track for track in project.tracks if track.uid in tracks
                and (audible is None or track.uid in audible)]
        if not kept:
            raise ValueError(nothing)
        seen = [-1]

        def percent(part: float) -> None:
            # Une tranche de calcul dure 46 ms : cent annonces, pas quatre
            # mille.
            value = int(100 * part)
            if progress is not None and value != seen[0]:
                seen[0] = value
                progress(tr("Mixage du morceau : %d %%") % value)

        mastered = mixer.master_song(
            tracks, project.mix, passage_.bpm, audible=audible,
            source=passage_.source, should_stop=should_stop, progress=percent)
        if mastered is None:
            return None
        audio, measure = mastered
        if not math.isfinite(measure.integrated):
            raise ValueError(nothing)
        result = ExportResult(measure=measure)
        if progress is not None:
            progress(tr("Écriture de %s") % target.name)
        wav.write(target, _dithered(audio, bits), mixer.SR, bit_depth=bits)
        result.files.append(target)
        del audio, mastered
        if not stems:
            return result
        # Les pistes : chacune seule dans la console, la sortie réduite à sa
        # marge — ni sortie du Deluge, ni ton, ni colle, ni limiteur.
        alone = mixer.Mix(strips=project.mix.strips, song=project.mix.song,
                          master=mixer.Master(gain=project.mix.master.gain,
                                              machine=False,
                                              audio=mixer.AudioMaster(
                                                  ceiling=_NO_CEILING)))
        for track, out in zip(kept, _stem_paths(target, kept)):
            if should_stop is not None and should_stop():
                result.complete = False
                break
            if progress is not None:
                progress(tr("Écriture de %s") % out.name)
            if stems == "raw":
                stem = tracks[track.uid]
            else:
                stem = mixer.bounce(tracks, alone, bpm=passage_.bpm,
                                    audible={track.uid},
                                    source=passage_.source,
                                    should_stop=should_stop)
                if stem is None:
                    result.complete = False
                    break
            wav.write(out, stem, mixer.SR, bit_depth="float32")
            result.files.append(out)
            del stem
        return result
    finally:
        # Plus rien ne lit les pistes : la réserve faite ici rend ses
        # fichiers.
        tracks = None
        if store is None:
            reserve.close()


#: Ordre des rangées d'un kit quand rien d'autre ne le dit : celui des
#: rôles de la machine, de la grosse caisse aux percussions.
_DRUM_ORDER = ("Kick", "Snare", "Clap", "HatC", "HatO", "Rim", "TomL",
               "TomM", "TomH", "Crash", "Ride", "Shaker", "Cowbell", "Block",
               "Claves", "Tambourine", "ConL", "ConM", "ConH", "Guiro",
               "China", "Timpany")


def drum_rows(track: AtelierTrack) -> list[str]:
    """Pistes du motif dans l'ordre des rangées que la machine leur donne.

    MIDI Follow joue la rangée *n* d'un clip de kit avec la note
    « Kit Root Note » + *n* (36 d'usine) — la rangée 0 en bas. Pour une piste
    du morceau, c'est l'ordre de son premier clip ; pour un kit bâti ici,
    celui de ses rangées ; à défaut, l'ordre des rôles de la machine.
    """
    if track.existing and track.existing.get("rows"):
        return list(track.existing["rows"])
    names = sorted({n for c in track.clips if c.pattern is not None
                    for n in c.pattern.tracks},
                   key=lambda n: (_DRUM_ORDER.index(n)
                                  if n in _DRUM_ORDER else 99, n))
    kit = track.kit
    if kit is not None and getattr(kit, "rows", None):
        from .songwriter import drum_rows as kit_rows

        mapping = kit_rows(names, kit)
        ordered = [""] * len(kit.rows)
        for name, index in mapping.items():
            if 0 <= index < len(ordered) and not ordered[index]:
                ordered[index] = name
        return ordered + [n for n in names if n not in ordered]
    return names


def live_notes(project: Project, uid: int, key: str, kit_root: int = 36
               ) -> tuple[list[tuple[float, float, int, int]], int]:
    """Un clip en notes à jouer sur la machine : ``(notes, pas)``.

    Les notes sont ``(début, durée, note, vélocité 1-127)`` ; une batterie
    joue chaque rangée par sa note MIDI Follow (:func:`drum_rows`).
    """
    track = project.track(uid)
    clip = track.clip(key) if track is not None else None
    if clip is None:
        return [], 0
    notes: list[tuple[float, float, int, int]] = []
    if track.is_drums:
        order = drum_rows(track)
        for name, steps in (clip.pattern.tracks
                            if clip.pattern is not None else {}).items():
            if name not in order:
                continue
            note = int(kit_root) + order.index(name)
            for step in steps:
                notes.append((float(step.pos), max(0.5, float(step.length)),
                              note, max(1, min(127, int(step.velocity)
                                                * 127 // 100))))
    else:
        for event in clip.events:
            notes.append((float(event.start), float(event.length),
                          int(event.note),
                          max(1, min(127, int(event.velocity) * 127 // 100))))
    return notes, clip.steps


def listen_sounds(project: Project) -> dict:
    """Le son de chaque partie, pour :func:`render.render_parts` : celui de
    la piste, ou un son généré du style (piste MIDI ou CV, dont le vrai son
    est hors du Deluge)."""
    out = {}
    for track in project.tracks:
        if track.is_drums:
            continue
        preset = track.preset
        if preset is None:
            _opts, preset = _sound_for(project.style, track.part,
                                       int(project.style.seed) + track.uid)
        out[_part_key(track)] = preset.sound
    return out


# --------------------------------------------------------------------------- #
# Reporter le mixage sur le Deluge
# --------------------------------------------------------------------------- #

def _deluge_place(pan: float) -> tuple[float, float]:
    """Une place de la console, dite dans la loi du Deluge : ``(dB,
    place)``. La console place à puissance constante — la voie du côté
    choisi monte, jusqu'à +3 dB ; le Deluge laisse cette voie à l'unité et
    baisse l'autre, en ligne droite (``dsp.pan_amplitudes``). Le niveau à
    reporter est donc celui de la plus forte des deux voies, et la place,
    1 − la plus faible sur la plus forte (de −1 à +1)."""
    from . import mixer

    left, right = mixer.pan_gains(0.0, pan)
    strong, weak = max(left, right), min(left, right)
    if strong <= 0.0 or left == right:
        return 0.0, 0.0
    place = 1.0 - weak / strong
    return 20.0 * math.log10(strong), place if right > left else -place


@dataclass
class _Reported:
    """Ce que la console donne à une piste sur le Deluge : son volume (au
    cran de la machine — l'ancien, le neuf exact, et s'il butait au
    maximum), sa place (l'ancienne, la neuve), et les réglages de la
    machine que sa tranche change (:func:`.strip.changes`)."""

    track: AtelierTrack
    old: int
    exact: float
    capped: bool
    pan_old: int | None
    pan_new: int | None
    #: ``(bouton, avant, après)`` — :func:`.strip.changes`.
    machine: list = field(default_factory=list)
    #: Les réglages de la tranche, à poser sur le son écrit.
    settings: object | None = None
    #: Ce qui multiplie le volume et décale la place, en crans : de quoi
    #: reporter aussi une courbe (:func:`_curve_on`).
    factor: float = 1.0
    turn: int = 0

    @property
    def level(self) -> int:
        return int(round(self.exact))

    @property
    def changed(self) -> bool:
        return self.level != self.old or self.pan_new != self.pan_old \
            or bool(self.machine)


def _stage(track: AtelierTrack):
    """Ce que la tranche d'une piste règle : le son d'un synthé, le kit
    d'une batterie."""
    if track.kind == "synth":
        return track.preset.sound if track.preset is not None else None
    return track.kit


def strip_target(project: Project, uid):
    """Ce que règle sur le Deluge la tranche de la piste ``uid`` : le son
    d'un synthé — celui qu'on entend, même généré —, le kit d'une
    batterie ; ``None`` pour une piste MIDI ou CV, qui sonne ailleurs."""
    track = project.track(uid) if project is not None and uid is not None \
        else None
    if track is None or track.kind in ("midi", "cv"):
        return None
    if track.kind == "kit":
        return track.kit
    if track.preset is not None:
        return track.preset.sound
    return listen_sounds(project).get(_part_key(track))


def _reported(project: Project) -> list[_Reported]:
    """Chaque piste dont le morceau écrit porte le son — un synthé et son
    son, une batterie et son kit —, avec ce que la console en ferait sur
    le Deluge. Une piste MIDI ou CV sonne ailleurs ; une piste qui ne joue
    dans aucune section ne s'écrit pas."""
    from . import mixer, soundedit
    from . import strip as strip_
    from .fixedpoint import to_display

    out = []
    for track in project.tracks:
        level = track_volume(track)
        if level is None or not any(s.cells.get(track.uid)
                                    for s in project.sections):
            continue
        strip = project.mix.strips.get(track.uid) or mixer.Strip()
        shift = float(strip.gain) + float(project.mix.master.gain)
        more, place = _deluge_place(strip.pan)
        shift += more
        if track.kind == "synth":
            pan_old = int(soundedit.value(track.preset.sound, "pan"))
        else:
            # La place de l'étage du kit (:func:`.render.kit_stage`).
            pan_old = int(to_display(int((track.kit.params or {}).get(
                "pan", 0)), bipolar=True))
        turn = int(round(25.0 * place))
        pan_new = max(-25, min(25, pan_old + turn))
        # La loi du volume de la machine : (cran / 25)² — 40 dB par décade.
        factor = 0.0 if strip.gain <= mixer.GAIN_FLOOR \
            else 10.0 ** (shift / 40.0)
        wanted = level * factor
        settings = getattr(strip, "deluge", None) or mixer.DelugeStrip()
        out.append(_Reported(track, int(level), min(50.0, wanted),
                             wanted > 50.5, pan_old, pan_new,
                             strip_.changes(_stage(track), settings),
                             settings, factor, turn))
    return out


#: Le mot de chaque bouton de la tranche, dans le plan d'écriture.
_KNOB_WORDS = {
    "hpf": N_("passe-haut"), "bass": N_("grave"), "treble": N_("aigu"),
    "comp": N_("compression"), "duck": N_("pompe"),
    "reverb": N_("réverbération"), "echo": N_("écho"),
    "bass_freq": N_("fréquence du grave"),
    "treble_freq": N_("fréquence de l'aigu"), "comp_ratio": N_("taux"),
    "comp_attack": N_("attaque"), "comp_release": N_("relâche"),
    "echo_time": N_("temps de l'écho")}
#: Les boutons qui se disent dans leur unité, pas au cran.
_SPOKEN = ("comp_ratio", "comp_attack", "comp_release", "echo_time")


def _machine_phrase(target, settings, changes) -> list[str]:
    """« passe-haut 0 → 12 », « taux 4 : 1 → 9,1 : 1 »… pour chaque
    réglage que la tranche change."""
    from . import mixer
    from . import strip as strip_

    out = []
    for key, before, after in changes:
        if key in _SPOKEN:
            before_text = strip_.describe(target, mixer.DelugeStrip(
                **{key: before}), key)
            after_text = strip_.describe(target, settings, key)
        elif key in ("bass", "treble", "bass_freq", "treble_freq"):
            before_text, after_text = _signed(before), _signed(after)
        else:
            before_text, after_text = str(before), str(after)
        out.append(tr("%s %s → %s") % (tr(_KNOB_WORDS[key]), before_text,
                                        after_text))
    return out


def _signed(value: int) -> str:
    return "0" if not value else "%+d" % value


def mix_report(project: Project
               ) -> list[tuple[int, int | None, int | None, str]]:
    """Ce que le mixage de la console deviendrait sur le Deluge, si on l'y
    reportait à l'écriture : ``(piste, cran neuf, place neuve, phrase du
    plan)`` pour chaque piste dont le morceau écrit porte le son et dont le
    volume ou la place changerait — ``None`` pour ce qui ne change pas.

    Le niveau de la tranche et la marge de la sortie deviennent le volume
    de la piste, au cran de la machine ; sa place, son panoramique — celui
    du son d'un synthé, celui de l'étage d'un kit ; chaque autre bouton de
    la tranche, le réglage de la machine qu'il est. Seul le mastering
    audio reste sur l'ordinateur. Vide quand il n'y a rien à reporter."""
    out = []
    for item in _reported(project):
        if not item.changed:
            continue
        parts = []
        if item.level != item.old:
            part = tr("volume %d → %d") % (item.old, item.level)
            if item.capped:
                part += tr(" (le maximum de la machine)")
            parts.append(part)
        if item.pan_new != item.pan_old:
            parts.append(tr("place %s → %s") % (_signed(item.pan_old),
                                                _signed(item.pan_new)))
        parts.extend(_machine_phrase(_stage(item.track), item.settings,
                                     item.machine))
        text = ", ".join(parts)
        out.append((item.track.uid,
                    item.level if item.level != item.old else None,
                    item.pan_new if item.pan_new != item.pan_old else None,
                    tr("%s : %s") % (track_label(item.track), text)))
    return out


def _armed_source(project: Project) -> int | None:
    """La batterie que l'écoute du morceau entier arme pour la pompe — une
    tranche pompe et rien ne la déclenche (:func:`passage`) —, ou rien."""
    if not project.sections:
        return None
    listened = song_passage(project)
    for track in listened.tracks:
        if track.uid != listened.source or track.kit is None:
            continue
        original = project.track(track.uid)
        before = getattr(original, "kit", None)
        if any(row.sound.side_chain_send for row in track.kit.rows) \
                and not any(row.sound.side_chain_send
                            for row in getattr(before, "rows", ()) or ()):
            return track.uid
    return None


def master_report(project: Project) -> list[str]:
    """Ce que la sortie change au master du Deluge — sa colle, la taille de
    sa réverbération… —, en une phrase du plan ; vide sans changement."""
    from . import songmaster as master_

    carried = getattr(project.mix, "song", None) or master_.new()
    changes = master_.changes(carried, project.mix.master.deluge)
    if not changes:
        return []
    words = {"comp": N_("colle"), "room": N_("taille de la réverbération"),
             "damping": N_("amortissement"), "width": N_("largeur"),
             "comp_ratio": N_("taux"), "comp_attack": N_("attaque"),
             "comp_release": N_("relâche"),
             "comp_hpf": N_("filtre de détection"), "comp_blend": N_("dosage")}
    parts = [tr("%s %s → %s") % (tr(words[key]), before, after)
             for key, before, after in changes]
    return [tr("Sortie du Deluge : %s") % ", ".join(parts)]


def reportable(project: Project) -> bool:
    """La console a-t-elle quelque chose que le morceau écrit pourrait
    porter : un volume, une place, un réglage de tranche, le master du
    Deluge ?"""
    return bool(mix_report(project) or master_report(project))


def _curve_on(param: str, nodes: list, item: _Reported | None) -> list:
    """La courbe d'un clip, avec ce que la console donne à sa piste. Sur la
    machine une courbe **remplace** le réglage du son : laissée telle
    quelle, elle jouerait au volume et à la place d'avant le mixage. Les
    autres courbes sont déjà celles qu'on entend."""
    if item is None or param not in ("volume", "pan"):
        return nodes
    low, high = automation.bounds(param)
    if param == "volume":
        return [(at, max(low, min(high, value * item.factor)))
                for at, value in nodes]
    return [(at, max(low, min(high, value + item.turn)))
            for at, value in nodes]


def _report_on(source, item: _Reported, arm: bool = False):
    """Une **copie** du son d'une piste — son preset, son kit —, au volume
    et à la place que la console lui donne, réglée comme sa tranche le veut
    (:func:`.strip.applied`). Le volume s'écrit exact, plus fin qu'un cran :
    la machine l'affiche au cran le plus proche. ``arm`` : le kit
    déclenche la pompe (:func:`.strip.pump_source`)."""
    from . import strip as strip_
    from .fixedpoint import from_display, from_unit

    copied = copy.deepcopy(source)
    volume = from_unit(item.exact / 50.0)
    if item.track.kind == "kit":
        copied.params["volume"] = volume
        if item.pan_new != item.pan_old:
            copied.params["pan"] = from_display(item.pan_new, bipolar=True)
        return strip_.applied(copied, item.settings, source=arm) \
            if item.settings is not None else copied
    copied.sound.set_param("volume", volume)
    if item.pan_new != item.pan_old:
        copied.sound.set_param("pan", from_display(item.pan_new,
                                                   bipolar=True))
    if item.settings is not None:
        copied.sound = strip_.applied(copied.sound, item.settings)
    return copied


# --------------------------------------------------------------------------- #
# Écrire un morceau neuf
# --------------------------------------------------------------------------- #

def to_song_spec(project: Project, name: str, sd=None, lib=None,
                 report_mix: bool = False):
    """Le projet en morceau du Deluge (:class:`songwriter.SongSpec`).

    Une section du Deluge par section du projet ; dans chacune, le clip que
    chaque piste y joue, ramené à sa plus courte boucle exacte, et un nombre
    de répétitions qui couvre la durée de la section. L'arrangement place
    les mêmes clips sur toute la durée du morceau. Une piste qui ne joue
    dans aucune section n'est pas écrite.

    ``report_mix`` : le mixage de la console s'y reporte
    (:func:`mix_report`) — le volume et la place de chaque piste qui porte
    son son, posés sur une copie : le projet ne bouge pas, et le plan le
    dit piste par piste.

    Lève ``ValueError`` (message pour l'utilisateur) si le projet ne
    s'écrit pas : aucune section, aucun clip, une batterie sans kit.
    """
    from . import songwriter

    from . import strip as strip_

    reported = {item.track.uid: item for item in _reported(project)
                if item.changed} if report_mix else {}
    # La batterie que l'écoute arme pour la pompe l'est aussi dans le
    # morceau écrit (:func:`passage`).
    armed = _armed_source(project) if reported else None

    if not project.sections:
        raise ValueError(tr("ajoutez au moins une section"))
    if len(project.sections) > songwriter.MAX_SECTIONS:
        raise ValueError(tr("le Deluge connaît %d sections au plus")
                         % songwriter.MAX_SECTIONS)
    used = [t for t in project.tracks
            if any(s.cells.get(t.uid) for s in project.sections)]
    if not used:
        raise ValueError(tr("aucune section ne joue de clip"))
    tracks: list = []
    index: dict[int, int] = {}
    row_maps: dict[int, dict] = {}
    for track in used:
        if track.kind == "synth":
            preset = track.preset
            if preset is None:
                # La graine de l'écoute (:func:`listen_sounds`) : le son
                # écrit est celui qu'on entend.
                _opts, preset = _sound_for(project.style, track.part,
                                           int(project.style.seed)
                                           + track.uid)
            # L'arpégiateur est celui du son — celui qu'on entend à
            # l'écoute : éteint pour un son fait ici (:func:`_generate`),
            # gardé pour le son d'un morceau ou un preset de la carte.
            # Avant, il était éteint d'office à l'écriture, et le morceau
            # écrit ne sonnait plus comme l'écoute.
            if track.uid in reported:
                preset = _report_on(preset, reported[track.uid])
            built = songwriter.synth_track(preset, arp=None)
        elif track.kind == "kit":
            names = sorted({n for c in track.clips if c.pattern is not None
                            for n in c.pattern.tracks})
            kit, mapping, lost = (None, {}, names)
            if sd is not None:
                # Un kit ancien de la carte est converti avant d'être
                # complété : ses bornes en millisecondes deviennent des
                # trames, que la machine lit dans un morceau c1.2.1.
                kit, mapping, lost = songwriter.drum_kit_for(
                    sd, lib, project.style.genre, names,
                    base=songwriter.current_kit(track.kit, sd))
            if kit is None:
                raise ValueError(tr("la batterie n'a pas de kit : branchez "
                                    "la carte, ou choisissez un kit"))
            if lost:
                log.info("pistes de batterie sans son : %s", ", ".join(lost))
            if track.uid in reported:
                kit = _report_on(kit, reported[track.uid],
                                 arm=track.uid == armed)
            elif track.uid == armed:
                kit = strip_.pump_source(kit)
            built = songwriter.kit_track(kit, sd=sd)
            row_maps[track.uid] = mapping
        elif track.kind == "midi":
            built = songwriter.midi_track(track.channel)
        else:
            built = songwriter.cv_track(track.channel)
        index[track.uid] = len(tracks)
        tracks.append(built)

    clips = []
    for number, section in enumerate(project.sections):
        span = int(section.bars) * songwriter.BAR
        for track in used:
            key = section.cells.get(track.uid)
            clip = track.clip(key) if key else None
            if clip is None:
                continue
            length = clip.bars * songwriter.BAR
            if track.is_drums:
                rows, length = songwriter.pattern_rows(
                    clip.pattern, row_maps.get(track.uid, {}), length=length)
            else:
                rows = songwriter.events_to_rows(clip.events, length)
            if not rows:
                continue
            curves = {} if track.kind != "synth" else {
                param: [(int(step) * songwriter.STEP, value)
                        for step, value in _curve_on(
                            param, nodes, reported.get(track.uid))]
                for param, nodes in (clip.automation or {}).items() if nodes}
            # Une courbe court sur tout le clip : replié, il la couperait.
            if not curves:
                rows, length = songwriter.fold(
                    rows, length,
                    period=int(round(clip.loop * songwriter.STEP)))
            if length > span:
                length = span
            clips.append(songwriter.ClipSpec(
                track=index[track.uid], length=length, rows=rows,
                section=number, playing=number == 0,
                name="%s %s" % (tr(section.name),
                                songwriter.part_label(track.part)),
                automation=curves))
    if not clips:
        raise ValueError(tr("aucune section ne joue de clip"))
    key_root, mode = songwriter.key_of(project.style.root,
                                       project.style.scale)
    summary = [tr("Style : %s, %s") % (project.style.genre,
                                       theory.note_to_name(
                                           project.style.root,
                                           with_octave=False)
                                       + " " + tr(project.style.scale))]
    for track in used:
        places = len({s.cells.get(track.uid) for s in project.sections
                      if s.cells.get(track.uid)})
        line = plural(places, N_("%s : %d clip"), N_("%s : %d clips")) % (
            track_label(track), places)
        if source_kept(track):
            line += tr(" — son du morceau")
        summary.append(line)
    if report_mix and reportable(project):
        summary.append(tr("Mixage reporté sur le Deluge :"))
        summary.extend(phrase for _uid, _level, _pan, phrase
                       in mix_report(project))
        summary.extend(master_report(project))
        armed = _armed_source(project)
        if armed is not None:
            drums = project.track(armed)
            row = next((r.name for r in strip_.pump_source(drums.kit).rows
                        if r.sound.side_chain_send), "")
            summary.append(tr("%s : sa rangée « %s » déclenche la pompe")
                           % (track_label(drums), row))
        summary.append(tr("Contient : le mixage et le master du Deluge. Ne "
                          "contient pas : le master audio — il n'est que "
                          "dans le fichier exporté —, ni le niveau et la "
                          "place des pistes MIDI et CV."))
    elif report_mix:
        # Une console au neutre : rien à reporter, rien de moins.
        summary.append(tr("Ne contient pas : le master audio — il n'est que "
                          "dans le fichier exporté."))
    else:
        summary.append(tr("Ne contient pas : le mixage de la console, ni le "
                          "master audio."))
    # Ce que le morceau porte pour le morceau entier s'écrit toujours — un
    # morceau rebâti garde sa réverbération ; ce que la sortie y change,
    # quand le mixage se reporte.
    carried = getattr(project.mix, "song", None) or songmaster.new()
    master = songmaster.applied(carried, project.mix.master.deluge) \
        if report_mix else carried
    return songwriter.SongSpec(
        name=name, bpm=project.style.tempo(), root=key_root, mode_notes=mode,
        tracks=tracks, clips=clips, summary=summary,
        sections=[songwriter.SectionSpec(s.name, int(s.bars) * songwriter.BAR)
                  for s in project.sections], master=master)


# --------------------------------------------------------------------------- #
# Exporter en MIDI
# --------------------------------------------------------------------------- #

def arrangement_parts(project: Project) -> tuple[dict, list[tuple[float, str]]]:
    """Le morceau entier, piste par piste, en notes — de quoi écrire un
    fichier MIDI : ``({partie: [NoteEvent]}, [(pas, section)])``.

    Chaque section, dans l'ordre, fait boucler le clip de chaque piste sur
    toute sa durée ; la batterie passe en notes General MIDI, sur le canal
    des percussions. Deux pistes de même partie prennent deux noms.
    """
    names: dict[int, str] = {}
    for track in project.tracks:
        name, number = track.part, 2
        while name in names.values():
            name = "%s %d" % (track.part, number)
            number += 1
        names[track.uid] = name
    parts: dict[str, list[NoteEvent]] = {}
    markers: list[tuple[float, str]] = []
    offset = 0
    for section in project.sections:
        steps = int(section.bars) * STEPS_PER_BAR
        markers.append((float(offset), tr(section.name)))
        for track in project.tracks:
            key = section.cells.get(track.uid)
            clip = track.clip(key) if key else None
            if clip is None:
                continue
            events = parts.setdefault(names[track.uid], [])
            # Les itérations comptent les répétitions dans la section ; une
            # note incertaine s'écrit (un fichier MIDI n'a pas de hasard),
            # une note de remplissage non (elle attend le bouton FILL).
            played, looped = tile_clip(clip, steps)
            if track.is_drums:
                if looped is None:
                    continue
                for event in accomp.drum_part(looped, int(section.bars)):
                    if event.start < steps:
                        events.append(NoteEvent(offset + event.start,
                                                event.length, event.note,
                                                event.velocity))
                continue
            for event in played:
                events.append(NoteEvent(offset + event.start, event.length,
                                        event.note, event.velocity))
        offset += steps
    return {k: sorted(v, key=lambda e: (e.start, e.note))
            for k, v in parts.items() if v}, markers


def export_midi(project: Project, path) -> int:
    """Écrit le morceau entier dans un fichier MIDI : une piste par piste du
    projet, le nom des sections en repères. Rend le nombre de pistes."""
    from pathlib import Path

    from . import midifile

    parts, markers = arrangement_parts(project)
    if not parts:
        raise ValueError(tr("aucune section ne joue de clip"))
    return midifile.parts_to_midi(Path(path), parts, project.style.tempo(),
                                  markers=markers)


# --------------------------------------------------------------------------- #
# Les sons de la bibliothèque et du générateur
# --------------------------------------------------------------------------- #

#: La partie que joue un son, d'après son rôle dans le générateur ou sa
#: catégorie dans la bibliothèque.
_ROLE_PARTS = {"bass": "Basse", "sub": "Basse", "lead": "Mélodie",
               "pad": "Accords", "keys": "Accords", "stab": "Accords",
               "drone": "Accords", "pluck": "Arpège", "arp": "Arpège",
               "fx": "Mélodie", "bell": "Mélodie"}


def part_for(role: str) -> str:
    """« Basse » pour une basse, « Accords » pour une nappe… ; « Mélodie »
    pour ce qui n'est pas reconnu."""
    return _ROLE_PARTS.get(str(role or "").strip().casefold(), "Mélodie")


def use_preset(project: Project, preset, part: str = "",
               uid: int | None = None, options=None,
               edited: bool = False) -> AtelierTrack:
    """Un son venu d'ailleurs — un preset de la carte, un son du générateur —
    prend place dans le projet.

    Il va à la piste ``uid`` si c'est un synthé neuf ; à défaut, au premier
    synthé neuf qui joue ``part`` ; à défaut, à une piste neuve, avec son
    premier clip. ``options`` — les réglages du générateur qui l'ont fait —
    permettent ensuite d'en tirer des variantes dans le style.
    """
    part = part if part in parts_for_kind("synth") else "Mélodie"
    track = project.track(uid) if uid is not None else None
    if track is None or track.kind != "synth" or track.existing is not None:
        track = next((t for t in project.tracks
                      if t.kind == "synth" and t.part == part
                      and t.existing is None), None)
    if track is None:
        track = add_track(project, "synth", part)
    preset = copy.deepcopy(preset)
    if options is not None:
        # L'arpège s'écrit note par note : l'arpégiateur d'un son du
        # générateur jouerait par-dessus (cf. :func:`_generate`).
        _arp_off(preset.sound)
    track.preset = preset
    track.options = copy.deepcopy(options) if options is not None else None
    track.edited = bool(edited)
    keep_level(track)
    return track


def use_kit(project: Project, kit, uid: int | None = None) -> AtelierTrack:
    """Un kit — de la carte ou du générateur — devient la batterie : celle de
    la piste ``uid``, à défaut la première batterie neuve, à défaut une
    piste neuve avec son premier clip."""
    track = project.track(uid) if uid is not None else None
    if track is None or not track.is_drums or track.existing is not None:
        track = next((t for t in project.tracks
                      if t.is_drums and t.existing is None), None)
    if track is None:
        track = add_track(project, "kit", "Batterie")
    track.kit = copy.deepcopy(kit)
    keep_level(track)
    return track


# --------------------------------------------------------------------------- #
# Partir d'un morceau de la carte
# --------------------------------------------------------------------------- #

def infer_progression(events, root: int, scale: str, bars: int
                      ) -> list[dict]:
    """La progression d'une partie, mesure par mesure.

    Pour chaque mesure, l'accord diatonique de la gamme qui couvre le mieux
    les notes qui y sonnent — pondérées par leur durée, la note la plus grave
    comptant double (c'est souvent la fondamentale). Rend des accords au
    format de :func:`theory.progression`, prêts pour l'accompagnement et
    les variations.
    """
    triads = theory.diatonic_chords(int(root), scale)
    sevenths = theory.diatonic_chords(int(root), scale, sevenths=True)
    if not triads:
        return []
    # Triades et septièmes : sans les secondes, un Fa maj7 (fa la do mi) se
    # lisait La mineur, qui en couvre trois notes sur quatre.
    candidates = [(i, "triades", {int(n) % 12 for n in notes})
                  for i, (_s, notes) in enumerate(triads)]
    candidates += [(i, "septièmes", {int(n) % 12 for n in notes})
                   for i, (_s, notes) in enumerate(sevenths)
                   if i < len(triads)]
    out: list[dict] = []
    for bar in range(max(1, int(bars))):
        first, last = bar * STEPS_PER_BAR, (bar + 1) * STEPS_PER_BAR
        weights = [0.0] * 12
        inside = [e for e in events or () if first <= e.start < last]
        for event in inside:
            weights[int(event.note) % 12] += max(0.25, float(event.length))
        if inside:
            lowest = min(inside, key=lambda e: e.note)
            weights[int(lowest.note) % 12] += max(0.25, float(lowest.length))
        if not inside and out:
            out.append(dict(out[-1]))
            continue
        best = None
        for index, colour, classes in candidates:
            score = sum(weights[c] for c in classes) \
                - 0.5 * sum(w for c, w in enumerate(weights)
                            if c not in classes)
            # À score égal, l'accord le plus simple : une triade jouée n'est
            # pas une septième dont on aurait oublié la septième.
            silent = sum(1 for c in classes if weights[c] <= 0)
            key = (score - 0.01 * silent, -len(classes))
            if best is None or key > best[0]:
                best = (key, index, colour)
        _key, index, colour = best
        # L'accord tel que le décrit une progression de la Boîte à outils :
        # nom, basse, fonction, voix conduites depuis le précédent.
        previous = out[-1]["notes"] if out else []
        out.append(theory._chord_entry(int(root), scale, index, colour,
                                       previous))
    return out


def _scale_of(song) -> str:
    """Nom de gamme de l'application pour les ``modeNotes`` d'un morceau."""
    from .model import SCALE_MODES

    intervals = tuple(sorted({int(n) % 12 for n in song.mode_notes or ()}))
    # Une gamme libre (« USER ») que l'application ne nomme pas : majeur,
    # le défaut de la machine.
    return SCALE_MODES.get(intervals) or (
        "chromatique" if len(intervals) == 12 else "majeur")


def _guess_part(clips) -> str:
    """Partie que joue une piste mélodique, d'après les notes de ses clips.

    Les attaques se comptent **clip par clip** : trois clips de mélodie aux
    mêmes temps, mis ensemble, passaient pour des accords de trois notes.
    """
    events = [e for clip in clips for e in clip.events]
    if not events:
        return "Mélodie"
    pitches = sorted(e.note for e in events)
    median = pitches[len(pitches) // 2]
    onsets = chords = 0
    for clip in clips:
        groups: dict[float, int] = {}
        for event in clip.events:
            groups[round(event.start, 2)] = groups.get(
                round(event.start, 2), 0) + 1
        onsets += len(groups)
        chords += sum(1 for size in groups.values() if size >= 3)
    if chords >= max(1, onsets // 3):
        return "Accords"
    if median < 52:
        return "Basse"
    short = sum(1 for e in events if e.length <= 1.0)
    if len(events) >= 24 and short >= len(events) * 0.7:
        return "Arpège"
    return "Mélodie"


def _kit_row_names(song_root: ET.Element, name: str, folder: str
                   ) -> list[str]:
    """Noms des rangées du kit ``name`` dans le morceau, dans l'ordre."""
    instruments = song_root.find("instruments")
    for el in (instruments if instruments is not None else []):
        if el.tag != "kit":
            continue
        if (el.get("presetName") or "").casefold() != (name or "").casefold():
            continue
        sources = el.find("soundSources")
        out = []
        for sound in (sources if sources is not None else []):
            label = sound.get("name")
            if label is None:
                child = sound.find("name")
                label = child.text if child is not None else ""
            out.append((label or "").strip() or "?")
        return out
    return []


def _whole_bars(steps: float) -> tuple[int, int]:
    """``(mesures, tours)`` d'un clip de ``steps`` double-croches : le plus
    petit nombre de tours qui en fait un nombre entier de mesures —
    :data:`MAX_BARS` au plus. Une demi-mesure tourne deux fois sur une
    mesure, une mesure et demie deux fois sur trois. Une longueur qui ne
    tombe pas juste (ou hors grille) est arrondie à la mesure supérieure,
    jouée une fois."""
    whole = int(round(steps))
    if whole > 0 and abs(steps - whole) < 1e-6:
        for turns in range(1, STEPS_PER_BAR + 1):
            total = whole * turns
            if total % STEPS_PER_BAR == 0:
                if total // STEPS_PER_BAR <= MAX_BARS or turns == 1:
                    return total // STEPS_PER_BAR, turns
                break
    return max(1, int(-(-max(0.0, steps) // STEPS_PER_BAR))), 1


def _note_event(note, y: int, per_step: float,
                offset: float = 0.0) -> NoteEvent:
    """Une note d'un morceau (``model.Note``, en ticks) telle que l'atelier
    la montre : en pas, ``offset`` pas plus loin. Sa durée est exacte, si
    brève soit-elle — un effleurement d'un douzième de pas le reste — et sa
    vélocité du fichier l'accompagne (``raw_velocity``).

    C'est aussi par là que la retouche (:mod:`.songpatch`) reconnaît une
    note que personne n'a touchée : même image, même note."""
    pct, iterance, fill = conditions.from_note(note)
    return NoteEvent(float(note.pos) / per_step + offset,
                     max(1.0, float(note.length)) / per_step, int(y),
                     max(1, min(100, int(note.velocity) * 100 // 127)),
                     pct, iterance, fill, raw_velocity=int(note.velocity))


def _note_step(note, per_step: float, offset: float = 0.0) -> rhythm.Step:
    """Comme :func:`_note_event`, pour un coup de batterie : sa durée en pas
    entiers, l'exacte gardée à côté (``span``)."""
    pct, iterance, fill = conditions.from_note(note)
    return rhythm.Step(
        pos=float(note.pos) / per_step + offset,
        velocity=max(1, min(100, int(note.velocity) * 100 // 127)),
        length=max(1, int(round(note.length / per_step))),
        probability=pct, iterance=iterance, fill=fill,
        raw_velocity=int(note.velocity),
        span=float(note.length) / per_step)


def _unique(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for raw in names:
        base = raw or "?"
        count = seen.get(base, 0)
        seen[base] = count + 1
        out.append(base if not count else "%s %d" % (base, count + 1))
    return out


def from_song(song, sd=None) -> Project:
    """Un projet qui part d'un morceau de la carte.

    Les pistes du morceau (synthés, kits, MIDI, CV — les pistes audio n'ont
    rien à varier) deviennent celles du projet, chacune avec ses clips ; les
    sections du morceau deviennent celles du projet. Tempo et gamme sont
    ceux du morceau ; la progression est lue dans ses notes. Le genre, que
    le fichier ne dit pas, reste celui qu'on choisira.
    """
    from .model import Song

    if not isinstance(song, Song):
        raise ValueError(tr("morceau illisible"))
    scale = _scale_of(song)
    root = 48 + int(song.root_note) % 12
    project = Project(style=Style(bpm=float(song.tempo_bpm or 120.0),
                                  root=root, scale=scale),
                      song_rel="", song_name=song.name or "",
                      song_firmware=song.firmware or "")
    if song.path is not None and sd is not None:
        try:
            project.song_rel = sd.rel(song.path)
        except Exception:            # noqa: BLE001 - un nom suffit
            project.song_rel = ""
    ticks = float(max(1, song.ticks_per_bar))
    per_step = ticks / STEPS_PER_BAR
    doc_root = song.doc.root if song.doc is not None else None
    if doc_root is not None:
        # Sa réverbération et son compresseur maître, tels que son fichier
        # les porte : c'est avec eux que la machine le joue.
        project.mix.song = songmaster.read(doc_root)
    sources = _song_sources(song)

    groups: dict[tuple, list[tuple[int, object]]] = {}
    order: list[tuple] = []
    for index, clip in enumerate(song.clips):
        if clip.kind == "audio":
            continue
        if clip.kind in ("midi", "cv"):
            key = (clip.kind, "", "", clip.channel, clip.suffix)
        else:
            key = (clip.kind, (clip.preset_name or "").casefold(),
                   (clip.preset_folder or "").casefold(), -1, -1)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append((index, clip))

    section_keys: dict[int, AtelierSection] = {}
    for key in order:
        kind, _name, _folder, channel, _suffix = key
        members = groups[key]
        first = members[0][1]
        atelier_kind = {"sound": "synth", "kit": "kit", "midi": "midi",
                        "cv": "cv"}.get(kind, "synth")
        track = AtelierTrack(uid=project.new_uid(), kind=atelier_kind,
                             part="Batterie" if kind == "kit" else "Mélodie",
                             channel=(channel + 1) if channel >= 0 else 1,
                             existing={"kind": kind,
                                       "name": first.preset_name,
                                       "folder": first.preset_folder,
                                       "channel": channel,
                                       "suffix": _suffix})
        if kind == "kit" and doc_root is not None:
            rows = _unique(_kit_row_names(doc_root, first.preset_name,
                                          first.preset_folder))
        else:
            rows = []
        for clip_index, clip in members:
            # Un clip qui n'est pas un nombre entier de mesures est déroulé
            # jusqu'à en faire un : sa boucle sonne pareil, et l'écriture le
            # ramène à sa plus courte boucle (``songwriter.fold``).
            loop = float(clip.length) / per_step
            bars, turns = _whole_bars(loop)
            atelier = AtelierClip(key=next_key(track), bars=bars,
                                  origin=N_("morceau"), existing=clip_index,
                                  loop=loop if turns > 1 else 0.0)
            if kind == "kit":
                pattern = rhythm.Pattern(name=first.preset_name or "",
                                         steps=bars * STEPS_PER_BAR)
                if "rows" not in track.existing:
                    # L'ordre des rangées du premier clip : c'est par lui
                    # que MIDI Follow désigne un son (note 36 = la rangée
                    # du bas), pas par l'ordre des sons du kit.
                    track.existing["rows"] = [
                        rows[r.drum_index] if r.drum_index is not None
                        and 0 <= r.drum_index < len(rows) else ""
                        for r in clip.note_rows]
                for row_index, row in enumerate(clip.note_rows):
                    # Une rangée joue le son ``drumIndex`` du kit, quelle
                    # que soit sa place : l'utilisateur a pu les déplacer.
                    drum = row.drum_index if row.drum_index is not None \
                        else row_index
                    label = rows[drum] if 0 <= drum < len(rows) \
                        else tr("Rangée %d") % (drum + 1)
                    atelier.rows.append(label)
                    for note in row.notes:
                        for turn in range(turns):
                            pattern.add(label, _note_step(note, per_step,
                                                          turn * loop))
                atelier.pattern = pattern
            else:
                for row in clip.note_rows:
                    for note in row.notes:
                        for turn in range(turns):
                            atelier.events.append(_note_event(
                                note, int(row.y), per_step, turn * loop))
                atelier.events.sort(key=lambda e: (e.start, e.note))
                # Ses courbes, pour l'entendre : marches et nœuds interpolés
                # ramenés à la double-croche.
                for param, text in (getattr(clip, "automation", None)
                                    or {}).items():
                    nodes = automation.sampled(automation.decode(text),
                                               per_step, clip.length, param)
                    if nodes:
                        atelier.automation[param] = nodes
            atelier.imprint = clip_print(atelier)
            track.clips.append(atelier)
            section = section_keys.get(clip.section)
            if section is None:
                section = AtelierSection(
                    name=tr("Section %d") % (int(clip.section) + 1),
                    kind="montée", bars=bars, existing=int(clip.section))
                section_keys[clip.section] = section
            section.bars = max(section.bars, bars)
            section.cells.setdefault(track.uid, atelier.key)
        if kind != "kit":
            track.part = _guess_part(track.clips)
            if kind == "cv" and track.part == "Accords":
                track.part = "Mélodie"
        # Le son de la piste est celui que le morceau embarque — pas le
        # preset de la carte qui porte son nom, que l'utilisateur a pu
        # retoucher dans le morceau, ni rien du tout quand il n'a pas de
        # nom. La carte ne sert plus que de repli, sans document d'origine.
        source = sources.get(members[0][0])
        if kind == "sound":
            track.preset = _song_preset(song, source, first, track.part) \
                if source is not None else (
                    _card_preset(sd, first.preset_name, first.preset_folder)
                    if sd is not None else None)
        elif kind == "kit":
            track.kit = _song_kit(song, source, first) \
                if source is not None else (
                    _card_kit(sd, first.preset_name, first.preset_folder)
                    if sd is not None else None)
        track.name = first.preset_name or ""
        project.tracks.append(track)
    project.sections = [section_keys[k] for k in sorted(section_keys)]
    # La progression : la partie la plus harmonique d'abord.
    for wanted in ("Accords", "Basse", "Arpège", "Mélodie"):
        candidates = [t for t in project.tracks if t.part == wanted
                      and t.clips and t.clips[0].events]
        if candidates:
            clip = max(candidates[0].clips, key=lambda c: c.note_count)
            project.progression = infer_progression(
                clip.events, project.style.root, scale, clip.bars)
            break
    if not project.progression:
        project.progression = _progression(project.style)
    project.opened = _opening(project)
    return project


def _song_sources(song) -> dict[int, tuple]:
    """Pour chaque clip de session — par son rang dans ``song.clips`` —,
    l'élément de son instrument et le sien : de quoi rendre à une piste le
    son que le morceau embarque (:func:`daw.sound_element`). Vide sans
    document d'origine."""
    from . import daw, dxml
    from .model import _CLIP_TAGS, _SESSION_HOLDERS, Clip, _first_child

    doc = song.doc
    if doc is None or doc.root is None:
        return {}
    instruments: dict[tuple, ET.Element] = {}
    holder = daw._first(doc.root, ("instruments", "tracks"))
    for el in list(holder) if holder is not None else []:
        if daw._INSTRUMENT_TAGS.get(el.tag) in ("synth", "kit"):
            instruments.setdefault(daw._instrument_key(el), el)
    out: dict[int, tuple] = {}
    holder = _first_child(doc.root, _SESSION_HOLDERS)
    rank = 0
    for el in list(holder) if holder is not None else []:
        if el.tag not in _CLIP_TAGS:
            continue
        # Les mêmes clips, dans le même ordre, que ``Song._read_clips`` :
        # un clip illisible n'y compte pas.
        try:
            clip = Clip.from_xml(el, doc.dialect)
        except (ValueError, TypeError, AttributeError):
            continue
        instrument = instruments.get(daw._clip_key(clip, el))
        if instrument is not None:
            out[rank] = (instrument, el)
        rank += 1
    return out


def _song_document(song, source, kind: str):
    """Le son d'une piste tel que le morceau l'embarque, en document de
    preset : l'instrument et ce que porte son premier clip réunis, mis au
    niveau du firmware actuel comme la machine le fait en le chargeant."""
    from . import daw, dxml, songwriter

    version = song.firmware or ""
    element = daw.sound_element(source[0], source[1], kind,
                                int(song.input_tick_magnitude or 0), version)
    # Ce qui situe l'instrument dans **ce** morceau n'appartient pas au son :
    # recopiées dans un autre, ses instances y poseraient l'arrangement de
    # celui-ci (``songwriter._instrument_element`` reprend tout attribut).
    element.attrib.pop("clipInstances", None)
    # Converti à la lecture : le document ne doit pas l'être une seconde
    # fois à l'écriture, ni des rangées neuves avec lui.
    if dxml.version_older(version, songwriter.FIRMWARE):
        version = songwriter.FIRMWARE
    return dxml.DelugeDoc(path=None, root=element, preamble={},
                          dialect=song.doc.dialect, firmware=version,
                          repaired=[])


def _song_preset(song, source, clip, part: str):
    """Le synthé d'une piste, lu dans le morceau. Un son sans nom — tout son
    retouché d'un morceau 3.x — prend celui de sa partie."""
    from .model import Sound, SynthPreset

    doc = _song_document(song, source, "synth")
    sound = Sound.from_xml(doc.root, doc.dialect)
    sound.name = clip.preset_name or tr(part)
    if not sound.firmware:
        sound.firmware = doc.firmware
    return SynthPreset(path=None, name=sound.name,
                       folder=clip.preset_folder or "", sound=sound, doc=doc,
                       origin=SONG_ORIGIN)


def _song_kit(song, source, clip):
    """Le kit d'une piste, lu dans le morceau. Ses rangées portent les noms
    que leur donnent les clips (:func:`_kit_row_names`, :func:`_unique`) :
    deux rangées homonymes gardent chacune leurs coups."""
    from .model import Kit

    doc = _song_document(song, source, "kit")
    kit = Kit.from_xml(doc.root, doc.dialect)
    for row, name in zip(kit.rows, _unique(
            [(r.name or "").strip() or "?" for r in kit.rows])):
        row.name = name
    kit.name = clip.preset_name or tr("Kit du morceau")
    kit.doc = doc
    kit.origin = SONG_ORIGIN
    return kit


def source_kept(track: AtelierTrack) -> bool:
    """La piste joue-t-elle encore le son du morceau d'où part le projet ?
    Retouché à la main, il reste le sien ; remplacé, non."""
    sound = track.kit if track.is_drums else track.preset
    return getattr(sound, "origin", "") == SONG_ORIGIN


def _song_key(track: AtelierTrack) -> tuple:
    """L'instrument du morceau que joue la piste : nature, nom, dossier."""
    info = track.existing or {}
    return (track.kind, (info.get("name") or "").casefold(),
            (info.get("folder") or "").casefold())


def _awaits_sound(project: Project, track: AtelierTrack) -> bool:
    """La piste vient-elle du morceau sans en avoir jamais eu le son ?

    La 1.1.0 ne lisait pas les sons d'un morceau : elle prenait le preset de
    la carte du même nom, ou rien. Un son choisi depuis — « Autre son »,
    « Choisir sur la carte » — n'est ni l'un ni l'autre, et reste : le nom
    seul ne suffit pas à les distinguer, un kit de l'atelier s'appelle
    toujours ATELIER ; le preset pris d'office vient d'un fichier."""
    if track.existing is None or track.kind not in ("synth", "kit"):
        return False
    was = (project.opened or {}).get("tracks", {}).get(track.uid)
    if was is None or was.get("sound"):
        return False
    sound = track.kit if track.is_drums else track.preset
    if sound is None:
        return True
    return (not track.edited and getattr(sound, "path", None) is not None
            and (sound.name or "").casefold()
            == (track.existing.get("name") or "").casefold())


def restore_song_sounds(project: Project, sd) -> list[str]:
    """Rend à un brouillon de la 1.1.0 ce qu'elle ne lisait pas dans le
    morceau d'où il part : le son de ses pistes, la réverbération et le
    compresseur du morceau. Rend le nom des pistes servies.

    Sans cela, le morceau rebâti (:func:`to_song_spec`) recevait un autre
    kit et d'autres synthés. Ne lève jamais : un morceau disparu ou
    illisible laisse le brouillon tel quel, et le plan d'écriture dit ce qui
    sera remplacé (:func:`writing_notes`)."""
    from . import songmaster
    from .model import Song

    if not project.song_rel or sd is None:
        return []
    waiting = [t for t in project.tracks if _awaits_sound(project, t)]
    if not waiting:
        return []
    try:
        twin = from_song(Song.load(sd.abs(project.song_rel)), sd)
    except Exception as exc:          # noqa: BLE001 - le brouillon s'ouvre
        log.warning("sons de %s non repris : %s", project.song_rel, exc)
        return []
    sources = {_song_key(t): t for t in twin.tracks if source_kept(t)}
    served: list[str] = []
    for track in waiting:
        source = sources.get(_song_key(track))
        if source is None:
            continue
        track.preset, track.kit = source.preset, source.kit
        keep_level(track)
        project.opened["tracks"][track.uid]["sound"] = True
        served.append(track_label(track))
    if served and project.mix.song == songmaster.new():
        project.mix.song = twin.mix.song
    return served


def _card_preset(sd, name: str, folder: str):
    from .model import SynthPreset
    from .songpack import find_preset

    try:
        rel = find_preset(sd, "sound", name, folder)
        return SynthPreset.load(sd.abs(rel)) if rel else None
    except Exception as exc:          # noqa: BLE001 - l'écoute s'en passe
        log.debug("preset %s introuvable : %s", name, exc)
        return None


def _card_kit(sd, name: str, folder: str):
    from .model import Kit
    from .songpack import find_preset

    try:
        rel = find_preset(sd, "kit", name, folder)
        return Kit.load(sd.abs(rel)) if rel else None
    except Exception as exc:          # noqa: BLE001
        log.debug("kit %s introuvable : %s", name, exc)
        return None


# --------------------------------------------------------------------------- #
# Ce qui a changé depuis l'ouverture, et comment l'écrire
# --------------------------------------------------------------------------- #

def clip_print(clip: AtelierClip) -> str:
    """Empreinte des notes d'un clip : ses mesures, et chaque note par sa
    place, sa durée, sa force et sa condition. Une note retirée puis remise
    à l'identique rend la même empreinte."""
    if clip.pattern is not None:
        notes = sorted((str(name), round(float(s.pos), 6), int(s.length),
                        int(s.velocity), int(s.probability or 100),
                        int(s.iterance or 0), int(s.fill or 0))
                       for name, steps in clip.pattern.tracks.items()
                       for s in steps)
    else:
        notes = sorted((round(float(e.start), 6), round(float(e.length), 6),
                        int(e.note), int(e.velocity), int(e.probability),
                        int(e.iterance or 0), int(e.fill or 0))
                       for e in clip.events)
    return hashlib.sha1(repr((int(clip.bars), notes)).encode("utf-8")
                        ).hexdigest()


def _curves_print(clip: AtelierClip) -> str:
    return repr(sorted((param, [tuple(node) for node in nodes])
                       for param, nodes in (clip.automation or {}).items()
                       if nodes))


def clip_touched(clip: AtelierClip) -> bool:
    """Un clip venu du Deluge a-t-il été retouché depuis son ouverture ?
    Toujours faux pour un clip neuf, qui n'a rien à quoi se comparer."""
    return (clip.existing is not None and bool(clip.imprint)
            and clip_print(clip) != clip.imprint)


def key_touched(project: Project) -> bool:
    """La gamme du projet n'est-elle plus celle lue dans le morceau ?"""
    opened = (project.opened or {}).get("key")
    return opened is not None and tuple(opened) != (
        int(project.style.root) % 12, project.style.scale)


def _opening(project: Project) -> dict:
    """Ce qu'un projet vient de lire dans son morceau (:func:`from_song`),
    réduit à ce que :func:`writing_mode` compare."""
    return {
        "bpm": float(project.style.bpm or 0.0),
        "key": (int(project.style.root) % 12, project.style.scale),
        "tracks": {
            track.uid: {
                "sound": source_kept(track),
                "clips": {int(clip.existing): _curves_print(clip)
                          for clip in track.clips
                          if clip.existing is not None}}
            for track in project.tracks if track.existing is not None},
        "sections": [(int(section.existing), int(section.bars),
                      dict(section.cells))
                     for section in project.sections
                     if section.existing is not None],
    }


def _adopt_origin(project: Project) -> None:
    """Un brouillon d'avant le 25 novembre 2026 n'a ni empreintes ni relevé
    d'ouverture. Ses clips du Deluge ne se retouchaient pas : ils sont donc
    tels qu'à l'ouverture, et le projet repart de ce qu'il porte."""
    if not project.song_rel:
        return
    for track in project.tracks:
        for clip in track.clips:
            if clip.existing is not None and not clip.imprint:
                clip.imprint = clip_print(clip)
    if not project.opened:
        project.opened = _opening(project)


def _departures(project: Project) -> list[str]:
    """Ce que le projet a changé au morceau d'origine et que ni la retouche
    ni le complément ne savent écrire — chaque écart en une phrase."""
    opened = project.opened or {}
    if not opened:
        return []
    out: list[str] = []
    if abs(float(project.style.bpm or 0.0) - float(opened.get("bpm", 0.0))) \
            > 1e-6:
        out.append(tr("le tempo a changé"))
    known = opened.get("tracks", {})
    for uid, was in known.items():
        track = project.track(uid)
        if track is None:
            out.append(tr("une piste du morceau a été retirée"))
            continue
        label = track_label(track)
        if was.get("sound") and (not source_kept(track) or track.edited):
            out.append(tr("%s : le son a changé") % label)
        if track.level is not None:
            out.append(tr("%s : le volume a changé") % label)
        present = {int(c.existing): c for c in track.clips
                   if c.existing is not None}
        for rank, curves in was.get("clips", {}).items():
            clip = present.get(int(rank))
            if clip is None:
                out.append(tr("%s : un clip du morceau a été retiré") % label)
            elif _curves_print(clip) != curves:
                out.append(tr("%s, clip %s : l'automation a changé")
                           % (label, clip.key))
        if track.is_drums:
            # Chaque clip de kit a ses rangées : un coup posé sur une
            # rangée qu'il n'a pas dans le morceau ne s'y retouche pas.
            shared = (track.existing or {}).get("rows") or ()
            if any(name not in (clip.rows or shared)
                   for clip in present.values() if clip.pattern is not None
                   for name, steps in clip.pattern.tracks.items() if steps):
                out.append(tr("%s : une rangée que le clip n'a pas dans le "
                              "morceau") % label)

    sections = opened.get("sections", [])
    kept = [s for s in project.sections if s.existing is not None]
    if [int(s.existing) for s in kept] != [n for n, _b, _c in sections]:
        out.append(tr("les sections du morceau ont été retirées ou "
                      "déplacées"))
        return out
    fresh = False
    for section in project.sections:
        if section.existing is None:
            fresh = True
        elif fresh:
            # Compléter numérote les sections neuves après celles du
            # morceau : elles ne seraient pas jouées à cette place.
            out.append(tr("une section neuve précède celles du morceau"))
            break
    for section, (_number, bars, cells) in zip(kept, sections):
        if int(section.bars) != int(bars):
            out.append(tr("%s : sa durée a changé") % tr(section.name))
        for uid in known:
            before, now = cells.get(uid), section.cells.get(uid)
            if before == now:
                continue
            track = project.track(uid)
            clip = track.clip(now) if track is not None and now else None
            # Seul un clip neuf, là où la piste ne jouait rien, s'ajoute.
            if before is None and clip is not None and clip.existing is None:
                continue
            out.append(tr("%s : une piste du morceau n'y joue plus son clip")
                       % tr(section.name))
            break
    return out


def _additions(project: Project) -> bool:
    """Le projet ajoute-t-il au morceau des clips que le complément sait
    poser : ceux d'une section neuve, ou d'une case vide d'une section du
    morceau ?"""
    opened = project.opened or {}
    cells = {int(n): c for n, _b, c in opened.get("sections", [])}
    for section in project.sections:
        if section.existing is None:
            if any(section.cells.values()):
                return True
            continue
        before = cells.get(int(section.existing), {})
        if any(key and before.get(uid) != key
               for uid, key in section.cells.items()):
            return True
    return False


#: Les quatre écritures d'un morceau (:func:`writing_mode`).
WRITINGS = ("new", "patch", "complete", "rewrite")


def writing_mode(project: Project, report: bool = False) -> str:
    """L'écriture la plus fidèle qui dise tout le projet — ``report`` : son
    mixage compris (:func:`reportable`), qui fait rebâtir un morceau de la
    carte :

    * ``"new"`` — le projet ne part pas d'un morceau : il s'écrit à neuf
      (:func:`to_song_spec`) ;
    * ``"patch"`` — seules des notes de clips du morceau, ou sa gamme, ont
      changé : la copie est l'original octet pour octet, sauf ces rangées
      (:mod:`.songpatch`), quel que soit son firmware ;
    * ``"complete"`` — des pistes, des clips, des sections s'ajoutent après
      ce que le morceau contient : l'original octet pour octet, ses
      retouches, plus les ajouts (:func:`insertion_plan`). C'est aussi la
      réponse quand rien n'a changé ;
    * ``"rewrite"`` — le reste : le morceau est rebâti depuis le projet,
      avec ses sons (:func:`to_song_spec`). :func:`writing_notes` dit
      pourquoi.
    """
    if not project.song_rel:
        return "new"
    if writing_notes(project, report):
        return "rewrite"
    if _additions(project):
        return "complete"
    if key_touched(project) or any(clip_touched(c) for t in project.tracks
                                   for c in t.clips):
        return "patch"
    return "complete"


def untouched(project: Project, report: bool = False) -> bool:
    """Le projet vient-il d'un morceau de la carte **sans rien y avoir
    changé** ? Il n'y a alors rien à écrire : le morceau est déjà là, tel
    quel. ``report`` : le mixage à reporter compte comme un changement."""
    # « complete » ne se dit que d'un morceau de la carte.
    return writing_mode(project, report) == "complete" \
        and not _additions(project)


def writing_notes(project: Project, report: bool = False) -> list[str]:
    """Pourquoi le morceau doit être récrit plutôt que retouché ou
    complété — vide quand il ne le doit pas. ``report`` : un mixage à
    reporter en est une raison — la retouche et le complément gardent les
    sons du morceau tels quels."""
    from . import dxml, songinsert

    if not project.song_rel:
        return []
    out = _departures(project)
    firmware = project.song_firmware or ""
    if not out and _additions(project) \
            and dxml.version_older(firmware, songinsert.MIN_FIRMWARE):
        out.append(tr("le morceau date du firmware %s : lui ajouter des "
                      "pistes ou des sections demande de le récrire")
                   % (firmware or "?"))
    if report and reportable(project):
        out.append(tr("le mixage de la console se reporte sur le Deluge"))
    if out:
        # Une piste dont on n'a pas le son en reçoit un autre à l'écriture :
        # cela se dit.
        for track in project.tracks:
            if track.existing is None or track.kind not in ("synth", "kit"):
                continue
            if (track.kit if track.is_drums else track.preset) is None:
                out.append(tr("%s : son du morceau introuvable, un autre le "
                              "remplacera") % track_label(track))
            elif _awaits_sound(project, track):
                out.append(tr("%s : son du morceau introuvable, celui de la "
                              "carte du même nom le remplacera")
                           % track_label(track))
    return out


# --------------------------------------------------------------------------- #
# Compléter le morceau d'origine
# --------------------------------------------------------------------------- #

def _target_track(target, track: AtelierTrack) -> int:
    """Rang de la piste du morceau d'origine que ``track`` désigne."""
    info = track.existing or {}
    kind = info.get("kind")
    for index, candidate in enumerate(target.tracks):
        if candidate.kind != kind:
            continue
        if kind in ("midi", "cv"):
            if candidate.channel == info.get("channel") and (
                    kind == "cv" or candidate.suffix == info.get("suffix")):
                return index
        elif candidate.name.casefold() == (info.get("name") or "").casefold():
            return index
    return -1


def _rows_for(target_bar: int, rows: dict, length: int) -> tuple[dict, int]:
    """Rangées en ticks d'un morceau à 384 par mesure -> ticks du morceau
    d'origine (192 par mesure dans un morceau 3.x ou « Cool1 »)."""
    from . import songwriter
    from .model import Note

    if target_bar == songwriter.BAR:
        return rows, length
    ratio = target_bar / float(songwriter.BAR)
    out = {}
    new_length = max(1, int(round(length * ratio)))
    for y, notes in rows.items():
        scaled = [Note(pos=int(round(n.pos * ratio)),
                       length=max(1, int(round(n.length * ratio))),
                       velocity=n.velocity, condition=n.condition,
                       lift=n.lift, iterance=n.iterance, fill=n.fill)
                  for n in notes]
        out[y] = songwriter._clean_notes(scaled, new_length)
    return {y: n for y, n in out.items() if n}, new_length


def insertion_plan(project: Project, sd, lib=None, name: str = ""):
    """Le plan du morceau d'origine complété par le projet
    (:mod:`songinsert`) — rien n'est écrit.

    Les sections du morceau restent telles quelles ; ce qui s'y ajoute, ce
    sont les clips des **nouvelles pistes**. Les sections neuves du projet
    prennent des numéros libres, et y vont les clips neufs comme les clips
    du morceau qu'elles reprennent (recopiés à l'identique). Un clip neuf
    d'une piste du morceau ne remplace jamais celui qu'elle a déjà dans une
    section : il faudrait réécrire le morceau.

    Les clips du morceau que le projet a **retouchés**, et sa gamme, sont
    portés aussi : la copie est retouchée d'abord (:mod:`.songpatch`),
    complétée ensuite, chaque étape prouvée — et un clip retouché, recopié
    dans une section neuve, y arrive retouché.

    Rend ``(plan, remarques)``.
    """
    from . import songinsert, songpatch, songwriter

    if not project.song_rel:
        raise ValueError(tr("ce projet ne part pas d'un morceau de la carte"))
    patch = None
    if key_touched(project) or any(clip_touched(c) for t in project.tracks
                                   for c in t.clips):
        patch = songpatch.plan(sd, project, name=name)
        if patch.error:
            raise ValueError(patch.error)
    target = songinsert.read_target(sd, project.song_rel,
                                    data=patch.out if patch else None)
    if not target.ok:
        raise ValueError(target.reason)
    notes: list[str] = []
    free = target.free_sections()
    numbers: list[int] = []
    for section in project.sections:
        if section.existing is not None:
            numbers.append(int(section.existing))
        elif free:
            numbers.append(free.pop(0))
        else:
            raise ValueError(tr("le morceau n'a plus de section libre "
                                "(%d au plus)") % target.max_sections)

    new_tracks: list = []
    new_index: dict[int, int] = {}
    row_maps: dict[int, dict] = {}
    for track in project.tracks:
        if track.existing is not None:
            continue
        if not any(s.cells.get(track.uid) for s in project.sections):
            continue
        if track.kind == "synth":
            preset = track.preset
            if preset is None:
                # La graine de l'écoute (:func:`listen_sounds`).
                _opts, preset = _sound_for(project.style, track.part,
                                           int(project.style.seed)
                                           + track.uid)
            built = songwriter.synth_track(preset, arp=None)
        elif track.kind == "kit":
            names = sorted({n for c in track.clips if c.pattern is not None
                            for n in c.pattern.tracks})
            kit, mapping, _lost = songwriter.drum_kit_for(
                sd, lib, project.style.genre, names,
                base=songwriter.current_kit(track.kit, sd))
            if kit is None:
                raise ValueError(tr("la batterie ajoutée n'a pas de kit"))
            built = songwriter.kit_track(kit, sd=sd)
            row_maps[track.uid] = mapping
        elif track.kind == "midi":
            built = songwriter.midi_track(track.channel)
        else:
            built = songwriter.cv_track(track.channel)
        new_index[track.uid] = len(new_tracks)
        new_tracks.append(built)

    clips: list = []
    repeats: dict[int, int] = {}
    for section, number in zip(project.sections, numbers):
        longest = 0
        for track in project.tracks:
            key = section.cells.get(track.uid)
            clip = track.clip(key) if key else None
            if clip is None:
                continue
            target_index = _target_track(target, track) \
                if track.existing is not None else -1
            if track.existing is not None and target_index < 0:
                notes.append(tr("%s : piste introuvable dans le morceau")
                             % track_label(track))
                continue
            label = "%s %s" % (tr(section.name),
                               songwriter.part_label(track.part))
            if track.existing is not None and clip.existing is not None:
                if target.clip_sections[clip.existing] == number:
                    longest = max(longest, clip.bars * target.bar)
                    continue                  # déjà là
                if section.existing is not None:
                    notes.append(tr("%s, %s : la piste y a déjà son clip ; "
                                    "il reste") % (tr(section.name),
                                                   track_label(track)))
                    continue
                clips.append(songinsert.NewClip(track=target_index,
                                                section=number,
                                                copy_of=clip.existing,
                                                name=label))
                longest = max(longest, clip.bars * target.bar)
                continue
            if track.existing is not None and section.existing is not None \
                    and number in target.tracks[target_index].sections:
                notes.append(tr("%s, %s : la piste y a déjà un clip ; le "
                                "nouveau irait dans une section neuve")
                             % (tr(section.name), track_label(track)))
                continue
            length = clip.bars * songwriter.BAR
            if track.is_drums:
                if track.existing is not None:
                    drums = _unique(target.tracks[target_index].drums)
                    mapping = {n: i for i, n in enumerate(drums)}
                else:
                    mapping = row_maps.get(track.uid, {})
                rows, length = songwriter.pattern_rows(clip.pattern, mapping,
                                                       length=length)
            else:
                rows = songwriter.events_to_rows(clip.events, length)
            if not rows:
                continue
            # L'automation part avec un clip de synthé d'une piste neuve
            # (celui d'une piste du morceau prend les réglages de son
            # modèle) ; elle empêche le repli, comme pour un morceau neuf.
            curves = {}
            if track.kind == "synth" and track.existing is None:
                ratio = target.bar / float(songwriter.BAR)
                curves = {param: [(int(round(step * songwriter.STEP * ratio)),
                                   value) for step, value in nodes]
                          for param, nodes in (clip.automation or {}).items()
                          if nodes}
            if not curves:
                rows, length = songwriter.fold(rows, length)
            rows, length = _rows_for(target.bar, rows, length)
            clips.append(songinsert.NewClip(
                track=target_index, section=number, rows=rows,
                length=length, name=label,
                new_track=new_index.get(track.uid, -1), automation=curves))
            longest = max(longest, length)
        if section.existing is None and longest:
            repeats[number] = max(1, int(round(
                int(section.bars) * target.bar / float(longest))))
    # La dernière section neuve tourne en boucle : la suite, en disposition
    # « rangées », serait la première section du morceau.
    fresh = [n for s, n in zip(project.sections, numbers)
             if s.existing is None and n in repeats]
    if fresh:
        repeats[fresh[-1]] = 0
    if not clips and not new_tracks:
        raise ValueError(tr("rien à ajouter : le projet ne contient que ce "
                            "que le morceau a déjà"))
    plan = songinsert.plan_insert(sd, target, new_tracks, clips, repeats,
                                  name=name)
    if patch is not None and len(plan.lines) >= 2:
        # Le nouveau n'est plus l'original « plus ce qui suit » : il porte
        # aussi les retouches, que le plan dit d'abord.
        plan.lines[1:2] = patch.lines[1:-1]
    plan.lines.extend(notes)
    return plan, notes


def clone_project(project: Project) -> Project:
    """Copie indépendante (pour annuler, ou pour essayer)."""
    return copy.deepcopy(project)


# --------------------------------------------------------------------------- #
# Le brouillon : le morceau en cours survit à la fermeture
# --------------------------------------------------------------------------- #

#: Version du brouillon. Un brouillon d'une autre version n'est pas repris.
DRAFT_FORMAT = 1


def dump_draft(project: Project, meta: dict | None = None) -> bytes:
    """Le projet tel quel, pour le reprendre au prochain lancement.

    ``pickle`` plutôt qu'un format écrit à la main : un projet porte des
    presets et des kits entiers, leurs documents XML compris, et rien ne doit
    s'en perdre — un son retouché, un kit dont on a changé trois rangées. Le
    fichier ne se lit que depuis le dossier de configuration de
    l'application, qui l'a écrit.
    """
    return pickle.dumps({"format": DRAFT_FORMAT, "meta": dict(meta or {}),
                         "project": project},
                        protocol=pickle.HIGHEST_PROTOCOL)


def load_draft(data: bytes) -> tuple[Project, dict]:
    """Le projet d'un brouillon, et ce qu'on avait noté avec lui.

    Lève ``ValueError`` sur un brouillon illisible ou d'une autre version.
    Un champ ajouté au code depuis l'écriture du brouillon reçoit sa valeur
    par défaut (:func:`_fill_defaults`) : ``pickle`` ne passe pas par le
    constructeur.
    """
    try:
        payload = pickle.loads(data)
    except Exception as exc:  # noqa: BLE001 - classe disparue, octets abîmés
        raise ValueError(str(exc) or type(exc).__name__) from exc
    if not isinstance(payload, dict) \
            or payload.get("format") != DRAFT_FORMAT \
            or not isinstance(payload.get("project"), Project):
        raise ValueError(tr("brouillon d'une autre version"))
    project = payload["project"]
    bare = "mix" not in getattr(project, "__dict__", {})
    mix = getattr(project, "__dict__", {}).get("mix")
    # Une console d'avant le chantier 4 : ses tranches réglaient le studio
    # de l'ordinateur, et ne savaient rien de la machine.
    studio = mix is not None and any(
        "deluge" not in getattr(strip, "__dict__", {})
        for strip in getattr(mix, "strips", {}).values()) \
        or (mix is not None and "song" not in getattr(mix, "__dict__", {}))
    _fill_defaults(project)
    _convert_master(project.mix.master)
    meta = dict(payload.get("meta") or {})
    if studio:
        note = _convert_mix(project.mix)
        if note:
            meta["converted"] = note
    if bare and project.tracks \
            and all(track.existing is None for track in project.tracks):
        # Un brouillon d'avant le chantier 2, composé ici : il se rouvre au
        # niveau où on l'entendait. Venu de la carte, il reste au neutre —
        # il sonne comme la machine le joue.
        project.mix = starting_mix()
    _adopt_origin(project)
    return project, meta


#: Les réglages de la sortie d'avant la partie D, à même le master.
_OLD_OUTPUT = ("tone", "glue", "width", "drive", "ceiling")


def _convert_master(master) -> None:
    """La sortie d'un brouillon d'avant la partie D — ton, colle, largeur,
    niveau poussé, plafond, à même le master (lus dans ``__dict__`` : la
    classe ne les a plus) — passe dans le master du fichier. Le ton devient
    la bascule de son égaliseur (:meth:`.mixer.AudioMaster.tilted` : les
    deux plateaux de la bascule d'avant, exactement) ; le son ne change
    pas, rien n'est à dire."""
    old = getattr(master, "__dict__", {})
    if not any(name in old for name in _OLD_OUTPUT):
        return
    audio = master.audio
    tone = float(old.pop("tone", 0.0) or 0.0)
    if tone:
        audio = audio.tilted(tone)
    for name in _OLD_OUTPUT[1:]:
        if name in old:
            setattr(audio, name, float(old.pop(name)))
    master.audio = audio


def _convert_mix(mix) -> str:
    """Convertit une console d'avant le chantier 4 : niveaux et places à
    l'identique ; passe-haut, grave, aigu, compression, pompe et envois au
    plus proche réglage de la machine ; le médium et les deux retours de
    l'ordinateur s'en vont. Rend ce qu'il faut en dire une fois — rien
    quand il n'y avait rien à convertir."""
    from . import mixer
    from .guide import mixing as guide_mixing

    converted = dropped = False

    def cran(value: float, low: int, high: int) -> int:
        return max(low, min(high, int(round(value))))

    def old(strip, name: str) -> float:
        """Un champ du studio d'avant, tel que le brouillon le porte."""
        try:
            return float(strip.__dict__.pop(name, 0.0) or 0.0)
        except (TypeError, ValueError):
            return 0.0

    for strip in mix.strips.values():
        machine = strip.deluge
        low_cut = old(strip, "low_cut")
        if low_cut > 0:
            machine.hpf = guide_mixing.hpf_level(low_cut)
        for name, key in (("low", "bass"), ("high", "treble")):
            db = old(strip, name)
            if abs(db) > 0.05:
                # La loi de l'égaliseur du Deluge : 40·log10(1 + c/25) dB.
                setattr(machine, key, cran(
                    25.0 * (10.0 ** (db / 40.0) - 1.0), -25, 25))
        comp = old(strip, "comp")
        if comp > 0:
            machine.comp = cran(40.0 * comp, 1, 50)
        duck = old(strip, "duck")
        if duck > 0:
            depth = mixer.DUCK_DB * min(1.0, duck)
            machine.duck = min(range(1, 51), key=lambda k: abs(
                guide_mixing.pump_cut_db(k) - depth))
        reverb = old(strip, "reverb")
        if reverb > 0:
            machine.reverb = cran(80.0 * reverb, 1, 50)
        echo = old(strip, "echo")
        if echo > 0:
            machine.echo = cran(48.0 * echo, 1, 50)
        if not machine.neutral():
            converted = True
        if abs(old(strip, "mid")) > 0.05:
            dropped = True
        old(strip, "mid_freq")
    # Les deux retours de l'ordinateur s'en vont ; un réglé, c'est dit.
    space = mix.__dict__.pop("space", None)
    if space is not None and space != mixer.Space():
        dropped = True
    if not (converted or dropped):
        return ""
    return tr("Ce brouillon date d'avant que la console règle le Deluge : "
              "son passe-haut, son égaliseur, sa compression, sa pompe et "
              "ses envois ont été convertis au plus proche réglage de la "
              "machine ; le médium et les deux retours de l'ordinateur sont "
              "partis.")


def _fill_defaults(root) -> None:
    """Donne leur valeur par défaut aux champs absents des dataclasses."""
    seen: set[int] = set()
    pile = [root]
    while pile:
        obj = pile.pop()
        if id(obj) in seen or isinstance(obj, (str, bytes, int, float,
                                               ET.Element)):
            continue
        seen.add(id(obj))
        if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            etat = getattr(obj, "__dict__", None)
            if etat is None:           # dataclass à ``__slots__``
                continue
            for champ in dataclasses.fields(obj):
                if champ.name in etat:
                    continue
                if champ.default is not dataclasses.MISSING:
                    setattr(obj, champ.name, copy.copy(champ.default))
                elif champ.default_factory is not dataclasses.MISSING:
                    setattr(obj, champ.name, champ.default_factory())
            pile.extend(etat.values())
        elif isinstance(obj, dict):
            pile.extend(obj.values())
        elif isinstance(obj, (list, tuple, set)):
            pile.extend(obj)
