# -*- coding: utf-8 -*-
"""Page « Accueil ».

La première chose que voit l'utilisateur : **son morceau**. En tête, la
carte « Votre morceau » dit le morceau en cours et montre le ruban des six
étapes de l'atelier, avec ce que chacune dit d'elle — un clic y mène ; sans
morceau, elle propose les deux départs. Puis la question : **que
voulez-vous faire ?** Un nouveau morceau, continuer un morceau du Deluge,
créer un son, explorer ses sons — quatre portes, chacune à la couleur de la
page où elle mène. Dessous, ce qui demande attention (« À faire
maintenant »), le lien avec le Deluge, puis la carte : son contenu, son état
de santé, sa dernière analyse.

L'accueil n'ouvre pas le brouillon et ne fait tourner aucun guide : ce que
son ruban dit vient de l'atelier, qui le lui laisse (``ctx.atelier_state``)
— ou, au lancement, de la fiche du brouillon.

L'accueil marche sans carte : on peut composer et fabriquer des sons avant
même d'en avoir choisi une. Il le dit, et montre où l'indiquer.

L'analyse de la carte part d'ici, dans un fil séparé : sur la carte d'essai
elle prend deux secondes, mais sur une carte lue par un lecteur USB lent elle
peut durer bien plus, et l'interface doit rester vivante (SPEC §6.2).
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from pathlib import Path

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath
from PyQt6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ...core import guide as guide_mod
from ...core.scan import scan_card
from ...i18n import N_, clock, counted, day_month, integer, tr
from .. import art
from ..theme import (
    GOLD,
    GREY,
    PAD,
    PAD_AMBER,
    PAD_CYAN,
    PAD_GREEN,
    PAD_MAGENTA,
    PANEL_HI,
    STAGE_COLORS,
    SURFACE,
    SURFACE_RADIUS,
    pad_color,
    page_color,
    severity_color,
    with_alpha,
)
from ..widgets.common import (
    clear_layout,
    ActionPad,
    BusyBar,
    Card,
    ElidedLabel,
    GrilleAdaptative,
    LitPad,
    RangeeAdaptative,
    ScoreRing,
    SegmentMeter,
    StatTile,
    human_datetime,
    human_duration,
    human_size,
)
from ..widgets.studio import StageRibbon
from .base import Page, avance, tool_button

log = logging.getLogger(__name__)

#: Nombre de dossiers montrés dans la répartition.
TOP_FOLDERS = 10

#: Où l'on répare chaque sorte d'anomalie.
#:
#: Les codes viennent de ``core/health.py`` ; relevés sur la carte réelle :
#: MAC_JUNK (1 564), ORPHAN_SAMPLE (379), MISSING_SAMPLE (125),
#: ODD_SAMPLE_RATE (89), STEREO_DRUM (58), CLIPPED_SAMPLE (35), DC_OFFSET
#: (17), REPAIRED_XML (6), NON_AUDIO_IN_SAMPLES (4), BAD_NAME (2),
#: BIG_SAMPLE (1). Ceux qui n'ont pas d'onglet dédié mènent au rapport, où
#: la correction automatique les prend en charge.
ISSUE_DESTINATION: dict[str, str] = {
    "MISSING_SAMPLE": "Health#Manquants",
    "ORPHAN_SAMPLE": "Health#Inutilisés",
    "DUPLICATE_SAMPLE": "Health#Doublons",
    "NO_BACKUP": "Health#Sauvegardes",
}

#: Où s'ouvre un fichier reçu du Deluge, selon son dossier : page, et ce
#: qu'il est, en un mot.
ARRIVAL_PAGES: dict[str, tuple[str, str]] = {
    "SONGS": ("Songs", N_("morceau")),
    "SYNTHS": ("Synths", N_("preset")),
    "KITS": ("Kits", N_("kit")),
    "SAMPLES": ("Samples", N_("son")),
}

#: Le nom des pages où mènent les anomalies, pour dire où l'on va.
_PAGE_NAMES = {"Health": N_("Santé")}


def _quand(instant: float) -> str:
    """« aujourd'hui à 14h53 », « hier à 9h05 », « le 15/10 à 12h31 »."""
    moment = datetime.fromtimestamp(float(instant))
    jour = moment.date()
    if jour == date.today():
        return tr("aujourd'hui à %s") % clock(moment)
    if jour == date.today() - timedelta(days=1):
        return tr("hier à %s") % clock(moment)
    return tr("le %s à %s") % (day_month(moment), clock(moment))


def _lieu(cible: str) -> str:
    """« Health#Manquants » dit à l'utilisateur : « Santé › Manquants »."""
    page, _diese, partie = cible.partition("#")
    nom = tr(_PAGE_NAMES.get(page, page))
    return "%s › %s" % (nom, tr(partie)) if partie else nom


class _LigneAnomalie(QWidget):
    """Ligne d'anomalie cliquable, qui mène là où on la répare."""

    clicked = pyqtSignal()

    def __init__(self, cible: str, parent=None) -> None:
        super().__init__(parent)
        self.cible = cible
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(
            "QWidget:hover { background-color: %s; border-radius: 4px; }"
            % PANEL_HI)

    def mouseReleaseEvent(self, event) -> None:      # noqa: N802 - API Qt
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class SongCard(Card):
    """La carte « Votre morceau » : un panneau qui porte, en haut à droite,
    le treillis du guide à la couleur de l'étape où l'on en est — il a
    quitté les en-têtes de page pour elle. Sans morceau, pas de treillis :
    une surface nue."""

    #: La hauteur de la bande où le treillis se trace.
    BANDE = 84.0

    def __init__(self, title: str = "", parent: QWidget | None = None,
                 color: str = GOLD) -> None:
        super().__init__(title, parent, color=color)
        self._couleur = color
        self._treillis = False

    def color(self) -> str:
        return self._couleur

    def set_color(self, color: str) -> None:
        """La couleur du treillis et du titre : celle de l'étape."""
        if color and color != self._couleur:
            self._couleur = color
            if self._title is not None:
                self._title.set_color(color)
            self.update()

    def set_treillis(self, shown: bool) -> None:
        if bool(shown) != self._treillis:
            self._treillis = bool(shown)
            self.update()

    def treillis_rect(self) -> QRectF:
        """Là où le treillis se trace : le haut de la carte, sur sa moitié
        droite — il s'efface vers la gauche, derrière le résumé."""
        largeur = self.width() * 0.56
        return QRectF(self.width() - largeur, 0.0, largeur,
                      min(float(self.height()), self.BANDE))

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().paintEvent(event)
        if not self._treillis:
            return
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            contour = QPainterPath()
            contour.addRoundedRect(
                QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5),
                SURFACE_RADIUS, SURFACE_RADIUS)
            p.setClipPath(contour)
            zone = self.treillis_rect()
            dessin = art.circuit(int(zone.width()), int(zone.height()),
                                 self._couleur, seed=art.seed_of("Atelier"),
                                 dpr=self.devicePixelRatioF(), density=0.36,
                                 fade=(0.0, 0.60))
            p.setOpacity(0.55)
            p.drawPixmap(zone.topLeft(), dessin)
            p.setOpacity(1.0)
            # Le bas de la bande se fond dans la surface : le ruban des
            # étapes est dessous.
            fondu = QLinearGradient(zone.left(), zone.bottom() - 26.0,
                                    zone.left(), zone.bottom())
            nu = QColor(SURFACE)
            nu.setAlpha(0)
            fondu.setColorAt(0.0, nu)
            fondu.setColorAt(1.0, QColor(SURFACE))
            p.fillRect(QRectF(zone.left(), zone.bottom() - 26.0,
                              zone.width(), 26.0), fondu)
            p.end()
        except Exception as exc:  # noqa: BLE001 - un décor ne casse rien
            log.debug("treillis de la carte du morceau non tracé : %s", exc)


class DashboardPage(Page):
    """L'accueil : le morceau en cours, par où commencer, et où en sont la
    carte et le Deluge."""

    TITLE = N_("Accueil")
    ICON = "home"
    #: L'accueil s'ouvre sans carte : on peut créer avant d'en avoir une.
    NEEDS_CARD = False

    #: Demande d'aller sur une autre page, par son nom de classe abrégé.
    navigateRequested = pyqtSignal(str)
    #: Ouvrir dans l'atelier un morceau de la carte, choisi dans la liste.
    songRequested = pyqtSignal()
    #: L'analyse vient de se terminer : les autres pages doivent se rafraîchir.
    scanFinished = pyqtSignal()
    #: Vrai quand la fenêtre écoute :attr:`scanFinished` (elle le pose en s'y
    #: branchant) : la page n'a alors pas à se rafraîchir elle-même.
    scan_listened = False
    #: Envoyer des fichiers du PC au Deluge : la fenêtre ouvre le choix.
    sendRequested = pyqtSignal(list, str)
    #: Synchroniser tout de suite avec le Deluge branché.
    syncRequested = pyqtSignal()
    #: Mettre la sauvegarde de la carte à jour (le plan est montré d'abord).
    backupRequested = pyqtSignal()

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self._worker = None
        #: Vrai pendant la mise à jour automatique du démarrage : son bilan
        #: dit ce qui a été relu, pas le contenu entier de la carte.
        self._auto_scan = False
        self._tiles: dict[str, StatTile] = {}
        #: Statistiques et diagnostic du dernier rafraîchissement : le
        #: bandeau se recalcule sur eux quand seul l'état de la carte change.
        self._dernier_etat: tuple | None = None

    # -- construction ------------------------------------------------------- #

    def build(self) -> None:
        outer = QVBoxLayout(self.content())
        outer.setContentsMargins(PAD, PAD, PAD, PAD)
        outer.setSpacing(PAD)

        # Rien dans la barre d'actions de la page : l'accueil est fait de
        # portes d'entrée, et l'analyse de la carte vit dans le panneau
        # « Carte », aux côtés de la date de la dernière — c'est là qu'on
        # apprend qu'elle manque.
        header, _actions = self.header(
            tr("Accueil"),
            tr("Par où commencer, et où en sont votre carte et votre Deluge"))
        outer.addWidget(header)

        self._progress = BusyBar()
        self._progress.setVisible(False)
        outer.addWidget(self._progress)

        self._progress_label = QLabel()
        self._progress_label.setProperty("role", "subtitle")
        self._progress_label.setVisible(False)
        outer.addWidget(self._progress_label)

        scroll = QScrollArea(self.content())
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        inner = QWidget()
        column = QVBoxLayout(inner)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(PAD)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        column.addWidget(self._build_song())
        column.addWidget(self._build_start(scroll))
        column.addWidget(self._build_next_step())
        column.addWidget(self._build_no_card())
        column.addWidget(self._build_exchanges())
        column.addWidget(self._build_tiles())

        row = QHBoxLayout()
        row.setSpacing(PAD)
        row.addWidget(self._build_health(), 1)
        row.addWidget(self._build_card_info(), 1)
        self._health_row = QWidget()
        self._health_row.setLayout(row)
        column.addWidget(self._health_row)

        column.addWidget(self._build_folders())
        column.addStretch(1)

        # La page s'adapte à la place **visible**, pas à sa propre largeur :
        # un contenu trop large ne rétrécit jamais de lui-même, il pousse la
        # page sous une barre de défilement horizontale. Mesuré à 980 px.
        self._grille_tuiles = GrilleAdaptative(
            scroll.viewport(), self._tiles_grid,
            [self._tiles[cle] for cle in self._tile_order], 3, 2, 930)
        self._rangee_sante = RangeeAdaptative(scroll.viewport(), row, 900)

    # -- votre morceau -------------------------------------------------------- #

    def _build_song(self) -> QWidget:
        """« Votre morceau » : le morceau en cours et le ruban de ses six
        étapes — ou, sans morceau, les deux façons d'en commencer un."""
        from .atelier import STAGES as etapes_atelier

        carte = SongCard(tr("Votre morceau"), color=self.color)
        self._song_card = carte
        rangee = QHBoxLayout()
        rangee.setSpacing(8)
        self._song_summary = QLabel("")
        self._song_summary.setWordWrap(True)
        rangee.addWidget(self._song_summary, 1)
        self._resume_button = tool_button(
            tr("Reprendre"), "play",
            tr("Rouvre l'atelier là où vous l'avez laissé"), primary=True,
            color=page_color("Atelier"))
        self._resume_button.clicked.connect(self.guard(
            lambda: self.navigateRequested.emit("Atelier")))
        rangee.addWidget(self._resume_button)
        self._from_loop_button = tool_button(
            tr("Partir d'une boucle du Deluge"), "song",
            tr("Ouvre dans l'atelier un morceau enregistré sur la machine : "
               "vous lui ajoutez pistes, clips et sections"),
            color=page_color("Songs"))
        self._from_loop_button.clicked.connect(
            self.guard(lambda: self.songRequested.emit()))
        rangee.addWidget(self._from_loop_button)
        self._from_genre_button = tool_button(
            tr("Composer selon un genre"), "atelier",
            tr("Choisissez un style : l'atelier compose le morceau entier, "
               "vous l'affinez étape par étape"), primary=True,
            color=page_color("Atelier"))
        self._from_genre_button.clicked.connect(self.guard(
            lambda: self.navigateRequested.emit("Atelier#Style")))
        rangee.addWidget(self._from_genre_button)
        carte.body().addLayout(rangee)

        # Le ruban de l'atelier : les mêmes six étapes, ce que chacune dit
        # d'elle, et un clic qui y mène.
        self._song_ribbon = StageRibbon(
            [tr(nom) for nom in guide_mod.STAGES])
        for (aide, _vues), bouton in zip(etapes_atelier,
                                         self._song_ribbon.buttons):
            bouton.set_hint(tr(aide))
        self._song_ribbon.stageClicked.connect(self.guard(self._open_stage))
        carte.body().addWidget(self._song_ribbon)
        return carte

    def _open_stage(self, index: int) -> None:
        """Un clic sur une étape du ruban : l'atelier s'ouvre dessus."""
        etapes = guide_mod.STAGES
        self.navigateRequested.emit(
            "Atelier#%s" % etapes[max(0, min(len(etapes) - 1, int(index)))])

    @staticmethod
    def _stage_index(etat: dict) -> int:
        """Le rang de l'étape où l'on en est : celui que l'état donne, ou
        celui de son nom — un état d'avant le chantier 3 n'a que lui."""
        etapes = list(guide_mod.STAGES)
        rang = etat.get("stage")
        if isinstance(rang, int) and 0 <= rang < len(etapes):
            return rang
        nom = etat.get("step", "")
        return etapes.index(nom) if nom in etapes else 0

    def _fill_song(self) -> None:
        """La carte dit le morceau en cours et son ruban — ou propose les
        deux départs."""
        etat = getattr(self.ctx, "atelier_state", None)
        en_cours = bool(etat)
        self._song_ribbon.setVisible(en_cours)
        self._resume_button.setVisible(en_cours)
        self._from_loop_button.setVisible(not en_cours)
        self._from_genre_button.setVisible(not en_cours)
        self._song_card.set_treillis(en_cours)
        # Le résumé d'un morceau s'écrit en titre ; l'invitation, en texte.
        self._song_summary.setProperty("role", "title" if en_cours else "")
        style = self._song_summary.style()
        style.unpolish(self._song_summary)
        style.polish(self._song_summary)
        if not en_cours:
            self._song_summary.setText(tr(
                "Pas encore de morceau. Partez d'une boucle enregistrée sur "
                "le Deluge, ou laissez l'atelier en composer un selon un "
                "genre : il vous mène ensuite d'étape en étape, jusqu'au "
                "fichier fini."))
            self._song_card.set_color(self.color)
            return
        self._song_summary.setText(str(etat.get("summary", "")))
        etape = self._stage_index(etat)
        # Six lignes, ou aucune : une fiche d'avant, ou d'une autre langue,
        # donne un ruban aux seuls noms.
        try:
            lignes = [(str(ligne[0]), bool(ligne[1]))
                      for ligne in etat.get("stages") or []]
        except (TypeError, IndexError, KeyError):
            lignes = []
        if len(lignes) != len(self._song_ribbon.buttons):
            lignes = [("", False)] * len(self._song_ribbon.buttons)
        for rang, (ligne, fait) in enumerate(lignes):
            self._song_ribbon.set_status(rang, ligne, fait)
        self._song_ribbon.set_current(etape)
        self._song_card.set_color(STAGE_COLORS[etape])

    # -- que voulez-vous faire ? -------------------------------------------- #

    def _build_start(self, scroll) -> QWidget:
        """Les quatre portes d'entrée, chacune à la couleur de sa page."""
        card = Card(tr("Que voulez-vous faire ?"), color=self.color)
        grid = QGridLayout()
        grid.setSpacing(10)
        self._new_song_pad = ActionPad(
            tr("Un nouveau morceau"),
            tr("Choisissez un style : l'atelier compose le morceau entier, "
               "vous l'affinez étape par étape, le Deluge le joue."),
            "atelier", page_color("Atelier"))
        self._new_song_pad.clicked.connect(self.guard(
            lambda: self.navigateRequested.emit("Atelier#Style")))
        self._sound_pad = ActionPad(
            tr("Créer un son"),
            tr("Un preset de synthé ou un kit de batterie, par genre ou au "
               "hasard, à écouter puis garder sur la carte."),
            "wand", page_color("Generator"))
        self._sound_pad.clicked.connect(
            self.guard(lambda: self.navigateRequested.emit(
                "Generator#Preset de synthé")))
        self._continue_pad = ActionPad(
            tr("Continuer un morceau du Deluge"),
            tr("Ouvrez dans l'atelier un morceau enregistré sur la machine, "
               "et ajoutez-lui pistes, clips et sections."),
            "song", page_color("Songs"))
        self._continue_pad.clicked.connect(
            self.guard(lambda: self.songRequested.emit()))
        self._explore_pad = ActionPad(
            tr("Explorer mes sons"),
            tr("Échantillons, presets, kits et morceaux de la carte : "
               "écouter, chercher, ranger."),
            "samples", page_color("Samples"))
        self._explore_pad.clicked.connect(
            self.guard(lambda: self.navigateRequested.emit("Samples")))
        pads = [self._new_song_pad, self._continue_pad, self._sound_pad,
                self._explore_pad]
        ActionPad.grouper(pads)
        card.body().addLayout(grid)
        # Deux par rangée ; une seule colonne quand la place manque.
        self._grille_portes = GrilleAdaptative(scroll.viewport(), grid, pads,
                                               2, 1, 640)
        return card

    def _build_no_card(self) -> QWidget:
        """Sans carte : où l'indiquer — et ce qu'on peut déjà faire."""
        card = Card(tr("Votre carte Deluge"), color=page_color("Settings"))
        self._no_card = card
        texte = QLabel(tr(
            "Aucune carte n'est encore choisie. L'atelier et le générateur "
            "marchent déjà : vous pouvez composer et écouter. Pour écrire sur "
            "la carte et parcourir vos sons, indiquez où elle est — ou "
            "laissez l'application la chercher."))
        texte.setWordWrap(True)
        card.body().addWidget(texte)
        ligne = QHBoxLayout()
        ligne.setSpacing(8)
        self._card_folder_button = tool_button(
            tr("Indiquer le dossier"), "folder", color=page_color("Settings"))
        self._card_folder_button.clicked.connect(
            self.guard(lambda: self.settingsRequested.emit()))
        ligne.addWidget(self._card_folder_button)
        self._card_detect_button = tool_button(
            tr("Détecter la carte"), "search", color=page_color("Settings"))
        self._card_detect_button.clicked.connect(
            self.guard(lambda: self.detectRequested.emit()))
        ligne.addWidget(self._card_detect_button)
        ligne.addStretch(1)
        card.body().addLayout(ligne)
        card.setVisible(False)
        return card

    def _build_next_step(self) -> QWidget:
        """Le bandeau « et maintenant ? », caché quand il n'a rien à dire."""
        self._next_card = Card(tr("À faire maintenant"), color=self.color)
        body = self._next_card.body()

        row = QHBoxLayout()
        row.setSpacing(10)

        # Le pad de la suggestion, allumé à la couleur de l'endroit où elle
        # mène : sauvegarder est orange comme la santé, générer est magenta
        # comme le générateur.
        self._next_icon = LitPad("refresh", self.color, 34, halo=8)
        row.addWidget(self._next_icon)

        self._next_text = QLabel("—")
        self._next_text.setWordWrap(True)
        row.addWidget(self._next_text, 1)

        self._next_button = tool_button("", "", primary=True)
        self._next_button.clicked.connect(self.guard(self._do_next_step))
        row.addWidget(self._next_button)

        holder = QWidget()
        holder.setLayout(row)
        body.addWidget(holder)
        self._next_target = ""
        self._next_card.setVisible(False)
        return self._next_card

    def _do_next_step(self) -> None:
        """Le bouton du bandeau : analyser, ou aller là où ça se répare."""
        if self._next_target == "@scan":
            self._start_scan()
            return
        if self._next_target == "@backup":
            self.backupRequested.emit()
            return
        if self._next_target:
            self.navigateRequested.emit(self._next_target)

    def _fill_next_step(self, stats: dict, report=None) -> None:
        """Choisit **la** suggestion la plus utile, et la montre.

        L'ordre est celui de l'urgence réelle, pas celui des fonctions :
        on ne propose pas de fabriquer des presets à quelqu'un dont la carte
        n'a jamais été sauvegardée.
        """
        suggestion = self._next_suggestion(stats, report)
        if suggestion is None:
            # Le texte s'efface avec le bandeau : une suggestion cachée mais
            # périmée ressortirait telle quelle au prochain affichage.
            self._next_card.setVisible(False)
            self._next_target = ""
            self._next_text.setText("")
            self._next_button.setText("")
            return

        texte, bouton, cible, icone, teinte = suggestion
        self._next_target = cible
        self._next_text.setText(texte)
        self._next_button.setText(bouton)
        self._next_icon.set_icon(icone)
        self._next_icon.set_color(teinte)
        self._next_card.setVisible(True)

    def _next_suggestion(self, stats: dict, report=None):
        """``(phrase, bouton, destination, icône, couleur)`` ou ``None``."""
        if self.sd is None:
            return None

        compte = sum(int((stats or {}).get(cle, 0) or 0)
                     for cle in ("samples", "synths", "kits", "songs"))
        if compte == 0:
            return (tr("Cette carte n'a jamais été lue. L'analyse construit "
                       "l'index qui fait vivre toutes les autres pages — "
                       "elle ne modifie rien."),
                    tr("Analyser la carte"), "@scan", "refresh", self.color)

        anomalies = {i.code: i for i in getattr(report, "issues", ())}

        # Le diagnostic ne connaît que les sauvegardes faites par
        # l'application ; le miroir de la carte que l'utilisateur garde
        # (« SDCARD Deluge ») en est une aussi. Avec lui, la question n'est
        # plus « aucune sauvegarde » mais « ce qui lui manque » — juste
        # en dessous.
        manque = anomalies.get("NO_BACKUP")
        miroir = self.ctx.settings.card_backup_path()
        if manque is not None and (miroir is None or not miroir.is_dir()):
            return (tr("Aucune sauvegarde de cette carte. Avant toute "
                       "correction, une copie complète évite de perdre des "
                       "mois de travail."),
                    tr("Sauvegarder"), "Health#Sauvegardes", "backup",
                    page_color("Health"))

        # Ce que le Deluge vient d'enregistrer n'est nulle part ailleurs que
        # sur sa carte et dans la copie de travail : la sauvegarde de
        # l'utilisateur ne le reçoit que sur commande.
        travail = getattr(self.ctx, "card_work", None)
        en_retard = travail.backup_missing() if (
            travail is not None and travail.working_on_copy()) else 0
        if en_retard:
            return (counted(
                        en_retard,
                        N_("Votre sauvegarde n'a pas encore %d fichier de "
                           "la carte — ce que vous avez enregistré sur le "
                           "Deluge ou créé ici depuis sa dernière mise à "
                           "jour."),
                        N_("Votre sauvegarde n'a pas encore %d fichiers de "
                           "la carte — ce que vous avez enregistré sur le "
                           "Deluge ou créé ici depuis sa dernière mise à "
                           "jour.")),
                    tr("Mettre à jour la sauvegarde"), "@backup", "backup",
                    page_color("Health"))

        # Sans sortie audio, chaque écoute « joue » en silence : sous Linux,
        # l'AppImage sans le paquet libportaudio2.
        lecteur = getattr(self.ctx, "player", None)
        silence = lecteur.silence_reason() if lecteur is not None else ""
        if silence:
            return (tr("Les écoutes de l'ordinateur resteront muettes : %s.")
                    % silence,
                    tr("Voir l'écoute"), "Settings", "wave",
                    page_color("Settings"))

        absents = anomalies.get("MISSING_SAMPLE")
        if absents is not None and absents.count:
            return (counted(
                        absents.count,
                        N_("%d échantillon réclamé par des presets est "
                           "absent de la carte : ce pad restera muet sur la "
                           "machine."),
                        N_("%d échantillons réclamés par des presets sont "
                           "absents de la carte : ces pads resteront muets "
                           "sur la machine.")),
                    tr("Les retrouver"), "Health#Manquants", "warning",
                    page_color("Health"))

        doublons = anomalies.get("DUPLICATE_SAMPLE")
        if doublons is not None and doublons.count:
            return (counted(
                        doublons.count,
                        N_("%d fichier en double, vérifié octet par octet : "
                           "de la place à récupérer sans rien perdre."),
                        N_("%d fichiers en double, vérifiés octet par octet "
                           ": de la place à récupérer sans rien perdre.")),
                    tr("Voir les doublons"), "Health#Doublons", "copy",
                    page_color("Health"))

        inutilises = anomalies.get("ORPHAN_SAMPLE")
        if inutilises is not None and inutilises.count > 200:
            return (counted(
                        inutilises.count,
                        N_("%d échantillon ne sert à aucun preset, kit ni "
                           "morceau. L'archiver allège la carte sans rien "
                           "supprimer."),
                        N_("%d échantillons ne servent à aucun preset, kit "
                           "ni morceau. Les archiver allège la carte sans "
                           "rien supprimer.")),
                    tr("Les ranger"), "Health#Inutilisés", "folder",
                    page_color("Health"))

        # Rien ne cloche : pas de bandeau. Les portes d'entrée, juste
        # au-dessus, proposent déjà de créer.
        return None

    # -- le Deluge et le PC ---------------------------------------------------- #

    def _build_exchanges(self) -> QWidget:
        """« Le Deluge et le PC » : où en est le lien, ce qui attend le Deluge,
        ce qui en est arrivé, et la porte d'entrée des fichiers du PC.

        Le panneau a la couleur de la pastille du Deluge connecté. Avant lui,
        un échange ne laissait qu'un message de dix secondes dans la barre
        d'état, et rien ne disait ce qui attendait la prochaine connexion.
        """
        card = Card(tr("Le Deluge et le PC"), color=PAD_GREEN)
        self._exchanges_card = card
        body = card.body()

        haut = QHBoxLayout()
        haut.setContentsMargins(0, 0, 0, 0)
        haut.setSpacing(10)
        self._link_pad = LitPad("midi", GREY, 34, halo=8)
        haut.addWidget(self._link_pad)
        textes = QVBoxLayout()
        textes.setSpacing(2)
        self._link_state = QLabel("—")
        self._link_state.setWordWrap(True)
        textes.addWidget(self._link_state)
        self._link_detail = QLabel("")
        self._link_detail.setProperty("role", "subtitle")
        self._link_detail.setWordWrap(True)
        textes.addWidget(self._link_detail)
        haut.addLayout(textes, 1)
        self._sync_button = tool_button(tr("Synchroniser"), "refresh",
                                        color=PAD_GREEN)
        # Une lambda, pas ``emit`` lui-même : ``emit`` accepte tout, et
        # ``guard`` lui transmettrait le booléen de ``clicked``.
        self._sync_button.clicked.connect(
            self.guard(lambda: self.syncRequested.emit()))
        haut.addWidget(self._sync_button)
        self._send_button = tool_button(tr("Envoyer des fichiers…"),
                                        "import", color=PAD_GREEN)
        self._send_button.clicked.connect(
            self.guard(lambda: self.sendRequested.emit([], "")))
        haut.addWidget(self._send_button)
        self._goto_card_button = tool_button(tr("Carte du Deluge…"),
                                             "settings",
                                             color=page_color("Settings"))
        self._goto_card_button.clicked.connect(
            self.guard(lambda: self.navigateRequested.emit("Settings")))
        haut.addWidget(self._goto_card_button)
        hote = QWidget()
        hote.setLayout(haut)
        body.addWidget(hote)

        self._arrivals_title = QLabel(tr("Reçu du Deluge"))
        self._arrivals_title.setProperty("role", "subtitle")
        body.addWidget(self._arrivals_title)
        self._arrivals = QVBoxLayout()
        self._arrivals.setSpacing(2)
        body.addLayout(self._arrivals)

        ligne = QHBoxLayout()
        ligne.setContentsMargins(0, 0, 0, 0)
        self._backup_text = QLabel("")
        self._backup_text.setWordWrap(True)
        ligne.addWidget(self._backup_text, 1)
        self._backup_button = tool_button(tr("Mettre à jour la sauvegarde"),
                                          "backup",
                                          color=page_color("Health"))
        self._backup_button.clicked.connect(
            self.guard(lambda: self.backupRequested.emit()))
        ligne.addWidget(self._backup_button)
        self._backup_row = QWidget()
        self._backup_row.setLayout(ligne)
        body.addWidget(self._backup_row)

        self._drop_hint = QLabel(tr(
            "Glissez sur la fenêtre des sons, des presets ou un pack entier : "
            "ils partent sur le Deluge, le plan montré d'abord."))
        self._drop_hint.setWordWrap(True)
        self._drop_hint.setProperty("role", "subtitle")
        self._drop_hint.setStyleSheet(
            "QLabel { border: 1px dashed %s; border-radius: 8px;"
            " padding: 8px 10px; }" % with_alpha(PAD_GREEN, 0.55))
        body.addWidget(self._drop_hint)
        return card

    def refresh_exchanges(self) -> None:
        """Redessine le panneau « Le Deluge et le PC », et le bandeau qui
        peut en dépendre : l'état de la carte change — une comparaison avec
        la sauvegarde aboutit, une synchronisation finit — sans que le reste
        du tableau de bord ait bougé. Le diagnostic n'est pas relancé."""
        if not self._built or self.sd is None:
            return
        try:
            if self._dernier_etat is not None:
                self._fill_next_step(*self._dernier_etat)
            self._fill_exchanges()
        except Exception:  # noqa: BLE001 - rempart, cf. SPEC §6.3
            log.exception("panneau des échanges non rempli")

    def _fill_exchanges(self) -> None:
        travail = getattr(self.ctx, "card_work", None)
        role = self.ctx.settings.card_role(self.sd.root)
        lien = getattr(self.ctx, "link", None)
        connecte = bool(lien is not None and lien.is_connected)
        usb = bool(travail is not None and travail.files() is not None)
        sur_la_copie = role == "travail" and travail is not None

        self._sync_button.setVisible(sur_la_copie)
        self._send_button.setVisible(role != "sauvegarde")
        self._goto_card_button.setVisible(role == "sauvegarde")
        self._drop_hint.setVisible(role != "sauvegarde")
        clear_layout(self._arrivals)
        arrivees = travail.arrivals(6) if sur_la_copie else []
        self._arrivals_title.setVisible(bool(arrivees))
        for quand, rel in arrivees:
            self._arrivals.addWidget(self._arrival_row(quand, rel))
        manque = travail.backup_missing() if sur_la_copie else 0
        # Le bandeau « à faire maintenant » le dit déjà : pas deux fois.
        self._backup_row.setVisible(bool(manque)
                                    and self._next_target != "@backup")
        if manque:
            self._backup_text.setText(
                counted(manque,
                        N_("Votre sauvegarde n'a pas encore %d fichier de la "
                           "carte."),
                        N_("Votre sauvegarde n'a pas encore %d fichiers de "
                           "la carte.")))

        if role == "sauvegarde":
            self._set_link(GREY, "backup",
                           tr("Vous regardez la sauvegarde de la carte, en "
                              "lecture seule."),
                           tr("Pour échanger avec le Deluge, l'application "
                              "travaille sur sa carte : Réglages ▸ Carte du "
                              "Deluge."))
            return
        if not sur_la_copie:
            self._set_link(PAD_CYAN, "folder",
                           tr("Carte ouverte directement dans un lecteur du "
                              "PC.") if role == "carte"
                           else tr("Carte ouverte directement."),
                           tr("Ce que vous y envoyez est copié tout de suite. "
                              "Avec le firmware 1.3, la carte peut rester "
                              "dans le Deluge : Réglages ▸ Carte du Deluge."))
            return

        if travail.busy:
            couleur, icone, etat = (PAD_AMBER, "refresh",
                                    tr("Synchronisation avec le Deluge…"))
        elif usb:
            couleur, icone, etat = (PAD_GREEN, "midi",
                                    tr("Deluge branché : sa carte s'ouvre par "
                                       "le câble USB."))
        elif connecte:
            couleur, icone, etat = (GOLD, "midi",
                                    tr("Deluge branché, mais sa carte ne "
                                       "s'ouvre pas par USB : il faut le "
                                       "firmware 1.3."))
        else:
            couleur, icone, etat = GREY, "midi", tr("Deluge débranché.")
        details = [travail.pending_text() + "." if travail.pending
                   else tr("Tout ce qui est ici est aussi sur le Deluge.")]
        derniers = travail.exchanges(1)
        if derniers:
            details.append(tr("Dernier échange %s : %s.")
                           % (_quand(derniers[0].when), derniers[0].summary()))
        self._set_link(couleur, icone, etat, " ".join(details))
        self._sync_button.setEnabled(usb and not travail.busy)

    def _set_link(self, couleur: str, icone: str, etat: str,
                  detail: str) -> None:
        self._link_pad.set_color(couleur)
        self._link_pad.set_icon(icone)
        self._link_state.setText(etat)
        self._link_detail.setText(detail)

    def _arrival_row(self, quand: float, rel: str) -> QWidget:
        """Une ligne « reçu du Deluge », qui ouvre le fichier sur sa page."""
        cle, nature = ARRIVAL_PAGES.get(rel.split("/", 1)[0].upper(),
                                        ("Samples", N_("fichier")))
        cible = "%s#%s" % (cle, rel)
        ligne = _LigneAnomalie(cible)
        disposition = QHBoxLayout(ligne)
        disposition.setContentsMargins(0, 2, 0, 2)
        disposition.setSpacing(8)
        pastille = QLabel("●")
        pastille.setStyleSheet("color: %s;" % page_color(cle))
        disposition.addWidget(pastille)
        disposition.addWidget(ElidedLabel(Path(rel).stem), 1)
        for texte, largeur in ((tr(nature), 70), (_quand(quand), 130)):
            etiquette = QLabel(texte)
            etiquette.setProperty("role", "subtitle")
            etiquette.setFixedWidth(largeur)
            disposition.addWidget(etiquette)
        fleche = QLabel("›")
        fleche.setStyleSheet("color: %s;" % GREY)
        disposition.addWidget(fleche)
        ligne.setToolTip(tr("%s\n\nCliquez pour l'ouvrir.") % rel)
        ligne.clicked.connect(
            self.guard(lambda _c=False, d=cible: self.navigateRequested.emit(d)))
        return ligne

    def _build_tiles(self) -> QWidget:
        """Les six tuiles chiffrées."""
        card = Card(tr("Contenu de la carte"), color=self.color)
        self._tiles_card = card
        grid = QGridLayout()
        grid.setSpacing(8)

        # Chaque tuile qui mène à une page prend **la couleur de cette
        # page** : le cyan veut dire « échantillons » partout dans
        # l'application, sur l'onglet de la page comme ici. Les deux tuiles
        # qui ne mènent nulle part gardent une teinte neutre et n'affichent
        # pas de curseur de main : une tuile qui ne réagit pas ne doit pas
        # faire croire qu'elle est cliquable.
        definitions = (
            ("samples", tr("Échantillons"), "samples", page_color("Samples"),
             "Samples"),
            ("synths", tr("Presets de synthé"), "synth", page_color("Synths"),
             "Synths"),
            ("kits", tr("Kits"), "kit", page_color("Kits"), "Kits"),
            ("songs", tr("Morceaux"), "song", page_color("Songs"), "Songs"),
            ("audio", tr("Durée d'audio"), "wave", pad_color(5), ""),
            ("space", tr("Espace libre"), "backup", pad_color(7), ""),
        )
        self._tiles_grid = grid
        self._tile_order = [definition[0] for definition in definitions]
        for index, (key, label, icon, colour, target) in enumerate(definitions):
            tile = StatTile(label, "—", colour, icon)
            tile.set_clickable(bool(target))
            if target:
                tile.clicked.connect(
                    self.guard(lambda _c=False, t=target:
                               self.navigateRequested.emit(t)))
                tile.setToolTip(tr("Ouvrir la page « %s »") % label)
            grid.addWidget(tile, index // 3, index % 3)
            self._tiles[key] = tile
        card.body().addLayout(grid)
        return card

    def _build_card_info(self) -> QWidget:
        card = Card(tr("Carte"), color=self.color)
        body = card.body()

        self._card_path = ElidedLabel("—")
        self._card_path.setProperty("role", "mono")
        body.addWidget(self._card_path)

        self._space_bar = QProgressBar()
        self._space_bar.setTextVisible(False)
        self._space_bar.setFixedHeight(8)
        body.addWidget(self._space_bar)

        self._card_detail = QLabel("—")
        self._card_detail.setProperty("role", "subtitle")
        # Retour à la ligne : sans lui, la phrase sur la copie dans un
        # dossier imposait sa longueur entière (900 px) comme largeur
        # minimale, et tout le tableau de bord partait sous une barre de
        # défilement horizontale dès 980 px.
        self._card_detail.setWordWrap(True)
        body.addWidget(self._card_detail)

        row = QHBoxLayout()
        row.setSpacing(8)
        self._last_scan = QLabel("—")
        self._last_scan.setProperty("role", "subtitle")
        self._last_scan.setWordWrap(True)
        row.addWidget(self._last_scan, 1)

        # Plus dans la barre du haut : l'index se tient à jour tout seul, au
        # démarrage et après chaque échange avec le Deluge. Relire toute la
        # carte reste possible, ici, au menu Fichier et sous Ctrl+R.
        self._scan_button = tool_button(
            tr("Analyser la carte"), "refresh",
            tr("Relit la carte et met l'index à jour  (Ctrl+R)"),
            color=self.color)
        # Une lambda, pas la méthode : ``guard`` transmettrait le booléen de
        # ``clicked`` au paramètre ``full``. Le bouton ne faisait une analyse
        # incrémentale que par ce hasard, quand Ctrl+R relisait tout (117 s
        # sur la carte de l'utilisateur, 5 novembre 2026).
        self._scan_button.clicked.connect(
            self.guard(lambda: self._start_scan()))
        row.addWidget(self._scan_button)

        self._stop_button = tool_button(tr("Arrêter"), "stop",
                                        tr("Interrompre l'analyse en cours"))
        self._stop_button.clicked.connect(self.guard(self._stop_scan))
        self._stop_button.setVisible(False)
        row.addWidget(self._stop_button)

        body.addLayout(row)
        return card

    def _build_health(self) -> QWidget:
        card = Card(tr("État de santé"), color=page_color("Health"))
        body = card.body()

        row = QHBoxLayout()
        row.setSpacing(14)
        self._score = ScoreRing(size=84)
        row.addWidget(self._score)
        self._verdict = QLabel(tr("Analyse non lancée"))
        self._verdict.setProperty("role", "subtitle")
        self._verdict.setWordWrap(True)
        row.addWidget(self._verdict, 1)
        body.addLayout(row)

        self._issues = QVBoxLayout()
        self._issues.setSpacing(3)
        body.addLayout(self._issues)

        open_health = tool_button(tr("Voir le détail"), "health",
                                  tr("Ouvrir le diagnostic complet"),
                                  color=page_color("Health"))
        open_health.clicked.connect(
            self.guard(lambda: self.navigateRequested.emit("Health")))
        body.addWidget(open_health)
        return card

    def _build_folders(self) -> QWidget:
        # Un hôte que la présence de la carte montre ou cache, et dedans le
        # panneau, réservé au niveau avancé : deux maîtres, deux widgets.
        self._folders_host = QWidget()
        hote = QVBoxLayout(self._folders_host)
        hote.setContentsMargins(0, 0, 0, 0)
        card = avance(Card(tr("Répartition des échantillons"),
                           color=page_color("Samples")))
        self._folders = QVBoxLayout()
        self._folders.setSpacing(4)
        card.body().addLayout(self._folders)
        hote.addWidget(card)
        return self._folders_host

    # -- analyse ------------------------------------------------------------ #

    def update_index(self) -> bool:
        """Relit les fichiers modifiés depuis la dernière analyse.

        Appelé au démarrage par la fenêtre : une analyse **incrémentale**,
        qui ne fait que lire la carte. Rend ``False`` s'il n'y a rien à faire
        — pas de carte, index vide (la première analyse reste un geste de
        l'utilisateur), ou analyse déjà en cours.
        """
        if self.sd is None or self._worker is not None:
            return False
        self._ensure_built()
        stats = self._stats()
        if not any(int(stats.get(cle, 0) or 0)
                   for cle in ("samples", "synths", "kits", "songs")):
            return False
        self._auto_scan = True
        self._start_scan(full=False)
        return self._worker is not None

    def _start_scan(self, full: bool = False) -> None:
        """Lance l'analyse de la carte dans un fil séparé.

        Incrémentale par défaut, comme le promet le manuel : seuls les
        fichiers changés sont relus. ``full`` relit tout — Réglages ▸ Analyse
        de la carte ▸ [Tout réanalyser].
        """
        card = self.card_or_warn()
        if card is None:
            return
        if self._worker is not None:
            self.say(tr("Une analyse est déjà en cours."))
            return

        settings = self.ctx.settings
        self._scan_button.setEnabled(False)
        self._stop_button.setVisible(True)
        self._progress.setVisible(True)
        self._progress.set_busy(True)
        self._progress_label.setVisible(True)
        self._progress_label.setText(tr("Inventaire de la carte…"))

        self._worker = self.run(
            scan_card, card, self.lib,
            compute_hash=bool(settings.scan_hash),
            analyze=bool(settings.scan_analyze),
            full=bool(full),
            on_result=self.guard(self._scan_done),
            on_progress=self._scan_progress,
            on_error=self.guard(self._scan_failed),
            title=tr("Analyse de la carte"))

    def _stop_scan(self) -> None:
        if self._worker is not None:
            self._worker.cancel()
            self.say(tr("Arrêt demandé…"))

    def _scan_progress(self, payload) -> None:
        """Affiche l'avancement sans jamais lever."""
        try:
            message = getattr(payload, "message", "") or ""
            current = getattr(payload, "current", 0) or 0
            total = getattr(payload, "total", 0) or 0
            self._progress.set_progress(int(current), int(total))
            self._progress_label.setText(
                f"{message} ({current}/{total})" if total else message)
        except Exception as exc:  # noqa: BLE001
            log.debug("affichage de l'avancement impossible : %s", exc)

    def _scan_end(self) -> None:
        self._worker = None
        self._scan_button.setEnabled(True)
        self._stop_button.setVisible(False)
        self._progress.setVisible(False)
        self._progress_label.setVisible(False)

    def _scan_done(self, result) -> None:
        automatique, self._auto_scan = self._auto_scan, False
        self._scan_end()
        if result is None:
            return
        if automatique:
            relus = (result.samples + result.presets + result.kits
                     + result.songs - result.skipped)
            self.say(tr("Index à jour : rien n'a changé sur la carte.")
                     if relus <= 0 else
                     counted(relus,
                             N_("Index à jour : %d fichier relu depuis la "
                                "dernière analyse."),
                             N_("Index à jour : %d fichiers relus depuis la "
                                "dernière analyse.")))
        else:
            self.say(result.summary())
        if result.errors:
            log.warning("analyse terminée avec %d erreur(s)",
                        len(result.errors))
        # La fenêtre répond à ``scanFinished`` en rafraîchissant la page
        # visible — celle-ci, le plus souvent. Se rafraîchir aussi soi-même
        # coûtait un second diagnostic de santé après chaque analyse ; on ne
        # le fait que si personne n'écoute. Le drapeau, pas ``receivers()`` :
        # Qt y verrouille la liste des connexions, et un fil de travail qui
        # se termine peut tenir ce verrou en attendant celui de Python — deux
        # tests s'y sont figés, ici même, sur les machines Windows de GitHub
        # (9 novembre 2026).
        if not self.scan_listened:
            self._refresh()
        self.scanFinished.emit()

    def _scan_failed(self, message: str) -> None:
        self._auto_scan = False
        self._scan_end()
        self.say(tr("Analyse impossible : %s") % message)

    # -- rafraîchissement --------------------------------------------------- #

    def _refresh(self) -> None:
        self._fill_song()
        carte = bool(self.ctx.has_card)
        self._no_card.setVisible(not carte)
        for panneau in (self._exchanges_card, self._tiles_card,
                        self._health_row, self._folders_host):
            panneau.setVisible(carte)
        if not carte:
            self._next_card.setVisible(False)
            self._next_target = ""
            return
        stats = self._stats()
        self._fill_tiles(stats)
        self._fill_card_info(stats)
        rapport = self._fill_health(stats)
        self._dernier_etat = (stats, rapport)
        self._fill_next_step(stats, rapport)
        self.refresh_exchanges()
        self._fill_folders()

    def _stats(self) -> dict:
        try:
            return self.lib.stats()
        except Exception as exc:  # noqa: BLE001
            log.debug("statistiques indisponibles : %s", exc)
            return {}

    def _fill_tiles(self, stats: dict) -> None:
        self._tiles["samples"].set_value(integer(stats.get("samples", 0)))
        self._tiles["synths"].set_value(stats.get("synths", 0))
        self._tiles["kits"].set_value(stats.get("kits", 0))
        self._tiles["songs"].set_value(stats.get("songs", 0))
        self._tiles["audio"].set_value(
            human_duration(stats.get("sample_seconds", 0)))

        free, total = (0, 0)
        if self.sd is not None:
            try:
                free, total = self.sd.free_space()
            except Exception as exc:  # noqa: BLE001
                log.debug("espace disque indisponible : %s", exc)
        self._tiles["space"].set_value(human_size(free) if total else "—")
        # Sur une copie dans un dossier, ces chiffres sont ceux du disque de
        # l'ordinateur, pas ceux d'une carte.
        sur_carte = self.sd is None or self.sd.is_volume
        self._tiles["space"].set_label(
            tr("Espace libre") if sur_carte else tr("Libre sur le disque"))

    def _fill_card_info(self, stats: dict) -> None:
        if self.sd is None:
            self._card_path.setText(tr("Aucune carte"))
            return
        self._card_path.setText(str(self.sd.root))

        free, total = 0, 0
        try:
            free, total = self.sd.free_space()
        except Exception as exc:  # noqa: BLE001
            log.debug("espace disque indisponible : %s", exc)

        if total > 0:
            used = total - free
            self._space_bar.setRange(0, 100)
            self._space_bar.setValue(int(round(used / total * 100)))
            echantillons = human_size(stats.get('sample_bytes', 0))
            if self.sd.is_volume:
                self._card_detail.setText(
                    tr("%s utilisés sur %s — dont %s d'échantillons")
                    % (human_size(used), human_size(total), echantillons))
            else:
                self._card_detail.setText(
                    tr("Copie dans un dossier : %s d'échantillons. Le disque "
                       "qui la contient a %s libres sur %s — une carte SD, "
                       "elle, fait souvent 32 Gio.")
                    % (echantillons, human_size(free), human_size(total)))
        else:
            self._space_bar.setRange(0, 100)
            self._space_bar.setValue(0)
            self._card_detail.setText(tr("Espace disque indisponible."))

        last = stats.get("last_scan") or ""
        if last:
            self._last_scan.setText(
                tr("Dernière analyse : %s") % human_datetime(last))
        else:
            self._last_scan.setText(
                tr("Carte jamais analysée — lancez l'analyse pour remplir "
                   "les pages."))

    def _fill_health(self, stats: dict | None = None):
        """Résume la santé : score et trois anomalies les plus graves.

        Rend le rapport, dont le bandeau « à faire maintenant » se sert :
        le calculer une seconde fois pour lui serait absurde.

        Le diagnostic reste dans le fil de l'interface : 0,21 s sur la carte
        de l'utilisateur. Il ne l'a pas toujours été — 0,96 s, lancé deux fois
        à chaque visite, soit deux secondes de fenêtre figée — avant que le
        repérage des fichiers parasites ne passe à ``os.scandir`` et que la
        fenêtre ne cesse de rafraîchir deux fois chaque page affichée.

        **Tant que la carte n'a pas été analysée, aucun score n'est affiché.**
        Sur un index vide, les contrôles ne trouvent rien à signaler et la
        note monte à 98/100 : annoncer « carte en très bon état » alors que
        rien n'a été vérifié serait un mensonge.
        """
        clear_layout(self._issues)

        if self.sd is None:
            return None

        counted = sum(int((stats or {}).get(key, 0) or 0)
                      for key in ("samples", "synths", "kits", "songs"))
        if counted == 0:
            self._score.setText("—")
            self._score.set_color(GREY)
            self._verdict.setText(
                tr("Carte pas encore analysée : l'état de santé sera calculé "
                   "après la première analyse."))
            return None
        try:
            from ...core import health as health_mod

            report = health_mod.check_card(
                self.sd, self.lib,
                backup_dir=self.ctx.settings.backup_path())
        except Exception as exc:  # noqa: BLE001
            log.debug("diagnostic impossible : %s", exc)
            self._score.setText("—")
            self._verdict.setText(tr("Diagnostic indisponible."))
            return None

        self._score.setText(f"{report.score}")
        self._score.set_color(self._score_colour(report.score))
        self._verdict.setText(report.verdict())

        worst = sorted(report.issues,
                       key=lambda i: ({"error": 0, "warn": 1, "info": 2}
                                      .get(i.severity, 3), -i.count))
        for issue in worst[:3]:
            cible = ISSUE_DESTINATION.get(issue.code, "Health#Rapport")
            row = _LigneAnomalie(cible)
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 2, 0, 2)
            layout.setSpacing(6)

            dot = QLabel("●")
            dot.setStyleSheet(f"color: {severity_color(issue.severity)};")
            layout.addWidget(dot)

            text = ElidedLabel(f"{issue.title} ({issue.count})")
            layout.addWidget(text, 1)

            fleche = QLabel("›")
            fleche.setStyleSheet(f"color: {GREY};")
            layout.addWidget(fleche)

            row.setToolTip(tr("%s\n\nCliquez pour ouvrir « %s ».")
                           % (issue.detail, _lieu(cible)))
            row.clicked.connect(
                self.guard(lambda _c=False, d=cible:
                           self.navigateRequested.emit(d)))
            self._issues.addWidget(row)

        if not worst:
            ok = QLabel(tr("Aucune anomalie détectée."))
            ok.setStyleSheet(f"color: {PAD_GREEN};")
            self._issues.addWidget(ok)
        return report

    @staticmethod
    def _score_colour(score: int) -> str:
        if score >= 90:
            return PAD_GREEN
        if score >= 70:
            return GOLD
        if score >= 40:
            return "#FF8C1A"
        return PAD_MAGENTA

    def _fill_folders(self) -> None:
        """Barres colorées montrant où se trouvent les échantillons."""
        clear_layout(self._folders)

        try:
            folders = self.lib.folders("sample")
        except Exception as exc:  # noqa: BLE001
            log.debug("répartition indisponible : %s", exc)
            folders = []
        if not folders:
            empty = QLabel(tr("Lancez une analyse pour voir la répartition."))
            empty.setProperty("role", "subtitle")
            self._folders.addWidget(empty)
            return

        # On regroupe par dossier de deuxième niveau : « SAMPLES/DRUMS »
        # plutôt que chacun de ses vingt sous-dossiers.
        grouped: dict[str, int] = {}
        for name, count in folders:
            parts = [p for p in str(name).split("/") if p]
            key = "/".join(parts[:2]) if len(parts) > 1 else (parts[0]
                                                              if parts else "—")
            grouped[key] = grouped.get(key, 0) + int(count)

        ranked = sorted(grouped.items(), key=lambda kv: -kv[1])[:TOP_FOLDERS]
        biggest = max((count for _n, count in ranked), default=1)

        for index, (name, count) in enumerate(ranked):
            row = QWidget()
            layout = QHBoxLayout(row)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(8)

            label = ElidedLabel(name)
            label.setFixedWidth(220)
            # Politique fixe : celle d'un libellé élidé est « ignorée », et
            # la disposition lui donnait alors zéro pixel malgré sa largeur
            # fixe — la barre voisine se dessinait par-dessus le nom du
            # dossier. Le défaut datait d'avant la refonte ; il ne se voyait
            # qu'en faisant défiler le tableau de bord.
            label.setSizePolicy(QSizePolicy.Policy.Fixed,
                                QSizePolicy.Policy.Preferred)
            label.setToolTip(name)
            layout.addWidget(label)

            # Une rangée de pads plutôt qu'une barre : la répartition se lit
            # comme un niveau sur la machine.
            bar = SegmentMeter(segments=32, color=pad_color(index))
            bar.set_value(int(count), int(biggest))
            layout.addWidget(bar, 1)

            value = QLabel(str(count))
            value.setFixedWidth(60)
            value.setAlignment(Qt.AlignmentFlag.AlignRight
                               | Qt.AlignmentFlag.AlignVCenter)
            value.setProperty("role", "subtitle")
            layout.addWidget(value)

            self._folders.addWidget(row)
