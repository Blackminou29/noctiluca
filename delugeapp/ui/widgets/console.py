# -*- coding: utf-8 -*-
"""Les pièces de la console du studio.

Le plan de travail des étapes Mixer et Masteriser (conception du chantier 2,
§6.1 et §6.2) : ce module donne les pièces, la page
(:mod:`delugeapp.ui.pages.atelier`) les assemble.

* :func:`fader_db`, :func:`fader_position` — la course d'un curseur : fine
  autour de 0 dB, le silence tout en bas ;
* :class:`Fader` — le curseur de niveau, en décibels ;
* :class:`MixKnob` — un bouton rotatif, avec son neutre et sa valeur en
  clair (l'encodeur doré des pages de sons, :class:`.knob.Knob`, compte en
  crans de la machine : il reste aux sons) ;
* :class:`LevelMeter` — deux barres : la crête, qui tient puis retombe, et
  le niveau moyen ;
* :class:`ConsoleStrip` — la tranche d'une piste : son nom, gauche-droite,
  l'envoi vers la réverbération du Deluge, le curseur, les vumètres, M et
  S ;
* :class:`OutputStrip` — la sortie ;
* :class:`StripPane` — le volet Tranche : la place de la piste choisie,
  puis les réglages de son instrument sur le Deluge, au cran de la
  machine ;
* :class:`DelugeMasterPane` — « Sur le Deluge » : le compresseur maître et
  la réverbération du morceau, au cran de la machine ;
* :class:`MixSpectrum` — ce que chaque piste occupe, du grave à l'aigu, et
  en ambre le recouvrement que relève le guide ;
* :class:`LoudnessMeter` — le niveau du morceau entier contre sa cible.

Comme le panneau du guide, ces pièces **demandent** : elles disent le geste
(leurs signaux), la page règle le mixage du projet et dit en retour ce qui
vaut (``set_…``). Montrer une valeur n'émet rien.
"""

from __future__ import annotations

import logging
import math
import time

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (QColor, QFontMetricsF, QLinearGradient, QPainter,
                         QPainterPath, QPen, QRadialGradient)
from PyQt6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel,
                             QSizePolicy, QVBoxLayout, QWidget)

from ...core import mixer, songmaster
from ...core import strip as strip_
from ...i18n import N_, decimal, tr
from ..theme import (BORDER, BORDER_HI, GOLD, GOLD_HI, GREY_LIGHT, INK,
                     PAD_AMBER, PAD_CYAN, PAD_GREEN, PAD_MINT, PAD_RED,
                     PAD_WHITE, SURFACE_EDGE, SURFACE_HI, SURFACE_LO, TEXT,
                     TEXT_DIM, TEXT_MUTED, TEXT_SOFT, mix, text_on)
from .common import RangeeSouple
from .studio import (FREE_LABEL, _alpha, _FlowButton, _font, _guide_button,
                     _paint_surface)

log = logging.getLogger(__name__)

__all__ = ["fader_db", "fader_position", "db_text", "Fader", "MixKnob",
           "LevelMeter", "ConsoleStrip", "OutputStrip", "StripPane",
           "DelugeMasterPane", "MixSpectrum", "LoudnessMeter",
           "KNOB_TRAVEL"]

#: Le fond d'une fente — curseur, vumètre, tracé : presque noir.
_SLOT = "#0B0E13"


# --------------------------------------------------------------------------- #
# La course d'un curseur
# --------------------------------------------------------------------------- #

#: ``(position, dB)`` : la course d'un curseur, par segments. Comme sur une
#: console, elle est fine là où l'on règle — dix décibels sur le quart de la
#: course sous 0 dB — et rapide vers le silence.
_FADER = ((0.03, mixer.GAIN_FLOOR), (0.25, -30.0), (0.50, -10.0),
          (0.75, 0.0), (1.0, mixer.GAIN_MAX))


def fader_db(position: float) -> float:
    """Le niveau, en dB, d'un curseur à ``position`` (0 en bas, 1 en haut) :
    0 dB aux trois quarts, +12 en haut ; tout en bas — sous trois pour cent
    de la course — le silence (:data:`.mixer.GAIN_FLOOR`)."""
    p = min(max(float(position), 0.0), 1.0)
    for (p0, d0), (p1, d1) in zip(_FADER, _FADER[1:]):
        if p0 < p <= p1:
            return d0 + (d1 - d0) * (p - p0) / (p1 - p0)
    return mixer.GAIN_FLOOR


def fader_position(db: float) -> float:
    """La position du curseur pour ``db`` : l'inverse de :func:`fader_db`.
    Le silence est tout en bas."""
    d = min(float(db), mixer.GAIN_MAX)
    for (p0, d0), (p1, d1) in zip(_FADER, _FADER[1:]):
        if d0 < d <= d1:
            return p0 + (p1 - p0) * (d - d0) / (d1 - d0)
    return 0.0


def db_text(db: float) -> str:
    """Un niveau en clair : « -6,2 dB », « +3,0 dB », « silence »."""
    if db <= mixer.GAIN_FLOOR:
        return tr("silence")
    value = 0.0 if abs(db) < 0.05 else float(db)
    return tr("%s dB") % (("+" if value > 0 else "") + decimal(value, 1))


def _percent(value: float) -> str:
    return tr("%d %%") % int(round(100.0 * float(value)))


def _pan_text(pan: float) -> str:
    """« centre », « à gauche 30 % », « à droite 30 % »."""
    amount = int(round(100.0 * abs(float(pan))))
    if amount == 0:
        return tr("centre")
    return (tr("à gauche %d %%") if pan < 0 else tr("à droite %d %%")) \
        % amount


def _send_text(send: float) -> str:
    """« éteint », « 35 % »."""
    return tr("éteint") if float(send) < 0.005 else _percent(send)


# --------------------------------------------------------------------------- #
# Le curseur
# --------------------------------------------------------------------------- #

class Fader(QWidget):
    """Un curseur de niveau, en décibels (:func:`fader_db`).

    On le tire — le geste part de là où l'on clique, la poignée ne saute
    pas —, Maj pour régler fin ; la molette et les flèches montent d'un
    demi-décibel, page haut et page bas de trois ; un double-clic le remet
    au neutre. :attr:`valueChanged` dit chaque niveau franchi,
    :attr:`pressed` et :attr:`released` le début et la fin d'un geste — la
    page en fait un seul pas de [Défaire]."""

    valueChanged = pyqtSignal(float)
    pressed = pyqtSignal()
    released = pyqtSignal()

    #: La poignée, et la marge au-dessus et au-dessous de sa course.
    CAP_W, CAP_H, MARGIN = 20.0, 11.0, 5.0
    STEP, PAGE, FINE = 0.5, 3.0, 0.1

    def __init__(self, color: str = GOLD, neutral: float = 0.0,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = color or GOLD
        self._neutral = float(neutral)
        self._value = float(neutral)
        self._drag: tuple[float, float] | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed,
                           QSizePolicy.Policy.Expanding)
        self.setToolTip(tr("Un niveau, en décibels : tirez le curseur (Maj "
                           "pour régler fin), ou la molette ; un double-clic "
                           "le remet au neutre"))

    # -- la valeur ---------------------------------------------------------- #

    def value(self) -> float:
        return self._value

    def neutral(self) -> float:
        return self._neutral

    def set_value(self, db: float, notify: bool = False) -> None:
        """Pose un niveau ; ne le dit (:attr:`valueChanged`) que si
        ``notify`` — et s'il a changé."""
        try:
            new = float(db)
        except (TypeError, ValueError):
            return
        new = mixer.GAIN_FLOOR if new <= mixer.GAIN_FLOOR \
            else round(min(new, mixer.GAIN_MAX), 1)
        if new == self._value:
            return
        self._value = new
        self.update()
        if notify:
            self.valueChanged.emit(new)

    def set_color(self, color: str) -> None:
        self._color = color or GOLD
        self.update()

    # -- la géométrie ------------------------------------------------------- #

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(26, 132)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(24, 46)

    def _ends(self) -> tuple[float, float]:
        """L'ordonnée du milieu de la poignée, tout en haut et tout en bas."""
        top = self.MARGIN + self.CAP_H / 2.0
        return top, max(top + 1.0, self.height() - top)

    def travel(self) -> float:
        """La course de la poignée, en pixels."""
        top, bottom = self._ends()
        return bottom - top

    def y_of(self, db: float) -> float:
        """L'ordonnée de la poignée pour ``db``."""
        top, bottom = self._ends()
        return bottom - fader_position(db) * (bottom - top)

    # -- les gestes --------------------------------------------------------- #

    def mousePressEvent(self, event) -> None:  # noqa: N802 - API Qt
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self._drag = (event.position().y(), fader_position(self._value))
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self.pressed.emit()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - API Qt
        if self._drag is None:
            return
        start, position = self._drag
        moved = (start - event.position().y()) / self.travel()
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            moved /= 4.0
        self.set_value(fader_db(position + moved), notify=True)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - API Qt
        if self._drag is not None:
            self._drag = None
            self.released.emit()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - API Qt
        self.set_value(self._neutral, notify=True)

    def wheelEvent(self, event) -> None:  # noqa: N802 - API Qt
        steps = event.angleDelta().y() / 120.0
        fine = event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        self.set_value(self._value + steps * (self.FINE if fine
                                              else self.STEP), notify=True)
        event.accept()

    def keyPressEvent(self, event) -> None:  # noqa: N802 - API Qt
        moves = {Qt.Key.Key_Up: self.STEP, Qt.Key.Key_Down: -self.STEP,
                 Qt.Key.Key_PageUp: self.PAGE,
                 Qt.Key.Key_PageDown: -self.PAGE}
        if event.key() in moves:
            self.set_value(self._value + moves[event.key()], notify=True)
        else:
            super().keyPressEvent(event)

    # -- le tracé ----------------------------------------------------------- #

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            top, bottom = self._ends()
            x = self.width() / 2.0
            live = self.isEnabled()
            # La fente, et ce qu'elle a de rempli sous la poignée.
            slot = QRectF(x - 3.0, top - 2.0, 6.0, bottom - top + 4.0)
            p.setPen(QPen(QColor(BORDER), 1.0))
            p.setBrush(QColor(_SLOT))
            p.drawRoundedRect(slot, 3.0, 3.0)
            y = self.y_of(self._value)
            if live and y < bottom:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(mix(_SLOT, self._color, 0.62)))
                p.drawRoundedRect(QRectF(x - 2.0, y, 4.0, bottom - y + 1.0),
                                  2.0, 2.0)
            # Le repère de 0 dB, de part et d'autre de la fente.
            zero = self.y_of(0.0)
            p.setPen(QPen(QColor(TEXT_MUTED if live else BORDER), 1.0))
            p.drawLine(QPointF(x - 9.0, zero), QPointF(x - 5.0, zero))
            p.drawLine(QPointF(x + 5.0, zero), QPointF(x + 9.0, zero))
            # La poignée : une touche claire, son trait au milieu.
            cap = QRectF(x - self.CAP_W / 2.0, y - self.CAP_H / 2.0,
                         self.CAP_W, self.CAP_H)
            body = QLinearGradient(cap.topLeft(), cap.bottomLeft())
            if live:
                body.setColorAt(0.0, QColor(PAD_WHITE))
                body.setColorAt(1.0, QColor(mix(GREY_LIGHT, INK, 0.25)))
            else:
                body.setColorAt(0.0, QColor(mix(SURFACE_HI, GREY_LIGHT, 0.25)))
                body.setColorAt(1.0, QColor(SURFACE_HI))
            p.setPen(QPen(QColor(GOLD_HI if self.hasFocus() and live
                                 else INK), 1.0))
            p.setBrush(body)
            p.drawRoundedRect(cap, 2.5, 2.5)
            p.setPen(QPen(QColor(INK if live else TEXT_MUTED), 1.2))
            p.drawLine(QPointF(cap.left() + 4.0, y),
                       QPointF(cap.right() - 4.0, y))
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("curseur non tracé : %s", exc)


# --------------------------------------------------------------------------- #
# Le bouton
# --------------------------------------------------------------------------- #

#: Les pixels à tirer pour parcourir toute la course d'un bouton.
KNOB_TRAVEL = 140.0
#: Sa course : 270 degrés, de 225° à −45°, comme un potentiomètre.
_KNOB_START, _KNOB_SWEEP = 225.0, 270.0


class MixKnob(QWidget):
    """Un bouton rotatif de la console : une valeur entre deux bornes, un
    neutre où le double-clic le ramène, et sa valeur en clair, que la page
    lui donne (:meth:`set_text`) — « -3,0 dB », « 120 Hz », « éteint ».

    On le tire vers le haut ou le bas (Maj pour régler fin) ; la molette et
    les flèches le font avancer d'un pas. ``log`` : sa course suit le
    rapport des valeurs — pour une fréquence. L'arc part du neutre : on voit
    d'un coup d'œil ce qui est réglé."""

    valueChanged = pyqtSignal(float)
    pressed = pyqtSignal()
    released = pyqtSignal()

    def __init__(self, label: str = "", minimum: float = 0.0,
                 maximum: float = 1.0, neutral: float = 0.0,
                 step: float = 0.0, log: bool = False, color: str = GOLD,
                 diameter: int = 34, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._label = str(label or "")
        self._text = ""
        self._help = ""
        self._reason = ""
        self._log = bool(log)
        self._color = color or GOLD
        self._diameter = max(14, int(diameter))
        self._min, self._max, self._neutral = 0.0, 1.0, 0.0
        self._step = 0.0
        self._value = 0.0
        self._drag: tuple[float, float] | None = None
        self.set_range(minimum, maximum, neutral, step)
        self._value = self._neutral
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self._tell()

    # -- la valeur ---------------------------------------------------------- #

    def minimum(self) -> float:
        return self._min

    def maximum(self) -> float:
        return self._max

    def neutral(self) -> float:
        return self._neutral

    def value(self) -> float:
        return self._value

    def label(self) -> str:
        return self._label

    def text(self) -> str:
        return self._text

    def set_range(self, minimum: float, maximum: float, neutral: float,
                  step: float = 0.0) -> None:
        """Les bornes, le neutre et le pas (à défaut, un quarantième de la
        course) ; la valeur est ramenée entre les bornes."""
        self._min = float(minimum)
        self._max = max(float(maximum), self._min + 1e-9)
        self._neutral = min(max(float(neutral), self._min), self._max)
        self._step = float(step) if step and step > 0 \
            else (self._max - self._min) / 40.0
        self._value = self._fit(self._value)
        self.update()

    def _fit(self, value: float) -> float:
        """``value`` ramenée entre les bornes, au pas près."""
        try:
            v = float(value)
        except (TypeError, ValueError):
            return self._neutral
        v = min(max(v, self._min), self._max)
        steps = round((v - self._min) / self._step)
        return round(min(self._max, self._min + steps * self._step), 9)

    def set_value(self, value: float, notify: bool = False) -> None:
        """Pose une valeur ; ne la dit que si ``notify`` — et si elle a
        changé."""
        new = self._fit(value)
        if new == self._value:
            return
        self._value = new
        self.update()
        if notify:
            self.valueChanged.emit(new)

    def set_text(self, text: str) -> None:
        """La valeur en clair, écrite sous le bouton et dans son
        infobulle."""
        self._text = str(text or "")
        self._tell()
        self.update()

    def set_help(self, text: str) -> None:
        """Ce que règle le bouton, pour son infobulle."""
        self._help = str(text or "")
        self._tell()

    def set_label(self, text: str) -> None:
        """Le nom du bouton, écrit au-dessus de lui."""
        self._label = str(text or "")
        self._tell()
        self.update()

    def set_locked(self, reason: str) -> None:
        """Le bouton ne se règle pas, et son infobulle dit pourquoi ;
        ``""`` le rend."""
        self._reason = str(reason or "")
        self.setEnabled(not self._reason)
        self._tell()
        self.update()

    def set_color(self, color: str) -> None:
        self._color = color or GOLD
        self.update()

    def _tell(self) -> None:
        head = " : ".join(part for part in (self._label, self._text) if part)
        tail = self._reason or self._help
        self.setToolTip(" — ".join(part for part in (head, tail) if part))

    # -- la course ---------------------------------------------------------- #

    def _ratio(self, value: float) -> float:
        """La place de ``value`` dans la course, de 0 à 1."""
        if self._log and self._min > 0:
            return math.log(value / self._min) / math.log(self._max
                                                          / self._min)
        return (value - self._min) / (self._max - self._min)

    def _at(self, ratio: float) -> float:
        """La valeur à ``ratio`` de la course — hors des bornes au-delà :
        :meth:`_fit` l'y ramène."""
        if self._log and self._min > 0:
            return self._min * (self._max / self._min) ** ratio
        return self._min + ratio * (self._max - self._min)

    # -- les gestes --------------------------------------------------------- #

    def mousePressEvent(self, event) -> None:  # noqa: N802 - API Qt
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self._drag = (event.position().y(), self._ratio(self._value))
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        self.pressed.emit()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - API Qt
        if self._drag is None:
            return
        start, ratio = self._drag
        moved = (start - event.position().y()) / KNOB_TRAVEL
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            moved /= 4.0
        self.set_value(self._at(ratio + moved), notify=True)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - API Qt
        if self._drag is not None:
            self._drag = None
            self.released.emit()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - API Qt
        self.set_value(self._neutral, notify=True)

    def wheelEvent(self, event) -> None:  # noqa: N802 - API Qt
        steps = int(event.angleDelta().y() / 120.0)
        self.set_value(self._value + steps * self._step, notify=True)
        event.accept()

    def keyPressEvent(self, event) -> None:  # noqa: N802 - API Qt
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Right):
            self.set_value(self._value + self._step, notify=True)
        elif event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Left):
            self.set_value(self._value - self._step, notify=True)
        else:
            super().keyPressEvent(event)

    # -- la géométrie, le tracé --------------------------------------------- #

    def _lines(self) -> tuple[float, float]:
        """La hauteur de la ligne du nom, et de celle de la valeur."""
        return (13.0 if self._label else 0.0,
                13.0 if self._label else 0.0)

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        above, below = self._lines()
        wide = self._diameter + (26 if self._label else 4)
        return QSize(int(wide), int(self._diameter + above + below + 6))

    minimumSizeHint = sizeHint

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            above, below = self._lines()
            live = self.isEnabled()
            size = float(self._diameter)
            dial = QRectF((self.width() - size) / 2.0, above + 3.0, size,
                          size)
            if self._label:
                p.setFont(_font(7.5, 600))
                p.setPen(QColor(TEXT_SOFT if live else TEXT_MUTED))
                p.drawText(QRectF(0, 0, self.width(), above),
                           Qt.AlignmentFlag.AlignCenter, self._label)
                p.setFont(_font(7.5, 500))
                p.setPen(QColor(TEXT_DIM if live else TEXT_MUTED))
                p.drawText(QRectF(0, dial.bottom() + 2.0, self.width(),
                                  below), Qt.AlignmentFlag.AlignCenter,
                           self._text)
            thick = max(2.0, size * 0.11)
            track = dial.adjusted(thick / 2.0, thick / 2.0, -thick / 2.0,
                                  -thick / 2.0)
            pen = QPen(QColor(mix(SURFACE_LO, BORDER, 0.8)), thick)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(track, int(_KNOB_START * 16), int(-_KNOB_SWEEP * 16))
            # L'arc de ce qui est réglé : du neutre à la valeur.
            here, rest = self._ratio(self._value), self._ratio(self._neutral)
            if live and abs(here - rest) > 1e-6:
                pen.setColor(QColor(self._color))
                p.setPen(pen)
                p.drawArc(track,
                          int((_KNOB_START - _KNOB_SWEEP * rest) * 16),
                          int(-_KNOB_SWEEP * (here - rest) * 16))
            body = dial.adjusted(thick + 1.0, thick + 1.0, -thick - 1.0,
                                 -thick - 1.0)
            shade = QRadialGradient(
                QPointF(body.left() + body.width() * 0.36,
                        body.top() + body.height() * 0.30), body.width())
            shade.setColorAt(0.0, QColor(mix(SURFACE_HI, GREY_LIGHT, 0.22)))
            shade.setColorAt(1.0, QColor(SURFACE_LO))
            p.setPen(QPen(QColor(GOLD_HI if self.hasFocus() and live
                                 else BORDER_HI), 1.0))
            p.setBrush(shade)
            p.drawEllipse(body)
            angle = math.radians(_KNOB_START - _KNOB_SWEEP * here)
            centre, reach = body.center(), body.width() / 2.0
            p.setPen(QPen(QColor(GOLD_HI if live else TEXT_MUTED),
                          max(1.4, size * 0.07), cap=Qt.PenCapStyle.RoundCap))
            p.drawLine(
                QPointF(centre.x() + math.cos(angle) * reach * 0.30,
                        centre.y() - math.sin(angle) * reach * 0.30),
                QPointF(centre.x() + math.cos(angle) * reach * 0.86,
                        centre.y() - math.sin(angle) * reach * 0.86))
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("bouton non tracé : %s", exc)


# --------------------------------------------------------------------------- #
# Les vumètres
# --------------------------------------------------------------------------- #

class LevelMeter(QWidget):
    """Deux barres : à gauche la **crête**, surmontée d'un trait qui tient
    une seconde puis retombe de vingt décibels par seconde ; à droite le
    **niveau moyen**. Leur échelle est celle du curseur (:func:`fader_db`) :
    0 dB aux trois quarts. Le vert en bas, l'ambre sous 0 dB, le rouge
    au-dessus — la couleur dit la hauteur."""

    HOLD_SECONDS = 1.0
    FALL_DB = 20.0
    #: Jusqu'où va le vert, puis l'ambre (dB), à défaut d'autres zones.
    ZONES = (-12.0, 0.0)

    def __init__(self, parent: QWidget | None = None, clock=None,
                 zones: tuple[float, float] | None = None) -> None:
        super().__init__(parent)
        self._clock = clock or time.monotonic
        self._zones = tuple(zones) if zones is not None else self.ZONES
        self._peak = self._rms = self._hold = mixer.FLOOR
        self._hold_time = 0.0
        self.setSizePolicy(QSizePolicy.Policy.Fixed,
                           QSizePolicy.Policy.Expanding)

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(14, 132)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(12, 46)

    def levels(self) -> tuple[float, float]:
        """``(crête, niveau moyen)`` du moment, en dB."""
        return self._peak, self._rms

    def held(self) -> float:
        """Le trait de crête : la plus haute crête récente, tenue une
        seconde puis retombant — jamais sous le niveau qui joue."""
        age = self._clock() - self._hold_time
        fallen = self._hold - self.FALL_DB * max(0.0, age - self.HOLD_SECONDS)
        return max(fallen, self._peak, mixer.FLOOR)

    def set_levels(self, peak_db: float, rms_db: float) -> None:
        peak = max(float(peak_db), mixer.FLOOR)
        self._rms = max(float(rms_db), mixer.FLOOR)
        self._peak = peak
        if peak >= self.held():
            self._hold, self._hold_time = peak, self._clock()
        self.update()

    def reset(self) -> None:
        """Plus rien ne joue."""
        self._peak = self._rms = self._hold = mixer.FLOOR
        self.update()

    # -- la géométrie ------------------------------------------------------- #

    def _ends(self) -> tuple[float, float]:
        return 3.0, max(4.0, self.height() - 3.0)

    def y_of(self, db: float) -> float:
        """L'ordonnée de ``db`` sur les barres."""
        top, bottom = self._ends()
        return bottom - fader_position(db) * (bottom - top)

    def _bar(self, index: int) -> QRectF:
        top, bottom = self._ends()
        gap = 2.0
        wide = max(3.0, (self.width() - gap - 2.0) / 2.0)
        left = 1.0 + index * (wide + gap)
        return QRectF(left, top, wide, bottom - top)

    def bar_x(self, index: int) -> float:
        """Le milieu de la barre ``index`` (0 : la crête ; 1 : le moyen)."""
        return self._bar(index).center().x()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            top, bottom = self._ends()
            green, amber = (self.y_of(z) for z in self._zones)
            for index, level in enumerate((self._peak, self._rms)):
                bar = self._bar(index)
                p.fillRect(bar, QColor(_SLOT))
                level_y = max(top, self.y_of(level))
                # Trois segments à hauteur fixe, découpés au niveau.
                for colour, high, low in ((PAD_GREEN, green, bottom),
                                          (PAD_AMBER, amber, green),
                                          (PAD_RED, top, amber)):
                    start = max(high, level_y)
                    if start < low and level > mixer.FLOOR:
                        p.fillRect(QRectF(bar.left(), start, bar.width(),
                                          low - start), QColor(colour))
            held = self.held()
            if held > mixer.FLOOR:
                bar = self._bar(0)
                y = max(top, self.y_of(held))
                colour = PAD_GREEN if held <= self._zones[0] else (
                    PAD_AMBER if held <= self._zones[1] else PAD_RED)
                p.fillRect(QRectF(bar.left(), y - 1.0, bar.width(), 2.0),
                           QColor(mix(colour, PAD_WHITE, 0.35)))
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("vumètre non tracé : %s", exc)


# --------------------------------------------------------------------------- #
# Les tranches
# --------------------------------------------------------------------------- #

def _chip_qss(color: str) -> str:
    """La feuille de l'étiquette d'une tranche : le nom de la piste sur sa
    couleur, comme sur la grille du morceau."""
    ink = text_on(color)
    # Un pixel de marge de chaque côté, pas trois : « Arpeggio » s'abrégeait
    # en « Arpeg… » pour trois pixels (vu en PNG, en anglais).
    return (
        "QPushButton { font-size: 8pt; font-weight: 700; padding: 1px 1px;"
        " border-radius: 4px; min-height: 14px; background-color: %s;"
        " color: %s; border: 1px solid %s; }"
        "QPushButton:hover { background-color: %s; }"
        "QPushButton:pressed { background-color: %s; }"
        % (color, ink, color, mix(color, "#FFFFFF", 0.18),
           mix(color, "#000000", 0.15)))


_VALUE_QSS = "font-size: 7.5pt; color: %s;" % TEXT_SOFT


class _Strip(QFrame):
    """Ce que toutes les tranches ont : une étiquette qu'on clique, un
    curseur, des vumètres, une ligne de texte sous eux."""

    #: Étroite : cinq pistes, deux retours et la sortie tiennent à côté du
    #: volet dans une fenêtre de 1 440 px, guide ouvert (mesuré : 470 px).
    LARGEUR = 62
    #: La hauteur d'une tranche serrée : étiquette, curseur, M et S.
    HAUTEUR_SERREE = 132
    #: Les zones de ses vumètres : vert jusqu'à 0 dB, ambre au-dessus —
    #: jamais de rouge. Une piste dépasse 0 dB sans que rien n'écrête : la
    #: marge est à la sortie, et c'est là seulement que le rouge alarme.
    ZONES = (0.0, mixer.GAIN_MAX + 1.0)

    def __init__(self, name: str, color: str, tip: str, free: bool,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._name = str(name or "")
        self._color = color or GOLD
        self._chosen = False
        self.setFixedWidth(self.LARGEUR)
        self._column = QVBoxLayout(self)
        self._column.setContentsMargins(4, 6, 4, 6)
        self._column.setSpacing(4)

        self.name_label = _FlowButton(self._name)
        self.name_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.name_label.setStyleSheet(_chip_qss(self._color))
        self.name_label.setToolTip("%s — %s" % (self._name, tip))
        self.name_label.setProperty(FREE_LABEL, bool(free))
        self._column.addWidget(self.name_label)

        self._knobs = QWidget(self)
        self._knob_row = QHBoxLayout(self._knobs)
        self._knob_row.setContentsMargins(0, 0, 0, 0)
        self._knob_row.setSpacing(2)
        self._column.addWidget(self._knobs, 0, Qt.AlignmentFlag.AlignHCenter)

        middle = QHBoxLayout()
        middle.setContentsMargins(0, 0, 0, 0)
        middle.setSpacing(5)
        middle.addStretch(1)
        self.fader = Fader(self._color)
        self.meter = LevelMeter(zones=self.ZONES)
        middle.addWidget(self.fader)
        middle.addWidget(self.meter)
        middle.addStretch(1)
        self._column.addLayout(middle, 1)

        self._value = QLabel("", self)
        self._value.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self._value.setSizePolicy(QSizePolicy.Policy.Ignored,
                                  QSizePolicy.Policy.Fixed)
        self._value.setStyleSheet(_VALUE_QSS)
        self._column.addWidget(self._value)

    def name(self) -> str:
        return self._name

    def color(self) -> str:
        return self._color

    def shown_name(self) -> str:
        """Le nom tel que l'étiquette le montre : abrégé s'il est long."""
        return self.name_label.shown_text()

    def chosen(self) -> bool:
        return self._chosen

    def set_chosen(self, chosen: bool) -> None:
        """La page dit quelle tranche est choisie : son cadre s'allume."""
        self._chosen = bool(chosen)
        self.update()

    def set_compact(self, compact: bool) -> None:
        """Serrée, la tranche perd ses deux boutons : il lui reste
        l'étiquette, le curseur, les vumètres, le niveau en clair et ses
        touches."""
        self._knobs.setVisible(not compact and self._knob_row.count() > 0)
        self.updateGeometry()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            _paint_surface(p, QRectF(self.rect()), SURFACE_HI, radius=10)
            if self._chosen:
                p.setPen(QPen(_alpha(self._color, 0.9), 1.4))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(QRectF(self.rect()).adjusted(
                    1.0, 1.0, -1.0, -1.0), 9.0, 9.0)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("tranche non tracée : %s", exc)


class ConsoleStrip(_Strip):
    """La tranche d'une piste : son nom — un clic la choisit, et ouvre ses
    autres réglages —, deux boutons (gauche-droite, envoi vers la
    réverbération), le curseur de niveau et ses vumètres, M et S.

    Elle demande : :attr:`gainChanged`, :attr:`panChanged`,
    :attr:`sendChanged` portent la piste et la valeur ; :attr:`muteToggled`,
    :attr:`soloToggled` et :attr:`selected`, la piste. La page dit ensuite
    ce qui vaut (:meth:`set_strip`, :meth:`set_listening`,
    :meth:`set_chosen`, :meth:`set_meters`)."""

    gainChanged = pyqtSignal(int, float)        # piste (uid), dB
    panChanged = pyqtSignal(int, float)         # −1 à +1
    #: L'envoi vers la réverbération de la machine, au cran ; ``None`` :
    #: ce que le son porte.
    sendChanged = pyqtSignal(int, object)
    muteToggled = pyqtSignal(int)
    soloToggled = pyqtSignal(int)
    selected = pyqtSignal(int)

    def __init__(self, uid: int, name: str, color: str = GOLD,
                 parent: QWidget | None = None) -> None:
        super().__init__(name, color,
                         tr("un clic choisit la piste et montre tous les "
                            "réglages de sa tranche"), True, parent)
        self.uid = int(uid)
        self._muted = False
        self._solo = False
        self.name_label.clicked.connect(
            lambda _c=False: self.selected.emit(self.uid))

        self.pan_knob = MixKnob(minimum=-1.0, maximum=1.0, neutral=0.0,
                                step=0.05, diameter=22)
        self.pan_knob.set_help(tr("La place de la piste, de gauche à "
                                  "droite ; un double-clic la recentre"))
        self.send_knob = MixKnob(minimum=0, maximum=50, neutral=0,
                                 step=1.0, color=PAD_CYAN, diameter=22)
        self.send_knob.set_help(tr("Ce que le son envoie à la réverbération "
                                   "du morceau, au cran du Deluge ; un "
                                   "double-clic rend ce que le son porte"))
        self._target = None
        self._carried = 0
        self._showing = False
        for knob in (self.pan_knob, self.send_knob):
            self._knob_row.addWidget(knob)
        self.pan_knob.valueChanged.connect(self._panned)
        self.send_knob.valueChanged.connect(self._sent)

        self.fader.setToolTip(tr("Le niveau de la piste dans le mélange, en "
                                 "décibels : tirez le curseur (Maj pour "
                                 "régler fin), ou la molette ; un double-clic "
                                 "le remet à 0 dB. Il vaut sur l'ordinateur "
                                 "— et sur le Deluge si vous y reportez le "
                                 "mixage en écrivant le morceau"))
        self.fader.valueChanged.connect(self._faded)

        keys = QHBoxLayout()
        keys.setContentsMargins(0, 0, 0, 0)
        keys.setSpacing(4)
        self.mute_button = _guide_button(
            "M", tr("Muette : fait taire la piste à l'écoute de "
                    "l'ordinateur ; un second clic la rend. Le morceau écrit "
                    "garde toutes ses pistes"))
        self.solo_button = _guide_button(
            "S", tr("Seule : n'écoute que cette piste ; un second clic rend "
                    "les autres. Pour l'oreille seulement"))
        for button, signal in ((self.mute_button, self.muteToggled),
                               (self.solo_button, self.soloToggled)):
            button.setCheckable(True)
            # Une lettre : la touche n'a pas besoin des marges d'un bouton.
            button.setStyleSheet(button.styleSheet()
                                 + "QPushButton { padding: 4px 0px; }")
            button.setFixedWidth(25)
            button.clicked.connect(lambda _c=False, s=signal: self._asked(s))
            keys.addWidget(button)
        self._column.addLayout(keys)
        self.set_strip(mixer.Strip())

    # -- le mixage ---------------------------------------------------------- #

    def set_strip(self, strip, target=None) -> None:
        """Montre les réglages d'une tranche (:class:`.mixer.Strip`) d'une
        piste dont ``target`` est le son ou le kit — ``None`` pour une piste
        qui ne sonne pas sur le Deluge —, sans rien demander à la page."""
        self._showing = True
        try:
            self.fader.set_value(strip.gain)
            self.pan_knob.set_value(strip.pan)
            self._target = target
            if target is None:
                self._carried = 0
                self.send_knob.set_range(0, 50, 0, 1.0)
                self.send_knob.set_value(0)
                self.send_knob.set_locked(tr(
                    "Sur l'ordinateur seulement : cette piste ne sonne pas "
                    "sur le Deluge"))
            else:
                settings = getattr(strip, "deluge", None) \
                    or mixer.DelugeStrip()
                self._carried = strip_.carried(target, "reverb")
                self.send_knob.set_locked("")
                self.send_knob.set_range(0, 50, self._carried, 1.0)
                self.send_knob.set_value(strip_.shown(target, settings,
                                                      "reverb"))
            self._describe()
        finally:
            self._showing = False

    def gain_text(self) -> str:
        return self._value.text()

    def _describe(self) -> None:
        self._value.setText(db_text(self.fader.value()))
        self.pan_knob.set_text(_pan_text(self.pan_knob.value()))
        level = int(round(self.send_knob.value()))
        self.send_knob.set_text("" if self._target is None else machine_text(
            "reverb", level, strip_.describe(
                self._target, mixer.DelugeStrip(reverb=level), "reverb")))

    def _faded(self, db: float) -> None:
        self._describe()
        self.gainChanged.emit(self.uid, float(db))

    def _panned(self, pan: float) -> None:
        self._describe()
        self.panChanged.emit(self.uid, float(pan))

    def _sent(self, send: float) -> None:
        self._describe()
        if self._showing:
            return
        level = int(round(send))
        self.sendChanged.emit(self.uid, None if level == self._carried
                              else level)

    def set_meters(self, peak_db: float, rms_db: float) -> None:
        self.meter.set_levels(peak_db, rms_db)

    # -- ce qui s'entend ---------------------------------------------------- #

    def set_listening(self, muted: bool = False, solo: bool = False) -> None:
        self._muted, self._solo = bool(muted), bool(solo)
        self.mute_button.setChecked(self._muted)
        self.solo_button.setChecked(self._solo)

    def _asked(self, signal) -> None:
        # Le clic a coché la touche de lui-même : la page dira ce qui
        # s'entend, une fois la piste coupée ou isolée.
        self.mute_button.setChecked(self._muted)
        self.solo_button.setChecked(self._solo)
        signal.emit(self.uid)


class OutputStrip(_Strip):
    """La sortie : la **marge** — ce qu'on retire ou ajoute au mélange avant
    tout le reste —, les vumètres, le niveau en LUFS de ce qui joue, et ce
    que retient le limiteur quand il travaille."""

    gainChanged = pyqtSignal(float)             # la marge, dB

    #: Plus large que les autres : elle écrit « limiteur -1,8 dB ».
    LARGEUR = 72
    #: À la sortie, le rouge veut dire quelque chose : la pleine échelle.
    ZONES = (-6.0, 0.0)

    def __init__(self, parent: QWidget | None = None) -> None:
        # « Master », pas « Sortie » : c'est le nom d'une section du morceau.
        super().__init__(tr("Master"), GOLD_HI,
                         tr("la sortie du mélange : sa marge, son niveau"),
                         False, parent)
        self._knobs.setVisible(False)
        self.fader.setToolTip(tr("La marge : baisse ou monte tout le "
                                 "mélange avant la sortie. Un morceau "
                                 "composé ici part avec douze décibels de "
                                 "marge ; un double-clic la remet à 0 dB"))
        self.fader.valueChanged.connect(self._faded)
        self._loudness = QLabel("", self)
        self._limiter = QLabel("", self)
        for label, style in ((self._loudness,
                              "font-size: 7.5pt; font-weight: 700;"
                              " color: %s;" % TEXT),
                             (self._limiter,
                              "font-size: 7pt; color: %s;" % PAD_AMBER)):
            label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
            label.setSizePolicy(QSizePolicy.Policy.Ignored,
                                QSizePolicy.Policy.Fixed)
            label.setStyleSheet(style)
            self._column.addWidget(label)
        self._value.setText(db_text(self.fader.value()))
        self.set_loudness(None)

    def set_gain(self, db: float) -> None:
        self.fader.set_value(db)
        self._value.setText(db_text(self.fader.value()))

    def gain_text(self) -> str:
        return self._value.text()

    def _faded(self, db: float) -> None:
        self._value.setText(db_text(db))
        self.gainChanged.emit(float(db))

    def set_meters(self, peak_db: float, rms_db: float) -> None:
        self.meter.set_levels(peak_db, rms_db)

    def set_loudness(self, lufs) -> None:
        """Le niveau court de ce qui joue ; ``None`` ou −∞ : rien ne joue,
        et aucun chiffre ne s'affiche."""
        known = lufs is not None and math.isfinite(float(lufs))
        self._loudness.setText(
            tr("%s LUFS") % (decimal(float(lufs), 1) if known else "—"))

    def loudness_text(self) -> str:
        return self._loudness.text()

    def set_limiter(self, reduction_db: float) -> None:
        """Ce que le limiteur retient, en dB (positif) ; au repos, rien ne
        s'écrit."""
        held = abs(float(reduction_db or 0.0))
        # Au-delà de dix décibels, sans décimale : la ligne tient dans la
        # tranche.
        self._limiter.setText(
            tr("limiteur -%s dB") % decimal(held, 1 if held < 9.95 else 0)
            if held >= 0.05 else "")

    def limiter_text(self) -> str:
        return self._limiter.text()


# --------------------------------------------------------------------------- #
# Le volet Tranche
# --------------------------------------------------------------------------- #

#: Les boutons du volet : ``clé, libellé, minimum, maximum, couleur, ce
#: qu'il règle``. Hors la place — celle du moteur, de −1 à +1 —, chaque clé
#: est un réglage de la machine (:class:`.mixer.DelugeStrip`), au cran du
#: Deluge (:mod:`.strip`).
_PANE_KNOBS = (
    ("pan", N_("Place"), -1.0, 1.0, GOLD,
     N_("La place de la piste, de gauche à droite ; un double-clic la "
        "recentre")),
    ("hpf", N_("Passe-haut"), 0, 50, GOLD,
     N_("Le passe-haut du son sur le Deluge, au cran de la machine : il "
        "retire le grave sous sa coupure, pour laisser la place à la basse "
        "et à la grosse caisse ; 0 l'éteint")),
    ("bass", N_("Grave"), -25, 25, GOLD,
     N_("Le grave de l'égaliseur du son sur le Deluge, de −25 à +25 : plus "
        "de corps, ou moins ; 0 n'y touche pas")),
    ("treble", N_("Aigu"), -25, 25, GOLD,
     N_("L'aigu de l'égaliseur du son sur le Deluge, de −25 à +25 : plus "
        "d'air, ou moins ; 0 n'y touche pas")),
    ("comp", N_("Compress."), 0, 50, GOLD,
     N_("Le seuil du compresseur du son sur le Deluge : 0 l'éteint ; plus "
        "haut, il retient davantage ses notes fortes")),
    ("duck", N_("Pompe"), 0, 50, PAD_AMBER,
     N_("La pompe du sidechain sur le Deluge : la piste baisse à chaque coup "
        "de la grosse caisse, et remonte entre deux ; 0 l'éteint")),
    ("reverb", N_("Réverb."), 0, 50, PAD_CYAN,
     N_("Ce que le son envoie à la réverbération du morceau, sur le Deluge "
        "comme à l'écoute ; 0 l'éteint")),
    ("echo", N_("Écho"), 0, 50, PAD_MINT,
     N_("La quantité d'écho du son sur le Deluge — ce que chaque répétition "
        "garde de la précédente ; 0 l'éteint")),
    ("bass_freq", N_("Fréq. grave"), -25, 25, GOLD,
     N_("Où agit le bouton Grave : plus bas ou plus haut que ses 200 Hz")),
    ("treble_freq", N_("Fréq. aigu"), -25, 25, GOLD,
     N_("Où agit le bouton Aigu : plus bas ou plus haut que ses 2,8 kHz")),
    ("comp_ratio", N_("Taux"), 0, 127, GOLD,
     N_("De combien le compresseur du son retient ce qui passe son seuil")),
    ("comp_attack", N_("Attaque"), 0, 127, GOLD,
     N_("Le temps que met le compresseur du son à retenir")),
    ("comp_release", N_("Relâche"), 0, 127, GOLD,
     N_("Le temps que met le compresseur du son à rendre")),
    ("echo_time", N_("Temps"), 1, 9, PAD_MINT,
     N_("Le temps entre deux répétitions de l'écho, calé sur le tempo")),
)

#: Ce qui se lit au cran nu (« 12 »), et ce qui se lit dans son unité.
_BARE = ("comp", "duck", "reverb", "echo")
_UNITS = ("comp_ratio", "comp_attack", "comp_release", "echo_time")


def _place_text(pan: float) -> str:
    """« centre », « G 30 % », « D 30 % » : la place, en peu de lettres."""
    amount = int(round(100.0 * abs(float(pan))))
    if amount == 0:
        return tr("centre")
    return (tr("G %d %%") if pan < 0 else tr("D %d %%")) % amount


def machine_text(key: str, level: int, meaning: str) -> str:
    """Ce qui s'écrit sous un bouton de la machine : le cran, et ce qu'il
    veut dire quand il tient sous le bouton — « 12 », « éteinte »,
    « 25 · 805 Hz », « +3 · +1,9 dB », « 4 : 1 »."""
    meaning = str(meaning or "").replace("≈ ", "")
    if key in _UNITS:
        return meaning or str(level)
    if key in _BARE:
        return meaning or str(level)
    if key == "hpf":
        return meaning if level <= 0 else "%d · %s" % (level, meaning)
    if not level and key in ("bass", "treble"):
        return meaning
    sign = "%+d" % level if level else "0"
    return "%s · %s" % (sign, meaning) if meaning else sign


def _pane_title_qss(color: str) -> str:
    """La feuille du titre du volet : le nom de ce qu'on règle, sur sa
    couleur — ou sur le fond du volet quand rien n'est choisi."""
    return ("QLabel { font-size: 8.5pt; font-weight: 700; padding: 2px 8px;"
            " border-radius: 4px; background-color: %s; color: %s; }"
            % ((color, text_on(color)) if color else (SURFACE_LO, TEXT_SOFT)))


class StripPane(QWidget):
    """Le volet Tranche : la place de la piste choisie, et les réglages de
    la machine qu'elle règle — passe-haut, égaliseur, compresseur, pompe,
    envois —, au cran du Deluge. Tant qu'on n'y touche pas, chaque bouton
    montre ce que le son porte ; son arc part de là.

    Il demande : :attr:`changed` porte la clé et sa valeur — un flottant
    pour la place, un cran pour un réglage de la machine, ``None`` quand le
    bouton revient à ce que le son porte ; :attr:`pressed` et
    :attr:`released`, le début et la fin d'un geste de souris. La page dit
    ce qui vaut (:meth:`set_subject`, :meth:`set_values`)."""

    changed = pyqtSignal(str, object)           # clé, valeur
    pressed = pyqtSignal()
    released = pyqtSignal()

    #: La place, puis les réglages de la machine (:mod:`.strip`).
    MACHINE_KEYS = strip_.KEYS + strip_.ADVANCED
    STRIP_KEYS = ("pan",) + MACHINE_KEYS
    ADVANCED = frozenset(strip_.ADVANCED)
    #: La largeur qui range les boutons d'une piste par rangées de cinq.
    LARGEUR = 290

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._subject = ""
        self._advanced = False
        self._target = None
        self._carried: dict[str, int] = {}
        self._showing = False
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(6)
        self.title_label = QLabel("", self)
        column.addWidget(self.title_label, 0, Qt.AlignmentFlag.AlignLeft)
        self.hint_label = QLabel("", self)
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("font-size: 8.5pt; color: %s;"
                                      % TEXT_SOFT)
        column.addWidget(self.hint_label)
        self.busy_label = QLabel(tr("La piste se recalcule : le réglage "
                                    "s'entend dans un instant."), self)
        self.busy_label.setWordWrap(True)
        self.busy_label.setStyleSheet("font-size: 8.5pt; color: %s;"
                                      % PAD_AMBER)
        self.busy_label.setVisible(False)
        column.addWidget(self.busy_label)
        host = QWidget(self)
        # Cinq boutons par rangée, même dans un volet plus large : ils ne
        # changent pas de place quand la fenêtre change de taille.
        host.setMaximumWidth(self.LARGEUR)
        self._flow = RangeeSouple(host, espacement=4)
        #: Les boutons, par clé.
        self.knobs: dict[str, MixKnob] = {}
        for key, label, low, high, color, help_ in _PANE_KNOBS:
            step = 0.05 if key == "pan" else 1.0
            neutral = 0.0 if key == "pan" else float(low)
            knob = MixKnob(tr(label), low, high, neutral, step, False, color,
                           diameter=28, parent=host)
            knob.set_help(tr(help_))
            knob.valueChanged.connect(lambda _v, k=key: self._turned(k))
            knob.pressed.connect(self.pressed)
            knob.released.connect(self.released)
            self._flow.addWidget(knob)
            self.knobs[key] = knob
        column.addWidget(host)
        column.addStretch(1)
        self.set_subject("", "")
        self.set_values(mixer.Strip(), None)

    # -- ce que le volet montre --------------------------------------------- #

    def subject(self) -> str:
        return self._subject

    def set_subject(self, kind: str, title: str, color: str = "",
                    hint: str = "") -> None:
        """Ce que le volet règle : ``"strip"`` — une piste qui sonne sur le
        Deluge —, ``"computer"`` — une piste MIDI ou CV, qui n'a que sa
        place —, ``""`` — rien n'est choisi. ``title`` s'écrit en tête, sur
        ``color`` ; ``hint`` est un mot d'explication, dessous."""
        self._subject = str(kind or "")
        self.title_label.setText(str(title or ""))
        self.title_label.setStyleSheet(_pane_title_qss(color))
        self.hint_label.setText(str(hint or ""))
        self.hint_label.setVisible(bool(hint))
        self._arrange()

    def set_advanced(self, advanced: bool) -> None:
        """Le mode avancé montre les fréquences de l'égaliseur, les
        réglages du compresseur et le temps de l'écho."""
        self._advanced = bool(advanced)
        self._arrange()

    def set_busy(self, busy: bool) -> None:
        """La piste se recalcule après un réglage : le volet le dit."""
        self.busy_label.setVisible(bool(busy))

    def _arrange(self) -> None:
        keys = {"strip": self.STRIP_KEYS, "computer": ("pan",)}.get(
            self._subject, ())
        for key, knob in self.knobs.items():
            knob.setVisible(key in keys and (self._advanced
                                             or key not in self.ADVANCED))

    def shown_keys(self) -> list[str]:
        """Les clés dont le bouton est montré, dans l'ordre."""
        return [key for key, knob in self.knobs.items()
                if not knob.isHidden()]

    def set_duck_locked(self, reason: str) -> None:
        """La pompe ne se règle pas, et son infobulle dit pourquoi ;
        ``""`` la rend."""
        self.knobs["duck"].set_locked(reason)

    # -- les valeurs -------------------------------------------------------- #

    def set_values(self, strip, target) -> None:
        """Montre la tranche ``strip`` (:class:`.mixer.Strip`) d'une piste
        dont ``target`` est le son ou le kit — ``None`` pour une piste qui
        ne sonne pas sur le Deluge —, sans rien demander."""
        self._target = target
        settings = getattr(strip, "deluge", None) or mixer.DelugeStrip()
        self._showing = True
        try:
            self.knobs["pan"].set_value(float(strip.pan))
            self._describe("pan")
            for key in self.MACHINE_KEYS:
                knob = self.knobs[key]
                if target is None:
                    self._carried[key] = int(knob.minimum())
                    knob.set_range(knob.minimum(), knob.maximum(),
                                   knob.minimum(), 1.0)
                    knob.set_value(knob.minimum())
                    knob.set_text("")
                    continue
                carried = strip_.carried(target, key)
                self._carried[key] = carried
                knob.set_range(knob.minimum(), knob.maximum(), carried, 1.0)
                knob.set_value(strip_.shown(target, settings, key))
                self._describe(key)
        finally:
            self._showing = False

    def _field(self, key: str):
        """Ce que le bouton ``key`` demande : la place ; un cran ; ``None``
        quand il revient à ce que le son porte."""
        value = self.knobs[key].value()
        if key == "pan":
            return value
        level = int(round(value))
        return None if level == self._carried.get(key) else level

    def _describe(self, key: str) -> None:
        """La valeur du bouton ``key``, en clair."""
        knob = self.knobs[key]
        if key == "pan":
            knob.set_text(_place_text(knob.value()))
            return
        if self._target is None:
            knob.set_text("")
            return
        level = int(round(knob.value()))
        meaning = strip_.describe(self._target, mixer.DelugeStrip(
            **{key: level}), key)
        knob.set_text(machine_text(key, level, meaning))

    def _turned(self, key: str) -> None:
        self._describe(key)
        if not self._showing:
            self.changed.emit(key, self._field(key))


# --------------------------------------------------------------------------- #
# Le volet « Sur le Deluge » : le master de la machine
# --------------------------------------------------------------------------- #

#: Ses boutons : ``clé, libellé, maximum, couleur, ce qu'il règle`` — un
#: réglage de :class:`.mixer.DelugeMaster`, au cran du Deluge
#: (:mod:`.songmaster`).
_DELUGE_MASTER_KNOBS = (
    ("comp", N_("Colle"), 50, GOLD,
     N_("Le seuil du compresseur maître du Deluge, qui tient le morceau "
        "entier : plus haut, il resserre davantage ; il s'écrit dans le "
        "morceau")),
    ("room", N_("Taille"), 50, PAD_CYAN,
     N_("La taille de la réverbération du morceau sur le Deluge — celle où "
        "chaque piste envoie son bouton Réverb. ; elle s'écrit dans le "
        "morceau")),
    ("comp_ratio", N_("Taux"), 127, GOLD,
     N_("De combien le compresseur maître retient ce qui passe son seuil")),
    ("comp_attack", N_("Attaque"), 127, GOLD,
     N_("Le temps que met le compresseur maître à retenir")),
    ("comp_release", N_("Relâche"), 127, GOLD,
     N_("Le temps que met le compresseur maître à rendre")),
    ("comp_hpf", N_("Filtre dét."), 127, GOLD,
     N_("Le passe-haut de la détection du compresseur maître : le grave "
        "le fait moins réagir")),
    ("comp_blend", N_("Dosage"), 127, GOLD,
     N_("La part compressée du son ; le reste passe tel quel")),
    ("damping", N_("Amorti"), 50, PAD_CYAN,
     N_("L'amortissement de la réverbération : plus haut, sa queue est plus "
        "sombre")),
    ("width", N_("Largeur"), 50, PAD_CYAN,
     N_("La largeur de la réverbération — sa diffusion, dans le modèle d'un "
        "morceau neuf")),
)


class DelugeMasterPane(QWidget):
    """« Sur le Deluge » : ce que la machine porte pour le morceau entier —
    son compresseur maître, sa réverbération —, au cran du Deluge. Tant
    qu'on n'y touche pas, chaque bouton montre ce que le morceau porte.

    :attr:`changed` porte la clé et un cran — ``None`` quand le bouton
    revient à ce que le morceau porte."""

    changed = pyqtSignal(str, object)
    pressed = pyqtSignal()
    released = pyqtSignal()

    KEYS = songmaster.KEYS + songmaster.ADVANCED
    ADVANCED = frozenset(songmaster.ADVANCED)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._advanced = False
        self._song = songmaster.new()
        self._carried: dict[str, int] = {}
        self._showing = False
        # Ses boutons se rangent sur la largeur qu'on lui donne.
        self._flow = RangeeSouple(self, espacement=4)
        self.knobs: dict[str, MixKnob] = {}
        for key, label, high, color, help_ in _DELUGE_MASTER_KNOBS:
            knob = MixKnob(tr(label), 0, high, 0, 1.0, False, color,
                           diameter=28, parent=self)
            knob.set_help(tr(help_))
            knob.valueChanged.connect(lambda _v, k=key: self._turned(k))
            knob.pressed.connect(self.pressed)
            knob.released.connect(self.released)
            self._flow.addWidget(knob)
            self.knobs[key] = knob
        self.set_values(songmaster.new(), mixer.DelugeMaster())

    def set_advanced(self, advanced: bool) -> None:
        self._advanced = bool(advanced)
        for key, knob in self.knobs.items():
            knob.setVisible(self._advanced or key not in self.ADVANCED)

    def shown_keys(self) -> list[str]:
        return [key for key, knob in self.knobs.items()
                if not knob.isHidden()]

    def set_values(self, song, settings) -> None:
        """Montre ce que le morceau ``song`` (:class:`.songmaster.SongMaster`)
        porte, réglé comme ``settings`` (:class:`.mixer.DelugeMaster`) le
        veut, sans rien demander."""
        self._song = song
        self._showing = True
        try:
            for key in self.KEYS:
                knob = self.knobs[key]
                carried = songmaster.carried(song, key)
                self._carried[key] = carried
                knob.set_range(0, knob.maximum(), carried, 1.0)
                knob.set_value(songmaster.shown(song, settings, key))
                self._describe(key)
            # En Mutable et en Digital, « width » est la diffusion.
            self.knobs["width"].set_label(
                tr("Largeur") if songmaster.model(song) == 0
                else tr("Diffusion"))
        finally:
            self._showing = False
        self.set_advanced(self._advanced)

    def _describe(self, key: str) -> None:
        knob = self.knobs[key]
        level = int(round(knob.value()))
        meaning = songmaster.describe(self._song, mixer.DelugeMaster(
            **{key: level}), key)
        knob.set_text(meaning or str(level))

    def _turned(self, key: str) -> None:
        self._describe(key)
        if self._showing:
            return
        level = int(round(self.knobs[key].value()))
        self.changed.emit(key, None if level == self._carried.get(key)
                          else level)


# --------------------------------------------------------------------------- #
# Le spectre
# --------------------------------------------------------------------------- #

class MixSpectrum(QWidget):
    """Ce que chaque piste occupe, du grave à l'aigu : une surface par
    piste, à sa couleur, sur un axe logarithmique de 20 Hz à 20 kHz ; et, en
    ambre, la bande où deux pistes se recouvrent (le troisième point du
    guide). Le spectre des sons, :class:`.filtercurve.SpectrumView`, trace
    un seul signal : il reste aux pages de sons."""

    F_MIN, F_MAX = 20.0, 20000.0
    #: Les décibels montrés sous la plus haute bande.
    RANGE_DB = 60.0
    _MARKS = ((50.0, "50"), (100.0, "100"), (200.0, "200"), (500.0, "500"),
              (1000.0, "1k"), (2000.0, "2k"), (5000.0, "5k"),
              (10000.0, "10k"))

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tracks: list[tuple[int, str, list, list]] = []
        self._overlap: tuple[float, float] | None = None
        self._chosen: int | None = None
        #: La couleur visée (partie D) : ``(pente, tolérance, (f, dB))`` —
        #: la droite passe par le pivot ; ou ``None``.
        self._target: tuple | None = None
        #: La courbe de l'égaliseur du master du fichier : ``(fréquences,
        #: dB)``, ou ``None``.
        self._eq: tuple[list, list] | None = None
        self._empty = tr("Le spectre vient avec la première mesure du "
                         "mélange")
        self.setMinimumSize(160, 70)
        self.setToolTip(tr("Ce que chaque piste occupe, du grave à l'aigu, à "
                           "sa couleur. En ambre : la bande où deux pistes "
                           "se recouvrent"))

    def empty_text(self) -> str:
        return self._empty

    def set_empty_text(self, text: str) -> None:
        self._empty = str(text or "")
        self.update()

    def set_tracks(self, tracks) -> None:
        """``[(piste, couleur, fréquences, dB)]`` — une bande par
        fréquence, du grave à l'aigu."""
        kept = []
        for uid, color, freqs, levels in tracks or []:
            pairs = [(float(f), float(d)) for f, d in zip(freqs, levels)
                     if f and float(f) > 0 and math.isfinite(float(d))]
            if pairs:
                kept.append((int(uid), str(color), [f for f, _d in pairs],
                             [d for _f, d in pairs]))
        self._tracks = kept
        self.update()

    def tracks(self) -> list[int]:
        return [uid for uid, _c, _f, _d in self._tracks]

    def set_chosen(self, uid: int | None) -> None:
        """La piste choisie : sa surface passe devant les autres."""
        self._chosen = None if uid is None else int(uid)
        self.update()

    def set_overlap(self, band) -> None:
        """``(f1, f2)`` : la bande du recouvrement, ou ``None``."""
        if band is None:
            self._overlap = None
        else:
            low, high = sorted((float(band[0]), float(band[1])))
            self._overlap = (low, high)
        self.update()

    def overlap(self) -> tuple[float, float] | None:
        return self._overlap

    def overlap_text(self) -> str:
        """« 50–90 Hz », ou rien."""
        if self._overlap is None:
            return ""
        return tr("%d–%d Hz") % (int(round(self._overlap[0])),
                                 int(round(self._overlap[1])))

    def set_target(self, slope, slack: float = 0.0, pivot=None) -> None:
        """La couleur visée : une droite de ``slope`` dB par décade qui passe
        par ``pivot`` — ``(fréquence, dB)`` —, et sa tolérance, ``slack`` dB
        par décade de part et d'autre, en bande grisée. ``None`` l'efface."""
        if slope is None or pivot is None:
            self._target = None
        else:
            self._target = (float(slope), float(slack),
                            (float(pivot[0]), float(pivot[1])))
        self.update()

    def target(self) -> tuple | None:
        return self._target

    def target_band(self, freq: float) -> tuple[float, float]:
        """Le haut et le bas de la tolérance de la cible à ``freq``, en
        dB."""
        slope, slack, (f0, d0) = self._target
        decades = math.log10(float(freq) / f0)
        ends = (d0 + (slope + slack) * decades, d0 + (slope - slack) * decades)
        return max(ends), min(ends)

    def set_eq_curve(self, freqs, levels=None) -> None:
        """La réponse de l'égaliseur du master du fichier, en dB, tracée
        sur la même échelle que le spectre, autour du milieu ; ``None``
        l'efface."""
        if freqs is None or levels is None:
            self._eq = None
        else:
            pairs = [(float(f), float(d)) for f, d in zip(freqs, levels)
                     if float(f) > 0 and math.isfinite(float(d))]
            self._eq = ([f for f, _d in pairs], [d for _f, d in pairs]) \
                if pairs else None
        self.update()

    def eq_curve(self) -> tuple[list, list] | None:
        return self._eq

    # -- la géométrie ------------------------------------------------------- #

    def plot_rect(self) -> QRectF:
        """Le cadre du tracé, sous lequel court la ligne des fréquences."""
        return QRectF(1.0, 1.0, max(10.0, self.width() - 2.0),
                      max(10.0, self.height() - 16.0))

    def x_of(self, freq: float) -> float:
        plot = self.plot_rect()
        f = min(max(float(freq), self.F_MIN), self.F_MAX)
        return plot.left() + plot.width() * (
            math.log(f / self.F_MIN) / math.log(self.F_MAX / self.F_MIN))

    def _top_db(self) -> float:
        """Le haut de l'échelle : la plus haute bande, arrondie au-dessus à
        six décibels."""
        peak = max((max(levels) for _u, _c, _f, levels in self._tracks),
                   default=0.0)
        return 6.0 * math.ceil((peak + 1.0) / 6.0)

    def y_of(self, db: float) -> float:
        plot = self.plot_rect()
        depth = (self._top_db() - float(db)) / self.RANGE_DB
        return plot.top() + plot.height() * min(max(depth, 0.0), 1.0)

    # -- le tracé ----------------------------------------------------------- #

    def _surface(self, freqs, levels) -> QPainterPath:
        plot = self.plot_rect()
        path = QPainterPath(QPointF(self.x_of(freqs[0]), plot.bottom()))
        for f, d in zip(freqs, levels):
            path.lineTo(QPointF(self.x_of(f), self.y_of(d)))
        path.lineTo(QPointF(self.x_of(freqs[-1]), plot.bottom()))
        path.closeSubpath()
        return path

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            plot = self.plot_rect()
            frame = QPainterPath()
            frame.addRoundedRect(plot, 7.0, 7.0)
            p.fillPath(frame, QColor(_SLOT))
            p.setFont(_font(7.0, 500))
            for freq, name in self._MARKS:
                x = self.x_of(freq)
                p.setPen(QPen(_alpha(SURFACE_EDGE, 0.55), 1.0))
                p.drawLine(QPointF(x, plot.top() + 1.0),
                           QPointF(x, plot.bottom() - 1.0))
                p.setPen(QColor(TEXT_MUTED))
                p.drawText(QRectF(x - 16.0, plot.bottom() + 1.0, 32.0, 13.0),
                           Qt.AlignmentFlag.AlignCenter, name)
            p.save()
            p.setClipPath(frame)
            if self._overlap is not None:
                left, right = (self.x_of(f) for f in self._overlap)
                p.fillRect(QRectF(left, plot.top(), max(2.0, right - left),
                                  plot.height()), _alpha(PAD_AMBER, 0.20))
            if self._target is not None:
                # La tolérance, en bande grisée ; la droite visée, en
                # pointillé doré.
                steps = [self.F_MIN * (self.F_MAX / self.F_MIN) ** (k / 24.0)
                         for k in range(25)]
                band = QPainterPath()
                for rank, f in enumerate(steps):
                    point = QPointF(self.x_of(f), self.y_of(
                        self.target_band(f)[0]))
                    if rank == 0:
                        band.moveTo(point)
                    else:
                        band.lineTo(point)
                for f in reversed(steps):
                    band.lineTo(QPointF(self.x_of(f), self.y_of(
                        self.target_band(f)[1])))
                band.closeSubpath()
                p.fillPath(band, _alpha(GREY_LIGHT, 0.18))
                slope, _slack, (f0, d0) = self._target
                pen = QPen(QColor(GOLD_HI), 1.2, Qt.PenStyle.DashLine)
                p.setPen(pen)
                p.drawLine(
                    QPointF(self.x_of(self.F_MIN), self.y_of(
                        d0 + slope * math.log10(self.F_MIN / f0))),
                    QPointF(self.x_of(self.F_MAX), self.y_of(
                        d0 + slope * math.log10(self.F_MAX / f0))))
            ordered = sorted(self._tracks,
                             key=lambda track: track[0] == self._chosen)
            for uid, color, freqs, levels in ordered:
                path = self._surface(freqs, levels)
                front = uid == self._chosen
                p.fillPath(path, _alpha(color, 0.55 if front else 0.36))
                p.setPen(QPen(_alpha(color, 0.95 if front else 0.7),
                              1.6 if front else 1.1))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)
            if self._eq is not None:
                # L'égaliseur : autour du milieu du tracé, sur l'échelle du
                # spectre — six décibels y font un dixième de la hauteur.
                middle = plot.center().y()
                scale = plot.height() / self.RANGE_DB
                p.setPen(QPen(_alpha(GOLD, 0.45), 1.0, Qt.PenStyle.DotLine))
                p.drawLine(QPointF(plot.left(), middle),
                           QPointF(plot.right(), middle))
                curve = QPainterPath()
                for rank, (f, d) in enumerate(zip(*self._eq)):
                    point = QPointF(self.x_of(f), middle - d * scale)
                    if rank == 0:
                        curve.moveTo(point)
                    else:
                        curve.lineTo(point)
                p.setPen(QPen(QColor(GOLD), 1.8))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(curve)
            p.restore()
            if self._overlap is not None:
                p.setFont(_font(7.5, 700))
                p.setPen(QColor(PAD_AMBER))
                p.drawText(QPointF(self.x_of(self._overlap[0]) + 3.0,
                                   plot.top() + 12.0), self.overlap_text())
            if not self._tracks:
                p.setFont(_font(8.0, 500))
                p.setPen(QColor(TEXT_MUTED))
                p.drawText(plot.adjusted(8.0, 4.0, -8.0, -4.0),
                           Qt.AlignmentFlag.AlignCenter
                           | Qt.TextFlag.TextWordWrap, self._empty)
            p.setPen(QPen(QColor(BORDER), 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(frame)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("spectre non tracé : %s", exc)


# --------------------------------------------------------------------------- #
# Le niveau du morceau
# --------------------------------------------------------------------------- #

class LoudnessMeter(QWidget):
    """Le niveau **intégré** du morceau entier contre la cible de sa
    destination, sa crête vraie, sa plage, et ce que le limiteur retient
    quand il travaille ; en écoute, un trait suit le niveau court. Tant que
    rien n'est mesuré, il l'écrit — « à mesurer » — et n'affiche aucun
    chiffre."""

    #: L'écart à la cible, en LU, sous lequel le niveau est juste.
    TOLERANCE = 1.0
    #: Les bornes de la barre, en LUFS.
    SCALE = (-30.0, -4.0)
    #: Ce que le limiteur retient en moyenne, en dB, sous quoi il ne
    #: travaille pas : rien à en dire.
    LIMITER_FLOOR = 0.05
    #: Le bas de la barre, et la marge sous elle : là commencent les lignes.
    _BAR_BOTTOM, _GAP = 40.0, 8.0

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._integrated: float | None = None
        self._target: float | None = None
        self._true_peak: float | None = None
        self._range: float | None = None
        self._limiter: float | None = None
        self._live: float | None = None
        self._stale = False
        #: Le morceau avant le master du fichier : ``(LUFS, crête vraie)``,
        #: ou ``None``.
        self._before: tuple[float, float] | None = None
        # Le niveau, sa barre et, au plus long, six lignes : « à
        # remesurer », la cible, la crête vraie, la plage, le limiteur,
        # avant le master.
        step = QFontMetricsF(_font(8.0, 500)).height() + 1.0
        self.setMinimumSize(170, math.ceil(
            self._BAR_BOTTOM + self._GAP + 6 * step))
        self.setToolTip(tr("Le niveau du morceau entier (LUFS intégré) "
                           "contre la cible de sa destination, sa crête "
                           "vraie, sa plage, et ce que le limiteur retient "
                           "en moyenne quand il travaille. Le trait clair "
                           "suit le niveau de ce qui joue"))

    def set_reading(self, integrated, target, true_peak, lra,
                    limiter=None) -> None:
        """Une mesure : niveau intégré (LUFS), cible (LUFS, ou ``None`` :
        libre), crête vraie (dBTP), plage (LU), et ce que le limiteur
        retient en moyenne (dB). ``None`` : pas mesuré."""
        def number(value):
            return None if value is None or not math.isfinite(float(value)) \
                else float(value)

        self._integrated = number(integrated)
        self._target = number(target)
        self._true_peak = number(true_peak)
        self._range = number(lra)
        self._limiter = number(limiter)
        self._stale = False
        self.update()

    def set_before(self, integrated, true_peak) -> None:
        """Les chiffres d'avant le master du fichier — ce qui entre dans sa
        chaîne : niveau intégré (LUFS) et crête vraie (dBTP) —, à côté de
        ceux d'après ; ``None`` les efface."""
        if integrated is None or true_peak is None \
                or not math.isfinite(float(integrated)):
            self._before = None
        else:
            self._before = (float(integrated), float(true_peak))
        self.update()

    def set_live(self, short) -> None:
        """Le niveau court de ce qui joue, ou ``None``."""
        self._live = None if short is None \
            or not math.isfinite(float(short)) else float(short)
        self.update()

    def live(self) -> float | None:
        return self._live

    def set_stale(self, stale: bool) -> None:
        """Un réglage a bougé depuis la mesure : elle est à refaire."""
        self._stale = bool(stale)
        self.update()

    def stale(self) -> bool:
        return self._stale

    def verdict(self) -> str:
        """``"juste"``, ``"bas"``, ``"fort"`` — ou rien, sans mesure ou
        sans cible."""
        if self._integrated is None or self._target is None:
            return ""
        gap = self._integrated - self._target
        if abs(gap) <= self.TOLERANCE:
            return "juste"
        return "bas" if gap < 0 else "fort"

    def text_lines(self) -> list[str]:
        """Ce que le widget écrit, ligne par ligne."""
        lines = []
        if self._integrated is None:
            lines.append(tr("à mesurer"))
        else:
            lines.append(tr("%s LUFS") % decimal(self._integrated, 1))
            if self._stale:
                # En deuxième ligne : la dernière sortirait du cadre.
                lines.append(tr("à remesurer"))
        if self._target is not None:
            lines.append(tr("cible %s LUFS") % decimal(self._target, 0))
        elif self._integrated is not None:
            lines.append(tr("sans cible"))
        if self._true_peak is not None:
            lines.append(tr("crête vraie %s dB") % decimal(self._true_peak, 1))
        if self._range is not None:
            lines.append(tr("plage %s LU") % decimal(self._range, 1))
        if self._integrated is not None and self._limiter is not None \
                and self._limiter >= self.LIMITER_FLOOR:
            lines.append(tr("limiteur -%s dB") % decimal(self._limiter, 1))
        if self._integrated is not None and self._before is not None:
            lines.append(tr("avant %s LUFS, crête %s dB")
                         % (decimal(self._before[0], 1),
                            decimal(self._before[1], 1)))
        return lines

    def _x_of(self, lufs: float, bar: QRectF) -> float:
        low, high = self.SCALE
        ratio = (min(max(float(lufs), low), high) - low) / (high - low)
        return bar.left() + ratio * bar.width()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            lines = self.text_lines()
            measured = self._integrated is not None
            verdict = self.verdict()
            colour = {"juste": PAD_GREEN, "bas": PAD_AMBER,
                      "fort": PAD_AMBER}.get(verdict, PAD_MINT)
            if self._stale or not measured:
                colour = TEXT_MUTED
            left, wide = 4.0, max(40.0, self.width() - 8.0)
            # Le niveau, en grand.
            p.setFont(_font(15.0 if measured else 11.0, 700))
            p.setPen(QColor(TEXT if measured and not self._stale
                            else TEXT_SOFT))
            p.drawText(QRectF(left, 0.0, wide, 26.0),
                       Qt.AlignmentFlag.AlignLeft
                       | Qt.AlignmentFlag.AlignVCenter, lines[0])
            # La barre : le niveau, la cible, ce qui joue.
            bar = QRectF(left, self._BAR_BOTTOM - 9.0, wide, 9.0)
            p.setPen(QPen(QColor(BORDER), 1.0))
            p.setBrush(QColor(_SLOT))
            p.drawRoundedRect(bar, 4.0, 4.0)
            if measured:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(colour))
                p.drawRoundedRect(QRectF(
                    bar.left() + 1.0, bar.top() + 1.0,
                    max(2.0, self._x_of(self._integrated, bar) - bar.left()
                        - 1.0), bar.height() - 2.0), 3.0, 3.0)
            if self._target is not None:
                x = self._x_of(self._target, bar)
                p.setPen(QPen(QColor(GOLD_HI), 1.6))
                p.drawLine(QPointF(x, bar.top() - 3.0),
                           QPointF(x, bar.bottom() + 3.0))
            if self._live is not None:
                x = self._x_of(self._live, bar)
                p.setPen(QPen(QColor(PAD_WHITE), 1.2))
                p.drawLine(QPointF(x, bar.top()), QPointF(x, bar.bottom()))
            # Le reste, ligne par ligne.
            p.setFont(_font(8.0, 500))
            metrics = QFontMetricsF(p.font())
            y = bar.bottom() + self._GAP
            for line in lines[1:]:
                p.setPen(QColor(PAD_AMBER if line == tr("à remesurer")
                                else TEXT_DIM))
                p.drawText(QRectF(left, y, wide, metrics.height()),
                           Qt.AlignmentFlag.AlignLeft
                           | Qt.AlignmentFlag.AlignVCenter, line)
                y += metrics.height() + 1.0
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("niveau non tracé : %s", exc)
