# -*- coding: utf-8 -*-
"""L'éditeur de clip : le rouleau en grand, dans une fenêtre à part.

Dans l'atelier, le rouleau loge toutes ses hauteurs dans la hauteur du
panneau : huit à dix pixels par note, au niveau avancé. Ici il a la
fenêtre pour lui (:class:`~.widgets.atelierviews.ClipView` en mode
défilant) : tout le clavier, des rangées de taille fixe, la molette, deux
barres, un grossissement dans chaque sens.

La fenêtre n'est qu'une **seconde vue** du clip choisi dans l'atelier : la
page (:class:`~.pages.atelier.AtelierPage`) lui donne ce qu'elle montre
(:meth:`ClipEditor.show_clip`), branche ses commandes sur ses propres
gestes, et tient les deux rouleaux à jour ensemble. Elle ne sait rien du
morceau.
"""

from __future__ import annotations

import logging

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QVBoxLayout,
                             QWidget)

from ..core import theory
from ..i18n import tr
from . import aide
from .pages.base import tool_button
from .theme import GOLD, PAD, PANEL_LO
from .widgets.atelierviews import ClipView
from .widgets.common import RangeeSouple, pad_dot, window_store

log = logging.getLogger(__name__)

__all__ = ["ClipEditor", "place_text"]

#: Où la fenêtre garde sa place et sa taille.
_GEOMETRY_KEY = "clipeditor/geometry"

#: Un clic sur + ou − : un quart de plus, ou de moins.
_ZOOM = 1.25


def place_text(step: int) -> str:
    """La place d'un pas, dite en musique : « mesure 2, temps 3 » — et la
    double croche quand il ne tombe pas sur le temps."""
    step = int(step)
    bar, beat, sixteenth = step // 16 + 1, step % 16 // 4 + 1, step % 4 + 1
    if sixteenth == 1:
        return tr("mesure %d, temps %d") % (bar, beat)
    return tr("mesure %d, temps %d, double croche %d") % (bar, beat,
                                                           sixteenth)


class ClipEditor(QWidget):
    """La fenêtre de l'éditeur de clip.

    Ses commandes sont des attributs publics : la page y branche ses gestes.
    """

    #: Espace : écouter le clip, ou arrêter.
    playRequested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setObjectName("ClipEditor")
        self.setWindowTitle(tr("Éditeur de clip — Noctiluca"))
        self.setStyleSheet("QWidget#ClipEditor { background: %s; }"
                           % PANEL_LO)
        self.resize(1280, 760)
        self._build()
        # Espace est un raccourci de la fenêtre, pas une touche qu'elle
        # reçoit : un bouton cliqué garde le clavier, et la prenait pour lui
        # — après [En boucle], Espace éteignait la boucle.
        espace = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        espace.setContext(Qt.ShortcutContext.WindowShortcut)
        espace.activated.connect(self.playRequested.emit)
        self._restore_place()
        aide.expliquer(self, "ClipEditor")

    # -- construction ------------------------------------------------------- #

    def _build(self) -> None:
        colonne = QVBoxLayout(self)
        colonne.setContentsMargins(PAD, PAD, PAD, PAD)
        colonne.setSpacing(8)

        entete = QHBoxLayout()
        entete.setSpacing(8)
        self._dot = QLabel()
        self._dot.setFixedSize(16, 16)
        entete.addWidget(self._dot)
        #: La piste, le clip, sa longueur.
        self.title = QLabel("")
        self.title.setProperty("role", "title")
        entete.addWidget(self.title, 1)
        colonne.addLayout(entete)

        # L'écoute, défaire, le pinceau, le grossissement : une rangée
        # souple — à 980 px elle passe sur deux lignes au lieu de couper.
        outils = RangeeSouple()
        self.listen_button = tool_button(tr("Écouter le clip"), "play",
                                         primary=True)
        outils.addWidget(self.listen_button)
        self.loop_button = tool_button(tr("En boucle"), "loop")
        self.loop_button.setCheckable(True)
        outils.addWidget(self.loop_button)
        self.context_button = tool_button(tr("Avec le morceau"), "song")
        self.context_button.setCheckable(True)
        outils.addWidget(self.context_button)
        self.undo_button = tool_button(tr("Défaire"), "undo")
        outils.addWidget(self.undo_button)
        self.redo_button = tool_button(tr("Refaire"), "redo")
        outils.addWidget(self.redo_button)

        #: Le pinceau des conditions, au niveau avancé seulement.
        self._brush_tools = QWidget()
        pinceau = QHBoxLayout(self._brush_tools)
        pinceau.setContentsMargins(0, 0, 0, 0)
        pinceau.setSpacing(6)
        pinceau.addWidget(QLabel(tr("Clic gauche")))
        self.brush = QComboBox()
        self.brush.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToContents)
        pinceau.addWidget(self.brush)
        outils.addWidget(self._brush_tools)

        grossir = QWidget()
        rangee = QHBoxLayout(grossir)
        rangee.setContentsMargins(0, 0, 0, 0)
        rangee.setSpacing(6)
        rangee.addWidget(QLabel(tr("Hauteurs")))
        self.zoom_out_rows = tool_button("", "minus")
        self.zoom_in_rows = tool_button("", "plus")
        rangee.addWidget(self.zoom_out_rows)
        rangee.addWidget(self.zoom_in_rows)
        rangee.addWidget(QLabel(tr("Temps")))
        self.zoom_out_time = tool_button("", "minus")
        self.zoom_in_time = tool_button("", "plus")
        rangee.addWidget(self.zoom_out_time)
        rangee.addWidget(self.zoom_in_time)
        self.fit_button = tool_button(tr("Tout voir"), "expand")
        rangee.addWidget(self.fit_button)
        outils.addWidget(grossir)
        colonne.addLayout(outils)

        #: Le rouleau, en mode défilant.
        self.view = ClipView(scrollable=True)
        self.view.setMinimumHeight(260)
        self.view.cellHovered.connect(self._hovered)
        colonne.addWidget(self.view, 1)

        pied = QHBoxLayout()
        pied.setSpacing(12)
        #: Ce que porte le clip : « 32 notes sur 4 mesures. »
        self.info = QLabel("")
        self.info.setProperty("role", "subtitle")
        pied.addWidget(self.info)
        #: Sous la souris : le nom de la note, sa place.
        self.readout = QLabel("")
        self.readout.setProperty("role", "mono")
        pied.addWidget(self.readout, 1)
        self._pitch_label = QLabel(tr("Hauteur"))
        pied.addWidget(self._pitch_label)
        self.octave_down_button = tool_button(tr("Octave −"), "chevron-down")
        pied.addWidget(self.octave_down_button)
        self.octave_up_button = tool_button(tr("Octave +"), "plus")
        pied.addWidget(self.octave_up_button)
        colonne.addLayout(pied)

        self.zoom_out_rows.clicked.connect(
            lambda: self.view.zoom_rows(1.0 / _ZOOM))
        self.zoom_in_rows.clicked.connect(lambda: self.view.zoom_rows(_ZOOM))
        self.zoom_out_time.clicked.connect(
            lambda: self.view.zoom_time(1.0 / _ZOOM))
        self.zoom_in_time.clicked.connect(lambda: self.view.zoom_time(_ZOOM))
        self.fit_button.clicked.connect(self.view.fit)

    # -- ce qu'elle montre -------------------------------------------------- #

    def show_clip(self, clip, color: str = GOLD, rows=None,
                  editable: bool = False, title: str = "", info: str = "",
                  notes: bool = True) -> None:
        """Montre ``clip`` (``None`` : aucun), à la couleur de sa piste.
        ``title`` dit la piste et le clip ; ``info``, ce qu'il porte ;
        ``notes`` : c'est un clip de notes, qui a des octaves."""
        self.view.set_clip(clip, color or GOLD, rows, editable=editable)
        self._dot.setPixmap(pad_dot(color or GOLD, 14))
        self.title.setText(title)
        self.setWindowTitle(tr("%s — Éditeur de clip — Noctiluca") % title
                            if title else tr("Éditeur de clip — Noctiluca"))
        self.info.setText(info)
        self.readout.setText("")
        self.listen_button.setEnabled(clip is not None)
        for piece in (self.octave_down_button, self.octave_up_button):
            piece.setEnabled(clip is not None and bool(notes))

    def set_advanced(self, advanced: bool) -> None:
        """Le niveau de l'interface : le pinceau des conditions ne paraît
        qu'au niveau avancé."""
        self._brush_tools.setVisible(bool(advanced))

    def _hovered(self, case) -> None:
        """La case sous la souris : « Mi3 — mesure 2, temps 3 »."""
        if not case:
            self.readout.setText("")
            return
        quoi, pas = case
        nom = theory.note_to_name(int(quoi)) if isinstance(quoi, int) \
            else tr(str(quoi))
        self.readout.setText("%s — %s" % (nom, place_text(pas)))

    # -- le clavier, la place ------------------------------------------------ #

    def keyPressEvent(self, event) -> None:  # noqa: N802 - API Qt
        """Échap ferme ; Ctrl+Z et Ctrl+Y défont et refont — les raccourcis
        de l'atelier ne portent pas jusqu'à cette fenêtre. (Espace, qu'un
        bouton prendrait pour lui, est un raccourci : cf. ``__init__``.)"""
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        elif event.matches(QKeySequence.StandardKey.Undo):
            self.undo_button.click()
        elif event.matches(QKeySequence.StandardKey.Redo):
            self.redo_button.click()
        else:
            super().keyPressEvent(event)

    def _restore_place(self) -> None:
        try:
            place = window_store().value(_GEOMETRY_KEY)
            if place is not None:
                self.restoreGeometry(place)
        except Exception as exc:        # noqa: BLE001 - une place, rien de plus
            log.debug("place de l'éditeur non reprise : %s", exc)

    def closeEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            window_store().setValue(_GEOMETRY_KEY, self.saveGeometry())
        except Exception as exc:        # noqa: BLE001
            log.debug("place de l'éditeur non gardée : %s", exc)
        super().closeEvent(event)
