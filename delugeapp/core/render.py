# -*- coding: utf-8 -*-
"""Moteur d'écoute hors-ligne : entendre un preset sans passer par le Deluge.

Un preset généré doit pouvoir être écouté dans l'application avant d'être
écrit sur la carte. Depuis le 23 octobre 2026, ce moteur ne se contente
plus d'un son « plausible » : il **refait les calculs du firmware de la
machine** (communautaire 1.3, commit ``102cf9f``), étage par étage, par
:mod:`.dsp`.

* **La voix** se calcule par blocs de 128 échantillons, comme sur la
  machine : enveloppes et LFO une fois par bloc, paramètres repatchés
  (:mod:`.paramlaws`), amplitudes en rampe d'un bloc au suivant.
  Oscillateurs lus dans les tables du firmware, unisson compensé en
  ``1/√n`` *avant* le filtre, bruit uniforme, FM à deux modulateurs
  additionnés qui modulent les deux porteuses, modulation en anneau ;
  échelle à transistors échantillon par échantillon avec ses compensations
  de niveau, ou filtre à variables d'état (SVF, en passe-bas comme en
  passe-haut) ; volume et enveloppe 1 après le filtre ; saturation adoucie.
* **Le son** : panoramique linéaire, réduction d'échantillonnage et de
  résolution, chorus, flanger ou phaser, égaliseur, delay (ping-pong,
  analogique), envoi vers la réverbération, volume post-effets — le réglage
  ``volume`` d'un preset est ce volume-là, et non celui de la voix.
* **Le morceau** : une réverbération partagée (« Mutable », celle d'un
  morceau neuf, ou Freeverb), puis le compresseur maître et la sortie
  (:func:`.dsp.output_stage` : gain de base 0,85 du compresseur d'un
  morceau, compression à rétroaction réglée par le morceau — limiteur
  même à seuil nul —, et sa saturation adoucie qui arrondit l'extrême
  aigu) : un mélange de 2²⁴ sort à 0,29 de pleine échelle.

Les signaux circulent à l'échelle des entiers du firmware (±2³¹) jusqu'à la
sortie. Les échantillons se lisent comme sur la machine : en stéréo s'ils le
sont, par sinus cardinal fenêtré quand ils sont transposés, étirés par les
deux têtes fondues du firmware quand leur vitesse se sépare de leur hauteur
(:mod:`.timestretch`). Une table d'onde se parcourt avec sa position
modulée, d'un cycle fondu au suivant, dans la bande de sa note. Restent
approchés : le glissé, le LFO 1 global (il repart à chaque note), la
compression par son et le sidechain.

Vérifié contre un export de pistes de la machine le 23 octobre 2026 (SPEC
§4.41) : douze sons d'essai, niveaux à 0,1 dB près.

Budget : SPEC §4.21, 2,5 secondes rendues en moins de 600 ms au pire cas (une
nappe à huit voix d'unisson) ; un preset de la carte rend 1,5 s en 0,1 s
(médiane). Les voix d'une écoute de plusieurs parties se calculent en
parallèle (:func:`render_parts`), quand :mod:`.dsp` est compilé par numba :
une section de huit mesures en 0,3 à 1 s, au lieu de 4 à 9. Dépend de numpy,
et de numba s'il est installé.
"""

from __future__ import annotations

import copy
import logging
import math
import os
import threading
import zlib
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from . import dsp
from . import paramlaws as laws
from . import timestretch
from .fixedpoint import INT32_MIN
from .model import Kit, Sound, SynthPreset, param_of_destination
from .sdcard import SDCard

log = logging.getLogger(__name__)

#: Fréquence de calcul : celle du Deluge. Un rendu demandé à une autre
#: fréquence est calculé à 44,1 kHz puis rééchantillonné.
ENGINE_RATE = dsp.SR

#: Durée maximale laissée à l'extinction d'une note : un release de 50 dure
#: 27 s sur la machine, l'écoute s'arrête avant.
MAX_TAIL_S = 4.0

#: Destinations de modulation entendues par le rendu. Les autres sont
#: ignorées avec une trace : le Deluge en accepte une cinquantaine.
KNOWN_DESTINATIONS = (
    "lpfFrequency", "lpfResonance", "lpfMorph", "hpfFrequency",
    "hpfResonance", "hpfMorph", "pitch", "volume", "oscAVolume",
    "oscBVolume", "oscAPitch", "oscBPitch", "oscAPulseWidth",
    "oscBPulseWidth", "oscAWavetablePosition", "oscBWavetablePosition",
    "noiseVolume", "modFXDepth", "modFXRate",
    "reverbAmount", "delayFeedback", "delayRate", "pan", "lfo1Rate",
    "lfo2Rate", "modulator1Amount", "modulator2Amount", "modulator1Pitch",
    "modulator2Pitch", "modulator1Feedback", "modulator2Feedback",
    "carrier1Feedback", "carrier2Feedback", "env1Attack", "env1Decay",
    "env1Sustain", "env1Release", "env2Attack", "env2Decay", "env2Sustain",
    "env2Release", "volumePostFX",
    # Seul le sidechain y mène (``Sound::render``) : le volume après l'envoi
    # vers la réverbération, que la grosse caisse fait pomper.
    "volumePostReverbSend",
)

#: Les noms de la source *sidechain* dans les câbles : « compressor » avant
#: le firmware communautaire 1.1, et encore dans les fichiers de la 1.3.
SIDECHAIN_SOURCES = ("compressor", "sidechain")

#: ``compressorShape`` d'usine (``ModControllableAudio``).
SIDECHAIN_SHAPE = -601295438

#: Tempo supposé pour l'aperçu d'un LFO synchronisé : un preset n'a pas de
#: tempo, c'est le morceau qui le donne.
PREVIEW_BPM = 120.0

#: La réverbération d'un morceau neuf du firmware 1.3 (``Song::Song``) :
#: modèle « Mutable », taille 0,6, amortissement 0,72, largeur 1, filtres
#: ouverts. C'est aussi celle des morceaux que l'application écrit.
PREVIEW_REVERB = dsp.ReverbSettings()

#: Le volume d'un morceau neuf (``SONGS/DEFAULT.XML``), celui qu'écrit
#: l'atelier : il règle l'envoi vers la réverbération de chaque son
#: (``Song::renderAudio`` passe ``volumePostFX >> 1``), soit 2²⁶.
SONG_VOLUME = 0x3504F334


def _volume_factor(raw: int) -> float:
    """``f²`` d'un volume de fichier (``getFinalParameterValueVolume`` sur
    ``valeur >> 2``) : 1 au réglage 25, 2 pour 0x3504F334, 4 en butée."""
    f = 1.0 + laws.raw_unit(raw)
    return f * f


#: ``reverbAmountAdjust`` que le morceau passe à ses sons.
SONG_REVERB_ADJUST = float(1 << 25) * _volume_factor(SONG_VOLUME)


def kit_gain(kit) -> float:
    """Le gain de l'étage d'un kit (``GlobalEffectableForClip::renderOutput``)
    : son volume, majoré d'un quart, puis ses filtres ouverts (−20 %) —
    ``f² · 0,50``, l'unité au volume que l'atelier écrit."""
    raw = (getattr(kit, "params", None) or {}).get("volume", SONG_VOLUME)
    try:
        raw = int(raw)
    except (TypeError, ValueError):
        raw = SONG_VOLUME
    return _volume_factor(raw) / 2.0 * 1.25 * (
        math.floor(float(1 << 31) * 1720000000.0 / dsp.Q32) * 2.0 / dsp.Q31)


def synced_hz(sync_level: int, bpm: float = PREVIEW_BPM) -> float:
    """Fréquence d'un LFO calé sur le tempo, d'après son ``syncLevel``.

    Valeur de fichier, calcul du firmware (``sync.cpp``) : la durée vaut
    ``2^(3 - niveau)`` mesures — 3 = une mesure, 5 = une noire,
    7 = une double-croche. La magnitude du morceau s'annule entre la lecture
    du fichier et l'affichage, d'où une formule qui n'en dépend pas.
    """
    try:
        level = int(sync_level)
        tempo = float(bpm)
    except (TypeError, ValueError):
        return 2.0
    if level <= 0 or tempo <= 0:
        return 0.0
    bars = 2.0 ** (3 - level)
    seconds = bars * 4.0 * 60.0 / tempo
    return 1.0 / seconds if seconds > 0 else 0.0

#: Sources de modulation reconnues.
KNOWN_SOURCES = ("envelope1", "envelope2", "lfo1", "lfo2", "velocity", "note",
                 "random", "aftertouch")


# --------------------------------------------------------------------------- #
# Conversion des paramètres
# --------------------------------------------------------------------------- #

def _unit(sound: Sound, key: str, default: float = 0.5) -> float:
    """Paramètre ramené dans [0, 1] depuis l'échelle d'affichage 0..50."""
    try:
        return max(0.0, min(1.0, sound.display(key) / 50.0))
    except Exception:  # noqa: BLE001 - paramètre absent
        return default


def _u(sound: Sound, key: str, default: float = 25.0) -> float:
    """Réglage −1..+1 lu dans l'entier du fichier, comme le firmware ;
    ``default`` (en affichage 0..50) s'il manque.

    Ni ``Sound.display`` ni l'affichage arrondi : le premier rend 0 pour un
    réglage absent (la hauteur générale d'un preset qui ne la porte pas
    tombait à −4 octaves), et montre le panoramique en bipolaire, 0 au
    centre — lu comme un réglage 0, il envoyait tout à gauche.

    Un réglage automatisé (``sound._auto``, posé pour une note par
    :func:`_render_voice`) rend un tableau : une valeur par bloc de la note.
    """
    auto = getattr(sound, "_auto", None)
    if auto and key in auto:
        return auto[key]
    if key not in getattr(sound, "params", {}):
        return float(laws.unit(default))
    try:
        return laws.raw_unit(sound.param(key))
    except Exception:  # noqa: BLE001 - paramètre illisible
        return float(laws.unit(default))


def _display(sound: Sound, key: str, default: float = 25.0) -> float:
    """Réglage en affichage continu 0..50 (cf. :func:`_u`)."""
    return (_u(sound, key, default) + 1.0) * 25.0


def _cutoff_hz(unit: float) -> float:
    """Coupure du passe-bas en hertz, depuis le réglage ramené à 0..1 :
    loi du firmware (:func:`.paramlaws.lpf_hz`)."""
    return float(laws.lpf_hz(laws.exp_octaves("lpfFrequency",
                                              float(unit) * 50.0)))


def _hpf_hz(unit: float) -> float:
    """Coupure du passe-haut en hertz, depuis le réglage ramené à 0..1."""
    return float(laws.hpf_hz(laws.exp_octaves("hpfFrequency",
                                              float(unit) * 50.0)))



class _Patch:
    """Ce que les câbles ajoutent à chaque paramètre, comme le patcher du
    firmware : des **octaves** pour un paramètre exponentiel, un **facteur**
    ``Π(1 + v·a)`` pour un paramètre linéaire ou de volume, un **ajout**
    ``Σ v·a`` pour un paramètre hybride (largeur d'impulsion, panoramique)
    et pour les durées d'enveloppe lues dans la table des vitesses.

    Les valeurs sont des scalaires ou des tableaux numpy, selon les sources.
    """

    def __init__(self) -> None:
        self.octaves: dict[str, object] = {}
        self.factors: dict[str, object] = {}
        self.adds: dict[str, object] = {}

    def __contains__(self, name: str) -> bool:
        return name in self.octaves or name in self.factors \
            or name in self.adds

    def keys(self):
        return set(self.octaves) | set(self.factors) | set(self.adds)

    def oct(self, name: str):
        return self.octaves.get(name, 0.0)

    def factor(self, name: str):
        return self.factors.get(name, 1.0)

    def add(self, name: str):
        return self.adds.get(name, 0.0)


#: Durées d'enveloppe que le firmware lit dans la table des vitesses : un
#: câble s'y ajoute en unités de réglage, pas en octaves.
_RATE_PARAMS = {"env1Decay", "env1Release", "env2Decay", "env2Release",
                "env3Decay", "env3Release", "env4Decay", "env4Release"}


def _patch(sound: Sound, sources: dict, only: set[str] | None = None
           ) -> _Patch:
    """Additionne les câbles du son, source par source (lois du firmware).

    ``sources`` : valeurs **bipolaires** −1..+1 des sources (scalaires ou
    tableaux), sauf l'aftertouch, unipolaire. ``only`` : ne garder que ces
    sources — les durées d'enveloppe se calculent avec les seules sources
    constantes de la note.
    """
    out = _Patch()
    for cable in sound.patch_cables:
        # Le câble vise ``oscAPhaseWidth`` quand le paramètre s'appelle
        # ``oscAPulseWidth`` : sans cette traduction, les 295 câbles de
        # largeur d'impulsion de la carte restaient muets à l'écoute.
        destination = param_of_destination(cable.destination)
        if destination not in KNOWN_DESTINATIONS:
            log.debug("destination de modulation ignorée : %s",
                      cable.destination)
            continue
        if only is not None and cable.source not in only:
            continue
        value = sources.get(cable.source)
        if value is None:
            log.debug("source de modulation ignorée : %s", cable.source)
            continue
        value = laws.to_polarity(value, cable.source,
                                 getattr(cable, "polarity", ""))
        strength = laws.cable_strength(cable.amount)
        kind = laws.param_class(destination)
        if destination in _RATE_PARAMS:
            out.adds[destination] = out.add(destination) \
                + np.asarray(value) * strength
        elif kind == "exp":
            out.octaves[destination] = out.oct(destination) \
                + laws.cable_octaves(value, strength, destination,
                                     cable.source)
        elif kind in ("linear", "volume"):
            out.factors[destination] = out.factor(destination) \
                * laws.cable_factor(value, strength)
        else:
            out.adds[destination] = out.add(destination) \
                + np.asarray(value) * strength
    return out


def _modulations(sound: Sound, n: int, sr: int, sources: dict) -> _Patch:
    """Les modulations du son, pour ``n`` échantillons (cf. :func:`_patch`).
    Gardé pour les appels existants : ``destination in _modulations(...)``
    dit si un câble est entendu."""
    return _patch(sound, sources)


# --------------------------------------------------------------------------- #
# Valeurs finales des paramètres, à l'échelle du firmware
# --------------------------------------------------------------------------- #

#: Valeurs neutres (``getParamNeutralValue``) : celle d'un paramètre au
#: réglage 25 et sans câble.
NEUTRAL = {
    "oscAVolume": 134217728.0, "oscBVolume": 134217728.0,
    "volume": 134217728.0, "noiseVolume": 134217728.0,
    "volumePostFX": 134217728.0, "volumePostReverbSend": 134217728.0,
    "reverbAmount": 134217728.0, "modulator1Amount": 33554432.0,
    "modulator2Amount": 33554432.0, "lpfFrequency": 2000000.0,
    "hpfFrequency": 2672947.0, "lfo1Rate": 121739.0, "lfo2Rate": 121739.0,
    "modFXRate": 121739.0, "lpfResonance": 268435450.0,
    "hpfResonance": 268435450.0, "lpfMorph": 268435450.0,
    "hpfMorph": 268435450.0, "env1Sustain": 1073741824.0,
    "env2Sustain": 1073741824.0, "delayFeedback": 1073741824.0,
    "modulator1Feedback": 5931642.0, "modulator2Feedback": 5931642.0,
    "carrier1Feedback": 5931642.0, "carrier2Feedback": 5931642.0,
    "delayRate": 16777216.0, "pitch": 16777216.0, "oscAPitch": 16777216.0,
    "oscBPitch": 16777216.0, "modulator1Pitch": 16777216.0,
    "modulator2Pitch": 16777216.0, "modFXDepth": 526133494.0,
}

#: Le réglage de preset d'un paramètre, quand son nom diffère de celui de
#: la destination des câbles. ``None`` : rien dans le fichier, seuls les
#: câbles le déplacent. Le ``volume`` d'un preset règle le volume
#: post-effets du son (``Sound::readParamTagFromFile``) ; le volume de la
#: voix, que visent les câbles ``volume``, n'est jamais enregistré.
_PRESET_OF = {
    "pitch": "pitchAdjust", "oscAPitch": "oscAPitchAdjust",
    "oscBPitch": "oscBPitchAdjust", "volume": None,
    "volumePostFX": "volume", "volumePostReverbSend": None,
    "modulator1Pitch": None, "modulator2Pitch": None,
}


def _preset_u(sound: Sound, name: str, default: float = 25.0) -> float:
    """Le réglage −1..+1 d'un paramètre, lu sous son nom de preset."""
    key = _PRESET_OF.get(name, name)
    if key is None:
        return 0.0
    return _u(sound, key, default)


def _blocks(value, nb: int) -> np.ndarray:
    """Un scalaire ou un tableau par bloc, étendu à ``nb`` blocs."""
    arr = np.asarray(value, dtype=np.float64)
    if arr.ndim == 0:
        return np.full(nb, float(arr))
    return arr[:nb]


def _final_volume(sound: Sound, name: str, mod: _Patch, nb: int,
                  default: float = 25.0) -> np.ndarray:
    """Valeur finale d'un paramètre de volume : ``neutre · f²``, ``f`` le
    produit du réglage ``1 + u`` et des câbles, borné à 4."""
    f = np.clip((1.0 + _preset_u(sound, name, default))
                * _blocks(mod.factor(name), nb), 0.0, 4.0)
    return np.minimum(NEUTRAL[name] * f * f, dsp.Q31 - 1.0)


def _final_linear(sound: Sound, name: str, mod: _Patch, nb: int,
                  default: float = 25.0) -> np.ndarray:
    """Valeur finale d'un paramètre linéaire : ``neutre · f``."""
    f = np.clip((1.0 + _preset_u(sound, name, default))
                * _blocks(mod.factor(name), nb), 0.0, 4.0)
    return np.minimum(NEUTRAL[name] * f, dsp.Q31 - 1.0)


def _final_exp(sound: Sound, name: str, mod: _Patch, nb: int,
               default: float = 25.0) -> np.ndarray:
    """Valeur finale d'un paramètre exponentiel : ``getExp(neutre,
    octaves)``, octaves du réglage et des câbles."""
    octaves = laws.exp_range(name) * _preset_u(sound, name, default) \
        + _blocks(mod.oct(name), nb)
    return dsp.get_exp(NEUTRAL[name], octaves)


def _final_hybrid(sound: Sound, name: str, mod: _Patch, nb: int,
                  default: float = 25.0) -> np.ndarray:
    """Valeur −1..+1 d'un paramètre hybride (largeur, panoramique) :
    réglage et câbles additionnés."""
    return np.clip(_preset_u(sound, name, default)
                   + _blocks(mod.add(name), nb), -1.0, 1.0)


def _patched(sound: Sound, name: str) -> bool:
    """Un câble vise-t-il ce paramètre ?"""
    return any(param_of_destination(c.destination) == name
               for c in sound.patch_cables)


def _env_rates(sound: Sound, env, index: int, static: _Patch
               ) -> tuple[float, float, float, float]:
    """``(attaque, decay, palier, release)`` d'une enveloppe, en valeurs du
    firmware : vitesses en pas par échantillon, palier sur 2³¹. ``static`` :
    les câbles des sources constantes de la note."""
    prefix = "env%d" % index
    attack = float(laws.attack_rate(
        6.0 * laws.raw_unit(env.attack)
        + np.mean(static.oct(prefix + "Attack"))))
    decay = float(laws.decay_rate(
        laws.raw_unit(env.decay) + np.mean(static.add(prefix + "Decay"))))
    release = float(laws.release_rate(
        laws.raw_unit(env.release) + np.mean(static.add(prefix + "Release"))))
    sustain = 1073741824.0 * (1.0 + laws.raw_unit(env.sustain)) \
        * float(np.mean(static.factor(prefix + "Sustain")))
    return attack, decay, min(max(sustain, 0.0), dsp.Q31 - 1.0), release


def _env_times(sound: Sound, env, index: int, static: _Patch
               ) -> tuple[float, float, float, float]:
    """``(attaque, decay, sustain, release)`` d'une enveloppe, en secondes
    et en niveau 0..1, selon le firmware."""
    attack, decay, sustain, release = _env_rates(sound, env, index, static)
    steps = float(1 << 23) / ENGINE_RATE
    return (0.0 if attack > 245632 else steps / max(attack, 1e-9),
            steps / max(decay, 1e-9), sustain / dsp.Q31,
            steps / max(release, 1e-9))


def _ramp(values: np.ndarray, n: int, start: float,
          jumps: np.ndarray | None = None) -> np.ndarray:
    """La rampe d'amplitude du firmware : dans chaque bloc, la valeur va
    linéairement de celle du bloc précédent à la sienne. ``start`` : la
    valeur d'avant le premier bloc ; ``jumps`` : blocs qui sautent sans
    rampe (``shouldAvoidIncrementing``)."""
    values = np.asarray(values, dtype=np.float64)
    prev = np.empty_like(values)
    prev[0] = start
    prev[1:] = values[:-1]
    if jumps is not None:
        prev = np.where(jumps, values, prev)
    frac = (np.arange(1, dsp.BLOCK + 1, dtype=np.float64)) / dsp.BLOCK
    ramp = prev[:, None] + (values - prev)[:, None] * frac[None, :]
    return ramp.ravel()[:n]


# --------------------------------------------------------------------------- #
# Filtres : modes et réponse
# --------------------------------------------------------------------------- #

_LPF_MODES = {"12db": "12dB", "24db": "24dB", "24dbdrive": "24dBDrive",
              "svf_band": "SVF_Band", "svf_notch": "SVF_Notch"}
#: Le passe-haut : l'échelle, ou le SVF au « morph » inversé.
_HPF_MODES = {"hpladder": "HPLadder", "svf_band": "SVF_Band",
              "svf_notch": "SVF_Notch"}
_SVF = ("SVF_Band", "SVF_Notch")


def _community_at_least(firmware: str, version: tuple[int, ...]) -> bool:
    """Le son vient-il d'un firmware communautaire au moins aussi récent ?
    Une version sans ``c`` est un firmware officiel, plus ancien que tous.
    Sans version, le son est réputé récent."""
    text = str(firmware or "").strip().lower()
    if not text:
        return True
    if not text.startswith("c"):
        return False
    parts = []
    for piece in text[1:].split("-")[0].split("."):
        try:
            parts.append(int(piece))
        except ValueError:
            break
    return tuple(parts) >= tuple(version)


def _filter_modes(sound: Sound) -> tuple[str | None, str | None, str]:
    """``(passe-bas, passe-haut, routage)`` tels que le firmware les rend :
    un son FM venu d'un firmware antérieur au communautaire 1.2.0 a ses
    filtres éteints (``Sound::readFromFile``)."""
    lpf = str(sound.lpf_mode or "24dB").lower()
    hpf = str(sound.hpf_mode or "HPLadder").lower()
    lpf_mode = None if lpf == "off" else _LPF_MODES.get(lpf, "24dB")
    hpf_mode = None if hpf == "off" else _HPF_MODES.get(hpf, "HPLadder")
    if sound.mode == "fm" and not _community_at_least(sound.firmware,
                                                      (1, 2, 0)):
        lpf_mode = hpf_mode = None
    route = {"l2h": "L2H", "para": "PARA"}.get(
        str(sound.filter_route or "").lower(), "H2L")
    return lpf_mode, hpf_mode, route


def _filtered(x: np.ndarray, route: str, lpf, hpf, jitter: np.ndarray
              ) -> np.ndarray:
    """Un canal à travers les filtres, dans l'ordre du routage
    (``FilterSet::renderLong``). ``lpf``/``hpf`` : configurations ou
    ``None``."""
    def low(signal):
        if lpf is None:
            return signal
        if isinstance(lpf, dsp.SvfConfig):
            return dsp.svf_process(signal, lpf)
        return dsp.lpf_process(signal, lpf, jitter)

    def high(signal):
        if hpf is None:
            return signal
        if isinstance(hpf, dsp.SvfConfig):
            return dsp.svf_process(signal, hpf)
        return dsp.hpf_process(signal, hpf)

    if route == "L2H":
        return high(low(x))
    if route == "PARA":
        if lpf is None or hpf is None:
            return high(low(x))
        return low(x) + high(x)
    return low(high(x))


@lru_cache(maxsize=128)
def _filter_configs(mode: str, cutoff: float, resonance: float, hpf: float):
    """Les configurations du firmware pour des réglages affichés."""
    freq = dsp.get_exp(NEUTRAL["lpfFrequency"],
                       laws.exp_octaves("lpfFrequency", cutoff))
    res = NEUTRAL["lpfResonance"] * (1.0 + float(laws.unit(resonance)))
    lpf = (dsp.svf_config if mode in _SVF else dsp.lpf_config)(
        mode, [float(freq)], [res])
    hcfg = None
    if hpf >= 0:
        hfreq = dsp.get_exp(NEUTRAL["hpfFrequency"],
                            laws.exp_octaves("hpfFrequency", hpf))
        hcfg = dsp.hpf_config([float(hfreq)], [0.0])
    return lpf, hcfg


def filter_response(freqs, cutoff: float, resonance: float,
                    mode: str = "24dB", hpf: float | None = None
                    ) -> np.ndarray:
    """Réponse en décibels des filtres du firmware, pour l'affichage :
    l'échelle passe-bas (et le passe-haut en échelle si ``hpf`` est donné),
    linéarisée (:func:`.dsp.lpf_response`), avec la compensation de niveau
    que la voix applique. 0 dB : le niveau d'un filtre ouvert, sans
    résonance. Réglages en affichage 0..50."""
    lpf_mode = _LPF_MODES.get(str(mode or "24dB").lower(), "24dB")
    lpf, hcfg = _filter_configs(
        lpf_mode, round(float(cutoff), 2), round(float(resonance), 2),
        -1.0 if hpf is None else round(float(hpf), 2))
    freqs = np.asarray(freqs, dtype=np.float64)
    if isinstance(lpf, dsp.SvfConfig):
        # Sans compensation : la voix ne corrige pas le niveau d'un SVF.
        response = dsp.svf_response(lpf, freqs)
    else:
        response = dsp.lpf_response(lpf, freqs) * float(lpf.gain[0])
    if hcfg is not None:
        response = response * dsp.hpf_response(hcfg, freqs) \
            * float(hcfg.gain[0])
    return 20.0 * np.log10(np.maximum(np.abs(response), 1e-6))


# --------------------------------------------------------------------------- #
# Échantillons
# --------------------------------------------------------------------------- #

_SAMPLE_CACHE: OrderedDict = OrderedDict()
_SAMPLE_CACHE_SIZE = 48
_SAMPLE_LOCK = threading.Lock()


def _load_sample(sd: SDCard | None, osc) -> tuple[np.ndarray, int] | None:
    """L'échantillon d'un oscillateur, lu une fois puis gardé : ``(données
    dans [−1, 1], fréquence)``, recadrées sur la zone jouée — ``(n,)`` pour
    un fichier mono, ``(n, 2)`` pour un stéréo : le Deluge le joue en stéréo
    (``Source::renderInStereo``). Mesuré sur la machine le 23 octobre 2026 :
    chaque canal sort au même gain, à l'échantillon près ; la moyenne des
    deux, rendue jusque-là, faisait perdre 5 dB à un piano dont les canaux
    s'opposent en partie."""
    if sd is None or not osc.file_name:
        return None
    from . import wav

    path = sd.resolve_sample(osc.file_name)
    if path is None:
        log.debug("échantillon introuvable pour le rendu : %s", osc.file_name)
        return None
    try:
        stamp = path.stat().st_mtime_ns
    except OSError:
        stamp = 0
    key = (str(path), stamp)
    # Les voix d'une écoute se calculent dans plusieurs fils à la fois.
    with _SAMPLE_LOCK:
        cached = _SAMPLE_CACHE.get(key)
        if cached is None:
            try:
                data, file_sr = wav.read(path, max_frames=ENGINE_RATE * 20)
            except Exception as exc:  # noqa: BLE001
                log.debug("échantillon illisible %s : %s", path, exc)
                return None
            if data.size == 0 or not file_sr:
                return None
            if data.ndim == 2:
                data = data[:, 0] if data.shape[1] == 1 else data[:, :2]
            cached = (np.ascontiguousarray(data, dtype=np.float32),
                      int(file_sr))
            _SAMPLE_CACHE[key] = cached
            while len(_SAMPLE_CACHE) > _SAMPLE_CACHE_SIZE:
                _SAMPLE_CACHE.popitem(last=False)
        else:
            _SAMPLE_CACHE.move_to_end(key)
    data, file_sr = cached
    zone = getattr(osc, "zone", None)
    if zone is not None:
        scale = file_sr / 1000.0 if zone.unit == "ms" else 1.0
        start = max(0, int(zone.start * scale))
        end = int(zone.end * scale) if zone.end >= 0 else data.size
        end = min(data.size, end)
        if end > start + 1:
            data = data[start:end]
    if osc.reversed:
        data = data[::-1]
    return data, file_sr


class _Tranche:
    """La tranche d'un multi-échantillon jouée par une note, sous la forme
    d'un oscillateur : ce que lisent :func:`_load_sample` et la voix."""

    __slots__ = ("file_name", "zone", "reversed", "transpose", "cents")

    def __init__(self, osc, rng) -> None:
        self.file_name = rng.file_name
        self.zone = rng.zone
        self.reversed = osc.reversed
        self.transpose = rng.transpose
        self.cents = rng.cents


class _Fichier:
    """Un fichier lu tel quel, pour :func:`_load_sample`."""

    __slots__ = ("file_name", "zone", "reversed")

    def __init__(self, file_name: str) -> None:
        self.file_name = file_name
        self.zone = None
        self.reversed = 0


_WAVETABLES: OrderedDict = OrderedDict()
_WAVETABLES_SIZE = 16


def _wavetable_table(sd, osc, max_increment: float):
    """La table d'onde que joue un oscillateur, ``(cycles, taille)``, dans
    la bande de sa note ; ``None`` sans fichier.

    Le firmware tient une version de la table par octave, privée des
    harmoniques qui dépasseraient la moitié de la fréquence
    d'échantillonnage (``WaveTable::setup``), et choisit celle de la note
    (``bands.search(phaseIncrement)``). Ici, chaque cycle passe par une FFT
    et garde les harmoniques sous Nyquist pour le plus grand incrément de la
    voix, arrondies à une puissance de deux — une bande par octave.
    **Approché** : les bandes du firmware ont leurs propres bords et leur
    lecture par noyau sinc ; la position, le fondu d'un cycle au suivant et
    la hauteur sont les siens."""
    from . import wavetable

    if sd is None or not osc.file_name:
        return None
    lu = _load_sample(sd, _Fichier(osc.file_name))
    path = sd.resolve_sample(osc.file_name)
    if lu is None or path is None:
        return None
    data, _sr = lu
    if data.ndim == 2:
        data = data.mean(axis=1)
    taille = wavetable.cycle_size_of(path)
    cycles = max(1, data.size // max(1, taille))
    if data.size < taille:
        taille, cycles = data.size, 1
    if taille < 8:
        return None
    nyquist = max(1, int(float(1 << 31) // max(float(max_increment), 1.0)))
    harmoniques = min(taille // 2, 1 << int(math.floor(math.log2(nyquist))))
    cle = (str(path), taille, cycles, harmoniques)
    with _SAMPLE_LOCK:
        if cle in _WAVETABLES:
            _WAVETABLES.move_to_end(cle)
            return _WAVETABLES[cle]
    table = np.asarray(data[:cycles * taille], dtype=np.float64).reshape(
        cycles, taille)
    if harmoniques < taille // 2:
        spectre = np.fft.rfft(table, axis=1)
        spectre[:, harmoniques + 1:] = 0.0
        table = np.fft.irfft(spectre, n=taille, axis=1)
    table = np.ascontiguousarray(table)
    with _SAMPLE_LOCK:
        _WAVETABLES[cle] = table
        while len(_WAVETABLES) > _WAVETABLES_SIZE:
            _WAVETABLES.popitem(last=False)
    return table


def _sample_source(osc, note: int):
    """Ce que joue un oscillateur ``sample`` pour cette note.

    Un multi-échantillon n'a pas de ``fileName`` à lui : sans cela, il
    s'entendait en dent de scie sur l'ordinateur (7 novembre 2026). Comme
    le firmware (``Source::getRange``) : la première tranche dont la note
    haute atteint la note — la dernière au-delà —, et c'est **sa**
    transposition qui joue, pas celle de l'oscillateur
    (``Voice::calculatePhaseIncrements``).
    """
    ranges = list(getattr(osc, "ranges", None) or ())
    if not ranges:
        return osc
    for rng in ranges[:-1]:
        if int(rng.top_note) >= int(note):
            return _Tranche(osc, rng)
    return _Tranche(osc, ranges[-1])


def _sample_wave(data: np.ndarray, increments: np.ndarray, n: int,
                 loop: bool, sample_rate: int = dsp.SR,
                 independent: bool = False, amount: int = 0,
                 seed: int = dsp.CONG_SEED) -> np.ndarray:
    """Lecture à vitesse variable, un incrément par bloc
    (:func:`dsp.sample_increment` réglé comme une note), comme la machine
    (:func:`dsp.read_sample`) ; muette après la fin, ou bouclée. ``(n,)``
    d'un échantillon mono, ``(2, n)`` d'un stéréo.

    Mesuré sur la machine le 23 octobre 2026 (export de pistes) :
    l'interpolation linéaire d'avant laissait un écart de −19 dB sur un
    piano joué à l'octave et de −33 dB sur une caisse claire à 48 kHz ;
    celle-ci les ramène sous −68 dB.

    Avec ``timeStretchEnable`` (``independent``) ou ``timeStretchAmount``,
    la vitesse se sépare de la hauteur : dès qu'un bloc n'a plus le rapport
    neutre, la note passe par l'étireur du firmware
    (:mod:`.timestretch`)."""
    if independent or amount:
        neutral = (int(sample_rate) << 24) // dsp.SR
        ratios = [timestretch.speed_ratio(v, neutral, independent, amount)
                  for v in np.asarray(increments, dtype=np.int64)]
        if any(r != timestretch.UNITY for r in ratios):
            return timestretch.stretch(data, increments, ratios, n,
                                       sample_rate, loop, seed)
    return dsp.read_sample(data, increments, n, loop)


# --------------------------------------------------------------------------- #
# La voix
# --------------------------------------------------------------------------- #

def _graine(nom: str) -> int:
    """Graine stable du bruit, tirée du nom du son.

    C'était ``hash(nom)``. Or Python randomise le hachage des chaînes à
    chaque démarrage : le même preset rendait un bruit différent d'une
    session à l'autre, alors que le générateur promet qu'une graine donnée
    redonne le même son. Un test de rendu est tombé dessus — une basse
    « lo-fi » quasi muette, dans un processus sur plusieurs.

    ``crc32`` ne vaut rien en cryptographie, mais il est stable, rapide et
    c'est tout ce qu'on lui demande ici.
    """
    return zlib.crc32(str(nom or "").encode("utf-8")) & 0x7FFFFFFF


def _retrig(osc) -> int:
    """``retrigPhase`` sur 32 bits ; ``0xFFFFFFFF`` quand il est coupé."""
    value = int(getattr(osc, "retrig_phase", -1))
    return dsp.MASK32 if value == -1 else value & dsp.MASK32


def _start_phase(kind: str, retrig: int, rng: np.random.Generator) -> int:
    """La phase de départ d'une voix d'oscillateur : tirée au hasard
    (``randomizeOscPhases``), sauf redémarrage réglé — zéro de l'onde,
    plus ``retrigPhase``."""
    if retrig == dsp.MASK32:
        return int(rng.integers(0, 1 << 32))
    zero = (1 << 30) if kind == "triangle" else 0
    return (zero + retrig) & dsp.MASK32


_WAVE_KINDS = ("sine", "triangle", "square", "saw", "analogSaw",
               "analogSquare")


#: Formes du LFO qui ont une phase : le hasard (``sah``) et la marche
#: aléatoire (``rwalk``) n'en ont pas qu'on puisse reprendre.
PERIODIC_LFOS = ("sine", "triangle", "saw", "square")

#: Précision de la phase du LFO 1 reprise par une voix : 1/16ᵉ de cycle
#: (11° d'écart au plus), soit 16 voix au plus pour une même note — le
#: rendu partagé reste possible. À 64, « ATELIER DEEP HOUSE » entier
#: passait de 21 à 29 s de calcul.
LFO1_PHASE_STEPS = 16


def _lfo_increment(sound: Sound, lfo, key: str, bpm: float,
                   static: "_Patch | None" = None) -> float:
    """L'avance de phase d'un LFO par échantillon : calée sur le tempo s'il
    est synchronisé, sinon sa vitesse et les câbles constants de la note."""
    if getattr(lfo, "sync_level", 0):
        hz = synced_hz(lfo.sync_level, bpm)
        return hz * dsp.Q32 / ENGINE_RATE
    return float(_final_exp(sound, key, static or _Patch(), 1)[0])


def _glide_octaves(semitones: float, t: np.ndarray,
                   glide: float) -> np.ndarray:
    """Ce que le glissé ajoute à la hauteur, en octaves, aux instants ``t``
    d'une note qui part ``semitones`` plus haut (``Voice::render``) : le
    firmware glisse **en fréquence** — le pas de phase va de ``rapport`` à
    1 le long de ``getDecay4`` —, pas en demi-tons."""
    pos = np.clip(np.asarray(t, dtype=np.float64) / glide, 0.0, 1.0) \
        * 8388608.0
    env = np.array([dsp.decay4(p) for p in np.atleast_1d(pos)]) / dsp.Q31
    rapport = 2.0 ** (float(semitones) / 12.0)
    return np.log2(1.0 + env * (rapport - 1.0))


def _lfo1_phase(sound: Sound, start: int, bpm: float) -> int | None:
    """La phase du LFO 1 global à l'échantillon ``start`` du morceau, s'il
    module quelque chose et qu'il est périodique ; ``None`` sinon (la voix
    le prend à sa phase de départ). Arrondie à :data:`LFO1_PHASE_STEPS`."""
    lfo = sound.lfo1
    if lfo.type not in PERIODIC_LFOS \
            or not any(c.source == "lfo1" for c in sound.patch_cables):
        return None
    inc = int(_lfo_increment(sound, lfo, "lfo1Rate", bpm))
    phase = (dsp.lfo_start_phase(lfo.type, False)
             + inc * dsp.BLOCK * (int(start) // dsp.BLOCK)) & dsp.MASK32
    pas = (1 << 32) // LFO1_PHASE_STEPS
    return (int(round(phase / pas)) % LFO1_PHASE_STEPS) * pas


def _render_voice(sound: Sound, note: int, n: int, gate: float,
                  velocity: float, sd: SDCard | None, bpm: float,
                  glide_from: float, rng: np.random.Generator,
                  lfo1_phase: int | None = None, auto=None) -> np.ndarray:
    """Une note du son (``Voice::render``), ``(2, n)`` à l'échelle entière,
    avant les effets du son. ``lfo1_phase`` : là où en est le LFO 1 global
    quand la note part (:func:`_lfo1_phase`). ``auto`` : les réglages
    automatisés du clip pendant la note, ``{nom de preset: entiers du
    fichier, un par bloc}`` — ils prennent la place du réglage, comme un
    bouton tourné."""
    block = dsp.BLOCK
    nb = -(-n // block)
    if auto:
        sound = copy.copy(sound)
        sound._auto = {key: np.clip(np.asarray(values, dtype=np.float64)
                                    [:nb] / 2147483648.0, -1.0, 1.0)
                       for key, values in auto.items()}
    osc1, osc2 = sound.osc1, sound.osc2
    if osc1 is None or osc2 is None:
        log.debug("son sans oscillateur : rendu silencieux")
        return np.zeros((2, n))

    # -- sources constantes de la note (``voice.cpp``) ------------------- #
    midi_velocity = max(1.0, min(127.0, float(velocity) * 127.0))
    constants = {
        "velocity": float(laws.velocity_source(midi_velocity)),
        "note": float(laws.note_source(note)),
        # *random* : une valeur tirée à chaque note, pas une dérive.
        "random": float(rng.uniform(-1.0, 1.0)),
        "aftertouch": 0.0,
    }
    static = _patch(sound, constants, only=set(constants))

    # Un échantillon en mode ONCE se joue jusqu'au bout : le Deluge ignore
    # alors la fin de la note.
    if osc1.is_sample and int(getattr(osc1, "loop_mode", 0)) == 1:
        gate = 1.0
    release_block = nb if gate >= 1.0 else int(round(gate * n / block))

    # -- enveloppes, un bloc à la fois ----------------------------------- #
    envelopes = {}
    end_block = nb
    attack1 = 0.0
    for index, env in ((1, sound.env1), (2, sound.env2)):
        attack, decay, sustain, release = _env_rates(sound, env, index, static)
        has_sustain = int(env.sustain) != INT32_MIN \
            or int(env.decay) > int(env.release)
        values, silent = dsp.envelope_blocks(attack, decay, sustain, release,
                                             nb, release_block, has_sustain)
        if index == 1:
            attack1 = attack
            end_block = silent
        envelopes[index] = values

    # -- LFO ------------------------------------------------------------- #
    # Le LFO 1 est global : il court d'une note à l'autre, et la voix le
    # prend là où il en est (``lfo1_phase``). Le LFO 2 repart à chaque note.
    lfo1 = dsp.lfo_blocks(
        sound.lfo1.type,
        np.full(nb, _lfo_increment(sound, sound.lfo1, "lfo1Rate", bpm,
                                   static)),
        dsp.lfo_start_phase(sound.lfo1.type, False) if lfo1_phase is None
        else int(lfo1_phase), rng)
    lfo2 = dsp.lfo_blocks(sound.lfo2.type, np.full(nb, _lfo_increment(
        sound, sound.lfo2, "lfo2Rate", bpm, static)),
        dsp.lfo_start_phase(sound.lfo2.type, True), rng)

    sources = dict(constants)
    sources.update({
        "envelope1": envelopes[1] / dsp.Q31,
        "envelope2": envelopes[2] / dsp.Q31,
        "lfo1": lfo1 / dsp.Q31,
        "lfo2": lfo2 / dsp.Q31,
    })
    mod = _patch(sound, sources)

    # -- hauteur --------------------------------------------------------- #
    pitch_oct = 4.0 * _preset_u(sound, "pitch") + _blocks(mod.oct("pitch"), nb)
    porta = _display(sound, "portamento", 0.0)
    if glide_from and porta > 0 and sound.polyphonic != "legato":
        glide = laws.glide_seconds(porta)
        if glide > 0:
            t = np.arange(nb, dtype=np.float64) * block / ENGINE_RATE
            pitch_oct = pitch_oct + _glide_octaves(glide_from, t, glide)

    # -- amplitude et filtres ------------------------------------------- #
    instant = attack1 > 245632
    volume = _final_volume(sound, "volume", mod, nb)
    overall = np.minimum(volume * (envelopes[1] / 2.0 + float(1 << 30))
                         * 4.0 / dsp.Q32, dsp.Q31 - 1.0)
    overall_ramp = _ramp(overall, n, overall[0] if instant else 0.0)

    lpf_mode, hpf_mode, route = _filter_modes(sound)
    has_filters = lpf_mode is not None or hpf_mode is not None
    do_lpf = lpf_mode is not None and (
        lpf_mode == "24dBDrive" or _patched(sound, "lpfFrequency")
        or "lpfFrequency" in (auto or {})
        or int(sound.param("lpfFrequency", 0x7FFFFFFF)) < 0x7FFFFFD2
        or int(sound.param("lpfMorph", INT32_MIN)) > INT32_MIN)
    do_hpf = hpf_mode is not None and (
        _patched(sound, "hpfFrequency")
        or int(sound.param("hpfFrequency", INT32_MIN)) != INT32_MIN
        or int(sound.param("hpfMorph", INT32_MIN)) > INT32_MIN)
    voices = max(1, min(8, int(sound.unison_num or 1)))
    neutral_unison = math.floor(134217728.0 / math.sqrt(voices))
    filter_gain = np.full(nb, 2.0 * neutral_unison)
    lpf = hpf = None
    if do_lpf:
        lpf = (dsp.svf_config if lpf_mode in _SVF else dsp.lpf_config)(
            lpf_mode, _final_exp(sound, "lpfFrequency", mod, nb, 50.0),
            _final_linear(sound, "lpfResonance", mod, nb, 0.0),
            _final_linear(sound, "lpfMorph", mod, nb, 0.0))
        filter_gain = filter_gain * lpf.gain
    filter_gain = np.floor(filter_gain * 1720000000.0 / dsp.Q32) * 2.0
    if do_hpf and hpf_mode in _SVF:
        # ``FilterSet::setConfig`` : la résonance quantifiée comme pour
        # l'échelle, le « morph » inversé (passe-haut, bande, puis bas).
        res = _final_linear(sound, "hpfResonance", mod, nb, 0.0)
        hpf = dsp.svf_config(
            hpf_mode, _final_exp(sound, "hpfFrequency", mod, nb, 0.0),
            np.floor(res / float(1 << 21)) * float(1 << 21),
            float((1 << 29) - 1)
            - _final_linear(sound, "hpfMorph", mod, nb, 0.0))
    elif do_hpf:
        hpf = dsp.hpf_config(_final_exp(sound, "hpfFrequency", mod, nb, 0.0),
                             _final_linear(sound, "hpfResonance", mod, nb,
                                           0.0))
        filter_gain = filter_gain * hpf.gain
    jumps = np.concatenate(([False], filter_gain[1:] != filter_gain[:-1]))

    # -- oscillateurs ---------------------------------------------------- #
    stereo_unison = bool(sound.unison_spread) and voices > 1
    pans =dsp.unison_pans(int(sound.unison_spread or 0), voices)
    unison_l, unison_r = dsp.pan_amplitudes(pans)
    buf = np.zeros((2, n)) if stereo_unison else np.zeros((1, n))
    stereo_waves = []

    def add(wave, u):
        if wave.ndim == 2:
            # Un échantillon stéréo s'ajoute après les sources mono, que le
            # firmware recopie alors sur les deux canaux (``Voice::render``).
            stereo_waves.append((wave, u))
            return
        if stereo_unison:
            dsp.mix_into(buf[0], wave, unison_l[u])
            dsp.mix_into(buf[1], wave, unison_r[u])
        else:
            buf[0] += wave

    # La hauteur, en entiers comme la machine (``calculatePhaseIncrements``,
    # puis ``adjustPitch`` au rendu) : réglages fins de l'oscillateur et du
    # son, désaccord de l'unisson — chacun lu dans ``centAdjustTableSmall``
    # et tronqué —, puis hauteur d'ensemble et hauteur propre, par bloc.
    detuners = dsp.unison_detuners(int(sound.unison_detune or 0), voices)
    master = dsp.fine_tuner(0)
    overall_pitch = dsp.pitch_adjustment(pitch_oct)

    def tuned(base, cents_offset, extra_oct):
        fine = max(-50, min(50, int(cents_offset or 0))) * dsp.CENT_SCALE
        inc = dsp.fine_tune(dsp.fine_tune(base, dsp.fine_tuner(fine)), master)
        own = dsp.pitch_adjustment(np.broadcast_to(
            np.asarray(extra_oct, dtype=np.float64), (nb,)))
        out = []
        for u in range(voices):
            v = dsp.fine_tune(inc, detuners[u]) if voices > 1 else inc
            out.append(dsp.adjust_pitch(dsp.adjust_pitch(
                np.full(nb, v, dtype=np.int64), overall_pitch), own))
        return out

    def increments(transpose, cents_offset, extra_oct):
        return tuned(dsp.note_increment(note + int(sound.transpose)
                                        + int(transpose)),
                     cents_offset, extra_oct)

    def osc_kind(osc):
        kind = str(osc.type or "")
        if kind in _WAVE_KINDS:
            return kind
        if kind in ("inLeft", "inRight", "inStereo"):
            return None   # l'entrée audio : rien à entendre ici
        return "saw"      # échantillon absent, DX7 : une dent de scie

    letters = ("A", "B")
    pulse = {}
    osc_oct = {}
    for s, letter in enumerate(letters):
        pw = _final_hybrid(sound, "osc%sPulseWidth" % letter, mod, nb)
        pulse[s] = np.clip(np.round(pw * dsp.Q31), -dsp.Q31,
                           dsp.Q31 - 1.0).astype(np.int64)
        osc_oct[s] = 4.0 * _preset_u(sound, "osc%sPitch" % letter) \
            + _blocks(mod.oct("osc%sPitch" % letter), nb)

    if sound.mode == "fm":
        _fm_sources(sound, mod, nb, n, overall, instant, neutral_unison,
                    increments, osc_oct, pitch_oct, add, rng)
    else:
        # Bruit : une fois pour toute la voix (``voice.cpp``).
        noise = _final_volume(sound, "noiseVolume", mod, nb, 0.0)
        if np.any(noise > 0):
            level = noise / 2.0
            if has_filters:
                level = level * filter_gain / dsp.Q32 * 16.0
            level = np.minimum(level, 268435455.0) / 4.0
            amp = np.repeat(level, block)[:n]
            for c in range(buf.shape[0]):
                buf[c] += rng.integers(-(1 << 31), 1 << 31, n) * amp / dsp.Q32

        if sound.mode == "ringmod":
            ring = np.full(nb, float(1 << 27))
            if has_filters:
                ring = ring * filter_gain / dsp.Q32 * 16.0
            kinds = [osc_kind(osc1) or "saw", osc_kind(osc2) or "saw"]
            for kind in kinds:
                if kind in ("saw", "analogSaw"):
                    ring = ring * 2.0
            incs = [increments(osc.transpose, osc.cents, osc_oct[s])
                    for s, osc in enumerate((osc1, osc2))]
            ring_amp = np.repeat(ring, block)[:n]
            for u in range(voices):
                waves = []
                for s, osc in enumerate((osc1, osc2)):
                    retrig = _retrig(osc)
                    start = _start_phase(kinds[s], retrig, rng)
                    wave, _ = dsp.oscillator(kinds[s], incs[s][u], n, start,
                                             None, pulse[s], retrig)
                    waves.append(wave)
                add(waves[0] * waves[1] / dsp.Q32 * ring_amp / dsp.Q32, u)
        else:
            scratch = None
            for s, (osc, letter) in enumerate(zip((osc1, osc2), letters)):
                volume_s = _final_volume(sound, "osc%sVolume" % letter, mod,
                                         nb, 50.0 if s == 0 else 0.0)
                if not np.any(volume_s > 0):
                    continue
                if has_filters:
                    amp_blocks = np.round(volume_s * filter_gain / dsp.Q32)
                else:
                    amp_blocks = np.floor(volume_s / 16.0)
                amp = _ramp(amp_blocks, n, amp_blocks[0] if instant else 0.0,
                            jumps)
                # Une table d'onde est lue par cycles, plus bas : prise pour
                # un échantillon, elle sonnait à 21 Hz (sa période de 2 048
                # points).
                lu = osc.is_sample and osc.type != "wavetable"
                source = _sample_source(osc, note + int(sound.transpose)) \
                    if lu else osc
                sample = _load_sample(sd, source) if lu else None
                if sample is not None:
                    data, file_sr = sample
                    loop = int(getattr(osc, "loop_mode", 0)) == 2
                    base = dsp.sample_increment(
                        note + int(sound.transpose) + int(source.transpose),
                        file_sr)
                    # L'étirement se règle sur l'oscillateur, pas sur la
                    # tranche (``Source::sampleControls``) ; chaque voix
                    # d'unisson tire ses sauts de son côté.
                    independent = bool(getattr(osc, "time_stretch_enable", 0))
                    amount = int(getattr(osc, "time_stretch_amount", 0) or 0)
                    for u, incs in enumerate(tuned(base, source.cents,
                                                   osc_oct[s])):
                        add(4.0 * amp * _sample_wave(
                            data, incs, n, loop, file_sr, independent, amount,
                            (dsp.CONG_SEED + u) & 0xFFFFFFFF), u)
                    continue
                if osc.type == "wavetable":
                    incs = increments(osc.transpose, osc.cents, osc_oct[s])
                    table = _wavetable_table(
                        sd, osc, max(float(np.max(i)) for i in incs))
                    if table is not None:
                        # ``sourceWaveIndexLastTime + 2³⁰`` : la valeur finale
                        # de la position, en rampe d'un bloc au suivant.
                        place = (_final_hybrid(
                            sound, "osc%sWavetablePosition" % letter, mod,
                            nb) + 1.0) / 2.0
                        place = _ramp(place, n, float(place[0]))
                        retrig = _retrig(osc)
                        for u in range(voices):
                            wave, _ = dsp.wavetable_oscillator(
                                table, incs[u], n,
                                _start_phase("wavetable", retrig, rng), amp,
                                place)
                            add(wave, u)
                        continue
                kind = osc_kind(osc)
                if kind is None:
                    continue
                incs = increments(osc.transpose, osc.cents, osc_oct[s])
                retrig = _retrig(osc)
                if scratch is None:
                    # Un seul tampon pour toutes les ondes de la note :
                    # chacune est ajoutée avant que la suivante ne l'écrase.
                    scratch = np.empty(n)
                for u in range(voices):
                    wave, _ = dsp.oscillator(
                        kind, incs[u], n, _start_phase(kind, retrig, rng), amp,
                        pulse[s], retrig, out=scratch)
                    add(wave, u)

    if stereo_waves:
        if buf.shape[0] == 1:
            buf = np.vstack((buf, buf))
        for wave, u in stereo_waves:
            if stereo_unison:
                buf[0] += wave[0] * unison_l[u]
                buf[1] += wave[1] * unison_r[u]
            else:
                buf += wave

    # -- filtres, volume, saturation, panoramique ----------------------- #
    out = np.zeros((2, n))
    lpf_cfg = lpf if do_lpf else None
    hpf_cfg = hpf if do_hpf else None
    clipping = int(sound.clipping_amount or 0)
    channels = []
    for c in range(buf.shape[0]):
        x = buf[c]
        if lpf_cfg is not None or hpf_cfg is not None:
            jitter = dsp.ladder_jitter(n, rng)[0] if lpf_cfg is not None \
                else np.ones(n)
            x = _filtered(x, route, lpf_cfg, hpf_cfg, jitter)
        if sound.mode != "fm":
            x = x * overall_ramp
            x /= dsp.Q31
        if clipping > 0:
            x, _ = dsp.saturate(x, clipping)
        channels.append(x)
    if len(channels) == 1:
        channels.append(channels[0])
    out[0], out[1] = channels
    if _patched(sound, "pan") or "pan" in (auto or {}):
        pan = _final_hybrid(sound, "pan", mod, nb) * float(1 << 30)
        left, right = dsp.pan_amplitudes(pan)
        out[0] *= np.repeat(left, block)[:n]
        out[1] *= np.repeat(right, block)[:n]
    if end_block < nb:
        out[:, end_block * block:] = 0.0
    return out


def _fm_sources(sound: Sound, mod: _Patch, nb: int, n: int,
                overall: np.ndarray, instant: bool, neutral_unison: float,
                increments, osc_oct: dict, pitch_oct: np.ndarray, add,
                rng: np.random.Generator) -> None:
    """Le moteur FM (``voice.cpp``) : le second modulateur, éventuellement
    passé dans le premier, puis les deux additionnés modulent la phase des
    deux porteuses. L'amplitude d'ensemble (volume, enveloppe 1) est déjà
    dans celle des porteuses."""
    block = dsp.BLOCK
    overall_fm = overall * neutral_unison / dsp.Q32 * 8.0
    carriers = []
    sources = zip((sound.osc1, sound.osc2), ("A", "B"))
    for s, (osc, letter) in enumerate(sources):
        volume_s = _final_volume(sound, "osc%sVolume" % letter, mod, nb,
                                 50.0 if s == 0 else 0.0)
        amp_blocks = np.minimum(volume_s * overall_fm / dsp.Q32, 134217727.0)
        amp = _ramp(amp_blocks, n, amp_blocks[0] if instant else 0.0)
        feedback = _final_linear(sound, "carrier%dFeedback" % (s + 1), mod,
                                 nb, 0.0)
        carriers.append((osc, amp, amp_blocks, feedback,
                         increments(osc.transpose, osc.cents, osc_oct[s])))
    modulators = []
    for m, modulator in enumerate((sound.modulator1, sound.modulator2)):
        amount = _final_volume(sound, "modulator%dAmount" % (m + 1), mod, nb,
                               0.0)
        feedback = _final_linear(sound, "modulator%dFeedback" % (m + 1), mod,
                                 nb, 0.0)
        extra = _blocks(mod.oct("modulator%dPitch" % (m + 1)), nb)
        modulators.append((modulator, amount, _ramp(amount, n, amount[0]),
                           feedback,
                           increments(modulator.transpose, modulator.cents,
                                      extra)))
    chain = bool(int(getattr(sound.modulator2, "to_modulator1", 0) or 0))
    active = [bool(np.any(m[1] > 0)) for m in modulators]

    def phase_of(thing):
        retrig = _retrig(thing)
        if retrig == dsp.MASK32:
            return int(rng.integers(0, 1 << 32))
        return retrig

    for u in range(len(carriers[0][4])):
        modulation = None
        if active[1] and not (chain and not active[0]):
            m1 = modulators[1]
            modulation, _, _ = dsp.fm_operator(m1[4][u], n, phase_of(m1[0]),
                                               m1[2], None, m1[3])
            m0 = modulators[0]
            if chain:
                modulation, _, _ = dsp.fm_operator(
                    m0[4][u], n, phase_of(m0[0]), m0[2], modulation, m0[3])
            elif active[0]:
                extra, _, _ = dsp.fm_operator(m0[4][u], n, phase_of(m0[0]),
                                              m0[2], None, m0[3])
                modulation = modulation + extra
        elif active[0] and not active[1]:
            m0 = modulators[0]
            modulation, _, _ = dsp.fm_operator(m0[4][u], n, phase_of(m0[0]),
                                               m0[2], None, m0[3])
        for osc, amp, amp_blocks, feedback, incs in carriers:
            if not np.any(amp_blocks > 0):
                continue
            wave, _, _ = dsp.fm_operator(incs[u], n, phase_of(osc), amp,
                                         modulation, feedback)
            add(wave, u)


# --------------------------------------------------------------------------- #
# Les effets du son
# --------------------------------------------------------------------------- #

def _raw(sound: Sound, key: str, default: int) -> float:
    """Valeur brute d'un réglage de fichier (``eq`` compris)."""
    try:
        return float(int(sound.param(key, default)))
    except (TypeError, ValueError):
        return float(default)


def _sidechain_cable(sound: Sound) -> int:
    """La force brute du câble sidechain → volume post-envoi, 0 sans câble."""
    for cable in sound.patch_cables:
        if cable.source in SIDECHAIN_SOURCES \
                and param_of_destination(cable.destination) \
                == "volumePostReverbSend":
            return int(cable.amount)
    return 0


def _sidechain_source(sound: Sound, hits, bpm: float) -> np.ndarray | None:
    """La source *sidechain* du son, −1..0 par bloc, ou ``None`` s'il ne
    s'en sert pas ou si aucun coup ne tombe (``SideChain::render``)."""
    if not any(c.source in SIDECHAIN_SOURCES for c in sound.patch_cables) \
            or not any(hits):
        return None
    level = int(getattr(sound, "comp_sync_level", 0) or 0)
    values = dsp.sidechain_blocks(
        hits, dsp.sidechain_rate(sound.comp_attack, level, bpm),
        dsp.sidechain_rate(sound.comp_release, level, bpm),
        _sound_shape(sound),
        instant=int(sound.comp_attack) == dsp.SIDECHAIN_INSTANT_ATTACK)
    return values / dsp.Q31


#: La forme de la pompe d'un son chargé dont le fichier ne dit rien
#: (``Sound::createParamManagerForLoading``, sound.cpp l.3299 en 1.3.0) —
#: et non celle d'un kit (:data:`SIDECHAIN_SHAPE`).
LOADED_SIDECHAIN_SHAPE = 2147483647


def _sound_shape(sound: Sound) -> int:
    """La forme de la pompe d'un son (``compressorShape``)."""
    return int(sound.param("compressorShape",
                           sound.param("sidechainCompressorShape",
                                       LOADED_SIDECHAIN_SHAPE)))


# --------------------------------------------------------------------------- #
# La pompe de la réverbération du morceau
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class ReverbPump:
    """La pompe de la réverbération du morceau (``updateReverbParams``) :
    la profondeur (``reverbSidechainVolumeInEffect``), la forme, l'attaque,
    la relâche et le calage de l'élément élu — ou ceux que le morceau règle
    à la main."""

    depth: int
    shape: int
    attack: int
    release: int
    sync_level: int


#: « Elle suit la pompe de la piste » : chaque rendu choisit parmi ses
#: propres sons (l'aperçu d'un preset, la page Morceaux).
_OWN = object()


def _reverb_amount(thing) -> int:
    """Le réglage brut d'envoi vers la réverbération d'un son ou de l'étage
    d'un kit — ni câbles, ni volume (sound.cpp l.2247-2263)."""
    if isinstance(thing, Kit):
        return int((thing.params or {}).get("reverbAmount", INT32_MIN))
    return int(thing.param("reverbAmount", INT32_MIN))


def reverb_pump(things, manual=None, floor: int = INT32_MIN
                ) -> ReverbPump | None:
    """La pompe de la réverbération du morceau (audio_engine.cpp
    l.1477-1546) ; ``None`` : elle ne pompe pas.

    :param things: dans l'ordre des pistes, chaque son (synthé, rangée de
        kit) et chaque kit (son étage) qui jouent ; un son dont l'envoi est
        automatisé n'y est pas.
    :param manual: les attributs du ``<compressor>`` de ``<reverb>`` ; un
        ``volume`` positif ou nul est un réglage à la main (0 : coupée).
    :param floor: l'envoi du morceau : il faut l'emporter sur lui.

    En automatique, l'élu est le plus réverbéré (le premier, à égalité) ;
    sa profondeur est la force de son câble sidechain → volume post-envoi,
    ou, pour l'étage d'un kit, ``(sidechainCompressorVolume >> 2) + 2²⁹``.
    """
    if manual:
        volume = _int_attr(manual.get("volume"), -1)
        if volume >= 0:
            if volume == 0:
                return None
            return ReverbPump(volume,
                              _int_attr(manual.get("shape"), SIDECHAIN_SHAPE),
                              _int_attr(manual.get("attack"), 0),
                              _int_attr(manual.get("release"), 0),
                              _int_attr(manual.get("syncLevel"), 0))
    best, top = None, int(floor)
    for thing in things:
        amount = _reverb_amount(thing)
        if amount != INT32_MIN and amount > top:
            best, top = thing, amount
    if best is None:
        return None
    if isinstance(best, Kit):
        params = best.params or {}
        depth = (int(params.get("sidechainCompressorVolume", INT32_MIN)) >> 2) \
            + (1 << 29)
        shape = int(params.get("sidechainCompressorShape", SIDECHAIN_SHAPE))
    else:
        depth = _sidechain_cable(best)
        shape = _sound_shape(best)
    if not depth:
        return None
    return ReverbPump(int(depth), shape, int(best.comp_attack),
                      int(best.comp_release),
                      int(getattr(best, "comp_sync_level", 0) or 0))


def _int_attr(text, default: int) -> int:
    try:
        value = int(str(text).strip(), 0)
    except (TypeError, ValueError):
        return int(default)
    return value - (1 << 32) if value >= 1 << 31 else value


def _pump_gain(pump: ReverbPump | None, hits, bpm: float, n: int
               ) -> np.ndarray | None:
    """Le gain de la sortie de la réverbération, échantillon par
    échantillon : ``pv = mul(source, profondeur) + 2²⁹``,
    ``(pv >> 15)·(pv >> 14)`` sur 2²⁹ (audio_engine.cpp l.1042-1044) ;
    ``None`` sans pompe ni coup."""
    if pump is None or not any(hits):
        return None
    side = dsp.sidechain_blocks(
        hits, dsp.sidechain_rate(pump.attack, pump.sync_level, bpm),
        dsp.sidechain_rate(pump.release, pump.sync_level, bpm), pump.shape,
        instant=pump.attack == dsp.SIDECHAIN_INSTANT_ATTACK)
    p = np.floor(np.asarray(side, dtype=np.float64) * float(pump.depth)
                 / dsp.Q32) + float(1 << 29)
    gain = np.floor(p / 32768.0) * np.floor(p / 16384.0) / float(1 << 29)
    return np.repeat(gain, dsp.BLOCK)[:n]


def _sound_chain(sound: Sound, stereo: np.ndarray, bpm: float,
                 limit_feedback: bool, side: np.ndarray | None = None,
                 volume: np.ndarray | None = None
                 ) -> tuple[np.ndarray, np.ndarray]:
    """Les effets du son entier, voix additionnées (``Sound::render``) :
    panoramique, réduction, mod FX, égaliseur, delay, puis l'envoi vers la
    réverbération et le volume post-effets. Les modulations s'y prennent au
    repos. Rend ``(sec, envoi)`` à l'échelle entière.

    :param limit_feedback: le Deluge borne la rétroaction du delay à 0,94
        hors lecture d'un clip — l'audition d'un preset.
    :param side: la source *sidechain* du son par bloc
        (:func:`_sidechain_source`) : elle module le volume d'après l'envoi
        vers la réverbération — le pompage.
    :param volume: l'automation du volume du son (entiers du fichier, un
        par bloc) : le volume post-effets suit la courbe, par la même loi
        que le réglage, une rampe dans chaque bloc.
    """
    rest = {"velocity": 0.0, "note": 0.0, "random": 0.0, "aftertouch": 0.0}
    mod = _patch(sound, rest, only=set(rest))
    out = np.array(stereo, dtype=np.float64)
    n = out.shape[1]

    if not _patched(sound, "pan"):
        left, right = dsp.pan_amplitudes(laws.raw_unit(
            sound.param("pan", 0)) * float(1 << 30))
        out[0] *= float(left)
        out[1] *= float(right)

    post_fx = float(_final_volume(sound, "volumePostFX", mod, 1, 40.0)[0])
    post_reverb = float(_final_volume(sound, "volumePostReverbSend", mod,
                                      1)[0])
    if side is not None:
        ducked = _patch(sound, {s: side for s in SIDECHAIN_SOURCES},
                        only=set(SIDECHAIN_SOURCES))
        if "volumePostReverbSend" in ducked:
            pumped = _Patch()
            pumped.factors["volumePostReverbSend"] = \
                mod.factor("volumePostReverbSend") \
                * ducked.factor("volumePostReverbSend")
            blocks = _final_volume(sound, "volumePostReverbSend", pumped,
                                   len(side))
            # Comme toute amplitude du firmware : une rampe dans le bloc.
            post_reverb = _ramp(blocks, n, float(blocks[0]))
    reverb_amount = float(_final_volume(sound, "reverbAmount", mod, 1, 0.0)[0])

    out, post_fx = dsp.bitcrush_srr(out, _raw(sound, "bitCrush", INT32_MIN),
                                    _raw(sound, "sampleRateReduction",
                                         INT32_MIN), post_fx)
    rate = float(_final_exp(sound, "modFXRate", mod, 1)[0])
    depth = float(_final_volume(sound, "modFXDepth", mod, 1)[0])
    out, post_fx = dsp.mod_fx(out, sound.mod_fx_type, rate, depth,
                              _raw(sound, "modFXOffset", 0),
                              _raw(sound, "modFXFeedback", 0), post_fx)
    eq = getattr(sound, "eq", {}) or {}
    out = dsp.equalizer(out, float(eq.get("bass", 0)),
                        float(eq.get("treble", 0)),
                        float(eq.get("bassFrequency", 0)),
                        float(eq.get("trebleFrequency", 0)))

    feedback = float(_final_linear(sound, "delayFeedback", mod, 1, 0.0)[0])
    if limit_feedback:
        feedback = min(feedback, float((1 << 30) - (1 << 26)))
    if feedback >= 256:
        delay_rate = float(_final_exp(sound, "delayRate", mod, 1)[0])
        level = int(getattr(sound, "delay_sync_level", 0) or 0)
        if level > 0:
            hz = synced_hz(level, bpm)
            seconds = 1.0 / hz if hz > 0 else 0.25
            length = min(max(seconds * ENGINE_RATE * float(1 << 24)
                             / max(delay_rate, 1.0), 1.0), 88200.0)
        else:
            length = float(dsp.delay_samples(delay_rate))
        out = dsp.delay(out, length, feedback,
                        bool(getattr(sound, "delay_ping_pong", 1)),
                        bool(getattr(sound, "delay_analog", 0)))

    # ``processReverbSendAndVolume`` : l'envoi suit le volume du morceau et
    # le volume post-effets du son.
    send_amount = SONG_REVERB_ADJUST * reverb_amount / float(1 << 27)
    send_and_post = post_fx * send_amount / float(1 << 27)
    send = (out[0] + out[1]) * send_and_post * 2.0 / dsp.Q32 \
        if reverb_amount > 0 else np.zeros(n)
    dry = out * (post_reverb * post_fx / float(1 << 54))
    if volume is not None and len(volume):
        # Le volume automatisé, rapporté au réglage fixe qui a servi
        # ci-dessus : la même loi, bloc par bloc.
        moving = copy.copy(sound)
        moving._auto = {"volume": np.clip(np.asarray(volume, np.float64)
                                          / 2147483648.0, -1.0, 1.0)}
        blocks = _final_volume(moving, "volumePostFX", mod, len(volume),
                               40.0)
        still = float(_final_volume(sound, "volumePostFX", mod, 1, 40.0)[0])
        ratio = blocks / max(still, 1.0)
        gain = _ramp(ratio, n, float(ratio[0]))
        dry = dry * gain[None, :]
        send = send * gain
    # ``Sound::render`` finit par le compresseur du son, s'il est en
    # service : après l'envoi vers la réverbération, sur le son sec.
    threshold = _raw(sound, "compressorThreshold", 0)
    if threshold > 0:
        dry = dsp.instrument_compressor(
            dry, threshold, post_fx, getattr(sound, "compressor", None))
    return dry, send


# --------------------------------------------------------------------------- #
# Fréquence de sortie
# --------------------------------------------------------------------------- #

def _resampled(audio: np.ndarray, frames: int) -> np.ndarray:
    """``(n, 2)`` ramené à ``frames`` images par interpolation linéaire,
    après une moyenne glissante de la largeur du rapport quand on descend
    (contre le repliement). L'application rend à 44,1 kHz : seuls les tests
    descendent à 22,05 kHz."""
    audio = np.asarray(audio, dtype=np.float64)
    if audio.shape[0] == frames:
        return audio
    if audio.shape[0] == 0:
        return np.zeros((frames, 2))
    ratio = audio.shape[0] / float(max(frames, 1))
    width = int(round(ratio))
    if width > 1:
        kernel = np.ones(width) / width
        audio = np.stack([np.convolve(audio[:, c], kernel, mode="same")
                          for c in range(audio.shape[1])], axis=1)
    src = np.arange(audio.shape[0], dtype=np.float64)
    dst = np.linspace(0.0, audio.shape[0] - 1, frames)
    return np.stack([np.interp(dst, src, audio[:, c])
                     for c in range(audio.shape[1])], axis=1)


def _to_engine(audio: np.ndarray, sr: int) -> np.ndarray:
    """Un rendu ``(n, 2)`` à ``sr``, ramené à la fréquence du moteur."""
    if int(sr) == ENGINE_RATE:
        return np.asarray(audio, dtype=np.float64)
    frames = max(1, int(round(audio.shape[0] * ENGINE_RATE / float(sr))))
    return _resampled(audio, frames)


# --------------------------------------------------------------------------- #
# Rendu d'un son
# --------------------------------------------------------------------------- #

def sound_effects(sound: Sound, audio: np.ndarray, sr: int = 44100,
                  bpm: float = PREVIEW_BPM, limit_feedback: bool = True
                  ) -> np.ndarray:
    """Les effets d'un son — panoramique, réduction, mod FX, égaliseur,
    delay, réverbération — sur un rendu stéréo de ses voix déjà
    additionnées (:func:`render_sound` avec ``effects=False``), comme le
    Deluge les applique au son entier."""
    if audio.size == 0:
        return audio
    frames = audio.shape[0]
    engine = _to_engine(audio, sr).T / dsp.OUTPUT_GAIN
    dry, send = _sound_chain(sound, engine, bpm, limit_feedback)
    mixed = dsp.output_stage(dry + dsp.reverb(send, PREVIEW_REVERB))
    return _resampled(mixed.T, frames).astype(np.float32)


def render_sound(sound: Sound, note: int = 48, seconds: float = 2.5,
                 sr: int = 44100, gate: float = 0.7, velocity: float = 0.9,
                 sd: SDCard | None = None, bpm: float = PREVIEW_BPM,
                 glide_from: float = 0.0, effects: bool = True
                 ) -> np.ndarray:
    """Rend un son en float32, forme ``(frames, 2)``.

    :param note: note MIDI jouée.
    :param gate: fraction de la durée pendant laquelle la touche est tenue.
    :param velocity: vélocité de 0 à 1 (×127 pour la machine) ; elle
        n'agit que par les câbles qui partent de ``velocity``, comme sur le
        Deluge.
    :param sd: carte, nécessaire pour lire les oscillateurs de type
        ``sample``. Sans elle, ces oscillateurs sont remplacés par une onde.
    :param bpm: tempo, pour un LFO ou un delay calés sur le morceau.
    :param glide_from: écart en demi-tons de la note précédente : la note
        part de là et glisse, si le son a un glissé (``portamento``) et
        n'est pas en legato (``Voice::setupPorta``).
    :param effects: ``False`` rend la voix seule, avant panoramique, mod FX,
        delay, réverbération et volume — :func:`render_parts` les applique
        au son entier (:func:`sound_effects`).

    Le niveau est celui de la sortie du Deluge, au volume du morceau que
    l'atelier écrit ; une crête au-delà de 0,99 ramène le tout sous 0,99,
    là où la machine écrêterait. Ne lève jamais : un son impossible à
    rendre donne un tableau silencieux. Un son dont l'arpégiateur est
    allumé arpège la note tenue (:mod:`.arpeggio`).
    """
    from . import arpeggio

    if effects and arpeggio.settings_of(sound) is not None:
        audio = _arpeggiated(sound, note, seconds, sr, gate, velocity, sd,
                             bpm)
    else:
        audio = _render_float(sound, note, seconds, sr, gate, velocity, sd,
                              bpm, glide_from, effects)
    if effects:
        peak = float(np.max(np.abs(audio)))
        if peak > 0.99:
            audio *= 0.99 / peak
    return audio


def _arpeggiated(sound: Sound, note: int, seconds: float, sr: int,
                 gate: float, velocity: float, sd: SDCard | None,
                 bpm: float) -> np.ndarray:
    """La note tenue d'un aperçu, arpégée par :func:`render_parts` puis
    ramenée à la durée demandée."""
    from .accomp import NoteEvent

    frames = max(1, int(float(seconds) * int(sr)))
    tempo = float(bpm) if bpm and bpm > 0 else PREVIEW_BPM
    steps = float(seconds) * float(gate) * tempo / 15.0
    try:
        audio = render_parts(
            {"son": [NoteEvent(0.0, steps, int(note),
                               max(1, min(100, round(velocity * 100))))]},
            {"son": sound}, bpm=tempo, sr=sr, sd=sd, normalize=False)
    except Exception:  # noqa: BLE001 - rempart : on rend du silence
        log.exception("aperçu arpégé impossible")
        audio = None
    out = np.zeros((frames, 2), dtype=np.float32)
    if audio is not None:
        n = min(frames, audio.shape[0])
        out[:n] = audio[:n]
    return out


def _render_float(sound: Sound, note: int, seconds: float, sr: int,
                  gate: float, velocity: float, sd: SDCard | None,
                  bpm: float, glide_from: float = 0.0,
                  effects: bool = True) -> np.ndarray:
    """:func:`render_sound` sans le rattrapage de crête : les rendus qu'on
    additionne (rangées d'un kit, coups d'un motif) gardent ainsi leurs
    rapports, et seul le mélange est ramené."""
    frames = max(1, int(float(seconds) * int(sr)))
    try:
        n = max(1, int(round(float(seconds) * ENGINE_RATE)))
        rng = np.random.default_rng(_graine(sound.name))
        voice = _render_voice(sound, int(note), n, float(gate),
                              float(velocity), sd, float(bpm),
                              float(glide_from or 0.0), rng)
        if effects:
            dry, send = _sound_chain(sound, voice, float(bpm), True)
            voice = dsp.output_stage(dry + dsp.reverb(send, PREVIEW_REVERB))
        else:
            # La voix seule, au gain de sortie : :func:`sound_effects` la
            # reprend et passe l'étage de sortie une fois, à la fin.
            voice = voice * dsp.OUTPUT_GAIN
        audio = _resampled(voice.T, frames)
        # Un fondu de 5 ms en fin de rendu : la fenêtre se termine parfois
        # au milieu du son, et une coupure nette s'entend comme un clic.
        fade = min(frames, max(1, int(0.005 * int(sr))))
        audio[-fade:] *= np.linspace(1.0, 0.0, fade)[:, None]
        return audio.astype(np.float32)
    except Exception as exc:  # noqa: BLE001 - rempart : on rend du silence
        log.exception("rendu impossible : %s", exc)
        return np.zeros((frames, 2), dtype=np.float32)


def tail_seconds(sound: Sound) -> float:
    """Durée d'extinction d'une note : le release de l'enveloppe 1, selon
    le firmware, jusqu'à −40 dB — 80 % de l'étape, la courbe
    ``decayTableSmall8`` y valant 1/100 —, borné à :data:`MAX_TAIL_S`."""
    try:
        release = float(laws.release_seconds(
            laws.raw_unit(sound.env1.release)))
    except Exception:  # noqa: BLE001
        release = 0.8
    return max(0.2, min(MAX_TAIL_S, 0.8 * release))


# --------------------------------------------------------------------------- #
# Aperçus
# --------------------------------------------------------------------------- #

#: Phrases d'audition par catégorie : un lead se juge sur une mélodie, une
#: nappe sur un accord tenu, une basse sur une note grave répétée.
_PREVIEW_NOTES: dict[str, list[int]] = {
    "Bass": [36, 36, 43, 36],
    "Lead": [60, 63, 67, 70],
    "Pad": [48, 55, 60, 64],
    "Pluck": [60, 64, 67, 72],
    "Keys": [48, 52, 55, 60],
    "Drone": [36],
    "Arp": [60, 64, 67, 72],
    "FX": [48],
    "Autre": [48, 55],
}


def preview_notes(sound: Sound) -> list[int]:
    """La petite phrase d'audition d'un son, selon sa catégorie : celle que
    rend l'ordinateur, et que joue le Deluge branché."""
    try:
        category = sound.category_guess()
    except Exception:  # noqa: BLE001
        category = "Autre"
    return list(_PREVIEW_NOTES.get(category, _PREVIEW_NOTES["Autre"]))



def render_preview(preset: SynthPreset, notes: list[int] | None = None,
                   sr: int = 44100, sd: SDCard | None = None) -> np.ndarray:
    """Petite phrase d'audition, choisie selon la catégorie du preset.

    Les notes se succèdent avec un léger recouvrement, pour que les queues de
    réverbération ne soient pas coupées net ; les effets traitent la phrase
    entière, comme le son entier sur la machine.
    """
    sound = preset.sound
    if notes is None:
        notes = preview_notes(sound)
    notes = [int(n) for n in (notes or [48]) if 0 <= int(n) <= 127] or [48]

    step = 0.55
    tail = 1.1
    total_s = step * len(notes) + tail
    frames = int(total_s * sr)
    n = int(total_s * ENGINE_RATE)
    voices = np.zeros((2, n))
    try:
        rng = np.random.default_rng(_graine(sound.name))
        length = int((step + tail) * ENGINE_RATE)
        for index, note in enumerate(notes):
            start = int(index * step * ENGINE_RATE)
            count = min(length, n - start)
            if count <= 0:
                continue
            voice = _render_voice(sound, note, count, 0.6 * length / count,
                                  0.85, sd, PREVIEW_BPM, 0.0, rng,
                                  _lfo1_phase(sound, start, PREVIEW_BPM))
            voices[:, start:start + count] += voice
        dry, send = _sound_chain(sound, voices, PREVIEW_BPM, True)
        mixed = dry + dsp.reverb(send, PREVIEW_REVERB)
    except Exception as exc:  # noqa: BLE001 - rempart : on rend du silence
        log.exception("aperçu impossible : %s", exc)
        return np.zeros((frames, 2), dtype=np.float32)
    out = _resampled(dsp.output_stage(mixed).T, frames)
    peak = float(np.max(np.abs(out)))
    if peak > 0.99:
        out *= 0.99 / peak
    return out.astype(np.float32)


#: Le nombre de fils qui calculent les voix d'une écoute. Mesuré sur la
#: machine de l'utilisateur (24 cœurs, 5 novembre 2026) : 3 ou 4 fils
#: rendent une section 1,7 fois plus vite qu'un seul, 6 ou 8 moins bien que
#: 4 — la part de Python de chaque voix ne se partage pas, et les fils s'y
#: attendent ; la mémoire fraîche des tableaux neufs non plus.
WORKERS = max(1, min(4, (os.cpu_count() or 1) - 1))


def _run_all(tasks: list, should_stop=None) -> list | None:
    """Les résultats de ``tasks`` (fonctions sans argument), dans l'ordre ;
    ``None`` si ``should_stop`` devient vrai en route.

    Quand les boucles du traitement du signal sont compilées, elles laissent
    les autres fils calculer pendant qu'elles tournent : les tâches se
    répartissent alors sur :data:`WORKERS` fils. Sans numba, elles se
    suivent dans ce fil-ci — en Python pur, des fils ne calculent pas plus
    vite qu'un seul. ``should_stop`` n'est consulté que d'ici."""
    if should_stop is not None and should_stop():
        return None
    workers = min(WORKERS, len(tasks)) if dsp.compiled() else 1
    if workers <= 1:
        results = []
        for task in tasks:
            if should_stop is not None and should_stop():
                return None
            results.append(task())
        return results
    pool = ThreadPoolExecutor(max_workers=workers,
                              thread_name_prefix="rendu")
    try:
        futures = [pool.submit(task) for task in tasks]
        pending = set(futures)
        while pending:
            _done, pending = wait(pending, timeout=0.05)
            if should_stop is not None and should_stop():
                return None
        return [future.result() for future in futures]
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def _voice_task(sound: Sound, key: tuple, note: int, count: int,
                gate: float, velocity: float, sd: SDCard | None,
                tempo: float, glide: float, lfo1_phase: int | None = None,
                auto=None):
    """Le calcul d'une voix de :func:`render_parts`, pour :func:`_run_all`.

    Son hasard (phases de départ, gigue du filtre, *random*) lui est propre,
    tiré du son et de la note : il ne dépend plus des voix rendues avant
    elle, qui peuvent donc se calculer en même temps."""
    def task():
        rng = np.random.default_rng((_graine(sound.name), _graine(repr(key))))
        try:
            return _render_voice(sound, note, count, gate, velocity, sd,
                                 tempo, glide, rng, lfo1_phase, auto)
        except Exception as exc:  # noqa: BLE001
            log.exception("note impossible à rendre : %s", exc)
            return np.zeros((2, count))
    return task


def _reversed(sound: Sound) -> Sound:
    """Le son d'une note arpégée « inversée » : ses échantillons lus dans
    l'autre sens (``SampleControls::isCurrentlyReversed``)."""
    out = copy.copy(sound)
    for name in ("osc1", "osc2"):
        osc = getattr(sound, name, None)
        if osc is not None:
            flipped = copy.copy(osc)
            flipped.reversed = 0 if osc.reversed else 1
            setattr(out, name, flipped)
    return out


#: Les réglages automatisés qui se lisent note par note (``Voice``) ; le
#: volume, lui, est celui du son entier, après les effets.
_VOICE_AUTO = ("lpfFrequency", "lpfResonance", "pan")

#: Une partie dont le rendu est repris du cache (:func:`render_parts`).
_CACHED = object()


class _Held:
    """Une partie dont les voix additionnées sont reprises du cache : seuls
    les effets du son se refont (:func:`render_parts`)."""

    __slots__ = ("mixed",)

    def __init__(self, mixed: np.ndarray) -> None:
        self.mixed = mixed


#: Ce que lisent les effets du son entier (:func:`_sound_chain`), et que
#: la voix ne lit jamais (:func:`_render_voice`) : réglages — le
#: ``volume`` d'un preset est son volume post-effets —, destinations de
#: câble, champs du son. Le passe-haut, le passe-bas, la place, la
#: saturation sont dans la voix.
_EFFECT_PARAMS = frozenset({
    "volume", "volumePostReverbSend", "reverbAmount", "delayFeedback",
    "delayRate", "compressorThreshold", "modFXRate", "modFXDepth",
    "modFXOffset", "modFXFeedback", "bitCrush", "sampleRateReduction",
    "compressorShape", "sidechainCompressorShape"})
_EFFECT_DESTINATIONS = frozenset({
    "volumePostFX", "volumePostReverbSend", "reverbAmount", "delayFeedback",
    "delayRate", "modFXRate", "modFXDepth"})
_EFFECT_FIELDS = ("eq", "compressor", "mod_fx_type", "delay_sync_level",
                  "delay_ping_pong", "delay_analog", "comp_attack",
                  "comp_release", "comp_sync_level", "side_chain_send")


def _voice_view(sound: Sound) -> Sound:
    """Le son tel que ses voix le voient : sans ce que seuls ses effets
    lisent. Deux sons qui ne diffèrent que par leurs effets y sont égaux."""
    view = copy.copy(sound)
    view.params = {key: value for key, value in (sound.params or {}).items()
                   if key not in _EFFECT_PARAMS}
    view.patch_cables = [
        cable for cable in sound.patch_cables
        if param_of_destination(cable.destination) not in _EFFECT_DESTINATIONS]
    for name in _EFFECT_FIELDS:
        if hasattr(view, name):
            setattr(view, name, None)
    return view


def _voices_fingerprint(name: str, events, sound, curves, tempo: float,
                        n: int, tail: float) -> str:
    """L'empreinte de ce qui fait les voix d'une partie : ses notes, son
    son vu par ses voices (:func:`_voice_view`), ses courbes de voix, le
    tempo, la longueur, la queue."""
    voice_curves = {key: value for key, value in (curves or {}).items()
                    if key in _VOICE_AUTO}
    return _part_fingerprint("voix#" + name, events, _voice_view(sound),
                             voice_curves, tempo, n, tail, None)


def _part_fingerprint(name: str, events, sound, curves, tempo: float, n: int,
                      tail: float, hits) -> str:
    """L'empreinte de tout ce qui fait le rendu d'une partie : ses notes,
    son son, ses courbes, le tempo, la longueur, la queue, et les coups de
    sidechain quand le son les suit."""
    import hashlib
    import pickle

    notes = [(float(e.start), float(e.length), int(e.note),
              float(e.velocity), bool(getattr(e, "reversed", False)))
             for e in events]
    payload = pickle.dumps((name, notes, sound, curves, round(float(tempo), 6),
                            int(n), round(float(tail), 6),
                            None if hits is None else tuple(hits)),
                           protocol=4)
    return hashlib.sha1(payload).hexdigest()


def _auto_blocks(nodes, start: int, nb: int, step_samples: float
                 ) -> np.ndarray:
    """Une courbe ``[(pas, entier du fichier)]`` lue bloc par bloc, pour
    ``nb`` blocs partant de l'échantillon ``start`` : la valeur du dernier
    nœud passé (celle du premier avant lui)."""
    steps = np.array([float(s) for s, _v in nodes], dtype=np.float64)
    values = np.array([float(v) for _s, v in nodes], dtype=np.float64)
    order = np.argsort(steps, kind="stable")
    steps, values = steps[order], values[order]
    where = (float(start) + np.arange(int(nb)) * dsp.BLOCK) \
        / max(1e-9, float(step_samples))
    index = np.searchsorted(steps, where + 1e-9, side="right") - 1
    return values[np.clip(index, 0, len(values) - 1)]


def _sidechain_hits(parts: dict, sounds: dict, n: int, step_s: float,
                    external=None) -> list[int]:
    """Les coups de sidechain, combinés par bloc : chaque note d'un son qui
    en envoie (``Sound::noteOn`` → ``registerSideChainHit``), ou les coups
    ``(secondes, force)`` donnés de l'extérieur — ceux du morceau entier,
    quand une piste se rend seule."""
    hits = [0] * (-(-n // dsp.BLOCK))

    def hit(sample: int, strength: int) -> None:
        b = sample // dsp.BLOCK
        if 0 <= b < len(hits) and strength:
            hits[b] = dsp.combine_hit_strengths(hits[b], strength)

    if external is not None:
        for seconds, strength in external:
            hit(int(float(seconds) * ENGINE_RATE), int(strength))
        return hits
    for name, events in (parts or {}).items():
        send = int(getattr((sounds or {}).get(name), "side_chain_send", 0)
                   or 0)
        for event in events if send else ():
            hit(int(float(event.start) * step_s * ENGINE_RATE), send)
    return hits


def _reverb_ducking(plans, hits, bpm: float, n: int) -> np.ndarray | None:
    """Le pompage de la réverbération quand un rendu choisit parmi ses
    propres sons joués (:data:`_OWN`) : la loi de :func:`reverb_pump`, sur
    eux seuls ; ``None`` si l'élu n'a pas de câble."""
    return _pump_gain(reverb_pump([sound for _name, sound, placed in plans
                                   if placed]), hits, bpm, n)


def render_parts(parts: dict, sounds: dict, bpm: float = 120.0,
                 sr: int = 44100, sd: SDCard | None = None,
                 tail: float = 0.8, should_stop=None,
                 normalize: bool = True,
                 sidechain_hits=None,
                 automation: dict | None = None,
                 cache: dict | None = None,
                 output: bool = True,
                 song_key=None, split: bool = False, reverb=None,
                 pump=_OWN):
    """Rend des parties d'accompagnement, chacune avec son son.

    ``automation`` : ``{partie: {nom de preset: [(pas, entier du
    fichier)]}}`` — l'automation des clips (:mod:`.automation`), en pas du
    rendu. Coupure, résonance et panoramique se lisent note par note, bloc
    par bloc ; le volume, sur le son entier. Sans elle, rien ne change.

    ``cache`` : un dictionnaire que l'appelant garde d'un rendu à l'autre.
    Chaque partie y laisse son rendu (voix et effets du son, avant la
    réverbération commune), sous l'empreinte de tout ce qui le fait ; une
    partie inchangée le reprend. Seules la réverbération et la sortie se
    recalculent : le résultat est celui d'un rendu complet, à
    l'échantillon près.

    :param parts: ``{nom: [NoteEvent]}`` (cf. :mod:`delugeapp.core.accomp`),
        positions en pas de double-croche.
    :param sounds: ``{nom: Sound}`` ; une partie sans son est ignorée.
    :param tail: secondes laissées, au moins, à l'extinction de chaque
        note ; un son au release plus long garde le sien
        (:func:`tail_seconds`).
    :param should_stop: consulté pendant le calcul ; vrai, le rendu s'arrête
        et rend ``None``. Avec les vraies durées de release, un rendu peut
        dépasser deux secondes : à la fermeture, le fil doit pouvoir
        s'arrêter au lieu d'être tué en plein calcul.

    Comme sur la machine : un son **mono** ou **legato** coupe sa note
    précédente ; un son qui a un glissé part de la note précédente ; le
    tempo cale LFO et delay synchronisés ; les effets traitent chaque son
    entier, et **une seule réverbération** reçoit les envois de tous, comme
    celle du morceau.

    Une même note de même durée n'est rendue qu'une fois : une basse qui
    martèle la fondamentale coûte une note, pas trente-deux. Les voix
    distinctes se calculent en parallèle (:func:`_run_all`), puis les effets
    de chaque son ; le mélange se fait toujours dans le même ordre, si bien
    qu'un rendu redonne le même son à l'échantillon près.
    ``normalize=False`` laisse la crête telle quelle (:func:`mix` ramène
    le mélange avec la batterie). ``output=False`` rend le mélange avant
    la sortie (échelle entière, sans compresseur maître ni sa saturation) :
    des clips qu'on additionne passent ensuite ensemble par
    :func:`.dsp.output_stage`, comme sur la machine.

    ``reverb`` : la réverbération du morceau (:class:`.dsp.ReverbSettings`,
    :func:`.songmaster.reverb_settings`) ; sans elle, celle d'un morceau
    neuf. ``pump`` : sa pompe, choisie sur le morceau entier
    (:func:`reverb_pump`) — ``None`` : elle ne pompe pas ; par défaut, le
    rendu la choisit parmi ses propres sons.

    ``split=True`` rend ``(sec (2, n), envoi (n,), images)`` — le son sec
    et la somme des envois vers la réverbération, à l'échelle entière et à
    la fréquence du moteur, avant toute réverbération : ce que l'étage d'un
    kit reçoit de ses rangées (:func:`kit_stage`) ; ``images`` est la
    longueur du rendu à la fréquence demandée.

    **Le sidechain** : chaque note d'un son qui en envoie
    (``sideChainSend``) est un coup ; les sons câblés depuis la source
    *sidechain* baissent leur volume d'après l'envoi, et la réverbération
    suit le plus réverbéré d'entre eux. ``sidechain_hits`` — ``[(secondes,
    force)]`` — remplace les coups des parties : ceux du morceau entier,
    quand une piste se rend seule (:mod:`.daw`).

    **L'arpégiateur** d'un son transforme d'abord ses notes tenues
    (:mod:`.arpeggio`) ; ``song_key``, ``(tonique, notes de la gamme)`` du
    morceau, fait ses accords. Une note arpégée « inversée » lit ses
    échantillons à rebours.
    """
    from . import arpeggio
    from .accomp import total_steps

    tempo = float(bpm) if bpm and bpm > 0 else 120.0
    parts = arpeggio.apply(parts, sounds, bpm=tempo, key=song_key)
    step_s = 60.0 / tempo / 4.0
    tails = {name: max(float(tail), tail_seconds(sound))
             for name, sound in (sounds or {}).items() if sound is not None}
    length_s = total_steps(parts) * step_s + max(tails.values(),
                                                  default=float(tail))
    frames = max(1, int(length_s * sr))
    rate = ENGINE_RATE
    n = max(1, int(length_s * rate))
    fade = max(1, int(0.008 * rate))

    # -- le plan : chaque note posée, et la voix distincte qu'elle joue -- #
    plans = []
    jobs: dict[tuple, int] = {}       # voix → nombre d'échantillons
    tasks = []
    step_samples = step_s * rate
    hits = _sidechain_hits(parts, sounds, n, step_s, sidechain_hits)
    fingerprints: dict[str, str] = {}
    voice_prints: dict[str, str] = {}
    for name, events in (parts or {}).items():
        sound = (sounds or {}).get(name)
        if sound is None:
            continue
        if cache is not None:
            fingerprints[name] = _part_fingerprint(
                name, events, sound, (automation or {}).get(name), tempo, n,
                tails.get(name, float(tail)),
                hits if _sidechain_cable(sound) else None)
            known = cache.get(name)
            if known is not None and known[0] == fingerprints[name] \
                    and known[2]:
                # Rien n'a changé dans cette partie : son rendu sert encore.
                plans.append((name, sound, _CACHED))
                continue
            voice_prints[name] = _voices_fingerprint(
                name, events, sound, (automation or {}).get(name), tempo, n,
                tails.get(name, float(tail)))
            held = cache.get("voix#" + name)
            if held is not None and held[0] == voice_prints[name] \
                    and held[2]:
                # Seuls ses effets ont changé : ses voix servent encore.
                plans.append((name, sound, _Held(held[1])))
                continue
        curves = {k: v for k, v in ((automation or {}).get(name) or {})
                  .items() if k in _VOICE_AUTO and v}
        mono = sound.polyphonic in ("mono", "legato")
        glides = (sound.polyphonic != "legato"
                  and _display(sound, "portamento", 0.0) > 0)
        ordered = sorted(events, key=lambda e: float(e.start))
        placed = []
        previous = None
        for index, event in enumerate(ordered):
            held = max(0.02, float(event.length) * step_s)
            seconds = held + tails.get(name, float(tail))
            start = int(float(event.start) * step_s * rate)
            if mono and index + 1 < len(ordered):
                # La note suivante vole la voix : la rendre au-delà ne sert
                # à rien.
                following = float(ordered[index + 1].start) * step_s
                seconds = min(seconds, max(held, following
                                           - float(event.start) * step_s)
                              + 0.02)
            glide = 0.0
            if glides and previous is not None:
                glide = float(int(previous.note) - int(event.note))
            # Le LFO 1 court d'une note à l'autre : deux notes égales à
            # deux phases du LFO ne sonnent pas pareil.
            phase1 = _lfo1_phase(sound, start, tempo)
            key = (int(event.note), round(held, 3), round(seconds, 2),
                   int(event.velocity) // 5, glide, phase1)
            voice_sound = sound
            if getattr(event, "reversed", False):
                key = key + ("rebours",)
                voice_sound = _reversed(sound)
            if curves:
                # Une note automatisée ne sonne comme aucune autre : sa
                # courbe dépend de l'instant où elle part.
                key = key + (start,)
            voice_key = (name, key)
            count = jobs.get(voice_key)
            if count is None:
                count = jobs[voice_key] = max(1, int(round(seconds * rate)))
                auto = None
                if curves:
                    blocks = -(-count // dsp.BLOCK)
                    auto = {k: _auto_blocks(v, start, blocks, step_samples)
                            for k, v in curves.items()}
                tasks.append(_voice_task(
                    voice_sound, key, int(event.note), count,
                    min(1.0, held / seconds),
                    # ``NoteEvent.velocity`` est un pourcentage : 100 % joue
                    # la vélocité 127.
                    max(1.0, min(100.0, float(event.velocity))) / 100.0,
                    sd, tempo, glide, phase1, auto))
            previous = event
            if start >= n:
                continue
            length = count
            if mono and index + 1 < len(ordered):
                # La note suivante vole la voix : relâchement rapide.
                following = int(float(ordered[index + 1].start) * step_s
                                * rate)
                length = max(1, min(length, following - start + fade))
            placed.append((voice_key, start, min(n, start + length)))
        plans.append((name, sound, placed))

    # -- les voix, les plus longues d'abord : elles finissent ensemble -- #
    keys = list(jobs)
    order = sorted(range(len(keys)), key=lambda i: -jobs[keys[i]])
    rendered = _run_all([tasks[i] for i in order], should_stop)
    if rendered is None:
        return None
    voices = {keys[i]: voice for i, voice in zip(order, rendered)}

    # -- chaque son entier dans ses effets ------------------------------ #
    def chain(name, sound, placed):
        """Rend ``(effets, voix additionnées)`` — les voix ``None`` quand
        elles viennent du cache."""
        def task():
            if placed is _CACHED:
                return cache[name][1], None
            if isinstance(placed, _Held):
                mixed, built = placed.mixed, None
            else:
                mixed = np.zeros((2, n))
                for voice_key, start, end in placed:
                    voice = voices[voice_key]
                    chunk = voice[:, :end - start].copy()
                    if end - start < voice.shape[1] and chunk.shape[1] > fade:
                        chunk[:, -fade:] *= np.linspace(1.0, 0.0,
                                                        fade)[None, :]
                    mixed[:, start:end] += chunk
                built = mixed
            volume = ((automation or {}).get(name) or {}).get("volume")
            if volume:
                volume = _auto_blocks(volume, 0, -(-n // dsp.BLOCK),
                                      step_samples)
            try:
                return _sound_chain(sound, mixed, tempo, False,
                                    _sidechain_source(sound, hits, tempo),
                                    volume=volume if volume is not None
                                    and len(volume) else None), built
            except Exception as exc:  # noqa: BLE001
                log.exception("effets impossibles pour %s : %s", name, exc)
                return None, None
        return task

    done = _run_all([chain(*plan) for plan in plans], should_stop)
    if done is None:
        return None
    chained = [pair[0] for pair in done]
    if cache is not None:
        for (name, _sound, placed), (result, built) in zip(plans, done):
            if placed is not _CACHED and result is not None \
                    and name in fingerprints:
                cache[name] = (fingerprints[name], result, bool(placed))
            if built is not None and name in voice_prints:
                # Les voix, gardées pour qu'un réglage d'effets ne les
                # refasse pas : en lecture seule, elles sont partagées.
                built.flags.writeable = False
                cache["voix#" + name] = (voice_prints[name], built,
                                         bool(placed))
    dry_total = np.zeros((2, n))
    send_total = np.zeros(n)
    for result in chained:
        if result is not None:
            dry_total += result[0]
            send_total += result[1]
    if split:
        # Les rangées d'un kit : leur son sec et leurs envois, avant toute
        # réverbération et à la fréquence du moteur — l'étage du kit
        # (:func:`kit_stage`) vient après, et c'est lui qui réverbère.
        return dry_total, send_total, frames
    reverberation = dsp.reverb(send_total, reverb if reverb is not None
                               else PREVIEW_REVERB)
    ducking = _reverb_ducking(plans, hits, tempo, n) if pump is _OWN \
        else _pump_gain(pump, hits, tempo, n)
    if ducking is not None:
        reverberation = reverberation * ducking[None, :]
    mixed = dry_total + reverberation
    if not output:
        return _resampled(mixed.T, frames)
    out = _resampled(dsp.output_stage(mixed).T, frames).astype(np.float32)
    peak = float(np.max(np.abs(out))) if out.size else 0.0
    if normalize and peak > 0.98:
        out *= 0.98 / peak
    return out


# --------------------------------------------------------------------------- #
# L'étage d'un kit
# --------------------------------------------------------------------------- #

#: Le volume de l'étage d'un kit dont le fichier ne dit rien : 0, soit
#: −6 dB (``GlobalEffectable::initParams``) — et non celui d'un kit neuf de
#: l'application.
KIT_STAGE_VOLUME = 0


def kit_stage(kit, dry: np.ndarray, send: np.ndarray, bpm: float,
              hits=None, reverb=None,
              limit_feedback: bool = False, pump=_OWN) -> np.ndarray:
    """L'étage d'un kit (``GlobalEffectableForClip::renderOutput``, firmware
    1.3.0) : ce que le kit entier fait au son de ses rangées.

    :param dry: ``(2, n)`` — les rangées additionnées, à l'échelle entière
        (:func:`render_parts` avec ``split=True``).
    :param send: ``(n,)`` — la somme de leurs envois vers la réverbération.
    :param hits: les coups de sidechain du passage, ``[(secondes, force)]``.
    :param reverb: la réverbération du morceau (:class:`.dsp.ReverbSettings`).
    :param pump: la pompe de la réverbération du morceau
        (:func:`reverb_pump`) ; ``None`` : elle ne pompe pas ; par défaut,
        celle que le kit élit parmi son étage et ses rangées.
    :param limit_feedback: la rétroaction de l'écho bornée, hors lecture
        d'un clip.

    Rend ``(2, n)`` à l'échelle entière : l'étage, et la réverbération.

    Dans l'ordre de la machine : la saturation, les filtres, la réduction,
    le mod FX, l'égaliseur, l'écho ; puis l'envoi vers la réverbération,
    pris **avant** le volume, la pompe et la place ; puis le compresseur.
    Les envois des rangées, eux, vont droit à la réverbération, au seul
    facteur du volume du kit : ni ses filtres ni sa place ne les touchent.

    Laissés de côté, faute de servir sur une carte connue : la hauteur de
    l'étage (``pitchAdjust``), le stutter, le grain, le calage en triolets
    (``syncType``), l'automation de l'étage ; les filtres, la réduction et
    le mod FX tournent ici jusqu'au bout, alors que la machine les arrête
    après la dernière rangée (la queue de l'écho y sort non filtrée). La
    pompe glisse dans le bloc comme celle d'un son (:func:`_ramp`) ; le
    pompage de la réverbération est celui de **ce** kit, alors que la
    machine le règle sur le morceau entier.
    """
    params = getattr(kit, "params", None) or {}

    def raw(key: str, default: int) -> int:
        try:
            return int(params.get(key, default))
        except (TypeError, ValueError):
            return int(default)

    def unit(key: str, default: int) -> float:
        return float(laws.raw_unit(raw(key, default)))

    # Les lois d'un réglage de kit (``UnpatchedParamSet``, ``v >> 2``) : le
    # volume au carré, le linéaire, et l'exponentielle sur ± 8 octaves —
    # pas les étendues d'un son.
    def vol(neutral: float, x: float) -> float:
        return min(neutral * (1.0 + x) ** 2, dsp.Q31 - 1.0)

    def lin(neutral: float, x: float) -> float:
        return min(neutral * (1.0 + x), dsp.Q31 - 1.0)

    def exp(neutral: float, x: float) -> float:
        return float(dsp.get_exp(neutral, 8.0 * x))

    out = np.array(dry, dtype=np.float64)
    n = out.shape[1]
    nb = -(-n // dsp.BLOCK)
    tempo = float(bpm) if bpm and bpm > 0 else 120.0

    # -- les volumes de départ ------------------------------------------- #
    vol_adj = NEUTRAL["volumePostFX"] * _volume_factor(
        raw("volume", KIT_STAGE_VOLUME)) / 2.0
    post_fx = vol_adj * 1.25
    row_factor = vol_adj / float(1 << 27)

    # -- la configuration des filtres corrige le volume ------------------ #
    lpf_mode = _LPF_MODES.get(str(getattr(kit, "lpf_mode", "") or "24dB")
                              .lower(), "24dB")
    hpf_mode = _HPF_MODES.get(str(getattr(kit, "hpf_mode", "")
                                  or "HPLadder").lower(), "HPLadder")
    route = {"l2h": "L2H", "para": "PARA"}.get(
        str(getattr(kit, "filter_route", "") or "").lower(), "H2L")
    do_lpf = (lpf_mode == "24dBDrive"
              or raw("lpfFrequency", 0x7FFFFFFF) < 0x7FFFFFD2
              or raw("lpfMorph", INT32_MIN) > INT32_MIN)
    do_hpf = (raw("hpfFrequency", INT32_MIN) > INT32_MIN
              or raw("hpfMorph", INT32_MIN) > INT32_MIN)

    def full(value: float) -> np.ndarray:
        return np.full(nb, float(value))

    lpf = hpf = None
    if do_lpf:
        lpf = (dsp.svf_config if lpf_mode in _SVF else dsp.lpf_config)(
            lpf_mode,
            full(exp(NEUTRAL["lpfFrequency"], unit("lpfFrequency",
                                                    0x7FFFFFFF))),
            full(lin(NEUTRAL["lpfResonance"], unit("lpfResonance",
                                                    INT32_MIN))),
            full(lin(NEUTRAL["lpfMorph"], unit("lpfMorph", INT32_MIN))))
        post_fx *= float(np.atleast_1d(lpf.gain)[0])
    # ``FilterSet::setConfig`` : toujours, filtres ouverts ou non.
    post_fx = math.floor(post_fx * 1720000000.0 / dsp.Q32) * 2.0
    if do_hpf:
        hfreq = full(exp(NEUTRAL["hpfFrequency"], unit("hpfFrequency",
                                                        INT32_MIN)))
        hres = lin(NEUTRAL["hpfResonance"], unit("hpfResonance", INT32_MIN))
        if hpf_mode in _SVF:
            hpf = dsp.svf_config(
                hpf_mode, hfreq,
                full(math.floor(hres / float(1 << 21)) * float(1 << 21)),
                full(float((1 << 29) - 1)
                     - lin(NEUTRAL["hpfMorph"], unit("hpfMorph", INT32_MIN))))
        else:
            hpf = dsp.hpf_config(hfreq, full(hres))
            post_fx *= float(np.atleast_1d(hpf.gain)[0])

    # -- la saturation : celle d'un kit, pas celle d'un son -------------- #
    clipping = int(getattr(kit, "clipping_amount", 0) or 0)
    if clipping > 0:
        for channel in (0, 1):
            shaped, _last = dsp.tanh_antialiased(out[channel], 3 + clipping)
            out[channel] = shaped * float(1 << (clipping - 3)) \
                if clipping >= 3 else shaped

    # -- les filtres, un canal après l'autre ------------------------------ #
    if lpf is not None or hpf is not None:
        rng = np.random.default_rng(_graine("etage " + str(getattr(
            kit, "name", ""))))
        for channel in (0, 1):
            jitter = dsp.ladder_jitter(n, rng)[0] if lpf is not None \
                else np.ones(n)
            out[channel] = _filtered(out[channel], route, lpf, hpf, jitter)

    # -- la réduction, le mod FX, l'égaliseur, l'écho --------------------- #
    out, post_fx = dsp.bitcrush_srr(
        out, float(raw("bitCrush", INT32_MIN)),
        float(raw("sampleRateReduction", INT32_MIN)), post_fx)
    kind = getattr(kit, "mod_fx_type", "none")
    # Le mod FX d'un kit ne tourne que si le réglage que la machine montre
    # (``modFXCurrentParam``) n'est pas au minimum.
    watched = {"depth": "modFXDepth", "feedback": "modFXFeedback"}.get(
        str(getattr(kit, "mod_fx_current_param", "feedback") or "feedback"),
        "modFXOffset")
    if raw(watched, INT32_MIN if watched == "modFXFeedback" else 0) \
            == INT32_MIN:
        kind = "none"
    out, post_fx = dsp.mod_fx(
        out, kind, exp(NEUTRAL["modFXRate"], unit("modFXRate", -536870912)),
        vol(NEUTRAL["modFXDepth"], unit("modFXDepth", 0)),
        float(raw("modFXOffset", 0)), float(raw("modFXFeedback", INT32_MIN)),
        post_fx)
    out = dsp.equalizer(out, float(raw("bass", 0)), float(raw("treble", 0)),
                        float(raw("bassFrequency", 0)),
                        float(raw("trebleFrequency", 0)))
    feedback = lin(NEUTRAL["delayFeedback"], unit("delayFeedback", INT32_MIN))
    if limit_feedback:
        feedback = min(feedback, float((1 << 30) - (1 << 26)))
    if feedback >= 256:
        delay_rate = exp(NEUTRAL["delayRate"], unit("delayRate", 0))
        level = int(getattr(kit, "delay_sync_level", 7) or 0)
        if level > 0:
            hz = synced_hz(level, tempo)
            seconds = 1.0 / hz if hz > 0 else 0.25
            length = min(max(seconds * ENGINE_RATE * float(1 << 24)
                             / max(delay_rate, 1.0), 1.0), 88200.0)
        else:
            length = float(dsp.delay_samples(delay_rate))
        out = dsp.delay(out, length, feedback,
                        bool(getattr(kit, "delay_ping_pong", 1)),
                        bool(getattr(kit, "delay_analog", 0)))

    # -- l'envoi de l'étage : avant le volume, la pompe et la place ------- #
    send_amount = vol(SONG_REVERB_ADJUST, unit("reverbAmount", INT32_MIN))
    stage_send = (out[0] + out[1]) \
        * (post_fx * send_amount / float(1 << 27)) * 2.0 / dsp.Q32 \
        if send_amount > 0 else np.zeros(n)

    # -- la pompe : le volume de sidechain de l'étage ---------------------- #
    post_reverb = float(1 << 27)
    side = None
    depth = raw("sidechainCompressorVolume", INT32_MIN)
    blocks = _sidechain_hits({}, {}, n, 0.0, external=hits) if hits else None
    if blocks and any(blocks):
        attack = int(getattr(kit, "comp_attack", 327244))
        level = int(getattr(kit, "comp_sync_level", 6) or 0)
        side = dsp.sidechain_blocks(
            blocks, dsp.sidechain_rate(attack, level, tempo),
            dsp.sidechain_rate(int(getattr(kit, "comp_release", 936)),
                               level, tempo),
            raw("sidechainCompressorShape", SIDECHAIN_SHAPE),
            instant=attack == dsp.SIDECHAIN_INSTANT_ATTACK)
    # Au minimum du réglage, la force est nulle : la pompe est éteinte.
    force = float((depth >> 2) + (1 << 29))
    if force and side is not None:
        p = np.floor(np.asarray(side, dtype=np.float64) * force / dsp.Q32) \
            + float(1 << 29)
        per_block = np.floor(p / 32768.0) * np.floor(p / 65536.0)
        post_reverb = _ramp(per_block, n, float(1 << 27))

    # -- le volume, puis la place, en fin de chaîne ------------------------ #
    gain = post_reverb * post_fx / float(1 << 54)
    left, right = dsp.pan_amplitudes(
        laws.raw_unit(raw("pan", 0)) * float(1 << 30))
    wet = np.array([out[0] * gain * float(left), out[1] * gain * float(right)])

    # -- le compresseur de l'étage ----------------------------------------- #
    threshold = raw("compressorThreshold", 0)
    if threshold > 0:
        wet = dsp.instrument_compressor(wet, threshold, post_fx,
                                        getattr(kit, "compressor", None))

    # -- la réverbération : les envois des rangées et celui de l'étage ----- #
    total = np.asarray(send, dtype=np.float64) * row_factor + stage_send
    reverberation = dsp.reverb(total, reverb if reverb is not None
                               else PREVIEW_REVERB)
    # ``updateReverbParams`` : la réverbération suit la pompe de l'élu — du
    # morceau entier quand on la donne, sinon du kit, son étage ou une de
    # ses rangées.
    if pump is _OWN:
        pump = reverb_pump([kit] + [row.sound for row in kit.rows
                                    if getattr(row, "sound", None)
                                    is not None])
    duck = _pump_gain(pump, blocks or [], tempo, n)
    if duck is not None:
        reverberation = reverberation * duck[None, :]
    return wet + reverberation


def render_kit(kit: Kit, pattern=None, bpm: float = 128, sr: int = 44100,
               sd: SDCard | None = None) -> np.ndarray:
    """Rend un kit, soit rangée par rangée, soit en jouant un motif.

    Sans motif, chaque rangée est déclenchée à la suite, ce qui permet de
    vérifier un kit entier d'une écoute.
    """
    rows = list(kit.rows or [])
    if not rows:
        return np.zeros((int(0.5 * sr), 2), dtype=np.float32)

    if pattern is None:
        step = 0.35
        total = int((step * len(rows) + 1.2) * sr)
        out = np.zeros((total, 2), dtype=np.float32)
        for index, row in enumerate(rows):
            voice = _render_float(row.sound, 60, step + 1.0, sr, 0.5, 0.9,
                                  sd, PREVIEW_BPM)
            start = int(index * step * sr)
            end = min(total, start + voice.shape[0])
            out[start:end] += voice[:end - start]
    else:
        tempo = max(20.0, float(bpm))
        seconds_per_step = (60.0 / tempo) / 4.0     # pas de double-croche
        total = int((pattern.steps * seconds_per_step + 1.5) * sr)
        out = np.zeros((total, 2), dtype=np.float32)
        # Les rangées du kit sont associées aux pistes du motif par leur nom.
        by_name = {row.name.upper(): row for row in rows}
        cache: dict[tuple[str, int], np.ndarray] = {}
        for track, steps in pattern.tracks.items():
            row = by_name.get(track.upper())
            if row is None:
                continue
            for step_item in steps:
                key = (track.upper(), int(step_item.velocity // 16))
                voice = cache.get(key)
                if voice is None:
                    # La vélocité d'un pas est un pourcentage (1 à 100) :
                    # la diviser par 127 faisait sonner un coup plein à 79 %.
                    voice = _render_float(
                        row.sound, 60, 1.2, sr, 0.5,
                        max(0.2, min(1.0, step_item.velocity / 100.0)), sd,
                        tempo)
                    cache[key] = voice
                start = int(float(step_item.pos) * seconds_per_step * sr)
                end = min(total, start + voice.shape[0])
                if end > start:
                    out[start:end] += voice[:end - start]

    # Les rangées passent par l'étage du kit, à son volume.
    out *= kit_gain(kit)
    peak = float(np.max(np.abs(out)))
    if peak > 0.99:
        out *= 0.99 / peak
    return out


# --------------------------------------------------------------------------- #
# Batterie synthétisée
# --------------------------------------------------------------------------- #
#
# Pour écouter un rythme sans carte, ou une piste à laquelle la carte n'a pas
# d'échantillon à offrir : une boîte à rythmes analogique minimale, calculée.
# Chaque voix suit la recette classique des TR : sinus à hauteur tombante
# pour les fûts, bruit filtré pour les cymbales, partiels inharmoniques pour
# le métal. Le but reste de juger un rythme, pas d'imiter une machine.

#: Rôles que la batterie synthétisée sait jouer ; les autres prennent le rim.
SYNTH_DRUM_ROLES = (
    "Kick", "Snare", "Clap", "Rim", "HatC", "HatO", "Crash", "Ride", "China",
    "TomL", "TomM", "TomH", "ConL", "ConM", "ConH", "Cowbell", "Block",
    "Claves", "Shaker", "Tambourine", "Guiro", "Timpany",
)


def _drum_noise(n: int, role: str) -> np.ndarray:
    rng = np.random.default_rng(_graine("batterie " + role))
    return rng.standard_normal(n).astype(np.float32)


def _band(noise: np.ndarray, sr: int, low: float, high: float) -> np.ndarray:
    """Bruit limité à une bande de fréquences, crête ramenée à 1.

    Un masque doux dans le domaine fréquentiel : sur des sons de quelques
    dixièmes de seconde, c'est le filtre le plus simple qui reste juste.
    """
    spectrum = np.fft.rfft(noise)
    freqs = np.fft.rfftfreq(noise.shape[0], 1.0 / sr)
    mask = (1.0 / (1.0 + (low / np.maximum(freqs, 1.0)) ** 4)
            / (1.0 + (freqs / high) ** 4))
    out = np.fft.irfft(spectrum * mask, n=noise.shape[0])
    peak = float(np.max(np.abs(out))) or 1.0
    return (out / peak).astype(np.float32)


@lru_cache(maxsize=256)
def _synth_drum_mono(role: str, sr: int, level: int) -> np.ndarray:
    velocity = level / 20.0
    lengths = {"Kick": 0.5, "Snare": 0.3, "Clap": 0.35, "Rim": 0.08,
               "HatC": 0.09, "HatO": 0.45, "Crash": 1.6, "Ride": 1.2,
               "China": 1.4, "Shaker": 0.14, "Tambourine": 0.25,
               "Guiro": 0.3, "Cowbell": 0.3, "Block": 0.1, "Claves": 0.1,
               "Timpany": 0.9}
    seconds = lengths.get(role, 0.45)
    n = max(1, int(seconds * sr))
    t = np.arange(n, dtype=np.float32) / float(sr)

    def sweep(start_hz: float, end_hz: float, speed: float) -> np.ndarray:
        freq = end_hz + (start_hz - end_hz) * np.exp(-t * speed)
        return np.sin(2 * np.pi * np.cumsum(freq) / sr).astype(np.float32)

    def partials(freqs, decay: float) -> np.ndarray:
        tone = sum(np.sign(np.sin(2 * np.pi * f * t)) for f in freqs)
        return (tone / len(freqs) * np.exp(-t * decay)).astype(np.float32)

    noise = _drum_noise(n, role)

    def bright(low: float, high: float) -> np.ndarray:
        return _band(noise, sr, low, high)

    if role == "Kick":
        voice = sweep(160.0, 46.0, 28.0) * np.exp(-t * 6.5)
        # L'attaque : un clic bref, qui fait entendre la frappe.
        voice += 0.12 * bright(1500.0, 6000.0) * np.exp(-t * 300.0)
    elif role == "Snare":
        voice = (0.6 * bright(1200.0, 7000.0) * np.exp(-t * 16.0)
                 + 0.55 * sweep(220.0, 180.0, 40.0) * np.exp(-t * 24.0))
    elif role == "Clap":
        env = np.zeros(n, dtype=np.float32)
        for offset in (0.0, 0.011, 0.022):
            start = int(offset * sr)
            env[start:] += np.exp(-(t[: n - start]) * 70.0)
        env += 0.6 * np.exp(-np.maximum(t - 0.03, 0) * 12.0) * (t > 0.03)
        voice = bright(900.0, 3500.0) * env * 0.6
    elif role in ("HatC", "HatO", "Shaker"):
        decay = {"HatC": 55.0, "HatO": 8.0, "Shaker": 28.0}[role]
        attack = 1.0 - np.exp(-t * (400.0 if role != "Shaker" else 90.0))
        band = (7000.0, 14000.0) if role != "Shaker" else (4000.0, 11000.0)
        voice = bright(*band) * np.exp(-t * decay) * attack * 0.7
    elif role in ("Crash", "China", "Ride"):
        metal = partials((3150.0, 4540.0, 5950.0, 7340.0) if role != "Ride"
                         else (2900.0, 3720.0, 5110.0), 3.0)
        wash = bright(4000.0, 13000.0) * np.exp(-t * (2.5 if role != "Ride"
                                                       else 4.0))
        voice = 0.35 * metal + 0.55 * wash
    elif role == "Tambourine":
        voice = (0.5 * bright(5000.0, 12000.0) * np.exp(-t * 14.0)
                 + 0.3 * partials((6200.0, 7700.0), 18.0))
    elif role == "Guiro":
        scrape = (np.sin(2 * np.pi * 45.0 * t) > 0).astype(np.float32)
        voice = bright(2000.0, 6000.0) * scrape * np.exp(-t * 8.0) * 0.5
    elif role == "Cowbell":
        voice = partials((540.0, 800.0), 11.0) * 0.6
    elif role in ("Block", "Claves"):
        freq = 1000.0 if role == "Block" else 2500.0
        voice = np.sin(2 * np.pi * freq * t) * np.exp(-t * 55.0)
    elif role in ("TomL", "TomM", "TomH", "ConL", "ConM", "ConH",
                  "Timpany"):
        base = {"TomL": 95.0, "TomM": 135.0, "TomH": 185.0, "ConL": 210.0,
                "ConM": 290.0, "ConH": 370.0, "Timpany": 75.0}[role]
        decay = 7.0 if role.startswith("Tom") or role == "Timpany" else 15.0
        voice = sweep(base * 1.35, base, 18.0) * np.exp(-t * decay)
    else:                                                   # Rim
        voice = (np.sin(2 * np.pi * 1700.0 * t) * 0.6
                 + np.sin(2 * np.pi * 620.0 * t) * 0.5) * np.exp(-t * 110.0)
    voice = np.asarray(voice, dtype=np.float32)
    peak = float(np.max(np.abs(voice))) or 1.0
    voice = voice * (0.9 / peak) * (0.35 + 0.65 * velocity)
    fade = min(n, max(1, int(0.004 * sr)))
    voice[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    voice.flags.writeable = False
    return voice


def synth_drum(role: str, sr: int = 44100, velocity: float = 1.0
               ) -> np.ndarray:
    """Un coup de batterie synthétisé, en stéréo, prêt à mixer."""
    name = role if role in SYNTH_DRUM_ROLES else "Rim"
    level = int(round(max(0.0, min(1.0, float(velocity))) * 20))
    mono = _synth_drum_mono(name, int(sr), level)
    return np.repeat(mono[:, None], 2, axis=1)


def render_pattern(pattern, bpm: float = 120.0, sr: int = 44100,
                   kit: Kit | None = None, sd: SDCard | None = None,
                   bars: int | None = None, tail: float = 0.8,
                   normalize: bool = True) -> np.ndarray:
    """Rend un motif rythmique, bouclé sur ``bars`` mesures.

    Chaque piste est jouée par la rangée du kit qui porte son nom — un
    échantillon de la carte, au niveau de la machine, étage du kit compris —
    ou, à défaut, par la batterie synthétisée : une piste euclidienne ou un
    rôle sans échantillon sonne quand même. ``normalize=False`` laisse la
    crête telle quelle, pour un mélange ramené une seule fois (:func:`mix`).
    """
    steps_total = int(pattern.steps)
    loops = 1
    if bars:
        loops = max(1, int(np.ceil(bars * 16 / max(1, steps_total))))
        steps_total = int(bars * 16)
    tempo = max(20.0, float(bpm))
    step_s = 60.0 / tempo / 4.0
    n = max(1, int((steps_total * step_s + tail) * sr))
    out = np.zeros((n, 2), dtype=np.float32)
    rows = {row.name.upper(): row for row in (kit.rows if kit else [])}
    cache: dict[tuple[str, int], np.ndarray] = {}
    for track, steps in pattern.tracks.items():
        row = rows.get(track.upper())
        for step in steps:
            level = int(max(1, min(100, step.velocity)) // 5)
            key = (track, level)
            voice = cache.get(key)
            if voice is None:
                if row is not None:
                    voice = _render_float(row.sound, 60, 1.2, sr, 0.5,
                                          max(0.2, level / 20.0), sd,
                                          tempo) * kit_gain(kit)
                else:
                    voice = synth_drum(track, sr, level / 20.0)
                cache[key] = voice
            for loop in range(loops):
                position = float(step.pos) + loop * pattern.steps
                if position >= steps_total:
                    break
                start = int(position * step_s * sr)
                end = min(n, start + voice.shape[0])
                if end > start:
                    out[start:end] += voice[:end - start]
    peak = float(np.max(np.abs(out))) if out.size else 0.0
    if normalize and peak > 0.98:
        out *= 0.98 / peak
    return out


def mix(*tracks: np.ndarray, levels: tuple[float, ...] | None = None
        ) -> np.ndarray:
    """Additionne des rendus stéréo de longueurs différentes, sans saturer."""
    tracks = tuple(t for t in tracks if t is not None and t.size)
    if not tracks:
        return np.zeros((1, 2), dtype=np.float32)
    n = max(t.shape[0] for t in tracks)
    out = np.zeros((n, 2), dtype=np.float32)
    for index, track in enumerate(tracks):
        gain = levels[index] if levels and index < len(levels) else 1.0
        out[: track.shape[0]] += track * gain
    peak = float(np.max(np.abs(out)))
    if peak > 0.98:
        out *= 0.98 / peak
    return out


def loop_fold(audio: np.ndarray, seconds: float,
              sr: int = 44100) -> np.ndarray:
    """Un rendu prêt à tourner en boucle, de ``seconds`` secondes exactement.

    Un rendu finit par sa queue — réverbération, relâchements — après la
    dernière mesure : rejoué tel quel, il perdrait la mesure à chaque tour.
    Il est donc coupé à sa durée musicale, et sa queue **repliée sur le
    début**, là où elle sonnera au tour suivant. Un rendu plus court est
    complété de silence.
    """
    frames = int(round(float(seconds) * int(sr)))
    if audio is None or frames <= 0:
        return audio
    data = np.asarray(audio, dtype=np.float32)
    if data.ndim == 1:
        data = data[:, None]
    out = np.zeros((frames, data.shape[1]), dtype=np.float32)
    for start in range(0, data.shape[0], frames):
        piece = data[start:start + frames]
        out[:piece.shape[0]] += piece
    peak = float(np.max(np.abs(out))) if out.size else 0.0
    if peak > 0.98:
        out *= 0.98 / peak
    return out


def spectrum(data: np.ndarray, sr: int,
             n: int = 4096) -> tuple[np.ndarray, np.ndarray]:
    """``(fréquences, amplitudes en dB)`` du signal, pour l'affichage.

    Moyenne des spectres de plusieurs fenêtres, ce qui donne une courbe
    lisible plutôt que l'instantané bruité d'une seule transformée.
    """
    arr = np.asarray(data, dtype=np.float32)
    if arr.ndim > 1:
        arr = arr.mean(axis=1)
    size = max(64, int(n))
    if arr.size < size:
        padded = np.zeros(size, dtype=np.float32)
        padded[:arr.size] = arr
        arr = padded

    window = np.hanning(size).astype(np.float32)
    hop = size // 2
    frames = []
    for start in range(0, arr.size - size + 1, hop):
        frames.append(np.abs(np.fft.rfft(arr[start:start + size] * window)))
        if len(frames) >= 64:
            break
    if not frames:
        frames = [np.abs(np.fft.rfft(arr[:size] * window))]

    magnitude = np.mean(np.asarray(frames), axis=0)
    freqs = np.fft.rfftfreq(size, 1.0 / max(1, int(sr)))
    reference = float(np.max(magnitude)) or 1.0
    db = 20.0 * np.log10(np.maximum(magnitude / reference, 1e-6))
    return freqs.astype(np.float32), db.astype(np.float32)
