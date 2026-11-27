# -*- coding: utf-8 -*-
"""Des pistes d'essai pour le guide du mixage : sinus, bruits filtrés,
coups de grosse caisse — de quoi savoir d'avance ce qu'une mesure doit
rendre (:mod:`tests.test_mixguide`).

Toutes sont des pistes comme le moteur les reçoit : ``(n, 2)`` en flottants
de 32 bits, à 44,1 kHz.
"""

from __future__ import annotations

import math

import numpy as np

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
