# -*- coding: utf-8 -*-
"""Tests du moteur de mixage (:mod:`delugeapp.core.mixer`).

Le moteur mélange des pistes déjà calculées : chaque tranche, les deux
retours, la sortie. Il se prouve par ce qu'il rend — au neutre, la somme des
pistes ; un niveau baissé de six décibels, six décibels de moins —, et par
une égalité : joué par tranches, quelle que soit leur taille, ou calculé
d'un seul tenant, le son est le même à l'échantillon près.

Sans carte ni Qt.

    python -m unittest tests.test_mixer -v
"""

from __future__ import annotations

import copy
import math
import pickle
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

from delugeapp.core import atelier, dsp, mixdsp, mixer       # noqa: E402

SR = mixer.SR


def sinus(frequence: float, secondes: float = 1.0, amplitude: float = 0.1,
          gauche: float = 1.0, droite: float = 1.0) -> np.ndarray:
    """Une piste : un sinus ``(n, 2)`` en flottants de 32 bits."""
    t = np.arange(int(secondes * SR)) / SR
    voie = amplitude * np.sin(2 * math.pi * frequence * t)
    return np.stack([voie * gauche, voie * droite], axis=1).astype(np.float32)


def bruit(secondes: float = 1.0, amplitude: float = 0.05, graine: int = 1
          ) -> np.ndarray:
    return (np.random.default_rng(graine).standard_normal(
        (int(secondes * SR), 2)) * amplitude).astype(np.float32)


def pistes() -> dict:
    """Trois pistes d'une seconde : une basse, un médium, un bruit."""
    return {1: sinus(80.0), 2: sinus(1000.0, amplitude=0.08),
            3: bruit(amplitude=0.03, graine=3)}


def somme(morceau: dict) -> np.ndarray:
    total = np.zeros((max(a.shape[0] for a in morceau.values()), 2))
    for audio in morceau.values():
        total[:audio.shape[0]] += audio
    return total


def net() -> mixer.Mix:
    """Un mixage au neutre dont la sortie du Deluge est éteinte : rien ne
    colore le son, il ne reste que la somme."""
    mix = mixer.Mix()
    mix.master.machine = False
    return mix


def niveau_db(signal) -> float:
    return 10.0 * math.log10(max(float(np.mean(np.square(
        np.asarray(signal, dtype=np.float64)))), 1e-30))


def tout_lire(moteur, taille: int, limite: int = 2000) -> np.ndarray:
    """Le son du moteur, tiré par ``read`` de ``taille`` trames jusqu'à ce
    qu'il n'y en ait plus."""
    blocs = []
    for _ in range(limite):
        bloc = moteur.read(taille)
        if bloc is None:
            break
        blocs.append(bloc)
    return np.concatenate(blocs) if blocs else np.zeros((0, 2), np.float32)


class TestLeMixageDuProjet(unittest.TestCase):
    """Les réglages de la console vivent dans le projet, et son brouillon."""

    def test_un_projet_neuf_a_une_console_au_neutre(self):
        projet = atelier.Project()
        self.assertIsInstance(projet.mix, mixer.Mix)
        self.assertTrue(projet.mix.neutral())
        tranche = projet.mix.strip(7)
        self.assertEqual(tranche, mixer.Strip())
        self.assertIs(projet.mix.strip(7), tranche)
        self.assertTrue(projet.mix.neutral())
        tranche.gain = -3.0
        self.assertFalse(projet.mix.neutral())
        tranche.gain = 0.0
        projet.mix.master.tone = 0.5
        self.assertFalse(projet.mix.neutral())
        projet.mix.master.tone = 0.0
        projet.mix.space.reverb_size = 0.9
        self.assertFalse(projet.mix.neutral())

    def test_les_valeurs_au_neutre(self):
        tranche, sortie, espace = mixer.Strip(), mixer.Master(), mixer.Space()
        self.assertEqual((tranche.gain, tranche.pan, tranche.low_cut,
                          tranche.low, tranche.mid, tranche.high),
                         (0.0, 0.0, 0.0, 0.0, 0.0, 0.0))
        self.assertEqual((tranche.comp, tranche.duck, tranche.reverb,
                          tranche.echo, tranche.mid_freq),
                         (0.0, 0.0, 0.0, 0.0, 1000.0))
        self.assertEqual((sortie.gain, sortie.machine, sortie.tone,
                          sortie.glue, sortie.width, sortie.drive,
                          sortie.ceiling, sortie.target, sortie.reference),
                         (0.0, True, 0.0, 0.0, 1.0, 0.0, -1.0, "streaming",
                          ""))
        self.assertEqual((espace.reverb_size, espace.reverb_tone,
                          espace.echo_time, espace.echo_feedback,
                          espace.reverb_level, espace.echo_level),
                         (0.5, 0.5, "1/8.", 0.35, 0.0, 0.0))
        self.assertEqual(mixer.TARGETS, {"streaming": -14.0, "club": -9.0,
                                         "dynamique": -18.0, "libre": None})

    def test_un_morceau_compose_part_avec_de_la_marge(self):
        """Les morceaux que l'application compose sortent dix décibels
        au-dessus de la pleine échelle — leurs notes sont à 80 ou 90 %, la
        machine pose les siennes à 50 % (mesuré sur 44 compositions : de 6
        à 13 dB à retenir). Leur console part avec douze décibels de marge,
        tout le reste au neutre."""
        self.assertEqual(atelier.START_MARGIN_DB, -12.0)
        depart = atelier.starting_mix()
        self.assertEqual(depart.master.gain, -12.0)
        self.assertIsNot(atelier.starting_mix(), depart)
        projet = atelier.new_project(atelier.Style(genre="house", seed=2))
        self.assertEqual(projet.mix, depart)
        projet.mix.master.gain = 0.0
        self.assertTrue(projet.mix.neutral())

    def test_un_brouillon_d_avant_se_rouvre_avec_sa_console(self):
        """Un brouillon rangé avant ce chantier ne porte pas de mixage :
        ``load_draft`` lui en donne un — celui d'un morceau composé ici ou,
        s'il vient de la carte, la console au neutre : il sonne comme la
        machine le joue."""
        projet = atelier.new_project(atelier.Style(genre="house", seed=2))
        del projet.__dict__["mix"]
        self.assertNotIn(b"mixer", pickle.dumps(projet))
        relu, _meta = atelier.load_draft(atelier.dump_draft(projet))
        self.assertIsInstance(relu.mix, mixer.Mix)
        self.assertEqual(relu.mix, atelier.starting_mix())
        # Une piste venue d'un morceau de la carte : au neutre.
        projet = atelier.new_project(atelier.Style(genre="house", seed=2))
        projet.tracks[-1].existing = {"kind": "sound", "name": "X"}
        del projet.__dict__["mix"]
        relu, _meta = atelier.load_draft(atelier.dump_draft(projet))
        self.assertTrue(relu.mix.neutral())
        # Un projet sans piste n'a rien à retenir.
        projet = atelier.Project()
        del projet.__dict__["mix"]
        relu, _meta = atelier.load_draft(atelier.dump_draft(projet))
        self.assertTrue(relu.mix.neutral())
        # Un brouillon qui porte son mixage le garde tel quel — remis au
        # neutre à la main, il y reste.
        projet = atelier.new_project(atelier.Style(genre="house", seed=2))
        projet.mix.master.gain = 0.0
        relu, _meta = atelier.load_draft(atelier.dump_draft(projet))
        self.assertTrue(relu.mix.neutral())

    def test_le_mixage_suit_le_brouillon_et_la_copie(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2))
        uid = projet.tracks[0].uid
        projet.mix.strip(uid).gain = -4.5
        projet.mix.strip(uid).reverb = 0.3
        projet.mix.master.target = "club"
        relu, _meta = atelier.load_draft(atelier.dump_draft(projet))
        self.assertEqual(relu.mix, projet.mix)
        copie = copy.deepcopy(projet)
        copie.mix.strip(uid).gain = 0.0
        self.assertEqual(projet.mix.strip(uid).gain, -4.5)

    def test_une_piste_retiree_emporte_sa_tranche(self):
        mix = mixer.Mix()
        mix.strip(1).gain = -2.0
        mix.strip(2).pan = 0.4
        mix.forget({2, 3})
        self.assertEqual(list(mix.strips), [2])
        self.assertEqual(mix.strip(1), mixer.Strip())

    def test_retirer_une_piste_du_projet_oublie_sa_tranche(self):
        """Une tranche orpheline pèserait dans le brouillon, tiendrait la
        console pour « réglée », et se reporterait à l'écriture."""
        projet = atelier.new_project(atelier.Style(genre="house", seed=2))
        projet.mix.master.gain = 0.0
        partie, gardee = projet.tracks[-1], projet.tracks[0]
        projet.mix.strip(partie.uid).gain = -6.0
        projet.mix.strip(gardee.uid).pan = 0.3
        atelier.remove_track(projet, partie.uid)
        self.assertEqual(list(projet.mix.strips), [gardee.uid])
        projet.mix.strip(gardee.uid).pan = 0.0
        self.assertTrue(projet.mix.neutral())


class TestLeMoteur(unittest.TestCase):
    """Des pistes, une console, un son."""

    def _rendu(self, morceau, mix, **reglages):
        return mixer.bounce(morceau, mix, **reglages)

    def test_au_neutre_le_son_est_la_somme_des_pistes(self):
        morceau = pistes()
        rendu = self._rendu(morceau, net())
        attendu = somme(morceau)
        self.assertEqual(rendu.dtype, np.float32)
        self.assertGreaterEqual(rendu.shape[0], attendu.shape[0])
        self.assertLess(float(np.max(np.abs(
            rendu[:attendu.shape[0]] - attendu))), 1e-6)
        # Après la fin des pistes : rien.
        self.assertLess(float(np.max(np.abs(rendu[attendu.shape[0]:]),
                                     initial=0.0)), 1e-6)
        # Des pistes qui finissent pile au bout d'une tranche de calcul : le
        # limiteur en tient encore la fin (5 ms), une tranche de plus la
        # rend.
        juste = {1: sinus(500.0)[:4 * mixer.Engine.BLOCK]}
        rendu = self._rendu(juste, net())
        self.assertGreaterEqual(rendu.shape[0], 4 * mixer.Engine.BLOCK)
        self.assertLess(float(np.max(np.abs(
            rendu[:4 * mixer.Engine.BLOCK] - juste[1]))), 1e-6)

    def test_on_peut_regarder_passer_chaque_tranche(self):
        """Le guide mesure chaque piste **après sa tranche** : le moteur
        laisse voir ce qu'il mélange, tranche de calcul après tranche de
        calcul — la piste réglée, le mélange à sa marge, puis la sortie du
        Deluge. C'est le son même qu'il rend, pas un second calcul."""
        morceau = pistes()
        mix = mixer.Mix()
        mix.strips[1] = mixer.Strip(gain=-6.0)
        mix.strips[2] = mixer.Strip(pan=1.0, reverb=0.5)
        mix.master.gain = -3.0
        moteur = mixer.Engine()
        self.assertIsNone(moteur.taps)
        moteur.load(morceau, SR, False, 120.0)
        moteur.set_mix(mix, audible={1, 2})
        moteur.taps = {}
        tout_lire(moteur, 4096)
        vues = {cle: np.concatenate(blocs, axis=1)
                for cle, blocs in moteur.taps.items()}
        # La piste 3, coupée, n'est pas mélangée : on ne la voit pas.
        self.assertEqual(set(vues), {1, 2, "sum", "machine"})
        n = SR
        # Six décibels de moins ; puis toute à droite, à puissance constante.
        self.assertLess(float(np.max(np.abs(
            vues[1][:, :n].T - morceau[1] * 10.0 ** (-6.0 / 20.0)))), 1e-6)
        self.assertLess(float(np.max(np.abs(vues[2][0, :n]))), 1e-9)
        self.assertLess(float(np.max(np.abs(
            vues[2][1, :n] - morceau[2][:, 1] * math.sqrt(2.0)))), 1e-6)
        # Le mélange : les pistes et leurs retours, à la marge de la sortie
        # — plus que la somme des deux pistes, la réverbération y est.
        seches = (vues[1][:, :n] + vues[2][:, :n]) * 10.0 ** (-3.0 / 20.0)
        self.assertEqual(vues["sum"].shape, vues[1].shape)
        self.assertGreater(float(np.max(np.abs(vues["sum"][:, :n] - seches))),
                           1e-3)
        mix.strips[2].reverb = 0.0
        sec = mixer.Engine()
        sec.load(morceau, SR, False, 120.0)
        sec.set_mix(mix, audible={1, 2})
        sec.taps = {}
        tout_lire(sec, 4096)
        somme_vue = np.concatenate(sec.taps["sum"], axis=1)
        self.assertLess(float(np.max(np.abs(somme_vue[:, :n] - seches))),
                        1e-6)
        # La sortie du Deluge : celle de ce mélange, tranche après tranche.
        machine = np.concatenate(sec.taps["machine"], axis=1)
        attendu = dsp.output_stage(somme_vue / dsp.OUTPUT_GAIN)
        self.assertLess(float(np.max(np.abs(machine[:, :n] - attendu[:, :n]))),
                        1e-6)
        # Éteinte, elle ne se voit pas ; et regarder ne change pas le son.
        mix.master.machine = False
        net_ = mixer.Engine()
        net_.load(morceau, SR, False, 120.0)
        net_.set_mix(mix, audible={1, 2})
        net_.taps = {}
        regarde = tout_lire(net_, 4096)
        self.assertEqual(set(net_.taps), {1, 2, "sum"})
        temoin = mixer.Engine()
        temoin.load(morceau, SR, False, 120.0)
        temoin.set_mix(mix, audible={1, 2})
        self.assertTrue(np.array_equal(regarde, tout_lire(temoin, 4096)))

    def test_la_piste_d_avant_sa_pompe_se_laisse_voir(self):
        """La pompe est un mouvement posé sur la piste : le guide juge le
        niveau de ses notes sans elle. Le moteur laisse donc voir aussi la
        piste telle qu'elle sortirait de sa tranche sans pomper."""
        t = np.arange(SR) / SR
        coup = (0.6 * np.sin(2 * math.pi * 55.0 * t)
                * (np.modf(t * 2.0)[0] < 0.2)).astype(np.float32)
        morceau = {1: np.stack([coup, coup], axis=1),
                   2: sinus(200.0, 1.0, 0.2), 3: sinus(800.0, 1.0, 0.1)}
        mix = net()
        mix.strips[2] = mixer.Strip(gain=-3.0, pan=0.4, duck=1.0)

        def vues(reglages, source=1):
            moteur = mixer.Engine()
            moteur.load(morceau, SR, False, 120.0)
            moteur.set_mix(reglages, source=source)
            moteur.taps = {}
            tout_lire(moteur, 4096)
            return {cle: np.concatenate(blocs, axis=1)[:, :SR]
                    for cle, blocs in moteur.taps.items()}

        avec = vues(mix)
        # Seule la piste qui pompe a une vue d'avant.
        self.assertEqual(set(avec), {1, 2, 3, "sum", (2, "unducked")})
        # Sous les coups elle est bien plus basse que sans la pompe…
        self.assertLess(niveau_db(avec[2][:, :SR // 10]),
                        niveau_db(avec[(2, "unducked")][:, :SR // 10]) - 6.0)
        # … et la vue d'avant est la piste même, son niveau et sa place
        # compris, telle qu'elle sort sans pompe.
        mix.strips[2].duck = 0.0
        sans = vues(mix)
        self.assertEqual(set(sans), {1, 2, 3, "sum"})
        self.assertLess(float(np.max(np.abs(
            avec[(2, "unducked")] - sans[2]))), 1e-9)
        # Sans piste pour la commander, rien ne pompe : pas de vue d'avant.
        mix.strips[2].duck = 1.0
        self.assertEqual(set(vues(mix, source=None)), {1, 2, 3, "sum"})

    def test_par_tranches_ou_d_un_seul_tenant_le_meme_son(self):
        morceau = pistes()
        mix = mixer.Mix()                     # la sortie du Deluge allumée
        mix.strip(1).gain = -3.0
        mix.strip(1).low_cut = 60.0
        mix.strip(2).pan = 0.5
        mix.strip(2).comp = 0.6
        mix.strip(2).reverb = 0.4
        mix.strip(3).echo = 0.5
        mix.strip(3).high = 4.0
        mix.master.glue = 0.5
        mix.master.tone = 0.3
        mix.master.width = 1.3
        mix.master.drive = 3.0
        entier = self._rendu(morceau, mix, bpm=120.0)
        self.assertGreater(entier.shape[0], SR)          # la queue des retours
        for taille in (64, 2048, 5000):
            moteur = mixer.Engine()
            moteur.load(morceau, SR, False, 120.0)
            moteur.set_mix(mix)
            lu = tout_lire(moteur, taille)
            retard = mixdsp.Limiter.LOOKAHEAD
            commun = min(lu.shape[0] - retard, entier.shape[0])
            self.assertGreater(commun, SR)
            self.assertTrue(np.array_equal(lu[retard:retard + commun],
                                           entier[:commun]),
                            "lu par %d" % taille)

    def test_le_niveau_d_une_tranche(self):
        morceau = {1: sinus(1000.0)}
        mix = net()
        mix.strip(1).gain = -6.0
        rendu = self._rendu(morceau, mix)[:SR]
        self.assertAlmostEqual(niveau_db(rendu) - niveau_db(morceau[1]), -6.0,
                               delta=0.05)
        mix.strip(1).gain = 6.0
        rendu = self._rendu(morceau, mix)[:SR]
        self.assertAlmostEqual(niveau_db(rendu) - niveau_db(morceau[1]), 6.0,
                               delta=0.05)
        # Tout en bas de sa course, le curseur fait taire.
        mix.strip(1).gain = -60.0
        self.assertEqual(float(np.max(np.abs(self._rendu(morceau, mix)))),
                         0.0)
        # Tout en haut : douze décibels, pas un de plus.
        mix.strip(1).gain = 40.0
        petit = {1: sinus(1000.0, amplitude=0.01)}
        rendu = self._rendu(petit, mix)[:SR]
        self.assertAlmostEqual(niveau_db(rendu) - niveau_db(petit[1]), 12.0,
                               delta=0.05)

    def test_gauche_et_droite(self):
        morceau = {1: sinus(1000.0)}
        mix = net()
        mix.strip(1).pan = 1.0
        rendu = self._rendu(morceau, mix)[:SR]
        self.assertLess(float(np.max(np.abs(rendu[:, 0]))), 1e-6)
        # À fond d'un côté, la voie qui reste monte de 3 dB : la piste
        # garde sa force quand elle se déplace.
        self.assertAlmostEqual(
            niveau_db(rendu[:, 1]) - niveau_db(morceau[1][:, 1]), 3.01,
            delta=0.05)
        mix.strip(1).pan = -1.0
        rendu = self._rendu(morceau, mix)[:SR]
        self.assertLess(float(np.max(np.abs(rendu[:, 1]))), 1e-6)
        mix.strip(1).pan = 0.5
        rendu = self._rendu(morceau, mix)[:SR]
        self.assertGreater(niveau_db(rendu[:, 1]), niveau_db(rendu[:, 0]) + 3)

    def test_un_reglage_qui_change_ne_fait_pas_de_clic(self):
        """Niveau, panoramique, égaliseur : d'une tranche de calcul à la
        suivante le changement glisse, il ne saute pas."""
        morceau = {1: sinus(200.0, 2.0, 0.2)}
        moteur = mixer.Engine()
        moteur.load(morceau, 2 * SR, False, 120.0)
        mix = net()
        moteur.set_mix(mix)
        debut = moteur.read(4 * mixer.Engine.BLOCK)
        mix.strip(1).gain = -12.0
        mix.strip(1).pan = 0.6
        mix.strip(1).low = 9.0
        moteur.set_mix(mix)
        suite = moteur.read(4 * mixer.Engine.BLOCK)
        son = np.concatenate([debut, suite])[:, 0].astype(np.float64)
        # Le plus grand saut d'un échantillon au suivant reste celui du
        # sinus lui-même (0,2 · 2π · 200 / 44 100), à peu de chose près.
        pas = 0.2 * 2 * math.pi * 200.0 / SR
        self.assertLess(float(np.max(np.abs(np.diff(son)))), 1.6 * pas)
        # Et le réglage est bien arrivé.
        fin = suite[-mixer.Engine.BLOCK:]
        self.assertLess(niveau_db(fin[:, 0]), niveau_db(debut[:, 0]) - 3.0)

    def test_le_son_commence_avec_ses_reglages(self):
        """Un moteur qui démarre n'a pas de réglage « d'avant » d'où
        glisser : dès sa première tranche de calcul, l'égaliseur, le ton et
        les envois sont ceux de la console. Le début d'un morceau exporté,
        d'une mesure, est mixé comme la suite — le premier coup a son écho,
        le grave coupé l'est dès la première note."""
        def debut_et_suite(rendu):
            """Le niveau de 5 à 25 ms, puis une demi-seconde plus loin."""
            return (niveau_db(rendu[SR // 200:SR // 40]),
                    niveau_db(rendu[SR // 2 + SR // 200:SR // 2 + SR // 40]))

        # L'égaliseur d'une tranche : un passe-haut à 400 Hz retire douze
        # décibels à 200 Hz, tout de suite.
        morceau = {1: sinus(200.0, 1.0, 0.3)}
        mix = net()
        mix.strip(1).low_cut = 400.0
        debut, suite = debut_et_suite(mixer.bounce(morceau, mix))
        self.assertAlmostEqual(suite, niveau_db(morceau[1]) - 12.3, delta=0.5)
        self.assertAlmostEqual(debut, suite, delta=0.5)
        # Le ton de la sortie : brillant, trois décibels de plus à 16 kHz.
        morceau = {1: sinus(16000.0, 1.0, 0.1)}
        mix = net()
        mix.master.tone = 1.0
        debut, suite = debut_et_suite(mixer.bounce(morceau, mix))
        self.assertAlmostEqual(suite, niveau_db(morceau[1]) + 3.0, delta=0.5)
        self.assertAlmostEqual(debut, suite, delta=0.3)
        # Les envois : un coup tout au début du morceau a le même écho — la
        # même réverbération — qu'un coup au milieu.
        coup = sinus(1000.0, 0.01, 0.3)
        silence = np.zeros((SR, 2), dtype=np.float32)
        for retour in ("echo", "reverb"):
            crete = []
            for depart in (0, SR // 2):
                piste = silence.copy()
                piste[depart:depart + coup.shape[0]] = coup
                mix = net()
                setattr(mix.strip(1), retour, 1.0)
                mix.space.echo_feedback = 0.0
                rendu = mixer.bounce({1: piste}, mix, frames=SR)
                # Après le coup lui-même : il ne reste que le retour.
                apres = depart + coup.shape[0] + SR // 100
                crete.append(float(np.max(np.abs(rendu[apres:apres + SR // 2
                                                       - SR // 50]))))
            self.assertGreater(crete[1], 0.01, retour)
            self.assertAlmostEqual(crete[0], crete[1], delta=0.05 * crete[1],
                                   msg=retour)

    def test_un_egaliseur_qui_change_est_fondu(self):
        """Des coefficients changés d'un coup font un petit clic (un saut
        une fois et demie plus grand que le son lui-même, mesuré) : la
        tranche de calcul où ils changent est fondue de l'ancien réglage au
        nouveau."""
        # Une fréquence dont la crête tombe pile à la quatrième tranche de
        # calcul : c'est là qu'un changement brusque s'entendrait le plus.
        frequence = 18.25 * SR / (4 * mixer.Engine.BLOCK)        # 98,2 Hz
        morceau = {1: sinus(frequence, 2.0, 0.5)}
        moteur = mixer.Engine()
        moteur.load(morceau, 2 * SR, False, 120.0)
        mix = net()
        moteur.set_mix(mix)
        debut = moteur.read(4 * mixer.Engine.BLOCK)
        mix.strip(1).low_cut = 200.0
        mix.strip(1).low = -12.0
        moteur.set_mix(mix)
        suite = moteur.read(4 * mixer.Engine.BLOCK)
        son = np.concatenate([debut, suite])[:, 0].astype(np.float64)
        pas = 0.5 * 2 * math.pi * frequence / SR
        self.assertLess(float(np.max(np.abs(np.diff(son)))), 1.05 * pas)
        # L'égaliseur est bien là : le passe-haut et le plateau coupent ce
        # grave de plus de 15 dB.
        fin = suite[-mixer.Engine.BLOCK:]
        self.assertLess(niveau_db(fin) - niveau_db(debut), -15.0)
        # Et revenu au neutre, le son d'origine revient, à l'identique.
        mix.strip(1).low_cut = 0.0
        mix.strip(1).low = 0.0
        moteur.set_mix(mix)
        moteur.read(2 * mixer.Engine.BLOCK)
        place = moteur.position()
        retard = mixdsp.Limiter.LOOKAHEAD
        apres = moteur.read(mixer.Engine.BLOCK)
        self.assertLess(float(np.max(np.abs(
            apres - morceau[1][place - retard:place - retard
                               + mixer.Engine.BLOCK]))), 1e-6)

    def test_le_compresseur_se_regle_sur_le_niveau_de_la_piste(self):
        """Le même bouton fait la même chose à une piste forte et à une
        piste faible."""
        retenues = []
        for amplitude in (0.5, 0.02):
            moteur = mixer.Engine()
            moteur.load({1: sinus(1000.0, 1.0, amplitude)}, SR, False, 120.0)
            mix = net()
            mix.strip(1).comp = 0.7
            moteur.set_mix(mix)
            moteur.read(SR // 2)
            retenues.append(moteur.meters().comp[1])
        self.assertGreater(retenues[0], 3.0)
        self.assertAlmostEqual(retenues[0], retenues[1], delta=0.3)

    def test_couper_un_envoi_laisse_la_queue_s_eteindre(self):
        """La résonance dure 1,8 s, l'écho perd 60 dB en huit retours :
        l'envoi coupé, chacun finit ce qu'il avait commencé — puis le
        moteur cesse de le calculer."""
        from unittest import mock

        for retour, classe in (("reverb", mixdsp.Reverb),
                               ("echo", mixdsp.Echo)):
            moteur = mixer.Engine()
            moteur.load({1: sinus(300.0, 10.0, 0.3)}, 10 * SR, False, 120.0)
            mix = net()
            setattr(mix.strip(1), retour, 1.0)
            mix.space.reverb_size = 0.6
            moteur.set_mix(mix)
            moteur.read(SR)
            setattr(mix.strip(1), retour, 0.0)
            mix.strip(1).gain = -60.0             # la piste se tait aussi
            moteur.set_mix(mix)
            moteur.read(2 * mixer.Engine.BLOCK)   # le temps du fondu
            queue = moteur.read(SR // 4)
            self.assertGreater(float(np.max(np.abs(queue))), 1e-3, retour)
            moteur.read(6 * SR)
            self.assertLess(float(np.max(np.abs(moteur.read(4096)))), 1e-5,
                            retour)
            self.assertEqual(moteur.meters().returns,
                             (mixer.FLOOR, mixer.FLOOR))
            with mock.patch.object(classe, "process",
                                   side_effect=AssertionError(retour)):
                moteur.read(4 * mixer.Engine.BLOCK)

    def test_la_sortie_le_ton_la_colle_la_largeur(self):
        # Le ton : brillant, l'aigu monte de 3 dB et le grave en perd 3.
        for frequence, attendu in ((40.0, -3.0), (16000.0, 3.0)):
            morceau = {1: sinus(frequence)}
            mix = net()
            mix.master.tone = 1.0
            rendu = self._rendu(morceau, mix)[SR // 2:SR]
            self.assertAlmostEqual(
                niveau_db(rendu) - niveau_db(morceau[1][SR // 2:]), attendu,
                delta=0.5, msg="%g Hz" % frequence)
        # La colle : le passage fort est retenu, l'écart avec le passage
        # calme se resserre.
        fort = sinus(500.0, 1.0, 0.6)
        calme = sinus(500.0, 1.0, 0.03)
        morceau = {1: np.concatenate([calme, fort, calme])}
        mix = net()
        sans = self._rendu(morceau, mix)
        mix.master.glue = 1.0
        avec = self._rendu(morceau, mix)

        def ecart(rendu):
            return niveau_db(rendu[int(1.5 * SR):2 * SR]) \
                - niveau_db(rendu[int(2.5 * SR):3 * SR])

        self.assertLess(ecart(avec), ecart(sans) - 3.0)
        # La largeur : à zéro, la gauche et la droite sont la même chose.
        morceau = {1: sinus(700.0, gauche=1.0, droite=0.2)}
        mix = net()
        mix.master.width = 0.0
        rendu = self._rendu(morceau, mix)[:SR]
        self.assertLess(float(np.max(np.abs(rendu[:, 0] - rendu[:, 1]))),
                        1e-6)

    def test_le_plafond_change_pendant_la_lecture(self):
        from delugeapp.core import loudness

        moteur = mixer.Engine()
        moteur.load({1: sinus(1000.0, 4.0, 0.9)}, 4 * SR, False, 120.0)
        mix = net()
        moteur.set_mix(mix)
        moteur.read(SR)
        mix.master.ceiling = -9.0
        moteur.set_mix(mix)
        moteur.read(SR // 2)
        self.assertLessEqual(loudness.true_peak_db(moteur.read(SR)), -9.0)

    def test_les_pistes_qui_s_entendent(self):
        morceau = pistes()
        seule = self._rendu(morceau, net(), audible={2})[:SR]
        self.assertLess(float(np.max(np.abs(seule - morceau[2]))), 1e-6)
        rien = self._rendu(morceau, net(), audible=set())
        self.assertEqual(float(np.max(np.abs(rien), initial=0.0)), 0.0)

    def test_sans_piste_le_silence(self):
        """Un projet vide, à l'étape Mixer : rien ne lève."""
        rendu = self._rendu({}, mixer.Mix(), frames=SR // 2)
        self.assertEqual(rendu.shape[1], 2)
        self.assertEqual(float(np.max(np.abs(rendu), initial=0.0)), 0.0)
        moteur = mixer.Engine()
        moteur.load({}, 0, False, 120.0)
        self.assertIsNone(moteur.read(512))
        self.assertIsNone(moteur.meters())

    def test_une_boucle_tourne(self):
        frames = SR // 2
        morceau = {1: sinus(100.0, 0.5), 2: bruit(0.5, graine=5)}
        moteur = mixer.Engine()
        moteur.load(morceau, frames, True, 120.0)
        moteur.set_mix(net())
        retard = mixdsp.Limiter.LOOKAHEAD
        son = np.concatenate([moteur.read(3000) for _ in range(40)])
        tour = son[retard:retard + frames]
        self.assertLess(float(np.max(np.abs(tour - somme(morceau)))), 1e-6)
        self.assertTrue(np.array_equal(
            tour, son[retard + frames:retard + 2 * frames]))
        self.assertEqual(moteur.position(), (40 * 3000) % frames)
        self.assertEqual(moteur.frames(), frames)
        moteur.seek(frames // 4)
        self.assertEqual(moteur.position(), frames // 4)

    def test_sans_boucle_la_lecture_finit(self):
        morceau = {1: sinus(100.0, 0.25)}
        moteur = mixer.Engine()
        moteur.load(morceau, SR // 4, False, 120.0)
        mix = net()
        mix.strip(1).reverb = 0.8
        mix.space.reverb_size = 0.3
        moteur.set_mix(mix)
        lu = tout_lire(moteur, 1024)
        # La queue de la réverbération (0,7 s de résonance) est jouée, puis
        # la lecture s'arrête — bien avant la coupe de sûreté.
        self.assertGreater(lu.shape[0], SR // 4 + SR // 2)
        self.assertLess(lu.shape[0], SR // 4 + 2 * SR)
        self.assertLess(float(np.max(np.abs(lu[-512:]))), 1e-4)
        self.assertIsNone(moteur.read(1024))
        # Un écho ordinaire (croche pointée, 35 %) : huit retours, trois
        # secondes, et la lecture s'arrête d'elle-même.
        moteur = mixer.Engine()
        moteur.load(morceau, SR // 4, False, 120.0)
        mix = net()
        mix.strip(1).echo = 1.0
        moteur.set_mix(mix)
        lu = tout_lire(moteur, 4096)
        self.assertGreater(lu.shape[0], SR // 4 + 2 * SR)
        self.assertLess(lu.shape[0], SR // 4 + 4 * SR)
        # Un écho qui n'en finit pas (une seconde, répété à 90 %) est coupé
        # au bout de huit secondes.
        moteur = mixer.Engine()
        moteur.load(morceau, SR // 4, False, 60.0)
        mix = net()
        mix.strip(1).echo = 1.0
        mix.space.echo_time = "1/4"
        mix.space.echo_feedback = 0.9
        moteur.set_mix(mix)
        lu = tout_lire(moteur, 4096)
        self.assertGreater(lu.shape[0], 7 * SR)
        self.assertLess(lu.shape[0], SR // 4 + int(8.5 * SR))

    def test_remplacer_une_piste_sans_couper(self):
        frames = SR // 2
        morceau = {1: sinus(100.0, 0.5), 2: sinus(900.0, 0.5)}
        moteur = mixer.Engine()
        moteur.load(morceau, frames, True, 120.0)
        moteur.set_mix(net())
        moteur.read(5000)
        moteur.replace(2, sinus(450.0, 0.5))
        self.assertEqual(moteur.position(), 5000)
        suite = np.concatenate([moteur.read(4096) for _ in range(8)])
        # Une fois la tranche en cours passée, c'est la piste neuve qu'on
        # entend : plus rien à 900 Hz.
        fin = suite[-8192:, 0].astype(np.float64)
        spectre = np.abs(np.fft.rfft(fin * np.hanning(fin.size)))
        freqs = np.fft.rfftfreq(fin.size, 1.0 / SR)
        self.assertGreater(spectre[np.argmin(np.abs(freqs - 450.0))],
                           100.0 * spectre[np.argmin(np.abs(freqs - 900.0))])

    def test_des_pistes_neuves_gardent_la_place_ou_repartent(self):
        frames = SR // 2
        moteur = mixer.Engine()
        moteur.load({1: sinus(100.0, 0.5)}, frames, True, 120.0)
        moteur.set_mix(net())
        moteur.read(7000)
        moteur.load({1: sinus(200.0, 0.5)}, frames, True, 120.0, keep=True)
        self.assertEqual(moteur.position(), 7000)
        # Une autre longueur : la boucle n'est plus la même, elle repart.
        moteur.load({1: sinus(200.0, 0.25)}, frames // 2, True, 120.0,
                    keep=True)
        self.assertEqual(moteur.position(), 0)
        moteur.load({1: sinus(200.0, 0.25)}, frames // 2, True, 120.0)
        moteur.read(100)
        moteur.load({1: sinus(200.0, 0.25)}, frames // 2, True, 120.0)
        self.assertEqual(moteur.position(), 0)

    def test_les_vumetres(self):
        morceau = {1: sinus(1000.0, 1.0, 0.5), 2: sinus(300.0, 1.0, 0.05)}
        moteur = mixer.Engine()
        moteur.load(morceau, SR, False, 120.0)
        mix = net()
        mix.strip(2).gain = -6.0
        moteur.set_mix(mix)
        moteur.read(SR // 2)
        vus = moteur.meters()
        self.assertIsInstance(vus, mixer.Meters)
        crete, moyen = vus.strips[1]
        self.assertAlmostEqual(crete, 20.0 * math.log10(0.5), delta=0.2)
        self.assertAlmostEqual(moyen, 20.0 * math.log10(0.5) - 3.01,
                               delta=0.2)
        self.assertAlmostEqual(vus.strips[2][0],
                               20.0 * math.log10(0.05) - 6.0, delta=0.2)
        self.assertAlmostEqual(vus.master_peak, 20.0 * math.log10(0.55),
                               delta=0.6)
        self.assertGreater(vus.momentary, -20.0)
        self.assertEqual(vus.limiter, 0.0)
        # Ceux d'un instant passé : la tranche de calcul qui le contenait.
        bloc = mixer.Engine.BLOCK
        self.assertEqual(moteur.meters(at=100).frame, 0)
        self.assertEqual(moteur.meters(at=3 * bloc + 5).frame, 3 * bloc)
        self.assertEqual(moteur.meters(at=3 * bloc).frame, 3 * bloc)
        self.assertIs(moteur.meters(at=10 ** 9), vus)
        self.assertEqual(moteur.meters(at=-5).frame, 0)
        self.assertGreater(vus.frame, 3 * bloc)

    def test_le_compresseur_d_une_tranche_se_voit_au_vumetre(self):
        morceau = {1: sinus(1000.0, 1.0, 0.5)}
        moteur = mixer.Engine()
        moteur.load(morceau, SR, False, 120.0)
        mix = net()
        mix.strip(1).comp = 1.0
        moteur.set_mix(mix)
        moteur.read(SR // 2)
        self.assertGreater(moteur.meters().comp[1], 3.0)

    def test_la_pompe_suit_la_batterie(self):
        """La piste qui commande est celle qu'on désigne ; elle-même ne
        pompe pas."""
        t = np.arange(SR) / SR
        coup = np.sin(2 * math.pi * 55.0 * t) * np.exp(-(t % 0.5) / 0.06)
        morceau = {1: np.stack([coup, coup], axis=1).astype(np.float32) * 0.5,
                   2: sinus(1000.0, 1.0, 0.1)}
        mix = net()
        mix.strip(2).duck = 1.0
        mix.strip(1).duck = 1.0
        avec = self._rendu(morceau, mix, source=1, audible={2})[:SR]
        sans = self._rendu(morceau, mix, audible={2})[:SR]
        self.assertLess(float(np.max(np.abs(sans - morceau[2]))), 1e-6)
        creux = niveau_db(avec[1000:3000]) - niveau_db(sans[1000:3000])
        self.assertLess(creux, -6.0)
        self.assertAlmostEqual(niveau_db(avec[18000:21000]),
                               niveau_db(sans[18000:21000]), delta=1.5)
        # La batterie, elle, sort telle quelle.
        seule = self._rendu(morceau, mix, source=1, audible={1})[:SR]
        self.assertLess(float(np.max(np.abs(seule - morceau[1]))), 1e-6)

    def test_la_sortie_du_deluge_est_celle_de_dsp(self):
        """Console au neutre, sortie du Deluge allumée, sous le plafond :
        le moteur rend ce que rend ``dsp.output_stage`` du mélange."""
        morceau = pistes()
        rendu = self._rendu(morceau, mixer.Mix())
        brut = somme(morceau).T / dsp.OUTPUT_GAIN
        attendu = dsp.output_stage(brut).T
        complets = attendu.shape[0] // dsp.BLOCK * dsp.BLOCK
        self.assertLess(float(np.max(np.abs(
            rendu[:complets] - attendu[:complets]))), 1e-6)

    def test_la_marge_et_le_plafond(self):
        morceau = {1: sinus(1000.0, 1.0, 0.5)}
        mix = net()
        mix.master.gain = -6.0
        rendu = self._rendu(morceau, mix)[:SR]
        self.assertAlmostEqual(niveau_db(rendu) - niveau_db(morceau[1]), -6.0,
                               delta=0.05)
        # Poussé de 20 dB : le limiteur tient le plafond.
        mix.master.gain = 0.0
        mix.master.drive = 20.0
        from delugeapp.core import loudness

        rendu = self._rendu(morceau, mix)
        self.assertLessEqual(loudness.true_peak_db(rendu), -1.0)
        self.assertGreater(loudness.true_peak_db(rendu), -2.0)
        mix.master.ceiling = -3.0
        self.assertLessEqual(loudness.true_peak_db(self._rendu(morceau, mix)),
                             -3.0)

    def test_une_boucle_calculee_d_avance_tourne_sans_raccord(self):
        """Sans numba le passage se calcule avant de se jouer : la queue de
        la réverbération y est déjà repliée, comme au deuxième tour d'une
        boucle jouée en direct."""
        frames = SR // 2
        morceau = {1: sinus(100.0, 0.5), 2: bruit(0.5, graine=5)}
        mix = net()
        mix.strip(2).reverb = 0.7
        boucle = self._rendu(morceau, mix, frames=frames, loop=True)
        self.assertEqual(boucle.shape, (frames, 2))
        moteur = mixer.Engine()
        moteur.load(morceau, frames, True, 120.0)
        moteur.set_mix(mix)
        retard = mixdsp.Limiter.LOOKAHEAD
        son = np.concatenate([moteur.read(4096) for _ in range(20)])
        self.assertTrue(np.array_equal(
            son[retard + frames:retard + 2 * frames], boucle))

    def test_l_arret_demande_rend_la_main(self):
        self.assertIsNone(self._rendu(pistes(), net(),
                                      should_stop=lambda: True))
        vus = []
        self._rendu(pistes(), net(), progress=vus.append)
        self.assertTrue(vus)
        self.assertAlmostEqual(vus[-1], 1.0, delta=0.2)

    def test_sans_numba_le_meme_son(self):
        if not dsp.compiled():
            self.skipTest("numba n'est pas installé")
        self.addCleanup(setattr, dsp, "_compiled", True)
        morceau = {1: sinus(100.0, 0.1), 2: bruit(0.1, graine=5)}
        mix = mixer.Mix()
        mix.strip(1).comp = 0.5
        mix.strip(1).low = 3.0
        mix.strip(2).reverb = 0.5
        mix.strip(2).echo = 0.3
        mix.master.glue = 0.4
        mix.master.drive = 6.0
        self.assertTrue(mixer.live())
        compile_ = self._rendu(morceau, mix, frames=SR // 10, loop=True)
        dsp._compiled = False
        try:
            self.assertFalse(mixer.live())
            python = self._rendu(morceau, mix, frames=SR // 10, loop=True)
        finally:
            dsp._compiled = True
        self.assertLess(float(np.max(np.abs(
            compile_.astype(np.float64) - python))), 1e-6)


def bruit_rose(secondes: float, amplitude: float = 0.5, graine: int = 5
               ) -> np.ndarray:
    """Une piste de bruit rose ``(n, 2)`` dont la crête est à
    ``amplitude`` : autant de puissance dans chaque octave, comme un
    mélange."""
    n = int(secondes * SR)
    hasard = np.random.default_rng(graine)
    voies = []
    for _ in range(2):
        spectre = np.fft.rfft(hasard.standard_normal(n))
        frequences = np.fft.rfftfreq(n, 1.0 / SR)
        spectre[1:] /= np.sqrt(frequences[1:])
        spectre[0] = 0.0
        voie = np.fft.irfft(spectre, n)
        voies.append(voie / float(np.max(np.abs(voie))) * amplitude)
    return np.stack(voies, axis=1).astype(np.float32)


class TestMesurerLeMorceau(unittest.TestCase):
    """Le morceau entier, mélangé par le moteur et mesuré au passage : son
    niveau, sa crête vraie, sa plage, le travail du limiteur, son
    spectre."""

    def test_un_sinus_connu_rend_son_niveau(self):
        from delugeapp.core import loudness

        # −20 dBFS sur les deux voies : −20 LUFS.
        morceau = {1: sinus(1000.0, 10.0, amplitude=0.1)}
        mesure = mixer.measure_song(morceau, net(), 120.0)
        self.assertIsInstance(mesure, mixer.SongMeasure)
        self.assertAlmostEqual(mesure.integrated, -20.0, delta=0.1)
        self.assertAlmostEqual(mesure.true_peak, -20.0, delta=0.1)
        self.assertAlmostEqual(mesure.lra, 0.0, delta=0.1)
        self.assertEqual(mesure.limiter, 0.0)
        self.assertAlmostEqual(mesure.seconds, 10.0, delta=0.15)
        frequences, niveaux = mesure.spectrum
        self.assertEqual(list(frequences),
                         [float(f) for f in loudness.BANDS])
        self.assertEqual(len(niveaux), 29)
        self.assertEqual(int(np.argmax(niveaux)), 16)
        self.assertAlmostEqual(niveaux[16], -23.01, delta=0.2)

    def test_c_est_la_mesure_du_son_que_le_moteur_rend(self):
        from delugeapp.core import loudness

        morceau = {1: sinus(80.0, 6.0), 2: bruit(6.0, 0.05, graine=4)}
        mix = mixer.Mix()
        mix.strips[1] = mixer.Strip(gain=-3.0, reverb=0.3, comp=0.4)
        mix.strips[2] = mixer.Strip(pan=-0.5, echo=0.2, low_cut=200.0)
        mix.master = mixer.Master(gain=3.0, glue=0.3, drive=14.0)
        rendu = mixer.bounce(morceau, mix, bpm=120.0, source=1)
        mesure = mixer.measure_song(morceau, mix, 120.0, source=1)
        self.assertAlmostEqual(mesure.integrated, loudness.integrated(rendu),
                               places=4)
        self.assertAlmostEqual(mesure.true_peak,
                               loudness.true_peak_db(rendu), places=4)
        self.assertAlmostEqual(mesure.lra, loudness.loudness_range(rendu),
                               places=4)
        self.assertAlmostEqual(mesure.seconds, rendu.shape[0] / SR, places=6)
        self.assertTrue(np.allclose(mesure.spectrum[1],
                                    loudness.band_spectrum(rendu), atol=1e-6))
        # Poussé de quatorze décibels, le mélange dépasse le plafond : le
        # limiteur a travaillé, et la crête vraie reste dessous.
        self.assertGreater(mesure.limiter, 0.5)
        self.assertLessEqual(mesure.true_peak, mix.master.ceiling + 0.05)
        # Sans rien pousser, il ne retient rien.
        mix.master.drive = 0.0
        mix.master.gain = -12.0
        self.assertEqual(mixer.measure_song(morceau, mix, 120.0).limiter, 0.0)

    def test_la_pompe_suit_la_piste_source(self):
        """La mesure reçoit la piste qui commande la pompe, comme l'écoute :
        sans elle, le bruit n'est pas baissé — ce n'est plus le même son."""
        morceau = {1: sinus(80.0, 6.0), 2: bruit(6.0, 0.05, graine=4)}
        mix = mixer.Mix()
        mix.strips[2] = mixer.Strip(duck=0.8)
        avec = mixer.measure_song(morceau, mix, 120.0, source=1)
        sans = mixer.measure_song(morceau, mix, 120.0)
        # À 6 kHz il n'y a que le bruit : la pompe l'a baissé.
        self.assertGreater(sans.spectrum[1][24] - avec.spectrum[1][24], 3.0)

    def test_le_morceau_masterise_est_celui_du_moteur(self):
        """Le fichier fini se fait en un passage : le son que le moteur
        rend d'un seul tenant (``bounce``), et la mesure qu'on en annonce
        (``measure_song``) — la même, au chiffre près."""
        morceau = {1: sinus(80.0, 4.0), 2: bruit(4.0, 0.05, graine=4)}
        mix = mixer.Mix()
        mix.strips[1] = mixer.Strip(gain=-3.0, reverb=0.3)
        mix.strips[2] = mixer.Strip(pan=0.4, duck=0.5)
        mix.master = mixer.Master(gain=-6.0, glue=0.3, drive=4.0)
        rendu = mixer.bounce(morceau, mix, bpm=120.0, source=1)
        audio, mesure = mixer.master_song(morceau, mix, 120.0, source=1)
        self.assertEqual(audio.dtype, np.float32)
        self.assertEqual(audio.shape, rendu.shape)
        self.assertTrue(np.array_equal(audio, rendu))
        self.assertEqual(mesure,
                         mixer.measure_song(morceau, mix, 120.0, source=1))
        self.assertAlmostEqual(mesure.seconds, audio.shape[0] / SR, places=6)
        # Les pistes écartées n'y sont pas ; sans la source, pas de pompe.
        seule, sa_mesure = mixer.master_song(morceau, mix, 120.0, audible={2},
                                             source=1)
        self.assertLess(sa_mesure.integrated, mesure.integrated - 3.0)
        self.assertTrue(np.array_equal(
            seule, mixer.bounce(morceau, mix, bpm=120.0, audible={2},
                                source=1)))
        self.assertFalse(np.array_equal(
            seule[:SR], mixer.master_song(morceau, mix, 120.0,
                                          audible={2})[0][:SR]))
        # L'arrêt rend la main ; la progression va de 0 à 1.
        self.assertIsNone(mixer.master_song(morceau, mix, 120.0,
                                            should_stop=lambda: True))
        parts = []
        mixer.master_song(morceau, mix, 120.0, progress=parts.append)
        self.assertEqual(parts, sorted(parts))
        self.assertEqual(parts[-1], 1.0)
        # Rien à mélanger : le silence du moteur, et une mesure sans niveau.
        vide, rien = mixer.master_song({}, mix, 120.0)
        self.assertTrue(np.array_equal(vide, mixer.bounce({}, mix)))
        self.assertEqual(rien.integrated, float("-inf"))

    def test_le_silence_ne_compte_pas_dans_le_travail_du_limiteur(self):
        """Ce que retient le limiteur se moyenne là où le morceau sonne :
        le même morceau suivi de six secondes de rien en dit autant."""
        morceau = {1: sinus(80.0, 6.0), 2: bruit(6.0, 0.05, graine=4)}
        mix = mixer.Mix()
        mix.master = mixer.Master(gain=3.0, drive=14.0)
        seul = mixer.measure_song(morceau, mix, 120.0).limiter
        self.assertGreater(seul, 0.5)
        rien = np.zeros((6 * SR, 2), dtype=np.float32)
        suivi = {uid: np.concatenate([audio, rien])
                 for uid, audio in morceau.items()}
        self.assertAlmostEqual(mixer.measure_song(suivi, mix, 120.0).limiter,
                               seul, delta=0.1 * seul)

    def test_les_pistes_coupees_n_y_sont_pas(self):
        morceau = {1: sinus(1000.0, 4.0, amplitude=0.1),
                   2: sinus(3175.0, 4.0, amplitude=0.1)}
        tout = mixer.measure_song(morceau, net(), 120.0)
        une = mixer.measure_song(morceau, net(), 120.0, audible={1})
        self.assertAlmostEqual(une.integrated, -20.0, delta=0.1)
        self.assertGreater(tout.integrated, une.integrated + 2.0)
        self.assertGreater(tout.spectrum[1][21], -30.0)
        self.assertLess(une.spectrum[1][21], -90.0)

    def test_l_arret_et_la_progression(self):
        morceau = {1: bruit(3.0)}
        self.assertIsNone(mixer.measure_song(morceau, net(), 120.0,
                                             should_stop=lambda: True))
        # Arrêté en chemin, pas seulement avant de partir.
        appels = []

        def bientot() -> bool:
            appels.append(1)
            return len(appels) > 5

        self.assertIsNone(mixer.measure_song(morceau, net(), 120.0,
                                             should_stop=bientot))
        self.assertEqual(len(appels), 6)
        parts = []
        mesure = mixer.measure_song(morceau, net(), 120.0,
                                    progress=parts.append)
        self.assertIsNotNone(mesure)
        self.assertGreater(len(parts), 10)
        self.assertEqual(parts, sorted(parts))
        self.assertEqual(parts[-1], 1.0)
        self.assertGreater(parts[0], 0.0)
        self.assertLess(parts[0], 0.1)

    def test_rien_ne_sonne(self):
        for morceau, entendu in (({}, None), ({1: bruit(1.0)}, set())):
            mesure = mixer.measure_song(morceau, net(), 120.0,
                                        audible=entendu)
            self.assertEqual(mesure.integrated, float("-inf"))
            self.assertEqual(mesure.true_peak, float("-inf"))
            self.assertEqual(mesure.lra, 0.0)
            self.assertEqual(mesure.limiter, 0.0)
        # Une mesure vide, pour qui n'a encore rien mesuré.
        vide = mixer.SongMeasure()
        self.assertEqual((vide.integrated, vide.true_peak, vide.lra,
                          vide.limiter, vide.seconds),
                         (float("-inf"), float("-inf"), 0.0, 0.0, 0.0))

    def test_atteindre_une_cible(self):
        self.assertEqual((mixer.DRIVE_MIN, mixer.DRIVE_MAX), (-12.0, 18.0))
        morceau = {1: bruit_rose(12.0)}
        mix = net()
        depart = mixer.measure_song(morceau, mix, 120.0).integrated
        self.assertLess(abs(depart + 14.0), 12.0)
        for cible, marge in ((-14.0, 0.3), (-9.0, 0.4), (-18.0, 0.3)):
            niveau = mixer.reach_target(morceau, mix, 120.0, cible)
            self.assertEqual(niveau, round(niveau, 1))
            regle = copy.deepcopy(mix)
            regle.master.drive = niveau
            mesure = mixer.measure_song(morceau, regle, 120.0)
            self.assertAlmostEqual(mesure.integrated, cible, delta=marge,
                                   msg="cible %g, niveau %g" % (cible,
                                                                niveau))
            self.assertLessEqual(mesure.true_peak, mix.master.ceiling + 0.05)
        # La console qu'on lui donne n'est pas touchée.
        self.assertEqual(mix.master.drive, 0.0)
        # Un petit écart se rattrape aussi : la cible se vise au dixième.
        self.assertAlmostEqual(
            mixer.reach_target(morceau, mix, 120.0, depart + 0.6), 0.6,
            delta=0.15)
        # On repart du niveau déjà poussé, pas de zéro.
        mix.master.drive = 6.0
        self.assertAlmostEqual(
            mixer.reach_target(morceau, mix, 120.0, depart), 0.0, delta=0.2)
        mix.master.drive = 0.0
        # Une cible hors d'atteinte : la butée, pas une boucle sans fin.
        self.assertEqual(mixer.reach_target(morceau, mix, 120.0, 30.0),
                         mixer.DRIVE_MAX)
        self.assertEqual(mixer.reach_target(morceau, mix, 120.0, -90.0),
                         mixer.DRIVE_MIN)

    def test_atteindre_une_cible_en_peu_de_mesures(self):
        from unittest import mock

        morceau = {1: bruit_rose(6.0)}
        with mock.patch.object(mixer, "measure_song",
                               wraps=mixer.measure_song) as mesures:
            mixer.reach_target(morceau, net(), 120.0, -14.0)
            # Loin du plafond, un décibel poussé est un décibel de niveau :
            # une mesure, puis celle qui le vérifie.
            self.assertEqual(mesures.call_count, 2)
            mesures.reset_mock()
            mixer.reach_target(morceau, net(), 120.0, -6.0)
            self.assertEqual(mesures.call_count, 3)
        # Parti d'un niveau déjà poussé, il compte depuis ce niveau : une
        # mesure, puis celle qui vérifie — pas un détour par zéro.
        depart = mixer.measure_song(morceau, net(), 120.0).integrated
        pousse = net()
        pousse.master.drive = 6.0
        with mock.patch.object(mixer, "measure_song",
                               wraps=mixer.measure_song) as mesures:
            self.assertAlmostEqual(
                mixer.reach_target(morceau, pousse, 120.0, depart), 0.0,
                delta=0.2)
            self.assertEqual(mesures.call_count, 2)
        # Rien ne sonne : le niveau reste où il est, en une mesure.
        mix = net()
        mix.master.drive = 2.5
        with mock.patch.object(mixer, "measure_song",
                               wraps=mixer.measure_song) as mesures:
            self.assertEqual(mixer.reach_target({}, mix, 120.0, -14.0), 2.5)
            self.assertEqual(mesures.call_count, 1)
        # L'arrêt demandé rend la main, sans chiffre.
        self.assertIsNone(mixer.reach_target(morceau, net(), 120.0, -14.0,
                                             should_stop=lambda: True))
        parts = []
        mixer.reach_target(morceau, net(), 120.0, -14.0,
                           progress=parts.append)
        self.assertEqual(parts, sorted(parts))
        self.assertLessEqual(parts[-1], 1.0)
        self.assertGreater(parts[-1], 0.6)

    def test_un_morceau_de_reference(self):
        from delugeapp.core import compressed, wav

        dossier = Path(_tempfile.mkdtemp(prefix="reference-",
                                         dir=BAC_A_SABLE))
        stereo = dossier / "stereo.wav"
        wav.write(stereo, sinus(1000.0, 6.0, amplitude=0.1), SR, 24)
        mesure = mixer.reference_measure(stereo)
        self.assertIsInstance(mesure, mixer.SongMeasure)
        self.assertAlmostEqual(mesure.integrated, -20.0, delta=0.1)
        self.assertAlmostEqual(mesure.true_peak, -20.0, delta=0.1)
        self.assertAlmostEqual(mesure.seconds, 6.0, places=3)
        self.assertEqual(mesure.limiter, 0.0)
        self.assertEqual(int(np.argmax(mesure.spectrum[1])), 16)
        self.assertEqual(len(mesure.spectrum[0]), 29)
        # Une seule voie : mesurée comme une voie.
        mono = dossier / "mono.wav"
        wav.write(mono, sinus(1000.0, 6.0, amplitude=0.1)[:, :1], SR, 16)
        self.assertAlmostEqual(mixer.reference_measure(mono).integrated,
                               -23.01, delta=0.1)
        # À 48 kHz : mesurée à sa fréquence, sans rien convertir.
        t = np.arange(6 * 48000) / 48000.0
        voie = 0.1 * np.sin(2 * math.pi * 1000.0 * t)
        autre = dossier / "48k.wav"
        wav.write(autre, np.stack([voie, voie], axis=1).astype(np.float32),
                  48000, 24)
        mesure = mixer.reference_measure(str(autre))
        self.assertAlmostEqual(mesure.integrated, -20.0, delta=0.1)
        self.assertAlmostEqual(mesure.seconds, 6.0, places=3)
        self.assertEqual(int(np.argmax(mesure.spectrum[1])), 16)
        # Un fichier abîmé, vide ou absent : une erreur dite, pas un chiffre.
        abime = dossier / "abime.wav"
        abime.write_bytes(bytes(range(256)) * 20)
        vide = dossier / "vide.wav"
        wav.write(vide, np.zeros((0, 2), dtype=np.float32), SR, 16)
        for chemin in (abime, vide, dossier / "absent.wav"):
            with self.assertRaises(ValueError, msg=chemin.name):
                mixer.reference_measure(chemin)
        if compressed.available():
            flac = Path(__file__).parent / "donnees" / "sinus16.flac"
            mesure = mixer.reference_measure(flac)
            self.assertAlmostEqual(mesure.seconds, 0.1, places=3)
            self.assertTrue(math.isfinite(mesure.true_peak))
            faux = dossier / "faux.mp3"
            faux.write_bytes(b"ID3" + bytes(40))
            with self.assertRaises(ValueError):
                mixer.reference_measure(faux)


class TestLeMoteurSePrepare(unittest.TestCase):
    """``mixer.prepare`` : les boucles du moteur chargées avant la première
    écoute en direct — celle-ci tire le moteur depuis le fil de
    l'interface."""

    def setUp(self):
        self.addCleanup(setattr, mixer, "_PREPARED", mixer._PREPARED)
        mixer._PREPARED = False

    def test_un_melange_d_essai_charge_chaque_boucle(self):
        from unittest import mock

        if not mixer.live():
            self.skipTest("numba n'est pas installé")
        vrai, appels = mixer.bounce, []

        def espion(tracks, mix, **reglages):
            appels.append((tracks, mix, reglages))
            return vrai(tracks, mix, **reglages)

        with mock.patch.object(mixer, "bounce", espion):
            self.assertTrue(mixer.prepare())
            self.assertEqual(len(appels), 1)
            # Une fois par session.
            self.assertTrue(mixer.prepare())
            self.assertEqual(len(appels), 1)
        pistes, mix, reglages = appels[0]
        # Du son, pas du silence : un envoi muet ne passe ni par la
        # réverbération ni par l'écho.
        self.assertTrue(all(float(np.max(np.abs(a))) > 0.0
                            for a in pistes.values()))
        self.assertGreaterEqual(len(pistes), 2)
        # Tout ce qui a une boucle est ouvert.
        for uid in pistes:
            tranche = mix.strips[uid]
            self.assertGreater(tranche.low_cut, 0.0)
            self.assertNotEqual((tranche.low, tranche.mid, tranche.high),
                                (0.0, 0.0, 0.0))
            self.assertGreater(min(tranche.comp, tranche.duck,
                                   tranche.reverb, tranche.echo), 0.0)
        self.assertIn(reglages.get("source"), pistes)
        self.assertTrue(mix.master.machine)
        self.assertNotEqual(mix.master.tone, 0.0)
        self.assertGreater(mix.master.glue, 0.0)
        self.assertNotEqual(mix.master.width, 1.0)
        self.assertGreater(mix.master.drive, 0.0)

    def test_arretee_elle_reste_a_faire(self):
        if not mixer.live():
            self.skipTest("numba n'est pas installé")
        self.assertFalse(mixer.prepare(should_stop=lambda: True))
        self.assertFalse(mixer._PREPARED)
        self.assertTrue(mixer.prepare())
        self.assertTrue(mixer._PREPARED)

    def test_sans_numba_il_n_y_a_rien_a_charger(self):
        from unittest import mock

        self.addCleanup(setattr, dsp, "_compiled", dsp._compiled)
        dsp._compiled = False
        with mock.patch.object(mixer, "bounce",
                               side_effect=AssertionError("calculé")):
            self.assertFalse(mixer.prepare())
        self.assertFalse(mixer._PREPARED)


class TestLesOutilsDuMoteur(unittest.TestCase):

    def test_le_niveau_de_reference_d_une_piste(self):
        """Son niveau quand elle joue fort : les silences n'y comptent
        pas."""
        fort = sinus(1000.0, 1.0, 0.5)
        attendu = 20.0 * math.log10(0.5) - 3.01
        self.assertAlmostEqual(mixer.reference_level(fort), attendu,
                               delta=0.2)
        troue = np.concatenate([fort, np.zeros((40 * SR, 2), np.float32)])
        self.assertAlmostEqual(mixer.reference_level(troue), attendu,
                               delta=0.2)
        # Une piste qui joue doucement presque tout le temps, fort un
        # instant : c'est le fort qui compte.
        nuance = np.concatenate([sinus(1000.0, 8.0, 0.02), fort])
        self.assertAlmostEqual(mixer.reference_level(nuance), attendu,
                               delta=0.2)
        # Plus courte qu'un bloc : son niveau, tout de même.
        self.assertAlmostEqual(mixer.reference_level(fort[:882]), attendu,
                               delta=0.3)
        self.assertEqual(mixer.reference_level(np.zeros((SR, 2))), -120.0)
        self.assertEqual(mixer.reference_level(np.zeros((0, 2))), -120.0)

    def test_replier_la_queue_sur_le_debut(self):
        audio = np.zeros((1500, 2), np.float32)
        audio[:1000] = 0.9
        audio[1000:] = 0.5
        replie = mixer.fold(audio, 1000)
        self.assertEqual(replie.shape, (1000, 2))
        self.assertEqual(replie.dtype, np.float32)
        # La queue s'ajoute au début, sans que rien ne soit ramené : la
        # marge est l'affaire de la console.
        self.assertAlmostEqual(float(replie[0, 0]), 1.4, places=6)
        self.assertAlmostEqual(float(replie[600, 0]), 0.9, places=6)
        court = mixer.fold(audio[:400], 1000)
        self.assertEqual(court.shape, (1000, 2))
        self.assertEqual(float(court[500, 0]), 0.0)


if __name__ == "__main__":
    unittest.main()
