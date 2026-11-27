# -*- coding: utf-8 -*-
"""Tests des widgets de l'interface.

Séparés de ``test_core.py`` parce qu'ils ont besoin de Qt : le noyau, lui,
doit rester importable sans PyQt6 (SPEC §0.7), et mélanger les deux ferait
perdre cette garantie.

Tournent sans écran grâce à ``QT_QPA_PLATFORM=offscreen``, réglé avant
l'import de Qt. Si PyQt6 est absent, tout le module est sauté plutôt que de
faire échouer la suite.
"""

from __future__ import annotations

import faulthandler
import hashlib
import os
import re
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# --------------------------------------------------------------------------- #
# Bac à sable — avant tout import de ``delugeapp``
# --------------------------------------------------------------------------- #
# Rien ici ne doit toucher aux réglages réels de l'utilisateur. Ce n'est pas
# une précaution théorique : c'est arrivé trois fois, et la dernière a éteint
# ``confirm_writes`` et ``always_backup_before_write`` — les deux filets qui
# protègent une carte contenant des mois de travail.
#
# Ces quatre lignes doivent rester **au-dessus** de l'import de ``delugeapp``,
# qui calcule ses chemins au moment de l'import. Elles sont répétées dans
# chaque module de test, et non dans ``tests/__init__.py`` : ``unittest
# discover`` charge les modules à plat, sans importer le paquet.
#
# ``TestDossierDeConfiguration.test_la_suite_n_ecrit_pas_chez_l_utilisateur``
# échoue si on les retire.
import os as _os                                             # noqa: E402
import tempfile as _tempfile                                 # noqa: E402

BAC_A_SABLE = Path(_tempfile.gettempdir()) / "noctiluca-tests"
BAC_A_SABLE.mkdir(parents=True, exist_ok=True)
_os.environ["NOCTILUCA_CONFIG"] = str(BAC_A_SABLE)

# Les aides partagées (``tests/aides_guide.py``), par leur nom : ``unittest
# discover -s tests`` charge les modules à plat, pytest en paquet.
import sys as _sys                                           # noqa: E402

_DOSSIER = str(Path(__file__).resolve().parent)
if _DOSSIER not in _sys.path:
    _sys.path.insert(0, _DOSSIER)
import aides_guide                                           # noqa: E402
import aides_points                                          # noqa: E402


import numpy as np

try:
    from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
    from PyQt6.QtGui import QMouseEvent, QWheelEvent
    from PyQt6.QtWidgets import QApplication, QLabel, QTableView, QWidget

    HAVE_QT = True
except ImportError:  # pragma: no cover - dépend de l'installation
    HAVE_QT = False

if not HAVE_QT:  # pragma: no cover
    raise unittest.SkipTest("PyQt6 absent : tests d'interface sautés")

from delugeapp.core import (db, genres, rhythm, scan, sdcard, synthgen,
                            theory, wav)
from delugeapp.core import dxml
from delugeapp.core.model import Kit, Song, SynthPreset
from delugeapp.ui import icons, theme
from delugeapp.ui.widgets import common
from delugeapp.ui.widgets.envelope import EnvelopeEditor
from delugeapp.ui.widgets.filtercurve import FilterCurve, SpectrumView
from delugeapp.ui.widgets.knob import Knob
from delugeapp.ui.widgets.padgrid import PadGrid, SongPreview, StepSequencer
from delugeapp.ui.widgets.piano import PianoKeys
from delugeapp.ui.widgets.waveform import WaveformView

#: Application Qt partagée : Qt n'en accepte qu'une par processus.
_APP: QApplication | None = None

# --------------------------------------------------------------------------- #
# Aucune fenêtre modale réelle
# --------------------------------------------------------------------------- #
# Hors écran, une fenêtre modale attend un clic qui ne viendra jamais : la
# suite se fige sans un mot. C'est arrivé deux fois le 13 octobre 2026, et
# cinq passages d'affilée n'ont pas su le reproduire — une course de minutage,
# donc. Les classes de test remplacent les dialogues dont elles ont besoin,
# puis rétablissent ce qu'elles avaient trouvé : ce sont désormais ces
# remparts qu'elles rétablissent, plus les vrais dialogues. Une fenêtre qui
# passe quand même (le résultat tardif d'un fil, la minuterie d'une fenêtre
# d'un test précédent) reçoit un refus, et le test en cours échoue en la
# nommant au lieu de figer la suite.

#: Fenêtres modales demandées sans avoir été neutralisées par le test.
_MODALES_REFUSEES: list[str] = []

#: Au-delà, un test est tenu pour figé : la pile de chaque fil est écrite et
#: le processus s'arrête. Le plus long test d'interface dure une dizaine de
#: secondes. Sur les machines de GitHub, bien plus lentes, l'étape des clips
#: a dépassé 2 minutes sous Windows et arrêté toute la suite (9 novembre
#: 2026) : 10 minutes y laissent le temps sans cacher un vrai blocage.
_DELAI_MAX_TEST = 600 if os.environ.get("GITHUB_ACTIONS") else 120

#: ``(propriétaire, nom, original)`` de chaque remplacement, pour les rendre.
_ORIGINAUX: list[tuple[object, str, object]] = []


class _Refus:
    """Remplace une fonction statique de dialogue : note l'appel, refuse.

    Un objet appelable plutôt qu'une fonction : il ne se lie pas à une
    instance, et les tests qui le sauvegardent puis le rétablissent par
    simple affectation le retrouvent intact.
    """

    def __init__(self, nom: str, reponse) -> None:
        self.nom = nom
        self.reponse = reponse

    def __call__(self, *args, **kwargs):
        textes = [a for a in args if isinstance(a, str)]
        _MODALES_REFUSEES.append(
            "%s(%s)" % (self.nom, " — ".join(t[:60] for t in textes[:2])))
        return self.reponse


def _exec_refuse(dialogue, *args):
    """Remplace ``QDialog.exec`` : seule la classe de base la définit."""
    from PyQt6.QtWidgets import QDialog

    _MODALES_REFUSEES.append(
        "%s.exec(%s)" % (type(dialogue).__name__, dialogue.windowTitle()))
    return QDialog.DialogCode.Rejected


def _armer_chien_de_garde() -> bool:
    """Arme le minuteur de :data:`_DELAI_MAX_TEST` secondes.

    Rend ``False`` quand ``sys.stderr`` n'a pas de descripteur de fichier
    (certains lanceurs d'IDE) : on se passe alors de chien de garde.
    """
    try:
        faulthandler.dump_traceback_later(_DELAI_MAX_TEST, exit=True)
    except (RuntimeError, ValueError, OSError):
        return False
    return True


def _remplacer(proprietaire, nom: str, valeur) -> None:
    _ORIGINAUX.append((proprietaire, nom, vars(proprietaire)[nom]))
    setattr(proprietaire, nom, valeur)


def _poser_les_remparts() -> None:
    """Refuse les dialogues bloquants et masque les ports MIDI.

    Chaque dialogue répond « non » ou « annuler ». Aucun port MIDI n'est
    visible : Deluge branché pendant la suite, le test qui clique tout lui
    enverrait la note d'essai de la page Réglages, et les fenêtres
    principales, connectées d'elles-mêmes, prendraient ses ports.

    Une seconde pose ne fait rien : elle prendrait les remparts pour les
    originaux, et ``tearDownModule`` ne saurait plus les rendre.
    """
    from PyQt6.QtWidgets import QDialog, QFileDialog, QInputDialog, QMessageBox

    from delugeapp.core import midiport

    if _ORIGINAUX:
        return
    non = QMessageBox.StandardButton.No
    remparts = [
        (QMessageBox, "question", non), (QMessageBox, "information", non),
        (QMessageBox, "warning", non), (QMessageBox, "critical", non),
        (QMessageBox, "about", None),
        (QFileDialog, "getSaveFileName", ("", "")),
        (QFileDialog, "getOpenFileName", ("", "")),
        (QFileDialog, "getOpenFileNames", ([], "")),
        (QFileDialog, "getExistingDirectory", ""),
        (QInputDialog, "getText", ("", False)),
        (QInputDialog, "getMultiLineText", ("", False)),
        (QInputDialog, "getInt", (0, False)),
        (QInputDialog, "getDouble", (0.0, False)),
        (QInputDialog, "getItem", ("", False)),
    ]
    for classe, nom, reponse in remparts:
        _remplacer(classe, nom, _Refus("%s.%s" % (classe.__name__, nom), reponse))
    _remplacer(QDialog, "exec", _exec_refuse)
    _remplacer(midiport, "outputs", lambda: [])
    _remplacer(midiport, "inputs", lambda: [])


def setUpModule() -> None:  # noqa: N802 - API unittest
    global _APP
    _APP = QApplication.instance() or QApplication([])
    theme.apply_theme(_APP)
    _poser_les_remparts()


def tearDownModule() -> None:  # noqa: N802 - API unittest
    while _ORIGINAUX:
        proprietaire, nom, original = _ORIGINAUX.pop()
        setattr(proprietaire, nom, original)


def _mouse(kind, x: float, y: float = 10.0) -> QMouseEvent:
    """Événement souris synthétique, bouton gauche."""
    button = Qt.MouseButton.LeftButton
    return QMouseEvent(kind, QPointF(x, y), button, button,
                       Qt.KeyboardModifier.NoModifier)


def _wheel(x: float, y: float, delta: int,
           modifier=Qt.KeyboardModifier.NoModifier) -> QWheelEvent:
    """Événement molette synthétique."""
    return QWheelEvent(QPointF(x, y), QPointF(x, y), QPoint(0, 0),
                       QPoint(0, int(delta)), Qt.MouseButton.NoButton,
                       modifier, Qt.ScrollPhase.NoScrollPhase, False)


class WidgetCase(unittest.TestCase):
    """Base commune : garde une référence aux widgets créés."""

    def setUp(self):
        self._widgets: list = []
        # Les nettoyages passent après tous les ``tearDown``, file d'événements
        # vidée ; ils s'exécutent dans l'ordre inverse de leur inscription.
        if _armer_chien_de_garde():
            self.addCleanup(faulthandler.cancel_dump_traceback_later)
        self.addCleanup(self._aucune_modale)
        self.addCleanup(self._aucun_rempart_epingle)

    def tearDown(self):
        for widget in self._widgets:
            widget.deleteLater()
        if _APP is not None:
            _APP.processEvents()

    def _aucune_modale(self) -> None:
        """Échoue si une fenêtre modale a été demandée sans être neutralisée."""
        refusees = list(_MODALES_REFUSEES)
        _MODALES_REFUSEES.clear()
        if refusees:
            self.fail("fenêtre modale non neutralisée, pendant ce test ou "
                      "juste avant (elle aurait figé la suite) : "
                      + " ; ".join(refusees))

    def _aucun_rempart_epingle(self) -> None:
        """Échoue si le test a laissé le rempart de ``QDialog.exec`` collé
        sur une sous-classe.

        Sauvegarder ``PlanDialog.exec`` lit la méthode **héritée** — le
        rempart —, et la réaffecter ensuite l'épingle sur ``PlanDialog`` :
        les tests suivants qui neutralisent ``QDialog.exec`` ne touchent
        plus ce dialogue, et le refus les fait échouer. Vu le 15 octobre
        2026 sous pytest, qui suit l'ordre du fichier ; ``unittest``, qui
        trie les classes, passait ``TestClicsReels`` avant les fautifs.
        """
        from PyQt6.QtWidgets import QDialog

        vues, a_voir, epingles = set(), list(QDialog.__subclasses__()), []
        while a_voir:
            classe = a_voir.pop()
            if classe in vues:
                continue
            vues.add(classe)
            a_voir.extend(classe.__subclasses__())
            if vars(classe).get("exec") is _exec_refuse:
                epingles.append(classe.__name__)
                # Décollé tout de suite : un seul test échoue, pas la suite.
                delattr(classe, "exec")
        if epingles:
            self.fail("rempart de QDialog.exec épinglé sur %s : utiliser "
                      "mock.patch.object, qui rend l'héritage"
                      % ", ".join(sorted(epingles)))

    def shown(self, widget, width: int = 400, height: int = 120):
        """Affiche un widget hors écran et le dimensionne.

        Beaucoup de widgets calculent leur géométrie à partir de leur taille
        réelle : sans ``resize`` ni ``show``, les clics synthétiques tombent
        à côté.
        """
        widget.resize(width, height)
        widget.show()
        if _APP is not None:
            _APP.processEvents()
        self._widgets.append(widget)
        return widget


class TestRempartsDeLaSuite(WidgetCase):
    """Ni fenêtre modale réelle ni port MIDI réel pendant les tests d'interface.

    Une modale oubliée fait échouer le test au lieu de figer la suite ; un
    Deluge branché pendant la suite ne reçoit rien.
    """

    def test_une_modale_oubliee_repond_non_sans_attendre(self):
        import time

        from PyQt6.QtWidgets import QDialog, QFileDialog, QMessageBox

        dialogue = QDialog()
        self._widgets.append(dialogue)
        debut = time.monotonic()
        reponse = QMessageBox.question(None, "Écraser ?", "Le fichier existe.")
        code = dialogue.exec()
        chemin = QFileDialog.getSaveFileName(None, "Exporter")
        vues = list(_MODALES_REFUSEES)
        _MODALES_REFUSEES.clear()

        self.assertLess(time.monotonic() - debut, 1.0)
        self.assertEqual(reponse, QMessageBox.StandardButton.No)
        self.assertEqual(code, QDialog.DialogCode.Rejected)
        self.assertEqual(chemin, ("", ""))
        self.assertEqual(len(vues), 3, vues)
        self.assertIn("Écraser ?", vues[0])

    def test_le_test_qui_l_oublie_echoue_en_la_nommant(self):
        class Oublieux(WidgetCase):
            def test_oubli(self):
                from PyQt6.QtWidgets import QMessageBox

                QMessageBox.information(None, "Kit écrit", "12 rangées")

        resultat = unittest.TestResult()
        # Le cas seul, pas une suite : une suite rejouerait ``setUpModule`` et
        # ``tearDownModule``, qui rétablirait les vrais dialogues en plein
        # milieu de la suite — le test suivant s'est figé ainsi.
        Oublieux("test_oubli").run(resultat)
        _armer_chien_de_garde()     # le test imbriqué a désarmé le minuteur

        self.assertEqual(len(resultat.failures), 1, resultat.errors)
        self.assertIn("QMessageBox.information(Kit écrit",
                      resultat.failures[0][1])

    def test_aucun_port_midi_n_est_visible(self):
        from delugeapp.core import midiport
        from delugeapp.core.delugelink import DelugeLink

        self.assertEqual(midiport.outputs(), [])
        self.assertEqual(midiport.inputs(), [])
        self.assertIsNone(midiport.find("out"))
        self.assertFalse(DelugeLink().connect())


# --------------------------------------------------------------------------- #
# Icônes et thème
# --------------------------------------------------------------------------- #

class TestIconsAndTheme(WidgetCase):
    """Les icônes sont dessinées, pas chargées depuis des fichiers."""

    def test_toutes_les_icones_dessinent_quelque_chose(self):
        for name in icons.ICON_NAMES:
            with self.subTest(icone=name):
                image = icons.icon(name, theme.PAD_WHITE, 32).pixmap(32, 32) \
                    .toImage()
                painted = sum(1 for y in range(0, 32, 2)
                              for x in range(0, 32, 2)
                              if image.pixelColor(x, y).alpha() > 0)
                self.assertGreater(painted, 3, f"icône {name} vide")

    def test_icone_inconnue_ne_leve_pas(self):
        self.assertFalse(icons.icon("pas une icône", theme.GOLD, 16).isNull()
                         and False)

    def test_embleme(self):
        self.assertFalse(icons.app_icon(128).isNull())
        self.assertEqual(icons.pad_pixmap(theme.PAD_CYCLE, 64).width(), 64)

    def test_feuille_de_style(self):
        qss = theme.qss()
        self.assertGreater(len(qss), 5000)
        # Les sélecteurs sur lesquels les widgets s'appuient.
        for selector in ("QFrame#Card", "QFrame#Tile", 'QLabel[role="value"]',
                         "QPushButton#Primary", "QTableView", "QScrollBar"):
            with self.subTest(selecteur=selector):
                self.assertIn(selector, qss)


# --------------------------------------------------------------------------- #
# Widgets communs
# --------------------------------------------------------------------------- #

class TestCommonWidgets(WidgetCase):
    """Panneaux, tuiles, étiquettes, états vides."""

    def test_tous_s_instancient(self):
        for name, build in (
            ("SectionTitle", lambda: common.SectionTitle("Titre")),
            ("Card", lambda: common.Card("Panneau")),
            ("StatTile", lambda: common.StatTile("Libellé", "42",
                                                 theme.PAD_CYAN, "samples")),
            ("Badge", lambda: common.Badge("Neuf", theme.PAD_GREEN)),
            ("TagChip", lambda: common.TagChip("étiquette")),
            ("ElidedLabel", lambda: common.ElidedLabel("texte " * 40)),
            ("SearchBar", lambda: common.SearchBar()),
            ("StarRating", lambda: common.StarRating(3)),
            ("EmptyState", lambda: common.EmptyState("Vide", "info",
                                                     "Agir")),
            ("BusyBar", lambda: common.BusyBar()),
            ("KeyValueTable", lambda: common.KeyValueTable()),
        ):
            with self.subTest(widget=name):
                widget = self.shown(build())
                self.assertTrue(widget.isVisible())

    def test_card_recoit_son_contenu(self):
        card = self.shown(common.Card("Essai"))
        card.body().addWidget(QLabel("contenu"))
        self.assertEqual(card.body().count(), 1)
        card.set_title("Autre titre")
        # Un panneau sans titre doit pouvoir en recevoir un ensuite.
        nu = self.shown(common.Card())
        nu.set_title("Ajouté après coup")

    def test_stat_tile(self):
        tile = self.shown(common.StatTile("Presets"))
        tile.set_value(911)
        tile.set_value(None)
        tile.set_color(theme.PAD_PURPLE)
        clics = []
        tile.clicked.connect(lambda: clics.append(1))
        tile.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease, 10, 10))
        self.assertEqual(clics, [1])

    def test_etoiles(self):
        stars = self.shown(common.StarRating(0), 120, 24)
        recu = []
        stars.changed.connect(recu.append)
        stars.set_value(4)
        self.assertEqual(stars.value(), 4)
        self.assertEqual(recu, [], "set_value ne doit pas émettre")

        stars.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease,
                                       stars._size * 2 + 2, 10))
        self.assertEqual(recu[-1], 3)
        # Recliquer la même étoile remet à zéro.
        stars.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease,
                                       stars._size * 2 + 2, 10))
        self.assertEqual(recu[-1], 0)

    def test_recherche_differee(self):
        """Le signal n'est émis qu'après le délai, ou sur Entrée."""
        bar = self.shown(common.SearchBar())
        recu = []
        bar.searchChanged.connect(recu.append)
        bar.setText("kick")
        self.assertEqual(recu, [], "émission immédiate : le délai est ignoré")
        # Entrée court-circuite le délai.
        bar.returnPressed.emit()
        self.assertEqual(recu, ["kick"])

    def test_libelle_tronque(self):
        label = self.shown(common.ElidedLabel("un chemin " * 30), 120, 20)
        self.assertIn("un chemin", label.full_text())
        self.assertLess(len(label.text()), len(label.full_text()))
        self.assertEqual(label.toolTip(), label.full_text())

    def test_etat_vide(self):
        empty = self.shown(common.EmptyState("Aucune carte", "warning",
                                             "Choisir"), 400, 300)
        recu = []
        empty.actionClicked.connect(lambda: recu.append(1))
        empty._button.click()
        self.assertEqual(recu, [1])
        empty.set_message("Autre", "détail")

    def test_barre_de_progression(self):
        bar = self.shown(common.BusyBar(), 200, 10)
        bar.set_progress(5, 10)
        self.assertEqual((bar.minimum(), bar.maximum(), bar.value()),
                         (0, 10, 5))
        bar.set_progress(0, 0)
        self.assertEqual(bar.maximum(), 0, "total nul = mode indéterminé")
        bar.set_busy(False)
        self.assertEqual(bar.maximum(), 100)

    def test_tableau_cle_valeur(self):
        table = self.shown(common.KeyValueTable(), 300, 160)
        table.set_rows([("Nom", "808 Kick"), ("Durée", "0,25 s"),
                        ("Absent", None)])
        self.assertEqual(table.rowCount(), 3)
        self.assertEqual(table.item(2, 1).text(), "—")
        table.set_rows([])
        self.assertEqual(table.rowCount(), 0)

    def test_formats_lisibles(self):
        self.assertEqual(common.human_size(None), "—")
        self.assertEqual(common.human_size(0), "0 o")
        self.assertEqual(common.human_size(512), "512 o")
        self.assertEqual(common.human_size(1536), "1,5 Kio")
        self.assertEqual(common.human_size("x"), "—")
        self.assertEqual(common.human_duration(None), "—")
        self.assertEqual(common.human_duration(0), "—")
        self.assertEqual(common.human_duration(0.25), "0,25 s")
        self.assertEqual(common.human_duration(187), "3 min 07 s")


# --------------------------------------------------------------------------- #
# Modèle de tableau
# --------------------------------------------------------------------------- #

class TestRowTableModel(WidgetCase):
    """Le modèle exigé par la SPEC §6.5 pour les grandes listes."""

    L = Qt.AlignmentFlag.AlignLeft
    R = Qt.AlignmentFlag.AlignRight

    def _rows(self) -> list[dict]:
        return [
            {"nom": "petit", "taille": 512, "duree": 0.25},
            {"nom": "moyen", "taille": 1536, "duree": 9.5},
            {"nom": "grand", "taille": 1333333, "duree": 99.42},
        ]

    def _columns(self):
        return [
            ("Nom", lambda r: r["nom"], 120, self.L),
            ("Taille", lambda r: r["taille"], 80, self.R,
             common.human_size),
            ("Durée", lambda r: r["duree"], 80, self.R,
             common.human_duration),
        ]

    def test_contenu(self):
        model = common.RowTableModel(self._columns(), self._rows())
        self.assertEqual((model.rowCount(), model.columnCount()), (3, 3))
        self.assertEqual(model.data(model.index(0, 0)), "petit")
        # Le formateur agit sur l'affichage…
        self.assertEqual(model.data(model.index(0, 1)), "512 o")
        # …mais le tri reçoit la valeur brute.
        self.assertEqual(model.data(model.index(0, 1),
                                    Qt.ItemDataRole.EditRole), 512)
        self.assertEqual(model.headerData(1, Qt.Orientation.Horizontal),
                         "Taille")

    def test_tri_numerique(self):
        """Le tri doit porter sur les nombres, pas sur le texte affiché.

        Sans cela, « 99,9 Kio » se classait avant « 988,0 Kio » et
        « 9,73 s » avant « 99,42 s ».
        """
        model = common.RowTableModel(self._columns(), self._rows())
        proxy = common.sorted_proxy(model)
        view = self.shown(QTableView(), 500, 200)
        view.setModel(proxy)
        common.configure_table(view, model)

        proxy.sort(1, Qt.SortOrder.DescendingOrder)
        self.assertEqual(proxy.data(proxy.index(0, 0)), "grand")
        proxy.sort(2, Qt.SortOrder.DescendingOrder)
        self.assertEqual(proxy.data(proxy.index(0, 0)), "grand")
        proxy.sort(2, Qt.SortOrder.AscendingOrder)
        self.assertEqual(proxy.data(proxy.index(0, 0)), "petit")

    def test_role_de_tri_applique(self):
        model = common.RowTableModel(self._columns(), self._rows())
        proxy = common.sorted_proxy(model)
        self.assertEqual(proxy.sortRole(), Qt.ItemDataRole.EditRole)

    def test_filtre_sur_toutes_les_colonnes(self):
        model = common.RowTableModel(self._columns(), self._rows())
        proxy = common.sorted_proxy(model)
        proxy.setFilterFixedString("GRAND")
        self.assertEqual(proxy.rowCount(), 1)
        proxy.setFilterFixedString("")
        self.assertEqual(proxy.rowCount(), 3)

    def test_acces_aux_lignes_brutes(self):
        model = common.RowTableModel(self._columns(), self._rows())
        self.assertEqual(model.row_at(0)["nom"], "petit")
        self.assertIsNone(model.row_at(99))
        self.assertIsNone(model.row_at(-1))
        model.set_rows([])
        self.assertEqual(model.rowCount(), 0)

    def test_colonne_fautive_ne_leve_pas(self):
        """Un extracteur qui lève ne doit pas casser l'affichage."""
        def boom(_row):
            raise KeyError("colonne absente")

        model = common.RowTableModel(
            [("Fautive", boom, 80, self.L)], self._rows())
        self.assertIsNone(model.data(model.index(0, 0)))

    def test_grand_volume(self):
        """Le modèle doit encaisser le volume réel de la carte."""
        rows = [{"nom": f"n{i}", "taille": i, "duree": i / 10.0}
                for i in range(2000)]
        model = common.RowTableModel(self._columns(), rows)
        proxy = common.sorted_proxy(model)
        view = self.shown(QTableView(), 500, 200)
        view.setModel(proxy)
        common.configure_table(view, model)
        proxy.sort(1, Qt.SortOrder.DescendingOrder)
        self.assertEqual(proxy.rowCount(), 2000)
        self.assertEqual(proxy.data(proxy.index(0, 0)), "n1999")


# --------------------------------------------------------------------------- #
# Grilles de pads
# --------------------------------------------------------------------------- #

class TestPadGrid(WidgetCase):
    """Grille de pads, vignette de morceau, éditeur de motif."""

    def test_grille(self):
        grid = self.shown(PadGrid(16, 8), 400, 200)
        self.assertEqual(grid.grid_size(), (16, 8))
        grid.set_cell(3, 2, theme.PAD_RED)
        self.assertEqual(grid.cell(3, 2), theme.PAD_RED)
        # Hors bornes : ignoré, sans lever.
        grid.set_cell(99, 99, theme.PAD_RED)
        self.assertEqual(grid.cell(99, 99), "")
        grid.clear()
        self.assertEqual(grid.cell(3, 2), "")

    def test_matrice(self):
        grid = self.shown(PadGrid(4, 2), 200, 100)
        grid.set_colors([[theme.PAD_RED, theme.PAD_BLUE],
                         [theme.PAD_GREEN, ""]])
        # Les dimensions s'adaptent à la matrice reçue.
        self.assertEqual(grid.grid_size(), (2, 2))
        self.assertEqual(grid.cell(0, 0), theme.PAD_RED)
        # Données absurdes : pas d'exception.
        grid.set_colors("n'importe quoi")
        grid.set_colors([])

    def test_clic_donne_la_bonne_case(self):
        grid = self.shown(PadGrid(16, 8), 400, 200)
        recu = []
        grid.padClicked.connect(lambda x, y: recu.append((x, y)))
        for target in ((0, 0), (4, 3), (15, 7)):
            with self.subTest(case=target):
                recu.clear()
                centre = grid._cell_rect(*target).center()
                grid.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease,
                                              centre.x(), centre.y()))
                self.assertEqual(recu, [target])

    def test_clic_dans_l_intervalle_est_ignore(self):
        grid = self.shown(PadGrid(16, 8), 400, 200)
        recu = []
        grid.padClicked.connect(lambda x, y: recu.append((x, y)))
        rect = grid._cell_rect(4, 3)
        grid.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease,
                                      rect.right() + 1.2, rect.center().y()))
        self.assertNotIn((4, 3), recu)

    def test_tete_de_lecture(self):
        grid = self.shown(PadGrid(16, 4), 400, 120)
        grid.set_playhead(5)
        self.assertEqual(grid._playhead, 5)
        grid.set_playhead(None)
        self.assertIsNone(grid._playhead)

    def test_vignette_de_morceau(self):
        """La vignette d'un vrai morceau doit faire 18×8."""
        from delugeapp.core.model import Song

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "M.XML"
            path.write_bytes(
                b'<song firmwareVersion="3.0.4" previewNumPads="144" '
                b'preview="' + b"FF8800" * 144 + b'" timePerTimerTick="459" '
                b'timerTickFraction="1610612736" inputTickMagnitude="1" />')
            song = Song.load(path)
            preview = self.shown(SongPreview(), 360, 160)
            preview.set_song(song)
            self.assertEqual(preview.grid_size(), (18, 8))
            self.assertEqual(preview.cell(0, 0), "#FF8800")

    def test_vignette_morceau_illisible(self):
        preview = self.shown(SongPreview(), 360, 160)
        preview.set_song(object())      # ne doit pas lever
        self.assertEqual(preview.grid_size(), (18, 8))

    def test_editeur_de_motif(self):
        pattern = rhythm.genre_beat("techno", bars=1, seed=1)
        avant = sum(len(v) for v in pattern.tracks.values())
        sequencer = self.shown(StepSequencer(), 600, 200)
        sequencer.set_pattern(pattern)
        self.assertEqual(sequencer.tracks(), list(pattern.tracks))
        self.assertEqual(sequencer.grid_size(),
                         (pattern.steps, len(pattern.tracks)))

        recu = []
        sequencer.patternChanged.connect(recu.append)
        # Un pas vide : le clic l'ajoute.
        sequencer._toggle(2, 0)
        self.assertEqual(sum(len(v) for v in recu[-1].tracks.values()),
                         avant + 1)
        # Recliquer le retire.
        sequencer._toggle(2, 0)
        self.assertEqual(sum(len(v) for v in recu[-1].tracks.values()), avant)

    def test_editeur_sans_motif(self):
        sequencer = self.shown(StepSequencer(), 400, 150)
        sequencer.set_pattern(None)
        self.assertEqual(sequencer.tracks(), [])
        sequencer._toggle(0, 0)         # ne doit pas lever


# --------------------------------------------------------------------------- #
# Forme d'onde
# --------------------------------------------------------------------------- #

class TestWaveform(WidgetCase):
    """Affichage, sélection, zoom et marqueurs de zone."""

    def _view(self):
        view = self.shown(WaveformView(), 600, 120)
        peaks = np.zeros((1200, 2), dtype=np.float32)
        peaks[:, 0] = -0.5
        peaks[:, 1] = 0.5
        view.set_peaks(peaks, 4.0, 44100)
        return view

    def test_chargement(self):
        view = self._view()
        self.assertTrue(view.has_data())
        view.clear()
        self.assertFalse(view.has_data())

    def test_donnees_invalides(self):
        view = self.shown(WaveformView(), 400, 100)
        for bad in ("texte", None, np.zeros(10), np.zeros((4, 3))):
            with self.subTest(donnees=type(bad).__name__):
                view.set_peaks(bad, 1.0)
                self.assertFalse(view.has_data())

    def test_clic_simple_place_la_lecture(self):
        """Presser puis relâcher sans bouger doit émettre une position.

        Aucun ``mouseMoveEvent`` n'a lieu dans ce cas, donc la sélection
        reste nulle : il faut traiter le geste comme un clic.
        """
        view = self._view()
        recu = []
        view.positionClicked.connect(recu.append)
        view.mousePressEvent(_mouse(QEvent.Type.MouseButtonPress, 300.0, 60))
        view.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease,
                                      300.0, 60))
        self.assertEqual(len(recu), 1)
        self.assertAlmostEqual(recu[0], 2.0, delta=0.1)

    def test_selection_par_glisser(self):
        view = self._view()
        recu = []
        view.selectionChanged.connect(lambda a, b: recu.append((a, b)))
        view.mousePressEvent(_mouse(QEvent.Type.MouseButtonPress, 100.0, 60))
        view.mouseMoveEvent(_mouse(QEvent.Type.MouseMove, 400.0, 60))
        view.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease,
                                      400.0, 60))
        self.assertEqual(len(recu), 1)
        start, end = recu[0]
        self.assertLess(start, end)
        self.assertAlmostEqual(start, 0.667, delta=0.1)
        self.assertAlmostEqual(end, 2.667, delta=0.1)

    def test_zone(self):
        view = self._view()
        view.set_zone(1.0, 3.0)
        self.assertEqual(view.zone(), (1.0, 3.0))
        # Les bornes sont remises dans l'ordre.
        view.set_zone(3.0, 1.0)
        self.assertEqual(view.zone(), (1.0, 3.0))
        view.set_zone(None, None)
        self.assertIsNone(view.zone())

    def test_deplacement_d_un_marqueur(self):
        view = self._view()
        view.set_zone(1.0, 3.0)
        recu = []
        view.zoneChanged.connect(lambda a, b: recu.append((a, b)))
        x = view._time_to_x(1.0)
        view.mousePressEvent(_mouse(QEvent.Type.MouseButtonPress, x, 60))
        view.mouseMoveEvent(_mouse(QEvent.Type.MouseMove, x + 60, 60))
        view.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease,
                                      x + 60, 60))
        self.assertEqual(len(recu), 1)
        self.assertGreater(recu[0][0], 1.0)

    def test_zoom(self):
        view = self._view()
        view.wheelEvent(_wheel(300, 60, 240))
        low, high = view._view
        self.assertGreater(low, 0.0)
        self.assertLess(high, 1.0)
        # Un dézoom massif revient à la vue complète, sans sortir des bornes.
        view.wheelEvent(_wheel(300, 60, -4800))
        self.assertEqual(view._view, (0.0, 1.0))

    def test_defilement(self):
        view = self._view()
        view.wheelEvent(_wheel(300, 60, 480))      # zoom
        before = view._view
        view.wheelEvent(_wheel(300, 60, 120,
                               Qt.KeyboardModifier.ShiftModifier))
        self.assertNotEqual(view._view, before)
        self.assertGreaterEqual(view._view[0], 0.0)
        self.assertLessEqual(view._view[1], 1.0)

    def test_echantillon_reel(self):
        """Lecture d'un vrai fichier, de l'enveloppe à l'affichage."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.wav"
            t = np.linspace(0, 1.0, 44100, endpoint=False, dtype=np.float32)
            wav.write(path, (0.6 * np.sin(2 * np.pi * 220 * t)
                             ).astype(np.float32), 44100)
            info = wav.probe(path)
            view = self.shown(WaveformView(), 600, 120)
            view.set_peaks(wav.peaks(path, buckets=600), info.duration,
                           info.sample_rate)
            self.assertTrue(view.has_data())


# --------------------------------------------------------------------------- #
# Enveloppe, encodeur, clavier
# --------------------------------------------------------------------------- #

class TestEnvelopeEditor(WidgetCase):

    def test_valeurs(self):
        editor = self.shown(EnvelopeEditor(title="Env 1"), 320, 140)
        editor.set_adsr(5, 25, 35, 18)
        self.assertEqual(editor.adsr(), (5, 25, 35, 18))
        # Les valeurs hors bornes sont ramenées dans 0..50.
        editor.set_adsr(999, -5, 25, 25)
        self.assertEqual(editor.adsr(), (50, 0, 25, 25))
        editor.set_adsr("x", None, 10, 10)
        self.assertEqual(editor.adsr()[:2], (0, 0))

    def test_signal(self):
        editor = self.shown(EnvelopeEditor(), 320, 140)
        recu = []
        editor.changed.connect(recu.append)
        editor.set_adsr(1, 2, 3, 4, notify=True)
        self.assertEqual(recu[-1], {"attack": 1, "decay": 2, "sustain": 3,
                                    "release": 4})
        editor.set_adsr(1, 2, 3, 4)
        self.assertEqual(len(recu), 1, "sans notify, rien ne doit être émis")

    def test_poignee_de_maintien(self):
        """Tirer la poignée de maintien vers le bas doit baisser le sustain."""
        editor = self.shown(EnvelopeEditor(), 320, 140)
        editor.set_adsr(5, 20, 40, 15)
        point = editor._points()["sustain"]
        editor.mousePressEvent(_mouse(QEvent.Type.MouseButtonPress,
                                      point.x(), point.y()))
        editor.mouseMoveEvent(_mouse(QEvent.Type.MouseMove, point.x(),
                                     point.y() + 40))
        editor.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease,
                                        point.x(), point.y() + 40))
        self.assertLess(editor.adsr()[2], 40)


class TestKnob(WidgetCase):

    def test_valeur_et_bornes(self):
        knob = self.shown(Knob("Coupure", value=30), 60, 80)
        self.assertEqual(knob.value(), 30)
        knob.set_value(999)
        self.assertEqual(knob.value(), 50)
        knob.set_value(-10)
        self.assertEqual(knob.value(), 0)
        knob.set_value("x")
        self.assertEqual(knob.value(), 0)

    def test_signal(self):
        knob = self.shown(Knob("X", value=10), 60, 80)
        recu = []
        knob.valueChanged.connect(recu.append)
        knob.set_value(20)
        self.assertEqual(recu, [], "sans notify, rien n'est émis")
        knob.set_value(30, notify=True)
        self.assertEqual(recu, [30])
        # Une valeur identique ne réémet pas.
        knob.set_value(30, notify=True)
        self.assertEqual(recu, [30])

    def test_affichage_bipolaire(self):
        knob = self.shown(Knob("Pan", value=0, minimum=-25, maximum=25,
                               bipolar=True), 60, 80)
        self.assertEqual(knob.display_text(), "0")
        knob.set_value(12)
        self.assertEqual(knob.display_text(), "+12")
        knob.set_value(-12)
        self.assertEqual(knob.display_text(), "-12")

    def test_molette_et_clavier(self):
        knob = self.shown(Knob("X", value=25), 60, 80)
        knob.wheelEvent(_wheel(30, 30, 120))
        self.assertGreater(knob.value(), 25)
        before = knob.value()
        knob.wheelEvent(_wheel(30, 30, -120))
        self.assertLess(knob.value(), before)
        knob.mouseDoubleClickEvent(_mouse(QEvent.Type.MouseButtonDblClick,
                                          30, 30))
        self.assertEqual(knob.value(), 25, "double-clic = valeur neutre")


class TestPianoKeys(WidgetCase):

    def test_etendue(self):
        piano = self.shown(PianoKeys(48, 84), 440, 72)
        self.assertEqual(piano.range(), (48, 84))
        piano.set_range(36, 60)
        self.assertEqual(piano.range(), (36, 60))
        # Une étendue absurde est corrigée au minimum d'une octave.
        piano.set_range(60, 60)
        self.assertGreaterEqual(piano.range()[1] - piano.range()[0], 11)

    def test_surlignage_de_gamme(self):
        """Une gamme se surligne à toutes les octaves du clavier."""
        piano = self.shown(PianoKeys(48, 84), 440, 72)
        piano.set_highlight(theory.SCALES["majeur"])
        self.assertGreater(len(piano._highlight), 7)
        for note in piano._highlight:
            with self.subTest(note=note):
                self.assertIn(note % 12, theory.SCALES["majeur"])

    def test_surlignage_exact(self):
        """Un accord se surligne tel quel, sans report d'octave."""
        piano = self.shown(PianoKeys(48, 84), 440, 72)
        notes = theory.chord_notes(60, "maj7")
        piano.set_exact_highlight(notes)
        self.assertEqual(sorted(piano._highlight), sorted(notes))
        piano.clear_highlight()
        self.assertEqual(piano._highlight, {})
        piano.set_highlight("n'importe quoi")      # ne doit pas lever

    def test_touche_noire_prioritaire(self):
        """Cliquer un dièse doit donner la noire, pas la blanche dessous."""
        piano = self.shown(PianoKeys(48, 84), 440, 72)
        recu = []
        piano.noteOn.connect(recu.append)
        rect = piano._black_rect(61)
        self.assertIsNotNone(rect)
        piano.mousePressEvent(_mouse(QEvent.Type.MouseButtonPress,
                                     rect.center().x(), rect.center().y()))
        self.assertEqual(recu, [61])

    def test_touche_blanche(self):
        piano = self.shown(PianoKeys(48, 84), 440, 72)
        recu, relache = [], []
        piano.noteOn.connect(recu.append)
        piano.noteOff.connect(relache.append)
        rect = piano._white_rect(0)
        # Bas de la touche : hors de portée des noires.
        piano.mousePressEvent(_mouse(QEvent.Type.MouseButtonPress,
                                     rect.center().x(), rect.bottom() - 4))
        piano.mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease,
                                       rect.center().x(), rect.bottom() - 4))
        self.assertEqual(recu, [48])
        self.assertEqual(relache, [48])


# --------------------------------------------------------------------------- #
# Filtre et spectre
# --------------------------------------------------------------------------- #

class TestFilterCurve(WidgetCase):

    def test_reponse_physiquement_juste(self):
        """La courbe doit suivre la pente du filtre choisi.

        Avec une coupure vers 1,4 kHz et quatre pôles (24 dB par octave),
        10 kHz se situe 2,8 octaves plus haut, soit environ −67 dB.
        """
        curve = self.shown(FilterCurve(), 340, 140)
        curve.set_filter(30, 35, "24dB")
        self.assertEqual(curve.filter_settings(), (30, 35, "24dB"))

        db = curve._response_db(np.array([100.0, 10000.0]))
        self.assertGreater(float(db[0]), -6.0, "le grave doit passer")
        self.assertLess(float(db[1]), -40.0, "l'aigu doit être coupé")

    def test_pente_12_contre_24(self):
        """Un filtre à deux pôles coupe moins qu'un filtre à quatre."""
        curve = self.shown(FilterCurve(), 340, 140)
        freqs = np.array([8000.0])
        curve.set_filter(25, 0, "12dB")
        douce = float(curve._response_db(freqs)[0])
        curve.set_filter(25, 0, "24dB")
        raide = float(curve._response_db(freqs)[0])
        self.assertLess(raide, douce)

    def test_passe_haut(self):
        curve = self.shown(FilterCurve(), 340, 140)
        curve.set_filter(40, 0, "24dB")
        sans = float(curve._response_db(np.array([40.0]))[0])
        curve.set_hpf(20)
        avec = float(curve._response_db(np.array([40.0]))[0])
        self.assertLess(avec, sans)
        curve.set_hpf(None)

    def test_bornes(self):
        curve = self.shown(FilterCurve(), 340, 140)
        for cutoff in (0, 50, -10, 999):
            with self.subTest(cutoff=cutoff):
                curve.set_filter(cutoff, 25)
                self.assertTrue(0 <= curve.filter_settings()[0] <= 50)


class TestSpectrumView(WidgetCase):

    def test_spectre_d_un_signal(self):
        view = self.shown(SpectrumView(), 340, 140)
        t = np.linspace(0, 1, 44100, endpoint=False, dtype=np.float32)
        sine = (0.5 * np.sin(2 * np.pi * 1000 * t)).astype(np.float32)
        view.set_audio(sine, 44100)
        self.assertIsNotNone(view._db)
        self.assertGreater(view._db.size, 100)

    def test_spectre_d_un_preset_genere(self):
        view = self.shown(SpectrumView(), 340, 140)
        from delugeapp.core import render

        preset = synthgen.generate(synthgen.GenOptions(genre="acid", seed=1))
        view.set_audio(render.render_sound(preset.sound, seconds=0.5), 44100)
        self.assertIsNotNone(view._db)

    def test_donnees_incoherentes(self):
        view = self.shown(SpectrumView(), 340, 140)
        view.set_spectrum([1, 2], [1, 2, 3])
        self.assertIsNone(view._db)
        view.set_spectrum([], [])
        self.assertIsNone(view._db)
        view.set_audio("n'importe quoi")
        self.assertIsNone(view._db)
        view.clear()
        self.assertIsNone(view._db)


# --------------------------------------------------------------------------- #
# Travaux de fond
# --------------------------------------------------------------------------- #

class TestTasks(WidgetCase):
    """``ui.tasks`` : les travaux longs hors du fil de l'interface."""

    def test_worker_transmet_resultat_et_progression(self):
        from PyQt6.QtCore import QEventLoop, QTimer
        from PyQt6.QtWidgets import QMainWindow

        from delugeapp.ui import tasks

        window = self.shown(QMainWindow(), 300, 100)
        window.statusBar()
        recu: dict = {"progress": [], "result": None, "error": None}

        def travail(n, progress=None, should_stop=None):
            for i in range(n):
                if should_stop is not None and should_stop():
                    return "interrompu"
                if progress is not None:
                    progress((i + 1, n))
            return f"fini {n}"

        tasks.run_task(window, travail, 4,
                       on_result=lambda r: recu.__setitem__("result", r),
                       on_progress=lambda p: recu["progress"].append(p),
                       on_error=lambda e: recu.__setitem__("error", e),
                       title="Essai")

        loop = QEventLoop()
        QTimer.singleShot(1200, loop.quit)
        loop.exec()

        self.assertEqual(recu["result"], "fini 4")
        self.assertEqual(recu["progress"], [(1, 4), (2, 4), (3, 4), (4, 4)])
        self.assertIsNone(recu["error"])

    def test_exception_ne_remonte_pas(self):
        """Une tâche qui lève doit appeler ``on_error``, pas casser Qt."""
        from PyQt6.QtCore import QEventLoop, QTimer
        from PyQt6.QtWidgets import QMainWindow

        from delugeapp.ui import tasks

        window = self.shown(QMainWindow(), 300, 100)
        window.statusBar()
        recu: dict = {"result": None, "error": None}

        def boom():
            raise ValueError("erreur volontaire")

        tasks.run_task(window, boom,
                       on_result=lambda r: recu.__setitem__("result", r),
                       on_error=lambda e: recu.__setitem__("error", e),
                       title="Essai")

        loop = QEventLoop()
        QTimer.singleShot(1200, loop.quit)
        loop.exec()

        self.assertEqual(recu["error"], "erreur volontaire")
        self.assertIsNone(recu["result"])

    def test_un_travail_fini_lache_ses_arguments(self):
        """Un travail reçoit parfois des dizaines de mégaoctets — les pistes
        d'un morceau, lues sur le disque : fini, il ne les tient plus, même
        si l'on garde son ``Worker``, et sans attendre le ramasse-miettes.
        Sinon leurs fichiers ne peuvent pas être retirés à la fermeture."""
        import gc
        import weakref

        from PyQt6.QtWidgets import QMainWindow

        from delugeapp.ui import tasks

        class Lourd:
            pass

        window = self.shown(QMainWindow(), 300, 100)
        gc.disable()
        self.addCleanup(gc.enable)
        recu = []
        lourd, autre = Lourd(), Lourd()
        temoins = [weakref.ref(lourd), weakref.ref(autre)]
        worker = tasks.run_task(window, lambda a, b=None: "fait", lourd,
                                b=autre, on_result=recu.append,
                                title="Essai")
        del lourd, autre
        for _ in range(60):
            _pump(20)
            if recu:
                break
        self.assertEqual(recu, ["fait"])
        self.assertIsNotNone(worker)
        self.assertEqual([temoin() for temoin in temoins], [None, None])


# --------------------------------------------------------------------------- #
# Pages
# --------------------------------------------------------------------------- #

class PageCase(WidgetCase):
    """Base des tests de pages : une carte factice et un index remplis."""

    def setUp(self):
        super().setUp()
        self._tmp = tempfile.TemporaryDirectory()
        base = Path(self._tmp.name)
        self.root = base / "carte"
        for sub in ("SONGS", "SYNTHS", "KITS", "SAMPLES/DRUMS/Kick",
                    "SAMPLES/DRUMS/Snare"):
            (self.root / sub).mkdir(parents=True)

        t = np.linspace(0, 0.3, 13230, endpoint=False, dtype=np.float32)
        wav.write(self.root / "SAMPLES/DRUMS/Kick/k.wav",
                  (0.7 * np.sin(2 * np.pi * 60 * t) * np.exp(-t * 14)
                   ).astype(np.float32), 44100)
        wav.write(self.root / "SAMPLES/DRUMS/Snare/s.wav",
                  (0.4 * np.random.default_rng(2).standard_normal(8820)
                   ).astype(np.float32), 44100)
        wav.write(self.root / "SAMPLES/DRUMS/Kick/orphelin.wav",
                  (0.3 * np.sin(2 * np.pi * 90 * t)).astype(np.float32), 44100)

        preset = SynthPreset.new("BASSE")
        preset.sound.osc1.type = "sample"
        preset.sound.osc1.file_name = "SAMPLES/DRUMS/Kick/k.wav"
        preset.save(self.root / "SYNTHS" / "BASSE.XML", backup=False)
        # Un preset dont la référence est cassée, pour la page Santé.
        broken = SynthPreset.new("CASSE")
        broken.sound.osc1.type = "sample"
        broken.sound.osc1.file_name = "SAMPLES/ANCIEN/k.wav"
        broken.save(self.root / "SYNTHS" / "CASSE.XML", backup=False)

        kit = Kit.new("KIT")
        kit.add_row("KICK", "SAMPLES/DRUMS/Kick/k.wav")
        kit.add_row("SNARE", "SAMPLES/DRUMS/Snare/s.wav")
        kit.save(self.root / "KITS" / "KIT.XML", backup=False)

        (self.root / "SONGS" / "M.XML").write_bytes(
            b'<song firmwareVersion="3.0.4" timePerTimerTick="459"'
            b' timerTickFraction="1610612736" inputTickMagnitude="1"'
            b' rootNote="60" previewNumPads="144" preview="'
            + b"FF8800" * 144 + b'">'
            b'<modeNotes><modeNote>0</modeNote><modeNote>2</modeNote>'
            b'<modeNote>4</modeNote><modeNote>5</modeNote>'
            b'<modeNote>7</modeNote><modeNote>9</modeNote>'
            b'<modeNote>11</modeNote></modeNotes>'
            b'<instruments><sound presetName="BASSE" presetFolder="SYNTHS" />'
            b'</instruments>'
            b'<sessionClips><instrumentClip length="384" section="0"'
            b' instrumentPresetName="BASSE" instrumentPresetFolder="SYNTHS">'
            b'<noteRows><noteRow y="60" noteDataWithLift="0x'
            b'0000000000000018401400000000600000001840140" />'
            b'</noteRows></instrumentClip></sessionClips></song>')

        self.sd = sdcard.SDCard(self.root)
        self.lib = db.Library(base / "index.db")
        scan.scan_card(self.sd, self.lib, compute_hash=True)

        from delugeapp.config import AppContext, Settings

        settings = Settings()
        settings.sd_path = str(self.root)
        settings.autoplay = False
        settings.backup_dir = str(base / "sauvegardes")
        # Les tests d'interface s'affichent en français, la langue des textes
        # du code ; une installation neuve, elle, démarre en anglais.
        settings.language = "fr"
        self.ctx = AppContext(settings=settings, sd=self.sd, lib=self.lib,
                              player=None)

        # Isolation des réglages : plusieurs pages appellent ``ctx.save()``,
        # et ``config.save_settings`` écrit dans ``SETTINGS_PATH``. Sans ce
        # détournement, les tests remplaceraient les réglages réels de
        # l'utilisateur par des chemins temporaires.
        from delugeapp import config as config_mod

        self._config_mod = config_mod
        self._config_sauve = (config_mod.CONFIG_DIR,
                              config_mod.SETTINGS_PATH,
                              config_mod.HUB_PATH)
        config_mod.CONFIG_DIR = base / "config"
        config_mod.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        config_mod.SETTINGS_PATH = config_mod.CONFIG_DIR / "settings.json"
        # Les branchements du hub MIDI aussi : un test qui en pose un ne le
        # laisse pas au suivant.
        config_mod.HUB_PATH = config_mod.CONFIG_DIR / "hub.json"

    def tearDown(self):
        from delugeapp.ui import tasks

        # D'abord marquer le contexte fermé : un fil qui finit pendant
        # ``stop_all`` rend son résultat par un signal mis en file, délivré
        # plus bas par ``processEvents`` — après que les sous-classes ont
        # rétabli leurs dialogues. ``Page.guard`` l'ignore alors, comme il le
        # fait dans l'application après ``AppContext.close()``.
        self.ctx.closed = True
        tasks.stop_all(2000)
        # Le hub a son fil : il s'arrête avec le test.
        hub = getattr(self.ctx, "hub", None)
        if hub is not None:
            hub.close()
        (self._config_mod.CONFIG_DIR,
         self._config_mod.SETTINGS_PATH,
         self._config_mod.HUB_PATH) = self._config_sauve
        super().tearDown()
        self.lib.close()
        self._tmp.cleanup()

    def _rendre_les_pistes(self, page) -> None:
        """Après l'essai, une page qui range des pistes sur le disque — le
        morceau entier, 60 Mo par piste — les rend, et l'essai échoue s'il
        en reste : les essais qui cliquent tout lançaient ce rendu, et
        laissaient 78 Mo par passage dans le dossier temporaire."""
        if hasattr(page, "release_audio"):
            # Dans cet ordre d'inscription : rendre d'abord, vérifier après.
            self.addCleanup(self._aucune_piste_laissee, page)
            self.addCleanup(_lacher_les_pistes, page)

    def _aucune_piste_laissee(self, page) -> None:
        dossier = page._song_tracks.folder
        if dossier is not None:
            import gc
            import shutil

            restes = sorted(f.name for f in dossier.iterdir()) \
                if dossier.exists() else []
            # L'essai échoue, mais ne laisse rien : ce qui tenait encore un
            # tableau — un cycle, un espion — est ramassé d'abord.
            gc.collect()
            page._song_tracks.close()
            shutil.rmtree(dossier, ignore_errors=True)
            self.fail("pistes du morceau entier laissées dans %s : %s"
                      % (dossier, ", ".join(restes) or "un dossier vide"))

    def open(self, cls):
        """Instancie une page, l'affiche et la rafraîchit."""
        page = cls(self.ctx)
        self._rendre_les_pistes(page)
        self.shown(page, 1000, 680)
        page.refresh()
        if _APP is not None:
            _APP.processEvents()
        return page


class TestPageContract(PageCase):
    """Le contrat de la SPEC §5.5, vérifié sur les douze pages."""

    def _pages(self):
        from delugeapp.ui.pages.atelier import AtelierPage
        from delugeapp.ui.pages.dashboard import DashboardPage
        from delugeapp.ui.pages.daw import DawPage
        from delugeapp.ui.pages.generator import GeneratorPage
        from delugeapp.ui.pages.health import HealthPage
        from delugeapp.ui.pages.hub import HubPage
        from delugeapp.ui.pages.kits import KitsPage
        from delugeapp.ui.pages.samples import SamplesPage
        from delugeapp.ui.pages.settings import SettingsPage
        from delugeapp.ui.pages.songs import SongsPage
        from delugeapp.ui.pages.synths import SynthsPage
        from delugeapp.ui.pages.toolbox import ToolboxPage

        return (DashboardPage, SamplesPage, SynthsPage, KitsPage, SongsPage,
                GeneratorPage, AtelierPage, ToolboxPage, DawPage, HubPage,
                HealthPage, SettingsPage)

    def test_les_douze_pages_existent(self):
        from delugeapp.ui.mainwindow import _page_classes

        self.assertEqual(len(self._pages()), 12)
        self.assertEqual(set(self._pages()), set(_page_classes()))

    def test_contrat(self):
        """Titre, icône, signal d'état et ``refresh`` sur chaque page."""
        for cls in self._pages():
            with self.subTest(page=cls.__name__):
                self.assertTrue(cls.TITLE)
                self.assertIn(cls.ICON, icons.ICON_NAMES)
                self.assertTrue(hasattr(cls, "status"))
                self.assertTrue(callable(cls.refresh))

    def test_chaque_page_s_ouvre_et_se_rafraichit(self):
        for cls in self._pages():
            with self.subTest(page=cls.__name__):
                page = self.open(cls)
                self.assertTrue(page.isVisible())
                # Un second rafraîchissement ne doit pas lever non plus.
                page.refresh()

    def test_etat_vide_sans_carte(self):
        """Sans carte, les pages qui en ont besoin montrent l'état vide.

        La SPEC §6.1 exige que l'application démarre sans carte valide.
        """
        from delugeapp.config import AppContext, Settings

        orphan = AppContext(settings=Settings(), sd=None, lib=self.lib,
                            player=None)
        for cls in self._pages():
            with self.subTest(page=cls.__name__):
                page = cls(orphan)
                self.shown(page, 700, 500)
                page.refresh()
                shown_empty = page._stack.currentWidget() is page._empty
                self.assertEqual(shown_empty, cls.NEEDS_CARD,
                                 f"{cls.__name__} : état vide inattendu")

    def test_refresh_absorbe_les_exceptions(self):
        """Une page fautive ne doit pas laisser remonter l'exception."""
        from delugeapp.ui.pages.base import Page

        class Fautive(Page):
            TITLE = "Fautive"
            NEEDS_CARD = False

            def _refresh(self):
                raise ValueError("volontaire")

        page = Fautive(self.ctx)
        self.shown(page, 300, 200)
        messages = []
        page.status.connect(messages.append)
        page.refresh()          # ne doit pas lever
        self.assertTrue(messages)

    def test_guard_absorbe_les_exceptions(self):
        """``Page.guard`` protège les gestionnaires de signaux (SPEC §6.3)."""
        from delugeapp.ui.pages.base import Page

        page = Page(self.ctx)
        self.shown(page, 200, 100)
        messages = []
        page.status.connect(messages.append)

        def boom():
            raise RuntimeError("volontaire")

        page.guard(boom)()      # ne doit pas lever
        self.assertTrue(messages)


class TestSettingsPage(PageCase):
    """La page qui désigne la carte."""

    def _page(self):
        from delugeapp.ui.pages.settings import SettingsPage

        return self.open(SettingsPage)

    def test_validation_du_chemin(self):
        page = self._page()
        page._path_edit.setText(str(self.root))
        self.assertIn("✓", page._path_state.text())

        page._path_edit.setText(str(self.root / "nulle part"))
        self.assertIn("✗", page._path_state.text())

        # Un dossier valide qui n'est pas une carte Deluge le dit.
        page._path_edit.setText(str(Path(self._tmp.name)))
        self.assertIn("✗", page._path_state.text())
        self.assertIn("Deluge", page._path_state.text())

    def test_les_reglages_sont_enregistres(self):
        page = self._page()
        page._apply_scan_analyze(True)
        self.assertTrue(self.ctx.settings.scan_analyze)
        page._apply_volume(55)
        self.assertAlmostEqual(self.ctx.settings.preview_volume, 0.55,
                               places=2)
        page._apply_confirm(False)
        self.assertFalse(self.ctx.settings.confirm_writes)

    def test_signal_d_accent(self):
        page = self._page()
        received = []
        page.accentChanged.connect(received.append)
        page._apply_accent("#28C4E0")
        self.assertEqual(received, ["#28C4E0"])
        self.assertEqual(self.ctx.settings.theme_accent, "#28C4E0")

    def test_dossier_de_sauvegarde_est_un_chemin(self):
        """``Settings.backup_path`` est une **méthode**, pas une propriété.

        L'oublier produisait un ``TypeError`` au moment de sauvegarder.
        """
        page = self._page()
        self.assertTrue(page._backup_dir.text())
        self.assertIsInstance(self.ctx.settings.backup_path(), Path)

    def test_la_liste_des_chemins_recents_ne_se_dit_pas_vide(self):
        """Vu le 22 octobre 2026 : deux chemins récents, et la liste
        affichait « Aucun chemin récent » — le texte d'attente, montré tant
        qu'aucune ligne n'est choisie."""
        self.ctx.settings.recent_paths = []
        page = self._page()
        self.assertEqual(page._recent_box.placeholderText(),
                         "Aucun chemin récent")
        autre = Path(self._tmp.name) / "autre"
        self.ctx.settings.recent_paths = [str(self.root), str(autre)]
        page._fill_recent()
        self.assertEqual(page._recent_box.count(), 2)
        self.assertEqual(page._recent_box.currentIndex(), -1)
        self.assertEqual(page._recent_box.placeholderText(),
                         "2 chemin(s) déjà utilisé(s) — choisir…")


class TestDashboardPage(PageCase):

    def test_chiffres(self):
        from delugeapp.ui.pages.dashboard import DashboardPage

        page = self.open(DashboardPage)
        self.assertEqual(page._tiles["samples"]._value.text(), "3")
        self.assertEqual(page._tiles["synths"]._value.text(), "2")
        self.assertEqual(page._tiles["kits"]._value.text(), "1")
        self.assertEqual(page._tiles["songs"]._value.text(), "1")

    def test_score_seulement_apres_analyse(self):
        """Sur un index vide, aucun score n'est affiché.

        Les contrôles ne trouvant rien à signaler, la note montait à 98/100 :
        annoncer « carte en très bon état » sans avoir rien vérifié serait
        trompeur.
        """
        from delugeapp.ui.pages.dashboard import DashboardPage

        self.lib.clear()
        page = self.open(DashboardPage)
        self.assertEqual(page._score.text(), "—")
        self.assertIn("pas encore analys", page._verdict.text())

    def test_navigation(self):
        from delugeapp.ui.pages.dashboard import DashboardPage

        page = self.open(DashboardPage)
        received = []
        page.navigateRequested.connect(received.append)
        page._tiles["samples"].clicked.emit()
        self.assertEqual(received, ["Samples"])

    def _rapport(self, *codes):
        """Un rapport de santé factice portant les anomalies demandées."""
        from delugeapp.core import health

        issues = [health.Issue(code=code, severity="warn", title=code,
                               detail="", items=["x"] * nombre)
                  for code, nombre in codes]
        return health.HealthReport(score=80, issues=issues)

    def test_la_suggestion_suit_l_urgence_reelle(self):
        """Une seule suggestion, et la plus urgente.

        On ne propose pas de fabriquer des presets à quelqu'un dont la carte
        n'a jamais été sauvegardée : l'ordre est celui du risque, pas celui
        des fonctions.
        """
        from delugeapp.ui.pages.dashboard import DashboardPage

        page = self.open(DashboardPage)
        plein = {"samples": 1741, "synths": 911, "kits": 43, "songs": 46}

        # 1. Carte jamais lue : rien d'autre ne compte.
        vide = page._next_suggestion({}, self._rapport(("NO_BACKUP", 1)))
        self.assertIsNotNone(vide)
        self.assertEqual(vide[2], "@scan")

        # 2. Pas de sauvegarde : avant toute correction.
        cas = page._next_suggestion(
            plein, self._rapport(("NO_BACKUP", 1), ("MISSING_SAMPLE", 125)))
        self.assertEqual(cas[2], "Health#Sauvegardes")

        # 3. Sauvegarde faite : les sons manquants passent devant.
        cas = page._next_suggestion(
            plein, self._rapport(("MISSING_SAMPLE", 125),
                                 ("DUPLICATE_SAMPLE", 4)))
        self.assertEqual(cas[2], "Health#Manquants")
        self.assertIn("125", cas[0])

        # 4. Puis les doublons.
        cas = page._next_suggestion(plein,
                                    self._rapport(("DUPLICATE_SAMPLE", 4)))
        self.assertEqual(cas[2], "Health#Doublons")

        # 5. Quelques orphelins ne méritent pas qu'on dérange l'utilisateur.
        self.assertIsNone(page._next_suggestion(
            plein, self._rapport(("ORPHAN_SAMPLE", 12))))

        # 6. Tout va bien : pas de bandeau. Les portes d'entrée, au-dessus,
        # proposent déjà de créer.
        self.assertIsNone(page._next_suggestion(plein, self._rapport()))

    def test_sans_carte_aucune_suggestion(self):
        from delugeapp.ui.pages.dashboard import DashboardPage

        page = self.open(DashboardPage)
        vraie = page.ctx.sd
        page.ctx.sd = None
        try:
            self.assertIsNone(page._next_suggestion({}, None))
        finally:
            page.ctx.sd = vraie

    def test_le_bandeau_mene_ou_il_annonce(self):
        from delugeapp.ui.pages.dashboard import DashboardPage

        page = self.open(DashboardPage)
        recus = []
        page.navigateRequested.connect(recus.append)
        page._next_target = "Health#Doublons"
        page._next_button.click()
        _APP.processEvents()
        self.assertEqual(recus, ["Health#Doublons"])

    def test_une_anomalie_mene_a_l_endroit_ou_on_la_repare(self):
        """Annoncer un problème sans dire où le résoudre, c'est une étape
        de plus à deviner."""
        from delugeapp.ui.pages.dashboard import (ISSUE_DESTINATION,
                                                  DashboardPage,
                                                  _LigneAnomalie)

        page = self.open(DashboardPage)
        recus = []
        page.navigateRequested.connect(recus.append)

        lignes = page.findChildren(_LigneAnomalie)
        if not lignes:
            self.skipTest("aucune anomalie à afficher sur cet index")
        for ligne in lignes:
            self.assertTrue(ligne.cible, "une ligne sans destination")
            self.assertTrue(ligne.toolTip(), "une ligne sans explication")
        lignes[0].clicked.emit()
        _APP.processEvents()
        self.assertEqual(recus, [lignes[0].cible])

    def test_les_destinations_visent_des_onglets_qui_existent(self):
        """Une adresse « Page#Partie » qui ne tombe nulle part est muette :
        on arriverait sur la page, sur le mauvais onglet, sans rien dire."""
        from delugeapp.ui.pages.dashboard import ISSUE_DESTINATION
        from delugeapp.ui.pages.health import HealthPage
        from PyQt6.QtWidgets import QTabWidget

        page = self.open(HealthPage)
        onglets = page.findChildren(QTabWidget)
        self.assertTrue(onglets, "la page Santé n'a plus d'onglets")
        libelles = {onglets[0].tabText(i).casefold()
                    for i in range(onglets[0].count())}
        from delugeapp.core import health

        for code, adresse in ISSUE_DESTINATION.items():
            nom, _, partie = adresse.partition("#")
            self.assertEqual(nom, "Health", code)
            self.assertIn(partie.casefold(), libelles, code)
            # Et le code visé doit exister : une destination pour une
            # anomalie que le noyau n'émet plus ne sert personne.
            self.assertIn(code, health.ISSUE_CODES, code)


class TestSamplesPage(PageCase):

    def _page(self):
        from delugeapp.ui.pages.samples import SamplesPage

        return self.open(SamplesPage)

    def test_table_et_filtres(self):
        page = self._page()
        self.assertEqual(page._model.rowCount(), 3)

        page._search.setText("orphelin")
        page._reload()
        self.assertEqual(page._model.rowCount(), 1)
        page._search.setText("")
        page._reload()

        page._only_unused.setChecked(True)
        self.assertEqual(page._model.rowCount(), 1)
        page._only_unused.setChecked(False)

        page._only_missing.setChecked(True)
        self.assertEqual(page._model.rowCount(), 1)
        page._only_missing.setChecked(False)

    def test_tri_numerique(self):
        page = self._page()
        page._proxy.sort(3, Qt.SortOrder.DescendingOrder)
        first = page._proxy.data(page._proxy.index(0, 3))
        last = page._proxy.data(
            page._proxy.index(page._proxy.rowCount() - 1, 3))
        self.assertNotEqual(first, last)

    def test_apercu(self):
        page = self._page()
        page._table.selectRow(0)
        self.assertTrue(page._name.full_text())
        self.assertGreater(page._info.rowCount(), 0)

    def test_notation_et_etiquettes(self):
        page = self._page()
        page._table.selectRow(0)
        page._set_stars(4)
        page._set_favorite(True)
        page.add_tag("essai")
        rating = self.lib.get_rating("sample", page._current)
        self.assertEqual(rating["stars"], 4)
        self.assertTrue(rating["favorite"])
        self.assertIn("essai", self.lib.tags_of("sample", page._current))

        page._only_fav.setChecked(True)
        self.assertEqual(page._model.rowCount(), 1)

    def test_un_son_va_sur_un_pad_de_favori_du_deluge(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.core import favourites

        page = self._page()
        page._table.selectRow(0)
        rel = page._current
        self.assertEqual(page._deluge_fav_button.text(),
                         "Sur un pad du Deluge")
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            page._deluge_fav_button.click()
        self.assertEqual(favourites.read(self.sd, "SAMPLES"),
                         [favourites.Favourite(0, 0, 4, rel)])
        self.assertIn("banque 1, pad 1", page._deluge_fav.text())
        self.assertEqual(page._deluge_fav_button.text(),
                         "Retirer du pad du Deluge")
        self.assertTrue(self.lib.get_rating("sample", rel)["favorite"])
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            page._deluge_fav_button.click()
        self.assertEqual(favourites.read(self.sd, "SAMPLES"), [])

    def test_une_etiquette_se_pose_au_clavier_et_au_bouton(self):
        """``add_tag`` existait sans champ ni bouton pour l'appeler."""
        from PyQt6.QtCore import Qt as _Qt
        from PyQt6.QtTest import QTest

        page = self._page()
        self.assertFalse(page._tag_filter.isVisibleTo(page))
        page._table.selectRow(0)
        premier = page._current
        QTest.keyClicks(page._tag_edit, "sombre")
        QTest.keyClick(page._tag_edit, _Qt.Key.Key_Return)
        self.assertIn("sombre", self.lib.tags_of("sample", premier))
        self.assertEqual(page._tag_edit.text(), "")

        page._table.selectRow(1)
        page._tag_edit.setText("live")
        page._tag_add.click()
        self.assertIn("live", self.lib.tags_of("sample", page._current))

        # Le filtre apparaît, et ne garde que les sons de l'étiquette.
        self.assertTrue(page._tag_filter.isVisibleTo(page))
        index = page._tag_filter.findData("sombre")
        self.assertGreater(index, 0)
        page._tag_filter.setCurrentIndex(index)
        page._tag_filter.activated.emit(index)
        self.assertEqual(page._model.rowCount(), 1)
        page._clear_filters()
        self.assertEqual(page._model.rowCount(), 3)


class TestSynthsAndKits(PageCase):

    def test_preset_charge(self):
        from delugeapp.ui.pages.synths import SynthsPage

        page = self.open(SynthsPage)
        self.assertEqual(page._model.rowCount(), 2)
        page._table.selectRow(0)
        self.assertTrue(page._name.full_text())
        self.assertGreater(page._info.rowCount(), 0)
        self.assertTrue(page._description.text())

    def test_dupliquer_montre_la_copie_dans_la_liste(self):
        """« Copie créée », mais la liste ne la montrait qu'après une
        analyse complète : la copie n'entrait pas dans l'index."""
        from unittest import mock

        from PyQt6.QtWidgets import QAbstractButton, QMessageBox

        from delugeapp.ui.pages.synths import SynthsPage

        page = self.open(SynthsPage)
        avant = page._model.rowCount()
        page._table.selectRow(0)
        bouton = next(b for b in page.findChildren(QAbstractButton)
                      if _libelle(b) == "Dupliquer")
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            bouton.click()
        _APP.processEvents()
        self.assertEqual(page._model.rowCount(), avant + 1)
        copies = [r["rel"] for r in self.lib.search_presets(kind="synth")
                  if "copie" in r["rel"]]
        self.assertEqual(len(copies), 1)

    def test_ecouter_sur_le_deluge_joue_la_phrase_de_l_apercu(self):
        """Réglage « Écouter sur le Deluge » coché, machine branchée : le
        clic sur « Écouter » fait jouer à la machine la phrase de l'aperçu
        de l'ordinateur — une note après l'autre —, réglages du son compris,
        et l'ordinateur ne rend rien."""
        from PyQt6.QtWidgets import QAbstractButton

        from delugeapp.core.render import preview_notes
        from delugeapp.ui.pages import base
        from delugeapp.ui.pages.synths import SynthsPage

        class Lien:
            is_connected = True
            channel = 1

            def __init__(self):
                self.joues = []

            def play_notes(self, notes, seconds=0.6, gap=0.0, sound=None,
                           **_k):
                self.joues.append((notes, seconds, gap, sound))
                return True

        lien = Lien()
        self.ctx.link = lien
        self.addCleanup(setattr, self.ctx, "link", None)
        self.ctx.settings.midi_audition = True
        page = self.open(SynthsPage)
        rendus = []
        page.run = lambda *a, **k: rendus.append(a)
        page._table.selectRow(0)
        _APP.processEvents()
        bouton = next(b for b in page.findChildren(QAbstractButton)
                      if _libelle(b) == "Écouter")
        bouton.click()
        _APP.processEvents()
        self.assertEqual(len(lien.joues), 1)
        notes, secondes, ecart, son = lien.joues[0]
        phrase = preview_notes(page._preset.sound)
        self.assertGreater(len(phrase), 1)
        self.assertEqual(notes, [[n] for n in phrase])
        self.assertEqual((secondes, ecart),
                         (base.PHRASE_NOTE, base.PHRASE_GAP))
        self.assertIs(son, page._preset.sound)
        self.assertEqual(rendus, [], "l'ordinateur ne doit rien rendre")

    def test_preset_illisible_ne_leve_pas(self):
        from delugeapp.ui.pages.synths import SynthsPage

        page = self.open(SynthsPage)
        row = self.lib.search_presets(kind="synth")[0]
        page._load_preset("SYNTHS/INEXISTANT.XML", row)
        self.assertIn("illisible", page._description.text())

    def test_kit_et_rangees(self):
        from delugeapp.ui.pages.kits import KitsPage

        page = self.open(KitsPage)
        self.assertEqual(page._model.rowCount(), 1)
        page._table.selectRow(0)
        self.assertEqual(page._rows.rowCount(), 2)
        # Les deux rangées pointent vers des fichiers présents.
        for index in range(page._rows.rowCount()):
            self.assertEqual(page._rows.item(index, 2).text(), "oui")
        self.assertIn("jouables", page._summary.text())


class TestSongsPage(PageCase):

    def test_morceau_charge(self):
        from delugeapp.ui.pages.songs import SongsPage

        page = self.open(SongsPage)
        self.assertEqual(page._model.rowCount(), 1)
        page._table.selectRow(0)
        self.assertEqual(page._preview.grid_size(), (18, 8))
        self.assertGreater(page._stats.rowCount(), 5)
        self.assertEqual(page._clips.rowCount(), 1)
        self.assertEqual(page._instruments.rowCount(), 1)
        # Le preset « BASSE » existe bien sur la carte factice.
        self.assertEqual(page._instruments.item(0, 3).text(), "oui")

    def test_un_preset_range_ailleurs_n_est_pas_absent(self):
        """La page disait « ABSENT » pour 40 instruments sur 65 que
        « Rassembler » trouvait et copiait."""
        from delugeapp.core import songpack
        from delugeapp.ui.pages.songs import SongsPage

        (self.root / "SYNTHS" / "RANGE").mkdir()
        (self.root / "SYNTHS" / "BASSE.XML").rename(
            self.root / "SYNTHS" / "RANGE" / "BASSE.XML")
        self.sd.invalidate_cache()
        page = self.open(SongsPage)
        page._table.selectRow(0)
        self.assertEqual(page._instruments.item(0, 3).text(), "oui")
        self.assertEqual(page._instruments.item(0, 3).toolTip(),
                         "SYNTHS/RANGE/BASSE.XML")
        pack = songpack.collect(self.sd, "SONGS/M.XML")
        self.assertIn("SYNTHS/RANGE/BASSE.XML", pack.presets)

    def test_rapport_html(self):
        from delugeapp.ui.pages.songs import SongsPage

        page = self.open(SongsPage)
        page._table.selectRow(0)
        html = page._report_html()
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn("BPM", html)

    def test_export_midi_d_un_clip(self):
        from delugeapp.core import midifile
        from delugeapp.ui.pages.songs import SongsPage

        page = self.open(SongsPage)
        page._table.selectRow(0)
        clip = page._song.clips[0]
        target = Path(self._tmp.name) / "clip.mid"
        midifile.clip_to_midi(target, clip, page._song.tempo_bpm)
        self.assertTrue(target.is_file())
        self.assertGreater(target.stat().st_size, 40)


class TestEcouterUnMorceau(PageCase):
    """La page Morceaux était la seule de la bibliothèque sans écoute :
    pour entendre un clip, il fallait ouvrir le morceau dans l'atelier."""

    def setUp(self):
        super().setUp()

        class Lecteur:
            available = True
            is_playing = False

            def __init__(self):
                self.joues = []

            def set_volume(self, _v):
                pass

            def play_array(self, donnees, taux, loop=False):
                self.joues.append((donnees.shape[0], taux))

            def stop(self):
                pass

        self.lecteur = Lecteur()
        self.ctx.player = self.lecteur

    def _page(self):
        from delugeapp.ui.pages.songs import SongsPage

        page = self.open(SongsPage)
        page._table.selectRow(0)
        return page

    def _attendre(self):
        from delugeapp.ui import tasks

        for _ in range(300):
            _pump(20)
            if tasks.active_count() == 0:
                break
        _pump(20)

    def test_ecouter_le_clip_puis_le_morceau(self):
        page = self._page()
        page._clips.selectRow(0)
        page._listen_clip_button.click()
        self._attendre()
        self.assertEqual(len(self.lecteur.joues), 1)
        # La boucle entière, silence de fin compris.
        clip = page._song.clips[0]
        attendu = clip.bars * 4 * 60.0 / page._song.tempo_bpm * 44100
        trames, taux = self.lecteur.joues[0]
        self.assertEqual(taux, 44100)
        self.assertAlmostEqual(trames, attendu, delta=2)
        page._listen_song_button.click()
        self._attendre()
        self.assertEqual(len(self.lecteur.joues), 2)

    def test_un_double_clic_et_espace_ecoutent_aussi(self):
        page = self._page()
        page._clips.selectRow(0)
        page._clips.itemDoubleClicked.emit(page._clips.item(0, 0))
        self._attendre()
        page._listen()
        self._attendre()
        self.assertEqual(len(self.lecteur.joues), 2)

    def test_arreter_pendant_le_calcul_ne_joue_rien(self):
        page = self._page()
        page._listen_song_button.click()
        page._stop_button.click()
        self._attendre()
        self.assertEqual(self.lecteur.joues, [])


class TestLeMorceauJoueEnSeCalculant(PageCase):
    """Un lecteur qui reçoit le son par morceaux : le début du morceau
    joue pendant que la suite se calcule."""

    def setUp(self):
        super().setUp()

        class Lecteur:
            available = True
            is_playing = False

            def __init__(self):
                self.joues, self.flux, self.fins = [], [], 0
                self.accepte, self.allonge = True, True

            def set_volume(self, _v):
                pass

            def play_array(self, donnees, taux, loop=False):
                self.joues.append((donnees.shape[0], taux))

            def play_stream(self, donnees, taux):
                if self.accepte:
                    self.flux.append(("début", donnees.shape[0], taux))
                return self.accepte

            def extend_stream(self, donnees):
                self.flux.append(("suite", donnees.shape[0]))
                return self.allonge

            def end_stream(self):
                self.fins += 1

            def stop(self):
                pass

        self.lecteur = Lecteur()
        self.ctx.player = self.lecteur
        # Le morceau commun dure un demi-temps : quatre mesures de basse.
        from delugeapp.core import songwriter as sw
        from delugeapp.core.model import Note

        basse = sw.synth_track(SynthPreset.load(
            self.root / "SYNTHS" / "BASSE.XML"))
        spec = sw.SongSpec(
            name="LONG", bpm=120.0, tracks=[basse],
            clips=[sw.ClipSpec(track=0, length=4 * sw.BAR, section=0,
                               rows={36: [Note(pos=p, length=48,
                                               velocity=100)
                                          for p in range(0, 4 * sw.BAR,
                                                         96)]})],
            sections=[sw.SectionSpec("A", 4 * sw.BAR)])
        fait = sw.write_song(self.sd, spec, apply=True)
        self.assertTrue(fait.applied, fait.error)
        scan.scan_card(self.sd, self.lib)

    _attendre = TestEcouterUnMorceau._attendre

    def _page(self):
        from delugeapp.ui.pages.songs import SongsPage

        page = self.open(SongsPage)
        for ligne in range(page._table.model().rowCount()):
            page._table.selectRow(ligne)
            if page._current.endswith("LONG.XML"):
                break
        self.assertTrue(page._current.endswith("LONG.XML"))
        self.messages = []
        page.status.connect(self.messages.append)
        return page

    def _ecouter(self, page):
        """[Écouter le morceau], des fenêtres de quatre temps : le morceau
        d'essai en donne plusieurs."""
        from unittest import mock

        from delugeapp.core import daw

        vrai = daw.render_progressively
        song = daw.from_deluge(page.sd.abs(page._current))
        self.assertGreater(daw.song_length(song), 8.0)
        with mock.patch.object(daw, "render_progressively",
                               lambda *a, **k: vrai(*a, first=4.0, **k)):
            page._listen_song_button.click()
            self._attendre()
        return song

    def test_le_debut_joue_et_la_suite_s_y_ajoute(self):
        from delugeapp.core import daw

        page = self._page()
        song = self._ecouter(page)
        flux = self.lecteur.flux
        self.assertEqual(flux[0][0], "début")
        self.assertEqual(flux[0][1:], (round(song.seconds(4.0) * 44100),
                                       44100))
        self.assertGreater(len(flux), 2)
        self.assertTrue(all(f[0] == "suite" for f in flux[1:]))
        self.assertEqual(self.lecteur.fins, 1)
        self.assertEqual(self.lecteur.joues, [], "joué d'un coup")
        plein = daw.render_mix(song, page.sd, contained=False)
        self.assertEqual(sum(f[1] for f in flux), plein.shape[0])
        self.assertIsNone(page._render)
        self.assertEqual(self.messages[-1], "Lecture…")

    def test_sans_flux_le_morceau_joue_a_la_fin(self):
        self.lecteur.accepte = False            # winsound
        page = self._page()
        song = self._ecouter(page)
        from delugeapp.core import daw

        plein = daw.render_mix(song, page.sd, contained=False)
        self.assertEqual(self.lecteur.joues, [(plein.shape[0], 44100)])
        self.assertEqual(self.lecteur.fins, 0)

    def test_une_autre_lecture_arrete_le_calcul(self):
        self.lecteur.allonge = False            # le lecteur a été repris
        page = self._page()
        self._ecouter(page)
        self.assertEqual(self.lecteur.flux[1][0], "suite")
        self.assertEqual(len(self.lecteur.flux), 2, "le calcul a continué")
        self.assertEqual(self.lecteur.fins, 0)
        self.assertEqual(self.lecteur.joues, [])
        self.assertIsNone(page._render)


class TestGeneratorPage(PageCase):

    def _page(self):
        from delugeapp.ui.pages.generator import GeneratorPage

        return self.open(GeneratorPage)

    def test_generation_reproductible(self):
        page = self._page()
        page._pick_genre("acid")
        page._seed.setValue(42)
        page._generate()
        first = page._name.full_text()
        self.assertTrue(first)

        page._seed.setValue(42)
        page._generate()
        self.assertEqual(page._name.full_text(), first)

        page._seed.setValue(43)
        page._generate()
        self.assertNotEqual(page._name.full_text(), first)

    def test_tous_les_genres_sont_proposes(self):
        page = self._page()
        self.assertEqual(len(page._genre_buttons), len(genres.GENRES))
        self.assertEqual(page._role.count(), len(genres.ROLES))
        self.assertEqual(len(page._macros), 6)

    def test_variations(self):
        page = self._page()
        page._seed.setValue(7)
        page._generate()
        page._make_variations()
        self.assertEqual(page._variation_list.count(), 8)
        page._variation_list.setCurrentRow(2)
        page._adopt_variation()
        self.assertTrue(page._name.full_text())

    def test_construction_de_kit(self):
        page = self._page()
        page._kit_name.setText("KIT ESSAI")
        page._kit_seed.setValue(3)
        page._build_kit()
        self.assertIsNotNone(page._kit)
        self.assertGreater(page._kit_result.count(), 0)


class TestToolboxPage(PageCase):

    def _page(self):
        from delugeapp.ui.pages.toolbox import ToolboxPage

        return self.open(ToolboxPage)

    def test_theorie(self):
        page = self._page()
        self.assertEqual(page._chords.rowCount(), 7)
        self.assertEqual(page._mode_notes.text(), "0, 2, 4, 5, 7, 9, 11")

        index = [page._scale.itemData(i)
                 for i in range(page._scale.count())].index("mineur")
        page._scale.setCurrentIndex(index)
        page._show_scale()
        self.assertEqual(page._mode_notes.text(), "0, 2, 3, 5, 7, 8, 10")
        self.assertEqual(
            [page._chords.item(i, 0).text() for i in range(7)],
            ["i", "ii°", "III", "iv", "v", "VI", "VII"])

    def test_calculatrice(self):
        page = self._page()
        page._bpm.setValue(120)
        page._calc()
        # Une noire à 120 BPM fait 500 ms.
        quarter = next(
            page._delays.item(i, 1).text()
            for i in range(page._delays.rowCount())
            if page._delays.item(i, 0).text() == "1/4")
        # La virgule du français, comme partout ailleurs dans l'interface.
        self.assertEqual(quarter, "500,00")
        self.assertIn("2000 ms", page._bar_length.text())
        self.assertTrue(page._memory_result.text())

    def test_camelot(self):
        page = self._page()
        page._fill_wheel()
        self.assertIn("8B", page._wheel.item(0, 0).text())
        self.assertIn("8A", page._wheel.item(0, 1).text())


class TestHealthPage(PageCase):

    def _page(self):
        from delugeapp.ui.pages.health import HealthPage

        return self.open(HealthPage)

    def test_diagnostic(self):
        from PyQt6.QtCore import QEventLoop, QTimer

        page = self._page()
        page._run_check()
        loop = QEventLoop()
        QTimer.singleShot(6000, loop.quit)
        loop.exec()
        self.assertIsNotNone(page._report)
        self.assertGreater(page._issues.count(), 0)
        self.assertNotEqual(page._score.text(), "—")

    def test_reference_cassee_listee(self):
        page = self._page()
        self.assertEqual(page._missing.rowCount(), 1)
        self.assertEqual(page._missing.item(0, 0).text(),
                         "SAMPLES/ANCIEN/k.wav")

    def test_le_plan_est_montre_avant_application(self):
        """Rien ne bouge avant que l'utilisateur ait vu le plan (SPEC §0.2)."""
        from delugeapp.core import organize
        from delugeapp.ui.pages.health import PlanDialog

        before = {p.relative_to(self.root).as_posix()
                  for p in self.root.rglob("*") if p.is_file()}

        plan = organize.plan_archive_unused(self.sd, self.lib)
        self.assertTrue(plan)
        dialog = PlanDialog(plan, None, "Essai")
        self.shown(dialog, 600, 400)
        self.assertIn("Essai", dialog.windowTitle())

        after = {p.relative_to(self.root).as_posix()
                 for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after, "le plan a modifié la carte")

    def test_sauvegarde_et_comparaison(self):
        from PyQt6.QtCore import QEventLoop, QTimer

        page = self._page()
        page._with_samples.setChecked(False)
        page._create_backup()
        loop = QEventLoop()
        QTimer.singleShot(5000, loop.quit)
        loop.exec()
        self.assertGreater(page._backups.rowCount(), 0)

        from delugeapp.core import backup as backup_mod

        infos = backup_mod.list_backups(self.ctx.settings.backup_path())
        self.assertTrue(infos)
        diff = backup_mod.diff_backup(infos[0], self.sd)
        self.assertEqual(diff["changed"], [])


# --------------------------------------------------------------------------- #
# Fenêtre principale
# --------------------------------------------------------------------------- #

class MainWindowCase(PageCase):
    """Base des tests de la fenêtre principale.

    Deux précautions indispensables :

    * ``MainWindow`` persiste sa géométrie dans un ``QSettings`` natif — le
      registre, sous Windows. Les tests le détournent vers un fichier
      jetable, sinon ils écraseraient les réglages réels de l'utilisateur ;
    * la fenêtre ouvre des boîtes **modales** (détection de carte, « à
      propos », confirmation de fermeture). Sans les neutraliser, la suite se
      bloquerait indéfiniment sur la première.
    """

    def setUp(self):
        super().setUp()
        from PyQt6.QtCore import QSettings
        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.ui import mainwindow as mw

        self.mw = mw
        self.detected: list = []
        self.answer = QMessageBox.StandardButton.Yes

        self._store = QSettings(str(Path(self._tmp.name) / "fenetre.ini"),
                                QSettings.Format.IniFormat)
        self._orig_store = mw.MainWindow._settings_store
        mw.MainWindow._settings_store = lambda _self: self._store

        self._orig_detect = mw.sdmod.detect_sd_cards
        mw.sdmod.detect_sd_cards = lambda: list(self.detected)

        self._orig_dialogs = (QMessageBox.question, QMessageBox.information,
                              QMessageBox.about, QMessageBox.warning)
        QMessageBox.question = staticmethod(lambda *a, **k: self.answer)
        QMessageBox.information = staticmethod(lambda *a, **k: None)
        QMessageBox.about = staticmethod(lambda *a, **k: None)
        QMessageBox.warning = staticmethod(lambda *a, **k: None)

    def tearDown(self):
        from PyQt6.QtWidgets import QMessageBox

        self.mw.MainWindow._settings_store = self._orig_store
        self.mw.sdmod.detect_sd_cards = self._orig_detect
        (QMessageBox.question, QMessageBox.information,
         QMessageBox.about, QMessageBox.warning) = self._orig_dialogs
        super().tearDown()

    def window(self, ctx=None):
        """Ouvre une fenêtre et laisse passer l'amorçage différé."""
        win = self.mw.MainWindow(ctx if ctx is not None else self.ctx)
        # L'atelier d'une fenêtre qu'un essai ne ferme pas rend ses pistes.
        for page in win._pages.values():
            self._rendre_les_pistes(page)
        self.shown(win, 1200, 800)
        _pump(300)              # laisse tomber le ``_check_card`` à 150 ms
        return win


def _pump(ms: int) -> None:
    """Fait tourner la boucle Qt pendant ``ms`` millisecondes."""
    from PyQt6.QtCore import QEventLoop, QTimer

    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


class TestMainWindowAssemblage(MainWindowCase):
    """L'ossature : en-tête, barre latérale, pages, menus, raccourcis."""

    def test_titre_et_structure(self):
        from PyQt6.QtWidgets import QMenu

        from delugeapp import __version__

        win = self.window()
        self.assertIn(__version__, win.windowTitle())
        self.assertIn("Noctiluca", win.windowTitle())
        self.assertEqual(len(win._classes), 12)
        self.assertEqual(len(win._buttons), 12)
        # Qt ajoute un menu interne sans titre (le débordement) : on ne
        # garde que les menus nommés.
        titres = [m.title() for m in win.menuBar().findChildren(QMenu)
                  if m.title()]
        self.assertEqual(titres,
                         ["&Fichier", "&Édition", "&Outils", "&Langue",
                          "&Aide"])

    def test_les_pages_sont_creees_au_premier_affichage(self):
        """Douze pages construites au démarrage, ce serait douze fois trop."""
        win = self.window()
        self.assertEqual(len(win._pages), 1,
                         "une seule page doit exister au démarrage")
        for key in win._classes:
            win.go_to(key)
            _APP.processEvents()
        self.assertEqual(len(win._pages), 12)

    def test_page_inconnue_ignoree(self):
        win = self.window()
        before = win._stack.currentWidget()
        win.go_to("PageQuiNExistePas")      # ne doit pas lever
        self.assertIs(win._stack.currentWidget(), before)

    def test_le_bouton_de_la_page_courante_est_coche(self):
        win = self.window()
        win.go_to("Toolbox")
        _APP.processEvents()
        coches = [k for k, b in win._buttons.items() if b.isChecked()]
        self.assertEqual(coches, ["Toolbox"])

    def test_raccourcis_de_navigation(self):
        """``Ctrl+1`` à ``Ctrl+9``, ``Ctrl+0`` pour la santé, plus ``Espace``
        pour l'écoute ; les Réglages gardent ``Ctrl+,``. Le hub MIDI, venu
        après, a sa lettre — ``Ctrl+M`` — et ne décale personne."""
        win = self.window()
        sequences = {a.shortcut().toString() for a in win.actions()}
        for index in range(10):
            self.assertIn(f"Ctrl+{index}", sequences)
        self.assertIn("Space", sequences)
        # L'ordre du travail : l'accueil, l'atelier, puis la bibliothèque,
        # le DAW et le hub ; la santé de la carte garde le zéro.
        for touche, page in (("Ctrl+1", "Dashboard"), ("Ctrl+2", "Atelier"),
                             ("Ctrl+7", "Kits"), ("Ctrl+9", "Daw"),
                             ("Ctrl+M", "Hub"),
                             ("Ctrl+0", "Health"), ("Ctrl+,", "Settings")):
            # Ctrl+, vit dans le menu Édition, pas parmi les actions de la
            # fenêtre.
            from PyQt6.QtGui import QAction

            action = next(a for a in win.actions() + win.findChildren(QAction)
                          if a.shortcut().toString() == touche)
            action.trigger()
            _APP.processEvents()
            self.assertEqual(win._current_key(), page, touche)

    def test_raccourcis_des_menus(self):
        from PyQt6.QtWidgets import QMenu

        win = self.window()
        sequences = set()
        for menu in win.menuBar().findChildren(QMenu):
            for action in menu.actions():
                text = action.shortcut().toString()
                if text:
                    sequences.add(text)
        for wanted in ("Ctrl+O", "Ctrl+R", "Ctrl+Q", "Ctrl+F", "Ctrl+G",
                       "Ctrl+B", "F1"):
            self.assertIn(wanted, sequences, f"{wanted} manquant")

    def test_barre_laterale_se_replie(self):
        win = self.window()
        large = win._rail.width()
        self.assertEqual(large, self.mw.RAIL_WIDE)
        win.toggle_rail()
        _APP.processEvents()
        self.assertEqual(win._rail.width(), self.mw.RAIL_NARROW)
        self.assertEqual(len(win._buttons), 12, "les boutons restent")
        win.toggle_rail()
        _APP.processEvents()
        self.assertEqual(win._rail.width(), self.mw.RAIL_WIDE)

    def test_les_dialogues_d_aide_ne_plantent_pas(self):
        win = self.window()
        win._show_shortcuts()
        win._show_about()

    def test_une_action_de_menu_fautive_est_absorbee(self):
        """SPEC §6.3 : aucune exception ne doit traverser un gestionnaire."""
        win = self.window()

        def boom():
            raise RuntimeError("volontaire")

        win._safely(boom)       # ne doit pas lever
        self.assertIn("Action impossible",
                      win.statusBar().currentMessage())


class TestMainWindowCarte(MainWindowCase):
    """En-tête, détection et changement de carte."""

    def test_en_tete_avec_carte(self):
        win = self.window()
        self.assertIn(str(self.root), win._card_button.text())
        self.assertNotIn("invalide", win._card_button.text())
        self.assertIn("libres", win._space.text())

    def test_en_tete_sans_carte(self):
        from delugeapp.config import AppContext, Settings

        orphan = AppContext(settings=Settings(), sd=None, lib=self.lib,
                            player=None)
        win = self.window(orphan)
        self.assertIn("Aucune carte", win._card_button.text())
        self.assertEqual(win._space.text(), "")

    def test_en_tete_avec_chemin_invalide(self):
        from delugeapp.config import AppContext, Settings

        settings = Settings()
        settings.sd_path = str(Path(self._tmp.name) / "nulle-part")
        ctx = AppContext(settings=settings, sd=None, lib=self.lib,
                         player=None)
        win = self.window(ctx)
        self.assertIn("invalide", win._card_button.text())

    def test_demarrage_sans_carte_ouvre_les_reglages(self):
        """SPEC §6.1 : démarrer sans carte est un cas normal, pas une erreur."""
        from delugeapp.config import AppContext, Settings

        orphan = AppContext(settings=Settings(), sd=None, lib=self.lib,
                            player=None)
        self.detected = []
        win = self.window(orphan)
        self.assertEqual(type(win._stack.currentWidget()).__name__,
                         "SettingsPage")
        self.assertIn("carte SD", win.statusBar().currentMessage())

    def test_carte_detectee_et_acceptee_au_demarrage(self):
        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.config import AppContext, Settings

        orphan = AppContext(settings=Settings(), sd=None, lib=self.lib,
                            player=None)
        self.detected = [self.root]
        self.answer = QMessageBox.StandardButton.Yes
        win = self.window(orphan)
        self.assertEqual(orphan.settings.sd_path, str(self.root))
        self.assertTrue(orphan.has_card)
        self.assertIn(str(self.root), win._card_button.text())

    def test_carte_detectee_mais_refusee(self):
        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.config import AppContext, Settings

        orphan = AppContext(settings=Settings(), sd=None, lib=self.lib,
                            player=None)
        self.detected = [self.root]
        self.answer = QMessageBox.StandardButton.No
        win = self.window(orphan)
        self.assertEqual(orphan.settings.sd_path, "")
        self.assertEqual(type(win._stack.currentWidget()).__name__,
                         "SettingsPage")

    def test_changement_de_carte_rafraichit_les_pages_ouvertes(self):
        win = self.window()
        win.go_to("Samples")
        win.go_to("Synths")
        _APP.processEvents()
        ouvertes = set(win._pages)

        autre = Path(self._tmp.name) / "autre-carte"
        for sub in ("SONGS", "SYNTHS", "KITS", "SAMPLES"):
            (autre / sub).mkdir(parents=True)

        win._card_changed(str(autre))
        _APP.processEvents()

        self.assertEqual(self.ctx.settings.sd_path, str(autre))
        self.assertEqual(Path(self.ctx.sd.root), autre)
        self.assertTrue(self.ctx.has_card)
        self.assertIn(str(autre), self.ctx.settings.recent_paths)
        self.assertIn(str(autre), win._card_button.text())
        self.assertEqual(set(win._pages), ouvertes,
                         "le changement de carte ne crée pas de page")

    def test_changement_vers_un_dossier_sans_deluge(self):
        win = self.window()
        quelconque = Path(self._tmp.name) / "photos"
        quelconque.mkdir()
        win._card_changed(str(quelconque))
        _APP.processEvents()
        self.assertFalse(self.ctx.has_card)
        self.assertIn("arborescence Deluge",
                      win.statusBar().currentMessage())

    def test_aucune_ecriture_dans_les_reglages_reels(self):
        """Garde-fou : la suite de tests ne touche pas la vraie configuration.

        ``_card_changed`` appelle ``ctx.save()``. Sans l'isolation posée par
        ``PageCase``, cet appel remplacerait le ``settings.json`` de
        l'utilisateur par un chemin temporaire — ce qui est arrivé.
        """
        from delugeapp import config as config_mod

        # Sous le nouveau nom et sous l'ancien : avant son premier lancement
        # comme Noctiluca, les réglages de l'utilisateur sont encore là.
        reels = [config_mod._base_dir() / nom / "settings.json"
                 for nom in (config_mod.APP_ORG, config_mod.LEGACY_APP_ORG)]
        avant = [r.read_bytes() if r.exists() else None for r in reels]

        win = self.window()
        autre = Path(self._tmp.name) / "carte-bis"
        for sub in ("SONGS", "SYNTHS", "KITS", "SAMPLES"):
            (autre / sub).mkdir(parents=True)
        win._card_changed(str(autre))

        self.assertIn(self._tmp.name, str(config_mod.SETTINGS_PATH))
        self.assertTrue(config_mod.SETTINGS_PATH.exists(),
                        "les réglages devaient être écrits dans le bac à sable")
        apres = [r.read_bytes() if r.exists() else None for r in reels]
        self.assertEqual(avant, apres,
                         "les réglages réels de l'utilisateur ont été modifiés")

    def test_l_etat_de_fenetre_de_l_ancien_nom_est_repris(self):
        """Une fois, au changement de nom : sans cela, la fenêtre se
        rouvrait à sa taille d'origine, sur l'accueil."""
        from PyQt6.QtCore import QSettings

        from delugeapp.ui.mainwindow import adopt_window_state

        dossier = Path(self._tmp.name)
        ancien = QSettings(str(dossier / "ancien.ini"),
                           QSettings.Format.IniFormat)
        ancien.setValue("window/page", "Atelier")
        ancien.setValue("window/rail", "narrow")
        ancien.sync()
        neuf = QSettings(str(dossier / "neuf.ini"), QSettings.Format.IniFormat)
        self.assertEqual(adopt_window_state(ancien, neuf), 2)
        self.assertEqual(neuf.value("window/page"), "Atelier")
        self.assertEqual(neuf.value("window/rail"), "narrow")
        self.assertEqual(ancien.value("window/page"), "Atelier",
                         "l'ancien état n'est pas touché")
        neuf.setValue("window/page", "Settings")
        self.assertEqual(adopt_window_state(ancien, neuf), 0)
        self.assertEqual(neuf.value("window/page"), "Settings",
                         "un état déjà gardé sous le nouveau nom l'emporte")

    def test_changement_vers_un_chemin_vide_ignore(self):
        win = self.window()
        avant = self.ctx.settings.sd_path
        win._card_changed("   ")
        self.assertEqual(self.ctx.settings.sd_path, avant)


class TestMainWindowActions(MainWindowCase):
    """Recherche globale, écoute, rafraîchissement, signaux des pages."""

    def test_recherche_globale_renvoie_vers_les_echantillons(self):
        win = self.window()
        win._global_search("k.wav")
        _APP.processEvents()
        self.assertEqual(type(win._stack.currentWidget()).__name__,
                         "SamplesPage")
        self.assertEqual(win._pages["Samples"]._search.text(), "k.wav")

    def test_recherche_vide_ne_navigue_pas(self):
        win = self.window()
        win.go_to("Toolbox")
        win._global_search("")
        self.assertEqual(type(win._stack.currentWidget()).__name__,
                         "ToolboxPage")

    def test_focus_sur_la_recherche(self):
        """Le champ devient celui de la fenêtre qui recevra le clavier.

        ``hasFocus()`` exigeait en plus que la fenêtre soit active — ce que
        l'application ne décide pas quand d'autres fenêtres vivent encore :
        le test échouait de loin en loin dans la suite complète.
        """
        win = self.window()
        win._focus_search()
        _APP.processEvents()
        self.assertIs(win.focusWidget(), win._search)

    def test_ecoute_sans_lecteur_audio(self):
        """Sans sortie audio, ``Espace`` ne doit rien casser."""
        win = self.window()
        self.assertIsNone(self.ctx.player)
        win.toggle_play()       # ne doit pas lever

    def test_signal_status_d_une_page_atteint_la_barre_d_etat(self):
        win = self.window()
        page = win._pages["Dashboard"]
        page.status.emit("message de la page")
        _APP.processEvents()
        self.assertEqual(win.statusBar().currentMessage(),
                         "message de la page")

    def test_signal_settingsRequested_navigue(self):
        win = self.window()
        win._pages["Dashboard"].settingsRequested.emit()
        _APP.processEvents()
        self.assertEqual(type(win._stack.currentWidget()).__name__,
                         "SettingsPage")

    def test_signal_de_navigation_d_une_page(self):
        win = self.window()
        page = win._pages["Dashboard"]
        signal = getattr(page, "navigateRequested", None)
        if signal is None:
            self.skipTest("le tableau de bord n'expose pas ce signal")
        signal.emit("Health")
        _APP.processEvents()
        self.assertEqual(type(win._stack.currentWidget()).__name__,
                         "HealthPage")

    def test_accent_change_sans_tout_casser(self):
        win = self.window()
        # Les messages émis, pas le dernier : l'inventaire de la carte,
        # lancé à l'ouverture, peut écrire juste après (vu sur le Mac de
        # GitHub, 14 novembre 2026).
        messages = []
        win.statusBar().messageChanged.connect(messages.append)
        win._accent_changed("#2FAF6F")
        _APP.processEvents()
        self.assertTrue(any("accent" in m.lower() for m in messages),
                        messages)

    def test_refresh_all_ne_leve_pas(self):
        win = self.window()
        for key in ("Samples", "Synths", "Health"):
            win.go_to(key)
        _APP.processEvents()
        win.refresh_all()
        win.refresh_all()

    def test_une_page_fautive_n_empeche_pas_l_ouverture(self):
        """Si une page refuse de se construire, la fenêtre survit."""
        win = self.window()

        class Fautive:
            TITLE = "Fautive"

            def __init__(self, *a, **k):
                raise RuntimeError("volontaire")

        win._classes["Fautive"] = Fautive
        win.go_to("Fautive")
        _APP.processEvents()
        self.assertNotIn("Fautive", win._pages)
        self.assertIn("Fautive", win.statusBar().currentMessage())

    def test_le_tick_de_la_barre_d_etat(self):
        win = self.window()
        win._tick()             # ne doit pas lever sans lecteur audio
        self.assertFalse(win._progress.isVisible())


class TestAnalyseIncrementaleParTousLesChemins(MainWindowCase):
    """Bouton, Ctrl+R, bandeau : la même analyse, incrémentale.

    Le bouton n'était incrémental que parce que ``guard`` lui transmettait le
    booléen de ``clicked`` ; Ctrl+R et le bandeau relisaient toute la carte
    (117 s chez l'utilisateur, le 5 novembre 2026).
    """

    def _demandes(self, win):
        page = win._pages["Dashboard"]
        demandes: list[bool] = []

        def run(fn, *args, **kwargs):
            demandes.append(kwargs.get("full"))
            return None

        page.run = run
        return page, demandes

    def test_le_bouton_analyse_ce_qui_a_change(self):
        win = self.window()
        win.go_to("Dashboard")
        page, demandes = self._demandes(win)
        page._scan_button.click()
        self.assertEqual(demandes, [False])

    def test_la_fin_d_analyse_ne_demande_rien_a_qt(self):
        """``receivers()`` verrouille la liste des connexions de Qt ; un fil
        de travail qui se terminait pouvait tenir ce verrou en attendant celui
        de Python, et deux tests s'y sont figés sur les machines Windows de
        GitHub (9 novembre 2026). La fenêtre dit qu'elle écoute ; la page,
        rafraîchie par elle, ne l'est qu'une fois par analyse."""
        from unittest import mock

        from delugeapp.ui import tasks
        from delugeapp.ui.pages.dashboard import DashboardPage

        self.assertFalse(DashboardPage.scan_listened)   # page seule
        appels: list = []
        with mock.patch.object(DashboardPage, "receivers",
                               lambda *args: appels.append(args) or 0):
            win = self.window()
            win.go_to("Dashboard")
            page = win._pages["Dashboard"]
            self.assertTrue(page.scan_listened)
            for _ in range(500):
                _pump(20)
                if tasks.active_count() == 0:
                    break
            rafraichis: list = []
            vrai = page._refresh
            page._refresh = lambda: (rafraichis.append(1), vrai())[-1]
            page._scan_button.click()
            _pump(20)
            for _ in range(500):
                _pump(20)
                if tasks.active_count() == 0:
                    break
            _pump(50)
        self.assertEqual(appels, [])
        self.assertEqual(len(rafraichis), 1)

    def test_ctrl_r_analyse_ce_qui_a_change(self):
        from PyQt6.QtGui import QAction, QKeySequence

        win = self.window()
        win.go_to("Dashboard")
        page, demandes = self._demandes(win)
        actions = [a for a in win.findChildren(QAction)
                   if a.shortcut() == QKeySequence("Ctrl+R")]
        self.assertEqual(len(actions), 1)
        actions[0].trigger()
        self.assertEqual(demandes, [False])

    def test_le_bandeau_analyse_ce_qui_a_change(self):
        win = self.window()
        win.go_to("Dashboard")
        page, demandes = self._demandes(win)
        page._next_target = "@scan"
        page._next_button.click()
        self.assertEqual(demandes, [False])

    def test_tout_reanalyser_relit_toute_la_carte(self):
        from PyQt6.QtWidgets import QAbstractButton

        win = self.window()
        win.go_to("Dashboard")
        page, demandes = self._demandes(win)
        win.go_to("Settings")
        _APP.processEvents()
        boutons = [b for b in win._pages["Settings"].findChildren(
            QAbstractButton) if b.text() == "Tout réanalyser"]
        self.assertEqual(len(boutons), 1)
        boutons[0].click()
        _APP.processEvents()
        self.assertEqual(demandes, [True])
        self.assertEqual(type(win._stack.currentWidget()).__name__,
                         "DashboardPage")


class TestEcouteMuette(MainWindowCase):
    """Sans sortie audio (l'AppImage sans ``libportaudio2``), le lecteur
    « joue » en silence pour que l'interface suive. Rien ne le disait : le
    curseur avançait, on n'entendait rien, sans un mot."""

    def setUp(self):
        super().setUp()
        from delugeapp.core import audio_out

        self.audio_out = audio_out
        self.player = audio_out.Player()
        self.player._backend = "none"
        self.ctx.player = self.player
        self._probleme = audio_out._SD_PROBLEM
        self._sd = audio_out._sd

    def tearDown(self):
        self.audio_out._SD_PROBLEM, self.audio_out._sd = (self._probleme,
                                                          self._sd)
        self.player.stop()
        super().tearDown()

    def test_un_clic_sur_ecouter_dit_pourquoi_rien_ne_s_entend(self):
        from unittest import mock

        self.audio_out._sd = None
        self.audio_out._SD_PROBLEM = ("PortAudio library not found")
        win = self.window()
        win.go_to("Samples")
        page = win._pages["Samples"]
        page.focus_on("SAMPLES/DRUMS/Kick/k.wav")
        with mock.patch.object(self.audio_out.sys, "platform", "linux"):
            page._play_button.click()
            win._tick()
            self.assertEqual(self.player.silent_plays, 1)
            self.assertEqual(win._playing.text(), "● lecture muette")
            self.assertIn("libportaudio2", win._playing.toolTip())
            self.assertIn("libportaudio2", win.statusBar().currentMessage())

            # La sauvegarde passe avant : la carte en a une ici.
            miroir = Path(self._tmp.name) / "miroir"
            miroir.mkdir()
            self.ctx.settings.card_backup = str(miroir)
            win.go_to("Dashboard")
            accueil = win._pages["Dashboard"]
            accueil.refresh()
            self.assertTrue(accueil._next_card.isVisible())
            self.assertIn("muettes", accueil._next_text.text())
            accueil._next_button.click()
            self.assertIs(win._stack.currentWidget(), win._pages["Settings"])
            reglages = win._pages["Settings"]
            _pump(50)           # Qt montre la page bâtie au tour suivant
            self.assertTrue(reglages._silence_label.isVisibleTo(reglages))
            self.assertIn("libportaudio2", reglages._silence_label.text())

    def test_les_raisons(self):
        from unittest import mock

        self.audio_out._sd = None
        self.audio_out._SD_PROBLEM = "absent"
        self.assertIn("pip install sounddevice", self.player.silence_reason())
        self.audio_out._SD_PROBLEM = "PortAudio library not found"
        with mock.patch.object(self.audio_out.sys, "platform", "darwin"):
            self.assertIn("PortAudio library not found",
                          self.player.silence_reason())
        self.player._backend = "winsound"
        self.assertEqual(self.player.silence_reason(), "")


class TestFirmwareDuDeluge(MainWindowCase):
    """Outils ▸ Firmware du Deluge… : la dernière version cherchée sur
    demande, puis la carte préparée — l'ancien .bin rangé, rien de flashé."""

    def _attendre(self, condition):
        for _ in range(250):
            _pump(20)
            if condition():
                return True
        return False

    def test_preparer_la_carte_depuis_le_menu(self):
        from unittest import mock

        from PyQt6.QtGui import QAction

        from delugeapp.core import firmware
        from delugeapp.ui import firmwaredialog

        (self.root / "deluge-c1_2_1.bin").write_bytes(b"a" * 300000)
        self.sd.invalidate_cache()
        version = firmware.FirmwareRelease(
            "1.3.0", "v1.3.0", "deluge-c1_3_0.bin", "https://github.com/x",
            "https://github.com/x/v1.3.0")
        contenu = b"b" * 400000
        vus: list[str] = []

        def piloter(dialogue):
            self.assertIn("deluge-c1_2_1.bin", dialogue.state.text())
            self.assertFalse(dialogue.prepare_button.isEnabled())
            dialogue.check_button.click()
            self.assertTrue(self._attendre(
                dialogue.prepare_button.isEnabled))
            vus.append(dialogue.answer.text())
            dialogue.prepare_button.click()
            self.assertTrue(self._attendre(
                lambda: "SHIFT" in dialogue.answer.text()))
            vus.append(dialogue.answer.text())
            return 0

        win = self.window()
        action = next(a for a in win.findChildren(QAction)
                      if a.text() == "Firmware du Deluge…")
        with mock.patch.object(firmware, "latest_release",
                               return_value=version), \
                mock.patch.object(firmware, "download",
                                  return_value=contenu), \
                mock.patch.object(firmwaredialog.FirmwareDialog, "exec",
                                  piloter):
            action.trigger()
        self.assertEqual(len(vus), 2)
        self.assertIn("1.3.0", vus[0])
        self.assertIn("1.2.1", vus[0])
        self.assertEqual([p.name for p in self.sd.firmware_files()],
                         ["deluge-c1_3_0.bin"])
        self.assertEqual((self.root / "deluge-c1_3_0.bin").read_bytes(),
                         contenu)
        ranges = list((self.root / "_BACKUP").glob("firmware-*/*.bin"))
        self.assertEqual([p.name for p in ranges], ["deluge-c1_2_1.bin"])

    def test_sans_accord_rien_n_est_ecrit(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.core import firmware
        from delugeapp.ui.firmwaredialog import FirmwareDialog

        self.answer = QMessageBox.StandardButton.No
        dialogue = FirmwareDialog(self.ctx)
        dialogue.release = firmware.FirmwareRelease(
            "1.3.0", "v1.3.0", "deluge-c1_3_0.bin", "https://github.com/x", "")
        dialogue.prepare_button.setEnabled(True)
        with mock.patch.object(firmware, "download",
                               return_value=b"b" * 400000):
            dialogue.prepare_button.click()
            self.assertTrue(self._attendre(
                lambda: "Rien n'a été écrit" in dialogue.answer.text()))
        self.assertEqual(self.sd.firmware_files(), [])

    def test_une_version_deja_installee_ne_se_prepare_pas(self):
        from unittest import mock

        from delugeapp.core import firmware
        from delugeapp.ui.firmwaredialog import FirmwareDialog

        (self.root / "deluge-c1_3_0.bin").write_bytes(b"a" * 300000)
        self.sd.invalidate_cache()
        dialogue = FirmwareDialog(self.ctx)
        with mock.patch.object(firmware, "latest_release",
                               return_value=firmware.FirmwareRelease(
                                   "1.3.0", "v1.3.0", "v1.3.0.zip",
                                   "https://github.com/x", "")):
            dialogue.check_button.click()
            self.assertTrue(self._attendre(
                lambda: "déjà" in dialogue.answer.text()))
        self.assertFalse(dialogue.prepare_button.isEnabled())


class TestSignalerEtNouvelleVersion(MainWindowCase):
    """Aide ▸ Signaler un problème…, Aide ▸ Rechercher une nouvelle version."""

    def _action(self, win, libelle):
        from PyQt6.QtGui import QAction

        trouvees = [a for a in win.findChildren(QAction)
                    if a.text() == libelle]
        self.assertEqual(len(trouvees), 1, libelle)
        return trouvees[0]

    def test_le_rapport_se_relit_et_ne_montre_pas_le_dossier_personnel(self):
        from unittest import mock

        from delugeapp import config as config_mod
        from delugeapp.ui import report

        journal = Path(self._tmp.name) / "app.log"
        journal.write_text("ERREUR dans %s\\app.log\n"
                           % Path.home(), encoding="utf-8")
        vus = []

        def ouvrir(dialogue):
            vus.append(dialogue.text.toPlainText())
            with mock.patch("PyQt6.QtGui.QDesktopServices.openUrl") as web:
                dialogue.open_button.click()
            vus.append(web.call_args[0][0].toString())
            return 1

        win = self.window()
        with mock.patch.object(config_mod, "LOG_PATH", journal), \
                mock.patch.object(report.ReportDialog, "exec", ouvrir):
            self._action(win, "Signaler un problème…").trigger()
        texte, adresse = vus
        self.assertIn("Noctiluca", texte)
        self.assertIn("ERREUR dans ~", texte)
        self.assertNotIn(str(Path.home()), texte)
        self.assertTrue(adresse.startswith(
            "https://github.com/Blackminou29/noctiluca/issues/new?"))
        self.assertEqual(_APP.clipboard().text(), texte)

    @staticmethod
    def _repondre(*reponses):
        """``QMessageBox.exec`` qui clique, boîte après boîte, le bouton au
        texte donné ; garde le texte et les boutons de chaque boîte."""
        reponses = list(reponses)
        vus = []

        def exec_(box):
            vus.append((box.text() + "\n" + box.informativeText(),
                        [b.text() for b in box.buttons()]))
            texte = reponses.pop(0)
            next(b for b in box.buttons() if b.text() == texte).click()
            return 0
        return exec_, vus

    def _version(self):
        from delugeapp.core import updates

        nom = "Noctiluca-9.9.9-windows-x64-setup.exe"
        fichier = updates.Asset(nom, updates.DOWNLOADS + "v9.9.9/" + nom,
                                75 << 20, "ab" * 32)
        return updates.Release("9.9.9", "https://github.com/x", (fichier,))

    def _attendre(self, win, condition):
        for _ in range(80):
            _pump(25)
            win._tick()
            if condition():
                return True
        return False

    def test_la_recherche_dit_qu_une_version_est_disponible(self):
        """Lancée depuis ses sources, l'application ne s'installe pas
        d'elle-même : elle propose la page de la version."""
        from unittest import mock

        from delugeapp.core import updates

        win = self.window()
        exec_, vus = self._repondre("Plus tard")
        with mock.patch.object(updates, "latest_release",
                               return_value=self._version()), \
                mock.patch.object(self.mw.QMessageBox, "exec", exec_):
            self._action(win, "Rechercher une nouvelle version").trigger()
            self.assertTrue(self._attendre(win, lambda: vus))
        texte, boutons = vus[0]
        self.assertIn("9.9.9", texte)
        self.assertEqual(boutons, ["Ouvrir la page", "Plus tard"])
        self.assertTrue(self.ctx.settings.last_update_check)

    def test_la_version_se_telecharge_puis_s_installe_a_la_fermeture(self):
        from unittest import mock

        from delugeapp.core import updates

        win = self.window()
        version = self._version()
        prete = updates.Pending("windows", Path(self._tmp.name) / "setup.exe",
                                None, "9.9.9")
        exec_, vus = self._repondre("Télécharger et installer",
                                    "À la fermeture")
        with mock.patch.object(updates, "install_kind",
                               return_value="windows"), \
                mock.patch.object(updates, "prepare",
                                  return_value=prete) as preparer, \
                mock.patch.object(self.mw.QMessageBox, "exec", exec_):
            win._announce_update(version)
            self.assertTrue(self._attendre(win, lambda: len(vus) == 2))
        preparer.assert_called_once()
        self.assertEqual(preparer.call_args[0][:3],
                         (version, version.assets[0], "windows"))
        self.assertIn("75 Mo", vus[0][0])
        self.assertIn("Télécharger et installer", vus[0][1])
        self.assertIn("téléchargée et vérifiée", vus[1][0])
        self.assertIs(win.pending_update, prete)
        self.assertIn("à la fermeture", win.statusBar().currentMessage())
        # La même version annoncée de nouveau : rien à retélécharger ;
        # [Installer maintenant] ferme la fenêtre.
        exec_, vus = self._repondre("Installer maintenant")
        with mock.patch.object(updates, "prepare") as preparer, \
                mock.patch.object(self.mw.QMessageBox, "exec", exec_), \
                mock.patch.object(win, "close") as fermer:
            win._announce_update(version)
        preparer.assert_not_called()
        fermer.assert_called_once()

    def test_un_telechargement_qui_echoue_n_installe_rien(self):
        from unittest import mock

        from delugeapp.core import updates

        win = self.window()
        version = self._version()
        exec_, vus = self._repondre("Télécharger et installer",
                                    "Ouvrir la page")
        with mock.patch.object(updates, "install_kind",
                               return_value="windows"), \
                mock.patch.object(updates, "prepare", side_effect=(
                    updates.UpdateError("empreinte fausse"))), \
                mock.patch.object(self.mw.QMessageBox, "exec", exec_), \
                mock.patch("PyQt6.QtGui.QDesktopServices.openUrl") as web:
            win._announce_update(version)
            self.assertTrue(self._attendre(win, lambda: len(vus) == 2))
        self.assertIn("empreinte fausse", vus[1][0])
        self.assertIn("Rien n'a été installé", vus[1][0])
        self.assertIsNone(win.pending_update)
        self.assertEqual(web.call_args[0][0].toString(), version.url)

    def test_rien_ne_part_sans_la_case(self):
        from unittest import mock

        from delugeapp.core import updates

        with mock.patch.object(updates, "latest_release") as lecture:
            win = self.window()
            _pump(50)
            win._tick()
        self.assertFalse(self.ctx.settings.check_updates)
        lecture.assert_not_called()
        self.assertIsNone(getattr(win, "_update_timer", None))


class TestMainWindowPersistance(MainWindowCase):
    """Géométrie, page courante et barre latérale d'une session à l'autre."""

    def test_page_et_barre_laterale_restaurees(self):
        win = self.window()
        win.go_to("Toolbox")
        win.toggle_rail()
        _APP.processEvents()
        win._save_state()

        second = self.window()
        self.assertEqual(type(second._stack.currentWidget()).__name__,
                         "ToolboxPage")
        self.assertEqual(second._rail.width(), self.mw.RAIL_NARROW)

    def test_page_enregistree_inconnue_retombe_sur_le_tableau_de_bord(self):
        self._store.setValue("window/page", "PageDisparue")
        self._store.sync()
        win = self.window()
        self.assertEqual(type(win._stack.currentWidget()).__name__,
                         "DashboardPage")

    def test_geometrie_illisible_ne_bloque_pas_le_demarrage(self):
        self._store.setValue("window/geometry", "ceci n'est pas une géométrie")
        self._store.sync()
        win = self.window()          # ne doit pas lever
        self.assertTrue(win.isVisible())


class TestMainWindowFermeture(MainWindowCase):
    """La fermeture, qui est l'endroit où l'application plantait."""

    def _travail_long(self, win):
        """Lance un travail qui dure, et rend la main dès qu'il tourne."""
        from delugeapp.ui import tasks

        def interminable(progress=None, should_stop=None):
            import time

            for _ in range(400):
                if should_stop is not None and should_stop():
                    return "interrompu"
                time.sleep(0.02)
            return "fini"

        tasks.run_task(win, interminable, title="Essai")
        _pump(200)
        self.assertEqual(tasks.active_count(), 1)

    def test_fermeture_normale_arrete_tout(self):
        from delugeapp.ui import tasks

        win = self.window()
        win.close()
        _APP.processEvents()
        self.assertEqual(tasks.active_count(), 0)
        self.assertFalse(win._ticker.isActive(),
                         "le minuteur de la barre d'état doit être arrêté")

    def test_fermeture_pendant_un_travail_arrete_les_fils(self):
        """Un ``QThread`` encore vivant à la sortie fait planter le processus.

        C'est la raison d'être de ``tasks.stop_all()`` dans ``closeEvent`` :
        sans lui, fermer la fenêtre pendant une analyse tue l'application
        avec un code de sortie non nul.
        """
        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.ui import tasks

        win = self.window()
        self._travail_long(win)

        self.answer = QMessageBox.StandardButton.Yes
        win.close()
        _APP.processEvents()

        self.assertEqual(tasks.active_count(), 0,
                         "aucun fil ne doit survivre à la fermeture")
        self.assertFalse(win.isVisible())

    def test_fermeture_refusee_laisse_le_travail_tourner(self):
        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.ui import tasks

        win = self.window()
        self._travail_long(win)

        self.answer = QMessageBox.StandardButton.No
        win.close()
        _APP.processEvents()

        self.assertTrue(win.isVisible(), "la fenêtre devait rester ouverte")
        self.assertEqual(tasks.active_count(), 1)

        self.answer = QMessageBox.StandardButton.Yes
        win.close()
        _APP.processEvents()
        self.assertEqual(tasks.active_count(), 0)

    def test_stop_all_sans_travail_ne_fait_rien(self):
        from delugeapp.ui import tasks

        self.assertEqual(tasks.active_count(), 0)
        self.assertEqual(tasks.stop_all(100), 0)


class TestPreparationDeLEcoute(MainWindowCase):
    """À la première visite d'une page qui fait écouter, l'écoute se
    prépare dans un fil à part : numba et le code compilé des boucles se
    chargent (1,4 s), et la première écoute de la session ne les attend plus
    (5 novembre 2026). La préparation simulée ici dure jusqu'à ce qu'on
    l'arrête, comme une compilation après une modification du moteur."""

    def setUp(self):
        super().setUp()
        import time
        from unittest import mock

        from delugeapp.ui import tasks

        self.tasks = tasks
        sauve = dict(tasks._PREPARATION)
        tasks._PREPARATION.clear()

        def remettre():
            arret = tasks._PREPARATION.get("stop")
            fil = tasks._PREPARATION.get("thread")
            if arret is not None:
                arret.set()
            if fil is not None:
                fil.join(5)
            tasks._PREPARATION.clear()
            tasks._PREPARATION.update(sauve)

        self.addCleanup(remettre)
        self.appels = []

        def preparer(should_stop):
            self.appels.append(should_stop)
            while not should_stop():
                time.sleep(0.01)
            return False

        patch = mock.patch("delugeapp.core.dsp.prepare", preparer)
        patch.start()
        self.addCleanup(patch.stop)
        delai = mock.patch.object(tasks, "PREPARATION_DELAY_MS", 0)
        delai.start()
        self.addCleanup(delai.stop)

    def test_fermee_avant_son_depart_la_preparation_ne_part_pas(self):
        """Elle attend que la page soit installée ; la fenêtre fermée
        entre-temps, elle ne part plus — même quand sa minuterie sonne après.

        Le délai était de 300 ms : sous la charge de la suite complète, bâtir
        l'atelier les dépassait parfois avant la fermeture, et le test
        échouait sans défaut du code (deux fois, les 7 et 8 novembre)."""
        from unittest import mock

        with mock.patch.object(self.tasks, "PREPARATION_DELAY_MS", 1500):
            win = self.window()
            win.go_to("Atelier")
            _pump(50)
            win.close()
            _APP.processEvents()
            _pump(1600)                     # la minuterie sonne, fenêtre close
        self.assertEqual(self.appels, [])
        self.assertNotIn("thread", self.tasks._PREPARATION)

    def test_la_premiere_page_qui_fait_ecouter_prepare_l_ecoute(self):
        win = self.window()                # l'Accueil ne fait rien écouter
        _pump(100)
        self.assertEqual(self.appels, [])
        win.go_to("Atelier")
        _pump(150)
        self.assertEqual(len(self.appels), 1)
        win.go_to("Generator")
        win.go_to("Atelier")
        _pump(50)
        self.assertEqual(len(self.appels), 1,
                         "une seule préparation par session")
        self.assertEqual(self.tasks.active_count(), 0,
                         "rien ne compte comme un traitement en cours")
        fil = self.tasks._PREPARATION["thread"]
        self.assertTrue(fil.is_alive())
        win.close()
        _APP.processEvents()
        self.assertFalse(fil.is_alive(), "la fermeture arrête la préparation")

    def test_la_preparation_charge_aussi_le_moteur_de_mixage(self):
        """La première écoute en direct tire le moteur depuis le fil de
        l'interface : ses boucles sont chargées avant, avec celles de
        l'écoute — et seulement si celles-ci le sont."""
        from unittest import mock

        from delugeapp.core import mixer

        moteur = []
        for pretes, attendu in ((True, 1), (False, 0)):
            self.tasks._PREPARATION.clear()
            del moteur[:]
            with mock.patch("delugeapp.core.dsp.prepare",
                            lambda should_stop, p=pretes: p), \
                    mock.patch.object(mixer, "prepare",
                                      lambda should_stop=None:
                                      moteur.append(should_stop) or True):
                self.tasks.prepare_listening()
                _pump(100)
                fil = self.tasks._PREPARATION.get("thread")
                self.assertIsNotNone(fil)
                fil.join(5)
            self.assertEqual(len(moteur), attendu, pretes)
            if moteur:
                # Le même arrêt que l'écoute : la fermeture l'interrompt.
                self.assertFalse(moteur[0]())
                self.tasks._PREPARATION["stop"].set()
                self.assertTrue(moteur[0]())


# --------------------------------------------------------------------------- #
# Point d'entrée
# --------------------------------------------------------------------------- #

class TestPointDEntree(unittest.TestCase):
    """``main.py`` : arguments, journal, contexte, garde-fous."""

    def setUp(self):
        import logging

        import main as entry
        from delugeapp import i18n

        self.entry = entry
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)
        self._added: list = []
        self._log_level = logging.getLogger().level
        # ``_build_context`` prend la langue des réglages, comme au démarrage :
        # sans réglages, l'anglais d'une installation neuve. Les tests qui
        # suivent s'affichent en français.
        self.addCleanup(i18n.set_language, i18n.language())

    def tearDown(self):
        import logging

        root = logging.getLogger()
        for handler in self._added:
            root.removeHandler(handler)
            try:
                handler.close()
            except Exception:
                pass
        if self._added:
            root.setLevel(self._log_level)
        self._tmp.cleanup()

    # -- la mise à jour, à la sortie ---------------------------------------- #

    def test_une_version_prete_s_installe_une_fois_tout_ferme(self):
        """Le canal d'instance se ferme d'abord (la nouvelle version se
        croirait sinon déjà ouverte), puis l'installation se lance ; un
        lancement impossible se journalise sans rien casser."""
        import logging
        from unittest import mock

        from delugeapp.core import updates

        prete = updates.Pending("windows", self.home / "setup.exe", None,
                                "9.9.9")
        ordre = []

        class Canal:
            def close(self):
                ordre.append("canal fermé")

        instance = mock.Mock(server=Canal())
        journal = logging.getLogger("delugeapp")
        with mock.patch.object(updates, "launch",
                               side_effect=lambda p: ordre.append(p)), \
                self.assertLogs("delugeapp", level="INFO"):
            self.entry._install_update(prete, instance, journal)
        self.assertEqual(ordre, ["canal fermé", prete])
        with mock.patch.object(updates, "launch",
                               side_effect=OSError("refusé")), \
                self.assertLogs("delugeapp", level="ERROR") as vu:
            self.entry._install_update(prete, None, journal)
        self.assertIn("9.9.9", "\n".join(vu.output))

    # -- arguments ---------------------------------------------------------- #

    def test_arguments_par_defaut(self):
        args = self.entry._parse_args([])
        self.assertIsNone(args.sd)
        for flag in ("reset_db", "no_splash", "verbose", "version"):
            self.assertFalse(getattr(args, flag), flag)

    def test_tous_les_arguments(self):
        args = self.entry._parse_args(
            ["--sd", "X:/carte", "--reset-db", "--no-splash", "--verbose"])
        self.assertEqual(args.sd, "X:/carte")
        self.assertTrue(args.reset_db)
        self.assertTrue(args.no_splash)
        self.assertTrue(args.verbose)

    def test_version_sort_sans_ouvrir_de_fenetre(self):
        import io
        import sys

        from delugeapp import __version__

        flux, sys.stdout = sys.stdout, io.StringIO()
        try:
            code = self.entry.main(["--version"])
            sortie = sys.stdout.getvalue()
        finally:
            sys.stdout = flux

        self.assertEqual(code, 0)
        self.assertIn(__version__, sortie)
        self.assertIn("Noctiluca", sortie)

    # -- journal ------------------------------------------------------------ #

    def test_journal_tournant(self):
        import logging

        from delugeapp import config as config_mod

        avant = set(logging.getLogger().handlers)
        original = config_mod.ensure_config_dir
        config_mod.ensure_config_dir = lambda: self.home
        try:
            chemin = self.entry._setup_logging(verbose=True)
        finally:
            config_mod.ensure_config_dir = original
        self._added = [h for h in logging.getLogger().handlers
                       if h not in avant]

        self.assertEqual(chemin, self.home / "app.log")
        logging.getLogger("delugeapp").info("ligne de journal d'essai")
        for handler in self._added:
            handler.flush()
        self.assertIn("ligne de journal d'essai",
                      chemin.read_text(encoding="utf-8"))
        self.assertEqual(self.entry.LOG_MAX_BYTES, 1024 * 1024)
        self.assertEqual(self.entry.LOG_BACKUPS, 3)

    def test_journal_indisponible_ne_bloque_pas(self):
        """Un dossier de configuration inaccessible ne doit pas tout arrêter."""
        import logging

        from delugeapp import config as config_mod

        avant = set(logging.getLogger().handlers)

        def refuse():
            raise OSError("accès refusé (volontaire)")

        original = config_mod.ensure_config_dir
        config_mod.ensure_config_dir = refuse
        try:
            chemin = self.entry._setup_logging()
        finally:
            config_mod.ensure_config_dir = original
        self._added = [h for h in logging.getLogger().handlers
                       if h not in avant]

        self.assertIsNone(chemin)

    # -- contexte ----------------------------------------------------------- #

    def _contexte(self, argv):
        """Construit un contexte en isolant index, réglages et audio."""
        from delugeapp import config as config_mod
        from delugeapp.core import audio_out

        class FauxLecteur:
            backend = "aucun"

            def set_volume(self, _v):
                pass

            def set_device(self, _d):
                pass

            def close(self):
                pass

        sauvegarde = (config_mod.CONFIG_DIR, config_mod.DB_PATH,
                      config_mod.load_settings, audio_out.Player)
        config_mod.CONFIG_DIR = self.home
        config_mod.DB_PATH = self.home / "library.db"
        config_mod.load_settings = lambda: config_mod.Settings()
        audio_out.Player = FauxLecteur
        try:
            return self.entry._build_context(self.entry._parse_args(argv))
        finally:
            (config_mod.CONFIG_DIR, config_mod.DB_PATH,
             config_mod.load_settings, audio_out.Player) = sauvegarde

    def test_un_second_lancement_montre_la_fenetre_ouverte(self):
        """Deux fenêtres se disputeraient le Deluge branché (vu le
        22 octobre 2026 : deux programmes sur ses ports, chaque réponse
        reçue deux fois). Le second lancement appelle le premier, qui se
        montre, et s'efface."""
        import time
        import uuid

        nom = "Noctiluca-test-%s" % uuid.uuid4().hex[:8]

        class Fenetre:
            def __init__(self):
                self.gestes = []

            def showNormal(self):
                self.gestes.append("normal")

            def raise_(self):
                self.gestes.append("devant")

            def activateWindow(self):
                self.gestes.append("active")

        self.assertFalse(self.entry._already_running(nom))
        premiere = self.entry._Instance(nom)
        self.addCleanup(premiere.server.close)
        self.assertTrue(premiere.listening)
        premiere.window = Fenetre()
        self.assertTrue(self.entry._already_running(nom))
        fin = time.monotonic() + 2.0
        while not premiere.window.gestes and time.monotonic() < fin:
            _APP.processEvents()
            time.sleep(0.01)
        self.assertEqual(premiere.window.gestes,
                         ["normal", "devant", "active"])
        premiere.server.close()
        self.assertFalse(self.entry._already_running(nom))

    def test_contexte_sans_carte(self):
        ctx = self._contexte([])
        try:
            self.assertIsNone(ctx.sd)
            self.assertFalse(ctx.has_card)
            self.assertIsNotNone(ctx.lib)
            self.assertTrue((self.home / "library.db").exists())
        finally:
            ctx.close()

    def test_contexte_avec_une_carte_absente(self):
        """Un chemin qui n'existe pas ne doit pas empêcher le démarrage."""
        fantome = self.home / "carte-absente"
        ctx = self._contexte(["--sd", str(fantome)])
        try:
            self.assertEqual(ctx.settings.sd_path, str(fantome))
            self.assertFalse(ctx.has_card)
        finally:
            ctx.close()

    def test_option_sd_memorisee_dans_les_recents(self):
        carte = self.home / "carte"
        for sub in ("SONGS", "SYNTHS", "KITS", "SAMPLES"):
            (carte / sub).mkdir(parents=True)
        ctx = self._contexte(["--sd", str(carte)])
        try:
            self.assertTrue(ctx.has_card)
            self.assertIn(str(carte), ctx.settings.recent_paths)
        finally:
            ctx.close()

    def test_reset_db_vide_l_index(self):
        from delugeapp.core import db as db_mod

        lib = db_mod.Library(self.home / "library.db")
        lib.upsert_sample({"rel": "SAMPLES/x.wav", "size": 1})
        lib.commit()
        self.assertEqual(lib.stats()["samples"], 1)
        lib.close()

        ctx = self._contexte(["--reset-db"])
        try:
            self.assertEqual(ctx.lib.stats()["samples"], 0)
        finally:
            ctx.close()

    def test_sortie_audio_absente_toleree(self):
        """Sans périphérique audio, ``ctx.player`` vaut ``None``."""
        from delugeapp import config as config_mod
        from delugeapp.core import audio_out

        def refuse():
            raise RuntimeError("aucun périphérique (volontaire)")

        sauvegarde = (config_mod.CONFIG_DIR, config_mod.load_settings,
                      audio_out.Player)
        config_mod.CONFIG_DIR = self.home
        config_mod.load_settings = lambda: config_mod.Settings()
        audio_out.Player = refuse
        try:
            ctx = self.entry._build_context(self.entry._parse_args([]))
        finally:
            (config_mod.CONFIG_DIR, config_mod.load_settings,
             audio_out.Player) = sauvegarde
        try:
            self.assertIsNone(ctx.player)
        finally:
            ctx.close()

    # -- garde-fous --------------------------------------------------------- #

    def test_hook_d_exception_journalise_et_affiche(self):
        import logging
        import sys

        from PyQt6.QtWidgets import QMessageBox

        from unittest import mock

        vues: list = []
        # ``exec`` est hérité de ``QDialog`` : ``mock.patch`` rend l'héritage
        # en partant (cf. ``WidgetCase._aucun_rempart_epingle``).
        remplacement = mock.patch.object(
            QMessageBox, "exec", lambda box: vues.append(box.text()) or 0)
        remplacement.start()
        sauvegarde = sys.excepthook
        try:
            self.entry._install_excepthook()
            with self.assertLogs("delugeapp", level="CRITICAL") as journal:
                try:
                    raise ValueError("erreur volontaire")
                except ValueError:
                    sys.excepthook(*sys.exc_info())
        finally:
            sys.excepthook = sauvegarde
            remplacement.stop()

        self.assertTrue(any("non rattrapée" in ligne
                            for ligne in journal.output))
        self.assertEqual(len(vues), 1)
        self.assertIn("erreur inattendue", vues[0].lower())

    def test_la_fenetre_d_erreur_mene_au_rapport(self):
        """[Signaler ce problème…] ouvre le rapport, la trace dedans ; [OK]
        ne l'ouvre pas."""
        import sys
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.ui import report

        rapports: list[str] = []

        def cliquer(texte):
            def exec_(box):
                bouton = next(b for b in box.buttons() if texte in b.text())
                bouton.click()
                return 0
            return exec_

        sauvegarde = sys.excepthook
        boite = mock.patch.object(report.ReportDialog, "exec", lambda d: (
            rapports.append(d.text.toPlainText()) or 0))
        boite.start()
        try:
            self.entry._install_excepthook()
            for texte in ("OK", "Signaler"):
                with mock.patch.object(QMessageBox, "exec", cliquer(texte)), \
                        self.assertLogs("delugeapp", level="CRITICAL"):
                    try:
                        raise ValueError("erreur volontaire %s" % texte)
                    except ValueError:
                        sys.excepthook(*sys.exc_info())
        finally:
            sys.excepthook = sauvegarde
            boite.stop()

        self.assertEqual(len(rapports), 1)
        self.assertIn("ValueError: erreur volontaire Signaler", rapports[0])
        self.assertIn("Traceback", rapports[0])

    def test_hook_laisse_passer_ctrl_c(self):
        import sys

        sauvegarde = (sys.excepthook, sys.__excepthook__)
        appels: list = []
        try:
            self.entry._install_excepthook()
            hook = sys.excepthook
            sys.__excepthook__ = lambda *a: appels.append(a)
            hook(KeyboardInterrupt, KeyboardInterrupt(), None)
        finally:
            sys.excepthook, sys.__excepthook__ = sauvegarde

        self.assertEqual(len(appels), 1,
                         "Ctrl+C doit retomber sur le hook d'origine")

    def test_les_boutons_standard_parlent_francais(self):
        """« Yes » et « No » au milieu d'une application en français."""
        from PyQt6.QtWidgets import QMessageBox

        traducteur = self.entry._translate_qt(_APP)
        if traducteur is None:
            self.skipTest("traduction de Qt absente de cette installation")
        try:
            boite = QMessageBox()
            boite.setStandardButtons(QMessageBox.StandardButton.Yes
                                     | QMessageBox.StandardButton.No)
            texte = boite.button(QMessageBox.StandardButton.Yes).text()
            self.assertIn("Oui", texte.replace("&", ""))
            boite.deleteLater()
        finally:
            _APP.removeTranslator(traducteur)

    def test_ecran_de_demarrage(self):
        """La couverture du guide en petit, tracée à la densité de l'écran :
        sa taille **logique** est fixe, quel que soit l'agrandissement."""
        splash = self.entry._splash(_APP)
        try:
            image = splash.pixmap()
            ratio = image.devicePixelRatio()
            self.assertEqual(round(image.width() / ratio),
                             self.entry.SPLASH_SIZE[0])
            self.assertEqual(round(image.height() / ratio),
                             self.entry.SPLASH_SIZE[1])
        finally:
            splash.close()


# --------------------------------------------------------------------------- #
# Correction des défauts audio, côté interface
# --------------------------------------------------------------------------- #

class SampleFixUICase(PageCase):
    """Base des tests de correction audio : une carte avec de vrais défauts.

    Les boîtes modales sont neutralisées, ``PlanDialog`` compris : sans cela
    la suite se bloquerait sur la confirmation, qui est précisément ce que le
    code impose avant toute écriture.
    """

    def setUp(self):
        super().setUp()
        from PyQt6.QtWidgets import QDialog, QMessageBox

        from delugeapp.core import scan as scan_mod
        from delugeapp.ui.widgets.common import PlanDialog

        # Une percussion stéréo et un fichier à 32 kHz : deux des quatre
        # défauts que samplefix sait corriger.
        t = np.linspace(0, 0.3, 13230, endpoint=False, dtype=np.float32)
        stereo = np.stack([0.6 * np.sin(2 * np.pi * 70 * t),
                           0.6 * np.sin(2 * np.pi * 71 * t)], axis=1)
        wav.write(self.root / "SAMPLES/DRUMS/Kick/stereo.wav",
                  stereo.astype(np.float32), 44100)
        wav.write(self.root / "SAMPLES/DRUMS/Snare/32k.wav",
                  (0.4 * np.random.default_rng(5).standard_normal(9600)
                   ).astype(np.float32), 32000)
        scan_mod.scan_card(self.sd, self.lib, compute_hash=True, analyze=True)

        from unittest import mock

        self.reponse = QDialog.DialogCode.Accepted
        # ``exec`` est hérité de ``QDialog`` : le sauvegarder puis le
        # réaffecter épinglait sur ``PlanDialog`` le rempart de la suite (cf.
        # ``WidgetCase._aucun_rempart_epingle``). ``mock.patch`` rend
        # l'héritage.
        self._plan_exec = mock.patch.object(PlanDialog, "exec",
                                            lambda _self: self.reponse)
        self._plan_exec.start()

        self._orig_boxes = (QMessageBox.question, QMessageBox.information,
                            QMessageBox.warning)
        QMessageBox.question = staticmethod(
            lambda *a, **k: QMessageBox.StandardButton.Yes)
        QMessageBox.information = staticmethod(lambda *a, **k: None)
        QMessageBox.warning = staticmethod(lambda *a, **k: None)

    def tearDown(self):
        from PyQt6.QtWidgets import QMessageBox

        self._plan_exec.stop()
        (QMessageBox.question, QMessageBox.information,
         QMessageBox.warning) = self._orig_boxes
        super().tearDown()

    def attendre(self, ms: int = 6000) -> None:
        """Laisse tourner la boucle Qt le temps qu'un travail se termine."""
        from PyQt6.QtCore import QEventLoop, QTimer

        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()


class TestHealthPageAudioFix(SampleFixUICase):
    """La page Santé sait maintenant corriger, pas seulement signaler."""

    def _page(self):
        from delugeapp.core import health as health_mod
        from delugeapp.ui.pages.health import HealthPage

        page = self.open(HealthPage)
        report = health_mod.check_card(self.sd, self.lib)
        page._report = report
        page._fill_report(report)
        _APP.processEvents()
        return page, report

    def test_les_defauts_audio_recoivent_une_case(self):
        """Une case n'apparaît que si ``setCheckState`` a été appelé.

        Attention : en Qt 6.11, ``ItemIsUserCheckable`` fait partie des
        drapeaux par défaut d'un ``QListWidgetItem``. Tester ce drapeau
        renverrait vrai pour tous les éléments ; c'est la présence de
        ``CheckStateRole`` qui distingue.
        """
        from delugeapp.core import samplefix

        page, report = self._page()
        avec_case = set()
        for index in range(page._issues.count()):
            item = page._issues.item(index)
            if item.data(Qt.ItemDataRole.CheckStateRole) is not None:
                avec_case.add(item.data(Qt.ItemDataRole.UserRole))

        attendus = {i.code for i in report.issues
                    if i.auto_fixable or i.code in samplefix.HEALTH_CODES}
        self.assertEqual(avec_case, attendus)
        audio = {i.code for i in report.issues
                 if i.code in samplefix.HEALTH_CODES}
        self.assertTrue(audio, "la carte d'essai devait porter des défauts")
        self.assertTrue(audio <= avec_case)

    def test_le_bouton_corriger_s_active_pour_l_audio_seul(self):
        """Même sans anomalie réparable par ``organize``, le bouton sert."""
        from delugeapp.core import health as health_mod
        from delugeapp.core import samplefix
        from delugeapp.ui.pages.health import HealthPage

        page = self.open(HealthPage)
        audio_seul = health_mod.HealthReport(
            issues=[health_mod.Issue("STEREO_DRUM", "info", "Stéréo", "",
                                     ["SAMPLES/DRUMS/Kick/stereo.wav"])],
            score=98)
        page._report = audio_seul
        page._fill_report(audio_seul)
        _APP.processEvents()
        self.assertFalse(audio_seul.auto_fixable())
        self.assertIn("STEREO_DRUM", samplefix.HEALTH_CODES)
        self.assertTrue(page._fix_button.isEnabled())

    def test_la_correction_convertit_vraiment_les_fichiers(self):
        from delugeapp.core import samplefix

        page, report = self._page()
        for index in range(page._issues.count()):
            item = page._issues.item(index)
            if item.data(Qt.ItemDataRole.UserRole) in samplefix.HEALTH_CODES:
                item.setCheckState(Qt.CheckState.Checked)
        coches = page._checked_codes()
        self.assertTrue(coches)

        messages: list = []
        page.status.connect(messages.append)
        page._autofix()
        self.attendre()

        info = wav.probe(self.root / "SAMPLES/DRUMS/Kick/stereo.wav")
        self.assertEqual(info.channels, 1, messages)
        info = wav.probe(self.root / "SAMPLES/DRUMS/Snare/32k.wav")
        self.assertEqual(info.sample_rate, samplefix.DEFAULT_RATE)
        self.assertTrue(
            list((self.root / samplefix.BACKUP_ROOT).glob("samplefix-*")),
            "les originaux devaient être sauvegardés")

    def test_un_refus_de_confirmation_n_ecrit_rien(self):
        """La confirmation est la dernière barrière : elle doit tenir."""
        from PyQt6.QtWidgets import QDialog

        from delugeapp.core import samplefix

        avant = (self.root / "SAMPLES/DRUMS/Kick/stereo.wav").read_bytes()
        page, _report = self._page()
        for index in range(page._issues.count()):
            item = page._issues.item(index)
            if item.data(Qt.ItemDataRole.UserRole) in samplefix.HEALTH_CODES:
                item.setCheckState(Qt.CheckState.Checked)

        self.reponse = QDialog.DialogCode.Rejected
        messages: list = []
        page.status.connect(messages.append)
        page._autofix()
        self.attendre(1200)

        self.assertEqual(
            (self.root / "SAMPLES/DRUMS/Kick/stereo.wav").read_bytes(), avant)
        self.assertFalse((self.root / samplefix.BACKUP_ROOT).exists())
        self.assertTrue(any("annul" in m.lower() for m in messages), messages)

    def test_rien_de_coche(self):
        page, _report = self._page()
        messages: list = []
        page.status.connect(messages.append)
        page._autofix()        # ne doit pas lever
        self.attendre(400)


class TestProcessDialog(WidgetCase):
    """Le dialogue de traitement par lot n'est qu'un formulaire."""

    def _dialog(self, count: int = 3):
        from delugeapp.ui.pages.samples import ProcessDialog

        dialog = ProcessDialog(count)
        self.shown(dialog, 480, 420)
        return dialog

    def test_rien_de_coche_ne_demande_rien(self):
        actions = self._dialog().actions()
        self.assertFalse(actions["mono"])
        self.assertFalse(actions["dc"])
        self.assertIsNone(actions["normalize_db"])
        self.assertIsNone(actions["trim_db"])
        self.assertIsNone(actions["rate"])
        self.assertEqual(actions["fade_ms"], 0.0)

    def test_les_cases_pilotent_les_actions(self):
        from delugeapp.core import samplefix

        dialog = self._dialog()
        dialog._mono.setChecked(True)
        dialog._dc.setChecked(True)
        dialog._norm.setChecked(True)
        dialog._norm_db.setValue(-2.5)
        dialog._trim.setChecked(True)
        dialog._trim_db.setValue(-55.0)
        dialog._fade.setChecked(True)
        dialog._fade_ms.setValue(8.0)
        dialog._rate.setChecked(True)
        dialog._rate_box.setCurrentIndex(0)

        actions = dialog.actions()
        self.assertTrue(actions["mono"])
        self.assertTrue(actions["dc"])
        self.assertAlmostEqual(actions["normalize_db"], -2.5)
        self.assertAlmostEqual(actions["trim_db"], -55.0)
        self.assertAlmostEqual(actions["fade_ms"], 8.0)
        self.assertEqual(actions["rate"], samplefix.STANDARD_RATES[0])

    def test_le_dialogue_annonce_le_dossier_de_sauvegarde(self):
        from PyQt6.QtWidgets import QLabel

        from delugeapp.core import samplefix

        dialog = self._dialog(12)
        textes = " ".join(w.text() for w in dialog.findChildren(QLabel))
        self.assertIn("12", textes)
        self.assertIn(samplefix.BACKUP_ROOT, textes)


class TestSamplesPageProcess(SampleFixUICase):
    """Le traitement par lot depuis la page Échantillons."""

    def _page(self):
        from delugeapp.ui.pages.samples import SamplesPage

        page = self.open(SamplesPage)
        _APP.processEvents()
        return page

    def test_sans_selection_il_ne_se_passe_rien(self):
        page = self._page()
        page._table.clearSelection()
        page._process()            # ne doit pas lever
        self.assertFalse((self.root / "_BACKUP").exists())

    def test_traitement_de_la_selection(self):
        from delugeapp.ui.pages.samples import ProcessDialog

        page = self._page()
        page._table.selectAll()
        _APP.processEvents()
        self.assertTrue(page._selected_rows())

        from unittest import mock

        orig_actions = ProcessDialog.actions
        # ``exec`` est hérité : ``mock.patch`` rend l'héritage en partant.
        remplacement = mock.patch.object(ProcessDialog, "exec",
                                         lambda _self: 1)
        remplacement.start()
        ProcessDialog.actions = lambda _self: {
            "mono": False, "dc": False, "normalize_db": -6.0,
            "trim_db": None, "fade_ms": 0.0, "rate": None}
        messages: list = []
        page.status.connect(messages.append)
        try:
            page._process()
            self.attendre()
        finally:
            remplacement.stop()
            ProcessDialog.actions = orig_actions

        data, _sr = wav.read(self.root / "SAMPLES/DRUMS/Kick/k.wav")
        crete = 20.0 * np.log10(max(float(np.max(np.abs(data))), 1e-9))
        self.assertAlmostEqual(crete, -6.0, delta=0.3, msg=str(messages))
        self.assertTrue(any("corrig" in m for m in messages), messages)

    def test_annuler_un_traitement_remet_l_original(self):
        """``samplefix.restore`` n'avait pas de bouton (REPRISE §3 tritricies).

        Le bouton remet les originaux ; la version remplacée reste dans
        ``_BACKUP``, et le traitement annulé ne se propose plus.
        """
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog

        from delugeapp.core import samplefix

        cible = self.root / "SAMPLES/DRUMS/Kick/stereo.wav"
        avant = cible.read_bytes()
        result = samplefix.plan_mono(self.sd, self.lib).apply(self.sd,
                                                              self.lib)
        self.assertNotEqual(cible.read_bytes(), avant)
        traite = cible.read_bytes()

        page = self._page()
        proposes: list = []

        def choisir(_parent, _titre, _texte, libelles, *_a, **_k):
            proposes.extend(libelles)
            return libelles[0], True

        with mock.patch.object(QInputDialog, "getItem", choisir):
            page._undo_fix_button.click()
            self.attendre(3000)
        self.assertEqual(len(proposes), 1)
        self.assertEqual(cible.read_bytes(), avant)
        gardes = list((self.root / "_BACKUP").glob(
            "avant-annulation-*/SAMPLES/DRUMS/Kick/stereo.wav"))
        self.assertEqual([g.read_bytes() for g in gardes], [traite])
        self.assertEqual(samplefix.fix_backups(self.sd), [])
        self.assertTrue(Path(self.sd.abs(result.backup_dir + "-annule"))
                        .is_dir())

    def test_sans_traitement_rien_a_annuler(self):
        page = self._page()
        page._undo_fix_button.click()      # une information, rien d'écrit
        self.assertFalse((self.root / "_BACKUP").exists())

    def test_une_table_d_onde_depuis_un_son_tenu(self):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog, QMessageBox

        t = np.linspace(0, 1.5, 66150, endpoint=False, dtype=np.float32)
        wav.write(self.root / "SAMPLES/DRUMS/Kick/tenu.wav",
                  (0.5 * np.sin(2 * np.pi * 220 * t)).astype(np.float32),
                  44100)
        from delugeapp.core import scan as scan_mod

        scan_mod.scan_card(self.sd, self.lib, compute_hash=False)
        page = self._page()
        page._clear_filters()
        rang = next(i for i in range(page._model.rowCount())
                    if page._model.row_at(i)["rel"].endswith("tenu.wav"))
        page._table.selectRow(page._proxy.mapFromSource(
            page._model.index(rang, 0)).row())
        self.assertTrue(page._wavetable_button.isEnabled())
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("TENU", True)), \
                mock.patch.object(QMessageBox, "question",
                                  return_value=QMessageBox.StandardButton.Yes):
            page._wavetable_button.click()
        ecrit = self.root / "SAMPLES/WAVETABLES/TENU.wav"
        self.assertTrue(ecrit.is_file())
        self.assertIsNotNone(self.lib.get("sample",
                                          "SAMPLES/WAVETABLES/TENU.wav"))

    def test_creer_un_instrument_depuis_un_dossier(self):
        """164 multi-échantillons de la carte ne servaient à rien."""
        from unittest import mock

        from delugeapp.core import scan as scan_mod
        from delugeapp.core.model import SynthPreset
        from delugeapp.ui.pages.samples import InstrumentDialog

        dossier = self.root / "SAMPLES/MULTISAMPLES/Orgue"
        dossier.mkdir(parents=True)
        t = np.linspace(0, 0.5, 22050, endpoint=False, dtype=np.float32)
        for nom, freq in (("Orgue C4.wav", 261.63), ("Orgue G4.wav", 392.0)):
            wav.write(dossier / nom, (0.5 * np.sin(2 * np.pi * freq * t))
                      .astype(np.float32), 44100)
        scan_mod.scan_card(self.sd, self.lib, compute_hash=False)
        page = self._page()
        page._folder = "SAMPLES/MULTISAMPLES/Orgue"

        def creer(dialogue):
            self.assertEqual(dialogue._table.rowCount(), 2)
            dialogue._create.click()
            return 1

        with mock.patch.object(InstrumentDialog, "exec", creer):
            page._instrument_button.click()
            self.attendre(4000)
        ecrit = self.root / "SYNTHS/Multi/Orgue.XML"
        self.assertTrue(ecrit.is_file())
        self.assertEqual([r.transpose for r in SynthPreset.load(ecrit)
                          .sound.osc1.ranges], [0, -7])
        self.assertIsNotNone(self.lib.get("synth", "SYNTHS/Multi/Orgue.XML"))

    def test_la_page_annonce_que_la_carte_a_change(self):
        """``cardModified`` existe, et le mainwindow le branche par son nom."""
        from delugeapp.ui.pages.samples import SamplesPage

        self.assertTrue(hasattr(SamplesPage, "cardModified"))
        page = self._page()
        vus: list = []
        page.cardModified.connect(lambda: vus.append(1))
        page.cardModified.emit()
        self.assertEqual(len(vus), 1)


class TestPlanDialogAvertissements(WidgetCase):
    """``PlanDialog`` doit dire ce que le plan va changer."""

    def test_un_plan_qui_change_des_longueurs_est_signale(self):
        from PyQt6.QtWidgets import QLabel

        from delugeapp.core import samplefix
        from delugeapp.ui.widgets.common import PlanDialog

        plan = samplefix.FixPlan(title="Essai")
        plan.edits.append(samplefix.Edit(rel="SAMPLES/a.wav",
                                         actions={"rate": 44100},
                                         before={"sr": 32000}))
        plan.skipped.append(samplefix.Edit(rel="SAMPLES/b.wav",
                                           actions={"rate": 44100},
                                           skipped="cité par un morceau"))
        self.assertTrue(plan.changes_length)

        dialog = PlanDialog(plan, None, "Essai")
        self.shown(dialog, 700, 500)
        textes = " ".join(w.text() for w in dialog.findChildren(QLabel))
        self.assertIn("longueurs", textes)
        self.assertIn("écarté", textes)

    def test_un_plan_sans_changement_de_longueur_n_avertit_pas(self):
        from PyQt6.QtWidgets import QLabel

        from delugeapp.core import samplefix
        from delugeapp.ui.widgets.common import PlanDialog

        plan = samplefix.FixPlan(title="Essai")
        plan.edits.append(samplefix.Edit(rel="SAMPLES/a.wav",
                                         actions={"mono": True},
                                         before={"channels": 2}))
        dialog = PlanDialog(plan, None, "Essai")
        self.shown(dialog, 700, 500)
        textes = " ".join(w.text() for w in dialog.findChildren(QLabel))
        self.assertNotIn("longueurs", textes)


# --------------------------------------------------------------------------- #
# Découpage d'une boucle en kit, côté interface
# --------------------------------------------------------------------------- #

class TestWaveformMarkers(WidgetCase):
    """Les marqueurs multiples ajoutés à ``WaveformView``."""

    def _view(self):
        view = WaveformView()
        peaks = np.stack([-np.abs(np.sin(np.linspace(0, 20, 400))),
                          np.abs(np.sin(np.linspace(0, 20, 400)))],
                         axis=1).astype(np.float32)
        self.shown(view, 600, 120)
        view.set_peaks(peaks, 4.0, 44100)
        return view

    def test_les_marqueurs_sont_tries_et_bornes(self):
        view = self._view()
        view.set_markers([2.0, 0.0, -1.0, 1.0])
        self.assertEqual(view.markers(), [0.0, 0.0, 1.0, 2.0])

    def test_marqueurs_illisibles(self):
        view = self._view()
        view.set_markers(["x", None])      # ne doit pas lever
        self.assertEqual(view.markers(), [])

    def test_marker_at_rend_la_tranche_visee(self):
        view = self._view()
        view.set_markers([0.0, 1.0, 2.0, 3.0])
        self.assertEqual(view.marker_at(2), 0)
        self.assertEqual(view.marker_at(view.width() - 2), 3)
        view.set_markers([])
        self.assertEqual(view.marker_at(10), -1)

    def test_clear_oublie_les_marqueurs(self):
        view = self._view()
        view.set_markers([0.0, 1.0], active=1)
        view.clear()
        self.assertEqual(view.markers(), [])

    def test_le_trace_avec_marqueurs_ne_leve_pas(self):
        view = self._view()
        view.set_markers([0.0, 0.5, 1.0, 2.5], active=2)
        _APP.processEvents()
        image = view.grab().toImage()
        self.assertFalse(image.isNull())


class SliceUICase(PageCase):
    """Base des tests de découpage : une boucle rythmique dans la carte."""

    def setUp(self):
        super().setUp()
        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.core import scan as scan_mod

        sr = 44100
        frames = 88200                      # 2 s, soit 4 temps à 120 BPM
        signal = np.zeros(frames, dtype=np.float32)
        pas = sr // 8
        for index in range(8):
            debut = index * pas
            duree = min(pas // 2, frames - debut)
            t = np.arange(duree, dtype=np.float32) / sr
            signal[debut:debut + duree] = (
                (0.9 if index % 2 == 0 else 0.4)
                * np.sin(2 * np.pi * 180 * t) * np.exp(-t * 40)
            ).astype(np.float32)
        self.boucle = "SAMPLES/DRUMS/Kick/boucle.wav"
        wav.write(self.root / self.boucle, signal, sr)
        scan_mod.scan_card(self.sd, self.lib, compute_hash=True, analyze=True)

        self.reponse = QMessageBox.StandardButton.Yes
        self._boxes = (QMessageBox.question, QMessageBox.information,
                       QMessageBox.warning)
        QMessageBox.question = staticmethod(lambda *a, **k: self.reponse)
        QMessageBox.information = staticmethod(lambda *a, **k: None)
        QMessageBox.warning = staticmethod(lambda *a, **k: None)

    def tearDown(self):
        from PyQt6.QtWidgets import QMessageBox

        (QMessageBox.question, QMessageBox.information,
         QMessageBox.warning) = self._boxes
        super().tearDown()

    def dialog(self, rel: str = ""):
        from delugeapp.ui.pages.samples import SliceDialog

        dlg = SliceDialog(self.ctx, rel or self.boucle)
        self.shown(dlg, 900, 620)
        _APP.processEvents()
        return dlg


class TestSliceDialog(SliceUICase):
    """Le dialogue de découpage."""

    def test_le_dialogue_decoupe_des_l_ouverture(self):
        dlg = self.dialog()
        self.assertTrue(dlg.sliceset)
        self.assertEqual(dlg._list.rowCount(), len(dlg.sliceset))
        self.assertEqual(len(dlg._wave.markers()), len(dlg.sliceset))
        self.assertIn("tranches", dlg._summary.text())
        self.assertTrue(dlg._write.isEnabled())

    def test_changer_de_mode_recalcule(self):
        dlg = self.dialog()
        dlg._mode.setCurrentIndex(1)            # divisions égales
        _APP.processEvents()
        longueurs = {s.frames for s in dlg.sliceset.slices}
        self.assertLessEqual(len(longueurs), 2)
        self.assertFalse(dlg._sens.isEnabled(),
                         "la sensibilité ne concerne que les attaques")
        self.assertFalse(dlg._quant.isEnabled())

        dlg._mode.setCurrentIndex(0)            # attaques
        _APP.processEvents()
        self.assertTrue(dlg._sens.isEnabled())

    def test_le_nombre_de_tranches_se_regle(self):
        dlg = self.dialog()
        dlg._mode.setCurrentIndex(1)
        dlg._count.setValue(4)
        _APP.processEvents()
        self.assertEqual(len(dlg.sliceset), 4)
        self.assertEqual(dlg._list.rowCount(), 4)

    def test_selectionner_une_ligne_met_le_marqueur_en_valeur(self):
        dlg = self.dialog()
        dlg._mode.setCurrentIndex(1)
        dlg._count.setValue(8)
        _APP.processEvents()
        dlg._list.selectRow(3)
        _APP.processEvents()
        self.assertEqual(dlg._wave._marker_active, 3)

    def test_un_clic_sur_l_onde_choisit_la_tranche(self):
        dlg = self.dialog()
        dlg._mode.setCurrentIndex(1)
        dlg._count.setValue(8)
        _APP.processEvents()
        cible = dlg.sliceset.slices[5]
        dlg._on_wave_clicked(cible.start / dlg.sliceset.sr + 0.001)
        _APP.processEvents()
        self.assertEqual(dlg._list.currentRow(), 5)

    def test_ecrire_le_kit(self):
        dlg = self.dialog()
        dlg._mode.setCurrentIndex(1)
        dlg._count.setValue(8)
        _APP.processEvents()

        avant = {p.relative_to(self.root).as_posix()
                 for p in self.root.rglob("*") if p.is_file()}
        dlg._do_write()
        _APP.processEvents()

        self.assertTrue(dlg.written)
        chemin = self.root / dlg.written
        self.assertTrue(chemin.is_file())

        apres = {p.relative_to(self.root).as_posix()
                 for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(apres - avant, {dlg.written},
                         "le découpage ne doit créer que le kit")

        kit = Kit.load(chemin)
        self.assertEqual(len(kit.rows), len(dlg.sliceset))
        self.assertEqual(len({r.file_name for r in kit.rows}), 1,
                         "aucun fichier audio ne doit être dupliqué")
        for row, tranche in zip(kit.rows, dlg.sliceset.slices):
            zone = row.sound.osc1.zone
            self.assertIsNotNone(zone)
            self.assertEqual((zone.start, zone.end),
                             (tranche.start, tranche.end))

    def test_un_refus_n_ecrit_rien(self):
        from PyQt6.QtWidgets import QMessageBox

        dlg = self.dialog()
        self.reponse = QMessageBox.StandardButton.No
        avant = {p.relative_to(self.root).as_posix()
                 for p in self.root.rglob("*") if p.is_file()}
        dlg._do_write()
        _APP.processEvents()
        apres = {p.relative_to(self.root).as_posix()
                 for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(avant, apres)
        self.assertEqual(dlg.written, "")

    def test_exporter_en_fichiers(self):
        dlg = self.dialog()
        dlg._mode.setCurrentIndex(1)
        dlg._count.setValue(4)
        _APP.processEvents()
        dlg._do_export()
        _APP.processEvents()

        dossier = self.root / "SAMPLES" / ("%s TRANCHES"
                                           % Path(self.boucle).stem[:16])
        fichiers = sorted(dossier.glob("*.wav"))
        self.assertEqual(len(fichiers), len(dlg.sliceset))
        total = sum(wav.probe(f).frames for f in fichiers)
        self.assertEqual(total, dlg.sliceset.frames)

    def test_un_echantillon_illisible_n_empeche_pas_l_ouverture(self):
        casse = "SAMPLES/DRUMS/Kick/casse.wav"
        (self.root / casse).write_bytes(b"pas du tout un wav")
        dlg = self.dialog(casse)              # ne doit pas lever
        self.assertEqual(len(dlg.sliceset), 0)
        self.assertFalse(dlg._write.isEnabled())

    def test_sans_lecteur_audio_l_ecoute_ne_casse_rien(self):
        dlg = self.dialog()
        self.assertIsNone(self.ctx.player)
        dlg._list.selectRow(0)
        dlg._play_selected()                  # ne doit pas lever


class TestSamplesPageSlice(SliceUICase):
    """Le bouton « Découper… » de la page Échantillons."""

    def _page(self):
        from delugeapp.ui.pages.samples import SamplesPage

        page = self.open(SamplesPage)
        _APP.processEvents()
        return page

    def test_le_bouton_existe(self):
        page = self._page()
        self.assertIn("Découper", _libelle(page._slice_button))

    def test_sans_selection_rien_ne_se_passe(self):
        page = self._page()
        page._table.clearSelection()
        page._slice()                         # ne doit pas lever
        self.assertFalse(list((self.root / "KITS").glob("boucle*.XML")))

    def test_une_selection_multiple_est_refusee(self):
        """Le découpage porte sur une boucle à la fois."""
        page = self._page()
        page._table.selectAll()
        _APP.processEvents()
        self.assertGreater(len(page._selected_rows()), 1,
                           "la carte d'essai doit contenir plusieurs "
                           "échantillons")
        avant = {p.relative_to(self.root).as_posix()
                 for p in self.root.rglob("*") if p.is_file()}
        page._slice()
        _APP.processEvents()
        apres = {p.relative_to(self.root).as_posix()
                 for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(avant, apres)


# --------------------------------------------------------------------------- #
# Recherche par ressemblance, côté interface
# --------------------------------------------------------------------------- #

class TestSamplesPageSimilar(PageCase):
    """Le bouton « Sons proches » de la page Échantillons."""

    def setUp(self):
        super().setUp()
        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.core import scan as scan_mod

        # Trois graves et trois aigus : deux familles franches, de quoi
        # vérifier que les voisins ne sont pas pris au hasard.
        sr = 44100
        rng = np.random.default_rng(13)
        for index in range(3):
            t = np.linspace(0, 0.25, int(0.25 * sr), endpoint=False,
                            dtype=np.float32)
            wav.write(self.root / ("SAMPLES/DRUMS/Kick/g%d.wav" % index),
                      (0.8 * np.sin(2 * np.pi * (55 + index * 3) * t)
                       * np.exp(-t * 18)).astype(np.float32), sr)
            n = int(0.12 * sr)
            bruit = rng.standard_normal(n).astype(np.float32)
            aigu = np.diff(bruit, prepend=np.float32(0.0))
            wav.write(self.root / ("SAMPLES/DRUMS/Snare/a%d.wav" % index),
                      (0.5 * aigu).astype(np.float32), sr)
        scan_mod.scan_card(self.sd, self.lib, compute_hash=True, analyze=True)

        self._boxes = (QMessageBox.information, QMessageBox.warning)
        QMessageBox.information = staticmethod(lambda *a, **k: None)
        QMessageBox.warning = staticmethod(lambda *a, **k: None)

    def tearDown(self):
        from PyQt6.QtWidgets import QMessageBox

        (QMessageBox.information, QMessageBox.warning) = self._boxes
        super().tearDown()

    def _page(self):
        from delugeapp.ui.pages.samples import SamplesPage

        page = self.open(SamplesPage)
        _APP.processEvents()
        return page

    def _select(self, page, fragment: str) -> str:
        """Sélectionne la ligne dont le chemin contient ``fragment``."""
        for ligne in range(page._proxy.rowCount()):
            index = page._proxy.index(ligne, 0)
            row = page._model.row_at(page._proxy.mapToSource(index).row())
            if row is not None and fragment in str(row["rel"]):
                page._table.selectRow(ligne)
                _APP.processEvents()
                return str(row["rel"])
        self.fail("ligne introuvable pour %r" % fragment)

    def test_le_bouton_existe(self):
        page = self._page()
        self.assertIn("proches", _libelle(page._similar_button))

    def test_sans_selection_rien_ne_se_passe(self):
        page = self._page()
        page._table.clearSelection()
        page._toggle_similar()          # ne doit pas lever
        self.assertEqual(page._similar_to, "")

    def test_la_vue_proche_filtre_et_ordonne(self):
        page = self._page()
        depart = self._select(page, "Kick/g0.wav")
        total = page._proxy.rowCount()

        page._toggle_similar()
        _APP.processEvents()

        self.assertEqual(page._similar_to, depart)
        self.assertLess(page._proxy.rowCount(), total,
                        "la vue proche doit restreindre la liste")
        self.assertNotIn("g0.wav",
                         [str(r["rel"]) for r in page._model.rows()][:1],
                         "le son de départ ne doit pas figurer en tête")

        # Les lignes portent une proximité décroissante.
        proximites = [r["closeness"] for r in page._model.rows()]
        self.assertTrue(proximites)
        self.assertEqual(proximites, sorted(proximites, reverse=True))

        # Et la colonne de proximité est apparue.
        titres = [c[0] for c in page._model.columns()]
        self.assertEqual(titres[0], "Proximité")

    def test_le_bouton_fait_aller_et_retour(self):
        page = self._page()
        self._select(page, "Kick/g0.wav")
        total = page._proxy.rowCount()

        page._toggle_similar()
        _APP.processEvents()
        self.assertEqual(page._similar_button.text(), "Toute la liste")

        page._toggle_similar()
        _APP.processEvents()
        self.assertEqual(page._similar_to, "")
        self.assertIn("proches", _libelle(page._similar_button))
        self.assertEqual(page._proxy.rowCount(), total)
        titres = [c[0] for c in page._model.columns()]
        self.assertNotEqual(titres[0], "Proximité",
                            "la colonne de proximité doit disparaître")

    def test_les_voisins_sont_de_la_bonne_famille(self):
        page = self._page()
        self._select(page, "Kick/g0.wav")
        page._toggle_similar()
        _APP.processEvents()

        premiers = [str(r["rel"]) for r in page._model.rows()][:2]
        graves = sum(1 for rel in premiers if "/Kick/" in rel)
        self.assertGreaterEqual(graves, 1,
                                "les premiers voisins d'un grave : %s"
                                % premiers)

    def test_un_son_sans_descripteur_est_refuse(self):
        page = self._page()
        self.lib.con.execute("UPDATE samples SET attack = NULL "
                             "WHERE rel LIKE '%g0.wav'")
        self.lib.commit()
        page._space = None
        self._select(page, "Kick/g0.wav")
        page._toggle_similar()          # ne doit pas lever
        self.assertEqual(page._similar_to, "",
                         "un son non analysé ne doit pas entrer dans la vue")

    def test_la_ligne_enrichie_se_comporte_comme_une_ligne(self):
        from delugeapp.ui.pages.samples import ScoredRow

        row = self.lib.get("sample", "SAMPLES/DRUMS/Kick/g0.wav")
        enrichie = ScoredRow(row, 87, 0.14)
        self.assertEqual(enrichie["closeness"], 87)
        self.assertAlmostEqual(enrichie["distance"], 0.14)
        self.assertEqual(enrichie["rel"], row["rel"])
        self.assertIn("closeness", enrichie.keys())
        self.assertIn("rel", enrichie.keys())


# --------------------------------------------------------------------------- #
# Exports de la page Morceaux
# --------------------------------------------------------------------------- #

class TestSongsPageExport(PageCase):
    """Export MIDI du morceau entier, et rassemblement des dépendances."""

    def setUp(self):
        super().setUp()
        from PyQt6.QtWidgets import QDialog, QMessageBox

        from delugeapp.ui.widgets.common import PlanDialog

        from unittest import mock

        self.reponse = QDialog.DialogCode.Accepted
        # ``exec`` est hérité de ``QDialog`` : le sauvegarder puis le
        # réaffecter épinglait sur ``PlanDialog`` le rempart de la suite (cf.
        # ``WidgetCase._aucun_rempart_epingle``). ``mock.patch`` rend
        # l'héritage.
        self._plan_exec = mock.patch.object(PlanDialog, "exec",
                                            lambda _self: self.reponse)
        self._plan_exec.start()

        self._boxes = (QMessageBox.question, QMessageBox.information,
                       QMessageBox.warning)
        QMessageBox.question = staticmethod(
            lambda *a, **k: QMessageBox.StandardButton.Yes)
        QMessageBox.information = staticmethod(lambda *a, **k: None)
        QMessageBox.warning = staticmethod(lambda *a, **k: None)

    def tearDown(self):
        from PyQt6.QtWidgets import QMessageBox

        self._plan_exec.stop()
        (QMessageBox.question, QMessageBox.information,
         QMessageBox.warning) = self._boxes
        super().tearDown()

    def _page(self):
        from delugeapp.ui.pages.songs import SongsPage

        page = self.open(SongsPage)
        _APP.processEvents()
        page._table.selectRow(0)
        _APP.processEvents()
        return page

    def _attendre(self, ms: int = 4000) -> None:
        from PyQt6.QtCore import QEventLoop, QTimer

        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    # -- MIDI --------------------------------------------------------------- #

    def test_les_boutons_existent(self):
        page = self._page()
        self.assertIn("MIDI", _libelle(page._song_midi))
        self.assertIn("Rassembler", _libelle(page._pack))

    def test_export_midi_du_morceau(self):
        from PyQt6.QtWidgets import QFileDialog

        page = self._page()
        self.assertIsNotNone(page._song, "aucun morceau chargé")

        cible = Path(self._tmp.name) / "morceau.mid"
        original = QFileDialog.getSaveFileName
        QFileDialog.getSaveFileName = staticmethod(
            lambda *a, **k: (str(cible), ""))
        messages: list = []
        page.status.connect(messages.append)
        try:
            page._export_song_midi()
            _APP.processEvents()
        finally:
            QFileDialog.getSaveFileName = original

        self.assertTrue(cible.is_file(), messages)
        donnees = cible.read_bytes()
        self.assertEqual(donnees[:4], b"MThd")
        self.assertGreaterEqual(int.from_bytes(donnees[10:12], "big"), 2)
        self.assertTrue(any("piste" in m for m in messages), messages)

    def test_un_morceau_sans_note_ne_s_exporte_pas(self):
        from PyQt6.QtWidgets import QFileDialog

        page = self._page()
        page._song.clips = []
        page._song.arrangement_clips = []

        cible = Path(self._tmp.name) / "vide.mid"
        original = QFileDialog.getSaveFileName
        QFileDialog.getSaveFileName = staticmethod(
            lambda *a, **k: (str(cible), ""))
        messages: list = []
        page.status.connect(messages.append)
        try:
            page._export_song_midi()
            _APP.processEvents()
        finally:
            QFileDialog.getSaveFileName = original

        self.assertFalse(cible.exists())
        self.assertTrue(any("aucune note" in m.lower() for m in messages),
                        messages)

    # -- rassemblement ------------------------------------------------------ #

    def test_rassemblement_dans_un_dossier(self):
        from PyQt6.QtWidgets import QFileDialog

        page = self._page()
        dossier = Path(self._tmp.name) / "ailleurs"
        dossier.mkdir()
        original = QFileDialog.getExistingDirectory
        QFileDialog.getExistingDirectory = staticmethod(
            lambda *a, **k: str(dossier))
        messages: list = []
        page.status.connect(messages.append)
        try:
            page._export_pack()
            self._attendre()
        finally:
            QFileDialog.getExistingDirectory = original

        produits = [p for p in dossier.rglob("*") if p.is_file()]
        self.assertTrue(produits, messages)
        racines = {p.relative_to(dossier).parts[1] for p in produits}
        self.assertTrue(racines <= {"SONGS", "SYNTHS", "KITS", "SAMPLES"},
                        racines)
        self.assertIn("SONGS", racines)

        from delugeapp.core.model import Song

        copie = next(p for p in dossier.rglob("*.XML")
                     if p.parent.name.upper() == "SONGS")
        relu = Song.load(copie)
        copie_sd = sdcard.SDCard(copie.parent.parent)
        absents = [r for r in relu.sample_paths()
                   if copie_sd.resolve_sample(r) is None]
        self.assertEqual(absents, [], "la copie est incomplète")

    def test_un_refus_de_confirmation_ne_copie_rien(self):
        from PyQt6.QtWidgets import QDialog, QFileDialog

        page = self._page()
        dossier = Path(self._tmp.name) / "refus"
        dossier.mkdir()
        self.reponse = QDialog.DialogCode.Rejected
        original = QFileDialog.getExistingDirectory
        QFileDialog.getExistingDirectory = staticmethod(
            lambda *a, **k: str(dossier))
        try:
            page._export_pack()
            self._attendre(800)
        finally:
            QFileDialog.getExistingDirectory = original

        self.assertEqual([p for p in dossier.rglob("*") if p.is_file()], [])

    def test_le_rassemblement_ne_touche_pas_la_carte(self):
        from PyQt6.QtWidgets import QFileDialog

        page = self._page()
        avant = {p.relative_to(self.root).as_posix():
                 hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in self.root.rglob("*") if p.is_file()}

        dossier = Path(self._tmp.name) / "copie"
        dossier.mkdir()
        original = QFileDialog.getExistingDirectory
        QFileDialog.getExistingDirectory = staticmethod(
            lambda *a, **k: str(dossier))
        try:
            page._export_pack()
            self._attendre()
        finally:
            QFileDialog.getExistingDirectory = original

        apres = {p.relative_to(self.root).as_posix():
                 hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(apres, avant)

    def test_sans_morceau_selectionne(self):
        from delugeapp.ui.pages.songs import SongsPage

        page = self.open(SongsPage)
        page._song = None
        page._current = ""
        page._export_song_midi()        # ne doit pas lever
        page._export_pack()             # ne doit pas lever

    def test_le_plan_enveloppe_se_comporte_comme_un_plan(self):
        """``PlanDialog`` n'exige que summary/counts/to_text."""
        from delugeapp.core import songpack
        from delugeapp.ui.pages.songs import _PackPlan

        pack = songpack.collect(self.sd, "SONGS/M.XML")
        plan = _PackPlan(pack)
        self.assertTrue(plan.summary())
        self.assertIn("copie", plan.counts())
        self.assertEqual(plan.counts()["copie"], len(pack.files()))
        self.assertIn(pack.song_rel, plan.to_text())
        self.assertEqual(len(plan), len(pack))


# --------------------------------------------------------------------------- #
# Le test qui manquait : cliquer vraiment sur les boutons
# --------------------------------------------------------------------------- #

class InteractionCase(PageCase):
    """Fixture commune aux tests d'interaction : toutes les sorties fermées.

    Séparée des tests eux-mêmes pour que les deux classes qui l'utilisent ne
    rejouent pas les tests de l'autre — hériter d'un ``TestCase`` qui porte
    des tests les fait tourner deux fois.
    """

    def _pages(self):
        from delugeapp.ui.pages.atelier import AtelierPage
        from delugeapp.ui.pages.dashboard import DashboardPage
        from delugeapp.ui.pages.generator import GeneratorPage
        from delugeapp.ui.pages.health import HealthPage
        from delugeapp.ui.pages.kits import KitsPage
        from delugeapp.ui.pages.samples import SamplesPage
        from delugeapp.ui.pages.settings import SettingsPage
        from delugeapp.ui.pages.songs import SongsPage
        from delugeapp.ui.pages.synths import SynthsPage
        from delugeapp.ui.pages.toolbox import ToolboxPage

        return (DashboardPage, SamplesPage, SynthsPage, KitsPage, SongsPage,
                GeneratorPage, AtelierPage, ToolboxPage, HealthPage,
                SettingsPage)


class TestClicsReels(InteractionCase):
    """Chaque bouton de chaque page doit supporter un **vrai clic**.

    C'est le trou qui a laissé passer 55 boutons cassés. Les tests appelaient
    les méthodes directement — ``page._listen()`` — alors que Qt les appelle
    avec l'argument du signal : ``clicked(bool)``. PyQt tronque d'ordinaire
    les arguments excédentaires selon l'arité du destinataire, mais
    ``Page.guard`` enveloppait tout dans un ``wrapper(*args, **kwargs)``
    variadique : PyQt croyait donc que le destinataire voulait tout, et le
    booléen arrivait à une méthode sans paramètre.

        TypeError: GeneratorPage._listen() takes 1 positional argument
                   but 2 were given

    L'utilisateur voyait « Action impossible : voir le journal » sur presque
    chaque bouton. Rien dans la suite ne l'attrapait.
    """

    def setUp(self):
        super().setUp()
        from PyQt6.QtWidgets import (QDialog, QFileDialog, QInputDialog,
                                     QMessageBox)

        # Toutes les portes de sortie sont fermées : un clic ne doit donc
        # rien écrire. On teste le branchement, pas les actions.
        #
        # ``QDialog.exec`` est neutralisé **sur la classe de base**, ce qui
        # couvre d'un coup PlanDialog, ProcessDialog, SliceDialog et tout
        # dialogue à venir : aucun n'a sa propre ``exec``. Sans cela le test
        # se bloque sur la première boîte modale — et il s'est bloqué, sur
        # les ``QInputDialog`` de la page Générateur, que j'avais oubliés.
        self._sauvegardes = {
            "question": QMessageBox.question,
            "information": QMessageBox.information,
            "warning": QMessageBox.warning,
            "critical": QMessageBox.critical,
            "about": QMessageBox.about,
            "save": QFileDialog.getSaveFileName,
            "open": QFileDialog.getOpenFileName,
            "opens": QFileDialog.getOpenFileNames,
            "dir": QFileDialog.getExistingDirectory,
            "text": QInputDialog.getText,
            "int": QInputDialog.getInt,
            "item": QInputDialog.getItem,
            "exec": QDialog.exec,
        }
        QMessageBox.question = staticmethod(
            lambda *a, **k: QMessageBox.StandardButton.No)
        QMessageBox.information = staticmethod(lambda *a, **k: None)
        QMessageBox.warning = staticmethod(lambda *a, **k: None)
        QMessageBox.critical = staticmethod(lambda *a, **k: None)
        QMessageBox.about = staticmethod(lambda *a, **k: None)
        QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
        QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))
        QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
        QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
        QInputDialog.getInt = staticmethod(lambda *a, **k: (0, False))
        QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))
        QDialog.exec = lambda _self: QDialog.DialogCode.Rejected

    def tearDown(self):
        from PyQt6.QtWidgets import (QDialog, QFileDialog, QInputDialog,
                                     QMessageBox)

        s = self._sauvegardes
        QMessageBox.question = s["question"]
        QMessageBox.information = s["information"]
        QMessageBox.warning = s["warning"]
        QMessageBox.critical = s["critical"]
        QMessageBox.about = s["about"]
        QFileDialog.getSaveFileName = s["save"]
        QFileDialog.getOpenFileName = s["open"]
        QFileDialog.getOpenFileNames = s["opens"]
        QFileDialog.getExistingDirectory = s["dir"]
        QInputDialog.getText = s["text"]
        QInputDialog.getInt = s["int"]
        QInputDialog.getItem = s["item"]
        QDialog.exec = s["exec"]
        super().tearDown()

    @staticmethod
    def _choisir_une_ligne(page) -> None:
        """Choisit la première ligne de chaque liste de la page.

        Les actions qui portent sur une sélection sont éteintes tant que rien
        n'est choisi. Sans ce geste — celui que fait l'utilisateur avant de
        cliquer — le test ne verrait d'elles qu'un bouton gris et les
        laisserait hors de sa surveillance.
        """
        from PyQt6.QtWidgets import (QListWidget, QTableView, QTableWidget,
                                     QTreeWidget)

        for table in (page.findChildren(QTableView)
                      + page.findChildren(QTableWidget)):
            modele = table.model()
            if modele is not None and modele.rowCount() > 0:
                table.selectRow(0)
        for liste in page.findChildren(QListWidget):
            if liste.count():
                liste.setCurrentRow(0)
        for arbre in page.findChildren(QTreeWidget):
            if arbre.topLevelItemCount():
                arbre.setCurrentItem(arbre.topLevelItem(0))
        _APP.processEvents()

    def test_chaque_bouton_supporte_un_vrai_clic(self):
        """Aucun clic ne doit produire d'erreur dans le journal."""
        from PyQt6.QtWidgets import QAbstractButton

        from delugeapp.ui import tasks

        total = 0
        for cls in self._pages():
            page = self.open(cls)
            self._choisir_une_ligne(page)

            tous = page.findChildren(QAbstractButton)
            self.assertTrue(tous, "%s : aucun bouton" % cls.__name__)
            # Un bouton éteint par manque de sélection s'allumera plus tard :
            # son branchement doit tenir tout autant. On l'allume de force
            # pour le cliquer, après avoir essayé ceux qui l'étaient déjà.
            boutons = ([b for b in tous if b.isEnabled()]
                       + [b for b in tous if not b.isEnabled()])
            for bouton in boutons:
                etiquette = bouton.text() or bouton.toolTip() or "(sans nom)"
                with self.subTest(page=cls.__name__, bouton=etiquette[:40]):
                    bouton.setEnabled(True)
                    # ``assertNoLogs`` échoue si le rempart de ``Page.guard``
                    # a dû absorber quoi que ce soit.
                    with self.assertNoLogs("delugeapp.ui.pages.base",
                                           level="ERROR"):
                        bouton.click()
                        _APP.processEvents()
                total += 1
            tasks.stop_all(2000)

        self.assertGreater(total, 40,
                           "trop peu de boutons essayés : %d" % total)

    def test_un_clic_atteint_vraiment_la_methode(self):
        """Sans cela, le test précédent passerait même si rien n'arrivait."""
        from delugeapp.ui.pages.base import Page

        class Fausse(Page):
            TITLE = "Essai"
            NEEDS_CARD = False

            def __init__(self, ctx, parent=None):
                super().__init__(ctx, parent)
                self.appels = 0
                self.recus = None

            def build(self):
                from PyQt6.QtWidgets import QPushButton, QVBoxLayout

                layout = QVBoxLayout(self.content())
                self.sans_arg = QPushButton("sans argument")
                self.sans_arg.clicked.connect(self.guard(self._sans_arg))
                layout.addWidget(self.sans_arg)

                self.avec_arg = QPushButton("avec argument")
                self.avec_arg.clicked.connect(self.guard(self._avec_arg))
                layout.addWidget(self.avec_arg)

            def _sans_arg(self):
                self.appels += 1

            def _avec_arg(self, coche):
                self.recus = coche

        page = Fausse(self.ctx)
        self.shown(page, 300, 200)
        page.refresh()
        _APP.processEvents()

        page.sans_arg.click()
        _APP.processEvents()
        self.assertEqual(page.appels, 1,
                         "la méthode sans argument n'a pas été appelée")

        # Un destinataire qui veut l'argument doit encore le recevoir.
        page.avec_arg.click()
        _APP.processEvents()
        self.assertIs(page.recus, False,
                      "l'argument du signal n'est plus transmis")

    def test_guard_transmet_ce_qui_est_attendu(self):
        """``guard`` tronque l'excédent, jamais le nécessaire."""
        from delugeapp.ui.pages.base import Page

        page = Page(self.ctx)
        self.shown(page, 200, 100)
        vus: list = []

        page.guard(lambda: vus.append(()))(1, 2, 3)
        page.guard(lambda a: vus.append((a,)))(1, 2, 3)
        page.guard(lambda a, b: vus.append((a, b)))(1, 2, 3)
        page.guard(lambda *a: vus.append(a))(1, 2, 3)

        self.assertEqual(vus, [(), (1,), (1, 2), (1, 2, 3)])

    def test_un_resultat_tardif_n_atteint_pas_une_page_fermee(self):
        """Un fil rend son résultat par un signal **mis en file**.

        Il peut donc être délivré après la fermeture de la fenêtre, donc
        après ``AppContext.close()``. C'est arrivé dès que le diagnostic de
        santé est parti tout seul à l'affichage : trois « Cannot operate on
        a closed database » dans le journal, à chaque fermeture.
        """
        from delugeapp.ui.pages.base import Page

        page = Page(self.ctx)
        self.shown(page, 200, 100)
        appels = []
        rappel = page.guard(lambda: appels.append(1))

        rappel()
        self.assertEqual(appels, [1], "le rappel normal ne passe pas")

        self.ctx.closed = True
        try:
            rappel()
            self.assertEqual(
                appels, [1],
                "un résultat tardif a atteint une page dont le contexte "
                "est fermé")
        finally:
            self.ctx.closed = False

    def test_fermer_le_contexte_le_marque_ferme(self):
        """Sans ce drapeau, le rempart précédent ne peut rien savoir."""
        from delugeapp.config import AppContext, Settings

        ctx = AppContext(settings=Settings())
        self.assertFalse(ctx.closed)
        ctx.close()
        self.assertTrue(ctx.closed)

    def test_guard_absorbe_toujours_les_exceptions(self):
        """La troncature ne doit pas avoir désarmé le rempart (SPEC §6.3)."""
        from delugeapp.ui.pages.base import Page

        page = Page(self.ctx)
        self.shown(page, 200, 100)
        messages: list = []
        page.status.connect(messages.append)

        def boum():
            raise RuntimeError("volontaire")

        with self.assertLogs("delugeapp.ui.pages.base", level="ERROR"):
            page.guard(boum)()
        self.assertTrue(messages)

    def test_l_arite_est_calculee_juste(self):
        import functools

        from delugeapp.ui.pages.base import _arite

        def sans_arg():
            pass

        def deux(a, b=1):
            pass

        def variadique(*a):
            pass

        def seulement_nommes(*, x=1):
            pass

        cas = [(sans_arg, 0), (deux, 2), (variadique, None),
               (seulement_nommes, 0), (lambda: None, 0),
               (lambda _x: None, 1),
               (functools.partial(deux, 1), 1),
               (print, None)]
        for fn, attendu in cas:
            with self.subTest(fn=getattr(fn, "__name__", type(fn).__name__)):
                self.assertEqual(_arite(fn), attendu)


class TestInteractionsReelles(InteractionCase):
    """Tout ce qu'un utilisateur peut toucher, et pas seulement les boutons.

    Complète :class:`TestClicsReels`, qui a attrapé 55 boutons inertes, sur
    le reste de la surface : onglets, lignes de tableau, listes déroulantes,
    cases à cocher, curseurs, champs de saisie. Mesuré à l'écriture :
    **398 interactions, 0 erreur** — les boutons étaient bien le seul chemin
    cassé, parce que seuls eux passaient par une enveloppe variadique
    branchée sur un signal porteur d'un argument indésirable.

    Le test reste utile : c'est le filet qui dira si une prochaine retouche
    casse un de ces chemins.
    """

    def _toucher_tout(self, page, nom_page: str) -> int:
        """Touche chaque widget interactif de la page. Retourne le compte."""
        from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox,
                                     QLineEdit, QSlider, QSpinBox,
                                     QTabWidget, QTableView, QTableWidget)

        total = 0

        for onglets in page.findChildren(QTabWidget):
            for index in range(onglets.count()):
                with self.subTest(page=nom_page,
                                  onglet=onglets.tabText(index)):
                    with self.assertNoLogs("delugeapp.ui.pages.base",
                                           level="ERROR"):
                        onglets.setCurrentIndex(index)
                        _APP.processEvents()
                total += 1

        tables = (page.findChildren(QTableView)
                  + page.findChildren(QTableWidget))
        for table in tables:
            modele = table.model()
            lignes = modele.rowCount() if modele is not None else 0
            for ligne in range(min(lignes, 3)):
                with self.subTest(page=nom_page, ligne=ligne):
                    with self.assertNoLogs("delugeapp.ui.pages.base",
                                           level="ERROR"):
                        table.selectRow(ligne)
                        _APP.processEvents()
                total += 1

        for combo in page.findChildren(QComboBox):
            for index in range(combo.count()):
                with self.subTest(page=nom_page,
                                  liste=combo.itemText(index)[:24]):
                    with self.assertNoLogs("delugeapp.ui.pages.base",
                                           level="ERROR"):
                        combo.setCurrentIndex(index)
                        # ``activated`` n'est émis que par l'utilisateur :
                        # plusieurs pages n'écoutent que celui-là.
                        combo.activated.emit(index)
                        _APP.processEvents()
                total += 1

        for case in page.findChildren(QCheckBox):
            for etat in (not case.isChecked(), case.isChecked()):
                with self.subTest(page=nom_page, case=case.text()[:24]):
                    with self.assertNoLogs("delugeapp.ui.pages.base",
                                           level="ERROR"):
                        case.setChecked(etat)
                        _APP.processEvents()
                total += 1

        curseurs = (page.findChildren(QSlider) + page.findChildren(QSpinBox)
                    + page.findChildren(QDoubleSpinBox))
        for curseur in curseurs:
            bas, haut = curseur.minimum(), curseur.maximum()
            for valeur in (bas, (bas + haut) / 2, haut):
                with self.subTest(page=nom_page,
                                  curseur=type(curseur).__name__):
                    with self.assertNoLogs("delugeapp.ui.pages.base",
                                           level="ERROR"):
                        curseur.setValue(type(bas)(valeur))
                        _APP.processEvents()
                total += 1

        for champ in page.findChildren(QLineEdit):
            for texte in ("essai", ""):
                with self.subTest(page=nom_page, saisie=texte or "(vide)"):
                    with self.assertNoLogs("delugeapp.ui.pages.base",
                                           level="ERROR"):
                        champ.setText(texte)
                        champ.returnPressed.emit()
                        _APP.processEvents()
                total += 1

        return total

    def test_toute_la_surface_interactive_des_pages(self):
        from delugeapp.ui import tasks

        total = 0
        for cls in self._pages():
            page = self.open(cls)
            total += self._toucher_tout(page, cls.__name__)
            tasks.stop_all(2000)

        self.assertGreater(total, 150,
                           "trop peu d'interactions essayées : %d" % total)


class TestLisibilite(unittest.TestCase):
    """Les textes doivent se lire, et cela se calcule.

    Mesuré avant correction : le gris des sous-titres — celui des phrases
    qui **expliquent** — tombait à 3,78 de contraste sur une surface
    relevée, et deux couleurs de page servant de titre à 4,26 et 3,51. La
    norme WCAG demande 4,5 pour un texte courant.
    """

    #: Seuil d'un texte courant.
    SEUIL = 4.5

    def test_la_feuille_de_style_se_construit_vraiment(self):
        """Une coquille dans le thème dégradait **toute** l'apparence en
        silence.

        ``qss()`` attrape l'erreur de substitution et rend un style minimal :
        l'application démarre, mais grise et plate, et seule une ligne de
        journal le dit. C'est arrivé en ajoutant ``TEXT_SOFT`` sans le
        déclarer dans la table d'injection.
        """
        with self.assertNoLogs("delugeapp.ui.theme", level="ERROR"):
            feuille = theme.qss()
        self.assertGreater(len(feuille), 5000,
                           "style minimal : la substitution a échoué")
        # Quelques jetons qui doivent y être, dont le dernier ajouté.
        for jeton in (theme.PAD_WHITE, theme.PANEL, theme.TEXT_SOFT,
                      "QPushButton", "QTableView"):
            self.assertIn(jeton, feuille, jeton)
        self.assertNotIn("${", feuille, "une variable n'a pas été remplacée")

    def test_chaque_accent_donne_une_feuille_complete(self):
        """L'utilisateur peut choisir son accent : aucun ne doit casser."""
        for accent in (theme.GOLD, "#2FAF6F", "#F04FA8", "#6B5CE7"):
            with self.assertNoLogs("delugeapp.ui.theme", level="ERROR"):
                feuille = theme.qss(accent)
            self.assertGreater(len(feuille), 5000, accent)

    def test_le_calcul_de_contraste_est_juste(self):
        """Deux repères connus : noir sur blanc vaut 21, une couleur sur
        elle-même vaut 1."""
        self.assertAlmostEqual(theme.contrast("#000000", "#FFFFFF"), 21.0,
                               places=1)
        self.assertAlmostEqual(theme.contrast("#3DD160", "#3DD160"), 1.0,
                               places=3)

    def test_les_textes_se_lisent_sur_tous_les_fonds(self):
        fonds = {"fond de fenêtre": theme.PANEL_LO,
                 "panneau": theme.PANEL,
                 "surface relevée": theme.PANEL_HI,
                 "ligne alternée": theme.ALT_ROW,
                 "champ de saisie": theme.INPUT_BG}
        textes = {"texte principal": theme.PAD_WHITE,
                  "texte secondaire": theme.TEXT_SOFT,
                  "accent": theme.GOLD}
        faibles = []
        for nom_texte, couleur in textes.items():
            for nom_fond, fond in fonds.items():
                rapport = theme.contrast(couleur, fond)
                if rapport < self.SEUIL:
                    faibles.append("%s sur %s : %.2f"
                                   % (nom_texte, nom_fond, rapport))
        self.assertEqual(faibles, [], "; ".join(faibles))

    def test_chaque_couleur_de_page_se_lit_en_titre(self):
        """``readable`` éclaircit juste ce qu'il faut, et pas davantage."""
        for cle, couleur in theme.PAGE_COLORS.items():
            lisible = theme.readable(couleur)
            self.assertGreaterEqual(
                theme.contrast(lisible, theme.PANEL), self.SEUIL,
                "%s : %s" % (cle, lisible))

    def test_le_texte_d_un_bouton_colore_se_lit(self):
        """Blanc sur vert, cyan ou or : 1,7 à 2,4 de contraste.

        ``text_on`` gardait un seuil réglé pour une luminance perçue alors
        que ``luminance`` était devenue celle de la norme WCAG, bien plus
        basse pour les teintes moyennes : tous les boutons principaux
        colorés écrivaient en blanc.
        """
        for cle, couleur in theme.PAGE_COLORS.items():
            with self.subTest(page=cle):
                choisi = theme.contrast(theme.text_on(couleur), couleur)
                meilleur = max(theme.contrast(theme.INK, couleur),
                               theme.contrast(theme.PAD_WHITE, couleur))
                self.assertEqual(choisi, meilleur)
                self.assertGreater(choisi, 4.0)

    def test_une_couleur_deja_lisible_n_est_pas_touchee(self):
        """Sinon toutes les teintes dériveraient vers le blanc."""
        for cle in ("Samples", "Kits", "Toolbox", "Dashboard"):
            couleur = theme.PAGE_COLORS[cle]
            self.assertEqual(theme.readable(couleur), couleur, cle)

    def test_le_titre_de_section_garde_la_couleur_exacte_pour_son_trait(self):
        """Le trait dit la page, le libellé doit se lire : deux besoins."""
        titre = common.SectionTitle("Essai", color=theme.PAGE_COLORS["Settings"])
        self.assertEqual(titre.color(), theme.PAGE_COLORS["Settings"])
        feuille = titre._label.styleSheet()
        self.assertIn(theme.readable(theme.PAGE_COLORS["Settings"]).lower(),
                      feuille.lower())


class TestPetitEcran(MainWindowCase):
    """Les listes doivent tenir à toutes les tailles de fenêtre.

    Mes largeurs de colonnes avaient été réglées pour 1 440 px — la taille
    de mes captures, pas celle d'un portable. Mesuré avant correction : à
    1 366 × 768, les listes Kits et Morceaux débordaient ; à 980 × 640, les
    quatre. Une barre de défilement horizontale cachait alors exactement les
    colonnes qu'on venait de rendre lisibles.
    """

    #: La fenêtre ne descend pas en dessous (``setMinimumSize``).
    TAILLES = ((1920, 1080), (1440, 900), (1366, 768), (1180, 720),
               (980, 640))

    LISTES = ("Samples", "Synths", "Kits", "Songs")

    def _mesurer(self, win, largeur, hauteur):
        win.resize(largeur, hauteur)
        for _ in range(6):
            _APP.processEvents()
        resultats = {}
        for cle in self.LISTES:
            win.go_to(cle)
            for _ in range(6):
                _APP.processEvents()
            table = win._pages[cle]._table
            entete = table.horizontalHeader()
            visibles = [i for i in range(entete.count())
                        if not table.isColumnHidden(i)]
            somme = sum(entete.sectionSize(i) for i in visibles)
            resultats[cle] = (len(visibles), entete.count(), somme,
                              table.viewport().width())
        return resultats

    def test_aucune_liste_ne_deborde_jamais(self):
        win = self.window()
        debordements = []
        for largeur, hauteur in self.TAILLES:
            for cle, (vis, total, somme, vue) in self._mesurer(
                    win, largeur, hauteur).items():
                if somme > vue:
                    debordements.append(
                        "%s à %d×%d : %d px pour %d"
                        % (cle, largeur, hauteur, somme, vue))
                self.assertGreaterEqual(
                    vis, 1, "%s à %d : plus une seule colonne"
                    % (cle, largeur))
        self.assertEqual(debordements, [], "; ".join(debordements))

    def test_toutes_les_colonnes_reviennent_en_grand(self):
        """Cacher est provisoire : rien ne doit rester perdu."""
        win = self.window()
        petit = self._mesurer(win, 980, 640)
        grand = self._mesurer(win, 1440, 900)
        for cle in self.LISTES:
            self.assertLess(petit[cle][0], grand[cle][0] + 1, cle)
            self.assertEqual(grand[cle][0], grand[cle][1],
                             "%s : %d colonnes sur %d à 1440 px"
                             % (cle, grand[cle][0], grand[cle][1]))

    def test_l_etape_clips_tient_dans_sa_largeur(self):
        """À 980 px, le panneau des clips n'a que 470 px ; la rangée
        « Nouveau clip… Clip en MIDI… » en demandait 556, la rangée
        euclidienne 592, et le panneau — sans défilement horizontal — perdait
        sa droite : grille, légende et boutons coupés."""
        from PyQt6.QtWidgets import QScrollArea

        self.ctx.settings.interface_level = "avance"
        win = self.window()
        win.resize(980, 640)
        win.go_to("Atelier")
        atelier = win._pages["Atelier"]
        atelier._genre_buttons["house"].click()
        atelier._compose_button.click()
        atelier.show_step(2)
        zone = atelier._clip_list.parentWidget()
        while not isinstance(zone, QScrollArea):
            zone = zone.parentWidget()
        for partie in ("Batterie", "Basse"):
            rang = next(i for i, t in enumerate(atelier._project.tracks)
                        if t.part == partie)
            _clic_gauche(atelier._matrix,
                         atelier._matrix.name_center(rang).toPoint())
            self.assertEqual(atelier._track().part, partie)
            for _ in range(6):
                _APP.processEvents()
            self.assertLessEqual(zone.widget().minimumSizeHint().width(),
                                 zone.viewport().width(), partie)

    def test_la_console_tient_dans_la_plus_petite_fenetre(self):
        """À 980 × 640, la console ne pousse pas la page hors de la
        fenêtre : les tranches des pistes défilent dans leur panneau, la
        sortie reste en vue, entière."""
        from PyQt6.QtCore import QPoint

        self.ctx.settings.interface_level = "avance"
        win = self.window()
        win.resize(980, 640)
        win.go_to("Atelier")
        atelier = win._pages["Atelier"]
        atelier._genre_buttons["house"].click()
        atelier._compose_button.click()
        atelier.show_stage(3)
        for _ in range(6):
            _APP.processEvents()
        self.assertEqual((win.width(), win.height()), (980, 640))
        zone = atelier._work_zone
        droite = zone.mapTo(win, QPoint(zone.width(), 0)).x()
        self.assertLessEqual(droite, win.width())
        sortie = atelier._output_strip
        premiere = next(iter(atelier._strips.values()))
        for piece in (sortie, sortie.fader, sortie.meter, atelier._mix_panes,
                      premiere.name_label, premiere.fader, premiere.meter,
                      premiere.mute_button, premiere.solo_button):
            vu = piece.visibleRegion().boundingRect()
            self.assertEqual((vu.width(), vu.height()),
                             (piece.width(), piece.height()),
                             "une pièce de la console est coupée")
        self.assertGreaterEqual(premiere.fader.height(), 46)
        # Le volet Tranche : les dix boutons d'une piste, sans rien couper.
        premiere.name_label.click()
        for _ in range(6):
            _APP.processEvents()
        volet = atelier._strip_pane
        self.assertEqual(len(volet.shown_keys()), 10)
        self.assertLessEqual(volet.width(), atelier._mix_panes.width())

    def test_l_etape_masteriser_tient_dans_la_plus_petite_fenetre(self):
        from PyQt6.QtCore import QPoint

        self.ctx.settings.interface_level = "avance"
        win = self.window()
        win.resize(980, 640)
        win.go_to("Atelier")
        atelier = win._pages["Atelier"]
        atelier._genre_buttons["house"].click()
        atelier._compose_button.click()
        atelier.show_stage(4)
        for _ in range(6):
            _APP.processEvents()
        self.assertEqual((win.width(), win.height()), (980, 640))
        zone = atelier._work_zone
        self.assertLessEqual(zone.mapTo(win, QPoint(zone.width(), 0)).x(),
                             win.width())
        # L'étape défile en hauteur s'il le faut, jamais en largeur.
        self.assertEqual(
            atelier._master_scroll.horizontalScrollBar().maximum(), 0)
        for piece in (atelier._loudness, atelier._balance,
                      atelier._master_pane, atelier._measure_button):
            self.assertTrue(piece.isVisibleTo(atelier))
            self.assertLessEqual(
                piece.mapTo(win, QPoint(piece.width(), 0)).x(), win.width())

    def test_l_etape_masteriser_ne_defile_pas_a_1440(self):
        """À 1440 × 900, guide ouvert, mode avancé : toute l'étape tient
        dans le plan de travail — les quatre boutons de la sortie côte à
        côte, rien à faire défiler, rien de coupé."""
        self.ctx.settings.interface_level = "avance"
        win = self.window()
        win.resize(1440, 900)
        win.go_to("Atelier")
        atelier = win._pages["Atelier"]
        atelier._genre_buttons["house"].click()
        atelier._compose_button.click()
        atelier.show_stage(4)
        for _ in range(6):
            _APP.processEvents()
        self.assertEqual((win.width(), win.height()), (1440, 900))
        self.assertFalse(atelier._guide_floats)
        self.assertFalse(atelier._guide.is_collapsed())
        etape = atelier._master_scroll
        self.assertEqual(etape.verticalScrollBar().maximum(), 0)
        self.assertEqual(etape.horizontalScrollBar().maximum(), 0)
        pieces = {"niveau": atelier._loudness, "équilibre": atelier._balance,
                  "mesurer": atelier._measure_button,
                  "référence": atelier._reference_button}
        pieces.update(atelier._master_knobs)
        pieces.update({"couleur %s" % cle: bouton for cle, bouton
                       in atelier._colour_buttons.items()})
        for nom, piece in pieces.items():
            # Le bouton principal porte un halo : sa région visible le
            # déborde. Une pièce coupée en a une plus petite qu'elle.
            vu = piece.visibleRegion().boundingRect()
            self.assertGreaterEqual(
                (vu.width(), vu.height()), (piece.width(), piece.height()),
                "une pièce de l'étape est coupée : %s" % nom)
            self.assertGreaterEqual(vu.height(), piece.height(), nom)

    def _console_a(self, largeur, hauteur, genre):
        win = self.window()
        win.resize(largeur, hauteur)
        win.go_to("Atelier")
        atelier = win._pages["Atelier"]
        atelier._genre_buttons[genre].click()
        atelier._compose_button.click()
        atelier.show_stage(3)
        for _ in range(6):
            _APP.processEvents()
        self.assertEqual((win.width(), win.height()), (largeur, hauteur))
        # Le guide ouvert pousse le plan de travail : c'est le cas serré.
        self.assertFalse(atelier._guide_floats)
        self.assertFalse(atelier._guide.is_collapsed())
        return atelier

    def _sans_defiler(self, atelier):
        self.assertEqual(
            atelier._mix_scroll.horizontalScrollBar().maximum(), 0,
            "les tranches défilent : il en reste derrière le bord")
        for tranche in (*atelier._strips.values(),
                        *atelier._return_strips.values(),
                        atelier._output_strip):
            vu = tranche.visibleRegion().boundingRect()
            self.assertEqual(vu.width(), tranche.width(), tranche.name())

    def test_cinq_pistes_et_les_retours_tiennent_a_1440(self):
        """Vu à 1 440 × 900 sur son brouillon, guide ouvert : cinq pistes,
        deux retours et la sortie demandaient 540 px pour 470 — l'écho
        restait caché derrière une barre de défilement."""
        atelier = self._console_a(1440, 900, "synthwave")
        self.assertEqual(len(atelier._strips), 5)
        self._sans_defiler(atelier)

    def test_quatre_pistes_et_les_retours_tiennent_a_1366(self):
        """Le portable courant, 1 366 × 768, guide ouvert."""
        atelier = self._console_a(1366, 768, "house")
        self.assertEqual(len(atelier._strips), 4)
        self._sans_defiler(atelier)

    def test_une_rangee_souple_passe_a_la_ligne(self):
        from PyQt6.QtWidgets import QWidget

        from delugeapp.ui.widgets.common import RangeeSouple

        hote = QWidget()
        rangee = RangeeSouple(hote)
        # Des widgets nus : le thème donne aux boutons 34 px au moins.
        boutons = [QWidget() for _ in range(4)]
        for bouton in boutons:
            bouton.setFixedSize(100, 30)
            rangee.addWidget(bouton)
        self.assertEqual(rangee.minimumSize().width(), 100)
        self.assertEqual(rangee.heightForWidth(500), 30)        # une ligne
        self.assertEqual(rangee.heightForWidth(250), 30 + 6 + 30)
        self.assertEqual(rangee.heightForWidth(100), 4 * 30 + 3 * 6)
        boutons[3].hide()
        self.assertEqual(rangee.heightForWidth(250), 30 + 6 + 30)
        boutons[2].hide()
        self.assertEqual(rangee.heightForWidth(250), 30)

    def test_la_barre_d_actions_se_replie_au_lieu_d_etre_coupee(self):
        """À 1 180 px, la page Échantillons affichait « Dans l'explorat ».

        Un libellé coupé en plein mot est pire que pas de libellé : chaque
        bouton ayant son explication, il peut se réduire à son icône.

        **Le seuil ne se teste pas ici.** Il dépend de la largeur réelle du
        texte, et la plateforme « offscreen » des tests n'a aucune police
        installée : toutes les mesures y sont fausses. Mesuré à la main sur
        la vraie plateforme : tous les libellés jusqu'à 1 280 px, seul le
        principal en dessous, et tout revient en s'élargissant. Ce test
        vérifie le mécanisme, qui lui ne dépend d'aucune police.
        """
        from delugeapp.ui.pages.base import _ActionsCompactes

        win = self.window()
        win.go_to("Samples")
        for _ in range(6):
            _APP.processEvents()
        page = win._pages["Samples"]

        ajusteurs = page.findChildren(_ActionsCompactes)
        self.assertTrue(ajusteurs, "aucune barre d'actions adaptative")
        ajusteur = ajusteurs[0]
        boutons = ajusteur._boutons()
        self.assertGreaterEqual(len(boutons), 4)
        # Les vrais libellés sont ceux que l'ajusteur a mémorisés : sans
        # police, la barre peut déjà s'être repliée, et lire le texte
        # affiché rendrait des chaînes vides.
        ajusteur.ajuster()
        libelles = dict(ajusteur._textes)
        self.assertTrue(all(libelles.values()),
                        "l'ajusteur n'a pas mémorisé les libellés")
        principal = [b for b in boutons if b.objectName() == "Primary"]
        self.assertTrue(principal, "la page n'a pas d'action principale")

        # État 1 : seul le principal parle.
        ajusteur._replier(boutons, 1)
        for bouton in boutons:
            if bouton is principal[0]:
                self.assertTrue(bouton.text())
            else:
                self.assertFalse(bouton.text())
                self.assertIn(libelles[id(bouton)], bouton.toolTip(),
                              "l'infobulle ne nomme plus le bouton")

        # État 2 : plus aucun texte, mais toujours nommables.
        ajusteur._replier(boutons, 2)
        for bouton in boutons:
            self.assertFalse(bouton.text())
            self.assertIn(libelles[id(bouton)], bouton.toolTip())

        # État 0 : tout revient, à l'identique.
        ajusteur._replier(boutons, 0)
        for bouton in boutons:
            self.assertEqual(bouton.text(), libelles[id(bouton)])

    def test_ajuster_la_barre_ne_leve_jamais(self):
        """Même sans police, sans largeur, sans boutons."""
        from delugeapp.ui.pages.base import _ActionsCompactes

        win = self.window()
        for cle in list(win._classes):
            win.go_to(cle)
            for _ in range(3):
                _APP.processEvents()
            for ajusteur in win._pages[cle].findChildren(_ActionsCompactes):
                ajusteur.ajuster()
                ajusteur.ajuster()

    def test_le_nom_reste_toujours_visible(self):
        """Une liste sans nom ne sert à rien, quelle que soit la place."""
        win = self.window()
        for largeur, hauteur in self.TAILLES:
            win.resize(largeur, hauteur)
            for _ in range(4):
                _APP.processEvents()
            for cle in self.LISTES:
                win.go_to(cle)
                for _ in range(4):
                    _APP.processEvents()
                table = win._pages[cle]._table
                self.assertFalse(table.isColumnHidden(0),
                                 "%s à %d px" % (cle, largeur))


class TestChaqueCommandeSExplique(MainWindowCase):
    """Aucune commande ne doit laisser l'utilisateur deviner.

    Mesuré avant d'écrire ``ui/aide.py`` : **102 des 174 commandes
    n'expliquaient rien** (59 %), dont « Supprimer les doublons »,
    « Archiver dans _UNUSED », « Relier automatiquement » et « Restaurer » —
    quatre actions qui écrivent sur la carte.

    Ce test garde le résultat : une commande ajoutée sans explication le
    fait échouer, en la nommant.
    """

    def _toutes_les_pages(self):
        from PyQt6.QtWidgets import QTabWidget

        win = self.window()
        for cle in list(win._classes):
            win.go_to(cle)
            for _ in range(4):
                _APP.processEvents()
            page = win._pages[cle]
            # Les onglets cachés comptent : leurs commandes existent.
            for onglets in page.findChildren(QTabWidget):
                for index in range(onglets.count()):
                    onglets.setCurrentIndex(index)
                    _APP.processEvents()
            yield cle, page

    def test_aucune_commande_muette(self):
        from delugeapp.ui import aide

        muettes = {}
        total = 0
        for cle, page in self._toutes_les_pages():
            restantes = aide.manquantes(page, cle)
            total += 1
            if restantes:
                muettes[cle] = restantes
        self.assertEqual(total, 12, "les douze pages n'ont pas été visitées")
        self.assertEqual(
            muettes, {},
            "commandes sans explication : %s"
            % "; ".join("%s : %s" % (k, ", ".join(v))
                        for k, v in muettes.items()))

    def test_les_actions_qui_ecrivent_le_disent(self):
        """Une action destructrice annonce qu'elle écrit.

        C'est la règle de non-destruction appliquée à l'interface : la
        carte contient des mois de travail, et le moment de l'apprendre
        n'est pas après le clic.
        """
        from delugeapp.ui import aide

        attendu = ("Supprimer les doublons", "Relier automatiquement",
                   "Archiver dans _UNUSED", "Restaurer")
        sante = aide.EXPLICATIONS["Health"]
        for libelle in attendu:
            self.assertIn(libelle, sante, libelle)
            texte = sante[libelle]
            self.assertTrue(
                any(mot in texte for mot in
                    ("Écrit sur la carte", "Déplace des fichiers",
                     "Écrase des fichiers")),
                "« %s » n'annonce pas qu'elle touche à la carte : %s"
                % (libelle, texte))

    def test_aucune_explication_ne_designe_un_fantome(self):
        """Une explication pour une commande disparue trompe le lecteur."""
        from delugeapp.ui import aide

        vues: dict[str, set] = {}
        for cle, page in self._toutes_les_pages():
            trouvees = set()
            from PyQt6.QtWidgets import (QAbstractButton, QComboBox,
                                         QDoubleSpinBox, QLineEdit, QSlider,
                                         QSpinBox)
            for classe in (QAbstractButton, QComboBox, QSlider, QSpinBox,
                           QDoubleSpinBox, QLineEdit):
                for widget in page.findChildren(classe):
                    trouvees.update(aide._cles_du_widget(page, widget))
            vues[cle] = trouvees

        fantomes = []
        for cle, table in aide.EXPLICATIONS.items():
            for libelle in table:
                if libelle not in vues.get(cle, set()):
                    fantomes.append("%s / %s" % (cle, libelle))
        self.assertEqual(fantomes, [],
                         "explications sans commande : %s"
                         % ", ".join(fantomes))

    def test_une_explication_n_est_pas_le_libelle(self):
        """Répéter « Écouter » sous le bouton « Écouter » n'apprend rien."""
        from delugeapp.ui import aide

        for cle, table in aide.EXPLICATIONS.items():
            for libelle, texte in table.items():
                self.assertNotEqual(texte.strip().casefold(),
                                    libelle.strip().casefold(),
                                    "%s / %s" % (cle, libelle))
                self.assertGreater(len(texte), 20,
                                   "%s / %s : trop courte" % (cle, libelle))


class TestMenusEtRaccourcis(MainWindowCase):
    """Chaque entrée de menu et chaque raccourci doit s'actionner.

    La fenêtre principale protège ses actions avec ``_safely``, pas avec
    ``Page.guard`` — ce sont deux remparts distincts, et celui-ci n'était
    pas plus exercé que l'autre.
    """

    def setUp(self):
        super().setUp()
        from PyQt6.QtWidgets import QDialog, QFileDialog, QInputDialog

        self._sorties = {
            "save": QFileDialog.getSaveFileName,
            "open": QFileDialog.getOpenFileName,
            "opens": QFileDialog.getOpenFileNames,
            "dir": QFileDialog.getExistingDirectory,
            "text": QInputDialog.getText,
            "int": QInputDialog.getInt,
            "item": QInputDialog.getItem,
            "exec": QDialog.exec,
        }
        QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
        QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))
        QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")
        QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
        QInputDialog.getInt = staticmethod(lambda *a, **k: (0, False))
        # Outils ▸ Ouvrir un morceau du Deluge… demande lequel.
        QInputDialog.getItem = staticmethod(lambda *a, **k: ("", False))
        QDialog.exec = lambda _self: QDialog.DialogCode.Rejected

    def tearDown(self):
        from PyQt6.QtWidgets import QDialog, QFileDialog, QInputDialog

        s = self._sorties
        QFileDialog.getSaveFileName = s["save"]
        QFileDialog.getOpenFileName = s["open"]
        QFileDialog.getOpenFileNames = s["opens"]
        QFileDialog.getExistingDirectory = s["dir"]
        QInputDialog.getText = s["text"]
        QInputDialog.getInt = s["int"]
        QInputDialog.getItem = s["item"]
        QDialog.exec = s["exec"]
        super().tearDown()

    def test_chaque_entree_de_menu_s_actionne(self):
        from PyQt6.QtWidgets import QMenu

        from delugeapp.ui import tasks

        win = self.window()
        essayees = 0
        for menu in win.menuBar().findChildren(QMenu):
            for action in menu.actions():
                libelle = action.text()
                if action.isSeparator() or not action.isEnabled():
                    continue
                if "Quitter" in libelle:        # fermerait la fenêtre
                    continue
                # Changer de langue ferme la fenêtre pour la rouvrir : son
                # test est dans test_i18n.
                if action in win._language_actions.values():
                    continue
                with self.subTest(menu=libelle):
                    with self.assertNoLogs("delugeapp.ui.mainwindow",
                                           level="ERROR"):
                        action.trigger()
                        _APP.processEvents()
                essayees += 1
        tasks.stop_all(3000)
        self.assertGreaterEqual(essayees, 10,
                                "trop peu d'entrées de menu : %d" % essayees)

    def test_chaque_raccourci_s_actionne(self):
        from delugeapp.ui import tasks

        win = self.window()
        essayes = 0
        for action in win.actions():
            raccourci = action.shortcut().toString()
            if not raccourci:
                continue
            with self.subTest(raccourci=raccourci):
                with self.assertNoLogs("delugeapp.ui.mainwindow",
                                       level="ERROR"):
                    action.trigger()
                    _APP.processEvents()
            essayes += 1
        tasks.stop_all(3000)
        # Ctrl+1..9 pour les pages, plus Espace pour l'écoute.
        self.assertGreaterEqual(essayes, 10,
                                "trop peu de raccourcis : %d" % essayes)

    def test_une_action_de_menu_fautive_reste_absorbee(self):
        """``_safely`` est l'équivalent de ``guard`` pour la fenêtre."""
        win = self.window()

        def boum():
            raise RuntimeError("volontaire")

        with self.assertLogs("delugeapp.ui.mainwindow", level="ERROR"):
            win._safely(boum)
        self.assertIn("Action impossible", win.statusBar().currentMessage())


# --------------------------------------------------------------------------- #
# Aides à la composition et générateurs (13 octobre 2026)
# --------------------------------------------------------------------------- #

def _libelle(bouton) -> str:
    """Le nom d'un bouton, même replié sur son icône.

    Une barre d'actions trop étroite vide le texte de ses boutons et garde
    leur nom dans la propriété ``libelleComplet``. La plateforme
    « offscreen » des tests n'a aucune police : la barre s'y replie dès
    qu'elle est affichée. Lire ``text()`` mesurait donc la largeur d'une
    police absente, pas le nom du bouton.
    """
    return str(bouton.property("libelleComplet") or bouton.text())


def _bouton(page, libelle=None, attribut=None):
    """Le bouton de la page, par son attribut ou son libellé."""
    from PyQt6.QtWidgets import QAbstractButton

    if attribut:
        return getattr(page, attribut)
    # Une barre d'actions trop étroite replie ses boutons en icônes ; le
    # libellé complet reste dans la propriété ``libelleComplet``.
    return next(b for b in page.findChildren(QAbstractButton)
                if libelle in (b.text(), b.property("libelleComplet")))


class TestOutilsDeComposition(PageCase):
    """Chaque test **clique**, comme le fait l'utilisateur."""

    def _page(self):
        from delugeapp.ui.pages.toolbox import ToolboxPage

        return self.open(ToolboxPage)

    def test_les_accords_portent_leur_qualite(self):
        page = self._page()
        noms = [page._chords.item(i, 1).text() for i in range(7)]
        self.assertEqual(noms, ["Do", "Rém", "Mim", "Fa", "Sol", "Lam",
                                "Si°"])
        self.assertIn("MAJOR", page._deluge_scale.text())

    def test_une_gamme_courte_garde_ses_notes(self):
        page = self._page()
        index = [page._scale.itemData(i) for i in range(page._scale.count())
                 ].index("pentatonique mineure")
        page._scale.setCurrentIndex(index)
        page._show_scale()
        self.assertEqual(page._mode_notes.text(), "0, 3, 5, 7, 10")
        self.assertIn("PENTATONIC MINOR", page._deluge_scale.text())

    def test_table_des_synchros(self):
        from delugeapp.ui.pages.toolbox import SYNC_LEVELS

        self.assertIn("double-croche", dict(SYNC_LEVELS)[7])
        self.assertIn("1 mesure", dict(SYNC_LEVELS)[3])


class TestFondreDansLeGenerateur(PageCase):
    """``synthgen.morph`` existait sans commande pour s'en servir."""

    def test_fondre_avec_un_son_de_l_historique(self):
        from delugeapp.ui.pages.generator import GeneratorPage

        page = self.open(GeneratorPage)
        _bouton(page, "Générer").click()
        premier = page._preset
        page._seed.setValue(page._seed.value() + 1)
        _bouton(page, "Générer").click()
        self.assertEqual(len(page._history), 2)
        page._history_list.setCurrentRow(1)          # le premier son
        page._morph_amount.setValue(100)
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            _bouton(page, "Fondre").click()
        # À 100 %, les formes d'onde sont celles du son choisi.
        self.assertEqual(page._preset.sound.osc1.type,
                         premier.sound.osc1.type)
        self.assertEqual(len(page._history), 3)


class TestLeGenerateurRetoucheEtGarde(PageCase):
    """[Générer] tire un autre son, les pads « Retoucher » poussent le son
    affiché, « Garder en générant » retient des aspects, les curseurs
    retouchent, les variantes restent dans le style (13 novembre 2026).

    Mesuré avant : au niveau simple, où la graine est cachée, recliquer
    [Générer] redonnait exactement le même son."""

    def _page(self, niveau="simple"):
        from delugeapp.ui.pages.generator import GeneratorPage

        self.ctx.settings.interface_level = niveau
        page = self.open(GeneratorPage)
        self.messages = []
        page.status.connect(self.messages.append)
        return page

    @staticmethod
    def _pad(page, libelle):
        return next(b for b in page._nudge_buttons
                    if b.property("nudge") == libelle)

    @staticmethod
    def _valeur(page, cle):
        from delugeapp.core import soundedit

        return soundedit.value(page._preset.sound, cle)

    def test_generer_tire_un_autre_son_a_chaque_clic(self):
        page = self._page()
        _bouton(page, "Générer").click()
        premier = page._preset
        _bouton(page, "Générer").click()
        self.assertIsNot(page._preset, premier)
        self.assertNotEqual(page._preset_options.seed,
                            self._seed_de(premier, page))
        self.assertNotEqual(page._preset.sound, premier.sound)
        # La graine affichée est celle du son affiché.
        self.assertEqual(page._seed.value(), page._preset_options.seed)

    def _seed_de(self, preset, page):
        return page._history_meta[id(preset)][0].seed

    def test_une_graine_tapee_refait_le_son(self):
        from PyQt6.QtTest import QTest

        page = self._page("avance")
        _bouton(page, "Générer").click()
        graine, son = page._preset_options.seed, page._preset.sound
        _bouton(page, "Générer").click()
        self.assertNotEqual(page._preset.sound, son)
        page._seed.lineEdit().setText(str(graine))
        QTest.keyClick(page._seed, Qt.Key.Key_Return)
        _APP.processEvents()
        self.assertEqual(page._preset_options.seed, graine)
        self.assertEqual(page._preset.sound, son)

    def test_plus_sombre_garde_le_meme_son(self):
        page = self._page()
        _bouton(page, "Générer").click()
        avant = page._preset
        graine = page._preset_options.seed
        brillance = page._macros["brightness"].value()
        coupure = self._valeur(page, "lpfFrequency")
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            self._pad(page, "Plus sombre").click()
        self.assertIsNot(page._preset, avant)
        self.assertEqual(page._preset_options.seed, graine)
        self.assertEqual(page._preset.sound.name, avant.sound.name)
        self.assertEqual(page._preset.sound.osc1.type, avant.sound.osc1.type)
        self.assertEqual(page._macros["brightness"].value(), brillance - 20)
        self.assertLessEqual(self._valeur(page, "lpfFrequency"), coupure)
        self.assertIn("Plus sombre", page._history_list.item(0).text())
        self.assertTrue(self.messages[-1].startswith("Plus sombre"))

    def test_un_pad_en_butee_le_dit(self):
        page = self._page()
        page._macros["brightness"].setValue(100)
        _bouton(page, "Générer").click()
        historique = len(page._history)
        self._pad(page, "Plus brillant").click()
        self.assertEqual(len(page._history), historique)
        self.assertIn("déjà en butée", self.messages[-1])

    def test_un_son_venu_de_la_carte_eteint_les_pads(self):
        from delugeapp.core.model import SynthPreset

        page = self._page()
        self.assertFalse(self._pad(page, "Plus sale").isEnabled())
        page.start_from(SynthPreset.load(self.root / "SYNTHS" / "BASSE.XML"))
        self.assertFalse(self._pad(page, "Plus sale").isEnabled())
        self.assertIn("ne vient pas du générateur", page._nudge_hint.text())
        _bouton(page, "Générer").click()
        self.assertTrue(self._pad(page, "Plus sale").isEnabled())

    def test_garder_le_filtre_et_les_enveloppes(self):
        page = self._page("avance")
        _bouton(page, "Générer").click()
        avant = page._preset.sound
        page._keep_buttons["filtre"].click()
        page._keep_buttons["enveloppes"].click()
        _bouton(page, "Générer").click()
        apres = page._preset.sound
        self.assertNotEqual(page._preset_options.seed,
                            self._seed_de(page._history[1], page))
        for cle in ("lpfFrequency", "lpfResonance"):
            self.assertEqual(apres.display(cle), avant.display(cle), cle)
        self.assertEqual(apres.lpf_mode, avant.lpf_mode)
        self.assertEqual((apres.env1.attack, apres.env1.decay,
                          apres.env1.sustain, apres.env1.release),
                         (avant.env1.attack, avant.env1.decay,
                          avant.env1.sustain, avant.env1.release))
        self.assertIn("gardés : filtre, enveloppes", self.messages[-1])
        # Éteints, ils suivent de nouveau la graine.
        page._keep_buttons["filtre"].click()
        page._keep_buttons["enveloppes"].click()
        self.assertEqual(page._kept_facets(), [])

    def test_un_curseur_retouche_le_son_affiche(self):
        from PyQt6.QtTest import QTest

        from delugeapp.ui.pages.generator import SLIDER_DELAY_MS

        page = self._page("avance")
        _bouton(page, "Générer").click()
        graine = page._preset_options.seed
        historique = len(page._history)
        espace = page._macros["space"]
        espace.setFocus()
        QTest.keyClick(espace, Qt.Key.Key_PageUp)
        QTest.keyClick(espace, Qt.Key.Key_PageUp)
        _pump(SLIDER_DELAY_MS + 150)
        self.assertEqual(len(page._history), historique + 1)
        self.assertEqual(page._preset_options.seed, graine)
        self.assertAlmostEqual(page._preset_options.space,
                               espace.value() / 100.0)
        self.assertIn("Espace %d" % espace.value(),
                      page._history_list.item(0).text())

    def test_les_variantes_restent_dans_le_style(self):
        from delugeapp.core import synthgen

        page = self._page()
        _bouton(page, "Générer").click()
        genre = page._preset_options.genre
        _bouton(page, "Produire 8 variantes").click()
        self.assertEqual(page._variation_list.count(), 8)
        attendus = set(synthgen.FACET_LABELS.values()) | set(synthgen.NUDGES)
        libelles = [page._variation_list.item(i).text().split(".  ", 1)[1]
                    for i in range(8)]
        self.assertTrue(set(libelles) <= attendus, libelles)
        rang = next(i for i, l in enumerate(libelles) if l.startswith("Plus"))
        cle, _sens = synthgen.NUDGES[libelles[rang]]
        avant = page._macros[cle].value()
        liste = page._variation_list
        liste.setCurrentRow(rang)
        # QTest.mouseDClick n'arrive pas à la liste sous la plateforme
        # « offscreen » (vérifié) : le signal du double-clic, comme ailleurs.
        liste.itemDoubleClicked.emit(liste.item(rang))
        _APP.processEvents()
        self.assertNotEqual(page._macros[cle].value(), avant)
        self.assertEqual(page._preset_options.genre, genre)
        self.assertIn(libelles[rang], page._history_list.item(0).text())

    def test_une_retouche_a_la_main_survit_aux_pads(self):
        from unittest import mock

        from delugeapp.core import synthgen
        from delugeapp.ui.widgets.soundeditor import SoundEditorDialog

        page = self._page("avance")
        _bouton(page, "Générer").click()
        options = page._preset_options
        with mock.patch.object(SoundEditorDialog, "exec",
                               _exec_avec_retouche):
            page._edit_button.click()
        self.assertTrue(page._preset_edited)
        self._pad(page, "Plus sombre").click()
        self.assertTrue(page._preset_edited)
        # Le filtre ouvert à fond l'est resté, d'autant de crans.
        sombre = synthgen.generate(synthgen.nudged(options, "Plus sombre"))
        self.assertGreater(self._valeur(page, "lpfFrequency"),
                           sombre.sound.display("lpfFrequency"))


class TestAuditDUsageReel(MainWindowCase):
    """Ce que l'audit sur la carte de l'utilisateur a montré (14 octobre)."""

    def _compte_rafraichissements(self, page):
        appels = []
        vrai = page._refresh

        def compte():
            appels.append(1)
            return vrai()

        page._refresh = compte
        return appels

    def test_une_page_ne_se_rafraichit_qu_une_fois_par_visite(self):
        """Elle se rafraîchissait deux fois : par son ``showEvent`` puis par
        ``go_to``. Le tableau de bord payait deux diagnostics de santé."""
        win = self.window()
        win.go_to("Synths")
        _pump(50)
        win.go_to("Dashboard")
        _pump(50)
        tableau = win._pages["Dashboard"]
        appels = self._compte_rafraichissements(tableau)
        win.go_to("Synths")
        win.go_to("Dashboard")
        _pump(50)
        self.assertEqual(len(appels), 1)
        # Déjà affichée, elle se rafraîchit quand même sur demande.
        win.go_to("Dashboard")
        self.assertEqual(len(appels), 2)

    def _reparer_hors_application(self):
        """Le preset cassé est réparé, comme par une autre session."""
        import os

        chemin = self.root / "SYNTHS" / "CASSE.XML"
        preset = SynthPreset.load(chemin)
        preset.sound.osc1.file_name = "SAMPLES/DRUMS/Kick/k.wav"
        preset.save(chemin, backup=False)
        plus_tard = chemin.stat().st_mtime + 10
        os.utime(chemin, (plus_tard, plus_tard))

    def _attendre_l_analyse(self, win):
        import time

        page = win._pages["Dashboard"]
        for _ in range(300):
            _pump(20)
            if page._worker is None:
                break
            time.sleep(0.01)

    def test_l_index_se_met_a_jour_au_demarrage(self):
        self.assertTrue(self.lib.missing_links())
        self._reparer_hors_application()
        messages = []
        win = self.mw.MainWindow(self.ctx)
        win.statusBar().messageChanged.connect(messages.append)
        self.shown(win, 1200, 800)
        _pump(300)
        self._attendre_l_analyse(win)
        self.assertEqual(self.lib.missing_links(), [])
        self.assertTrue(any("Index à jour : 1 fichier" in m
                            for m in messages), messages)

    def test_l_espace_d_un_dossier_n_est_pas_celui_d_une_carte(self):
        """Une copie dans un dossier affichait l'espace du disque entier
        (474,7 Gio) comme celui de la carte."""
        from pathlib import Path as Chemin

        self.assertFalse(self.sd.is_volume)
        self.assertTrue(sdcard.SDCard(Chemin(Chemin.cwd().anchor)).is_volume)
        win = self.window()
        tableau = win._pages["Dashboard"]
        self.assertEqual(tableau._tiles["space"]._label.text(),
                         "Libre sur le disque")
        self.assertIn("Copie dans un dossier", tableau._card_detail.text())
        self.assertIn("sur le disque", win._space.text())

    def test_le_reglage_coupe_la_mise_a_jour(self):
        self._reparer_hors_application()
        self.ctx.settings.index_on_start = False
        win = self.window()
        self._attendre_l_analyse(win)
        self.assertTrue(self.lib.missing_links())


class TestAutreSonDuKit(PageCase):
    """Remplacer un son d'un kit généré sans tout reconstruire."""

    def _page_avec_kit(self):
        from delugeapp.ui.pages.generator import GeneratorPage

        page = self.open(GeneratorPage)
        _bouton(page, "Construire le kit").click()
        self.assertTrue(page._kit.rows)
        return page

    def test_seule_la_rangee_choisie_change(self):
        page = self._page_avec_kit()
        noms = [r.name for r in page._kit.rows]
        self.assertIn("KICK", noms)
        index = noms.index("KICK")
        avant = [r.file_name for r in page._kit.rows]
        page._kit_result.setCurrentRow(index)
        messages = []
        page.status.connect(messages.append)
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            _bouton(page, "Autre son").click()
        apres = [r.file_name for r in page._kit.rows]
        self.assertNotEqual(apres[index], avant[index])
        self.assertEqual([f for i, f in enumerate(apres) if i != index],
                         [f for i, f in enumerate(avant) if i != index])
        self.assertIn(apres[index].rsplit("/", 1)[-1],
                      page._kit_result.item(index).text())
        # La carte factice n'a que deux grosses caisses : la suivante est
        # refusée plutôt que de revenir à la première.
        _bouton(page, "Autre son").click()
        self.assertIn("pas d'autre son", messages[-1])
        self.assertEqual(page._kit.rows[index].file_name, apres[index])

    def test_sans_rangee_choisie_on_le_dit(self):
        page = self._page_avec_kit()
        page._kit_result.setCurrentRow(-1)
        messages = []
        page.status.connect(messages.append)
        _bouton(page, "Autre son").click()
        self.assertIn("Choisissez d'abord une rangée", messages[-1])


def _choisir_le_dernier(dialogue):
    """Remplace ``exec`` du choix d'échantillon : l'utilisateur écoute le
    dernier son de la liste, puis le prend."""
    from PyQt6.QtWidgets import QDialog

    dialogue._list.setCurrentRow(dialogue._list.count() - 1)
    dialogue._use_button.click()
    return QDialog.DialogCode.Accepted


class TestLesRangeesDuKitAuChoix(PageCase):
    """Les rangées voulues, et l'échantillon d'une rangée choisi à l'oreille
    (13 novembre 2026)."""

    def _page(self):
        from PyQt6.QtWidgets import QTabWidget

        from delugeapp.ui.pages.generator import GeneratorPage

        page = self.open(GeneratorPage)
        page.findChild(QTabWidget).setCurrentIndex(1)
        self.messages = []
        page.status.connect(self.messages.append)
        return page

    def test_les_rangees_du_genre_et_celles_qu_on_allume(self):
        page = self._page()
        # La carte du test n'a que des grosses caisses et des caisses
        # claires : les autres rôles s'éteignent.
        self.assertTrue(page._kit_roles["Kick"].isEnabled())
        self.assertFalse(page._kit_roles["Cowbell"].isEnabled())
        self.assertTrue(page._kit_roles["Kick"].isChecked())
        page._kit_roles["Snare"].click()
        self.assertFalse(page._kit_roles["Snare"].isChecked())
        _bouton(page, "Construire le kit").click()
        self.assertEqual([r.name for r in page._kit.rows], ["KICK"])
        # Plus rien d'allumé : on le dit, rien ne se construit.
        page._kit_roles["Kick"].click()
        _bouton(page, "Construire le kit").click()
        self.assertEqual(self.messages[-1], "Allumez au moins une rangée.")
        _bouton(page, "Celles du genre").click()
        self.assertTrue(page._kit_roles["Kick"].isChecked())
        self.assertTrue(page._kit_roles["Snare"].isChecked())

    def test_choisir_l_echantillon_d_une_rangee(self):
        from unittest import mock

        from delugeapp.ui.rowsampledialog import RowSampleDialog

        page = self._page()
        _bouton(page, "Construire le kit").click()
        rang = [r.name for r in page._kit.rows].index("KICK")
        avant = page._kit.rows[rang].file_name
        page._kit_result.setCurrentRow(rang)
        joues = []
        lecteur = _FauxLecteur()
        lecteur.play_file = lambda chemin, loop=False: joues.append(chemin)
        self.ctx.player = lecteur
        with mock.patch.object(RowSampleDialog, "exec", _choisir_le_dernier):
            _bouton(page, "Choisir l'échantillon…").click()
        apres = page._kit.rows[rang].file_name
        self.assertNotEqual(apres, avant)
        self.assertIn(apres.rsplit("/", 1)[-1],
                      page._kit_result.item(rang).text())
        # Choisir un son le joue, sur la carte.
        self.assertTrue(joues)
        self.assertTrue(str(joues[-1]).endswith(apres.rsplit("/", 1)[-1]))

    def test_rien_a_choisir_on_le_dit(self):
        page = self._page()
        _bouton(page, "Construire le kit").click()
        rang = [r.name for r in page._kit.rows].index("SNARE")
        page._kit_result.setCurrentRow(rang)
        _bouton(page, "Choisir l'échantillon…").click()
        self.assertIn("pas d'autre son", self.messages[-1])


class TestVarierDansLeGenerateur(MainWindowCase):
    """La page Presets annonçait ce passage ; il n'existait pas."""

    def test_un_preset_de_la_carte_devient_le_point_de_depart(self):
        win = self.window()
        win.go_to("Synths")
        _APP.processEvents()
        synths = win._pages["Synths"]
        synths._table.selectRow(0)
        _APP.processEvents()
        attendu = synths._preset.sound.name
        _bouton(synths, "Varier dans le générateur").click()
        _APP.processEvents()
        generateur = win._pages.get("Generator")
        self.assertIsNotNone(generateur)
        self.assertIs(win._stack.currentWidget(), generateur)
        self.assertEqual(generateur._preset.sound.name, attendu)
        # Muter part bien de lui.
        _bouton(generateur, "Muter").click()
        self.assertEqual(len(generateur._history), 2)


# --------------------------------------------------------------------------- #
# La façade : refonte graphique d'après le guide (14 octobre 2026)
# --------------------------------------------------------------------------- #

class TestLesPolicesSelonLeSysteme(unittest.TestCase):
    """Une famille absente coûte 100 à 170 ms au démarrage (journal macOS de
    GitHub) : chaque système reçoit des polices qu'il a."""

    def test_chaque_systeme_a_les_siennes(self):
        import sys

        self.assertEqual(theme.fonts_for("win32"), ("Segoe UI", "Consolas"))
        self.assertEqual(theme.fonts_for("darwin"), ("Helvetica Neue",
                                                     "Menlo"))
        self.assertEqual(theme.fonts_for("linux"), ("DejaVu Sans",
                                                    "DejaVu Sans Mono"))
        self.assertEqual((theme.FONT_UI, theme.FONT_MONO),
                         theme.fonts_for(sys.platform))
        self.assertIn("Segoe UI" if sys.platform.startswith("win")
                      else theme.FONT_UI, theme.qss(theme.GOLD))


class TestLaFacadeTheme(unittest.TestCase):
    """La partie colorée du thème, et les teintes nouvelles."""

    SEUIL = 4.5

    #: Les couleurs de page, et celles que l'utilisateur peut choisir pour la
    #: façade dans les réglages.
    TEINTES = (list(theme.PAGE_COLORS.values())
               + [theme.GOLD, "#28C4E0", "#2FD3A6", "#FFC400", "#F04FA8",
                  "#6B5CE7"])

    def test_la_partie_coloree_se_construit_pour_chaque_teinte(self):
        """Chaque page pose sur elle-même la partie colorée : aucune teinte
        ne doit la casser, et la teinte doit y figurer."""
        for teinte in self.TEINTES:
            with self.subTest(teinte=teinte):
                with self.assertNoLogs("delugeapp.ui.theme", level="ERROR"):
                    feuille = theme.accent_qss(teinte)
                self.assertGreater(len(feuille), 3000)
                self.assertNotIn("${", feuille)
                self.assertIn(teinte.upper(), feuille.upper())

    def test_la_partie_coloree_porte_tous_les_etats(self):
        """Qt fait gagner la feuille d'un parent sur celle de l'application,
        quelle que soit la spécificité : si la page fixait le fond d'un
        bouton sans fixer celui du bouton désactivé, un bouton éteint
        garderait le fond vif de la page."""
        feuille = theme.accent_qss(theme.PAD_CYAN)
        for selecteur in ("QPushButton:disabled", "QPushButton#Primary:disabled",
                          "QPushButton:hover", "QPushButton:pressed",
                          "QPushButton:checked", "QCheckBox::indicator:checked",
                          "QTabBar::tab:selected", "QComboBox:disabled"):
            with self.subTest(selecteur=selecteur):
                self.assertIn(selecteur, feuille)

    def test_un_bouton_allume_se_lit_de_haut_en_bas(self):
        """Mesuré : le bas du bouton violet tombait à 4,43, le haut du
        bouton indigo à 4,42."""
        for teinte in self.TEINTES:
            haut, bas, encre = theme.lit_fill(teinte)
            with self.subTest(teinte=teinte):
                self.assertGreaterEqual(theme.contrast(encre, haut), self.SEUIL)
                self.assertGreaterEqual(theme.contrast(encre, bas), self.SEUIL)

    def test_les_textes_de_la_facade_se_lisent(self):
        paires = {
            "texte secondaire sur la façade": (theme.TEXT_SOFT, theme.CHROME),
            "texte principal sur la façade": (theme.PAD_WHITE, theme.CHROME),
            "étiquette de l'écran": (theme.OLED_DIM, theme.OLED_BG),
            "ligne de l'écran": (theme.OLED_HI, theme.OLED_BG),
        }
        for nom, (texte, fond) in paires.items():
            with self.subTest(paire=nom):
                self.assertGreaterEqual(theme.contrast(texte, fond), self.SEUIL)


class TestLaFacadeDessins(WidgetCase):
    """Le treillis et les pads du guide, tracés au QPainter."""

    def test_le_treillis_est_deterministe(self):
        """Une même graine donne le même dessin : une page garde son visage
        d'un affichage à l'autre."""
        from delugeapp.ui import art

        art.clear_cache()
        premier = art.circuit(320, 80, theme.PAD_CYAN, 7).toImage()
        art.clear_cache()
        second = art.circuit(320, 80, theme.PAD_CYAN, 7).toImage()
        self.assertEqual(premier, second)
        autre = art.circuit(320, 80, theme.PAD_CYAN, 8).toImage()
        self.assertNotEqual(premier, autre)

    def test_le_treillis_est_garde_en_cache(self):
        from delugeapp.ui import art

        art.clear_cache()
        a = art.circuit(200, 60, theme.PAD_GREEN, 3)
        b = art.circuit(200, 60, theme.PAD_GREEN, 3)
        self.assertIs(a, b)
        self.assertEqual(art.cache_size(), 1)

    def test_le_treillis_dessine_quelque_chose(self):
        from delugeapp.ui import art

        image = art.circuit(300, 90, theme.PAD_MAGENTA, 11,
                            fade=(0.0, 0.0)).toImage()
        allumes = sum(1 for y in range(0, image.height(), 3)
                      for x in range(0, image.width(), 3)
                      if image.pixelColor(x, y).alpha() > 0)
        self.assertGreater(allumes, 200)

    def test_la_couleur_de_la_page_domine(self):
        """La règle du guide : huit teintes à parts égales font guirlande."""
        from delugeapp.ui import art

        palette = art.palette_for(theme.PAD_BLUE)
        self.assertEqual(palette.count(theme.PAD_BLUE), 5)
        self.assertGreater(palette.count(theme.PAD_BLUE),
                           len(palette) - palette.count(theme.PAD_BLUE))


class TestLaFacadeWidgets(WidgetCase):
    """Les pièces nouvelles : anneau, jauge, emblème, titres, grilles."""

    def test_l_anneau_lit_la_note_ecrite(self):
        anneau = self.shown(common.ScoreRing(size=80), 80, 80)
        anneau.setText("83")
        self.assertEqual(anneau.score(), 83)
        anneau.setText("—")
        self.assertIsNone(anneau.score())
        anneau.set_color(theme.PAD_GREEN)
        self.assertEqual(anneau.color(), theme.PAD_GREEN)
        anneau.repaint()

    def test_la_jauge_allume_en_proportion(self):
        jauge = self.shown(common.SegmentMeter(segments=20), 300, 12)
        jauge.set_value(0, 100)
        self.assertEqual(jauge.lit(), 0)
        jauge.set_value(1, 1000)
        self.assertEqual(jauge.lit(), 1, "une valeur non nulle se voit")
        jauge.set_value(50, 100)
        self.assertEqual(jauge.lit(), 10)
        jauge.set_value(500, 100)
        self.assertEqual(jauge.lit(), 20)

    def test_l_embleme_ne_joue_que_visible(self):
        """Une page cachée ne doit rien coûter."""
        embleme = common.PadEmblem(theme.PAD_CYAN, "samples")
        self.assertFalse(embleme.is_running())
        self.shown(embleme, 140, 140)
        self.assertTrue(embleme.is_running())
        embleme._tick()
        embleme.hide()
        self.assertFalse(embleme.is_running())

    def test_le_titre_de_section_tient_sur_une_ligne(self):
        titre = self.shown(common.SectionTitle("Essai"), 300, 40)
        self.assertEqual(titre.height(), common.SECTION_HEIGHT)
        titre.set_color(theme.PAD_ORANGE)
        titre.repaint()

    def test_la_grille_passe_sur_deux_colonnes_quand_la_place_manque(self):
        from PyQt6.QtWidgets import QGridLayout

        hote = QWidget()
        grille = QGridLayout(hote)
        tuiles = [QLabel(str(i)) for i in range(6)]
        adaptative = common.GrilleAdaptative(hote, grille, tuiles, 3, 2, 900)
        self.shown(hote, 1000, 200)
        self.assertEqual(adaptative.colonnes(), 3)
        hote.resize(700, 200)
        _APP.processEvents()
        self.assertEqual(adaptative.colonnes(), 2)
        self.assertEqual(grille.getItemPosition(grille.indexOf(tuiles[5])),
                         (2, 1, 1, 1))
        hote.resize(1000, 200)
        _APP.processEvents()
        self.assertEqual(adaptative.colonnes(), 3, "la place revenue, tout revient")

    def test_la_rangee_s_empile_quand_la_place_manque(self):
        from PyQt6.QtWidgets import QHBoxLayout

        hote = QWidget()
        rangee = QHBoxLayout(hote)
        rangee.addWidget(QLabel("santé"))
        rangee.addWidget(QLabel("actions"))
        adaptative = common.RangeeAdaptative(hote, rangee, 880)
        self.shown(hote, 1000, 200)
        self.assertFalse(adaptative.empilee())
        hote.resize(600, 200)
        _APP.processEvents()
        self.assertTrue(adaptative.empilee())

    def test_une_categorie_porte_sa_pastille(self):
        """Comme la couleur d'un clip sur la machine : une pastille devant le
        texte, rien quand la valeur est vide."""
        from PyQt6.QtCore import Qt as _Qt
        from PyQt6.QtGui import QPixmap

        colonnes = [("Nom", lambda r: r["nom"], 120, _Qt.AlignmentFlag.AlignLeft),
                    ("Catégorie", lambda r: r["cat"], 100,
                     _Qt.AlignmentFlag.AlignLeft, None,
                     lambda v: theme.category_color(v) if v else "")]
        modele = common.RowTableModel(colonnes, [{"nom": "a", "cat": "Bass"},
                                                 {"nom": "b", "cat": ""}])
        role = _Qt.ItemDataRole.DecorationRole
        pastille = modele.data(modele.index(0, 1), role)
        self.assertIsInstance(pastille, QPixmap)
        self.assertIsNone(modele.data(modele.index(1, 1), role))
        self.assertIsNone(modele.data(modele.index(0, 0), role),
                          "une colonne sans pastille n'en montre pas")
        self.assertEqual(modele.data(modele.index(0, 1)), "Bass",
                         "le texte reste celui de la catégorie")

    def test_un_halo_s_eteint_avec_son_bouton(self):
        """Un bouton désactivé qui rayonnerait promettrait un clic qu'il
        refuse."""
        from PyQt6.QtWidgets import QPushButton

        bouton = self.shown(QPushButton("Allumé"), 120, 40)
        effet = common.glow(bouton, theme.PAD_MINT)
        self.assertTrue(effet.isEnabled())
        bouton.setEnabled(False)
        self.assertFalse(effet.isEnabled())
        bouton.setEnabled(True)
        self.assertTrue(effet.isEnabled())


class TestLaFacadePages(PageCase):
    """Chaque page porte sa couleur, jusque dans ses contrôles."""

    def _pages(self):
        from delugeapp.ui.pages.generator import GeneratorPage
        from delugeapp.ui.pages.health import HealthPage
        from delugeapp.ui.pages.samples import SamplesPage
        from delugeapp.ui.pages.synths import SynthsPage

        return (SamplesPage, SynthsPage, GeneratorPage, HealthPage)

    def test_chaque_page_pose_sa_couleur(self):
        for cls in self._pages():
            page = self.open(cls)
            with self.subTest(page=cls.__name__):
                self.assertIn(page.color.upper(), page.styleSheet().upper())

    def test_le_bouton_principal_rayonne_de_la_couleur_de_la_page(self):
        from PyQt6.QtWidgets import QGraphicsDropShadowEffect, QPushButton

        for cls in self._pages():
            page = self.open(cls)
            principaux = [b for b in page.findChildren(QPushButton)
                          if b.objectName() == "Primary"]
            with self.subTest(page=cls.__name__):
                self.assertTrue(principaux, "aucun bouton principal")
                for bouton in principaux:
                    effet = bouton.graphicsEffect()
                    self.assertIsInstance(effet, QGraphicsDropShadowEffect)
                    self.assertEqual(effet.color().name().upper(),
                                     page.color.upper())

    def test_les_traces_prennent_la_couleur_de_la_page(self):
        """Une forme d'onde dorée sur la page cyan parlait d'un autre écran."""
        from delugeapp.ui.pages.samples import SamplesPage
        from delugeapp.ui.pages.synths import SynthsPage

        echantillons = self.open(SamplesPage)
        self.assertEqual(echantillons._wave.accent(), echantillons.color)
        presets = self.open(SynthsPage)
        self.assertEqual(presets._env1.accent(), presets.color)
        self.assertEqual(presets._filter.accent(), presets.color)
        self.assertEqual(presets._spectrum.accent(), presets.color)

    def test_l_en_tete_est_une_ouverture_de_partie(self):
        from delugeapp.ui.pages.base import PageHero
        from delugeapp.ui.pages.kits import KitsPage

        page = self.open(KitsPage)
        entetes = page.findChildren(PageHero)
        self.assertEqual(len(entetes), 1)
        entete = entetes[0]
        self.assertEqual(entete.color(), page.color)
        self.assertEqual(entete.heading.text(), "Kits")
        entete.repaint()

    def test_la_barre_d_actions_se_replie_des_le_premier_affichage(self):
        """Mesuré à 980 px : six boutons coupés en plein mot, ajusteur à
        l'état 0. Il ne comptait que les boutons *visibles* ; or la première
        taille arrive avant que la page ait montré ses enfants, et si la
        fenêtre ne change plus de taille, rien ne le réveillait.

        Le test n'appelle pas ``ajuster`` : il vérifie que l'affichage seul
        suffit à le faire tourner, boutons compris."""
        from delugeapp.ui.pages.base import page_header, tool_button

        hote, actions = page_header("Essai", "sous-titre", theme.PAD_CYAN,
                                    "samples")
        for libelle in ("Un", "Deux", "Trois", "Quatre"):
            actions.addWidget(tool_button(libelle, "play"))
        ajusteur = hote._actions_compactes
        self.assertEqual(ajusteur._textes, {})
        self.shown(hote, 500, 80)
        self.assertEqual(sorted(ajusteur._textes.values()),
                         sorted(["Un", "Deux", "Trois", "Quatre"]))

    def test_la_repartition_ne_recouvre_plus_les_dossiers(self):
        """Le libellé élidé avait une politique « ignorée » : la disposition
        lui donnait zéro pixel, et la jauge se dessinait sur le nom."""
        from delugeapp.ui.pages.dashboard import DashboardPage

        # La répartition est un détail du mode avancé.
        self.ctx.settings.interface_level = "avance"
        page = self.open(DashboardPage)
        page._fill_folders()
        _APP.processEvents()
        jauges = page.findChildren(common.SegmentMeter)
        self.assertTrue(jauges, "aucune jauge de répartition")
        for jauge in jauges:
            rangee = jauge.parentWidget()
            libelle = next(w for w in rangee.findChildren(common.ElidedLabel))
            self.assertGreaterEqual(jauge.geometry().left(),
                                    libelle.geometry().right(),
                                    "la jauge recouvre le nom du dossier")

    def test_la_phrase_de_la_carte_se_replie(self):
        """Sans retour à la ligne, elle imposait 900 px au tableau de bord."""
        from delugeapp.ui.pages.dashboard import DashboardPage

        page = self.open(DashboardPage)
        self.assertTrue(page._card_detail.wordWrap())


class TestLaFacadeFenetre(MainWindowCase):
    """La barre du haut, la colonne de pads et l'écran."""

    def test_les_menus_vivent_dans_la_barre_du_haut(self):
        win = self.window()
        barre = win.menuBar()
        self.assertIs(barre, win._menubar)
        parent = barre.parentWidget()
        self.assertEqual(parent.objectName(), "Header",
                         "la barre de menus n'est pas dans la façade")

    def test_cliquer_un_pad_mene_a_sa_page_et_l_allume(self):
        win = self.window()
        pad = win._buttons["Kits"]
        pad.click()
        _pump(320)
        self.assertIs(win._stack.currentWidget(), win._pages["Kits"])
        self.assertTrue(pad.isChecked())
        self.assertAlmostEqual(pad.light(), 1.0, places=2)
        self.assertAlmostEqual(win._buttons["Dashboard"].light(), 0.0,
                               places=2)
        self.assertEqual(win._accent_strip.color(), theme.page_color("Kits"))

    def test_l_ecran_montre_la_carte(self):
        win = self.window()
        etiquette, ligne, ton = win._card_button.display()
        self.assertEqual(ligne, self.root.name.upper())
        self.assertTrue(etiquette.startswith("CARTE"))
        self.assertEqual(ton, "hi")

    def test_l_ecran_reprend_les_messages(self):
        """Comme la machine : un message passe sur l'écran, puis s'efface."""
        win = self.window()
        win.statusBar().showMessage("Index à jour.", 3000)
        self.assertEqual(win._card_button.message(), "Index à jour.")
        win.statusBar().clearMessage()
        self.assertEqual(win._card_button.message(), "")

    def test_un_long_message_defile(self):
        win = self.window()
        win._card_button.set_preferred_width(160)
        win.statusBar().showMessage("x" * 300)
        self.assertTrue(win._card_button._defilement.isActive())
        win._card_button._defiler()
        self.assertGreater(win._card_button._decalage, 0)

    def test_cliquer_l_ecran_mene_aux_reglages(self):
        win = self.window()
        win._card_button.click()
        _APP.processEvents()
        self.assertIs(win._stack.currentWidget(), win._pages["Settings"])

    def test_sans_carte_l_ecran_invite_a_la_choisir(self):
        win = self.window()
        win.ctx.settings.sd_path = ""
        win.ctx.sd = None
        win._refresh_header()
        etiquette, ligne, ton = win._card_button.display()
        self.assertEqual((etiquette, ton), ("AUCUNE CARTE", "warn"))
        self.assertIn("Aucune carte", win._card_button.text())

    def test_la_barre_du_haut_se_resserre(self):
        """À 980 px, la barre complète demandait 1 100 px.

        Les menus passent avant l'écran et la recherche : avec le menu
        Langue, « Aide » sortait de la barre en français, à 980 px comme à
        1 360 px, sans que rien ne le montre.

        La plateforme des tests n'a aucune police : ses menus mesurent le
        double de la réalité. Le test vérifie donc la règle — les menus
        tiennent, ou l'écran et la recherche ont cédé tout ce qu'ils
        pouvaient. La mesure avec de vraies polices (304 px de menus en
        français, 280 en anglais) a été faite sur la vraie plateforme.
        """
        win = self.window()
        for largeur in (980, 1180, 1360):
            win.resize(largeur, 800)
            _APP.processEvents()
            barre = win.menuBar()
            if barre.width() < barre.sizeHint().width():
                self.assertEqual(
                    (win._card_button.sizeHint().width(),
                     win._search.width()),
                    (self.mw.HEADER_SCREEN_MIN, self.mw.HEADER_SEARCH_MIN),
                    "menus coupés à %d px sans que l'écran et la recherche "
                    "aient tout cédé" % largeur)
        win._fit_header(980)
        self.assertTrue(win._wordmark.is_compact())
        self.assertLessEqual(win._card_button.sizeHint().width(), 196)
        self.assertGreaterEqual(win._card_button.sizeHint().width(),
                                self.mw.HEADER_SCREEN_MIN)
        # Assez large pour tout, même avec les menus démesurés de la
        # plateforme des tests : l'écran retrouve sa pleine largeur.
        win._fit_header(2400)
        self.assertFalse(win._wordmark.is_compact())
        self.assertEqual(win._card_button.sizeHint().width(), 330)

    def test_la_pastille_du_deluge_reste_eteinte_sans_machine(self):
        win = self.window()
        win._refresh_deluge_chip()
        couleur, allumee = win._deluge_chip.state()
        self.assertFalse(allumee)
        self.assertEqual(couleur, theme.GREY)

    def test_cliquer_la_pastille_sans_machine_mene_aux_reglages(self):
        from delugeapp.core import midiport

        if not midiport.available():
            self.skipTest("MIDI indisponible : la pastille est cachée")
        win = self.window()
        win._deluge_chip.click()
        _APP.processEvents()
        self.assertIs(win._stack.currentWidget(), win._pages["Settings"])

    def test_replier_la_colonne_garde_les_pads(self):
        win = self.window()
        win._fold_button.click()
        _APP.processEvents()
        self.assertEqual(win._rail.width(), self.mw.RAIL_NARROW)
        for bouton in win._buttons.values():
            self.assertEqual(bouton.text(), "")
            bouton.repaint()
        win._fold_button.click()
        _APP.processEvents()
        self.assertEqual(win._rail.width(), self.mw.RAIL_WIDE)

    def test_la_touche_lecture_s_eteint_sans_lecteur(self):
        win = self.window()
        win._tick()
        couleur, allumee = win._play_button.state()
        self.assertFalse(allumee)


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestMorceauxDepuisLesOutils(MainWindowCase):
    """Chaque outil de création mène au morceau de l'atelier, qui l'écrit
    pour le Deluge — en **cliquant** dans la vraie fenêtre, sur la carte
    jetable du test.

    Le nom est donné par ``QInputDialog.getText`` et le plan confirmé par
    ``QMessageBox.question``, tous deux remplacés le temps du clic.
    """

    def _clic(self, bouton, nom="Essai", reponse=None):
        """Clique en répondant ``nom`` puis ``reponse`` aux deux questions."""
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog, QMessageBox

        reponse = reponse or QMessageBox.StandardButton.Yes
        with mock.patch.object(QInputDialog, "getText",
                               return_value=(nom, bool(nom))) as texte, \
                mock.patch.object(QMessageBox, "question",
                                  return_value=reponse) as question:
            with self.assertNoLogs("delugeapp.ui", level="ERROR"):
                bouton.click()
                _APP.processEvents()
        return texte, question

    def _morceau(self, nom="Essai"):
        chemin = self.root / "SONGS" / f"{nom}.XML"
        self.assertTrue(chemin.is_file(), "aucun morceau écrit")
        return Song.load(chemin), dxml.load(chemin).root

    def _page(self, win, cle):
        win.go_to(cle)
        _APP.processEvents()
        return win._pages[cle]

    def _atelier(self, win):
        page = self._page(win, "Atelier")
        self.messages = []
        self.ecrits = []
        page.status.connect(self.messages.append)
        page.songWritten.connect(self.ecrits.append)
        return page

    def _composer(self, atelier, genre="techno"):
        atelier._genre_buttons[genre].click()
        atelier._compose_button.click()
        _APP.processEvents()
        self.assertIsNotNone(atelier._project)
        return atelier._project

    def _choisir_ligne(self, page, nom):
        modele = page._table.model()
        ligne = next(r for r in range(modele.rowCount())
                     if modele.index(r, 0).data() == nom)
        page._table.selectRow(ligne)
        _APP.processEvents()

    def test_le_morceau_compose_s_ecrit(self):
        win = self.window()
        atelier = self._atelier(win)
        self._composer(atelier)
        self._clic(atelier._write_button)
        song, root = self._morceau()
        self.assertEqual((song.firmware, song.input_tick_magnitude),
                         ("c1.2.1", 2))
        self.assertAlmostEqual(song.tempo_bpm, atelier._bpm.value(),
                               places=2)
        self.assertGreaterEqual(len(root.find("sections")), 4)
        self.assertEqual(self.ecrits, ["SONGS/Essai.XML"])
        self.assertTrue(self.lib.search_songs("Essai"),
                        "le morceau n'est pas indexé")

    def test_refuser_le_plan_n_ecrit_rien(self):
        from PyQt6.QtWidgets import QMessageBox

        win = self.window()
        atelier = self._atelier(win)
        self._composer(atelier)
        avant = sorted(p.name for p in (self.root / "SONGS").iterdir())
        _texte, question = self._clic(
            atelier._write_button, reponse=QMessageBox.StandardButton.No)
        self.assertTrue(question.called)
        self.assertIn("Nouveau fichier : SONGS/Essai.XML",
                      question.call_args.args[2])
        self.assertEqual(sorted(p.name for p in
                                (self.root / "SONGS").iterdir()), avant)
        self.assertEqual(self.messages[-1], "Rien n'a été écrit.")
        # Annuler le nom n'écrit rien non plus, sans même poser la question.
        _texte, question = self._clic(atelier._write_button, nom="")
        self.assertFalse(question.called)
        self.assertEqual(sorted(p.name for p in
                                (self.root / "SONGS").iterdir()), avant)

    def test_sans_confirmation_le_morceau_s_ecrit_directement(self):
        self.ctx.settings.confirm_writes = False
        win = self.window()
        atelier = self._atelier(win)
        self._composer(atelier)
        _texte, question = self._clic(atelier._write_button)
        self.assertFalse(question.called)
        self._morceau()

    def test_un_nom_pris_n_est_jamais_remplace(self):
        """Sauf accord : depuis le 7 novembre 2026, un morceau que l'atelier
        a écrit et que rien n'a changé peut être remplacé — l'application le
        demande. Répondre « Non » garde la règle d'avant."""
        from PyQt6.QtWidgets import QMessageBox

        win = self.window()
        atelier = self._atelier(win)
        self._composer(atelier)
        self._clic(atelier._write_button)
        premier = (self.root / "SONGS" / "Essai.XML").read_bytes()
        titres: list = []

        def repondre(_parent, titre, *_a, **_k):
            titres.append(titre)
            return (QMessageBox.StandardButton.No
                    if titre == "Remplacer le morceau ?"
                    else QMessageBox.StandardButton.Yes)

        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog

        with mock.patch.object(QInputDialog, "getText",
                               return_value=("Essai", True)), \
                mock.patch.object(QMessageBox, "question", repondre):
            atelier._write_button.click()
            _APP.processEvents()
        self.assertIn("Remplacer le morceau ?", titres)
        self.assertEqual((self.root / "SONGS" / "Essai.XML").read_bytes(),
                         premier)
        self._morceau("Essai 2")

    def test_le_generateur_essaie_son_son_dans_l_atelier(self):
        win = self.window()
        atelier = self._atelier(win)
        generateur = self._page(win, "Generator")
        _bouton(generateur, "Générer").click()
        nom = generateur._preset.sound.name
        generateur._try_preset_button.click()
        _APP.processEvents()
        self.assertIs(win._stack.currentWidget(), atelier)
        self.assertIn(nom, self.messages[-1])
        projet = self._composer(atelier)
        self.assertIn(nom, [t.preset.sound.name for t in projet.tracks
                            if t.preset is not None])
        self._clic(atelier._write_button)
        _song, root = self._morceau()
        self.assertIn(nom, [i.get("presetName") for i in root.find(
            "instruments")])

    def test_le_kit_construit_devient_la_batterie(self):
        win = self.window()
        atelier = self._atelier(win)
        generateur = self._page(win, "Generator")
        win.go_to("Generator#Kit de batterie")
        _APP.processEvents()
        _bouton(generateur, "Construire le kit").click()
        self.assertTrue(generateur._kit.rows)
        generateur._try_kit_button.click()
        _APP.processEvents()
        self.assertIs(win._stack.currentWidget(), atelier)
        projet = self._composer(atelier)
        batterie = next(t for t in projet.tracks if t.part == "Batterie")
        self.assertEqual(batterie.kit.name, generateur._kit.name)
        self._clic(atelier._write_button)
        _song, root = self._morceau()
        self.assertIsNotNone(root.find("instruments/kit"))

    def test_un_preset_de_la_carte_rejoint_l_atelier(self):
        win = self.window()
        atelier = self._atelier(win)
        projet = self._composer(atelier)
        presets = self._page(win, "Synths")
        self._choisir_ligne(presets, "BASSE")
        presets._use_button.click()
        _APP.processEvents()
        self.assertIs(win._stack.currentWidget(), atelier)
        self.assertIn("BASSE", [t.preset.sound.name for t in projet.tracks
                                if t.preset is not None])

    def test_le_kit_de_la_carte_rejoint_le_morceau(self):
        win = self.window()
        atelier = self._atelier(win)
        kits = self._page(win, "Kits")
        self._choisir_ligne(kits, "KIT")
        kits._use_button.click()
        _APP.processEvents()
        self.assertIs(win._stack.currentWidget(), atelier)
        self._composer(atelier)
        self._clic(atelier._write_button)
        _song, root = self._morceau()
        kit = root.find("instruments/kit")
        self.assertEqual([s.findtext("name") or s.get("name")
                          for s in kit.find("soundSources")][:2],
                         ["KICK", "SNARE"])

    def test_un_kit_ancien_de_la_carte_est_converti(self):
        """Un kit 2.x sans version borne ses échantillons en millisecondes ;
        la machine ignore ces bornes dans un morceau c1.2.1. L'atelier doit
        passer la carte pour qu'elles deviennent des trames."""
        (self.root / "KITS" / "VIEUX.XML").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>' '<kit>'
            '<lpfMode>24dB</lpfMode><modFXType>none</modFXType>'
            '<defaultParams><volume>0x3504F334</volume></defaultParams>'
            '<soundSources><sound><name>KICK</name><osc1><type>sample</type>'
            '<fileName>SAMPLES/DRUMS/Kick/k.wav</fileName><zone>'
            '<startMilliseconds>10</startMilliseconds>'
            '<endMilliseconds>300</endMilliseconds></zone></osc1>'
            '<osc2><type>sample</type><fileName></fileName></osc2>'
            '<polyphonic>0</polyphonic><mode>subtractive</mode>'
            '<defaultParams><volume>0x3851EB64</volume></defaultParams>'
            '</sound></soundSources></kit>', encoding="utf-8")
        scan.scan_card(self.sd, self.lib, compute_hash=False)
        win = self.window()
        atelier = self._atelier(win)
        kits = self._page(win, "Kits")
        self._choisir_ligne(kits, "VIEUX")
        self.assertEqual(kits._current, "KITS/VIEUX.XML")
        kits._use_button.click()
        _APP.processEvents()
        self._composer(atelier)
        self._clic(atelier._write_button)
        _song, root = self._morceau()
        zone = root.find("instruments/kit/soundSources/sound/osc1/zone")
        # k.wav : 13 230 trames à 44,1 kHz.
        self.assertEqual((zone.get("startSamplePos"),
                          zone.get("endSamplePos")), ("441", "13230"))
        self.assertIsNone(zone.find("startMilliseconds"))

    def test_un_morceau_de_la_carte_s_ouvre_dans_l_atelier(self):
        win = self.window()
        atelier = self._atelier(win)
        morceaux = self._page(win, "Songs")
        self._choisir_ligne(morceaux, "M")
        morceaux._open_button.click()
        _APP.processEvents()
        self.assertIs(win._stack.currentWidget(), atelier)
        self.assertEqual(atelier._project.song_rel, "SONGS/M.XML")
        # Une boucle du Deluge s'ouvre à l'étape Développer, volet Notes :
        # c'est là que le guide la lit.
        self.assertEqual(atelier.current_stage(), 1)
        self.assertEqual(atelier.current_step(), 2)


class TestLAccueilMeneAuTravail(MainWindowCase):
    """Les quatre portes de l'accueil, et l'état sans carte."""

    def test_les_portes_menent_chacune_a_sa_page(self):
        win = self.window()
        accueil = win._pages["Dashboard"]
        for porte, cle in ((accueil._song_pad, "Atelier"),
                           (accueil._sound_pad, "Generator"),
                           (accueil._explore_pad, "Samples")):
            with self.subTest(page=cle):
                win.go_to("Dashboard")
                _APP.processEvents()
                porte.click()
                _APP.processEvents()
                self.assertEqual(win._current_key(), cle)
        from PyQt6.QtWidgets import QTabWidget

        onglets = win._pages["Generator"].findChild(QTabWidget)
        self.assertEqual(onglets.currentIndex(), 0)

    def test_continuer_un_morceau_ouvre_le_choix(self):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog

        win = self.window()
        accueil = win._pages["Dashboard"]
        with mock.patch.object(QInputDialog, "getItem",
                               return_value=("M", True)) as choix:
            accueil._continue_pad.click()
            _APP.processEvents()
        self.assertTrue(choix.called)
        atelier = win._pages["Atelier"]
        self.assertEqual(win._current_key(), "Atelier")
        self.assertEqual(atelier._project.song_rel, "SONGS/M.XML")

    def test_reprendre_le_morceau_en_cours(self):
        win = self.window()
        accueil = win._pages["Dashboard"]
        self.assertEqual(_libelle(accueil._song_pad), "Créer un morceau")
        win.go_to("Atelier")
        atelier = win._pages["Atelier"]
        atelier._genre_buttons["house"].click()
        atelier._compose_button.click()
        _APP.processEvents()
        win.go_to("Dashboard")
        _APP.processEvents()
        self.assertEqual(_libelle(accueil._song_pad), "Reprendre le morceau")
        accueil._song_pad.click()
        _APP.processEvents()
        self.assertEqual(win._current_key(), "Atelier")
        self.assertEqual((atelier.current_stage(), atelier.current_step()),
                         (1, 2), "l'étape est oubliée")

    def test_sans_carte_l_accueil_dit_ou_la_trouver(self):
        from delugeapp.config import AppContext, Settings

        orphelin = AppContext(settings=Settings(), sd=None, lib=self.lib,
                              player=None)
        win = self.window(orphelin)
        accueil = win._pages["Dashboard"]
        win.go_to("Dashboard")
        _APP.processEvents()
        self.assertTrue(accueil._song_pad.isVisibleTo(accueil))
        self.assertTrue(accueil._card_folder_button.isVisibleTo(accueil))
        self.assertFalse(accueil._tiles_card.isVisibleTo(accueil))
        accueil._card_folder_button.click()
        _APP.processEvents()
        self.assertEqual(win._current_key(), "Settings")


class TestLeNiveauDeLInterface(MainWindowCase):
    """Simple ou Avancé : l'interrupteur de la barre du haut, le menu et
    les réglages disent le même état, et chaque page s'y plie."""

    def test_l_interrupteur_bascule_tout_et_se_retient(self):
        import json

        win = self.window()
        win.go_to("Atelier")
        atelier = win._pages["Atelier"]
        self.assertFalse(win._level_switch.isChecked())
        self.assertTrue(atelier._chord_color.isHidden())
        win._level_switch.click()
        _APP.processEvents()
        self.assertEqual(self.ctx.settings.interface_level, "avance")
        self.assertTrue(win._level_action.isChecked())
        self.assertFalse(atelier._chord_color.isHidden())
        enregistre = json.loads(self._config_mod.SETTINGS_PATH.read_text(
            encoding="utf-8"))
        self.assertEqual(enregistre["interface_level"], "avance")
        # Une page bâtie ensuite naît au bon niveau.
        win.go_to("Settings")
        _APP.processEvents()
        reglages = win._pages["Settings"]
        self.assertTrue(reglages._level_advanced.isChecked())
        # Et le menu ramène au niveau simple.
        win._level_action.trigger()
        _APP.processEvents()
        self.assertFalse(win._level_switch.isChecked())
        self.assertTrue(reglages._level_simple.isChecked())
        self.assertTrue(atelier._chord_color.isHidden())

    def test_les_reglages_changent_le_niveau(self):
        win = self.window()
        win.go_to("Settings")
        _APP.processEvents()
        reglages = win._pages["Settings"]
        reglages._level_advanced.click()
        _APP.processEvents()
        self.assertTrue(win._level_switch.isChecked())
        self.assertEqual(self.ctx.settings.interface_level, "avance")

    def test_un_niveau_inconnu_vaut_simple(self):
        from delugeapp.config import Settings, normalize_level

        self.assertEqual(normalize_level("Avancé"), "avance")
        self.assertEqual(normalize_level("expert"), "avance")
        self.assertEqual(normalize_level("n'importe quoi"), "simple")
        self.assertEqual(Settings.from_dict({"interface_level": 3})
                         .interface_level, "simple")


class TestBoucleDecoupeeEnMorceau(SliceUICase):
    """Le découpeur écrit aussi un morceau qui rejoue la boucle."""

    def test_la_boucle_decoupee_part_en_morceau(self):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog

        dlg = self.dialog()
        self.assertTrue(dlg._song.isEnabled())
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("Boucle", True)):
            dlg._song.click()
            _APP.processEvents()
        self.assertEqual(dlg.written_song, "SONGS/Boucle.XML")
        song = Song.load(self.root / "SONGS" / "Boucle.XML")
        notes = song.clips[0].note_count
        self.assertEqual(notes, len(dlg.sliceset.slices))
        self.assertIn("Morceau écrit", dlg._summary.text())


# --------------------------------------------------------------------------- #
# « Deluge en direct »
# --------------------------------------------------------------------------- #

def _deluge_simule():
    """Le module ``tests/deluge_simule.py``, quelle que soit la façon dont la
    suite est lancée (``discover -s tests`` ou ``tests.test_ui``)."""
    import sys

    dossier = str(Path(__file__).resolve().parent)
    if dossier not in sys.path:
        sys.path.insert(0, dossier)
    import deluge_simule

    return deluge_simule


class TestDelugeEnDirect(MainWindowCase):
    """La fenêtre « Deluge en direct », et ce qui y mène, face au Deluge
    simulé (``tests/deluge_simule.py``) — qui répond comme la vraie machine,
    mesurée le 15 octobre 2026.

    Les ports du système sont remplacés, le temps du test, par ceux de la
    machine simulée ; ``mock.patch`` rend ensuite les remparts de la suite.
    Aucun vrai port n'est ouvert.
    """

    def setUp(self):
        super().setUp()
        from unittest import mock

        from delugeapp.core import midiport

        self.machine = _deluge_simule().DelugeSimule()
        for nom, valeur in (("outputs", lambda: self.machine.devices("out")),
                            ("inputs", lambda: self.machine.devices("in")),
                            ("available", lambda: True)):
            remplacement = mock.patch.object(midiport, nom, valeur)
            remplacement.start()
            self.addCleanup(remplacement.stop)
        self.lien = self.ctx.ensure_link()
        self.machine.brancher(self.lien)
        self.addCleanup(self.lien.disconnect)

    # -- outils ------------------------------------------------------------- #

    def _fenetre(self):
        from delugeapp.ui.livewindow import DelugeLiveWindow

        return self.shown(DelugeLiveWindow(self.ctx, drive=True), 980, 660)

    def _clic(self, bouton):
        self.assertTrue(bouton.isEnabled(), _libelle(bouton))
        bouton.click()
        _APP.processEvents()

    def _connectee(self):
        """La fenêtre, connectée par son bouton, l'écran déjà arrivé."""
        fenetre = self._fenetre()
        self._clic(fenetre.connect_button)
        self.assertTrue(self.lien.is_connected)
        fenetre.refresh()
        return fenetre

    @staticmethod
    def _allume(fenetre, x: int, y: int) -> bool:
        from PyQt6.QtGui import QColor

        return (fenetre.screen_view._image.pixelColor(x, y)
                == QColor(theme.OLED_HI))

    # -- la fenêtre seule ---------------------------------------------------- #

    def test_sans_machine_tout_dort_et_la_fenetre_le_dit(self):
        fenetre = self._fenetre()
        self.assertFalse(self.lien.is_connected)
        self.assertEqual(fenetre.connect_button.text(), "Connecter")
        for bouton in (fenetre.mirror_button, fenetre.hello_button,
                       fenetre.check_button, fenetre.panic_button):
            self.assertFalse(bouton.isEnabled(), _libelle(bouton))
        self.assertTrue(fenetre.screen_view.is_empty())
        # Branché mais pas connecté : la liste dit ce que dit l'en-tête.
        self.assertIn("Deluge détecté", fenetre._etat.text())
        self.assertIn("Deluge détecté", fenetre.checklist_label.text())
        self.assertEqual(self.machine.demandes, [])

    def test_debranche_la_liste_demande_de_brancher(self):
        from delugeapp.core.delugelink import LinkState
        from delugeapp.ui.livewindow import checklist

        absent = LinkState(supported=True, ports_out=["Microsoft GS "
                                                      "Wavetable Synth"])
        self.assertEqual(checklist(absent, 1), [
            (False, "USB : branchez le Deluge, puis « Connecter ».")])

    def test_la_liste_lit_les_reglages_ecrits_par_la_machine(self):
        """En 1.3, le Deluge écrit ses réglages MIDI Follow sur sa carte :
        la liste les constate au lieu de les supposer."""
        from delugeapp.core.delugelink import LinkState
        from delugeapp.core.midifollow import FollowSettings
        from delugeapp.ui.livewindow import checklist

        etat = LinkState(supported=True, out_name="Deluge", in_name="Deluge",
                         firmware="c1.3.0", files=True)

        def phrases(follow, canal=1):
            return [(fait, p) for fait, p in checklist(etat, canal, follow)]

        accorde = phrases(FollowSettings(channel_a=1, feedback="a"))
        self.assertIn((True, "Carte ouverte par USB : la copie de travail se "
                       "tient à son image."), accorde)
        self.assertTrue(any(fait and "Channel A = 1 (lu sur sa carte)" in p
                            for fait, p in accorde))
        self.assertFalse(any("Feedback" in p for _, p in accorde))
        ecart = phrases(FollowSettings(channel_a=3, feedback="a"), canal=1)
        self.assertTrue(any(not fait and "suit le canal 3" in p
                            for fait, p in ecart))
        eteint = phrases(FollowSettings())
        self.assertTrue(any(not fait and "MIDI Follow est éteint" in p
                            for fait, p in eteint))
        sans_retour = phrases(FollowSettings(channel_a=1))
        # L'intitulé du firmware (``gui/ui/menus.cpp``) : le retour se règle
        # dans MIDI-Follow ▸ Feedback ▸ Channel.
        self.assertTrue(any(not fait and "Feedback ▸ Channel = A" in p
                            for fait, p in sans_retour))

    def test_connecter_ouvre_les_bons_ports_et_recopie_l_ecran(self):
        from delugeapp.core import delugesysex as sx

        self.machine.ecran[0] = 0xFF            # colonne 0, lignes 0 à 7
        fenetre = self._connectee()
        self.assertEqual(fenetre.connect_button.text(), "Déconnecter")
        # Ouvrir la fenêtre, c'est vouloir voir l'écran.
        self.assertTrue(fenetre.mirror_button.isChecked())
        self.assertTrue(self.lien.screen_on)
        self.assertFalse(fenetre.screen_view.is_empty())
        self.assertTrue(self._allume(fenetre, 0, 0))
        self.assertTrue(self._allume(fenetre, 0, 7))
        self.assertFalse(self._allume(fenetre, 0, 8))
        self.assertFalse(self._allume(fenetre, 1, 0))
        # Rien par le premier câble ; les SysEx par le troisième.
        self.assertEqual(self.machine.sorties[1].envoyes, [])
        self.assertIn(sx.display_request(sx.DISPLAY_STREAM_FORCE),
                      [e[1] for e in self.machine.sorties[3].envoyes])
        self.assertIn("Firmware c1.2.1", fenetre.checklist_label.text())
        self.assertIn("Deluge c1.2.1", fenetre._etat.text())

    def test_l_ecran_suit_la_machine_puis_la_recopie_s_arrete(self):
        fenetre = self._connectee()
        self.machine.dessine(3, bytes([0x0F] * 8))   # x 24 à 31, lignes 0 à 3
        fenetre.refresh()
        self.assertTrue(self._allume(fenetre, 24, 3))
        self.assertFalse(self._allume(fenetre, 24, 4))
        self._clic(fenetre.mirror_button)
        self.assertFalse(fenetre.mirror_button.isChecked())
        self.assertFalse(self.lien.screen_on)
        self.assertTrue(fenetre.screen_view.is_empty())
        # Les rafraîchissements suivants ne remettent pas une image figée.
        self.machine.dessine(5, bytes([0xFF] * 8))
        fenetre.refresh()
        fenetre.refresh()
        self.assertTrue(fenetre.screen_view.is_empty())

    def test_debranchee_puis_rebranchee_la_recopie_reprend(self):
        fenetre = self._connectee()
        self.assertTrue(self.lien.screen_on)
        self.lien.disconnect()          # ce que fait la fenêtre principale
        fenetre.refresh()
        self.assertFalse(fenetre.mirror_button.isChecked())
        self.assertTrue(fenetre.screen_view.is_empty())
        self.machine.ecran[0] = 0x01
        self.assertTrue(self.lien.connect())    # reconnexion automatique
        fenetre.refresh()
        self.assertTrue(fenetre.mirror_button.isChecked())
        self.assertTrue(self.lien.screen_on)
        fenetre.refresh()
        self.assertTrue(self._allume(fenetre, 0, 0))

    def test_faire_signe_verifier_et_tout_eteindre(self):
        from delugeapp.core import delugesysex as sx

        fenetre = self._connectee()
        self._clic(fenetre.hello_button)
        self.assertEqual(self.machine.demandes[-1], sx.popup())
        self._clic(fenetre.check_button)
        self.assertEqual(self.machine.demandes[-2], sx.identity_request())
        self.assertEqual(self.machine.demandes[-1][:6],
                         bytes((0xF0,)) + sx.DELUGE_ID + bytes((sx.CMD_PING,)))
        fenetre.refresh()
        # Le simulateur répond tout de suite : sous les dix
        # millisecondes, une décimale (« 0 ms » mentirait).
        self.assertRegex(fenetre.checklist_label.text(),
                         r"aller-retour \d,\d ms")
        self._clic(fenetre.panic_button)
        self.assertIn(("panic",), self.machine.sorties[1].envoyes)

    def test_tempo_lecture_notes_et_accord_de_la_machine(self):
        from delugeapp.core import midiport

        fenetre = self._connectee()
        self.machine.court(midiport.START)
        self.machine.horloge(124.0)
        for note in (60, 64, 67):
            self.machine.court(0x90, note, 100)
        fenetre.refresh()
        self.assertAlmostEqual(self.lien.tempo, 124.0, delta=0.3)
        self.assertEqual(fenetre.tempo_label.text(),
                         "%s BPM" % ("%.1f" % self.lien.tempo).replace(".", ","))
        self.assertIn("En lecture", fenetre.transport_label.text())
        self.assertEqual(fenetre.notes_label.text(), "  ".join(
            theory.note_to_name(n) for n in (60, 64, 67)))
        accord = theory.name_chord([60, 64, 67])
        self.assertTrue(accord)
        self.assertEqual(fenetre.chord_label.text(), accord)
        self.assertIn("Horloge reçue", fenetre.checklist_label.text())
        self.machine.court(0x80, 64, 0)
        self.machine.court(midiport.STOP)
        fenetre.refresh()
        self.assertIn("À l'arrêt", fenetre.transport_label.text())
        self.assertEqual(fenetre.notes_label.text(), "  ".join(
            theory.note_to_name(n) for n in (60, 67)))

    def test_sans_note_la_fenetre_dit_qui_en_envoie(self):
        """Le 22 octobre 2026, vingt minutes d'écoute de la machine — lecture
        lancée, instruments changés, boutons tournés — et aucune note reçue :
        le code du firmware ne fait sortir que celles des pistes MIDI.
        « Aucune note tenue » laissait croire à une panne."""
        fenetre = self._connectee()
        fenetre.refresh()
        self.assertIn("Aucune note reçue", fenetre.notes_label.text())
        self.assertIn("pistes MIDI", fenetre.notes_label.text())
        self.assertEqual(fenetre.chord_label.text(), "")

    def test_le_son_selectionne_arrive_par_le_retour_midi_follow(self):
        from delugeapp.core import midifollow

        fenetre = self._connectee()
        self.assertTrue(fenetre.params_hint.isVisible())
        cle = next(c for c in midifollow.PARAM_LABELS
                   if c in self.lien.follow_map)
        cc = self.lien.follow_map[cle]
        canal = self.lien.channel
        self.machine.court(0xB0 | (canal - 1), cc, 100)
        self.machine.court(0xB0 | (canal % 16), cc, 10)   # un autre canal
        fenetre.refresh()
        self.assertEqual(fenetre.params_table.rowCount(), 1)
        self.assertEqual(fenetre.params_table.item(0, 0).text(),
                         midifollow.label_of(cle))
        self.assertEqual(fenetre.params_table.item(0, 1).text(),
                         str(self.lien.machine_values()[cle]))
        self.assertFalse(fenetre.params_hint.isVisible())
        self.assertIn("1 réglage reçu", fenetre.checklist_label.text())

    def test_le_tempo_et_l_accord_se_lisent_de_loin(self):
        """Posée par ``setFont``, la taille était écrasée par la feuille de
        style de l'application : le tempo sortait en 10 points."""
        fenetre = self._connectee()
        for label, minimum in ((fenetre.tempo_label, 24.0),
                               (fenetre.chord_label, 16.0)):
            label.ensurePolished()
            self.assertGreaterEqual(label.font().pointSizeF(), minimum)
            self.assertTrue(label.font().bold())

    def test_fermer_la_fenetre_arrete_la_recopie(self):
        fenetre = self._connectee()
        self.assertTrue(self.lien.screen_on)
        fenetre.close()
        _APP.processEvents()
        self.assertFalse(self.lien.screen_on)
        self.assertFalse(fenetre.mirror_button.isChecked())

    def test_chaque_commande_de_la_fenetre_s_explique(self):
        from delugeapp.ui import aide

        fenetre = self._connectee()
        self.assertEqual(aide.manquantes(fenetre, "Live"), [])

    # -- ce qui y mène, depuis la fenêtre principale ------------------------- #

    def _principale_connectee(self):
        win = self.window()
        if not self.lien.is_connected:
            self.assertTrue(self.lien.connect())
        win._service_link()
        return win

    def test_la_pastille_et_le_menu_ouvrent_la_fenetre(self):
        from PyQt6.QtGui import QAction

        win = self._principale_connectee()
        win._refresh_deluge_chip()
        self.assertIn("firmware c1.2.1", win._deluge_chip.toolTip())
        self.assertIn("en direct", win._deluge_chip.toolTip())
        win._deluge_chip.click()
        _APP.processEvents()
        self.assertIsNotNone(win._live_window)
        self.assertTrue(win._live_window.isVisible())
        win._live_window.close()
        _APP.processEvents()
        action = next(a for a in win.findChildren(QAction)
                      if a.text().replace("&", "") == "Deluge en direct")
        self.assertEqual(action.shortcut().toString(), "Ctrl+D")
        action.trigger()
        _APP.processEvents()
        self.assertTrue(win._live_window.isVisible())

    def test_reglages_midi_mene_a_la_page_reglages(self):
        win = self._principale_connectee()
        win.open_live_window()
        _APP.processEvents()
        self._clic(win._live_window.settings_button)
        self.assertIs(win._stack.currentWidget(), win._pages.get("Settings"))

    def test_les_reglages_disent_d_ou_vient_la_table_midi_follow(self):
        """La carte des tests n'a pas de MIDIFollow.XML : la table est celle
        d'usine, et la page ne doit pas dire l'avoir lue sur la carte."""
        win = self._principale_connectee()
        win.go_to("Settings")
        _APP.processEvents()
        page = win._pages["Settings"]
        page.refresh()
        texte = page._midi_follow.text()
        self.assertIn("d'usine", texte)
        self.assertNotIn("lue dans", texte)
        (self.root / "MIDIFollow.XML").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            "<defaults><defaultCCMappings>"
            "<lpfFrequency>99</lpfFrequency>"
            "</defaultCCMappings></defaults>", encoding="utf-8")
        self.lien.load_follow_map(self.sd)
        page.refresh()
        self.assertIn("1 paramètre pilotable — table lue dans MIDIFollow.XML",
                      page._midi_follow.text())

    def test_les_reglages_ouvrent_la_fenetre_et_retiennent_le_suivi(self):
        import json

        win = self.window()
        win.go_to("Settings")
        _APP.processEvents()
        page = win._pages["Settings"]
        self._clic(page._midi_live)
        self.assertIsNotNone(win._live_window)
        self.assertTrue(win._live_window.isVisible())
        avant = bool(self.ctx.settings.midi_follow_tempo)
        self._clic(page._midi_follow_tempo)
        self.assertEqual(self.ctx.settings.midi_follow_tempo, not avant)
        enregistre = json.loads(self._config_mod.SETTINGS_PATH.read_text(
            encoding="utf-8"))
        self.assertEqual(enregistre["midi_follow_tempo"], not avant)

    def test_le_tempo_de_la_machine_passe_aux_outils(self):
        from delugeapp.core import midiport

        win = self._principale_connectee()
        self.assertIsNone(win._pages.get("Toolbox"))
        # La machine joue avant que la boîte à outils soit ouverte : elle
        # prend le tempo à sa première visite. 111 BPM : aucun genre ne le
        # donne par défaut (132, d'abord choisi, est celui de l'acid).
        self.machine.court(midiport.START)
        self.machine.horloge(111.0)
        win._service_link()
        self.assertAlmostEqual(self.lien.tempo, 111.0, delta=0.3)
        win.go_to("Toolbox")
        _APP.processEvents()
        boite = win._pages["Toolbox"]
        self.assertEqual(boite._bpm.value(), 111)
        # Puis elle le suit…
        self.machine.horloge(96.0)
        win._service_link()
        self.assertEqual(boite._bpm.value(), 96)
        # … comme l'atelier, à sa première visite…
        win.go_to("Atelier")
        _APP.processEvents()
        atelier = win._pages["Atelier"]
        self.assertEqual(atelier._bpm.value(), 96)
        # … tant que le réglage le demande.
        self.ctx.settings.midi_follow_tempo = False
        self.machine.horloge(150.0)
        win._service_link()
        self.assertEqual(boite._bpm.value(), 96)
        self.assertEqual(atelier._bpm.value(), 96)


class CarteUsbCase(MainWindowCase):
    """Base des tests de la carte restée dans le Deluge : le Deluge simulé
    en firmware 1.3, qui sert ses fichiers comme ``storage/smsysex.cpp``,
    une carte, et la sauvegarde de l'utilisateur — jamais écrite."""

    def setUp(self):
        super().setUp()
        import time as _time
        from unittest import mock

        from delugeapp.core import midiport
        from delugeapp.core.delugefiles import from_fat

        self._time = _time
        base = Path(self._tmp.name)
        self.carte = base / "carte_deluge"
        self.sauvegarde = base / "SDCARD Deluge"
        for rel, donnees, decale in (("SONGS/A.XML", b"<song a/>", True),
                                     ("SYNTHS/P.XML", b"<sound p/>", True),
                                     ("SAMPLES/K.WAV", bytes(range(256)) * 8,
                                      True),
                                     ("SONGS/NEUF.XML", b"<song neuf/>",
                                      False)):
            p = self.carte / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(donnees)
            if decale:
                os.utime(p, (1_700_000_000, 1_700_000_000))
                q = self.sauvegarde / rel
                q.parent.mkdir(parents=True, exist_ok=True)
                q.write_bytes(donnees)
                os.utime(q, (1_700_000_000 - 7200, 1_700_000_000 - 7200))
            else:
                nul = from_fat(0x21, 0)          # enregistré par le Deluge
                os.utime(p, (nul, nul))
        self.empreinte_sauvegarde = self._empreinte(self.sauvegarde)

        reglages = self.ctx.settings
        reglages.work_dir = str(base / "copie de travail")
        reglages.card_backup = str(self.sauvegarde)
        reglages.midi_autoconnect = False
        self.machine = _deluge_simule().DelugeSimule(version=(1, 3, 0),
                                                     carte=self.carte)
        for nom, valeur in (("outputs", lambda: self.machine.devices("out")),
                            ("inputs", lambda: self.machine.devices("in")),
                            ("available", lambda: True)):
            remplacement = mock.patch.object(midiport, nom, valeur)
            remplacement.start()
            self.addCleanup(remplacement.stop)
        self.lien = self.ctx.ensure_link()
        self.machine.brancher(self.lien)
        self.addCleanup(self.lien.disconnect)
        self.assertTrue(self.lien.connect())
        self.assertTrue(self.lien.wait_files(5.0))

    def tearDown(self):
        self.assertEqual(self._empreinte(self.sauvegarde),
                         self.empreinte_sauvegarde,
                         "la sauvegarde a changé")
        super().tearDown()

    @staticmethod
    def _empreinte(racine):
        h = hashlib.sha256()
        for p in sorted(Path(racine).rglob("*")):
            if p.is_file():
                st = p.stat()
                h.update(str((p.relative_to(racine).as_posix(), st.st_size,
                              st.st_mtime_ns)).encode())
        return h.hexdigest()

    def _attendre(self, condition, delai=20.0):
        from delugeapp.ui import tasks

        fin = self._time.monotonic() + delai
        while self._time.monotonic() < fin:
            _APP.processEvents()
            # La condition n'est lue qu'une fois les fils arrêtés : sous
            # Windows, lire un fichier qu'un fil est en train de remplacer
            # est refusé — c'était mon test qui échouait, pas la copie.
            if tasks.active_count() == 0:
                try:
                    if condition():
                        return True
                except OSError:
                    pass
            self._time.sleep(0.01)
        return False

    def _avec_copie(self):
        """La fenêtre, la copie de travail créée depuis les Réglages."""
        win = self.window()
        travail = win.card_work
        win._service_link()
        win.go_to("Settings")
        page = win._pages["Settings"]
        page._refresh_work()
        self.assertEqual(page._work_button.text(), "Créer la copie de travail")
        self.assertTrue(page._work_button.isEnabled())
        page._work_button.click()
        self.assertTrue(self._attendre(travail.has_work_copy),
                        travail.message)
        self.assertTrue(self._attendre(lambda: not travail.busy))
        return win, travail, page


class TestCopieDeTravail(CarteUsbCase):
    """La carte reste dans le Deluge : copie de travail et synchronisation,
    depuis l'interface."""

    # -- créer ----------------------------------------------------------------- #

    def test_creer_la_copie_de_travail_depuis_les_reglages(self):
        win, travail, page = self._avec_copie()
        copie = Path(self.ctx.settings.work_dir)
        for rel in ("SONGS/A.XML", "SYNTHS/P.XML", "SAMPLES/K.WAV",
                    "SONGS/NEUF.XML"):
            self.assertEqual((copie / rel).read_bytes(),
                             (self.carte / rel).read_bytes(), rel)
        # La copie de travail est désormais la carte de l'application.
        self.assertEqual(self.ctx.settings.card_role(self.ctx.sd.root),
                         "travail")
        self.assertFalse(self.ctx.sd.read_only)
        page._refresh_work()
        self.assertEqual(page._work_button.text(), "Synchroniser maintenant")
        self.assertIn("CARTE DU DELUGE", win._card_button.toolTip().upper())
        # Seule la date du fichier enregistré par le Deluge a changé sur la
        # carte : ce qui permettra de voir sa prochaine réécriture.
        lectures = {n for n, _ in self.machine.carte_usb.commandes}
        self.assertFalse(lectures & {"write", "delete", "rename", "move",
                                     "copy"}, lectures)

    def test_la_musique_de_la_sauvegarde_seule_est_proposee(self):
        """Mesuré chez l'utilisateur : un kit créé par l'application dans la
        sauvegarde, le 15 octobre, n'était jamais arrivé sur la carte."""
        for rel, donnees in (("KITS/COMPAGNON 1.XML", b"<kit compagnon/>"),
                             ("README.txt", b"ancien")):
            p = self.sauvegarde / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(donnees)
        self.empreinte_sauvegarde = self._empreinte(self.sauvegarde)
        win, travail, _page = self._avec_copie()
        self.assertTrue(self._attendre(
            lambda: (self.carte / "KITS/COMPAGNON 1.XML").exists()
            and not travail.busy))
        self.assertEqual((self.carte / "KITS/COMPAGNON 1.XML").read_bytes(),
                         b"<kit compagnon/>")
        self.assertFalse((self.carte / "README.txt").exists())

    # -- ensuite ---------------------------------------------------------------- #

    def test_ce_que_l_application_ecrit_part_sur_la_carte(self):
        win, travail, _page = self._avec_copie()
        travail._timer.setInterval(10)
        nouveau = Path(self.ctx.settings.work_dir) / "SONGS" / "CREE.XML"
        nouveau.write_bytes(b"<song cree/>")
        win._card_written()
        self.assertTrue(self._attendre(
            lambda: (self.carte / "SONGS/CREE.XML").exists()))
        self.assertEqual((self.carte / "SONGS/CREE.XML").read_bytes(),
                         b"<song cree/>")
        self.assertIn("envoyé", travail.message)

    def test_ce_que_le_deluge_enregistre_revient(self):
        from delugeapp.core.delugefiles import from_fat

        win, travail, _page = self._avec_copie()
        p = self.carte / "SONGS" / "A.XML"
        p.write_bytes(b"<song A/>")               # réenregistré sur la machine
        nul = from_fat(0x21, 0)
        os.utime(p, (nul, nul))
        win.sync_deluge()
        self.assertTrue(self._attendre(
            lambda: (Path(self.ctx.settings.work_dir) / "SONGS/A.XML")
            .read_bytes() == b"<song A/>"))

    def test_pendant_la_lecture_la_synchronisation_attend(self):
        win, travail, _page = self._avec_copie()
        self.lien.running = True
        self.assertFalse(travail.sync("essai"))
        self.assertIn("joue", travail.message)
        self.lien.running = False
        travail.on_transport()
        self.assertTrue(self._attendre(lambda: not travail.busy))
        self.assertIn("Deluge", travail.message)

    def test_une_suppression_attend_l_accord(self):
        win, travail, page = self._avec_copie()
        (Path(self.ctx.settings.work_dir) / "SONGS" / "A.XML").unlink()
        win.sync_deluge()
        self.assertTrue(self._attendre(lambda: not travail.busy
                                       and travail.last_plan is not None
                                       and travail.pending_deletions()))
        self.assertTrue((self.carte / "SONGS/A.XML").exists())
        page._refresh_work()
        self.assertFalse(page._work_deletions.isHidden())
        page._work_deletions.click()             # la question répond « oui »
        self.assertTrue(self._attendre(
            lambda: not (self.carte / "SONGS/A.XML").exists()))

    def test_la_sauvegarde_ouverte_refuse_d_ecrire(self):
        from PyQt6.QtWidgets import QMessageBox

        vus = []
        QMessageBox.information = staticmethod(
            lambda *a, **k: vus.append(a[1] if len(a) > 1 else ""))
        self.ctx.sd = self.ctx.settings.open_card(self.sauvegarde)
        self.assertTrue(self.ctx.sd.read_only)
        self.assertIsNone(self.ctx.sd_or_warn(None, write=True))
        self.assertEqual(vus, ["Rien n'est écrit ici"])
        self.assertIs(self.ctx.sd_or_warn(None), self.ctx.sd)

    def test_chaque_commande_de_la_section_s_explique(self):
        from delugeapp.ui import aide

        win = self.window()
        win.go_to("Settings")
        page = win._pages["Settings"]
        for bouton in (page._work_button, page._work_deletions,
                       page._backup_choose, page._backup_update,
                       page._auto_sync):
            self.assertTrue(bouton.toolTip(), _libelle(bouton))
        self.assertEqual(aide.manquantes(page, "Settings"), [])


# --------------------------------------------------------------------------- #
# Le PC et le Deluge, dans les deux sens (18 octobre 2026)
# --------------------------------------------------------------------------- #

def _son_court(chemin, frequence=220.0):
    """Un son court, écrit par l'écrivain de l'application."""
    t = np.linspace(0, 0.05, 2205, endpoint=False)
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    wav.write(chemin, (0.5 * np.sin(2 * np.pi * frequence * t))
              .astype(np.float32), 44100, 16)
    return chemin


def _pack_tj(racine):
    """Un pack à l'image de « TJontheRoad Delugetions », téléchargé chez
    l'utilisateur : ses presets sous ``TJ SYNTHS/SYNTHS``, ses sons sous
    ``TJ SAMPLES``, et les parasites de macOS venus de l'archive."""
    racine = Path(racine)
    _son_court(racine / "TJ SAMPLES" / "TJ Kick" / "00-KICK.wav", 60)
    preset = racine / "TJ SYNTHS" / "SYNTHS" / "Amb Air.XML"
    preset.parent.mkdir(parents=True, exist_ok=True)
    SynthPreset.new("Amb Air").save(preset, backup=False)
    for parasite in ("TJ SAMPLES/TJ Kick/._00-KICK.wav",
                     "__MACOSX/TJ SAMPLES/._00-KICK.wav"):
        p = racine / parasite
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"\x00\x05\x16\x07")
    return racine


def _deposer(fenetre, *chemins):
    """Un glisser-déposer de fichiers sur la fenêtre, comme depuis
    l'Explorateur : entrée, survol, dépôt. Rend ``(accepté à l'entrée,
    voile visible, ce que dit le voile, dépôt accepté)``."""
    from PyQt6.QtCore import QMimeData, QPoint, QPointF, QUrl
    from PyQt6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent

    donnees = QMimeData()
    donnees.setUrls([QUrl.fromLocalFile(str(c)) for c in chemins])
    point = QPoint(300, 300)
    bouton, touches = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    entree = QDragEnterEvent(point, Qt.DropAction.CopyAction, donnees,
                             bouton, touches)
    QApplication.sendEvent(fenetre, entree)
    voile = (fenetre._drop_veil.isVisible(), fenetre._drop_veil.detail())
    QApplication.sendEvent(fenetre, QDragMoveEvent(
        point, Qt.DropAction.CopyAction, donnees, bouton, touches))
    depot = QDropEvent(QPointF(point), Qt.DropAction.CopyAction, donnees,
                       bouton, touches)
    QApplication.sendEvent(fenetre, depot)
    return entree.isAccepted(), voile[0], voile[1], depot.isAccepted()


def _attendre_les_fils(condition, delai=20.0):
    """Fait tourner la boucle Qt jusqu'à ce que les fils soient finis et la
    condition vraie."""
    import time as _time

    from delugeapp.ui import tasks

    fin = _time.monotonic() + delai
    while _time.monotonic() < fin:
        _APP.processEvents()
        if tasks.active_count() == 0:
            try:
                if condition():
                    return True
            except OSError:
                pass
        _time.sleep(0.01)
    return False


class TestEnvoyerAuDelugeFenetre(MainWindowCase):
    """Des fichiers du PC vers la carte, depuis la fenêtre : glisser-déposer,
    menu Fichier, page Échantillons. La carte est ici un dossier ouvert
    directement ; le plan est accepté en remplaçant ``SendDialog.exec``,
    comme le ferait un clic sur « Envoyer »."""

    def setUp(self):
        super().setUp()
        self.pc = Path(self._tmp.name) / "pc"
        self.pack = _pack_tj(self.pc / "TJ Pack")

    def _dialogue(self, reponse):
        from unittest import mock

        from PyQt6.QtWidgets import QDialog

        from delugeapp.ui.sendfiles import SendDialog

        code = (QDialog.DialogCode.Accepted if reponse
                else QDialog.DialogCode.Rejected)
        vus = []

        def exec_(dialogue):
            vus.append(dialogue.plan)
            return code

        remplacement = mock.patch.object(SendDialog, "exec", exec_)
        remplacement.start()
        self.addCleanup(remplacement.stop)
        return vus

    def test_glisser_un_pack_sur_la_fenetre(self):
        plans = self._dialogue(True)
        win = self.window()
        accepte, voile, detail, depose = _deposer(win, self.pack)
        self.assertTrue(accepte)
        self.assertTrue(voile)
        self.assertIn("dossier de la carte", detail)
        self.assertTrue(depose)
        self.assertFalse(win._drop_veil.isVisible())
        self.assertTrue(_attendre_les_fils(
            lambda: (self.root / "SYNTHS" / "TJ Pack" / "Amb Air.XML").is_file()))
        self.assertTrue((self.root / "SAMPLES" / "TJ Pack" / "TJ SAMPLES"
                         / "TJ Kick" / "00-KICK.wav").is_file())
        self.assertFalse(list(self.root.rglob("._*")))
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0].junk, 2)
        # L'index le voit sans nouvelle analyse complète.
        self.assertTrue(_attendre_les_fils(
            lambda: "SYNTHS/TJ Pack/Amb Air.XML" in self.lib.known_files("synth")))

    def test_annuler_ne_copie_rien(self):
        self._dialogue(False)
        win = self.window()
        avant = sorted(p.relative_to(self.root).as_posix()
                       for p in self.root.rglob("*"))
        _deposer(win, self.pack)
        self.assertTrue(_attendre_les_fils(
            lambda: "Rien n'a été envoyé" in win.statusBar().currentMessage()))
        self.assertEqual(sorted(p.relative_to(self.root).as_posix()
                                for p in self.root.rglob("*")), avant)

    def test_ce_qui_n_est_pas_du_deluge_le_dit(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        (self.pc / "lisez-moi.txt").write_text("merci")
        (self.pc / "chanson.mp3").write_bytes(b"ID3")
        vus = []
        with mock.patch.object(QMessageBox, "information",
                               lambda *a, **k: vus.append(a[1:3])):
            win = self.window()
            _deposer(win, self.pc / "lisez-moi.txt", self.pc / "chanson.mp3")
            self.assertTrue(_attendre_les_fils(lambda: vus))
        titre, texte = vus[0]
        self.assertEqual(titre, "Rien à envoyer au Deluge")
        self.assertIn("WAV", texte)

    def test_la_sauvegarde_refuse_l_envoi(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        self.ctx.settings.card_backup = str(self.root)
        self.ctx.sd = self.ctx.settings.open_card(self.root)
        self.assertTrue(self.ctx.sd.read_only)
        avant = sorted(p.name for p in self.root.rglob("*"))
        vus = []
        with mock.patch.object(QMessageBox, "information",
                               lambda *a, **k: vus.append(a[1])):
            win = self.window()
            accepte, _voile, detail, _depose = _deposer(win, self.pack)
            self.assertTrue(_attendre_les_fils(lambda: vus))
        self.assertIn("lecture seule", detail)
        self.assertEqual(vus, ["Rien n'est écrit ici"])
        self.assertEqual(sorted(p.name for p in self.root.rglob("*")), avant)

    def test_le_menu_fichier_envoie_un_dossier(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        self._dialogue(True)
        win = self.window()
        action = next(a for entree in win.menuBar().actions()
                      if entree.menu() is not None
                      for a in entree.menu().actions()
                      if a.text() == "Envoyer un dossier au Deluge…")
        with mock.patch.object(QFileDialog, "getExistingDirectory",
                               lambda *a, **k: str(self.pack)):
            action.trigger()
            self.assertTrue(_attendre_les_fils(
                lambda: (self.root / "SYNTHS" / "TJ Pack" / "Amb Air.XML").is_file()))

    def test_la_page_echantillons_envoie_dans_le_dossier_choisi(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        self._dialogue(True)
        son = _son_court(self.pc / "loose.wav")
        win = self.window()
        win.go_to("Samples")
        page = win._pages["Samples"]
        cible = None
        a_voir = [page._tree.topLevelItem(0)]
        while a_voir:
            item = a_voir.pop()
            if item.data(0, Qt.ItemDataRole.UserRole) == "SAMPLES/DRUMS/Kick":
                cible = item
            a_voir.extend(item.child(i) for i in range(item.childCount()))
        page._tree.setCurrentItem(cible)
        self.assertEqual(page._folder, "SAMPLES/DRUMS/Kick")
        with mock.patch.object(QFileDialog, "getOpenFileNames",
                               lambda *a, **k: ([str(son)], "")):
            page._send_button.click()
            self.assertTrue(_attendre_les_fils(
                lambda: (self.root / "SAMPLES/DRUMS/Kick/loose.wav").is_file()))

    def test_un_flac_s_envoie_et_arrive_en_wav(self):
        import shutil
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        from delugeapp.core import compressed

        if not compressed.available():
            self.skipTest("miniaudio absent")
        self._dialogue(True)
        flac = self.pc / "sinus24.flac"
        shutil.copyfile(Path(__file__).parent / "donnees" / flac.name, flac)
        win = self.window()
        win.go_to("Samples")
        page = win._pages["Samples"]
        filtres = []

        def choisir(_parent, _titre, _depart, filtre, *a, **k):
            filtres.append(filtre)
            return [str(flac)], ""

        with mock.patch.object(QFileDialog, "getOpenFileNames", choisir):
            page._send_button.click()
            self.assertTrue(_attendre_les_fils(
                lambda: (self.root / "SAMPLES/sinus24.wav").is_file()))
        self.assertIn("*.flac", filtres[0])
        self.assertIn("*.mp3", filtres[0])
        info = wav.probe(self.root / "SAMPLES/sinus24.wav")
        self.assertEqual((info.bit_depth, info.frames), (24, 4410))
        with mock.patch.object(compressed, "_ma", None):
            from delugeapp.ui.sendfiles import open_filter

            self.assertNotIn("*.flac", open_filter())

    def test_un_son_se_glisse_hors_de_la_liste(self):
        win = self.window()
        win.go_to("Samples")
        page = win._pages["Samples"]
        self.assertTrue(page._table.dragEnabled())
        modele = page._model
        index = modele.index(0, 0)
        self.assertTrue(modele.flags(index) & Qt.ItemFlag.ItemIsDragEnabled)
        donnees = modele.mimeData([index])
        adresses = [Path(u.toLocalFile()) for u in donnees.urls()]
        self.assertEqual(len(adresses), 1)
        self.assertTrue(adresses[0].is_file())
        self.assertEqual(adresses[0].parent.parent.parent.name, "SAMPLES")

    def test_un_fichier_s_ouvre_sur_sa_page_malgre_les_filtres(self):
        win = self.window()
        win.go_to("Samples")
        page = win._pages["Samples"]
        page._search.setText("zzz")
        page._reload()
        self.assertEqual(page._model.rowCount(), 0)
        win.go_to("Samples#SAMPLES/DRUMS/Snare/s.wav")
        lignes = page._selected_rows()
        self.assertEqual([r["rel"] for r in lignes],
                         ["SAMPLES/DRUMS/Snare/s.wav"])
        self.assertEqual(page._search.text(), "")
        win.go_to("Songs#SONGS/M.XML")
        songs = win._pages["Songs"]
        indexes = songs._table.selectionModel().selectedRows()
        self.assertEqual(
            songs._model.row_at(songs._proxy.mapToSource(indexes[0]).row())
            ["rel"], "SONGS/M.XML")


class TestLeDelugeEtLePC(CarteUsbCase):
    """L'envoi et la synchronisation face au Deluge simulé : ce qui attend,
    ce qui part, ce qui s'arrête, ce qui se raconte."""

    def _dialogue_accepte(self):
        from unittest import mock

        from PyQt6.QtWidgets import QDialog

        from delugeapp.ui.sendfiles import SendDialog

        remplacement = mock.patch.object(
            SendDialog, "exec", lambda _d: QDialog.DialogCode.Accepted)
        remplacement.start()
        self.addCleanup(remplacement.stop)

    def test_ce_qui_est_envoye_part_sur_le_deluge_et_se_raconte(self):
        self._dialogue_accepte()
        win, travail, _page = self._avec_copie()
        travail._timer.setInterval(10)
        pack = _pack_tj(Path(self._tmp.name) / "pc" / "TJ Pack")
        with self.assertLogs("delugeapp.ui.cardwork", level="INFO") as journal:
            accepte, _voile, detail, _depose = _deposer(win, pack)
            self.assertIn("par le câble USB", detail)
            self.assertTrue(self._attendre(
                lambda: (self.carte / "SYNTHS" / "TJ Pack" / "Amb Air.XML").is_file()
                and not travail.busy and not travail.pending))
        self.assertTrue((self.carte / "SAMPLES" / "TJ Pack" / "TJ SAMPLES"
                         / "TJ Kick" / "00-KICK.wav").is_file())
        dernier = travail.exchanges(1)[0]
        self.assertIn("SYNTHS/TJ Pack/Amb Air.XML", dernier.sent)
        self.assertTrue(any("envoyé : SYNTHS/TJ Pack/Amb Air.XML" in ligne
                            for ligne in journal.output), journal.output)
        self.assertNotIn("À ENVOYER", win._card_button._haut)

    def test_debranche_les_fichiers_attendent_puis_partent(self):
        win, travail, _page = self._avec_copie()
        self.lien.disconnect()
        self.assertIsNone(travail.files())
        nouveau = Path(self.ctx.settings.work_dir) / "SONGS" / "ATTENTE.XML"
        nouveau.write_bytes(b"<song attente/>")
        win._card_written()
        # Compté hors du fil de l'interface.
        self.assertTrue(self._attendre(
            lambda: travail.pending == [("SONGS/ATTENTE.XML", 15)]))
        self.assertIn("1 À ENVOYER", win._card_button._haut)
        win.go_to("Dashboard")
        tableau = win._pages["Dashboard"]
        self.assertEqual(tableau._link_state.text(), "Deluge débranché.")
        self.assertIn("1 fichier(s) attendent le Deluge",
                      tableau._link_detail.text())
        self.assertFalse(tableau._sync_button.isEnabled())
        # Rebranché : il part à la connexion.
        self.machine.brancher(self.lien)
        self.assertTrue(self.lien.connect())
        self.assertTrue(self.lien.wait_files(5.0))
        travail.on_files_known()
        self.assertTrue(self._attendre(
            lambda: (self.carte / "SONGS/ATTENTE.XML").is_file()
            and not travail.busy))
        self.assertEqual(travail.pending, [])
        self.assertNotIn("À ENVOYER", win._card_button._haut)

    def test_quand_le_deluge_joue_l_envoi_s_arrete_puis_reprend(self):
        win, travail, _page = self._avec_copie()
        travail._timer.setInterval(10)
        carte_usb = self.machine.carte_usb
        vrai = carte_usb.traite
        lien = self.lien

        def traite(data):
            reponse = vrai(data)
            if carte_usb.commandes and carte_usb.commandes[-1][0] == "write":
                lien.running = True            # on appuie sur PLAY
            return reponse

        carte_usb.traite = traite
        gros = Path(self.ctx.settings.work_dir) / "SAMPLES" / "GROS.WAV"
        contenu = bytes((i * 13) % 256 for i in range(20_000))
        gros.write_bytes(contenu)
        win._card_written()
        self.assertTrue(self._attendre(
            lambda: not travail.busy and "reprendra" in travail.message))
        self.assertFalse((self.carte / "SAMPLES/GROS.WAV").exists())
        self.assertFalse([p for p in self.carte.rglob("~DC*")])
        # On arrête la lecture : l'envoi reprend, et va au bout.
        carte_usb.traite = vrai
        lien.running = False
        travail.on_transport()
        self.assertTrue(self._attendre(
            lambda: (self.carte / "SAMPLES/GROS.WAV").is_file()
            and not travail.busy))
        self.assertEqual((self.carte / "SAMPLES/GROS.WAV").read_bytes(),
                         contenu)

    def test_ce_qui_est_arrive_du_deluge_s_ouvre_d_un_clic(self):
        win, travail, _page = self._avec_copie()
        # La création a reçu NEUF.XML par le câble ; la page Morceaux doit
        # l'avoir indexé.
        self.assertTrue(self._attendre(
            lambda: "SONGS/NEUF.XML" in self.ctx.lib.known_files("song")))
        win.go_to("Dashboard")
        tableau = win._pages["Dashboard"]
        tableau.refresh_exchanges()
        lignes = [tableau._arrivals.itemAt(i).widget()
                  for i in range(tableau._arrivals.count())]
        self.assertEqual([l.cible for l in lignes], ["Songs#SONGS/NEUF.XML"])
        self.assertTrue(tableau._arrivals_title.isVisibleTo(tableau))
        lignes[0].mouseReleaseEvent(_mouse(QEvent.Type.MouseButtonRelease, 5))
        self.assertIs(win._stack.currentWidget(), win._pages["Songs"])
        songs = win._pages["Songs"]
        indexes = songs._table.selectionModel().selectedRows()
        self.assertEqual(
            songs._model.row_at(songs._proxy.mapToSource(indexes[0]).row())
            ["rel"], "SONGS/NEUF.XML")

    def test_la_sauvegarde_se_compare_et_se_met_a_jour_hors_du_fil(self):
        import threading
        from unittest import mock

        from delugeapp.core import cardsync

        win, travail, _page = self._avec_copie()
        self.assertTrue(self._attendre(lambda: travail.backup_plan
                                       is not None))
        # NEUF.XML est sur la carte, pas dans la sauvegarde.
        self.assertEqual(travail.backup_missing(), 1)
        win.go_to("Dashboard")
        tableau = win._pages["Dashboard"]
        tableau.refresh()
        self.assertIn("sauvegarde n'a pas encore 1 fichier",
                      tableau._next_text.text())
        # Le bandeau le dit : le panneau ne le répète pas.
        self.assertFalse(tableau._backup_row.isVisibleTo(tableau))
        fils = []
        vrai = cardsync.update_backup

        def espion(*args, **kwargs):
            fils.append(threading.current_thread() is threading.main_thread())
            return vrai(*args, **kwargs)

        with mock.patch.object(cardsync, "update_backup", espion):
            tableau._next_button.click()          # « oui » à la question
            self.assertTrue(self._attendre(
                lambda: (self.sauvegarde / "SONGS/NEUF.XML").is_file()
                and len(fils) == 2))
        self.assertEqual(fils, [False, False])
        self.assertEqual((self.sauvegarde / "SONGS/NEUF.XML").read_bytes(),
                         b"<song neuf/>")
        self.assertEqual(travail.backup_missing(), 0)
        # Le bandeau a suivi sans nouveau diagnostic.
        self.assertNotIn("sauvegarde n'a pas encore",
                         tableau._next_text.text())
        # Mise à jour demandée : c'est la seule écriture voulue ici.
        self.empreinte_sauvegarde = self._empreinte(self.sauvegarde)

    def test_un_compte_ancien_ne_contredit_pas_la_synchronisation(self):
        from delugeapp.core import cardsync

        _win, travail, _page = self._avec_copie()
        travail.refresh_pending()
        ancien = travail._generation
        # Une synchronisation finit avant le compte : c'est elle qui a raison.
        travail._done((cardsync.SyncPlan(), cardsync.SyncResult(), 0.1, [],
                       "essai"))
        travail._pending_counted(ancien, [("SONGS/PERIME.XML", 1)])
        self.assertEqual(travail.pending, [])
        self.assertTrue(self._attendre(lambda: True))
        self.assertEqual(travail.pending, [])

    def test_un_travail_discret_n_efface_pas_le_message(self):
        win, travail, _page = self._avec_copie()
        win.statusBar().showMessage("12 fichier(s) posé(s) sur la carte.")
        travail.refresh_pending()
        travail.check_backup()
        self.assertTrue(self._attendre(lambda: True))
        self.assertEqual(win.statusBar().currentMessage(),
                         "12 fichier(s) posé(s) sur la carte.")

    def test_une_mise_a_jour_demandee_pendant_la_comparaison_attend(self):
        win, travail, _page = self._avec_copie()
        self.assertTrue(self._attendre(lambda: travail.backup_plan
                                       is not None))
        travail.check_backup()            # une comparaison repart…
        self.assertTrue(travail._backup_busy)
        travail.update_backup(win)        # … et l'on clique pendant ce temps
        self.assertTrue(self._attendre(
            lambda: (self.sauvegarde / "SONGS/NEUF.XML").is_file()))
        self.empreinte_sauvegarde = self._empreinte(self.sauvegarde)


# --------------------------------------------------------------------------- #
# L'interface en anglais (19 octobre 2026)
# --------------------------------------------------------------------------- #

#: Une lettre accentuée : l'anglais de l'interface n'en a aucune.
_ACCENTS = re.compile(r"[éèêëàâçùûôîïœÉÈÊÀÂÇÔÎ]")
#: Des mots qui ne sont qu'en français, et qu'un texte oublié contient
#: presque toujours.
_MOTS_FRANCAIS = re.compile(
    r"\b(le|la|les|des|du|une|aucun|aucune|avec|pour|dans|sur|est|sont|pas|"
    r"vous|votre|vos|carte|morceaux?|fichiers?|dossiers?|réglages|santé|"
    r"rien|encore|ici|cette|ces|mais|ou bien)\b", re.IGNORECASE)
#: Ce qui reste en français par choix : le nom de la langue dans son menu.
_FRANCAIS_PERMIS = {"Français"}


def _textes_visibles(fenetre) -> list[tuple[str, str]]:
    """``(origine, texte)`` de ce que la fenêtre — ou une page, un
    dialogue — montre ou explique : textes,
    titres, info-bulles, entrées de listes, en-têtes et premières lignes des
    tableaux, menus."""
    from PyQt6.QtCore import Qt as _Qt
    from PyQt6.QtGui import QAction
    from PyQt6.QtWidgets import (QAbstractButton, QAbstractItemView,
                                 QComboBox, QGroupBox, QLineEdit, QMenu,
                                 QPlainTextEdit, QTabWidget, QTextEdit)

    textes: list[tuple[str, str]] = []

    def noter(origine: str, texte) -> None:
        if isinstance(texte, str) and texte.strip():
            textes.append((origine, texte))

    noter("titre de fenêtre", fenetre.windowTitle())
    for w in fenetre.findChildren(QWidget):
        nom = type(w).__name__
        noter(nom + " (info-bulle)", w.toolTip())
        noter(nom + " (barre d'état)", w.statusTip())
        if isinstance(w, QLabel):
            noter(nom, w.text())
        elif isinstance(w, QAbstractButton):
            noter(nom, w.text())
        elif isinstance(w, QGroupBox):
            noter(nom, w.title())
        elif isinstance(w, QLineEdit):
            noter(nom + " (indication)", w.placeholderText())
        elif isinstance(w, QComboBox):
            for i in range(w.count()):
                noter(nom, w.itemText(i))
        elif isinstance(w, QTabWidget):
            for i in range(w.count()):
                noter("onglet", w.tabText(i))
                noter("onglet (info-bulle)", w.tabToolTip(i))
        elif isinstance(w, QMenu):
            noter("menu", w.title())
        elif isinstance(w, (QTextEdit, QPlainTextEdit)):
            # Le texte du manuel cite exprès des mots de l'autre langue
            # (« Français », « Été » devient « Ete ») : il est vérifié à
            # part, par ``TestLeManuelSeLit``.
            if w.objectName() != "PageManuel":
                noter(nom, w.toPlainText())
            noter(nom + " (indication)", w.placeholderText())
        if isinstance(w, QAbstractItemView) and w.model() is not None:
            modele = w.model()
            try:
                colonnes = modele.columnCount()
            except TypeError:           # un modèle de liste : une colonne
                colonnes = 1
            for c in range(colonnes):
                noter(nom + " (en-tête)", modele.headerData(
                    c, _Qt.Orientation.Horizontal,
                    _Qt.ItemDataRole.DisplayRole))
            for r in range(min(modele.rowCount(), 40)):
                for c in range(colonnes):
                    noter(nom + " (cellule)", modele.data(modele.index(r, c)))
    for action in fenetre.findChildren(QAction):
        noter("action", action.text())
        noter("action (info-bulle)", action.toolTip())
        noter("action (barre d'état)", action.statusTip())
    if hasattr(fenetre, "statusBar"):
        noter("barre d'état", fenetre.statusBar().currentMessage())
    return textes


def _a_l_air_francais(texte: str) -> bool:
    propre = texte.replace("&", "").strip()
    if propre in _FRANCAIS_PERMIS:
        return False
    return bool(_ACCENTS.search(propre) or _MOTS_FRANCAIS.search(propre))


class TestInterfaceEnAnglais(MainWindowCase):
    """L'interface entière en anglais, sans un mot de français oublié.

    Le test que l'analyse du code ne remplace pas : un texte composé à
    l'exécution, une constante traduite au mauvais endroit, une aide
    retrouvée par son libellé français — seul l'écran les montre.
    """

    def setUp(self):
        super().setUp()
        from delugeapp import i18n

        i18n.set_language("en")
        self.addCleanup(i18n.set_language, "fr")

    def _toutes_les_pages(self, win):
        from PyQt6.QtWidgets import QTabWidget

        for cle in list(win._classes):
            win.go_to(cle)
            for _ in range(4):
                _APP.processEvents()
            page = win._pages[cle]
            for onglets in page.findChildren(QTabWidget):
                for index in range(onglets.count()):
                    onglets.setCurrentIndex(index)
                    _APP.processEvents()
            yield cle, page

    def test_aucun_texte_francais_a_l_ecran(self):
        win = self.window()
        trouves: dict[str, set[str]] = {}
        pages = lus = 0
        for cle, _page in self._toutes_les_pages(win):
            pages += 1
            for origine, texte in _textes_visibles(win):
                lus += 1
                # Le dossier de la carte d'essai s'appelle « carte » : une
                # donnée, pas un texte de l'interface.
                if _a_l_air_francais(texte.replace(str(self.root), "")):
                    trouves.setdefault(texte[:120], set()).add(
                        "%s, %s" % (cle, origine))
        self.assertEqual(pages, 12, "les douze pages n'ont pas été visitées")
        # Mesuré le 19 octobre 2026 : 8 606 textes lus, dont 459 distincts
        # signalés quand l'interface est en français. Un relevé qui ne lit
        # plus rien passerait sans rien prouver.
        self.assertGreater(lus, 4000, "le relevé n'a presque rien lu")
        self.assertEqual(
            trouves, {},
            "%d texte(s) en français dans l'interface anglaise :\n%s"
            % (len(trouves), "\n".join(
                "  %r  ← %s" % (t, " ; ".join(sorted(o)[:2]))
                for t, o in sorted(trouves.items()))))

    def test_chaque_commande_s_explique_aussi_en_anglais(self):
        """Le registre d'aide désigne les commandes par leur libellé
        français : en anglais, il doit les retrouver quand même."""
        from delugeapp.ui import aide

        win = self.window()
        muettes = {}
        for cle, page in self._toutes_les_pages(win):
            restantes = aide.manquantes(page, cle)
            if restantes:
                muettes[cle] = restantes
        self.assertEqual(
            muettes, {},
            "commandes sans explication en anglais : %s"
            % "; ".join("%s : %s" % (k, ", ".join(v))
                        for k, v in muettes.items()))

    def test_ce_qu_ouvrent_les_menus_est_en_anglais(self):
        """Fenêtre « en direct », raccourcis, à propos, boîtes : ce qu'ouvre
        chaque entrée de menu parle anglais."""
        import contextlib
        from unittest import mock

        from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog,
                                     QInputDialog, QMenu, QMessageBox)

        from delugeapp.ui import tasks

        vus: list[tuple[str, str]] = []

        def boite(nom, reponse):
            def repondre(*args, **kwargs):
                vus.extend((nom, v) for v in list(args) + list(kwargs.values())
                           if isinstance(v, str))
                return reponse
            return staticmethod(repondre)

        def dialogue(fenetre):
            vus.extend(_textes_visibles(fenetre))
            return QDialog.DialogCode.Rejected

        non = QMessageBox.StandardButton.No
        # Défaits avant le ``tearDown`` : défaits après, ils rendraient
        # aux tests suivants les dialogues de la classe de base, qui
        # répondent « oui ».
        with contextlib.ExitStack() as portes:
            for classe, nom, reponse in (
                    (QMessageBox, "question", non),
                    (QMessageBox, "information", None),
                    (QMessageBox, "warning", None),
                    (QMessageBox, "critical", None),
                    (QMessageBox, "about", None),
                    (QFileDialog, "getExistingDirectory", ""),
                    (QFileDialog, "getOpenFileName", ("", "")),
                    (QFileDialog, "getOpenFileNames", ([], "")),
                    (QFileDialog, "getSaveFileName", ("", "")),
                    (QInputDialog, "getItem", ("", False))):
                portes.enter_context(mock.patch.object(
                    classe, nom,
                    boite("%s.%s" % (classe.__name__, nom), reponse)))
            portes.enter_context(mock.patch.object(QDialog, "exec", dialogue))

            win = self.window()
            avant = set(QApplication.topLevelWidgets())
            essayees = 0
            for menu in win.menuBar().findChildren(QMenu):
                for action in menu.actions():
                    if (action.isSeparator() or not action.isEnabled()
                            or action.text() == "Quit"
                            or action in win._language_actions.values()):
                        continue
                    action.trigger()
                    _APP.processEvents()
                    vus.append(("barre d'état",
                                win.statusBar().currentMessage()))
                    essayees += 1
            tasks.stop_all(3000)
            _APP.processEvents()
            ouvertes = [w for w in QApplication.topLevelWidgets()
                        if w not in avant and w.isVisible()]
            for fenetre in ouvertes:
                vus.extend(_textes_visibles(fenetre))
                fenetre.close()

        trouves = sorted({t[:120] for _o, t in vus
                          if _a_l_air_francais(t.replace(str(self.root), ""))})
        self.assertGreaterEqual(essayees, 10)
        self.assertTrue(ouvertes, "aucune fenêtre ouverte par les menus")
        self.assertEqual(trouves, [], "\n".join(trouves))

    def test_les_menus_parlent_anglais(self):
        win = self.window()
        titres = [a.text().replace("&", "") for a in win.menuBar().actions()]
        self.assertEqual(titres, ["File", "Edit", "Tools", "Language", "Help"])


class TestMenuLangue(MainWindowCase):
    """Le menu Langue : le choix est gardé, la fenêtre se rouvre."""

    def setUp(self):
        super().setUp()
        from delugeapp import i18n

        self.i18n = i18n
        self.addCleanup(i18n.set_language, "fr")

    def _action(self, win, code: str):
        from PyQt6.QtWidgets import QMenu

        menus = {m.title().replace("&", ""): m
                 for m in win.menuBar().findChildren(QMenu)}
        self.assertIn("Langue", menus)
        libelle = dict(self.i18n.LANGUAGES)[code]
        actions = [a for a in menus["Langue"].actions()
                   if a.text().replace("&", "") == libelle]
        self.assertEqual(len(actions), 1, libelle)
        return actions[0]

    def test_le_menu_coche_la_langue_affichee(self):
        win = self.window()
        self.assertTrue(self._action(win, "fr").isChecked())
        self.assertFalse(self._action(win, "en").isChecked())

    def test_choisir_l_anglais_redemarre_la_fenetre(self):
        from delugeapp.config import load_settings

        win = self.window()
        self.answer = self.mw.QMessageBox.StandardButton.Yes
        self._action(win, "en").trigger()
        _APP.processEvents()
        self.assertTrue(win.restart_requested)
        self.assertFalse(win.isVisible(), "la fenêtre devait se fermer")
        self.assertEqual(self.ctx.settings.language, "en")
        # Gardé sur le disque : c'est là que le redémarrage le relira.
        self.assertEqual(load_settings().language, "en")
        # La fenêtre elle-même ne change pas de langue : c'est la suivante.
        self.assertEqual(self.i18n.language(), "fr")

    def test_plus_tard_garde_le_choix_pour_le_prochain_demarrage(self):
        from delugeapp.config import load_settings

        win = self.window()
        self.answer = self.mw.QMessageBox.StandardButton.No
        self._action(win, "en").trigger()
        _APP.processEvents()
        self.assertFalse(win.restart_requested)
        self.assertTrue(win.isVisible())
        self.assertEqual(load_settings().language, "en")
        self.assertTrue(self._action(win, "en").isChecked())
        message = win.statusBar().currentMessage()
        self.assertIn("prochain démarrage", message)

    def test_la_langue_affichee_ne_redemande_rien(self):
        win = self.window()
        self._action(win, "fr").trigger()
        _APP.processEvents()
        self.assertFalse(win.restart_requested)
        self.assertTrue(win.isVisible())


class TestRedemarrageDansLeMemeProcessus(WidgetCase):
    """``main._run_windows`` rebâtit contexte et fenêtre tant que la fenêtre
    demande un redémarrage, et la seconde parle la langue choisie."""

    def test_la_fenetre_se_rouvre_dans_la_nouvelle_langue(self):
        import argparse
        from unittest import mock

        import main as lanceur
        from delugeapp import i18n
        from delugeapp.ui import mainwindow, theme as theme_mod

        self.addCleanup(i18n.set_language, "fr")
        langues = iter(["fr", "en"])
        contextes, fenetres, traductions = [], [], []

        class Contexte:
            def __init__(self):
                self.settings = mock.Mock(theme_accent="", language="")
                self.ferme = False

            def close(self):
                self.ferme = True

        def batir(args):
            ctx = Contexte()
            ctx.settings.language = i18n.set_language(next(langues))
            contextes.append(ctx)
            return ctx

        class Fenetre:
            def __init__(self, ctx):
                self.langue = i18n.language()
                # La première demande un redémarrage, la seconde non.
                self.restart_requested = not fenetres
                self.pending_update = "version prête %d" % len(fenetres)
                fenetres.append(self)

            def show(self):
                pass

            def deleteLater(self):
                pass

        app = mock.Mock()
        app.exec.return_value = 0
        args = argparse.Namespace(reset_db=True)
        def traduire(_app, code):
            traductions.append(code)

        with mock.patch.object(lanceur, "_build_context", batir), \
                mock.patch.object(lanceur, "_translate_qt", traduire), \
                mock.patch.object(mainwindow, "MainWindow", Fenetre), \
                mock.patch.object(theme_mod, "apply_theme",
                                  lambda *a, **k: None):
            code = lanceur._run_windows(app, args)

        self.assertEqual(code, 0)
        self.assertEqual([f.langue for f in fenetres], ["fr", "en"])
        self.assertEqual(traductions, ["fr", "en"])
        self.assertTrue(all(c.ferme for c in contextes))
        # L'index ne se vide qu'au premier démarrage.
        self.assertFalse(args.reset_db)
        # La nouvelle version prête, celle de la dernière fenêtre, passe à
        # ``main`` qui l'installe une fois tout fermé.
        self.assertEqual(args.pending_update, "version prête 1")

    def test_les_boutons_de_qt_suivent_la_langue(self):
        """« Oui / Non » en français ; en anglais, le traducteur français
        est retiré, sinon il resterait d'une fenêtre à l'autre."""
        from PyQt6.QtCore import QCoreApplication

        import main as lanceur

        # Rendre l'application de test telle qu'on l'a trouvée.
        self.addCleanup(lanceur._translate_qt, _APP,
                        "en" if lanceur._qt_translator is None else "fr")
        if lanceur._translate_qt(_APP, "fr") is None:
            self.skipTest("traduction française de Qt absente")
        self.assertEqual(QCoreApplication.translate("QPlatformTheme", "&Yes"),
                         "&Oui")
        self.assertIsNone(lanceur._translate_qt(_APP, "en"))
        self.assertIsNone(lanceur._qt_translator)
        self.assertEqual(QCoreApplication.translate("QPlatformTheme", "&Yes"),
                         "&Yes")


class TestClicsEnAnglais(InteractionCase):
    """Chaque bouton cliqué dans l'interface anglaise : ce qui s'affiche
    ensuite — barre d'état, boîtes, dialogues, sélecteurs de fichiers — est
    en anglais aussi.

    Le relevé de l'état initial ne voit pas les textes composés en réponse
    à un geste : « 3 fichier(s) corrigés », le titre d'un plan, le filtre
    d'un sélecteur de fichiers.
    """

    def setUp(self):
        super().setUp()
        from unittest import mock

        from PyQt6.QtWidgets import (QDialog, QFileDialog, QInputDialog,
                                     QMessageBox)

        from delugeapp import i18n

        i18n.set_language("en")
        self.addCleanup(i18n.set_language, "fr")
        self.vus: list[tuple[str, str]] = []

        def boite(nom, reponse):
            def repondre(*args, **kwargs):
                for valeur in list(args) + list(kwargs.values()):
                    if isinstance(valeur, str):
                        self.vus.append((nom, valeur))
                return reponse
            return staticmethod(repondre)

        def dialogue(fenetre):
            self.vus.extend(("dialogue %s, %s" % (type(fenetre).__name__, o),
                             t) for o, t in _textes_visibles(fenetre))
            return QDialog.DialogCode.Rejected

        non = QMessageBox.StandardButton.No
        portes = [
            (QMessageBox, "question", non), (QMessageBox, "information", None),
            (QMessageBox, "warning", None), (QMessageBox, "critical", None),
            (QMessageBox, "about", None),
            (QFileDialog, "getSaveFileName", ("", "")),
            (QFileDialog, "getOpenFileName", ("", "")),
            (QFileDialog, "getOpenFileNames", ([], "")),
            (QFileDialog, "getExistingDirectory", ""),
            (QInputDialog, "getText", ("", False)),
            (QInputDialog, "getMultiLineText", ("", False)),
            (QInputDialog, "getInt", (0, False)),
            (QInputDialog, "getDouble", (0.0, False)),
            (QInputDialog, "getItem", ("", False)),
        ]
        for classe, nom, reponse in portes:
            porte = mock.patch.object(
                classe, nom, boite("%s.%s" % (classe.__name__, nom), reponse))
            porte.start()
            self.addCleanup(porte.stop)
        porte = mock.patch.object(QDialog, "exec", dialogue)
        porte.start()
        self.addCleanup(porte.stop)

    def test_ce_qu_affiche_un_clic_est_en_anglais(self):
        from PyQt6.QtWidgets import QAbstractButton

        from delugeapp.ui import tasks

        boutons = 0
        for cls in self._pages():
            page = self.open(cls)
            page.status.connect(
                lambda m, n=cls.__name__: self.vus.append(
                    ("%s, barre d'état" % n, m)))
            TestClicsReels._choisir_une_ligne(page)
            tous = page.findChildren(QAbstractButton)
            for bouton in ([b for b in tous if b.isEnabled()]
                           + [b for b in tous if not b.isEnabled()]):
                bouton.setEnabled(True)
                bouton.click()
                _APP.processEvents()
                boutons += 1
            tasks.stop_all(2000)
            _APP.processEvents()
            self.vus.extend(("%s, après les clics, %s" % (cls.__name__, o), t)
                            for o, t in _textes_visibles(page))

        trouves: dict[str, set[str]] = {}
        for origine, texte in self.vus:
            if _a_l_air_francais(texte.replace(str(self.root), "")):
                trouves.setdefault(texte[:120], set()).add(origine)
        self.assertGreater(boutons, 40, "trop peu de boutons cliqués")
        self.assertGreater(len(self.vus), 2000,
                           "le relevé n'a presque rien lu")
        self.assertEqual(
            trouves, {},
            "%d texte(s) en français après un clic :\n%s"
            % (len(trouves), "\n".join(
                "  %r  ← %s" % (t, " ; ".join(sorted(o)[:2]))
                for t, o in sorted(trouves.items()))))

# --------------------------------------------------------------------------- #
# Le manuel (21 octobre 2026)
# --------------------------------------------------------------------------- #

#: Ce que le manuel anglais cite en français, exprès : le nom de la langue,
#: l'exemple d'un clip nommé dans la langue de l'interface, d'un nom
#: assaini, et des noms de dossiers écrits par l'application.
_CITATIONS_FRANCAISES = ("Français", "“Accords”", "“Été”", "TRANCHES",
                         "Carte")


def _manuels() -> dict:
    from delugeapp.ui import manuel

    return {langue: manuel.charger(langue) for langue in ("fr", "en")}


class TestLeManuelSeLit(WidgetCase):
    """Le texte des deux manuels : bien formé, complet, et le même des deux
    côtés — mêmes chapitres, mêmes sections, mêmes figures, mêmes liens."""

    @classmethod
    def setUpClass(cls):
        cls.manuels = _manuels()

    def test_les_deux_manuels_se_lisent_sans_erreur(self):
        for langue, m in self.manuels.items():
            with self.subTest(langue=langue):
                self.assertEqual(m.erreurs, [])
                self.assertGreaterEqual(len(m.parties), 4)
                self.assertGreaterEqual(len(m.chapitres), 20)
                # Mesuré à l'écriture : 13 500 mots en français, 12 600 en
                # anglais. Un manuel tronqué par une erreur de lecture
                # tomberait bien en dessous.
                self.assertGreater(len(m.texte_brut().split()), 10000)

    def test_les_deux_langues_ont_la_meme_structure(self):
        """La bascule de langue garde la place du lecteur par les ancres :
        elles doivent être les mêmes, dans le même ordre."""
        fr, en = self.manuels["fr"], self.manuels["en"]
        self.assertEqual(fr.ancres, en.ancres)
        self.assertEqual(
            [(c.ident, c.page, [a for a, _t in c.sections])
             for c in fr.chapitres],
            [(c.ident, c.page, [a for a, _t in c.sections])
             for c in en.chapitres])
        self.assertEqual([(f[0], len(f[2])) for f in fr.figures],
                         [(f[0], len(f[2])) for f in en.figures])
        self.assertEqual(sorted(set(fr.liens)), sorted(set(en.liens)))

    def test_chaque_page_a_son_chapitre(self):
        """F1 ouvre le chapitre de la page affichée : les dix en ont un."""
        from delugeapp.ui.mainwindow import _page_classes, _short_name

        for langue, m in self.manuels.items():
            for classe in _page_classes():
                cle = _short_name(classe)
                with self.subTest(langue=langue, page=cle):
                    self.assertIsNotNone(m.chapitre_de_page(cle))

    def test_chaque_renvoi_mene_quelque_part(self):
        from delugeapp.ui.mainwindow import _page_classes, _short_name

        pages = {_short_name(c) for c in _page_classes()}
        for langue, m in self.manuels.items():
            for lien in m.liens:
                with self.subTest(langue=langue, lien=lien):
                    if lien.startswith("#"):
                        self.assertIn(lien[1:], m.ancres)
                    else:
                        self.assertTrue(lien.startswith("app:"), lien)
                        cible = lien[4:]
                        self.assertTrue(cible == "@live"
                                        or cible.split("#")[0] in pages)

    def test_chaque_figure_a_ses_libelles_et_se_dessine(self):
        from delugeapp.ui import manuel_dessins as dessins

        for langue, m in self.manuels.items():
            for nom, legende, libelles in m.figures:
                with self.subTest(langue=langue, figure=nom):
                    self.assertIn(nom, dessins.FIGURES)
                    self.assertEqual(len(libelles), dessins.FIGURES[nom][1])
                    self.assertTrue(legende.strip())
                    self.assertFalse(dessins.figure(nom, libelles).isNull())

    def test_la_figure_de_la_console_montre_ses_cinq_reperes(self):
        """À l'étape Mixer, le manuel dessine la console : le spectre, les
        tranches, les retours, la sortie, le guide — cinq repères d'or, et
        les marques des points : la coche verte, le rond ambre."""
        from delugeapp.ui import manuel_dessins as dessins
        from delugeapp.ui.theme import GOLD, PAD_AMBER, PAD_GREEN

        self.assertIn("console", dessins.FIGURES)
        self.assertEqual(dessins.FIGURES["console"][1], 10)
        for langue, m in self.manuels.items():
            with self.subTest(langue=langue):
                figures = {nom: libelles for nom, _l, libelles in m.figures}
                self.assertIn("console", figures)
                self.assertEqual(len(figures["console"]), 10)
                image = dessins.figure("console", figures["console"])
                self.assertFalse(image.isNull())
                self.assertEqual(image.width(), 2000)
                vues = {image.pixelColor(x, y).name().upper()
                        for y in range(0, image.height(), 2)
                        for x in range(0, image.width(), 2)}
                for couleur in (GOLD, PAD_AMBER, PAD_GREEN):
                    self.assertIn(couleur.upper(), vues)

    def test_le_manuel_decrit_les_points_du_guide(self):
        """Les cinq points du mixage et les trois du mastering ont leur
        section, sous le nom que le guide leur donne ; le glossaire a les
        cinq mots de ces deux étapes."""
        attendus = {
            "fr": (("Les niveaux", "La place", "Le grave", "L'espace",
                    "La marge", "La couleur", "Le niveau", "Les crêtes"),
                   ("Crête vraie", "LUFS", "Marge", "Passe-haut",
                    "Pompe (sidechain)")),
            "en": (("Levels", "Placement", "Low end", "Space", "Headroom",
                    "Colour", "Loudness", "Peaks"),
                   ("True peak", "LUFS", "Headroom", "High-pass",
                    "Pump (sidechain)")),
        }
        from delugeapp.ui import manuel

        for langue, m in self.manuels.items():
            points, mots = attendus[langue]
            with self.subTest(langue=langue):
                self.assertIn("atelier-points-mixage", m.ancres)
                self.assertIn("atelier-points-mastering", m.ancres)
                self.assertIn("#atelier-points-mixage", m.liens)
                self.assertIn("#atelier-points-mastering", m.liens)
                source = manuel.chemin_source(langue).read_text(
                    encoding="utf-8")
                for point in points:
                    self.assertIn("| **%s** |" % point, source, point)
                for mot in mots:
                    self.assertIn("| %s |" % mot, source, mot)

    def test_chaque_image_se_dessine(self):
        from delugeapp.ui import manuel

        for langue, m in self.manuels.items():
            for adresse in m.images:
                with self.subTest(langue=langue, image=adresse):
                    self.assertFalse(manuel.image(adresse, m).isNull())

    def test_le_balisage_ne_se_voit_pas(self):
        """Un reste de balisage à l'écran trahit une erreur de lecture."""
        for langue, m in self.manuels.items():
            texte = m.texte_brut()
            for reste in ("**", "[[", "]]", "!!!", "@partie", "{#", "\x00",
                          "](#", "](app:"):
                with self.subTest(langue=langue, reste=reste):
                    self.assertNotIn(reste, texte)

    def test_le_francais_a_ses_espaces_insecables(self):
        """Comme dans le guide : jamais une espace ordinaire devant « : »,
        « ; », « ? », « ! », ni dans les guillemets."""
        texte = self.manuels["fr"].texte_brut()
        fautes = re.findall(r"\S {1}[:;?!](?=\s)|« \S|\S »", texte)
        self.assertEqual(fautes, [])

    def test_le_manuel_anglais_est_en_anglais(self):
        texte = self.manuels["en"].texte_brut()
        for citation in _CITATIONS_FRANCAISES:
            texte = texte.replace(citation, "")
        phrases = [p.strip() for p in re.split(r"(?<=[.:!?])\s+|\n", texte)
                   if p.strip()]
        francaises = [p[:100] for p in phrases if _a_l_air_francais(p)]
        self.assertGreater(len(phrases), 500)
        self.assertEqual(francaises, [])

    def test_la_recherche_ignore_accents_et_majuscules(self):
        from delugeapp.ui import manuel

        page = self.shown(manuel.PageDeLecture(), 900, 600)
        page.afficher(self.manuels["fr"])
        plages = page.trouver_tout("ECHANTILLON")
        self.assertGreater(len(plages), 50)
        brut = page.document().toRawText()
        for debut, fin in plages[:20]:
            self.assertEqual(manuel.ancre_de(brut[debut:fin]), "echantillon")


class TestLeManuelDansLAide(MainWindowCase):
    """Aide ▸ Manuel : chaque geste est fait comme l'utilisateur le fait —
    menu, touche, clic dans le sommaire, clic sur un bouton."""

    def _action(self, win, libelle: str):
        from PyQt6.QtWidgets import QMenu

        for menu in win.menuBar().findChildren(QMenu):
            for action in menu.actions():
                if action.text().replace("&", "") == libelle:
                    return action
        self.fail("entrée de menu introuvable : %s" % libelle)

    def _manuel(self, win):
        fenetre = win._manual_window
        self.assertIsNotNone(fenetre, "le manuel ne s'est pas ouvert")
        self._widgets.append(fenetre)
        _pump(150)
        return fenetre

    def _chapitre_lu(self, fenetre) -> str:
        chapitre = fenetre.manuel.chapitre_de(fenetre.page.ancre_visible())
        return chapitre.ident if chapitre is not None else ""

    def test_f1_ouvre_le_manuel_au_chapitre_de_la_page(self):
        win = self.window()
        action = self._action(win, "Manuel")
        self.assertEqual(action.shortcut().toString(), "F1")
        for cle, chapitre in (("Kits", "kits"), ("Health", "sante"),
                              ("Toolbox", "memo")):
            with self.subTest(page=cle):
                win.go_to(cle)
                _APP.processEvents()
                action.trigger()
                fenetre = self._manuel(win)
                self.assertTrue(fenetre.isVisible())
                self.assertEqual(self._chapitre_lu(fenetre), chapitre)
                self.assertEqual(fenetre._sommaire.currentItem().data(
                    0, Qt.ItemDataRole.UserRole), chapitre)

    def test_premiers_pas(self):
        win = self.window()
        self._action(win, "Premiers pas").trigger()
        self.assertEqual(self._chapitre_lu(self._manuel(win)), "premiers-pas")

    def test_le_manuel_parle_la_langue_de_l_interface(self):
        from delugeapp import i18n

        i18n.set_language("en")
        self.addCleanup(i18n.set_language, "fr")
        win = self.window()
        self._action(win, "Manual").trigger()
        fenetre = self._manuel(win)
        self.assertEqual(fenetre.manuel.langue, "en")
        self.assertIn("Card health", fenetre.page.toPlainText())

    def test_un_lien_ouvre_la_page_de_l_application(self):
        from PyQt6.QtCore import QUrl

        win = self.window()
        win.open_manual("non-destruction")
        fenetre = self._manuel(win)
        fenetre.page.anchorClicked.emit(QUrl("app:Health#Manquants"))
        _pump(150)
        sante = win._pages["Health"]
        self.assertIs(win._stack.currentWidget(), sante)
        self.assertEqual(sante._tabs.tabText(sante._tabs.currentIndex()),
                         "Manquants")

    def test_un_renvoi_deplace_la_lecture(self):
        from PyQt6.QtCore import QUrl

        win = self.window()
        win.open_manual("bienvenue")
        fenetre = self._manuel(win)
        fenetre.page.anchorClicked.emit(QUrl("#non-destruction"))
        _pump(150)
        self.assertEqual(self._chapitre_lu(fenetre), "non-destruction")

    def test_un_clic_dans_le_sommaire_mene_au_chapitre(self):
        from PyQt6.QtTest import QTest

        win = self.window()
        win.open_manual("bienvenue")
        fenetre = self._manuel(win)
        sommaire = fenetre._sommaire
        element = fenetre._elements["glossaire"]
        sommaire.scrollToItem(element)
        _APP.processEvents()
        QTest.mouseClick(sommaire.viewport(), Qt.MouseButton.LeftButton,
                         pos=sommaire.visualItemRect(element).center())
        _pump(150)
        self.assertEqual(self._chapitre_lu(fenetre), "glossaire")

    def test_la_bascule_de_langue_garde_la_place(self):
        win = self.window()
        win.open_manual("sauvegardes")
        fenetre = self._manuel(win)
        self.assertEqual(self._chapitre_lu(fenetre), "sante")
        fenetre._boutons_langue["en"].click()
        _pump(150)
        self.assertEqual(fenetre.manuel.langue, "en")
        self.assertIn("Back up now", fenetre.page.toPlainText())
        self.assertEqual(self._chapitre_lu(fenetre), "sante")
        fenetre._boutons_langue["fr"].click()
        _pump(150)
        self.assertEqual(fenetre.manuel.langue, "fr")
        self.assertEqual(self._chapitre_lu(fenetre), "sante")

    def test_la_recherche_se_tape_et_se_parcourt(self):
        from PyQt6.QtTest import QTest

        win = self.window()
        win.open_manual("bienvenue")
        fenetre = self._manuel(win)
        QTest.keyClicks(fenetre._champ, "copie de travail")
        _pump(400)
        total = len(fenetre._resultats)
        self.assertGreater(total, 10)
        premier = fenetre._rang
        self.assertTrue(fenetre._compte.text().endswith("/ %d" % total))
        QTest.keyClick(fenetre._champ, Qt.Key.Key_Return)
        self.assertEqual(fenetre._rang, (premier + 1) % total)
        fenetre._precedent.click()
        self.assertEqual(fenetre._rang, premier)
        self.assertEqual(len(fenetre.page.extraSelections()), total)

    def test_le_pdf_s_ecrit(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        win = self.window()
        win.open_manual()
        fenetre = self._manuel(win)
        cible = Path(self._tmp.name) / "manuel.pdf"
        with mock.patch.object(QFileDialog, "getSaveFileName",
                               staticmethod(lambda *a, **k: (str(cible),
                                                             ""))):
            fenetre._pdf.click()
        self.assertTrue(cible.is_file())
        self.assertGreater(cible.stat().st_size, 100_000)
        try:
            from PyQt6.QtPdf import QPdfDocument
        except ImportError:             # QtPdf est facultatif
            return
        document = QPdfDocument(None)
        document.load(str(cible))
        # Mesuré à l'écriture : une soixantaine de pages A4.
        self.assertGreater(document.pageCount(), 30)

    def test_le_manuel_se_ferme_avec_l_application(self):
        win = self.window()
        win.open_manual()
        fenetre = self._manuel(win)
        win.close()
        _APP.processEvents()
        self.assertFalse(fenetre.isVisible())

    def test_l_atelier_rend_ses_pistes_a_la_fermeture(self):
        """Les pistes du morceau entier pèsent des dizaines de mégaoctets
        dans le dossier temporaire : l'application les retire en partant."""
        import gc

        win = self.window()
        win.go_to("Atelier")
        atelier = win._pages["Atelier"]
        atelier._genre_buttons["techno"].click()
        atelier._compose_button.click()
        _morceau_court(atelier)
        atelier.show_stage(4)
        atelier._measure_button.click()
        self.assertTrue(_attendre_les_fils(
            lambda: atelier._song_measure is not None))
        dossier = atelier._song_tracks.folder
        self.assertTrue(any(dossier.iterdir()))
        # Sans ramasse-miettes : l'application n'en lance pas en partant.
        gc.disable()
        self.addCleanup(gc.enable)
        win.close()
        _APP.processEvents()
        self.assertFalse(dossier.exists())
        self.assertIsNone(atelier._song_tracks.folder)


class TestLeManuelDecritChaqueCommande(MainWindowCase):
    """Chaque bouton et chaque case des douze pages est cité dans le manuel,
    sous le libellé qu'il porte à l'écran, dans les deux langues.

    Le pendant de ``TestChaqueCommandeSExplique`` : une commande ajoutée
    sans un mot dans le manuel fait échouer la suite.

    La fenêtre est en mode avancé, qui montre toutes les commandes ; l'atelier
    a un morceau composé, pour que ses six étapes montrent les leurs. Un
    bouton du guide qui porte le nom d'une correction — « Jouer Si »,
    « Garder « Jouer Si » » — n'a pas de libellé à citer : le manuel décrit
    sa rangée (``studio.FREE_LABEL``).
    """

    def _libelles_des_pages(self, win) -> dict[str, set[str]]:
        from PyQt6.QtWidgets import QAbstractButton, QTabWidget

        from delugeapp.core import genres

        # Les genres du générateur sont des noms propres, cités en liste.
        exclus = {genres.genre(c).label for c in genres.genre_keys()}
        vus: dict[str, set[str]] = {}
        for cle in list(win._classes):
            win.go_to(cle)
            for _ in range(4):
                _APP.processEvents()
            page = win._pages[cle]
            if cle == "Atelier":
                page._genre_buttons["techno"].click()
                page._compose_button.click()
                _APP.processEvents()
            onglets = page.findChildren(QTabWidget) or [None]
            for groupe in onglets:
                for index in range(groupe.count() if groupe else 1):
                    if groupe is not None:
                        groupe.setCurrentIndex(index)
                        _APP.processEvents()
                    for bouton in page.findChildren(QAbstractButton):
                        if bouton.property("libelleLibre"):
                            continue
                        libelle = _libelle(bouton).replace("&", "").strip()
                        if (libelle and libelle not in exclus
                                and bouton.isVisibleTo(page)):
                            vus.setdefault(cle, set()).add(libelle)
        return vus

    def _verifier(self, langue: str) -> None:
        from delugeapp.ui import manuel

        cites = manuel.charger(langue).libelles
        self.ctx.settings.interface_level = "avance"
        win = self.window()
        absents = {cle: sorted(l for l in libelles if l not in cites)
                   for cle, libelles in self._libelles_des_pages(win).items()}
        absents = {cle: l for cle, l in absents.items() if l}
        self.assertEqual(absents, {},
                         "commandes que le manuel %s ne cite pas" % langue)

    def test_en_francais(self):
        self._verifier("fr")

    def test_en_anglais(self):
        from delugeapp import i18n

        i18n.set_language("en")
        self.addCleanup(i18n.set_language, "fr")
        self._verifier("en")


# --------------------------------------------------------------------------- #
# Le studio accompagné : ses pièces (25 novembre 2026)
# --------------------------------------------------------------------------- #

def _de_la_teinte(pixel, couleur: str, marge: int = 70) -> bool:
    """Le pixel est-il de cette teinte, à ``marge`` près par composante ?

    Un pad allumé porte un reflet et un dégradé : on reconnaît sa teinte,
    pas sa valeur exacte."""
    from PyQt6.QtGui import QColor

    c = QColor(couleur)
    return (abs(pixel.red() - c.red()) <= marge
            and abs(pixel.green() - c.green()) <= marge
            and abs(pixel.blue() - c.blue()) <= marge)


def _clic_gauche(widget, point=None) -> None:
    """Un vrai clic de souris, au milieu du widget ou à ``point``."""
    from PyQt6.QtTest import QTest

    if point is None:
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
    else:
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, point)
    _APP.processEvents()


def _fenetres_montrees(geste, attendues=()) -> list[str]:
    """Les widgets montrés **en fenêtre** pendant ``geste``, par leur classe.

    Un widget montré avant d'avoir un parent en est une, le temps d'un
    éclair : sur un vrai écran elle clignote, et la vraie fenêtre y perd la
    main — ses raccourcis clavier avec. ``attendues`` : les fenêtres qui ont
    le droit d'être là."""
    from PyQt6.QtCore import QObject

    vues: list[str] = []

    class Guetteur(QObject):
        def eventFilter(self, objet, evenement):  # noqa: N802 - API Qt
            if evenement.type() == QEvent.Type.Show \
                    and isinstance(objet, QWidget) and objet.isWindow() \
                    and not any(objet is f for f in attendues):
                vues.append(type(objet).__name__)
            return False

    guetteur = Guetteur()
    _APP.installEventFilter(guetteur)
    try:
        geste()
        _APP.processEvents()
    finally:
        _APP.removeEventFilter(guetteur)
    return vues


class TestLesTonsDuStudio(unittest.TestCase):
    """Les surfaces, les étapes et les verdicts ont leurs couleurs, dites une
    fois dans le thème."""

    def test_trois_tons_de_surface(self):
        self.assertEqual((theme.SURFACE_LO, theme.SURFACE, theme.SURFACE_HI),
                         ("#10141B", "#161B24", "#1D2430"))
        # Du plus sombre au plus clair, et tous au-dessus du fond de fenêtre.
        tons = [theme.luminance(c) for c in (
            theme.PANEL_LO, theme.SURFACE_LO, theme.SURFACE, theme.SURFACE_HI)]
        self.assertEqual(tons, sorted(tons))
        self.assertEqual(len(set(tons)), 4)

    def test_un_texte_secondaire_se_lit_sur_chaque_surface(self):
        for surface in (theme.SURFACE_LO, theme.SURFACE, theme.SURFACE_HI):
            self.assertGreaterEqual(
                theme.contrast(theme.TEXT_SOFT, surface), 4.5, surface)

    def test_six_etapes_six_couleurs(self):
        self.assertEqual(theme.STAGE_COLORS, (
            theme.PAD_AMBER, theme.PAD_GREEN, theme.PAD_BLUE,
            theme.PAD_PURPLE, theme.PAD_MAGENTA, theme.PAD_CYAN))

    def test_chaque_verdict_du_guide_a_sa_couleur(self):
        from delugeapp.core import guide

        self.assertEqual(set(theme.VERDICT_COLORS), set(guide.VERDICTS))
        self.assertEqual(theme.VERDICT_COLORS[guide.ERROR], theme.PAD_RED)
        self.assertEqual(theme.VERDICT_COLORS[guide.LISTEN], theme.PAD_AMBER)
        self.assertEqual(theme.VERDICT_COLORS[guide.MEANT], theme.PAD_GREEN)
        self.assertEqual(theme.VERDICT_COLORS[guide.SETTING], theme.PAD_CYAN)


class TestLaZoneDuStudio(WidgetCase):
    """Une zone : une surface, un titre en capitales, ses actions à droite."""

    def test_une_zone_porte_son_titre_ses_notes_et_ses_actions(self):
        from PyQt6.QtWidgets import QPushButton

        from delugeapp.ui.widgets.studio import Zone

        zone = Zone("Le morceau", theme.PAD_GREEN)
        bouton = QPushButton("+ Piste")
        zone.header().addWidget(bouton)
        contenu = QLabel("la grille")
        zone.body().addWidget(contenu)
        zone.set_notes(["boucle de 2 mesures", "1 section"])
        self.shown(zone, 600, 200)

        self.assertEqual(zone.title(), "Le morceau")
        self.assertEqual(zone.notes(), ["boucle de 2 mesures", "1 section"])
        self.assertEqual(zone.color(), theme.PAD_GREEN)
        # L'action est dans l'en-tête, à droite ; le contenu dessous.
        place = bouton.mapTo(zone, QPoint(0, 0))
        self.assertLess(place.y(), 48)
        self.assertGreater(place.x(), 300)
        self.assertGreater(contenu.mapTo(zone, QPoint(0, 0)).y(),
                           place.y() + bouton.height() - 4)
        clics = []
        bouton.clicked.connect(lambda: clics.append(1))
        _clic_gauche(bouton)
        self.assertEqual(clics, [1])

    def test_le_titre_et_la_couleur_changent(self):
        from delugeapp.ui.widgets.studio import Zone

        zone = self.shown(Zone("Plan de travail", theme.PAD_GREEN), 400, 120)
        zone.set_title("Plan de travail · Basse")
        zone.set_color(theme.PAD_BLUE)
        zone.set_notes([])
        self.assertEqual(zone.title(), "Plan de travail · Basse")
        self.assertEqual(zone.color(), theme.PAD_BLUE)
        self.assertEqual(zone.notes(), [])

    def test_les_notes_d_une_zone_s_effacent_quand_la_place_manque(self):
        """À 980 px, « 72 mesures, 2 min 53 s » et « 6 sections » poussaient
        la zone du morceau hors de la page : elles prennent la place qui
        reste, sans rien exiger."""
        from PyQt6.QtWidgets import QPushButton

        from delugeapp.ui.widgets.studio import Zone

        def zone(notes):
            z = Zone("Le morceau", theme.PAD_GREEN)
            z.header().addWidget(QPushButton("Ajouter"))
            z.set_notes(notes)
            return self.shown(z, 900, 80)

        notes = ["72 mesures, 2 min 53 s", "6 sections"]
        pleine, nue = zone(notes), zone([])
        self.assertEqual(pleine.minimumSizeHint().width(),
                         nue.minimumSizeHint().width())
        self.assertEqual(pleine.visible_notes(), notes)
        # Serrée, elle garde son titre et son bouton ; les notes s'effacent,
        # la dernière d'abord.
        etroite = pleine.minimumSizeHint().width()
        pleine.resize(etroite + 4, 80)
        _APP.processEvents()
        self.assertEqual(pleine.visible_notes(), [])
        self.assertEqual(pleine.notes(), notes)
        une = pleine.note_width(0)
        pleine.resize(etroite + une + 12, 80)
        _APP.processEvents()
        self.assertEqual(pleine.visible_notes(), notes[:1])
        pleine.resize(900, 80)
        _APP.processEvents()
        self.assertEqual(pleine.visible_notes(), notes)

    def test_une_zone_est_une_surface_aux_coins_arrondis(self):
        from delugeapp.ui.widgets.studio import Zone

        zone = self.shown(Zone("Plan de travail", theme.PAD_BLUE), 400, 160)
        image = zone.grab().toImage()
        milieu = image.pixelColor(200, 120)
        self.assertTrue(_de_la_teinte(milieu, theme.SURFACE, 8),
                        milieu.name())
        coin = image.pixelColor(1, 1)
        self.assertFalse(_de_la_teinte(coin, theme.SURFACE, 8)
                         and coin.alpha() == 255,
                         "le coin d'une zone est arrondi")
        # Son petit pad est à sa couleur.
        pad = zone.pad_rect().center()
        self.assertTrue(_de_la_teinte(
            image.pixelColor(int(pad.x()), int(pad.y())), theme.PAD_BLUE),
            image.pixelColor(int(pad.x()), int(pad.y())).name())


class TestLesEtapesDuStudio(WidgetCase):
    """Le ruban des six étapes : des pads reliés par une trace."""

    ETAPES = ["Idée", "Développer", "Structurer", "Mixer", "Masteriser",
              "Sortir"]

    def _ruban(self, largeur=900):
        from delugeapp.ui.widgets.studio import StageRibbon

        return self.shown(StageRibbon(self.ETAPES), largeur, 56)

    def test_six_etapes_qui_se_cliquent(self):
        ruban = self._ruban()
        self.assertEqual([b.text() for b in ruban.buttons], self.ETAPES)
        vus = []
        ruban.stageClicked.connect(vus.append)
        _clic_gauche(ruban.buttons[2])
        _clic_gauche(ruban.buttons[5])
        self.assertEqual(vus, [2, 5])

    def test_une_seule_etape_est_allumee_et_c_est_la_page_qui_le_dit(self):
        ruban = self._ruban()
        ruban.set_current(1)
        self.assertEqual(ruban.current(), 1)
        self.assertEqual([b.isChecked() for b in ruban.buttons],
                         [False, True, False, False, False, False])
        # Un clic demande ; il n'allume rien de lui-même : la page peut avoir
        # une question à poser avant de changer d'étape.
        _clic_gauche(ruban.buttons[4])
        self.assertEqual(ruban.current(), 1)
        self.assertEqual([b.isChecked() for b in ruban.buttons],
                         [False, True, False, False, False, False])
        # Un clic sur l'étape affichée ne l'éteint pas.
        _clic_gauche(ruban.buttons[1])
        self.assertTrue(ruban.buttons[1].isChecked())

    def test_chaque_etape_dit_ou_elle_en_est(self):
        ruban = self._ruban()
        ruban.set_status(0, "SONG047, du Deluge", True)
        ruban.set_status(1, "3 points à voir", False)
        self.assertTrue(ruban.buttons[0].is_done())
        self.assertFalse(ruban.buttons[1].is_done())
        self.assertEqual(ruban.buttons[1].status(), "3 points à voir")
        self.assertIn("3 points à voir", ruban.buttons[1].toolTip())
        self.assertIn("Développer", ruban.buttons[1].toolTip())
        # Une étape hors du ruban ne lève pas.
        ruban.set_status(9, "rien", True)

    def test_le_pad_de_l_etape_affichee_est_a_sa_couleur(self):
        ruban = self._ruban()
        ruban.set_current(2)
        image = ruban.grab().toImage()

        def teinte(rang):
            bouton = ruban.buttons[rang]
            pad = bouton.pad_rect()
            ou = bouton.mapTo(ruban, QPoint(int(pad.left() + 5),
                                            int(pad.bottom() - 6)))
            return image.pixelColor(ou)

        self.assertTrue(_de_la_teinte(teinte(2), theme.STAGE_COLORS[2]),
                        teinte(2).name())
        self.assertFalse(_de_la_teinte(teinte(4), theme.STAGE_COLORS[4]),
                         "une étape à venir a son pad éteint")
        # Une étape faite garde une lueur de sa couleur, sans être allumée.
        ruban.set_status(0, "fait", True)
        image = ruban.grab().toImage()
        faite = teinte(0)
        self.assertFalse(_de_la_teinte(faite, theme.STAGE_COLORS[0], 40))
        self.assertGreater(faite.red(), 60, "le pad d'une étape faite luit")

    def test_une_trace_relie_les_etapes(self):
        ruban = self._ruban()
        image = ruban.grab().toImage()
        for gauche, droite in zip(ruban.buttons, ruban.buttons[1:]):
            a, b = gauche.geometry(), droite.geometry()
            self.assertGreater(b.left() - a.right(), 8,
                               "il reste de la place pour la trace")
            x = (a.right() + b.left()) // 2
            # Une fenêtre a son fond : la trace s'en détache, à mi-hauteur
            # des pads, et pas douze pixels plus haut.
            self.assertNotEqual(
                image.pixelColor(x, a.center().y()),
                image.pixelColor(x, a.center().y() - 12),
                "pas de trace entre %s et %s"
                % (gauche.text(), droite.text()))

    def test_le_nom_d_une_etape_passe_avant_son_etat(self):
        """Vu à 980 px sur son brouillon : « DÉVEL… », « STRUCT… »,
        « MAST… » — la première étape, à l'état long (« Downtempo · 100 BPM
        · Do majeur »), prenait la place du nom des autres."""
        from delugeapp.ui.widgets.studio import StageRibbon

        noms = [80, 130, 130, 90, 130, 100]
        voulus = [200, 130, 150, 160, 130, 160]
        # De la place pour tout : chacune a ce qu'elle demande.
        self.assertEqual(StageRibbon.share(1000, noms, voulus), voulus)
        # Moins : les noms restent entiers, et ce qui reste va aux états
        # qui le demandent — pas aux noms longs, qui ont déjà leur place.
        self.assertEqual(StageRibbon.share(760, noms, voulus),
                         [124, 130, 137, 115, 130, 122])
        # Trop peu pour les noms : tous cèdent en proportion.
        self.assertEqual(StageRibbon.share(330, noms, voulus),
                         [n // 2 for n in noms])

        # Dans le ruban : un état plus long élargit son étape aussitôt.
        ruban = self._ruban(1800)
        courte = ruban.buttons[0].width()
        suivante = ruban.buttons[1].x()
        ruban.set_status(0, "Downtempo · 100 BPM · Do majeur", True)
        self.assertGreater(ruban.buttons[0].width(), courte)
        self.assertGreater(ruban.buttons[1].x(), suivante)
        ruban.set_status(2, "6 sections · 2 min 53", True)
        # Dès qu'il a la place des six noms, chacun l'a.
        besoin = sum(b.name_hint() for b in ruban.buttons)
        ruban.resize(besoin + 100, 56)
        _APP.processEvents()
        for bouton in ruban.buttons:
            self.assertGreaterEqual(bouton.width(), bouton.name_hint(),
                                    bouton.text())
        self.assertLessEqual(ruban.buttons[-1].geometry().right(),
                             ruban.width())
        # Plus large, l'état de la première étape reprend sa place.
        etroite = ruban.buttons[0].width()
        ruban.resize(besoin + 400, 56)
        _APP.processEvents()
        self.assertGreater(ruban.buttons[0].width(), etroite)

    def test_les_six_etapes_tiennent_dans_une_fenetre_etroite(self):
        ruban = self._ruban(700)
        self.assertLessEqual(ruban.buttons[-1].geometry().right(), 700)
        self.assertGreaterEqual(min(b.width() for b in ruban.buttons), 44)
        self.assertGreaterEqual(ruban.buttons[0].geometry().left(), 0)


class TestLaBarreDuMorceau(WidgetCase):
    """Lecture, arrêt, boucle ; le morceau sur son écran ; défaire, refaire ;
    le menu Morceau."""

    def _barre(self, largeur=900):
        from delugeapp.ui.widgets.studio import SongBar

        return self.shown(SongBar(), largeur, 56)

    def test_ses_commandes_se_cliquent(self):
        barre = self._barre()
        noms = ("play_button", "stop_button", "loop_button", "undo_button",
                "redo_button")
        vus = []
        for nom in noms:
            bouton = getattr(barre, nom)
            self.assertTrue(bouton.isVisible(), nom)
            self.assertTrue(bouton.toolTip(), "%s n'explique rien" % nom)
            self.assertTrue(bouton.accessibleName(), nom)
            bouton.clicked.connect(lambda _c=False, n=nom: vus.append(n))
            _clic_gauche(bouton)
        self.assertEqual(vus, list(noms))

    def test_ses_pads_sont_carres(self):
        """Sous le thème de l'application, la feuille de style des boutons
        ne déforme pas un pad : mesuré, l'arrêt faisait 30 × 34."""
        from delugeapp.ui.widgets.studio import GuidePanel

        barre = self._barre()
        for nom in ("play_button", "stop_button", "loop_button",
                    "undo_button", "redo_button"):
            bouton = getattr(barre, nom)
            self.assertEqual(bouton.width(), bouton.height(), nom)
        self.assertEqual((barre.stop_button.width(),
                          barre.stop_button.height()), (30, 30))
        panneau = self.shown(GuidePanel(), GuidePanel.WIDTH, 400)
        self.assertEqual((panneau.collapse_button.width(),
                          panneau.collapse_button.height()), (26, 26))

    def test_la_boucle_reste_allumee(self):
        barre = self._barre()
        self.assertTrue(barre.loop_button.isCheckable())
        avant = barre.loop_button.isChecked()
        _clic_gauche(barre.loop_button)
        self.assertNotEqual(barre.loop_button.isChecked(), avant)

    def test_le_menu_morceau_est_celui_du_bouton(self):
        barre = self._barre()
        self.assertIs(barre.menu_button.menu(), barre.menu())
        self.assertTrue(barre.menu_button.toolTip())
        self.assertEqual(barre.menu_button.text(), "Morceau")

    def test_l_ecran_dit_le_morceau(self):
        barre = self._barre()
        barre.set_summary("SONG047 · du Deluge", "72 BPM · la mineur")
        self.assertEqual(barre.summary(),
                         ("SONG047 · du Deluge", "72 BPM · la mineur"))
        # L'écran est une dalle noire, comme celui de la machine.
        image = barre.display.grab().toImage()
        fond = image.pixelColor(image.width() - 12, image.height() // 2)
        self.assertTrue(_de_la_teinte(fond, theme.OLED_BG, 16), fond.name())

    def test_a_700_px_rien_ne_sort_de_la_barre(self):
        barre = self._barre(700)
        for nom in ("play_button", "stop_button", "loop_button", "display",
                    "undo_button", "redo_button", "menu_button"):
            widget = getattr(barre, nom)
            droite = widget.mapTo(barre, QPoint(widget.width(), 0)).x()
            self.assertLessEqual(droite, 700, nom)
            self.assertGreaterEqual(widget.mapTo(barre, QPoint(0, 0)).x(), 0,
                                    nom)


class TestLaPastilleDuVerdict(WidgetCase):
    """« Erreur probable », « À écouter », « Voulu », « Réglage »."""

    def test_chaque_verdict_a_son_nom_et_sa_couleur(self):
        from delugeapp.core import guide
        from delugeapp.ui.widgets.studio import VerdictChip, verdict_color

        attendus = {guide.ERROR: "Erreur probable", guide.LISTEN: "À écouter",
                    guide.MEANT: "Voulu", guide.SETTING: "Réglage"}
        for verdict, nom in attendus.items():
            pastille = self.shown(VerdictChip(verdict), 160, 24)
            self.assertEqual(pastille.verdict(), verdict)
            self.assertEqual(pastille.text(), nom)
            self.assertEqual(verdict_color(verdict),
                             theme.VERDICT_COLORS[verdict])
            image = pastille.grab().toImage()
            point = pastille.dot_center()
            vu = image.pixelColor(int(point.x()), int(point.y()))
            self.assertTrue(_de_la_teinte(vu, theme.VERDICT_COLORS[verdict]),
                            "%s : %s" % (nom, vu.name()))

    def test_un_verdict_inconnu_ne_casse_rien(self):
        from delugeapp.ui.widgets.studio import VerdictChip, verdict_color

        pastille = self.shown(VerdictChip("jamais vu"), 160, 24)
        self.assertEqual(verdict_color("jamais vu"), theme.GOLD)
        pastille.repaint()
        self.assertTrue(pastille.text())

    def test_la_pastille_change_de_verdict(self):
        from delugeapp.core import guide
        from delugeapp.ui.widgets.studio import VerdictChip

        pastille = self.shown(VerdictChip(guide.LISTEN), 160, 24)
        pastille.set_verdict(guide.MEANT)
        self.assertEqual(pastille.text(), "Voulu")


class TestLePanneauDuGuide(WidgetCase):
    """Le guide : ce qu'il a lu, ses constats en cartes, ce qu'il propose —
    en cliquant dans le panneau."""

    def _panneau(self, projet=None, etape=1, hauteur=760, **options):
        from delugeapp.core import guide
        from delugeapp.ui.widgets.studio import GuidePanel

        panneau = self.shown(GuidePanel(), GuidePanel.WIDTH, hauteur)
        self.vus = []
        for nom in ("listenRequested", "applyRequested", "meantRequested",
                    "selected", "adviceRequested"):
            getattr(panneau, nom).connect(
                lambda *a, n=nom: self.vus.append((n,) + tuple(a)))
        panneau.nextRequested.connect(
            lambda: self.vus.append(("nextRequested",)))
        self.bilan = None
        if projet is not None:
            self.bilan = guide.analyse(projet, stage=etape)
            panneau.set_bilan(self.bilan, **options)
            _APP.processEvents()
        return panneau

    def _constat(self, verdict):
        return next(f for f in self.bilan.findings if f.verdict == verdict)

    def test_sans_morceau_le_guide_attend(self):
        panneau = self._panneau()
        panneau.set_bilan(None)
        self.assertEqual(panneau.cards(), [])
        self.assertEqual(panneau.advice_cards(), [])
        self.assertIn("attend", panneau.status_text())
        self.assertFalse(panneau.next_button.isEnabled())

    def test_un_constat_a_ecouter_devient_une_carte(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.basse_contre_arpege())
        constat = self._constat(guide.LISTEN)
        self.assertEqual([c.ident for c in panneau.cards()],
                         [f.ident for f in self.bilan.findings])
        carte = panneau.card(constat.ident)
        self.assertEqual(carte.chip.verdict(), guide.LISTEN)
        self.assertEqual(carte.title_label.text(), constat.title)
        self.assertEqual(carte.text_label.text(), constat.text)
        # « Tel quel », puis une écoute par correction, dans leur ordre.
        self.assertEqual(list(carte.listen_buttons),
                         [""] + [fix.key for fix in constat.fixes])
        self.assertEqual(carte.listen_buttons[""].text(), "Tel quel")
        self.assertEqual(carte.listen_buttons["ton"].text(), "Jouer Si")
        self.assertIn("1 point", panneau.status_text())

    def test_ecouter_tel_quel_puis_une_correction(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.basse_contre_arpege())
        constat = self._constat(guide.LISTEN)
        carte = panneau.card(constat.ident)
        _clic_gauche(carte.listen_buttons[""])
        _clic_gauche(carte.listen_buttons["autre"])
        # Écouter un constat le choisit d'abord — une fois.
        self.assertEqual(self.vus, [
            ("selected", constat.ident),
            ("listenRequested", constat.ident, ""),
            ("listenRequested", constat.ident, "autre")])

    def test_garder_garde_la_correction_conseillee(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.basse_contre_arpege())
        constat = self._constat(guide.LISTEN)
        carte = panneau.card(constat.ident)
        self.assertEqual(carte.choice(), "ton")
        self.assertIn("Jouer Si", carte.keep_button.text())
        self.assertIn("Si est dans La mineur", carte.opinion_label.text())
        _clic_gauche(carte.keep_button)
        self.assertEqual(self.vus, [("applyRequested", constat.ident, "ton")])

    def test_garder_garde_ce_qu_on_vient_d_ecouter(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.basse_contre_arpege())
        constat = self._constat(guide.LISTEN)
        carte = panneau.card(constat.ident)
        _clic_gauche(carte.listen_buttons["autre"])
        self.assertEqual(carte.choice(), "autre")
        self.assertIn("Jouer Sib dans Basse aussi", carte.keep_button.text())
        # Réécouter « tel quel » ne change pas ce qu'on garderait.
        _clic_gauche(carte.listen_buttons[""])
        self.assertEqual(carte.choice(), "autre")
        del self.vus[:]
        _clic_gauche(carte.keep_button)
        self.assertEqual(self.vus,
                         [("applyRequested", constat.ident, "autre")])

    def test_c_est_voulu(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.basse_contre_arpege())
        constat = self._constat(guide.LISTEN)
        carte = panneau.card(constat.ident)
        self.assertEqual(carte.meant_button.text(), "C'est voulu")
        _clic_gauche(carte.meant_button)
        self.assertEqual(self.vus, [("meantRequested", constat.ident)])

    def test_pourquoi_montre_les_raisons(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.basse_contre_arpege())
        constat = self._constat(guide.LISTEN)
        carte = panneau.card(constat.ident)
        self.assertFalse(carte.reasons_label.isVisible())
        _clic_gauche(carte.why_button)
        self.assertTrue(carte.reasons_label.isVisible())
        for raison in constat.reasons:
            self.assertIn(raison, carte.reasons_label.text())
        _clic_gauche(carte.why_button)
        self.assertFalse(carte.reasons_label.isVisible())
        self.assertEqual(self.vus, [], "« Pourquoi ? » ne demande rien à "
                                       "la page")

    def test_un_clic_sur_une_carte_la_choisit(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.basse_contre_arpege())
        constat = self._constat(guide.LISTEN)
        carte = panneau.card(constat.ident)
        _clic_gauche(carte.title_label)
        self.assertEqual(self.vus, [("selected", constat.ident)])
        self.assertTrue(carte.is_selected())
        self.assertEqual(panneau.selected_ident(), constat.ident)
        _clic_gauche(carte.title_label)
        self.assertEqual(self.vus[-1], ("selected", ""))
        self.assertFalse(carte.is_selected())

    def test_une_seule_carte_choisie_a_la_fois(self):
        from delugeapp.core import guide

        projet = aides_guide.basse_contre_arpege()
        # Un second constat : la gamme d'usine n'a pas suivi.
        aides_guide.piste(projet, "Arpège").clips[0].events[0].note += 1
        panneau = self._panneau(projet)
        self.assertGreaterEqual(len(panneau.cards()), 2)
        premiere, seconde = panneau.cards()[:2]
        _clic_gauche(premiere.title_label)
        _clic_gauche(seconde.title_label)
        self.assertFalse(premiere.is_selected())
        self.assertTrue(seconde.is_selected())
        self.assertEqual(panneau.selected_ident(), seconde.ident)

    def test_ecouter_une_correction_choisit_sa_carte(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.basse_contre_arpege())
        constat = self._constat(guide.LISTEN)
        carte = panneau.card(constat.ident)
        _clic_gauche(carte.listen_buttons["ton"])
        self.assertTrue(carte.is_selected())
        self.assertEqual(self.vus[0], ("selected", constat.ident))

    def test_un_constat_voulu_nomme_le_procede_et_ne_corrige_rien(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.figure_transposee())
        constat = self._constat(guide.MEANT)
        carte = panneau.card(constat.ident)
        self.assertEqual(carte.chip.verdict(), guide.MEANT)
        self.assertIn("figure transposée d'un ton", carte.title_label.text())
        self.assertEqual(carte.listen_buttons, {})
        self.assertIsNone(carte.keep_button)
        # « Compris » range la carte : le guide l'a dit, on l'a lu.
        self.assertEqual(carte.meant_button.text(), "Compris")
        _clic_gauche(carte.meant_button)
        self.assertEqual(self.vus, [("meantRequested", constat.ident)])

    def test_un_reglage_se_garde_d_un_clic(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.gamme_d_usine())
        constat = self._constat(guide.SETTING)
        carte = panneau.card(constat.ident)
        self.assertEqual(carte.chip.verdict(), guide.SETTING)
        # Une seule correction, qui ne change aucune note : rien à comparer
        # à l'oreille, donc pas d'écoute.
        self.assertEqual(carte.listen_buttons, {})
        self.assertIn("Régler la gamme sur Fa mineur",
                      carte.keep_button.text())
        _clic_gauche(carte.keep_button)
        self.assertEqual(self.vus,
                         [("applyRequested", constat.ident, "regler")])

    def test_ce_que_le_guide_a_lu_se_dit_en_pastilles(self):
        panneau = self._panneau(aides_guide.basse_contre_arpege(),
                                facts=["ton La mineur", "72 BPM", "3 pistes"])
        self.assertEqual(panneau.facts(),
                         ["ton La mineur", "72 BPM", "3 pistes"])

    def test_un_bouton_choisi_s_abrege_a_sa_graisse(self):
        """Vu sur SONG047 : « ntro · Montée · Thème · Cassure… » — coché,
        le bouton passe en gras ; abrégé à la mesure du maigre, son libellé
        débordait et perdait sa première lettre."""
        from PyQt6.QtGui import QFont

        from delugeapp.ui.widgets import studio

        libelle = "Intro · Montée · Thème · Cassure · Thème 2 · Sortie"
        bouton = studio._guide_button(libelle, "à écouter", free=True,
                                      listen=True, width=220)
        bouton.setCheckable(True)
        self.shown(bouton, 220, 30)
        maigre = bouton.measure_font().weight()
        self.assertTrue(bouton.shown_text().endswith("…"))
        bouton.setChecked(True)
        self.assertGreaterEqual(bouton.measure_font().weight(),
                                QFont.Weight.Bold)
        self.assertGreater(bouton.measure_font().weight(), maigre)
        self.assertTrue(bouton.shown_text().endswith("…"))
        self.assertTrue(libelle.startswith(bouton.shown_text()[:-1]))
        # Le libellé entier reste celui du bouton, et de son infobulle.
        self.assertEqual(bouton.text(), libelle)
        self.assertIn(libelle, bouton.toolTip())
        # Un libellé qui tient ne s'abrège pas. Et un bouton qu'on peut
        # cocher est taillé sur son libellé EN GRAS : choisi, il ne déborde
        # pas de sa place — vu sur son brouillon : « 3aisser l'ensemble de
        # 3,5 dE », rogné des deux côtés (5 px de trop sur 141).
        from PyQt6.QtGui import QFontMetricsF
        from PyQt6.QtWidgets import QStyle, QStyleOptionButton

        def place(bouton) -> float:
            option = QStyleOptionButton()
            bouton.initStyleOption(option)
            return float(bouton.style().subElementRect(
                QStyle.SubElement.SE_PushButtonContents, option,
                bouton).width())

        for texte in ("Tel quel", "Baisser l'ensemble de 3,5 dB"):
            with self.subTest(libelle=texte):
                court = studio._guide_button(texte, "à écouter", listen=True)
                court.setCheckable(True)
                court.show()
                self._widgets.append(court)
                _APP.processEvents()
                self.assertEqual(court.width(), court.sizeHint().width())
                self.assertEqual(court.shown_text(), texte)
                voulue = court.sizeHint().width()
                court.setChecked(True)
                _APP.processEvents()
                # Sa taille ne bouge pas quand on le coche…
                self.assertEqual(court.sizeHint().width(), voulue)
                self.assertEqual(court.shown_text(), texte)
                # … et le gras tient dans la place du libellé.
                self.assertLessEqual(
                    QFontMetricsF(court.measure_font()).horizontalAdvance(
                        texte), place(court) + 1.0)
        # La plateforme des essais n'a pas de police — le gras y mesure
        # comme le maigre : ce qu'il demande de plus est donné ici.
        from unittest import mock

        large = studio._guide_button("Baisser l'ensemble de 3,5 dB",
                                     "à écouter", listen=True)
        self._widgets.append(large)
        with mock.patch.object(studio, "_bold_excess",
                               return_value=0.0) as demande:
            maigre = large.sizeHint().width()
            # Un bouton qu'on ne coche pas ne demande rien.
            self.assertEqual(demande.call_count, 0)
        with mock.patch.object(studio, "_bold_excess", return_value=5.2):
            self.assertEqual(large.sizeHint().width(), maigre)
            large.setCheckable(True)
            self.assertEqual(large.sizeHint().width(), maigre + 6)
        # Plus étroit que son libellé, il l'abrège au lieu de le rogner : le
        # style coupe ce qui dépasse de sa place, au point près.
        court.resize(court.width() - 4, court.height())
        _APP.processEvents()
        self.assertTrue(court.shown_text().endswith("…"))
        self.assertLessEqual(
            QFontMetricsF(court.measure_font()).horizontalAdvance(
                court.shown_text()), place(court) + 1.0)

    def test_l_etape_affichee_passe_d_abord(self):
        """Vu sur SONG047 à l'étape Structurer : deux constats sur ses
        notes en tête du panneau, et la structure proposée — ce que l'étape
        attend — sous le bord."""
        from delugeapp.core import guide

        projet = aides_guide.basse_contre_arpege()
        panneau = self._panneau()

        def haut(carte):
            return carte.mapTo(panneau, QPoint(0, 0)).y()

        bilan = guide.analyse(projet, stage=2)
        self.assertTrue(bilan.advice, "une boucle d'une section : la "
                        "structure se propose")
        self.assertTrue(bilan.findings)
        self.assertTrue(all(f.stage == 1 for f in bilan.findings))
        panneau.set_bilan(bilan, stage=2)
        _APP.processEvents()
        self.assertLess(max(haut(c) for c in panneau.advice_cards()),
                        min(haut(c) for c in panneau.cards()))
        # À l'étape Développer, ces constats sont les siens : ils passent
        # devant ce qu'elle propose.
        bilan = guide.analyse(projet, stage=1)
        self.assertTrue(bilan.advice)
        panneau.set_bilan(bilan, stage=1)
        _APP.processEvents()
        self.assertLess(max(haut(c) for c in panneau.cards()),
                        min(haut(c) for c in panneau.advice_cards()))
        # Sans étape dite, les constats d'abord.
        panneau.set_bilan(guide.analyse(projet, stage=2))
        _APP.processEvents()
        self.assertLess(max(haut(c) for c in panneau.cards()),
                        min(haut(c) for c in panneau.advice_cards()))

    def test_un_bilan_neuf_n_ouvre_aucune_fenetre(self):
        """Une étiquette montrée avant d'avoir un parent s'ouvre en fenêtre,
        le temps d'un éclair : la vraie fenêtre y perd la main — et ses
        raccourcis clavier, Ctrl+Z le premier."""
        from delugeapp.core import guide

        panneau = self._panneau()
        raisons = pourquoi = False
        for montage in (aides_guide.figure_transposee,
                        aides_guide.basse_contre_arpege,
                        aides_guide.gamme_d_usine):
            for etape in (1, 2):
                bilan = guide.analyse(montage(), stage=etape)
                raisons = raisons or any(f.reasons for f in bilan.findings)
                pourquoi = pourquoi or any(a.why for a in bilan.advice)
                self.assertEqual(
                    _fenetres_montrees(lambda b=bilan: panneau.set_bilan(
                        b, facts=("ton La mineur",), next_text="Structurer"),
                        [panneau]),
                    [], "%s, étape %d" % (montage.__name__, etape))
        # Les montages portent bien ce qui se montrait trop tôt.
        self.assertTrue(raisons and pourquoi)
        self.assertEqual(_fenetres_montrees(lambda: panneau.set_bilan(None),
                                            [panneau]), [])

    def test_un_conseil_s_ecoute_et_se_garde(self):
        panneau = self._panneau(aides_guide.figure_transposee())
        conseil = next(a for a in self.bilan.advice
                       if a.ident == "partie:Basse")
        carte = panneau.advice_card(conseil.ident)
        self.assertEqual([c.ident for c in panneau.advice_cards()],
                         [a.ident for a in self.bilan.advice])
        self.assertEqual(carte.title_label.text(), conseil.title)
        self.assertEqual(list(carte.listen_buttons),
                         [o.key for o in conseil.options])
        self.assertEqual(carte.choice(), "option1")
        _clic_gauche(carte.listen_buttons["option2"])
        self.assertEqual(self.vus[-1],
                         ("adviceRequested", conseil.ident, "option2"))
        self.assertEqual(carte.choice(), "option2")
        self.assertIn(conseil.options[1].label, carte.keep_button.text())
        del self.vus[:]
        _clic_gauche(carte.keep_button)
        self.assertEqual(self.vus,
                         [("applyRequested", conseil.ident, "option2")])

    def test_rien_n_accroche_se_dit(self):
        projet = aides_guide.projet(
            [("Batterie", 1, {"KICK": [0, 4, 8, 12]}),
             ("Basse", 1, aides_guide.notes(*[(p, 2, 36) for p in
                                              range(0, 16, 4)])),
             ("Accords", 1, aides_guide.notes((0, 16, 60), (0, 16, 64),
                                              (0, 16, 67))),
             ("Mélodie", 1, aides_guide.notes((0, 4, 72), (4, 4, 74),
                                              (8, 8, 76)))])
        # À l'étape Sortir : ni conseil, ni point qui attende sa mesure.
        panneau = self._panneau(projet, etape=5)
        self.assertEqual(panneau.cards(), [])
        self.assertEqual(panneau.advice_cards(), [])
        self.assertEqual(panneau.point_rows(), [])
        self.assertIn("rien n'accroche", panneau.status_text())
        self.assertTrue(panneau.calm_label.isVisible())
        self.assertIn("Rien n'accroche", panneau.calm_label.text())

    def test_ensuite_mene_a_l_etape_suivante(self):
        panneau = self._panneau(aides_guide.basse_contre_arpege(),
                                next_text="Structurer : une seule section")
        self.assertIn("Structurer : une seule section",
                      panneau.next_label.text())
        self.assertTrue(panneau.next_button.isEnabled())
        _clic_gauche(panneau.next_button)
        self.assertEqual(self.vus, [("nextRequested",)])

    def test_un_nouveau_bilan_remplace_les_cartes_et_garde_le_choix(self):
        from delugeapp.core import guide

        projet = aides_guide.basse_contre_arpege()
        panneau = self._panneau(projet)
        constat = self._constat(guide.LISTEN)
        carte = panneau.card(constat.ident)
        _clic_gauche(carte.listen_buttons["autre"])
        _clic_gauche(carte.why_button)
        panneau.set_bilan(guide.analyse(projet, stage=1))
        _APP.processEvents()
        neuve = panneau.card(constat.ident)
        self.assertIsNot(neuve, carte)
        self.assertTrue(neuve.is_selected())
        self.assertEqual(neuve.choice(), "autre")
        self.assertTrue(neuve.reasons_label.isVisible())
        self.assertEqual(len(panneau.cards()), len(self.bilan.findings))

    def test_chaque_commande_du_panneau_s_explique(self):
        from PyQt6.QtWidgets import QAbstractButton

        panneau = self._panneau(aides_guide.basse_contre_arpege(),
                                next_text="Structurer")
        muets = [b.text() for b in panneau.findChildren(QAbstractButton)
                 if not b.toolTip()]
        self.assertEqual(muets, [])
        # Un libellé qui vient de la musique n'est pas une commande du
        # manuel : il le dit.
        carte = panneau.cards()[0]
        self.assertTrue(carte.listen_buttons["ton"].property("libelleLibre"))
        self.assertTrue(carte.keep_button.property("libelleLibre"))
        self.assertFalse(carte.listen_buttons[""].property("libelleLibre"))
        self.assertFalse(carte.meant_button.property("libelleLibre"))

    def test_rien_ne_depasse_la_largeur_du_panneau(self):
        from PyQt6.QtWidgets import QAbstractButton, QScrollArea

        panneau = self._panneau(aides_guide.gamme_d_usine())
        zone = panneau.findChild(QScrollArea)
        self.assertEqual(zone.horizontalScrollBar().maximum(), 0)
        for widget in panneau.findChildren(QAbstractButton) \
                + panneau.findChildren(QLabel):
            if not widget.isVisible():
                continue
            droite = widget.mapTo(panneau, QPoint(widget.width(), 0)).x()
            self.assertLessEqual(droite, panneau.width(),
                                 getattr(widget, "text", lambda: "")())

    def test_le_panneau_se_replie_en_languette(self):
        from delugeapp.ui.widgets.studio import GuidePanel

        panneau = self._panneau(aides_guide.basse_contre_arpege())
        etats = []
        panneau.collapsedChanged.connect(etats.append)
        self.assertFalse(panneau.is_collapsed())
        _clic_gauche(panneau.collapse_button)
        self.assertTrue(panneau.is_collapsed())
        self.assertEqual(panneau.maximumWidth(), GuidePanel.TAB_WIDTH)
        self.assertFalse(panneau.cards()[0].isVisible())
        _clic_gauche(panneau.collapse_button)
        self.assertFalse(panneau.is_collapsed())
        self.assertEqual(panneau.maximumWidth(), GuidePanel.WIDTH)
        self.assertEqual(etats, [True, False])

    def test_la_carte_a_ecouter_se_cercle_de_sa_couleur(self):
        from delugeapp.core import guide

        panneau = self._panneau(aides_guide.basse_contre_arpege())
        carte = panneau.card(self._constat(guide.LISTEN).ident)
        image = carte.grab().toImage()
        bord = image.pixelColor(carte.width() // 2, 0)
        fond = image.pixelColor(carte.width() - 6, carte.height() - 6)
        self.assertGreater(bord.red() - bord.blue(), 40,
                           "le bord d'une carte « à écouter » est ambre : %s"
                           % bord.name())
        self.assertLess(fond.lightness(), 60)

    # -- les points du mixage et du mastering ------------------------------- #

    def _devant(self, etape=3, note="", hauteur=760, **mesures):
        """Le panneau devant un morceau d'essai de quatre pistes, à l'étape
        Mixer (3) ou Masteriser (4) : ``(panneau, projet)``. ``mix`` : les
        champs d'une mesure du mélange écrite à la main."""
        from delugeapp.core import guide
        from delugeapp.ui.widgets.studio import GuidePanel

        projet = aides_points.morceau("Batterie", "Basse", "Accords",
                                      "Mélodie")
        if "mix" in mesures:
            mesures["measure"] = aides_points.lue(projet,
                                                  **mesures.pop("mix"))
        panneau = self.shown(GuidePanel(), GuidePanel.WIDTH, hauteur)
        self.vus = []
        for nom in ("listenRequested", "applyRequested", "meantRequested",
                    "selected"):
            getattr(panneau, nom).connect(
                lambda *a, n=nom: self.vus.append((n,) + tuple(a)))
        self.bilan = guide.analyse(projet, stage=etape, **mesures)
        panneau.set_bilan(self.bilan, stage=etape, note=note)
        # Deux tours : la zone défilante place ses cartes au second.
        _APP.processEvents()
        _APP.processEvents()
        return panneau, projet

    def test_a_l_etape_mixer_la_liste_des_cinq_points(self):
        from delugeapp.core import guide
        from delugeapp.core.guide import mixing

        # Quatre pistes toutes au centre, rien d'autre à redire.
        panneau, _projet = self._devant(mix={})
        rangees = panneau.point_rows()
        self.assertEqual([r.key for r in rangees], list(mixing.MIX_POINTS))
        self.assertEqual([r.title() for r in rangees],
                         ["Les niveaux", "La place", "Le grave", "L'espace",
                          "La marge"])
        self.assertEqual([r.state() for r in rangees],
                         ["ok", "voir", "ok", "ok", "ok"])
        self.assertEqual([r.state_text() for r in rangees],
                         ["réglé", "à voir", "réglé", "réglé", "réglé"])
        self.assertIn("1 point relevé", panneau.status_text())
        # Un point à voir porte son constat ; les autres, rien.
        place = self.bilan.points[1].finding
        self.assertEqual([r.ident for r in rangees],
                         ["", place.ident, "", "", ""])
        self.assertEqual(rangees[1].verdict(), guide.LISTEN)
        # La liste est en tête, au-dessus des cartes, et tient dans le
        # panneau.
        carte = panneau.card(place.ident)
        self.assertIsNotNone(carte)
        from delugeapp.ui.widgets.studio import PointRow

        hote = panneau.points_host
        for rangee in rangees:
            self.assertTrue(rangee.isVisibleTo(panneau), rangee.key)
            # Sous le thème de l'application : la feuille de style des
            # boutons ne lui donne pas leur hauteur, et il tient dans la
            # liste.
            self.assertEqual(rangee.height(), PointRow.HEIGHT, rangee.key)
            self.assertLessEqual(rangee.y() + rangee.height(), hote.height(),
                                 rangee.key)
            haut = rangee.mapTo(panneau, QPoint(0, 0))
            self.assertLess(haut.y() + rangee.height(),
                            carte.mapTo(panneau, QPoint(0, 0)).y() + 1)
            self.assertGreaterEqual(haut.x(), 0)
            self.assertLessEqual(haut.x() + rangee.width(), panneau.width())
            self.assertGreater(len(rangee.toolTip()), 20, rangee.key)
            self.assertIn(rangee.title(), rangee.accessibleName())
        hauteurs = [r.mapTo(panneau, QPoint(0, 0)).y() for r in rangees]
        self.assertEqual(hauteurs, sorted(hauteurs))
        self.assertEqual(len(set(hauteurs)), 5)
        # Cinq points serrés : la place est aux cartes.
        self.assertLessEqual(hote.height(), 5 * (PointRow.HEIGHT + 2))
        self.assertEqual(panneau.point_row("place"), rangees[1])
        self.assertIsNone(panneau.point_row("couleur"))

    def test_la_marque_d_un_point_dit_son_etat(self):
        """✓ réglé, en vert ; ● à voir, à la couleur de son verdict — ambre
        à écouter, rouge pour une erreur probable ; ○ pas encore mesuré, un
        cercle vide."""
        from delugeapp.core import guide

        panneau, projet = self._devant(mix=dict(sum_peak=5.0,
                                                machine_peak=4.0))
        # La sortie du Deluge n'est pas allumée dans ce projet d'essai : la
        # crête au-dessus de la pleine échelle est « à écouter ».
        self.assertEqual(panneau.point_row("marge").verdict(), guide.LISTEN)
        projet.mix.master.machine = True
        bilan = guide.analyse(projet, stage=3, measure=aides_points.lue(
            projet, sum_peak=5.0, machine_peak=4.0))
        panneau.set_bilan(bilan, stage=3)
        _APP.processEvents()
        self.assertEqual(panneau.point_row("marge").verdict(), guide.ERROR)

        def marque(cle):
            rangee = panneau.point_row(cle)
            centre = rangee.mark_center()
            return rangee.grab().toImage().pixelColor(
                int(centre.x()), int(centre.y()))

        regle, ecouter, erreur = (marque("niveaux"), marque("place"),
                                  marque("marge"))
        self.assertGreater(regle.green() - regle.red(), 40, regle.name())
        self.assertGreater(ecouter.red() - ecouter.blue(), 60, ecouter.name())
        self.assertGreater(ecouter.green(), 110, ecouter.name())
        self.assertGreater(erreur.red() - erreur.green(), 60, erreur.name())
        # Pas encore mesuré : le centre de la marque est vide — le fond.
        panneau.set_bilan(guide.analyse(projet, stage=3), stage=3)
        _APP.processEvents()
        vide = marque("niveaux")
        self.assertLess(vide.lightness(), 70, vide.name())

    def test_un_clic_sur_un_point_choisit_sa_carte(self):
        panneau, _projet = self._devant(mix={}, hauteur=420)
        place = self.bilan.points[1].finding
        carte = panneau.card(place.ident)
        self.assertFalse(carte.is_selected())
        _clic_gauche(panneau.point_row("place"))
        self.assertEqual(self.vus, [("selected", place.ident)])
        self.assertTrue(carte.is_selected())
        self.assertEqual(panneau.selected_ident(), place.ident)
        # Un second clic la laisse choisie : la liste désigne, elle ne
        # bascule pas.
        _clic_gauche(panneau.point_row("place"))
        self.assertTrue(carte.is_selected())
        self.assertEqual(self.vus, [("selected", place.ident)])
        # Un point réglé n'a pas de carte : rien ne se choisit.
        _clic_gauche(panneau.point_row("niveaux"))
        self.assertEqual(self.vus, [("selected", place.ident)])
        self.assertEqual(panneau.selected_ident(), place.ident)

    def test_un_clic_sur_un_point_amene_sa_carte_sous_les_yeux(self):
        # Deux points à voir, un panneau bas : la seconde carte est sous le
        # bord.
        panneau, _projet = self._devant(
            mix=dict(sum_peak=5.0, machine_peak=4.0), hauteur=420)
        marge = panneau.point_row("marge")
        carte = panneau.card(marge.ident)
        self.assertTrue(carte.visibleRegion().isEmpty(),
                        "la carte se voit déjà : l'essai ne prouverait rien")
        _clic_gauche(marge)
        _APP.processEvents()
        _APP.processEvents()
        self.assertTrue(carte.is_selected())
        vue = panneau._scroll.viewport()
        haut = carte.mapTo(vue, QPoint(0, 0)).y()
        self.assertGreaterEqual(haut, 0)
        self.assertLess(haut, vue.height() - 40)

    def test_sans_mesure_les_points_attendent(self):
        panneau, _projet = self._devant(
            note="Écoutez la section : je mesure le mélange.")
        rangees = panneau.point_rows()
        self.assertEqual(len(rangees), 5)
        self.assertEqual({r.state() for r in rangees}, {"attente"})
        self.assertEqual({r.state_text() for r in rangees},
                         {"pas encore mesuré"})
        self.assertEqual({r.ident for r in rangees}, {""})
        self.assertEqual(panneau.points_note(),
                         "Écoutez la section : je mesure le mélange.")
        self.assertTrue(panneau.points_note_label.isVisibleTo(panneau))
        # Rien n'est jugé encore : le guide ne dit pas que tout tient
        # debout.
        self.assertEqual(panneau.calm_label.text(), "")
        self.assertFalse(panneau.calm_label.isVisibleTo(panneau))
        self.assertIn("pas encore mesuré", panneau.status_text())
        self.assertNotIn("rien n'accroche", panneau.status_text())
        # Sans mot à dire, la ligne ne prend pas de place.
        panneau.set_bilan(self.bilan, stage=3)
        _APP.processEvents()
        self.assertEqual(panneau.points_note(), "")
        self.assertFalse(panneau.points_note_label.isVisibleTo(panneau))

    def test_a_l_etape_masteriser_la_liste_des_trois_points(self):
        from delugeapp.core.guide import mixing

        panneau, _projet = self._devant(
            etape=4, song=aides_points.entier(niveau=-20.0))
        rangees = panneau.point_rows()
        self.assertEqual([r.key for r in rangees], list(mixing.MASTER_POINTS))
        self.assertEqual([r.title() for r in rangees],
                         ["La couleur", "Le niveau", "Les crêtes"])
        self.assertEqual([r.state() for r in rangees], ["ok", "voir", "ok"])
        niveau = self.bilan.points[1].finding
        _clic_gauche(panneau.point_row("niveau"))
        self.assertEqual(self.vus, [("selected", niveau.ident)])
        # Sa carte propose d'atteindre la cible, et se garde d'un clic.
        carte = panneau.card(niveau.ident)
        self.assertIn("Atteindre -14 LUFS", carte.keep_button.text())
        _clic_gauche(carte.keep_button)
        self.assertEqual(self.vus[-1],
                         ("applyRequested", niveau.ident, "atteindre"))

    def test_ailleurs_le_panneau_n_a_pas_de_liste(self):
        from delugeapp.core import guide

        panneau, projet = self._devant(mix={})
        self.assertEqual(len(panneau.point_rows()), 5)
        for etape in (1, 2, 5):
            panneau.set_bilan(guide.analyse(projet, stage=etape),
                              stage=etape)
            _APP.processEvents()
            self.assertEqual(panneau.point_rows(), [], etape)
            self.assertFalse(panneau.points_host.isVisibleTo(panneau), etape)
        panneau.set_bilan(None)
        self.assertEqual(panneau.point_rows(), [])

    def test_la_liste_des_points_se_replie_avec_le_panneau(self):
        panneau, _projet = self._devant(mix={}, note="Un mot.")
        _clic_gauche(panneau.collapse_button)
        self.assertFalse(panneau.points_host.isVisible())
        _clic_gauche(panneau.collapse_button)
        self.assertTrue(panneau.points_host.isVisibleTo(panneau))
        self.assertTrue(panneau.points_note_label.isVisibleTo(panneau))


def _souris(widget, genre, x: float, y: float,
            touche=Qt.KeyboardModifier.NoModifier,
            bouton=Qt.MouseButton.LeftButton) -> None:
    """Un événement de souris — bouton gauche, à défaut — envoyé à
    ``widget``."""
    QApplication.sendEvent(widget, QMouseEvent(
        genre, QPointF(x, y), widget.mapToGlobal(QPointF(x, y)), bouton,
        bouton, touche))
    _APP.processEvents()


def _tirer(widget, x: float, depart: float, arrivee: float,
           touche=Qt.KeyboardModifier.NoModifier, pas: int = 1) -> None:
    """Tire ``widget`` à la souris, de ``depart`` à ``arrivee`` (ordonnées),
    en ``pas`` mouvements."""
    _souris(widget, QEvent.Type.MouseButtonPress, x, depart, touche)
    for rang in range(1, pas + 1):
        _souris(widget, QEvent.Type.MouseMove, x,
                depart + (arrivee - depart) * rang / pas, touche)
    _souris(widget, QEvent.Type.MouseButtonRelease, x, arrivee, touche)


def _molette(widget, crans: int,
             touche=Qt.KeyboardModifier.NoModifier) -> None:
    centre = widget.rect().center()
    QApplication.sendEvent(widget, _wheel(centre.x(), centre.y(),
                                          120 * crans, touche))
    _APP.processEvents()


def _double_clic(widget) -> None:
    centre = widget.rect().center()
    _souris(widget, QEvent.Type.MouseButtonDblClick, centre.x(), centre.y())


class TestLesPiecesDeLaConsole(WidgetCase):
    """Le curseur en décibels, les boutons, les vumètres, la tranche d'une
    piste, les retours, la sortie, le spectre, le niveau (chantier 2)."""

    # -- la course d'un curseur --------------------------------------------- #

    def test_la_course_du_curseur(self):
        from delugeapp.core import mixer
        from delugeapp.ui.widgets import console

        self.assertEqual(console.fader_db(0.75), 0.0)
        self.assertEqual(console.fader_db(1.0), 12.0)
        self.assertEqual(console.fader_db(0.5), -10.0)
        self.assertEqual(console.fader_db(0.25), -30.0)
        # Tout en bas — sous trois pour cent de la course — : le silence.
        self.assertEqual(console.fader_db(0.0), mixer.GAIN_FLOOR)
        self.assertEqual(console.fader_db(0.03), mixer.GAIN_FLOOR)
        self.assertGreater(console.fader_db(0.031), mixer.GAIN_FLOOR)
        self.assertEqual(console.fader_db(7.0), mixer.GAIN_MAX)
        self.assertEqual(console.fader_db(-1.0), mixer.GAIN_FLOOR)
        positions = [i / 400.0 for i in range(401)]
        niveaux = [console.fader_db(p) for p in positions]
        self.assertEqual(niveaux, sorted(niveaux))
        for p in positions:
            if p > 0.03:
                self.assertAlmostEqual(
                    console.fader_position(console.fader_db(p)), p, places=9)
        for db in (-60.0, -45.0, -30.0, -12.5, -10.0, -3.0, 0.0, 6.0, 12.0):
            self.assertAlmostEqual(
                console.fader_db(console.fader_position(db)), db, places=9)
        self.assertEqual(console.fader_position(0.0), 0.75)
        self.assertEqual(console.fader_position(-200.0), 0.0)
        self.assertEqual(console.fader_position(40.0), 1.0)

    def test_un_niveau_en_clair(self):
        from delugeapp.core import mixer
        from delugeapp.ui.widgets import console

        self.assertEqual(console.db_text(0.0), "0,0 dB")
        self.assertEqual(console.db_text(-6.25), "-6,2 dB")
        self.assertEqual(console.db_text(3.0), "+3,0 dB")
        self.assertEqual(console.db_text(mixer.GAIN_FLOOR), "silence")
        self.assertEqual(console.db_text(-0.04), "0,0 dB")

    # -- le curseur --------------------------------------------------------- #

    def _curseur(self, valeur=0.0):
        from delugeapp.ui.widgets import console

        curseur = self.shown(console.Fader(theme.PAD_BLUE), 30, 216)
        curseur.set_value(valeur)
        self.vus = []
        curseur.valueChanged.connect(lambda v: self.vus.append(round(v, 3)))
        return curseur

    def test_le_curseur_se_tire(self):
        from delugeapp.core import mixer
        from delugeapp.ui.widgets import console

        curseur = self._curseur()
        curseur.set_value(-3.0)
        self.assertEqual(self.vus, [], "montrer un niveau n'est pas le régler")
        curseur.set_value(0.0)
        self.assertEqual(curseur.value(), 0.0)
        course = curseur.travel()
        self.assertGreater(course, 150)
        depart = curseur.y_of(0.0)
        self.assertAlmostEqual(depart, curseur.y_of(curseur.value()))
        # Un dixième de la course vers le haut : de 0 dB (trois quarts) à
        # 0,85 — +4,8 dB.
        _tirer(curseur, 15, depart, depart - 0.1 * course)
        attendu = round(console.fader_db(0.85), 1)
        self.assertEqual(attendu, 4.8)
        self.assertEqual(self.vus, [attendu], "un geste, un signal")
        self.assertEqual(curseur.value(), attendu)
        # Tirer en plusieurs mouvements : un signal par pas franchi.
        del self.vus[:]
        _tirer(curseur, 15, curseur.y_of(curseur.value()),
               curseur.y_of(curseur.value()) + 0.2 * course, pas=4)
        self.assertEqual(len(self.vus), 4)
        self.assertEqual(self.vus, sorted(self.vus, reverse=True))
        self.assertAlmostEqual(self.vus[-1], round(console.fader_db(0.65), 1))
        # Tout en bas, et au-delà : le silence ; tout en haut : +12 dB.
        _tirer(curseur, 15, curseur.y_of(curseur.value()),
               curseur.height() + 40)
        self.assertEqual(curseur.value(), mixer.GAIN_FLOOR)
        _tirer(curseur, 15, curseur.y_of(curseur.value()), -40)
        self.assertEqual(curseur.value(), mixer.GAIN_MAX)
        # Un niveau se tient au dixième de décibel, entre ses bornes.
        curseur.set_value(-6.26)
        self.assertEqual(curseur.value(), -6.3)
        curseur.set_value(99.0)
        self.assertEqual(curseur.value(), mixer.GAIN_MAX)
        curseur.set_value(-99.0)
        self.assertEqual(curseur.value(), mixer.GAIN_FLOOR)
        curseur.set_value("rien")
        self.assertEqual(curseur.value(), mixer.GAIN_FLOOR)
        # Du silence, la molette remonte dans la course.
        _molette(curseur, 1)
        self.assertEqual(curseur.value(), -59.5)
        # Ni un mouvement sans clic, ni le bouton droit ne le règlent.
        curseur.set_value(0.0)
        del self.vus[:]
        _souris(curseur, QEvent.Type.MouseMove, 15, 20)
        droit = Qt.MouseButton.RightButton
        _souris(curseur, QEvent.Type.MouseButtonPress, 15,
                curseur.y_of(0.0), bouton=droit)
        _souris(curseur, QEvent.Type.MouseMove, 15, 20, bouton=droit)
        _souris(curseur, QEvent.Type.MouseButtonRelease, 15, 20,
                bouton=droit)
        self.assertEqual(self.vus, [])
        self.assertEqual(curseur.value(), 0.0)
        self.assertEqual(curseur.neutral(), 0.0)

    def test_le_curseur_se_regle_fin(self):
        curseur = self._curseur()
        course = curseur.travel()
        depart = curseur.y_of(0.0)
        # Maj : quatre fois plus fin.
        _tirer(curseur, 15, depart, depart - 0.1 * course,
               Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(self.vus, [1.2])
        # La molette : un demi-décibel par cran ; avec Maj, un dixième.
        _molette(curseur, 1)
        self.assertEqual(curseur.value(), 1.7)
        _molette(curseur, -2)
        self.assertAlmostEqual(curseur.value(), 0.7)
        _molette(curseur, 1, Qt.KeyboardModifier.ShiftModifier)
        self.assertAlmostEqual(curseur.value(), 0.8)
        # Les flèches aussi ; page haut et page bas, trois décibels.
        from PyQt6.QtTest import QTest

        curseur.setFocus()
        QTest.keyClick(curseur, Qt.Key.Key_Up)
        self.assertAlmostEqual(curseur.value(), 1.3)
        QTest.keyClick(curseur, Qt.Key.Key_Down)
        QTest.keyClick(curseur, Qt.Key.Key_Down)
        self.assertAlmostEqual(curseur.value(), 0.3)
        QTest.keyClick(curseur, Qt.Key.Key_PageDown)
        self.assertAlmostEqual(curseur.value(), -2.7)
        QTest.keyClick(curseur, Qt.Key.Key_PageUp)
        self.assertAlmostEqual(curseur.value(), 0.3)
        # Un double-clic le remet au neutre.
        del self.vus[:]
        _double_clic(curseur)
        self.assertEqual(curseur.value(), 0.0)
        self.assertEqual(self.vus, [0.0])
        _double_clic(curseur)
        self.assertEqual(self.vus, [0.0], "déjà au neutre : rien à dire")

    def test_le_curseur_dit_quand_on_le_prend_et_le_lache(self):
        """La page en fait un seul pas de [Défaire]."""
        curseur = self._curseur()
        gestes = []
        curseur.pressed.connect(lambda: gestes.append("pris"))
        curseur.released.connect(lambda: gestes.append("lâché"))
        _tirer(curseur, 15, curseur.y_of(0.0), curseur.y_of(0.0) - 30, pas=3)
        self.assertEqual(gestes, ["pris", "lâché"])
        self.assertEqual(len(self.vus), 3)
        # Un bouton relâché sans avoir rien pris ne dit rien.
        _souris(curseur, QEvent.Type.MouseButtonRelease, 15, 40)
        self.assertEqual(gestes, ["pris", "lâché"])
        # Éteint, il ne répond plus.
        del self.vus[:]
        curseur.setEnabled(False)
        _tirer(curseur, 15, curseur.y_of(curseur.value()), 10)
        _molette(curseur, 2)
        self.assertEqual(self.vus, [])
        self.assertTrue(curseur.toolTip())

    # -- le bouton ---------------------------------------------------------- #

    def _bouton(self, **reglages):
        from delugeapp.ui.widgets import console

        bouton = self.shown(console.MixKnob(**reglages), 64, 84)
        self.vus = []
        bouton.valueChanged.connect(lambda v: self.vus.append(round(v, 4)))
        return bouton

    def test_un_bouton_se_tire_et_se_remet_au_neutre(self):
        from delugeapp.ui.widgets import console

        bouton = self._bouton(label="Grave", minimum=-12.0, maximum=12.0,
                              neutral=0.0, step=0.5)
        self.assertEqual((bouton.minimum(), bouton.maximum(),
                          bouton.neutral()), (-12.0, 12.0, 0.0))
        self.assertEqual(bouton.value(), 0.0)
        bouton.set_value(3.0)
        self.assertEqual(self.vus, [], "montrer une valeur n'est pas régler")
        self.assertEqual(bouton.value(), 3.0)
        centre = bouton.rect().center()
        # Toute la course en 140 px : 35 px vers le haut, six décibels.
        self.assertEqual(console.KNOB_TRAVEL, 140.0)
        _tirer(bouton, centre.x(), centre.y(), centre.y() - 35)
        self.assertEqual(self.vus, [9.0])
        # Au-delà de la course : la butée.
        _tirer(bouton, centre.x(), centre.y(), centre.y() - 400)
        self.assertEqual(bouton.value(), 12.0)
        _tirer(bouton, centre.x(), centre.y(), centre.y() + 800)
        self.assertEqual(bouton.value(), -12.0)
        bouton.set_value(99.0)
        self.assertEqual(bouton.value(), 12.0)
        bouton.set_value(-99.0)
        self.assertEqual(bouton.value(), -12.0)
        del self.vus[:]
        _molette(bouton, -1)
        self.assertEqual(bouton.value(), -12.0)
        self.assertEqual(self.vus, [], "en butée : rien à dire")
        # La molette : un cran, un pas.
        _molette(bouton, 1)
        self.assertEqual(bouton.value(), -11.5)
        _molette(bouton, 3)
        self.assertEqual(bouton.value(), -10.0)
        from PyQt6.QtTest import QTest

        bouton.setFocus()
        QTest.keyClick(bouton, Qt.Key.Key_Up)
        self.assertEqual(bouton.value(), -9.5)
        QTest.keyClick(bouton, Qt.Key.Key_Down)
        self.assertEqual(bouton.value(), -10.0)
        QTest.keyClick(bouton, Qt.Key.Key_Right)
        QTest.keyClick(bouton, Qt.Key.Key_Right)
        QTest.keyClick(bouton, Qt.Key.Key_Left)
        self.assertEqual(bouton.value(), -9.5)
        del self.vus[:]
        _double_clic(bouton)
        self.assertEqual(bouton.value(), 0.0)
        self.assertEqual(self.vus, [0.0])
        _double_clic(bouton)
        self.assertEqual(self.vus, [0.0], "déjà au neutre : rien à dire")
        # Maj : quatre fois plus fin.
        _tirer(bouton, centre.x(), centre.y(), centre.y() - 35,
               Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(bouton.value(), 1.5)
        # Pris, lâché : un geste.
        gestes = []
        bouton.pressed.connect(lambda: gestes.append("pris"))
        bouton.released.connect(lambda: gestes.append("lâché"))
        _tirer(bouton, centre.x(), centre.y(), centre.y() - 10, pas=2)
        _souris(bouton, QEvent.Type.MouseButtonRelease, centre.x(),
                centre.y())
        self.assertEqual(gestes, ["pris", "lâché"])
        del self.vus[:]
        _souris(bouton, QEvent.Type.MouseMove, centre.x(), centre.y() - 60)
        droit = Qt.MouseButton.RightButton
        _souris(bouton, QEvent.Type.MouseButtonPress, centre.x(), centre.y(),
                bouton=droit)
        _souris(bouton, QEvent.Type.MouseMove, centre.x(), centre.y() - 60,
                bouton=droit)
        self.assertEqual(self.vus, [])

    def test_un_bouton_sans_pas_avance_d_un_quarantieme(self):
        bouton = self._bouton(minimum=0.0, maximum=2.0, neutral=7.0)
        # Un neutre hors des bornes y est ramené ; il est la valeur de
        # départ.
        self.assertEqual((bouton.neutral(), bouton.value()), (2.0, 2.0))
        _molette(bouton, -1)
        self.assertAlmostEqual(bouton.value(), 1.95)
        bouton.set_value("rien")
        self.assertEqual(bouton.value(), 2.0)
        self.assertEqual(self.vus, [1.95])

    def test_un_bouton_dit_sa_valeur_en_clair(self):
        bouton = self._bouton(label="Passe-haut", minimum=20.0,
                              maximum=400.0, neutral=20.0, step=5.0,
                              log=True)
        self.assertEqual(bouton.label(), "Passe-haut")
        self.assertEqual(bouton.text(), "")
        bouton.set_text("120 Hz")
        self.assertEqual(bouton.text(), "120 Hz")
        self.assertIn("120 Hz", bouton.toolTip())
        # Une course en fréquence : la moitié de la course est la moyenne
        # géométrique des bornes, pas leur milieu.
        centre = bouton.rect().center()
        _tirer(bouton, centre.x(), centre.y(), centre.y() - 70)
        self.assertAlmostEqual(bouton.value(), 90.0, delta=2.6)
        self.assertEqual(bouton.value() % 5.0, 0.0)
        # Un quart de course de plus, depuis là : deux fois et demie plus
        # haut, pas un quart de la plage en plus.
        _tirer(bouton, centre.x(), centre.y(), centre.y() - 35)
        self.assertAlmostEqual(bouton.value(), 190.0, delta=5.0)
        # Ses bornes changent : la valeur reste dedans.
        bouton.set_range(0.0, 1.0, 0.5)
        self.assertEqual(bouton.value(), 1.0)
        self.assertEqual(bouton.neutral(), 0.5)

    def test_un_bouton_eteint_dit_pourquoi(self):
        bouton = self._bouton(label="Pompe", minimum=0.0, maximum=1.0,
                              neutral=0.0, step=0.05)
        bouton.set_help("La pompe suit la batterie")
        self.assertIn("La pompe suit la batterie", bouton.toolTip())
        bouton.set_locked("Ce morceau n'a pas de batterie.")
        self.assertFalse(bouton.isEnabled())
        self.assertIn("pas de batterie", bouton.toolTip())
        centre = bouton.rect().center()
        _tirer(bouton, centre.x(), centre.y(), centre.y() - 50)
        _molette(bouton, 2)
        self.assertEqual(self.vus, [])
        bouton.set_locked("")
        self.assertTrue(bouton.isEnabled())
        self.assertIn("La pompe suit la batterie", bouton.toolTip())

    # -- les vumètres ------------------------------------------------------- #

    def test_la_crete_tient_puis_retombe(self):
        from delugeapp.core import mixer
        from delugeapp.ui.widgets import console

        heure = [100.0]
        vumetre = self.shown(console.LevelMeter(clock=lambda: heure[0]),
                             16, 200)
        self.assertEqual(vumetre.levels(), (mixer.FLOOR, mixer.FLOOR))
        self.assertEqual(vumetre.held(), mixer.FLOOR)
        vumetre.set_levels(-6.0, -12.0)
        self.assertEqual(vumetre.levels(), (-6.0, -12.0))
        self.assertEqual(vumetre.held(), -6.0)
        # Le son baisse : la crête tient une seconde…
        heure[0] += 0.5
        vumetre.set_levels(-30.0, -34.0)
        self.assertEqual(vumetre.held(), -6.0)
        heure[0] += 0.5
        self.assertEqual(vumetre.held(), -6.0)
        # … puis retombe de vingt décibels par seconde…
        heure[0] += 0.5
        self.assertAlmostEqual(vumetre.held(), -16.0)
        # … jusqu'au niveau qui joue.
        heure[0] += 5.0
        self.assertEqual(vumetre.held(), -30.0)
        # Une crête plus haute la relève aussitôt.
        vumetre.set_levels(-3.0, -20.0)
        self.assertEqual(vumetre.held(), -3.0)
        vumetre.reset()
        self.assertEqual(vumetre.levels(), (mixer.FLOOR, mixer.FLOOR))
        self.assertEqual(vumetre.held(), mixer.FLOOR)

    def test_le_vumetre_se_trace_a_la_hauteur_du_niveau(self):
        """Le vert en bas, l'ambre sous 0 dB, le rouge au-dessus : la
        couleur dit la hauteur, pas le niveau du moment."""
        from delugeapp.ui.widgets import console

        vumetre = self.shown(console.LevelMeter(clock=lambda: 0.0), 16, 200)
        vumetre.set_levels(6.0, -20.0)
        image = vumetre.grab().toImage()
        x_crete = vumetre.bar_x(0)
        x_moyen = vumetre.bar_x(1)

        def teinte(x, db):
            return image.pixelColor(int(x), int(vumetre.y_of(db)))

        haut = teinte(x_crete, 3.0)           # au-dessus de 0 dB : rouge
        self.assertGreater(haut.red(), haut.green() + 60)
        milieu = teinte(x_crete, -6.0)        # entre −12 et 0 : ambre
        self.assertGreater(milieu.red(), 150)
        self.assertGreater(milieu.green(), 120)
        bas = teinte(x_crete, -30.0)          # dessous : vert
        self.assertGreater(bas.green(), bas.red() + 60)
        # Le niveau moyen s'arrête à −20 dB : au-dessus, sa barre est
        # éteinte.
        eteint = teinte(x_moyen, -6.0)
        self.assertLess(max(eteint.red(), eteint.green()), 60)
        allume = teinte(x_moyen, -30.0)
        self.assertGreater(allume.green(), allume.red() + 60)
        # 0 dB est aux trois quarts de la hauteur, comme sur le curseur.
        self.assertAlmostEqual(
            (vumetre.y_of(-60.0) - vumetre.y_of(0.0))
            / (vumetre.y_of(-60.0) - vumetre.y_of(12.0)), 0.75, delta=0.02)

    # -- la tranche d'une piste --------------------------------------------- #

    def _tranche(self, nom="Basse"):
        from delugeapp.ui.widgets import console

        tranche = self.shown(console.ConsoleStrip(7, nom, theme.PAD_BLUE),
                             console.ConsoleStrip.LARGEUR, 300)
        self.vus = []
        for signal, mot in ((tranche.gainChanged, "niveau"),
                            (tranche.panChanged, "place"),
                            (tranche.sendChanged, "envoi")):
            signal.connect(lambda uid, v, m=mot:
                           self.vus.append((m, uid, round(v, 3))))
        for signal, mot in ((tranche.muteToggled, "muet"),
                            (tranche.soloToggled, "solo"),
                            (tranche.selected, "choisie")):
            signal.connect(lambda uid, m=mot: self.vus.append((m, uid)))
        return tranche

    def test_la_tranche_regle_sa_piste(self):
        from delugeapp.core import mixer

        tranche = self._tranche()
        self.assertEqual((tranche.uid, tranche.name(), tranche.color()),
                         (7, "Basse", theme.PAD_BLUE))
        reglee = mixer.Strip(gain=-6.5, pan=0.4, reverb=0.35)
        tranche.set_strip(reglee)
        self.assertEqual(self.vus, [], "montrer un mixage n'est pas le régler")
        self.assertEqual(tranche.fader.value(), -6.5)
        self.assertEqual(tranche.pan_knob.value(), 0.4)
        self.assertEqual(tranche.send_knob.value(), 0.35)
        self.assertEqual(tranche.gain_text(), "-6,5 dB")
        # Tirer le curseur : le niveau de SA piste, et sa valeur en clair.
        curseur = tranche.fader
        _tirer(curseur, curseur.width() / 2.0, curseur.y_of(-6.5),
               curseur.y_of(0.0))
        self.assertEqual(self.vus, [("niveau", 7, 0.0)])
        self.assertEqual(tranche.gain_text(), "0,0 dB")
        del self.vus[:]
        _molette(tranche.pan_knob, -1)
        _molette(tranche.send_knob, 1)
        self.assertEqual(self.vus, [("place", 7, 0.35), ("envoi", 7, 0.4)])
        # Chaque pièce dit ce qu'elle règle.
        for piece in (tranche.fader, tranche.pan_knob, tranche.send_knob,
                      tranche.mute_button, tranche.solo_button,
                      tranche.name_label):
            self.assertTrue(piece.toolTip(), piece)
        self.assertIn("35", tranche.pan_knob.toolTip())
        self.assertIn("40", tranche.send_knob.toolTip())
        self.assertEqual(tranche.pan_knob.text(), "à droite 35 %")
        self.assertEqual(tranche.send_knob.text(), "40 %")
        _molette(tranche.pan_knob, -14)
        self.assertEqual(tranche.pan_knob.text(), "à gauche 35 %")
        _double_clic(tranche.pan_knob)
        _double_clic(tranche.send_knob)
        self.assertEqual((tranche.pan_knob.text(), tranche.send_knob.text()),
                         ("centre", "éteint"))
        # Le nom d'une piste vient de la musique : le manuel ne le cite pas.
        self.assertTrue(tranche.name_label.property("libelleLibre"))

    def test_muet_et_seul_se_cliquent_sans_se_cocher(self):
        tranche = self._tranche()
        _clic_gauche(tranche.mute_button)
        _clic_gauche(tranche.solo_button)
        self.assertEqual(self.vus, [("muet", 7), ("solo", 7)])
        # La page dit ce qui s'entend ; le bouton ne se coche pas seul.
        self.assertFalse(tranche.mute_button.isChecked())
        self.assertFalse(tranche.solo_button.isChecked())
        tranche.set_listening(muted=True, solo=False)
        self.assertTrue(tranche.mute_button.isChecked())
        self.assertFalse(tranche.solo_button.isChecked())
        tranche.set_listening(muted=False, solo=True)
        self.assertFalse(tranche.mute_button.isChecked())
        self.assertTrue(tranche.solo_button.isChecked())

    def test_un_clic_sur_le_nom_choisit_la_tranche(self):
        tranche = self._tranche()
        self.assertFalse(tranche.chosen())
        _clic_gauche(tranche.name_label)
        self.assertEqual(self.vus, [("choisie", 7)])
        # La page dit laquelle est choisie.
        self.assertFalse(tranche.chosen())
        tranche.set_chosen(True)
        self.assertTrue(tranche.chosen())

    def test_un_nom_long_s_abrege_sur_sa_tranche(self):
        longue = self._tranche("47 - STRANGE TALE 4 DE LA CARTE")
        _APP.processEvents()
        self.assertTrue(longue.shown_name().startswith("47"),
                        longue.shown_name())
        self.assertTrue(longue.shown_name().endswith("…"),
                        longue.shown_name())
        self.assertEqual(longue.name(), "47 - STRANGE TALE 4 DE LA CARTE")
        self.assertIn("47 - STRANGE TALE 4 DE LA CARTE",
                      longue.name_label.toolTip())
        # Un nom court se montre tel quel. (« Kit » : sous la police des
        # essais, chaque lettre fait onze pixels.)
        courte = self._tranche("Kit")
        _APP.processEvents()
        self.assertEqual(courte.shown_name(), "Kit")

    def test_la_tranche_montre_ses_niveaux(self):
        from delugeapp.core import mixer

        tranche = self._tranche()
        tranche.set_meters(-4.0, -15.0)
        self.assertEqual(tranche.meter.levels(), (-4.0, -15.0))
        # Une piste peut dépasser 0 dB sans que rien n'écrête — la marge
        # est à la sortie : son vumètre passe à l'ambre, jamais au rouge.
        tranche.set_meters(9.0, -3.0)
        _APP.processEvents()
        vumetre = tranche.meter
        image = vumetre.grab().toImage()
        haut = image.pixelColor(int(vumetre.bar_x(0)), int(vumetre.y_of(6.0)))
        self.assertGreater(haut.red(), 150)
        self.assertGreater(haut.green(), 120, "du rouge sur une tranche")
        bas = image.pixelColor(int(vumetre.bar_x(0)), int(vumetre.y_of(-6.0)))
        self.assertGreater(bas.green(), bas.red() + 60)
        tranche.set_meters(mixer.FLOOR, mixer.FLOOR)
        tranche.meter.reset()
        self.assertEqual(tranche.meter.held(), mixer.FLOOR)

    def test_la_tranche_se_serre_quand_la_place_manque(self):
        """Sous 640 px de haut : le curseur, les vumètres, M et S restent."""
        from delugeapp.ui.widgets import console

        tranche = self._tranche()
        haute = tranche.minimumSizeHint().height()
        self.assertTrue(tranche.pan_knob.isVisibleTo(tranche))
        tranche.set_compact(True)
        _APP.processEvents()
        self.assertFalse(tranche.pan_knob.isVisibleTo(tranche))
        self.assertFalse(tranche.send_knob.isVisibleTo(tranche))
        for piece in (tranche.fader, tranche.meter, tranche.mute_button,
                      tranche.solo_button, tranche.name_label):
            self.assertTrue(piece.isVisibleTo(tranche), piece)
        self.assertLess(tranche.minimumSizeHint().height(), haute)
        self.assertLessEqual(tranche.minimumSizeHint().height(),
                             console.ConsoleStrip.HAUTEUR_SERREE)
        tranche.set_compact(False)
        _APP.processEvents()
        self.assertTrue(tranche.pan_knob.isVisibleTo(tranche))

    # -- les retours, la sortie --------------------------------------------- #

    def test_un_retour_regle_son_niveau(self):
        from delugeapp.ui.widgets import console

        retour = self.shown(console.ReturnStrip("reverb", "Réverb.",
                                                theme.PAD_CYAN),
                            console.ConsoleStrip.LARGEUR, 300)
        vus = []
        retour.levelChanged.connect(lambda cle, v: vus.append((cle, v)))
        choisis = []
        retour.selected.connect(choisis.append)
        retour.set_level(-3.0)
        self.assertEqual(vus, [])
        self.assertEqual(retour.fader.value(), -3.0)
        self.assertEqual(retour.level_text(), "-3,0 dB")
        _molette(retour.fader, 2)
        self.assertEqual(vus, [("reverb", -2.0)])
        self.assertEqual(retour.level_text(), "-2,0 dB")
        retour.set_meters(-9.0)
        self.assertEqual(retour.meter.levels()[0], -9.0)
        _clic_gauche(retour.name_label)
        self.assertEqual(choisis, ["reverb"])
        self.assertEqual((retour.key, retour.name()), ("reverb", "Réverb."))
        self.assertTrue(retour.fader.toolTip())
        # Son nom est un libellé de l'application : le manuel le cite.
        self.assertFalse(retour.name_label.property("libelleLibre"))
        self.assertIn("Réverb.", retour.name_label.toolTip())
        # Ni bouton de place ni envoi : un retour n'a que son niveau.
        self.assertFalse(retour._knobs.isVisibleTo(retour))
        retour.set_compact(False)
        self.assertFalse(retour._knobs.isVisibleTo(retour))

    def test_la_sortie_regle_la_marge_et_dit_le_niveau(self):
        from delugeapp.ui.widgets import console

        sortie = self.shown(console.OutputStrip(),
                            console.ConsoleStrip.LARGEUR + 12, 300)
        vus = []
        sortie.gainChanged.connect(vus.append)
        sortie.set_gain(-12.0)
        self.assertEqual(vus, [])
        self.assertEqual(sortie.gain_text(), "-12,0 dB")
        _molette(sortie.fader, 1)
        self.assertEqual(vus, [-11.5])
        # Rien ne joue : aucun chiffre inventé.
        self.assertEqual(sortie.loudness_text(), "— LUFS")
        self.assertEqual(sortie.limiter_text(), "")
        sortie.set_meters(-2.0, -14.0)
        sortie.set_loudness(-14.2)
        self.assertEqual(sortie.loudness_text(), "-14,2 LUFS")
        # À la sortie, le rouge veut dire quelque chose : la pleine échelle.
        sortie.set_meters(3.0, -6.0)
        _APP.processEvents()
        vumetre = sortie.meter
        image = vumetre.grab().toImage()
        rouge = image.pixelColor(int(vumetre.bar_x(0)),
                                 int(vumetre.y_of(2.0)))
        self.assertGreater(rouge.red(), rouge.green() + 60)
        ambre = image.pixelColor(int(vumetre.bar_x(0)),
                                 int(vumetre.y_of(-3.0)))
        self.assertGreater(ambre.green(), 120)
        vert = image.pixelColor(int(vumetre.bar_x(0)),
                                int(vumetre.y_of(-20.0)))
        self.assertGreater(vert.green(), vert.red() + 60)
        # Le limiteur qui retient se dit ; au repos, rien.
        sortie.set_limiter(3.4)
        self.assertEqual(sortie.limiter_text(), "limiteur -3,4 dB")
        # Au-delà de dix décibels, la décimale n'apprend rien — et la ligne
        # sortirait de la tranche.
        sortie.set_limiter(9.94)
        self.assertEqual(sortie.limiter_text(), "limiteur -9,9 dB")
        sortie.set_limiter(11.8)
        self.assertEqual(sortie.limiter_text(), "limiteur -12 dB")
        sortie.set_limiter(0.04)
        self.assertEqual(sortie.limiter_text(), "")
        sortie.set_loudness(float("-inf"))
        self.assertEqual(sortie.loudness_text(), "— LUFS")
        self.assertTrue(sortie.fader.toolTip())

    # -- le spectre --------------------------------------------------------- #

    def test_le_spectre_trace_chaque_piste_et_le_recouvrement(self):
        from delugeapp.ui.widgets import console

        spectre = self.shown(console.MixSpectrum(), 320, 160)
        self.assertTrue(spectre.empty_text())
        frequences = [31.5, 63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0,
                      4000.0, 8000.0, 16000.0]
        basse = [-12.0, -6.0, -9.0, -20.0, -32.0, -45.0, -60.0, -70.0,
                 -80.0, -90.0]
        nappe = [-70.0, -55.0, -40.0, -22.0, -14.0, -10.0, -12.0, -20.0,
                 -30.0, -42.0]
        spectre.set_tracks([(1, theme.PAD_BLUE, frequences, basse),
                            (2, theme.PAD_PURPLE, frequences, nappe)])
        self.assertEqual(spectre.tracks(), [1, 2])
        # L'axe est logarithmique : une octave, la même largeur partout.
        self.assertAlmostEqual(spectre.x_of(200.0) - spectre.x_of(100.0),
                               spectre.x_of(2000.0) - spectre.x_of(1000.0),
                               delta=0.01)
        self.assertLess(spectre.x_of(50.0), spectre.x_of(5000.0))
        sans = spectre.grab().toImage()
        spectre.set_overlap((50.0, 90.0))
        self.assertEqual(spectre.overlap(), (50.0, 90.0))
        self.assertEqual(spectre.overlap_text(), "50–90 Hz")
        avec = spectre.grab().toImage()
        # En ambre, la bande du recouvrement — du haut en bas du tracé ; à
        # côté, rien ne bouge.
        x_dedans = int((spectre.x_of(50.0) + spectre.x_of(90.0)) / 2.0)
        x_dehors = int(spectre.x_of(3000.0))
        y = spectre.plot_rect().top() + 30

        def ambre(image, x):
            teinte = image.pixelColor(x, int(y))
            return teinte.red() + teinte.green() - 2 * teinte.blue()

        self.assertGreater(ambre(avec, x_dedans), ambre(sans, x_dedans) + 20)
        self.assertEqual(avec.pixelColor(x_dehors, int(y)),
                         sans.pixelColor(x_dehors, int(y)))
        spectre.set_overlap(None)
        self.assertIsNone(spectre.overlap())
        self.assertEqual(spectre.overlap_text(), "")
        # La piste grave est plus haute dans le grave, la nappe dans le
        # médium.
        grave = sans.pixelColor(int(spectre.x_of(63.0)),
                                int(spectre.y_of(-10.0)))
        self.assertGreater(grave.blue(), grave.red())
        spectre.set_tracks([])
        self.assertEqual(spectre.tracks(), [])
        # Une bande donnée à l'envers se range ; une fréquence hors de
        # l'axe se pose à son bord.
        spectre.set_overlap((90.0, 50.0))
        self.assertEqual(spectre.overlap(), (50.0, 90.0))
        self.assertEqual(spectre.x_of(1.0), spectre.x_of(20.0))
        self.assertEqual(spectre.x_of(90000.0), spectre.x_of(20000.0))
        self.assertAlmostEqual(spectre.x_of(20.0), spectre.plot_rect().left())
        self.assertAlmostEqual(spectre.x_of(20000.0),
                               spectre.plot_rect().right())
        # Une piste sans mesure lisible n'est pas tracée.
        spectre.set_tracks([(1, theme.PAD_BLUE, frequences, basse),
                            (5, theme.PAD_GREEN, [], []),
                            (6, theme.PAD_GREEN, [100.0, 200.0],
                             [float("nan"), float("-inf")])])
        self.assertEqual(spectre.tracks(), [1])
        # Le haut de l'échelle suit la plus haute bande, par six décibels ;
        # soixante décibels plus bas, le fond.
        cadre = spectre.plot_rect()
        self.assertAlmostEqual(spectre.y_of(0.0), cadre.top())
        self.assertAlmostEqual(spectre.y_of(-60.0), cadre.bottom())
        self.assertAlmostEqual(spectre.y_of(-200.0), cadre.bottom())
        self.assertAlmostEqual(spectre.y_of(-30.0), cadre.center().y())

    def test_la_piste_choisie_passe_devant(self):
        from delugeapp.ui.widgets import console

        spectre = self.shown(console.MixSpectrum(), 320, 160)
        frequences = [100.0, 1000.0, 10000.0]
        spectre.set_tracks([(1, "#0000FF", frequences, [-6.0, -6.0, -6.0]),
                            (2, "#FF0000", frequences, [-6.0, -6.0, -6.0])])
        x, y = int(spectre.x_of(1000.0)), int(spectre.y_of(-30.0))

        def teinte():
            return spectre.grab().toImage().pixelColor(x, y)

        spectre.set_chosen(1)
        bleue = teinte()
        spectre.set_chosen(2)
        rouge = teinte()
        self.assertGreater(bleue.blue(), bleue.red())
        self.assertGreater(rouge.red(), rouge.blue())
        spectre.set_chosen(None)
        self.assertNotEqual(teinte(), bleue)
        # Les deux courbes se superposent : le trait qu'on voit est celui
        # de la piste choisie, tracée la dernière.
        trait = int(round(spectre.y_of(-6.0)))
        for choisie, devant, derriere in ((1, "blue", "red"),
                                          (2, "red", "blue")):
            spectre.set_chosen(choisie)
            point = spectre.grab().toImage().pixelColor(x, trait)
            self.assertGreater(getattr(point, devant)(),
                               getattr(point, derriere)(), choisie)

    # -- le niveau du morceau ----------------------------------------------- #

    def test_sans_mesure_le_niveau_dit_a_mesurer(self):
        from delugeapp.ui.widgets import console

        niveau = self.shown(console.LoudnessMeter(), 240, 150)
        lignes = niveau.text_lines()
        self.assertIn("à mesurer", lignes)
        self.assertFalse(any(c.isdigit() for ligne in lignes for c in ligne),
                         lignes)
        # La cible se dit dès qu'elle est choisie : c'est un réglage, pas
        # une mesure.
        niveau.set_reading(None, -14.0, None, None)
        lignes = niveau.text_lines()
        self.assertIn("à mesurer", lignes)
        self.assertIn("cible -14 LUFS", lignes)
        niveau.set_reading(-13.8, -14.0, -1.0, 6.2)
        self.assertEqual(niveau.text_lines(),
                         ["-13,8 LUFS", "cible -14 LUFS",
                          "crête vraie -1,0 dB", "plage 6,2 LU"])
        self.assertEqual(niveau.verdict(), "juste")
        niveau.set_reading(-18.5, -14.0, -3.0, 9.0)
        self.assertEqual(niveau.verdict(), "bas")
        niveau.set_reading(-10.0, -14.0, -1.0, 4.0)
        self.assertEqual(niveau.verdict(), "fort")
        # Sans cible (« libre ») : le niveau se lit, sans verdict.
        niveau.set_reading(-10.0, None, -1.0, 4.0)
        self.assertEqual(niveau.verdict(), "")
        self.assertEqual(niveau.text_lines()[:2], ["-10,0 LUFS", "sans cible"])
        # En écoute, le niveau court suit la lecture.
        niveau.set_live(-12.4)
        self.assertEqual(niveau.live(), -12.4)
        niveau.set_live(None)
        self.assertIsNone(niveau.live())
        niveau.set_live(float("-inf"))
        self.assertIsNone(niveau.live())
        niveau.set_reading(float("-inf"), -14.0, float("nan"), None)
        self.assertEqual(niveau.text_lines(), ["à mesurer", "cible -14 LUFS"])
        self.assertEqual(niveau.verdict(), "")
        # À un LU de la cible, c'est juste ; au-delà, non.
        niveau.set_reading(-15.0, -14.0, -1.0, 6.0)
        self.assertEqual(niveau.verdict(), "juste")
        niveau.set_reading(-12.9, -14.0, -1.0, 6.0)
        self.assertEqual(niveau.verdict(), "fort")
        # Une mesure périmée se dit : les chiffres restent, grisés.
        niveau.set_reading(-13.8, -14.0, -1.0, 6.2)
        self.assertFalse(niveau.stale())
        niveau.set_stale(True)
        self.assertTrue(niveau.stale())
        self.assertEqual(niveau.text_lines()[:2],
                         ["-13,8 LUFS", "à remesurer"])
        # Une mesure neuve n'est plus périmée ; sans mesure, rien à refaire.
        niveau.set_reading(-13.8, -14.0, -1.0, 6.2)
        self.assertFalse(niveau.stale())
        niveau.set_reading(None, -14.0, None, None)
        niveau.set_stale(True)
        self.assertNotIn("à remesurer", niveau.text_lines())

    def test_le_limiteur_qui_travaille_se_lit_sous_la_plage(self):
        """Pousser le niveau a un prix : ce que le limiteur retient, en
        moyenne sur le morceau, se lit avec la mesure — et rien quand il ne
        travaille pas."""
        from PyQt6.QtGui import QFontMetricsF

        from delugeapp.ui.widgets import console

        niveau = self.shown(console.LoudnessMeter(), 240, 150)
        niveau.set_reading(-9.2, -9.0, -1.0, 4.1, 2.34)
        self.assertEqual(niveau.text_lines(),
                         ["-9,2 LUFS", "cible -9 LUFS", "crête vraie -1,0 dB",
                          "plage 4,1 LU", "limiteur -2,3 dB"])
        for repos in (0.04, 0.0, float("nan"), None):
            niveau.set_reading(-13.8, -14.0, -1.0, 6.2, repos)
            self.assertEqual(niveau.text_lines()[-1], "plage 6,2 LU", repos)
        niveau.set_reading(-13.8, -14.0, -1.0, 6.2)
        self.assertEqual(niveau.text_lines()[-1], "plage 6,2 LU")
        # Sans mesure, aucun chiffre — pas même celui-là.
        niveau.set_reading(None, -9.0, None, None, 2.34)
        self.assertEqual(niveau.text_lines(), ["à mesurer", "cible -9 LUFS"])
        # Au plus long — périmée, limiteur au travail —, cinq lignes sous la
        # barre : sa hauteur minimale les contient.
        niveau.set_reading(-9.2, -9.0, -1.0, 4.1, 2.34)
        niveau.set_stale(True)
        self.assertEqual(len(niveau.text_lines()), 6)
        pas = QFontMetricsF(console._font(8.0, 500)).height() + 1.0
        self.assertGreaterEqual(niveau.minimumHeight(), 48.0 + 5 * pas)
        self.assertLess(niveau.minimumHeight(), 48.0 + 6 * pas)


class TestLeVoletTranche(WidgetCase):
    """Le volet Tranche de la console : tous les boutons de la piste choisie
    — ou ceux d'un retour —, chacun avec sa valeur en clair."""

    def _volet(self, avance=False):
        from delugeapp.ui.widgets import console

        volet = self.shown(console.StripPane(), 290, 220)
        volet.set_advanced(avance)
        volet.set_subject("strip", "Basse", theme.PAD_BLUE)
        _APP.processEvents()
        self.vus = []
        volet.changed.connect(
            lambda cle, valeur: self.vus.append((cle, valeur)))
        return volet

    def test_les_boutons_d_une_piste(self):
        volet = self._volet()
        self.assertEqual(volet.subject(), "strip")
        self.assertEqual(volet.title_label.text(), "Basse")
        self.assertFalse(volet.hint_label.isVisibleTo(volet))
        self.assertEqual(volet.shown_keys(), [
            "pan", "low_cut", "low", "mid", "high", "comp", "duck", "reverb",
            "echo"])
        for cle in volet.shown_keys():
            bouton = volet.knobs[cle]
            self.assertTrue(bouton.isVisibleTo(volet), cle)
            self.assertTrue(bouton.label(), cle)
            # Son infobulle dit son nom, puis ce qu'il règle.
            self.assertTrue(bouton.toolTip().startswith(bouton.label()), cle)
            self.assertGreater(len(bouton.toolTip()),
                               len(bouton.label()) + 30, cle)
        caches = [cle for cle, bouton in volet.knobs.items()
                  if not bouton.isVisibleTo(volet)]
        self.assertEqual(caches, ["mid_freq", "reverb_size", "reverb_tone",
                                  "echo_time", "echo_feedback"])
        # Neuf boutons, deux rangées : tout tient dans 290 × 220, rien sous
        # le bord.
        rangees = {volet.knobs[cle].y() for cle in volet.shown_keys()}
        self.assertEqual(len(rangees), 2)
        for cle in volet.shown_keys():
            bouton = volet.knobs[cle]
            bas = bouton.mapTo(volet, bouton.rect().bottomRight())
            self.assertLessEqual(bas.y(), volet.height(), cle)
            self.assertLessEqual(bas.x(), volet.width(), cle)
        # En avancé, la fréquence du médium, à côté de lui — toujours deux
        # rangées.
        volet.set_advanced(True)
        _APP.processEvents()
        self.assertEqual(volet.shown_keys(), [
            "pan", "low_cut", "low", "mid", "mid_freq", "high", "comp",
            "duck", "reverb", "echo"])
        self.assertEqual(
            len({volet.knobs[cle].y() for cle in volet.shown_keys()}), 2)
        # Dans un volet plus large, les boutons gardent leur place : cinq
        # par rangée, pas huit puis deux.
        places = {cle: volet.knobs[cle].pos() for cle in volet.shown_keys()}
        volet.resize(460, 220)
        _APP.processEvents()
        self.assertEqual(
            {cle: volet.knobs[cle].pos() for cle in volet.shown_keys()},
            places)

    def test_chaque_bouton_regle_son_champ_et_dit_sa_valeur(self):
        volet = self._volet(avance=True)
        attendu = (("pan", 0.05, "D 5 %"), ("low_cut", 25.0, "25 Hz"),
                   ("low", 0.5, "+0,5 dB"), ("mid", 0.5, "+0,5 dB"),
                   ("mid_freq", 1050.0, "1050 Hz"), ("high", 0.5, "+0,5 dB"),
                   ("comp", 0.05, "5 %"), ("duck", 0.05, "-0,6 dB"),
                   ("reverb", 0.05, "5 %"), ("echo", 0.05, "5 %"))
        self.assertEqual([cle for cle, _v, _t in attendu], volet.shown_keys())
        for cle, valeur, texte in attendu:
            del self.vus[:]
            _molette(volet.knobs[cle], 1)
            self.assertEqual(self.vus, [(cle, valeur)], cle)
            self.assertEqual(volet.knobs[cle].text(), texte, cle)
            self.assertIn(texte, volet.knobs[cle].toolTip(), cle)
        # Tout en bas, le passe-haut est éteint : il rend 0, pas 20 Hz.
        del self.vus[:]
        _molette(volet.knobs["low_cut"], -1)
        self.assertEqual(self.vus, [("low_cut", 0.0)])
        self.assertEqual(volet.knobs["low_cut"].text(), "éteint")
        # À gauche, puis au centre.
        _molette(volet.knobs["pan"], -3)
        self.assertEqual(self.vus[-1], ("pan", -0.1))
        self.assertEqual(volet.knobs["pan"].text(), "G 10 %")
        _molette(volet.knobs["pan"], 2)
        self.assertEqual(self.vus[-1], ("pan", 0.0))
        self.assertEqual(volet.knobs["pan"].text(), "centre")
        for cle in ("comp", "duck", "reverb", "echo"):
            _molette(volet.knobs[cle], -1)
            self.assertEqual(self.vus[-1], (cle, 0.0))
            self.assertEqual(volet.knobs[cle].text(), "éteint", cle)
        # La pompe, à fond : douze décibels à chaque coup.
        _molette(volet.knobs["duck"], 40)
        self.assertEqual(self.vus[-1], ("duck", 1.0))
        self.assertEqual(volet.knobs["duck"].text(), "-12,0 dB")
        # Les bornes de l'égaliseur, de la fréquence, du passe-haut.
        _molette(volet.knobs["low"], -60)
        self.assertEqual(self.vus[-1], ("low", -12.0))
        _molette(volet.knobs["high"], 60)
        self.assertEqual(self.vus[-1], ("high", 12.0))
        _molette(volet.knobs["mid_freq"], 200)
        self.assertEqual(self.vus[-1], ("mid_freq", 6000.0))
        _molette(volet.knobs["mid_freq"], -200)
        self.assertEqual(self.vus[-1], ("mid_freq", 200.0))
        _molette(volet.knobs["low_cut"], 200)
        self.assertEqual(self.vus[-1], ("low_cut", 400.0))
        self.assertEqual(volet.knobs["low_cut"].text(), "400 Hz")

    def test_montrer_un_mixage_n_emet_rien(self):
        from delugeapp.core import mixer

        volet = self._volet(avance=True)
        volet.set_values(mixer.Strip(
            gain=-4.0, pan=-0.3, low_cut=120.0, low=3.0, mid=-2.5,
            mid_freq=2500.0, high=1.5, comp=0.4, duck=0.5, reverb=0.25,
            echo=0.1), mixer.Space())
        self.assertEqual(self.vus, [])
        self.assertEqual(
            {cle: volet.knobs[cle].text() for cle in volet.shown_keys()},
            {"pan": "G 30 %", "low_cut": "120 Hz", "low": "+3,0 dB",
             "mid": "-2,5 dB", "mid_freq": "2500 Hz", "high": "+1,5 dB",
             "comp": "40 %", "duck": "-6,0 dB", "reverb": "25 %",
             "echo": "10 %"})
        self.assertEqual(
            [volet.knobs[cle].value() for cle in ("pan", "low_cut", "low",
                                                  "mid_freq", "duck")],
            [-0.3, 120.0, 3.0, 2500.0, 0.5])
        # Au neutre.
        volet.set_values(mixer.Strip(), mixer.Space())
        self.assertEqual(self.vus, [])
        self.assertEqual(
            {cle: volet.knobs[cle].text() for cle in volet.shown_keys()},
            {"pan": "centre", "low_cut": "éteint", "low": "0,0 dB",
             "mid": "0,0 dB", "mid_freq": "1000 Hz", "high": "0,0 dB",
             "comp": "éteint", "duck": "éteint", "reverb": "éteint",
             "echo": "éteint"})
        # Un passe-haut éteint est tout en bas de sa course.
        self.assertEqual(volet.knobs["low_cut"].value(),
                         volet.knobs["low_cut"].minimum())

    def test_les_reglages_d_un_retour(self):
        from delugeapp.core import mixer

        volet = self._volet(avance=True)
        volet.set_subject("reverb", "Réverb.", theme.PAD_CYAN,
                          "Un seul espace pour tout le morceau.")
        _APP.processEvents()
        self.assertEqual(volet.subject(), "reverb")
        self.assertEqual(volet.title_label.text(), "Réverb.")
        self.assertEqual(volet.shown_keys(), ["reverb_size", "reverb_tone"])
        self.assertTrue(volet.hint_label.isVisibleTo(volet))
        self.assertIn("Un seul espace", volet.hint_label.text())
        volet.set_values(mixer.Strip(), mixer.Space())
        self.assertEqual(volet.knobs["reverb_size"].text(), "1,3 s")
        self.assertEqual(volet.knobs["reverb_tone"].text(), "50 %")
        _molette(volet.knobs["reverb_size"], 1)
        self.assertEqual(self.vus, [("reverb_size", 0.55)])
        self.assertEqual(volet.knobs["reverb_size"].text(), "1,6 s")
        _molette(volet.knobs["reverb_size"], 20)
        self.assertEqual(self.vus[-1], ("reverb_size", 1.0))
        self.assertEqual(volet.knobs["reverb_size"].text(), "6,0 s")
        _molette(volet.knobs["reverb_tone"], -2)
        self.assertEqual(self.vus[-1], ("reverb_tone", 0.4))
        self.assertEqual(volet.knobs["reverb_tone"].text(), "40 %")
        # L'écho : son temps est une division de la mesure.
        volet.set_subject("echo", "Écho", theme.PAD_MINT)
        _APP.processEvents()
        self.assertEqual(volet.shown_keys(), ["echo_time", "echo_feedback"])
        self.assertFalse(volet.hint_label.isVisibleTo(volet))
        volet.set_values(mixer.Strip(), mixer.Space())
        self.assertEqual(volet.knobs["echo_time"].text(), "1/8 pointé")
        self.assertEqual(volet.knobs["echo_feedback"].text(), "35 %")
        del self.vus[:]
        _molette(volet.knobs["echo_time"], -1)
        self.assertEqual(self.vus, [("echo_time", "1/8")])
        self.assertEqual(volet.knobs["echo_time"].text(), "1/8")
        _molette(volet.knobs["echo_time"], -1)
        self.assertEqual(self.vus[-1], ("echo_time", "1/8T"))
        self.assertEqual(volet.knobs["echo_time"].text(), "1/8 triolet")
        _molette(volet.knobs["echo_time"], -5)
        self.assertEqual(self.vus[-1], ("echo_time", "1/16"))
        self.assertEqual(volet.knobs["echo_time"].text(), "1/16")
        _molette(volet.knobs["echo_time"], 9)
        self.assertEqual(self.vus[-1], ("echo_time", "1/4"))
        self.assertEqual(volet.knobs["echo_time"].text(), "1/4")
        _molette(volet.knobs["echo_feedback"], 20)
        self.assertEqual(self.vus[-1], ("echo_feedback", 0.9))
        self.assertEqual(volet.knobs["echo_feedback"].text(), "90 %")
        # Une division inconnue — un brouillon d'ailleurs — se montre à
        # celle de départ.
        volet.set_values(mixer.Strip(), mixer.Space(echo_time="7/8"))
        self.assertEqual(volet.knobs["echo_time"].text(), "1/8 pointé")
        # Au niveau simple, un retour n'a que son curseur : le volet le dit.
        volet.set_subject("reverb", "Réverb.", theme.PAD_CYAN,
                          "Un seul espace pour tout le morceau.")
        volet.set_advanced(False)
        _APP.processEvents()
        self.assertEqual(volet.shown_keys(), [])
        self.assertTrue(volet.hint_label.isVisibleTo(volet))

    def test_un_double_clic_rend_chaque_bouton_a_son_neutre(self):
        """Le neutre d'un bouton est la valeur d'une tranche neuve — ou de
        retours neufs : un double-clic y ramène."""
        from delugeapp.core import mixer
        from delugeapp.ui.widgets import console

        volet = self._volet(avance=True)
        reglee = mixer.Strip(pan=0.5, low_cut=200.0, low=6.0, mid=-6.0,
                             mid_freq=3000.0, high=6.0, comp=0.5, duck=0.5,
                             reverb=0.5, echo=0.5)
        espace = mixer.Space(reverb_size=0.9, reverb_tone=0.9,
                             echo_time="1/16", echo_feedback=0.7)
        retours = console.StripPane.RETURN_KEYS
        for sujet, cles, neuf in (
                ("strip", console.StripPane.STRIP_KEYS, mixer.Strip()),
                ("reverb", retours["reverb"], mixer.Space()),
                ("echo", retours["echo"], mixer.Space())):
            volet.set_subject(sujet, "X")
            volet.set_values(reglee, espace)
            _APP.processEvents()
            self.assertEqual(volet.shown_keys(), list(cles))
            for cle in cles:
                del self.vus[:]
                _double_clic(volet.knobs[cle])
                self.assertEqual(self.vus, [(cle, getattr(neuf, cle))], cle)

    def test_rien_de_choisi(self):
        volet = self._volet(avance=True)
        volet.set_subject("", "Aucune piste choisie",
                          hint="Ajoutez une piste au morceau.")
        _APP.processEvents()
        self.assertEqual(volet.subject(), "")
        self.assertEqual(volet.shown_keys(), [])
        self.assertEqual(volet.title_label.text(), "Aucune piste choisie")
        self.assertTrue(volet.hint_label.isVisibleTo(volet))
        self.assertEqual(volet.hint_label.text(),
                         "Ajoutez une piste au morceau.")

    def test_la_pompe_sans_batterie_dit_pourquoi(self):
        volet = self._volet()
        pompe = volet.knobs["duck"]
        volet.set_duck_locked("Ce morceau n'a pas de batterie.")
        self.assertFalse(pompe.isEnabled())
        self.assertIn("pas de batterie", pompe.toolTip())
        _molette(pompe, 2)
        self.assertEqual(self.vus, [])
        # Les autres boutons, eux, se règlent.
        self.assertTrue(volet.knobs["comp"].isEnabled())
        volet.set_duck_locked("")
        self.assertTrue(pompe.isEnabled())
        self.assertNotIn("pas de batterie", pompe.toolTip())
        _molette(pompe, 2)
        self.assertEqual(self.vus, [("duck", 0.1)])

    def test_le_volet_dit_quand_on_prend_un_bouton(self):
        volet = self._volet()
        gestes = []
        volet.pressed.connect(lambda: gestes.append("pris"))
        volet.released.connect(lambda: gestes.append("lâché"))
        bouton = volet.knobs["low"]
        centre = bouton.rect().center()
        # Un quart de la course : six décibels, en trois mouvements.
        _tirer(bouton, centre.x(), centre.y(), centre.y() - 35, pas=3)
        self.assertEqual(gestes, ["pris", "lâché"])
        self.assertEqual(self.vus[-1], ("low", 6.0))
        self.assertEqual(len(self.vus), 3)


class TestLeVoletDeLaSortie(WidgetCase):
    """Les réglages de la sortie, à l'étape Masteriser : sa couleur — celle
    du Deluge, ou nette —, et quatre boutons : ton, colle, largeur,
    niveau."""

    def _volet(self):
        from delugeapp.ui.widgets import console

        volet = self.shown(console.MasterPane(), 280, 140)
        self.vus = []
        volet.changed.connect(
            lambda cle, valeur: self.vus.append((cle, valeur)))
        return volet

    def test_quatre_boutons_et_la_couleur(self):
        volet = self._volet()
        self.assertEqual(list(volet.knobs),
                         ["tone", "glue", "width", "drive"])
        self.assertEqual(list(volet.colour_buttons), [True, False])
        self.assertEqual([b.text() for b in volet.colour_buttons.values()],
                         ["Deluge", "Nette"])
        # Au neutre : la sortie du Deluge, rien de réglé, la largeur telle
        # quelle.
        self.assertTrue(volet.colour_buttons[True].isChecked())
        self.assertFalse(volet.colour_buttons[False].isChecked())
        self.assertEqual({cle: b.text() for cle, b in volet.knobs.items()},
                         {"tone": "neutre", "glue": "0 %",
                          "width": "tel quel", "drive": "0,0 dB"})
        for bouton in volet.knobs.values():
            self.assertTrue(bouton.isVisibleTo(volet))
            self.assertTrue(bouton.toolTip().startswith(bouton.label()))
            self.assertGreater(len(bouton.toolTip()),
                               len(bouton.label()) + 30)
            bas = bouton.mapTo(volet, bouton.rect().bottomRight())
            self.assertLessEqual(bas.y(), volet.height())
            self.assertLessEqual(bas.x(), volet.width())
        for bouton in volet.colour_buttons.values():
            self.assertGreater(len(bouton.toolTip()), 30)

    def test_les_quatre_boutons_tiennent_sur_une_ligne(self):
        """Le plan de travail est bas : les quatre boutons se rangent côte
        à côte, la couleur au-dessus sur une seule ligne — et chaque bouton
        a la place de sa valeur la plus longue (« sombre 100 % », 63 px à
        l'écran)."""
        volet = self._volet()
        boutons = list(volet.knobs.values())
        self.assertEqual(len({b.y() for b in boutons}), 1)
        self.assertEqual([b.x() for b in boutons],
                         sorted({b.x() for b in boutons}))
        for bouton in boutons:
            self.assertGreaterEqual(bouton.width(), 66)
        couleurs = list(volet.colour_buttons.values())
        self.assertEqual(len({b.y() for b in couleurs}), 1)
        self.assertLess(couleurs[0].y(), boutons[0].y())
        self.assertLessEqual(volet.sizeHint().height(), 110)
        self.assertEqual(volet.width(), volet.LARGEUR)
        self.assertLessEqual(
            boutons[-1].mapTo(volet, boutons[-1].rect().bottomRight()).x(),
            volet.width())

    def test_chaque_bouton_regle_son_champ_et_dit_sa_valeur(self):
        from delugeapp.core import mixer

        volet = self._volet()
        for cle, valeur, texte in (("tone", 0.05, "brillant 5 %"),
                                   ("glue", 0.05, "5 %"),
                                   ("width", 1.05, "105 %"),
                                   ("drive", 0.5, "+0,5 dB")):
            del self.vus[:]
            _molette(volet.knobs[cle], 1)
            self.assertEqual(self.vus, [(cle, valeur)], cle)
            self.assertEqual(volet.knobs[cle].text(), texte, cle)
            self.assertIn(texte, volet.knobs[cle].toolTip(), cle)
        _molette(volet.knobs["tone"], -3)
        self.assertEqual(self.vus[-1], ("tone", -0.1))
        self.assertEqual(volet.knobs["tone"].text(), "sombre 10 %")
        _molette(volet.knobs["tone"], -40)
        self.assertEqual(self.vus[-1], ("tone", -1.0))
        _molette(volet.knobs["width"], -40)
        self.assertEqual(self.vus[-1], ("width", 0.0))
        self.assertEqual(volet.knobs["width"].text(), "mono")
        _molette(volet.knobs["width"], 60)
        self.assertEqual(self.vus[-1], ("width", 1.5))
        self.assertEqual(volet.knobs["width"].text(), "150 %")
        _molette(volet.knobs["glue"], 40)
        self.assertEqual(self.vus[-1], ("glue", 1.0))
        # Le niveau va de la butée basse à la butée haute du moteur.
        _molette(volet.knobs["drive"], 100)
        self.assertEqual(self.vus[-1], ("drive", mixer.DRIVE_MAX))
        self.assertEqual(volet.knobs["drive"].text(), "+18,0 dB")
        _molette(volet.knobs["drive"], -100)
        self.assertEqual(self.vus[-1], ("drive", mixer.DRIVE_MIN))
        # Un double-clic rend à chaque bouton la valeur d'une sortie neuve.
        neuve = mixer.Master()
        for cle, bouton in volet.knobs.items():
            _double_clic(bouton)
            self.assertEqual(self.vus[-1], (cle, getattr(neuve, cle)), cle)

    def test_la_couleur_se_choisit(self):
        from delugeapp.core import mixer

        volet = self._volet()
        _clic_gauche(volet.colour_buttons[False])
        self.assertEqual(self.vus, [("machine", False)])
        # La page dira ce qui vaut : le bouton ne se coche pas seul.
        self.assertTrue(volet.colour_buttons[True].isChecked())
        self.assertFalse(volet.colour_buttons[False].isChecked())
        volet.set_values(mixer.Master(machine=False))
        self.assertTrue(volet.colour_buttons[False].isChecked())
        self.assertFalse(volet.colour_buttons[True].isChecked())
        # Cliquer celle qui vaut déjà ne demande rien, et la laisse cochée.
        del self.vus[:]
        _clic_gauche(volet.colour_buttons[False])
        self.assertEqual(self.vus, [])
        self.assertTrue(volet.colour_buttons[False].isChecked())
        _clic_gauche(volet.colour_buttons[True])
        self.assertEqual(self.vus, [("machine", True)])

    def test_montrer_une_sortie_n_emet_rien(self):
        from delugeapp.core import mixer

        volet = self._volet()
        volet.set_values(mixer.Master(tone=-0.4, glue=0.6, width=0.5,
                                      drive=3.5, machine=False, gain=-7.0))
        self.assertEqual(self.vus, [])
        self.assertEqual({cle: b.text() for cle, b in volet.knobs.items()},
                         {"tone": "sombre 40 %", "glue": "60 %",
                          "width": "50 %", "drive": "+3,5 dB"})
        self.assertEqual([volet.knobs[cle].value()
                          for cle in ("tone", "glue", "width", "drive")],
                         [-0.4, 0.6, 0.5, 3.5])
        # Un niveau trouvé au dixième — « atteindre -14 LUFS » — se dit tel
        # quel, même si le bouton, lui, avance par demi-décibels.
        volet.set_values(mixer.Master(drive=2.3))
        self.assertEqual(volet.knobs["drive"].text(), "+2,3 dB")
        self.assertEqual(self.vus, [])

    def test_le_volet_dit_quand_on_prend_un_bouton(self):
        volet = self._volet()
        gestes = []
        volet.pressed.connect(lambda: gestes.append("pris"))
        volet.released.connect(lambda: gestes.append("lâché"))
        bouton = volet.knobs["glue"]
        centre = bouton.rect().center()
        _tirer(bouton, centre.x(), centre.y(), centre.y() - 35, pas=2)
        self.assertEqual(gestes, ["pris", "lâché"])
        self.assertEqual(self.vus[-1], ("glue", 0.25))


class TestLaGrilleDuMorceau(WidgetCase):
    """Le morceau, toujours visible : une rangée par piste, une colonne par
    section, et dans chaque case les notes du clip en miniature."""

    PISTES = [(1, "Batterie", "#3DD160", "Kit du morceau"),
              (2, "Basse", "#3E86F5", "Synthé du morceau"),
              (3, "Arpège", "#28C4E0", "47 · STRANGE TALE 4")]

    def _grille(self, sections=3, largeur=760, hauteur=220, mesures=4):
        from delugeapp.ui.widgets.atelierviews import SectionMatrix

        m = SectionMatrix()
        m.set_project(self.PISTES, [
            ("Partie %d" % (i + 1), mesures,
             {1: "A", 2: "A", 3: None if i == 1 else "A"})
            for i in range(sections)], 0)
        self.shown(m, largeur, hauteur)
        self.vus = []
        for nom in ("cellClicked", "cellOpened", "sectionClicked",
                    "muteToggled", "soloToggled", "trackSelected"):
            getattr(m, nom).connect(
                lambda *a, n=nom: self.vus.append((n,) + tuple(a)))
        m.suiteClicked.connect(lambda: self.vus.append(("suiteClicked",)))
        return m

    def _clic(self, m, point, bouton=Qt.MouseButton.LeftButton,
              modif=Qt.KeyboardModifier.NoModifier):
        from PyQt6.QtTest import QTest

        QTest.mouseClick(m, bouton, modif, QPoint(int(point.x()),
                                                  int(point.y())))
        _APP.processEvents()

    def _case(self, m, colonne, rangee):
        return QPointF(m.LABEL_W + colonne * m.COL_W + m.COL_W / 2.0,
                       m.HEAD_H + rangee * m.ROW_H + m.ROW_H / 2.0)

    def test_le_nom_d_une_section_passe_avant_ses_mesures(self):
        """Vu sur son brouillon, à 1 440 px : trois sections « Boucl… » qui
        ne se distinguaient plus, leur durée prenant la place du chiffre
        qui les nomme."""
        from delugeapp.ui.widgets.atelierviews import SectionMatrix

        # « Boucle 2 » (64 px) et « 16 mes. » (54 px) dans 127 px : le nom
        # reste entier, la durée s'efface.
        self.assertFalse(SectionMatrix.bars_fit(127, 64, 54))
        # « Intro » (40 px) : les deux tiennent.
        self.assertTrue(SectionMatrix.bars_fit(127, 40, 54))
        # Une colonne serrée : jamais la durée seule.
        self.assertFalse(SectionMatrix.bars_fit(80, 20, 54))
        self.assertTrue(SectionMatrix.bars_fit(86, 20, 54))
        # La grille applique la règle à ses colonnes : large, une section
        # montre son nom et sa durée ; un nom qui remplit la colonne efface
        # la durée.
        large = self._grille(sections=1)
        self.assertTrue(large.bars_shown(0))
        large.set_project(self.PISTES, [
            ("Une section au nom bien trop long pour sa colonne", 4,
             {1: "A"})], 0)
        self.assertFalse(large.bars_shown(0))
        self.assertFalse(large.bars_shown(7), "une colonne qui n'existe pas")
        # Toutes, ou aucune : « Intro 8 mes. » à côté d'une « Boucle A »
        # sans durée se lisait comme un oubli.
        large.set_project(self.PISTES, [
            ("Intro", 8, {1: "A"}), ("Pont", 8, {1: "A"})], 0)
        self.assertEqual([large.bars_shown(c) for c in range(2)],
                         [True, True])
        self.assertFalse(large.bars_shown(2), "une colonne qui n'existe pas")
        large.set_project(self.PISTES, [
            ("Intro", 8, {1: "A"}),
            ("Une section au nom bien trop long pour sa colonne", 8,
             {1: "A"})], 0)
        self.assertEqual([large.bars_shown(c) for c in range(2)],
                         [False, False])
        # L'infobulle de l'en-tête dit le nom entier et la durée.
        m = self._grille(mesures=16)
        aide = m.tip_at(m.LABEL_W + m.COL_W * 1.5, m.HEAD_H / 2.0)
        self.assertIn("Partie 2", aide)
        self.assertIn("16", aide)
        self.assertIn("choisit la section", aide)

    def test_un_clic_sur_le_nom_choisit_la_piste(self):
        m = self._grille()
        self.assertIsNone(m.track())
        self._clic(m, m.name_center(1))
        self.assertEqual(self.vus, [("trackSelected", 2)])
        # La page dit laquelle est choisie ; la grille ne décide pas seule.
        self.assertIsNone(m.track())
        m.set_track(2)
        self.assertEqual(m.track(), 2)

    def test_la_piste_choisie_se_voit(self):
        m = self._grille()
        m.set_track(2)
        image = m.grab().toImage()
        # Dans la bande de la rangée, au-dessus de la touche S : ni le
        # coin arrondi de la bande, ni la touche.
        x = m.LABEL_W - 12

        def fond(rangee):
            return image.pixelColor(
                x, m.HEAD_H + rangee * m.ROW_H + 4).name()

        self.assertNotEqual(fond(1), fond(0), "la rangée choisie se détache")
        self.assertEqual(fond(0), fond(2))
        # Le halo de la section choisie ne déteint pas sur les noms.
        bord = [image.pixelColor(m.LABEL_W - 2,
                                 m.HEAD_H + r * m.ROW_H + m.ROW_H // 2
                                 ).name() for r in (0, 2)]
        self.assertEqual(bord[0], bord[1])

    def test_le_pad_fait_taire_et_le_clic_droit_isole(self):
        m = self._grille()
        self._clic(m, m.label_center(0))
        self._clic(m, m.name_center(2), Qt.MouseButton.RightButton)
        self._clic(m, m.name_center(1), modif=Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(self.vus, [("muteToggled", 1), ("soloToggled", 3),
                                    ("soloToggled", 2)])

    def test_les_touches_m_et_s_de_chaque_piste(self):
        m = self._grille()
        self._clic(m, m.mute_center(2))
        self._clic(m, m.solo_center(0))
        self.assertEqual(self.vus, [("muteToggled", 3), ("soloToggled", 1)])
        # Elles sont dans la colonne des noms, à droite du nom.
        self.assertLess(m.name_center(0).x(), m.mute_center(0).x())
        self.assertLess(m.mute_center(0).x(), m.solo_center(0).x())
        self.assertLess(m.solo_center(0).x(), m.LABEL_W)

    def test_la_touche_m_s_allume_quand_la_piste_se_tait(self):
        m = self._grille()

        def touche(point):
            return m.grab().toImage().pixelColor(int(point.x()) - 7,
                                                 int(point.y()) - 6)

        eteinte = touche(m.mute_center(0))
        m.set_listening({1}, None)
        self.assertNotEqual(touche(m.mute_center(0)), eteinte)
        self.assertEqual(touche(m.mute_center(1)), eteinte)
        m.set_listening((), 2)
        self.assertNotEqual(touche(m.solo_center(1)), eteinte)

    def test_un_clic_sur_une_case_change_le_clip_ou_l_ouvre(self):
        m = self._grille()
        self.assertEqual(m.click_mode(), "cycle")
        self._clic(m, self._case(m, 1, 0))
        self.assertEqual(self.vus, [("cellClicked", 1, 1)])
        m.set_click_mode("open")
        self.assertEqual(m.click_mode(), "open")
        del self.vus[:]
        self._clic(m, self._case(m, 2, 1))
        self.assertEqual(self.vus, [("cellOpened", 2, 2)])
        # L'en-tête d'une section la choisit, dans les deux modes.
        self._clic(m, QPointF(m.LABEL_W + m.COL_W * 1.5, m.HEAD_H / 2.0))
        self.assertEqual(self.vus[-1], ("sectionClicked", 1))
        m.set_click_mode("n'importe quoi")
        self.assertEqual(m.click_mode(), "cycle")

    def test_une_case_montre_les_notes_de_son_clip(self):
        m = self._grille()
        m.set_previews({(2, "A"): [(0.0, 0.0, 0.25), (0.5, 1.0, 0.25)]})
        cases = m.preview_rects(0, 2)
        self.assertEqual(len(cases), 2)
        cellule = m.cell_rect(0, 1)
        for rect in cases:
            self.assertTrue(cellule.contains(rect), "la note sort de sa case")
        basse, haute = cases
        self.assertLess(basse.left(), haute.left())
        self.assertGreater(basse.top(), haute.top(),
                           "une note plus haute se dessine plus haut")
        image = m.grab().toImage()
        note = image.pixelColor(int(basse.center().x()),
                                int(basse.center().y()))
        fond = image.pixelColor(int(cellule.right() - 6),
                                int(cellule.center().y()))
        self.assertGreater(note.lightness(), fond.lightness() + 25,
                           "%s sur %s" % (note.name(), fond.name()))
        # Une case sans clip n'a rien à montrer.
        self.assertEqual(m.preview_rects(1, 3), [])

    def test_un_clip_vide_ou_d_une_note_sans_duree_se_trace(self):
        m = self._grille()
        m.set_previews({(1, "A"): [], (2, "A"): [(0.0, 0.5, 0.0)],
                        (3, "A"): [(2.0, -1.0, 9.0), (-0.5, 2.0, 0.2)]})
        self.assertEqual(m.preview_rects(0, 1), [])
        (seule,) = m.preview_rects(0, 2)
        self.assertGreaterEqual(seule.width(), 2.0)
        hors = m.preview_rects(0, 3)
        self.assertEqual(len(hors), 2)
        for note in hors:
            self.assertTrue(m.cell_rect(0, 2).contains(note),
                            "une note hors des bornes reste dans sa "
                            "case")
        with self.assertNoLogs("delugeapp.ui", level="DEBUG"):
            m.repaint()

    def test_une_boucle_courte_se_repete_dans_sa_section(self):
        m = self._grille(sections=1, largeur=900, mesures=4)
        m.set_previews({(3, "A"): [(0.0, 0.5, 0.2)]}, bars={(3, "A"): 1})
        rects = m.preview_rects(0, 3)
        self.assertEqual(len(rects), 4, "une mesure, quatre fois")
        gauches = [r.left() for r in rects]
        self.assertEqual(gauches, sorted(gauches))
        self.assertGreater(gauches[1] - gauches[0], 30)
        # Serrée dans une colonne étroite, elle ne se dessine qu'une fois.
        etroite = self._grille(sections=7, largeur=760, mesures=4)
        etroite.set_previews({(3, "A"): [(0.0, 0.5, 0.2)]},
                             bars={(3, "A"): 1})
        self.assertEqual(len(etroite.preview_rects(0, 3)), 1)

    def test_la_suite_s_offre_tant_qu_il_n_y_a_qu_une_section(self):
        m = self._grille(sections=1, largeur=900)
        suite = m.suite_rect()
        self.assertGreater(suite.width(), 150)
        self.assertGreater(suite.left(), m.LABEL_W + m.COL_W)
        self._clic(m, suite.center())
        self.assertEqual(self.vus, [("suiteClicked",)])
        plusieurs = self._grille(sections=3, largeur=900)
        self.assertTrue(plusieurs.suite_rect().isEmpty())

    def test_les_colonnes_se_serrent_pour_tenir(self):
        m = self._grille(sections=7, largeur=760)
        self.assertLessEqual(m.LABEL_W + 7 * m.COL_W, 760)
        self.assertGreaterEqual(m.COL_W, m.MIN_COL)
        etroit = m.COL_W
        m.resize(1500, 220)
        _APP.processEvents()
        self.assertGreater(m.COL_W, etroit)
        self.assertLessEqual(m.COL_W, m.MAX_COL)
        # La grille demande de quoi montrer chaque section, pas davantage
        # — sa colonne des noms à sa largeur de base.
        self.assertEqual(m.minimumSizeHint().width(),
                         type(m).LABEL_W + 7 * m.MIN_COL + 12)

    def test_la_colonne_des_noms_s_elargit_quand_la_place_le_permet(self):
        """« 47 - STRANGE TALE 4 » se lisait « 47 - STRANGE … » dans une
        fenêtre de 1 440 px, à côté de 400 px vides."""
        m = self._grille(sections=3, largeur=592)
        etroite = m.LABEL_W
        self.assertEqual(etroite, type(m).LABEL_W)
        self.assertEqual(m.COL_W, m.MAX_COL)
        m.resize(1500, 220)
        _APP.processEvents()
        self.assertEqual(m.LABEL_W, m.MAX_LABEL)
        m.resize(592 + 40, 220)
        _APP.processEvents()
        self.assertEqual(m.LABEL_W, etroite + 40)
        m.resize(1500, 220)
        _APP.processEvents()
        # Les colonnes gardent leur largeur, les touches restent dans la
        # colonne des noms, et les clics tombent toujours juste.
        self.assertEqual(m.COL_W, m.MAX_COL)
        self.assertLess(m.solo_center(0).x(), m.LABEL_W)
        self._clic(m, m.name_center(1))
        self._clic(m, m.mute_center(2))
        self._clic(m, self._case(m, 1, 0))
        self.assertEqual(self.vus, [("trackSelected", 2), ("muteToggled", 3),
                                    ("cellClicked", 1, 1)])
        # Sept sections dans 760 px : toute la place va aux colonnes.
        serree = self._grille(sections=7, largeur=760)
        self.assertEqual(serree.LABEL_W, type(serree).LABEL_W)
        # Une boucle d'une section : les noms d'abord, la suite ensuite.
        boucle = self._grille(sections=1, largeur=1200)
        self.assertGreater(boucle.LABEL_W, type(boucle).LABEL_W)
        self.assertGreater(boucle.suite_rect().width(), 150)

    def test_une_fenetre_basse_serre_les_rangees(self):
        m = self._grille()
        haute = (m.ROW_H, m.sizeHint().height())
        m.set_compact(True)
        self.assertLess(m.ROW_H, haute[0])
        self.assertLess(m.sizeHint().height(), haute[1])
        self._clic(m, self._case(m, 0, 2))
        self.assertEqual(self.vus, [("cellClicked", 0, 3)])
        m.set_compact(False)
        self.assertEqual(m.ROW_H, haute[0])

    def test_la_tete_de_lecture_traverse_la_section(self):
        m = self._grille()
        m.set_playing(1, 0.5)
        image = m.grab().toImage()
        x = int(m.LABEL_W + m.COL_W + 4 + 0.5 * (m.COL_W - 8))
        y = m.HEAD_H + m.ROW_H + m.ROW_H // 2
        self.assertTrue(_de_la_teinte(image.pixelColor(x, y),
                                      theme.PAD_WHITE, 30),
                        image.pixelColor(x, y).name())
        m.set_playing(None)
        self.assertFalse(_de_la_teinte(m.grab().toImage().pixelColor(x, y),
                                       theme.PAD_WHITE, 30))

    def test_une_piste_sans_detail_se_trace_aussi(self):
        from delugeapp.ui.widgets.atelierviews import SectionMatrix

        m = SectionMatrix()
        m.set_project([(1, "Batterie", "#3DD160")],
                      [("Boucle", 1, {1: "A"})], 0)
        self.shown(m, 500, 120)
        with self.assertNoLogs("delugeapp.ui", level="DEBUG"):
            m.repaint()


class TestLeRouleau(WidgetCase):
    """Le rouleau d'un clip : un vrai clavier, la tonique dorée, une autre
    piste en fantôme, et ce que le guide désigne cerclé d'ambre."""

    NOTES = [(0, 2, 57, 100), (4, 2, 60, 40), (8, 2, 64, 70)]

    def _vue(self, notes=None, mesures=1, largeur=760, hauteur=320,
             modifiable=True):
        from delugeapp.core import atelier
        from delugeapp.ui.widgets.atelierviews import ClipView

        clip = atelier.AtelierClip(key="A", bars=mesures)
        clip.events = aides_guide.notes(*(self.NOTES if notes is None
                                          else notes))
        vue = ClipView()
        vue.set_clip(clip, "#3E86F5", editable=modifiable)
        self.shown(vue, largeur, hauteur)
        self.clip = clip
        return vue

    def _batterie(self):
        from delugeapp.core import atelier, rhythm
        from delugeapp.ui.widgets.atelierviews import ClipView

        clip = atelier.AtelierClip(key="A", bars=1)
        clip.pattern = rhythm.Pattern(name="", steps=16)
        for pas in (0, 4, 8, 12):
            clip.pattern.add("Kick", rhythm.Step(pos=pas))
        clip.pattern.add("Snare", rhythm.Step(pos=4))
        vue = ClipView()
        vue.set_clip(clip, "#3DD160", ["Kick", "Snare"], editable=True)
        self.shown(vue, 760, 240)
        return vue

    def _pixel(self, vue, x, y):
        return vue.grab().toImage().pixelColor(int(x), int(y))

    def test_un_clavier_borde_le_rouleau(self):
        vue = self._vue()
        do, do_diese = vue.key_rect(60), vue.key_rect(61)
        # Chaque touche est en face de sa rangée, à gauche de la grille.
        self.assertAlmostEqual(do.center().y(), vue.note_center(60, 0).y(),
                               delta=0.6)
        self.assertLess(do.right(), vue.note_center(60, 0).x())
        self.assertGreater(do.width(), 30)
        blanche = self._pixel(vue, do.left() + 6, do.center().y())
        noire = self._pixel(vue, do_diese.left() + 6, do_diese.center().y())
        self.assertGreater(blanche.lightness(), 150, blanche.name())
        self.assertLess(noire.lightness(), 70, noire.name())
        # Une note hors de ce que montre le rouleau n'a pas de touche.
        self.assertTrue(vue.key_rect(127).isEmpty())

    def test_la_tonique_est_doree(self):
        vue = self._vue()
        self.assertIsNone(vue.key())
        vue.set_key(57, "mineur")
        self.assertEqual(vue.key(), (9, "mineur"))
        touche = vue.key_rect(57)
        vu = self._pixel(vue, touche.left() + 6, touche.center().y())
        self.assertTrue(_de_la_teinte(vu, theme.GOLD_HI, 60), vu.name())
        # Dans la grille : la rangée de la tonique est dorée, celles de la
        # gamme plus claires que celles qui n'en sont pas.
        image = vue.grab().toImage()

        def fond(note):
            centre = vue.note_center(note, 13)
            return image.pixelColor(int(centre.x()), int(centre.y()))

        tonique, dans, hors = fond(69), fond(59), fond(58)
        self.assertGreater(tonique.red() - tonique.blue(),
                           dans.red() - dans.blue() + 12,
                           "la rangée de la tonique tire sur l'or")
        self.assertGreater(dans.lightness(), hors.lightness(),
                           "une note de la gamme est plus claire")
        # L'octave d'en dessous aussi est une tonique.
        self.assertEqual(fond(57).name(), tonique.name())
        vue.set_key(None)
        self.assertIsNone(vue.key())

    def test_une_gamme_inconnue_ne_casse_rien(self):
        vue = self._vue()
        vue.set_key(57, "gamme qui n'existe pas")
        with self.assertNoLogs("delugeapp.ui", level="DEBUG"):
            vue.repaint()

    def test_une_autre_piste_se_montre_en_fantome(self):
        vue = self._vue()
        self.assertEqual(vue.ghost_rects(), [])
        vue.set_ghost(aides_guide.notes((2, 4, 62)), "#28C4E0")
        (rect,) = vue.ghost_rects()
        self.assertAlmostEqual(rect.center().y(), vue.note_center(62, 0).y(),
                               delta=1.0)
        self.assertLess(rect.left(), vue.note_center(62, 2).x())
        self.assertGreater(rect.right(), vue.note_center(62, 5).x())
        image = vue.grab().toImage()
        # Deux pixels de contour, tracés en dedans : le second est plein
        # où que tombe le bord entre deux pixels.
        bord = image.pixelColor(int(rect.left()) + 1,
                                int(rect.center().y()))
        dedans = image.pixelColor(int(rect.center().x()),
                                  int(rect.center().y()))
        self.assertTrue(_de_la_teinte(bord, "#28C4E0", 90), bord.name())
        self.assertFalse(_de_la_teinte(dedans, "#28C4E0", 90),
                         "un fantôme n'est qu'un contour : %s"
                         % dedans.name())
        vue.set_ghost(None)
        self.assertEqual(vue.ghost_rects(), [])

    def test_un_fantome_d_une_autre_octave_se_ramene_dans_le_rouleau(self):
        vue = self._vue()
        vue.set_ghost(aides_guide.notes((0, 4, 38)), "#28C4E0")
        (rect,) = vue.ghost_rects()
        vue_note = vue.note_at(rect.center().x(), rect.center().y())
        self.assertIsNotNone(vue_note, "le fantôme est dans la grille")
        self.assertEqual(vue_note[0] % 12, 38 % 12,
                         "il garde son nom de note")

    def test_un_fantome_plus_court_se_repete(self):
        vue = self._vue(mesures=2)
        vue.set_ghost(aides_guide.notes((4, 2, 62)), "#28C4E0", steps=16)
        rects = vue.ghost_rects()
        self.assertEqual(len(rects), 2)
        self.assertAlmostEqual(rects[1].left() - rects[0].left(),
                               vue.note_center(62, 16).x()
                               - vue.note_center(62, 0).x(), delta=1.0)
        # Un fantôme plus long que le clip s'arrête avec lui.
        vue.set_ghost(aides_guide.notes((4, 2, 62), (40, 2, 62)), "#28C4E0",
                      steps=64)
        self.assertEqual(len(vue.ghost_rects()), 1)

    def test_ce_que_le_guide_designe_est_cercle_d_ambre(self):
        vue = self._vue()
        self.assertEqual(vue.mark_rects(), [])
        vue.set_marks([(60, 4.0)], "Do contre Do#")
        self.assertEqual(vue.marks(), ([(60, 4.0)], "Do contre Do#"))
        (rect,) = vue.mark_rects()
        self.assertTrue(rect.contains(vue.note_center(60, 4)))
        self.assertTrue(rect.contains(vue.note_center(60, 5)),
                        "le cercle entoure la note entière")
        haut = self._pixel(vue, rect.center().x(), int(rect.top()) + 1)
        self.assertTrue(_de_la_teinte(haut, theme.PAD_AMBER, 70),
                        haut.name())
        vue.set_marks([])
        self.assertEqual(vue.mark_rects(), [])

    def test_une_note_designee_qui_n_existe_plus_ne_se_cercle_pas(self):
        vue = self._vue()
        vue.set_marks([(99, 0.0), (60, 9.0)], "partie")
        self.assertEqual(vue.mark_rects(), [])
        with self.assertNoLogs("delugeapp.ui", level="DEBUG"):
            vue.repaint()

    def test_un_coup_de_batterie_se_cercle_aussi(self):
        vue = self._batterie()
        vue.set_marks([("Snare", 4.0)], "double coup")
        (rect,) = vue.mark_rects()
        self.assertTrue(rect.contains(vue.cell_center("Snare", 4)))
        self.assertFalse(rect.contains(vue.cell_center("Kick", 4)))
        # Une rangée que le clip n'a pas : rien.
        vue.set_marks([("Cloche", 0.0)], "x")
        self.assertEqual(vue.mark_rects(), [])

    def test_les_forces_se_lisent_sous_le_rouleau(self):
        vue = self._vue()
        barres = vue.force_rects()
        self.assertEqual(len(barres), 3)
        forte, douce, moyenne = barres
        self.assertGreater(forte.height(), moyenne.height())
        self.assertGreater(moyenne.height(), douce.height())
        bas_de_grille = vue.note_center(min(vue.note_range()), 0).y()
        for barre in barres:
            self.assertGreater(barre.top(), bas_de_grille)
            self.assertLessEqual(barre.bottom(), vue.height())
        self.assertAlmostEqual(forte.left(), vue.note_center(57, 0).x(),
                               delta=vue.note_center(57, 1).x()
                               - vue.note_center(57, 0).x())
        # Dans une vue basse, la place va aux notes.
        basse = self._vue(hauteur=170)
        self.assertEqual(basse.force_rects(), [])

    def test_la_geometrie_d_essai_ne_bouge_pas(self):
        from PyQt6.QtTest import QTest

        vue = self._vue()
        vus = []
        vue.noteToggled.connect(lambda n, s: vus.append((n, s)))
        centre = vue.note_center(62, 10)
        self.assertEqual(vue.note_at(centre.x(), centre.y()), (62, 10))
        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, centre.toPoint())
        self.assertEqual(vus, [(62, 10)])
        # Un clic sur le clavier ne pose pas de note.
        touche = vue.key_rect(62).center()
        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, touche.toPoint())
        self.assertEqual(vus, [(62, 10)])

    def test_un_clip_vide_et_un_clip_sans_duree_se_tracent(self):
        vide = self._vue(notes=[])
        vide.set_key(48, "majeur")
        vide.set_ghost(aides_guide.notes((0, 0, 60)), "#28C4E0", steps=8)
        vide.set_marks([(60, 0.0)], "rien")
        with self.assertNoLogs("delugeapp.ui", level="DEBUG"):
            vide.repaint()
        self.assertEqual(vide.force_rects(), [])
        breve = self._vue(notes=[(0, 0.0, 60), (3.5, 0.1, 61)])
        with self.assertNoLogs("delugeapp.ui", level="DEBUG"):
            breve.repaint()
        self.assertEqual(len(breve.force_rects()), 2)


# --------------------------------------------------------------------------- #
# L'Atelier
# --------------------------------------------------------------------------- #

def _lacher_les_pistes(page) -> None:
    """Après un essai : le moteur de la page lâche ses pistes, et celles du
    morceau entier rendent leurs fichiers au dossier temporaire. (Sans Qt :
    la page est peut-être déjà détruite.)"""
    moteur = page._engine
    if moteur is not None:
        moteur.load({}, 0, False, 120.0)
    page._song_tracks.close()


class AtelierCase(PageCase):
    """La page Atelier, sur la carte jetable du test, **en cliquant**.

    Les questions — un nom, un plan, un morceau à choisir — sont remplacées
    le temps du clic ; rien ne part vers une vraie machine.
    """

    def _page(self):
        from delugeapp.ui.pages.atelier import AtelierPage

        page = self.open(AtelierPage)
        self.addCleanup(_lacher_les_pistes, page)
        self.messages = []
        self.ecrits = []
        page.status.connect(self.messages.append)
        page.songWritten.connect(self.ecrits.append)
        return page

    def _clic(self, bouton):
        self.assertTrue(bouton.isEnabled(), _libelle(bouton))
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            bouton.click()
            _APP.processEvents()

    def _onglet(self, page, vue):
        """Montre la vue ``vue`` du plan de travail, en cliquant : l'étape
        qui la contient, dans le ruban, puis — à l'étape Développer — son
        volet, Notes ou Son.

        Les vues gardent leurs numéros d'avant la refonte : 0 le style, 1
        les sons, 2 les clips, 3 la structure, 4 le Deluge ; 5 et 6, le
        mixage et le mastering."""
        from delugeapp.ui.pages import atelier as module

        self._clic(page._ribbon.buttons[module.stage_of(vue)])
        if vue == module.SONS:
            self._clic(page._sound_tab)
        elif vue == module.CLIPS:
            self._clic(page._notes_tab)
        self.assertEqual(page.current_step(), vue)

    def _avance(self, page):
        """Le mode avancé, tel que l'interrupteur de la fenêtre le donne."""
        self.ctx.settings.interface_level = "avance"
        page.apply_level()
        _APP.processEvents()

    def _composer(self, page, genre="techno", basse_midi=False):
        self._clic(page._genre_buttons[genre])
        if basse_midi:
            combo = page._part_kinds["Basse"]
            combo.setCurrentIndex(combo.findData("midi"))
        self._clic(page._compose_button)
        self.assertIsNotNone(page._project)
        return page._project

    def _choisir(self, liste, rang):
        """Un clic sur la ligne ``rang`` d'une liste."""
        from PyQt6.QtCore import QPoint
        from PyQt6.QtTest import QTest

        item = liste.item(rang)
        liste.scrollToItem(item)
        centre = liste.visualItemRect(item).center()
        QTest.mouseClick(liste.viewport(), Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         QPoint(centre.x(), centre.y()))
        _APP.processEvents()

    def _piste(self, page, partie):
        """Choisit la piste qui joue ``partie`` : un clic sur son nom, dans
        la grille du morceau."""
        from PyQt6.QtTest import QTest

        rang = next(i for i, t in enumerate(page._project.tracks)
                    if t.part == partie)
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            QTest.mouseClick(page._matrix, Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier,
                             page._matrix.name_center(rang).toPoint())
            _APP.processEvents()
        self.assertEqual(page._track().part, partie)
        return page._track()

    def _case(self, page, colonne, rangee):
        """Un clic dans la grille : ``rangee`` -1 pour l'en-tête."""
        from PyQt6.QtCore import QPoint
        from PyQt6.QtTest import QTest

        m = page._matrix
        x = m.LABEL_W + colonne * m.COL_W + m.COL_W // 2
        y = (m.HEAD_H // 2 if rangee < 0
             else m.HEAD_H + rangee * m.ROW_H + m.ROW_H // 2)
        QTest.mouseClick(m, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, QPoint(x, y))
        _APP.processEvents()

    def _ecrire(self, page, nom="Essai"):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog, QMessageBox

        with mock.patch.object(QInputDialog, "getText",
                               return_value=(nom, True)), \
                mock.patch.object(QMessageBox, "question",
                                  return_value=QMessageBox.StandardButton.Yes):
            self._clic(page._write_button)
        chemin = self.root / "SONGS" / f"{nom}.XML"
        self.assertTrue(chemin.is_file(), "aucun morceau écrit")
        return chemin

    def _morceaux(self):
        return {p.name for p in (self.root / "SONGS").iterdir()}


class TestLAtelierCompose(AtelierCase):
    """Du style au morceau, dans la page."""

    def test_composer_un_morceau(self):
        page = self._page()
        self.assertFalse(page._write_button.isEnabled())
        projet = self._composer(page)
        parties = [p for p, c in page._part_checks.items() if c.isChecked()]
        self.assertEqual([t.part for t in projet.tracks], parties)
        self.assertTrue(all(t.clips for t in projet.tracks))
        self.assertGreaterEqual(len(projet.sections), 4)
        self.assertEqual(projet.style.genre, "techno")
        self.assertTrue(page._write_button.isEnabled())
        self.assertFalse(hasattr(page, "_complete_button"),
                         "une seule commande écrit le morceau")
        # Composer mène à l'étape Développer : le morceau en haut, les
        # notes de la première piste dessous.
        self.assertEqual(page.current_stage(), 1)
        self.assertEqual(page._ribbon.current(), 1)
        self.assertEqual(page._tabs.currentIndex(), 2)
        self.assertTrue(page._notes_tab.isChecked())
        self.assertTrue(self.messages[-1].startswith("Morceau composé"))

    def test_sans_partie_cochee_rien_n_est_compose(self):
        page = self._page()
        for case in page._part_checks.values():
            if case.isChecked():
                self._clic(case)
        self._clic(page._compose_button)
        self.assertIsNone(page._project)
        self.assertEqual(self.messages[-1], "Cochez au moins une partie.")

    def test_une_basse_midi_garde_son_canal(self):
        page = self._page()
        page._part_channels["Basse"].setValue(5)
        projet = self._composer(page, basse_midi=True)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        self.assertEqual((basse.kind, basse.channel), ("midi", 5))
        self._onglet(page, 1)
        self._piste(page, "Basse")
        self.assertTrue(page._channel.isVisibleTo(page))
        self.assertEqual(page._channel.value(), 5)

    def test_huit_variantes_et_l_adoption(self):
        page = self._page()
        self._composer(page)
        self._onglet(page, 1)
        piste = self._piste(page, "Accords")
        avant = piste.preset.name
        self.assertFalse(page._adopt_button.isEnabled())
        self._clic(page._variants_button)
        self.assertEqual(page._variant_list.count(), 8)
        self._choisir(page._variant_list, 2)
        self._clic(page._adopt_button)
        self.assertNotEqual(piste.preset.name, avant)
        self.assertEqual(piste.preset.name, page._variants[2].preset.name)
        self.assertTrue(self.messages[-1].startswith("La piste prend le son"))

    def test_ajouter_et_retirer_une_piste(self):
        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 1)
        # La nature d'une piste se choisit en mode avancé.
        self.assertTrue(page._new_kind.isHidden())
        self._avance(page)
        self.assertFalse(page._new_kind.isHidden())
        avant = len(projet.tracks)
        page._new_kind.setCurrentIndex(page._new_kind.findData("cv"))
        self._clic(page._add_track_button)
        self.assertEqual(len(projet.tracks), avant + 1)
        neuve = projet.tracks[-1]
        self.assertEqual(neuve.kind, "cv")
        self.assertIn(neuve.channel, (1, 2))
        self.assertTrue(neuve.clips)
        # Elle joue d'office dans la section choisie : sans cela, une piste
        # ajoutée ne s'entendait nulle part.
        self.assertEqual(projet.sections[page._section].cells.get(neuve.uid),
                         neuve.clips[0].key)
        self.assertEqual(page._track().uid, neuve.uid)
        self._clic(page._remove_track_button)
        self.assertEqual(len(projet.tracks), avant)
        self.assertFalse(any(neuve.uid in s.cells for s in projet.sections))


class TestLAtelierClips(AtelierCase):
    """Les clips et leurs variations."""

    def test_varier_ajoute_un_clip_et_garde_l_original(self):
        from delugeapp.core import variation

        page = self._page()
        self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Basse")
        self._choisir(page._clip_list, 0)
        original = piste.clips[0]
        notes = [(e.start, e.note) for e in original.events]
        avant = len(piste.clips)
        actions = page._vary_menu.actions()
        self.assertEqual(len(actions), len(variation.MELODIC))
        actions[1].trigger()                 # « notes »
        _APP.processEvents()
        self.assertEqual(len(piste.clips), avant + 1)
        self.assertEqual([(e.start, e.note) for e in original.events], notes)
        self.assertEqual(page._clip_key, piste.clips[-1].key)
        self.assertIn("« notes » de A", self.messages[-1])

    def test_une_cassure_retire_la_grosse_caisse(self):
        page = self._page()
        self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Batterie")
        self._choisir(page._clip_list, 0)
        self.assertIn("Kick", piste.clips[0].pattern.tracks)
        action = next(a for a in page._vary_menu.actions()
                      if a.text().startswith("Cassure"))
        action.trigger()
        _APP.processEvents()
        self.assertNotIn("Kick", piste.clips[-1].pattern.tracks)

    def test_nouveau_clip_puis_suppression(self):
        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Mélodie")
        page._clip_bars.setCurrentIndex(page._clip_bars.findData(2))
        self._clic(page._new_clip_button)
        neuf = piste.clips[-1]
        self.assertEqual(neuf.bars, 2)
        self.assertEqual(page._clip_key, neuf.key)
        projet.sections[0].cells[piste.uid] = neuf.key
        self._clic(page._delete_clip_button)
        self.assertNotIn(neuf.key, [c.key for c in piste.clips])
        self.assertNotIn(neuf.key, [s.cells.get(piste.uid)
                                    for s in projet.sections])

    def test_ecouter_sans_sortie_audio_le_dit(self):
        page = self._page()
        self._composer(page)
        self._onglet(page, 2)
        self._piste(page, "Accords")
        self._choisir(page._clip_list, 0)
        self._clic(page._listen_clip_button)
        self.assertTrue(_attendre_les_fils(
            lambda: "Aucune sortie audio disponible." in self.messages))

    def test_jouer_sur_le_deluge_sans_machine(self):
        page = self._page()
        self._composer(page)
        self._onglet(page, 2)
        self._piste(page, "Basse")
        self._choisir(page._clip_list, 0)
        self._clic(page._live_button)
        self.assertFalse(page._live_button.isChecked())
        self.assertTrue(self.messages[-1].startswith(
            "Le Deluge n'est pas connecté"))


class TestLAtelierMorceau(AtelierCase):
    """La grille des sections, et les deux écritures."""

    def test_la_grille_se_clique(self):
        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 3)
        self._case(page, 1, -1)
        self.assertEqual(page._section, 1)
        self.assertEqual(page._section_name.text(),
                         projet.sections[1].name)
        piste = projet.tracks[0]
        cles = [c.key for c in piste.clips] + [None]
        vus = []
        for _ in range(len(cles)):
            self._case(page, 0, 0)
            vus.append(projet.sections[0].cells.get(piste.uid))
        self.assertEqual(sorted(vus, key=str), sorted(cles, key=str),
                         "chaque clip, puis le silence")

    def test_ajouter_deplacer_retirer_une_section(self):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog

        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 3)
        self._case(page, 1, -1)
        cases = dict(projet.sections[1].cells)
        avant = len(projet.sections)
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("Pont", True)):
            self._clic(page._add_section_button)
        self.assertEqual(len(projet.sections), avant + 1)
        self.assertEqual((projet.sections[2].name, page._section),
                         ("Pont", 2))
        self.assertEqual(projet.sections[2].cells, cases)
        self._clic(page._right_button)
        self.assertEqual(projet.sections[3].name, "Pont")
        self._clic(page._left_button)
        self._clic(page._left_button)
        self.assertEqual(projet.sections[1].name, "Pont")
        self._clic(page._remove_section_button)
        self.assertEqual(len(projet.sections), avant)
        self.assertNotIn("Pont", [s.name for s in projet.sections])

    def test_structure_du_genre(self):
        page = self._page()
        projet = self._composer(page)
        attendu = [s.name for s in projet.sections]
        self._onglet(page, 3)
        while len(projet.sections) > 1:
            self._clic(page._remove_section_button)
        self._clic(page._structure_button)
        self.assertEqual([s.name for s in projet.sections], attendu)

    def test_ecrire_le_morceau_sur_la_carte(self):
        page = self._page()
        projet = self._composer(page, basse_midi=True)
        chemin = self._ecrire(page)
        song = Song.load(chemin)
        racine = dxml.load(chemin).root
        self.assertEqual(self.ecrits, ["SONGS/Essai.XML"])
        self.assertEqual(len({c.section for c in song.clips}),
                         len([s for s in projet.sections if s.cells]))
        self.assertIsNotNone(racine.find("instruments/midi"),
                             "la basse MIDI n'a pas sa piste")
        self.assertIsNotNone(racine.find("instruments/kit"))
        self.assertTrue(self.lib.search_songs("Essai"))

    def test_partir_d_un_morceau_et_le_completer(self):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog, QMessageBox

        page = self._page()
        self._composer(page)
        original = self._ecrire(page).read_bytes()
        avant = self._morceaux()

        with mock.patch.object(QInputDialog, "getItem",
                               return_value=("Essai", True)):
            self._clic(page._import_button)
        projet = page._project
        self.assertEqual(projet.song_rel, "SONGS/Essai.XML")
        self.assertTrue(all(t.existing is not None for t in projet.tracks))

        # Une piste neuve, jouée dans une section neuve.
        self._onglet(page, 1)
        page._new_kind.setCurrentIndex(page._new_kind.findData("synth"))
        page._new_part.setCurrentIndex(page._new_part.findData("Arpège"))
        self._clic(page._add_track_button)
        neuve = projet.tracks[-1]
        self._onglet(page, 3)
        self._case(page, len(projet.sections) - 1, -1)
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("Pont", True)):
            self._clic(page._add_section_button)
        colonne = page._section
        projet.sections[colonne].cells.pop(neuve.uid, None)
        self._case(page, colonne, len(projet.tracks) - 1)
        self.assertEqual(projet.sections[colonne].cells.get(neuve.uid),
                         neuve.clips[0].key)

        # Des pistes et des sections en plus : l'atelier complète, de
        # lui-même, et le dit avant d'écrire.
        self._onglet(page, 4)
        self.assertIn("Compléter", page._write_hint.text())
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes
                               ) as question:
            self._clic(page._write_button)
        self.assertIn("reste tel quel", question.call_args.args[2])
        neufs = self._morceaux() - avant
        self.assertEqual(len(neufs), 1, neufs)
        nouveau = self.root / "SONGS" / neufs.pop()
        self.assertEqual((self.root / "SONGS" / "Essai.XML").read_bytes(),
                         original, "l'original a changé")
        avant_song = Song.load(self.root / "SONGS" / "Essai.XML")
        apres_song = Song.load(nouveau)
        self.assertGreater(len(apres_song.clips), len(avant_song.clips))
        self.assertEqual(len(apres_song.instruments),
                         len(avant_song.instruments) + 1)
        self.assertTrue(self.messages[-1].startswith(
            "Nouvelle version écrite"))
        self.assertEqual(self.ecrits[-1], "SONGS/" + nouveau.name)

    def test_refuser_le_plan_ne_complete_rien(self):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog, QMessageBox

        page = self._page()
        self._composer(page)
        self._ecrire(page)
        with mock.patch.object(QInputDialog, "getItem",
                               return_value=("Essai", True)):
            self._clic(page._import_button)
        # Une section de plus, après la dernière : de quoi compléter.
        self._onglet(page, 3)
        self._case(page, len(page._project.sections) - 1, -1)
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("Pont", True)):
            self._clic(page._add_section_button)
        avant = self._morceaux()
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.No):
            self._clic(page._write_button)
        self.assertEqual(self._morceaux(), avant)
        self.assertEqual(self.messages[-1], "Rien n'a été écrit.")

    def test_un_kit_sans_nom_ne_se_dit_pas_deux_fois(self):
        """Vu sur SONG047 : « Kit du morceau · Kit du morceau » sous la
        batterie — le kit d'un morceau du Deluge n'a souvent pas de nom, et
        l'atelier l'appelle alors « Kit du morceau »."""
        page = self._page()
        projet = self._composer(page)
        batterie = next(t for t in projet.tracks if t.is_drums)
        self.assertIsNotNone(batterie.kit)
        batterie.kit.name = "Kit du morceau"
        batterie.existing = {"rows": ()}
        page._fill_tracks()
        details = {piste[0]: piste[3] for piste in page._matrix.tracks()}
        self.assertEqual(details[batterie.uid], "Kit du morceau")
        # Un kit qui a un nom le dit toujours.
        batterie.kit.name = "TR-808"
        page._fill_tracks()
        details = {piste[0]: piste[3] for piste in page._matrix.tracks()}
        self.assertEqual(details[batterie.uid], "Kit du morceau · TR-808")

    def test_un_morceau_ouvert_sans_rien_changer_n_a_rien_a_ecrire(self):
        page = self._page()
        self.assertTrue(page.open_song("SONGS/M.XML"))
        self._onglet(page, 4)
        self.assertIn("Rien à écrire", page._write_hint.text())
        avant = self._morceaux()
        self._clic(page._write_button)
        self.assertEqual(self._morceaux(), avant)
        self.assertIn("Rien à écrire", self.messages[-1])
        self.assertEqual(self.ecrits, [])

    def _une_note_de_plus(self, page):
        """Compose « Essai », l'écrit, le rouvre et ajoute une note à sa
        basse : de quoi le retoucher. Rend l'original et le nombre de notes
        du clip avant le geste."""
        from unittest import mock

        from PyQt6.QtTest import QTest
        from PyQt6.QtWidgets import QInputDialog

        from delugeapp.core import atelier

        self._composer(page)
        original = self._ecrire(page).read_bytes()
        with mock.patch.object(QInputDialog, "getItem",
                               return_value=("Essai", True)):
            self._clic(page._import_button)
        self._piste(page, "Basse")
        self._choisir(page._clip_list, 0)
        vue, clip = page._clip_view, page._clip()
        notes = clip.note_count
        libre = next(n for n in range(*vue._note_range)
                     if n not in {int(e.note) for e in clip.events})
        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         vue.note_center(libre, 0).toPoint())
        _APP.processEvents()
        self.assertEqual(atelier.writing_mode(page._project), "patch")
        return original, notes

    def test_refuser_le_plan_n_ecrit_pas_la_copie(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        self._une_note_de_plus(page)
        avant, ecrits = self._morceaux(), list(self.ecrits)
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.No):
            self._clic(page._write_button)
        self.assertEqual(self._morceaux(), avant)
        self.assertEqual(self.ecrits, ecrits)
        self.assertEqual(self.messages[-1], "Rien n'a été écrit.")

    def test_une_note_retouchee_s_ecrit_dans_une_copie(self):
        """Le geste le plus courant sur une boucle du Deluge : une note
        corrigée. La copie est le morceau d'origine, à cette note près."""
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.core import atelier

        page = self._page()
        original, notes = self._une_note_de_plus(page)
        avant = self._morceaux()

        self._onglet(page, 4)
        self.assertIn("copie", page._write_hint.text())
        self.assertIn("octet pour octet", page._write_hint.text())
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes
                               ) as question:
            self._clic(page._write_button)
        plan = question.call_args.args[2]
        self.assertIn("reste tel quel", plan)
        neufs = self._morceaux() - avant
        self.assertEqual(len(neufs), 1, neufs)
        copie = self.root / "SONGS" / neufs.pop()
        self.assertEqual((self.root / "SONGS" / "Essai.XML").read_bytes(),
                         original, "l'original a changé")
        self.assertEqual(self.ecrits[-1], "SONGS/" + copie.name)
        self.assertTrue(self.messages[-1].startswith("Copie retouchée "
                                                     "écrite"),
                        self.messages[-1])
        # La copie est le morceau, plus cette note.
        relu = atelier.from_song(Song.load(copie), self.sd)
        basse = next(t for t in relu.tracks if t.part == "Basse"
                     or (t.name and "asse" in t.name.lower()))
        self.assertEqual(basse.clips[0].note_count, notes + 1)
        self.assertTrue(self.lib.search_songs(copie.stem))
        # Voir le morceau écrit, comme pour un morceau neuf.
        self.assertTrue(page._show_song_button.isVisibleTo(page))

    def test_un_morceau_du_firmware_officiel_se_recrit_quand_on_lui_ajoute(
            self):
        """``M.XML`` vient du firmware 3.0.4, que l'atelier ne sait pas
        compléter : une section de plus, et il le rebâtit avec ses sons —
        en le disant avant d'écrire."""
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog, QMessageBox

        from delugeapp.core import atelier

        page = self._page()
        self.assertTrue(page.open_song("SONGS/M.XML"))
        original = (self.root / "SONGS" / "M.XML").read_bytes()
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("Pont", True)):
            self._clic(page._add_section_button)
        self.assertEqual(atelier.writing_mode(page._project), "rewrite")
        self._onglet(page, 4)
        annonce = page._write_hint.text()
        self.assertIn("rebâti", annonce)
        self.assertIn("3.0.4", annonce)
        avant = self._morceaux()
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("M REFAIT", True)), \
                mock.patch.object(QMessageBox, "question",
                                  return_value=QMessageBox.StandardButton.Yes
                                  ) as question:
            self._clic(page._write_button)
        self.assertIn("rebâti", question.call_args.args[2])
        self.assertEqual(self._morceaux() - avant, {"M REFAIT.XML"})
        self.assertEqual((self.root / "SONGS" / "M.XML").read_bytes(),
                         original)
        refait = Song.load(self.root / "SONGS" / "M REFAIT.XML")
        self.assertGreaterEqual(len({c.section for c in refait.clips}), 2)

    def test_l_annonce_de_l_ecriture_suit_le_morceau(self):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog

        page = self._page()
        self._composer(page)
        self._onglet(page, 4)
        self.assertIn("morceau neuf", page._write_hint.text())
        self._ecrire(page)
        with mock.patch.object(QInputDialog, "getItem",
                               return_value=("Essai", True)):
            self._clic(page._import_button)
        self._onglet(page, 4)
        self.assertIn("Rien à écrire", page._write_hint.text())
        # Une section de plus au milieu du morceau : compléter ne sait pas
        # la mettre à cette place — l'annonce dit qu'il sera rebâti, et
        # pourquoi. Elle suit le geste, sans qu'on quitte l'étape.
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("Pont", True)):
            self._clic(page._add_section_button)
        self.assertIn("rebâti", page._write_hint.text())
        self.assertIn("précède celles du morceau", page._write_hint.text())
        self._clic(page._undo_button)
        self._onglet(page, 4)
        self.assertIn("Rien à écrire", page._write_hint.text())
        # La même section après la dernière : il se complète.
        self._onglet(page, 3)
        self._case(page, len(page._project.sections) - 1, -1)
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("Pont", True)):
            self._clic(page._add_section_button)
        self._onglet(page, 4)
        self.assertIn("Compléter", page._write_hint.text())


class TestLAtelierEnEtapes(AtelierCase):
    """Les six étapes, le ruban qui les montre, et ce que le mode simple
    garde pour plus tard. Chaque test clique."""

    def test_la_touche_d_ecoute_dit_ce_qu_elle_joue(self):
        """La barre du morceau ne sait pas ce que joue sa touche ; la page,
        si : la section choisie — et Espace, selon l'étape."""
        page = self._page()
        aide = page._listen_song_button.toolTip()
        self.assertIn("section choisie", aide)
        self.assertIn("Espace", aide)
        self.assertIn("Développer", aide)

    def test_sans_morceau_chaque_etape_dit_comment_commencer(self):
        from PyQt6.QtWidgets import QStackedWidget

        page = self._page()
        self.assertTrue(page._compose_button.isVisibleTo(page))
        self._onglet(page, 1)
        self.assertEqual(page.current_step(), 1)
        self.assertFalse(page._compose_button.isVisibleTo(page))
        pile = page._tabs.currentWidget()
        self.assertIsInstance(pile, QStackedWidget)
        self.assertEqual(pile.currentIndex(), 1, "l'étape vide ne le dit pas")
        self._onglet(page, 4)
        self.assertFalse(page._write_button.isVisibleTo(page))
        # « Composer un morceau » ramène au style.
        self._clic(page._tabs.currentWidget().currentWidget()._button)
        self.assertEqual(page.current_step(), 0)

    def test_les_etapes_se_suivent_et_se_choisissent(self):
        page = self._page()
        self._composer(page)
        self.assertEqual(page.current_stage(), 1)
        self._onglet(page, 3)
        self.assertEqual((page._ribbon.current(), page.current_stage()),
                         (2, 2))
        self._onglet(page, 4)
        self.assertEqual(page._ribbon.current(), 5)
        self.assertTrue(page._write_button.isVisibleTo(page))
        self._onglet(page, 0)
        self.assertEqual(page._ribbon.current(), 0)
        self.assertTrue(page._compose_button.isVisibleTo(page))
        self.assertEqual(_libelle(page._compose_button),
                         "Recomposer le morceau")

    def test_developper_a_deux_volets_et_retient_le_dernier(self):
        page = self._page()
        self._composer(page)
        # Les volets ne paraissent qu'à l'étape Développer.
        self.assertTrue(page._notes_tab.isVisibleTo(page))
        self.assertTrue(page._notes_tab.isChecked())
        self._clic(page._sound_tab)
        self.assertEqual(page.current_step(), 1)
        self.assertTrue(page._sound_tab.isChecked())
        self.assertFalse(page._notes_tab.isChecked())
        self.assertTrue(page._listen_sound_button.isVisibleTo(page))
        self._clic(page._ribbon.buttons[2])
        self.assertFalse(page._notes_tab.isVisibleTo(page))
        self.assertFalse(page._sound_tab.isVisibleTo(page))
        # Revenir à Développer rend le volet qu'on avait laissé.
        self._clic(page._ribbon.buttons[1])
        self.assertEqual(page.current_step(), 1)
        self._clic(page._notes_tab)
        self.assertEqual(page.current_step(), 2)
        self.assertTrue(page._clip_view.isVisibleTo(page))

    def test_les_six_etapes_ont_leur_vue(self):
        from delugeapp.ui.pages import atelier as module

        page = self._page()
        self._composer(page)
        self.assertEqual(len(page._ribbon.buttons), 6)
        self.assertEqual([b.text() for b in page._ribbon.buttons],
                         ["Idée", "Développer", "Structurer", "Mixer",
                          "Masteriser", "Sortir"])
        vues = []
        for etape in range(6):
            self._clic(page._ribbon.buttons[etape])
            self.assertEqual(page.current_stage(), etape)
            self.assertEqual(module.stage_of(page.current_step()), etape)
            vues.append(page.current_step())
        self.assertEqual(vues, [module.STYLE, module.CLIPS, module.STRUCTURE,
                                module.MIX, module.MASTER, module.DELUGE])
        # Le morceau reste visible à toutes les étapes.
        self.assertTrue(page._matrix.isVisibleTo(page))

    def test_le_clic_sur_une_case_ouvre_le_clip_sauf_a_structurer(self):
        page = self._page()
        projet = self._composer(page)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        rangee = projet.index_of(basse.uid)
        colonne = next(i for i, s in enumerate(projet.sections)
                       if s.cells.get(basse.uid))
        cle = projet.sections[colonne].cells[basse.uid]
        avant = [dict(s.cells) for s in projet.sections]
        # À Développer : le clic ouvre le clip, sans rien changer.
        self._case(page, colonne, rangee)
        self.assertEqual([dict(s.cells) for s in projet.sections], avant)
        self.assertEqual((page._track().uid, page._clip().key),
                         (basse.uid, cle))
        self.assertEqual(page._section, colonne)
        self.assertEqual(page.current_step(), 2)
        self.assertIn("ouvre", page._grid_hint.text())
        # À Mixer aussi, et il mène au volet Notes.
        self._onglet(page, 5)
        self._case(page, colonne, 0)
        self.assertEqual(page.current_step(), 2)
        self.assertEqual(page._track().uid, projet.tracks[0].uid)
        # À Structurer : il change le clip joué.
        self._onglet(page, 3)
        self.assertIn("clip suivant", page._grid_hint.text())
        self._case(page, colonne, rangee)
        self.assertNotEqual(projet.sections[colonne].cells.get(basse.uid),
                            cle)

    def test_une_case_vide_ne_s_ouvre_pas(self):
        page = self._page()
        projet = self._composer(page)
        piste = projet.tracks[0]
        projet.sections[0].cells.pop(piste.uid, None)
        page.refresh()
        self._case(page, 0, 0)
        self.assertIn("ne joue rien", self.messages[-1])

    def test_la_suite_du_morceau_mene_a_structurer(self):
        from PyQt6.QtTest import QTest

        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 3)
        while len(projet.sections) > 1:
            self._clic(page._remove_section_button)
        self._onglet(page, 2)
        page.resize(1300, 760)
        _APP.processEvents()
        suite = page._matrix.suite_rect()
        self.assertFalse(suite.isEmpty())
        QTest.mouseClick(page._matrix, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         suite.center().toPoint())
        _APP.processEvents()
        self.assertEqual(page.current_stage(), 2)

    def test_la_grille_montre_les_notes_de_chaque_clip(self):
        page = self._page()
        projet = self._composer(page)
        m = page._matrix
        for piste in projet.tracks:
            colonne = next(i for i, s in enumerate(projet.sections)
                           if s.cells.get(piste.uid))
            self.assertTrue(m.preview_rects(colonne, piste.uid),
                            "%s : rien dans sa case" % piste.part)
        # Une note dessinée paraît dans la grille du morceau.
        basse = self._piste(page, "Basse")
        colonne = next(i for i, s in enumerate(projet.sections)
                       if s.cells.get(basse.uid) == page._clip().key)
        avant = len(m.preview_rects(colonne, basse.uid))
        vue = page._clip_view
        clip = page._clip()
        libre = next(n for n in range(*vue._note_range)
                     if n not in {int(e.note) for e in clip.events})
        from PyQt6.QtTest import QTest

        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         vue.note_center(libre, 0).toPoint())
        _APP.processEvents()
        self.assertGreater(len(m.preview_rects(colonne, basse.uid)), avant)

    def test_la_grille_nomme_chaque_piste_et_son_son(self):
        page = self._page()
        projet = self._composer(page)
        lignes = {uid: (nom, detail)
                  for uid, nom, _couleur, detail in page._matrix.tracks()}
        for piste in projet.tracks:
            nom, detail = lignes[piste.uid]
            self.assertEqual(nom, piste.part)
            if piste.kind == "synth":
                self.assertIn(piste.preset.name, detail)
            self.assertNotIn(nom, detail, "le détail répète le nom")
        # Une piste d'un morceau du Deluge qui porte le nom de son son ne le
        # dit pas deux fois.
        self.assertTrue(page.open_song("SONGS/M.XML"))
        (ligne,) = page._matrix.tracks()
        self.assertIn("du morceau", ligne[3])
        self.assertNotIn(ligne[1], ligne[3])

    def test_les_titres_de_panneau_suivent_la_couleur_de_l_etape(self):
        """« Clips de la piste » restait à l'ambre de l'étape Idée sous une
        étape Développer verte."""
        page = self._page()
        self._composer(page)
        for vue in (2, 3, 4, 0):
            self._onglet(page, vue)
            couleurs = {t.color() for t in page.findChildren(
                common.SectionTitle)}
            self.assertEqual(couleurs, {page.color},
                             "vue %d : %s" % (vue, couleurs))

    def test_la_piste_choisie_se_voit_dans_la_grille_et_le_plan(self):
        page = self._page()
        projet = self._composer(page)
        piste = self._piste(page, "Accords")
        self.assertEqual(page._matrix.track(), piste.uid)
        self.assertIn("Accords", page._work_zone.title())
        self._onglet(page, 3)
        self.assertNotIn("Accords", page._work_zone.title())
        self.assertEqual(page._matrix.track(), piste.uid)
        self.assertEqual(len(projet.tracks), 4)

    def test_le_guide_pousse_le_plan_de_travail_dans_une_fenetre_large(self):
        from delugeapp.ui.widgets.studio import GuidePanel

        page = self._page()
        self._composer(page)
        page.resize(1320, 760)
        _APP.processEvents()
        guide = page._guide
        self.assertFalse(guide.is_collapsed(), "ouvert d'office")
        self.assertTrue(guide.isVisibleTo(page))
        plan = page._work_zone.geometry()
        self.assertLessEqual(plan.right(), guide.geometry().left(),
                             "le guide recouvre le plan de travail")
        self.assertLessEqual(guide.geometry().right(), page.width())
        large = plan.width()
        # Replié, il rend sa place au plan de travail.
        self._clic(guide.collapse_button)
        _APP.processEvents()
        self.assertTrue(guide.is_collapsed())
        self.assertEqual(page._work_zone.geometry().width(),
                         large + GuidePanel.WIDTH - GuidePanel.TAB_WIDTH)
        self._clic(guide.collapse_button)
        _APP.processEvents()
        self.assertEqual(page._work_zone.geometry().width(), large)

    def test_le_guide_s_ouvre_par_dessus_dans_une_fenetre_etroite(self):
        page = self._page()
        self._composer(page)
        _APP.processEvents()
        self.assertLess(page.width(), 1100)
        guide = page._guide
        self.assertTrue(guide.is_collapsed(), "replié d'office")
        # Sa languette est à droite du plan de travail — sans qu'il ait
        # fallu redimensionner la fenêtre pour l'y mettre.
        self.assertGreaterEqual(guide.geometry().left(),
                                page._work_zone.geometry().right())
        self.assertLessEqual(guide.geometry().right(), page.width())
        large = page._work_zone.geometry().width()
        self._clic(guide.collapse_button)
        _APP.processEvents()
        self.assertFalse(guide.is_collapsed())
        # Il ne pousse rien : il passe par-dessus, calé à droite.
        self.assertEqual(page._work_zone.geometry().width(), large)
        self.assertLess(guide.geometry().left(),
                        page._work_zone.geometry().right())
        self.assertLessEqual(guide.geometry().right(), page.width())
        self.assertGreaterEqual(guide.geometry().left(), 0)
        self.assertLessEqual(guide.geometry().bottom(), page.height())
        # Chaque largeur de fenêtre se souvient de son état.
        page.resize(1320, 760)
        _APP.processEvents()
        self.assertFalse(guide.is_collapsed())
        self._clic(guide.collapse_button)
        page.resize(1000, 680)
        _APP.processEvents()
        self.assertFalse(guide.is_collapsed(),
                         "ouvert dans la fenêtre étroite, il le reste")
        page.resize(1320, 760)
        _APP.processEvents()
        self.assertTrue(guide.is_collapsed(),
                        "replié dans la fenêtre large, il le reste")

    def test_les_commandes_prennent_la_couleur_de_l_etape(self):
        page = self._page()
        self._composer(page)
        self.assertEqual(page.color, theme.STAGE_COLORS[1])
        self.assertIn(theme.STAGE_COLORS[1].upper(),
                      page.styleSheet().upper())
        self._onglet(page, 3)
        self.assertEqual(page.color, theme.STAGE_COLORS[2])
        self.assertIn(theme.STAGE_COLORS[2].upper(),
                      page.styleSheet().upper())
        self.assertNotIn(theme.STAGE_COLORS[1].upper(),
                         page.styleSheet().upper())
        # Le plan de travail aussi ; à Développer, il prend celle de la
        # piste choisie.
        self.assertEqual(page._work_zone.color(), theme.STAGE_COLORS[2])
        self._onglet(page, 2)
        from delugeapp.ui.widgets.atelierviews import part_color

        # La basse, bleue : la batterie a le vert de l'étape, et n'aurait
        # rien prouvé.
        basse = self._piste(page, "Basse")
        self.assertNotEqual(part_color(basse.part), theme.STAGE_COLORS[1])
        self.assertEqual(page._work_zone.color(), part_color(basse.part))
        # Le bouton principal de la vue rayonne de la couleur de l'étape.
        effet = page._listen_clip_button.graphicsEffect()
        self.assertEqual(effet.color().name().upper(),
                         theme.STAGE_COLORS[1].upper())

    def test_une_fenetre_basse_serre_la_grille_du_morceau(self):
        page = self._page()
        self._composer(page)
        page.resize(1000, 760)
        _APP.processEvents()
        haute = page._matrix.ROW_H
        self.assertTrue(page._grid_hint.isVisibleTo(page))
        page.resize(1000, 560)
        _APP.processEvents()
        self.assertLess(page._matrix.ROW_H, haute)
        # La ligne d'aide s'efface : l'infobulle de la grille la dit.
        self.assertFalse(page._grid_hint.isVisibleTo(page))
        self.assertTrue(page._matrix.tip_at(
            page._matrix.LABEL_W + 10, page._matrix.HEAD_H + 10))
        # Le plan de travail garde de quoi travailler.
        self.assertGreaterEqual(page._work_zone.height(), 220)
        self.assertLessEqual(page._work_zone.geometry().bottom(),
                             page.height())
        page.resize(1000, 760)
        _APP.processEvents()
        self.assertEqual(page._matrix.ROW_H, haute)

    def test_un_brouillon_d_avant_la_refonte_se_rouvre_a_developper(self):
        """Sa fiche dit « Clips » : l'étape d'alors mène au volet Notes de
        l'étape Développer."""
        import json

        from delugeapp.ui.pages.atelier import AtelierPage, draft_paths

        page = self._page()
        projet = self._composer(page)
        page.save_draft()
        _donnees, fiche = draft_paths()
        meta = json.loads(fiche.read_text(encoding="utf-8"))
        meta["step"] = "Clips"
        meta.pop("stage", None)
        fiche.write_text(json.dumps(meta), encoding="utf-8")
        from delugeapp.core import atelier as coeur

        donnees = _donnees.read_bytes()
        relu, ancienne = coeur.load_draft(donnees)
        ancienne["step"] = "Clips"
        ancienne.pop("stage", None)
        _donnees.write_bytes(coeur.dump_draft(relu, ancienne))

        seconde = self.open(AtelierPage)
        self.assertEqual(len(seconde._project.tracks), len(projet.tracks))
        self.assertEqual(seconde.current_stage(), 1)
        self.assertEqual(seconde.current_step(), 2)
        self.assertTrue(seconde._notes_tab.isChecked())

    def test_recomposer_demande_avant_de_remplacer(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        premier = self._composer(page)
        self._onglet(page, 0)
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.No
                               ) as question:
            self._clic(page._compose_button)
        self.assertTrue(question.called)
        self.assertIs(page._project, premier, "le morceau a été remplacé")
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            self._clic(page._compose_button)
        self.assertIsNot(page._project, premier)

    def test_l_en_tete_dit_le_morceau_en_cours(self):
        page = self._page()
        self.assertIsNone(getattr(self.ctx, "atelier_state", None))
        self._composer(page)
        origine, resume = page._song_bar.summary()
        self.assertIn("Techno", origine)
        self.assertIn("BPM", resume)
        self.assertEqual(self.ctx.atelier_state["step"], "Développer")
        self.assertIn("Techno", self.ctx.atelier_state["summary"])
        self._onglet(page, 3)
        self.assertEqual(self.ctx.atelier_state["step"], "Structurer")

    def test_le_mode_simple_garde_le_detail_pour_plus_tard(self):
        page = self._page()
        self._composer(page)
        detail = (page._chord_color, page._new_kind, page._edit_sound_button,
                  page._clip_midi_button)
        for widget in detail:
            with self.subTest(widget=type(widget).__name__):
                self.assertTrue(widget.isHidden())
        self._avance(page)
        for widget in detail:
            with self.subTest(widget=type(widget).__name__):
                self.assertFalse(widget.isHidden())

    def test_autre_accord_ne_change_que_l_accord_choisi(self):
        page = self._page()
        self._avance(page)
        self._clic(page._genre_buttons["house"])
        page._chords_list.setCurrentRow(-1)
        self._clic(page._other_chord_button)
        self.assertIn("Choisissez d'abord un accord", self.messages[-1])
        avant = [dict(c) for c in page._current_chords()]
        self._choisir(page._chords_list, 1)
        self._clic(page._other_chord_button)
        apres = page._current_chords()
        self.assertNotEqual(apres[1]["degree"], avant[1]["degree"])
        self.assertEqual(apres[1]["function"], avant[1]["function"])
        self.assertEqual([c["name"] for i, c in enumerate(apres) if i != 1],
                         [c["name"] for i, c in enumerate(avant) if i != 1])
        # La suite choisie est celle du morceau composé.
        projet = self._composer(page, genre="house")
        self.assertEqual([c["name"] for c in projet.progression],
                         [c["name"] for c in apres])

    def test_un_accord_retouche_apres_composition_vaut_pour_la_suivante(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        self._avance(page)
        projet = self._composer(page)
        avant = [c["name"] for c in projet.progression]
        self._onglet(page, 0)
        self._choisir(page._chords_list, 1)
        self._clic(page._other_chord_button)
        retouche = [c["name"] for c in page._current_chords()]
        self.assertNotEqual(retouche, avant)
        self.assertEqual([c["name"] for c in projet.progression], avant,
                         "le morceau en cours a changé")
        self.assertTrue(page._style_note.isVisibleTo(page))
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            self._clic(page._compose_button)
        self.assertEqual([c["name"] for c in page._project.progression],
                         retouche)

    def test_la_couleur_des_accords_choisie_est_jouee(self):
        page = self._page()
        self._avance(page)
        combo = page._chord_color
        combo.setCurrentIndex(combo.findData("septièmes"))
        projet = self._composer(page)
        self.assertTrue(projet.progression)
        for accord in projet.progression:
            with self.subTest(accord=accord["name"]):
                self.assertEqual(len(accord["notes"]), 4)
                self.assertIn(accord["quality"], ("m7", "maj7", "7", "m7b5"))


class TestLAtelierDessineLesClips(AtelierCase):
    """La grille de la batterie, le groove, l'euclidien, le style de jeu et
    les exports — chaque geste à la souris ou au bouton."""

    def _batterie(self, page):
        self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Batterie")
        self._choisir(page._clip_list, 0)
        return piste, piste.clips[0]

    def test_un_clic_dans_la_grille_allume_puis_eteint_un_coup(self):
        from PyQt6.QtTest import QTest

        page = self._page()
        _piste, clip = self._batterie(page)
        vue = page._clip_view
        self.assertTrue(vue.is_editable())
        self.assertIn("Clap", vue.rows())
        avant = len(clip.pattern.tracks.get("Clap", []))
        centre = vue.cell_center("Clap", 3).toPoint()
        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, centre)
        _APP.processEvents()
        self.assertEqual(len(clip.pattern.tracks["Clap"]), avant + 1)
        self.assertIn("coup ajouté au pas 4", self.messages[-1])
        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, centre)
        _APP.processEvents()
        self.assertEqual(len(clip.pattern.tracks.get("Clap", [])), avant)
        self.assertIn("coup retiré", self.messages[-1])

    def test_le_groove_ne_se_cumule_pas(self):
        page = self._page()
        self._avance(page)
        _piste, clip = self._batterie(page)
        self.assertTrue(page._drum_tools.isVisibleTo(page))
        self.assertFalse(page._feel_tools.isVisibleTo(page))
        page._groove.setCurrentIndex(page._groove.findData("MPC 62 %"))
        self._clic(page._groove_button)
        premier = {t: [st.pos for st in pas]
                   for t, pas in clip.pattern.tracks.items()}
        self._clic(page._groove_button)
        second = {t: [st.pos for st in pas]
                  for t, pas in clip.pattern.tracks.items()}
        self.assertEqual(premier, second, "le groove s'est cumulé")
        self.assertTrue(self.messages[-1].startswith("Groove appliqué"))

    def test_une_rangee_euclidienne(self):
        page = self._page()
        self._avance(page)
        _piste, clip = self._batterie(page)
        page._pulses.setValue(5)
        page._steps.setValue(16)
        self._clic(page._euclid_button)
        nom = next(n for n in clip.pattern.tracks if n.startswith("E(5,16)"))
        # Cinq coups par mesure, sur tout le clip.
        self.assertEqual(len(clip.pattern.tracks[nom]), 5 * clip.bars)
        self.assertIn(nom, page._clip_view.rows())

    def test_un_style_de_jeu_fait_un_clip_neuf(self):
        page = self._page()
        self._avance(page)
        self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Accords")
        self.assertTrue(page._feel_tools.isVisibleTo(page))
        self.assertFalse(page._drum_tools.isVisibleTo(page))
        avant = len(piste.clips)
        index = page._feel.findData(piste.feel or "") + 1
        page._feel.setCurrentIndex(index)
        page._feel.activated.emit(index)
        _APP.processEvents()
        self.assertEqual(len(piste.clips), avant + 1)
        self.assertEqual(piste.feel, page._feel.itemData(index))
        self.assertIn("joué « %s »" % page._feel.itemText(index),
                      self.messages[-1])

    def test_le_clip_et_le_morceau_en_midi(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        page = self._page()
        self._avance(page)
        _piste, _clip = self._batterie(page)
        clip_mid = Path(self._tmp.name) / "clip.mid"
        with mock.patch.object(QFileDialog, "getSaveFileName",
                               return_value=(str(clip_mid), "")):
            self._clic(page._clip_midi_button)
        self.assertTrue(clip_mid.is_file())
        self.assertIn(0x99, clip_mid.read_bytes(), "pas sur le canal 10")
        self._onglet(page, 4)
        morceau_mid = Path(self._tmp.name) / "morceau.mid"
        with mock.patch.object(QFileDialog, "getSaveFileName",
                               return_value=(str(morceau_mid), "")):
            self._clic(page._midi_button)
        import unicodedata

        donnees = morceau_mid.read_bytes()
        for section in page._project.sections:
            # Les repères d'un fichier MIDI sont en ASCII : « Montee ».
            ascii_ = unicodedata.normalize("NFKD", section.name).encode(
                "ascii", "ignore")
            self.assertIn(ascii_, donnees)
        self.assertIn("%d section(s)" % len(page._project.sections),
                      self.messages[-1])

    def test_un_extrait_s_ecoute_depuis_l_en_tete(self):
        page = self._page()
        self.assertFalse(page._listen_song_button.isEnabled())
        self._composer(page)
        self._clic(page._listen_song_button)
        self.assertTrue(_attendre_les_fils(
            lambda: "Aucune sortie audio disponible." in self.messages))

    def test_voir_le_morceau_ecrit(self):
        page = self._page()
        self._composer(page)
        self._onglet(page, 4)
        self.assertFalse(page._show_song_button.isVisibleTo(page))
        self._ecrire(page)
        self.assertTrue(page._show_song_button.isVisibleTo(page))
        vers = []
        page.navigateRequested.connect(vers.append)
        self._clic(page._show_song_button)
        self.assertEqual(vers, ["Songs#SONGS/Essai.XML"])


class TestLesSonsRejoignentLAtelier(AtelierCase):
    """Un son ou un kit venu d'une autre page, avant ou après la
    composition."""

    def _preset(self, nom="Essai basse"):
        from delugeapp.core import synthgen

        preset = synthgen.generate(synthgen.GenOptions(
            genre="techno", role="bass", seed=7))
        preset.sound.name = nom
        return preset

    def test_un_son_propose_avant_le_morceau_attend_la_composition(self):
        page = self._page()
        message = page.offer_preset(self._preset(), "Basse")
        self.assertIn("jouera la partie basse", message)
        self.assertEqual(page.current_step(), 0)
        self.assertTrue(page._pending_note.isVisibleTo(page))
        self.assertTrue(page._part_checks["Basse"].isChecked())
        projet = self._composer(page)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        self.assertEqual(basse.preset.sound.name, "Essai basse")
        self.assertFalse(page._pending_note.isVisibleTo(page))

    def test_un_son_propose_pendant_le_morceau_prend_sa_piste(self):
        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 2)
        page.offer_preset(self._preset("Autre basse"), "Basse")
        self.assertEqual(page.current_step(), 1)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        self.assertEqual(basse.preset.sound.name, "Autre basse")
        self.assertEqual(page._track().uid, basse.uid)


class TestLAtelierSurLeDeluge(AtelierCase):
    """[Jouer sur le Deluge], face au Deluge simulé : les notes partent sur
    le canal du lien, et s'arrêtent au second clic."""

    def setUp(self):
        super().setUp()
        from unittest import mock

        from delugeapp.core import midiport

        self.machine = _deluge_simule().DelugeSimule()
        for nom, valeur in (("outputs", lambda: self.machine.devices("out")),
                            ("inputs", lambda: self.machine.devices("in")),
                            ("available", lambda: True)):
            remplacement = mock.patch.object(midiport, nom, valeur)
            remplacement.start()
            self.addCleanup(remplacement.stop)
        self.lien = self.ctx.ensure_link()
        self.machine.brancher(self.lien)
        self.addCleanup(self.lien.disconnect)

    def test_le_clip_part_sur_la_machine_puis_s_arrete(self):
        self.assertTrue(self.lien.connect())
        page = self._page()
        self._composer(page)
        self._onglet(page, 2)
        # La batterie : sa grosse caisse part sur le premier temps.
        self._piste(page, "Batterie")
        self._choisir(page._clip_list, 0)
        sortie = self.machine.sorties[1]
        sortie.envoyes.clear()
        self._clic(page._live_button)
        self.assertTrue(page._live_button.isChecked())
        self.assertIn("à l'arrêt", self.messages[-1])
        _pump(1500)
        notes = [e for e in sortie.envoyes if e[0] == "on"]
        self.assertTrue(notes, "aucune note partie")
        self.assertEqual({e[3] for e in notes}, {self.lien.channel})
        self._clic(page._live_button)
        _pump(100)
        self.assertFalse(page._live_button.isChecked())
        self.assertFalse(self.lien.is_playing)
        self.assertEqual(self.messages[-1],
                         "Le clip ne joue plus sur le Deluge.")


# --------------------------------------------------------------------------- #
# L'éditeur de son
# --------------------------------------------------------------------------- #

def _editeur(son=None, ctx=None):
    from delugeapp.core import synthgen
    from delugeapp.ui.widgets.soundeditor import SoundEditorDialog

    if son is None:
        son = synthgen.generate(synthgen.GenOptions(
            genre="house", role="pad", seed=4)).sound

    class _Ctx:
        player = None
        has_card = False
        sd = None

    dialogue = SoundEditorDialog(ctx or _Ctx(), son)
    dialogue.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    dialogue.show()
    _APP.processEvents()
    return son, dialogue


def _tourner(encodeur, touche, fois=1):
    """Un vrai geste sur un encodeur : les flèches, Début, Fin."""
    from PyQt6.QtTest import QTest

    for _ in range(fois):
        QTest.keyClick(encodeur, touche)
    _APP.processEvents()


class TestEditeurDeSon(WidgetCase):
    """L'éditeur, manipulé comme l'utilisateur : encodeurs au clavier,
    listes, boutons. Il travaille sur une copie."""

    def tearDown(self):
        if getattr(self, "dialogue", None) is not None:
            self.dialogue.close()
        super().tearDown()

    def test_un_cran_change_le_son_et_ce_qu_il_vaut(self):
        son, self.dialogue = _editeur()
        avant = son.display("lpfFrequency")
        editeur = self.dialogue.editor
        editeur.tabs.setCurrentIndex(2)                       # Filtres
        reglage = editeur._controls["lpfFrequency"]
        _tourner(reglage.knob, Qt.Key.Key_End)
        self.assertEqual(reglage.knob.value(), 50)
        self.assertEqual(reglage.caption.text(), "20,2 kHz")
        self.assertEqual(self.dialogue.edited_sound().display("lpfFrequency"),
                         50)
        self.assertEqual(son.display("lpfFrequency"), avant,
                         "l'original a changé")
        self.assertIn("Coupure", self.dialogue.summary.text())
        _tourner(reglage.knob, Qt.Key.Key_Down, 31)
        self.assertEqual(reglage.caption.text(), "237 Hz")

    def test_la_fm_montre_ses_modulateurs_et_eteint_les_filtres(self):
        _son, self.dialogue = _editeur()
        editeur = self.dialogue.editor
        self.assertTrue(editeur._controls["modulator1Amount"].isHidden())
        moteur = editeur._controls["mode"].combo
        moteur.setCurrentIndex(moteur.findData("fm"))
        _APP.processEvents()
        self.assertFalse(editeur._controls["modulator1Amount"].isHidden())
        self.assertTrue(editeur._controls["osc1.type"].isHidden())
        self.assertEqual(self.dialogue.edited_sound().lpf_mode, "Off")
        self.assertEqual(editeur._controls["lpf_mode"].combo.currentData(),
                         "Off")

    def test_ajouter_regler_et_retirer_une_modulation(self):
        _son, self.dialogue = _editeur()
        editeur = self.dialogue.editor
        editeur.tabs.setCurrentIndex(6)
        avant = len(editeur._cable_rows)
        editeur.add_cable_button.click()
        _APP.processEvents()
        self.assertEqual(len(editeur._cable_rows), avant + 1)
        ligne = editeur._cable_rows[-1]
        ligne["destination"].setCurrentIndex(
            ligne["destination"].findData("pitch"))
        ligne["depth"].setValue(5)
        _APP.processEvents()
        self.assertEqual(ligne["effect"].text(), "±0,34 demi-ton")
        cable = self.dialogue.edited_sound().patch_cables[-1]
        self.assertEqual((cable.destination, cable.display()), ("pitch", 5))
        ligne["remove"].click()
        _APP.processEvents()
        self.assertEqual(len(editeur._cable_rows), avant)

    def test_revenir_au_son_de_depart(self):
        son, self.dialogue = _editeur()
        reglage = self.dialogue.editor._controls["volume"]
        _tourner(reglage.knob, Qt.Key.Key_Home)
        self.assertEqual(self.dialogue.edited_sound().display("volume"), 0)
        self.dialogue.reset_button.click()
        _APP.processEvents()
        self.assertEqual(self.dialogue.edited_sound().display("volume"),
                         son.display("volume"))
        self.assertEqual(reglage.knob.value(), son.display("volume"))
        self.assertEqual(self.dialogue.changes(), [])

    def test_garder_ou_annuler(self):
        from PyQt6.QtWidgets import QDialog

        _son, self.dialogue = _editeur()
        self.dialogue.keep_button.click()
        self.assertEqual(self.dialogue.result(), QDialog.DialogCode.Accepted)
        _son, autre = _editeur()
        autre.cancel_button.click()
        self.assertEqual(autre.result(), QDialog.DialogCode.Rejected)
        autre.close()

    def test_ecouter_sans_sortie_audio_le_dit(self):
        _son, self.dialogue = _editeur()
        self.dialogue.listen_button.click()
        self.assertEqual(self.dialogue.summary.text(),
                         "Aucune sortie audio disponible.")


def _exec_avec_retouche(dialogue):
    """Remplace ``exec`` : l'utilisateur ouvre le filtre à fond, garde."""
    from PyQt6.QtWidgets import QDialog

    dialogue.editor.tabs.setCurrentIndex(2)
    _tourner(dialogue.editor._controls["lpfFrequency"].knob, Qt.Key.Key_End)
    dialogue.keep_button.click()
    return QDialog.DialogCode.Accepted


class TestEditeurDansLesPages(AtelierCase):
    """[Modifier le son…] dans l'Atelier et le Générateur."""

    def test_l_atelier_retouche_le_son_d_une_piste(self):
        from unittest import mock

        from delugeapp.ui.widgets.soundeditor import SoundEditorDialog

        page = self._page()
        self._composer(page)
        self._onglet(page, 1)
        piste = self._piste(page, "Accords")
        self.assertTrue(page._edit_sound_button.isEnabled())
        with mock.patch.object(SoundEditorDialog, "exec",
                               _exec_avec_retouche):
            self._clic(page._edit_sound_button)
        self.assertTrue(piste.edited)
        self.assertEqual(piste.preset.sound.display("lpfFrequency"), 50)
        self.assertIn("Retouché à la main", page._sound_text.text())
        self.assertTrue(self.messages[-1].startswith("Son retouché"))
        # Le morceau écrit porte la retouche.
        from delugeapp.core.fixedpoint import to_display as _to_display

        chemin = self._ecrire(page)
        racine = dxml.load(chemin).root
        clip = next(c for c in racine.find("sessionClips")
                    if c.get("instrumentPresetName") == piste.preset.name)
        self.assertEqual(_to_display(
            clip.find("soundParams").get("lpfFrequency")), 50)

    def test_les_variantes_gardent_la_retouche(self):
        """Les huit variantes d'un son retouché portent la retouche ; celles
        proposées avant elle s'effacent."""
        from unittest import mock

        from delugeapp.core import atelier, soundedit, synthgen
        from delugeapp.ui.widgets.soundeditor import SoundEditorDialog

        page = self._page()
        self._composer(page)
        self._onglet(page, 1)
        piste = self._piste(page, "Accords")
        self._clic(page._variants_button)
        self.assertEqual(len(page._variants), 8)
        with mock.patch.object(SoundEditorDialog, "exec",
                               _exec_avec_retouche):
            self._clic(page._edit_sound_button)
        self.assertEqual(page._variants, [])
        self.assertFalse(page._adopt_button.isEnabled())
        self.assertIn("gardent vos retouches", page._sound_text.text())
        self._clic(page._variants_button)
        self.assertEqual(len(page._variants), 8)
        self.assertIn("avec vos retouches", self.messages[-1])
        genere = atelier._generate(piste.options).sound
        for v in page._variants:
            with self.subTest(variante=v.label):
                ecart = soundedit.value(synthgen.generate(v.options).sound,
                                        "lpfFrequency") \
                    - soundedit.value(genere, "lpfFrequency")
                # Coupure ouverte à fond, déplacée de ce que la variante
                # change.
                self.assertEqual(v.preset.sound.display("lpfFrequency"),
                                 max(0, min(50, 50 + ecart)))
        self._choisir(page._variant_list, 3)
        self._clic(page._adopt_button)
        self.assertIs(piste.preset, page._variants[3].preset)
        self.assertTrue(piste.edited)
        self.assertIn("gardent vos retouches", page._sound_text.text())

    def test_annuler_ne_touche_a_rien(self):
        from unittest import mock

        from PyQt6.QtWidgets import QDialog

        from delugeapp.ui.widgets.soundeditor import SoundEditorDialog

        def regler_puis_annuler(dialogue):
            _tourner(dialogue.editor._controls["volume"].knob,
                     Qt.Key.Key_Home)
            dialogue.cancel_button.click()
            return QDialog.DialogCode.Rejected

        page = self._page()
        self._composer(page)
        self._onglet(page, 1)
        piste = self._piste(page, "Accords")
        avant = piste.preset
        volume = avant.sound.display("volume")
        with mock.patch.object(SoundEditorDialog, "exec",
                               regler_puis_annuler):
            self._clic(page._edit_sound_button)
        self.assertIs(piste.preset, avant)
        self.assertEqual(piste.preset.sound.display("volume"), volume)
        self.assertFalse(piste.edited)

    def test_une_piste_midi_ne_se_retouche_pas(self):
        page = self._page()
        self._composer(page, basse_midi=True)
        self._onglet(page, 1)
        self._piste(page, "Basse")
        self.assertFalse(page._edit_sound_button.isEnabled())

    def test_le_generateur_retouche_son_son(self):
        from unittest import mock

        from delugeapp.ui.pages.generator import GeneratorPage
        from delugeapp.ui.widgets.soundeditor import SoundEditorDialog

        page = self.open(GeneratorPage)
        messages = []
        page.status.connect(messages.append)
        self._clic(_bouton(page, "Générer"))
        historique = len(page._history)
        with mock.patch.object(SoundEditorDialog, "exec",
                               _exec_avec_retouche):
            self._clic(page._edit_button)
        self.assertEqual(len(page._history), historique + 1)
        self.assertEqual(page._preset.sound.display("lpfFrequency"), 50)
        self.assertTrue(messages[-1].startswith("Son retouché"))


class TestLAtelierGardeLeTravail(AtelierCase):
    """Ce que l'atelier ne perd plus (améliorations du 7 novembre 2026).

    Défaire un geste, revenir à un son essayé, corriger une note, retrouver
    le morceau après une fermeture, remplacer une version qu'il a écrite :
    tout se fait en cliquant, comme l'utilisateur.
    """

    def _synthe(self, page):
        self._onglet(page, 1)
        return self._piste(page, "Basse")

    def test_defaire_et_refaire_un_autre_son(self):
        page = self._page()
        self._composer(page)
        piste = self._synthe(page)
        avant = piste.preset.name
        self.assertFalse(page._redo_button.isEnabled())
        self._clic(page._other_sound_button)
        apres = page._track().preset.name
        self.assertNotEqual(apres, avant)
        self.assertIn("autre son", page._undo_button.toolTip())

        self._clic(page._undo_button)
        self.assertEqual(page._track().preset.name, avant)
        self.assertEqual(page._track().part, "Basse")
        self.assertIn("Défait", self.messages[-1])
        self._clic(page._redo_button)
        self.assertEqual(page._track().preset.name, apres)

    def test_ctrl_z_defait_une_piste_retiree(self):
        from PyQt6.QtTest import QTest

        page = self._page()
        projet = self._composer(page)
        pistes = len(projet.tracks)
        self._synthe(page)
        self._clic(page._remove_track_button)
        self.assertEqual(len(page._project.tracks), pistes - 1)
        page.setFocus()
        QTest.keyClick(page, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        _APP.processEvents()
        self.assertEqual(len(page._project.tracks), pistes)

    def test_defaire_une_recomposition_rend_le_morceau(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        premier = self._composer(page)
        noms = [t.preset.name for t in premier.tracks if t.preset]
        self._onglet(page, 0)
        page._seed.setValue(page._seed.value() + 7)
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            self._clic(page._compose_button)
        self.assertIsNot(page._project, premier)
        self._clic(page._undo_button)
        self.assertEqual([t.preset.name for t in page._project.tracks
                          if t.preset], noms)

    def test_un_son_essaye_se_reprend(self):
        """Trente « Autre son » d'affilée, le 23 octobre : le bon était
        perdu au clic suivant."""
        page = self._page()
        self._composer(page)
        piste = self._synthe(page)
        self.assertFalse(page._history_host.isVisibleTo(page))
        premier = piste.preset.name
        self._clic(page._other_sound_button)
        self._clic(page._other_sound_button)
        self.assertTrue(page._history_host.isVisibleTo(page))
        self.assertEqual(page._history_box.count(), 2)
        # Le plus récent en tête : le premier son est le second de la liste.
        page._history_box.setCurrentIndex(1)
        self.assertIn(premier, page._history_box.currentText())
        actuel = page._track().preset.name
        self._clic(page._history_button)
        self.assertEqual(page._track().preset.name, premier)
        # Le son remplacé rejoint la liste, et se défait comme le reste.
        self.assertIn(actuel, page._history_box.itemText(0))
        self._clic(page._undo_button)
        self.assertEqual(page._track().preset.name, actuel)

    def test_les_notes_d_un_synthe_se_dessinent(self):
        page = self._page()
        self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Basse")
        clip = page._clip()
        self.assertIsNotNone(clip)
        vue = page._clip_view
        self.assertTrue(vue.is_editable())
        occupees = {(int(e.note), s) for e in clip.events
                    for s in range(int(e.start),
                                   int(e.start + e.length) or 1)}
        note, pas = next((n, s) for s in range(clip.steps)
                         for n in range(*vue._note_range)
                         if (n, s) not in occupees)
        avant = clip.note_count

        from PyQt6.QtTest import QTest

        def cliquer(n, s):
            centre = vue.note_center(n, s).toPoint()
            QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier, centre)
            _APP.processEvents()

        cliquer(note, pas)
        self.assertEqual(clip.note_count, avant + 1)
        self.assertIn("note ajoutée", self.messages[-1])
        self.assertTrue(any(int(e.note) == note and int(e.start) == pas
                            for e in piste.clip(clip.key).events))
        cliquer(note, pas)
        self.assertEqual(clip.note_count, avant)
        self.assertIn("note retirée", self.messages[-1])

    def test_le_morceau_revient_apres_la_fermeture(self):
        from delugeapp.ui.pages.atelier import AtelierPage, draft_state

        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 3)
        page._song_name.setText("MON ESSAI")
        page.save_draft()
        etat = draft_state()
        self.assertIsNotNone(etat)
        self.assertEqual(etat["step"], "Structurer")

        seconde = self.open(AtelierPage)
        self.assertIsNotNone(seconde._project)
        self.assertEqual([t.part for t in seconde._project.tracks],
                         [t.part for t in projet.tracks])
        self.assertEqual(seconde.current_step(), 3)
        self.assertEqual(seconde._song_name.text(), "MON ESSAI")

    def test_un_brouillon_illisible_est_mis_de_cote(self):
        from delugeapp.ui.pages.atelier import AtelierPage, draft_paths

        donnees, _fiche = draft_paths()
        donnees.parent.mkdir(parents=True, exist_ok=True)
        donnees.write_bytes(b"pas un brouillon")
        page = self.open(AtelierPage)
        self.assertIsNone(page._project)
        self.assertFalse(donnees.exists())
        self.assertTrue(donnees.with_name(donnees.name + ".illisible")
                        .exists())

    def test_la_fenetre_garde_le_morceau_en_se_fermant(self):
        """Fermer l'application — ou changer de langue — le perdait."""
        from delugeapp.ui import mainwindow as mw
        from delugeapp.ui.pages.atelier import draft_paths

        class Fenetre(MainWindowCase):
            def runTest(self):
                pass

        fenetre_cas = Fenetre()
        fenetre_cas.setUp()
        try:
            win = fenetre_cas.window()
            win.go_to("Atelier")
            page = win._pages["Atelier"]
            self._clic(page._genre_buttons["house"])
            self._clic(page._compose_button)
            donnees, _fiche = draft_paths()
            donnees.unlink(missing_ok=True)
            win.close()
            self.assertTrue(donnees.is_file())
            self.assertIsInstance(win, mw.MainWindow)
        finally:
            fenetre_cas.tearDown()

    def test_une_version_ecrite_par_l_atelier_se_remplace(self):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog, QMessageBox

        page = self._page()
        self._composer(page)
        chemin = self._ecrire(page, "REPRISE")
        premier = chemin.read_bytes()
        self.assertIn("SONGS/REPRISE.XML", page._project.written)

        # Une retouche, puis la même écriture : la question vient, Oui.
        self._synthe(page)
        self._clic(page._other_sound_button)
        questions = []

        def repondre(_parent, titre, *_a, **_k):
            questions.append(titre)
            return QMessageBox.StandardButton.Yes

        with mock.patch.object(QInputDialog, "getText",
                               return_value=("REPRISE", True)), \
                mock.patch.object(QMessageBox, "question", repondre):
            self._clic(page._write_button)
        self.assertIn("Remplacer le morceau ?", questions)
        self.assertNotIn("REPRISE 2.XML", self._morceaux())
        self.assertNotEqual(chemin.read_bytes(), premier)
        gardes = list((self.root / "_BACKUP").glob(
            "remplaces-*/SONGS/REPRISE.XML"))
        self.assertEqual([g.read_bytes() for g in gardes], [premier])

    def test_un_morceau_change_sur_la_machine_ne_se_remplace_pas(self):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog, QMessageBox

        page = self._page()
        self._composer(page)
        chemin = self._ecrire(page, "MACHINE")
        # Le Deluge l'a réenregistré : il n'est plus celui de l'atelier.
        chemin.write_bytes(chemin.read_bytes() + b"\n")
        questions = []

        def repondre(_parent, titre, *_a, **_k):
            questions.append(titre)
            return QMessageBox.StandardButton.Yes

        with mock.patch.object(QInputDialog, "getText",
                               return_value=("MACHINE", True)), \
                mock.patch.object(QMessageBox, "question", repondre):
            self._clic(page._write_button)
        self.assertNotIn("Remplacer le morceau ?", questions)
        self.assertIn("MACHINE 2.XML", self._morceaux())
        self.assertTrue(chemin.read_bytes().endswith(b"\n"))


# --------------------------------------------------------------------------- #
# L'atelier : écouter en boucle, dessiner, choisir, retrouver ses morceaux
# (10 novembre 2026)
# --------------------------------------------------------------------------- #

class _FauxLecteur:
    """Un lecteur audio qui note ce qu'on lui fait jouer, sans rien sortir."""

    available = True

    def __init__(self):
        self.joues = []          # (trames, fréquence, en boucle)
        self.remplaces = []      # trames échangées en place, boucle en cours
        self.is_playing = False
        self.lu = 0.0            # secondes « écoulées »
        self.arrets = 0
        self._courant = None     # (trames, en boucle) de ce qui joue

    def set_volume(self, _volume):
        pass

    def play_array(self, data, sample_rate, loop=False):
        self.joues.append((np.asarray(data), int(sample_rate), bool(loop)))
        self._courant = (np.asarray(data), bool(loop))
        self.is_playing = True

    def replace_array(self, data, sample_rate):
        """Comme le vrai lecteur : seulement une boucle en cours, et de
        même durée."""
        if not self.is_playing or self._courant is None \
                or not self._courant[1] \
                or np.asarray(data).shape != self._courant[0].shape:
            return False
        self.remplaces.append(np.asarray(data))
        self._courant = (np.asarray(data), True)
        return True

    def stop(self):
        self.is_playing = False
        self._courant = None
        self.arrets += 1

    def position(self):
        return self.lu

    def silence_reason(self):
        return ""


class TestLeStyleSuitLeMorceau(AtelierCase):
    """L'étape Style montre le morceau en cours, pas ses réglages d'avant.

    Vu le 10 novembre 2026 sur le brouillon de l'utilisateur : un morceau de
    deep house à 120 BPM, repris au lancement, sous une étape Style restée
    sur « Techno, 136 BPM ». [Recomposer] aurait changé de genre, et le
    compteur de tempo mentait.
    """

    def test_un_morceau_repris_au_lancement_montre_son_style(self):
        from delugeapp.ui.pages.atelier import AtelierPage

        page = self._page()
        self._clic(page._genre_buttons["deep_house"])
        page._bpm.setValue(121)
        page._root.setCurrentIndex(2)                 # ré
        page._scale.setCurrentIndex(page._scale.findData("dorien"))
        self._clic(page._part_checks["Mélodie"])      # sans mélodie
        self._clic(page._compose_button)
        page.save_draft()

        seconde = self.open(AtelierPage)
        projet = seconde._project
        self.assertEqual(projet.style.genre, "deep_house")
        self.assertTrue(seconde._genre_buttons["deep_house"].isChecked())
        self.assertFalse(seconde._genre_buttons["techno"].isChecked())
        self.assertEqual(seconde._bpm.value(), 121)
        self.assertEqual(projet.style.tempo(), 121)
        self.assertEqual(seconde._root.currentIndex(), 2)
        self.assertEqual(seconde._scale.currentData(), "dorien")
        self.assertFalse(seconde._part_checks["Mélodie"].isChecked())
        self.assertTrue(seconde._part_checks["Basse"].isChecked())
        self.assertFalse(seconde._style_note.isVisibleTo(seconde))
        # Recomposer garde donc le genre, sans qu'on y touche.
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        seconde.show_step(0)
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            self._clic(seconde._compose_button)
        self.assertEqual(seconde._project.style.genre, "deep_house")
        self.assertEqual(seconde._project.style.tempo(), 121)

    def test_defaire_un_tempo_rend_le_compteur(self):
        page = self._page()
        projet = self._composer(page)
        avant = int(projet.style.tempo())
        self._onglet(page, 0)
        page._bpm.setValue(avant + 9)
        self.assertEqual(page._project.style.tempo(), avant + 9)
        self._clic(page._undo_button)
        self.assertEqual(page._project.style.tempo(), avant)
        self.assertEqual(page._bpm.value(), avant)

    def test_defaire_une_recomposition_rend_le_style(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        self._composer(page, genre="house")
        tempo = page._bpm.value()
        self._onglet(page, 0)
        self._clic(page._genre_buttons["dnb"])
        # Choisir un genre prépare le morceau suivant : celui en cours garde
        # son tempo (avant, chaque pad essayé le changeait).
        self.assertEqual(page._project.style.tempo(), tempo)
        self.assertEqual(page._bpm.value(), tempo)
        self.assertIn("tempo du genre", page._style_note.text())
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            self._clic(page._compose_button)
        self.assertEqual(page._project.style.genre, "dnb")
        bas, haut = genres.genre("dnb").bpm
        self.assertEqual(page._bpm.value(), int(round((bas + haut) / 2.0)))
        self.assertEqual(page._project.style.tempo(), page._bpm.value())
        self._clic(page._undo_button)
        self.assertEqual(page._project.style.genre, "house")
        self.assertTrue(page._genre_buttons["house"].isChecked())
        self.assertEqual(page._bpm.value(), tempo)

    def test_un_tempo_regle_l_emporte_sur_celui_du_genre(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        self._composer(page, genre="house")
        self._onglet(page, 0)
        self._clic(page._genre_buttons["dnb"])
        page._bpm.setValue(150)
        self.assertNotIn("tempo du genre", page._style_note.text())
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            self._clic(page._compose_button)
        self.assertEqual((page._project.style.genre,
                          page._project.style.tempo()), ("dnb", 150))

    def test_un_morceau_de_la_carte_prend_le_genre_choisi(self):
        """Le fichier ne dit pas son genre : celui du pad devient le sien,
        pour ses sons et ses clips neufs — sans toucher à son tempo."""
        page = self._page()
        self.assertTrue(page.open_song("SONGS/M.XML"))
        tempo = page._project.style.tempo()
        self._onglet(page, 0)
        self._clic(page._genre_buttons["house"])
        self.assertEqual(page._project.style.genre, "house")
        self.assertEqual(page._project.style.tempo(), tempo)
        self.assertIn("House", self.messages[-1])
        self._clic(page._undo_button)
        self.assertNotEqual(page._project.style.genre, "house")

    def test_un_morceau_de_la_carte_donne_son_tempo(self):
        page = self._page()
        self._clic(page._genre_buttons["dnb"])
        self.assertTrue(page.open_song("SONGS/M.XML"))
        self.assertEqual(page._bpm.value(),
                         int(round(page._project.style.tempo())))
        self.assertEqual(page._root.currentIndex(),
                         page._project.style.root % 12)
        # Le genre, que le fichier ne dit pas, reste celui qu'on a choisi.
        self.assertTrue(page._genre_buttons["dnb"].isChecked())


class EcouteCase(AtelierCase):
    """L'atelier, avec un lecteur qui note ce qu'on lui fait jouer."""

    def setUp(self):
        super().setUp()
        self.lecteur = _FauxLecteur()
        self.ctx.player = self.lecteur

    def _rendus_de_boucle(self):
        """Note, le temps d'un ``with``, chaque rendu de boucle —
        ``_render_tracks``, le fil qui calcule ce qu'on va entendre. La
        mesure du mélange, que le guide refait après un geste de console,
        relit les mêmes pistes (``raw_tracks``) sans rien rejouer : la
        compter faisait dépendre l'essai du moment où sa minuterie sonne."""
        import contextlib
        from unittest import mock

        from delugeapp.ui.pages import atelier as page_atelier

        vrai, rendus = page_atelier._render_tracks, []

        def note(passage, sd=None, loop_bars=0, cache=None,
                 should_stop=None):
            rendus.append(passage)
            return vrai(passage, sd, loop_bars, cache, should_stop)

        @contextlib.contextmanager
        def le_temps():
            with mock.patch.object(page_atelier, "_render_tracks", note):
                yield rendus

        return le_temps()

    def _clip_de(self, page, partie="Basse"):
        self._onglet(page, 2)
        piste = self._piste(page, partie)
        self._choisir(page._clip_list, 0)
        return piste, page._clip()

    def _joue(self):
        """Attend le rendu, et rend ``(trames, en boucle)`` de ce qui joue."""
        self.assertTrue(_attendre_les_fils(lambda: bool(self.lecteur.joues)),
                        "rien n'a été joué")
        audio, frequence, boucle = self.lecteur.joues[-1]
        self.assertEqual(frequence, 44100)
        return audio, boucle


class TestLAtelierEcouteEnBoucle(EcouteCase):
    """[En boucle], la tête de lecture, [Arrêter], [Avec le morceau]."""

    def test_le_clip_tourne_en_boucle_et_en_mesure(self):
        page = self._page()
        projet = self._composer(page)
        _piste, clip = self._clip_de(page)
        self.assertTrue(page._loop_button.isChecked())
        self._clic(page._listen_clip_button)
        audio, boucle = self._joue()
        self.assertTrue(boucle)
        tempo = projet.style.tempo()
        self.assertEqual(audio.shape[0],
                         round(clip.bars * 4 * 60.0 / tempo * 44100))
        # La tête de lecture suit le lecteur, dans la grille du clip.
        self.lecteur.lu = 0.5
        _pump(150)
        pas = 0.5 / (60.0 / tempo / 4.0)
        self.assertAlmostEqual(page._clip_view._playhead, pas % clip.steps,
                               places=3)
        # Au second tour, elle repart du début.
        self.lecteur.lu = clip.bars * 4 * 60.0 / tempo + 0.25
        _pump(150)
        self.assertAlmostEqual(page._clip_view._playhead,
                               0.25 / (60.0 / tempo / 4.0), places=2)
        self._clic(page._stop_button)
        self.assertFalse(self.lecteur.is_playing)
        self.assertIsNone(page._clip_view._playhead)

    def test_l_ecoute_passe_par_le_moteur(self):
        """Ce qu'on entend est passé par la console du projet : une tranche
        tout en bas fait taire sa piste, la marge baisse le tout."""
        from delugeapp.core import mixer

        page = self._page()
        # Les accords seuls, avant tout morceau : le même chemin, console
        # au neutre.
        from unittest import mock

        from delugeapp.ui.pages import atelier as page_atelier

        vrai, recus = page_atelier._render_mix, []

        def espion(passage, mix=None, sd=None, loop_bars=0, cache=None,
                   should_stop=None):
            recus.append(mix)
            return vrai(passage, mix, sd, loop_bars, cache, should_stop)

        with mock.patch.object(page_atelier, "_render_mix", espion):
            self._clic(page._listen_chords_button)
            accords, boucle = self._joue()
        self.assertFalse(boucle)
        self.assertGreater(float(np.max(np.abs(accords))), 0.01)
        # Des accords composés ici : la marge d'un morceau composé ici.
        self.assertEqual(recus, [atelier_core().starting_mix()])
        self._clic(page._stop_button)
        projet = self._composer(page)
        piste, _clip = self._clip_de(page)
        self._clic(page._listen_clip_button)
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.joues) == 2))
        nu = self.lecteur.joues[-1][0]
        self.assertGreater(float(np.max(np.abs(nu))), 0.01)
        self._clic(page._stop_button)
        # Un morceau composé ici part avec de la marge ; douze décibels de
        # plus s'entendent.
        self.assertEqual(projet.mix.master.gain,
                         atelier_core().START_MARGIN_DB)
        projet.mix.master.gain -= 12.0
        self._clic(page._listen_clip_button)
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.joues) == 3))
        bas = self.lecteur.joues[-1][0]
        self.assertLess(float(np.max(np.abs(bas))),
                        0.5 * float(np.max(np.abs(nu))))
        self._clic(page._stop_button)
        projet.mix.strip(piste.uid).gain = mixer.GAIN_FLOOR
        self._clic(page._listen_clip_button)
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.joues) == 4))
        self.assertLess(float(np.max(np.abs(self.lecteur.joues[-1][0]))),
                        1e-9)

    def test_sans_boucle_le_clip_joue_une_fois_avec_sa_queue(self):
        page = self._page()
        projet = self._composer(page)
        _piste, clip = self._clip_de(page)
        self._clic(page._loop_button)
        self.assertFalse(page._loop_button.isChecked())
        self.assertEqual(self.messages[-1], "L'écoute joue une fois.")
        # Un seul réglage : le bouton de l'étape Structure le montre aussi.
        self.assertFalse(page._loop_section_button.isChecked())
        self._clic(page._listen_clip_button)
        audio, boucle = self._joue()
        self.assertFalse(boucle)
        mesure = round(clip.bars * 4 * 60.0 / projet.style.tempo() * 44100)
        self.assertGreater(audio.shape[0], mesure,
                           "la queue du son a été coupée")
        # La dernière mesure passée, la tête de lecture s'efface.
        self.lecteur.lu = audio.shape[0] / 44100.0 - 0.01
        _pump(150)
        self.assertIsNone(page._clip_view._playhead)

    def test_arreter_pendant_le_calcul_ne_joue_rien(self):
        """Avant, le son partait une seconde après qu'on l'avait arrêté."""
        page = self._page()
        self._composer(page)
        self._clip_de(page)
        self._clic(page._listen_clip_button)
        self._clic(page._stop_button)
        self.assertTrue(_attendre_les_fils(lambda: True))
        _pump(100)
        self.assertEqual(self.lecteur.joues, [])

    def test_deux_ecoutes_coup_sur_coup_n_en_jouent_qu_une(self):
        page = self._page()
        self._composer(page)
        self._clip_de(page)
        self._clic(page._listen_clip_button)
        self._clic(page._listen_clip_button)
        self._joue()
        self.assertTrue(_attendre_les_fils(lambda: True))
        _pump(100)
        self.assertEqual(len(self.lecteur.joues), 1)

    def test_arreter_un_son_en_calcul_ne_joue_rien(self):
        """Le rendu d'un son seul ne sait pas s'interrompre : il va au bout,
        et c'est son numéro d'écoute, dépassé, qui l'empêche de jouer."""
        page = self._page()
        self._composer(page)
        self._onglet(page, 1)
        self._piste(page, "Basse")
        self._clic(page._listen_sound_button)
        self._clic(page._stop_button)
        self.assertTrue(_attendre_les_fils(lambda: True))
        _pump(100)
        self.assertEqual(self.lecteur.joues, [])
        self.assertNotIn("Rien à écouter ici.", self.messages)
        # Deux sons demandés coup sur coup : seul le dernier joue.
        self._clic(page._listen_sound_button)
        self._clic(page._listen_sound_button)
        self._joue()
        self.assertTrue(_attendre_les_fils(lambda: True))
        _pump(100)
        self.assertEqual(len(self.lecteur.joues), 1)

    def test_le_clip_s_ecoute_avec_le_morceau(self):
        page = self._page()
        self._composer(page)
        piste, clip = self._clip_de(page)
        self.assertFalse(page._context_button.isChecked())
        self._clic(page._listen_clip_button)
        seul, _boucle = self._joue()
        self._clic(page._context_button)
        self.assertEqual(self.messages[-1],
                         "Le clip s'écoute avec les autres pistes du "
                         "morceau.")
        self._clic(page._listen_clip_button)
        self.assertIn("avec le morceau", self.messages[-1])
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.joues) == 2))
        ensemble, _frequence, boucle = self.lecteur.joues[-1]
        self.assertTrue(boucle)
        self.assertEqual(page._heard[:3], ("clip", piste.uid, clip.key))
        n = min(seul.shape[0], ensemble.shape[0])
        self.assertFalse(np.allclose(seul[:n], ensemble[:n], atol=1e-4),
                         "les autres pistes ne s'entendent pas")

    def test_la_section_montre_ou_en_est_la_lecture(self):
        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 3)
        rang = next(i for i, s in enumerate(projet.sections) if s.cells)
        self._case(page, rang, -1)
        self._clic(page._listen_section_button)
        audio, boucle = self._joue()
        self.assertTrue(boucle)
        mesures = min(8, projet.sections[rang].bars)
        tempo = projet.style.tempo()
        self.assertEqual(audio.shape[0],
                         round(mesures * 4 * 60.0 / tempo * 44100))
        self.lecteur.lu = mesures * 4 * 60.0 / tempo / 4.0
        _pump(150)
        colonne, part = page._matrix.playing()
        self.assertEqual(colonne, rang)
        self.assertAlmostEqual(part, 0.25, places=2)
        # La lecture finie d'elle-même (Espace arrête le lecteur sans
        # passer par la page), la tête s'efface.
        self.lecteur.is_playing = False
        _pump(150)
        self.assertIsNone(page._matrix.playing())

    def test_un_clip_vide_ne_lance_aucun_rendu(self):
        page = self._page()
        self._composer(page)
        self._clip_de(page)
        self._clic(page._empty_clip_button)
        self._clic(page._listen_clip_button)
        self.assertEqual(self.messages[-1],
                         "Ce clip est vide : dessinez-y des notes.")
        self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertEqual(self.lecteur.joues, [])


class _FauxLecteurDirect(_FauxLecteur):
    """Un lecteur qui sait jouer une source — le moteur de mixage — : il la
    garde, et la tire quand l'essai le demande, comme le ferait la sortie
    audio."""

    def __init__(self):
        super().__init__()
        self.sources = []           # chaque source jouée
        self.refuse = False         # la sortie ne sait pas
        self.sortis = 0             # trames tirées de la source en cours
        self._source = None

    def play_source(self, source, sample_rate=44100):
        if self.refuse:
            return False
        self.sources.append(source)
        self._source = source
        self.sortis = 0
        self.lu = 0.0
        self.is_playing = True
        return True

    def tirer(self, trames=2048):
        """La suite du son, ou ``None`` quand la source a fini."""
        bloc = self._source.read(trames)
        if bloc is None:
            self.is_playing = False
            return None
        self.sortis += bloc.shape[0]
        self.lu = self.sortis / 44100.0
        return bloc

    def source_position(self):
        return self.sortis

    def play_array(self, data, sample_rate, loop=False):
        self._source = None
        super().play_array(data, sample_rate, loop)

    def stop(self):
        super().stop()
        self._source = None


class TestLEcouteEnDirect(EcouteCase):
    """Le moteur de mixage joue pendant qu'on règle : les pistes brutes se
    calculent une fois, le lecteur tire le moteur, et ni une piste coupée
    ni une piste isolée ne relancent de calcul."""

    def setUp(self):
        super().setUp()
        from delugeapp.core import mixer

        if not mixer.live():
            self.skipTest("numba n'est pas installé : pas d'écoute en direct")
        self.lecteur = _FauxLecteurDirect()
        self.ctx.player = self.lecteur

    def _en_direct(self, nombre=1):
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.sources) >= nombre),
            "le moteur n'a pas été joué")
        self.assertEqual(len(self.lecteur.sources), nombre)
        return self.lecteur.sources[-1]

    @staticmethod
    def _crete(bloc) -> float:
        return float(np.max(np.abs(bloc)))

    def _section(self, page, projet):
        """Lance l'écoute de la section la plus pleine."""
        rang = atelier_core().fullest_section(projet)
        self._onglet(page, 3)
        self._case(page, rang, -1)
        self._clic(page._listen_section_button)
        return rang

    def test_ecouter_charge_le_moteur_et_joue_la_source(self):
        import copy
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        projet = self._composer(page)
        piste, clip = self._clip_de(page)
        self.assertTrue(page._can_live())
        coeur = atelier_core()
        vrai, recus = mixer.Engine.set_mix, []

        def espion(moteur_, mix, audible=None, source=None):
            recus.append((moteur_, copy.deepcopy(mix), audible))
            return vrai(moteur_, mix, audible, source)

        with mock.patch.object(coeur, "raw_tracks",
                               wraps=coeur.raw_tracks) as rendus, \
                mock.patch.object(mixer, "prepare",
                                  wraps=mixer.prepare) as chauffe, \
                mock.patch.object(mixer.Engine, "set_mix", espion):
            self._clic(page._listen_clip_button)
            moteur = self._en_direct()
        # Ses boucles sont chargées dans le fil du rendu : c'est le fil de
        # l'interface qui le tirera.
        self.assertEqual(chauffe.call_count, 1)
        # Le cache de la page suit les écoutes : un geste ne refait que ce
        # qu'il change.
        self.assertIs(rendus.call_args.kwargs["cache"], page._render_cache)
        # Le moteur reçoit le mixage du projet avant de jouer ; un clip
        # écouté seul s'entend, quoi qu'on ait coupé.
        # (La préparation du moteur fait son propre mélange d'essai, par
        # un autre moteur : il ne compte pas.)
        self.assertIs(moteur, page._engine)
        self.assertEqual([(mix, audible) for qui, mix, audible in recus
                          if qui is moteur], [(projet.mix, None)])
        self.assertEqual(self.lecteur.joues, [], "un son fini a été joué")
        tempo = projet.style.tempo()
        self.assertEqual(moteur.frames(),
                         round(clip.bars * 4 * 60.0 / tempo * 44100))
        bloc = self.lecteur.tirer(4096)
        self.assertEqual(bloc.shape, (4096, 2))
        self.assertGreater(self._crete(self.lecteur.tirer(44100)), 0.01)
        self.assertEqual(page._heard[:3], ("clip", piste.uid, clip.key))
        self.assertIn("Espace", self.messages[-1])
        # La tête de lecture suit ce qui est sorti.
        _pump(150)
        pas = self.lecteur.lu / (60.0 / tempo / 4.0)
        self.assertAlmostEqual(page._clip_view._playhead, pas % clip.steps,
                               places=3)
        # Une seconde écoute rejoue le même moteur.
        self._clic(page._stop_button)
        self._clic(page._listen_clip_button)
        self.assertIs(self._en_direct(2), moteur)
        # Une autre écoute — la section — efface la tête de lecture du
        # clip : c'est la grille du morceau qui la porte à présent.
        self.lecteur.tirer(8192)
        _pump(150)
        self.assertIsNotNone(page._clip_view._playhead)
        self._section(page, projet)
        self._en_direct(3)
        self.assertIsNone(page._clip_view._playhead)
        self.assertEqual(page._heard[0], "section")

    def test_arreter_pendant_le_calcul_ne_joue_rien(self):
        page = self._page()
        self._composer(page)
        self._clip_de(page)
        self._clic(page._listen_clip_button)
        self._clic(page._stop_button)
        self.assertTrue(_attendre_les_fils(lambda: True))
        _pump(100)
        self.assertEqual(self.lecteur.sources, [])
        self.assertFalse(page._live_playing())
        # Arrêté, le calcul ne rend rien — et rien ne le commente.
        self.assertNotIn("Rien à écouter ici.", self.messages)

    def test_un_rendu_fini_apres_l_arret_ne_joue_pas(self):
        """Le calcul des pistes va parfois au bout malgré l'arrêt — il
        finissait quand on a cliqué : c'est son numéro d'écoute, dépassé,
        qui l'empêche de jouer."""
        from unittest import mock

        from delugeapp.ui.pages import atelier as page_atelier

        vrai = page_atelier._render_tracks

        def sourd(passage, sd=None, loop_bars=0, cache=None,
                  should_stop=None):
            return vrai(passage, sd, loop_bars, cache)

        page = self._page()
        self._composer(page)
        self._clip_de(page)
        with mock.patch.object(page_atelier, "_render_tracks", sourd):
            self._clic(page._listen_clip_button)
            self._clic(page._stop_button)
            self.assertTrue(_attendre_les_fils(lambda: True))
            _pump(100)
        self.assertEqual(self.lecteur.sources, [])
        self.assertFalse(page._live_playing())
        self.assertIsNone(page._heard)

    def test_couper_et_isoler_ne_relancent_aucun_rendu(self):
        from unittest import mock

        from delugeapp.ui import tasks

        page = self._page()
        projet = self._composer(page)
        self._section(page, projet)
        self._en_direct()
        self.assertGreater(self._crete(self.lecteur.tirer(44100)), 0.01)
        coeur = atelier_core()
        with mock.patch.object(coeur, "raw_tracks",
                               wraps=coeur.raw_tracks) as rendus:
            for piste in projet.tracks:
                self._clic(page._strips[piste.uid].mute_button)
            _pump(400)          # la minuterie de la boucle aurait sonné
            self.assertEqual(rendus.call_count, 0)
            self.assertEqual(tasks.active_count(), 0)
            # Tout est coupé : la boucle tourne en silence.
            self.lecteur.tirer(8192)
            self.assertLess(self._crete(self.lecteur.tirer(8192)), 1e-6)
            self.assertTrue(self.lecteur.is_playing)
            self.assertIsNotNone(page._heard)
            # Une piste rendue à l'écoute s'entend aussitôt.
            self._clic(page._strips[projet.tracks[0].uid].mute_button)
            self.lecteur.tirer(8192)
            self.assertGreater(self._crete(self.lecteur.tirer(44100)), 1e-4)
            # Isoler une piste coupée : elle seule s'entend.
            basse = next(t for t in projet.tracks if t.part == "Basse")
            vrai, recus = page._engine.set_mix, []
            page._engine.set_mix = lambda mix, audible=None, source=None: (
                recus.append(audible), vrai(mix, audible, source))[1]
            self._clic(page._strips[basse.uid].solo_button)
            self.assertEqual(recus, [{basse.uid}])
            self._clic(page._strips[basse.uid].solo_button)
            self.assertEqual(recus[-1], {projet.tracks[0].uid})
            _pump(400)
            self.assertEqual(rendus.call_count, 0)
        self.assertEqual(len(self.lecteur.sources), 1)

    def test_une_piste_coupee_avant_l_ecoute_revient_sans_rendu(self):
        """En direct, tout est rendu — même ce qu'on a fait taire : la
        piste rendue à l'écoute s'entend aussitôt."""
        from unittest import mock

        page = self._page()
        projet = self._composer(page)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        self._clic(page._strips[basse.uid].mute_button)
        self._section(page, projet)
        self._en_direct()
        coeur = atelier_core()
        with mock.patch.object(coeur, "raw_tracks",
                               wraps=coeur.raw_tracks) as rendus:
            # Elle seule, à présent : il faut qu'elle ait été rendue.
            self._clic(page._strips[basse.uid].solo_button)
            self.lecteur.tirer(8192)
            self.assertGreater(self._crete(self.lecteur.tirer(44100)), 1e-4)
            _pump(400)
            self.assertEqual(rendus.call_count, 0)

    def test_la_pompe_suit_la_batterie_du_passage(self):
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        projet = self._composer(page)
        batterie = next(t for t in projet.tracks if t.is_drums)
        vrai, recus = mixer.Engine.set_mix, []

        def espion(moteur, mix, audible=None, source=None):
            # La préparation du moteur fait son mélange d'essai par un
            # autre : seul compte celui de la page.
            if moteur is page._engine:
                recus.append(source)
            return vrai(moteur, mix, audible, source)

        with mock.patch.object(mixer.Engine, "set_mix", espion):
            self._section(page, projet)
            self._en_direct()
            self.assertEqual(recus, [batterie.uid])
            # Un geste d'écoute le redit au moteur.
            self._clic(page._strips[batterie.uid].mute_button)
            self.assertEqual(recus, [batterie.uid] * 2)

    def test_regler_la_console_pendant_l_ecoute_ne_relance_aucun_rendu(self):
        """Mixer se fait en écoutant : un curseur qu'on tire s'entend à la
        tranche de calcul suivante, sans que rien ne soit recalculé."""
        from delugeapp.ui import tasks

        page = self._page()
        projet = self._composer(page)
        self._section(page, projet)
        self._en_direct()
        self._onglet(page, 5)
        self.assertTrue(self.lecteur.is_playing, "changer d'étape a coupé "
                                                 "l'écoute")
        self.lecteur.tirer(8192)
        avant = self._crete(self.lecteur.tirer(44100))
        self.assertGreater(avant, 0.01)
        with self._rendus_de_boucle() as rendus:
            # La marge de la sortie, vingt décibels plus bas.
            _molette(page._output_strip.fader, -40)
            self.assertEqual(projet.mix.master.gain, -32.0)
            self.lecteur.tirer(8192)
            apres = self._crete(self.lecteur.tirer(44100))
            self.assertLess(apres, avant * 0.2)
            self.assertGreater(apres, avant * 0.05)
            # Toutes les tranches tout en bas : le silence.
            for piste in projet.tracks:
                _molette(page._strips[piste.uid].fader, -200)
            self.lecteur.tirer(8192)
            self.assertLess(self._crete(self.lecteur.tirer(8192)), 1e-6)
            # L'une d'elles remise à 0 dB d'un double-clic, puis envoyée à
            # la réverbération par son bouton du volet Tranche.
            basse = next(t for t in projet.tracks if t.part == "Basse")
            self._clic(page._strips[basse.uid].name_label)
            _double_clic(page._strips[basse.uid].fader)
            _molette(page._strip_knobs["reverb"], 10)
            self.assertEqual(projet.mix.strips[basse.uid].reverb, 0.5)
            self.lecteur.tirer(8192)
            self.assertGreater(self._crete(self.lecteur.tirer(44100)), 1e-4)
            _pump(400)          # la minuterie de la boucle aurait sonné
            # Le guide, lui, remesure le mélange après un geste de console :
            # son fil fini, aucune boucle n'a été rendue.
            self.assertTrue(_attendre_les_fils(lambda: True))
            self.assertEqual(rendus, [])
            self.assertEqual(tasks.active_count(), 0)
        self.assertFalse(page._relisten_timer.isActive())
        self.assertEqual(len(self.lecteur.sources), 1)
        self.assertTrue(self.lecteur.is_playing)

    def test_defaire_un_geste_de_console_ne_coupe_pas_l_ecoute(self):
        """Mixer, c'est comparer : [Défaire] et [Refaire] rendent un réglage
        de console sans arrêter la boucle, et sans la recalculer."""
        page = self._page()
        projet = self._composer(page)
        self._section(page, projet)
        self._en_direct()
        self._onglet(page, 5)
        self.lecteur.tirer(8192)
        avant = self._crete(self.lecteur.tirer(44100))
        _molette(page._output_strip.fader, -40)
        self.lecteur.tirer(8192)
        self.assertLess(self._crete(self.lecteur.tirer(44100)), avant * 0.2)
        with self._rendus_de_boucle() as rendus:
            self._clic(page._undo_button)
            self.assertTrue(self.lecteur.is_playing)
            self.assertIsNotNone(page._heard)
            self.assertEqual(page._output_strip.gain_text(), "-12,0 dB")
            self.lecteur.tirer(8192)
            self.assertGreater(self._crete(self.lecteur.tirer(44100)),
                               avant * 0.5)
            self._clic(page._redo_button)
            self.assertTrue(self.lecteur.is_playing)
            self.lecteur.tirer(8192)
            self.assertLess(self._crete(self.lecteur.tirer(44100)),
                            avant * 0.2)
            _pump(400)          # la minuterie de la boucle aurait sonné
            self.assertEqual(rendus, [])
        self.assertEqual(len(self.lecteur.sources), 1)
        # Défaire un autre geste — une piste ajoutée — arrête l'écoute,
        # comme avant : le morceau n'est plus celui qui tourne.
        self._clic(page._add_track_button)
        self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertTrue(self.lecteur.is_playing)
        self._clic(page._undo_button)
        self.assertFalse(self.lecteur.is_playing)
        self.assertIsNone(page._heard)
        # [Refaire] de même : la piste revient, l'écoute relancée s'arrête.
        self._clic(page._listen_song_button)
        self._en_direct(2)
        self._clic(page._redo_button)
        self.assertFalse(self.lecteur.is_playing)

    def test_les_vumetres_suivent_ce_qu_on_entend(self):
        from delugeapp.core import mixer

        page = self._page()
        projet = self._composer(page)
        sortie = page._output_strip
        batterie = next(t for t in projet.tracks if t.is_drums)
        tranche = page._strips[batterie.uid]
        repos = (mixer.FLOOR, mixer.FLOOR)
        self._section(page, projet)
        self._en_direct()
        self._onglet(page, 5)
        self.assertEqual(sortie.meter.levels(), repos)

        def ecouter(vumetres, tours=16):
            """Tire le son par petites tranches, les vumètres suivant, et
            rend la plus haute crête que chacun a montrée — entre deux
            coups, celui d'une batterie est au repos."""
            hauts = [mixer.FLOOR] * len(vumetres)
            for _ in range(tours):
                self.lecteur.tirer(4096)
                _pump(40)
                hauts = [max(haut, vumetre.levels()[0])
                         for haut, vumetre in zip(hauts, vumetres)]
            return hauts

        crete, coups = ecouter([sortie.meter, tranche.meter])
        self.assertGreater(crete, -40.0)
        self.assertLessEqual(crete, 0.0)
        self.assertGreater(coups, -40.0)
        self.assertGreater(sortie.meter.levels()[1], -60.0)
        self.assertNotEqual(sortie.loudness_text(), "— LUFS")
        # Une piste coupée : son vumètre retombe, la sortie vit encore.
        self._clic(tranche.mute_button)
        self.lecteur.tirer(8192)
        coups, crete = ecouter([tranche.meter, sortie.meter])
        self.assertEqual(coups, mixer.FLOOR)
        self.assertGreater(crete, -60.0)
        # Un envoi : le retour de la réverbération se lit, pas celui de
        # l'écho.
        basse = next(t for t in projet.tracks if t.part == "Basse")
        reverb = page._return_strips["reverb"].meter
        echo = page._return_strips["echo"].meter
        self.assertEqual(reverb.levels(), repos)
        _molette(page._strips[basse.uid].send_knob, 10)
        salle, repetitions = ecouter([reverb, echo], 24)
        self.assertGreater(salle, -80.0)
        self.assertEqual(repetitions, mixer.FLOOR)
        # La marge rendue, et douze décibels de plus : le limiteur
        # travaille, et la sortie le dit.
        self.assertEqual(sortie.limiter_text(), "")
        _molette(sortie.fader, 48)
        retenues = set()
        for _ in range(12):
            self.lecteur.tirer(4096)
            _pump(40)
            retenues.add(sortie.limiter_text())
        self.assertTrue(any(texte.startswith("limiteur -")
                            for texte in retenues), retenues)
        # Les vumètres datent de ce qu'on **entend** : la batterie rendue à
        # l'écoute, puis coupée de nouveau — tant que le lecteur n'a pas
        # sorti la coupure, son vumètre montre encore ses coups.
        self._clic(tranche.mute_button)
        (coups,) = ecouter([tranche.meter])
        self.assertGreater(coups, -40.0)
        entendu = self.lecteur.sortis
        self._clic(tranche.mute_button)
        self.lecteur.tirer(8192)
        (coups,) = ecouter([tranche.meter])
        self.assertEqual(coups, mixer.FLOOR)
        tire = self.lecteur.sortis
        retard = []
        for blocs in range(1, 13):
            self.lecteur.sortis = entendu - blocs * 2048
            _pump(40)
            retard.append(tranche.meter.levels()[0])
        self.lecteur.sortis = tire
        self.assertGreater(max(retard), -40.0)
        self.assertTrue(page._meter_timer.isActive())
        # À l'arrêt, tout retombe.
        self._clic(page._stop_button)
        _pump(120)
        for vumetre in (sortie.meter, tranche.meter,
                        page._strips[basse.uid].meter,
                        page._return_strips["reverb"].meter):
            self.assertEqual(vumetre.levels(), repos)
        self.assertEqual(sortie.loudness_text(), "— LUFS")
        self.assertEqual(sortie.limiter_text(), "")
        self.assertFalse(page._meter_timer.isActive())

    def test_le_morceau_entier_se_joue_depuis_la_section_choisie(self):
        from unittest import mock

        from delugeapp.core import render

        page = self._page()
        self._composer(page)
        projet = _morceau_court(page)
        coeur = atelier_core()
        debut = coeur.section_frames(projet, 1)
        fin = coeur.section_frames(projet, 2)
        self._onglet(page, 3)
        # Ailleurs qu'aux étapes Mixer et Masteriser, le bouton n'y est pas.
        self.assertFalse(page._whole_button.isVisibleTo(page))
        self._case(page, 1, -1)
        self.assertEqual(page._section, 1)
        self._onglet(page, 5)
        self.assertTrue(page._whole_button.isVisibleTo(page))
        self._clic(page._whole_button)
        moteur = self._en_direct()
        # Du début de la seconde section, sans boucle.
        self.assertEqual(moteur.position(), debut)
        self.assertEqual(page._heard[0], "song")
        self.assertFalse(page._heard_loop)
        self.assertIn("morceau entier", self.messages[-1])
        # Ses pistes sont celles du morceau entier, lues sur le disque.
        self.assertGreaterEqual(moteur.frames(), fin)
        self.assertTrue(moteur._tracks)
        self.assertTrue(all(isinstance(audio, np.memmap)
                            for audio in moteur._tracks.values()))
        self.assertGreater(self._crete(self.lecteur.tirer(22050)), 1e-3)
        # La tête de lecture court dans la colonne de la section jouée.
        _pump(150)
        section, place = page._matrix.playing()
        self.assertEqual(section, 1)
        self.assertAlmostEqual(place, 22050 / (fin - debut), delta=0.02)
        # Un réglage de console s'entend sans rien recalculer.
        with mock.patch.object(render, "render_parts",
                               wraps=render.render_parts) as rendus:
            fort = self._crete(self.lecteur.tirer(22050))
            _molette(page._output_strip.fader, -40)
            self.lecteur.tirer(4096)
            self.assertLess(self._crete(self.lecteur.tirer(22050)),
                            fort * 0.3)
            _pump(300)
            self.assertEqual(rendus.call_count, 0)
        # Jusqu'au bout : la lecture finit d'elle-même.
        for _ in range(600):
            if self.lecteur.tirer(8192) is None:
                break
        self.assertFalse(self.lecteur.is_playing)
        _pump(150)
        self.assertIsNone(page._heard)
        self.assertIsNone(page._matrix.playing())
        # Redemandé depuis la première section, à l'étape Masteriser : rien
        # n'est recalculé, et la tête de lecture passe d'une section à
        # l'autre.
        self._onglet(page, 3)
        self._case(page, 0, -1)
        self._onglet(page, 6)
        self.assertTrue(page._whole_button.isVisibleTo(page))
        with mock.patch.object(render, "render_parts",
                               wraps=render.render_parts) as rendus:
            self._clic(page._whole_button)
            moteur = self._en_direct(2)
            self.assertEqual(rendus.call_count, 0)
        self.assertEqual(moteur.position(), 0)
        self.lecteur.tirer(4096)
        _pump(150)
        self.assertEqual(page._matrix.playing()[0], 0)
        self.lecteur.tirer(debut)
        _pump(150)
        self.assertEqual(page._matrix.playing()[0], 1)
        # En écoute, le niveau court du morceau se lit à côté de sa mesure.
        self.assertIsNotNone(page._loudness.live())
        self._clic(page._stop_button)
        _pump(100)
        self.assertIsNone(page._loudness.live())
        self.assertFalse(self.lecteur.is_playing)

    def test_le_morceau_entier_ne_part_pas_sans_rien_a_jouer(self):
        page = self._page()
        self._composer(page)
        projet = _morceau_court(page)
        self._onglet(page, 5)
        for _ in list(projet.tracks):
            self._clic(page._remove_track_button)
        self._clic(page._whole_button)
        self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertEqual(self.lecteur.sources, [])
        self.assertIn("Rien ne sonne", self.messages[-1])

    def test_arreter_pendant_le_calcul_du_morceau_entier(self):
        page = self._page()
        self._composer(page)
        _morceau_court(page)
        self._onglet(page, 5)
        self._clic(page._whole_button)
        self._clic(page._stop_button)
        self.assertTrue(_attendre_les_fils(lambda: True))
        _pump(100)
        self.assertEqual(self.lecteur.sources, [])
        self.assertIsNone(page._heard)

    def test_les_vumetres_s_arretent_quand_l_application_se_ferme(self):
        """La minuterie ne tire pas sur un contexte fermé."""
        page = self._page()
        projet = self._composer(page)
        self._section(page, projet)
        self._en_direct()
        self.assertTrue(page._meter_timer.isActive())
        self.ctx.closed = True
        try:
            _pump(120)
            self.assertFalse(page._meter_timer.isActive())
        finally:
            self.ctx.closed = False

    def test_tout_coupe_un_geste_ne_coupe_pas_la_boucle(self):
        """Tout couper laisse la boucle tourner en silence ; retoucher le
        morceau à ce moment ne l'arrête pas davantage."""
        page = self._page()
        projet = self._composer(page)
        self._section(page, projet)
        self._en_direct()
        from unittest import mock

        for piste in projet.tracks:
            self._clic(page._strips[piste.uid].mute_button)
        self._onglet(page, 1)
        with mock.patch.object(page, "_play_tracks",
                               wraps=page._play_tracks) as charges:
            page._volume.setValue(page._volume.value() - 3)
            self.assertTrue(page._relisten_timer.isActive())
            # Les pistes sont refaites et rechargées : rendue à l'écoute,
            # la piste retouchée jouera son nouveau son.
            self.assertTrue(_attendre_les_fils(
                lambda: charges.call_count == 1),
                "la boucle coupée n'a pas suivi le geste")
        self.assertTrue(self.lecteur.is_playing)
        self.assertEqual(len(self.lecteur.sources), 1)
        self.assertIsNotNone(page._heard)
        self.assertNotIn("muettes", self.messages[-1])
        self.lecteur.tirer(8192)
        self.assertLess(self._crete(self.lecteur.tirer(8192)), 1e-6)
        self._clic(page._strips[projet.tracks[0].uid].mute_button)
        self.lecteur.tirer(8192)
        self.assertGreater(self._crete(self.lecteur.tirer(44100)), 1e-4)

    def test_tout_coupe_reecouter_dit_pourquoi_rien_ne_sonne(self):
        """La boucle tourne en silence, tout coupé : la redemander ne la
        relance pas — la page dit pourquoi l'on n'entend rien."""
        page = self._page()
        projet = self._composer(page)
        self._section(page, projet)
        self._en_direct()
        for piste in projet.tracks:
            self._clic(page._strips[piste.uid].mute_button)
        self._clic(page._listen_section_button)
        self.assertTrue(_attendre_les_fils(lambda: True))
        _pump(100)
        self.assertIn("muettes", self.messages[-1])
        self.assertEqual(len(self.lecteur.sources), 1)
        self.assertTrue(self.lecteur.is_playing)

    def test_une_section_videe_pendant_la_boucle_s_arrete(self):
        """Plus rien à faire tourner : la boucle s'arrête et le dit, au lieu
        de jouer sans fin ce qui n'est plus dans le morceau."""
        page = self._page()
        projet = self._composer(page)
        self._section(page, projet)
        self._en_direct()
        for _ in list(projet.tracks):
            self._clic(page._remove_track_button)
        self.assertEqual(projet.tracks, [])
        self.assertTrue(_attendre_les_fils(
            lambda: not self.lecteur.is_playing),
            "la boucle tourne encore sur des pistes retirées")
        self.assertIn("aucun clip", self.messages[-1])
        self.assertIsNone(page._heard)
        self.assertFalse(page._live_playing())

    def test_dessiner_pendant_la_boucle_remplace_la_piste(self):
        from unittest import mock

        from PyQt6.QtTest import QTest

        page = self._page()
        self._composer(page)
        _piste, clip = self._clip_de(page, "Batterie")
        self._clic(page._listen_clip_button)
        moteur = self._en_direct()
        trames = moteur.frames()
        for _ in range(10):
            self.lecteur.tirer(2048)
        place = moteur.position()
        self.assertEqual(place, 20480 % trames)
        avant = self.lecteur.tirer(trames)          # un tour, de cette place
        self.assertEqual(moteur.position(), place)
        vue = page._clip_view
        libre = next(s for s in range(clip.steps)
                     if s not in {rhythm.cell(c) for c in
                                  clip.pattern.tracks.get("Kick", [])})
        with mock.patch.object(page, "_play_tracks",
                               wraps=page._play_tracks) as charges:
            QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier,
                             vue.cell_center("Kick", libre).toPoint())
            _APP.processEvents()
            self.assertTrue(_attendre_les_fils(
                lambda: charges.call_count == 1),
                "la boucle n'a pas été rafraîchie")
        # Ni relance ni retour au début : la boucle garde sa mesure.
        self.assertEqual(len(self.lecteur.sources), 1)
        self.assertEqual(moteur.position(), place)
        self.assertTrue(self.lecteur.is_playing)
        apres = self.lecteur.tirer(trames)
        self.assertFalse(np.allclose(apres, avant, atol=1e-4),
                         "le coup dessiné ne s'entend pas")

    def test_une_boucle_d_une_autre_longueur_repart(self):
        page = self._page()
        self._composer(page)
        _piste, clip = self._clip_de(page, "Basse")
        self._clic(page._listen_clip_button)
        moteur = self._en_direct()
        trames = moteur.frames()
        self.lecteur.tirer(8192)
        self._clic(page._double_clip_button)
        self.assertIs(self._en_direct(2), moteur)
        self.assertEqual(clip.bars, 8)
        self.assertAlmostEqual(moteur.frames(), 2 * trames, delta=1)
        self.assertEqual(moteur.position(), 0)
        self.assertEqual(self.lecteur.sortis, 0)

    def test_arreter_arrete_la_source(self):
        page = self._page()
        self._composer(page)
        self._clip_de(page)
        self._clic(page._listen_clip_button)
        self._en_direct()
        self.assertTrue(page._live_playing())
        arrets = self.lecteur.arrets
        self._clic(page._stop_button)
        self.assertFalse(self.lecteur.is_playing)
        self.assertEqual(self.lecteur.arrets, arrets + 1)
        self.assertIsNone(page._heard)
        self.assertIsNone(page._clip_view._playhead)
        self.assertFalse(page._live_playing())

    def test_sans_boucle_l_ecoute_finit_d_elle_meme(self):
        page = self._page()
        projet = self._composer(page)
        _piste, clip = self._clip_de(page)
        self._clic(page._loop_button)
        self._clic(page._listen_clip_button)
        moteur = self._en_direct()
        mesure = round(clip.bars * 4 * 60.0 / projet.style.tempo() * 44100)
        self.assertGreater(moteur.frames(), mesure,
                           "la queue du son a été coupée")
        total = 0
        for _ in range(4000):
            bloc = self.lecteur.tirer(4096)
            if bloc is None:
                break
            total += bloc.shape[0]
        self.assertFalse(self.lecteur.is_playing, "la lecture ne finit pas")
        self.assertGreaterEqual(total, moteur.frames())
        _pump(150)
        self.assertIsNone(page._heard)
        self.assertFalse(page._live_playing(),
                         "la page croit que le moteur joue encore")

    def test_le_clip_ecoute_sonne_meme_si_sa_piste_est_coupee(self):
        page = self._page()
        projet = self._composer(page)
        piste, _clip = self._clip_de(page)
        from unittest import mock

        from delugeapp.core import mixer

        for autre in projet.tracks:
            self._clic(page._strips[autre.uid].mute_button)
        self._clic(page._context_button)
        vrai, recus = mixer.Engine.set_mix, []

        def espion(moteur, mix, audible=None, source=None):
            if moteur is page._engine:
                recus.append(audible)
            return vrai(moteur, mix, audible, source)

        with mock.patch.object(mixer.Engine, "set_mix", espion):
            self._clic(page._listen_clip_button)
            self._en_direct()
        # Dès le chargement : lui seul, les autres pistes restent coupées.
        self.assertEqual(recus, [{piste.uid}])
        self.lecteur.tirer(8192)
        self.assertGreater(self._crete(self.lecteur.tirer(44100)), 1e-4)
        # Seul, aussi.
        self._clic(page._stop_button)
        self._clic(page._context_button)
        self._clic(page._listen_clip_button)
        self._en_direct(2)
        self.lecteur.tirer(8192)
        self.assertGreater(self._crete(self.lecteur.tirer(44100)), 1e-4)
        self.assertEqual(page._heard[1], piste.uid)

    def test_une_section_toute_coupee_ne_part_pas(self):
        page = self._page()
        projet = self._composer(page)
        for piste in projet.tracks:
            self._clic(page._strips[piste.uid].mute_button)
        self._section(page, projet)
        self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertEqual(self.lecteur.sources, [])
        self.assertIn("muettes", self.messages[-1])

    def test_une_sortie_qui_ne_sait_pas_le_passage_se_calcule(self):
        """PortAudio refuse, ou la sortie joue un fichier entier : le même
        son, calculé avant d'être joué."""
        from delugeapp.core import mixdsp

        page = self._page()
        self._composer(page)
        self._clip_de(page)
        self._clic(page._listen_clip_button)
        moteur = self._en_direct()
        trames = moteur.frames()
        retard = mixdsp.Limiter.LOOKAHEAD
        direct = np.concatenate([self.lecteur.tirer(4096) for _ in range(
            (retard + 2 * trames) // 4096 + 1)])[
                retard + trames:retard + 2 * trames]
        self._clic(page._stop_button)
        self.lecteur.refuse = True
        self._clic(page._listen_clip_button)
        calcule, boucle = self._joue()
        self.assertTrue(boucle)
        self.assertEqual(len(self.lecteur.sources), 1)
        self.assertEqual(calcule.shape, direct.shape)
        self.assertLess(float(np.max(np.abs(calcule - direct))), 1e-6)
        self.assertFalse(page._live_playing())
        # On ne le lui redemande pas : l'écoute suivante se calcule
        # d'emblée, sans passer par les pistes brutes seules.
        self.assertFalse(page._can_live())
        self.lecteur.refuse = False
        self._clic(page._stop_button)
        self._clic(page._listen_clip_button)
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.joues) == 2))
        self.assertEqual(len(self.lecteur.sources), 1)

    def test_le_morceau_entier_refuse_par_la_sortie_part_de_la_section(self):
        """La sortie refuse la source au moment de jouer le morceau entier :
        il se calcule — depuis la section choisie, pas depuis le début."""
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        self._composer(page)
        projet = _morceau_court(page)
        debut = atelier_core().section_frames(projet, 1)
        self._onglet(page, 3)
        self._case(page, 1, -1)
        self._onglet(page, 5)
        self.lecteur.refuse = True
        with mock.patch.object(mixer, "bounce", wraps=mixer.bounce) as mixes:
            self._clic(page._whole_button)
            audio, boucle = self._joue()
        self.assertFalse(boucle)
        self.assertEqual(self.lecteur.sources, [])
        # Le mixage n'a reçu que la suite des pistes, à sa longueur.
        (appel,) = mixes.call_args_list
        entier = max(a.shape[0] for a in page._engine._tracks.values())
        self.assertEqual(max(a.shape[0] for a in appel.args[0].values()),
                         entier - debut)
        self.assertEqual(appel.kwargs["frames"], entier - debut)
        # L'espion lâche les pistes qu'il a vues passer : la page doit
        # pouvoir rendre leurs fichiers.
        del appel
        mixes.reset_mock()
        self.assertGreater(float(np.abs(audio[:22050]).max()), 1e-3)
        # La tête de lecture part de la section choisie.
        self.assertEqual(page._heard[0], "song")
        self.lecteur.lu = 0.2
        _pump(150)
        self.assertEqual(page._matrix.playing()[0], 1)

    def test_le_repli_respecte_les_pistes_coupees(self):
        page = self._page()
        projet = self._composer(page)
        batterie = next(t for t in projet.tracks if t.is_drums)
        self._clic(page._strips[batterie.uid].mute_button)
        self.lecteur.refuse = True
        self._section(page, projet)
        sans, _boucle = self._joue()
        self.assertEqual(self.lecteur.sources, [])
        self._clic(page._stop_button)
        self._clic(page._strips[batterie.uid].mute_button)
        self._clic(page._listen_section_button)
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.joues) == 2))
        avec = self.lecteur.joues[-1][0]
        self.assertEqual(sans.shape, avec.shape)
        self.assertFalse(np.allclose(sans, avec, atol=1e-4),
                         "la batterie coupée s'entend au repli")

    def test_sans_numba_le_passage_se_calcule(self):
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        self._composer(page)
        self._clip_de(page)
        with mock.patch.object(mixer, "live", return_value=False):
            self.assertFalse(page._can_live())
            self._clic(page._listen_clip_button)
            self._joue()
        self.assertEqual(self.lecteur.sources, [])
        self.assertEqual(len(self.lecteur.joues), 1)


class TestLaBoucleSuitCeQuOnChange(EcouteCase):
    """Ce qu'on dessine, coupe ou dose pendant qu'une boucle tourne s'entend
    sans la relancer : le rendu est refait, et prend la place de l'ancien à
    la même mesure."""

    def _remplace(self, nombre=1):
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.remplaces) >= nombre),
            "la boucle n'a pas été rafraîchie")
        return self.lecteur.remplaces[-1]

    def test_un_coup_dessine_s_entend_sans_relancer_la_boucle(self):
        from PyQt6.QtTest import QTest

        page = self._page()
        self._composer(page)
        _piste, clip = self._clip_de(page, "Batterie")
        self._clic(page._listen_clip_button)
        avant, boucle = self._joue()
        self.assertTrue(boucle)
        self.assertIn("Espace", self.messages[-1])
        vue = page._clip_view
        libre = next(s for s in range(clip.steps)
                     if s not in {rhythm.cell(c) for c in
                                  clip.pattern.tracks.get("Kick", [])})
        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         vue.cell_center("Kick", libre).toPoint())
        _APP.processEvents()
        apres = self._remplace()
        self.assertEqual(apres.shape, avant.shape)
        self.assertFalse(np.allclose(apres, avant, atol=1e-4),
                         "le coup dessiné ne s'entend pas")
        # La boucle n'a pas été relancée, et la tête de lecture continue.
        self.assertEqual(len(self.lecteur.joues), 1)
        self.assertTrue(self.lecteur.is_playing)
        self.assertEqual(page._heard[:3], ("clip", page._track().uid,
                                           clip.key))

    def test_plusieurs_gestes_rapproches_ne_font_qu_un_rendu(self):
        """Trois notes posées coup sur coup — ou un curseur qu'on tire — ne
        lancent qu'un calcul, un instant après le dernier geste."""
        from unittest import mock

        page = self._page()
        self._composer(page)
        _piste, clip = self._clip_de(page, "Basse")
        self._clic(page._listen_clip_button)
        self._joue()
        notes = clip.note_count
        with mock.patch.object(page, "_listen_clip_of",
                               wraps=page._listen_clip_of) as rendus:
            for pas in (1, 5, 9):
                page._note_toggled(70, pas)
            self.assertEqual(rendus.call_count, 0, "rendu avant la pause")
            self._remplace()
            self.assertEqual(rendus.call_count, 1)
        self.assertEqual(clip.note_count, notes + 3)

    def test_couper_une_piste_pendant_la_section(self):
        from delugeapp.core import atelier

        page = self._page()
        projet = self._composer(page)
        rang = atelier.fullest_section(projet)
        self._onglet(page, 3)
        self._case(page, rang, -1)
        self._clic(page._listen_section_button)
        avant, _boucle = self._joue()
        page._toggle_mute(projet.tracks[0].uid)
        apres = self._remplace()
        self.assertEqual(apres.shape, avant.shape)
        self.assertFalse(np.allclose(apres, avant, atol=1e-4))
        self.assertEqual(len(self.lecteur.joues), 1)
        self.assertEqual(page._heard[:2], ("section", rang))

    def test_le_volume_se_dose_pendant_la_boucle(self):
        page = self._page()
        self._composer(page)
        self._clip_de(page, "Basse")
        self._clic(page._listen_clip_button)
        avant, _boucle = self._joue()
        self._onglet(page, 1)
        page._volume.setValue(8)
        apres = self._remplace()
        self.assertLess(float(np.abs(apres).max()),
                        float(np.abs(avant).max()) * 0.6)
        self.assertEqual(len(self.lecteur.joues), 1)

    def test_sans_direct_le_morceau_entier_se_calcule(self):
        """Une sortie qui ne joue que des sons finis : le morceau est mixé
        d'avance, depuis la section choisie, et joué une fois."""
        from unittest import mock

        from delugeapp.core import mixer

        espion = mock.patch.object(mixer, "bounce", wraps=mixer.bounce)
        mixes = espion.start()
        self.addCleanup(espion.stop)
        page = self._page()
        self._composer(page)
        projet = _morceau_court(page)
        coeur = atelier_core()
        debut = coeur.section_frames(projet, 1)
        fin = coeur.section_frames(projet, 2)
        self._onglet(page, 3)
        self._case(page, 1, -1)
        self._onglet(page, 5)
        self._clic(page._whole_button)
        audio, boucle = self._joue()
        self.assertFalse(boucle)
        self.assertGreaterEqual(audio.shape[0], fin - debut)
        self.assertLess(audio.shape[0], fin - debut + 12 * 44100)
        self.assertGreater(float(np.abs(audio[:22050]).max()), 1e-3)
        self.assertEqual(page._heard[0], "song")
        # La tête de lecture part de la section choisie, pas du début.
        self.lecteur.lu = 0.2
        _pump(150)
        self.assertEqual(page._matrix.playing()[0], 1)
        # Depuis la première section : tout le morceau.
        self._onglet(page, 3)
        self._case(page, 0, -1)
        self._onglet(page, 5)
        self._clic(page._whole_button)
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.joues) == 2))
        entier = self.lecteur.joues[-1][0]
        self.assertGreaterEqual(entier.shape[0], fin)
        self.lecteur.lu = 0.2
        _pump(150)
        self.assertEqual(page._matrix.playing()[0], 0)
        # Depuis la seconde section, le mixage n'avait reçu que la suite des
        # pistes : il y manquait exactement la première.
        longueurs = [max(a.shape[0] for a in appel.args[0].values())
                     for appel in mixes.call_args_list]
        self.assertEqual(len(longueurs), 2)
        self.assertEqual(longueurs[1] - longueurs[0], debut)
        # L'espion lâche les pistes qu'il a vues passer : la page doit
        # pouvoir rendre leurs fichiers.
        mixes.reset_mock()

    def test_un_geste_de_console_refait_la_boucle(self):
        """Sans écoute en direct — une sortie qui ne joue que des sons
        finis —, un curseur de la console refait le rendu de la boucle, qui
        garde sa mesure."""
        page = self._page()
        projet = self._composer(page)
        self._clip_de(page, "Basse")
        self._clic(page._listen_clip_button)
        avant, _boucle = self._joue()
        self._onglet(page, 5)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        _molette(page._strips[basse.uid].fader, -24)
        self.assertEqual(projet.mix.strips[basse.uid].gain, -12.0)
        apres = self._remplace()
        self.assertEqual(apres.shape, avant.shape)
        self.assertLess(float(np.abs(apres).max()),
                        float(np.abs(avant).max()) * 0.5)
        self.assertEqual(len(self.lecteur.joues), 1)
        # [Défaire] refait la boucle au niveau d'avant, sans l'arrêter.
        arrets = self.lecteur.arrets
        self._clic(page._undo_button)
        rendue = self._remplace(2)
        self.assertTrue(np.allclose(rendue, avant, atol=1e-6))
        self.assertTrue(self.lecteur.is_playing)
        self.assertEqual(len(self.lecteur.joues), 1)
        self.assertEqual(self.lecteur.arrets, arrets)

    def test_doubler_le_clip_relance_la_boucle_a_sa_nouvelle_longueur(self):
        page = self._page()
        self._composer(page)
        _piste, clip = self._clip_de(page, "Basse")
        self._clic(page._listen_clip_button)
        avant, _boucle = self._joue()
        self._clic(page._double_clip_button)
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.joues) == 2))
        apres, _frequence, boucle = self.lecteur.joues[-1]
        self.assertTrue(boucle)
        self.assertEqual(clip.bars, 8)
        self.assertAlmostEqual(apres.shape[0], 2 * avant.shape[0], delta=1)
        self.assertEqual(self.lecteur.remplaces, [])

    def test_tout_couper_arrete_la_boucle(self):
        from delugeapp.core import atelier

        page = self._page()
        projet = self._composer(page)
        rang = atelier.fullest_section(projet)
        self._onglet(page, 3)
        self._case(page, rang, -1)
        self._clic(page._listen_section_button)
        self._joue()
        for piste in projet.tracks:
            page._toggle_mute(piste.uid)
        self.assertTrue(_attendre_les_fils(
            lambda: not self.lecteur.is_playing))
        self.assertIn("muettes", self.messages[-1])
        self.assertIsNone(page._matrix.playing())

    def test_eteindre_la_boucle_pendant_qu_elle_tourne_l_arrete(self):
        page = self._page()
        self._composer(page)
        self._clip_de(page)
        self._clic(page._listen_clip_button)
        self._joue()
        self._clic(page._loop_button)
        self.assertFalse(self.lecteur.is_playing)
        self.assertIsNone(page._heard)

    def test_la_boucle_n_a_qu_un_reglage_sous_ses_trois_boutons(self):
        """Dans la barre du morceau, au volet Notes, à l'étape Structurer."""
        page = self._page()
        self._composer(page)
        boutons = (page._loop_song_button, page._loop_button,
                   page._loop_section_button)
        self.assertEqual([b.isChecked() for b in boutons], [True] * 3)
        self._clic(page._loop_song_button)
        self.assertEqual([b.isChecked() for b in boutons], [False] * 3)
        self.assertFalse(page._loop_on)
        self.assertIn("une fois", self.messages[-1])
        self._clic(page._loop_section_button)
        self.assertEqual([b.isChecked() for b in boutons], [True] * 3)
        self._clic(page._loop_button)
        self.assertEqual([b.isChecked() for b in boutons], [False] * 3)

    def test_la_barre_du_morceau_fait_ecouter_la_section_choisie(self):
        page = self._page()
        projet = self._composer(page)
        colonne = next(i for i, s in enumerate(projet.sections) if i > 0
                       and any(s.cells.values()))
        self._onglet(page, 3)
        self._case(page, colonne, -1)
        self._onglet(page, 5)
        self._clic(page._listen_song_button)
        self._joue()
        self.assertEqual(page._heard[:2], ("section", colonne))
        self.assertIn(projet.sections[colonne].name, self.messages[-1])
        # Le carré de la barre l'arrête.
        self._clic(page._stop_button)
        self.assertFalse(self.lecteur.is_playing)

    def test_quitter_l_atelier_arrete_sa_boucle(self):
        page = self._page()
        self._composer(page)
        self._clip_de(page)
        self._clic(page._listen_clip_button)
        self._joue()
        page.hide()
        _APP.processEvents()
        self.assertFalse(self.lecteur.is_playing)

    def test_une_ecoute_unique_n_est_pas_refaite(self):
        """Sans boucle, un geste ne relance rien : on réécoute quand on veut."""
        page = self._page()
        self._composer(page)
        _piste, clip = self._clip_de(page, "Basse")
        self._clic(page._loop_button)
        self._clic(page._listen_clip_button)
        self._joue()
        page._note_toggled(70, 3)
        _pump(400)
        self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertEqual((len(self.lecteur.joues), self.lecteur.remplaces),
                         (1, []))

    def test_une_section_deplacee_arrete_sa_boucle(self):
        from delugeapp.core import atelier

        page = self._page()
        projet = self._composer(page)
        rang = atelier.fullest_section(projet)
        self._onglet(page, 3)
        self._case(page, rang, -1)
        self._clic(page._listen_section_button)
        self._joue()
        self._clic(page._right_button if rang < len(projet.sections) - 1
                   else page._left_button)
        self.assertFalse(self.lecteur.is_playing)


class TestLeGuideDansLAtelier(EcouteCase):
    """Le guide lit le morceau ouvert, fait entendre ses corrections sur une
    copie, les garde d'un geste que [Défaire] rend, apprend ce qui est
    voulu, et montre dans le rouleau ce qu'il désigne — tout en cliquant
    dans son panneau."""

    def _ouvrir(self, page, projet, vue=2, largeur=1320):
        """Pose un projet d'essai dans l'atelier, comme le ferait l'ouverture
        d'un morceau — dans une fenêtre large, guide ouvert."""
        page.resize(largeur, 780)
        _APP.processEvents()
        page._set_project(projet)
        page.show_step(vue)
        _APP.processEvents()
        self.assertFalse(page._guide.is_collapsed())
        return page._guide

    def _constat(self, page, verdict):
        return next(f for f in page._bilan.findings if f.verdict == verdict)

    @staticmethod
    def _notes(projet):
        return [(t.part, c.key, sorted((e.start, e.length, e.note)
                                       for e in c.events))
                for t in projet.tracks for c in t.clips]

    def test_sans_morceau_le_guide_attend(self):
        page = self._page()
        self.assertIsNone(page._bilan)
        self.assertIn("attend", page._guide.status_text())
        self.assertEqual(page._guide.cards(), [])
        self.assertEqual(page._ribbon.buttons[0].status(), "à commencer")
        self.assertFalse(page._ribbon.buttons[0].is_done())
        self.assertFalse(page._next_button.isEnabled())

    def test_le_guide_montre_d_abord_ce_qui_regarde_l_etape(self):
        page = self._page()
        panneau = self._ouvrir(page, aides_guide.basse_contre_arpege())

        def premiere():
            cartes = panneau.cards() + panneau.advice_cards()
            return min(cartes,
                       key=lambda c: c.mapTo(panneau, QPoint(0, 0)).y())

        # À l'étape Développer, ce qui accroche dans les notes.
        self.assertIn(premiere(), panneau.cards())
        # À l'étape Structurer, ce qu'elle propose : la structure.
        self._onglet(page, 3)
        _APP.processEvents()
        self.assertIn(premiere(), panneau.advice_cards())

    def test_le_guide_se_refait_sans_ouvrir_de_fenetre(self):
        """Cf. ``_fenetres_montrees`` : la page garde la main, et Ctrl+Z."""
        page = self._page()
        self._ouvrir(page, aides_guide.figure_transposee())
        fenetre = [page.window()]
        for montage in (aides_guide.basse_contre_arpege,
                        aides_guide.gamme_d_usine,
                        aides_guide.figure_transposee):
            self.assertEqual(_fenetres_montrees(
                lambda m=montage: page._set_project(m()), fenetre), [],
                montage.__name__)
            for vue in (3, 5, 2):
                self.assertEqual(_fenetres_montrees(
                    lambda v=vue: self._onglet(page, v), fenetre), [],
                    "%s, vue %d" % (montage.__name__, vue))

    def test_le_guide_lit_le_morceau_des_qu_il_est_la(self):
        from delugeapp.core import guide

        page = self._page()
        panneau = self._ouvrir(page, aides_guide.basse_contre_arpege())
        self.assertIsNotNone(page._bilan)
        constat = self._constat(page, guide.LISTEN)
        self.assertEqual([c.ident for c in panneau.cards()],
                         [f.ident for f in page._bilan.findings])
        self.assertEqual(panneau.card(constat.ident).title_label.text(),
                         "Sib contre Si")
        self.assertEqual(panneau.facts(),
                         ["ton La mineur", "72 BPM", "jeu calé", "3 pistes"])
        # Le ruban dit où en est chaque étape.
        etapes = page._ribbon.buttons
        self.assertTrue(etapes[0].is_done())
        self.assertEqual(etapes[1].status(), "1 point à voir")
        self.assertFalse(etapes[1].is_done())
        self.assertEqual(etapes[2].status(), "une seule section")
        # Le rouleau dore la tonique du ton entendu, pas celle de la gamme
        # d'usine que le morceau déclare.
        self.assertEqual(page._clip_view.key(), (9, "mineur"))
        self.assertIn("Structurer", panneau.next_label.text())

    def test_un_morceau_compose_a_son_guide_aussi(self):
        page = self._page()
        self._composer(page)
        self.assertIsNotNone(page._bilan)
        self.assertNotIn("attend", page._guide.status_text())
        etapes = page._ribbon.buttons
        self.assertTrue(etapes[0].is_done())
        self.assertTrue(etapes[2].is_done(), "un morceau composé a ses "
                                             "sections")
        self.assertIn("sections", etapes[2].status())
        self.assertEqual(page._clip_view.key(),
                         (page._project.style.root % 12,
                          page._project.style.scale))

    def test_un_geste_refait_le_bilan_un_instant_apres(self):
        """Le guide ne recalcule pas à chaque clic : un instant après le
        dernier geste, une fois."""
        from unittest import mock

        from delugeapp.core import guide

        page = self._page()
        self._ouvrir(page, aides_guide.basse_contre_arpege())
        self._piste(page, "Basse")
        self.assertFalse(any(f.kind == "registre"
                             for f in page._bilan.findings))
        with mock.patch.object(guide, "analyse",
                               wraps=guide.analyse) as analyse:
            self._clic(page._octave_up_button)
            self._clic(page._octave_up_button)
            self.assertTrue(page._guide_timer.isActive())
            self.assertEqual(analyse.call_count, 0,
                             "le bilan n'attend pas la fin des gestes")
            _pump(page._guide_timer.interval() + 150)
            self.assertEqual(analyse.call_count, 1)
        self.assertFalse(page._guide_timer.isActive())
        # Deux octaves plus haut, la basse n'est plus dans le grave : le
        # guide le relève.
        self.assertTrue(any(f.kind == "registre"
                            for f in page._bilan.findings),
                        [f.kind for f in page._bilan.findings])
        self.assertTrue(any(c.finding.kind == "registre"
                            for c in page._guide.cards()))

    def test_ecouter_une_correction_ne_change_pas_le_projet(self):
        from delugeapp.core import guide

        page = self._page()
        projet = aides_guide.basse_contre_arpege()
        # Une section de huit mesures : le passage du constat n'en est que
        # deux.
        projet.sections[0].bars = 8
        panneau = self._ouvrir(page, projet)
        constat = self._constat(page, guide.LISTEN)
        carte = panneau.card(constat.ident)
        avant = self._notes(projet)
        gestes = len(page._undo_stack)

        self._clic(carte.listen_buttons[""])
        tel_quel, _boucle = self._joue()
        self.assertIn("Tel quel", self.messages[-1])
        self.assertIn("mesures 1 à 2", self.messages[-1])
        del self.lecteur.joues[:]
        self._clic(carte.listen_buttons["ton"])
        corrige, _boucle = self._joue()
        self.assertIn("Jouer Si", self.messages[-1])
        self.assertIn("rien n'est changé", self.messages[-1])

        self.assertEqual(tel_quel.shape, corrige.shape)
        self.assertFalse(np.array_equal(tel_quel, corrige),
                         "la correction ne s'entend pas")
        self.assertEqual(self._notes(projet), avant, "le projet a bougé")
        self.assertIs(page._project, projet)
        self.assertEqual(len(page._undo_stack), gestes)
        self.assertEqual(int(projet.edits), 0)
        # Le passage écouté est celui du constat : deux mesures, pas huit.
        tempo = projet.style.tempo()
        self.assertLessEqual(len(tel_quel) / 44100.0,
                             2 * 4 * 60.0 / tempo + 3.0)

    def test_le_passage_ecoute_commence_ou_le_constat_le_dit(self):
        from unittest import mock

        from delugeapp.core import atelier, guide

        page = self._page()
        projet = aides_guide.basse_contre_arpege()
        projet.sections[0].bars = 8
        panneau = self._ouvrir(page, projet)
        constat = self._constat(page, guide.LISTEN)
        carte = panneau.card(constat.ident)
        with mock.patch.object(guide, "listen_span",
                               return_value=(0, 3, 2)), \
                mock.patch.object(atelier, "section_parts",
                                  wraps=atelier.section_parts) as parties:
            self._clic(carte.listen_buttons["ton"])
        self._joue()
        self.assertIn("mesures 4 à 5", self.messages[-1])
        appel = parties.call_args
        self.assertEqual((appel.kwargs["first"], appel.kwargs["max_bars"]),
                         (3, 2))
        # Les notes entendues sont celles de la copie corrigée.
        self.assertIsNot(appel.args[0], projet)

    def test_garder_une_correction_change_le_projet_et_defaire_le_rend(self):
        from delugeapp.core import guide

        page = self._page()
        projet = aides_guide.basse_contre_arpege()
        panneau = self._ouvrir(page, projet)
        constat = self._constat(page, guide.LISTEN)
        avant = self._notes(projet)
        self._clic(panneau.card(constat.ident).keep_button)
        self.assertNotEqual(self._notes(page._project), avant)
        self.assertIsNone(panneau.card(constat.ident),
                          "le constat corrigé est encore là")
        self.assertFalse(any(f.ident == constat.ident
                             for f in page._bilan.findings))
        self.assertIn("Jouer Si", self.messages[-1])
        self.assertIn("correction du guide", page._undo_button.toolTip())
        # Un geste comme un autre : [Défaire] le rend, et le constat avec.
        self._clic(page._undo_button)
        self.assertEqual(self._notes(page._project), avant)
        self.assertIsNotNone(page._guide.card(constat.ident))
        self._clic(page._redo_button)
        self.assertNotEqual(self._notes(page._project), avant)

    def test_c_est_voulu_retire_la_carte_et_l_ecrit_en_memoire(self):
        import json

        from delugeapp.core import guide
        from delugeapp.ui.pages.atelier import guide_path

        page = self._page()
        projet = aides_guide.basse_contre_arpege()
        panneau = self._ouvrir(page, projet)
        constat = self._constat(page, guide.LISTEN)
        self.assertFalse(guide_path().exists())
        self._clic(panneau.card(constat.ident).meant_button)
        self.assertIsNone(panneau.card(constat.ident))
        self.assertIn(constat.ident, page._project.guide_ok)
        self.assertIn("voulu", self.messages[-1])
        # La mémoire du guide est dans le dossier de configuration — celui
        # du test, pas celui de l'utilisateur.
        self.assertEqual(guide_path().parent,
                         Path(self._config_mod.CONFIG_DIR))
        memoire = json.loads(guide_path().read_text(encoding="utf-8"))
        self.assertEqual(memoire["voulus"], {constat.kind: 1})
        # Il ne revient pas au bilan suivant.
        self._piste(page, "Basse")
        self._clic(page._copy_clip_button)
        _pump(page._guide_timer.interval() + 150)
        self.assertIsNone(page._guide.card(constat.ident))
        self.assertFalse(any(f.ident == constat.ident
                             for f in page._bilan.findings))

    def test_choisir_un_constat_le_montre_dans_le_rouleau(self):
        from delugeapp.core import guide

        page = self._page()
        projet = aides_guide.basse_contre_arpege()
        panneau = self._ouvrir(page, projet, vue=3)
        constat = self._constat(page, guide.LISTEN)
        self.assertEqual(page._clip_view.marks(), ([], ""))
        self._clic_carte(panneau.card(constat.ident))
        # Sa piste, son clip, au volet Notes.
        self.assertEqual(page.current_step(), 2)
        self.assertEqual((page._track().uid, page._clip().key),
                         (constat.uid, constat.clip))
        self.assertEqual(page._matrix.track(), constat.uid)
        marques, mot = page._clip_view.marks()
        self.assertEqual(sorted(marques), sorted(constat.notes))
        self.assertEqual(mot, constat.title)
        self.assertEqual(len(page._clip_view.mark_rects()),
                         len(constat.notes))
        # L'autre piste en cause paraît en fantôme.
        self.assertIsNotNone(constat.other)
        self.assertTrue(page._clip_view.ghost_rects())
        # Un geste dans le clip ne les efface pas.
        self._clic(page._copy_clip_button)
        self._choisir(page._clip_list, 0)
        self.assertTrue(page._clip_view.mark_rects())
        # Un second clic sur la carte les retire.
        self._clic_carte(page._guide.card(constat.ident))
        self.assertEqual(page._clip_view.marks(), ([], ""))
        self.assertEqual(page._clip_view.ghost_rects(), [])

    def _clic_carte(self, carte):
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            _clic_gauche(carte.title_label)

    def test_un_autre_clip_ne_porte_pas_les_marques(self):
        from delugeapp.core import guide

        page = self._page()
        panneau = self._ouvrir(page, aides_guide.basse_contre_arpege())
        constat = self._constat(page, guide.LISTEN)
        self._clic_carte(panneau.card(constat.ident))
        self.assertTrue(page._clip_view.mark_rects())
        autre = next(t for t in page._project.tracks
                     if t.uid != constat.uid and not t.is_drums)
        self._piste(page, autre.part)
        self.assertEqual(page._clip_view.marks(), ([], ""))
        self._piste(page, page._project.track(constat.uid).part)
        self._choisir(page._clip_list, 0)
        self.assertTrue(page._clip_view.mark_rects(),
                        "revenu au clip du constat, ses marques aussi")

    def test_un_conseil_s_ecoute_sur_une_copie_puis_se_garde(self):
        page = self._page()
        projet = aides_guide.figure_transposee()
        panneau = self._ouvrir(page, projet)
        carte = panneau.advice_card("partie:Basse")
        self.assertIsNotNone(carte)
        pistes = len(projet.tracks)
        self._clic(carte.listen_buttons["option2"])
        seconde, _boucle = self._joue()
        self.assertEqual(len(page._project.tracks), pistes,
                         "écouter une proposition a changé le morceau")
        # La basse proposée s'entend, avec son son : deux propositions ne
        # sonnent pas pareil, ni comme le morceau sans elles.
        del self.lecteur.joues[:]
        self._clic(carte.listen_buttons["option1"])
        premiere, _boucle = self._joue()
        self.assertEqual(premiere.shape, seconde.shape)
        self.assertFalse(np.array_equal(premiere, seconde))
        del self.lecteur.joues[:]
        self._clic(page._listen_song_button)
        sans, _boucle = self._joue()
        self.assertFalse(sans.shape == seconde.shape
                         and np.array_equal(sans, seconde))
        self._clic(carte.listen_buttons["option2"])
        self.assertEqual(len(page._undo_stack), 0)
        self.assertIn("rien n'est changé", self.messages[-1])
        self._clic(carte.keep_button)
        self.assertEqual(len(page._project.tracks), pistes + 1)
        neuve = page._project.tracks[-1]
        self.assertEqual(neuve.part, "Basse")
        self.assertEqual(page._track().uid, neuve.uid,
                         "la piste proposée est choisie")
        self.assertTrue(all(s.cells.get(neuve.uid)
                            for s in page._project.sections))
        self.assertIsNone(page._guide.advice_card("partie:Basse"))
        self.assertIn("proposition du guide", page._undo_button.toolTip())
        self._clic(page._undo_button)
        self.assertEqual(len(page._project.tracks), pistes)
        self.assertIsNotNone(page._guide.advice_card("partie:Basse"))

    def test_regler_la_gamme_se_garde_et_l_etape_idee_suit(self):
        from delugeapp.core import guide

        page = self._page()
        projet = aides_guide.gamme_d_usine()
        panneau = self._ouvrir(page, projet)
        constat = self._constat(page, guide.SETTING)
        avant = self._notes(projet)
        self._clic(panneau.card(constat.ident).keep_button)
        self.assertEqual((page._project.style.root % 12,
                          page._project.style.scale), (5, "mineur"))
        self.assertEqual(self._notes(page._project), avant,
                         "régler la gamme a touché une note")
        self.assertEqual(page._root.currentData() % 12, 5)
        self.assertEqual(page._scale.currentData(), "mineur")
        self.assertIsNone(page._guide.card(constat.ident))
        self.assertIn("Fa mineur", " ".join(page._song_bar.summary()))
        self._clic(page._undo_button)
        self.assertEqual((page._project.style.root % 12,
                          page._project.style.scale), (0, "majeur"))
        self.assertEqual(page._scale.currentData(), "majeur")

    def test_quand_rien_n_accroche_le_guide_le_dit_et_mene_a_la_suite(self):
        page = self._page()
        projet = aides_guide.projet(
            [("Batterie", 1, {"KICK": [0, 4, 8, 12]}),
             ("Basse", 1, aides_guide.notes(*[(p, 2, 36) for p in
                                              range(0, 16, 4)])),
             ("Accords", 1, aides_guide.notes((0, 16, 60), (0, 16, 64),
                                              (0, 16, 67))),
             ("Mélodie", 1, aides_guide.notes((0, 4, 72), (4, 4, 74),
                                              (8, 8, 76)))])
        panneau = self._ouvrir(page, projet, vue=5)
        self.assertEqual(panneau.cards(), [])
        self.assertEqual(panneau.advice_cards(), [])
        # À l'étape Mixer, le mélange se mesure : tant que ses points
        # attendent, le guide ne dit pas que tout tient debout.
        self.assertIsNotNone(page._mix_worker)
        self.assertFalse(panneau.calm_label.isVisibleTo(page))
        self.assertIn("pas encore mesuré", panneau.status_text())
        self.assertIn("Masteriser", panneau.next_label.text())
        self._clic(page._next_button)
        self.assertEqual(page.current_stage(), 4)
        # À la dernière étape, plus de suite — et rien à mesurer : rien
        # n'accroche, le guide le dit.
        self._onglet(page, 4)
        self.assertFalse(page._next_button.isEnabled())
        self.assertEqual(panneau.cards(), [])
        self.assertTrue(panneau.calm_label.isVisibleTo(page))
        self.assertIn("Rien n'accroche", panneau.calm_label.text())

    def test_les_conseils_suivent_l_etape(self):
        page = self._page()
        panneau = self._ouvrir(page, aides_guide.figure_transposee())
        self.assertIn("partie:Basse",
                      [c.ident for c in panneau.advice_cards()])
        self._onglet(page, 3)
        self.assertEqual([c.ident for c in panneau.advice_cards()],
                         ["structure"])
        self._onglet(page, 5)
        self.assertEqual(panneau.advice_cards(), [])

    def test_garder_la_structure_proposee(self):
        page = self._page()
        projet = aides_guide.figure_transposee()
        panneau = self._ouvrir(page, projet, vue=3)
        carte = panneau.advice_card("structure")
        self.assertEqual(len(projet.sections), 1)
        self._clic(carte.listen_buttons["courte"])
        self._joue()
        self.assertEqual(len(page._project.sections), 1)
        self._clic(carte.keep_button)
        self.assertGreater(len(page._project.sections), 3)
        self.assertTrue(page._ribbon.buttons[2].is_done())
        self.assertIsNone(page._guide.advice_card("structure"))
        self._clic(page._undo_button)
        self.assertEqual(len(page._project.sections), 1)

    def test_une_demande_perimee_ne_casse_rien(self):
        """Le bilan a changé entre l'affichage et le clic : le constat
        n'existe plus."""
        page = self._page()
        panneau = self._ouvrir(page, aides_guide.basse_contre_arpege())
        gestes = len(page._undo_stack)
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            panneau.applyRequested.emit("constat disparu", "ton")
            panneau.listenRequested.emit("constat disparu", "")
            panneau.meantRequested.emit("constat disparu")
            panneau.adviceRequested.emit("conseil disparu", "option1")
            panneau.selected.emit("constat disparu")
            _APP.processEvents()
        self.assertEqual(len(page._undo_stack), gestes)
        self.assertEqual(self.lecteur.joues, [])

    def test_ecouter_sans_section_le_dit(self):
        """Une basse seule, jouée deux octaves trop haut, dans un projet
        qui n'a pas encore de section : le guide le relève, mais n'a nulle
        part où le faire entendre."""
        page = self._page()
        projet = aides_guide.projet(
            [("Basse", 1, aides_guide.notes(
                *[(p, 2, (72, 74, 76, 77)[p // 4])
                  for p in range(0, 16, 4)]))])
        projet.sections = []
        panneau = self._ouvrir(page, projet)
        carte = next(c for c in panneau.cards()
                     if c.finding.kind == "registre")
        self.assertIn("", carte.listen_buttons)
        self._clic(carte.listen_buttons[""])
        self.assertEqual(self.lecteur.joues, [])
        self.assertIn("section", self.messages[-1])
        # La garder, elle, ne demande aucune section.
        self._clic(carte.keep_button)
        self.assertLess(max(e.note for e in page._project.tracks[0]
                            .clips[0].events), 72)


class TestLesPortesDeLIdee(AtelierCase):
    """L'étape Idée : une boucle du Deluge, ou un modèle selon un genre."""

    def test_la_premiere_porte_propose_les_morceaux_de_la_carte(self):
        page = self._page()
        liste = page._recent_list
        self.assertTrue(liste.isVisibleTo(page))
        noms = [liste.item(i).text() for i in range(liste.count())]
        self.assertEqual(len(noms), 1)
        self.assertTrue(noms[0].startswith("M"), noms)
        self.assertFalse(page._open_recent_button.isEnabled(),
                         "aucun morceau n'est encore choisi")
        self._choisir(liste, 0)
        self._clic(page._open_recent_button)
        self.assertEqual(page._project.song_rel, "SONGS/M.XML")
        self.assertEqual(page.current_stage(), 1)
        self.assertIn("est dans l'atelier", self.messages[-1])

    def test_un_double_clic_ouvre_le_morceau(self):
        page = self._page()
        liste = page._recent_list
        self._choisir(liste, 0)
        # QTest.mouseDClick n'arrive pas à la liste sous la plateforme
        # « offscreen » : le signal du double-clic est émis tel quel.
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            liste.itemDoubleClicked.emit(liste.item(0))
            _APP.processEvents()
        self.assertEqual(page._project.song_rel, "SONGS/M.XML")

    def _noms(self, page):
        liste = page._recent_list
        return [liste.item(i).text() for i in range(liste.count())]

    def test_les_derniers_recus_du_deluge_viennent_en_tete(self):
        import os
        from unittest import mock

        from delugeapp.core import cardsync

        ancien = self.root / "SONGS" / "M.XML"
        neuf = self.root / "SONGS" / "ZZ DERNIER.XML"
        neuf.write_bytes(ancien.read_bytes())
        plus_tard = ancien.stat().st_mtime + 600
        os.utime(neuf, (plus_tard, plus_tard))
        scan.scan_card(self.sd, self.lib, compute_hash=True)
        # Sans rien de reçu : le plus récent des fichiers d'abord.
        page = self._page()
        noms = self._noms(page)
        self.assertEqual(len(noms), 2)
        self.assertTrue(noms[0].startswith("ZZ DERNIER"), noms)
        self.assertFalse(any("reçu du Deluge" in nom for nom in noms), noms)
        # Reçu du Deluge, le plus ancien passe devant — et le dit.
        with mock.patch.object(cardsync, "recent_arrivals",
                               return_value=[(1700000000.0,
                                              "SONGS/M.XML")]):
            self._onglet(page, 3)
            self._onglet(page, 0)
            noms = self._noms(page)
        self.assertTrue(noms[0].startswith("M "), noms)
        self.assertIn("reçu du Deluge", noms[0])
        self.assertTrue(noms[1].startswith("ZZ DERNIER"), noms)
        self.assertNotIn("reçu du Deluge", noms[1])

    def test_la_liste_s_arrete_aux_huit_plus_recents(self):
        modele = (self.root / "SONGS" / "M.XML").read_bytes()
        for rang in range(9):
            (self.root / "SONGS" / ("N%d.XML" % rang)).write_bytes(modele)
        scan.scan_card(self.sd, self.lib, compute_hash=True)
        page = self._page()
        self.assertEqual(page._recent_list.count(), 8)
        self.assertTrue(page._recent_hint.isVisibleTo(page))
        self.assertIn("8 plus récents", page._recent_hint.text())
        self.assertIn("les 10 de la carte", page._recent_hint.text())

    def test_sans_carte_la_porte_dit_ou_la_trouver(self):
        from delugeapp.config import AppContext, Settings
        from delugeapp.ui.pages.atelier import AtelierPage

        reglages = Settings()
        reglages.language = "fr"
        self.ctx = AppContext(settings=reglages, sd=None, lib=self.lib,
                              player=None)
        page = self.open(AtelierPage)
        self.assertEqual(page._recent_list.count(), 0)
        self.assertFalse(page._recent_list.isVisibleTo(page))
        self.assertFalse(page._open_recent_button.isEnabled())
        self.assertTrue(page._recent_hint.isVisibleTo(page))
        self.assertIn("Indiquez la carte dans les réglages",
                      page._recent_hint.text())
        # La seconde porte, elle, reste ouverte : on compose sans carte.
        self.assertTrue(page._compose_button.isEnabled())

    def test_la_liste_suit_la_carte(self):
        page = self._page()
        self.assertEqual(page._recent_list.count(), 1)
        self._composer(page)
        self._ecrire(page)
        self._onglet(page, 0)
        noms = [page._recent_list.item(i).text()
                for i in range(page._recent_list.count())]
        self.assertEqual(len(noms), 2)
        self.assertTrue(any(n.startswith("Essai") for n in noms), noms)


class _AuMixage:
    """De quoi mener une page jusqu'à l'étape Mixer ou Masteriser, mélange
    mesuré — sans essais à elle : les classes d'essais la prennent à côté de
    leur classe de base."""

    def _compose_court(self, page):
        """Un morceau composé, raccourci à deux sections de deux mesures,
        dans une fenêtre large — le guide y reste ouvert."""
        page.resize(1320, 780)
        _APP.processEvents()
        self._composer(page)
        projet = _morceau_court(page)
        self.assertFalse(page._guide.is_collapsed())
        return projet

    def _mixer(self, page):
        """À l'étape Mixer, le mélange mesuré."""
        projet = self._compose_court(page)
        self._onglet(page, 5)
        self._melange_mesure(page)
        return projet

    def _melange_mesure(self, page, avant=None):
        """Attend la mesure du mélange — une autre que ``avant``."""
        self.assertTrue(_attendre_les_fils(
            lambda: page._mix_measure is not None
            and page._mix_measure is not avant
            and not page._mix_timer.isActive()),
            "le mélange n'a pas été mesuré")
        _APP.processEvents()
        return page._mix_measure

    def _morceau_mesure(self, page, avant=None):
        """Attend la mesure du morceau entier — une autre que ``avant``."""
        self.assertTrue(_attendre_les_fils(
            lambda: page._song_measure is not None
            and page._song_measure is not avant
            and not page._measure_stale
            and not page._measure_timer.isActive()),
            "le morceau n'a pas été mesuré")
        _APP.processEvents()
        return page._song_measure

    @staticmethod
    def _point(page, cle):
        return page._guide.point_row(cle)

    def _carte(self, page, cle):
        """La carte du point ``cle``, qui doit être à voir."""
        rangee = self._point(page, cle)
        self.assertEqual(rangee.state(), "voir", cle)
        carte = page._guide.card(rangee.ident)
        self.assertIsNotNone(carte, cle)
        return carte

    @staticmethod
    def _places(projet) -> dict:
        return {numero: bande.pan
                for numero, bande in projet.mix.strips.items() if bande.pan}


class TestLeGuideAuxEtapesMixerEtMasteriser(EcouteCase, _AuMixage):
    """Aux étapes Mixer et Masteriser, le guide mesure — le mélange de la
    section la plus pleine, puis le morceau entier —, montre ses points en
    tête de son panneau, et ses propositions règlent la console : tout en
    cliquant."""

    def test_entrer_a_l_etape_mixer_mesure_le_melange(self):
        from delugeapp.core import mixanalysis
        from delugeapp.core.guide import mixing

        page = self._page()
        projet = self._compose_court(page)
        # Ailleurs, rien ne se mesure : le ruban dit que c'est à faire.
        self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertIsNone(page._mix_measure)
        self.assertEqual(page._guide.point_rows(), [])
        self.assertEqual(page._ribbon.buttons[3].status(), "à mesurer")
        self.assertFalse(page._ribbon.buttons[3].is_done())
        self._onglet(page, 5)
        # Les cinq points attendent, et le guide dit ce qu'il fait.
        rangees = page._guide.point_rows()
        self.assertEqual([r.key for r in rangees], list(mixing.MIX_POINTS))
        self.assertEqual({r.state() for r in rangees}, {"attente"})
        self.assertIn("mesure", page._guide.points_note())
        vu = self._melange_mesure(page)
        self.assertIsInstance(vu, mixanalysis.MixMeasure)
        coeur = atelier_core()
        pleine = coeur.fullest_section(projet)
        parties, _batterie, mesures = coeur.section_parts(projet, pleine)
        self.assertEqual((vu.section, vu.bars), (pleine, mesures))
        self.assertEqual(sorted(vu.tracks),
                         sorted(coeur.sounding_tracks(parties)))
        # Les points sont jugés. Au moins quatre pistes, toutes au centre :
        # « la place » est à voir.
        rangees = page._guide.point_rows()
        self.assertNotIn("attente", {r.state() for r in rangees})
        self.assertEqual(self._point(page, "place").state(), "voir")
        self.assertEqual(page._guide.points_note(), "")
        regles = sum(1 for r in rangees if r.state() == "ok")
        self.assertEqual(page._ribbon.buttons[3].status(),
                         "%d point%s sur 5" % (regles,
                                               "s" if regles > 1 else ""))
        # Le spectre de la console montre chaque piste mesurée.
        self.assertEqual(sorted(page._spectrum.tracks()), sorted(vu.tracks))
        # C'est la mesure de ce qu'on entendrait : mêmes pistes, même
        # console, et ce que les sons envoient déjà à la réverbération.
        passage = coeur.passage(projet, parties, mesures)
        envois = mixing.sound_wets(projet)
        attendu = mixanalysis.measure(
            coeur.raw_tracks(passage, sd=self.sd), projet.mix, passage.bpm,
            {t.uid: "Batterie" if t.is_drums else t.part
             for t in projet.tracks}, source=passage.source, wet=envois)
        self.assertEqual(vu.source, passage.source)
        for numero, piste in vu.tracks.items():
            self.assertAlmostEqual(piste.level, attendu.tracks[numero].level,
                                   places=3)
            self.assertEqual(piste.wet, envois[numero])

    def test_un_geste_de_console_remesure_un_instant_apres(self):
        page = self._page()
        projet = self._mixer(page)
        avant = page._mix_measure
        basse = next(t for t in projet.tracks if t.part == "Basse")
        curseur = page._strips[basse.uid].fader
        depart, course = curseur.y_of(0.0), curseur.travel()
        _tirer(curseur, 13, depart, depart + 0.10 * course)
        self.assertEqual(projet.mix.strips[basse.uid].gain, -4.0)
        # La mesure repart d'elle-même six dixièmes de seconde après le
        # geste ; d'ici là, les points gardent ce qu'ils disaient.
        self.assertTrue(page._mix_timer.isActive())
        self.assertEqual(page._mix_timer.interval(), 600)
        self.assertTrue(page._mix_timer.isSingleShot())
        self.assertIs(page._mix_measure, avant)
        self.assertNotIn("attente",
                         {r.state() for r in page._guide.point_rows()})
        apres = self._melange_mesure(page, avant)
        self.assertAlmostEqual(apres.tracks[basse.uid].level,
                               avant.tracks[basse.uid].level - 4.0, delta=0.2)

    def test_une_piste_muette_n_est_pas_du_melange_mesure(self):
        page = self._page()
        projet = self._mixer(page)
        avant = page._mix_measure
        basse = next(t for t in projet.tracks if t.part == "Basse")
        self.assertIn(basse.uid, avant.tracks)
        self._clic(page._strips[basse.uid].mute_button)
        apres = self._melange_mesure(page, avant)
        self.assertNotIn(basse.uid, apres.tracks)
        # Le solo, lui, n'est que pour l'oreille : rien ne se remesure.
        autre = next(t for t in projet.tracks if t.part != "Basse")
        self._clic(page._strips[autre.uid].solo_button)
        self.assertFalse(page._mix_timer.isActive())
        self.assertIs(page._mix_measure, apres)

    def test_ailleurs_un_geste_perime_la_mesure_sans_la_refaire(self):
        from unittest import mock

        from delugeapp.core import mixanalysis
        from delugeapp.core.guide import mixing

        page = self._page()
        projet = self._mixer(page)
        avant = page._mix_measure
        basse = next(t for t in projet.tracks if t.part == "Basse")
        with mock.patch.object(mixanalysis, "measure",
                               wraps=mixanalysis.measure) as mesures:
            # Un geste de console, et l'on quitte l'étape avant que la
            # mesure reparte : elle ne part pas.
            curseur = page._strips[basse.uid].fader
            depart, course = curseur.y_of(0.0), curseur.travel()
            _tirer(curseur, 13, depart, depart + 0.10 * course)
            self.assertTrue(page._mix_timer.isActive())
            self._onglet(page, 2)
            _pump(800)
            self.assertTrue(_attendre_les_fils(lambda: True))
            self.assertEqual(mesures.call_count, 0,
                             "le mélange se mesure loin de l'étape Mixer")
            # Un geste fait ailleurs ne lance pas même la minuterie.
            self._piste(page, "Basse")
            self._clic(page._octave_up_button)
            self.assertFalse(page._mix_timer.isActive())
            _pump(800)
            self.assertTrue(_attendre_les_fils(lambda: True))
            self.assertEqual(mesures.call_count, 0,
                             "le mélange se mesure loin de l'étape Mixer")
            # De retour à l'étape Mixer : il se remesure, une fois…
            self._onglet(page, 5)
            vu = self._melange_mesure(page, avant)
            self.assertEqual(mesures.call_count, 1)
            # … avec ce que la page sait du morceau : la partie de chaque
            # piste, ce que les sons envoient à la réverbération, la section.
            appel = mesures.call_args
            self.assertEqual(appel.args[3],
                             {t.uid: "Batterie" if t.is_drums else t.part
                              for t in projet.tracks})
            self.assertIsNone(appel.kwargs["audible"])
            self.assertEqual(appel.kwargs["wet"], mixing.sound_wets(projet))
            self.assertEqual((appel.kwargs["section"], appel.kwargs["bars"]),
                             (vu.section, vu.bars))
            # Y revenir sans rien avoir changé ne mesure pas de nouveau.
            self._onglet(page, 3)
            self._onglet(page, 5)
            self.assertTrue(_attendre_les_fils(lambda: True))
            self.assertEqual(mesures.call_count, 1)

    def test_une_mesure_depassee_par_un_geste_est_jetee(self):
        """Le mélange se mesurait ; on quitte l'étape et l'on change le
        morceau : ce qui revient mesurait le morceau d'avant, et ne compte
        pas."""
        import threading
        from unittest import mock

        from delugeapp.core import mixanalysis

        page = self._page()
        self._compose_court(page)
        feu, vraie = threading.Event(), mixanalysis.measure
        entree, arrets = threading.Event(), []

        def lente(*arguments, **options):
            entree.set()
            feu.wait(20.0)
            arrets.append(options["should_stop"]())
            return vraie(*arguments, **options)

        with mock.patch.object(mixanalysis, "measure", lente):
            self._onglet(page, 5)
            premier = page._mix_worker
            self.assertIsNotNone(premier)
            # Les pistes rendues, le fil en est à mesurer.
            self.assertTrue(entree.wait(20.0), "la mesure n'a pas commencé")
            # Quitter l'étape et y revenir pendant la mesure n'en lance pas
            # une seconde.
            self._onglet(page, 3)
            self._onglet(page, 5)
            self.assertIs(page._mix_worker, premier)
            self._onglet(page, 2)
            self._piste(page, "Basse")
            self._clic(page._octave_up_button)
            self.assertIsNone(page._mix_worker)
            feu.set()
            self.assertTrue(_attendre_les_fils(lambda: True))
            _APP.processEvents()
        self.assertIsNone(page._mix_measure)
        self.assertTrue(page._mix_stale)
        # Elle n'a pas seulement été ignorée : son fil a été arrêté.
        self.assertEqual(arrets, [True])
        # De retour à l'étape Mixer, il se mesure.
        self._onglet(page, 5)
        self._melange_mesure(page)

    def test_un_morceau_sans_clip_place_n_a_rien_a_mesurer(self):
        page = self._page()
        projet = self._compose_court(page)
        for section in projet.sections:
            section.cells.clear()
        page._refresh()
        self._onglet(page, 5)
        # Aucun fil : il n'y a rien à rendre.
        self.assertIsNone(page._mix_worker)
        self.assertIsNone(page._mix_measure)
        self.assertFalse(page._mix_stale)
        self.assertEqual({r.state() for r in page._guide.point_rows()},
                         {"attente"})
        self.assertIn("Rien ne sonne", page._guide.points_note())
        self.assertEqual(page._spectrum.tracks(), [])
        self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertNotIn("impossible", " ".join(self.messages))

    def test_quand_rien_ne_sonne_le_guide_le_dit(self):
        import time

        page = self._page()
        projet = self._mixer(page)
        for piste in projet.tracks:
            self._clic(page._strips[piste.uid].mute_button)
        self.assertTrue(_attendre_les_fils(
            lambda: page._mix_measure is None and page._mix_worker is None
            and not page._mix_timer.isActive()),
            "la mesure d'avant est restée")
        _APP.processEvents()
        self.assertEqual({r.state() for r in page._guide.point_rows()},
                         {"attente"})
        mot = page._guide.points_note()
        self.assertIn("Rien ne sonne", mot)
        self.assertIn("rendez une piste à l'écoute", mot)
        self.assertEqual(page._spectrum.tracks(), [])
        # Une piste rendue à l'écoute : le guide dit qu'il mesure, puis
        # juge.
        self._clic(page._strips[projet.tracks[0].uid].mute_button)
        fin = time.monotonic() + 10.0
        while time.monotonic() < fin and page._mix_worker is None:
            _APP.processEvents()
            time.sleep(0.01)
        self.assertIn("Je mesure", page._guide.points_note())
        self._melange_mesure(page)
        self.assertNotIn("attente",
                         {r.state() for r in page._guide.point_rows()})

    def test_sans_moteur_compile_le_melange_se_remesure_en_revenant(self):
        """Sans numba, mesurer une section prend une minute de calcul : la
        mesure part en entrant à l'étape, pas après chaque geste."""
        from unittest import mock

        from delugeapp.core import mixanalysis, mixer

        page = self._page()
        projet = self._compose_court(page)
        with mock.patch.object(mixer, "live", return_value=False), \
                mock.patch.object(mixanalysis, "measure",
                                  wraps=mixanalysis.measure) as mesures:
            self._onglet(page, 5)
            self._melange_mesure(page)
            self.assertEqual(mesures.call_count, 1)
            self.assertNotIn("attente",
                             {r.state() for r in page._guide.point_rows()})
            # Un geste de console : aucune minuterie. La mesure d'avant ne
            # vaut plus — les points attendent, et le guide dit quand il
            # remesurera.
            basse = next(t for t in projet.tracks if t.part == "Basse")
            curseur = page._strips[basse.uid].fader
            depart, course = curseur.y_of(0.0), curseur.travel()
            _tirer(curseur, 13, depart, depart + 0.10 * course)
            self.assertFalse(page._mix_timer.isActive())
            self.assertIsNone(page._mix_measure)
            self.assertEqual(page._spectrum.tracks(), [])
            _pump(900)
            self.assertTrue(_attendre_les_fils(lambda: True))
            self.assertEqual(mesures.call_count, 1)
            self.assertEqual({r.state() for r in page._guide.point_rows()},
                             {"attente"})
            mot = page._guide.points_note()
            self.assertIn("sans moteur compilé", mot)
            self.assertIn("en revenant", mot)
            # Revenir à l'étape le remesure.
            self._onglet(page, 3)
            self._onglet(page, 5)
            apres = self._melange_mesure(page)
            self.assertEqual(mesures.call_count, 2)
            self.assertNotIn("attente",
                             {r.state() for r in page._guide.point_rows()})
            # Une piste rendue muette change le mélange elle aussi : les
            # points attendent — sans qu'aucun point de retour n'ait relancé
            # le guide.
            self._clic(page._strips[basse.uid].mute_button)
            self.assertIsNone(page._mix_measure)
            _pump(500)
            self.assertEqual({r.state() for r in page._guide.point_rows()},
                             {"attente"})
            self._clic(page._strips[basse.uid].mute_button)
            self._onglet(page, 3)
            self._onglet(page, 5)
            apres = self._melange_mesure(page)
            self.assertEqual(mesures.call_count, 3)
            # Garder une proposition remesure aussi : on l'a demandé.
            self._clic(self._carte(page, "place").keep_button)
            self._melange_mesure(page, apres)
            self.assertEqual(mesures.call_count, 4)

    def test_garder_une_proposition_regle_la_console_et_defaire_la_rend(self):
        page = self._page()
        projet = self._mixer(page)
        carte = self._carte(page, "place")
        self.assertIn("répartition légère", carte.keep_button.text())
        avant = page._mix_measure
        self._clic(carte.keep_button)
        # La mesure repart aussitôt, sans attendre la minuterie.
        self.assertIsNotNone(page._mix_worker)
        self.assertFalse(page._mix_timer.isActive())
        # Deux pistes s'écartent, à part égale des deux côtés.
        places = self._places(projet)
        self.assertEqual(len(places), 2)
        self.assertEqual(sum(places.values()), 0.0)
        # La console le montre.
        for numero, place in places.items():
            self.assertEqual(page._strips[numero].pan_knob.value(), place)
        self.assertIn("Gardé", self.messages[-1])
        self.assertIn("répartition légère", self.messages[-1])
        self.assertIn("proposition de mixage", page._undo_button.toolTip())
        # Le constat réglé ne reste pas sous les yeux : les points attendent
        # la mesure, qui repart aussitôt…
        self.assertEqual(self._point(page, "place").state(), "attente")
        self.assertIn("mesure", page._guide.points_note())
        mesure = self._melange_mesure(page, avant)
        # … et le point est réglé.
        self.assertEqual(self._point(page, "place").state(), "ok")
        self.assertEqual(self._point(page, "place").ident, "")
        # [Défaire] rend la console, et le point.
        self._clic(page._undo_button)
        self.assertEqual(self._places(page._project), {})
        for tranche in page._strips.values():
            self.assertEqual(tranche.pan_knob.value(), 0.0)
        self._melange_mesure(page, mesure)
        self.assertEqual(self._point(page, "place").state(), "voir")
        self._clic(page._redo_button)
        self.assertEqual(self._places(page._project), places)

    def test_c_est_voulu_regle_le_point(self):
        page = self._page()
        projet = self._mixer(page)
        ident = self._point(page, "place").ident
        regles = sum(1 for r in page._guide.point_rows()
                     if r.state() == "ok")
        vu = page._mix_measure
        self._clic(page._guide.card(ident).meant_button)
        self.assertIn(ident, projet.guide_ok)
        self.assertEqual(self._point(page, "place").state(), "ok")
        self.assertIsNone(page._guide.card(ident))
        self.assertEqual(page._memory().count("mix_place"), 1)
        # Rien ne s'entend autrement : rien ne se remesure.
        self.assertFalse(page._mix_timer.isActive())
        self.assertFalse(page._mix_stale)
        self.assertIs(page._mix_measure, vu)
        self.assertEqual(page._ribbon.buttons[3].status(),
                         "%d points sur 5" % (regles + 1))
        # Il ne revient pas à la mesure suivante.
        avant = page._mix_measure
        page._measure_mix()
        self._melange_mesure(page, avant)
        self.assertEqual(self._point(page, "place").state(), "ok")

    def test_le_grave_dispute_se_montre_sur_le_spectre(self):
        page = self._page()
        projet = self._mixer(page)
        batterie = next(t for t in projet.tracks if t.is_drums)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        # Sur la mesure du mélange : la batterie et la basse se disputent
        # 44 à 88 Hz.
        vu = page._mix_measure
        vu.overlap = (batterie.uid, basse.uid, 44.2, 88.4, 2.0)
        vu.overlap_need, vu.source = 5.0, batterie.uid
        page._guide_now()
        _APP.processEvents()
        self.assertIsNone(page._spectrum.overlap())
        rangee = self._point(page, "grave")
        self.assertEqual(rangee.state(), "voir")
        # Le volet montrait la tranche d'une piste : le spectre est caché.
        self._clic(page._strips[batterie.uid].name_label)
        self.assertFalse(page._spectrum.isVisibleTo(page))
        self._clic(rangee)
        # La bande disputée se trace, la piste à traiter devient celle de
        # la console, et le spectre se montre.
        self.assertEqual(page._spectrum.overlap(), (44.2, 88.4))
        self.assertEqual(page._track().uid, basse.uid)
        self.assertTrue(page._strips[basse.uid].chosen())
        self.assertTrue(page._spectrum.isVisibleTo(page))
        self.assertEqual(page._guide.selected_ident(), rangee.ident)
        # Un autre constat choisi : la bande s'efface.
        self._clic(self._point(page, "place"))
        self.assertIsNone(page._spectrum.overlap())
        # Le constat du grave, puis plus aucun.
        self._clic(self._point(page, "grave"))
        self.assertEqual(page._spectrum.overlap(), (44.2, 88.4))
        constat = rangee.ident
        _clic_gauche(page._guide.card(constat).title_label)
        self.assertEqual(page._guide.selected_ident(), "")
        self.assertIsNone(page._spectrum.overlap())
        # Choisi, puis déclaré voulu : le constat s'en va, sa bande aussi.
        self._clic(self._point(page, "grave"))
        self.assertEqual(page._spectrum.overlap(), (44.2, 88.4))
        self._clic(page._guide.card(constat).meant_button)
        self.assertIsNone(page._guide.card(constat))
        self.assertIsNone(page._spectrum.overlap())

    def test_ecouter_une_proposition_la_fait_entendre_sur_une_copie(self):
        page = self._page()
        projet = self._mixer(page)
        carte = self._carte(page, "place")
        gestes = len(page._undo_stack)
        self._clic(carte.listen_buttons[""])
        tel_quel, boucle = self._joue()
        self.assertTrue(boucle)
        self.assertIn("Tel quel", self.messages[-1])
        # C'est la section la plus pleine qu'on entend : celle que le guide
        # a mesurée.
        self.assertEqual(page._heard[:2],
                         ("section", atelier_core().fullest_section(projet)))
        del self.lecteur.joues[:]
        self._clic(carte.listen_buttons["legere"])
        avec, _boucle = self._joue()
        self.assertIn("répartition légère", self.messages[-1])
        self.assertIn("rien n'est changé", self.messages[-1])
        self.assertEqual(tel_quel.shape, avec.shape)
        self.assertFalse(np.array_equal(tel_quel, avec),
                         "la proposition ne s'entend pas")
        # Le projet n'a pas bougé, et rien n'est à défaire.
        self.assertEqual(self._places(projet), {})
        self.assertEqual(len(page._undo_stack), gestes)
        self.assertEqual(int(projet.edits), 0)

    def test_changer_de_morceau_oublie_la_mesure(self):
        page = self._page()
        self._mixer(page)
        self.assertIsNotNone(page._mix_measure)
        page._spectrum.set_overlap((44.2, 88.4))
        page._set_project(aides_guide.basse_contre_arpege())
        self.assertIsNone(page._mix_measure)
        self.assertTrue(page._mix_stale)
        self.assertEqual(page._spectrum.tracks(), [])
        self.assertIsNone(page._spectrum.overlap())

    def test_changer_de_morceau_jette_la_mesure_en_cours(self):
        """Le mélange se mesurait quand un autre morceau arrive : ce qui
        revient mesurait l'ancien."""
        import threading
        from unittest import mock

        from delugeapp.core import mixanalysis

        page = self._page()
        self._compose_court(page)
        feu, vraie = threading.Event(), mixanalysis.measure
        entree, arrets = threading.Event(), []

        def lente(*arguments, **options):
            entree.set()
            feu.wait(20.0)
            arrets.append(options["should_stop"]())
            return vraie(*arguments, **options)

        with mock.patch.object(mixanalysis, "measure", lente):
            self._onglet(page, 5)
            ancien = page._mix_worker
            self.assertIsNotNone(ancien)
            self.assertTrue(entree.wait(20.0), "la mesure n'a pas commencé")
            page._set_project(aides_guide.basse_contre_arpege())
            # À l'étape Mixer, le nouveau morceau part se mesurer à son
            # tour : le fil en cours n'est plus celui de l'ancien.
            self.assertIsNot(page._mix_worker, ancien)
            feu.set()
            self.assertTrue(_attendre_les_fils(lambda: True))
            _APP.processEvents()
        # La mesure de l'ancien morceau a été arrêtée, pas gardée.
        self.assertIn(True, arrets)

    # -- l'étape Masteriser --------------------------------------------------- #

    def _masteriser(self, page):
        projet = self._compose_court(page)
        self._onglet(page, 6)
        return projet

    def test_a_l_etape_masteriser_les_points_attendent_la_mesure(self):
        from delugeapp import i18n
        from delugeapp.core.guide import mixing

        page = self._page()
        self._masteriser(page)
        rangees = page._guide.point_rows()
        self.assertEqual([r.key for r in rangees], list(mixing.MASTER_POINTS))
        self.assertEqual({r.state() for r in rangees}, {"attente"})
        # Le guide dit quoi faire : le bouton, par son nom.
        self.assertIn("Mesurer le morceau", page._guide.points_note())
        self.assertEqual(page._ribbon.buttons[4].status(), "à mesurer")
        self._clic(page._measure_button)
        # Le guide dit ce qu'il fait.
        self.assertIn("Je mesure le morceau", page._guide.points_note())
        mesure = self._morceau_mesure(page)
        rangees = page._guide.point_rows()
        self.assertNotIn("attente", {r.state() for r in rangees})
        # Un morceau composé part à sa marge : loin sous −14 LUFS.
        self.assertLess(mesure.integrated, -15.0)
        self.assertEqual(self._point(page, "niveau").state(), "voir")
        carte = self._carte(page, "niveau")
        self.assertIn("Atteindre -14 LUFS", carte.keep_button.text())
        self.assertEqual(page._guide.points_note(), "")
        etat = page._ribbon.buttons[4].status()
        self.assertTrue(etat.startswith(
            "%s LUFS · " % i18n.decimal(mesure.integrated, 1)), etat)
        self.assertTrue(etat.endswith("à voir"), etat)
        self.assertFalse(page._ribbon.buttons[4].is_done())

    def test_c_est_voulu_a_l_etape_masteriser_ne_perime_pas_la_mesure(self):
        """Déclarer un point voulu ne change pas le son : les deux autres
        gardent leur jugement, sans nouvelle mesure du morceau entier."""
        page = self._page()
        projet = self._masteriser(page)
        self._clic(page._measure_button)
        mesure = self._morceau_mesure(page)
        self.assertTrue(_attendre_les_fils(lambda: True))
        ident = self._point(page, "niveau").ident
        avant = {r.key: r.state() for r in page._guide.point_rows()}
        self.assertEqual(avant["niveau"], "voir")
        self._clic(page._guide.card(ident).meant_button)
        self.assertIn(ident, projet.guide_ok)
        self.assertFalse(page._measure_stale)
        self.assertFalse(page._measure_timer.isActive())
        self.assertIs(page._song_measure, mesure)
        self.assertEqual({r.key: r.state() for r in page._guide.point_rows()},
                         dict(avant, niveau="ok"))
        # [Défaire] rend le constat.
        self._clic(page._undo_button)
        self.assertNotIn(ident, page._project.guide_ok)

    def test_atteindre_la_cible_regle_le_niveau(self):
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        projet = self._masteriser(page)
        cibles = []

        def calcul(pistes, mix, bpm, cible, **_reste):
            # Ne garde rien des pistes : ce sont des fichiers ouverts.
            cibles.append(cible)
            return 5.5

        with mock.patch.object(mixer, "reach_target", calcul):
            self._clic(page._measure_button)
            avant = self._morceau_mesure(page)
            # Le niveau à pousser se calcule à la suite, dans un fil : c'est
            # lui que la carte gardera.
            self.assertTrue(_attendre_les_fils(
                lambda: page._reach_drive == 5.5),
                "le niveau à pousser n'a pas été calculé")
            self.assertEqual(cibles, [-14.0])
            carte = self._carte(page, "niveau")
            self._clic(carte.keep_button)
            self.assertEqual(projet.mix.master.drive, 5.5)
            self.assertEqual(page._master_knobs["drive"].text(), "+5,5 dB")
            self.assertIn("Atteindre -14 LUFS", self.messages[-1])
            # La mesure d'avant ne vaut plus : les points attendent, le
            # guide dit qu'il remesure, et la mesure repart d'elle-même.
            self.assertEqual({r.state() for r in page._guide.point_rows()},
                             {"attente"})
            self.assertIn("remesure", page._guide.points_note())
            self.assertIsNone(page._reach_drive)
            apres = self._morceau_mesure(page, avant)
        self.assertAlmostEqual(apres.integrated, avant.integrated + 5.5,
                               delta=0.6)
        # [Défaire] rend le niveau poussé.
        self._clic(page._undo_button)
        self.assertEqual(page._project.mix.master.drive, 0.0)
        self.assertEqual(page._master_knobs["drive"].text(), "0,0 dB")

    def test_le_niveau_calcule_est_celui_qui_atteint_la_cible(self):
        """Sans rien remplacer : mesuré, calculé, gardé, remesuré — le
        morceau est à sa cible, et le point réglé."""
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        self._masteriser(page)
        vraie, calculs = mixer.reach_target, []

        def comptee(*arguments, **options):
            calculs.append(1)       # rien des pistes : des fichiers ouverts
            return vraie(*arguments, **options)

        with mock.patch.object(mixer, "reach_target", comptee):
            self._clic(page._measure_button)
            avant = self._morceau_mesure(page)
            self.assertTrue(_attendre_les_fils(
                lambda: page._reach_drive is not None),
                "le niveau à pousser n'a pas été calculé")
            self._clic(self._carte(page, "niveau").keep_button)
            apres = self._morceau_mesure(page, avant)
            self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertAlmostEqual(apres.integrated, -14.0, delta=1.0)
        self.assertEqual(self._point(page, "niveau").state(), "ok")
        # À sa cible, le morceau ne fait plus rien calculer.
        self.assertEqual(len(calculs), 1)

    def test_un_niveau_calcule_pour_une_mesure_depassee_est_jete(self):
        """Le niveau à pousser se calculait ; le morceau change : ce qui
        revient valait pour le morceau d'avant."""
        import threading
        import time
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        self._masteriser(page)
        feu, entree, arrets = threading.Event(), threading.Event(), []

        def lent(pistes, mix, bpm, cible, should_stop=None, **_reste):
            entree.set()
            feu.wait(30.0)
            arrets.append(should_stop())
            return 5.5

        with mock.patch.object(mixer, "reach_target", lent):
            self._clic(page._measure_button)
            fin = time.monotonic() + 30.0
            while time.monotonic() < fin and (
                    page._song_measure is None
                    or page._measure_worker is not None):
                _APP.processEvents()
                time.sleep(0.01)
            self.assertIsNotNone(page._reach_worker)
            self.assertTrue(entree.wait(20.0), "le calcul n'a pas commencé")
            self._onglet(page, 2)
            self._piste(page, "Basse")
            self._clic(page._octave_up_button)
            self.assertIsNone(page._reach_worker)
            feu.set()
            self.assertTrue(_attendre_les_fils(lambda: True))
            _APP.processEvents()
        self.assertIsNone(page._reach_drive)
        # Le calcul n'a pas seulement été ignoré : son fil a été arrêté.
        self.assertEqual(arrets, [True])

    def test_un_morceau_change_ailleurs_attend_qu_on_le_remesure(self):
        """Mesuré, puis changé à une autre étape : rien ne le remesure tout
        seul — le guide ne dit pas qu'il le fait, il nomme le bouton."""
        page = self._page()
        self._masteriser(page)
        self._clic(page._measure_button)
        self._morceau_mesure(page)
        self._onglet(page, 2)
        self._piste(page, "Basse")
        self._clic(page._octave_up_button)
        self._onglet(page, 6)
        self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertTrue(page._measure_stale)
        self.assertFalse(page._measure_timer.isActive())
        self.assertEqual({r.state() for r in page._guide.point_rows()},
                         {"attente"})
        mot = page._guide.points_note()
        self.assertIn("a changé", mot)
        self.assertIn("[Mesurer le morceau]", mot)
        self.assertNotIn("Je ", mot)
        # Le bouton la refait, et le guide juge de nouveau.
        self._clic(page._measure_button)
        self.assertIn("Je remesure", page._guide.points_note())
        self.assertTrue(_attendre_les_fils(
            lambda: not page._measure_stale))
        self.assertNotIn("attente",
                         {r.state() for r in page._guide.point_rows()})

    def test_le_niveau_a_pousser_se_calcule_a_l_etape_masteriser(self):
        """Une mesure qui finit ailleurs — celle qu'un export demande — ne
        lance pas le calcul : il part en entrant à l'étape Masteriser, une
        fois."""
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        self._masteriser(page)
        cibles = []

        def calcul(pistes, mix, bpm, cible, **_reste):
            cibles.append(cible)
            return 5.5

        with mock.patch.object(mixer, "reach_target", calcul):
            self._clic(page._measure_button)
            self._onglet(page, 3)
            self._morceau_mesure(page)
            self.assertTrue(_attendre_les_fils(lambda: True))
            self.assertEqual(cibles, [])
            self.assertIsNone(page._reach_drive)
            self._onglet(page, 6)
            self.assertTrue(_attendre_les_fils(
                lambda: page._reach_drive == 5.5),
                "le niveau à pousser n'a pas été calculé")
            self.assertEqual(cibles, [-14.0])
            # Y revenir ne le recalcule pas.
            self._onglet(page, 3)
            self._onglet(page, 6)
            self.assertTrue(_attendre_les_fils(lambda: True))
            self.assertEqual(cibles, [-14.0])

    def test_une_reference_mesuree_apres_le_morceau_rejuge_sa_couleur(self):
        """La référence d'un projet rouvert se mesure en entrant à l'étape ;
        si le morceau est mesuré avant elle, le guide rejuge sa couleur
        quand elle arrive — contre elle."""
        import threading
        import time
        from unittest import mock

        from delugeapp.core import wav
        from delugeapp.ui.pages import atelier as module

        page = self._page()
        projet = self._compose_court(page)
        # Un bruit blanc : bien plus brillant qu'un morceau.
        chemin = Path(self._tmp.name) / "reference.wav"
        wav.write(chemin, (np.random.default_rng(4).standard_normal(
            (2 * 44100, 2)) * 0.1).astype(np.float32), 44100, 16)
        projet.mix.master.reference = str(chemin)
        feu, vraie = threading.Event(), module._measure_reference

        def lente(fichier):
            feu.wait(30.0)
            return vraie(fichier)

        with mock.patch.object(module, "_measure_reference", lente):
            self._onglet(page, 6)       # la référence part se mesurer
            self._clic(page._measure_button)
            # Le morceau mesuré, puis le niveau à pousser calculé : plus
            # rien d'autre ne relancera le guide.
            fin = time.monotonic() + 30.0
            while time.monotonic() < fin and (
                    page._song_measure is None
                    or page._measure_worker is not None
                    or page._reach_drive is None):
                _APP.processEvents()
                time.sleep(0.01)
            self.assertIsNotNone(page._song_measure)
            self.assertIsNotNone(page._reach_drive)
            self.assertIsNone(page._reference)
            seul = page._finding(self._point(page, "couleur").ident)
            self.assertNotIn("référence", seul.text if seul else "")
            feu.set()
            self.assertTrue(_attendre_les_fils(
                lambda: page._reference is not None))
            _APP.processEvents()
        rangee = self._point(page, "couleur")
        self.assertEqual(rangee.state(), "voir")
        constat = page._finding(rangee.ident)
        self.assertEqual(constat.title, "Le morceau sonne sourd")
        self.assertIn("votre référence", constat.text)

    def test_sans_moteur_compile_le_niveau_garde_son_estimation(self):
        """Le niveau à pousser demande trois mesures du morceau entier :
        sans numba, il ne se calcule pas — la proposition pose son
        estimation."""
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        projet = self._masteriser(page)
        cibles = []

        def calcul(pistes, mix, bpm, cible, **_reste):
            cibles.append(cible)
            return 5.5

        with mock.patch.object(mixer, "live", return_value=False), \
                mock.patch.object(mixer, "reach_target", calcul):
            self._clic(page._measure_button)
            mesure = self._morceau_mesure(page)
            self.assertTrue(_attendre_les_fils(lambda: True))
            self.assertEqual(cibles, [])
            self.assertIsNone(page._reach_drive)
            # La proposition est là, avec son estimation : ce qui manque
            # pour atteindre la cible.
            self._clic(self._carte(page, "niveau").keep_button)
            self.assertAlmostEqual(projet.mix.master.drive,
                                   -14.0 - mesure.integrated, delta=1.0)

    def test_une_destination_libre_n_attend_pas_de_niveau(self):
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        self._masteriser(page)
        self._clic(page._target_buttons["libre"])
        with mock.patch.object(mixer, "reach_target",
                               return_value=5.5) as calcul:
            self._clic(page._measure_button)
            self._morceau_mesure(page)
            self.assertTrue(_attendre_les_fils(lambda: True))
            # Rien à atteindre : rien à calculer.
            self.assertEqual(calcul.call_count, 0)
        self.assertEqual(self._point(page, "niveau").state(), "ok")
        self.assertIsNone(page._reach_drive)


class TestLeGuideCompareEnDirect(EcouteCase, _AuMixage):
    """Pendant l'écoute en direct, une proposition de mixage s'entend sans
    rien recalculer : le moteur prend ses réglages à la place de ceux du
    projet, et les rend."""

    def setUp(self):
        super().setUp()
        from delugeapp.core import mixer

        if not mixer.live():
            self.skipTest("numba n'est pas installé : pas d'écoute en direct")
        self.lecteur = _FauxLecteurDirect()
        self.ctx.player = self.lecteur

    def _ecoute(self, page):
        """Lance l'écoute de la section choisie, et attend le moteur."""
        self._clic(page._listen_song_button)
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.sources) >= 1),
            "le moteur n'a pas été joué")
        self.assertTrue(page._live_playing())
        return page._engine

    def _espion(self, moteur, recus):
        """Remplace ``Engine.set_mix`` par un espion qui note, en copie, ce
        que ``moteur`` reçoit."""
        import copy
        from unittest import mock

        from delugeapp.core import mixer

        vrai = mixer.Engine.set_mix

        def espion(celui, mix, audible=None, source=None):
            if celui is moteur:
                recus.append(copy.deepcopy(mix))
            return vrai(celui, mix, audible, source)

        return mock.patch.object(mixer.Engine, "set_mix", espion)

    def test_avec_et_tel_quel_ne_recalculent_rien(self):
        page = self._page()
        projet = self._mixer(page)
        carte = self._carte(page, "place")
        moteur = self._ecoute(page)
        recus = []
        with self._rendus_de_boucle() as rendus, \
                self._espion(moteur, recus):
            self._clic(carte.listen_buttons["legere"])
            self.assertTrue(_attendre_les_fils(lambda: True))
            # Aucun rendu, aucune autre lecture : le moteur qui joue a reçu
            # les réglages de la proposition.
            self.assertEqual(rendus, [])
            self.assertEqual(len(self.lecteur.sources), 1)
            self.assertEqual(self.lecteur.joues, [])
            self.assertEqual(len(recus), 1)
            self.assertEqual(len(self._places_de(recus[-1])), 2)
            self.assertIn("répartition légère", self.messages[-1])
            self.assertIn("rien n'est changé", self.messages[-1])
            # Le projet n'a pas bougé.
            self.assertEqual(self._places(projet), {})
            # « Tel quel » rend ceux du projet.
            self._clic(carte.listen_buttons[""])
            self.assertEqual(recus[-1], projet.mix)
            self.assertIn("Tel quel", self.messages[-1])
            # « Avec… » de nouveau, puis un geste de console : c'est le
            # mixage du projet qui joue, le geste compris — la proposition
            # qu'on écoutait est lâchée.
            self._clic(carte.listen_buttons["large"])
            self.assertEqual(len(self._places_de(recus[-1])), 2)
            basse = next(t for t in projet.tracks if t.part == "Basse")
            curseur = page._strips[basse.uid].fader
            depart, course = curseur.y_of(0.0), curseur.travel()
            _tirer(curseur, 13, depart, depart + 0.10 * course)
            self.assertEqual(recus[-1], projet.mix)
            self.assertEqual(recus[-1].strips[basse.uid].gain, -4.0)
            self.assertEqual(rendus, [])
        self.assertTrue(self.lecteur.is_playing)

    @staticmethod
    def _places_de(mix) -> dict:
        return {numero: bande.pan for numero, bande in mix.strips.items()
                if bande.pan}

    def test_le_son_tire_change_avec_la_proposition(self):
        page = self._page()
        self._mixer(page)
        carte = self._carte(page, "place")
        self._ecoute(page)

        def ecart():
            """Ce qui distingue la gauche de la droite, sur une seconde."""
            self.lecteur.tirer(8192)        # le temps que le réglage glisse
            bloc = self.lecteur.tirer(44100).astype(np.float64)
            return float(np.sqrt(np.mean(np.square(bloc[:, 0] - bloc[:, 1]))))

        centre = ecart()
        self._clic(carte.listen_buttons["large"])
        self.assertGreater(ecart(), centre + 0.002)
        self._clic(carte.listen_buttons[""])
        self.assertAlmostEqual(ecart(), centre, delta=0.002)

    def test_garder_pendant_l_ecoute_ne_l_arrete_pas(self):
        page = self._page()
        projet = self._mixer(page)
        carte = self._carte(page, "place")
        moteur = self._ecoute(page)
        arrets = self.lecteur.arrets
        recus = []
        with self._espion(moteur, recus):
            self._clic(carte.keep_button)
        # La boucle ne se refait pas : le moteur a pris les réglages.
        self.assertFalse(page._relisten_timer.isActive())
        self.assertTrue(self.lecteur.is_playing)
        self.assertTrue(page._live_playing())
        self.assertEqual(len(self.lecteur.sources), 1)
        self.assertEqual(self.lecteur.arrets, arrets)
        # Le moteur joue le mixage du projet, proposition gardée.
        self.assertEqual(len(self._places(projet)), 2)
        self.assertEqual(recus[-1], projet.mix)
        # [Défaire] non plus n'arrête rien : mixer, c'est comparer.
        with self._espion(moteur, recus):
            self._clic(page._undo_button)
        self.assertTrue(self.lecteur.is_playing)
        self.assertEqual(self.lecteur.arrets, arrets)
        self.assertEqual(self._places_de(recus[-1]), {})

    def test_l_arret_rend_le_mixage_du_projet(self):
        page = self._page()
        projet = self._mixer(page)
        carte = self._carte(page, "place")
        moteur = self._ecoute(page)
        self._clic(carte.listen_buttons["legere"])
        self.assertIsNotNone(page._preview_mix)
        self._clic(page._stop_button)
        self.assertIsNone(page._preview_mix)
        # L'écoute suivante joue le mixage du projet.
        recus = []
        with self._espion(moteur, recus):
            self._clic(page._listen_song_button)
            self.assertTrue(_attendre_les_fils(
                lambda: len(self.lecteur.sources) >= 2))
        self.assertEqual(recus[-1], projet.mix)

    def test_une_autre_ecoute_lache_la_proposition(self):
        """« Avec… », puis une autre écoute — la section, le morceau
        entier — : c'est le mixage du projet qu'elle joue."""
        page = self._page()
        projet = self._mixer(page)
        carte = self._carte(page, "place")
        moteur = self._ecoute(page)
        recus = []
        with self._espion(moteur, recus):
            for bouton in (page._listen_song_button, page._whole_button):
                self._clic(carte.listen_buttons["large"])
                self.assertEqual(len(self._places_de(page._preview_mix)), 2)
                jouees = len(self.lecteur.sources)
                self._clic(bouton)
                self.assertIsNone(page._preview_mix)
                self.assertTrue(_attendre_les_fils(
                    lambda: len(self.lecteur.sources) > jouees),
                    "l'écoute n'est pas repartie")
                self.assertEqual(recus[-1], projet.mix)

    def test_c_est_voulu_lache_la_proposition_ecoutee(self):
        """« Avec… », puis « C'est voulu » : la carte s'en va, et le
        moteur rejoue le mixage du projet — pas la proposition écartée."""
        page = self._page()
        projet = self._mixer(page)
        carte = self._carte(page, "place")
        moteur = self._ecoute(page)
        arrets = self.lecteur.arrets
        recus = []
        with self._espion(moteur, recus):
            self._clic(carte.listen_buttons["large"])
            self.assertEqual(len(self._places_de(recus[-1])), 2)
            self._clic(carte.meant_button)
        self.assertIsNone(page._preview_mix)
        self.assertEqual(recus[-1], projet.mix)
        self.assertEqual(self._places_de(recus[-1]), {})
        # L'écoute continue : rien ne s'entend autrement que le projet.
        self.assertTrue(self.lecteur.is_playing)
        self.assertEqual(self.lecteur.arrets, arrets)

    def test_ecouter_une_proposition_quand_rien_ne_joue(self):
        """Rien ne joue : « Avec… » lance la section la plus pleine, les
        réglages de la proposition dans le moteur."""
        page = self._page()
        projet = self._mixer(page)
        carte = self._carte(page, "place")
        self._clic(carte.listen_buttons["legere"])
        self.assertTrue(_attendre_les_fils(
            lambda: len(self.lecteur.sources) >= 1),
            "le moteur n'a pas été joué")
        self.assertTrue(page._live_playing())
        self.assertEqual(page._heard[:2],
                         ("section", atelier_core().fullest_section(projet)))
        self.assertEqual(len(self._places_de(page._preview_mix)), 2)
        self.assertEqual(self._places(projet), {})
        # Le moteur joue bien la proposition : un geste d'écoute — une
        # piste isolée — la lui redonne, pas le mixage du projet.
        recus = []
        autre = next(t for t in projet.tracks if t.part == "Basse")
        with self._espion(page._engine, recus):
            self._clic(page._strips[autre.uid].solo_button)
        self.assertEqual(len(self._places_de(recus[-1])), 2)


class TestLaConsoleDeLAtelier(AtelierCase):
    """L'étape Mixer : la console — une tranche par piste, les deux retours,
    la sortie ; à gauche, le spectre du mélange ou les boutons de la tranche
    choisie. Chaque geste règle le mixage du projet, et se défait."""

    def _console(self, page, **options):
        projet = self._composer(page, **options)
        self._onglet(page, 5)
        return projet

    @staticmethod
    def _partie(projet, partie):
        return next(t for t in projet.tracks if t.part == partie)

    def test_une_tranche_par_piste_deux_retours_et_la_sortie(self):
        from PyQt6.QtCore import QPoint

        from delugeapp.core import atelier
        from delugeapp.ui.widgets import console

        page = self._page()
        projet = self._console(page)
        self.assertEqual(list(page._strips), [t.uid for t in projet.tracks])
        for piste in projet.tracks:
            tranche = page._strips[piste.uid]
            self.assertIsInstance(tranche, console.ConsoleStrip)
            self.assertTrue(tranche.isVisibleTo(page))
            self.assertEqual(tranche.name(), atelier.track_label(piste))
            # Au neutre : 0 dB, au centre, rien vers la réverbération.
            self.assertEqual(tranche.fader.value(), 0.0)
            self.assertEqual(tranche.gain_text(), "0,0 dB")
            self.assertEqual(tranche.pan_knob.value(), 0.0)
            self.assertEqual(tranche.send_knob.value(), 0.0)
            self.assertTrue(tranche.fader.isEnabled())
        self.assertEqual(list(page._return_strips), ["reverb", "echo"])
        self.assertEqual([t.name() for t in page._return_strips.values()],
                         ["Réverb.", "Écho"])
        for retour in page._return_strips.values():
            self.assertTrue(retour.isVisibleTo(page))
            self.assertEqual(retour.level_text(), "0,0 dB")
        sortie = page._output_strip
        self.assertTrue(sortie.isVisibleTo(page))
        # Un morceau composé ici part avec douze décibels de marge.
        self.assertEqual(sortie.fader.value(), atelier.START_MARGIN_DB)
        self.assertEqual(sortie.gain_text(), "-12,0 dB")
        # Rien ne joue : aucun chiffre de niveau.
        self.assertEqual(sortie.loudness_text(), "— LUFS")
        self.assertFalse(page._mix_empty.isVisibleTo(page))
        # De gauche à droite : le volet, les pistes, les retours, la sortie.
        pieces = [page._mix_panes, *page._strips.values(),
                  *page._return_strips.values(), sortie]
        places = [p.mapTo(page, QPoint(0, 0)).x() for p in pieces]
        self.assertEqual(places, sorted(places))
        self.assertEqual(len(set(places)), len(places))
        # À gauche, le spectre d'abord ; ses deux volets ne paraissent qu'à
        # l'étape Mixer.
        self.assertTrue(page._spectrum_tab.isVisibleTo(page))
        self.assertTrue(page._strip_tab.isVisibleTo(page))
        self.assertTrue(page._spectrum_tab.isChecked())
        self.assertFalse(page._strip_tab.isChecked())
        self.assertTrue(page._spectrum.isVisibleTo(page))
        self.assertFalse(page._strip_pane.isVisibleTo(page))
        self._onglet(page, 3)
        self.assertFalse(page._spectrum_tab.isVisibleTo(page))
        self.assertFalse(page._strip_tab.isVisibleTo(page))

    def test_tirer_un_curseur_regle_le_mixage_et_se_defait_d_un_pas(self):
        from unittest import mock

        from delugeapp.core import mixer
        from delugeapp.ui.pages import atelier as module
        from delugeapp.ui.widgets import console

        page = self._page()
        projet = self._console(page)
        basse = self._partie(projet, "Basse")
        tranche = page._strips[basse.uid]
        curseur = tranche.fader
        depart, course = curseur.y_of(0.0), curseur.travel()
        self.assertGreater(course, 20)
        # Un dixième de la course vers le bas, en deux mouvements — et trois
        # secondes de pause entre eux, la main sur le curseur : un geste.
        heure = [1000.0]
        with mock.patch.object(module.time, "monotonic", lambda: heure[0]):
            _souris(curseur, QEvent.Type.MouseButtonPress, 13, depart)
            _souris(curseur, QEvent.Type.MouseMove, 13,
                    depart + 0.05 * course)
            self.assertEqual(projet.mix.strips[basse.uid].gain, -2.0)
            heure[0] += 3.0
            _souris(curseur, QEvent.Type.MouseMove, 13,
                    depart + 0.10 * course)
            _souris(curseur, QEvent.Type.MouseButtonRelease, 13,
                    depart + 0.10 * course)
        self.assertEqual(round(console.fader_db(0.65), 1), -4.0)
        self.assertEqual(projet.mix.strips[basse.uid].gain, -4.0)
        self.assertEqual(tranche.gain_text(), "-4,0 dB")
        self.assertIn("niveau de la piste", page._undo_button.toolTip())
        self._clic(page._undo_button)
        # Un seul pas : la tranche est au neutre, pas à mi-chemin.
        self.assertEqual(
            page._project.mix.strips.get(basse.uid, mixer.Strip()),
            mixer.Strip())
        self.assertEqual(tranche.fader.value(), 0.0)
        self.assertEqual(tranche.gain_text(), "0,0 dB")
        # Les pistes n'ont pas changé : la tranche est restée la même.
        self.assertIs(page._strips[basse.uid], tranche)
        self._clic(page._redo_button)
        self.assertEqual(page._project.mix.strips[basse.uid].gain, -4.0)
        self.assertEqual(tranche.fader.value(), -4.0)
        # Le curseur repris après l'avoir lâché : un autre geste, même dans
        # la seconde.
        depart = curseur.y_of(-4.0)
        _tirer(curseur, 13, depart, depart + 0.05 * course)
        self.assertEqual(page._project.mix.strips[basse.uid].gain, -6.0)
        self._clic(page._undo_button)
        self.assertEqual(page._project.mix.strips[basse.uid].gain, -4.0)

    def test_tenir_un_reglage_n_est_qu_un_geste(self):
        """Tant que la souris tient un curseur ou un bouton — d'une tranche,
        du volet, d'un retour, de la sortie —, ce qu'elle en fait n'est
        qu'un geste, quelle que soit sa durée ; lâché, le temps sépare de
        nouveau les gestes."""
        from unittest import mock

        from delugeapp.ui.pages import atelier as module

        page = self._page()
        projet = self._console(page)
        basse = self._partie(projet, "Basse")
        tranche = page._strips[basse.uid]
        self._clic(tranche.name_label)
        pieces = (tranche.fader, tranche.pan_knob, tranche.send_knob,
                  page._strip_knobs["low"],
                  page._return_strips["reverb"].fader,
                  page._return_strips["echo"].fader,
                  page._output_strip.fader)
        heure = [1000.0]
        with mock.patch.object(module.time, "monotonic", lambda: heure[0]):
            for rang, piece in enumerate(pieces):
                avant, valeur = len(page._undo_stack), piece.value()
                centre = piece.rect().center()
                x, y = centre.x(), centre.y()
                _souris(piece, QEvent.Type.MouseButtonPress, x, y)
                for pas in (6, 12, 18):
                    heure[0] += 3.0
                    _souris(piece, QEvent.Type.MouseMove, x, y - pas)
                _souris(piece, QEvent.Type.MouseButtonRelease, x, y - 18)
                self.assertGreater(piece.value(), valeur, "pièce %d" % rang)
                self.assertEqual(len(page._undo_stack), avant + 1,
                                 "pièce %d" % rang)
                # Reprise aussitôt : un autre geste, même dans la seconde.
                heure[0] += 0.2
                _souris(piece, QEvent.Type.MouseButtonPress, x, y)
                _souris(piece, QEvent.Type.MouseMove, x, y + 6)
                _souris(piece, QEvent.Type.MouseButtonRelease, x, y + 6)
                self.assertEqual(len(page._undo_stack), avant + 2,
                                 "pièce %d reprise" % rang)
                # Lâchée, le temps sépare de nouveau les gestes : deux crans
                # de molette, sur une autre pièce, à trois secondes l'un de
                # l'autre.
                temoin = page._output_strip.fader \
                    if piece is not page._output_strip.fader \
                    else tranche.fader
                _molette(temoin, -1)
                heure[0] += 3.0
                _molette(temoin, -1)
                self.assertEqual(len(page._undo_stack), avant + 4,
                                 "pièce %d lâchée" % rang)
                heure[0] += 3.0
            reglee = projet.mix.strips[basse.uid]
            self.assertEqual((reglee.pan, reglee.reverb, reglee.low),
                             (0.15, 0.1, 2.0))
            # Trois crans coup sur coup : un seul.
            avant = len(page._undo_stack)
            for _ in range(3):
                heure[0] += 0.2
                _molette(page._output_strip.fader, -1)
            self.assertEqual(len(page._undo_stack), avant + 1)

    def test_une_console_refaite_ne_garde_pas_la_main(self):
        """Une tranche qu'on tenait quand ses pistes ont changé — un
        [Défaire] au clavier, la souris enfoncée — n'est plus là pour dire
        qu'on la lâche : les gestes suivants restent des gestes."""
        from unittest import mock

        from delugeapp.ui.pages import atelier as module

        page = self._page()
        projet = self._console(page)
        curseur = page._strips[projet.tracks[0].uid].fader
        centre = curseur.rect().center()
        _souris(curseur, QEvent.Type.MouseButtonPress, centre.x(),
                centre.y())
        self._clic(page._add_track_button)
        heure = [2000.0]
        with mock.patch.object(module.time, "monotonic", lambda: heure[0]):
            avant = len(page._undo_stack)
            _molette(page._output_strip.fader, -1)
            heure[0] += 3.0
            _molette(page._output_strip.fader, -1)
            self.assertEqual(len(page._undo_stack), avant + 2)

    def test_chaque_reglage_est_un_geste_a_defaire(self):
        from delugeapp.core import mixer

        page = self._page()
        projet = self._console(page)
        basse = self._partie(projet, "Basse")
        accords = self._partie(projet, "Accords")
        _molette(page._strips[basse.uid].fader, -2)       # -1,0 dB
        _molette(page._strips[basse.uid].fader, -2)       # le même geste
        _molette(page._strips[basse.uid].fader, -2)       # toujours
        _molette(page._strips[accords.uid].fader, -4)     # un autre
        _molette(page._strips[accords.uid].pan_knob, 4)   # un autre encore
        mix = projet.mix
        self.assertEqual((mix.strips[basse.uid].gain,
                          mix.strips[accords.uid].gain,
                          mix.strips[accords.uid].pan), (-3.0, -2.0, 0.2))
        self.assertIn("place de la piste", page._undo_button.toolTip())
        self._clic(page._undo_button)
        mix = page._project.mix
        self.assertEqual((mix.strips[accords.uid].gain,
                          mix.strips[accords.uid].pan), (-2.0, 0.0))
        self.assertEqual(page._strips[accords.uid].pan_knob.value(), 0.0)
        self.assertIn("niveau de la piste", page._undo_button.toolTip())
        self._clic(page._undo_button)
        mix = page._project.mix
        self.assertEqual(mix.strips.get(accords.uid, mixer.Strip()),
                         mixer.Strip())
        self.assertEqual(mix.strips[basse.uid].gain, -3.0)
        # Les trois crans de la basse, d'un coup.
        self._clic(page._undo_button)
        self.assertEqual(
            page._project.mix.strips.get(basse.uid, mixer.Strip()),
            mixer.Strip())
        self.assertEqual(page._strips[basse.uid].fader.value(), 0.0)
        # Un geste de console compte : le morceau n'est plus un simple
        # modèle, et son brouillon suivra.
        _molette(page._strips[basse.uid].fader, -2)
        self.assertTrue(page._draft_timer.isActive())

    def test_un_clic_sur_le_nom_ouvre_le_volet_tranche(self):
        from delugeapp.core import atelier

        page = self._page()
        projet = self._console(page)
        accords = self._partie(projet, "Accords")
        basse = self._partie(projet, "Basse")
        tranche = page._strips[accords.uid]
        self.assertNotEqual(page._uid, accords.uid)
        self.assertFalse(tranche.chosen())
        self._clic(tranche.name_label)
        # Elle devient la piste choisie — celle de la grille aussi.
        self.assertEqual(page._uid, accords.uid)
        self.assertEqual(page._matrix.track(), accords.uid)
        self.assertTrue(page._strip_tab.isChecked())
        self.assertFalse(page._spectrum_tab.isChecked())
        self.assertTrue(page._strip_pane.isVisibleTo(page))
        self.assertFalse(page._spectrum.isVisibleTo(page))
        self.assertEqual(page._strip_title.text(),
                         atelier.track_label(accords))
        self.assertEqual(page._strip_pane.subject(), "strip")
        self.assertEqual([uid for uid, t in page._strips.items()
                          if t.chosen()], [accords.uid])
        # Le spectre passe sa piste devant les autres.
        self.assertEqual(page._spectrum._chosen, accords.uid)
        # Choisir une piste dans la grille change la tranche du volet.
        self._piste(page, "Basse")
        self.assertEqual(page._strip_title.text(), atelier.track_label(basse))
        self.assertEqual([uid for uid, t in page._strips.items()
                          if t.chosen()], [basse.uid])
        # [Spectre] ramène le spectre, [Tranche] la tranche.
        self._clic(page._spectrum_tab)
        self.assertTrue(page._spectrum.isVisibleTo(page))
        self.assertFalse(page._strip_pane.isVisibleTo(page))
        self.assertTrue(page._spectrum_tab.isChecked())
        self.assertFalse(page._strip_tab.isChecked())
        self._clic(page._strip_tab)
        self.assertTrue(page._strip_pane.isVisibleTo(page))
        self.assertTrue(page._strip_tab.isChecked())
        self.assertFalse(page._spectrum_tab.isChecked())

    def test_les_boutons_du_volet_reglent_la_tranche_choisie(self):
        page = self._page()
        projet = self._console(page)
        basse = self._partie(projet, "Basse")
        accords = self._partie(projet, "Accords")
        tranche = page._strips[basse.uid]
        self._clic(tranche.name_label)
        boutons = page._strip_knobs
        self.assertIs(boutons, page._strip_pane.knobs)
        _molette(boutons["low_cut"], 4)
        _molette(boutons["low"], 2)
        _molette(boutons["mid"], -3)
        _molette(boutons["high"], 1)
        _molette(boutons["comp"], 6)
        _molette(boutons["duck"], 10)
        _molette(boutons["reverb"], 5)
        _molette(boutons["echo"], 3)
        _molette(boutons["pan"], -4)
        reglee = projet.mix.strips[basse.uid]
        self.assertEqual(
            (reglee.low_cut, reglee.low, reglee.mid, reglee.high, reglee.comp,
             reglee.duck, reglee.reverb, reglee.echo, reglee.pan),
            (40.0, 1.0, -1.5, 0.5, 0.3, 0.5, 0.25, 0.15, -0.2))
        self.assertEqual(reglee.gain, 0.0)
        self.assertEqual(
            [boutons[cle].text() for cle in ("low_cut", "low", "comp",
                                             "duck", "pan")],
            ["40 Hz", "+1,0 dB", "30 %", "-6,0 dB", "G 20 %"])
        # Neuf réglages, neuf gestes — chacun porte son nom pour [Défaire].
        self.assertEqual(
            [geste for geste, _projet, _vue in page._undo_stack[-9:]],
            ["passe-haut", "égaliseur", "égaliseur", "égaliseur",
             "compression", "pompe", "envoi vers la réverbération",
             "envoi vers l'écho", "place de la piste"])
        # La tranche le montre : ses deux boutons sont ceux du volet.
        self.assertEqual(tranche.pan_knob.value(), -0.2)
        self.assertEqual(tranche.send_knob.value(), 0.25)
        # Et l'inverse : le bouton de la tranche règle celui du volet.
        _molette(tranche.send_knob, 1)
        self.assertEqual(projet.mix.strips[basse.uid].reverb, 0.3)
        self.assertEqual(boutons["reverb"].value(), 0.3)
        self.assertEqual(boutons["reverb"].text(), "30 %")
        # Une autre piste choisie : le volet montre ses réglages à elle.
        self._clic(page._strips[accords.uid].name_label)
        self.assertEqual(boutons["low"].value(), 0.0)
        self.assertEqual(boutons["low_cut"].text(), "éteint")
        _molette(boutons["high"], -2)
        self.assertEqual(projet.mix.strips[accords.uid].high, -1.0)
        # Rien de la basse n'a bougé.
        self.assertEqual(projet.mix.strips[basse.uid].high, 0.5)
        self.assertEqual(projet.mix.strips[basse.uid].low, 1.0)

    def test_les_retours_et_la_sortie_se_reglent(self):
        from delugeapp.core import atelier

        page = self._page()
        projet = self._console(page)
        self._avance(page)
        reverb = page._return_strips["reverb"]
        echo = page._return_strips["echo"]
        _molette(reverb.fader, -6)
        self.assertEqual(projet.mix.space.reverb_level, -3.0)
        self.assertEqual(reverb.level_text(), "-3,0 dB")
        _molette(echo.fader, 2)
        self.assertEqual(projet.mix.space.echo_level, 1.0)
        self.assertEqual(projet.mix.space.reverb_level, -3.0)
        # Un clic sur le nom d'un retour montre ses réglages.
        self._clic(reverb.name_label)
        self.assertTrue(page._strip_pane.isVisibleTo(page))
        self.assertTrue(page._strip_tab.isChecked())
        self.assertEqual(page._strip_title.text(), "Réverb.")
        self.assertTrue(reverb.chosen())
        self.assertFalse(echo.chosen())
        self.assertFalse(any(t.chosen() for t in page._strips.values()))
        self.assertEqual(page._strip_pane.shown_keys(),
                         ["reverb_size", "reverb_tone"])
        _molette(page._strip_knobs["reverb_size"], 2)
        self.assertEqual(projet.mix.space.reverb_size, 0.6)
        _molette(page._strip_knobs["reverb_tone"], -2)
        self.assertEqual(projet.mix.space.reverb_tone, 0.4)
        self._clic(echo.name_label)
        self.assertEqual(page._strip_title.text(), "Écho")
        self.assertTrue(echo.chosen())
        self.assertFalse(reverb.chosen())
        _molette(page._strip_knobs["echo_time"], -1)
        self.assertEqual(projet.mix.space.echo_time, "1/8")
        _molette(page._strip_knobs["echo_feedback"], 1)
        self.assertEqual(projet.mix.space.echo_feedback, 0.4)
        # Aucune tranche de piste n'en a rien su.
        self.assertEqual(projet.mix.strips, {})
        # La marge de la sortie.
        sortie = page._output_strip
        _molette(sortie.fader, 4)
        self.assertEqual(projet.mix.master.gain, -10.0)
        self.assertEqual(sortie.gain_text(), "-10,0 dB")
        self.assertIn("marge", page._undo_button.toolTip())
        self.assertEqual(
            [geste for geste, _projet, _vue in page._undo_stack[-7:]],
            ["niveau de la réverbération", "niveau de l'écho",
             "réverbération", "réverbération", "écho", "écho",
             "marge de la sortie"])
        self._clic(page._undo_button)
        self.assertEqual(page._project.mix.master.gain,
                         atelier.START_MARGIN_DB)
        self.assertEqual(sortie.fader.value(), atelier.START_MARGIN_DB)
        self.assertEqual(page._project.mix.space.echo_feedback, 0.4)
        # Défaire ne quitte pas le retour qu'on réglait.
        self.assertEqual(page._strip_title.text(), "Écho")
        self.assertEqual(page._strip_knobs["echo_feedback"].text(), "40 %")
        # Choisir une piste rend le volet à la piste.
        basse = self._piste(page, "Basse")
        self.assertEqual(page._strip_title.text(), atelier.track_label(basse))
        self.assertEqual(page._strip_pane.subject(), "strip")
        self.assertFalse(echo.chosen())
        # La piste déjà choisie, cliquée sur sa tranche : de même.
        self._clic(echo.name_label)
        self._clic(page._strips[basse.uid].name_label)
        self.assertEqual(page._strip_title.text(), atelier.track_label(basse))
        # Une piste ajoutée pendant qu'on regardait un retour : le volet
        # est le sien.
        self._clic(reverb.name_label)
        self._clic(page._add_track_button)
        neuve = page._project.tracks[-1]
        self.assertEqual(page._strip_pane.subject(), "strip")
        self.assertEqual(page._strip_title.text(), atelier.track_label(neuve))

    def test_la_pompe_suit_la_batterie(self):
        page = self._page()
        projet = self._console(page)
        batterie = next(t for t in projet.tracks if t.is_drums)
        basse = self._partie(projet, "Basse")
        pompe = page._strip_knobs["duck"]
        self._clic(page._strips[basse.uid].name_label)
        self.assertTrue(pompe.isEnabled())
        # La batterie commande la pompe des autres : la sienne ne se règle
        # pas, et le dit.
        self._clic(page._strips[batterie.uid].name_label)
        self.assertFalse(pompe.isEnabled())
        self.assertIn("commande la pompe", pompe.toolTip())
        # Sans batterie, la pompe n'a rien à suivre.
        self._clic(page._remove_track_button)
        self.assertFalse(any(t.is_drums for t in page._project.tracks))
        self._clic(page._strips[basse.uid].name_label)
        self.assertFalse(pompe.isEnabled())
        self.assertIn("pas de batterie", pompe.toolTip())
        _molette(pompe, 4)
        self.assertEqual(page._project.mix.strips, {})
        # [Défaire] rend la batterie, et la pompe à la basse.
        self._clic(page._undo_button)
        self._clic(page._strips[basse.uid].name_label)
        self.assertTrue(pompe.isEnabled())
        _molette(pompe, 4)
        self.assertEqual(page._project.mix.strips[basse.uid].duck, 0.2)

    def test_m_et_s_d_une_tranche(self):
        page = self._page()
        projet = self._console(page)
        accords = self._partie(projet, "Accords")
        tranche = page._strips[accords.uid]
        self._clic(tranche.mute_button)
        self.assertEqual(page._muted, {accords.uid})
        self.assertFalse(page._matrix.audible(accords.uid))
        self.assertTrue(page._strips[accords.uid].mute_button.isChecked())
        self._clic(page._strips[accords.uid].mute_button)
        self.assertEqual(page._muted, set())
        self.assertFalse(page._strips[accords.uid].mute_button.isChecked())
        self._clic(page._strips[accords.uid].solo_button)
        self.assertEqual(page._solo, accords.uid)
        self.assertTrue(page._strips[accords.uid].solo_button.isChecked())
        autre = next(t for t in projet.tracks if t.uid != accords.uid)
        self.assertFalse(page._strips[autre.uid].solo_button.isChecked())
        # La grille et la console ne font qu'un : S, dans la grille, lève le
        # solo, et la tranche le montre.
        from PyQt6.QtTest import QTest

        rang = projet.index_of(accords.uid)
        QTest.mouseClick(page._matrix, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         page._matrix.solo_center(rang).toPoint())
        _APP.processEvents()
        self.assertIsNone(page._solo)
        self.assertFalse(page._strips[accords.uid].solo_button.isChecked())
        # Muette ou seule : pour l'oreille, pas pour le mixage du projet.
        self.assertEqual(projet.mix.strips, {})
        self.assertEqual(page._undo_stack[-1][0], "composition du morceau")

    def test_retirer_une_piste_retire_sa_tranche_et_son_mixage(self):
        page = self._page()
        projet = self._console(page)
        nombre = len(projet.tracks)
        partie = projet.tracks[-1]
        coupee = projet.tracks[0]
        self._clic(page._strips[coupee.uid].mute_button)
        self._clic(page._strips[partie.uid].name_label)
        _molette(page._strips[partie.uid].fader, -12)
        self.assertEqual(projet.mix.strips[partie.uid].gain, -6.0)
        self._clic(page._remove_track_button)
        self.assertEqual(len(page._strips), nombre - 1)
        # Les tranches refaites disent toujours ce qui s'entend.
        self.assertTrue(page._strips[coupee.uid].mute_button.isChecked())
        self.assertNotIn(partie.uid, page._strips)
        self.assertNotIn(partie.uid, page._project.mix.strips)
        self.assertEqual(list(page._strips),
                         [t.uid for t in page._project.tracks])
        # Une piste ajoutée ensuite part au neutre.
        self._clic(page._add_track_button)
        self.assertEqual(len(page._strips), nombre)
        neuve = page._project.tracks[-1]
        self.assertEqual(list(page._strips),
                         [t.uid for t in page._project.tracks])
        self.assertEqual(page._strips[neuve.uid].fader.value(), 0.0)
        # Elle est la piste choisie : le volet Tranche est le sien.
        self.assertTrue(page._strips[neuve.uid].chosen())

    def test_un_projet_sans_piste_le_dit(self):
        page = self._page()
        projet = self._console(page)
        self.assertFalse(page._mix_empty.isVisibleTo(page))
        for _ in list(projet.tracks):
            self._clic(page._remove_track_button)
        self.assertEqual(page._strips, {})
        self.assertTrue(page._mix_empty.isVisibleTo(page))
        self.assertIn("Aucune piste", page._mix_empty.text())
        # Les retours et la sortie restent ; le volet Tranche n'a rien à
        # régler, et le dit.
        self.assertTrue(page._output_strip.isVisibleTo(page))
        self._clic(page._strip_tab)
        self.assertEqual(page._strip_pane.shown_keys(), [])
        self.assertEqual(page._strip_title.text(), "Aucune piste choisie")
        self.assertTrue(page._strip_pane.hint_label.isVisibleTo(page))
        # Rien ne lève : la sortie se règle encore.
        _molette(page._output_strip.fader, 2)
        self.assertEqual(page._project.mix.master.gain, -11.0)
        self._clic(page._add_track_button)
        self.assertFalse(page._mix_empty.isVisibleTo(page))
        self.assertEqual(len(page._strips), 1)
        self.assertEqual(page._strip_pane.subject(), "strip")

    def test_une_piste_midi_se_mixe_comme_les_autres(self):
        """Plus aucune tranche verrouillée : une piste MIDI s'écoute avec
        un son du style, et se mixe — sur l'ordinateur."""
        page = self._page()
        projet = self._console(page, basse_midi=True)
        basse = self._partie(projet, "Basse")
        self.assertEqual(basse.kind, "midi")
        tranche = page._strips[basse.uid]
        self.assertTrue(tranche.fader.isEnabled())
        _molette(tranche.fader, -4)
        self.assertEqual(projet.mix.strips[basse.uid].gain, -2.0)
        self._clic(tranche.mute_button)
        self.assertEqual(page._muted, {basse.uid})

    def test_une_piste_venue_du_deluge_se_mixe(self):
        """Un morceau de la carte : sa console part au neutre — il sonne
        comme la machine le joue — et se règle comme une autre."""
        page = self._page()
        self.assertTrue(page.open_song("SONGS/M.XML"))
        self._onglet(page, 5)
        ((uid, tranche),) = page._strips.items()
        self.assertIsNotNone(page._project.track(uid).existing)
        self.assertTrue(tranche.fader.isEnabled())
        self.assertEqual(page._output_strip.fader.value(), 0.0)
        self.assertEqual(page._output_strip.gain_text(), "0,0 dB")
        _molette(tranche.fader, -2)
        self.assertEqual(page._project.mix.strips[uid].gain, -1.0)
        self.assertEqual(tranche.gain_text(), "-1,0 dB")

    def test_le_mixage_survit_au_brouillon(self):
        from delugeapp.ui.pages.atelier import AtelierPage

        page = self._page()
        projet = self._console(page)
        basse = self._partie(projet, "Basse")
        _molette(page._strips[basse.uid].fader, -6)
        _molette(page._strips[basse.uid].send_knob, 4)
        _molette(page._return_strips["reverb"].fader, -4)
        _molette(page._output_strip.fader, 6)
        page.save_draft()

        seconde = self.open(AtelierPage)
        self._onglet(seconde, 5)
        tranche = seconde._strips[basse.uid]
        self.assertEqual(tranche.fader.value(), -3.0)
        self.assertEqual(tranche.gain_text(), "-3,0 dB")
        self.assertEqual(tranche.send_knob.value(), 0.2)
        self.assertEqual(seconde._return_strips["reverb"].level_text(),
                         "-2,0 dB")
        self.assertEqual(seconde._output_strip.gain_text(), "-9,0 dB")

    def test_le_mode_avance_ouvre_les_reglages_fins(self):
        page = self._page()
        projet = self._console(page)
        basse = self._partie(projet, "Basse")
        self._clic(page._strips[basse.uid].name_label)
        frequence = page._strip_knobs["mid_freq"]
        self.assertFalse(frequence.isVisibleTo(page))
        # Au niveau simple, un retour dit ce qu'il est : il n'a que son
        # curseur.
        self._clic(page._return_strips["reverb"].name_label)
        self.assertEqual(page._strip_pane.shown_keys(), [])
        self.assertTrue(page._strip_pane.hint_label.isVisibleTo(page))
        self.assertIn("réverbération", page._strip_pane.hint_label.text())
        self._clic(page._return_strips["echo"].name_label)
        self.assertIn("répétitions", page._strip_pane.hint_label.text())
        self._avance(page)
        self.assertEqual(page._strip_pane.shown_keys(),
                         ["echo_time", "echo_feedback"])
        self._clic(page._strips[basse.uid].name_label)
        self.assertTrue(frequence.isVisibleTo(page))
        self.assertFalse(page._strip_pane.hint_label.isVisibleTo(page))
        _molette(frequence, 10)
        self.assertEqual(projet.mix.strips[basse.uid].mid_freq, 1500.0)
        self.assertEqual(frequence.text(), "1500 Hz")

    def test_dans_une_fenetre_basse_la_console_reste_a_portee(self):
        """Vu à 980 × 640 : la page n'a que 560 px de haut. Les tranches se
        serrent — elles perdent leurs deux boutons, que le volet Tranche
        garde — ; le curseur, les vumètres, M et S restent en vue."""
        page = self._page()
        projet = self._console(page)
        page.resize(1000, 760)
        _APP.processEvents()
        uid = projet.tracks[0].uid
        tranche = page._strips[uid]
        self.assertTrue(tranche.pan_knob.isVisibleTo(page))
        self.assertTrue(tranche.send_knob.isVisibleTo(page))
        page.resize(1000, 560)
        _APP.processEvents()
        self.assertFalse(tranche.pan_knob.isVisibleTo(page))
        self.assertFalse(tranche.send_knob.isVisibleTo(page))
        sortie = page._output_strip
        for piece in (tranche.name_label, tranche.fader, tranche.meter,
                      tranche.mute_button, tranche.solo_button,
                      sortie.fader, sortie.meter):
            vu = piece.visibleRegion().boundingRect()
            self.assertEqual((vu.width(), vu.height()),
                             (piece.width(), piece.height()),
                             "une pièce de la console est sous le bord")
        self.assertGreaterEqual(tranche.fader.height(), 46)
        self._clic(tranche.mute_button)
        self.assertEqual(page._muted, {uid})
        # Le volet Tranche garde la place et l'envoi de la piste.
        self._clic(tranche.name_label)
        for cle in ("pan", "reverb"):
            bouton = page._strip_knobs[cle]
            vu = bouton.visibleRegion().boundingRect()
            self.assertEqual((vu.width(), vu.height()),
                             (bouton.width(), bouton.height()), cle)
        # Une piste ajoutée dans la fenêtre basse naît serrée.
        self._clic(page._add_track_button)
        neuve = page._strips[page._project.tracks[-1].uid]
        self.assertFalse(neuve.pan_knob.isVisibleTo(page))
        self.assertFalse(page._strips[uid].pan_knob.isVisibleTo(page))
        page.resize(1000, 760)
        _APP.processEvents()
        self.assertTrue(page._strips[uid].pan_knob.isVisibleTo(page))
        self.assertTrue(neuve.pan_knob.isVisibleTo(page))

    def test_une_console_haute_montre_le_spectre_et_la_tranche_ensemble(self):
        """Vu à la taille de son écran, 2 048 × 1 232 : une console de
        620 px de haut, et le volet réduit à un coin. Haute, elle montre le
        spectre et la tranche choisie l'un sous l'autre ; large, elle donne
        au spectre la place dont les tranches n'ont pas besoin."""
        from PyQt6.QtCore import QPoint

        from delugeapp.core import atelier
        from delugeapp.ui.pages import atelier as module
        from delugeapp.ui.widgets import console

        page = self._page()
        projet = self._console(page)
        etroit = console.StripPane.LARGEUR
        # Sous la police des essais — 11 px par lettre —, l'en-tête du plan
        # de travail tiendrait la page à plus de 900 px (554 à l'écran, pour
        # 696 dans la plus petite fenêtre). Comme la fenêtre, qui fixe sa
        # propre taille minimale, la page s'en affranchit.
        page.setMinimumWidth(1)
        page.resize(800, 700)
        _APP.processEvents()
        self.assertEqual(page.width(), 800)
        self.assertLess(page._mix_host.height(), module.MIX_BOTH_OVER)
        self.assertEqual(page._mix_panes.width(), etroit)
        page.resize(1500, 1150)
        _APP.processEvents()
        self.assertGreaterEqual(page._mix_host.height(), module.MIX_BOTH_OVER)
        self.assertTrue(page._spectrum.isVisibleTo(page))
        self.assertTrue(page._strip_pane.isVisibleTo(page))
        # Plus rien à choisir : les deux volets s'effacent.
        self.assertFalse(page._spectrum_tab.isVisibleTo(page))
        self.assertFalse(page._strip_tab.isVisibleTo(page))
        # Le spectre au-dessus, la tranche dessous — sans se recouvrir.
        haut = page._spectrum.mapTo(page, QPoint(0, 0)).y()
        bas = page._strip_pane.mapTo(page, QPoint(0, 0)).y()
        self.assertLessEqual(haut + page._spectrum.height(), bas)
        # Le spectre prend la hauteur ; la tranche, celle de ses boutons.
        self.assertGreaterEqual(page._spectrum.height(), 300)
        self.assertLessEqual(page._strip_pane.height(), 200)
        # Les retours restent près de la sortie : la place libre est entre
        # eux et les pistes.
        derniere = list(page._strips.values())[-1]
        retour = page._return_strips["reverb"]
        self.assertGreater(
            retour.mapTo(page, QPoint(0, 0)).x()
            - derniere.mapTo(page, QPoint(0, 0)).x() - derniere.width(), 40)
        # Le spectre prend la largeur que les tranches laissent, jusqu'à sa
        # borne — et les tranches ne défilent pas pour autant.
        self.assertEqual(page._mix_panes.width(), module.MIX_PANE_MAX)
        self.assertEqual(page._mix_scroll.horizontalScrollBar().maximum(), 0)
        # Un clic sur un nom choisit toujours la tranche du volet.
        basse = self._partie(projet, "Basse")
        self._clic(page._strips[basse.uid].name_label)
        self.assertEqual(page._strip_title.text(), atelier.track_label(basse))
        self.assertTrue(page._spectrum.isVisibleTo(page))
        self.assertTrue(page._strip_pane.isVisibleTo(page))
        # Une fenêtre moins large : le volet rend la place aux tranches.
        page.resize(1250, 1150)
        _APP.processEvents()
        self.assertGreater(page._mix_panes.width(), etroit)
        self.assertLess(page._mix_panes.width(), module.MIX_PANE_MAX)
        self.assertEqual(page._mix_scroll.horizontalScrollBar().maximum(), 0)
        # Une piste de plus : il en rend encore.
        large = page._mix_panes.width()
        self._clic(page._add_track_button)
        _APP.processEvents()
        self.assertLess(page._mix_panes.width(), large)
        self.assertEqual(page._mix_scroll.horizontalScrollBar().maximum(), 0)
        # La fenêtre redevenue basse : un volet à la fois — celui qu'on a
        # demandé en dernier, la tranche —, et ses deux boutons pour choisir.
        page.resize(800, 700)
        _APP.processEvents()
        self.assertLess(page._mix_host.height(), module.MIX_BOTH_OVER)
        self.assertTrue(page._strip_pane.isVisibleTo(page))
        self.assertFalse(page._spectrum.isVisibleTo(page))
        self.assertTrue(page._strip_tab.isVisibleTo(page))
        self.assertTrue(page._strip_tab.isChecked())
        self.assertEqual(page._mix_panes.width(), etroit)
        self._clic(page._spectrum_tab)
        self.assertTrue(page._spectrum.isVisibleTo(page))
        self.assertFalse(page._strip_pane.isVisibleTo(page))
        # Ailleurs qu'à l'étape Mixer, une console haute ne ramène pas ses
        # volets en tête du plan de travail.
        self._onglet(page, 3)
        page.resize(1500, 1150)
        _APP.processEvents()
        page.resize(1000, 700)
        _APP.processEvents()
        self.assertFalse(page._spectrum_tab.isVisibleTo(page))


def _morceau_court(page):
    """Ramène le morceau de la page à deux sections de deux mesures — une
    autre, puis la plus pleine — : le rendre entier reste l'affaire d'une
    seconde."""
    coeur = atelier_core()
    projet = page._project
    pleine = coeur.fullest_section(projet)
    projet.sections = [projet.sections[0 if pleine else 1],
                       projet.sections[pleine]]
    for section in projet.sections:
        section.bars = 2
    page._section = 0
    page._refresh()
    return projet


class TestLEtapeMasteriser(AtelierCase):
    """L'étape Masteriser : la destination du morceau, son niveau mesuré
    sur le morceau entier, l'équilibre de son spectre, et la sortie — sa
    couleur, son ton, sa colle, sa largeur, son niveau."""

    def _mastering(self, page):
        self._composer(page)
        projet = _morceau_court(page)
        self._onglet(page, 6)
        return projet

    def _mesuree(self, page):
        """Clique [Mesurer le morceau] et attend la mesure."""
        avant = page._song_measure
        self._clic(page._measure_button)
        self.assertTrue(_attendre_les_fils(
            lambda: page._song_measure is not None
            and page._song_measure is not avant
            and not page._loudness.stale()), "le morceau n'a pas été mesuré")
        return page._song_measure

    def test_avant_toute_mesure_l_ecran_dit_a_mesurer(self):
        page = self._page()
        self._mastering(page)
        lignes = page._loudness.text_lines()
        self.assertIn("à mesurer", lignes)
        # La cible se dit — c'est un réglage —, aucun chiffre mesuré.
        self.assertIn("cible -14 LUFS", lignes)
        self.assertFalse(any(c.isdigit() for ligne in lignes
                             if "cible" not in ligne for c in ligne), lignes)
        self.assertEqual([b.text() for b in page._target_buttons.values()],
                         ["Écoute en ligne -14", "Club -9", "Dynamique -18",
                          "Libre"])
        self.assertEqual([cle for cle, b in page._target_buttons.items()
                          if b.isChecked()], ["streaming"])
        for bouton in page._target_buttons.values():
            self.assertTrue(bouton.isVisibleTo(page))
            self.assertGreater(len(bouton.toolTip()), 30)
        self.assertIsNone(page._song_measure)
        self.assertEqual(page._balance.tracks(), [])
        self.assertTrue(page._balance.isVisibleTo(page))
        self.assertTrue(page._loudness.isVisibleTo(page))
        # La sortie : celle du Deluge, rien de poussé.
        self.assertTrue(page._colour_buttons[True].isChecked())
        self.assertEqual(page._master_knobs["drive"].text(), "0,0 dB")
        self.assertIs(page._master_knobs, page._master_pane.knobs)
        self.assertTrue(page._measure_button.isVisibleTo(page))
        self.assertTrue(page._measure_button.isEnabled())
        # La référence est un réglage du mode avancé.
        self.assertFalse(page._reference_button.isVisibleTo(page))
        self.assertFalse(page._reference_clear_button.isVisibleTo(page))
        # L'annonce d'avant ce chantier n'est plus là.
        self.assertFalse(hasattr(page, "_master_hint"))
        self.assertFalse(hasattr(page, "_master_next_button"))

    def test_mesurer_le_morceau_affiche_son_niveau(self):
        import math

        from delugeapp import i18n
        from delugeapp.core import mixer

        page = self._page()
        projet = self._mastering(page)
        mesure = self._mesuree(page)
        self.assertIsInstance(mesure, mixer.SongMeasure)
        self.assertTrue(math.isfinite(mesure.integrated))
        self.assertLessEqual(mesure.true_peak, projet.mix.master.ceiling + 0.05)
        lignes = page._loudness.text_lines()
        self.assertEqual(lignes[0],
                         "%s LUFS" % i18n.decimal(mesure.integrated, 1))
        self.assertIn("cible -14 LUFS", lignes)
        self.assertIn("crête vraie %s dB" % i18n.decimal(mesure.true_peak, 1),
                      lignes)
        self.assertFalse(page._loudness.stale())
        # Son spectre se trace : c'est la courbe 0.
        self.assertEqual(page._balance.tracks(), [0])
        self.assertIn(i18n.decimal(mesure.integrated, 1), self.messages[-1])
        self.assertIn("LUFS", self.messages[-1])
        # C'est la mesure du morceau entier, mixé par le moteur — les quatre
        # mesures de ses deux sections.
        coeur = atelier_core()
        passage = coeur.song_passage(projet)
        self.assertEqual(passage.bars, 4)
        attendue = mixer.measure_song(
            coeur.raw_tracks(passage, sd=self.sd), projet.mix, passage.bpm,
            source=passage.source)
        self.assertAlmostEqual(mesure.integrated, attendue.integrated,
                               places=3)
        self.assertAlmostEqual(mesure.seconds, attendue.seconds, places=3)

    def test_la_mesure_ne_refait_pas_les_pistes(self):
        from unittest import mock

        from delugeapp.core import render

        page = self._page()
        self._mastering(page)
        premiere = self._mesuree(page)
        with mock.patch.object(render, "render_parts",
                               wraps=render.render_parts) as rendus:
            seconde = self._mesuree(page)
            self.assertEqual(rendus.call_count, 0)
        self.assertEqual(seconde.integrated, premiere.integrated)

    def test_choisir_une_destination_change_la_cible(self):
        page = self._page()
        projet = self._mastering(page)
        self._mesuree(page)
        self._clic(page._target_buttons["club"])
        self.assertEqual(projet.mix.master.target, "club")
        self.assertEqual([cle for cle, b in page._target_buttons.items()
                          if b.isChecked()], ["club"])
        self.assertIn("cible -9 LUFS", page._loudness.text_lines())
        self.assertIn("destination", page._undo_button.toolTip())
        # Le son n'a pas changé : la mesure vaut encore, rien ne se relance.
        self.assertFalse(page._loudness.stale())
        self.assertFalse(page._measure_timer.isActive())
        self._clic(page._target_buttons["libre"])
        self.assertEqual(projet.mix.master.target, "libre")
        self.assertIn("sans cible", page._loudness.text_lines())
        self._clic(page._target_buttons["dynamique"])
        self.assertIn("cible -18 LUFS", page._loudness.text_lines())
        # Cliquer la destination déjà choisie la laisse cochée, sans geste.
        gestes = len(page._undo_stack)
        self._clic(page._target_buttons["dynamique"])
        self.assertTrue(page._target_buttons["dynamique"].isChecked())
        self.assertEqual(len(page._undo_stack), gestes)
        self._clic(page._undo_button)
        self.assertEqual(page._project.mix.master.target, "libre")
        self.assertTrue(page._target_buttons["libre"].isChecked())

    def test_la_couleur_et_les_boutons_de_la_sortie(self):
        page = self._page()
        projet = self._mastering(page)
        sortie = projet.mix.master
        self._clic(page._colour_buttons[False])
        self.assertFalse(sortie.machine)
        self.assertTrue(page._colour_buttons[False].isChecked())
        self.assertFalse(page._colour_buttons[True].isChecked())
        self.assertIn("couleur", page._undo_button.toolTip())
        self._clic(page._colour_buttons[True])
        self.assertTrue(sortie.machine)
        boutons = page._master_knobs
        _molette(boutons["tone"], 4)
        _molette(boutons["glue"], 6)
        _molette(boutons["width"], -4)
        _molette(boutons["drive"], 5)
        self.assertEqual((sortie.tone, sortie.glue, sortie.width,
                          sortie.drive), (0.2, 0.3, 0.8, 2.5))
        self.assertEqual([boutons[cle].text()
                          for cle in ("tone", "glue", "width", "drive")],
                         ["brillant 20 %", "30 %", "80 %", "+2,5 dB"])
        self.assertEqual(
            [geste for geste, _projet, _vue in page._undo_stack[-6:]],
            ["couleur de la sortie", "couleur de la sortie",
             "ton de la sortie", "colle de la sortie",
             "largeur de la sortie", "niveau de la sortie"])
        # La marge de la console n'a pas bougé : ce sont d'autres réglages.
        self.assertEqual(sortie.gain, atelier_core().START_MARGIN_DB)
        self._clic(page._undo_button)
        self.assertEqual(page._project.mix.master.drive, 0.0)
        self.assertEqual(boutons["drive"].text(), "0,0 dB")
        # Le brouillon garde la sortie.
        from delugeapp.ui.pages.atelier import AtelierPage

        page.save_draft()
        seconde = self.open(AtelierPage)
        self.addCleanup(_lacher_les_pistes, seconde)
        self._onglet(seconde, 6)
        self.assertEqual(seconde._master_knobs["tone"].text(),
                         "brillant 20 %")
        self.assertEqual(seconde._master_knobs["width"].value(), 0.8)

    def test_tenir_un_bouton_de_la_sortie_n_est_qu_un_geste(self):
        from unittest import mock

        from delugeapp.ui.pages import atelier as module

        page = self._page()
        projet = self._mastering(page)
        bouton = page._master_knobs["glue"]
        centre = bouton.rect().center()
        heure = [3000.0]
        with mock.patch.object(module.time, "monotonic", lambda: heure[0]):
            avant = len(page._undo_stack)
            _souris(bouton, QEvent.Type.MouseButtonPress, centre.x(),
                    centre.y())
            for pas in (10, 20, 30):
                heure[0] += 3.0
                _souris(bouton, QEvent.Type.MouseMove, centre.x(),
                        centre.y() - pas)
            _souris(bouton, QEvent.Type.MouseButtonRelease, centre.x(),
                    centre.y() - 30)
            self.assertEqual(len(page._undo_stack), avant + 1)
            self.assertGreater(projet.mix.master.glue, 0.15)
            # Lâché : deux crans à trois secondes l'un de l'autre, deux
            # gestes.
            _molette(page._master_knobs["tone"], 1)
            heure[0] += 3.0
            _molette(page._master_knobs["tone"], 1)
            self.assertEqual(len(page._undo_stack), avant + 3)

    def test_un_bouton_tourne_perime_la_mesure_et_la_relance(self):
        from unittest import mock

        from delugeapp import i18n
        from delugeapp.core import render

        page = self._page()
        self._mastering(page)
        premiere = self._mesuree(page)
        self.assertEqual(page._measure_timer.interval(), 1000)
        self.assertTrue(page._measure_timer.isSingleShot())
        annonces = [m for m in self.messages if "Morceau mesuré" in m]
        self.assertEqual(len(annonces), 1)
        with mock.patch.object(render, "render_parts",
                               wraps=render.render_parts) as rendus:
            _molette(page._master_knobs["drive"], 6)
            # Les chiffres restent, dits périmés ; la mesure repartira
            # d'elle-même, une seconde après le dernier geste.
            self.assertTrue(page._loudness.stale())
            self.assertIn("à remesurer", page._loudness.text_lines())
            self.assertIs(page._song_measure, premiere)
            self.assertTrue(page._measure_timer.isActive())
            self.assertTrue(_attendre_les_fils(
                lambda: page._song_measure is not premiere
                and not page._loudness.stale()),
                "la mesure n'est pas repartie")
            self.assertEqual(rendus.call_count, 0)
        # Trois décibels poussés, trois décibels de niveau — la marge de
        # départ tient le limiteur loin.
        self.assertAlmostEqual(page._song_measure.integrated,
                               premiere.integrated + 3.0, delta=0.5)
        self.assertFalse(page._measure_timer.isActive())
        # Relancée d'elle-même, elle dit son résultat : la barre d'état ne
        # garde pas le niveau d'avant sous un écran qui dit le nouveau.
        annonces = [m for m in self.messages if "Morceau mesuré" in m]
        self.assertEqual(len(annonces), 2)
        self.assertIn(i18n.decimal(page._song_measure.integrated, 1),
                      annonces[-1])
        self.assertIs(self.messages[-1], annonces[-1])
        # [Défaire] rend le niveau, et la mesure repart encore.
        seconde = page._song_measure
        self._clic(page._undo_button)
        self.assertTrue(page._loudness.stale())
        self.assertTrue(_attendre_les_fils(
            lambda: page._song_measure is not seconde
            and not page._loudness.stale()))
        self.assertAlmostEqual(page._song_measure.integrated,
                               premiere.integrated, delta=0.05)

    def test_le_limiteur_qui_travaille_se_lit_a_la_mesure(self):
        from delugeapp import i18n

        page = self._page()
        self._mastering(page)
        premiere = self._mesuree(page)
        # La marge de départ tient le limiteur loin : rien à en dire.
        self.assertLess(premiere.limiter, 0.05)
        self.assertFalse(any("limiteur" in ligne
                             for ligne in page._loudness.text_lines()))
        # Poussé à fond, il retient — et la mesure le dit.
        _molette(page._master_knobs["drive"], 100)
        self.assertTrue(_attendre_les_fils(
            lambda: page._song_measure is not premiere
            and not page._loudness.stale()), "la mesure n'est pas repartie")
        poussee = page._song_measure
        self.assertGreater(poussee.limiter, 0.5)
        self.assertEqual(page._loudness.text_lines()[-1],
                         "limiteur -%s dB" % i18n.decimal(poussee.limiter, 1))

    def test_un_reglage_pendant_la_mesure_la_fait_repartir(self):
        """Un bouton tourné pendant que la mesure tourne : elle mesurait le
        morceau d'avant — son résultat est jeté, et elle repart
        d'elle-même."""
        page = self._page()
        self._mastering(page)
        temoin = self._mesuree(page)
        self._clic(page._measure_button)
        self.assertIsNotNone(page._measure_worker)
        _molette(page._master_knobs["drive"], 6)
        self.assertIsNone(page._measure_worker)
        self.assertTrue(page._measure_timer.isActive())
        self.assertTrue(_attendre_les_fils(
            lambda: page._song_measure is not temoin
            and not page._loudness.stale()), "la mesure n'est pas repartie")
        self.assertAlmostEqual(page._song_measure.integrated,
                               temoin.integrated + 3.0, delta=0.5)

    def test_une_retouche_pendant_la_mesure_la_fait_repartir(self):
        """Une piste retirée pendant que la mesure tourne : on l'avait
        demandée, elle repart d'elle-même — sur le morceau tel qu'il est
        devenu."""
        from delugeapp.core import mixer

        page = self._page()
        self._mastering(page)
        self._clic(page._measure_button)
        self.assertIsNotNone(page._measure_worker)
        self._clic(page._remove_track_button)
        self.assertIsNone(page._measure_worker)
        self.assertTrue(page._measure_timer.isActive())
        self.assertTrue(_attendre_les_fils(
            lambda: page._song_measure is not None),
            "la mesure n'est pas repartie")
        coeur = atelier_core()
        projet = page._project
        passage = coeur.song_passage(projet)
        attendue = mixer.measure_song(
            coeur.raw_tracks(passage, sd=self.sd), projet.mix, passage.bpm,
            source=passage.source)
        self.assertAlmostEqual(page._song_measure.integrated,
                               attendue.integrated, places=3)
        self.assertFalse(page._loudness.stale())

    def test_couper_une_piste_perime_la_mesure(self):
        """Une piste muette n'est pas dans le morceau mesuré : la couper ou
        la rendre périme la mesure — et la relance, à l'étape Masteriser.
        Le solo, lui, n'est que pour l'oreille."""
        from PyQt6.QtTest import QTest

        def touche(point):
            QTest.mouseClick(page._matrix, Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier, point.toPoint())
            _APP.processEvents()

        page = self._page()
        projet = self._mastering(page)
        entiere = self._mesuree(page)
        batterie = projet.tracks[0]
        self.assertTrue(batterie.is_drums)
        # Seule, puis rendue aux autres : la mesure vaut toujours.
        touche(page._matrix.solo_center(1))
        self.assertEqual(page._solo, projet.tracks[1].uid)
        touche(page._matrix.solo_center(1))
        self.assertIsNone(page._solo)
        self.assertFalse(page._loudness.stale())
        self.assertFalse(page._measure_timer.isActive())
        # Muette : la mesure est à refaire, et se refait.
        touche(page._matrix.mute_center(0))
        self.assertEqual(page._muted, {batterie.uid})
        self.assertTrue(page._loudness.stale())
        self.assertTrue(page._measure_timer.isActive())
        self.assertTrue(_attendre_les_fils(
            lambda: page._song_measure is not entiere
            and not page._loudness.stale()), "la mesure n'est pas repartie")
        sans = page._song_measure
        self.assertNotAlmostEqual(sans.integrated, entiere.integrated,
                                  places=1)
        # Rendue : le morceau entier, de nouveau.
        touche(page._matrix.mute_center(0))
        self.assertEqual(page._muted, set())
        self.assertTrue(page._loudness.stale())
        self.assertTrue(_attendre_les_fils(
            lambda: page._song_measure is not sans
            and not page._loudness.stale()))
        self.assertAlmostEqual(page._song_measure.integrated,
                               entiere.integrated, places=3)
        # À une autre étape, la mesure est périmée sans repartir.
        self._onglet(page, 5)
        self._clic(page._strips[batterie.uid].mute_button)
        self.assertTrue(page._loudness.stale())
        self.assertFalse(page._measure_timer.isActive())

    def test_une_retouche_perime_la_mesure_sans_la_relancer(self):
        page = self._page()
        self._mastering(page)
        premiere = self._mesuree(page)
        # Un son retouché : il faudrait refaire les pistes du morceau
        # entier — la mesure attend qu'on la demande.
        self._onglet(page, 1)
        page._volume.setValue(page._volume.value() - 5)
        self.assertTrue(page._loudness.stale())
        self.assertFalse(page._measure_timer.isActive())
        # Un geste de console, à l'étape Mixer : périmée, pas relancée.
        self._onglet(page, 5)
        _molette(page._output_strip.fader, -2)
        self.assertFalse(page._measure_timer.isActive())
        self._onglet(page, 6)
        self.assertIn("à remesurer", page._loudness.text_lines())
        self.assertIs(page._song_measure, premiere)
        seconde = self._mesuree(page)
        self.assertLess(seconde.integrated, premiere.integrated)
        self.assertNotIn("à remesurer", page._loudness.text_lines())
        # [Défaire] un geste qui n'est pas de la console — le curseur de la
        # sortie est rendu avec le reste — périme la mesure à son tour.
        self._onglet(page, 1)
        page._volume.setValue(page._volume.value() - 3)
        self._onglet(page, 6)
        self._mesuree(page)
        self._clic(page._undo_button)
        self.assertTrue(page._loudness.stale())
        self.assertFalse(page._measure_timer.isActive())

    def test_un_autre_morceau_n_a_pas_de_mesure(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        self._mastering(page)
        self._mesuree(page)
        self._onglet(page, 0)
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            self._clic(page._compose_button)
        self.assertIsNone(page._song_measure)
        self._onglet(page, 6)
        self.assertIn("à mesurer", page._loudness.text_lines())
        self.assertEqual(page._balance.tracks(), [])

    def test_rien_ne_sonne_se_dit_sans_lever(self):
        page = self._page()
        projet = self._mastering(page)
        # Toutes les pistes muettes : rien à mesurer, et l'écran le dit.
        for piste in projet.tracks:
            page._toggle_mute(piste.uid)
        self._clic(page._measure_button)
        self.assertTrue(_attendre_les_fils(
            lambda: any("Rien ne sonne" in m for m in self.messages)))
        self.assertIsNone(page._song_measure)
        self.assertIn("à mesurer", page._loudness.text_lines())
        # Plus aucune piste : de même, sans rien calculer.
        del self.messages[:]
        for _ in list(projet.tracks):
            self._clic(page._remove_track_button)
        self._clic(page._measure_button)
        self.assertTrue(_attendre_les_fils(
            lambda: any("Rien ne sonne" in m for m in self.messages)))
        self.assertIsNone(page._song_measure)

    def test_les_muettes_ne_sont_pas_mesurees_le_solo_ne_compte_pas(self):
        from delugeapp.core import mixer

        page = self._page()
        projet = self._mastering(page)
        entiere = self._mesuree(page)
        batterie = next(t for t in projet.tracks if t.is_drums)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        # Seule, la basse : le solo est pour l'oreille, la mesure n'en sait
        # rien.
        page._toggle_solo(basse.uid)
        self.assertEqual(self._mesuree(page).integrated, entiere.integrated)
        page._toggle_solo(basse.uid)
        # Muette, la batterie : le morceau exporté ne l'aura pas, la mesure
        # non plus.
        page._toggle_mute(batterie.uid)
        sans = self._mesuree(page)
        coeur = atelier_core()
        passage = coeur.song_passage(projet)
        attendue = mixer.measure_song(
            coeur.raw_tracks(passage, sd=self.sd), projet.mix, passage.bpm,
            audible={t.uid for t in projet.tracks} - {batterie.uid},
            source=passage.source)
        self.assertAlmostEqual(sans.integrated, attendue.integrated, places=3)
        self.assertNotAlmostEqual(sans.integrated, entiere.integrated,
                                  places=1)

    def test_un_morceau_de_reference_se_trace_a_cote(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        from delugeapp.core import wav

        page = self._page()
        projet = self._mastering(page)
        self._avance(page)
        self.assertTrue(page._reference_button.isVisibleTo(page))
        self.assertFalse(page._reference_clear_button.isVisibleTo(page))
        chemin = Path(self._tmp.name) / "reference.wav"
        son = (np.random.default_rng(4).standard_normal((3 * 44100, 2))
               * 0.1).astype(np.float32)
        wav.write(chemin, son, 44100, 16)
        with mock.patch.object(QFileDialog, "getOpenFileName",
                               return_value=(str(chemin), "")):
            self._clic(page._reference_button)
        self.assertTrue(_attendre_les_fils(
            lambda: page._reference is not None))
        self.assertEqual(projet.mix.master.reference, str(chemin))
        # Sa courbe se trace — la courbe 1 —, avant même celle du morceau.
        self.assertEqual(page._balance.tracks(), [1])
        self.assertIn("reference.wav", self.messages[-1])
        self.assertIn("LUFS", self.messages[-1])
        self.assertTrue(page._reference_clear_button.isVisibleTo(page))
        self._mesuree(page)
        self.assertEqual(page._balance.tracks(), [0, 1])
        # Ramenée au niveau du morceau, de 100 Hz à 3 kHz : c'est l'équilibre
        # qu'on compare, pas la force — sa forme reste la sienne.
        courbes = {uid: niveaux
                   for uid, _c, _f, niveaux in page._balance._tracks}
        milieu = slice(6, 22)
        self.assertAlmostEqual(sum(courbes[1][milieu]),
                               sum(courbes[0][milieu]), delta=0.01)
        mesuree = page._reference.spectrum[1]
        self.assertNotAlmostEqual(courbes[1][8], mesuree[8], places=1)
        self.assertAlmostEqual(courbes[1][20] - courbes[1][8],
                               mesuree[20] - mesuree[8], places=6)
        # Choisir une référence ne périme pas la mesure du morceau.
        self.assertFalse(page._loudness.stale())
        # [Sans référence] la retire ; [Défaire] la rend.
        self._clic(page._reference_clear_button)
        self.assertEqual(projet.mix.master.reference, "")
        self.assertEqual(page._balance.tracks(), [0])
        # La retirer ne change pas le son non plus : rien à remesurer.
        self.assertFalse(page._loudness.stale())
        self.assertFalse(page._measure_timer.isActive())
        self.assertFalse(page._reference_clear_button.isVisibleTo(page))
        self._clic(page._undo_button)
        self.assertEqual(page._project.mix.master.reference, str(chemin))
        self.assertEqual(page._balance.tracks(), [0, 1])
        # Annuler le choix d'un fichier ne change rien.
        gestes = len(page._undo_stack)
        with mock.patch.object(QFileDialog, "getOpenFileName",
                               return_value=("", "")):
            self._clic(page._reference_button)
        self.assertEqual(len(page._undo_stack), gestes)
        self.assertEqual(page._project.mix.master.reference, str(chemin))

    def test_une_reference_illisible_se_dit(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        page = self._page()
        projet = self._mastering(page)
        self._avance(page)
        abime = Path(self._tmp.name) / "abime.wav"
        abime.write_bytes(bytes(range(256)) * 8)
        gestes = len(page._undo_stack)
        with mock.patch.object(QFileDialog, "getOpenFileName",
                               return_value=(str(abime), "")):
            self._clic(page._reference_button)
        self.assertTrue(_attendre_les_fils(
            lambda: any("illisible" in m for m in self.messages)))
        self.assertIn("abime.wav", self.messages[-1])
        self.assertEqual(projet.mix.master.reference, "")
        self.assertIsNone(page._reference)
        self.assertEqual(len(page._undo_stack), gestes)
        self.assertEqual(page._balance.tracks(), [])

    def test_une_reference_revient_avec_le_brouillon(self):
        from delugeapp.core import wav
        from delugeapp.ui.pages.atelier import AtelierPage

        page = self._page()
        projet = self._mastering(page)
        chemin = Path(self._tmp.name) / "reference.wav"
        wav.write(chemin, (np.random.default_rng(4).standard_normal(
            (2 * 44100, 2)) * 0.1).astype(np.float32), 44100, 16)
        projet.mix.master.reference = str(chemin)
        self._onglet(page, 1)
        page.save_draft()
        seconde = self.open(AtelierPage)
        self.addCleanup(_lacher_les_pistes, seconde)
        self.assertIsNone(seconde._reference)
        # Elle se mesure quand l'étape Masteriser s'ouvre.
        self._onglet(seconde, 6)
        self.assertTrue(_attendre_les_fils(
            lambda: seconde._reference is not None))
        self.assertEqual(seconde._balance.tracks(), [1])
        # [Sans référence] reste une commande du mode avancé.
        self.assertFalse(seconde._reference_clear_button.isVisibleTo(seconde))
        # Disparue du disque depuis : elle se dit, sans rien casser.
        chemin.unlink()
        tierce = self.open(AtelierPage)
        self.addCleanup(_lacher_les_pistes, tierce)
        messages = []
        tierce.status.connect(messages.append)
        self._onglet(tierce, 6)
        self.assertTrue(_attendre_les_fils(
            lambda: any("illisible" in m for m in messages)))
        self.assertIsNone(tierce._reference)
        # Une fois, pas à chaque geste : l'étape ne la redemande pas.
        self._clic(tierce._target_buttons["club"])
        self._clic(tierce._target_buttons["libre"])
        self.assertTrue(_attendre_les_fils(lambda: True))
        _pump(100)
        self.assertEqual(len([m for m in messages if "illisible" in m]), 1)


class TestLAtelierMuetEtSolo(AtelierCase):
    """Les pads d'écoute et les touches M et S de la grille du morceau : un
    seul état."""

    def _touche(self, page, point):
        from PyQt6.QtTest import QTest

        QTest.mouseClick(page._matrix, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, point.toPoint())
        _APP.processEvents()

    def _pad(self, page, rangee, bouton=Qt.MouseButton.LeftButton):
        from PyQt6.QtTest import QTest

        QTest.mouseClick(page._matrix, bouton,
                         Qt.KeyboardModifier.NoModifier,
                         page._matrix.label_center(rangee).toPoint())
        _APP.processEvents()

    def _ecoute(self, page):
        """Ce que [Écouter la section] rendrait : parties et batterie."""
        from unittest import mock

        with mock.patch.object(page, "_render") as rendu:
            self._clic(page._listen_section_button)
        if not rendu.called:
            return None
        return rendu.call_args.args[0], rendu.call_args.args[1]

    def _pleine(self, page):
        from delugeapp.core import atelier

        rang = atelier.fullest_section(page._project)
        self._onglet(page, 3)
        self._case(page, rang, -1)
        return rang

    def test_le_pad_de_la_grille_fait_taire_la_piste(self):
        from delugeapp.core import atelier

        page = self._page()
        projet = self._composer(page)
        self._pleine(page)
        batterie = projet.tracks[0]
        self.assertTrue(batterie.is_drums)
        parties, motif = self._ecoute(page)
        self.assertIsNotNone(motif)
        attendues = len(parties)

        self._pad(page, 0)
        self.assertEqual(page._muted, {batterie.uid})
        self.assertFalse(page._matrix.audible(batterie.uid))
        self.assertIn("muette", self.messages[-1])
        parties, motif = self._ecoute(page)
        self.assertIsNone(motif, "la batterie muette s'entend encore")
        self.assertEqual(len(parties), attendues)
        # Le morceau écrit, lui, garde sa batterie.
        spec = atelier.to_song_spec(projet, "X", sd=self.sd, lib=self.lib)
        self.assertEqual(len(spec.tracks), len(projet.tracks))
        # Sa touche M la rend — à une autre étape aussi : la grille reste là.
        self._onglet(page, 1)
        self._touche(page, page._matrix.mute_center(0))
        self.assertEqual(page._muted, set())
        self.assertTrue(page._matrix.audible(batterie.uid))
        self.assertIn("de nouveau", self.messages[-1])

    def test_un_clic_droit_isole_la_piste(self):
        from delugeapp.core import atelier

        page = self._page()
        projet = self._composer(page)
        self._pleine(page)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        rangee = projet.index_of(basse.uid)
        self._pad(page, rangee, Qt.MouseButton.RightButton)
        self.assertEqual(page._solo, basse.uid)
        self.assertIn("seule", self.messages[-1])
        parties, motif = self._ecoute(page)
        self.assertIsNone(motif)
        self.assertEqual(list(parties), [atelier._part_key(basse)])
        # Sous un solo, toucher un autre pad rend les pistes.
        self._pad(page, 0)
        self.assertIsNone(page._solo)
        self.assertEqual(page._muted, set())
        parties, motif = self._ecoute(page)
        self.assertIsNotNone(motif)

    def test_la_touche_s_de_la_grille(self):
        page = self._page()
        projet = self._composer(page)
        piste = next(t for t in projet.tracks if t.part == "Accords")
        rang = projet.index_of(piste.uid)
        self._touche(page, page._matrix.solo_center(rang))
        self.assertEqual(page._solo, piste.uid)
        self.assertFalse(page._matrix.audible(projet.tracks[0].uid))
        self.assertTrue(page._matrix.audible(piste.uid))
        self.assertIn("seule", self.messages[-1])
        self._touche(page, page._matrix.solo_center(rang))
        self.assertIsNone(page._solo)
        # Isoler une piste ne la choisit pas : le plan de travail ne bouge
        # pas.
        self.assertNotEqual(page._track().uid, piste.uid)

    def test_une_section_toute_muette_le_dit(self):
        page = self._page()
        projet = self._composer(page)
        self._pleine(page)
        for rangee in range(len(projet.tracks)):
            self._pad(page, rangee)
        self.assertIsNone(self._ecoute(page))
        self.assertIn("muettes", self.messages[-1])

    def test_un_morceau_neuf_repart_sans_piste_muette(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        self._composer(page)
        self._pleine(page)
        self._pad(page, 0)
        self.assertTrue(page._muted)
        self._onglet(page, 0)
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            self._clic(page._compose_button)
        self.assertEqual(page._muted, set())


class TestLesConditionsDansLaGrille(EcouteCase):
    """Le pinceau « Clic gauche », les variations « vivante » et
    « roulement FILL », et l'écoute qui déroule les tours (13 novembre
    2026)."""

    def _batterie(self, page):
        self._avance(page)
        self._composer(page)
        piste, clip = self._clip_de(page, "Batterie")
        return piste, clip

    def _pinceau(self, page, libelle):
        rang = page._brush.findText(libelle)
        self.assertGreaterEqual(rang, 0, libelle)
        page._brush.setCurrentIndex(rang)
        page._brush.activated.emit(rang)

    def _case(self, page, rangee, pas):
        from PyQt6.QtTest import QTest

        vue = page._clip_view
        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         vue.cell_center(rangee, pas).toPoint())
        _APP.processEvents()

    def test_le_pinceau_pose_une_probabilite_puis_la_retire(self):
        from delugeapp.core import conditions

        page = self._page()
        piste, clip = self._batterie(page)
        self.assertTrue(page._brush_tools.isVisibleTo(page))
        coup = sorted(clip.pattern.tracks["Kick"], key=lambda s: s.pos)[0]
        case = rhythm.cell(coup)
        coups = sum(len(h) for h in clip.pattern.tracks.values())
        self._pinceau(page, "50 %")
        self.assertIn("50 %", self.messages[-1])
        self._case(page, "Kick", case)
        self.assertEqual(conditions.of(coup).probability, 50)
        self.assertEqual(sum(len(h) for h in clip.pattern.tracks.values()),
                         coups)
        self.assertIn("Kick, pas %d : 50 %%" % (case + 1), self.messages[-1])
        self.assertIn("avec une condition", page._clip_info.text())
        # Un second clic rend la note à « Toujours ».
        self._case(page, "Kick", case)
        self.assertTrue(conditions.of(coup).always)
        # Défaire rend la probabilité.
        self._clic(page._undo_button)
        coup = next(s for s in page._clip().pattern.tracks["Kick"]
                    if rhythm.cell(s) == case)
        self.assertEqual(conditions.of(coup).probability, 50)

    def test_le_pinceau_pose_une_iteration_et_un_remplissage(self):
        from delugeapp.core import conditions

        page = self._page()
        _piste, clip = self._batterie(page)
        coups = sorted(clip.pattern.tracks["Kick"], key=lambda s: s.pos)
        self._pinceau(page, "1 sur 2")
        self._case(page, "Kick", rhythm.cell(coups[0]))
        self.assertEqual(conditions.iterance_of(coups[0].iterance), (2, 1))
        self._pinceau(page, "Remplissage")
        self._case(page, "Kick", rhythm.cell(coups[1]))
        self.assertEqual(coups[1].fill, conditions.FILL)
        # Une seule condition à la fois, comme dans un morceau c1.2.
        self._case(page, "Kick", rhythm.cell(coups[0]))
        self.assertEqual((coups[0].iterance, coups[0].fill),
                         (0, conditions.FILL))

    def test_une_case_vide_ne_prend_rien(self):
        page = self._page()
        _piste, clip = self._batterie(page)
        vide = next(p for p in range(clip.steps) if all(
            rhythm.cell(s) != p for s in clip.pattern.tracks["Kick"]))
        coups = sum(len(h) for h in clip.pattern.tracks.values())
        defaire = page._undo_button.toolTip()
        self._pinceau(page, "25 %")
        self._case(page, "Kick", vide)
        self.assertIn("Pas de note à cette case", self.messages[-1])
        self.assertEqual(sum(len(h) for h in clip.pattern.tracks.values()),
                         coups)
        self.assertEqual(page._undo_button.toolTip(), defaire)
        # Revenu à « Poser ou retirer », le clic pose un coup.
        self._pinceau(page, "Poser ou retirer des notes")
        self._case(page, "Kick", vide)
        self.assertEqual(sum(len(h) for h in clip.pattern.tracks.values()),
                         coups + 1)

    def test_vivante_s_ecoute_sur_deux_tours(self):
        from delugeapp.core import atelier, conditions

        page = self._page()
        piste, _clip = self._batterie(page)
        avant = len(piste.clips)
        page._vary_menu.actions()[-2].trigger()        # « vivante »
        _APP.processEvents()
        self.assertEqual(len(piste.clips), avant + 1)
        clip = page._clip()
        self.assertIs(clip, piste.clips[-1])
        self.assertGreater(atelier.clip_conditions(clip), 0)
        self._clic(page._listen_clip_button)
        audio, boucle = self._joue()
        self.assertTrue(boucle)
        tours = conditions.cycle(
            [s for h in clip.pattern.tracks.values() for s in h],
            limit=max(1, atelier.CONDITION_BARS // clip.bars))
        self.assertGreaterEqual(tours, 2)
        tempo = page._project.style.tempo()
        self.assertEqual(audio.shape[0], round(
            clip.bars * tours * 4 * 60.0 / tempo * 44100))

    def test_roulement_fill_attend_le_bouton(self):
        from delugeapp.core import atelier, conditions

        page = self._page()
        piste, _clip = self._batterie(page)
        page._vary_menu.actions()[-1].trigger()        # « roulement FILL »
        _APP.processEvents()
        clip = page._clip()
        roulement = [s for h in clip.pattern.tracks.values() for s in h
                     if s.fill == conditions.FILL]
        self.assertTrue(roulement)
        # À l'écoute, sans le bouton, le roulement se tait.
        _parts, jouee, _mesures = atelier.clip_parts(page._project,
                                                     piste.uid, clip.key)
        self.assertFalse(any(s.fill == conditions.FILL
                             for h in jouee.tracks.values() for s in h))
        # La carte du test ne dit rien de son bouton FILL : pas d'alerte.
        self.assertNotIn("SYNC-SCALING", self.messages[-1])

    def test_le_bouton_fill_qui_n_en_est_pas_un_se_signale(self):
        """Sur la carte de l'utilisateur, SYNC-SCALING n'est pas réglé en
        « Fill mode » : les notes de remplissage n'y joueraient jamais."""
        page = self._page()
        self._batterie(page)
        reglages = Path(self.ctx.sd.root) / "SETTINGS"
        reglages.mkdir(exist_ok=True)
        (reglages / "CommunityFeatures.XML").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<runtimeFeatureSettings>'
            '<setting name="syncScalingAction" value="0"></setting>'
            '</runtimeFeatureSettings>\n', encoding="utf-8")
        self._pinceau(page, "Remplissage")
        self.assertIn("Sync Scaling Action ▸ Fill mode", self.messages[-1])
        page._vary_menu.actions()[-1].trigger()        # « roulement FILL »
        _APP.processEvents()
        self.assertIn("SYNC-SCALING", self.messages[-1])
        self._pinceau(page, "50 %")
        self.assertNotIn("SYNC-SCALING", self.messages[-1])


class TestLAutomationDansLAtelier(AtelierCase):
    """[Poser la courbe], [Retirer la courbe], [Montée du filtre], et
    l'écoute qui reçoit les courbes (14 novembre 2026)."""

    def _accords(self, page):
        self._avance(page)
        self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Accords")
        self._choisir(page._clip_list, 0)
        return piste, page._clip()

    def test_poser_et_retirer_une_courbe(self):
        page = self._page()
        piste, clip = self._accords(page)
        self.assertTrue(page._auto_tools.isVisibleTo(page))
        self.assertFalse(page._auto_clear_button.isEnabled())
        haut = page._auto_high.value()
        self.assertEqual(haut, atelier_core().current_value(piste,
                                                            "lpfFrequency"))
        self._clic(page._auto_apply_button)
        self.assertIn("lpfFrequency", clip.automation)
        self.assertEqual(clip.automation["lpfFrequency"][-1][1], haut)
        self.assertTrue(page._clip_view.automation_points("lpfFrequency"))
        self.assertIn("Coupure", self.messages[-1])
        self.assertIn("Automation : Coupure", page._clip_info.text())
        self._clic(page._auto_clear_button)
        self.assertNotIn("lpfFrequency", clip.automation)
        self.assertFalse(page._clip_view.automation_points("lpfFrequency"))
        # Défaire rend la courbe.
        self._clic(page._undo_button)
        self.assertIn("lpfFrequency", page._clip().automation)

    def test_une_batterie_n_a_pas_d_automation(self):
        page = self._page()
        self._accords(page)
        self._piste(page, "Batterie")
        self._choisir(page._clip_list, 0)
        self.assertFalse(page._auto_tools.isVisibleTo(page))

    def test_l_ecoute_recoit_la_courbe(self):
        from unittest import mock

        from delugeapp.ui.pages import atelier as page_atelier

        page = self._page()
        piste, clip = self._accords(page)
        self._clic(page._auto_apply_button)
        recu = []

        def faux_rendu(passage, mix=None, sd=None, mesures=0, cache=None,
                       should_stop=None):
            recu.append((passage, cache, mix))
            return None

        with mock.patch.object(page_atelier, "_render_mix", faux_rendu):
            self._clic(page._listen_clip_button)
            self.assertTrue(_attendre_les_fils(lambda: bool(recu)))
        passage = recu[-1][0]
        self.assertEqual([t.uid for t in passage.tracks], [piste.uid])
        self.assertIn("lpfFrequency", passage.tracks[0].curves)
        # Le cache de la page suit les écoutes : un geste ne refait que ce
        # qu'il change.
        self.assertIs(recu[-1][1], page._render_cache)
        # La gamme du projet, pour les accords de l'arpégiateur.
        from delugeapp.core import songwriter

        style = page._project.style
        self.assertEqual(passage.song_key,
                         songwriter.key_of(style.root, style.scale))
        # Le mixage du projet part en copie : la console peut bouger
        # pendant le calcul.
        self.assertEqual(recu[-1][2], page._project.mix)
        self.assertIsNot(recu[-1][2], page._project.mix)

    def test_la_montee_du_filtre(self):
        page = self._page()
        piste, _clip = self._accords(page)
        self._onglet(page, 3)
        projet = page._project
        index = max(range(len(projet.sections)),
                    key=lambda i: projet.sections[i].bars)
        page._matrix.sectionClicked.emit(index)
        _APP.processEvents()
        avant = dict(projet.sections[index].cells)
        self._clic(page._rise_button)
        apres = projet.sections[index].cells
        self.assertNotEqual(apres[piste.uid], avant[piste.uid])
        neuf = piste.clip(apres[piste.uid])
        self.assertIn("lpfFrequency", neuf.automation)
        self.assertIn("s'ouvre sur toute la section", self.messages[-1])
        self._clic(page._undo_button)
        self.assertEqual(page._project.sections[index].cells[piste.uid],
                         avant[piste.uid])


def atelier_core():
    from delugeapp.core import atelier

    return atelier


class TestUnClipMidiDansLAtelier(AtelierCase):
    """[Importer un clip MIDI…] : un fichier MIDI devient un clip de la
    piste (13 novembre 2026)."""

    def _fichier(self):
        from delugeapp.core import midifile

        chemin = Path(self._tmp.name) / "idee.mid"
        basse = midifile.MidiTrack(name="Bass", channel=0)
        for rang, note in enumerate((45, 48, 52, 50)):
            basse.add(rang * 96, note, 100, 48)
        batterie = midifile.MidiTrack(name="Drums", channel=9)
        for temps in range(4):
            batterie.add(temps * 96, 36, 120, 24)
        midifile.write_midi(chemin, [basse, batterie], bpm=97, ppq=96)
        return chemin

    def _importer(self, page, piste_midi):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog, QInputDialog

        with mock.patch.object(QFileDialog, "getOpenFileName",
                               return_value=(str(self._fichier()), "")), \
                mock.patch.object(QInputDialog, "getItem",
                                  side_effect=lambda *a, **k: (next(
                                      l for l in a[3]
                                      if l.startswith(piste_midi)), True)):
            self._clic(page._midi_clip_button)

    def test_une_basse_venue_d_un_fichier_midi(self):
        page = self._page()
        self._avance(page)
        self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Basse")
        avant = len(piste.clips)
        self.assertTrue(page._midi_clip_button.isVisibleTo(page))
        self._importer(page, "Bass")
        self.assertEqual(len(piste.clips), avant + 1)
        clip = page._clip()
        self.assertIs(clip, piste.clips[-1])
        self.assertEqual([e.note for e in clip.events], [45, 48, 52, 50])
        self.assertIn("4 note(s) sur 1 mesure(s), depuis idee.mid",
                      self.messages[-1])
        # Un geste comme un autre : il se défait.
        self._clic(page._undo_button)
        self.assertEqual(len(page._track().clips), avant)

    def test_une_batterie_prend_le_canal_10(self):
        page = self._page()
        self._avance(page)
        self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Batterie")
        self._importer(page, "Drums")
        clip = page._clip()
        self.assertIs(clip, piste.clips[-1])
        self.assertEqual(sorted(clip.pattern.tracks), ["Kick"])

    def test_un_fichier_illisible_le_dit(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        page = self._page()
        self._avance(page)
        self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Basse")
        faux = Path(self._tmp.name) / "faux.mid"
        faux.write_bytes(b"pas du MIDI")
        avant = len(piste.clips)
        with mock.patch.object(QFileDialog, "getOpenFileName",
                               return_value=(str(faux), "")):
            self._clic(page._midi_clip_button)
        self.assertIn("Fichier MIDI illisible", self.messages[-1])
        self.assertEqual(len(piste.clips), avant)


class TestExporterLeMorceauFini(AtelierCase):
    """[Exporter le morceau fini…] : le morceau mixé et masterisé, en WAV,
    hors de la carte — après un plan qui dit sa durée, son niveau mesuré,
    sa crête vraie, et les pistes muettes qui n'y seront pas (chantier 2,
    tâche 13)."""

    def _pret(self, page, avance=False):
        if avance:
            self._avance(page)
        self._composer(page)
        projet = _morceau_court(page)
        self._onglet(page, 4)
        return projet

    def _exporter(self, page, sortie, reponse=None):
        """Clique [Exporter le morceau fini…], le fichier ``sortie`` choisi,
        et attend le plan — la mesure du morceau passe avant lui, s'il la
        faut. Rend l'espion de la question."""
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog, QMessageBox

        import time

        if reponse is None:
            reponse = QMessageBox.StandardButton.Yes
        with mock.patch.object(QFileDialog, "getSaveFileName",
                               return_value=(str(sortie), "")) as choix, \
                mock.patch.object(QMessageBox, "question",
                                  return_value=reponse) as question:
            self._clic(page._export_button)
            # Jusqu'au plan, pas au-delà : l'écriture qui le suit tourne
            # encore quand on rend la main.
            fin = time.monotonic() + 20.0
            while time.monotonic() < fin and not (
                    question.called or page._export_request is None):
                _APP.processEvents()
                time.sleep(0.01)
            self.assertTrue(question.called or page._export_request is None,
                            "ni plan, ni abandon")
        question.choix = choix
        return question

    def _fini(self, page):
        self.assertTrue(_attendre_les_fils(lambda: not page._exporting),
                        "l'export ne finit pas")

    def test_le_fichier_fini_s_ecrit_apres_son_plan(self):
        from PyQt6.QtWidgets import QFileDialog

        from delugeapp import i18n
        from delugeapp.core import loudness, wav

        page = self._page()
        self._pret(page)
        self.assertTrue(page._export_button.isVisibleTo(page))
        self.assertTrue(page._export_button.isEnabled())
        self.assertFalse(hasattr(page, "_audio_button"))
        # Au niveau simple : le morceau, en 24 ou en 16 bits ; ses pistes à
        # côté sont du mode avancé.
        self.assertTrue(page._export_bits.isVisibleTo(page))
        self.assertEqual(page._export_bits.currentData(), 24)
        self.assertFalse(page._export_stems.isVisibleTo(page))
        self.assertFalse(page._export_result.isVisibleTo(page))
        sortie = Path(self._tmp.name) / "MORCEAU"
        question = self._exporter(page, sortie)
        # Le sélecteur ne demande pas lui-même de remplacer : le plan le
        # fait, pour le morceau et pour ses pistes.
        options = question.choix.call_args.kwargs.get("options")
        self.assertEqual(options, QFileDialog.Option.DontConfirmOverwrite)
        # L'écriture tourne : le bouton attend.
        self.assertTrue(page._exporting)
        self.assertFalse(page._export_button.isEnabled())
        self._fini(page)
        fichier = Path(self._tmp.name) / "MORCEAU.wav"
        self.assertTrue(fichier.is_file())
        self.assertEqual(wav.probe(fichier).bit_depth, 24)
        # Le plan a dit, avant d'écrire : le fichier, sa durée, son niveau
        # mesuré contre la cible, sa crête vraie.
        plan = question.call_args.args[2]
        mesure = page._song_measure
        self.assertIn(str(fichier), plan)
        self.assertIn("24 bits", plan)
        self.assertIn("Durée : ", plan)
        self.assertIn("%s LUFS" % i18n.decimal(mesure.integrated, 1), plan)
        self.assertIn("cible -14", plan)
        self.assertIn("crête vraie %s dB" % i18n.decimal(mesure.true_peak, 1),
                      plan)
        # Loin de la cible de sa destination : le plan le dit.
        self.assertLess(mesure.integrated, -15.5)
        self.assertIn("LU sous la cible de sa destination", plan)
        self.assertNotIn("muette", plan)
        self.assertNotIn("Remplace", plan)
        # Et le fichier est à ce niveau, à 0,1 LU.
        audio, _sr = wav.read(fichier)
        self.assertAlmostEqual(loudness.integrated(audio), mesure.integrated,
                               delta=0.1)
        dit = self.messages[-1]
        self.assertTrue(dit.startswith("Morceau exporté : MORCEAU.wav"), dit)
        self.assertIn("%s LUFS" % i18n.decimal(mesure.integrated, 1), dit)
        self.assertTrue(page._export_button.isEnabled())
        self.assertTrue(page._export_result.isVisibleTo(page))
        self.assertIn(str(fichier), page._export_result.text())
        # La ligne garde ce que la barre d'état ne dit qu'un instant.
        self.assertIn("%s LUFS" % i18n.decimal(mesure.integrated, 1),
                      page._export_result.text())
        self.assertEqual(sorted(p.name for p in
                                Path(self._tmp.name).glob("MORCEAU*")),
                         ["MORCEAU.wav"])

    def test_le_ruban_dit_que_l_audio_est_exporte(self):
        """Le projet se souvient du fichier exporté : le ruban le dit à
        l'étape Sortir — et défaire un geste d'avant ne le lui fait pas
        oublier : un fichier écrit ne se défait pas."""
        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        projet = self._pret(page)
        sortir = page._ribbon.buttons[5]
        self.assertEqual(projet.exported, "")
        self.assertEqual(sortir.status(), "à écrire")
        # Un geste de console, avant l'export.
        self._onglet(page, 5)
        curseur = page._strips[projet.tracks[0].uid].fader
        depart, course = curseur.y_of(0.0), curseur.travel()
        _tirer(curseur, 13, depart, depart + 0.10 * course)
        self._onglet(page, 4)
        sortie = Path(self._tmp.name) / "MORCEAU"
        # Un plan refusé n'exporte rien : le ruban ne dit rien de plus.
        self._exporter(page, sortie, QMessageBox.StandardButton.No)
        self._fini(page)
        self.assertEqual(page._project.exported, "")
        self.assertEqual(sortir.status(), "à écrire")
        page._draft_timer.stop()
        self._exporter(page, sortie)
        self._fini(page)
        fichier = str(Path(self._tmp.name) / "MORCEAU.wav")
        self.assertEqual(page._project.exported, fichier)
        self.assertEqual(sortir.status(), "audio exporté")
        self.assertTrue(sortir.is_done())
        # Le brouillon part se ranger : c'est lui qui s'en souviendra.
        self.assertTrue(page._draft_timer.isActive())
        self._clic(page._undo_button)
        self.assertEqual(page._project.mix.strips, {})
        self.assertEqual(page._project.exported, fichier)
        _pump(450)                      # le guide relit le morceau rendu
        self.assertEqual(sortir.status(), "audio exporté")

    def test_refuser_le_plan_n_ecrit_rien(self):
        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        self._pret(page)
        sortie = Path(self._tmp.name) / "NON.wav"
        question = self._exporter(page, sortie,
                                  QMessageBox.StandardButton.No)
        self.assertTrue(question.called)
        self.assertFalse(page._exporting)
        self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertFalse(sortie.exists())
        self.assertEqual(self.messages[-1], "Rien n'a été écrit.")
        self.assertTrue(page._export_button.isEnabled())

    def test_annuler_le_choix_du_fichier_ne_lance_rien(self):
        page = self._page()
        self._pret(page)
        question = self._exporter(page, "")
        self.assertFalse(question.called)
        self.assertFalse(page._exporting)
        self.assertIsNone(page._measure_worker)
        self.assertFalse(list(Path(self._tmp.name).glob("*.wav")))

    def test_un_fichier_qui_existe_ne_se_remplace_qu_apres_la_question(self):
        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.core import wav

        page = self._page()
        self._pret(page)
        # « Confirmer chaque écriture » éteint : sans fichier à remplacer,
        # l'export part sans rien demander.
        self.ctx.settings.confirm_writes = False
        neuf = Path(self._tmp.name) / "NEUF.wav"
        question = self._exporter(page, neuf)
        self.assertFalse(question.called)
        self._fini(page)
        self.assertTrue(neuf.is_file())
        # Un fichier déjà là : la question vient quand même, et le nomme.
        ancien = Path(self._tmp.name) / "ANCIEN.wav"
        ancien.write_bytes(b"un autre morceau")
        question = self._exporter(page, ancien,
                                  QMessageBox.StandardButton.No)
        self.assertTrue(question.called)
        self.assertIn("Remplace : ANCIEN.wav", question.call_args.args[2])
        self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertEqual(ancien.read_bytes(), b"un autre morceau")
        self.assertEqual(self.messages[-1], "Rien n'a été écrit.")
        question = self._exporter(page, ancien)
        self._fini(page)
        self.assertEqual(wav.probe(ancien).bit_depth, 24)

    def test_les_pistes_muettes_n_y_sont_pas_et_le_plan_le_dit(self):
        from delugeapp.core import mixer

        page = self._page()
        projet = self._pret(page)
        batterie = next(t for t in projet.tracks if t.is_drums)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        self._onglet(page, 5)
        self._clic(page._strips[batterie.uid].mute_button)
        self._clic(page._strips[basse.uid].solo_button)
        self._onglet(page, 4)
        sortie = Path(self._tmp.name) / "SANS.wav"
        question = self._exporter(page, sortie)
        self._fini(page)
        plan = question.call_args.args[2]
        self.assertIn("Pistes muettes, absentes du fichier : Batterie", plan)
        self.assertIn("Le solo ne compte pas", plan)
        # Le fichier est le morceau sans sa batterie — avec toutes les
        # autres pistes, solo ou non.
        coeur = atelier_core()
        passage = coeur.song_passage(projet)
        attendue = mixer.measure_song(
            coeur.raw_tracks(passage, sd=self.sd), projet.mix, passage.bpm,
            audible={t.uid for t in projet.tracks} - {batterie.uid},
            source=passage.source)
        self.assertAlmostEqual(page._song_measure.integrated,
                               attendue.integrated, places=3)
        from delugeapp.core import loudness, wav

        self.assertAlmostEqual(loudness.integrated(wav.read(sortie)[0]),
                               attendue.integrated, delta=0.1)

    def test_seize_bits_et_les_pistes_a_cote(self):
        from delugeapp.core import wav

        page = self._page()
        projet = self._pret(page, avance=True)
        self.assertTrue(page._export_stems.isVisibleTo(page))
        self.assertEqual([page._export_bits.itemData(i)
                          for i in range(page._export_bits.count())],
                         [24, 16])
        self.assertEqual([page._export_stems.itemData(i)
                          for i in range(page._export_stems.count())],
                         ["", "mixed", "raw"])
        page._export_bits.setCurrentIndex(page._export_bits.findData(16))
        page._export_stems.setCurrentIndex(
            page._export_stems.findData("mixed"))
        sortie = Path(self._tmp.name) / "CD.wav"
        question = self._exporter(page, sortie)
        self._fini(page)
        plan = question.call_args.args[2]
        self.assertIn("16 bits", plan)
        self.assertIn("bruit de dispersion", plan)
        self.assertIn("32 bits flottants", plan)
        self.assertEqual(wav.probe(sortie).bit_depth, 16)
        pistes = sorted(Path(self._tmp.name).glob("CD - *.wav"))
        jouees = [t for t in projet.tracks
                  if any(s.cells.get(t.uid) for s in projet.sections)]
        self.assertEqual(len(pistes), len(jouees))
        for piste in pistes:
            self.assertEqual(wav.probe(piste).bit_depth, 32)
            self.assertIn(piste.name, plan)
        self.assertIn("%d piste(s) à côté" % len(pistes), self.messages[-1])
        # Une piste déjà là se remplacerait : le plan la nomme.
        question = self._exporter(page, sortie)
        self._fini(page)
        remplace = [ligne for ligne in question.call_args.args[2].splitlines()
                    if ligne.startswith("Remplace : ")]
        self.assertEqual(len(remplace), 1)
        for nom in ["CD.wav"] + [p.name for p in pistes]:
            self.assertIn(nom, remplace[0])

    def test_rien_ne_sonne_se_dit_sans_rien_ecrire(self):
        page = self._page()
        projet = self._pret(page)
        for piste in projet.tracks:
            page._toggle_mute(piste.uid)
        sortie = Path(self._tmp.name) / "RIEN.wav"
        question = self._exporter(page, sortie)
        self.assertFalse(question.called)
        self.assertTrue(_attendre_les_fils(
            lambda: any("Rien ne sonne" in m for m in self.messages)))
        self.assertFalse(page._exporting)
        self.assertIsNone(page._export_request)
        self.assertFalse(sortie.exists())
        self.assertTrue(page._export_button.isEnabled())

    def test_un_dossier_ou_l_on_ne_peut_pas_ecrire_se_dit(self):
        page = self._page()
        self._pret(page)
        # Un fichier là où il faudrait un dossier.
        obstacle = Path(self._tmp.name) / "obstacle"
        obstacle.write_bytes(b"x")
        with self.assertNoLogs("delugeapp", level="ERROR"):
            self._exporter(page, obstacle / "M.wav")
            self._fini(page)
        self.assertTrue(self.messages[-1].startswith("Export impossible : "),
                        self.messages[-1])
        self.assertEqual(obstacle.read_bytes(), b"x")
        self.assertTrue(page._export_button.isEnabled())
        self.assertFalse(page._export_result.isVisibleTo(page))

    def test_le_morceau_change_pendant_sa_mesure_l_export_s_abandonne(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog, QMessageBox

        page = self._page()
        self._pret(page)
        sortie = Path(self._tmp.name) / "TARD.wav"
        with mock.patch.object(QFileDialog, "getSaveFileName",
                               return_value=(str(sortie), "")), \
                mock.patch.object(
                    QMessageBox, "question",
                    return_value=QMessageBox.StandardButton.Yes) as question:
            self._clic(page._export_button)
            # La mesure tourne : le plan l'attend. Une piste s'en va.
            self.assertIsNotNone(page._export_request)
            self.assertIsNotNone(page._measure_worker)
            self._clic(page._remove_track_button)
            self.assertIsNone(page._export_request)
            self.assertTrue(_attendre_les_fils(lambda: True))
            _pump(1200)
            self.assertTrue(_attendre_les_fils(lambda: True))
        self.assertFalse(question.called)
        self.assertFalse(sortie.exists())
        self.assertTrue(any("Export abandonné" in m for m in self.messages))

    def test_un_seul_export_a_la_fois(self):
        page = self._page()
        self._pret(page)
        self._exporter(page, Path(self._tmp.name) / "UN.wav")
        self.assertTrue(page._exporting)
        # Le bouton attend ; redemandé quand même, l'export le dit.
        page._export_song()
        self.assertIn("déjà en cours", self.messages[-1])
        self._fini(page)
        self.assertTrue((Path(self._tmp.name) / "UN.wav").is_file())

    def test_une_mesure_a_jour_ne_se_refait_pas(self):
        """Mesuré à l'étape Masteriser, le morceau n'est pas remesuré pour
        son plan : la question vient tout de suite."""
        from unittest import mock

        from delugeapp.core import mixer

        page = self._page()
        self._pret(page)
        self._onglet(page, 6)
        self._clic(page._measure_button)
        self.assertTrue(_attendre_les_fils(
            lambda: page._song_measure is not None))
        mesure = page._song_measure
        self._onglet(page, 4)
        from delugeapp.core import render

        with mock.patch.object(mixer, "measure_song",
                               wraps=mixer.measure_song) as mesures, \
                mock.patch.object(render, "render_parts",
                                  wraps=render.render_parts) as rendus:
            self._exporter(page, Path(self._tmp.name) / "VITE.wav")
            self.assertEqual(mesures.call_count, 0)
            self._fini(page)
            # Ses pistes non plus : l'export reprend celles de la mesure.
            self.assertEqual(rendus.call_count, 0)
        self.assertIs(page._song_measure, mesure)
        # Un curseur a bougé depuis : la mesure est périmée, le plan ne
        # s'en contente pas — et sans destination, il ne dit pas de cible.
        self._onglet(page, 6)
        self._clic(page._target_buttons["libre"])
        self._onglet(page, 5)
        _molette(page._output_strip.fader, 8)
        self.assertTrue(page._loudness.stale())
        self._onglet(page, 4)
        from delugeapp import i18n

        question = self._exporter(page, Path(self._tmp.name) / "NEUF.wav")
        self._fini(page)
        neuve = page._song_measure
        self.assertIsNot(neuve, mesure)
        self.assertGreater(neuve.integrated, mesure.integrated + 2.0)
        plan = question.call_args.args[2]
        self.assertIn("%s LUFS" % i18n.decimal(neuve.integrated, 1), plan)
        self.assertNotIn("cible", plan)


class TestReporterLeMixageALEcriture(AtelierCase):
    """[Reporter le mixage sur le Deluge] : à l'écriture, le niveau et la
    place de chaque piste suivent la console — quand le morceau écrit porte
    ses sons (chantier 2, tâche 13)."""

    def _ecrire_et_lire_le_plan(self, page, nom="Essai"):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog, QMessageBox

        with mock.patch.object(QInputDialog, "getText",
                               return_value=(nom, True)), \
                mock.patch.object(
                    QMessageBox, "question",
                    return_value=QMessageBox.StandardButton.Yes) as question:
            self._clic(page._write_button)
        chemin = self.root / "SONGS" / f"{nom}.XML"
        self.assertTrue(chemin.is_file(), "aucun morceau écrit")
        return chemin, question.call_args.args[2]

    def _attendu(self, projet, nom, **options):
        """Le fichier que l'écriture pose pour ce projet, par le cœur."""
        from delugeapp.core import songwriter

        coeur = atelier_core()
        spec = coeur.to_song_spec(projet, nom, sd=self.sd, lib=self.lib,
                                  **options)
        fait = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(fait.applied, fait.error)
        return self.sd.abs(fait.rel).read_bytes()

    def test_un_morceau_compose_reporte_sa_marge(self):
        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 4)
        case = page._report_check
        self.assertTrue(case.isVisibleTo(page))
        self.assertTrue(case.isChecked())
        self.assertEqual(case.text(), "Reporter le mixage sur le Deluge")
        niveaux = {t.uid: atelier_core().track_volume(t)
                   for t in projet.tracks}
        chemin, plan = self._ecrire_et_lire_le_plan(page)
        # Le plan le dit piste par piste, et dit ce qui reste ici.
        self.assertIn("Mixage reporté sur le Deluge", plan)
        self.assertIn("volume ", plan)
        self.assertIn("Restent sur l'ordinateur", plan)
        # Le morceau écrit porte la marge de la console ; sans elle, la
        # machine le jouerait douze décibels plus fort.
        self.assertEqual(chemin.read_bytes(),
                         self._attendu(projet, "TEMOIN", report_mix=True))
        self.assertNotEqual(chemin.read_bytes(),
                            self._attendu(projet, "SANS"))
        # La case le dit : l'annonce de l'étape n'a rien à en dire de plus.
        self.assertNotIn("reporté", page._write_hint.text())
        # Le projet, lui, garde ses volumes.
        self.assertEqual({t.uid: atelier_core().track_volume(t)
                          for t in projet.tracks}, niveaux)

    def test_decochee_l_ecriture_est_celle_d_avant(self):
        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 4)
        self._clic(page._report_check)
        self.assertFalse(page._report_check.isChecked())
        # Le choix tient tant que le morceau est là.
        self._onglet(page, 5)
        self._onglet(page, 4)
        self.assertFalse(page._report_check.isChecked())
        chemin, plan = self._ecrire_et_lire_le_plan(page)
        self.assertNotIn("Mixage reporté", plan)
        self.assertEqual(chemin.read_bytes(), self._attendu(projet, "SANS"))
        # Un autre morceau : la case revient cochée.
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        self._onglet(page, 0)
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            self._clic(page._compose_button)
        self._onglet(page, 4)
        self.assertTrue(page._report_check.isChecked())

    def test_une_console_au_neutre_n_a_pas_de_case(self):
        page = self._page()
        projet = self._composer(page)
        # La marge de départ remise à zéro : plus rien à reporter.
        self._onglet(page, 5)
        _double_clic(page._output_strip.fader)
        self.assertEqual(projet.mix.master.gain, 0.0)
        self._onglet(page, 4)
        self.assertFalse(page._report_check.isVisibleTo(page))
        chemin, plan = self._ecrire_et_lire_le_plan(page)
        self.assertNotIn("Mixage reporté", plan)
        self.assertEqual(chemin.read_bytes(), self._attendu(projet, "SANS"))
        # Un égaliseur, une compression : rien de cela ne se reporte, la
        # case ne revient pas.
        self._onglet(page, 5)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        self._clic(page._strips[basse.uid].name_label)
        _molette(page._strip_knobs["low"], 4)
        _molette(page._strip_knobs["comp"], 4)
        self._onglet(page, 4)
        self.assertFalse(page._report_check.isVisibleTo(page))
        # Un curseur qui bouge : elle revient.
        self._onglet(page, 5)
        _molette(page._strips[basse.uid].fader, -4)
        self._onglet(page, 4)
        self.assertTrue(page._report_check.isVisibleTo(page))
        self.assertTrue(page._report_check.isChecked())

    def test_une_copie_retouchee_ne_reporte_rien_et_le_dit(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        page = self._page()
        TestLAtelierMorceau._une_note_de_plus(self, page)
        # Sans rien à reporter — un morceau de la carte s'ouvre console au
        # neutre —, l'étape n'en dit rien.
        self._onglet(page, 4)
        self.assertNotIn("reporté", page._write_hint.text())
        self.assertFalse(page._report_check.isVisibleTo(page))
        # La console bouge : un niveau.
        self._onglet(page, 5)
        basse = next(t for t in page._project.tracks
                     if t.part == "Basse"
                     or (t.name and "asse" in t.name.lower()))
        _molette(page._strips[basse.uid].fader, -6)
        self.assertEqual(atelier_core().writing_mode(page._project), "patch")
        self._onglet(page, 4)
        # Cette écriture garde les sons du morceau tels quels : pas de
        # case, et l'étape le dit.
        self.assertFalse(page._report_check.isVisibleTo(page))
        self.assertIn("n'est pas reporté", page._write_hint.text())
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes
                               ) as question:
            self._clic(page._write_button)
        plan = question.call_args.args[2]
        self.assertIn("reste tel quel", plan)
        self.assertIn("n'est pas reporté", plan)

    def test_une_version_completee_ne_reporte_rien_non_plus(self):
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog, QMessageBox

        page = self._page()
        self._composer(page)
        self._ecrire(page)
        with mock.patch.object(QInputDialog, "getItem",
                               return_value=("Essai", True)):
            self._clic(page._import_button)
        # Une section de plus, après la dernière : de quoi compléter.
        self._onglet(page, 3)
        self._case(page, len(page._project.sections) - 1, -1)
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("Pont", True)):
            self._clic(page._add_section_button)
        self._onglet(page, 5)
        _molette(page._output_strip.fader, -6)
        self.assertEqual(atelier_core().writing_mode(page._project),
                         "complete")
        self._onglet(page, 4)
        self.assertFalse(page._report_check.isVisibleTo(page))
        self.assertIn("n'est pas reporté", page._write_hint.text())
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes
                               ) as question:
            self._clic(page._write_button)
        plan = question.call_args.args[2]
        self.assertIn("n'est pas touché", plan)
        self.assertIn("n'est pas reporté", plan)

    def test_un_morceau_rebati_reporte_aussi(self):
        """Un morceau de la carte rebâti depuis le projet porte ses sons :
        le mixage s'y reporte comme dans un morceau neuf."""
        page = self._page()
        TestLAtelierMorceau._une_note_de_plus(self, page)
        projet = page._project
        # Un tempo changé : le morceau se rebâtit.
        self._onglet(page, 5)
        basse = next(t for t in projet.tracks
                     if t.part == "Basse"
                     or (t.name and "asse" in t.name.lower()))
        _molette(page._strips[basse.uid].fader, -6)
        projet.style.bpm = float(projet.style.tempo()) + 3.0
        self.assertEqual(atelier_core().writing_mode(projet), "rewrite")
        self._onglet(page, 4)
        self.assertTrue(page._report_check.isVisibleTo(page))
        self.assertTrue(page._report_check.isChecked())


class TestLAtelierDessineALaMain(AtelierCase):
    """Tirer une note, forcer un coup, partir d'un clip vide ou d'une copie,
    doubler, changer d'octave."""

    def _basse(self, page):
        self._composer(page)
        self._onglet(page, 2)
        piste = self._piste(page, "Basse")
        self._choisir(page._clip_list, 0)
        return piste, page._clip()

    def test_tirer_vers_la_droite_dessine_une_note_longue(self):
        from PyQt6.QtCore import QEvent
        from PyQt6.QtTest import QTest

        page = self._page()
        piste, _clip = self._basse(page)
        self._clic(page._empty_clip_button)
        clip = page._clip()
        self.assertEqual((clip.origin, clip.note_count), ("vide", 0))
        vue = page._clip_view
        self.assertTrue(vue.is_editable())
        depart = vue.note_center(60, 2)
        bout = vue.note_center(60, 7)
        QTest.mousePress(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier, depart.toPoint())
        _APP.sendEvent(vue, _mouse(QEvent.Type.MouseMove, bout.x(), bout.y()))
        self.assertEqual(vue.dragging(), (60, 2, 7))
        QTest.mouseRelease(vue, Qt.MouseButton.LeftButton,
                           Qt.KeyboardModifier.NoModifier, bout.toPoint())
        _APP.processEvents()
        self.assertIsNone(vue.dragging())
        self.assertEqual([(e.start, e.length, e.note) for e in clip.events],
                         [(2.0, 6.0, 60)])
        self.assertIn("note de 6 pas", self.messages[-1])
        # Un simple clic pose toujours une croche.
        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         vue.note_center(62, 10).toPoint())
        _APP.processEvents()
        self.assertIn((10.0, 2.0, 62),
                      [(e.start, e.length, e.note) for e in clip.events])
        # Chaque note est un geste : défaire retire la dernière seulement.
        self._clic(page._undo_button)
        self.assertEqual(page._track().uid, piste.uid)
        self.assertEqual([(e.start, e.length, e.note)
                          for e in page._clip().events], [(2.0, 6.0, 60)])

    def test_un_clic_droit_change_la_force_d_un_coup(self):
        from PyQt6.QtTest import QTest

        page = self._page()
        self._composer(page)
        self._onglet(page, 2)
        self._piste(page, "Batterie")
        self._choisir(page._clip_list, 0)
        clip = page._clip()
        coup = clip.pattern.tracks["Kick"][0]
        case = rhythm.cell(coup)
        coup.velocity = 100
        vue = page._clip_view

        def droit(rangee, pas):
            QTest.mouseClick(vue, Qt.MouseButton.RightButton,
                             Qt.KeyboardModifier.NoModifier,
                             vue.cell_center(rangee, pas).toPoint())
            _APP.processEvents()

        droit("Kick", case)
        self.assertEqual(coup.velocity, 70)
        self.assertIn("coup moyen", self.messages[-1])
        droit("Kick", case)
        self.assertEqual(coup.velocity, 40)
        self.assertIn("coup doux", self.messages[-1])
        # Le coup reste là : un clic droit ne l'éteint pas.
        self.assertIn(coup, clip.pattern.tracks["Kick"])
        self._clic(page._undo_button)
        self.assertEqual(page._clip().pattern.tracks["Kick"][0].velocity, 70)
        # Sur une case vide, rien ne change et rien ne s'empile à défaire.
        libre = next(s for s in range(clip.steps)
                     if s not in {rhythm.cell(c)
                                  for c in page._clip().pattern.tracks
                                  .get("Clap", [])})
        gestes = len(page._undo_stack)
        droit("Clap", libre)
        self.assertIn("Pas de coup", self.messages[-1])
        self.assertEqual(len(page._undo_stack), gestes)

    def test_un_clic_droit_change_la_force_d_une_note(self):
        from PyQt6.QtTest import QTest

        page = self._page()
        _piste, clip = self._basse(page)
        note = clip.events[0]
        note.velocity = 90
        vue = page._clip_view
        QTest.mouseClick(vue, Qt.MouseButton.RightButton,
                         Qt.KeyboardModifier.NoModifier,
                         vue.note_center(int(note.note),
                                         int(note.start)).toPoint())
        _APP.processEvents()
        self.assertEqual(note.velocity, 70)
        self.assertIn("jeu moyen", self.messages[-1])
        self.assertIn(note, clip.events, "le clic droit a retiré la note")

    def test_dupliquer_puis_doubler(self):
        page = self._page()
        piste, clip = self._basse(page)
        avant = len(piste.clips)
        notes = clip.note_count
        self._clic(page._copy_clip_button)
        copie = page._clip()
        self.assertEqual(len(piste.clips), avant + 1)
        self.assertEqual((copie.parent, copie.origin, copie.note_count),
                         (clip.key, "copie", notes))
        self.assertIn("copie de %s" % clip.key,
                      page._clip_list.currentItem().text())
        self._clic(page._double_clip_button)
        self.assertEqual((copie.bars, copie.note_count), (8, 2 * notes))
        self.assertIn("8 mes.", page._clip_list.currentItem().text())
        self.assertEqual(clip.bars, 4, "l'original a changé")
        self._clic(page._double_clip_button)
        self.assertEqual(copie.bars, 16)
        self.assertFalse(page._double_clip_button.isEnabled(),
                         "seize mesures : on ne double plus")

    def test_une_octave_plus_bas_et_la_batterie_n_en_a_pas(self):
        page = self._page()
        _piste, clip = self._basse(page)
        self.assertTrue(page._pitch_tools.isVisibleTo(page))
        notes = [e.note for e in clip.events]
        self._clic(page._octave_down_button)
        self.assertEqual([e.note for e in clip.events],
                         [n - 12 for n in notes])
        self.assertIn("une octave plus bas", self.messages[-1])
        self._clic(page._octave_up_button)
        self.assertEqual([e.note for e in clip.events], notes)
        self._piste(page, "Batterie")
        self.assertFalse(page._pitch_tools.isVisibleTo(page))

    def test_une_octave_de_trop_le_dit_sans_rien_changer(self):
        page = self._page()
        _piste, clip = self._basse(page)
        clip.events[0].note = 3
        notes = [e.note for e in clip.events]
        gestes = len(page._undo_stack)
        self._clic(page._octave_down_button)
        self.assertEqual([e.note for e in clip.events], notes)
        self.assertTrue(self.messages[-1].startswith("Clip non déplacé"))
        self.assertEqual(len(page._undo_stack), gestes)

    def test_un_clip_venu_du_deluge_se_dessine(self):
        """Un clip venu de la carte se retouche comme un autre : la sortie
        est toujours un fichier neuf, l'original n'est pas touché. Avant, il
        fallait le dupliquer pour y poser une note."""
        from unittest import mock

        from PyQt6.QtTest import QTest
        from PyQt6.QtWidgets import QInputDialog

        from delugeapp.core import atelier

        page = self._page()
        self._composer(page)
        original = self._ecrire(page).read_bytes()
        with mock.patch.object(QInputDialog, "getItem",
                               return_value=("Essai", True)):
            self._clic(page._import_button)
        self._onglet(page, 2)
        piste = next(t for t in page._project.tracks if not t.is_drums
                     and t.clips and t.clips[0].events)
        self._piste(page, piste.part)
        self._choisir(page._clip_list, 0)
        vue = page._clip_view
        clip = page._clip()
        self.assertIsNotNone(clip.existing, "le clip vient de la carte")
        self.assertTrue(vue.is_editable())
        self.assertNotIn("Dupliquer", page._clip_info.text())
        self.assertEqual(atelier.writing_mode(page._project), "complete")
        avant = clip.note_count
        libre = next(n for n in range(*vue._note_range)
                     if n not in {int(e.note) for e in clip.events})
        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         vue.note_center(libre, 0).toPoint())
        _APP.processEvents()
        self.assertEqual(clip.note_count, avant + 1)
        self.assertIn("note ajoutée", self.messages[-1])
        # Le morceau sait qu'il est retouché ; sa carte, elle, n'a pas bougé.
        self.assertEqual(atelier.writing_mode(page._project), "patch")
        self.assertEqual((self.root / "SONGS" / "Essai.XML").read_bytes(),
                         original)
        # Ses outils s'ouvrent aussi : octave, longueur, force.
        self.assertTrue(page._octave_up_button.isEnabled())
        self.assertEqual(page._double_clip_button.isEnabled(),
                         int(clip.bars) * 2 <= atelier.MAX_BARS)
        self._clic(page._undo_button)
        self.assertEqual(page._clip().note_count, avant)
        self.assertEqual(atelier.writing_mode(page._project), "complete")

    def test_une_batterie_venue_du_deluge_se_dessine(self):
        from unittest import mock

        from PyQt6.QtTest import QTest
        from PyQt6.QtWidgets import QInputDialog

        page = self._page()
        self._composer(page)
        self._ecrire(page)
        with mock.patch.object(QInputDialog, "getItem",
                               return_value=("Essai", True)):
            self._clic(page._import_button)
        self._onglet(page, 2)
        piste = self._piste(page, "Batterie")
        self._choisir(page._clip_list, 0)
        vue = page._clip_view
        clip = page._clip()
        self.assertIsNotNone(clip.existing)
        self.assertTrue(vue.is_editable())
        rangee = vue.rows()[0]
        libre = next(pas for pas in range(clip.steps) if pas not in {
            int(round(float(s.pos)))
            for s in clip.pattern.tracks.get(rangee, [])})
        avant = clip.note_count
        QTest.mouseClick(vue, Qt.MouseButton.LeftButton,
                         Qt.KeyboardModifier.NoModifier,
                         vue.cell_center(rangee, libre).toPoint())
        _APP.processEvents()
        self.assertEqual(clip.note_count, avant + 1)
        self.assertTrue(piste.is_drums)
        # La grille ne montre que les rangées que ce clip porte dans le
        # morceau : un coup sur une autre ne s'y écrirait pas.
        self.assertEqual(set(vue.rows()), set(clip.rows))


class TestLAtelierStructureAuChoix(AtelierCase):
    """Le menu d'une case, le clip ouvert depuis la grille, la section
    dupliquée."""

    def _grille(self, page):
        projet = self._composer(page)
        self._onglet(page, 3)
        piste = projet.tracks[0]
        self.assertGreaterEqual(len(piste.clips), 2)
        return projet, piste

    def test_le_menu_d_une_case_choisit_le_clip(self):
        page = self._page()
        projet, piste = self._grille(page)
        menu = page.cell_menu(1, piste.uid)
        self._widgets.append(menu)
        actions = [a for a in menu.actions() if not a.isSeparator()]
        libelles = [a.text() for a in actions]
        self.assertEqual([l.split(" ")[0] for l in libelles[:len(piste.clips)]],
                         [c.key for c in piste.clips])
        self.assertIn("Silence", libelles)
        actuel = projet.sections[1].cells.get(piste.uid)
        coche = [a.text().split(" ")[0] for a in actions if a.isChecked()]
        self.assertEqual(coche, [actuel or "Silence"])
        # Un autre clip, d'un seul geste — le dernier de la liste, quand le
        # clic gauche demanderait de les faire défiler tous.
        dernier = [c.key for c in piste.clips if c.key != actuel][-1]
        choix = next(a for a in actions
                     if a.text().startswith(dernier + " "))
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            choix.trigger()
            _APP.processEvents()
        self.assertEqual(projet.sections[1].cells.get(piste.uid), dernier)
        self.assertEqual(page._section, 1)
        # Le silence.
        menu = page.cell_menu(1, piste.uid)
        self._widgets.append(menu)
        next(a for a in menu.actions() if a.text() == "Silence").trigger()
        _APP.processEvents()
        self.assertNotIn(piste.uid, projet.sections[1].cells)
        self._clic(page._undo_button)
        self.assertEqual(page._project.sections[1].cells.get(piste.uid),
                         dernier)

    def test_un_clic_droit_ouvre_le_menu_de_la_case(self):
        from unittest import mock

        from PyQt6.QtCore import QPoint
        from PyQt6.QtTest import QTest
        from PyQt6.QtWidgets import QMenu

        page = self._page()
        projet, piste = self._grille(page)
        m = page._matrix
        avant = dict(projet.sections[2].cells)
        with mock.patch.object(QMenu, "exec", return_value=None) as ouvre:
            QTest.mouseClick(m, Qt.MouseButton.RightButton,
                             Qt.KeyboardModifier.NoModifier,
                             QPoint(m.LABEL_W + 2 * m.COL_W + m.COL_W // 2,
                                    m.HEAD_H + m.ROW_H // 2))
            _APP.processEvents()
        self.assertEqual(ouvre.call_count, 1)
        self.assertEqual(page._section, 2)
        # Le clic droit seul ne change rien : c'est le menu qui choisit.
        self.assertEqual(projet.sections[2].cells, avant)

    def test_ouvrir_le_clip_depuis_la_grille(self):
        page = self._page()
        projet, _batterie = self._grille(page)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        rang = next(i for i, s in enumerate(projet.sections)
                    if s.cells.get(basse.uid))
        cle = projet.sections[rang].cells[basse.uid]
        menu = page.cell_menu(rang, basse.uid)
        self._widgets.append(menu)
        voir = next(a for a in menu.actions()
                    if a.text().startswith("Ouvrir le clip"))
        voir.trigger()
        _APP.processEvents()
        self.assertEqual(page.current_step(), 2)
        self.assertEqual((page._track().uid, page._clip().key),
                         (basse.uid, cle))
        self.assertEqual(page._matrix.track(), basse.uid)

    def test_une_case_muette_n_a_pas_de_clip_a_ouvrir(self):
        page = self._page()
        projet, piste = self._grille(page)
        projet.sections[0].cells.pop(piste.uid, None)
        menu = page.cell_menu(0, piste.uid)
        self._widgets.append(menu)
        self.assertFalse(any(a.text().startswith("Ouvrir le clip")
                             for a in menu.actions()))

    def test_dupliquer_la_section(self):
        page = self._page()
        projet, _piste = self._grille(page)
        self._case(page, 1, -1)
        source = projet.sections[1]
        noms = [s.name for s in projet.sections]
        self._clic(page._copy_section_button)
        self.assertEqual(len(projet.sections), len(noms) + 1)
        copie = projet.sections[2]
        self.assertEqual((copie.bars, copie.cells), (source.bars,
                                                    source.cells))
        self.assertNotIn(copie.name, noms)
        self.assertEqual(page._section, 2)
        self.assertEqual(page._section_name.text(), copie.name)
        self.assertIn("la copie", self.messages[-1])
        self._clic(page._undo_button)
        self.assertEqual([s.name for s in page._project.sections], noms)


class TestLeVolumeDUnePisteDansLAtelier(AtelierCase):
    """Le curseur de volume de l'étape Sons."""

    def test_le_curseur_regle_le_synthe_et_survit_a_un_autre_son(self):
        from delugeapp.core import atelier

        page = self._page()
        self._composer(page)
        self._onglet(page, 1)
        piste = self._piste(page, "Basse")
        self.assertTrue(page._volume_host.isVisibleTo(page))
        self.assertEqual(page._volume.value(), atelier.track_volume(piste))
        page._volume.setValue(18)
        _APP.processEvents()
        self.assertEqual((atelier.track_volume(piste), piste.level), (18, 18))
        self.assertTrue(page._volume_text.text().startswith("18 · "))
        self.assertIn("dB", page._volume_text.text())
        # Un autre son : la piste garde le volume qu'on lui a choisi.
        self._clic(page._other_sound_button)
        self.assertEqual(atelier.track_volume(page._track()), 18)
        self.assertEqual(page._volume.value(), 18)
        # Et le geste se défait.
        self._clic(page._undo_button)
        self._clic(page._undo_button)
        self.assertIsNone(page._track().level)
        self.assertEqual(page._volume.value(),
                         atelier.track_volume(page._track()))

    def test_un_son_repris_prend_le_volume_de_la_piste(self):
        """Le son d'avant revient de la liste des sons essayés avec son
        propre volume : c'est celui choisi pour la piste qui vaut."""
        from delugeapp.core import atelier

        page = self._page()
        self._composer(page)
        self._onglet(page, 1)
        piste = self._piste(page, "Basse")
        premier = piste.preset.name
        d_origine = atelier.track_volume(piste)
        voulu = 18 if d_origine != 18 else 19
        self._clic(page._other_sound_button)
        page._volume.setValue(voulu)
        _APP.processEvents()
        self.assertIn(premier, page._history_box.itemText(0))
        self._clic(page._history_button)
        self.assertEqual(page._track().preset.name, premier)
        self.assertEqual(atelier.track_volume(page._track()), voulu)
        self.assertEqual(page._volume.value(), voulu)

    def test_le_curseur_regle_le_kit(self):
        from delugeapp.core import atelier, render

        page = self._page()
        projet = self._composer(page)
        self._onglet(page, 1)
        piste = self._piste(page, "Batterie")
        if piste.kit is None:
            self.skipTest("la carte jetable n'a pas donné de kit")
        avant = render.kit_gain(piste.kit)
        page._volume.setValue(20)
        _APP.processEvents()
        self.assertEqual(atelier.track_volume(piste), 20)
        self.assertLess(render.kit_gain(piste.kit), avant)
        self.assertIs(projet.track(piste.uid), piste)

    def test_une_piste_midi_n_a_pas_de_curseur(self):
        page = self._page()
        self._composer(page, basse_midi=True)
        self._onglet(page, 1)
        self._piste(page, "Basse")
        self.assertFalse(page._volume_host.isVisibleTo(page))
        self._piste(page, "Accords")
        self.assertTrue(page._volume_host.isVisibleTo(page))


class TestLesRangeesDuKitSEcoutent(EcouteCase):
    """[Écouter la rangée], et le son tiré qui s'entend aussitôt."""

    def _kit(self, page):
        self._composer(page)
        self._onglet(page, 1)
        piste = self._piste(page, "Batterie")
        if piste.kit is None:
            self.skipTest("la carte jetable n'a pas donné de kit")
        return piste

    def test_ecouter_la_rangee(self):
        page = self._page()
        self._kit(page)
        self.assertFalse(page._listen_row_button.isEnabled())
        self._choisir(page._kit_rows, 0)
        self.assertTrue(page._listen_row_button.isEnabled())
        self.assertEqual(self.lecteur.joues, [],
                         "sans l'écoute au clic, choisir ne joue rien")
        self._clic(page._listen_row_button)
        audio, boucle = self._joue()
        self.assertFalse(boucle)
        self.assertGreater(float(np.abs(audio).max()), 0.01)

    def test_choisir_une_rangee_la_joue_si_l_ecoute_au_clic_est_reglee(self):
        page = self._page()
        self._kit(page)
        self.ctx.settings.autoplay = True
        self._choisir(page._kit_rows, 0)
        self._joue()

    def test_choisir_l_echantillon_d_une_rangee(self):
        """Le son choisi dans la liste prend la rangée, s'entend, et se
        défait (13 novembre 2026)."""
        from unittest import mock

        from delugeapp.core import kitgen
        from delugeapp.ui.rowsampledialog import RowSampleDialog

        page = self._page()
        piste = self._kit(page)
        self.assertFalse(page._pick_row_button.isEnabled())
        rang = next((i for i, r in enumerate(piste.kit.rows)
                     if len(kitgen.row_candidates(piste.kit, i, self.lib,
                                                  "techno")) > 1), None)
        if rang is None:
            self.skipTest("la carte jetable n'a qu'un son par rôle")
        self._choisir(page._kit_rows, rang)
        self.assertTrue(page._pick_row_button.isEnabled())
        avant = piste.kit.rows[rang].file_name
        self.lecteur.play_file = lambda chemin, loop=False: None
        with mock.patch.object(RowSampleDialog, "exec", _choisir_le_dernier):
            self._clic(page._pick_row_button)
        self.assertNotEqual(page._track().kit.rows[rang].file_name, avant)
        self._joue()                       # le son tiré s'entend aussitôt
        self._clic(page._undo_button)
        self.assertEqual(page._track().kit.rows[rang].file_name, avant)


class TestLesBrouillonsDansLAtelier(AtelierCase):
    """Un morceau remplacé ou écrit rejoint les brouillons, et s'y rouvre."""

    def _brouillons(self):
        from delugeapp.core import atelierstore
        from delugeapp.ui.pages.atelier import drafts_dir

        return atelierstore.entries(drafts_dir())

    def _recomposer(self, page, genre):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        self._onglet(page, 0)
        self._clic(page._genre_buttons[genre])
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes
                               ) as question:
            self._clic(page._compose_button)
        return question

    def _ouvrir(self, page, rang=0):
        """Ouvre la liste des brouillons et clique [Ouvrir] sur une ligne."""
        from unittest import mock

        from PyQt6.QtWidgets import QDialog

        from delugeapp.ui.draftsdialog import DraftsDialog

        vus = {}

        def choisir(dialogue):
            vus["lignes"] = [dialogue._list.item(i).text()
                             for i in range(dialogue._list.count())]
            dialogue._list.setCurrentRow(rang)
            _APP.processEvents()
            vus["ouvrable"] = dialogue._open_button.isEnabled()
            dialogue._open_button.click()
            return (QDialog.DialogCode.Accepted if dialogue.chosen()
                    else QDialog.DialogCode.Rejected)

        with mock.patch.object(DraftsDialog, "exec", choisir):
            self._clic(page._drafts_button)
        return vus

    def test_le_menu_morceau_ouvre_et_retrouve(self):
        """« Morceau », dans la barre : ouvrir un morceau du Deluge, les
        brouillons — de n'importe quelle étape."""
        from unittest import mock

        from PyQt6.QtWidgets import QInputDialog

        from delugeapp.ui.draftsdialog import DraftsDialog

        page = self._page()
        self._composer(page)
        self._onglet(page, 3)
        actions = {a.text(): a for a in page._song_bar.menu().actions()}
        self.assertEqual(list(actions), ["Ouvrir un morceau du Deluge…",
                                         "Brouillons…"])
        with mock.patch.object(DraftsDialog, "exec",
                               return_value=0) as liste:
            with self.assertNoLogs("delugeapp.ui", level="ERROR"):
                actions["Brouillons…"].trigger()
                _APP.processEvents()
        self.assertEqual(liste.call_count, 1)
        with mock.patch.object(QInputDialog, "getItem",
                               return_value=("M", True)):
            with self.assertNoLogs("delugeapp.ui", level="ERROR"):
                actions["Ouvrir un morceau du Deluge…"].trigger()
                _APP.processEvents()
        self.assertEqual(page._project.song_rel, "SONGS/M.XML")
        self.assertEqual(page.current_stage(), 1)

    def test_une_adresse_mene_a_une_etape_ou_a_une_vue(self):
        page = self._page()
        self._composer(page)
        for adresse, etape, vue in (("Structurer", 2, 3), ("Clips", 1, 2),
                                    ("sortir", 5, 4), ("Sons", 1, 1),
                                    ("Idée", 0, 0), ("Structure", 2, 3),
                                    ("Mixer", 3, 5)):
            with self.subTest(adresse=adresse):
                page.focus_on(adresse)
                _APP.processEvents()
                self.assertEqual((page.current_stage(), page.current_step()),
                                 (etape, vue))
        page.focus_on("n'importe quoi")
        self.assertEqual(page.current_stage(), 3)

    def test_recomposer_range_l_ancien_morceau(self):
        page = self._page()
        self.assertEqual(self._brouillons(), [])
        premier = self._composer(page, genre="techno")
        self._onglet(page, 1)
        self._piste(page, "Basse")
        self._clic(page._other_sound_button)
        question = self._recomposer(page, "house")
        self.assertIn("brouillons", question.call_args.args[2])
        fiches = self._brouillons()
        self.assertEqual([(f.ident, f.name, f.worked) for f in fiches],
                         [(premier.ident, "ATELIER TECHNO", True)])
        self.assertNotEqual(page._project.ident, premier.ident)

    def test_un_brouillon_se_rouvre_tel_quel(self):
        page = self._page()
        premier = self._composer(page, genre="techno")
        self._onglet(page, 1)
        piste = self._piste(page, "Basse")
        self._clic(page._other_sound_button)
        son = page._track().preset.name
        page._volume.setValue(17)
        self._onglet(page, 3)
        page._song_name.setText("MON TECHNO")
        self._recomposer(page, "house")
        second = page._project

        vus = self._ouvrir(page)
        self.assertTrue(vus["ouvrable"])
        self.assertTrue(vus["lignes"][0].startswith("MON TECHNO\n"),
                        vus["lignes"])
        self.assertIn("Techno", vus["lignes"][0])
        repris = page._project
        self.assertEqual(repris.ident, premier.ident)
        self.assertEqual(repris.style.genre, "techno")
        basse = repris.track(piste.uid)
        self.assertEqual(basse.preset.name, son)
        self.assertEqual(basse.level, 17)
        self.assertEqual(page._song_name.text(), "MON TECHNO")
        self.assertTrue(page._genre_buttons["techno"].isChecked())
        self.assertIn("MON TECHNO", self.messages[-1])
        # Le morceau qu'on quittait a pris sa place parmi les brouillons.
        self.assertEqual({f.ident for f in self._brouillons()},
                         {premier.ident, second.ident})
        # Et l'ouverture se défait.
        self._clic(page._undo_button)
        self.assertEqual(page._project.ident, second.ident)

    def test_le_morceau_en_cours_ne_se_rouvre_pas_sur_lui_meme(self):
        page = self._page()
        self._composer(page)
        self._ecrire(page)
        avant = page._project
        vus = self._ouvrir(page)
        self.assertFalse(vus["ouvrable"])
        self.assertIn("le morceau en cours", vus["lignes"][0])
        self.assertIs(page._project, avant)

    def test_ecrire_range_le_morceau_sous_son_nom(self):
        page = self._page()
        projet = self._composer(page)
        self._ecrire(page, "MONESSAI")
        fiches = self._brouillons()
        self.assertEqual([(f.ident, f.name) for f in fiches],
                         [(projet.ident, "MONESSAI")])
        self.assertTrue(fiches[0].meta["written"])
        # Le nom écrit devient celui du morceau : la prochaine écriture le
        # propose.
        self.assertEqual(page._song_name.text(), "MONESSAI")

    def test_ouvrir_un_morceau_du_deluge_range_celui_en_cours(self):
        page = self._page()
        projet = self._composer(page)
        self.assertTrue(page.open_song("SONGS/M.XML"))
        self.assertEqual([f.ident for f in self._brouillons()],
                         [projet.ident])

    def test_supprimer_un_brouillon_demande_puis_efface(self):
        from unittest import mock

        from PyQt6.QtWidgets import QDialog, QMessageBox

        from delugeapp.ui.draftsdialog import DraftsDialog

        page = self._page()
        self._composer(page, genre="techno")
        self._recomposer(page, "house")
        self.assertEqual(len(self._brouillons()), 1)
        restes = {}

        def supprimer(reponse):
            def geste(dialogue):
                dialogue._list.setCurrentRow(0)
                with mock.patch.object(QMessageBox, "question",
                                       return_value=reponse):
                    dialogue._delete_button.click()
                    _APP.processEvents()
                restes["lignes"] = dialogue.idents()
                return QDialog.DialogCode.Rejected
            return geste

        with mock.patch.object(DraftsDialog, "exec",
                               supprimer(QMessageBox.StandardButton.No)):
            self._clic(page._drafts_button)
        self.assertEqual(len(self._brouillons()), 1, "supprimé sans accord")
        with mock.patch.object(DraftsDialog, "exec",
                               supprimer(QMessageBox.StandardButton.Yes)):
            self._clic(page._drafts_button)
        self.assertEqual(self._brouillons(), [])
        self.assertEqual(restes["lignes"], [])
        self.assertIn("Brouillon supprimé", self.messages[-1])

    def test_la_liste_vide_le_dit(self):
        from delugeapp.ui.draftsdialog import DraftsDialog

        dialogue = DraftsDialog([])
        self._widgets.append(dialogue)
        self.assertEqual(dialogue.idents(), [])
        self.assertIn("Aucun brouillon", dialogue._list.item(0).text())
        self.assertFalse(dialogue._open_button.isEnabled())
        self.assertFalse(dialogue._delete_button.isEnabled())

    def test_un_brouillon_illisible_le_dit_sans_rien_remplacer(self):
        from delugeapp.ui.pages.atelier import drafts_dir

        page = self._page()
        projet = self._composer(page)
        base = drafts_dir()
        base.mkdir(parents=True, exist_ok=True)
        (base / ("%s.pickle" % ("ab" * 16))).write_bytes(b"pas un brouillon")
        self.assertFalse(page.open_draft("ab" * 16))
        self.assertIn("ne se relit pas", self.messages[-1])
        self.assertIs(page._project, projet)


# --------------------------------------------------------------------------- #
# Le pont vers le DAW
# --------------------------------------------------------------------------- #

class TestDawPage(PageCase):
    """La page DAW, **en cliquant** ses boutons. Les dialogues — un dossier,
    un projet, un nom, un accord — sont remplacés le temps du clic ; sans
    remplacement, les remparts répondent « non » ou « annuler »."""

    def _morceau(self) -> str:
        """Un morceau de deux notes, écrit et indexé sur la carte factice."""
        from delugeapp.core import songwriter as sw
        from delugeapp.core.model import Note
        from delugeapp.core.scan import index_songs

        basse = sw.synth_track(SynthPreset.new("BASSE"))
        spec = sw.SongSpec(name="Pont", bpm=124.0, tracks=[basse], clips=[
            sw.ClipSpec(track=0, length=sw.BAR, rows={
                48: [Note(pos=0, length=96, velocity=100)],
                55: [Note(pos=192, length=96, velocity=90)]})])
        fait = sw.write_song(self.sd, spec, apply=True)
        self.assertTrue(fait.applied, fait.error)
        index_songs(self.sd, self.lib, [self.sd.abs(fait.rel)])
        return fait.rel

    def _page(self):
        from delugeapp.ui.pages.daw import DawPage

        rel = self._morceau()
        page = self.open(DawPage)
        _APP.processEvents()
        return page, rel

    def _messages(self, page) -> list:
        messages: list = []
        page.status.connect(messages.append)
        return messages

    # -- vers le DAW ----------------------------------------------------- #

    def test_vers_le_daw_ecrit_un_dossier_neuf(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog, QMessageBox

        page, rel = self._page()
        self.assertTrue(page._to_list.select(rel))
        _APP.processEvents()
        self.assertIn("124", page._to_info.text())
        # Pas d'export de la machine pour ce morceau : la case est grisée.
        self.assertFalse(page._stems_machine.isEnabled())
        dossier = Path(self._tmp.name) / "pour le daw"
        dossier.mkdir()
        carte_avant = sorted(p.name for p in (self.root / "SONGS").iterdir())
        bilans: list = []
        with mock.patch.object(QFileDialog, "getExistingDirectory",
                               return_value=str(dossier)), \
                mock.patch.object(QMessageBox, "information",
                                  side_effect=lambda *a: bilans.append(a)):
            page._export_button.click()
            self.assertTrue(_attendre_les_fils(lambda: bilans))
        self.assertIn("Dossier écrit", bilans[0][2])
        sous = [d for d in dossier.iterdir() if d.is_dir()]
        self.assertEqual(len(sous), 1)
        suffixes = {p.suffix for p in sous[0].iterdir()}
        self.assertLessEqual({".mid", ".dawproject", ".rpp", ".txt"},
                             suffixes)
        self.assertEqual(sorted(p.name for p in
                                (self.root / "SONGS").iterdir()), carte_avant)

    def test_sans_dossier_ni_format_rien_n_est_ecrit(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        page, rel = self._page()
        messages = self._messages(page)
        page._to_list.select(rel)
        _APP.processEvents()
        # Le choix du dossier est annulé : aucun travail ne part.
        with mock.patch.object(QFileDialog, "getExistingDirectory",
                               return_value=""):
            page._export_button.click()
        _APP.processEvents()
        from delugeapp.ui import tasks

        self.assertEqual(tasks.active_count(), 0)
        for case in page._formats.values():
            case.setChecked(False)
        page._export_button.click()
        self.assertIn("Cochez au moins un format.", messages)

    def test_les_pistes_exportees_par_la_machine_sont_jointes(self):
        from delugeapp.core import daw

        page, rel = self._page()
        # La machine range un export dans TRACKS, puis TRACKS-00… : le
        # dernier est celui qu'on joint.
        base = self.root / "SAMPLES" / "EXPORTS" / Path(rel).stem
        for dossier, nom in (("TRACKS", "ANCIEN.WAV"),
                             ("TRACKS-00", "NEUF.WAV")):
            (base / dossier).mkdir(parents=True)
            wav.write(base / dossier / nom, np.zeros(441, np.float32), 44100)
        self.assertEqual([p.name for p in daw.machine_stems(self.sd,
                                                            Path(rel).stem)],
                         ["NEUF.WAV"])
        page._to_list.select(rel)
        _APP.processEvents()
        self.assertTrue(page._stems_machine.isEnabled())
        self.assertIn("TRACKS-00", page._stems_note.text())

    # -- depuis le DAW --------------------------------------------------- #

    def _projet_midi(self) -> Path:
        from delugeapp.core import midifile

        chemin = Path(self._tmp.name) / "projet.mid"
        lead = midifile.MidiTrack(name="Lead", channel=0)
        for i in range(8):
            lead.add(i * 480, 60 + i, 100, 240)
        batterie = midifile.MidiTrack(name="Drums", channel=9)
        for i in range(8):
            batterie.add(i * 480, 36 if i % 2 == 0 else 38, 100, 120)
        midifile.write_midi(chemin, [lead, batterie], bpm=100, ppq=480)
        return chemin

    def test_depuis_le_daw_ecrit_un_nouveau_morceau(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

        from delugeapp.core import daw

        page, _rel = self._page()
        page._tabs.setCurrentIndex(1)
        with mock.patch.object(QFileDialog, "getOpenFileName",
                               return_value=(str(self._projet_midi()), "")):
            page._open_project_button.click()
        _APP.processEvents()
        self.assertEqual(page._import_table.rowCount(), 2)
        self.assertEqual([c.kind for c in page.import_choices()],
                         ["synth", "kit"])
        avant = set((self.root / "SONGS").iterdir())
        oui = QMessageBox.StandardButton.Yes
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("Depuis le DAW", True)), \
                mock.patch.object(QMessageBox, "question", return_value=oui):
            page._import_button.click()
        _APP.processEvents()
        nouveaux = set((self.root / "SONGS").iterdir()) - avant
        self.assertEqual(len(nouveaux), 1)
        relu = daw.from_deluge(nouveaux.pop())
        self.assertEqual(round(relu.bpm), 100)
        self.assertEqual([t.kind for t in relu.tracks], ["synth", "kit"])

    def test_une_piste_laissee_de_cote_n_est_pas_ecrite(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        page, _rel = self._page()
        with mock.patch.object(QFileDialog, "getOpenFileName",
                               return_value=(str(self._projet_midi()), "")):
            page._open_project_button.click()
        combo = page._import_table.cellWidget(1, 2)
        combo.setCurrentIndex(combo.count() - 1)        # « Laisser de côté »
        self.assertEqual([c.kind for c in page.import_choices()],
                         ["synth", "skip"])
        # Le nom n'est pas donné : rien n'est écrit.
        from PyQt6.QtWidgets import QInputDialog

        avant = sorted(p.name for p in (self.root / "SONGS").iterdir())
        with mock.patch.object(QInputDialog, "getText",
                               return_value=("", False)):
            page._import_button.click()
        self.assertEqual(sorted(p.name for p in
                                (self.root / "SONGS").iterdir()), avant)

    def test_un_projet_illisible_le_dit(self):
        from unittest import mock

        from PyQt6.QtWidgets import QFileDialog

        page, _rel = self._page()
        messages = self._messages(page)
        abime = Path(self._tmp.name) / "abime.als"
        abime.write_bytes(b"pas un set")
        with mock.patch.object(QFileDialog, "getOpenFileName",
                               return_value=(str(abime), "")):
            page._open_project_button.click()
        self.assertTrue(any(m.startswith("Projet illisible") for m in
                            messages), messages)
        self.assertEqual(page._import_table.rowCount(), 0)

    # -- jouer ensemble -------------------------------------------------- #

    def test_jouer_ensemble_ecrit_une_copie_avec_accord(self):
        from unittest import mock

        from PyQt6.QtWidgets import QMessageBox

        from delugeapp.core import dawlive

        page, rel = self._page()
        page._tabs.setCurrentIndex(2)
        self.assertTrue(page._live_list.select(rel))
        _APP.processEvents()
        combo = page._live_table.cellWidget(0, 2)
        self.assertEqual(combo.currentData(), 0)            # canal 1
        combo.setCurrentIndex(combo.findData(4))             # canal 5
        original = (self.root / rel).read_bytes()
        # Sans accord : rien.
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.No):
            page._live_button.click()
        self.assertFalse((self.root / "SONGS" / "Pont DAW.XML").exists())
        with mock.patch.object(QMessageBox, "question",
                               return_value=QMessageBox.StandardButton.Yes):
            page._live_button.click()
        self.assertEqual((self.root / rel).read_bytes(), original)
        routes = dawlive.read_routes(self.sd, "SONGS/Pont DAW.XML")
        self.assertEqual(routes[0].existing, 4)

    def test_le_mode_d_emploi_suit_le_daw_choisi(self):
        page, _rel = self._page()
        page._daw_choice.setCurrentIndex(0)
        self.assertIn("MIDI To", page._steps.text())
        page._daw_choice.setCurrentIndex(1)
        self.assertNotIn("MIDI To", page._steps.text())
        self.assertIn("Clock", page._steps.text())


# --------------------------------------------------------------------------- #
# Le hub MIDI
# --------------------------------------------------------------------------- #

def _ports_simules():
    """Le module ``tests/ports_simules.py``, quelle que soit la façon dont la
    suite est lancée."""
    import importlib
    import sys

    dossier = str(Path(__file__).resolve().parent)
    if dossier not in sys.path:
        sys.path.insert(0, dossier)
    return importlib.import_module("ports_simules")


CLAVIER, SURFACE, BOUCLE = "KeyStep 37", "Launchpad Mini", "loopMIDI Port"
SYNTHE_GS = "Microsoft GS Wavetable Synth"


class HubCase(PageCase):
    """La page Hub MIDI, **en cliquant**, sur des ports simulés : un
    clavier, une surface de contrôle, le Deluge et le synthé de Windows.

    Le hub du contexte est posé avant la page ; il s'arrête avec le test
    (``PageCase.tearDown``). Aucun port réel n'est visible de toute façon.
    """

    ENTREES = ("@deluge", CLAVIER, SURFACE)
    SORTIES = ("@deluge", SYNTHE_GS)

    def setUp(self):
        super().setUp()
        # Les ports simulés valent une machine qui parle MIDI : hors de
        # Windows, ``midiport`` répond que non, et la page affichait « le
        # hub attend Windows » (vu sur GitHub, Linux et macOS, 14 novembre
        # 2026).
        from unittest import mock

        from delugeapp.core import midiport

        patch = mock.patch.object(midiport, "available", lambda: True)
        patch.start()
        self.addCleanup(patch.stop)

    def _hub(self, entrees=None, sorties=None):
        from delugeapp.core import midifollow, midihub

        self.ports = _ports_simules().FauxPorts(
            self.ENTREES if entrees is None else entrees,
            self.SORTIES if sorties is None else sorties)
        self.ctx.hub = midihub.MidiHub(self.ports)
        self.suivi = midifollow.FollowSettings(channel_a=1, kit_root_note=36,
                                               feedback="a")
        self.ctx.hub.set_follow(self.suivi, 1)
        # La page relit les réglages de la carte en s'affichant : ici, elle
        # garde ceux du test.
        self.ctx.refresh_hub_follow = lambda: None
        return self.ctx.hub

    def _page(self, entrees=None, sorties=None):
        from delugeapp.ui.pages.hub import HubPage

        if getattr(self.ctx, "hub", None) is None:
            self._hub(entrees, sorties)
        page = self.open(HubPage)
        self.messages = []
        page.status.connect(self.messages.append)
        return page

    def _clic(self, bouton):
        self.assertTrue(bouton.isEnabled(), _libelle(bouton))
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            bouton.click()
            _APP.processEvents()

    def _pad(self, page, source, dest, bouton=Qt.MouseButton.LeftButton):
        """Un clic sur le pad au croisement de ``source`` et ``dest``."""
        from PyQt6.QtTest import QTest

        centre = page._matrix.cell_center(source, dest)
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            QTest.mouseClick(page._matrix, bouton,
                             Qt.KeyboardModifier.NoModifier, centre.toPoint())
            _APP.processEvents()

    def _choisir(self, liste, donnee):
        """Choisit dans une liste déroulante, comme la souris le ferait."""
        rang = liste.findData(donnee)
        self.assertGreaterEqual(rang, 0, "%r absent de la liste" % (donnee,))
        liste.setCurrentIndex(rang)
        with self.assertNoLogs("delugeapp.ui", level="ERROR"):
            liste.activated.emit(rang)
            _APP.processEvents()

    def _jouer(self, page, nom, status, d1=0, d2=0):
        self.ports.jouer(nom, status, d1, d2)
        self.assertTrue(self.ctx.hub.flush())
        page._beat()

    def _recus(self, nom="@deluge"):
        return self.ports.sorties_ouvertes[nom].recus

    def _etat(self, page, source, dest):
        cellule = page._matrix._cells.get((source, dest))
        return None if cellule is None else (cellule.state, cellule.tag)


class TestLeHubBranche(HubCase):
    """La grille : un clic branche, un clic choisit, et ce qui passe se
    voit."""

    def test_la_grille_montre_les_ports_du_hub(self):
        page = self._page()
        self.assertEqual(page._matrix.sources(), ["@deluge", CLAVIER, SURFACE])
        self.assertEqual(page._matrix.destinations(), ["@deluge", SYNTHE_GS])
        self.assertTrue(page._matrix_area.isVisibleTo(page))
        self.assertIn("aucun branchement", page._state_label.text())
        # Le Deluge ne se branche pas sur lui-même : son croisement ne
        # répond pas.
        self._pad(page, "@deluge", "@deluge")
        self.assertEqual(self.ctx.hub.routes, [])

    def test_un_clic_sur_un_pad_eteint_branche_le_clavier_sur_le_deluge(self):
        from delugeapp import config
        from delugeapp.core import midihub

        page = self._page()
        self._pad(page, CLAVIER, "@deluge")
        routes = self.ctx.hub.routes
        self.assertEqual(len(routes), 1)
        self.assertEqual((routes[0].source, routes[0].dest, routes[0].follow),
                         (CLAVIER, "@deluge", "a"))
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"),
                         ("active", "A"))
        self.assertEqual(page._matrix.selected(), (CLAVIER, "@deluge"))
        self.assertIn("Branché", self.messages[-1])
        self.assertTrue(page._form.isVisibleTo(page))
        self.assertIn(CLAVIER, page._route_title.text())
        # Le branchement est retenu pour la prochaine séance.
        marche, lus = midihub.load_config(config.HUB_PATH)
        self.assertTrue(marche)
        self.assertEqual([r.uid for r in lus], [routes[0].uid])

    def test_ce_que_le_clavier_joue_arrive_au_deluge_et_se_voit(self):
        self.ctx.settings.interface_level = "avance"
        page = self._page()
        self._pad(page, CLAVIER, "@deluge")
        page._beat()                      # un premier relevé des compteurs
        self._jouer(page, CLAVIER, 0x90 | 3, 60, 96)
        self.assertEqual(self._recus(), [(0x90, 60, 96)])
        matrice = page._matrix
        self.assertGreater(matrice._eclat("c", CLAVIER, "@deluge"), 0.0)
        self.assertGreater(matrice._eclat("s", CLAVIER), 0.0)
        self.assertGreater(matrice._eclat("d", "@deluge"), 0.0)
        self.assertEqual(matrice._eclat("s", SURFACE), 0.0)
        ligne = page._monitor_list.item(page._monitor_list.count() - 1).text()
        self.assertIn("KeyStep 37 — note Do3, force 96 (canal 4)", ligne)
        self.assertIn("→ 1", ligne)
        self.assertIn("1 message relayé", page._stats_label.text())

    def test_un_clic_sur_un_pad_allume_le_choisit_sans_le_changer(self):
        page = self._page()
        self._pad(page, CLAVIER, "@deluge")
        self._pad(page, SURFACE, SYNTHE_GS)
        self.assertEqual(page._matrix.selected(), (SURFACE, SYNTHE_GS))
        self._pad(page, CLAVIER, "@deluge")
        self.assertEqual(page._matrix.selected(), (CLAVIER, "@deluge"))
        self.assertEqual(len(self.ctx.hub.routes), 2)
        self.assertEqual(self._etat(page, SURFACE, SYNTHE_GS),
                         ("active", "="))

    def test_le_menu_d_un_pad_le_coupe_puis_le_retire(self):
        page = self._page()
        self._pad(page, CLAVIER, "@deluge")
        self.assertIsNone(page.cell_menu(SURFACE, "@deluge"))
        menu = page.cell_menu(CLAVIER, "@deluge")
        self.assertEqual([a.text() for a in menu.actions()],
                         ["Couper", "Retirer le branchement"])
        menu.actions()[0].trigger()
        _APP.processEvents()
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"), ("off", "A"))
        menu = page.cell_menu(CLAVIER, "@deluge")
        self.assertEqual(menu.actions()[0].text(), "Remettre en service")
        menu.actions()[1].trigger()
        _APP.processEvents()
        self.assertEqual(self.ctx.hub.routes, [])
        self.assertFalse(page._form.isVisibleTo(page))
        self.assertIn("Aucun branchement choisi", page._route_title.text())

    def test_un_clavier_relie_a_rien_est_propose(self):
        page = self._page()
        self.assertTrue(page._suggest_button.isVisibleTo(page))
        self.assertFalse(page._connect_button.isVisibleTo(page))
        self.assertIn(CLAVIER, page._offer_label.text())
        self._clic(page._suggest_button)
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"),
                         ("active", "A"))
        # Reste la surface : c'est elle que la page propose ensuite.
        self.assertIn(SURFACE, page._offer_label.text())
        self._clic(page._suggest_button)
        self.assertFalse(page._offer.isVisibleTo(page))

    def test_un_deluge_detecte_mais_pas_connecte_se_connecte_d_ici(self):
        self._hub(entrees=(CLAVIER,), sorties=(SYNTHE_GS,))
        self.ports.deluge_au_bout = True
        page = self._page()
        self.assertTrue(page._connect_button.isVisibleTo(page))
        self.assertFalse(page._suggest_button.isVisibleTo(page))
        self.assertIn("pas connecté", page._offer_label.text())
        # Aucun port réel n'est visible : la connexion échoue sans lever,
        # et la barre d'état dit où l'on en est.
        self._clic(page._connect_button)
        self.assertIn("Deluge", self.messages[-1])

    def test_sans_appareil_la_page_dit_quoi_brancher(self):
        page = self._page(entrees=(), sorties=(SYNTHE_GS,))
        self.assertFalse(page._matrix_area.isVisibleTo(page))
        self.assertIn("Branchez un clavier", page._hint.text())
        self.assertFalse(page._offer.isVisibleTo(page))
        self.assertIn("Aucun port virtuel", page._daw_label.text())

    def test_un_appareil_qui_arrive_parait_sans_rien_cliquer(self):
        page = self._page(entrees=(CLAVIER,), sorties=("@deluge",))
        self.ports.entrees.append(BOUCLE)
        self.ports.sorties.append(BOUCLE)
        self.ctx.hub.rescan()             # le battement de la fenêtre
        page._beat()
        self.assertIn(BOUCLE, page._matrix.sources())
        self.assertIn(BOUCLE, page._matrix.destinations())
        self.assertIn("« loopMIDI Port »", page._daw_label.text())
        # Un port virtuel rend ce qu'on lui envoie : pas sur lui-même.
        self._pad(page, BOUCLE, BOUCLE)
        self.assertEqual(self.ctx.hub.routes, [])

    def test_un_branchement_qui_attend_son_appareil_le_dit(self):
        page = self._page()
        self._pad(page, SURFACE, SYNTHE_GS)
        self.ports.entrees.remove(SURFACE)
        self.ctx.hub.rescan()
        page._beat()
        self.assertEqual(self._etat(page, SURFACE, SYNTHE_GS),
                         ("waiting", "="))
        self.assertIn("La source n'est pas branchée", page._route_text.text())
        self.assertIn("la source n'est pas branchée".capitalize(),
                      page._matrix.tip_at(
                          *self._point(page, SURFACE, SYNTHE_GS)))

    @staticmethod
    def _point(page, source, dest):
        centre = page._matrix.cell_center(source, dest)
        return centre.x(), centre.y()

    def test_les_infobulles_de_la_grille(self):
        page = self._page()
        self.assertEqual(page._matrix.tip_at(*self._point(
            page, CLAVIER, "@deluge")),
            "Cliquer pour brancher « KeyStep 37 » sur « Deluge »")
        self.assertIn("lui-même", page._matrix.tip_at(*self._point(
            page, "@deluge", "@deluge")))
        self._pad(page, CLAVIER, "@deluge")
        bulle = page._matrix.tip_at(*self._point(page, CLAVIER, "@deluge"))
        self.assertIn("« KeyStep 37 » vers « Deluge »", bulle)
        self.assertIn("En service.", bulle)
        self.assertEqual(page._matrix.tip_at(2.0, 2.0), "")


class TestLaFicheDuBranchement(HubCase):
    """Le branchement choisi se règle dessous : cible, octave, filtres,
    boutons d'une surface."""

    def _branche(self, source=CLAVIER, dest="@deluge", avance=True):
        if avance:
            self.ctx.settings.interface_level = "avance"
        page = self._page()
        self._pad(page, source, dest)
        return page, self.ctx.hub.routes[0]

    def _route(self):
        return self.ctx.hub.routes[0]

    def test_la_cible_se_choisit_dans_la_liste(self):
        from delugeapp.core import midifollow

        self._hub()
        self.ctx.hub.set_follow(
            midifollow.FollowSettings(channel_a=1, tracks=((2, 7),)), 1)
        page, _route = self._branche()
        liste = page._target_box
        self.assertEqual(liste.currentData(), "follow:a")
        self.assertIn("MIDI Follow A, canal 1", liste.currentText())
        # La piste que la machine a réglée : ce canal va à elle seule.
        self._choisir(liste, "follow:track_2")
        self.assertEqual(self._route().follow, "track_2")
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"),
                         ("active", "P2"))
        self._jouer(page, CLAVIER, 0x90, 60, 100)
        self.assertEqual(self._recus()[-1], (0x90 | 6, 60, 100))
        # Un canal imposé.
        self._choisir(liste, "channel:10")
        self.assertEqual((self._route().follow, self._route().channel_out),
                         ("", 10))
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"),
                         ("active", "10"))

    def test_une_piste_sans_canal_attend_et_la_fiche_dit_quoi_regler(self):
        page, _route = self._branche()
        self._choisir(page._target_box, "follow:track_3")
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"),
                         ("waiting", "P3"))
        self.assertIn("Channel Track 3", page._route_text.text())
        self.assertIn("Le Deluge n'écoute pas cette cible",
                      page._route_text.text())

    def test_le_niveau_simple_ne_montre_que_les_pistes_reglees(self):
        from delugeapp.core import midifollow

        self._hub()
        self.ctx.hub.set_follow(
            midifollow.FollowSettings(channel_a=1, tracks=((4, 9),)), 1)
        page, _route = self._branche(avance=False)
        donnees = [page._target_box.itemData(i)
                   for i in range(page._target_box.count())]
        pistes = [d[7:] for d in donnees if d.startswith("follow:")]
        self.assertEqual(pistes, ["a", "track_4"])
        self.assertFalse(page._fine.isVisibleTo(page))
        self.assertFalse(page._monitor_card.isVisibleTo(page))
        # Le mode avancé les montre toutes, et les réglages fins.
        self.ctx.settings.interface_level = "avance"
        page.apply_level()
        _APP.processEvents()
        donnees = [page._target_box.itemData(i)
                   for i in range(page._target_box.count())]
        self.assertEqual(len([d for d in donnees
                              if d.startswith("follow:")]), 17)
        self.assertTrue(page._fine.isVisibleTo(page))
        self.assertTrue(page._monitor_card.isVisibleTo(page))

    def test_les_octaves_transposent_ce_qui_passe(self):
        page, _route = self._branche()
        self.assertEqual(page._transpose_label.text(), "à la hauteur jouée")
        self._clic(page._octave_up_button)
        self._clic(page._octave_up_button)
        self.assertEqual(self._route().transpose, 24)
        self.assertEqual(page._transpose_label.text(), "+2 octaves")
        self._jouer(page, CLAVIER, 0x90, 60, 100)
        self.assertEqual(self._recus()[-1], (0x90, 84, 100))
        # Changer d'octave touche enfoncée relâche la note où elle sonnait.
        self._clic(page._octave_down_button)
        self.assertIn((0x80, 84, 0), self._recus())
        self.assertEqual(page._transpose_label.text(), "+1 octave")
        page._transpose_spin.setValue(-7)
        _APP.processEvents()
        self.assertEqual(self._route().transpose, -7)
        self.assertEqual(page._transpose_label.text(), "−7 demi-tons")

    def test_en_service_coupe_sans_retirer(self):
        page, _route = self._branche()
        entree = self.ports.ouvertes[CLAVIER]
        self._clic(page._enabled_box)
        self.assertFalse(self._route().enabled)
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"), ("off", "A"))
        self.assertTrue(entree.fermee, "le port du clavier n'est pas rendu")
        self.assertIn("Coupé.", page._route_text.text())
        self._clic(page._enabled_box)
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"),
                         ("active", "A"))

    def test_les_cases_ferment_et_ouvrent_chaque_famille(self):
        page, _route = self._branche()
        self.assertEqual(
            {nom: case.isChecked() for nom, case in page._passes.items()},
            {"notes": True, "bend": True, "controllers": True,
             "programs": False, "clock": False})
        self._clic(page._pass_notes)
        self._clic(page._pass_clock)
        route = self._route()
        self.assertFalse(route.notes)
        self.assertTrue(route.clock)
        self._jouer(page, CLAVIER, 0x90, 60, 100)
        self._jouer(page, CLAVIER, 0xFA)
        self.assertEqual(self._recus(), [(0xFA, 0, 0)])

    def test_l_etendue_et_le_canal_ecoute(self):
        page, _route = self._branche()
        self.assertEqual(page._range_label.text(), "tout le clavier")
        page._low_spin.setValue(48)
        page._high_spin.setValue(72)
        _APP.processEvents()
        route = self._route()
        self.assertEqual((route.low, route.high), (48, 72))
        self.assertEqual(page._range_label.text(), "de Do2 à Do4")
        self._choisir(page._channel_in_box, 2)
        self.assertEqual(self._route().channel_in, 2)
        self._jouer(page, CLAVIER, 0x90, 60, 100)       # canal 1 : écarté
        self._jouer(page, CLAVIER, 0x91, 40, 100)       # hors de l'étendue
        self._jouer(page, CLAVIER, 0x91, 60, 100)
        self.assertEqual(self._recus(), [(0x90, 60, 100)])

    def test_apprendre_un_bouton_puis_le_poser_sur_un_reglage(self):
        page, _route = self._branche(source=SURFACE)
        self.assertEqual(page._cc_table.rowCount(), 0)
        self.assertFalse(page._forget_button.isEnabled())
        self._clic(page._learn_button)
        self.assertTrue(page._learn_button.isChecked())
        self.assertIn("Tournez un bouton", self.messages[-1])
        self._jouer(page, SURFACE, 0xB0 | 5, 21, 64)
        self.assertEqual(self._route().cc_map, {21: 21})
        self.assertFalse(page._learn_button.isChecked())
        self.assertEqual(page._cc_table.rowCount(), 1)
        self.assertEqual(page._cc_table.item(0, 0).text(), "Contrôleur 21")
        self.assertIn("Contrôleur 21 appris", self.messages[-1])
        # La liste propose les réglages que MIDI Follow pilote, par leur
        # nom ; le filtre est le contrôleur 74 de la table d'usine.
        choix = page._cc_table.cellWidget(0, 1)
        self.assertTrue(choix.toolTip())
        rang = choix.findData(74)
        self.assertIn("(contrôleur 74)", choix.itemText(rang))
        self.assertNotIn("Contrôleur 74", choix.itemText(rang))
        self._choisir(choix, 74)
        self.assertEqual(self._route().cc_map, {21: 74})
        self._jouer(page, SURFACE, 0xB0 | 5, 21, 99)
        self.assertEqual(self._recus()[-1], (0xB0, 74, 99))
        # Oublié, le bouton repasse sous son numéro.
        page._cc_table.selectRow(0)
        self._clic(page._forget_button)
        self.assertEqual(self._route().cc_map, {})
        self.assertEqual(page._cc_table.rowCount(), 0)

    def test_un_bouton_tourne_sans_apprendre_n_entre_pas_dans_la_table(self):
        page, _route = self._branche(source=SURFACE)
        self._jouer(page, SURFACE, 0xB0, 21, 64)
        self.assertEqual(self._route().cc_map, {})
        # Apprendre n'attend que le prochain : celui d'avant ne compte pas.
        self._clic(page._learn_button)
        page._beat()
        self.assertEqual(self._route().cc_map, {})
        self.assertTrue(page._learn_button.isChecked())
        # Quitter la page arrête d'apprendre.
        page.hide()
        _APP.processEvents()
        self.assertFalse(page._learn_button.isChecked())

    def test_retirer_relache_ce_que_le_branchement_tenait(self):
        page, _route = self._branche()
        self._jouer(page, CLAVIER, 0x90, 60, 100)
        sortie = self.ports.sorties_ouvertes["@deluge"]
        self._clic(page._remove_button)
        self.assertEqual(self.ctx.hub.routes, [])
        self.assertEqual(sortie.notes_tenues(), set())
        self.assertIn("relâché", self.messages[-1])
        self.assertFalse(page._form.isVisibleTo(page))


class TestLeHubEnMarche(HubCase):
    """L'arrêt, le secours et le fusible."""

    def test_tout_eteindre_relache_et_le_dit(self):
        page = self._page()
        self._pad(page, CLAVIER, "@deluge")
        self._jouer(page, CLAVIER, 0x90, 60, 100)
        self._clic(page._panic_button)
        self.assertEqual(
            self.ports.sorties_ouvertes["@deluge"].notes_tenues(), set())
        self.assertIn("1 note relâchée", self.messages[-1])

    def test_le_bouton_de_marche_arrete_et_relance(self):
        from delugeapp import config
        from delugeapp.core import midihub

        page = self._page()
        self._pad(page, CLAVIER, "@deluge")
        self.assertTrue(page._power_button.isChecked())
        entree = self.ports.ouvertes[CLAVIER]
        self._clic(page._power_button)
        self.assertFalse(self.ctx.hub.enabled)
        self.assertTrue(entree.fermee)
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"),
                         ("waiting", "A"))
        self.assertIn("à l'arrêt", page._hint.text())
        self.assertEqual(self.messages[-1], "Hub MIDI à l'arrêt.")
        self.assertFalse(midihub.load_config(config.HUB_PATH)[0])
        self._clic(page._power_button)
        self.assertTrue(self.ctx.hub.enabled)
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"),
                         ("active", "A"))

    def test_une_source_qui_s_emballe_se_voit_et_se_retablit(self):
        from delugeapp.core import midihub

        page = self._page()
        self._pad(page, CLAVIER, "@deluge")
        self.assertFalse(page._rearm_button.isVisibleTo(page))
        with self.assertLogs("delugeapp.core.midihub", level="WARNING"):
            for _ in range(midihub.REPEAT_MAX + 2):
                self.ports.jouer(CLAVIER, 0x90, 60, 100)
            self.ctx.hub.flush()
        page._beat()
        self.assertEqual(self._etat(page, CLAVIER, "@deluge")[0], "tripped")
        self.assertIn("boucle MIDI probable", page._route_text.text())
        self.assertTrue(page._rearm_button.isVisibleTo(page))
        self._clic(page._rearm_button)
        self.assertEqual(self._etat(page, CLAVIER, "@deluge"),
                         ("active", "A"))
        self.assertFalse(page._rearm_button.isVisibleTo(page))

    def test_vider_le_moniteur(self):
        self.ctx.settings.interface_level = "avance"
        page = self._page()
        self._pad(page, CLAVIER, SYNTHE_GS)
        page._beat()
        for note in (60, 62, 64):
            self._jouer(page, CLAVIER, 0x90, note, 100)
        self.assertEqual(page._monitor_list.count(), 3)
        self._clic(page._clear_button)
        self.assertEqual(page._monitor_list.count(), 0)
        # Le hub, lui, n'a rien oublié : la suite s'ajoute.
        self._jouer(page, CLAVIER, 0x80, 60, 0)
        self.assertEqual(page._monitor_list.count(), 1)
        self.assertIn("relâchée", page._monitor_list.item(0).text())

    def test_la_page_ne_bat_que_visible(self):
        page = self._page()
        self.assertTrue(page._timer.isActive())
        page.hide()
        _APP.processEvents()
        self.assertFalse(page._timer.isActive())
        page.show()
        _APP.processEvents()
        self.assertTrue(page._timer.isActive())

    def test_la_minuterie_s_arrete_avec_le_contexte(self):
        """La minuterie est branchée sur une méthode de la page, qui s'arrête
        d'elle-même une fois le contexte fermé. Branchée sur une fermeture
        ``guard``, elle tirait sur une page détruite : la suite tombait net
        (12 novembre 2026)."""
        page = self._page()
        self.assertTrue(page._timer.isActive())
        self.ctx.closed = True
        page._timer.timeout.emit()
        _APP.processEvents()
        self.assertFalse(page._timer.isActive())

    def test_la_page_parle_anglais(self):
        from delugeapp import i18n

        i18n.set_language("en")
        self.addCleanup(i18n.set_language, "fr")
        page = self._page()
        self._pad(page, CLAVIER, "@deluge")
        self.assertEqual(_libelle(page._power_button), "Hub running")
        self.assertIn("MIDI hub: 1 patch active out of 1.",
                      page._state_label.text())
        self.assertIn("The selected instrument — MIDI Follow A, channel 1",
                      page._target_box.currentText())
        self.assertEqual(page._matrix._sous_titre(
            self.ctx.hub.sources()[1]), "keyboard or surface")


class TestLeHubDansLaFenetre(MainWindowCase):
    """Le hub vit avec la fenêtre, quelle que soit la page affichée."""

    def _fenetre(self, entrees=(CLAVIER,), sorties=("@deluge", SYNTHE_GS)):
        from delugeapp.core import midihub

        self.ports = _ports_simules().FauxPorts(entrees, sorties)
        self.ctx.hub = midihub.MidiHub(self.ports)
        return self.window()

    def test_la_fenetre_cree_le_hub_sans_ouvrir_de_port(self):
        """Sans branchement, le hub ne tient aucun port et aucun fil."""
        win = self.window()
        hub = self.ctx.hub
        self.assertIsNotNone(hub)
        self.assertEqual(hub.routes, [])
        self.assertIsNone(hub._thread)
        self.assertEqual(win._marks["Hub"], "M")

    def test_la_pastille_dit_ou_en_sont_les_branchements(self):
        from unittest import mock

        from delugeapp.core import midiport

        with mock.patch.object(midiport, "available", lambda: True):
            win = self._fenetre()
            win._poll_hub()
            self.assertTrue(win._hub_chip.isVisibleTo(win))
            self.assertEqual(win._hub_chip.text(), "Hub MIDI")
            self.ctx.hub.connect(CLAVIER, "@deluge")
            self.ctx.hub.connect("Surface absente", SYNTHE_GS)
            win._poll_hub()
            self.assertEqual(win._hub_chip.text(), "Hub 1/2")
            self.assertIn("1 branchement en service sur 2",
                          win._hub_chip.toolTip())
            # Un clic y mène, d'où que l'on soit.
            win.go_to("Kits")
            win._hub_chip.click()
            _APP.processEvents()
            self.assertEqual(win._current_key(), "Hub")

    def test_un_clavier_qu_on_branche_s_annonce(self):
        win = self._fenetre(entrees=())
        win._poll_hub()                   # le relevé de départ : rien à dire
        dits = []
        win.statusBar().messageChanged.connect(dits.append)
        self.ports.entrees.append(CLAVIER)
        win._poll_hub()
        self.assertIn("« KeyStep 37 » branché : le hub MIDI peut le relier "
                      "au Deluge", dits[-1])
        self.ports.entrees.remove(CLAVIER)
        win._poll_hub()
        self.assertEqual(dits[-1], "« KeyStep 37 » débranché.")
        # Avec un branchement, il le retrouve en revenant.
        self.ctx.hub.connect(CLAVIER, "@deluge")
        self.ports.entrees.append(CLAVIER)
        win._poll_hub()
        self.assertIn("ses branchements reprennent", dits[-1])
        self.assertEqual(self.ctx.hub.state(self.ctx.hub.routes[0].uid),
                         "active")

    def test_un_clavier_deja_la_au_demarrage_ne_s_annonce_pas(self):
        win = self._fenetre()
        dits = []
        win.statusBar().messageChanged.connect(dits.append)
        win._poll_hub()
        win._poll_hub()
        self.assertEqual([d for d in dits if "branché" in d], [])

    def test_le_hub_relaie_quelle_que_soit_la_page(self):
        win = self._fenetre()
        self.ctx.hub.connect(CLAVIER, "@deluge", follow="", channel_out=2)
        win.go_to("Samples")
        _APP.processEvents()
        self.ports.jouer(CLAVIER, 0x90, 60, 100)
        self.assertTrue(self.ctx.hub.flush())
        self.assertEqual(self.ports.sorties_ouvertes["@deluge"].recus,
                         [(0x91, 60, 100)])

    def test_fermer_la_fenetre_relache_enregistre_et_arrete_le_hub(self):
        from delugeapp import config
        from delugeapp.core import midihub

        win = self._fenetre()
        route = self.ctx.hub.connect(CLAVIER, "@deluge", transpose=12)
        self.ports.jouer(CLAVIER, 0x90, 60, 100)
        self.ctx.hub.flush()
        sortie = self.ports.sorties_ouvertes["@deluge"]
        win.close()
        _APP.processEvents()
        self.assertEqual(sortie.notes_tenues(), set())
        self.assertTrue(sortie.fermee)
        self.assertIsNone(self.ctx.hub._thread)
        _marche, lus = midihub.load_config(config.HUB_PATH)
        self.assertEqual([(r.uid, r.transpose) for r in lus],
                         [(route.uid, 12)])

    def test_les_branchements_reviennent_a_la_seance_suivante(self):
        from delugeapp import config
        from delugeapp.config import AppContext
        from delugeapp.core import midihub

        midihub.save_config(config.HUB_PATH, True, [
            midihub.Route(CLAVIER, "@deluge", follow="a", transpose=-12)])
        ctx = AppContext(settings=self.ctx.settings, sd=self.sd, lib=self.lib,
                         player=None)
        hub = ctx.ensure_hub()
        self.addCleanup(hub.close)
        self.assertEqual([(r.source, r.transpose) for r in hub.routes],
                         [(CLAVIER, -12)])
        # Aucun port réel n'est visible pendant la suite : il attend.
        self.assertEqual(hub.state(hub.routes[0].uid), "no_source")

    def test_les_reglages_midi_follow_de_la_carte_vont_au_hub(self):
        """``SETTINGS/MIDIFollow.XML`` : le canal que le Deluge a donné à
        A, lu sur la carte, devient celui du branchement."""
        dossier = self.root / "SETTINGS"
        dossier.mkdir()
        (dossier / "MIDIFollow.XML").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<defaults>\n'
            "<settings><channels><a><channel>6</channel></a>"
            "<track_2><channel>9</channel></track_2></channels>"
            "</settings></defaults>\n", encoding="utf-8")
        self._fenetre()
        self.ctx.refresh_hub_follow()
        hub = self.ctx.hub
        self.assertEqual(hub.follow.channel_a, 6)
        route = hub.connect(CLAVIER, "@deluge")
        self.assertEqual(hub.channel_for(route), 6)
        self.assertEqual(hub.advice(route), "")
        piste = hub.connect("Autre", "@deluge", follow="track_2")
        self.assertEqual(hub.channel_for(piste), 9)

    def test_un_reglage_change_sur_la_machine_suit_la_synchronisation(self):
        """Channel A changé sur le Deluge : ``MIDIFollow.XML`` arrive par la
        synchronisation, et le hub envoie sur le nouveau canal."""
        win = self._fenetre()
        hub = self.ctx.hub
        route = hub.connect(CLAVIER, "@deluge")
        self.assertEqual(hub.channel_for(route), 1)
        dossier = self.root / "SETTINGS"
        dossier.mkdir()
        (dossier / "MIDIFollow.XML").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<defaults>\n'
            "<settings><channels><a><channel>12</channel></a></channels>"
            "</settings></defaults>\n", encoding="utf-8")
        win._work_received()
        _APP.processEvents()
        self.assertEqual(hub.channel_for(route), 12)
        self.ports.jouer(CLAVIER, 0x90, 60, 100)
        self.assertTrue(hub.flush())
        self.assertEqual(self.ports.sorties_ouvertes["@deluge"].recus,
                         [(0x9B, 60, 100)])

    def test_la_colonne_se_resserre_dans_une_fenetre_basse(self):
        """Douze pads de 40 pixels et quatre titres demandent 640 pixels :
        une fenêtre de 640 en laisse 556 à la colonne. Les pads passent à
        32, et retrouvent leur aise quand la place revient."""
        from delugeapp.ui.widgets.chrome import NavPad

        win = self.window()
        win.resize(980, 640)
        for _ in range(6):
            _APP.processEvents()
        self.assertTrue(win._rail_dense)
        self.assertEqual({b.height() for b in win._buttons.values()},
                         {NavPad.DENSE})
        self.assertLessEqual(win._rail.layout().minimumSize().height(),
                             win._rail.height())
        win.resize(1200, 860)
        for _ in range(6):
            _APP.processEvents()
        self.assertFalse(win._rail_dense)
        self.assertEqual({b.height() for b in win._buttons.values()},
                         {NavPad.HAUTEUR})

    def test_la_page_tient_dans_la_plus_petite_fenetre(self):
        """À 980 px, cinq cases sur une ligne poussaient toute la page hors
        de la fenêtre : la grille défile dans son panneau, la page non."""
        self.ctx.settings.interface_level = "avance"
        win = self._fenetre(
            entrees=("@deluge", CLAVIER, SURFACE, BOUCLE),
            sorties=("@deluge", SYNTHE_GS, BOUCLE, "Autre synthé"))
        route = self.ctx.hub.connect(SURFACE, "@deluge", cc_map={21: 74})
        win.resize(980, 640)
        win.go_to("Hub")
        for _ in range(6):
            _APP.processEvents()
        page = win._pages["Hub"]
        page.select(route.uid)
        for _ in range(6):
            _APP.processEvents()
        zone = page._scroll
        self.assertLessEqual(zone.widget().width(), zone.viewport().width())
        self.assertEqual(zone.horizontalScrollBar().maximum(), 0)
        self.assertTrue(page._bottom_row.empilee())
        # La grille, elle, garde sa taille et défile dans son panneau.
        self.assertGreater(page._matrix.width(),
                           page._matrix_area.viewport().width())


class TestLesFiguresDuManuelSuiventLesPages(WidgetCase):
    """Les dessins du manuel citent les pages dans l'ordre de la colonne,
    avec les raccourcis de la fenêtre."""

    def test_l_ordre_et_les_raccourcis(self):
        from delugeapp.ui import manuel_dessins as dessins
        from delugeapp.ui.mainwindow import (RAIL_GROUPS, _page_classes,
                                             _page_marks, _short_name)

        classes = _page_classes()
        self.assertEqual(list(dessins.ORDRE_PAGES),
                         [_short_name(c) for c in classes])
        self.assertEqual(dessins.TOUCHES_PAGES, _page_marks(classes))
        self.assertEqual(set(dessins.GROUPES_PAGES), set(RAIL_GROUPS))
        self.assertEqual({cle: classe.ICON for cle, classe in
                          zip(dessins.ORDRE_PAGES, classes)},
                         dessins.ICONES_PAGES)
        self.assertEqual(dessins.FIGURES["pages"][1], len(classes))


class TestAutoverification(unittest.TestCase):
    """``Noctiluca --self-test`` (:mod:`delugeapp.autotest`), depuis les
    sources.

    Les scripts de ``packaging/`` la lancent sur chaque paquet construit, et
    refusent le paquet si elle échoue : elle ne doit pas échouer ici pour une
    raison étrangère à l'empaquetage. La fenêtre n'est pas ouverte : ses
    remparts resteraient posés, et les cas de ce module l'ouvrent déjà.
    """

    @staticmethod
    def _rapport() -> tuple[int, str]:
        from delugeapp import autotest

        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "rapport.txt"
            code = autotest.run(str(chemin), fenetre=False)
            return code, chemin.read_text(encoding="utf-8")

    def test_tout_est_en_ordre_depuis_les_sources(self):
        from delugeapp.core import audio_out, dsp

        if not (dsp.compiled() and audio_out._sd is not None):
            self.skipTest("numba ou sounddevice absent : l'autovérification "
                          "les exige d'un paquet")
        code, texte = self._rapport()
        self.assertEqual(code, 0, texte)
        self.assertIn("tout est en ordre", texte)
        self.assertNotIn("ÉCHEC", texte)

    def test_refuse_de_travailler_dans_la_configuration_reelle(self):
        """Configuration déjà chargée, et non déplacée : la vérification
        ouvrirait l'index et les réglages de l'utilisateur. Elle refuse."""
        from unittest import mock

        from delugeapp import config

        with mock.patch.object(config, "config_impose", lambda: ""):
            code, texte = self._rapport()
        self.assertEqual(code, 1)
        self.assertIn("vérification refusée", texte)

    def test_le_decodeur_manque_aux_sources_et_manquerait_au_paquet(self):
        """miniaudio est facultatif depuis les sources ; un paquet, lui,
        doit l'emporter — sans lui, le MP3 et le FLAC restent sur le PC."""
        import sys
        from unittest import mock

        from delugeapp import autotest
        from delugeapp.core import compressed

        if compressed.available():
            with self.assertLogs("delugeapp.autotest", "INFO") as journal:
                self.assertTrue(autotest._decodeur())
            self.assertIn("ok      decodeur", journal.output[-1])
        with mock.patch.object(compressed, "_ma", None):
            with self.assertLogs("delugeapp.autotest", "WARNING"):
                self.assertTrue(autotest._decodeur())
            with mock.patch.object(sys, "frozen", True, create=True), \
                    self.assertLogs("delugeapp.autotest", "ERROR"):
                self.assertFalse(autotest._decodeur())
