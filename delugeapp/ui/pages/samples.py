# -*- coding: utf-8 -*-
"""Page « Échantillons ».

La page la plus fréquentée : parcourir, écouter, trier et ranger la
bibliothèque. Sur la carte d'essai elle affiche 1 741 lignes, d'où deux
contraintes tenues ici :

* **table en modèle/vue** (:class:`~delugeapp.ui.widgets.common.RowTableModel`
  et un ``QSortFilterProxyModel``), jamais un ``QTableWidget`` — la SPEC §6.5
  l'interdit à ce volume ;
* **recherche différée** de 250 ms, sinon chaque frappe relancerait une
  requête sur toute la bibliothèque.

Les actions qui modifient la carte passent toutes par un plan de
:mod:`delugeapp.core.organize` montré avant application : rien n'est déplacé
ni supprimé sans que l'utilisateur ait vu la liste exacte des opérations.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSlider,
    QSpinBox,
    QSplitter,
    QTableView,
    QTableWidget,
    QTableWidgetItem,
    QTreeWidget,
    QTreeWidgetItem,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ...core import multisample, samplefix, similarity, slicer, wav
from ...core.sdcard import safe_deluge_name
from ...i18n import N_, counted, decimal, integer, plural, tr
from ..theme import GREY, PAD, category_color
from ..widgets.common import (
    clear_layout,
    Card,
    ElidedLabel,
    KeyValueTable,
    RowTableModel,
    SearchBar,
    StarRating,
    PlanDialog,
    TagChip,
    configure_table,
    human_duration,
    human_size,
    sorted_proxy,
)
from ..widgets.waveform import WaveformView
from .base import Page, avance, tool_button

log = logging.getLogger(__name__)


def _pastille(categorie) -> str:
    """Couleur de la pastille d'une catégorie, rien si elle est vide."""
    texte = str(categorie or "").strip()
    return category_color(texte) if texte else ""


#: Saut de ligne, nommé pour que les messages restent lisibles en format %.
NL = chr(10)

#: Filtres de durée proposés, en secondes.
DURATION_FILTERS: tuple[tuple[str, float, float], ...] = (
    (N_("Toutes durées"), 0.0, 0.0),
    (N_("Très court (< 0,5 s)"), 0.0, 0.5),
    (N_("Court (0,5 à 2 s)"), 0.5, 2.0),
    (N_("Moyen (2 à 10 s)"), 2.0, 10.0),
    (N_("Long (plus de 10 s)"), 10.0, 0.0),
)

#: Nombre de pics calculés pour l'aperçu.
PEAK_BUCKETS = 1400


class _SampleModel(RowTableModel):
    """Les échantillons, qu'on peut glisser hors de l'application.

    Un son glissé de la liste vers l'Explorateur ou un logiciel de MAO y
    arrive tel qu'il est dans la copie de travail : un enregistrement fait
    sur le Deluge se retravaille sur le PC sans passer par un dossier caché.
    """

    def __init__(self, columns, rows, page) -> None:
        super().__init__(columns, rows, page)
        self._page = page

    def flags(self, index):  # noqa: D102 - API Qt
        drapeaux = super().flags(index)
        if index.isValid():
            drapeaux |= Qt.ItemFlag.ItemIsDragEnabled
        return drapeaux

    def mimeTypes(self) -> list[str]:  # noqa: N802 - API Qt
        return ["text/uri-list"]

    def mimeData(self, indexes):  # noqa: N802 - API Qt
        lignes = sorted({index.row() for index in indexes})
        return self._page.mime_for_rows([self.row_at(i) for i in lignes])


class ProcessDialog(QDialog):
    """Choix des traitements à appliquer à une sélection d'échantillons.

    Le dialogue ne fait que **composer une intention** : c'est
    ``samplefix.plan_custom`` qui en tire un plan, et ``PlanDialog`` qui le
    montre fichier par fichier avant la moindre écriture.
    """

    def __init__(self, count: int, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Traiter les échantillons"))
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(PAD, PAD, PAD, PAD)
        layout.setSpacing(8)

        titre = QLabel(counted(count, N_("%d échantillon sélectionné"),
                               N_("%d échantillons sélectionnés")))
        titre.setProperty("role", "title")
        layout.addWidget(titre)

        form = QFormLayout()
        form.setSpacing(6)

        self._mono = QCheckBox(tr("Mélanger en mono"))
        self._mono.setToolTip(
            tr("Divise la taille par deux. La longueur ne change pas."))
        form.addRow(self._mono)

        self._dc = QCheckBox(tr("Retirer la composante continue"))
        form.addRow(self._dc)

        self._norm = QCheckBox(tr("Normaliser la crête à"))
        self._norm_db = QDoubleSpinBox()
        self._norm_db.setRange(-24.0, 0.0)
        self._norm_db.setDecimals(1)
        self._norm_db.setSingleStep(0.5)
        self._norm_db.setValue(samplefix.DEFAULT_HEADROOM_DB)
        self._norm_db.setSuffix("  dBFS")
        form.addRow(self._norm, self._norm_db)

        self._trim = QCheckBox(tr("Couper le silence sous"))
        self._trim_db = QDoubleSpinBox()
        self._trim_db.setRange(-90.0, -20.0)
        self._trim_db.setDecimals(0)
        self._trim_db.setValue(-60.0)
        self._trim_db.setSuffix("  dB")
        form.addRow(self._trim, self._trim_db)

        self._fade = QCheckBox(tr("Fondus d'entrée et de sortie de"))
        self._fade_ms = QDoubleSpinBox()
        self._fade_ms.setRange(0.5, 500.0)
        self._fade_ms.setDecimals(1)
        self._fade_ms.setValue(5.0)
        self._fade_ms.setSuffix("  ms")
        form.addRow(self._fade, self._fade_ms)

        self._rate = QCheckBox(tr("Rééchantillonner à"))
        self._rate_box = QComboBox()
        for value in samplefix.STANDARD_RATES + (32000, 22050):
            self._rate_box.addItem("%d Hz" % value, value)
        form.addRow(self._rate, self._rate_box)

        layout.addLayout(form)

        note = QLabel(tr(
            "Le rééchantillonnage et la coupe du silence changent la "
            "longueur des fichiers : les bornes des presets qui les citent "
            "sont recalées, et les fichiers utilisés par un morceau sont "
            "écartés. Les originaux sont conservés dans "
            "<b>%s/</b>.") % samplefix.BACKUP_ROOT)
        note.setWordWrap(True)
        note.setStyleSheet("color: %s;" % GREY)
        layout.addWidget(note)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel)
        ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setText(tr("Simuler"))
        ok.setObjectName("Primary")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(
            tr("Annuler"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def actions(self) -> dict:
        """Les traitements cochés, prêts pour ``samplefix.plan_custom``."""
        return {
            "mono": self._mono.isChecked(),
            "dc": self._dc.isChecked(),
            "normalize_db": (self._norm_db.value()
                             if self._norm.isChecked() else None),
            "trim_db": (self._trim_db.value()
                        if self._trim.isChecked() else None),
            "fade_ms": self._fade_ms.value() if self._fade.isChecked() else 0.0,
            "rate": (self._rate_box.currentData()
                     if self._rate.isChecked() else None),
        }


class ScoredRow:
    """Une ligne d'index augmentée d'une proximité.

    ``sqlite3.Row`` ne se modifie pas : on l'enveloppe plutôt que de la
    recopier en dictionnaire, pour que les extracteurs de colonnes
    continuent de fonctionner à l'identique.
    """

    __slots__ = ("_row", "closeness", "distance")

    def __init__(self, row, closeness: int, distance: float) -> None:
        self._row = row
        self.closeness = closeness
        self.distance = distance

    def keys(self):
        return list(self._row.keys()) + ["closeness", "distance"]

    def __getitem__(self, key):
        if key == "closeness":
            return self.closeness
        if key == "distance":
            return self.distance
        return self._row[key]


class SliceDialog(QDialog):
    """Découpe une boucle en kit, avec les coupes visibles sur l'onde.

    Rien n'est écrit tant que « Écrire le kit » n'a pas été actionné : le
    dialogue ne manipule qu'un :class:`slicer.SliceSet`, qui n'est qu'une
    liste de bornes.
    """

    def __init__(self, ctx, rel: str, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.rel = rel
        self.sliceset = slicer.SliceSet(rel=rel, sr=0, frames=0)
        self.written = ""
        #: Morceau écrit depuis ce dialogue (chemin relatif), s'il y en a un.
        self.written_song = ""

        self.setWindowTitle(tr("Découper en kit — %s") % Path(rel).name)
        self.resize(900, 620)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(PAD, PAD, PAD, PAD)
        layout.setSpacing(8)

        self._title = QLabel(rel)
        self._title.setProperty("role", "title")
        layout.addWidget(self._title)

        self._wave = WaveformView()
        self._wave.setMinimumHeight(150)
        self._wave.positionClicked.connect(self._on_wave_clicked)
        layout.addWidget(self._wave, 1)

        layout.addWidget(self._build_controls())

        self._summary = QLabel("")
        self._summary.setWordWrap(True)
        layout.addWidget(self._summary)

        self._list = QTableWidget(0, 4)
        self._list.setHorizontalHeaderLabels(
            ["#", tr("Début"), tr("Durée"), tr("Trames")])
        self._list.verticalHeader().setVisible(False)
        self._list.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        self._list.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers)
        self._list.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch)
        self._list.itemSelectionChanged.connect(self._on_row_picked)
        self._list.setMaximumHeight(170)
        layout.addWidget(self._list)

        buttons = QDialogButtonBox()
        self._write = buttons.addButton(
            tr("Écrire le kit"), QDialogButtonBox.ButtonRole.AcceptRole)
        self._write.setObjectName("Primary")
        self._export = buttons.addButton(
            tr("Exporter en fichiers…"),
            QDialogButtonBox.ButtonRole.ActionRole)
        self._song = buttons.addButton(
            tr("Écrire en morceau"), QDialogButtonBox.ButtonRole.ActionRole)
        self._song.setToolTip(
            tr("Écrit sur la carte un morceau neuf dans SONGS : le kit des "
               "tranches et un clip qui rejoue la boucle tranche par "
               "tranche, à sa place. Aucun fichier existant n'est remplacé."))
        buttons.addButton(tr("Fermer"), QDialogButtonBox.ButtonRole.RejectRole)
        self._write.clicked.connect(self._do_write)
        self._export.clicked.connect(self._do_export)
        self._song.clicked.connect(self._do_song)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._load()
        self._recompute()

    # -- construction ------------------------------------------------------- #

    def _build_controls(self) -> QWidget:
        box = QGroupBox(tr("Coupes"))
        row = QHBoxLayout(box)
        row.setSpacing(10)

        self._mode = QComboBox()
        self._mode.addItem(tr("Sur les attaques"), "transients")
        self._mode.addItem(tr("En divisions égales"), "grid")
        self._mode.currentIndexChanged.connect(self._recompute)
        row.addWidget(QLabel(tr("Placement :")))
        row.addWidget(self._mode)

        self._count = QSpinBox()
        self._count.setRange(1, slicer.MAX_SLICES)
        self._count.setValue(slicer.DEFAULT_SLICES)
        self._count.valueChanged.connect(self._recompute)
        row.addWidget(QLabel(tr("Tranches :")))
        row.addWidget(self._count)

        self._sens = QSlider(Qt.Orientation.Horizontal)
        self._sens.setRange(20, 300)
        self._sens.setValue(100)
        self._sens.setFixedWidth(120)
        self._sens.setToolTip(tr("Sensibilité de la détection d'attaques"))
        self._sens.valueChanged.connect(self._recompute)
        row.addWidget(QLabel(tr("Sensibilité :")))
        row.addWidget(self._sens)

        self._quant = QCheckBox(tr("Aligner sur le tempo"))
        self._quant.setToolTip(
            tr("Ramène les coupes détectées sur la grille : un break rejoué "
               "reste en place."))
        self._quant.stateChanged.connect(self._recompute)
        row.addWidget(self._quant)

        row.addStretch(1)

        self._listen = tool_button(tr("Écouter"), "play",
                                   tr("Écouter la tranche sélectionnée"))
        self._listen.clicked.connect(self._play_selected)
        row.addWidget(self._listen)
        return box

    def _load(self) -> None:
        """Charge l'enveloppe de l'échantillon dans la vue."""
        card = self.ctx.sd
        path = card.resolve_sample(self.rel) if card is not None else None
        if path is None:
            self._wave.clear()
            return
        try:
            info = wav.probe(path)
            peaks = wav.peaks(path, buckets=1400)
            self._wave.set_peaks(peaks, info.duration, info.sample_rate)
            self._title.setText(
                plural(info.channels, N_("%s — %s s, %d Hz, %d canal"),
                       N_("%s — %s s, %d Hz, %d canaux"))
                % (self.rel, decimal(info.duration, 2), info.sample_rate,
                   info.channels))
        except Exception as exc:  # noqa: BLE001 - un aperçu n'est pas vital
            log.debug("aperçu impossible pour %s : %s", self.rel, exc)
            self._wave.clear()

    # -- calcul des coupes -------------------------------------------------- #

    def _recompute(self) -> None:
        card = self.ctx.sd
        if card is None:
            return
        mode = self._mode.currentData() or "transients"
        attaques = mode == "transients"
        self._sens.setEnabled(attaques)
        self._quant.setEnabled(attaques)
        try:
            self.sliceset = slicer.slice_sample(
                card, self.rel, mode=mode, count=self._count.value(),
                sensitivity=self._sens.value() / 100.0, lib=self.ctx.lib,
                quantize=attaques and self._quant.isChecked())
        except Exception as exc:  # noqa: BLE001
            log.exception("découpage impossible")
            self._summary.setText(tr("Découpage impossible : %s") % exc)
            return

        self._wave.set_markers(
            [s.start / float(self.sliceset.sr or 1)
             for s in self.sliceset.slices])
        self._fill_list()
        self._summary.setText(self.sliceset.summary())
        self._write.setEnabled(bool(self.sliceset))
        self._export.setEnabled(bool(self.sliceset))
        self._song.setEnabled(bool(self.sliceset))

    def _fill_list(self) -> None:
        sr = float(self.sliceset.sr or 1)
        self._list.setRowCount(len(self.sliceset))
        for index, tranche in enumerate(self.sliceset.slices):
            valeurs = ("%d" % (index + 1),
                       "%s s" % decimal(tranche.start / sr, 3),
                       "%.0f ms" % (tranche.seconds(self.sliceset.sr) * 1000),
                       "%d" % tranche.frames)
            for colonne, texte in enumerate(valeurs):
                item = QTableWidgetItem(texte)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight
                                      | Qt.AlignmentFlag.AlignVCenter)
                self._list.setItem(index, colonne, item)

    # -- écoute ------------------------------------------------------------- #

    def _on_wave_clicked(self, seconds: float) -> None:
        """Un clic sur l'onde sélectionne et joue la tranche visée."""
        sr = float(self.sliceset.sr or 1)
        index = -1
        for position, tranche in enumerate(self.sliceset.slices):
            if seconds >= tranche.start / sr:
                index = position
        if index >= 0:
            self._list.selectRow(index)

    def _on_row_picked(self) -> None:
        index = self._list.currentRow()
        self._wave.set_markers(
            [s.start / float(self.sliceset.sr or 1)
             for s in self.sliceset.slices], active=index)
        if index >= 0:
            self._play_selected()

    def _play_selected(self) -> None:
        index = self._list.currentRow()
        player = self.ctx.player
        card = self.ctx.sd
        if player is None or card is None or index < 0:
            return
        try:
            bloc = slicer.render_slice(card, self.sliceset, index)
            if bloc.size:
                player.play_array(bloc, self.sliceset.sr)
        except Exception as exc:  # noqa: BLE001
            log.debug("écoute de la tranche impossible : %s", exc)

    # -- écriture ----------------------------------------------------------- #

    def _do_write(self) -> None:
        card = self.ctx.sd_or_warn(self, write=True)
        if card is None or not self.sliceset:
            return
        rel, message = slicer.save_sliced_kit(card, self.sliceset,
                                              apply=False)
        if not rel:
            QMessageBox.warning(self, tr("Découpage"), message)
            return
        if QMessageBox.question(
                self, tr("Écrire le kit"),
                tr("%s\n\nChaque rangée jouera une portion de %s : aucun "
                   "fichier audio n'est dupliqué.\n\nContinuer ?")
                % (message, Path(self.rel).name),
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes) \
                != QMessageBox.StandardButton.Yes:
            return

        rel, message = slicer.save_sliced_kit(card, self.sliceset, apply=True)
        if not rel:
            QMessageBox.warning(self, tr("Découpage"), message)
            return
        self.written = rel
        try:
            # Indexé tout de suite, pour que la page Kits le montre.
            from ...core.scan import index_presets
            index_presets(card, self.ctx.lib, [card.abs(rel)])
        except Exception:  # noqa: BLE001 - l'index se rattrapera à l'analyse
            log.exception("indexation du kit découpé impossible")
        QMessageBox.information(self, tr("Kit écrit"), message)
        self.accept()

    def _do_song(self) -> None:
        """La boucle découpée, rejouée par un clip, en morceau du Deluge."""
        if not self.sliceset:
            return
        from ...core import songwriter
        from ..songexport import export_song

        sliceset = self.sliceset
        rel = export_song(
            self, self.ctx,
            lambda card: songwriter.slices_song(sliceset, name=""),
            Path(self.rel).stem, self._summary.setText)
        if rel:
            self.written_song = rel


    def _do_export(self) -> None:
        card = self.ctx.sd_or_warn(self, write=True)
        if card is None or not self.sliceset:
            return
        dossier = "SAMPLES/%s TRANCHES" % Path(self.rel).stem[:16]
        prevus, erreurs = slicer.export_slices(card, self.sliceset, dossier,
                                               apply=False)
        if erreurs:
            QMessageBox.warning(self, tr("Export"), "\n".join(erreurs[:8]))
            return
        if QMessageBox.question(
                self, tr("Exporter les tranches"),
                plural(len(prevus),
                       N_("%d fichier serait écrit dans %s.\n\nCe n'est pas "
                          "nécessaire pour jouer le découpage sur le Deluge "
                          ": le kit suffit et n'occupe rien de plus.\n\n"
                          "Continuer ?"),
                       N_("%d fichiers seraient écrits dans %s.\n\nCe n'est "
                          "pas nécessaire pour jouer le découpage sur le "
                          "Deluge : le kit suffit et n'occupe rien de plus."
                          "\n\nContinuer ?"))
                % (len(prevus), dossier),
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) \
                != QMessageBox.StandardButton.Yes:
            return

        ecrits, erreurs = slicer.export_slices(card, self.sliceset, dossier,
                                               apply=True)
        if erreurs:
            QMessageBox.warning(
                self, tr("Export partiel"),
                plural(len(ecrits),
                       N_("%d fichier écrit, %d en échec :%s%s"),
                       N_("%d fichiers écrits, %d en échec :%s%s"))
                % (len(ecrits), len(erreurs), NL + NL,
                   NL.join(erreurs[:8])))
        else:
            QMessageBox.information(
                self, tr("Export terminé"),
                plural(len(ecrits), N_("%d fichier écrit dans %s."),
                       N_("%d fichiers écrits dans %s."))
                % (len(ecrits), dossier))
        self.written = dossier


class InstrumentDialog(QDialog):
    """Un instrument multi-échantillon, bâti depuis un dossier.

    Le plan vient de :func:`multisample.plan_instrument` ; rien n'est écrit
    avant « Créer l'instrument », et l'écriture demande encore son accord.
    """

    def __init__(self, ctx, plan, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.plan = plan
        self.written: list[str] = []
        self.setWindowTitle(tr("Créer un instrument — %s")
                            % Path(plan.folder).name)
        self.resize(820, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(PAD, PAD, PAD, PAD)
        layout.setSpacing(8)

        intro = QLabel(tr(
            "Chaque son du dossier devient une tranche du clavier, jusqu'à "
            "mi-chemin du suivant — comme le Deluge le ferait. La hauteur vient "
            "du nom du fichier quand il la donne (« A1 », « C#3 »), sinon de "
            "l'écoute. Une couche de vélocité devient un preset : le Deluge "
            "n'en joue qu'une par tranche."))
        intro.setWordWrap(True)
        intro.setProperty("role", "subtitle")
        layout.addWidget(intro)

        form = QFormLayout()
        self._name = QLineEdit(plan.name)
        self._name.setToolTip(tr("Le nom du preset ; une couche de vélocité "
                                 "y ajoute la sienne"))
        form.addRow(tr("Nom :"), self._name)
        self._folder = QLineEdit(multisample.DEFAULT_FOLDER)
        self._folder.setToolTip(tr("Le sous-dossier de SYNTHS où l'écrire"))
        form.addRow(tr("Dossier dans SYNTHS :"), self._folder)
        layout.addLayout(form)

        self._summary = QLabel("\n".join(plan.lines()))
        self._summary.setWordWrap(True)
        layout.addWidget(self._summary)

        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(
            [tr("Fichier"), tr("Note"), tr("Lue dans"), tr("Jusqu'à"),
             tr("Preset")])
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch)
        for layer in plan.layers:
            for sample, top in layer.ranges:
                rang = self._table.rowCount()
                self._table.insertRow(rang)
                for col, texte in enumerate((
                        Path(sample.rel).name,
                        multisample.note_label(sample.note),
                        tr(sample.source),
                        multisample.note_label(top) if top < 127 else "—",
                        layer.name)):
                    self._table.setItem(rang, col, QTableWidgetItem(texte))
        layout.addWidget(self._table, 1)

        buttons = QDialogButtonBox()
        self._create = buttons.addButton(
            tr("Créer l'instrument"), QDialogButtonBox.ButtonRole.AcceptRole)
        self._create.setObjectName("Primary")
        self._create.setToolTip(tr(
            "Écrit le ou les presets dans SYNTHS, après votre accord ; aucun "
            "fichier n'est remplacé, les échantillons ne sont pas touchés"))
        self._create.setEnabled(bool(plan))
        self._listen = buttons.addButton(
            tr("Écouter"), QDialogButtonBox.ButtonRole.ActionRole)
        self._listen.setToolTip(tr("Joue l'instrument sur l'ordinateur : une "
                                   "gamme de do, sur toute son étendue"))
        self._listen.setEnabled(bool(plan))
        buttons.addButton(tr("Fermer"), QDialogButtonBox.ButtonRole.RejectRole)
        self._create.clicked.connect(self._do_create)
        self._listen.clicked.connect(self._do_listen)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _plan(self):
        self.plan.name = self._name.text().strip() or self.plan.name
        for layer in self.plan.layers:
            suffixe = " %d-%d" % layer.velocity if layer.velocity is not None \
                and len(self.plan.layers) > 1 else ""
            layer.name = safe_deluge_name(self.plan.name + suffixe)
        return self.plan

    def _do_listen(self) -> None:
        presets = multisample.build_presets(self._plan())
        if not presets or self.ctx.player is None:
            return
        from ...core import render

        sound = presets[0].sound
        layer = self.plan.layers[0]
        notes = [n for n in range(layer.low, layer.high + 1, 12)][:6] \
            or [60]
        morceaux = [render.render_sound(sound, note=n, seconds=0.9,
                                        sd=self.ctx.sd) for n in notes]
        import numpy as np

        try:
            self.ctx.player.play_array(np.concatenate(morceaux), 44100)
        except Exception as exc:  # noqa: BLE001 - audio indisponible
            log.debug("écoute de l'instrument impossible : %s", exc)

    def _do_create(self) -> None:
        card = self.ctx.sd_or_warn(self, write=True)
        if card is None:
            return
        plan = self._plan()
        dossier = self._folder.text().strip().strip("/") \
            or multisample.DEFAULT_FOLDER
        essai = multisample.write_instruments(card, plan, dossier)
        if essai.error:
            QMessageBox.warning(self, tr("Créer un instrument"), essai.error)
            return
        if getattr(self.ctx.settings, "confirm_writes", True):
            reponse = QMessageBox.question(
                self, tr("Créer l'instrument"),
                tr("Écrire sur la carte :%s%s%sAucun fichier existant n'est "
                   "remplacé.") % (NL + NL, NL.join(essai.rels), NL + NL),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes)
            if reponse != QMessageBox.StandardButton.Yes:
                return
        fait = multisample.write_instruments(card, plan, dossier, apply=True)
        if not fait.applied:
            QMessageBox.warning(self, tr("Créer un instrument"), fait.error)
            return
        try:
            from ...core.scan import index_presets

            index_presets(card, self.ctx.lib, [card.abs(r) for r in fait.rels])
        except Exception:  # noqa: BLE001 - l'index se rattrapera
            log.exception("indexation de l'instrument impossible")
        self.written = list(fait.rels)
        self.accept()


class SamplesPage(Page):
    """Bibliothèque d'échantillons."""

    TITLE = N_("Échantillons")
    EMPTY_DETAIL = N_("Indiquez l'emplacement de votre carte dans les "
                      "réglages. Vous retrouverez ici toute la "
                      "bibliothèque : forme d'onde, écoute d'un clic, "
                      "étiquettes et sons proches.")
    ICON = "samples"

    #: Un échantillon a été choisi : utile aux autres pages (générateur).
    sampleChosen = pyqtSignal(str)

    #: Émis après un traitement par lot : la carte a changé sur le disque, les
    #: autres pages (dont la note de santé) doivent se rafraîchir. Le nom est
    #: celui que ``mainwindow._connect_page`` reconnaît.
    cardModified = pyqtSignal()
    #: Des fichiers du PC à envoyer au Deluge, et le dossier choisi ici.
    sendRequested = pyqtSignal(list, str)

    def __init__(self, ctx, parent=None) -> None:
        super().__init__(ctx, parent)
        self._model: RowTableModel | None = None
        self._proxy = None
        self._current: str = ""
        self._folder = ""
        #: Espace de comparaison, construit à la demande puis conservé :
        #: 1 741 vecteurs de huit nombres, soit une poignée de kilo-octets.
        self._space = None
        #: Son de référence de la vue « sons proches », vide hors de ce mode.
        self._similar_to: str = ""
        self._similar_rows: list = []
        self._with_closeness = False

    # -- construction ------------------------------------------------------- #

    def build(self) -> None:
        outer = QVBoxLayout(self.content())
        outer.setContentsMargins(PAD, PAD, PAD, PAD)
        outer.setSpacing(8)

        header, actions = self.header(
            tr("Échantillons"),
            tr("Parcourir, écouter et ranger la bibliothèque"))
        outer.addWidget(header)

        self._play_button = tool_button(tr("Écouter"), "play", primary=True)
        self._play_button.clicked.connect(self.guard(self._play))
        actions.addWidget(self._play_button)

        stop = tool_button(tr("Arrêter"), "stop")
        stop.clicked.connect(self.guard(self._stop))
        actions.addWidget(stop)

        # Ouvrir le dossier et retoucher les fichiers : des gestes de
        # rangement, au niveau avancé. Écouter, découper une boucle, trouver
        # un son proche et envoyer au Deluge restent sous la main.
        self._reveal_button = avance(tool_button(
            tr("Dans l'explorateur"), "folder",
            tr("Ouvrir le dossier contenant le fichier")))
        self._reveal_button.clicked.connect(self.guard(self._reveal))
        actions.addWidget(self._reveal_button)

        self._process_button = avance(tool_button(
            tr("Traiter…"), "tools",
            tr("Mono, normalisation, rééchantillonnage, fondus… sur la "
               "sélection")))
        self._process_button.clicked.connect(self.guard(self._process))
        actions.addWidget(self._process_button)

        self._undo_fix_button = avance(tool_button(
            tr("Annuler un traitement…"), "backup",
            tr("Remettre les originaux gardés par un traitement précédent")))
        self._undo_fix_button.clicked.connect(self.guard(self._undo_fix))
        actions.addWidget(self._undo_fix_button)

        self._slice_button = tool_button(
            tr("Découper…"), "grid",
            tr("Découper une boucle en kit : un pad par tranche"))
        self._slice_button.clicked.connect(self.guard(self._slice))
        actions.addWidget(self._slice_button)

        # 164 fichiers de MULTISAMPLES ne servaient à rien sur la carte de
        # l'utilisateur : de quoi en faire des instruments.
        self._instrument_button = tool_button(
            tr("Créer un instrument…"), "synth",
            tr("Un preset multi-échantillon avec les sons du dossier"))
        self._instrument_button.clicked.connect(self.guard(self._instrument))
        actions.addWidget(self._instrument_button)

        self._wavetable_button = avance(tool_button(
            tr("Table d'onde…"), "wave",
            tr("Une table d'onde pour le moteur wavetable du Deluge, tirée "
               "du son choisi")))
        self._wavetable_button.clicked.connect(self.guard(self._wavetable))
        actions.addWidget(self._wavetable_button)

        self._similar_button = tool_button(
            tr("Sons proches"), "search",
            tr("Trouver les échantillons qui ressemblent au son sélectionné"))
        self._similar_button.clicked.connect(self.guard(self._toggle_similar))
        actions.addWidget(self._similar_button)

        self._send_button = tool_button(tr("Envoyer au Deluge…"), "import")
        self._send_button.clicked.connect(self.guard(self._send))
        actions.addWidget(self._send_button)

        # Rien n'est sélectionné au premier affichage : les actions qui
        # portent sur un son restent éteintes jusqu'au premier clic dans la
        # liste.
        self._update_actions(0)

        outer.addWidget(self._build_filters())

        splitter = QSplitter(Qt.Orientation.Horizontal, self.content())
        splitter.addWidget(self._build_tree())
        right = QSplitter(Qt.Orientation.Vertical)
        right.addWidget(self._build_table())
        right.addWidget(self._build_preview())
        right.setStretchFactor(0, 3)
        right.setStretchFactor(1, 2)
        splitter.addWidget(right)
        # 300 px pour l'arbre : « MULTISAMPLES  (1091) » tient entièrement,
        # alors qu'à 250 il s'élidait dès le deuxième niveau.
        # ``setSizes`` est une **proportion** : Qt normalise les deux
        # nombres à la largeur disponible. Donner [620, 820] sur une
        # zone de 1 210 px rendait 521 px, pas 620 — d'où des colonnes
        # écrasées. Les nombres ci-dessous valent pour une zone de
        # 1 210 px (fenêtre de 1 440).
        splitter.setSizes([300, 910])
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 4)
        outer.addWidget(splitter, 1)

        self._count = QLabel()
        self._count.setProperty("role", "subtitle")
        outer.addWidget(self._count)

    def _build_filters(self) -> QWidget:
        host = QWidget()
        row = QHBoxLayout(host)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        self._search = SearchBar(tr("Rechercher un échantillon…"))
        self._search.searchChanged.connect(self.guard(lambda _t: self._reload()))
        row.addWidget(self._search, 2)

        self._category = QComboBox()
        self._category.addItem(tr("Toutes catégories"), "")
        self._category.activated.connect(self.guard(lambda _i: self._reload()))
        row.addWidget(self._category, 1)

        self._duration = QComboBox()
        for label, low, high in DURATION_FILTERS:
            self._duration.addItem(tr(label), (low, high))
        self._duration.activated.connect(self.guard(lambda _i: self._reload()))
        row.addWidget(self._duration, 1)

        self._only_unused = QCheckBox(tr("Inutilisés"))
        self._only_unused.setToolTip(
            tr("Échantillons qu'aucun preset, kit ni morceau ne cite"))
        self._only_unused.toggled.connect(self.guard(lambda _c: self._reload()))
        row.addWidget(self._only_unused)

        self._only_fav = QCheckBox(tr("Favoris"))
        self._only_fav.toggled.connect(self.guard(lambda _c: self._reload()))
        row.addWidget(self._only_fav)

        # Visible dès qu'une étiquette existe : ``_fill_tag_filter`` en décide.
        self._tag_filter = QComboBox()
        self._tag_filter.addItem(tr("Toutes étiquettes"), "")
        self._tag_filter.activated.connect(
            self.guard(lambda _i: self._reload()))
        self._tag_filter.setVisible(False)
        row.addWidget(self._tag_filter, 1)

        self._only_missing = QCheckBox(tr("Manquants"))
        self._only_missing.setToolTip(
            tr("Fichiers réclamés par un preset mais absents de la carte"))
        self._only_missing.toggled.connect(
            self.guard(lambda _c: self._reload()))
        row.addWidget(self._only_missing)
        return host

    def _build_tree(self) -> QWidget:
        card = Card(tr("Dossiers"), color=self.color)
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setMinimumWidth(190)
        # Vingt pixels d'indentation par niveau coupaient « MULTISAMPLES »
        # dès le troisième étage, dans un panneau de 250 px.
        self._tree.setIndentation(13)
        self._tree.setTextElideMode(Qt.TextElideMode.ElideRight)
        self._tree.itemSelectionChanged.connect(
            self.guard(self._on_folder_selected))
        card.body().addWidget(self._tree)
        return card

    def _build_table(self) -> QWidget:
        card = Card("")
        self._table = QTableView()
        self._table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows)
        # Un son glissé hors de la liste arrive dans l'Explorateur ou le
        # logiciel de MAO : c'est une copie, la carte n'est pas touchée.
        self._table.setDragEnabled(True)
        self._table.setDragDropMode(
            QAbstractItemView.DragDropMode.DragOnly)
        self._table.setDefaultDropAction(Qt.DropAction.CopyAction)
        card.body().addWidget(self._table)
        return card

    def _build_preview(self) -> QWidget:
        """L'aperçu, **défilable** : il cède la place à la liste.

        Mesuré : son minimum atteignait 346 px, surtout à cause de la forme
        d'onde. Sur un portable de 720 px de haut, la liste tombait à
        **une seule ligne visible** — une liste qui ne liste plus rien. Dans
        une zone défilante, l'aperçu garde sa hauteur naturelle quand il y a
        la place, et se parcourt quand il n'y en a pas.
        """
        card = Card(tr("Aperçu"), color=self.color)
        exterieur = card.body()
        defilante = QScrollArea()
        defilante.setWidgetResizable(True)
        defilante.setFrameShape(QScrollArea.Shape.NoFrame)
        interieur = QWidget()
        body = QVBoxLayout(interieur)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(6)
        defilante.setWidget(interieur)
        exterieur.addWidget(defilante)

        self._name = ElidedLabel(tr("Aucun échantillon sélectionné"))
        self._name.setProperty("role", "title")
        body.addWidget(self._name)

        self._path = ElidedLabel("")
        self._path.setProperty("role", "mono")
        body.addWidget(self._path)

        self._wave = WaveformView()
        self._wave.setMinimumHeight(90)
        self._wave.positionClicked.connect(self.guard(self._play_from))
        body.addWidget(self._wave, 1)

        row = QHBoxLayout()
        self._info = KeyValueTable()
        self._info.setMaximumHeight(150)
        row.addWidget(self._info, 2)

        side = QVBoxLayout()
        side.setSpacing(6)

        stars_row = QHBoxLayout()
        stars_label = QLabel(tr("Note"))
        stars_label.setProperty("role", "subtitle")
        stars_row.addWidget(stars_label)
        self._stars = StarRating(0)
        self._stars.setToolTip(
            tr("Note de 1 à 5 étoiles, gardée dans l'index de l'application "
               "et non sur la carte"))
        self._stars.changed.connect(self.guard(self._set_stars))
        stars_row.addWidget(self._stars)
        stars_row.addStretch(1)
        side.addLayout(stars_row)

        self._fav = QCheckBox(tr("Favori"))
        self._fav.toggled.connect(self.guard(self._set_favorite))
        side.addWidget(self._fav)

        # Les favoris du Deluge : un pad de son navigateur d'échantillons.
        self._deluge_fav = QLabel("")
        self._deluge_fav.setProperty("role", "subtitle")
        self._deluge_fav.setWordWrap(True)
        side.addWidget(self._deluge_fav)
        self._deluge_fav_button = tool_button(tr("Sur un pad du Deluge"),
                                              "star")
        self._deluge_fav_button.clicked.connect(
            self.guard(self._toggle_deluge_favourite))
        side.addWidget(self._deluge_fav_button)

        tags_label = QLabel(tr("Étiquettes"))
        tags_label.setProperty("role", "subtitle")
        side.addWidget(tags_label)
        self._tags_row = QHBoxLayout()
        self._tags_row.setSpacing(4)
        tags_host = QWidget()
        tags_host.setLayout(self._tags_row)
        side.addWidget(tags_host)

        # Les étiquettes ne s'ajoutaient de nulle part : ``add_tag`` existait,
        # sans champ ni bouton pour l'appeler.
        tag_row = QHBoxLayout()
        tag_row.setSpacing(4)
        self._tag_edit = QLineEdit()
        self._tag_edit.setPlaceholderText(tr("Nouvelle étiquette…"))
        self._tag_edit.returnPressed.connect(
            self.guard(self._add_tag_from_edit))
        tag_row.addWidget(self._tag_edit, 1)
        self._tag_add = tool_button(tr("Ajouter"), "tag")
        self._tag_add.clicked.connect(self.guard(self._add_tag_from_edit))
        tag_row.addWidget(self._tag_add)
        side.addLayout(tag_row)

        self._usage = QLabel("")
        self._usage.setProperty("role", "subtitle")
        self._usage.setWordWrap(True)
        side.addWidget(self._usage)
        side.addStretch(1)

        side_host = QWidget()
        side_host.setLayout(side)
        row.addWidget(side_host, 1)
        body.addLayout(row)
        return card

    # -- colonnes ----------------------------------------------------------- #

    def _columns(self, with_closeness: bool = False) -> list:
        """Colonnes de la table.

        L'extracteur rend la **valeur brute** et le formateur l'habille : la
        colonne se trie alors numériquement (cf. ``RowTableModel``).

        ``with_closeness`` ajoute la colonne de proximité, utile seulement en
        recherche par ressemblance.
        """
        left = Qt.AlignmentFlag.AlignLeft
        right = Qt.AlignmentFlag.AlignRight

        def get(key, default=None):
            return lambda row: (row[key] if key in row.keys() else default)

        proximite = [(tr("Proximité"), get("closeness"), 90, right,
                      lambda v: "%d %%" % v if v is not None else "—")] \
            if with_closeness else []

        def dossier(row):
            """Dernier segment du chemin : « Kick », pas « SAMPLES/…/Kick »."""
            brut = str((row["folder"] if "folder" in row.keys() else "") or "")
            return brut.rstrip("/").rsplit("/", 1)[-1]

        def format_court(row):
            """Ce qui sort de l'ordinaire, et rien quand tout est normal.

            Mesuré sur la carte : 90,7 % des fichiers sont en 44,1 kHz,
            87,7 % en 16 bits, 69,7 % en mono, et 100 % en WAV. Trois
            colonnes répétaient donc la même valeur sur presque chaque
            ligne. Elles sont remplacées par une seule, vide dans le cas
            courant : l'exception saute aux yeux au lieu de se noyer.
            """
            def champ(nom, defaut=None):
                return row[nom] if nom in row.keys() else defaut

            bouts = []
            sr = champ("sr")
            if sr and int(sr) != 44100:
                bouts.append("%g k" % (int(sr) / 1000.0))
            bits = champ("bit_depth")
            if bits and int(bits) != 16:
                bouts.append("%d b" % int(bits))
            if (champ("channels") or 1) > 1:
                bouts.append(tr("stéréo"))
            return " · ".join(bouts)

        return proximite + [
            (tr("Nom"), get("name"), 260, left),
            (tr("Dossier"), dossier, 130, left),
            (tr("Catégorie"), get("category"), 132, left, None, _pastille),
            (tr("Durée"), get("duration"), 80, right, human_duration),
            (tr("Tonalité"), get("key"), 70, left),
            # Vide = format courant. Rempli = ce qui mérite un regard.
            (tr("Format"), format_court, 100, left),
            (tr("Taille"), get("size"), 85, right, human_size),
            (tr("Usages"), get("used_count"), 65, right),
        ]

    # -- chargement --------------------------------------------------------- #

    # -- recherche par ressemblance ----------------------------------------- #

    def _toggle_similar(self) -> None:
        """Entre dans la vue « sons proches », ou en ressort."""
        if self._similar_to:
            self._leave_similar()
            return

        rows = self._selected_rows()
        if not rows:
            QMessageBox.information(
                self, tr("Aucune sélection"),
                tr("Sélectionnez le son dont vous cherchez les semblables."))
            return

        rel = rows[0]["rel"]
        if self._space is None:
            self._space = similarity.build_space(self.lib)
        if not self._space.has(rel):
            QMessageBox.information(
                self, tr("Pas encore analysé"),
                tr("Ce son n'a pas de descripteurs acoustiques.\n\n"
                   "Lancez une analyse de la carte avec l'analyse acoustique "
                   "activée (Réglages), puis recommencez."))
            return

        matches = similarity.similar(self.lib, rel, limit=60,
                                     space=self._space)
        if not matches:
            self.say(tr("Aucun son proche trouvé."))
            return

        self._similar_to = rel
        self._similar_rows = [
            ScoredRow(m.row, m.closeness, m.distance) for m in matches
            if m.row is not None]
        self._similar_button.setText(tr("Toute la liste"))
        self._reload()
        self.say(plural(len(self._similar_rows),
                        N_("%d son proche de %s — %s"),
                        N_("%d sons proches de %s — %s"))
                 % (len(self._similar_rows), Path(rel).name,
                    similarity.describe(self._space.rows.get(
                        similarity.norm_rel(rel)))))

    def _leave_similar(self) -> None:
        """Revient à la liste complète."""
        if not self._similar_to:
            return
        self._similar_to = ""
        self._similar_rows = []
        self._similar_button.setText(tr("Sons proches"))
        self._reload()

    def _reload(self) -> None:
        """Interroge l'index et remplit la table."""
        if self._similar_to:
            self._fill_table(self._similar_rows, with_closeness=True)
            self._count.setText(
                plural(len(self._similar_rows),
                       N_("%d son proche de « %s »"),
                       N_("%d sons proches de « %s », du plus proche au "
                          "plus lointain")) % (len(self._similar_rows),
                                               Path(self._similar_to).name))
            return

        low, high = self._duration.currentData() or (0.0, 0.0)
        try:
            rows = self.lib.search_samples(
                text=self._search.text().strip(),
                folder=self._folder,
                category=self._category.currentData() or "",
                min_dur=low, max_dur=high,
                only_unused=self._only_unused.isChecked(),
                only_missing=self._only_missing.isChecked(),
                favorite=self._only_fav.isChecked(),
                tag=self._tag_filter.currentData() or "",
                limit=100000)
        except Exception:  # noqa: BLE001
            log.exception("recherche d'échantillons en échec")
            rows = []

        self._fill_table(rows)

        total = len(rows)
        if self._only_missing.isChecked():
            self._count.setText(
                counted(total,
                        N_("%d échantillon affiché — fichier réclamé par un "
                           "preset mais absent"),
                        N_("%d échantillons affichés — fichiers réclamés "
                           "par un preset mais absents")))
        else:
            self._count.setText(counted(
                total, N_("%d échantillon affiché"),
                N_("%d échantillons affichés")))

    def _fill_table(self, rows, with_closeness: bool = False) -> None:
        """Pose les lignes dans la table, en ajustant les colonnes."""
        if self._model is None:
            self._model = _SampleModel(self._columns(with_closeness),
                                       rows, self)
            self._proxy = sorted_proxy(self._model, self)
            self._table.setModel(self._proxy)
            configure_table(self._table, self._model)
            # C'est le **nom** qui absorbe la place libre. Étirer « Dossier »
            # revenait à lui donner ce qui reste après les autres : trente-six
            # pixels, de quoi n'afficher que des points de suspension.
            self._table.horizontalHeader().setSectionResizeMode(
                0, QHeaderView.ResizeMode.Stretch)
            selection = self._table.selectionModel()
            if selection is not None:
                selection.selectionChanged.connect(
                    self.guard(lambda *_a: self._on_row_selected()))
        else:
            if with_closeness != self._with_closeness:
                self._model.set_columns(self._columns(with_closeness))
            self._model.set_rows(rows)
        self._with_closeness = with_closeness
        # Le remplissage vide la sélection : les actions qui en dépendent
        # doivent s'éteindre avec elle, sans attendre un clic.
        self._update_actions(len(self._selected_rows()))

    def _fill_tree(self) -> None:
        """Arbre des dossiers, construit depuis les chemins indexés.

        **Chaque nœud porte le total de ce qu'il contient**, sous-dossiers
        compris : le compte n'était posé que sur les feuilles, et les nœuds
        visibles — les seuls que l'on voit sans déplier — n'affichaient rien.

        **Les niveaux de passage sont dépliés d'office.** La carte range tout
        sous « SAMPLES » : l'arbre s'ouvrait donc sur deux lignes, dont une
        inutile, dans un panneau de 270 pixels. On déplie tant qu'un dossier
        n'a qu'un seul enfant, puis un cran de plus : les cinq familles de la
        carte sont visibles d'emblée.
        """
        self._tree.blockSignals(True)
        self._tree.clear()

        try:
            folders = self.lib.folders("sample")
        except Exception as exc:  # noqa: BLE001
            log.debug("dossiers indisponibles : %s", exc)
            folders = []

        # Totaux cumulés : chaque segment d'un chemin reçoit le compte de
        # toutes les feuilles qui passent par lui.
        totaux: dict[str, int] = {}
        for name, count in folders:
            segments = [s for s in str(name).split("/") if s]
            for profondeur in range(len(segments)):
                chemin = "/".join(segments[:profondeur + 1])
                totaux[chemin] = totaux.get(chemin, 0) + int(count)

        total = sum(int(c) for _n, c in folders)
        root = QTreeWidgetItem([tr("Tous les sons  (%d)") % total])
        root.setData(0, Qt.ItemDataRole.UserRole, "")
        self._tree.addTopLevelItem(root)

        nodes: dict[str, QTreeWidgetItem] = {"": root}
        for name, _count in sorted(folders):
            parts = [p for p in str(name).split("/") if p]
            path = ""
            parent = root
            for part in parts:
                path = f"{path}/{part}" if path else part
                node = nodes.get(path)
                if node is None:
                    node = QTreeWidgetItem(
                        ["%s  (%d)" % (part, totaux.get(path, 0))])
                    node.setData(0, Qt.ItemDataRole.UserRole, path)
                    node.setToolTip(0, path)
                    parent.addChild(node)
                    nodes[path] = node
                parent = node

        root.setExpanded(True)
        self._deplier_les_passages(root)
        self._tree.setCurrentItem(root)
        self._tree.blockSignals(False)

    @staticmethod
    def _deplier_les_passages(item) -> None:
        """Déplie les dossiers à enfant unique, puis un niveau de plus.

        Un dossier qui n'a qu'un enfant n'offre aucun choix : le replier ne
        cache rien et coûte un clic. On descend donc la chaîne, et on ouvre
        encore le premier niveau qui, lui, offre un vrai choix.
        """
        courant = item
        while courant.childCount() == 1:
            courant.setExpanded(True)
            courant = courant.child(0)
        courant.setExpanded(True)

    def _on_folder_selected(self) -> None:
        item = self._tree.currentItem()
        self._folder = (item.data(0, Qt.ItemDataRole.UserRole) or ""
                        if item is not None else "")
        self._reload()

    # -- sélection ---------------------------------------------------------- #

    def _selected_rows(self) -> list:
        """Lignes brutes sélectionnées."""
        if self._model is None or self._proxy is None:
            return []
        out = []
        selection = self._table.selectionModel()
        if selection is None:
            return []
        for index in selection.selectedRows():
            row = self._model.row_at(self._proxy.mapToSource(index).row())
            if row is not None:
                out.append(row)
        return out

    def _on_row_selected(self) -> None:
        rows = self._selected_rows()
        self._update_actions(len(rows))
        if not rows:
            return
        row = rows[0]
        rel = row["rel"] if "rel" in row.keys() else ""
        self._show(rel, row)
        if self.ctx.settings.autoplay:
            self._play()

    def _update_actions(self, combien: int) -> None:
        """Éteint les actions qui exigent une sélection.

        Elles répondaient par une boîte « Aucune sélection » : un
        avertissement après coup, là où un bouton éteint dit avant le clic ce
        qui manque. « Découper » ne s'allume que sur **un seul** son, comme
        le fait le découpage lui-même.
        """
        for bouton, mini, maxi in (
                (self._play_button, 1, None),
                (self._process_button, 1, None),
                (self._slice_button, 1, 1),
                (self._wavetable_button, 1, 1),
                (self._similar_button, 1, 1)):
            assez = combien >= mini and (maxi is None or combien <= maxi)
            bouton.setEnabled(bool(assez))
        self._reveal_button.setEnabled(combien >= 1)
        # « Sons proches » sert aussi à sortir de ce mode : il reste allumé
        # tant qu'on y est, sinon on ne pourrait plus revenir à la liste.
        if self._similar_to:
            self._similar_button.setEnabled(True)

    def _show(self, rel: str, row) -> None:
        """Remplit le panneau d'aperçu."""
        self._current = rel
        self._name.setText(Path(rel).stem or "—")
        self._path.setText(rel)
        self.sampleChosen.emit(rel)

        path = self.sd.resolve_sample(rel) if self.sd is not None else None
        if path is None:
            self._wave.clear()
            self._info.set_rows([(tr("Fichier"),
                                  tr("introuvable sur la carte"))])
            self._usage.setText("")
            return

        info = wav.probe(path)
        if info.ok:
            try:
                self._wave.set_peaks(wav.peaks(path, buckets=PEAK_BUCKETS),
                                     info.duration, info.sample_rate)
            except Exception as exc:  # noqa: BLE001
                log.debug("enveloppe illisible pour %s : %s", rel, exc)
                self._wave.clear()
        else:
            self._wave.clear()

        # Une seule ligne de format : « 44 100 Hz · 16 bits · mono ».
        # Quatre lignes séparées répétaient ce que la colonne « Format » de
        # la table dit déjà, et volaient la hauteur à la forme d'onde.
        if info.ok:
            canaux = {1: tr("mono"), 2: tr("stéréo")}.get(
                info.channels, tr("%d canaux") % info.channels)
            format_long = tr("%s Hz · %d bits · %s") % (
                integer(info.sample_rate), info.bit_depth, canaux)
            if info.fmt and info.fmt.lower() not in ("pcm", "wav"):
                format_long += " · %s" % info.fmt
        else:
            format_long = "—"

        details: list[tuple[str, object]] = [
            (tr("Durée"), human_duration(info.duration) if info.ok else "—"),
            (tr("Format"), format_long),
            (tr("Taille"),
             human_size(row["size"] if "size" in row.keys() else 0)),
        ]
        if not info.ok and info.error:
            details.append((tr("Erreur"), info.error))
        for key in ("bpm", "key", "category"):
            if key in row.keys() and row[key]:
                label = {"bpm": tr("Tempo"), "key": tr("Tonalité"),
                         "category": tr("Catégorie")}[key]
                value = (f"{row[key]:.0f} BPM" if key == "bpm"
                         else row[key])
                details.append((label, value))
        self._info.set_rows(details)

        # Notation et étiquettes.
        try:
            rating = self.lib.get_rating("sample", rel)
        except Exception:  # noqa: BLE001
            rating = {"stars": 0, "favorite": 0}
        self._stars.set_value(int(rating.get("stars", 0)))
        self._fav.blockSignals(True)
        self._fav.setChecked(bool(rating.get("favorite")))
        self._fav.blockSignals(False)
        self._fill_tags(rel)
        self._show_deluge_favourite(rel)

        count = row["used_count"] if "used_count" in row.keys() else 0
        if count:
            self._usage.setText(counted(
                count, N_("Utilisé par %d fichier."),
                N_("Utilisé par %d fichiers.")))
        else:
            self._usage.setText(tr("Utilisé par aucun fichier de la carte."))

    def _fill_tags(self, rel: str) -> None:
        clear_layout(self._tags_row)
        try:
            tags = self.lib.tags_of("sample", rel)
        except Exception:  # noqa: BLE001
            tags = []
        for name in tags:
            chip = TagChip(name, category_color(name))
            chip.removed.connect(self.guard(self._remove_tag))
            self._tags_row.addWidget(chip)
        self._tags_row.addStretch(1)

    # -- actions ------------------------------------------------------------ #

    def _play(self) -> None:
        if not self._current or self.player is None or self.sd is None:
            return
        path = self.sd.resolve_sample(self._current)
        if path is None:
            self.say(tr("Fichier introuvable."))
            return
        try:
            self.player.set_volume(self.ctx.settings.preview_volume)
            self.player.play_file(path)
        except Exception as exc:  # noqa: BLE001 - audio indisponible
            log.debug("lecture impossible : %s", exc)
            self.say(tr("Lecture impossible : %s") % exc)

    def _play_from(self, _seconds: float) -> None:
        """Le moteur d'aperçu ne sait pas démarrer à une position donnée."""
        self._play()

    def _stop(self) -> None:
        if self.player is not None:
            try:
                self.player.stop()
            except Exception as exc:  # noqa: BLE001
                log.debug("arrêt impossible : %s", exc)

    def _reveal(self) -> None:
        if not self._current or self.sd is None:
            return
        path = self.sd.resolve_sample(self._current)
        if path is None:
            self.say(tr("Fichier introuvable."))
            return
        from PyQt6.QtCore import QUrl
        from PyQt6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))

    # -- du PC vers le Deluge, et retour ---------------------------------------- #

    def _send(self) -> None:
        """Choisir des fichiers du PC à envoyer au Deluge, dans le dossier
        choisi dans l'arbre s'il y en a un."""
        from PyQt6.QtWidgets import QFileDialog

        from ..sendfiles import open_filter

        depart = Path.home() / "Downloads"
        choisis, _filtre = QFileDialog.getOpenFileNames(
            self, tr("Envoyer au Deluge"),
            str(depart if depart.is_dir() else Path.home()),
            open_filter())
        if choisis:
            dossier = self._folder if self._folder.upper().startswith(
                "SAMPLES") else ""
            self.sendRequested.emit(list(choisis), dossier)

    def mime_for_rows(self, rows):
        """Les fichiers de ces lignes, pour un glisser vers le PC."""
        from PyQt6.QtCore import QMimeData, QUrl

        if self.sd is None:
            return None
        adresses = []
        for row in rows:
            try:
                rel = row["rel"]
            except (KeyError, IndexError, TypeError):
                continue
            chemin = self.sd.resolve_sample(rel)
            if chemin is not None:
                adresses.append(QUrl.fromLocalFile(str(chemin)))
        if not adresses:
            return None
        donnees = QMimeData()
        donnees.setUrls(adresses)
        return donnees

    def _clear_filters(self) -> None:
        """Retire aussi le dossier choisi dans l'arbre : un son reçu du
        Deluge s'affiche dans la liste entière."""
        racine = self._tree.topLevelItem(0) if self._tree.topLevelItemCount() \
            else None
        if racine is not None:
            self._tree.blockSignals(True)
            self._tree.setCurrentItem(racine)
            self._tree.blockSignals(False)
        super()._clear_filters()

    def _set_stars(self, value: int) -> None:
        if not self._current:
            return
        self.lib.set_rating("sample", self._current, stars=int(value))
        self.say(tr("Note : %d/5") % value)

    def _set_favorite(self, checked: bool) -> None:
        if not self._current:
            return
        self.lib.set_rating("sample", self._current, favorite=bool(checked))

    def _show_deluge_favourite(self, rel: str) -> None:
        """Dit si le son est sur un pad de favori du Deluge."""
        from ...core import favourites

        fav = favourites.favourite_of(self.sd, "SAMPLES", rel) \
            if self.sd is not None and rel else None
        if fav is not None:
            self._deluge_fav.setText(tr("Sur le Deluge : banque %d, pad %d.")
                                     % (fav.bank + 1, fav.position + 1))
            self._deluge_fav_button.setText(tr("Retirer du pad du Deluge"))
        else:
            self._deluge_fav.setText("")
            self._deluge_fav_button.setText(tr("Sur un pad du Deluge"))
        self._deluge_fav.setVisible(fav is not None)
        self._deluge_fav_button.setEnabled(bool(rel))

    def _toggle_deluge_favourite(self) -> None:
        """Pose le son sur le premier pad libre des favoris du Deluge, ou
        l'en retire — après accord : la banque est réécrite."""
        from ...core import favourites

        rel = self._current
        if not rel:
            return
        card = self.writable_card()
        if card is None:
            return
        retirer = favourites.plan_remove(card, "SAMPLES", rel)
        ajout = None if retirer is not None else \
            favourites.plan_add(card, "SAMPLES", rel)
        if retirer is None and ajout is None:
            self.say(tr("Les 256 pads de favoris du Deluge sont pris."))
            return
        fav = retirer or ajout
        try:
            banque = favourites.write(card, "SAMPLES", add=ajout,
                                      remove=retirer)
        except ValueError as exc:
            self.say(tr("Favori impossible : %s.") % exc)
            return
        texte = (tr("« %s » quitte le pad %d de la banque %d des favoris "
                    "d'échantillons du Deluge.") if retirer is not None else
                 tr("« %s » va sur le pad %d de la banque %d des favoris "
                    "d'échantillons du Deluge.")) % (
            Path(rel).name, fav.position + 1, fav.bank + 1)
        texte += NL + NL + tr(
            "%s est réécrit ; l'ancienne version est gardée dans _BACKUP. "
            "Si le navigateur d'échantillons du Deluge est ouvert, quittez-le "
            "avant l'envoi : il réécrit cette banque au moindre pad "
            "changé.") % banque
        if getattr(self.ctx.settings, "confirm_writes", True):
            reponse = QMessageBox.question(
                self, tr("Favoris du Deluge"), texte + NL + NL
                + tr("Continuer ?"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if reponse != QMessageBox.StandardButton.Yes:
                return
        favourites.write(card, "SAMPLES", add=ajout, remove=retirer,
                         apply=True)
        if ajout is not None:
            self.lib.set_rating("sample", rel, favorite=True)
            self._fav.blockSignals(True)
            self._fav.setChecked(True)
            self._fav.blockSignals(False)
        self._show_deluge_favourite(rel)
        self.say(tr("Favoris du Deluge mis à jour : %s.") % banque)
        self.cardModified.emit()

    def _remove_tag(self, name: str) -> None:
        if not self._current:
            return
        self.lib.remove_tag("sample", self._current, name)
        self._fill_tags(self._current)
        self._fill_tag_filter()

    def add_tag(self, name: str) -> None:
        """Ajoute une étiquette à l'échantillon courant."""
        if not self._current or not name.strip():
            return
        self.lib.add_tag("sample", self._current, name.strip(),
                         category_color(name.strip()))
        self._fill_tags(self._current)
        self._fill_tag_filter()

    def _add_tag_from_edit(self) -> None:
        """Le champ « Nouvelle étiquette… » : Entrée ou [Ajouter]."""
        name = self._tag_edit.text().strip()
        if not name:
            return
        if not self._current:
            self.say(tr("Choisissez d'abord un échantillon."))
            return
        self.add_tag(name)
        self._tag_edit.clear()
        self.say(tr("Étiquette « %s » ajoutée.") % name)

    def _fill_tag_filter(self) -> None:
        """Le filtre par étiquette, et les étiquettes que propose le champ."""
        current = self._tag_filter.currentData() or ""
        try:
            tags = [(name, n) for name, _color, n in self.lib.all_tags() if n]
        except Exception as exc:  # noqa: BLE001
            log.debug("étiquettes indisponibles : %s", exc)
            tags = []
        self._tag_filter.blockSignals(True)
        self._tag_filter.clear()
        self._tag_filter.addItem(tr("Toutes étiquettes"), "")
        for name, count in tags:
            self._tag_filter.addItem(f"{name} ({count})", name)
        index = self._tag_filter.findData(current)
        self._tag_filter.setCurrentIndex(max(0, index))
        self._tag_filter.blockSignals(False)
        self._tag_filter.setVisible(bool(tags))
        completer = QCompleter([name for name, _n in tags], self._tag_edit)
        completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._tag_edit.setCompleter(completer)

    # -- rafraîchissement --------------------------------------------------- #

    # -- découpage ---------------------------------------------------------- #

    def _slice(self) -> None:
        """Ouvre le découpeur sur l'échantillon sélectionné."""
        card = self.card_or_warn()
        if card is None:
            return
        rows = self._selected_rows()
        if not rows:
            QMessageBox.information(
                self, tr("Aucune sélection"),
                tr("Sélectionnez la boucle à découper dans la liste."))
            return
        if len(rows) > 1:
            QMessageBox.information(
                self, tr("Un seul échantillon"),
                tr("Le découpage porte sur une boucle à la fois : "
                   "%d sont sélectionnées.") % len(rows))
            return

        dialog = SliceDialog(self.ctx, rows[0]["rel"], self)
        dialog.exec()
        if dialog.written_song:
            self.songWritten.emit(dialog.written_song)
        if dialog.written:
            self.say(tr("Découpage écrit : %s") % dialog.written)
            self.cardModified.emit()
            self._reload()

    # -- une table d'onde --------------------------------------------------- #

    def _wavetable(self) -> None:
        """Une table d'onde tirée du son choisi, après son nom et l'accord."""
        from ...core import wavetable

        card = self.writable_card()
        rows = self._selected_rows()
        if card is None or len(rows) != 1:
            return
        rel = rows[0]["rel"]
        nom, ok = QInputDialog.getText(
            self, tr("Table d'onde"),
            tr("Nom de la table, dans %s :") % wavetable.FOLDER,
            QLineEdit.EchoMode.Normal, Path(rel).stem)
        if not ok or not nom.strip():
            return
        cible, erreur = wavetable.write_wavetable(card, rel, nom.strip())
        if erreur:
            self.say(tr("Table d'onde impossible : %s.") % erreur)
            return
        if getattr(self.ctx.settings, "confirm_writes", True):
            reponse = QMessageBox.question(
                self, tr("Table d'onde"),
                tr("Écrire %s : %d cycles de %d échantillons, prélevés du "
                   "début à la fin de « %s ». Aucun fichier existant n'est "
                   "remplacé.%sContinuer ?") % (
                    cible, wavetable.DEFAULT_CYCLES, wavetable.CYCLE_SIZE,
                    Path(rel).name, NL + NL),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes)
            if reponse != QMessageBox.StandardButton.Yes:
                return
        ecrit, erreur = wavetable.write_wavetable(card, rel, nom.strip(),
                                                  apply=True)
        if erreur:
            self.say(tr("Table d'onde impossible : %s.") % erreur)
            return
        from ...core.scan import index_samples

        index_samples(card, self.lib, [card.abs(ecrit)])
        self.say(tr("Table d'onde écrite : %s. Sur le Deluge, choisissez-la "
                    "pour un oscillateur de type WAVETABLE ; le générateur "
                    "s'en sert aussi.") % ecrit)
        self.cardModified.emit()

    # -- un instrument multi-échantillon ------------------------------------ #

    def _instrument_folder(self) -> str:
        """Le dossier choisi dans l'arbre, sinon celui du son choisi."""
        if self._folder and self._folder.upper().startswith("SAMPLES"):
            return self._folder
        if self._current:
            return str(Path(self._current).parent).replace("\\", "/")
        return ""

    def _instrument(self) -> None:
        card = self.card_or_warn()
        if card is None:
            return
        dossier = self._instrument_folder()
        if not dossier:
            QMessageBox.information(
                self, tr("Créer un instrument"),
                tr("Choisissez un dossier dans l'arbre, ou un des sons du "
                   "dossier dans la liste."))
            return
        self.say(tr("Lecture des hauteurs de %s…") % dossier)
        self.run(multisample.plan_instrument, card, dossier,
                 on_result=self.guard(self._instrument_ready),
                 on_error=self.guard(
                     lambda m: self.say(tr("Échec : %s") % m)),
                 title=tr("Hauteurs des sons"))

    def _instrument_ready(self, plan) -> None:
        if plan is None:
            return
        if not plan:
            QMessageBox.information(
                self, tr("Créer un instrument"),
                tr("Aucun son de %s dont la hauteur soit connue : ni dans son "
                   "nom, ni à l'écoute.") % plan.folder)
            return
        dialog = InstrumentDialog(self.ctx, plan, self)
        dialog.exec()
        if dialog.written:
            self.say(tr("Instrument écrit : %s. Il se charge sur le Deluge "
                        "comme tout preset.") % ", ".join(dialog.written))
            self.cardModified.emit()

    # -- traitement par lot ------------------------------------------------- #

    def _process(self) -> None:
        """Traite la sélection : choix, simulation, confirmation, exécution."""
        card = self.writable_card()
        if card is None:
            return
        rows = self._selected_rows()
        if not rows:
            QMessageBox.information(
                self, tr("Aucune sélection"),
                tr("Sélectionnez les échantillons à traiter dans la liste."))
            return

        dialog = ProcessDialog(len(rows), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        rels = [r["rel"] for r in rows]
        plan = samplefix.plan_custom(card, self.lib, rels,
                                     **dialog.actions())
        if not plan:
            motif = (plan.skipped[0].skipped if plan.skipped
                     else tr("aucun traitement coché"))
            self.say(tr("Rien à faire : %s.") % motif)
            return

        confirm = PlanDialog(plan, self, tr("Traitement des échantillons"))
        if confirm.exec() != QDialog.DialogCode.Accepted:
            self.say(tr("Traitement annulé."))
            return

        self.say(counted(len(plan), N_("Traitement de %d fichier…"),
                         N_("Traitement de %d fichiers…")))
        self.run(self._do_process, plan, card,
                 on_result=self.guard(self._process_done),
                 on_error=self.guard(
                     lambda m: self.say(tr("Échec : %s") % m)),
                 title=tr("Traitement"))

    def _undo_fix(self) -> None:
        """Remet les originaux d'un traitement : choix, compte, accord."""
        card = self.writable_card()
        if card is None:
            return
        sauvegardes = samplefix.fix_backups(card)
        if not sauvegardes:
            QMessageBox.information(
                self, tr("Annuler un traitement"),
                tr("Aucun traitement à annuler : les originaux d'un "
                   "traitement sont gardés dans _BACKUP, à la racine de la "
                   "carte, et il n'y en a pas."))
            return
        from datetime import datetime

        libelles = [plural(s.files, N_("%s — %d fichier"),
                           N_("%s — %d fichiers")) % (
            datetime.fromtimestamp(s.when).strftime("%d/%m/%Y %H:%M"),
            s.files) for s in sauvegardes]
        choix, ok = QInputDialog.getItem(
            self, tr("Annuler un traitement"),
            tr("Traitement dont remettre les originaux :"), libelles, 0,
            False)
        if not ok or choix not in libelles:
            return
        sauvegarde = sauvegardes[libelles.index(choix)]
        reponse = QMessageBox.question(
            self, tr("Annuler un traitement"),
            plural(sauvegarde.files,
                   N_("%d fichier va être remis tel qu'avant ce traitement. "
                      "Sa version actuelle est gardée dans _BACKUP."
                      "%sContinuer ?"),
                   N_("%d fichiers vont être remis tels qu'avant ce "
                      "traitement. Leur version actuelle est gardée dans "
                      "_BACKUP.%sContinuer ?"))
            % (sauvegarde.files, NL + NL),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if reponse != QMessageBox.StandardButton.Yes:
            return
        self.say(tr("Remise des originaux…"))
        self.run(samplefix.restore, card, sauvegarde.rel, self.lib, True,
                 on_result=self.guard(self._undo_fix_done),
                 on_error=self.guard(
                     lambda m: self.say(tr("Échec : %s") % m)),
                 title=tr("Annulation d'un traitement"))

    def _undo_fix_done(self, result) -> None:
        if not result:
            return
        nombre, erreurs = result
        if erreurs:
            QMessageBox.warning(
                self, tr("Annulation partielle"),
                plural(nombre - len(erreurs),
                       N_("%d fichier remis, %d en échec :%s%s"),
                       N_("%d fichiers remis, %d en échec :%s%s"))
                % (nombre - len(erreurs), len(erreurs), NL + NL,
                   NL.join(erreurs[:12])))
        else:
            self.say(counted(
                nombre, N_("%d fichier remis tel qu'avant le traitement."),
                N_("%d fichiers remis tels qu'avant le traitement.")))
        self.cardModified.emit()
        self._reload()

    def _do_process(self, plan, card, progress=None, should_stop=None):
        return plan.apply(card, self.lib, progress=progress,
                          should_stop=should_stop)

    def _process_done(self, result) -> None:
        if result is None:
            return
        if result.failed:
            detail = NL.join(tr("%s : %s") % (rel, msg)
                             for rel, msg in result.failed[:12])
            QMessageBox.warning(
                self, tr("Traitement partiel"),
                plural(len(result.done),
                       N_("%d fichier traité, %d en échec :%s%s"),
                       N_("%d fichiers traités, %d en échec :%s%s"))
                % (len(result.done), len(result.failed), NL + NL, detail))
        if result.backup_dir:
            self.say(tr("%s Originaux dans %s.")
                     % (result.summary(), result.backup_dir))
        else:
            self.say(result.summary())
        self.cardModified.emit()
        self._reload()

    def _refresh(self) -> None:
        self._fill_categories()
        self._fill_tag_filter()
        self._fill_tree()
        self._reload()

    def _fill_categories(self) -> None:
        current = self._category.currentData() or ""
        self._category.blockSignals(True)
        self._category.clear()
        self._category.addItem(tr("Toutes catégories"), "")
        try:
            for name, count in self.lib.categories("sample"):
                self._category.addItem(f"{name} ({count})", name)
        except Exception as exc:  # noqa: BLE001
            log.debug("catégories indisponibles : %s", exc)
        index = self._category.findData(current)
        self._category.setCurrentIndex(max(0, index))
        self._category.blockSignals(False)
