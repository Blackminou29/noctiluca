# -*- coding: utf-8 -*-
"""Les traitements du mixage : égaliseur, compresseur, retours, sortie.

Ce ne sont pas ceux du Deluge (:mod:`.dsp` les porte, et ils sont déjà dans
les pistes) : ce sont ceux de la console du studio, sur l'ordinateur — de
quoi équilibrer des pistes déjà calculées et finir un morceau.

Chacun est **un bloc, un état** : on lui donne un bloc de son et l'état que
le bloc précédent a laissé, il rend le bloc traité et met l'état à jour. Le
moteur (:mod:`.mixer`) les enchaîne par tranches pendant l'écoute ; l'export
les enchaîne d'un seul tenant ; le son est le même, à l'échantillon près.

Les boucles échantillon par échantillon sont des :class:`.dsp._Boucle` :
compilées par numba quand il est là, les mêmes en Python sinon — le même
son, plus lentement.

Un signal est un tableau ``(2, n)`` de ``float64`` ; 1,0 est la pleine
échelle de la sortie de la machine.
"""

from __future__ import annotations

import math

import numpy as np

from . import dsp

__all__ = ["SR", "IDENTITY", "low_cut", "low_shelf", "high_shelf", "bell",
           "strip_eq", "tilt", "new_state", "filter_block", "response_db",
           "comp_settings", "compress_block", "low_key", "duck_block",
           "Reverb", "reverb_seconds", "Echo", "ECHO_TIMES", "ECHO_DEFAULT",
           "echo_seconds",
           "COMP_ATTACK_MS", "COMP_RELEASE_MS", "GLUE_ATTACK_MS",
           "GLUE_RELEASE_MS", "glue_settings", "width_state", "width_block",
           "Limiter"]

#: La fréquence du moteur de mixage : celle des pistes rendues.
SR = 44100

#: Un biquad qui ne fait rien : ``b0, b1, b2, a1, a2``.
IDENTITY = (1.0, 0.0, 0.0, 0.0, 0.0)

#: Sous cette valeur, la mémoire d'un filtre est remise à zéro : dans le
#: silence elle décroît jusqu'aux nombres sous-normaux, que le processeur
#: calcule cent fois plus lentement.
_TINY = 1e-30


# --------------------------------------------------------------------------- #
# L'égaliseur : des biquads en cascade
# --------------------------------------------------------------------------- #
#
# Formules de l'« Audio EQ Cookbook » de Robert Bristow-Johnson, normées par
# ``a0``. Un gain de 0 dB rend :data:`IDENTITY` exactement : une tranche au
# neutre ne touche pas un échantillon.

def _normed(b0, b1, b2, a0, a1, a2) -> tuple:
    return (b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)


def _omega(freq: float) -> float:
    return 2.0 * math.pi * min(max(float(freq), 1.0), 0.49 * SR) / SR


def low_cut(freq: float) -> tuple:
    """Un passe-haut de 12 dB par octave (Butterworth) ; éteint à 0 Hz."""
    if float(freq) <= 0.0:
        return IDENTITY
    w = _omega(freq)
    cos, alpha = math.cos(w), math.sin(w) / (2.0 * math.sqrt(0.5))
    return _normed((1.0 + cos) / 2.0, -(1.0 + cos), (1.0 + cos) / 2.0,
                   1.0 + alpha, -2.0 * cos, 1.0 - alpha)


def low_shelf(freq: float, gain_db: float) -> tuple:
    """Un plateau dans le grave : ``gain_db`` sous ``freq``, rien au-dessus."""
    if float(gain_db) == 0.0:
        return IDENTITY
    a = 10.0 ** (float(gain_db) / 40.0)
    w = _omega(freq)
    cos, root = math.cos(w), 2.0 * math.sqrt(a) * math.sin(w) / math.sqrt(2.0)
    return _normed(
        a * ((a + 1.0) - (a - 1.0) * cos + root),
        2.0 * a * ((a - 1.0) - (a + 1.0) * cos),
        a * ((a + 1.0) - (a - 1.0) * cos - root),
        (a + 1.0) + (a - 1.0) * cos + root,
        -2.0 * ((a - 1.0) + (a + 1.0) * cos),
        (a + 1.0) + (a - 1.0) * cos - root)


def high_shelf(freq: float, gain_db: float) -> tuple:
    """Un plateau dans l'aigu : ``gain_db`` au-dessus de ``freq``."""
    if float(gain_db) == 0.0:
        return IDENTITY
    a = 10.0 ** (float(gain_db) / 40.0)
    w = _omega(freq)
    cos, root = math.cos(w), 2.0 * math.sqrt(a) * math.sin(w) / math.sqrt(2.0)
    return _normed(
        a * ((a + 1.0) + (a - 1.0) * cos + root),
        -2.0 * a * ((a - 1.0) + (a + 1.0) * cos),
        a * ((a + 1.0) + (a - 1.0) * cos - root),
        (a + 1.0) - (a - 1.0) * cos + root,
        2.0 * ((a - 1.0) - (a + 1.0) * cos),
        (a + 1.0) - (a - 1.0) * cos - root)


def bell(freq: float, gain_db: float, q: float = 0.9) -> tuple:
    """Une cloche : ``gain_db`` à ``freq``, d'autant plus étroite que ``q``
    est grand."""
    if float(gain_db) == 0.0:
        return IDENTITY
    a = 10.0 ** (float(gain_db) / 40.0)
    w = _omega(freq)
    cos, alpha = math.cos(w), math.sin(w) / (2.0 * max(0.1, float(q)))
    return _normed(1.0 + alpha * a, -2.0 * cos, 1.0 - alpha * a,
                   1.0 + alpha / a, -2.0 * cos, 1.0 - alpha / a)


#: Les fréquences des deux plateaux d'une tranche, et de la bascule de la
#: sortie.
STRIP_LOW, STRIP_HIGH = 100.0, 8000.0
TILT_LOW, TILT_HIGH, TILT_DB = 250.0, 4000.0, 3.0


def strip_eq(low_cut_hz: float, low_db: float, mid_db: float,
             mid_freq: float, high_db: float) -> np.ndarray:
    """L'égaliseur d'une tranche, ``(4, 5)`` : passe-haut, grave (plateau à
    100 Hz), médium (cloche), aigu (plateau à 8 kHz)."""
    return np.array([low_cut(low_cut_hz), low_shelf(STRIP_LOW, low_db),
                     bell(mid_freq, mid_db), high_shelf(STRIP_HIGH, high_db)],
                    dtype=np.float64)


def tilt(tone: float) -> np.ndarray:
    """La bascule de la sortie, ``(2, 5)`` : ``tone`` de −1 (sombre) à +1
    (brillant) retire 3 dB au grave et en donne 3 à l'aigu, ou l'inverse."""
    amount = TILT_DB * min(max(float(tone), -1.0), 1.0)
    return np.array([low_shelf(TILT_LOW, -amount),
                     high_shelf(TILT_HIGH, amount)], dtype=np.float64)


def new_state(sections: int) -> np.ndarray:
    """La mémoire d'une cascade de ``sections`` biquads, en stéréo."""
    return np.zeros((2, max(0, int(sections)), 2), dtype=np.float64)


@dsp._Boucle
def _biquad_loop(x, coefs, state, out):
    """Une cascade de biquads sur une voie, forme transposée II. ``coefs`` :
    cinq nombres par section, à la suite ; ``state`` : deux par section,
    mis à jour en place."""
    sections = len(coefs) // 5
    for i in range(len(x)):
        v = x[i]
        for s in range(sections):
            k = 5 * s
            y = coefs[k] * v + state[2 * s]
            first = coefs[k + 1] * v - coefs[k + 3] * y + state[2 * s + 1]
            second = coefs[k + 2] * v - coefs[k + 4] * y
            if -_TINY < first < _TINY:
                first = 0.0
            if -_TINY < second < _TINY:
                second = 0.0
            state[2 * s] = first
            state[2 * s + 1] = second
            v = y
        out[i] = v


def filter_block(x, coefs, state) -> np.ndarray:
    """Un bloc ``(2, n)`` passé par la cascade ``coefs`` (``(sections, 5)``) ;
    ``state`` (:func:`new_state`) porte la suite du son d'un bloc à l'autre
    et est mis à jour en place."""
    x = np.asarray(x, dtype=np.float64)
    coefs = np.ascontiguousarray(coefs, dtype=np.float64)
    n = x.shape[-1]
    if n == 0 or coefs.size == 0:
        return x.copy()
    flat = dsp._seq(coefs.reshape(-1))
    out = np.empty_like(x)
    for channel in range(x.shape[0]):
        memory = state[channel].reshape(-1)         # une vue : même mémoire
        if dsp.compiled():
            _biquad_loop(np.ascontiguousarray(x[channel]), flat, memory,
                         out[channel])
        else:
            values, buffer = memory.tolist(), dsp._out(n)
            _biquad_loop(x[channel].tolist(), flat, values, buffer)
            memory[:] = values
            out[channel] = dsp._result(buffer)
    return out


def response_db(coefs, freqs) -> np.ndarray:
    """Ce que la cascade fait à chaque fréquence, en dB — la réponse
    calculée, que les tests comparent à la réponse mesurée et que l'écran
    trace."""
    coefs = np.asarray(coefs, dtype=np.float64).reshape(-1, 5)
    w = 2.0 * math.pi * np.asarray(freqs, dtype=np.float64) / SR
    z1, z2 = np.exp(-1j * w), np.exp(-2j * w)
    total = np.ones_like(z1)
    for b0, b1, b2, a1, a2 in coefs:
        total = total * (b0 + b1 * z1 + b2 * z2) / (1.0 + a1 * z1 + a2 * z2)
    return 20.0 * np.log10(np.maximum(np.abs(total), 1e-12))


# --------------------------------------------------------------------------- #
# Le compresseur
# --------------------------------------------------------------------------- #
#
# Le niveau de la clé, en décibels, passe par la courbe (seuil, taux, genou
# doux) ; la réduction qu'elle demande est lissée — vite quand elle monte
# (l'attaque), lentement quand elle retombe (la relâche) — puis retirée au
# signal. La détection est liée : le plus fort des deux canaux commande les
# deux, pour que l'image stéréo ne bouge pas.

def comp_settings(amount: float, ref_db: float) -> tuple[float, float, float]:
    """Ce que règle le seul bouton d'une tranche, de 0 à 1 : ``(seuil en
    dB, taux, rattrapage en dB)``. ``ref_db`` est le niveau de la piste
    quand elle joue fort : le seuil se pose par rapport à lui, si bien que
    le bouton fait la même chose à une piste forte et à une piste faible. À
    zéro, le taux vaut 1 : rien ne bouge."""
    amount = min(max(float(amount), 0.0), 1.0)
    threshold = float(ref_db) - 6.0 - 18.0 * amount
    ratio = 1.0 + 3.0 * amount
    makeup = (float(ref_db) - threshold) * (1.0 - 1.0 / ratio) / 2.0
    return threshold, ratio, makeup


#: Le compresseur d'une tranche attaque en 10 ms et relâche en 120 ; celui
#: de la sortie, plus lent, laisse passer les attaques du morceau.
COMP_ATTACK_MS, COMP_RELEASE_MS = 10.0, 120.0
GLUE_ATTACK_MS, GLUE_RELEASE_MS = 30.0, 200.0


def glue_settings(amount: float, ref_db: float) -> tuple[float, float, float]:
    """« La colle » de la sortie, de 0 à 1 : ``(seuil, taux, rattrapage)``
    d'un compresseur doux — taux de 1 à 2,5, seuil de 2 à 10 dB sous le
    niveau du mélange quand il joue fort. À zéro, rien ne bouge."""
    amount = min(max(float(amount), 0.0), 1.0)
    threshold = float(ref_db) - 2.0 - 8.0 * amount
    ratio = 1.0 + 1.5 * amount
    makeup = (float(ref_db) - threshold) * (1.0 - 1.0 / ratio) / 2.0
    return threshold, ratio, makeup


def _smoothing(ms: float) -> float:
    """Le coefficient d'un lissage d'un pôle qui fait 63 % du chemin en
    ``ms`` millisecondes."""
    return math.exp(-1.0 / (max(float(ms), 0.01) * SR / 1000.0))


@dsp._Boucle
def _compress_loop(xl, xr, kl, kr, threshold, slope, knee, attack, release,
                   makeup, state, out_l, out_r):
    """Le compresseur, échantillon par échantillon. ``slope`` : ``1 − 1/taux``
    ; ``state[0]`` : la réduction en cours, en dB. Rend la plus forte
    réduction du bloc."""
    env = state[0]
    worst = 0.0
    half = knee / 2.0
    for i in range(len(xl)):
        a = abs(kl[i])
        b = abs(kr[i])
        level = a if a > b else b
        over = 20.0 * math.log10(level) - threshold if level > 1e-9 \
            else -200.0
        if over <= -half:
            target = 0.0
        elif over < half:
            target = slope * (over + half) * (over + half) / (2.0 * knee)
        else:
            target = slope * over
        if target > env:
            env = target + attack * (env - target)
        else:
            env = target + release * (env - target)
        if env < 1e-9:
            env = 0.0
        if env > worst:
            worst = env
        gain = math.pow(10.0, (makeup - env) / 20.0)
        out_l[i] = xl[i] * gain
        out_r[i] = xr[i] * gain
    state[0] = env
    return worst


def compress_block(x, key, threshold_db: float, ratio: float,
                   makeup_db: float, attack_ms: float, release_ms: float,
                   state, knee_db: float = 6.0) -> tuple[np.ndarray, float]:
    """Un bloc ``(2, n)`` compressé d'après ``key`` (le signal lui-même, ou
    un autre) : ``(sortie, plus forte réduction du bloc en dB)``. ``state``
    — un tableau d'un nombre — porte la réduction d'un bloc à l'autre."""
    x = np.asarray(x, dtype=np.float64)
    key = np.asarray(key, dtype=np.float64)
    n = x.shape[-1]
    out = np.empty_like(x)
    if n == 0:
        return out, 0.0
    settings = (float(threshold_db), 1.0 - 1.0 / max(1.0, float(ratio)),
                max(0.0, float(knee_db)), _smoothing(attack_ms),
                _smoothing(release_ms), float(makeup_db))
    if dsp.compiled():
        worst = _compress_loop(
            np.ascontiguousarray(x[0]), np.ascontiguousarray(x[1]),
            np.ascontiguousarray(key[0]), np.ascontiguousarray(key[1]),
            *settings, state, out[0], out[1])
    else:
        memory, left, right = state.tolist(), dsp._out(n), dsp._out(n)
        worst = _compress_loop(x[0].tolist(), x[1].tolist(), key[0].tolist(),
                               key[1].tolist(), *settings, memory, left,
                               right)
        state[:] = memory
        out[0], out[1] = dsp._result(left), dsp._result(right)
    return out, float(worst)


# --------------------------------------------------------------------------- #
# La pompe
# --------------------------------------------------------------------------- #

def _low_pass(freq: float, q: float) -> tuple:
    w = _omega(freq)
    cos, alpha = math.cos(w), math.sin(w) / (2.0 * q)
    return _normed((1.0 - cos) / 2.0, 1.0 - cos, (1.0 - cos) / 2.0,
                   1.0 + alpha, -2.0 * cos, 1.0 - alpha)


#: Ce qui commande la pompe : le grave de la batterie, sous 150 Hz (passe-bas
#: de Butterworth, 24 dB par octave). Un charleston ne fait pas pomper.
KEY_HZ = 150.0
_KEY_FILTER = np.array([_low_pass(KEY_HZ, 0.5412), _low_pass(KEY_HZ, 1.3066)],
                       dtype=np.float64)
#: L'attaque de la pompe. Sa relâche, bien plus lente, tient la réduction
#: entre deux crêtes de la clé : une onde de 50 Hz repasse par zéro toutes
#: les 10 ms, et la piste ne doit pas trembler avec elle.
DUCK_ATTACK_MS = 2.0
#: La pompe est entière quand la clé est tant de dB au-dessus de son plancher.
DUCK_RANGE_DB = 18.0


def low_key(x, state) -> np.ndarray:
    """Le grave d'un bloc ``(2, n)`` — la clé de la pompe. ``state`` :
    ``new_state(2)``."""
    return filter_block(x, _KEY_FILTER, state)


@dsp._Boucle
def _duck_loop(xl, xr, kl, kr, depth, floor, attack, release, state, out_l,
               out_r):
    """La pompe, échantillon par échantillon. ``state[0]`` : la réduction
    en cours, en dB."""
    env = state[0]
    for i in range(len(xl)):
        a = abs(kl[i])
        b = abs(kr[i])
        level = a if a > b else b
        amount = 0.0
        if level > 1e-9:
            amount = (20.0 * math.log10(level) - floor) / DUCK_RANGE_DB
            if amount < 0.0:
                amount = 0.0
            elif amount > 1.0:
                amount = 1.0
        target = depth * amount
        if target > env:
            env = target + attack * (env - target)
        else:
            env = target + release * (env - target)
        if env < 1e-9:
            env = 0.0
        gain = math.pow(10.0, -env / 20.0)
        out_l[i] = xl[i] * gain
        out_r[i] = xr[i] * gain
    state[0] = env


def duck_block(x, key_low, depth_db: float, floor_db: float,
               release_ms: float, state) -> np.ndarray:
    """Un bloc ``(2, n)`` baissé à chaque coup de ``key_low``
    (:func:`low_key`) : de ``depth_db`` quand la clé est 18 dB au-dessus de
    ``floor_db``, de rien quand elle est dessous. ``state`` — un tableau
    d'un nombre — porte la réduction d'un bloc à l'autre."""
    x = np.asarray(x, dtype=np.float64)
    key_low = np.asarray(key_low, dtype=np.float64)
    n = x.shape[-1]
    out = np.empty_like(x)
    if n == 0:
        return out
    settings = (max(0.0, float(depth_db)), float(floor_db),
                _smoothing(DUCK_ATTACK_MS), _smoothing(release_ms))
    if dsp.compiled():
        _duck_loop(np.ascontiguousarray(x[0]), np.ascontiguousarray(x[1]),
                   np.ascontiguousarray(key_low[0]),
                   np.ascontiguousarray(key_low[1]), *settings, state, out[0],
                   out[1])
    else:
        memory, left, right = state.tolist(), dsp._out(n), dsp._out(n)
        _duck_loop(x[0].tolist(), x[1].tolist(), key_low[0].tolist(),
                   key_low[1].tolist(), *settings, memory, left, right)
        state[:] = memory
        out[0], out[1] = dsp._result(left), dsp._result(right)
    return out


# --------------------------------------------------------------------------- #
# Les retours : la réverbération, l'écho
# --------------------------------------------------------------------------- #
#
# Leur état — des lignes à retard de plusieurs milliers d'échantillons —
# reste dans la forme que demande la boucle : un tableau pour numba, une
# liste pour Python, sans conversion à chaque bloc.

def _for_loop(values):
    """``values`` tel que la boucle le veut à cet instant."""
    if dsp.compiled():
        return values if isinstance(values, np.ndarray) \
            else np.asarray(values, dtype=np.float64)
    return values.tolist() if isinstance(values, np.ndarray) else values


def _damping(tone: float, low_hz: float, high_hz: float) -> float:
    """Le coefficient du passe-bas d'un pôle d'une boucle : de ``low_hz``
    (``tone`` 0, sombre) à ``high_hz`` (``tone`` 1, clair)."""
    tone = min(max(float(tone), 0.0), 1.0)
    return math.exp(-2.0 * math.pi * low_hz * (high_hz / low_hz) ** tone / SR)


#: Les huit lignes à retard de la réverbération, en échantillons — des
#: nombres premiers, pour que leurs échos ne tombent jamais ensemble — et
#: ses deux passe-tout de diffusion.
REVERB_LINES = (1009, 1151, 1283, 1423, 1567, 1709, 1867, 2003)
REVERB_DIFFUSERS = (142, 379)
_REV_STARTS = tuple(sum(REVERB_LINES[:i]) for i in range(8))
_REV_DIFF_STARTS = tuple(sum(REVERB_LINES) + sum(REVERB_DIFFUSERS[:i])
                         for i in range(2))
_REV_SIZE = sum(REVERB_LINES) + sum(REVERB_DIFFUSERS)
#: Le niveau du son réverbéré : un bruit tenu ressort 6 dB sous lui-même
#: pour une résonance de 1,3 s (mesuré : 5,8 dB ; 9,6 dB à 0,55 s, 2,2 dB à
#: 4,5 s — une longue résonance s'entend plus).
_REV_OUT = 0.4
_REV_DIFFUSION = 0.6
_HADAMARD = 1.0 / math.sqrt(8.0)


@dsp._Boucle
def _reverb_loop(xl, xr, gains, damp, buf, mem, work, out_l, out_r):
    """La réverbération, échantillon par échantillon. ``buf`` : les huit
    lignes puis les deux passe-tout, bout à bout ; ``mem`` : la position
    de chaque ligne (8), la mémoire de son passe-bas (8), la position des
    passe-tout (2) ; ``work`` : huit cases de calcul."""
    for n in range(len(xl)):
        v = (xl[n] + xr[n]) * 0.5
        # Deux passe-tout étalent le son avant qu'il n'entre dans les lignes.
        for d in range(2):
            start = _REV_DIFF_STARTS[d]
            pos = int(mem[16 + d])
            delayed = buf[start + pos]
            w = v + _REV_DIFFUSION * delayed
            if -_TINY < w < _TINY:
                w = 0.0
            buf[start + pos] = w
            v = delayed - _REV_DIFFUSION * w
            pos += 1
            if pos == REVERB_DIFFUSERS[d]:
                pos = 0
            mem[16 + d] = pos
        # Ce qui sort des lignes : amorti, affaibli, et donné aux deux
        # voies par des signes différents — gauche et droite ne se
        # ressemblent pas.
        left = 0.0
        right = 0.0
        for i in range(8):
            o = buf[_REV_STARTS[i] + int(mem[i])]
            lp = o + damp * (mem[8 + i] - o)
            if -_TINY < lp < _TINY:
                lp = 0.0
            mem[8 + i] = lp
            o = lp * gains[i]
            work[i] = o
            if i % 2 == 0:
                left += o
            else:
                left -= o
            if (i // 2) % 2 == 0:
                right += o
            else:
                right -= o
        out_l[n] = left * _REV_OUT
        out_r[n] = right * _REV_OUT
        # Chaque ligne reçoit un mélange de toutes (matrice de Hadamard,
        # qui ne crée ni ne perd d'énergie), plus le son qui entre.
        h = 1
        while h < 8:
            for i in range(0, 8, 2 * h):
                for j in range(i, i + h):
                    a = work[j]
                    b = work[j + h]
                    work[j] = a + b
                    work[j + h] = a - b
            h *= 2
        for i in range(8):
            pos = int(mem[i])
            buf[_REV_STARTS[i] + pos] = v + work[i] * _HADAMARD
            pos += 1
            if pos == REVERB_LINES[i]:
                pos = 0
            mem[i] = pos


def reverb_seconds(size: float) -> float:
    """La durée de la résonance pour une taille de 0 à 1, en secondes : le
    temps de perdre 60 dB — de 0,3 à 6 s."""
    return 0.3 * 20.0 ** min(max(float(size), 0.0), 1.0)


class Reverb:
    """La réverbération du studio : un réseau de huit lignes à retard
    bouclées. ``size`` (0 à 1) fait la durée de la résonance, de 0,3 à 6 s ;
    ``tone`` (0 à 1) sa couleur, de sombre à claire. :meth:`process` rend
    le son réverbéré seul — le retour, que la console dose.

    Rien ne sort avant 23 ms : la plus courte des lignes fait le retard
    d'avant la réverbération."""

    def __init__(self, size: float = 0.5, tone: float = 0.5) -> None:
        self._buf = np.zeros(_REV_SIZE)
        self._mem = np.zeros(18)
        self._work = np.zeros(8)
        self.set(size, tone)

    def set(self, size: float, tone: float) -> None:
        """Règle la taille et le ton ; la résonance en cours garde ses
        échos, seule leur extinction change."""
        self._size = float(size)
        self._tone = min(max(float(tone), 0.0), 1.0)
        seconds = self.rt60()
        self._gains = np.array([10.0 ** (-3.0 * length / (seconds * SR))
                                for length in REVERB_LINES])
        self._damp = _damping(self._tone, 1500.0, 12000.0)

    def rt60(self) -> float:
        """La durée de la résonance, en secondes
        (:func:`reverb_seconds`)."""
        return reverb_seconds(self._size)

    def process(self, x) -> np.ndarray:
        x = np.asarray(x, dtype=np.float64)
        n = x.shape[-1]
        out = np.empty((2, n))
        if n == 0:
            return out
        self._buf, self._mem = _for_loop(self._buf), _for_loop(self._mem)
        self._work = _for_loop(self._work)
        if dsp.compiled():
            _reverb_loop(np.ascontiguousarray(x[0]),
                         np.ascontiguousarray(x[1]), self._gains, self._damp,
                         self._buf, self._mem, self._work, out[0], out[1])
        else:
            left, right = dsp._out(n), dsp._out(n)
            _reverb_loop(x[0].tolist(), x[1].tolist(), self._gains.tolist(),
                         self._damp, self._buf, self._mem, self._work, left,
                         right)
            out[0], out[1] = dsp._result(left), dsp._result(right)
        return out


#: Les temps de l'écho, en temps de la mesure : la noire, la croche pointée,
#: la croche, la croche de triolet, la double croche.
ECHO_TIMES = {"1/4": 1.0, "1/8.": 0.75, "1/8": 0.5, "1/8T": 1.0 / 3.0,
              "1/16": 0.25}
ECHO_DEFAULT = "1/8."
#: Le plus long retard, en échantillons (deux secondes), et la plus forte
#: répétition : au-delà, l'écho ne s'éteindrait plus.
ECHO_MAX = 2 * SR
ECHO_FEEDBACK_MAX = 0.9


def echo_seconds(division: str, bpm: float) -> float:
    """Le retard d'une division de la mesure à ce tempo — la croche pointée
    à 120 pour une division inconnue ou un tempo absent."""
    beats = ECHO_TIMES.get(division, ECHO_TIMES[ECHO_DEFAULT])
    return beats * 60.0 / (float(bpm) if bpm and float(bpm) > 0 else 120.0)


@dsp._Boucle
def _echo_loop(xl, xr, delay, feedback, damp, buf, mem, out_l, out_r):
    """L'écho, échantillon par échantillon. ``buf`` : la ligne de gauche
    puis celle de droite ; ``mem`` : la position d'écriture, la mémoire des
    deux passe-bas."""
    size = len(buf) // 2
    pos = int(mem[0])
    lp_l = mem[1]
    lp_r = mem[2]
    for n in range(len(xl)):
        read = pos - delay
        if read < 0:
            read += size
        dl = buf[read]
        dr = buf[size + read]
        out_l[n] = dl
        out_r[n] = dr
        # Ce qui sort d'une voie repart, assombri, dans l'autre.
        lp_l = dr + damp * (lp_l - dr)
        lp_r = dl + damp * (lp_r - dl)
        if -_TINY < lp_l < _TINY:
            lp_l = 0.0
        if -_TINY < lp_r < _TINY:
            lp_r = 0.0
        buf[pos] = (xl[n] + xr[n]) * 0.5 + feedback * lp_l
        buf[size + pos] = feedback * lp_r
        pos += 1
        if pos == size:
            pos = 0
    mem[0] = pos
    mem[1] = lp_l
    mem[2] = lp_r


class Echo:
    """L'écho du studio : le son revient à gauche après ``seconds``, à
    droite après le double, et ainsi de suite, chaque retour ``feedback``
    fois le précédent et un peu plus sombre (``tone``, de 0 à 1).
    :meth:`process` rend les retours seuls."""

    def __init__(self, seconds: float = 0.375, feedback: float = 0.35,
                 tone: float = 0.5) -> None:
        self._buf = np.zeros(2 * ECHO_MAX)
        self._mem = np.zeros(3)
        self.set(seconds, feedback, tone)

    def set(self, seconds: float, feedback: float, tone: float) -> None:
        self._delay = min(max(int(round(float(seconds) * SR)), 1),
                          ECHO_MAX - 1)
        self._feedback = min(max(float(feedback), 0.0), ECHO_FEEDBACK_MAX)
        self._damp = _damping(tone, 1500.0, 20000.0)

    def process(self, x) -> np.ndarray:
        x = np.asarray(x, dtype=np.float64)
        n = x.shape[-1]
        out = np.empty((2, n))
        if n == 0:
            return out
        self._buf, self._mem = _for_loop(self._buf), _for_loop(self._mem)
        if dsp.compiled():
            _echo_loop(np.ascontiguousarray(x[0]), np.ascontiguousarray(x[1]),
                       self._delay, self._feedback, self._damp, self._buf,
                       self._mem, out[0], out[1])
        else:
            left, right = dsp._out(n), dsp._out(n)
            _echo_loop(x[0].tolist(), x[1].tolist(), self._delay,
                       self._feedback, self._damp, self._buf, self._mem, left,
                       right)
            out[0], out[1] = dsp._result(left), dsp._result(right)
        return out


# --------------------------------------------------------------------------- #
# La sortie : la largeur, le limiteur
# --------------------------------------------------------------------------- #

#: Sous cette fréquence, élargir ne touche presque plus au côté : un grave
#: hors phase ne doit pas grossir (il disparaîtrait en mono, et ferait
#: sauter l'aiguille d'un vinyle).
WIDTH_BASS_HZ = 120.0
WIDTH_MAX = 2.0
_WIDTH_FILTER = np.array([_low_pass(WIDTH_BASS_HZ, 0.7071)],
                         dtype=np.float64)


def width_state() -> np.ndarray:
    """La mémoire de :func:`width_block`."""
    return np.zeros((1, 1, 2), dtype=np.float64)


def width_block(x, width: float, state) -> np.ndarray:
    """Un bloc ``(2, n)`` resserré ou élargi : le côté — ce qui diffère
    entre la gauche et la droite — fois ``width`` (0 : mono ; 1 : tel
    quel, à l'identique ; jusqu'à 2). Au-delà de 1, seul ce qui sonne
    au-dessus de 120 Hz s'élargit."""
    x = np.asarray(x, dtype=np.float64)
    width = min(max(float(width), 0.0), WIDTH_MAX)
    if width == 1.0 or x.shape[-1] == 0:
        return x
    mid = (x[0] + x[1]) / 2.0
    side = (x[0] - x[1]) / 2.0
    if width > 1.0:
        low = filter_block(side[None, :], _WIDTH_FILTER, state)[0]
        side = low + width * (side - low)
    else:
        side = side * width
    return np.vstack([mid + side, mid - side])


#: La fenêtre du limiteur : il tient le gain demandé pendant ce nombre
#: d'échantillons puis le lisse sur autant — l'anticipation moins le retard
#: de la mesure de crête. Sa relâche, et sa marge sous le plafond.
_LIMIT_RELEASE_MS = 80.0
_LIMIT_MARGIN_DB = 0.1
#: Quand il ne reste plus que cela à rendre, le gain revient à 1 pour de
#: bon (un saut de cent millièmes de décibel) : une relâche exponentielle
#: n'arrive jamais, et le son doit redevenir exact.
_LIMIT_SNAP = 1e-5


@dsp._Boucle
def _limit_loop(xl, xr, peaks, ceiling, release, audio, window, ring, mem,
                out_l, out_r):
    """Le limiteur, échantillon par échantillon. ``peaks`` : la crête vraie
    autour de chaque échantillon ; ``ring`` : le son en attente, gauche puis
    droite (``audio`` cases chacun), puis les gains demandés et les
    réductions lissées (``window`` cases chacun) ; ``mem`` : la place dans
    le son, dans la fenêtre, le plus petit gain demandé et sa place, le
    gain tenu, la somme des réductions, les échantillons depuis son dernier
    recalcul. Rend le plus petit gain appliqué."""
    ap = int(mem[0])
    wp = int(mem[1])
    lowest = mem[2]
    place = int(mem[3])
    held = mem[4]
    total = mem[5]
    since = int(mem[6])
    needs = 2 * audio
    reds = needs + window
    worst = 1.0
    for t in range(len(xl)):
        p = peaks[t]
        need = ceiling / p if p > ceiling else 1.0
        # Le plus petit gain demandé sur la fenêtre.
        ring[needs + wp] = need
        if need <= lowest:
            lowest = need
            place = wp
        elif place == wp:
            lowest = ring[needs]
            place = 0
            for q in range(1, window):
                if ring[needs + q] <= lowest:
                    lowest = ring[needs + q]
                    place = q
        # Il se prend d'un coup, et se rend lentement.
        held = held + (1.0 - held) * release
        if lowest < held:
            held = lowest
        if 1.0 - held < _LIMIT_SNAP:
            held = 1.0
        # Lissé sur la fenêtre : le gain arrive en pente douce, à temps.
        red = 1.0 - held
        total = total - ring[reds + wp] + red
        ring[reds + wp] = red
        since += 1
        if since >= window:
            total = 0.0
            for q in range(window):
                total += ring[reds + q]
            since = 0
        gain = 1.0 - total / window
        if gain > 1.0:
            gain = 1.0
        if gain < worst:
            worst = gain
        out_l[t] = ring[ap] * gain
        out_r[t] = ring[audio + ap] * gain
        ring[ap] = xl[t]
        ring[audio + ap] = xr[t]
        ap += 1
        if ap == audio:
            ap = 0
        wp += 1
        if wp == window:
            wp = 0
    mem[0] = ap
    mem[1] = wp
    mem[2] = lowest
    mem[3] = place
    mem[4] = held
    mem[5] = total
    mem[6] = since
    return worst


class Limiter:
    """Le limiteur de la sortie : rien ne dépasse le plafond, la crête
    vraie comprise, et ce qui ne le touche pas ressort à l'identique.

    Il **anticipe** : le son sort :data:`LOOKAHEAD` échantillons (5 ms)
    après être entré, ce qui laisse au gain le temps de descendre en pente
    douce avant la crête, au lieu de la raboter. La crête se lit sur le
    signal suréchantillonné quatre fois (:func:`.loudness.oversampled`)."""

    LOOKAHEAD = 220

    def __init__(self, ceiling_db: float = -1.0) -> None:
        from . import loudness

        self._kernels = loudness._kernels(4)
        self._lag = loudness._LOBES             # le retard de la mesure
        self._window = self.LOOKAHEAD - self._lag + 1
        self._ceiling = 10.0 ** (float(ceiling_db) / 20.0)
        self._target = 10.0 ** ((float(ceiling_db) - _LIMIT_MARGIN_DB) / 20.0)
        self._release = 1.0 - _smoothing(_LIMIT_RELEASE_MS)
        self._tail = np.zeros((2, 2 * self._lag - 1))
        ring = np.zeros(2 * self.LOOKAHEAD + 2 * self._window)
        ring[2 * self.LOOKAHEAD:2 * self.LOOKAHEAD + self._window] = 1.0
        self._ring = ring
        self._mem = np.array([0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0])
        #: Les échantillons que l'écrêtage de sûreté a dû toucher : zéro,
        #: tant que le gain fait son travail.
        self.clipped = 0

    def _peaks(self, x: np.ndarray) -> np.ndarray:
        """La crête vraie autour de chaque échantillon — celui d'il y a
        ``_lag`` échantillons et les trois points qui le suivent —, la plus
        forte des deux voies."""
        joined = np.concatenate([self._tail, x], axis=1)
        self._tail = joined[:, -self._tail.shape[1]:]
        n = x.shape[1]
        peaks = np.max(np.abs(joined[:, self._lag - 1:self._lag - 1 + n]),
                       axis=0)
        for channel in joined:
            for kernel in self._kernels:
                np.maximum(peaks, np.abs(np.correlate(channel, kernel,
                                                      mode="valid")),
                           out=peaks)
        return peaks

    def process(self, x, drive_db: float = 0.0) -> tuple[np.ndarray, float]:
        """Un bloc ``(2, n)`` poussé de ``drive_db`` puis limité :
        ``(sortie, plus forte réduction du bloc en dB)``. La sortie est en
        retard de :data:`LOOKAHEAD` échantillons sur l'entrée."""
        x = np.asarray(x, dtype=np.float64)
        n = x.shape[-1]
        out = np.empty((2, n))
        if n == 0:
            return out, 0.0
        if drive_db:
            x = x * 10.0 ** (float(drive_db) / 20.0)
        peaks = self._peaks(x)
        self._ring, self._mem = _for_loop(self._ring), _for_loop(self._mem)
        if dsp.compiled():
            worst = _limit_loop(
                np.ascontiguousarray(x[0]), np.ascontiguousarray(x[1]), peaks,
                self._target, self._release, self.LOOKAHEAD, self._window,
                self._ring, self._mem, out[0], out[1])
        else:
            left, right = dsp._out(n), dsp._out(n)
            worst = _limit_loop(x[0].tolist(), x[1].tolist(), peaks.tolist(),
                                self._target, self._release, self.LOOKAHEAD,
                                self._window, self._ring, self._mem, left,
                                right)
            out[0], out[1] = dsp._result(left), dsp._result(right)
        # En dernier recours : aucun échantillon au-dessus du plafond.
        over = int(np.count_nonzero(np.abs(out) > self._ceiling))
        if over:
            self.clipped += over
            np.clip(out, -self._ceiling, self._ceiling, out=out)
        return out, -20.0 * math.log10(max(float(worst), 1e-9))
