# -*- coding: utf-8 -*-
"""Tests des traitements du mixage (:mod:`delugeapp.core.mixdsp`).

Chaque traitement est « un bloc, un état » : il se prouve par une mesure —
la réponse d'un égaliseur sur des sinus, la courbe d'un compresseur, la
durée d'une réverbération —, par l'égalité du son qu'on le joue par petits
blocs ou d'un seul tenant, et par l'égalité de la boucle compilée et de la
même boucle en Python.

Sans carte ni Qt.

    python -m unittest tests.test_mixdsp -v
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

from delugeapp.core import dsp, mixdsp                       # noqa: E402

SR = mixdsp.SR


def sinus(frequence: float, secondes: float = 1.0, amplitude: float = 0.5,
          phase: float = 0.0) -> np.ndarray:
    """Un sinus stéréo, ``(2, n)``."""
    t = np.arange(int(secondes * SR)) / SR
    voie = amplitude * np.sin(2 * math.pi * frequence * t + phase)
    return np.vstack([voie, voie])


def bruit(secondes: float = 1.0, amplitude: float = 0.2, graine: int = 1
          ) -> np.ndarray:
    """Un bruit blanc stéréo, les deux voies différentes."""
    return np.random.default_rng(graine).standard_normal(
        (2, int(secondes * SR))) * amplitude


def niveau_db(signal: np.ndarray) -> float:
    """Le niveau moyen (efficace) d'un signal, en dB."""
    return 10.0 * math.log10(max(float(np.mean(np.square(signal))), 1e-30))


def gain_db(entree: np.ndarray, sortie: np.ndarray) -> float:
    """Ce que le traitement a fait au niveau, mesuré sur la seconde moitié
    — le régime établi."""
    moitie = entree.shape[1] // 2
    return niveau_db(sortie[:, moitie:]) - niveau_db(entree[:, moitie:])


def par_blocs(traiter, signal: np.ndarray, taille: int) -> np.ndarray:
    """``traiter(bloc)`` appelé bloc après bloc, les sorties bout à bout."""
    return np.concatenate([traiter(signal[:, debut:debut + taille])
                           for debut in range(0, signal.shape[1], taille)],
                          axis=1)


class SansNumba:
    """De quoi rejouer un calcul avec la boucle en Python."""

    def sans_numba(self, calcul):
        """``(compilé, python)`` du même ``calcul()`` ; le test est sauté
        sans numba — il n'y aurait rien à comparer."""
        if not dsp.compiled():
            self.skipTest("numba n'est pas installé")
        self.addCleanup(setattr, dsp, "_compiled", True)
        dsp._compiled = True
        compile_ = calcul()
        dsp._compiled = False
        try:
            python = calcul()
        finally:
            dsp._compiled = True
        return compile_, python


# --------------------------------------------------------------------------- #
# L'égaliseur
# --------------------------------------------------------------------------- #

FREQUENCES = (50.0, 100.0, 1000.0, 8000.0, 15000.0)


def cascade(coupe=90.0, grave=4.0, medium=-3.0, ou=1800.0,
            aigu=5.0) -> np.ndarray:
    """Quatre biquads en cascade, ``(4, 5)`` : passe-haut, plateau
    grave à 100 Hz, cloche, plateau aigu à 8 kHz."""
    return np.array([mixdsp.low_cut(coupe),
                     mixdsp.low_shelf(100.0, grave),
                     mixdsp.bell(ou, medium),
                     mixdsp.high_shelf(8000.0, aigu)], dtype=np.float64)


class TestLEgaliseur(SansNumba, unittest.TestCase):
    """Des biquads en cascade : ce qu'ils font se calcule, et se mesure."""

    FORMES = {
        "passe-haut 120 Hz": lambda: [mixdsp.low_cut(120.0)],
        "plateau grave +6 dB": lambda: [mixdsp.low_shelf(100.0, 6.0)],
        "plateau grave -9 dB": lambda: [mixdsp.low_shelf(100.0, -9.0)],
        "plateau aigu +4 dB": lambda: [mixdsp.high_shelf(8000.0, 4.0)],
        "cloche -6 dB a 1 kHz": lambda: [mixdsp.bell(1000.0, -6.0)],
        "cloche +8 dB a 3 kHz": lambda: [mixdsp.bell(3000.0, 8.0, 2.0)],
        "cascade": lambda: cascade(80.0, 3.0, -4.0, 2500.0, 2.0),
        "bascule": lambda: mixdsp.tilt(1.0),
    }

    def _passe(self, coefs, signal):
        coefs = np.asarray(coefs, dtype=np.float64)
        return mixdsp.filter_block(signal, coefs,
                                   mixdsp.new_state(coefs.shape[0]))

    def test_la_reponse_mesuree_est_la_reponse_calculee(self):
        for nom, forme in self.FORMES.items():
            coefs = np.asarray(forme(), dtype=np.float64)
            attendue = mixdsp.response_db(coefs, FREQUENCES)
            for frequence, calculee in zip(FREQUENCES, attendue):
                signal = sinus(frequence)
                mesuree = gain_db(signal, self._passe(coefs, signal))
                self.assertAlmostEqual(mesuree, float(calculee), delta=0.1,
                                       msg="%s à %g Hz" % (nom, frequence))

    def test_chaque_forme_fait_ce_que_dit_son_nom(self):
        reponse = mixdsp.response_db
        # Un passe-haut de 12 dB par octave : 12 dB perdus une octave sous
        # sa fréquence, rien deux octaves au-dessus.
        coupe = np.asarray([mixdsp.low_cut(120.0)])
        self.assertAlmostEqual(float(reponse(coupe, [60.0])[0]), -12.0,
                               delta=1.0)
        self.assertAlmostEqual(float(reponse(coupe, [480.0])[0]), 0.0,
                               delta=0.3)
        grave = np.asarray([mixdsp.low_shelf(100.0, 6.0)])
        self.assertAlmostEqual(float(reponse(grave, [20.0])[0]), 6.0,
                               delta=0.5)
        self.assertAlmostEqual(float(reponse(grave, [5000.0])[0]), 0.0,
                               delta=0.1)
        aigu = np.asarray([mixdsp.high_shelf(8000.0, -6.0)])
        self.assertAlmostEqual(float(reponse(aigu, [20000.0])[0]), -6.0,
                               delta=0.5)
        self.assertAlmostEqual(float(reponse(aigu, [200.0])[0]), 0.0,
                               delta=0.1)
        cloche = np.asarray([mixdsp.bell(1000.0, 5.0)])
        self.assertAlmostEqual(float(reponse(cloche, [1000.0])[0]), 5.0,
                               delta=0.05)
        self.assertLess(abs(float(reponse(cloche, [60.0])[0])), 0.2)
        # La bascule : le grave et l'aigu en sens contraires, 1 kHz au
        # milieu.
        bascule = mixdsp.tilt(1.0)
        self.assertAlmostEqual(float(reponse(bascule, [40.0])[0]), -3.0,
                               delta=0.4)
        self.assertAlmostEqual(float(reponse(bascule, [16000.0])[0]), 3.0,
                               delta=0.4)
        self.assertLess(abs(float(reponse(bascule, [1000.0])[0])), 0.6)
        self.assertEqual(mixdsp.tilt(0.0).tolist(),
                         [list(mixdsp.IDENTITY)] * 2)

    def test_au_neutre_le_signal_ressort_a_l_identique(self):
        signal = bruit()
        neutre = cascade(0.0, 0.0, 0.0, 1000.0, 0.0)
        self.assertEqual(neutre.shape, (4, 5))
        self.assertEqual(neutre.tolist(), [list(mixdsp.IDENTITY)] * 4)
        sortie = self._passe(neutre, signal)
        self.assertTrue(np.array_equal(sortie, signal))
        # Un passe-haut éteint (0 Hz, ou moins) est neutre lui aussi.
        self.assertEqual(mixdsp.low_cut(0.0), mixdsp.IDENTITY)
        self.assertEqual(mixdsp.low_cut(-5.0), mixdsp.IDENTITY)

    def test_dans_le_silence_la_memoire_s_eteint(self):
        """Sans cela elle décroît jusqu'aux nombres sous-normaux, que le
        processeur calcule cent fois plus lentement : une piste qui se tait
        coûterait plus cher qu'une piste qui joue."""
        coefs = np.asarray([mixdsp.low_cut(120.0)])
        etat = mixdsp.new_state(1)
        clic = np.zeros((2, SR // 2))
        clic[:, 0] = 1.0
        mixdsp.filter_block(clic, coefs, etat)
        self.assertTrue(np.all(etat == 0.0), etat)

    def test_par_blocs_ou_d_un_seul_tenant_le_meme_son(self):
        signal = bruit(0.5)
        coefs = cascade()
        entier = self._passe(coefs, signal)
        for taille in (64, 1024, 5000):
            etat = mixdsp.new_state(coefs.shape[0])
            morcele = par_blocs(
                lambda bloc: mixdsp.filter_block(bloc, coefs, etat), signal,
                taille)
            self.assertTrue(np.array_equal(morcele, entier),
                            "blocs de %d" % taille)

    def test_l_etat_porte_la_suite_du_son(self):
        """Sans l'état, chaque bloc repartirait du silence : un clic à
        chaque raccord."""
        signal = sinus(100.0, 0.2)
        coefs = np.asarray([mixdsp.low_cut(400.0)])
        etat = mixdsp.new_state(1)
        self.assertEqual(etat.shape, (2, 1, 2))
        mixdsp.filter_block(signal[:, :3000], coefs, etat)
        self.assertGreater(float(np.max(np.abs(etat))), 0.0)

    def test_la_boucle_en_python_rend_le_meme_son(self):
        signal = bruit(0.05)
        coefs = cascade()

        def calcul():
            # En deux blocs : la mémoire doit passer de l'un à l'autre dans
            # les deux façons de calculer.
            etat = mixdsp.new_state(coefs.shape[0])
            return par_blocs(
                lambda bloc: mixdsp.filter_block(bloc, coefs, etat), signal,
                signal.shape[1] // 2 + 1)

        compile_, python = self.sans_numba(calcul)
        self.assertLess(float(np.max(np.abs(compile_ - python))), 1e-12)
        self.assertTrue(np.array_equal(compile_, self._passe(coefs, signal)))


# --------------------------------------------------------------------------- #
# Le compresseur, la pompe
# --------------------------------------------------------------------------- #

def constant(valeur: float, secondes: float) -> np.ndarray:
    """Un niveau tenu, stéréo : une clé dont le niveau ne bat pas."""
    return np.full((2, int(secondes * SR)), float(valeur))


def crete_db(signal: np.ndarray) -> float:
    return 20.0 * math.log10(max(float(np.max(np.abs(signal))), 1e-30))


class TestLeCompresseur(SansNumba, unittest.TestCase):
    """Au-dessus du seuil, le niveau monte moins vite : de combien, et en
    combien de temps."""

    SEUIL = -20.0

    def _comprime(self, signal, taux=4.0, rattrapage=0.0, attaque=0.1,
                  relache=2000.0, cle=None, etat=None, genou=6.0):
        etat = np.zeros(1) if etat is None else etat
        return mixdsp.compress_block(
            signal, signal if cle is None else cle, self.SEUIL, taux,
            rattrapage, attaque, relache, etat, genou)

    def _au_dessus(self, db: float) -> np.ndarray:
        """Un sinus de 1 kHz dont la crête est ``db`` au-dessus du seuil."""
        return sinus(1000.0, 1.0, 10.0 ** ((self.SEUIL + db) / 20.0))

    def test_la_courbe_au_dessus_du_seuil(self):
        """Taux 4 : 20 dB de trop en entrée, 5 en sortie ; 6 de trop, 1,5 —
        le genou (6 dB de large) est déjà passé."""
        for trop, reste in ((20.0, 5.0), (6.0, 1.5)):
            signal = self._au_dessus(trop)
            sortie, reduction = self._comprime(signal)
            moitie = signal.shape[1] // 2
            self.assertAlmostEqual(
                crete_db(sortie[:, moitie:]) - self.SEUIL, reste, delta=0.3,
                msg="%g dB au-dessus" % trop)
            self.assertAlmostEqual(reduction, trop - reste, delta=0.3)

    def test_le_genou_arrondit_le_passage_du_seuil(self):
        """Au seuil même, un genou de 6 dB retient déjà un peu (0,56 dB au
        taux 4) ; sans genou, rien."""
        signal = self._au_dessus(0.0)
        _sortie, avec = self._comprime(signal)
        _sortie, sans = self._comprime(signal, genou=0.0)
        self.assertAlmostEqual(avec, 0.75 * 9.0 / 12.0, delta=0.1)
        self.assertAlmostEqual(sans, 0.0, delta=0.01)

    def test_sous_le_seuil_le_signal_ressort_intact(self):
        signal = self._au_dessus(-6.0)       # sous le seuil moins le genou
        sortie, reduction = self._comprime(signal)
        self.assertTrue(np.array_equal(sortie, signal))
        self.assertEqual(reduction, 0.0)

    def test_le_rattrapage_remonte_le_tout(self):
        signal = self._au_dessus(-6.0)
        sortie, _reduction = self._comprime(signal, rattrapage=3.0)
        self.assertAlmostEqual(gain_db(signal, sortie), 3.0, delta=0.01)

    def _temps_de_reponse(self, avant, apres, **reglages) -> float:
        """Millisecondes pour faire 63 % du chemin quand la clé saute de
        ``avant`` à ``apres`` dB au-dessus du seuil."""
        def niveau(db):
            return 10.0 ** ((self.SEUIL + db) / 20.0)

        cle = np.concatenate([constant(niveau(avant), 1.0),
                              constant(niveau(apres), 1.0)], axis=1)
        porteuse = constant(1.0, 2.0)
        sortie, _reduction = self._comprime(porteuse, cle=cle, **reglages)
        gain = 20.0 * np.log10(np.abs(sortie[0]))
        depart, arrivee = gain[SR - 1], gain[-1]
        franchi = np.nonzero(np.abs(gain[SR:] - depart)
                             >= 0.632 * abs(arrivee - depart))[0]
        return 1000.0 * float(franchi[0]) / SR

    def test_l_attaque_et_la_relache_prennent_leur_temps(self):
        attaque = self._temps_de_reponse(-10.0, 20.0, attaque=10.0,
                                         relache=120.0)
        self.assertAlmostEqual(attaque, 10.0, delta=3.0)
        relache = self._temps_de_reponse(20.0, -10.0, attaque=10.0,
                                         relache=120.0)
        self.assertAlmostEqual(relache, 120.0, delta=12.0)

    def test_un_taux_de_un_ne_touche_a_rien(self):
        """La colle à zéro : un taux de 1, rien ne bouge."""
        signal = bruit(0.3, 0.9)
        seuil, taux, rattrapage = mixdsp.glue_settings(0.0, -3.0)
        sortie, reduction = mixdsp.compress_block(
            signal, signal, seuil, taux, rattrapage, 10.0, 120.0,
            np.zeros(1))
        self.assertTrue(np.array_equal(sortie, signal))
        self.assertEqual(reduction, 0.0)

    def test_apres_le_passage_fort_le_son_redevient_exact(self):
        """La réduction qui retombe ne traîne pas sans fin à un milliardième
        de décibel : elle s'éteint, et le signal ressort à l'identique."""
        fort = self._au_dessus(20.0)[:, :SR // 10]
        calme = self._au_dessus(-10.0)
        calme = np.concatenate([calme] * 4, axis=1)[:, :int(3.6 * SR)]
        signal = np.concatenate([fort, calme], axis=1)
        sortie, _reduction = self._comprime(signal, attaque=10.0,
                                            relache=120.0)
        fin = SR // 10
        self.assertFalse(np.array_equal(sortie[:, :fin], signal[:, :fin]))
        self.assertTrue(np.array_equal(sortie[:, -fin:], signal[:, -fin:]))

    def test_les_deux_voies_baissent_ensemble(self):
        """La détection est liée : une crête à gauche baisse aussi la
        droite, sinon l'image stéréo se déplacerait à chaque coup."""
        signal = self._au_dessus(20.0)
        signal[1] *= 0.1
        sortie, _reduction = self._comprime(signal)
        moitie = signal.shape[1] // 2
        self.assertAlmostEqual(
            gain_db(signal[:1], sortie[:1]), gain_db(signal[1:], sortie[1:]),
            delta=0.01)
        self.assertLess(crete_db(sortie[1:, moitie:]) - self.SEUIL, -14.0)

    def test_par_blocs_ou_d_un_seul_tenant_le_meme_son(self):
        signal = bruit(0.4, 0.5)
        entier, reduction = self._comprime(signal, attaque=10.0,
                                           relache=120.0)
        for taille in (64, 1024, 5000):
            etat = np.zeros(1)
            pires = []

            def traiter(bloc):
                sortie, pire = self._comprime(bloc, attaque=10.0,
                                              relache=120.0, etat=etat)
                pires.append(pire)
                return sortie

            self.assertTrue(np.array_equal(par_blocs(traiter, signal, taille),
                                           entier), "blocs de %d" % taille)
            self.assertAlmostEqual(max(pires), reduction, places=9)

    def test_la_boucle_en_python_rend_le_meme_son(self):
        signal = bruit(0.05, 0.5)

        def calcul():
            etat = np.zeros(1)
            return par_blocs(
                lambda bloc: self._comprime(bloc, attaque=10.0,
                                            relache=120.0, etat=etat)[0],
                signal, signal.shape[1] // 2 + 1)

        compile_, python = self.sans_numba(calcul)
        self.assertLess(float(np.max(np.abs(compile_ - python))), 1e-12)


class TestLaSortieDuDeluge(SansNumba, unittest.TestCase):
    """La sortie de la machine (compresseur maître, saturation adoucie),
    jouée par tranches : le même son que d'un seul tenant."""

    def _fort(self, blocs: int = 400, graine: int = 11) -> np.ndarray:
        """Un bruit, à l'échelle entière du mélange, assez fort pour que le
        compresseur maître travaille et que la sortie sature."""
        return np.random.default_rng(graine).standard_normal(
            (2, blocs * dsp.BLOCK)) * 0.5 / dsp.OUTPUT_GAIN

    def _regles(self):
        return (None,
                dsp.MasterCompressor(threshold=0.5 * dsp.Q31,
                                     hpf=0.3 * dsp.Q31,
                                     blend=0.6 * dsp.Q31))

    def test_par_tranches_le_son_d_un_seul_tenant(self):
        signal = self._fort()
        for reglage in self._regles():
            entier = dsp.output_stage(signal, reglage)
            self.assertGreater(float(np.max(np.abs(entier))), 0.5)
            for taille in (100, 128, 1000, signal.shape[1]):
                sortie = dsp.OutputStage(reglage)
                morcele = par_blocs(sortie.process, signal, taille)
                self.assertLess(float(np.max(np.abs(morcele - entier))), 1e-9,
                                "tranches de %d" % taille)

    def test_un_dernier_bloc_incomplet_ne_change_rien_avant_lui(self):
        signal = self._fort()[:, :50000]         # 390 blocs et 80 échantillons
        entier = dsp.output_stage(signal)
        morcele = par_blocs(dsp.OutputStage().process, signal, 777)
        self.assertEqual(morcele.shape, entier.shape)
        complets = 50000 // dsp.BLOCK * dsp.BLOCK
        self.assertLess(float(np.max(np.abs(
            morcele[:, :complets] - entier[:, :complets]))), 1e-9)

    def test_sans_numba_le_meme_son(self):
        signal = self._fort(40)
        for reglage in self._regles():
            compile_, python = self.sans_numba(
                lambda: par_blocs(dsp.OutputStage(reglage).process, signal,
                                  300))
            self.assertLess(float(np.max(np.abs(compile_ - python))), 1e-9)
            self.assertLess(float(np.max(np.abs(
                compile_ - dsp.output_stage(signal, reglage)))), 1e-9)

    def test_un_bloc_vide_ne_fait_rien(self):
        sortie = dsp.OutputStage()
        self.assertEqual(sortie.process(np.zeros((2, 0))).shape, (2, 0))
        signal = self._fort(4)
        self.assertLess(float(np.max(np.abs(
            sortie.process(signal) - dsp.output_stage(signal)))), 1e-9)


class TestLaColle(unittest.TestCase):
    """Le compresseur doux de la sortie : un bouton, lui aussi."""

    def test_un_bouton_regle_la_colle(self):
        self.assertEqual(mixdsp.glue_settings(0.0, -10.0), (-12.0, 1.0, 0.0))
        seuil, taux, rattrapage = mixdsp.glue_settings(1.0, -10.0)
        self.assertAlmostEqual(seuil, -20.0)
        self.assertAlmostEqual(taux, 2.5)
        self.assertAlmostEqual(rattrapage, 10.0 * (1.0 - 1.0 / 2.5) / 2.0)
        self.assertEqual(mixdsp.glue_settings(4.0, -10.0),
                         mixdsp.glue_settings(1.0, -10.0))
        # Lente : elle laisse passer les attaques du morceau.
        self.assertEqual((mixdsp.GLUE_ATTACK_MS, mixdsp.GLUE_RELEASE_MS),
                         (30.0, 200.0))


class TestLaLargeur(SansNumba, unittest.TestCase):
    """Le côté — ce qui diffère entre la gauche et la droite — fois la
    largeur ; le grave n'est jamais élargi."""

    def _cote(self, frequence: float) -> np.ndarray:
        """Un sinus hors phase : rien au centre, tout sur le côté."""
        signal = sinus(frequence)
        signal[1] *= -1.0
        return signal

    def _large(self, signal, largeur):
        return mixdsp.width_block(signal, largeur, mixdsp.width_state())

    def test_a_un_rien_ne_bouge(self):
        signal = bruit()
        self.assertTrue(np.array_equal(self._large(signal, 1.0), signal))

    def test_a_zero_le_son_est_mono(self):
        sortie = self._large(bruit(), 0.0)
        self.assertTrue(np.allclose(sortie[0], sortie[1], atol=1e-15))
        # Et c'est la moyenne des deux voies.
        signal = bruit()
        self.assertTrue(np.allclose(sortie[0], (signal[0] + signal[1]) / 2.0,
                                    atol=1e-15))

    def test_un_son_mono_reste_mono(self):
        signal = sinus(440.0)
        for largeur in (0.0, 0.5, 1.5):
            sortie = self._large(signal, largeur)
            self.assertTrue(np.allclose(sortie, signal, atol=1e-12),
                            largeur)

    def test_elargir_ne_touche_pas_au_grave(self):
        """À 1,5 le côté monte de 3,5 dB dans le médium, et presque pas
        sous 120 Hz (1,1 dB à 50 Hz, 0,4 à 30 — mesuré) : un grave hors
        phase ne grossit pas."""
        medium = self._cote(2000.0)
        self.assertAlmostEqual(gain_db(medium, self._large(medium, 1.5)),
                               20.0 * math.log10(1.5), delta=0.1)
        grave = self._cote(50.0)
        self.assertLess(gain_db(grave, self._large(grave, 1.5)), 1.5)
        self.assertGreater(gain_db(grave, self._large(grave, 1.5)), -0.5)
        profond = self._cote(30.0)
        self.assertLess(abs(gain_db(profond, self._large(profond, 1.5))), 0.6)
        # Resserrer, en revanche, resserre tout.
        self.assertAlmostEqual(gain_db(grave, self._large(grave, 0.5)),
                               20.0 * math.log10(0.5), delta=0.01)
        # Hors de sa course, le bouton reste dans ses butées (0 à 2).
        self.assertTrue(np.array_equal(self._large(medium, 9.0),
                                       self._large(medium, 2.0)))
        self.assertTrue(np.array_equal(self._large(medium, -1.0),
                                       self._large(medium, 0.0)))

    def test_par_blocs_et_en_python_le_meme_son(self):
        signal = bruit(0.3)
        entier = self._large(signal, 1.4)
        for taille in (64, 1024):
            etat = mixdsp.width_state()
            self.assertTrue(np.array_equal(par_blocs(
                lambda bloc: mixdsp.width_block(bloc, 1.4, etat), signal,
                taille), entier), "blocs de %d" % taille)
        court = signal[:, :3000]

        def calcul():
            etat = mixdsp.width_state()
            return par_blocs(lambda bloc: mixdsp.width_block(bloc, 1.4, etat),
                             court, 1501)

        compile_, python = self.sans_numba(calcul)
        self.assertLess(float(np.max(np.abs(compile_ - python))), 1e-12)


class TestLeLimiteur(SansNumba, unittest.TestCase):
    """Rien ne dépasse le plafond — la crête vraie comprise — et ce qui ne
    le touche pas ressort intact."""

    PLAFOND = -1.0
    RETARD = mixdsp.Limiter.LOOKAHEAD

    #: Le silence ajouté après chaque signal d'essai : le limiteur rend ce
    #: qu'il tenait encore, et le son finit. Sans lui la sortie serait un
    #: tableau coupé net en plein son — une marche que la mesure de crête
    #: vraie verrait dépasser, et qui n'existe dans aucun fichier.
    QUEUE = 320

    def _limite(self, signal, pousse=0.0, taille=None):
        """``(sortie, plus forte réduction, crête vraie)`` ; la sortie a
        :data:`QUEUE` échantillons de plus que le signal."""
        from delugeapp.core import loudness

        limiteur = mixdsp.Limiter(self.PLAFOND)
        reductions = []

        def traiter(bloc):
            sortie, reduction = limiteur.process(bloc, pousse)
            reductions.append(reduction)
            return sortie

        entier = np.concatenate([signal, np.zeros((2, self.QUEUE))], axis=1)
        sortie = par_blocs(traiter, entier, taille or entier.shape[1])
        # Le gain suffit toujours : l'écrêtage de sûreté, après lui, n'a
        # touché aucun échantillon.
        self.assertEqual(limiteur.clipped, 0)
        return sortie, max(reductions), loudness.true_peak_db(sortie)

    def _retarde(self, signal) -> np.ndarray:
        """Le signal tel qu'il ressortirait d'un limiteur au repos."""
        return np.concatenate([
            np.zeros((2, self.RETARD)), signal,
            np.zeros((2, self.QUEUE - self.RETARD))], axis=1)

    def test_rien_ne_depasse_le_plafond(self):
        """Un bruit douze décibels trop fort : la crête vraie de la sortie
        reste sous le plafond, et pas loin dessous — le limiteur retient ce
        qu'il faut, pas plus."""
        signal = bruit(2.0, 0.9, graine=21)
        sortie, reduction, crete = self._limite(signal)
        self.assertLessEqual(crete, self.PLAFOND)
        self.assertGreater(crete, self.PLAFOND - 1.0)
        self.assertGreater(reduction, 9.0)
        self.assertLess(reduction, 16.0)
        self.assertTrue(np.all(np.isfinite(sortie)))

    def test_une_crete_seule_et_une_crete_entre_deux_echantillons(self):
        clic = sinus(200.0, 0.5, 0.05)
        clic[:, 5000] = 3.0
        sortie, _reduction, crete = self._limite(clic)
        self.assertLessEqual(crete, self.PLAFOND)
        # Le gain est descendu juste à temps, et juste ce qu'il faut : le
        # clic ressort à la cible — un dixième de décibel sous le plafond —
        # au millième près. Une fenêtre trop courte, une mesure décalée de
        # quelques échantillons, et il la dépasserait.
        self.assertAlmostEqual(crete_db(sortie), self.PLAFOND - 0.1,
                               delta=0.001)
        self.assertEqual(int(np.argmax(np.abs(sortie[0]))),
                         5000 + self.RETARD)
        # Un sinus au quart de la fréquence d'échantillonnage, déphasé de
        # 45° : ses échantillons sont sous le plafond, sa crête 2 dB dessus.
        cache = sinus(SR / 4.0, 0.5, 10.0 ** (1.0 / 20.0), math.pi / 4.0)
        self.assertLess(crete_db(cache), self.PLAFOND)
        _sortie, reduction, crete = self._limite(cache)
        self.assertLessEqual(crete, self.PLAFOND)
        self.assertGreater(reduction, 1.5)

    def test_le_dernier_recours_ecrete_et_le_dit(self):
        """Si le gain manquait à son travail — ici, sa cible faussée au-dessus
        du plafond —, aucun échantillon ne passerait pour autant, et le
        compteur le dirait."""
        limiteur = mixdsp.Limiter(self.PLAFOND)
        limiteur._target = 2.0
        sortie, _reduction = limiteur.process(bruit(0.2, 0.9, graine=4))
        self.assertGreater(limiteur.clipped, 0)
        self.assertLessEqual(crete_db(sortie), self.PLAFOND + 1e-9)

    def test_sous_le_plafond_le_son_ressort_intact_et_retarde(self):
        signal = sinus(1000.0, 0.5, 10.0 ** ((self.PLAFOND - 3.0) / 20.0))
        sortie, reduction, _crete = self._limite(signal)
        self.assertEqual(self.RETARD, 220)
        self.assertTrue(np.all(sortie[:, :self.RETARD] == 0.0))
        self.assertTrue(np.array_equal(sortie, self._retarde(signal)))
        self.assertEqual(reduction, 0.0)

    def test_pousser_monte_le_niveau(self):
        signal = sinus(1000.0, 0.5, 0.05)
        sortie, _reduction, _crete = self._limite(signal, pousse=6.0)
        self.assertTrue(np.allclose(
            sortie, self._retarde(signal) * 10.0 ** (6.0 / 20.0),
            atol=1e-15))
        # Poussé jusqu'au plafond, il n'y passe pas.
        sortie, reduction, crete = self._limite(signal, pousse=40.0)
        self.assertLessEqual(crete, self.PLAFOND)
        self.assertGreater(reduction, 10.0)

    def test_apres_la_crete_le_gain_revient_et_le_son_redevient_exact(self):
        calme = sinus(1000.0, 1.5, 0.1)
        signal = calme.copy()
        signal[:, 1000:1400] *= 20.0
        sortie, _reduction, _crete = self._limite(signal)
        retarde = self._retarde(signal)
        # Pendant la crête, et un instant avant elle : retenu.
        self.assertFalse(np.array_equal(sortie[:, 1100:1700],
                                        retarde[:, 1100:1700]))
        self.assertLess(float(np.max(np.abs(sortie[:, 1000:1220]))),
                        float(np.max(np.abs(retarde[:, 1000:1220]))))
        # Une seconde plus tard : à l'identique.
        self.assertTrue(np.array_equal(sortie[:, -SR // 4:],
                                       retarde[:, -SR // 4:]))

    def test_le_grave_n_est_pas_dechire(self):
        """Un 50 Hz dont seules les crêtes dépassent : une relâche trop
        vive rendrait le gain entre deux crêtes (dix millisecondes) et le
        reprendrait à chacune — la forme de l'onde en serait changée. Il ne
        doit presque pas bouger."""
        signal = sinus(50.0, 1.0, 1.0)
        sortie, reduction, crete = self._limite(signal)
        self.assertLessEqual(crete, self.PLAFOND)
        self.assertGreater(reduction, 0.9)
        etabli = slice(SR // 2, SR)
        retarde = self._retarde(signal)
        fort = np.abs(retarde[0, etabli]) > 0.2
        gain = sortie[0, etabli][fort] / retarde[0, etabli][fort]
        self.assertLess(20.0 * math.log10(float(gain.max() / gain.min())),
                        0.3)

    def test_par_blocs_et_en_python_le_meme_son(self):
        signal = bruit(0.5, 0.9, graine=23)
        entier, _reduction, _crete = self._limite(signal)
        for taille in (64, 1024, 5000):
            morcele, _reduction, _crete = self._limite(signal, taille=taille)
            self.assertTrue(np.array_equal(morcele, entier),
                            "blocs de %d" % taille)
        court = signal[:, :4000]
        compile_, python = self.sans_numba(
            lambda: self._limite(court, taille=1501)[0])
        self.assertLess(float(np.max(np.abs(compile_ - python))), 1e-12)


# --------------------------------------------------------------------------- #
# Le master audio (chantier 4, partie D) : nettoyer, égaliser, trois bandes,
# chaleur
# --------------------------------------------------------------------------- #

def raie_db(signal: np.ndarray, frequence: float) -> float:
    """La force d'une raie dans la voie gauche, en dB sous la plus forte."""
    voie = signal[0] * np.hanning(signal.shape[1])
    spectre = np.abs(np.fft.rfft(voie))
    rang = int(round(frequence * signal.shape[1] / SR))
    return 20.0 * math.log10(max(float(spectre[rang - 2:rang + 3].max()),
                                 1e-30) / float(spectre.max()))


class TestLeNettoyage(SansNumba, unittest.TestCase):
    """Le passe-haut du master (24 dB par octave) et le grave mono."""

    def test_le_passe_haut_retire_l_infra_grave_et_le_continu(self):
        etat = mixdsp.clean_state()
        signal = sinus(15.0, 2.0)
        sortie = mixdsp.clean_block(signal, 30.0, etat)
        # Une octave sous la coupure : 24 dB de moins, à un décibel près.
        self.assertAlmostEqual(gain_db(signal, sortie), -24.0, delta=1.0)
        # Deux octaves au-dessus : rien, à un dixième de décibel.
        haut = sinus(120.0, 1.0)
        self.assertAlmostEqual(
            gain_db(haut, mixdsp.clean_block(haut, 30.0,
                                             mixdsp.clean_state())),
            0.0, delta=0.1)
        # Un décalage de 0,2 : parti après une seconde.
        decale = sinus(440.0, 2.0, 0.3) + 0.2
        net = mixdsp.clean_block(decale, 30.0, mixdsp.clean_state())
        self.assertLess(abs(float(net[:, SR:].mean())), 1e-4)

    def test_eteint_il_rend_le_son_a_l_identique(self):
        signal = bruit(0.2)
        self.assertIs(mixdsp.clean_block(signal, 0.0, mixdsp.clean_state()),
                      signal)

    def test_le_grave_mono(self):
        etat = mixdsp.mono_bass_state()
        # Deux voies hors phase : sous la coupure, le côté s'en va.
        grave = sinus(30.0, 2.0) * np.array([[1.0], [-1.0]]) \
            + sinus(30.0, 2.0)
        sortie = mixdsp.mono_bass_block(grave, 120.0, etat)
        moitie = sortie[:, SR:]
        self.assertLess(float(np.max(np.abs(moitie[0] - moitie[1]))),
                        0.01 * float(np.max(np.abs(moitie))))
        # Deux octaves au-dessus, le côté passe à un dixième de décibel — et
        # reste un côté : la droite, l'opposé de la gauche.
        large = sinus(480.0, 1.0) * np.array([[1.0], [-1.0]])
        sortie = mixdsp.mono_bass_block(large, 120.0,
                                        mixdsp.mono_bass_state())
        self.assertAlmostEqual(gain_db(large, sortie), 0.0, delta=0.1)
        self.assertLess(float(np.max(np.abs(sortie[0] + sortie[1]))), 1e-9)
        # Le milieu ne bouge pas.
        milieu = sinus(30.0, 1.0)
        self.assertTrue(np.allclose(
            mixdsp.mono_bass_block(milieu, 120.0, mixdsp.mono_bass_state()),
            milieu, atol=1e-12))
        # Éteint : à l'identique.
        self.assertIs(mixdsp.mono_bass_block(grave, 0.0,
                                             mixdsp.mono_bass_state()), grave)

    def test_par_blocs_et_en_python_le_meme_son(self):
        signal = bruit(0.4, graine=31) + 0.1
        entier = mixdsp.clean_block(signal, 30.0, mixdsp.clean_state())
        etat = mixdsp.clean_state()
        morcele = par_blocs(lambda b: mixdsp.clean_block(b, 30.0, etat),
                            signal, 777)
        self.assertTrue(np.array_equal(morcele, entier))
        mono = mixdsp.mono_bass_block(signal, 120.0, mixdsp.mono_bass_state())
        etat = mixdsp.mono_bass_state()
        self.assertTrue(np.array_equal(par_blocs(
            lambda b: mixdsp.mono_bass_block(b, 120.0, etat), signal, 777),
            mono))
        court = signal[:, :3000]
        compile_, python = self.sans_numba(lambda: mixdsp.mono_bass_block(
            mixdsp.clean_block(court, 30.0, mixdsp.clean_state()), 120.0,
            mixdsp.mono_bass_state()))
        self.assertLess(float(np.max(np.abs(compile_ - python))), 1e-12)


class TestLEgaliseurDuMaster(SansNumba, unittest.TestCase):
    """Quatre bandes : un plateau grave, deux cloches, un plateau aigu."""

    def test_la_reponse_mesuree_est_la_reponse_calculee(self):
        coefs = mixdsp.eq4(3.0, -2.0, 1.5, -4.0)
        self.assertEqual(coefs.shape, (4, 5))
        attendue = mixdsp.response_db(coefs, FREQUENCES)
        for frequence, calculee in zip(FREQUENCES, attendue):
            signal = sinus(frequence)
            sortie = mixdsp.filter_block(signal, coefs, mixdsp.new_state(4))
            self.assertAlmostEqual(gain_db(signal, sortie), float(calculee),
                                   delta=0.1, msg="%g Hz" % frequence)

    def test_chaque_bande_a_sa_place(self):
        reponse = mixdsp.response_db
        grave = mixdsp.eq4(6.0, 0.0, 0.0, 0.0)
        self.assertAlmostEqual(float(reponse(grave, [30.0])[0]), 6.0,
                               delta=0.5)
        self.assertLess(abs(float(reponse(grave, [5000.0])[0])), 0.2)
        aigu = mixdsp.eq4(0.0, 0.0, 0.0, -6.0)
        self.assertAlmostEqual(float(reponse(aigu, [18000.0])[0]), -6.0,
                               delta=0.5)
        bas_medium = mixdsp.eq4(0.0, 4.0, 0.0, 0.0)
        self.assertAlmostEqual(float(reponse(bas_medium, [500.0])[0]), 4.0,
                               delta=0.05)
        haut_medium = mixdsp.eq4(0.0, 0.0, -3.0, 0.0, highmid_hz=3000.0)
        self.assertAlmostEqual(float(reponse(haut_medium, [3000.0])[0]),
                               -3.0, delta=0.05)
        # Un plateau donne la moitié de son gain à sa propre fréquence.
        self.assertAlmostEqual(float(reponse(grave, [200.0])[0]), 3.0,
                               delta=0.1)
        self.assertAlmostEqual(float(reponse(aigu, [5000.0])[0]), -3.0,
                               delta=0.1)
        decale = mixdsp.eq4(0.0, 0.0, 0.0, -6.0, high_hz=8000.0)
        self.assertAlmostEqual(float(reponse(decale, [8000.0])[0]), -3.0,
                               delta=0.1)

    def test_au_neutre_quatre_identites(self):
        self.assertEqual(mixdsp.eq4(0.0, 0.0, 0.0, 0.0).tolist(),
                         [list(mixdsp.IDENTITY)] * 4)


class TestLesTroisBandes(SansNumba, unittest.TestCase):
    """Les coupures de Linkwitz-Riley : trois bandes dont la somme a un
    module plat."""

    def _bandes(self, signal, bas=200.0, haut=2500.0, taille=None):
        etat = mixdsp.crossover_state()
        if taille is None:
            return mixdsp.split3(signal, bas, haut, etat)
        morceaux = [mixdsp.split3(signal[:, d:d + taille], bas, haut, etat)
                    for d in range(0, signal.shape[1], taille)]
        return tuple(np.concatenate([m[i] for m in morceaux], axis=1)
                     for i in range(3))

    def test_la_somme_a_un_module_plat(self):
        for frequence in (30.0, 100.0, 200.0, 700.0, 2500.0, 6000.0,
                          16000.0):
            signal = sinus(frequence, 1.0)
            somme = sum(self._bandes(signal))
            self.assertAlmostEqual(gain_db(signal, somme), 0.0, delta=0.1,
                                   msg="%g Hz" % frequence)
        # Deux coupures proches : sans le passe-tout du grave, la somme se
        # creuserait d'un demi-décibel entre elles.
        for frequence in (300.0, 600.0, 1200.0):
            signal = sinus(frequence, 1.0)
            somme = sum(self._bandes(signal, 300.0, 1200.0))
            self.assertAlmostEqual(gain_db(signal, somme), 0.0, delta=0.05,
                                   msg="%g Hz, coupures proches" % frequence)

    def test_chaque_bande_a_moins_six_a_sa_coupure(self):
        bas = sinus(200.0, 1.0)
        grave, medium, _aigu = self._bandes(bas)
        self.assertAlmostEqual(gain_db(bas, grave), -6.02, delta=0.2)
        self.assertAlmostEqual(gain_db(bas, medium), -6.02, delta=0.3)
        haut = sinus(2500.0, 1.0)
        _grave, medium, aigu = self._bandes(haut)
        self.assertAlmostEqual(gain_db(haut, aigu), -6.02, delta=0.2)
        self.assertAlmostEqual(gain_db(haut, medium), -6.02, delta=0.3)
        # Loin des coupures, chaque son est dans sa bande.
        grave, _m, _a = self._bandes(sinus(40.0, 1.0))
        self.assertAlmostEqual(gain_db(sinus(40.0, 1.0), grave), 0.0,
                               delta=0.1)

    def test_par_blocs_et_en_python_le_meme_son(self):
        signal = bruit(0.3, graine=37)
        entier = self._bandes(signal)
        morcele = self._bandes(signal, taille=911)
        for a, b in zip(entier, morcele):
            self.assertTrue(np.array_equal(a, b))
        court = signal[:, :2000]
        compile_, python = self.sans_numba(
            lambda: np.vstack(self._bandes(court)))
        self.assertLess(float(np.max(np.abs(compile_ - python))), 1e-12)

    def test_un_bouton_par_bande(self):
        self.assertEqual(mixdsp.band_settings(0.0, -12.0), (-15.0, 1.0, 0.0))
        seuil, taux, rattrapage = mixdsp.band_settings(1.0, -12.0)
        self.assertAlmostEqual(seuil, -24.0)
        self.assertAlmostEqual(taux, 3.0)
        self.assertAlmostEqual(rattrapage, 12.0 * (1.0 - 1.0 / 3.0) / 2.0)
        self.assertEqual(mixdsp.band_settings(5.0, -12.0),
                         mixdsp.band_settings(1.0, -12.0))


class TestLaChaleur(unittest.TestCase):
    """Une saturation douce : rien à bas niveau, des harmoniques et des
    crêtes arrondies quand le son est fort."""

    def test_a_bas_niveau_rien_ne_change(self):
        doux = sinus(1000.0, 0.5, 10.0 ** (-30.0 / 20.0))
        self.assertAlmostEqual(gain_db(doux, mixdsp.warmth_block(doux, 1.0)),
                               0.0, delta=0.1)

    def test_fort_les_cretes_s_arrondissent_et_chantent(self):
        fort = sinus(1000.0, 0.5, 1.0)
        chaud = mixdsp.warmth_block(fort, 1.0)
        self.assertLess(float(np.max(np.abs(chaud))), 0.9)
        self.assertGreater(raie_db(chaud, 3000.0), -40.0)
        self.assertLess(raie_db(fort, 3000.0), -80.0)
        # Plus de chaleur, plus d'harmonique.
        tiede = mixdsp.warmth_block(fort, 0.25)
        self.assertLess(raie_db(tiede, 3000.0), raie_db(chaud, 3000.0))
        # La formule : à 0,25, k = 1,75 — la crête d'un sinus à pleine
        # échelle tombe à 1 + 0,25·(tanh(1,75)/1,75 − 1).
        attendu = 1.0 + 0.25 * (math.tanh(1.75) / 1.75 - 1.0)
        self.assertAlmostEqual(float(np.max(tiede)), attendu, delta=0.002)

    def test_a_zero_l_identite(self):
        signal = bruit(0.1)
        self.assertIs(mixdsp.warmth_block(signal, 0.0), signal)
        self.assertIs(mixdsp.warmth_block(signal, -1.0), signal)


if __name__ == "__main__":
    unittest.main()
