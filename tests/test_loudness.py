# -*- coding: utf-8 -*-
"""Tests de la mesure du niveau (:mod:`delugeapp.core.loudness`).

Le niveau d'un morceau se mesure comme le mesurent les plateformes d'écoute
— UIT-R BS.1770-4 : pondération K, blocs de 400 ms, deux portes — et sa
crête comme l'entendra le convertisseur : entre les échantillons. Les
signaux d'essai sont ceux de la note EBU Tech 3341, refaits en synthèse.

Sans carte ni Qt.

    python -m unittest tests.test_loudness -v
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
import tempfile as _tempfile                                 # noqa: E402

BAC_A_SABLE = Path(_tempfile.gettempdir()) / "noctiluca-tests"
BAC_A_SABLE.mkdir(parents=True, exist_ok=True)
_os.environ["NOCTILUCA_CONFIG"] = str(BAC_A_SABLE)

from delugeapp.core import loudness                          # noqa: E402

SR = 44100


def sinus(db: float, secondes: float, frequence: float = 1000.0,
          sr: int = SR, phase: float = 0.0) -> np.ndarray:
    """Un sinus stéréo ``(n, 2)`` dont la crête est à ``db`` dBFS."""
    t = np.arange(int(secondes * sr)) / sr
    voie = 10.0 ** (db / 20.0) * np.sin(2 * math.pi * frequence * t + phase)
    return np.stack([voie, voie], axis=1)


def silence(secondes: float) -> np.ndarray:
    return np.zeros((int(secondes * SR), 2))


class TestLeNiveau(unittest.TestCase):
    """Le niveau intégré, momentané, court, et la plage."""

    def test_la_ponderation_est_celle_de_la_norme(self):
        """À 48 kHz, les coefficients recalculés sont ceux que la norme
        imprime."""
        plateau, passe_haut = loudness.k_coefs(48000)
        for calcule, imprime in zip(plateau, (
                1.53512485958697, -2.69169618940638, 1.19839281085285,
                -1.69065929318241, 0.73248077421585)):
            self.assertAlmostEqual(calcule, imprime, places=7)
        for calcule, imprime in zip(passe_haut, (
                1.0, -2.0, 1.0, -1.99004745483398, 0.99007225036621)):
            self.assertAlmostEqual(calcule, imprime, places=7)

    def test_un_sinus_de_reference_donne_son_niveau(self):
        # EBU Tech 3341, cas 1 et 2.
        self.assertAlmostEqual(loudness.integrated(sinus(-23.0, 20.0)),
                               -23.0, delta=0.1)
        self.assertAlmostEqual(loudness.integrated(sinus(-33.0, 20.0)),
                               -33.0, delta=0.1)
        # À 48 kHz aussi.
        self.assertAlmostEqual(
            loudness.integrated(sinus(-23.0, 20.0, sr=48000), 48000), -23.0,
            delta=0.1)

    def test_la_porte_relative_ecarte_les_passages_faibles(self):
        # EBU Tech 3341, cas 3 : −36, −23, −36 → −23.
        morceau = np.concatenate([sinus(-36.0, 10.0), sinus(-23.0, 60.0),
                                  sinus(-36.0, 10.0)])
        self.assertAlmostEqual(loudness.integrated(morceau), -23.0, delta=0.1)

    def test_la_porte_absolue_ecarte_le_silence(self):
        morceau = np.concatenate([silence(10.0), sinus(-23.0, 20.0),
                                  silence(30.0)])
        self.assertAlmostEqual(loudness.integrated(morceau), -23.0, delta=0.1)
        # EBU Tech 3341, cas 4 : −72, −36, −72, −23, −72 → −23.
        morceau = np.concatenate([
            sinus(-72.0, 10.0), sinus(-36.0, 10.0), sinus(-72.0, 10.0),
            sinus(-23.0, 60.0), sinus(-72.0, 10.0)])
        self.assertAlmostEqual(loudness.integrated(morceau), -23.0, delta=0.1)

    def test_le_silence_n_a_pas_de_niveau(self):
        for signal in (silence(5.0), silence(0.1), np.zeros((0, 2)),
                       sinus(-23.0, 0.2)):
            niveau = loudness.integrated(signal)
            self.assertEqual(niveau, float("-inf"), signal.shape)
        self.assertEqual(loudness.loudness_range(silence(5.0)), 0.0)
        self.assertEqual(len(loudness.momentary(silence(0.1))), 0)
        # Sous −70 LUFS d'un bout à l'autre : du silence, pour la norme.
        self.assertEqual(loudness.integrated(sinus(-80.0, 5.0)),
                         float("-inf"))
        self.assertAlmostEqual(loudness.integrated(sinus(-65.0, 5.0)), -65.0,
                               delta=0.1)

    def test_l_oreille_entend_moins_le_grave_profond(self):
        aigu = loudness.integrated(sinus(-23.0, 10.0, 1000.0))
        grave = loudness.integrated(sinus(-23.0, 10.0, 20.0))
        self.assertLess(grave, aigu - 12.0)
        # Et un peu plus l'aigu : le plateau de la pondération K.
        haut = loudness.integrated(sinus(-23.0, 10.0, 8000.0))
        self.assertAlmostEqual(haut - aigu, 3.3, delta=0.5)

    def test_les_deux_sens_d_un_tableau_et_le_mono(self):
        stereo = sinus(-20.0, 5.0)
        self.assertAlmostEqual(loudness.integrated(stereo),
                               loudness.integrated(stereo.T), places=9)
        # Une voie seule pèse 3 dB de moins que la même sur deux voies.
        self.assertAlmostEqual(loudness.integrated(stereo[:, 0]),
                               loudness.integrated(stereo) - 3.01, delta=0.02)
        # Des flottants de 32 bits, comme les pistes.
        self.assertAlmostEqual(
            loudness.integrated(stereo.astype(np.float32)),
            loudness.integrated(stereo), delta=0.01)

    def test_le_niveau_momentane_et_le_niveau_court(self):
        morceau = np.concatenate([sinus(-30.0, 5.0), sinus(-20.0, 5.0)])
        momentane = loudness.momentary(morceau)
        court = loudness.short_term(morceau)
        # Un par dixième de seconde, dès qu'une fenêtre est pleine.
        self.assertEqual(len(momentane), 100 - 4 + 1)
        self.assertEqual(len(court), 100 - 30 + 1)
        self.assertAlmostEqual(float(momentane[10]), -30.0, delta=0.1)
        self.assertAlmostEqual(float(momentane[-1]), -20.0, delta=0.1)
        self.assertAlmostEqual(float(court[0]), -30.0, delta=0.1)
        self.assertAlmostEqual(float(court[-1]), -20.0, delta=0.1)
        # Le momentané a déjà sauté quand le court est encore en chemin.
        self.assertGreater(float(momentane[56]), float(court[56 - 26]) + 3.0)

    def test_la_plage(self):
        # EBU Tech 3342 : −20 puis −30, vingt secondes chacun → 10 LU.
        self.assertAlmostEqual(loudness.loudness_range(np.concatenate([
            sinus(-20.0, 20.0), sinus(-30.0, 20.0)])), 10.0, delta=1.0)
        self.assertAlmostEqual(loudness.loudness_range(sinus(-20.0, 30.0)),
                               0.0, delta=0.1)
        # −20, −15, −40, −20 : le passage à −40 est sous la porte (−20 LU).
        self.assertAlmostEqual(loudness.loudness_range(np.concatenate([
            sinus(-20.0, 20.0), sinus(-15.0, 20.0), sinus(-40.0, 20.0),
            sinus(-20.0, 20.0)])), 5.0, delta=1.0)

    def test_le_vumetre_suit_le_son_bloc_par_bloc(self):
        vu = loudness.Meter()
        self.assertEqual(vu.momentary(), float("-inf"))
        signal = sinus(-23.0, 5.0)
        for debut in range(0, signal.shape[0], 1000):
            vu.feed(signal[debut:debut + 1000].T)
        self.assertAlmostEqual(vu.momentary(), -23.0, delta=0.2)
        self.assertAlmostEqual(vu.short(), -23.0, delta=0.2)
        fort = sinus(-13.0, 1.0)
        for debut in range(0, fort.shape[0], 2048):
            vu.feed(fort[debut:debut + 2048].T)
        # Le momentané (400 ms) y est ; le court (3 s) est en chemin.
        self.assertAlmostEqual(vu.momentary(), -13.0, delta=0.3)
        self.assertLess(vu.short(), -15.0)
        self.assertGreater(vu.short(), -22.0)
        vu.feed(np.zeros((2, SR)))
        self.assertEqual(vu.momentary(), float("-inf"))
        vu.reset()
        self.assertEqual(vu.short(), float("-inf"))

    def test_le_vumetre_ne_depend_pas_de_la_taille_des_blocs(self):
        signal = (np.random.default_rng(3).standard_normal((2, 2 * SR))
                  * 0.1)
        lectures = []
        for taille in (64, 2048, 2 * SR):
            vu = loudness.Meter()
            for debut in range(0, signal.shape[1], taille):
                vu.feed(signal[:, debut:debut + taille])
            lectures.append((vu.momentary(), vu.short()))
        for lecture in lectures[1:]:
            self.assertAlmostEqual(lecture[0], lectures[0][0], places=9)
            self.assertAlmostEqual(lecture[1], lectures[0][1], places=9)
        # Et c'est le niveau que donne la mesure d'un seul tenant.
        self.assertAlmostEqual(
            lectures[0][0], float(loudness.momentary(signal)[-1]), delta=0.01)


class TestLaCreteVraie(unittest.TestCase):
    """Entre deux échantillons, le son peut monter plus haut qu'eux."""

    def test_le_surechantillonnage_garde_les_echantillons(self):
        signal = np.random.default_rng(1).standard_normal(500)
        quatre = loudness.oversampled(signal, 4)
        self.assertEqual(quatre.shape, (2000,))
        self.assertTrue(np.allclose(quatre[::4], signal, atol=1e-12))
        stereo = np.random.default_rng(2).standard_normal((2, 300))
        self.assertEqual(loudness.oversampled(stereo, 4).shape, (2, 1200))
        # Un niveau tenu reste ce niveau entre les échantillons.
        palier = loudness.oversampled(np.ones(200), 4)[100:700]
        self.assertLess(float(np.max(np.abs(palier - 1.0))), 1e-9)
        self.assertEqual(loudness.oversampled(signal, 1).tolist(),
                         signal.tolist())

    def test_les_points_intermediaires_sont_a_leur_place(self):
        """Un sinus suréchantillonné quatre fois est le même sinus, calculé
        quatre fois plus serré — chaque point entre ses deux voisins, pas
        à la place d'un autre."""
        # Mesuré : 1,3e-4 à 1 kHz — un millième de décibel sur une crête.
        for frequence, tolerance in ((1000.0, 5e-4), (5000.0, 5e-4),
                                     (15000.0, 5e-3)):
            n = 2000
            lent = np.sin(2 * math.pi * frequence * np.arange(n) / SR)
            serre = np.sin(2 * math.pi * frequence
                           * np.arange(4 * n) / (4.0 * SR))
            ecart = loudness.oversampled(lent, 4) - serre
            # Loin des bords, où le filtre manque d'échantillons.
            self.assertLess(float(np.max(np.abs(ecart[400:-400]))), tolerance,
                            "%g Hz" % frequence)

    def test_une_crete_entre_deux_echantillons_se_voit(self):
        # Un sinus au quart de la fréquence d'échantillonnage, déphasé de
        # 45° : ses échantillons valent ± 0,707, sa crête 1.
        signal = sinus(0.0, 1.0, SR / 4.0, phase=math.pi / 4.0)
        echantillons = 20.0 * math.log10(float(np.max(np.abs(signal))))
        self.assertAlmostEqual(echantillons, -3.01, delta=0.01)
        self.assertAlmostEqual(loudness.true_peak_db(signal), 0.0, delta=0.2)

    def test_un_sinus_ordinaire_garde_sa_crete(self):
        self.assertAlmostEqual(loudness.true_peak_db(sinus(-6.0, 1.0)), -6.0,
                               delta=0.1)
        self.assertAlmostEqual(
            loudness.true_peak_db(sinus(-6.0, 1.0).T), -6.0, delta=0.1)
        self.assertEqual(loudness.true_peak_db(silence(0.5)), float("-inf"))
        self.assertEqual(loudness.true_peak_db(np.zeros((0, 2))),
                         float("-inf"))


def par_blocs(compteur, son: np.ndarray, taille: int):
    """Donne ``son`` — ``(voies, n)`` — à ``compteur`` par blocs de
    ``taille`` échantillons, et le rend."""
    for debut in range(0, son.shape[-1], taille):
        compteur.feed(son[..., debut:debut + taille])
    return compteur


def bruit_rose(secondes: float, graine: int = 5, sr: int = SR) -> np.ndarray:
    """Un bruit rose stéréo ``(2, n)`` : autant de puissance dans chaque
    octave."""
    n = int(secondes * sr)
    hasard = np.random.default_rng(graine)
    voies = []
    for _ in range(2):
        spectre = np.fft.rfft(hasard.standard_normal(n))
        frequences = np.fft.rfftfreq(n, 1.0 / sr)
        spectre[1:] /= np.sqrt(frequences[1:])
        spectre[0] = 0.0
        voie = np.fft.irfft(spectre, n)
        voies.append(voie / float(np.max(np.abs(voie))) * 0.5)
    return np.array(voies)


class TestLaMesureAuFilDuSon(unittest.TestCase):
    """Le niveau, la plage et la crête d'un morceau entier se mesurent bloc
    par bloc, sans le tenir en mémoire — et ce sont les chiffres du même
    son mesuré d'un seul tenant."""

    @staticmethod
    def _son() -> np.ndarray:
        hasard = np.random.default_rng(7)
        fort = hasard.standard_normal((2, 12 * SR)) * 0.2
        faible = hasard.standard_normal((2, 10 * SR)) * 0.02
        return np.concatenate([fort, faible, fort[:, :8 * SR] * 0.5,
                               np.zeros((2, SR))], axis=1)

    def test_par_blocs_les_chiffres_du_son_entier(self):
        son = self._son()
        attendu = (loudness.integrated(son), loudness.loudness_range(son),
                   loudness.true_peak_db(son))
        self.assertTrue(all(math.isfinite(valeur) for valeur in attendu))
        self.assertGreater(attendu[1], 3.0)
        for taille in (441, 2048, 5 * SR + 1, son.shape[1]):
            compteur = par_blocs(loudness.Integrator(), son, taille)
            self.assertAlmostEqual(compteur.integrated(), attendu[0],
                                   places=6, msg=taille)
            self.assertAlmostEqual(compteur.loudness_range(), attendu[1],
                                   places=6, msg=taille)
            self.assertAlmostEqual(compteur.true_peak_db(), attendu[2],
                                   places=9, msg=taille)
            self.assertAlmostEqual(compteur.seconds(), son.shape[1] / SR)

    def test_une_crete_entre_deux_blocs(self):
        """La crête vraie se calcule avec les voisins de chaque point :
        ceux de la fin d'un bloc attendent le suivant."""
        # 2 756 cycles de quatre échantillons : coupé au milieu d'un cycle,
        # le sinus ferait une crête de sa coupure.
        signal = sinus(0.0, 0.25, SR / 4.0, phase=math.pi / 4.0).T[:, :11024]
        entier = loudness.true_peak_db(signal)
        self.assertAlmostEqual(entier, 0.0, delta=0.2)
        for taille in (1, 7, 23, 24, 25, 100):
            compteur = par_blocs(loudness.Integrator(), signal, taille)
            self.assertAlmostEqual(compteur.true_peak_db(), entier, places=9,
                                   msg=taille)
        # Un bruit coupé net en plein bloc : aucune crête inventée au
        # raccord, aucune oubliée.
        bruit = np.random.default_rng(11).standard_normal((2, 3000)) * 0.3
        for taille in (5, 31, 1000):
            compteur = par_blocs(loudness.Integrator(), bruit, taille)
            self.assertAlmostEqual(compteur.true_peak_db(),
                                   loudness.true_peak_db(bruit), places=9,
                                   msg=taille)

    def test_une_impulsion_a_chaque_raccord(self):
        """Une impulsion dans le silence, posée tour à tour à chaque
        endroit du son — sur chaque raccord entre deux blocs, et jusqu'à la
        fin : la crête est celle du son d'un seul tenant, ni inventée par
        un bord, ni oubliée entre deux blocs. Un échantillon seul (sa crête
        est sur lui), deux inégaux, trois égaux (elle est entre eux)."""
        for forme in ((0.8,), (0.8, 0.5), (0.8, 0.8, 0.8)):
            for place in range(200 - len(forme) + 1):
                son = np.zeros((1, 200))
                son[0, place:place + len(forme)] = forme
                entier = loudness.true_peak_db(son)
                self.assertGreater(entier, -2.0)
                for taille in (13, 24, 50):
                    compteur = par_blocs(loudness.Integrator(), son, taille)
                    self.assertAlmostEqual(compteur.true_peak_db(), entier,
                                           places=9,
                                           msg=(forme, place, taille))

    def test_la_crete_se_lit_en_cours_de_route(self):
        signal = np.random.default_rng(13).standard_normal((2, 5000)) * 0.2
        compteur = loudness.Integrator()
        compteur.feed(signal[:, :3000])
        self.assertAlmostEqual(compteur.true_peak_db(),
                               loudness.true_peak_db(signal[:, :3000]),
                               places=9)
        # La lire ne change rien à la suite.
        compteur.feed(signal[:, 3000:])
        self.assertAlmostEqual(compteur.true_peak_db(),
                               loudness.true_peak_db(signal), places=9)

    def test_le_niveau_de_chaque_section(self):
        """Le niveau court moyen de chaque section : celui de ses fenêtres
        de trois secondes, comme ``short_term`` sur la section seule ; une
        section plus courte se lit d'une seule fenêtre, une de moins de
        400 ms n'a pas de niveau ; la dernière s'arrête à ``end``."""
        son = self._son()       # 12 s fort, 10 s faible, 8 s à demi, 1 s nul
        debuts = [0, 12 * SR, 22 * SR, 30 * SR]
        compteur = par_blocs(loudness.Integrator(), son, 2048)
        niveaux = compteur.section_levels(debuts, end=31 * SR)
        self.assertEqual(len(niveaux), 4)
        for rang, (a, b) in enumerate(zip(debuts, debuts[1:])):
            court = loudness.short_term(son[:, a:b])
            attendu = float(np.mean(court[np.isfinite(court)]))
            self.assertAlmostEqual(niveaux[rang], attendu, delta=0.05,
                                   msg=rang)
        self.assertEqual(niveaux[3], float("-inf"))
        # La fin donnée borne la dernière section.
        self.assertAlmostEqual(compteur.section_levels([0], end=12 * SR)[0],
                               niveaux[0], places=9)
        # Une seconde : une seule fenêtre, toute la section.
        pese = loudness.k_weighted(son[:, :SR])
        attendu = -0.691 + 10.0 * math.log10(
            float(np.mean(np.sum(pese * pese, axis=0))))
        self.assertAlmostEqual(compteur.section_levels([0, SR], end=2 * SR)[0],
                               attendu, places=6)
        # Moins de 400 ms : pas de niveau ; sans section, rien.
        self.assertEqual(compteur.section_levels([0, int(0.3 * SR)],
                                                 end=SR)[0], float("-inf"))
        self.assertEqual(compteur.section_levels([]), ())

    def test_sans_son_rien_a_dire(self):
        compteur = loudness.Integrator()
        self.assertEqual(compteur.integrated(), float("-inf"))
        self.assertEqual(compteur.loudness_range(), 0.0)
        self.assertEqual(compteur.true_peak_db(), float("-inf"))
        self.assertEqual(compteur.seconds(), 0.0)
        compteur.feed(np.zeros((2, 0)))
        compteur.feed(np.zeros((2, SR)))
        self.assertEqual(compteur.integrated(), float("-inf"))
        self.assertEqual(compteur.true_peak_db(), float("-inf"))
        self.assertEqual(compteur.seconds(), 1.0)
        # Moins de 400 ms de son : pas encore de niveau, déjà une crête.
        court = par_blocs(loudness.Integrator(), sinus(-6.0, 0.3).T, 512)
        self.assertEqual(court.integrated(), float("-inf"))
        self.assertAlmostEqual(court.true_peak_db(), -6.0, delta=0.1)

    def test_une_seule_voie_une_autre_frequence(self):
        """Un morceau de référence arrive comme il est : mono, à 48 kHz."""
        mono = sinus(-18.0, 6.0, sr=48000)[:, 0]
        compteur = par_blocs(loudness.Integrator(48000), mono, 4096)
        self.assertAlmostEqual(compteur.integrated(),
                               loudness.integrated(mono, 48000), places=6)
        self.assertAlmostEqual(compteur.integrated(), -18.0 - 3.01, delta=0.1)
        self.assertAlmostEqual(compteur.seconds(), 6.0)
        # En (n, 2), comme un fichier.
        fichier = sinus(-18.0, 6.0)
        self.assertAlmostEqual(
            par_blocs(loudness.Integrator(), fichier.T, 4096).integrated(),
            loudness.integrated(fichier), places=6)
        compteur = loudness.Integrator()
        compteur.feed(fichier)
        self.assertAlmostEqual(compteur.integrated(),
                               loudness.integrated(fichier), places=6)


class TestLeSpectreParBandes(unittest.TestCase):
    """La puissance d'un son dans chaque tiers d'octave, de 25 Hz à
    16 kHz."""

    def test_les_bandes(self):
        bandes = loudness.BANDS
        self.assertEqual(len(bandes), 29)
        self.assertAlmostEqual(float(bandes[0]), 24.8, delta=0.05)
        self.assertAlmostEqual(float(bandes[16]), 1000.0, places=9)
        self.assertAlmostEqual(float(bandes[-1]), 16000.0, places=6)
        for grave, aigu in zip(bandes, bandes[1:]):
            self.assertAlmostEqual(aigu / grave, 2.0 ** (1.0 / 3.0), places=9)

    def test_un_sinus_se_lit_dans_sa_bande(self):
        # Pleine échelle, les deux voies : −3 dB, la puissance d'un sinus.
        spectre = loudness.band_spectrum(sinus(0.0, 2.0))
        self.assertEqual(spectre.shape, (29,))
        self.assertAlmostEqual(float(spectre[16]), -3.01, delta=0.1)
        ailleurs = np.delete(spectre, 16)
        self.assertLess(float(ailleurs.max()), -60.0)
        # Vingt décibels plus bas, vingt décibels de moins ; à 100 Hz, dans
        # la bande de 100 Hz.
        grave = loudness.band_spectrum(sinus(-20.0, 2.0, 100.0))
        self.assertEqual(int(np.argmax(grave)), 6)
        self.assertAlmostEqual(float(grave[6]), -23.01, delta=0.1)
        # Une voie seule : la moitié de la puissance des deux.
        gauche = sinus(0.0, 2.0)
        gauche[:, 1] = 0.0
        self.assertAlmostEqual(float(loudness.band_spectrum(gauche)[16]),
                               -6.02, delta=0.1)

    def test_un_bruit_rose_est_plat(self):
        spectre = loudness.band_spectrum(bruit_rose(40.0))
        moyenne = float(spectre.mean())
        self.assertLess(float(np.max(np.abs(spectre - moyenne))), 1.0,
                        spectre.round(2).tolist())
        # Un bruit blanc monte de trois décibels par octave : un par bande.
        blanc = np.random.default_rng(3).standard_normal((2, 20 * SR)) * 0.1
        pente = np.polyfit(np.arange(29), loudness.band_spectrum(blanc), 1)[0]
        self.assertAlmostEqual(float(pente), 1.0, delta=0.1)

    def test_par_blocs_le_meme_spectre(self):
        son = bruit_rose(4.0, graine=9)
        entier = loudness.band_spectrum(son)
        for taille in (1000, 32768, 50000):
            compteur = par_blocs(loudness.BandMeter(), son, taille)
            self.assertTrue(np.allclose(compteur.bands(), entier,
                                        atol=1e-9), taille)
        # En (n, 2), comme un fichier.
        self.assertTrue(np.allclose(loudness.band_spectrum(son.T), entier,
                                    atol=1e-9))

    def test_un_son_court_un_silence_une_autre_frequence(self):
        # Plus court que la fenêtre d'analyse : son niveau est le sien, pas
        # celui d'une fenêtre aux trois quarts vide.
        court = loudness.band_spectrum(sinus(0.0, 0.2))
        self.assertAlmostEqual(float(court[16]), -3.01, delta=0.3)
        self.assertEqual(int(np.argmax(court)), 16)
        # Rien : le plancher, partout.
        self.assertEqual(loudness.band_spectrum(silence(1.0)).tolist(),
                         [loudness.BAND_FLOOR] * 29)
        self.assertEqual(loudness.BandMeter().bands().tolist(),
                         [loudness.BAND_FLOOR] * 29)
        self.assertEqual(loudness.BAND_FLOOR, -120.0)
        # À 48 kHz, le sinus de 1 kHz reste dans la bande de 1 kHz.
        autre = loudness.band_spectrum(sinus(0.0, 2.0, sr=48000), 48000)
        self.assertEqual(int(np.argmax(autre)), 16)
        self.assertAlmostEqual(float(autre[16]), -3.01, delta=0.1)
        # Et une voie seule se lit comme une voie.
        mono = loudness.band_spectrum(sinus(0.0, 2.0)[:, 0])
        self.assertAlmostEqual(float(mono[16]), -3.01, delta=0.1)


if __name__ == "__main__":
    unittest.main()
