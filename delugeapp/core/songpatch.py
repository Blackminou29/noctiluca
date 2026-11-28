# -*- coding: utf-8 -*-
"""Retoucher un morceau du Deluge dans une copie.

Le compositeur ouvre une boucle faite sur la machine, y corrige une note,
règle la gamme, double un clip pour en varier la fin — et veut retrouver
**son** morceau sur le Deluge, pas une reconstruction. Ce module écrit donc,
comme :mod:`.songinsert`, un **nouveau fichier** qui est l'original octet
pour octet, où seuls changent :

* l'attribut de notes des rangées retouchées, dans la balise que le morceau
  emploie déjà (``noteData``, ``noteDataWithLift``,
  ``noteDataWithSplitProb`` : :data:`~delugeapp.core.model.NOTE_BLOBS`) ;
* les rangées ajoutées — une hauteur que le clip ne jouait pas — et vidées ;
* la longueur d'un clip qu'on a rallongé ;
* ``rootNote`` et ``<modeNotes>``, quand la gamme est réglée.

Sons, réglages, automation, sections, arrangement : rien d'autre n'est
relu ni récrit, donc rien d'autre ne peut se perdre. Un morceau de n'importe
quel firmware se retouche ainsi, y compris les 3.0.4 que :mod:`.songinsert`
ne sait pas compléter.

Dans une rangée retouchée, **une note intacte garde son écriture au
caractère près** : la lecture de l'application ne retient pas tout (le bit 7
de la probabilité d'un morceau 1.3, « suit la précédente »), et ce qu'elle
ne retient pas ne doit pas disparaître. Une note dont seule la force ou la
durée change garde le reste de la sienne.

Comme pour un morceau complété, l'écriture est **prouvée**
(:func:`verify`) : défaire les remplacements redonne exactement les octets
d'origine, et le fichier neuf se relit comme l'original où l'on aurait posé,
dans l'arbre, ce que le plan annonce — et rien d'autre.

Mesuré sur la carte de l'utilisateur le 25 novembre 2026 (56 morceaux) et lu
dans le code du firmware de la machine (1.3, ``NoteRow::readFromFile``) :

* une rangée de synthé s'écrit ``y``, ``muted``, puis ses notes ; une rangée
  de kit ``muted``, ``colourOffset``, ses notes, ``drumIndex``, puis ses
  réglages. Une rangée sans note reste, sans l'attribut (434 sur la carte) ;
* les rangées d'un clip de synthé se suivent par hauteur croissante, et la
  machine **pousse vers le haut** celle qui arrive trop tard (``y = max(y,
  minY)``) : une rangée neuve s'insère à sa place ;
* ``<noteRows>`` est le dernier enfant d'un clip, quand il existe (deux
  clips sans rangée sur la carte) ;
* une note qui commence avant la fin de la précédente sur sa rangée est
  **ignorée** (``pos < minPos``) : la précédente est raccourcie ;
* ``rootNote`` vaut 0 à 11 dans 55 morceaux et 72 dans un : la tonique
  neuve garde l'octave de l'ancienne ;
* ``noteData`` se lit quelle que soit la version du morceau ; les notes
  avec « lift » datent du firmware 3.2.
"""

from __future__ import annotations

import copy
import logging
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from ..i18n import N_, plural, tr
from . import conditions, dxml, songinsert
from .model import (NOTE_BLOBS, _CLIP_TAGS, Note, Song, decode_notes,
                    encode_notes, note_blob_tag)
from .sdcard import SDCard, check_name
from .songinsert import (_children, _elements, _indent_of, _line_start,
                         _Span, _with_attrs)

log = logging.getLogger(__name__)

__all__ = ["Patch", "plan", "verify", "write"]

#: Tolérance sur une position en pas : les débuts de l'atelier sont des
#: nombres à virgule.
_EPS = 1e-6


@dataclass
class Patch:
    """Le plan d'un morceau retouché : ce qui change, et les octets."""

    #: Le morceau d'origine, et le fichier neuf.
    source: str = ""
    rel: str = ""
    lines: list[str] = field(default_factory=list)
    #: Les octets d'origine, lus une fois, et ceux du fichier neuf.
    data: bytes = b""
    out: bytes = b""
    #: ``(position dans l'original, octets d'origine, octets écrits)``.
    edits: list[tuple[int, bytes, bytes]] = field(default_factory=list)
    #: Rang du clip de session -> ``{y ou drumIndex: [Note]}`` : les rangées
    #: retouchées, telles que le fichier neuf les porte.
    notes: dict[int, dict[int, list[Note]]] = field(default_factory=dict)
    #: Les mêmes, comme elles s'écrivent : ``(balise, texte)`` — un texte
    #: vide pour une rangée vidée.
    blobs: dict[int, dict[int, tuple[str, str]]] = field(default_factory=dict)
    #: Rang -> longueur neuve d'un clip rallongé, en ticks.
    lengths: dict[int, int] = field(default_factory=dict)
    #: ``(tonique 0–11, modeNotes)`` à régler, ou ``None``.
    key: tuple[int, tuple[int, ...]] | None = None
    error: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.rel) and not self.error

    def text(self) -> str:
        return "\n".join(self.lines)


# --------------------------------------------------------------------------- #
# Les rangées d'un clip, telles qu'elles sont écrites
# --------------------------------------------------------------------------- #

@dataclass
class _Row:
    """Une rangée de notes dans le fichier."""

    span: _Span
    #: Hauteur (``y``) d'une rangée de synthé, son (``drumIndex``) d'une
    #: rangée de kit.
    key: int
    #: Balise de ses notes ; vide si la rangée n'en a pas.
    tag: str
    width: int
    #: Ses notes, et l'écriture de chacune. ``chunks`` vaut ``None`` quand
    #: le texte ne se découpe pas en notes entières : la rangée se lit, mais
    #: ne se retouche pas.
    notes: list[Note]
    chunks: list[str] | None


def _split(text: str, width: int) -> tuple[list[Note], list[str] | None]:
    """Les notes d'un attribut, et l'écriture de chacune."""
    body = (text or "").strip()
    if body[:2].lower() == "0x":
        body = body[2:]
    chunks = [body[i:i + width] for i in range(0, len(body), width)]
    notes: list[Note] = []
    for chunk in chunks:
        decoded = decode_notes("0x" + chunk, width=width) \
            if len(chunk) == width else []
        if len(decoded) != 1:
            return decode_notes(text, width=width), None
        notes.append(decoded[0])
    return notes, chunks


def _song_blob(spans: list[_Span], firmware: str) -> tuple[str, int]:
    """Balise et largeur des notes d'une rangée qui n'en a pas encore :
    celles que le morceau emploie déjà ; sinon celles de son firmware."""
    for span in spans:
        if span.name == "noteRow":
            for tag, width in NOTE_BLOBS:
                if tag in span.attrs:
                    return tag, width
    if firmware and dxml.version_older(firmware, "3.2.0"):
        return "noteData", 20
    return note_blob_tag(firmware)


def _read_rows(spans: list[_Span], clip: _Span, kit: bool,
               fallback: tuple[str, int]) -> tuple[_Span | None, list[_Row]]:
    """``(<noteRows>, rangées)`` d'un clip, dans l'ordre du fichier."""
    holder = next((s for s in _children(spans, clip)
                   if s.name == "noteRows"), None)
    rows: list[_Row] = []
    if holder is None:
        return None, rows
    for index, span in enumerate(s for s in _children(spans, holder)
                                 if s.name == "noteRow"):
        tag, width = next(((t, w) for t, w in NOTE_BLOBS if t in span.attrs),
                          ("", fallback[1]))
        notes, chunks = _split(span.attrs.get(tag, "") if tag else "", width)
        try:
            # Comme ``atelier.from_song`` : le son d'une rangée de kit est
            # son ``drumIndex``, sa place à défaut.
            key = int(span.attrs["drumIndex"]) if kit and "drumIndex" \
                in span.attrs else (index if kit
                                    else int(span.attrs.get("y", 0)))
        except ValueError:
            key = index if kit else 0
        rows.append(_Row(span, key, tag, width, notes, chunks))
    return holder, rows


# --------------------------------------------------------------------------- #
# Ce que le projet change dans un clip
# --------------------------------------------------------------------------- #

def _start(item, kit: bool) -> float:
    return float(item.pos if kit else item.start)


def _image(item, kit: bool) -> tuple:
    """Ce que l'atelier retient d'une note, sa place mise à part : durée,
    force, condition. Deux notes de même image sont, pour lui, la même."""
    length = int(item.length) if kit else round(float(item.length), 6)
    return (length, int(item.velocity),
            (int(getattr(item, "probability", 100) or 100),
             int(getattr(item, "iterance", 0) or 0),
             int(getattr(item, "fill", 0) or 0)))


def _shown(note: Note, per_step: float, kit: bool):
    """Une note du fichier, comme l'atelier l'a montrée à l'ouverture."""
    from . import atelier

    return (atelier._note_step(note, per_step) if kit
            else atelier._note_event(note, 0, per_step))


def _ticks(item, per_step: float, kit: bool) -> int:
    """La durée d'une note de l'atelier, en ticks du morceau."""
    if not kit:
        return max(1, int(round(float(item.length) * per_step)))
    steps = float(getattr(item, "length", 1) or 1)
    exact = float(getattr(item, "span", 0.0) or 0.0)
    # La durée exacte d'un coup lu dans un morceau, tant que sa durée en
    # pas est restée la sienne (comme ``songwriter.pattern_rows``).
    if exact > 0 and max(1, int(round(exact))) == int(steps):
        steps = exact
    return max(1, int(round(steps * per_step)))


def _folds(items: dict[int, list], loop: float, turns: int,
           kit: bool) -> bool:
    """Vrai si chaque tour de la boucle déroulée répète le premier."""
    for group in items.values():
        slices: dict[int, list[tuple]] = {}
        for item in group:
            turn = int((_start(item, kit) + _EPS) // loop)
            slices.setdefault(turn, []).append(
                (round(_start(item, kit) - turn * loop, 6),
                 _image(item, kit)))
        reference = sorted(slices.get(0, []))
        if any(turn >= turns for turn in slices) or any(
                sorted(slices.get(turn, [])) != reference
                for turn in range(1, turns)):
            return False
    return True


def _chunk(note: Note, width: int) -> str:
    return encode_notes([note], width=width)[2:]


def _row_chunks(wanted: list, row: _Row | None, width: int, per_step: float,
                kit: bool, period: int, length: int) -> list[str]:
    """L'écriture des notes ``wanted`` d'une rangée, note par note.

    Une note qui retrouve, à sa place — ou à la même place d'un tour
    précédent de la boucle, ``period`` ticks plus tôt —, une note d'origine
    de même image en reprend l'écriture telle quelle. Si seule sa force ou
    sa durée a changé, elle garde le reste. Sinon elle est écrite à neuf.
    """
    originals = row.notes if row is not None else []
    by_pos: dict[int, list[int]] = {}
    for index, note in enumerate(originals):
        by_pos.setdefault(int(note.pos), []).append(index)
    taken: set[tuple[int, int]] = set()
    out: list[str] = []
    for item in wanted:
        pos = int(round(_start(item, kit) * per_step))
        home = pos % period if period > 0 else pos
        found = next((i for i in by_pos.get(home, ())
                      if (i, pos) not in taken), None)
        image = _image(item, kit)
        if found is None:
            out.append(_chunk(Note(
                pos=pos, length=min(_ticks(item, per_step, kit),
                                    max(1, length - pos)),
                velocity=_velocity(item),
                condition=conditions.probability_byte(image[2][0]),
                lift=64, iterance=image[2][1], fill=image[2][2]), width))
            continue
        taken.add((found, pos))
        original, written = originals[found], row.chunks[found]
        before = _image(_shown(original, per_step, kit), kit)
        span = int(original.length) if image[0] == before[0] \
            else _ticks(item, per_step, kit)
        velocity = int(original.velocity) if image[1] == before[1] \
            else _velocity(item)
        if image[2] != before[2]:
            out.append(_chunk(Note(
                pos=pos, length=span, velocity=velocity,
                condition=conditions.probability_byte(image[2][0]),
                lift=int(original.lift or 64), iterance=image[2][1],
                fill=image[2][2]), width))
            continue
        # Chaque champ qui n'a pas changé garde ses caractères ; le reste de
        # l'écriture — lift, condition — suit tel quel.
        out.append(
            (written[0:8] if pos == int(original.pos)
             else "%08X" % (pos & 0xFFFFFFFF))
            + (written[8:16] if image[0] == before[0]
               else "%08X" % (span & 0xFFFFFFFF))
            + (written[16:18] if image[1] == before[1]
               else "%02X" % (velocity & 0xFF))
            + written[18:])
    return out


def _velocity(item) -> int:
    from .songwriter import file_velocity

    return file_velocity(item)


def _clean(chunks: list[str], length: int) -> list[str]:
    """Les notes d'une rangée retouchée, triées, dans le clip, sans
    chevauchement : la machine ignore une note qui commence avant la fin de
    la précédente — on raccourcit donc la première."""
    kept: list[list] = []                     # [position, durée, écriture]
    for chunk in sorted(chunks, key=lambda c: int(c[0:8], 16)):
        pos, span = int(chunk[0:8], 16), int(chunk[8:16], 16)
        if pos >= length or (kept and kept[-1][0] == pos):
            continue
        if kept and kept[-1][0] + kept[-1][1] > pos:
            kept[-1][1] = max(1, pos - kept[-1][0])
            kept[-1][2] = (kept[-1][2][:8] + "%08X" % kept[-1][1]
                           + kept[-1][2][16:])
        kept.append([pos, span, chunk])
    return [chunk for _pos, _span, chunk in kept]


def _clip_changes(clip, original, rows: list[_Row], labels: dict[str, int],
                  fallback: tuple[str, int], bar: int
                  ) -> tuple[dict[int, tuple[str, str]], int | None]:
    """Ce que le clip ``clip`` du projet change dans le clip ``original``
    du morceau : ``({rangée: (balise, texte neuf)}, longueur neuve ou
    None)``. ``ValueError`` si la retouche ne peut pas s'écrire."""
    from . import atelier

    kit = original.kind == "kit"
    per_step = bar / float(atelier.STEPS_PER_BAR)
    was = max(1, int(original.length))
    loop = was / per_step
    bars, turns = atelier._whole_bars(loop)

    items: dict[int, list] = {}
    if kit:
        tracks = clip.pattern.tracks if clip.pattern is not None else {}
        for label, steps in tracks.items():
            if not steps:
                continue
            if label not in labels:
                raise ValueError(tr("« %s » n'est pas une rangée du kit du "
                                    "morceau : la retouche ne peut pas "
                                    "l'écrire") % label)
            items.setdefault(labels[label], []).extend(steps)
    else:
        for event in clip.events:
            items.setdefault(int(event.note), []).append(event)
    for key in items:
        items[key] = sorted((i for i in items[key]
                             if -_EPS <= _start(i, kit) < clip.steps - _EPS),
                            key=lambda i: _start(i, kit))

    # Le clip garde sa longueur tant qu'on ne l'a pas rallongé : ni mesures
    # en plus, ni tour de boucle devenu différent des autres, ni note posée
    # après la fin d'une boucle qui ne faisait pas des mesures entières.
    grown = int(clip.bars) != bars
    if not grown and turns > 1:
        grown = not _folds(items, loop, turns, kit)
    if not grown and turns == 1:
        grown = any(_start(i, kit) >= loop - _EPS
                    for group in items.values() for i in group)
    length = int(clip.bars) * bar if grown else was
    window = float(clip.steps) if grown else loop

    by_key: dict[int, _Row] = {}
    for row in rows:
        if row.key in by_key:
            raise ValueError(tr("deux rangées du clip désignent le même "
                                "son : la retouche ne peut pas les "
                                "départager"))
        by_key[row.key] = row
    changed: dict[int, tuple[str, str]] = {}
    for key in sorted(set(items) | set(by_key)):
        row = by_key.get(key)
        wanted = [i for i in items.get(key, ())
                  if _start(i, kit) < window - _EPS]
        if row is None:
            if not wanted:
                continue
            if kit:
                raise ValueError(tr("le clip n'a pas de rangée pour ce son "
                                    "du kit : la retouche ne peut pas "
                                    "l'écrire"))
        if row is not None and row.chunks is None:
            # Une rangée qui ne se découpe pas en notes entières : on ne la
            # récrit pas, on vérifie seulement qu'on n'y a pas touché.
            if sorted((round(_start(i, kit), 6), _image(i, kit))
                      for i in wanted) != sorted(
                    (round(float(n.pos) / per_step, 6),
                     _image(_shown(n, per_step, kit), kit))
                    for n in row.notes):
                raise ValueError(tr("rangée de notes illisible : la "
                                    "retouche ne peut pas la récrire"))
            continue
        tag, width = (row.tag, row.width) if row is not None and row.tag \
            else fallback
        written = _row_chunks(wanted, row, width, per_step, kit,
                              was if grown else 0, length)
        if sorted(written) == sorted(row.chunks if row is not None else ()):
            continue
        written = _clean(written, length)
        changed[key] = (tag, "0x" + "".join(written) if written else "")
    return changed, (length if length != was else None)


# --------------------------------------------------------------------------- #
# Les octets
# --------------------------------------------------------------------------- #

def _set_notes(opening: bytes, had: str, tag: str, blob: str) -> bytes:
    """La balise ouvrante d'une rangée, ses notes remplacées, retirées
    (``blob`` vide) ou ajoutées à leur place — avant ``bendRange`` et
    ``drumIndex``, après le reste, comme ``NoteRow::writeToFile``."""
    if had:
        if blob:
            return _with_attrs(opening, {had: blob})
        return re.sub(rb'\s+' + re.escape(had.encode("ascii"))
                      + rb'\s*=\s*"[^"]*"', b"", opening, count=1)
    if not blob:
        return opening
    attr = tag.encode("ascii") + b'="' + blob.encode("ascii") + b'"'
    after = re.search(rb'(\s+)(?:bendRange|drumIndex)\s*=\s*"', opening)
    if after:
        return (opening[:after.start()] + after.group(1) + attr
                + opening[after.start():])
    last = re.search(rb'(\s+)[A-Za-z_][\w.:-]*\s*=\s*"[^"]*"(\s*/?>)$',
                     opening)
    if last:
        return (opening[:last.start(2)] + last.group(1) + attr
                + opening[last.start(2):])
    end = re.search(rb'\s*/?>$', opening)
    return opening[:end.start()] + b" " + attr + opening[end.start():]


def _row_text(key: int, tag: str, blob: str, indent: int, multiline: bool,
              eol: bytes) -> bytes:
    """Une rangée de synthé neuve, dans la mise en page de ses voisines."""
    y = b'y="%d"' % int(key)
    notes = tag.encode("ascii") + b'="' + blob.encode("ascii") + b'"'
    tabs = b"\t" * indent
    if multiline:
        return (tabs + b"<noteRow" + eol + tabs + b"\t" + y + eol
                + tabs + b"\t" + notes + b" />" + eol)
    return tabs + b"<noteRow " + y + b" " + notes + b" />" + eol


def _clip_edits(data: bytes, clip: _Span, holder: _Span | None,
                rows: list[_Row], blobs: dict[int, tuple[str, str]],
                length: int | None, eol: bytes
                ) -> list[tuple[int, bytes, bytes]]:
    """Les remplacements d'un clip : sa longueur, ses rangées retouchées,
    ses rangées neuves."""
    edits: list[tuple[int, bytes, bytes]] = []
    if length is not None:
        old = data[clip.start:clip.open_end]
        new = _with_attrs(old, {"length": str(int(length))})
        if new == old:
            raise ValueError(tr("clip sans longueur écrite : il ne se "
                                "rallonge pas"))
        edits.append((clip.start, old, new))
    by_key = {row.key: row for row in rows}
    fresh: list[tuple[int, str, str]] = []
    for key in sorted(blobs):
        tag, blob = blobs[key]
        row = by_key.get(key)
        if row is None:
            fresh.append((key, tag, blob))
            continue
        old = data[row.span.start:row.span.open_end]
        edits.append((row.span.start, old,
                      _set_notes(old, row.tag, tag, blob)))
    if not fresh:
        return edits

    model = next((r for r in rows if r.tag), rows[0] if rows else None)
    if holder is None:
        # Un clip sans rangée : ``<noteRows>`` en devient le dernier enfant.
        closing = b"</" + clip.name.encode("ascii") + b">"
        if clip.end == clip.open_end \
                or not data[:clip.end].endswith(closing):
            raise ValueError(tr("clip sans contenu : la retouche ne peut "
                                "pas y poser de notes"))
        depth = _indent_of(data, clip.start) + 1
        body = b"".join(_row_text(key, tag, blob, depth + 1, True, eol)
                        for key, tag, blob in fresh)
        edits.append((_line_start(data, clip.end - len(closing)), b"",
                      b"\t" * depth + b"<noteRows>" + eol + body
                      + b"\t" * depth + b"</noteRows>" + eol))
        return edits
    if holder.end == holder.open_end:
        raise ValueError(tr("clip sans contenu : la retouche ne peut pas y "
                            "poser de notes"))
    if model is not None:
        indent = _indent_of(data, model.span.start)
        multiline = b"\n" in data[model.span.start:model.span.open_end]
    else:
        indent, multiline = _indent_of(data, holder.start) + 1, True
    end = _line_start(data, holder.end - len(b"</noteRows>"))
    places: dict[int, list[bytes]] = {}
    for key, tag, blob in fresh:
        # Avant la première rangée plus haute : la machine relit les
        # rangées dans l'ordre et remonte celle qui arrive trop tard.
        above = next((r for r in rows if r.key > key), None)
        at = _line_start(data, above.span.start) if above is not None \
            else end
        places.setdefault(at, []).append(
            _row_text(key, tag, blob, indent, multiline, eol))
    edits.extend((at, b"", b"".join(texts)) for at, texts in places.items())
    return edits


def _root_note(current: str, tonic: int) -> int:
    """La tonique neuve, dans l'octave de l'ancienne."""
    value = int(str(current).strip())
    return value - value % 12 + int(tonic) % 12


def _key_edits(data: bytes, song: _Span, top: dict[str, _Span],
               key: tuple[int, tuple[int, ...]], eol: bytes
               ) -> list[tuple[int, bytes, bytes]]:
    tonic, mode = key
    modes = top.get("modeNotes")
    try:
        value = _root_note(song.attrs["rootNote"], tonic)
    except (KeyError, ValueError):
        raise ValueError(tr("morceau sans gamme écrite : elle ne se règle "
                            "pas")) from None
    if modes is None or modes.end == modes.open_end:
        raise ValueError(tr("morceau sans gamme écrite : elle ne se règle "
                            "pas"))
    edits: list[tuple[int, bytes, bytes]] = []
    old = data[song.start:song.open_end]
    new = _with_attrs(old, {"rootNote": str(value)})
    if new != old:
        edits.append((song.start, old, new))
    indent = _indent_of(data, modes.start)
    block = (b"<modeNotes>" + eol
             + b"".join(b"\t" * (indent + 1) + b"<modeNote>%d</modeNote>"
                        % int(n) + eol for n in mode)
             + b"\t" * indent + b"</modeNotes>")
    if block != data[modes.start:modes.end]:
        edits.append((modes.start, data[modes.start:modes.end], block))
    return edits


# --------------------------------------------------------------------------- #
# Le plan
# --------------------------------------------------------------------------- #

def _key_change(project, song: Song, firmware: str
                ) -> tuple[int, tuple[int, ...]] | None:
    """La gamme à régler, si celle du projet n'est plus celle qu'il a lue
    dans le morceau (:func:`atelier.from_song`)."""
    from . import atelier, theory

    style = project.style
    if (int(style.root) % 12, style.scale) == (int(song.root_note) % 12,
                                               atelier._scale_of(song)):
        return None
    # Sept valeurs exactement pour un morceau d'un firmware officiel ; la
    # gamme telle quelle pour un communautaire (``theory``).
    official = dxml.version_key(firmware)[0] == 0
    return int(style.root) % 12, tuple(theory.deluge_mode_notes(
        style.scale or "majeur", official=official))


def plan(sd: SDCard, project, name: str = "") -> Patch:
    """Le plan du morceau d'origine retouché par le projet — **rien n'est
    écrit**.

    Les clips du projet venus du morceau (``existing``) sont comparés,
    rangée par rangée, à ce que le fichier contient ; la gamme du projet à
    celle qu'il y a lue. Ce que le projet a de neuf — pistes, clips,
    sections — n'est pas l'affaire de la retouche (:mod:`.songinsert`).

    ``ValueError`` si le projet ne part pas d'un morceau, si rien n'est
    retouché, ou si une retouche ne peut pas s'écrire ainsi (une rangée que
    le kit du morceau n'a pas). ``Patch.error`` dit qu'un plan bâti n'a pas
    passé sa preuve.
    """
    from . import atelier, songwriter

    if not project.song_rel:
        raise ValueError(tr("ce projet ne part pas d'un morceau de la carte"))
    path = sd.abs(project.song_rel)
    data = path.read_bytes()
    doc = dxml.loads(data, path)
    if doc.root.tag != "song":
        raise ValueError(tr("ce fichier n'est pas un morceau"))
    if doc.dialect != "attr" or doc.preamble:
        raise ValueError(tr("morceau d'un ancien firmware (format 2.x)"))
    song = Song.from_xml(doc.root, doc.dialect)
    firmware = doc.firmware or ""
    spans = _elements(data)
    root = next((s for s in spans if s.name == "song" and s.depth == 0), None)
    if root is None:
        raise ValueError(tr("structure du morceau illisible"))
    top = {s.name: s for s in _children(spans, root)}
    session = [s for s in _children(spans, top["sessionClips"])
               if s.name in _CLIP_TAGS] if "sessionClips" in top else []
    if len(session) != len(song.clips):
        raise ValueError(tr("structure du morceau illisible"))
    eol = b"\r\n" if b"\r\n" in data else b"\n"
    fallback = _song_blob(spans, firmware)
    bar = song.ticks_per_bar

    patch = Patch(source=project.song_rel, data=data)
    touched: list[str] = []
    for track in project.tracks:
        if track.existing is None:
            continue
        for clip in track.clips:
            rank = clip.existing
            if rank is None:
                continue
            if not 0 <= int(rank) < len(session) \
                    or (song.clips[rank].kind == "kit") != track.is_drums:
                raise ValueError(tr("le morceau n'est plus celui que le "
                                    "projet a ouvert"))
            original = song.clips[rank]
            kit = original.kind == "kit"
            holder, rows = _read_rows(spans, session[rank], kit, fallback)
            labels: dict[str, int] = {}
            if kit:
                names = atelier._unique(atelier._kit_row_names(
                    doc.root, original.preset_name, original.preset_folder))
                for row in rows:
                    labels.setdefault(
                        names[row.key] if 0 <= row.key < len(names)
                        else tr("Rangée %d") % (row.key + 1), row.key)
            blobs, length = _clip_changes(clip, original, rows, labels,
                                          fallback, bar)
            if not blobs and length is None:
                continue
            patch.edits.extend(_clip_edits(data, session[rank], holder, rows,
                                           blobs, length, eol))
            if blobs:
                patch.blobs[rank] = blobs
                widths = dict(NOTE_BLOBS)
                patch.notes[rank] = {
                    key: decode_notes(blob, width=widths[tag])
                    for key, (tag, blob) in blobs.items()}
            if length is not None:
                patch.lengths[rank] = length
            line = plural(
                len(blobs),
                N_("%s, clip %s : %d rangée de notes retouchée"),
                N_("%s, clip %s : %d rangées de notes retouchées")) % (
                atelier.track_label(track), clip.key, len(blobs))
            if length is not None:
                mesures = length / float(bar)
                line += plural(mesures, N_(", longueur portée à %s mesure"),
                               N_(", longueur portée à %s mesures")) % (
                    "%g" % mesures)
            touched.append(line)

    patch.key = _key_change(project, song, firmware)
    if patch.key is not None:
        patch.edits.extend(_key_edits(data, root, top, patch.key, eol))
    if not patch.edits:
        raise ValueError(tr("rien n'est retouché : le projet ne change ni "
                            "les notes ni la gamme du morceau"))

    stem = name or Path(project.song_rel).stem
    try:
        patch.rel = songinsert.next_version(sd, stem) if not name \
            else songwriter.free_song_name(sd, stem)
    except ValueError as exc:
        patch.error = str(exc)
        return patch
    problems = check_name(Path(patch.rel).stem)
    if problems:
        patch.error = " ".join(problems)
        return patch
    patch.edits.sort(key=lambda e: e[0])
    patch.out = songinsert._applied(data, patch.edits)
    patch.lines = [
        tr("Nouveau fichier : %s") % patch.rel,
        tr("Le morceau %s reste tel quel ; le nouveau le reprend octet pour "
           "octet, sauf ce qui suit.") % Path(project.song_rel).stem]
    patch.lines.extend(touched)
    if patch.key is not None:
        from . import theory

        patch.lines.append(tr("Gamme réglée : %s %s") % (
            theory.note_to_name(patch.key[0], with_octave=False),
            tr(project.style.scale or "majeur")))
    patch.lines.append(tr("Sons, réglages, sections et arrangement : ceux "
                          "du morceau, inchangés."))
    patch.error = verify(data, patch)
    return patch


# --------------------------------------------------------------------------- #
# La preuve, et l'écriture
# --------------------------------------------------------------------------- #

def _expected(before: ET.Element, patch: Patch) -> ET.Element:
    """L'arbre du morceau d'origine où l'on a posé ce que le plan annonce
    — par l'arbre, sans passer par les octets."""
    root = copy.deepcopy(before)
    if patch.key is not None:
        tonic, mode = patch.key
        root.set("rootNote", str(_root_note(root.get("rootNote", "0"),
                                            tonic)))
        modes = root.find("modeNotes")
        for child in list(modes):
            modes.remove(child)
        for value in mode:
            ET.SubElement(modes, "modeNote").text = str(int(value))
    holder = root.find("sessionClips")
    clips = [c for c in (holder if holder is not None else ())
             if c.tag in _CLIP_TAGS]
    for rank, length in patch.lengths.items():
        clips[rank].set("length", str(int(length)))
    for rank, blobs in patch.blobs.items():
        clip = clips[rank]
        kit = clip.find("kitParams") is not None or any(
            "drumIndex" in r.attrib for r in clip.iter("noteRow"))
        rows = clip.find("noteRows")
        if rows is None:
            rows = ET.SubElement(clip, "noteRows")
        for key in sorted(blobs):
            tag, blob = blobs[key]
            found = None
            for index, row in enumerate(rows.findall("noteRow")):
                mine = int(row.get("drumIndex", index)) if kit \
                    else int(row.get("y", 0))
                if mine == key:
                    found = row
                    break
            if found is None:
                found = ET.Element("noteRow", {"y": str(int(key))})
                above = next((i for i, r in enumerate(list(rows))
                              if int(r.get("y", 0)) > key), len(rows))
                rows.insert(above, found)
            had = next((t for t, _w in NOTE_BLOBS if t in found.attrib), "")
            if blob:
                found.set(had or tag, blob)
            elif had:
                del found.attrib[had]
    return root


def verify(original: bytes, patch: Patch) -> str:
    """Rend ``""`` si le fichier du plan est l'original, ses seules
    retouches en plus.

    Deux preuves : défaire les remplacements redonne **exactement** les
    octets d'origine ; et le fichier neuf se relit comme l'arbre d'origine
    où l'on a posé, sans passer par les octets, les rangées, les longueurs
    et la gamme que le plan annonce — tout le reste identique.
    """
    if songinsert._undone(patch.out, patch.edits) != original:
        return tr("le fichier ne redonne pas l'original : rien n'est écrit")
    try:
        before = dxml.loads(original).root
        after = dxml.loads(patch.out).root
    except dxml.DelugeXMLError as exc:
        return tr("le fichier ne se relit pas : %s") % exc
    try:
        expected = _expected(before, patch)
    except (AttributeError, IndexError, ValueError):
        return tr("le fichier ne dit pas ce que le plan annonce : rien "
                  "n'est écrit")
    if not songinsert._same_tree(expected, after):
        return tr("le fichier ne dit pas ce que le plan annonce : rien "
                  "n'est écrit")
    return ""


def write(sd: SDCard, patch: Patch, apply: bool = False):
    """Écrit le morceau retouché — **simule** sans ``apply``.

    Rend un :class:`songwriter.SongWrite`. Le fichier est toujours nouveau :
    s'il est apparu entre le plan et l'écriture, rien n'est écrit.
    """
    result = songinsert._write_new(sd, patch.rel, patch.out, patch.lines,
                                   patch.error, apply)
    if result.applied:
        log.info("morceau retouché : %s depuis %s (%d clip(s), gamme %s)",
                 patch.rel, patch.source,
                 len(set(patch.blobs) | set(patch.lengths)),
                 "réglée" if patch.key is not None else "gardée")
    return result
