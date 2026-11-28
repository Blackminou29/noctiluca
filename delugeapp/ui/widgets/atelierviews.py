# -*- coding: utf-8 -*-
"""Les vues de l'atelier, tracées comme la façade du Deluge.

* :class:`ClipView` — un clip : ses notes en pads sur un rouleau de piano,
  ou, pour une batterie, une rangée par son et un pad par double-croche —
  qu'un clic allume ou éteint ;
* :class:`SectionMatrix` — le morceau : une rangée par piste, une colonne
  par section, et dans chaque case le pad allumé du clip qu'elle joue, à la
  lettre de ce clip — la grille de la machine en disposition « grille ».

Tout est tracé au :class:`QPainter`, dans un seul widget chacun.
"""

from __future__ import annotations

import logging

from PyQt6.QtCore import QEvent, QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QFontMetricsF, QPainter,
                         QPainterPath, QPen)
from PyQt6.QtWidgets import QSizePolicy, QToolTip, QWidget

from ...i18n import N_, plural, tr
from .. import art
from ..theme import (BORDER, GOLD, GOLD_HI, GREY, INK, PAD_AMBER, PAD_BLUE,
                     PAD_OFF, PAD_WHITE, PANEL_LO, SURFACE_HI, SURFACE_LO,
                     TEXT_SOFT, mix, readable, text_on)

log = logging.getLogger(__name__)

#: Couleur de chaque partie : la même dans toutes les vues de l'atelier.
PART_COLORS = {
    "Batterie": "#3DD160",      # PAD_GREEN, la couleur des kits
    "Basse": "#3E86F5",         # PAD_BLUE
    "Accords": "#A85BE0",       # PAD_PURPLE
    "Arpège": "#28C4E0",        # PAD_CYAN
    "Mélodie": "#FF8C1A",       # PAD_ORANGE
}


def part_color(part: str) -> str:
    return PART_COLORS.get(str(part or ""), GOLD)


def _condition_shade(shade: str, item) -> str:
    """Une note incertaine s'éteint à proportion de sa probabilité ; une
    note de remplissage reste en veilleuse : elle attend le bouton FILL."""
    from ...core import conditions

    cond = conditions.of(item)
    if cond.fill == conditions.FILL:
        return mix(PANEL_LO, shade, 0.45)
    if cond.probability < 100:
        return mix(PANEL_LO, shade, 0.35 + 0.65 * cond.probability / 100.0)
    return shade


def _condition_rect(rect: QRectF, item) -> QRectF:
    """Une note incertaine se dessine plus petite, à proportion de sa
    probabilité : à 8 px de côté, c'est ce qui se voit encore."""
    from ...core import conditions

    cond = conditions.of(item)
    if cond.probability >= 100 or cond.fill:
        return rect
    scale = 0.55 + 0.45 * cond.probability / 100.0
    dx = rect.width() * (1 - scale) / 2.0 if rect.width() <= rect.height() \
        else 0.0
    dy = rect.height() * (1 - scale) / 2.0
    return rect.adjusted(dx, dy, -dx, -dy)


def _paint_condition(p: QPainter, rect: QRectF, item, radius: float) -> None:
    """La condition d'une note sur son pad : un liseré pointillé d'or pour
    le remplissage, et son signe — « 50 », « 1/2 », « F » — dans un
    cartouche ; un point blanc quand la case est trop petite pour écrire."""
    from ...core import conditions

    cond = conditions.of(item)
    if cond.always:
        return
    p.save()
    try:
        _paint_condition_mark(p, rect, cond, radius)
    finally:
        p.restore()


def _paint_condition_mark(p: QPainter, rect: QRectF, cond,
                          radius: float) -> None:
    from ...core import conditions

    if cond.fill:
        pen = QPen(QColor(GOLD), 1.3)
        if cond.fill == conditions.FILL:
            pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
    text = conditions.short_label(cond.probability, cond.iterance, cond.fill)
    if rect.height() < 12 or not text:
        size = max(2.5, min(rect.height(), rect.width()) * 0.22)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(PAD_WHITE))
        p.drawEllipse(QPointF(rect.right() - size, rect.top() + size),
                      size / 2.0, size / 2.0)
        return
    font = QFont(p.font())
    font.setPointSizeF(max(6.0, min(8.5, rect.height() * 0.38)))
    font.setBold(True)
    metrics = QFontMetricsF(font)
    width = metrics.horizontalAdvance(text) + 4
    if width > rect.width():
        size = max(2.5, min(rect.height(), rect.width()) * 0.22)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(PAD_WHITE))
        p.drawEllipse(QPointF(rect.right() - size, rect.top() + size),
                      size / 2.0, size / 2.0)
        return
    badge = QRectF(rect.right() - width - 1, rect.top() + 1, width,
                   min(rect.height() - 2, metrics.height()))
    p.setPen(Qt.PenStyle.NoPen)
    fond = QColor(PANEL_LO)
    fond.setAlphaF(0.78)
    p.setBrush(fond)
    p.drawRoundedRect(badge, 2.5, 2.5)
    p.setFont(font)
    p.setPen(QColor(PAD_WHITE))
    p.drawText(badge, Qt.AlignmentFlag.AlignCenter, text)


class ClipView(QWidget):
    """Un clip, lu comme sur la machine en vue clip.

    Une batterie se dessine à la souris quand la vue est modifiable
    (:meth:`set_clip` avec ``editable``) : un clic sur une case émet
    :attr:`hitToggled` avec la rangée et le pas, et la page allume ou éteint
    le coup. Un clip de synthé aussi : :attr:`noteToggled` donne la hauteur
    et le pas, et la page ajoute la note ou retire celle qu'on a touchée ;
    tirer vers la droite depuis une case vide dessine une note de la
    longueur parcourue (:attr:`noteDrawn`). Un clic droit sur un coup ou une
    note en change la force (:attr:`hitAccented`, :attr:`noteAccented`).

    Au-dessus de la grille, les numéros de mesure ; pendant l'écoute, la
    page y promène la tête de lecture (:meth:`set_playhead`).
    """

    #: Un clic dans la grille d'une batterie : (rangée, pas).
    hitToggled = pyqtSignal(str, int)
    #: Un clic dans la grille d'un synthé : (note MIDI, pas).
    noteToggled = pyqtSignal(int, int)
    #: Une note tirée à la souris : (note MIDI, pas de départ, durée en pas).
    noteDrawn = pyqtSignal(int, int, int)
    #: Un clic droit sur une case d'une batterie : (rangée, pas).
    hitAccented = pyqtSignal(str, int)
    #: Un clic droit sur une case d'un synthé : (note MIDI, pas).
    noteAccented = pyqtSignal(int, int)

    #: Hauteurs montrées au moins, pour un clip de synthé qu'on dessine.
    EDIT_SPAN = 24
    #: Hauteur de la bande des numéros de mesure, au-dessus de la grille.
    HEAD = 14.0
    #: Largeur du clavier d'un clip de synthé, et hauteur de la bande des
    #: forces sous sa grille.
    KEYS_W = 52.0
    FORCE_H = 30.0
    #: Les touches noires d'une octave.
    _NOIRES = frozenset((1, 3, 6, 8, 10))

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._events: list = []
        self._pattern = None
        self._rows: list[str] = []
        self._steps = 16
        self._color = GOLD
        self._editable = False
        self._hover: tuple[str, int] | None = None
        #: La note qu'on est en train de tirer : (hauteur, départ, bout).
        self._drag: tuple[int, int, int] | None = None
        self._empty = (tr("Aucun clip choisi"),
                       tr("Choisissez une piste et un de ses clips"))
        self._playhead: float | None = None
        #: Plage de hauteurs d'un clip de synthé qu'on dessine : gardée d'un
        #: clic à l'autre, sans quoi la grille sautait dès qu'on retirait la
        #: note la plus haute.
        self._note_range: tuple[int, int] | None = None
        self._clip_id: int | None = None
        #: Les courbes d'automation du clip, ``{réglage: [(pas, valeur)]}``.
        self._automation: dict = {}
        #: Le ton du morceau : ``(tonique 0–11, gamme)`` et les notes de la
        #: gamme — la tonique se dore, la gamme s'éclaircit.
        self._key: tuple[int, str] | None = None
        self._scale_classes: frozenset[int] = frozenset()
        #: Une autre piste, montrée en fantôme : ``(notes, couleur, sa
        #: longueur en pas)``.
        self._ghost: tuple[list, str, int] | None = None
        #: Ce que le guide désigne : ``[(hauteur ou rangée, pas)]``, et un
        #: mot pour le dire.
        self._marks: list[tuple] = []
        self._mark_text = ""
        self.setMinimumHeight(150)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Expanding)

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(640, 220)

    def set_empty_text(self, title: str, detail: str = "") -> None:
        self._empty = (title, detail)
        self.update()

    def set_clip(self, clip, color: str = GOLD, rows=None,
                 editable: bool = False) -> None:
        """Montre ``clip`` (:class:`atelier.AtelierClip`) ; ``None`` vide la
        vue. ``rows`` donne l'ordre des rangées d'une batterie, du bas vers
        le haut ; une vue modifiable les montre toutes, même sans coup, pour
        qu'on puisse en ajouter."""
        self._color = color or GOLD
        self._editable = bool(editable) and clip is not None
        self._hover = None
        self._drag = None
        meme = clip is not None and id(clip) == self._clip_id
        self._clip_id = id(clip) if clip is not None else None
        self._automation = dict(getattr(clip, "automation", None) or {}) \
            if clip is not None else {}
        if clip is None:
            self._events, self._pattern, self._rows = [], None, []
            self._steps = 16
        else:
            self._steps = max(1, int(clip.bars) * 16)
            self._pattern = clip.pattern
            self._events = list(clip.events or [])
            if clip.pattern is not None:
                names = [r for r in (rows or []) if r and (
                    self._editable or r in clip.pattern.tracks)]
                names += [n for n in clip.pattern.tracks if n not in names]
                self._rows = names
            else:
                self._rows = []
                self._note_range = self._span_for(
                    self._note_range if meme and self._editable else None)
        self.setCursor(Qt.CursorShape.PointingHandCursor if self._editable
                       else Qt.CursorShape.ArrowCursor)
        self.update()

    def is_editable(self) -> bool:
        return self._editable

    def _span_for(self, kept: tuple[int, int] | None) -> tuple[int, int]:
        """Les hauteurs que montre un clip de synthé : celles de ses notes,
        une de plus de part et d'autre ; deux octaves au moins quand on le
        dessine, autour de ses notes ou du do 4 d'un clip vide."""
        notes = [int(e.note) for e in self._events]
        if notes:
            low, high = min(notes), max(notes)
        else:
            low = high = 60
        minimum = self.EDIT_SPAN if self._editable else 12
        if high - low < minimum - 1:
            centre = (high + low) // 2
            low, high = centre - minimum // 2, centre + minimum // 2
        low, high = max(0, low - 1), min(127, high + 1)
        if kept is not None:
            low, high = min(low, kept[0]), max(high, kept[1])
        return low, high

    def _note_geometry(self) -> tuple[QRectF, QRectF, float, float, int]:
        """``(zone, grille, largeur d'un pas, hauteur d'une note, plus basse
        note)`` d'un clip de synthé."""
        area = QRectF(self.rect()).adjusted(11, 11, -11, -11)
        low, high = self.note_range()
        grid = area.adjusted(self._keys_width(area), self.HEAD, 0,
                             -self._force_height(area))
        return (area, grid, grid.width() / float(self._steps),
                grid.height() / float(high - low + 1), low)

    def _keys_width(self, area: QRectF) -> float:
        """La largeur du clavier, à gauche de la grille."""
        return min(self.KEYS_W, area.width() * 0.11)

    def _force_height(self, area: QRectF) -> float:
        """La bande des forces, sous la grille — quand la vue est assez
        haute pour ne rien prendre aux notes. Elle ne dépend que de la
        hauteur : la grille ne saute pas quand on pose la première note."""
        return self.FORCE_H if area.height() >= 200 else 0.0

    def note_range(self) -> tuple[int, int]:
        """Les hauteurs que montre le rouleau : ``(la plus grave, la plus
        aiguë)``."""
        return self._note_range or self._span_for(None)

    def key_rect(self, note: int) -> QRectF:
        """La touche du clavier en face de la rangée ``note`` — vide pour
        une batterie, ou hors de ce que montre le rouleau."""
        if self._pattern is not None:
            return QRectF()
        low, high = self.note_range()
        if not low <= int(note) <= high:
            return QRectF()
        area, grid, _cell_w, row_h, _low = self._note_geometry()
        return QRectF(area.left(),
                      grid.bottom() - (int(note) - low + 1) * row_h,
                      grid.left() - area.left() - 4.0, row_h)

    # -- le ton, le fantôme, les marques ------------------------------------ #

    def set_key(self, root, scale: str = "") -> None:
        """Le ton du morceau : la tonique se dore sur le clavier et dans la
        grille, les notes de la gamme s'éclaircissent. ``None`` : sans ton,
        seuls les do se repèrent."""
        if root is None:
            self._key, self._scale_classes = None, frozenset()
        else:
            from ...core import theory

            tonique = int(root) % 12
            self._key = (tonique, str(scale or ""))
            self._scale_classes = frozenset(
                (tonique + ecart) % 12
                for ecart in theory.SCALES.get(str(scale or ""), ()))
        self.update()

    def key(self) -> tuple[int, str] | None:
        return self._key

    def set_ghost(self, events, color: str = "", steps: int = 0) -> None:
        """Montre les notes d'une autre piste en fantôme — un contour, à
        leur place dans le temps. ``steps`` : la longueur de son clip ; plus
        court que celui qu'on regarde, il se répète. ``None`` l'efface."""
        if not events:
            self._ghost = None
        else:
            self._ghost = (list(events), color or GOLD, max(0, int(steps)))
        self.update()

    def ghost_rects(self) -> list[QRectF]:
        """Où se dessine le fantôme. Une note hors de ce que montre le
        rouleau y est ramenée par octaves : elle garde son nom."""
        if self._ghost is None or self._pattern is not None \
                or self._clip_id is None:
            return []
        events, _color, tour = self._ghost
        _area, grid, cell_w, row_h, _low = self._note_geometry()
        low, high = self.note_range()
        departs = range(0, self._steps, tour) \
            if 0 < tour < self._steps else (0,)
        rects = []
        for depart in departs:
            for event in events:
                start = float(event.start) + depart
                if not 0 <= start < self._steps:
                    continue
                note = int(event.note)
                while note < low:
                    note += 12
                while note > high:
                    note -= 12
                if note < low:
                    continue
                length = min(float(event.length), self._steps - start)
                top = grid.bottom() - (note - low + 1) * row_h
                rects.append(QRectF(grid.left() + start * cell_w + 1, top + 1,
                                    max(4.0, length * cell_w - 2),
                                    max(4.0, row_h - 2)))
        return rects

    def set_marks(self, marks, text: str = "") -> None:
        """Ce que le guide désigne : ``[(hauteur, début)]`` — ``(rangée,
        début)`` pour une batterie —, cerclé d'ambre, et un mot pour le
        dire au-dessus de la première. Une liste vide efface."""
        self._marks = [tuple(m) for m in (marks or ()) if len(m) >= 2]
        self._mark_text = str(text or "") if self._marks else ""
        self.update()

    def marks(self) -> tuple[list[tuple], str]:
        return list(self._marks), self._mark_text

    def mark_rects(self) -> list[QRectF]:
        """Le cercle de chaque note désignée **qui existe encore** : une
        note corrigée depuis n'est plus à montrer."""
        if not self._marks or self._clip_id is None:
            return []
        rects = []
        if self._pattern is not None:
            _area, grid, cell_w, cell_h = self._drum_geometry()
            for row, start in self._marks:
                if row not in self._rows:
                    continue
                try:
                    start = float(start)
                except (TypeError, ValueError):
                    continue
                hit = next((s for s in self._pattern.tracks.get(row, [])
                            if abs(float(s.pos) - start) < 0.51), None)
                if hit is None:
                    continue
                col = max(0, min(self._steps - 1,
                                 int(round(float(hit.pos)))))
                index = self._rows.index(row)
                # Autour du pad du coup, pas de toute sa case : une
                # rangée haute donnait un cercle en fente.
                cote = max(2.0, min(cell_w, cell_h) * 0.78) + 8.0
                rects.append(QRectF(
                    grid.left() + (col + 0.5) * cell_w - cote / 2.0,
                    grid.bottom() - (index + 0.5) * cell_h - cote / 2.0,
                    cote, cote))
            return rects
        _area, grid, cell_w, row_h, _low = self._note_geometry()
        low, high = self.note_range()
        for note, start in self._marks:
            try:
                note, start = int(note), float(start)
            except (TypeError, ValueError):
                continue
            event = next((e for e in self._events if int(e.note) == note
                          and abs(float(e.start) - start) < 0.01), None)
            if event is None or not low <= note <= high:
                continue
            top = grid.bottom() - (note - low + 1) * row_h
            rects.append(QRectF(
                grid.left() + float(event.start) * cell_w, top,
                max(4.0, float(event.length) * cell_w),
                row_h).adjusted(-3, -3, 3, 3))
        return rects

    def force_rects(self) -> list[QRectF]:
        """La barre de force de chaque note, sous la grille, dans l'ordre
        des notes du clip — vide quand la vue n'a pas la place."""
        if self._pattern is not None or self._clip_id is None:
            return []
        area, grid, cell_w, _row_h, _low = self._note_geometry()
        if self._force_height(area) <= 0:
            return []
        bas = area.bottom()
        course = bas - (grid.bottom() + 8.0)
        large = max(2.0, min(5.0, cell_w - 2.0))
        rects = []
        for event in self._events:
            force = max(0, min(100, int(event.velocity)))
            haut = max(2.0, course * force / 100.0)
            rects.append(QRectF(grid.left() + float(event.start) * cell_w + 1,
                                bas - haut, large, haut))
        return rects

    def note_at(self, x: float, y: float) -> tuple[int, int] | None:
        """La case d'un synthé sous un point : ``(note, pas)``."""
        if self._pattern is not None or self._clip_id is None:
            return None
        _area, grid, cell_w, row_h, low = self._note_geometry()
        if not grid.contains(QPointF(x, y)) or cell_w <= 0 or row_h <= 0:
            return None
        col = int((x - grid.left()) // cell_w)
        note = low + int((grid.bottom() - y) // row_h)
        if not 0 <= col < self._steps:
            return None
        return note, col

    def note_center(self, note: int, step: int) -> QPointF:
        """Le centre de la case ``(note, step)`` — pour viser un clic."""
        _area, grid, cell_w, row_h, low = self._note_geometry()
        return QPointF(grid.left() + (int(step) + 0.5) * cell_w,
                       grid.bottom() - (int(note) - low + 0.5) * row_h)

    def rows(self) -> list[str]:
        """Les rangées d'une batterie, du bas vers le haut."""
        return list(self._rows)

    def _drum_geometry(self) -> tuple[QRectF, QRectF, float, float]:
        """``(zone, grille, largeur d'une case, hauteur d'une rangée)``."""
        area = QRectF(self.rect()).adjusted(11, 11, -11, -11)
        label_w = min(86.0, area.width() * 0.16)
        grid = area.adjusted(label_w, self.HEAD, 0, 0)
        rows = max(1, len(self._rows))
        return (area, grid, grid.width() / float(self._steps),
                grid.height() / float(rows))

    def cell_at(self, x: float, y: float) -> tuple[str, int] | None:
        """La case d'une batterie sous un point : ``(rangée, pas)``."""
        if self._pattern is None or not self._rows:
            return None
        _area, grid, cell_w, cell_h = self._drum_geometry()
        if not grid.contains(QPointF(x, y)) or cell_w <= 0 or cell_h <= 0:
            return None
        col = int((x - grid.left()) // cell_w)
        index = int((grid.bottom() - y) // cell_h)
        if not (0 <= col < self._steps and 0 <= index < len(self._rows)):
            return None
        return self._rows[index], col

    def cell_center(self, row: str, step: int) -> QPointF:
        """Le centre de la case ``(row, step)`` — pour viser un clic."""
        _area, grid, cell_w, cell_h = self._drum_geometry()
        index = self._rows.index(row)
        return QPointF(grid.left() + (int(step) + 0.5) * cell_w,
                       grid.bottom() - (index + 0.5) * cell_h)

    def _sounding(self, note: int, col: int) -> bool:
        """Une note de cette hauteur sonne-t-elle à cette case ?"""
        return any(int(e.note) == int(note)
                   and float(e.start) <= col < float(e.start) + float(e.length)
                   for e in self._events)

    def _column_at(self, x: float) -> int:
        """La colonne sous une abscisse, ramenée dans la grille."""
        _area, grid, cell_w, _row_h, _low = self._note_geometry()
        if cell_w <= 0:
            return 0
        return max(0, min(self._steps - 1, int((x - grid.left()) // cell_w)))

    def dragging(self) -> tuple[int, int, int] | None:
        """La note en train d'être tirée : (hauteur, départ, bout)."""
        return self._drag

    def mousePressEvent(self, event) -> None:  # noqa: N802 - API Qt
        # Sur une case vide d'un synthé, l'appui commence une note : la
        # tirer vers la droite lui donne sa longueur.
        if self._editable and self._pattern is None \
                and event.button() == Qt.MouseButton.LeftButton:
            case = self.note_at(event.position().x(), event.position().y())
            if case is not None and not self._sounding(*case):
                self._drag = (case[0], case[1], case[1])
                self.update()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - API Qt
        if not self._editable:
            return
        x, y = event.position().x(), event.position().y()
        if self._drag is not None:
            note, start, end = self._drag
            col = max(start, self._column_at(x))
            if col != end:
                self._drag = (note, start, col)
                self.update()
            return
        case = self.cell_at(x, y) if self._pattern is not None \
            else self.note_at(x, y)
        if case != self._hover:
            self._hover = case
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802 - API Qt
        if self._hover is not None:
            self._hover = None
            self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - API Qt
        drag, self._drag = self._drag, None
        x, y = event.position().x(), event.position().y()
        if self._editable and event.button() == Qt.MouseButton.LeftButton:
            if self._pattern is not None:
                case = self.cell_at(x, y)
                if case is not None:
                    self.hitToggled.emit(case[0], case[1])
            elif drag is not None and drag[2] > drag[1]:
                self.noteDrawn.emit(drag[0], drag[1], drag[2] - drag[1] + 1)
            else:
                case = self.note_at(x, y)
                if case is not None:
                    self.noteToggled.emit(case[0], case[1])
        elif self._editable and event.button() == Qt.MouseButton.RightButton:
            if self._pattern is not None:
                case = self.cell_at(x, y)
                if case is not None:
                    self.hitAccented.emit(case[0], case[1])
            else:
                case = self.note_at(x, y)
                if case is not None:
                    self.noteAccented.emit(case[0], case[1])
        if drag is not None:
            self.update()
        super().mouseReleaseEvent(event)

    def set_playhead(self, step: float | None) -> None:
        self._playhead = step
        self.update()

    def is_empty(self) -> bool:
        return not self._events and self._pattern is None

    # -- tracé --------------------------------------------------------------- #

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            area = QRectF(self.rect()).adjusted(1, 1, -1, -1)
            p.setPen(QPen(QColor(BORDER), 1))
            p.setBrush(QColor(PANEL_LO))
            p.drawRoundedRect(area, 12, 12)
            if self.is_empty() and not self._editable:
                self._paint_empty(p, area)
            elif self._pattern is not None:
                self._paint_drums(p, area.adjusted(10, 10, -10, -10))
            else:
                self._paint_notes(p, area.adjusted(10, 10, -10, -10))
            p.end()
        except Exception as exc:     # noqa: BLE001 - un tracé ne casse rien
            log.debug("vue du clip non tracée : %s", exc)

    def _paint_empty(self, p: QPainter, area: QRectF) -> None:
        title, detail = self._empty
        font = QFont(self.font())
        font.setPointSizeF(font.pointSizeF() * 1.15)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(PAD_WHITE))
        upper = QRectF(area.left(), area.center().y() - 26, area.width(), 24)
        p.drawText(upper, Qt.AlignmentFlag.AlignCenter, title)
        p.setFont(self.font())
        p.setPen(QColor(TEXT_SOFT))
        lower = QRectF(area.left(), area.center().y() + 2, area.width(), 22)
        p.drawText(lower, Qt.AlignmentFlag.AlignCenter, detail)

    def _grid(self, p: QPainter, area: QRectF, cell_w: float,
              beats: bool = True) -> None:
        """Les temps et les mesures, comme les colonnes de la machine."""
        for step in range(self._steps + 1):
            x = area.left() + step * cell_w
            if step % 16 == 0:
                p.setPen(QPen(QColor(mix(GOLD, PANEL_LO, 0.35)), 1.4))
            elif step % 4 == 0 and beats:
                p.setPen(QPen(QColor(mix(GREY, PANEL_LO, 0.55)), 1))
            else:
                continue
            p.drawLine(QPointF(x, area.top()), QPointF(x, area.bottom()))

    def _bar_numbers(self, p: QPainter, grid: QRectF, cell_w: float) -> None:
        """Le numéro de chaque mesure, au-dessus de son premier temps."""
        petite = QFont(self.font())
        petite.setPointSizeF(max(6.5, petite.pointSizeF() * 0.8))
        p.setFont(petite)
        p.setPen(QColor(TEXT_SOFT))
        for bar in range(self._steps // 16):
            p.drawText(QRectF(grid.left() + bar * 16 * cell_w + 3,
                              grid.top() - self.HEAD, 16 * cell_w - 4,
                              self.HEAD - 1),
                       Qt.AlignmentFlag.AlignLeft
                       | Qt.AlignmentFlag.AlignVCenter, str(bar + 1))
        p.setFont(self.font())

    def _paint_drums(self, p: QPainter, area: QRectF) -> None:
        rows = self._rows or ["?"]
        label_w = min(86.0, area.width() * 0.16)
        grid = area.adjusted(label_w, self.HEAD, 0, 0)
        cell_w = grid.width() / float(self._steps)
        cell_h = grid.height() / float(len(rows))
        pad = max(2.0, min(cell_w, cell_h) * 0.78)
        self._bar_numbers(p, grid, cell_w)
        if self._steps > 16:
            self._grid(p, grid, cell_w, beats=False)
        p.setFont(self.font())
        for index, name in enumerate(rows):
            # La rangée 0 en bas, comme sur la machine.
            top = grid.bottom() - (index + 1) * cell_h
            p.setPen(QColor(TEXT_SOFT))
            p.drawText(QRectF(area.left(), top, label_w - 6, cell_h),
                       Qt.AlignmentFlag.AlignRight
                       | Qt.AlignmentFlag.AlignVCenter, tr(name))
            hits = {}
            for step in self._pattern.tracks.get(name, []):
                hits[int(round(float(step.pos)))] = step
            for col in range(self._steps):
                rect = QRectF(grid.left() + col * cell_w
                              + (cell_w - pad) / 2.0,
                              top + (cell_h - pad) / 2.0, pad, pad)
                hit = hits.get(col)
                if hit is None:
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(PAD_OFF if (col // 4) % 2 == 0
                                      else mix(PAD_OFF, PANEL_LO, 0.4)))
                    p.drawRoundedRect(rect, pad * 0.22, pad * 0.22)
                else:
                    velocity = int(hit.velocity)
                    shade = mix(PANEL_LO, self._color,
                                0.45 + 0.55 * max(0, min(100, velocity))
                                / 100.0)
                    shade = _condition_shade(shade, hit)
                    shown = _condition_rect(rect, hit)
                    art.paint_pad(p, shown, shade, glow=0.0,
                                  radius=pad * 0.22, sheen=pad >= 8)
                    _paint_condition(p, rect, hit, pad * 0.22)
                if self._hover == (name, col):
                    p.setPen(QPen(QColor(GOLD), 1.6))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRoundedRect(rect, pad * 0.22, pad * 0.22)
        self._paint_marks(p, grid)
        self._paint_playhead(p, grid, cell_w)

    def _paint_rows(self, p: QPainter, grid: QRectF, row_h: float, low: int,
                    high: int) -> None:
        """Le fond des rangées : la tonique dorée, les notes de la gamme
        plus claires ; sans ton, les do seulement — on s'y repère."""
        p.setPen(Qt.PenStyle.NoPen)
        for note in range(low, high + 1):
            classe = note % 12
            if self._key is None:
                if classe:
                    continue
                fond = mix(PANEL_LO, PAD_WHITE, 0.05)
            elif classe == self._key[0]:
                fond = mix(PANEL_LO, GOLD, 0.20)
            elif classe in self._scale_classes:
                fond = mix(PANEL_LO, PAD_WHITE, 0.05)
            else:
                continue
            p.setBrush(QColor(fond))
            p.drawRect(QRectF(grid.left(),
                              grid.bottom() - (note - low + 1) * row_h,
                              grid.width(), row_h))

    def _paint_keys(self, p: QPainter, area: QRectF, grid: QRectF,
                    row_h: float, low: int, high: int) -> None:
        """Le clavier, à gauche de la grille : une touche par rangée, la
        tonique dorée ; les do et la tonique portent leur nom."""
        from ...core.theory import note_to_name

        large = grid.left() - area.left() - 4.0
        if large < 12:
            return
        petite = QFont(self.font())
        petite.setPointSizeF(max(6.0, min(petite.pointSizeF() * 0.72,
                                          row_h * 0.62)))
        petite.setBold(True)
        p.setFont(petite)
        for note in range(low, high + 1):
            classe = note % 12
            touche = QRectF(area.left(),
                            grid.bottom() - (note - low + 1) * row_h, large,
                            row_h)
            tonique = self._key is not None and classe == self._key[0]
            p.setPen(Qt.PenStyle.NoPen)
            if tonique:
                p.setBrush(QColor(GOLD_HI))
                p.drawRect(touche.adjusted(0, 0.5, 0, -0.5))
            elif classe in self._NOIRES:
                # Une touche noire, plus courte, dans le creux du clavier.
                p.setBrush(QColor("#232832"))
                p.drawRect(touche)
                p.setBrush(QColor("#11141A"))
                p.drawRoundedRect(QRectF(touche.left(), touche.top() + 0.5,
                                         touche.width() * 0.62,
                                         max(1.0, touche.height() - 1.0)),
                                  1.5, 1.5)
            else:
                p.setBrush(QColor("#D5D9E1"))
                p.drawRect(touche.adjusted(0, 0.5, 0, -0.5))
            if row_h >= 8.5 and (tonique or classe == 0):
                p.setPen(QColor(INK))
                p.drawText(touche.adjusted(2, 0, -3, 0),
                           Qt.AlignmentFlag.AlignRight
                           | Qt.AlignmentFlag.AlignVCenter,
                           note_to_name(note))
        p.setFont(self.font())

    def _paint_ghost(self, p: QPainter) -> None:
        """L'autre piste, en fantôme : des contours, sans corps."""
        rects = self.ghost_rects()
        if not rects:
            return
        couleur = QColor(self._ghost[1])
        corps = QColor(couleur)
        corps.setAlphaF(0.12)
        couleur.setAlphaF(0.85)
        p.setPen(QPen(couleur, 2.0))
        p.setBrush(corps)
        for rect in rects:
            p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 3, 3)

    def _paint_marks(self, p: QPainter, bounds: QRectF) -> None:
        """Ce que le guide désigne : cerclé d'ambre, et son mot au-dessus
        de la première note."""
        rects = self.mark_rects()
        if not rects:
            return
        p.save()
        try:
            halo = QColor(PAD_AMBER)
            halo.setAlphaF(0.16)
            for rect in rects:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(halo)
                p.drawRoundedRect(rect.adjusted(-2, -2, 2, 2), 7, 7)
                p.setPen(QPen(QColor(PAD_AMBER), 2.0))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), 5, 5)
            if self._mark_text:
                police = QFont(self.font())
                police.setPointSizeF(max(7.0, police.pointSizeF() * 0.82))
                police.setBold(True)
                p.setFont(police)
                mesure = QFontMetricsF(police)
                large = mesure.horizontalAdvance(self._mark_text) + 12
                haute = mesure.height() + 4
                premiere = min(rects, key=lambda r: (r.left(), r.top()))
                x = max(bounds.left(), min(bounds.right() - large,
                                           premiere.left()))
                y = premiere.top() - haute - 4
                if y < bounds.top():
                    y = premiere.bottom() + 4
                bulle = QRectF(x, y, large, haute)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(PAD_AMBER))
                p.drawRoundedRect(bulle, 4, 4)
                p.setPen(QColor(INK))
                p.drawText(bulle, Qt.AlignmentFlag.AlignCenter,
                           self._mark_text)
        finally:
            p.restore()

    def _paint_forces(self, p: QPainter, area: QRectF, grid: QRectF) -> None:
        """La force de chaque note, en barres sous la grille."""
        if self._force_height(area) <= 0:
            return
        petite = QFont(self.font())
        petite.setPointSizeF(max(6.0, petite.pointSizeF() * 0.68))
        petite.setBold(True)
        petite.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.2)
        petite.setCapitalization(QFont.Capitalization.AllUppercase)
        p.setFont(petite)
        p.setPen(QColor(TEXT_SOFT))
        p.drawText(QRectF(area.left(), grid.bottom() + 8,
                          grid.left() - area.left() - 6,
                          area.bottom() - grid.bottom() - 8),
                   Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                   tr("Force"))
        p.setPen(QPen(QColor(mix(PANEL_LO, GREY, 0.35)), 1))
        p.drawLine(QPointF(grid.left(), grid.bottom() + 4.5),
                   QPointF(grid.right(), grid.bottom() + 4.5))
        p.setPen(Qt.PenStyle.NoPen)
        for event, barre in zip(self._events, self.force_rects()):
            force = max(0, min(100, int(event.velocity)))
            p.setBrush(QColor(mix(PANEL_LO, self._color,
                                  0.45 + 0.55 * force / 100.0)))
            p.drawRoundedRect(barre, 1.2, 1.2)
        p.setFont(self.font())

    def _paint_notes(self, p: QPainter, area: QRectF) -> None:
        area, grid, cell_w, row_h, low = self._note_geometry()
        high = self.note_range()[1]
        self._bar_numbers(p, grid, cell_w)
        self._paint_rows(p, grid, row_h, low, high)
        self._paint_keys(p, area, grid, row_h, low, high)
        self._grid(p, grid, cell_w)
        if self._editable:
            # Un trait par demi-ton : de quoi viser une hauteur à la souris.
            p.setPen(QPen(QColor(mix(PANEL_LO, GREY, 0.25)), 1))
            for note in range(low + 1, high + 1):
                y = grid.bottom() - (note - low) * row_h
                p.drawLine(QPointF(grid.left(), y), QPointF(grid.right(), y))
        if self._editable and self._hover is not None \
                and isinstance(self._hover[0], int):
            note, col = self._hover
            top = grid.bottom() - (int(note) - low + 1) * row_h
            p.setPen(QPen(QColor(GOLD), 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(grid.left() + col * cell_w + 1, top + 1,
                                     max(3.0, cell_w - 2),
                                     max(3.0, row_h - 2)), 3, 3)
        self._paint_ghost(p)
        for event in self._events:
            top = grid.bottom() - (int(event.note) - low + 1) * row_h
            rect = QRectF(grid.left() + float(event.start) * cell_w + 1,
                          top + 1, max(3.0, float(event.length) * cell_w - 2),
                          max(3.0, row_h - 2))
            shade = mix(PANEL_LO, self._color,
                        0.5 + 0.5 * max(0, min(100, int(event.velocity)))
                        / 100.0)
            shade = _condition_shade(shade, event)
            radius = min(rect.height(), rect.width()) * 0.3
            art.paint_pad(p, _condition_rect(rect, event), shade, glow=0.0,
                          radius=radius, sheen=rect.height() >= 8)
            _paint_condition(p, rect, event, radius)
        self._paint_automation(p, grid, cell_w)
        if self._drag is not None:
            # La note qu'on tire : sa longueur se lit avant de la poser.
            note, start, end = self._drag
            top = grid.bottom() - (int(note) - low + 1) * row_h
            rect = QRectF(grid.left() + start * cell_w + 1, top + 1,
                          max(3.0, (end - start + 1) * cell_w - 2),
                          max(3.0, row_h - 2))
            fond = QColor(self._color)
            fond.setAlphaF(0.45)
            p.setPen(QPen(QColor(GOLD), 1.4))
            p.setBrush(fond)
            p.drawRoundedRect(rect, 3, 3)
        self._paint_marks(p, grid)
        self._paint_forces(p, area, grid)
        self._paint_playhead(p, grid, cell_w)

    def automation_points(self, param: str) -> list[QPointF]:
        """Les sommets de la courbe de ``param`` (vide sans courbe) : de
        quoi vérifier ce qu'on voit. Calculés à la demande : une vue sous le
        pli d'une zone qui défile n'est pas tracée, et a tout de même sa
        courbe."""
        nodes = self._automation.get(param)
        if not nodes or self._pattern is not None or self._clip_id is None:
            return []
        _area, grid, cell_w, _row_h, _low = self._note_geometry()
        return self._curve_points(param, nodes, grid, cell_w)

    def _curve_points(self, param: str, nodes, grid: QRectF,
                      cell_w: float) -> list[QPointF]:
        """Une courbe en marches : la valeur basse en bas de la grille."""
        from ...core import automation

        lo, hi = automation.bounds(param)

        def y_of(value):
            t = (float(value) - lo) / float(max(1, hi - lo))
            return grid.bottom() - 3 - t * (grid.height() - 6)

        points: list[QPointF] = []
        ordered = sorted(nodes)
        for index, (step, value) in enumerate(ordered):
            end = ordered[index + 1][0] if index + 1 < len(ordered) \
                else self._steps
            x0 = grid.left() + float(step) * cell_w
            x1 = grid.left() + float(min(end, self._steps)) * cell_w
            if points:
                points.append(QPointF(x0, points[-1].y()))
            points += [QPointF(x0, y_of(value)), QPointF(x1, y_of(value))]
        return points

    def _paint_automation(self, p: QPainter, grid: QRectF,
                          cell_w: float) -> None:
        """Les courbes d'automation du clip, en marches blanches par-dessus
        les notes ; leur nom en tête."""
        from ...core import automation

        if not self._automation:
            return
        p.save()
        try:
            font = QFont(p.font())
            font.setPointSizeF(max(7.0, font.pointSizeF() * 0.85))
            font.setBold(True)
            p.setFont(font)
            for rank, (param, nodes) in enumerate(sorted(
                    self._automation.items())):
                if not nodes:
                    continue
                points = self._curve_points(param, nodes, grid, cell_w)
                ink = QColor(PAD_WHITE)
                ink.setAlphaF(0.85)
                pen = QPen(ink, 1.8)
                p.setPen(pen)
                for a, b in zip(points, points[1:]):
                    p.drawLine(a, b)
                p.drawText(QRectF(grid.left() + 4, grid.top() + 2
                                  + rank * 14, grid.width() - 8, 14),
                           Qt.AlignmentFlag.AlignLeft
                           | Qt.AlignmentFlag.AlignVCenter,
                           automation.describe(param, nodes))
        finally:
            p.restore()

    def _paint_playhead(self, p: QPainter, grid: QRectF,
                        cell_w: float) -> None:
        if self._playhead is None:
            return
        # Blanche : les barres de mesure sont déjà dorées.
        x = grid.left() + (float(self._playhead) % self._steps) * cell_w
        p.setPen(QPen(QColor(PAD_WHITE), 2))
        p.drawLine(QPointF(x, grid.top() - self.HEAD + 2),
                   QPointF(x, grid.bottom()))


class SectionMatrix(QWidget):
    """Le morceau : pistes en rangées, sections en colonnes.

    Chaque case est le clip que la piste joue dans la section, à la couleur
    de sa partie : **ses notes en miniature** (:meth:`set_previews`) et sa
    lettre ; une case éteinte, la piste se tait. Un clic sur une case émet
    :attr:`cellClicked` — ou :attr:`cellOpened` quand la page a demandé
    qu'il **ouvre** le clip (:meth:`set_click_mode`) —, un clic sur
    l'en-tête d'une section :attr:`sectionClicked` ; un clic droit sur une
    case demande le menu de ses clips (:attr:`cellMenuRequested`).

    Devant chaque rangée, la piste : **son pad d'écoute**, comme la colonne
    des pads de la machine — allumé, elle s'entend ; éteint, elle se tait —,
    son nom et son son, puis les touches **M** et **S**. Un clic sur le pad
    ou sur M émet :attr:`muteToggled` ; sur S, un clic droit ou Maj+clic,
    :attr:`soloToggled` ; sur le nom, :attr:`trackSelected`. La page dit ce
    qui s'entend (:meth:`set_listening`), la piste choisie
    (:meth:`set_track`) et où en est l'écoute (:meth:`set_playing`).

    Tant que le morceau n'a qu'une section, une colonne en pointillé invite
    à la suite (:attr:`suiteClicked`). Les colonnes se serrent pour tenir
    dans la largeur offerte : ``COL_W`` et ``ROW_H`` se lisent sur la
    grille, pas sur sa classe.
    """

    cellClicked = pyqtSignal(int, int)          # section, piste (uid)
    #: Un clic sur une case, quand il ouvre le clip : section, piste (uid).
    cellOpened = pyqtSignal(int, int)
    sectionClicked = pyqtSignal(int)
    #: Un clic droit sur une case : section, piste (uid), point à l'écran.
    cellMenuRequested = pyqtSignal(int, int, object)
    #: Faire taire ou rendre une piste (uid) ; l'isoler ou rendre les autres.
    muteToggled = pyqtSignal(int)
    soloToggled = pyqtSignal(int)
    #: Un clic sur le nom d'une piste (uid) : la choisir.
    trackSelected = pyqtSignal(int)
    #: Un clic sur « la suite du morceau ».
    suiteClicked = pyqtSignal()

    LABEL_W = 184
    #: La colonne des noms s'élargit jusque-là quand la place reste : un
    #: preset s'appelle « 47 - STRANGE TALE 4 ».
    MAX_LABEL = 264
    HEAD_H = 30
    ROW_H = 38
    COL_W = 92
    #: Largeur d'une colonne : jamais moins, jamais plus — sauf pour une
    #: boucle d'une ou deux sections, qui montre ses notes en grand.
    MIN_COL = 64
    MAX_COL = 132
    WIDE_COL = 300
    #: Place gardée à « la suite du morceau ».
    SUITE_MIN = 170
    #: En dessous, une boucle répétée ne se lirait plus : elle se dessine
    #: une fois.
    MIN_REPEAT = 36.0
    _ROWS = {False: (38, 30), True: (28, 26)}   # compact -> rangée, en-tête

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tracks: list[tuple] = []    # uid, nom, couleur[, détail]
        self._sections: list[tuple[str, int, dict]] = []
        self._current = -1
        self._hover: tuple[int, int] | None = None
        self._origins: dict[tuple[int, str], bool] = {}
        #: Les notes de chaque clip, en miniature : ``{(uid, clé): [(x, y,
        #: largeur)]}``, de 0 à 1 ; et sa longueur en mesures.
        self._previews: dict[tuple[int, str], list] = {}
        self._clip_bars: dict[tuple[int, str], int] = {}
        #: Pistes muettes, et piste isolée s'il y en a une.
        self._muted: set[int] = set()
        self._solo: int | None = None
        self._track: int | None = None
        self._mode = "cycle"
        self._compact = False
        #: Section qu'on écoute, et où en est sa lecture (0 à 1).
        self._playing: tuple[int, float] | None = None
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Preferred,
                           QSizePolicy.Policy.Preferred)

    # -- ce qu'elle montre -------------------------------------------------- #

    def set_project(self, tracks, sections, current: int = -1,
                    existing: dict | None = None) -> None:
        """``tracks`` : ``[(uid, nom, couleur[, son])]`` ; ``sections`` :
        ``[(nom, mesures, {uid: clé})]`` ; ``existing`` : ``{(uid, clé):
        vrai}`` pour les clips venus de la carte (marqués d'un coin)."""
        self._tracks = [tuple(t) for t in tracks]
        self._sections = list(sections)
        self._current = int(current)
        self._origins = dict(existing or {})
        if self._track is not None and self._row_of(self._track) is None:
            self._track = None
        self._fit()
        self.updateGeometry()
        self.update()

    def set_previews(self, previews, bars=None) -> None:
        """Les notes de chaque clip : ``{(uid, clé): [(x, y, largeur)]}`` —
        ``x`` et ``largeur`` en fraction de la longueur du clip, ``y`` de
        0 (la plus grave) à 1. ``bars`` : ``{(uid, clé): mesures}`` ; un
        clip plus court que sa section s'y répète."""
        self._previews = {cle: list(notes or ())
                          for cle, notes in dict(previews or {}).items()}
        self._clip_bars = {cle: int(n) for cle, n in dict(bars or {}).items()
                           if n}
        self.update()

    def set_current(self, index: int) -> None:
        self._current = int(index)
        self.update()

    def set_track(self, uid) -> None:
        """La piste choisie — ``None`` : aucune."""
        uid = int(uid) if uid is not None else None
        if uid is not None and self._row_of(uid) is None:
            uid = None
        if uid != self._track:
            self._track = uid
            self.update()

    def track(self) -> int | None:
        return self._track

    def tracks(self) -> list[tuple]:
        """Les pistes montrées : ``(uid, nom, couleur, son)``."""
        return [(p[0], p[1], p[2], p[3] if len(p) > 3 else "")
                for p in self._tracks]

    def set_click_mode(self, mode: str) -> None:
        """``"cycle"`` : un clic sur une case change le clip joué
        (:attr:`cellClicked`) ; ``"open"`` : il ouvre le clip
        (:attr:`cellOpened`)."""
        self._mode = "open" if mode == "open" else "cycle"

    def click_mode(self) -> str:
        return self._mode

    def set_compact(self, compact: bool) -> None:
        """Des rangées serrées, pour une fenêtre basse."""
        self._compact = bool(compact)
        self.ROW_H, self.HEAD_H = self._ROWS[self._compact]
        self.updateGeometry()
        self.update()

    def set_listening(self, muted=(), solo: int | None = None) -> None:
        """Ce qui s'entend : les pistes ``muted`` se taisent ; ``solo``, si
        elle est donnée, joue seule."""
        self._muted = {int(uid) for uid in (muted or ())}
        self._solo = int(solo) if solo is not None else None
        self.update()

    def audible(self, uid: int) -> bool:
        """La piste s'entend-elle à l'écoute ?"""
        if self._solo is not None:
            return int(uid) == self._solo
        return int(uid) not in self._muted

    def set_playing(self, index: int | None, fraction: float = 0.0) -> None:
        """La section qu'on écoute, et l'avancement de sa lecture (0 à 1) ;
        ``None`` : plus rien ne joue."""
        nouveau = None if index is None else (
            int(index), max(0.0, min(1.0, float(fraction))))
        if nouveau != self._playing:
            self._playing = nouveau
            self.update()

    def playing(self) -> tuple[int, float] | None:
        return self._playing

    # -- géométrie ---------------------------------------------------------- #

    def _row_of(self, uid) -> int | None:
        return next((rang for rang, piste in enumerate(self._tracks)
                     if piste[0] == uid), None)

    def _wants_suite(self) -> bool:
        return len(self._sections) == 1 and bool(self._tracks)

    def _fit(self) -> None:
        """La largeur d'une colonne, d'après la place offerte — puis celle
        de la colonne des noms, à qui va ce qui reste."""
        nombre = max(1, len(self._sections))
        base = type(self).LABEL_W
        libre = self.width() - base - 12
        if self._wants_suite():
            libre -= self.SUITE_MIN + 10
        plafond = self.WIDE_COL if nombre <= 2 else self.MAX_COL
        self.COL_W = int(max(self.MIN_COL, min(plafond, libre // nombre)))
        # Seulement quand les colonnes ont toute leur largeur : avant, le
        # « reste » n'est que celui d'une division.
        reste = libre - nombre * self.COL_W if self.COL_W >= plafond else 0
        self.LABEL_W = base + int(max(0, min(self.MAX_LABEL - base, reste)))

    def resizeEvent(self, event) -> None:  # noqa: N802 - API Qt
        self._fit()
        super().resizeEvent(event)

    def _middle(self, row: int) -> float:
        return self.HEAD_H + (int(row) + 0.5) * self.ROW_H

    def label_center(self, row: int) -> QPointF:
        """Le centre du pad d'écoute de la rangée — pour viser un clic."""
        return QPointF(14.0, self._middle(row))

    def name_center(self, row: int) -> QPointF:
        """Le milieu du nom de la piste : un clic la choisit."""
        return QPointF(30.0 + (self.LABEL_W - 88.0) / 2.0, self._middle(row))

    def _key_rect(self, row: int, solo: bool) -> QRectF:
        gauche = self.LABEL_W - (30.0 if solo else 54.0)
        return QRectF(gauche, self._middle(row) - 9.0, 20.0, 18.0)

    def mute_center(self, row: int) -> QPointF:
        """Le milieu de la touche M de la rangée."""
        return self._key_rect(row, False).center()

    def solo_center(self, row: int) -> QPointF:
        """Le milieu de la touche S de la rangée."""
        return self._key_rect(row, True).center()

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        cols = max(1, len(self._sections))
        rows = max(1, len(self._tracks))
        return QSize(type(self).LABEL_W + cols * self.MIN_COL + 12,
                     self.HEAD_H + rows * self.ROW_H + 8)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return self.sizeHint()

    def cell_rect(self, col: int, row: int) -> QRectF:
        """La case de la section ``col`` et de la rangée ``row``."""
        return QRectF(self.LABEL_W + col * self.COL_W + 4,
                      self.HEAD_H + row * self.ROW_H + 3,
                      self.COL_W - 8, self.ROW_H - 6)

    _cell_rect = cell_rect

    def suite_rect(self) -> QRectF:
        """« La suite du morceau », à droite d'une boucle d'une section —
        vide dès que le morceau en a deux, ou que la place manque."""
        if not self._wants_suite():
            return QRectF()
        gauche = self.LABEL_W + self.COL_W + 10.0
        largeur = self.width() - 6.0 - gauche
        if largeur < 150:
            return QRectF()
        return QRectF(gauche, self.HEAD_H + 3.0, largeur,
                      len(self._tracks) * self.ROW_H - 6.0)

    def preview_rects(self, col: int, uid: int) -> list[QRectF]:
        """Où se dessinent les notes du clip que la piste ``uid`` joue dans
        la section ``col`` — vide sans clip, ou sans note."""
        row = self._row_of(uid)
        if row is None or not 0 <= int(col) < len(self._sections):
            return []
        _titre, bars, cells = self._sections[int(col)]
        key = cells.get(uid)
        notes = self._previews.get((uid, key)) if key else None
        if not notes:
            return []
        zone = self.cell_rect(int(col), row).adjusted(5, 5, -5, -5)
        if zone.width() < 6 or zone.height() < 4:
            return []
        tours = 1
        longueur = self._clip_bars.get((uid, key))
        if longueur and int(bars) >= 2 * longueur:
            tours = min(8, int(bars) // longueur)
            if zone.width() / tours < self.MIN_REPEAT:
                tours = 1
        pas = zone.width() / tours
        hauteur = max(2.0, min(4.0, zone.height() / 7.0))
        rects = []
        for tour in range(tours):
            for x, y, largeur in notes:
                x = max(0.0, min(1.0, float(x)))
                largeur = max(0.0, min(1.0 - x, float(largeur)))
                y = max(0.0, min(1.0, float(y)))
                large = max(2.0, largeur * pas - 1.0)
                gauche = min(zone.left() + (tour + x) * pas,
                             zone.right() - large)
                rects.append(QRectF(
                    gauche,
                    zone.bottom() - hauteur - y * (zone.height() - hauteur),
                    large, hauteur))
        return rects

    def _hit(self, x: float, y: float) -> tuple[int, int] | None:
        if x < self.LABEL_W:
            return None
        col = int((x - self.LABEL_W) // self.COL_W)
        if not 0 <= col < len(self._sections):
            return None
        if y < self.HEAD_H:
            return col, -1
        row = int((y - self.HEAD_H) // self.ROW_H)
        if not 0 <= row < len(self._tracks):
            return None
        return col, row

    def _label_hit(self, x: float, y: float) -> int | None:
        """La rangée dont on touche le pad, le nom ou les touches."""
        if not 0 <= x < self.LABEL_W or y < self.HEAD_H:
            return None
        row = int((y - self.HEAD_H) // self.ROW_H)
        return row if 0 <= row < len(self._tracks) else None

    def _label_part(self, x: float) -> str:
        """Ce qu'on touche dans la colonne des pistes : ``"pad"``,
        ``"name"``, ``"mute"`` ou ``"solo"``."""
        if x < 27:
            return "pad"
        if x >= self.LABEL_W - 32:
            return "solo"
        if x >= self.LABEL_W - 57:
            return "mute"
        return "name"

    # -- la souris ---------------------------------------------------------- #

    def tip_at(self, x: float, y: float) -> str:
        """Ce que fait un clic à cet endroit, en une phrase."""
        if self.suite_rect().contains(QPointF(x, y)):
            return tr("La suite du morceau : aller à l'étape Structurer, où "
                      "la boucle devient des sections")
        rangee = self._label_hit(x, y)
        if rangee is not None:
            return {
                "pad": tr("Le pad d'écoute : un clic fait taire la piste à "
                          "l'écoute de l'ordinateur, un clic droit l'isole"),
                "mute": tr("Muette : fait taire la piste à l'écoute de "
                           "l'ordinateur ; le morceau écrit garde toutes "
                           "ses pistes"),
                "solo": tr("Seule : n'écoute que cette piste ; un second "
                           "clic rend les autres"),
                "name": tr("Un clic choisit la piste : le plan de travail "
                           "montre ses clips et son son"),
            }[self._label_part(x)]
        touche = self._hit(x, y)
        if touche is None:
            return ""
        if touche[1] < 0:
            titre, mesures, _cases = self._sections[touche[0]]
            return plural(
                int(mesures),
                N_("« %s », %d mesure — un clic choisit la section"),
                N_("« %s », %d mesures — un clic choisit la section")
            ) % (titre, int(mesures))
        if self._mode == "open":
            return tr("Un clic ouvre le clip dans le plan de travail ; un "
                      "clic droit choisit le clip que la piste joue ici")
        return tr("Un clic fait jouer à la piste le clip suivant, puis le "
                  "silence ; un clic droit le choisit dans la liste")

    def event(self, event) -> bool:
        if event.type() == QEvent.Type.ToolTip:
            texte = self.tip_at(event.pos().x(), event.pos().y())
            if texte:
                QToolTip.showText(event.globalPos(), texte, self)
            else:
                QToolTip.hideText()
            return True
        return super().event(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - API Qt
        hit = self._hit(event.position().x(), event.position().y())
        if hit != self._hover:
            self._hover = hit
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802 - API Qt
        self._hover = None
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - API Qt
        gauche = event.button() == Qt.MouseButton.LeftButton
        droit = event.button() == Qt.MouseButton.RightButton
        if not gauche and not droit:
            return
        x, y = event.position().x(), event.position().y()
        if gauche and self.suite_rect().contains(QPointF(x, y)):
            self.suiteClicked.emit()
            return
        rangee = self._label_hit(x, y)
        if rangee is not None:
            uid = self._tracks[rangee][0]
            partie = self._label_part(x)
            maj = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
            if droit or maj or partie == "solo":
                self.soloToggled.emit(uid)
            elif partie == "name":
                self.trackSelected.emit(uid)
            else:
                self.muteToggled.emit(uid)
            return
        hit = self._hit(x, y)
        if hit is None:
            return
        col, row = hit
        if droit:
            if row >= 0:
                self.cellMenuRequested.emit(
                    col, self._tracks[row][0],
                    event.globalPosition().toPoint())
        elif row < 0:
            self.sectionClicked.emit(col)
        elif self._mode == "open":
            self.cellOpened.emit(col, self._tracks[row][0])
        else:
            self.cellClicked.emit(col, self._tracks[row][0])

    # -- tracé -------------------------------------------------------------- #

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            base = QFont(self.font())
            bold, petite = self._head_fonts()
            lettre = QFont(bold)
            lettre.setPointSizeF(max(6.5, base.pointSizeF() * 0.80))
            for row in range(len(self._tracks)):
                self._paint_track(p, row, base, bold, petite)
            durees = self.bars_shown(0)
            for col in range(len(self._sections)):
                self._paint_section(p, col, bold, petite, lettre, durees)
            self._paint_suite(p, petite)
            if self._playing is not None and self._tracks \
                    and 0 <= self._playing[0] < len(self._sections):
                # La tête de lecture traverse la colonne de la section
                # qu'on écoute.
                col, part = self._playing
                x = self.LABEL_W + col * self.COL_W + 4 \
                    + part * (self.COL_W - 8)
                p.setPen(QPen(QColor(PAD_WHITE), 2))
                p.drawLine(QPointF(x, self.HEAD_H - 2),
                           QPointF(x, self.HEAD_H
                                   + len(self._tracks) * self.ROW_H - 2))
            p.end()
        except Exception as exc:     # noqa: BLE001
            log.debug("matrice des sections non tracée : %s", exc)

    def _paint_track(self, p: QPainter, row: int, base: QFont, bold: QFont,
                     petite: QFont) -> None:
        """La piste devant sa rangée : pad d'écoute, nom, son, M et S."""
        piste = self._tracks[row]
        uid, name, color = piste[0], piste[1], piste[2]
        detail = piste[3] if len(piste) > 3 else ""
        top = self.HEAD_H + row * self.ROW_H
        milieu = self._middle(row)
        choisie = uid == self._track
        if choisie:
            # La piste choisie : une bande relevée, et un filet à sa couleur.
            bande = QRectF(2, top + 2, self.LABEL_W - 4, self.ROW_H - 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(mix(SURFACE_HI, color, 0.12)))
            p.drawRoundedRect(bande, 8, 8)
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(2, top + 7, 3, self.ROW_H - 14), 1.5,
                              1.5)
        # Le pad d'écoute : allumé, la piste s'entend ; cerclé de blanc,
        # elle joue seule ; éteint, elle se tait.
        pad = QRectF(6, milieu - 8, 16, 16)
        entendue = self.audible(uid)
        if entendue:
            art.paint_pad(p, pad, color, glow=0.0, radius=4.5)
        else:
            art.paint_off_pad(p, pad, diode=False, radius=4.5)
            cadre = QColor(color)
            cadre.setAlphaF(0.55)
            p.setPen(QPen(cadre, 1.2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(pad.adjusted(0.6, 0.6, -0.6, -0.6), 4, 4)
        if self._solo == uid:
            p.setPen(QPen(QColor(PAD_WHITE), 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(pad.adjusted(-2, -2, 2, 2), 6, 6)
        large = self.LABEL_W - 88.0
        deux = bool(detail) and not self._compact
        p.setFont(bold if choisie else base)
        p.setPen(QColor(PAD_WHITE if entendue else TEXT_SOFT))
        p.drawText(QRectF(30, top + (3 if deux else 0), large,
                          self.ROW_H / 2.0 + 2 if deux else self.ROW_H),
                   Qt.AlignmentFlag.AlignVCenter
                   | Qt.AlignmentFlag.AlignLeft,
                   p.fontMetrics().elidedText(
                       str(name), Qt.TextElideMode.ElideRight, int(large)))
        if deux:
            p.setFont(petite)
            p.setPen(QColor(TEXT_SOFT))
            p.drawText(QRectF(30, milieu, large, self.ROW_H / 2.0 - 3),
                       Qt.AlignmentFlag.AlignVCenter
                       | Qt.AlignmentFlag.AlignLeft,
                       p.fontMetrics().elidedText(
                           str(detail), Qt.TextElideMode.ElideRight,
                           int(large)))
        # M et S : allumées quand la piste est muette, ou seule.
        p.setFont(petite)
        for solo, signe, allumee, teinte in (
                (False, "M", uid in self._muted, PAD_AMBER),
                (True, "S", self._solo == uid, PAD_WHITE)):
            touche = self._key_rect(row, solo)
            if allumee:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(teinte))
            else:
                p.setPen(QPen(QColor(BORDER), 1))
                p.setBrush(QColor(SURFACE_HI))
            p.drawRoundedRect(touche.adjusted(0.5, 0.5, -0.5, -0.5), 5, 5)
            p.setPen(QColor(text_on(teinte) if allumee else TEXT_SOFT))
            p.drawText(touche, Qt.AlignmentFlag.AlignCenter, signe)

    @staticmethod
    def bars_fit(width: float, name: float, bars: float) -> bool:
        """La durée d'une section se montre-t-elle à côté de son nom, dans
        un en-tête de ``width`` px ? Le nom d'abord : il doit tenir entier —
        trois sections « Boucl… » ne se distinguaient plus."""
        return width - bars - 12 >= name

    def _head_fonts(self) -> tuple[QFont, QFont]:
        """Les polices de l'en-tête d'une section : son nom, sa durée."""
        base = QFont(self.font())
        bold = QFont(base)
        bold.setBold(True)
        petite = QFont(base)
        petite.setPointSizeF(max(6.5, base.pointSizeF() * 0.78))
        return bold, petite

    def _bars_text(self, col: int) -> str:
        """« 8 mes. » : la durée d'une section, abrégée — l'en-tête est
        étroit. Une seule mesure s'écrit en entier : l'anglais, lui,
        distingue « 1 bar » de « 8 bars »."""
        mesures = int(self._sections[col][1])
        return plural(mesures, N_("%d mesure"), N_("%d mes.")) % mesures

    def bars_shown(self, col: int) -> bool:
        """La durée de la section ``col`` se montre-t-elle à côté de son
        nom, à la largeur présente des colonnes ? Toutes, ou aucune : une
        section sur deux sans durée se lisait comme un oubli."""
        if not 0 <= int(col) < len(self._sections):
            return False
        bold, petite = self._head_fonts()
        nom, duree = QFontMetricsF(bold), QFontMetricsF(petite)
        return all(
            self.bars_fit(self.COL_W - 8,
                          nom.horizontalAdvance(str(self._sections[c][0])),
                          duree.horizontalAdvance(self._bars_text(c)) + 6)
            for c in range(len(self._sections)))

    def _paint_section(self, p: QPainter, col: int, bold: QFont,
                       petite: QFont, lettre: QFont, durees: bool) -> None:
        """L'en-tête d'une section, puis le clip de chaque piste."""
        title, bars, cells = self._sections[col]
        left = self.LABEL_W + col * self.COL_W
        head = QRectF(left + 4, 3, self.COL_W - 8, self.HEAD_H - 7)
        current = col == self._current
        p.setPen(QPen(QColor(GOLD if current else BORDER),
                      1.4 if current else 1))
        p.setBrush(QColor(mix(SURFACE_LO, GOLD, 0.18) if current
                          else SURFACE_LO))
        p.drawRoundedRect(head, 7, 7)
        mesures = self._bars_text(col)
        p.setFont(petite)
        place = p.fontMetrics().horizontalAdvance(mesures) + 6
        if durees:
            p.setPen(QColor(TEXT_SOFT))
            p.drawText(head.adjusted(4, 0, -6, 0),
                       Qt.AlignmentFlag.AlignVCenter
                       | Qt.AlignmentFlag.AlignRight, mesures)
        else:
            place = 0
        p.setFont(bold)
        p.setPen(QColor(PAD_WHITE))
        p.drawText(head.adjusted(7, 0, -place - 4, 0),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   p.fontMetrics().elidedText(
                       str(title), Qt.TextElideMode.ElideRight,
                       int(head.width() - place - 12)))
        if current and self._tracks:
            # La section choisie : une bande derrière sa colonne, qui
            # reste dans sa colonne — elle ne déteint pas sur les noms.
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(mix(SURFACE_LO, GOLD, 0.09)))
            p.drawRoundedRect(
                QRectF(left + 1, self.HEAD_H - 1, self.COL_W - 2,
                       len(self._tracks) * self.ROW_H + 2), 9, 9)
        for row, piste in enumerate(self._tracks):
            uid, color = piste[0], piste[2]
            rect = self.cell_rect(col, row)
            key = cells.get(uid)
            if key:
                # Une piste qui se tait garde ses clips, estompés : la
                # grille montre ce qu'on entend.
                entendue = self.audible(uid)
                p.setOpacity(1.0 if entendue else 0.32)
                art.paint_pad(p, rect, mix(color, PANEL_LO, 0.34), glow=0.0,
                              radius=7)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(mix(color, "#FFFFFF", 0.80)))
                for note in self.preview_rects(col, uid):
                    p.drawRoundedRect(note, 1.0, 1.0)
                if self._origins.get((uid, key)):
                    # Un coin clair : ce clip vient de la carte.
                    coin = QPainterPath(QPointF(rect.right() - 9, rect.top()
                                                + 1.5))
                    coin.lineTo(QPointF(rect.right() - 1.5, rect.top() + 1.5))
                    coin.lineTo(QPointF(rect.right() - 1.5, rect.top() + 9))
                    coin.closeSubpath()
                    p.setBrush(QColor(mix(color, "#FFFFFF", 0.65)))
                    p.drawPath(coin)
                p.setFont(lettre)
                large = p.fontMetrics().horizontalAdvance(str(key)) + 8
                pastille = QRectF(rect.left() + 2, rect.top() + 2,
                                  max(14.0, large),
                                  min(13.0, rect.height() - 4))
                fond = QColor(PANEL_LO)
                fond.setAlphaF(0.62)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fond)
                p.drawRoundedRect(pastille, 4, 4)
                p.setPen(QColor(PAD_WHITE))
                p.drawText(pastille, Qt.AlignmentFlag.AlignCenter,
                           str(key))
                p.setOpacity(1.0)
            else:
                art.paint_off_pad(p, rect, diode=False, radius=7)
            if self._hover == (col, row):
                p.setPen(QPen(QColor(GOLD), 1.8))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(rect, 7, 7)

    def _paint_suite(self, p: QPainter, petite: QFont) -> None:
        """« La suite du morceau » : une colonne en pointillé, tant que le
        morceau n'a qu'une section."""
        suite = self.suite_rect()
        if suite.isEmpty():
            return
        stylo = QPen(QColor(mix(SURFACE_LO, PAD_BLUE, 0.55)), 1.2,
                     Qt.PenStyle.DashLine)
        p.setPen(stylo)
        p.setBrush(QColor(mix(SURFACE_LO, PAD_BLUE, 0.05)))
        p.drawRoundedRect(suite, 9, 9)
        titre = QFont(petite)
        titre.setBold(True)
        titre.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.6)
        titre.setCapitalization(QFont.Capitalization.AllUppercase)
        p.setFont(titre)
        p.setPen(QColor(readable(PAD_BLUE, SURFACE_LO)))
        zone = suite.adjusted(12, 8, -12, -8)
        p.drawText(QRectF(zone.left(), zone.top(), zone.width(), 16),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   p.fontMetrics().elidedText(
                       tr("La suite du morceau"),
                       Qt.TextElideMode.ElideRight, int(zone.width())))
        if zone.height() > 44:
            p.setFont(petite)
            p.setPen(QColor(TEXT_SOFT))
            p.drawText(QRectF(zone.left(), zone.top() + 20, zone.width(),
                              zone.height() - 20),
                       int(Qt.AlignmentFlag.AlignTop
                           | Qt.AlignmentFlag.AlignLeft
                           | Qt.TextFlag.TextWordWrap),
                       tr("À l'étape Structurer, la boucle devient un "
                          "morceau : une entrée, une montée, un sommet, une "
                          "sortie."))
