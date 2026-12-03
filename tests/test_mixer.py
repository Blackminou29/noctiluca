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

    def test_un_reglage_inconnu_ne_passe_pas_en_silence(self):
        """Une tranche n'a que ses champs. Un réglage du studio d'avant — le
        passe-haut de l'ordinateur, un envoi de 0 à 1 — posé sur elle lève
        une erreur : avant, il ne faisait rien, et des essais croyaient
        régler ce qu'ils ne réglaient plus."""
        import dataclasses

        for objet, nom in ((mixer.Strip(), "low_cut"),
                           (mixer.Strip(), "reverb"),
                           (mixer.Strip(), "duck"),
                           (mixer.DelugeStrip(), "low"),
                           (mixer.Mix(), "space"),
                           (mixer.Master(), "space"),
                           (mixer.DelugeMaster(), "size")):
            with self.assertRaises(AttributeError, msg=nom):
                setattr(objet, nom, 1.0)
        # Les siens se règlent, se copient, se relisent, se remplacent.
        tranche = mixer.Strip(gain=-3.0)
        tranche.pan = 0.5
        tranche.deluge.hpf = 12
        self.assertEqual(copy.deepcopy(tranche), tranche)
        self.assertEqual(pickle.loads(pickle.dumps(tranche)), tranche)
        self.assertEqual(dataclasses.replace(tranche, gain=0.0).pan, 0.5)
        mix = mixer.Mix()
        mix.strip(3).deluge.duck = 20
        mix.master.deluge.room = 30
        self.assertEqual(pickle.loads(pickle.dumps(mix)), mix)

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
        projet.mix.master.audio = projet.mix.master.audio.tilted(0.5)
        self.assertFalse(projet.mix.neutral())
        projet.mix.master.audio = projet.mix.master.audio.tilted(0.0)
        projet.mix.master.deluge.room = 40
        self.assertFalse(projet.mix.neutral())

    def test_les_valeurs_au_neutre(self):
        tranche, sortie = mixer.Strip(), mixer.Master()
        # Chantier 4 : la tranche n'a plus dans le moteur que son niveau et
        # sa place ; le reste règle la machine, et ne veut rien.
        self.assertEqual((tranche.gain, tranche.pan), (0.0, 0.0))
        self.assertTrue(tranche.deluge.neutral())
        self.assertEqual((sortie.gain, sortie.machine, sortie.target,
                          sortie.reference), (0.0, True, "streaming", ""))
        # Partie D : le ton, la colle, la largeur, le niveau poussé et le
        # plafond sont ceux du master du fichier.
        audio = sortie.audio
        self.assertEqual((audio.eq_low, audio.eq_high, audio.glue,
                          audio.width, audio.drive, audio.ceiling),
                         (0.0, 0.0, 0.0, 1.0, 0.0, -1.0))
        self.assertTrue(audio.neutral())
        self.assertTrue(sortie.deluge.neutral())
        self.assertFalse(hasattr(mixer.Mix(), "space"))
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
        projet.mix.strip(uid).deluge.reverb = 15
        projet.mix.master.deluge.room = 40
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
        mix.strips[2] = mixer.Strip(pan=1.0)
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
        # Le mélange : les deux pistes, à la marge de la sortie — rien de
        # plus (la réverbération est dans les pistes depuis le chantier 4).
        seches = (vues[1][:, :n] + vues[2][:, :n]) * 10.0 ** (-3.0 / 20.0)
        self.assertEqual(vues["sum"].shape, vues[1].shape)
        self.assertLess(float(np.max(np.abs(vues["sum"][:, :n] - seches))),
                        1e-6)
        # La sortie du Deluge : celle de ce mélange, tranche après tranche.
        machine = vues["machine"]
        attendu = dsp.output_stage(vues["sum"] / dsp.OUTPUT_GAIN)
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

    def test_par_tranches_ou_d_un_seul_tenant_le_meme_son(self):
        morceau = pistes()
        mix = mixer.Mix()                     # la sortie du Deluge allumée
        mix.strip(1).gain = -3.0
        mix.strip(2).pan = 0.5
        mix.strip(3).gain = 2.0
        mix.master.deluge.comp = 30           # la colle du Deluge
        mix.master.audio.glue = 0.5
        mix.master.audio = mix.master.audio.tilted(0.3)
        mix.master.audio.width = 1.3
        mix.master.audio.drive = 3.0
        entier = self._rendu(morceau, mix, bpm=120.0)
        self.assertGreaterEqual(entier.shape[0], SR)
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
        """Niveau, panoramique, ton de la sortie : d'une tranche de calcul à
        la suivante le changement glisse, il ne saute pas."""
        morceau = {1: sinus(200.0, 2.0, 0.2)}
        moteur = mixer.Engine()
        moteur.load(morceau, 2 * SR, False, 120.0)
        mix = net()
        moteur.set_mix(mix)
        debut = moteur.read(4 * mixer.Engine.BLOCK)
        mix.strip(1).gain = -12.0
        mix.strip(1).pan = 0.6
        mix.master.audio = mix.master.audio.tilted(-1.0)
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
        glisser : dès sa première tranche de calcul, le niveau des pistes et
        le ton de la sortie sont ceux de la console. Le début d'un morceau
        exporté, d'une mesure, est mixé comme la suite. (Le passe-haut, les
        envois sont dans les pistes depuis le chantier 4.)"""
        def debut_et_suite(rendu):
            """Le niveau de 5 à 25 ms, puis une demi-seconde plus loin."""
            return (niveau_db(rendu[SR // 200:SR // 40]),
                    niveau_db(rendu[SR // 2 + SR // 200:SR // 2 + SR // 40]))

        # Le niveau d'une tranche : six décibels plus bas, tout de suite.
        morceau = {1: sinus(200.0, 1.0, 0.3)}
        mix = net()
        mix.strip(1).gain = -6.0
        debut, suite = debut_et_suite(mixer.bounce(morceau, mix))
        self.assertAlmostEqual(suite, niveau_db(morceau[1]) - 6.0, delta=0.5)
        self.assertAlmostEqual(debut, suite, delta=0.5)
        # Le ton de la sortie : brillant, trois décibels de plus à 16 kHz.
        morceau = {1: sinus(16000.0, 1.0, 0.1)}
        mix = net()
        mix.master.audio = mix.master.audio.tilted(1.0)
        debut, suite = debut_et_suite(mixer.bounce(morceau, mix))
        self.assertAlmostEqual(suite, niveau_db(morceau[1]) + 3.0, delta=0.5)
        self.assertAlmostEqual(debut, suite, delta=0.3)

    def test_la_sortie_le_ton_la_colle_la_largeur(self):
        # Le ton : brillant, l'aigu monte de 3 dB et le grave en perd 3.
        for frequence, attendu in ((40.0, -3.0), (16000.0, 3.0)):
            morceau = {1: sinus(frequence)}
            mix = net()
            mix.master.audio = mix.master.audio.tilted(1.0)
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
        mix.master.audio.glue = 1.0
        avec = self._rendu(morceau, mix)

        def ecart(rendu):
            return niveau_db(rendu[int(1.5 * SR):2 * SR]) \
                - niveau_db(rendu[int(2.5 * SR):3 * SR])

        self.assertLess(ecart(avec), ecart(sans) - 3.0)
        # La largeur : à zéro, la gauche et la droite sont la même chose.
        morceau = {1: sinus(700.0, gauche=1.0, droite=0.2)}
        mix = net()
        mix.master.audio.width = 0.0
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
        mix.master.audio.ceiling = -9.0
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
        """Sans boucle, le moteur joue les pistes — leurs queues comprises :
        réverbération et écho sont dans le calcul des pistes —, une tranche
        de plus pour vider le limiteur, puis s'arrête."""
        morceau = {1: sinus(100.0, 0.25)}
        moteur = mixer.Engine()
        moteur.load(morceau, SR // 4, False, 120.0)
        moteur.set_mix(net())
        lu = tout_lire(moteur, 1024)
        self.assertGreaterEqual(lu.shape[0], SR // 4)
        self.assertLess(lu.shape[0], SR // 4 + 3 * mixer.Engine.BLOCK)
        self.assertIsNone(moteur.read(1024))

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
        mix.master.audio.drive = 20.0
        from delugeapp.core import loudness

        rendu = self._rendu(morceau, mix)
        self.assertLessEqual(loudness.true_peak_db(rendu), -1.0)
        self.assertGreater(loudness.true_peak_db(rendu), -2.0)
        mix.master.audio.ceiling = -3.0
        self.assertLessEqual(loudness.true_peak_db(self._rendu(morceau, mix)),
                             -3.0)

    def test_une_boucle_calculee_d_avance_tourne_sans_raccord(self):
        """Sans numba le passage se calcule avant de se jouer : c'est le
        deuxième tour d'une boucle jouée en direct — la sortie (son ton, sa
        colle, son limiteur) y garde l'état que le premier lui a laissé."""
        frames = SR // 2
        morceau = {1: sinus(100.0, 0.5), 2: bruit(0.5, graine=5)}
        mix = net()
        mix.strip(2).gain = -3.0
        mix.master.audio = mix.master.audio.tilted(0.5)
        mix.master.audio.glue = 0.6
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
        mix.strip(1).gain = -2.0
        mix.strip(2).pan = -0.4
        mix.master.deluge.comp = 30
        mix.master.audio = mix.master.audio.tilted(-0.4)
        mix.master.audio.glue = 0.4
        mix.master.audio.width = 1.4
        mix.master.audio.drive = 6.0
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


def courbure_de_bascule(moteur, *changements) -> tuple[float, float]:
    """Le moteur joue quatre tranches, puis, pour chaque ``changement``
    (une fonction du moteur), le fait et joue quatre tranches de plus :
    ``(la plus forte courbure de l'onde après la première tranche — où le
    son commence —, la plus forte du son tenu, loin des bascules)``. Une
    bascule qui glisse ne courbe pas l'onde plus que le son lui-même ; un
    saut, si : la courbure d'un sinus est infime."""
    bloc = mixer.Engine.BLOCK
    blocs = [moteur.read(4 * bloc)]
    for changer in changements:
        changer(moteur)
        blocs.append(moteur.read(4 * bloc))
    son = np.concatenate(blocs).astype(np.float64)
    courbure = np.abs(np.diff(son, 2, axis=0)).max(axis=1)
    # Le son tenu : la fin de chaque série de quatre tranches, à deux
    # tranches de toute bascule (le limiteur retarde le son de 5 ms).
    tenue = max(float(courbure[start + 2 * bloc:start + 4 * bloc - 2].max())
                for start in range(0, len(blocs) * 4 * bloc, 4 * bloc))
    return float(courbure[bloc:].max()), tenue


class TestLeMasterAudio(unittest.TestCase):
    """La chaîne du fichier (chantier 4, partie D) : nettoyer, égaliser, la
    dynamique, la chaleur, la largeur, le niveau — après la sortie du
    Deluge, à l'écoute « fichier » comme dans l'export ; rien d'elle à
    l'écoute « deluge »."""

    def _rendu(self, morceau, mix):
        return mixer.bounce(morceau, mix).astype(np.float64)

    def test_au_neutre_la_chaine_ne_touche_a_rien(self):
        audio = mixer.AudioMaster()
        self.assertTrue(audio.neutral())
        self.assertEqual(mixer.Master().audio, audio)
        self.assertEqual(set(mixer.MODULES), {"clean", "eq", "dyn", "warmth",
                                              "width", "level"})
        champs = {nom for noms in mixer.MODULES.values() for nom in noms}
        self.assertEqual(champs, set(audio.__dataclass_fields__))
        # Le son d'aujourd'hui : la somme, rien d'autre (sortie éteinte).
        morceau = pistes()
        attendu = somme(morceau)
        rendu = self._rendu(morceau, net())
        self.assertLess(float(np.max(np.abs(
            rendu[:attendu.shape[0]] - attendu))), 1e-6)

    def test_chaque_module_est_son_bloc(self):
        """Allumé seul, à un niveau où le limiteur n'a rien à faire, chaque
        module rend ce que rend son bloc."""
        morceau = {1: sinus(50.0, 1.0, 0.05, droite=-1.0) + sinus(
            700.0, 1.0, 0.05), 2: sinus(6000.0, 1.0, 0.03)}
        entree = somme(morceau).T
        cas = (
            ({"clean_hpf": 80.0}, lambda x: mixdsp.clean_block(
                x, 80.0, mixdsp.clean_state())),
            ({"mono_below": 120.0}, lambda x: mixdsp.mono_bass_block(
                x, 120.0, mixdsp.mono_bass_state())),
            ({"eq_low": 3.0, "eq_high": -4.0, "eq_lowmid": 2.0},
             lambda x: mixdsp.filter_block(x, mixdsp.eq4(3.0, 2.0, 0.0,
                                                         -4.0),
                                           mixdsp.new_state(4))),
            ({"warmth": 0.5}, lambda x: mixdsp.warmth_block(x, 0.5)),
            ({"width": 0.4}, lambda x: mixdsp.width_block(
                x, 0.4, mixdsp.width_state())),
        )
        for reglages, bloc in cas:
            mix = net()
            for nom, valeur in reglages.items():
                setattr(mix.master.audio, nom, valeur)
            self.assertFalse(mix.master.audio.neutral())
            attendu = bloc(entree).T
            rendu = self._rendu(morceau, mix)[:attendu.shape[0]]
            self.assertLess(float(np.max(np.abs(rendu - attendu))), 1e-6,
                            msg=str(reglages))

    def test_la_dynamique_resserre_sa_bande(self):
        """Le bouton du médium resserre le médium : un médium qui monte et
        descend de 18 dB en sort plus égal ; le grave n'en bouge pas."""
        t = np.arange(4 * SR) / SR
        enveloppe = np.where((t % 1.0) < 0.5, 0.3, 0.035)
        medium = (enveloppe * np.sin(2 * math.pi * 1000.0 * t))
        grave = 0.1 * np.sin(2 * math.pi * 60.0 * t)
        morceau = {1: np.stack([medium, medium], axis=1).astype(np.float32),
                   2: np.stack([grave, grave], axis=1).astype(np.float32)}

        def ecart(rendu):
            fort = niveau_db(rendu[int(2.1 * SR):int(2.4 * SR)])
            doux = niveau_db(rendu[int(2.6 * SR):int(2.9 * SR)])
            return fort - doux

        avant = ecart(self._rendu({1: morceau[1]}, net()))
        mix = net()
        mix.master.audio.dyn_mid = 1.0
        apres = ecart(self._rendu({1: morceau[1]}, mix))
        self.assertLess(apres, avant - 3.0)
        # Le grave seul ne passe pas le seuil de sa bande : à peine touché.
        seul = self._rendu({2: morceau[2]}, mix)
        self.assertAlmostEqual(niveau_db(seul[SR:3 * SR]),
                               niveau_db(morceau[2][SR:3 * SR]), delta=0.3)

    def test_les_vumetres_disent_ce_que_retient_chaque_etage(self):
        """En écoute, ce que retiennent la dynamique de chaque bande, la colle
        et le limiteur se lit tranche par tranche — c'est ce que montre
        l'écran ; au neutre, rien."""
        morceau = {1: bruit_rose(3.0, 0.5, graine=8)}
        moteur = mixer.Engine()
        moteur.load(morceau, 3 * SR, False, 120.0)
        moteur.set_mix(net())
        tout_lire(moteur, 4096)
        neutre = moteur.meters(at=SR)
        self.assertEqual((neutre.bands, neutre.glue), ((0.0, 0.0, 0.0), 0.0))
        mix = net()
        mix.master.audio = mixer.AudioMaster(dyn_mid=1.0, glue=1.0,
                                             drive=18.0)
        moteur = mixer.Engine()
        moteur.load(morceau, 3 * SR, False, 120.0)
        moteur.set_mix(mix)
        tout_lire(moteur, 4096)
        serre = moteur.meters(at=2 * SR)
        self.assertGreater(serre.bands[1], 0.5)
        self.assertGreater(serre.glue, 0.5)
        self.assertGreater(serre.limiter, 0.5)

    def test_l_ecoute_deluge_est_la_sortie_de_la_machine(self):
        morceau = pistes()
        mix = mixer.Mix()
        mix.master.machine = False          # la couleur du fichier : nette
        mix.master.audio.eq_high = 6.0
        mix.master.audio.glue = 0.8
        mix.master.audio.drive = 9.0
        moteur = mixer.Engine()
        moteur.load(morceau, SR, False, 120.0)
        moteur.set_mix(mix)
        moteur.set_listen("deluge")
        # Retardée comme la chaîne du fichier (le limiteur anticipe).
        lu = tout_lire(moteur, 4096).astype(np.float64)[
            mixdsp.Limiter.LOOKAHEAD:]
        attendu = dsp.output_stage(somme(morceau).T / dsp.OUTPUT_GAIN).T
        complets = attendu.shape[0] // dsp.BLOCK * dsp.BLOCK
        self.assertLess(float(np.max(np.abs(
            lu[:complets] - attendu[:complets]))), 1e-6)
        # Un export, lui, est toujours le fichier.
        self.assertFalse(np.allclose(self._rendu(morceau, mix)[:complets],
                                     attendu[:complets], atol=1e-3))
        with self.assertRaises(ValueError):
            moteur.set_listen("autre")
        # Trop fort, la machine écrête à la pleine échelle — et la crête se
        # lit avant, pour que la saturation se voie.
        fort = {1: sinus(100.0, 1.0, 1.0), 2: sinus(100.0, 1.0, 1.0)}
        moteur = mixer.Engine()
        moteur.load(fort, SR, False, 120.0)
        moteur.set_mix(net())
        moteur.set_listen("deluge")
        lu = tout_lire(moteur, 4096)
        self.assertLessEqual(float(np.max(np.abs(lu))), 1.0)
        self.assertGreater(moteur.meters(at=SR // 2).master_peak, 0.0)

    def test_les_controles_ne_sont_que_pour_l_oreille(self):
        morceau = {1: sinus(500.0, 1.0, 0.1, droite=0.2)}
        moteur = mixer.Engine()
        moteur.load(morceau, SR, False, 120.0)
        moteur.set_mix(net())
        moteur.set_check("mono")
        lu = tout_lire(moteur, 4096)
        self.assertLess(float(np.max(np.abs(lu[:, 0] - lu[:, 1]))), 1e-7)
        # Le petit haut-parleur : rien sous 150 Hz.
        grave = {1: sinus(50.0, 1.0, 0.1)}
        moteur = mixer.Engine()
        moteur.load(grave, SR, False, 120.0)
        moteur.set_mix(net())
        moteur.set_check("phone")
        lu = tout_lire(moteur, 4096)
        self.assertLess(niveau_db(lu[SR // 2:]),
                        niveau_db(grave[1][SR // 2:]) - 12.0)
        # L'export ne les connaît pas.
        self.assertFalse(np.allclose(self._rendu(morceau, net())[:, 0],
                                     self._rendu(morceau, net())[:, 1]))
        with self.assertRaises(ValueError):
            moteur.set_check("radio")

    def test_une_ecoute_de_controle_vaut_des_le_premier_bloc(self):
        """Choisie avant que le son parte, l'écoute de contrôle vaut dès sa
        première tranche : rien d'où fondre — le grave n'arrive pas, le
        temps d'un fondu, par un petit haut-parleur qui ne le passe pas."""
        grave = {1: sinus(50.0, 1.0, 0.1)}
        moteur = mixer.Engine()
        moteur.load(grave, SR, False, 120.0)
        moteur.set_mix(net())
        moteur.set_check("phone")
        debut = moteur.read(mixer.Engine.BLOCK)[mixdsp.Limiter.LOOKAHEAD:]
        self.assertLess(niveau_db(debut),
                        niveau_db(grave[1][:mixer.Engine.BLOCK]) - 12.0)

    def test_le_rattrapage_baisse_avant(self):
        morceau = {1: sinus(500.0, 2.0, 0.1)}
        moteur = mixer.Engine()
        moteur.load(morceau, 2 * SR, False, 120.0)
        moteur.set_mix(net())
        moteur.set_match(-3.0)
        lu = tout_lire(moteur, 4096)
        fenetre = slice(SR // 2, int(1.5 * SR))
        self.assertAlmostEqual(niveau_db(lu[fenetre]),
                               niveau_db(morceau[1][fenetre]) - 3.0,
                               delta=0.05)

    def test_un_changement_d_egaliseur_ne_fait_pas_de_clic(self):
        morceau = {1: sinus(200.0, 2.0, 0.2)}
        moteur = mixer.Engine()
        moteur.load(morceau, 2 * SR, False, 120.0)
        mix = net()
        moteur.set_mix(mix)
        debut = moteur.read(4 * mixer.Engine.BLOCK)
        mix.master.audio.eq_low = -12.0
        mix.master.audio.dyn_low = 1.0
        mix.master.audio.warmth = 1.0
        moteur.set_mix(mix)
        suite = moteur.read(4 * mixer.Engine.BLOCK)
        son = np.concatenate([debut, suite])[:, 0].astype(np.float64)
        pas = 0.2 * 2 * math.pi * 200.0 / SR
        self.assertLess(float(np.max(np.abs(np.diff(son)))), 1.6 * pas)

    def test_un_egaliseur_qui_change_de_reglage_glisse(self):
        """D'un réglage à un autre, le filtre garde sa mémoire : changer ses
        coefficients d'un coup ferait un coude dans l'onde (mesuré : une
        courbure quatorze fois celle du son) — la tranche fond de l'ancien
        réglage au nouveau."""
        morceau = {1: sinus(200.0, 2.0, 0.2)}
        moteur = mixer.Engine()
        moteur.load(morceau, 2 * SR, False, 120.0)
        mix = net()
        mix.master.audio.eq_low = 12.0
        moteur.set_mix(mix)
        debut = moteur.read(4 * mixer.Engine.BLOCK)
        mix.master.audio.eq_low = -12.0
        moteur.set_mix(mix)
        suite = moteur.read(4 * mixer.Engine.BLOCK)
        son = np.concatenate([debut, suite])[:, 0].astype(np.float64)
        # La première tranche, où le son commence, a son propre coude.
        bloc = mixer.Engine.BLOCK
        courbure = np.abs(np.diff(son, 2))[bloc:]
        tenue = float(courbure[:3 * bloc - 2].max())
        self.assertLess(float(courbure.max()), 1.5 * tenue)

    def test_chaque_reglage_de_la_chaine_glisse(self):
        """Passer d'une chaîne à une autre — [Avec], [Tel quel] — ne fait
        ni clic ni bosse : la sortie fond de l'ancienne chaîne à la nouvelle
        sur une tranche, à l'heure du limiteur. Un niveau poussé, un
        passe-haut, un grave mono, une colle, une largeur, un bouton de
        bande qui changeaient d'un coup coudaient l'onde ; un plafond neuf
        refaisait le limiteur — 5 ms de silence (relecture finale)."""
        morceau = {1: sinus(200.0, 4.0, 0.2, droite=0.5)}
        bascules = (("drive", 0.0, 6.0), ("ceiling", -1.0, -3.0),
                    ("clean_hpf", 0.0, 25.0), ("mono_below", 0.0, 120.0),
                    ("glue", 0.0, 0.6), ("glue", 0.2, 0.6),
                    ("width", 1.0, 1.5), ("dyn_mid", 0.5, 1.0))
        for champ, avant, apres in bascules:
            with self.subTest(champ=champ, avant=avant, apres=apres):
                moteur = mixer.Engine()
                moteur.load(morceau, 4 * SR, False, 120.0)
                mix = net()
                setattr(mix.master.audio, champ, avant)
                moteur.set_mix(mix)

                def changer(m, mix=mix, champ=champ, apres=apres):
                    setattr(mix.master.audio, champ, apres)
                    m.set_mix(mix)

                pire, tenue = courbure_de_bascule(moteur, changer)
                self.assertLess(pire, 1.5 * tenue)

    def test_l_ecoute_deluge_est_a_l_heure_du_fichier(self):
        """La sortie de la machine attend le limiteur de la chaîne : passer
        de « fichier » à « deluge » ne décale pas le son de 5 ms. Chaîne au
        neutre et limiteur au repos, les deux écoutes rendent le même
        son."""
        morceau = {1: sinus(200.0, 1.0, 0.1, droite=0.5)}
        sons = {}
        for ecoute in mixer.LISTEN_MODES:
            moteur = mixer.Engine()
            moteur.load(morceau, SR, False, 120.0)
            moteur.set_mix(mixer.Mix())
            moteur.set_listen(ecoute)
            sons[ecoute] = moteur.read(8 * mixer.Engine.BLOCK)
        np.testing.assert_allclose(sons["deluge"], sons["fichier"],
                                   atol=1e-6)

    def test_les_ecoutes_basculent_sans_clic(self):
        """De la chaîne du fichier à la sortie de la machine et retour,
        d'une écoute de contrôle à l'autre, du fichier qui part de la
        machine à celui qui part du mélange net : chaque bascule fond sur
        une tranche. La chaîne tourne aussi à l'écoute « deluge » — elle ne
        rejoue pas, au retour, 5 ms d'un son d'avant."""
        morceau = {1: sinus(200.0, 4.0, 0.2, droite=0.5)}
        mix = mixer.Mix()
        mix.master.audio.glue = 0.3
        mix.master.audio.drive = 3.0
        cas = {
            "écoute": (lambda m: m.set_listen("deluge"),
                       lambda m: m.set_listen("fichier")),
            "contrôle": (lambda m: m.set_check("phone"),
                         lambda m: m.set_check("mono"),
                         lambda m: m.set_check(None)),
        }
        for nom, changements in cas.items():
            with self.subTest(nom):
                moteur = mixer.Engine()
                moteur.load(morceau, 4 * SR, False, 120.0)
                moteur.set_mix(mix)
                pire, tenue = courbure_de_bascule(moteur, *changements)
                self.assertLess(pire, 1.5 * tenue)
        with self.subTest("source"):
            moteur = mixer.Engine()
            moteur.load(morceau, 4 * SR, False, 120.0)
            source = copy.deepcopy(mix)
            moteur.set_mix(source)

            def nette(m):
                source.master.machine = False
                m.set_mix(source)

            pire, tenue = courbure_de_bascule(moteur, nette)
            self.assertLess(pire, 1.5 * tenue)

    def test_l_ecoute_se_regle_d_un_seul_coup(self):
        """Le mixage, ce qui s'entend, l'écoute, le contrôle et le niveau
        égal passent ensemble, sous un seul verrou : aucune tranche ne se
        calcule avec la moitié des réglages (relecture finale)."""
        moteur = mixer.Engine()
        mix = net()
        mix.master.audio.glue = 0.2
        moteur.set_listening(mix, audible={1}, source=1, listen="deluge",
                             check="mono", match=-3.0)
        self.assertEqual(moteur._mix, mix)
        self.assertIsNot(moteur._mix, mix)
        self.assertEqual((moteur._audible, moteur._source, moteur._listen,
                          moteur._check, moteur._match_db),
                         ({1}, 1, "deluge", "mono", -3.0))
        with self.assertRaises(ValueError):
            moteur.set_listening(mix, listen="radio")

    def test_une_section_se_regle_contre_le_morceau_entier(self):
        """La colle et la dynamique posent leurs seuils sous le niveau fort
        du mélange : celui de ce qui est chargé — une section, en boucle —,
        ou celui du morceau entier qu'on lui donne (``set_refs``, la mesure
        du morceau). Avec lui, la section sonne comme dans l'export."""
        calme = sinus(200.0, 3.0, 0.05)
        fort = sinus(200.0, 3.0, 0.4)
        entier = {1: np.concatenate([calme, fort])}
        section = {1: calme}
        mix = net()
        mix.master.audio.glue = 0.8
        mix.master.audio.dyn_low = 1.0
        mesure = mixer.measure_song(entier, mix, 120.0)
        self.assertAlmostEqual(mesure.refs[1],
                               mixer.reference_level(entier[1]), places=6)
        export = mixer.bounce(entier, mix)[:3 * SR]
        fenetre = slice(SR, 3 * SR - 4096)
        attendu = niveau_db(export[fenetre])
        for refs, ecart in ((None, False), (mesure.refs, True)):
            moteur = mixer.Engine()
            moteur.load(section, 3 * SR, False, 120.0)
            moteur.set_mix(mix)
            moteur.set_refs(refs)
            lu = tout_lire(moteur, 4096)[mixdsp.Limiter.LOOKAHEAD:]
            niveau = niveau_db(lu[fenetre])
            if ecart:
                self.assertAlmostEqual(niveau, attendu, delta=0.1)
            else:
                self.assertGreater(abs(niveau - attendu), 1.0)

    def test_le_niveau_vise_pousse_le_fichier(self):
        morceau = {1: bruit(4.0, 0.02, graine=6)}
        mix = net()
        pousse = mixer.reach_target(morceau, mix, 120.0, -14.0)
        self.assertIsNotNone(pousse)
        self.assertGreater(pousse, 0.0)
        mix.master.audio.drive = pousse
        mesure = mixer.measure_song(morceau, mix, 120.0)
        self.assertAlmostEqual(mesure.integrated, -14.0, delta=0.5)

    def test_le_ton_d_avant_est_une_bascule_de_l_egaliseur(self):
        """La bascule de la sortie d'avant : deux plateaux à 250 Hz et
        4 kHz, ∓3·t et ±3·t — exactement."""
        bascule = mixer.AudioMaster().tilted(0.5)
        self.assertEqual((bascule.eq_low, bascule.eq_high,
                          bascule.eq_low_hz, bascule.eq_high_hz),
                         (-1.5, 1.5, 250.0, 4000.0))
        coefs = mixdsp.eq4(bascule.eq_low, 0.0, 0.0, bascule.eq_high,
                           bascule.eq_low_hz, high_hz=bascule.eq_high_hz)
        self.assertEqual(coefs[[0, 3]].tolist(), mixdsp.tilt(0.5).tolist())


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
        mix.strips[1] = mixer.Strip(gain=-3.0)
        mix.strips[2] = mixer.Strip(pan=-0.5)
        mix.master = mixer.Master(gain=3.0, audio=mixer.AudioMaster(
            glue=0.3, drive=14.0))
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
        self.assertLessEqual(mesure.true_peak, mix.master.audio.ceiling + 0.05)
        # Sans rien pousser, il ne retient rien.
        mix.master.audio.drive = 0.0
        mix.master.gain = -12.0
        self.assertEqual(mixer.measure_song(morceau, mix, 120.0).limiter, 0.0)

    def test_le_morceau_masterise_est_celui_du_moteur(self):
        """Le fichier fini se fait en un passage : le son que le moteur
        rend d'un seul tenant (``bounce``), et la mesure qu'on en annonce
        (``measure_song``) — la même, au chiffre près."""
        morceau = {1: sinus(80.0, 4.0), 2: bruit(4.0, 0.05, graine=4)}
        mix = mixer.Mix()
        mix.strips[1] = mixer.Strip(gain=-3.0)
        mix.strips[2] = mixer.Strip(pan=0.4)
        mix.master = mixer.Master(gain=-6.0, audio=mixer.AudioMaster(
            glue=0.3, drive=4.0))
        rendu = mixer.bounce(morceau, mix, bpm=120.0, source=1)
        audio, mesure = mixer.master_song(morceau, mix, 120.0, source=1)
        self.assertEqual(audio.dtype, np.float32)
        self.assertEqual(audio.shape, rendu.shape)
        self.assertTrue(np.array_equal(audio, rendu))
        # L'export ne mesure pas l'entrée de la chaîne, que rien ne lit
        # (relecture finale : deux secondes de plus sur son brouillon).
        self.assertIsNone(mesure.input)
        self.assertEqual(mesure, mixer.measure_song(morceau, mix, 120.0,
                                                    source=1, inputs=False))
        self.assertAlmostEqual(mesure.seconds, audio.shape[0] / SR, places=6)
        # Les pistes écartées n'y sont pas : le morceau sonne moins fort.
        seule, sa_mesure = mixer.master_song(morceau, mix, 120.0, audible={2},
                                             source=1)
        self.assertLess(sa_mesure.integrated, mesure.integrated - 0.5)
        self.assertTrue(np.array_equal(
            seule, mixer.bounce(morceau, mix, bpm=120.0, audible={2},
                                source=1)))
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
        mix.master = mixer.Master(gain=3.0,
                                  audio=mixer.AudioMaster(drive=14.0))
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
            regle.master.audio.drive = niveau
            mesure = mixer.measure_song(morceau, regle, 120.0)
            self.assertAlmostEqual(mesure.integrated, cible, delta=marge,
                                   msg="cible %g, niveau %g" % (cible,
                                                                niveau))
            self.assertLessEqual(mesure.true_peak, mix.master.audio.ceiling + 0.05)
        # La console qu'on lui donne n'est pas touchée.
        self.assertEqual(mix.master.audio.drive, 0.0)
        # Un petit écart se rattrape aussi : la cible se vise au dixième.
        self.assertAlmostEqual(
            mixer.reach_target(morceau, mix, 120.0, depart + 0.6), 0.6,
            delta=0.15)
        # On repart du niveau déjà poussé, pas de zéro.
        mix.master.audio.drive = 6.0
        self.assertAlmostEqual(
            mixer.reach_target(morceau, mix, 120.0, depart), 0.0, delta=0.2)
        mix.master.audio.drive = 0.0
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
        pousse.master.audio.drive = 6.0
        with mock.patch.object(mixer, "measure_song",
                               wraps=mixer.measure_song) as mesures:
            self.assertAlmostEqual(
                mixer.reach_target(morceau, pousse, 120.0, depart), 0.0,
                delta=0.2)
            self.assertEqual(mesures.call_count, 2)
        # Rien ne sonne : le niveau reste où il est, en une mesure.
        mix = net()
        mix.master.audio.drive = 2.5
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


def parts_fourier(son) -> dict:
    """Les parts d'énergie exactes d'un son ``(n, 2)``, par la transformée
    de Fourier du son entier (Parseval : chaque raie hors 0 Hz et Nyquist
    compte deux fois) — ce que la mesure au fil du son doit retrouver, en
    pour-cent : le continu (sous 5 Hz) et l'infra-grave (5 à 30 Hz) du son
    entier, la part du côté sous 120 Hz et au-dessus."""
    x = np.asarray(son, dtype=np.float64)
    m, s = (x[:, 0] + x[:, 1]) / 2.0, (x[:, 0] - x[:, 1]) / 2.0
    f = np.fft.rfftfreq(m.size, 1.0 / SR)
    poids = np.full(f.size, 2.0)
    poids[0] = 1.0
    if m.size % 2 == 0:
        poids[-1] = 1.0
    pm = np.abs(np.fft.rfft(m)) ** 2 * poids
    ps = np.abs(np.fft.rfft(s)) ** 2 * poids
    total = pm.sum() + ps.sum()
    continu, bas = f < 5.0, f < 120.0
    infra = (f < 30.0) & ~continu
    return {"dc": 100.0 * (pm[continu].sum() + ps[continu].sum()) / total,
            "infra": 100.0 * (pm[infra].sum() + ps[infra].sum()) / total,
            "low_side": 100.0 * ps[bas].sum()
            / max(pm[bas].sum() + ps[bas].sum(), 1e-30),
            "side": 100.0 * ps[~bas].sum()
            / max(pm[~bas].sum() + ps[~bas].sum(), 1e-30)}


def constante(valeur: float, secondes: float) -> np.ndarray:
    """Une piste qui ne bouge pas : du continu pur."""
    return np.full((int(secondes * SR), 2), valeur, dtype=np.float32)


class TestCeQueLaChaineMesure(unittest.TestCase):
    """L'entrée du master du fichier — la sortie du Deluge, ou le mélange
    net —, mesurée au fil du son (partie D) : ce que l'assistant lit pour
    proposer chaque module."""

    def test_le_continu_et_l_infra_grave(self):
        morceau = {1: constante(0.1, 8.0), 2: sinus(15.0, 8.0, 0.05),
                   3: sinus(1000.0, 8.0, 0.1)}
        entree = mixer.measure_song(morceau, net(), 120.0).input
        self.assertIsInstance(entree, mixer.InputMeasure)
        attendu = parts_fourier(somme(morceau))
        self.assertGreater(attendu["dc"], 50.0)
        self.assertAlmostEqual(entree.dc, attendu["dc"], delta=1.0)
        self.assertAlmostEqual(entree.infra, attendu["infra"], delta=1.0)
        # Un son propre n'en a pas.
        propre = mixer.measure_song({1: sinus(1000.0, 8.0, 0.1)}, net(),
                                    120.0).input
        self.assertLess(propre.dc, 0.1)
        self.assertLess(propre.infra, 0.1)

    def test_le_grave_stereo(self):
        # Une basse dont la droite joue à l'envers, à moitié : son côté
        # pèse ; le médium est au centre.
        morceau = {1: sinus(60.0, 6.0, 0.2, gauche=1.0, droite=-0.5),
                   2: sinus(1000.0, 6.0, 0.1)}
        entree = mixer.measure_song(morceau, net(), 120.0).input
        attendu = parts_fourier(somme(morceau))
        self.assertGreater(attendu["low_side"], 50.0)
        self.assertAlmostEqual(entree.low_side, attendu["low_side"],
                               delta=1.0)
        self.assertLess(entree.side, 1.0)
        # Une basse au centre, un aigu et un bas-médium (160 Hz, au-dessus de
        # la coupure) tout à gauche : le côté est en haut.
        large = {1: sinus(80.0, 6.0, 0.1),
                 2: sinus(3000.0, 6.0, 0.1, gauche=1.0, droite=0.0),
                 3: sinus(160.0, 6.0, 0.05, gauche=1.0, droite=0.0)}
        entree = mixer.measure_song(large, net(), 120.0).input
        attendu = parts_fourier(somme(large))
        self.assertAlmostEqual(entree.side, attendu["side"], delta=1.0)
        self.assertLess(entree.low_side, 1.0)
        x = somme(large)
        correlation = float(np.sum(x[:, 0] * x[:, 1]) / math.sqrt(
            float(np.sum(x[:, 0] ** 2) * np.sum(x[:, 1] ** 2))))
        self.assertAlmostEqual(entree.corr, correlation, delta=0.01)
        # Le mono est corrélé à 1 ; le silence aussi, rien n'y diffère.
        self.assertAlmostEqual(mixer.measure_song(
            {1: sinus(440.0, 2.0)}, net(), 120.0).input.corr, 1.0, places=6)
        self.assertEqual(mixer.measure_song({}, net(), 120.0).input.corr, 1.0)

    def test_les_trois_bandes_et_leur_plage(self):
        """Le grave tenu, le médium qui alterne toutes les 800 ms entre fort
        et 20 dB plus bas, l'aigu tenu avec un seul éclat de 400 ms, 20 dB
        au-dessus : seule la plage du médium s'ouvre ; le niveau fort de
        chaque bande est celui de son sinus — un éclat seul ne le fait
        pas."""
        n = 8 * SR
        t = np.arange(n) / SR
        porte = np.where((np.arange(n) // int(0.8 * SR)) % 2 == 0, 1.0, 0.1)
        medium = (0.1 * porte * np.sin(2 * math.pi * 1000.0 * t)
                  ).astype(np.float32)
        eclat = np.where((t >= 4.0) & (t < 4.4), 10.0, 1.0)
        aigu = (0.02 * eclat * np.sin(2 * math.pi * 8000.0 * t)
                ).astype(np.float32)
        morceau = {1: sinus(80.0, 8.0, 0.1),
                   2: np.stack([medium, medium], axis=1),
                   3: np.stack([aigu, aigu], axis=1)}
        entree = mixer.measure_song(morceau, net(), 120.0).input
        bas, milieu, haut = entree.ranges
        self.assertLess(bas, 0.5)
        self.assertAlmostEqual(milieu, 20.0, delta=1.0)
        self.assertLess(haut, 1.5)
        for rang, (amplitude, marge) in enumerate(((0.1, 0.5), (0.1, 0.5),
                                                  (0.02, 1.5))):
            self.assertAlmostEqual(entree.bands[rang], 20.0 * math.log10(
                amplitude / math.sqrt(2.0)), delta=marge)
        # Deux secondes de silence au bout ne font pas une plage.
        suivi = {1: np.concatenate([sinus(80.0, 4.0, 0.1),
                                    np.zeros((2 * SR, 2), np.float32)])}
        self.assertLess(mixer.measure_song(suivi, net(), 120.0)
                        .input.ranges[0], 0.5)
        # Deux fenêtres seulement, l'une 20 dB sous l'autre : trop peu pour
        # une plage.
        court = {1: np.concatenate([sinus(80.0, 0.4, 0.1),
                                    sinus(80.0, 0.4, 0.01)])}
        self.assertEqual(mixer.measure_song(court, net(), 120.0)
                         .input.ranges[0], 0.0)
        # Le silence : rien de fort, aucune plage.
        rien = mixer.measure_song({}, net(), 120.0).input
        self.assertEqual(rien.bands, (mixer.FLOOR,) * 3)
        self.assertEqual(rien.ranges, (0.0, 0.0, 0.0))

    def test_le_niveau_par_section(self):
        """Deux sections de six secondes, la seconde 12 dB plus fort : le
        niveau court moyen de chacune, à l'entrée et à la sortie."""
        morceau = {1: np.concatenate([sinus(1000.0, 6.0, 0.05),
                                      sinus(1000.0, 6.0, 0.2)])}
        mesure = mixer.measure_song(morceau, net(), 120.0,
                                    sections=[0, 6 * SR])
        calme, fort = mesure.input.sections
        # Un sinus de 1 kHz sur les deux voies : 20·log de son amplitude.
        self.assertAlmostEqual(calme, 20.0 * math.log10(0.05), delta=0.2)
        self.assertAlmostEqual(fort, 20.0 * math.log10(0.2), delta=0.2)
        self.assertEqual(len(mesure.sections), 2)
        for sortie, entree in zip(mesure.sections, mesure.input.sections):
            self.assertAlmostEqual(sortie, entree, delta=0.1)
        # Une section d'une seconde se lit d'une seule fenêtre ; une de moins
        # de 400 ms n'a pas de niveau.
        courtes = mixer.measure_song(morceau, net(), 120.0,
                                     sections=[0, SR, 12 * SR - 2000])
        self.assertAlmostEqual(courtes.input.sections[0],
                               20.0 * math.log10(0.05), delta=0.2)
        self.assertEqual(courtes.input.sections[2], float("-inf"))
        # Sans sections, rien.
        self.assertEqual(mixer.measure_song(morceau, net(), 120.0)
                         .input.sections, ())

    def test_la_mesure_d_entree_ne_depend_pas_de_la_chaine(self):
        morceau = {1: bruit_rose(6.0, 0.3, graine=7),
                   2: sinus(60.0, 6.0, 0.2, gauche=1.0, droite=0.6)}
        regle = net()
        regle.master.audio = mixer.AudioMaster(
            clean_hpf=30.0, mono_below=120.0, eq_low=4.0, eq_high=-3.0,
            dyn_low=0.6, dyn_mid=0.4, glue=0.5, warmth=0.5, width=1.4,
            drive=6.0)
        nue = mixer.measure_song(morceau, net(), 120.0, sections=[0, 3 * SR])
        reglee = mixer.measure_song(morceau, regle, 120.0,
                                    sections=[0, 3 * SR])
        self.assertEqual(nue.input, reglee.input)
        self.assertGreater(abs(reglee.integrated - nue.integrated), 0.5)

    def test_la_crete_de_la_machine(self):
        """La crête de la sortie du Deluge, avant l'écrêtage de sa
        conversion — la même, que le fichier parte d'elle ou du mélange net :
        le point « la sortie » du guide juge la machine, pas la couleur du
        fichier."""
        morceau = {1: sinus(200.0, 3.0, 0.9), 2: sinus(300.0, 3.0, 0.9)}
        machine = mixer.Mix()
        a = mixer.measure_song(morceau, machine, 120.0).input
        b = mixer.measure_song(morceau, net(), 120.0).input
        self.assertGreater(a.machine_peak, 3.0)
        self.assertAlmostEqual(a.machine_peak, b.machine_peak, places=6)
        # Avec la marge de 12 dB, elle ne sature plus.
        machine.master.gain = -12.0
        self.assertLess(mixer.measure_song(morceau, machine, 120.0)
                        .input.machine_peak, -6.0)
        # Une référence n'a pas d'entrée.
        self.assertIsNone(mixer.SongMeasure().input)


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
        # (Le moteur n'a plus que le niveau et la place : la tranche se
        # place, la sortie s'ouvre.)
        for uid in pistes:
            self.assertNotEqual(mix.strips[uid].pan, 0.0)
        self.assertIn(reglages.get("source"), pistes)
        self.assertTrue(mix.master.machine)
        self.assertNotEqual(mix.master.audio.eq_high, mix.master.audio.eq_low)
        self.assertGreater(mix.master.audio.glue, 0.0)
        self.assertNotEqual(mix.master.audio.width, 1.0)
        self.assertGreater(mix.master.audio.drive, 0.0)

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
