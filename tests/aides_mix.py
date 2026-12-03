# -*- coding: utf-8 -*-
"""Des pistes d'essai pour le guide du mixage : sinus, bruits filtrés,
coups de grosse caisse — de quoi savoir d'avance ce qu'une mesure doit
rendre (:mod:`tests.test_mixguide`).

Toutes sont des pistes comme le moteur les reçoit : ``(n, 2)`` en flottants
de 32 bits, à 44,1 kHz.

S'importe après le bac à sable des tests (``NOCTILUCA_CONFIG``) : la pompe
d'essai calcule avec :mod:`delugeapp.core.dsp`.
"""

from __future__ import annotations

import math

import numpy as np

from delugeapp.core import dsp, mixdsp

SR = 44100


def _piste(gauche: np.ndarray, droite: np.ndarray) -> np.ndarray:
    return np.stack([gauche, droite], axis=1).astype(np.float32)


def silence(secondes: float = 4.0) -> np.ndarray:
    return np.zeros((int(secondes * SR), 2), dtype=np.float32)


def sinus(frequence: float, secondes: float = 4.0, amplitude: float = 0.25,
          gauche: float = 1.0, droite: float = 1.0) -> np.ndarray:
    """Un sinus, le même sur les deux voies — ``gauche`` et ``droite`` le
    pèsent, ou le retournent (−1)."""
    t = np.arange(int(secondes * SR)) / SR
    voie = amplitude * np.sin(2.0 * math.pi * frequence * t)
    return _piste(voie * gauche, voie * droite)


def _rose(n: int, hasard) -> np.ndarray:
    spectre = np.fft.rfft(hasard.standard_normal(n))
    frequences = np.fft.rfftfreq(n, 1.0 / SR)
    spectre[1:] /= np.sqrt(frequences[1:])
    spectre[0] = 0.0
    voie = np.fft.irfft(spectre, n)
    return voie / float(np.max(np.abs(voie)))


def bruit_rose(secondes: float = 8.0, amplitude: float = 0.25,
               graine: int = 5, mono: bool = False) -> np.ndarray:
    """Un bruit rose — autant de puissance dans chaque octave —, dont la
    crête est à ``amplitude`` ; deux voies indépendantes, ou la même
    (``mono``)."""
    n = int(secondes * SR)
    hasard = np.random.default_rng(graine)
    gauche = _rose(n, hasard) * amplitude
    droite = gauche if mono else _rose(n, hasard) * amplitude
    return _piste(gauche, droite)


def bruit_bande(grave: float, aigu: float, secondes: float = 4.0,
                amplitude: float = 0.25, graine: int = 1) -> np.ndarray:
    """Un bruit qui ne sonne qu'entre ``grave`` et ``aigu`` hertz, le même
    sur les deux voies."""
    n = int(secondes * SR)
    spectre = np.fft.rfft(np.random.default_rng(graine).standard_normal(n))
    frequences = np.fft.rfftfreq(n, 1.0 / SR)
    spectre[(frequences < grave) | (frequences > aigu)] = 0.0
    voie = np.fft.irfft(spectre, n)
    voie *= amplitude / float(np.max(np.abs(voie)))
    return _piste(voie, voie)


def coups(frequence: float = 55.0, secondes: float = 4.0, bpm: float = 120.0,
          amplitude: float = 0.5, decalage: float = 0.0,
          duree: float = 0.2) -> np.ndarray:
    """Une grosse caisse d'essai : à chaque temps — ``decalage`` temps plus
    tard —, un sinus grave de ``duree`` secondes qui s'éteint. Entre deux
    coups : rien du tout."""
    n = int(secondes * SR)
    voie = np.zeros(n)
    temps = 60.0 / bpm
    longueur = int(duree * SR)
    t = np.arange(longueur) / SR
    coup = amplitude * np.sin(2.0 * math.pi * frequence * t) \
        * np.linspace(1.0, 0.0, longueur) ** 2
    depart = decalage * temps
    while depart < secondes:
        debut = int(round(depart * SR))
        fin = min(n, debut + longueur)
        voie[debut:fin] += coup[:fin - debut]
        depart += temps
    return _piste(voie, voie)


def puis(*morceaux: np.ndarray) -> np.ndarray:
    """Des pistes mises bout à bout."""
    return np.concatenate(morceaux).astype(np.float32)


# --------------------------------------------------------------------------- #
# La pompe d'essai
# --------------------------------------------------------------------------- #
#
# Ces pistes sont de synthèse : la pompe du Deluge, qui vit dans le calcul
# d'un son, ne peut pas s'y poser. La voici en double — celle de la console
# du chantier 2, qui suivait le grave de la batterie : baissée de toute sa
# profondeur quand la clé est 18 dB au-dessus de son plancher, de rien
# dessous, une attaque de 2 ms et la relâche qu'on lui donne.

#: Le grave qui commande la pompe : sous 150 Hz, 24 dB par octave.
CLE_HZ = 150.0
POMPE_ATTAQUE_MS = 2.0
POMPE_PLAGE_DB = 18.0


def cle_grave(x: np.ndarray) -> np.ndarray:
    """Le grave d'un signal ``(2, n)`` : la clé de la pompe."""
    filtre = np.array([mixdsp._low_pass(CLE_HZ, 0.5412),
                       mixdsp._low_pass(CLE_HZ, 1.3066)], dtype=np.float64)
    return mixdsp.filter_block(x, filtre, mixdsp.new_state(2))


@dsp._Boucle
def _boucle_pompe(xl, xr, kl, kr, profondeur, plancher, attaque, relache,
                  etat, sortie_g, sortie_d):
    """La pompe, échantillon par échantillon ; ``etat[0]`` : la réduction
    en cours, en dB."""
    env = etat[0]
    for i in range(len(xl)):
        a = abs(kl[i])
        b = abs(kr[i])
        niveau = a if a > b else b
        part = 0.0
        if niveau > 1e-9:
            part = (20.0 * math.log10(niveau) - plancher) / 18.0
            if part < 0.0:
                part = 0.0
            elif part > 1.0:
                part = 1.0
        cible = profondeur * part
        if cible > env:
            env = cible + attaque * (env - cible)
        else:
            env = cible + relache * (env - cible)
        if env < 1e-9:
            env = 0.0
        gain = math.pow(10.0, -env / 20.0)
        sortie_g[i] = xl[i] * gain
        sortie_d[i] = xr[i] * gain
    etat[0] = env


def pompe(x: np.ndarray, cle: np.ndarray, profondeur_db: float,
          plancher_db: float, relache_ms: float) -> np.ndarray:
    """``x`` — ``(2, n)`` — baissé à chaque coup de ``cle``
    (:func:`cle_grave`)."""
    x = np.asarray(x, dtype=np.float64)
    cle = np.asarray(cle, dtype=np.float64)
    n = x.shape[-1]
    sortie = np.empty_like(x)
    if n == 0:
        return sortie
    reglages = (max(0.0, float(profondeur_db)), float(plancher_db),
                mixdsp._smoothing(POMPE_ATTAQUE_MS),
                mixdsp._smoothing(relache_ms))
    if dsp.compiled():
        _boucle_pompe(np.ascontiguousarray(x[0]), np.ascontiguousarray(x[1]),
                      np.ascontiguousarray(cle[0]),
                      np.ascontiguousarray(cle[1]), *reglages, np.zeros(1),
                      sortie[0], sortie[1])
    else:
        gauche, droite = dsp._out(n), dsp._out(n)
        _boucle_pompe(x[0].tolist(), x[1].tolist(), cle[0].tolist(),
                      cle[1].tolist(), *reglages, [0.0], gauche, droite)
        sortie[0], sortie[1] = dsp._result(gauche), dsp._result(droite)
    return sortie


def bruit_pente(pente: float, secondes: float = 8.0, amplitude: float = 0.25,
                graine: int = 7) -> np.ndarray:
    """Un bruit dont le spectre par tiers d'octave descend de ``pente`` dB
    par décade (0 : un bruit rose), le même sur les deux voies."""
    n = int(secondes * SR)
    spectre = np.fft.rfft(np.random.default_rng(graine).standard_normal(n))
    frequences = np.fft.rfftfreq(n, 1.0 / SR)
    spectre[1:] *= frequences[1:] ** (pente / 20.0 - 0.5)
    spectre[0] = 0.0
    voie = np.fft.irfft(spectre, n)
    voie *= amplitude / float(np.max(np.abs(voie)))
    return _piste(voie, voie)
