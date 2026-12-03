# -*- coding: utf-8 -*-
"""Les pièces de l'écran du studio accompagné.

Un seul écran, trois zones — *le morceau*, *le plan de travail*, *le guide* —
sous une barre du morceau et un ruban de six étapes (conception du 25
novembre 2026, §6.1 et §6.2). Ce module donne les pièces ; la page
(:mod:`delugeapp.ui.pages.atelier`) les assemble.

* :class:`Zone` — une surface aux coins arrondis : un petit pad, un titre en
  capitales, ses actions à droite. Des surfaces, pas des cadres ;
* :class:`StageRibbon` — les six étapes, des pads reliés par une trace ;
  chacune dit d'une ligne où elle en est ;
* :class:`SongBar` — lecture, arrêt, boucle ; le morceau sur un écran comme
  celui de la machine ; défaire, refaire ; le menu « Morceau » ;
* :class:`VerdictChip` — erreur probable, à écouter, voulu, réglage ;
* :class:`GuidePanel` — ce que le guide a lu, ses constats en cartes
  (:class:`FindingCard`), ce qu'il propose (:class:`AdviceCard`), et la
  suite ; aux étapes Mixer et Masteriser, la liste des points de l'étape
  (:class:`PointRow`) en tête.

La console du mixage a ses pièces à elle : :mod:`.console`.

Le panneau du guide ne fait rien au morceau : il **demande** (ses signaux),
et la page écoute, garde ou range. Tout bouton porte son explication dès sa
création ; ceux dont le libellé vient de la musique — « Jouer Si », « Basse
« pulsée » » — le disent par la propriété ``libelleLibre`` : le manuel ne
peut pas les citer un à un.
"""

from __future__ import annotations

import html
import logging
import math

from PyQt6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient,
                         QPainter, QPainterPath, QPen, QRadialGradient)
from PyQt6.QtWidgets import (QAbstractButton, QFrame, QHBoxLayout, QLabel,
                             QMenu, QPushButton, QScrollArea, QSizePolicy,
                             QStyle, QStyleOptionButton, QStylePainter,
                             QVBoxLayout, QWidget)

from ...core.guide import ERROR, LISTEN, MEANT, SETTING
from ...i18n import N_, plural, tr
from .. import art
from ..theme import (BORDER, BORDER_HI, BORDER_SOFT, FONT_UI, GOLD,
                     GOLD_HI, GREY_LIGHT, INK, OLED_DIM,
                     OLED_HI, PAD_AMBER, PAD_CYAN, PAD_GREEN, PAD_WHITE,
                     STAGE_COLORS, SURFACE, SURFACE_HI, SURFACE_LO, TEXT,
                     TEXT_DIM, TEXT_MUTED, TEXT_SOFT, VERDICT_COLORS, mix,
                     readable, text_on)
from .chrome import OledDisplay, PadButton, Readout, TransportPill
from .common import RangeeSouple

log = logging.getLogger(__name__)

__all__ = ["Zone", "StageButton", "StageRibbon", "PadButton",
           "SongBar", "VerdictChip", "FindingCard", "AdviceCard", "PointRow",
           "GuidePanel", "verdict_color", "verdict_label",
           "PROPOSAL", "FREE_LABEL"]

#: Le « verdict » d'une proposition du guide : ni faute ni choix, une suite.
PROPOSAL = "proposition"

#: Propriété d'un bouton dont le libellé vient de la musique (une note, un
#: accord, un style de jeu) : le manuel cite la commande, pas ce libellé.
FREE_LABEL = "libelleLibre"

_VERDICT_LABELS = {
    ERROR: N_("Erreur probable"),
    LISTEN: N_("À écouter"),
    MEANT: N_("Voulu"),
    SETTING: N_("Réglage"),
    PROPOSAL: N_("Proposition"),
}


def verdict_color(verdict: str) -> str:
    """La couleur d'un verdict ; l'or pour une proposition, et pour ce
    qu'on ne connaît pas."""
    return VERDICT_COLORS.get(str(verdict or ""), GOLD)


def verdict_label(verdict: str) -> str:
    """Le nom d'un verdict, dans la langue de l'interface."""
    nom = _VERDICT_LABELS.get(str(verdict or ""))
    if nom is None:
        return str(verdict or "").capitalize() or tr("Proposition")
    return tr(nom)


# --------------------------------------------------------------------------- #
# Tracé : polices, surfaces
# --------------------------------------------------------------------------- #

def _font(points: float, weight: int = 400, spacing: float = 0.0,
          caps: bool = False, family: str = FONT_UI) -> QFont:
    """Une police de tracé. Les widgets dessinés à la main posent la leur
    sur le peintre : la feuille de style ne les atteint pas."""
    font = QFont(family)
    font.setPointSizeF(points)
    font.setWeight(QFont.Weight(weight))
    if spacing:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    if caps:
        font.setCapitalization(QFont.Capitalization.AllUppercase)
    return font


def _alpha(color: str, alpha: float) -> QColor:
    teinte = QColor(color)
    teinte.setAlphaF(max(0.0, min(1.0, float(alpha))))
    return teinte


#: Une surface du studio : son fond, et le filet clair qui en souligne le
#: haut. Le tracé est celui de toutes les surfaces de l'application
#: (``art.paint_surface``) depuis que le panneau des pages en est une.
_paint_surface = art.paint_surface


def _chip_qss(color: str = TEXT_DIM) -> str:
    """La feuille d'une petite pastille de texte."""
    return ("QLabel { background-color: %s; color: %s; border: 1px solid %s;"
            " border-radius: 9px; padding: 1px 8px; font-size: 8pt; }"
            % (SURFACE_HI, color, BORDER_SOFT))


def _button_qss(kind: str = "plain") -> str:
    """La feuille d'un bouton du guide, avec tous ses états — la page pose
    sa propre feuille sur elle-même, qui l'emporterait sinon sur la moitié
    d'entre eux (voir la note en tête des feuilles du thème).

    ``plain`` : une touche sombre, dorée une fois cochée — la correction
    qu'on garderait ; ``gold`` : ce que le guide propose de garder ;
    ``link`` : une question, sans cadre."""
    corps = ("font-size: 8.5pt; font-weight: 600; padding: 4px 9px;"
             " border-radius: 8px; min-height: 16px;")
    if kind == "gold":
        return (
            "QPushButton { %s background-color: qlineargradient(x1:0, y1:0,"
            " x2:0, y2:1, stop:0 %s, stop:1 %s); color: %s;"
            " border: 1px solid %s; font-weight: 700; }"
            "QPushButton:hover { background-color: %s; border-color: %s; }"
            "QPushButton:pressed { background-color: %s; }"
            "QPushButton:disabled { background-color: %s; color: %s;"
            " border-color: %s; }"
            % (corps, GOLD_HI, GOLD, INK, GOLD_HI, GOLD_HI, PAD_WHITE, GOLD,
               SURFACE_HI, TEXT_MUTED, BORDER_SOFT))
    if kind == "link":
        return (
            "QPushButton { %s background: transparent; color: %s;"
            " border: 1px solid transparent; padding: 4px 4px; }"
            "QPushButton:hover { color: %s; text-decoration: underline; }"
            "QPushButton:pressed { color: %s; }"
            "QPushButton:checked { color: %s; }"
            "QPushButton:disabled { color: %s; }"
            % (corps, OLED_HI, PAD_WHITE, OLED_DIM, PAD_WHITE, TEXT_MUTED))
    return (
        "QPushButton { %s background-color: %s; color: %s;"
        " border: 1px solid %s; }"
        "QPushButton:hover { background-color: %s; border-color: %s;"
        " color: %s; }"
        "QPushButton:pressed { background-color: %s; }"
        "QPushButton:checked { background-color: qlineargradient(x1:0, y1:0,"
        " x2:0, y2:1, stop:0 %s, stop:1 %s); color: %s;"
        " border: 1px solid %s; font-weight: 700; }"
        "QPushButton:checked:hover { background-color: %s; }"
        "QPushButton:disabled { background-color: %s; color: %s;"
        " border-color: %s; }"
        % (corps, SURFACE_LO, TEXT_DIM, BORDER, SURFACE, BORDER_HI, TEXT,
           SURFACE_HI, GOLD_HI, GOLD, INK, GOLD_HI, GOLD_HI, SURFACE,
           TEXT_MUTED, BORDER_SOFT))


def _bold_excess(police: QFont, texte: str) -> float:
    """Ce que ``texte`` demande de plus en gras qu'à la graisse de
    ``police``, en points d'écran — rien si elle est déjà grasse."""
    if police.weight() >= QFont.Weight.Bold:
        return 0.0
    gras = QFont(police)
    gras.setWeight(QFont.Weight.Bold)
    return max(0.0, QFontMetricsF(gras).horizontalAdvance(texte)
               - QFontMetricsF(police).horizontalAdvance(texte))


class _FlowButton(QPushButton):
    """Un bouton qui ne déborde jamais de sa carte : un libellé trop long
    s'abrège à l'écran — :meth:`text` et l'infobulle le gardent entier.

    ``listen`` : il fait entendre quelque chose, et porte le triangle de
    lecture — tracé à l'encre du libellé, pour se lire aussi sur l'or d'un
    bouton choisi."""

    #: Ce qu'un libellé peut dépasser de sa place avant de s'abréger : un
    #: arrondi, pas plus — le style rogne ce qui en sort (vu : « 3aisser
    #: l'ensemble de 3,5 dE »).
    TOLERANCE = 1.0

    def __init__(self, label: str = "", listen: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(label, parent)
        self._ecoute = bool(listen)

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        """Un bouton qu'on peut cocher se taille sur son libellé en gras —
        coché, sa feuille l'écrit ainsi, et le gras demande 4 % de plus
        (mesuré : 146 px au lieu de 141) : taillé sur le maigre, il
        débordait de sa place dès qu'on le choisissait."""
        taille = super().sizeHint()
        if self.isCheckable():
            ecart = _bold_excess(self.font(), self.text())
            if ecart > 0:
                taille.setWidth(taille.width() + int(ecart) + 1)
        return taille

    def measure_font(self) -> QFont:
        """La police à laquelle le libellé se mesure : celle du bouton — en
        gras quand il est coché, comme sa feuille l'écrit alors."""
        police = QFont(self.font())
        if self.isChecked() and police.weight() < QFont.Weight.Bold:
            police.setWeight(QFont.Weight.Bold)
        return police

    def shown_text(self) -> str:
        """Le libellé tel qu'il s'écrit : entier s'il tient, abrégé sinon."""
        option = QStyleOptionButton()
        self.initStyleOption(option)
        place = self.style().subElementRect(
            QStyle.SubElement.SE_PushButtonContents, option, self).width()
        mesure = QFontMetricsF(self.measure_font())
        if mesure.horizontalAdvance(self.text()) <= place + self.TOLERANCE:
            return self.text()
        return mesure.elidedText(self.text(), Qt.TextElideMode.ElideRight,
                                 max(8.0, float(place)))

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            option = QStyleOptionButton()
            self.initStyleOption(option)
            option.text = self.shown_text()
            peintre = QStylePainter(self)
            peintre.drawControl(QStyle.ControlElement.CE_PushButton, option)
            if self._ecoute:
                peintre.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                encre = TEXT_MUTED if not self.isEnabled() else (
                    INK if self.isChecked() else GREY_LIGHT)
                milieu = self.height() / 2.0
                peintre.setPen(Qt.PenStyle.NoPen)
                peintre.setBrush(QColor(encre))
                triangle = QPainterPath(QPointF(10.0, milieu - 4.0))
                triangle.lineTo(QPointF(16.5, milieu))
                triangle.lineTo(QPointF(10.0, milieu + 4.0))
                triangle.closeSubpath()
                peintre.drawPath(triangle)
            peintre.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("bouton non tracé : %s", exc)
            super().paintEvent(event)


def _guide_button(label: str, tip: str, kind: str = "plain",
                  free: bool = False, listen: bool = False,
                  width: int = 0) -> QPushButton:
    """Un bouton d'une carte du guide, expliqué dès sa création."""
    bouton = _FlowButton(label, listen=listen)
    bouton.setCursor(Qt.CursorShape.PointingHandCursor)
    feuille = _button_qss(kind)
    if listen:
        # La place du triangle de lecture, à gauche du libellé.
        feuille += "QPushButton { padding-left: 22px; }"
    bouton.setStyleSheet(feuille)
    bouton.setToolTip(tip if not free else "%s — %s" % (label, tip))
    bouton.setProperty(FREE_LABEL, bool(free))
    if width:
        bouton.setMaximumWidth(int(width))
    return bouton


# --------------------------------------------------------------------------- #
# Une zone
# --------------------------------------------------------------------------- #

class _Notes(QWidget):
    """Les pastilles d'une zone, à côté de son titre.

    Elles prennent la place qui reste et s'effacent une à une — la dernière
    d'abord — quand elle manque : elles **ne pèsent pas** sur la largeur que
    la zone exige. À 980 px, « 72 mesures, 2 min 53 s » poussait la zone du
    morceau hors de la page.
    """

    ESPACE = 6

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._labels: list[QLabel] = []
        self.setSizePolicy(QSizePolicy.Policy.Preferred,
                           QSizePolicy.Policy.Fixed)

    def texts(self) -> list[str]:
        return [label.text() for label in self._labels]

    def shown(self) -> list[str]:
        return [label.text() for label in self._labels
                if not label.isHidden()]

    def width_of(self, index: int) -> int:
        return self._labels[index].sizeHint().width()

    def set_texts(self, texts) -> None:
        for ancienne in self._labels:
            ancienne.setParent(None)
            ancienne.deleteLater()
        self._labels = []
        for texte in texts or ():
            pastille = QLabel(str(texte), self)
            pastille.setStyleSheet(_chip_qss())
            self._labels.append(pastille)
        self.updateGeometry()
        self._place()

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        tailles = [label.sizeHint() for label in self._labels]
        large = sum(t.width() for t in tailles) \
            + self.ESPACE * max(0, len(tailles) - 1)
        return QSize(large, max([t.height() for t in tailles] or [0]))

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(0, self.sizeHint().height())

    def resizeEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().resizeEvent(event)
        self._place()

    def _place(self) -> None:
        x = 0
        tient = True
        for label in self._labels:
            taille = label.sizeHint()
            tient = tient and x + taille.width() <= self.width()
            if tient:
                label.setGeometry(x, max(0, (self.height() - taille.height())
                                         // 2), taille.width(),
                                  taille.height())
                x += taille.width() + self.ESPACE
            label.setVisible(tient)


class Zone(QFrame):
    """Une zone de l'écran : *le morceau*, *le plan de travail*.

    Une surface, pas un cadre : un fond d'un ton au-dessus de la fenêtre,
    des coins arrondis, un filet clair en haut. En tête, un petit pad à la
    couleur de la zone, son titre en capitales, quelques mots en pastilles
    (:meth:`set_notes`), puis ce que l'appelant y pose — à la suite du titre
    (:meth:`lead`) ou à droite (:meth:`header`). Le contenu va dans
    :meth:`body`.
    """

    def __init__(self, title: str = "", color: str = GOLD,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Zone")
        self._color = color

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 9, 14, 12)
        outer.setSpacing(8)

        self._head = QHBoxLayout()
        # La marge de gauche est la place du pad.
        self._head.setContentsMargins(18, 0, 0, 0)
        self._head.setSpacing(8)
        self._title = QLabel(title, self)
        self._title.setProperty("role", "section")
        self._title.setStyleSheet("color: %s;" % TEXT)
        self._head.addWidget(self._title)
        self._notes = _Notes(self)
        self._head.addWidget(self._notes)
        self._lead = QHBoxLayout()
        self._lead.setContentsMargins(4, 0, 0, 0)
        self._lead.setSpacing(6)
        self._head.addLayout(self._lead)
        self._head.addStretch(1)
        self._actions = QHBoxLayout()
        self._actions.setContentsMargins(0, 0, 0, 0)
        self._actions.setSpacing(6)
        self._head.addLayout(self._actions)
        outer.addLayout(self._head)

        self._body = QVBoxLayout()
        self._body.setContentsMargins(0, 0, 0, 0)
        self._body.setSpacing(8)
        outer.addLayout(self._body, 1)

    # -- contenu ------------------------------------------------------------ #

    def body(self) -> QVBoxLayout:
        """La disposition où placer le contenu de la zone."""
        return self._body

    def header(self) -> QHBoxLayout:
        """La disposition des actions de l'en-tête, à droite."""
        return self._actions

    def lead(self) -> QHBoxLayout:
        """Ce qui suit le titre, à gauche : des volets, un choix."""
        return self._lead

    def title(self) -> str:
        return self._title.text()

    def set_title(self, title: str) -> None:
        self._title.setText(str(title or ""))
        self.update()

    def color(self) -> str:
        return self._color

    def set_color(self, color: str) -> None:
        if color and color != self._color:
            self._color = color
            self.update()

    def notes(self) -> list[str]:
        """Les mots posés à côté du titre (« boucle de 2 mesures »)."""
        return self._notes.texts()

    def visible_notes(self) -> list[str]:
        """Ceux qui tiennent dans la largeur de la zone."""
        return self._notes.shown()

    def note_width(self, index: int) -> int:
        """La largeur que demande la pastille ``index``."""
        return self._notes.width_of(index)

    def set_notes(self, notes) -> None:
        self._notes.set_texts(notes)

    # -- tracé -------------------------------------------------------------- #

    def pad_rect(self) -> QRectF:
        """Le petit pad allumé, à gauche du titre."""
        milieu = self._title.geometry().center().y() + 1.0
        marge = self.layout().contentsMargins().left()
        return QRectF(marge + 1.0, milieu - 4.5, 9.0, 9.0)

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            _paint_surface(p, QRectF(self.rect()), SURFACE)
            art.paint_pad(p, self.pad_rect(), self._color, glow=0.40,
                          radius=2.5)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("zone non tracée : %s", exc)


# --------------------------------------------------------------------------- #
# Les étapes
# --------------------------------------------------------------------------- #

class StageButton(QPushButton):
    """Une étape du morceau : un pad numéroté, son nom en capitales, et
    dessous, d'une ligne, où elle en est.

    Affichée, son pad s'allume et un cartouche de sa couleur l'entoure ;
    faite, son pad garde une lueur et porte une coche ; à venir, il est
    éteint. Reste un ``QPushButton`` cochable, que la page et les tests
    cliquent comme un autre.
    """

    HAUTEUR = 46
    PAD = 26.0

    def __init__(self, number: int, title: str, color: str,
                 parent: QWidget | None = None) -> None:
        super().__init__(title, parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred,
                           QSizePolicy.Policy.Fixed)
        self.setFixedHeight(self.HAUTEUR)
        self._numero = int(number)
        self._couleur = color
        self._etat = ""
        self._aide = ""
        self._fait = False
        self._survol = False
        self._police = _font(7.8, 800, 1.4, caps=True)
        self._chiffre = _font(8.5, 800)
        self._petite = _font(7.4, 500)
        self._dire()

    def color(self) -> str:
        return self._couleur

    def status(self) -> str:
        """Où en est l'étape, d'une ligne."""
        return self._etat

    def is_done(self) -> bool:
        return self._fait

    def set_status(self, text: str, done: bool = False) -> None:
        text, done = str(text or ""), bool(done)
        if (text, done) != (self._etat, self._fait):
            self._etat, self._fait = text, done
            self._dire()
            self.updateGeometry()
            self.update()

    def hint(self) -> str:
        """Ce qu'on fait à cette étape, en une phrase."""
        return self._aide

    def set_hint(self, text: str) -> None:
        self._aide = str(text or "")
        self._dire()

    def _dire(self) -> None:
        """L'infobulle : le nom de l'étape, ce qu'on y fait, où elle en est."""
        lignes = ["%s — %s" % (self.text(), self._aide)
                  if self._aide else self.text()]
        if self._etat:
            lignes.append("%s — %s" % (self.text(), self._etat)
                          if not self._aide else self._etat)
        self.setToolTip("\n".join(lignes))

    def pad_rect(self) -> QRectF:
        return QRectF(8.0, (self.height() - self.PAD) / 2.0, self.PAD,
                      self.PAD)

    def _largeur_du_nom(self) -> float:
        return QFontMetricsF(self._police).horizontalAdvance(
            self.text().upper())

    def name_hint(self) -> int:
        """La largeur qui montre le nom de l'étape en entier, sans son
        état."""
        return int(math.ceil(8 + self.PAD + 9 + self._largeur_du_nom() + 8))

    #: En deçà, une étape serrée ne garde que son pad — sauf si son nom,
    #: court, demande moins encore.
    LARGEUR_DU_NOM = 78

    def shows_name(self) -> bool:
        """L'étape montre-t-elle son nom à côté de son pad ? Oui dès qu'il
        tient. Le seul seuil de 78 px effaçait un nom court qui tenait dans
        moins : « MIX », sur le ruban sans états de l'accueil."""
        return self.width() >= min(self.LARGEUR_DU_NOM, self.name_hint())

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        etat = min(150.0, QFontMetricsF(self._petite).horizontalAdvance(
            self._etat))
        return QSize(max(self.name_hint(),
                         int(8 + self.PAD + 9 + etat + 12)), self.HAUTEUR)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(44, self.HAUTEUR)

    def enterEvent(self, event) -> None:  # noqa: N802 - API Qt
        self._survol = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - API Qt
        self._survol = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            actif = self.isChecked()
            pad = self.pad_rect()
            veilleuse = mix(SURFACE_LO, self._couleur, 0.55)
            if actif:
                bande = QRectF(self.rect()).adjusted(1, 3, -1, -3)
                p.setPen(QPen(QColor(mix(self._couleur, SURFACE_LO, 0.30)),
                              1.2))
                p.setBrush(_alpha(self._couleur, 0.12))
                p.drawRoundedRect(bande, 11, 11)
                art.paint_glow(p, pad, self._couleur, 0.30, 0.22)
                art.paint_pad(p, pad, self._couleur, glow=0.0, radius=7)
                encre = text_on(self._couleur)
            elif self._fait:
                art.paint_pad(p, pad, veilleuse, glow=0.0, radius=7)
                encre = text_on(veilleuse)
            else:
                art.paint_off_pad(p, pad, diode=False, radius=7)
                p.setPen(QPen(_alpha(self._couleur,
                                     0.75 if self._survol else 0.40), 1.2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(pad.adjusted(0.6, 0.6, -0.6, -0.6),
                                  6.5, 6.5)
                encre = readable(self._couleur, SURFACE_LO)
            if self._fait and not actif:
                # Une coche : l'étape est faite.
                stylo = QPen(QColor(encre), 2.0)
                stylo.setCapStyle(Qt.PenCapStyle.RoundCap)
                stylo.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                p.setPen(stylo)
                c = pad.center()
                p.drawPolyline(QPointF(c.x() - 5, c.y() + 0.5),
                               QPointF(c.x() - 1.5, c.y() + 4),
                               QPointF(c.x() + 5.5, c.y() - 4))
            else:
                p.setFont(self._chiffre)
                p.setPen(QColor(encre))
                p.drawText(pad, int(Qt.AlignmentFlag.AlignCenter),
                           str(self._numero))
            if self.shows_name():
                zone = QRectF(pad.right() + 9, 0,
                              self.width() - pad.right() - 15, self.height())
                deux = bool(self._etat)
                p.setFont(self._police)
                p.setPen(QColor(PAD_WHITE if (actif or self._survol)
                                else TEXT_SOFT if not self._fait
                                else TEXT_DIM))
                titre = QFontMetricsF(self._police).elidedText(
                    self.text().upper(), Qt.TextElideMode.ElideRight,
                    zone.width())
                haut = QRectF(zone.left(), 7 if deux else 0, zone.width(),
                              16 if deux else zone.height())
                p.drawText(haut, int(Qt.AlignmentFlag.AlignVCenter
                                     | Qt.AlignmentFlag.AlignLeft), titre)
                if deux:
                    p.setFont(self._petite)
                    p.setPen(QColor(readable(self._couleur, SURFACE_LO)
                                    if actif else TEXT_SOFT))
                    etat = QFontMetricsF(self._petite).elidedText(
                        self._etat, Qt.TextElideMode.ElideRight, zone.width())
                    p.drawText(QRectF(zone.left(), 23, zone.width(), 15),
                               int(Qt.AlignmentFlag.AlignVCenter
                                   | Qt.AlignmentFlag.AlignLeft), etat)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("étape non tracée : %s", exc)


class StageRibbon(QWidget):
    """Les six étapes du morceau, de gauche à droite, reliées par une trace
    dorée — celles du treillis du guide.

    Un clic sur une étape **demande** (:attr:`stageClicked`) ; c'est la page
    qui dit laquelle est affichée (:meth:`set_current`) et où en est
    chacune (:meth:`set_status`). Toutes s'ouvrent, dans le désordre si l'on
    veut.
    """

    stageClicked = pyqtSignal(int)

    #: Marges du ruban, et la place gardée à la trace entre deux étapes.
    MARGE = 4
    MARGE_HAUTE = 2
    ECART = 12

    def __init__(self, titles, colors=STAGE_COLORS,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Fixed)
        self.buttons: list[StageButton] = []
        for index, titre in enumerate(titles):
            bouton = StageButton(index + 1, titre,
                                 colors[index % len(colors)], self)
            bouton.clicked.connect(
                lambda _c=False, i=index: self._clicked(i))
            self.buttons.append(bouton)
        self._courante = 0
        self.set_current(0)
        self._arrange()

    # -- la place de chaque étape ------------------------------------------- #

    @staticmethod
    def share(width: float, names: list, wanted: list) -> list[int]:
        """Les largeurs des étapes dans ``width`` px. Chacune demande
        ``wanted`` (son nom et son état) ; quand la place manque, les états
        se partagent ce qui reste une fois les noms servis (``names``) ; et
        quand elle manque même aux noms, tous cèdent en proportion."""
        noms, voulu = float(sum(names)), float(sum(wanted))
        if width >= voulu:
            return [int(w) for w in wanted]
        if width >= noms:
            part = (width - noms) / (voulu - noms) if voulu > noms else 0.0
            return [int(n + (w - n) * part) for n, w in zip(names, wanted)]
        return [int(n * width / noms) for n in names] if noms else []

    def _arrange(self) -> None:
        """Pose les étapes de gauche à droite ; ce qui reste va aux traces
        qui les relient."""
        if not self.buttons:
            return
        ecarts = len(self.buttons) - 1
        libre = self.width() - 2 * self.MARGE - ecarts * self.ECART
        noms = [b.name_hint() for b in self.buttons]
        voulus = [max(n, b.sizeHint().width())
                  for n, b in zip(noms, self.buttons)]
        largeurs = self.share(max(0, libre), noms, voulus)
        reste = max(0, libre - sum(largeurs))
        ecart = self.ECART + (reste / ecarts if ecarts else 0.0)
        x = float(self.MARGE)
        for bouton, largeur in zip(self.buttons, largeurs):
            bouton.setGeometry(int(round(x)), self.MARGE_HAUTE, largeur,
                               StageButton.HAUTEUR)
            x += largeur + ecart
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        ecarts = max(0, len(self.buttons) - 1)
        return QSize(2 * self.MARGE + ecarts * 14
                     + sum(b.sizeHint().width() for b in self.buttons),
                     StageButton.HAUTEUR + 2 * self.MARGE_HAUTE)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        ecarts = max(0, len(self.buttons) - 1)
        return QSize(2 * self.MARGE + ecarts * self.ECART
                     + 44 * len(self.buttons),
                     StageButton.HAUTEUR + 2 * self.MARGE_HAUTE)

    def resizeEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().resizeEvent(event)
        self._arrange()

    def _clicked(self, index: int) -> None:
        # Le clic a coché le bouton de lui-même : on rend l'état que la page
        # a dit, puis on lui demande. Elle peut avoir à refuser.
        self.set_current(self._courante)
        self.stageClicked.emit(int(index))

    def current(self) -> int:
        return self._courante

    def set_current(self, index: int) -> None:
        self._courante = int(index)
        for rang, bouton in enumerate(self.buttons):
            bouton.setChecked(rang == self._courante)
        self.update()

    def set_status(self, index: int, text: str, done: bool = False) -> None:
        """Où en est l'étape ``index`` : une ligne, et si elle est faite."""
        if 0 <= int(index) < len(self.buttons):
            self.buttons[int(index)].set_status(text, done)
            # Un état plus long ou plus court déplace ses voisines.
            self._arrange()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        """Les traces entre les pads : dorées jusqu'à l'étape affichée et
        après une étape faite, sourdes au-delà."""
        try:
            if len(self.buttons) < 2:
                return
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            for rang, (gauche, droite) in enumerate(
                    zip(self.buttons, self.buttons[1:])):
                y = gauche.geometry().center().y() + 0.5
                x1 = gauche.geometry().right() + 4.0
                x2 = droite.geometry().left() - 3.0
                if x2 - x1 < 4:
                    continue
                franchie = gauche.is_done() or rang < self._courante
                teinte = _alpha(GOLD, 0.80) if franchie \
                    else QColor(BORDER_HI)
                p.setPen(QPen(teinte, 1.4))
                p.drawLine(QPointF(x1, y), QPointF(x2, y))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(teinte)
                for x in (x1, x2):
                    p.drawEllipse(QPointF(x, y), 2.2, 2.2)
            p.end()
        except Exception as exc:     # noqa: BLE001
            log.debug("traces des étapes non tracées : %s", exc)


# --------------------------------------------------------------------------- #
# La barre du morceau
# --------------------------------------------------------------------------- #
# (Ses touches, son écran et ses afficheurs sont des pièces de façade :
# ``chrome.py``.)

class SongBar(QFrame):
    """La barre du morceau : écouter, arrêter, la boucle ; le morceau sur
    son écran ; le tempo, le ton, la position ; défaire, refaire ; le menu
    « Morceau ».

    C'est **le lecteur du studio**. Dans la fenêtre de l'application, elle
    monte dans la barre du haut (:meth:`set_docked`), à la place du lecteur
    commun, tant que l'atelier est affiché ; construite seule, la page la
    garde en tête. Elle répond aux demandes de la barre du haut comme le
    lecteur commun (``chrome.TopDeck``) : :meth:`set_tier`,
    :meth:`min_width`, :meth:`set_screen_width`, :meth:`flash`.

    La barre ne sait rien du morceau : la page branche ses touches
    (``play_button``, ``stop_button``, ``loop_button``, ``undo_button``,
    ``redo_button``), remplit le menu (:meth:`menu`) et dit quoi afficher
    (:meth:`set_song`, :meth:`set_heard_key`, :meth:`set_position`).
    """

    #: Largeurs de l'écran, logée dans la barre du haut ; et sa largeur au
    #: plus quand la barre est dans la page.
    SCREEN_MIN = 170
    SCREEN_MAX = 380
    SCREEN_LOOSE = 560

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SongBar")
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Fixed)
        self._docked = False
        #: Le palier de la barre du haut : les afficheurs ne paraissent
        #: qu'au palier 0, et logée. Dans la page, l'écran dit tout.
        self._tier = 0
        self._song: tuple[str, str, str, str] | None = None
        self._heard = ""
        rangee = QHBoxLayout(self)
        rangee.setContentsMargins(10, 6, 10, 6)
        rangee.setSpacing(8)

        self.pill = TransportPill(loop=True, parent=self)
        self.play_button = self.pill.play_button
        self.stop_button = self.pill.stop_button
        self.loop_button = self.pill.loop_button
        self.undo_button = PadButton("undo", parent=self)
        self.redo_button = PadButton("redo", parent=self)
        gestes = (
            (self.play_button, N_("Écouter"),
             N_("Lance l'écoute  (Espace)")),
            (self.stop_button, N_("Arrêter"),
             N_("Arrêter : coupe l'écoute en cours  (Espace)")),
            (self.loop_button, N_("En boucle"),
             N_("En boucle : l'écoute repart à son début, en mesure, "
                "jusqu'à « Arrêter ». Éteint, elle joue une fois")),
            (self.undo_button, N_("Défaire"),
             N_("Défait le dernier geste  (Ctrl+Z)")),
            (self.redo_button, N_("Refaire"),
             N_("Refait le geste défait  (Ctrl+Y)")),
        )
        for bouton, nom, aide in gestes:
            bouton.setAccessibleName(tr(nom))
            bouton.setToolTip(tr(aide))

        # L'écran du morceau : celui de la barre du haut, qu'on ne clique
        # pas ici.
        self.display = OledDisplay(self, clickable=False)
        self.display.setToolTip(
            tr("Le morceau en cours : d'où il vient et ce qu'il est — et, "
               "un instant, chaque message de l'application"))
        #: Les trois afficheurs : le tempo, le ton — entendu par le guide
        #: quand il a lu le morceau —, la position de ce qui joue.
        self.readouts: dict[str, Readout] = {
            "tempo": Readout(tr("BPM"), self),
            "key": Readout(tr("Tonalité"), self),
            "position": Readout(tr("Position"), self, room="88 . 4 . 4"),
        }
        self.readouts["tempo"].setToolTip(tr("Le tempo du morceau"))
        self.readouts["position"].setToolTip(
            tr("Où en est l'écoute : mesure, temps, double croche"))
        self.menu_button = QPushButton(tr("Morceau"), self)
        self.menu_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.menu_button.setToolTip(tr(
            "Ouvrir un morceau du Deluge, reprendre un brouillon"))
        self._menu = QMenu(self.menu_button)
        self.menu_button.setMenu(self._menu)

        rangee.addWidget(self.pill)
        rangee.addWidget(self.display)
        for afficheur in self.readouts.values():
            rangee.addWidget(afficheur)
        rangee.addStretch(1)
        rangee.addWidget(self.undo_button)
        rangee.addWidget(self.redo_button)
        rangee.addWidget(self.menu_button)
        self._show_key()
        self._arrange()

    def menu(self) -> QMenu:
        """Le menu « Morceau », que la page remplit."""
        return self._menu

    # -- ce qu'elle affiche -------------------------------------------------- #

    def set_song(self, origin: str, tempo: str, key: str,
                 length: str = "") -> None:
        """Le morceau : d'où il vient (« SONG047 · du Deluge »), son tempo
        (« 72 »), son ton (« la mineur ») et sa durée (« 72 mesures, 2 min
        53 s » — rien tant qu'il n'a pas de section)."""
        self._song = (str(origin or ""), str(tempo or ""), str(key or ""),
                      str(length or ""))
        self.readouts["tempo"].set_value(self._song[1])
        self._show_key()
        self._show_song()

    def set_summary(self, origin: str, summary: str) -> None:
        """Sans morceau : deux lignes telles quelles (« Atelier », « pas
        encore de morceau »), et des afficheurs vides."""
        self._song = None
        self._heard = ""
        self.display.set_display(origin, summary)
        for afficheur in self.readouts.values():
            afficheur.set_value("")
        self._show_key()

    def summary(self) -> tuple[str, str]:
        """Ce que l'écran montre, hors message : ses deux lignes."""
        return self.display.display()[:2]

    def set_heard_key(self, key: str) -> None:
        """Le ton que le guide a entendu en lisant le morceau ; rien : il
        ne l'a pas lu, l'afficheur dit le ton réglé."""
        self._heard = str(key or "")
        self._show_key()

    def set_position(self, text: str) -> None:
        """Où en est l'écoute (« 3 . 2 . 1 ») ; rien : à l'arrêt."""
        self.readouts["position"].set_value(text)

    def flash(self, message: str, ms: int | None = None) -> None:
        """Un message de l'application passe sur l'écran, quelques
        secondes."""
        self.display.flash(message, ms)

    def _show_key(self) -> None:
        afficheur = self.readouts["key"]
        regle = self._song[2] if self._song is not None else ""
        if self._heard:
            afficheur.set_label(tr("Entendu"))
            afficheur.set_value(self._heard)
            afficheur.setToolTip(
                tr("La tonalité que le guide entend dans le morceau")
                if self._heard == regle or not regle else
                tr("La tonalité que le guide entend dans le morceau — "
                   "celle qui est réglée est %s") % regle)
        else:
            afficheur.set_label(tr("Tonalité"))
            afficheur.set_value(regle)
            afficheur.setToolTip(tr("La tonalité réglée du morceau"))

    def _show_song(self) -> None:
        """Les deux lignes de l'écran : quand les afficheurs sont là, la
        seconde ne redit ni le tempo ni le ton."""
        if self._song is None:
            return
        origine, tempo, ton, duree = self._song
        if self._readouts_shown() and duree:
            self.display.set_display(origine, duree)
            return
        # Le tempo, le ton, la durée ; quand l'écran est trop étroit, la
        # durée tombe d'abord, puis le ton.
        morceaux = [morceau for morceau in ("%s BPM" % tempo if tempo else "",
                                            ton, duree) if morceau]
        self.display.set_display(
            origine, " · ".join(morceaux),
            shorter=[" · ".join(morceaux[:rang])
                     for rang in range(len(morceaux) - 1, 0, -1)])

    # -- sa tenue -------------------------------------------------------------- #

    def is_docked(self) -> bool:
        return self._docked

    def set_docked(self, docked: bool) -> None:
        """Logée dans la barre du haut : plus de fond ni de marges — elle
        est une pièce de la barre. Rendue à la page, elle les retrouve."""
        self._docked = bool(docked)
        marges = (0, 0, 0, 0) if self._docked else (10, 6, 10, 6)
        self.layout().setContentsMargins(*marges)
        self.setSizePolicy(QSizePolicy.Policy.Fixed if self._docked
                           else QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Fixed)
        self._arrange()
        self.update()

    def tier(self) -> int:
        return self._tier

    def set_tier(self, tier: int) -> None:
        """Le palier de la barre du haut : au palier 0 les trois afficheurs
        paraissent ; dès le palier 1 ils s'effacent, et l'écran redit le
        tempo et le ton. Dans la page, le palier est sans effet."""
        self._tier = max(0, int(tier))
        self._arrange()

    def _readouts_shown(self) -> bool:
        return self._docked and self._tier == 0

    def _arrange(self) -> None:
        montres = self._readouts_shown()
        for afficheur in self.readouts.values():
            afficheur.setVisible(montres)
        self._show_song()
        self._fit_screen()

    def min_width(self) -> int:
        """Ce que la barre demande au palier en cours, son écran au plus
        étroit."""
        rangee = self.layout()
        marges = rangee.contentsMargins()
        total = marges.left() + marges.right() + self.SCREEN_MIN
        pieces = 1
        for index in range(rangee.count()):
            piece = rangee.itemAt(index)
            widget = piece.widget()
            if widget is None or widget is self.display \
                    or widget.isHidden():
                continue
            # Ce que la disposition lui garde au moins, pas ce qu'il
            # annonce.
            total += piece.minimumSize().width()
            pieces += 1
        return total + rangee.spacing() * (pieces - 1)

    def set_screen_width(self, width: int) -> None:
        """Donne à l'écran la place qui reste, dans ses limites."""
        self.display.set_preferred_width(
            max(self.SCREEN_MIN, min(self.SCREEN_MAX, int(width))))

    def _fit_screen(self) -> None:
        """Dans la page, l'écran prend la largeur que la barre lui laisse —
        logée, c'est la barre du haut qui la lui donne."""
        if self._docked:
            return
        libre = self.width() - (self.min_width() - self.SCREEN_MIN)
        self.display.set_preferred_width(
            max(150, min(self.SCREEN_LOOSE, libre)))

    def resizeEvent(self, event) -> None:  # noqa: N802 - API Qt
        super().resizeEvent(event)
        try:
            self._fit_screen()
        except Exception as exc:     # noqa: BLE001 - un ajustement, rien de plus
            log.debug("écran du morceau non ajusté : %s", exc)

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        if self._docked:
            return
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            _paint_surface(p, QRectF(self.rect()), SURFACE_LO)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("barre du morceau non tracée : %s", exc)


# --------------------------------------------------------------------------- #
# Le verdict
# --------------------------------------------------------------------------- #

class VerdictChip(QWidget):
    """Le verdict d'un constat, en pastille : un point et un mot en
    capitales, à la couleur du verdict."""

    HAUTEUR = 20

    def __init__(self, verdict: str = LISTEN,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._verdict = str(verdict or "")
        self._police = _font(6.9, 800, 1.6, caps=True)
        self.setFixedHeight(self.HAUTEUR)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def verdict(self) -> str:
        return self._verdict

    def set_verdict(self, verdict: str) -> None:
        self._verdict = str(verdict or "")
        self.updateGeometry()
        self.update()

    def text(self) -> str:
        return verdict_label(self._verdict)

    def color(self) -> str:
        return verdict_color(self._verdict)

    def dot_center(self) -> QPointF:
        return QPointF(11.0, self.HAUTEUR / 2.0)

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        largeur = QFontMetricsF(self._police).horizontalAdvance(
            self.text().upper())
        return QSize(int(largeur) + 30, self.HAUTEUR)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return self.sizeHint()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            couleur = self.color()
            cadre = QRectF(self.rect()).adjusted(0.7, 0.7, -0.7, -0.7)
            p.setPen(QPen(_alpha(couleur, 0.90), 1.2))
            p.setBrush(_alpha(couleur, 0.10))
            p.drawRoundedRect(cadre, cadre.height() / 2.0,
                              cadre.height() / 2.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(couleur))
            p.drawEllipse(self.dot_center(), 3.2, 3.2)
            p.setFont(self._police)
            p.setPen(QColor(readable(couleur, SURFACE_HI)))
            p.drawText(QRectF(20, 0, self.width() - 26, self.height()),
                       int(Qt.AlignmentFlag.AlignVCenter
                           | Qt.AlignmentFlag.AlignLeft), self.text().upper())
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("verdict non tracé : %s", exc)


# --------------------------------------------------------------------------- #
# Les cartes du guide
# --------------------------------------------------------------------------- #

#: Largeur du panneau du guide, et de ce qu'une carte offre à son contenu :
#: le panneau, moins ses marges, la barre de défilement et celles de la
#: carte.
GUIDE_WIDTH = 320
CARD_INNER = 256


def _text_label(text: str, style: str) -> QLabel:
    """Un texte d'une carte : sur plusieurs lignes, pris tel quel."""
    label = QLabel(str(text or ""))
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setStyleSheet(style)
    return label


class _Card(QFrame):
    """Une carte du guide : une surface relevée, cerclée de sa couleur ; un
    clic hors de ses boutons la choisit (:attr:`clicked`)."""

    clicked = pyqtSignal()

    def __init__(self, ident: str, color: str, strong: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ident = str(ident)
        self._color = color
        #: Un constat qui presse — erreur probable, à écouter — a le bord
        #: franc ; les autres l'ont en veilleuse.
        self._strong = bool(strong)
        self._selected = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred,
                           QSizePolicy.Policy.Preferred)
        self._column = QVBoxLayout(self)
        self._column.setContentsMargins(12, 10, 12, 12)
        self._column.setSpacing(6)

    def color(self) -> str:
        return self._color

    def is_selected(self) -> bool:
        return self._selected

    def set_selected(self, selected: bool) -> None:
        if bool(selected) != self._selected:
            self._selected = bool(selected)
            self.update()

    def _row(self) -> tuple[QWidget, RangeeSouple]:
        """Une rangée de boutons qui passe à la ligne."""
        hote = QWidget(self)
        return hote, RangeeSouple(hote)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - API Qt
        if event.button() == Qt.MouseButton.LeftButton \
                and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            cadre = QRectF(self.rect()).adjusted(0.6, 0.6, -0.6, -0.6)
            chemin = QPainterPath()
            chemin.addRoundedRect(cadre, 12, 12)
            if self._selected or self._strong:
                fond = QLinearGradient(cadre.topLeft(), cadre.bottomLeft())
                fond.setColorAt(0.0, QColor(mix(
                    SURFACE_HI, self._color,
                    0.20 if self._selected else 0.10)))
                fond.setColorAt(0.55, QColor(SURFACE_HI))
                p.fillPath(chemin, fond)
            else:
                p.fillPath(chemin, QColor(SURFACE_HI))
            bord = _alpha(self._color, 0.95 if self._selected
                          else 0.85 if self._strong else 0.32)
            p.setPen(QPen(bord, 1.8 if self._selected else 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(chemin)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("carte du guide non tracée : %s", exc)


_TITLE_QSS = "font-size: 10.5pt; font-weight: 700; color: %s;" % TEXT
_TEXT_QSS = "font-size: 9pt; color: %s;" % TEXT_DIM
_SOFT_QSS = "font-size: 8.5pt; color: %s;" % TEXT_SOFT


class FindingCard(_Card):
    """Un constat du guide : son verdict, ce qu'il a entendu, de quoi
    comparer à l'oreille, son avis, et trois gestes — garder une correction,
    dire que c'est voulu, demander pourquoi.

    La correction qu'on garderait (:meth:`choice`) est celle que le guide
    conseille, puis la dernière qu'on a écoutée.
    """

    #: Écouter ``clé`` — ``""`` : tel quel.
    listenRequested = pyqtSignal(str)
    keepRequested = pyqtSignal(str)
    meantRequested = pyqtSignal()
    #: Le choix ou les raisons ont changé : le panneau s'en souvient.
    stateChanged = pyqtSignal()

    def __init__(self, finding, choice: str = "", reasons: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(finding.ident, verdict_color(finding.verdict),
                         strong=finding.verdict in (ERROR, LISTEN),
                         parent=parent)
        self.finding = finding
        fixes = list(finding.fixes or [])
        cles = [fix.key for fix in fixes]
        conseil = next((fix for fix in fixes if fix.opinion), None)
        self._choice = choice if choice in cles else (
            conseil.key if conseil is not None else (cles[0] if cles else ""))
        #: Rien ne s'entend d'un réglage : il se garde, il ne s'écoute pas.
        self._audible = bool(fixes) and finding.verdict != SETTING

        tete = QHBoxLayout()
        tete.setContentsMargins(0, 0, 0, 0)
        self.chip = VerdictChip(finding.verdict, self)
        tete.addWidget(self.chip)
        tete.addStretch(1)
        self._column.addLayout(tete)
        self.title_label = _text_label(finding.title, _TITLE_QSS)
        self._column.addWidget(self.title_label)
        self.text_label = _text_label(finding.text, _TEXT_QSS)
        self._column.addWidget(self.text_label)

        self.listen_buttons: dict[str, QPushButton] = {}
        if self._audible:
            hote, rangee = self._row()
            tel = _guide_button(
                tr("Tel quel"),
                tr("Joue le passage tel qu'il est, pour le comparer aux "
                   "corrections ; rien ne change"),
                listen=True, width=CARD_INNER)
            tel.clicked.connect(lambda _c=False: self._listen(""))
            rangee.addWidget(tel)
            self.listen_buttons[""] = tel
            for fix in fixes:
                bouton = _guide_button(
                    fix.label,
                    tr("joue le passage ainsi corrigé, sur une copie : le "
                       "morceau ne change pas"),
                    free=True, listen=True, width=CARD_INNER)
                bouton.setCheckable(True)
                bouton.clicked.connect(
                    lambda _c=False, k=fix.key: self._listen(k))
                rangee.addWidget(bouton)
                self.listen_buttons[fix.key] = bouton
            self._column.addWidget(hote)

        self.opinion_label = QLabel("", self)
        self.opinion_label.setWordWrap(True)
        self.opinion_label.setTextFormat(Qt.TextFormat.RichText)
        self.opinion_label.setStyleSheet(
            "font-size: 8.5pt; color: %s; border-left: 2px solid %s;"
            " padding-left: 8px;" % (TEXT_DIM, GOLD))
        if conseil is not None and conseil.why:
            self.opinion_label.setText("<b style='color:%s'>%s</b> %s" % (
                GOLD_HI, html.escape(tr("Mon avis :")),
                html.escape(conseil.why, quote=False)))
            self._column.addWidget(self.opinion_label)
        else:
            self.opinion_label.setVisible(False)

        hote, rangee = self._row()
        self.keep_button: QPushButton | None = None
        if fixes:
            self.keep_button = _guide_button(
                "", tr("applique cette correction au morceau ; [Défaire] la "
                       "rend  (rien n'est écrit sur la carte)"),
                kind="gold", free=True, width=CARD_INNER)
            self.keep_button.clicked.connect(
                lambda _c=False: self.keepRequested.emit(self._choice))
            rangee.addWidget(self.keep_button)
        if finding.verdict == MEANT:
            self.meant_button = _guide_button(
                tr("Compris"),
                tr("Range cette remarque : elle ne reviendra pas dans ce "
                   "morceau"))
        else:
            self.meant_button = _guide_button(
                tr("C'est voulu"),
                tr("Ce n'est pas une erreur, c'est votre choix : le guide "
                   "n'en parlera plus dans ce morceau, et s'en souviendra "
                   "pour les suivants"))
        self.meant_button.clicked.connect(
            lambda _c=False: self.meantRequested.emit())
        rangee.addWidget(self.meant_button)
        self.why_button = _guide_button(
            tr("Pourquoi ?"),
            tr("Montre ce qui a fait douter le guide, et ce qui plaide pour "
               "un choix de votre part"), kind="link")
        self.why_button.setCheckable(True)
        self.why_button.clicked.connect(
            lambda _c=False: self.set_reasons_shown(
                self.why_button.isChecked()))
        # Dans la rangée d'abord, montré ensuite : montré sans parent, il
        # s'ouvrirait en fenêtre le temps d'un éclair.
        rangee.addWidget(self.why_button)
        self.why_button.setVisible(bool(finding.reasons))
        self._column.addWidget(hote)

        self.reasons_label = _text_label(self._reasons_text(), _SOFT_QSS)
        self._column.addWidget(self.reasons_label)
        self.reasons_label.setVisible(False)
        self.set_reasons_shown(reasons and bool(finding.reasons),
                               quiet=True)
        self._show_choice()

    def _reasons_text(self) -> str:
        finding = self.finding
        lignes: list[str] = []
        if finding.doubts:
            lignes.append(tr("Ce qui fait douter :"))
            lignes += ["• " + raison for raison in finding.doubts]
        if finding.excuses:
            if lignes:
                lignes.append("")
            lignes.append(tr("Ce qui plaide pour un choix :"))
            lignes += ["• " + raison for raison in finding.excuses]
        return "\n".join(lignes)

    # -- le choix ----------------------------------------------------------- #

    def choice(self) -> str:
        """La clé de la correction qu'on garderait."""
        return self._choice

    def _label(self, key: str) -> str:
        return next((fix.label for fix in self.finding.fixes
                     if fix.key == key), "")

    def _show_choice(self) -> None:
        for cle, bouton in self.listen_buttons.items():
            if cle:
                bouton.setChecked(cle == self._choice)
        if self.keep_button is not None:
            libelle = self._label(self._choice)
            texte = tr("Garder « %s »") % libelle if self._audible \
                else libelle
            self.keep_button.setText(texte)
            self.keep_button.setToolTip("%s — %s" % (texte, tr(
                "applique cette correction au morceau ; [Défaire] la rend  "
                "(rien n'est écrit sur la carte)")))

    def _listen(self, key: str) -> None:
        if key and key != self._choice:
            self._choice = key
            self.stateChanged.emit()
        self._show_choice()
        self.listenRequested.emit(key)

    def reasons_shown(self) -> bool:
        return self.why_button.isChecked()

    def set_reasons_shown(self, shown: bool, quiet: bool = False) -> None:
        shown = bool(shown)
        self.why_button.setChecked(shown)
        self.reasons_label.setVisible(shown)
        if not quiet:
            self.stateChanged.emit()


class AdviceCard(_Card):
    """Une proposition du guide — une partie qui manque, des variations, une
    structure : jusqu'à trois versions à écouter sur une copie, et celle
    qu'on garde."""

    listenRequested = pyqtSignal(str)
    keepRequested = pyqtSignal(str)
    stateChanged = pyqtSignal()

    def __init__(self, advice, choice: str = "",
                 parent: QWidget | None = None) -> None:
        super().__init__(advice.ident, GOLD, parent=parent)
        self.advice = advice
        options = list(advice.options or [])
        cles = [option.key for option in options]
        conseil = next((o for o in options if o.opinion), None)
        self._choice = choice if choice in cles else (
            conseil.key if conseil is not None else (cles[0] if cles else ""))

        tete = QHBoxLayout()
        tete.setContentsMargins(0, 0, 0, 0)
        self.chip = VerdictChip(PROPOSAL, self)
        tete.addWidget(self.chip)
        tete.addStretch(1)
        self._column.addLayout(tete)
        self.title_label = _text_label(advice.title, _TITLE_QSS)
        self._column.addWidget(self.title_label)
        self.text_label = _text_label(advice.text, _TEXT_QSS)
        self._column.addWidget(self.text_label)

        self.listen_buttons: dict[str, QPushButton] = {}
        hote, rangee = self._row()
        for option in options:
            bouton = _guide_button(
                option.label,
                tr("joue cette proposition avec le morceau, sur une copie : "
                   "rien ne change"),
                free=True, listen=True, width=CARD_INNER)
            bouton.setCheckable(True)
            bouton.clicked.connect(
                lambda _c=False, k=option.key: self._listen(k))
            rangee.addWidget(bouton)
            self.listen_buttons[option.key] = bouton
        self._column.addWidget(hote)
        # Dans la carte d'abord, montrée ensuite : montrée sans parent, elle
        # s'ouvrirait en fenêtre le temps d'un éclair.
        self.why_label = _text_label(advice.why, _SOFT_QSS)
        self._column.addWidget(self.why_label)
        self.why_label.setVisible(bool(advice.why))

        hote, rangee = self._row()
        self.keep_button: QPushButton | None = None
        if options:
            self.keep_button = _guide_button(
                "", tr("ajoute cette proposition au morceau ; [Défaire] la "
                       "retire  (rien n'est écrit sur la carte)"),
                kind="gold", free=True, width=CARD_INNER)
            self.keep_button.clicked.connect(
                lambda _c=False: self.keepRequested.emit(self._choice))
            rangee.addWidget(self.keep_button)
        self._column.addWidget(hote)
        self._show_choice()

    def choice(self) -> str:
        return self._choice

    def _show_choice(self) -> None:
        for cle, bouton in self.listen_buttons.items():
            bouton.setChecked(cle == self._choice)
        if self.keep_button is not None:
            libelle = next((o.label for o in self.advice.options
                            if o.key == self._choice), "")
            texte = tr("Garder « %s »") % libelle
            self.keep_button.setText(texte)
            self.keep_button.setToolTip("%s — %s" % (texte, tr(
                "ajoute cette proposition au morceau ; [Défaire] la retire  "
                "(rien n'est écrit sur la carte)")))

    def _listen(self, key: str) -> None:
        if key != self._choice:
            self._choice = key
            self.stateChanged.emit()
        self._show_choice()
        self.listenRequested.emit(key)


# --------------------------------------------------------------------------- #
# Les points d'une étape
# --------------------------------------------------------------------------- #

#: L'état d'un point du mixage ou du mastering (``core.guide.mixing``), dit
#: en clair, et ce qu'un clic y fait.
_POINT_STATES = {
    "ok": (N_("réglé"),
           N_("%s : réglé — rien à redire, ou vous avez dit que c'était "
              "voulu")),
    "voir": (N_("à voir"),
             N_("%s : à voir — un clic montre ce que le guide a mesuré, et "
                "ce qu'il propose")),
    "attente": (N_("pas encore mesuré"),
                N_("%s : pas encore mesuré — le guide le jugera dès que "
                   "sa mesure sera faite")),
}


def paint_point_mark(p: QPainter, centre: QPointF, state: str,
                     color: str) -> None:
    """La marque d'un point — une coche s'il est réglé (``"ok"``), un rond
    plein s'il est à voir, un cercle vide tant qu'il n'est pas mesuré —, à
    la couleur ``color``, autour de ``centre`` : celle de la liste du guide,
    et celle des modules du master du fichier."""
    couleur = QColor(color)
    if state == "ok":
        # Une coche, épaisse : elle se lit à dix pixels.
        p.setPen(QPen(couleur, 2.2, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        coche = QPainterPath()
        coche.moveTo(centre.x() - 4.5, centre.y() + 0.5)
        coche.lineTo(centre.x() - 0.5, centre.y() + 3.5)
        coche.lineTo(centre.x() + 4.5, centre.y() - 3.5)
        p.drawPath(coche)
        # Le coude de la coche est sous le centre : un point plein y rend la
        # marque lisible d'un coup d'œil.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(couleur)
        p.drawEllipse(centre, 1.6, 1.6)
    elif state == "voir":
        art.paint_glow(p, QRectF(centre.x() - 5, centre.y() - 5, 10, 10),
                       color, 0.2, 0.35)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(couleur)
        p.drawEllipse(centre, 4.5, 4.5)
    else:
        p.setPen(QPen(couleur, 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(centre, 4.2, 4.2)


class PointRow(QAbstractButton):
    """Un point du mixage ou du mastering, dans la liste en tête du guide :
    sa marque — une coche verte s'il est réglé, un rond plein à la couleur
    de son verdict s'il est à voir, un cercle vide tant qu'il n'est pas
    mesuré —, son nom, et son état en clair. Un clic sur un point à voir
    choisit sa carte.

    Il se trace tout seul — un ``QAbstractButton``, pas un ``QPushButton`` :
    la feuille de style de l'application donne à ceux-ci une hauteur
    minimale qui passe devant la sienne (34 px au lieu de 24, mesuré)."""

    HEIGHT = 24

    def __init__(self, point, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key = str(point.key)
        self._title = str(point.title)
        self._state = str(point.state)
        finding = getattr(point, "finding", None)
        #: Le constat du point, quand il est à voir : celui de sa carte.
        self.ident = finding.ident if finding is not None else ""
        self._verdict = finding.verdict if finding is not None else ""
        self._hover = False
        self.setFixedHeight(self.HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Fixed)
        if self.ident:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        etat, bulle = _POINT_STATES[self._state]
        self.setAccessibleName("%s — %s" % (self._title, tr(etat)))
        self.setToolTip(tr(bulle) % self._title)

    def title(self) -> str:
        return self._title

    def state(self) -> str:
        """``"ok"``, ``"voir"`` ou ``"attente"``."""
        return self._state

    def state_text(self) -> str:
        return tr(_POINT_STATES[self._state][0])

    def verdict(self) -> str:
        """Le verdict du constat d'un point à voir ; ``""`` sinon."""
        return self._verdict

    def color(self) -> str:
        """La couleur de la marque."""
        if self._state == "ok":
            return PAD_GREEN
        if self._state == "voir":
            return verdict_color(self._verdict)
        return TEXT_MUTED

    def mark_center(self) -> QPointF:
        return QPointF(13.0, self.height() / 2.0)

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(GUIDE_WIDTH - 24, self.HEIGHT)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(120, self.HEIGHT)

    def enterEvent(self, event) -> None:  # noqa: N802 - API Qt
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - API Qt
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            cadre = QRectF(self.rect()).adjusted(0.5, 1.0, -0.5, -1.0)
            if self.ident and (self._hover or self.isDown()):
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(SURFACE_HI))
                p.drawRoundedRect(cadre, 7, 7)
            paint_point_mark(p, self.mark_center(), self._state, self.color())
            # L'état, à droite ; le nom prend ce qui reste.
            petit = _font(8.0, 600)
            p.setFont(petit)
            etat = self.state_text()
            large = QFontMetricsF(petit).horizontalAdvance(etat)
            droite = cadre.right() - 8.0
            p.setPen(QColor(readable(self.color(), SURFACE))
                     if self._state == "voir" else QColor(TEXT_MUTED))
            p.drawText(QRectF(droite - large, cadre.top(), large,
                              cadre.height()),
                       int(Qt.AlignmentFlag.AlignVCenter
                           | Qt.AlignmentFlag.AlignRight), etat)
            nom = _font(9.5, 700 if self._state == "voir" else 500)
            p.setFont(nom)
            place = QRectF(26.0, cadre.top(), droite - large - 34.0,
                           cadre.height())
            p.setPen(QColor(TEXT if self._state != "attente" else TEXT_DIM))
            p.drawText(place, int(Qt.AlignmentFlag.AlignVCenter
                                  | Qt.AlignmentFlag.AlignLeft),
                       QFontMetricsF(nom).elidedText(
                           self._title, Qt.TextElideMode.ElideRight,
                           place.width()))
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("point du guide non tracé : %s", exc)


# --------------------------------------------------------------------------- #
# Le guide
# --------------------------------------------------------------------------- #

class _Orb(QWidget):
    """L'orbe du guide : une goutte de lumière cyan — une noctiluque."""

    def __init__(self, size: int = 30, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(int(size), int(size))

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            cadre = QRectF(self.rect()).adjusted(3, 3, -3, -3)
            art.paint_glow(p, cadre, PAD_CYAN, 0.28, 0.25)
            corps = QRadialGradient(
                QPointF(cadre.left() + cadre.width() * 0.36,
                        cadre.top() + cadre.height() * 0.32),
                cadre.width() * 0.75)
            corps.setColorAt(0.0, QColor("#E9FBFF"))
            corps.setColorAt(0.35, QColor(OLED_HI))
            corps.setColorAt(1.0, QColor(mix(PAD_CYAN, "#062B3A", 0.55)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(corps)
            p.drawEllipse(cadre)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un décor ne casse rien
            log.debug("orbe du guide non tracé : %s", exc)


class GuidePanel(QFrame):
    """Le guide, colonne de droite de l'écran.

    En tête, ce qu'il a lu — le ton entendu, le tempo, le jeu — ; aux
    étapes Mixer et Masteriser, la liste des points de l'étape, chacun avec
    son état ; puis ses constats, une carte chacun, les plus pressants
    d'abord ; puis ce qu'il propose pour avancer ; au pied, la suite. Le
    panneau **demande**, par ses signaux ; la page fait.

    Il se replie en une languette (:meth:`set_collapsed`) pour laisser la
    place au plan de travail.
    """

    #: Écouter un constat : son identifiant, et la clé d'une correction —
    #: ``""`` : tel quel.
    listenRequested = pyqtSignal(str, str)
    #: Garder une correction d'un constat, ou une proposition d'un conseil.
    applyRequested = pyqtSignal(str, str)
    #: « C'est voulu » (ou « Compris ») : ce constat ne doit plus revenir.
    meantRequested = pyqtSignal(str)
    #: Le constat choisi — ``""`` : plus aucun.
    selected = pyqtSignal(str)
    #: Écouter une proposition d'un conseil : son identifiant, sa clé.
    adviceRequested = pyqtSignal(str, str)
    #: Passer à l'étape suivante.
    nextRequested = pyqtSignal()
    #: Le panneau s'est replié (vrai) ou rouvert.
    collapsedChanged = pyqtSignal(bool)

    WIDTH = GUIDE_WIDTH
    TAB_WIDTH = 40

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Guide")
        self.setFixedWidth(self.WIDTH)
        self._bilan = None
        self._cards: list[FindingCard] = []
        self._advice: list[AdviceCard] = []
        #: Ce qu'on a choisi dans chaque carte : ``ident -> {"choice",
        #: "why"}`` — gardé d'un bilan au suivant, le guide se refaisant
        #: après chaque geste.
        self._state: dict[str, dict] = {}
        self._selected = ""
        self._collapsed = False
        self._pressing = 0

        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(12, 12, 8, 10)
        self._outer.setSpacing(8)

        tete = QHBoxLayout()
        tete.setContentsMargins(0, 0, 4, 0)
        tete.setSpacing(10)
        self._orb = _Orb(30, self)
        tete.addWidget(self._orb)
        self._heading = QWidget(self)
        colonne = QVBoxLayout(self._heading)
        colonne.setContentsMargins(0, 0, 0, 0)
        colonne.setSpacing(0)
        titre = QLabel(tr("Le guide"), self._heading)
        titre.setProperty("role", "section")
        titre.setStyleSheet("color: %s;" % TEXT)
        colonne.addWidget(titre)
        self._status = QLabel("", self._heading)
        self._status.setStyleSheet("font-size: 8.5pt; color: %s;"
                                   % readable(PAD_CYAN, SURFACE))
        self._status.setWordWrap(True)
        colonne.addWidget(self._status)
        tete.addWidget(self._heading, 1)
        self.collapse_button = PadButton("chevron-right", size=26,
                                         parent=self)
        self.collapse_button.clicked.connect(
            lambda _c=False: self.set_collapsed(not self._collapsed))
        tete.addWidget(self.collapse_button, 0, Qt.AlignmentFlag.AlignTop)
        self._outer.addLayout(tete)

        self._facts_host = QWidget(self)
        self._facts_row = RangeeSouple(self._facts_host, espacement=5)
        self._facts: list[QLabel] = []
        self._outer.addWidget(self._facts_host)

        # Les points de l'étape, hors de la zone qui défile : la liste
        # reste sous les yeux pendant qu'on parcourt les cartes.
        self.points_host = QWidget(self)
        self._points_column = QVBoxLayout(self.points_host)
        self._points_column.setContentsMargins(0, 0, 4, 0)
        self._points_column.setSpacing(1)
        self._point_rows: list[PointRow] = []
        self.points_note_label = _text_label("", _SOFT_QSS)
        self._points_column.addWidget(self.points_note_label)
        self.points_note_label.setVisible(False)
        self._outer.addWidget(self.points_host)
        self.points_host.setVisible(False)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("QScrollArea { background: transparent; }")
        contenu = QWidget()
        contenu.setStyleSheet("background: transparent;")
        self._list = QVBoxLayout(contenu)
        self._list.setContentsMargins(0, 0, 4, 0)
        self._list.setSpacing(8)
        self.calm_label = _text_label("", _TEXT_QSS)
        self.calm_label.setVisible(False)
        self._list.addWidget(self.calm_label)
        self._list.addStretch(1)
        self._scroll.setWidget(contenu)
        self._outer.addWidget(self._scroll, 1)

        self._foot = QWidget(self)
        pied = QHBoxLayout(self._foot)
        pied.setContentsMargins(0, 8, 4, 0)
        pied.setSpacing(8)
        self.next_label = _text_label("", _TEXT_QSS)
        pied.addWidget(self.next_label, 1)
        self.next_button = _guide_button(
            tr("Étape suivante"),
            tr("Passe à l'étape suivante du morceau ; toutes restent "
               "ouvertes, dans l'ordre que vous voulez"))
        self.next_button.clicked.connect(
            lambda _c=False: self.nextRequested.emit())
        pied.addWidget(self.next_button, 0, Qt.AlignmentFlag.AlignBottom)
        self._outer.addWidget(self._foot)

        self._explain_collapse()
        self.set_bilan(None)

    # -- ce qu'il montre ---------------------------------------------------- #

    def bilan(self):
        return self._bilan

    def status_text(self) -> str:
        """La ligne sous « Le guide » : ce qu'il a fait du morceau."""
        return self._status.text()

    def facts(self) -> list[str]:
        """Ce qu'il a lu, en pastilles."""
        return [pastille.text() for pastille in self._facts]

    def cards(self) -> list[FindingCard]:
        return list(self._cards)

    def advice_cards(self) -> list[AdviceCard]:
        return list(self._advice)

    def card(self, ident: str) -> FindingCard | None:
        return next((c for c in self._cards if c.ident == ident), None)

    def advice_card(self, ident: str) -> AdviceCard | None:
        return next((c for c in self._advice if c.ident == ident), None)

    def selected_ident(self) -> str:
        return self._selected

    def point_rows(self) -> list[PointRow]:
        """Les points de l'étape, dans l'ordre où le guide les montre."""
        return list(self._point_rows)

    def point_row(self, key: str) -> PointRow | None:
        return next((r for r in self._point_rows if r.key == key), None)

    def points_note(self) -> str:
        """Le mot du guide sous la liste des points."""
        return self.points_note_label.text()

    def set_points(self, points, note: str = "") -> None:
        """La liste des points de l'étape (``core.guide.mixing.Point``) —
        vide : pas de liste. ``note`` : un mot du guide sous la liste, quand
        les points attendent une mesure."""
        for rangee in self._point_rows:
            self._points_column.removeWidget(rangee)
            rangee.setParent(None)
            rangee.deleteLater()
        self._point_rows = []
        for rang, point in enumerate(points or ()):
            rangee = PointRow(point, self.points_host)
            rangee.clicked.connect(
                lambda _c=False, r=rangee: self._point_clicked(r))
            self._points_column.insertWidget(rang, rangee)
            self._point_rows.append(rangee)
        note = str(note or "")
        self.points_note_label.setText(note)
        self.points_note_label.setVisible(bool(note))
        self.points_host.setVisible(bool(self._point_rows)
                                    and not self._collapsed)

    def _point_clicked(self, rangee: PointRow) -> None:
        """Un point à voir désigne sa carte : elle se choisit, et vient sous
        les yeux — son haut en haut de la zone : d'une carte plus haute que
        la zone, c'est le titre qu'on lit d'abord."""
        carte = self.card(rangee.ident) if rangee.ident else None
        if carte is None:
            return
        if self._selected != rangee.ident:
            self.set_selected(rangee.ident)
            self.selected.emit(rangee.ident)
        haut = carte.mapTo(self._scroll.widget(), QPoint(0, 0)).y()
        self._scroll.verticalScrollBar().setValue(max(0, haut - 4))

    def set_bilan(self, bilan, facts=(), next_text: str = "",
                  stage: int | None = None, note: str = "") -> None:
        """Montre un bilan du guide (:class:`core.guide.Bilan`) ; ``None`` :
        pas de morceau. ``facts`` : ce qu'il a lu, en quelques mots ;
        ``next_text`` : ce qui vient ensuite, et le bouton y mène ;
        ``stage`` : l'étape affichée (1 : Développer, 2 : Structurer…) — ses
        constats passent d'abord, puis ce qu'elle propose, puis les constats
        des autres étapes. Sans elle : les constats, puis les propositions.
        ``note`` : le mot du guide sous la liste des points de l'étape
        (:meth:`set_points`), que le bilan porte aux étapes Mixer et
        Masteriser."""
        self._bilan = bilan
        for carte in self._cards + self._advice:
            self._list.removeWidget(carte)
            carte.setParent(None)
            carte.deleteLater()
        self._cards, self._advice = [], []
        findings = list(bilan.findings) if bilan is not None else []
        advice = list(bilan.advice) if bilan is not None else []
        connus = {f.ident for f in findings} | {a.ident for a in advice}
        self._state = {k: v for k, v in self._state.items() if k in connus}
        if self._selected not in connus:
            self._selected = ""

        # L'étape affichée d'abord : sur une boucle du Deluge, deux
        # constats sur les notes cachaient sous le bord la structure que
        # l'étape Structurer propose.
        ici = [f for f in findings if stage is None or f.stage == stage]
        ailleurs = [f for f in findings
                    if stage is not None and f.stage != stage]
        ordre = [(True, f) for f in ici] + [(False, a) for a in advice] \
            + [(True, f) for f in ailleurs]
        for rang, (constat, objet) in enumerate(ordre):
            if constat:
                carte = self._finding_card(objet)
                self._cards.append(carte)
            else:
                carte = self._advice_card(objet)
                self._advice.append(carte)
            self._list.insertWidget(1 + rang, carte)

        self._pressing = sum(1 for f in findings
                             if f.verdict in (ERROR, LISTEN))
        points = list(getattr(bilan, "points", None) or ())
        if bilan is None:
            self._status.setText(tr("attend un morceau"))
            calme = tr("Composez un morceau, ou ouvrez une boucle faite sur "
                       "le Deluge : le guide la lira, dira ce qui accroche "
                       "et proposera la suite.")
        elif findings:
            self._status.setText(tr("a lu le morceau · %s") % (plural(
                len(findings), N_("%d point relevé"),
                N_("%d points relevés")) % len(findings)))
            calme = ""
        elif any(str(point.state) == "attente" for point in points):
            # Les points de l'étape attendent leur mesure : rien n'est jugé,
            # le guide ne dit pas que tout tient debout.
            self._status.setText(tr("a lu le morceau · pas encore mesuré"))
            calme = ""
        else:
            self._status.setText(tr("a lu le morceau · rien n'accroche"))
            calme = tr("Rien n'accroche : ce que vous entendez tient "
                       "debout. Continuez.")
        self.calm_label.setText(calme)
        self.calm_label.setVisible(bool(calme) and not self._collapsed)

        for pastille in self._facts:
            self._facts_row.removeWidget(pastille)
            pastille.deleteLater()
        self._facts = []
        for texte in (facts or ()) if bilan is not None else ():
            pastille = QLabel(str(texte), self._facts_host)
            pastille.setStyleSheet(_chip_qss())
            self._facts_row.addWidget(pastille)
            self._facts.append(pastille)
        self._facts_host.setVisible(bool(self._facts)
                                    and not self._collapsed)

        suite = str(next_text or "") if bilan is not None else ""
        self.next_label.setText(tr("Ensuite : %s") % suite if suite else "")
        self.next_button.setEnabled(bool(suite))
        self.set_points(points, note)
        self.update()

    def _finding_card(self, finding) -> FindingCard:
        etat = self._state.get(finding.ident, {})
        carte = FindingCard(finding, etat.get("choice", ""),
                            bool(etat.get("why")))
        carte.set_selected(finding.ident == self._selected)
        carte.clicked.connect(
            lambda i=finding.ident: self._card_clicked(i))
        carte.listenRequested.connect(
            lambda cle, i=finding.ident: self._listen(i, cle))
        carte.keepRequested.connect(
            lambda cle, i=finding.ident: self.applyRequested.emit(i, cle))
        carte.meantRequested.connect(
            lambda i=finding.ident: self.meantRequested.emit(i))
        carte.stateChanged.connect(lambda c=carte: self._remember(c))
        return carte

    def _advice_card(self, conseil) -> AdviceCard:
        etat = self._state.get(conseil.ident, {})
        carte = AdviceCard(conseil, etat.get("choice", ""))
        carte.listenRequested.connect(
            lambda cle, i=conseil.ident: self.adviceRequested.emit(i, cle))
        carte.keepRequested.connect(
            lambda cle, i=conseil.ident: self.applyRequested.emit(i, cle))
        carte.stateChanged.connect(lambda c=carte: self._remember(c))
        return carte

    # -- ce qu'on y fait ---------------------------------------------------- #

    def _remember(self, carte) -> None:
        etat = self._state.setdefault(carte.ident, {})
        etat["choice"] = carte.choice()
        if isinstance(carte, FindingCard):
            etat["why"] = carte.reasons_shown()

    def _listen(self, ident: str, key: str) -> None:
        # Écouter un constat, c'est le regarder : sa carte se choisit.
        if self._selected != ident:
            self.set_selected(ident)
            self.selected.emit(ident)
        self.listenRequested.emit(ident, key)

    def _card_clicked(self, ident: str) -> None:
        self.set_selected("" if self._selected == ident else ident)
        self.selected.emit(self._selected)

    def set_selected(self, ident: str) -> None:
        """Choisit la carte ``ident`` — ``""`` : aucune — sans rien
        émettre."""
        ident = str(ident or "")
        self._selected = ident if self.card(ident) is not None else ""
        for carte in self._cards:
            carte.set_selected(carte.ident == self._selected)

    # -- la languette ------------------------------------------------------- #

    def is_collapsed(self) -> bool:
        return self._collapsed

    def _explain_collapse(self) -> None:
        if self._collapsed:
            self.collapse_button.setAccessibleName(tr("Ouvrir le guide"))
            self.collapse_button.setToolTip(tr(
                "Ouvrir le guide : ce qu'il a lu, ce qui accroche, ce qu'il "
                "propose"))
        else:
            self.collapse_button.setAccessibleName(tr("Replier le guide"))
            self.collapse_button.setToolTip(tr(
                "Replier le guide en une languette, pour laisser la place "
                "au plan de travail ; un clic le rouvre"))

    def set_collapsed(self, collapsed: bool) -> None:
        collapsed = bool(collapsed)
        if collapsed == self._collapsed:
            return
        self._collapsed = collapsed
        for widget in (self._orb, self._heading, self._scroll, self._foot):
            widget.setVisible(not collapsed)
        self._facts_host.setVisible(bool(self._facts) and not collapsed)
        self.points_host.setVisible(bool(self._point_rows) and not collapsed)
        self.calm_label.setVisible(bool(self.calm_label.text())
                                   and not collapsed)
        self.collapse_button.set_icon_name(
            "chevron-left" if collapsed else "chevron-right")
        self._outer.setContentsMargins(*((7, 12, 7, 10) if collapsed
                                         else (12, 12, 8, 10)))
        self.setFixedWidth(self.TAB_WIDTH if collapsed else self.WIDTH)
        self._explain_collapse()
        self.update()
        self.collapsedChanged.emit(collapsed)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - API Qt
        # Repliée, toute la languette rouvre le guide.
        if self._collapsed and event.button() == Qt.MouseButton.LeftButton:
            self.set_collapsed(False)
        super().mouseReleaseEvent(event)

    # -- tracé -------------------------------------------------------------- #

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            _paint_surface(p, QRectF(self.rect()),
                           mix(SURFACE, PAD_CYAN, 0.05), SURFACE)
            if self._collapsed:
                # La languette : l'orbe, et le compte de ce qui presse.
                centre = QPointF(self.width() / 2.0, 62.0)
                orbe = QRectF(centre.x() - 9, centre.y() - 9, 18, 18)
                art.paint_glow(p, orbe, PAD_CYAN, 0.25, 0.3)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(OLED_HI))
                p.drawEllipse(orbe)
                if self._pressing:
                    pastille = QRectF(centre.x() - 10, 84, 20, 18)
                    p.setBrush(QColor(PAD_AMBER))
                    p.drawRoundedRect(pastille, 9, 9)
                    p.setFont(_font(8.0, 800))
                    p.setPen(QColor(text_on(PAD_AMBER)))
                    p.drawText(pastille, int(Qt.AlignmentFlag.AlignCenter),
                               str(self._pressing))
            elif self._foot.isVisible():
                # Un filet au-dessus de la suite.
                y = self._foot.geometry().top() + 2.5
                p.setPen(QPen(QColor(BORDER_SOFT), 1))
                p.drawLine(QPointF(12, y), QPointF(self.width() - 12, y))
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("panneau du guide non tracé : %s", exc)
