# -*- coding: utf-8 -*-
"""Ce que le guide mesure d'un mélange.

Le guide ne juge pas un mixage à l'oreille : il le mesure, puis compare ce
qu'il lit à ce qu'on attend d'un mélange équilibré (:mod:`.guide.mixing`).
Ce module ne fait que mesurer, sur un passage — la section la plus pleine,
là où tout joue :

* **chaque piste, après sa tranche** (égaliseur, compression, pompe, niveau,
  place) : son niveau quand elle joue, sa crête et son facteur de crête, son
  spectre par tiers d'octave, la part de son énergie dans le grave, sa
  largeur et le rapport de phase entre ses deux voies — son niveau seul se
  lit **avant sa pompe** : c'est celui de ses notes, que le guide compare
  à celui des autres pistes, pas le mouvement qu'on a posé dessus ;
* **le mélange** : sa crête à la marge de la sortie, puis après la sortie
  du Deluge — de quoi dire qu'il sature la machine — et le **grave que deux
  pistes se disputent** : fortes en même temps, dans la même bande.

Les pistes passent par le moteur (:class:`.mixer.Engine`), qui laisse voir
ce qu'il mélange : c'est le son même de l'écoute qui est mesuré, pas un
second calcul.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import loudness, mixer

__all__ = ["BANDS", "band_spectrum", "TrackMeasure", "MixMeasure", "measure",
           "LOW_HZ", "OVERLAP_BAND", "OVERLAP_GAP_DB", "OVERLAP_NEAR_PEAK_DB"]

SR = mixer.SR

#: Les centres des tiers d'octave, de 25 Hz à 16 kHz, et le spectre d'un son
#: dans ces bandes — ceux du niveau (:mod:`.loudness`), que la mesure du
#: morceau entier emploie aussi.
BANDS = loudness.BANDS
band_spectrum = loudness.band_spectrum

#: Sous cette fréquence, c'est le grave d'une piste (:attr:`TrackMeasure.low`).
LOW_HZ = 120.0
#: La bande que la grosse caisse et la basse se disputent, en hertz.
OVERLAP_BAND = (40.0, 120.0)
#: Deux pistes se recouvrent quand leur grave est, **au même instant**, à
#: moins de ``OVERLAP_GAP_DB`` l'une de l'autre, chacune à moins de
#: ``OVERLAP_NEAR_PEAK_DB`` de son niveau fort. Six décibels, pas douze : la
#: queue d'une grosse caisse, douze décibels sous le coup, n'est pas un
#: coup — c'est là que la basse revient quand on la fait pomper. Mesuré sur
#: les 66 morceaux que l'application compose : à douze, la pompe à fond
#: laissait le grave « disputé » dans 44 d'entre eux.
OVERLAP_GAP_DB = 6.0
OVERLAP_NEAR_PEAK_DB = 6.0
#: Le niveau fort du grave d'une piste : celui que neuf de ses instants sur
#: dix ne dépassent pas, parmi ceux où elle sonne — à moins de 30 dB de son
#: plus fort. Pas sa crête : une note accentuée ne fait pas de toutes les
#: autres des notes faibles.
_LOUD_PERCENT = 90.0
_SOUNDING_DB = 30.0
#: Un grave qui ne compte pas : à plus de 18 dB sous le plus fort du mélange,
#: ou sous −60 dB — il ne dispute rien à personne.
_OVERLAP_MATTERS_DB = 18.0
_OVERLAP_FLOOR_DB = -60.0
#: Le grave se lit dans une fenêtre d'un vingtième de seconde, qui glisse
#: d'un quart de sa longueur (12,5 ms). Par tranches fixes d'un dixième de
#: seconde, la basse encore forte juste avant un coup et le coup lui-même
#: tombaient dans la même tranche : la pompe la mieux réglée laissait le
#: grave « disputé ».
_LOW_BLOCK = SR // 20
_LOW_HOP = _LOW_BLOCK // 4
#: Une dispute ne compte que si elle dure : 50 ms d'un seul tenant (quatre
#: pas de la fenêtre) — au tout début d'un coup, une basse qui pompe et la
#: grosse caisse se croisent le temps de deux ou trois —, et trois dixièmes
#: de seconde en tout.
_RUN_HOPS = 4
_OVERLAP_HOPS = 24
#: La plus grande baisse essayée pour lever un recouvrement, en dB.
_NEED_MAX_DB = 24
#: Le dixième de seconde, en trames.
_TENTH = SR // 10
#: Le niveau d'une piste « quand elle joue » : la médiane de ses fenêtres à
#: moins de 3 LU de la plus forte — à 10 LU, une piste qui joue quatre
#: secondes sur seize se lisait 1,3 dB trop bas, ses fenêtres à cheval sur
#: le silence comptant autant que les pleines ; son facteur de crête, sur
#: les dixièmes de seconde à moins de 40 dB du plus fort.
_PLAYING_LU = 3.0
_PLAYING_DB = 40.0
#: En dessous, une piste ne sonne pas : rien à mesurer.
_SILENT = 1e-6


@dataclass
class TrackMeasure:
    """Ce que le guide lit d'une piste, après sa tranche."""

    uid: int
    #: Son niveau quand elle joue, en LUFS : la médiane du niveau court —
    #: lu sans sa pompe.
    level: float = mixer.FLOOR
    #: Sa crête, en dBFS, et son facteur de crête, en dB.
    peak: float = mixer.FLOOR
    crest: float = 0.0
    #: Son niveau dans chaque tiers d'octave (:data:`BANDS`), en dB.
    spectrum: np.ndarray = field(default_factory=lambda: np.zeros(0),
                                 compare=False)
    #: La part de son énergie sous :data:`LOW_HZ`, de 0 à 1.
    low: float = 0.0
    #: Sa largeur — la part de son énergie qui n'est pas au centre : 0 pour
    #: une piste mono, 0,5 pour deux voies sans rapport, 1 hors phase — et
    #: le rapport de phase entre ses voies, de −1 à +1.
    width: float = 0.0
    correlation: float = 0.0
    #: Ce que son son envoie déjà de lui-même à la réverbération, de 0 à 1 :
    #: l'appelant le sait (c'est un réglage du son), la mesure le porte.
    wet: float = 0.0


@dataclass
class MixMeasure:
    """Ce que le guide lit d'un passage du mélange."""

    #: Chaque piste qui sonne, par son numéro.
    tracks: dict = field(default_factory=dict)
    #: La crête du mélange à la marge de la sortie, et après la sortie du
    #: Deluge — la même quand elle est éteinte —, en dBFS.
    sum_peak: float = mixer.FLOOR
    machine_peak: float = mixer.FLOOR
    #: Le grave disputé : ``(piste, piste, de tant de hertz, à tant, écart
    #: de niveau en dB)`` — ou rien.
    overlap: tuple | None = None
    #: De combien de décibels la seconde piste du recouvrement doit baisser
    #: dans cette bande pour qu'il cesse — ce qui règle la pompe ou le
    #: passe-haut que le guide propose ; 0 sans recouvrement.
    overlap_need: float = 0.0
    #: La piste dont le grave commande la pompe, s'il y en a une.
    source: int | None = None
    #: Le passage mesuré : sa section, sa durée en mesures.
    section: int = -1
    bars: int = 0


def _db(amplitude: float) -> float:
    return 20.0 * math.log10(amplitude) if amplitude > _SILENT \
        else mixer.FLOOR


def _level(audio: np.ndarray) -> float:
    """Le niveau de la piste quand elle joue, en LUFS : la médiane de son
    niveau court (trois secondes) sur les fenêtres où elle est à moins de
    3 LU de son plus fort — un passage plus bref se lit sur le niveau
    momentané, ou d'un seul tenant."""
    for windows in (loudness.short_term, loudness.momentary):
        levels = windows(audio, SR)
        levels = levels[np.isfinite(levels)]
        if levels.size:
            kept = levels[levels > float(levels.max()) - _PLAYING_LU]
            return float(np.median(kept))
    weighted = loudness.k_weighted(audio, SR)
    energy = float(np.mean(np.square(weighted), axis=1).sum())
    return -0.691 + 10.0 * math.log10(energy) if energy > 0.0 \
        else mixer.FLOOR


def _crest(audio: np.ndarray, peak: float) -> float:
    """Le facteur de crête : la crête sur le niveau moyen des dixièmes de
    seconde où la piste joue."""
    count = audio.shape[1] // _TENTH
    if count:
        power = np.mean(np.square(audio[:, :count * _TENTH]).reshape(
            2, count, _TENTH), axis=(0, 2))
        power = power[power > float(power.max()) * 10.0 ** (-_PLAYING_DB
                                                            / 10.0)]
        mean = float(power.mean()) if power.size else 0.0
    else:
        mean = float(np.mean(np.square(audio)))
    return _db(peak) - 10.0 * math.log10(mean) if mean > 0.0 else 0.0


def _low_share(audio: np.ndarray) -> float:
    """La part de l'énergie sous :data:`LOW_HZ`. La transformée se fait
    sur une longueur en puissance de deux, le son complété de silence : la
    répartition de l'énergie n'en bouge pas, et le calcul va six fois plus
    vite que sur les 672 000 points d'une section de huit mesures."""
    size = 1 << max(1, int(audio.shape[1]) - 1).bit_length()
    power = np.square(np.abs(np.fft.rfft(audio, n=size, axis=1))).sum(axis=0)
    total = float(power.sum())
    if total <= 0.0:
        return 0.0
    edge = int(math.ceil(LOW_HZ * size / SR))
    return float(power[:edge].sum()) / total


def _stereo(audio: np.ndarray) -> tuple[float, float]:
    """``(largeur, rapport de phase)`` des deux voies."""
    left, right = audio[0], audio[1]
    mid = float(np.sum(np.square(left + right)))
    side = float(np.sum(np.square(left - right)))
    width = side / (mid + side) if mid + side > 0.0 else 0.0
    powers = float(np.sum(np.square(left))) * float(np.sum(np.square(right)))
    correlation = float(np.sum(left * right)) / math.sqrt(powers) \
        if powers > 0.0 else 0.0
    return width, max(-1.0, min(1.0, correlation))


def _track(uid: int, audio: np.ndarray, wet: float,
           pump_db: float = 0.0) -> TrackMeasure | None:
    """Les mesures d'une piste — ``(2, n)``, après sa tranche ; ``None`` si
    elle ne sonne pas. ``pump_db`` : ce que sa pompe lui retire, rendu au
    niveau — qui se lit avant elle. Mesuré sur les morceaux que
    l'application compose : lu après la pompe, le niveau d'une basse
    tombait de cinq décibels, « l'équilibre » la remontait, et le grave se
    disputait de nouveau."""
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak <= _SILENT:
        return None
    width, correlation = _stereo(audio)
    return TrackMeasure(
        uid=int(uid), level=_level(audio) + float(pump_db),
        peak=_db(peak),
        crest=_crest(audio, peak), spectrum=band_spectrum(audio),
        low=_low_share(audio), width=width, correlation=correlation,
        wet=float(wet))


def _pump_db(pumped, unpumped) -> float:
    """Ce que la pompe retire au niveau d'une piste brute — ``(n, 2)``,
    avec et sans elle : la console règle l'une comme l'autre, l'écart reste
    celui des pistes brutes."""
    if unpumped is None:
        return 0.0
    before = _level(np.asarray(unpumped, dtype=np.float64).T)
    after = _level(np.asarray(pumped, dtype=np.float64).T)
    return before - after if min(before, after) > mixer.FLOOR else 0.0


def _low_blocks(audio: np.ndarray) -> np.ndarray:
    """Le niveau de la piste dans :data:`OVERLAP_BAND`, instant par instant
    — une fenêtre d'un vingtième de seconde qui glisse de 12,5 ms —, en dB
    (un sinus de pleine échelle y lit −3). Seules les raies de la bande sont
    calculées, par paquets de fenêtres : la mémoire reste petite."""
    count = (audio.shape[1] - _LOW_BLOCK) // _LOW_HOP + 1
    if count <= 0:
        return np.zeros(0)
    window = np.hanning(_LOW_BLOCK)
    width = SR / float(_LOW_BLOCK)
    first = int(round(OVERLAP_BAND[0] / width))
    last = int(round(OVERLAP_BAND[1] / width))
    phase = 2.0 * math.pi * np.outer(np.arange(_LOW_BLOCK),
                                     np.arange(first, last + 1)) / _LOW_BLOCK
    cosines = window[:, None] * np.cos(phase)
    sines = window[:, None] * np.sin(phase)
    views = np.lib.stride_tricks.sliding_window_view(
        audio, _LOW_BLOCK, axis=1)[:, ::_LOW_HOP]
    power = np.empty(count)
    for start in range(0, count, 256):
        piece = np.ascontiguousarray(views[:, start:start + 256])
        power[start:start + 256] = (np.square(piece @ cosines)
                                    + np.square(piece @ sines)) \
            .sum(axis=2).mean(axis=0)
    power *= 2.0 / (_LOW_BLOCK * float(np.sum(window ** 2)))
    return 10.0 * np.log10(np.maximum(power, 1e-30))


def _common_band(first: np.ndarray, second: np.ndarray) -> tuple[float, float]:
    """Les hertz que deux spectres ont en commun dans le grave : les tiers
    d'octave où le plus faible des deux est à moins de 6 dB de son plus
    fort."""
    edge = 2.0 ** (1.0 / 6.0)
    inside = np.nonzero((BANDS * edge > OVERLAP_BAND[0])
                        & (BANDS / edge < OVERLAP_BAND[1]))[0]
    common = np.minimum(first, second)[inside]
    kept = inside[common > float(common.max()) - OVERLAP_GAP_DB]
    return (round(float(BANDS[kept[0]] / edge), 1),
            round(float(BANDS[kept[-1]] * edge), 1))


#: Qui passe d'abord dans le couple d'un recouvrement : la batterie, puis la
#: basse, puis les autres.
_ROLE_ORDER = {"Batterie": 0, "Basse": 1}


def _loud(series: np.ndarray) -> float:
    """Le niveau fort d'une piste dans le grave (:data:`_LOUD_PERCENT`)."""
    sounding = series[series > float(series.max()) - _SOUNDING_DB]
    return float(np.percentile(sounding, _LOUD_PERCENT))


def _strong(lows: dict, peaks: dict) -> dict:
    """Pour chaque piste dont le grave compte, les instants où il est
    fort : près de son niveau fort (``peaks``), et pas infime à côté du
    plus fort du mélange."""
    floor = max(_OVERLAP_FLOOR_DB, max(peaks.values()) - _OVERLAP_MATTERS_DB)
    return {uid: lows[uid] >= max(floor, peak - OVERLAP_NEAR_PEAK_DB)
            for uid, peak in peaks.items() if peak >= floor}


def _lasting(mask: np.ndarray) -> np.ndarray:
    """``mask`` réduit à ses suites d'au moins :data:`_RUN_HOPS` instants :
    ce qui dure, pas ce qui se croise."""
    kept = np.zeros_like(mask)
    edges = np.flatnonzero(np.diff(np.concatenate(
        ([False], mask, [False])).astype(np.int8)))
    for start, stop in zip(edges[::2], edges[1::2]):
        if stop - start >= _RUN_HOPS:
            kept[start:stop] = True
    return kept


def _disputed(lows: dict, strong: dict, a: int, b: int
              ) -> np.ndarray | None:
    """Les instants où ``a`` et ``b`` se disputent le grave — fortes toutes
    deux, à moins de 6 dB l'une de l'autre, et cela 50 ms durant au
    moins — ; ``None`` quand ils ne font pas trois dixièmes de seconde en
    tout."""
    close = _lasting(strong[a] & strong[b]
                     & (np.abs(lows[a] - lows[b]) < OVERLAP_GAP_DB))
    return close if int(close.sum()) >= _OVERLAP_HOPS else None


def _need(lows: dict, peaks: dict, a: int, b: int) -> float:
    """De combien de décibels baisser ``b`` dans la bande pour que ``a`` et
    ``b`` ne se recouvrent plus : la baisse est essayée décibel par
    décibel, sur les mêmes instants."""
    for less in range(1, _NEED_MAX_DB):
        lowered, lower_peaks = dict(lows), dict(peaks)
        lowered[b] = lows[b] - less
        lower_peaks[b] = peaks[b] - less
        strong = _strong(lowered, lower_peaks)
        if b not in strong or _disputed(lowered, strong, a, b) is None:
            return float(less)
    return float(_NEED_MAX_DB)


def _overlap(lows: dict, tracks: dict, roles: dict) -> tuple:
    """Le couple de pistes qui se dispute le grave le plus longtemps, et ce
    qu'il faut retirer à la seconde : ``(recouvrement, baisse)`` —
    ``(None, 0.0)`` quand rien ne se dispute."""
    peaks = {uid: _loud(series) for uid, series in lows.items()
             if series.size}
    if len(peaks) < 2:
        return None, 0.0
    strong = _strong(lows, peaks)
    order = sorted(strong, key=lambda uid: (
        _ROLE_ORDER.get((roles or {}).get(uid, ""), 2), uid))
    best = None
    for rank, a in enumerate(order):
        for b in order[rank + 1:]:
            close = _disputed(lows, strong, a, b)
            if close is not None and (best is None
                                      or int(close.sum()) > best[0]):
                best = (int(close.sum()), a, b, float(np.median(
                    np.abs(lows[a] - lows[b])[close])))
    if best is None:
        return None, 0.0
    _count, a, b, gap = best
    low, high = _common_band(tracks[a].spectrum, tracks[b].spectrum)
    return (a, b, low, high, round(gap, 2)), _need(lows, peaks, a, b)


def measure(tracks: dict, mix: mixer.Mix, bpm: float, roles: dict,
            audible=None, source: int | None = None, wet: dict | None = None,
            section: int = -1, bars: int = 0, should_stop=None,
            unducked: dict | None = None) -> MixMeasure | None:
    """Mesure un passage du mélange : ``tracks`` — ses pistes brutes,
    ``{uid: (n, 2)}`` (:func:`.atelier.raw_tracks`) —, passées par la
    console ``mix`` comme à l'écoute.

    ``roles`` : la partie de chaque piste (« Batterie », « Basse »…) — le
    couple d'un recouvrement se nomme batterie d'abord. ``audible`` : les
    pistes qui s'entendent (``None`` : toutes) ; ``source`` : celle qui
    commande la pompe. ``wet`` : ce que le son de chaque piste envoie déjà
    à la réverbération ; ``section``, ``bars`` : le passage, que la mesure
    garde. Seule la durée des pistes est mesurée : la queue des retours n'en
    est pas.

    ``unducked`` : les pistes qui pompent, rendues sans leur pompe
    (:func:`.atelier.unpumped_tracks`) — le niveau d'une piste se lit avant
    sa pompe ; sa crête, son grave, ce qu'elle dispute, tels qu'on les
    entend.

    ``should_stop`` : consulté à chaque tranche de calcul ; vrai, la mesure
    s'arrête et rend ``None``."""
    frames = max((int(audio.shape[0]) for audio in tracks.values()),
                 default=0)
    engine = mixer.Engine()
    engine.load(tracks, frames, False, bpm)
    engine.set_mix(mix, audible, source)
    engine.taps = {}
    read = 0
    while read < frames:
        if should_stop is not None and should_stop():
            return None
        block = engine.read(engine.BLOCK)
        if block is None:
            break
        read += block.shape[0]

    def seen(key) -> np.ndarray | None:
        blocks = engine.taps.get(key)
        return np.concatenate(blocks, axis=1)[:, :frames] if blocks else None

    out = MixMeasure(section=int(section), bars=int(bars),
                     source=None if source is None else int(source))
    total = seen("sum")
    if total is not None and total.size:
        out.sum_peak = _db(float(np.max(np.abs(total))))
    machine = seen("machine")
    out.machine_peak = _db(float(np.max(np.abs(machine)))) \
        if machine is not None and machine.size else out.sum_peak
    lows = {}
    for uid in tracks:
        audio = seen(uid)
        if audio is None:
            continue
        measured = _track(uid, audio, (wet or {}).get(uid, 0.0),
                          _pump_db(tracks[uid], (unducked or {}).get(uid)))
        if measured is None:
            continue
        out.tracks[uid] = measured
        lows[uid] = _low_blocks(audio)
    out.overlap, out.overlap_need = _overlap(lows, out.tracks, roles)
    return out
