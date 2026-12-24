# -*- coding: utf-8 -*-
"""Tests de l'atelier du compositeur et de ce qui le porte.

* le format des notes du firmware 1.3 (``noteDataWithSplitProb``) et les
  pistes MIDI et CV, lues et écrites ;
* les variantes de son **dans le style** (:func:`synthgen.style_variations`) ;
* les variations de clips (:mod:`delugeapp.core.variation`) ;
* le projet de l'atelier (:mod:`delugeapp.core.atelier`) ;
* l'ajout à un morceau sans rien en réécrire (:mod:`delugeapp.core.songinsert`) ;
* le jeu calé sur l'horloge de la machine (:class:`delugelink.Transport`).

Sans carte réelle ni Qt : chaque test fabrique sa carte jetable.

    python -m unittest tests.test_atelier -v
"""

from __future__ import annotations

import tempfile
import threading
import time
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

from delugeapp.core import (accomp, atelier, conditions, db, dxml,  # noqa: E402
                            genres, midiport, mixer, render, rhythm, scan,
                            sdcard, songinsert, songwriter, synthgen,
                            theory, variation, wav)
from delugeapp.core.delugelink import DelugeLink, Transport  # noqa: E402
from delugeapp.core.fixedpoint import to_display  # noqa: E402
from delugeapp.core.model import (NOTE_BLOBS, Note, NoteRow, Song,  # noqa: E402
                                  decode_notes, encode_notes, note_blob_tag)


import sys as _sys                                           # noqa: E402

# Les aides partagées (``tests/aides_atelier.py``), par leur nom : ``unittest
# discover -s tests`` charge les modules à plat, pytest en paquet.
_DOSSIER = str(Path(__file__).resolve().parent)
if _DOSSIER not in _sys.path:
    _sys.path.insert(0, _DOSSIER)
from aides_atelier import CarteCase, _carte                  # noqa: E402


# --------------------------------------------------------------------------- #
# Le format 1.3 et les pistes MIDI et CV
# --------------------------------------------------------------------------- #

class TestNotesDuFirmware13(unittest.TestCase):
    """Un morceau enregistré par la 1.3 range ses notes dans
    ``noteDataWithSplitProb`` : sans le lire, chaque morceau que
    l'utilisateur enregistrera désormais paraîtrait vide."""

    def test_la_disposition_est_celle_du_firmware(self):
        """``NoteRow::writeToFile`` : pos(8) longueur(8) vélocité(2) lift(2)
        probabilité(2) itération(4) fill(2) — 20 = toujours, 0000 = aucune
        itération."""
        blob = ("0x" + "00000060" + "00000030" + "64" + "40" + "14"
                + "0000" + "00"
                + "000000C0" + "00000018" + "50" + "28" + "0A" + "0203"
                + "01")
        notes = decode_notes(blob, width=28)
        self.assertEqual([(n.pos, n.length, n.velocity, n.lift, n.condition)
                          for n in notes],
                         [(96, 48, 100, 64, 20), (192, 24, 80, 40, 10)])
        self.assertEqual((notes[1].iterance, notes[1].fill), (0x0203, 1))

    def test_aller_retour_a_28_caracteres(self):
        notes = [Note(pos=0, length=96, velocity=100),
                 Note(pos=384, length=12, velocity=1, condition=5, lift=90)]
        blob = encode_notes(notes, width=28)
        self.assertEqual(len(blob), 2 + 28 * len(notes))
        back = decode_notes(blob, width=28)
        self.assertEqual([(n.pos, n.length, n.velocity, n.condition, n.lift)
                          for n in back],
                         [(0, 96, 100, 20, 64), (384, 12, 1, 5, 90)])

    def test_un_octet_c1_2_garde_son_sens_en_1_3(self):
        """L'octet de condition d'un morceau c1.2, en 28 caractères, comme
        le relit ``NoteRow::readFromFile`` du firmware 1.3 : 0 remplissage,
        128 sauf remplissage, 21 à 55 une itération de l'ancien menu, et le
        bit 7 d'une probabilité (« suit la précédente ») gardé.

        Corrigé le 13 novembre 2026 : ce test prenait un octet ≥ 0x80 pour
        une itération d'avant 1.3, et le faisait jouer toujours."""
        def champs(condition):
            blob = encode_notes([Note(pos=0, length=24,
                                      condition=condition)], width=28)[2:]
            return blob[20:22], blob[22:26], blob[26:28]

        self.assertEqual(champs(0x86), ("86", "0000", "00"))
        self.assertEqual(champs(0), ("14", "0000", "02"))
        self.assertEqual(champs(128), ("14", "0000", "01"))
        self.assertEqual(champs(21), ("14", "0201", "00"))   # 1 sur 2
        self.assertEqual(champs(26), ("14", "0401", "00"))   # 1 sur 4
        self.assertEqual(champs(10), ("0A", "0000", "00"))   # 50 %

    def test_chaque_balise_se_lit(self):
        notes = [Note(pos=24, length=12, velocity=90)]
        for tag, width in NOTE_BLOBS:
            el = dxml.loads(b'<noteRow y="60" />').root
            if width == 26:
                el.set(tag, "0x" + "00000018" + "0000000C" + "5A" + "40"
                       + "14" + "00" + "00")
            else:
                el.set(tag, encode_notes(notes, with_lift=width != 20,
                                         width=width if width != 26
                                         else None))
            row = NoteRow.from_xml(el)
            self.assertEqual([(n.pos, n.length, n.velocity)
                              for n in row.notes], [(24, 12, 90)], tag)

    def test_la_balise_suit_la_version_du_morceau(self):
        """``noteDataWithLift`` n'est lu que sous c1.3.0 ; les versions
        officielles passent avant les communautaires."""
        self.assertEqual(note_blob_tag("c1.3.0")[0], "noteDataWithSplitProb")
        self.assertEqual(note_blob_tag("c1.4.0-beta")[0],
                         "noteDataWithSplitProb")
        for version in ("c1.2.1", "c1.3.0-alpha", "4.1.4", "3.0.4", ""):
            self.assertEqual(note_blob_tag(version)[0], "noteDataWithLift",
                             version)


class TestPistesMidiEtCV(CarteCase):
    """Les pistes MIDI et CV, écrites comme la machine les écrit."""

    def _spec(self, tracks, rows=None):
        rows = rows or {60: [Note(pos=0, length=96, velocity=100)]}
        clips = [songwriter.ClipSpec(track=i, length=songwriter.BAR,
                                     rows=rows, name="Essai")
                 for i in range(len(tracks))]
        return songwriter.SongSpec(name="MIDI CV", tracks=tracks, clips=clips)

    def test_une_piste_midi_et_une_piste_cv(self):
        spec = self._spec([songwriter.midi_track(5), songwriter.cv_track(2)])
        res = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(res.applied, res.error)
        texte = self.sd.abs(res.rel).read_text(encoding="utf-8")
        # Le canal 5 de l'écran s'écrit 4 ; CV 2 s'écrit 1.
        self.assertIn('<midi\n\t\t\tchannel="4"\n\t\t\tsuffix="-1"', texte)
        self.assertIn('<cvChannel\n\t\t\tchannel="1"', texte)
        self.assertNotIn("presetName=\"MIDI", texte)
        song = Song.load(self.sd.abs(res.rel))
        kinds = sorted((c.kind, c.channel) for c in song.clips)
        self.assertEqual(kinds, [("cv", 1), ("midi", 4)])
        self.assertEqual(sorted((i["kind"], i.get("channel"))
                                for i in song.instruments),
                         [("cv", 1), ("midi", 4)])
        for clip in song.clips:
            self.assertEqual(clip.note_count, 1)

    def test_deux_pistes_midi_sur_le_meme_canal(self):
        """La seconde prend un suffixe, que son clip cite."""
        spec = self._spec([songwriter.midi_track(3), songwriter.midi_track(3)])
        res = songwriter.write_song(self.sd, spec, apply=True)
        song = Song.load(self.sd.abs(res.rel))
        self.assertEqual(sorted(i["suffix"] for i in song.instruments),
                         [-1, 0])
        self.assertEqual(sorted(c.suffix for c in song.clips), [-1, 0])

    def test_l_arpegiateur_porte_ses_reglages(self):
        """Sans ``soundParams``, l'arpégiateur d'un clip MIDI garde ses
        réglages propres (relevé sur « O Coast », c1.2.1)."""
        doc = songwriter.build(self._spec([songwriter.midi_track(1)]))
        clip = doc.root.find("sessionClips")[0]
        arp = clip.find("arpeggiator")
        self.assertEqual(arp.get("gate"), "0")
        self.assertEqual(arp.get("arpMode"), "off")
        self.assertIsNone(clip.find("soundParams"))


# --------------------------------------------------------------------------- #
# Les variantes de son dans le style
# --------------------------------------------------------------------------- #

class TestVariantesDansLeStyle(unittest.TestCase):
    """Le même son, un curseur poussé ; ou un seul aspect tiré à nouveau."""

    GENRES = ("acid", "techno", "house", "ambient", "dnb", "synthwave")

    def _sig(self, preset):
        s = preset.sound
        out = {"p." + k: to_display(v) for k, v in s.params.items()}
        for name in ("env1", "env2"):
            env = getattr(s, name)
            for field in ("attack", "decay", "sustain", "release"):
                out["%s.%s" % (name, field)] = to_display(getattr(env, field))
        out.update(osc1=s.osc1.type, osc2=s.osc2.type, mode=s.mode,
                   lpf=s.lpf_mode, poly=s.polyphonic, unison=s.unison_num,
                   cables=tuple(sorted((c.source, c.destination)
                                       for c in s.patch_cables)))
        return out

    def _diff(self, a, b):
        return {k for k in set(a) | set(b) if a.get(k) != b.get(k)}

    def test_plus_sale_reste_le_meme_son(self):
        """Mesuré avant les tirages nommés : 18 réglages changés en médiane
        et la structure du son dans 584 cas sur 660. Désormais, ni forme
        d'onde, ni moteur, ni câble ne bouge."""
        for genre in self.GENRES:
            for role in ("bass", "lead", "pad"):
                for seed in range(4):
                    base = synthgen.GenOptions(genre=genre, role=role,
                                               seed=seed)
                    poussee = synthgen.nudged(base, "Plus sale")
                    changed = self._diff(
                        self._sig(synthgen.generate(base)),
                        self._sig(synthgen.generate(poussee)))
                    self.assertFalse(changed & {"osc1", "osc2", "mode",
                                                "poly", "cables", "unison"},
                                     (genre, role, seed, changed))
                    self.assertLessEqual(len(changed), 5)

    def test_les_poussees_vont_dans_leur_sens(self):
        sens = {"Plus brillant": ("p.lpfFrequency", 1),
                "Plus sombre": ("p.lpfFrequency", -1),
                "Plus sale": ("p.lpfResonance", 1),
                "Plus d'espace": ("p.reverbAmount", 1),
                "Plus sec": ("p.reverbAmount", -1)}
        for genre in self.GENRES:
            for seed in range(3):
                base = synthgen.GenOptions(genre=genre, role="lead",
                                           seed=seed)
                ref = self._sig(synthgen.generate(base))
                for label, (key, direction) in sens.items():
                    var = self._sig(synthgen.generate(
                        synthgen.nudged(base, label)))
                    self.assertGreaterEqual((var[key] - ref[key])
                                            * direction, 0,
                                            (genre, label))

    def test_un_curseur_en_butee_ne_donne_rien(self):
        base = synthgen.GenOptions(genre="techno", brightness=1.0, seed=1)
        self.assertIsNone(synthgen.nudged(base, "Plus brillant"))
        self.assertIsNotNone(synthgen.nudged(base, "Plus sombre"))

    def test_un_autre_filtre_ne_touche_que_le_filtre(self):
        for genre in self.GENRES:
            base = synthgen.GenOptions(genre=genre, role="bass", seed=5)
            changed = self._diff(
                self._sig(synthgen.generate(base)),
                self._sig(synthgen.generate(
                    synthgen.rerolled(base, "filtre", 99))))
            self.assertTrue(changed <= {"p.lpfFrequency", "p.lpfResonance",
                                        "p.hpfFrequency", "lpf",
                                        "p.sampleRateReduction",
                                        "p.bitCrush"}, (genre, changed))

    def test_les_variantes_sont_reproductibles_et_jouables(self):
        base = synthgen.GenOptions(genre="house", role="pad", seed=4,
                                   name="VELOURS PAD")
        a = synthgen.style_variations(base, 8, seed=11)
        b = synthgen.style_variations(base, 8, seed=11)
        self.assertEqual(len(a), 8)
        self.assertEqual([v.label for v in a], [v.label for v in b])
        self.assertEqual([self._sig(v.preset) for v in a],
                         [self._sig(v.preset) for v in b])
        noms = [v.preset.name for v in a]
        self.assertEqual(len(set(noms)), 8, noms)
        for variant in a:
            self.assertGreaterEqual(variant.preset.sound.display("volume"),
                                    synthgen.MIN_VOLUME)
        # Aspects et directions en alternance.
        self.assertIn(a[0].changed, synthgen.VARIABLE_FACETS)
        self.assertIn(a[1].changed, synthgen.NUDGES)

    def test_une_variante_reste_dans_le_profil(self):
        """La coupure d'une variante reste dans l'intervalle du genre pour
        le rôle : c'est ce qui la garde dans le style, quand ``mutate``
        déplace tout sans le connaître."""
        for genre in self.GENRES:
            profil = genres.genre(genre).for_role("bass")
            low, high = profil.cutoff
            base = synthgen.GenOptions(genre=genre, role="bass", seed=2)
            for variant in synthgen.style_variations(base, 8, seed=3):
                coupure = variant.preset.sound.display("lpfFrequency")
                self.assertTrue(low - 1 <= coupure <= max(high, 18) + 1,
                                (genre, variant.label, coupure))


class TestGarderEtRetoucher(unittest.TestCase):
    """Une nouvelle graine qui garde des aspects ; une retouche qui garde
    les retouches faites à la main (générateur, 13 novembre 2026)."""

    GENRES = TestVariantesDansLeStyle.GENRES
    _sig = TestVariantesDansLeStyle._sig
    _diff = TestVariantesDansLeStyle._diff

    GROUPES = {
        "filtre": {"p.lpfFrequency", "p.lpfResonance", "p.hpfFrequency",
                   "lpf", "p.sampleRateReduction", "p.bitCrush"},
        "enveloppes": {"%s.%s" % (e, f) for e in ("env1", "env2")
                       for f in ("attack", "decay", "sustain", "release")},
        "timbre": {"osc1", "osc2"},
    }

    def test_un_aspect_garde_ne_bouge_pas_et_le_reste_change(self):
        """Mesuré sur 22 genres × 10 rôles × 3 graines : l'aspect gardé n'a
        jamais bougé, et le reste du son a changé à chaque fois."""
        for genre in self.GENRES:
            for role in ("bass", "lead", "pad", "pluck"):
                base = synthgen.GenOptions(genre=genre, role=role, seed=3)
                avant = self._sig(synthgen.generate(base))
                for garde, champs in self.GROUPES.items():
                    autre = synthgen.reseeded(base, 1003, keep=(garde,))
                    apres = self._sig(synthgen.generate(autre))
                    change = self._diff(avant, apres)
                    self.assertFalse(change & champs, (genre, role, garde))
                    self.assertTrue(change - champs, (genre, role, garde))

    def test_une_graine_propre_suit_l_aspect_garde(self):
        base = synthgen.rerolled(
            synthgen.GenOptions(genre="acid", seed=5), "filtre", 77)
        self.assertEqual(synthgen.facet_seed(base, "filtre"), 77)
        self.assertEqual(synthgen.facet_seed(base, "timbre"), 5)
        garde = synthgen.reseeded(base, 9, keep=("filtre", "timbre"))
        self.assertEqual(garde.seed, 9)
        self.assertEqual(garde.facets, {"filtre": 77, "timbre": 5})
        # Sans rien garder, chaque aspect suit la nouvelle graine.
        self.assertEqual(synthgen.reseeded(base, 9).facets, {})
        self.assertEqual(base.facets, {"filtre": 77})     # intact
        with self.assertRaises(ValueError):
            synthgen.reseeded(base, 9, keep=("couleur",))

    def test_au_hasard_rend_ses_reglages(self):
        """« Au hasard » garde ses réglages : on peut ensuite retoucher le
        son dans son style."""
        for seed in range(6):
            options = synthgen.random_options(seed=seed)
            self.assertEqual(self._sig(synthgen.generate(options)),
                             self._sig(synthgen.randomize(seed=seed)))

    def test_une_retouche_garde_les_retouches_a_la_main(self):
        from delugeapp.core import soundedit

        base = synthgen.GenOptions(genre="techno", role="bass", seed=4)
        genere = synthgen.generate(base).sound
        retouche = soundedit.copy_sound(genere)
        retouche.name = "MA BASSE"
        soundedit.set_value(retouche, "reverbAmount",
                            soundedit.value(genere, "reverbAmount") + 9)
        sombre = synthgen.nudged(base, "Plus sombre")
        obtenu = synthgen.restyled(base, sombre, retouche).sound
        attendu = synthgen.generate(sombre).sound
        self.assertEqual(obtenu.name, "MA BASSE")
        self.assertEqual(soundedit.value(obtenu, "reverbAmount"),
                         soundedit.value(attendu, "reverbAmount") + 9)
        self.assertEqual(soundedit.value(obtenu, "lpfFrequency"),
                         soundedit.value(attendu, "lpfFrequency"))
        self.assertLess(soundedit.value(obtenu, "lpfFrequency"),
                        soundedit.value(genere, "lpfFrequency") + 1)
        # Sans retouche, c'est le son des nouveaux réglages, tel quel.
        self.assertEqual(self._sig(synthgen.restyled(base, sombre)),
                         self._sig(synthgen.generate(sombre)))


# --------------------------------------------------------------------------- #
# Les conditions des notes (13 novembre 2026)
# --------------------------------------------------------------------------- #

class TestLesConditionsDesNotes(unittest.TestCase):
    """Probabilité, itération, remplissage : les règles du firmware 1.3
    (``instrument_clip.cpp``, ``iterance.h``, ``iterance_migration.cpp``)."""

    def test_l_octet_c1_2_comme_le_relit_le_firmware(self):
        sur = conditions.iterance
        self.assertEqual(conditions.from_legacy(21), (100, sur(2, 1), 0))
        self.assertEqual(conditions.from_legacy(24), (100, sur(3, 2), 0))
        self.assertEqual(conditions.from_legacy(26), (100, sur(4, 1), 0))
        self.assertEqual(conditions.from_legacy(55), (100, sur(8, 8), 0))
        self.assertEqual(conditions.from_legacy(0), (100, 0, conditions.FILL))
        self.assertEqual(conditions.from_legacy(128),
                         (100, 0, conditions.NOT_FILL))
        self.assertEqual(conditions.from_legacy(10), (50, 0, 0))
        self.assertEqual(conditions.from_legacy(0x86), (30, 0, 0))
        self.assertEqual(conditions.from_legacy(20), (100, 0, 0))
        # Chaque itération de l'ancien menu fait l'aller-retour.
        for byte in range(21, 56):
            self.assertEqual(conditions.legacy_byte(
                *conditions.from_legacy(byte)), byte)
        # Une probabilité ne devient jamais 0, le remplissage d'un c1.2.
        self.assertEqual(conditions.probability_byte(1), 1)
        self.assertEqual(conditions.legacy_byte(2), 1)
        # Une itération que l'ancien menu ignore : la note joue toujours.
        self.assertEqual(conditions.legacy_byte(
            100, (4 << 8) | 0b101), 20)

    def test_l_iteration_compte_les_repetitions(self):
        un, deux = (accomp.NoteEvent(0, 1, 60, 90, iterance=conditions
                                     .iterance(2, s)) for s in (1, 2))
        joue = [[e is un for e in conditions.playing([un, deux], r)]
                for r in range(4)]
        self.assertEqual(joue, [[True], [False], [True], [False]])
        premiere = accomp.NoteEvent(0, 1, 60, 90, iterance=(0 << 8) | 1)
        derniere = accomp.NoteEvent(0, 1, 62, 90, iterance=(0 << 8) | 2)
        self.assertEqual(conditions.playing([premiere, derniere], 0),
                         [premiere])
        self.assertEqual(conditions.playing([premiere, derniere], 3,
                                            ending=True), [derniere])

    def test_le_remplissage_attend_le_bouton(self):
        fill = accomp.NoteEvent(0, 1, 60, 90, fill=conditions.FILL)
        sauf = accomp.NoteEvent(0, 1, 62, 90, fill=conditions.NOT_FILL)
        self.assertEqual(conditions.playing([fill, sauf], 0), [sauf])
        self.assertEqual(conditions.playing([fill, sauf], 0,
                                            fill_held=True), [fill])

    def test_le_hasard_suit_les_regles_du_firmware(self):
        import random

        rng = random.Random(4)
        a = accomp.NoteEvent(0, 1, 60, 90, probability=25)
        b = accomp.NoteEvent(0, 1, 64, 90, probability=25)
        c = accomp.NoteEvent(0, 1, 67, 90, probability=30)
        d = accomp.NoteEvent(0, 1, 72, 90, probability=70)
        e = accomp.NoteEvent(0, 1, 60, 90, probability=50)
        f = accomp.NoteEvent(0, 1, 64, 90, probability=50)
        ensemble, seule, total = 0, 0, 2000
        for _ in range(total):
            # Même probabilité, même instant : un seul tirage.
            joue = conditions.playing([a, b], 0, rng)
            self.assertIn(len(joue), (0, 2))
            ensemble += bool(joue)
            # 30 % + 70 % : exactement une note — et 50 % + 50 % aussi
            # (« somme à 100 % », qui passe avant le tirage partagé).
            joue = conditions.playing([c, d], 0, rng)
            self.assertEqual(len(joue), 1)
            seule += joue[0] is c
            self.assertEqual(len(conditions.playing([e, f], 0, rng)), 1)
        self.assertAlmostEqual(ensemble / total, 0.25, delta=0.04)
        self.assertAlmostEqual(seule / total, 0.3, delta=0.04)
        # Sans hasard (un export MIDI), toute note incertaine joue.
        self.assertEqual(len(conditions.playing([a, b, c], 0)), 3)

    def test_une_relance_de_deux_notes_joue_entiere(self):
        """Deux notes ajoutées au même instant, à 50 % chacune, feraient
        100 % : la machine n'en jouerait qu'une. « vivante » les met à
        45 %, et elles partagent un seul tirage."""
        import random

        accords = [accomp.NoteEvent(bar * 16.0, 15.5, note, 80)
                   for bar in range(4) for note in (57, 64)]
        out = variation.vary_part(accords, "vivante", part="Accords", bars=4,
                                  seed=1)
        ajoutees = [e for e in out if e.probability < 100
                    and (e.start, e.note) not in {(a.start, a.note)
                                                  for a in accords}]
        self.assertTrue(ajoutees)
        self.assertEqual({e.probability for e in ajoutees}, {45})
        rng = random.Random(3)
        moment = ajoutees[0].start
        groupe = [e for e in out if e.start == moment]
        for _ in range(200):
            self.assertIn(len(conditions.playing(groupe, 0, rng)),
                          (0, len(groupe)))

    def test_ce_qu_il_faut_ecouter_d_un_clip(self):
        coups = [rhythm.Step(pos=0), rhythm.Step(
            pos=4, iterance=conditions.iterance(4, 4))]
        self.assertEqual(conditions.cycle(coups), 4)
        self.assertEqual(conditions.cycle([rhythm.Step(pos=0,
                                                       probability=50)]), 2)
        self.assertEqual(conditions.cycle([rhythm.Step(pos=0)]), 1)
        self.assertEqual(conditions.cycle(coups, limit=2), 2)


class TestLesConditionsDansLAtelier(CarteCase):
    """Poser une condition, l'entendre, l'écrire, la relire."""

    def _projet(self):
        projet = atelier.new_project(atelier.Style(genre="techno", seed=3),
                                     sd=self.sd, lib=self.lib)
        batterie = next(t for t in projet.tracks if t.is_drums)
        clip = batterie.clips[0]
        return projet, batterie, clip

    def test_poser_et_relire_une_condition(self):
        projet, batterie, clip = self._projet()
        kick = rhythm.cell(clip.pattern.tracks["Kick"][0])
        moitie = conditions.Condition(probability=50)
        self.assertEqual(atelier.condition_at(projet, batterie.uid, clip.key,
                                              "Kick", kick),
                         conditions.Condition())
        avant = atelier.clip_conditions(clip)
        self.assertTrue(atelier.set_hit_condition(
            projet, batterie.uid, clip.key, "Kick", kick, moitie))
        self.assertEqual(atelier.condition_at(projet, batterie.uid, clip.key,
                                              "Kick", kick), moitie)
        self.assertEqual(atelier.clip_conditions(clip), avant + 1)
        vide = next(p for p in range(16) if all(
            rhythm.cell(s) != p for s in clip.pattern.tracks["Kick"]))
        self.assertFalse(atelier.set_hit_condition(
            projet, batterie.uid, clip.key, "Kick", vide, moitie))
        self.assertIsNone(atelier.condition_at(projet, batterie.uid,
                                               clip.key, "Kick", vide))

    def test_une_condition_s_ecrit_et_se_relit(self):
        """Dans un morceau c1.2.1, l'octet que la machine relit ; puis
        ``from_song`` rend la condition à l'atelier."""
        projet, batterie, clip = self._projet()
        coups = sorted(clip.pattern.tracks["Kick"], key=lambda s: s.pos)
        poses = [conditions.Condition(probability=50),
                 conditions.Condition(iterance=conditions.iterance(2, 1)),
                 conditions.Condition(fill=conditions.FILL),
                 conditions.Condition(fill=conditions.NOT_FILL)]
        for coup, cond in zip(coups, poses):
            atelier.set_hit_condition(projet, batterie.uid, clip.key, "Kick",
                                      rhythm.cell(coup), cond)
        spec = atelier.to_song_spec(projet, "CONDITIONS", sd=self.sd,
                                    lib=self.lib)
        res = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(res.applied, res.error)
        song = Song.load(self.sd.abs(res.rel))
        octets = sorted({n.condition for c in song.clips
                         for r in c.note_rows for n in r.notes})
        for attendu in (10, 21, 0, 128):
            self.assertIn(attendu, octets)
        relu = atelier.from_song(song, self.sd)
        lues = {conditions.of(s) for t in relu.tracks if t.is_drums
                for c in t.clips if c.pattern is not None
                for hits in c.pattern.tracks.values() for s in hits}
        self.assertTrue(set(poses) <= lues, lues)

    def test_les_conditions_d_un_synthe_se_relisent(self):
        projet, _batterie, _clip = self._projet()
        basse = next(t for t in projet.tracks if t.part == "Basse")
        clip = basse.clips[0]
        premiere = sorted(clip.events, key=lambda e: e.start)[0]
        un_sur_quatre = conditions.Condition(
            iterance=conditions.iterance(4, 1))
        self.assertTrue(atelier.set_note_condition(
            projet, basse.uid, clip.key, premiere.note,
            int(premiere.start), un_sur_quatre))
        spec = atelier.to_song_spec(projet, "SYNTHE", sd=self.sd,
                                    lib=self.lib)
        res = songwriter.write_song(self.sd, spec, apply=True)
        relu = atelier.from_song(Song.load(self.sd.abs(res.rel)), self.sd)
        lues = {conditions.of(e) for t in relu.tracks if not t.is_drums
                for c in t.clips for e in c.events}
        self.assertIn(un_sur_quatre, lues)

    def test_une_iteration_empeche_le_repli_du_clip(self):
        """« 1 sur 2 » compte les tours du clip : replié de quatre mesures à
        une, il compterait quatre fois plus vite."""
        rows = {60: [Note(pos=p * songwriter.BAR, length=24)
                     for p in range(4)]}
        _rows, longueur = songwriter.fold(rows, 4 * songwriter.BAR)
        self.assertEqual(longueur, songwriter.BAR)
        rows = {60: [Note(pos=p * songwriter.BAR, length=24,
                          iterance=conditions.iterance(2, 1))
                     for p in range(4)]}
        _rows, longueur = songwriter.fold(rows, 4 * songwriter.BAR)
        self.assertEqual(longueur, 4 * songwriter.BAR)

    def test_l_ecoute_deroule_les_tours(self):
        projet, batterie, clip = self._projet()
        clip.bars = 1
        clip.pattern = rhythm.Pattern(name="", steps=16)
        clip.pattern.add("Kick", rhythm.Step(pos=0))
        clip.pattern.add("Kick", rhythm.Step(
            pos=8, iterance=conditions.iterance(2, 1)))
        clip.pattern.add("HatC", rhythm.Step(pos=4, fill=conditions.FILL))
        _parts, batterie_jouee, mesures = atelier.clip_parts(
            projet, batterie.uid, clip.key)
        self.assertEqual(mesures, 2)
        self.assertEqual(sorted(rhythm.cell(s)
                                for s in batterie_jouee.tracks["Kick"]),
                         [0, 8, 16])
        self.assertFalse(batterie_jouee.tracks.get("HatC"))

    def test_les_variations_qui_vivent(self):
        for genre in ("techno", "house", "dnb", "lofi"):
            beat = rhythm.genre_beat(genre, bars=2, seed=1)
            vive = variation.vary_drums(beat, "vivante", genre=genre, seed=2)
            avant = {(t, rhythm.cell(s)) for t, hits in beat.tracks.items()
                     for s in hits}
            apres = {(t, rhythm.cell(s)) for t, hits in vive.tracks.items()
                     for s in hits}
            self.assertTrue(avant <= apres, genre)
            self.assertTrue(set(vive.tracks) <= set(beat.tracks), genre)
            self.assertTrue(any(conditions.has_condition(s)
                                for hits in vive.tracks.values()
                                for s in hits), genre)
            fill = variation.vary_drums(beat, "roulement FILL", genre=genre)
            roulement = [(t, rhythm.cell(s)) for t, hits in fill.tracks.items()
                         for s in hits if s.fill == conditions.FILL]
            self.assertTrue(roulement, genre)
            self.assertTrue(all(c >= 24 for _t, c in roulement), genre)
            # Jamais deux coups au même instant d'une rangée.
            for hits in fill.tracks.values():
                cases = [rhythm.cell(s) for s in hits]
                self.assertEqual(len(cases), len(set(cases)), genre)
            # Sous le roulement, le motif se tait — la grosse caisse non.
            for track, hits in fill.tracks.items():
                for s in hits:
                    if rhythm.cell(s) >= 24 and track == "Kick":
                        self.assertNotEqual(s.fill, conditions.NOT_FILL)

    def test_le_bouton_fill_de_la_machine(self):
        """SYNC-SCALING ne joue le remplissage qu'avec *Sync Scaling Action*
        sur *Fill mode* (``view.cpp``) ; mesuré sur la carte de
        l'utilisateur : il ne l'est pas."""
        self.assertIsNone(conditions.fill_button_ready(None))
        self.assertIsNone(conditions.fill_button_ready(self.sd))
        reglages = self.root / "SETTINGS"
        reglages.mkdir(exist_ok=True)
        fichier = reglages / "CommunityFeatures.XML"
        for valeur, attendu in (("0", False), ("1", True)):
            fichier.write_text(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<runtimeFeatureSettings firmwareVersion="c1.3.0">\n'
                '\t<setting name="quantize" value="1"></setting>\n'
                '\t<setting name="syncScalingAction" value="%s"></setting>\n'
                '</runtimeFeatureSettings>\n' % valeur, encoding="utf-8")
            self.assertIs(conditions.fill_button_ready(self.sd), attendu)

    def test_un_clip_du_deluge_prend_une_condition(self):
        """Depuis le 25 novembre 2026, un clip venu du Deluge se retouche :
        la sortie est toujours un fichier neuf (``songpatch``)."""
        projet, batterie, clip = self._projet()
        clip.existing = 0
        self.assertTrue(atelier.set_hit_condition(
            projet, batterie.uid, clip.key, "Kick", 0,
            conditions.Condition(probability=50)))
        self.assertEqual(atelier.condition_at(
            projet, batterie.uid, clip.key, "Kick", 0).probability, 50)


# --------------------------------------------------------------------------- #
# L'automation d'un clip (14 novembre 2026)
# --------------------------------------------------------------------------- #

class TestLAutomation(CarteCase):
    """Une courbe posée, entendue, écrite au format du firmware, relue."""

    def _projet(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib)
        accords = next(t for t in projet.tracks if t.part == "Accords")
        return projet, accords, accords.clips[0]

    def test_les_formes_et_le_format_du_firmware(self):
        from delugeapp.core import automation

        montee = automation.shape_nodes("montée", 64, 10, 40)
        self.assertEqual(montee[0], (0, 10))
        self.assertEqual(montee[-1][1], 40)
        self.assertTrue(all(a[1] < b[1] for a, b in zip(montee, montee[1:])))
        vague = [v for _s, v in automation.shape_nodes("vague", 64, 0, 50)]
        self.assertGreaterEqual(max(vague), 49)      # au milieu du clip
        self.assertEqual((vague[0], vague[-1]), (0, 0))
        with self.assertRaises(ValueError):
            automation.shape_nodes("spirale", 16, 0, 50)
        # Le format : valeur courante, puis valeur + position par nœud.
        texte = automation.encode("lpfFrequency", [(0, 50), (4, 0)], 24, 384)
        self.assertEqual(texte, "0x7FFFFFFF" "7FFFFFFF00000000"
                                "8000000000000060")
        courant, noeuds = automation.decode(texte)
        self.assertEqual(courant, 0x7FFFFFFF)
        self.assertEqual(noeuds, [(0, 0x7FFFFFFF, False),
                                  (96, -0x80000000, False)])
        # Un nœud de la carte, relu tel que la machine l'écrit.
        carte = automation.decode("0x7FFFFFFFE0000000000000F07FFFFFFF00000120")
        self.assertEqual(automation.sampled(carte, 24, 768, "lpfFrequency"),
                         [(0, 50), (10, 19), (12, 50)])
        # Un nœud interpolé fait glisser la valeur.
        glisse = automation.decode("0x80000000" "8000000000000000"
                                   "7FFFFFFF" + "%08X" % (0x80000000 | 384))
        valeurs = [v for _s, v in automation.sampled(glisse, 24, 384,
                                                      "lpfFrequency")]
        self.assertGreater(len(valeurs), 10)
        self.assertEqual(valeurs, sorted(valeurs))
        self.assertEqual(automation.value_at([(0, 5), (8, 9)], 3), 5)
        self.assertEqual(automation.value_at([(4, 5), (8, 9)], 1), 9)
        self.assertEqual(automation.tile([(0, 1), (2, 3)], 4, 10, 100),
                         [(100.0, 1), (102.0, 3), (104.0, 1), (106.0, 3),
                          (108.0, 1)])

    def test_poser_une_courbe_l_ecrire_et_la_relire(self):
        projet, accords, clip = self._projet()
        noeuds = atelier.set_automation(projet, accords.uid, clip.key,
                                        "lpfFrequency", "montée", 8, 36)
        self.assertEqual(clip.automation["lpfFrequency"], noeuds)
        batterie = next(t for t in projet.tracks if t.is_drums)
        with self.assertRaises(ValueError):
            atelier.set_automation(projet, batterie.uid,
                                   batterie.clips[0].key, "volume",
                                   "montée", 0, 50)
        spec = atelier.to_song_spec(projet, "COURBE", sd=self.sd,
                                    lib=self.lib)
        ecrit = [c for c in spec.clips if c.automation]
        self.assertTrue(ecrit)
        # Une courbe empêche le repli : le clip garde ses quatre mesures.
        self.assertTrue(all(c.length == clip.bars * songwriter.BAR
                            for c in ecrit))
        res = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(res.applied, res.error)
        song = Song.load(self.sd.abs(res.rel))
        lues = [c.automation["lpfFrequency"] for c in song.clips
                if "lpfFrequency" in c.automation]
        self.assertTrue(lues)
        relu = atelier.from_song(song, self.sd)
        courbes = [c.automation.get("lpfFrequency") for t in relu.tracks
                   for c in t.clips if c.automation]
        self.assertIn(noeuds, courbes)

    def test_une_courbe_s_entend(self):
        projet, accords, clip = self._projet()
        parts, _d, mesures = atelier.clip_parts(projet, accords.uid, clip.key)
        self.assertEqual(parts.automation, {})
        atelier.set_automation(projet, accords.uid, clip.key, "volume",
                               "montée", 0, 50)
        parts, _d, mesures = atelier.clip_parts(projet, accords.uid, clip.key)
        courbe = parts.automation["Accords#%d" % accords.uid]["volume"]
        self.assertEqual(courbe[0], (0.0, -0x80000000))
        sons = atelier.listen_sounds(projet)
        audio = render.render_parts(dict(parts), sons, bpm=120,
                                    normalize=False,
                                    automation=parts.automation)
        moitie = audio.shape[0] // 2
        debut = float(np.sqrt((audio[:moitie // 2] ** 2).mean()))
        fin = float(np.sqrt((audio[moitie:moitie * 2] ** 2).mean()))
        self.assertGreater(fin, 4 * max(debut, 1e-9))
        # Sans courbe, le rendu est celui d'avant, à l'échantillon près.
        nu = render.render_parts(dict(parts), sons, bpm=120, normalize=False)
        vide = render.render_parts(dict(parts), sons, bpm=120,
                                   normalize=False, automation={})
        self.assertTrue(np.array_equal(nu, vide))

    def test_la_montee_d_une_section(self):
        projet, accords, clip = self._projet()
        index = max(range(len(projet.sections)),
                    key=lambda i: projet.sections[i].bars)
        section = projet.sections[index]
        avant = dict(section.cells)
        autres = {i: dict(s.cells) for i, s in enumerate(projet.sections)
                  if i != index}
        faits = atelier.section_rise(projet, index)
        self.assertTrue(faits)
        for uid, cle in faits:
            piste = projet.track(uid)
            neuf = piste.clip(cle)
            self.assertEqual(section.cells[uid], cle)
            self.assertNotEqual(avant[uid], cle)
            self.assertEqual(neuf.bars, min(16, section.bars))
            courbe = neuf.automation["lpfFrequency"]
            haut = atelier.current_value(piste, "lpfFrequency")
            self.assertEqual(courbe[-1][1], haut)
            self.assertEqual(courbe[0][1], max(0, haut - 20))
        self.assertEqual({i: dict(s.cells) for i, s in
                          enumerate(projet.sections) if i != index}, autres)
        # Dans le morceau entier, la courbe ne déborde pas de sa section.
        parts, _d, _m = atelier.song_parts(projet)
        uid = faits[0][0]
        courbe = parts.automation["%s#%d" % (projet.track(uid).part, uid)][
            "lpfFrequency"]
        debut = sum(s.bars for s in projet.sections[:index]) * 16
        fin = debut + section.bars * 16
        apres = [v for s, v in courbe if s >= fin]
        if apres:
            self.assertEqual(apres[0], atelier._static_raw(projet.track(uid),
                                                           "lpfFrequency"))

    def test_le_cache_ne_refait_que_ce_qui_change(self):
        """Mesuré sur son brouillon : un geste dans une boucle de huit
        mesures s'entendait après 1,90 s ; avec le cache, 0,27 s — et le son
        est celui d'un rendu complet, à l'échantillon près."""
        from delugeapp.ui.pages.atelier import _render_mix

        projet, accords, clip = self._projet()
        index = atelier.fullest_section(projet)
        parts, _batterie, mesures = atelier.section_parts(projet, index)
        cache = {}
        premier = _render_mix(atelier.passage(projet, parts, mesures),
                              projet.mix, self.sd, 0, cache)
        batterie = next(t for t in projet.tracks if t.is_drums)
        self.assertTrue(any(nom.startswith("kit#%d#" % batterie.uid)
                            for nom in cache), sorted(cache))
        gardes = {k: v for k, v in cache.items()}
        # Une note de plus dans une seule partie.
        cle = "Accords#%d" % accords.uid
        e = parts[cle][0]
        parts[cle] = parts[cle] + [accomp.NoteEvent(
            e.start + 1, 1, e.note + 2, 70)]
        rapide = _render_mix(atelier.passage(projet, parts, mesures),
                             projet.mix, self.sd, 0, cache)
        plein = _render_mix(atelier.passage(projet, parts, mesures),
                            projet.mix, self.sd, 0)
        self.assertTrue(np.array_equal(rapide, plein))
        self.assertFalse(np.array_equal(premier, plein))
        # La partie changée refait son rendu et ses voix (le second étage
        # du cache, :func:`render.render_parts`).
        refaites = (cle, "voix#" + cle, "piste#%d" % accords.uid)
        for nom, valeur in gardes.items():
            if nom not in refaites:
                self.assertIs(cache[nom], valeur, nom)       # repris tel quel
        for nom in refaites:
            self.assertIsNot(cache[nom], gardes[nom], nom)

    def test_doubler_double_la_courbe(self):
        projet, accords, clip = self._projet()
        copie = atelier.duplicate_clip(projet, accords.uid, clip.key)
        atelier.set_automation(projet, accords.uid, copie.key, "pan",
                               "balancement", -20, 20)
        noeuds = list(copie.automation["pan"])
        atelier.double_clip(projet, accords.uid, copie.key)
        self.assertEqual(copie.automation["pan"],
                         noeuds + [(s + clip.steps, v) for s, v in noeuds])


# --------------------------------------------------------------------------- #
# Un seul chemin d'écoute : les pistes brutes (25 novembre 2026)
# --------------------------------------------------------------------------- #

class TestLeCheminUnique(CarteCase):
    """Tout ce qui s'entend du projet vient des mêmes pistes brutes : celles
    du calcul vérifié contre la machine, avant sa sortie."""

    def _projet(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib)
        # La section la plus pleine, ramenée à deux mesures : le rendu reste
        # rapide.
        projet.sections = [projet.sections[atelier.fullest_section(projet)]]
        projet.sections[0].bars = 2
        return projet

    def _passage(self, projet, only=None):
        parts, _batterie, mesures = atelier.section_parts(projet, 0,
                                                          only=only)
        return atelier.passage(projet, parts, mesures)

    @staticmethod
    def _rms(audio) -> float:
        return float(np.sqrt(np.mean(np.square(
            np.asarray(audio, dtype=np.float64)))))

    def test_une_piste_brute_par_piste_qui_joue(self):
        projet = self._projet()
        passage = self._passage(projet)
        jouees = [t.uid for t in projet.tracks
                  if projet.sections[0].cells.get(t.uid)]
        self.assertGreaterEqual(len(jouees), 3)
        self.assertEqual([t.uid for t in passage.tracks], jouees)
        pistes = atelier.raw_tracks(passage, sd=self.sd)
        self.assertEqual(sorted(pistes), sorted(jouees))
        for uid, audio in pistes.items():
            self.assertEqual(audio.dtype, np.float32)
            self.assertEqual((audio.ndim, audio.shape[1]), (2, 2))
            # 1,0 est la pleine échelle de la sortie de la machine : une
            # piste y sonne, sans la dépasser de vingt décibels.
            crete = float(np.max(np.abs(audio)))
            self.assertGreater(crete, 1e-4, uid)
            self.assertLess(crete, 8.0, uid)
        # Deux mesures, et la queue des sons.
        mesure = 4 * 60.0 / passage.bpm * 44100
        self.assertGreater(max(a.shape[0] for a in pistes.values()),
                           int(2 * mesure))
        # Au tempo du passage : deux fois plus vite, chaque piste perd la
        # moitié de ses mesures — une ou deux demi-mesures d'ici.
        import copy

        presse = copy.copy(passage)
        presse.bpm = 2 * passage.bpm
        vite = atelier.raw_tracks(presse, sd=self.sd)
        for uid, audio in pistes.items():
            demies = (audio.shape[0] - vite[uid].shape[0]) / (mesure / 2.0)
            self.assertIn(round(demies), (1, 2), uid)
            self.assertAlmostEqual(demies, round(demies), delta=0.02)
        # La pompe du mixage suivra la batterie.
        batterie = next(t for t in projet.tracks if t.is_drums)
        self.assertEqual(passage.source, batterie.uid)
        self.assertEqual(passage.bars, 2)
        self.assertAlmostEqual(passage.bpm, projet.style.tempo())
        self.assertEqual(passage.song_key, songwriter.key_of(
            projet.style.root, projet.style.scale))

    def test_le_passage_est_une_copie(self):
        """Il part dans un fil : on continue de dessiner pendant le calcul."""
        projet = self._projet()
        basse = next(t for t in projet.tracks if t.part == "Basse")
        batterie = next(t for t in projet.tracks if t.is_drums)
        atelier.set_automation(projet, basse.uid,
                               projet.sections[0].cells[basse.uid],
                               "lpfFrequency", "montée", 8, 36)
        volume = basse.preset.sound.param("volume")
        parts, _fondue, mesures = atelier.section_parts(projet, 0)
        passage = atelier.passage(projet, parts, mesures)
        cle = "Basse#%d" % basse.uid
        mienne = next(t for t in passage.tracks if t.uid == basse.uid)
        avant = [(e.start, e.note) for e in mienne.events]
        self.assertTrue(avant)
        # Les notes, les courbes, le son : rien de ce qu'on change ensuite
        # ne l'atteint.
        for evenement in parts[cle]:
            evenement.note += 7
        self.assertEqual([(e.start, e.note) for e in mienne.events], avant)
        courbe = list(mienne.curves["lpfFrequency"])
        self.assertEqual(courbe, parts.automation[cle]["lpfFrequency"])
        parts.automation[cle]["lpfFrequency"].append((99.0, 0))
        self.assertEqual(mienne.curves["lpfFrequency"], courbe)
        basse.preset.sound.set_param("volume", volume - 12345)
        self.assertIsNot(mienne.sound, basse.preset.sound)
        self.assertEqual(mienne.sound.param("volume"), volume)
        # Le kit : ni ses rangées ni ses réglages ne bougeront sous le
        # calcul ; le motif non plus.
        self.assertIsNotNone(batterie.kit)
        sienne = next(t for t in passage.tracks if t.uid == batterie.uid)
        self.assertIsNot(sienne.kit, batterie.kit)
        self.assertIsNot(sienne.kit.rows, batterie.kit.rows)
        self.assertEqual(sienne.kit.rows, batterie.kit.rows)
        self.assertIsNot(sienne.kit.params, batterie.kit.params)
        self.assertEqual(sienne.kit.params, batterie.kit.params)
        coups = sum(len(c) for c in sienne.pattern.tracks.values())
        self.assertGreater(coups, 0)
        for liste in parts.kits[batterie.uid].tracks.values():
            liste.clear()
        self.assertEqual(sum(len(c) for c in sienne.pattern.tracks.values()),
                         coups)

    def test_la_force_d_une_note_est_celle_du_fichier(self):
        """Le pour-cent de l'atelier est tronqué (87 sur 127 s'y lit 68 %) ;
        le chemin vérifié contre la machine arrondit (69 %). À l'écoute,
        une note a la force que le fichier porte — ou portera."""
        projet = self._projet()
        basse = next(t for t in projet.tracks if t.part == "Basse")
        clip = basse.clip(projet.sections[0].cells[basse.uid])
        premiere, seconde = sorted(clip.events,
                                   key=lambda e: (e.start, e.note))[:2]
        premiere.velocity, premiere.raw_velocity = 68, 87   # du fichier
        seconde.velocity, seconde.raw_velocity = 70, 0       # de l'atelier
        passage = self._passage(projet, only={basse.uid})
        notes = sorted(passage.tracks[0].events,
                       key=lambda e: (e.start, e.note))
        self.assertEqual(notes[0].velocity, 69)
        # 70 % s'écrira 88, que la machine jouera à 69 %.
        self.assertEqual(notes[1].velocity, 69)
        # Le projet, lui, garde ce qu'il montre.
        self.assertEqual((premiere.velocity, seconde.velocity), (68, 70))

    def test_un_coup_garde_sa_duree_et_sa_force(self):
        def note(**champs):
            n = atelier._hit_event(rhythm.Step(**champs))
            return n.start, n.length, n.note, n.velocity

        self.assertEqual(note(pos=2.5, velocity=80, length=2),
                         (2.5, 2.0, 60, 80))
        # La force du fichier, arrondie ; celle qu'on a changée depuis
        # l'emporte.
        self.assertEqual(note(pos=0, velocity=68, raw_velocity=87)[3], 69)
        self.assertEqual(note(pos=0, velocity=50, raw_velocity=64)[3], 50)
        self.assertEqual(note(pos=0, velocity=90, raw_velocity=64)[3], 90)
        self.assertEqual(note(pos=0, velocity=0)[3], 1)
        self.assertEqual(note(pos=0, velocity=100)[3], 100)
        # La durée exacte d'un coup lu dans un morceau, tant que le pas
        # entier lui correspond.
        self.assertEqual(note(pos=0, length=2, span=1.5)[1], 1.5)
        self.assertEqual(note(pos=0, length=1, span=0.3)[1], 0.3)
        self.assertEqual(note(pos=0, length=1, span=3.7)[1], 1.0)

    def test_une_piste_muette_n_est_pas_rendue(self):
        projet = self._projet()
        basse = next(t for t in projet.tracks if t.part == "Basse")
        passage = self._passage(projet, only={basse.uid})
        self.assertEqual([t.uid for t in passage.tracks], [basse.uid])
        self.assertIsNone(passage.source, "la batterie se tait")
        self.assertEqual(list(atelier.raw_tracks(passage, sd=self.sd)),
                         [basse.uid])
        # Aucune piste : rien à rendre, et rien ne lève.
        vide = self._passage(projet, only=set())
        self.assertEqual(vide.tracks, [])
        self.assertEqual(atelier.raw_tracks(vide, sd=self.sd), {})
        # Une batterie dont le clip est vide ne compte pas : rien à rendre,
        # et la pompe n'a pas de source.
        batterie = next(t for t in projet.tracks if t.is_drums)
        motif = batterie.clip(projet.sections[0].cells[batterie.uid]).pattern
        for nom in motif.tracks:
            motif.tracks[nom] = []
        passage = self._passage(projet)
        self.assertNotIn(batterie.uid, [t.uid for t in passage.tracks])
        self.assertIsNone(passage.source)

    def test_deux_kits_ont_chacun_leur_piste(self):
        """Avant, les batteries d'un morceau étaient fondues en une, jouée
        par le premier kit."""
        from unittest import mock

        projet = self._projet()
        premiere = next(t for t in projet.tracks if t.is_drums)
        seconde = atelier.add_track(projet, "kit", "Batterie", sd=self.sd,
                                    lib=self.lib)
        projet.sections[0].cells[seconde.uid] = seconde.clips[0].key
        self.assertIsNotNone(seconde.kit)
        self.assertIsNot(seconde.kit, premiere.kit)
        parts, fondue, mesures = atelier.section_parts(projet, 0)
        self.assertEqual(sorted(parts.kits), sorted([premiere.uid,
                                                     seconde.uid]))
        # La batterie fondue reste là pour qui s'en sert : la somme des deux.
        for nom, coups in fondue.tracks.items():
            self.assertEqual(
                sum(len(parts.kits[uid].tracks.get(nom, []))
                    for uid in (premiere.uid, seconde.uid)), len(coups), nom)
        for uid in (premiere.uid, seconde.uid):
            places = [(n, float(c.pos))
                      for n, coups in parts.kits[uid].tracks.items()
                      for c in coups]
            self.assertEqual(len(places), len(set(places)), uid)
        passage = atelier.passage(projet, parts, mesures)
        # La pompe suit la première batterie qui s'entend.
        self.assertEqual(passage.source, premiere.uid)
        vrai, joues = render.render_parts, {}

        def espion(parties, sons, **options):
            joues.update(sons)
            return vrai(parties, sons, **options)

        with mock.patch.object(render, "render_parts", espion):
            pistes = atelier.raw_tracks(passage, sd=self.sd)
        self.assertIn(premiere.uid, pistes)
        self.assertIn(seconde.uid, pistes)
        # Chaque rangée jouée l'est par le son de SON kit.
        rangees = [cle for cle in joues if cle.startswith("kit#")]
        self.assertEqual({int(cle.split("#")[1]) for cle in rangees},
                         {premiere.uid, seconde.uid})
        for cle in rangees:
            _kit, uid, rang = cle.split("#")
            self.assertIs(joues[cle],
                          projet.track(int(uid)).kit.rows[int(rang)].sound,
                          cle)

    def test_les_motifs_de_batterie_suivent_les_decoupes(self):
        """Le clip seul, le passage à partir d'une mesure, le morceau
        entier : chacun porte le motif de la piste."""
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib)
        batterie = next(t for t in projet.tracks if t.is_drums)
        clip = batterie.clips[0]
        parts, motif, _mesures = atelier.clip_parts(projet, batterie.uid,
                                                    clip.key)
        self.assertIs(parts.kits[batterie.uid], motif)
        index = next(i for i, s in enumerate(projet.sections)
                     if s.cells.get(batterie.uid) and int(s.bars) >= 2)
        parts, fondue, mesures = atelier.section_parts(projet, index,
                                                       max_bars=1, first=1)
        self.assertEqual(mesures, 1)
        coupe = parts.kits[batterie.uid]
        self.assertEqual(coupe.steps, 16)
        self.assertTrue(coupe.tracks)
        self.assertTrue(all(0 <= float(c.pos) < 16
                            for coups in coupe.tracks.values()
                            for c in coups))
        self.assertEqual({n: len(c) for n, c in coupe.tracks.items()},
                         {n: len(c) for n, c in fondue.tracks.items()})
        # Une seule batterie : sa fondue ne double aucun coup.
        for motif_ in (coupe, fondue):
            places = [(n, float(c.pos)) for n, coups in motif_.tracks.items()
                      for c in coups]
            self.assertEqual(len(places), len(set(places)))
        parts, fondue, mesures = atelier.song_parts(projet)
        entier = parts.kits[batterie.uid]
        self.assertEqual(entier.steps, mesures * 16)
        self.assertEqual({n: len(c) for n, c in entier.tracks.items()},
                         {n: len(c) for n, c in fondue.tracks.items()})
        self.assertTrue(any(float(c.pos) >= 16 * int(projet.sections[0].bars)
                            for coups in entier.tracks.values()
                            for c in coups), "chaque section à sa place")

    def test_l_etage_du_kit_s_entend(self):
        """Une batterie passe par l'étage de son kit
        (:func:`render.kit_stage`) : sa place à mi-course à droite laisse
        la voie droite telle quelle et baisse la gauche de moitié."""
        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        clip = batterie.clips[0]
        parts, _fondue, mesures = atelier.clip_parts(projet, batterie.uid,
                                                     clip.key)
        centre = atelier.raw_tracks(atelier.passage(projet, parts, mesures),
                                    sd=self.sd)[batterie.uid]
        batterie.kit.params["pan"] = 1 << 30
        droite = atelier.raw_tracks(atelier.passage(projet, parts, mesures),
                                    sd=self.sd)[batterie.uid]
        self.assertGreater(float(np.max(np.abs(centre[:, 0]))), 0.01)
        np.testing.assert_allclose(droite[:, 1], centre[:, 1], atol=1e-6)
        np.testing.assert_allclose(droite[:, 0], centre[:, 0] * 0.5,
                                   atol=1e-6)

    def test_une_rangee_que_le_kit_n_a_pas_sonne_quand_meme(self):
        from unittest import mock

        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        clip = batterie.clips[0]
        for nom in list(clip.pattern.tracks):
            del clip.pattern.tracks[nom]
        # Au quatrième temps : plus loin que la queue d'un son (0,8 s).
        clip.pattern.add("Cowbell du voisin", rhythm.Step(pos=12,
                                                          velocity=100))
        parts, _fondue, mesures = atelier.clip_parts(projet, batterie.uid,
                                                     clip.key)
        seule = atelier.raw_tracks(atelier.passage(projet, parts, mesures),
                                   sd=self.sd)[batterie.uid]
        debut = int(12 * 60.0 / projet.style.tempo() / 4.0 * 44100)
        self.assertGreater(debut, int(0.8 * 44100))
        self.assertLess(float(np.max(np.abs(seule[:debut - 10]))), 1e-6)
        self.assertGreater(float(np.max(np.abs(seule[debut:debut + 4000]))),
                           0.05)
        # Avec une rangée du kit en plus : les deux s'entendent, chacune à
        # sa place — la somme de l'une et de l'autre.
        nom = batterie.kit.rows[0].name
        clip.pattern.add(nom, rhythm.Step(pos=0, velocity=100))
        parts, _fondue, mesures = atelier.clip_parts(projet, batterie.uid,
                                                     clip.key)
        passage = atelier.passage(projet, parts, mesures)
        audio = atelier.raw_tracks(passage, sd=self.sd)[batterie.uid]
        self.assertGreater(float(np.max(np.abs(audio[:debut - 10]))), 1e-4)
        del clip.pattern.tracks["Cowbell du voisin"]
        parts, _fondue, mesures = atelier.clip_parts(projet, batterie.uid,
                                                     clip.key)
        du_kit = atelier.raw_tracks(atelier.passage(projet, parts, mesures),
                                    sd=self.sd)[batterie.uid]
        attendu = np.zeros((max(seule.shape[0], du_kit.shape[0]), 2))
        attendu[:seule.shape[0]] += seule
        attendu[:du_kit.shape[0]] += du_kit
        self.assertEqual(audio.shape[0], attendu.shape[0])
        self.assertLess(float(np.max(np.abs(audio - attendu))), 1e-6)
        # Un son du kit qui résonne plus longtemps que le motif : rien
        # n'est coupé.
        # (Les rangées se rendent maintenant en deux parts — le sec et
        # l'envoi vers la réverbération —, que l'étage du kit reprend.)
        long = np.full((2, 10 * 44100), 1e7)
        with mock.patch.object(render, "render_parts", return_value=(
                long, np.zeros(long.shape[1]), long.shape[1])):
            audio = atelier.raw_tracks(passage, sd=self.sd)[batterie.uid]
        self.assertEqual(audio.shape[0], long.shape[1])
        self.assertGreater(float(np.min(np.abs(audio[-100:]))), 1e-3)
        # Sans kit du tout — pas de carte — : la batterie synthétisée.
        batterie.kit = None
        parts, _fondue, mesures = atelier.clip_parts(projet, batterie.uid,
                                                     clip.key)
        audio = atelier.raw_tracks(atelier.passage(projet, parts, mesures)
                                   )[batterie.uid]
        self.assertGreater(float(np.max(np.abs(audio[:debut - 10]))), 0.05)

    def test_le_volume_du_kit_regle_sa_piste(self):
        """L'étage du kit (son volume) s'applique à la piste brute, comme
        sur la machine."""
        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        fort = atelier.raw_tracks(
            self._passage(projet, only={batterie.uid}),
            sd=self.sd)[batterie.uid]
        avant = render.kit_gain(batterie.kit)
        batterie.kit.params = dict(batterie.kit.params or {})
        batterie.kit.params["volume"] = int(batterie.kit.params.get(
            "volume", render.SONG_VOLUME)) - 300000000
        apres = render.kit_gain(batterie.kit)
        self.assertLess(apres, 0.9 * avant)
        bas = atelier.raw_tracks(
            self._passage(projet, only={batterie.uid}),
            sd=self.sd)[batterie.uid]
        self.assertAlmostEqual(self._rms(bas) / self._rms(fort),
                               apres / avant, places=4)
        # Ses échantillons se lisent sur la carte : sans elle, ce n'est
        # plus le même son.
        sans = atelier.raw_tracks(
            self._passage(projet, only={batterie.uid}))[batterie.uid]
        self.assertFalse(sans.shape == bas.shape
                         and np.allclose(sans, bas, atol=1e-6))

    def test_un_son_a_echantillon_lit_la_carte(self):
        """Un synthé qui joue un échantillon le lit sur la carte, comme une
        rangée de kit — sans elle, il jouait une dent de scie."""
        import copy

        projet = self._projet()
        basse = next(t for t in projet.tracks if t.part == "Basse")
        batterie = next(t for t in projet.tracks if t.is_drums)
        basse.preset.sound = copy.deepcopy(batterie.kit.rows[0].sound)
        passage = self._passage(projet, only={basse.uid})
        avec = atelier.raw_tracks(passage, sd=self.sd)[basse.uid]
        sans = atelier.raw_tracks(passage)[basse.uid]
        self.assertGreater(float(np.max(np.abs(avec))), 1e-4)
        self.assertFalse(sans.shape == avec.shape
                         and np.allclose(sans, avec, atol=1e-6))

    def test_la_courbe_d_un_clip_s_entend(self):
        projet = self._projet()
        accords = next(t for t in projet.tracks if t.part == "Accords")
        nu = atelier.raw_tracks(self._passage(projet, only={accords.uid}),
                                sd=self.sd)[accords.uid]
        atelier.set_automation(projet, accords.uid,
                               projet.sections[0].cells[accords.uid],
                               "volume", "montée", 0, 50)
        passage = self._passage(projet, only={accords.uid})
        self.assertIn("volume", passage.tracks[0].curves)
        audio = atelier.raw_tracks(passage, sd=self.sd)[accords.uid]
        mesure = int(4 * 60.0 / passage.bpm * 44100)
        self.assertGreater(self._rms(audio[mesure + mesure // 2:2 * mesure]),
                           4 * max(self._rms(audio[:mesure // 4]), 1e-9))
        self.assertLess(self._rms(audio[:mesure // 4]),
                        0.5 * self._rms(nu[:mesure // 4]))

    def test_les_rangees_de_meme_nom_gardent_chacune_leur_son(self):
        """« SNARE » et « SNARE 2 », comme ``from_song`` les nomme : la
        seconde joue son propre son, pas la batterie synthétisée."""
        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        kit = batterie.kit
        kit.rows[1].name = kit.rows[0].name
        rangees = atelier._kit_rows(kit)
        nom = kit.rows[0].name.upper()
        self.assertEqual(rangees[nom][0], 0)
        self.assertIs(rangees[nom][1], kit.rows[0])
        self.assertEqual(rangees[nom + " 2"][0], 1)
        self.assertIs(rangees[nom + " 2"][1], kit.rows[1])
        self.assertEqual(atelier._kit_rows(None), {})
        # Le motif dit « Kick », la rangée « KICK » ou « Kick » : la casse
        # ne compte pas.
        kit.rows[2].name = "Caisse claire"
        self.assertIs(atelier._kit_rows(kit)["CAISSE CLAIRE"][1], kit.rows[2])

    def test_le_cache_ne_recalcule_que_la_piste_changee(self):
        from unittest import mock

        projet = self._projet()
        cache = {}
        premier = atelier.raw_tracks(self._passage(projet), sd=self.sd,
                                     cache=cache)
        tous = set(premier)
        # Rien n'a changé : rien n'est recalculé — pas même la
        # réverbération d'une piste —, et ce sont les mêmes tableaux.
        with mock.patch.object(render, "render_parts",
                               side_effect=AssertionError("piste refaite")):
            second = atelier.raw_tracks(self._passage(projet), sd=self.sd,
                                        cache=cache)
        self.assertEqual(sorted(second), sorted(premier))
        for uid in premier:
            self.assertIs(second[uid], premier[uid], uid)
            # Personne n'écrit dans une piste gardée.
            self.assertFalse(second[uid].flags.writeable)
        vrai = render.render_parts

        def refaites_apres(geste) -> set:
            """Les pistes recalculées à l'écoute qui suit ``geste``."""
            geste()
            vues = set()

            def espion(parties, sons, **options):
                # « Basse#3 », « kit#2#00 » : la piste est le second mot.
                vues.update(int(cle.split("#")[1]) for cle in parties)
                return vrai(parties, sons, **options)

            with mock.patch.object(render, "render_parts", espion):
                atelier.raw_tracks(self._passage(projet), sd=self.sd,
                                   cache=cache)
            return vues

        basse = next(t for t in projet.tracks if t.part == "Basse")
        accords = next(t for t in projet.tracks if t.part == "Accords")
        batterie = next(t for t in projet.tracks if t.is_drums)
        notes = basse.clip(projet.sections[0].cells[basse.uid]).events
        motif = batterie.clip(projet.sections[0].cells[batterie.uid]).pattern
        rangees = atelier._kit_rows(batterie.kit)
        # Aucune rangée n'envoie de sidechain : un coup de plus ne regarde
        # que la batterie.
        for rangee in batterie.kit.rows:
            rangee.sound.side_chain_send = 0
        refaites_apres(lambda: None)

        def une_note():
            notes[0].note += 12

        self.assertEqual(refaites_apres(une_note), {basse.uid})
        troisieme = atelier.raw_tracks(self._passage(projet), sd=self.sd,
                                       cache=cache)
        self.assertFalse(np.array_equal(troisieme[basse.uid],
                                        premier[basse.uid]))
        # Et le son est celui d'un rendu sans cache, à l'échantillon près.
        plein = atelier.raw_tracks(self._passage(projet), sd=self.sd)
        for uid in plein:
            self.assertTrue(np.array_equal(plein[uid], troisieme[uid]), uid)

        # Tout ce qui fait le son d'une piste la fait recalculer, elle
        # seule : une force, une durée, un réglage du son, une courbe…
        def une_force():
            notes[0].velocity = 35 if notes[0].velocity != 35 else 40
            notes[0].raw_velocity = 0

        def une_duree():
            notes[0].length = float(notes[0].length) / 2.0

        def un_reglage():
            son = accords.preset.sound
            son.set_param("volume", son.param("volume") - 1000000)

        def une_courbe():
            atelier.set_automation(projet, accords.uid,
                                   projet.sections[0].cells[accords.uid],
                                   "lpfFrequency", "montée", 8, 36)

        def un_depart():
            notes[0].start = float(notes[0].start) + 0.25

        self.assertEqual(refaites_apres(une_force), {basse.uid})
        self.assertEqual(refaites_apres(une_duree), {basse.uid})
        self.assertEqual(refaites_apres(un_depart), {basse.uid})
        self.assertEqual(refaites_apres(un_reglage), {accords.uid})
        self.assertEqual(refaites_apres(une_courbe), {accords.uid})

        # … un coup de batterie, sa force, le volume du kit, le son d'une
        # rangée.
        nom = next(n for n, coups in motif.tracks.items()
                   if coups and n.upper() in rangees)

        def un_coup():
            motif.add(nom, rhythm.Step(pos=1, velocity=60))

        def sa_force():
            motif.tracks[nom][-1].velocity = 90

        def le_volume_du_kit():
            batterie.kit.params = dict(batterie.kit.params or {})
            batterie.kit.params["volume"] = int(batterie.kit.params.get(
                "volume", render.SONG_VOLUME)) - 300000000

        def le_son_d_une_rangee():
            son = rangees[nom.upper()][1].sound
            son.set_param("volume", son.param("volume") - 1000000)

        self.assertEqual(refaites_apres(un_coup), {batterie.uid})
        self.assertEqual(refaites_apres(sa_force), {batterie.uid})
        self.assertEqual(refaites_apres(le_volume_du_kit), {batterie.uid})
        self.assertEqual(refaites_apres(le_son_d_une_rangee), {batterie.uid})

        # Le tempo, la gamme du morceau (les accords d'un arpégiateur) et
        # les coups de sidechain regardent toutes les pistes : même une
        # piste sans câble de sidechain a une réverbération qui les suit.
        def le_tempo():
            projet.style.bpm = projet.style.tempo() + 3

        def la_gamme():
            projet.style.root += 1

        def un_envoi_de_sidechain():
            rangees[nom.upper()][1].sound.side_chain_send = 2147483647

        self.assertEqual(refaites_apres(le_tempo), tous)
        self.assertEqual(refaites_apres(la_gamme), tous)
        self.assertEqual(refaites_apres(un_envoi_de_sidechain), tous)
        self.assertEqual(refaites_apres(lambda: None), set())
        # Une autre fréquence d'échantillonnage : d'autres tableaux.
        vues = set()

        def espion(parties, sons, **options):
            vues.update(int(cle.split("#")[1]) for cle in parties)
            return vrai(parties, sons, **options)

        with mock.patch.object(render, "render_parts", espion):
            atelier.raw_tracks(self._passage(projet), sd=self.sd,
                               cache=cache, sr=22050)
        self.assertEqual(vues, tous)

    def test_les_coups_de_sidechain_du_passage_entier(self):
        """Une piste rendue seule pompe sous la grosse caisse d'une autre :
        chaque rendu reçoit les coups du passage entier — et la gamme du
        morceau, pour les accords de l'arpégiateur."""
        from unittest import mock

        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        for rangee in batterie.kit.rows:
            rangee.sound.side_chain_send = 0
        for piste in projet.tracks:
            if piste.preset is not None:
                piste.preset.sound.side_chain_send = 0
        self.assertEqual(atelier._passage_hits(self._passage(projet)), [])
        rangees = atelier._kit_rows(batterie.kit)
        motif = batterie.clip(projet.sections[0].cells[batterie.uid]).pattern
        nom = next(n for n, coups in motif.tracks.items()
                   if coups and n.upper() in rangees)
        rangees[nom.upper()][1].sound.side_chain_send = 2147483647
        basse.preset.sound.side_chain_send = 1000
        passage = self._passage(projet)
        coups = atelier._passage_hits(passage)
        pas = 60.0 / passage.bpm / 4.0
        joue = next(t for t in passage.tracks if t.uid == batterie.uid
                    ).pattern
        notes = next(t for t in passage.tracks if t.uid == basse.uid).events
        self.assertEqual(coups, sorted(
            [(float(c.pos) * pas, 2147483647) for c in joue.tracks[nom]]
            + [(float(e.start) * pas, 1000) for e in notes]))
        vrai, recus = render.render_parts, []

        def espion(parties, sons, **options):
            recus.append((options.get("sidechain_hits"),
                          options.get("song_key")))
            return vrai(parties, sons, **options)

        with mock.patch.object(render, "render_parts", espion):
            atelier.raw_tracks(passage, sd=self.sd)
        self.assertEqual(len(recus), len(passage.tracks))
        self.assertTrue(all(recu == (coups, passage.song_key)
                            for recu in recus))
        self.assertIsNotNone(passage.song_key)

    def test_l_arret_demande_rend_la_main(self):
        projet = self._projet()
        vus = []
        self.assertIsNone(atelier.raw_tracks(
            self._passage(projet), sd=self.sd, should_stop=lambda: True,
            progress=vus.append))
        self.assertEqual(vus, [], "une piste annoncée, l'arrêt demandé")
        # Demandé pendant le calcul de la dernière piste : rien n'est rendu
        # non plus — pas même les pistes déjà faites.
        basse = next(t for t in projet.tracks if t.part == "Basse")
        appels = []

        def bientot():
            appels.append(1)
            return len(appels) > 1

        self.assertIsNone(atelier.raw_tracks(
            self._passage(projet, only={basse.uid}), sd=self.sd,
            should_stop=bientot))
        passage = self._passage(projet)
        atelier.raw_tracks(passage, sd=self.sd, progress=vus.append)
        self.assertEqual(len(vus), len(passage.tracks))
        self.assertEqual(vus[0], "Piste 1 sur %d : %s" % (
            len(vus), passage.tracks[0].label))

    def test_le_morceau_entier_piste_par_piste(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib)
        projet.sections = projet.sections[:2]
        for section in projet.sections:
            section.bars = 1
        muette = atelier.add_track(projet, "synth", "Mélodie")
        for section in projet.sections:
            section.cells.pop(muette.uid, None)
        rendues = atelier.render_tracks(projet, sd=self.sd)
        jouees = [t for t in projet.tracks
                  if any(s.cells.get(t.uid) for s in projet.sections)]
        self.assertNotIn(muette, jouees)
        self.assertEqual([t.uid for t, _a in rendues],
                         [t.uid for t in jouees])
        parts, _fondue, mesures = atelier.song_parts(projet)
        attendu = atelier.raw_tracks(atelier.passage(projet, parts, mesures),
                                     sd=self.sd)
        for piste, audio in rendues:
            self.assertTrue(np.array_equal(audio, attendu[piste.uid]),
                            piste.part)
        self.assertGreater(max(a.shape[0] for _t, a in rendues),
                           int(2 * 4 * 60.0 / projet.style.tempo() * 44100))
        # L'arrêt demandé rend la main, sans rien.
        self.assertIsNone(atelier.render_tracks(projet, sd=self.sd,
                                                should_stop=lambda: True))

    def test_les_pistes_qui_ont_quelque_chose_a_jouer(self):
        projet = self._projet()
        parts, _fondue, _mesures = atelier.section_parts(projet, 0)
        jouees = {t.uid for t in projet.tracks
                  if projet.sections[0].cells.get(t.uid)}
        self.assertGreaterEqual(len(jouees), 3)
        self.assertEqual(atelier.sounding_tracks(parts), jouees)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        batterie = next(t for t in projet.tracks if t.is_drums)
        seule, _fondue, _mesures = atelier.section_parts(
            projet, 0, only={basse.uid})
        self.assertEqual(atelier.sounding_tracks(seule), {basse.uid})
        # Un clip sans note, un motif sans coup : rien à jouer.
        del basse.clip(projet.sections[0].cells[basse.uid]).events[:]
        motif = batterie.clip(projet.sections[0].cells[batterie.uid]).pattern
        for nom in motif.tracks:
            motif.tracks[nom] = []
        parts, _fondue, _mesures = atelier.section_parts(projet, 0)
        self.assertEqual(atelier.sounding_tracks(parts),
                         jouees - {basse.uid, batterie.uid})
        # Un dictionnaire ordinaire, ou rien.
        self.assertEqual(atelier.sounding_tracks({"Basse#7": [1]}), {7})
        self.assertEqual(atelier.sounding_tracks({}), set())
        self.assertEqual(atelier.sounding_tracks(None), set())

    def test_un_morceau_de_la_carte_garde_son_niveau(self):
        """La marge de départ est celle d'un morceau composé ici ; un
        morceau venu de la carte sonne comme la machine le joue."""
        projet = self._projet()
        self.assertEqual(projet.mix.master.gain, atelier.START_MARGIN_DB)
        spec = atelier.to_song_spec(projet, "NIVEAU", sd=self.sd,
                                    lib=self.lib)
        res = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(res.applied, res.error)
        relu = atelier.from_song(Song.load(self.sd.abs(res.rel)), self.sd)
        self.assertTrue(relu.tracks)
        self.assertTrue(relu.mix.neutral())

    def test_l_ecoute_est_le_mixage_des_pistes_brutes(self):
        """Console au neutre, sous le plafond : ce qu'on entend est la somme
        des pistes brutes passée par la sortie du Deluge — ce que rend la
        page Morceaux d'un morceau de la carte."""
        from unittest import mock

        from delugeapp.core import dsp, mixer
        from delugeapp.ui.pages.atelier import _render_mix

        projet = self._projet()
        # Assez bas pour que le limiteur du studio n'ait rien à retenir.
        projet.mix.master.gain = -24.0
        passage = self._passage(projet)
        entendu = _render_mix(passage, projet.mix, self.sd)
        pistes = atelier.raw_tracks(passage, sd=self.sd)
        somme = np.zeros((max(a.shape[0] for a in pistes.values()), 2))
        for audio in pistes.values():
            somme[:audio.shape[0]] += audio
        attendu = dsp.output_stage(
            somme.T * 10.0 ** (-24.0 / 20.0) / dsp.OUTPUT_GAIN).T
        complets = attendu.shape[0] // dsp.BLOCK * dsp.BLOCK
        self.assertGreater(float(np.max(np.abs(attendu))), 0.01)
        self.assertLess(float(np.max(np.abs(
            entendu[:complets] - attendu[:complets]))), 1e-5)
        # En boucle : deux mesures exactement, la queue de chaque piste
        # repliée sur son début.
        trames = int(round(2 * 4 * 60.0 / passage.bpm * 44100))
        boucle = _render_mix(passage, projet.mix, self.sd, 2)
        self.assertEqual(boucle.shape[0], trames)
        self.assertTrue(np.array_equal(boucle, mixer.bounce(
            {uid: mixer.fold(a, trames) for uid, a in pistes.items()},
            projet.mix, frames=trames, bpm=passage.bpm,
            source=passage.source, loop=True)))
        self.assertFalse(np.allclose(boucle, mixer.bounce(
            {uid: a[:trames] for uid, a in pistes.items()},
            projet.mix, frames=trames, bpm=passage.bpm,
            source=passage.source, loop=True), atol=1e-6),
            "la queue des sons n'est pas dans la boucle")
        # Sans réglages : la console au neutre.
        self.assertGreater(float(np.max(np.abs(
            _render_mix(passage, None, self.sd)))),
            float(np.max(np.abs(entendu))))
        # Le niveau et la place d'une tranche vont au moteur ; la pompe,
        # l'écho, le passe-haut sont dans les pistes elles-mêmes depuis le
        # chantier 4 (tests/test_tranche.py).
        basse = next(t for t in projet.tracks if t.part == "Basse")
        regle = mixer.Mix()
        regle.master.gain = -24.0
        regle.strip(basse.uid).gain = -6.0
        regle.strip(basse.uid).pan = 0.5
        avec = mixer.bounce(pistes, regle, bpm=passage.bpm,
                            source=passage.source)
        self.assertTrue(np.array_equal(
            _render_mix(passage, regle, self.sd), avec))
        self.assertFalse(np.array_equal(avec, mixer.bounce(
            pistes, projet.mix, bpm=passage.bpm, source=passage.source)),
            "le niveau et la place de la basse ne s'entendent pas")
        # Un niveau de tranche fait taire sa piste dans ce qu'on entend.
        for piste in projet.tracks:
            projet.mix.strip(piste.uid).gain = mixer.GAIN_FLOOR
        self.assertLess(float(np.max(np.abs(
            _render_mix(passage, projet.mix, self.sd)))), 1e-9)
        # Rien à jouer : rien à entendre ; l'arrêt demandé, pendant le
        # rendu des pistes ou pendant le mixage : rien non plus.
        self.assertIsNone(_render_mix(self._passage(projet, only=set()),
                                      projet.mix, self.sd))
        self.assertIsNone(_render_mix(passage, projet.mix, self.sd,
                                      should_stop=lambda: True))
        with mock.patch.object(atelier, "raw_tracks", return_value=pistes):
            self.assertIsNone(_render_mix(passage, projet.mix, self.sd,
                                          should_stop=lambda: True))
            self.assertIsNotNone(_render_mix(passage, projet.mix, self.sd))


# --------------------------------------------------------------------------- #
# Un clip depuis un fichier MIDI (13 novembre 2026)
# --------------------------------------------------------------------------- #

def _fichier_midi(chemin: Path, ppq: int = 96) -> Path:
    """Un fichier MIDI de type 1 : une basse de deux mesures et demie, une
    batterie General MIDI sur le canal 10 (dont une note sans rôle, 31)."""
    from delugeapp.core import midifile

    noire = ppq
    basse = midifile.MidiTrack(name="Bass", channel=0)
    for rang, note in enumerate((45, 45, 48, 52, 50, 45, 57, 55, 53, 52)):
        basse.add(rang * noire, note, 100, noire // 2)
    batterie = midifile.MidiTrack(name="Drums", channel=9)
    for temps in range(8):
        batterie.add(temps * noire, 36, 120, noire // 4)       # grosse caisse
        batterie.add(temps * noire + noire // 2, 42, 64, noire // 4)
    batterie.add(noire, 38, 110, noire // 4)
    batterie.add(3 * noire, 31, 90, noire // 4)                 # sans rôle
    midifile.write_midi(chemin, [basse, batterie], bpm=97, ppq=ppq)
    return chemin


class TestUnClipDepuisUnFichierMidi(CarteCase):

    def _projet(self):
        return atelier.new_project(atelier.Style(genre="techno", seed=3),
                                   sd=self.sd, lib=self.lib)

    def test_une_ligne_de_basse_devient_un_clip(self):
        from delugeapp.core import midifile

        data = midifile.read_midi(_fichier_midi(Path(self._tmp.name)
                                                / "idee.mid"))
        projet = self._projet()
        basse = next(t for t in projet.tracks if t.part == "Basse")
        choix = atelier.midi_choices(data, drums=False)
        self.assertEqual([c[1] for c in choix], ["Bass", "Drums"])
        avant = len(basse.clips)
        clip, laissees = atelier.import_midi_clip(projet, basse.uid, data,
                                                  choix[0][0])
        self.assertEqual(len(basse.clips), avant + 1)
        self.assertEqual((clip.bars, clip.note_count, laissees), (3, 10, 0))
        self.assertEqual(clip.origin, "MIDI importé")
        self.assertEqual([(e.start, e.note) for e in clip.events[:3]],
                         [(0.0, 45), (4.0, 45), (8.0, 48)])
        self.assertEqual(clip.events[0].length, 2.0)
        self.assertEqual(clip.events[0].velocity, 100 * 100 // 127)

    def test_une_batterie_general_midi_trouve_ses_rangees(self):
        from delugeapp.core import midifile

        data = midifile.read_midi(_fichier_midi(Path(self._tmp.name)
                                                / "idee.mid", ppq=480))
        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        choix = atelier.midi_choices(data, drums=True)
        self.assertEqual(choix[0][1], "Drums")
        clip, laissees = atelier.import_midi_clip(projet, batterie.uid, data,
                                                  choix[0][0])
        self.assertEqual(laissees, 1)                     # la note 31
        self.assertEqual(clip.bars, 2)
        self.assertEqual(sorted(clip.pattern.tracks),
                         ["HatC", "Kick", "Snare"])
        self.assertEqual(sorted(rhythm.cell(s)
                                for s in clip.pattern.tracks["Kick"]),
                         list(range(0, 32, 4)))
        self.assertEqual([rhythm.cell(s)
                          for s in clip.pattern.tracks["Snare"]], [4])
        # Le clip s'écrit comme un autre.
        for section in projet.sections:
            section.cells[batterie.uid] = clip.key
        spec = atelier.to_song_spec(projet, "IMPORT", sd=self.sd,
                                    lib=self.lib)
        self.assertTrue(songwriter.write_song(self.sd, spec,
                                              apply=True).applied)

    def test_rien_a_reprendre(self):
        from delugeapp.core import midifile

        vide = midifile.MidiFileData(tracks=[("Rien", [])])
        projet = self._projet()
        self.assertEqual(atelier.midi_choices(vide), [])
        basse = next(t for t in projet.tracks if t.part == "Basse")
        with self.assertRaises(ValueError):
            atelier.import_midi_clip(projet, basse.uid, vide, 0)
        sans_role = midifile.MidiFileData(
            ppq=96, tracks=[("Perc", [(0, 31, 100, 24, 9)])])
        batterie = next(t for t in projet.tracks if t.is_drums)
        with self.assertRaises(ValueError):
            atelier.import_midi_clip(projet, batterie.uid, sans_role, 0)
        self.assertEqual(midifile.drum_role(36), "Kick")
        self.assertEqual(midifile.drum_role(35), "Kick")
        self.assertEqual(midifile.drum_role(41), "TomL")
        self.assertEqual(midifile.drum_role(47), "TomM")
        self.assertEqual(midifile.drum_role(31), "")
        # 58 (« vibraslap ») n'a que le rôle fourre-tout « Other » : aucun.
        self.assertEqual(midifile.drum_role(58), "")


# --------------------------------------------------------------------------- #
# Le morceau entier en audio (13 novembre 2026)
# --------------------------------------------------------------------------- #

class TestLeMorceauEnAudio(CarteCase):

    def _projet(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib)
        # Deux sections courtes : le rendu reste rapide.
        projet.sections = projet.sections[:2]
        for section in projet.sections:
            section.bars = 2
        return projet

    def test_le_morceau_section_apres_section(self):
        projet = self._projet()
        parts, batterie, mesures = atelier.song_parts(projet)
        self.assertEqual(mesures, 4)
        self.assertEqual(batterie.steps, 64)
        # Chaque section commence à sa place.
        debut = {round(float(s.pos)) for h in batterie.tracks.values()
                 for s in h}
        self.assertTrue(any(p >= 32 for p in debut))
        self.assertTrue(all(0 <= e.start < 64 for v in parts.values()
                            for e in v))
        seule = next(t for t in projet.tracks if t.part == "Basse")
        parts, batterie, _m = atelier.song_parts(projet, only={seule.uid})
        self.assertIsNone(batterie)
        self.assertEqual(list(parts), ["Basse#%d" % seule.uid])

    # -- le fichier fini (chantier 2, tâche 13) ------------------------------ #

    def _regle(self, projet):
        """Une console réglée : un niveau, une pompe, une place, un envoi —
        au cran du Deluge —, une sortie poussée."""
        autres = [t for t in projet.tracks if not t.is_drums]
        projet.mix.strip(autres[0].uid).gain = -3.0
        projet.mix.strip(autres[0].uid).deluge.duck = 20
        projet.mix.strip(autres[1].uid).pan = 0.4
        projet.mix.strip(autres[1].uid).deluge.reverb = 15
        projet.mix.master.audio.drive = 6.0
        return projet

    def _annoncee(self, projet, entendues=None):
        """La mesure que l'étape Masteriser annonce de ce morceau — sans
        l'entrée de la chaîne, que l'export ne mesure pas."""
        from delugeapp.core import mixer

        passage = atelier.song_passage(projet)
        return mixer.measure_song(
            atelier.raw_tracks(passage, sd=self.sd), projet.mix, passage.bpm,
            audible=entendues, source=passage.source, inputs=False)

    def _dossiers_de_pistes(self) -> set:
        return set(Path(tempfile.gettempdir()).glob("noctiluca-pistes-*"))

    def test_le_fichier_fini_se_relit_a_son_niveau(self):
        from delugeapp.core import loudness

        projet = self._regle(self._projet())
        sortie = Path(self._tmp.name) / "export" / "MORCEAU.wav"
        etapes = []
        avant = self._dossiers_de_pistes()
        resultat = atelier.export_master(projet, sortie, sd=self.sd,
                                         progress=etapes.append)
        self.assertIsInstance(resultat, atelier.ExportResult)
        self.assertEqual(resultat.files, [sortie])
        self.assertTrue(resultat.complete)
        self.assertTrue(etapes[0].startswith("Piste 1 sur "))
        self.assertTrue(any(e.startswith("Mixage du morceau") for e in etapes))
        self.assertEqual(etapes[-1], "Écriture de MORCEAU.wav")
        audio, sr = wav.read(sortie)
        self.assertEqual(sr, 44100)
        self.assertEqual(wav.probe(sortie).bit_depth, 24)
        self.assertEqual(audio.shape[1], 2)
        tempo = projet.style.tempo()
        self.assertGreaterEqual(audio.shape[0] / sr, 4 * 4 * 60.0 / tempo)
        # Son niveau est celui que l'étape Masteriser annonce, à 0,1 LU ; sa
        # crête vraie reste sous le plafond.
        annoncee = self._annoncee(projet)
        self.assertEqual(resultat.measure, annoncee)
        self.assertAlmostEqual(loudness.integrated(audio),
                               annoncee.integrated, delta=0.1)
        self.assertLessEqual(loudness.true_peak_db(audio),
                             projet.mix.master.audio.ceiling + 0.05)
        self.assertAlmostEqual(audio.shape[0] / sr, annoncee.seconds,
                               places=3)
        # Ni fichier provisoire à côté, ni pistes laissées dans le dossier
        # temporaire : la réserve qu'il s'est faite, il l'a rendue.
        self.assertEqual([f.name for f in sortie.parent.iterdir()],
                         ["MORCEAU.wav"])
        self.assertEqual(self._dossiers_de_pistes(), avant)

    def test_le_fichier_dit_ce_qu_il_contient(self):
        """Le plan de l'export nomme ce que le fichier contient : le mixage,
        la sortie du Deluge ou le mélange net, et les modules du master
        audio qui sont réglés."""
        projet = self._projet()
        self.assertEqual(atelier.file_contents(projet),
                         "Contient : le mixage, la sortie du Deluge, le "
                         "master audio au neutre — le limiteur seul.")
        projet.mix.master.machine = False
        projet.mix.master.audio = mixer.AudioMaster(clean_hpf=25.0,
                                                    eq_high=2.0, width=1.15)
        self.assertEqual(atelier.file_contents(projet),
                         "Contient : le mixage, le mélange net, le master "
                         "audio — nettoyer, égaliser, la largeur.")
        projet.mix.master.audio = mixer.AudioMaster(drive=3.0, glue=0.2,
                                                    warmth=0.25)
        self.assertEqual(atelier.file_contents(projet),
                         "Contient : le mixage, le mélange net, le master "
                         "audio — la dynamique, la chaleur, le niveau.")

    def test_l_export_est_l_ecoute_fichier(self):
        """Le fichier exporté, relu, est le son de l'écoute « fichier » à
        l'échantillon près — la chaîne entière comprise — : le moteur, d'un
        seul tenant, arrondi à 24 bits."""
        projet = self._projet()
        projet.mix.master.audio = mixer.AudioMaster(
            clean_hpf=25.0, mono_below=120.0, eq_low=-2.0, eq_high=2.5,
            dyn_mid=0.5, glue=0.3, warmth=0.25, width=1.15, drive=4.0)
        sortie = Path(self._tmp.name) / "CHAINE.wav"
        atelier.export_master(projet, sortie, sd=self.sd)
        relu, _sr = wav.read(sortie)
        passage = atelier.song_passage(projet)
        ecoute = mixer.bounce(atelier.raw_tracks(passage, sd=self.sd),
                              projet.mix, bpm=passage.bpm,
                              source=passage.source)
        self.assertEqual(relu.shape, ecoute.shape)
        self.assertLessEqual(float(np.max(np.abs(relu - ecoute))),
                             1.0 / 2 ** 23)

    def test_en_16_bits_un_bruit_de_dispersion(self):
        """Arrondi à 16 bits sans précaution, un son qui s'éteint se
        déforme : un bruit d'un pas, triangulaire, le remplace — un silence
        n'est plus un zéro constant. À 24 bits, rien n'est ajouté."""
        projet = self._projet()
        # La première section ne joue rien : deux mesures de silence.
        projet.sections[0].cells.clear()
        silence = int(1.5 * 4 * 60.0 / projet.style.tempo() * 44100)
        cd = Path(self._tmp.name) / "CD.wav"
        atelier.export_master(projet, cd, sd=self.sd, bits=16)
        self.assertEqual(wav.probe(cd).bit_depth, 16)
        pas = np.round(wav.read(cd)[0][:silence] * 32768.0)
        self.assertEqual(sorted(set(np.unique(pas).tolist())),
                         [-1.0, 0.0, 1.0])
        # Triangulaire : le zéro deux fois plus souvent que chaque voisin.
        zeros = float(np.mean(pas == 0.0))
        self.assertAlmostEqual(zeros, 0.75, delta=0.02)
        self.assertAlmostEqual(float(pas.mean()), 0.0, delta=0.01)
        # Le même export, refait : le même fichier, à l'octet.
        encore = Path(self._tmp.name) / "CD2.wav"
        atelier.export_master(projet, encore, sd=self.sd, bits=16)
        self.assertEqual(cd.read_bytes(), encore.read_bytes())
        fin = Path(self._tmp.name) / "FIN.wav"
        atelier.export_master(projet, fin, sd=self.sd, bits=24)
        self.assertFalse(np.any(wav.read(fin)[0][:silence]))
        # Le son, lui, est le même à un pas et demi près.
        ecart = np.abs(wav.read(cd)[0] - wav.read(fin)[0]).max()
        self.assertLess(float(ecart), 1.6 / 32768.0)

    def test_une_piste_ecartee_n_est_pas_dans_le_fichier(self):
        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        gardees = {t.uid for t in projet.tracks} - {batterie.uid}
        tout = atelier.export_master(
            projet, Path(self._tmp.name) / "TOUT.wav", sd=self.sd)
        sans = atelier.export_master(
            projet, Path(self._tmp.name) / "SANS.wav", sd=self.sd,
            audible=gardees)
        self.assertEqual(sans.measure, self._annoncee(projet, gardees))
        self.assertNotAlmostEqual(sans.measure.integrated,
                                  tout.measure.integrated, places=1)

    def test_rien_ne_sonne(self):
        projet = self._projet()
        for section in projet.sections:
            section.cells.clear()
        rien = Path(self._tmp.name) / "R.wav"
        with self.assertRaises(ValueError):
            atelier.export_master(projet, rien, sd=self.sd)
        # Toutes les pistes écartées : de même.
        with self.assertRaises(ValueError):
            atelier.export_master(self._projet(), rien, sd=self.sd,
                                  audible=set())
        # Des pistes qui jouent, mais toutes les tranches au silence : le
        # fichier serait vide.
        muet = self._projet()
        for piste in muet.tracks:
            muet.mix.strip(piste.uid).gain = -60.0
        with self.assertRaises(ValueError):
            atelier.export_master(muet, rien, sd=self.sd)
        self.assertFalse(rien.exists())
        # L'arrêt demandé rend la main, sans rien écrire.
        arrete = Path(self._tmp.name) / "S.wav"
        self.assertIsNone(atelier.export_master(
            self._projet(), arrete, sd=self.sd, should_stop=lambda: True))
        self.assertFalse(arrete.exists())
        # Demandé plus tard, pendant le mixage — les pistes sont faites — :
        # de même.
        etat = {"arret": False}

        def suivi(message) -> None:
            if str(message).startswith("Mixage du morceau"):
                etat["arret"] = True

        self.assertIsNone(atelier.export_master(
            self._projet(), arrete, sd=self.sd,
            should_stop=lambda: etat["arret"], progress=suivi))
        self.assertTrue(etat["arret"])
        self.assertFalse(arrete.exists())
        # Une profondeur ou des pistes qu'il ne connaît pas : refusées.
        for reglage in ({"bits": 8}, {"bits": 32}, {"stems": "toutes"}):
            with self.assertRaises(ValueError, msg=reglage):
                atelier.export_master(self._projet(), rien, sd=self.sd,
                                      **reglage)
        self.assertEqual((atelier.EXPORT_BITS, atelier.EXPORT_STEMS),
                         ((24, 16), ("", "mixed", "raw")))

    def test_un_dossier_ou_l_on_ne_peut_pas_ecrire(self):
        projet = self._projet()
        # Un fichier là où il faudrait un dossier : rien ne s'y écrit.
        obstacle = Path(self._tmp.name) / "obstacle"
        obstacle.write_bytes(b"x")
        avant = sorted(p.name for p in Path(self._tmp.name).iterdir())
        with self.assertRaises(OSError):
            atelier.export_master(projet, obstacle / "M.wav", sd=self.sd)
        self.assertEqual(obstacle.read_bytes(), b"x")
        self.assertEqual(sorted(p.name for p in Path(self._tmp.name).iterdir()),
                         avant)

    def test_les_pistes_mixees_redonnent_le_melange_d_avant_la_sortie(self):
        from delugeapp.core import mixer
        from delugeapp.core.sdcard import safe_deluge_name

        projet = self._regle(self._projet())
        autres = [t for t in projet.tracks if not t.is_drums]
        projet.mix.strip(autres[0].uid).deluge.comp = 10
        projet.mix.strip(autres[0].uid).deluge.duck = 20
        projet.mix.master.gain = -9.0
        sortie = Path(self._tmp.name) / "MORCEAU.wav"
        etapes = []
        resultat = atelier.export_master(projet, sortie, sd=self.sd,
                                         stems="mixed",
                                         progress=etapes.append)
        jouees = [t for t in projet.tracks
                  if any(s.cells.get(t.uid) for s in projet.sections)]
        self.assertEqual(resultat.files[0], sortie)
        # Un nom que tout disque accepte : sans accent, comme sur la carte.
        self.assertEqual([f.name for f in resultat.files[1:]],
                         ["MORCEAU - %s.wav"
                          % safe_deluge_name(atelier.track_label(t))
                          for t in jouees])
        self.assertEqual(etapes[-1],
                         "Écriture de %s" % resultat.files[-1].name)
        # Des fichiers de travail : 32 bits flottants, rien n'y écrête.
        pistes = []
        for fichier in resultat.files[1:]:
            info = wav.probe(fichier)
            self.assertEqual((info.bit_depth, info.sample_rate), (32, 44100))
            pistes.append(wav.read(fichier)[0])
        # Leur somme est le mélange d'avant la sortie : chaque piste rendue
        # avec les réglages de sa tranche sur le Deluge (sa compression, sa
        # pompe), puis à son niveau et à sa place, à la marge de la console,
        # sans la sortie du Deluge ni le limiteur.
        passage = atelier.song_passage(projet)
        avant = mixer.Mix(strips=projet.mix.strips, song=projet.mix.song,
                          master=mixer.Master(gain=-9.0, machine=False,
                                              audio=mixer.AudioMaster(
                                                  ceiling=60.0)))
        attendu = mixer.bounce(atelier.raw_tracks(passage, sd=self.sd), avant,
                               bpm=passage.bpm, source=passage.source)
        somme = np.zeros((max(max(p.shape[0] for p in pistes),
                              attendu.shape[0]), 2))
        for piste in pistes:
            somme[:piste.shape[0]] += piste
        somme[:attendu.shape[0]] -= attendu
        self.assertLess(float(np.abs(somme).max()), 1e-4)
        self.assertGreater(float(np.abs(attendu).max()), 0.01)

    def test_les_pistes_brutes_sont_celles_du_calcul(self):
        projet = self._regle(self._projet())
        batterie = next(t for t in projet.tracks if t.is_drums)
        gardees = {t.uid for t in projet.tracks} - {batterie.uid}
        sortie = Path(self._tmp.name) / "MORCEAU.wav"
        resultat = atelier.export_master(projet, sortie, sd=self.sd,
                                         stems="raw", audible=gardees)
        brutes = atelier.raw_tracks(atelier.song_passage(projet), sd=self.sd)
        jouees = [t for t in projet.tracks
                  if t.uid in brutes and t.uid in gardees]
        self.assertEqual(len(resultat.files), 1 + len(jouees))
        self.assertFalse(any("Batterie" in f.name for f in resultat.files))
        for piste, fichier in zip(jouees, resultat.files[1:]):
            lue, _sr = wav.read(fichier)
            self.assertEqual(wav.probe(fichier).bit_depth, 32)
            self.assertTrue(np.array_equal(lue, brutes[piste.uid]),
                            fichier.name)

    def test_deux_pistes_du_meme_nom_ont_chacune_leur_fichier(self):
        from delugeapp.core.sdcard import safe_deluge_name

        projet = self._projet()
        autres = [t for t in projet.tracks if not t.is_drums]
        autres[1].name = atelier.track_label(autres[0])
        resultat = atelier.export_master(
            projet, Path(self._tmp.name) / "M.wav", sd=self.sd, stems="raw")
        noms = [f.name for f in resultat.files]
        self.assertEqual(len(noms), len(set(noms)))
        etiquette = safe_deluge_name(atelier.track_label(autres[0]))
        self.assertIn("M - %s.wav" % etiquette, noms)
        self.assertIn("M - %s 2.wav" % etiquette, noms)

    def test_les_fichiers_d_un_export_se_savent_d_avance(self):
        """Le plan de l'export nomme les fichiers qu'il remplacerait : il
        les connaît sans rien calculer."""
        projet = self._projet()
        sortie = Path(self._tmp.name) / "MORCEAU.wav"
        batterie = next(t for t in projet.tracks if t.is_drums)
        gardees = {t.uid for t in projet.tracks} - {batterie.uid}
        self.assertEqual(atelier.export_files(projet, sortie), [sortie])
        for pistes, entendues in (("mixed", None), ("raw", gardees)):
            prevus = atelier.export_files(projet, sortie, pistes, entendues)
            ecrits = atelier.export_master(projet, sortie, sd=self.sd,
                                           stems=pistes, audible=entendues)
            self.assertEqual(prevus, ecrits.files, pistes)
            self.assertGreaterEqual(len(prevus), 3)
        self.assertFalse(any("Batterie" in f.name for f in prevus))
        # Une piste qui ne joue dans aucune section n'a pas de fichier.
        basse = next(t for t in projet.tracks if t.part == "Basse")
        for section in projet.sections:
            section.cells.pop(basse.uid, None)
        self.assertFalse(any("Basse" in f.name for f in
                             atelier.export_files(projet, sortie, "raw")))

    def test_l_arret_pendant_les_pistes_garde_ce_qui_est_ecrit(self):
        projet = self._projet()
        sortie = Path(self._tmp.name) / "M.wav"
        etat = {"arret": False}

        def suivi(message) -> None:
            # L'arrêt est demandé quand la deuxième piste séparée s'écrit.
            if str(message).startswith("Écriture de ") \
                    and " - " in str(message):
                etat["ecrites"] = etat.get("ecrites", 0) + 1
                etat["arret"] = etat["ecrites"] >= 2

        resultat = atelier.export_master(
            projet, sortie, sd=self.sd, stems="mixed",
            should_stop=lambda: etat["arret"], progress=suivi)
        # Le morceau est écrit, entier ; ses pistes, en partie — et c'est
        # dit.
        self.assertFalse(resultat.complete)
        self.assertEqual(resultat.files[0], sortie)
        self.assertTrue(all(f.exists() for f in resultat.files))
        self.assertGreaterEqual(len(resultat.files), 2)
        self.assertLess(len(resultat.files), 1 + len(projet.tracks))
        self.assertFalse(list(sortie.parent.glob("*.tmp~")))
        # Des pistes brutes, qu'aucun mixage ne retarde : la piste en cours
        # s'écrit, la suivante non.
        etat.update(arret=False, ecrites=1)
        brutes = atelier.export_master(
            projet, Path(self._tmp.name) / "B.wav", sd=self.sd, stems="raw",
            should_stop=lambda: etat["arret"], progress=suivi)
        self.assertFalse(brutes.complete)
        self.assertEqual(len(brutes.files), 2)

    def test_une_reserve_donnee_ressert(self):
        """L'atelier a déjà les pistes du morceau entier — pour l'avoir
        mesuré, écouté : l'export ne les refait pas, et les lui laisse."""
        from unittest import mock

        from delugeapp.core import render

        projet = self._projet()
        reserve = atelier.SongTracks(Path(self._tmp.name) / "pistes")
        try:
            reserve.render(atelier.song_passage(projet), sd=self.sd)
            fichiers = sorted(reserve.folder.iterdir())
            with mock.patch.object(render, "render_parts",
                                   wraps=render.render_parts) as rendus:
                resultat = atelier.export_master(
                    projet, Path(self._tmp.name) / "M.wav", sd=self.sd,
                    store=reserve)
                self.assertEqual(rendus.call_count, 0)
            self.assertEqual(resultat.measure, self._annoncee(projet))
            self.assertEqual(sorted(reserve.folder.iterdir()), fichiers)
        finally:
            # Avant que le dossier de l'essai ne s'en aille.
            reserve.close()
        self.assertEqual(list(reserve.folder.iterdir()), [])


# --------------------------------------------------------------------------- #
# Les rangées d'un kit, choisies (13 novembre 2026)
# --------------------------------------------------------------------------- #

class TestLesRangeesChoisies(CarteCase):
    """Choisir les rôles d'un kit, et l'échantillon d'une rangée."""

    def setUp(self):
        super().setUp()
        t = np.linspace(0, 0.2, 8820, endpoint=False, dtype=np.float32)
        for nom in ("909 Snare 2", "808 Snare", "Linn Snare"):
            wav.write(self.root / "SAMPLES" / "DRUMS" / "Snare"
                      / f"{nom}.wav",
                      (0.4 * np.sin(2 * np.pi * 300 * t)).astype(np.float32),
                      44100)
        scan.scan_card(self.sd, self.lib, compute_hash=False)

    def test_les_roles_voulus_et_leur_ordre(self):
        from delugeapp.core import kitgen

        self.assertEqual(len(kitgen.ROLES), len(set(kitgen.ROLES)))
        self.assertEqual(kitgen.ROLES[:len(kitgen.DEFAULT_SLOTS)],
                         kitgen.DEFAULT_SLOTS)
        # Ceux du genre d'abord, dans son ordre ; puis les autres.
        self.assertEqual(kitgen.ordered_slots(
            "techno", {"Cowbell", "HatC", "Kick", "Clap"}),
            ["Kick", "Clap", "HatC", "Cowbell"])
        self.assertTrue({"Kick", "Snare", "Cowbell"}
                        <= kitgen.available_roles(self.lib))
        self.assertNotIn("Timpany", kitgen.available_roles(self.lib))
        kit = kitgen.build_kit(self.sd, self.lib, "CHOISI", genre="techno",
                               seed=1, slots=["Kick", "Snare", "Cowbell"])
        self.assertEqual([kitgen.row_role(r) for r in kit.rows],
                         ["Kick", "Snare", "Cowbell"])

    def test_les_candidats_d_une_rangee(self):
        from delugeapp.core import kitgen

        kit = kitgen.build_kit(self.sd, self.lib, "CHOISI", genre="techno",
                               seed=1, slots=["Kick", "Snare", "HatC"])
        rang = [kitgen.row_role(r) for r in kit.rows].index("Snare")
        actuel = kit.rows[rang].file_name
        candidats = kitgen.row_candidates(kit, rang, self.lib, "techno")
        self.assertTrue(candidats[0]["current"])
        self.assertEqual(candidats[0]["rel"], actuel)
        autres = [c for c in candidats if not c["current"]]
        self.assertEqual(len(autres), 3)
        # La même machine d'abord.
        famille = kitgen.family_of(actuel)
        self.assertEqual(autres[0]["family"], famille)
        noms = {c["name"] for c in autres}
        self.assertTrue({"808 Snare", "Linn Snare"} <= noms)
        # Jamais un son d'une autre rangée du kit, ni d'un autre rôle.
        ailleurs = {sdcard.norm_rel(r.file_name) for i, r in
                    enumerate(kit.rows) if i != rang}
        self.assertFalse(ailleurs & {sdcard.norm_rel(c["rel"])
                                     for c in candidats})
        # Deux rangées du même rôle : chacune écarte le son de l'autre.
        import copy

        kit = kitgen.build_kit(self.sd, self.lib, "DOUBLE", genre="techno",
                               seed=1, slots=["Snare"])
        jumelle = next(c for c in kitgen.row_candidates(kit, 0, self.lib)
                       if not c["current"])
        kit.rows.append(copy.deepcopy(kit.rows[0]))
        kitgen.use_sample(kit, 1, jumelle)
        noms = {c["rel"] for c in kitgen.row_candidates(kit, 0, self.lib)
                if not c["current"]}
        self.assertNotIn(jumelle["rel"], noms)

    def test_poser_un_echantillon_choisi(self):
        from delugeapp.core import kitgen

        kit = kitgen.build_kit(self.sd, self.lib, "CHOISI", genre="techno",
                               seed=1, slots=["Kick", "Snare", "HatC"])
        rang = [kitgen.row_role(r) for r in kit.rows].index("Snare")
        avant = [(r.name, r.file_name) for r in kit.rows]
        candidats = kitgen.row_candidates(kit, rang, self.lib, "techno")
        self.assertIsNone(kitgen.use_sample(kit, rang, candidats[0]))
        linn = next(c for c in candidats if c["name"] == "Linn Snare")
        slot = kitgen.use_sample(kit, rang, linn)
        self.assertEqual(slot.rel, linn["rel"])
        self.assertEqual(kit.rows[rang].file_name, linn["rel"])
        self.assertEqual(kit.rows[rang].name, avant[rang][0])
        self.assertEqual([(r.name, r.file_name) for i, r in
                          enumerate(kit.rows) if i != rang],
                         [x for i, x in enumerate(avant) if i != rang])


# --------------------------------------------------------------------------- #
# Les variations de clips
# --------------------------------------------------------------------------- #

class TestVariationsDeClips(unittest.TestCase):
    """Une variation reste dans la gamme, sur l'harmonie, apparentée."""

    def _parties(self, genre="house", scale="mineur"):
        prog = theory.progression(57, scale, "house", seed=3, bars=4)
        styles = accomp.genre_styles(genre)
        return prog, {
            "Basse": accomp.bass_part(prog, styles[1]),
            "Accords": accomp.chord_part(prog, styles[0]),
            "Arpège": accomp.arp_part(prog, seed=2),
            "Mélodie": accomp.melody_part(prog, root=57, scale=scale,
                                          genre=genre, seed=5),
        }

    def test_dans_la_gamme_et_dans_le_clip(self):
        """Mesuré sur 22 genres × 3 gammes × 4 graines : 0 note hors gamme
        sur 200 000 — après correction de la quinte d'un accord diminué
        (94 basses sur 6 225 sortaient de la gamme)."""
        for scale in ("mineur", "majeur", "dorien"):
            prog, parts = self._parties(scale=scale)
            permises = {(57 + i) % 12 for i in theory.SCALES[scale]}
            for part, events in parts.items():
                permises_partie = permises | {e.note % 12 for e in events}
                for how in variation.MELODIC:
                    for seed in range(3):
                        out = variation.vary_part(
                            events, how, part=part, bars=4, chords=prog,
                            root=57, scale=scale, seed=seed)
                        self.assertTrue(out, (part, how))
                        for e in out:
                            self.assertIn(e.note % 12, permises_partie,
                                          (scale, part, how))
                            self.assertTrue(0 <= e.start < 64)
                            self.assertLessEqual(e.start + e.length, 64.001)

    def test_aucune_variation_ne_rend_l_original(self):
        prog, parts = self._parties()
        for part, events in parts.items():
            for how in variation.MELODIC:
                out = variation.vary_part(events, how, part=part, bars=4,
                                          chords=prog, root=57,
                                          scale="mineur", seed=1)
                self.assertLess(variation.similarity(events, out), 0.999,
                                (part, how))
                # 0,20 : « moins » sur des stabs garde un accord sur cinq —
                # le temps fort de chaque mesure, tenu.
                self.assertGreaterEqual(variation.kinship(events, out),
                                        0.2 - 1e-9, (part, how))

    def test_la_melodie_garde_ses_temps_forts_sur_l_accord(self):
        prog, parts = self._parties()
        for how in variation.MELODIC:
            out = variation.vary_part(parts["Mélodie"], how, part="Mélodie",
                                      bars=4, chords=prog, root=57,
                                      scale="mineur", seed=2)
            for e in out:
                if e.start % 8 == 0:
                    accord = variation.chord_at(prog, int(e.start // 16))
                    classes = {n % 12 for n in accord["notes"]}
                    classes.add(accord["root"] % 12)
                    self.assertIn(e.note % 12, classes, how)

    def test_aucune_note_ne_chevauche_sa_jumelle(self):
        """Le firmware ignorerait la seconde (``NoteRow::readFromFile``)."""
        prog, parts = self._parties()
        for part, events in parts.items():
            for how in variation.MELODIC:
                out = variation.vary_part(events, how, part=part, bars=4,
                                          chords=prog, seed=4)
                par_note = {}
                for e in out:
                    par_note.setdefault(e.note, []).append(e)
                for notes in par_note.values():
                    notes.sort(key=lambda e: e.start)
                    for a, b in zip(notes, notes[1:]):
                        self.assertLessEqual(a.start + a.length,
                                             b.start + 1e-6)

    def test_une_partie_cv_ne_joue_qu_une_note_a_la_fois(self):
        prog, parts = self._parties()
        out = variation.vary_part(parts["Accords"], "rythme", part="Accords",
                                  bars=4, chords=prog, seed=1, mono=True)
        out.sort(key=lambda e: e.start)
        for a, b in zip(out, out[1:]):
            self.assertLessEqual(a.start + a.length, b.start + 1e-6)

    def test_l_octave_est_parente_meme_sans_note_commune(self):
        prog, parts = self._parties()
        out = variation.vary_part(parts["Mélodie"], "octave", part="Mélodie",
                                  bars=4, chords=prog, seed=1)
        self.assertEqual(variation.similarity(parts["Mélodie"], out), 0.0)
        self.assertEqual(variation.kinship(parts["Mélodie"], out), 1.0)

    def test_la_batterie(self):
        for genre in ("techno", "house", "dnb", "dubstep", "lofi"):
            beat = rhythm.genre_beat(genre, bars=2, seed=1)
            for how in ("ornements", "remplissage", "doublée"):
                out = variation.vary_drums(beat, how, genre=genre, seed=2)
                for track in ("Kick", "Snare", "Clap"):
                    avant = {rhythm.cell(s) for s in beat.tracks.get(track, [])}
                    apres = {rhythm.cell(s) for s in out.tracks.get(track, [])}
                    if how == "ornements":
                        self.assertTrue(avant <= apres, (genre, how, track))
            cassure = variation.vary_drums(beat, "cassure", genre=genre)
            self.assertNotIn("Kick", cassure.tracks)
            legere = variation.vary_drums(beat, "légère", genre=genre)
            self.assertFalse({"Snare", "Clap"} & set(legere.tracks))
            demi = variation.vary_drums(beat, "demi-temps", genre=genre)
            caisse = "Snare" if "Snare" in demi.tracks else "Clap"
            self.assertTrue(all(rhythm.cell(s) % 16 == 8
                                for s in demi.tracks.get(caisse, [])))
            for how in variation.DRUMS:
                out = variation.vary_drums(beat, how, genre=genre, seed=3)
                self.assertEqual(out.steps, beat.steps)
                self.assertLess(variation.drum_similarity(beat, out), 0.999,
                                (genre, how))

    def test_doublee_sur_des_charleys_deja_serres(self):
        """Rien à doubler : la variation orne plutôt que de rendre
        l'original (mesuré : parenté 1,00 en psytrance)."""
        beat = rhythm.genre_beat("psytrance", bars=1, seed=1)
        beat.tracks["HatC"] = [rhythm.Step(pos=float(p)) for p in range(16)]
        out = variation.vary_drums(beat, "doublée", genre="psytrance", seed=1)
        self.assertLess(variation.drum_similarity(beat, out), 0.999)


# --------------------------------------------------------------------------- #
# Le projet de l'atelier
# --------------------------------------------------------------------------- #

class TestProjetDeLAtelier(CarteCase):

    def test_un_projet_par_genre(self):
        for genre in genres.genre_keys():
            projet = atelier.new_project(atelier.Style(genre=genre, seed=2))
            self.assertTrue(projet.progression)
            self.assertTrue(projet.sections, genre)
            parts = [t.part for t in projet.tracks]
            self.assertEqual(parts[:3], ["Batterie", "Basse", "Accords"])
            for section in projet.sections:
                for uid, key in section.cells.items():
                    self.assertIsNotNone(projet.track(uid).clip(key))

    def test_la_structure_se_developpe(self):
        """L'intro sans basse, la cassure sans grosse caisse, et le second
        sommet fait répondre la mélodie."""
        projet = atelier.new_project(atelier.Style(genre="house", seed=3))
        par_part = {t.part: t for t in projet.tracks}
        batterie, basse = par_part["Batterie"], par_part["Basse"]
        melodie = par_part["Mélodie"]
        intro = projet.sections[0]
        self.assertNotIn(basse.uid, intro.cells)
        self.assertEqual(batterie.clip(intro.cells[batterie.uid]).origin,
                         "légère")
        cassure = next(s for s in projet.sections if s.kind == "cassure")
        clip = batterie.clip(cassure.cells[batterie.uid])
        self.assertNotIn("Kick", clip.pattern.tracks)
        pics = [s for s in projet.sections if s.kind == "pic"]
        self.assertNotEqual(pics[0].cells[melodie.uid],
                            pics[1].cells[melodie.uid])
        self.assertEqual(melodie.clip(pics[1].cells[melodie.uid]).origin,
                         "réponse")

    def test_pistes_midi_et_cv(self):
        projet = atelier.new_project(atelier.Style(genre="techno", seed=1),
                                     kinds={"Basse": "midi",
                                            "Mélodie": "cv"})
        cv = next(t for t in projet.tracks if t.kind == "cv")
        self.assertTrue(cv.mono)
        for clip in cv.clips:
            notes = sorted(clip.events, key=lambda e: e.start)
            for a, b in zip(notes, notes[1:]):
                self.assertLessEqual(a.start + a.length, b.start + 1e-6)
        with self.assertRaises(ValueError):
            atelier.add_track(projet, "nimporte")
        # Une piste CV ne joue pas d'accords.
        piste = atelier.add_track(projet, "cv", "Accords")
        self.assertNotEqual(piste.part, "Accords")

    def test_un_morceau_neuf_avec_son_arrangement(self):
        projet = atelier.new_project(atelier.Style(genre="techno", seed=3),
                                     sd=self.sd, lib=self.lib,
                                     kinds={"Basse": "midi"})
        spec = atelier.to_song_spec(projet, "ATELIER", sd=self.sd,
                                    lib=self.lib)
        res = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(res.applied, res.error)
        song = Song.load(self.sd.abs(res.rel))
        self.assertEqual(len({c.section for c in song.clips}),
                         len(projet.sections))
        self.assertIn("midi", {c.kind for c in song.clips})
        texte = self.sd.abs(res.rel).read_text(encoding="utf-8")
        self.assertIn("clipInstances", texte)
        self.assertTrue(all(c.note_count for c in song.clips))

    def test_une_batterie_sans_kit_ne_s_ecrit_pas(self):
        projet = atelier.new_project(atelier.Style(genre="techno", seed=3))
        with self.assertRaises(ValueError):
            atelier.to_song_spec(projet, "SANS KIT")

    def test_aller_retour_par_la_carte(self):
        """Écrit, relu : mêmes pistes et parties, même progression."""
        projet = atelier.new_project(atelier.Style(genre="house", seed=7),
                                     sd=self.sd, lib=self.lib)
        spec = atelier.to_song_spec(projet, "RETOUR", sd=self.sd,
                                    lib=self.lib)
        res = songwriter.write_song(self.sd, spec, apply=True)
        song = Song.load(self.sd.abs(res.rel))
        relu = atelier.from_song(song, self.sd)
        self.assertEqual(sorted(t.part for t in relu.tracks),
                         sorted(t.part for t in projet.tracks))
        self.assertEqual([c["name"] for c in relu.progression],
                         [c["name"] for c in projet.progression])
        self.assertEqual(relu.song_rel, res.rel)
        self.assertTrue(all(c.existing is not None
                            for t in relu.tracks for c in t.clips))

    def test_une_melodie_n_est_pas_prise_pour_des_accords(self):
        """Mon premier jet comptait les attaques de tous les clips d'une
        piste ensemble : trois clips de mélodie aux mêmes temps passaient
        pour des accords de trois notes."""
        phrase = [(0, 4), (4, 2), (6, 2), (8, 6), (14, 2)]
        clips = [atelier.AtelierClip(key=k, events=[
            accomp.NoteEvent(bar * 16 + s, d, 72 + (s % 5), 90)
            for bar in range(4) for s, d in phrase]) for k in "ABC"]
        self.assertEqual(atelier._guess_part(clips), "Mélodie")
        accords = [atelier.AtelierClip(key="A", events=[
            accomp.NoteEvent(s, 4.0, n, 80) for s in range(0, 64, 16)
            for n in (57, 60, 64)])]
        self.assertEqual(atelier._guess_part(accords), "Accords")

    def test_la_progression_se_lit_dans_les_notes(self):
        for ambiance in ("pop", "mélancolique", "house"):
            prog = theory.progression(57, "mineur", ambiance, seed=1, bars=4)
            events = accomp.chord_part(prog, "tenu")
            lue = atelier.infer_progression(events, 57, "mineur", 4)
            self.assertEqual([c["name"] for c in lue],
                             [c["name"] for c in prog], ambiance)

    def test_variations_et_cases(self):
        projet = atelier.new_project(atelier.Style(genre="dnb", seed=4),
                                     structure=False)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        clip = atelier.vary_clip(projet, basse.uid, "A", "fin")
        self.assertEqual(clip.parent, "A")
        section = atelier.add_section(projet, "Refrain", bars=8)
        atelier.set_cell(projet, 0, basse.uid, clip.key)
        self.assertEqual(section.cells[basse.uid], clip.key)
        atelier.remove_clip(projet, basse.uid, clip.key)
        self.assertNotIn(basse.uid, section.cells)
        with self.assertRaises(ValueError):
            atelier.set_cell(projet, 0, basse.uid, "Z9")


# --------------------------------------------------------------------------- #
# Compléter un morceau sans le réécrire
# --------------------------------------------------------------------------- #

class TestCompleterUnMorceau(CarteCase):
    """Le nouveau fichier est l'original octet pour octet, plus des ajouts."""

    def _morceau(self, nom="ORIGINE", layout=None, version=None):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        projet.sections = [atelier.AtelierSection(
            name="Boucle", bars=4,
            cells={t.uid: "A" for t in projet.tracks})]
        spec = atelier.to_song_spec(projet, nom, sd=self.sd, lib=self.lib)
        res = songwriter.write_song(self.sd, spec, apply=True)
        chemin = self.sd.abs(res.rel)
        data = chemin.read_bytes()
        if layout is not None:
            data = data.replace(b'sessionLayout="0"',
                                b'sessionLayout="%s"' % layout.encode())
        if version is not None:
            data = data.replace(b'firmwareVersion="c1.2.1"',
                                b'firmwareVersion="%s"' % version.encode(), 1)
        chemin.write_bytes(data)
        return res.rel, data

    def _projet_complete(self, rel):
        projet = atelier.from_song(Song.load(self.sd.abs(rel)), self.sd)
        for piste in projet.tracks:
            how = "remplissage" if piste.is_drums else "notes"
            atelier.vary_clip(projet, piste.uid, "A", how, seed=1)
        atelier.add_track(projet, "midi", "Basse", channel=6)
        refrain = atelier.add_section(projet, "Refrain", bars=8)
        for piste in projet.tracks:
            refrain.cells[piste.uid] = piste.clips[-1].key
        pont = atelier.add_section(projet, "Pont", bars=4)
        for piste in projet.tracks:
            pont.cells[piste.uid] = piste.clips[0].key
        return projet

    def test_l_original_s_y_retrouve_octet_pour_octet(self):
        rel, data = self._morceau()
        projet = self._projet_complete(rel)
        plan, _notes = atelier.insertion_plan(projet, self.sd, self.lib)
        self.assertFalse(plan.error, plan.error)
        self.assertEqual(songinsert.verify(data, plan), "")
        # Les ajouts défaits, il reste exactement l'original.
        self.assertEqual(plan.rel, "SONGS/ORIGINE 2.XML")
        self.assertEqual(self.sd.abs(rel).read_bytes(), data)
        res = songinsert.write_insert(self.sd, plan, apply=True)
        self.assertTrue(res.applied, res.error)
        self.assertEqual(self.sd.abs(rel).read_bytes(), data,
                         "l'original a changé")
        avant, apres = Song.load(self.sd.abs(rel)), \
            Song.load(self.sd.abs(plan.rel))
        n = len(avant.clips)
        self.assertEqual([c.note_count for c in avant.clips],
                         [c.note_count for c in apres.clips[:n]])
        nouveaux = apres.clips[n:]
        self.assertTrue(nouveaux)
        self.assertTrue(all(c.note_count for c in nouveaux))
        self.assertTrue(all(c.section >= 1 for c in nouveaux))
        self.assertIn("midi", {c.kind for c in nouveaux})
        self.assertEqual(len(apres.instruments), len(avant.instruments) + 1)

    def test_la_simulation_n_ecrit_rien(self):
        rel, _data = self._morceau()
        projet = self._projet_complete(rel)
        plan, _ = atelier.insertion_plan(projet, self.sd, self.lib)
        avant = sorted(p.name for p in (self.root / "SONGS").iterdir())
        res = songinsert.write_insert(self.sd, plan, apply=False)
        self.assertFalse(res.applied)
        self.assertEqual(sorted(p.name for p in (self.root / "SONGS")
                                .iterdir()), avant)

    def test_un_fichier_apparu_n_est_pas_remplace(self):
        rel, _data = self._morceau()
        plan, _ = atelier.insertion_plan(self._projet_complete(rel),
                                         self.sd, self.lib)
        self.sd.abs(plan.rel).write_bytes(b"deja la")
        res = songinsert.write_insert(self.sd, plan, apply=True)
        self.assertFalse(res.applied)
        self.assertEqual(self.sd.abs(plan.rel).read_bytes(), b"deja la")

    def test_un_morceau_13_recoit_le_format_13(self):
        """Seuls des clips neufs ici : une copie garde le blob de son
        original (mon premier essai, sur un morceau dont seule la version
        disait 1.3, y trouvait donc l'ancien)."""
        rel, _data = self._morceau(nom="UN TREIZE", version="c1.3.0")
        projet = atelier.from_song(Song.load(self.sd.abs(rel)), self.sd)
        variante = atelier.add_section(projet, "Variante", bars=4)
        variante.cells = {}
        for piste in projet.tracks:
            how = "remplissage" if piste.is_drums else "notes"
            clip = atelier.vary_clip(projet, piste.uid, "A", how, seed=1)
            variante.cells[piste.uid] = clip.key
        plan, _ = atelier.insertion_plan(projet, self.sd, self.lib)
        self.assertFalse(plan.error, plan.error)
        ajouts = b"".join(e[2] for e in plan.edits)
        self.assertIn(b"noteDataWithSplitProb", ajouts)
        self.assertNotIn(b"noteDataWithLift", ajouts)

    def test_l_arrangement_seul_ne_bouge_pas(self):
        """Comme « Calm Down », réenregistré par la 1.3 le 22 octobre 2026 :
        des clips d'arrangement seul, que les instances désignent par le bit
        31 (``80000000``…, ``Song::setupClipIndexesForSaving``). Les clips
        neufs vont en fin de ``<sessionClips>`` : aucune référence ne
        bouge, et le bloc d'arrangement reste identique à l'octet."""
        import re

        rel, data = self._morceau(nom="AVEC ARRANGEMENT", version="c1.3.0")
        debut = data.index(b"<sessionClips>")
        clip = re.search(rb"<instrumentClip\b.*?</instrumentClip>",
                         data[debut:], re.S).group(0)
        clip = re.sub(rb'\s+section="\d+"', b"", clip, count=1)
        bloc = (b"\n\t<arrangementOnlyTracks>\n\t\t" + clip
                + b"\n\t</arrangementOnlyTracks>")
        fin = data.index(b"</sessionClips>") + len(b"</sessionClips>")
        data = data[:fin] + bloc + data[fin:]
        instances = re.search(rb'clipInstances="0x([0-9A-Fa-f]*)"', data)
        self.assertIsNotNone(instances, "le morceau écrit a un arrangement")
        data = (data[:instances.end(1)] + b"000100000000060080000000"
                + data[instances.end(1):])
        self.sd.abs(rel).write_bytes(data)
        avant = Song.load(self.sd.abs(rel))
        self.assertEqual(len(avant.arrangement_clips), 1)

        projet = atelier.from_song(avant, self.sd)
        pont = atelier.add_section(projet, "Pont", bars=4)
        pont.cells = {}
        for piste in projet.tracks:
            how = "remplissage" if piste.is_drums else "notes"
            pont.cells[piste.uid] = atelier.vary_clip(
                projet, piste.uid, "A", how, seed=3).key
        plan, _ = atelier.insertion_plan(projet, self.sd, self.lib)
        self.assertFalse(plan.error, plan.error)
        res = songinsert.write_insert(self.sd, plan, apply=True)
        self.assertTrue(res.applied, res.error)
        neuf = self.sd.abs(plan.rel).read_bytes()
        self.assertIn(bloc, neuf)
        self.assertEqual(
            re.findall(rb'clipInstances="0x([0-9A-Fa-f]*)"', data),
            re.findall(rb'clipInstances="0x([0-9A-Fa-f]*)"', neuf))
        self.assertLess(neuf.rindex(b"noteDataWithSplitProb"),
                        neuf.index(b"<arrangementOnlyTracks>"),
                        "les clips neufs restent dans la session")
        apres = Song.load(self.sd.abs(plan.rel))
        self.assertEqual(len(apres.arrangement_clips), 1)
        self.assertGreater(len(apres.clips), len(avant.clips))

    def test_un_morceau_ancien_est_refuse(self):
        rel, _data = self._morceau(nom="ANCIEN", version="3.0.4")
        projet = self._projet_complete(rel)
        with self.assertRaises(ValueError):
            atelier.insertion_plan(projet, self.sd, self.lib)

    def test_en_grille_un_clip_ne_se_cache_pas(self):
        """En disposition grille, une case piste × section ne montre qu'un
        clip : un clip neuf d'une piste qui en a déjà un dans la section est
        refusé (le nouveau y serait invisible)."""
        rel, _data = self._morceau(nom="GRILLE", layout="1")
        cible = songinsert.read_target(self.sd, rel)
        piste = next(i for i, t in enumerate(cible.tracks) if t.clips)
        clip = songinsert.NewClip(track=piste, section=0, rows={
            60: [Note(pos=0, length=96, velocity=100)]}, length=384,
            name="Cache")
        plan = songinsert.plan_insert(self.sd, cible, [], [clip])
        self.assertTrue(plan.error)
        clip.section = 3
        plan = songinsert.plan_insert(self.sd, cible, [], [clip])
        self.assertFalse(plan.error, plan.error)

    def test_les_repetitions_ne_touchent_que_les_sections_neuves(self):
        rel, data = self._morceau(nom="REPETE")
        cible = songinsert.read_target(self.sd, rel)
        plan = songinsert.plan_insert(self.sd, cible, [], [], {0: 4})
        self.assertTrue(plan.error, "la section 0 est au morceau")
        plan = songinsert.plan_insert(self.sd, cible, [], [], {5: 3})
        self.assertFalse(plan.error, plan.error)
        self.assertEqual(len(plan.edits), 1)
        position, old, new = plan.edits[0]
        self.assertIn(b'id="5"', old)
        self.assertIn(b'numRepeats="3"', new)
        self.assertEqual(songinsert.verify(data, plan), "")

    def test_la_version_suivante(self):
        for nom in ("Cool1 4", "Cool1 2"):
            (self.root / "SONGS" / ("%s.XML" % nom)).write_bytes(b"x")
        self.assertEqual(songinsert.next_version(self.sd, "Cool1 4"),
                         "SONGS/Cool1 5.XML")
        self.assertEqual(songinsert.next_version(self.sd, "Calm Down"),
                         "SONGS/Calm Down.XML")
        self.assertEqual(songinsert.next_version(
            self.sd, "Le Mans - D dièse Major 3"),
            "SONGS/Le Mans - D diese Major 4.XML")

    def test_une_preuve_qui_echoue_empeche_l_ecriture(self):
        rel, data = self._morceau(nom="PREUVE")
        plan, _ = atelier.insertion_plan(self._projet_complete(rel),
                                         self.sd, self.lib)
        plan.data = plan.data.replace(b"ORIGINE", b"0RIGINE")
        abime = plan.data.replace(b'section="0"', b'section="9"', 1)
        plan.data = abime
        self.assertTrue(songinsert.verify(data, plan))

    def test_les_rangees_de_kit_suivent_leur_son(self):
        """Une rangée désigne son son par ``drumIndex`` : réordonnées sur
        la machine, les rangées gardent chacune ses notes."""
        rel, data = self._morceau(nom="KIT")
        texte = data.decode("utf-8")
        # Les deux premières rangées du clip de kit échangent leur son.
        texte = texte.replace('drumIndex="0"', 'drumIndex="@"', 1)
        texte = texte.replace('drumIndex="1"', 'drumIndex="0"', 1)
        texte = texte.replace('drumIndex="@"', 'drumIndex="1"', 1)
        self.sd.abs(rel).write_text(texte, encoding="utf-8")
        song = Song.load(self.sd.abs(rel))
        kit_clip = next(c for c in song.clips if c.kind == "kit")
        self.assertEqual(kit_clip.note_rows[0].drum_index, 1)
        projet = atelier.from_song(song, self.sd)
        batterie = next(t for t in projet.tracks if t.is_drums)
        ordre = atelier.drum_rows(batterie)
        noms = songinsert._drum_names(song.doc.root, batterie.name)
        self.assertEqual(ordre[0], noms[1])
        self.assertEqual(ordre[1], noms[0])


# --------------------------------------------------------------------------- #
# Un morceau du Deluge garde ses sons
# --------------------------------------------------------------------------- #

class TestUnMorceauGardeSesSons(CarteCase):
    """Ouvert dans l'atelier, un morceau joue **ses** sons — ceux qu'il
    embarque —, pas le preset de la carte qui porte le même nom, ni un son
    généré quand ce preset manque.

    Mesuré sur la carte de l'utilisateur le 25 novembre 2026 : 40 de ses 56
    morceaux datent du firmware 3.0.4, où un son retouché n'a pas de nom
    (``presetSlot``), et l'atelier leur donnait un son tiré au sort.
    """

    def _morceau(self, nom="ORIGINE"):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        projet.sections = [atelier.AtelierSection(
            name="Boucle", bars=4,
            cells={t.uid: "A" for t in projet.tracks})]
        spec = atelier.to_song_spec(projet, nom, sd=self.sd, lib=self.lib)
        res = songwriter.write_song(self.sd, spec, apply=True)
        return res.rel, projet

    def _instrument(self, racine, nom):
        return next(el for el in racine.find("instruments")
                    if el.get("presetName") == nom)

    def _ouvrir(self, rel):
        return atelier.from_song(Song.load(self.sd.abs(rel)), self.sd)

    def test_la_piste_joue_le_son_du_morceau_pas_celui_de_la_carte(self):
        from delugeapp.core.model import SynthPreset

        rel, origine = self._morceau()
        basse = next(t for t in origine.tracks if t.part == "Basse")
        nom = basse.preset.name
        racine = dxml.load(self.sd.abs(rel)).root
        du_morceau = self._instrument(racine, nom).find("osc1").get("type")
        # Sur la carte, un preset du même nom qui ne lui ressemble pas.
        autre = SynthPreset.new(nom)
        autre.sound.osc1.type = "sine" if du_morceau != "sine" else "square"
        autre.save(self.root / "SYNTHS" / ("%s.XML" % nom), backup=False)

        projet = self._ouvrir(rel)
        piste = next(t for t in projet.tracks if t.name == nom)
        self.assertIsNotNone(piste.preset, "la piste n'a pas de son")
        self.assertEqual(piste.preset.sound.osc1.type, du_morceau)
        entendu = atelier.listen_sounds(projet)[atelier._part_key(piste)]
        self.assertEqual(entendu.osc1.type, du_morceau,
                         "l'écoute joue le preset de la carte")

    def test_un_son_sans_nom_garde_le_sien(self):
        """Comme dans un morceau 3.0.4 : l'instrument et ses clips se
        désignent par un numéro (``presetSlot``), sans nom."""
        rel, origine = self._morceau()
        basse = next(t for t in origine.tracks if t.part == "Basse")
        nom = basse.preset.name
        doc = dxml.load(self.sd.abs(rel))
        instrument = self._instrument(doc.root, nom)
        du_morceau = instrument.find("osc1").get("type")
        for el in [instrument] + [c for c in doc.root.find("sessionClips")
                                  if c.get("instrumentPresetName") == nom]:
            prefixe = "instrumentPreset" if el.tag == "instrumentClip" \
                else "preset"
            for cle in ("Name", "Folder"):
                del el.attrib[prefixe + cle]
            el.set(prefixe + "Slot", "0")
            el.set(prefixe + "SubSlot", "-1")
        dxml.save(doc, self.sd.abs(rel), backup=False)

        projet = self._ouvrir(rel)
        piste = next(t for t in projet.tracks
                     if t.kind == "synth" and not t.existing["name"])
        self.assertIsNotNone(piste.preset,
                             "un son sans nom est remplacé par un son tiré "
                             "au sort")
        self.assertEqual(piste.preset.sound.osc1.type, du_morceau)
        self.assertTrue(piste.preset.name, "le son n'a pas de nom à montrer")
        self.assertEqual(piste.part, "Basse")

    def test_le_kit_du_morceau_garde_ses_rangees(self):
        rel, _origine = self._morceau()
        self.assertEqual(list((self.root / "KITS").iterdir()), [],
                         "le kit n'est que dans le morceau")
        song = Song.load(self.sd.abs(rel))
        projet = atelier.from_song(song, self.sd)
        batterie = next(t for t in projet.tracks if t.is_drums)
        self.assertIsNotNone(batterie.kit, "la batterie n'a pas de kit")
        self.assertEqual([r.name for r in batterie.kit.rows],
                         songinsert._drum_names(song.doc.root, batterie.name))
        self.assertTrue(all(r.file_name for r in batterie.kit.rows))

    def test_l_arpegiateur_du_clip_s_entend(self):
        """L'arpégiateur d'un synthé est rangé dans chaque clip, pas dans
        l'instrument (relevé sur les 56 morceaux de la carte) : sans le
        lire, « Calm Down » et « Truc 1 » jouaient leurs notes tenues."""
        from delugeapp.core import daw

        rel, origine = self._morceau()
        basse = next(t for t in origine.tracks if t.part == "Basse")
        nom = basse.preset.name
        doc = dxml.load(self.sd.abs(rel))
        clip = next(c for c in doc.root.find("sessionClips")
                    if c.get("instrumentPresetName") == nom)
        arp = clip.find("arpeggiator")
        self.assertIsNotNone(arp, "le clip écrit n'a pas d'arpégiateur")
        arp.set("mode", "arp")
        arp.set("arpMode", "arp")
        arp.set("noteMode", "up")
        dxml.save(doc, self.sd.abs(rel), backup=False)

        morceau = daw.from_deluge(self.sd.abs(rel))
        piste = next(t for t in morceau.tracks if t.name == nom)
        self.assertTrue(daw.clip_sound(piste, piste.clips[0]).arp.is_on,
                        "l'écoute d'un morceau ignore l'arpégiateur du clip")
        projet = self._ouvrir(rel)
        dans_l_atelier = next(t for t in projet.tracks if t.name == nom)
        self.assertTrue(dans_l_atelier.preset.sound.arp.is_on)

    def test_un_morceau_sans_instrument_sonore_s_ouvre(self):
        projet = atelier.Project(style=atelier.Style(genre="house", seed=2))
        projet.progression = atelier._progression(projet.style)
        atelier.add_track(projet, "midi", "Basse", channel=3)
        projet.sections = [atelier.AtelierSection(
            name="Boucle", bars=4,
            cells={t.uid: "A" for t in projet.tracks})]
        spec = atelier.to_song_spec(projet, "MIDI SEUL", sd=self.sd,
                                    lib=self.lib)
        rel = songwriter.write_song(self.sd, spec, apply=True).rel
        ouvert = self._ouvrir(rel)
        self.assertEqual([t.kind for t in ouvert.tracks], ["midi"])
        self.assertIsNone(ouvert.tracks[0].preset)
        # L'écoute de l'ordinateur lui prête un son du style.
        self.assertEqual(len(atelier.listen_sounds(ouvert)), 1)

    def test_le_son_du_morceau_se_recrit_avec_ce_que_le_modele_ignore(self):
        """Le son garde son document d'origine : ce que le modèle ne lit pas
        — ici un attribut inventé — passe dans le morceau récrit."""
        rel, origine = self._morceau()
        basse = next(t for t in origine.tracks if t.part == "Basse")
        nom = basse.preset.name
        doc = dxml.load(self.sd.abs(rel))
        self._instrument(doc.root, nom).find("osc1").set("essaiInconnu", "7")
        dxml.save(doc, self.sd.abs(rel), backup=False)

        projet = self._ouvrir(rel)
        spec = atelier.to_song_spec(projet, "RECRIT", sd=self.sd,
                                    lib=self.lib)
        neuf = songwriter.write_song(self.sd, spec, apply=True).rel
        racine = dxml.load(self.sd.abs(neuf)).root
        self.assertEqual(
            self._instrument(racine, nom).find("osc1").get("essaiInconnu"),
            "7")

    # -- récrire : le morceau entier dans un fichier neuf ------------------ #

    def _clip_de(self, racine, nom):
        return next(c for c in racine.find("sessionClips")
                    if c.get("instrumentPresetName") == nom)

    def _basse(self, origine):
        return next(t for t in origine.tracks if t.part == "Basse").preset.name

    def _recrire(self, projet, nom="RECRIT"):
        spec = atelier.to_song_spec(projet, nom, sd=self.sd, lib=self.lib)
        res = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(res.applied, res.error)
        return res.rel, spec

    def test_l_arpegiateur_du_morceau_passe_dans_le_morceau_recrit(self):
        rel, origine = self._morceau()
        nom = self._basse(origine)
        doc = dxml.load(self.sd.abs(rel))
        arp = self._clip_de(doc.root, nom).find("arpeggiator")
        for cle, valeur in (("mode", "arp"), ("arpMode", "arp"),
                            ("noteMode", "upDown"), ("syncLevel", "5"),
                            ("numOctaves", "3")):
            arp.set(cle, valeur)
        dxml.save(doc, self.sd.abs(rel), backup=False)

        neuf, _spec = self._recrire(self._ouvrir(rel))
        ecrit = self._clip_de(dxml.load(self.sd.abs(neuf)).root,
                              nom).find("arpeggiator")
        self.assertEqual(
            [ecrit.get(c) for c in ("mode", "arpMode", "noteMode",
                                    "syncLevel", "numOctaves")],
            ["arp", "arp", "upDown", "5", "3"],
            "l'arpégiateur du morceau n'a pas été repris tel quel")

    def test_un_morceau_ancien_recrit_recoit_les_conversions_de_la_machine(
            self):
        """Les sons d'un morceau 3.x se lisent avec sa version : ils
        reçoivent, récrits, ce que la machine leur ajoute en les chargeant —
        ici les câbles d'expression d'avant la 4.0 —, et ceux d'un morceau
        récent n'en reçoivent pas."""
        def cables(racine, nom):
            params = self._clip_de(racine, nom).find("soundParams")
            return [c.get("source") for c in params.find("patchCables")] \
                if params.find("patchCables") is not None else []

        rel, origine = self._morceau()
        nom = self._basse(origine)
        recent, _spec = self._recrire(self._ouvrir(rel), "RECENT")
        self.assertNotIn("aftertouch",
                         cables(dxml.load(self.sd.abs(recent)).root, nom))

        chemin = self.sd.abs(rel)
        original = chemin.read_bytes().replace(
            b'firmwareVersion="c1.2.1"', b'firmwareVersion="3.0.4"', 1)
        chemin.write_bytes(original)
        avant = Song.load(chemin)
        neuf, _spec = self._recrire(self._ouvrir(rel), "ANCIEN")
        self.assertEqual(chemin.read_bytes(), original, "l'original a changé")
        racine = dxml.load(self.sd.abs(neuf)).root
        self.assertEqual(racine.get("firmwareVersion"), songwriter.FIRMWARE)
        self.assertIn("aftertouch", cables(racine, nom))
        apres = Song.load(self.sd.abs(neuf))
        self.assertEqual(sorted(c.note_count for c in avant.clips),
                         sorted(c.note_count for c in apres.clips))
        source = self._instrument(avant.doc.root, nom)
        ecrit = self._instrument(racine, nom)
        for balise, cle in (("osc1", "type"), ("osc2", "type")):
            self.assertEqual(ecrit.find(balise).get(cle),
                             source.find(balise).get(cle))
        self.assertEqual(ecrit.get("mode"), source.get("mode"))

    def test_le_kit_d_un_morceau_ancien_est_converti_avant_d_etre_complete(
            self):
        """Une rangée neuve, déjà au format de la machine, ne reçoit pas les
        conversions du kit ancien auquel elle s'ajoute : elle sort la même
        d'un morceau 3.x que d'un morceau récent."""
        import xml.etree.ElementTree as ET

        def rangees(version):
            rel, _origine = self._morceau("KIT %s" % version)
            chemin = self.sd.abs(rel)
            chemin.write_bytes(chemin.read_bytes().replace(
                b'firmwareVersion="c1.2.1"',
                b'firmwareVersion="%s"' % version.encode(), 1))
            projet = self._ouvrir(rel)
            batterie = next(t for t in projet.tracks if t.is_drums)
            # Un rôle que la carte sait fournir et que le kit n'a pas.
            du_kit = {r.name.upper() for r in batterie.kit.rows}
            role = next(r for r in ("Crash", "TomL", "TomH")
                        if r.upper() not in du_kit)
            clip = atelier.empty_clip(projet, batterie.uid, bars=1)
            atelier.toggle_hit(projet, batterie.uid, clip.key, role, 0)
            suite = atelier.add_section(projet, "Suite", bars=1)
            suite.cells = {batterie.uid: clip.key}
            _neuf, spec = self._recrire(projet, "COMPLETE %s" % version)
            kit = next(t for t in spec.tracks if t.is_kit)
            sons = [s for s in kit.body.find("soundSources")]
            self.assertEqual(len(sons), len(du_kit) + 1,
                             "le kit n'a pas reçu sa rangée neuve")
            return (ET.tostring(sons[-1]) + ET.tostring(kit.drum_params[-1]),
                    sons[0].find("arpeggiator"))

        neuve_recent, _arp = rangees("c1.2.1")
        neuve_ancien, arp_du_morceau = rangees("3.0.4")
        self.assertEqual(neuve_ancien, neuve_recent,
                         "la rangée neuve a reçu la conversion du kit ancien")
        # Les rangées du morceau ancien, elles, sont bien converties : leur
        # arpégiateur a reçu ses trois modes (avant la c1.2.0, un seul).
        self.assertEqual(arp_du_morceau.get("arpMode"), "off")

    def test_deux_rangees_de_meme_nom_gardent_chacune_leurs_coups(self):
        rel, _origine = self._morceau()
        doc = dxml.load(self.sd.abs(rel))
        kit = next(el for el in doc.root.find("instruments")
                   if el.tag == "kit")
        sons = [s for s in kit.find("soundSources") if s.tag == "sound"]
        sons[1].set("name", sons[0].get("name"))
        dxml.save(doc, self.sd.abs(rel), backup=False)
        avant = Song.load(self.sd.abs(rel))
        coups = {r.drum_index: len(r.notes)
                 for c in avant.clips if c.kind == "kit"
                 for r in c.note_rows if r.notes}

        neuf, spec = self._recrire(self._ouvrir(rel), "DOUBLES")
        piste = next(t for t in spec.tracks if t.is_kit)
        self.assertEqual(len(piste.drum_names), len(sons),
                         "une rangée a été ajoutée pour un nom en double")
        apres = Song.load(self.sd.abs(neuf))
        ecrits = {r.drum_index: len(r.notes)
                  for c in apres.clips if c.kind == "kit"
                  for r in c.note_rows if r.notes}
        self.assertEqual(ecrits, coups)

    def test_un_son_fm_d_un_morceau_ancien_s_ecoute_sans_ses_filtres(self):
        """Avant la c1.2, un son FM n'avait pas de filtre : la machine les
        coupe en chargeant un fichier ancien (``upgrade_sound``). L'écoute
        doit en faire autant — « SONG049 » sonnait 5,3 dB trop bas, filtré
        par un passe-bas que le Deluge n'applique pas."""
        from delugeapp.core import daw

        rel, origine = self._morceau()
        nom = self._basse(origine)
        doc = dxml.load(self.sd.abs(rel))
        self._instrument(doc.root, nom).set("mode", "fm")
        dxml.save(doc, self.sd.abs(rel), backup=False)

        def filtres():
            morceau = daw.from_deluge(self.sd.abs(rel))
            piste = next(t for t in morceau.tracks if t.name == nom)
            son = daw.clip_sound(piste, piste.clips[0])
            dans_l_atelier = next(t for t in self._ouvrir(rel).tracks
                                  if t.name == nom).preset.sound
            return son.lpf_mode, dans_l_atelier.lpf_mode

        self.assertEqual(filtres(), ("24dB", "24dB"),
                         "un morceau récent garde les filtres de son FM")
        chemin = self.sd.abs(rel)
        chemin.write_bytes(chemin.read_bytes().replace(
            b'firmwareVersion="c1.2.1"', b'firmwareVersion="3.0.4"', 1))
        self.assertEqual(filtres(), ("off", "off"))

    def test_un_clip_d_une_demi_mesure_tourne_sur_une_mesure_entiere(self):
        """« SONG047 » : un arpège d'une demi-mesure. Arrondi à une mesure,
        il jouait ses huit notes puis se taisait une demi-mesure ; il est
        déroulé deux fois, et se récrit sur sa demi-mesure."""
        rel, origine = self._morceau()
        nom = self._basse(origine)
        doc = dxml.load(self.sd.abs(rel))
        clip = self._clip_de(doc.root, nom)
        mesure = songwriter.BAR
        clip.set("length", str(mesure // 2))
        rangees = clip.find("noteRows")
        for rangee in list(rangees):
            rangees.remove(rangee)
        neuve = ET.SubElement(rangees, "noteRow")
        neuve.set("y", "45")
        neuve.set("noteDataWithLift", encode_notes(
            [Note(pos=i * mesure // 16, length=mesure // 16, velocity=64)
             for i in (0, 3, 6)]))
        dxml.save(doc, self.sd.abs(rel), backup=False)

        projet = self._ouvrir(rel)
        piste = next(t for t in projet.tracks if t.name == nom)
        lu = piste.clips[0]
        self.assertEqual(lu.bars, 1)
        self.assertEqual(sorted(e.start for e in lu.events),
                         [0.0, 3.0, 6.0, 8.0, 11.0, 14.0],
                         "la demi-mesure ne se répète pas")
        neuf, _spec = self._recrire(projet, "DEMI MESURE")
        ecrit = self._clip_de(dxml.load(self.sd.abs(neuf)).root, nom)
        self.assertEqual(int(ecrit.get("length")), mesure // 2)
        self.assertEqual(Song.load(self.sd.abs(neuf)).clips[
            [c.preset_name for c in Song.load(self.sd.abs(neuf)).clips]
            .index(nom)].note_count, 3)

    def _notes_du_fichier(self, rel, nom=None):
        """``{rangée: [(position, durée, vélocité)]}`` du clip de ``nom`` —
        ou du clip de kit —, en ticks du fichier."""
        song = Song.load(self.sd.abs(rel))
        clip = next(c for c in song.clips
                    if (c.preset_name == nom if nom else c.kind == "kit"))
        return {(r.drum_index if nom is None else r.y):
                [(n.pos, n.length, n.velocity) for n in r.notes]
                for r in clip.note_rows if r.notes}

    def test_recrites_les_notes_gardent_leur_force_et_leur_duree(self):
        """Le modèle de l'atelier compte en pour-cent et en pas : mesuré sur
        la carte, l'aller-retour changeait la vélocité de 4 844 notes sur
        5 203 (64 devenait 63) et allongeait 183 notes très brèves."""
        rel, origine = self._morceau()
        nom = self._basse(origine)
        doc = dxml.load(self.sd.abs(rel))
        pas = songwriter.STEP
        synthe = self._clip_de(doc.root, nom).find("noteRows")
        for rangee in list(synthe):
            synthe.remove(rangee)
        rangee = ET.SubElement(synthe, "noteRow")
        rangee.set("y", "45")
        voulues = [(0, pas, 64), (2 * pas, 3, 2), (4 * pas + 5, pas // 2, 97),
                   (9 * pas, 2 * pas, 127)]
        rangee.set("noteDataWithLift", encode_notes(
            [Note(pos=p, length=l, velocity=v) for p, l, v in voulues]))
        kit = next(c for c in doc.root.find("sessionClips")
                   if c.find("kitParams") is not None)
        premiere = next(r for r in kit.find("noteRows")
                        if r.get("noteDataWithLift"))
        coups = [(0, 1, 64), (4 * pas, pas, 33), (8 * pas, 5, 101)]
        premiere.set("noteDataWithLift", encode_notes(
            [Note(pos=p, length=l, velocity=v) for p, l, v in coups]))
        rang = int(premiere.get("drumIndex"))
        dxml.save(doc, self.sd.abs(rel), backup=False)

        neuf, _spec = self._recrire(self._ouvrir(rel), "EXACT")
        self.assertEqual(self._notes_du_fichier(neuf, nom), {45: voulues})
        self.assertEqual(self._notes_du_fichier(neuf)[rang], coups)

    def test_une_force_changee_dans_l_atelier_l_emporte(self):
        rel, origine = self._morceau()
        nom = self._basse(origine)
        projet = self._ouvrir(rel)
        piste = next(t for t in projet.tracks if t.name == nom)
        clip = piste.clips[0]
        copie = atelier.duplicate_clip(projet, piste.uid, clip.key)
        premiere = min(copie.events, key=lambda e: (e.start, e.note))
        force = atelier.accent_note(projet, piste.uid, copie.key,
                                    premiere.note, int(premiere.start))
        projet.sections[0].cells[piste.uid] = copie.key
        neuf, _spec = self._recrire(projet, "FORCE")
        ecrites = self._notes_du_fichier(neuf, nom)[premiere.note]
        self.assertEqual(ecrites[0][2], force * 127 // 100)

    def test_le_son_ne_porte_pas_l_arrangement_du_morceau(self):
        """Un instrument d'un morceau porte ses instances
        (``clipInstances``) : recopiées avec le son, elles remplaceraient
        l'arrangement du morceau récrit par celui de l'original."""
        rel, origine = self._morceau()
        nom = self._basse(origine)
        projet = self._ouvrir(rel)
        suite = atelier.add_section(projet, "Suite", bars=8)
        suite.cells = dict(projet.sections[0].cells)
        neuf, _spec = self._recrire(projet, "DEUX SECTIONS")
        instances = self._instrument(
            dxml.load(self.sd.abs(neuf)).root, nom).get("clipInstances")
        self.assertEqual((len(instances) - 2) // 24, 2,
                         "l'arrangement est celui du morceau d'origine")

    def test_le_plan_dit_quels_sons_viennent_du_morceau(self):
        rel, origine = self._morceau()
        nom = self._basse(origine)
        projet = self._ouvrir(rel)
        _rel, spec = self._recrire(projet, "PLAN 1")
        ligne = next(l for l in spec.summary if nom in l)
        self.assertIn("son du morceau", ligne)
        basse = next(t for t in projet.tracks if t.name == nom)
        self.assertTrue(atelier.source_kept(basse))
        atelier.regenerate_sound(projet, basse.uid)
        self.assertFalse(atelier.source_kept(basse))
        _rel, spec = self._recrire(projet, "PLAN 2")
        self.assertFalse(any("son du morceau" in l and nom in l
                             for l in spec.summary))


# --------------------------------------------------------------------------- #
# Jouer calé sur la machine
# --------------------------------------------------------------------------- #

class _Sortie:
    is_open = True

    def __init__(self):
        self.recus = []

    def note_on(self, note, velocity=100, channel=1):
        self.recus.append(("on", note, time.perf_counter()))
        return True

    def note_off(self, note, channel=1):
        self.recus.append(("off", note, time.perf_counter()))
        return True

    def all_notes_off(self, channel=None):
        pass


class TestJouerCaleSurLaMachine(unittest.TestCase):

    def test_la_position_suit_l_horloge(self):
        transport = Transport()
        t0 = time.perf_counter()
        transport.feed(midiport.START, at=t0)
        for k in range(10):
            transport.feed(midiport.CLOCK, at=t0 + k * 0.02)
        self.assertEqual(transport.ticks, 9)
        self.assertAlmostEqual(transport.period, 0.02, places=4)
        self.assertAlmostEqual(transport.time_of(12), t0 + 12 * 0.02,
                               places=4)
        self.assertAlmostEqual(transport.tempo, 125.0, places=1)

    def test_le_pointeur_de_position(self):
        """F2 en doubles-croches, puis CONTINUE : la première impulsion
        est à cette position."""
        transport = Transport()
        transport.feed(midiport.SONG_POSITION, 32, 0)     # 32 × 6 impulsions
        transport.feed(midiport.CONTINUE)
        transport.feed(midiport.CLOCK)
        self.assertEqual(transport.ticks, 192)
        transport.feed(midiport.STOP)
        self.assertFalse(transport.snapshot()[0])

    def test_la_prochaine_boucle(self):
        transport = Transport()
        maintenant = time.perf_counter()
        t0 = maintenant - 29 * 0.02
        transport.feed(midiport.START, at=t0)
        for k in range(30):
            transport.feed(midiport.CLOCK, at=t0 + k * 0.02)
        self.assertEqual(transport.next_boundary(96), 96)
        self.assertEqual(transport.next_boundary(24), 48)
        # Repartie : la première impulsion est le temps zéro, et la durée
        # d'une impulsion est déjà connue — on joue la boucle tout de suite.
        transport.feed(midiport.STOP)
        transport.feed(midiport.START)
        transport.feed(midiport.CLOCK)
        self.assertEqual(transport.ticks, 0)
        self.assertEqual(transport.next_boundary(96), 0)

    def test_le_clip_part_sur_la_mesure_et_suit_l_horloge(self):
        lien = DelugeLink()
        lien._out = _Sortie()
        periode = 60.0 / 123.0 / 24.0
        arret = threading.Event()
        depart = {}

        def horloge():
            lien.transport.feed(midiport.START)
            t0 = time.perf_counter() + 0.01
            depart["t0"] = t0
            k = 0
            while not arret.is_set():
                cible = t0 + k * periode
                while time.perf_counter() < cible:
                    time.sleep(0.0005)
                lien.transport.feed(midiport.CLOCK, at=cible)
                k += 1

        fil = threading.Thread(target=horloge, daemon=True)
        fil.start()
        try:
            time.sleep(0.6)                 # au milieu de la première mesure
            notes = [(s, 0.5, 36, 100) for s in range(0, 16, 4)]
            self.assertTrue(lien.play_synced(notes, 16, loops=1))
            for _ in range(400):
                if not lien.is_playing:
                    break
                time.sleep(0.01)
        finally:
            arret.set()
            fil.join(1.0)
        attaques = [t for kind, _n, t in lien._out.recus if kind == "on"]
        self.assertEqual(len(attaques), 4)
        # Au début de la mesure suivante, à quelques millisecondes près
        # (mesuré : 1,7 ms d'avance voulue, ±0,8 ms) : c'est sur un vrai
        # ordinateur que se juge la précision. Les machines de GitHub,
        # partagées, prennent du retard au hasard — 51 ms (macOS, 9 novembre
        # 2026), puis 124 ms (20 novembre). Un quart de seconde y attrape
        # encore ce qu'il faut attraper : un clip parti sans attendre la
        # mesure tomberait 1,35 s trop tôt, une note perdue manquerait.
        ecart = 0.25 if _os.environ.get("GITHUB_ACTIONS") else 0.012
        for attaque, pas in zip(attaques, range(0, 16, 4)):
            attendu = depart["t0"] + (96 + pas * 6) * periode
            self.assertAlmostEqual(attaque, attendu, delta=ecart)

    def test_la_machine_s_arrete_le_jeu_aussi(self):
        lien = DelugeLink()
        lien._out = _Sortie()
        t0 = time.perf_counter()
        lien.transport.feed(midiport.START, at=t0)
        for k in range(5):
            lien.transport.feed(midiport.CLOCK, at=t0 + k * 0.02)
        lien.transport.last = time.perf_counter()
        self.assertTrue(lien.play_synced([(0, 1, 60, 100)], 16, loops=0))
        lien.transport.feed(midiport.STOP)
        for _ in range(200):
            if not lien.is_playing:
                break
            time.sleep(0.01)
        self.assertFalse(lien.is_playing)

    def test_machine_arretee_le_clip_joue_au_tempo_donne(self):
        lien = DelugeLink()
        lien._out = _Sortie()
        self.assertTrue(lien.play_synced([(0, 1, 60, 100), (4, 1, 62, 100)],
                                         8, bpm=240.0))
        for _ in range(300):
            if not lien.is_playing:
                break
            time.sleep(0.01)
        attaques = [t for kind, _n, t in lien._out.recus if kind == "on"]
        self.assertEqual(len(attaques), 2)
        # 4 doubles-croches à 240 BPM : 250 ms. Sur les machines partagées
        # de GitHub, un coup retardé allonge ou raccourcit cet écart (33 à
        # 124 ms de retard vus en novembre 2026) : 120 ms de marge y restent
        # loin de l'erreur visée — le tempo ignoré, 120 BPM, doublerait
        # l'écart.
        ecart = 0.12 if _os.environ.get("GITHUB_ACTIONS") else 0.03
        self.assertAlmostEqual(attaques[1] - attaques[0], 0.25, delta=ecart)

    def test_les_notes_d_une_batterie_suivent_ses_rangees(self):
        projet = atelier.new_project(atelier.Style(genre="techno", seed=1),
                                     structure=False)
        batterie = next(t for t in projet.tracks if t.is_drums)
        notes, steps = atelier.live_notes(projet, batterie.uid, "A",
                                          kit_root=36)
        self.assertEqual(steps, 64)
        ordre = atelier.drum_rows(batterie)
        self.assertEqual(ordre[0], "Kick")
        kicks = [n for n in notes if n[2] == 36]
        self.assertEqual(len(kicks), len(batterie.clip("A")
                                         .pattern.tracks["Kick"]))


# --------------------------------------------------------------------------- #
# Modifier un son à la main
# --------------------------------------------------------------------------- #

class TestLesReglagesDuSon(CarteCase):
    """:mod:`soundedit` : chaque réglage se lit, s'écrit, se décrit en clair
    — et une retouche arrive jusque dans le morceau écrit."""

    def setUp(self):
        super().setUp()
        from delugeapp.core import soundedit

        self.se = soundedit
        self.son = synthgen.generate(synthgen.GenOptions(
            genre="house", role="pad", seed=4)).sound

    def test_chaque_reglage_va_et_revient(self):
        for c in self.se.CONTROLS:
            with self.subTest(reglage=c.key):
                son = self.se.copy_sound(self.son)
                if c.kind == "choice":
                    for valeur, _libelle in c.choices:
                        if c.key == "mode":
                            continue
                        self.se.set_value(son, c.key, valeur)
                        self.assertEqual(self.se.value(son, c.key), valeur)
                else:
                    for valeur in (c.minimum, c.maximum,
                                   (c.minimum + c.maximum) // 2):
                        self.se.set_value(son, c.key, valeur)
                        self.assertEqual(int(self.se.value(son, c.key)),
                                         valeur)
                    # Hors bornes : ramené aux bornes du menu de la machine.
                    self.se.set_value(son, c.key, c.maximum + 40)
                    self.assertEqual(int(self.se.value(son, c.key)),
                                     c.maximum)

    def test_ce_que_vaut_un_reglage(self):
        se, son = self.se, self.se.copy_sound(self.son)
        for cle, cran, attendu in (
                ("env1.decay", 13, "1,8 s"), ("env1.attack", 0, "instantané"),
                ("env1.sustain", 25, "50 %"), ("lpfFrequency", 19, "237 Hz"),
                ("lpfFrequency", 40, "6,2 kHz"), ("portamento", 0, "coupé"),
                ("portamento", 7, "58 ms"), ("volume", 25, "-12,0 dB"),
                ("pan", 0, "centre"), ("hpfFrequency", 0, "tout passe")):
            with self.subTest(reglage=cle, cran=cran):
                se.set_value(son, cle, cran)
                self.assertEqual(se.describe(son, cle), attendu)
        son.unison_num = 2
        se.set_value(son, "unison.detune", 8)
        self.assertEqual(se.describe(son, "unison.detune"), "±4,0 cents")
        # Un compte s'accorde : le français garde le singulier sous deux.
        se.set_value(son, "unison.detune", 2)
        self.assertEqual(se.describe(son, "unison.detune"), "±1,0 cent")
        for cle, cran, attendu in (
                ("osc1.transpose", 1, "+1 demi-ton"),
                ("osc1.transpose", -2, "-2 demi-tons"),
                ("osc1.cents", -1, "-1 cent"), ("osc1.cents", 7, "+7 cents")):
            with self.subTest(reglage=cle, cran=cran):
                se.set_value(son, cle, cran)
                self.assertEqual(se.describe(son, cle), attendu)

    def test_passer_en_fm_eteint_les_filtres_comme_la_machine(self):
        se, son = self.se, self.se.copy_sound(self.son)
        self.assertFalse(se.visible(son, "modulator1Amount"))
        se.set_value(son, "mode", "fm")
        self.assertEqual((son.lpf_mode, son.hpf_mode), ("Off", "Off"))
        self.assertTrue(se.visible(son, "modulator1Amount"))
        self.assertFalse(se.visible(son, "osc1.type"))
        se.set_value(son, "mode", "subtractive")
        self.assertEqual((son.lpf_mode, son.hpf_mode), ("24dB", "HPLadder"))

    def test_les_modulations(self):
        from delugeapp.core.model import PatchCable

        se, son = self.se, self.se.copy_sound(self.son)
        avant = len(son.patch_cables)
        cable = se.add_cable(son, "lfo1", "pitch", 5)
        self.assertEqual(len(son.patch_cables), avant + 1)
        self.assertEqual(se.describe_cable(cable), "±0,34 demi-ton")
        filtre = PatchCable("envelope2", "lpfFrequency",
                            PatchCable.amount_from_display(25))
        self.assertEqual(se.describe_cable(filtre), "±4,0 octaves")
        filtre.polarity = "unipolar"
        self.assertEqual(se.describe_cable(filtre), "+4,0 octaves")
        # Le français garde le singulier en dessous de deux.
        filtre.amount = PatchCable.amount_from_display(25 / 4)
        self.assertEqual(se.describe_cable(filtre), "+1,0 octave")
        se.set_cable(son, avant, destination="oscAPulseWidth", depth=-10,
                     polarity="unipolar")
        modifie = son.patch_cables[avant]
        self.assertEqual((modifie.destination, modifie.display(),
                          modifie.polarity),
                         ("oscAPhaseWidth", -10, "unipolar"))
        se.remove_cable(son, avant)
        self.assertEqual(len(son.patch_cables), avant)

    def test_les_differences_se_lisent(self):
        se, son = self.se, self.se.copy_sound(self.son)
        self.assertEqual(se.differences(self.son, son), [])
        se.set_value(son, "lpfFrequency", 44)
        # Un mode différent de celui du son (ce pad-là est déjà en 12 dB).
        se.set_value(son, "lpf_mode",
                     "24dB" if son.lpf_mode != "24dB" else "12dB")
        changes = se.differences(self.son, son)
        self.assertTrue(any(c.startswith("Coupure :") and c.endswith("→ 44")
                            for c in changes), changes)
        self.assertTrue(any(c.startswith("Passe-bas :") for c in changes))

    def test_une_retouche_arrive_dans_le_morceau_ecrit(self):
        """Le son retouché d'une piste est celui que le morceau porte — un
        aller-retour par le fichier, pas une supposition."""
        se = self.se
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        piste = next(t for t in projet.tracks if t.kind == "synth")
        son = se.copy_sound(piste.preset.sound)
        se.set_value(son, "lpfFrequency", 44)
        se.set_value(son, "env1.release", 30)
        cable = se.add_cable(son, "envelope2", "lpfFrequency", 20)
        cable.polarity = "unipolar"
        son.name = "MA NAPPE"
        self.assertTrue(atelier.edit_sound(projet, piste.uid, son))
        self.assertTrue(piste.edited)
        projet.sections = [atelier.AtelierSection(
            name="Boucle", bars=4,
            cells={t.uid: "A" for t in projet.tracks})]
        spec = atelier.to_song_spec(projet, "RETOUCHE", sd=self.sd,
                                    lib=self.lib)
        fait = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(fait.applied, fait.error)
        racine = dxml.load(self.sd.abs(fait.rel)).root
        clip = next(c for c in racine.find("sessionClips")
                    if c.get("instrumentPresetName") == "MA NAPPE")
        params = clip.find("soundParams")
        self.assertEqual(to_display(params.get("lpfFrequency")), 44)
        self.assertEqual(to_display(params.find("envelope1").get("release")),
                         30)
        cables = [(c.get("source"), c.get("destination"), c.get("polarity"))
                  for c in params.iter("patchCable")]
        self.assertIn(("envelope2", "lpfFrequency", "unipolar"), cables)

    def test_une_piste_du_morceau_d_origine_ne_se_retouche_pas(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        piste = next(t for t in projet.tracks if t.kind == "synth")
        piste.existing = {"kind": "sound", "name": "X"}
        avant = piste.preset
        self.assertFalse(atelier.edit_sound(projet, piste.uid,
                                            self.se.copy_sound(self.son)))
        self.assertIs(piste.preset, avant)

    def test_une_retouche_se_reporte_sur_une_variante(self):
        """``carry_edits`` : un réglage tourné l'est d'autant ; un choix reste,
        sauf si la variante change ce choix-là ; la FM éteint les filtres."""
        se = self.se
        depart = se.copy_sound(self.son)
        depart.mode, depart.lpf_mode = "subtractive", "24dB"
        se.set_value(depart, "lpfFrequency", 25)
        se.set_value(depart, "env2.decay", 10)
        depart.osc1.type, depart.osc2.type = "saw", "square"
        retouche = se.copy_sound(depart)
        se.set_value(retouche, "lpfFrequency", 31)
        se.set_value(retouche, "osc1.type", "triangle")
        se.set_value(retouche, "osc2.type", "sine")
        variante = se.copy_sound(depart)
        se.set_value(variante, "lpfFrequency", 48)
        se.set_value(variante, "osc2.type", "analogSaw")
        se.set_value(variante, "env2.decay", 18)
        variante.name = "VARIANTE 2"
        r = se.carry_edits(depart, retouche, variante)
        self.assertEqual(se.value(r, "lpfFrequency"), 50)   # 48 + 6, borné
        self.assertEqual(r.osc1.type, "triangle")           # la vôtre
        self.assertEqual(r.osc2.type, "analogSaw")          # celle de la variante
        self.assertEqual(se.value(r, "env2.decay"), 18)
        self.assertEqual(r.name, "VARIANTE 2")
        self.assertEqual(se.value(variante, "lpfFrequency"), 48)
        # Passé en FM à la main : filtres éteints, même si la variante en
        # tire un autre.
        fm = se.copy_sound(depart)
        se.set_value(fm, "mode", "fm")
        se.set_value(variante, "lpf_mode", "12dB")
        r = se.carry_edits(depart, fm, variante)
        self.assertEqual((r.mode, r.lpf_mode, r.hpf_mode), ("fm", "Off", "Off"))

    def test_les_modulations_retouchees_se_reportent(self):
        from delugeapp.core.model import param_of_destination

        se = self.se

        def cables(son):
            return {(c.source, param_of_destination(c.destination)):
                    (c.display(), c.polarity or "bipolar")
                    for c in son.patch_cables}

        depart = se.copy_sound(self.son)
        depart.patch_cables = []
        se.add_cable(depart, "lfo1", "lpfFrequency", 10)
        se.add_cable(depart, "envelope2", "lpfFrequency", 20)
        se.add_cable(depart, "velocity", "volume", 30)
        se.add_cable(depart, "note", "hpfFrequency", 8)
        retouche = se.copy_sound(depart)
        se.set_cable(retouche, 0, depth=16)
        se.set_cable(retouche, 1, polarity="unipolar")
        se.remove_cable(retouche, 2)
        se.add_cable(retouche, "lfo2", "pan", 17)
        variante = se.copy_sound(depart)
        se.set_cable(variante, 0, depth=30)
        se.remove_cable(variante, 3)
        se.add_cable(variante, "random", "pitch", 5)
        r = cables(se.carry_edits(depart, retouche, variante))
        self.assertEqual(r, {
            ("lfo1", "lpfFrequency"): (36, "bipolar"),        # 30 + 6
            ("envelope2", "lpfFrequency"): (20, "unipolar"),  # votre polarité
            ("random", "pitch"): (5, "bipolar"),              # ajoutée par elle
            ("lfo2", "pan"): (17, "bipolar"),                 # ajoutée par vous
        })                      # retirées : la vôtre, et celle de la variante

    def test_les_variantes_d_un_son_retouche_gardent_les_retouches(self):
        """La demande : « une fois un son retouché, les 8 variantes proposées
        doivent prendre en compte les modifications apportées au son »."""
        from delugeapp.core.model import param_of_destination

        se = self.se
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        piste = next(t for t in projet.tracks if t.kind == "synth")
        genere = se.copy_sound(piste.preset.sound)
        self.assertFalse(any(v.retouched for v in atelier.sound_variations(
            projet, piste.uid, 8, seed=5)))
        son = se.copy_sound(genere)
        se.set_value(son, "env1.release", 44)
        se.set_value(son, "osc1.type", "triangle")
        se.add_cable(son, "lfo2", "pan", 17)
        son.name = "MA NAPPE"
        atelier.edit_sound(projet, piste.uid, son)
        variantes = atelier.sound_variations(projet, piste.uid, 8, seed=5)
        self.assertEqual(len(variantes), 8)
        for v in variantes:
            with self.subTest(variante=v.label):
                r = v.preset.sound
                brute = synthgen.generate(v.options).sound
                ecart = se.value(brute, "env1.release") \
                    - se.value(genere, "env1.release")
                self.assertEqual(se.value(r, "env1.release"),
                                 max(0, min(50, 44 + ecart)))
                if brute.osc1.type == genere.osc1.type:
                    self.assertEqual(r.osc1.type, "triangle")
                self.assertIn(("lfo2", "pan", 17), [
                    (c.source, param_of_destination(c.destination),
                     c.display()) for c in r.patch_cables])
                self.assertTrue(v.preset.name.startswith("MA NAPPE "))
                self.assertTrue(v.retouched)
                self.assertEqual(r.arp.mode, "off")
        # Adoptée, la variante reste retouchée, et ses propres variantes
        # gardent la modulation ajoutée à la main.
        atelier.adopt_sound(projet, piste.uid, variantes[0])
        self.assertTrue(piste.edited)
        for v in atelier.sound_variations(projet, piste.uid, 8, seed=6):
            self.assertIn(("lfo2", "pan"), [
                (c.source, param_of_destination(c.destination))
                for c in v.preset.sound.patch_cables])

    def test_une_variante_qui_ne_change_plus_rien_est_ecartee(self):
        from unittest import mock

        se = self.se
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        piste = next(t for t in projet.tracks if t.kind == "synth")
        son = se.copy_sound(piste.preset.sound)
        se.set_value(son, "env1.release", 44)
        atelier.edit_sound(projet, piste.uid, son)
        # Une variante qui serait le son généré lui-même : retouchée, elle
        # redevient le son de la piste.
        pareille = synthgen.Variant("Pareille", piste.options,
                                    atelier._generate(piste.options))
        autre = synthgen.style_variations(piste.options, 1, seed=1)[0]
        with mock.patch.object(synthgen, "style_variations",
                               return_value=[pareille, autre]):
            out = atelier.sound_variations(projet, piste.uid, 8, seed=1)
        self.assertEqual([v.label for v in out], [autre.label])



# --------------------------------------------------------------------------- #
# Ce que l'atelier garde (7 novembre 2026)
# --------------------------------------------------------------------------- #

class TestLAtelierGardeLeTravail(CarteCase):
    """Les notes dessinées, le brouillon, la version qu'on remplace."""

    def _basse(self, projet):
        piste = next(t for t in projet.tracks if t.part == "Basse")
        return piste, piste.clips[0]

    def test_une_note_s_ajoute_puis_se_retire(self):
        projet = atelier.new_project(atelier.Style(genre="techno", seed=4))
        piste, clip = self._basse(projet)
        clip.events[:] = []
        self.assertTrue(atelier.toggle_note(projet, piste.uid, clip.key,
                                            45, 3))
        self.assertEqual([(e.start, e.length, e.note) for e in clip.events],
                         [(3.0, 2.0, 45)])
        # Un clic sur la note, à son second pas, la retire.
        self.assertFalse(atelier.toggle_note(projet, piste.uid, clip.key,
                                             45, 4))
        self.assertEqual(clip.events, [])

    def test_une_note_neuve_ne_chevauche_pas_la_suivante(self):
        """Le Deluge ignore une note qui chevauche la précédente sur sa
        rangée : la neuve s'arrête où la suivante commence."""
        projet = atelier.new_project(atelier.Style(genre="techno", seed=4))
        piste, clip = self._basse(projet)
        clip.events[:] = [accomp.NoteEvent(5.0, 1.0, 45, 90)]
        atelier.toggle_note(projet, piste.uid, clip.key, 45, 4)
        self.assertEqual(sorted((e.start, e.length) for e in clip.events),
                         [(4.0, 1.0), (5.0, 1.0)])

    def test_une_piste_cv_reste_monophonique(self):
        projet = atelier.new_project(atelier.Style(genre="techno", seed=4))
        piste = atelier.add_track(projet, "cv", "Basse")
        clip = piste.clips[0]
        clip.events[:] = [accomp.NoteEvent(2.0, 4.0, 40, 90),
                          accomp.NoteEvent(8.0, 1.0, 43, 90)]
        atelier.toggle_note(projet, piste.uid, clip.key, 48, 3)
        self.assertEqual(sorted((e.start, e.note) for e in clip.events),
                         [(3.0, 48), (8.0, 43)])

    def test_un_clip_du_deluge_se_dessine(self):
        projet = atelier.new_project(atelier.Style(genre="techno", seed=4))
        piste, clip = self._basse(projet)
        clip.existing = 0
        libre = next(n for n in range(30, 90)
                     if n not in {e.note for e in clip.events})
        self.assertTrue(atelier.toggle_note(projet, piste.uid, clip.key,
                                            libre, 0))
        self.assertIn(libre, {e.note for e in clip.events})

    def test_le_brouillon_rend_le_projet_entier(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=5),
                                     sd=self.sd, lib=self.lib)
        projet.written["SONGS/X.XML"] = "ab" * 32
        repris, meta = atelier.load_draft(
            atelier.dump_draft(projet, {"step": "Clips"}))
        self.assertEqual(meta, {"step": "Clips"})
        self.assertEqual(repris.written, projet.written)
        self.assertEqual([t.part for t in repris.tracks],
                         [t.part for t in projet.tracks])
        batterie = next(t for t in repris.tracks if t.is_drums)
        self.assertEqual([r.file_name for r in batterie.kit.rows],
                         [r.file_name for r in next(
                             t for t in projet.tracks if t.is_drums).kit.rows])
        self.assertEqual(
            atelier.to_song_spec(repris, "A", sd=self.sd, lib=self.lib).bpm,
            atelier.to_song_spec(projet, "A", sd=self.sd, lib=self.lib).bpm)

    def test_un_brouillon_d_avant_un_champ_neuf_se_relit(self):
        """``pickle`` ne passe pas par le constructeur : un champ ajouté au
        code depuis restait absent, et la première lecture levait."""
        projet = atelier.new_project(atelier.Style(genre="house", seed=5))
        del projet.__dict__["written"]
        del projet.sections[0].__dict__["cells"]
        repris, _meta = atelier.load_draft(atelier.dump_draft(projet))
        self.assertEqual(repris.written, {})
        self.assertEqual(repris.sections[0].cells, {})

    def test_un_brouillon_abime_est_refuse(self):
        for octets in (b"", b"pas un brouillon",
                       __import__("pickle").dumps({"format": 99})):
            with self.subTest(octets=octets[:12]):
                with self.assertRaises(ValueError):
                    atelier.load_draft(octets)

    def test_seul_un_morceau_inchange_se_remplace(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=5),
                                     sd=self.sd, lib=self.lib)
        spec = atelier.to_song_spec(projet, "REMPLACE", sd=self.sd,
                                    lib=self.lib)
        premier = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(premier.applied)
        cible = self.sd.abs(premier.rel)
        empreinte = songwriter.file_sha256(cible)
        ancien = cible.read_bytes()

        # Une empreinte fausse : rien n'est remplacé, rien n'est écrit.
        refus = songwriter.write_song(self.sd, spec, apply=True,
                                      replace=premier.rel,
                                      expected_sha="0" * 64)
        self.assertFalse(refus.applied)
        self.assertEqual(cible.read_bytes(), ancien)

        projet.style.bpm = 131
        spec = atelier.to_song_spec(projet, "REMPLACE", sd=self.sd,
                                    lib=self.lib)
        plan = songwriter.write_song(self.sd, spec, replace=premier.rel,
                                     expected_sha=empreinte)
        self.assertTrue(plan.ok)
        self.assertIn("_BACKUP", plan.text())
        fait = songwriter.write_song(self.sd, spec, apply=True,
                                     replace=premier.rel,
                                     expected_sha=empreinte)
        self.assertTrue(fait.applied, fait.error)
        self.assertEqual(fait.rel, premier.rel)
        self.assertNotEqual(cible.read_bytes(), ancien)
        self.assertEqual(self.sd.abs(fait.kept).read_bytes(), ancien)
        self.assertEqual(sorted(p.name for p in (self.root / "SONGS")
                                .iterdir()), ["REMPLACE.XML"])


# --------------------------------------------------------------------------- #
# Les clips qu'on reprend à la main, l'écoute en contexte, le volume
# --------------------------------------------------------------------------- #

class TestLesClipsALaMain(unittest.TestCase):
    """Clip vide, copie, longueur doublée, octave, force d'un coup."""

    def setUp(self):
        self.projet = atelier.new_project(atelier.Style(genre="house",
                                                        seed=6))
        par_part = {t.part: t for t in self.projet.tracks}
        self.batterie, self.basse = par_part["Batterie"], par_part["Basse"]

    def test_un_clip_vide_se_dessine(self):
        for piste in (self.batterie, self.basse):
            with self.subTest(piste=piste.part):
                clip = atelier.empty_clip(self.projet, piste.uid, bars=2)
                self.assertEqual((clip.bars, clip.note_count, clip.origin),
                                 (2, 0, "vide"))
                self.assertIs(piste.clips[-1], clip)
        clip = self.batterie.clips[-1]
        self.assertEqual(clip.pattern.steps, 32)
        self.assertTrue(atelier.toggle_hit(self.projet, self.batterie.uid,
                                           clip.key, "Kick", 0))
        clip = self.basse.clips[-1]
        self.assertTrue(atelier.toggle_note(self.projet, self.basse.uid,
                                            clip.key, 45, 0, length=6))
        self.assertEqual([(e.start, e.length) for e in clip.events],
                         [(0.0, 6.0)])

    def test_la_copie_ne_touche_pas_a_l_original(self):
        for piste in (self.batterie, self.basse):
            with self.subTest(piste=piste.part):
                source = piste.clips[0]
                avant = source.note_count
                copie = atelier.duplicate_clip(self.projet, piste.uid,
                                               source.key)
                self.assertEqual((copie.parent, copie.origin, copie.bars),
                                 (source.key, "copie", source.bars))
                self.assertEqual(copie.note_count, avant)
                self.assertNotEqual(copie.key, source.key)
        copie = self.basse.clips[-1]
        copie.events.clear()
        self.assertTrue(self.basse.clips[0].events)
        copie = self.batterie.clips[-1]
        copie.pattern.tracks.clear()
        self.assertTrue(self.batterie.clips[0].pattern.tracks)

    def test_la_copie_d_un_clip_du_deluge_se_dessine(self):
        source = self.basse.clips[0]
        source.existing = 3
        copie = atelier.duplicate_clip(self.projet, self.basse.uid,
                                       source.key)
        self.assertIsNone(copie.existing)
        libre = next(n for n in range(30, 90)
                     if n not in {e.note for e in copie.events})
        self.assertTrue(atelier.toggle_note(self.projet, self.basse.uid,
                                            copie.key, libre, 0))

    def test_doubler_repete_le_contenu(self):
        clip = self.basse.clips[0]
        notes = [(e.start, e.note) for e in clip.events]
        pas = clip.steps
        atelier.double_clip(self.projet, self.basse.uid, clip.key)
        self.assertEqual(clip.bars, 8)
        self.assertEqual(sorted((e.start, e.note) for e in clip.events),
                         sorted(notes + [(s + pas, n) for s, n in notes]))
        clip = self.batterie.clips[0]
        coups = {nom: sorted(float(s.pos) for s in liste)
                 for nom, liste in clip.pattern.tracks.items()}
        pas = clip.steps
        atelier.double_clip(self.projet, self.batterie.uid, clip.key)
        self.assertEqual(clip.pattern.steps, 2 * pas)
        for nom, positions in coups.items():
            self.assertEqual(
                sorted(float(s.pos) for s in clip.pattern.tracks[nom]),
                sorted(positions + [p + pas for p in positions]), nom)
        # Le second passage reste éditable case par case.
        self.assertTrue(clip.pattern.tracks.get("Kick"))
        case = max(rhythm.cell(s)
                   for s in clip.pattern.tracks["Kick"])
        self.assertFalse(atelier.toggle_hit(self.projet, self.batterie.uid,
                                            clip.key, "Kick", case))

    def test_doubler_s_arrete_a_seize_mesures(self):
        clip = self.basse.clips[0]
        atelier.double_clip(self.projet, self.basse.uid, clip.key)
        atelier.double_clip(self.projet, self.basse.uid, clip.key)
        self.assertEqual(clip.bars, atelier.MAX_BARS)
        avant = len(clip.events)
        with self.assertRaises(ValueError):
            atelier.double_clip(self.projet, self.basse.uid, clip.key)
        self.assertEqual((clip.bars, len(clip.events)),
                         (atelier.MAX_BARS, avant))

    def test_une_octave_plus_bas_puis_plus_haut(self):
        clip = self.basse.clips[0]
        notes = [e.note for e in clip.events]
        self.assertEqual(atelier.transpose_clip(self.projet, self.basse.uid,
                                                clip.key, -12), len(notes))
        self.assertEqual([e.note for e in clip.events],
                         [n - 12 for n in notes])
        atelier.transpose_clip(self.projet, self.basse.uid, clip.key, 12)
        self.assertEqual([e.note for e in clip.events], notes)

    def test_une_octave_de_trop_ne_change_rien(self):
        clip = self.basse.clips[0]
        clip.events[0].note = 5
        notes = [e.note for e in clip.events]
        with self.assertRaises(ValueError):
            atelier.transpose_clip(self.projet, self.basse.uid, clip.key, -12)
        self.assertEqual([e.note for e in clip.events], notes)
        with self.assertRaises(ValueError):
            atelier.transpose_clip(self.projet, self.batterie.uid,
                                   self.batterie.clips[0].key, 12)

    def test_un_clip_du_deluge_se_retouche(self):
        clip = self.basse.clips[0]
        clip.existing = 0
        mesures = clip.bars
        hauteurs = sorted(e.note for e in clip.events)
        atelier.double_clip(self.projet, self.basse.uid, clip.key)
        self.assertEqual(clip.bars, 2 * mesures)
        self.assertEqual(atelier.transpose_clip(
            self.projet, self.basse.uid, clip.key, 12), 2 * len(hauteurs))
        premiere = min(clip.events, key=lambda e: (e.start, e.note))
        self.assertIsNotNone(atelier.accent_note(
            self.projet, self.basse.uid, clip.key, premiere.note,
            int(premiere.start)))

    def test_la_force_d_un_coup_tourne(self):
        clip = atelier.empty_clip(self.projet, self.batterie.uid, bars=1)
        uid = self.batterie.uid
        self.assertIsNone(atelier.accent_hit(self.projet, uid, clip.key,
                                             "Kick", 4))
        atelier.toggle_hit(self.projet, uid, clip.key, "Kick", 4)
        vues = [atelier.accent_hit(self.projet, uid, clip.key, "Kick", 4)
                for _ in range(4)]
        self.assertEqual(vues, [70, 40, 100, 70])
        self.assertEqual(clip.pattern.tracks["Kick"][0].velocity, 70)

    def test_la_force_d_une_note_tourne(self):
        clip = atelier.empty_clip(self.projet, self.basse.uid, bars=1)
        uid = self.basse.uid
        atelier.toggle_note(self.projet, uid, clip.key, 45, 2, length=4)
        self.assertIsNone(atelier.accent_note(self.projet, uid, clip.key,
                                              45, 9))
        # Où qu'on touche la note, c'est elle qui change : 90, puis 70.
        self.assertEqual(atelier.accent_note(self.projet, uid, clip.key,
                                             45, 5), 70)
        self.assertEqual(atelier.accent_note(self.projet, uid, clip.key,
                                             45, 2), 40)
        self.assertEqual(atelier.accent_note(self.projet, uid, clip.key,
                                             45, 2), 100)


class TestDeplacerUneNote(unittest.TestCase):
    """Une note se tire : elle se déplace, se rallonge, prend une force
    exacte — dans les règles de la machine."""

    def setUp(self):
        self.projet = atelier.new_project(atelier.Style(genre="house",
                                                        seed=6))
        par_part = {t.part: t for t in self.projet.tracks}
        self.batterie, self.basse = par_part["Batterie"], par_part["Basse"]
        self.uid = self.basse.uid
        self.clip = atelier.empty_clip(self.projet, self.uid, bars=2)

    def _pose(self, note, pas, duree=2.0, piste=None, clip=None):
        atelier.toggle_note(self.projet, piste or self.uid,
                            (clip or self.clip).key, note, pas, length=duree)

    def _notes(self, clip=None):
        return [(e.start, e.length, e.note)
                for e in (clip or self.clip).events]

    def _deplace(self, note, pas, vers_note, vers_pas):
        return atelier.move_note(self.projet, self.uid, self.clip.key, note,
                                 pas, vers_note, vers_pas)

    def test_une_note_se_deplace_en_temps_et_en_hauteur(self):
        self._pose(45, 4, 3.0)
        # Saisie par son milieu (le pas 5), lâchée trois pas plus loin et une
        # quinte plus haut : son départ avance d'autant.
        note = self._deplace(45, 5, 52, 8)
        self.assertEqual(self._notes(), [(7.0, 3.0, 52)])
        self.assertIs(note, self.clip.events[0])

    def test_sa_force_et_sa_condition_la_suivent(self):
        self._pose(45, 4)
        note = self.clip.events[0]
        note.velocity, note.probability = 63, 50
        self._deplace(45, 4, 47, 6)
        self.assertEqual((note.velocity, note.probability), (63, 50))

    def test_un_depart_hors_grille_garde_son_ecart(self):
        self._pose(45, 2)
        self.clip.events[0].start = 2.37
        self._deplace(45, 2, 45, 5)
        self.assertAlmostEqual(self.clip.events[0].start, 5.37)
        # Jusqu'aux bords du clip : le premier pas, le dernier.
        self._deplace(45, 5, 45, -20)
        self.assertAlmostEqual(self.clip.events[0].start, 0.37)
        self._deplace(45, 0, 45, 90)
        self.assertAlmostEqual(self.clip.events[0].start, 31.37)

    def test_dans_une_case_partagee_c_est_la_note_qui_y_part(self):
        # Une note finit à 2,5 pas, une autre de même hauteur part à 2,6 :
        # la case 2 désigne celle qui y part.
        self._pose(45, 0)
        self._pose(45, 3)
        finit, part = self.clip.events
        finit.start, finit.length = 0.5, 2.0
        part.start, part.length = 2.6, 1.0
        self._deplace(45, 2, 50, 2)
        self.assertEqual((finit.note, part.note), (45, 50))

    def test_les_notes_restent_rangees_par_depart(self):
        self._pose(45, 0)
        self._pose(47, 4)
        self._deplace(45, 0, 45, 8)
        self.assertEqual(self._notes(), [(4.0, 2.0, 47), (8.0, 2.0, 45)])

    def test_elle_reste_dans_le_clip(self):
        self._pose(45, 4, 4.0)
        # Au-delà de la fin : le dernier pas, et ce qui dépasse est coupé.
        self._deplace(45, 4, 45, 40)
        self.assertEqual(self._notes(), [(31.0, 1.0, 45)])
        # Avant le début : le premier pas.
        self._deplace(45, 31, 45, -9)
        self.assertEqual(self._notes(), [(0.0, 1.0, 45)])
        # Sous la note la plus grave, au-dessus de la plus aiguë.
        self._deplace(45, 0, -4, 0)
        self.assertEqual(self._notes(), [(0.0, 1.0, 0)])
        self._deplace(0, 0, 300, 0)
        self.assertEqual(self._notes(), [(0.0, 1.0, 127)])

    def test_sa_duree_s_arrete_a_la_note_suivante_de_meme_hauteur(self):
        self._pose(45, 0, 6.0)
        self._pose(50, 10, 2.0)
        self._deplace(45, 0, 50, 6)
        self.assertEqual(self._notes(), [(6.0, 4.0, 50), (10.0, 2.0, 50)])

    def test_elle_ne_se_pose_pas_dans_une_autre_note(self):
        self._pose(45, 0, 2.0)
        self._pose(50, 8, 6.0)
        avant = self._notes()
        self.assertIsNone(self._deplace(45, 0, 50, 10))
        self.assertEqual(self._notes(), avant)

    def test_elle_passe_par_dessus_elle_meme(self):
        # Avancée d'un pas, sur sa propre hauteur : ce n'est pas « une autre
        # note », et sa durée ne se coupe pas sur elle-même.
        self._pose(45, 4, 4.0)
        self._deplace(45, 4, 45, 5)
        self.assertEqual(self._notes(), [(5.0, 4.0, 45)])

    def test_une_piste_a_une_voix_perd_les_notes_recouvertes(self):
        cv = atelier.add_track(self.projet, "cv", clip=False)
        clip = atelier.empty_clip(self.projet, cv.uid, bars=1)
        for note, pas in ((40, 0), (43, 4), (47, 8)):
            self._pose(note, pas, 2.0, piste=cv.uid, clip=clip)
        atelier.move_note(self.projet, cv.uid, clip.key, 40, 0, 52, 4)
        self.assertEqual(self._notes(clip), [(4.0, 2.0, 52), (8.0, 2.0, 47)])

    def test_lachee_ou_elle_etait_rien_ne_change(self):
        self._pose(45, 4, 3.0)
        self.assertIsNone(self._deplace(45, 5, 45, 5))
        self.assertIsNone(self._deplace(45, 9, 47, 12))     # case vide
        self.assertEqual(self._notes(), [(4.0, 3.0, 45)])

    def test_rallonger_s_arrete_a_la_fin_du_clip_et_a_la_suivante(self):
        self._pose(45, 2, 2.0)
        note = atelier.resize_note(self.projet, self.uid, self.clip.key, 45,
                                   3, 7)
        self.assertEqual(self._notes(), [(2.0, 7.0, 45)])
        self.assertIs(note, self.clip.events[0])
        self._pose(45, 12, 2.0)
        atelier.resize_note(self.projet, self.uid, self.clip.key, 45, 2, 30)
        self.assertEqual(self._notes()[0], (2.0, 10.0, 45))
        # Déjà à cette longueur : rien ne change, et c'est dit.
        self.assertIsNone(atelier.resize_note(self.projet, self.uid,
                                              self.clip.key, 45, 2, 10))
        atelier.resize_note(self.projet, self.uid, self.clip.key, 45, 12, 99)
        self.assertEqual(self._notes()[1], (12.0, 20.0, 45))
        self.assertIsNone(atelier.resize_note(self.projet, self.uid,
                                              self.clip.key, 60, 0, 4))

    def test_raccourcir_garde_un_quart_de_pas(self):
        self._pose(45, 2, 6.0)
        atelier.resize_note(self.projet, self.uid, self.clip.key, 45, 2, 0)
        self.assertEqual(self._notes(), [(2.0, 0.25, 45)])

    def test_rallonger_sur_une_piste_a_une_voix_s_arrete_a_la_suivante(self):
        cv = atelier.add_track(self.projet, "cv", clip=False)
        clip = atelier.empty_clip(self.projet, cv.uid, bars=1)
        self._pose(40, 0, 2.0, piste=cv.uid, clip=clip)
        self._pose(47, 6, 2.0, piste=cv.uid, clip=clip)
        atelier.resize_note(self.projet, cv.uid, clip.key, 40, 0, 12)
        self.assertEqual(self._notes(clip), [(0.0, 6.0, 40), (6.0, 2.0, 47)])

    def test_la_force_exacte_se_pose_entre_1_et_100(self):
        self._pose(45, 2, 4.0)
        pose = lambda force: atelier.set_note_velocity(     # noqa: E731
            self.projet, self.uid, self.clip.key, 45, 4, force)
        self.assertEqual(pose(63), 63)
        self.assertEqual(self.clip.events[0].velocity, 63)
        self.assertEqual(pose(0), 1)
        self.assertEqual(pose(400), 100)
        self.assertIsNone(atelier.set_note_velocity(
            self.projet, self.uid, self.clip.key, 45, 20, 50))

    def test_une_batterie_refuse_ces_gestes(self):
        clip = self.batterie.clips[0]
        for geste in (
                lambda: atelier.move_note(self.projet, self.batterie.uid,
                                          clip.key, 60, 0, 62, 2),
                lambda: atelier.resize_note(self.projet, self.batterie.uid,
                                            clip.key, 60, 0, 4),
                lambda: atelier.set_note_velocity(
                    self.projet, self.batterie.uid, clip.key, 60, 0, 50)):
            with self.assertRaises(ValueError):
                geste()


class TestLaStructureEtLEcoute(unittest.TestCase):
    """Dupliquer une section, écouter un clip avec le morceau, faire taire
    une piste."""

    def setUp(self):
        self.projet = atelier.new_project(atelier.Style(genre="house",
                                                        seed=6))
        self.par_part = {t.part: t for t in self.projet.tracks}

    def test_la_copie_d_une_section_la_suit(self):
        projet = self.projet
        noms = [s.name for s in projet.sections]
        rang = next(i for i, s in enumerate(projet.sections)
                    if s.kind == "pic")
        source = projet.sections[rang]
        place = atelier.duplicate_section(projet, rang)
        self.assertEqual(place, rang + 1)
        copie = projet.sections[place]
        self.assertEqual((copie.bars, copie.cells, copie.kind),
                         (source.bars, source.cells, source.kind))
        self.assertIsNot(copie.cells, source.cells)
        self.assertIsNone(copie.existing)
        self.assertNotIn(copie.name, noms)
        self.assertEqual(len(projet.sections), len(noms) + 1)
        with self.assertRaises(ValueError):
            atelier.duplicate_section(projet, 99)

    def test_le_nom_d_une_copie_prend_le_numero_libre(self):
        projet = self.projet
        projet.sections[0].name = "Refrain"
        projet.sections[1].name = "Refrain 2"
        place = atelier.duplicate_section(projet, 1)
        self.assertEqual(projet.sections[place].name, "Refrain 3")

    def test_une_piste_muette_se_tait(self):
        projet = self.projet
        plein = atelier.fullest_section(projet)
        parties, batterie, mesures = atelier.section_parts(projet, plein)
        self.assertIsNotNone(batterie)
        self.assertGreaterEqual(len(parties), 2)
        basse = self.par_part["Basse"]
        seules = {basse.uid}
        parties, batterie, _m = atelier.section_parts(projet, plein,
                                                      only=seules)
        self.assertIsNone(batterie)
        self.assertEqual(list(parties), [atelier._part_key(basse)])
        parties, batterie, _m = atelier.section_parts(projet, plein,
                                                      only=set())
        self.assertEqual((parties, batterie), ({}, None))

    def test_un_passage_s_ecoute_depuis_sa_mesure(self):
        """Le guide fait entendre un constat là où il est : deux mesures à
        partir de la troisième, pas le début de la section."""
        projet = self.projet
        plein = atelier.fullest_section(projet)
        basse = self.par_part["Basse"]
        cle = atelier._part_key(basse)
        entier, motif, _m = atelier.section_parts(projet, plein, max_bars=4)
        parties, batterie, mesures = atelier.section_parts(
            projet, plein, max_bars=2, first=2)
        self.assertEqual(mesures, 2)
        attendu = sorted((round(e.start - 32, 3), e.note)
                         for e in entier[cle] if 32 <= e.start < 64)
        self.assertTrue(attendu, "la basse joue dans ces mesures")
        self.assertEqual(sorted((round(e.start, 3), e.note)
                                for e in parties[cle]), attendu)
        self.assertTrue(all(0 <= e.start < 32 for e in parties[cle]))
        # La batterie aussi, ramenée au début.
        coups = sorted((nom, round(float(s.pos) - 32, 3))
                       for nom, pas in motif.tracks.items() for s in pas
                       if 32 <= float(s.pos) < 64)
        self.assertEqual(sorted((nom, round(float(s.pos), 3))
                                for nom, pas in batterie.tracks.items()
                                for s in pas), coups)
        self.assertEqual(batterie.steps, 32)
        # Sans mesure de départ, rien ne change.
        debut, _b, _m = atelier.section_parts(projet, plein, max_bars=2)
        self.assertEqual(sorted((e.start, e.note) for e in debut[cle]),
                         sorted((e.start, e.note) for e in entier[cle]
                                if e.start < 32))

    def test_un_passage_au_dela_de_la_section_est_ramene_dans_ses_bornes(self):
        projet = self.projet
        plein = atelier.fullest_section(projet)
        total = int(projet.sections[plein].bars)
        _p, _b, mesures = atelier.section_parts(projet, plein, max_bars=4,
                                                first=total + 9)
        self.assertEqual(mesures, 4)
        parties, _b, mesures = atelier.section_parts(projet, plein,
                                                     max_bars=4,
                                                     first=total - 1)
        self.assertEqual(mesures, 1, "il ne reste qu'une mesure")
        self.assertTrue(all(0 <= e.start < 16 for notes in parties.values()
                            for e in notes))

    def test_un_clip_s_ecoute_avec_le_morceau(self):
        projet = self.projet
        basse, batterie = self.par_part["Basse"], self.par_part["Batterie"]
        neuf = atelier.vary_clip(projet, basse.uid, basse.clips[0].key,
                                 "notes")
        # Placé nulle part : il prend la section qu'on regarde.
        cible = atelier.fullest_section(projet)
        parties, motif, mesures, section = atelier.context_parts(
            projet, basse.uid, neuf.key, section=cible)
        self.assertEqual(section, cible)
        self.assertIsNotNone(motif)
        cle = atelier._part_key(basse)
        self.assertEqual(sorted((e.start, e.note) for e in parties[cle]
                                if e.start < neuf.steps),
                         sorted((e.start, e.note) for e in neuf.events))
        self.assertGreater(len(parties), 1)
        self.assertGreaterEqual(mesures, neuf.bars)
        # Placé dans une section, c'est celle-là qu'on entend.
        atelier.set_cell(projet, 0, basse.uid, neuf.key)
        _p, _m, _b, section = atelier.context_parts(projet, basse.uid,
                                                    neuf.key, section=cible)
        self.assertEqual(section, 0)
        # Sa piste muette, il sonne quand même ; les autres se taisent.
        parties, motif, _b, _s = atelier.context_parts(
            projet, basse.uid, neuf.key, only={batterie.uid})
        self.assertEqual(list(parties), [cle])

    def test_le_plus_long_clip_donne_la_duree(self):
        projet = self.projet
        basse, accords = self.par_part["Basse"], self.par_part["Accords"]
        court = atelier.empty_clip(projet, basse.uid, bars=1)
        atelier.toggle_note(projet, basse.uid, court.key, 40, 0)
        section = next(i for i, s in enumerate(projet.sections)
                       if s.cells.get(accords.uid))
        _p, _m, mesures, _s = atelier.context_parts(projet, basse.uid,
                                                    court.key,
                                                    section=section)
        self.assertEqual(mesures, 4)
        _p, _m, mesures, _s = atelier.context_parts(
            projet, basse.uid, court.key, section=section, only=set())
        self.assertEqual(mesures, 1)

    def test_sans_section_le_clip_joue_seul(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=6),
                                     structure=False)
        basse = next(t for t in projet.tracks if t.part == "Basse")
        parties, motif, mesures, section = atelier.context_parts(
            projet, basse.uid, basse.clips[0].key)
        self.assertEqual((list(parties), motif, section),
                         ([atelier._part_key(basse)], None, -1))
        self.assertEqual(mesures, basse.clips[0].bars)

    def test_un_rendu_replie_tourne_en_mesure(self):
        from delugeapp.core import render

        audio = np.zeros((1000, 2), dtype=np.float32)
        audio[0] = 0.5                 # le premier temps
        audio[450] = 0.25              # la queue, après la dernière mesure
        boucle = render.loop_fold(audio, 400 / 44100.0, 44100)
        self.assertEqual(boucle.shape, (400, 2))
        self.assertAlmostEqual(float(boucle[0, 0]), 0.5)
        self.assertAlmostEqual(float(boucle[50, 0]), 0.25)
        # Plus court que la boucle : complété de silence.
        boucle = render.loop_fold(audio[:100], 400 / 44100.0, 44100)
        self.assertEqual(boucle.shape, (400, 2))
        self.assertEqual(float(np.abs(boucle[100:]).max()), 0.0)


class TestLeVolumeDUnePiste(CarteCase):
    """Le volume réglé s'entend, s'écrit, et suit la piste quand elle change
    de son."""

    def setUp(self):
        super().setUp()
        self.projet = atelier.new_project(atelier.Style(genre="house",
                                                        seed=6),
                                          sd=self.sd, lib=self.lib,
                                          kinds={"Mélodie": "midi"})
        self.par_part = {t.part: t for t in self.projet.tracks}

    def test_le_cran_du_kit_d_un_morceau_neuf(self):
        from delugeapp.core import render

        self.assertEqual(atelier.KIT_VOLUME, render.SONG_VOLUME)
        self.assertEqual(atelier.track_volume(self.par_part["Batterie"]), 35)

    def test_une_piste_midi_n_a_pas_de_volume(self):
        midi = self.par_part["Mélodie"]
        self.assertIsNone(atelier.track_volume(midi))
        self.assertFalse(atelier.set_track_volume(self.projet, midi.uid, 30))
        self.assertEqual(atelier.describe_volume(midi), "")

    def test_le_volume_s_entend(self):
        from delugeapp.core import render

        basse, batterie = self.par_part["Basse"], self.par_part["Batterie"]
        self.assertTrue(atelier.set_track_volume(self.projet, basse.uid, 50))
        fort = render.render_sound(basse.preset.sound, 36, 0.4, 22050)
        atelier.set_track_volume(self.projet, basse.uid, 25)
        doux = render.render_sound(basse.preset.sound, 36, 0.4, 22050)
        rapport = float(np.abs(fort).max()) / float(np.abs(doux).max())
        self.assertAlmostEqual(rapport, 4.0, delta=0.3)   # 12 dB
        self.assertEqual(atelier.describe_volume(basse), "-12,0 dB")
        avant = render.kit_gain(batterie.kit)
        atelier.set_track_volume(self.projet, batterie.uid, 25)
        self.assertAlmostEqual(avant / render.kit_gain(batterie.kit),
                               (1.0 + 0.4) ** 2, delta=0.05)

    def test_le_volume_suit_la_piste_qui_change_de_son(self):
        from delugeapp.core import soundedit

        basse, batterie = self.par_part["Basse"], self.par_part["Batterie"]
        atelier.set_track_volume(self.projet, basse.uid, 22)
        atelier.regenerate_sound(self.projet, basse.uid, seed=99)
        self.assertEqual(atelier.track_volume(basse), 22)
        variantes = atelier.sound_variations(self.projet, basse.uid, 4,
                                             seed=1)
        self.assertEqual({soundedit.value(v.preset.sound, "volume")
                          for v in variantes}, {22})
        atelier.adopt_sound(self.projet, basse.uid, variantes[0])
        self.assertEqual(atelier.track_volume(basse), 22)
        preset = synthgen.generate(synthgen.GenOptions(genre="techno",
                                                       role="bass", seed=3))
        atelier.use_preset(self.projet, preset, "Basse", uid=basse.uid)
        self.assertEqual(atelier.track_volume(basse), 22)
        atelier.set_track_volume(self.projet, batterie.uid, 41)
        atelier.use_kit(self.projet, atelier._build_kit(
            self.sd, self.lib, self.projet.style, 5))
        self.assertEqual(atelier.track_volume(batterie), 41)

    def test_sans_reglage_le_son_garde_le_sien(self):
        basse = self.par_part["Basse"]
        self.assertIsNone(basse.level)
        vus = set()
        for graine in range(6):
            atelier.regenerate_sound(self.projet, basse.uid, seed=graine)
            vus.add(atelier.track_volume(basse))
        self.assertTrue(all(0 < v <= 50 for v in vus), vus)

    def test_le_volume_regle_dans_l_editeur_devient_celui_de_la_piste(self):
        from delugeapp.core import soundedit

        basse = self.par_part["Basse"]
        atelier.set_track_volume(self.projet, basse.uid, 30)
        son = soundedit.copy_sound(basse.preset.sound)
        soundedit.set_value(son, "volume", 44)
        atelier.edit_sound(self.projet, basse.uid, son)
        self.assertEqual((basse.level, atelier.track_volume(basse)),
                         (44, 44))

    def test_une_piste_du_morceau_d_origine_garde_son_volume(self):
        basse = self.par_part["Basse"]
        basse.existing = {"kind": "sound"}
        avant = atelier.track_volume(basse)
        self.assertFalse(atelier.set_track_volume(self.projet, basse.uid, 5))
        self.assertEqual(atelier.track_volume(basse), avant)

    def test_le_volume_s_ecrit_avec_le_morceau(self):
        from delugeapp.core.fixedpoint import parse_fixed, to_display

        basse, batterie = self.par_part["Basse"], self.par_part["Batterie"]
        atelier.set_track_volume(self.projet, basse.uid, 21)
        atelier.set_track_volume(self.projet, batterie.uid, 44)
        spec = atelier.to_song_spec(self.projet, "VOLUME", sd=self.sd,
                                    lib=self.lib)
        res = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(res.applied, res.error)
        racine = dxml.load(self.sd.abs(res.rel)).root

        # Dans un morceau, les réglages d'un instrument vivent dans chacun
        # de ses clips : ``kitParams`` pour un kit, ``soundParams`` pour un
        # synthé.
        def crans(nom, balise):
            return {to_display(parse_fixed(clip.find(balise).get("volume")))
                    for clip in racine.iter("instrumentClip")
                    if clip.get("instrumentPresetName") == nom}

        self.assertEqual(crans(batterie.kit.name, "kitParams"), {44})
        self.assertEqual(crans(basse.preset.name, "soundParams"), {21})
        accords = self.par_part["Accords"]
        self.assertEqual(crans(accords.preset.name, "soundParams"),
                         {atelier.track_volume(accords)})


class TestLeLecteurEchangeEnPlace(unittest.TestCase):
    """``Player.replace_array`` : une boucle qui tourne reçoit un nouveau
    rendu sans perdre sa place. L'état d'une lecture est posé à la main :
    aucun flux audio réel n'est ouvert."""

    def setUp(self):
        from delugeapp.core import audio_out

        self.lecteur = audio_out.Player()
        self._backend = self.lecteur._backend
        self.addCleanup(self._rendre)

    def _rendre(self):
        with self.lecteur._state_lock:
            self.lecteur._playing = False
            self.lecteur._loop = False
            self.lecteur._data = None
        self.lecteur._backend = self._backend

    def _boucle(self, trames, position=0):
        self.lecteur._backend = "sounddevice"
        with self.lecteur._state_lock:
            self.lecteur._data = trames
            self.lecteur._sr = 44100
            self.lecteur._pos = position
            self.lecteur._loop = True
            self.lecteur._playing = True
            self.lecteur._volume = 1.0

    def test_rien_ne_joue_rien_ne_s_echange(self):
        neuf = np.zeros((100, 2), dtype=np.float32)
        self.assertFalse(self.lecteur.replace_array(neuf, 44100))

    def test_la_boucle_reprend_au_meme_echantillon(self):
        ancien = np.full((100, 2), 0.25, dtype=np.float32)
        neuf = np.full((100, 2), 0.5, dtype=np.float32)
        self._boucle(ancien, position=40)
        self.assertTrue(self.lecteur.replace_array(neuf, 44100))
        sortie = np.zeros((30, 2), dtype=np.float32)
        self.lecteur._callback(sortie, 30, None, None)
        self.assertTrue(np.allclose(sortie, 0.5), "l'ancien son joue encore")
        self.assertEqual(self.lecteur._pos, 70)
        self.assertTrue(self.lecteur._playing)
        # Et la boucle tourne : la fin enchaîne sur le début du neuf.
        sortie = np.zeros((60, 2), dtype=np.float32)
        self.lecteur._callback(sortie, 60, None, None)
        self.assertEqual(self.lecteur._pos, 30)
        self.assertTrue(np.allclose(sortie, 0.5))

    def test_un_son_mono_prend_les_canaux_de_la_boucle(self):
        self._boucle(np.zeros((100, 2), dtype=np.float32))
        self.assertTrue(self.lecteur.replace_array(
            np.full(100, 0.1, dtype=np.float32), 44100))
        self.assertEqual(self.lecteur._data.shape, (100, 2))

    def test_une_autre_duree_n_est_pas_echangee(self):
        ancien = np.full((100, 2), 0.25, dtype=np.float32)
        self._boucle(ancien)
        for neuf, frequence in ((np.zeros((90, 2), np.float32), 44100),
                                (np.zeros((100, 2), np.float32), 48000)):
            self.assertFalse(self.lecteur.replace_array(neuf, frequence))
        self.assertIs(self.lecteur._data, ancien)

    def test_une_lecture_unique_n_est_pas_echangee(self):
        ancien = np.full((100, 2), 0.25, dtype=np.float32)
        self._boucle(ancien)
        self.lecteur._loop = False
        self.assertFalse(self.lecteur.replace_array(
            np.zeros((100, 2), np.float32), 44100))
        self.assertIs(self.lecteur._data, ancien)

    def test_sans_sortie_seule_la_duree_compte(self):
        self.lecteur._backend = "none"
        with self.lecteur._state_lock:
            self.lecteur._loop = True
            self.lecteur._playing = True
            self.lecteur._duration = 100 / 44100.0
        self.assertTrue(self.lecteur.replace_array(
            np.zeros((100, 2), np.float32), 44100))
        self.assertFalse(self.lecteur.replace_array(
            np.zeros((300, 2), np.float32), 44100))


class TestLeLecteurEnFlux(unittest.TestCase):
    """``Player.play_stream`` : le début d'un morceau joue pendant que la
    suite se calcule ; arrivée au bout, la lecture attend en silence."""

    setUp = TestLeLecteurEchangeEnPlace.setUp
    _boucle = TestLeLecteurEchangeEnPlace._boucle

    def _flux(self, trames, position=0):
        self._boucle(trames, position)
        with self.lecteur._state_lock:
            self.lecteur._loop = False
            self.lecteur._streaming = True

    def _rendre(self):
        with self.lecteur._state_lock:
            self.lecteur._streaming = False
        TestLeLecteurEchangeEnPlace._rendre(self)

    def test_le_flux_attend_la_suite_en_silence(self):
        from delugeapp.core import audio_out

        self._flux(np.full((50, 2), 0.25, dtype=np.float32), position=40)
        sortie = np.ones((30, 2), dtype=np.float32)
        self.lecteur._callback(sortie, 30, None, None)
        self.assertTrue(np.allclose(sortie[:10], 0.25))
        self.assertTrue(np.allclose(sortie[10:], 0.0))
        self.assertTrue(self.lecteur._playing, "le flux s'est arrêté")
        self.assertTrue(self.lecteur.extend_stream(
            np.full((40, 2), 0.5, dtype=np.float32)))
        self.assertEqual(self.lecteur._data.shape, (90, 2))
        sortie = np.zeros((30, 2), dtype=np.float32)
        self.lecteur._callback(sortie, 30, None, None)
        self.assertTrue(np.allclose(sortie, 0.5), "la suite n'a pas joué")
        self.lecteur.end_stream()
        if audio_out._sd is None:
            return
        with self.assertRaises(audio_out._sd.CallbackStop):
            self.lecteur._callback(np.zeros((30, 2), np.float32), 30,
                                   None, None)
        self.assertFalse(self.lecteur._playing)

    def test_sans_flux_rien_ne_s_allonge(self):
        ancien = np.zeros((100, 2), dtype=np.float32)
        self.assertFalse(self.lecteur.extend_stream(ancien))
        self._boucle(ancien)
        self.assertFalse(self.lecteur.extend_stream(ancien))
        self.assertIs(self.lecteur._data, ancien)

    def test_une_lecture_ordinaire_coupe_le_flux(self):
        self.lecteur._backend = "none"
        self.assertTrue(self.lecteur.play_stream(
            np.zeros((441, 2), np.float32), 44100))
        self.lecteur.play_array(np.zeros((441, 2), np.float32), 44100)
        self.assertFalse(self.lecteur.extend_stream(
            np.zeros((441, 2), np.float32)))

    def test_sans_sortie_le_flux_dure_jusqu_a_sa_fin(self):
        self.lecteur._backend = "none"
        self.assertTrue(self.lecteur.play_stream(
            np.zeros((441, 2), np.float32), 44100))
        with self.lecteur._state_lock:
            self.lecteur._start_time -= 1.0         # une seconde a passé
        self.assertTrue(self.lecteur.is_playing, "fini avant la suite")
        self.assertTrue(self.lecteur.extend_stream(
            np.zeros((22050, 2), np.float32)))
        self.assertAlmostEqual(self.lecteur._duration, 0.51, places=6)
        self.lecteur.end_stream()
        self.assertFalse(self.lecteur.is_playing)

    def test_winsound_ne_sait_pas(self):
        joues = []
        self.lecteur._play_winsound_array = lambda *a: joues.append(a)
        self.lecteur._backend = "winsound"
        self.assertFalse(self.lecteur.play_stream(
            np.zeros((441, 2), np.float32), 44100))
        self.assertEqual(joues, [], "un début joué pour rien")
        self.assertFalse(self.lecteur._playing)

    def test_portaudio_refuse_le_flux_s_arrete(self):
        """PortAudio refuse d'ouvrir : la lecture bascule sur winsound, qui
        ne s'allonge pas — le flux est abandonné, l'appelant attendra."""
        def bascule(arr, sr, loop):
            self.lecteur._backend = "winsound"
            with self.lecteur._state_lock:
                self.lecteur._playing = True

        self.lecteur._backend = "sounddevice"
        self.lecteur._play_sounddevice = bascule
        self.assertFalse(self.lecteur.play_stream(
            np.zeros((441, 2), np.float32), 44100))
        self.assertFalse(self.lecteur._playing)
        self.assertFalse(self.lecteur._streaming)


class TestLeLecteurDitCeQuiSort(unittest.TestCase):
    """``Player.output_levels`` : la crête de ce que le dernier rappel a
    écrit, côté par côté, hors volume d'écoute — de quoi suivre le niveau
    de sortie dans la barre du haut. Comme plus haut, l'état d'une lecture
    est posé à la main : aucun flux audio réel n'est ouvert."""

    setUp = TestLeLecteurEchangeEnPlace.setUp
    _boucle = TestLeLecteurEchangeEnPlace._boucle
    _rendre = TestLeLecteurEchangeEnPlace._rendre

    def _rappel(self, trames=64, canaux=2):
        """Un rappel de PortAudio, sur un bloc qui n'est pas du silence."""
        sortie = np.full((trames, canaux), 9.0, dtype=np.float32)
        self.lecteur._callback(sortie, trames, None, None)
        return sortie

    def test_au_repos_rien_ne_sort(self):
        self.assertEqual(self.lecteur.output_levels(), (0.0, 0.0))

    def test_les_niveaux_suivent_ce_qui_sort(self):
        trames = np.zeros((100, 2), dtype=np.float32)
        trames[:, 0] = 0.5
        trames[10, 0] = -0.75           # une crête négative compte aussi
        trames[:, 1] = 0.25
        self._boucle(trames)
        self._rappel()
        gauche, droite = self.lecteur.output_levels()
        self.assertAlmostEqual(gauche, 0.75, places=6)
        self.assertAlmostEqual(droite, 0.25, places=6)

    def test_le_volume_d_ecoute_ne_compte_pas(self):
        """C'est le niveau du son qu'on lit, pas celui du bouton de
        volume : à mi-volume, un son à 0,5 se lit toujours 0,5."""
        self._boucle(np.full((100, 2), 0.5, dtype=np.float32))
        self.lecteur._volume = 0.5
        sortie = self._rappel()
        self.assertTrue(np.allclose(sortie, 0.25))
        gauche, droite = self.lecteur.output_levels()
        self.assertAlmostEqual(gauche, 0.5, places=6)
        self.assertAlmostEqual(droite, 0.5, places=6)
        # Volume à zéro : rien ne sort, et rien ne se lit.
        self.lecteur._volume = 0.0
        self._rappel()
        self.assertEqual(self.lecteur.output_levels(), (0.0, 0.0))

    def test_une_sortie_mono_donne_deux_fois_la_meme_crete(self):
        self._boucle(np.full((100, 1), 0.4, dtype=np.float32))
        self._rappel(canaux=1)
        gauche, droite = self.lecteur.output_levels()
        self.assertAlmostEqual(gauche, 0.4, places=6)
        self.assertEqual(gauche, droite)

    def test_le_dernier_bloc_d_un_son_compte_aussi(self):
        """Le rappel qui arrête le flux a encore écrit du son."""
        from delugeapp.core import audio_out

        if audio_out._sd is None:
            return
        self._boucle(np.full((30, 2), 0.5, dtype=np.float32))
        with self.lecteur._state_lock:
            self.lecteur._loop = False
        with self.assertRaises(audio_out._sd.CallbackStop):
            self._rappel(64)
        self.assertFalse(self.lecteur._playing)
        self.assertAlmostEqual(self.lecteur.output_levels()[0], 0.5,
                               places=6)

    def test_une_source_se_mesure_comme_une_boucle(self):
        """Une lecture tirée d'une source (l'atelier qui joue) passe par
        une autre branche du rappel : elle se mesure aussi."""
        self.lecteur._backend = "sounddevice"
        with self.lecteur._state_lock:
            self.lecteur._source = object()
            self.lecteur._playing = True
            self.lecteur._volume = 0.5
            self.lecteur._queue.append(
                np.full((64, 2), -0.6, dtype=np.float32))
            self.lecteur._queued = 64
        self.addCleanup(self.lecteur._stop_source)
        sortie = self._rappel(64)
        self.assertTrue(np.allclose(sortie, -0.3))
        gauche, droite = self.lecteur.output_levels()
        self.assertAlmostEqual(gauche, 0.6, places=6)
        self.assertAlmostEqual(droite, 0.6, places=6)

    def test_sans_sortie_les_niveaux_sont_nuls(self):
        """Une lecture muette avance à l'horloge : aucun bloc ne sort."""
        self.lecteur._backend = "none"
        self.lecteur.play_array(np.full((4410, 2), 0.5, np.float32), 44100)
        self.assertTrue(self.lecteur.is_playing)
        self.assertEqual(self.lecteur.output_levels(), (0.0, 0.0))

    def test_un_bloc_qui_date_ne_dit_plus_rien(self):
        from unittest import mock

        from delugeapp.core import audio_out

        self._boucle(np.full((100, 2), 0.5, dtype=np.float32))
        self._rappel()
        self.assertGreater(self.lecteur.output_levels()[0], 0.0)
        plus_tard = time.monotonic() + self.lecteur.LEVELS_FRESH + 0.05
        with mock.patch.object(audio_out.time, "monotonic",
                               return_value=plus_tard):
            self.assertEqual(self.lecteur.output_levels(), (0.0, 0.0))

    def test_a_l_arret_les_niveaux_retombent(self):
        self._boucle(np.full((100, 2), 0.5, dtype=np.float32))
        self._rappel()
        self.assertGreater(self.lecteur.output_levels()[0], 0.0)
        self.lecteur._backend = "none"   # l'arrêt ne touche à aucun pilote
        self.lecteur.stop()
        self.assertEqual(self.lecteur.output_levels(), (0.0, 0.0))


class _SourceDEssai:
    """Une source : des blocs de valeur constante — 0,01 au premier appel,
    0,02 au deuxième… —, tant qu'il lui en reste ; ``None`` ensuite.
    ``barrage`` baissé, elle fait attendre qui la tire ; l'appel numéro
    ``retenu`` attend ``lacher`` (``attente`` secondes au plus) avant de
    rendre son bloc."""

    def __init__(self, blocs=None, dernier=None):
        self.demandes = []          # ce qu'on lui a demandé, dans l'ordre
        self.reste = blocs          # ``None`` : sans fin
        self.dernier = dernier      # la taille du dernier bloc, plus court
        self.barrage = threading.Event()
        self.barrage.set()
        self.retenu = 0
        self.attente = 5.0
        self.lacher = threading.Event()

    def read(self, n):
        self.barrage.wait(5.0)
        self.demandes.append(n)
        rang = len(self.demandes)
        if rang == self.retenu:
            self.lacher.wait(self.attente)
        if self.reste is not None:
            if self.reste <= 0:
                return None
            self.reste -= 1
            if self.reste == 0 and self.dernier:
                n = self.dernier
        return np.full((n, 2), 0.01 * rang, dtype=np.float32)


class _FauxFlux:
    """Un flux de PortAudio qui note ce qu'on lui fait."""

    def __init__(self, reglages, refus="", sans_abort=False):
        self.reglages = reglages
        self.refus = refus
        self.lance = self.arrete = self.ferme = False
        self.gestes = []            # « lancer », « abandonner »… dans l'ordre
        if sans_abort:
            self.abort = None

    def start(self):
        if self.refus == "lancer":
            raise RuntimeError("périphérique pris")
        self.lance = True
        self.gestes.append("lancer")

    def stop(self):
        self.arrete = True
        self.gestes.append("arrêter")

    def abort(self):
        self.gestes.append("abandonner")

    def close(self):
        self.ferme = True
        self.gestes.append("fermer")


class _FauxSD:
    """Ce que ``audio_out`` demande à ``sounddevice`` pour jouer une
    source : ouvrir un flux, et l'exception qui arrête un rappel."""

    class CallbackStop(Exception):
        pass

    def __init__(self):
        self.flux = []
        self.refus = ""             # "ouvrir" ou "lancer"
        self.sans_abort = False     # un flux qui ne sait que s'arrêter
        self.en_file = lambda: 0    # ce qui attend à l'ouverture du flux

    def OutputStream(self, **reglages):
        if self.refus == "ouvrir":
            raise RuntimeError("aucun périphérique")
        flux = _FauxFlux(dict(reglages, en_file=self.en_file()), self.refus,
                         self.sans_abort)
        self.flux.append(flux)
        return flux


class TestLesPistesDuMorceauEntier(CarteCase):
    """Les pistes brutes du morceau entier se calculent une fois, se rangent
    sur le disque — une piste de trois minutes pèse 61 Mo — et se relisent
    par tranches."""

    def setUp(self):
        super().setUp()
        self.dossier = Path(tempfile.mkdtemp(prefix="pistes-",
                                             dir=BAC_A_SABLE))
        self.reserve = atelier.SongTracks(self.dossier)

    def tearDown(self):
        import gc
        import shutil

        self.reserve.close()
        gc.collect()
        shutil.rmtree(self.dossier, ignore_errors=True)
        super().tearDown()

    def _projet(self):
        """Deux sections de deux mesures : la première du morceau, et la
        plus pleine — le rendu reste rapide."""
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib)
        pleine = atelier.fullest_section(projet)
        autre = 0 if pleine else 1
        projet.sections = [projet.sections[autre], projet.sections[pleine]]
        for section in projet.sections:
            section.bars = 2
        return projet

    def _fichiers(self) -> list:
        return sorted(self.dossier.iterdir())

    def test_le_morceau_entier_piste_par_piste_sur_le_disque(self):
        projet = self._projet()
        passage = atelier.song_passage(projet)
        self.assertEqual(passage.bars, 4)
        self.assertAlmostEqual(passage.bpm, projet.style.tempo())
        pistes = self.reserve.render(passage, sd=self.sd)
        attendues = atelier.raw_tracks(atelier.song_passage(projet),
                                       sd=self.sd)
        self.assertGreaterEqual(len(pistes), 3)
        self.assertEqual(sorted(pistes), sorted(attendues))
        for uid, audio in pistes.items():
            self.assertIsInstance(audio, np.memmap)
            self.assertFalse(audio.flags.writeable)
            self.assertEqual(audio.dtype, np.float32)
            self.assertTrue(np.array_equal(audio, attendues[uid]), uid)
        # Un fichier par piste, à sa taille : rien d'autre ne traîne.
        self.assertEqual(len(self._fichiers()), len(pistes))
        self.assertEqual(sum(f.stat().st_size for f in self._fichiers()),
                         sum(a.nbytes for a in pistes.values()))
        self.assertEqual(self.reserve.folder, self.dossier)
        # Le moteur les lit par tranches, comme des tableaux.
        from delugeapp.core import mixer

        mesure = mixer.measure_song(pistes, mixer.Mix(), passage.bpm,
                                    source=passage.source)
        self.assertTrue(np.isfinite(mesure.integrated))

    def test_une_piste_inchangee_n_est_pas_refaite(self):
        import dataclasses
        import gc
        from unittest import mock

        from delugeapp.core import render

        projet = self._projet()
        premieres = self.reserve.render(atelier.song_passage(projet),
                                        sd=self.sd)
        with mock.patch.object(render, "render_parts",
                               wraps=render.render_parts) as rendus:
            secondes = self.reserve.render(atelier.song_passage(projet),
                                           sd=self.sd)
            self.assertEqual(rendus.call_count, 0)
        for uid in premieres:
            self.assertIs(secondes[uid], premieres[uid])
        # Une note changée dans la basse : elle seule est refaite.
        basse = next(t for t in projet.tracks if t.part == "Basse")
        clip = basse.clip(projet.sections[1].cells[basse.uid])
        clip.events[0] = dataclasses.replace(clip.events[0],
                                             note=clip.events[0].note + 12)
        troisiemes = self.reserve.render(atelier.song_passage(projet),
                                         sd=self.sd)
        self.assertIsNot(troisiemes[basse.uid], premieres[basse.uid])
        self.assertFalse(np.array_equal(troisiemes[basse.uid],
                                        premieres[basse.uid]))
        for uid in premieres:
            if uid != basse.uid:
                self.assertIs(troisiemes[uid], premieres[uid])
        # L'ancienne piste, que plus rien ne lit, rend son fichier au rendu
        # suivant.
        del premieres, secondes
        gc.collect()
        self.reserve.render(atelier.song_passage(projet), sd=self.sd)
        self.assertEqual(len(self._fichiers()), len(troisiemes))

    def test_les_rendus_intermediaires_ne_restent_pas_en_memoire(self):
        """Le cache d'une section garde chaque partie rendue ; celui du
        morceau entier, non — elles pèseraient autant que les pistes."""
        projet = self._projet()
        self.reserve.render(atelier.song_passage(projet), sd=self.sd)
        cles = list(self.reserve._cache)
        self.assertTrue(cles)
        self.assertTrue(all(str(cle).startswith("piste#") for cle in cles),
                        cles)
        ordinaire: dict = {}
        atelier.raw_tracks(atelier.song_passage(projet), sd=self.sd,
                           cache=ordinaire)
        self.assertGreater(len(ordinaire), len(cles))

    def test_une_piste_retiree_rend_son_fichier(self):
        import gc

        projet = self._projet()
        pistes = self.reserve.render(atelier.song_passage(projet),
                                     sd=self.sd)
        partie = next(t for t in projet.tracks if t.part == "Basse")
        self.assertIn(partie.uid, pistes)
        atelier.remove_track(projet, partie.uid)
        del pistes
        gc.collect()
        suite = self.reserve.render(atelier.song_passage(projet), sd=self.sd)
        self.assertNotIn(partie.uid, suite)
        self.assertEqual(len(self._fichiers()), len(suite))

    def test_l_arret_garde_ce_qui_est_fait(self):
        projet = self._projet()
        etat = {"arret": False}

        def suivi(message) -> None:
            # L'arrêt est demandé quand la deuxième piste commence.
            if str(message).startswith("Piste 2 "):
                etat["arret"] = True

        self.assertIsNone(self.reserve.render(
            atelier.song_passage(projet), sd=self.sd,
            should_stop=lambda: etat["arret"], progress=suivi))
        # Rien n'est rendu — mais la première piste est faite, et rangée.
        (premiere,) = self._fichiers()
        pistes = self.reserve.render(atelier.song_passage(projet),
                                     sd=self.sd)
        self.assertGreaterEqual(len(pistes), 3)
        # Elle n'a pas été refaite : son fichier est resté le sien.
        self.assertIn(premiere, self._fichiers())
        self.assertEqual(len(self._fichiers()), len(pistes))

    def test_fermer_retire_les_fichiers(self):
        import gc

        projet = self._projet()
        pistes = self.reserve.render(atelier.song_passage(projet),
                                     sd=self.sd)
        self.assertTrue(self._fichiers())
        del pistes
        gc.collect()
        self.reserve.close()
        self.assertEqual(self._fichiers(), [])
        # Le dossier qu'on lui a donné n'est pas le sien : il reste.
        self.assertTrue(self.dossier.is_dir())
        # Fermée, elle peut resservir.
        encore = self.reserve.render(atelier.song_passage(projet),
                                     sd=self.sd)
        self.assertEqual(len(self._fichiers()), len(encore))

    def test_un_fichier_encore_lu_attend_son_tour(self):
        """Sous Windows, un fichier qu'un tableau lit encore ne se retire
        pas : il attend que le tableau soit lâché."""
        import gc

        projet = self._projet()
        pistes = self.reserve.render(atelier.song_passage(projet),
                                     sd=self.sd)
        self.reserve.close()            # ``pistes`` les lit encore
        del pistes
        gc.collect()
        self.reserve.close()
        self.assertEqual(self._fichiers(), [])

    def test_sans_dossier_donne_elle_prend_le_sien(self):
        import gc
        import os
        import shutil

        projet = self._projet()
        reserve = atelier.SongTracks()
        self.assertIsNone(reserve.folder)
        # Les restes d'un arrêt brutal, vieux de deux jours, dans le dossier
        # temporaire : le premier rendu les retire.
        restes = Path(tempfile.gettempdir()) / "noctiluca-pistes-essai-restes"
        restes.mkdir(exist_ok=True)
        self.addCleanup(shutil.rmtree, restes, ignore_errors=True)
        avant_hier = time.time() - 2 * 86400
        os.utime(restes, (avant_hier, avant_hier))
        try:
            pistes = reserve.render(atelier.song_passage(projet), sd=self.sd)
            self.assertFalse(restes.exists())
            dossier = reserve.folder
            self.assertTrue(dossier.name.startswith("noctiluca-pistes-"))
            self.assertEqual(dossier.parent.resolve(),
                             Path(tempfile.gettempdir()).resolve())
            self.assertEqual(len(list(dossier.iterdir())), len(pistes))
            del pistes
            gc.collect()
        finally:
            reserve.close()
        self.assertFalse(dossier.exists())
        self.assertIsNone(reserve.folder)

    def test_un_dossier_disparu_se_refait(self):
        """Le dossier temporaire se nettoie parfois tout seul — ou une
        autre fenêtre a pris ces fichiers pour des restes : les pistes se
        rangent quand même."""
        import gc
        import shutil

        projet = self._projet()
        ailleurs = self.dossier / "pas" / "encore"
        reserve = atelier.SongTracks(ailleurs)
        self.addCleanup(reserve.close)
        pistes = reserve.render(atelier.song_passage(projet), sd=self.sd)
        self.assertEqual(len(list(ailleurs.iterdir())), len(pistes))
        del pistes
        gc.collect()
        reserve.close()
        shutil.rmtree(ailleurs)
        encore = reserve.render(atelier.song_passage(projet), sd=self.sd)
        self.assertGreaterEqual(len(encore), 3)
        self.assertEqual(len(list(ailleurs.iterdir())), len(encore))
        del encore
        gc.collect()

    def test_les_restes_d_un_arret_brutal_s_en_vont(self):
        """L'application tuée laisse ses fichiers : le lancement suivant
        retire ceux d'hier, pas ceux d'une autre fenêtre ouverte à
        l'instant."""
        import os
        import time

        racine = Path(tempfile.mkdtemp(prefix="restes-", dir=BAC_A_SABLE))
        ancien = racine / "noctiluca-pistes-ancien"
        recent = racine / "noctiluca-pistes-recent"
        autre = racine / "autre-chose"
        for dossier in (ancien, recent, autre):
            dossier.mkdir()
            (dossier / "piste-1-1.f32").write_bytes(bytes(16))
        hier = time.time() - 2 * 86400
        os.utime(ancien, (hier, hier))
        os.utime(autre, (hier, hier))
        atelier.SongTracks.purge(racine)
        self.assertEqual(sorted(d.name for d in racine.iterdir()),
                         ["autre-chose", "noctiluca-pistes-recent"])

    def test_deux_rendus_ne_se_croisent_pas(self):
        """L'écoute du morceau entier et sa mesure demandent ses pistes
        chacune dans son fil : le second attend que le premier ait fini."""
        from unittest import mock

        projet = self._projet()
        entre, sortir = threading.Event(), threading.Event()
        dedans, vus = [0], []
        vrai = atelier.raw_tracks

        def lent(*args, **kwargs):
            dedans[0] += 1
            vus.append(dedans[0])
            entre.set()
            sortir.wait(10.0)
            try:
                return vrai(*args, **kwargs)
            finally:
                dedans[0] -= 1

        with mock.patch.object(atelier, "raw_tracks", lent):
            fils = [threading.Thread(
                target=self.reserve.render,
                args=(atelier.song_passage(projet),), kwargs={"sd": self.sd})
                for _ in range(2)]
            fils[0].start()
            self.assertTrue(entre.wait(10.0))
            fils[1].start()
            time.sleep(0.2)             # le second attend à la porte
            self.assertEqual(vus, [1])
            sortir.set()
            for fil in fils:
                fil.join(60.0)
                self.assertFalse(fil.is_alive())
        self.assertEqual(vus, [1, 1])

    def test_le_debut_de_chaque_section(self):
        projet = self._projet()
        mesure = 4 * 60.0 / projet.style.tempo() * 44100
        self.assertEqual(atelier.section_frames(projet, 0), 0)
        self.assertEqual(atelier.section_frames(projet, 1),
                         round(2 * mesure))
        # Au-delà de la dernière : la fin du morceau.
        self.assertEqual(atelier.section_frames(projet, 2),
                         round(4 * mesure))
        self.assertEqual(atelier.section_frames(projet, 9),
                         round(4 * mesure))
        self.assertEqual(atelier.section_frames(projet, -3), 0)


class TestJouerUneSource(unittest.TestCase):
    """``Player.play_source`` : le moteur de mixage fabrique le son à
    mesure ; un fil le tire en avance, le rappel de PortAudio copie. Aucun
    flux audio réel n'est ouvert : ``sounddevice`` est remplacé, et le
    rappel appelé à la main."""

    BLOC = 2048

    def setUp(self):
        from unittest import mock

        from delugeapp.core import audio_out

        self.audio_out = audio_out
        self.lecteur = audio_out.Player()
        self._backend = self.lecteur._backend
        self.lecteur._backend = "sounddevice"
        self.lecteur._output_channels = lambda wanted: 2
        self.lecteur.set_volume(1.0)
        self.sd = _FauxSD()
        self.sd.en_file = lambda: self.lecteur._queued
        remplace = mock.patch.object(audio_out, "_sd", self.sd)
        remplace.start()
        self.addCleanup(remplace.stop)
        self.addCleanup(self._rendre)

    def _rendre(self):
        # Sans sortie : l'arrêt ne touche à aucun pilote.
        self.lecteur._stream = None
        self.lecteur._backend = "none"
        self.lecteur.stop()
        self.lecteur._backend = self._backend

    @staticmethod
    def _attendre(condition, delai=3.0) -> bool:
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            if condition():
                return True
            time.sleep(0.002)
        return bool(condition())

    def _sortie(self, trames=None, canaux=2):
        """Un rappel de PortAudio : ce qu'il a écrit."""
        trames = self.BLOC if trames is None else trames
        sortie = np.full((trames, canaux), 9.0, dtype=np.float32)
        self.lecteur._callback(sortie, trames, None, None)
        return sortie

    def test_la_source_est_tiree_en_avance(self):
        source = _SourceDEssai()
        self.assertEqual((self.lecteur.SOURCE_BLOCK,
                          self.lecteur.SOURCE_AHEAD), (2048, 3))
        self.assertTrue(self.lecteur.play_source(source, 44100))
        # Trois blocs d'avance, prêts avant que le flux s'ouvre : le
        # premier rappel ne sort pas du silence.
        self.assertEqual(self.sd.flux[0].reglages["en_file"], 3 * self.BLOC)
        self.assertEqual(source.demandes[:3], [self.BLOC] * 3)
        self.assertTrue(self.lecteur.is_playing)
        self.assertTrue(np.allclose(self._sortie(), 0.01))
        # Le fil refait l'avance : un bloc de plus, pas davantage.
        self.assertTrue(self._attendre(lambda: len(source.demandes) == 4))
        time.sleep(0.05)
        self.assertEqual(source.demandes, [self.BLOC] * 4)
        self.assertEqual(self.lecteur.underruns, 0)
        self.assertTrue(np.allclose(self._sortie(), 0.02))

    def test_le_flux_s_ouvre_et_se_lance(self):
        source = _SourceDEssai()
        self.assertTrue(self.lecteur.play_source(source, 48000))
        self.assertEqual(len(self.sd.flux), 1)
        flux = self.sd.flux[0]
        self.assertEqual((flux.reglages["samplerate"],
                          flux.reglages["channels"], flux.reglages["dtype"]),
                         (48000, 2, "float32"))
        self.assertEqual(flux.reglages["callback"], self.lecteur._callback)
        self.assertEqual(flux.reglages["finished_callback"],
                         self.lecteur._on_finished)
        self.assertTrue(flux.lance)
        self.assertIs(self.lecteur._stream, flux)
        self.assertEqual((self.lecteur._stream_sr, self.lecteur._stream_ch),
                         (48000, 2))
        # L'arrêt le fait taire tout de suite — sans laisser finir ce qui
        # attend dans les tampons : 0,2 s que l'interface passait à
        # attendre — et le ferme.
        self.lecteur.stop()
        self.assertEqual(flux.gestes, ["lancer", "abandonner", "fermer"])
        self.assertIsNone(self.lecteur._stream)

    def test_un_flux_qui_ne_sait_pas_abandonner_s_arrete(self):
        self.sd.sans_abort = True
        self.assertTrue(self.lecteur.play_source(_SourceDEssai(), 44100))
        flux = self.sd.flux[0]
        self.lecteur.stop()
        self.assertEqual(flux.gestes, ["lancer", "arrêter", "fermer"])

    def test_la_source_suivante_reprend_le_flux_ouvert(self):
        """Ouvrir un flux prend 0,2 s : une écoute relancée garde celui qui
        est là, s'il convient."""
        self.assertTrue(self.lecteur.play_source(_SourceDEssai(), 44100))
        flux = self.sd.flux[0]
        self._sortie()
        suivante = _SourceDEssai()
        self.assertTrue(self.lecteur.play_source(suivante, 44100))
        self.assertEqual(len(self.sd.flux), 1, "un flux ouvert pour rien")
        self.assertEqual(flux.gestes, ["lancer", "abandonner", "lancer"])
        self.assertIs(self.lecteur._stream, flux)
        # L'avance de la nouvelle source est prête avant que le flux
        # reparte, et c'est elle qu'on entend.
        self.assertEqual(self.lecteur._queued, 3 * self.BLOC)
        self.assertTrue(np.allclose(self._sortie(), 0.01))
        # Une autre fréquence, une autre sortie : un autre flux, l'ancien
        # fermé.
        self.assertTrue(self.lecteur.play_source(_SourceDEssai(), 48000))
        self.assertEqual(len(self.sd.flux), 2)
        self.assertEqual(flux.gestes[-2:], ["abandonner", "fermer"])
        self.assertEqual(self.sd.flux[1].reglages["samplerate"], 48000)
        self.lecteur._device_index = 3
        self.assertTrue(self.lecteur.play_source(_SourceDEssai(), 48000))
        self.assertEqual(len(self.sd.flux), 3)
        self.assertEqual(self.sd.flux[2].reglages["device"], 3)
        self.lecteur._output_channels = lambda wanted: 1
        self.assertTrue(self.lecteur.play_source(_SourceDEssai(), 48000))
        self.assertEqual(len(self.sd.flux), 4)

    def test_ce_qui_jouait_avant_la_source_est_oublie(self):
        """Une boucle, un flux qui s'allonge : la source qui les remplace
        n'en garde rien."""
        boucle = np.full((100, 2), 0.25, dtype=np.float32)
        with self.lecteur._state_lock:
            self.lecteur._data = boucle
            self.lecteur._loop = True
            self.lecteur._streaming = True
            self.lecteur._playing = True
            self.lecteur._duration = 100 / 44100.0
            self.lecteur._pos = 40
        self.assertTrue(self.lecteur.play_source(_SourceDEssai(), 44100))
        self.assertFalse(self.lecteur.replace_array(boucle, 44100))
        self.assertFalse(self.lecteur.extend_stream(boucle))
        self.assertEqual((self.lecteur._loop, self.lecteur._streaming),
                         (False, False))
        # La source finie, rien de l'ancien tableau ne joue.
        self.lecteur.stop()
        self.assertIsNone(self.lecteur._data)

    def test_la_position_suit_ce_qui_est_sorti(self):
        source = _SourceDEssai()
        self.assertEqual(self.lecteur.source_position(), 0)
        self.assertTrue(self.lecteur.play_source(source, 48000))
        self.assertEqual(self.lecteur.source_position(), 0)
        self.assertTrue(np.allclose(self._sortie(1000), 0.01))
        # Les rappels n'ont pas la taille des blocs : la suite enchaîne.
        suite = self._sortie(self.BLOC)
        self.assertTrue(np.allclose(suite[:1048], 0.01))
        self.assertTrue(np.allclose(suite[1048:], 0.02))
        self.assertEqual(self.lecteur.source_position(), 3048)
        self.assertAlmostEqual(self.lecteur.position(), 3048 / 48000.0)
        # Le volume d'écoute s'applique à la sortie.
        self.lecteur.set_volume(0.5)
        self.assertTrue(np.allclose(self._sortie(1000), 0.01))
        self.lecteur.stop()
        self.assertEqual(self.lecteur.source_position(), 0)

    def test_une_source_en_retard_donne_du_silence_puis_reprend(self):
        source = _SourceDEssai()
        self.assertTrue(self.lecteur.play_source(source, 44100))
        source.barrage.clear()                  # elle ne rend plus rien
        for _ in range(3):
            self.assertGreater(float(np.min(self._sortie())), 0.0)
        self.assertEqual(self.lecteur.underruns, 0)
        self.assertTrue(np.allclose(self._sortie(), 0.0))
        self.assertEqual(self.lecteur.underruns, 1)
        self.assertTrue(self.lecteur.is_playing,
                        "un retard n'arrête pas la lecture")
        self.assertEqual(self.lecteur.source_position(), 3 * self.BLOC)
        source.barrage.set()
        self.assertTrue(self._attendre(
            lambda: self.lecteur._queued >= self.BLOC))
        self.assertGreater(float(np.min(self._sortie())), 0.0)
        self.assertEqual(self.lecteur.source_position(), 4 * self.BLOC)
        self.assertEqual(self.lecteur.underruns, 1)
        # Une nouvelle source repart d'un compte neuf.
        self.assertTrue(self.lecteur.play_source(_SourceDEssai(), 44100))
        self.assertEqual(self.lecteur.underruns, 0)

    def test_une_source_finie_arrete_la_lecture(self):
        source = _SourceDEssai(blocs=2, dernier=1000)
        with self.assertNoLogs("delugeapp.core.audio_out", level="ERROR"):
            self.assertTrue(self.lecteur.play_source(source, 44100))
            # Elle a tout rendu : son fil n'a plus rien à tirer.
            self.assertTrue(self._attendre(
                lambda: not self.lecteur._feeder.is_alive()))
        self.assertEqual(len(source.demandes), 3)       # le dernier : rien
        self.assertEqual(self.lecteur._queued, self.BLOC + 1000)
        self.assertTrue(np.allclose(self._sortie(), 0.01))
        self.assertTrue(self.lecteur.is_playing)
        fin = np.full((self.BLOC, 2), 9.0, dtype=np.float32)
        with self.assertRaises(self.sd.CallbackStop):
            self.lecteur._callback(fin, self.BLOC, None, None)
        self.assertTrue(np.allclose(fin[:1000], 0.02))
        self.assertTrue(np.allclose(fin[1000:], 0.0))
        self.assertFalse(self.lecteur.is_playing)
        # La fin n'est pas un retard.
        self.assertEqual(self.lecteur.underruns, 0)
        self.assertEqual(self.lecteur.source_position(), self.BLOC + 1000)
        # Un rappel de plus, s'il venait : du silence, et l'arrêt.
        with self.assertRaises(self.sd.CallbackStop):
            self.lecteur._callback(fin, self.BLOC, None, None)
        self.assertTrue(np.allclose(fin, 0.0))

    def test_une_source_finie_n_empeche_pas_la_suivante(self):
        self.assertTrue(self.lecteur.play_source(_SourceDEssai(blocs=1),
                                                 44100))
        self.assertTrue(self.lecteur._source_done)
        neuve = _SourceDEssai()
        self.assertTrue(self.lecteur.play_source(neuve, 44100))
        self.assertEqual(neuve.demandes, [self.BLOC] * 3)
        self.assertTrue(np.allclose(self._sortie(), 0.01))

    def test_un_bloc_vide_vaut_la_fin(self):
        class Vide:
            appels = 0

            def read(self, n):
                self.appels += 1
                if self.appels > 3:
                    return None
                return np.zeros((0, 2), dtype=np.float32)

        source = Vide()
        self.assertTrue(self.lecteur.play_source(source, 44100))
        self.assertEqual(source.appels, 1, "un bloc vide n'est pas la suite")
        self.assertTrue(self.lecteur._source_done)
        self.assertEqual(len(self.lecteur._queue), 0)

    def test_arreter_arrete_le_fil(self):
        source = _SourceDEssai()
        source.retenu, source.attente = 4, 0.15     # un calcul qui traîne
        self.assertTrue(self.lecteur.play_source(source, 44100))
        fil = self.lecteur._feeder
        self._sortie()
        self.assertTrue(self._attendre(lambda: len(source.demandes) == 4))
        self.assertTrue(fil.is_alive())
        # L'arrêt attend le fil : après lui, plus personne ne tire.
        self.lecteur.stop()
        self.assertFalse(fil.is_alive())
        self.assertFalse(self.lecteur.is_playing)
        time.sleep(0.05)
        self.assertEqual(len(source.demandes), 4,
                         "la source est encore tirée après l'arrêt")
        self.assertIsNone(self.lecteur._source)
        self.assertEqual(self.lecteur._queued, 0)
        self.assertEqual(len(self.lecteur._queue), 0)

    def test_un_fil_reste_pris_ne_nourrit_pas_la_lecture_suivante(self):
        """Un calcul qui dure plus que la patience de l'arrêt : son bloc
        arrive après qu'une autre lecture a commencé, et ne s'y mêle pas."""
        self.lecteur.SOURCE_JOIN = 0.05
        source = _SourceDEssai()
        source.retenu = 4
        self.assertTrue(self.lecteur.play_source(source, 44100))
        ancien = self.lecteur._feeder
        self._sortie()
        self.assertTrue(self._attendre(lambda: len(source.demandes) == 4))
        # La même source, rejouée : c'est ce que fait la page avec son
        # moteur.
        self.assertTrue(self.lecteur.play_source(source, 44100))
        self.assertTrue(ancien.is_alive())
        self.assertEqual(source.demandes, [self.BLOC] * 7)
        source.lacher.set()
        self.assertTrue(self._attendre(lambda: not ancien.is_alive()))
        self.assertEqual(self.lecteur._queued, 3 * self.BLOC)
        for attendu in (0.05, 0.06, 0.07):
            self.assertTrue(np.allclose(self._sortie(), attendu), attendu)

    def test_une_lecture_ordinaire_arrete_la_source(self):
        joues = []
        self.lecteur._play_sounddevice = lambda *a: joues.append(a)
        source = _SourceDEssai()
        self.assertTrue(self.lecteur.play_source(source, 44100))
        fil = self.lecteur._feeder
        self.lecteur.play_array(np.zeros((441, 2), np.float32), 44100)
        self.assertEqual(len(joues), 1)
        self.assertFalse(fil.is_alive())
        self.assertIsNone(self.lecteur._source)
        # Et une source en remplace une autre, même arrêtée au milieu d'un
        # bloc : la nouvelle part de son début.
        self.assertTrue(self.lecteur.play_source(source, 44100))
        premier = self.lecteur._feeder
        self._sortie(1000)
        autre = _SourceDEssai()
        self.assertTrue(self.lecteur.play_source(autre, 44100))
        self.assertFalse(premier.is_alive())
        self.assertIs(self.lecteur._source, autre)
        self.assertTrue(np.allclose(self._sortie(), 0.01))

    def test_un_fichier_arrete_la_source(self):
        self.lecteur._backend = "none"
        source = _SourceDEssai()
        self.assertTrue(self.lecteur.play_source(source, 44100))
        fil = self.lecteur._feeder
        self.lecteur.play_file(Path(tempfile.gettempdir()) / "absent.wav")
        self.assertFalse(fil.is_alive())
        self.assertIsNone(self.lecteur._source)

    def test_sans_sortie_la_source_est_tiree_au_rythme_de_l_horloge(self):
        self.lecteur._backend = "none"
        source = _SourceDEssai(blocs=30)            # 30 blocs : 1,4 s
        avant = self.lecteur.silent_plays
        self.assertTrue(self.lecteur.play_source(source, 44100))
        self.assertEqual(self.lecteur.silent_plays, avant + 1)
        self.assertEqual(self.sd.flux, [], "aucun flux à ouvrir")
        self.assertTrue(self.lecteur.is_playing)
        self.assertLess(self.lecteur.source_position(), 44100)
        with self.lecteur._state_lock:
            self.lecteur._start_time -= 1.0         # une seconde a passé
        self.assertTrue(self._attendre(
            lambda: self.lecteur.source_position() >= 44100))
        self.assertTrue(self.lecteur.is_playing)
        self.assertLess(len(source.demandes), 30)
        self.assertTrue(all(n <= self.BLOC for n in source.demandes))
        self.assertAlmostEqual(self.lecteur.position(),
                               self.lecteur.source_position() / 44100.0,
                               delta=0.05)
        with self.lecteur._state_lock:
            self.lecteur._start_time -= 1.0         # et une autre : la fin
        self.assertTrue(self._attendre(lambda: not self.lecteur.is_playing))
        self.assertEqual(len(source.demandes), 31)
        self.assertTrue(self._attendre(
            lambda: not self.lecteur._feeder.is_alive()))

    def test_winsound_ne_sait_pas(self):
        self.lecteur._backend = "winsound"
        source = _SourceDEssai()
        self.assertFalse(self.lecteur.play_source(source, 44100))
        self.assertEqual(source.demandes, [])
        self.assertFalse(self.lecteur._playing)
        self.assertIsNone(self.lecteur._feeder)

    def test_portaudio_refuse_rien_ne_joue(self):
        for refus in ("ouvrir", "lancer"):
            self.sd.refus = refus
            source = _SourceDEssai()
            with self.assertLogs("delugeapp.core.audio_out",
                                 level="WARNING"):
                self.assertFalse(self.lecteur.play_source(source, 44100),
                                 refus)
            self.assertFalse(self.lecteur.is_playing, refus)
            self.assertIsNone(self.lecteur._source, refus)
            self.assertIsNone(self.lecteur._feeder, refus)
            self.assertIsNone(self.lecteur._stream, refus)
            lus = len(source.demandes)
            time.sleep(0.03)
            self.assertEqual(len(source.demandes), lus, refus)
        # Un flux ouvert mais pas lancé est refermé.
        self.assertTrue(self.sd.flux[-1].ferme)

    def test_ce_qui_n_est_pas_une_source_ne_joue_pas(self):
        with self.assertNoLogs("delugeapp.core.audio_out", level="ERROR"):
            self.assertFalse(self.lecteur.play_source(object(), 44100))
            self.assertFalse(self.lecteur.play_source(None, 44100))
        self.assertFalse(self.lecteur.is_playing)

    def test_une_source_qui_leve_se_tait(self):
        class Fautive:
            def __init__(self):
                self.appels = 0

            def read(self, n):
                self.appels += 1
                if self.appels > 1:
                    raise RuntimeError("panne")
                return np.full((n, 2), 0.25, dtype=np.float32)

        source = Fautive()
        with self.assertLogs("delugeapp.core.audio_out", level="ERROR"):
            self.assertTrue(self.lecteur.play_source(source, 44100))
        self.assertEqual(source.appels, 2)
        self.assertTrue(np.allclose(self._sortie(), 0.25))
        self.assertTrue(self.lecteur._source_done)

    def test_une_sortie_mono_recoit_un_canal(self):
        self.lecteur._output_channels = lambda wanted: 1
        source = _SourceDEssai()
        self.assertTrue(self.lecteur.play_source(source, 44100))
        self.assertEqual(self.sd.flux[0].reglages["channels"], 1)
        sortie = self._sortie(canaux=1)
        self.assertEqual(sortie.shape, (self.BLOC, 1))
        self.assertTrue(np.allclose(sortie, 0.01))

    def test_une_frequence_absurde_prend_celle_d_usage(self):
        self.assertTrue(self.lecteur.play_source(_SourceDEssai(), 0))
        self.assertEqual(self.sd.flux[0].reglages["samplerate"], 44100)
        self.assertEqual(self.lecteur._sr, 44100)


class TestLesBrouillonsDeLAtelier(unittest.TestCase):
    """Les morceaux rangés sur l'ordinateur : chacun se rouvre tel quel."""

    def setUp(self):
        from delugeapp.core import atelierstore

        self.store = atelierstore
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name) / "atelier" / "brouillons"

    def tearDown(self):
        self._tmp.cleanup()

    def _projet(self, genre="house", graine=5):
        return atelier.new_project(atelier.Style(genre=genre, seed=graine))

    def test_ranger_puis_rouvrir(self):
        projet = self._projet()
        basse = next(t for t in projet.tracks if t.part == "Basse")
        atelier.set_track_volume(projet, basse.uid, 19)
        projet.edits = 3
        fiche = self.store.shelve(self.base, projet,
                                  {"name": "MON MORCEAU", "genre": "house"})
        self.assertEqual((fiche.ident, fiche.name, fiche.worked),
                         (projet.ident, "MON MORCEAU", True))
        liste = self.store.entries(self.base)
        self.assertEqual([(e.ident, e.name) for e in liste],
                         [(projet.ident, "MON MORCEAU")])
        self.assertEqual(liste[0].meta["genre"], "house")
        repris, meta = self.store.load(self.base, projet.ident)
        self.assertEqual(meta["name"], "MON MORCEAU")
        self.assertEqual(repris.ident, projet.ident)
        self.assertEqual(repris.edits, 3)
        reprise = next(t for t in repris.tracks if t.part == "Basse")
        self.assertEqual(atelier.track_volume(reprise), 19)
        self.assertEqual([c.key for c in reprise.clips],
                         [c.key for c in basse.clips])

    def test_le_meme_morceau_ne_fait_qu_un_brouillon(self):
        projet = self._projet()
        self.store.shelve(self.base, projet, {"name": "UN"})
        self.store.shelve(self.base, projet, {"name": "UN, RETOUCHÉ"})
        autre = self._projet(graine=6)
        self.store.shelve(self.base, autre, {"name": "DEUX"})
        self.assertEqual(sorted(e.name for e in self.store.entries(self.base)),
                         ["DEUX", "UN, RETOUCHÉ"])

    def test_le_plus_recent_d_abord(self):
        from unittest import mock

        for rang, nom in enumerate(("A", "B", "C")):
            with mock.patch.object(self.store.time, "time",
                                   return_value=1000.0 + rang):
                self.store.shelve(self.base, self._projet(graine=rang),
                                  {"name": nom})
        self.assertEqual([e.name for e in self.store.entries(self.base)],
                         ["C", "B", "A"])

    def test_supprimer(self):
        projet = self._projet()
        self.store.shelve(self.base, projet, {"name": "UN"})
        self.assertTrue(self.store.remove(self.base, projet.ident))
        self.assertEqual(self.store.entries(self.base), [])
        self.assertEqual(list(self.base.iterdir()), [])
        self.assertFalse(self.store.remove(self.base, projet.ident))
        with self.assertRaises(OSError):
            self.store.load(self.base, projet.ident)

    def test_les_morceaux_travailles_restent_les_derniers(self):
        from unittest import mock

        gardes = []
        for rang in range(6):
            projet = self._projet(graine=rang)
            # Les deux plus anciens ont été retouchés, ou écrits.
            if rang == 0:
                projet.edits = 2
            if rang == 1:
                projet.written["SONGS/X.XML"] = "0" * 64
            with mock.patch.object(self.store.time, "time",
                                   return_value=1000.0 + rang):
                self.store.shelve(self.base, projet, {"name": "M%d" % rang},
                                  keep=4)
            gardes.append(projet.ident)
        noms = sorted(e.name for e in self.store.entries(self.base))
        self.assertEqual(noms, ["M0", "M1", "M4", "M5"])

    def test_une_fiche_abimee_est_passee(self):
        projet = self._projet()
        self.store.shelve(self.base, projet, {"name": "BON"})
        (self.base / ("%s.json" % ("ab" * 16))).write_text("{", "utf-8")
        (self.base / ("%s.pickle" % ("ab" * 16))).write_bytes(b"x")
        (self.base / "orpheline.json").write_text("{}", "utf-8")
        (self.base / ("%s.json" % ("cd" * 16))).write_text("{}", "utf-8")
        self.assertEqual([e.name for e in self.store.entries(self.base)],
                         ["BON"])
        with self.assertRaises(ValueError):
            self.store.load(self.base, "ab" * 16)

    def test_un_identifiant_etranger_est_refuse(self):
        for ident in ("", "../ailleurs", "ZZZZ", "a/b"):
            with self.subTest(ident=ident):
                with self.assertRaises(ValueError):
                    self.store.load(self.base, ident)
                with self.assertRaises(ValueError):
                    self.store.remove(self.base, ident)

    def test_un_brouillon_d_avant_les_brouillons_recoit_son_identifiant(self):
        projet = self._projet()
        del projet.__dict__["ident"]
        del projet.__dict__["edits"]
        del projet.tracks[0].__dict__["level"]
        repris, _meta = atelier.load_draft(atelier.dump_draft(projet))
        self.assertRegex(repris.ident, r"^[0-9a-f]{32}$")
        self.assertEqual((repris.edits, repris.tracks[0].level), (0, None))


# --------------------------------------------------------------------------- #
# Le mixage reporté sur le Deluge (chantier 2, tâche 13)
# --------------------------------------------------------------------------- #

class TestReporterLeMixage(CarteCase):
    """Le mixage de la console, reporté sur le Deluge à l'écriture : le
    niveau de chaque tranche et la marge de la sortie deviennent le volume
    de la piste, au cran de la machine ; sa place, son panoramique. Tout se
    pose sur une copie du son : le projet ne bouge pas."""

    def _projet(self, **natures):
        from delugeapp.core import mixer, soundedit

        projet = atelier.new_project(
            atelier.Style(genre="house", seed=2), natures or None,
            sd=self.sd, lib=self.lib)
        projet.sections = projet.sections[:2]
        for section in projet.sections:
            section.bars = 2
        # Une console au neutre, sans la marge de départ, et des sons au
        # centre, au cran 35 : chaque essai pose ce qu'il veut voir reporté.
        projet.mix = mixer.Mix()
        for piste in projet.tracks:
            if piste.kind == "synth" and piste.preset is not None:
                soundedit.set_value(piste.preset.sound, "pan", 0)
            atelier.set_track_volume(projet, piste.uid, 35)
        return projet

    def _piste(self, projet, partie):
        return next(t for t in projet.tracks if t.part == partie)

    def _ecrit(self, projet, **options):
        """Le morceau du projet : ``{uid: (volume, place)}`` de chaque piste
        écrite, au cran de la machine — le volume exact, la place entière."""
        from delugeapp.core.fixedpoint import (parse_fixed, to_display,
                                               to_unit)

        spec = atelier.to_song_spec(projet, "X", sd=self.sd, lib=self.lib,
                                    **options)
        jouees = [t for t in projet.tracks
                  if any(s.cells.get(t.uid) for s in projet.sections)]
        self.assertEqual(len(spec.tracks), len(jouees))
        ecrit = {}
        for piste, ecrite in zip(jouees, spec.tracks):
            volume = ecrite.params.get("volume")
            if volume is None:
                ecrit[piste.uid] = (None, None)
                continue
            ecrit[piste.uid] = (
                to_unit(parse_fixed(volume)) * 50.0,
                to_display(parse_fixed(ecrite.params.get("pan") or "0"),
                           bipolar=True))
        return spec, ecrit

    def _octets(self, projet, nom, **options):
        """Le fichier que l'écriture pose sur la carte."""
        spec = atelier.to_song_spec(projet, nom, sd=self.sd, lib=self.lib,
                                    **options)
        fait = songwriter.write_song(self.sd, spec, apply=True)
        self.assertTrue(fait.applied, fait.error)
        return self.sd.abs(fait.rel).read_bytes()

    def test_une_console_au_neutre_ne_reporte_rien(self):
        projet = self._projet()
        self.assertEqual(atelier.mix_report(projet), [])
        # Le morceau écrit est le même, à l'octet, qu'on demande le report
        # ou non — celui d'avant ce chantier.
        self.assertEqual(self._octets(projet, "SANS"),
                         self._octets(projet, "AVEC", report_mix=True))
        # Le mastering audio ne se reporte pas : il n'est que dans le
        # fichier fini. (Les réglages de la machine, eux, se reportent :
        # tests/test_tranche.py, TestLaTrancheSEcrit.)
        projet.mix.master.audio = projet.mix.master.audio.tilted(0.5)
        projet.mix.master.audio.drive = 6.0
        projet.mix.master.audio.glue, projet.mix.master.audio.width = 0.4, 1.3
        self.assertEqual(atelier.mix_report(projet), [])
        self.assertEqual(self._octets(projet, "SANS"),
                         self._octets(projet, "AVEC", report_mix=True))

    def test_six_decibels_de_moins_dix_crans_de_moins(self):
        """La loi du volume de la machine : (cran / 25)² — 40 dB par
        décade de crans. Du cran 35, −6 dB mènent au cran 25."""
        projet = self._projet()
        basse = self._piste(projet, "Basse")
        projet.mix.strip(basse.uid).gain = -6.0
        rapport = atelier.mix_report(projet)
        self.assertEqual([(uid, cran, place) for uid, cran, place, _p
                          in rapport], [(basse.uid, 25, None)])
        phrase = rapport[0][3]
        self.assertIn(atelier.track_label(basse), phrase)
        self.assertIn("volume 35 → 25", phrase)
        spec, ecrit = self._ecrit(projet, report_mix=True)
        # Le volume écrit est exact — plus fin qu'un cran ; la machine
        # l'affiche au cran le plus proche.
        self.assertAlmostEqual(ecrit[basse.uid][0],
                               35.0 * 10.0 ** (-6.0 / 40.0), places=3)
        self.assertEqual(round(ecrit[basse.uid][0]), 25)
        self.assertEqual(ecrit[basse.uid][1], 0)
        # Les autres pistes ne bougent pas, et le projet garde son cran 35.
        self.assertGreaterEqual(len(ecrit), 3)
        for uid, (volume, _place) in ecrit.items():
            if uid != basse.uid:
                self.assertAlmostEqual(volume, 35.0, places=3)
        self.assertEqual(atelier.track_volume(basse), 35)
        # Sans le demander, rien n'est reporté.
        _spec, tel_quel = self._ecrit(projet)
        self.assertAlmostEqual(tel_quel[basse.uid][0], 35.0, places=3)
        # Le plan le dit, piste par piste, et dit ce que le morceau écrit
        # contient — et ce qu'il ne contient pas.
        self.assertIn(phrase, spec.summary)
        self.assertIn(
            "Contient : le mixage et le master du Deluge. Ne contient pas : "
            "le master audio — il n'est que dans le fichier exporté —, ni le "
            "niveau et la place des pistes MIDI et CV.", spec.summary)
        self.assertIn("Ne contient pas : le mixage de la console, ni le "
                      "master audio.", _spec.summary)
        self.assertFalse(any(ligne.startswith("Contient")
                             for ligne in _spec.summary))
        # Une console qui n'a rien à reporter : le morceau ne perd que le
        # master audio.
        neutre = self._projet()
        neutre.mix = mixer.Mix()
        self.assertFalse(atelier.reportable(neutre))
        seul, _ecrit = self._ecrit(neutre, report_mix=True)
        self.assertIn("Ne contient pas : le master audio — il n'est que "
                      "dans le fichier exporté.", seul.summary)

    def _noeuds(self, projet, param, **options):
        """Les valeurs, au cran, de la courbe ``param`` telle que le fichier
        écrit la porte — la seule du morceau."""
        from delugeapp.core import automation, songwriter
        from delugeapp.core.fixedpoint import to_unit

        spec = atelier.to_song_spec(projet, "COURBE", sd=self.sd,
                                    lib=self.lib, **options)
        courbes = {el.get(param) for el in songwriter.build(spec).root.iter()
                   if automation.is_curve(el.get(param) or "")}
        self.assertEqual(len(courbes), 1, courbes)
        _valeur, noeuds = automation.decode(courbes.pop())
        return [to_unit(v) * 50.0 for _pos, v, _glisse in noeuds]

    def test_une_courbe_de_volume_suit_le_mixage(self):
        """Une courbe remplace le volume du son : laissée telle quelle, son
        clip jouait sur la machine au niveau d'avant le mixage — douze
        décibels au-dessus des autres dans un morceau composé ici."""
        projet = self._projet()
        projet.mix.master.gain = 0.0
        basse = self._piste(projet, "Basse")
        cle = next(s.cells[basse.uid] for s in projet.sections
                   if s.cells.get(basse.uid))
        atelier.set_automation(projet, basse.uid, cle, "volume", "montée",
                               30, 40)
        projet.mix.strip(basse.uid).gain = -12.0
        loi = 10.0 ** (-12.0 / 40.0)
        posee = self._noeuds(projet, "volume")
        self.assertGreater(posee[-1], posee[0])
        noeuds = self._noeuds(projet, "volume", report_mix=True)
        self.assertEqual(len(noeuds), len(posee))
        for noeud, avant in zip(noeuds, posee):
            self.assertAlmostEqual(noeud, avant * loi, places=3)
        # Plus fort que la machine ne va : au maximum, pas au-delà.
        projet.mix.strip(basse.uid).gain = 12.0
        self.assertAlmostEqual(
            max(self._noeuds(projet, "volume", report_mix=True)), 50.0,
            places=3)
        # Une tranche muette l'est aussi pour la courbe.
        from delugeapp.core import mixer

        projet.mix.strip(basse.uid).gain = mixer.GAIN_FLOOR
        self.assertEqual(
            max(self._noeuds(projet, "volume", report_mix=True)), 0.0)
        # Sans report, et dans le projet, la courbe est celle qu'on a posée.
        noeuds = self._noeuds(projet, "volume")
        self.assertAlmostEqual(noeuds[0], 30.0, places=3)
        self.assertEqual(basse.clip(cle).automation["volume"][0], (0, 30))

    def test_une_courbe_de_place_suit_la_place_de_la_console(self):
        projet = self._projet()
        projet.mix.master.gain = 0.0
        basse = self._piste(projet, "Basse")
        cle = next(s.cells[basse.uid] for s in projet.sections
                   if s.cells.get(basse.uid))
        atelier.set_automation(projet, basse.uid, cle, "pan", "montée",
                               -10, 20)
        avant = self._noeuds(projet, "pan", report_mix=True)
        projet.mix.strip(basse.uid).pan = 0.3
        _uid, _cran, place, _p = atelier.mix_report(projet)[0]
        self.assertGreater(place, 0)
        apres = self._noeuds(projet, "pan", report_mix=True)
        self.assertAlmostEqual(apres[0] - avant[0], place, places=3)
        self.assertAlmostEqual(max(apres), min(50.0, max(avant) + place),
                               places=3)

    def test_la_marge_de_la_sortie_baisse_toutes_les_pistes(self):
        """Un morceau composé ici part avec douze décibels de marge : sans
        la reporter, la machine le jouerait douze décibels plus fort que le
        studio — et saturerait."""
        projet = self._projet(Basse="midi")
        projet.mix.master.gain = atelier.START_MARGIN_DB
        rapport = atelier.mix_report(projet)
        sonnent = [t for t in projet.tracks if t.kind in ("synth", "kit")
                   and any(s.cells.get(t.uid) for s in projet.sections)]
        self.assertGreaterEqual(len(sonnent), 2)
        self.assertEqual([uid for uid, _c, _p, _t in rapport],
                         [t.uid for t in sonnent])
        attendu = 35.0 * 10.0 ** (-12.0 / 40.0)          # 17,5
        self.assertTrue(all(cran == 18 for _u, cran, _p, _t in rapport))
        _spec, ecrit = self._ecrit(projet, report_mix=True)
        for piste in sonnent:
            self.assertAlmostEqual(ecrit[piste.uid][0], attendu, places=3)
        # La piste MIDI sonne hors du Deluge : rien à lui reporter.
        basse = self._piste(projet, "Basse")
        self.assertEqual(ecrit[basse.uid], (None, None))

    def test_une_place_devient_un_panoramique(self):
        """La console place à puissance constante ; le Deluge, lui, laisse
        la voie du côté choisi à l'unité et baisse l'autre. Le report
        convertit : la place, 1 − la plus faible voie sur la plus forte ;
        le volume, la plus forte."""
        import math

        projet = self._projet()
        accords = self._piste(projet, "Accords")
        projet.mix.strip(accords.uid).pan = 0.5
        angle = 1.5 * math.pi / 4.0
        fort, faible = math.sqrt(2) * math.sin(angle), \
            math.sqrt(2) * math.cos(angle)
        place = round(25 * (1.0 - faible / fort))               # 15
        volume = 35.0 * 10.0 ** (20.0 * math.log10(fort) / 40.0)   # 40,0
        self.assertEqual(place, 15)
        rapport = atelier.mix_report(projet)
        self.assertEqual([(uid, cran, p) for uid, cran, p, _t in rapport],
                         [(accords.uid, round(volume), 15)])
        self.assertIn("place 0 → +15", rapport[0][3])
        _spec, ecrit = self._ecrit(projet, report_mix=True)
        self.assertAlmostEqual(ecrit[accords.uid][0], volume, places=3)
        self.assertEqual(ecrit[accords.uid][1], 15)
        # De l'autre côté, le même chemin ; et le son garde sa place à lui.
        from delugeapp.core import soundedit

        projet.mix.strip(accords.uid).pan = -0.5
        soundedit.set_value(accords.preset.sound, "pan", 4)
        rapport = atelier.mix_report(projet)
        self.assertEqual(rapport[0][2], 4 - 15)
        self.assertIn("place +4 → -11", rapport[0][3])
        _spec, ecrit = self._ecrit(projet, report_mix=True)
        self.assertEqual(ecrit[accords.uid][1], -11)
        self.assertEqual(soundedit.value(accords.preset.sound, "pan"), 4)
        # À fond d'un côté : la butée de la machine, pas au-delà.
        projet.mix.strip(accords.uid).pan = -1.0
        self.assertEqual(atelier.mix_report(projet)[0][2], -21)
        soundedit.set_value(accords.preset.sound, "pan", -10)
        self.assertEqual(atelier.mix_report(projet)[0][2], -25)

    def test_la_place_d_une_batterie_se_reporte(self):
        """Depuis le chantier 4, l'étage d'un kit a sa place
        (:func:`render.kit_stage`) : la place d'une batterie se reporte,
        dans la loi du Deluge, comme celle d'un synthé."""
        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        tranche = projet.mix.strip(batterie.uid)
        tranche.gain, tranche.pan = -3.0, 0.3
        plus, place = atelier._deluge_place(0.3)
        rapport = atelier.mix_report(projet)
        exact = 35.0 * 10.0 ** ((-3.0 + plus) / 40.0)
        self.assertEqual([(u, c, p) for u, c, p, _t in rapport],
                         [(batterie.uid, round(exact),
                           int(round(25.0 * place)))])
        self.assertNotIn("ordinateur", rapport[0][3])
        _spec, ecrit = self._ecrit(projet, report_mix=True)
        self.assertAlmostEqual(ecrit[batterie.uid][0], exact, places=3)
        self.assertEqual(ecrit[batterie.uid][1], int(round(25.0 * place)))
        self.assertEqual(atelier.track_volume(batterie), 35)

    def test_une_place_seule_ne_dit_pas_de_volume(self):
        """La place change, le volume reste au même cran (le gain compense
        ce que la place ajoute à la voie la plus forte) : le report ne dit
        et ne pose que la place."""
        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        tranche = projet.mix.strip(batterie.uid)
        plus, place = atelier._deluge_place(0.3)
        tranche.gain, tranche.pan = -plus, 0.3
        rapport = atelier.mix_report(projet)
        self.assertEqual([(u, c, p) for u, c, p, _t in rapport],
                         [(batterie.uid, None, int(round(25.0 * place)))])
        self.assertNotIn("volume", rapport[0][3])

    def test_le_silence_et_le_maximum(self):
        projet = self._projet()
        basse = self._piste(projet, "Basse")
        accords = self._piste(projet, "Accords")
        # Tout en bas de la course, la tranche se tait : le cran 0.
        projet.mix.strip(basse.uid).gain = -60.0
        # Douze décibels de plus depuis le cran 35 en demanderaient 70 : la
        # machine s'arrête à 50, et le plan le dit.
        projet.mix.strip(accords.uid).gain = 12.0
        rapport = {uid: (cran, phrase) for uid, cran, _p, phrase
                   in atelier.mix_report(projet)}
        self.assertEqual(rapport[basse.uid][0], 0)
        self.assertEqual(rapport[accords.uid][0], 50)
        self.assertIn("le maximum de la machine", rapport[accords.uid][1])
        self.assertNotIn("maximum", rapport[basse.uid][1])
        _spec, ecrit = self._ecrit(projet, report_mix=True)
        self.assertEqual(ecrit[basse.uid][0], 0.0)
        self.assertAlmostEqual(ecrit[accords.uid][0], 50.0, places=3)

    def test_une_piste_qui_ne_joue_nulle_part_n_est_pas_au_rapport(self):
        projet = self._projet()
        basse = self._piste(projet, "Basse")
        projet.mix.strip(basse.uid).gain = -6.0
        for section in projet.sections:
            section.cells.pop(basse.uid, None)
        self.assertEqual(atelier.mix_report(projet), [])

    def test_le_morceau_ecrit_sonne_comme_la_console(self):
        """Écrit avec le report, puis relu comme la machine le joue : chaque
        piste sort, voie par voie, au niveau que la console lui donnait —
        à un demi-décibel près."""
        from delugeapp.core import daw, mixer

        projet = self._projet()
        batterie = next(t for t in projet.tracks if t.is_drums)
        basse = self._piste(projet, "Basse")
        accords = self._piste(projet, "Accords")
        projet.mix.strip(batterie.uid).gain = -2.0
        projet.mix.strip(basse.uid).gain = -6.0
        projet.mix.strip(accords.uid).gain = -3.0
        projet.mix.strip(accords.uid).pan = 0.4
        projet.mix.master.gain = -9.0

        def relu(nom, **options):
            spec = atelier.to_song_spec(projet, nom, sd=self.sd,
                                        lib=self.lib, **options)
            fait = songwriter.write_song(self.sd, spec, apply=True)
            morceau = daw.from_deluge(self.sd.abs(fait.rel))
            coups = daw.sidechain_hits(morceau)
            return [daw._track_audio(morceau, piste, self.sd, hits=coups,
                                     raw=True)
                    for piste in daw._sounding_tracks(morceau)]

        def niveaux(audio):
            return 10.0 * np.log10(np.mean(np.square(audio), axis=0))

        sans, avec = relu("SANS"), relu("AVEC", report_mix=True)
        jouees = [t for t in projet.tracks
                  if any(s.cells.get(t.uid) for s in projet.sections)]
        self.assertEqual(len(sans), len(jouees))
        for piste, tel_quel, reporte in zip(jouees, sans, avec):
            tranche = projet.mix.strip(piste.uid)
            gauche, droite = mixer.pan_gains(
                tranche.gain + projet.mix.master.gain, tranche.pan)
            attendu = 20.0 * np.log10([gauche, droite])
            ecart = niveaux(reporte) - niveaux(tel_quel) - attendu
            self.assertLess(float(np.max(np.abs(ecart))), 0.5,
                            "%s : %s" % (atelier.track_label(piste),
                                         np.round(ecart, 2)))


if __name__ == "__main__":
    unittest.main()
