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


class TestLEgaliseur(SansNumba, unittest.TestCase):
    """Des biquads en cascade : ce qu'ils font se calcule, et se mesure."""

    FORMES = {
        "passe-haut 120 Hz": lambda: [mixdsp.low_cut(120.0)],
        "plateau grave +6 dB": lambda: [mixdsp.low_shelf(100.0, 6.0)],
        "plateau grave -9 dB": lambda: [mixdsp.low_shelf(100.0, -9.0)],
        "plateau aigu +4 dB": lambda: [mixdsp.high_shelf(8000.0, 4.0)],
        "cloche -6 dB a 1 kHz": lambda: [mixdsp.bell(1000.0, -6.0)],
        "cloche +8 dB a 3 kHz": lambda: [mixdsp.bell(3000.0, 8.0, 2.0)],
        "tranche": lambda: mixdsp.strip_eq(80.0, 3.0, -4.0, 2500.0, 2.0),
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
        neutre = mixdsp.strip_eq(0.0, 0.0, 0.0, 1000.0, 0.0)
        self.assertEqual(neutre.shape, (4, 5))
        self.assertEqual(neutre.tolist(), [list(mixdsp.IDENTITY)] * 4)
        sortie = self._passe(neutre, signal)
        self.assertTrue(np.array_equal(sortie, signal))
        # Un passe-haut éteint (0 Hz, ou moins) est neutre lui aussi.
        self.assertEqual(mixdsp.low_cut(0.0), mixdsp.IDENTITY)
        self.assertEqual(mixdsp.low_cut(-5.0), mixdsp.IDENTITY)

    def test_la_tranche_a_ses_quatre_bandes_a_leur_place(self):
        """Passe-haut, grave à 100 Hz, médium où l'on veut, aigu à 8 kHz —
        dans cet ordre."""
        tranche = mixdsp.strip_eq(80.0, 3.0, -4.0, 2500.0, 2.0)
        self.assertEqual(tranche.tolist(), [
            list(mixdsp.low_cut(80.0)), list(mixdsp.low_shelf(100.0, 3.0)),
            list(mixdsp.bell(2500.0, -4.0)),
            list(mixdsp.high_shelf(8000.0, 2.0))])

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
        coefs = mixdsp.strip_eq(90.0, 4.0, -3.0, 1800.0, 5.0)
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
        coefs = mixdsp.strip_eq(90.0, 4.0, -3.0, 1800.0, 5.0)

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

    def test_un_seul_bouton_regle_le_seuil_le_taux_et_le_rattrapage(self):
        self.assertEqual(mixdsp.comp_settings(0.0, -12.0), (-18.0, 1.0, 0.0))
        seuil, taux, rattrapage = mixdsp.comp_settings(1.0, -12.0)
        self.assertAlmostEqual(seuil, -36.0)
        self.assertAlmostEqual(taux, 4.0)
        self.assertAlmostEqual(rattrapage, 24.0 * 0.75 / 2.0)
        # Le niveau de référence de la piste déplace le seuil avec lui : le
        # bouton fait la même chose à une piste forte et à une piste faible.
        self.assertAlmostEqual(mixdsp.comp_settings(0.5, -30.0)[0],
                               mixdsp.comp_settings(0.5, -12.0)[0] - 18.0)
        # Hors de sa course, le bouton reste dans ses butées.
        self.assertEqual(mixdsp.comp_settings(-1.0, -12.0),
                         mixdsp.comp_settings(0.0, -12.0))
        self.assertEqual(mixdsp.comp_settings(3.0, -12.0),
                         mixdsp.comp_settings(1.0, -12.0))

    def test_le_bouton_a_zero_ne_touche_a_rien(self):
        signal = bruit(0.3, 0.9)
        seuil, taux, rattrapage = mixdsp.comp_settings(0.0, -3.0)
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


class TestLaPompe(SansNumba, unittest.TestCase):
    """Le grave de la batterie baisse une piste un instant à chaque coup :
    la « pompe » de la house."""

    BPM = 120.0

    def _coups(self, secondes: float = 3.0) -> np.ndarray:
        """Une grosse caisse de synthèse à chaque noire : 60 Hz qui
        s'éteint en 80 ms, à pleine échelle."""
        n = int(secondes * SR)
        voie = np.zeros(n)
        pas = int(60.0 / self.BPM * SR)
        t = np.arange(pas) / SR
        coup = np.sin(2 * math.pi * 60.0 * t + math.pi / 2) \
            * np.exp(-t / 0.08)
        for debut in range(0, n - pas + 1, pas):
            voie[debut:debut + pas] = coup
        return np.vstack([voie, voie])

    def _pompe(self, piste, cle, profondeur=6.0, etat=None):
        etat = np.zeros(1) if etat is None else etat
        return mixdsp.duck_block(piste, cle, profondeur, -18.0, 125.0, etat)

    def test_la_piste_baisse_a_chaque_coup_et_revient(self):
        cle = self._coups()
        piste = constant(1.0, 3.0)
        gain = 20.0 * np.log10(self._pompe(piste, cle)[0])
        pas = int(60.0 / self.BPM * SR)
        for coup in range(1, 5):
            temps = gain[coup * pas:(coup + 1) * pas]
            self.assertAlmostEqual(float(temps.min()), -6.0, delta=1.0,
                                   msg="coup %d" % coup)
            self.assertGreater(float(temps[-1]), -1.0, "avant le coup suivant")
        # Plus profonde quand on le demande.
        creuse = 20.0 * np.log10(self._pompe(piste, cle, 12.0)[0])
        self.assertAlmostEqual(float(creuse[pas:2 * pas].min()), -12.0,
                               delta=1.5)
        # Une clé deux fois plus forte ne creuse pas davantage : la
        # profondeur demandée est un plafond.
        forte = 20.0 * np.log10(self._pompe(piste, cle * 2.0)[0])
        self.assertAlmostEqual(float(forte[pas:2 * pas].min()), -6.0,
                               delta=1.0)

    def test_la_pompe_suit_la_force_du_coup(self):
        """Entière quand la clé est 18 dB au-dessus de son plancher ; à
        mi-chemin, la moitié ; sous le plancher, rien."""
        piste = constant(1.0, 1.0)
        for au_dessus, attendu in ((18.0, -6.0), (9.0, -3.0), (0.0, 0.0),
                                   (-6.0, 0.0)):
            cle = constant(10.0 ** ((-18.0 + au_dessus) / 20.0), 1.0)
            gain = 20.0 * np.log10(self._pompe(piste, cle)[0])
            self.assertAlmostEqual(float(gain[-1]), attendu, delta=0.05,
                                   msg="%g dB au-dessus" % au_dessus)

    def test_la_pompe_ne_bat_pas_a_la_frequence_du_grave(self):
        """Un 50 Hz repasse par zéro toutes les 10 ms : la relâche tient
        la réduction d'une crête à la suivante, sinon la piste tremblerait
        cent fois par seconde."""
        cle = sinus(50.0, 1.0, 1.0)
        gain = 20.0 * np.log10(self._pompe(constant(1.0, 1.0), cle)[0])
        etabli = gain[SR // 2:]
        self.assertAlmostEqual(float(etabli.min()), -6.0, delta=0.5)
        self.assertLess(float(etabli.max() - etabli.min()), 0.6)

    def test_sans_coup_la_piste_ressort_intacte(self):
        piste = bruit(0.5)
        sortie = self._pompe(piste, np.zeros_like(piste))
        self.assertTrue(np.array_equal(sortie, piste))
        # Une pompe de profondeur nulle non plus ne touche à rien.
        sortie = self._pompe(piste, self._coups(0.5), 0.0)
        self.assertTrue(np.array_equal(sortie, piste))

    def test_la_cle_est_le_grave_de_la_batterie(self):
        """Un charleston ne fait pas pomper : la clé ne garde que ce qui
        sonne sous 150 Hz."""
        grave = mixdsp.low_key(sinus(60.0), mixdsp.new_state(2))
        aigu = mixdsp.low_key(sinus(8000.0), mixdsp.new_state(2))
        medium = mixdsp.low_key(sinus(600.0), mixdsp.new_state(2))
        moitie = SR // 2
        self.assertGreater(niveau_db(grave[:, moitie:]),
                           niveau_db(sinus(60.0)[:, moitie:]) - 1.0)
        self.assertLess(niveau_db(medium[:, moitie:]),
                        niveau_db(sinus(600.0)[:, moitie:]) - 40.0)
        self.assertLess(niveau_db(aigu[:, moitie:]), -100.0)

    def test_par_blocs_et_en_python_le_meme_son(self):
        cle = self._coups(1.0)
        piste = bruit(1.0)
        entier = self._pompe(piste, cle)
        for taille in (64, 1024):
            etat = np.zeros(1)
            morcele = np.concatenate([
                self._pompe(piste[:, d:d + taille], cle[:, d:d + taille],
                            etat=etat)
                for d in range(0, piste.shape[1], taille)], axis=1)
            self.assertTrue(np.array_equal(morcele, entier),
                            "blocs de %d" % taille)
        def calcul():
            # En deux blocs : la réduction en cours passe de l'un à l'autre
            # dans les deux façons de calculer.
            etat = np.zeros(1)
            return np.concatenate([
                self._pompe(piste[:, d:d + 1500], cle[:, d:d + 1500],
                            etat=etat) for d in (0, 1500)], axis=1)

        compile_, python = self.sans_numba(calcul)
        self.assertLess(float(np.max(np.abs(compile_ - python))), 1e-12)
        self.assertTrue(np.array_equal(compile_, entier[:, :3000]))


# --------------------------------------------------------------------------- #
# La réverbération, l'écho
# --------------------------------------------------------------------------- #

def impulsion(secondes: float) -> np.ndarray:
    """Un clic à pleine échelle sur les deux voies, puis du silence."""
    signal = np.zeros((2, int(secondes * SR)))
    signal[:, 0] = 1.0
    return signal


def bande(signal: np.ndarray, bas: float, haut: float) -> np.ndarray:
    """Ce que le signal porte entre ``bas`` et ``haut`` Hz : 24 dB par
    octave de chaque côté. Des filtres qui s'éteignent en quelques
    millisecondes — une coupure nette par transformée sonnerait plus
    longtemps que la réverbération qu'on mesure."""
    coefs = np.array([mixdsp.low_cut(bas), mixdsp.low_cut(bas),
                      mixdsp._low_pass(haut, 0.7071),
                      mixdsp._low_pass(haut, 0.7071)])
    return mixdsp.filter_block(signal, coefs, mixdsp.new_state(4))


def resonance(reponse: np.ndarray) -> float:
    """La durée de résonance (les 60 dB) d'une réponse à un clic, lue sur sa
    pente entre −5 et −35 dB — l'intégration à rebours de Schroeder."""
    energie = np.cumsum(np.sum(np.square(reponse), axis=0)[::-1])[::-1]
    courbe = 10.0 * np.log10(np.maximum(energie / energie[0], 1e-30))
    debut = int(np.argmax(courbe <= -5.0))
    fin = int(np.argmax(courbe <= -35.0))
    return 2.0 * (fin - debut) / SR


class TestLaReverberation(SansNumba, unittest.TestCase):
    """Huit lignes à retard bouclées : la résonance dure ce que dit la
    taille, s'assombrit avec le ton, et s'éteint."""

    def test_la_taille_fait_la_duree(self):
        self.assertAlmostEqual(mixdsp.Reverb(0.0).rt60(), 0.3)
        self.assertAlmostEqual(mixdsp.Reverb(1.0).rt60(), 6.0)
        self.assertAlmostEqual(mixdsp.Reverb(0.5).rt60(),
                               0.3 * math.sqrt(20.0))
        # Hors de sa course, le bouton reste dans ses butées.
        self.assertAlmostEqual(mixdsp.Reverb(7.0).rt60(), 6.0)
        self.assertAlmostEqual(mixdsp.Reverb(-1.0).rt60(), 0.3)
        salle = mixdsp.Reverb(0.2)
        salle.set(0.9, 0.5)
        self.assertAlmostEqual(salle.rt60(), 0.3 * 20.0 ** 0.9)
        # La durée que la console annonce est celle que fait la salle.
        for taille in (0.0, 0.35, 0.5, 1.0, 7.0, -1.0):
            self.assertAlmostEqual(mixdsp.reverb_seconds(taille),
                                   mixdsp.Reverb(taille).rt60())

    def test_la_resonance_dure_ce_que_dit_la_taille(self):
        """Mesurée sur le grave et le médium (sous 1 kHz), que le ton
        n'assombrit pas."""
        for taille in (0.2, 0.5, 0.9):
            salle = mixdsp.Reverb(taille, 1.0)
            reponse = salle.process(impulsion(2.0 * salle.rt60()))
            mesuree = resonance(bande(reponse, 60.0, 1000.0))
            self.assertAlmostEqual(mesuree / salle.rt60(), 1.0, delta=0.2,
                                   msg="taille %g : %.2f s pour %.2f s" % (
                                       taille, mesuree, salle.rt60()))

    def test_le_ton_eteint_l_aigu_plus_vite(self):
        def aigu(ton):
            salle = mixdsp.Reverb(0.5, ton)
            reponse = salle.process(impulsion(2.0 * salle.rt60()))
            return (resonance(bande(reponse, 4000.0, 8000.0)),
                    resonance(bande(reponse, 60.0, 1000.0)))

        sombre_aigu, sombre_grave = aigu(0.0)
        claire_aigu, claire_grave = aigu(1.0)
        self.assertLess(sombre_aigu, 0.5 * sombre_grave)
        self.assertGreater(claire_aigu, 1.5 * sombre_aigu)
        self.assertAlmostEqual(sombre_grave / claire_grave, 1.0, delta=0.15)

    def test_rien_avant_le_premier_retour_puis_deux_voies_differentes(self):
        salle = mixdsp.Reverb(0.5, 0.5)
        reponse = salle.process(impulsion(1.0))
        premier = int(np.argmax(np.any(reponse != 0.0, axis=0)))
        # La plus courte des huit lignes : 1 009 échantillons, 23 ms.
        self.assertEqual(premier, 1009)
        gauche, droite = reponse[0, 2000:], reponse[1, 2000:]
        correlation = float(np.corrcoef(gauche, droite)[0, 1])
        self.assertLess(abs(correlation), 0.4)
        self.assertGreater(niveau_db(reponse[:, 2000:20000]), -60.0)

    def test_le_debut_de_la_resonance_est_dense(self):
        """Deux passe-tout étalent le son avant les lignes : après un clic,
        les cent premières millisecondes sont pleines (2 400 échantillons
        au-dessus du centième de la crête, mesuré) — sans eux, 650 : huit
        échos qu'on compterait."""
        reponse = mixdsp.Reverb(0.5, 0.5).process(impulsion(0.25))
        debut = np.abs(reponse[0, 1009:1009 + SR // 10])
        self.assertGreater(int(np.sum(debut > 0.01 * debut.max())), 1800)

    def test_le_retour_a_un_niveau_qu_on_entend(self):
        """Envoi à fond, retour à 0 dB : un bruit tenu ressort 6 dB sous
        lui-même pour une résonance moyenne — mesuré d'abord à 18 dB, où
        la réverbération n'aurait presque rien donné."""
        entree = bruit(6.0, 0.1, graine=4)
        sortie = mixdsp.Reverb(0.5, 0.5).process(entree)
        ecart = niveau_db(entree[:, 3 * SR:]) - niveau_db(sortie[:, 3 * SR:])
        self.assertAlmostEqual(ecart, 6.0, delta=1.5)

    def test_elle_reste_bornee_et_s_eteint(self):
        salle = mixdsp.Reverb(1.0, 1.0)
        entree = bruit(10.0, 0.1, graine=3)
        sortie = salle.process(entree)
        self.assertTrue(np.all(np.isfinite(sortie)))
        self.assertLess(float(np.max(np.abs(sortie))), 4.0)
        # Une petite salle, après son clic : le silence, pour de bon.
        petite = mixdsp.Reverb(0.2, 0.5)
        petite.process(impulsion(0.1))
        queue = petite.process(np.zeros((2, 3 * SR)))
        self.assertLess(float(np.max(np.abs(queue[:, -SR:]))), 1e-6)
        fin = petite.process(np.zeros((2, 12 * SR)))
        self.assertTrue(np.all(fin[:, -SR:] == 0.0))

    def test_le_meme_son_deux_fois_par_blocs_et_en_python(self):
        entree = bruit(0.5, 0.2, graine=5)
        entier = mixdsp.Reverb(0.6, 0.4).process(entree)
        self.assertTrue(np.array_equal(
            mixdsp.Reverb(0.6, 0.4).process(entree), entier))
        for taille in (64, 1024, 5000):
            salle = mixdsp.Reverb(0.6, 0.4)
            self.assertTrue(np.array_equal(
                par_blocs(salle.process, entree, taille), entier),
                "blocs de %d" % taille)
        court = entree[:, :3000]

        def calcul():
            salle = mixdsp.Reverb(0.6, 0.4)
            return par_blocs(salle.process, court, 1501)

        compile_, python = self.sans_numba(calcul)
        self.assertLess(float(np.max(np.abs(compile_ - python))), 1e-12)
        self.assertTrue(np.array_equal(compile_, entier[:, :3000]))

    def test_sans_numba_les_lignes_restent_des_listes(self):
        """Douze mille nombres à convertir à chaque bloc coûteraient plus
        que le calcul : l'état garde la forme que la boucle demande, et la
        reprend si numba revient — sans rien perdre du son."""
        if not dsp.compiled():
            self.skipTest("numba n'est pas installé")
        self.addCleanup(setattr, dsp, "_compiled", True)
        entree = bruit(0.1, 0.2, graine=9)
        entier = mixdsp.Reverb(0.4, 0.5).process(entree)
        salle = mixdsp.Reverb(0.4, 0.5)
        debut = salle.process(entree[:, :1000])
        self.assertIsInstance(salle._buf, np.ndarray)
        dsp._compiled = False
        milieu = salle.process(entree[:, 1000:2000])
        self.assertIsInstance(salle._buf, list)
        self.assertIsInstance(salle._mem, list)
        dsp._compiled = True
        fin = salle.process(entree[:, 2000:])
        self.assertIsInstance(salle._buf, np.ndarray)
        self.assertLess(float(np.max(np.abs(
            np.concatenate([debut, milieu, fin], axis=1) - entier))), 1e-12)


class TestLEcho(SansNumba, unittest.TestCase):
    """Un retard calé sur le tempo, qui passe d'une voie à l'autre."""

    def test_les_divisions_suivent_le_tempo(self):
        self.assertAlmostEqual(mixdsp.echo_seconds("1/8.", 120.0), 0.375)
        self.assertAlmostEqual(mixdsp.echo_seconds("1/4", 120.0), 0.5)
        self.assertAlmostEqual(mixdsp.echo_seconds("1/8", 100.0), 0.3)
        self.assertAlmostEqual(mixdsp.echo_seconds("1/8T", 90.0),
                               60.0 / 90.0 / 3.0)
        self.assertAlmostEqual(mixdsp.echo_seconds("1/16", 120.0), 0.125)
        # Une division inconnue, un tempo absent : la croche pointée, à 120.
        self.assertAlmostEqual(mixdsp.echo_seconds("?", 0.0), 0.375)
        self.assertEqual(list(mixdsp.ECHO_TIMES),
                         ["1/4", "1/8.", "1/8", "1/8T", "1/16"])

    def _retours(self, retard=0.1, repetition=0.5, ton=1.0):
        echo = mixdsp.Echo(retard, repetition, ton)
        sortie = echo.process(impulsion(0.5))
        pas = int(round(retard * SR))

        def energie(voie: int, rang: int) -> float:
            """L'énergie d'un retour, autour de son instant, en dB."""
            morceau = sortie[voie, rang * pas - 5:rang * pas + 200]
            return 10.0 * math.log10(max(float(np.sum(np.square(morceau))),
                                         1e-30))

        return [[energie(voie, rang) for voie in (0, 1)]
                for rang in range(1, 5)], sortie, pas

    def test_l_echo_passe_d_une_voie_a_l_autre_en_s_eteignant(self):
        retours, sortie, pas = self._retours()
        # Rien avant le premier retour.
        self.assertTrue(np.all(sortie[:, :pas] == 0.0))
        # Gauche, droite, gauche, droite : l'autre voie se tait.
        for rang, (gauche, droite) in enumerate(retours):
            fort, faible = (gauche, droite) if rang % 2 == 0 \
                else (droite, gauche)
            self.assertGreater(fort, faible + 40.0, "retour %d" % (rang + 1))
        # Chaque retour vaut le précédent fois la répétition (0,5 : −6 dB).
        forts = [max(paire) for paire in retours]
        for avant, apres in zip(forts, forts[1:]):
            self.assertAlmostEqual(apres - avant, -6.02, delta=1.0)
        # Le premier revient au niveau de l'envoi.
        self.assertAlmostEqual(forts[0], 0.0, delta=1.0)

    def test_le_ton_assombrit_chaque_retour(self):
        clairs, _sortie, _pas = self._retours(ton=1.0)
        sombres, _sortie, _pas = self._retours(ton=0.0)
        self.assertLess(max(sombres[2]), max(clairs[2]) - 6.0)

    def test_la_repetition_reste_sous_l_emballement(self):
        echo = mixdsp.Echo(0.05, 5.0, 1.0)
        sortie = echo.process(bruit(8.0, 0.1, graine=2))
        self.assertTrue(np.all(np.isfinite(sortie)))
        self.assertLess(float(np.max(np.abs(sortie))), 10.0)

    def test_regler_le_retard_deplace_les_retours(self):
        echo = mixdsp.Echo(0.1, 0.0, 1.0)
        echo.set(0.2, 0.0, 1.0)
        sortie = echo.process(impulsion(0.5))
        premier = int(np.argmax(np.any(sortie != 0.0, axis=0)))
        self.assertEqual(premier, int(round(0.2 * SR)))
        # Sans répétition, un seul retour.
        self.assertTrue(np.all(sortie[:, premier + 300:] == 0.0))

    def test_le_meme_son_par_blocs_et_en_python(self):
        entree = bruit(0.5, 0.2, graine=7)
        entier = mixdsp.Echo(0.11, 0.6, 0.3).process(entree)
        for taille in (64, 1024, 5000):
            echo = mixdsp.Echo(0.11, 0.6, 0.3)
            self.assertTrue(np.array_equal(
                par_blocs(echo.process, entree, taille), entier),
                "blocs de %d" % taille)
        court = entree[:, :6000]

        def calcul():
            echo = mixdsp.Echo(0.05, 0.6, 0.3)
            return par_blocs(echo.process, court, 3001)

        compile_, python = self.sans_numba(calcul)
        self.assertLess(float(np.max(np.abs(compile_ - python))), 1e-12)


# --------------------------------------------------------------------------- #
# La sortie : le Deluge par tranches, la colle, la largeur, le limiteur
# --------------------------------------------------------------------------- #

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
        # Plus lente que le compresseur d'une tranche : elle laisse passer
        # les attaques.
        self.assertGreater(mixdsp.GLUE_ATTACK_MS, mixdsp.COMP_ATTACK_MS)
        self.assertGreater(mixdsp.GLUE_RELEASE_MS, mixdsp.COMP_RELEASE_MS)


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


if __name__ == "__main__":
    unittest.main()
