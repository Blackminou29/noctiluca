# -*- coding: utf-8 -*-
"""La tranche règle la machine.

Chaque bouton de la console est un réglage de l'instrument du Deluge : la
tranche (:class:`.mixer.DelugeStrip`) porte la valeur **voulue**, au cran de
la machine, ou rien — « tel que le son le porte ». :func:`applied` pose ces
valeurs sur une **copie** du son ou du kit ; l'écoute et l'écriture passent
par la même copie, si bien que ce qu'on entend est ce qui s'écrit.

Les lois viennent du firmware 1.3.0 :

* le seuil du compresseur est le réglage ``compressorThreshold``, en
  « demi-précision » : le cran ``k`` vaut ``(k × 85899345) >> 1`` ;
  l'attribut ``thresh`` de l'``<audioCompressor>`` en est la copie ;
* le rapport, l'attaque et la relâche sont des positions de bouton, de 0 à
  127, écrites ``k << 24`` ;
* la pompe d'un synthé est un câble de la source « compressor » (le
  sidechain) vers ``volumePostReverbSend``, de profondeur **positive** ;
  celle d'un kit, le réglage ``sidechainCompressorVolume`` de son étage ;
* un kit dont le fichier ne dit rien porte les valeurs de la classe :
  passe-haut, réverbération et écho au minimum, égaliseur au milieu.

Sans Qt.
"""

from __future__ import annotations

import copy
import dataclasses
import math

from ..i18n import decimal, tr
from . import paramlaws as laws
from . import soundedit
from .fixedpoint import INT32_MAX, INT32_MIN, from_display, to_display
from .model import (COMPRESSOR_DEFAULTS, Kit, PatchCable, cable_destination,
                    param_of_destination)

__all__ = ["KEYS", "ADVANCED", "carried", "shown", "describe", "applied",
           "changes", "pump_source", "threshold_raw", "threshold_level"]

#: Les boutons d'une tranche, dans l'ordre de la console.
KEYS: tuple[str, ...] = ("hpf", "bass", "treble", "comp", "duck", "reverb",
                         "echo")
#: Ceux du niveau avancé.
ADVANCED: tuple[str, ...] = ("bass_freq", "treble_freq", "comp_ratio",
                             "comp_attack", "comp_release", "echo_time")

#: Réglage de la machine derrière chaque bouton, bipolaire ou non, et la
#: valeur d'un kit dont le fichier ne dit rien (celle de la classe).
_PARAMS: dict[str, tuple[str, bool, int]] = {
    "hpf": ("hpfFrequency", False, INT32_MIN),
    "bass": ("bass", True, 0),
    "treble": ("treble", True, 0),
    "reverb": ("reverbAmount", False, INT32_MIN),
    "echo": ("delayFeedback", False, INT32_MIN),
    "bass_freq": ("bassFrequency", True, 0),
    "treble_freq": ("trebleFrequency", True, 0),
}
#: Les boutons du compresseur : attribut de l'``<audioCompressor>``.
_KNOBS: dict[str, str] = {"comp_ratio": "ratio", "comp_attack": "attack",
                          "comp_release": "release"}
_THRESHOLD = "compressorThreshold"
_PUMP = "volumePostReverbSend"
_KIT_PUMP = "sidechainCompressorVolume"
#: Les noms de la source de pompe : « compressor », ou « sidechain » depuis
#: le firmware communautaire.
_PUMP_SOURCES = ("compressor", "sidechain")
#: Ce qu'une rangée envoie à la pompe, à fond.
_SEND = 2147483647
#: Les rangées qui déclenchent la pompe quand le kit n'en nomme aucune.
_KICKS = ("KICK", "BD", "BASS DRUM", "GROSSE CAISSE")


# --------------------------------------------------------------------------- #
# Le seuil du compresseur
# --------------------------------------------------------------------------- #

def threshold_raw(level: int) -> int:
    """Le cran du seuil, tel que la machine l'écrit (demi-précision)."""
    level = max(0, min(50, int(level)))
    if level >= 50:
        return INT32_MAX
    return (level * 85899345) >> 1


def threshold_level(raw: int) -> int:
    """Le cran que la machine montre pour un seuil."""
    return max(0, min(50, (int(raw) * 100 + (1 << 31)) >> 32))


# --------------------------------------------------------------------------- #
# Lire
# --------------------------------------------------------------------------- #

def _is_kit(target) -> bool:
    return isinstance(target, Kit)


def _raw(target, key: str) -> int:
    """La valeur brute du réglage derrière ``key``."""
    name, _bipolar, kit_default = _PARAMS[key]
    if _is_kit(target):
        return int(target.params.get(name, kit_default))
    return int(target.param(name, 0 if _bipolar else INT32_MIN))


def _pump_cable(sound):
    """Le câble de pompe d'un son, ou rien."""
    for cable in sound.patch_cables:
        if cable.source in _PUMP_SOURCES \
                and param_of_destination(cable.destination) == _PUMP:
            return cable
    return None


def carried(target, key: str) -> int:
    """Ce que le son ou le kit porte pour ce bouton, au cran de la machine."""
    if key in _PARAMS:
        return to_display(_raw(target, key), bipolar=_PARAMS[key][1])
    if key == "comp":
        if _is_kit(target):
            return threshold_level(target.params.get(_THRESHOLD, 0))
        return threshold_level(target.param(_THRESHOLD, 0))
    if key == "duck":
        if _is_kit(target):
            return to_display(target.params.get(_KIT_PUMP, INT32_MIN))
        cable = _pump_cable(target)
        return max(0, cable.display()) if cable is not None else 0
    if key in _KNOBS:
        name = _KNOBS[key]
        raw = (target.compressor or {}).get(name, COMPRESSOR_DEFAULTS[name])
        return max(0, min(127, int(raw) >> 24))
    if key == "echo_time":
        return int(target.delay_sync_level)
    raise KeyError(key)


def shown(target, settings, key: str) -> int:
    """Ce que le bouton montre : ce que la tranche veut, sinon ce que le son
    porte."""
    wanted = getattr(settings, key)
    return carried(target, key) if wanted is None else int(wanted)


def changes(target, settings) -> list[tuple[str, int, int]]:
    """Ce que la tranche change au son : ``(bouton, avant, après)``, dans
    l'ordre de la console — rien pour ce qui vaut déjà la valeur voulue."""
    out = []
    for key in KEYS + ADVANCED:
        wanted = getattr(settings, key)
        if wanted is None:
            continue
        before = carried(target, key)
        if int(wanted) != before:
            out.append((key, before, int(wanted)))
    return out


# --------------------------------------------------------------------------- #
# Poser
# --------------------------------------------------------------------------- #

def _set(target, key: str, level: int) -> None:
    """Pose un réglage sur ``target`` (déjà une copie)."""
    kit = _is_kit(target)
    if key in _PARAMS:
        name, bipolar, _default = _PARAMS[key]
        raw = from_display(level, bipolar=bipolar)
        if kit:
            target.params[name] = raw
        else:
            target.set_param(name, raw)
    elif key == "comp":
        raw = threshold_raw(level)
        if kit:
            target.params[_THRESHOLD] = raw
        else:
            target.set_param(_THRESHOLD, raw)
        target.compressor = dict(target.compressor or {}, thresh=raw)
    elif key == "duck":
        level = max(0, min(50, int(level)))
        if kit:
            if level > 0:
                target.params[_KIT_PUMP] = from_display(level)
            else:
                target.params.pop(_KIT_PUMP, None)
            return
        cable = _pump_cable(target)
        if level <= 0:
            if cable is not None:
                target.patch_cables.remove(cable)
        elif cable is not None:
            cable.amount = PatchCable.amount_from_display(level)
        else:
            target.patch_cables.append(PatchCable(
                "compressor", cable_destination(_PUMP),
                PatchCable.amount_from_display(level)))
    elif key in _KNOBS:
        knob = max(0, min(127, int(level)))
        target.compressor = dict(target.compressor or {},
                                 **{_KNOBS[key]: knob << 24})
    elif key == "echo_time":
        target.delay_sync_level = max(0, min(9, int(level)))
    else:
        raise KeyError(key)


def applied(target, settings, source: bool = False):
    """Une copie du son ou du kit, réglée comme la tranche le veut.

    Au neutre, la copie vaut l'original. Seul ce qui change est posé : un
    réglage que le son porte déjà à la valeur voulue garde sa valeur exacte
    (un cran en couvre plusieurs). ``source`` : la copie d'un kit porte de
    quoi déclencher la pompe (:func:`pump_source`).
    """
    out = _copy(target)
    for key, _before, wanted in changes(target, settings):
        _set(out, key, wanted)
    if source and _is_kit(out):
        _arm(out)
    return out


def _copy(target):
    """Une copie qu'on peut régler sans toucher à l'original. Un kit ne
    recopie que son étage : ses rangées — des sons entiers, leur document —
    restent celles de l'original, que rien ici ne modifie (:func:`_arm`
    remplace la rangée qu'il règle)."""
    if not _is_kit(target):
        return copy.deepcopy(target)
    out = copy.copy(target)
    out.params = dict(target.params or {})
    out.compressor = dict(target.compressor or {})
    out.rows = list(target.rows)
    return out


def _arm(kit) -> None:
    """Fait envoyer une rangée à la pompe, si aucune ne le fait. La rangée
    réglée est une copie : celle de l'original ne bouge pas."""
    if not kit.rows or any(row.sound.side_chain_send for row in kit.rows):
        return
    rank = next((index for index, row in enumerate(kit.rows)
                 if any(mot in (row.name or "").upper() for mot in _KICKS)),
                0)
    sound = copy.copy(kit.rows[rank].sound)
    sound.side_chain_send = _SEND
    kit.rows[rank] = dataclasses.replace(kit.rows[rank], sound=sound)


def pump_source(kit):
    """Une copie du kit dont une rangée déclenche la pompe : la grosse
    caisse, sinon la première. Un kit qui envoie déjà garde ses envois."""
    out = _copy(kit)
    _arm(out)
    return out


# --------------------------------------------------------------------------- #
# Dire
# --------------------------------------------------------------------------- #

def _about(hz: float) -> str:
    return tr("≈ %d Hz") % int(round(hz))


def _pole_hz(neutral: float, level: int, double: bool) -> float:
    """Fréquence d'un passe-bas de l'égaliseur (``doEQ``) : ± 6 octaves."""
    k = neutral * 2.0 ** (6.0 * level / 25.0 * 0.5) / float(1 << 32)
    if double:
        k *= 2.0
    k = min(k, 0.999)
    return -math.log(1.0 - k) * laws.SAMPLE_RATE / (2.0 * math.pi)


def describe(target, settings, key: str) -> str:
    """Ce que le bouton veut dire sur la machine : « ≈ 805 Hz », « 4 : 1 »…
    Vide quand le cran dit tout."""
    level = shown(target, settings, key)
    if key == "hpf":
        if level <= 0:
            return tr("éteint")
        return _about(float(laws.hpf_hz(8.0 * (level - 25) / 25.0)))
    if key in ("bass", "treble"):
        if level == 0:
            return tr("neutre")
        if level <= -25:
            return tr("retiré")
        db = 40.0 * math.log10(1.0 + level / 25.0)
        return tr("%s dB") % (("+" if db > 0 else "") + decimal(db, 1))
    if key == "comp":
        return tr("éteint") if level <= 0 else ""
    if key in ("duck", "reverb"):
        return tr("éteinte") if level <= 0 else ""
    if key == "echo":
        return tr("éteint") if level <= 0 else ""
    if key == "bass_freq":
        return _about(_pole_hz(120000000.0, level, False))
    if key == "treble_freq":
        return _about(_pole_hz(700000000.0, level, True))
    if key == "comp_ratio":
        ratio = 1.0 / (0.5 - level / 256.0)
        texte = "%d" % round(ratio) if abs(ratio - round(ratio)) < 0.05 \
            else decimal(ratio, 1)
        return tr("%s : 1") % texte
    if key == "comp_attack":
        ms = 0.5 + (math.exp(2.0 * level / 128.0) - 1.0) * 10.0
        return tr("%s ms") % decimal(ms, 1)
    if key == "comp_release":
        ms = 50.0 + (math.exp(2.0 * level / 128.0) - 1.0) * 50.0
        return tr("%d ms") % int(round(ms))
    if key == "echo_time":
        return soundedit._sync(level)
    raise KeyError(key)
