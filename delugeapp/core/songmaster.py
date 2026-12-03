# -*- coding: utf-8 -*-
"""Le master du Deluge : ce que la machine porte pour le morceau entier.

Deux choses, dans le fichier d'un morceau :

* sa **réverbération** (``<reverb>``) — modèle, taille (``roomSize``),
  amortissement (``dampening``), largeur (``width``, la diffusion en
  modèle Mutable), filtres, place, et sa pompe (le sous-élément
  ``<compressor>``) ;
* son **compresseur maître** (``<audioCompressor>``, ``songCompressor``
  avant la 1.0), qui tourne toujours.

:class:`SongMaster` garde ces attributs **tels que le fichier les écrit** ;
:class:`.mixer.DelugeMaster` dit ce que la sortie de la console veut en
changer, au cran de la machine, ou rien. :func:`applied` pose l'un sur
l'autre ; l'écoute (:func:`reverb_settings`, :func:`compressor`) et
l'écriture (:mod:`.songwriter`) lisent le même résultat.

Lois du firmware 1.3.0 :

* réverbération : cran = ``round(valeur / 2³¹ × 50)`` ; un morceau **sans
  attribut** ``model`` est en Freeverb (``song.cpp`` l.1445-1447) ; une
  largeur au minimum se lit au maximum (l.1474-1477) ;
* compresseur : le seuil est l'attribut ``thresh`` — bouton ``L << 24``
  (0 à 128), affiché ``L × 50 / 128`` ; rapport, attaque, relâche,
  passe-haut et mélange sont des boutons ``k << 24`` (0 à 127).

Mesuré sur sa carte le 28 novembre (``c4c_mesure_master.py``) : 40 de ses
56 morceaux sont des 3.0.4 sans ``model`` ni ``<audioCompressor>``, 11 sont
en Mutable, 5 en Freeverb déclaré ; aucun ne règle le compresseur maître.

Sans Qt.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

from ..i18n import decimal, tr
from . import dsp, dxml

__all__ = ["REVERB", "REVERB_COMPRESSOR", "AUDIO_COMPRESSOR", "SongMaster",
           "KEYS", "ADVANCED", "KNOBS", "new", "read", "model", "carried",
           "shown", "changes", "applied", "reverb_settings", "compressor",
           "describe"]

# --------------------------------------------------------------------------- #
# Un morceau neuf : ``SONGS/DEFAULT.XML`` de la carte (c1.2.1)
# --------------------------------------------------------------------------- #

REVERB = (("roomSize", "1288490112"), ("dampening", "1546188288"),
          ("width", "2147483647"), ("hpf", "0"), ("pan", "0"),
          ("model", "1"))
REVERB_COMPRESSOR = (("attack", "0"), ("release", "0"),
                     ("volume", "-21474836"), ("shape", "-601295438"),
                     ("syncLevel", "4"))
AUDIO_COMPRESSOR = (("attack", "83886080"), ("release", "83886080"),
                    ("thresh", "0"), ("ratio", "1073741824"),
                    ("compHPF", "0"), ("compBlend", "2147483647"))

INT32_MAX = (1 << 31) - 1
_FULL = float(1 << 31)


@dataclass
class SongMaster:
    """Les attributs que le fichier d'un morceau porte pour le morceau
    entier, dans l'ordre où il les écrit. Vides : le fichier n'en dit rien
    (les valeurs du firmware valent alors)."""

    reverb: dict[str, str] = field(default_factory=dict)
    reverb_compressor: dict[str, str] = field(default_factory=dict)
    compressor: dict[str, str] = field(default_factory=dict)


def new() -> SongMaster:
    """Ce que porte un morceau neuf."""
    return SongMaster(dict(REVERB), dict(REVERB_COMPRESSOR),
                      dict(AUDIO_COMPRESSOR))


def _attrs(el) -> dict[str, str]:
    """Les attributs d'un élément, quel que soit le dialecte du fichier
    (attributs, ou enfants de l'ancien dialecte)."""
    if el is None:
        return {}
    out = dict(el.attrib)
    for child in el:
        if len(child) == 0 and child.tag not in out:
            out[child.tag] = (child.text or "").strip()
    return out


def read(root) -> SongMaster:
    """Ce que le ``<song>`` ``root`` porte pour le morceau entier."""
    reverb = dxml.get_child(root, "reverb")
    inner = dxml.get_child(reverb, "compressor") if reverb is not None \
        else None
    comp = dxml.get_child(root, "audioCompressor")
    if comp is None:
        comp = dxml.get_child(root, "songCompressor")
    rev = _attrs(reverb)
    rev.pop("compressor", None)
    return SongMaster(rev, _attrs(inner), _attrs(comp))


def _int(text, default: int) -> int:
    try:
        value = int(str(text).strip(), 0)
    except (TypeError, ValueError):
        return int(default)
    if value >= 1 << 31:
        value -= 1 << 32
    return value


def model(master: SongMaster) -> int:
    """0 Freeverb, 1 Mutable, 2 Digital — Freeverb sans attribut."""
    return max(0, min(2, _int(master.reverb.get("model"), 0)))


# --------------------------------------------------------------------------- #
# Les boutons
# --------------------------------------------------------------------------- #

#: Les boutons de la sortie, dans l'ordre de la console.
KEYS: tuple[str, ...] = ("comp", "room")
#: Ceux du niveau avancé.
ADVANCED: tuple[str, ...] = ("comp_ratio", "comp_attack", "comp_release",
                             "comp_hpf", "comp_blend", "damping", "width")
#: Les boutons du compresseur, de 0 à 127, et leur attribut.
KNOBS: dict[str, str] = {"comp_ratio": "ratio", "comp_attack": "attack",
                         "comp_release": "release", "comp_hpf": "compHPF",
                         "comp_blend": "compBlend"}
#: Les réglages de la réverbération, de 0 à 50, et leur attribut.
_REVERB_KEYS: dict[str, str] = {"room": "roomSize", "damping": "dampening",
                                "width": "width"}
#: Les valeurs d'un compresseur dont le fichier ne dit rien.
_COMP_DEFAULTS = dict(AUDIO_COMPRESSOR)


def _raw(master: SongMaster, key: str) -> int:
    """La valeur brute de l'attribut derrière ``key``."""
    if key == "comp":
        return _int(master.compressor.get("thresh", _COMP_DEFAULTS["thresh"]),
                    0)
    if key in KNOBS:
        name = KNOBS[key]
        return _int(master.compressor.get(name, _COMP_DEFAULTS[name]), 0)
    name = _REVERB_KEYS[key]
    value = _int(master.reverb.get(name), 0)
    if name == "width" and value == -(1 << 31):
        value = INT32_MAX
    return value


def carried(master: SongMaster, key: str) -> int:
    """Ce que le morceau porte pour ce bouton, au cran de la machine."""
    raw = _raw(master, key)
    if key == "comp":
        return max(0, min(50, int(round((raw >> 24) * 50.0 / 128.0))))
    if key in KNOBS:
        return max(0, min(127, raw >> 24))
    return max(0, min(50, int(round(raw / _FULL * 50.0))))


def shown(master: SongMaster, settings, key: str) -> int:
    """Ce que le bouton montre : ce que la sortie veut, sinon ce que le
    morceau porte."""
    wanted = getattr(settings, key, None) if settings is not None else None
    return carried(master, key) if wanted is None else int(wanted)


def changes(master: SongMaster, settings) -> list[tuple[str, int, int]]:
    """``(bouton, avant, après)`` pour ce que la sortie change au
    morceau."""
    out = []
    if settings is None:
        return out
    for key in KEYS + ADVANCED:
        wanted = getattr(settings, key, None)
        if wanted is None:
            continue
        before = carried(master, key)
        if int(wanted) != before:
            out.append((key, before, int(wanted)))
    return out


def _encoded(key: str, level: int) -> str:
    """L'attribut tel que la machine l'écrirait pour ce cran."""
    if key == "comp":
        knob = int(round(max(0, min(50, int(level))) * 128.0 / 50.0))
        return str(min(INT32_MAX, knob << 24))
    if key in KNOBS:
        return str(max(0, min(127, int(level))) << 24)
    return str(min(INT32_MAX, int(max(0, min(50, int(level))) / 50.0
                                  * _FULL)))


def applied(master: SongMaster, settings) -> SongMaster:
    """Une copie de ce que le morceau porte, réglée comme la sortie le
    veut. Seul ce qui change est récrit : un attribut au cran voulu garde sa
    valeur exacte."""
    out = copy.deepcopy(master)
    for key, _before, wanted in changes(master, settings):
        text = _encoded(key, wanted)
        if key == "comp":
            out.compressor = _filled(out.compressor)
            out.compressor["thresh"] = text
        elif key in KNOBS:
            out.compressor = _filled(out.compressor)
            out.compressor[KNOBS[key]] = text
        else:
            out.reverb[_REVERB_KEYS[key]] = text
    return out


def _filled(values: dict[str, str]) -> dict[str, str]:
    """Un compresseur dont le fichier ne disait rien prend, avant qu'on le
    règle, les valeurs du firmware : on l'écrira entier."""
    if values:
        return values
    return dict(AUDIO_COMPRESSOR)


# --------------------------------------------------------------------------- #
# Ce que l'écoute en fait
# --------------------------------------------------------------------------- #

def reverb_settings(master: SongMaster, settings=None) -> dsp.ReverbSettings:
    """La réverbération du morceau, pour le calcul (:func:`.dsp.reverb`)."""
    regle = applied(master, settings) if settings is not None else master
    rev = regle.reverb

    def unit(name: str, default: float) -> float:
        if name not in rev:
            return default
        value = _int(rev[name], 0)
        if name == "width" and value == -(1 << 31):
            value = INT32_MAX
        return max(0.0, min(1.0, value / _FULL))

    neuf = dsp.ReverbSettings()
    return dsp.ReverbSettings(
        model=model(regle), room_size=unit("roomSize", neuf.room_size),
        damping=unit("dampening", neuf.damping),
        width=unit("width", neuf.width), hpf=unit("hpf", neuf.hpf),
        lpf=unit("lpf", neuf.lpf), pan=_int(rev.get("pan"), 0))


def compressor(master: SongMaster, settings=None) -> dsp.MasterCompressor:
    """Le compresseur maître du morceau, pour le calcul
    (:class:`.dsp.OutputStage`)."""
    regle = applied(master, settings) if settings is not None else master
    comp = dsp.MasterCompressor()
    for attr, name in (("attack", "attack"), ("release", "release"),
                       ("threshold", "thresh"), ("ratio", "ratio"),
                       ("hpf", "compHPF"), ("blend", "compBlend")):
        if name in regle.compressor:
            setattr(comp, attr, float(_int(regle.compressor[name], 0)))
    return comp


# --------------------------------------------------------------------------- #
# Dire
# --------------------------------------------------------------------------- #

def describe(master: SongMaster, settings, key: str) -> str:
    """Ce que le bouton veut dire : « 4 : 1 », « 1,3 ms », « 100 % »… Vide
    quand le cran dit tout."""
    raw = _raw(applied(master, settings) if settings is not None else master,
               key)
    k = raw / _FULL * 128.0
    if key == "comp":
        return tr("au repos") if raw <= 0 else ""
    if key == "comp_ratio":
        ratio = 1.0 / max(1e-6, 0.5 - k / 256.0)
        texte = "%d" % round(ratio) if abs(ratio - round(ratio)) < 0.05 \
            else decimal(ratio, 1)
        return tr("%s : 1") % texte
    if key == "comp_attack":
        return tr("%s ms") % decimal(
            0.5 + (math.exp(2.0 * k / 128.0) - 1.0) * 10.0, 1)
    if key == "comp_release":
        return tr("%d ms") % int(round(
            50.0 + (math.exp(2.0 * k / 128.0) - 1.0) * 50.0))
    if key == "comp_hpf":
        if raw <= 0:
            return tr("éteint")
        return tr("≈ %d Hz") % int(round(
            (math.exp(1.5 * k / 128.0) - 1.0) * 30.0))
    if key == "comp_blend":
        return tr("%d %%") % int(round(raw / _FULL * 100.0))
    return ""
