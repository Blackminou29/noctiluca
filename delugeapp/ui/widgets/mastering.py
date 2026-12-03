# -*- coding: utf-8 -*-
"""Ce qu'on voit du master du fichier, à l'étape Masteriser (chantier 4,
partie D).

* :class:`AudioMasterPane` — ses six modules, dans l'ordre où le son les
  traverse : chacun son titre, sa coche — réglé, à voir, en attente —, ce que
  l'assistant mesure et propose, [Écouter], [Garder], et ses boutons (les
  gains en mode simple ; les fréquences, les largeurs, les coupures et le
  plafond en avancé). En tête, d'où part la chaîne : la sortie du Deluge ou
  le mélange net.
* :class:`LevelTimeline` — le niveau court de chaque section contre la cible
  de la destination : on voit que le refrain porte plus que l'intro.
* :class:`GainReduction` — ce que retient chaque étage, en écoute : les trois
  bandes de la dynamique, la colle, le limiteur.
* :class:`CorrelationMeter` — la corrélation de la gauche et de la droite.

Le spectre contre sa cible et la courbe de l'égaliseur sont dans
:class:`.console.MixSpectrum` ; les chiffres d'avant et d'après dans
:class:`.console.LoudnessMeter`.
"""

from __future__ import annotations

import logging
import math

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QVBoxLayout,
                             QWidget)

from ...core import mastering, mixer
from ...i18n import N_, decimal, tr
from ..theme import (BORDER, GOLD, GOLD_HI, PAD_AMBER, PAD_GREEN, PAD_MINT,
                     PAD_RED, SURFACE_EDGE, TEXT, TEXT_DIM, TEXT_MUTED,
                     TEXT_SOFT)
from .common import RangeeSouple
from .console import MixKnob, db_text
from .studio import _alpha, _font, _guide_button, paint_point_mark

log = logging.getLogger(__name__)

__all__ = ["AudioMasterPane", "LevelTimeline", "GainReduction",
           "CorrelationMeter", "audio_text", "MODULE_TITLES"]

#: Le fond d'une fente — celui des tracés de la console.
_SLOT = "#0B0E13"

#: Le titre de chaque module, dans l'ordre de :data:`.mixer.MODULES`.
MODULE_TITLES = {"clean": N_("1. Nettoyer"), "eq": N_("2. Égaliser"),
                 "dyn": N_("3. Dynamique"), "warmth": N_("4. Chaleur"),
                 "width": N_("5. Largeur"), "level": N_("6. Niveau")}

#: Les boutons du master du fichier : ``champ, libellé, minimum, maximum,
#: pas, course en fréquence, avancé, ce qu'il règle`` — le neutre est la
#: valeur d'un :class:`.mixer.AudioMaster` neuf.
_KNOBS = (
    ("clean_hpf", N_("Passe-haut"), 0.0, 60.0, 1.0, False, False,
     N_("Retire le continu et l'infra-grave, qui ne s'entendent pas mais "
        "occupent la marge ; éteint tout en bas")),
    ("mono_below", N_("Grave mono"), 0.0, 250.0, 5.0, False, False,
     N_("Sous cette fréquence, le grave passe au centre : il tient en mono "
        "et sur toutes les enceintes ; éteint tout en bas")),
    ("eq_low", N_("Grave"), -12.0, 12.0, 0.5, False, False,
     N_("Le plateau grave de l'égaliseur : monte ou baisse tout ce qui est "
        "sous sa fréquence")),
    ("eq_lowmid", N_("Bas-médium"), -12.0, 12.0, 0.5, False, False,
     N_("La cloche du bas-médium : là où un morceau s'épaissit, vers 300 à "
        "500 Hz")),
    ("eq_highmid", N_("Haut-médium"), -12.0, 12.0, 0.5, False, False,
     N_("La cloche du haut-médium : la présence, vers 2 à 3 kHz")),
    ("eq_high", N_("Aigu"), -12.0, 12.0, 0.5, False, False,
     N_("Le plateau aigu de l'égaliseur : monte ou baisse tout ce qui est "
        "au-dessus de sa fréquence")),
    ("eq_low_hz", N_("Fréq. grave"), 40.0, 500.0, 5.0, True, True,
     N_("La fréquence du plateau grave")),
    ("eq_lowmid_hz", N_("Fréq. bas-méd."), 100.0, 2000.0, 10.0, True, True,
     N_("La fréquence de la cloche du bas-médium")),
    ("eq_highmid_hz", N_("Fréq. haut-méd."), 500.0, 8000.0, 50.0, True, True,
     N_("La fréquence de la cloche du haut-médium")),
    ("eq_high_hz", N_("Fréq. aigu"), 1000.0, 16000.0, 100.0, True, True,
     N_("La fréquence du plateau aigu")),
    ("eq_lowmid_q", N_("Largeur bas-méd."), 0.3, 4.0, 0.1, False, True,
     N_("La largeur de la cloche du bas-médium : petite, elle est large ; "
        "grande, elle est étroite")),
    ("eq_highmid_q", N_("Largeur haut-méd."), 0.3, 4.0, 0.1, False, True,
     N_("La largeur de la cloche du haut-médium : petite, elle est large ; "
        "grande, elle est étroite")),
    ("dyn_low", N_("Grave"), 0.0, 1.0, 0.05, False, False,
     N_("Le compresseur du grave : il tient le grave qui varie trop, sans "
        "toucher au reste")),
    ("dyn_mid", N_("Médium"), 0.0, 1.0, 0.05, False, False,
     N_("Le compresseur du médium : il tient le médium qui varie trop, sans "
        "toucher au reste")),
    ("dyn_high", N_("Aigu"), 0.0, 1.0, 0.05, False, False,
     N_("Le compresseur de l'aigu : il tient l'aigu qui varie trop, sans "
        "toucher au reste")),
    ("dyn_x1", N_("Coupure basse"), 60.0, 500.0, 5.0, True, True,
     N_("Où le grave s'arrête et où le médium commence, pour la dynamique")),
    ("dyn_x2", N_("Coupure haute"), 1000.0, 8000.0, 50.0, True, True,
     N_("Où le médium s'arrête et où l'aigu commence, pour la dynamique")),
    ("glue", N_("Colle"), 0.0, 1.0, 0.05, False, False,
     N_("Une compression douce de tout le mélange, qui soude les pistes "
        "entre elles")),
    ("warmth", N_("Chaleur"), 0.0, 1.0, 0.05, False, False,
     N_("Une saturation douce, qui épaissit et arrondit : un goût, à doser "
        "à l'oreille")),
    ("width", N_("Largeur"), 0.0, 2.0, 0.05, False, False,
     N_("La largeur stéréo du morceau, de mono à élargi ; le grave reste au "
        "centre")),
    ("drive", N_("Niveau"), mixer.DRIVE_MIN, mixer.DRIVE_MAX, 0.5, False,
     False, N_("Ce qu'on pousse dans le limiteur : le morceau sonne plus "
               "fort, au prix de ses crêtes")),
    ("ceiling", N_("Plafond"), -3.0, 0.0, 0.1, False, True,
     N_("La crête vraie que le limiteur ne laisse jamais passer")),
)
_ADVANCED = frozenset(spec[0] for spec in _KNOBS if spec[6])
_FREQUENCIES = ("eq_low_hz", "eq_lowmid_hz", "eq_highmid_hz", "eq_high_hz",
                "dyn_x1", "dyn_x2")


def _hz(value: float) -> str:
    """« 120 Hz », « 2,5 kHz »."""
    value = float(value)
    if value >= 1000.0:
        return tr("%s kHz") % decimal(value / 1000.0, 1)
    return tr("%d Hz") % int(round(value))


def audio_text(field: str, value: float) -> str:
    """La valeur d'un réglage du master du fichier, en clair."""
    value = float(value)
    if field == "clean_hpf":
        return tr("éteint") if value <= 0.0 else _hz(value)
    if field == "mono_below":
        return tr("éteint") if value <= 0.0 else tr("sous %s") % _hz(value)
    if field in _FREQUENCIES:
        return _hz(value)
    if field.endswith("_q"):
        return decimal(value, 1)
    if field in ("eq_low", "eq_lowmid", "eq_highmid", "eq_high", "drive"):
        return db_text(value)
    if field == "ceiling":
        return tr("%s dBTP") % decimal(value, 1)
    if field == "width":
        amount = int(round(100.0 * value))
        return tr("mono") if amount == 0 else (
            tr("tel quel") if amount == 100 else tr("%d %%") % amount)
    return tr("%d %%") % int(round(100.0 * value))


class _Mark(QWidget):
    """La marque d'un module : celle des points du guide."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state = "attente"
        self.setFixedSize(18, 18)

    def set_state(self, state: str) -> None:
        self._state = state
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            color = {"ok": PAD_GREEN, "voir": PAD_AMBER}.get(self._state,
                                                             TEXT_MUTED)
            paint_point_mark(p, QPointF(9.0, 9.0), self._state, color)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("marque non tracée : %s", exc)


class _ModuleRow(QFrame):
    """Un module : sa marque et son titre, [Écouter] et [Garder], la ligne
    de l'assistant, ses boutons."""

    def __init__(self, module: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.module = module
        self._title = tr(MODULE_TITLES[module])
        self.setObjectName("moduleMaster")
        self.setStyleSheet(
            "QFrame#moduleMaster { border-top: 1px solid %s; }" % BORDER)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 6, 0, 4)
        column.setSpacing(3)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(6)
        self.mark = _Mark(self)
        head.addWidget(self.mark)
        self.title_label = QLabel(self._title, self)
        self.title_label.setStyleSheet(
            "font-size: 9.5pt; font-weight: 700; color: %s;" % TEXT)
        head.addWidget(self.title_label)
        head.addStretch(1)
        #: Écouter la proposition de l'assistant, puis revenir.
        self.listen_button = _guide_button(tr("Écouter"), tr(
            "Écoute ce que propose l'assistant pour ce module ; un second "
            "clic rend le réglage d'avant — à niveau égal"), listen=True)
        self.listen_button.setCheckable(True)
        head.addWidget(self.listen_button)
        #: Garder la proposition de l'assistant.
        self.keep_button = _guide_button(tr("Garder"), tr(
            "Pose dans ce module ce que propose l'assistant ; [Défaire] le "
            "rend (rien n'est écrit sur la carte)"), kind="gold")
        head.addWidget(self.keep_button)
        column.addLayout(head)
        self.line_label = QLabel("", self)
        self.line_label.setWordWrap(True)
        self.line_label.setStyleSheet("font-size: 8.5pt; color: %s;"
                                      % TEXT_SOFT)
        column.addWidget(self.line_label)
        self.flow = RangeeSouple(espacement=4)
        column.addLayout(self.flow)
        self._state = "attente"

    def title(self) -> str:
        return self._title

    def state(self) -> str:
        return self._state

    def set_state(self, state: str) -> None:
        self._state = state
        self.mark.set_state(state)


class AudioMasterPane(QWidget):
    """Le master du fichier : d'où part la chaîne, puis ses six modules, et
    ce que l'assistant (:mod:`...core.mastering`) en dit.

    Il demande : :attr:`changed` porte un champ de
    :class:`.mixer.AudioMaster` — ou ``"machine"`` — et sa valeur ;
    :attr:`listen` et :attr:`keep` un module. La page dit ensuite ce qui
    vaut (:meth:`set_values`, :meth:`set_advice`, :meth:`set_listening`)."""

    changed = pyqtSignal(str, object)
    pressed = pyqtSignal()
    released = pyqtSignal()
    listen = pyqtSignal(str)
    keep = pyqtSignal(str)

    #: La largeur d'un bouton.
    KNOB_WIDTH = 84

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._advanced = False
        self._machine = True
        self._advice: dict | None = None
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        line = RangeeSouple(espacement=4)
        label = QLabel(tr("Couleur"), self)
        label.setStyleSheet("font-size: 8.5pt; color: %s;" % TEXT_SOFT)
        line.addWidget(label)
        #: D'où part la chaîne : la sortie du Deluge (``True``), ou le
        #: mélange net.
        self.colour_buttons = {
            True: _guide_button(tr("Deluge"), tr(
                "La sortie du Deluge : ses aigus adoucis, et sa saturation "
                "quand le mélange est fort — le morceau sonne comme sur la "
                "machine")),
            False: _guide_button(tr("Nette"), tr(
                "Sans la sortie du Deluge : le mélange tel quel, plus "
                "clair, sans saturation"))}
        for machine, button in self.colour_buttons.items():
            button.setCheckable(True)
            button.clicked.connect(
                lambda _c=False, m=machine: self._coloured(m))
            line.addWidget(button)
        column.addLayout(line)
        #: Les six modules, par clé de :data:`.mixer.MODULES`.
        self.rows: dict[str, _ModuleRow] = {}
        #: Les boutons, par champ.
        self.knobs: dict[str, MixKnob] = {}
        specs = {spec[0]: spec for spec in _KNOBS}
        for module, fields in mixer.MODULES.items():
            row = _ModuleRow(module, self)
            row.listen_button.clicked.connect(
                lambda _c=False, m=module: self._listen(m))
            row.keep_button.clicked.connect(
                lambda _c=False, m=module: self.keep.emit(m))
            for field in fields:
                _f, label, low, high, step, log_, _a, help_ = specs[field]
                knob = MixKnob(tr(label), low, high,
                               getattr(mixer.AudioMaster(), field), step,
                               log_, diameter=28, parent=row)
                # La place du plus long nom, « Largeur haut-méd. », et de la
                # plus longue valeur, « sous 120 Hz ».
                knob.setFixedWidth(self.KNOB_WIDTH)
                knob.set_help(tr(help_))
                knob.valueChanged.connect(
                    lambda value, k=field: self._turned(k, value))
                knob.pressed.connect(self.pressed)
                knob.released.connect(self.released)
                row.flow.addWidget(knob)
                self.knobs[field] = knob
            column.addWidget(row)
            self.rows[module] = row
        column.addStretch(1)
        self.set_values(mixer.Master())
        self.set_advice(None)
        self.set_advanced(False)

    # -- ce qui vaut -------------------------------------------------------- #

    def set_values(self, master) -> None:
        """Montre d'où part la chaîne et les réglages du master du fichier
        (:class:`.mixer.Master`), sans rien demander."""
        self._machine = bool(master.machine)
        self._show_colour()
        audio = master.audio
        for field, knob in self.knobs.items():
            value = float(getattr(audio, field))
            knob.set_value(value)
            # La valeur du projet, pas celle du bouton : un niveau trouvé au
            # dixième se dit tel quel.
            knob.set_text(audio_text(field, value))

    def set_advanced(self, advanced: bool) -> None:
        self._advanced = bool(advanced)
        for field, knob in self.knobs.items():
            knob.setVisible(self._advanced or field not in _ADVANCED)

    def shown_keys(self) -> list[str]:
        return [field for field, knob in self.knobs.items()
                if not knob.isHidden()]

    def set_advice(self, advice) -> None:
        """Ce que l'assistant dit de chaque module
        (:func:`...core.mastering.advise`), ou ``None`` : rien n'est
        mesuré."""
        self._advice = advice
        for module, row in self.rows.items():
            said = advice.get(module) if advice else None
            state = said.state if said is not None else "attente"
            row.set_state(state)
            row.line_label.setText(self.module_line(module))
            row.keep_button.setEnabled(state == "voir"
                                       and bool(said.proposal))
            row.listen_button.setEnabled(state == "voir"
                                         and bool(said.proposal))

    def set_listening(self, module: str | None) -> None:
        """Le module dont on écoute la proposition, ou ``None``."""
        for key, row in self.rows.items():
            row.listen_button.setChecked(key == module)

    def module_state(self, module: str) -> str:
        return self.rows[module].state()

    def module_line(self, module: str) -> str:
        """Ce que l'assistant mesure, puis ce qu'il propose — ou pourquoi
        il n'y a rien à faire."""
        said = self._advice.get(module) if self._advice else None
        if said is None or said.state == "attente":
            line = tr("en attente de la mesure du morceau")
        elif said.state == "voir" and said.proposal:
            # Ce que la proposition change : un plafond déjà à −1 dBTP ne se
            # propose pas.
            changes = {field: value for field, value in said.proposal.items()
                       if abs(self.knobs[field].value() - float(value))
                       > 1e-6} or said.proposal
            proposed = ", ".join(
                "%s %s" % (self.knobs[field].label(),
                           audio_text(field, value))
                for field, value in changes.items())
            line = "%s · %s" % (said.measured, tr("proposé : %s") % proposed)
        else:
            line = "%s · %s" % (said.measured, said.why)
        return line[:1].upper() + line[1:]

    # -- les gestes --------------------------------------------------------- #

    def _show_colour(self) -> None:
        for machine, button in self.colour_buttons.items():
            button.setChecked(machine == self._machine)

    def _coloured(self, machine: bool) -> None:
        self._show_colour()
        if machine != self._machine:
            self.changed.emit("machine", machine)

    def _turned(self, field: str, value: float) -> None:
        self.knobs[field].set_text(audio_text(field, value))
        self.changed.emit(field, value)

    def _listen(self, module: str) -> None:
        # Le clic a coché le bouton : la page dira ce qu'on écoute.
        self.rows[module].listen_button.setChecked(False)
        self.listen.emit(module)


# --------------------------------------------------------------------------- #
# Le niveau de chaque section
# --------------------------------------------------------------------------- #

class LevelTimeline(QWidget):
    """Le niveau court moyen de chaque section du morceau entier, à la
    sortie, contre la cible de sa destination et sa tolérance : une colonne
    par section, aussi large qu'elle dure."""

    TOLERANCE = mastering.LEVEL_SLACK_LU
    SCALE = (-30.0, -4.0)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._sections: list[tuple[str, float, float, float]] = []
        self._target: float | None = None
        self._empty = tr("Le niveau de chaque section vient avec la mesure "
                         "du morceau")
        self.setMinimumSize(160, 90)
        self.setToolTip(tr("Le niveau court de chaque section du morceau "
                           "entier, contre la cible de sa destination (le "
                           "trait doré) : un refrain porte plus qu'une "
                           "intro ; au-dessus de la cible, la plateforme "
                           "baissera le morceau"))

    def set_empty_text(self, text: str) -> None:
        self._empty = str(text or "")
        self.update()

    def empty_text(self) -> str:
        return self._empty

    def set_sections(self, sections, target=None) -> None:
        """``[(nom, début en s, durée en s, LUFS)]`` ; ``target`` : la cible
        de la destination, ou ``None``."""
        self._sections = [(str(name), float(start), max(0.0, float(length)),
                           float(level))
                          for name, start, length, level in sections or []]
        self._target = None if target is None else float(target)
        self.update()

    def sections(self) -> list:
        return list(self._sections)

    def target(self) -> float | None:
        return self._target

    def level_texts(self) -> list[str]:
        return [decimal(level, 1) if math.isfinite(level) else ""
                for _n, _s, _l, level in self._sections]

    def verdicts(self) -> list[str]:
        """``"juste"``, ``"bas"``, ``"fort"`` par section — ou rien."""
        out = []
        for _n, _s, _l, level in self._sections:
            if self._target is None or not math.isfinite(level):
                out.append("")
            elif abs(level - self._target) <= self.TOLERANCE:
                out.append("juste")
            else:
                out.append("bas" if level < self._target else "fort")
        return out

    def _y_of(self, lufs: float, plot: QRectF) -> float:
        low, high = self.SCALE
        ratio = (min(max(float(lufs), low), high) - low) / (high - low)
        return plot.bottom() - ratio * plot.height()

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            plot = QRectF(1.0, 14.0, max(10.0, self.width() - 2.0),
                          max(10.0, self.height() - 30.0))
            frame = QPainterPath()
            frame.addRoundedRect(plot, 6.0, 6.0)
            p.fillPath(frame, QColor(_SLOT))
            total = sum(length for _n, _s, length, _v in self._sections)
            if not self._sections or total <= 0.0:
                p.setFont(_font(8.0, 500))
                p.setPen(QColor(TEXT_MUTED))
                p.drawText(plot.adjusted(8.0, 4.0, -8.0, -4.0),
                           Qt.AlignmentFlag.AlignCenter
                           | Qt.TextFlag.TextWordWrap, self._empty)
            else:
                if self._target is not None:
                    top = self._y_of(self._target + self.TOLERANCE, plot)
                    bottom = self._y_of(self._target - self.TOLERANCE, plot)
                    p.fillRect(QRectF(plot.left(), top, plot.width(),
                                      bottom - top), _alpha(GOLD, 0.12))
                x = plot.left()
                small = _font(7.5, 600)
                for (name, _s, length, level), text, verdict in zip(
                        self._sections, self.level_texts(), self.verdicts()):
                    wide = plot.width() * length / total
                    cell = QRectF(x + 1.0, plot.top(), max(1.0, wide - 2.0),
                                  plot.height())
                    if math.isfinite(level):
                        colour = {"juste": PAD_GREEN, "fort": PAD_AMBER}.get(
                            verdict, PAD_MINT)
                        y = self._y_of(level, plot)
                        p.setPen(Qt.PenStyle.NoPen)
                        p.setBrush(_alpha(colour, 0.55))
                        p.drawRoundedRect(QRectF(cell.left(), y, cell.width(),
                                                 plot.bottom() - y), 3.0, 3.0)
                        p.setFont(small)
                        p.setPen(QColor(TEXT_DIM))
                        p.drawText(QRectF(cell.left(), 0.0, cell.width(),
                                          13.0), Qt.AlignmentFlag.AlignCenter,
                                   QFontMetricsF(small).elidedText(
                                       text, Qt.TextElideMode.ElideRight,
                                       cell.width()))
                    p.setFont(small)
                    p.setPen(QColor(TEXT_MUTED))
                    p.drawText(QRectF(cell.left(), plot.bottom() + 1.0,
                                      cell.width(), 14.0),
                               Qt.AlignmentFlag.AlignCenter,
                               QFontMetricsF(small).elidedText(
                                   name, Qt.TextElideMode.ElideRight,
                                   cell.width()))
                    x += wide
                if self._target is not None:
                    y = self._y_of(self._target, plot)
                    p.setPen(QPen(QColor(GOLD_HI), 1.4))
                    p.drawLine(QPointF(plot.left(), y),
                               QPointF(plot.right(), y))
            p.setPen(QPen(QColor(BORDER), 1.0))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(frame)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("niveau des sections non tracé : %s", exc)


# --------------------------------------------------------------------------- #
# Ce que retient chaque étage
# --------------------------------------------------------------------------- #

class GainReduction(QWidget):
    """Ce que retient chaque étage du master du fichier, en écoute — les
    trois bandes de la dynamique, la colle, le limiteur —, en dB : une barre
    qui descend du haut, comme sur une console."""

    NAMES = (N_("Grave"), N_("Médium"), N_("Aigu"), N_("Colle"),
             N_("Limiteur"))
    #: La course des barres, en dB.
    RANGE = 12.0

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._values = (0.0,) * len(self.NAMES)
        self.setMinimumSize(150, 80)
        self.setToolTip(tr("Ce que retient, en écoute, le compresseur de "
                           "chaque bande, la colle et le limiteur du master "
                           "du fichier, en décibels : une barre longue, un "
                           "étage qui travaille fort"))

    def names(self) -> list[str]:
        return [tr(name) for name in self.NAMES]

    def set_values(self, bands, glue, limiter) -> None:
        values = list(bands) + [glue, limiter]
        self._values = tuple(
            min(self.RANGE, max(0.0, float(v))) if v is not None
            and math.isfinite(float(v)) else 0.0 for v in values)
        self.update()

    def values(self) -> tuple:
        return self._values

    def texts(self) -> list[str]:
        return ["-%s" % decimal(v, 1) if v >= 0.05 else ""
                for v in self._values]

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            count = len(self._values)
            gap = 6.0
            wide = (self.width() - gap * (count + 1)) / count
            top, bottom = 2.0, self.height() - 28.0
            small = _font(7.5, 600)
            for rank, (value, name, text) in enumerate(zip(
                    self._values, self.names(), self.texts())):
                x = gap + rank * (wide + gap)
                slot = QRectF(x, top, wide, bottom - top)
                p.setPen(QPen(QColor(BORDER), 1.0))
                p.setBrush(QColor(_SLOT))
                p.drawRoundedRect(slot, 3.0, 3.0)
                if value > 0.0:
                    deep = slot.height() * value / self.RANGE
                    colour = PAD_AMBER if value >= 6.0 else GOLD
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(colour))
                    p.drawRoundedRect(QRectF(slot.left() + 1.0,
                                             slot.top() + 1.0,
                                             slot.width() - 2.0,
                                             max(1.0, deep - 2.0)), 2.0, 2.0)
                p.setFont(small)
                p.setPen(QColor(TEXT_DIM))
                p.drawText(QRectF(x - 4.0, bottom + 1.0, wide + 8.0, 12.0),
                           Qt.AlignmentFlag.AlignCenter, text)
                p.setPen(QColor(TEXT_MUTED))
                p.drawText(QRectF(x - 6.0, bottom + 13.0, wide + 12.0, 13.0),
                           Qt.AlignmentFlag.AlignCenter,
                           QFontMetricsF(small).elidedText(
                               name, Qt.TextElideMode.ElideRight, wide + 12.0))
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("retenue non tracée : %s", exc)


# --------------------------------------------------------------------------- #
# La corrélation
# --------------------------------------------------------------------------- #

class CorrelationMeter(QWidget):
    """La corrélation de la gauche et de la droite, de −1 à +1 : à +1 le
    morceau est mono, vers 0 elles n'ont rien de commun, sous 0 elles
    s'opposent — en mono, des sons s'y annulent."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._value: float | None = None
        self.setMinimumSize(120, 34)
        self.setToolTip(tr("La corrélation de la gauche et de la droite, "
                           "mesurée sur le morceau entier : +1, il est mono ; "
                           "vers 0, elles n'ont rien de commun ; sous 0, "
                           "elles s'opposent, et des sons s'annulent en "
                           "mono"))

    def set_value(self, value) -> None:
        self._value = None if value is None \
            or not math.isfinite(float(value)) else float(value)
        self.update()

    def value(self) -> float | None:
        return self._value

    def text(self) -> str:
        if self._value is None:
            return tr("corrélation à mesurer")
        return tr("corrélation %s") % decimal(self._value, 2)

    def verdict(self) -> str:
        """``"juste"``, ``"large"`` (sous 0,3), ``"opposee"`` (sous 0) — ou
        rien."""
        if self._value is None:
            return ""
        if self._value < 0.0:
            return "opposee"
        return "large" if self._value < mastering.LOOSE_CORR else "juste"

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(180, 34)

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            p.setFont(_font(8.0, 500))
            p.setPen(QColor(TEXT_DIM))
            p.drawText(QRectF(2.0, 0.0, self.width() - 4.0, 14.0),
                       Qt.AlignmentFlag.AlignLeft
                       | Qt.AlignmentFlag.AlignVCenter, self.text())
            bar = QRectF(2.0, 18.0, self.width() - 4.0, 8.0)
            p.setPen(QPen(QColor(BORDER), 1.0))
            p.setBrush(QColor(_SLOT))
            p.drawRoundedRect(bar, 4.0, 4.0)
            middle = bar.center().x()
            p.setPen(QPen(_alpha(SURFACE_EDGE, 0.9), 1.0))
            p.drawLine(QPointF(middle, bar.top() - 2.0),
                       QPointF(middle, bar.bottom() + 2.0))
            if self._value is not None:
                x = middle + (bar.width() / 2.0) * max(-1.0, min(
                    1.0, self._value))
                colour = {"juste": PAD_GREEN, "large": PAD_AMBER,
                          "opposee": PAD_RED}[self.verdict()]
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(colour))
                p.drawEllipse(QPointF(x, bar.center().y()), 5.0, 5.0)
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("corrélation non tracée : %s", exc)

