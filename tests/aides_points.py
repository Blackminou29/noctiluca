# -*- coding: utf-8 -*-
"""Fabriques pour les points du guide au mixage et au mastering : un projet
d'essai, et des mesures **écrites à la main** — de quoi poser un défaut
précis devant le guide sans rendre un son.

Elles servent aux essais du guide (:mod:`tests.test_mixguide`) comme à ceux
de l'écran (:mod:`tests.test_ui`).

Pas un module de tests : chaque fichier l'importe par son nom.
"""

from __future__ import annotations

import math

import numpy as np

from aides_guide import notes, projet        # pose le bac à sable d'abord

from delugeapp.core import atelier, loudness, mixanalysis, mixer   # noqa: E402

#: Où un mélange sans histoire pose chaque partie, en dB sous la batterie :
#: le milieu de la fenêtre de son rôle.
PLACES = {"Basse": -3.0, "Accords": -9.0, "Arpège": -9.0, "Mélodie": -5.5}


def morceau(*parties) -> atelier.Project:
    """Un projet d'une section, une piste par partie nommée — leurs numéros
    vont de 1 en 1, dans l'ordre. Sa console est au neutre, la sortie du
    Deluge éteinte."""
    p = projet([(partie, 1, {"KICK": [0, 4, 8, 12]} if partie == "Batterie"
                 else notes((0, 4, 48), (8, 4, 55))) for partie in parties])
    p.mix.master.machine = False
    return p


def spectre(niveaux: dict) -> np.ndarray:
    """Un spectre par tiers d'octave : ``niveaux`` — fréquence -> dB — dans
    les bandes les plus proches, −80 dB ailleurs."""
    out = np.full(len(mixanalysis.BANDS), -80.0)
    for frequence, niveau in niveaux.items():
        out[int(np.argmin(np.abs(mixanalysis.BANDS - frequence)))] = niveau
    return out


def lue(p, pistes=None, **champs) -> mixanalysis.MixMeasure:
    """Une mesure écrite à la main : chaque piste de ``p`` à sa place, mono,
    sans grave, un peu de réverbération dans son son ; la crête du mélange
    à −6 dBFS. ``pistes`` — numéro -> champs — et ``champs`` la corrigent."""
    out = mixanalysis.MixMeasure(sum_peak=-6.0, machine_peak=-6.0,
                                 section=0, bars=2)
    for piste in p.tracks:
        ecart = 0.0 if piste.is_drums else PLACES[piste.part]
        valeurs = dict(uid=piste.uid, level=-20.0 + ecart, peak=-8.0,
                       crest=12.0, spectrum=np.full(29, -40.0), low=0.0,
                       width=0.0, correlation=1.0, wet=0.1)
        valeurs.update((pistes or {}).get(piste.uid, {}))
        out.tracks[piste.uid] = mixanalysis.TrackMeasure(**valeurs)
    for champ, valeur in champs.items():
        setattr(out, champ, valeur)
    return out


def entier(pente: float = -5.0, niveau: float = -14.0, limiteur: float = 0.5,
           plage: float = 6.0, **entree) -> mixer.SongMeasure:
    """Un morceau entier mesuré, écrit à la main : son spectre descend de
    ``pente`` dB par décade, à l'entrée du master du fichier comme à sa
    sortie. L'entrée est sans histoire — rien à nettoyer, trois bandes de
    même plage, une largeur ordinaire, la sortie du Deluge à −6 dBFS —,
    sauf ``entree`` (les champs d'une :class:`mixer.InputMeasure`)."""
    bandes = [float(f) for f in loudness.BANDS]
    spectre = (tuple(bandes), tuple(-30.0 + pente * math.log10(f / 1000.0)
                                    for f in bandes))
    champs = dict(dc=0.0, infra=0.1, low_side=2.0, side=12.0, corr=0.8,
                  bands=(-20.0, -26.0, -32.0), ranges=(12.0, 12.0, 12.0),
                  spectrum=spectre, integrated=niveau - 6.0, true_peak=-3.0,
                  machine_peak=-6.0)
    champs.update(entree)
    return mixer.SongMeasure(
        integrated=niveau, true_peak=-1.0, lra=plage, limiter=limiteur,
        seconds=120.0, spectrum=spectre, input=mixer.InputMeasure(**champs))
