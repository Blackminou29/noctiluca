# -*- coding: utf-8 -*-
"""Fenêtre principale : assemble les douze pages, en cinq espaces.

La colonne des cinq espaces à gauche, sur toute la hauteur ; à sa droite la
barre du haut, puis la page ; la barre d'état en bas. Les pages sont
**créées au premier affichage** : en construire douze au démarrage
allongerait le lancement sans que l'utilisateur en voie plus d'une.

Les pages sont rangées **par ce qu'on vient y faire** (:mod:`.spaces`) :
l'accueil et son mémo ; l'atelier ; les sons (presets, kits, échantillons,
générateur) ; le Deluge (ses morceaux, sa carte, ses branchements) ; les
réglages. Chaque espace se souvient de la dernière page qu'on y a vue. La
barre du haut porte le lecteur de la page affichée et son écran ; les menus
sont derrière son pad « ≡ », et la bascule « Simple | Avancé » — l'essentiel
de chaque page, ou tout — dans la barre d'état.

Deux points qui ne sont pas de simples détails d'assemblage :

* **la fermeture arrête les fils de travail.** Un ``QThread`` encore en cours
  quand l'interpréteur se termine fait planter le processus — vérifié.
  :meth:`MainWindow.closeEvent` appelle donc ``tasks.stop_all()`` puis
  ``ctx.close()`` avant de rendre la main ;
* **le démarrage sans carte est un cas normal**, pas une erreur : la fenêtre
  s'ouvre, propose la détection automatique, et les pages affichent leur état
  vide (SPEC §6.1).
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QPoint, QSettings, Qt, QTimer
from PyQt6.QtGui import QAction, QActionGroup, QIcon, QKeySequence
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from .. import i18n
from ..config import APP_NAME, AppContext
from ..core import sdcard as sdmod
from ..i18n import (LANGUAGES, N_, decimal, integer, plural, tr,
                    untranslated)
from . import icons, spaces, tasks
from .theme import (
    GOLD,
    GREY,
    PAD_AMBER,
    PAD_GREEN,
    PAD_RED,
    apply_theme,
    page_color,
)
from .widgets.chrome import (Backdrop, DelugePill, DropVeil, LedStrip,
                             LevelSwitch, OutputMeter, PadButton, SpacePad,
                             TopDeck, Wordmark)
from .widgets.common import BusyBar, PadEmblem, human_size

log = logging.getLogger(__name__)

#: Largeur de la colonne : celle d'un pad d'espace et de son nom. Elle ne
#: se replie plus — cinq pads n'ont pas besoin de 212 px.
RAIL_WIDTH = 64

#: Hauteur de la barre du haut : celle de la maquette validée.
TOPBAR_HEIGHT = 58

#: Les paliers de la barre du haut, de 0 — tout tient — au plus serré : ce
#: qu'elle cède à chacun est dit par :meth:`MainWindow._set_tier`.
HEADER_TIERS = 5

#: Clés de persistance de la géométrie et de la page courante.
_GEOMETRY_KEY = "window/geometry"
_STATE_KEY = "window/state"
_PAGE_KEY = "window/page"
#: La dernière page vue de chaque espace (``sons=Kits;deluge=Health``).
_SPACES_KEY = "window/spaces"


def _page_classes():
    """Les douze pages, dans l'ordre des espaces (:data:`.spaces.PAGES`).

    Importées ici et non au niveau du module : chaque page tire ses propres
    dépendances, et les charger toutes à l'import ralentirait le démarrage
    sans raison.

    L'ordre est celui des cinq espaces et de leurs onglets : l'accueil et
    le mémo ; l'atelier ; les presets, les kits, les échantillons, le
    générateur ; les morceaux, la santé de la carte, le hub MIDI, le DAW ;
    les réglages. Les clés internes ne changent pas : l'aide, le manuel et
    les adresses ``Page#Partie`` les citent.
    """
    from .pages.atelier import AtelierPage
    from .pages.dashboard import DashboardPage
    from .pages.daw import DawPage
    from .pages.generator import GeneratorPage
    from .pages.health import HealthPage
    from .pages.hub import HubPage
    from .pages.kits import KitsPage
    from .pages.samples import SamplesPage
    from .pages.settings import SettingsPage
    from .pages.songs import SongsPage
    from .pages.synths import SynthsPage
    from .pages.toolbox import ToolboxPage

    classes = {_short_name(classe): classe for classe in (
        AtelierPage, DashboardPage, DawPage, GeneratorPage, HealthPage,
        HubPage, KitsPage, SamplesPage, SettingsPage, SongsPage, SynthsPage,
        ToolboxPage)}
    return tuple(classes[cle] for cle in spaces.PAGES)


def _page_letters(classes) -> dict[str, str]:
    """La lettre du raccourci des pages qui en ont une, à joindre à
    ``Ctrl+`` (``SHORTCUT`` : « M » pour le hub MIDI). Les chiffres, eux,
    vont aux espaces : ``Ctrl+1`` à ``Ctrl+5``."""
    return {_short_name(classe): str(classe.SHORTCUT)
            for classe in classes if getattr(classe, "SHORTCUT", "")}


#: La question du redémarrage, par (langue choisie, langue de la phrase).
#: Volontairement bilingue : elle s'affiche dans les deux langues à la fois.
_RESTART_TEXT: dict[tuple[str, str], str] = untranslated({
    ("en", "en"): "Noctiluca will restart in English. Restart now?",
    ("en", "fr"): "Noctiluca va redémarrer en anglais. Redémarrer "
                  "maintenant ?",
    ("fr", "fr"): "Noctiluca va redémarrer en français. Redémarrer "
                  "maintenant ?",
    ("fr", "en"): "Noctiluca will restart in French. Restart now?",
})

#: Ce que dit la barre d'état quand le redémarrage est remis à plus tard,
#: dans la langue encore affichée.
_LATER_TEXT: dict[str, str] = untranslated({
    "fr": "La nouvelle langue s'appliquera au prochain démarrage.",
    "en": "The new language will apply at the next start.",
})


def _short_name(cls) -> str:
    """``DashboardPage`` -> ``Dashboard`` : la clé de navigation."""
    name = cls.__name__
    return name[:-4] if name.endswith("Page") else name


def adopt_window_state(source: QSettings, cible: QSettings) -> int:
    """Recopie l'état de fenêtre de ``source`` dans ``cible``, vide.

    Sert une fois, au changement de nom : sans elle, la fenêtre se rouvrait
    à sa taille d'origine, sur l'accueil. ``source`` n'est pas touchée.
    Rend le nombre de clés reprises.
    """
    if cible.allKeys():
        return 0
    cles = source.allKeys()
    for cle in cles:
        cible.setValue(cle, source.value(cle))
    if cles:
        cible.sync()
        log.info("état de la fenêtre repris de l'ancien nom (%d clés)",
                 len(cles))
    return len(cles)


class MainWindow(QMainWindow):
    """Fenêtre de l'application."""

    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self._pages: dict[str, object] = {}
        self._classes = {_short_name(c): c for c in _page_classes()}
        #: La lettre du raccourci des pages qui en ont une (``Ctrl+M``).
        self._letters = _page_letters(self._classes.values())
        #: La dernière page vue de chaque espace : y revenir la rouvre.
        self._space_page: dict[str, str] = {}
        #: La dernière liste de « Sons » qu'on a regardée : Ctrl+F y mène
        #: depuis une page qui n'a rien à chercher.
        self._last_searchable = self.SEARCHABLE[0]
        #: Le lecteur que chaque page visitée offre à la barre du haut, par
        #: clé de page ; ``None`` : elle n'en a pas, le lecteur commun la
        #: sert.
        self._page_decks: dict[str, QWidget | None] = {}
        #: Le Deluge était-il là au dernier battement ? ``None`` tant qu'on
        #: n'a pas encore regardé, pour ne pas annoncer une « apparition »
        #: au démarrage alors qu'il était déjà branché.
        self._deluge_seen: bool | None = None
        #: La fenêtre « Deluge en direct », créée au premier appel.
        self._live_window = None
        #: La fenêtre du manuel, créée au premier appel.
        self._manual_window = None
        #: Dernier tempo de la machine transmis aux pages (arrondi).
        self._tempo_suivi: int | None = None
        #: Vrai quand la fenêtre se ferme pour se rouvrir — dans une autre
        #: langue. ``main.py`` la reconstruit alors au lieu de quitter.
        self.restart_requested = False
        #: Les entrées du menu Langue, par code.
        self._language_actions: dict[str, QAction] = {}
        # Un morceau laissé dans l'atelier à la dernière séance : l'accueil
        # propose de le reprendre avant même que l'atelier soit ouvert.
        if getattr(ctx, "atelier_state", None) is None:
            try:
                from .pages.atelier import draft_state

                ctx.atelier_state = draft_state()
            except Exception:  # noqa: BLE001 - une fiche abîmée ne bloque rien
                log.debug("fiche du brouillon de l'atelier illisible",
                          exc_info=True)

        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.setWindowIcon(icons.app_icon(256))
        self.resize(1360, 860)
        self.setMinimumSize(980, 640)

        # La colonne court sur toute la hauteur ; la barre du haut et la
        # page sont à sa droite. Derrière, le fond de la fenêtre et sa
        # lueur, à la couleur de la page.
        central = Backdrop(self)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_rail())

        body = QVBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        # Le menu de l'application, que le pad « ≡ » de la barre du haut
        # ouvre (:meth:`main_menu`) : plus de barre de menus.
        self._menu = QMenu(self)
        body.addWidget(self._build_header())

        self._stack = QStackedWidget(self)
        body.addWidget(self._stack, 1)
        outer.addLayout(body, 1)
        self.setCentralWidget(central)
        # Des fichiers du PC glissés n'importe où sur la fenêtre partent vers
        # la carte du Deluge : depuis qu'elle reste dans la machine,
        # l'Explorateur ne l'atteint plus.
        self.setAcceptDrops(True)
        self._drop_veil = DropVeil(central)

        self._build_status_bar()
        self._build_menus()
        self._build_shortcuts()
        # L'en-tête dit tout de suite où en est la carte et le Deluge : sans
        # cela, l'invitation n'apparaît qu'après les 150 ms du premier
        # contrôle, et la pastille reste blanche jusqu'au premier battement.
        # **Après** la barre d'état : l'en-tête y écrit l'espace libre.
        self._refresh_header()
        self._safely(self._refresh_deluge_chip)
        # Le hub MIDI reprend ses branchements dès l'ouverture, quelle que
        # soit la page : sans branchement, il n'ouvre aucun port.
        #: Les claviers et surfaces vus au dernier battement ; ``None`` tant
        #: qu'on n'a pas regardé, pour ne rien annoncer au démarrage.
        self._hub_devices: set[str] | None = None
        self._safely(self.ctx.ensure_hub)
        self._safely(self._refresh_hub_chip)

        self._restore_state()
        self._fit_header(self.width())
        #: Réponse de la vérification de version, posée par son fil :
        #: ``(demandée, version ou None)`` ; relevée par :meth:`_tick`.
        self._update_answer = None
        #: Une nouvelle version téléchargée et vérifiée
        #: (:class:`.core.updates.Pending`) : ``main.py`` la lance une fois
        #: la fenêtre fermée.
        self.pending_update = None
        #: La première écoute muette a-t-elle été expliquée ?
        self._silence_told = False
        if getattr(ctx.settings, "check_updates", False):
            from ..core import updates

            if updates.due(ctx.settings.last_update_check):
                # Une minuterie de la fenêtre, branchée sur une méthode : une
                # fermeture la débranche (voir la minuterie du brouillon de
                # l'atelier).
                self._update_timer = QTimer(self)
                self._update_timer.setSingleShot(True)
                self._update_timer.timeout.connect(self._auto_update_check)
                self._update_timer.start(4000)
        # Le choix de la carte se fait après l'affichage, pour que la fenêtre
        # soit visible derrière la boîte de dialogue.
        QTimer.singleShot(150, self._check_card)

    # -- en-tête ------------------------------------------------------------ #

    def main_menu(self) -> QMenu:
        """Le menu de l'application — Fichier, Édition, Outils, Langue,
        Aide —, que le pad « ≡ » de la barre du haut ouvre.

        Il n'y a plus de barre de menus : en ligne, les cinq prenaient
        330 px de la barre du haut. Mesuré avant de les cacher : une barre
        de menus qu'on ne montre pas perd ses raccourcis ; chaque action à
        raccourci est donc aussi une action de la fenêtre
        (:meth:`_add_action`).
        """
        return self._menu

    def _open_menu(self) -> None:
        """Ouvre le menu sous son pad, calé sur son bord droit."""
        pad = self._menu_button
        largeur = self._menu.sizeHint().width()
        self._menu.popup(pad.mapToGlobal(
            QPoint(pad.width() - largeur, pad.height() + 6)))

    def _build_header(self) -> QWidget:
        """La barre du haut : le nom ; le lecteur de la page et son écran ;
        puis, à droite, le niveau de sortie, la pastille du Deluge, l'aide
        et le menu."""
        host = QFrame(self)
        host.setObjectName("Header")
        host.setFixedHeight(TOPBAR_HEIGHT)
        self._header = host
        row = QHBoxLayout(host)
        row.setContentsMargins(14, 0, 12, 0)
        row.setSpacing(10)
        self._header_row = row
        #: Le palier de la barre : 0 quand tout tient, 4 au plus serré.
        self._tier = 0

        self._wordmark = Wordmark(host)
        row.addWidget(self._wordmark)

        # Le lecteur commun : écouter et arrêter ce que montre la page, et
        # l'écran du Deluge — la carte ouverte, et les messages de la barre
        # d'état en surimpression. Un clic sur l'écran mène aux réglages de
        # la carte.
        self._deck = TopDeck(host)
        self._play_button = self._deck.pill.play_button
        self._play_button.setAccessibleName(tr("Écouter"))
        self._play_button.clicked.connect(
            lambda _c=False: self._safely(self.play_page))
        self._stop_button = self._deck.pill.stop_button
        self._stop_button.setAccessibleName(tr("Arrêter"))
        self._stop_button.setToolTip(
            tr("Arrêter : coupe l'écoute en cours  (Espace)"))
        self._stop_button.clicked.connect(
            lambda _c=False: self._safely(self.stop_playback))
        self._card_button = self._deck.display
        self._card_button.setToolTip(
            tr("Emplacement de la carte — cliquez pour le changer"))
        self._card_button.clicked.connect(
            lambda: self.go_to("Settings"))
        row.addWidget(self._deck)
        #: Le lecteur que la barre montre : le commun, ou celui de la page
        #: affichée quand elle en a un (:meth:`_host_deck`).
        self._current_deck: QWidget = self._deck
        row.addStretch(1)

        # Le niveau de sortie : ce qui sort de l'application, quelle que
        # soit la page — et, dans l'atelier, sa valeur en LUFS
        # (:meth:`_follow_output`).
        self._meter = OutputMeter(host)
        row.addWidget(self._meter)

        # Pastille du Deluge : grise tant qu'il n'est pas là, or quand il
        # est détecté, verte et rayonnante dès qu'il est connecté — et ce
        # qui attend la carte. C'est la première chose qu'on regarde quand
        # on vient de brancher un câble.
        self._deluge_chip = DelugePill(host)
        self._deluge_chip.clicked.connect(self.guard_deluge_chip)
        row.addWidget(self._deluge_chip)

        # L'aide et le menu : deux pads, toujours là.
        self._help_button = PadButton("help", parent=host)
        self._help_button.setAccessibleName(tr("Aide"))
        self._help_button.setToolTip(
            tr("Le manuel, au chapitre de la page affichée  (F1)"))
        self._help_button.clicked.connect(
            lambda _c=False: self._safely(self.open_manual))
        row.addWidget(self._help_button)
        self._menu_button = PadButton("menu", parent=host)
        self._menu_button.setAccessibleName(tr("Menu"))
        self._menu_button.setToolTip(
            tr("Menu : fichier, édition, outils, langue, aide  (F10)"))
        self._menu_button.clicked.connect(
            lambda _c=False: self._safely(self._open_menu))
        row.addWidget(self._menu_button)

        # Le filet lumineux sous la barre, à la couleur de la page affichée :
        # un repère permanent de « où suis-je », visible même du coin de
        # l'œil.
        conteneur = QWidget(self)
        colonne = QVBoxLayout(conteneur)
        colonne.setContentsMargins(0, 0, 0, 0)
        colonne.setSpacing(0)
        colonne.addWidget(host)
        self._accent_strip = LedStrip(conteneur)
        colonne.addWidget(self._accent_strip)
        return conteneur

    def current_deck(self):
        """Le lecteur que la barre du haut montre : celui de la page
        affichée, ou le commun."""
        return self._current_deck

    def _host_deck(self, key: str, page) -> None:
        """Montre dans la barre du haut le lecteur de la page ``key`` : le
        sien, logé à sa première visite — l'atelier y met sa barre du
        morceau —, ou le commun. Un lecteur qui ne se donne pas laisse le
        commun en place, et la page garde le sien."""
        if key not in self._page_decks:
            lecteur = None
            try:
                lecteur = page.top_deck()
                if lecteur is not None:
                    # Il se met en tenue avant de quitter sa page : s'il ne
                    # le sait pas, il y reste.
                    lecteur.set_docked(True)
                    self._header_row.insertWidget(
                        self._header_row.indexOf(self._deck) + 1, lecteur)
            except Exception:  # noqa: BLE001 - le lecteur commun suffit
                log.exception("lecteur de la page %s non logé", key)
                lecteur = None
            self._page_decks[key] = lecteur
        affiche = self._page_decks[key] or self._deck
        for lecteur in (self._deck, *self._page_decks.values()):
            if lecteur is not None:
                lecteur.setVisible(lecteur is affiche)
        if affiche is not self._current_deck:
            self._current_deck = affiche
            self._fit_header(self.width())

    def _flash(self, message: str) -> None:
        """Chaque message de la barre d'état passe sur l'écran du lecteur
        affiché, comme sur celui de la machine."""
        self.current_deck().flash(message)

    def header_tier(self) -> int:
        """Le palier de la barre du haut : 0 quand tout tient, 4 au plus
        serré."""
        return self._tier

    def _set_tier(self, tier: int) -> None:
        """Ce que la barre cède à chaque palier, dans l'ordre : le nom
        (palier 2) ; le texte du niveau de sortie, et ce que la pastille
        dit de ce qui attend la carte (palier 3) ; puis le mot de la
        pastille (palier 4). Le lecteur affiché cède le reste — sa part du
        palier, d'abord (ses afficheurs, dès le palier 1), puis la largeur
        de son écran."""
        self._tier = int(tier)
        self._wordmark.setVisible(tier < 2)
        self._meter.set_compact(tier >= 3)
        self._deluge_chip.set_compact(max(0, tier - 2))
        self.current_deck().set_tier(tier)

    def _fit_header(self, largeur: int) -> None:
        """Fait tenir la barre du haut dans une fenêtre de ``largeur`` px.

        Les paliers se calculent sur ce que la barre **demande**, dans la
        langue affichée, et non sur des largeurs de fenêtre écrites
        d'avance : le premier qui tient est le bon, et tout revient en
        élargissant. L'écran du lecteur prend ensuite la place qui reste,
        dans ses limites.
        """
        try:
            dispo = int(largeur) - RAIL_WIDTH
            besoin = 0
            for palier in range(HEADER_TIERS):
                self._set_tier(palier)
                besoin = self._header_demand()
                if besoin <= dispo:
                    break
            lecteur = self.current_deck()
            lecteur.set_screen_width(
                lecteur.SCREEN_MIN + max(0, dispo - besoin))
        except Exception as exc:       # noqa: BLE001 - un ajustement ne casse rien
            log.debug("barre du haut non ajustée : %s", exc)

    def _header_demand(self) -> int:
        """Largeur que demande la barre du haut au palier en cours, l'écran
        du lecteur au plus étroit."""
        row = self._header_row
        marges = row.contentsMargins()
        total = marges.left() + marges.right()
        pieces = 0
        for index in range(row.count()):
            piece = row.itemAt(index)
            widget = piece.widget()
            # Le ressort ne compte pas : ni largeur, ni écart de plus
            # (mesuré contre ce que la disposition demande elle-même).
            if widget is None or widget.isHidden():
                continue
            if widget is self.current_deck():
                total += widget.min_width()
            else:
                # Ce que la disposition lui garde au moins — pas ce que la
                # pièce annonce : une pièce tracée à la main et de taille
                # fixe n'annonce pas toujours la sienne (la pastille et son
                # étiquette : 94 px d'écart, mesurés).
                total += piece.minimumSize().width()
            pieces += 1
        return total + row.spacing() * max(0, pieces - 1)

    def resizeEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().resizeEvent(event)
        self._fit_header(self.width())

    def guard_deluge_chip(self) -> None:
        """Un clic sur la pastille : connecter, ou voir la machine.

        Quand la machine est détectée mais pas encore connectée, le geste
        évident est de la connecter — pas d'ouvrir une page pour y chercher
        un bouton. Une fois connectée, le clic ouvre « Deluge en direct » :
        son écran, son tempo, le son sélectionné. Sans machine, il mène aux
        réglages.
        """
        self._safely(self._deluge_chip_clicked)

    def _deluge_chip_clicked(self) -> None:
        from ..core import midiport

        lien = self.ctx.ensure_link()
        if lien.is_connected:
            self.open_live_window()
            return
        if midiport.find("out") is not None:
            reglages = self.ctx.settings
            if lien.connect(reglages.midi_out, reglages.midi_in,
                            card=self.ctx.sd):
                self.statusBar().showMessage(lien.state().summary(), 6000)
                self._refresh_deluge_chip()
                return
        self.go_to("Settings")

    def _refresh_deluge_chip(self) -> None:
        """Le point, le mot et l'infobulle de la pastille, selon ce qui est
        branché — et ce qui attend la carte."""
        from ..core import midiport

        pastille = self._deluge_chip
        if not midiport.available():
            pastille.setVisible(False)
            return

        lien = self.ctx.link
        connecte = bool(lien is not None and lien.is_connected)
        detecte = midiport.find("out") is not None
        pastille.setVisible(True)

        if connecte:
            teinte, mot = PAD_GREEN, tr("Deluge connecté")
            etat = self._chip_details(lien)
        elif detecte:
            teinte, mot = GOLD, tr("Deluge détecté")
            etat = tr("détecté — cliquez pour connecter")
        else:
            teinte, mot, etat = GREY, "Deluge", tr("absent")
        largeur = pastille.sizeHint().width()
        pastille.set_state(teinte, connecte or detecte)
        pastille.set_label(mot)
        pastille.set_detail(self._chip_waiting())
        pastille.setAccessibleName(mot)
        pastille.setToolTip(tr("Deluge %s") % etat)
        if pastille.sizeHint().width() != largeur:
            # Son mot a changé de longueur : la barre revoit ses paliers.
            self._fit_header(self.width())

    def _chip_waiting(self) -> str:
        """Ce qui attend la carte, pour la pastille : l'échange en cours, ou
        les fichiers de la copie de travail que le Deluge n'a pas encore —
        ou rien."""
        travail = getattr(self, "card_work", None)
        if travail is None:
            return ""
        if travail.busy:
            return tr("synchronisation…")
        if travail.pending and travail.working_on_copy():
            return tr("%d à envoyer") % len(travail.pending)
        return ""

    def _poll_midi(self) -> None:
        """Surveille l'apparition et la disparition de la machine.

        Appelé une fois par seconde par le battement de la barre d'état.
        Énumérer les ports coûte quelques microsecondes : c'est moins cher
        que de demander à l'utilisateur de cliquer sur « rafraîchir ».
        """
        from ..core import midiport

        if not midiport.available():
            return
        present = midiport.find("out") is not None
        lien = self.ctx.link
        connecte = bool(lien is not None and lien.is_connected)

        if present and not connecte and self._deluge_seen is not True:
            # Il vient d'apparaître — ou il était déjà là au démarrage, ce
            # qui mérite la même attention : ``None`` compte comme « pas
            # encore vu ».
            if self.ctx.settings.midi_autoconnect:
                lien = self.ctx.ensure_link()
                reglages = self.ctx.settings
                if lien.connect(reglages.midi_out, reglages.midi_in,
                                card=self.ctx.sd):
                    self.statusBar().showMessage(
                        tr("Deluge branché : %s") % lien.state().summary(),
                        8000)
            else:
                self.statusBar().showMessage(
                    tr("Deluge branché. Connectez-le dans les réglages."), 8000)
        elif connecte and not present:
            # Débranché pendant l'utilisation : on referme proprement, sinon
            # le port reste ouvert sur un appareil qui n'existe plus.
            lien.disconnect()
            self.statusBar().showMessage(tr("Deluge débranché."), 6000)

        self._deluge_seen = present
        self._refresh_deluge_chip()

    # -- le hub MIDI ---------------------------------------------------------- #

    def _poll_hub(self) -> None:
        """Fait suivre au hub les appareils qu'on branche et qu'on retire.

        Appelé une fois par seconde, après :meth:`_poll_midi` — le Deluge
        passe par le lien, que celui-ci vient de connecter ou de fermer. Un
        clavier qui arrive retrouve ses branchements ; s'il n'en a pas, la
        barre d'état dit où lui en donner un.
        """
        hub = self.ctx.hub
        if hub is None:
            return
        hub.rescan()
        appareils = {b.name for b in hub.sources()
                     if b.present and b.role == "device"}
        avant, self._hub_devices = self._hub_devices, appareils
        if avant is not None:
            relies = {r.source for r in hub.routes}
            for nom in sorted(appareils - avant):
                self.statusBar().showMessage(
                    (tr("« %s » branché : ses branchements reprennent.")
                     if nom in relies else
                     tr("« %s » branché : le hub MIDI peut le relier au "
                        "Deluge  (Ctrl+M).")) % nom, 8000)
            for nom in sorted(avant - appareils):
                self.statusBar().showMessage(tr("« %s » débranché.") % nom,
                                             6000)
        self._refresh_hub_chip()

    def _refresh_hub_chip(self) -> None:
        """La pastille du hub, dans la barre d'état : verte quand tout ce
        qui est branché passe, ambre quand un branchement attend son
        appareil, rouge quand une source s'emballe, grise à l'arrêt."""
        from ..core import midiport
        from .widgets.common import pad_dot

        hub = self.ctx.hub
        if hub is None or not midiport.available():
            self._hub_chip.setVisible(False)
            return
        total, actifs, coupe = hub.overview()
        if not total or not hub.enabled:
            teinte, texte = GREY, tr("Hub MIDI")
        else:
            teinte = (PAD_RED if coupe else PAD_GREEN if actifs == total
                      else PAD_AMBER)
            texte = tr("Hub %d/%d") % (actifs, total)
        self._hub_chip.setVisible(True)
        self._hub_chip.setIcon(QIcon(pad_dot(teinte, 11)))
        self._hub_chip.setText(texte)
        self._hub_chip.setToolTip("%s\n%s\n%s" % (
            hub.summary(), hub.stats().summary(),
            tr("Un clic ouvre le hub MIDI  (Ctrl+M)")))

    # -- liaison vivante ---------------------------------------------------- #

    @staticmethod
    def _chip_details(lien) -> str:
        """Infobulle de la pastille quand la machine est connectée."""
        etat = lien.state()
        morceaux = [tr("connecté")]
        if etat.firmware:
            morceaux.append(tr("firmware %s") % etat.firmware)
        if etat.tempo is not None:
            morceaux.append("%s BPM%s" % (decimal(etat.tempo, 1),
                                          " ▶" if etat.running else ""))
        morceaux.append(tr("cliquez pour le voir en direct"))
        return " — ".join(morceaux)

    def _service_link(self) -> None:
        """Fait vivre le lien : la machine parle, l'application écoute."""
        lien = self.ctx.link
        if lien is None or not lien.is_connected:
            return
        try:
            evenements = lien.service()
        except Exception as exc:       # noqa: BLE001 - un battement ne casse rien
            log.debug("service du lien MIDI : %s", exc)
            return
        if not evenements:
            return
        if "identity" in evenements and lien.identity is not None:
            self.statusBar().showMessage(
                tr("Deluge identifié : firmware %s.") % lien.identity.version,
                6000)
            reglages = self._pages.get("Settings")
            if reglages is not None and hasattr(reglages, "_refresh_midi"):
                self._safely(reglages._refresh_midi)
        if "tempo" in evenements and lien.tempo is not None \
                and getattr(self.ctx.settings, "midi_follow_tempo", True):
            self._follow_tempo(lien.tempo)
        if evenements & {"identity", "ping", "tempo", "transport"}:
            self._refresh_deluge_chip()
        if "files" in evenements:
            self._safely(self.card_work.on_files_known)
        if "transport" in evenements:
            self._safely(self.card_work.on_transport)

    # -- la copie de travail ------------------------------------------------ #

    def _card_written(self) -> None:
        """L'application a écrit : rafraîchir, et envoyer au Deluge."""
        self.refresh_all()
        self._safely(self.card_work.on_card_written)

    def _work_received(self) -> None:
        """Le Deluge a envoyé des fichiers : l'index doit les voir."""
        page = self._pages.get("Dashboard") or self._create_page("Dashboard")
        if page is not None and hasattr(page, "update_index"):
            self._safely(page.update_index)
        # Un réglage MIDI Follow changé sur la machine vient d'arriver avec
        # ``SETTINGS/MIDIFollow.XML`` : les branchements du hub le suivent.
        self._safely(self.ctx.refresh_hub_follow)
        self.refresh_all()

    def _card_work_changed(self) -> None:
        self._refresh_header()
        self._refresh_deluge_chip()
        for cle, methode in (("Settings", "_refresh_work"),
                             ("Dashboard", "refresh_exchanges")):
            page = self._pages.get(cle)
            if page is not None and hasattr(page, methode):
                self._safely(getattr(page, methode))

    def sync_deluge(self) -> None:
        """Menu : synchroniser maintenant, ou créer la copie de travail."""
        if self.card_work.files() is None:
            self.statusBar().showMessage(
                tr("Le Deluge n'ouvre pas sa carte par USB : branchez-le, avec "
                   "le firmware 1.3 ou plus récent."), 8000)
            return
        if not self.card_work.has_work_copy():
            self.card_work.create_work_copy(self)
            return
        self.card_work.sync("demande")

    # -- du PC vers le Deluge ------------------------------------------------- #

    @staticmethod
    def _start_folder() -> str:
        telechargements = Path.home() / "Downloads"
        return str(telechargements if telechargements.is_dir()
                   else Path.home())

    def send_to_deluge(self, paths=None, dest: str = "") -> None:
        """Envoie des fichiers du PC vers la carte du Deluge.

        Le plan est montré avant toute copie (:mod:`.sendfiles`). Sans
        ``paths``, une fenêtre de choix s'ouvre — pour un dossier ou un
        pack entier, :meth:`send_folder_to_deluge`, ou un glisser-déposer.
        """
        from .sendfiles import open_filter, send_files

        chemins = [p for p in (paths or []) if p]
        if not chemins:
            chemins, _filtre = QFileDialog.getOpenFileNames(
                self, tr("Envoyer au Deluge"), self._start_folder(),
                open_filter())
        if chemins:
            send_files(self, chemins, dest or self._drop_destination())

    def send_folder_to_deluge(self) -> None:
        """Envoie un dossier entier — un pack téléchargé, par exemple."""
        from .sendfiles import send_files

        dossier = QFileDialog.getExistingDirectory(
            self, tr("Envoyer un dossier au Deluge"), self._start_folder())
        if dossier:
            send_files(self, [dossier], self._drop_destination())

    def _drop_destination(self) -> str:
        """Le dossier d'échantillons choisi sur la page Échantillons, s'il y
        en a un : on dépose là où l'on regarde."""
        page = self._stack.currentWidget()
        dossier = str(getattr(page, "_folder", "") or "")
        return dossier if dossier.upper().startswith("SAMPLES") else ""

    def dragEnterEvent(self, event) -> None:  # noqa: N802 - API Qt
        from .sendfiles import local_paths, where_it_goes

        try:
            if local_paths(event.mimeData()):
                event.acceptProposedAction()
                self._drop_veil.show_over(
                    self.centralWidget().rect(),
                    where_it_goes(self.ctx)
                    or tr("Choisissez d'abord la carte, dans les réglages."))
                return
        except Exception as exc:       # noqa: BLE001 - un dépôt ne casse rien
            log.debug("dépôt refusé : %s", exc)
        event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802 - API Qt
        if self._drop_veil.isVisible():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:  # noqa: N802 - API Qt
        self._drop_veil.hide()
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:  # noqa: N802 - API Qt
        from .sendfiles import local_paths

        self._drop_veil.hide()
        chemins = local_paths(event.mimeData())
        if not chemins:
            event.ignore()
            return
        event.acceptProposedAction()
        destination = self._drop_destination()
        # Après le dépôt, pas pendant : l'Explorateur attend que le dépôt
        # se termine, et une question posée ici le figerait avec nous.
        QTimer.singleShot(0, lambda: self._safely(
            lambda: self.send_to_deluge(chemins, destination)))

    def changeEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().changeEvent(event)
        try:
            from PyQt6.QtCore import QEvent

            if event.type() == QEvent.Type.ActivationChange \
                    and self.isActiveWindow():
                self.card_work.on_focus()
        except Exception as exc:       # noqa: BLE001 - un retour ne casse rien
            log.debug("retour dans la fenêtre : %s", exc)

    def _follow_tempo(self, bpm: float) -> None:
        """Les pages qui ont un tempo prennent celui de la machine.

        Seulement quand le tempo arrondi change : l'horloge fluctue d'un
        dixième, et réécrire les champs à chaque impulsion empêcherait de
        les modifier à la main.
        """
        arrondi = int(round(float(bpm)))
        if arrondi == self._tempo_suivi:
            return
        self._tempo_suivi = arrondi
        suivis = 0
        for page in self._pages.values():
            suivre = getattr(page, "follow_tempo", None)
            if suivre is None:
                continue
            try:
                if suivre(arrondi):
                    suivis += 1
            except Exception as exc:   # noqa: BLE001
                log.debug("tempo non transmis à une page : %s", exc)
        if suivis:
            self.statusBar().showMessage(
                tr("Tempo du Deluge : %d BPM, repris par les outils.")
                % arrondi, 4000)

    def open_live_window(self) -> None:
        """Ouvre — ou ramène devant — la fenêtre « Deluge en direct »."""
        from .livewindow import DelugeLiveWindow

        if self._live_window is None:
            self._live_window = DelugeLiveWindow(self.ctx, self)
            self._live_window.settingsRequested.connect(
                lambda: (self.go_to("Settings"), self.raise_(),
                         self.activateWindow()))
        self._live_window.show()
        self._live_window.raise_()
        self._live_window.activateWindow()


    # -- la colonne des espaces ---------------------------------------------- #

    def _build_rail(self) -> QWidget:
        """La colonne : l'emblème, puis un pad par espace — les réglages
        en bas. Elle court sur toute la hauteur de la fenêtre, et garde
        toujours la largeur de ses pads."""
        self._rail = QFrame(self)
        self._rail.setObjectName("Sidebar")
        self._rail.setFixedWidth(RAIL_WIDTH)

        column = QVBoxLayout(self._rail)
        column.setContentsMargins(0, 0, 0, 8)
        column.setSpacing(4)

        # L'emblème du guide, à la hauteur de la barre du haut. Il scintille
        # tant qu'un son joue (:meth:`_tick`), comme la noctiluque quand
        # l'eau bouge ; au repos il ne bouge pas.
        self._emblem = PadEmblem(GOLD, "", 36, self._rail, animated=False)
        column.addWidget(self._emblem, 0, Qt.AlignmentFlag.AlignHCenter)
        column.addSpacing(6)

        #: Le pad de chaque espace, par sa clé.
        self._space_pads: dict[str, SpacePad] = {}
        for espace in spaces.SPACES:
            if espace is spaces.SPACES[-1]:
                column.addStretch(1)
            pad = SpacePad(tr(espace.title), espace.icon, self._rail)
            pad.setToolTip("%s — %s  (Ctrl+%s)" % (
                tr(espace.title), tr(espace.hint), spaces.mark(espace.key)))
            pad.clicked.connect(
                lambda _c=False, k=espace.key: self._safely(
                    lambda: self.open_space(k)))
            column.addWidget(pad)
            self._space_pads[espace.key] = pad
        return self._rail

    # -- barre d'état ------------------------------------------------------- #

    def _tint_header(self, teinte: str) -> None:
        """Teinte le filet lumineux et la lueur du fond à la couleur de la
        page affichée."""
        try:
            self._accent_strip.set_color(teinte)
            self.centralWidget().set_color(teinte)
        except Exception as exc:        # noqa: BLE001 - simple décor
            log.debug("teinte d'en-tête impossible : %s", exc)

    def _build_status_bar(self) -> None:
        bar = self.statusBar()

        self._progress = BusyBar()
        self._progress.setFixedWidth(160)
        self._progress.setVisible(False)
        bar.addPermanentWidget(self._progress)

        # Le hub MIDI tourne quelle que soit la page : sa pastille le dit
        # d'ici, et y mène.
        self._hub_chip = QPushButton("")
        self._hub_chip.setFlat(True)
        self._hub_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        self._hub_chip.setStyleSheet(
            "QPushButton { border: none; padding: 0 8px; }")
        self._hub_chip.setVisible(False)
        self._hub_chip.clicked.connect(
            lambda _c=False: self._safely(lambda: self.go_to("Hub")))
        bar.addPermanentWidget(self._hub_chip)

        self._playing = QLabel("")
        self._playing.setFixedWidth(90)
        bar.addPermanentWidget(self._playing)

        # La bascule du niveau : l'essentiel de chaque page, ou tout. Elle
        # était dans la barre du haut ; elle reste visible ici, sans rien y
        # prendre au lecteur.
        self._level_switch = LevelSwitch(height=22)
        self._level_switch.setChecked(self.ctx.settings.advanced)
        self._level_switch.setToolTip(
            tr("Simple : l'essentiel de chaque page. Avancé : tous les "
               "réglages et toutes les commandes  (Ctrl+E)"))
        self._level_switch.set_accent(self.ctx.settings.theme_accent or GOLD)
        self._level_switch.clicked.connect(
            lambda checked=False: self._safely(
                lambda: self.set_interface_level(
                    "avance" if checked else "simple")))
        bar.addPermanentWidget(self._level_switch)

        self._space = QLabel("")
        bar.addPermanentWidget(self._space)

        # Comme la machine affiche ses messages en surimpression sur son
        # écran, l'écran de la barre du haut reprend chaque message de la
        # barre d'état quelques secondes : on le lit là où l'on regarde.
        bar.messageChanged.connect(self._flash)

        # L'indicateur de lecture et l'espace libre se rafraîchissent seuls.
        self._ticker = QTimer(self)
        self._ticker.setInterval(1000)
        self._ticker.timeout.connect(self._tick)
        self._ticker.start()

        # La liaison vivante : ce que la machine envoie (horloge, écran,
        # réglages, notes) est traité vingt-cinq fois par seconde, et ne
        # coûte rien quand rien n'arrive.
        self._link_timer = QTimer(self)
        self._link_timer.setInterval(40)
        self._link_timer.timeout.connect(self._service_link)
        self._link_timer.start()

        # Le niveau de sortie suit le lecteur vingt fois par seconde ; tant
        # qu'aucun voyant ne change — et d'abord quand rien ne joue —, rien
        # ne se retrace.
        self._meter_timer = QTimer(self)
        self._meter_timer.setInterval(50)
        self._meter_timer.timeout.connect(self._follow_output)
        self._meter_timer.start()

        # La carte reste dans le Deluge : la copie de travail se tient à son
        # image (firmware 1.3, par USB). Les pages l'interrogent par le
        # contexte.
        from .cardwork import CardWork

        self.card_work = CardWork(self)
        self.ctx.card_work = self.card_work
        self.card_work.stateChanged.connect(self._card_work_changed)
        self.card_work.workChanged.connect(self._work_received)
        bar.showMessage(tr("Prêt."))

    def _tick(self) -> None:
        """Met à jour les indicateurs de la barre d'état."""
        try:
            player = self.ctx.player
            playing = bool(player is not None and player.is_playing)
            # Sans sortie audio, la lecture avance en silence : l'indicateur
            # le dit, et la première fois la barre d'état dit pourquoi.
            muette = playing and not player.available
            self._playing.setText(tr("● lecture muette") if muette
                                  else tr("● lecture") if playing else "")
            self._playing.setStyleSheet(
                f"color: {PAD_AMBER};" if muette
                else f"color: {PAD_GREEN};" if playing else "")
            self._playing.setToolTip(player.silence_reason() if muette else "")
            silences = getattr(player, "silent_plays", 0) if player else 0
            if silences and not getattr(self, "_silence_told", False):
                self._silence_told = True
                self.statusBar().showMessage(
                    tr("Rien ne s'entend : %s.") % player.silence_reason(),
                    15000)
            # L'emblème de la colonne scintille tant qu'un son joue.
            self._emblem.set_animated(playing)
            self._refresh_transport()

            busy = tasks.active_count()
            self._progress.setVisible(busy > 0)
            if busy > 0:
                self._progress.set_busy(True)

            self._poll_midi()
            self._poll_hub()
            if self._update_answer is not None:
                answer, self._update_answer = self._update_answer, None
                self._update_known(*answer)
        except Exception as exc:  # noqa: BLE001 - un indicateur ne casse rien
            log.debug("barre d'état : %s", exc)

    def _follow_output(self) -> None:
        """Le niveau de sortie suit ce que le lecteur vient de sortir, et
        la valeur que la page affichée en dit — l'atelier, le niveau court
        de ce que joue son moteur ; les autres, rien. Sans lecteur, ou s'il
        ne répond pas, les voyants retombent."""
        niveaux, valeur = (0.0, 0.0), ""
        try:
            lire = getattr(self.ctx.player, "output_levels", None)
            if callable(lire):
                niveaux = lire()
            page = self._pages.get(self._current_key())
            if page is not None:
                valeur = page.output_reading()
        except Exception as exc:  # noqa: BLE001 - un indicateur ne casse rien
            log.debug("niveau de sortie non suivi : %s", exc)
        self._meter.set_levels(*niveaux)
        self._meter.set_reading(valeur)

    def _card_counts(self) -> str:
        """Le contenu de la carte en une ligne d'écran, ou rien."""
        try:
            stats = self.ctx.lib.stats() if self.ctx.lib is not None else {}
        except Exception as exc:  # noqa: BLE001 - l'index peut manquer
            log.debug("statistiques indisponibles : %s", exc)
            return ""
        morceaux = []
        # « 1 morceau », « 56 morceaux » : chaque mot suit son compte.
        for cle, un, plusieurs in (
                ("samples", N_("son"), N_("sons")),
                ("synths", N_("preset"), N_("presets")),
                ("kits", N_("kit"), N_("kits")),
                ("songs", N_("morceau"), N_("morceaux"))):
            valeur = int((stats or {}).get(cle, 0) or 0)
            if valeur:
                morceaux.append("%s %s" % (integer(valeur),
                                           plural(valeur, un, plusieurs)))
        return " · ".join(morceaux)

    def _refresh_header(self) -> None:
        """Met à jour l'écran de la carte et l'espace libre.

        Le texte du bouton garde le chemin complet, comme avant ; l'écran
        en montre le nom en grand, et le contenu de la carte en petit.
        """
        path = self.ctx.settings.sd_path
        nom = Path(path).name if path else ""
        role = self.ctx.settings.card_role(path) if path else ""
        if self.ctx.has_card:
            self._card_button.setText(f"  {path}")
            contenu = self._card_counts()
            etiquette = (tr("CARTE · %s") % contenu) if contenu else (
                tr("CARTE · pas encore analysée"))
            grand = (nom or path).upper()
            infobulle = tr("%s\n\nCliquez pour changer de carte.") % path
            travail = getattr(self, "card_work", None)
            if role == "travail":
                grand = tr("CARTE DU DELUGE")
                etiquette = (tr("COPIE DE TRAVAIL · %s") % contenu) \
                    if contenu else tr("COPIE DE TRAVAIL")
                # Ce qui attend le Deluge se lit là où l'on regarde.
                if travail is not None and travail.busy:
                    etiquette = tr("COPIE DE TRAVAIL · SYNCHRONISATION…")
                elif travail is not None and travail.pending:
                    etiquette = (tr("COPIE DE TRAVAIL · %d À ENVOYER")
                                 % len(travail.pending))
                etat = travail.summary() if travail is not None else ""
                infobulle = (tr("Copie de travail de la carte, tenue à son "
                                "image par USB :\n%s\n\n%s")
                             % (path, etat)).strip()
            elif role == "sauvegarde":
                etiquette = tr("SAUVEGARDE · LECTURE SEULE")
                infobulle = (tr("%s\n\nLa sauvegarde de la carte : "
                                "l'application la lit, elle n'y écrit jamais. "
                                "Réglages ▸ Carte du Deluge pour travailler "
                                "sur la carte.") % path)
            self._card_button.set_display(etiquette, grand,
                                          "warn" if role == "sauvegarde"
                                          else "hi")
            self._card_button.setToolTip(infobulle)
        elif path:
            self._card_button.setText("  " + tr("%s  (invalide)") % path)
            self._card_button.set_display(tr("CARTE INTROUVABLE"),
                                          (nom or path).upper(), "error")
            self._card_button.setToolTip(
                tr("%s\n\nCe dossier ne contient pas d'arborescence "
                   "Deluge. Cliquez pour en choisir un autre.") % path)
        else:
            self._card_button.setText(
                "  " + tr("Aucune carte — cliquez pour choisir"))
            self._card_button.set_display(tr("AUCUNE CARTE"),
                                          tr("CLIQUEZ POUR CHOISIR"), "warn")
            self._card_button.setToolTip(
                tr("Aucune carte choisie. Cliquez pour indiquer où elle est."))

        free = total = 0
        if self.ctx.sd is not None:
            try:
                free, total = self.ctx.sd.free_space()
            except Exception:  # noqa: BLE001
                free = total = 0
        if not total:
            self._space.setText("")
        elif self.ctx.sd.is_volume:
            self._space.setText(tr("%s libres") % human_size(free))
        else:
            self._space.setText(tr("%s libres sur le disque")
                                % human_size(free))

    # -- menus et raccourcis ------------------------------------------------ #

    def _build_menus(self) -> None:
        bar = self.main_menu()

        file_menu = bar.addMenu(tr("&Fichier"))
        self._add_action(file_menu, tr("Choisir la carte…"), self._choose_card,
                         "Ctrl+O")
        self._add_action(file_menu, tr("Analyser la carte"), self.scan_card,
                         "Ctrl+R")
        self._add_action(file_menu, tr("Sauvegarder la carte"),
                         lambda: self.go_to("Health"))
        file_menu.addSeparator()
        self._add_action(file_menu, tr("Envoyer des fichiers au Deluge…"),
                         self.send_to_deluge, "Ctrl+I")
        self._add_action(file_menu, tr("Envoyer un dossier au Deluge…"),
                         self.send_folder_to_deluge, "Ctrl+Shift+I")
        file_menu.addSeparator()
        self._add_action(file_menu, tr("Quitter"), self.close, "Ctrl+Q")

        edit_menu = bar.addMenu(tr("&Édition"))
        self._add_action(edit_menu, tr("Rechercher"), self._focus_search,
                         "Ctrl+F")
        self._add_action(edit_menu, tr("Réglages…"),
                         lambda: self.go_to("Settings"), "Ctrl+,")

        tools_menu = bar.addMenu(tr("&Outils"))
        self._add_action(tools_menu, tr("Nouveau morceau"), self.new_song,
                         "Ctrl+N")
        self._add_action(tools_menu, tr("Ouvrir un morceau du Deluge…"),
                         self.open_song_in_atelier)
        self._add_action(tools_menu, tr("Générateur de presets"),
                         lambda: self.go_to("Generator"), "Ctrl+G")
        self._add_action(tools_menu, tr("Mémo"),
                         lambda: self.go_to("Toolbox"))
        self._add_action(tools_menu, tr("Santé de la carte"),
                         lambda: self.go_to("Health"))
        tools_menu.addSeparator()
        self._add_action(tools_menu, tr("Deluge en direct"),
                         self.open_live_window, "Ctrl+D")
        self._add_action(tools_menu, tr("Synchroniser avec le Deluge"),
                         self.sync_deluge, "Ctrl+Shift+D")
        self._add_action(tools_menu, tr("Firmware du Deluge…"),
                         self.open_firmware)
        tools_menu.addSeparator()
        self._level_action = self._add_action(
            tools_menu, tr("Mode avancé"), self.toggle_level, "Ctrl+E")
        self._level_action.setCheckable(True)
        self._level_action.setChecked(self.ctx.settings.advanced)

        self._build_language_menu(bar)

        help_menu = bar.addMenu(tr("&Aide"))
        self._add_action(help_menu, tr("Manuel"), self.open_manual, "F1")
        self._add_action(help_menu, tr("Premiers pas"),
                         lambda: self.open_manual("premiers-pas"))
        help_menu.addSeparator()
        self._add_action(help_menu, tr("Raccourcis clavier"),
                         self._show_shortcuts)
        help_menu.addSeparator()
        self._add_action(help_menu, tr("Signaler un problème…"),
                         self.report_problem)
        self._add_action(help_menu, tr("Rechercher une nouvelle version"),
                         lambda: self.check_for_update(manual=True))
        self._add_action(help_menu, tr("À propos"), self._show_about)

    def _build_language_menu(self, bar) -> None:
        """Le menu Langue : chaque langue écrite dans la sienne.

        « Français » et « English » ne se traduisent pas : qui a choisi par
        mégarde une langue qu'il ne lit pas doit retrouver la sienne d'un
        coup d'œil. La langue retenue est cochée — celle des réglages, qui
        peut attendre le prochain démarrage.
        """
        menu = bar.addMenu(tr("&Langue"))
        groupe = QActionGroup(self)
        groupe.setExclusive(True)
        choisie = i18n.normalize(self.ctx.settings.language)
        for code, nom in LANGUAGES:
            action = QAction(nom, self)
            action.setCheckable(True)
            action.setChecked(code == choisie)
            action.setData(code)
            action.triggered.connect(
                lambda _checked=False, c=code:
                self._safely(lambda: self.choose_language(c)))
            groupe.addAction(action)
            menu.addAction(action)
            self._language_actions[code] = action
        self._language_menu = menu

    def _add_action(self, menu, label: str, slot, shortcut: str = "") -> QAction:
        action = QAction(label, self)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
            # Le menu ne se montre qu'ouvert : pour que le raccourci vaille
            # menu fermé, l'action est aussi celle de la fenêtre.
            self.addAction(action)
        action.triggered.connect(lambda _checked=False: self._safely(slot))
        menu.addAction(action)
        return action

    def _safely(self, slot) -> None:
        """Exécute une action de menu sans laisser passer d'exception."""
        try:
            slot()
        except Exception:  # noqa: BLE001 - rempart, cf. SPEC §6.3
            log.exception("action de menu en échec")
            self.statusBar().showMessage(
                tr("Action impossible : voir le journal."), 8000)

    def _build_shortcuts(self) -> None:
        """``Ctrl+1`` à ``Ctrl+5`` pour les espaces, ``Alt+1`` à ``Alt+4``
        pour les onglets de l'espace affiché, ``Ctrl+M`` pour le hub MIDI,
        ``Espace`` pour l'écoute, ``F10`` pour le menu. ``Ctrl+,``, l'autre
        raccourci des Réglages, est dans le menu Édition."""
        for espace in spaces.SPACES:
            action = QAction(self)
            action.setShortcut(
                QKeySequence("Ctrl+%s" % spaces.mark(espace.key)))
            action.triggered.connect(
                lambda _c=False, k=espace.key: self._safely(
                    lambda: self.open_space(k)))
            self.addAction(action)
        for rang in range(max(len(e.pages) for e in spaces.SPACES)):
            action = QAction(self)
            action.setShortcut(QKeySequence("Alt+%d" % (rang + 1)))
            action.triggered.connect(
                lambda _c=False, r=rang: self._safely(
                    lambda: self.open_tab(r)))
            self.addAction(action)
        for key, lettre in self._letters.items():
            action = QAction(self)
            action.setShortcut(QKeySequence(f"Ctrl+{lettre}"))
            action.triggered.connect(
                lambda _c=False, k=key: self.go_to(k))
            self.addAction(action)

        play = QAction(self)
        play.setShortcut(QKeySequence(Qt.Key.Key_Space))
        play.triggered.connect(lambda _c=False: self._safely(self.toggle_play))
        self.addAction(play)

        # F10, la touche des menus : elle ouvre celui de l'application.
        menu = QAction(self)
        menu.setShortcut(QKeySequence(Qt.Key.Key_F10))
        menu.triggered.connect(lambda _c=False: self._safely(self._open_menu))
        self.addAction(menu)

    # -- navigation --------------------------------------------------------- #

    def go_to(self, key: str) -> None:
        """Affiche une page, en la créant si c'est la première fois.

        ``key`` peut être une adresse : ``"Health#Doublons"`` ouvre la santé
        de la carte et la place sur son onglet des doublons. Le raccourci du
        tableau de bord amène ainsi directement là où le travail se fait, au
        lieu de laisser l'utilisateur chercher parmi cinq onglets.
        """
        key, _, partie = str(key or "").partition("#")
        if key not in self._classes:
            log.debug("page inconnue : %r", key)
            return
        page = self._pages.get(key)
        nouvelle = page is None
        if page is None:
            page = self._create_page(key)
            if page is None:
                return
        # Une page qui devient visible se rafraîchit d'elle-même
        # (``Page.showEvent``). La rafraîchir ici aussi la faisait travailler
        # deux fois à chaque visite — deux diagnostics de santé d'une seconde
        # pour le tableau de bord, mesurés sur la carte de l'utilisateur. On
        # ne le fait donc que si elle était déjà affichée : aucun événement
        # d'affichage ne viendra alors.
        deja_affichee = (self._stack.currentWidget() is page
                         and page.isVisible())
        self._stack.setCurrentWidget(page)
        espace = spaces.space_of(key)
        if espace is not None:
            self._space_page[espace.key] = key
        for cle, pad in self._space_pads.items():
            # Le pad de l'espace s'allume, à la couleur de la page qu'on y
            # montre ; les autres s'éteignent.
            affiche = espace is not None and cle == espace.key
            if affiche:
                pad.set_color(page_color(key))
            pad.setChecked(affiche)
        self._tint_header(page_color(key))
        if key in self.SEARCHABLE:
            self._last_searchable = key
        self._host_deck(key, page)
        self._refresh_transport()
        if deja_affichee:
            try:
                page.refresh()
            except Exception:  # noqa: BLE001 - la page a déjà son rempart
                log.exception("rafraîchissement de %s en échec", key)
        if nouvelle:
            self._safely(lambda: self._offer_tempo(page))
        if partie:
            self._safely(lambda: page.focus_on(partie))

    def open_space(self, key: str) -> None:
        """Affiche un espace (``"sons"``) : la dernière page qu'on y a vue,
        sa première à défaut. Redemandé alors qu'il est affiché, il revient
        à sa première page — d'une page qui n'a pas su se construire, et
        n'a donc pas d'onglets, on retrouve ainsi les autres. Une clé
        inconnue ne fait rien."""
        espace = spaces.space(key)
        if espace is None:
            log.debug("espace inconnu : %r", key)
            return
        page = self._space_page.get(espace.key)
        if page not in espace.pages or self.current_space() == espace.key:
            page = espace.pages[0]
        self.go_to(page)

    def open_tab(self, index: int) -> None:
        """Affiche la page de rang ``index`` (0 en tête) dans l'espace
        affiché ; rien si l'espace n'en a pas autant."""
        espace = spaces.space(self.current_space())
        if espace is not None and 0 <= int(index) < len(espace.pages):
            self.go_to(espace.pages[int(index)])

    def current_space(self) -> str:
        """La clé de l'espace de la page affichée (``"sons"``), ou rien."""
        espace = spaces.space_of(self._current_key())
        return espace.key if espace is not None else ""

    def _offer_tempo(self, page) -> None:
        """Une page ouverte pendant que la machine joue prend son tempo.

        Les pages ne se construisent qu'à leur première visite : sans cela,
        une page ouverte après l'arrivée de l'horloge garderait le tempo du
        genre. Une seule fois — ensuite, c'est l'utilisateur qui décide.
        """
        lien = self.ctx.link
        suivre = getattr(page, "follow_tempo", None)
        if (suivre is None or lien is None or not lien.is_connected
                or lien.tempo is None
                or not getattr(self.ctx.settings, "midi_follow_tempo", True)):
            return
        suivre(int(round(float(lien.tempo))))

    def _create_page(self, key: str):
        """Instancie une page et branche ses signaux."""
        cls = self._classes[key]
        try:
            page = cls(self.ctx, self)
        except Exception:  # noqa: BLE001
            log.exception("création de la page %s impossible", key)
            self.statusBar().showMessage(
                tr("La page « %s » n'a pas pu être ouverte.") % tr(cls.TITLE),
                8000)
            return None

        self._pages[key] = page
        self._stack.addWidget(page)
        self._connect_page(key, page)
        return page

    def _connect_page(self, key: str, page) -> None:
        """Branche les signaux d'une page sur la fenêtre."""
        page.status.connect(
            lambda message: self.statusBar().showMessage(message, 10000))
        page.settingsRequested.connect(lambda: self.go_to("Settings"))

        # Chaque page expose les signaux qui lui sont propres ; on les
        # branche s'ils existent, sans supposer leur présence.
        connections = {
            "navigateRequested": self.go_to,
            "detectRequested": self._check_card,
            "scanFinished": self.refresh_all,
            "cardModified": self._card_written,
            "presetSaved": lambda _rel: self._card_written(),
            "songWritten": lambda _rel: self._card_written(),
            "cardChanged": self._card_changed,
            "accentChanged": self._accent_changed,
            "resetIndexRequested": self.refresh_all,
            "fullScanRequested": lambda: self._safely(
                lambda: self.scan_card(full=True)),
            "openInGenerator": self._open_in_generator,
            "liveRequested": self.open_live_window,
            "sendRequested": self.send_to_deluge,
            "syncRequested": self.sync_deluge,
            "backupRequested": lambda: self.card_work.update_backup(self),
            "toAtelier": lambda offre: self._safely(
                lambda: self._to_atelier(offre)),
            "levelChanged": lambda niveau: self._safely(
                lambda: self.set_interface_level(niveau)),
            "songRequested": lambda: self._safely(self.open_song_in_atelier),
        }
        for name, slot in connections.items():
            signal = getattr(page, name, None)
            if signal is None or not hasattr(signal, "connect"):
                continue
            try:
                signal.connect(slot)
            except TypeError as exc:
                log.debug("signal %s.%s non branché : %s", key, name, exc)
            else:
                if name == "scanFinished":
                    # La page ne se rafraîchit plus d'elle-même : la fenêtre
                    # le fait (``DashboardPage._scan_done``).
                    page.scan_listened = True

    def _open_in_generator(self, rel: str) -> None:
        """Ouvre un preset de la carte dans le générateur."""
        card = self.ctx.sd
        if card is None or not rel:
            return
        from ..core.model import SynthPreset

        try:
            preset = SynthPreset.load(card.abs(rel))
        except Exception:  # noqa: BLE001
            log.exception("preset illisible pour le générateur : %s", rel)
            self.statusBar().showMessage(tr("Preset illisible : %s") % rel,
                                         8000)
            return
        self.go_to("Generator")
        page = self._pages.get("Generator")
        starter = getattr(page, "start_from", None)
        if callable(starter):
            starter(preset)

    def refresh_all(self) -> None:
        """Rafraîchit la page visible, et marque les autres à rafraîchir.

        Les pages cachées se rafraîchissent d'elles-mêmes à leur prochain
        affichage (``showEvent``) : inutile de les parcourir maintenant.
        """
        self._refresh_header()
        current = self._stack.currentWidget()
        if current is not None and hasattr(current, "refresh"):
            try:
                current.refresh()
            except Exception:  # noqa: BLE001
                log.exception("rafraîchissement en échec")

    # -- le niveau de l'interface ------------------------------------------ #

    def set_interface_level(self, level: str) -> None:
        """« simple » ou « avance » : retenu, puis appliqué à toutes les pages.

        La bascule de la barre d'état, le menu et les réglages disent tous
        trois le même état ; seules les pages déjà bâties se réarrangent, les
        autres liront le niveau à leur premier affichage.
        """
        from ..config import normalize_level

        level = normalize_level(level)
        self.ctx.settings.interface_level = level
        try:
            self.ctx.save()
        except Exception:  # noqa: BLE001
            log.exception("enregistrement du niveau impossible")
        avance = level == "avance"
        for temoin in (self._level_switch, getattr(self, "_level_action",
                                                   None)):
            if temoin is not None and temoin.isChecked() != avance:
                temoin.blockSignals(True)
                temoin.setChecked(avance)
                temoin.blockSignals(False)
        for page in self._pages.values():
            appliquer = getattr(page, "apply_level", None)
            if callable(appliquer):
                try:
                    appliquer()
                except Exception:  # noqa: BLE001
                    log.exception("niveau non appliqué à une page")
        self._fit_header(self.width())
        self.statusBar().showMessage(
            tr("Mode avancé : tous les réglages et toutes les commandes sont "
               "visibles.") if avance else
            tr("Mode simple : l'essentiel de chaque page ; le reste revient "
               "en mode avancé."), 6000)

    def toggle_level(self) -> None:
        """Passe d'un niveau à l'autre  (Ctrl+E)."""
        self.set_interface_level(
            "simple" if self.ctx.settings.advanced else "avance")

    # -- l'atelier ------------------------------------------------------------ #

    def new_song(self) -> None:
        """Un morceau neuf : l'atelier, à sa première étape."""
        self.go_to("Atelier#Style")

    def open_song_in_atelier(self) -> None:
        """Ouvre dans l'atelier un morceau de la carte, choisi dans la liste."""
        self.go_to("Atelier")
        page = self._pages.get("Atelier")
        choisir = getattr(page, "_import_song", None)
        if callable(choisir):
            choisir()

    def _to_atelier(self, offre) -> None:
        """Un son ou un kit d'une autre page rejoint le morceau de l'atelier.

        ``offre`` : ``{"preset", "part", "options", "edited"}`` ou
        ``{"kit"}``. L'atelier vient devant, sur l'étape où l'on écoute.
        """
        offre = dict(offre or {})
        self.go_to("Atelier")
        page = self._pages.get("Atelier")
        if page is None:
            return
        if offre.get("kit") is not None:
            page.offer_kit(offre["kit"])
        elif offre.get("preset") is not None:
            page.offer_preset(offre["preset"], offre.get("part", ""),
                              options=offre.get("options"),
                              edited=bool(offre.get("edited")))

    # -- actions ------------------------------------------------------------ #

    def scan_card(self, full: bool = False) -> None:
        """Lance l'analyse depuis le tableau de bord, qui la porte déjà.

        Incrémentale (Ctrl+R, menu Fichier) ; ``full`` relit toute la carte
        (Réglages ▸ [Tout réanalyser]).
        """
        self.go_to("Dashboard")
        page = self._pages.get("Dashboard")
        starter = getattr(page, "_start_scan", None)
        if callable(starter):
            starter(full=bool(full))

    #: Ce qu'une page offre à l'écoute, du plus parlant au plus brut : son
    #: écoute à elle, celle de sa rangée, sa lecture. Seules comptent celles
    #: qui s'appellent sans argument (:meth:`_page_listener`) : sur les
    #: pages Kits et Générateur, ``_play`` attend un son — [Espace]
    #: l'appelait telle quelle, et n'y faisait rien.
    LISTENERS = ("_listen", "_listen_row", "_play")

    def _page_listener(self):
        """La méthode d'écoute de la page affichée, ou rien : la première
        de :data:`LISTENERS` qui s'appelle sans argument."""
        from .pages.base import _arite

        page = self._stack.currentWidget()
        for name in self.LISTENERS:
            action = getattr(page, name, None)
            # Zéro argument — ou autant qu'on veut.
            if callable(action) and not _arite(action):
                return action
        return None

    def _refresh_transport(self) -> None:
        """La touche d'écoute de la barre du haut est allumée quand la page
        a quelque chose à faire entendre, éteinte — et le dit — sinon."""
        ecoutable = self._page_listener() is not None
        self._play_button.setEnabled(ecoutable)
        self._play_button.setToolTip(
            tr("Écouter ce que montre la page  (Espace)") if ecoutable
            else tr("Rien à écouter sur cette page"))

    def play_page(self) -> None:
        """Lance l'écoute de la page affichée : sa sélection, son clip, son
        morceau. (Sans lecteur audio, chaque page sait déjà ne rien
        faire.)"""
        action = self._page_listener()
        if action is None:
            return
        try:
            action()
        except Exception:  # noqa: BLE001
            log.exception("écoute impossible")

    def stop_playback(self) -> None:
        """Arrête ce qui joue — et ce que l'atelier s'apprêtait à faire
        entendre : d'une autre page aussi, son écoute a plus à arrêter que
        le lecteur (un rendu en calcul, le moteur, ses têtes de lecture)."""
        player = self.ctx.player
        if player is None:
            return
        atelier = self._pages.get("Atelier")
        try:
            if atelier is not None and getattr(atelier, "_built", False):
                atelier._stop()
            player.stop()
        except Exception as exc:  # noqa: BLE001
            log.debug("arrêt impossible : %s", exc)
        self.statusBar().showMessage(tr("Lecture arrêtée."), 4000)

    def toggle_play(self) -> None:
        """[Espace] : arrête la lecture en cours, ou lance l'écoute de la
        page."""
        player = self.ctx.player
        if player is None:
            return
        try:
            if player.is_playing:
                self.stop_playback()
                return
        except Exception as exc:  # noqa: BLE001
            log.debug("état du lecteur indisponible : %s", exc)
        self.play_page()

    #: Les pages de « Sons » qui ont un champ de recherche, la première par
    #: défaut.
    SEARCHABLE = ("Synths", "Kits", "Samples")

    def _focus_search(self) -> None:
        """Ctrl+F : le champ de recherche de la page affichée. Sur une page
        qui n'a rien à chercher, il mène à « Sons » — à la dernière liste
        qu'on y a regardée, les presets à défaut.

        (La barre du haut avait un champ « Rechercher partout… » qui ne
        cherchait que des échantillons ; chaque liste a le sien.)"""
        page = self._stack.currentWidget()
        champ = getattr(page, "_search", None)
        if champ is None:
            self.go_to(self._last_searchable)
            champ = getattr(self._pages.get(self._last_searchable),
                            "_search", None)
        if champ is not None:
            champ.setFocus(Qt.FocusReason.ShortcutFocusReason)
            champ.selectAll()

    # -- carte SD ----------------------------------------------------------- #

    def _match_index_to_card(self) -> None:
        """Écarte l'index s'il décrit une autre carte que celle choisie."""
        if self.ctx.sd is None or self.ctx.lib is None:
            return
        from ..core.scan import forget_other_card

        try:
            if forget_other_card(self.ctx.sd, self.ctx.lib):
                self.statusBar().showMessage(
                    tr("Nouvelle carte : lancez « Analyser la carte » pour "
                       "l'indexer."), 0)
        except Exception:  # noqa: BLE001
            log.exception("comparaison de l'index et de la carte impossible")

    def _update_index_on_start(self) -> None:
        """Relit en arrière-plan ce qui a changé sur la carte depuis la
        dernière analyse : une fraction de seconde, en lecture seule.

        Mesuré sur la carte de l'utilisateur : son index annonçait encore
        125 échantillons manquants et une note de 85, alors qu'une
        réparation les avait rétablis depuis ; 10 fichiers relus en 0,2 s
        ramenaient la note à 90.
        """
        if not getattr(self.ctx.settings, "index_on_start", True):
            return
        page = self._pages.get("Dashboard") or self._create_page("Dashboard")
        if page is None:
            return
        try:
            page.update_index()
        except Exception:  # noqa: BLE001 - l'index se rattrapera à la main
            log.exception("mise à jour de l'index au démarrage impossible")

    def _check_card(self) -> None:
        """Au démarrage : propose une carte si aucune n'est valide."""
        self._refresh_header()
        if self.ctx.has_card:
            self.statusBar().showMessage(
                tr("Carte : %s") % self.ctx.settings.sd_path, 6000)
            self._match_index_to_card()
            self._update_index_on_start()
            self._safely(self.card_work.on_start)
            return

        found = []
        try:
            found = sdmod.detect_sd_cards()
        except Exception as exc:  # noqa: BLE001
            log.debug("détection impossible : %s", exc)

        if found:
            lines = "\n".join(f"  •  {p}" for p in found[:6])
            answer = QMessageBox.question(
                self, tr("Carte Deluge détectée"),
                plural(len(found),
                       N_("%d carte trouvée :\n\n%s\n\nUtiliser « %s » ?"),
                       N_("%d cartes trouvées :\n\n%s\n\nUtiliser « %s » ?"))
                % (len(found), lines, found[0]),
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes)
            if answer == QMessageBox.StandardButton.Yes:
                self._card_changed(str(found[0]))
                return

        # Aucune carte : on ouvre les réglages, qui expliquent quoi faire.
        self.go_to("Settings")
        self.statusBar().showMessage(
            tr("Indiquez l'emplacement de votre carte SD pour commencer."),
            0)

    def _choose_card(self) -> None:
        start = self.ctx.settings.sd_path or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(
            self, tr("Choisir la racine de la carte Deluge"), start)
        if chosen:
            self._card_changed(chosen)

    def _card_changed(self, path: str) -> None:
        """Change de carte : reconstruit ``ctx.sd`` et rafraîchit tout."""
        text = str(path or "").strip()
        if not text:
            return
        self.ctx.settings.sd_path = text
        self.ctx.settings.add_recent(text)
        self.ctx.sd = self.ctx.settings.open_card(Path(text))
        try:
            self.ctx.save()
        except Exception:  # noqa: BLE001
            log.exception("enregistrement des réglages impossible")
        self._match_index_to_card()
        # La table MIDI Follow est propre à chaque carte.
        if self.ctx.link is not None:
            try:
                self.ctx.link.load_follow_map(self.ctx.sd)
            except Exception:  # noqa: BLE001
                log.exception("relecture de MIDI Follow impossible")
        # Les canaux que le Deluge écoute aussi : le hub les suit.
        self._safely(self.ctx.refresh_hub_follow)

        self._safely(self.card_work.refresh_pending)
        self._refresh_header()
        # Les pages déjà créées voient une carte différente : elles doivent
        # toutes être rafraîchies, pas seulement la visible.
        for page in self._pages.values():
            try:
                page.refresh()
            except Exception:  # noqa: BLE001
                log.exception("rafraîchissement après changement de carte")

        if self.ctx.has_card:
            self.statusBar().showMessage(
                tr("Carte : %s — lancez une analyse (Ctrl+R).") % text, 0)
        else:
            self.statusBar().showMessage(
                tr("« %s » ne contient pas d'arborescence Deluge.") % text, 0)

    def _accent_changed(self, colour: str) -> None:
        """Réapplique la feuille de style avec le nouvel accent."""
        app = QApplication.instance()
        if app is None:
            return
        try:
            apply_theme(app, colour)
            # La bascule du niveau est le pad allumé de la façade : elle
            # suit la nouvelle couleur.
            self._level_switch.set_accent(colour)
            self.statusBar().showMessage(
                tr("Couleur d'accent appliquée à la façade."), 4000)
        except Exception:  # noqa: BLE001
            log.exception("application du thème impossible")

    # -- langue ------------------------------------------------------------- #

    def choose_language(self, code: str) -> None:
        """Menu Langue : retient la langue, puis propose de redémarrer.

        Les textes se traduisent à la création des widgets : seule une
        fenêtre neuve change de langue. Le choix est enregistré tout de
        suite — « Plus tard » le garde pour le prochain démarrage — et la
        question est posée **dans les deux langues** : celui qui vient de
        choisir une langue qu'il lit mal doit comprendre ce qui va se
        passer.
        """
        code = i18n.normalize(code)
        self.ctx.settings.language = code
        try:
            self.ctx.save()
        except Exception:  # noqa: BLE001
            log.exception("enregistrement de la langue impossible")
        self._mark_language(code)
        if code == i18n.language():
            return
        affichee = i18n.language()
        lignes = [_RESTART_TEXT[(code, code)]]
        if affichee != code:
            lignes.append(_RESTART_TEXT[(code, affichee)])
        reponse = QMessageBox.question(
            self, untranslated("Langue / Language"), "\n".join(lignes),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes)
        if reponse == QMessageBox.StandardButton.Yes:
            self.restart()
        else:
            self.statusBar().showMessage(
                _LATER_TEXT[affichee], 8000)

    def _mark_language(self, code: str) -> None:
        """Coche la langue retenue dans le menu."""
        for cle, action in self._language_actions.items():
            action.setChecked(cle == code)

    def restart(self) -> bool:
        """Ferme la fenêtre pour qu'elle se rouvre aussitôt.

        La fermeture est l'ordinaire : question si un traitement tourne,
        état et page gardés, fils arrêtés, contexte fermé. ``main.py`` voit
        ``restart_requested`` et reconstruit tout. Rend ``False`` si
        l'utilisateur a préféré laisser finir un traitement.
        """
        self.restart_requested = True
        if not self.close():
            self.restart_requested = False
            return False
        app = QApplication.instance()
        if app is not None:
            app.quit()
        return True

    # -- aide --------------------------------------------------------------- #

    def open_manual(self, ancre: str = "") -> None:
        """Ouvre le manuel — ou le ramène devant —, au chapitre de la page
        affichée, ou sur ``ancre`` si elle est donnée.

        Il s'ouvre dans la langue de l'interface ; sa fenêtre permet d'en
        changer. Un lien du manuel vers une page de l'application ramène la
        fenêtre principale devant, sur cette page.
        """
        from .manuel import FenetreManuel

        if self._manual_window is None:
            self._manual_window = FenetreManuel(i18n.language())
            self._manual_window.navigateRequested.connect(
                lambda cible: self._safely(lambda: self._from_manual(cible)))
            self._manual_window.liveRequested.connect(
                lambda: self._safely(self.open_live_window))
        fenetre = self._manual_window
        if ancre:
            fenetre.aller(ancre)
        else:
            fenetre.montrer_page(self._current_key())
        fenetre.show()
        fenetre.raise_()
        fenetre.activateWindow()

    def _from_manual(self, cible: str) -> None:
        """Un lien du manuel demande une page : elle vient devant."""
        self.go_to(cible)
        self.raise_()
        self.activateWindow()

    def _current_key(self) -> str:
        """La clé de la page affichée (``Samples``…), ou rien."""
        courante = self._stack.currentWidget()
        for cle, page in self._pages.items():
            if page is courante:
                return cle
        return ""

    def _show_shortcuts(self) -> None:
        rows = [
            ("Ctrl+N", tr("Nouveau morceau, dans l'atelier")),
            ("Ctrl+E", tr("Mode simple ou avancé")),
            ("Ctrl+R", tr("Analyser la carte")),
            ("Ctrl+F", tr("Le champ de recherche de la page affichée — ou, "
                          "sans lui, celui de la dernière liste de sons")),
            ("F10", tr("Le menu de l'application")),
            ("Ctrl+G", tr("Générateur")),
            ("Ctrl+,", tr("Réglages")),
            ("Ctrl+O", tr("Choisir la carte")),
            ("Ctrl+I", tr("Envoyer des fichiers au Deluge (ou glissez-les "
                          "sur la fenêtre)")),
            (tr("Ctrl+Maj+I"), tr("Envoyer un dossier au Deluge")),
            (tr("Ctrl+Maj+D"), tr("Synchroniser avec le Deluge")),
            ("Ctrl+D", tr("Deluge en direct")),
            ("Ctrl+Z, Ctrl+Y", tr("Dans l'atelier : défaire, puis refaire "
                                  "le dernier geste")),
            ("F11", tr("Dans l'atelier : le clip en grand, dans l'éditeur de "
                       "clip")),
            (tr("Espace"), tr("Écouter / arrêter")),
            ("Ctrl+1 … Ctrl+5", tr("Aller à un espace : l'accueil, "
                                   "l'atelier, les sons, le Deluge, les "
                                   "réglages")),
            ("Alt+1 … Alt+4", tr("Aller à un onglet de l'espace affiché")),
            ("Ctrl+M", tr("Le hub MIDI")),
            ("F1", tr("Le manuel, au chapitre de la page affichée")),
            ("Ctrl+Q", tr("Quitter")),
        ]
        body = "".join(
            f"<tr><td style='padding:3px 16px 3px 0;color:#C79A22;"
            f"white-space:nowrap'><b>{key}</b></td>"
            f"<td style='padding:3px 0'>{label}</td></tr>"
            for key, label in rows)
        QMessageBox.information(
            self, tr("Raccourcis clavier"),
            f"<table style='border-collapse:collapse'>{body}</table>")

    # -- signaler un problème, nouvelles versions ------------------------ #

    def open_firmware(self) -> None:
        """Préparer la carte pour une nouvelle version du firmware."""
        from .firmwaredialog import FirmwareDialog

        FirmwareDialog(self.ctx, self).exec()

    def report_problem(self) -> None:
        """Le rapport à relire, puis la page des tickets sur GitHub."""
        from ..config import LOG_PATH
        from .report import ReportDialog

        ReportDialog(self.ctx, LOG_PATH, self).exec()

    def check_for_update(self, manual: bool = True) -> None:
        """Lit la dernière version publiée, dans un fil : le réseau peut
        être lent, ou absent. Rien ne part sans qu'on l'ait demandé — le
        menu, ou la case des réglages."""
        import threading

        from ..core import updates

        self.ctx.settings.last_update_check = datetime.now().isoformat(
            timespec="seconds")
        self._safely(self.ctx.save)
        if manual:
            self.statusBar().showMessage(
                tr("Recherche d'une nouvelle version…"), 5000)

        def lire() -> None:
            self._update_answer = (manual, updates.latest_release())

        threading.Thread(target=lire, name="versions", daemon=True).start()

    def _auto_update_check(self) -> None:
        self._safely(lambda: self.check_for_update(manual=False))

    def _update_known(self, manual: bool, release) -> None:
        from ..core import updates

        if release is not None and updates.is_newer(release.version):
            self._safely(lambda: self._announce_update(release))
        elif manual and release is None:
            QMessageBox.information(
                self, tr("Nouvelle version"),
                tr("La page des versions n'a pas répondu : pas de réseau, "
                   "ou GitHub indisponible. Réessayez plus tard."))
        elif manual:
            QMessageBox.information(
                self, tr("Nouvelle version"),
                tr("Vous avez la dernière version : %s %s.")
                % (APP_NAME, __version__))

    def _announce_update(self, release) -> None:
        """Propose la nouvelle version : la télécharger et l'installer quand
        ce système le permet (:func:`.core.updates.install_kind`), sinon
        ouvrir sa page."""
        from ..core import updates

        self.statusBar().showMessage(
            tr("%s %s est disponible.") % (APP_NAME, release.version), 15000)
        if self.pending_update is not None \
                and self.pending_update.version == release.version:
            self._offer_install(self.pending_update)
            return
        kind = updates.install_kind()
        asset = updates.asset_for(release, kind)
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(tr("Nouvelle version"))
        installer = None
        if asset is not None:
            box.setText(tr("%s %s est disponible (vous avez la %s). La "
                           "télécharger et l'installer ?")
                        % (APP_NAME, release.version, __version__))
            box.setInformativeText(
                tr("%s Mo, vérifiés avant l'installation. Rien ne change "
                   "tant que vous n'avez pas fermé %s.")
                % (max(1, asset.size >> 20), APP_NAME))
            installer = box.addButton(tr("Télécharger et installer"),
                                      QMessageBox.ButtonRole.AcceptRole)
            page = box.addButton(tr("Voir les nouveautés"),
                                 QMessageBox.ButtonRole.HelpRole)
        else:
            box.setText(tr("%s %s est disponible (vous avez la %s). Ouvrir "
                           "sa page de téléchargement ?")
                        % (APP_NAME, release.version, __version__))
            page = box.addButton(tr("Ouvrir la page"),
                                 QMessageBox.ButtonRole.AcceptRole)
        plus_tard = box.addButton(tr("Plus tard"),
                                  QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(installer or page)
        box.setEscapeButton(plus_tard)
        box.exec()
        choisi = box.clickedButton()
        if installer is not None and choisi is installer:
            self._download_update(release, asset, kind)
        elif choisi is page:
            self._open_url(release.url)

    def _open_url(self, url: str) -> None:
        from PyQt6.QtCore import QUrl
        from PyQt6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl(url))

    def _download_update(self, release, asset, kind: str) -> None:
        """Télécharge, vérifie et prépare la version, hors de l'interface,
        avec une barre et un bouton [Annuler]."""
        from ..core import updates

        tasks.run_task(
            self, updates.prepare, release, asset, kind,
            title=tr("Téléchargement de %s %s") % (APP_NAME, release.version),
            modal=True,
            on_result=self._guarded(self._offer_install),
            on_error=self._guarded(
                lambda message: self._update_failed(release, message)))

    @staticmethod
    def _guarded(fn):
        """Un rappel de téléchargement : la fenêtre a pu se fermer entre-
        temps (son objet Qt n'est plus)."""
        def rappel(*args):
            try:
                fn(*args)
            except RuntimeError as exc:
                log.debug("fenêtre fermée pendant la mise à jour : %s", exc)
        return rappel

    def _offer_install(self, pending) -> None:
        """La version est prête : l'installer maintenant (la fenêtre se
        ferme), ou à la fermeture."""
        self.pending_update = pending
        self.statusBar().showMessage(
            tr("%s %s s'installera à la fermeture.")
            % (APP_NAME, pending.version))
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(tr("Nouvelle version"))
        box.setText(tr("%s %s est téléchargée et vérifiée. Elle s'installe "
                       "quand %s se ferme, puis %s se rouvre.")
                    % (APP_NAME, pending.version, APP_NAME, APP_NAME))
        if pending.kind == "windows":
            box.setInformativeText(tr("Windows demandera l'autorisation "
                                      "d'installer."))
        maintenant = box.addButton(tr("Installer maintenant"),
                                   QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr("À la fermeture"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(maintenant)
        box.exec()
        if box.clickedButton() is maintenant:
            self.close()

    def _update_failed(self, release, message: str) -> None:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(tr("Nouvelle version"))
        box.setText(tr("Le téléchargement de %s %s n'a pas abouti : %s. Rien "
                       "n'a été installé.")
                    % (APP_NAME, release.version, message))
        page = box.addButton(tr("Ouvrir la page"),
                             QMessageBox.ButtonRole.AcceptRole)
        box.addButton(tr("Fermer"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is page:
            self._open_url(release.url)

    def _show_about(self) -> None:
        QMessageBox.about(
            self, tr("À propos de %s") % APP_NAME,
            f"<h3>{APP_NAME} {__version__}</h3>"
            "<p>%s</p><p>%s</p><p style='color:#7A828F'>%s<br>%s</p>" % (
                tr("Accompagne l'utilisation d'un Synthstrom Deluge : "
                   "gestion de la carte SD, génération de presets et de "
                   "kits, outils de composition."),
                tr("Le manuel s'ouvre par la touche F1, au chapitre de la "
                   "page affichée."),
                tr("Identité visuelle reprise du Guide du Deluge OLED."),
                tr("Aucune écriture sur la carte sans confirmation.")))

    # -- persistance et fermeture ------------------------------------------- #

    def _settings_store(self) -> QSettings:
        """Où l'état de la fenêtre est conservé.

        D'ordinaire le registre de l'utilisateur. Mais si la configuration a
        été déplacée (``NOCTILUCA_CONFIG``), l'état de la fenêtre
        suit : une installation portable emporte tout, et un script d'essai
        n'écrit plus dans le registre réel. J'y ai laissé une fois
        ``rail = narrow`` et ``page = Settings`` : l'utilisateur a démarré
        sur les réglages, navigation repliée en neuf icônes anonymes.

        La première fois sous le nouveau nom, l'état gardé sous l'ancien
        (« Deluge Companion ») est repris.
        """
        from ..config import (LEGACY_APP_NAME, LEGACY_APP_ORG,
                              config_impose)
        from .widgets.common import window_store

        store = window_store()
        if config_impose():
            return store
        if not store.allKeys():
            adopt_window_state(QSettings(LEGACY_APP_ORG, LEGACY_APP_NAME),
                               store)
        return store

    def _restore_state(self) -> None:
        """Restaure la géométrie et la dernière page consultée. (La
        colonne ne se replie plus : un ``window/rail`` laissé par une
        version d'avant n'est pas lu.)"""
        store = self._settings_store()
        try:
            geometry = store.value(_GEOMETRY_KEY)
            if geometry is not None:
                self.restoreGeometry(geometry)
            state = store.value(_STATE_KEY)
            if state is not None:
                self.restoreState(state)
        except Exception as exc:  # noqa: BLE001 - réglages illisibles
            log.debug("géométrie non restaurée : %s", exc)

        # Une mémoire abîmée ne donne rien : ``remembered`` ne garde que
        # des espaces et des pages connus.
        self._space_page = spaces.remembered(
            str(store.value(_SPACES_KEY, "") or ""))
        wanted = str(store.value(_PAGE_KEY, "Dashboard") or "Dashboard")
        self.go_to(wanted if wanted in self._classes else "Dashboard")

    def _save_state(self) -> None:
        store = self._settings_store()
        try:
            store.setValue(_GEOMETRY_KEY, self.saveGeometry())
            store.setValue(_STATE_KEY, self.saveState())
            store.setValue(_SPACES_KEY, spaces.remember(self._space_page))
            current = self._stack.currentWidget()
            for key, page in self._pages.items():
                if page is current:
                    store.setValue(_PAGE_KEY, key)
                    break
            store.sync()
        except Exception as exc:  # noqa: BLE001
            log.debug("géométrie non enregistrée : %s", exc)

    def closeEvent(self, event) -> None:  # noqa: N802 - API Qt
        """Arrête les travaux en cours avant de quitter.

        **Indispensable** : un ``QThread`` encore en train de tourner quand
        l'interpréteur se termine fait planter le processus. Si un travail est
        en cours, on demande confirmation avant de l'interrompre.
        """
        busy = tasks.active_count()
        if busy:
            texte = (plural(busy,
                            N_("%d traitement en cours.\n\nRedémarrer "
                               "maintenant l'interrompra. Continuer ?"),
                            N_("%d traitements en cours.\n\nRedémarrer "
                               "maintenant les interrompra. Continuer ?"))
                     if self.restart_requested else
                     plural(busy,
                            N_("%d traitement en cours.\n\nQuitter "
                               "maintenant l'interrompra. Continuer ?"),
                            N_("%d traitements en cours.\n\nQuitter "
                               "maintenant les interrompra. Continuer ?")))
            answer = QMessageBox.question(
                self, tr("Un traitement est en cours"), texte % busy,
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return

        self._ticker.stop()
        self._link_timer.stop()
        self._meter_timer.stop()
        # Le morceau de l'atelier, tel qu'on le laisse : il revient au
        # prochain lancement — après un changement de langue aussi.
        atelier_page = self._pages.get("Atelier")
        if atelier_page is not None and getattr(atelier_page, "_built",
                                                False):
            atelier_page.save_draft()
        if self._live_window is not None:
            self._live_window.close()
        if self._manual_window is not None:
            self._manual_window.close()
        self._save_state()
        stubborn = tasks.stop_all(4000)
        if stubborn:
            log.warning("%d fil(s) interrompu(s) de force", stubborn)
        # Les pistes du morceau entier, rangées dans le dossier temporaire :
        # l'atelier les rend, une fois ses fils arrêtés.
        if atelier_page is not None and getattr(atelier_page, "_built",
                                                False):
            try:
                atelier_page.release_audio()
            except Exception:  # noqa: BLE001
                log.exception("pistes du morceau non rendues")
        try:
            self.ctx.save_hub()
        except Exception:  # noqa: BLE001
            log.exception("branchements du hub non enregistrés")
        try:
            self.ctx.close()
        except Exception:  # noqa: BLE001
            log.exception("fermeture du contexte en échec")
        super().closeEvent(event)
