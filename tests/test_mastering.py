# -*- coding: utf-8 -*-
"""Tests de l'assistant du master du fichier
(:mod:`delugeapp.core.mastering`, chantier 4, partie D).

L'assistant lit l'entrée de la chaîne — ce que la sortie choisie donne
avant le master du fichier — et propose chaque module : nettoyer, égaliser,
la dynamique, la chaleur, la largeur, le niveau. Ses règles se prouvent sur
des mesures écrites à la main ; l'inattendu (le silence, deux secondes, le
mono), sur des mesures du moteur.

Sans carte ni Qt.

    python -m unittest tests.test_mastering -v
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

from delugeapp import i18n                                   # noqa: E402
from delugeapp.core import loudness, mastering, mixdsp, mixer  # noqa: E402

SR = mixer.SR
BANDES = [float(f) for f in loudness.BANDS]
#: Les champs que règle l'assistant (les fréquences de l'égaliseur et les
#: coupures de la dynamique restent celles qu'on a choisies).
REGLAGES = ("clean_hpf", "mono_below", "eq_low", "eq_lowmid", "eq_highmid",
            "eq_high", "dyn_low", "dyn_mid", "dyn_high", "glue", "warmth",
            "width", "drive", "ceiling")


def spectre(pente: float = -5.0, bosse: tuple | None = None) -> tuple:
    """``(fréquences, dB)`` : une droite qui descend de ``pente`` dB par
    décade ; ``bosse`` : ``(fréquence, dB)``, un tiers d'octave relevé."""
    niveaux = [-30.0 + pente * math.log10(f / 1000.0) for f in BANDES]
    if bosse is not None:
        rang = int(np.argmin([abs(f - bosse[0]) for f in BANDES]))
        niveaux[rang] += bosse[1]
    return tuple(BANDES), tuple(niveaux)


def entree(**champs) -> mixer.InputMeasure:
    """Une entrée équilibrée, écrite à la main : rien à nettoyer, la pente
    d'un morceau équilibré, trois bandes de même plage, une largeur
    ordinaire ; ``champs`` la change."""
    base = dict(dc=0.0, infra=0.1, low_side=2.0, side=12.0, corr=0.8,
                bands=(-20.0, -26.0, -32.0), ranges=(12.0, 12.0, 12.0),
                spectrum=spectre(), integrated=-20.0, true_peak=-3.0,
                machine_peak=-3.0)
    base.update(champs)
    return mixer.InputMeasure(**base)


def morceau(niveau: float = -14.0, **champs) -> mixer.SongMeasure:
    """Un morceau entier mesuré : à sa destination (−14 LUFS), son entrée
    équilibrée — sauf ``champs``."""
    return mixer.SongMeasure(integrated=niveau, true_peak=-1.0, lra=6.0,
                             limiter=0.5, seconds=120.0, spectrum=spectre(),
                             input=entree(**champs))


def pente_apres(mesure: mixer.SongMeasure, audio: mixer.AudioMaster
                ) -> float:
    """La pente de l'entrée passée par l'égaliseur de ``audio``, calculée
    par sa réponse."""
    coefs = mixdsp.eq4(audio.eq_low, audio.eq_lowmid, audio.eq_highmid,
                       audio.eq_high, audio.eq_low_hz, audio.eq_lowmid_hz,
                       audio.eq_highmid_hz, audio.eq_high_hz,
                       audio.eq_lowmid_q, audio.eq_highmid_q)
    freqs, niveaux = mesure.input.spectrum
    return mastering.spectrum_slope(
        (freqs, np.array(niveaux) + mixdsp.response_db(coefs, freqs)))


class TestLAssistant(unittest.TestCase):
    """Chaque module : ce qui est mesuré, ce qu'il propose et pourquoi ;
    réglé ou sans objet, il est « ok »."""

    def setUp(self):
        i18n.set_language("fr")

    def test_un_morceau_equilibre_reste_au_neutre(self):
        conseils = mastering.advise(morceau(), mixer.Master())
        self.assertEqual(list(conseils), list(mixer.MODULES))
        for module, conseil in conseils.items():
            self.assertIsInstance(conseil, mastering.ModuleAdvice)
            self.assertEqual(conseil.module, module)
            self.assertEqual(conseil.state, "ok", module)
            self.assertEqual(conseil.proposal, {}, module)
            self.assertTrue(conseil.measured and conseil.why, module)
        # Proposé « léger », rien ne bouge ; « équilibré », seule la colle
        # de la force s'y ajoute — un goût, pas une correction.
        self.assertEqual(mastering.propose(morceau(), mixer.Master(),
                                           "leger"), mixer.AudioMaster())
        equilibre = mastering.propose(morceau(), mixer.Master())
        neutre = mixer.AudioMaster()
        for champ in REGLAGES:
            if champ != "glue":
                self.assertEqual(getattr(equilibre, champ),
                                 getattr(neutre, champ), champ)
        self.assertEqual(equilibre.glue, 0.2)
        # Une proposition repart de zéro : ce qu'on avait réglé ne reste
        # pas, sauf les fréquences.
        regle = mixer.Master()
        regle.audio = mixer.AudioMaster(clean_hpf=30.0, eq_high=2.0,
                                        dyn_low=0.5, width=1.3, warmth=0.4,
                                        ceiling=-0.3)
        self.assertEqual(mastering.propose(morceau(), regle, "leger"),
                         mixer.AudioMaster())

    def test_un_grave_stereo_se_met_en_mono(self):
        stereo = morceau(low_side=25.0)
        conseil = mastering.advise(stereo, mixer.Master())["clean"]
        self.assertEqual(conseil.state, "voir")
        self.assertEqual(conseil.proposal, {"mono_below": 120.0})
        self.assertIn("25", conseil.measured)
        # Sous le seuil (10 %), rien.
        self.assertEqual(mastering.advise(morceau(low_side=9.0),
                                          mixer.Master())["clean"].state,
                         "ok")
        # Déjà réglé : coché, la proposition est ce qui est réglé.
        regle = mixer.Master()
        regle.audio.mono_below = 120.0
        conseil = mastering.advise(stereo, regle)["clean"]
        self.assertEqual(conseil.state, "ok")
        self.assertEqual(conseil.proposal, {"mono_below": 120.0})
        # Une correction, pas un goût : la même à toutes les forces.
        for force in mastering.STRENGTHS:
            self.assertEqual(mastering.propose(stereo, mixer.Master(), force)
                             .mono_below, 120.0, force)

    def test_le_continu_appelle_le_passe_haut(self):
        for continu, infra, voir in ((0.8, 0.3, True), (0.5, 0.4, False),
                                     (13.0, 1.2, True)):
            conseil = mastering.advise(morceau(dc=continu, infra=infra),
                                       mixer.Master())["clean"]
            self.assertEqual(conseil.state, "voir" if voir else "ok",
                             (continu, infra))
            if voir:
                self.assertEqual(conseil.proposal, {"clean_hpf": 25.0})
        # Les deux à la fois.
        conseil = mastering.advise(morceau(dc=2.0, low_side=30.0),
                                   mixer.Master())["clean"]
        self.assertEqual(conseil.proposal, {"clean_hpf": 25.0,
                                            "mono_below": 120.0})

    def test_une_couleur_sombre_s_eclaircit_dans_la_tolerance(self):
        for pente in (-10.0, 0.0):
            mesure = morceau(spectrum=spectre(pente))
            conseil = mastering.advise(mesure, mixer.Master())["eq"]
            self.assertEqual(conseil.state, "voir", pente)
            bas, haut = conseil.proposal["eq_low"], conseil.proposal["eq_high"]
            # Sombre : le grave baisse, l'aigu monte ; brillant, l'inverse.
            self.assertGreater(haut if pente < -5 else bas, 0.0)
            self.assertLess(bas if pente < -5 else haut, 0.0)
            propose = mastering.propose(mesure, mixer.Master())
            self.assertLessEqual(abs(pente_apres(mesure, propose)
                                     - mastering.SLOPE_TARGET),
                                 mastering.SLOPE_SLACK, pente)
            # Réglé ainsi, l'égaliseur est coché.
            regle = mixer.Master()
            regle.audio = propose
            self.assertEqual(mastering.advise(mesure, regle)["eq"].state,
                             "ok", pente)
        # « Léger » fait la moitié du chemin, exactement (au dixième de
        # décibel des plateaux près).
        sombre = morceau(spectrum=spectre(-10.0))
        self.assertAlmostEqual(pente_apres(sombre, mastering.propose(
            sombre, mixer.Master(), "leger")), -7.5, delta=0.1)
        # À côté d'une référence sombre, le même morceau sombre va bien.
        reference = mixer.SongMeasure(spectrum=spectre(-9.0))
        self.assertEqual(mastering.advise(morceau(spectrum=spectre(-10.0)),
                                          mixer.Master(), reference)["eq"]
                         .state, "ok")
        # Très sombre : bornée à ±4 dB, ±6 « appuyé ».
        noir = morceau(spectrum=spectre(-25.0))
        for force, borne in (("equilibre", 4.0), ("appuye", 6.0)):
            propose = mastering.propose(noir, mixer.Master(), force)
            self.assertEqual((propose.eq_low, propose.eq_high),
                             (-borne, borne), force)

    def test_une_bosse_du_bas_medium(self):
        epais = morceau(spectrum=spectre(bosse=(315.0, 6.0)))
        conseil = mastering.advise(epais, mixer.Master())["eq"]
        self.assertEqual(conseil.state, "voir")
        self.assertAlmostEqual(conseil.proposal["eq_lowmid_hz"], 315.0,
                               delta=1.0)
        # La moitié de ce qui dépasse la droite.
        self.assertAlmostEqual(conseil.proposal["eq_lowmid"], -2.9,
                               delta=0.3)
        # La proposition gardée, l'égaliseur est réglé — même quand la
        # moitié qui reste passe encore trois décibels (trouvé au banc : une
        # bosse de 9 dB n'était jamais réglée).
        for haute in (6.0, 9.0):
            mesure = morceau(spectrum=spectre(bosse=(315.0, haute)))
            regle = mixer.Master()
            regle.audio = mastering.propose(mesure, regle)
            self.assertEqual(mastering.advise(mesure, regle)["eq"].state,
                             "ok", haute)
        # Trois décibels ou moins : rien.
        self.assertEqual(mastering.advise(
            morceau(spectrum=spectre(bosse=(315.0, 2.5))),
            mixer.Master())["eq"].state, "ok")
        # Une bosse hors du bas-médium n'est pas la sienne.
        self.assertNotIn("eq_lowmid", mastering.advise(
            morceau(spectrum=spectre(bosse=(2000.0, 6.0))),
            mixer.Master())["eq"].proposal)

    def test_une_bande_trop_vivante_se_tient(self):
        vivant = morceau(ranges=(12.0, 22.0, 12.0))
        conseil = mastering.advise(vivant, mixer.Master())["dyn"]
        self.assertEqual(conseil.state, "voir")
        self.assertEqual(set(conseil.proposal), {"dyn_mid"})
        self.assertGreater(conseil.proposal["dyn_mid"], 0.0)
        self.assertIn("22", conseil.measured)
        # Six décibels de plus que les autres, ou moins : rien — et « les
        # autres », c'est la plus vivante des deux.
        for plages in ((12.0, 18.0, 12.0), (8.0, 22.0, 18.0)):
            self.assertEqual(mastering.advise(morceau(ranges=plages),
                                              mixer.Master())["dyn"].state,
                             "ok", plages)
        # Son bouton ouvert : coché.
        regle = mixer.Master()
        regle.audio.dyn_mid = conseil.proposal["dyn_mid"]
        self.assertEqual(mastering.advise(vivant, regle)["dyn"].state, "ok")

    def test_la_largeur(self):
        etroit = mastering.advise(morceau(side=2.0), mixer.Master())["width"]
        self.assertEqual((etroit.state, etroit.proposal),
                         ("voir", {"width": 1.15}))
        large = mastering.advise(morceau(corr=0.1), mixer.Master())["width"]
        self.assertEqual((large.state, large.proposal),
                         ("voir", {"width": 0.9}))
        # Un morceau mono n'a pas de largeur à ouvrir.
        self.assertEqual(mastering.advise(morceau(side=0.1, corr=1.0),
                                          mixer.Master())["width"].state,
                         "ok")

    def test_le_niveau_vise_la_destination(self):
        bas = morceau(niveau=-20.0)
        conseil = mastering.advise(bas, mixer.Master())["level"]
        self.assertEqual((conseil.state, conseil.proposal),
                         ("voir", {"drive": 6.0, "ceiling": -1.0}))
        # Le niveau calculé par le moteur, s'il est donné, passe avant
        # l'estimation.
        self.assertEqual(mastering.advise(bas, mixer.Master(), drive=7.3)
                         ["level"].proposal["drive"], 7.3)
        # Borné.
        self.assertEqual(mastering.advise(morceau(niveau=-60.0),
                                          mixer.Master())["level"]
                         .proposal["drive"], mixer.DRIVE_MAX)
        # Sous sa cible, mais le limiteur retient déjà un décibel et demi :
        # le pousser davantage l'écraserait — c'est aux crêtes de parler.
        occupe = morceau(niveau=-17.0)
        occupe.limiter = 1.5
        self.assertEqual(mastering.advise(occupe, mixer.Master())["level"]
                         .state, "ok")
        occupe.limiter = 1.4
        self.assertEqual(mastering.advise(occupe, mixer.Master())["level"]
                         .state, "voir")
        # Trop fort, il se baisse toujours.
        fort = morceau(niveau=-11.0)
        fort.limiter = 3.0
        self.assertEqual(mastering.advise(fort, mixer.Master())["level"]
                         .state, "voir")
        # À moins d'un LU de sa cible, le niveau poussé ne bouge pas.
        self.assertEqual(mastering.propose(morceau(niveau=-13.5),
                                           mixer.Master()).drive, 0.0)
        # « Libre » ne vise rien.
        libre = mixer.Master(target="libre")
        self.assertEqual(mastering.advise(bas, libre)["level"].state, "ok")
        self.assertEqual(mastering.propose(bas, libre).drive, 0.0)

    def test_la_chaleur_est_un_gout(self):
        conseil = mastering.advise(morceau(), mixer.Master())["warmth"]
        self.assertEqual((conseil.state, conseil.proposal), ("ok", {}))
        self.assertEqual([mastering.propose(morceau(), mixer.Master(), force)
                          .warmth for force in mastering.STRENGTHS],
                         [0.0, 0.0, 0.25])

    def test_les_forces_s_ordonnent(self):
        mesure = morceau(spectrum=spectre(-10.0), low_side=25.0, dc=2.0,
                         ranges=(12.0, 22.0, 12.0), side=2.0)
        leger, equilibre, appuye = (
            mastering.propose(mesure, mixer.Master(), force)
            for force in mastering.STRENGTHS)
        self.assertLess(leger.eq_high, equilibre.eq_high)
        self.assertLessEqual(equilibre.eq_high, appuye.eq_high)
        self.assertLess(leger.dyn_mid, equilibre.dyn_mid)
        self.assertLess(equilibre.dyn_mid, appuye.dyn_mid)
        self.assertEqual((leger.glue, equilibre.glue, appuye.glue),
                         (0.0, 0.2, 0.4))
        self.assertLess(leger.width, equilibre.width)
        self.assertLess(equilibre.width, appuye.width)
        # Nettoyer corrige : pareil à toutes les forces.
        self.assertEqual({(p.clean_hpf, p.mono_below)
                          for p in (leger, equilibre, appuye)},
                         {(25.0, 120.0)})
        with self.assertRaises(ValueError):
            mastering.propose(mesure, mixer.Master(), "fort")

    def test_les_frequences_choisies_restent(self):
        """Les fréquences de l'égaliseur et les coupures de la dynamique
        réglées au niveau avancé restent : l'assistant règle les gains."""
        master = mixer.Master()
        master.audio.eq_high_hz = 8000.0
        master.audio.dyn_x2 = 4000.0
        propose = mastering.propose(morceau(spectrum=spectre(-10.0)), master)
        self.assertEqual((propose.eq_high_hz, propose.dyn_x2),
                         (8000.0, 4000.0))
        self.assertGreater(propose.eq_high, 0.0)

    def test_les_plateaux_se_cherchent_sans_le_haut_medium_d_avant(self):
        """La proposition remet le haut-médium à zéro : les plateaux se
        cherchent donc sans lui — avec, un haut-médium monté de 6 dB
        éclaircissait le calcul, et le morceau proposé restait plus sombre
        que visé (relecture finale)."""
        sombre = morceau(spectrum=spectre(-8.5))
        nu = mastering.propose(sombre, mixer.Master())
        master = mixer.Master()
        master.audio.eq_highmid = 6.0
        propose = mastering.propose(sombre, master)
        self.assertEqual(propose.eq_highmid, 0.0)
        self.assertEqual((propose.eq_low, propose.eq_high),
                         (nu.eq_low, nu.eq_high))
        self.assertAlmostEqual(pente_apres(sombre, propose),
                               pente_apres(sombre, nu), delta=0.05)

    def test_l_inattendu(self):
        """Rien à mesurer, ou du son qui surprend : rien ne plante, tout
        attend ou reste dans ses bornes."""
        master = mixer.Master()
        master.audio.drive = 3.0
        muet = mixer.SongMeasure(input=mixer.InputMeasure())
        # Une sortie qui sonne sur une entrée sans niveau : rien à lire.
        vide = mixer.SongMeasure(integrated=-14.0, input=mixer.InputMeasure())
        for rien in (None, mixer.SongMeasure(), muet, vide):
            conseils = mastering.advise(rien, master)
            self.assertEqual({c.state for c in conseils.values()},
                             {"attente"})
            self.assertEqual(mastering.propose(rien, master), master.audio)
        # Du vrai son, mesuré par le moteur : le silence, deux secondes de
        # mono, deux secondes de bruit ; sans référence, ou une référence
        # muette.
        t = np.arange(2 * SR) / SR
        sinus = (0.3 * np.sin(2 * math.pi * 220.0 * t)).astype(np.float32)
        bruit = (np.random.default_rng(3).standard_normal((2 * SR, 2))
                 * 0.1).astype(np.float32)
        for nom, pistes in (("silence", {1: np.zeros((2 * SR, 2),
                                                     np.float32)}),
                            ("mono", {1: np.stack([sinus, sinus], axis=1)}),
                            ("bruit", {1: bruit})):
            mesure = mixer.measure_song(pistes, mixer.Mix(), 120.0)
            for reference in (None, mixer.SongMeasure()):
                for force in mastering.STRENGTHS:
                    propose = mastering.propose(mesure, mixer.Master(), force,
                                                reference)
                    for champ in ("eq_low", "eq_lowmid", "eq_highmid",
                                  "eq_high"):
                        self.assertLessEqual(abs(getattr(propose, champ)),
                                             6.0, (nom, force, champ))
                    self.assertTrue(0.5 <= propose.width <= 1.5, nom)
                    self.assertTrue(mixer.DRIVE_MIN <= propose.drive
                                    <= mixer.DRIVE_MAX, nom)
                    for champ in ("dyn_low", "dyn_mid", "dyn_high", "glue",
                                  "warmth"):
                        self.assertTrue(0.0 <= getattr(propose, champ)
                                        <= 1.0, (nom, champ))
            if nom == "mono":
                self.assertEqual(mastering.advise(mesure, mixer.Master())
                                 ["width"].state, "ok")
            if nom == "silence":
                self.assertEqual({c.state for c in mastering.advise(
                    mesure, mixer.Master()).values()}, {"attente"})

    def test_en_anglais(self):
        i18n.set_language("en")
        try:
            conseil = mastering.advise(morceau(low_side=25.0),
                                       mixer.Master())["clean"]
            self.assertNotIn("grave", conseil.why)
            self.assertIn("bass", conseil.why)
        finally:
            i18n.set_language("fr")


if __name__ == "__main__":
    unittest.main()
