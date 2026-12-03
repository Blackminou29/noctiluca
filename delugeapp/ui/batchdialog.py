# -*- coding: utf-8 -*-
"""« Volume par lots » : la fenêtre qui montre le plan avant d'écrire.

Depuis les pages Presets, Kits et Morceaux : régler d'un coup le volume de
ce que la liste montre — ou des lignes qu'on y a choisies. La fenêtre dit
**sur quoi** porte le lot, **quoi** (un même écart en décibels, ou un même
cran), et, fichier par fichier, le cran d'avant et d'après et ce qui lui
arrive d'autre. Un lot de morceaux a deux réglages, un par nature de piste
(synthé, kit), et se récrit en place.

Elle ne lit ni n'écrit aucun fichier : la page lui donne les fichiers déjà
relevés (:func:`delugeapp.core.batch.survey`), elle refait le plan à chaque
réglage (:func:`~delugeapp.core.batch.plan`, pur calcul), et rend à la page
ce qu'on veut — :meth:`BatchDialog.wants` : appliquer ce plan, ou annuler le
dernier lot.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QAbstractItemView, QButtonGroup, QComboBox,
                             QDialog, QDoubleSpinBox, QGridLayout,
                             QHBoxLayout, QHeaderView, QLabel, QRadioButton,
                             QSpinBox, QTableWidget, QTableWidgetItem,
                             QVBoxLayout)

from ..core import batch
from ..i18n import N_, clock, counted, day_month, decimal, tr
from .pages.base import tool_button
from .theme import GOLD, PAD_WHITE, TEXT_SOFT, accent_qss

log = logging.getLogger(__name__)

__all__ = ["BatchDialog"]

#: Ce sur quoi porte le lot, compté : choisi, affiché, et tout court.
_CHOSEN = {
    "synth": (N_("Le preset choisi"), N_("Les %d presets choisis")),
    "kit": (N_("Le kit choisi"), N_("Les %d kits choisis")),
    "song": (N_("Le morceau choisi"), N_("Les %d morceaux choisis")),
}
_SHOWN = {
    "synth": (N_("Le preset affiché"), N_("Les %d presets affichés")),
    "kit": (N_("Le kit affiché"), N_("Les %d kits affichés")),
    "song": (N_("Le morceau affiché"), N_("Les %d morceaux affichés")),
}
_FILES = {
    "synth": (N_("%d preset"), N_("%d presets")),
    "kit": (N_("%d kit"), N_("%d kits")),
    "song": (N_("%d morceau"), N_("%d morceaux")),
}
#: Le nom de chaque réglage : un par rôle.
_ROLE_LABELS = {
    ("synth", "synth"): N_("Presets"),
    ("kit", "kit"): N_("Kits"),
    ("song", "synth"): N_("Pistes de synthé"),
    ("song", "kit"): N_("Pistes de kit"),
}
#: L'ordre des lignes de l'aperçu : ce qui change d'abord.
_ORDER = {"change": 0, "same": 1, "left": 2}


class _SignedSpin(QDoubleSpinBox):
    """Un écart en décibels qui dit toujours son sens : « +2,0 dB » — une
    montée se lit comme une baisse."""

    def textFromValue(self, value: float) -> str:  # noqa: N802 - API Qt
        text = super().textFromValue(value)
        return "+" + text if value > 0 else text


def _numbered(count: int, forms: tuple[str, str]) -> str:
    """« Le preset affiché », « Les 37 presets affichés »."""
    one, many = forms
    return tr(one) if count == 1 else tr(many) % count


class BatchDialog(QDialog):
    """La fenêtre de [Volume par lots…].

    ``shown`` : les fichiers que la liste montre, relevés ; ``chosen`` : les
    lignes choisies — proposées d'abord quand il y en a plusieurs ;
    ``filter_text`` : le filtre de la liste, en clair ; ``last`` : le
    dernier lot, que [Annuler le dernier lot] remettrait.
    """

    def __init__(self, kind: str, shown, chosen=(), filter_text: str = "",
                 last: "batch.Batch | None" = None, color: str = GOLD,
                 parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Volume par lots"))
        self.setMinimumSize(620, 420)
        self.resize(820, 560)
        try:
            self.setStyleSheet(accent_qss(color))
        except Exception as exc:        # noqa: BLE001 - une teinte, rien de plus
            log.debug("teinte de la fenêtre des lots impossible : %s", exc)
        self._kind = kind
        self._wanted = ""
        self._scopes: list[list] = []

        column = QVBoxLayout(self)
        column.setContentsMargins(16, 14, 16, 14)
        column.setSpacing(10)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)

        # Sur quoi : les lignes choisies s'il y en a plusieurs, sinon — et
        # toujours en second — ce que la liste montre.
        grid.addWidget(QLabel(tr("Sur")), 0, 0)
        self.scope = QComboBox()
        self.scope.setToolTip(tr(
            "Les fichiers que le lot règle : ceux que la liste montre sous "
            "sa recherche et son filtre, ou les lignes que vous y avez "
            "choisies quand il y en a plusieurs"))
        chosen, shown = list(chosen or ()), list(shown or ())
        if len(chosen) > 1:
            self._scopes.append(chosen)
            self.scope.addItem(_numbered(len(chosen), _CHOSEN[kind]))
        self._scopes.append(shown)
        label = _numbered(len(shown), _SHOWN[kind])
        self.scope.addItem(tr("%s — %s") % (label, filter_text)
                           if filter_text else label)
        self.scope.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.scope.setMinimumContentsLength(24)
        self.scope.activated.connect(lambda _i: self._refresh())
        grid.addWidget(self.scope, 0, 1, 1, 2)

        # Quoi : un même écart, ou un même cran.
        grid.addWidget(QLabel(tr("Faire")), 1, 0)
        self.shift_mode = QRadioButton(tr("Décaler le volume"))
        self.shift_mode.setToolTip(tr(
            "Chaque volume bouge du même écart, en décibels : les sons "
            "gardent leurs écarts entre eux"))
        self.level_mode = QRadioButton(tr("Donner le même cran"))
        self.level_mode.setToolTip(tr(
            "Tous les volumes prennent le même cran, de 0 à 50 comme sur "
            "l'écran de la machine : les écarts entre les sons s'effacent"))
        self._modes = QButtonGroup(self)
        self._modes.addButton(self.shift_mode)
        self._modes.addButton(self.level_mode)
        self.shift_mode.setChecked(True)
        modes = QHBoxLayout()
        modes.setSpacing(14)
        modes.addWidget(self.shift_mode)
        modes.addWidget(self.level_mode)
        modes.addStretch(1)
        grid.addLayout(modes, 1, 1, 1, 2)

        #: Un réglage par rôle : l'écart en décibels, ou le cran.
        self.shifts: dict[str, QDoubleSpinBox] = {}
        self.levels: dict[str, QSpinBox] = {}
        for rank, role in enumerate(batch.ROLES[kind]):
            grid.addWidget(QLabel(tr(_ROLE_LABELS[(kind, role)])),
                           2 + rank, 0)
            shift = _SignedSpin()
            shift.setRange(*batch.SHIFT_RANGE)
            shift.setSingleStep(batch.SHIFT_STEP)
            shift.setDecimals(1)
            shift.setSuffix(tr(" dB"))
            shift.setToolTip(tr(
                "L'écart, en décibels : −6 dB divise le niveau par deux. Le "
                "cran de la machine suit — à −6 dB, un cran 40 devient 28"))
            shift.valueChanged.connect(lambda _v: self._refresh())
            # Tout en bas, « tel quel » : une nature de piste qu'on ne règle
            # pas — d'office pour un morceau, qui en a deux (relecture du 3
            # décembre : ses kits passaient sinon au cran 25 sans qu'on y
            # touche).
            level = QSpinBox()
            level.setRange(-1, 50)
            level.setSpecialValueText(tr("tel quel"))
            level.setValue(-1 if kind == "song" else 25)
            level.setToolTip(tr(
                "Le cran à donner à tous, comme sur l'écran de la machine : "
                "de 0 à 50 ; tout en bas, « tel quel » ne les change pas"))
            level.valueChanged.connect(lambda _v: self._refresh())
            level.hide()
            self.shifts[role], self.levels[role] = shift, level
            grid.addWidget(shift, 2 + rank, 1,
                           Qt.AlignmentFlag.AlignLeft)
            grid.addWidget(level, 2 + rank, 1,
                           Qt.AlignmentFlag.AlignLeft)
        self._modes.buttonToggled.connect(lambda _b, _on: self._mode_changed())
        column.addLayout(grid)

        # L'aperçu : chaque fichier, son cran avant et après.
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            [tr("Fichier"), tr("Avant"), tr("Après"), tr("Remarque")])
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.NoSelection)
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        header = self.table.horizontalHeader()
        header.setHighlightSections(False)
        # Les colonnes des crans ont une largeur fixe, mesurée une fois le
        # tableau rempli (:meth:`_refresh`) : « à la largeur du contenu »,
        # elles se remesuraient à chaque case écrite — trente-quatre
        # secondes pour refaire l'aperçu de neuf cents presets.
        for index, mode in enumerate((QHeaderView.ResizeMode.Stretch,
                                      QHeaderView.ResizeMode.Fixed,
                                      QHeaderView.ResizeMode.Fixed,
                                      QHeaderView.ResizeMode.Stretch)):
            header.setSectionResizeMode(index, mode)
        column.addWidget(self.table, 1)

        #: Le plan, en une phrase.
        self.summary = QLabel("")
        self.summary.setProperty("role", "subtitle")
        self.summary.setWordWrap(True)
        column.addWidget(self.summary)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.undo_button = tool_button(tr("Annuler le dernier lot"), "undo")
        self.undo_button.setEnabled(last is not None)
        self.undo_button.setToolTip(self._undo_tip(last))
        self.undo_button.clicked.connect(lambda _c=False: self._want("undo"))
        row.addWidget(self.undo_button)
        row.addStretch(1)
        self.close_button = tool_button(tr("Fermer"))
        self.close_button.setToolTip(tr("Ferme la fenêtre sans rien écrire"))
        self.close_button.clicked.connect(lambda _c=False: self.reject())
        row.addWidget(self.close_button)
        self.apply_button = tool_button(tr("Appliquer"), "check",
                                        primary=True, color=color)
        self.apply_button.setToolTip(tr(
            "Écrit sur la carte : le volume de chaque fichier de l'aperçu "
            "qui change — rien d'autre dans le fichier. L'original de "
            "chacun est gardé hors de la carte, et « Annuler le dernier "
            "lot » le remet"))
        self.apply_button.clicked.connect(lambda _c=False: self._want("apply"))
        row.addWidget(self.apply_button)
        column.addLayout(row)
        # Aucun bouton par défaut : Entrée dans un champ valide le champ,
        # rien de plus. Sans cela Qt donne ce rôle au premier bouton de la
        # fenêtre — [Annuler le dernier lot] —, et taper « −6 » puis Entrée
        # demandait d'annuler le lot précédent.
        for button in (self.undo_button, self.close_button,
                       self.apply_button):
            button.setAutoDefault(False)

        self._refresh()

    # -- ce qu'on veut ------------------------------------------------------ #

    def wants(self) -> str:
        """Ce que l'utilisateur a demandé en fermant : ``"apply"`` — écrire
        le plan montré (:meth:`plan`) —, ``"undo"`` — annuler le dernier
        lot —, ou rien."""
        return self._wanted

    def _want(self, what: str) -> None:
        self._wanted = what
        self.accept()

    def plan(self) -> "batch.Plan":
        """Le plan montré : les fichiers de la portée choisie, aux réglages
        du moment."""
        by_level = self.level_mode.isChecked()

        def setting(role: str) -> "batch.Setting":
            if not by_level:
                return batch.Setting(shift=self.shifts[role].value())
            level = self.levels[role].value()
            # « tel quel » : ce rôle ne change pas.
            return batch.Setting(level=float(level)) if level >= 0 \
                else batch.Setting()

        settings = {role: setting(role) for role in batch.ROLES[self._kind]}
        return batch.plan(self._kind, self._scopes[self.scope.currentIndex()],
                          settings)

    # -- l'aperçu ----------------------------------------------------------- #

    def _mode_changed(self) -> None:
        by_level = self.level_mode.isChecked()
        for role in self.shifts:
            self.shifts[role].setVisible(not by_level)
            self.levels[role].setVisible(by_level)
        self._refresh()

    def _refresh(self) -> None:
        """Refait le plan et le montre : ce qui change d'abord."""
        plan = self.plan()
        in_song = self._kind == "song"
        items = sorted(plan.items, key=lambda item: _ORDER[item.state])
        self.table.setRowCount(len(items))
        # Sans rien à remarquer, la colonne des remarques laisse sa place
        # aux noms des fichiers.
        self.table.setColumnHidden(3, not any(item.notes for item in items))
        for row, item in enumerate(items):
            before, after = batch.levels(item, in_song)
            notes = ", ".join(tr(note) for note in item.notes)
            name = QTableWidgetItem(Path(item.reading.rel).stem)
            name.setToolTip(self._detail(item) if in_song
                            else item.reading.rel)
            cells = [name, QTableWidgetItem(before), QTableWidgetItem(after),
                     QTableWidgetItem(notes)]
            for column, cell in enumerate(cells):
                cell.setForeground(QColor(
                    PAD_WHITE if item.state == "change" else TEXT_SOFT))
                self.table.setItem(row, column, cell)
        for column in (1, 2):
            self.table.resizeColumnToContents(column)
        self.summary.setText(plan.summary())
        self.apply_button.setEnabled(bool(plan.changed()))

    @staticmethod
    def _detail(item) -> str:
        """Un morceau, piste par piste : « BASSE : 37,1 → 31,2 »."""
        after = {change.spot.start: change.after for change in item.changes}
        lines = [item.reading.rel]
        for spot in item.reading.spots:
            text = decimal(batch.level_of(spot.raw), 1)
            if spot.start in after:
                text = tr("%s → %s") % (text, decimal(
                    batch.level_of(after[spot.start]), 1))
            lines.append(tr("%s : %s") % (spot.owner or tr("(sans nom)"),
                                          text))
        return "\n".join(lines)

    def _undo_tip(self, last) -> str:
        """Ce que [Annuler le dernier lot] remettrait."""
        if last is None:
            return tr("Aucun lot à annuler")
        files = counted(len(last.files), *_FILES[last.kind])
        what = batch.what(last.kind, last.settings)
        try:
            moment = datetime.fromisoformat(last.when)
            when = tr("Lot du %s à %s : %s, %s") % (
                day_month(moment), clock(moment), files, what)
        except ValueError:
            when = tr("Dernier lot : %s, %s") % (files, what)
        return tr("Écrit sur la carte : remet les fichiers du dernier lot "
                  "tels qu'ils étaient — sauf ceux qui ont changé depuis.\n"
                  "%s") % when
