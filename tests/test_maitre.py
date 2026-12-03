# -*- coding: utf-8 -*-
"""Tests du master du Deluge (:mod:`delugeapp.core.songmaster`).

Ce que la machine porte pour le morceau entier — sa réverbération
(``<reverb>``) et son compresseur maître (``<audioCompressor>``) — se lit
dans le fichier d'un morceau de la carte, s'entend à l'écoute, se règle
depuis la sortie de la console (``Master.deluge``) et s'écrit dans le
morceau. Lois du firmware 1.3.0 (``song.cpp`` l.1249-1487,
``rms_feedback.h``) ; valeurs mesurées sur ses 56 morceaux le 28 novembre.

    python -m unittest tests.test_maitre -v
"""

from __future__ import annotations

import sys
import unittest
import xml.etree.ElementTree as ET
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

from delugeapp.core import (atelier, dsp, mixer, songmaster,  # noqa: E402
                            songwriter)
from delugeapp.core.model import Song                        # noqa: E402

_DOSSIER = str(Path(__file__).resolve().parent)
if _DOSSIER not in sys.path:
    sys.path.insert(0, _DOSSIER)
from aides_atelier import CarteCase                          # noqa: E402

#: Le ``<reverb>`` d'un morceau 3.0.4 de sa carte : sans ``model``.
ANCIEN = ('<song><reverb roomSize="1889785600" dampening="1932735232" '
          'width="2147483647" pan="0"><compressor attack="0" release="0" '
          'volume="-21474836" shape="-601295438" syncLevel="4"/></reverb>'
          '</song>')


class TestCeQueLeMorceauPorte(unittest.TestCase):

    def test_un_morceau_neuf(self):
        neuf = songmaster.new()
        self.assertEqual(mixer.Mix().song, neuf)
        self.assertEqual(songmaster.carried(neuf, "room"), 30)
        self.assertEqual(songmaster.carried(neuf, "damping"), 36)
        self.assertEqual(songmaster.carried(neuf, "width"), 50)
        self.assertEqual(songmaster.carried(neuf, "comp"), 0)
        self.assertEqual(songmaster.carried(neuf, "comp_ratio"), 64)
        self.assertEqual(songmaster.carried(neuf, "comp_attack"), 5)
        self.assertEqual(songmaster.model(neuf), 1)
        reglage = songmaster.reverb_settings(neuf)
        self.assertEqual(reglage, dsp.ReverbSettings(
            model=1, room_size=reglage.room_size, damping=reglage.damping,
            width=reglage.width, hpf=0.0, lpf=1.0, pan=0))
        self.assertAlmostEqual(reglage.room_size, 0.6, places=6)
        self.assertAlmostEqual(reglage.damping, 0.72, places=6)
        self.assertEqual(songmaster.compressor(neuf), dsp.MasterCompressor())

    def test_un_morceau_sans_modele_est_en_freeverb(self):
        ancien = songmaster.read(ET.fromstring(ANCIEN))
        self.assertEqual(songmaster.model(ancien), 0)
        self.assertEqual(songmaster.carried(ancien, "room"), 44)
        self.assertEqual(songmaster.carried(ancien, "damping"), 45)
        reglage = songmaster.reverb_settings(ancien)
        self.assertEqual(reglage.model, 0)
        self.assertAlmostEqual(reglage.room_size, 1889785600 / 2 ** 31)
        # Sans ``<audioCompressor>`` : celui d'un morceau neuf.
        self.assertEqual(songmaster.compressor(ancien),
                         dsp.MasterCompressor())
        self.assertEqual(ancien.reverb_compressor["volume"], "-21474836")

    def test_une_largeur_au_minimum_se_lit_au_maximum(self):
        racine = ET.fromstring(ANCIEN.replace('width="2147483647"',
                                              'width="-2147483648"'))
        self.assertEqual(songmaster.carried(songmaster.read(racine),
                                            "width"), 50)

    def test_le_neutre_ne_change_rien(self):
        ancien = songmaster.read(ET.fromstring(ANCIEN))
        self.assertEqual(songmaster.applied(ancien, mixer.DelugeMaster()),
                         ancien)
        self.assertEqual(songmaster.changes(ancien, mixer.DelugeMaster()), [])
        self.assertTrue(mixer.DelugeMaster().neutral())
        self.assertTrue(mixer.Mix(song=ancien).neutral(),
                        "ce que le morceau porte n'est pas un réglage")
        # Un cran égal à celui que le morceau porte ne récrit rien : la
        # valeur exacte du fichier reste (44 se relit de 1889785600).
        pareil = songmaster.applied(ancien, mixer.DelugeMaster(room=44))
        self.assertEqual(pareil.reverb["roomSize"], "1889785600")
        self.assertEqual(songmaster.changes(ancien,
                                            mixer.DelugeMaster(room=44)), [])

    def test_un_compresseur_que_le_fichier_tait_s_ecrit_entier(self):
        ancien = songmaster.read(ET.fromstring(ANCIEN))
        self.assertEqual(ancien.compressor, {})
        regle = songmaster.applied(ancien, mixer.DelugeMaster(comp=20))
        self.assertEqual(list(regle.compressor),
                         [cle for cle, _v in songmaster.AUDIO_COMPRESSOR])
        self.assertEqual(regle.compressor["ratio"], "1073741824")
        self.assertEqual(songmaster.carried(regle, "comp"), 20)

    def test_chaque_cran_se_relit(self):
        neuf = songmaster.new()
        for cle in songmaster.KEYS + songmaster.ADVANCED:
            haut = 127 if cle in songmaster.KNOBS else 50
            for cran in range(0, haut + 1):
                regle = songmaster.applied(
                    neuf, mixer.DelugeMaster(**{cle: cran}))
                self.assertEqual(songmaster.carried(regle, cle), cran,
                                 (cle, cran))

    def test_les_lois_de_la_machine(self):
        neuf = songmaster.new()
        regle = songmaster.applied(neuf, mixer.DelugeMaster(
            comp=25, room=45, comp_ratio=100, comp_hpf=20))
        self.assertEqual(regle.compressor["thresh"], str(64 << 24))
        self.assertEqual(regle.compressor["ratio"], str(100 << 24))
        self.assertEqual(regle.compressor["compHPF"], str(20 << 24))
        self.assertEqual(regle.reverb["roomSize"], str(int(45 / 50 * 2 ** 31)))
        self.assertEqual(songmaster.applied(neuf, mixer.DelugeMaster(
            comp=50)).compressor["thresh"], "2147483647")
        comp = songmaster.compressor(regle)
        self.assertEqual(comp.threshold, float(64 << 24))
        self.assertEqual(comp.ratio, float(100 << 24))
        self.assertAlmostEqual(songmaster.reverb_settings(regle).room_size,
                               int(45 / 50 * 2 ** 31) / 2 ** 31)
        # L'original n'a pas bougé.
        self.assertEqual(neuf, songmaster.new())

    def test_ce_qu_un_reglage_veut_dire(self):
        neuf = songmaster.new()
        rien = mixer.DelugeMaster()
        self.assertEqual(songmaster.describe(neuf, rien, "comp_ratio"),
                         "4 : 1")
        # ``rms_feedback.h`` : 0,5 + (e^(2k/128) − 1) × 10 ms ;
        # 50 + (e^(2k/128) − 1) × 50 ms — le bouton 5 d'un morceau neuf.
        self.assertEqual(songmaster.describe(neuf, rien, "comp_attack"),
                         "1,3 ms")
        self.assertEqual(songmaster.describe(neuf, rien, "comp_release"),
                         "54 ms")
        self.assertEqual(songmaster.describe(neuf, rien, "comp_blend"),
                         "100 %")
        self.assertEqual(songmaster.describe(neuf, rien, "comp"),
                         "au repos")
        self.assertEqual(songmaster.describe(neuf, rien, "comp_hpf"),
                         "éteint")


class TestLaColleEtLaTaille(unittest.TestCase):
    """Ce qui se règle s'entend : la colle par le moteur, la taille par la
    réverbération du calcul."""

    def test_la_colle_resserre_la_sortie(self):
        rng = np.random.default_rng(3)
        sr = mixer.SR
        bruit = rng.standard_normal((2 * sr, 2)) * 0.02
        bruit[sr // 2:sr] *= 12.0           # un passage fort
        pistes = {1: bruit.astype(np.float32)}

        def ecart(cran):
            mix = mixer.Mix()
            mix.master.deluge.comp = cran
            sortie = mixer.bounce(pistes, mix)
            fort = float(np.sqrt(np.mean(np.square(
                sortie[sr // 2 + 4000:sr]))))
            doux = float(np.sqrt(np.mean(np.square(
                sortie[sr + 8000:2 * sr]))))
            return 20 * np.log10(fort / doux)

        self.assertLess(ecart(40), ecart(0) - 3.0)

    def test_un_reglage_de_colle_garde_l_etat_du_compresseur(self):
        """``OutputStage.set`` : de nouveaux réglages, le même état — ce
        qu'il retient continue, au lieu de repartir comme un étage neuf."""
        t = np.arange(8192) / 44100.0
        son = np.vstack([np.sin(2 * np.pi * 200 * t)] * 2) * 2.0e9
        avant, apres = son[:, :4096], son[:, 4096:]
        doux = songmaster.compressor(songmaster.new(),
                                     mixer.DelugeMaster(comp=35))
        serre = songmaster.compressor(songmaster.new(),
                                      mixer.DelugeMaster(comp=45))
        etage = dsp.OutputStage(doux)
        etage.process(avant)
        etage.set(serre)
        suite = etage.process(apres)
        neuf = dsp.OutputStage(serre).process(apres)
        self.assertFalse(np.allclose(suite[:, :256], neuf[:, :256]))
        # Et les réglages pris sont bien les nouveaux : sur la durée, la
        # suite rejoint l'étage neuf.
        np.testing.assert_allclose(suite[:, -256:], neuf[:, -256:],
                                   rtol=0.02, atol=1e-3)

    def test_le_moteur_regle_sa_sortie_en_jouant(self):
        moteur = mixer.Engine()
        bloc = mixer.Engine.BLOCK
        moteur.load({1: (np.ones((8 * bloc, 2)) * 0.3).astype(np.float32)},
                    8 * bloc, True, 120.0)
        mix = mixer.Mix()
        moteur.set_mix(mix)
        moteur.read(4 * bloc)
        etage = moteur._stages["main"][0]
        mix.master.deluge.comp = 30
        moteur.set_mix(mix)
        moteur.read(bloc)
        self.assertIs(moteur._stages["main"][0], etage, "l'étage continue")
        self.assertEqual(moteur._stages["main"][1], songmaster.compressor(
            songmaster.new(), mixer.DelugeMaster(comp=30)))
        # L'écoute ne suit aucune sortie à part : seule la mesure le fait.
        self.assertEqual(list(moteur._stages), ["main"])

    def test_la_sortie_du_deluge_tourne_toujours(self):
        """Le fichier cesse de partir de la sortie du Deluge, puis y revient :
        elle a continué de tourner — l'écoute « deluge » et la bascule
        [Deluge] / [Nette] ne réveillent pas une machine au repos (relecture
        finale : la bascule fond sur une tranche)."""
        moteur = mixer.Engine()
        bloc = mixer.Engine.BLOCK
        moteur.load({1: (np.ones((8 * bloc, 2)) * 0.3).astype(np.float32)},
                    8 * bloc, True, 120.0)
        mix = mixer.Mix()
        moteur.set_mix(mix)
        moteur.read(2 * bloc)
        etage = moteur._stages["main"][0]
        mix.master.machine = False
        moteur.set_mix(mix)
        moteur.read(bloc)
        self.assertIs(moteur._stages["main"][0], etage)
        mix.master.machine = True
        moteur.set_mix(mix)
        moteur.read(bloc)
        self.assertIs(moteur._stages["main"][0], etage)
        self.assertEqual(list(moteur._stages), ["main"])


class TestLeMasterDuProjet(CarteCase):

    def _projet(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        projet.sections = [atelier.AtelierSection(
            name="Boucle", bars=2,
            cells={t.uid: "A" for t in projet.tracks})]
        return projet

    def _ecrire(self, projet, nom, reporte=False):
        spec = atelier.to_song_spec(projet, nom, sd=self.sd, lib=self.lib,
                                    report_mix=reporte)
        res = songwriter.write_song(self.sd, spec, apply=True)
        return self.sd.abs(res.rel)

    @staticmethod
    def _queue(audio, depuis: int) -> float:
        return float(np.sum(np.square(np.asarray(audio[depuis:],
                                                 dtype=np.float64))))

    def test_la_taille_allonge_la_queue(self):
        projet = self._projet()
        parts, _b, mesures = atelier.section_parts(projet, 0)
        uid = next(t.uid for t in projet.tracks if not t.is_drums)
        projet.mix.strip(uid).deluge.reverb = 40
        projet.mix.master.deluge.room = 10
        # Le même cache d'une écoute à l'autre : une taille changée refait
        # la piste.
        cache: dict = {}
        petite = atelier.raw_tracks(atelier.passage(projet, parts, mesures),
                                    sd=self.sd, cache=cache)[uid]
        projet.mix.master.deluge.room = 48
        grande = atelier.raw_tracks(atelier.passage(projet, parts, mesures),
                                    sd=self.sd, cache=cache)[uid]
        fin = int(mesures * 4 * 60.0 / projet.style.tempo() * 44100)
        self.assertGreater(self._queue(grande, fin),
                           self._queue(petite, fin) * 2.0)

    def test_le_passage_porte_la_reverberation_du_morceau(self):
        projet = self._projet()
        parts, _b, mesures = atelier.section_parts(projet, 0)
        self.assertEqual(atelier.passage(projet, parts, mesures).reverb,
                         songmaster.reverb_settings(songmaster.new()))
        projet.mix.song = songmaster.read(ET.fromstring(ANCIEN))
        self.assertEqual(atelier.passage(projet, parts, mesures).reverb.model,
                         0)

    def test_un_morceau_de_la_carte_garde_les_siens(self):
        chemin = self._ecrire(self._projet(), "ORIGINE")
        texte = chemin.read_text(encoding="utf-8")
        debut = texte.index("<reverb")
        fin = texte.index(">", debut)
        texte = texte[:debut] + ('<reverb roomSize="1889785600" '
                                 'dampening="1932735232" width="2147483647" '
                                 'hpf="0" pan="0"') + texte[fin:]
        # Et une pompe de la réverbération réglée à la main (volume >= 0).
        pompe = texte.index('volume="-21474836"', debut)
        texte = texte[:pompe] + 'volume="429496729"' \
            + texte[pompe + len('volume="-21474836"'):]
        chemin.write_text(texte, encoding="utf-8")
        projet = atelier.from_song(Song.load(chemin), self.sd)
        self.assertEqual(projet.mix.song.reverb_compressor["volume"],
                         "429496729")
        self.assertEqual(songmaster.model(projet.mix.song), 0)
        self.assertEqual(songmaster.carried(projet.mix.song, "room"), 44)
        self.assertTrue(projet.mix.neutral())
        # Rebâti, il les garde : le même Freeverb, la même taille.
        projet.style.bpm = float(projet.style.bpm) + 1.0
        self.assertEqual(atelier.writing_mode(projet), "rewrite")
        recrit = Song.load(self._ecrire(projet, "RECRIT")).doc.root
        relu = songmaster.read(recrit)
        self.assertEqual(songmaster.model(relu), 0)
        # Écrit en toutes lettres : aucune version ne le relira autrement.
        self.assertEqual(relu.reverb.get("model"), "0")
        self.assertEqual(relu.reverb["roomSize"], "1889785600")
        self.assertEqual(relu.reverb["dampening"], "1932735232")
        self.assertEqual(relu.reverb_compressor["volume"], "429496729")

    def test_la_page_morceaux_joue_la_reverberation_du_fichier(self):
        from delugeapp.core import daw

        chemin = self._ecrire(self._projet(), "PAGE")
        self.assertEqual(daw.from_deluge(chemin).reverb,
                         songmaster.reverb_settings(songmaster.new()))
        texte = chemin.read_text(encoding="utf-8")
        debut = texte.index("<reverb")
        fin = texte.index(">", debut)
        texte = texte[:debut] + ('<reverb roomSize="1889785600" '
                                 'dampening="1932735232" width="2147483647" '
                                 'pan="0"') + texte[fin:]
        chemin.write_text(texte, encoding="utf-8")
        reverb = daw.from_deluge(chemin).reverb
        self.assertEqual(reverb.model, 0)
        self.assertAlmostEqual(reverb.room_size, 1889785600 / 2 ** 31)

    def test_ils_s_ecrivent_dans_le_morceau(self):
        projet = self._projet()
        projet.mix.master.deluge.comp = 20
        projet.mix.master.deluge.room = 45
        projet.mix.master.deluge.comp_attack = 30
        # Sans report : le morceau garde ce qu'il porte.
        tel = songmaster.read(Song.load(self._ecrire(projet, "TEL")).doc.root)
        self.assertEqual(tel, songmaster.new())
        racine = Song.load(self._ecrire(projet, "MASTER", reporte=True)) \
            .doc.root
        relu = songmaster.read(racine)
        self.assertEqual(songmaster.carried(relu, "comp"), 20)
        self.assertEqual(songmaster.carried(relu, "room"), 45)
        self.assertEqual(songmaster.carried(relu, "comp_attack"), 30)
        self.assertEqual(songmaster.carried(relu, "damping"), 36)
        self.assertEqual(songmaster.model(relu), 1)
        # Le sous-élément de la pompe de la réverbération est gardé.
        self.assertEqual(relu.reverb_compressor,
                         dict(songmaster.REVERB_COMPRESSOR))


class TestLaPompeDeLaReverberation(unittest.TestCase):
    """``AudioEngine::updateReverbParams`` (firmware 1.3.0, l.1477-1546 ;
    ``fiche_pompe_reverb.md``) : la réverbération du morceau pompe avec
    l'élément le plus réverbéré de **tout** le morceau — un synthé, l'étage
    d'un kit, une rangée — au-dessus de l'envoi du morceau."""

    @staticmethod
    def _son(envoi=None, pompe=0):
        from delugeapp.core.fixedpoint import from_display
        from delugeapp.core.model import PatchCable, SynthPreset

        son = SynthPreset.new("POMPE").sound
        if envoi is not None:
            son.set_param("reverbAmount", from_display(envoi))
        if pompe:
            son.patch_cables.append(PatchCable(
                "compressor", "volumePostReverbSend",
                PatchCable.amount_from_display(pompe)))
        return son

    def test_le_plus_reverbere_est_elu(self):
        from delugeapp.core import render

        faible, fort = self._son(10, pompe=20), self._son(30, pompe=40)
        pompe = render.reverb_pump([faible, fort])
        self.assertEqual(pompe.depth, fort.patch_cables[-1].amount)
        self.assertEqual(pompe.attack, fort.comp_attack)
        # Le plus réverbéré sans câble : pas de pompe, même si un autre en a.
        self.assertIsNone(render.reverb_pump([faible, self._son(30)]))
        # À égalité, le premier.
        egal = self._son(10, pompe=5)
        self.assertEqual(render.reverb_pump([faible, egal]).depth,
                         faible.patch_cables[-1].amount)

    def test_sans_rien_au_dessus_du_morceau_rien_ne_pompe(self):
        from delugeapp.core import render

        muet = self._son(pompe=30)
        muet.set_param("reverbAmount", -(1 << 31))
        self.assertIsNone(render.reverb_pump([muet]))
        self.assertIsNone(render.reverb_pump([]))

    def test_l_etage_d_un_kit_peut_etre_elu(self):
        from delugeapp.core import render
        from delugeapp.core.fixedpoint import from_display
        from delugeapp.core.model import Kit, KitRow

        kit = Kit(name="K", rows=[KitRow("KICK", self._son(5, pompe=10))],
                  params={"reverbAmount": from_display(40),
                          "sidechainCompressorVolume": from_display(30)})
        pompe = render.reverb_pump([self._son(20, pompe=10), kit,
                                    kit.rows[0].sound])
        self.assertEqual(pompe.depth, (from_display(30) >> 2) + (1 << 29))
        self.assertEqual(pompe.attack, kit.comp_attack)
        # Une rangée peut l'être aussi.
        kit.params["reverbAmount"] = from_display(1)
        kit.rows[0].sound.set_param("reverbAmount", from_display(45))
        self.assertEqual(render.reverb_pump([kit, kit.rows[0].sound]).depth,
                         kit.rows[0].sound.patch_cables[-1].amount)

    def test_le_mode_manuel(self):
        from delugeapp.core import render

        manuel = dict(songmaster.REVERB_COMPRESSOR, volume="429496729")
        pompe = render.reverb_pump([self._son(30, pompe=40)], manuel)
        self.assertEqual(pompe.depth, 429496729)
        self.assertEqual(pompe.shape, int(manuel["shape"]))
        self.assertIsNone(render.reverb_pump([self._son(30, pompe=40)],
                                             dict(manuel, volume="0")))
        auto = dict(songmaster.REVERB_COMPRESSOR)
        self.assertIsNotNone(render.reverb_pump([self._son(30, pompe=40)],
                                                auto))

    def test_la_loi_de_la_pompe(self):
        """``(pv >> 15)·(pv >> 14)`` sur 2²⁹ : 1 au repos ; à profondeur
        2³⁰, un coup plein la creuse jusqu'au silence."""
        from delugeapp.core import render

        pompe = render.ReverbPump(1 << 30, -601295438, 327244, 936, 6)
        n = 40 * dsp.BLOCK
        self.assertIsNone(render._pump_gain(pompe, [0] * 40, 120.0, n))
        coups = [0] * 40
        coups[5] = (1 << 31) - 1
        gain = render._pump_gain(pompe, coups, 120.0, n)
        np.testing.assert_array_equal(gain[:5 * dsp.BLOCK], 1.0)
        self.assertLess(float(np.min(gain)), 0.05)
        self.assertGreaterEqual(float(np.min(gain)), 0.0)
        # Un seul creux : après le plus bas, la relâche ne fait que monter.
        creux = int(np.argmin(gain))
        self.assertTrue(np.all(np.diff(gain[creux:]) >= 0.0))

    def test_un_son_sans_forme_prend_celle_du_firmware(self):
        """``Sound::createParamManagerForLoading`` (sound.cpp l.3299) : un
        son chargé sans ``compressorShape`` a la forme 2147483647."""
        from delugeapp.core import render

        sans = self._son(30, pompe=40)
        sans.params.pop("compressorShape", None)
        self.assertEqual(render.reverb_pump([sans]).shape, 2147483647)
        coups = [0] * 40
        coups[2] = 1 << 30
        avec = self._son(30, pompe=40)
        avec.set_param("compressorShape", 2147483647)
        np.testing.assert_array_equal(
            render._sidechain_source(sans, coups, 120.0),
            render._sidechain_source(avec, coups, 120.0))


class TestLaPompeGlobaleALEcoute(CarteCase):

    def _projet(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib)
        projet.sections = [projet.sections[atelier.fullest_section(projet)]]
        projet.sections[0].bars = 2
        return projet

    def test_une_piste_pompe_la_reverberation_d_une_autre(self):
        projet = self._projet()
        parts, _b, mesures = atelier.section_parts(projet, 0)
        passage = atelier.passage(projet, parts, mesures)
        synthes = [t.uid for t in passage.tracks if t.kind == "synth"]
        self.assertGreaterEqual(len(synthes), 2)
        forte, autre = synthes[:2]
        # La batterie envoie déjà au sidechain : régler la pompe d'une piste
        # ne change pas les coups, seulement la pompe de la réverbération.
        batterie = next(t for t in projet.tracks if t.is_drums)
        for rangee in batterie.kit.rows:
            rangee.sound.side_chain_send = (1 << 31) - 1
        coups = atelier._passage_hits(atelier.passage(projet, parts, mesures))
        self.assertTrue(coups)
        projet.mix.strip(forte).deluge.reverb = 45
        projet.mix.strip(autre).deluge.reverb = 20
        cache: dict = {}
        avant = atelier.raw_tracks(atelier.passage(projet, parts, mesures),
                                   sd=self.sd, cache=cache)[autre]
        projet.mix.strip(forte).deluge.duck = 40
        passage = atelier.passage(projet, parts, mesures)
        self.assertIsNotNone(passage.reverb_pump)
        self.assertEqual(atelier._passage_hits(passage), coups)
        apres = atelier.raw_tracks(passage, sd=self.sd, cache=cache)[autre]
        self.assertIsNot(apres, avant)
        self.assertGreater(float(np.max(np.abs(apres - avant))), 1e-4,
                           "la réverbération de l'autre piste pompe")


if __name__ == "__main__":
    unittest.main()
