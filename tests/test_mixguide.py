# -*- coding: utf-8 -*-
"""Tests du guide au mixage : ce qu'il mesure
(:mod:`delugeapp.core.mixanalysis`), puis ce qu'il en dit
(:mod:`delugeapp.core.guide.mixing`).

Le guide ne juge pas à l'oreille : il mesure chaque piste **après sa
tranche** — son niveau quand elle joue, sa crête, son spectre, son grave,
sa largeur — et le mélange — sa crête avant la sortie, le grave que deux
pistes se disputent. Chaque mesure se prouve sur une piste dont on sait
d'avance ce qu'elle doit rendre (:mod:`aides_mix`).

De ces mesures il tire **cinq points** — les niveaux, la place, le grave,
l'espace, la marge — puis, sur le morceau entier, **trois** — la couleur,
le niveau, les crêtes. Chaque défaut se glisse seul dans un mélange sans
histoire ; sa proposition, appliquée, doit régler le point à la mesure
suivante.

Sans carte ni Qt.

    python -m unittest tests.test_mixguide -v
"""

from __future__ import annotations

import math
import unittest
from pathlib import Path

import numpy as np

# --------------------------------------------------------------------------- #
# Bac à sable — avant tout import de ``delugeapp``
# --------------------------------------------------------------------------- #
# Rien ici ne doit toucher aux réglages réels de l'utilisateur : voir
# ``test_core.py``, où ces lignes sont expliquées.
import os as _os                                             # noqa: E402
import sys as _sys                                           # noqa: E402
import tempfile as _tempfile                                 # noqa: E402

BAC_A_SABLE = Path(_tempfile.gettempdir()) / "noctiluca-tests"
BAC_A_SABLE.mkdir(parents=True, exist_ok=True)
_os.environ["NOCTILUCA_CONFIG"] = str(BAC_A_SABLE)
_sys.path.insert(0, str(Path(__file__).resolve().parent))

from delugeapp.core import (atelier, guide, loudness,        # noqa: E402
                            mixanalysis, mixer)
from delugeapp.core.guide import findings, mixing            # noqa: E402

from aides_mix import (SR, bruit_bande, bruit_pente,         # noqa: E402
                       bruit_rose, coups, puis, silence, sinus)
from aides_points import (PLACES, entier, lue, morceau,      # noqa: E402
                          spectre)


def net(**sortie) -> mixer.Mix:
    """Une console au neutre dont la sortie du Deluge est éteinte."""
    mix = mixer.Mix()
    mix.master.machine = False
    for champ, valeur in sortie.items():
        setattr(mix.master, champ, valeur)
    return mix


def mesure(pistes: dict, mix=None, roles=None, **reglages):
    return mixanalysis.measure(pistes, mix if mix is not None else net(),
                               120.0, roles or {}, **reglages)


class TestCeQueLeGuideMesure(unittest.TestCase):
    """Chaque piste après sa tranche, puis le mélange."""

    def test_les_bandes_sont_celles_du_niveau(self):
        self.assertIs(mixanalysis.BANDS, loudness.BANDS)
        self.assertIs(mixanalysis.band_spectrum, loudness.band_spectrum)
        self.assertEqual(len(mixanalysis.BANDS), 29)

    def test_un_bruit_rose_a_un_spectre_plat(self):
        rose = bruit_rose(40.0)
        spectre = mixanalysis.band_spectrum(rose)
        self.assertLess(float(np.max(np.abs(spectre - spectre.mean()))), 1.0)
        # Mesuré comme une piste : le même spectre, celui d'après la tranche.
        piste = mesure({1: rose}).tracks[1]
        self.assertEqual(piste.spectrum.shape, (29,))
        self.assertLess(float(np.max(np.abs(piste.spectrum - spectre))), 0.05)
        # Six décibels de moins à la tranche, six de moins dans chaque bande.
        mix = net()
        mix.strip(1).gain = -6.0
        bas = mesure({1: rose}, mix).tracks[1]
        self.assertLess(float(np.max(np.abs(
            bas.spectrum - piste.spectrum + 6.0))), 0.05)

    def test_le_grave_d_une_piste(self):
        """La part de son énergie sous 120 Hz."""
        self.assertEqual(mixanalysis.LOW_HZ, 120.0)
        self.assertGreater(mesure({1: sinus(60.0)}).tracks[1].low, 0.95)
        self.assertLess(mesure({1: sinus(1000.0)}).tracks[1].low, 0.01)
        self.assertLess(mesure({1: sinus(200.0)}).tracks[1].low, 0.05)
        # De part et d'autre de la borne.
        self.assertGreater(mesure({1: sinus(100.0)}).tracks[1].low, 0.95)
        self.assertLess(mesure({1: sinus(140.0)}).tracks[1].low, 0.05)
        # Moitié-moitié : deux sinus de même force, l'un dessous, l'autre
        # dessus.
        deux = sinus(60.0) + sinus(1000.0)
        self.assertAlmostEqual(mesure({1: deux}).tracks[1].low, 0.5,
                               delta=0.03)
        # Après la tranche : un passe-haut à 300 Hz retire ce grave.
        mix = net()
        mix.strip(1).low_cut = 300.0
        self.assertLess(mesure({1: deux}, mix).tracks[1].low, 0.1)

    def test_le_niveau_suit_le_curseur(self):
        rose = bruit_rose(8.0, mono=True)
        neutre = mesure({1: rose}).tracks[1]
        mix = net()
        mix.strip(1).gain = -6.0
        baisse = mesure({1: rose}, mix).tracks[1]
        self.assertAlmostEqual(baisse.level, neutre.level - 6.0, delta=0.2)
        self.assertAlmostEqual(baisse.peak, neutre.peak - 6.0, delta=0.1)
        self.assertAlmostEqual(baisse.crest, neutre.crest, delta=0.1)
        # Un sinus de 1 kHz d'amplitude 0,25 sur les deux voies : −12 LUFS
        # (à 1 kHz la pondération rend ce que la norme retire), une crête à
        # −12 dBFS, trois décibels de facteur de crête.
        ton = mesure({1: sinus(1000.0)}).tracks[1]
        self.assertAlmostEqual(ton.level, -12.04, delta=0.2)
        self.assertAlmostEqual(ton.peak, -12.04, delta=0.05)
        self.assertAlmostEqual(ton.crest, 3.01, delta=0.1)
        # Placée sur le côté, la piste garde sa force.
        mix = net()
        mix.strip(1).pan = 0.6
        self.assertAlmostEqual(mesure({1: rose}, mix).tracks[1].level,
                               neutre.level, delta=0.2)

    def test_le_niveau_se_lit_avant_la_pompe(self):
        """La pompe baisse la piste sous chaque coup : mesuré après elle,
        son niveau tombait de plusieurs décibels, le guide proposait de la
        remonter, et le grave se disputait de nouveau. Le niveau d'une
        piste est celui de ses notes, sans sa pompe ; tout le reste — sa
        crête, son grave, ce qu'elle dispute — se lit tel qu'on l'entend."""
        pistes = {1: coups(55.0, amplitude=0.6, bpm=160.0),
                  2: sinus(65.0, amplitude=0.3)}
        roles = {1: "Batterie", 2: "Basse"}
        sans = mesure(pistes, roles=roles, source=1)
        mix = net()
        mix.strip(2).duck = 1.0
        avec = mesure(pistes, mix, roles, source=1)
        self.assertAlmostEqual(avec.tracks[2].level, sans.tracks[2].level,
                               delta=0.05)
        # La pompe, elle, s'entend : la somme en est plus basse, et le
        # grave ne se dispute plus.
        self.assertIsNotNone(sans.overlap)
        self.assertIsNone(avec.overlap)
        self.assertLess(avec.sum_peak, sans.sum_peak - 0.5)
        # La batterie, qui ne pompe pas, se mesure comme avant.
        self.assertEqual(avec.tracks[1].level, sans.tracks[1].level)

    def test_le_niveau_est_celui_de_la_piste_quand_elle_joue(self):
        """Une piste qui se tait la moitié du temps n'est pas deux fois
        moins forte : le guide compare ce qu'on entend d'elle."""
        rose = bruit_rose(4.0, mono=True)
        toujours = mesure({1: puis(rose, rose, rose, rose)}).tracks[1]
        # Elle joue quatre secondes sur seize.
        parfois = mesure({1: puis(rose, silence(12.0))}).tracks[1]
        self.assertAlmostEqual(parfois.level, toujours.level, delta=0.5)
        self.assertAlmostEqual(parfois.crest, toujours.crest, delta=0.5)
        # Une seconde de son : trop court pour le niveau court, mesuré quand
        # même.
        court = mesure({1: sinus(1000.0, 1.0)}).tracks[1]
        self.assertAlmostEqual(court.level, -12.04, delta=0.3)
        # Deux dixièmes de seconde : trop court même pour le niveau
        # momentané.
        bref = mesure({1: sinus(1000.0, 0.2)}).tracks[1]
        self.assertAlmostEqual(bref.level, -12.04, delta=0.5)

    def test_la_largeur_et_la_phase(self):
        rose = bruit_rose(4.0, mono=True)
        mono = mesure({1: rose}).tracks[1]
        self.assertGreater(mono.correlation, 0.99)
        self.assertLess(mono.width, 0.01)
        # Deux voies sans rapport : ni l'une ni l'autre.
        large = mesure({1: bruit_rose(4.0)}).tracks[1]
        self.assertAlmostEqual(large.correlation, 0.0, delta=0.1)
        self.assertAlmostEqual(large.width, 0.5, delta=0.05)
        # La droite est la gauche retournée : hors phase — le son disparaît
        # en mono.
        inverse = mesure({1: sinus(440.0, droite=-1.0)}).tracks[1]
        self.assertLess(inverse.correlation, -0.9)
        self.assertGreater(inverse.width, 0.99)
        # Une seule voie : aucun rapport à mesurer.
        seule = mesure({1: sinus(440.0, droite=0.0)}).tracks[1]
        self.assertEqual(seule.correlation, 0.0)
        self.assertAlmostEqual(seule.width, 0.5, delta=0.01)

    def test_deux_graves_ensemble_se_recouvrent(self):
        """La grosse caisse et la basse fortes en même temps, dans la même
        bande : le troisième point du guide."""
        pistes = {7: coups(55.0), 3: sinus(65.0, amplitude=0.4),
                  5: bruit_bande(400.0, 2000.0)}
        roles = {7: "Batterie", 3: "Basse", 5: "Accords"}
        vu = mesure(pistes, roles=roles).overlap
        self.assertIsNotNone(vu)
        a, b, grave, aigu, ecart = vu
        # La batterie d'abord, puis la basse — quel que soit leur numéro.
        self.assertEqual((a, b), (7, 3))
        # La bande qu'elles ont en commun : le tiers d'octave de la basse
        # (56 à 70 Hz), où la grosse caisse sonne aussi.
        self.assertLessEqual(grave, 65.0)
        self.assertGreaterEqual(aigu, 65.0)
        self.assertGreaterEqual(grave, 40.0)
        self.assertLessEqual(aigu, 90.0)
        self.assertLess(ecart, mixanalysis.OVERLAP_GAP_DB)
        self.assertGreaterEqual(ecart, 0.0)
        # Sans rôles, les mêmes deux pistes — dans l'ordre de leurs numéros.
        self.assertEqual(mesure(pistes).overlap[:2], (3, 7))

    def test_des_graves_qui_ne_se_genent_pas(self):
        # Jamais ensemble : la basse joue entre les coups.
        alternes = {1: coups(55.0), 2: coups(65.0, decalage=0.5)}
        self.assertIsNone(mesure(alternes).overlap)
        # Ensemble, mais l'une douze décibels sous l'autre : elle lui laisse
        # la place.
        discrete = {1: coups(55.0), 2: sinus(65.0, amplitude=0.1)}
        self.assertIsNone(mesure(discrete).overlap)
        # Deux pistes sans grave : rien à se disputer, même si elles se
        # ressemblent.
        aigues = {1: bruit_bande(4000.0, 9000.0),
                  2: bruit_bande(4000.0, 9000.0, graine=2)}
        self.assertIsNone(mesure(aigues).overlap)
        # Un grave infime à côté d'un vrai : il ne compte pas, même s'il
        # « ressemble » à un autre grave infime.
        infimes = {1: sinus(60.0, amplitude=0.5),
                   2: sinus(70.0, amplitude=0.004) + bruit_bande(2000.0, 4000.0),
                   3: sinus(80.0, amplitude=0.004) + bruit_bande(5000.0, 8000.0)}
        self.assertIsNone(mesure(infimes).overlap)
        # La queue d'un coup n'est pas un coup : une basse discrète, aussi
        # forte que la grosse caisse qui s'éteint, ne lui dispute rien.
        queue = {1: coups(55.0), 2: sinus(65.0, amplitude=0.06)}
        self.assertIsNone(mesure(queue).overlap)
        # Une seule rencontre — un coup, une note, une fois — n'est pas un
        # mélange qui se gêne : il faut trois dixièmes de seconde de dispute
        # en tout. Ces coups-ci sont forts 60 ms chacun : trois n'y
        # suffisent pas, six si.
        un_coup = puis(coups(55.0, 0.5), silence(3.5))
        une_note = puis(coups(65.0, 0.5, amplitude=0.4), silence(3.5))
        self.assertIsNone(mesure({1: un_coup, 2: une_note}).overlap)
        self.assertIsNone(mesure({1: coups(55.0, 1.5),
                                  2: coups(65.0, 1.5, amplitude=0.4)
                                  }).overlap)
        self.assertIsNotNone(mesure({1: coups(55.0, 3.0),
                                     2: coups(65.0, 3.0, amplitude=0.4)
                                     }).overlap)
        # Et il faut qu'elle dure : deux pistes qui ne font que se croiser
        # 25 ms à chaque temps — une note qui s'arrête quand l'autre
        # commence — ne se disputent rien, même cent fois.
        t = np.arange(4 * SR) / SR
        avant = (np.modf(t * 4.0)[0] < 0.5).astype(np.float32)[:, None]
        releve = {1: sinus(55.0, amplitude=0.3) * avant,
                  2: sinus(65.0, amplitude=0.3) * (1.0 - avant)}
        self.assertIsNone(mesure(releve).overlap)
        # Une seule piste : personne à gêner.
        self.assertIsNone(mesure({1: coups(55.0)}).overlap)
        # Au-dessus de la bande : deux pistes vers 300 Hz ne sont pas « le
        # grave » — des fréquences qui ne tombent pas rond dans un dixième
        # de seconde, dont le spectre bave si on le découpe sans précaution.
        hautes = {1: sinus(305.0), 2: sinus(327.0)}
        self.assertIsNone(mesure(hautes).overlap)
        # La même fréquence sur deux pistes : découpées sans précaution,
        # elles bavent pareil dans le grave, à 40 dB sous leur niveau, et
        # s'y « ressemblent » d'un bout à l'autre.
        jumelles = {1: sinus(305.0), 2: sinus(305.0, amplitude=0.2)}
        self.assertIsNone(mesure(jumelles).overlap)
        self.assertEqual(mixanalysis.OVERLAP_BAND, (40.0, 120.0))

    def test_la_queue_d_une_grosse_caisse_n_est_pas_un_coup(self):
        """Une grosse caisse qui s'éteint lentement : la basse qui revient
        sous sa queue — ce que fait la pompe — ne lui dispute rien. Mesuré
        sur les 66 morceaux que l'application compose : tant que la queue
        comptait (à 12 dB de la crête), la pompe à fond laissait le grave
        « disputé » dans 44 d'entre eux."""
        roles = {1: "Batterie", 2: "Basse"}
        caisse = coups(55.0, duree=0.45)
        # La basse se tait sous chaque coup et revient deux dixièmes de
        # seconde plus tard, au niveau de la queue — douze décibels sous le
        # coup.
        basse = sinus(65.0, amplitude=0.1)
        for depart in range(0, basse.shape[0], SR // 2):
            basse[depart:depart + SR // 5] = 0.0
        self.assertIsNone(mesure({1: caisse, 2: basse}, roles=roles).overlap)
        # Sans se taire, au niveau du coup lui-même : elles se disputent.
        vu = mesure({1: caisse, 2: sinus(65.0, amplitude=0.3)}, roles=roles)
        self.assertEqual(vu.overlap[:2], (1, 2))
        self.assertEqual(mixanalysis.OVERLAP_NEAR_PEAK_DB, 6.0)

    def test_le_niveau_habituel_d_une_piste_compte_pas_un_accent(self):
        """Une basse dont une seule note sort de dix décibels : ce sont ses
        notes habituelles qui disputent le grave à la grosse caisse. « Forte »
        se dit près de son niveau habituel, pas près de sa crête."""
        roles = {1: "Batterie", 2: "Basse"}
        basse = sinus(65.0, amplitude=0.2)
        basse[int(2.2 * SR):int(2.3 * SR)] *= 3.0
        vu = mesure({1: coups(55.0), 2: basse}, roles=roles)
        self.assertIsNotNone(vu.overlap)
        self.assertEqual(vu.overlap[:2], (1, 2))
        # Une piste qui ne sonne qu'un instant : son niveau habituel est
        # celui de cet instant, pas le silence qui l'entoure.
        breve = puis(silence(3.6), sinus(65.0, 0.4, amplitude=0.3),
                     silence(3.6))
        vu = mesure({1: sinus(55.0, 7.6, amplitude=0.3), 2: breve},
                    roles=roles)
        self.assertEqual(vu.overlap[:2], (1, 2))

    def test_ce_qu_il_faut_retirer_pour_que_le_grave_se_partage(self):
        """La mesure dit de combien la seconde piste doit baisser, dans
        cette bande, pour que les deux ne se disputent plus le grave : c'est
        ce qui règle la pompe ou le passe-haut que le guide propose."""
        roles = {1: "Batterie", 2: "Basse"}
        # Deux graves tenus, la première 3,5 dB au-dessus : à 6 dB d'écart
        # la seconde lui laisse la place — trois décibels de moins, à un
        # décibel près.
        vu = mesure({1: sinus(55.0, amplitude=0.4),
                     2: sinus(65.0, amplitude=0.2674)}, roles=roles)
        self.assertEqual(vu.overlap[:2], (1, 2))
        self.assertAlmostEqual(vu.overlap[4], 3.5, delta=0.3)
        self.assertEqual(vu.overlap_need, 3.0)
        # La seconde 3,5 dB **au-dessus** de la première : le même écart
        # (il se dit sans signe), mais dix décibels à retirer — baisser
        # d'abord jusqu'à elle, puis de six encore.
        vu = mesure({1: sinus(55.0, amplitude=0.2674),
                     2: sinus(65.0, amplitude=0.4)}, roles=roles)
        self.assertAlmostEqual(vu.overlap[4], 3.5, delta=0.3)
        self.assertEqual(vu.overlap_need, 10.0)
        # Une basse qui joue tantôt comme la grosse caisse, tantôt 3,5 dB
        # au-dessus : baissée de six, ses passages calmes ne gênent plus —
        # mais ses passages forts, eux, gênent encore. Il faut la baisser de
        # dix pour qu'elle laisse partout la place.
        par_moments = puis(sinus(65.0, 2.0, amplitude=0.2),
                           sinus(65.0, 2.0, amplitude=0.2992))
        vu = mesure({1: sinus(55.0, amplitude=0.2), 2: par_moments},
                    roles=roles)
        self.assertEqual(vu.overlap[:2], (1, 2))
        self.assertEqual(vu.overlap_need, 10.0)
        # Rien à se disputer : rien à retirer.
        self.assertEqual(mesure({1: sinus(55.0), 2: sinus(1000.0)}
                                ).overlap_need, 0.0)
        self.assertEqual(mesure({}).overlap_need, 0.0)

    def test_la_pompe_leve_le_recouvrement(self):
        """Mesuré après la tranche : la basse qui s'efface sous chaque coup
        ne dispute plus le grave à la grosse caisse."""
        pistes = {1: coups(55.0, amplitude=0.6), 2: sinus(65.0, amplitude=0.4)}
        roles = {1: "Batterie", 2: "Basse"}
        self.assertIsNotNone(mesure(pistes, roles=roles, source=1).overlap)
        mix = net()
        mix.strip(2).duck = 1.0
        self.assertIsNone(mesure(pistes, mix, roles, source=1).overlap)

    def test_la_crete_du_melange(self):
        # Deux sinus en phase, d'amplitude 0,25 : 0,5 — six décibels sous la
        # pleine échelle ; la marge de la sortie s'en retire.
        pistes = {1: sinus(100.0), 2: sinus(100.0)}
        vu = mesure(pistes)
        self.assertAlmostEqual(vu.sum_peak, -6.02, delta=0.05)
        # La sortie du Deluge éteinte : la même crête après elle.
        self.assertEqual(vu.machine_peak, vu.sum_peak)
        self.assertAlmostEqual(mesure(pistes, net(gain=-6.0)).sum_peak,
                               -12.04, delta=0.05)
        # La sortie du Deluge allumée : sa crête à elle, mesurée après elle.
        # Un mélange tranquille en sort à peu près tel quel ; un mélange
        # trop fort y sature — elle le retient un peu, et sa crête passe
        # quand même la pleine échelle : le convertisseur écrêterait.
        calme = mesure(pistes, mixer.Mix())
        self.assertAlmostEqual(calme.sum_peak, vu.sum_peak, delta=0.01)
        self.assertNotEqual(calme.machine_peak, calme.sum_peak)
        self.assertAlmostEqual(calme.machine_peak, calme.sum_peak, delta=1.0)
        forts = {1: sinus(100.0, amplitude=0.9), 2: sinus(100.0, amplitude=0.9)}
        sature = mesure(forts, mixer.Mix())
        self.assertAlmostEqual(sature.sum_peak, 5.1, delta=0.1)
        self.assertLess(sature.machine_peak, sature.sum_peak - 0.3)
        self.assertGreater(sature.machine_peak, 0.0)
        # Les retours sont du mélange : un envoi le monte.
        mix = net()
        mix.strip(1).reverb = 1.0
        self.assertGreater(mesure(pistes, mix).sum_peak, vu.sum_peak)

    def test_ce_qui_ne_sonne_pas_n_est_pas_mesure(self):
        pistes = {1: sinus(100.0), 2: sinus(1000.0), 3: silence()}
        vu = mesure(pistes, audible={1, 3})
        # La piste coupée et la piste muette n'y sont pas.
        self.assertEqual(sorted(vu.tracks), [1])
        self.assertEqual(vu.tracks[1].uid, 1)
        self.assertAlmostEqual(vu.sum_peak, -12.04, delta=0.05)
        # Une tranche au silence : pas davantage.
        mix = net()
        mix.strip(1).gain = -60.0
        self.assertEqual(sorted(mesure(pistes, mix).tracks), [2])
        # Rien du tout : une mesure vide, pas une erreur.
        vide = mesure({})
        self.assertEqual(vide.tracks, {})
        self.assertEqual(vide.sum_peak, mixer.FLOOR)
        self.assertEqual(vide.machine_peak, mixer.FLOOR)
        self.assertIsNone(vide.overlap)

    def test_ce_que_l_appelant_sait_voyage_avec_la_mesure(self):
        pistes = {1: sinus(100.0), 2: sinus(1000.0)}
        vu = mesure(pistes, wet={1: 0.3}, section=2, bars=8, source=2)
        self.assertEqual((vu.section, vu.bars), (2, 8))
        self.assertEqual((vu.tracks[1].wet, vu.tracks[2].wet), (0.3, 0.0))
        # La piste qui commande la pompe : le guide ne propose la pompe que
        # contre elle.
        self.assertEqual(vu.source, 2)
        defaut = mesure(pistes)
        self.assertEqual((defaut.section, defaut.bars), (-1, 0))
        self.assertIsNone(defaut.source)

    def test_l_arret_rend_la_main(self):
        pistes = {1: bruit_rose(8.0)}
        self.assertIsNone(mesure(pistes, should_stop=lambda: True))
        appels = []

        def bientot() -> bool:
            appels.append(1)
            return len(appels) > 3

        self.assertIsNone(mesure(pistes, should_stop=bientot))
        self.assertEqual(len(appels), 4)

    def test_la_mesure_s_arrete_avec_les_pistes(self):
        """La queue des retours n'est pas de la mesure : huit secondes de
        réverbération après une seconde de son ne font pas neuf secondes de
        calcul."""
        from unittest import mock

        mix = net()
        mix.strip(1).reverb = 1.0
        mix.space.reverb_size = 1.0
        with mock.patch.object(mixer.Engine, "_mixdown", autospec=True,
                               side_effect=mixer.Engine._mixdown) as blocs:
            vu = mesure({1: sinus(440.0, 1.0)}, mix)
        self.assertIn(1, vu.tracks)
        self.assertLessEqual(blocs.call_count,
                             math.ceil(SR / mixer.Engine.BLOCK) + 2)


# --------------------------------------------------------------------------- #
# Les cinq points du mixage
# --------------------------------------------------------------------------- #

def tambours() -> np.ndarray:
    """Une batterie d'essai : une grosse caisse à chaque temps, et un
    charleston tenu."""
    return coups(55.0) + bruit_bande(3000.0, 9000.0, amplitude=0.1, graine=9)


def _son(partie: str, numero: int) -> np.ndarray:
    """Le son d'essai d'une partie : aucune ne dispute le grave à la grosse
    caisse, aucune n'en porte."""
    if partie == "Batterie":
        return tambours()
    if partie == "Basse":
        return sinus(180.0)
    grave, aigu = {"Accords": (300.0, 1500.0), "Arpège": (2000.0, 6000.0),
                   "Mélodie": (1000.0, 4000.0)}[partie]
    return bruit_bande(grave, aigu, graine=numero)


def au_niveau(son: np.ndarray, niveau: float, lu=None) -> np.ndarray:
    """Le même son, ramené à ``niveau`` LUFS quand il joue — ``lu`` : son
    niveau, s'il est déjà mesuré."""
    if lu is None:
        lu = mesure({1: son}).tracks[1].level
    return (son * 10.0 ** ((niveau - lu) / 20.0)).astype(np.float32)


#: Le niveau de chaque son d'essai, mesuré une fois.
_LUS: dict = {}


def _niveau(partie: str, numero: int) -> float:
    cle = (partie, numero if partie not in ("Batterie", "Basse") else 0)
    if cle not in _LUS:
        _LUS[cle] = mesure({1: _son(partie, numero)}).tracks[1].level
    return _LUS[cle]


def melange(parties=("Batterie", "Basse", "Accords", "Mélodie"),
            ecarts=None):
    """``(projet, pistes)`` d'un mélange sans histoire : chaque piste au
    milieu de la fenêtre de son rôle, les accords et l'arpège écartés, un
    peu de réverbération, six décibels de marge. ``ecarts`` — partie ->
    dB contre la batterie — en déplace."""
    p = morceau(*parties)
    places = dict(PLACES, **(ecarts or {}))
    batterie = next((t.uid for t in p.tracks if t.is_drums), None)
    pistes = {}
    if batterie is not None:
        pistes[batterie] = tambours()
    repere = _niveau("Batterie", 0) if batterie is not None else -20.0
    for piste in p.tracks:
        if piste.uid != batterie:
            pistes[piste.uid] = au_niveau(
                _son(piste.part, piste.uid), repere + places[piste.part],
                _niveau(piste.part, piste.uid))
    cotes = [t.uid for t in p.tracks if t.part in ("Accords", "Arpège")]
    for rang, numero in enumerate(cotes):
        p.mix.strip(numero).pan = -0.3 if rang % 2 == 0 else 0.3
    ailleurs = [t.uid for t in p.tracks if t.part not in ("Batterie",
                                                          "Basse")]
    if ailleurs:
        p.mix.strip(ailleurs[0]).reverb = 0.1
    p.mix.master.gain = round(-6.0 - mesure(pistes, p.mix).sum_peak, 1)
    return p, pistes


def les_points(p, pistes, source=1, wet=None, memoire=None):
    """``(points par clé, mesure)`` du mélange de ``p``, mesuré pour de
    bon."""
    lecture = guide.read(p)
    vu = mixanalysis.measure(pistes, p.mix, 120.0, lecture.roles,
                             source=source, wet=wet)
    return ({point.key: point for point in mixing.mix_points(
        p, lecture, vu, memoire)}, vu)


def juge(p, vu, memoire=None) -> dict:
    """Les points par clé, d'une mesure donnée."""
    return {point.key: point
            for point in mixing.mix_points(p, guide.read(p), vu, memoire)}


def etats(points: dict) -> dict:
    return {cle: point.state for cle, point in points.items()}


def reglages(mix, champ: str) -> dict:
    """Le champ ``champ`` de chaque tranche réglée de la console."""
    return {numero: getattr(bande, champ)
            for numero, bande in sorted(mix.strips.items())}


class TestLesCinqPointsDuMixage(unittest.TestCase):
    """Les niveaux, la place, le grave, l'espace, la marge."""

    def test_un_melange_equilibre_n_appelle_rien(self):
        p, pistes = melange()
        avant = (reglages(p.mix, "gain"), p.mix.master.gain)
        points, _vu = les_points(p, pistes)
        self.assertEqual(mixing.MIX_POINTS,
                         ("niveaux", "place", "grave", "espace", "marge"))
        self.assertEqual(tuple(points), mixing.MIX_POINTS)
        self.assertEqual(etats(points),
                         dict.fromkeys(mixing.MIX_POINTS, "ok"))
        self.assertTrue(all(point.finding is None
                            for point in points.values()))
        self.assertEqual([point.title for point in points.values()],
                         ["Les niveaux", "La place", "Le grave", "L'espace",
                          "La marge"])
        # Juger ne règle rien.
        self.assertEqual((reglages(p.mix, "gain"), p.mix.master.gain), avant)

    def test_sans_mesure_cinq_points_en_attente(self):
        p, _pistes = melange()
        points = mixing.mix_points(p, guide.read(p), None)
        self.assertEqual([point.key for point in points],
                         list(mixing.MIX_POINTS))
        self.assertEqual({point.state for point in points}, {"attente"})
        self.assertTrue(all(point.finding is None for point in points))
        # Aucun chiffre : rien n'est mesuré.
        self.assertFalse(any(lettre.isdigit() for point in points
                             for lettre in point.title))
        # Une mesure où rien ne sonne ne dit rien non plus.
        vide = mixanalysis.measure({}, p.mix, 120.0, {})
        self.assertEqual({point.state for point in mixing.mix_points(
            p, guide.read(p), vide)}, {"attente"})

    def test_les_genres_de_constat_du_mixage(self):
        self.assertEqual(
            {genre: etape for genre, etape in findings.KINDS.items()
             if genre.startswith(("mix_", "master_"))},
            {"mix_niveaux": 3, "mix_place": 3, "mix_grave": 3,
             "mix_espace": 3, "mix_marge": 3, "master_couleur": 4,
             "master_niveau": 4, "master_cretes": 4})

    # -- 1. les niveaux ------------------------------------------------------ #

    def test_une_piste_loin_de_sa_place(self):
        # La mélodie 4 dB au-dessus de la batterie : son rôle la place 3 à
        # 8 dB dessous — sept décibels au-dessus du haut de sa fenêtre.
        p, pistes = melange(ecarts={"Mélodie": 4.0})
        points, _vu = les_points(p, pistes)
        self.assertEqual(etats(points), {
            "niveaux": "voir", "place": "ok", "grave": "ok", "espace": "ok",
            "marge": "ok"})
        constat = points["niveaux"].finding
        self.assertEqual((constat.kind, constat.stage, constat.verdict),
                         ("mix_niveaux", 3, guide.LISTEN))
        self.assertEqual(constat.uid, 4)
        self.assertEqual(constat.data["tracks"], [4])
        self.assertIn("Mélodie", constat.title)
        self.assertIn("4,0 dB au-dessus de la batterie", constat.text)
        self.assertIn("entre 3 et 8 dB dessous", constat.text)
        self.assertEqual([fix.key for fix in constat.fixes],
                         ["equilibre", "batterie", "melodie"])
        self.assertEqual([fix.label for fix in constat.fixes],
                         ["Équilibré", "Batterie en avant",
                          "Mélodie en avant"])
        self.assertEqual([fix.opinion for fix in constat.fixes],
                         [True, False, False])
        self.assertTrue(constat.fixes[0].why)
        self.assertEqual(len(constat.doubts), 1)
        self.assertTrue(constat.excuses)

    def test_l_equilibre_de_depart_remet_chaque_piste_a_sa_place(self):
        p, pistes = melange(ecarts={"Mélodie": 4.0, "Basse": -14.0})
        points, _vu = les_points(p, pistes)
        constat = points["niveaux"].finding
        # Les deux pistes sont dites, la plus loin de sa fenêtre d'abord :
        # la basse, neuf décibels sous le bas de la sienne.
        self.assertEqual(constat.data["tracks"], [2, 4])
        self.assertEqual(len(constat.doubts), 2)
        self.assertIn("Basse", constat.doubts[0])
        self.assertIn("14,0 dB sous la batterie", constat.doubts[0])
        self.assertIn("entre 1 et 5 dB dessous", constat.doubts[0])
        self.assertIn("Mélodie", constat.doubts[1])
        ecarts = {}
        for cle in ("equilibre", "batterie", "melodie"):
            essai = guide.preview(p, constat, cle)
            # L'original n'a pas bougé : une proposition s'écoute sur une
            # copie.
            self.assertEqual(reglages(p.mix, "gain"), {3: 0.0})
            apres, revu = les_points(essai, pistes)
            self.assertEqual(apres["niveaux"].state, "ok", cle)
            ecarts[cle] = {
                partie: revu.tracks[numero].level - revu.tracks[1].level
                for numero, partie in ((2, "Basse"), (3, "Accords"),
                                       (4, "Mélodie"))}
            for partie, ecart in ecarts[cle].items():
                bas, haut = mixing.LEVEL_WINDOWS[partie]
                self.assertGreaterEqual(ecart, bas - 0.3, (cle, partie))
                self.assertLessEqual(ecart, haut + 0.3, (cle, partie))
            # La batterie est le repère : elle ne bouge pas — ni la
            # sortie, tant qu'aucun curseur ne bute.
            self.assertEqual(essai.mix.strips[1].gain, 0.0)
            self.assertEqual(essai.mix.master.gain, p.mix.master.gain)
        # L'équilibré pose chaque piste au milieu de sa fenêtre.
        for partie, ecart in ecarts["equilibre"].items():
            self.assertAlmostEqual(ecart, PLACES[partie], delta=0.3)
        # Batterie en avant : tout le reste recule ; mélodie en avant : elle
        # s'approche de la batterie, les accords s'effacent un peu.
        for partie in PLACES.keys() & ecarts["batterie"].keys():
            self.assertLess(ecarts["batterie"][partie],
                            ecarts["equilibre"][partie] - 1.0)
        self.assertGreater(ecarts["melodie"]["Mélodie"],
                           ecarts["equilibre"]["Mélodie"] + 1.5)
        self.assertLess(ecarts["melodie"]["Accords"],
                        ecarts["equilibre"]["Accords"] - 0.5)
        # Gardée, la proposition règle le projet lui-même.
        guide.apply(p, constat, "equilibre")
        self.assertEqual(reglages(p.mix, "gain"),
                         {1: 0.0, 2: 11.0, 3: 0.0, 4: -9.5})

    def test_la_fenetre_des_niveaux_est_large(self):
        self.assertEqual(mixing.LEVEL_WINDOWS, {
            "Batterie": (0.0, 0.0), "Basse": (-5.0, -1.0),
            "Accords": (-12.0, -6.0), "Arpège": (-12.0, -6.0),
            "Mélodie": (-8.0, -3.0)})
        p = morceau("Batterie", "Basse", "Accords", "Arpège", "Mélodie")

        def niveaux(numero: int, ecart: float):
            """La piste ``numero`` à ``ecart`` dB de la batterie."""
            return juge(p, lue(p, {numero: dict(level=-20.0 + ecart)})
                        )["niveaux"]

        # À quatre décibels et demi de sa fenêtre : rien.
        for numero, ecart in ((5, 1.5), (5, -12.5), (2, 3.5), (2, -9.5),
                              (3, -1.5), (3, -16.5), (4, -1.5), (4, -16.5)):
            self.assertEqual(niveaux(numero, ecart).state, "ok",
                             (numero, ecart))
        # À cinq et demi : le point est à voir, et nomme la piste.
        for numero, ecart in ((5, 2.5), (5, -13.5), (2, 4.5), (2, -10.5),
                              (3, -0.5), (3, -17.5), (4, -0.5), (4, -17.5)):
            point = niveaux(numero, ecart)
            self.assertEqual(point.state, "voir", (numero, ecart))
            self.assertEqual(point.finding.uid, numero, (numero, ecart))

    def test_une_piste_trop_forte_ou_trop_faible_se_dit_autrement(self):
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")

        def constat(**niveaux):
            return juge(p, lue(p, {int(nom[1:]): dict(level=niveau)
                                   for nom, niveau in niveaux.items()})
                        )["niveaux"].finding

        fort, faible = constat(n4=-16.0), constat(n4=-36.0)
        self.assertNotEqual(fort.title, faible.title)
        self.assertIn("4,0 dB au-dessus de la batterie", fort.text)
        self.assertIn("16,0 dB sous la batterie", faible.text)
        # Deux constats différents : dire de l'un qu'il est voulu ne range
        # pas l'autre.
        self.assertNotEqual(fort.ident, faible.ident)
        # Le même défaut garde son nom d'une mesure à l'autre, à quelques
        # dixièmes de décibel près.
        self.assertEqual(constat(n4=-15.6).ident, fort.ident)
        # Plusieurs pistes : le titre parle de l'équilibre.
        deux = constat(n4=-16.0, n2=-34.0)
        self.assertNotIn("Mélodie", deux.title)
        self.assertNotEqual(deux.ident, fort.ident)
        # La plus loin de sa fenêtre d'abord, où qu'elle soit dans le
        # morceau : c'est elle que le constat désigne.
        self.assertEqual((deux.uid, deux.data["tracks"]), (2, [2, 4]))
        autre = constat(n4=-10.0, n2=-31.0)
        self.assertEqual((autre.uid, autre.data["tracks"]), (4, [4, 2]))

    def test_sans_batterie_les_pistes_se_reperent_entre_elles(self):
        parties = ("Basse", "Accords", "Mélodie")
        p, pistes = melange(parties)
        self.assertEqual(
            les_points(p, pistes, source=None)[0]["niveaux"].state, "ok")
        # La mélodie huit décibels au-dessus de sa place parmi les autres.
        p, pistes = melange(parties, {"Mélodie": 2.5})
        points, _vu = les_points(p, pistes, source=None)
        constat = points["niveaux"].finding
        self.assertEqual(constat.uid, 3)
        self.assertNotIn("batterie", constat.text)
        self.assertNotIn("batterie", constat.doubts[0])
        # Sans batterie, pas de « batterie en avant ».
        self.assertEqual([fix.key for fix in constat.fixes],
                         ["equilibre", "melodie"])
        guide.apply(p, constat, "equilibre")
        apres, revu = les_points(p, pistes, source=None)
        self.assertEqual(apres["niveaux"].state, "ok")
        self.assertAlmostEqual(revu.tracks[2].level - revu.tracks[1].level,
                               PLACES["Accords"] - PLACES["Basse"], delta=0.3)
        self.assertAlmostEqual(revu.tracks[3].level - revu.tracks[1].level,
                               PLACES["Mélodie"] - PLACES["Basse"], delta=0.3)
        # Une piste seule n'a personne à qui se comparer.
        p, pistes = melange(("Mélodie",))
        self.assertEqual(
            les_points(p, pistes, source=None)[0]["niveaux"].state, "ok")
        # Sans mélodie, pas de « mélodie en avant ».
        p, pistes = melange(("Batterie", "Basse", "Accords"),
                            {"Basse": -14.0})
        self.assertEqual(
            [fix.key for fix in les_points(p, pistes)[0]["niveaux"]
             .finding.fixes], ["equilibre", "batterie"])

    def test_le_curseur_ne_passe_pas_sa_butee(self):
        # Une basse 30 dB sous la batterie : il faudrait la monter de 27 —
        # le curseur s'arrête à +12, et c'est tout le reste qui descend.
        p, pistes = melange(ecarts={"Basse": -30.0})
        p.mix.master.gain = -10.0
        points, _vu = les_points(p, pistes)
        constat = points["niveaux"].finding
        essai = guide.preview(p, constat, "equilibre")
        self.assertEqual(reglages(essai.mix, "gain"),
                         {1: -15.0, 2: mixer.GAIN_MAX, 3: -15.0, 4: -15.0})
        # La sortie remonte d'autant : c'est l'équilibre qui change, pas la
        # force du mélange. Mesuré sur un morceau composé : sans cela il
        # tombait à −35 LUFS, hors de portée du mastering.
        self.assertEqual(essai.mix.master.gain, 5.0)
        apres, revu = les_points(essai, pistes)
        self.assertEqual(apres["niveaux"].state, "ok")
        # La batterie, qui ne devait pas bouger, sort comme avant.
        sans_butee = guide.preview(p, constat, "equilibre")
        sans_butee.mix.strips[1].gain = 0.0
        sans_butee.mix.master.gain = -10.0
        self.assertAlmostEqual(
            revu.tracks[1].level + essai.mix.master.gain,
            les_points(sans_butee, pistes)[1].tracks[1].level - 10.0,
            delta=0.1)
        # La sortie a sa butée aussi.
        p.mix.master.gain = 0.0
        constat = les_points(p, pistes)[0]["niveaux"].finding
        self.assertEqual(guide.preview(p, constat, "equilibre").mix.master
                         .gain, mixer.GAIN_MAX)
        guide.apply(p, constat, "equilibre")
        # L'autre butée : une piste soixante-cinq décibels trop haut ne
        # descend pas jusqu'au silence.
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")
        constat = juge(p, lue(p, {4: dict(level=45.0)}))["niveaux"].finding
        self.assertEqual(
            guide.preview(p, constat, "equilibre").mix.strips[4].gain,
            mixer.GAIN_FLOOR + 1.0)

    def test_une_seconde_batterie_ne_se_juge_pas(self):
        """Le repère est la batterie la plus forte ; une autre, un kit de
        percussions discret, n'a pas de fenêtre."""
        p = morceau("Batterie", "Batterie", "Basse")
        repere = mesure({1: tambours()}).tracks[1].level
        pistes = {1: au_niveau(tambours(), repere - 15.0), 2: tambours(),
                  3: au_niveau(sinus(180.0), repere - 3.0)}
        points, _vu = les_points(p, pistes, source=2)
        self.assertEqual(points["niveaux"].state, "ok")
        # C'est bien la plus forte qui sert de repère : contre l'autre, la
        # basse serait douze décibels trop haut.
        pistes[3] = au_niveau(sinus(180.0), repere - 12.0)
        constat = les_points(p, pistes, source=2)[0]["niveaux"].finding
        self.assertEqual(constat.uid, 3)
        self.assertIn("12,0 dB sous la batterie", constat.text)

    # -- 2. la place --------------------------------------------------------- #

    def test_tout_au_centre(self):
        p, pistes = melange(("Batterie", "Basse", "Accords", "Arpège",
                             "Mélodie"))
        for bande in p.mix.strips.values():
            bande.pan = 0.0
        points, _vu = les_points(p, pistes)
        self.assertEqual(etats(points), {
            "niveaux": "ok", "place": "voir", "grave": "ok", "espace": "ok",
            "marge": "ok"})
        constat = points["place"].finding
        self.assertEqual((constat.kind, constat.stage, constat.verdict),
                         ("mix_place", 3, guide.LISTEN))
        self.assertIsNone(constat.uid)
        self.assertIn("5", constat.text)
        self.assertEqual([fix.key for fix in constat.fixes],
                         ["legere", "large"])
        self.assertEqual([fix.opinion for fix in constat.fixes],
                         [True, False])
        # La batterie, la basse et la mélodie restent au centre ; les
        # accords et l'arpège s'écartent, à part égale.
        legere = guide.preview(p, constat, "legere")
        self.assertEqual(reglages(legere.mix, "pan"),
                         {3: -0.25, 4: 0.25, 5: 0.0})
        large = guide.preview(p, constat, "large")
        self.assertEqual(reglages(large.mix, "pan"),
                         {3: -0.5, 4: 0.5, 5: 0.0})
        for essai in (legere, large):
            self.assertEqual(les_points(essai, pistes)[0]["place"].state,
                             "ok")

    def test_la_repartition_selon_les_pistes(self):
        def repartie(*parties):
            p = morceau(*parties)
            constat = juge(p, lue(p))["place"].finding
            if constat is None:
                return None
            return {numero: place for numero, place in reglages(
                guide.preview(p, constat, "legere").mix, "pan").items()
                if place}

        # Deux pistes à écarter seulement — la mélodie en est : toutes deux
        # un peu, de part et d'autre.
        self.assertEqual(repartie("Batterie", "Basse", "Accords", "Mélodie"),
                         {3: -0.15, 4: 0.15})
        # Deux mélodies : la première reste au centre, la seconde s'écarte
        # moins que les accords.
        self.assertEqual(repartie("Batterie", "Basse", "Accords", "Arpège",
                                  "Mélodie", "Mélodie"),
                         {3: -0.25, 4: 0.25, 6: -0.15})
        # Sans mélodie : tout ce qui n'est ni batterie ni basse s'écarte.
        self.assertEqual(repartie("Batterie", "Basse", "Accords", "Arpège",
                                  "Accords"),
                         {3: -0.25, 4: 0.25, 5: -0.15})
        # Trois pistes au centre : rien à dire.
        self.assertIsNone(repartie("Batterie", "Basse", "Mélodie"))
        self.assertIsNone(repartie("Batterie", "Accords", "Mélodie"))
        # Quatre, dont une seule à écarter : l'écarter seule ferait pencher
        # le mélange — rien à proposer, rien à dire.
        self.assertIsNone(repartie("Batterie", "Batterie", "Basse",
                                   "Mélodie"))

    def test_une_piste_ecartee_suffit(self):
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")
        self.assertEqual(juge(p, lue(p))["place"].state, "voir")
        p.mix.strip(3).pan = 0.05
        self.assertEqual(juge(p, lue(p))["place"].state, "ok")
        p.mix.strip(3).pan = -0.04
        self.assertEqual(juge(p, lue(p))["place"].state, "voir")
        # Des pistes déjà larges d'elles-mêmes : le guide le dit, parmi ce
        # qui plaide pour un choix.
        sec = juge(p, lue(p))["place"].finding
        large = juge(p, lue(p, {3: dict(width=0.4), 4: dict(width=0.35)})
                     )["place"].finding
        self.assertEqual(len(large.excuses), len(sec.excuses) + 1)
        self.assertIn("2 pistes", large.excuses[-1])

    def test_une_piste_hors_phase(self):
        p, pistes = melange()
        # La droite des accords est leur gauche retournée.
        pistes[3] = pistes[3] * np.array([1.0, -1.0], dtype=np.float32)
        points, vu = les_points(p, pistes)
        self.assertLess(vu.tracks[3].correlation, -0.99)
        self.assertEqual(points["place"].state, "voir")
        constat = points["place"].finding
        # Une « erreur probable » : le son disparaît sur une enceinte seule.
        self.assertEqual((constat.kind, constat.verdict),
                         ("mix_place", guide.ERROR))
        self.assertEqual(constat.uid, 3)
        self.assertIn("Accords", constat.title)
        self.assertIn("-1,00", constat.doubts[0])
        # La console n'y peut rien : rien à écouter, rien à garder.
        self.assertEqual(constat.fixes, [])
        guide.accept(p, constat)
        self.assertEqual(les_points(p, pistes)[0]["place"].state, "ok")

    def test_la_phase_a_son_seuil(self):
        p = morceau("Batterie", "Basse", "Accords")
        for rapport, etat in ((-0.25, "ok"), (-0.35, "voir"), (0.0, "ok"),
                              (-1.0, "voir")):
            vu = lue(p, {3: dict(correlation=rapport)})
            self.assertEqual(juge(p, vu)["place"].state, etat, rapport)
        # Elle passe avant « tout au centre » : c'est elle qu'on voit
        # d'abord.
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")
        vu = lue(p, {4: dict(correlation=-0.8)})
        constat = juge(p, vu)["place"].finding
        self.assertEqual((constat.verdict, constat.uid), (guide.ERROR, 4))
        guide.accept(p, constat)
        self.assertEqual(juge(p, vu)["place"].finding.verdict, guide.LISTEN)

    # -- 3. le grave --------------------------------------------------------- #

    def test_la_grosse_caisse_et_la_basse_ensemble(self):
        p = morceau("Batterie", "Basse", "Accords")
        pistes = {1: coups(55.0, amplitude=0.6),
                  2: sinus(65.0, amplitude=0.4),
                  3: bruit_bande(400.0, 2000.0)}
        points, vu = les_points(p, pistes)
        self.assertEqual(vu.overlap[:2], (1, 2))
        self.assertEqual(points["grave"].state, "voir")
        constat = points["grave"].finding
        self.assertEqual((constat.kind, constat.stage, constat.verdict),
                         ("mix_grave", 3, guide.LISTEN))
        # La piste à traiter, puis celle qu'elle gêne.
        self.assertEqual((constat.uid, constat.other), (2, 1))
        self.assertEqual(constat.data["band"], vu.overlap[2:4])
        self.assertIn("Batterie", constat.title)
        self.assertIn("Basse", constat.title)
        self.assertEqual([fix.key for fix in constat.fixes], ["pompe"])
        self.assertIn("Basse", constat.fixes[0].label)
        guide.apply(p, constat, "pompe")
        self.assertGreaterEqual(p.mix.strips[2].duck, 0.25)
        self.assertLessEqual(p.mix.strips[2].duck, 1.0)
        apres, revu = les_points(p, pistes)
        self.assertIsNone(revu.overlap)
        self.assertEqual(apres["grave"].state, "ok")

    def test_a_qui_s_adresse_la_proposition_du_grave(self):
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")
        dispute = dict(overlap_need=5.0, source=1)
        # La batterie et la basse : la pompe sur la basse, réglée sur ce
        # qu'il faut retirer — cinq décibels, et trois de sûreté, des douze
        # qu'elle retire à fond.
        vu = lue(p, overlap=(1, 2, 44.2, 88.4, 2.0), **dispute)
        constat = juge(p, vu)["grave"].finding
        self.assertEqual((constat.uid, constat.other), (2, 1))
        self.assertEqual([fix.key for fix in constat.fixes], ["pompe"])
        self.assertEqual(
            guide.preview(p, constat, "pompe").mix.strips[2].duck, 0.7)
        self.assertIn("44", constat.text)
        self.assertIn("88", constat.text)
        self.assertIn("2,0 dB", constat.text)
        # La batterie et les accords : un passe-haut sur les accords — ils
        # n'ont pas besoin de ce grave —, ou la pompe.
        grave = spectre({62.5: -20.0, 1000.0: -20.0})
        vu = lue(p, {3: dict(spectrum=grave)},
                 overlap=(1, 3, 44.2, 88.4, 2.0), **dispute)
        constat = juge(p, vu)["grave"].finding
        self.assertEqual((constat.uid, constat.other), (3, 1))
        self.assertEqual([fix.key for fix in constat.fixes],
                         ["passe_haut", "pompe"])
        self.assertEqual([fix.opinion for fix in constat.fixes],
                         [True, False])
        # Un passe-haut à 100 Hz retire près de neuf décibels à 62 Hz : les
        # cinq qu'il faut, et un de sûreté ; à 80 Hz il n'en retirait pas
        # six.
        essai = guide.preview(p, constat, "passe_haut")
        self.assertEqual(essai.mix.strips[3].low_cut, 100.0)
        self.assertIn("100 Hz", constat.fixes[0].label)
        self.assertEqual(essai.mix.strips[3].duck, 0.0)
        self.assertEqual(
            guide.preview(p, constat, "pompe").mix.strips[3].duck, 0.7)
        # Plus à retirer : plus haut.
        vu.overlap_need = 12.0
        constat = juge(p, vu)["grave"].finding
        self.assertEqual(guide.preview(p, constat, "passe_haut")
                         .mix.strips[3].low_cut, 150.0)
        # La basse et la mélodie : un passe-haut sur la mélodie ; pas de
        # pompe, elle ne suit que la batterie.
        vu = lue(p, {4: dict(spectrum=grave)},
                 overlap=(2, 4, 88.4, 140.3, 1.7), **dispute)
        constat = juge(p, vu)["grave"].finding
        self.assertEqual((constat.uid, constat.other), (4, 2))
        self.assertEqual([fix.key for fix in constat.fixes], ["passe_haut"])
        # Son libellé se lit entier dans son bouton, et dans « Garder
        # « … » » — vu sur son brouillon : « Un passe-haut à 180 Hz sur
        # Mél… ».
        libelle = constat.fixes[0].label
        self.assertRegex(libelle, r"^Passe-haut \d+ Hz sur Mélodie$")
        self.assertLessEqual(len(libelle), 30)

    def test_ce_que_le_grave_ne_releve_pas(self):
        # Deux batteries dans le même grave : une superposition voulue.
        p = morceau("Batterie", "Batterie", "Basse")
        vu = lue(p, overlap=(1, 2, 44.2, 88.4, 2.0), overlap_need=5.0,
                 source=1)
        self.assertEqual(juge(p, vu)["grave"].state, "ok")
        # La pompe ne suit que la piste qui la commande : contre une autre
        # batterie, le guide n'a rien à proposer à la basse et se tait.
        vu = lue(p, overlap=(2, 3, 44.2, 88.4, 2.0), overlap_need=5.0,
                 source=1)
        self.assertEqual(juge(p, vu)["grave"].state, "ok")
        # Une piste de la mesure qui n'est plus dans le projet.
        vu = lue(p, overlap=(1, 9, 44.2, 88.4, 2.0), overlap_need=5.0,
                 source=1)
        self.assertEqual(juge(p, vu)["grave"].state, "ok")

    def test_la_pompe_deja_posee(self):
        p = morceau("Batterie", "Basse", "Accords")
        vu = lue(p, overlap=(1, 2, 44.2, 88.4, 2.0), overlap_need=5.0,
                 source=1)
        # Elle est déjà là où le guide l'aurait mise, et le grave se
        # dispute encore : un quart de plus.
        p.mix.strip(2).duck = 0.7
        constat = juge(p, vu)["grave"].finding
        self.assertEqual(
            guide.preview(p, constat, "pompe").mix.strips[2].duck, 0.95)
        p.mix.strip(2).duck = 0.9
        constat = juge(p, vu)["grave"].finding
        self.assertEqual(
            guide.preview(p, constat, "pompe").mix.strips[2].duck, 1.0)
        # À fond : le guide a été suivi jusqu'au bout. Il n'a plus rien à
        # proposer, et ne redit pas un constat sans issue : le point compte
        # comme réglé. Mesuré sur les 66 morceaux composés : ce qui reste
        # alors « disputé » tient à un ou deux décibels, sous la queue du
        # coup.
        p.mix.strip(2).duck = 1.0
        point = juge(p, vu)["grave"]
        self.assertEqual((point.state, point.finding), ("ok", None))
        # Beaucoup à retirer : la pompe s'arrête à sa butée.
        p.mix.strip(2).duck = 0.0
        vu.overlap_need = 11.0
        constat = juge(p, vu)["grave"].finding
        self.assertEqual(
            guide.preview(p, constat, "pompe").mix.strips[2].duck, 1.0)
        # Peu : jamais moins d'un quart.
        vu.overlap_need = 0.0
        constat = juge(p, vu)["grave"].finding
        self.assertEqual(
            guide.preview(p, constat, "pompe").mix.strips[2].duck, 0.25)

    def test_le_grave_dispute_se_tait_quand_tout_est_pose(self):
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")
        grave = spectre({62.5: -20.0, 1000.0: -20.0})

        def propositions(premiere, seconde):
            vu = lue(p, {seconde: dict(spectrum=grave)},
                     overlap=(premiere, seconde, 44.2, 88.4, 2.0),
                     overlap_need=5.0, source=1)
            constat = juge(p, vu)["grave"].finding
            return None if constat is None \
                else [fix.key for fix in constat.fixes]

        # La batterie et les accords : le passe-haut en butée, il reste la
        # pompe — c'est elle que le guide conseille alors ; la pompe à
        # fond, il reste le passe-haut ; les deux : plus rien à dire.
        self.assertEqual(propositions(1, 3), ["passe_haut", "pompe"])
        p.mix.strip(3).low_cut = 400.0
        self.assertEqual(propositions(1, 3), ["pompe"])
        vu = lue(p, {3: dict(spectrum=grave)},
                 overlap=(1, 3, 44.2, 88.4, 2.0), overlap_need=5.0, source=1)
        self.assertTrue(juge(p, vu)["grave"].finding.fixes[0].opinion)
        p.mix.strip(3).duck = 1.0
        self.assertIsNone(propositions(1, 3))
        p.mix.strip(3).low_cut = 0.0
        self.assertEqual(propositions(1, 3), ["passe_haut"])
        # La basse et la mélodie : le passe-haut seul ; en butée, rien.
        self.assertEqual(propositions(2, 4), ["passe_haut"])
        p.mix.strip(4).low_cut = 400.0
        self.assertIsNone(propositions(2, 4))

    def test_la_basse_et_une_autre_piste_pour_de_bon(self):
        """Sans batterie : la basse et les accords dans le même grave — un
        passe-haut sur les accords, et le grave se partage."""
        p = morceau("Basse", "Accords", "Mélodie")
        pistes = {1: sinus(70.0, amplitude=0.4),
                  2: sinus(80.0, amplitude=0.3)
                  + bruit_bande(400.0, 2000.0, amplitude=0.2),
                  3: bruit_bande(1000.0, 4000.0, graine=4)}
        points, vu = les_points(p, pistes, source=None)
        self.assertEqual(vu.overlap[:2], (1, 2))
        constat = points["grave"].finding
        self.assertEqual((constat.uid, constat.other), (2, 1))
        self.assertEqual([fix.key for fix in constat.fixes], ["passe_haut"])
        guide.apply(p, constat, "passe_haut")
        self.assertGreaterEqual(p.mix.strips[2].low_cut, 100.0)
        apres, revu = les_points(p, pistes, source=None)
        self.assertIsNone(revu.overlap)
        self.assertEqual(apres["grave"].state, "ok")

    def test_une_piste_qui_porte_du_grave(self):
        """Ni la basse ni la batterie, et les deux tiers de son énergie
        sous 120 Hz."""
        p = morceau("Batterie", "Basse", "Accords")
        pistes = {1: bruit_bande(3000.0, 9000.0, graine=9),
                  2: sinus(180.0),
                  3: sinus(90.0, amplitude=0.1)
                  + bruit_bande(400.0, 2000.0, amplitude=0.25)}
        points, vu = les_points(p, pistes)
        self.assertIsNone(vu.overlap)
        self.assertGreater(vu.tracks[3].low, 0.5)
        self.assertEqual(points["grave"].state, "voir")
        constat = points["grave"].finding
        self.assertEqual((constat.kind, constat.verdict, constat.uid),
                         ("mix_grave", guide.LISTEN, 3))
        self.assertIn("Accords", constat.title)
        self.assertIn("%d %%" % round(100 * vu.tracks[3].low), constat.text)
        self.assertEqual([fix.key for fix in constat.fixes], ["passe_haut"])
        guide.apply(p, constat, "passe_haut")
        coupe = p.mix.strips[3].low_cut
        self.assertGreaterEqual(coupe, 100.0)
        self.assertLess(coupe, 400.0)
        self.assertIn("%d Hz" % coupe, constat.fixes[0].label)
        apres, revu = les_points(p, pistes)
        self.assertLess(revu.tracks[3].low, 0.25)
        self.assertEqual(apres["grave"].state, "ok")

    def test_le_grave_d_une_piste_ne_gene_que_s_il_compte(self):
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")
        basse = dict(low=0.9, spectrum=spectre({62.5: -20.0}))

        def accords(part, niveau=-22.0, bande=78.7, **console):
            for champ, valeur in console.items():
                setattr(p.mix.strip(3), champ, valeur)
            vu = lue(p, {2: basse, 3: dict(low=part, spectrum=spectre(
                {bande: niveau, 1000.0: -20.0}))})
            return juge(p, vu)["grave"]

        # Trente pour cent de grave, presque aussi fort que celui de la
        # basse : à voir.
        self.assertEqual(accords(0.30).state, "voir")
        self.assertEqual(accords(0.30).finding.uid, 3)
        # Vingt pour cent : rien.
        self.assertEqual(accords(0.20).state, "ok")
        # Dix décibels sous le grave de la basse, il encombre encore ;
        # quinze, il ne gêne plus personne.
        self.assertEqual(accords(0.30, -30.0).state, "voir")
        self.assertEqual(accords(0.30, -35.0).state, "ok")
        # Le grave s'arrête à 120 Hz : la même énergie à 157 Hz n'en est
        # pas ; dans la bande à cheval (111 à 140 Hz), le tiers seulement.
        self.assertEqual(accords(0.30, -22.0, bande=157.5).state, "ok")
        self.assertEqual(accords(0.30, -28.0, bande=125.0).state, "ok")
        self.assertEqual(accords(0.30, -22.0, bande=125.0).state, "voir")
        # Le passe-haut déjà en butée : la console n'y peut plus rien, et
        # le guide dit où cela se règle.
        avec = accords(0.30).finding
        self.assertEqual([fix.key for fix in avec.fixes], ["passe_haut"])
        butee = accords(0.30, low_cut=400.0).finding
        self.assertEqual(butee.fixes, [])
        self.assertNotEqual(butee.text, avec.text)
        self.assertIn("Développer", butee.text)
        p.mix.strip(3).low_cut = 0.0
        # La basse et la batterie portent le grave : c'est leur rôle.
        vu = lue(p, {1: dict(low=0.7), 2: basse})
        self.assertEqual(juge(p, vu)["grave"].state, "ok")
        # Sans basse, la piste grave en tient lieu.
        p = morceau("Batterie", "Accords", "Mélodie")
        vu = lue(p, {2: dict(low=0.6, spectrum=spectre({78.7: -20.0}))})
        self.assertEqual(juge(p, vu)["grave"].state, "ok")

    def test_le_passe_haut_se_choisit_sur_le_spectre(self):
        """Assez haut pour ramener le grave sous quinze pour cent, pas
        plus."""
        p = morceau("Batterie", "Basse", "Accords")
        basse = dict(low=0.9, spectrum=spectre({62.5: -20.0}))

        def coupe(niveaux: dict, part: float) -> float:
            vu = lue(p, {2: basse, 3: dict(low=part,
                                           spectrum=spectre(niveaux))})
            constat = juge(p, vu)["grave"].finding
            return guide.preview(p, constat, "passe_haut").mix.strips[3] \
                .low_cut

        # Autant d'énergie à 79 Hz qu'à 1 kHz : la moitié dans le grave.
        # Un passe-haut à 120 Hz en retire huit décibels — il en reste
        # 13 % ; à 100 Hz il en restait plus de 20.
        self.assertEqual(coupe({78.7: -20.0, 1000.0: -20.0}, 0.5), 120.0)
        # Dix fois plus à 79 Hz : il faut monter à 220 Hz.
        self.assertEqual(coupe({78.7: -10.0, 1000.0: -20.0}, 0.9), 220.0)
        # Presque tout dans le grave : le passe-haut s'arrête à sa butée.
        self.assertEqual(coupe({78.7: 0.0, 1000.0: -40.0}, 0.99), 400.0)
        # Un passe-haut déjà posé compte : le spectre mesuré en porte déjà
        # l'effet, et la proposition part de lui — à 100 Hz, il faut monter
        # à 180 pour retirer les sept décibels et demi de plus.
        p.mix.strip(3).low_cut = 100.0
        self.assertEqual(coupe({78.7: -20.0, 1000.0: -20.0}, 0.5), 180.0)

    def test_un_defaut_range_laisse_voir_le_suivant(self):
        p = morceau("Batterie", "Basse", "Accords")
        vu = lue(p, {2: dict(low=0.9, spectrum=spectre({62.5: -20.0})),
                     3: dict(low=0.5, spectrum=spectre({78.7: -20.0,
                                                        1000.0: -20.0}))},
                 overlap=(1, 2, 44.2, 88.4, 2.0), overlap_need=5.0, source=1)
        premier = juge(p, vu)["grave"].finding
        self.assertEqual(premier.uid, 2)
        guide.accept(p, premier)
        second = juge(p, vu)["grave"].finding
        self.assertEqual(second.uid, 3)
        self.assertNotEqual(second.ident, premier.ident)
        guide.accept(p, second)
        point = juge(p, vu)["grave"]
        self.assertEqual((point.state, point.finding), ("ok", None))
        # Une autre dispute — la batterie contre les accords, plus contre
        # la basse — est un autre constat : celle qu'on a dite voulue ne la
        # range pas.
        vu.overlap = (1, 3, 44.2, 88.4, 2.0)
        autre = juge(p, vu)["grave"].finding
        self.assertEqual((autre.uid, autre.other), (3, 1))
        self.assertNotIn(autre.ident, (premier.ident, second.ident))

    # -- 4. l'espace --------------------------------------------------------- #

    def test_tout_est_sec(self):
        p, pistes = melange()
        p.mix.strip(3).reverb = 0.0
        points, _vu = les_points(p, pistes)
        self.assertEqual(etats(points), {
            "niveaux": "ok", "place": "ok", "grave": "ok", "espace": "voir",
            "marge": "ok"})
        constat = points["espace"].finding
        self.assertEqual((constat.kind, constat.stage, constat.verdict),
                         ("mix_espace", 3, guide.LISTEN))
        self.assertIsNone(constat.uid)
        self.assertEqual([fix.key for fix in constat.fixes],
                         ["piece", "echo", "tout"])
        self.assertEqual([fix.opinion for fix in constat.fixes],
                         [True, False, False])
        self.assertIn("Mélodie", constat.fixes[1].label)
        # Une même pièce pour les accords et la mélodie ; la batterie et la
        # basse restent sèches.
        piece = guide.preview(p, constat, "piece").mix
        self.assertEqual(reglages(piece, "reverb"), {3: 0.1, 4: 0.1})
        self.assertEqual(reglages(piece, "echo"), {3: 0.0, 4: 0.0})
        echo = guide.preview(p, constat, "echo").mix
        self.assertEqual(reglages(echo, "echo"), {3: 0.0, 4: 0.25})
        self.assertEqual(reglages(echo, "reverb"), {3: 0.0, 4: 0.0})
        tout = guide.preview(p, constat, "tout").mix
        self.assertEqual((reglages(tout, "reverb"), reglages(tout, "echo")),
                         ({3: 0.1, 4: 0.1}, {3: 0.0, 4: 0.25}))
        for cle in ("piece", "echo", "tout"):
            essai = guide.preview(p, constat, cle)
            self.assertEqual(les_points(essai, pistes)[0]["espace"].state,
                             "ok", cle)

    def test_ce_qui_n_est_pas_sec(self):
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")
        secs = {numero: dict(wet=0.0) for numero in (1, 2, 3, 4)}
        self.assertEqual(juge(p, lue(p, secs))["espace"].state, "voir")
        # Un son qui porte déjà sa réverbération — le cran 8 du Deluge.
        self.assertEqual(juge(p, lue(p, {**secs, 3: dict(wet=0.025)}))
                         ["espace"].state, "ok")
        # Au cran 7, presque rien : le morceau reste sec.
        self.assertEqual(juge(p, lue(p, {**secs, 3: dict(wet=0.0196)}))
                         ["espace"].state, "voir")
        # Un envoi de la console suffit, à la réverbération ou à l'écho.
        for champ in ("reverb", "echo"):
            setattr(p.mix.strip(4), champ, 0.05)
            self.assertEqual(juge(p, lue(p, secs))["espace"].state, "ok",
                             champ)
            setattr(p.mix.strip(4), champ, 0.0)
        # Une batterie et une basse seules restent sèches : c'est leur
        # place.
        p = morceau("Batterie", "Basse")
        self.assertEqual(juge(p, lue(p, secs))["espace"].state, "ok")
        # L'écho va à la mélodie, même derrière un arpège.
        p = morceau("Batterie", "Accords", "Arpège", "Mélodie")
        constat = juge(p, lue(p, secs))["espace"].finding
        self.assertEqual(
            reglages(guide.preview(p, constat, "echo").mix, "echo"),
            {4: 0.25})
        # Sans mélodie, l'écho va à l'arpège ; sans arpège, aux accords.
        p = morceau("Batterie", "Accords", "Arpège")
        constat = juge(p, lue(p, secs))["espace"].finding
        self.assertEqual(
            reglages(guide.preview(p, constat, "echo").mix, "echo"),
            {3: 0.25})
        p = morceau("Batterie", "Accords")
        constat = juge(p, lue(p, secs))["espace"].finding
        self.assertEqual(
            reglages(guide.preview(p, constat, "echo").mix, "echo"),
            {2: 0.25})

    def test_tout_baigne(self):
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")
        for numero in (2, 3, 4):
            p.mix.strip(numero).reverb = 0.7
        p.mix.strip(1).reverb = 0.2
        constat = juge(p, lue(p))["espace"].finding
        self.assertEqual((constat.kind, constat.verdict),
                         ("mix_espace", guide.LISTEN))
        self.assertIn("3", constat.text)
        self.assertEqual([fix.key for fix in constat.fixes], ["moins"])
        guide.apply(p, constat, "moins")
        self.assertEqual(reglages(p.mix, "reverb"),
                         {1: 0.1, 2: 0.35, 3: 0.35, 4: 0.35})
        self.assertEqual(juge(p, lue(p))["espace"].state, "ok")
        # Deux pistes seulement, ou trois à 0,6 tout juste : rien.
        for numero in (2, 3, 4):
            p.mix.strip(numero).reverb = 0.6
        self.assertEqual(juge(p, lue(p))["espace"].state, "ok")
        p.mix.strip(2).reverb = p.mix.strip(3).reverb = 0.9
        p.mix.strip(4).reverb = 0.0
        self.assertEqual(juge(p, lue(p))["espace"].state, "ok")
        # « Sec » et « noyé » sont deux constats : ranger l'un ne range pas
        # l'autre.
        p.mix.strip(4).reverb = 0.9
        noye = juge(p, lue(p))["espace"].finding
        q = morceau("Batterie", "Basse", "Accords", "Mélodie")
        sec = juge(q, lue(q, {n: dict(wet=0.0) for n in (1, 2, 3, 4)})
                   )["espace"].finding
        self.assertNotEqual(noye.ident, sec.ident)

    # -- 5. la marge --------------------------------------------------------- #

    def test_le_melange_sature_la_sortie(self):
        p, pistes = melange()
        p.mix.master.machine = True
        p.mix.master.gain = round(p.mix.master.gain + 11.0, 1)
        avant = reglages(p.mix, "gain")
        points, vu = les_points(p, pistes)
        self.assertAlmostEqual(vu.sum_peak, 5.0, delta=0.2)
        self.assertEqual(points["marge"].state, "voir")
        constat = points["marge"].finding
        # Une « erreur probable » : la sortie du Deluge écrête.
        self.assertEqual((constat.kind, constat.stage, constat.verdict),
                         ("mix_marge", 3, guide.ERROR))
        self.assertEqual([fix.key for fix in constat.fixes],
                         ["marge3", "marge6"])
        self.assertEqual([fix.opinion for fix in constat.fixes],
                         [True, False])
        self.assertTrue(constat.fixes[0].label.startswith(
            "Baisser l'ensemble de "))
        for cle, crete in (("marge3", -3.0), ("marge6", -6.0)):
            essai = guide.preview(p, constat, cle)
            apres, revu = les_points(essai, pistes)
            # Au demi-décibel du bouton, jamais au-dessus de la cible.
            self.assertLessEqual(revu.sum_peak, crete + 0.05, cle)
            self.assertGreater(revu.sum_peak, crete - 0.6, cle)
            self.assertEqual(apres["marge"].state, "ok", cle)
            # Seule la sortie a bougé.
            self.assertEqual(reglages(essai.mix, "gain"), avant)

    def test_les_seuils_de_la_marge(self):
        p = morceau("Batterie", "Basse")

        def marge(crete, sortie=True, apres=None):
            p.mix.master.machine = sortie
            vu = lue(p, sum_peak=crete,
                     machine_peak=crete - 0.4 if apres is None else apres)
            return juge(p, vu)["marge"]

        for crete in (-17.5, -6.0, -0.1, 0.0):
            self.assertEqual(marge(crete).state, "ok", crete)
        # Au-dessus de la pleine échelle : à écouter ; trois décibels plus
        # haut, la sortie du Deluge allumée : une erreur probable.
        for crete, verdict in ((0.5, guide.LISTEN), (3.0, guide.LISTEN),
                               (3.5, guide.ERROR), (11.0, guide.ERROR)):
            constat = marge(crete).finding
            self.assertEqual(constat.verdict, verdict, crete)
            self.assertEqual([fix.key for fix in constat.fixes],
                             ["marge3", "marge6"])
        # Sortie du Deluge éteinte, rien n'y sature : le limiteur
        # travaille, c'est à écouter.
        self.assertEqual(marge(3.5, sortie=False).finding.verdict,
                         guide.LISTEN)
        # Allumée, mais elle n'a pas écrêté : à écouter aussi.
        self.assertEqual(marge(3.5, apres=-1.0).finding.verdict,
                         guide.LISTEN)
        # Les deux se nomment autrement : ranger l'une ne range pas l'autre.
        self.assertNotEqual(marge(3.5).finding.ident,
                            marge(2.0).finding.ident)
        self.assertNotEqual(marge(3.5).finding.title,
                            marge(2.0).finding.title)
        # La baisse se dit au demi-décibel, arrondie vers le haut : de +2,2
        # à −3, cinq et demi.
        constat = marge(2.2).finding
        self.assertEqual([fix.label for fix in constat.fixes],
                         ["Baisser l'ensemble de 5,5 dB",
                          "Baisser l'ensemble de 8,5 dB"])
        self.assertEqual(guide.preview(p, constat, "marge3").mix.master.gain,
                         -5.5)
        self.assertIn("2,2", constat.text)

    def test_un_melange_tres_bas(self):
        p = morceau("Batterie", "Basse")
        p.mix.master.gain = -20.0
        vu = lue(p, sum_peak=-18.6, machine_peak=-18.6)
        constat = juge(p, vu)["marge"].finding
        self.assertEqual((constat.kind, constat.verdict),
                         ("mix_marge", guide.LISTEN))
        self.assertEqual([fix.key for fix in constat.fixes], ["monter"])
        # Jusqu'à −6 dBFS, arrondi vers le bas : douze et demi.
        self.assertEqual(constat.fixes[0].label,
                         "Monter l'ensemble de 12,5 dB")
        self.assertEqual(guide.preview(p, constat, "monter").mix.master.gain,
                         -7.5)
        self.assertIn("-18,6", constat.text)
        # La sortie ne monte pas plus haut que sa butée.
        p.mix.master.gain = 5.0
        constat = juge(p, vu)["marge"].finding
        self.assertEqual(constat.fixes[0].label,
                         "Monter l'ensemble de 7,0 dB")
        self.assertEqual(guide.preview(p, constat, "monter").mix.master.gain,
                         mixer.GAIN_MAX)
        # En butée : plus rien à proposer.
        p.mix.master.gain = mixer.GAIN_MAX
        self.assertEqual(juge(p, vu)["marge"].finding.fixes, [])
        # −18 tout juste : rien.
        self.assertEqual(juge(p, lue(p, sum_peak=-18.0))["marge"].state,
                         "ok")
        # Une sortie tirée jusqu'au silence : rien à mesurer, rien à dire.
        self.assertEqual(juge(p, lue(p, sum_peak=mixer.FLOOR))["marge"]
                         .state, "ok")

    def test_un_melange_tres_bas_pour_de_bon(self):
        p, pistes = melange()
        p.mix.master.gain = round(p.mix.master.gain - 14.0, 1)
        points, vu = les_points(p, pistes)
        self.assertAlmostEqual(vu.sum_peak, -20.0, delta=0.2)
        constat = points["marge"].finding
        guide.apply(p, constat, "monter")
        apres, revu = les_points(p, pistes)
        self.assertLessEqual(revu.sum_peak, -5.95)
        self.assertGreater(revu.sum_peak, -6.6)
        self.assertEqual(apres["marge"].state, "ok")

    # -- voulu, appris ------------------------------------------------------- #

    def test_c_est_voulu_range_le_constat(self):
        p, pistes = melange(ecarts={"Mélodie": 4.0})
        points, _vu = les_points(p, pistes)
        constat = points["niveaux"].finding
        guide.accept(p, constat)
        self.assertIn(constat.ident, p.guide_ok)
        apres, _vu = les_points(p, pistes)
        # Le point compte comme réglé.
        self.assertEqual((apres["niveaux"].state, apres["niveaux"].finding),
                         ("ok", None))
        # Une autre piste qui s'écarte à son tour : c'est un autre constat.
        pistes[2] = (pistes[2] * 10.0 ** (-11.0 / 20.0)).astype(np.float32)
        encore, _vu = les_points(p, pistes)
        self.assertEqual(encore["niveaux"].state, "voir")
        self.assertEqual(encore["niveaux"].finding.data["tracks"], [2, 4])

    def test_la_memoire_adoucit_ce_qu_on_contredit_souvent(self):
        p = morceau("Batterie", "Basse")
        p.mix.master.machine = True
        vu = lue(p, sum_peak=5.0, machine_peak=4.0)
        memoire = guide.Memory()
        constat = juge(p, vu, memoire)["marge"].finding
        self.assertEqual(constat.verdict, guide.ERROR)
        sans = len(constat.excuses)
        for _fois in range(10):
            memoire.accept_kind("mix_marge")
        constat = juge(p, vu, memoire)["marge"].finding
        self.assertEqual(constat.verdict, guide.LISTEN)
        self.assertEqual(len(constat.excuses), sans + 1)
        self.assertIn("10 fois", constat.excuses[-1])
        # Un autre genre de constat n'en est pas adouci.
        p.mix.master.machine = False
        vu = lue(p, {2: dict(correlation=-0.9)})
        self.assertEqual(juge(p, vu, memoire)["place"].finding.verdict,
                         guide.ERROR)

    def test_une_piste_disparue_depuis_la_mesure(self):
        """La mesure tourne dans un fil : une piste retirée entre-temps ne
        fait rien lever, et ne se juge pas."""
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")
        vu = lue(p, {4: dict(level=10.0, correlation=-1.0, low=0.9)})
        atelier.remove_track(p, 4)
        points = juge(p, vu)
        self.assertEqual(etats(points), dict.fromkeys(mixing.MIX_POINTS,
                                                      "ok"))

    def test_ce_que_les_sons_envoient_deja_a_la_reverberation(self):
        from delugeapp.core.fixedpoint import from_display
        from delugeapp.core.model import Kit, KitRow, Sound

        p = atelier.new_project(atelier.Style(genre="house", seed=2),
                                structure=False)
        basse = next(t for t in p.tracks if t.part == "Basse")
        accords = next(t for t in p.tracks if t.part == "Accords")
        batterie = next(t for t in p.tracks if t.is_drums)
        # Sans carte, la batterie n'a pas de kit : rien.
        self.assertEqual(mixing.sound_wets(p)[batterie.uid], 0.0)
        # L'envoi du Deluge suit la loi de son volume : le cran 25 envoie
        # le quart de ce qu'envoie le cran 50.
        basse.preset.sound.set_param("reverbAmount", from_display(25))
        accords.preset.sound.set_param("reverbAmount", from_display(7))
        batterie.kit = Kit(name="ESSAI", rows=[
            KitRow("KICK", Sound()), KitRow("SNARE", Sound()),
            KitRow("HATC", Sound())])
        batterie.kit.rows[1].sound.set_param("reverbAmount",
                                             from_display(50))
        envois = mixing.sound_wets(p)
        self.assertEqual(sorted(envois), sorted(t.uid for t in p.tracks))
        self.assertAlmostEqual(envois[basse.uid], 0.25, places=3)
        # Le cran 7 : sous le seuil du « sec » ; le cran 8 : au-dessus.
        self.assertLess(envois[accords.uid], 0.02)
        accords.preset.sound.set_param("reverbAmount", from_display(8))
        self.assertGreater(mixing.sound_wets(p)[accords.uid], 0.02)
        # Un kit : la plus mouillée de ses rangées.
        self.assertAlmostEqual(envois[batterie.uid], 1.0, places=3)
        # Une piste sans son à elle : rien.
        midi = atelier.add_track(p, "midi", "Mélodie", channel=2, clip=False)
        self.assertEqual(mixing.sound_wets(p)[midi.uid], 0.0)


# --------------------------------------------------------------------------- #
# Les trois points du mastering
# --------------------------------------------------------------------------- #

def trois(p, mesure_du_morceau, **options) -> dict:
    """Les points du mastering, par clé."""
    return {point.key: point for point in mixing.master_points(
        p, mesure_du_morceau, **options)}


def remesure(p, pistes) -> mixer.SongMeasure:
    return mixer.measure_song(pistes, p.mix, 120.0)


class TestLesTroisPointsDuMastering(unittest.TestCase):
    """La couleur, le niveau, les crêtes — sur le morceau entier."""

    def test_un_morceau_pret_n_appelle_rien(self):
        p = morceau("Batterie", "Basse")
        self.assertEqual(p.mix.master.target, "streaming")
        avant = (p.mix.master.tone, p.mix.master.drive, p.mix.master.target)
        points = trois(p, entier())
        self.assertEqual(mixing.MASTER_POINTS,
                         ("couleur", "niveau", "cretes"))
        self.assertEqual(tuple(points), mixing.MASTER_POINTS)
        self.assertEqual(etats(points),
                         dict.fromkeys(mixing.MASTER_POINTS, "ok"))
        self.assertTrue(all(point.finding is None
                            for point in points.values()))
        self.assertEqual([point.title for point in points.values()],
                         ["La couleur", "Le niveau", "Les crêtes"])
        self.assertEqual((p.mix.master.tone, p.mix.master.drive,
                          p.mix.master.target), avant)

    def test_sans_mesure_trois_points_en_attente(self):
        p = morceau("Batterie", "Basse")
        for rien in (None, mixer.SongMeasure()):
            points = mixing.master_points(p, rien)
            self.assertEqual([point.key for point in points],
                             list(mixing.MASTER_POINTS))
            self.assertEqual({point.state for point in points}, {"attente"})
            self.assertTrue(all(point.finding is None for point in points))

    # -- 1. la couleur ------------------------------------------------------- #

    def test_un_morceau_sourd_un_morceau_brillant(self):
        p = morceau("Batterie", "Basse")
        # À moins de trois décibels par décade de la cible : rien.
        for pente in (-7.9, -5.0, -2.1):
            self.assertEqual(trois(p, entier(pente))["couleur"].state, "ok",
                             pente)
        sourd = trois(p, entier(-8.1))["couleur"].finding
        self.assertEqual((sourd.kind, sourd.stage, sourd.verdict),
                         ("master_couleur", 4, guide.LISTEN))
        self.assertIn("8,1", sourd.text)
        self.assertEqual([fix.key for fix in sourd.fixes], ["ton"])
        self.assertTrue(sourd.fixes[0].opinion)
        # Le ton de la sortie corrige 2,7 dB par décade au plus : ici, il
        # va à fond vers le brillant.
        self.assertEqual(guide.preview(p, sourd, "ton").mix.master.tone, 1.0)
        brillant = trois(p, entier(-1.9))["couleur"].finding
        self.assertEqual(guide.preview(p, brillant, "ton").mix.master.tone,
                         -1.0)
        self.assertNotEqual(sourd.title, brillant.title)
        self.assertNotEqual(sourd.fixes[0].label, brillant.fixes[0].label)
        self.assertNotEqual(sourd.ident, brillant.ident)
        # Un ton déjà posé : la proposition part de lui, et ne corrige que
        # ce qu'il faut — 3,5 dB par décade en demandent 1,3.
        p.mix.master.tone = -0.8
        self.assertEqual(guide.preview(
            p, trois(p, entier(-8.5))["couleur"].finding, "ton")
            .mix.master.tone, 0.5)
        # Déjà à fond : le guide le dit, et renvoie au mixage.
        p.mix.master.tone = 1.0
        butee = trois(p, entier(-8.5))["couleur"].finding
        self.assertEqual(butee.fixes, [])
        self.assertNotEqual(butee.text, sourd.text)
        self.assertIn("mixage", butee.text)
        # Un spectre qu'on ne peut pas lire ne dit rien.
        p.mix.master.tone = 0.0
        vide = entier()
        vide.spectrum = ((), ())
        self.assertEqual(trois(p, vide)["couleur"].state, "ok")
        # Trop peu de bandes pour y lire une pente : rien non plus.
        court = entier(-9.0)
        court.spectrum = (court.spectrum[0][:9], court.spectrum[1][:9])
        self.assertIsNone(mixing.spectrum_slope(court.spectrum))
        self.assertEqual(trois(p, court)["couleur"].state, "ok")
        # Les bandes où rien ne sonne ne comptent pas : un morceau sans
        # rien au-dessus de 5 kHz se juge sur ce qu'il a.
        borne = entier(-5.0)
        borne.spectrum = (borne.spectrum[0], tuple(
            niveau if frequence < 5000.0 else mixer.FLOOR
            for frequence, niveau in zip(*borne.spectrum)))
        self.assertAlmostEqual(mixing.spectrum_slope(borne.spectrum), -5.0,
                               places=6)
        self.assertEqual(trois(p, borne)["couleur"].state, "ok")
        # La pente se lit de 50 Hz à 10 kHz : ce qui se passe plus bas ou
        # plus haut n'y change rien…
        dehors = entier(-5.0)
        dehors.spectrum = (dehors.spectrum[0], tuple(
            niveau if 50.0 <= frequence <= 10000.0 else niveau - 40.0
            for frequence, niveau in zip(*dehors.spectrum)))
        self.assertAlmostEqual(mixing.spectrum_slope(dehors.spectrum), -5.0,
                               places=6)
        # … mais toute la bande compte : un aigu qui s'effondre au-dessus
        # de 1 kHz fait un morceau sourd, même équilibré dessous.
        casse = entier(-5.0)
        casse.spectrum = (casse.spectrum[0], tuple(
            niveau if frequence <= 1000.0
            else niveau - 14.0 * math.log10(frequence / 1000.0)
            for frequence, niveau in zip(*casse.spectrum)))
        self.assertLess(mixing.spectrum_slope(casse.spectrum), -9.0)
        self.assertEqual(trois(p, casse)["couleur"].finding.title,
                         sourd.title)

    def test_la_couleur_contre_une_reference(self):
        p = morceau("Batterie", "Basse")
        reference = entier(-9.0)
        # Aussi sombre que la référence : rien à dire.
        self.assertEqual(
            trois(p, entier(-8.5), reference=reference)["couleur"].state,
            "ok")
        # Un morceau « équilibré » sonne brillant à côté d'elle.
        constat = trois(p, entier(-5.0), reference=reference)["couleur"] \
            .finding
        self.assertEqual(guide.preview(p, constat, "ton").mix.master.tone,
                         -1.0)
        self.assertIn("référence", constat.text)
        self.assertNotIn("référence",
                         trois(p, entier(-1.0))["couleur"].finding.text)
        # Une référence dont le spectre ne se lit pas : la cible habituelle.
        reference.spectrum = ((), ())
        self.assertEqual(
            trois(p, entier(-5.0), reference=reference)["couleur"].state,
            "ok")

    def test_le_ton_propose_regle_la_couleur_pour_de_bon(self):
        p = morceau("Mélodie")
        pistes = {1: bruit_pente(-9.0)}
        mesure_du_morceau = remesure(p, pistes)
        self.assertAlmostEqual(
            mixing.spectrum_slope(mesure_du_morceau.spectrum), -9.0,
            delta=0.5)
        point = trois(p, mesure_du_morceau)["couleur"]
        self.assertEqual(point.state, "voir")
        guide.apply(p, point.finding, "ton")
        self.assertEqual(p.mix.master.tone, 1.0)
        apres = remesure(p, pistes)
        self.assertAlmostEqual(mixing.spectrum_slope(apres.spectrum), -6.3,
                               delta=0.5)
        self.assertEqual(trois(p, apres)["couleur"].state, "ok")
        # Un bruit rose : zéro décibel par décade.
        self.assertAlmostEqual(mixing.spectrum_slope(
            remesure(morceau("Mélodie"), {1: bruit_rose(8.0, mono=True)})
            .spectrum), 0.0, delta=0.5)

    # -- 2. le niveau -------------------------------------------------------- #

    def test_le_niveau_loin_de_sa_cible(self):
        p = morceau("Batterie", "Basse")
        # À moins d'un LU de la cible de la destination (−14 LUFS) : rien.
        for niveau in (-14.9, -14.0, -13.1):
            self.assertEqual(trois(p, entier(niveau=niveau))["niveau"].state,
                             "ok", niveau)
        for niveau in (-15.1, -12.9):
            self.assertEqual(trois(p, entier(niveau=niveau))["niveau"].state,
                             "voir", niveau)
        bas = trois(p, entier(niveau=-17.2))["niveau"].finding
        self.assertEqual((bas.kind, bas.stage, bas.verdict),
                         ("master_niveau", 4, guide.LISTEN))
        self.assertIn("-17,2", bas.text)
        self.assertIn("-14", bas.text)
        self.assertEqual([fix.key for fix in bas.fixes], ["atteindre"])
        self.assertEqual(bas.fixes[0].label, "Atteindre -14 LUFS")
        self.assertTrue(bas.fixes[0].opinion)
        # Loin du plafond, un décibel poussé est un décibel de niveau : 3,2
        # à pousser, au demi-décibel du bouton.
        self.assertEqual(guide.preview(p, bas, "atteindre").mix.master.drive,
                         3.0)
        # Trop fort : la même proposition, dans l'autre sens.
        fort = trois(p, entier(niveau=-11.4))["niveau"].finding
        self.assertEqual(guide.preview(p, fort, "atteindre").mix.master
                         .drive, -2.5)
        self.assertNotEqual(fort.title, bas.title)
        self.assertNotEqual(fort.ident, bas.ident)
        # Le niveau déjà poussé compte.
        p.mix.master.drive = 4.0
        self.assertEqual(guide.preview(
            p, trois(p, entier(niveau=-17.2))["niveau"].finding, "atteindre")
            .mix.master.drive, 7.0)

    def test_le_niveau_calcule_est_la_proposition(self):
        """La page calcule, dans le fil de la mesure, le niveau à pousser
        pour atteindre la cible (``mixer.reach_target``) : c'est lui que le
        guide propose, plutôt que son estimation."""
        p = morceau("Batterie", "Basse")
        constat = trois(p, entier(niveau=-17.2), drive=4.7)["niveau"].finding
        self.assertEqual(guide.preview(p, constat, "atteindre").mix.master
                         .drive, 4.7)
        # Il n'y a rien à pousser de plus : rien à proposer.
        p.mix.master.drive = 4.7
        self.assertEqual(trois(p, entier(niveau=-17.2), drive=4.7)["niveau"]
                         .finding.fixes, [])

    def test_le_niveau_selon_la_destination(self):
        p = morceau("Batterie", "Basse")
        mesure_du_morceau = entier(niveau=-14.0)
        p.mix.master.target = "club"
        constat = trois(p, mesure_du_morceau)["niveau"].finding
        self.assertEqual(constat.fixes[0].label, "Atteindre -9 LUFS")
        self.assertEqual(guide.preview(p, constat, "atteindre").mix.master
                         .drive, 5.0)
        p.mix.master.target = "dynamique"
        self.assertEqual(guide.preview(
            p, trois(p, mesure_du_morceau)["niveau"].finding, "atteindre")
            .mix.master.drive, -4.0)
        # « Libre » ne vise rien.
        p.mix.master.target = "libre"
        for niveau in (-30.0, -14.0, -5.0):
            self.assertEqual(trois(p, entier(niveau=niveau))["niveau"].state,
                             "ok")
        # Les deux butées du bouton.
        p.mix.master.target = "streaming"
        self.assertEqual(guide.preview(
            p, trois(p, entier(niveau=-40.0))["niveau"].finding, "atteindre")
            .mix.master.drive, mixer.DRIVE_MAX)
        self.assertEqual(guide.preview(
            p, trois(p, entier(niveau=5.0))["niveau"].finding, "atteindre")
            .mix.master.drive, mixer.DRIVE_MIN)
        # En butée : plus rien à proposer, et le guide dit où cela se
        # règle — c'est le mélange qui est bas, sa marge se remonte à
        # l'étape Mixer.
        avec = trois(p, entier(niveau=-40.0))["niveau"].finding
        p.mix.master.drive = mixer.DRIVE_MAX
        butee = trois(p, entier(niveau=-40.0))["niveau"].finding
        self.assertEqual(butee.fixes, [])
        self.assertEqual(len(butee.doubts), len(avec.doubts) + 1)
        self.assertIn("étape Mixer", butee.text)
        self.assertNotIn("étape Mixer", avec.text)
        p.mix.master.drive = mixer.DRIVE_MIN
        fort = trois(p, entier(niveau=5.0))["niveau"].finding
        self.assertEqual(fort.fixes, [])
        self.assertIn("étape Mixer", fort.text)
        self.assertNotEqual(fort.text, butee.text)
        # Chacun dit dans quel sens : trop bas, la marge se remonte ; trop
        # fort, elle se baisse.
        self.assertIn("se remonte", butee.text)
        self.assertIn("se baisse", fort.text)

    def test_un_limiteur_qui_travaille_deja_ne_se_pousse_pas(self):
        """Sous sa cible, mais le limiteur retient déjà un décibel et demi :
        pousser davantage écraserait le morceau — le niveau compte comme
        réglé, c'est aux crêtes de parler. Sans cela, les deux points se
        renverraient la balle."""
        p = morceau("Batterie", "Basse")
        self.assertEqual(
            trois(p, entier(niveau=-17.0, limiteur=1.4))["niveau"].state,
            "voir")
        self.assertEqual(
            trois(p, entier(niveau=-17.0, limiteur=1.5))["niveau"].state,
            "ok")
        # Trop fort, il se baisse toujours.
        self.assertEqual(
            trois(p, entier(niveau=-11.0, limiteur=3.0))["niveau"].state,
            "voir")

    def test_atteindre_la_cible_pour_de_bon(self):
        p = morceau("Mélodie")
        pistes = {1: bruit_rose(8.0, amplitude=0.15, mono=True)}
        mesure_du_morceau = remesure(p, pistes)
        self.assertLess(mesure_du_morceau.integrated, -20.0)
        point = trois(p, mesure_du_morceau)["niveau"]
        self.assertEqual(point.state, "voir")
        guide.apply(p, point.finding, "atteindre")
        apres = remesure(p, pistes)
        self.assertAlmostEqual(apres.integrated, -14.0, delta=0.6)
        self.assertEqual(trois(p, apres)["niveau"].state, "ok")

    # -- 3. les crêtes ------------------------------------------------------- #

    def test_le_limiteur_ecrase_le_morceau(self):
        p = morceau("Batterie", "Basse")
        p.mix.master.drive = 6.0
        # Quatre décibels retenus en moyenne : encore rien.
        self.assertEqual(trois(p, entier(limiteur=4.0))["cretes"].state, "ok")
        self.assertEqual(trois(p, entier(limiteur=4.1))["cretes"].state,
                         "voir")
        constat = trois(p, entier(limiteur=5.8))["cretes"].finding
        self.assertEqual((constat.kind, constat.stage, constat.verdict),
                         ("master_cretes", 4, guide.LISTEN))
        self.assertIn("5,8 dB", constat.text)
        self.assertEqual([fix.key for fix in constat.fixes],
                         ["moins", "destination"])
        self.assertEqual([fix.opinion for fix in constat.fixes],
                         [True, False])
        # Pousser moins : de quoi ramener le limiteur vers deux décibels et
        # demi, au demi-décibel du dessus.
        self.assertEqual(constat.fixes[0].label, "Pousser 3,5 dB de moins")
        self.assertEqual(guide.preview(p, constat, "moins").mix.master.drive,
                         2.5)
        # Une destination moins forte : de l'écoute en ligne (−14 LUFS) au
        # mastering dynamique (−18), et quatre décibels de moins poussés.
        self.assertEqual(constat.fixes[1].label, "Viser -18 LUFS")
        essai = guide.preview(p, constat, "destination").mix.master
        self.assertEqual((essai.target, essai.drive), ("dynamique", 2.0))
        # Une plage de niveau très courte se dit, parmi ce qui fait douter.
        court = trois(p, entier(limiteur=5.8, plage=2.5))["cretes"].finding
        self.assertEqual(len(court.doubts), len(constat.doubts) + 1)
        self.assertIn("2,5 LU", court.doubts[-1])
        # Seule, elle ne dit rien : une boucle garde son niveau.
        self.assertEqual(
            trois(p, entier(limiteur=1.0, plage=1.5))["cretes"].state, "ok")

    def test_les_propositions_des_cretes_selon_la_destination(self):
        p = morceau("Batterie", "Basse")
        ecrase = entier(limiteur=6.0)

        def cles():
            return [(fix.key, fix.label)
                    for fix in trois(p, ecrase)["cretes"].finding.fixes]

        p.mix.master.target = "club"
        self.assertEqual(cles(), [("moins", "Pousser 3,5 dB de moins"),
                                  ("destination", "Viser -14 LUFS")])
        constat = trois(p, ecrase)["cretes"].finding
        essai = guide.preview(p, constat, "destination").mix.master
        self.assertEqual((essai.target, essai.drive), ("streaming", -5.0))
        # Rien de moins fort que « dynamique » ; « libre » ne vise rien.
        for destination in ("dynamique", "libre"):
            p.mix.master.target = destination
            self.assertEqual([cle for cle, _nom in cles()], ["moins"],
                             destination)
        # Le bouton déjà tout en bas : il ne descend plus.
        p.mix.master.drive = mixer.DRIVE_MIN
        self.assertEqual(cles(), [])
        p.mix.master.target = "club"
        self.assertEqual([cle for cle, _nom in cles()], ["destination"])
        self.assertEqual(guide.preview(
            p, trois(p, ecrase)["cretes"].finding, "destination")
            .mix.master.drive, mixer.DRIVE_MIN)

    def test_pousser_moins_soulage_le_limiteur_pour_de_bon(self):
        p = morceau("Mélodie")
        pistes = {1: bruit_rose(8.0, amplitude=0.5, mono=True)}
        p.mix.master.drive = 14.0
        p.mix.master.target = "club"
        mesure_du_morceau = remesure(p, pistes)
        self.assertGreater(mesure_du_morceau.limiter, 4.5)
        points = trois(p, mesure_du_morceau)
        self.assertEqual(points["cretes"].state, "voir")
        guide.apply(p, points["cretes"].finding, "moins")
        apres = remesure(p, pistes)
        self.assertLessEqual(apres.limiter, 4.0)
        self.assertGreater(apres.limiter, 1.5)
        self.assertEqual(trois(p, apres)["cretes"].state, "ok")

    def test_les_points_du_mastering_s_acceptent_et_s_apprennent(self):
        p = morceau("Batterie", "Basse")
        mesure_du_morceau = entier(pente=-9.0, niveau=-20.0, limiteur=0.0)
        points = trois(p, mesure_du_morceau)
        self.assertEqual(etats(points), {"couleur": "voir", "niveau": "voir",
                                         "cretes": "ok"})
        guide.accept(p, points["couleur"].finding)
        apres = trois(p, mesure_du_morceau)
        self.assertEqual(etats(apres), {"couleur": "ok", "niveau": "voir",
                                        "cretes": "ok"})
        # La mémoire le dit, comme pour les notes.
        memoire = guide.Memory()
        for _fois in range(3):
            memoire.accept_kind("master_niveau")
        sans = trois(p, mesure_du_morceau)["niveau"].finding
        avec = trois(p, mesure_du_morceau, memory=memoire)["niveau"].finding
        self.assertEqual(len(avec.excuses), len(sans.excuses) + 1)
        self.assertIn("3 fois", avec.excuses[-1])
        # … et pèse le constat autrement.
        self.assertNotEqual(avec.confidence, sans.confidence)


# --------------------------------------------------------------------------- #
# Ce que l'écran en reçoit
# --------------------------------------------------------------------------- #

class TestLeGuideAuxEtapesMixerEtMasteriser(unittest.TestCase):
    """``guide.analyse`` rend les points de l'étape, leurs constats parmi
    les autres, et l'état du ruban."""

    def test_les_points_de_l_etape(self):
        p, pistes = melange(ecarts={"Mélodie": 4.0})
        _points, vu = les_points(p, pistes)
        ecrase = entier(limiteur=6.0)
        # À l'étape Mixer : les cinq points, et leurs constats parmi ceux
        # du morceau.
        bilan = guide.analyse(p, stage=3, measure=vu, song=ecrase)
        self.assertEqual([point.key for point in bilan.points],
                         list(mixing.MIX_POINTS))
        constat = bilan.points[0].finding
        self.assertEqual(constat.kind, "mix_niveaux")
        self.assertIn(constat, bilan.findings)
        self.assertEqual([f.kind for f in bilan.findings if f.stage >= 3],
                         ["mix_niveaux"])
        # Sa proposition se garde comme celle d'une note.
        self.assertTrue(constat.fixes)
        guide.apply(p, constat, constat.fixes[0].key)
        self.assertEqual(p.mix.strips[4].gain, -9.5)
        # À l'étape Masteriser : les trois.
        bilan = guide.analyse(p, stage=4, measure=vu, song=ecrase)
        self.assertEqual([point.key for point in bilan.points],
                         list(mixing.MASTER_POINTS))
        self.assertEqual([f.kind for f in bilan.findings if f.stage >= 3],
                         ["master_cretes"])
        # Ailleurs : aucun point, et aucun constat de mixage — la mesure
        # d'un mélange n'a rien à dire pendant qu'on compose.
        for etape in (0, 1, 2, 5):
            bilan = guide.analyse(p, stage=etape, measure=vu, song=ecrase)
            self.assertEqual(bilan.points, [])
            self.assertEqual([f for f in bilan.findings if f.stage >= 3], [])
        # Sans mesure : les points attendent.
        bilan = guide.analyse(p, stage=3)
        self.assertEqual([point.state for point in bilan.points],
                         ["attente"] * 5)
        bilan = guide.analyse(p, stage=4)
        self.assertEqual([point.state for point in bilan.points],
                         ["attente"] * 3)

    def test_le_niveau_calcule_et_la_reference_passent(self):
        p = morceau("Batterie", "Basse")
        bilan = guide.analyse(p, stage=4, song=entier(niveau=-17.2),
                              drive=4.7)
        niveau = bilan.points[1].finding
        self.assertEqual(guide.preview(p, niveau, "atteindre").mix.master
                         .drive, 4.7)
        bilan = guide.analyse(p, stage=4, song=entier(-9.0),
                              reference=entier(-9.0))
        self.assertEqual(bilan.points[0].state, "ok")
        self.assertEqual(guide.analyse(p, stage=4, song=entier(-9.0))
                         .points[0].state, "voir")

    def test_la_memoire_passe(self):
        p = morceau("Batterie", "Basse")
        p.mix.master.machine = True
        vu = lue(p, sum_peak=5.0, machine_peak=4.0)
        memoire = guide.Memory()
        for _fois in range(10):
            memoire.accept_kind("mix_marge")
        self.assertEqual(guide.analyse(p, stage=3, measure=vu)
                         .points[4].finding.verdict, guide.ERROR)
        self.assertEqual(guide.analyse(p, stage=3, memory=memoire,
                                       measure=vu).points[4].finding.verdict,
                         guide.LISTEN)
        for _fois in range(3):
            memoire.accept_kind("master_niveau")
        constat = guide.analyse(p, stage=4, memory=memoire,
                                song=entier(niveau=-20.0)).points[1].finding
        self.assertIn("3 fois", constat.excuses[-1])

    def test_l_etat_du_ruban_au_mixage(self):
        p = morceau("Batterie", "Basse", "Accords", "Mélodie")

        def mixer_(vu):
            return guide.analyse(p, stage=3, measure=vu).status[3]

        # Pas encore mesuré.
        self.assertEqual(mixer_(None), ("à mesurer", False))
        # Tout au centre, et rien d'autre : quatre points sur cinq.
        self.assertEqual(mixer_(lue(p)), ("4 points sur 5", False))
        p.mix.strip(3).pan = -0.3
        self.assertEqual(mixer_(lue(p)), ("5 points sur 5", True))
        # Un seul : au singulier.
        vu = lue(p, {2: dict(level=-40.0), 3: dict(correlation=-0.9)},
                 overlap=(1, 2, 44.2, 88.4, 2.0), overlap_need=5.0,
                 source=1, sum_peak=2.0)
        for bande in p.mix.strips.values():
            bande.pan = 0.0
        for piste in vu.tracks.values():
            piste.wet = 0.0
        self.assertEqual(mixer_(vu), ("0 point sur 5", False))
        p.mix.strip(4).reverb = 0.1
        self.assertEqual(mixer_(vu), ("1 point sur 5", False))
        # Un constat déclaré voulu compte comme réglé.
        constat = guide.analyse(p, stage=3, measure=vu).points[4].finding
        guide.accept(p, constat)
        self.assertEqual(mixer_(vu), ("2 points sur 5", False))
        # Le ruban dit la même chose à toutes les étapes.
        for etape in range(6):
            self.assertEqual(guide.analyse(p, stage=etape, measure=vu)
                             .status[3], ("2 points sur 5", False), etape)
        # Un morceau sans musique n'a rien à mixer.
        vide = guide.analyse(atelier.Project(), stage=3).status
        self.assertEqual((vide[3], vide[4]),
                         (("à faire", False), ("à faire", False)))

    def test_l_etat_du_ruban_au_mastering(self):
        p = morceau("Batterie", "Basse")

        def masteriser(mesure_du_morceau, etape=4):
            return guide.analyse(p, stage=etape,
                                 song=mesure_du_morceau).status[4]

        self.assertEqual(masteriser(None), ("à mesurer", False))
        self.assertEqual(masteriser(mixer.SongMeasure()),
                         ("à mesurer", False))
        self.assertEqual(masteriser(entier(niveau=-14.1)),
                         ("-14,1 LUFS · prêt", True))
        self.assertEqual(masteriser(entier(niveau=-19.8)),
                         ("-19,8 LUFS · 1 point à voir", False))
        self.assertEqual(masteriser(entier(pente=-9.0, niveau=-19.8)),
                         ("-19,8 LUFS · 2 points à voir", False))
        for etape in range(6):
            self.assertEqual(masteriser(entier(niveau=-14.1), etape),
                             ("-14,1 LUFS · prêt", True), etape)

    def test_l_etat_du_ruban_a_la_sortie(self):
        p = morceau("Batterie", "Basse")

        def sortir():
            return guide.analyse(p, stage=5).status[5]

        self.assertEqual(atelier.Project().exported, "")
        self.assertEqual(sortir(), ("à écrire", False))
        p.exported = "C:/Musique/Morceau.wav"
        self.assertEqual(sortir(), ("audio exporté", True))
        p.written = {"SONGS/ESSAI.XML": "0" * 64}
        self.assertEqual(sortir(), ("écrit et exporté", True))
        p.exported = ""
        self.assertEqual(sortir(), ("écrit sur la carte", True))

    def test_un_brouillon_d_avant_n_a_rien_exporte(self):
        p = morceau("Batterie", "Basse")
        del p.__dict__["exported"]
        repris, _meta = atelier.load_draft(atelier.dump_draft(p))
        self.assertEqual(repris.exported, "")
        p.exported = "C:/Musique/Morceau.wav"
        repris, _meta = atelier.load_draft(atelier.dump_draft(p))
        self.assertEqual(repris.exported, "C:/Musique/Morceau.wav")

    def test_sur_un_morceau_compose(self):
        """De bout en bout, sur un morceau que l'application compose : ses
        pistes rendues, la mesure, les cinq points — et chaque proposition
        conseillée qui, gardée, range son constat à la mesure suivante."""
        p = atelier.new_project(atelier.Style(genre="acid", seed=3))
        rang = atelier.fullest_section(p)
        parties, _batterie, mesures = atelier.section_parts(p, rang)
        passage = atelier.passage(p, parties, mesures)
        pistes = atelier.raw_tracks(passage)
        lecture = guide.read(p)

        def vus():
            vu = mixanalysis.measure(pistes, p.mix, passage.bpm,
                                     lecture.roles, source=passage.source,
                                     wet=mixing.sound_wets(p), section=rang,
                                     bars=mesures)
            return guide.analyse(p, stage=3, measure=vu).points

        points = vus()
        a_voir = [point.key for point in points if point.state == "voir"]
        # La mélodie sept décibels au-dessus de la batterie, tout au
        # centre, un grave disputé, pas de marge : de quoi faire.
        self.assertGreaterEqual(len(a_voir), 3, a_voir)
        # Rien n'est une « erreur probable » au mixage, hors la marge.
        self.assertEqual([point.key for point in points
                          if point.finding is not None
                          and point.finding.verdict == guide.ERROR
                          and point.key != "marge"], [])
        gardes = []
        for _tour in range(12):
            point = next((point for point in points
                          if point.state == "voir" and point.finding.fixes),
                         None)
            if point is None:
                break
            constat = point.finding
            conseil = next(fix for fix in constat.fixes if fix.opinion)
            guide.apply(p, constat, conseil.key)
            gardes.append((point.key, conseil.key))
            points = vus()
            revu = next(q for q in points if q.key == point.key)
            self.assertTrue(revu.finding is None
                            or revu.finding.ident != constat.ident,
                            (point.key, conseil.key))
        self.assertEqual([point.state for point in points], ["ok"] * 5,
                         gardes)
        # Chaque point s'est réglé en un geste ou deux.
        self.assertLessEqual(len(gardes), 8, gardes)


if __name__ == "__main__":
    unittest.main()
