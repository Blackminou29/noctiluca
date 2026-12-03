# -*- coding: utf-8 -*-
"""Mesurer le niveau d'un morceau, et sa crête.

Deux morceaux dont les crêtes s'arrêtent au même endroit ne sonnent pas
aussi fort l'un que l'autre : ce que l'oreille entend tient à l'énergie, et
à la fréquence. Les plateformes d'écoute mesurent donc le niveau selon la
recommandation **UIT-R BS.1770-4**, en LUFS, et ramènent tous les morceaux
au même — c'est contre cette mesure qu'un mastering se règle :

* le signal passe par la **pondération K** : un plateau qui relève l'aigu
  de 4 dB (la tête de l'auditeur), un passe-haut qui écarte l'extrême
  grave ;
* son énergie se lit par blocs de 400 ms, recouverts aux trois quarts ;
* le niveau **intégré** — celui du morceau entier — écarte les blocs sous
  −70 LUFS (le silence), puis ceux qui sont 10 LU sous la moyenne des
  autres (les passages calmes ne font pas baisser le chiffre) ;
* le niveau **momentané** suit les 400 dernières millisecondes, le niveau
  **court** les trois dernières secondes ; la **plage** (EBU Tech 3342) dit
  l'écart entre les passages forts et les passages calmes.

La **crête vraie** est celle du son entre les échantillons, que le
convertisseur reconstruira : on la lit sur le signal suréchantillonné
quatre fois.

Un morceau entier ne se tient pas en mémoire pour être mesuré :
:class:`Integrator` donne les mêmes chiffres au fil du son, bloc par bloc,
et :class:`BandMeter` son spectre par tiers d'octave.

Les signaux se donnent en ``(n, 2)`` comme les fichiers, en ``(2, n)`` comme
les traitements, ou en une seule voie.
"""

from __future__ import annotations

import math
from collections import deque
from functools import lru_cache

import numpy as np

from . import mixdsp

__all__ = ["k_coefs", "k_weighted", "integrated", "momentary", "short_term",
           "loudness_range", "oversampled", "true_peak_db", "Meter",
           "Integrator", "BANDS", "BAND_FLOOR", "BandMeter", "band_spectrum",
           "ABSOLUTE_GATE", "RELATIVE_GATE"]

#: Les portes du niveau intégré : sous −70 LUFS un bloc ne compte pas ; ni
#: s'il est 10 LU sous la moyenne de ceux qui restent.
ABSOLUTE_GATE = -70.0
RELATIVE_GATE = -10.0
#: La porte relative de la plage (EBU Tech 3342), et ses deux centiles.
_RANGE_GATE = -20.0
_RANGE_LOW, _RANGE_HIGH = 10.0, 95.0
#: Fenêtres, en secondes : momentané, court ; un bloc tous les dixièmes.
_MOMENTARY, _SHORT, _HOP = 0.4, 3.0, 0.1
#: ``−0,691`` : la constante de la norme, qui fait lire −3,01 LUFS à un
#: sinus de 1 kHz à pleine échelle sur une voie.
_OFFSET = -0.691

_MINUS_INF = float("-inf")


def _channels(x) -> np.ndarray:
    """Le signal en ``(voies, n)``, d'où qu'il vienne."""
    a = np.asarray(x, dtype=np.float64)
    if a.ndim == 1:
        return a[None, :]
    if a.shape[1] <= 2 and a.shape[0] != 2:
        return a.T                      # (n, 2), (n, 1), (0, 2)
    if a.shape[0] <= 2:
        return a                        # (2, n)
    return a.T


@lru_cache(maxsize=4)
def k_coefs(sr: int = 44100) -> tuple[tuple, tuple]:
    """Les deux biquads de la pondération K à la fréquence ``sr`` —
    ``(plateau, passe-haut)``, chacun ``b0, b1, b2, a1, a2``. La norme ne
    les imprime que pour 48 kHz ; ils sont recalculés ici depuis les filtres
    analogiques qu'elle décrit, et redonnent ses nombres à 48 kHz."""
    # Le plateau : +4 dB au-dessus de 1 682 Hz.
    k = math.tan(math.pi * 1681.974450955533 / sr)
    vh = 10.0 ** (3.999843853973347 / 20.0)
    vb = vh ** 0.4996667741545416
    q = 0.7071752369554196
    a0 = 1.0 + k / q + k * k
    shelf = ((vh + vb * k / q + k * k) / a0, 2.0 * (k * k - vh) / a0,
             (vh - vb * k / q + k * k) / a0, 2.0 * (k * k - 1.0) / a0,
             (1.0 - k / q + k * k) / a0)
    # Le passe-haut : 38 Hz.
    k = math.tan(math.pi * 38.13547087602444 / sr)
    q = 0.5003270373238773
    a0 = 1.0 + k / q + k * k
    high = (1.0, -2.0, 1.0, 2.0 * (k * k - 1.0) / a0,
            (1.0 - k / q + k * k) / a0)
    return shelf, high


def _weighted(channels: np.ndarray, sr: int) -> np.ndarray:
    coefs = np.array(k_coefs(int(sr)), dtype=np.float64)
    state = np.zeros((channels.shape[0], 2, 2))
    return mixdsp.filter_block(channels, coefs, state)


def k_weighted(x, sr: int = 44100) -> np.ndarray:
    """Le signal passé par la pondération K, dans la forme où il est venu."""
    a = np.asarray(x, dtype=np.float64)
    channels = _channels(a)
    out = _weighted(channels, sr)
    if a.ndim == 1:
        return out[0]
    return out if channels is a else out.T


def _lufs(energy):
    """L'énergie pondérée, en LUFS ; ``-inf`` pour une énergie nulle."""
    energy = np.asarray(energy, dtype=np.float64)
    with np.errstate(divide="ignore"):
        return np.where(energy > 0.0,
                        _OFFSET + 10.0 * np.log10(np.maximum(energy, 1e-300)),
                        _MINUS_INF)


def _blocks(x, sr: int, window: float) -> np.ndarray:
    """L'énergie pondérée (toutes voies) de chaque fenêtre de ``window``
    secondes, une par dixième de seconde."""
    channels = _channels(x)
    n = channels.shape[1]
    size, hop = int(round(window * sr)), int(round(_HOP * sr))
    if n < size or size <= 0:
        return np.zeros(0)
    weighted = _weighted(channels, sr)
    total = np.concatenate([np.zeros((weighted.shape[0], 1)),
                            np.cumsum(weighted * weighted, axis=1)], axis=1)
    starts = np.arange(0, n - size + 1, hop)
    return ((total[:, starts + size] - total[:, starts]) / size).sum(axis=0)


def momentary(x, sr: int = 44100) -> np.ndarray:
    """Le niveau momentané (400 ms), un par dixième de seconde, en LUFS."""
    return _lufs(_blocks(x, sr, _MOMENTARY))


def short_term(x, sr: int = 44100) -> np.ndarray:
    """Le niveau court (3 s), un par dixième de seconde, en LUFS."""
    return _lufs(_blocks(x, sr, _SHORT))


def integrated(x, sr: int = 44100) -> float:
    """Le niveau intégré du signal entier, en LUFS — ``-inf`` pour du
    silence, ou pour moins de 400 ms de son."""
    return _gated(_blocks(x, sr, _MOMENTARY))


def _gated(energy: np.ndarray) -> float:
    """Le niveau intégré que donnent les énergies de fenêtres de 400 ms :
    les deux portes, puis la moyenne de ce qui reste."""
    kept = energy[_lufs(energy) > ABSOLUTE_GATE]
    if kept.size == 0:
        return _MINUS_INF
    gate = float(_lufs(kept.mean())) + RELATIVE_GATE
    kept = kept[_lufs(kept) > gate]
    if kept.size == 0:
        return _MINUS_INF
    return float(_lufs(kept.mean()))


def loudness_range(x, sr: int = 44100) -> float:
    """La plage du niveau (LRA), en LU : l'écart entre le dixième et le
    quatre-vingt-quinzième centile du niveau court, silences et passages
    très faibles écartés. 0 quand il n'y a rien à mesurer."""
    return _range(_blocks(x, sr, _SHORT))


def _range(energy: np.ndarray) -> float:
    """La plage que donnent les énergies de fenêtres de trois secondes."""
    kept = energy[_lufs(energy) > ABSOLUTE_GATE]
    if kept.size == 0:
        return 0.0
    gate = float(_lufs(kept.mean())) + _RANGE_GATE
    levels = _lufs(kept)
    levels = levels[levels > gate]
    if levels.size == 0:
        return 0.0
    low, high = np.percentile(levels, [_RANGE_LOW, _RANGE_HIGH])
    return float(high - low)


# --------------------------------------------------------------------------- #
# La crête vraie
# --------------------------------------------------------------------------- #

#: Demi-largeur du filtre d'interpolation, en échantillons : douze passages
#: par zéro de chaque côté.
_LOBES = 12


@lru_cache(maxsize=4)
def _kernels(factor: int) -> np.ndarray:
    """Les filtres qui donnent les points intermédiaires : un sinus
    cardinal fenêtré par décalage, ``(factor − 1, 2·_LOBES)``."""
    k = np.arange(-_LOBES + 1, _LOBES + 1, dtype=np.float64)
    rows = []
    for phase in range(1, factor):
        t = k - phase / float(factor)
        row = np.sinc(t) * np.cos(math.pi * t / (2.0 * _LOBES)) ** 2
        rows.append(row / row.sum())
    return np.array(rows)


def oversampled(x, factor: int = 4) -> np.ndarray:
    """Le signal suréchantillonné ``factor`` fois le long de son dernier
    axe : les échantillons d'origine y sont, les points intermédiaires
    entre eux."""
    a = np.asarray(x, dtype=np.float64)
    factor = max(1, int(factor))
    n = a.shape[-1]
    out = np.empty(a.shape[:-1] + (n * factor,))
    out[..., ::factor] = a
    if factor == 1 or n == 0:
        return out
    rows = a.reshape(-1, n)
    target = out.reshape(-1, n * factor)
    for index, row in enumerate(rows):
        padded = np.concatenate([np.zeros(_LOBES - 1), row,
                                 np.zeros(_LOBES)])
        for phase, kernel in enumerate(_kernels(factor), 1):
            target[index, phase::factor] = np.correlate(padded, kernel,
                                                        mode="valid")
    return out


def true_peak_db(x, sr: int = 44100) -> float:
    """La crête vraie du signal, en dBTP — ``-inf`` pour du silence."""
    channels = _channels(x)
    if channels.shape[1] == 0:
        return _MINUS_INF
    peak = float(np.max(np.abs(oversampled(channels, 4))))
    return 20.0 * math.log10(peak) if peak > 0.0 else _MINUS_INF


# --------------------------------------------------------------------------- #
# Le vumètre du moteur
# --------------------------------------------------------------------------- #

class Meter:
    """Le niveau momentané et le niveau court d'un son qui arrive bloc par
    bloc (``(2, n)``) — ceux que la console montre pendant l'écoute."""

    def __init__(self, sr: int = 44100) -> None:
        self._sr = int(sr)
        self._hop = int(round(_HOP * self._sr))
        self._coefs = np.array(k_coefs(self._sr), dtype=np.float64)
        self.reset()

    def reset(self) -> None:
        self._state = np.zeros((2, 2, 2))
        self._sum = 0.0             # l'énergie du dixième de seconde en cours
        self._count = 0
        self._tenths: deque = deque(maxlen=int(round(_SHORT / _HOP)))

    def feed(self, block) -> None:
        block = np.asarray(block, dtype=np.float64)
        if block.shape[-1] == 0:
            return
        weighted = mixdsp.filter_block(block, self._coefs, self._state)
        energy = (weighted * weighted).sum(axis=0)
        start = 0
        while start < energy.shape[0]:
            take = min(self._hop - self._count, energy.shape[0] - start)
            self._sum += float(energy[start:start + take].sum())
            self._count += take
            start += take
            if self._count == self._hop:
                self._tenths.append(self._sum / self._hop)
                self._sum, self._count = 0.0, 0

    def _level(self, tenths: int) -> float:
        recent = list(self._tenths)[-tenths:]
        if not recent:
            return _MINUS_INF
        level = float(_lufs(sum(recent) / len(recent)))
        # Sous la porte absolue c'est du silence — la queue d'un filtre
        # qui s'éteint se lirait « −561 LUFS ».
        return level if level > ABSOLUTE_GATE else _MINUS_INF

    def momentary(self) -> float:
        return self._level(int(round(_MOMENTARY / _HOP)))

    def short(self) -> float:
        return self._level(int(round(_SHORT / _HOP)))


# --------------------------------------------------------------------------- #
# Un morceau entier, au fil du son
# --------------------------------------------------------------------------- #

class Integrator:
    """Le niveau intégré, la plage et la crête vraie d'un son qui arrive
    bloc par bloc — un morceau entier, sans jamais le tenir en mémoire. Ses
    chiffres sont ceux de :func:`integrated`, :func:`loudness_range` et
    :func:`true_peak_db` sur le même son d'un seul tenant."""

    def __init__(self, sr: int = 44100) -> None:
        self._sr = int(sr)
        self._hop = int(round(_HOP * self._sr))
        self._coefs = np.array(k_coefs(self._sr), dtype=np.float64)
        self._state: np.ndarray | None = None
        self._sum, self._count = 0.0, 0
        #: L'énergie pondérée de chaque dixième de seconde.
        self._tenths: list[float] = []
        self._frames = 0
        self._peak = 0.0
        #: Les derniers échantillons, dont la crête attend la suite du son ;
        #: ``_cut`` : il y en avait d'autres avant eux.
        self._tail: np.ndarray | None = None
        self._cut = False

    def feed(self, block) -> None:
        """La suite du son, dans l'une des formes que le module accepte."""
        x = _channels(block)
        n = x.shape[1]
        if n == 0:
            return
        if self._state is None:
            self._state = np.zeros((x.shape[0], 2, 2))
            self._tail = np.zeros((x.shape[0], 0))
        self._frames += n
        weighted = mixdsp.filter_block(x, self._coefs, self._state)
        energy = (weighted * weighted).sum(axis=0)
        start = 0
        while start < n:
            take = min(self._hop - self._count, n - start)
            self._sum += float(energy[start:start + take].sum())
            self._count += take
            start += take
            if self._count == self._hop:
                self._tenths.append(self._sum / self._hop)
                self._sum, self._count = 0.0, 0
        # La crête vraie : un point entre deux échantillons se calcule avec
        # ses douze voisins de chaque côté — ceux de la fin du bloc
        # attendent donc le bloc suivant.
        chunk = np.concatenate([self._tail, x], axis=1)
        size = chunk.shape[1]
        if size < 2 * _LOBES:
            self._tail = chunk
            return
        first = _LOBES - 1 if self._cut else 0
        fine = oversampled(chunk, 4)
        self._peak = max(self._peak, float(np.max(np.abs(
            fine[:, 4 * first:4 * (size - _LOBES)]))))
        self._tail = chunk[:, size - (2 * _LOBES - 1):].copy()
        self._cut = True

    def seconds(self) -> float:
        """La durée du son reçu."""
        return self._frames / float(self._sr)

    def _windows(self, tenths: int) -> np.ndarray:
        """L'énergie de chaque fenêtre de ``tenths`` dixièmes de seconde,
        une par dixième — celles de :func:`_blocks`."""
        if len(self._tenths) < tenths:
            return np.zeros(0)
        return np.convolve(np.array(self._tenths),
                           np.full(tenths, 1.0 / tenths), mode="valid")

    def integrated(self) -> float:
        """Le niveau intégré, en LUFS — ``-inf`` tant qu'il n'y a pas
        400 ms de son."""
        return _gated(self._windows(int(round(_MOMENTARY / _HOP))))

    def loudness_range(self) -> float:
        """La plage du niveau, en LU."""
        return _range(self._windows(int(round(_SHORT / _HOP))))

    def section_levels(self, starts, end: int | None = None
                       ) -> tuple[float, ...]:
        """Le niveau court moyen de chaque section, en LUFS — ``starts`` :
        la trame où chacune commence, dans l'ordre ; la dernière va jusqu'à
        ``end`` (la fin du son reçu, à défaut). C'est la moyenne des niveaux
        courts (3 s) qui tiennent dans la section, comme :func:`short_term`
        sur la section seule ; une section de moins de trois secondes se lit
        d'une seule fenêtre, la section entière. Une fenêtre sous la porte
        absolue (−70 LUFS) est du silence — la traîne d'un filtre après la
        fin du son n'en est pas un niveau ; ``-inf`` si la section dure
        moins de 400 ms ou si rien n'y sonne."""
        tenths = np.array(self._tenths)
        short = int(round(_SHORT / _HOP))
        least = int(round(_MOMENTARY / _HOP))
        stop = self._frames if end is None else min(int(end), self._frames)
        bounds = [int(start) for start in starts] + [stop]
        out = []
        for start, finish in zip(bounds, bounds[1:]):
            first = -(-start // self._hop)
            last = min(finish // self._hop, tenths.size)
            if last - first >= short:
                windows = np.convolve(tenths[first:last],
                                      np.full(short, 1.0 / short),
                                      mode="valid")
            elif last - first >= least:
                windows = np.array([float(tenths[first:last].mean())])
            else:
                out.append(_MINUS_INF)
                continue
            levels = _lufs(windows)
            levels = levels[levels > ABSOLUTE_GATE]
            out.append(float(np.mean(levels)) if levels.size else _MINUS_INF)
        return tuple(out)

    def true_peak_db(self) -> float:
        """La crête vraie de ce qui est reçu, en dBTP : les derniers
        échantillons y comptent comme si le son finissait là."""
        peak = self._peak
        if self._tail is not None and self._tail.shape[1]:
            first = _LOBES - 1 if self._cut else 0
            peak = max(peak, float(np.max(np.abs(
                oversampled(self._tail, 4)[:, 4 * first:]))))
        return 20.0 * math.log10(peak) if peak > 0.0 else _MINUS_INF


# --------------------------------------------------------------------------- #
# Le spectre, par tiers d'octave
# --------------------------------------------------------------------------- #

#: Les centres des bandes : un tiers d'octave de l'une à l'autre, de 25 Hz à
#: 16 kHz.
BANDS = np.array([1000.0 * 2.0 ** (n / 3.0) for n in range(-16, 13)])
#: Ce qu'une bande lit quand rien n'y sonne.
BAND_FLOOR = -120.0


@lru_cache(maxsize=4)
def _band_weights(sr: int, size: int) -> np.ndarray:
    """La part de chaque point d'un spectre de ``size`` échantillons dans
    chaque bande, ``(bandes, points)`` : un tiers d'octave autour du centre,
    les points à cheval sur un bord comptés au prorata."""
    width = sr / float(size)
    centres = np.arange(size // 2 + 1) * width
    low, high = centres - width / 2.0, centres + width / 2.0
    weights = np.zeros((BANDS.size, centres.size))
    for row, centre in enumerate(BANDS):
        start = centre / 2.0 ** (1.0 / 6.0)
        stop = centre * 2.0 ** (1.0 / 6.0)
        weights[row] = np.clip(np.minimum(high, stop)
                               - np.maximum(low, start), 0.0, None) / width
    return weights


class BandMeter:
    """La puissance moyenne d'un son dans chaque tiers d'octave
    (:data:`BANDS`), en dB : un sinus de pleine échelle y lit −3 dB dans sa
    bande, un bruit rose la même valeur dans toutes. Le son arrive bloc par
    bloc ; ses voies sont moyennées."""

    #: La fenêtre d'analyse : 0,74 s à 44,1 kHz — quatre points de mesure
    #: dans la bande de 25 Hz. Les fenêtres se recouvrent de moitié.
    SIZE = 32768

    def __init__(self, sr: int = 44100) -> None:
        self._sr = int(sr)
        self._window = np.hanning(self.SIZE)
        self._buffer: np.ndarray | None = None
        self._power = np.zeros(self.SIZE // 2 + 1)
        self._frames = 0

    def feed(self, block) -> None:
        """La suite du son, dans l'une des formes que le module accepte."""
        x = _channels(block)
        if x.shape[1] == 0:
            return
        self._buffer = x.copy() if self._buffer is None \
            else np.concatenate([self._buffer, x], axis=1)
        while self._buffer.shape[1] >= self.SIZE:
            self._power += self._spectrum(self._buffer[:, :self.SIZE],
                                          self._window)
            self._frames += 1
            self._buffer = self._buffer[:, self.SIZE // 2:]

    def _spectrum(self, frame: np.ndarray, window: np.ndarray) -> np.ndarray:
        """La puissance de chaque point du spectre d'une fenêtre, voies
        moyennées — leur somme est la puissance moyenne du son."""
        spectrum = np.fft.rfft(frame * window, n=self.SIZE, axis=1)
        power = (spectrum.real ** 2 + spectrum.imag ** 2).mean(axis=0)
        return power * (2.0 / (self.SIZE * float(np.sum(window ** 2))))

    def bands(self) -> np.ndarray:
        """Le niveau de chaque bande, en dB — :data:`BAND_FLOOR` là où rien
        ne sonne."""
        if self._frames:
            power = self._power / self._frames
        elif self._buffer is not None and self._buffer.shape[1] > 1:
            # Un son plus court que la fenêtre : la sienne, à sa longueur.
            power = self._spectrum(self._buffer,
                                   np.hanning(self._buffer.shape[1]))
        else:
            return np.full(BANDS.shape, BAND_FLOOR)
        levels = _band_weights(self._sr, self.SIZE) @ power
        return np.maximum(10.0 * np.log10(np.maximum(levels, 1e-30)),
                          BAND_FLOOR)


def band_spectrum(audio, sr: int = 44100) -> np.ndarray:
    """Le niveau de ``audio`` dans chaque tiers d'octave (:data:`BANDS`),
    en dB."""
    meter = BandMeter(sr)
    meter.feed(audio)
    return meter.bands()
