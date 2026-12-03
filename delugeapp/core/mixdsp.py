# -*- coding: utf-8 -*-
"""Les traitements de la sortie de l'ordinateur : égaliseur,
compresseur, largeur, limiteur.

Ce ne sont pas ceux du Deluge (:mod:`.dsp` les porte, et ils sont déjà dans
les pistes, avec les réglages de chaque tranche) : ce sont ceux de la
sortie du mélange, sur l'ordinateur — de quoi finir un morceau.

Chacun est **un bloc, un état** : on lui donne un bloc de son et l'état que
le bloc précédent a laissé, il rend le bloc traité et met l'état à jour. Le
moteur (:mod:`.mixer`) les enchaîne par tranches pendant l'écoute ; l'export
les enchaîne d'un seul tenant ; le son est le même, à l'échantillon près.

Les boucles échantillon par échantillon sont des :class:`.dsp._Boucle` :
compilées par numba quand il est là, les mêmes en Python sinon — le même
son, plus lentement.

Un signal est un tableau ``(2, n)`` de ``float64`` ; 1,0 est la pleine
échelle de la sortie de la machine.

La console du chantier 2 avait ici ses propres tranches — égaliseur,
compresseur, pompe, réverbération, écho — ; depuis le chantier 4, chaque
tranche règle le son du Deluge, et ils sont partis.
"""

from __future__ import annotations

import copy
import math

import numpy as np

from . import dsp

__all__ = ["SR", "IDENTITY", "low_cut", "low_shelf", "high_shelf", "bell",
           "tilt", "new_state", "filter_block", "response_db",
           "compress_block", "GLUE_ATTACK_MS", "GLUE_RELEASE_MS",
           "glue_settings", "width_state", "width_block", "Limiter",
           "clean_state", "clean_block", "mono_bass_state",
           "mono_bass_block", "eq4", "crossover_state", "split3",
           "band_settings", "warmth_block"]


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


#: La bascule de la sortie : ses deux plateaux, et ce qu'elle donne au
#: plus.
TILT_LOW, TILT_HIGH, TILT_DB = 250.0, 4000.0, 3.0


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

#: « La colle » de la sortie attaque en 30 ms et relâche en 200 : elle
#: laisse passer les attaques du morceau.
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
# Le passe-bas, la mémoire des boucles
# --------------------------------------------------------------------------- #

def _low_pass(freq: float, q: float) -> tuple:
    w = _omega(freq)
    cos, alpha = math.cos(w), math.sin(w) / (2.0 * q)
    return _normed((1.0 - cos) / 2.0, 1.0 - cos, (1.0 - cos) / 2.0,
                   1.0 + alpha, -2.0 * cos, 1.0 - alpha)


def _for_loop(values):
    """``values`` tel que la boucle le veut à cet instant — l'état du
    limiteur reste dans cette forme : un tableau pour numba, une liste
    pour Python, sans conversion à chaque bloc."""
    if dsp.compiled():
        return values if isinstance(values, np.ndarray) \
            else np.asarray(values, dtype=np.float64)
    return values.tolist() if isinstance(values, np.ndarray) else values


# --------------------------------------------------------------------------- #
# Le master audio : nettoyer, égaliser, trois bandes, chaleur
# --------------------------------------------------------------------------- #
#
# La chaîne du fichier (chantier 4, partie D). Chaque bloc éteint rend son
# entrée telle quelle — le même objet : une chaîne au neutre ne touche pas un
# échantillon.

def _high_pass(freq: float, q: float) -> tuple:
    w = _omega(freq)
    cos, alpha = math.cos(w), math.sin(w) / (2.0 * q)
    return _normed((1.0 + cos) / 2.0, -(1.0 + cos), (1.0 + cos) / 2.0,
                   1.0 + alpha, -2.0 * cos, 1.0 - alpha)


#: Les deux sections d'un Butterworth de 24 dB par octave ; celles d'une
#: coupure de Linkwitz-Riley de même pente — deux Butterworth de 12 dB à la
#: suite, dont le passe-bas et le passe-haut se somment en un passe-tout.
_BUTTER4_Q = (0.5412, 1.3066)
_LR4_Q = (math.sqrt(0.5), math.sqrt(0.5))


def _cascade(high: bool, freq: float, qs: tuple) -> np.ndarray:
    make = _high_pass if high else _low_pass
    return np.array([make(freq, q) for q in qs], dtype=np.float64)


def clean_state() -> np.ndarray:
    """La mémoire de :func:`clean_block`."""
    return new_state(2)


def clean_block(x, hpf_hz: float, state) -> np.ndarray:
    """Un bloc ``(2, n)`` sans son infra-grave ni son continu : un passe-haut
    de 24 dB par octave à ``hpf_hz`` ; à 0 Hz, ``x`` tel quel."""
    if float(hpf_hz) <= 0.0:
        return x
    return filter_block(x, _cascade(True, hpf_hz, _BUTTER4_Q), state)


def mono_bass_state() -> np.ndarray:
    """La mémoire de :func:`mono_bass_block` (le côté seul)."""
    return np.zeros((1, 2, 2), dtype=np.float64)


def mono_bass_block(x, below_hz: float, state) -> np.ndarray:
    """Un bloc ``(2, n)`` dont le grave est en mono : le côté — ce qui
    diffère entre la gauche et la droite — passe par un passe-haut de
    Linkwitz-Riley de 24 dB par octave à ``below_hz`` ; le milieu ne bouge
    pas. À 0 Hz, ``x`` tel quel."""
    if float(below_hz) <= 0.0 or np.shape(x)[-1] == 0:
        return x
    x = np.asarray(x, dtype=np.float64)
    mid = (x[0] + x[1]) / 2.0
    side = filter_block(((x[0] - x[1]) / 2.0)[None, :],
                        _cascade(True, below_hz, _LR4_Q), state)[0]
    return np.vstack([mid + side, mid - side])


def eq4(low_db: float, lowmid_db: float, highmid_db: float, high_db: float,
        low_hz: float = 200.0, lowmid_hz: float = 500.0,
        highmid_hz: float = 2500.0, high_hz: float = 5000.0,
        lowmid_q: float = 0.7, highmid_q: float = 0.7) -> np.ndarray:
    """L'égaliseur du master, ``(4, 5)`` : un plateau grave, une cloche dans
    le bas-médium, une dans le haut-médium, un plateau aigu."""
    return np.array([low_shelf(low_hz, low_db),
                     bell(lowmid_hz, lowmid_db, lowmid_q),
                     bell(highmid_hz, highmid_db, highmid_q),
                     high_shelf(high_hz, high_db)], dtype=np.float64)


def crossover_state() -> np.ndarray:
    """La mémoire de :func:`split3` : six coupures de deux sections."""
    return np.zeros((6, 2, 2, 2), dtype=np.float64)


def split3(x, low_hz: float, high_hz: float, state
           ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Un bloc ``(2, n)`` en trois bandes — ``(grave, médium, aigu)`` — par
    des coupures de Linkwitz-Riley de 24 dB par octave. Le grave passe aussi
    par le passe-tout de la seconde coupure : la somme des trois bandes a un
    module plat (seule sa phase tourne)."""
    x = np.asarray(x, dtype=np.float64)
    low = filter_block(x, _cascade(False, low_hz, _LR4_Q), state[0])
    rest = filter_block(x, _cascade(True, low_hz, _LR4_Q), state[1])
    mid = filter_block(rest, _cascade(False, high_hz, _LR4_Q), state[2])
    high = filter_block(rest, _cascade(True, high_hz, _LR4_Q), state[3])
    low = filter_block(low, _cascade(False, high_hz, _LR4_Q), state[4]) \
        + filter_block(low, _cascade(True, high_hz, _LR4_Q), state[5])
    return low, mid, high


def band_settings(amount: float, ref_db: float) -> tuple[float, float, float]:
    """Le bouton d'une bande du compresseur du master, de 0 à 1 : ``(seuil,
    taux, rattrapage)`` — seuil de 3 à 12 dB sous le niveau fort de la bande,
    taux de 1 à 3, rattrapage la moitié de ce que la courbe retire à ce
    niveau. À zéro, rien ne bouge."""
    amount = min(max(float(amount), 0.0), 1.0)
    threshold = float(ref_db) - 3.0 - 9.0 * amount
    ratio = 1.0 + 2.0 * amount
    makeup = (float(ref_db) - threshold) * (1.0 - 1.0 / ratio) / 2.0
    return threshold, ratio, makeup


#: Le petit haut-parleur d'une écoute de contrôle — un téléphone : rien
#: sous 150 Hz ni au-dessus de 6 kHz.
PHONE_LOW_HZ, PHONE_HIGH_HZ = 150.0, 6000.0


def phone_filter() -> np.ndarray:
    """La cascade du petit haut-parleur, ``(4, 5)`` : un passe-haut et un
    passe-bas de 24 dB par octave."""
    return np.concatenate([_cascade(True, PHONE_LOW_HZ, _BUTTER4_Q),
                           _cascade(False, PHONE_HIGH_HZ, _BUTTER4_Q)])


def warmth_block(x, amount: float) -> np.ndarray:
    """Un bloc ``(2, n)`` réchauffé : une saturation douce,
    ``x + a·(tanh(k·x)/k − x)`` avec ``k = 1 + 3·a`` — à petit signal rien ne
    bouge ; fort, les crêtes s'arrondissent et des harmoniques impaires
    montent. Sans état ; à 0, ``x`` tel quel."""
    amount = min(float(amount), 1.0)
    if amount <= 0.0:
        return x
    x = np.asarray(x, dtype=np.float64)
    k = 1.0 + 3.0 * amount
    return x + amount * (np.tanh(k * x) / k - x)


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
        self.set_ceiling(ceiling_db)
        self._release = 1.0 - _smoothing(_LIMIT_RELEASE_MS)
        self._tail = np.zeros((2, 2 * self._lag - 1))
        ring = np.zeros(2 * self.LOOKAHEAD + 2 * self._window)
        ring[2 * self.LOOKAHEAD:2 * self.LOOKAHEAD + self._window] = 1.0
        self._ring = ring
        self._mem = np.array([0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0])
        #: Les échantillons que l'écrêtage de sûreté a dû toucher : zéro,
        #: tant que le gain fait son travail.
        self.clipped = 0

    def set_ceiling(self, ceiling_db: float) -> None:
        """Un autre plafond, en dBTP — sans repartir de zéro : le son
        retenu dans l'anticipation reste, et le gain y descend en pente
        douce (relecture finale : un limiteur refait rendait 5 ms de
        silence)."""
        self.ceiling_db = float(ceiling_db)
        self._ceiling = 10.0 ** (self.ceiling_db / 20.0)
        self._target = 10.0 ** ((self.ceiling_db - _LIMIT_MARGIN_DB) / 20.0)

    def copy(self) -> "Limiter":
        """Un limiteur dans le même état, qui poursuit à part."""
        twin = copy.copy(self)
        twin._tail = self._tail.copy()
        twin._ring = self._ring.copy()
        twin._mem = self._mem.copy()
        return twin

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
