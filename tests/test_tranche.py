# -*- coding: utf-8 -*-
"""Tests de la tranche qui règle la machine (:mod:`delugeapp.core.strip`).

Chaque bouton de la console est un réglage de l'instrument du Deluge : la
tranche porte la valeur **voulue**, au cran de la machine, ou rien — « tel
que le son le porte ». Une même fonction pose ces valeurs sur une copie du
son ou du kit, pour l'écoute comme pour l'écriture.

Sans carte ni Qt.

    python -m unittest tests.test_tranche -v
"""

from __future__ import annotations

import copy
import unittest
from pathlib import Path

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

import numpy as np                                           # noqa: E402

from delugeapp.core import (atelier, mixanalysis, mixer,     # noqa: E402
                            strip)
from delugeapp.core.fixedpoint import INT32_MIN, from_display  # noqa: E402
from delugeapp.core.model import (Kit, KitRow, PatchCable,   # noqa: E402
                                  SynthPreset, param_of_destination)


def _son():
    return SynthPreset.new("TRANCHE").sound


def _kit(*noms):
    rows = [KitRow(name=nom, sound=SynthPreset.new(nom).sound)
            for nom in (noms or ("KICK", "SNARE"))]
    return Kit(name="K", rows=rows, params={"volume": 0x3504F334})


def _pompe(son):
    """Le câble de pompe d'un son, ou rien."""
    return next((c for c in son.patch_cables
                 if c.source in ("compressor", "sidechain")
                 and param_of_destination(c.destination)
                 == "volumePostReverbSend"), None)


class TestLaTrancheEtLaMachine(unittest.TestCase):

    def test_une_tranche_neuve_ne_veut_rien(self):
        reglages = mixer.DelugeStrip()
        self.assertTrue(reglages.neutral())
        for cle in strip.KEYS + strip.ADVANCED:
            self.assertIsNone(getattr(reglages, cle), cle)
        self.assertEqual(mixer.Strip().deluge, mixer.DelugeStrip())
        self.assertEqual(strip.KEYS, ("hpf", "bass", "treble", "comp",
                                      "duck", "reverb", "echo"))
        reglages.hpf = 12
        self.assertFalse(reglages.neutral())
        self.assertNotEqual(mixer.Strip(deluge=reglages), mixer.Strip())

    def test_au_neutre_la_copie_est_le_son(self):
        son, kit = _son(), _kit()
        copie = strip.applied(son, mixer.DelugeStrip())
        self.assertEqual(copie, son)
        self.assertIsNot(copie, son)
        copie.set_param("volume", 0)
        self.assertNotEqual(copie, son, "la copie est indépendante")
        k = strip.applied(kit, mixer.DelugeStrip())
        self.assertEqual(k.params, kit.params)
        self.assertEqual(k.compressor, kit.compressor)
        k.params["pan"] = 5
        self.assertNotIn("pan", kit.params)

    def test_ce_que_le_son_porte(self):
        son = _son()
        son.set_param("hpfFrequency", from_display(17))
        son.set_param("reverbAmount", from_display(9))
        son.set_param("delayFeedback", from_display(21))
        son.set_param("bass", from_display(-4, bipolar=True))
        self.assertEqual(strip.carried(son, "hpf"), 17)
        self.assertEqual(strip.carried(son, "reverb"), 9)
        self.assertEqual(strip.carried(son, "echo"), 21)
        self.assertEqual(strip.carried(son, "bass"), -4)
        self.assertEqual(strip.carried(son, "treble"), 0)
        self.assertEqual(strip.carried(son, "comp"), 0)
        self.assertEqual(strip.carried(son, "duck"), 0)
        # La tranche qui ne dit rien montre ce que le son porte ; celle qui
        # veut, ce qu'elle veut.
        reglages = mixer.DelugeStrip(reverb=30)
        self.assertEqual(strip.shown(son, reglages, "reverb"), 30)
        self.assertEqual(strip.shown(son, reglages, "hpf"), 17)

    def test_ce_qu_un_kit_porte_par_defaut(self):
        """Un kit dont le fichier ne dit rien : les défauts du firmware."""
        kit = _kit()
        self.assertEqual([strip.carried(kit, cle) for cle in strip.KEYS],
                         [0, 0, 0, 0, 0, 0, 0])
        kit.params["hpfFrequency"] = from_display(8)
        kit.params["sidechainCompressorVolume"] = from_display(25)
        self.assertEqual(strip.carried(kit, "hpf"), 8)
        self.assertEqual(strip.carried(kit, "duck"), 25)

    def test_chaque_reglage_se_pose_sur_un_synthe(self):
        son = _son()
        voulu = mixer.DelugeStrip(hpf=12, bass=-6, treble=4, comp=40,
                                  duck=20, reverb=8, echo=15)
        regle = strip.applied(son, voulu)
        self.assertEqual(regle.display("hpfFrequency"), 12)
        self.assertEqual(regle.display("bass"), -6)
        self.assertEqual(regle.display("treble"), 4)
        self.assertEqual(regle.display("reverbAmount"), 8)
        self.assertEqual(regle.display("delayFeedback"), 15)
        # Le seuil : le cran « demi-précision » de la machine.
        self.assertEqual(regle.param("compressorThreshold"), 1717986900)
        self.assertEqual(regle.compressor["thresh"], 1717986900)
        # La pompe : un câble sidechain → volume, de force positive.
        cable = _pompe(regle)
        self.assertIsNotNone(cable)
        self.assertEqual(cable.source, "compressor")
        self.assertEqual(cable.display(), 20)
        self.assertGreater(cable.amount, 0)
        self.assertIn(cable.polarity, ("", "bipolar"))
        for cle in strip.KEYS:
            self.assertEqual(strip.carried(regle, cle), getattr(voulu, cle),
                             cle)
        # L'original n'a pas bougé.
        self.assertIsNone(_pompe(son))
        self.assertEqual(son.display("hpfFrequency"), 0)

    def test_le_seuil_suit_la_loi_de_la_machine(self):
        son = _son()
        for cran, brut in ((0, 0), (1, 42949672), (25, 1073741812),
                           (50, 2147483647)):
            regle = strip.applied(son, mixer.DelugeStrip(comp=cran))
            self.assertEqual(regle.param("compressorThreshold"), brut, cran)
            self.assertEqual(strip.carried(regle, "comp"), cran)

    def test_la_pompe_regle_puis_retire_son_cable(self):
        son = _son()
        son.patch_cables.append(PatchCable(
            "sidechain", "volumePostReverbSend",
            PatchCable.amount_from_display(35)))
        self.assertEqual(strip.carried(son, "duck"), 35)
        moins = strip.applied(son, mixer.DelugeStrip(duck=10))
        self.assertEqual(len([c for c in moins.patch_cables
                              if c.source in ("compressor", "sidechain")]),
                         1, "le câble du son est réglé, pas doublé")
        self.assertEqual(_pompe(moins).display(), 10)
        self.assertEqual(_pompe(moins).source, "sidechain")
        sans = strip.applied(son, mixer.DelugeStrip(duck=0))
        self.assertIsNone(_pompe(sans))
        self.assertEqual(strip.carried(sans, "duck"), 0)

    def test_un_cable_de_sidechain_vers_ailleurs_n_est_pas_la_pompe(self):
        son = _son()
        son.patch_cables.append(PatchCable(
            "compressor", "lpfFrequency",
            PatchCable.amount_from_display(-30)))
        self.assertEqual(strip.carried(son, "duck"), 0)
        regle = strip.applied(son, mixer.DelugeStrip(duck=10))
        self.assertEqual(
            sorted((c.destination, c.display()) for c in regle.patch_cables
                   if c.source == "compressor"),
            [("lpfFrequency", -30), ("volumePostReverbSend", 10)])

    def test_chaque_reglage_se_pose_sur_un_kit(self):
        kit = _kit()
        voulu = mixer.DelugeStrip(hpf=10, bass=5, treble=-3, comp=30,
                                  duck=25, reverb=12, echo=6)
        regle = strip.applied(kit, voulu)
        self.assertEqual(regle.params["hpfFrequency"], from_display(10))
        self.assertEqual(regle.params["bass"], from_display(5, bipolar=True))
        self.assertEqual(regle.params["treble"],
                         from_display(-3, bipolar=True))
        self.assertEqual(regle.params["reverbAmount"], from_display(12))
        self.assertEqual(regle.params["delayFeedback"], from_display(6))
        self.assertEqual(regle.params["sidechainCompressorVolume"],
                         from_display(25))
        self.assertEqual(regle.params["compressorThreshold"], 1288490175)
        for cle in strip.KEYS:
            self.assertEqual(strip.carried(regle, cle), getattr(voulu, cle),
                             cle)
        self.assertEqual(kit.params, {"volume": 0x3504F334})
        # La pompe d'un kit ramenée à zéro : le réglage quitte le fichier,
        # comme la machine ne l'écrit pas au minimum.
        sans = strip.applied(regle, mixer.DelugeStrip(duck=0))
        self.assertNotIn("sidechainCompressorVolume", sans.params)

    def test_les_reglages_avances(self):
        son, kit = _son(), _kit()
        self.assertEqual(strip.carried(son, "comp_ratio"), 64)
        self.assertEqual(strip.carried(son, "comp_attack"), 5)
        self.assertEqual(strip.carried(son, "comp_release"), 5)
        self.assertEqual(strip.carried(son, "echo_time"), 7)
        self.assertEqual(strip.carried(son, "bass_freq"), 0)
        voulu = mixer.DelugeStrip(comp_ratio=100, comp_attack=20,
                                  comp_release=40, echo_time=5, bass_freq=10,
                                  treble_freq=-5)
        for cible in (son, kit):
            regle = strip.applied(cible, voulu)
            self.assertEqual(regle.compressor["ratio"], 100 << 24)
            self.assertEqual(regle.compressor["attack"], 20 << 24)
            self.assertEqual(regle.compressor["release"], 40 << 24)
            self.assertEqual(regle.delay_sync_level, 5)
            for cle in strip.ADVANCED:
                self.assertEqual(strip.carried(regle, cle),
                                 getattr(voulu, cle), cle)

    def test_ce_qui_change_et_rien_d_autre(self):
        son = _son()
        son.set_param("hpfFrequency", from_display(12))
        voulu = mixer.DelugeStrip(hpf=12, reverb=8, duck=20)
        self.assertEqual(strip.changes(son, voulu),
                         [("duck", 0, 20), ("reverb", 0, 8)])
        self.assertEqual(strip.changes(son, mixer.DelugeStrip()), [])

    def test_ce_qu_un_reglage_veut_dire(self):
        son, kit = _son(), _kit()
        self.assertEqual(strip.describe(son, mixer.DelugeStrip(), "hpf"),
                         "éteint")
        texte = strip.describe(son, mixer.DelugeStrip(hpf=25), "hpf")
        self.assertRegex(texte, r"^≈ \d+ Hz$")
        self.assertEqual(texte, "≈ 805 Hz")
        # L'étage d'un kit a la course d'un son (± 8 octaves).
        self.assertEqual(
            strip.describe(kit, mixer.DelugeStrip(hpf=25), "hpf"),
            "≈ 805 Hz")
        self.assertEqual(strip.describe(kit, mixer.DelugeStrip(), "hpf"),
                         "éteint")
        self.assertEqual(
            strip.describe(son, mixer.DelugeStrip(bass=25), "bass"),
            "+12,0 dB")
        self.assertEqual(
            strip.describe(son, mixer.DelugeStrip(bass_freq=0), "bass_freq"),
            "≈ 199 Hz")
        self.assertEqual(
            strip.describe(son, mixer.DelugeStrip(echo_time=7), "echo_time"),
            "1/16")
        self.assertEqual(strip.describe(son, mixer.DelugeStrip(), "comp"),
                         "éteint")
        self.assertEqual(
            strip.describe(son, mixer.DelugeStrip(comp_ratio=0),
                           "comp_ratio"), "2 : 1")
        self.assertEqual(
            strip.describe(son, mixer.DelugeStrip(comp_ratio=64),
                           "comp_ratio"), "4 : 1")
        self.assertEqual(
            strip.describe(son, mixer.DelugeStrip(comp_attack=0),
                           "comp_attack"), "0,5 ms")
        self.assertEqual(
            strip.describe(son, mixer.DelugeStrip(comp_release=0),
                           "comp_release"), "50 ms")
        self.assertEqual(strip.describe(son, mixer.DelugeStrip(duck=0),
                                        "duck"), "éteinte")
        self.assertEqual(strip.describe(son, mixer.DelugeStrip(bass=0),
                                        "bass"), "neutre")

    def test_la_pompe_a_besoin_d_une_source(self):
        kit = _kit("SNARE", "KICK 909", "HAT")
        source = strip.pump_source(kit)
        self.assertEqual([r.sound.side_chain_send for r in source.rows],
                         [0, 2147483647, 0])
        self.assertEqual([r.sound.side_chain_send for r in kit.rows],
                         [0, 0, 0], "le kit d'origine ne bouge pas")
        # Sans grosse caisse nommée : la première rangée.
        sans = strip.pump_source(_kit("SNARE", "HAT"))
        self.assertEqual([r.sound.side_chain_send for r in sans.rows],
                         [2147483647, 0])
        # Un kit qui envoie déjà garde ses envois.
        kit.rows[2].sound.side_chain_send = 1000
        garde = strip.pump_source(kit)
        self.assertEqual([r.sound.side_chain_send for r in garde.rows],
                         [0, 0, 1000])
        # ``source`` : la copie réglée d'un kit porte la source.
        regle = strip.applied(_kit("KICK"), mixer.DelugeStrip(), source=True)
        self.assertEqual(regle.rows[0].sound.side_chain_send, 2147483647)


import sys as _sys                                           # noqa: E402

_DOSSIER = str(Path(__file__).resolve().parent)
if _DOSSIER not in _sys.path:
    _sys.path.insert(0, _DOSSIER)
from aides_atelier import CarteCase                          # noqa: E402


class TestLaTrancheALEcoute(CarteCase):
    """L'écoute joue la copie réglée : ce que la tranche veut s'entend, le
    son du projet ne bouge pas."""

    def _projet(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib)
        projet.sections = [projet.sections[atelier.fullest_section(projet)]]
        projet.sections[0].bars = 2
        return projet

    def _passage(self, projet):
        parts, _batterie, mesures = atelier.section_parts(projet, 0)
        return atelier.passage(projet, parts, mesures)

    def _pistes(self, projet, cache=None):
        return atelier.raw_tracks(self._passage(projet), sd=self.sd,
                                  cache=cache)

    @staticmethod
    def _rms(audio) -> float:
        return float(np.sqrt(np.mean(np.square(
            np.asarray(audio, dtype=np.float64)))))

    @staticmethod
    def _grave(audio) -> float:
        """L'énergie sous 150 Hz, rapportée au tout."""
        spectre = np.abs(np.fft.rfft(np.asarray(audio, dtype=np.float64)
                                     .sum(axis=1))) ** 2
        borne = int(150.0 * (len(spectre) - 1) * 2 / 44100.0)
        return float(spectre[:borne].sum() / max(spectre.sum(), 1e-30))

    def _synthe(self, projet):
        """La première piste de synthé qui joue dans la section."""
        joue = {p.uid for p in self._passage(projet).tracks
                if p.kind == "synth"}
        return next(t for t in projet.tracks if t.uid in joue)

    def test_au_neutre_le_passage_porte_les_sons_du_projet(self):
        projet = self._projet()
        sons = atelier.listen_sounds(projet)
        for piste in self._passage(projet).tracks:
            if piste.kind == "synth":
                self.assertEqual(piste.sound, sons[piste.key])

    def test_un_passe_haut_s_entend(self):
        projet = self._projet()
        piste = self._synthe(projet)
        avant = self._pistes(projet)[piste.uid]
        porte = piste.preset.sound.display("hpfFrequency")
        projet.mix.strip(piste.uid).deluge.hpf = 40
        apres = self._pistes(projet)[piste.uid]
        self.assertLess(self._grave(apres), self._grave(avant) * 0.5)
        self.assertEqual(piste.preset.sound.display("hpfFrequency"), porte,
                         "le son du projet ne bouge pas")

    def test_la_pompe_s_entend_et_a_sa_source(self):
        projet = self._projet()
        piste = self._synthe(projet)
        batterie = next(t for t in projet.tracks if t.is_drums)
        for rangee in batterie.kit.rows:
            rangee.sound.side_chain_send = 0
        avant = self._pistes(projet)[piste.uid]
        sans = self._passage(projet)
        self.assertFalse(atelier._passage_hits(sans),
                         "rien ne déclenche la pompe sans tranche qui pompe")
        projet.mix.strip(piste.uid).deluge.duck = 45
        passage = self._passage(projet)
        kit = next(p.kit for p in passage.tracks if p.kind == "kit")
        self.assertTrue(any(r.sound.side_chain_send for r in kit.rows),
                        "une rangée de la batterie déclenche la pompe")
        self.assertFalse(any(r.sound.side_chain_send
                             for r in batterie.kit.rows),
                         "le kit du projet ne bouge pas")
        apres = atelier.raw_tracks(passage, sd=self.sd)[piste.uid]
        # Juste après le deuxième coup, le son est creusé ; entre deux
        # coups, il est revenu (mesuré : 2 % du niveau sur le coup, revenu
        # en 250 ms — c4c_mesure_pompe.py).
        coup = atelier._passage_hits(passage)[1][0]
        creux = slice(int((coup + 0.02) * 44100), int((coup + 0.10) * 44100))
        plein = slice(int((coup + 0.30) * 44100), int((coup + 0.45) * 44100))
        self.assertGreater(self._rms(avant[creux]), 1e-3)
        self.assertLess(self._rms(apres[creux]),
                        self._rms(avant[creux]) * 0.3)
        self.assertGreater(self._rms(apres[plein]),
                           self._rms(avant[plein]) * 0.95)

    def test_une_pompe_que_le_son_porte_ne_s_arme_pas_seule(self):
        """Sur la machine, la pompe d'un son ne bat qu'aux coups d'une
        rangée qui l'envoie : un son de la carte qui porte un câble de pompe,
        sans rangée qui envoie, ne pompe pas — et le morceau ouvert sans y
        toucher sonne et s'écrit comme sur la machine. La tranche qui
        demande une pompe, elle, arme la grosse caisse."""
        projet = self._projet()
        piste = self._synthe(projet)
        batterie = next(t for t in projet.tracks if t.is_drums)
        for rangee in batterie.kit.rows:
            rangee.sound.side_chain_send = 0
        piste.preset.sound = strip.applied(piste.preset.sound,
                                           mixer.DelugeStrip(duck=30))
        self.assertEqual(strip.carried(piste.preset.sound, "duck"), 30)
        passage = self._passage(projet)
        self.assertFalse(atelier._passage_hits(passage),
                         "rien n'arme la batterie")
        self.assertIsNone(atelier._armed_source(projet))
        # La tranche qui demande sa pompe : la grosse caisse l'envoie.
        projet.mix.strip(piste.uid).deluge.duck = 20
        self.assertTrue(atelier._passage_hits(self._passage(projet)))
        self.assertEqual(atelier._armed_source(projet), batterie.uid)

    def test_une_piste_midi_n_entend_pas_de_reglage_de_la_machine(self):
        """Une piste MIDI ou CV sonne hors du Deluge : sa tranche n'y règle
        rien — un brouillon d'avant converti peut en porter, l'écoute ne
        les joue pas, comme l'écriture ne les écrit pas."""
        projet = self._projet()
        piste = self._synthe(projet)
        avant = self._pistes(projet)[piste.uid]
        piste.kind = "midi"
        sans = self._pistes(projet)[piste.uid]
        projet.mix.strip(piste.uid).deluge.hpf = 40
        projet.mix.strip(piste.uid).deluge.reverb = 30
        self.assertTrue(np.array_equal(self._pistes(projet)[piste.uid], sans))
        self.assertEqual(avant.shape, sans.shape)

    def test_une_vue_du_cache_lit_tout_et_n_ecrit_que_chez_elle(self):
        """La mesure du guide, la copie d'une proposition et le rendu sans
        pompe reprennent ce que l'écoute a déjà rendu — chaque entrée porte
        son empreinte, que le rendu vérifie —, mais rangent le leur à part :
        rien de ce que la boucle garde n'en est chassé."""
        partage = {"voix#A": ("v", 1), "piste#1": ("p", 2)}
        vue = atelier.CacheView(partage, "guide")
        self.assertEqual(vue.get("voix#A"), ("v", 1))
        self.assertEqual(vue["piste#1"], ("p", 2))
        self.assertIn("piste#1", vue)
        self.assertIsNone(vue.get("rien"))
        with self.assertRaises(KeyError):
            vue["rien"]
        vue["piste#1"] = ("p", 3)
        vue[("KICK", 4)] = "voix de batterie"
        self.assertEqual(partage["piste#1"], ("p", 2), "rien n'est chassé")
        self.assertEqual(vue["piste#1"], ("p", 3), "la sienne d'abord")
        self.assertEqual(vue[("KICK", 4)], "voix de batterie")
        # Ce qu'elle a rangé, et seulement cela, est à elle.
        self.assertEqual(sorted(map(str, vue)),
                         sorted(map(str, ["piste#1", ("KICK", 4)])))
        self.assertEqual(len(vue), 2)
        vue.setdefault("voix#B", ("v", 9))
        self.assertNotIn("voix#B", partage)
        del vue["piste#1"]
        self.assertEqual(vue["piste#1"], ("p", 2))
        # Deux vues ne se mêlent pas ; une vue d'une vue non plus.
        autre = atelier.CacheView(vue, "sans-pompe")
        autre["piste#1"] = ("p", 7)
        self.assertEqual(vue["piste#1"], ("p", 2))
        self.assertEqual(autre["voix#B"], ("v", 9))

    def _pompe_posee(self, projet):
        """``(piste, avant, passage)`` : la première piste de synthé rendue
        sans pompe, puis le passage où sa tranche pompe à 45 — la batterie,
        rendue muette au sidechain, ne déclenche que cette pompe-là."""
        piste = self._synthe(projet)
        batterie = next(t for t in projet.tracks if t.is_drums)
        for rangee in batterie.kit.rows:
            rangee.sound.side_chain_send = 0
        avant = self._pistes(projet)[piste.uid]
        projet.mix.strip(piste.uid).deluge.duck = 45
        return piste, avant, self._passage(projet)

    def test_sans_sa_pompe_la_piste_se_rend_a_part(self):
        """Le guide lit le niveau d'une piste avant sa pompe (décision 107
        du chantier 2 : lu après, la basse se lisait cinq décibels trop bas,
        « l'équilibre » la remontait, et le grave se disputait de nouveau).
        La pompe est dans le calcul du son : la piste qui pompe se rend une
        seconde fois sans elle — et seulement elle."""
        projet = self._projet()
        piste, avant, passage = self._pompe_posee(projet)
        cache: dict = {}
        pompee = atelier.raw_tracks(passage, sd=self.sd, cache=cache)
        sans = atelier.unpumped_tracks(passage, sd=self.sd, cache=cache)
        self.assertEqual(set(sans), {piste.uid}, "seule la piste qui pompe")
        coup = atelier._passage_hits(passage)[1][0]
        creux = slice(int((coup + 0.02) * 44100), int((coup + 0.10) * 44100))
        self.assertLess(self._rms(pompee[piste.uid][creux]),
                        self._rms(avant[creux]) * 0.3)
        self.assertAlmostEqual(self._rms(sans[piste.uid][creux])
                               / self._rms(avant[creux]), 1.0, delta=0.1)
        # Le rendu sans pompe se range à part : la piste de l'écoute reste
        # celle du cache, et le rendu sans pompe aussi, d'une mesure à
        # l'autre.
        self.assertIs(atelier.raw_tracks(passage, sd=self.sd,
                                         cache=cache)[piste.uid],
                      pompee[piste.uid])
        self.assertIs(atelier.unpumped_tracks(passage, sd=self.sd,
                                              cache=cache)[piste.uid],
                      sans[piste.uid])
        # Sans pompe nulle part, rien à rendre de plus.
        projet.mix.strip(piste.uid).deluge.duck = None
        self.assertEqual(atelier.unpumped_tracks(self._passage(projet),
                                                 sd=self.sd), {})

    def test_le_guide_lit_le_niveau_avant_la_pompe(self):
        projet = self._projet()
        piste, avant, passage = self._pompe_posee(projet)
        neutre = mixer.Mix()
        vu = atelier.measure_mix(passage, neutre, sd=self.sd)
        pistes = atelier.raw_tracks(passage, sd=self.sd)
        lu_apres = mixanalysis.measure(pistes, neutre, passage.bpm, {},
                                       source=passage.source)
        lu_avant = mixanalysis.measure({**pistes, piste.uid: avant},
                                       neutre, passage.bpm, {},
                                       source=passage.source)
        # Mesuré (c4c_mesure_pompe_niveau.py) : sur cette basse, la pompe à
        # 45 retire 0,12 dB au niveau lu — la pompe du Deluge creuse fort,
        # mais peu de temps ; le rendu est le même d'une fois à l'autre, et
        # sans pompe la basse vaut au millième celle d'avant. (Une pompe
        # profonde se mesure dans tests/test_mixguide.py.)
        self.assertGreater(lu_avant.tracks[piste.uid].level,
                           lu_apres.tracks[piste.uid].level + 0.1,
                           "la pompe à 45 baisse le niveau lu")
        self.assertAlmostEqual(vu.tracks[piste.uid].level,
                               lu_avant.tracks[piste.uid].level, delta=0.01)
        # Tout le reste se lit tel qu'on l'entend : avec la pompe.
        self.assertAlmostEqual(vu.tracks[piste.uid].peak,
                               lu_apres.tracks[piste.uid].peak, delta=0.01)
        self.assertAlmostEqual(vu.sum_peak, lu_apres.sum_peak, delta=0.01)

    def test_un_reglage_ne_recalcule_que_sa_piste(self):
        projet = self._projet()
        piste = self._synthe(projet)
        cache: dict = {}
        avant = self._pistes(projet, cache)
        projet.mix.strip(piste.uid).deluge.reverb = 30
        apres = self._pistes(projet, cache)
        for uid, audio in apres.items():
            if uid == piste.uid:
                self.assertIsNot(audio, avant[uid])
            else:
                self.assertIs(audio, avant[uid], "piste %d" % uid)

    def test_l_etage_d_un_kit_se_regle_par_sa_tranche(self):
        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        cache: dict = {}
        avant = self._pistes(projet, cache)[batterie.uid]
        porte = dict(batterie.kit.params)
        reglages = projet.mix.strip(batterie.uid).deluge
        reglages.echo = 30
        echo = self._pistes(projet, cache)[batterie.uid]
        self.assertGreater(float(np.max(np.abs(
            echo[:len(avant)] - avant[:len(echo)]))), 0.01)
        self.assertEqual(batterie.kit.params, porte,
                         "le kit du projet ne bouge pas")
        # Un réglage hors des paramètres — le calage de l'écho — change lui
        # aussi l'empreinte de la piste.
        reglages.echo_time = 5
        cale = self._pistes(projet, cache)[batterie.uid]
        self.assertIsNot(cale, echo)
        self.assertGreater(float(np.max(np.abs(
            cale[:len(echo)] - echo[:len(cale)]))), 0.01)


class TestLaTrancheSEcrit(CarteCase):
    """[Reporter le mixage sur le Deluge] reporte tout : le volume, la
    place — celle d'une batterie aussi —, chaque réglage de la tranche, la
    source de la pompe ; le plan le dit piste par piste."""

    def _projet(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        projet.sections = [atelier.AtelierSection(
            name="Boucle", bars=2,
            cells={t.uid: "A" for t in projet.tracks})]
        return projet

    def _relu(self, projet, nom, reporte=True):
        from delugeapp.core import songwriter
        from delugeapp.core.model import Song

        spec = atelier.to_song_spec(projet, nom, sd=self.sd, lib=self.lib,
                                    report_mix=reporte)
        res = songwriter.write_song(self.sd, spec, apply=True)
        return atelier.from_song(Song.load(self.sd.abs(res.rel)), self.sd)

    @staticmethod
    def _pistes(projet):
        synthe = next(t for t in projet.tracks if t.kind == "synth")
        batterie = next(t for t in projet.tracks if t.is_drums)
        return synthe, batterie

    @staticmethod
    def _meme(relu, piste):
        """La piste relue qui correspond à ``piste`` : le synthé du même
        son — le morceau relu ne garde pas l'ordre des pistes —, la
        batterie."""
        pareilles = [t for t in relu.tracks if t.kind == piste.kind]
        if piste.kind == "synth":
            return next(t for t in pareilles
                        if t.preset.name == piste.preset.name)
        return pareilles[0]

    def test_un_son_genere_s_ecrit_comme_il_s_entend(self):
        """Un synthé sans preset joue un son généré du style : l'écoute le
        tirait avec une graine, l'écriture avec une autre — le morceau écrit
        n'avait pas le son entendu (relecture de la partie C, point 5)."""
        projet = self._projet()
        synthe, _batterie = self._pistes(projet)
        synthe.preset = None
        entendu = atelier.listen_sounds(projet)[atelier._part_key(synthe)]
        relu = self._relu(projet, "GENERE", reporte=False)
        sons = [t.preset.sound for t in relu.tracks if t.kind == "synth"]
        self.assertTrue(any(s.params == entendu.params for s in sons),
                        "le son écrit n'est pas celui qu'on entend")

    def test_le_temps_d_echo_d_un_kit_neuf_s_ecrit(self):
        """Un kit sans document — bâti par l'application — n'avait pas
        d'élément ``<delay>`` : le temps d'écho réglé s'entendait, et le
        morceau écrit portait celui d'usine (relecture de la partie C,
        point 6)."""
        import xml.etree.ElementTree as ET

        kit = strip.applied(_kit(), mixer.DelugeStrip(echo=20, echo_time=4))
        self.assertIsNone(kit.doc)
        element = ET.Element("kit")
        kit.to_xml(element)
        delai = element.find("delay")
        self.assertIsNotNone(delai)
        self.assertEqual(delai.get("syncLevel"), "4")
        # Un kit au neutre n'en gagne pas : le fichier reste celui d'avant.
        neutre = ET.Element("kit")
        _kit().to_xml(neutre)
        self.assertIsNone(neutre.find("delay"))

    def test_chaque_reglage_de_la_tranche_s_ecrit(self):
        projet = self._projet()
        synthe, batterie = self._pistes(projet)
        projet.mix.strip(synthe.uid).deluge = mixer.DelugeStrip(
            hpf=12, bass=-4, reverb=8, echo=15, comp=20)
        projet.mix.strip(batterie.uid).deluge = mixer.DelugeStrip(
            echo=10, treble=6, hpf=5)
        relu = self._relu(projet, "TRANCHE")
        son = self._meme(relu, synthe).preset.sound
        kit = self._meme(relu, batterie).kit
        for cle, cran in (("hpf", 12), ("bass", -4), ("reverb", 8),
                          ("echo", 15), ("comp", 20)):
            self.assertEqual(strip.carried(son, cle), cran, cle)
        for cle, cran in (("echo", 10), ("treble", 6), ("hpf", 5)):
            self.assertEqual(strip.carried(kit, cle), cran, cle)
        # Le projet, lui, n'a pas bougé.
        self.assertEqual(strip.carried(synthe.preset.sound, "hpf"), 0)

    def test_sans_report_rien_ne_s_ecrit(self):
        projet = self._projet()
        synthe, _batterie = self._pistes(projet)
        projet.mix.strip(synthe.uid).deluge.hpf = 12
        relu = self._relu(projet, "TEL", reporte=False)
        self.assertEqual(strip.carried(self._meme(relu, synthe).preset.sound,
                                       "hpf"), 0)

    def test_la_pompe_ecrit_sa_source(self):
        projet = self._projet()
        # Une console neutre : la tranche de la batterie ne change rien,
        # c'est la pompe d'une autre piste qui l'arme.
        projet.mix = mixer.Mix(song=projet.mix.song)
        synthe, batterie = self._pistes(projet)
        for rangee in batterie.kit.rows:
            rangee.sound.side_chain_send = 0
        projet.mix.strip(synthe.uid).deluge.duck = 20
        # Le plan le dit : quelle rangée déclenche désormais la pompe.
        armee = next(r.name for r in strip.pump_source(batterie.kit).rows
                     if r.sound.side_chain_send)
        plan = atelier.to_song_spec(projet, "POMPE", sd=self.sd,
                                    lib=self.lib, report_mix=True).summary
        self.assertIn("%s : sa rangée « %s » déclenche la pompe"
                      % (atelier.track_label(batterie), armee), plan)
        relu = self._relu(projet, "POMPE")
        son = self._meme(relu, synthe).preset.sound
        kit = self._meme(relu, batterie).kit
        self.assertEqual(strip.carried(son, "duck"), 20)
        self.assertTrue(any(r.sound.side_chain_send for r in kit.rows),
                        "une rangée de la batterie déclenche la pompe")
        self.assertFalse(any(r.sound.side_chain_send
                             for r in batterie.kit.rows))
        # Sans report, rien ne s'arme, et le plan n'en dit rien.
        plan = atelier.to_song_spec(projet, "POMPE", sd=self.sd,
                                    lib=self.lib, report_mix=False).summary
        self.assertFalse(any("déclenche la pompe" in ligne
                             for ligne in plan))

    def test_la_place_d_une_batterie_se_reporte(self):
        projet = self._projet()
        _synthe, batterie = self._pistes(projet)
        # L'étage du kit est déjà un peu à droite : la place part de là.
        batterie.kit.params["pan"] = from_display(5, bipolar=True)
        projet.mix.strip(batterie.uid).pan = 0.6
        relu = self._relu(projet, "PLACE")
        kit = self._meme(relu, batterie).kit
        self.assertGreater(int(kit.params.get("pan", 0)),
                           from_display(5, bipolar=True))
        phrase = dict((uid, texte) for uid, _l, _p, texte
                      in atelier.mix_report(projet))[batterie.uid]
        self.assertNotIn("ordinateur", phrase)
        self.assertIn("place +5 → +", phrase)

    def test_le_plan_dit_chaque_reglage(self):
        projet = self._projet()
        # Une console neutre : un projet composé ici part avec sa marge,
        # dont les volumes se reporteraient.
        projet.mix = mixer.Mix(song=projet.mix.song)
        self.assertFalse(atelier.reportable(projet))
        synthe, _batterie = self._pistes(projet)
        projet.mix.strip(synthe.uid).deluge = mixer.DelugeStrip(
            hpf=12, duck=20, comp_ratio=100)
        phrase = dict((uid, texte) for uid, _l, _p, texte
                      in atelier.mix_report(projet))[synthe.uid]
        self.assertIn("passe-haut 0 → 12", phrase)
        self.assertIn("pompe 0 → 20", phrase)
        self.assertIn("taux 4 : 1 → ", phrase)
        self.assertTrue(atelier.reportable(projet))
        # Un réglage égal à ce que le son porte ne se dit pas.
        projet.mix.strip(synthe.uid).deluge = mixer.DelugeStrip(hpf=0)
        self.assertFalse(atelier.reportable(projet))

    def test_le_master_se_dit_au_plan(self):
        projet = self._projet()
        projet.mix = mixer.Mix(song=projet.mix.song)
        self.assertFalse(atelier.reportable(projet))
        projet.mix.master.deluge.comp = 20
        projet.mix.master.deluge.room = 45
        self.assertEqual(atelier.master_report(projet),
                         ["Sortie du Deluge : colle 0 → 20, taille de la "
                          "réverbération 30 → 45"])
        self.assertTrue(atelier.reportable(projet))

    def test_un_morceau_de_la_carte_a_reporter_est_rebati(self):
        from delugeapp.core.model import Song

        projet = self._projet()
        from delugeapp.core import songwriter

        spec = atelier.to_song_spec(projet, "ORIGINE", sd=self.sd,
                                    lib=self.lib)
        res = songwriter.write_song(self.sd, spec, apply=True)
        carte = atelier.from_song(Song.load(self.sd.abs(res.rel)), self.sd)
        self.assertTrue(atelier.untouched(carte))
        synthe = next(t for t in carte.tracks if t.kind == "synth")
        carte.mix.strip(synthe.uid).deluge.hpf = 12
        self.assertTrue(atelier.untouched(carte),
                        "sans report, le mixage n'est pas une écriture")
        self.assertFalse(atelier.untouched(carte, report=True))
        self.assertEqual(atelier.writing_mode(carte, report=True), "rewrite")
        self.assertIn("le mixage de la console se reporte sur le Deluge",
                      atelier.writing_notes(carte, report=True))
        self.assertEqual(atelier.writing_notes(carte), [])


class TestUnBrouillonDAvant(CarteCase):
    """Un brouillon rangé avant le chantier 4 : sa console réglait le studio
    de l'ordinateur (passe-haut en Hz, égaliseur en dB, compression, pompe
    et envois de 0 à 1, deux retours). Il se rouvre au plus proche réglage
    de la machine ; niveaux et places à l'identique ; le médium et les
    retours s'en vont — et c'est dit une fois."""

    def _ancien(self):
        import pickle

        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        synthe = next(t for t in projet.tracks if t.kind == "synth")
        tranche = mixer.Strip(gain=-3.0, pan=0.4)
        # Le brouillon d'avant ne connaissait ni ``deluge`` ni ``song`` ; il
        # portait les champs du studio, et ses deux retours.
        del tranche.__dict__["deluge"]
        tranche.__dict__.update(low_cut=120.0, low=3.0, mid=-2.0,
                                mid_freq=1000.0, high=-4.0, comp=0.5,
                                duck=0.5, reverb=0.1, echo=0.25)
        del projet.mix.__dict__["song"]
        del projet.mix.master.__dict__["deluge"]
        projet.mix.strips = {synthe.uid: tranche}
        projet.mix.__dict__["space"] = mixer.Space(reverb_level=-3.0)
        donnees = pickle.dumps({"format": atelier.DRAFT_FORMAT,
                                "project": projet, "meta": {}})
        return synthe.uid, donnees

    def test_la_console_d_avant_devient_la_machine(self):
        uid, donnees = self._ancien()
        projet, meta = atelier.load_draft(donnees)
        tranche = projet.mix.strips[uid]
        self.assertEqual((tranche.gain, tranche.pan), (-3.0, 0.4))
        machine = tranche.deluge
        self.assertEqual(machine.hpf, 17)          # le cran qui coupe ≈ 137 Hz
        self.assertEqual(machine.bass, 5)          # +3 dB ≈ cran 5 (+3,2)
        self.assertEqual(machine.treble, -5)       # −4 dB ≈ cran −5 (−3,9)
        self.assertEqual(machine.duck, 15)         # 6 dB ≈ cran 15 (6,2 dB)
        self.assertEqual(machine.reverb, 8)
        self.assertEqual(machine.echo, 12)
        self.assertIsNotNone(machine.comp)
        # Le studio d'avant ne joue plus : ses champs sont partis.
        for champ in ("low_cut", "low", "mid", "mid_freq", "high", "comp",
                      "duck", "reverb", "echo"):
            self.assertNotIn(champ, tranche.__dict__, champ)
        self.assertNotIn("space", projet.mix.__dict__)
        self.assertEqual(tranche, mixer.Strip(gain=-3.0, pan=0.4,
                                              deluge=machine))
        # Dit une fois : ce qui a été converti, ce qui est parti.
        note = meta.get("converted", "")
        self.assertIn("converti", note)
        self.assertIn("médium", note)
        self.assertIn("retours", note)

    def test_un_brouillon_neuf_ne_dit_rien(self):
        import pickle

        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        donnees = pickle.dumps({"format": atelier.DRAFT_FORMAT,
                                "project": projet, "meta": {}})
        _projet, meta = atelier.load_draft(donnees)
        self.assertNotIn("converted", meta)

    def test_la_sortie_d_avant_devient_la_chaine_du_fichier(self):
        """La sortie d'avant la partie D — ton, colle, largeur, niveau
        poussé, plafond, à même le master — passe dans la chaîne du
        fichier : le ton en bascule de l'égaliseur (deux plateaux à 250 Hz
        et 4 kHz, exactement ceux d'avant), le reste tel quel."""
        import pickle

        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        maitre = projet.mix.master
        del maitre.__dict__["audio"]
        maitre.__dict__.update(tone=0.5, glue=0.3, width=1.2, drive=4.0,
                               ceiling=-2.0)
        donnees = pickle.dumps({"format": atelier.DRAFT_FORMAT,
                                "project": projet, "meta": {}})
        relu, meta = atelier.load_draft(donnees)
        audio = relu.mix.master.audio
        self.assertEqual(audio, mixer.AudioMaster().tilted(0.5).__class__(
            **dict(vars(mixer.AudioMaster().tilted(0.5)), glue=0.3,
                   width=1.2, drive=4.0, ceiling=-2.0)))
        for champ in ("tone", "glue", "width", "drive", "ceiling"):
            self.assertNotIn(champ, relu.mix.master.__dict__, champ)
        self.assertEqual(relu.mix.master.gain, maitre.gain)
        self.assertNotIn("converted", meta,
                         "rien ne change à l'oreille : rien à dire")


class TestLEcouteEstLeMorceauEcrit(CarteCase):
    """Ce qu'on entend est ce qui s'écrit : un projet mixé par les réglages
    de la machine — un passe-haut, une pompe, un envoi, un écho et un aigu
    de batterie, la colle et la taille de la réverbération —, écrit sur une
    carte jetable puis relu (:func:`atelier.from_song`) sonne comme son
    écoute : mêmes pistes brutes, même sortie, à la quantification près du
    volume (un cran se relit exact)."""

    def _projet(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        projet.sections = [atelier.AtelierSection(
            name="Boucle", bars=2,
            cells={t.uid: "A" for t in projet.tracks})]
        # Une console neutre : rien que les réglages de la machine.
        projet.mix = mixer.Mix(song=projet.mix.song)
        return projet

    @staticmethod
    def _cle(piste):
        if piste.kind == "kit":
            return ("kit",)
        return ("synth", piste.preset.name)

    def _pistes(self, projet):
        parts, _b, mesures = atelier.section_parts(projet, 0)
        passage = atelier.passage(projet, parts, mesures)
        pistes = atelier.raw_tracks(passage, sd=self.sd)
        return ({self._cle(projet.track(uid)): audio
                 for uid, audio in pistes.items()}, pistes, passage)

    #: Les bandes où l'on compare l'énergie : le grave, le médium, l'aigu.
    BANDES = ((20.0, 150.0), (150.0, 2000.0), (2000.0, 16000.0))

    def _semblables(self, a, b, nom):
        """Niveau et spectre de ``a`` contre ``b``, en dB, voie par voie et
        par bande. Pas de corrélation : la longueur d'une note s'écrit au
        tic près (1,6 pas devient 1,583) et entre dans la graine du hasard
        de la voix — mêmes notes, mêmes réglages, autres phases de départ ;
        la machine elle-même n'en a jamais deux pareilles."""
        a = np.asarray(a, dtype=np.float64)
        b = np.asarray(b, dtype=np.float64)
        n = min(a.shape[0], b.shape[0])
        a, b = a[:n], b[:n]
        self.assertGreater(float(np.sum(b * b)), 0.0, nom)
        ecarts = [10.0 * np.log10(np.sum(a * a) / np.sum(b * b))]
        sa = np.abs(np.fft.rfft(a.sum(axis=1))) ** 2
        sb = np.abs(np.fft.rfft(b.sum(axis=1))) ** 2
        frequences = np.fft.rfftfreq(n, 1.0 / 44100.0)
        for bas, haut in self.BANDES:
            choix = (frequences >= bas) & (frequences < haut)
            if sb[choix].sum() > 1e-9 * sb.sum():
                ecarts.append(10.0 * np.log10(sa[choix].sum()
                                              / sb[choix].sum()))
        return ecarts

    def test_l_ecoute_joue_les_notes_au_tic_ou_le_morceau_les_ecrit(self):
        """Une note de 1,6 pas s'écrit 38 tics (1,583 pas) : l'écoute la
        joue ainsi, comme elle joue déjà la vélocité que le fichier
        portera. Sans cela, mêmes notes et mêmes réglages sonnaient
        jusqu'à un décibel autrement une fois écrits (mesuré sur une basse
        mono : la longueur entre dans la graine du hasard de la voix)."""
        from delugeapp.core import songwriter

        projet = self._projet()
        parts, _b, mesures = atelier.section_parts(projet, 0)
        passage = atelier.passage(projet, parts, mesures)
        tics = songwriter.STEP
        fractions = [e.length for events in parts.values() for e in events
                     if abs(e.length * tics - round(e.length * tics)) > 1e-6]
        self.assertTrue(fractions, "le projet doit avoir des notes hors tic")
        for piste in passage.tracks:
            for e in piste.events:
                self.assertAlmostEqual(e.length * tics,
                                       round(e.length * tics), places=6)
                self.assertAlmostEqual(e.start * tics, round(e.start * tics),
                                       places=6)
                self.assertGreaterEqual(e.length, 1.0 / tics)

    def test_un_projet_mixe_s_entend_comme_il_s_ecrit(self):
        from delugeapp.core import songwriter
        from delugeapp.core.model import Song

        projet = self._projet()
        synthe = next(t for t in projet.tracks if t.kind == "synth")
        batterie = next(t for t in projet.tracks if t.is_drums)
        for rangee in batterie.kit.rows:
            rangee.sound.side_chain_send = 0
        projet.mix.strip(synthe.uid).deluge = mixer.DelugeStrip(
            hpf=25, duck=20, reverb=15)
        projet.mix.strip(batterie.uid).deluge = mixer.DelugeStrip(
            echo=10, treble=5)
        projet.mix.master.deluge = mixer.DelugeMaster(comp=20, room=45)
        ecoute, brutes, passage = self._pistes(projet)

        spec = atelier.to_song_spec(projet, "EGAL", sd=self.sd, lib=self.lib,
                                    report_mix=True)
        fait = songwriter.write_song(self.sd, spec, apply=True)
        relu = atelier.from_song(Song.load(self.sd.abs(fait.rel)), self.sd)
        self.assertTrue(relu.mix.neutral(), "le relu porte tout dans ses sons")
        lu, brutes_lues, passage_lu = self._pistes(relu)

        self.assertEqual(sorted(ecoute), sorted(lu))
        self.assertEqual(passage_lu.reverb, passage.reverb)
        self.assertEqual(passage_lu.reverb_pump, passage.reverb_pump)
        self.assertEqual(atelier._passage_hits(passage_lu),
                         atelier._passage_hits(passage))
        for cle in ecoute:
            ecarts = self._semblables(ecoute[cle], lu[cle], cle)
            self.assertLess(max(abs(e) for e in ecarts), 0.5,
                            "%s : %s" % (cle, np.round(ecarts, 2)))
        # Les réglages s'entendent bien des deux côtés : le passe-haut — 805
        # Hz au cran 25 — a retiré le grave du synthé, à l'écoute comme une
        # fois relu.
        cle = self._cle(synthe)
        sans = projet.mix.strip(synthe.uid)
        projet.mix.strip(synthe.uid).deluge = mixer.DelugeStrip()
        brut, _p, _q = self._pistes(projet)
        projet.mix.strips[synthe.uid] = sans
        for reglee in (ecoute[cle], lu[cle]):
            grave = self._semblables(reglee, brut[cle], cle)[1]
            self.assertLess(grave, -6.0, cle)
        # La sortie aussi : le compresseur maître et la réverbération du
        # morceau relu sont ceux de l'écoute.
        sortie = mixer.bounce(brutes, projet.mix, bpm=passage.bpm,
                              source=passage.source)
        sortie_lue = mixer.bounce(brutes_lues, relu.mix, bpm=passage_lu.bpm,
                                  source=passage_lu.source)
        ecarts = self._semblables(sortie, sortie_lue, "sortie")
        self.assertLess(max(abs(e) for e in ecarts), 0.5,
                        "sortie : %s" % np.round(ecarts, 2))

    def test_un_morceau_de_la_carte_mixe_et_rebati_aussi(self):
        """Un morceau tel que la machine l'enregistre (c1.3.0), ouvert,
        mixé par la machine, rebâti pour porter son mixage, relu : il sonne
        comme son écoute."""
        from delugeapp.core import songwriter
        from delugeapp.core.model import Song

        from aides_atelier import morceau_de_la_machine

        rel, _octets = morceau_de_la_machine(self.sd, self.lib)
        projet = atelier.from_song(Song.load(self.sd.abs(rel)), self.sd)
        synthe = next(t for t in projet.tracks if t.kind == "synth")
        batterie = next(t for t in projet.tracks if t.is_drums)
        projet.mix.strip(synthe.uid).deluge = mixer.DelugeStrip(
            hpf=20, comp=15, reverb=10)
        projet.mix.strip(batterie.uid).deluge = mixer.DelugeStrip(
            bass=4, duck=10)
        projet.mix.master.deluge = mixer.DelugeMaster(room=40)
        self.assertEqual(atelier.writing_mode(projet, report=True),
                         "rewrite")
        ecoute, brutes, passage = self._pistes(projet)
        spec = atelier.to_song_spec(projet, "REBATI", sd=self.sd,
                                    lib=self.lib, report_mix=True)
        fait = songwriter.write_song(self.sd, spec, apply=True)
        relu = atelier.from_song(Song.load(self.sd.abs(fait.rel)), self.sd)
        lu, _brutes, passage_lu = self._pistes(relu)
        self.assertEqual(sorted(ecoute), sorted(lu))
        self.assertEqual(passage_lu.reverb, passage.reverb)
        for cle in ecoute:
            ecarts = self._semblables(ecoute[cle], lu[cle], cle)
            self.assertLess(max(abs(e) for e in ecarts), 0.5,
                            "%s : %s" % (cle, np.round(ecarts, 2)))


if __name__ == "__main__":
    unittest.main()
