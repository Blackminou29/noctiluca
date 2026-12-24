# -*- coding: utf-8 -*-
"""Page « Atelier » : le studio accompagné — un morceau, de l'idée au Deluge.

Un seul écran, trois zones (conception du 25 novembre 2026) :

* **le morceau**, toujours visible : une rangée par piste, une colonne par
  section, les notes de chaque clip en miniature ;
* **le plan de travail**, qui change avec l'étape ;
* **le guide**, à droite : ce qu'il a lu, ce qui accroche, ce qu'il
  propose.

Au-dessus, la barre du morceau — écouter, arrêter, la boucle, défaire,
refaire — et le ruban des six étapes :

1. **Idée** — une boucle faite sur le Deluge, ou un modèle composé selon
   un genre : genre, tempo, tonalité, parties, puis « Composer » ;
2. **Développer** — piste par piste, en deux volets : ses **notes**
   (clips, rouleau ou grille de batterie, variations, jouer **sur le
   Deluge**) et son **son** (variantes dans le style, kit dont on change une
   rangée) ;
3. **Structurer** — les sections : quel clip chaque piste joue dans
   chacune ;
4. **Mixer** — le niveau de chaque piste ;
5. **Masteriser** — à venir ;
6. **Sortir** — écrire le morceau sur la carte, l'exporter.

Toutes s'ouvrent d'un clic, dans le désordre si l'on veut. Le niveau
« avancé » ajoute les réglages fins — graine, couleur des accords, caractère
des sons, nature et canal des pistes, groove, rangées euclidiennes, jeu des
accords et de la basse, exports MIDI.

Les vues du plan de travail gardent les noms des cinq étapes d'avant la
refonte — ``STYLE``, ``SONS``, ``CLIPS``, ``STRUCTURE``, ``DELUGE`` — : les
brouillons rangés sur l'ordinateur les portent, et les adresses
``Atelier#Clips`` de l'accueil et du manuel y mènent toujours.

Le cœur est dans :mod:`delugeapp.core.atelier` et
:mod:`delugeapp.core.guide` ; la page ne fait que les montrer et les faire
jouer. Tout rendu audio part dans un fil.
"""

from __future__ import annotations

import copy
import dataclasses
import functools
import json
import logging
import math
import os
import random
import time
from pathlib import Path

import numpy as np
from PyQt6.QtCore import QEvent, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ...core import (atelier, atelierstore, automation, conditions,
                     genres as genres_mod, guide as guide_mod, loudness,
                     mastering as mastering_core, mixanalysis, mixdsp, mixer,
                     rhythm, songmaster, theory, variation)
from ...i18n import (N_, counted, decimal, language, plural, tr,
                     untranslated)
from ..theme import (GREY_LIGHT, PAD, PAD_CYAN, PAD_GREEN, PAD_MINT,
                     STAGE_COLORS, accent_qss)
from ..widgets.atelierviews import ClipView, SectionMatrix, part_color
from ..widgets.common import (Card, EmptyState, GrilleAdaptative,
                              RangeeSouple, SectionTitle, hint_in_list,
                              pad_dot)
from ..widgets.console import (ConsoleStrip, DelugeMasterPane,
                               LoudnessMeter, MixSpectrum, OutputStrip,
                               StripPane)
from ..widgets.mastering import (MODULE_TITLES, AudioMasterPane,
                                 CorrelationMeter, GainReduction,
                                 LevelTimeline)
from ..widgets.piano import PianoKeys
from ..widgets.studio import GuidePanel, SongBar, StageRibbon, Zone
from .base import Page, _sans_accents, avance, tool_button
# Les curseurs du style : ceux du Générateur, avec leurs explications.
from .generator import MACROS

log = logging.getLogger(__name__)

#: Gammes proposées : celles qu'on joue en musique électronique d'abord.
SCALES = ("mineur", "majeur", "dorien", "phrygien", "mixolydien", "lydien",
          "mineur harmonique", "pentatonique mineure",
          "pentatonique majeure", "blues")

#: Longueurs proposées pour un clip neuf, en mesures.
CLIP_BARS = (1, 2, 4, 8)

#: Les rangées qu'une batterie de l'atelier montre toujours, même sans coup :
#: de quoi ajouter un clap ou un charleston à la souris.
BASIC_ROWS = ("Kick", "Snare", "Clap", "HatC", "HatO")

#: Les vues du plan de travail, par leur nom — celui des étapes d'avant la
#: refonte, que les brouillons rangés portent encore. Ce qu'on fait à chaque
#: étape, c'est :data:`STAGES` qui le dit.
STEPS: tuple[str, ...] = (N_("Style"), N_("Sons"), N_("Clips"),
                          N_("Structure"), N_("Deluge"), N_("Mixer"),
                          N_("Masteriser"))

#: Index des vues, pour lire le code.
STYLE, SONS, CLIPS, STRUCTURE, DELUGE, MIX, MASTER = range(7)

#: Les six étapes du studio — leurs noms sont ceux du guide
#: (:data:`guide.STAGES`) — : ce qu'on y fait, et leurs vues. La première
#: vue d'une étape est celle qu'on y ouvre.
STAGES: tuple[tuple[str, tuple[int, ...]], ...] = (
    (N_("Partez d'une boucle faite sur le Deluge, ou d'un modèle composé "
        "selon un genre."), (STYLE,)),
    (N_("Piste par piste : ses notes, ses variations, son son. Le guide dit "
        "ce qui accroche et ce qui manque."), (CLIPS, SONS)),
    (N_("Les sections du morceau, dans l'ordre : quel clip chaque piste "
        "joue dans chacune."), (STRUCTURE,)),
    (N_("La console : le niveau, la place et l'espace de chaque piste — "
        "réglés en écoutant."), (MIX,)),
    (N_("Le son d'ensemble du morceau fini : sa destination, son niveau, "
        "sa couleur — mesurés sur le morceau entier."), (MASTER,)),
    (N_("Écrivez le morceau sur la carte : il part sur le Deluge par le "
        "câble. Exports MIDI et audio."), (DELUGE,)),
)

#: Index des étapes.
IDEA, DEVELOP, STRUCTURING, MIXING, MASTERING, OUTPUT = range(6)

#: Les morceaux que montre la première porte de l'étape Idée : les derniers
#: reçus du Deluge, puis les plus récents de la carte.
RECENT_SONGS = 8

#: En dessous de cette largeur de page, le guide s'ouvre par-dessus le plan
#: de travail au lieu de le pousser.
GUIDE_FLOATS_UNDER = 1100
#: En dessous de cette hauteur de page, la grille du morceau serre ses
#: rangées.
COMPACT_UNDER = 640
#: À partir de cette hauteur, la console montre le spectre et la tranche
#: choisie l'un sous l'autre ; en dessous, l'un ou l'autre, par ses volets.
MIX_BOTH_OVER = 400
#: La plus grande largeur du volet de la console : au-delà, la place va aux
#: tranches.
MIX_PANE_MAX = 460

#: Les gestes de la console, pour [Défaire] : ce que règle chaque bouton
#: d'une tranche — sa place, et les réglages de la machine
#: (:class:`mixer.DelugeStrip`) —, la marge de la sortie, et le master du
#: Deluge (:class:`mixer.DelugeMaster`, clés ``song_…``).
MIX_GESTURES: dict[str, str] = {
    "gain": N_("niveau de la piste"), "pan": N_("place de la piste"),
    "hpf": N_("passe-haut"), "bass": N_("égaliseur"),
    "treble": N_("égaliseur"), "bass_freq": N_("égaliseur"),
    "treble_freq": N_("égaliseur"), "comp": N_("compression"),
    "comp_ratio": N_("compression"), "comp_attack": N_("compression"),
    "comp_release": N_("compression"), "duck": N_("pompe"),
    "reverb": N_("envoi vers la réverbération"),
    "echo": N_("écho"), "echo_time": N_("écho"),
    "song_comp": N_("colle du Deluge"),
    "song_comp_ratio": N_("colle du Deluge"),
    "song_comp_attack": N_("colle du Deluge"),
    "song_comp_release": N_("colle du Deluge"),
    "song_comp_hpf": N_("colle du Deluge"),
    "song_comp_blend": N_("colle du Deluge"),
    "song_room": N_("réverbération du Deluge"),
    "song_damping": N_("réverbération du Deluge"),
    "song_width": N_("réverbération du Deluge"),
    "master": N_("marge de la sortie"),
    "target": N_("destination du morceau"),
    "machine": N_("couleur de la sortie"),
    "reference": N_("morceau de référence"),
    # Une proposition du guide gardée : des réglages de console, d'un geste.
    "guide": N_("proposition de mixage"),
    # Le master du fichier (partie D) : toute la chaîne proposée, ou la
    # proposition d'un module.
    "propose": N_("mastering proposé"),
    "audio_module": N_("proposition de l'assistant"),
}
#: Le nom d'un geste sur chaque module du master du fichier ; ses champs
#: font les clés ``audio_…`` de :data:`MIX_GESTURES`.
_AUDIO_GESTURES = {"clean": N_("nettoyage du fichier"),
                   "eq": N_("égaliseur du fichier"),
                   "dyn": N_("dynamique du fichier"),
                   "warmth": N_("chaleur du fichier"),
                   "width": N_("largeur du fichier"),
                   "level": N_("niveau du fichier")}
MIX_GESTURES.update(("audio_" + field, _AUDIO_GESTURES[module])
                    for module, fields in mixer.MODULES.items()
                    for field in fields)
#: Le nom d'une proposition de [Proposer un mastering], selon sa force.
_STRENGTH_NAMES = {"leger": N_("Proposition légère"),
                   "equilibre": N_("Proposition équilibrée"),
                   "appuye": N_("Proposition appuyée")}
#: Les réglages de la sortie qui ne changent rien au son : les toucher ne
#: périme pas la mesure du morceau.
MIX_SILENT = ("target", "reference")

#: Le fichier fini : ses profondeurs (:data:`atelier.EXPORT_BITS`), et ce
#: qu'on écrit de ses pistes à côté (:data:`atelier.EXPORT_STEMS`).
EXPORT_FORMATS: tuple[tuple[int, str], ...] = (
    (24, N_("WAV 24 bits")), (16, N_("WAV 16 bits")))
EXPORT_PARTS: tuple[tuple[str, str], ...] = (
    ("", N_("Le morceau seul")),
    ("mixed", N_("Avec ses pistes mixées")),
    ("raw", N_("Avec ses pistes brutes")))

#: Les destinations d'un morceau fini (:data:`mixer.TARGETS`) : leur nom, et
#: ce qu'elles veulent dire — la cible s'y écrit à la place de ``%d``.
MASTER_TARGETS: tuple[tuple[str, str, str], ...] = (
    ("streaming", N_("Écoute en ligne"),
     N_("Pour les plateformes d'écoute : elles ramènent tous les morceaux "
        "au même niveau, %d LUFS — un morceau plus fort y est baissé, et n'y "
        "gagne rien")),
    ("club", N_("Club"),
     N_("Pour être joué fort, entre d'autres morceaux : %d LUFS, au prix "
        "d'une partie de la dynamique")),
    ("dynamique", N_("Dynamique"),
     N_("Un mastering qui garde ses écarts de niveau : %d LUFS, pour une "
        "écoute attentive")),
    ("libre", N_("Libre"),
     N_("Aucune cible : le niveau du morceau se lit, sans verdict")),
)

#: Les réglages du master du Deluge qui changent les pistes elles-mêmes —
#: la réverbération du morceau est dans leur calcul — ; les autres, le
#: compresseur maître, le moteur les prend en jouant.
SONG_RECOMPUTE = ("room", "damping", "width")


def stage_of(view: int) -> int:
    """L'étape du studio qui montre la vue ``view``."""
    for stage, (_aide, views) in enumerate(STAGES):
        if int(view) in views:
            return stage
    return IDEA


def stage_name(stage: int) -> str:
    """Le nom de l'étape, en français : il se traduit à l'affichage."""
    return guide_mod.STAGES[max(0, min(len(STAGES) - 1, int(stage)))]

#: Gestes que [Défaire] sait remonter.
UNDO_LIMIT = 60

#: Sons essayés gardés par piste.
HISTORY_LIMIT = 40


def draft_paths() -> tuple[Path, Path]:
    """Le brouillon de l'atelier et sa fiche, dans le dossier de
    configuration — lu à l'appel : les tests le détournent."""
    from ... import config as config_mod

    base = Path(config_mod.CONFIG_DIR) / "atelier"
    return base / "brouillon.pickle", base / "brouillon.json"


def drafts_dir() -> Path:
    """Le dossier des brouillons rangés (:mod:`.atelierstore`) — lu à
    l'appel, comme :func:`draft_paths`."""
    from ... import config as config_mod

    return Path(config_mod.CONFIG_DIR) / "atelier" / "brouillons"


def guide_path() -> Path:
    """La mémoire du guide — ce que l'utilisateur a dit vouloir —, dans le
    dossier de configuration ; lu à l'appel, comme :func:`draft_paths`."""
    from ... import config as config_mod

    return Path(config_mod.CONFIG_DIR) / "guide.json"


def _summary(genre: str, song_name: str, root: int, scale: str, bars: int,
             tempo: float) -> str:
    """« Genre · tonalité · durée » : l'en-tête de l'atelier et l'accueil."""
    from ...core.units import human_duration

    debut = ("« %s »" % song_name) if song_name else \
        genres_mod.genre(genre).label
    if bars:
        fin = plural(bars, N_("%d mesure, %s"), N_("%d mesures, %s")) % (
            bars, human_duration(bars * 4 * 60.0 / max(1.0, float(tempo))))
    else:
        fin = "%g BPM" % tempo
    return "%s · %s · %s" % (
        debut, theory.note_to_name(int(root), with_octave=False) + " "
        + tr(scale), fin)


def _origin(genre: str, song_name: str) -> str:
    """D'où vient le morceau : « SONG047 · du Deluge », ou son genre."""
    return tr("%s · du Deluge") % song_name if song_name \
        else genres_mod.genre(genre).label


def _ribbon_lines(lines) -> list[tuple[str, bool]]:
    """Les six lignes du ruban telles qu'une fiche les garde — ``(une
    ligne, faite ?)`` —, ou rien si ce n'est pas cela : l'accueil n'en
    invente pas."""
    try:
        paires = [(ligne[0], ligne[1]) for ligne in lines]
    except (TypeError, IndexError, KeyError):
        return []
    if len(paires) != len(STAGES) or not all(
            isinstance(texte, str) and isinstance(fait, bool)
            for texte, fait in paires):
        return []
    return paires


def draft_state() -> dict | None:
    """Ce que l'accueil dit d'un morceau laissé à la dernière séance, sans
    relire le brouillon lui-même : sa fiche suffit. Les mêmes clés que
    ``ctx.atelier_state`` : le résumé, l'étape (son nom, son rang), d'où
    vient le morceau, et ce que le ruban disait de chacune des six."""
    _data, fiche = draft_paths()
    try:
        meta = json.loads(fiche.read_text(encoding="utf-8"))
        # La fiche garde le nom de la vue ; l'accueil dit l'étape du studio
        # qui la montre — « Clips », rangé avant la refonte, mène à
        # « Développer ».
        noms = list(STEPS)
        vue = meta.get("step", STEPS[0])
        etape = stage_of(noms.index(vue)) if vue in noms else DEVELOP
        genre, nom = meta.get("genre", "techno"), meta.get("song_name", "")
        langue = language()
        return {"summary": _summary(
                    genre, nom, int(meta.get("root", 57)),
                    meta.get("scale", "mineur"), int(meta.get("bars", 0)),
                    float(meta.get("tempo", 120))),
                "step": stage_name(etape), "stage": etape,
                "origin": _origin(genre, nom),
                # Les phrases du ruban sont dans la langue de la séance qui
                # les a laissées : dans une autre, elles ne se montrent pas.
                "stages": _ribbon_lines(meta.get("stages"))
                if meta.get("lang") == langue else [],
                "lang": langue}
    except (OSError, ValueError, TypeError, AttributeError):
        return None


class _ClipChips(QListWidget):
    """Les clips d'une piste, en pastilles qui passent à la ligne.

    La liste prend la hauteur de ses rangées — une quand tout tient, deux
    au plus, puis elle défile — et laisse le reste à la grille : à
    980 × 700, une rangée vide sous un seul clip coûtait le bas du rouleau.
    """

    UNE_RANGEE = 46
    DEUX_RANGEES = 84

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFlow(QListWidget.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setSpacing(4)
        self.setFixedHeight(self.UNE_RANGEE)
        self._ajuste = False

    def fit(self) -> None:
        """Ajuste la hauteur aux rangées qu'occupent les pastilles."""
        if self._ajuste:
            return
        self._ajuste = True
        try:
            self.doItemsLayout()
            bas = 0
            if self.count():
                bas = self.visualItemRect(self.item(self.count() - 1)).bottom()
            hauteur = self.DEUX_RANGEES if bas > self.UNE_RANGEE - 8 \
                else self.UNE_RANGEE
            if hauteur != self.height():
                self.setFixedHeight(hauteur)
        finally:
            self._ajuste = False

    def resizeEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().resizeEvent(event)
        self.fit()


class AtelierPage(Page):
    """L'atelier du compositeur."""

    TITLE = N_("Atelier")
    ICON = "atelier"
    EMPTY_DETAIL = N_("L'atelier compose sans carte ; il lui faut la carte "
                      "pour écrire le morceau, et ses échantillons pour "
                      "bâtir un kit.")
    #: On compose et on écoute sans carte : seule l'écriture en a besoin.
    NEEDS_CARD = False
    LISTENS = True

    @property
    def color(self) -> str:
        """La couleur des commandes de l'écran : celle de l'étape affichée —
        l'ambre de l'Idée, le vert de Développer, le bleu de Structurer… La
        colonne de navigation, elle, garde le rouge de l'atelier."""
        return STAGE_COLORS[getattr(self, "_stage_shown", IDEA)]

    #: Ouvrir « Deluge en direct ».
    liveRequested = pyqtSignal()
    #: Échanger tout de suite avec le Deluge branché.
    syncRequested = pyqtSignal()
    #: Aller sur une autre page : le morceau écrit, dans Morceaux.
    navigateRequested = pyqtSignal(str)

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self._project: atelier.Project | None = None
        self._uid: int | None = None
        self._clip_key: str | None = None
        #: Le fichier fini s'écrit dans un fil ; avant lui, son plan attend
        #: la mesure du morceau — ``(fichier, bits, pistes)``.
        self._exporting = False
        self._export_request: tuple | None = None
        #: [Reporter le mixage sur le Deluge] : cochée tant qu'on ne la
        #: décoche pas, pour ce morceau.
        self._report_wanted = True
        #: Un brouillon attend la carte pour relire les sons de son morceau
        #: (:meth:`_reread_sounds`).
        self._sounds_due = False
        #: La piste pour laquelle la rangée « Automation » a ses valeurs.
        self._auto_for: int | None = None
        #: Le rendu de chaque partie et de la batterie, d'une écoute à
        #: l'autre : un geste ne refait que ce qu'il change
        #: (:func:`render.render_parts`).
        self._render_cache: dict = {}
        #: Ce qui joue vient-il de la copie du projet qu'une proposition du
        #: guide qui règle la machine fait entendre ? Elle se rend dans le
        #: même cache, à part (:class:`atelier.CacheView`).
        self._preview_rendered = False
        self._section = 0
        self._variants: list = []
        self._genre = "techno"
        self._macros: dict[str, QSlider] = {}
        self._genre_buttons: dict[str, object] = {}
        self._part_checks: dict[str, QCheckBox] = {}
        self._part_kinds: dict[str, QComboBox] = {}
        self._part_channels: dict[str, QSpinBox] = {}
        #: Le style a changé depuis la composition : « Recomposer ».
        self._style_dirty = False
        #: Le tempo que prendra la prochaine composition : celui du genre
        #: choisi depuis le morceau en cours, tant qu'on n'a pas réglé le
        #: compteur. ``None`` : celui du compteur.
        self._next_tempo: int | None = None
        #: La progression proposée avant de composer ; ``None`` : celle du
        #: style.
        self._chords: list[dict] | None = None
        self._chords_seed = 0
        self._chord_rolls = 0
        #: Sons et kit arrivés d'une autre page avant qu'un morceau existe :
        #: partie -> (preset, réglages du générateur, retouché), et le kit.
        self._pending_sounds: dict[str, tuple] = {}
        self._pending_kit = None
        #: Échantillons déjà essayés par rangée du kit, pour « Autre son ».
        self._kit_tried: dict[int, set] = {}
        self._kit_rolls = 0
        #: La vue la plus avancée qu'on ait ouverte : la fiche d'un
        #: brouillon la garde.
        self._reached = 0
        #: La vue que chaque étape a montrée en dernier : Développer en a
        #: deux, et rend celle qu'on avait laissée.
        self._stage_view: dict[int, int] = {}
        #: Le guide : ouvert ou replié, dans une fenêtre large et dans une
        #: fenêtre étroite — où il s'ouvre par-dessus le plan de travail.
        self._guide_open = {False: True, True: False}
        #: La fenêtre est-elle étroite ? ``None`` tant qu'on ne l'a pas
        #: mesurée.
        self._guide_floats: bool | None = None
        #: La fenêtre est-elle basse ? La zone du morceau se serre.
        self._compact = False
        #: Ce que le guide a à dire du morceau, à l'instant
        #: (:class:`guide.Bilan`) ; ``None`` sans morceau.
        self._bilan = None
        #: Ce que le ruban dit de chacune des six étapes — ``(une ligne,
        #: faite ?)`` —, tel que le guide l'a dit en dernier : l'accueil et
        #: la fiche du brouillon le redisent.
        self._ribbon_state: list[tuple[str, bool]] = []
        #: Le constat choisi dans le panneau : le rouleau cercle ses notes
        #: et montre l'autre piste en fantôme.
        self._marked = ""
        #: La mémoire du guide, et le fichier d'où elle vient.
        self._guide_memory: tuple[Path, object] | None = None
        #: Le guide se refait un instant après le dernier geste : une note
        #: qu'on dessine ne lance pas une lecture du morceau par clic.
        self._guide_timer = QTimer(self)
        self._guide_timer.setSingleShot(True)
        self._guide_timer.setInterval(300)
        self._guide_timer.timeout.connect(self._guide_now)
        self._last_written = ""
        #: Défaire, refaire : le projet tel qu'il était avant chaque geste,
        #: avec la vue d'alors — ``(geste, projet, (piste, clip, section,
        #: étape))``.
        self._undo_stack: list[tuple] = []
        self._redo_stack: list[tuple] = []
        self._last_gesture = ("", 0.0)
        #: Les sons qu'une piste a eus avant le sien : ``uid -> [(nom,
        #: son)]``, le plus récent à la fin. Hors du projet : défaire ne les
        #: efface pas, et ils ne pèsent pas sur chaque instantané.
        self._sound_history: dict[int, list[tuple[str, tuple]]] = {}
        #: Le brouillon s'écrit un instant après le dernier geste.
        self._draft_timer = QTimer(self)
        self._draft_timer.setSingleShot(True)
        self._draft_timer.setInterval(800)
        # La méthode elle-même, pas ``guard`` : PyQt débranche une méthode
        # liée quand la page est détruite, pas une fermeture. Par ``guard``,
        # la minuterie tirait sur une page en cours de destruction — un
        # plantage net de la suite de tests (7 novembre 2026).
        # ``save_draft`` a son propre rempart.
        self._draft_timer.timeout.connect(self.save_draft)
        self._live_timer = QTimer(self)
        self._live_timer.setInterval(250)
        self._live_timer.timeout.connect(self.guard(self._watch_live))
        #: L'écoute de l'ordinateur : en boucle ou une seule fois ; les
        #: pistes qu'on fait taire, celle qu'on isole — pour l'oreille
        #: seulement, le morceau écrit n'en sait rien.
        self._loop_on = True
        self._muted: set[int] = set()
        self._solo: int | None = None
        #: Ce qui joue — ``("clip", piste, clé, pas)`` ou ``("section",
        #: rang, pas)`` — et le tempo de son rendu : la tête de lecture
        #: s'en sert.
        self._heard: tuple | None = None
        self._heard_bpm = 120.0
        self._heard_loop = False
        #: Numéro de la dernière écoute demandée. Un rendu qui arrive avec
        #: un numéro dépassé — une autre écoute demandée depuis, ou
        #: [Arrêter] — ne joue pas : sans cela, le son partait après qu'on
        #: l'avait arrêté.
        self._listen_serial = 0
        self._listen_worker = None
        #: L'écoute en direct : le moteur de mixage, que le lecteur tire
        #: pendant qu'on règle (:meth:`_play_tracks`). ``_live`` : c'est
        #: lui qui joue ; ``_live_refused`` : la sortie audio n'a pas su, on
        #: ne le lui redemande pas ; ``_live_source`` : la batterie qui
        #: commande la pompe ; ``_heard_rule`` : ce qui s'entend, muettes et
        #: solo comptés, redemandé à chaque geste.
        self._engine: mixer.Engine | None = None
        #: L'éditeur de clip — le rouleau en grand, dans une fenêtre à part
        #: (:mod:`..clipeditor`) ; ``None`` tant qu'on ne l'a pas ouvert.
        self._clip_editor = None
        self._live = False
        self._live_refused = False
        self._live_source: int | None = None
        self._heard_rule = None
        #: La console : la piste que le volet Tranche montrait ; un curseur
        #: ou un bouton que la souris tient — tout ce qu'elle en fait
        #: jusqu'à le lâcher n'est qu'un geste.
        self._shown_uid: int | None = None
        self._mix_held = False
        #: Le volet demandé (0 le spectre, 1 la tranche) ; et si la console
        #: a la hauteur de montrer les deux à la fois.
        self._mix_pane = 0
        self._mix_both = False
        #: Les vumètres suivent ce qu'on entend, trente fois par seconde.
        self._meter_timer = QTimer(self)
        self._meter_timer.setInterval(33)
        # La méthode elle-même, comme pour le brouillon : elle a son rempart.
        self._meter_timer.timeout.connect(self._show_meters)
        #: Le morceau entier : ses pistes brutes, rangées sur le disque ; sa
        #: mesure — ``None`` tant qu'il n'est pas mesuré —, périmée dès
        #: qu'un geste change ce qu'on entendrait ; celle du morceau de
        #: référence, son fichier, et le dernier fichier qu'on a essayé de
        #: lire.
        self._song_tracks = atelier.SongTracks()
        self._song_measure: mixer.SongMeasure | None = None
        self._measure_stale = False
        self._measure_serial = 0
        self._measure_worker = None
        self._reference: mixer.SongMeasure | None = None
        self._reference_path = ""
        self._reference_tried = ""
        #: La mesure repart d'elle-même une seconde après le dernier réglage.
        self._measure_timer = QTimer(self)
        self._measure_timer.setSingleShot(True)
        self._measure_timer.setInterval(1000)
        self._measure_timer.timeout.connect(self._measure_again)
        #: Le niveau à pousser pour que le morceau atteigne la cible de sa
        #: destination (:func:`mixer.reach_target`), calculé dans un fil à
        #: la suite de sa mesure : c'est lui que le point « niveau » du
        #: guide propose. ``None`` tant qu'il n'est pas là.
        self._reach_drive: float | None = None
        self._reach_worker = None
        #: Le mélange mesuré pour le guide (:func:`mixanalysis.measure` : la
        #: section la plus pleine, passée par la console) — ``None`` tant
        #: qu'il ne l'est pas. Périmé d'entrée, et dès qu'un geste change ce
        #: qu'on entendrait : il se mesure en entrant à l'étape Mixer, puis
        #: six dixièmes de seconde après le dernier geste.
        self._mix_measure: mixanalysis.MixMeasure | None = None
        self._mix_stale = True
        self._mix_serial = 0
        self._mix_worker = None
        self._mix_timer = QTimer(self)
        self._mix_timer.setSingleShot(True)
        self._mix_timer.setInterval(600)
        self._mix_timer.timeout.connect(self._measure_mix_again)
        #: Le mixage d'une proposition du guide qu'on écoute « Avec… » : le
        #: moteur le joue à la place de celui du projet — jusqu'à « Tel
        #: quel », un geste de console, une autre écoute, ou l'arrêt.
        self._preview_mix: mixer.Mix | None = None
        #: Ce qu'on entend (partie D) : ``"fichier"`` — la chaîne du master
        #: du fichier, ce que sera l'export — ou ``"deluge"`` — la sortie de
        #: la machine, ce que jouera le morceau écrit. Un état de la page,
        #: pas du projet.
        self._listen_mode = "fichier"
        #: L'écoute de contrôle — ``"mono"``, ``"phone"`` — ou rien.
        self._check: str | None = None
        #: Ce que l'assistant dit de chaque module, d'après la mesure.
        self._module_advice: dict | None = None
        #: La chaîne que l'assistant propose, qu'on écoute avant de la
        #: garder ; d'où elle vient — ``"propose"`` ou un module —, les
        #: réglages qu'elle pose (tous pour [Proposer un mastering], ceux du
        #: module sinon : le reste de la chaîne reste celui du projet), sa
        #: force, et son niveau intégré, mesuré à part pour l'écoute à niveau
        #: égal — ``None`` tant qu'il n'est pas mesuré avec la mesure
        #: d'aujourd'hui.
        self._candidate: mixer.AudioMaster | None = None
        self._candidate_from = ""
        self._candidate_fields: tuple[str, ...] = ()
        self._candidate_strength = "equilibre"
        self._candidate_level: float | None = None
        self._candidate_serial = 0
        self._candidate_worker = None
        #: La copie du projet qu'on fait entendre avec la proposition : on
        #: l'écoute tant que le moteur la joue (:attr:`_hearing_candidate`).
        self._candidate_twin: mixer.Mix | None = None
        #: La force de [Proposer un mastering].
        self._strength = "equilibre"
        #: Une proposition demandée avant la mesure : elle la suit.
        self._propose_pending = False
        #: Où commence, dans le morceau, ce qu'on écoute — en secondes.
        self._heard_start = 0.0
        self._play_timer = QTimer(self)
        self._play_timer.setInterval(40)
        # La méthode elle-même, comme pour le brouillon : elle a son rempart.
        self._play_timer.timeout.connect(self._follow_playback)
        #: Ce qu'on écoute en boucle a changé — un coup dessiné, une piste
        #: coupée, un volume : le rendu est refait un instant après le
        #: dernier geste, et prend la place de l'ancien sans que la boucle
        #: perde la mesure.
        self._relisten_timer = QTimer(self)
        self._relisten_timer.setSingleShot(True)
        self._relisten_timer.setInterval(180)
        self._relisten_timer.timeout.connect(self._relisten_now)

    # -- construction ------------------------------------------------------- #

    def build(self) -> None:
        outer = QVBoxLayout(self.content())
        outer.setContentsMargins(PAD, PAD, PAD, PAD)
        outer.setSpacing(8)

        # La barre du morceau : écouter, arrêter, la boucle ; le morceau sur
        # son écran ; défaire, refaire ; le menu Morceau. C'est le lecteur
        # du studio : dans la fenêtre de l'application, elle monte dans la
        # barre du haut (:meth:`top_deck`) ; ici, seule, la page la garde en
        # tête.
        self._song_bar = SongBar()
        barre = self._song_bar
        self._listen_song_button = barre.play_button
        # La barre dit « Lance l'écoute » ; ce que la touche joue ici, c'est
        # le registre des explications qui le dit (``ui/aide.py``).
        self._listen_song_button.setToolTip("")
        self._listen_song_button.clicked.connect(
            self.guard(self._listen_song))
        self._stop_button = barre.stop_button
        self._stop_button.clicked.connect(self.guard(self._stop))
        self._loop_song_button = barre.loop_button
        self._loop_song_button.setChecked(self._loop_on)
        self._loop_song_button.clicked.connect(self.guard(self._loop_toggled))
        self._undo_button = barre.undo_button
        self._undo_button.clicked.connect(self.guard(self._undo))
        self._redo_button = barre.redo_button
        self._redo_button.clicked.connect(self.guard(self._redo))
        for libelle, geste in (
                (tr("Ouvrir un morceau du Deluge…"), self._import_song),
                (tr("Brouillons…"), self._open_drafts)):
            barre.menu().addAction(libelle).triggered.connect(
                self.guard(geste))
        # Sur la page seulement : un champ de texte qui a le clavier garde
        # son propre Ctrl+Z.
        for touches, geste in ((QKeySequence.StandardKey.Undo, self._undo),
                               (QKeySequence.StandardKey.Redo, self._redo)):
            raccourci = QShortcut(QKeySequence(touches), self)
            raccourci.setContext(
                Qt.ShortcutContext.WidgetWithChildrenShortcut)
            raccourci.activated.connect(self.guard(geste))
        # F11 : le clip en grand — tant que l'atelier est la page montrée.
        agrandir = QShortcut(QKeySequence(Qt.Key.Key_F11), self)
        agrandir.setContext(Qt.ShortcutContext.WindowShortcut)
        agrandir.activated.connect(self.guard(self._open_clip_editor))
        outer.addWidget(barre)

        # Les six étapes : un clic demande, la page montre.
        self._ribbon = StageRibbon([tr(nom) for nom in guide_mod.STAGES])
        self._ribbon.stageClicked.connect(self.guard(self.show_stage))
        for (aide, _vues), bouton in zip(STAGES, self._ribbon.buttons):
            bouton.set_hint(tr(aide))
        outer.addWidget(self._ribbon)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(8)
        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(8)
        left.addWidget(self._build_song_zone())
        left.addWidget(self._build_work_zone(), 1)
        body.addLayout(left, 1)
        # Le guide n'est pas dans la disposition : il se pose sur la place
        # qu'elle lui garde — toute sa largeur dans une fenêtre large, celle
        # de sa languette dans une fenêtre étroite, où il s'ouvre par-dessus
        # le plan de travail.
        self._guide_slot = QWidget()
        self._guide_slot.setFixedWidth(GuidePanel.TAB_WIDTH)
        # Sa place bouge quand la disposition s'établit : le guide la suit.
        self._guide_slot.installEventFilter(self)
        body.addWidget(self._guide_slot)
        outer.addLayout(body, 1)
        self._guide = GuidePanel(self.content())
        self._guide.collapsedChanged.connect(
            self.guard(self._guide_folded))
        self._guide.nextRequested.connect(self.guard(self._next_stage))
        self._guide.listenRequested.connect(self.guard(self._listen_fix))
        self._guide.adviceRequested.connect(self.guard(self._listen_advice))
        self._guide.applyRequested.connect(self.guard(self._apply_fix))
        self._guide.meantRequested.connect(self.guard(self._accept_finding))
        self._guide.selected.connect(self.guard(self._show_finding))
        #: « Étape suivante », au pied du guide.
        self._next_button = self._guide.next_button

        self._pick_genre("techno")
        self._show_scale()
        self._step_changed(STYLE)
        self._update_actions()
        self._load_draft()

    def top_deck(self) -> QWidget | None:
        """La barre du morceau : la barre du haut de la fenêtre la loge tant
        que l'atelier est affiché."""
        self._ensure_built()
        return getattr(self, "_song_bar", None)

    def output_reading(self) -> str:
        """Le niveau court de ce que joue le moteur, tel que la tranche de
        sortie le dit ; rien quand rien ne joue."""
        return getattr(self, "_reading", "")

    def _wrap_step(self, content: QWidget, step: int) -> QWidget:
        """Une vue, et ce qu'elle montre tant qu'il n'y a pas de morceau :
        un mot sur ce qui manque, et les deux façons de commencer."""
        pile = QStackedWidget()
        vide = EmptyState(tr("Pas encore de morceau"), "atelier",
                          tr("Composer un morceau"),
                          detail=tr("Choisissez un style à l'étape Idée et "
                                    "composez, ou ouvrez un morceau "
                                    "enregistré sur le Deluge."),
                          color=STAGE_COLORS[stage_of(step)],
                          action2=tr("Ouvrir un morceau du Deluge…"))
        vide.actionClicked.connect(self.guard(lambda: self.show_step(STYLE)))
        vide.action2Clicked.connect(self.guard(self._import_song))
        pile.addWidget(content)
        pile.addWidget(vide)
        pile.setProperty("etape", step)
        return pile

    # -- le morceau, toujours visible --------------------------------------- #

    def _build_song_zone(self) -> QWidget:
        """La zone du morceau : sa grille — pistes en rangées, sections en
        colonnes —, et de quoi lui ajouter ou lui retirer une piste."""
        zone = Zone(tr("Le morceau"), PAD_GREEN)
        self._song_zone = zone
        entete = zone.header()
        self._new_part = QComboBox()
        for part in atelier.PARTS:
            self._new_part.addItem(tr(part), part)
        entete.addWidget(self._new_part)
        self._new_kind = avance(QComboBox())
        for kind, label in atelier.KINDS.items():
            self._new_kind.addItem(tr(label), kind)
        self._new_kind.setCurrentIndex(self._new_kind.findData("synth"))
        entete.addWidget(self._new_kind)
        # « Ajouter » et « Retirer » : la liste d'à côté dit quelle partie,
        # la grille quelle piste est choisie.
        self._add_track_button = tool_button(tr("Ajouter"), "plus")
        self._add_track_button.clicked.connect(self.guard(self._add_track))
        entete.addWidget(self._add_track_button)
        self._remove_track_button = tool_button(tr("Retirer"), "minus")
        self._remove_track_button.clicked.connect(
            self.guard(self._remove_track))
        entete.addWidget(self._remove_track_button)

        self._matrix = SectionMatrix()
        self._matrix.cellClicked.connect(self.guard(self._cell_clicked))
        self._matrix.cellOpened.connect(self.guard(self._cell_opened))
        self._matrix.sectionClicked.connect(
            self.guard(self._section_clicked))
        self._matrix.cellMenuRequested.connect(self.guard(self._cell_menu))
        self._matrix.muteToggled.connect(self.guard(self._toggle_mute))
        self._matrix.soloToggled.connect(self.guard(self._toggle_solo))
        self._matrix.trackSelected.connect(self.guard(self._select_track))
        self._matrix.suiteClicked.connect(
            self.guard(lambda: self.show_stage(STRUCTURING)))
        self._matrix_scroll = QScrollArea()
        # La matrice demande de quoi montrer chaque section
        # (``minimumSizeHint``) : la zone l'étend, et défile au-delà.
        self._matrix_scroll.setWidgetResizable(True)
        self._matrix_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._matrix_scroll.setWidget(self._matrix)
        zone.body().addWidget(self._matrix_scroll, 1)
        # Ce que fait un clic sur une case dépend de l'étape : la ligne le
        # dit.
        self._grid_hint = QLabel("")
        self._grid_hint.setProperty("role", "subtitle")
        self._grid_hint.setWordWrap(True)
        zone.body().addWidget(self._grid_hint)
        self._song_empty = QLabel(tr(
            "Pas encore de morceau : ouvrez une boucle faite sur le Deluge, "
            "ou composez un modèle — c'est l'étape Idée."))
        self._song_empty.setProperty("role", "subtitle")
        self._song_empty.setWordWrap(True)
        zone.body().addWidget(self._song_empty)
        return zone

    # -- le plan de travail -------------------------------------------------- #

    def _build_work_zone(self) -> QWidget:
        """Le plan de travail : ce que montre l'étape affichée."""
        zone = Zone(tr("Plan de travail"), STAGE_COLORS[IDEA])
        self._work_zone = zone
        # [Composer] reste en vue, en tête du plan de travail : au pied
        # d'une vue qui défile, il aurait fallu le chercher.
        self._compose_button = tool_button(tr("Composer le morceau"), "wand",
                                           primary=True)
        self._compose_button.clicked.connect(self.guard(self._compose))
        zone.header().addWidget(self._compose_button)
        # [Morceau entier] : aux étapes Mixer et Masteriser, où l'on règle
        # en écoutant.
        self._whole_button = tool_button(tr("Morceau entier"), "play")
        self._whole_button.clicked.connect(self.guard(self._listen_whole))
        zone.header().addWidget(self._whole_button)
        # Ce qu'on entend, aux étapes Mixer, Masteriser et Sortir : la
        # sortie de la machine ou le fichier.
        self._listen_bar = QWidget()
        bar = QHBoxLayout(self._listen_bar)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(4)
        label = QLabel(tr("À l'écoute :"))
        label.setProperty("role", "hint")
        bar.addWidget(label)
        #: L'interrupteur d'écoute, par mode.
        self._listen_buttons = {
            "deluge": tool_button(tr("Deluge"), ""),
            "fichier": tool_button(tr("Fichier"), "")}
        self._listen_buttons["deluge"].setToolTip(tr(
            "Écouter la sortie du Deluge : ce que jouera le morceau écrit "
            "sur la carte, sans le master du fichier"))
        self._listen_buttons["fichier"].setToolTip(tr(
            "Écouter le fichier : ce que sera l'export, avec le master du "
            "fichier"))
        for mode, button in self._listen_buttons.items():
            button.setCheckable(True)
            button.clicked.connect(self.guard(
                lambda _c=False, m=mode: self._set_listen(m)))
            bar.addWidget(button)
        zone.header().addWidget(self._listen_bar)
        # Les deux volets de l'étape Développer : les notes de la piste
        # choisie, et son son.
        self._notes_tab = tool_button(tr("Notes"), "")
        self._sound_tab = tool_button(tr("Son"), "")
        for volet, vue in ((self._notes_tab, CLIPS), (self._sound_tab, SONS)):
            volet.setCheckable(True)
            volet.clicked.connect(
                self.guard(lambda _c=False, v=vue: self.show_step(v)))
            zone.lead().addWidget(volet)
        # Les deux volets de l'étape Mixer, à gauche de la console : le
        # spectre du mélange, les boutons de la tranche choisie.
        self._spectrum_tab = tool_button(tr("Spectre"), "")
        self._strip_tab = tool_button(tr("Tranche"), "")
        for rang, volet in enumerate((self._spectrum_tab, self._strip_tab)):
            volet.setCheckable(True)
            volet.clicked.connect(
                self.guard(lambda _c=False, r=rang: self._show_mix_pane(r)))
            zone.lead().addWidget(volet)

        # Les vues sont les onglets d'un ``QTabWidget`` dont la barre est
        # cachée : le ruban des étapes la remplace, et les raccourcis
        # ``Atelier#Clips`` trouvent toujours leur onglet par son nom.
        self._tabs = QTabWidget()
        self._tabs.tabBar().hide()
        self._tabs.setDocumentMode(True)
        # Le plan de travail est déjà une surface : le volet des onglets
        # n'en ajoute pas une seconde.
        self._tabs.setStyleSheet(
            "QTabWidget::pane { border: none; background: transparent; }")
        self._tabs.addTab(self._build_style_step(), tr("Style"))
        self._tabs.addTab(self._wrap_step(self._build_sounds_step(), SONS),
                          tr("Sons"))
        self._tabs.addTab(self._wrap_step(self._build_clips_step(), CLIPS),
                          tr("Clips"))
        self._tabs.addTab(self._wrap_step(self._build_song_step(), STRUCTURE),
                          tr("Structure"))
        self._tabs.addTab(self._wrap_step(self._build_deluge_step(), DELUGE),
                          tr("Deluge"))
        self._tabs.addTab(self._wrap_step(self._build_mix_step(), MIX),
                          tr("Mixer"))
        self._tabs.addTab(self._wrap_step(self._build_master_step(), MASTER),
                          tr("Masteriser"))
        self._tabs.currentChanged.connect(self.guard(self._step_changed))
        zone.body().addWidget(self._tabs, 1)
        zone.setMinimumHeight(240)
        return zone

    # -- étape Idée : une boucle du Deluge, ou un modèle ------------------- #

    def _build_loop_door(self) -> QWidget:
        """La première porte : partir d'une boucle faite sur le Deluge, ou
        d'un morceau laissé dans l'atelier."""
        card = Card(tr("Partir d'une boucle du Deluge"))
        hint = QLabel(tr("Ouvrez un morceau enregistré sur la machine : ses "
                         "pistes, ses clips et ses sons deviennent ceux du "
                         "projet, et le guide dit ce qui en ferait un "
                         "morceau fini. Rien n'est modifié sur la carte."))
        hint.setProperty("role", "subtitle")
        hint.setWordWrap(True)
        card.body().addWidget(hint)
        # Les derniers morceaux reçus du Deluge en tête : ce qu'on vient
        # d'enregistrer sur la machine est ce sur quoi on travaille.
        self._recent_list = QListWidget()
        self._recent_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self._recent_list.setMaximumHeight(132)
        self._recent_list.currentRowChanged.connect(
            self.guard(lambda _r: self._recent_chosen()))
        self._recent_list.itemDoubleClicked.connect(
            self.guard(lambda _i: self._open_recent()))
        card.body().addWidget(self._recent_list)
        self._recent_hint = QLabel("")
        self._recent_hint.setProperty("role", "subtitle")
        self._recent_hint.setWordWrap(True)
        card.body().addWidget(self._recent_hint)
        line = RangeeSouple()
        self._open_recent_button = tool_button(tr("Ouvrir ce morceau"),
                                               "song", primary=True)
        self._open_recent_button.clicked.connect(
            self.guard(self._open_recent))
        line.addWidget(self._open_recent_button)
        self._import_button = tool_button(tr("Ouvrir un morceau du Deluge…"),
                                          "import")
        self._import_button.clicked.connect(self.guard(self._import_song))
        line.addWidget(self._import_button)
        self._drafts_button = tool_button(tr("Brouillons…"), "list")
        self._drafts_button.clicked.connect(self.guard(self._open_drafts))
        line.addWidget(self._drafts_button)
        card.body().addLayout(line)
        return card

    def _build_style_step(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        inner = QWidget()
        doors = QVBoxLayout(inner)
        doors.setContentsMargins(0, 0, 0, 0)
        doors.setSpacing(PAD)
        doors.addWidget(self._build_loop_door())
        # La seconde porte : un modèle, composé selon un genre.
        model = QLabel(tr("Ou composez un modèle : choisissez un genre, un "
                          "tempo et une tonalité, puis « Composer le "
                          "morceau » — tout le morceau est prêt en une "
                          "seconde, et rien n'est écrit sur la carte."))
        model.setProperty("role", "subtitle")
        model.setWordWrap(True)
        doors.addWidget(model)
        self._style_note = QLabel("")
        self._style_note.setProperty("role", "accent")
        self._style_note.setWordWrap(True)
        self._style_note.setVisible(False)
        doors.addWidget(self._style_note)
        columns = QWidget()
        doors.addWidget(columns)
        doors.addStretch(1)
        row = QGridLayout(columns)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(PAD)

        genre_card = Card(tr("Genre"))
        grid = QGridLayout()
        grid.setSpacing(4)
        for key in genres_mod.genre_keys():
            profile = genres_mod.genre(key)
            button = tool_button(profile.label, "", color=profile.color)
            button.setCheckable(True)
            # Jamais plus étroit que son nom, gras compris quand il est
            # choisi : à 980 px, en mode avancé, « Boards of Canada » perdait
            # encore 8 px (mesuré : 113 px pour 121).
            button.setMinimumWidth(max(92, button.sizeHint().width() + 4))
            button.setSizePolicy(QSizePolicy.Policy.Expanding,
                                 QSizePolicy.Policy.Fixed)
            button.setToolTip("%s\n\n%d–%d BPM" % (
                tr(profile.description), profile.bpm[0], profile.bpm[1]))
            button.clicked.connect(
                self.guard(lambda _c=False, k=key: self._genre_clicked(k)))
            self._genre_buttons[key] = button
        genre_card.body().addLayout(grid)
        # Trois pads par rangée, deux quand le panneau rétrécit : à 980 px,
        # « Boards of Canada » sortait coupé.
        self._genre_grid = GrilleAdaptative(
            genre_card, grid, list(self._genre_buttons.values()), 3, 2, 470)
        self._genre_hint = QLabel("")
        self._genre_hint.setProperty("role", "subtitle")
        self._genre_hint.setWordWrap(True)
        genre_card.body().addWidget(self._genre_hint)
        genre_card.body().addStretch(1)

        music_host = QWidget()
        column = QVBoxLayout(music_host)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(PAD)
        music = Card(tr("Tempo et tonalité"))
        form = QGridLayout()
        form.setSpacing(6)
        form.addWidget(QLabel(tr("Tempo")), 0, 0)
        self._bpm = QSpinBox()
        self._bpm.setRange(40, 250)
        self._bpm.setSuffix(" BPM")
        self._bpm.valueChanged.connect(self.guard(lambda _v:
                                                  self._tempo_changed()))
        form.addWidget(self._bpm, 0, 1)
        form.addWidget(QLabel(tr("Tonique")), 1, 0)
        self._root = QComboBox()
        for pc in range(12):
            self._root.addItem(theory.note_to_name(48 + pc,
                                                   with_octave=False), 48 + pc)
        self._root.setCurrentIndex(9)                    # la
        self._root.currentIndexChanged.connect(
            self.guard(lambda _i: self._key_changed()))
        form.addWidget(self._root, 1, 1)
        form.addWidget(QLabel(tr("Gamme")), 2, 0)
        self._scale = QComboBox()
        for name in SCALES:
            if name in theory.SCALES:
                self._scale.addItem(tr(name), name)
        self._scale.currentIndexChanged.connect(
            self.guard(lambda _i: self._key_changed()))
        form.addWidget(self._scale, 2, 1)
        form.addWidget(QLabel(tr("Ambiance")), 3, 0)
        self._ambiance = QComboBox()
        self._ambiance.addItem(tr("Celle du genre"), "")
        for name in theory.progression_names():
            self._ambiance.addItem(tr(name), name)
        self._ambiance.currentIndexChanged.connect(
            self.guard(lambda _i: self._harmony_changed()))
        form.addWidget(self._ambiance, 3, 1)
        couleur = avance(QLabel(tr("Couleur")))
        form.addWidget(couleur, 4, 0)
        self._chord_color = avance(QComboBox())
        self._chord_color.addItem(tr("Celle de l'ambiance"), "")
        for name in theory.CHORD_COLORS:
            self._chord_color.addItem(tr(name), name)
        self._chord_color.currentIndexChanged.connect(
            self.guard(lambda _i: self._harmony_changed()))
        form.addWidget(self._chord_color, 4, 1)
        graine = avance(QLabel(tr("Graine")))
        form.addWidget(graine, 5, 0)
        seed_row = QHBoxLayout()
        seed_row.setContentsMargins(0, 0, 0, 0)
        self._seed = QSpinBox()
        self._seed.setRange(0, 1 << 30)
        self._seed.setValue(1)
        self._seed.valueChanged.connect(self.guard(lambda _v:
                                                   self._harmony_changed()))
        seed_row.addWidget(self._seed, 1)
        self._dice = tool_button("", "dice")
        self._dice.setFixedWidth(34)
        self._dice.clicked.connect(self.guard(self._roll_seed))
        seed_row.addWidget(self._dice)
        holder = avance(QWidget())
        holder.setLayout(seed_row)
        form.addWidget(holder, 5, 1)
        music.body().addLayout(form)
        # La gamme sur un clavier : ce que « la mineur » veut dire, en
        # notes qu'on voit.
        self._piano = PianoKeys(48, 72)
        self._piano.setMinimumHeight(54)
        self._piano.setMaximumHeight(70)
        music.body().addWidget(self._piano)
        self._scale_notes = QLabel("")
        self._scale_notes.setProperty("role", "subtitle")
        self._scale_notes.setWordWrap(True)
        music.body().addWidget(self._scale_notes)
        column.addWidget(music)
        column.addWidget(self._build_chords_card())
        column.addStretch(1)

        parts_host = QWidget()
        parts_column = QVBoxLayout(parts_host)
        parts_column.setContentsMargins(0, 0, 0, 0)
        parts_column.setSpacing(PAD)
        tracks = Card(tr("Les parties"))
        hint = QLabel(tr("Ce que le morceau contiendra : une piste par "
                         "partie cochée."))
        hint.setProperty("role", "subtitle")
        hint.setWordWrap(True)
        tracks.body().addWidget(hint)
        detail = avance(QLabel(tr(
            "Chaque partie sur la piste de votre choix : un synthé du "
            "Deluge, une piste MIDI vers un appareil extérieur, ou une piste "
            "CV vers un modulaire (une note à la fois).")))
        detail.setProperty("role", "subtitle")
        detail.setWordWrap(True)
        tracks.body().addWidget(detail)
        table = QGridLayout()
        table.setSpacing(6)
        for index, part in enumerate(atelier.PARTS):
            check = QCheckBox(tr(part))
            check.setChecked(part != "Arpège")
            check.setToolTip(tr("Le morceau a-t-il une partie « %s » ?")
                             % tr(part))
            check.toggled.connect(self.guard(lambda _c: self._style_touched()))
            table.addWidget(check, index, 0)
            kinds = avance(QComboBox())
            for kind in atelier.KINDS:
                if part in atelier.parts_for_kind(kind):
                    kinds.addItem(tr(atelier.KINDS[kind]), kind)
            kinds.setToolTip(tr("Où joue la partie « %s » : le Deluge "
                                "lui-même, ou un appareil qu'il "
                                "pilote") % tr(part))
            kinds.currentIndexChanged.connect(
                self.guard(lambda _i, p=part: self._kind_changed(p)))
            table.addWidget(kinds, index, 1)
            channel = QSpinBox()
            channel.setRange(1, 16)
            channel.setPrefix(tr("canal "))
            channel.setValue(1 + index)
            channel.setToolTip(tr("Canal MIDI (1 à 16), ou sortie CV (1 ou "
                                  "2), de la partie « %s »") % tr(part))
            table.addWidget(channel, index, 2)
            self._part_checks[part] = check
            self._part_kinds[part] = kinds
            self._part_channels[part] = channel
            self._kind_changed(part)
        tracks.body().addLayout(table)
        self._pending_note = QLabel("")
        self._pending_note.setProperty("role", "subtitle")
        self._pending_note.setWordWrap(True)
        self._pending_note.setVisible(False)
        tracks.body().addWidget(self._pending_note)
        tracks.body().addStretch(1)
        parts_column.addWidget(tracks)

        sound = avance(Card(tr("Caractère des sons")))
        hint = QLabel(tr("Les mêmes pour tous les synthés du morceau : c'est "
                         "ce qui les fait sonner ensemble."))
        hint.setProperty("role", "subtitle")
        hint.setWordWrap(True)
        sound.body().addWidget(hint)
        for key, label, tip in MACROS:
            line = QHBoxLayout()
            name = QLabel(tr(label))
            name.setFixedWidth(88)
            name.setToolTip(tr(tip))
            line.addWidget(name)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 100)
            slider.setValue(50)
            slider.setToolTip(tr(tip))
            slider.valueChanged.connect(
                self.guard(lambda _v: self._style_touched()))
            line.addWidget(slider, 1)
            sound.body().addLayout(line)
            self._macros[key] = slider
        parts_column.addWidget(sound)
        parts_column.addStretch(1)

        # Trois colonnes côte à côte ; deux, puis la troisième dessous, quand
        # la place **visible** manque (mesuré à 980 px).
        self._style_grid = GrilleAdaptative(
            scroll.viewport(), row, [genre_card, music_host, parts_host], 3,
            2, 1080)
        scroll.setWidget(inner)
        return scroll

    def _build_chords_card(self) -> QWidget:
        """Les accords du morceau — ce qu'étaient la progression de la Boîte
        à outils : les voir, les entendre, en tirer d'autres."""
        card = avance(Card(tr("Les accords")))
        self._chords_label = QLabel("")
        self._chords_label.setWordWrap(True)
        card.body().addWidget(self._chords_label)
        self._chords_list = QListWidget()
        self._chords_list.setMaximumHeight(118)
        self._chords_list.currentRowChanged.connect(
            self.guard(self._highlight_chord))
        card.body().addWidget(self._chords_list)
        line = QHBoxLayout()
        line.setSpacing(6)
        self._listen_chords_button = tool_button(tr("Écouter les accords"),
                                                 "play")
        self._listen_chords_button.clicked.connect(
            self.guard(self._listen_chords))
        line.addWidget(self._listen_chords_button)
        self._other_chords_button = tool_button(tr("Autres accords"), "dice")
        self._other_chords_button.clicked.connect(
            self.guard(self._other_chords))
        line.addWidget(self._other_chords_button)
        self._other_chord_button = tool_button(tr("Autre accord"), "refresh")
        self._other_chord_button.clicked.connect(
            self.guard(self._other_chord))
        line.addWidget(self._other_chord_button)
        line.addStretch(1)
        card.body().addLayout(line)
        return card

    def _kind_changed(self, part: str) -> None:
        kind = self._part_kinds[part].currentData()
        spin = self._part_channels[part]
        # Le canal n'a de sens que pour une piste MIDI ou CV : il ne paraît
        # que pour elles — donc jamais au niveau simple, où l'on ne choisit
        # pas la nature des pistes.
        spin.setVisible(kind in ("midi", "cv"))
        spin.setMaximum(2 if kind == "cv" else 16)
        if self._built:
            self._style_touched()

    # -- étape 2 : les sons ----------------------------------------------- #

    def _build_sounds_step(self) -> QWidget:
        column_host = QWidget()
        column = QVBoxLayout(column_host)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(PAD)
        detail = Card(tr("Le son de la piste"))
        self._sound_title = QLabel(tr("Aucune piste choisie"))
        self._sound_title.setProperty("role", "title")
        detail.body().addWidget(self._sound_title)
        self._sound_text = QLabel("")
        self._sound_text.setWordWrap(True)
        detail.body().addWidget(self._sound_text)
        line = QHBoxLayout()
        line.setSpacing(6)
        self._listen_sound_button = tool_button(tr("Écouter le son"), "play",
                                                primary=True)
        self._listen_sound_button.clicked.connect(
            self.guard(self._listen_sound))
        line.addWidget(self._listen_sound_button)
        self._other_sound_button = tool_button(tr("Autre son"), "dice")
        self._other_sound_button.clicked.connect(
            self.guard(self._other_sound))
        line.addWidget(self._other_sound_button)
        line.addStretch(1)
        detail.body().addLayout(line)
        # Les sons déjà essayés : « Autre son » remplaçait le précédent sans
        # retour, et l'utilisateur en tirait trente à la suite (journal du
        # 23 octobre 2026). Visibles dès qu'il y en a un.
        line = QHBoxLayout()
        line.setSpacing(6)
        self._history_box = QComboBox()
        self._history_box.setMinimumWidth(160)
        line.addWidget(self._history_box, 1)
        self._history_button = tool_button(tr("Reprendre ce son"), "refresh")
        self._history_button.clicked.connect(self.guard(self._resume_sound))
        line.addWidget(self._history_button)
        self._history_host = QWidget()
        self._history_host.setLayout(line)
        self._history_host.setVisible(False)
        detail.body().addWidget(self._history_host)
        # Deux rangées : à 980 px, quatre boutons sur une seule coupaient
        # chacun leur libellé (« Modifier le so »).
        line = QHBoxLayout()
        line.setSpacing(6)
        self._card_sound_button = tool_button(tr("Choisir sur la carte…"),
                                              "folder")
        self._card_sound_button.clicked.connect(
            self.guard(self._choose_from_card))
        line.addWidget(self._card_sound_button)
        self._edit_sound_button = avance(tool_button(tr("Modifier le son…"),
                                                     "settings"))
        self._edit_sound_button.clicked.connect(self.guard(self._edit_sound))
        line.addWidget(self._edit_sound_button)
        line.addStretch(1)
        detail.body().addLayout(line)
        channel_line = QHBoxLayout()
        self._channel_label = QLabel(tr("Canal"))
        channel_line.addWidget(self._channel_label)
        self._channel = QSpinBox()
        self._channel.setRange(1, 16)
        self._channel.valueChanged.connect(
            self.guard(lambda _v: self._channel_changed()))
        channel_line.addWidget(self._channel)
        channel_line.addStretch(1)
        detail.body().addLayout(channel_line)
        # Le volume de la piste : l'équilibre du morceau se règle ici, et
        # s'entend dès l'écoute suivante.
        volume_line = QHBoxLayout()
        volume_line.setSpacing(8)
        self._volume_label = QLabel(tr("Volume"))
        volume_line.addWidget(self._volume_label)
        self._volume = QSlider(Qt.Orientation.Horizontal)
        self._volume.setRange(0, 50)
        self._volume.setPageStep(5)
        self._volume.setMinimumWidth(140)
        self._volume.setMaximumWidth(320)
        self._volume.valueChanged.connect(
            self.guard(lambda _v: self._volume_changed()))
        volume_line.addWidget(self._volume, 1)
        self._volume_text = QLabel("")
        self._volume_text.setProperty("role", "subtitle")
        self._volume_text.setMinimumWidth(110)
        volume_line.addWidget(self._volume_text)
        volume_line.addStretch(1)
        self._volume_host = QWidget()
        self._volume_host.setLayout(volume_line)
        volume_line.setContentsMargins(0, 0, 0, 0)
        detail.body().addWidget(self._volume_host)
        column.addWidget(detail)

        # Une batterie : ses rangées, et un autre son pour celle qu'on
        # choisit — ce que faisait l'onglet Kit du générateur.
        self._kit_card = Card(tr("Le kit"))
        hint = QLabel(tr("Une rangée ne vous plaît pas ? Choisissez-la, puis "
                         "« Autre son pour la rangée », ou « Choisir "
                         "l'échantillon… » pour l'écouter parmi tous ceux de "
                         "son rôle : le reste du kit ne bouge pas."))
        hint.setProperty("role", "subtitle")
        hint.setWordWrap(True)
        self._kit_card.body().addWidget(hint)
        self._kit_rows = QListWidget()
        self._kit_rows.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self._kit_rows.setMinimumHeight(120)
        self._kit_rows.currentRowChanged.connect(
            self.guard(lambda _r: self._kit_row_selected()))
        self._kit_card.body().addWidget(self._kit_rows, 1)
        line = QHBoxLayout()
        line.setSpacing(6)
        self._listen_row_button = tool_button(tr("Écouter la rangée"),
                                              "play")
        self._listen_row_button.clicked.connect(
            self.guard(self._listen_kit_row))
        line.addWidget(self._listen_row_button)
        self._kit_row_button = tool_button(tr("Autre son pour la rangée"),
                                           "dice")
        self._kit_row_button.clicked.connect(self.guard(self._reroll_kit_row))
        line.addWidget(self._kit_row_button)
        line.addStretch(1)
        self._kit_card.body().addLayout(line)
        line = QHBoxLayout()
        line.setSpacing(6)
        self._pick_row_button = tool_button(tr("Choisir l'échantillon…"),
                                            "list")
        self._pick_row_button.clicked.connect(self.guard(self._pick_row_sample))
        line.addWidget(self._pick_row_button)
        line.addStretch(1)
        self._kit_card.body().addLayout(line)
        self._kit_rows.itemDoubleClicked.connect(
            self.guard(lambda _i: self._pick_row_sample()))
        column.addWidget(self._kit_card, 1)

        self._variants_card = Card(tr("Variantes dans le style"))
        hint = QLabel(tr("Le même son, un aspect tiré à nouveau ou un "
                         "curseur poussé : jamais hors du genre. Cliquez "
                         "pour écouter, double-cliquez pour adopter."))
        hint.setProperty("role", "subtitle")
        hint.setWordWrap(True)
        self._variants_card.body().addWidget(hint)
        line = QHBoxLayout()
        self._variants_button = tool_button(tr("Proposer 8 variantes"),
                                            "copy")
        self._variants_button.clicked.connect(
            self.guard(self._make_variants))
        line.addWidget(self._variants_button)
        self._adopt_button = tool_button(tr("Adopter"), "check")
        self._adopt_button.clicked.connect(self.guard(self._adopt_variant))
        line.addWidget(self._adopt_button)
        line.addStretch(1)
        self._variants_card.body().addLayout(line)
        self._variant_list = QListWidget()
        self._variant_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        hint_in_list(self._variant_list,
                     "  " + tr("Aucune variante pour l'instant."))
        self._variant_list.currentRowChanged.connect(
            self.guard(lambda _r: self._listen_variant()))
        self._variant_list.itemDoubleClicked.connect(
            self.guard(lambda _i: self._adopt_variant()))
        self._variant_list.setMinimumHeight(140)
        self._variants_card.body().addWidget(self._variant_list, 1)
        column.addWidget(self._variants_card, 1)
        # Défilante : à 980 × 700, la description du son se chevauchait,
        # écrasée sous sa hauteur minimale.
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(column_host)
        return scroll

    # -- étape 3 : les clips ---------------------------------------------- #

    def _build_clips_step(self) -> QWidget:
        clips = Card(tr("Clips de la piste"))
        self._clip_list = _ClipChips()
        hint_in_list(self._clip_list, "  " + tr("Aucun clip."))
        self._clip_list.currentRowChanged.connect(
            self.guard(lambda _r: self._clip_selected()))
        clips.body().addWidget(self._clip_list)

        # L'écoute d'abord, au-dessus de la grille : dessous, à 980 × 700,
        # elle passait sous le bas de la fenêtre et il fallait défiler pour
        # entendre ce qu'on venait de dessiner. Des rangées souples : le
        # panneau n'y a que 470 px, et une rangée trop longue le poussait
        # hors de l'écran (sa droite coupée).
        line = RangeeSouple()
        self._listen_clip_button = tool_button(tr("Écouter le clip"), "play",
                                               primary=True)
        self._listen_clip_button.clicked.connect(
            self.guard(self._listen_clip))
        line.addWidget(self._listen_clip_button)
        self._loop_button = tool_button(tr("En boucle"), "loop")
        self._loop_button.setCheckable(True)
        self._loop_button.setChecked(self._loop_on)
        self._loop_button.clicked.connect(self.guard(self._loop_toggled))
        line.addWidget(self._loop_button)
        self._context_button = tool_button(tr("Avec le morceau"), "song")
        self._context_button.setCheckable(True)
        self._context_button.clicked.connect(
            self.guard(self._context_toggled))
        line.addWidget(self._context_button)
        self._vary_button = tool_button(tr("Varier"), "refresh")
        self._vary_menu = QMenu(self._vary_button)
        self._vary_button.setMenu(self._vary_menu)
        line.addWidget(self._vary_button)
        self._live_button = tool_button(tr("Jouer sur le Deluge"), "midi")
        self._live_button.setCheckable(True)
        self._live_button.clicked.connect(self.guard(self._toggle_live))
        line.addWidget(self._live_button)
        # Le rouleau en grand, dans une fenêtre à part.
        self._expand_button = tool_button(tr("Agrandir"), "expand")
        self._expand_button.clicked.connect(
            self.guard(self._open_clip_editor))
        line.addWidget(self._expand_button)
        clips.body().addLayout(line)

        # Le pinceau des conditions : un clic gauche pose une probabilité,
        # une itération ou un remplissage sur la note touchée, comme la
        # machine les règle note par note.
        self._brush_tools = avance(QWidget())
        line = RangeeSouple(self._brush_tools)
        line.addWidget(QLabel(tr("Clic gauche")))
        self._brush = QComboBox()
        self._brush.addItem(tr("Poser ou retirer des notes"), -1)
        for index, choice in enumerate(conditions.CHOICES):
            self._brush.addItem(choice.label(), index)
        self._brush.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToContents)
        self._brush.activated.connect(self.guard(
            lambda _i: self._brush_changed()))
        line.addWidget(self._brush)
        clips.body().addWidget(self._brush_tools)

        self._clip_view = ClipView()
        self._wire_clip_view(self._clip_view)
        clips.body().addWidget(self._clip_view, 1)
        self._clip_info = QLabel("")
        self._clip_info.setProperty("role", "subtitle")
        self._clip_info.setWordWrap(True)
        clips.body().addWidget(self._clip_info)

        # Les clips de la piste : en faire un autre, repartir de celui-ci.
        line = RangeeSouple()
        self._new_clip_button = tool_button(tr("Nouveau clip"), "plus")
        self._new_clip_button.clicked.connect(self.guard(self._new_clip))
        line.addWidget(self._new_clip_button)
        self._empty_clip_button = tool_button(tr("Clip vide"), "grid")
        self._empty_clip_button.clicked.connect(self.guard(self._empty_clip))
        line.addWidget(self._empty_clip_button)
        self._clip_bars = QComboBox()
        for bars in CLIP_BARS:
            self._clip_bars.addItem(plural(bars, N_("%d mesure"),
                                           N_("%d mesures")) % bars, bars)
        self._clip_bars.setCurrentIndex(2)
        line.addWidget(self._clip_bars)
        self._copy_clip_button = tool_button(tr("Dupliquer"), "copy")
        self._copy_clip_button.clicked.connect(self.guard(self._copy_clip))
        line.addWidget(self._copy_clip_button)
        self._double_clip_button = tool_button(tr("Doubler la longueur"),
                                               "chevron-right")
        self._double_clip_button.clicked.connect(
            self.guard(self._double_clip))
        line.addWidget(self._double_clip_button)
        self._delete_clip_button = tool_button(tr("Supprimer le clip"),
                                               "trash")
        self._delete_clip_button.clicked.connect(
            self.guard(self._delete_clip))
        line.addWidget(self._delete_clip_button)
        self._clip_midi_button = avance(tool_button(tr("Clip en MIDI…"),
                                                    "export"))
        self._clip_midi_button.clicked.connect(self.guard(self._clip_to_midi))
        line.addWidget(self._clip_midi_button)
        self._midi_clip_button = avance(tool_button(
            tr("Importer un clip MIDI…"), "import"))
        self._midi_clip_button.clicked.connect(
            self.guard(self._import_midi_clip))
        line.addWidget(self._midi_clip_button)
        clips.body().addLayout(line)

        # Le registre d'un clip de synthé : une basse composée trop haut se
        # descend d'un clic.
        self._pitch_tools = QWidget()
        line = RangeeSouple(self._pitch_tools)
        line.addWidget(QLabel(tr("Hauteur")))
        self._octave_down_button = tool_button(tr("Octave −"), "chevron-down")
        self._octave_down_button.clicked.connect(
            self.guard(lambda: self._shift_octave(-1)))
        line.addWidget(self._octave_down_button)
        self._octave_up_button = tool_button(tr("Octave +"), "plus")
        self._octave_up_button.clicked.connect(
            self.guard(lambda: self._shift_octave(1)))
        line.addWidget(self._octave_up_button)
        clips.body().addWidget(self._pitch_tools)
        clips.body().addWidget(self._build_clip_tools())

        self._live_hint = avance(QLabel(tr(
            "Sur le Deluge, le clip joue dans le clip que suit MIDI Follow "
            "(canal A) — celui que vous avez ouvert. Machine en lecture, il "
            "part au début de sa boucle suivante, calé sur sa mesure ; en "
            "enregistrement (REC), il s'y inscrit.")))
        self._live_hint.setProperty("role", "subtitle")
        self._live_hint.setWordWrap(True)
        clips.body().addWidget(self._live_hint)
        # Défilante : à 980 × 640, la grille, sa légende et deux rangées de
        # boutons demandaient plus que la hauteur offerte, et la légende se
        # dessinait sur la batterie.
        self._clip_view.setMinimumHeight(190)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(clips)
        return scroll

    def _build_clip_tools(self) -> QWidget:
        """Les réglages fins d'un clip — ceux de l'onglet Rythme et de la
        progression d'autrefois : groove, rangées euclidiennes, jeu des
        accords et de la basse. Au niveau avancé seulement."""
        outils = avance(QWidget())
        colonne = QVBoxLayout(outils)
        colonne.setContentsMargins(0, 4, 0, 0)
        colonne.setSpacing(6)

        self._drum_tools = QWidget()
        rangees = QVBoxLayout(self._drum_tools)
        rangees.setContentsMargins(0, 0, 0, 0)
        rangees.setSpacing(6)
        line = RangeeSouple()           # 409 px d'un seul tenant
        line.addWidget(QLabel(tr("Groove")))
        self._groove = QComboBox()
        for name in rhythm.groove_names():
            self._groove.addItem(tr(name), name)
        line.addWidget(self._groove)
        line.addWidget(QLabel(tr("Swing")))
        self._swing = QSlider(Qt.Orientation.Horizontal)
        self._swing.setRange(0, 100)
        self._swing.setMinimumWidth(110)
        line.addWidget(self._swing)
        self._groove_button = tool_button(tr("Appliquer le groove"), "check")
        self._groove_button.clicked.connect(self.guard(self._apply_groove))
        line.addWidget(self._groove_button)
        rangees.addLayout(line)
        line = RangeeSouple()           # 592 px d'un seul tenant
        line.addWidget(QLabel(tr("Euclidien")))
        self._pulses = QSpinBox()
        self._pulses.setRange(0, 32)
        self._pulses.setValue(5)
        self._pulses.setPrefix(tr("coups") + " ")
        line.addWidget(self._pulses)
        self._steps = QSpinBox()
        self._steps.setRange(1, 32)
        self._steps.setValue(16)
        self._steps.setPrefix(tr("pas") + " ")
        line.addWidget(self._steps)
        self._rotation = QSpinBox()
        self._rotation.setRange(0, 31)
        self._rotation.setPrefix(tr("rotation") + " ")
        line.addWidget(self._rotation)
        self._euclid_button = tool_button(tr("Ajouter la rangée"), "plus")
        self._euclid_button.clicked.connect(self.guard(self._add_euclid))
        line.addWidget(self._euclid_button)
        rangees.addLayout(line)
        colonne.addWidget(self._drum_tools)

        self._feel_tools = QWidget()
        line = RangeeSouple(self._feel_tools)
        # « Style de jeu » et non « Jeu », qui nomme déjà la polyphonie
        # d'un son dans l'éditeur : deux sens, deux mots.
        line.addWidget(QLabel(tr("Style de jeu")))
        self._feel = QComboBox()
        self._feel.activated.connect(self.guard(lambda _i:
                                                self._feel_changed()))
        line.addWidget(self._feel)
        hint = QLabel(tr("Un nouveau clip, joué ainsi"))
        hint.setProperty("role", "subtitle")
        line.addWidget(hint)
        colonne.addWidget(self._feel_tools)

        # L'automation d'un clip de synthé : un réglage qui bouge au cours
        # du clip, comme un bouton qu'on tourne en enregistrant.
        self._auto_tools = QWidget()
        line = RangeeSouple(self._auto_tools)
        line.addWidget(QLabel(tr("Automation")))
        self._auto_param = QComboBox()
        for param, label in automation.AUTOMATABLE.items():
            self._auto_param.addItem(tr(label), param)
        self._auto_param.activated.connect(self.guard(
            lambda _i: self._auto_param_changed()))
        line.addWidget(self._auto_param)
        self._auto_shape = QComboBox()
        for shape in automation.SHAPES:
            self._auto_shape.addItem(tr(shape), shape)
        line.addWidget(self._auto_shape)
        self._auto_low = QSpinBox()
        self._auto_high = QSpinBox()
        for spin in (self._auto_low, self._auto_high):
            spin.setRange(0, 50)
        line.addWidget(self._auto_low)
        line.addWidget(QLabel("→"))
        line.addWidget(self._auto_high)
        self._auto_apply_button = tool_button(tr("Poser la courbe"), "check")
        self._auto_apply_button.clicked.connect(
            self.guard(self._apply_automation))
        line.addWidget(self._auto_apply_button)
        self._auto_clear_button = tool_button(tr("Retirer la courbe"),
                                              "minus")
        self._auto_clear_button.clicked.connect(
            self.guard(self._clear_automation))
        line.addWidget(self._auto_clear_button)
        colonne.addWidget(self._auto_tools)
        return outils

    # -- étape 4 : la structure ------------------------------------------- #

    def _build_song_step(self) -> QWidget:
        # Défilante : à 980 × 700, la grille et ses boutons demandent plus
        # que la hauteur offerte, et Qt les faisait se chevaucher.
        scroll_page = QScrollArea()
        scroll_page.setWidgetResizable(True)
        scroll_page.setFrameShape(QScrollArea.Shape.NoFrame)
        host = QWidget()
        column = QVBoxLayout(host)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(PAD)
        self._song_origin = QLabel("")
        self._song_origin.setProperty("role", "subtitle")
        self._song_origin.setWordWrap(True)
        column.addWidget(self._song_origin)

        # La grille des sections est celle du morceau, en haut de l'écran :
        # ici, ce qu'on fait de la section choisie.
        edit = Card(tr("La section choisie"))
        line = QHBoxLayout()
        line.addWidget(QLabel(tr("Nom")))
        self._section_name = QLineEdit()
        self._section_name.editingFinished.connect(
            self.guard(self._rename_section))
        line.addWidget(self._section_name, 1)
        line.addWidget(QLabel(tr("Mesures")))
        self._section_bars = QSpinBox()
        self._section_bars.setRange(1, 128)
        self._section_bars.valueChanged.connect(
            self.guard(lambda _v: self._resize_section()))
        line.addWidget(self._section_bars)
        edit.body().addLayout(line)
        line = QHBoxLayout()
        line.setSpacing(6)
        self._listen_section_button = tool_button(tr("Écouter la section"),
                                                  "play", primary=True)
        self._listen_section_button.clicked.connect(
            self.guard(self._listen_section))
        line.addWidget(self._listen_section_button)
        self._loop_section_button = tool_button(tr("En boucle"), "loop")
        self._loop_section_button.setCheckable(True)
        self._loop_section_button.setChecked(self._loop_on)
        self._loop_section_button.clicked.connect(
            self.guard(self._loop_toggled))
        line.addWidget(self._loop_section_button)
        self._left_button = tool_button("", "chevron-left")
        self._left_button.setFixedWidth(34)
        self._left_button.clicked.connect(
            self.guard(lambda: self._move_section(-1)))
        line.addWidget(self._left_button)
        self._right_button = tool_button("", "chevron-right")
        self._right_button.setFixedWidth(34)
        self._right_button.clicked.connect(
            self.guard(lambda: self._move_section(1)))
        line.addWidget(self._right_button)
        line.addStretch(1)
        edit.body().addLayout(line)
        # Deux rangées : à 980 px, une seule coupait chaque libellé ; et la
        # seconde est souple, quatre boutons n'y tenant pas de front.
        line = RangeeSouple()
        self._add_section_button = tool_button(tr("Ajouter une section"),
                                               "plus")
        self._add_section_button.clicked.connect(
            self.guard(self._add_section))
        line.addWidget(self._add_section_button)
        self._copy_section_button = tool_button(tr("Dupliquer la section"),
                                                "copy")
        self._copy_section_button.clicked.connect(
            self.guard(self._copy_section))
        line.addWidget(self._copy_section_button)
        self._rise_button = tool_button(tr("Montée du filtre"), "filter")
        self._rise_button.clicked.connect(self.guard(self._rise_section))
        line.addWidget(self._rise_button)
        self._remove_section_button = tool_button(tr("Retirer la section"),
                                                  "minus")
        self._remove_section_button.clicked.connect(
            self.guard(self._remove_section))
        line.addWidget(self._remove_section_button)
        self._structure_button = tool_button(tr("Structure du genre"),
                                             "grid")
        self._structure_button.clicked.connect(
            self.guard(self._default_structure))
        line.addWidget(self._structure_button)
        edit.body().addLayout(line)
        self._song_summary = QLabel("")
        self._song_summary.setProperty("role", "subtitle")
        self._song_summary.setWordWrap(True)
        edit.body().addWidget(self._song_summary)
        column.addWidget(edit)
        column.addStretch(1)
        scroll_page.setWidget(host)
        return scroll_page

    # -- étape 5 : sur le Deluge ------------------------------------------ #

    def _build_deluge_step(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        host = QWidget()
        column = QVBoxLayout(host)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(PAD)

        finished = Card(tr("Le fichier fini"))
        hint = QLabel(tr("Le morceau mixé et masterisé, tel que l'écoute "
                         "« Fichier » le fait entendre, dans un fichier audio "
                         "hors de la carte : de quoi l'écouter partout, "
                         "l'envoyer, le publier. Son plan dit sa durée et son "
                         "niveau avant d'écrire."))
        hint.setProperty("role", "subtitle")
        hint.setWordWrap(True)
        finished.body().addWidget(hint)
        line = RangeeSouple()
        self._export_bits = QComboBox()
        for bits, label in EXPORT_FORMATS:
            self._export_bits.addItem(tr(label), bits)
        line.addWidget(self._export_bits)
        self._export_stems = avance(QComboBox())
        for key, label in EXPORT_PARTS:
            self._export_stems.addItem(tr(label), key)
        line.addWidget(self._export_stems)
        self._export_button = tool_button(tr("Exporter le morceau fini…"),
                                          "wave", primary=True)
        self._export_button.clicked.connect(self.guard(self._export_song))
        line.addWidget(self._export_button)
        finished.body().addLayout(line)
        self._export_result = QLabel("")
        self._export_result.setWordWrap(True)
        self._export_result.setVisible(False)
        finished.body().addWidget(self._export_result)
        column.addWidget(finished)

        write = Card(tr("Écrire le morceau sur la carte"))
        self._write_hint = QLabel("")
        self._write_hint.setProperty("role", "subtitle")
        self._write_hint.setWordWrap(True)
        write.body().addWidget(self._write_hint)
        self._report_check = QCheckBox(
            tr("Reporter le mixage sur le Deluge"))
        self._report_check.setChecked(True)
        self._report_check.setVisible(False)
        self._report_check.toggled.connect(self.guard(self._report_toggled))
        write.body().addWidget(self._report_check)
        line = QHBoxLayout()
        line.setSpacing(6)
        line.addWidget(QLabel(tr("Nom du morceau")))
        self._song_name = QLineEdit()
        self._song_name.setPlaceholderText(tr("ATELIER TECHNO"))
        self._song_name.setMaxLength(60)
        line.addWidget(self._song_name, 1)
        self._write_button = tool_button(tr("Écrire le morceau"), "song",
                                         primary=True)
        self._write_button.clicked.connect(self.guard(self._write_song))
        line.addWidget(self._write_button)
        write.body().addLayout(line)
        self._write_result = QLabel("")
        self._write_result.setWordWrap(True)
        self._write_result.setVisible(False)
        write.body().addWidget(self._write_result)
        line = QHBoxLayout()
        self._show_song_button = tool_button(tr("Voir dans Morceaux"),
                                             "song")
        self._show_song_button.clicked.connect(
            self.guard(self._show_written_song))
        self._show_song_button.setVisible(False)
        line.addWidget(self._show_song_button)
        line.addStretch(1)
        write.body().addLayout(line)
        column.addWidget(write)

        machine = Card(tr("Le Deluge"))
        self._deluge_state = QLabel("")
        self._deluge_state.setWordWrap(True)
        machine.body().addWidget(self._deluge_state)
        line = QHBoxLayout()
        line.setSpacing(6)
        self._live_window_button = tool_button(tr("Deluge en direct…"),
                                               "wave")
        self._live_window_button.clicked.connect(
            self.guard(lambda: self.liveRequested.emit()))
        line.addWidget(self._live_window_button)
        self._sync_button = tool_button(tr("Synchroniser"), "refresh")
        self._sync_button.clicked.connect(
            self.guard(lambda: self.syncRequested.emit()))
        line.addWidget(self._sync_button)
        line.addStretch(1)
        machine.body().addLayout(line)
        column.addWidget(machine)

        export = avance(Card(tr("Exporter")))
        hint = QLabel(tr("Les notes du morceau entier hors de la carte, en "
                         "MIDI, pour un logiciel de MAO : une piste par "
                         "piste, la batterie sur le canal 10, le nom des "
                         "sections en repères."))
        hint.setProperty("role", "subtitle")
        hint.setWordWrap(True)
        export.body().addWidget(hint)
        line = QHBoxLayout()
        self._midi_button = tool_button(tr("Morceau en MIDI…"), "export")
        self._midi_button.clicked.connect(self.guard(self._song_to_midi))
        line.addWidget(self._midi_button)
        line.addStretch(1)
        export.body().addLayout(line)
        column.addWidget(export)
        column.addStretch(1)
        scroll.setWidget(host)
        return scroll

    # -- étapes Mixer et Masteriser ---------------------------------------- #

    def _build_mix_step(self) -> QWidget:
        """Mixer : la console. À gauche, le spectre du mélange ou les
        boutons de la tranche choisie ; puis une tranche par piste et les
        deux retours, qui défilent quand la place manque ; et la sortie,
        toujours en vue."""
        host = QWidget()
        # La console se range selon la place qu'on lui donne.
        self._mix_host = host
        host.installEventFilter(self)
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        # (Sa largeur, c'est ``_fit_console`` qui la donne.)
        self._mix_panes = QWidget()
        volets = QVBoxLayout(self._mix_panes)
        volets.setContentsMargins(0, 0, 0, 0)
        volets.setSpacing(8)
        self._spectrum = MixSpectrum()
        volets.addWidget(self._spectrum, 1)
        self._strip_pane = StripPane()
        self._strip_pane.changed.connect(self.guard(self._pane_changed))
        self._strip_pane.pressed.connect(self._mix_press)
        self._strip_pane.released.connect(self._mix_release)
        #: Le titre du volet Tranche, et ses boutons par champ.
        self._strip_title = self._strip_pane.title_label
        self._strip_knobs = self._strip_pane.knobs
        volets.addWidget(self._strip_pane)
        row.addWidget(self._mix_panes)

        #: Les tranches, par piste (uid), dans l'ordre du morceau.
        self._strips: dict[int, ConsoleStrip] = {}
        console = QWidget()
        self._mix_row = QHBoxLayout(console)
        self._mix_row.setContentsMargins(0, 0, 0, 0)
        self._mix_row.setSpacing(4)
        self._mix_empty = QLabel(tr(
            "Aucune piste à mixer : ajoutez-en une, en haut de la zone du "
            "morceau."))
        self._mix_empty.setProperty("role", "subtitle")
        self._mix_empty.setWordWrap(True)
        self._mix_empty.setMinimumWidth(160)
        self._mix_row.addWidget(self._mix_empty)
        self._mix_row.addStretch(1)
        # Défilante : douze pistes ne tiennent pas dans la fenêtre — et,
        # dans une fenêtre très basse, une tranche se fait défiler plutôt
        # que de perdre ses touches sous le bord.
        self._mix_scroll = QScrollArea()
        self._mix_scroll.setWidgetResizable(True)
        self._mix_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._mix_scroll.setWidget(console)
        row.addWidget(self._mix_scroll, 1)
        self._output_strip = OutputStrip()
        self._output_strip.gainChanged.connect(self.guard(self._master_gain))
        row.addWidget(self._output_strip)
        self._output_strip.fader.pressed.connect(self._mix_press)
        self._output_strip.fader.released.connect(self._mix_release)
        self._show_mix_pane(0)
        return host

    def _build_master_step(self) -> QWidget:
        """Masteriser : la destination du morceau, puis deux volets — « Sur
        le Deluge », ce que la machine porte, qui part avec le morceau ; et
        « Fichier audio », le master du fichier : son niveau, son équilibre
        contre sa cible, le niveau de chaque section, ce que retient chaque
        étage, la corrélation, [Proposer un mastering] et ses six
        modules. Le volet qu'on regarde règle ce qu'on entend."""
        host = QWidget()
        column = QVBoxLayout(host)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)

        line = RangeeSouple()
        label = QLabel(tr("Destination"))
        label.setProperty("role", "subtitle")
        line.addWidget(label)
        #: Les destinations, par clé de :data:`mixer.TARGETS`.
        self._target_buttons: dict = {}
        for key, name, tip in MASTER_TARGETS:
            level = mixer.TARGETS[key]
            button = tool_button(tr(name) if level is None
                                 else "%s %d" % (tr(name), level), "")
            button.setCheckable(True)
            button.setToolTip(tr(tip) if level is None else tr(tip) % level)
            button.clicked.connect(
                self.guard(lambda _c=False, k=key: self._set_target(k)))
            line.addWidget(button)
            self._target_buttons[key] = button
        # Mesurer, et la référence : dans la même rangée, qui passe à la
        # ligne quand la place manque.
        self._measure_button = tool_button(tr("Mesurer le morceau"), "wave",
                                           primary=True)
        self._measure_button.clicked.connect(
            self.guard(lambda: self._measure()))
        line.addWidget(self._measure_button)
        self._reference_button = avance(tool_button(
            tr("Morceau de référence…"), "import"))
        self._reference_button.clicked.connect(
            self.guard(self._choose_reference))
        line.addWidget(self._reference_button)
        self._reference_clear_button = tool_button(tr("Sans référence"), "")
        self._reference_clear_button.clicked.connect(
            self.guard(lambda: self._set_reference("")))
        line.addWidget(self._reference_clear_button)
        column.addLayout(line)

        # Les deux masterings : deux volets, et la phrase qui dit ce qu'on
        # y règle.
        volets = RangeeSouple()
        #: Les deux volets, par mode d'écoute.
        self._master_volets = {
            "deluge": tool_button(tr("Sur le Deluge"), ""),
            "fichier": tool_button(tr("Fichier audio"), "")}
        self._master_volets["deluge"].setToolTip(tr(
            "Ce que la machine porte pour le morceau entier — son compresseur "
            "maître, sa réverbération, la marge : ils partent avec le "
            "morceau écrit ; on entend alors la sortie du Deluge"))
        self._master_volets["fichier"].setToolTip(tr(
            "Le master du fichier — nettoyer, égaliser, la dynamique, la "
            "chaleur, la largeur, le niveau : il n'est que dans le fichier "
            "exporté ; on entend alors le fichier"))
        for mode, button in self._master_volets.items():
            button.setCheckable(True)
            button.clicked.connect(self.guard(
                lambda _c=False, m=mode: self._set_listen(m)))
            volets.addWidget(button)
        self._volet_phrase = QLabel("")
        self._volet_phrase.setProperty("role", "hint")
        volets.addWidget(self._volet_phrase)
        #: Les écoutes de contrôle (mode avancé) : dans cette rangée, qui
        #: passe à la ligne — dans l'en-tête du plan de travail, elles
        #: écrasaient ses boutons à 980 px.
        self._check_buttons = {
            "mono": tool_button(tr("Mono"), ""),
            "phone": tool_button(tr("Petit haut-parleur"), "")}
        self._check_buttons["mono"].setToolTip(tr(
            "Écouter en mono : ce qui s'annule entre la gauche et la droite "
            "s'entend — pour l'oreille seule, rien n'en passe dans le "
            "morceau ni dans le fichier"))
        self._check_buttons["phone"].setToolTip(tr(
            "Écouter comme sur un téléphone : en mono, rien sous 150 Hz ni "
            "au-dessus de 6 kHz — pour l'oreille seule, rien n'en passe "
            "dans le morceau ni dans le fichier"))
        for check, button in self._check_buttons.items():
            button.setCheckable(True)
            button.clicked.connect(self.guard(
                lambda _c=False, c=check: self._set_check(c)))
            volets.addWidget(button)
        column.addLayout(volets)

        self._master_stack = QStackedWidget()
        self._master_stack.addWidget(self._build_deluge_volet())
        self._master_stack.addWidget(self._build_file_volet())
        column.addWidget(self._master_stack, 1)
        # Défilante : dans une fenêtre basse, l'étape se fait défiler plutôt
        # que de perdre ses boutons sous le bord.
        self._master_scroll = QScrollArea()
        self._master_scroll.setWidgetResizable(True)
        self._master_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._master_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._master_scroll.setWidget(host)
        return self._master_scroll

    def _build_deluge_volet(self) -> QWidget:
        """« Sur le Deluge » : la crête de la sortie de la machine sur le
        morceau entier, et ce qu'elle porte pour lui."""
        host = QWidget()
        column = QVBoxLayout(host)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(6)
        column.addWidget(SectionTitle(tr("Sur le Deluge"), color=self.color))
        self._machine_peak_label = QLabel("")
        self._machine_peak_label.setWordWrap(True)
        self._machine_peak_label.setProperty("role", "hint")
        column.addWidget(self._machine_peak_label)
        self._deluge_master_pane = DelugeMasterPane()
        self._deluge_master_pane.setToolTip(tr(
            "Le compresseur maître et la réverbération du morceau, tels que "
            "la machine les jouera : ils s'écrivent dans le morceau quand "
            "vous reportez le mixage"))
        self._deluge_master_pane.changed.connect(
            self.guard(self._song_master_set))
        self._deluge_master_pane.pressed.connect(self._mix_press)
        self._deluge_master_pane.released.connect(self._mix_release)
        #: Les boutons du master du Deluge, par réglage.
        self._deluge_master_knobs = self._deluge_master_pane.knobs
        column.addWidget(self._deluge_master_pane)
        column.addStretch(1)
        return host

    def _build_file_volet(self) -> QWidget:
        """« Fichier audio » : ce qu'on mesure du fichier, et son master."""
        host = QWidget()
        column = QVBoxLayout(host)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        level_column = QVBoxLayout()
        level_column.setSpacing(4)
        level_column.addWidget(SectionTitle(tr("Niveau"), color=self.color))
        self._loudness = LoudnessMeter()
        level_column.addWidget(self._loudness, 1)
        row.addLayout(level_column)
        balance_column = QVBoxLayout()
        balance_column.setSpacing(4)
        balance_column.addWidget(SectionTitle(tr("Équilibre"),
                                              color=self.color))
        self._balance = MixSpectrum()
        self._balance.set_empty_text(tr(
            "Le spectre du morceau vient avec sa mesure"))
        self._balance.setToolTip(tr(
            "L'équilibre du morceau entier, du grave à l'aigu ; en pointillé, "
            "la pente d'un morceau équilibré — ou de la référence — et, en "
            "gris, sa tolérance ; en doré, la courbe de l'égaliseur du "
            "fichier ; en gris clair, le morceau de référence, ramené au "
            "même niveau"))
        balance_column.addWidget(self._balance, 1)
        row.addLayout(balance_column, 1)
        column.addLayout(row)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        time_column = QVBoxLayout()
        time_column.setSpacing(4)
        time_column.addWidget(SectionTitle(tr("Dans le temps"),
                                           color=self.color))
        self._sections_view = LevelTimeline()
        time_column.addWidget(self._sections_view, 1)
        row.addLayout(time_column, 1)
        stage_column = QVBoxLayout()
        stage_column.setSpacing(4)
        stage_column.addWidget(SectionTitle(tr("Ce que retient chaque étage"),
                                            color=self.color))
        self._reduction = GainReduction()
        stage_column.addWidget(self._reduction)
        self._correlation = CorrelationMeter()
        stage_column.addWidget(self._correlation)
        row.addLayout(stage_column)
        column.addLayout(row)

        # « Master », comme la tranche de la console : « Sortie » est le nom
        # d'une section du morceau.
        column.addWidget(SectionTitle(tr("Master du fichier"),
                                      color=self.color))
        line = RangeeSouple()
        self._propose_button = tool_button(tr("Proposer un mastering"),
                                           "wand", primary=True)
        self._propose_button.setToolTip(tr(
            "Remplit toute la chaîne du fichier d'après la mesure du morceau, "
            "sa destination et sa référence : une proposition, qui s'écoute "
            "avant de se garder"))
        self._propose_button.clicked.connect(self.guard(self._propose))
        line.addWidget(self._propose_button)
        #: Les trois forces d'une proposition.
        self._strength_buttons = {}
        for key, name, tip in (
                ("leger", N_("Léger"), N_(
                    "Une proposition légère : chaque correction à moitié, ni "
                    "colle ni chaleur")),
                ("equilibre", N_("Équilibré"), N_(
                    "Une proposition équilibrée : chaque correction entière, "
                    "un peu de colle")),
                ("appuye", N_("Appuyé"), N_(
                    "Une proposition appuyée : des corrections plus fortes, "
                    "plus de colle, un peu de chaleur"))):
            button = tool_button(tr(name), "")
            button.setCheckable(True)
            button.setToolTip(tr(tip))
            button.clicked.connect(self.guard(
                lambda _c=False, k=key: self._set_strength(k)))
            line.addWidget(button)
            self._strength_buttons[key] = button
        column.addLayout(line)
        # La proposition qu'on écoute : avec elle, ou tel quel — à niveau
        # égal —, puis la garder ou la laisser.
        self._candidate_bar = QWidget()
        bar = RangeeSouple(self._candidate_bar)
        self._candidate_label = QLabel("")
        self._candidate_label.setProperty("role", "hint")
        bar.addWidget(self._candidate_label)
        self._with_button = tool_button(tr("Avec"), "play")
        self._with_button.setToolTip(tr(
            "Écouter le morceau avec la proposition — sur une copie, rien "
            "n'est changé"))
        self._as_is_button = tool_button(tr("Tel quel"), "play")
        self._as_is_button.setToolTip(tr(
            "Écouter le morceau tel qu'il est, ramené au niveau de la "
            "proposition : à niveau égal, on entend ce qu'elle change "
            "vraiment"))
        self._keep_candidate_button = tool_button(tr("Garder"), "",
                                                  primary=True)
        self._keep_candidate_button.setToolTip(tr(
            "Pose la proposition dans le master du fichier ; [Défaire] la "
            "rend (rien n'est écrit sur la carte)"))
        self._drop_candidate_button = tool_button(tr("Laisser"), "")
        self._drop_candidate_button.setToolTip(tr(
            "Oublie la proposition : le master du fichier reste tel quel"))
        for button in (self._with_button, self._as_is_button):
            button.setCheckable(True)
        self._with_button.clicked.connect(
            self.guard(lambda: self._hear_candidate(True)))
        self._as_is_button.clicked.connect(
            self.guard(lambda: self._hear_candidate(False)))
        self._keep_candidate_button.clicked.connect(
            self.guard(self._keep_candidate))
        self._drop_candidate_button.clicked.connect(
            self.guard(self._drop_candidate))
        for button in (self._with_button, self._as_is_button,
                       self._keep_candidate_button,
                       self._drop_candidate_button):
            bar.addWidget(button)
        column.addWidget(self._candidate_bar)
        self._master_pane = AudioMasterPane()
        self._master_pane.changed.connect(self.guard(self._master_changed))
        self._master_pane.pressed.connect(self._mix_press)
        self._master_pane.released.connect(self._mix_release)
        self._master_pane.listen.connect(self.guard(self._listen_module))
        self._master_pane.keep.connect(self.guard(self._keep_module))
        #: D'où part la chaîne, et ses boutons, par champ.
        self._colour_buttons = self._master_pane.colour_buttons
        self._master_knobs = self._master_pane.knobs
        column.addWidget(self._master_pane)
        column.addStretch(1)
        return host

    def _show_master(self) -> None:
        """L'étape Masteriser montre la sortie du projet — sa destination,
        les deux volets, ce qu'on entend —, la mesure du morceau contre sa
        cible, et ce que l'assistant dit de chaque module du fichier."""
        project = self._project
        master = project.mix.master if project is not None \
            else mixer.Master()
        for key, button in self._target_buttons.items():
            button.setChecked(key == master.target)
        self._show_listen()
        self._deluge_master_pane.set_advanced(self.advanced())
        self._deluge_master_pane.set_values(
            project.mix.song if project is not None else songmaster.new(),
            master.deluge)
        measure = self._song_measure
        seen = measure.input if measure is not None else None
        self._machine_peak_label.setText(
            tr("Sur le morceau entier, la sortie du Deluge monte à %s dBFS "
               "— au-dessus de 0, la machine écrête.")
            % decimal(seen.machine_peak, 1) if seen is not None
            else tr("La crête de la sortie du Deluge vient avec la mesure du "
                    "morceau."))
        self._loudness.set_reading(
            measure.integrated if measure is not None else None,
            mixer.TARGETS.get(master.target),
            measure.true_peak if measure is not None else None,
            measure.lra if measure is not None else None,
            measure.limiter if measure is not None else None)
        self._loudness.set_before(seen.integrated if seen is not None
                                  else None,
                                  seen.true_peak if seen is not None
                                  else None)
        self._loudness.set_stale(self._measure_stale)
        curves = []
        if measure is not None:
            curves.append((0, self.color, *measure.spectrum))
        reference = self._master_reference()
        if reference is not None:
            levels = list(reference.spectrum[1])
            if measure is not None:
                # Ramenée au niveau du morceau : c'est l'équilibre qu'on
                # compare, pas la force.
                middle = slice(6, 22)       # de 100 Hz à 3 kHz
                shift = sum(measure.spectrum[1][middle]) / 16.0 \
                    - sum(levels[middle]) / 16.0
                levels = [level + shift for level in levels]
            curves.append((1, GREY_LIGHT, reference.spectrum[0], levels))
        self._balance.set_tracks(curves)
        self._balance.set_chosen(0)
        # La couleur visée et sa tolérance, autour du spectre du morceau ;
        # la courbe de l'égaliseur du fichier par-dessus.
        pivot = _pivot(measure.spectrum) if measure is not None else None
        slope, _compared = mastering_core.target_slope(reference)
        self._balance.set_target(slope if pivot is not None else None,
                                 mastering_core.SLOPE_SLACK, pivot)
        audio = master.audio
        coefs = mixdsp.eq4(audio.eq_low, audio.eq_lowmid, audio.eq_highmid,
                           audio.eq_high, audio.eq_low_hz, audio.eq_lowmid_hz,
                           audio.eq_highmid_hz, audio.eq_high_hz,
                           audio.eq_lowmid_q, audio.eq_highmid_q)
        bands = [float(f) for f in loudness.BANDS]
        response = mixdsp.response_db(coefs, bands)
        # Un égaliseur à plat ne se dessine pas : une ligne droite à travers
        # le spectre ne dirait rien.
        self._balance.set_eq_curve(
            bands, response if float(np.max(np.abs(response))) > 0.05
            else None)
        self._sections_view.set_sections(
            self._section_levels(project, measure),
            mixer.TARGETS.get(master.target))
        self._correlation.set_value(seen.corr if seen is not None else None)
        self._module_advice = mastering_core.advise(
            measure, master, reference, self._reach_drive) \
            if measure is not None else None
        self._master_pane.set_values(master)
        self._master_pane.set_advanced(self.advanced())
        self._master_pane.set_advice(self._module_advice)
        self._show_candidate()
        self._reference_clear_button.setVisible(
            bool(master.reference) and self.advanced())
        if self._tabs.currentIndex() == MASTER:
            self._wake_reference()

    def _section_levels(self, project, measure) -> list:
        """``[(nom, début en s, durée en s, LUFS)]`` : le niveau de chaque
        section du morceau mesuré, à la sortie."""
        if project is None or measure is None or not measure.sections:
            return []
        out = []
        for rank, (section, level) in enumerate(zip(project.sections,
                                                    measure.sections)):
            start = atelier.section_frames(project, rank) / mixer.SR
            end = atelier.section_frames(project, rank + 1) / mixer.SR
            out.append((tr(section.name), start, end - start, level))
        return out

    def _master_reference(self):
        """La mesure du morceau de référence du projet, ou ``None``. La
        référence mesurée n'est celle du projet que si c'est le même
        fichier — [Défaire] peut en avoir rendu une autre."""
        project = self._project
        path = project.mix.master.reference if project is not None else ""
        return self._reference if path and path == self._reference_path \
            else None

    # -- ce qu'on entend : la machine ou le fichier ------------------------- #

    def _show_listen(self) -> None:
        """L'interrupteur d'écoute, les deux volets, les écoutes de
        contrôle : ce qu'on entend, partout pareil."""
        mode = self._listen_mode
        for key, button in self._listen_buttons.items():
            button.setChecked(key == mode)
        for key, button in self._master_volets.items():
            button.setChecked(key == mode)
        self._master_stack.setCurrentIndex(0 if mode == "deluge" else 1)
        self._volet_phrase.setText(
            tr("Ces réglages partent avec le morceau.") if mode == "deluge"
            else tr("Ces réglages ne sont que dans le fichier exporté."))
        for key, button in self._check_buttons.items():
            button.setChecked(key == self._check)
            button.setVisible(self.advanced())

    def _resend(self) -> None:
        """Ce qu'on entend a changé — l'écoute, le contrôle, le niveau égal :
        le moteur le reprend à sa tranche suivante."""
        if self._engine is not None:
            self._send_mix()

    def _set_listen(self, mode: str, quiet: bool = False) -> None:
        """Ce qu'on entend : la sortie du Deluge, ou le fichier — choisi au
        volet de l'étape Masteriser ou à l'interrupteur, le même état.
        ``quiet`` : une étape sans interrupteur le remet, sans le dire."""
        changed = mode != self._listen_mode
        self._listen_mode = mode
        self._show_listen()
        if not changed:
            return
        # Le niveau égal ne vaut qu'à l'écoute du fichier : il suit.
        self._resend()
        if quiet:
            return
        self.say(tr("Écoute : la sortie du Deluge — ce que jouera le morceau "
                    "écrit sur la carte.") if mode == "deluge"
                 else tr("Écoute : le fichier — ce que sera l'export, avec "
                         "son master."))

    def _set_check(self, check: str) -> None:
        """Une écoute de contrôle — un second clic la retire. Pour l'oreille
        seule : ni le projet, ni le fichier n'en savent rien."""
        self._check = None if self._check == check else check
        self._show_listen()
        self._resend()

    def _end_checks(self) -> bool:
        """Les écoutes de contrôle ne valent qu'à l'étape Masteriser, en
        mode avancé, où on les voit : ailleurs, elles s'éteignent — on ne
        mixe pas en mono sans rien qui le dise. Rend vrai si l'une
        s'éteint."""
        if self._check is None or (self._tabs.currentIndex() == MASTER
                                   and self.advanced()):
            return False
        self._check = None
        self._show_listen()
        return True

    @property
    def _hearing_candidate(self) -> bool:
        """Entend-on la proposition ? Tant que le moteur joue sa copie du
        projet — un geste, l'arrêt, une autre écoute la lui retirent, et
        la barre le dit (:meth:`_show_candidate`)."""
        twin = self._candidate_twin
        return self._candidate is not None and twin is not None \
            and self._preview_mix is twin

    def _comparing(self) -> bool:
        """Compare-t-on la proposition au morceau tel quel, à niveau égal ?
        Seulement à l'étape Masteriser, à l'écoute du fichier, le projet ou
        sa copie avec la proposition au moteur — pas celle d'une carte du
        guide —, et les deux niveaux mesurés avec la mesure
        d'aujourd'hui."""
        measure, level = self._song_measure, self._candidate_level
        return self._candidate is not None and level is not None \
            and math.isfinite(float(level)) and measure is not None \
            and not self._measure_stale \
            and math.isfinite(float(measure.integrated)) \
            and self._listen_mode == "fichier" \
            and self._tabs.currentIndex() == MASTER \
            and (self._preview_mix is None or self._hearing_candidate)

    def _match_db(self) -> float:
        """Le gain de ce qu'on entend quand on compare la proposition au
        morceau tel quel : le plus fort des deux est baissé au niveau de
        l'autre — on entend ce qu'elle change, pas qu'elle est plus forte.
        Rien n'est jamais monté : aucun limiteur ne suit (relecture finale).
        0 hors de la comparaison (:meth:`_comparing`)."""
        if not self._comparing():
            return 0.0
        gap = float(self._candidate_level) \
            - float(self._song_measure.integrated)
        return min(0.0, -gap if self._hearing_candidate else gap)

    # -- ce que propose l'assistant ----------------------------------------- #

    def _set_strength(self, key: str) -> None:
        """Une force de [Proposer un mastering] ; une proposition déjà là se
        refait à cette force — et s'entend, si on l'écoutait."""
        self._strength = key
        if self._candidate is not None and self._candidate_from == "propose" \
                and key != self._candidate_strength:
            hearing = self._hearing_candidate
            self._propose()
            if hearing and self._candidate is not None \
                    and self._candidate_strength == key:
                self._hear_candidate(True)
        self._show_candidate()

    def _propose(self) -> None:
        """[Proposer un mastering] : toute la chaîne du fichier, d'après la
        mesure du morceau — qui part d'abord, s'il n'est pas mesuré."""
        project = self._project
        if project is None:
            return
        measure = self._song_measure
        if measure is None or self._measure_stale or measure.input is None:
            self._propose_pending = True
            if self._measure_worker is None:
                self._measure()
            self.say(tr("Je mesure le morceau d'abord : la proposition "
                        "suit."))
            return
        self._propose_pending = False
        self._set_candidate(mastering_core.propose(
            measure, project.mix.master, self._strength,
            self._master_reference(), self._reach_drive), "propose")

    def _module_proposal(self, module: str):
        """La chaîne du projet avec la proposition de l'assistant pour
        ``module`` — ou ``None`` s'il ne propose rien."""
        advice = (self._module_advice or {}).get(module)
        if advice is None or not advice.proposal or self._project is None:
            return None
        audio = copy.deepcopy(self._project.mix.master.audio)
        for field, value in advice.proposal.items():
            setattr(audio, field, float(value))
        return audio

    def _set_candidate(self, audio, source: str, fields=None) -> None:
        """Une proposition à écouter avant de la garder — ``fields`` : les
        réglages qu'elle pose (tous, à défaut). Celle qu'on écoutait part :
        on entend le morceau tel quel, et la barre le dit. Son niveau se
        mesure à part, pour l'écoute à niveau égal."""
        if self._hearing_candidate:
            self._preview_mix = None
        self._candidate_twin = None
        self._candidate = audio
        self._candidate_from = source
        self._candidate_fields = tuple(
            item.name for item in dataclasses.fields(mixer.AudioMaster)) \
            if fields is None else tuple(fields)
        self._candidate_strength = self._strength
        self._measure_candidate()
        self._resend()
        self._show_candidate()
        self.say(tr("%s : [Avec] la fait entendre, [Tel quel] le morceau — à "
                    "niveau égal ; [Garder] la pose.")
                 % self._candidate_name())

    def _candidate_audio(self):
        """La chaîne qu'on entend avec la proposition, et que [Garder] pose :
        celle du projet, avec les réglages de la proposition — pour un
        module, les siens seulement ; ce qu'on a tourné depuis ailleurs
        reste."""
        audio = copy.deepcopy(self._project.mix.master.audio)
        for field in self._candidate_fields:
            setattr(audio, field, getattr(self._candidate, field))
        return audio

    def _candidate_mix(self):
        """Une copie du mixage du projet, avec la proposition."""
        twin = copy.deepcopy(self._project.mix)
        twin.master.audio = self._candidate_audio()
        return twin

    def _measure_candidate(self) -> None:
        """Le niveau de la proposition, mesuré à part sur le morceau entier,
        avec le mixage d'aujourd'hui : jusque-là, pas de niveau égal."""
        self._forget_candidate_worker()
        self._candidate_level = None
        project = self._project
        if self._candidate is None or project is None:
            return
        passage = atelier.song_passage(project)
        if not passage.tracks:
            return
        serial = self._candidate_serial
        self._candidate_worker = self.run(
            _measure_level, self._song_tracks, passage, self._candidate_mix(),
            self.sd if self.ctx.has_card else None, self._kept_tracks(),
            on_result=self.guard(
                lambda level, n=serial: self._candidate_measured(level, n)),
            on_error=self.guard(
                lambda message, n=serial: self._candidate_failed(message, n)),
            title=tr("Mesure de la proposition"), quiet=True)

    def _forget_candidate_worker(self) -> None:
        self._candidate_serial += 1
        worker, self._candidate_worker = self._candidate_worker, None
        if worker is not None:
            try:
                worker.cancel()
            except RuntimeError:        # le fil a fini, Qt l'a déjà rendu
                pass

    def _candidate_measured(self, level, serial: int) -> None:
        if serial != self._candidate_serial:
            return                      # une autre proposition depuis
        self._candidate_worker = None
        self._candidate_level = level
        self._show_candidate()
        self._resend()

    def _candidate_failed(self, message: str, serial: int) -> None:
        """Sans ce niveau, la comparaison se fait sans le rattrapage."""
        log.warning("niveau de la proposition non mesuré : %s", message)
        if serial == self._candidate_serial:
            self._candidate_worker = None

    def _candidate_name(self) -> str:
        if self._candidate_from == "propose":
            return tr(_STRENGTH_NAMES[self._candidate_strength])
        return tr("Proposition de l'assistant : %s") % tr(
            MODULE_TITLES.get(self._candidate_from, ""))

    def _set_preview(self, mix) -> None:
        """Le mixage que le moteur joue à la place de celui du projet — une
        copie avec une proposition, du guide ou de l'assistant —, ou
        ``None`` : la barre de la proposition suit."""
        self._preview_mix = mix
        self._show_candidate()

    def _show_candidate(self) -> None:
        """La barre de la proposition qu'on écoute, et ce qu'on en
        entend."""
        for key, button in self._strength_buttons.items():
            button.setChecked(key == self._strength)
        shown = self._candidate is not None
        hearing = self._hearing_candidate
        self._candidate_bar.setVisible(shown)
        if shown:
            level = tr("à niveau égal") \
                if self._candidate_level is not None \
                and not self._measure_stale else tr("mesure de son niveau…")
            self._candidate_label.setText("%s — %s" % (self._candidate_name(),
                                                       level))
            self._with_button.setChecked(hearing)
            self._as_is_button.setChecked(not hearing)
        self._master_pane.set_listening(
            self._candidate_from if shown and hearing
            and self._candidate_from != "propose" else None)

    def _hear_candidate(self, with_it: bool) -> None:
        """[Avec] ou [Tel quel] : la proposition, sur une copie, ou le
        morceau — à niveau égal. Sans écoute en cours, le morceau entier se
        met à jouer."""
        if self._candidate is None or self._project is None:
            return
        twin = self._candidate_mix() if with_it else None
        self._candidate_twin = twin
        if self._live_playing():
            self._preview_mix = twin
            self._send_mix()
        else:
            self._listen_whole()
            # Le moteur la recevra en partant.
            self._preview_mix = twin
        self._show_candidate()
        self.say(tr("Avec « %s » — sur une copie, rien n'est changé.")
                 % self._candidate_name() if with_it
                 else tr("Tel quel : le master du fichier du morceau, au "
                         "niveau de la proposition."))

    def _keep_candidate(self) -> None:
        """[Garder] : la proposition devient la chaîne du fichier — un geste
        que [Défaire] rend."""
        if self._candidate is None or self._project is None:
            return
        audio = self._candidate_audio()
        gesture = "propose" if self._candidate_from == "propose" \
            else "audio_module"
        self._drop_candidate(quiet=True)
        self._mix_edit(gesture, gesture,
                       lambda mix: setattr(mix.master, "audio", audio),
                       coalesce=False)
        self.say(tr("Gardé : la proposition est dans le master du fichier. "
                    "[Défaire] la rend."))

    def _drop_candidate(self, quiet: bool = False) -> None:
        """[Laisser] : la proposition s'oublie ; le morceau joue tel
        quel."""
        self._forget_candidate_worker()
        if self._hearing_candidate:
            self._preview_mix = None
        self._candidate = None
        self._candidate_from = ""
        self._candidate_fields = ()
        self._candidate_level = None
        self._candidate_twin = None
        self._resend()
        self._show_candidate()
        if not quiet:
            self.say(tr("Proposition laissée : le master du fichier n'a pas "
                        "changé."))

    def _listen_module(self, module: str) -> None:
        """[Écouter] d'un module : sa proposition, sur la chaîne du projet ;
        un second clic rend le morceau tel quel."""
        if self._candidate_from == module and self._hearing_candidate:
            self._hear_candidate(False)
            return
        audio = self._module_proposal(module)
        if audio is None:
            return
        self._set_candidate(audio, module,
                            tuple(self._module_advice[module].proposal))
        self._hear_candidate(True)

    def _keep_module(self, module: str) -> None:
        """[Garder] d'un module : sa proposition, d'un geste."""
        audio = self._module_proposal(module)
        if audio is None:
            return
        self._drop_candidate(quiet=True)
        self._mix_edit("audio_module", ("audio_module", module),
                       lambda mix: setattr(mix.master, "audio", audio),
                       coalesce=False)
        self.say(tr("Gardé : %s. [Défaire] le rend.")
                 % tr(MODULE_TITLES[module]))

    # -- la sortie : destination, couleur, boutons ----------------------------- #

    def _set_target(self, key: str) -> None:
        """La destination du morceau : la cible de son niveau. Le niveau à
        pousser visait l'ancienne : il se recalcule."""
        if key != self._project.mix.master.target:
            self._mix_edit("target", "target",
                           lambda mix: setattr(mix.master, "target", key),
                           coalesce=False)
            self._forget_reach()
            self._reach()
        # Le clic a pu décocher le bouton de lui-même.
        self._show_master()

    def _master_changed(self, key: str, value) -> None:
        """D'où part la chaîne du fichier, ou l'un de ses boutons — un champ
        de :class:`mixer.AudioMaster`."""
        if key == "machine":
            self._mix_edit("machine", "machine",
                           lambda mix: setattr(mix.master, "machine", value),
                           coalesce=False)
        else:
            self._mix_edit("audio_" + key, ("audio", key),
                           lambda mix: setattr(mix.master.audio, key,
                                               float(value)))

    # -- mesurer le morceau entier ---------------------------------------------- #

    def _kept_tracks(self):
        """Les pistes que la mesure et l'export gardent : toutes, sauf les
        muettes — le solo est pour l'oreille. ``None`` : toutes."""
        project = self._project
        if project is None or not self._muted:
            return None
        return {t.uid for t in project.tracks} - self._muted

    def _measure(self, quiet: bool = False) -> None:
        """Mesure le morceau entier, dans un fil : ses pistes (une fois —
        elles restent sur le disque), puis son mélange par le moteur.
        ``quiet`` : relancée d'elle-même après un réglage, elle n'annonce
        pas son travail — son résultat, si : la barre d'état ne garde pas
        le niveau d'avant."""
        self._measure_timer.stop()
        project = self._project
        if project is None:
            return
        self._drop_measure()
        passage = atelier.song_passage(project)
        if not passage.tracks:
            self._measured(mixer.SongMeasure(), self._measure_serial)
            return
        serial = self._measure_serial
        # Où commence chaque section : le niveau de chacune se lit au
        # passage.
        starts = [atelier.section_frames(project, rank)
                  for rank in range(len(project.sections))]
        self._measure_worker = self.run(
            functools.partial(_measure_song, sections=starts),
            self._song_tracks, passage, copy.deepcopy(project.mix),
            self.sd if self.ctx.has_card else None, self._kept_tracks(),
            on_result=self.guard(
                lambda measure, n=serial: self._measured(measure, n)),
            on_error=self.guard(
                lambda message, n=serial: self._measure_failed(message, n)),
            title=tr("Mesure du morceau"), quiet=quiet)
        # Le guide dit qu'il mesure.
        self._guide_now()

    def _measure_again(self) -> None:
        """La minuterie : la mesure repart d'elle-même, sans rien dire."""
        try:
            if not getattr(self.ctx, "closed", False):
                self._measure(quiet=True)
        except Exception:               # noqa: BLE001 - la mesure n'est pas vitale
            log.exception("mesure du morceau non relancée")

    def _drop_measure(self) -> None:
        """Une mesure en cours ne vaut plus : son résultat sera jeté — et
        avec elle le niveau à pousser qu'on en tirait."""
        self._measure_serial += 1
        worker, self._measure_worker = self._measure_worker, None
        if worker is not None:
            try:
                worker.cancel()
            except RuntimeError:        # le fil a fini, Qt l'a déjà rendu
                pass
        self._forget_reach()

    def _forget_reach(self) -> None:
        """Le niveau à pousser ne vaut plus — une autre mesure, une autre
        destination — : le calcul en cours est jeté."""
        self._reach_drive = None
        worker, self._reach_worker = self._reach_worker, None
        if worker is not None:
            try:
                worker.cancel()
            except RuntimeError:        # le fil a fini, Qt l'a déjà rendu
                pass

    def _measured(self, measure, serial: int) -> None:
        if serial != self._measure_serial or measure is None:
            return                      # dépassée, ou arrêtée
        self._measure_worker = None
        self._measure_stale = False
        if not math.isfinite(measure.integrated):
            self._song_measure = None
            # Rien à exporter non plus — ni à proposer.
            self._export_request = None
            self._propose_pending = False
            self._show_master()
            self._guide_now()
            self.say(tr("Rien ne sonne dans ce morceau : placez des clips "
                        "dans ses sections, ou rendez une piste à "
                        "l'écoute."))
            return
        self._song_measure = measure
        self._show_master()
        self.say(tr("Morceau mesuré : %s LUFS, crête vraie %s dB, "
                    "plage %s LU.") % (
            decimal(measure.integrated, 1), decimal(measure.true_peak, 1),
            decimal(measure.lra, 1)))
        # Le guide juge le morceau mesuré — et calcule, à la suite, le
        # niveau à pousser s'il a de quoi le proposer.
        self._guide_now()
        self._reach()
        if self._propose_pending:
            # [Proposer un mastering] attendait cette mesure.
            self._propose()
        elif self._candidate is not None and self._candidate_level is None \
                and self._candidate_worker is None:
            # Le morceau a changé sous la proposition : son niveau se
            # remesure avec lui, pour l'écoute à niveau égal.
            self._measure_candidate()
        self._show_candidate()
        self._resend()
        if self._export_request is not None:
            # Un export attendait cette mesure : son plan peut se dire.
            self._export_plan()

    def _reach(self) -> None:
        """Le niveau à pousser pour que le morceau mesuré atteigne la cible
        de sa destination, calculé dans un fil — trois mesures du morceau au
        plus (:func:`mixer.reach_target`). À l'étape Masteriser, où le guide
        le propose : à la suite de la mesure si l'on y est, en y entrant
        sinon — la mesure qu'un export demande, à l'étape Sortir, ne le
        lance pas pendant que le fichier s'écrit. Une fois par mesure, et
        seulement si le guide a de quoi le proposer : un morceau à sa cible,
        une destination libre, un limiteur qui travaille déjà n'en demandent
        pas. Pas sans moteur compilé non plus — trois mesures du morceau en
        Python, c'est des minutes : la proposition garde son estimation."""
        project, measure = self._project, self._song_measure
        if project is None or measure is None or self._measure_stale \
                or self._measure_worker is not None \
                or self._reach_worker is not None \
                or self._reach_drive is not None \
                or self._tabs.currentIndex() != MASTER \
                or not mixer.live():
            return
        niveau = next((point for point in guide_mod.master_points(
            project, measure) if point.key == "niveau"), None)
        if niveau is None or niveau.finding is None \
                or not niveau.finding.fixes:
            return
        serial, target = self._measure_serial, project.mix.master.target
        self._reach_worker = self.run(
            _reach_target, self._song_tracks, atelier.song_passage(project),
            copy.deepcopy(project.mix), float(mixer.TARGETS[target]),
            self.sd if self.ctx.has_card else None, self._kept_tracks(),
            on_result=self.guard(
                lambda drive, n=serial, t=target: self._drive_reached(
                    drive, n, t)),
            on_error=self.guard(
                lambda message, n=serial: self._reach_failed(message, n)),
            title=tr("Calcul du niveau à pousser"), quiet=True)

    def _drive_reached(self, drive, serial: int, target: str | None = None
                       ) -> None:
        if serial != self._measure_serial or self._measure_stale:
            return                      # la mesure dont il venait ne vaut plus
        if target is not None and self._project is not None \
                and target != self._project.mix.master.target:
            return                      # il visait une autre destination
        self._reach_worker = None
        if drive is None:
            return
        self._reach_drive = float(drive)
        # L'assistant et le guide disent le même niveau : le calculé.
        self._show_master()
        self._guide_now()

    def _reach_failed(self, message: str, serial: int) -> None:
        """Sans ce calcul, la proposition du guide garde son estimation."""
        log.warning("niveau à pousser non calculé : %s", message)
        if serial == self._measure_serial:
            self._reach_worker = None

    def _measure_failed(self, message: str, serial: int) -> None:
        if serial == self._measure_serial:
            self._measure_worker = None
            self._export_request = None
            self.say(tr("Mesure impossible : %s") % message)

    def _measure_outdated(self, again: bool = False) -> None:
        """Ce qu'on entendrait a changé : la mesure du morceau est périmée —
        ses chiffres restent, dits « à remesurer ». ``again`` : un réglage
        de la console ou de la sortie, fait à l'étape Masteriser ; la mesure
        repart d'elle-même une seconde après le dernier. Celle du mélange,
        que le guide juge à l'étape Mixer, est périmée du même coup — et le
        niveau d'une proposition, mesuré avec l'ancien morceau."""
        self._mix_outdated()
        if self._candidate is not None:
            self._forget_candidate_worker()
            self._candidate_level = None
            self._show_candidate()
            # Plus de niveau égal tant qu'il n'est pas remesuré : le moteur
            # le perd dès ce geste.
            self._resend()
        if self._export_request is not None:
            # Le plan d'un export attendait la mesure du morceau d'avant.
            self._export_request = None
            self.say(tr("Export abandonné : le morceau a changé pendant sa "
                        "mesure."))
        running = self._measure_worker is not None
        if self._song_measure is None and not running:
            return
        # Une mesure en cours mesurait le morceau d'avant : elle est jetée,
        # et repart d'elle-même.
        self._drop_measure()
        if self._song_measure is not None:
            self._measure_stale = True
            self._show_master()
        if (again or running) and self._tabs.currentIndex() == MASTER:
            self._measure_timer.start()

    # -- le morceau de référence ------------------------------------------------ #

    def _choose_reference(self) -> None:
        """[Morceau de référence…] : un fichier audio de son choix."""
        from ...core import compressed

        patterns = untranslated("*.wav *.aif *.aiff") + "".join(
            " *" + ext for ext in compressed.EXTENSIONS
            if compressed.available())
        path, _filter = QFileDialog.getOpenFileName(
            self, tr("Morceau de référence"), "",
            tr("Fichiers audio (%s)") % patterns)
        if path:
            self._load_reference(path, chosen=True)

    def _load_reference(self, path: str, chosen: bool = False) -> None:
        """Mesure le fichier ``path`` dans un fil. ``chosen`` : on vient de
        le choisir — il devient la référence du projet s'il se lit."""
        self._reference_tried = str(path)
        ident = self._project.ident if self._project is not None else ""
        self.run(_measure_reference, path,
                 on_result=self.guard(
                     lambda result, p=str(path), c=chosen:
                     self._reference_measured(result, p, c, ident)),
                 title=tr("Mesure de la référence"), quiet=not chosen)

    def _reference_measured(self, result, path: str, chosen: bool,
                            ident: str) -> None:
        if self._project is not None and self._project.ident != ident:
            return                  # choisie pour un autre morceau
        measure, error = result
        if measure is None:
            self.say(tr("Référence illisible (%s) : %s")
                     % (Path(path).name, error))
            return
        if self._project is None:
            return
        if chosen:
            self._reference, self._reference_path = measure, path
            self._set_reference(path)
            self.say(tr("Référence mesurée : %s — %s LUFS, plage %s LU.") % (
                Path(path).name, decimal(measure.integrated, 1),
                decimal(measure.lra, 1)))
        elif path == self._project.mix.master.reference:
            self._reference, self._reference_path = measure, path
            self._show_master()
            # Le morceau a pu être mesuré avant elle : sa couleur se juge
            # maintenant contre elle.
            self._guide_now()

    def _set_reference(self, path: str) -> None:
        """Pose — ou retire — le morceau de référence du projet."""
        self._reference_tried = str(path)
        self._mix_edit("reference", "reference",
                       lambda mix: setattr(mix.master, "reference",
                                           str(path)), coalesce=False)

    def _wake_reference(self) -> None:
        """La référence d'un projet rouvert se mesure quand l'étape
        Masteriser s'ouvre — une fois par fichier."""
        project = self._project
        path = project.mix.master.reference if project is not None else ""
        if path and path != self._reference_path \
                and path != self._reference_tried:
            self._load_reference(path)

    # -- mesurer le mélange, pour le guide ------------------------------------- #

    def _enter_mix(self) -> None:
        """L'étape Mixer s'ouvre : le guide y juge le mélange sur sa mesure.
        Elle part si elle manque ou ne vaut plus — une fois : y revenir
        sans rien avoir changé ne mesure pas de nouveau."""
        if self._project is not None and self._mix_stale \
                and self._mix_worker is None:
            self._measure_mix()

    def _measure_mix(self) -> None:
        """Mesure le mélange pour le guide, dans un fil : les pistes brutes
        de la section la plus pleine — celles de l'écoute, que la page garde
        déjà le plus souvent —, passées par la console
        (:func:`mixanalysis.measure`). Les muettes n'en sont pas ; le solo
        n'est que pour l'oreille."""
        self._mix_timer.stop()
        self._drop_mix_measure()
        project = self._project
        index = atelier.fullest_section(project) if project is not None \
            else -1
        passage, bars = None, 0
        if index >= 0:
            parts, _drums, bars = atelier.section_parts(project, index)
            passage = atelier.passage(project, parts, bars)
        if passage is None or not passage.tracks:
            # Rien ne sonne : rien à mesurer, tant que rien ne change.
            self._mix_measured(None, self._mix_serial)
            return
        serial = self._mix_serial
        roles = {t.uid: "Batterie" if t.is_drums else t.part
                 for t in project.tracks}
        self._mix_worker = self.run(
            _measure_mix, passage, copy.deepcopy(project.mix),
            self.sd if self.ctx.has_card else None, self._render_cache,
            roles, guide_mod.sound_wets(project), self._kept_tracks(),
            index, bars,
            on_result=self.guard(
                lambda measure, n=serial: self._mix_measured(measure, n)),
            on_error=self.guard(
                lambda message, n=serial: self._mix_failed(message, n)),
            title=tr("Mesure du mélange"), quiet=True)

    def _measure_mix_again(self) -> None:
        """La minuterie : le mélange se remesure de lui-même — si l'on est
        encore à l'étape Mixer ; sinon il attendra qu'on y revienne."""
        try:
            if getattr(self.ctx, "closed", False) \
                    or self._tabs.currentIndex() != MIX:
                return
            self._measure_mix()
            self._guide_now()
        except Exception:               # noqa: BLE001 - la mesure n'est pas vitale
            log.exception("mesure du mélange non relancée")

    def _drop_mix_measure(self) -> None:
        """Une mesure du mélange en cours ne vaut plus : son résultat sera
        jeté."""
        self._mix_serial += 1
        worker, self._mix_worker = self._mix_worker, None
        if worker is not None:
            try:
                worker.cancel()
            except RuntimeError:        # le fil a fini, Qt l'a déjà rendu
                pass

    def _mix_measured(self, measure, serial: int) -> None:
        if serial != self._mix_serial:
            return                      # dépassée
        self._mix_worker = None
        self._mix_stale = False
        self._mix_measure = measure if measure is not None \
            and measure.tracks else None
        self._show_mix_measure()
        self._guide_now()

    def _mix_failed(self, message: str, serial: int) -> None:
        if serial == self._mix_serial:
            self._mix_worker = None
            self._mix_stale = False
            self.say(tr("Mesure du mélange impossible : %s") % message)
            self._guide_now()

    def _mix_outdated(self) -> None:
        """Ce qu'on entendrait a changé : la mesure du mélange ne vaut
        plus. À l'étape Mixer elle repart d'elle-même, six dixièmes de
        seconde après le dernier geste — d'ici là les points du guide
        gardent ce qu'ils disaient ; ailleurs, elle attendra qu'on y
        revienne. Sans moteur compilé, elle attend toujours qu'on y
        revienne."""
        self._mix_stale = True
        # Une mesure en cours mesurait le mélange d'avant.
        self._drop_mix_measure()
        if self._project is None or self._tabs.currentIndex() != MIX:
            return
        if mixer.live():
            self._mix_timer.start()
        else:
            # Sans moteur compilé, mesurer une section prend une minute de
            # calcul (0,3 fois le temps réel, mesuré) : la mesure ne repart
            # qu'en revenant à l'étape. D'ici là ce que disaient les points
            # ne vaut plus : ils attendent, et le guide le dit.
            self._mix_measure = None
            self._show_mix_measure()
            self._guide_timer.start()

    def _show_mix_measure(self) -> None:
        """Le spectre de la console montre ce que chaque piste mesurée
        occupe, du grave à l'aigu."""
        project, measure = self._project, self._mix_measure
        curves = []
        if project is not None and measure is not None:
            bands = tuple(float(f) for f in mixanalysis.BANDS)
            for track in project.tracks:
                seen = measure.tracks.get(track.uid)
                if seen is not None and len(seen.spectrum) == len(bands):
                    curves.append((track.uid, part_color(track.part), bands,
                                   tuple(float(v) for v in seen.spectrum)))
        self._spectrum.set_tracks(curves)
        self._mark_mix()

    def _mark_mix(self) -> None:
        """Le spectre trace la bande que désigne le constat choisi — le
        grave que deux pistes se disputent —, ou plus rien."""
        finding = self._finding(self._marked) if self._marked else None
        band = finding.data.get("band") if finding is not None else None
        self._spectrum.set_overlap(tuple(band) if band else None)

    def _points_note(self, stage: int) -> str:
        """Le mot du guide sous la liste de ses points, quand ils attendent
        leur mesure : ce qu'il fait, ou ce qu'il faut faire."""
        bilan = self._bilan
        if bilan is None or not bilan.points or any(
                point.state != guide_mod.mixing.WAITING
                for point in bilan.points):
            return ""
        if stage == MIXING:
            if self._mix_worker is not None:
                return tr("Je mesure le mélange — la section la plus pleine "
                          "du morceau.")
            if self._mix_stale and not mixer.live():
                return tr("Le mélange a changé : sans moteur compilé, je ne "
                          "le remesure qu'en revenant à cette étape.")
            # Aucune section ne joue de clip, ou tout est muet : la
            # phrase que la page dit déjà du morceau entier.
            return tr("Rien ne sonne dans ce morceau : placez des clips "
                      "dans ses sections, ou rendez une piste à l'écoute.")
        if self._measure_worker is not None \
                or self._measure_timer.isActive():
            if self._measure_stale:
                return tr("Je remesure le morceau : un réglage a changé ce "
                          "qu'on entend.")
            return tr("Je mesure le morceau entier.")
        if self._measure_stale:
            # Changé à une autre étape : rien ne le remesure tout seul.
            return tr("Le morceau a changé depuis sa mesure : [Mesurer le "
                      "morceau] la refait.")
        return tr("[Mesurer le morceau] : je jugerai sa couleur, son niveau "
                  "et ses crêtes.")

    def _fill_mix(self) -> None:
        """Une tranche par piste. Refaite quand les pistes changent — pas
        quand on tire un curseur : la tranche qu'on tient resterait dans la
        main."""
        project = self._project
        pistes = list(project.tracks) if project is not None else []
        voulues = [(t.uid, atelier.track_label(t), part_color(t.part))
                   for t in pistes]
        en_place = [(s.uid, s.name(), s.color())
                    for s in self._strips.values()]
        if voulues != en_place:
            for tranche in self._strips.values():
                self._mix_row.removeWidget(tranche)
                tranche.setParent(None)
                tranche.deleteLater()
            self._strips = {}
            # Une tranche qu'on tenait n'est plus là pour dire qu'on la
            # lâche.
            self._mix_held = False
            for rang, (uid, nom, couleur) in enumerate(voulues):
                tranche = ConsoleStrip(uid, nom, couleur)
                tranche.gainChanged.connect(self.guard(
                    lambda u, v: self._strip_set(u, "gain", v)))
                tranche.panChanged.connect(self.guard(
                    lambda u, v: self._strip_set(u, "pan", v)))
                tranche.sendChanged.connect(self.guard(
                    lambda u, v: self._machine_set(u, "reverb", v)))
                tranche.muteToggled.connect(self.guard(self._toggle_mute))
                tranche.soloToggled.connect(self.guard(self._toggle_solo))
                tranche.selected.connect(self.guard(self._strip_chosen))
                for piece in (tranche.fader, tranche.pan_knob,
                              tranche.send_knob):
                    piece.pressed.connect(self._mix_press)
                    piece.released.connect(self._mix_release)
                tranche.set_compact(self._compact)
                self._mix_row.insertWidget(rang, tranche)
                # Montrée tout de suite — Qt ne le ferait qu'au tour de
                # boucle suivant —, pour compter dans la largeur demandée.
                tranche.show()
                self._strips[uid] = tranche
        self._mix_empty.setVisible(not pistes)
        self._show_mix()
        # Une piste de plus ou de moins : le volet rend ou reprend sa place.
        self._fit_console()

    def _show_mix(self) -> None:
        """La console montre le mixage du projet — sans rien demander."""
        project = self._project
        mix = project.mix if project is not None else mixer.Mix()
        neutre = mixer.Strip()
        for uid, tranche in self._strips.items():
            # ``get``, pas ``strip`` : montrer une tranche ne la crée pas.
            tranche.set_strip(mix.strips.get(uid, neutre),
                              self._strip_target(uid))
        self._output_strip.set_gain(mix.master.gain)
        self._show_chosen_strip()
        self._show_master()

    def _strip_target(self, uid):
        """Ce que règle la tranche de la piste ``uid`` sur le Deluge : le
        son d'un synthé — celui qu'on entend, même généré —, le kit d'une
        batterie ; ``None`` pour une piste MIDI ou CV, qui sonne ailleurs."""
        return atelier.strip_target(self._project, uid)

    def _show_chosen_strip(self) -> None:
        """Le volet Tranche : les boutons de la piste choisie dans la
        grille — sa place, et les réglages de la machine qu'elle règle."""
        project = self._project
        mix = project.mix if project is not None else mixer.Mix()
        track = self._track()
        uid = track.uid if track is not None else None
        pane = self._strip_pane
        target = self._strip_target(uid)
        if track is not None and target is None:
            pane.set_subject("computer", atelier.track_label(track),
                             part_color(track.part), tr(
                                 "Sur l'ordinateur seulement : cette piste "
                                 "sonne hors du Deluge — sa tranche n'a que "
                                 "son niveau et sa place, à l'écoute."))
        elif track is not None:
            pane.set_subject("strip", atelier.track_label(track),
                             part_color(track.part))
        else:
            pane.set_subject("", tr("Aucune piste choisie"), hint=tr(
                "Un clic sur le nom d'une tranche montre ses réglages."))
        pane.set_advanced(self.advanced())
        pane.set_values(mix.strips.get(uid, mixer.Strip()), target)
        pane.set_duck_locked(self._duck_lock(track))
        for cle, tranche in self._strips.items():
            tranche.set_chosen(cle == uid)
        self._spectrum.set_chosen(uid)

    def _duck_lock(self, track) -> str:
        """Pourquoi la pompe de ``track`` ne se règle pas — ou rien. Sur le
        Deluge, la pompe suit les coups d'une batterie : sans elle, il n'y
        a rien à suivre."""
        project = self._project
        source = next((t for t in project.tracks if t.is_drums), None) \
            if project is not None else None
        if source is None:
            return tr("Ce morceau n'a pas de batterie : la pompe n'a rien à "
                      "suivre.")
        if source.kit is None:
            return tr("La batterie n'a pas encore de kit : rien ne déclenche "
                      "la pompe sur le Deluge.")
        return ""

    def _show_mix_pane(self, index: int) -> None:
        """Montre un volet de la console : 0 le spectre du mélange, 1 les
        boutons de la tranche choisie — les deux, quand elle en a la
        hauteur."""
        self._mix_pane = index
        self._spectrum.setVisible(self._mix_both or index == 0)
        self._strip_pane.setVisible(self._mix_both or index == 1)
        for rang, volet in enumerate((self._spectrum_tab, self._strip_tab)):
            volet.setChecked(rang == index)

    def _show_mix_tabs(self) -> None:
        """Les deux volets de la console ne se choisissent qu'à l'étape
        Mixer, et tant qu'elle n'a pas la hauteur de les montrer ensemble."""
        shown = self._tabs.currentIndex() == MIX and not self._mix_both
        for volet in (self._spectrum_tab, self._strip_tab):
            volet.setVisible(shown)

    def _fit_console(self) -> None:
        """La console prend la place qu'elle a. Haute, elle montre le
        spectre et la tranche choisie l'un sous l'autre ; large, elle donne
        au spectre la largeur dont les tranches n'ont pas besoin."""
        host = self._mix_host
        both = host.height() >= MIX_BOTH_OVER
        if both != self._mix_both:
            self._mix_both = both
            self._show_mix_pane(self._mix_pane)
            self._show_mix_tabs()
        spacing = host.layout().spacing()
        needed = self._mix_row.sizeHint().width() \
            + self._output_strip.width() + 2 * spacing
        self._mix_panes.setFixedWidth(max(
            StripPane.LARGEUR, min(MIX_PANE_MAX, host.width() - needed)))

    def _strip_chosen(self, uid: int) -> None:
        """Un clic sur le nom d'une tranche : sa piste devient celle du plan
        de travail, et le volet Tranche montre tous ses réglages."""
        self._select_track(uid)
        self._show_mix_pane(1)

    def _level_changed(self, advanced: bool) -> None:
        # Le volet Tranche règle lui-même ce qu'il montre : la fréquence du
        # médium et les réglages des retours ne paraissent qu'en avancé ;
        # [Sans référence], avec la référence.
        self._show_chosen_strip()
        self._show_master()
        if self._clip_editor is not None:
            self._clip_editor.set_advanced(advanced)
        # Le mode simple ne montre pas les écoutes de contrôle : il les
        # éteint.
        if self._end_checks():
            self._resend()

    # -- les gestes de la console -------------------------------------------- #

    def _mix_press(self) -> None:
        """On prend un curseur ou un bouton de la console : tout ce qu'on en
        fera jusqu'à le lâcher ne compte que pour un geste — un autre que le
        précédent."""
        self._mix_held = True
        self._last_gesture = ("", 0.0)

    def _mix_release(self) -> None:
        self._mix_held = False

    def _mix_edit(self, field: str, key, change,
                  coalesce: bool = True, recompute: bool = False) -> None:
        """Un geste de console : le point de retour — un seul pour un
        curseur qu'on tire, ou pour une suite rapide du même réglage ;
        ``coalesce`` faux : un bouton qu'on clique, chaque clic compte —, le
        réglage, puis le son. ``recompute`` : le réglage change les pistes
        elles-mêmes — un réglage de la machine —, qui se recalculent."""
        self._checkpoint(MIX_GESTURES[field], coalesce=coalesce, key=key,
                         listen=False, held=self._mix_held)
        change(self._project.mix)
        self._mix_changed(heard=field not in MIX_SILENT, recompute=recompute)

    def _mix_changed(self, heard: bool = True,
                     recompute: bool = False) -> None:
        """Le mixage du projet a changé : la console le montre ; en direct,
        le moteur le prend à sa tranche de calcul suivante, sans que rien
        ne soit recalculé — sinon la boucle se refait. ``heard`` : le son a
        changé, et la mesure du morceau avec lui. ``recompute`` : les pistes
        changent — un réglage de la machine — : une boucle qui tourne les
        recalcule en fond, sans s'arrêter, et le volet le dit."""
        # Une proposition du guide qu'on écoutait est lâchée : c'est le
        # mixage du projet qu'on règle — celle de l'assistant aussi.
        self._preview_mix = None
        self._show_candidate()
        self._show_mix()
        if self._live_playing():
            self._send_mix()
            if recompute:
                self._relisten()
                self._strip_pane.set_busy(self._looping()
                                          or self._whole_playing())
        else:
            self._relisten()
        if heard:
            self._measure_outdated(again=True)

    def _strip_set(self, uid: int, field: str, value) -> None:
        """Un réglage de la tranche de la piste ``uid`` dans le moteur : son
        niveau, sa place."""
        self._mix_edit(field, (uid, field),
                       lambda mix: setattr(mix.strip(uid), field, value))

    def _machine_set(self, uid: int, key: str, value) -> None:
        """Un réglage de la machine que la tranche de la piste ``uid`` veut
        (:class:`mixer.DelugeStrip`) — ``None`` : ce que le son porte."""
        self._mix_edit(key, (uid, "deluge", key),
                       lambda mix: setattr(mix.strip(uid).deluge, key, value),
                       recompute=True)

    def _pane_changed(self, key: str, value) -> None:
        """Un bouton du volet Tranche : la place de la piste choisie, ou un
        réglage de la machine."""
        if key == "pan":
            self._strip_set(self._uid, key, value)
        else:
            self._machine_set(self._uid, key, value)

    def _song_master_set(self, key: str, value) -> None:
        """Un bouton de « Sur le Deluge » : le master de la machine
        (:class:`mixer.DelugeMaster`). La réverbération du morceau est dans
        le calcul des pistes ; le compresseur maître, le moteur le prend en
        jouant."""
        self._mix_edit("song_" + key, ("song", key),
                       lambda mix: setattr(mix.master.deluge, key, value),
                       recompute=key in SONG_RECOMPUTE)

    def _master_gain(self, db: float) -> None:
        """Le curseur de la sortie : la marge."""
        self._mix_edit("master", "master",
                       lambda mix: setattr(mix.master, "gain", db))

    # -- les vumètres ---------------------------------------------------------- #

    def _show_meters(self) -> None:
        """Les vumètres de la console suivent ce qu'on **entend** : le
        moteur calcule en avance, et date ses mesures."""
        try:
            if getattr(self.ctx, "closed", False):
                self._meter_timer.stop()
                return
            meters = self._engine.meters(at=self.player.source_position())
            repos = (mixer.FLOOR, mixer.FLOOR)
            for uid, tranche in self._strips.items():
                tranche.set_meters(*meters.strips.get(uid, repos))
            sortie = self._output_strip
            sortie.set_meters(meters.master_peak, meters.momentary)
            sortie.set_loudness(meters.short)
            sortie.set_limiter(meters.limiter)
            self._loudness.set_live(meters.short)
            # Ce que retient chaque étage du master du fichier.
            self._reduction.set_values(meters.bands, meters.glue,
                                       meters.limiter)
            # Le même chiffre, pour la barre du haut — tant qu'il y en a un.
            self._reading = sortie.loudness_text() \
                if math.isfinite(meters.short) else ""
        except Exception as exc:     # noqa: BLE001 - un repère, rien de plus
            log.debug("vumètres non suivis : %s", exc)

    def _rest_meters(self) -> None:
        """Plus rien ne joue : les vumètres retombent, et la sortie ne dit
        plus de niveau."""
        for tranche in (*self._strips.values(), self._output_strip):
            tranche.meter.reset()
        self._output_strip.set_loudness(None)
        self._output_strip.set_limiter(0.0)
        self._loudness.set_live(None)
        self._reduction.set_values((0.0, 0.0, 0.0), 0.0, 0.0)
        self._reading = ""

    # -- les étapes --------------------------------------------------------- #

    def show_step(self, index: int) -> None:
        """Affiche la vue ``index`` du plan de travail (0 à 6) — et, dans le
        ruban, l'étape qui la contient."""
        index = max(0, min(len(STEPS) - 1, int(index)))
        if self._tabs.currentIndex() != index:
            self._tabs.setCurrentIndex(index)
        else:
            self._step_changed(index)

    def show_stage(self, stage: int) -> None:
        """Affiche l'étape ``stage`` (0 à 5) : sa vue — ou, pour Développer,
        celui de ses deux volets qu'on avait laissé."""
        stage = max(0, min(len(STAGES) - 1, int(stage)))
        vues = STAGES[stage][1]
        vue = self._stage_view.get(stage, vues[0])
        self.show_step(vue if vue in vues else vues[0])

    def current_step(self) -> int:
        """La vue affichée (:data:`STYLE`, :data:`CLIPS`…)."""
        return self._tabs.currentIndex()

    def current_stage(self) -> int:
        """L'étape affichée, de 0 (Idée) à 5 (Sortir)."""
        return stage_of(self._tabs.currentIndex())

    def _next_stage(self) -> None:
        """« Étape suivante », au pied du guide."""
        self.show_stage(self.current_stage() + 1)

    def _step_changed(self, index: int) -> None:
        index = int(index)
        stage = stage_of(index)
        self._stage_view[stage] = index
        self._ribbon.set_current(stage)
        if stage != getattr(self, "_stage_shown", IDEA):
            # Les commandes prennent la couleur de l'étape : boutons
            # principaux, sélections, cases et curseurs.
            self._stage_shown = stage
            self.setStyleSheet(accent_qss(self.color))
            self._light_up()
            # Les titres de panneau aussi : ils gardaient la couleur de
            # l'étape où la page s'était ouverte.
            for titre in self.findChildren(SectionTitle):
                titre.set_color(self.color)
        if self._project is not None:
            self._reached = max(self._reached, index)
        # Les deux volets ne paraissent qu'à l'étape Développer.
        for volet, vue in ((self._notes_tab, CLIPS), (self._sound_tab, SONS)):
            volet.setVisible(stage == DEVELOP)
            volet.setChecked(index == vue)
        self._show_mix_tabs()
        self._compose_button.setVisible(index == STYLE)
        self._whole_button.setVisible(index in (MIX, MASTER))
        # Ce qu'on entend se dit aux étapes Mixer, Masteriser et Sortir ;
        # ailleurs, sans interrupteur, on entend le fichier. Les écoutes de
        # contrôle ne valent qu'à l'étape Masteriser ; le niveau égal aussi :
        # le moteur reprend ce qu'on entend.
        shown = index in (DELUGE, MIX, MASTER)
        self._listen_bar.setVisible(shown)
        if not shown:
            self._set_listen("fichier", quiet=True)
        self._end_checks()
        self._show_listen()
        if self._project is not None:
            self._resend()
        if index == MASTER:
            # La référence d'un projet rouvert se mesure à ce moment — et
            # le niveau à pousser se calcule, si le morceau est mesuré.
            self._show_master()
            self._reach()
        elif index == MIX:
            # Le guide juge le mélange sur sa mesure : elle part en entrant.
            self._enter_mix()
        self._style_note.setVisible(index == STYLE and self._style_dirty
                                    and self._project is not None)
        # Un clic sur une case de la grille change le clip joué à l'étape
        # Structurer ; ailleurs, il ouvre le clip.
        self._matrix.set_click_mode("cycle" if index == STRUCTURE
                                    else "open")
        self._show_grid_hint()
        self._show_work_title()
        self._fill_empty_steps()
        self._update_hero()
        if index == DELUGE:
            self._fill_deluge_step()
        elif index == STYLE:
            self._fill_recent()
        # Les conseils du guide sont ceux de l'étape affichée.
        self._guide_now()

    def _show_grid_hint(self) -> None:
        """La ligne sous la grille du morceau : ce qu'un clic y fait, à
        l'étape affichée."""
        vide = self._project is None
        self._song_empty.setVisible(vide)
        self._grid_hint.setVisible(not vide and not self._compact)
        self._matrix_scroll.setVisible(not vide)
        if self._tabs.currentIndex() == STRUCTURE:
            self._grid_hint.setText(tr(
                "Un clic sur une case fait jouer à la piste le clip suivant, "
                "puis le silence ; un clic droit le choisit dans la liste. "
                "Un clic sur une section la choisit."))
        else:
            self._grid_hint.setText(tr(
                "Un clic sur une case ouvre son clip ; un clic sur le nom "
                "d'une piste la choisit. Le pad devant chaque piste et la "
                "touche M la font taire à l'écoute, S l'isole."))

    def _show_work_title(self) -> None:
        """Le titre du plan de travail : l'étape — ou, à l'étape Développer,
        la piste choisie, à sa couleur."""
        stage = self.current_stage()
        track = self._track()
        if stage == DEVELOP and track is not None:
            self._work_zone.set_title("%s · %s" % (
                tr("Plan de travail"), atelier.track_label(track)))
            self._work_zone.set_color(part_color(track.part))
        else:
            self._work_zone.set_title("%s · %s" % (
                tr("Plan de travail"), tr(stage_name(stage))))
            self._work_zone.set_color(STAGE_COLORS[stage])

    def _fill_empty_steps(self) -> None:
        """Chaque vue montre son contenu, ou ce qui lui manque."""
        for rang in range(1, self._tabs.count()):
            pile = self._tabs.widget(rang)
            if isinstance(pile, QStackedWidget):
                pile.setCurrentIndex(0 if self._project is not None else 1)

    def _update_hero(self) -> None:
        """L'écran de la barre dit quel morceau est en cours ; l'accueil
        saura où le reprendre."""
        project = self._project
        if project is None:
            self.ctx.atelier_state = None
            self._song_bar.set_summary(tr("Atelier"),
                                       tr("pas encore de morceau"))
            return
        resume = _summary(project.style.genre,
                          project.song_name if project.song_rel else "",
                          project.style.root, project.style.scale,
                          project.bars if project.sections else 0,
                          project.style.tempo())
        origine = _origin(project.style.genre,
                          project.song_name if project.song_rel else "")
        ton = theory.note_to_name(int(project.style.root),
                                  with_octave=False) + " " \
            + tr(project.style.scale)
        self._song_bar.set_song(
            origine, "%g" % project.style.tempo(), ton,
            self._duration_text(project) if project.sections else "")
        # L'accueil montre ce morceau et son ruban, et propose de le
        # reprendre à l'étape où l'on en était : le nom de l'étape reste en
        # français, traduit à l'affichage ; les lignes du ruban sont celles
        # que le guide a dites en dernier (:meth:`_guide_now`).
        etape = self.current_stage()
        self.ctx.atelier_state = {
            "summary": resume, "step": stage_name(etape), "stage": etape,
            "origin": origine, "stages": list(self._ribbon_state),
            "lang": language()}

    # -- état --------------------------------------------------------------- #

    def _refresh(self) -> None:
        if self._sounds_due and self.ctx.has_card:
            # La carte est revenue : un brouillon de la 1.1.0 y relit ses
            # sons, et la page se remet où elle en était.
            relus = self._reread_sounds(self._project)
            if relus:
                self._restore(self._project, self._view_state())
                self.say(relus)
                return
        self._fill_tracks()
        self._fill_chords()
        self._update_hero()
        # L'étape se redit — et le guide relit le morceau avec elle.
        self._step_changed(self._tabs.currentIndex())
        self._update_actions()
        self._place_guide()

    # -- le guide ----------------------------------------------------------- #

    def _memory(self):
        """La mémoire du guide, relue quand son fichier a changé de place —
        les essais déplacent le dossier de configuration."""
        chemin = guide_path()
        if self._guide_memory is None or self._guide_memory[0] != chemin:
            self._guide_memory = (chemin, guide_mod.Memory(chemin))
        return self._guide_memory[1]

    def _guide_now(self) -> None:
        """Le guide relit le morceau et dit ce qu'il en pense : ses cartes,
        l'état de chaque étape sur le ruban, le ton du rouleau.

        Quelques millisecondes pour un morceau de la carte (mesuré : 3 à
        10) : le calcul reste dans le fil de l'interface."""
        try:
            self._guide_timer.stop()
            if getattr(self.ctx, "closed", False) or not self._built \
                    or not hasattr(self, "_guide"):
                return
            project = self._project
            stage = self.current_stage()
            if project is None:
                self._bilan = None
                etat = guide_mod.analyse(atelier.Project(), stage).status
            else:
                # Les mesures font les points du mixage et du mastering ;
                # celle du morceau ne compte plus dès qu'elle est périmée —
                # ses points attendent qu'elle soit refaite.
                self._bilan = guide_mod.analyse(
                    project, stage, self._memory(),
                    measure=self._mix_measure,
                    song=None if self._measure_stale else self._song_measure,
                    reference=self._master_reference(),
                    drive=self._reach_drive)
                etat = self._bilan.status
            # Le ton que le guide entend, sur l'afficheur de la barre du
            # morceau : il peut ne pas être celui qui est réglé.
            self._song_bar.set_heard_key(
                guide_mod.key_name(self._bilan.reading.key.root,
                                   self._bilan.reading.key.scale)
                if self._bilan is not None else "")
            for rang, (ligne, fait) in enumerate(etat):
                self._ribbon.set_status(rang, ligne, fait)
            # L'accueil redit le ruban : il reçoit ses six lignes.
            self._ribbon_state = [(str(ligne), bool(fait))
                                  for ligne, fait in etat]
            accueil = getattr(self.ctx, "atelier_state", None)
            if accueil is not None:
                accueil["stages"] = list(self._ribbon_state)
            suite = ""
            if self._bilan is not None and stage + 1 < len(STAGES):
                suite = "%s — %s" % (tr(stage_name(stage + 1)),
                                     etat[stage + 1][0])
            self._guide.set_bilan(
                self._bilan,
                facts=guide_mod.facts(project, self._bilan.reading)
                if self._bilan is not None else (),
                next_text=suite, stage=stage, note=self._points_note(stage))
            if self._marked and self._finding(self._marked) is None:
                self._marked = ""
            self._guide.set_selected(self._marked)
            self._mark_clip()
            self._mark_mix()
        except Exception:               # noqa: BLE001 - le guide n'est pas vital
            log.exception("le guide n'a pas pu lire le morceau")

    def _finding(self, ident: str):
        """Le constat ``ident`` du bilan en cours, ou ``None``."""
        if self._bilan is None:
            return None
        return next((f for f in self._bilan.findings if f.ident == ident),
                    None)

    def _advice(self, ident: str):
        """Le conseil ``ident`` du bilan en cours, ou ``None``."""
        if self._bilan is None:
            return None
        return next((a for a in self._bilan.advice if a.ident == ident),
                    None)

    def _listen_fix(self, ident: str, key: str) -> None:
        """Fait entendre un constat — tel quel, ou avec une de ses
        corrections posée sur une **copie** du projet : rien ne change."""
        finding = self._finding(ident)
        if finding is None or self._project is None:
            return
        if finding.stage >= MIXING:
            self._listen_mix_fix(finding, key)
            return
        index, first, bars = guide_mod.listen_span(self._project, finding)
        if index < 0:
            self.say(tr("Rien à faire entendre : aucune section ne joue ce "
                        "passage."))
            return
        projet = guide_mod.preview(self._project, finding, key) if key \
            else self._project
        parts, drums, count = atelier.section_parts(
            projet, index, max_bars=max(1, bars), only=self._only(),
            first=first)
        if not self._heard_in(parts):
            self.say(tr("Rien à faire entendre : les pistes de ce passage "
                        "sont muettes."))
            return
        self._render(parts, drums, tr("Rendu du passage"), bars=count,
                     project=projet, audible=self._audible)
        ou = tr("mesures %d à %d de « %s »") % (
            first + 1, first + count,
            tr(self._project.sections[index].name))
        if key:
            libelle = next((fix.label for fix in finding.fixes
                            if fix.key == key), key)
            self.say(tr("Avec « %s » : %s — sur une copie, rien n'est "
                        "changé.") % (libelle, ou)
                     + self._loop_hint(self._loop_on))
        else:
            self.say(tr("Tel quel : %s.") % ou
                     + self._loop_hint(self._loop_on))

    def _listen_mix_fix(self, finding, key: str) -> None:
        """Fait entendre une proposition de mixage ou de mastering — ou le
        mixage du morceau, « Tel quel ». Pendant l'écoute en direct, le
        moteur prend ses réglages sans rien recalculer, et la boucle
        continue : on compare d'un clic. Sinon la section la plus pleine —
        celle que le guide a mesurée — se joue avec eux. Le projet ne
        change pas."""
        project = self._project
        twin = guide_mod.preview(project, finding, key) if key else None
        # Une proposition qui règle la machine change les pistes elles-mêmes
        # (chantier 4) : le moteur seul ne la ferait pas entendre. Sa copie
        # reprend du cache du projet ce qui n'a pas changé — ses voix — et
        # range le reste à part : « Tel quel » et « Avec… » se rendent une
        # fois, puis basculent.
        machine = twin is not None and _machine_differs(project.mix, twin.mix)
        rendered = machine or self._preview_rendered
        self._preview_rendered = machine
        if self._live_playing() and not rendered:
            self._set_preview(twin.mix if twin is not None else None)
            self._send_mix()
        else:
            index = atelier.fullest_section(project)
            if index < 0:
                self.say(tr("Rien à faire entendre : le morceau n'a pas "
                            "encore de section."))
                return
            parts, drums, bars = atelier.section_parts(project, index,
                                                       only=self._only())
            if not self._heard_in(parts):
                self.say(tr("Rien à faire entendre : les pistes de cette "
                            "section sont muettes."))
                return
            self._render(parts, drums, tr("Rendu du passage"),
                         heard=("section", int(index), bars * 16), bars=bars,
                         project=twin, audible=self._audible,
                         # En direct, la boucle qui tourne prend les pistes
                         # de la copie sans s'arrêter.
                         seamless=self._live_playing() and self._looping(),
                         cache=atelier.CacheView(self._render_cache,
                                                 "jumeau")
                         if machine else None)
            # En direct, c'est par là que le moteur la recevra.
            self._set_preview(twin.mix if twin is not None else None)
        if key:
            libelle = next((fix.label for fix in finding.fixes
                            if fix.key == key), key)
            self.say(tr("Avec « %s » — sur une copie, rien n'est changé.")
                     % libelle)
        else:
            self.say(tr("Tel quel : le mixage du morceau."))

    def _listen_advice(self, ident: str, key: str) -> None:
        """Fait entendre une proposition du guide, posée sur une copie du
        projet : une partie qui manque avec le reste du morceau, une
        structure par son entrée."""
        advice = self._advice(ident)
        if advice is None or self._project is None:
            return
        try:
            projet = guide_mod.preview(self._project, advice, key)
        except ValueError:
            return
        # Ce qui change s'entend là où le morceau est le plus plein ; une
        # structure, par sa première section.
        index = 0 if advice.stage == STRUCTURING \
            else atelier.fullest_section(projet)
        if not 0 <= index < len(projet.sections):
            self.say(tr("Rien à faire entendre : le morceau n'a pas encore "
                        "de section."))
            return
        parts, drums, count = atelier.section_parts(projet, index,
                                                    only=self._only())
        if not self._heard_in(parts):
            self.say(tr("Rien à faire entendre : cette section ne joue "
                        "aucun clip."))
            return
        self._render(parts, drums, tr("Rendu de la proposition"), bars=count,
                     project=projet, audible=self._audible)
        libelle = next((o.label for o in advice.options if o.key == key),
                       key)
        self.say(plural(count,
                        N_("« %s » : « %s », %d mesure — sur une copie, "
                           "rien n'est changé."),
                        N_("« %s » : « %s », %d mesures — sur une copie, "
                           "rien n'est changé.")) % (
            libelle, tr(projet.sections[index].name), count)
            + self._loop_hint(self._loop_on))

    def _apply_fix(self, ident: str, key: str) -> None:
        """Garde une correction d'un constat, ou une proposition d'un
        conseil : un geste comme un autre, que [Défaire] rend."""
        item = self._finding(ident) or self._advice(ident)
        if item is None or self._project is None:
            return
        constat = isinstance(item, guide_mod.Finding)
        choix = next((c for c in (item.fixes if constat else item.options)
                      if c.key == key), None)
        if choix is None:
            return
        if constat and item.stage >= MIXING:
            self._apply_mix_fix(item, choix)
            return
        self._checkpoint(N_("correction du guide") if constat
                         else N_("proposition du guide"))
        avant = {t.uid for t in self._project.tracks}
        try:
            guide_mod.apply(self._project, item, key)
        except Exception as exc:        # noqa: BLE001 - rien n'est gardé
            log.warning("correction du guide non appliquée : %s", exc)
            self._drop_checkpoint()
            self.say(tr("Le guide n'a pas pu l'appliquer : %s.") % exc)
            return
        neuves = [t for t in self._project.tracks if t.uid not in avant]
        if neuves:
            # Une partie proposée : c'est elle qu'on regarde ensuite.
            self._uid, self._clip_key = neuves[0].uid, None
            self._forget_variants()
        if self._section >= len(self._project.sections):
            self._section = 0
        self._stop()
        # La gamme a pu être réglée : l'étape Idée suit le morceau.
        self._show_style(self._project)
        self._refresh()
        self.say(tr("Gardé : %s. [Défaire] le rend.") % choix.label)

    def _apply_mix_fix(self, finding, choix) -> None:
        """Garde une proposition de mixage ou de mastering : des réglages de
        la console, posés d'un geste que [Défaire] rend. L'écoute ne
        s'arrête pas — mixer, c'est comparer — : en direct, le moteur les
        prend à sa tranche de calcul suivante."""
        self._checkpoint(MIX_GESTURES["guide"], listen=False)
        try:
            guide_mod.apply(self._project, finding, choix.key)
        except Exception as exc:        # noqa: BLE001 - rien n'est gardé
            log.warning("proposition de mixage non appliquée : %s", exc)
            self._drop_checkpoint()
            self.say(tr("Le guide n'a pas pu l'appliquer : %s.") % exc)
            return
        mixing = finding.stage == MIXING
        if mixing:
            # Le constat réglé ne reste pas sous les yeux le temps de la
            # mesure : les points attendent — et elle repart aussitôt.
            self._mix_measure = None
        self._mix_changed()
        if mixing:
            self._measure_mix()
        self._guide_now()
        self.say(tr("Gardé : %s. [Défaire] le rend.") % choix.label)

    def _accept_finding(self, ident: str) -> None:
        """« C'est voulu » : le constat ne reviendra pas dans ce morceau, et
        le guide s'en souvient pour les suivants."""
        finding = self._finding(ident)
        if finding is None or self._project is None:
            return
        # Rien ne s'entend autrement : ni boucle à refaire, ni mesure
        # périmée.
        self._checkpoint(N_("c'est voulu"), listen=False)
        guide_mod.accept(self._project, finding, self._memory())
        if self._preview_mix is not None:
            # Une proposition de mixage qu'on écoutait s'en va avec son
            # constat : c'est le mixage du projet qui joue.
            self._set_preview(None)
            if self._live_playing():
                self._send_mix()
        if self._marked == ident:
            self._marked = ""
        self._guide_now()
        if finding.verdict == guide_mod.MEANT:
            self.say(tr("Rangé : le guide n'en parlera plus dans ce "
                        "morceau."))
        else:
            self.say(tr("C'est voulu : le guide n'en parlera plus dans ce "
                        "morceau, et s'en souviendra pour les suivants."))

    def _show_finding(self, ident: str) -> None:
        """Le constat choisi dans le panneau : sa piste et son clip
        s'ouvrent au volet Notes, ses notes se cerclent, l'autre piste en
        cause paraît en fantôme. ``""`` : plus rien n'est désigné."""
        finding = self._finding(ident) if ident else None
        self._marked = finding.ident if finding is not None else ""
        project = self._project
        self._mark_mix()
        if finding is None or project is None:
            self._mark_clip()
            return
        if finding.stage >= MIXING:
            # Un constat du mixage : sa piste devient celle de la console,
            # et le spectre se montre quand il a une bande à désigner.
            if finding.uid is not None \
                    and project.track(finding.uid) is not None:
                self._select_track(finding.uid)
            if finding.data.get("band") \
                    and self._tabs.currentIndex() == MIX:
                self._show_mix_pane(0)
            self._mark_clip()
            return
        track = project.track(finding.uid) if finding.uid is not None \
            else None
        if track is not None and track.clip(finding.clip) is not None:
            self._uid, self._clip_key = track.uid, finding.clip
            self._forget_variants()
            self._show_track()
            if self.current_step() != CLIPS:
                self.show_step(CLIPS)
        elif finding.kind == "structure":
            index = int(finding.data.get("section", 0))
            if 0 <= index < len(project.sections):
                self._section = index
                self._matrix.set_current(index)
                self._show_section()
            self.show_stage(STRUCTURING)
        self._mark_clip()

    def _partner_clip(self, track, clip, other):
        """Le clip que ``other`` joue en même temps que ``clip`` : dans la
        première section où les deux sonnent ; à défaut, son premier."""
        if other is None or not other.clips:
            return None
        for section in self._project.sections:
            if section.cells.get(track.uid) == clip.key:
                partenaire = other.clip(section.cells.get(other.uid) or "")
                if partenaire is not None:
                    return partenaire
        return other.clips[0]

    def _mark_clip(self) -> None:
        """Le rouleau suit le guide : la tonique du ton **entendu**, et —
        quand le clip affiché est celui du constat choisi — ses notes
        cerclées, l'autre piste en fantôme. Celui de l'éditeur de clip
        aussi."""
        for vue in self._clip_views():
            self._mark_view(vue)

    def _mark_view(self, vue) -> None:
        project = self._project
        if project is None:
            vue.set_key(None)
            vue.set_marks([])
            vue.set_ghost(None)
            return
        if self._bilan is not None:
            ton = self._bilan.reading.key
            vue.set_key(ton.root, ton.scale)
        else:
            vue.set_key(project.style.root, project.style.scale)
        track, clip = self._track(), self._clip()
        finding = self._finding(self._marked) if self._marked else None
        if finding is None or track is None or clip is None \
                or (finding.uid, finding.clip) != (track.uid, clip.key):
            vue.set_marks([])
            vue.set_ghost(None)
            return
        vue.set_marks(finding.notes, finding.title)
        autre = project.track(finding.other) if finding.other is not None \
            else None
        fantome = self._partner_clip(track, clip, autre)
        if fantome is not None and fantome.events:
            vue.set_ghost(fantome.events, part_color(autre.part),
                          fantome.steps)
        else:
            vue.set_ghost(None)

    # -- le guide, posé sur sa place ---------------------------------------- #

    def _place_guide(self) -> None:
        """Pose le guide sur la place que la disposition lui garde.

        Fenêtre large : il la prend toute — ouvert, il pousse le plan de
        travail. Fenêtre étroite : la place n'a que la largeur de sa
        languette, et le guide ouvert passe **par-dessus** le plan de
        travail, calé à droite."""
        if not self._built or getattr(self, "_placing", False) \
                or not hasattr(self, "_guide"):
            return
        self._placing = True
        try:
            etroite = self.content().width() < GUIDE_FLOATS_UNDER
            if etroite != self._guide_floats:
                self._guide_floats = etroite
                self._guide.blockSignals(True)
                self._guide.set_collapsed(not self._guide_open[etroite])
                self._guide.blockSignals(False)
            # Une fenêtre basse serre la zone du morceau : rangées plus
            # fines, pas de ligne d'aide — l'infobulle de la grille la dit.
            compact = self.content().height() < COMPACT_UNDER
            if compact != self._compact:
                self._compact = compact
                self._matrix.set_compact(compact)
                self._work_zone.setMinimumHeight(220 if compact else 240)
                self._show_grid_hint()
                # Les tranches de la console se serrent aussi : leurs deux
                # boutons s'effacent, le volet Tranche les garde.
                for tranche in self._strips.values():
                    tranche.set_compact(compact)
            self._fit_grid()
            large = self._guide.maximumWidth()
            place = GuidePanel.TAB_WIDTH if etroite else large
            if self._guide_slot.maximumWidth() != place:
                self._guide_slot.setFixedWidth(place)
                self.content().layout().activate()
            cadre = self._guide_slot.geometry()
            haut = self._guide_slot.mapTo(self.content(),
                                          self._guide_slot.rect().topLeft())
            self._guide.setGeometry(haut.x() + cadre.width() - large,
                                    haut.y(), large, cadre.height())
            # Né hors de toute disposition, il ne paraît que si on le
            # montre.
            self._guide.show()
            self._guide.raise_()
        finally:
            self._placing = False

    def eventFilter(self, objet, evenement) -> bool:  # noqa: N802 - API Qt
        # La place du guide a bougé — la disposition vient de s'établir,
        # une zone a changé de taille : il la suit.
        if objet is getattr(self, "_guide_slot", None) \
                and evenement.type() in (QEvent.Type.Move,
                                         QEvent.Type.Resize):
            try:
                self._place_guide()
            except Exception as exc:    # noqa: BLE001 - une mise en place
                log.debug("guide non placé : %s", exc)
        if objet is getattr(self, "_mix_host", None) \
                and evenement.type() == QEvent.Type.Resize:
            try:
                self._fit_console()
            except Exception as exc:    # noqa: BLE001 - une mise en place
                log.debug("console non ajustée : %s", exc)
        return super().eventFilter(objet, evenement)

    def _guide_folded(self, collapsed: bool) -> None:
        """Le guide s'est replié, ou rouvert : on s'en souvient pour cette
        largeur de fenêtre, et on lui rend sa place."""
        if self._guide_floats is not None:
            self._guide_open[self._guide_floats] = not collapsed
        self._place_guide()

    def _fit_grid(self) -> None:
        """La grille du morceau prend sa hauteur, pas davantage : le reste
        va au plan de travail. Elle défile au-delà de cinq rangées dans une
        fenêtre basse."""
        hauteur = self._matrix.sizeHint().height() + 4
        rangees = 2 if self._compact else 3
        self._matrix_scroll.setMaximumHeight(hauteur)
        self._matrix_scroll.setMinimumHeight(min(
            hauteur, self._matrix.HEAD_H + rangees * self._matrix.ROW_H + 12))

    def resizeEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().resizeEvent(event)
        try:
            self._place_guide()
        except Exception as exc:        # noqa: BLE001 - une mise en place
            log.debug("guide non placé : %s", exc)

    def _track(self):
        if self._project is None or self._uid is None:
            return None
        return self._project.track(self._uid)

    def _clip(self):
        track = self._track()
        if track is None or self._clip_key is None:
            return None
        return track.clip(self._clip_key)

    def _update_actions(self) -> None:
        project = self._project
        track = self._track()
        clip = self._clip()
        has = project is not None
        self._write_button.setEnabled(has and bool(project.sections))
        self._listen_song_button.setEnabled(has and bool(project.sections))
        self._midi_button.setEnabled(has and bool(project.sections))
        self._export_button.setEnabled(has and bool(project.sections)
                                       and not self._exporting)
        for widget in (self._whole_button, self._measure_button):
            widget.setEnabled(has and bool(project.sections))
        for widget in (self._add_track_button, self._new_kind,
                       self._new_part, self._add_section_button,
                       self._structure_button):
            widget.setEnabled(has)
        self._remove_track_button.setEnabled(track is not None)
        synth = track is not None and track.kind == "synth"
        self._listen_sound_button.setEnabled(
            track is not None and (track.kind != "kit" or bool(track.clips)))
        self._other_sound_button.setEnabled(
            track is not None and track.kind in ("synth", "kit"))
        self._card_sound_button.setEnabled(
            track is not None and track.kind in ("synth", "kit"))
        self._edit_sound_button.setEnabled(
            synth and track.preset is not None and track.existing is None)
        self._variants_button.setEnabled(synth and track.options is not None)
        self._adopt_button.setEnabled(bool(self._variants)
                                      and self._variant_list.currentRow() >= 0)
        drums = track is not None and track.is_drums
        self._kit_card.setVisible(drums)
        self._variants_card.setVisible(not drums)
        kit = getattr(track, "kit", None) if drums else None
        row_chosen = (kit is not None and bool(getattr(kit, "rows", None))
                      and 0 <= self._kit_rows.currentRow() < len(kit.rows))
        self._listen_row_button.setEnabled(row_chosen)
        self._kit_row_button.setEnabled(
            row_chosen and self.ctx.has_card and track.existing is None)
        self._pick_row_button.setEnabled(self._kit_row_button.isEnabled())
        external = track is not None and track.kind in ("midi", "cv")
        self._channel.setVisible(external)
        # Celui d'une piste du morceau d'origine lui appartient, comme son
        # volume : l'atelier ne saurait pas l'y récrire.
        self._channel.setEnabled(external and track.existing is None)
        self._channel_label.setVisible(external)
        self._show_volume(track)
        self._show_listening()
        for widget in (self._listen_clip_button, self._live_button,
                       self._vary_button, self._delete_clip_button,
                       self._clip_midi_button, self._copy_clip_button):
            widget.setEnabled(clip is not None)
        self._context_button.setEnabled(clip is not None
                                        and bool(has and project.sections))
        for widget in (self._new_clip_button, self._empty_clip_button,
                       self._clip_bars):
            widget.setEnabled(track is not None)
        self._expand_button.setEnabled(has)
        # Un clip venu du Deluge se retouche comme un autre : la sortie est
        # toujours un fichier neuf (``atelier.writing_mode``).
        own = clip is not None
        self._double_clip_button.setEnabled(
            own and int(clip.bars) * 2 <= atelier.MAX_BARS)
        new_drum = drums and own
        self._drum_tools.setVisible(drums)
        for widget in (self._groove_button, self._euclid_button):
            widget.setEnabled(new_drum)
        self._pitch_tools.setVisible(track is not None and not drums)
        for widget in (self._octave_down_button, self._octave_up_button):
            widget.setEnabled(own and not drums and bool(clip.events))
        feels = atelier.feels_for(track.part) if track is not None \
            and not drums and track.existing is None else ()
        self._feel_tools.setVisible(bool(feels))
        curved = track is not None and track.kind == "synth" \
            and clip is not None
        self._auto_tools.setVisible(curved)
        self._auto_apply_button.setEnabled(curved and own)
        self._auto_clear_button.setEnabled(
            curved and own and bool(clip.automation.get(
                self._auto_param.currentData() or "")))
        sections = project.sections if has else []
        current = 0 <= self._section < len(sections)
        for widget in (self._section_name, self._section_bars,
                       self._listen_section_button,
                       self._remove_section_button, self._left_button,
                       self._right_button, self._copy_section_button):
            widget.setEnabled(current)
        self._rise_button.setEnabled(current and any(
            t.kind == "synth" and sections[self._section].cells.get(t.uid)
            for t in project.tracks))
        self._compose_button.setText(
            tr("Recomposer le morceau") if has and not project.song_rel
            else tr("Composer le morceau"))
        self._show_work_title()
        self._update_undo_buttons()
        self._fill_history()
        if self._tabs.currentIndex() == DELUGE:
            # L'annonce de l'écriture suit le geste : une note retouchée,
            # une section de plus, et ce n'est plus la même.
            self._fill_deluge_step()

    # -- défaire, refaire -------------------------------------------------- #

    def _view_state(self) -> tuple:
        return (self._uid, self._clip_key, self._section,
                self._tabs.currentIndex(), self._song_name.text())

    def _checkpoint(self, gesture: str, coalesce: bool = False,
                    edit: bool = True, key=None, listen: bool = True,
                    held: bool = False) -> None:
        """Garde le projet tel qu'il est, juste avant un geste qui le change.

        ``coalesce`` : une suite rapide du même geste — le tempo qu'on fait
        défiler, un nom qu'on tape — ne compte qu'une fois. ``edit`` : le
        geste retouche le morceau en cours ; faux quand il le remplace
        (composer, ouvrir), ce qui ne fait pas de lui un morceau travaillé.
        ``key`` : ce que le geste règle — deux curseurs de la console sont
        deux gestes, même coup sur coup. ``held`` : la souris tient encore
        ce qu'elle règle, et le geste dure tant qu'elle ne l'a pas lâché.

        Tout geste qui retouche le morceau passe par ici : c'est donc ici
        qu'une boucle en cours apprend qu'elle doit se refaire
        (:meth:`_relisten`, un instant après le geste) — sauf si ``listen``
        est faux : un réglage de la console, que le moteur prend en direct
        (:meth:`_mix_changed`).
        """
        if edit and listen:
            self._relisten()
            self._measure_outdated()
        now = time.monotonic()
        ident = gesture if key is None else (gesture, key)
        if coalesce and self._last_gesture[0] == ident \
                and (held or now - self._last_gesture[1] < 1.5):
            self._last_gesture = (ident, now)
            self._draft_timer.start()
            if edit:
                self._guide_timer.start()
            return
        projet = atelier.clone_project(self._project) \
            if self._project is not None else None
        self._undo_stack.append((gesture, projet, self._view_state()))
        del self._undo_stack[:-UNDO_LIMIT]
        self._redo_stack.clear()
        self._last_gesture = (ident, now)
        if edit and self._project is not None:
            # Après l'instantané : défaire rend aussi le compte d'avant.
            self._project.edits = int(self._project.edits) + 1
        # Le geste suit, dans le même gestionnaire : le brouillon partira
        # après lui — et le guide relira le morceau.
        self._draft_timer.start()
        if edit:
            self._guide_timer.start()
        self._update_undo_buttons()

    def _undo(self) -> None:
        if not self._undo_stack:
            self.say(tr("Rien à défaire."))
            return
        geste, projet, vue = self._undo_stack.pop()
        self._redo_stack.append((geste, atelier.clone_project(self._project)
                                 if self._project is not None else None,
                                 self._view_state()))
        self._restore(projet, vue, mixing=geste in MIX_GESTURES.values())
        self.say(tr("Défait : %s.") % tr(geste))

    def _redo(self) -> None:
        if not self._redo_stack:
            self.say(tr("Rien à refaire."))
            return
        geste, projet, vue = self._redo_stack.pop()
        self._undo_stack.append((geste, atelier.clone_project(self._project)
                                 if self._project is not None else None,
                                 self._view_state()))
        self._restore(projet, vue, mixing=geste in MIX_GESTURES.values())
        self.say(tr("Refait : %s.") % tr(geste))

    def _restore(self, project, view: tuple, mixing: bool = False) -> None:
        """Remet un projet gardé, et la vue d'alors. ``mixing`` : le geste
        rendu est un réglage de console — les pistes sont les mêmes, et
        l'écoute continue : mixer, c'est comparer."""
        uid, key, section, step, name = view
        other = project is not None and self._project is not None \
            and project.ident != self._project.ident
        if project is not None and self._project is not None and not other:
            # Ce qui est écrit — sur la carte, ou en fichier audio — ne se
            # défait pas.
            project.written = dict(self._project.written)
            project.exported = self._project.exported
        if not mixing:
            self._stop()
        self._last_gesture = ("", 0.0)
        # Un état gardé avant que la carte ait rendu ses sons au brouillon.
        self._reread_sounds(project)
        if other:
            # Un autre morceau que celui qu'on quitte : rien de celui-ci ne
            # le suit — ni sourdine, ni proposition, ni nom.
            self._set_project(project)
            self._song_name.setText(name)
        self._project = project
        if project is None or project.track(uid) is None:
            uid = project.tracks[0].uid if project and project.tracks \
                else None
            key = None
        self._uid, self._clip_key = uid, key
        self._section = int(section or 0)
        self._forget_variants()
        if project is not None:
            # Le style affiché redevient celui du morceau rendu : défaire un
            # tempo laissait le compteur sur la valeur défaite.
            self._show_style(project)
        self._refresh()
        self.show_step(step if project is not None else STYLE)
        self._draft_timer.start()
        if mixing:
            self._mix_changed()
        else:
            self._measure_outdated()

    def _update_undo_buttons(self) -> None:
        """Chaque bouton dit quel geste il défait ou refait."""
        self._undo_button.setEnabled(bool(self._undo_stack))
        self._undo_button.setToolTip(
            tr("Défait le dernier geste : %s  (Ctrl+Z)")
            % tr(self._undo_stack[-1][0]) if self._undo_stack
            else tr("Aucun geste à défaire"))
        self._redo_button.setEnabled(bool(self._redo_stack))
        self._redo_button.setToolTip(
            tr("Refait le geste défait : %s  (Ctrl+Y)")
            % tr(self._redo_stack[-1][0]) if self._redo_stack
            else tr("Aucun geste à refaire"))
        if self._clip_editor is not None:
            for ici, la_bas in (
                    (self._undo_button, self._clip_editor.undo_button),
                    (self._redo_button, self._clip_editor.redo_button)):
                la_bas.setEnabled(ici.isEnabled())
                la_bas.setToolTip(ici.toolTip())

    # -- ce qu'on entend : muet, solo, volume ------------------------------- #

    def _audible(self):
        """Les pistes qui sonnent à l'écoute — ``None`` : toutes."""
        project = self._project
        if project is None:
            return None
        known = {t.uid for t in project.tracks}
        self._muted &= known
        if self._solo is not None and self._solo not in known:
            self._solo = None
        if self._solo is not None:
            return {self._solo}
        if self._muted:
            return known - self._muted
        return None

    def _toggle_mute(self, uid) -> None:
        """Fait taire une piste à l'écoute, ou la rend."""
        track = self._project.track(uid) if self._project and uid is not None \
            else None
        if track is None:
            self._show_listening()
            return
        if self._solo is not None:
            # Sous un solo, tous les autres pads sont éteints : en toucher
            # un ne peut vouloir dire que « rends-moi les pistes ».
            self._solo = None
            self.say(tr("Solo levé : les pistes reviennent dans l'écoute."))
        else:
            if uid in self._muted:
                self._muted.discard(uid)
                self.say(tr("%s : de nouveau dans l'écoute.")
                         % atelier.track_label(track))
            else:
                self._muted.add(uid)
                self.say(tr("%s : muette à l'écoute de l'ordinateur — le "
                            "morceau écrit la garde.")
                         % atelier.track_label(track))
            # Une piste muette n'est pas dans le morceau mesuré — le solo,
            # lui, n'est que pour l'oreille.
            self._measure_outdated(again=True)
        self._show_listening()
        self._listening_changed()

    def _toggle_solo(self, uid) -> None:
        """N'écoute qu'une piste, ou rend les autres."""
        track = self._project.track(uid) if self._project and uid is not None \
            else None
        if track is None:
            self._show_listening()
            return
        if self._solo == uid:
            self._solo = None
            self.say(tr("Solo levé : les pistes reviennent dans l'écoute."))
        else:
            self._solo = uid
            self.say(tr("%s : seule à l'écoute de l'ordinateur.")
                     % atelier.track_label(track))
        self._show_listening()
        self._listening_changed()

    def _listening_changed(self) -> None:
        """Une piste coupée ou isolée pendant l'écoute : en direct, le
        moteur la fait taire ou la rend aussitôt, sans rien recalculer ;
        sinon la boucle se refait."""
        if self._live_playing():
            self._send_mix()
        else:
            self._relisten()

    def _with_track(self, uid: int):
        """Ce qui s'entend, la piste ``uid`` comprise : un clip qu'on
        écoute sonne toujours, même si sa piste est muette."""
        heard = self._audible()
        return None if heard is None else heard | {uid}

    def _heard_in(self, parts) -> bool:
        """Quelque chose de ``parts`` s'entend-il, muettes et solo
        comptés ?"""
        playing = atelier.sounding_tracks(parts)
        heard = self._audible()
        return bool(playing if heard is None else playing & heard)

    def _show_listening(self) -> None:
        """Les pads d'écoute et les touches M et S — celles de la grille du
        morceau, celles des tranches de mixage — disent ce qui s'entend."""
        self._audible()
        self._matrix.set_listening(self._muted, self._solo)
        for uid, tranche in self._strips.items():
            tranche.set_listening(muted=uid in self._muted,
                                  solo=self._solo == uid)

    def _show_volume(self, track) -> None:
        """Le curseur de volume suit la piste choisie."""
        level = atelier.track_volume(track) if track is not None else None
        self._volume_host.setVisible(level is not None)
        if level is None:
            return
        self._volume.blockSignals(True)
        self._volume.setValue(int(level))
        self._volume.blockSignals(False)
        self._volume.setEnabled(track.existing is None)
        self._volume_text.setText("%d · %s" % (
            level, atelier.describe_volume(track)))

    def _volume_changed(self) -> None:
        """Le volume de la piste : celui du son d'un synthé, celui du kit
        d'une batterie."""
        track = self._track()
        if track is None or atelier.track_volume(track) is None:
            return
        value = int(self._volume.value())
        if value != atelier.track_volume(track):
            self._checkpoint(N_("volume de la piste"), coalesce=True)
            atelier.set_track_volume(self._project, track.uid, value)
        self._volume_text.setText("%d · %s" % (
            atelier.track_volume(track), atelier.describe_volume(track)))

    # -- les sons essayés ---------------------------------------------------- #

    @staticmethod
    def _sound_name(track) -> str:
        """De quoi reconnaître un son dans la liste : le nom d'un preset, les
        premiers sons d'un kit (ils s'appellent tous « ATELIER »)."""
        if track.kind == "kit" and track.kit is not None:
            sons = [Path(r.file_name).stem for r in track.kit.rows[:3]
                    if getattr(r, "file_name", "")]
            return " · ".join(sons) or track.kit.name
        preset = track.preset
        return getattr(preset, "name", "") or tr("son sans nom")

    def _remember_sound(self, track) -> None:
        """Le son actuel de la piste rejoint ses sons essayés, juste avant
        d'être remplacé."""
        if track is None or track.kind not in ("synth", "kit"):
            return
        son = ((track.kind, track.kit, None, False) if track.kind == "kit"
               else (track.kind, track.preset, track.options, track.edited))
        if son[1] is None:
            return
        pile = self._sound_history.setdefault(track.uid, [])
        pile.append((self._sound_name(track), son))
        del pile[:-HISTORY_LIMIT]

    def _fill_history(self) -> None:
        track = self._track()
        pile = self._sound_history.get(track.uid, []) if track else []
        self._history_box.blockSignals(True)
        self._history_box.clear()
        for rang, (nom, _son) in enumerate(reversed(pile), 1):
            self._history_box.addItem("%d. %s" % (rang, nom))
        self._history_box.blockSignals(False)
        self._history_host.setVisible(bool(pile))
        self._history_button.setEnabled(bool(pile)
                                        and track.existing is None)

    def _resume_sound(self) -> None:
        """Rend à la piste un des sons qu'elle a eus."""
        track = self._track()
        pile = self._sound_history.get(track.uid, []) if track else []
        rang = self._history_box.currentIndex()
        if not pile or not 0 <= rang < len(pile):
            return
        nom, (kind, son, options, edited) = pile[len(pile) - 1 - rang]
        self._checkpoint(N_("son repris"))
        self._remember_sound(track)
        pile.remove((nom, (kind, son, options, edited)))
        if kind == "kit":
            track.kit = copy.deepcopy(son)
            self._kit_tried = {}
        else:
            track.preset, track.options = copy.deepcopy(son), options
            track.edited = edited
            self._forget_variants()
        atelier.keep_level(track)
        self._fill_tracks()
        self.say(tr("La piste reprend le son « %s ».") % nom)

    # -- le brouillon -------------------------------------------------------- #

    def save_draft(self) -> None:
        """Écrit le morceau en cours, pour le reprendre au prochain lancement.

        Sans cela, fermer l'application — ou changer de langue, qui la
        relance — perdait sans un mot un morceau composé mais pas écrit.
        """
        self._draft_timer.stop()
        if getattr(self.ctx, "closed", False):
            return
        data, fiche = draft_paths()
        project = self._project
        try:
            if project is None:
                for chemin in (data, fiche):
                    chemin.unlink(missing_ok=True)
                return
            meta = self._draft_meta(project)
            meta["saved"] = time.time()
            data.parent.mkdir(parents=True, exist_ok=True)
            for chemin, octets in (
                    (data, atelier.dump_draft(project, meta)),
                    (fiche, json.dumps(meta, ensure_ascii=False,
                                       indent=1).encode("utf-8"))):
                provisoire = chemin.with_name(chemin.name + ".tmp")
                provisoire.write_bytes(octets)
                os.replace(provisoire, chemin)
        except Exception:  # noqa: BLE001 - un brouillon raté ne bloque rien
            log.exception("brouillon de l'atelier non enregistré")

    def _load_draft(self) -> None:
        """Reprend le morceau laissé à la dernière séance."""
        if self._project is not None:
            return
        data, fiche = draft_paths()
        if not data.is_file():
            return
        try:
            project, meta = atelier.load_draft(data.read_bytes())
        except (OSError, ValueError) as exc:
            log.warning("brouillon de l'atelier illisible (%s) : mis de "
                        "côté", exc)
            try:
                os.replace(data, data.with_name(data.name + ".illisible"))
                fiche.unlink(missing_ok=True)
            except OSError:
                pass
            return
        self._reached = int(meta.get("reached", CLIPS))
        relus = self._reread_sounds(project)
        self._set_project(project)
        if meta.get("name_field"):
            self._song_name.setText(str(meta["name_field"]))
        # La fiche porte le nom de la vue — celui d'une étape d'avant la
        # refonte, pour un brouillon rangé alors : « Clips » mène au volet
        # Notes de l'étape Développer.
        noms = list(STEPS)
        etape = meta.get("step", "")
        self.show_step(noms.index(etape) if etape in noms else CLIPS)
        message = tr("Morceau repris de votre dernière séance : %s.") \
            % _summary(project.style.genre,
                       project.song_name if project.song_rel else "",
                       project.style.root, project.style.scale,
                       project.bars, project.style.tempo())
        if relus:
            message += " " + relus
        # Une console d'avant le chantier 4, convertie : dit une fois.
        if meta.get("converted"):
            message += " " + str(meta["converted"])
        self.say(message)

    def _reread_sounds(self, project) -> str:
        """Relit dans leur morceau les sons d'un brouillon de la 1.1.0, qui
        ne les gardait pas, et rend ce qu'il faut en dire — rien quand il n'y
        avait rien à relire. Sans carte, ce sera à son retour
        (:meth:`_refresh`) ; avec elle, une fois suffit."""
        self._sounds_due = not self.ctx.has_card
        if self._sounds_due or project is None \
                or not atelier.restore_song_sounds(project, self.sd):
            return ""
        return tr("Ses sons ont été relus dans le morceau.")

    def _draft_meta(self, project) -> dict:
        """La fiche d'un morceau gardé sur l'ordinateur : de quoi le nommer
        et le résumer sans le rouvrir, et le reprendre à la même étape."""
        return {"name": self._song_name.text().strip()
                or self._default_name(project),
                "genre": project.style.genre,
                "song_name": project.song_name if project.song_rel else "",
                "root": int(project.style.root),
                "scale": project.style.scale,
                "bars": int(project.bars if project.sections else 0),
                "tempo": float(project.style.tempo()),
                "step": STEPS[max(0, self._tabs.currentIndex())],
                "name_field": self._song_name.text(),
                "reached": int(self._reached),
                # Ce que le ruban dit des six étapes, et dans quelle
                # langue : l'accueil le montre au prochain lancement.
                "stages": [[ligne, fait]
                           for ligne, fait in self._ribbon_state],
                "lang": language()}

    # -- les brouillons : les morceaux gardés sur l'ordinateur --------------- #

    def _shelve(self) -> bool:
        """Range le morceau en cours parmi les brouillons, tel qu'il est.

        Avant chaque geste qui le remplace — recomposer, ouvrir un morceau
        du Deluge ou un autre brouillon — et après chaque écriture sur la
        carte : un morceau ne se perd plus parce qu'on en a commencé un
        autre. Rend vrai s'il est rangé.
        """
        project = self._project
        if project is None or getattr(self.ctx, "closed", False):
            return False
        try:
            atelierstore.shelve(drafts_dir(), project,
                                self._draft_meta(project))
            return True
        except Exception:  # noqa: BLE001 - un brouillon raté ne bloque rien
            log.exception("morceau de l'atelier non rangé")
            return False

    def draft_summary(self, entry) -> str:
        """« Genre · tonalité · durée » d'un brouillon, d'après sa fiche."""
        meta = entry.meta
        try:
            return _summary(meta.get("genre", "techno"),
                            meta.get("song_name", ""),
                            int(meta.get("root", 57)),
                            meta.get("scale", "mineur"),
                            int(meta.get("bars", 0)),
                            float(meta.get("tempo", 120)))
        except (TypeError, ValueError, AttributeError):
            return ""

    def _open_drafts(self) -> None:
        """La liste des brouillons : en rouvrir un, en supprimer."""
        from ..draftsdialog import DraftsDialog

        base = drafts_dir()
        current = self._project.ident if self._project is not None else ""
        dialog = DraftsDialog(atelierstore.entries(base), self.draft_summary,
                              current=current, color=self.color, parent=self)
        dialog.deleteRequested.connect(
            self.guard(lambda ident: self._delete_draft(dialog, ident)))
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        ident = dialog.chosen()
        if ident:
            self.open_draft(ident)

    def _delete_draft(self, dialog, ident: str) -> None:
        answer = QMessageBox.question(
            dialog, tr("Supprimer le brouillon"),
            tr("Effacer ce brouillon de l'ordinateur ? Ses sons, ses clips "
               "et ses sections ne se retrouveront pas. Un morceau écrit sur "
               "la carte y reste, la carte n'est pas touchée."),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        if atelierstore.remove(drafts_dir(), ident):
            dialog.forget(ident)
            self.say(tr("Brouillon supprimé de l'ordinateur ; la carte n'est "
                        "pas touchée."))

    def open_draft(self, ident: str) -> bool:
        """Rouvre un brouillon dans l'atelier ; le morceau en cours est
        rangé à sa place. Rend vrai s'il est ouvert."""
        self._ensure_built()
        if self._project is not None and self._project.ident == ident:
            self.say(tr("Ce brouillon est le morceau en cours."))
            return False
        try:
            project, meta = atelierstore.load(drafts_dir(), ident)
        except (OSError, ValueError) as exc:
            log.warning("brouillon illisible (%s) : %s", ident, exc)
            self.say(tr("Ce brouillon ne se relit pas : %s.") % exc)
            return False
        self._shelve()
        self._checkpoint(N_("brouillon ouvert"), edit=False)
        self._reached = int(meta.get("reached", CLIPS))
        relus = self._reread_sounds(project)
        self._set_project(project)
        if meta.get("name_field"):
            self._song_name.setText(str(meta["name_field"]))
        noms = list(STEPS)
        etape = meta.get("step", "")
        self.show_step(noms.index(etape) if etape in noms else CLIPS)
        message = tr("« %s » est de nouveau dans l'atelier, tel que vous "
                     "l'aviez laissé.") \
            % (meta.get("name") or self._default_name(project))
        self.say(message + " " + relus if relus else message)
        return True

    # -- le style ---------------------------------------------------------- #

    def _genre_clicked(self, key: str) -> None:
        """Un clic sur un pad de genre. Celui du genre en cours reste
        allumé et ne défait rien : ni le tempo, ni les accords retouchés."""
        if key == self._genre:
            self._genre_buttons[key].setChecked(True)
            return
        self._pick_genre(key)

    def _pick_genre(self, key: str) -> None:
        self._genre = key
        for name, button in self._genre_buttons.items():
            button.setChecked(name == key)
        profile = genres_mod.genre(key)
        self._genre_hint.setText("%s — %d–%d BPM" % (
            tr(profile.description), profile.bpm[0], profile.bpm[1]))
        milieu = int(round(sum(profile.bpm) / 2.0))
        project = self._project
        if project is None:
            self._next_tempo = None
            self._bpm.blockSignals(True)
            self._bpm.setValue(milieu)
            self._bpm.blockSignals(False)
        else:
            # Un morceau est en cours : choisir un genre prépare le suivant
            # et ne touche pas à son tempo. Avant, parcourir les genres le
            # changeait à chaque clic — 120, puis 136, puis 122 en revenant
            # au premier. La prochaine composition prendra le tempo du
            # genre, sauf si l'on règle le compteur entre-temps.
            self._next_tempo = milieu
        if project is not None and project.song_rel:
            # Un morceau de la carte ne dit pas son genre : celui qu'on
            # choisit devient le sien, pour ses sons et ses clips neufs.
            if project.style.genre != key:
                self._checkpoint(N_("genre du morceau"))
                project.style.genre = key
                self._update_hero()
                self.say(tr("Les sons et les clips neufs de ce morceau "
                            "seront en %s.") % profile.label)
            return
        # Les parties du genre : l'arpège quand il en a l'habitude.
        from ...core import accomp

        self._part_checks["Arpège"].setChecked(accomp.genre_styles(key)[2])
        self._harmony_changed()

    def _roll_seed(self) -> None:
        self._seed.setValue(random.randrange(1, 1 << 20))

    def _style(self) -> atelier.Style:
        return atelier.Style(
            genre=self._genre, bpm=float(self._bpm.value()),
            root=int(self._root.currentData() or 57),
            scale=str(self._scale.currentData() or "mineur"),
            ambiance=str(self._ambiance.currentData() or ""),
            color=str(self._chord_color.currentData() or ""),
            macros={k: s.value() / 100.0 for k, s in self._macros.items()},
            seed=int(self._seed.value()))

    def _show_style(self, project) -> None:
        """L'étape Idée reprend les réglages du morceau.

        Sans cela, un morceau repris au lancement, rouvert d'un brouillon ou
        rendu par [Défaire] laissait l'étape sur ses réglages d'avant —
        « Techno, 136 BPM » sous un morceau de deep house à 120 : le
        compteur de tempo mentait, et [Recomposer] changeait de genre sans
        qu'on l'ait demandé (vu le 10 novembre 2026 sur le brouillon de
        l'utilisateur).
        """
        style = project.style
        if style.genre in self._genre_buttons:
            self._genre = style.genre
            for name, button in self._genre_buttons.items():
                button.setChecked(name == style.genre)
            profile = genres_mod.genre(style.genre)
            self._genre_hint.setText("%s — %d–%d BPM" % (
                tr(profile.description), profile.bpm[0], profile.bpm[1]))
        valeurs = (
            (self._bpm, int(round(style.tempo()))),
            (self._seed, int(style.seed)),
        )
        for champ, valeur in valeurs:
            champ.blockSignals(True)
            champ.setValue(max(champ.minimum(), min(champ.maximum(), valeur)))
            champ.blockSignals(False)
        choix = (
            (self._root, 48 + int(style.root) % 12),
            (self._scale, style.scale),
            (self._ambiance, style.ambiance or ""),
            (self._chord_color, style.color or ""),
        )
        for liste, donnee in choix:
            rang = liste.findData(donnee)
            if rang >= 0:
                liste.blockSignals(True)
                liste.setCurrentIndex(rang)
                liste.blockSignals(False)
        for cle, curseur in self._macros.items():
            curseur.blockSignals(True)
            curseur.setValue(int(round(
                float(style.macros.get(cle, 0.5)) * 100)))
            curseur.blockSignals(False)
        if not project.song_rel:
            # Les parties cochées sont celles du morceau composé ; un
            # morceau venu de la carte, dont les parties sont devinées,
            # laisse les cases où elles sont.
            presentes: dict[str, object] = {}
            for piste in project.tracks:
                presentes.setdefault(piste.part, piste)
            for partie, case in self._part_checks.items():
                case.blockSignals(True)
                case.setChecked(partie in presentes)
                case.blockSignals(False)
                piste = presentes.get(partie)
                if piste is None:
                    continue
                natures = self._part_kinds[partie]
                rang = natures.findData(piste.kind)
                if rang >= 0:
                    natures.blockSignals(True)
                    natures.setCurrentIndex(rang)
                    natures.blockSignals(False)
                canal = self._part_channels[partie]
                canal.setVisible(piste.kind in ("midi", "cv"))
                canal.setMaximum(2 if piste.kind == "cv" else 16)
                if piste.kind in ("midi", "cv"):
                    canal.setValue(int(piste.channel))
        self._chords = None
        self._chord_rolls = 0
        self._next_tempo = None
        self._style_dirty = False
        self._style_note.setVisible(False)
        self._show_scale()
        self._fill_chords()

    def _tempo_changed(self) -> None:
        """Le tempo s'applique tout de suite au morceau en cours : il ne
        demande rien de refaire."""
        # Le compteur réglé à la main vaut aussi pour la prochaine
        # composition : il l'emporte sur le tempo du genre.
        self._next_tempo = None
        if self._project is not None:
            if float(self._bpm.value()) != self._project.style.tempo():
                self._checkpoint(N_("tempo"), coalesce=True)
            self._project.style.bpm = float(self._bpm.value())
            if self._built:
                self._update_hero()
                self._show_section()
                if self._style_dirty:
                    self._style_touched()

    def _style_touched(self) -> None:
        """Un réglage du style a changé : il vaudra pour la prochaine
        composition. Le morceau en cours, lui, ne bouge pas."""
        if not self._built or self._project is None:
            return
        self._style_dirty = True
        note = tr("Ces réglages valent pour la prochaine composition : "
                  "« Recomposer le morceau » remplace celui en cours.")
        if self._next_tempo:
            note += " " + tr("Elle prendra le tempo du genre, %d BPM, sauf "
                             "si vous réglez le compteur.") % self._next_tempo
        self._style_note.setText(note)
        if self._tabs.currentIndex() == STYLE:
            self._style_note.setVisible(True)

    def _key_changed(self) -> None:
        self._show_scale()
        self._harmony_changed()

    def _harmony_changed(self) -> None:
        """La tonalité, l'ambiance, la couleur ou la graine ont changé : les
        accords proposés aussi."""
        if not self._built:
            return
        self._chords = None
        self._chord_rolls = 0
        self._fill_chords()
        self._style_touched()

    def _show_scale(self) -> None:
        if not hasattr(self, "_piano"):
            return
        root = int(self._root.currentData() or 57)
        scale = str(self._scale.currentData() or "mineur")
        notes = theory.scale_notes(root, scale, octaves=2)
        self._piano.set_exact_highlight([n for n in notes if n <= 72],
                                        self.color)
        spelling = theory.scale_spelling(root, scale)
        self._scale_notes.setText(tr("%s %s :  %s") % (
            theory.spell(root, spelling, with_octave=False), tr(scale),
            "  ".join(theory.spell(n, spelling, with_octave=False)
                      for n in theory.scale_notes(root, scale,
                                                  octaves=1)[:-1])))

    def _compose(self) -> None:
        """Un morceau neuf : les pistes cochées, un clip chacune, la
        structure du genre."""
        style = self._style()
        if self._next_tempo:
            # Le genre a changé depuis le morceau en cours, et le compteur
            # montre encore le tempo de celui-ci : le neuf prend le sien.
            style.bpm = float(self._next_tempo)
        kinds = {}
        wanted = []
        for part in atelier.PARTS:
            if not self._part_checks[part].isChecked():
                continue
            wanted.append(part)
            kinds[part] = self._part_kinds[part].currentData()
        if not wanted:
            self.say(tr("Cochez au moins une partie."))
            return
        if self._project is not None:
            answer = QMessageBox.question(
                self, tr("Recomposer le morceau"),
                tr("Recomposer fait un morceau neuf à la place de celui en "
                   "cours. L'ancien — ses sons, ses clips et ses sections — "
                   "est rangé dans les brouillons, où vous le retrouverez. "
                   "Rien n'est écrit sur la carte. Continuer ?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                return
        sd = self.sd if self.ctx.has_card else None
        lib = self.lib if sd is not None else None
        self._shelve()
        self._checkpoint(N_("composition du morceau"), edit=False)
        project = atelier.Project(style=style, mix=atelier.starting_mix())
        project.progression = list(self._chords) if self._chords \
            else atelier._progression(style)
        for part in wanted:
            kind = kinds[part]
            atelier.add_track(project, kind, part,
                              channel=self._part_channels[part].value(),
                              sd=sd, lib=lib)
        self._apply_pending(project)
        project.sections = atelier.default_sections(project)
        self._style_dirty = False
        self._reached = CLIPS
        self._set_project(project)
        self.show_step(CLIPS)
        self.say(tr("Morceau composé : %s, %s, %s. Écoutez-le, retouchez "
                    "chaque piste, puis sa structure ; écrivez-le sur la "
                    "carte à la dernière étape.") % (
            counted(len(project.tracks), N_("%d piste"), N_("%d pistes")),
            counted(len(project.sections), N_("%d section"),
                    N_("%d sections")),
            self._duration_text(project)))

    def _set_project(self, project) -> None:
        self._stop()
        if self._project is not None and project is not None:
            # Les morceaux déjà écrits restent remplaçables.
            for rel, sha in self._project.written.items():
                project.written.setdefault(rel, sha)
        self._project = project
        self._sound_history = {}
        self._render_cache = {}
        self._preview_rendered = False
        # Un autre morceau : ni mesure, ni référence mesurée.
        self._drop_measure()
        self._measure_timer.stop()
        self._song_measure, self._measure_stale = None, False
        self._reference, self._reference_path = None, ""
        self._reference_tried = ""
        # Ni proposition de l'assistant — elle était celle de l'autre —, ni
        # écoute de contrôle.
        self._drop_candidate(quiet=True)
        self._propose_pending = False
        self._check = None
        self._show_listen()
        # Ni mélange mesuré : le spectre se vide.
        self._drop_mix_measure()
        self._mix_measure, self._mix_stale = None, True
        self._spectrum.set_tracks([])
        self._export_request = None
        self._report_wanted = True
        self._uid = project.tracks[0].uid if project.tracks else None
        self._clip_key = None
        self._section = 0
        self._muted = set()
        self._solo = None
        self._forget_variants()
        self._kit_tried = {}
        self._write_result.setVisible(False)
        self._show_song_button.setVisible(False)
        if not self._song_name.text().strip() or not project.song_rel:
            self._song_name.setText(self._default_name(project))
        self._show_style(project)
        self._refresh()

    def _default_name(self, project) -> str:
        if project.song_name:
            return project.song_name
        return tr("ATELIER %s") % genres_mod.genre(
            project.style.genre).label.upper()

    # -- les accords --------------------------------------------------------- #

    def _current_chords(self) -> list[dict]:
        if self._project is not None and not self._style_dirty:
            return list(self._project.progression)
        if self._chords is None:
            style = self._style()
            self._chords = atelier._progression(
                style, seed=style.seed + self._chords_seed)
        return list(self._chords)

    def _fill_chords(self) -> None:
        if not hasattr(self, "_chords_list"):
            return
        chords = self._current_chords()
        root = int(self._root.currentData() or 57)
        scale = str(self._scale.currentData() or "mineur")
        spelling = theory.scale_spelling(root, scale)
        selection = self._chords_list.currentRow()
        self._chords_list.blockSignals(True)
        self._chords_list.clear()
        for chord in chords:
            notes = "  ".join(theory.spell(n, spelling)
                              for n in chord.get("notes", []))
            self._chords_list.addItem("%s   ·   %s   ·   %s" % (
                chord.get("symbol", ""), chord.get("name", ""), notes))
        if 0 <= selection < self._chords_list.count():
            self._chords_list.setCurrentRow(selection)
        self._chords_list.blockSignals(False)
        self._chords_label.setText(" – ".join(c.get("name", "")
                                              for c in chords))
        # Toujours ouverts : morceau composé, la suite retouchée vaut pour la
        # prochaine composition, comme tout réglage du style.
        self._other_chord_button.setEnabled(self._chords_list.count() > 0)
        self._other_chords_button.setEnabled(True)

    def _highlight_chord(self, row: int) -> None:
        chords = self._current_chords()
        if 0 <= row < len(chords):
            self._piano.set_exact_highlight(chords[row].get("notes", []),
                                            PAD_CYAN)

    def _other_chords(self) -> None:
        """Une autre progression, dans la même ambiance."""
        self._chords_seed += 1
        self._chords = None
        self._style_touched()
        self._fill_chords()
        self.say(tr("Accords proposés : %s.") % self._chords_label.text())

    def _other_chord(self) -> None:
        """Remplace l'accord choisi par un autre de même fonction."""
        index = self._chords_list.currentRow()
        chords = self._current_chords()
        if not 0 <= index < len(chords):
            self.say(tr("Choisissez d'abord un accord dans la liste."))
            return
        root = int(self._root.currentData() or 57)
        scale = str(self._scale.currentData() or "mineur")
        avant = chords[index].get("name", "")
        self._chord_rolls += 1
        self._chords = theory.substitute(chords, index, root, scale,
                                         seed=self._chords_seed
                                         + self._chord_rolls)
        # Morceau composé : la suite retouchée part de la sienne, et vaut
        # pour la prochaine composition.
        self._style_touched()
        self._fill_chords()
        self.say(tr("%s remplacé par %s : %s.") % (
            avant, self._chords[index].get("name", ""),
            self._chords_label.text()))

    def _listen_chords(self) -> None:
        """Les accords seuls, tenus, avec un son de nappe du style."""
        from ...core import accomp

        chords = self._current_chords()
        style = self._style() if self._project is None \
            else self._project.style
        _opts, preset = atelier._sound_for(style, "Accords", style.seed)
        passage = atelier.Passage(bpm=style.tempo(), tracks=[
            atelier.PassageTrack(0, tr("Accords"), "synth", "Accords#0",
                                 events=accomp.chord_part(chords, "tenu"),
                                 sound=preset.sound)])
        # Des accords composés ici : la marge d'un morceau composé ici.
        self._start_listening(_render_mix, passage, atelier.starting_mix(),
                              title=tr("Rendu des accords"))

    # -- les sons venus d'ailleurs ---------------------------------------- #

    def offer_preset(self, preset, part: str = "", options=None,
                     edited: bool = False) -> str:
        """Un son d'une autre page — un preset de la carte, un son du
        générateur — rejoint le morceau.

        Sans morceau, il est retenu pour le prochain : l'étape Idée le dit.
        Avec un morceau, il va à la piste choisie si c'est un synthé neuf,
        sinon à la première qui joue sa partie. Rend le message dit.
        """
        self._ensure_built()
        part = part if part in atelier.parts_for_kind("synth") \
            else atelier.part_for(part)
        if self._project is None:
            self._pending_sounds[part] = (copy.deepcopy(preset), options,
                                          edited)
            self._part_checks[part].setChecked(True)
            self._show_pending()
            self.show_step(STYLE)
            message = tr("« %s » jouera la partie %s du prochain morceau : "
                         "choisissez un style, puis composez.") % (
                preset.name, tr(part).lower())
        else:
            self._checkpoint(N_("son venu d'une autre page"))
            cible = self._project.track(self._uid)
            if cible is not None and cible.kind == "synth" \
                    and cible.existing is None:
                self._remember_sound(cible)
            track = atelier.use_preset(self._project, preset, part,
                                       uid=self._uid, options=options,
                                       edited=edited)
            self._uid = track.uid
            self._clip_key = None
            self._forget_variants()
            self._refresh()
            self.show_step(SONS)
            message = tr("« %s » joue désormais la piste « %s ». Écoutez-la "
                         "dans le morceau.") % (
                preset.name, atelier.track_label(track))
        self.say(message)
        return message

    def offer_kit(self, kit) -> str:
        """Un kit d'une autre page devient la batterie du morceau."""
        self._ensure_built()
        if self._project is None:
            self._pending_kit = copy.deepcopy(kit)
            self._part_checks["Batterie"].setChecked(True)
            self._show_pending()
            self.show_step(STYLE)
            message = tr("Le kit « %s » sera la batterie du prochain "
                         "morceau : choisissez un style, puis composez.") \
                % kit.name
        else:
            self._checkpoint(N_("kit venu d'une autre page"))
            for piste in self._project.tracks:
                if piste.is_drums and piste.existing is None:
                    self._remember_sound(piste)
                    break
            track = atelier.use_kit(self._project, kit)
            self._uid = track.uid
            self._clip_key = None
            self._refresh()
            self.show_step(SONS)
            message = tr("Le kit « %s » est désormais la batterie du "
                         "morceau.") % kit.name
        self.say(message)
        return message

    def _show_pending(self) -> None:
        noms = ["%s : %s" % (tr(part), preset.name)
                for part, (preset, _o, _e) in self._pending_sounds.items()]
        if self._pending_kit is not None:
            noms.insert(0, "%s : %s" % (tr("Batterie"),
                                        self._pending_kit.name))
        self._pending_note.setText(
            tr("Retenus pour le morceau : %s.") % " · ".join(noms)
            if noms else "")
        self._pending_note.setVisible(bool(noms))

    def _apply_pending(self, project) -> None:
        """Les sons retenus prennent leur piste dans le morceau composé."""
        for part, (preset, options, edited) in self._pending_sounds.items():
            atelier.use_preset(project, preset, part, options=options,
                               edited=edited)
        if self._pending_kit is not None:
            atelier.use_kit(project, self._pending_kit)
        self._pending_sounds = {}
        self._pending_kit = None
        self._show_pending()

    # -- les pistes et les sons ------------------------------------------ #

    def _fill_tracks(self) -> None:
        """Les pistes ont changé — une de plus, un autre son, un autre
        canal : la grille du morceau les montre, et le plan de travail suit
        la piste choisie."""
        self._fill_song()
        self._show_track()

    def _track_detail(self, track) -> str:
        """Ce que la grille dit d'une piste sous son nom : sa nature et son
        son."""
        kind = tr(atelier.KINDS[track.kind])
        if track.kind in ("midi", "cv"):
            kind = "%s %d" % (kind, track.channel)
        sound = ""
        if track.kind == "synth" and track.preset is not None:
            sound = track.preset.name
        elif track.kind == "kit":
            sound = getattr(track.kit, "name", "") or tr("batterie "
                                                         "synthétisée")
        if track.existing is not None:
            kind += " " + tr("du morceau")
        # Une piste qui porte le nom de son son ne le dit pas deux fois —
        # ni le kit sans nom d'un morceau, que l'atelier appelle « Kit du
        # morceau ».
        if not sound or sound == atelier.track_label(track) \
                or sound.casefold() == kind.casefold():
            return kind
        return "%s · %s" % (kind, sound)

    def _select_track(self, uid: int) -> None:
        """Un clic sur le nom d'une piste, dans la grille : elle devient
        celle du plan de travail."""
        if self._project is None or self._project.track(uid) is None:
            return
        if uid != self._uid:
            self._uid = uid
            self._clip_key = None
            self._forget_variants()
        self._show_track()

    def _show_track(self) -> None:
        track = self._track()
        uid = track.uid if track is not None else None
        # Une autre piste, d'où qu'elle vienne — la grille, un constat du
        # guide, une piste ajoutée : le volet Tranche est le sien.
        self._shown_uid = uid
        self._matrix.set_track(uid)
        self._show_chosen_strip()
        if track is None:
            self._sound_title.setText(tr("Aucune piste choisie"))
            self._sound_text.setText(tr("Composez un morceau à l'étape "
                                        "Idée, ou partez d'un des vôtres."))
            self._fill_kit_rows()
            self._fill_clips()
            self._update_actions()
            return
        self._sound_title.setText(atelier.track_label(track))
        self._sound_text.setText(self._sound_description(track))
        self._channel.blockSignals(True)
        self._channel.setMaximum(2 if track.kind == "cv" else 16)
        self._channel.setValue(track.channel)
        self._channel.blockSignals(False)
        self._fill_vary_menu(track)
        self._fill_feels(track)
        self._fill_kit_rows()
        self._fill_clips()
        self._update_actions()

    def _sound_description(self, track) -> str:
        from ...core import synthgen

        if track.kind == "synth":
            if track.preset is None:
                return tr("Pas encore de son.")
            text = "%s\n%s" % (track.preset.name,
                               synthgen.describe(track.preset))
            if track.options is None:
                text += "\n" + tr("Preset de la carte : les variantes dans "
                                  "le style partent d'un son fabriqué ici.")
            if track.edited:
                text += "\n" + tr("Retouché à la main : les variantes dans le "
                                  "style gardent vos retouches.")
            return text
        if track.kind == "kit":
            kit = track.kit
            if kit is None:
                return tr("Batterie synthétisée pour l'écoute. Un kit de la "
                          "carte est bâti au moment d'écrire, ou choisissez-"
                          "en un.")
            return plural(len(kit.rows), N_("%s — %d rangée."),
                          N_("%s — %d rangées.")) % (kit.name, len(kit.rows))
        if track.kind == "midi":
            return tr("Piste MIDI : le Deluge envoie ses notes sur le canal "
                      "%d, à l'appareil que vous y branchez. L'écoute de "
                      "l'ordinateur la joue avec un son du style.") \
                % track.channel
        return tr("Piste CV : une tension de hauteur et une porte sur la "
                  "sortie CV %d, vers un synthé modulaire. Une note à la "
                  "fois.") % track.channel

    def _fill_kit_rows(self) -> None:
        track = self._track()
        self._kit_rows.blockSignals(True)
        selection = self._kit_rows.currentRow()
        self._kit_rows.clear()
        kit = getattr(track, "kit", None) if track is not None \
            and track.is_drums else None
        if kit is not None:
            from ...core.kitgen import family_of

            for row in kit.rows:
                famille = family_of(row.file_name)
                self._kit_rows.addItem("%s   ·   %s   ·   %s" % (
                    row.name, str(row.file_name).rsplit("/", 1)[-1],
                    tr(famille)))
            if 0 <= selection < self._kit_rows.count():
                self._kit_rows.setCurrentRow(selection)
        else:
            hint_in_list(self._kit_rows, "  " + tr(
                "Aucun kit de la carte : la batterie s'écoute en sons "
                "synthétisés. « Autre son » en bâtit un dans votre "
                "bibliothèque."))
        self._kit_rows.blockSignals(False)

    def _add_track(self) -> None:
        if self._project is None:
            return
        part = self._new_part.currentData()
        # Au niveau avancé, la nature choisie fait foi et la partie s'y
        # plie ; au niveau simple, la nature suit la partie : un kit pour la
        # batterie, un synthé du Deluge pour le reste.
        kind = self._new_kind.currentData() if self.advanced() else ""
        if kind not in atelier.KINDS:
            kind = "kit" if part == "Batterie" else "synth"
        if part not in atelier.parts_for_kind(kind):
            part = atelier.parts_for_kind(kind)[0]
        sd = self.sd if self.ctx.has_card else None
        self._checkpoint(N_("piste ajoutée"))
        track = atelier.add_track(self._project, kind, part,
                                  sd=sd, lib=self.lib if sd else None,
                                  channel=self._free_channel(kind))
        self._uid = track.uid
        self._clip_key = None
        # Elle joue d'office dans la section choisie : une piste posée
        # nulle part ne s'entendait pas, et on la croyait muette.
        sections = self._project.sections
        if sections and track.clips:
            rang = self._section if 0 <= self._section < len(sections) else 0
            atelier.set_cell(self._project, rang, track.uid,
                             track.clips[0].key)
            ou = tr(" Elle joue dans « %s » ; les autres sections se règlent "
                    "à l'étape Structurer.") % tr(sections[rang].name)
        else:
            ou = ""
        self._refresh()
        self.say(tr("Piste ajoutée : %s, avec un premier clip.")
                 % atelier.track_label(track) + ou)

    def _free_channel(self, kind: str) -> int:
        used = {t.channel for t in self._project.tracks if t.kind == kind}
        for channel in range(1, 3 if kind == "cv" else 17):
            if channel not in used:
                return channel
        return 1

    def _remove_track(self) -> None:
        track = self._track()
        if track is None:
            return
        self._checkpoint(N_("piste retirée"))
        atelier.remove_track(self._project, track.uid)
        self._uid = self._project.tracks[0].uid if self._project.tracks \
            else None
        self._refresh()

    def _channel_changed(self) -> None:
        track = self._track()
        if track is None or track.kind not in ("midi", "cv"):
            return
        if int(self._channel.value()) != track.channel:
            self._checkpoint(N_("canal"), coalesce=True)
        track.channel = int(self._channel.value())
        self._fill_tracks()

    def _other_sound(self) -> None:
        track = self._track()
        if track is None:
            return
        if track.kind == "synth":
            self._checkpoint(N_("autre son"))
            self._remember_sound(track)
            atelier.regenerate_sound(self._project, track.uid)
            self._forget_variants()
            self._fill_tracks()
            self._listen_sound()
        elif track.kind == "kit":
            if not self.ctx.has_card:
                self.say(tr("Un kit se bâtit avec les échantillons de la "
                            "carte."))
                return
            self._checkpoint(N_("autre kit"))
            self._remember_sound(track)
            track.kit = atelier._build_kit(self.sd, self.lib,
                                           self._project.style,
                                           random.randrange(1 << 30))
            atelier.keep_level(track)
            self._kit_tried = {}
            self._fill_tracks()
            # Comme pour un synthé : un autre son s'écoute aussitôt.
            self._listen_sound()

    def _kit_row_selected(self) -> None:
        """Une rangée du kit choisie : elle s'entend, si l'écoute au clic
        est réglée (Réglages ▸ Écoute)."""
        self._update_actions()
        if getattr(self.ctx.settings, "autoplay", False):
            self._listen_kit_row(quiet=True)

    def _listen_kit_row(self, quiet: bool = False) -> None:
        """Le son de la rangée choisie, tel que le kit le joue : son
        échantillon, ses réglages, le volume du kit."""
        track = self._track()
        kit = getattr(track, "kit", None) if track is not None \
            and track.is_drums else None
        index = self._kit_rows.currentRow()
        if kit is None or not 0 <= index < len(kit.rows):
            if not quiet:
                self.say(tr("Choisissez d'abord une rangée du kit."))
            return
        row = kit.rows[index]
        # Un kit d'une seule rangée : deux rangées de même nom ne se
        # confondent pas.
        seul = copy.copy(kit)
        seul.rows = [row]
        motif = rhythm.Pattern(name="", steps=4)
        motif.add(row.name, rhythm.Step(pos=0, velocity=100))
        self._start_listening(
            _render_row, motif, seul, self.sd if self.ctx.has_card else None,
            self._project.style.tempo(), title=tr("Rendu de la rangée"))

    def _reroll_kit_row(self) -> None:
        """Un autre son pour la rangée choisie du kit, le reste intact."""
        track = self._track()
        kit = getattr(track, "kit", None) if track is not None else None
        index = self._kit_rows.currentRow()
        if kit is None or not 0 <= index < len(kit.rows):
            self.say(tr("Choisissez d'abord une rangée du kit."))
            return
        from ...core import kitgen

        essayes = self._kit_tried.setdefault(index, set())
        essayes.add(kit.rows[index].file_name)
        self._kit_rolls += 1
        self._checkpoint(N_("autre son pour la rangée"))
        slot = kitgen.reroll_row(
            kit, index, self.lib, genre=self._project.style.genre,
            seed="%d|%d|%d" % (self._project.style.seed, index,
                               self._kit_rolls),
            avoid=essayes)
        if slot is None:
            # Rien n'a changé : l'instantané ne sert à rien.
            self._drop_checkpoint()
            self.say(tr("La bibliothèque n'a pas d'autre son pour cette "
                        "rangée."))
            return
        self._fill_kit_rows()
        self._update_actions()
        self.say(tr("%s : %s (%s).") % (kit.rows[index].name,
                                        slot.rel.rsplit("/", 1)[-1],
                                        tr(slot.family)))
        # On tire un autre son pour l'entendre.
        self._listen_kit_row(quiet=True)

    def _pick_row_sample(self) -> None:
        """L'échantillon de la rangée choisie, choisi à l'oreille parmi tous
        ceux de son rôle ; le reste du kit ne bouge pas."""
        track = self._track()
        kit = getattr(track, "kit", None) if track is not None else None
        index = self._kit_rows.currentRow()
        if kit is None or not 0 <= index < len(kit.rows):
            self.say(tr("Choisissez d'abord une rangée du kit."))
            return
        if self.card_or_warn() is None:
            return
        from ...core import kitgen
        from ..rowsampledialog import choose_row_sample

        chosen = choose_row_sample(self, kit, index,
                                   genre=self._project.style.genre)
        if chosen is None:
            return
        self._checkpoint(N_("échantillon d'une rangée"))
        slot = kitgen.use_sample(kit, index, chosen)
        if slot is None:
            self._drop_checkpoint()
            return
        self._fill_kit_rows()
        self._update_actions()
        self.say(tr("%s : %s (%s).") % (kit.rows[index].name,
                                        slot.rel.rsplit("/", 1)[-1],
                                        tr(slot.family)))
        self._listen_kit_row(quiet=True)

    def _choose_from_card(self) -> None:
        track = self._track()
        if track is None or track.kind not in ("synth", "kit"):
            return
        card = self.card_or_warn()
        if card is None:
            return
        kind = "kit" if track.kind == "kit" else "synth"
        rows = list(self.lib.search_presets(kind=kind, limit=5000))
        if not rows:
            self.say(tr("Aucun preset de ce type dans l'index : analysez "
                        "la carte."))
            return
        labels = ["%s  (%s)" % (r["name"], r["folder"]) for r in rows]
        choice, ok = QInputDialog.getItem(
            self, tr("Choisir sur la carte"),
            tr("Le son de la piste « %s » :") % atelier.track_label(track),
            labels, 0, False)
        if not ok or choice not in labels:
            return
        rel = rows[labels.index(choice)]["rel"]
        from ...core.model import Kit, SynthPreset

        self._checkpoint(N_("son choisi sur la carte"))
        self._remember_sound(track)
        if kind == "kit":
            track.kit = Kit.load(card.abs(rel))
            self._kit_tried = {}
        else:
            track.preset = SynthPreset.load(card.abs(rel))
            track.options = None
            track.edited = False
            self._forget_variants()
        atelier.keep_level(track)
        self._fill_tracks()
        self.say(tr("Son choisi : %s.") % rel)

    def _edit_sound(self) -> None:
        """Ouvre l'éditeur sur le son de la piste ; « Garder ce son » le lui
        donne, « Annuler » ne touche à rien."""
        track = self._track()
        if track is None or track.kind != "synth" or track.preset is None:
            return
        if track.existing is not None:
            self.say(tr("Le son d'une piste du morceau d'origine lui "
                        "appartient : il ne se modifie pas ici."))
            return
        from ..theme import PAGE_COLORS
        from ..widgets.soundeditor import SoundEditorDialog

        dialog = SoundEditorDialog(
            self.ctx, track.preset.sound,
            title=tr("Modifier le son — %s") % atelier.track_label(track),
            color=PAGE_COLORS.get("Atelier", PAGE_COLORS.get("Generator")),
            parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        changes = dialog.changes()
        self._checkpoint(N_("son retouché"))
        self._remember_sound(track)
        atelier.edit_sound(self._project, track.uid, dialog.edited_sound())
        # Les variantes proposées avant ne portent pas ces retouches.
        self._forget_variants()
        self._fill_tracks()
        if changes:
            self.say(tr("Son retouché : %s.") % " · ".join(changes[:3]))
        else:
            self.say(tr("Le son n'a pas changé."))

    def _listen_sound(self) -> None:
        """Le son de la piste : une phrase pour un synthé, le premier clip
        pour une batterie (un kit s'entend en jouant)."""
        track = self._track()
        if track is None:
            return
        if track.kind == "kit":
            if track.clips:
                # Une fois, et seul : on juge un son, pas une boucle.
                self._render_clip(track, track.clips[0].key, loop=False)
            return
        sound = atelier.listen_sounds(self._project).get(
            atelier._part_key(track))
        if sound is None or self.audition(sound):
            return
        from ...core import render

        self._start_listening(render.render_sound, sound, 48, 2.0, 44100,
                              title=tr("Rendu du son"))

    def _make_variants(self) -> None:
        track = self._track()
        if track is None or track.options is None:
            return
        self._variants = atelier.sound_variations(
            self._project, track.uid, 8, seed=random.randrange(1 << 30))
        self._variant_list.blockSignals(True)
        self._variant_list.clear()
        for variant in self._variants:
            self._variant_list.addItem("%s — %s" % (tr(variant.label),
                                                    variant.preset.name))
        self._variant_list.blockSignals(False)
        self._update_actions()
        if track.edited:
            self.say(tr("%d variantes du son retouché, toutes dans le style "
                        "et avec vos retouches. Cliquez pour écouter.")
                     % len(self._variants))
            return
        self.say(tr("%d variantes du son, toutes dans le style. Cliquez "
                    "pour écouter.") % len(self._variants))

    def _forget_variants(self) -> None:
        """Les variantes proposées ne valent que pour le son qui les a
        données."""
        self._variants = []
        self._variant_list.clear()
        hint_in_list(self._variant_list,
                     "  " + tr("Aucune variante pour l'instant."))

    def _listen_variant(self) -> None:
        row = self._variant_list.currentRow()
        self._update_actions()
        if not 0 <= row < len(self._variants):
            return
        sound = self._variants[row].preset.sound
        if self.audition(sound):
            return
        from ...core import render

        self._start_listening(render.render_sound, sound, 48, 2.0, 44100,
                              title=tr("Rendu du son"))

    def _adopt_variant(self) -> None:
        row = self._variant_list.currentRow()
        track = self._track()
        if track is None or not 0 <= row < len(self._variants):
            return
        choice = self._variants[row]
        self._checkpoint(N_("variante adoptée"))
        self._remember_sound(track)
        atelier.adopt_sound(self._project, track.uid, choice)
        self._fill_tracks()
        self.say(tr("La piste prend le son « %s » (%s).") % (
            choice.preset.name, tr(choice.label)))

    # -- les clips ----------------------------------------------------------- #

    def _fill_vary_menu(self, track) -> None:
        self._vary_menu.clear()
        table = variation.DRUMS if track.is_drums else variation.MELODIC
        for key, description in table.items():
            action = self._vary_menu.addAction(
                "%s — %s" % (tr(key).capitalize(), tr(description)))
            action.triggered.connect(
                self.guard(lambda _c=False, k=key: self._vary(k)))

    def _fill_feels(self, track) -> None:
        self._feel.blockSignals(True)
        self._feel.clear()
        self._feel.addItem(tr("selon le genre"), "")
        for feel in atelier.feels_for(track.part):
            self._feel.addItem(tr(feel), feel)
        index = self._feel.findData(track.feel)
        self._feel.setCurrentIndex(max(0, index))
        self._feel.blockSignals(False)

    def _feel_changed(self) -> None:
        """Le jeu d'une piste d'accords ou de basse : un clip neuf, joué
        ainsi, que l'on compare aussitôt à l'ancien."""
        track = self._track()
        if track is None or not atelier.feels_for(track.part):
            return
        self._checkpoint(N_("style de jeu"))
        track.feel = str(self._feel.currentData() or "")
        bars = int(self._clip_bars.currentData() or 4)
        clip = atelier.generate_clip(self._project, track.uid, bars=bars,
                                     seed=random.randrange(1 << 30))
        self._clip_key = clip.key
        self._fill_clips()
        self.say(tr("Clip %s, joué « %s » : écoutez-le, puis placez-le "
                    "dans une section.") % (
            clip.key, tr(track.feel) if track.feel else tr("selon le genre")))

    def _fill_clips(self) -> None:
        track = self._track()
        self._clip_list.blockSignals(True)
        self._clip_list.clear()
        if track is not None:
            for clip in track.clips:
                origin = tr(clip.origin)
                if clip.parent:
                    origin = tr("%s de %s") % (origin, clip.parent)
                # « 4 mes. », abrégé comme l'en-tête d'une section : la
                # rangée est étroite — écrit en entier, le quatrième clip
                # passait à la ligne à 980 px.
                item = QListWidgetItem(QIcon(pad_dot(part_color(track.part),
                                                     12)),
                                       "%s · %s · %s" % (
                                           clip.key, origin,
                                           counted(clip.bars,
                                                   N_("%d mesure"),
                                                   N_("%d mes."))))
                item.setData(Qt.ItemDataRole.UserRole, clip.key)
                self._clip_list.addItem(item)
            if self._clip_key is None and track.clips:
                self._clip_key = track.clips[0].key
            keys = [c.key for c in track.clips]
            self._clip_list.setCurrentRow(keys.index(self._clip_key)
                                          if self._clip_key in keys else -1)
        self._clip_list.blockSignals(False)
        self._clip_list.fit()
        self._show_clip()

    def _clip_selected(self) -> None:
        item = self._clip_list.currentItem()
        self._clip_key = item.data(Qt.ItemDataRole.UserRole) if item \
            else None
        self._show_clip()

    def _show_clip(self) -> None:
        track = self._track()
        clip = self._clip()
        # Tout geste sur un clip passe par ici : la grille du morceau
        # redessine ses miniatures.
        self._fill_previews()
        if clip is None:
            self._clip_view.set_clip(None)
            self._clip_info.setText("")
            self._show_in_editor(track, None)
        else:
            rows = None
            # Une batterie se dessine, un synthé aussi — un clip venu du
            # Deluge comme les autres : la sortie est un fichier neuf.
            editable = True
            if track.is_drums:
                if clip.existing is not None and clip.rows:
                    # Sur la machine, chaque clip de kit a ses rangées : la
                    # grille montre celles que ce clip porte dans le
                    # morceau, où un coup de plus s'écrit tel quel.
                    rows = list(clip.rows)
                else:
                    rows = list(atelier.drum_rows(track))
                    rows += [r for r in BASIC_ROWS if r not in rows]
                # Un kit de trente sons demande de la hauteur : la vue
                # grandit, la zone défile.
                self._clip_view.setMinimumHeight(
                    max(190, 40 + 13 * len([r for r in rows if r])))
            else:
                self._clip_view.setMinimumHeight(190)
            self._clip_view.set_clip(clip, part_color(track.part), rows,
                                     editable=editable)
            if self._auto_for != track.uid:
                self._auto_defaults()
            used = [s.name for s in self._project.sections
                    if s.cells.get(track.uid) == clip.key]
            text = plural(clip.note_count, N_("%d note sur %s."),
                          N_("%d notes sur %s.")) % (
                clip.note_count,
                counted(clip.bars, N_("%d mesure"), N_("%d mesures")))
            self._show_in_editor(track, clip, rows, editable, text)
            marked = atelier.clip_conditions(clip)
            if marked:
                text += " " + counted(
                    marked,
                    N_("%d avec une condition : la machine ne la joue pas à "
                       "chaque tour."),
                    N_("%d avec une condition : la machine ne les joue pas "
                       "à chaque tour."))
            if clip.automation:
                text += " " + tr("Automation : %s.") % ", ".join(
                    automation.describe(param, nodes)
                    for param, nodes in sorted(clip.automation.items()))
            if track.is_drums:
                text += " " + tr("Un clic allume ou éteint un coup ; un clic "
                                 "droit change sa force ; un clic sur le nom "
                                 "d'une rangée la fait entendre.")
            else:
                text += " " + tr("Un clic pose une croche, tirer vers la "
                                 "droite l'allonge ; un clic sur une note la "
                                 "retire, la tirer la déplace, tirer son "
                                 "bord droit change sa longueur ; un clic "
                                 "droit change sa force.")
            if clip.existing is not None:
                text += " " + tr("Venu du Deluge : vos retouches iront dans "
                                 "une nouvelle version du morceau, "
                                 "l'original reste tel quel.")
            if used:
                text += " " + tr("Joué dans : %s.") % ", ".join(
                    tr(n) for n in used)
            else:
                text += " " + tr("Dans aucune section pour l'instant.")
            self._clip_info.setText(text)
        self._mark_clip()
        self._update_actions()

    # -- l'automation d'un clip --------------------------------------------- #

    def _auto_param_changed(self) -> None:
        self._auto_defaults()
        self._update_actions()

    def _auto_defaults(self) -> None:
        """Le réglage choisi : ses bornes, et une courbe proposée qui part
        sous la valeur du son pour monter jusqu'à elle."""
        self._auto_for = self._uid
        param = self._auto_param.currentData() or "lpfFrequency"
        lo, hi = automation.bounds(param)
        track = self._track()
        top = atelier.current_value(track, param) if track is not None \
            else hi
        for spin in (self._auto_low, self._auto_high):
            spin.setRange(lo, hi)
        if param in automation.BIPOLAR:
            self._auto_low.setValue(lo)
            self._auto_high.setValue(hi)
        else:
            self._auto_low.setValue(max(lo, top - 20))
            self._auto_high.setValue(top)

    def _apply_automation(self) -> None:
        track = self._track()
        clip = self._clip()
        if track is None or clip is None:
            return
        param = self._auto_param.currentData() or "lpfFrequency"
        shape = self._auto_shape.currentData() or "montée"
        self._checkpoint(N_("automation d'un clip"))
        try:
            nodes = atelier.set_automation(
                self._project, track.uid, clip.key, param, shape,
                self._auto_low.value(), self._auto_high.value())
        except ValueError as exc:
            self._drop_checkpoint()
            self.say(tr("Pas d'automation : %s.") % exc)
            return
        self._show_clip()
        self.say(tr("Clip %s : %s, %s.") % (
            clip.key, automation.describe(param, nodes), tr(shape)))

    def _clear_automation(self) -> None:
        track = self._track()
        clip = self._clip()
        if track is None or clip is None:
            return
        param = self._auto_param.currentData() or "lpfFrequency"
        if param not in clip.automation:
            self.say(tr("Ce clip n'a pas de courbe de ce réglage."))
            return
        self._checkpoint(N_("automation retirée"))
        atelier.clear_automation(self._project, track.uid, clip.key, param)
        self._show_clip()
        self.say(tr("Clip %s : plus de courbe de %s.")
                 % (clip.key, tr(automation.AUTOMATABLE[param]).lower()))

    def _rise_section(self) -> None:
        """[Montée du filtre] : la coupure de chaque synthé de la section
        s'ouvre sur toute sa durée (:func:`atelier.section_rise`)."""
        project = self._project
        if project is None or not 0 <= self._section < len(project.sections):
            self.say(tr("Choisissez d'abord une section."))
            return
        self._checkpoint(N_("montée du filtre"))
        made = atelier.section_rise(project, self._section)
        if not made:
            self._drop_checkpoint()
            self.say(tr("Aucun synthé ne joue dans cette section."))
            return
        self._refresh()
        self.say(plural(len(made),
                        N_("« %s » : la coupure de %d synthé s'ouvre sur "
                           "toute la section — des copies des clips, les "
                           "autres sections gardent les leurs."),
                        N_("« %s » : la coupure de %d synthés s'ouvre sur "
                           "toute la section — des copies des clips, les "
                           "autres sections gardent les leurs."))
                 % (tr(project.sections[self._section].name), len(made)))

    # -- les conditions des notes ----------------------------------------- #

    def _brush_condition(self):
        """La condition que pose le clic gauche, ou ``None`` : il pose et
        retire des notes."""
        index = self._brush.currentData()
        if index is None or int(index) < 0:
            return None
        return conditions.CHOICES[int(index)]

    def _brush_changed(self) -> None:
        if self._clip_editor is not None:
            self._clip_editor.brush.setCurrentIndex(
                self._brush.currentIndex())
        cond = self._brush_condition()
        if cond is None:
            self.say(tr("Clic gauche : poser ou retirer des notes."))
        else:
            self.say(tr("Clic gauche : « %s » sur la note touchée ; un second "
                        "clic la rend à « Toujours ».") % cond.label()
                     + (self._fill_warning() if cond.fill else ""))

    def _fill_warning(self) -> str:
        """Ce qu'il faut ajouter quand on pose un remplissage alors que le
        Deluge de la carte ne joue pas le bouton FILL."""
        if conditions.fill_button_ready(self.sd if self.ctx.has_card
                                        else None) is False:
            return " " + tr("Sur votre Deluge, SYNC-SCALING n'est pas encore "
                            "le bouton FILL : SETTINGS ▸ COMMUNITY FEATURES ▸ "
                            "Sync Scaling Action ▸ Fill mode.")
        return ""

    def _condition_at(self, track, clip, target, step: int, cond) -> None:
        """Pose ``cond`` sur la note ou le coup de la case — ou la rend à
        « Toujours » si elle l'avait déjà."""
        current = atelier.condition_at(self._project, track.uid, clip.key,
                                       target, step)
        name = tr(target) if track.is_drums \
            else theory.note_to_name(int(target))
        if current is None:
            self.say(tr("Pas de note à cette case : « Poser ou retirer des "
                        "notes » en pose une."))
            return
        if current == cond:
            cond = conditions.Condition()
        self._checkpoint(N_("condition d'une note"))
        if track.is_drums:
            atelier.set_hit_condition(self._project, track.uid, clip.key,
                                      target, step, cond)
        else:
            atelier.set_note_condition(self._project, track.uid, clip.key,
                                       int(target), step, cond)
        self._show_clip()
        self.say(tr("%s, pas %d : %s.") % (name, step + 1, cond.label()))

    def _hit_toggled(self, row: str, step: int) -> None:
        """Un clic dans la grille de la batterie."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or not track.is_drums:
            return
        cond = self._brush_condition()
        if cond is not None:
            self._condition_at(track, clip, row, step, cond)
            return
        self._checkpoint(N_("coup de batterie"))
        allume = atelier.toggle_hit(self._project, track.uid, clip.key,
                                    row, step)
        self._show_clip()
        self.say((tr("%s : coup ajouté au pas %d.") if allume else
                  tr("%s : coup retiré au pas %d.")) % (tr(row), step + 1))

    def _note_toggled(self, note: int, step: int) -> None:
        """Un clic dans le clip d'un synthé : une note ajoutée ou retirée."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or track.is_drums:
            return
        cond = self._brush_condition()
        if cond is not None:
            self._condition_at(track, clip, note, step, cond)
            return
        self._checkpoint(N_("note"))
        ajoutee = atelier.toggle_note(self._project, track.uid, clip.key,
                                      note, step)
        self._show_clip()
        self.say((tr("%s : note ajoutée au pas %d.") if ajoutee else
                  tr("%s : note retirée au pas %d."))
                 % (theory.note_to_name(int(note)), step + 1))

    def _note_drawn(self, note: int, step: int, length: int) -> None:
        """Une note tirée à la souris : elle dure ce qu'on a parcouru."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or track.is_drums:
            return
        cond = self._brush_condition()
        if cond is not None:
            self._condition_at(track, clip, note, step, cond)
            return
        self._checkpoint(N_("note"))
        atelier.toggle_note(self._project, track.uid, clip.key, note, step,
                            length=float(max(1, int(length))))
        self._show_clip()
        self.say(tr("%s : note de %d pas posée au pas %d.")
                 % (theory.note_to_name(int(note)), int(length), step + 1))

    #: Le nom de chaque force d'un coup ou d'une note (:data:`atelier.LEVELS`).
    _FORCES = {100: N_("fort"), 70: N_("moyen"), 40: N_("doux")}

    def _hit_accented(self, row: str, step: int) -> None:
        """Un clic droit sur un coup : fort, moyen, doux."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or not track.is_drums:
            return
        self._checkpoint(N_("force d'un coup"))
        force = atelier.accent_hit(self._project, track.uid, clip.key, row,
                                   step)
        if force is None:
            self._drop_checkpoint()
            self.say(tr("Pas de coup à cette case : un clic gauche en pose "
                        "un."))
            return
        self._show_clip()
        self.say(tr("%s, pas %d : coup %s.") % (
            tr(row), step + 1, tr(self._FORCES.get(force, "fort"))))

    def _note_accented(self, note: int, step: int) -> None:
        """Un clic droit sur une note : forte, moyenne, douce."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or track.is_drums:
            return
        self._checkpoint(N_("force d'une note"))
        force = atelier.accent_note(self._project, track.uid, clip.key, note,
                                    step)
        if force is None:
            self._drop_checkpoint()
            self.say(tr("Pas de note à cette case : un clic gauche en pose "
                        "une."))
            return
        self._show_clip()
        self.say(tr("%s, pas %d : jeu %s.") % (
            theory.note_to_name(int(note)), step + 1,
            tr(self._FORCES.get(force, "fort"))))

    def _note_moved(self, note: int, step: int, to_note: int,
                    to_step: int) -> None:
        """Une note tirée dans le rouleau : elle change de place."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or track.is_drums:
            return
        self._checkpoint(N_("note déplacée"))
        moved = atelier.move_note(self._project, track.uid, clip.key, note,
                                  step, to_note, to_step)
        if moved is None:
            self._drop_checkpoint()
            self.say(tr("%s reste où elle était : elle ne peut pas se poser "
                        "là.") % theory.note_to_name(int(note)))
            return
        self._show_clip()
        self.say(tr("%s déplacée : %s, pas %d.") % (
            theory.note_to_name(int(note)),
            theory.note_to_name(int(moved.note)), int(moved.start) + 1))

    def _note_resized(self, note: int, step: int, length: int) -> None:
        """Le bord droit d'une note tiré : elle dure plus, ou moins."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or track.is_drums:
            return
        self._checkpoint(N_("longueur d'une note"))
        resized = atelier.resize_note(self._project, track.uid, clip.key,
                                      note, step, float(length))
        if resized is None:
            self._drop_checkpoint()
            self.say(tr("%s garde sa longueur : elle ne peut pas aller plus "
                        "loin.") % theory.note_to_name(int(note)))
            return
        self._show_clip()
        end = float(resized.start) + float(resized.length)
        self.say(tr("%s : du pas %d au pas %d.") % (
            theory.note_to_name(int(note)), int(resized.start) + 1,
            max(int(resized.start) + 1, int(math.ceil(end)))))

    def _note_forced(self, note: int, step: int, velocity: int) -> None:
        """Une barre de la bande des forces tirée : la force exacte."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or track.is_drums:
            return
        self._checkpoint(N_("force d'une note"))
        force = atelier.set_note_velocity(self._project, track.uid, clip.key,
                                          note, step, velocity)
        if force is None:
            self._drop_checkpoint()
            return
        self._show_clip()
        self.say(tr("%s, pas %d : force %d.") % (
            theory.note_to_name(int(note)), step + 1, force))

    def _key_pressed(self, note: int) -> None:
        """Une touche du clavier du rouleau : la note seule, avec le son de
        la piste. Une écoute en cours n'est pas interrompue pour autant."""
        track = self._track()
        if track is None or track.is_drums or self._project is None:
            return
        if self._listening():
            self.say(tr("L'écoute en cours joue déjà ce son : arrêtez-la "
                        "pour entendre une touche seule."))
            return
        sound = atelier.listen_sounds(self._project).get(
            atelier._part_key(track))
        if sound is None or self.audition(sound, notes=[int(note)]):
            return
        from ...core import render

        self._start_listening(render.render_sound, sound, int(note), 1.2,
                              44100, title=tr("Rendu de la note"))

    def _row_pressed(self, name: str) -> None:
        """Le nom d'une rangée de la batterie : son coup, seul."""
        track = self._track()
        if track is None or not track.is_drums or self._project is None:
            return
        if self._listening():
            self.say(tr("L'écoute en cours joue déjà ce son : arrêtez-la "
                        "pour entendre une touche seule."))
            return
        pattern = rhythm.Pattern(name="", steps=16)
        pattern.add(str(name), rhythm.Step(pos=0, velocity=100))
        parts = atelier.Parts()
        parts.kits[track.uid] = pattern
        self._render(parts, pattern, tr("Rendu du coup"), loop=False)

    # -- l'éditeur de clip --------------------------------------------------- #

    def _wire_clip_view(self, vue) -> None:
        """Branche les gestes d'un rouleau — celui de la page, celui de
        l'éditeur de clip — sur les mêmes gestes de la page."""
        for signal, geste in (
                (vue.hitToggled, self._hit_toggled),
                (vue.noteToggled, self._note_toggled),
                (vue.noteDrawn, self._note_drawn),
                (vue.hitAccented, self._hit_accented),
                (vue.noteAccented, self._note_accented),
                (vue.noteMoved, self._note_moved),
                (vue.noteResized, self._note_resized),
                (vue.noteForced, self._note_forced),
                (vue.keyPressed, self._key_pressed),
                (vue.rowPressed, self._row_pressed)):
            signal.connect(self.guard(geste))

    def _clip_views(self) -> list:
        """Les rouleaux qui montrent le clip choisi : celui de la page, et
        celui de l'éditeur de clip s'il a été ouvert."""
        vues = [self._clip_view]
        if self._clip_editor is not None:
            vues.append(self._clip_editor.view)
        return vues

    def _set_playhead(self, step) -> None:
        """La tête de lecture, dans chaque rouleau."""
        for vue in self._clip_views():
            vue.set_playhead(step)

    def clip_editor(self):
        """L'éditeur de clip — ``None`` tant qu'on ne l'a pas ouvert."""
        return self._clip_editor

    def _open_clip_editor(self) -> None:
        """[Agrandir] : le rouleau du clip choisi, en grand, dans une
        fenêtre à part qui défile et se grossit. Elle suit ce qu'on choisit
        ici ; ses commandes sont celles de la page."""
        editor = self._clip_editor
        if editor is None:
            from ..clipeditor import ClipEditor

            editor = self._clip_editor = ClipEditor(self.window())
            self._wire_clip_view(editor.view)
            for bouton, geste in (
                    (editor.listen_button, self._listen_clip),
                    (editor.loop_button, self._loop_toggled),
                    (editor.context_button, self._context_toggled),
                    (editor.undo_button, self._undo),
                    (editor.redo_button, self._redo),
                    (editor.octave_down_button,
                     lambda: self._shift_octave(-1)),
                    (editor.octave_up_button, lambda: self._shift_octave(1))):
                bouton.clicked.connect(self.guard(geste))
            editor.playRequested.connect(self.guard(self._play_or_stop_clip))
            for index in range(self._brush.count()):
                editor.brush.addItem(self._brush.itemText(index),
                                     self._brush.itemData(index))
            editor.brush.activated.connect(self.guard(self._editor_brush))
            editor.brush.setCurrentIndex(self._brush.currentIndex())
            editor.loop_button.setChecked(self._loop_on)
            editor.context_button.setChecked(
                self._context_button.isChecked())
            editor.set_advanced(self.advanced())
        self._show_clip()
        editor.show()
        editor.raise_()
        editor.activateWindow()

    def _show_in_editor(self, track, clip, rows=None, editable: bool = False,
                        summary: str = "") -> None:
        """Donne à l'éditeur de clip ce que la page montre : le clip
        choisi, ou — sans clip — de quoi le dire."""
        editor = self._clip_editor
        if editor is None:
            return
        if track is None:
            editor.show_clip(None, title=tr("Aucune piste choisie"))
            return
        label = atelier.track_label(track)
        if clip is None:
            editor.show_clip(None, part_color(track.part),
                             title=tr("%s — aucun clip") % label)
            return
        editor.show_clip(
            clip, part_color(track.part), rows, editable=editable,
            title=tr("%s — clip %s, %s") % (
                label, clip.key,
                counted(clip.bars, N_("%d mesure"), N_("%d mesures"))),
            info=summary,
            notes=not track.is_drums and bool(clip.events))

    def _editor_brush(self, index: int) -> None:
        """Le pinceau choisi dans l'éditeur de clip : celui de la page."""
        self._brush.setCurrentIndex(int(index))
        self._brush_changed()

    def _play_or_stop_clip(self) -> None:
        """Espace, dans l'éditeur de clip : arrête ce qui joue, ou écoute
        le clip."""
        player = self.player
        try:
            playing = bool(player is not None and player.is_playing)
        except Exception:               # noqa: BLE001 - un lecteur capricieux
            playing = False
        if playing:
            self._stop()
        else:
            self._listen_clip()

    def _listening(self) -> bool:
        """Une écoute du morceau — clip, section, morceau entier — est-elle
        en cours ? (Une note seule, elle, se laisse remplacer.)"""
        player = self.player
        try:
            return bool(self._heard is not None and player is not None
                        and player.is_playing)
        except Exception:               # noqa: BLE001 - un lecteur capricieux
            return False

    def _drop_checkpoint(self) -> None:
        """Retire l'instantané d'un geste qui n'a rien changé."""
        if self._undo_stack:
            self._undo_stack.pop()
        if self._project is not None:
            self._project.edits = max(0, int(self._project.edits) - 1)
        self._update_undo_buttons()

    def _apply_groove(self) -> None:
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or not track.is_drums:
            return
        groove = self._groove.currentData() or "droit"
        swing = self._swing.value() / 100.0
        self._checkpoint(N_("groove"))
        atelier.groove_clip(self._project, track.uid, clip.key, groove, swing)
        self._show_clip()
        equivalent = rhythm.deluge_swing(groove)
        if equivalent is not None and swing <= 0:
            self.say(tr("Groove appliqué au clip %s. Sur le Deluge : swing "
                        "%s.") % (clip.key, equivalent))
        else:
            self.say(tr("Groove appliqué au clip %s.") % clip.key)

    def _add_euclid(self) -> None:
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or not track.is_drums:
            return
        self._checkpoint(N_("rangée euclidienne"))
        nom = atelier.add_euclid(self._project, track.uid, clip.key,
                                 int(self._pulses.value()),
                                 int(self._steps.value()),
                                 int(self._rotation.value()))
        self._show_clip()
        self.say(tr("Rangée %s ajoutée au clip %s : sur la carte, elle "
                    "reçoit une percussion de votre bibliothèque.")
                 % (nom, clip.key))

    def _vary(self, how: str) -> None:
        track = self._track()
        clip = self._clip()
        if track is None or clip is None:
            return
        if not clip.note_count:
            self.say(tr("Un clip vide ne se varie pas."))
            return
        self._checkpoint(N_("variation du clip"))
        new = atelier.vary_clip(self._project, track.uid, clip.key, how)
        self._clip_key = new.key
        self._fill_clips()
        self.say(tr("Clip %s : « %s » de %s. Écoutez-le, puis placez-le dans "
                    "une section.") % (new.key, tr(how), clip.key)
                 + (self._fill_warning() if how == variation.FILL_ROLL
                    else ""))

    def _new_clip(self) -> None:
        track = self._track()
        if track is None:
            return
        bars = int(self._clip_bars.currentData() or 4)
        self._checkpoint(N_("nouveau clip"))
        clip = atelier.generate_clip(self._project, track.uid, bars=bars,
                                     seed=random.randrange(1 << 30))
        self._clip_key = clip.key
        self._fill_clips()

    def _empty_clip(self) -> None:
        """Un clip sans note, de la longueur choisie, à dessiner."""
        track = self._track()
        if track is None:
            return
        bars = int(self._clip_bars.currentData() or 4)
        self._checkpoint(N_("clip vide"))
        clip = atelier.empty_clip(self._project, track.uid, bars=bars)
        self._clip_key = clip.key
        self._fill_clips()
        self.say(tr("Clip %s, vide : dessinez-le dans la grille, puis "
                    "placez-le dans une section.") % clip.key)

    def _copy_clip(self) -> None:
        """Une copie du clip choisi, à retoucher sans toucher à l'original."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None:
            return
        self._checkpoint(N_("clip dupliqué"))
        copie = atelier.duplicate_clip(self._project, track.uid, clip.key)
        self._clip_key = copie.key
        self._fill_clips()
        self.say(tr("Clip %s : copie de %s. Retouchez-la, l'original ne "
                    "bouge pas.") % (copie.key, clip.key))

    def _double_clip(self) -> None:
        """Le clip deux fois plus long, son contenu répété."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None:
            return
        self._checkpoint(N_("longueur doublée"))
        try:
            atelier.double_clip(self._project, track.uid, clip.key)
        except ValueError as exc:
            self._drop_checkpoint()
            self.say(tr("Clip non doublé : %s.") % exc)
            return
        self._fill_clips()
        self._fill_song()
        self.say(tr("Clip %s : %d mesures, la seconde moitié répète la "
                    "première — variez-la.") % (clip.key, clip.bars))

    def _shift_octave(self, octaves: int) -> None:
        """Toutes les notes du clip une octave plus haut, ou plus bas."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None or track.is_drums:
            return
        self._checkpoint(N_("octave du clip"))
        try:
            moved = atelier.transpose_clip(self._project, track.uid,
                                           clip.key, 12 * int(octaves))
        except ValueError as exc:
            self._drop_checkpoint()
            self.say(tr("Clip non déplacé : %s.") % exc)
            return
        if not moved:
            self._drop_checkpoint()
            return
        self._show_clip()
        self.say((tr("Clip %s : une octave plus haut.") if octaves > 0
                  else tr("Clip %s : une octave plus bas.")) % clip.key)

    def _delete_clip(self) -> None:
        track = self._track()
        clip = self._clip()
        if track is None or clip is None:
            return
        self._checkpoint(N_("clip supprimé"))
        atelier.remove_clip(self._project, track.uid, clip.key)
        self._clip_key = None
        self._fill_clips()
        self._fill_song()

    def _loop_toggled(self, checked: bool) -> None:
        """[En boucle] — dans la barre du morceau, au volet Notes, à l'étape
        Structurer : un seul réglage, que les trois boutons montrent."""
        self._loop_on = bool(checked)
        boutons = [self._loop_button, self._loop_section_button,
                   self._loop_song_button]
        if self._clip_editor is not None:
            boutons.append(self._clip_editor.loop_button)
        for bouton in boutons:
            if bouton.isChecked() != self._loop_on:
                bouton.setChecked(self._loop_on)
        if not self._loop_on and self._looping():
            # Éteindre la boucle pendant qu'elle tourne, c'est l'arrêter.
            self._stop()
        self.say(tr("L'écoute tourne en boucle jusqu'à « Arrêter ».")
                 if self._loop_on else tr("L'écoute joue une fois."))

    def _context_toggled(self, checked: bool) -> None:
        """[Avec le morceau] — au volet Notes et dans l'éditeur de clip :
        un seul réglage."""
        boutons = [self._context_button]
        if self._clip_editor is not None:
            boutons.append(self._clip_editor.context_button)
        for bouton in boutons:
            if bouton.isChecked() != bool(checked):
                bouton.setChecked(bool(checked))
        self.say(tr("Le clip s'écoute avec les autres pistes du morceau.")
                 if checked else tr("Le clip s'écoute seul."))
        self._relisten()

    def _listen_clip(self) -> None:
        track = self._track()
        clip = self._clip()
        if track is not None and clip is not None:
            self._listen_clip_of(track, clip)

    def _listen_clip_of(self, track, clip, seamless: bool = False) -> bool:
        """Le clip — seul, ou avec le morceau si [Avec le morceau] est
        allumé. ``seamless`` : il tourne déjà, et le rendu neuf prend la
        place de l'ancien sans un mot. Rend faux si rien ne part."""
        project = self._project
        if self._context_button.isChecked() and project.sections:
            parts, drums, bars, index = atelier.context_parts(
                project, track.uid, clip.key, section=self._section,
                only=self._only())
            if index >= 0:
                looped = self._render(
                    parts, drums, tr("Rendu du clip"),
                    heard=("clip", track.uid, clip.key, bars * 16),
                    bars=bars, seamless=seamless,
                    audible=lambda uid=track.uid: self._with_track(uid))
                if not seamless:
                    self.say(plural(
                        bars,
                        N_("Clip %s avec le morceau : « %s », %d mesure."),
                        N_("Clip %s avec le morceau : « %s », %d mesures."))
                        % (clip.key, tr(project.sections[index].name), bars)
                        + self._loop_hint(looped))
                return True
        return self._render_clip(track, clip.key, seamless=seamless)

    def _loop_hint(self, looped: bool) -> str:
        """Ce qu'on ajoute au message d'une écoute qui tourne en boucle :
        comment l'arrêter."""
        return " " + tr("En boucle : Espace l'arrête.") if looped else ""

    def _render_clip(self, track, key: str, loop: bool | None = None,
                     seamless: bool = False) -> bool:
        """Le clip seul ; ``loop`` impose ou interdit la boucle, ``None``
        suit [En boucle]. Rend faux si le clip n'a rien à jouer."""
        parts, drums, bars = atelier.clip_parts(self._project, track.uid,
                                                key)
        clip = track.clip(key)
        if clip is None or not clip.note_count:
            self.say(tr("Ce clip est vide : dessinez-y des notes."))
            return False
        looped = self._render(parts, drums, tr("Rendu du clip"),
                              heard=("clip", track.uid, key, bars * 16),
                              bars=bars, loop=loop, seamless=seamless)
        if looped and not seamless:
            self.say(tr("Clip %s en boucle : Espace l'arrête.") % key)
        return True

    # -- la boucle suit ce qu'on change ------------------------------------- #

    def _looping(self) -> bool:
        """Une écoute tourne-t-elle en boucle en ce moment ?"""
        player = self.player
        try:
            return bool(self._heard is not None and self._heard_loop
                        and player is not None and player.is_playing)
        except Exception:               # noqa: BLE001 - un lecteur capricieux
            return False

    def _whole_playing(self) -> bool:
        """Le morceau entier joue-t-il en direct en ce moment ?"""
        return bool(self._live_playing() and self._heard is not None
                    and self._heard[0] == "song")

    def _relisten(self) -> None:
        """À appeler après tout geste qui change ce qu'on entend. Si une
        boucle tourne — ou le morceau entier, en direct —, son rendu sera
        refait un instant après le dernier geste — un curseur qu'on tire ne
        lance qu'un calcul."""
        if self._looping() or self._whole_playing():
            self._relisten_timer.start()

    def _relisten_now(self) -> None:
        """Refait le rendu de la boucle en cours — ou du morceau entier qui
        joue en direct — et l'échange en place."""
        try:
            if getattr(self.ctx, "closed", False) or not (
                    self._looping() or self._whole_playing()):
                return
            project, heard = self._project, self._heard
            if project is None:
                self._stop()
                return
            if heard[0] == "song":
                # Seules les pistes qui ont changé se refont
                # (:class:`atelier.SongTracks`) ; la lecture ne bouge pas.
                suite = self._listen_whole(seamless=True)
            elif heard[0] == "clip":
                track = project.track(heard[1])
                clip = track.clip(heard[2]) if track is not None else None
                suite = clip is not None and self._listen_clip_of(
                    track, clip, seamless=True)
            else:
                suite = 0 <= heard[1] < len(project.sections) \
                    and self._listen_bars(heard[1], tr("Rendu de la section"),
                                          seamless=True)
            if not suite:
                # Plus rien à faire tourner : un clip vidé, une section
                # dont toutes les pistes sont muettes.
                self._stop()
        except Exception:               # noqa: BLE001 - l'écoute n'est pas vitale
            log.exception("boucle non rafraîchie")

    def _stop_section_loop(self) -> None:
        """Les sections changent de place ou de nombre : une section qui
        tournait en boucle n'est plus celle qu'on croit."""
        if self._heard is not None and self._heard[0] == "section":
            self._stop()

    def hideEvent(self, event) -> None:  # noqa: N802 - API Qt
        # Quitter l'atelier arrête sa boucle : elle tournerait sans fin sous
        # une autre page, loin de son bouton d'arrêt.
        try:
            if self._built and self._looping():
                self._stop()
        except Exception as exc:        # noqa: BLE001
            log.debug("boucle non arrêtée en quittant l'atelier : %s", exc)
        super().hideEvent(event)

    def _clip_to_midi(self) -> None:
        """Le clip choisi dans un fichier MIDI, hors de la carte."""
        track = self._track()
        clip = self._clip()
        if track is None or clip is None:
            return
        chosen, _f = QFileDialog.getSaveFileName(
            self, tr("Exporter le clip"),
            "%s %s.mid" % (tr(track.part), clip.key),
            tr("Fichier MIDI (*.mid)"))
        if not chosen:
            return
        from pathlib import Path

        from ...core import midifile

        bpm = self._project.style.tempo()
        if track.is_drums:
            midifile.pattern_to_midi(Path(chosen), clip.pattern, None, bpm)
        else:
            midifile.parts_to_midi(Path(chosen),
                                   {track.part: list(clip.events)}, bpm)
        self.say(tr("Clip exporté : %s") % Path(chosen).name)

    def _import_midi_clip(self) -> None:
        """Un fichier MIDI devient un clip neuf de la piste choisie — une
        ligne de basse faite dans le DAW, un rythme téléchargé."""
        track = self._track()
        if track is None or self._project is None:
            self.say(tr("Choisissez d'abord une piste."))
            return
        chosen, _f = QFileDialog.getOpenFileName(
            self, tr("Importer un clip MIDI"), "",
            tr("Fichier MIDI (*.mid *.midi)"))
        if not chosen:
            return
        from pathlib import Path

        from ...core import midifile

        try:
            data = midifile.read_midi(Path(chosen))
        except (OSError, ValueError) as exc:
            self.say(tr("Fichier MIDI illisible : %s") % exc)
            return
        choices = atelier.midi_choices(data, drums=track.is_drums)
        if not choices:
            self.say(tr("Ce fichier MIDI n'a aucune note."))
            return
        index = choices[0][0]
        if len(choices) > 1:
            labels = [plural(count, N_("%s — %d note"),
                             N_("%s — %d notes")) % (name, count)
                      for _i, name, count in choices]
            label, ok = QInputDialog.getItem(
                self, tr("Importer un clip MIDI"),
                tr("La piste du fichier à reprendre dans « %s » :")
                % atelier.track_label(track), labels, 0, False)
            if not ok:
                return
            index = choices[labels.index(label)][0]
        self._checkpoint(N_("clip MIDI importé"))
        try:
            clip, dropped = atelier.import_midi_clip(self._project, track.uid,
                                                     data, index)
        except ValueError as exc:
            self._drop_checkpoint()
            self.say(tr("Rien à importer : %s.") % exc)
            return
        self._clip_key = clip.key
        self._fill_clips()
        message = plural(clip.note_count,
                         N_("Clip %s : %d note sur %s, depuis %s."),
                         N_("Clip %s : %d notes sur %s, depuis %s.")) % (
            clip.key, clip.note_count,
            counted(clip.bars, N_("%d mesure"), N_("%d mesures")),
            Path(chosen).name)
        if dropped:
            message += " " + counted(
                dropped,
                N_("%d laissée de côté : sans rôle de batterie, ou au-delà "
                   "de seize mesures."),
                N_("%d laissées de côté : sans rôle de batterie, ou au-delà "
                   "de seize mesures."))
        self.say(message)

    # -- jouer sur le Deluge --------------------------------------------- #

    def _toggle_live(self) -> None:
        link = getattr(self.ctx, "link", None)
        if not self._live_button.isChecked():
            if link is not None:
                link.stop_playing()
            self._live_timer.stop()
            self.say(tr("Le clip ne joue plus sur le Deluge."))
            return
        track = self._track()
        clip = self._clip()
        if link is None or not link.is_connected:
            self._live_button.setChecked(False)
            self.say(tr("Le Deluge n'est pas connecté : branchez-le en USB, "
                        "puis connectez-le depuis les réglages."))
            return
        if track is None or clip is None:
            self._live_button.setChecked(False)
            return
        notes, steps = atelier.live_notes(self._project, track.uid, clip.key,
                                          kit_root=self._kit_root())
        running = link.transport.snapshot()[0]
        if not link.play_synced(notes, steps, loops=0,
                                bpm=self._project.style.tempo()):
            self._live_button.setChecked(False)
            self.say(tr("Le clip ne part pas sur le Deluge : rien à jouer."))
            return
        self._live_timer.start()
        if running:
            self.say(tr("Le clip part au début de sa prochaine boucle, calé "
                        "sur la mesure du Deluge (canal %d).") % link.channel)
        else:
            self.say(tr("Le Deluge est à l'arrêt : le clip joue au tempo du "
                        "morceau (canal %d). Lancez la lecture sur la "
                        "machine pour le caler sur sa mesure.")
                     % link.channel)

    def _watch_live(self) -> None:
        link = getattr(self.ctx, "link", None)
        if link is None or not link.is_playing:
            self._live_timer.stop()
            if self._live_button.isChecked():
                self._live_button.setChecked(False)
                self.say(tr("Le clip s'est arrêté sur le Deluge."))

    def _kit_root(self) -> int:
        try:
            from ...core import midifollow

            settings = midifollow.read_settings(self.sd) if self.sd else None
            return int(settings.kit_root_note) if settings else 36
        except Exception:            # noqa: BLE001 - l'usine : 36
            return 36

    # -- la structure ------------------------------------------------------ #

    def _fill_song(self) -> None:
        project = self._project
        if project is None:
            self._matrix.set_project([], [])
            self._matrix.set_previews({})
            self._song_zone.set_notes([])
            self._song_origin.setText("")
            self._song_summary.setText("")
            self._fit_grid()
            self._fill_mix()
            return
        tracks = [(t.uid, atelier.track_label(t), part_color(t.part),
                   self._track_detail(t)) for t in project.tracks]
        sections = [(tr(s.name), s.bars, dict(s.cells))
                    for s in project.sections]
        existing = {(t.uid, c.key): True for t in project.tracks
                    for c in t.clips if c.existing is not None}
        if self._section >= len(project.sections):
            self._section = max(0, len(project.sections) - 1)
        self._matrix.set_project(tracks, sections, self._section, existing)
        self._matrix.set_track(self._uid)
        self._fill_previews()
        nombre = len(project.sections)
        if nombre == 1:
            mesures = int(project.sections[0].bars)
            notes = [plural(mesures, N_("boucle de %d mesure"),
                            N_("boucle de %d mesures")) % mesures]
        else:
            notes = [self._duration_text(project)] if nombre else []
        notes.append(plural(nombre, N_("%d section"), N_("%d sections"))
                     % nombre)
        self._song_zone.set_notes(notes)
        self._fit_grid()
        self._fill_mix()
        if project.song_rel:
            self._song_origin.setText(tr(
                "Projet tiré de « %s ». L'étape Sortir en écrit une nouvelle "
                "version — vos retouches, vos pistes, vos clips et vos "
                "sections neuves — ; l'original reste tel quel.")
                % project.song_name)
        else:
            self._song_origin.setText(tr(
                "Un morceau neuf, en %s, %s. À l'étape Sortir, « Écrire le "
                "morceau » en fait un morceau du Deluge, sections et "
                "arrangement compris.") % (
                genres_mod.genre(project.style.genre).label,
                theory.note_to_name(project.style.root, with_octave=False)
                + " " + tr(project.style.scale)))
        self._show_section()

    def _fill_previews(self) -> None:
        """Les notes de chaque clip, en miniature, pour la grille du
        morceau : la position et la durée en fraction du clip, la hauteur de
        0 (la plus grave du clip) à 1 — une rangée par son pour une
        batterie."""
        project = self._project
        notes: dict[tuple[int, str], list] = {}
        mesures: dict[tuple[int, str], int] = {}
        for track in (project.tracks if project is not None else []):
            for clip in track.clips:
                cle = (track.uid, clip.key)
                pas = float(max(1, clip.steps))
                mesures[cle] = int(clip.bars)
                if clip.pattern is not None:
                    rangees = [n for n, coups in clip.pattern.tracks.items()
                               if coups]
                    haut = float(max(1, len(rangees) - 1))
                    notes[cle] = [
                        (float(coup.pos) / pas, rang / haut, 0.5 / pas)
                        for rang, nom in enumerate(rangees)
                        for coup in clip.pattern.tracks[nom]]
                elif clip.events:
                    hauteurs = [int(e.note) for e in clip.events]
                    bas = min(hauteurs)
                    etendue = float(max(1, max(hauteurs) - bas))
                    notes[cle] = [
                        (float(e.start) / pas, (int(e.note) - bas) / etendue,
                         float(e.length) / pas) for e in clip.events]
                else:
                    notes[cle] = []
        self._matrix.set_previews(notes, mesures)

    def _duration_text(self, project) -> str:
        from ...core.units import human_duration

        seconds = project.bars * 4 * 60.0 / project.style.tempo()
        return plural(project.bars, N_("%d mesure, %s"),
                      N_("%d mesures, %s")) % (project.bars,
                                               human_duration(seconds))

    def _show_section(self) -> None:
        project = self._project
        if project is None or not project.sections:
            self._section_name.setText("")
            self._song_summary.setText("")
            self._update_actions()
            return
        section = project.sections[self._section]
        self._section_name.blockSignals(True)
        self._section_name.setText(tr(section.name))
        self._section_name.blockSignals(False)
        self._section_bars.blockSignals(True)
        self._section_bars.setValue(int(section.bars))
        self._section_bars.blockSignals(False)
        self._song_summary.setText(plural(
            len(project.sections), N_("%d section — %s, à %g BPM."),
            N_("%d sections — %s, à %g BPM.")) % (
            len(project.sections), self._duration_text(project),
            project.style.tempo()))
        self._update_actions()

    def _section_clicked(self, index: int) -> None:
        self._section = int(index)
        self._matrix.set_current(self._section)
        self._show_section()

    def _cell_opened(self, index: int, uid: int) -> None:
        """Un clic sur une case, hors de l'étape Structurer : son clip
        s'ouvre dans le plan de travail, au volet Notes."""
        project = self._project
        track = project.track(uid) if project else None
        if track is None or not 0 <= int(index) < len(project.sections):
            return
        self._section = int(index)
        self._matrix.set_current(self._section)
        self._show_section()
        cle = project.sections[self._section].cells.get(uid)
        if cle is None or track.clip(cle) is None:
            self.say(tr("%s ne joue rien dans « %s » : l'étape Structurer y "
                        "place un clip.") % (
                atelier.track_label(track),
                tr(project.sections[self._section].name)))
            return
        self.open_clip(uid, cle)

    def _cell_clicked(self, index: int, uid: int) -> None:
        project = self._project
        track = project.track(uid) if project else None
        if track is None:
            return
        self._section = int(index)
        section = project.sections[self._section]
        keys = [c.key for c in track.clips] + [None]
        current = section.cells.get(uid)
        following = keys[(keys.index(current) + 1) % len(keys)] \
            if current in keys else keys[0]
        self._checkpoint(N_("case de la structure"))
        atelier.set_cell(project, self._section, uid, following)
        self._fill_song()

    def cell_menu(self, index: int, uid: int) -> QMenu | None:
        """Le menu d'une case de la grille : chaque clip de la piste, le
        silence, et le chemin vers le clip joué.

        Le clic gauche fait tourner les clips un à un ; avec quatre clips,
        retrouver le premier demandait quatre clics et autant d'écoutes. Ici
        on choisit.
        """
        project = self._project
        track = project.track(uid) if project else None
        if track is None or not 0 <= int(index) < len(project.sections):
            return None
        current = project.sections[int(index)].cells.get(uid)
        menu = QMenu(self)
        for clip in track.clips:
            origin = tr(clip.origin)
            if clip.parent:
                origin = tr("%s de %s") % (origin, clip.parent)
            action = menu.addAction("%s — %s, %s" % (
                clip.key, origin,
                counted(clip.bars, N_("%d mesure"), N_("%d mesures"))))
            action.setCheckable(True)
            action.setChecked(clip.key == current)
            action.triggered.connect(self.guard(
                lambda _c=False, k=clip.key: self._set_cell(index, uid, k)))
        silence = menu.addAction(tr("Silence"))
        silence.setCheckable(True)
        silence.setChecked(current is None)
        silence.triggered.connect(self.guard(
            lambda _c=False: self._set_cell(index, uid, None)))
        if current is not None:
            menu.addSeparator()
            voir = menu.addAction(tr("Ouvrir le clip %s dans le plan de "
                                     "travail") % current)
            voir.triggered.connect(self.guard(
                lambda _c=False: self.open_clip(uid, current)))
        return menu

    def _cell_menu(self, index: int, uid: int, where) -> None:
        """Un clic droit sur une case de la grille."""
        menu = self.cell_menu(index, uid)
        if menu is None:
            return
        self._section = int(index)
        self._matrix.set_current(self._section)
        self._show_section()
        menu.exec(where)
        menu.deleteLater()

    def _set_cell(self, index: int, uid: int, key) -> None:
        """La piste joue le clip ``key`` dans la section — ou s'y tait."""
        project = self._project
        if project is None or not 0 <= int(index) < len(project.sections):
            return
        if project.sections[int(index)].cells.get(uid) == key:
            return
        self._section = int(index)
        self._checkpoint(N_("case de la structure"))
        atelier.set_cell(project, self._section, uid, key)
        self._fill_song()

    def open_clip(self, uid: int, key: str) -> None:
        """Montre un clip au volet Notes de l'étape Développer, sa piste
        choisie."""
        project = self._project
        track = project.track(uid) if project else None
        if track is None or track.clip(key) is None:
            return
        self._uid, self._clip_key = uid, key
        self._forget_variants()
        self._fill_tracks()
        self.show_step(CLIPS)

    def _rename_section(self) -> None:
        project = self._project
        if project is None or not project.sections:
            return
        text = self._section_name.text().strip()
        if text:
            section = project.sections[self._section]
            if text != tr(section.name):
                self._checkpoint(N_("nom de section"), coalesce=True)
                section.name = text
                from ...core import sketch

                section.kind = sketch.section_kind(text)
            self._fill_song()

    def _resize_section(self) -> None:
        project = self._project
        if project is None or not project.sections:
            return
        if int(self._section_bars.value()) \
                != project.sections[self._section].bars:
            self._checkpoint(N_("durée de section"), coalesce=True)
        project.sections[self._section].bars = int(self._section_bars.value())
        self._fill_song()
        self._update_hero()

    def _add_section(self) -> None:
        if self._project is None:
            return
        name, ok = QInputDialog.getText(
            self, tr("Ajouter une section"),
            tr("Nom de la section (elle reprend les clips de la section "
               "choisie) :"), QLineEdit.EchoMode.Normal, tr("Refrain"))
        if not ok or not name.strip():
            return
        index = self._section + 1 if self._project.sections else 0
        self._checkpoint(N_("section ajoutée"))
        self._stop_section_loop()
        atelier.add_section(self._project, name.strip(), bars=16,
                            index=index)
        if self._project.sections and index > 0:
            # Reprend les clips de la section choisie, pas de la précédente
            # dans la liste : c'est celle qu'on regarde.
            self._project.sections[index].cells = dict(
                self._project.sections[self._section].cells)
        self._section = index
        self._fill_song()
        self._update_hero()

    def _copy_section(self) -> None:
        """La section choisie, en double, juste après elle."""
        project = self._project
        if project is None or not 0 <= self._section < len(project.sections):
            return
        self._checkpoint(N_("section dupliquée"))
        self._stop_section_loop()
        try:
            self._section = atelier.duplicate_section(project, self._section)
        except ValueError as exc:
            self._drop_checkpoint()
            self.say(tr("Section non dupliquée : %s.") % exc)
            return
        self._fill_song()
        self._update_hero()
        section = project.sections[self._section]
        self.say(plural(section.bars,
                        N_("« %s » : la copie, %d mesure, les mêmes clips. "
                           "Changez-y ce qui doit varier."),
                        N_("« %s » : la copie, %d mesures, les mêmes clips. "
                           "Changez-y ce qui doit varier."))
                 % (tr(section.name), section.bars))

    def _remove_section(self) -> None:
        if self._project is None or not self._project.sections:
            return
        self._checkpoint(N_("section retirée"))
        self._stop_section_loop()
        atelier.remove_section(self._project, self._section)
        self._section = max(0, self._section - 1)
        self._fill_song()
        self._update_hero()

    def _move_section(self, offset: int) -> None:
        if self._project is None:
            return
        self._checkpoint(N_("section déplacée"))
        self._stop_section_loop()
        self._section = atelier.move_section(self._project, self._section,
                                             offset)
        self._fill_song()

    def _default_structure(self) -> None:
        if self._project is None:
            return
        self._checkpoint(N_("structure du genre"))
        self._stop_section_loop()
        if self._project.song_rel:
            kept = [s for s in self._project.sections
                    if s.existing is not None]
            self._project.sections = kept + [
                s for s in atelier.default_sections(self._project)]
        else:
            self._project.sections = atelier.default_sections(self._project)
        self._section = 0
        self._refresh()
        self.say(tr("Structure du genre : %d sections, les variations "
                    "qu'elles appellent ajoutées aux pistes.")
                 % len(self._project.sections))

    def _listen_section(self) -> None:
        if self._project is None:
            return
        if not 0 <= self._section < len(self._project.sections):
            return
        if not self._listen_bars(self._section, tr("Rendu de la section")):
            return
        section = self._project.sections[self._section]
        mesures = min(8, int(section.bars))
        self.say((tr("Écoute de la première mesure de « %s ».")
                  % tr(section.name) if mesures == 1 else
                  tr("Écoute des %d premières mesures de « %s ».")
                  % (mesures, tr(section.name)))
                 + self._loop_hint(self._loop_on))

    def _listen_bars(self, index: int, title: str,
                     seamless: bool = False) -> bool:
        """Le début de la section ``index``, les pistes qui s'entendent
        seulement. Rend faux — après l'avoir dit — si rien n'y sonne."""
        project = self._project
        parts, drums, bars = atelier.section_parts(project, index,
                                                   only=self._only())
        if not self._heard_in(parts):
            muted = bool(atelier.sounding_tracks(
                atelier.section_parts(project, index)[0]))
            # En direct, une boucle dont tout est coupé continue en silence
            # — et suit quand même ce qu'on change : rendue à l'écoute, une
            # piste y jouera son son du moment.
            if not (muted and seamless and self._live_playing()):
                self.say(tr("Les pistes de cette section sont muettes : "
                            "rendez-en une à l'écoute.") if muted
                         else tr("Cette section ne joue aucun clip."))
                return False
        self._render(parts, drums, title,
                     heard=("section", int(index), bars * 16), bars=bars,
                     seamless=seamless, audible=self._audible)
        return True

    def _listen_song(self) -> None:
        """La touche d'écoute de la barre du morceau : la section choisie
        dans la grille, les pistes qui s'entendent — en boucle si la boucle
        est allumée."""
        if self._project is None:
            self._listen_chords()
        else:
            self._listen_section()

    def _listen(self) -> None:
        """La touche Espace : ce que la vue affichée a de plus parlant — le
        son ou le clip de la piste à l'étape Développer, la section choisie
        ailleurs."""
        step = self._tabs.currentIndex()
        if step == SONS:
            self._listen_sound()
        elif step == CLIPS:
            self._listen_clip()
        else:
            self._listen_song()

    # -- écouter --------------------------------------------------------- #

    def _can_live(self) -> bool:
        """L'écoute en direct est-elle possible ? Il y faut un moteur qui
        tient le temps réel — ses boucles compilées (:func:`mixer.live`) —
        et une sortie qui sait jouer une source ; sinon le passage se
        calcule avant de se jouer, et sonne pareil."""
        return bool(not self._live_refused and mixer.live() and callable(
            getattr(self.player, "play_source", None)))

    def _only(self):
        """Les pistes à **rendre** pour une écoute : toutes en direct — le
        moteur fait taire celles qu'on coupe, sans rien recalculer —,
        sinon celles qui s'entendent."""
        return None if self._can_live() else self._audible()

    def _live_playing(self) -> bool:
        """Le moteur joue-t-il en ce moment ? :meth:`_play_tracks` le dit,
        :meth:`_end_playback` le dédit — à l'arrêt, ou quand la lecture a
        fini d'elle-même."""
        return self._live

    def _send_mix(self) -> None:
        """Donne au moteur le mixage du morceau — ou celui de la proposition
        du guide qu'on écoute —, et ce qui s'y entend : il le prend à sa
        tranche de calcul suivante."""
        if self._engine is None or self._project is None:
            return
        rule = self._heard_rule
        mix = self._preview_mix if self._preview_mix is not None \
            else self._project.mix
        # Le niveau fort de chaque piste sur le morceau entier, s'il est
        # mesuré : une section règle sa colle et sa dynamique comme l'export.
        measure = self._song_measure
        self._engine.set_refs(measure.refs if measure is not None else None)
        # Le mixage et ce qu'on entend (partie D) — la machine ou le
        # fichier, l'écoute de contrôle, le niveau égal d'une comparaison —,
        # d'un seul coup.
        self._engine.set_listening(
            mix, audible=rule() if rule is not None else None,
            source=self._live_source, listen=self._listen_mode,
            check=self._check, match=self._match_db())

    def _render(self, parts: dict, drums, title: str, heard=None,
                bars: int = 0, loop: bool | None = None,
                seamless: bool = False, project=None, audible=None,
                cache: dict | None = None) -> bool:
        """Rend des parties et une batterie du morceau, puis les joue. Rend
        vrai si l'écoute tournera en boucle.

        ``heard`` dit ce qu'on écoute, pour la tête de lecture ; ``bars`` sa
        durée musicale : avec elle, le rendu peut tourner en boucle, en
        mesure. ``loop`` impose ou interdit la boucle ; ``None`` suit le
        bouton [En boucle]. ``seamless`` : une boucle tourne déjà, et ce
        rendu la remplace sans l'interrompre. ``project`` : une copie du
        projet — celle où le guide a posé une correction — dont viennent
        alors les sons et le mixage. ``audible`` : une fonction qui dit, à
        chaque geste, les pistes qui s'entendent (``None`` : tout ce qui
        est rendu) — elle ne sert qu'en direct, où tout est rendu.
        """
        # Une autre écoute : la proposition de mixage qu'on comparait est
        # lâchée (:meth:`_listen_mix_fix` la repose après, si c'est elle).
        self._set_preview(None)
        project = project if project is not None else self._project
        # Le rendu part dans un fil, et l'on continue de dessiner pendant
        # qu'il calcule : le passage emporte ses propres notes, ses motifs,
        # ses sons, des kits dont ni les rangées ni le volume ne bougeront
        # sous lui, l'automation des clips (:func:`atelier.passage`).
        passage = atelier.passage(project, parts, bars)
        tempo = passage.bpm
        looped = bool(self._loop_on if loop is None else loop) and bars > 0
        sd = self.sd if self.ctx.has_card else None
        cache = cache if cache is not None else self._render_cache
        if self._can_live():
            # En direct : les pistes brutes vont au moteur, qui les mêle
            # pendant qu'on écoute.
            self._start_listening(
                _render_tracks, passage, sd, int(bars) if looped else 0,
                cache, title=title, heard=heard, bpm=tempo,
                loop=looped, seamless=seamless and looped,
                live=(passage.source, audible))
        else:
            # Calculé d'avance, avec le mixage du projet — en copie.
            self._start_listening(
                _render_mix, passage, copy.deepcopy(project.mix), sd,
                int(bars) if looped else 0, cache,
                title=title, heard=heard, bpm=tempo, loop=looped,
                seamless=seamless and looped)
        return looped

    def _start_listening(self, fn, *args, title: str, heard=None,
                         bpm: float = 0.0, loop: bool = False,
                         seamless: bool = False, live=None,
                         start: int = 0) -> None:
        """Lance un rendu hors du fil de l'interface ; lui seul jouera.

        Chaque écoute prend un numéro. Un rendu qui arrive avec un numéro
        dépassé — une autre écoute demandée entre-temps, ou [Arrêter] —
        est jeté : avant, il partait une seconde après qu'on l'avait
        arrêté, et deux écoutes demandées coup sur coup se marchaient
        dessus. ``live`` : le rendu donne des pistes brutes pour le moteur
        (:meth:`_play_tracks`), pas un son fini. ``start`` : la trame du
        morceau où l'écoute commence — le morceau entier, depuis une
        section.
        """
        self._listen_serial += 1
        serial = self._listen_serial
        self._cancel_render()
        self._relisten_timer.stop()
        if live is None:
            done = lambda audio, n=serial, h=heard, b=bpm, o=loop, \
                s=seamless, d=start: self._play_audio(  # noqa: E731
                    audio, n, h, b, o, s, d)
        else:
            done = lambda tracks, n=serial, h=heard, b=bpm, o=loop, \
                s=seamless, v=live, d=start: self._play_tracks(  # noqa: E731
                    tracks, n, h, b, o, s, v, d)
        self._listen_worker = self.run(
            fn, *args, on_result=self.guard(done),
            on_error=self.guard(
                lambda message, n=serial: self._listen_failed(message, n)),
            title=title, quiet=seamless)

    def _play_tracks(self, result, serial: int, heard, bpm: float,
                     loop: bool, seamless: bool, live: tuple,
                     start: int = 0) -> None:
        """Les pistes brutes d'une écoute en direct : elles vont au moteur,
        que le lecteur tire. Une boucle de la même longueur qui tourne déjà
        garde sa mesure — les pistes neuves prennent la place des
        anciennes. ``start`` : la trame où le moteur commence."""
        if serial != self._listen_serial:
            return                      # une écoute dépassée
        self._listen_worker = None
        # Les pistes recalculées sont là : le volet Tranche ne l'annonce
        # plus.
        pane = getattr(self, "_strip_pane", None)
        if pane is not None:
            pane.set_busy(False)
        if self.player is None:
            self.say(tr("Aucune sortie audio disponible."))
            return
        if result is None:
            self.say(tr("Rien à écouter ici."))
            return
        tracks, frames = result
        source, rule = live
        engine = self._engine
        if engine is None:
            engine = self._engine = mixer.Engine()
        # Le morceau entier recalculé pendant qu'il joue : la lecture garde
        # sa place, même si la queue d'une piste l'a rallongé.
        whole = bool(seamless and not loop and self._whole_playing())
        same = whole or bool(seamless and loop and self._live_playing()
                             and self._looping()
                             and engine.frames() == frames)
        try:
            position = engine.position() if whole else 0
            engine.load(tracks, frames, loop, bpm, keep=same)
            if whole:
                if engine.position() != position:
                    engine.seek(min(position, frames))
            elif start:
                engine.seek(start)
            self._live_source, self._heard_rule = source, rule
            self._send_mix()
            if not same:
                self.player.set_volume(self.ctx.settings.preview_volume)
                if not self.player.play_source(engine, 44100):
                    # La sortie ne sait pas jouer une source : le passage se
                    # calcule, puis se joue — et l'on ne le lui redemande
                    # pas.
                    self._live_refused = True
                    if start:
                        tracks = {uid: audio[start:]
                                  for uid, audio in tracks.items()}
                    self._start_listening(
                        _bounce, tracks, copy.deepcopy(self._project.mix),
                        frames - start, bpm,
                        rule() if rule is not None else None,
                        source, loop, title=tr("Mixage du passage"),
                        heard=heard, bpm=bpm, loop=loop, start=start)
                    return
        except Exception as exc:     # noqa: BLE001
            log.debug("lecture impossible : %s", exc)
            self.say(tr("Lecture impossible : %s") % exc)
            return
        if not same:
            self._end_playback()
        self._live = True
        self._meter_timer.start()
        if heard is not None and bpm > 0 and not whole:
            self._heard, self._heard_bpm = heard, float(bpm)
            self._heard_loop = bool(loop)
            self._heard_start = start / 44100.0
            self._play_timer.start()

    def _cancel_render(self) -> None:
        """Demande au rendu en cours de s'arrêter : son résultat ne servira
        pas."""
        worker, self._listen_worker = self._listen_worker, None
        if worker is None:
            return
        try:
            worker.cancel()
        except RuntimeError:            # le fil a fini, Qt l'a déjà rendu
            pass

    def _listen_failed(self, message: str, serial: int) -> None:
        if serial == self._listen_serial:
            self._listen_worker = None
            pane = getattr(self, "_strip_pane", None)
            if pane is not None:
                pane.set_busy(False)
            self.say(tr("Rendu impossible : %s") % message)

    def _play_audio(self, audio, serial: int | None = None, heard=None,
                    bpm: float = 0.0, loop: bool = False,
                    seamless: bool = False, start: int = 0) -> None:
        if serial is not None and serial != self._listen_serial:
            return                      # une écoute dépassée
        self._listen_worker = None
        if self.player is None:
            self.say(tr("Aucune sortie audio disponible."))
            return
        if audio is None:
            self.say(tr("Rien à écouter ici."))
            return
        try:
            self.player.set_volume(self.ctx.settings.preview_volume)
            # Une boucle qui tourne déjà garde sa mesure : le nouveau rendu
            # prend la place de l'ancien au même échantillon, quand la
            # sortie sait le faire et que la durée n'a pas changé.
            echange = getattr(self.player, "replace_array", None)
            en_place = bool(seamless and loop and self._looping()
                            and callable(echange) and echange(audio, 44100))
            if not en_place:
                self.player.play_array(audio, 44100, loop=bool(loop))
        except Exception as exc:     # noqa: BLE001
            log.debug("lecture impossible : %s", exc)
            self.say(tr("Lecture impossible : %s") % exc)
            return
        if not en_place:
            self._end_playback()
        if heard is not None and bpm > 0:
            self._heard, self._heard_bpm = heard, float(bpm)
            self._heard_loop = bool(loop)
            self._heard_start = start / 44100.0
            self._play_timer.start()

    def _follow_playback(self) -> None:
        """La tête de lecture suit ce qu'on entend — dans la grille du clip,
        ou dans la colonne de la section ; d'une section à l'autre, quand
        c'est le morceau entier."""
        try:
            if getattr(self.ctx, "closed", False):
                self._play_timer.stop()
                return
            player, heard = self.player, self._heard
            if heard is None or player is None or not player.is_playing:
                self._end_playback()
                return
            steps = (player.position() + self._heard_start) \
                / (60.0 / self._heard_bpm / 4.0)
            total = max(1, int(heard[-1]))
            if steps >= total and not self._heard_loop:
                # La dernière mesure est passée : il ne reste que la queue
                # du son.
                self._set_playhead(None)
                self._matrix.set_playing(None)
                self._song_bar.set_position("")
                return
            self._song_bar.set_position(self._position_text(
                steps % total if self._heard_loop else steps))
            if heard[0] == "clip":
                _kind, uid, key, _total = heard
                clip = self._clip()
                if clip is not None and (self._uid, self._clip_key) \
                        == (uid, key):
                    self._set_playhead(steps % clip.steps)
                else:
                    self._set_playhead(None)
            elif heard[0] == "song":
                self._matrix.set_playing(*self._song_place(steps))
            else:
                self._matrix.set_playing(heard[1], (steps % total) / total)
        except Exception as exc:     # noqa: BLE001 - un repère, rien de plus
            log.debug("tête de lecture non suivie : %s", exc)

    def _end_playback(self) -> None:
        """Plus rien ne joue : les têtes de lecture s'effacent, et le moteur
        n'est plus tiré (il garde ses pistes pour l'écoute suivante)."""
        self._play_timer.stop()
        self._meter_timer.stop()
        self._rest_meters()
        self._live = False
        pane = getattr(self, "_strip_pane", None)
        if pane is not None:
            pane.set_busy(False)
        self._heard = None
        self._heard_start = 0.0
        self._set_playhead(None)
        self._matrix.set_playing(None)
        self._song_bar.set_position("")

    @staticmethod
    def _position_text(steps: float) -> str:
        """Où en est l'écoute, pour l'afficheur de la barre du morceau :
        « mesure . temps . double croche », comptés de 1."""
        pas = int(steps)
        return "%d . %d . %d" % (pas // 16 + 1, pas % 16 // 4 + 1,
                                 pas % 4 + 1)

    def _song_place(self, steps: float) -> tuple[int, float]:
        """La section du morceau où tombe le pas ``steps``, et sa place
        dans cette section, de 0 à 1."""
        sections = self._project.sections
        for index, section in enumerate(sections):
            length = int(section.bars) * 16
            if steps < length or index == len(sections) - 1:
                return index, min(max(steps / max(1, length), 0.0), 1.0)
            steps -= length
        return 0, 0.0

    def _listen_whole(self, seamless: bool = False) -> bool:
        """[Morceau entier] : le morceau, du début de la section choisie
        jusqu'à sa fin. Ses pistes se calculent une fois — elles restent
        sur le disque —, puis le moteur les mêle en direct : la console et
        la sortie se règlent en l'écoutant ; un réglage de la machine
        recalcule sa piste en fond (``seamless``), et la piste neuve prend
        la place de l'ancienne sans que la lecture bouge. Rend ``False``
        quand rien ne sonne."""
        project = self._project
        if project is None or not project.sections:
            return False
        if not seamless:
            self._set_preview(None)
        passage = atelier.song_passage(project)
        if not passage.tracks:
            self.say(tr("Rien ne sonne dans ce morceau : placez des clips "
                        "dans ses sections, ou rendez une piste à "
                        "l'écoute."))
            return False
        start = atelier.section_frames(project, self._section)
        heard = ("song", int(self._section), int(passage.bars) * 16)
        if seamless and self._heard is not None:
            heard = self._heard
        sd = self.sd if self.ctx.has_card else None
        title = tr("Rendu du morceau entier")
        if self._can_live():
            self._start_listening(
                _whole_tracks, self._song_tracks, passage, sd, title=title,
                heard=heard, bpm=passage.bpm, seamless=seamless,
                live=(passage.source, self._audible), start=start)
            if seamless:
                return True
        else:
            self._start_listening(
                _whole_bounce, self._song_tracks, passage,
                copy.deepcopy(project.mix), sd, self._audible(), start,
                title=title, heard=heard, bpm=passage.bpm, start=start)
        section = project.sections[self._section]
        self.say(tr("Écoute du morceau entier, depuis « %s ». Espace "
                    "l'arrête.") % tr(section.name))
        return True

    def release_audio(self) -> None:
        """À la fermeture de l'application : l'écoute s'arrête, le moteur
        lâche ses pistes, et celles du morceau entier rendent leurs
        fichiers au dossier temporaire."""
        self._stop()
        self._drop_measure()
        if self._engine is not None:
            self._engine.load({}, 0, False, 120.0)
        self._song_tracks.close()
        if self._clip_editor is not None:
            self._clip_editor.close()

    def _stop(self) -> None:
        # Un rendu encore en calcul ne jouera pas.
        self._listen_serial += 1
        # À l'arrêt, le moteur reprend le mixage du projet.
        self._set_preview(None)
        self._relisten_timer.stop()
        self._cancel_render()
        self._end_playback()
        if self.player is not None:
            try:
                self.player.stop()
            except Exception as exc:  # noqa: BLE001
                log.debug("arrêt impossible : %s", exc)
        link = getattr(self.ctx, "link", None)
        if link is not None and self._live_button.isChecked():
            link.stop_playing()
            self._live_button.setChecked(False)

    # -- le tempo de la machine ----------------------------------------- #

    def follow_tempo(self, bpm: int) -> bool:
        """Le tempo du morceau prend celui du Deluge quand son horloge
        change. Rend ``True`` si le champ a changé."""
        champ = getattr(self, "_bpm", None)
        if champ is None:
            return False
        try:
            tempo = max(champ.minimum(), min(champ.maximum(),
                                             int(round(float(bpm)))))
        except (TypeError, ValueError):
            return False
        if champ.value() == tempo:
            return False
        champ.setValue(tempo)
        return True

    # -- la carte -------------------------------------------------------- #

    def _import_song(self) -> None:
        card = self.card_or_warn()
        if card is None:
            return
        rows = list(self.lib.search_songs(""))
        if not rows:
            self.say(tr("Aucun morceau dans l'index : analysez la carte."))
            return
        recent = self._recent_songs()
        rows.sort(key=lambda r: (r["rel"] not in recent,
                                 recent.get(r["rel"], 0) * -1,
                                 str(r["name"]).casefold()))
        labels = []
        for row in rows:
            label = str(row["name"])
            if row["rel"] in recent:
                label += "  — " + tr("reçu du Deluge")
            labels.append(label)
        choice, ok = QInputDialog.getItem(
            self, tr("Ouvrir un morceau du Deluge"),
            tr("Le morceau sur lequel vous travaillez (les derniers reçus du "
               "Deluge en tête) :"), labels, 0, False)
        if not ok or choice not in labels:
            return
        rel = rows[labels.index(choice)]["rel"]
        self.open_song(rel)

    def _fill_recent(self) -> None:
        """Les morceaux de la première porte : les derniers reçus du Deluge
        en tête, puis les plus récents de la carte."""
        liste = self._recent_list
        liste.blockSignals(True)
        liste.clear()
        rows = []
        if self.ctx.has_card:
            try:
                rows = list(self.lib.search_songs(""))
            except Exception as exc:    # noqa: BLE001 - une liste, rien de plus
                log.debug("morceaux de la carte illisibles : %s", exc)
        recent = self._recent_songs() if rows else {}
        rows.sort(key=lambda r: (r["rel"] not in recent,
                                 -float(recent.get(r["rel"], 0.0)),
                                 -float(r["mtime"] or 0.0),
                                 str(r["name"]).casefold()))
        for row in rows[:RECENT_SONGS]:
            label = str(row["name"])
            if row["rel"] in recent:
                label += "  — " + tr("reçu du Deluge")
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, row["rel"])
            item.setToolTip(row["rel"])
            liste.addItem(item)
        liste.blockSignals(False)
        liste.setVisible(bool(rows))
        if not self.ctx.has_card:
            self._recent_hint.setText(tr(
                "Indiquez la carte dans les réglages pour ouvrir un morceau "
                "du Deluge. Composer un modèle, lui, se fait sans carte."))
        elif not rows:
            self._recent_hint.setText(tr(
                "Aucun morceau dans l'index : analysez la carte, ou "
                "enregistrez un morceau sur le Deluge."))
        elif len(rows) > RECENT_SONGS:
            self._recent_hint.setText(tr(
                "Les %d plus récents ; « Ouvrir un morceau du Deluge… » "
                "montre les %d de la carte.") % (RECENT_SONGS, len(rows)))
        else:
            self._recent_hint.setText("")
        self._recent_hint.setVisible(bool(self._recent_hint.text()))
        self._recent_chosen()

    def _recent_chosen(self) -> None:
        self._open_recent_button.setEnabled(
            self._recent_list.currentItem() is not None)

    def _open_recent(self) -> None:
        """Ouvre le morceau choisi dans la liste de la première porte."""
        item = self._recent_list.currentItem()
        rel = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not rel or self.card_or_warn() is None:
            return
        self.open_song(str(rel))

    def open_song(self, rel: str) -> bool:
        """Ouvre dans l'atelier le morceau ``rel`` de la carte."""
        from ...core.model import Song

        card = self.sd
        if card is None:
            return False
        self._ensure_built()
        song = Song.load(card.abs(rel))
        project = atelier.from_song(song, card)
        # Le morceau en cours n'est pas perdu : il rejoint les brouillons.
        self._shelve()
        self._checkpoint(N_("morceau ouvert"), edit=False)
        project.song_rel = rel
        project.style.genre = self._genre
        self._style_dirty = False
        self._reached = CLIPS
        self._set_project(project)
        self._song_name.setText(project.song_name)
        # Une boucle du Deluge s'ouvre à l'étape Développer : c'est là que
        # le guide dit ce qui accroche, et ce qui en ferait un morceau.
        self.show_step(CLIPS)
        self.say(tr("« %s » est dans l'atelier : %s, %s, %s. Retouchez ses "
                    "clips, ajoutez des pistes et des sections : l'étape "
                    "Sortir en écrit une nouvelle version, l'original reste "
                    "tel quel.") % (
            song.name,
            counted(len(project.tracks), N_("%d piste"), N_("%d pistes")),
            counted(sum(len(t.clips) for t in project.tracks),
                    N_("%d clip"), N_("%d clips")),
            counted(len(project.sections), N_("%d section"),
                    N_("%d sections"))))
        return True

    def _recent_songs(self) -> dict:
        """Les morceaux reçus du Deluge depuis peu : ``{chemin: instant}``.

        Ce que l'utilisateur vient d'enregistrer sur la machine est très
        probablement ce sur quoi il travaille."""
        try:
            from ...core import cardsync

            if self.sd is None:
                return {}
            out = {}
            for when, rel in cardsync.recent_arrivals(self.sd.root, limit=30):
                if str(rel).upper().startswith("SONGS/"):
                    out.setdefault(rel, when)
            return out
        except Exception as exc:     # noqa: BLE001 - un tri, rien de plus
            log.debug("arrivées récentes illisibles : %s", exc)
            return {}

    def focus_on(self, hint: str) -> None:
        """``Atelier#SONGS/Cool1.XML`` ouvre ce morceau dans l'atelier ;
        ``Atelier#Clips`` ouvre la vue des clips, ``Atelier#Structurer``
        l'étape de ce nom."""
        text = str(hint or "")
        if text.upper().startswith("SONGS/"):
            self._ensure_built()
            try:
                self.open_song(text)
            except Exception as exc:  # noqa: BLE001
                log.debug("morceau non ouvert dans l'atelier : %s", exc)
            return
        # Le nom d'une étape du studio, dans l'une ou l'autre langue ; celui
        # d'une vue — « Clips », « Structure » — reste l'affaire des onglets.
        voulu = _sans_accents(text)
        for etape, nom in enumerate(guide_mod.STAGES):
            if voulu and voulu in (_sans_accents(nom), _sans_accents(tr(nom))):
                self._ensure_built()
                self.show_stage(etape)
                return
        super().focus_on(hint)

    def _fill_deluge_step(self) -> None:
        """Ce que deviendra le morceau écrit, et où en est la machine."""
        role = self.ctx.settings.card_role(self.sd.root) \
            if self.ctx.has_card else ""
        if not self.ctx.has_card:
            texte = tr("Indiquez d'abord la carte, dans les réglages : le "
                       "morceau s'écrit dans son dossier SONGS.")
        elif role == "sauvegarde":
            texte = tr("Vous regardez la sauvegarde de la carte : elle ne "
                       "s'écrit pas. Réglages ▸ Carte du Deluge pour "
                       "travailler sur la carte.")
        else:
            texte = self._writing_text()
            if texte and role == "travail":
                texte += " " + tr("Il part sur le Deluge par le câble "
                                  "quelques secondes après, ou à sa "
                                  "prochaine connexion.")
            elif texte:
                texte += " " + tr("Remettez ensuite la carte dans le "
                                  "Deluge.")
            else:
                texte = self._nothing_to_write()
            note = self._unreported_note()
            if note:
                texte += " " + note
        self._write_hint.setText(texte)
        # La case du report : dès que la console a quelque chose à donner
        # au Deluge. Cochée, un morceau de la carte se rebâtit pour le
        # porter ; décochée, son écriture est celle d'avant.
        self._report_check.blockSignals(True)
        self._report_check.setChecked(self._report_wanted)
        self._report_check.blockSignals(False)
        project = self._project
        self._report_check.setVisible(
            self._reportable() and project is not None
            and not atelier.untouched(project, report=True))
        lien = getattr(self.ctx, "link", None)
        travail = getattr(self.ctx, "card_work", None)
        connecte = bool(lien is not None and lien.is_connected)
        if connecte:
            etat = lien.state().summary()
        else:
            etat = tr("Deluge débranché : branchez-le en USB pour jouer les "
                      "clips sur la machine et y envoyer le morceau.")
        if travail is not None and getattr(travail, "pending", None):
            etat += " " + travail.pending_text() + "."
        self._deluge_state.setText(etat)
        self._sync_button.setEnabled(role == "travail")
        self._sync_button.setVisible(role == "travail")

    def _reportable(self) -> bool:
        """La console a-t-elle quelque chose que le morceau écrit pourrait
        porter — un volume, une place, un réglage de tranche, le master du
        Deluge (:func:`atelier.reportable`) ?"""
        project = self._project
        return project is not None and atelier.reportable(project)

    def _report_now(self) -> bool:
        """Le mixage part-il avec le morceau à l'écriture ?"""
        return bool(self._report_wanted and self._reportable())

    def _carries_sounds(self) -> bool:
        """Le morceau écrit portera-t-il les sons du projet ? Un morceau
        neuf ou rebâti, oui ; une copie retouchée ou complétée garde ceux
        du morceau d'origine, tels quels."""
        project = self._project
        report = self._report_now()
        return project is not None \
            and not atelier.untouched(project, report=report) \
            and atelier.writing_mode(project, report=report) \
            in ("new", "rewrite")

    def _unreported_note(self) -> str:
        """Ce que l'étape et le plan disent quand la console a quelque
        chose à reporter, et que l'écriture choisie ne le fait pas — la
        case décochée garde les sons du morceau tels quels."""
        project = self._project
        if project is None or atelier.untouched(project) \
                or self._carries_sounds() or not self._reportable():
            return ""
        return tr("Le mixage de la console n'est pas reporté : cette "
                  "écriture garde les sons du morceau tels quels.")

    def _report_toggled(self, checked: bool) -> None:
        self._report_wanted = bool(checked)
        # Cochée ou non, l'écriture d'un morceau de la carte change : son
        # étape le dit aussitôt.
        if self._project is not None:
            self._fill_deluge_step()

    def _nothing_to_write(self) -> str:
        """Ce que dit l'étape Sortir d'un morceau de la carte ouvert sans
        rien y changer."""
        project = self._project
        return tr("Rien à écrire pour l'instant : « %s » est sur la carte, "
                  "tel que vous l'avez ouvert. Retouchez-le, ajoutez-lui "
                  "une piste ou une section : l'atelier en écrira une "
                  "nouvelle version, et l'original restera tel quel.") \
            % (project.song_name if project is not None else "")

    def _rebuilt_text(self) -> str:
        """Pourquoi un morceau de la carte est rebâti plutôt que retouché ou
        complété, et ce que cela change."""
        project = self._project
        return tr("« %s » sera rebâti depuis le projet, avec ses sons, dans "
                  "un fichier neuf — ni retouché ni complété, parce que : "
                  "%s. Le fichier neuf n'aura pas tout de l'original, qui "
                  "reste tel quel : ni son arrangement en mode arrangeur, ni "
                  "ses pistes audio, ni les réglages de son propres à un "
                  "clip (une piste garde ceux de son premier clip), ni les "
                  "clips sans notes ou en double dans une section, ni son "
                  "effet de modulation.") % (
            project.song_name, " ; ".join(atelier.writing_notes(
                project, report=self._report_now())))

    def _writing_text(self) -> str:
        """L'écriture que fera « Écrire le morceau », choisie d'office : la
        plus fidèle qui dise tout le projet (:func:`atelier.writing_mode`).
        Vide quand il n'y a rien à écrire."""
        project = self._project
        if project is None or not project.song_rel:
            return tr("Un morceau neuf dans SONGS, sections et arrangement "
                      "compris ; aucun fichier n'est remplacé.")
        report = self._report_now()
        if atelier.untouched(project, report=report):
            return ""
        mode = atelier.writing_mode(project, report=report)
        if mode == "patch":
            return tr("Une copie de « %s », identique à l'original octet "
                      "pour octet sauf les clips que vous avez retouchés ; "
                      "l'original n'est pas touché.") % project.song_name
        if mode == "complete":
            return tr("Compléter « %s » : une nouvelle version, qui le "
                      "contient octet pour octet — plus vos retouches, vos "
                      "pistes, vos clips et vos sections neuves ; l'original "
                      "n'est pas touché.") % project.song_name
        return self._rebuilt_text()

    def _write_song(self) -> None:
        """« Écrire le morceau » : un morceau neuf s'écrit à neuf ; un
        morceau de la carte, par l'écriture la plus fidèle qui dise tout ce
        qu'on y a fait — retouché, complété, ou rebâti. Toujours un fichier
        nouveau, toujours après avoir montré le plan."""
        project = self._project
        if project is None:
            return
        report = self._report_now()
        if atelier.untouched(project, report=report):
            self.say(self._nothing_to_write())
            return
        mode = atelier.writing_mode(project, report=report)
        if mode == "patch":
            from ...core import songpatch
            from ..songexport import export_patch

            rel = export_patch(self, self.ctx,
                               lambda card: songpatch.plan(card, project),
                               self.say, note=self._unreported_note())
        elif mode == "complete":
            from ..songexport import export_insert

            rel = export_insert(self, self.ctx,
                                lambda card: atelier.insertion_plan(
                                    project, card, self.lib)[0], self.say,
                                note=self._unreported_note())
        else:
            self._write_whole(self._rebuilt_text() if mode == "rewrite"
                              else "")
            return
        if rel:
            self.songWritten.emit(rel)
            self._shelve()
            self._written(rel)

    def _write_whole(self, preface: str = "") -> None:
        """Le morceau écrit en entier, depuis le projet : un morceau neuf,
        ou un morceau de la carte qu'il faut rebâtir (``preface`` le dit
        avant le plan)."""
        project = self._project
        name = self._song_name.text().strip() or self._default_name(project)
        # Le mixage de la console part avec le morceau, si on le veut.
        report = self._report_now()
        rel = self.write_song(lambda card: atelier.to_song_spec(
            project, name, sd=card, lib=self.lib, report_mix=report), name,
            written=project.written, preface=preface)
        if rel:
            from ...core import songwriter

            project.written[rel] = songwriter.file_sha256(self.sd.abs(rel))
            # Le nom sous lequel il est écrit devient le sien : la prochaine
            # écriture le propose, et offre de remplacer cette version.
            self._song_name.setText(Path(rel).stem)
            self.save_draft()
            self._shelve()
            self._written(rel)

    def _written(self, rel: str) -> None:
        self._last_written = rel
        self._reached = DELUGE
        self._write_result.setText(tr(
            "Écrit : %s. Sur le Deluge, chargez-le comme tout autre morceau "
            "(LOAD, puis SONG).") % rel)
        self._write_result.setVisible(True)
        self._show_song_button.setVisible(True)
        self._step_changed(self._tabs.currentIndex())

    def _show_written_song(self) -> None:
        if self._last_written:
            self.navigateRequested.emit("Songs#%s" % self._last_written)

    def _song_to_midi(self) -> None:
        """Le morceau entier dans un fichier MIDI, hors de la carte."""
        project = self._project
        if project is None:
            return
        chosen, _f = QFileDialog.getSaveFileName(
            self, tr("Exporter le morceau"),
            "%s.mid" % (self._song_name.text().strip()
                        or self._default_name(project)),
            tr("Fichier MIDI (*.mid)"))
        if not chosen:
            return
        from pathlib import Path

        try:
            pistes = atelier.export_midi(project, Path(chosen))
        except ValueError as exc:
            self.say(tr("Export impossible : %s.") % exc)
            return
        self.say(tr("Morceau exporté : %s — %s, %s, le nom des sections en "
                    "repères.") % (
            Path(chosen).name,
            counted(pistes, N_("%d piste"), N_("%d pistes")),
            counted(len(project.sections), N_("%d section"),
                    N_("%d sections"))))

    def _export_song(self) -> None:
        """[Exporter le morceau fini…] : le morceau mixé et masterisé, en
        WAV, hors de la carte. Son plan dit le niveau mesuré avant
        d'écrire : la mesure du morceau passe donc d'abord, si elle manque
        ou si elle est périmée."""
        project = self._project
        if project is None:
            return
        if self._exporting or self._export_request is not None:
            self.say(tr("Un export est déjà en cours."))
            return
        # Le sélecteur ne demande pas de remplacer : le plan le fait, pour
        # le morceau comme pour ses pistes.
        chosen, _f = QFileDialog.getSaveFileName(
            self, tr("Exporter le morceau fini"),
            "%s.wav" % (self._song_name.text().strip()
                        or self._default_name(project)),
            tr("Fichier WAV (*.wav)"),
            options=QFileDialog.Option.DontConfirmOverwrite)
        if not chosen:
            return
        if not chosen.lower().endswith(".wav"):
            chosen += ".wav"
        stems = str(self._export_stems.currentData() or "") \
            if self.advanced() else ""
        self._export_request = (Path(chosen),
                                int(self._export_bits.currentData()), stems)
        if self._song_measure is None or self._measure_stale \
                or self._measure_worker is not None:
            self.say(tr("Mesure du morceau, avant son plan…"))
            self._measure()
            return
        self._export_plan()

    def _export_plan(self) -> None:
        """Le plan de l'export, avec les chiffres de la mesure ; confirmé,
        le fichier s'écrit dans un fil. La question se pose toujours quand
        un fichier serait remplacé."""
        request, self._export_request = self._export_request, None
        project, measure = self._project, self._song_measure
        if request is None or project is None or measure is None:
            return
        target, bits, stems = request
        kept = self._kept_tracks()
        files = atelier.export_files(project, target, stems, kept)
        existing = [f.name for f in files if f.exists()]
        if existing or getattr(self.ctx.settings, "confirm_writes", True):
            answer = QMessageBox.question(
                self, tr("Exporter le morceau fini"),
                self._export_text(target, bits, stems, files, existing)
                + "\n\n" + tr("Écrire le morceau fini ?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes)
            if answer != QMessageBox.StandardButton.Yes:
                self.say(tr("Rien n'a été écrit."))
                return
        self._exporting = True
        self._update_actions()
        self.run(_export_master, self._song_tracks,
                 atelier.clone_project(project), target,
                 self.sd if self.ctx.has_card else None, bits, stems, kept,
                 on_result=self.guard(
                     lambda outcome, ident=project.ident:
                     self._exported(outcome, ident)),
                 on_error=self.guard(self._export_failed),
                 title=tr("Export du morceau"))

    def _export_text(self, target, bits: int, stems: str, files: list,
                     existing: list) -> str:
        """Ce que le plan dit avant d'écrire : le fichier, son format, sa
        durée, son niveau mesuré contre la cible, sa crête vraie — et les
        pistes muettes, qui n'y seront pas."""
        project, measure = self._project, self._song_measure
        lines = [tr("Fichier : %s") % target, atelier.file_contents(project)]
        lines.append((tr("Format : WAV %d bits, 44,1 kHz, stéréo, avec un "
                         "bruit de dispersion") if bits == 16 else
                      tr("Format : WAV %d bits, 44,1 kHz, stéréo")) % bits)
        seconds = int(round(measure.seconds))
        lines.append(tr("Durée : %d min %02d s") % divmod(seconds, 60))
        target_level = mixer.TARGETS.get(project.mix.master.target)
        figures = (decimal(measure.integrated, 1),
                   decimal(measure.true_peak, 1), decimal(measure.lra, 1))
        if target_level is None:
            lines.append(tr("Niveau : %s LUFS, crête vraie %s dB, "
                            "plage %s LU") % figures)
        else:
            lines.append(tr("Niveau : %s LUFS (cible %s), crête vraie %s dB, "
                            "plage %s LU") % (
                figures[0], decimal(target_level, 0), *figures[1:]))
            gap = measure.integrated - target_level
            if abs(gap) > LoudnessMeter.TOLERANCE:
                lines.append((tr("Le morceau est %s LU sous la cible de sa "
                                 "destination.") if gap < 0 else
                              tr("Le morceau est %s LU au-dessus de la cible "
                                 "de sa destination.")) % decimal(abs(gap), 1))
        muted = [atelier.track_label(t) for t in project.tracks
                 if t.uid in self._muted]
        if muted:
            lines.append(tr("Pistes muettes, absentes du fichier : %s.")
                         % ", ".join(muted))
        if self._solo is not None:
            lines.append(tr("Le solo ne compte pas : les autres pistes y "
                            "sont."))
        if self._candidate is not None:
            # Celle qu'on écoute avec [Avec], ou qu'on n'a pas gardée.
            lines.append(tr("Une proposition de l'assistant attend : elle "
                            "n'est pas dans ce fichier — [Garder], à l'étape "
                            "Masteriser, la pose dans le master du fichier."))
        if len(files) > 1:
            lines.append((tr("À côté, ses pistes mixées, en 32 bits "
                             "flottants : %s") if stems == "mixed" else
                          tr("À côté, ses pistes brutes, en 32 bits "
                             "flottants : %s"))
                         % ", ".join(f.name for f in files[1:]))
        if existing:
            lines.append(tr("Remplace : %s") % ", ".join(existing))
        return "\n".join(lines)

    def _exported(self, outcome, ident: str) -> None:
        """L'export du morceau ``ident`` est fini."""
        self._exporting = False
        self._update_actions()
        result, error = outcome
        if error:
            self.say(tr("Export impossible : %s.") % error)
            return
        if result is None:
            self.say(tr("Export arrêté."))
            return
        first, measure = result.files[0], result.measure
        if not result.complete:
            text = tr("Export arrêté : le morceau est écrit (%s), ses pistes "
                      "en partie.") % first.name
        else:
            text = tr("Morceau exporté : %s — %s LUFS, crête vraie %s dB.") % (
                first.name, decimal(measure.integrated, 1),
                decimal(measure.true_peak, 1))
            if len(result.files) > 1:
                text += " " + counted(len(result.files) - 1,
                                      N_("%d piste à côté."),
                                      N_("%d pistes à côté."))
        self.say(text)
        self._export_result.setText(tr("Écrit : %s") % first + "\n" + text)
        self._export_result.setVisible(True)
        if self._project is not None and self._project.ident == ident:
            # Le projet s'en souvient : le ruban dit « audio exporté ». Un
            # autre, ouvert pendant l'écriture, n'est pas exporté, lui.
            self._project.exported = str(first)
            self._draft_timer.start()
            self._guide_now()

    def _export_failed(self, message: str) -> None:
        self._exporting = False
        self._update_actions()
        self.say(tr("Export impossible : %s.") % message)


def _render_row(pattern, kit, sd, bpm: float):
    """Un coup d'une rangée de kit, tel que le kit le joue (fil séparé)."""
    from ...core import render

    return render.render_pattern(pattern, bpm=bpm, sr=44100, kit=kit, sd=sd,
                                 tail=1.2)


def _machine_differs(mix, other) -> bool:
    """Deux mixages diffèrent-ils par ce qui règle la machine — ce que les
    tranches veulent (:class:`mixer.DelugeStrip`), ou la réverbération du
    morceau ? Le compresseur maître, lui, se règle dans le moteur."""
    def machine(m):
        strips = {uid: strip.deluge for uid, strip in m.strips.items()
                  if not strip.deluge.neutral()}
        deluge = m.master.deluge
        return strips, (deluge.room, deluge.damping, deluge.width)
    return machine(mix) != machine(other)


def _render_mix(passage, mix=None, sd=None, loop_bars: int = 0, cache=None,
                should_stop=None):
    """Un passage rendu et mixé (fil séparé) — le chemin unique de toute
    écoute : les pistes brutes du passage (:func:`atelier.raw_tracks`, le
    calcul vérifié contre la machine), puis le moteur de mixage
    (:func:`mixer.bounce`) avec les réglages ``mix`` du projet, la sortie
    du Deluge comprise. ``None`` si rien ne sonne, ou si l'arrêt est demandé
    en cours de calcul.

    ``loop_bars`` : le passage est ramené à ce nombre de mesures, la queue
    de chaque piste repliée sur son début — prêt à tourner en boucle.
    ``cache`` : celui de la page, d'une écoute à l'autre — une partie ou une
    rangée de batterie inchangée reprend son rendu."""
    ready = _render_tracks(passage, sd, loop_bars, cache, should_stop)
    if ready is None:
        return None
    tracks, frames = ready
    return mixer.bounce(tracks, mix if mix is not None else mixer.Mix(),
                        frames=frames, bpm=passage.bpm,
                        source=passage.source,
                        loop=bool(loop_bars and int(loop_bars) > 0),
                        should_stop=should_stop)


def _render_tracks(passage, sd=None, loop_bars: int = 0, cache=None,
                   should_stop=None):
    """Les pistes brutes d'un passage, prêtes pour le moteur (fil séparé) :
    ``(pistes, trames)`` — ou ``None`` si rien ne sonne, ou si l'arrêt est
    demandé. ``loop_bars`` : le passage tourne en boucle sur ce nombre de
    mesures, la queue de chaque piste repliée sur son début
    (:func:`mixer.fold`) ; sinon ``trames`` est la longueur de la plus
    longue piste.

    Le moteur y charge aussi ses boucles (:func:`mixer.prepare`) : c'est
    depuis le fil de l'interface que la première écoute en direct le
    tirera."""
    mixer.prepare(should_stop)
    tracks = atelier.raw_tracks(passage, sd=sd, cache=cache,
                                should_stop=should_stop)
    if not tracks:
        return None
    if loop_bars and int(loop_bars) > 0:
        frames = int(round(int(loop_bars) * 4 * 60.0
                           / max(20.0, float(passage.bpm)) * 44100))
        return ({uid: mixer.fold(audio, frames)
                 for uid, audio in tracks.items()}, frames)
    return tracks, max(int(a.shape[0]) for a in tracks.values())


def _bounce(tracks, mix, frames: int, bpm: float, audible=None, source=None,
            loop: bool = False, should_stop=None):
    """Des pistes déjà rendues, mixées d'un seul tenant (fil séparé) : le
    repli de l'écoute en direct, quand la sortie audio ne sait pas jouer
    une source."""
    return mixer.bounce(tracks, mix, frames=frames, bpm=bpm, audible=audible,
                        source=source, loop=loop, should_stop=should_stop)


def _whole_tracks(store, passage, sd=None, should_stop=None, progress=None):
    """Dans un fil : les pistes du morceau entier, pour l'écoute en direct
    — ``(pistes, trames)``. Calculées une fois, elles se relisent sur le
    disque (:class:`atelier.SongTracks`)."""
    mixer.prepare(should_stop)
    tracks = store.render(passage, sd=sd, should_stop=should_stop,
                          progress=progress)
    if not tracks:
        return None
    return tracks, max(int(audio.shape[0]) for audio in tracks.values())


def _whole_bounce(store, passage, mix, sd=None, audible=None, start: int = 0,
                  should_stop=None, progress=None):
    """Dans un fil, sans écoute en direct : le morceau entier mixé
    d'avance, depuis la trame ``start``."""
    tracks = store.render(passage, sd=sd, should_stop=should_stop,
                          progress=progress)
    if not tracks:
        return None
    return mixer.bounce({uid: audio[start:] for uid, audio in tracks.items()},
                        mix, bpm=passage.bpm, audible=audible,
                        source=passage.source, should_stop=should_stop)


def _pivot(spectrum) -> tuple[float, float] | None:
    """Le point de la droite du spectre à 1 kHz — ``(1000, dB)`` —, par où
    passe la couleur visée qu'on dessine ; ``None`` sans assez de bandes."""
    freqs = np.asarray(spectrum[0], dtype=float)
    levels = np.asarray(spectrum[1], dtype=float)
    if freqs.shape != levels.shape or freqs.ndim != 1:
        return None
    low, high = mastering_core.SLOPE_BAND
    keep = (freqs >= low) & (freqs <= high) & (levels > mixer.FLOOR + 1.0)
    if int(keep.sum()) < 8:
        return None
    slope, offset = np.polyfit(np.log10(freqs[keep]), levels[keep], 1)
    return 1000.0, float(offset + 3.0 * slope)


def _measure_level(store, passage, mix, sd=None, audible=None,
                   should_stop=None, progress=None):
    """Dans un fil : le niveau intégré du morceau entier mixé comme ``mix``
    — celui d'une proposition, pour l'écoute à niveau égal. ``None`` si
    l'arrêt est demandé."""
    mixer.prepare(should_stop)
    tracks = store.render(passage, sd=sd, should_stop=should_stop)
    if tracks is None:
        return None
    measure = mixer.measure_song(tracks, mix, passage.bpm, audible=audible,
                                 source=passage.source,
                                 should_stop=should_stop, inputs=False)
    return None if measure is None else float(measure.integrated)


def _measure_song(store, passage, mix, sd=None, audible=None,
                  should_stop=None, progress=None, sections=None):
    """Dans un fil : les pistes du morceau entier (une fois), puis sa
    mesure par le moteur — son niveau, sa crête vraie, sa plage, son
    spectre, l'entrée du master du fichier ; ``sections`` : la trame où
    commence chacune, pour son niveau."""
    mixer.prepare(should_stop)
    tracks = store.render(passage, sd=sd, should_stop=should_stop,
                          progress=progress)
    if tracks is None:
        return None
    seen = [-1]

    def percent(part: float) -> None:
        # Une tranche de calcul dure 46 ms : cent annonces, pas quatre mille.
        value = int(100 * part)
        if progress is not None and value != seen[0]:
            seen[0] = value
            progress(tr("Mesure du morceau : %d %%") % value)

    return mixer.measure_song(tracks, mix, passage.bpm, audible=audible,
                              source=passage.source, should_stop=should_stop,
                              progress=percent, sections=sections)


def _measure_mix(passage, mix, sd=None, cache=None, roles=None, wet=None,
                 audible=None, section: int = -1, bars: int = 0,
                 should_stop=None):
    """Dans un fil : la mesure du mélange pour le guide — les pistes brutes
    du passage (celles de l'écoute : le cache de la page les garde), passées
    par la console, le niveau de celles qui pompent lu avant leur pompe
    (:func:`.atelier.measure_mix`). ``None`` si rien ne sonne, ou si l'arrêt
    est demandé."""
    mixer.prepare(should_stop)
    return atelier.measure_mix(
        passage, mix, sd=sd, cache=cache, roles=roles, wet=wet,
        audible=audible, section=section, bars=bars,
        should_stop=should_stop)


def _reach_target(store, passage, mix, target: float, sd=None, audible=None,
                  should_stop=None):
    """Dans un fil : le niveau à pousser pour que le morceau entier atteigne
    ``target`` LUFS — ses pistes relues sur le disque, mesurées trois fois
    au plus. ``None`` si l'arrêt est demandé."""
    mixer.prepare(should_stop)
    tracks = store.render(passage, sd=sd, should_stop=should_stop)
    if tracks is None:
        return None
    return mixer.reach_target(tracks, mix, passage.bpm, target,
                              audible=audible, source=passage.source,
                              should_stop=should_stop)


def _export_master(store, project, path, sd, bits: int, stems: str,
                   audible, should_stop=None, progress=None):
    """Dans un fil : le fichier fini — ``(résultat, "")``, ou ``(None,
    raison)`` quand il ne s'écrit pas ; ``(None, "")`` si l'arrêt est
    demandé. Un dossier où l'on ne peut pas écrire, un morceau qui ne
    sonne pas ne sont pas des pannes."""
    mixer.prepare(should_stop)
    try:
        return atelier.export_master(
            project, path, sd=sd, bits=bits, stems=stems, audible=audible,
            should_stop=should_stop, progress=progress, store=store), ""
    except (ValueError, OSError) as exc:
        return None, str(exc).strip() or exc.__class__.__name__


def _measure_reference(path):
    """Dans un fil : la mesure d'un morceau de référence — ou pourquoi il
    ne se lit pas : ``(mesure, "")`` ou ``(None, raison)``. Un fichier venu
    d'ailleurs, abîmé ou disparu n'est pas une panne."""
    try:
        return mixer.reference_measure(path), ""
    except ValueError as exc:
        return None, str(exc)
