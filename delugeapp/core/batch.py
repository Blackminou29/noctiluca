# -*- coding: utf-8 -*-
"""Les opérations par lots : régler d'un coup le volume de presets de synthé,
de kits, ou des pistes de morceaux.

**Les morceaux, en place — la seule réécriture d'un morceau que fait
l'application.** La règle veut qu'un morceau ne soit jamais réécrit, faute
de pouvoir prouver qu'un aller-retour lecture/écriture par le modèle est
stable à l'octet. Le lot ne fait pas cet aller-retour : dix caractères pour
dix, la preuve qu'aucun autre octet ne change et que le texte récrit se
relève pareil (:func:`verify`), l'original gardé hors de la carte et remis
par :func:`undo`. L'utilisateur l'a choisi le 3 décembre 2026, plutôt
qu'une version neuve numérotée à côté de chaque morceau.

Un utilisateur l'a demandé (novembre 2026) : « ajuster le volume des synthés
et des kits sur tous les programmes […] on règle le volume une bonne fois
pour toutes, et comme tout le reste suit proportionnellement, on évite
d'avoir à tout modifier manuellement ». Un lot décale donc chaque volume du
**même écart en décibels** — les sons gardent leurs écarts entre eux —, ou
les met tous au même cran.

Trois temps, séparés :

* **lire** (:func:`survey`) — où le volume est écrit dans chaque fichier, à
  l'octet près ;
* **décider** (:func:`plan`) — un calcul pur, refait à chaque réglage, que la
  fenêtre montre avant toute écriture ;
* **écrire** (:func:`apply`) — l'original copié **hors de la carte**, puis
  les dix caractères de la valeur remplacés dans le **texte** du fichier ;
  rien d'autre n'est récrit, et c'est prouvé (:func:`verify`) avant que le
  fichier ne change. :func:`undo` remet les originaux.

Le lot ne relit ni ne récrit un fichier par le modèle : un aller-retour
lecture/écriture n'est pas prouvé stable à l'octet, et la règle de
non-destruction tient (la carte contient des mois de travail).

Mesuré sur la carte de l'utilisateur le 28 novembre 2026, et lu dans le
firmware de sa machine (1.3) :

* un **preset de synthé** a un volume, dans ``sound/defaultParams`` — en
  attribut (741 fichiers sur 912) ou en élément (171, écrits avant la 3.0) ;
* un **kit** a le sien dans ``kit/defaultParams`` ; chacune de ses rangées a
  le sien plus bas (``kit/soundSources/sound/defaultParams``), qui n'est pas
  touché ;
* dans un **morceau**, les réglages d'un instrument vivent dans **chaque
  clip** qui le joue : ``instrumentClip/soundParams`` pour un synthé,
  ``instrumentClip/kitParams`` pour un kit ; un instrument qu'aucun clip ne
  joue les garde chez lui (``instruments/…/defaultParams`` —
  ``Sound::writeToFile`` : ``if (paramManager)``). Le volume du morceau
  (``songParams``), celui des rangées d'un kit et le ``volume`` du
  compresseur de la réverbération ne sont pas des volumes de piste ;
* la valeur s'écrit toujours ``0x`` suivi de huit chiffres hexadécimaux
  (2 945 valeurs) ; un volume **automatisé** s'écrit en courbe — la valeur
  puis ses nœuds (9 valeurs) — et n'est pas décalé ;
* la loi (``getFinalParameterValueVolume``, la même pour le volume d'un son,
  d'un kit et du morceau) : le cran va de 0 à 50, et le niveau suit
  ``(cran / 25)²`` — quarante décibels par décade.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from ..i18n import N_, counted, decimal, tr
from .fixedpoint import INT32_MAX, from_unit, to_unit
from .sdcard import SDCard
from .songinsert import _Span, _elements

log = logging.getLogger(__name__)

__all__ = ["SHIFT_RANGE", "SHIFT_STEP", "KINDS", "ROLES", "KEPT",
           "AUTOMATED", "ODD_VALUE", "NO_VOLUME", "UNREADABLE", "CAPPED",
           "level_of", "raw_of", "shifted", "Setting", "Spot", "Reading",
           "read_spots", "survey", "Change", "Item", "Plan", "plan",
           "describe", "what", "levels", "item_text", "edit", "verify",
           "Outcome",
           "Batch", "apply",
           "batches", "last_batch", "undo"]

#: L'écart qu'un lot peut demander, en décibels, et son pas.
SHIFT_RANGE = (-12.0, 12.0)
SHIFT_STEP = 0.5
#: Ce sur quoi porte un lot, et les rôles des volumes qu'on y trouve : un
#: morceau a des pistes de synthé et des pistes de kit, réglées à part.
KINDS = ("synth", "kit", "song")
ROLES = {"synth": ("synth",), "kit": ("kit",), "song": ("synth", "kit")}
#: Lots gardés, pour [Annuler le dernier lot].
KEPT = 10

#: Ce qui est laissé, et pourquoi — dit dans l'aperçu.
AUTOMATED = N_("volume automatisé : laissé")
ODD_VALUE = N_("valeur illisible : laissée")
NO_VOLUME = N_("aucun volume : laissé")
UNREADABLE = N_("fichier illisible : laissé")
CAPPED = N_("bute au maximum")

_MAX = INT32_MAX
#: Le cran le plus haut de la machine.
_TOP = 50.0

_VALUE = re.compile(rb"0x[0-9A-Fa-f]{8}")
_CURVE = re.compile(rb"0x[0-9A-Fa-f]{8}(?:[0-9A-Fa-f]{16})+")
_ATTRIBUTE = re.compile(rb'\svolume\s*=\s*"([^"]*)"')
#: Le nom du dossier d'un lot : sa date à la seconde — seuls ceux-là sont
#: retirés quand il y en a trop.
_FOLDER = re.compile(r"^\d{8}-\d{6}(?:-\d+)?$")
#: Où va l'original d'un fichier mal écrit qu'on n'a pas pu remettre : un
#: dossier qui n'est pas celui d'un lot, et que le ménage n'efface donc pas.
_ASIDE = "a-remettre"


# --------------------------------------------------------------------------- #
# La loi du volume
# --------------------------------------------------------------------------- #

def level_of(raw: int) -> float:
    """Le cran d'un volume, de 0 à 50 — exact, pas arrondi : la machine
    affiche le plus proche. L'échelle est celle de l'éditeur de son
    (:func:`fixedpoint.to_display`) : le cran 40 d'un preset écrit par
    l'application se relit 40,0."""
    return to_unit(int(raw)) * _TOP


def raw_of(level: float) -> int:
    """La valeur d'un cran, bornée à l'échelle : au-delà de 50 elle bute,
    elle ne fait pas le tour."""
    return from_unit(float(level) / _TOP)


def _shift(raw: int, db: float) -> tuple[int, bool]:
    """``(valeur décalée de db décibels, a buté au cran 50)``. Un écart nul
    rend la valeur telle quelle, un volume nul reste nul : le cran est
    multiplié."""
    target = level_of(raw) * 10.0 ** (float(db) / 40.0)
    if target > _TOP:
        return _MAX, True
    return raw_of(target), False


def shifted(raw: int, db: float) -> int:
    """Le volume ``raw`` décalé de ``db`` décibels, par la loi de la
    machine : le niveau va comme le carré du cran, donc le cran est
    multiplié par ``10^(db / 40)``. Il bute au cran 50 ; un volume nul reste
    nul — un son muet ne se décale pas."""
    return _shift(raw, db)[0]


# --------------------------------------------------------------------------- #
# Lire : où le volume est écrit
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Setting:
    """Ce que fait le lot aux volumes d'un rôle : un décalage en décibels,
    ou — s'il est donné — un même cran pour tous."""

    shift: float = 0.0
    level: float | None = None

    def neutral(self) -> bool:
        """Ne change rien."""
        return self.level is None and not self.shift


@dataclass(frozen=True)
class Spot:
    """Un volume écrit dans un fichier : ``data[start:end]`` est le texte de
    sa valeur. ``role`` : ``"synth"`` ou ``"kit"`` ; ``owner`` : dans un
    morceau, le nom de l'instrument de la piste."""

    start: int
    end: int
    role: str
    owner: str
    raw: int


@dataclass
class Reading:
    """Un fichier relevé : ce qu'il était quand on l'a lu, et ses volumes.
    ``left`` : ce qui y est laissé, et pourquoi ; ``error`` : il n'a pas pu
    être lu, rien n'y sera fait."""

    rel: str
    size: int
    mtime_ns: int
    digest: str
    spots: list[Spot] = field(default_factory=list)
    left: list[str] = field(default_factory=list)
    error: str = ""


def _digest(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def _parents(spans: list[_Span]) -> list[int]:
    """Le rang du parent de chaque élément (−1 pour une racine)."""
    out: list[int] = []
    last: dict[int, int] = {}
    for rank, span in enumerate(spans):
        out.append(last.get(span.depth - 1, -1) if span.depth else -1)
        last[span.depth] = rank
    return out


def _children(spans: list[_Span], parents: list[int], rank: int):
    """Les enfants directs de l'élément de rang ``rank``."""
    end = spans[rank].end
    for other in range(rank + 1, len(spans)):
        if spans[other].start >= end:
            break
        if parents[other] == rank:
            yield spans[other]


def _text(data: bytes, span: _Span) -> tuple[int, int] | None:
    """La place du texte d'un élément, entre ses deux balises."""
    close = data.rfind(b"</", span.open_end, span.end)
    return None if close < 0 else (span.open_end, close)


def _named(span: _Span, keys: tuple[str, ...]) -> str:
    """Le nom que porte un élément, parmi ces attributs."""
    return next((span.attrs[key] for key in keys if span.attrs.get(key)), "")


def _holder(kind: str, spans: list[_Span], parents: list[int],
            rank: int) -> tuple[str, str] | None:
    """Cet élément porte-t-il un volume que le lot règle ? ``(rôle, nom de
    la piste)``, ou rien."""
    up = parents[rank]
    if up < 0:
        return None                     # une racine n'est le réglage de rien
    span, parent = spans[rank], spans[up]
    if kind in ("synth", "kit"):
        # Le volume du preset, du kit entier : pas celui d'une rangée, que
        # porte un <sound> plus bas.
        root = "sound" if kind == "synth" else "kit"
        # … et le son, le kit, est la **racine** du fichier : un morceau
        # relevé comme un preset n'a aucun volume de preset — un lot de
        # presets ne touche jamais un morceau, et cela tient au fichier,
        # pas à l'étiquette du lot.
        if span.name == "defaultParams" and parent.name == root \
                and parents[up] < 0:
            return kind, ""
    elif parent.name == "instrumentClip":
        # Les réglages d'un instrument vivent dans chaque clip qui le joue.
        role = {"soundParams": "synth", "kitParams": "kit"}.get(span.name)
        if role:
            return role, _named(parent, ("instrumentPresetName",
                                         "instrumentPresetSlot"))
    elif span.name == "defaultParams" and parent.name in ("sound", "kit") \
            and parents[up] >= 0 and spans[parents[up]].name == "instruments":
        # Un instrument qu'aucun clip ne joue garde ses réglages chez lui.
        return ("synth" if parent.name == "sound" else "kit",
                _named(parent, ("presetName", "name")))
    return None


def _volume_place(data: bytes, spans: list[_Span], parents: list[int],
                  rank: int) -> tuple[int, int] | None:
    """La place de la valeur du volume que porte cet élément — son attribut,
    sinon son élément enfant direct."""
    span = spans[rank]
    found = _ATTRIBUTE.search(data, span.start, span.open_end)
    if found:
        return found.start(1), found.end(1)
    for child in _children(spans, parents, rank):
        if child.name == "volume":
            return _text(data, child)
    return None


def read_spots(data: bytes, kind: str) -> tuple[list[Spot], list[str]]:
    """Les volumes que le lot règle dans ce fichier, et ce qu'il y laisse.

    Travaille sur les **octets** : quatre fichiers de la carte ne sont pas
    de l'UTF-8 valide, et c'est dans les octets qu'on écrira. Un volume
    n'est retenu que dans un porteur connu, reconnu par son chemin ; une
    valeur qui n'a pas la forme ``0x`` + huit chiffres est laissée, et dite.
    """
    if kind not in KINDS:
        raise ValueError(tr("nature de lot inconnue : %s") % kind)
    spans = _elements(data)
    parents = _parents(spans)
    spots: list[Spot] = []
    left: list[str] = []
    for rank in range(len(spans)):
        holder = _holder(kind, spans, parents, rank)
        if holder is None:
            continue
        place = _volume_place(data, spans, parents, rank)
        if place is None:
            continue
        value = data[place[0]:place[1]]
        if _VALUE.fullmatch(value):
            raw = int(value[2:], 16)
            spots.append(Spot(place[0], place[1], holder[0], holder[1],
                              raw - 2 ** 32 if raw > _MAX else raw))
        else:
            reason = AUTOMATED if _CURVE.fullmatch(value) else ODD_VALUE
            if reason not in left:
                left.append(reason)
    if not spots and not left:
        left.append(NO_VOLUME)
    return spots, left


def survey(sd: SDCard, kind: str, rels, progress=None,
           should_stop=None) -> list[Reading]:
    """Relève les fichiers ``rels`` de la carte, une lecture chacun. Un
    fichier absent ou illisible donne une lecture avec ``error``."""
    rels = list(rels)
    out: list[Reading] = []
    for rank, rel in enumerate(rels, 1):
        if should_stop is not None and should_stop():
            break
        path = sd.abs(rel)
        try:
            stamp = path.stat().st_mtime_ns
            data = path.read_bytes()
        except OSError as exc:
            out.append(Reading(rel, 0, 0, "", error=str(exc)))
        else:
            spots, left = read_spots(data, kind)
            out.append(Reading(rel, len(data), stamp, _digest(data), spots,
                               left))
        if progress is not None:
            progress(rank, len(rels), Path(rel).name)
    return out


# --------------------------------------------------------------------------- #
# Décider : le plan
# --------------------------------------------------------------------------- #

@dataclass
class Change:
    """Un volume à récrire : sa place, sa valeur d'après ; ``capped`` : il
    a buté au cran 50."""

    spot: Spot
    after: int
    capped: bool = False


@dataclass
class Item:
    """Ce qui arrive à un fichier : ses volumes à récrire, et ce qu'il faut
    en dire."""

    reading: Reading
    changes: list[Change] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def state(self) -> str:
        """``"change"`` : il sera récrit ; ``"same"`` : rien n'y change ;
        ``"left"`` : il n'a aucun volume que le lot puisse régler."""
        if self.changes:
            return "change"
        return "same" if self.reading.spots else "left"


_KIND_COUNTS = {
    "synth": (N_("%d preset change"), N_("%d presets changent")),
    "kit": (N_("%d kit change"), N_("%d kits changent")),
    "song": (N_("%d morceau change"), N_("%d morceaux changent")),
}
_ROLE_NAMES = {"synth": N_("pistes de synthé"), "kit": N_("pistes de kit")}


def describe(setting: Setting) -> str:
    """Un réglage, en clair : « −3 dB », « +4,5 dB », « au cran 25 »."""
    def number(value: float) -> str:
        value = abs(float(value))
        return "%d" % value if value == int(value) else decimal(value, 1)

    if setting.level is not None:
        return tr("au cran %s") % number(setting.level)
    if not setting.shift:
        return tr("inchangé")
    return tr("%s%s dB") % ("−" if setting.shift < 0 else "+",
                            number(setting.shift))


def what(kind: str, settings: dict[str, Setting]) -> str:
    """Ce que fait un lot, en clair : « −3 dB » pour des presets ou des
    kits ; pour des morceaux, rôle par rôle — « pistes de synthé −3 dB,
    pistes de kit +2 dB »."""
    roles = [role for role in ROLES[kind]
             if role in settings and not settings[role].neutral()]
    if kind != "song":
        return describe(settings[roles[0]]) if roles else tr("inchangé")
    return ", ".join(tr("%s %s") % (tr(_ROLE_NAMES[role]),
                                    describe(settings[role]))
                     for role in roles) or tr("inchangé")


@dataclass
class Plan:
    """Ce que le lot ferait : un fichier par ligne. Rien n'est écrit."""

    kind: str
    settings: dict[str, Setting]
    items: list[Item]

    def changed(self) -> list[Item]:
        """Les fichiers qui seront récrits."""
        return [item for item in self.items if item.changes]

    def counts(self) -> dict[str, int]:
        states = [item.state for item in self.items]
        return {"change": states.count("change"),
                "same": states.count("same"), "left": states.count("left"),
                "capped": sum(1 for item in self.items
                              if CAPPED in item.notes)}

    def summary(self) -> str:
        """« Volume −3 dB : 35 presets changent, 2 déjà au maximum. »"""
        one, many = _KIND_COUNTS[self.kind]
        changed = self.changed()
        parts = [counted(len(changed), one, many)]
        hit = sum(1 for item in changed if CAPPED in item.notes)
        full = sum(1 for item in self.items
                   if item.state == "same" and CAPPED in item.notes)
        same = self.counts()["same"] - full
        if hit:
            parts.append(counted(hit, N_("%d bute au maximum"),
                                 N_("%d butent au maximum")))
        if full:
            parts.append(tr("%d déjà au maximum") % full)
        if same:
            parts.append(counted(same, N_("%d inchangé"),
                                 N_("%d inchangés")))
        left = self.counts()["left"]
        if left:
            parts.append(counted(left, N_("%d laissé"), N_("%d laissés")))
        return tr("Volume %s : %s.") % (what(self.kind, self.settings),
                                        ", ".join(parts))

    def to_text(self) -> str:
        """Le plan en lignes, un fichier chacune — pour le journal."""
        song = self.kind == "song"
        return "\n".join("%s : %s" % (item.reading.rel, item_text(item, song))
                         for item in self.items)


_ROLE_SHORT = {"synth": N_("synthés"), "kit": N_("kits")}


def levels(item: Item, in_song: bool = False) -> tuple[str, str]:
    """Les crans d'un fichier, avant et après : « 40,0 » et « 28,3 » pour un
    preset ou un kit ; pour un morceau (``in_song``), l'étendue de ses
    pistes par rôle — « synthés 25,0–40,0 · kits 35,4 »."""
    after = {change.spot.start: change.after for change in item.changes}

    def text(value_of) -> str:
        parts = []
        for role in ROLES["song"]:
            values = [level_of(value_of(spot)) for spot in item.reading.spots
                      if spot.role == role]
            if not values:
                continue
            low, high = decimal(min(values), 1), decimal(max(values), 1)
            span = low if low == high else tr("%s–%s") % (low, high)
            parts.append(tr("%s %s") % (tr(_ROLE_SHORT[role]), span)
                         if in_song else span)
        return " · ".join(parts)

    return (text(lambda spot: spot.raw),
            text(lambda spot: after.get(spot.start, spot.raw)))


def item_text(item: Item, in_song: bool = False) -> str:
    """Ce qui arrive à un fichier, en une ligne : « 40,0 → 28,3 », puis ce
    qu'il faut en dire."""
    before, after = levels(item, in_song)
    line = before if before == after else tr("%s → %s") % (before, after)
    notes = ", ".join(tr(note) for note in item.notes)
    if line and notes:
        return tr("%s — %s") % (line, notes)
    return line or notes


def plan(kind: str, readings, settings: dict[str, Setting]) -> Plan:
    """Le plan d'un lot : pour chaque volume relevé, le réglage de son rôle.
    Un rôle sans réglage, ou au réglage neutre, ne bouge pas."""
    if kind not in KINDS:
        raise ValueError(tr("nature de lot inconnue : %s") % kind)
    items: list[Item] = []
    for reading in readings:
        item = Item(reading)
        if reading.error:
            item.notes.append(UNREADABLE)
        for spot in reading.spots:
            setting = settings.get(spot.role)
            if setting is None:
                continue
            if setting.level is not None:
                after, capped = raw_of(setting.level), False
            else:
                after, capped = _shift(spot.raw, setting.shift)
            if capped and CAPPED not in item.notes:
                item.notes.append(CAPPED)
            if after != spot.raw:
                item.changes.append(Change(spot, after, capped))
        item.notes.extend(reading.left)
        items.append(item)
    return Plan(kind, dict(settings), items)


# --------------------------------------------------------------------------- #
# Écrire, prouver, revenir
# --------------------------------------------------------------------------- #

def edit(data: bytes, changes) -> bytes:
    """Le texte du fichier, chaque volume remplacé par sa valeur d'après :
    dix caractères pour dix, la taille ne change pas."""
    out = bytearray(data)
    for change in changes:
        out[change.spot.start:change.spot.end] = \
            b"0x%08X" % (change.after & 0xFFFFFFFF)
    return bytes(out)


def verify(original: bytes, edited: bytes, kind: str, changes) -> str:
    """La preuve qu'une écriture ne change **que** les volumes voulus :
    même taille ; aucun octet ne diffère hors de leurs places ; et le relevé
    du texte récrit retrouve les mêmes volumes, aux valeurs voulues — huit
    chiffres hexadécimaux à la place de huit autres : ce qui se lisait se
    lit toujours. Rend ``""``, ou ce qui ne va pas."""
    if len(edited) != len(original):
        return tr("la taille du fichier changerait")
    cursor = 0
    places = sorted((c.spot.start, c.spot.end) for c in changes)
    for start, end in places + [(len(original), len(original))]:
        if original[cursor:start] != edited[cursor:start]:
            return tr("un octet changerait hors du volume")
        cursor = end
    wanted = {c.spot.start: c.after for c in changes}
    before, _left = read_spots(original, kind)
    after, _left = read_spots(edited, kind)
    if [(s.start, s.end, s.role, s.owner) for s in before] \
            != [(s.start, s.end, s.role, s.owner) for s in after]:
        return tr("le fichier récrit n'aurait plus les mêmes volumes")
    for was, now in zip(before, after):
        if now.raw != wanted.get(was.start, was.raw):
            return tr("un volume n'aurait pas la valeur voulue")
    return ""


@dataclass
class Outcome:
    """Ce qu'une écriture a fait : les fichiers récrits (ou remis), ceux qui
    sont laissés et pourquoi, le dossier du lot, et si on l'a arrêtée en
    chemin."""

    written: list[str] = field(default_factory=list)
    refused: list[tuple[str, str]] = field(default_factory=list)
    folder: Path | None = None
    undone: bool = False
    stopped: bool = False
    #: Une annulation a buté sur un fichier qu'elle pourra remettre plus
    #: tard (verrouillé, illisible pour l'instant) : le lot reste à annuler.
    pending: bool = False

    def summary(self) -> str:
        done = counted(len(self.written), N_("%d fichier remis"),
                       N_("%d fichiers remis")) if self.undone \
            else counted(len(self.written), N_("%d fichier récrit"),
                         N_("%d fichiers récrits"))
        if not self.refused:
            return done
        return tr("%s, %s") % (done, counted(
            len(self.refused), N_("%d laissé"), N_("%d laissés")))


@dataclass
class Batch:
    """Un lot gardé : son dossier, quand, sur quoi, avec quels réglages, et
    ses fichiers — ``rel``, ``avant`` et ``apres`` (empreintes), ``mtime_ns``
    (la date d'avant)."""

    folder: Path
    when: str
    kind: str
    settings: dict[str, Setting]
    files: list[dict]
    undone: bool = False
    #: La carte où le lot a été écrit (sa racine) : il ne s'annule que là.
    card: str = ""


class _Refused(Exception):
    """Un fichier que le lot laisse : la raison est son message."""


def _replace(path: Path, data: bytes, mtime_ns: int | None = None) -> None:
    """Écrit à côté puis remplace : le fichier est l'ancien ou le nouveau,
    jamais un entre-deux."""
    fd, name = tempfile.mkstemp(dir=str(path.parent), prefix=path.stem + ".",
                                suffix=".tmp")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp), str(path))
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:            # pragma: no cover - un reste, pas un mal
                log.warning("fichier temporaire laissé : %s", tmp)
    if mtime_ns:
        os.utime(path, ns=(mtime_ns, mtime_ns))


def _rank(name: str) -> tuple[str, int]:
    """L'ordre d'un dossier de lot : sa date, puis son numéro (« -2 »)."""
    base, _, more = name.partition("-")
    stamp, _, suffix = more.partition("-")
    return base + "-" + stamp, int(suffix) if suffix else 1


def _new_folder(store: Path, moment: datetime) -> Path:
    """Le dossier d'un lot, nommé à la seconde — sans le créer. Il se
    range **après** tous ceux qui existent : c'est l'ordre des dossiers qui
    dit le dernier lot et ceux que le ménage retire, et une horloge qui
    recule (changement d'heure, fuseau) ne doit pas faire passer le lot
    qu'on écrit pour le plus ancien."""
    name = moment.strftime("%Y%m%d-%H%M%S")
    known = [_rank(p.name) for p in store.iterdir()
             if p.is_dir() and _FOLDER.match(p.name)] \
        if store.is_dir() else []
    last = max(known, default=("", 0))
    if (name, 1) > last:
        return store / name
    return store / ("%s-%d" % (last[0], last[1] + 1))


def _save_journal(folder: Path, journal: dict) -> None:
    """Écrit le journal à côté, puis remplace l'ancien : une écriture coupée
    au milieu ne laisse pas un journal illisible — tout le lot serait sans
    retour."""
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / "journal.json.tmp"
    try:
        tmp.write_text(json.dumps(journal, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(str(tmp), str(folder / "journal.json"))
    finally:
        tmp.unlink(missing_ok=True)


def _discard(kept: Path) -> None:
    """Retire la copie gardée d'un fichier que le lot n'a pas récrit. Si
    elle ne se retire pas — tenue par un autre programme —, elle reste :
    une copie de trop hors de la carte, pas de quoi arrêter le lot."""
    try:
        kept.unlink(missing_ok=True)
    except OSError as exc:
        log.warning("copie gardée non retirée (%s) : %s", kept, exc)


def _forget(folder: Path, journal: dict, entry: dict) -> None:
    """Retire du journal un fichier que le lot n'a finalement pas récrit."""
    journal["files"].remove(entry)
    try:
        _save_journal(folder, journal)
    except OSError as exc:
        # Sa ligne reste au journal — sans conséquence : l'annulation passe
        # un fichier resté tel qu'avant le lot.
        log.warning("journal du lot non corrigé dans %s : %s", folder, exc)


def _set_aside(folder: Path, kept: Path, rel: str) -> Path:
    """Met à part l'original d'un fichier mal écrit qu'on n'a pas pu
    remettre : hors des dossiers de lots, là où rien ne l'effacera. Rend
    l'endroit où il est — resté sur place si même cela échoue."""
    aside = folder.parent / _ASIDE / folder.name / rel
    try:
        aside.parent.mkdir(parents=True, exist_ok=True)
        os.replace(str(kept), str(aside))
    except OSError as exc:
        log.error("original non mis à part (%s) : %s", kept, exc)
        return kept
    return aside


def _write(sd: SDCard, kind: str, item: Item, folder: Path,
           journal: dict) -> None:
    """Récrit un fichier : relu, comparé à l'aperçu, la preuve faite,
    l'original gardé, **sa ligne écrite au journal**, puis écrit et relu.

    La ligne précède l'écriture : si tout s'arrête net juste après, le
    fichier récrit a son retour ; s'arrêter juste avant laisse une ligne
    pour un fichier resté tel quel, que l'annulation passe. Un fichier que
    le lot n'a finalement pas récrit est retiré du journal."""
    rel = item.reading.rel
    path = sd.abs(rel)
    try:
        stamp = path.stat().st_mtime_ns
        data = path.read_bytes()
    except OSError as exc:
        raise _Refused(tr("illisible : %s") % exc) from exc
    if _digest(data) != item.reading.digest:
        raise _Refused(tr("a changé depuis l'aperçu"))
    edited = edit(data, item.changes)
    wrong = verify(data, edited, kind, item.changes)
    if wrong:
        raise _Refused(wrong)
    kept = folder / "fichiers" / rel
    try:
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_bytes(data)
        if kept.read_bytes() != data:
            raise OSError(tr("la copie n'est pas fidèle"))
    except OSError as exc:
        # Une copie infidèle ne reste pas : elle passerait pour l'original.
        _discard(kept)
        raise _Refused(tr("l'original n'a pas pu être gardé : %s")
                       % exc) from exc
    entry = {"rel": rel, "avant": _digest(data), "apres": _digest(edited),
             "mtime_ns": stamp}
    journal["files"].append(entry)
    try:
        _save_journal(folder, journal)
    except OSError as exc:
        journal["files"].remove(entry)
        _discard(kept)
        raise _Refused(tr("le journal du lot n'a pas pu être écrit : %s")
                       % exc) from exc
    try:
        _replace(path, edited)
    except OSError as exc:
        # Écrit à côté puis remplacé : sur un échec, le fichier est resté
        # l'ancien.
        _forget(folder, journal, entry)
        _discard(kept)
        raise _Refused(tr("écriture impossible : %s") % exc) from exc
    try:
        written = path.read_bytes()
    except OSError:
        written = None          # récrit, mais on ne sait pas ce qu'il contient
    if written == edited:
        return
    try:
        _replace(path, data, stamp)
    except OSError:
        aside = _set_aside(folder, kept, rel)
        _forget(folder, journal, entry)
        log.exception("original non remis : %s (gardé dans %s)", path, aside)
        raise _Refused(tr("le fichier écrit n'est pas celui voulu, et "
                          "l'original n'a pas pu être remis : il est "
                          "gardé dans %s") % aside) from None
    _forget(folder, journal, entry)
    _discard(kept)
    raise _Refused(tr("le fichier écrit n'était pas celui voulu : "
                      "l'original est remis"))


def _folders(store: Path) -> list[Path]:
    """Les dossiers de lots, du plus récent au plus ancien : nommés par
    leur date, et tenant un journal. Un dossier sans journal garde un
    original qu'on n'a pas pu remettre : ce n'est pas un lot, et il ne
    s'efface pas."""
    return sorted((p for p in store.iterdir()
                   if p.is_dir() and _FOLDER.match(p.name)
                   and (p / "journal.json").is_file()),
                  key=lambda p: _rank(p.name), reverse=True)


def _prune(store: Path) -> None:
    """Ne garde que les :data:`KEPT` derniers lots **de chaque nature** :
    des lots de presets ne chassent pas l'original d'un morceau. Un journal
    qui ne se lit pas compte à part."""
    seen: dict[str, int] = {}
    for folder in _folders(store):
        try:
            kind = str(json.loads((folder / "journal.json").read_text(
                encoding="utf-8")).get("kind", ""))
        except (OSError, ValueError, AttributeError):
            kind = "?"
        seen[kind] = seen.get(kind, 0) + 1
        if seen[kind] > KEPT:
            shutil.rmtree(folder, ignore_errors=True)


def apply(sd: SDCard, plan: Plan, store: Path, progress=None,
          should_stop=None, now: datetime | None = None) -> Outcome:
    """Écrit le lot : pour chaque fichier du plan qui change, l'original est
    copié dans ``store/<date>/fichiers/`` — **hors de la carte** —, puis le
    seul volume est récrit dans son texte, après preuve.

    Un fichier qui n'est plus celui de l'aperçu, qu'on ne peut pas garder,
    prouver ou écrire est **laissé**, et c'est dit (:attr:`Outcome.refused`).
    Le journal du lot est récrit à chaque fichier, **avant** de le toucher :
    un arrêt en chemin — demandé, ou tout net — laisse un lot qu'on peut
    annuler. ``store`` : où l'application range ses lots — le cœur ne le
    sait pas de lui-même.
    """
    sd.require_writable()
    # Un morceau aussi (3 décembre 2026, à sa demande) : en place, par le
    # même chemin — l'exception que la docstring du module explique.
    outcome = Outcome()
    todo = plan.changed()
    moment = now or datetime.now()
    folder = _new_folder(Path(store), moment)
    journal = {"version": 1, "when": moment.isoformat(),
               "kind": plan.kind, "card": str(sd.root),
               "settings": {role: {"shift": setting.shift,
                                   "level": setting.level}
                            for role, setting in plan.settings.items()},
               "files": [], "undone": False}
    for rank, item in enumerate(todo, 1):
        if should_stop is not None and should_stop():
            outcome.stopped = True
            break
        rel = item.reading.rel
        try:
            _write(sd, plan.kind, item, folder, journal)
        except _Refused as exc:
            outcome.refused.append((rel, str(exc)))
        else:
            outcome.written.append(rel)
        if progress is not None:
            progress(rank, len(todo), Path(rel).name)
    if journal["files"]:
        outcome.folder = folder
        _prune(Path(store))
    else:
        # Rien n'est écrit : pas de lot. Le dossier s'en va — sauf s'il
        # tient encore un original qu'on n'a pu ni remettre ni mettre à
        # part : c'est alors la seule bonne copie, et sans journal le
        # ménage ne le prendra jamais.
        (folder / "journal.json").unlink(missing_ok=True)
        if any(p.is_file() for p in folder.rglob("*")):
            outcome.folder = folder
        else:
            shutil.rmtree(folder, ignore_errors=True)
    log.info("lot de volume (%s) : %s", plan.kind, outcome.summary())
    return outcome


def batches(store: Path) -> list[Batch]:
    """Les lots gardés, du plus récent au plus ancien. Un dossier dont le
    journal ne se lit pas est passé."""
    store = Path(store)
    out: list[Batch] = []
    if not store.is_dir():
        return out
    for folder in _folders(store):
        try:
            journal = json.loads((folder / "journal.json").read_text(
                encoding="utf-8"))
            settings = {
                str(role): Setting(
                    float(value.get("shift") or 0.0),
                    None if value.get("level") is None
                    else float(value["level"]))
                for role, value in journal["settings"].items()}
            files = [dict(entry) for entry in journal["files"]]
            if not files:
                continue        # rien n'y a été récrit : ce n'est pas un lot
            out.append(Batch(folder, str(journal["when"]),
                             str(journal["kind"]), settings, files,
                             bool(journal.get("undone")),
                             str(journal.get("card") or "")))
        except (OSError, ValueError, KeyError, TypeError,
                AttributeError) as exc:
            log.warning("journal de lot illisible dans %s : %s", folder, exc)
    return out


def _same_card(noted: str, root) -> bool:
    """La carte notée au journal est-elle celle-ci ? (Un journal qui n'en
    note pas vaut pour toutes.)"""
    if not noted:
        return True
    return os.path.normcase(os.path.abspath(noted)) \
        == os.path.normcase(os.path.abspath(str(root)))


def last_batch(store: Path, sd: SDCard | None = None) -> Batch | None:
    """Le lot que [Annuler le dernier lot] remettrait : le plus récent qui
    n'est pas déjà annulé — avec ``sd``, parmi ceux écrits sur **cette**
    carte."""
    return next((lot for lot in batches(store) if not lot.undone
                 and (sd is None or _same_card(lot.card, sd.root))), None)


class _Later(_Refused):
    """Un fichier qu'une annulation laisse **pour l'instant** : ce qui l'a
    empêchée peut s'arranger, et le lot reste à annuler."""


def _put_back(path: Path, kept: Path, entry: dict) -> bool:
    """Remet l'original d'un fichier d'un lot. Vrai s'il est remis, faux
    s'il était déjà tel qu'avant le lot ; :class:`_Refused` s'il n'y a plus
    rien à faire pour lui, :class:`_Later` si l'on pourra réessayer."""
    try:
        current = _digest(path.read_bytes())
    except FileNotFoundError:
        raise _Refused(tr("n'existe plus")) from None
    except OSError as exc:
        raise _Later(tr("remise impossible : %s") % exc) from exc
    if current == entry.get("avant"):
        return False
    if current != entry.get("apres"):
        raise _Refused(tr("a changé depuis le lot"))
    try:
        original = kept.read_bytes()
    except FileNotFoundError as exc:
        raise _Refused(tr("remise impossible : %s") % exc) from exc
    except OSError as exc:
        raise _Later(tr("remise impossible : %s") % exc) from exc
    if _digest(original) != entry.get("avant"):
        raise _Refused(tr("l'original gardé n'est plus le bon"))
    try:
        _replace(path, original, int(entry.get("mtime_ns") or 0))
    except OSError as exc:
        raise _Later(tr("remise impossible : %s") % exc) from exc
    return True


def undo(sd: SDCard, batch: Batch, progress=None,
         should_stop=None) -> Outcome:
    """Remet les originaux d'un lot, fichier par fichier — seulement ceux
    qui sont encore tels que le lot les a laissés : un fichier changé depuis
    est laissé, et c'est dit. Chaque fichier remis retrouve aussi **sa date
    d'avant** : une copie de travail qui n'avait pas encore envoyé le lot au
    Deluge n'a alors plus rien à envoyer.

    Arrêtée en chemin, l'annulation laisse le lot **à annuler** : la
    reprendre remet le reste — un fichier déjà tel qu'avant le lot est
    passé sans un mot. De même quand une remise bute sur ce qui peut
    s'arranger (un fichier verrouillé, illisible pour l'instant :
    :attr:`Outcome.pending`). Le lot se referme quand il n'y a **plus rien
    à y faire** : chaque fichier est remis, l'était déjà, a changé depuis,
    n'existe plus, ou a perdu son original — sinon il resterait « le
    dernier lot » pour toujours, et cacherait ceux d'avant.

    Un lot ne s'annule que sur **sa** carte (``PermissionError`` ailleurs) :
    sur une copie d'avant le lot, tout y serait « déjà tel qu'avant ».
    """
    sd.require_writable()
    if not _same_card(batch.card, sd.root):
        raise PermissionError(tr("Ce lot a été écrit sur une autre carte : "
                                 "%s") % batch.card)
    outcome = Outcome(folder=batch.folder, undone=True)
    for rank, entry in enumerate(batch.files, 1):
        if should_stop is not None and should_stop():
            outcome.stopped = True
            break
        rel = str(entry.get("rel", ""))
        try:
            if _put_back(sd.abs(rel), batch.folder / "fichiers" / rel, entry):
                outcome.written.append(rel)
        except _Later as exc:
            outcome.pending = True
            outcome.refused.append((rel, str(exc)))
        except _Refused as exc:
            outcome.refused.append((rel, str(exc)))
        if progress is not None:
            progress(rank, len(batch.files), Path(rel).name)
    if not outcome.stopped and not outcome.pending:
        try:
            journal = json.loads((batch.folder / "journal.json").read_text(
                encoding="utf-8"))
            journal["undone"] = True
            _save_journal(batch.folder, journal)
        except (OSError, ValueError) as exc:
            log.warning("lot non marqué annulé dans %s : %s", batch.folder,
                        exc)
    log.info("lot annulé (%s) : %s", batch.kind, outcome.summary())
    return outcome
