# -*- coding: utf-8 -*-
"""La façade : les pièces de la fenêtre qui imitent la machine.

* :class:`Wordmark` — le nom, « NOCTILUCA » en magenta, lettres
  espacées (l'emblème, lui, est en tête de la colonne) ;
* :class:`PadButton` — une touche de façade : une icône sur un pad ;
* :class:`TransportPill` — la pastille des touches d'écoute ;
* :class:`TopDeck` — le lecteur commun de la barre du haut : ces touches
  et l'écran de la carte ;
* :class:`Readout` — un afficheur du lecteur du studio : le tempo, le ton,
  la position ;
* :class:`OutputMeter` — le niveau de sortie : deux rangées de voyants
  qui suivent ce qui sort de l'application ;
* :class:`OledDisplay` — l'écran du Deluge dans la barre du haut. Il dit
  quelle carte est ouverte et, comme la machine affiche ses messages en
  surimpression, il reprend un instant chaque message de la barre d'état —
  en le faisant défiler s'il est trop long, comme l'OLED du Deluge ;
* :class:`SpacePad` — un pad de la colonne : un des cinq espaces, gris
  tant qu'il est éteint, allumé à la couleur de la page qu'on y regarde ;
* :class:`TabPad` — un onglet d'espace, dans l'en-tête d'une page : le pad
  d'une des pages de l'espace, allumé pour celle qu'on regarde ;
* :class:`DelugePill` — la pastille du Deluge : un point, un mot, et ce
  qui attend la carte ;
* :class:`LedStrip` — le filet lumineux sous la barre du haut, à la couleur
  de la page affichée ;
* :class:`Backdrop` — le fond de la fenêtre, et sa lueur à la couleur de
  la page ;
* :class:`DropVeil` — le voile qui couvre la fenêtre quand on y glisse des
  fichiers à envoyer au Deluge ;
* :class:`LevelSwitch` — la bascule « SIMPLE | AVANCÉ », dans la barre
  d'état.

Tout est tracé au :class:`QPainter` : ces pièces n'ont pas d'équivalent
dans les styles de Qt, et le QSS ne sait dessiner ni halo ni dégradé radial
sur un texte.
"""

from __future__ import annotations

import logging
import math

from PyQt6.QtCore import (
    QEasingCurve,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
)
from PyQt6.QtGui import (QColor, QFont, QFontMetricsF, QLinearGradient,
                         QPainter, QPainterPath, QPen)
from PyQt6.QtWidgets import (QAbstractButton, QHBoxLayout, QPushButton,
                             QSizePolicy, QWidget)

from ...i18n import decimal, tr
from .. import art, icons
from ..theme import (
    BORDER,
    BORDER_HI,
    CHROME,
    FONT_MONO,
    FONT_UI,
    GREY,
    GREY_LIGHT,
    OLED_BG,
    OLED_DIM,
    OLED_EDGE,
    OLED_FG,
    OLED_HI,
    PAD_AMBER,
    PAD_GREEN,
    PAD_MAGENTA,
    PAD_RED,
    PAD_WHITE,
    PANEL_HI,
    PANEL_LO,
    SURFACE,
    SURFACE_HI,
    TEXT_MUTED,
    TEXT_SOFT,
    mix,
    readable,
    text_on,
)

log = logging.getLogger(__name__)


def _police(famille: str, points: float, poids: int = 400,
            espacement: float = 0.0, capitales: bool = False) -> QFont:
    """Police de tracé, réglée une fois pour toutes."""
    police = QFont(famille)
    police.setPointSizeF(points)
    police.setWeight(QFont.Weight(poids))
    if espacement:
        police.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, espacement)
    if capitales:
        police.setCapitalization(QFont.Capitalization.AllUppercase)
    return police


# --------------------------------------------------------------------------- #
# Logotype
# --------------------------------------------------------------------------- #

class Wordmark(QWidget):
    """Le nom de l'application, en tête de la barre du haut : « NOCTILUCA »
    en magenta, lettres espacées, comme sur la couverture du guide.
    L'emblème, lui, est en tête de la colonne. Quand la place manque, la
    barre du haut le cache."""

    #: Un nom propre, le même partout.
    NOM = "NOCTILUCA"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._nom = _police(FONT_UI, 12.5, 900, 3.0)
        self.setSizePolicy(QSizePolicy.Policy.Fixed,
                           QSizePolicy.Policy.Preferred)
        self.setToolTip(tr("Noctiluca — la carte SD de votre "
                           "Deluge, ses sons et ses outils"))

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        largeur = QFontMetricsF(self._nom).horizontalAdvance(self.NOM)
        return QSize(int(largeur) + 8, 40)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return self.sizeHint()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            metrique = QFontMetricsF(self._nom)
            ligne = self.height() / 2.0 \
                + (metrique.ascent() - metrique.descent()) / 2.0
            p.setFont(self._nom)
            p.setPen(QColor(PAD_MAGENTA))
            p.drawText(QPointF(2.0, ligne), self.NOM)
            p.end()
        except Exception as exc:        # noqa: BLE001 - un décor ne casse rien
            log.debug("nom non tracé : %s", exc)


# --------------------------------------------------------------------------- #
# L'écran OLED
# --------------------------------------------------------------------------- #

class OledDisplay(QPushButton):
    """L'écran du Deluge, dans la barre du haut.

    Deux lignes, comme la machine : en haut une étiquette en petites
    capitales (« CARTE »), en dessous l'information en grand (« SDCARD
    DELUGE »). Un message — :meth:`flash` — prend la grande ligne quelques
    secondes et défile s'il est trop long.

    Reste un ``QPushButton`` : un clic mène aux réglages de la carte, et son
    texte (:meth:`text`) garde le libellé complet que la fenêtre y pose.
    ``clickable=False`` : un écran qui ne mène nulle part — celui du
    morceau, dans le lecteur du studio — et ne le fait pas croire.
    """

    #: Tons de la grande ligne : cyan de l'écran, ambre, rouge, blanc.
    TONS = {"hi": OLED_HI, "warn": PAD_AMBER, "error": PAD_RED,
            "fg": OLED_FG, "dim": OLED_DIM}

    #: Durée d'un message par défaut, en millisecondes.
    FLASH_MS = 4500

    def __init__(self, parent: QWidget | None = None,
                 clickable: bool = True) -> None:
        super().__init__(parent)
        self.setFlat(True)
        self._cliquable = bool(clickable)
        if self._cliquable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._largeur = 300
        self.setFixedHeight(40)
        self._haut = "CARTE"
        self._ligne = ""
        #: Des lignes plus courtes, à montrer quand la ligne ne tient pas.
        self._replis: tuple[str, ...] = ()
        self._ton = "hi"
        self._message = ""
        self._decalage = 0.0
        self._survol = False

        self._petite = _police(FONT_UI, 6.8, 700, 2.2, capitales=True)
        self._grande = _police(FONT_MONO, 10.5, 700)

        self._fin_message = QTimer(self)
        self._fin_message.setSingleShot(True)
        self._fin_message.timeout.connect(self._effacer_message)
        self._defilement = QTimer(self)
        self._defilement.setInterval(40)
        self._defilement.timeout.connect(self._defiler)

    # -- contenu ------------------------------------------------------------ #

    def set_display(self, haut: str, ligne: str, ton: str = "hi",
                    shorter=()) -> None:
        """Change l'étiquette et la ligne principale.

        ``shorter`` : des lignes de repli, de la plus longue à la plus
        courte. Quand la ligne ne tient pas dans l'écran, il montre la
        première qui tient (:meth:`shown_line`) au lieu de couper la ligne
        en son milieu — « 100 BPM · C maj…ars, 2 min 53 s », vu à 980 px.
        """
        self._haut = str(haut or "")
        self._ligne = str(ligne or "")
        self._replis = tuple(str(repli) for repli in shorter if repli)
        self._ton = ton if ton in self.TONS else "hi"
        self.update()

    def display(self) -> tuple[str, str, str]:
        """``(étiquette, ligne, ton)`` affichés hors message — la ligne
        entière, même quand l'écran en montre un repli."""
        return self._haut, self._ligne, self._ton

    def shorter(self) -> tuple[str, ...]:
        """Les lignes de repli."""
        return self._replis

    def shown_line(self) -> str:
        """La ligne que l'écran montre à sa largeur : la ligne entière si
        elle tient, sinon le premier repli qui tient ; à défaut la ligne
        entière, que le tracé coupera."""
        metrique = QFontMetricsF(self._grande)
        place = self._zone_texte().width()
        for texte in (self._ligne, *self._replis):
            if metrique.horizontalAdvance(texte) <= place:
                return texte
        return self._ligne

    def flash(self, message: str, ms: int | None = None) -> None:
        """Affiche un message sur la grande ligne, quelques secondes."""
        texte = " ".join(str(message or "").split())
        if not texte:
            self._effacer_message()
            return
        self._message = texte
        self._decalage = 0.0
        duree = self.FLASH_MS if ms is None or ms <= 0 else min(int(ms),
                                                                self.FLASH_MS)
        # Un message qui défile doit avoir le temps d'être lu en entier.
        if self._deborde():
            duree = max(duree, int(self._exces() / 0.05) + 2200)
            self._defilement.start()
        else:
            self._defilement.stop()
        self._fin_message.start(duree)
        self.update()

    def message(self) -> str:
        """Message en cours d'affichage, ou chaîne vide."""
        return self._message

    def _effacer_message(self) -> None:
        self._message = ""
        self._decalage = 0.0
        self._defilement.stop()
        self.update()

    # -- défilement --------------------------------------------------------- #

    def _zone_texte(self) -> QRectF:
        return QRectF(self.rect()).adjusted(14, 4, -14, -4)

    def _exces(self) -> float:
        largeur = QFontMetricsF(self._grande).horizontalAdvance(self._message)
        return max(0.0, largeur - self._zone_texte().width())

    def _deborde(self) -> bool:
        return self._exces() > 0.5

    def _defiler(self) -> None:
        exces = self._exces()
        if exces <= 0:
            self._defilement.stop()
            return
        # Une pause au début, le défilement, une pause à la fin : 2 px par
        # pas de 40 ms, la vitesse d'un texte qu'on lit en le suivant.
        self._decalage += 2.0
        if self._decalage > exces + 60:
            self._decalage = -40.0
        self.update()

    # -- géométrie ---------------------------------------------------------- #

    def set_preferred_width(self, largeur: int) -> None:
        largeur = max(150, int(largeur))
        if largeur != self._largeur:
            self._largeur = largeur
            self.setFixedWidth(largeur)
            self.updateGeometry()

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(self._largeur, 40)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(150, 40)

    def enterEvent(self, event) -> None:  # noqa: N802 - API Qt
        # Seul un écran qu'on peut cliquer s'éclaire sous la souris.
        self._survol = self._cliquable
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - API Qt
        self._survol = False
        self.update()
        super().leaveEvent(event)

    # -- tracé -------------------------------------------------------------- #

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            cadre = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)

            # Le cadre de l'écran, puis la dalle noire en retrait.
            p.setPen(QPen(QColor(BORDER_HI if self._survol else BORDER), 1))
            p.setBrush(QColor(mix(CHROME, PANEL_HI, 0.5)))
            p.drawRoundedRect(cadre, 9, 9)
            dalle = cadre.adjusted(3, 3, -3, -3)
            p.setPen(QPen(QColor(OLED_EDGE), 1))
            p.setBrush(QColor(OLED_BG))
            p.drawRoundedRect(dalle, 6, 6)

            # Une trame de lignes très fines : on devine les pixels.
            trame = QColor(OLED_HI)
            trame.setAlphaF(0.035)
            p.setPen(QPen(trame, 1))
            y = dalle.top() + 2
            while y < dalle.bottom() - 1:
                p.drawLine(QPointF(dalle.left() + 3, y),
                           QPointF(dalle.right() - 3, y))
                y += 3

            zone = self._zone_texte()
            p.save()
            p.setClipRect(dalle.adjusted(4, 1, -4, -1))
            # Petite ligne : l'étiquette, ou la carte quand un message passe.
            p.setFont(self._petite)
            p.setPen(QColor(OLED_DIM))
            haut = self._haut
            if self._message:
                haut = self._ligne or self._haut
            metrique = QFontMetricsF(self._petite)
            p.drawText(QPointF(zone.left(), zone.top() + metrique.ascent() + 1),
                       metrique.elidedText(haut, Qt.TextElideMode.ElideRight,
                                           zone.width()))

            # Grande ligne : l'information, ou le message qui défile.
            p.setFont(self._grande)
            grande = QFontMetricsF(self._grande)
            base = zone.bottom() - grande.descent() - 1
            if self._message:
                p.setPen(QColor(OLED_FG))
                x = zone.left() - max(0.0, min(self._decalage, self._exces()))
                p.drawText(QPointF(x, base), self._message)
            else:
                couleur = QColor(self.TONS.get(self._ton, OLED_HI))
                p.setPen(couleur)
                p.drawText(QPointF(zone.left(), base),
                           grande.elidedText(self.shown_line(),
                                             Qt.TextElideMode.ElideMiddle,
                                             zone.width()))
            p.restore()
            p.end()
        except Exception as exc:        # noqa: BLE001 - un décor ne casse rien
            log.debug("écran OLED non tracé : %s", exc)


# --------------------------------------------------------------------------- #
# Les pads de navigation
# --------------------------------------------------------------------------- #

class SpacePad(QAbstractButton):
    """Un pad de la colonne : un des cinq espaces de l'application.

    Un pad de la machine, son nom en petites capitales dessous. Éteint, il
    est gris ; quand son espace est affiché, il s'allume à la couleur de la
    page qu'on y regarde, rayonne, et un filet de cette couleur borde la
    colonne. Un clic **demande** l'espace (``clicked``) sans rien cocher :
    c'est la fenêtre qui dit lequel est affiché.

    Un ``QAbstractButton`` qui se trace seul : la feuille de style de
    l'application ne déforme pas sa taille.
    """

    LARGEUR = 64
    HAUTEUR = 60
    #: Le côté du pad, et celui de son icône.
    PAD = 42
    ICONE = 20

    def __init__(self, title: str, icon_name: str,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._icone = str(icon_name or "")
        self._couleur = PAD_AMBER
        self._lumiere = 0.0
        self._survol = False
        self._police = _police(FONT_UI, 6.4, 700, 0.7, capitales=True)
        self.setText(str(title or ""))
        self.setAccessibleName(self.text())
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setFixedSize(self.LARGEUR, self.HAUTEUR)

        self._animation = QVariantAnimation(self)
        self._animation.setDuration(220)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._eclairer)
        self.toggled.connect(self._basculer)

    def color(self) -> str:
        """La couleur du pad allumé : celle de la page montrée."""
        return self._couleur

    def set_color(self, color: str) -> None:
        if color and color != self._couleur:
            self._couleur = color
            self.update()

    def light(self) -> float:
        """Intensité de l'éclairage, de 0 (éteint) à 1 (allumé)."""
        return self._lumiere

    def nextCheckState(self) -> None:  # noqa: N802 - API Qt
        """Un clic ne coche rien : la fenêtre dit quel espace est affiché."""

    def pad_rect(self) -> QRectF:
        """Le carré du pad, centré en haut du widget."""
        return QRectF((self.width() - self.PAD) / 2.0, 2.0,
                      float(self.PAD), float(self.PAD))

    def _basculer(self, coche: bool) -> None:
        self._animation.stop()
        self._animation.setStartValue(float(self._lumiere))
        self._animation.setEndValue(1.0 if coche else 0.0)
        # Hors écran (tests, rendu en image), l'animation n'aurait pas lieu :
        # l'état final est posé d'emblée si la fenêtre n'est pas visible.
        if not self.isVisible():
            self._eclairer(1.0 if coche else 0.0)
            return
        self._animation.start()

    def _eclairer(self, valeur) -> None:
        try:
            self._lumiere = max(0.0, min(1.0, float(valeur)))
        except (TypeError, ValueError):
            return
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802 - API Qt
        self._survol = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - API Qt
        self._survol = False
        self.update()
        super().leaveEvent(event)

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(self.LARGEUR, self.HAUTEUR)

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            lumiere = self._lumiere
            couleur = self._couleur
            pad = self.pad_rect()

            # Le filet lumineux au bord de la colonne.
            if lumiere > 0.01:
                filet = QRectF(0.0, pad.top() + 9.0, 3.0, pad.height() - 18.0)
                art.paint_glow(p, filet, couleur, 0.35 * lumiere, 0.6)
                teinte = QColor(couleur)
                teinte.setAlphaF(lumiere)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(teinte)
                p.drawRoundedRect(filet, 1.5, 1.5)

            # Le pad : rien qu'une icône tant qu'il est éteint — un fond
            # discret sous la souris —, plein et rayonnant une fois allumé.
            if self._survol and lumiere < 0.99:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(SURFACE_HI))
                p.drawRoundedRect(pad, 11.0, 11.0)
            if lumiere > 0.01:
                p.save()
                p.setOpacity(lumiere)
                art.paint_pad(p, pad, couleur, glow=0.42, radius=11.0)
                p.restore()
            taille = self.ICONE
            coin = QPointF(pad.center().x() - taille / 2.0,
                           pad.center().y() - taille / 2.0)
            eteinte = icons.icon(
                self._icone, GREY_LIGHT if self._survol else GREY,
                taille).pixmap(taille, taille)
            allumee = icons.icon(self._icone, text_on(couleur),
                                 taille).pixmap(taille, taille)
            p.save()
            p.setOpacity(1.0 - lumiere)
            p.drawPixmap(coin, eteinte)
            p.setOpacity(lumiere)
            p.drawPixmap(coin, allumee)
            p.restore()

            # Son nom, dessous : on n'a pas à survoler pour savoir.
            p.setFont(self._police)
            p.setPen(QColor(PAD_WHITE if self.isChecked()
                            else (GREY_LIGHT if self._survol else GREY)))
            p.drawText(QRectF(0.0, pad.bottom() + 2.0, float(self.width()),
                              self.height() - pad.bottom() - 2.0),
                       int(Qt.AlignmentFlag.AlignHCenter
                           | Qt.AlignmentFlag.AlignVCenter), self.text())
            p.end()
        except Exception as exc:        # noqa: BLE001 - un décor ne casse rien
            log.debug("pad d'espace non tracé : %s", exc)


class PadButton(QAbstractButton):
    """Une touche de la barre du morceau : une icône sur un pad.

    ``lit`` : le pad est allumé en permanence (la lecture) ; sinon il ne
    s'allume que coché (la boucle), ou reste une touche sombre.

    Elle se trace toute seule — un ``QAbstractButton``, pas un
    ``QPushButton`` : la feuille de style de l'application donne à ceux-ci
    une hauteur minimale qui passait devant sa taille (30 × 34 au lieu de
    30 × 30, mesuré).
    """

    def __init__(self, icon_name: str, color: str = GREY_LIGHT,
                 size: int = 30, lit: bool = False, round_: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._icone = icon_name
        self._couleur = color
        self._allume = bool(lit)
        self._rond = bool(round_)
        self._survol = False
        self._cote = int(size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(self._cote, self._cote)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        # Un bouton tracé à la main n'annonce rien de lui-même (−1) : qui
        # compte sur sa taille pour se mesurer la lit ici.
        return QSize(self._cote, self._cote)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return self.sizeHint()

    def color(self) -> str:
        return self._couleur

    def icon_name(self) -> str:
        return self._icone

    def set_icon_name(self, icon_name: str) -> None:
        if icon_name != self._icone:
            self._icone = icon_name
            self.update()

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
            cadre = QRectF(self.rect()).adjusted(2.5, 2.5, -2.5, -2.5)
            rayon = cadre.width() / 2.0 if self._rond else 8.0
            actif = self.isEnabled() and (self._allume or self.isChecked())
            if actif:
                teinte = self._couleur
                if self.isDown():
                    teinte = mix(teinte, "#000000", 0.18)
                elif self._survol:
                    teinte = mix(teinte, "#FFFFFF", 0.14)
                art.paint_pad(p, cadre, teinte, glow=0.0, radius=rayon)
                encre = text_on(self._couleur)
            else:
                fond = SURFACE if self.isDown() else SURFACE_HI
                p.setPen(QPen(QColor(BORDER_HI if self._survol
                                     and self.isEnabled() else BORDER), 1))
                p.setBrush(QColor(fond))
                p.drawRoundedRect(cadre.adjusted(0.5, 0.5, -0.5, -0.5),
                                  rayon, rayon)
                encre = GREY_LIGHT if self.isEnabled() else TEXT_MUTED
                if self.isEnabled() and self._survol:
                    encre = PAD_WHITE
            cote = int(round(cadre.width() * 0.50))
            image = icons.icon(self._icone, encre, cote).pixmap(cote, cote)
            p.drawPixmap(QPointF(cadre.center().x() - cote / 2.0,
                                 cadre.center().y() - cote / 2.0), image)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("touche non tracée : %s", exc)


class TabPad(QAbstractButton):
    """Un onglet d'espace, dans l'en-tête d'une page : le pad d'une des
    pages de l'espace, son icône et son nom.

    Coché, c'est la page affichée — un pad allumé, plein, à sa couleur : il
    tient lieu de titre. Les autres montrent leur couleur en veilleuse,
    comme les pads d'un clip qui attend. Un clic **demande** la page
    (``clicked``) sans rien cocher : c'est la page affichée qui est allumée,
    et c'est la fenêtre qui en change.

    Serré (:meth:`set_compact`), un onglet se réduit à son icône — sauf
    celui de la page affichée, qui garde son nom.

    Un ``QAbstractButton`` qui se trace seul : la feuille de style de
    l'application ne déforme pas sa hauteur.
    """

    HAUTEUR = 34
    ICONE = 16

    def __init__(self, key: str, title: str, icon_name: str, color: str,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cle = str(key or "")
        self._icone = str(icon_name or "")
        self._couleur = color or PAD_AMBER
        self._compact = False
        self._survol = False
        self._police = _police(FONT_UI, 9.6, 600)
        self._police_active = _police(FONT_UI, 9.6, 800)
        self.setText(str(title or ""))
        self.setAccessibleName(self.text())
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(self.HAUTEUR)
        # Allumé ou non, serré ou non : sa largeur en dépend.
        self.toggled.connect(lambda _coche: self.updateGeometry())

    def key(self) -> str:
        """La clé de la page que l'onglet demande (``Samples``…)."""
        return self._cle

    def color(self) -> str:
        return self._couleur

    def nextCheckState(self) -> None:  # noqa: N802 - API Qt
        """Un clic ne coche rien : l'en-tête dit quelle page est affichée."""

    def set_compact(self, compact: bool) -> None:
        """Réduit l'onglet à son icône — celui de la page affichée garde
        son nom."""
        if bool(compact) != self._compact:
            self._compact = bool(compact)
            self.updateGeometry()
            self.update()

    def is_compact(self) -> bool:
        """Vrai si l'onglet ne montre que son icône."""
        return self._compact and not self.isChecked()

    def width_for(self, compact: bool) -> int:
        """La largeur que demande l'onglet, serré ou non."""
        if compact and not self.isChecked():
            return self.HAUTEUR + 2
        texte = QFontMetricsF(self._police_active).horizontalAdvance(
            self.text())
        icone = self.ICONE + 7 if self._icone else 0
        return int(round(11 + icone + texte + 13))

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(self.width_for(self._compact), self.HAUTEUR)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return self.sizeHint()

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
            cadre = QRectF(self.rect()).adjusted(1.0, 1.0, -1.0, -1.0)
            couleur = self._couleur
            allume = self.isChecked()
            if allume:
                teinte = couleur
                if self.isDown():
                    teinte = mix(couleur, "#000000", 0.14)
                elif self._survol:
                    teinte = mix(couleur, "#FFFFFF", 0.12)
                art.paint_pad(p, cadre, teinte, glow=0.0, radius=10.0)
                encre = icone = text_on(couleur)
            else:
                # Éteint : sa couleur en veilleuse sur le bord, comme un
                # pad qui attend.
                bord = QColor(couleur)
                bord.setAlphaF(0.80 if self._survol else 0.42)
                p.setPen(QPen(bord, 1.1))
                p.setBrush(QColor(SURFACE_HI if self._survol else SURFACE))
                p.drawRoundedRect(cadre.adjusted(0.5, 0.5, -0.5, -0.5),
                                  10.0, 10.0)
                encre = PAD_WHITE if self._survol else GREY_LIGHT
                icone = couleur
            serre = self.is_compact()
            x = cadre.left() + 10.0
            if self._icone:
                if serre:
                    x = cadre.center().x() - self.ICONE / 2.0
                image = icons.icon(self._icone, icone, self.ICONE).pixmap(
                    self.ICONE, self.ICONE)
                p.drawPixmap(QPointF(x, cadre.center().y()
                                     - self.ICONE / 2.0), image)
                x += self.ICONE + 7.0
            if not serre:
                p.setFont(self._police_active if allume else self._police)
                p.setPen(QColor(encre))
                p.drawText(QRectF(x, cadre.top(), cadre.right() - x - 4.0,
                                  cadre.height()),
                           int(Qt.AlignmentFlag.AlignVCenter
                               | Qt.AlignmentFlag.AlignLeft), self.text())
            p.end()
        except Exception as exc:        # noqa: BLE001 - un décor ne casse rien
            log.debug("onglet d'espace non tracé : %s", exc)


# --------------------------------------------------------------------------- #
# La pastille du Deluge, la bascule, le lecteur, le filet
# --------------------------------------------------------------------------- #

class DelugePill(QAbstractButton):
    """La pastille du Deluge, dans la barre du haut : un point et un mot —
    gris « Deluge », or « Deluge détecté », vert « Deluge connecté » — puis
    ce qui attend la carte (« 3 à envoyer », « synchronisation… »).

    Un bouton : la fenêtre branche son clic — connecter, ouvrir « Deluge en
    direct », ou mener aux réglages. Quand la place manque, elle cède
    d'abord ce qui attend, puis son mot ; le point reste
    (:meth:`set_compact`). Un ``QAbstractButton`` qui se trace seul : la
    feuille de style de l'application ne déforme pas sa hauteur.
    """

    HAUTEUR = 30
    #: Le diamètre du point.
    POINT = 10

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._couleur = GREY
        self._allume = False
        self._survol = False
        self._mot = "Deluge"
        self._detail = ""
        self._serre = 0
        self._police = _police(FONT_UI, 8.2, 600, 0.2)
        self._petite = _police(FONT_UI, 7.8, 500)
        self._ajuster()

    def _ajuster(self) -> None:
        """La largeur : le point seul, ou le point, le mot et — s'il y en
        a un — ce qui attend."""
        if self._serre >= 2:
            largeur = float(self.HAUTEUR)
        else:
            largeur = 12.0 + self.POINT + 8.0 \
                + QFontMetricsF(self._police).horizontalAdvance(self._mot) \
                + 13.0
            if self._detail and self._serre == 0:
                largeur += 10.0 + QFontMetricsF(
                    self._petite).horizontalAdvance(self._detail)
        self._largeur = int(round(largeur))
        self.setFixedSize(self._largeur, self.HAUTEUR)
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(self._largeur, self.HAUTEUR)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return self.sizeHint()

    def state(self) -> tuple[str, bool]:
        return self._couleur, self._allume

    def set_state(self, color: str, lit: bool) -> None:
        """La couleur du point, et s'il rayonne."""
        self._couleur = color or GREY
        self._allume = bool(lit)
        self.update()

    def label(self) -> str:
        return self._mot

    def set_label(self, text: str) -> None:
        """Le mot : « Deluge », « Deluge détecté », « Deluge connecté »."""
        if str(text or "") != self._mot:
            self._mot = str(text or "")
            self._ajuster()

    def detail(self) -> str:
        return self._detail

    def set_detail(self, text: str) -> None:
        """Ce qui attend la carte (« 3 à envoyer ») ; rien : rien n'attend."""
        if str(text or "") != self._detail:
            self._detail = str(text or "")
            self._ajuster()

    def compact(self) -> int:
        return self._serre

    def set_compact(self, level: int) -> None:
        """0 : tout ; 1 : le point et le mot ; 2 : le point seul."""
        level = max(0, min(2, int(level)))
        if level != self._serre:
            self._serre = level
            self._ajuster()

    def point_rect(self) -> QRectF:
        """Le rectangle du point."""
        gauche = (self.width() - self.POINT) / 2.0 if self._serre >= 2 \
            else 12.0
        return QRectF(gauche, (self.height() - self.POINT) / 2.0,
                      float(self.POINT), float(self.POINT))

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
            cadre = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            rayon = cadre.height() / 2.0
            p.setPen(QPen(QColor(BORDER_HI if self._survol or self.hasFocus()
                                 else BORDER), 1))
            p.setBrush(QColor(mix(CHROME, PANEL_HI, 0.45)))
            p.drawRoundedRect(cadre, rayon, rayon)
            point = self.point_rect()
            if self._allume:
                # Le halo ne sort pas de la capsule.
                capsule = QPainterPath()
                capsule.addRoundedRect(cadre, rayon, rayon)
                p.setClipPath(capsule)
                art.paint_glow(p, point, self._couleur, 0.50, 0.9)
                p.setClipping(False)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(self._couleur if self._allume
                              else mix(self._couleur, CHROME, 0.35)))
            p.drawEllipse(point)
            if self._serre < 2:
                gauche = point.right() + 8.0
                metrique = QFontMetricsF(self._police)
                ligne = self.height() / 2.0 \
                    + (metrique.ascent() - metrique.descent()) / 2.0
                p.setFont(self._police)
                p.setPen(QColor(PAD_WHITE if self._allume or self._survol
                                else TEXT_SOFT))
                p.drawText(QPointF(gauche, ligne), self._mot)
                if self._detail and self._serre == 0:
                    gauche += metrique.horizontalAdvance(self._mot) + 10.0
                    p.setFont(self._petite)
                    p.setPen(QColor(readable(PAD_AMBER, CHROME)))
                    p.drawText(QPointF(gauche, ligne), self._detail)
            p.end()
        except Exception as exc:        # noqa: BLE001 - un décor ne casse rien
            log.debug("pastille du Deluge non tracée : %s", exc)


class LevelSwitch(QAbstractButton):
    """La bascule du niveau de l'interface : « SIMPLE | AVANCÉ ».

    Une pilule en deux moitiés ; celle qui est choisie s'allume à la couleur
    de la façade, comme un pad. Un bouton cochable — coché : avancé —, que
    la fenêtre, le menu et les tests actionnent comme un autre. Son texte
    est le nom du niveau qu'il allume.

    ``height`` : 30 px dans une barre de façade, 22 dans la barre d'état,
    où elle vit depuis le chantier 3. Un ``QAbstractButton`` qui se trace
    seul : la feuille de style de l'application ne déforme pas sa hauteur.
    """

    HAUTEUR = 30

    def __init__(self, parent: QWidget | None = None,
                 height: int = HAUTEUR) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._hauteur = max(18, int(height))
        self._couleur = PAD_AMBER
        self._survol = False
        self._compact = False
        self._gauche = tr("Simple")
        self._droite = tr("Avancé")
        self.setText(self._droite)
        self._ajuster()

    def _ajuster(self) -> None:
        """Largeur des deux moitiés : le plus long libellé, et sa marge —
        serrée quand la bascule est basse, ou qu'on le lui demande."""
        if self._compact or self._hauteur < 26:
            self._police = _police(FONT_UI, 6.4, 700, 0.8, capitales=True)
            marge = 8
        else:
            self._police = _police(FONT_UI, 7.2, 700, 1.8, capitales=True)
            marge = 20
        largeur = max(QFontMetricsF(self._police).horizontalAdvance(t.upper())
                      for t in (self._gauche, self._droite))
        self._largeur = int(2 * (largeur + marge)) + 6
        self.setFixedSize(self._largeur, self._hauteur)
        self.update()

    def set_compact(self, compact: bool) -> None:
        if bool(compact) != self._compact:
            self._compact = bool(compact)
            self._ajuster()

    def is_compact(self) -> bool:
        return self._compact

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(self._largeur, self._hauteur)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return self.sizeHint()

    def color(self) -> str:
        return self._couleur

    def set_accent(self, color: str) -> None:
        """La couleur de la moitié allumée : celle de la façade."""
        if color:
            self._couleur = color
            self.update()

    def labels(self) -> tuple[str, str]:
        return self._gauche, self._droite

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
            cadre = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            rayon = cadre.height() / 2.0
            p.setPen(QPen(QColor(BORDER_HI if self._survol else BORDER), 1))
            p.setBrush(QColor(mix(CHROME, PANEL_HI, 0.45)))
            p.drawRoundedRect(cadre, rayon, rayon)
            bord = 3.0 if self._hauteur >= 26 else 2.0
            moitie = (cadre.width() - 2 * bord) / 2.0
            gauche = QRectF(cadre.left() + bord, cadre.top() + bord, moitie,
                            cadre.height() - 2 * bord)
            droite = QRectF(gauche.right(), gauche.top(), moitie,
                            gauche.height())
            allumee = droite if self.isChecked() else gauche
            art.paint_pad(p, allumee, self._couleur, glow=0.0,
                          radius=allumee.height() / 2.0)
            p.setFont(self._police)
            for zone, texte in ((gauche, self._gauche), (droite, self._droite)):
                choisie = zone is allumee
                p.setPen(QColor(text_on(self._couleur) if choisie
                                else (PAD_WHITE if self._survol
                                      else TEXT_SOFT)))
                p.drawText(zone, int(Qt.AlignmentFlag.AlignCenter),
                           texte.upper())
            p.end()
        except Exception as exc:        # noqa: BLE001 - un décor ne casse rien
            log.debug("bascule de niveau non tracée : %s", exc)


class Readout(QWidget):
    """Un afficheur de la barre du haut : une valeur en chasse fixe, et son
    nom en petites capitales dessous — « 100 » sur « BPM ».

    ``room`` : le plus long texte que la valeur prendra (« 88 . 4 . 4 ») ;
    l'afficheur lui garde sa place, pour que ses voisins ne bougent pas
    quand elle change. Sans valeur, il montre un tiret.
    """

    HAUTEUR = 40
    VIDE = "—"

    def __init__(self, label: str, parent: QWidget | None = None,
                 room: str = "") -> None:
        super().__init__(parent)
        self._nom = str(label or "")
        self._valeur = ""
        self._place = str(room or "")
        self._police = _police(FONT_MONO, 11.5, 600)
        self._petite = _police(FONT_UI, 6.4, 700, 1.4, capitales=True)
        self.setFixedHeight(self.HAUTEUR)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def label(self) -> str:
        return self._nom

    def set_label(self, text: str) -> None:
        if str(text or "") != self._nom:
            self._nom = str(text or "")
            self.updateGeometry()
            self.update()

    def value(self) -> str:
        """La valeur affichée ; rien quand l'afficheur montre son tiret."""
        return self._valeur

    def set_value(self, text: str) -> None:
        if str(text or "") != self._valeur:
            self._valeur = str(text or "")
            self.updateGeometry()
            self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        valeur = QFontMetricsF(self._police)
        largeur = max(
            valeur.horizontalAdvance(self._valeur or self.VIDE),
            valeur.horizontalAdvance(self._place),
            QFontMetricsF(self._petite).horizontalAdvance(self._nom.upper()))
        return QSize(int(round(largeur)) + 6, self.HAUTEUR)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return self.sizeHint()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
            valeur = QFontMetricsF(self._police)
            p.setFont(self._police)
            p.setPen(QColor(PAD_WHITE if self._valeur else TEXT_MUTED))
            p.drawText(QPointF(2.0, 6.0 + valeur.ascent()),
                       self._valeur or self.VIDE)
            petite = QFontMetricsF(self._petite)
            p.setFont(self._petite)
            p.setPen(QColor(GREY))
            p.drawText(QPointF(2.0, self.height() - 5.0 - petite.descent()),
                       self._nom)
            p.end()
        except Exception as exc:        # noqa: BLE001 - un décor ne casse rien
            log.debug("afficheur non tracé : %s", exc)


class OutputMeter(QWidget):
    """Le niveau de sortie, dans la barre du haut : deux rangées de voyants
    — gauche, droite — qui suivent ce qui sort de l'application, quelle que
    soit la page ; dessous, « NIVEAU » et, quand la page la connaît, une
    valeur (« −16,8 LUFS »).

    Seize voyants par rangée, de −48 dB à la pleine échelle par pas de
    3 dB, verts puis ambre à partir de −12 dB ; un dix-septième, rouge, ne
    s'allume qu'au-delà de la pleine échelle : le son sature. Ils montent
    d'un coup et retombent doucement, comme une échelle de crête.
    :meth:`set_levels` reçoit les crêtes du dernier bloc sorti, en linéaire
    (``Player.output_levels``).
    """

    #: Le bas de l'échelle, et le pas d'un voyant au suivant (dB).
    FLOOR_DB = -48.0
    STEP_DB = 3.0
    #: À partir de là, les voyants sont ambre.
    AMBER_DB = -12.0
    #: Au-delà, le son sature : le voyant rouge. Un rien au-dessus de 1, pour
    #: qu'un son à la pleine échelle exacte ne l'allume pas sur un arrondi.
    OVER = 1.001
    #: Ce que les voyants perdent à chaque relevé sans crête plus haute :
    #: 1,2 dB — à vingt relevés par seconde, 24 dB par seconde.
    FALL_DB = 1.2
    #: Les voyants d'une rangée, le rouge compris.
    VOYANTS = 17
    HAUTEUR = 40

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._niveaux = [0.0, 0.0]
        self._allumes = (0, 0)
        self._valeur = ""
        self._compact = False
        self._nom = tr("Niveau")
        self._petite = _police(FONT_UI, 6.4, 700, 1.4, capitales=True)
        self._chiffres = _police(FONT_MONO, 7.6, 600)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setToolTip(tr(
            "Le niveau de ce qui sort de l'application, à gauche et à "
            "droite. Vert, puis ambre près de la pleine échelle ; le "
            "dernier voyant, rouge, dit que le son sature."))
        self._ajuster()

    def _ajuster(self) -> None:
        """La largeur : celle de ses dix-sept voyants. Entier, il leur donne
        le pas qu'il faut pour que son nom et la plus longue valeur tiennent
        dessous ; serré, il n'a plus qu'eux."""
        if self._compact:
            self._pas, self._plein = 3, 2
        else:
            besoin = (
                QFontMetricsF(self._petite).horizontalAdvance(
                    self._nom.upper())
                + 10.0
                + QFontMetricsF(self._chiffres).horizontalAdvance(
                    tr("%s LUFS") % decimal(-88.8, 1)))
            self._pas = max(6, -(-(int(besoin) + 3) // self.VOYANTS))
            self._plein = self._pas - 2
        self._largeur = self.VOYANTS * self._pas - (self._pas - self._plein)
        self.setFixedSize(self._largeur, self.HAUTEUR)
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(self._largeur, self.HAUTEUR)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return self.sizeHint()

    def set_compact(self, compact: bool) -> None:
        """Serré : les voyants seuls, sans nom ni valeur."""
        if bool(compact) != self._compact:
            self._compact = bool(compact)
            self._ajuster()

    def is_compact(self) -> bool:
        return self._compact

    def label(self) -> str:
        return self._nom

    def reading(self) -> str:
        """La valeur affichée à côté du nom ; rien quand la page n'en
        connaît pas."""
        return self._valeur

    def set_reading(self, text: str) -> None:
        if str(text or "") != self._valeur:
            self._valeur = str(text or "")
            self.update()

    def levels(self) -> tuple[float, float]:
        """Ce que montrent les deux rangées, en linéaire, retombée
        comprise ; 0 sous le bas de l'échelle."""
        return self._niveaux[0], self._niveaux[1]

    def set_levels(self, left: float, right: float) -> None:
        """Les crêtes du dernier bloc sorti. Une crête plus haute que ce qui
        est montré s'affiche aussitôt ; sinon la rangée retombe de
        :attr:`FALL_DB`."""
        retombee = 10.0 ** (-self.FALL_DB / 20.0)
        plancher = 10.0 ** (self.FLOOR_DB / 20.0)
        for rang, crete in enumerate((left, right)):
            crete = float(crete)
            if not math.isfinite(crete):
                crete = 0.0          # un infini, un NaN : rien de lisible
            niveau = max(crete, self._niveaux[rang] * retombee)
            self._niveaux[rang] = niveau if niveau >= plancher else 0.0
        allumes = (self.lit(0), self.lit(1))
        if allumes != self._allumes:
            self._allumes = allumes
            self.update()

    def lit(self, row: int) -> int:
        """Le nombre de voyants allumés de la rangée (0 : gauche, 1 :
        droite) — dix-sept quand le son sature."""
        niveau = self._niveaux[1 if row else 0]
        if niveau <= 0.0:
            return 0
        if niveau > self.OVER:
            return self.VOYANTS
        decibels = 20.0 * math.log10(niveau)
        pas = int((decibels - self.FLOOR_DB) // self.STEP_DB) + 1
        return min(self.VOYANTS - 1, pas)

    def voyant_color(self, index: int) -> str:
        """La couleur du voyant ``index`` (0 à 16) quand il est allumé."""
        if index >= self.VOYANTS - 1:
            return PAD_RED
        if self.FLOOR_DB + index * self.STEP_DB >= self.AMBER_DB:
            return PAD_AMBER
        return PAD_GREEN

    def voyant_rect(self, row: int, index: int) -> QRectF:
        """Le rectangle du voyant ``index`` de la rangée ``row``."""
        haut = 13.0 if self._compact else 9.0
        return QRectF(float(index * self._pas),
                      haut + (8.0 if row else 0.0),
                      float(self._plein), 5.0)

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            # Lissés : sur un écran à 125 %, des voyants de 6,25 px tracés
            # au pixel près alternent 6 et 7 px (vu en PNG).
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setPen(Qt.PenStyle.NoPen)
            for rangee in (0, 1):
                allumes = self.lit(rangee)
                for index in range(self.VOYANTS):
                    couleur = self.voyant_color(index)
                    p.setBrush(QColor(couleur if index < allumes
                                      else mix(couleur, CHROME, 0.84)))
                    p.drawRect(self.voyant_rect(rangee, index))
            if not self._compact:
                p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
                petite = QFontMetricsF(self._petite)
                ligne = self.height() - 5.0 - petite.descent()
                p.setFont(self._petite)
                p.setPen(QColor(GREY))
                p.drawText(QPointF(0.0, ligne), self._nom)
                if self._valeur:
                    chiffres = QFontMetricsF(self._chiffres)
                    p.setFont(self._chiffres)
                    p.setPen(QColor(GREY_LIGHT))
                    p.drawText(
                        QPointF(self.width()
                                - chiffres.horizontalAdvance(self._valeur),
                                ligne), self._valeur)
            p.end()
        except Exception as exc:        # noqa: BLE001 - un décor ne casse rien
            log.debug("niveau de sortie non tracé : %s", exc)


class TransportPill(QWidget):
    """La pastille des touches d'écoute : écouter, arrêter — et la boucle,
    pour qui en a une.

    Une capsule sombre, comme le bloc de transport de la machine ; ses
    touches sont rondes. Elle ne sait rien de ce qu'on écoute : qui la pose
    branche ses touches (``play_button``, ``stop_button``, ``loop_button``).
    """

    def __init__(self, loop: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        rangee = QHBoxLayout(self)
        rangee.setContentsMargins(7, 4, 7, 4)
        rangee.setSpacing(6)
        self.play_button = PadButton("play", PAD_GREEN, 36, lit=True,
                                     round_=True, parent=self)
        self.stop_button = PadButton("stop", size=30, round_=True,
                                     parent=self)
        #: La touche de boucle, ou rien : une écoute d'un instant n'en a pas.
        self.loop_button: PadButton | None = None
        rangee.addWidget(self.play_button)
        rangee.addWidget(self.stop_button)
        if loop:
            self.loop_button = PadButton("loop", PAD_AMBER, 30, round_=True,
                                         parent=self)
            self.loop_button.setCheckable(True)
            rangee.addWidget(self.loop_button)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            cadre = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            p.setPen(QPen(QColor(BORDER), 1))
            p.setBrush(QColor(mix(CHROME, "#000000", 0.38)))
            p.drawRoundedRect(cadre, cadre.height() / 2.0,
                              cadre.height() / 2.0)
            p.end()
        except Exception as exc:        # noqa: BLE001 - un décor ne casse rien
            log.debug("pastille des touches non tracée : %s", exc)


class TopDeck(QWidget):
    """Le lecteur commun de la barre du haut : écouter et arrêter ce que
    montre la page, et l'écran de la carte.

    Une page qui a son propre lecteur — l'atelier, sa barre du morceau — le
    met à cette place tant qu'elle est affichée. Les deux répondent aux
    mêmes demandes de la barre : :meth:`set_tier`, :meth:`min_width`,
    :meth:`set_screen_width`.
    """

    #: Largeurs de l'écran : en deçà, le nom de la carte ne se lit plus.
    SCREEN_MIN = 170
    SCREEN_MAX = 300

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        rangee = QHBoxLayout(self)
        rangee.setContentsMargins(0, 0, 0, 0)
        rangee.setSpacing(10)
        self.pill = TransportPill(parent=self)
        self.display = OledDisplay(self)
        rangee.addWidget(self.pill)
        rangee.addWidget(self.display)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def set_tier(self, tier: int) -> None:
        """Le palier de la barre du haut : ce lecteur n'a que la largeur de
        son écran à céder."""

    def flash(self, message: str, ms: int | None = None) -> None:
        """Un message de l'application passe sur l'écran, quelques
        secondes."""
        self.display.flash(message, ms)

    def min_width(self) -> int:
        """Ce que le lecteur demande, son écran au plus étroit."""
        return (self.pill.sizeHint().width() + self.layout().spacing()
                + self.SCREEN_MIN)

    def set_screen_width(self, width: int) -> None:
        """Donne à l'écran la place qui reste, dans ses limites."""
        self.display.set_preferred_width(
            max(self.SCREEN_MIN, min(self.SCREEN_MAX, int(width))))


class LedStrip(QWidget):
    """Le filet lumineux sous la barre du haut, à la couleur de la page."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._couleur = PAD_AMBER
        self.setFixedHeight(3)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents,
                          True)

    def color(self) -> str:
        return self._couleur

    def set_color(self, color: str) -> None:
        if color and color != self._couleur:
            self._couleur = color
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            largeur = float(self.width())
            degrade = QLinearGradient(QPointF(0, 0), QPointF(largeur, 0))
            pleine = QColor(self._couleur)
            douce = QColor(self._couleur)
            douce.setAlphaF(0.25)
            degrade.setColorAt(0.0, pleine)
            degrade.setColorAt(0.55, pleine)
            degrade.setColorAt(1.0, douce)
            p.fillRect(QRectF(0, 0, largeur, 2), degrade)
            halo = QColor(self._couleur)
            halo.setAlphaF(0.22)
            p.fillRect(QRectF(0, 2, largeur, 1), halo)
            p.end()
        except Exception as exc:        # noqa: BLE001
            log.debug("filet non tracé : %s", exc)


class Backdrop(QWidget):
    """Le fond de la fenêtre : son ton, et une lueur à la couleur de la page
    affichée, en haut à droite — on la voit entre les surfaces d'une page.
    La fenêtre en fait son widget central, et lui dit la couleur de la page
    (:meth:`set_color`)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._couleur = PAD_AMBER

    def color(self) -> str:
        return self._couleur

    def set_color(self, color: str) -> None:
        if color and color != self._couleur:
            self._couleur = color
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            art.paint_backdrop(p, QRectF(self.rect()), PANEL_LO,
                               self._couleur)
            p.end()
        except Exception as exc:        # noqa: BLE001
            log.debug("fond de fenêtre non tracé : %s", exc)


class DropVeil(QWidget):
    """Le voile qui couvre la fenêtre pendant qu'on y glisse des fichiers.

    Le treillis du guide à la couleur du Deluge connecté, un grand pad
    allumé, et en clair ce que deviendra le dépôt : « dans la copie de
    travail, puis sur le Deluge par le câble USB ». Il ne prend aucun clic ;
    c'est la fenêtre qui reçoit le dépôt.
    """

    def __init__(self, parent: QWidget | None = None,
                 color: str = PAD_GREEN) -> None:
        super().__init__(parent)
        self._couleur = color
        self._detail = ""
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents,
                          True)
        self.hide()

    def detail(self) -> str:
        return self._detail

    def show_over(self, rect, detail: str) -> None:
        """Couvre ``rect`` et dit où partira le dépôt."""
        self._detail = str(detail or "")
        self.setGeometry(rect)
        self.raise_()
        self.show()
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            cadre = QRectF(self.rect())
            p.fillRect(cadre, QColor(10, 13, 18, 238))
            treillis = art.circuit(int(cadre.width()), int(cadre.height()),
                                   self._couleur, seed=1906,
                                   dpr=self.devicePixelRatioF(),
                                   density=0.30, fade=(0.0, 0.0))
            p.setOpacity(0.28)
            p.drawPixmap(0, 0, treillis)
            p.setOpacity(1.0)

            bord = cadre.adjusted(18, 18, -18, -18)
            stylo = QPen(QColor(self._couleur))
            stylo.setWidthF(2.0)
            stylo.setStyle(Qt.PenStyle.DashLine)
            p.setPen(stylo)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(bord, 22, 22)

            cote = 104.0
            centre = cadre.center()
            pad = QRectF(centre.x() - cote / 2, centre.y() - cote - 14,
                         cote, cote)
            art.paint_pad(p, pad, self._couleur, glow=0.55)
            encre = text_on(self._couleur)
            p.drawPixmap(pad.adjusted(26, 26, -26, -26).toRect(),
                         icons.icon("import", encre, 52).pixmap(52, 52))

            p.setPen(QColor(PAD_WHITE))
            p.setFont(_police(FONT_UI, 17, 700, 2.5, capitales=True))
            titre = QRectF(bord.left() + 24, pad.bottom() + 22,
                           bord.width() - 48, 34)
            p.drawText(titre, int(Qt.AlignmentFlag.AlignCenter),
                       tr("Déposez pour envoyer au Deluge"))
            p.setPen(QColor(GREY_LIGHT))
            p.setFont(_police(FONT_UI, 11))
            texte = QRectF(bord.left() + 40, titre.bottom() + 6,
                           bord.width() - 80, 60)
            p.drawText(texte, int(Qt.AlignmentFlag.AlignHCenter
                                  | Qt.AlignmentFlag.AlignTop
                                  | Qt.TextFlag.TextWordWrap),
                       self._detail + "\n" + tr("Le plan de l'envoi est "
                                                 "montré avant toute copie."))
            p.end()
        except Exception as exc:        # noqa: BLE001 - un décor ne casse rien
            log.debug("voile de dépôt non tracé : %s", exc)
