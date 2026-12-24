# -*- coding: utf-8 -*-
"""Tests de la retouche d'un morceau du Deluge dans une copie
(:mod:`delugeapp.core.songpatch`).

Le fichier neuf est l'original **octet pour octet**, sauf les rangées de
notes retouchées, la longueur d'un clip rallongé et la gamme : chaque test
compare les deux fichiers ligne à ligne, puis relit le neuf comme le fait
l'application.

Sans carte réelle ni Qt : chaque test fabrique sa carte jetable, et ses
morceaux « à la manière de la machine » (``aides_atelier``).

    python -m unittest tests.test_retouche -v
"""

from __future__ import annotations

import difflib
import hashlib
import re
import sys
import unittest
from pathlib import Path

# Les aides partagées (``tests/aides_atelier.py``), par leur nom : ``unittest
# discover -s tests`` charge les modules à plat, pytest en paquet. Elles
# posent le bac à sable avant tout import de ``delugeapp``.
_DOSSIER = str(Path(__file__).resolve().parent)
if _DOSSIER not in sys.path:
    sys.path.insert(0, _DOSSIER)
from aides_atelier import (NOTES_DE, CarteCase,              # noqa: E402
                           morceau_de_la_machine)

from delugeapp.core import (accomp, atelier, conditions,     # noqa: E402
                            rhythm, songpatch, songwriter)
from delugeapp.core.model import Note, Song, encode_notes    # noqa: E402


def _lignes_changees(avant: bytes, apres: bytes) -> list[bytes]:
    """Les lignes qui ne sont pas les mêmes dans les deux fichiers — celles
    de l'un comme celles de l'autre."""
    a, b = avant.split(b"\n"), apres.split(b"\n")
    out: list[bytes] = []
    comparaison = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for nature, i1, i2, j1, j2 in comparaison.get_opcodes():
        if nature != "equal":
            out.extend(a[i1:i2])
            out.extend(b[j1:j2])
    return out


def _notes(song: Song, rang: int) -> dict:
    """``{rangée: [(position, durée, vélocité)]}`` d'un clip, en ticks."""
    clip = song.clips[rang]
    return {(r.drum_index if clip.kind == "kit" else r.y):
            [(n.pos, n.length, n.velocity) for n in r.notes]
            for r in clip.note_rows if r.notes}


class RetoucheCase(CarteCase):
    """Un morceau de la machine, ouvert dans l'atelier."""

    def _ouvrir(self, rel):
        return atelier.from_song(Song.load(self.sd.abs(rel)), self.sd)

    def _synthe(self, projet):
        """La piste de synthé la plus fournie, et son premier clip."""
        piste = max((t for t in projet.tracks if t.kind == "synth"),
                    key=lambda t: len(t.clips[0].events))
        return piste, piste.clips[0]

    def _batterie(self, projet):
        piste = next(t for t in projet.tracks if t.is_drums)
        return piste, piste.clips[0]

    def _ecrire(self, projet, nom=""):
        patch = songpatch.plan(self.sd, projet, name=nom)
        self.assertFalse(patch.error, patch.error)
        ecrit = songpatch.write(self.sd, patch, apply=True)
        self.assertTrue(ecrit.applied, ecrit.error)
        return patch, self.sd.abs(ecrit.rel).read_bytes()

    def _une_de_plus(self, avant: bytes, apres: bytes, texte: bytes):
        """``texte`` paraît une fois de plus dans le fichier neuf — un autre
        clip peut porter une rangée de la même hauteur, écrite pareil (mon
        premier essai cherchait seulement le texte, et le trouvait
        ailleurs)."""
        self.assertEqual(apres.count(texte), avant.count(texte) + 1,
                         "%r n'a pas été écrit ainsi" % texte)

    def _seules_les_notes_changent(self, avant: bytes, apres: bytes,
                                   balise: str) -> list[bytes]:
        changees = _lignes_changees(avant, apres)
        self.assertTrue(changees, "les deux fichiers sont identiques")
        for ligne in changees:
            self.assertTrue(
                ligne.strip().startswith((b"<noteRow", b'y="',
                                          balise.encode("ascii"))),
                "ligne changée hors d'une rangée de notes : %r" % ligne[:90])
        return changees


# --------------------------------------------------------------------------- #
# Les notes
# --------------------------------------------------------------------------- #

class TestRetoucherLesNotes(RetoucheCase):
    """Une note retouchée ne change, dans la copie, que sa rangée."""

    def test_un_projet_intact_n_a_rien_a_retoucher(self):
        """Le garde-fou de tout le reste : ouvrir un morceau n'en change
        rien — quel que soit le firmware qui l'a écrit."""
        for version in NOTES_DE:
            with self.subTest(version=version):
                rel, _data = morceau_de_la_machine(
                    self.sd, self.lib, "INTACT " + version.replace(".", " "),
                    version)
                with self.assertRaises(ValueError):
                    songpatch.plan(self.sd, self._ouvrir(rel))

    def test_une_note_montee_d_un_demi_ton_ne_change_que_ses_rangees(self):
        for version, (balise, _largeur) in NOTES_DE.items():
            with self.subTest(version=version):
                rel, data = morceau_de_la_machine(
                    self.sd, self.lib, "MONTE " + version.replace(".", " "),
                    version)
                projet = self._ouvrir(rel)
                _piste, clip = self._synthe(projet)
                note = next(e for e in sorted(clip.events,
                                              key=lambda e: (e.start, e.note))
                            if not any(o.note == e.note + 1
                                       for o in clip.events))
                hauteur, debut = note.note, note.start
                note.note += 1

                patch, neuf = self._ecrire(projet)
                self.assertEqual(set(patch.notes), {clip.existing})
                self.assertEqual(set(patch.notes[clip.existing]),
                                 {hauteur, hauteur + 1})
                self._seules_les_notes_changent(data, neuf, balise)
                self.assertEqual(self.sd.abs(rel).read_bytes(), data,
                                 "l'original a changé")

                avant = Song.load(self.sd.abs(rel))
                apres = Song.load(self.sd.abs(patch.rel))
                pas = avant.ticks_per_bar // 16
                position = int(round(debut * pas))
                origine = next(n for n in _notes(avant, clip.existing)[hauteur]
                               if n[0] == position)
                self.assertIn(origine,
                              _notes(apres, clip.existing)[hauteur + 1],
                              "la note n'est pas montée telle quelle")
                self.assertNotIn(
                    position, [n[0] for n in _notes(apres, clip.existing)
                               .get(hauteur, [])])
                # Tout le reste se relit pareil.
                for rang in range(len(avant.clips)):
                    if rang != clip.existing:
                        self.assertEqual(_notes(avant, rang),
                                         _notes(apres, rang))

    def test_une_rangee_neuve_se_range_a_sa_hauteur(self):
        """La machine relit les rangées dans l'ordre et pousse vers le haut
        celle qui arrive trop tard (``NoteRow::readFromFile`` : ``y =
        max(y, minY)``) : une rangée neuve s'écrit donc à sa place, dans la
        mise en page de ses voisines."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, "NEUVE",
                                          "3.0.4")
        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        prises = sorted({e.note for e in clip.events})
        self.assertGreater(len(prises), 1)
        # Une hauteur libre entre deux rangées du clip ; une autre au-dessus.
        entre = next(n for n in range(prises[0] + 1, prises[-1])
                     if n not in prises)
        dessus = prises[-1] + 5
        clip.events.append(accomp.NoteEvent(2.0, 1.0, entre, 80))
        clip.events.append(accomp.NoteEvent(6.0, 2.0, dessus, 100))

        patch, neuf = self._ecrire(projet)
        self._seules_les_notes_changent(data, neuf, "noteData")
        for hauteur in (entre, dessus):
            self._une_de_plus(data, neuf, b'\t\t\t\t<noteRow\n\t\t\t\t\ty="%d"'
                              b'\n\t\t\t\t\tnoteData="0x' % hauteur)
        apres = Song.load(self.sd.abs(patch.rel))
        hauteurs = [r.y for r in apres.clips[clip.existing].note_rows]
        self.assertEqual(hauteurs, sorted(set(hauteurs)),
                         "les rangées ne sont plus dans l'ordre")
        pas = apres.ticks_per_bar // 16
        lues = _notes(apres, clip.existing)
        self.assertEqual(lues[entre], [(2 * pas, pas, 80 * 127 // 100)])
        self.assertEqual(lues[dessus], [(6 * pas, 2 * pas, 127)])

    def test_dans_un_morceau_de_l_application_la_rangee_tient_sur_une_ligne(
            self):
        rel, data = morceau_de_la_machine(self.sd, self.lib, "UNE LIGNE",
                                          "c1.2.1", machine=False)
        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        dessus = max(e.note for e in clip.events) + 2
        clip.events.append(accomp.NoteEvent(0.0, 4.0, dessus, 100))
        _patch, neuf = self._ecrire(projet)
        self._seules_les_notes_changent(data, neuf, "noteDataWithLift")
        self._une_de_plus(data, neuf, b'\t\t\t\t<noteRow y="%d" '
                          b'noteDataWithLift="0x' % dessus)

    def test_une_rangee_videe_reste_la_sans_notes(self):
        """Comme la machine l'écrit : ``<noteRow y="49" />`` (366 rangées
        sans note dans les morceaux 3.0.4 de l'utilisateur)."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, "VIDEE",
                                          "3.0.4")
        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        hauteur = clip.events[0].note
        clip.events = [e for e in clip.events if e.note != hauteur]
        patch, neuf = self._ecrire(projet)
        self.assertEqual(patch.notes[clip.existing], {hauteur: []})
        self._seules_les_notes_changent(data, neuf, "noteData")
        self._une_de_plus(data, neuf,
                          b'\t\t\t\t<noteRow\n\t\t\t\t\ty="%d" />' % hauteur)
        self.assertNotIn(hauteur, _notes(Song.load(self.sd.abs(patch.rel)),
                                         clip.existing))

    def test_une_rangee_sans_notes_recoit_les_siennes(self):
        rel, data = morceau_de_la_machine(self.sd, self.lib, "REMPLIE",
                                          "c1.3.0")
        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        hauteur = clip.events[0].note
        # Dans le fichier, cette rangée perd ses notes, comme une rangée
        # que la machine garde vide.
        vide, combien = re.subn(
            rb'(\ty="%d")\n\t+noteDataWithSplitProb="[^"]*"' % hauteur,
            rb"\1", data, count=1)
        self.assertEqual(combien, 1)
        self.sd.abs(rel).write_bytes(vide)

        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        self.assertFalse([e for e in clip.events if e.note == hauteur])
        clip.events.append(accomp.NoteEvent(4.0, 1.0, hauteur, 100))
        patch, neuf = self._ecrire(projet)
        self._seules_les_notes_changent(vide, neuf, "noteDataWithSplitProb")
        self.assertEqual(neuf.count(b'\ty="%d"' % hauteur),
                         vide.count(b'\ty="%d"' % hauteur),
                         "la rangée a été écrite une seconde fois")
        self._une_de_plus(vide, neuf, b'\t\t\t\t<noteRow\n\t\t\t\t\ty="%d"\n'
                          b'\t\t\t\t\tnoteDataWithSplitProb="0x' % hauteur)
        apres = Song.load(self.sd.abs(patch.rel))
        pas = apres.ticks_per_bar // 16
        self.assertEqual(_notes(apres, clip.existing)[hauteur],
                         [(4 * pas, pas, 127)])

    def test_un_coup_de_batterie_va_a_sa_rangee(self):
        """Une rangée de kit se désigne par son son (``drumIndex``) ; ses
        réglages (``soundParams``) suivent, intacts."""
        for version, (balise, _largeur) in NOTES_DE.items():
            with self.subTest(version=version):
                rel, data = morceau_de_la_machine(
                    self.sd, self.lib, "COUP " + version.replace(".", " "),
                    version)
                projet = self._ouvrir(rel)
                piste, clip = self._batterie(projet)
                rangees = atelier.drum_rows(piste)
                jouee = next(n for n in rangees if clip.pattern.tracks.get(n))
                muette = next(n for n in rangees
                              if not clip.pattern.tracks.get(n))
                libre = next(c for c in range(16) if not any(
                    int(s.pos) == c for s in clip.pattern.tracks[jouee]))
                clip.pattern.add(jouee, rhythm.Step(pos=libre, velocity=60))
                clip.pattern.add(muette, rhythm.Step(pos=3, velocity=100))

                patch, neuf = self._ecrire(projet)
                self._seules_les_notes_changent(data, neuf, balise)
                self.assertEqual(len(patch.notes[clip.existing]), 2)
                avant = Song.load(self.sd.abs(rel))
                apres = Song.load(self.sd.abs(patch.rel))
                pas = apres.ticks_per_bar // 16
                sons = {nom: i for i, nom in enumerate(rangees)}
                # ``drum_rows`` suit l'ordre des rangées du clip ; le son
                # d'une rangée est son ``drumIndex``.
                ordre = [r.drum_index for r in
                         avant.clips[clip.existing].note_rows]
                lues = _notes(apres, clip.existing)
                self.assertIn((libre * pas, pas, 60 * 127 // 100),
                              lues[ordre[sons[jouee]]])
                self.assertEqual(lues[ordre[sons[muette]]],
                                 [(3 * pas, pas, 127)])
                # Les notes s'écrivent à leur place : avant ``drumIndex``.
                self.assertRegex(neuf, rb'\tcolourOffset="-?\d+"\n\t+%s='
                                 rb'"0x[0-9A-F]+"\n\t+drumIndex="%d">'
                                 % (balise.encode("ascii"),
                                    ordre[sons[muette]]))
                for coup in _notes(avant, clip.existing)[ordre[sons[jouee]]]:
                    self.assertIn(coup, lues[ordre[sons[jouee]]])

    def test_une_rangee_que_le_kit_n_a_pas_ne_se_retouche_pas(self):
        rel, _data = morceau_de_la_machine(self.sd, self.lib, "SANS RANGEE",
                                           "c1.3.0")
        projet = self._ouvrir(rel)
        _piste, clip = self._batterie(projet)
        clip.pattern.add("Enclume", rhythm.Step(pos=0, velocity=100))
        with self.assertRaises(ValueError):
            songpatch.plan(self.sd, projet)


# --------------------------------------------------------------------------- #
# Ce qu'une note intacte garde
# --------------------------------------------------------------------------- #

class TestCeQuUneRetoucheGarde(RetoucheCase):
    """Dans une rangée retouchée, une note qu'on n'a pas touchée garde son
    écriture au caractère près — y compris ce que le modèle de l'atelier ne
    sait pas dire."""

    def _avec_rangee(self, rel, data, hauteur, blob: str, balise: str):
        """Le morceau, la rangée ``hauteur`` de son premier clip de synthé
        récrite à la main."""
        neuf, combien = re.subn(
            rb'(\ty="%d"\n\t+%s=")[^"]*(")' % (hauteur, balise.encode()),
            lambda m: m.group(1) + blob.encode("ascii") + m.group(2),
            data, count=1)
        self.assertEqual(combien, 1)
        self.sd.abs(rel).write_bytes(neuf)
        return neuf

    def test_une_note_intacte_garde_son_ecriture(self):
        """Le bit 7 de la probabilité (« suit la précédente ») et un lift
        qui n'est pas 64 : la lecture de l'application les perd, la copie
        non."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, "ECRITURE",
                                          "c1.3.0")
        _piste, clip = self._synthe(self._ouvrir(rel))
        hauteur = clip.events[0].note
        pas = Song.load(self.sd.abs(rel)).ticks_per_bar // 16
        liee = "%08X%08X%02X%02X%02X%04X%02X" % (0, pas, 64, 0x21, 0x8A, 0, 0)
        autre = "%08X%08X%02X%02X%02X%04X%02X" % (4 * pas, pas, 100, 0x30,
                                                 0x14, 0x0201, 0)
        data = self._avec_rangee(rel, data, hauteur, "0x" + liee + autre,
                                 "noteDataWithSplitProb")

        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        seconde = next(e for e in clip.events
                       if e.note == hauteur and e.start == 4.0)
        seconde.velocity = 40
        patch, neuf = self._ecrire(projet)
        self._seules_les_notes_changent(data, neuf, "noteDataWithSplitProb")
        self.assertEqual(set(patch.notes[clip.existing]), {hauteur})
        retouchee = "%08X%08X%02X%02X%02X%04X%02X" % (
            4 * pas, pas, 40 * 127 // 100, 0x30, 0x14, 0x0201, 0)
        self.assertIn(('noteDataWithSplitProb="0x%s%s"' % (liee, retouchee))
                      .encode("ascii"), neuf)

    def test_une_duree_changee_garde_la_force(self):
        rel, data = morceau_de_la_machine(self.sd, self.lib, "DUREE",
                                          "3.0.4")
        _piste, clip = self._synthe(self._ouvrir(rel))
        hauteur = clip.events[0].note
        pas = Song.load(self.sd.abs(rel)).ticks_per_bar // 16
        data = self._avec_rangee(rel, data, hauteur, encode_notes(
            [Note(pos=0, length=5, velocity=97, condition=10),
             Note(pos=8 * pas, length=pas, velocity=33)], width=20),
            "noteData")
        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        premiere = next(e for e in clip.events
                        if e.note == hauteur and e.start == 0.0)
        premiere.length = 2.0
        patch, neuf = self._ecrire(projet)
        self._seules_les_notes_changent(data, neuf, "noteData")
        apres = Song.load(self.sd.abs(patch.rel))
        rangee = next(r for r in apres.clips[clip.existing].note_rows
                      if r.y == hauteur)
        self.assertEqual([(n.pos, n.length, n.velocity, n.condition)
                          for n in rangee.notes],
                         [(0, 2 * pas, 97, 10), (8 * pas, pas, 33, 20)])

    def test_une_note_neuve_raccourcit_celle_qu_elle_chevauche(self):
        """La machine **ignore** une note qui commence avant la fin de la
        précédente sur sa rangée : la première est raccourcie."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, "CHEVAUCHE",
                                          "c1.2.1")
        _piste, clip = self._synthe(self._ouvrir(rel))
        hauteur = clip.events[0].note
        pas = Song.load(self.sd.abs(rel)).ticks_per_bar // 16
        self._avec_rangee(rel, data, hauteur, encode_notes(
            [Note(pos=0, length=8 * pas, velocity=64)], width=22),
            "noteDataWithLift")
        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        clip.events.append(accomp.NoteEvent(4.0, 2.0, hauteur, 100))
        patch, _neuf = self._ecrire(projet)
        apres = Song.load(self.sd.abs(patch.rel))
        self.assertEqual(_notes(apres, clip.existing)[hauteur],
                         [(0, 4 * pas, 64), (4 * pas, 2 * pas, 127)])


# --------------------------------------------------------------------------- #
# La longueur d'un clip
# --------------------------------------------------------------------------- #

class TestLaLongueurDUnClip(RetoucheCase):
    """Un clip doublé puis varié s'allonge dans la copie ; une boucle plus
    courte qu'une mesure, que l'atelier montre déroulée, garde sa longueur
    tant que ses tours se ressemblent."""

    def _doubler(self, clip):
        import dataclasses

        pas = clip.steps
        clip.events.extend(dataclasses.replace(e, start=e.start + pas)
                           for e in list(clip.events))
        clip.bars *= 2

    def test_un_clip_double_s_allonge(self):
        rel, data = morceau_de_la_machine(self.sd, self.lib, "DOUBLE",
                                          "c1.3.0")
        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        avant = Song.load(self.sd.abs(rel))
        longueur = avant.clips[clip.existing].length
        d_origine = _notes(avant, clip.existing)
        self._doubler(clip)
        # La seconde moitié perd sa dernière note : une variation.
        derniere = max(clip.events, key=lambda e: (e.start, e.note))
        clip.events.remove(derniere)

        patch, neuf = self._ecrire(projet)
        self.assertEqual(patch.lengths, {clip.existing: 2 * longueur})
        changees = _lignes_changees(data, neuf)
        hors_notes = [l for l in changees if not l.strip().startswith(
            (b"<noteRow", b'y="', b"noteDataWithSplitProb"))]
        self.assertEqual(sorted(l.strip() for l in hors_notes),
                         sorted([b'length="%d"' % longueur,
                                 b'length="%d"' % (2 * longueur)]))
        apres = Song.load(self.sd.abs(patch.rel))
        self.assertEqual(apres.clips[clip.existing].length, 2 * longueur)
        lues = _notes(apres, clip.existing)
        attendues = sum(len(n) for n in d_origine.values()) * 2 - 1
        self.assertEqual(sum(len(n) for n in lues.values()), attendues)
        for hauteur, notes in d_origine.items():
            # La première moitié est celle d'origine, à l'identique.
            self.assertEqual(lues[hauteur][:len(notes)], notes)

    def test_un_clip_allonge_sans_note_neuve_s_allonge_quand_meme(self):
        """Des mesures de silence ajoutées à la fin : seule la longueur du
        clip change."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, "SILENCE",
                                          "3.0.4")
        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        longueur = Song.load(self.sd.abs(rel)).clips[clip.existing].length
        clip.bars *= 2
        patch, neuf = self._ecrire(projet)
        self.assertEqual(patch.lengths, {clip.existing: 2 * longueur})
        self.assertEqual(patch.notes, {})
        self.assertEqual(
            sorted(l.strip() for l in _lignes_changees(data, neuf)),
            sorted([b'length="%d"' % longueur,
                    b'length="%d"' % (2 * longueur)]))

    def test_dans_la_moitie_ajoutee_une_note_garde_l_ecriture_de_son_modele(
            self):
        """Doubler recopie : la copie d'une note en reprend le lift et la
        probabilité « liée », que le modèle de l'atelier ne porte pas."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, "MODELE",
                                          "c1.3.0")
        _piste, clip = self._synthe(self._ouvrir(rel))
        hauteur = clip.events[0].note
        avant = Song.load(self.sd.abs(rel))
        longueur = avant.clips[clip.existing].length
        pas = avant.ticks_per_bar // 16
        reste = "%08X%02X%02X%02X%04X%02X" % (pas, 64, 0x21, 0x8A, 0, 0)
        data, combien = re.subn(
            rb'(\ty="%d"\n\t+noteDataWithSplitProb=")[^"]*(")' % hauteur,
            lambda m: m.group(1) + ("0x%08X%s" % (2 * pas, reste)).encode()
            + m.group(2), data, count=1)
        self.assertEqual(combien, 1)
        self.sd.abs(rel).write_bytes(data)

        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        self._doubler(clip)
        _patch, neuf = self._ecrire(projet)
        self.assertIn(('noteDataWithSplitProb="0x%08X%s%08X%s"' % (
            2 * pas, reste, longueur + 2 * pas, reste)).encode("ascii"),
            neuf)

    def _demi_mesure(self, nom):
        """Un morceau dont le premier clip de synthé ne dure qu'une
        demi-mesure : trois notes, aux pas 0, 3 et 6."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, nom, "3.0.4")
        _piste, clip = self._synthe(self._ouvrir(rel))
        rang = clip.existing
        mesure = Song.load(self.sd.abs(rel)).ticks_per_bar
        pas = mesure // 16
        # Le clip est le ``rang``-ième <instrumentClip> du fichier.
        debuts = [m.start() for m in re.finditer(rb"<instrumentClip\b", data)]
        fin = data.index(b"</instrumentClip>", debuts[rang])
        bloc = data[debuts[rang]:fin]
        tete, rangees = bloc.split(b"<noteRows>")
        tete = re.sub(rb'(\n\t+length=")\d+(")', rb"\g<1>%d\g<2>"
                      % (mesure // 2), tete, count=1)
        rangees = (b'\n\t\t\t\t<noteRow\n\t\t\t\t\ty="45"\n\t\t\t\t\t'
                   b'noteData="%s" />\n\t\t\t</noteRows>\n\t\t'
                   % encode_notes([Note(pos=i * pas, length=pas, velocity=64)
                                   for i in (0, 3, 6)], width=20)
                   .encode("ascii"))
        data = (data[:debuts[rang]] + tete + b"<noteRows>" + rangees
                + data[fin:])
        self.sd.abs(rel).write_bytes(data)
        return rel, data, rang, mesure

    def _clip_de_rang(self, projet, rang):
        return next(c for t in projet.tracks for c in t.clips
                    if c.existing == rang)

    def test_une_demi_mesure_retouchee_reste_une_demi_mesure(self):
        rel, data, rang, mesure = self._demi_mesure("DEMI")
        projet = self._ouvrir(rel)
        clip = self._clip_de_rang(projet, rang)
        self.assertEqual(sorted(e.start for e in clip.events),
                         [0.0, 3.0, 6.0, 8.0, 11.0, 14.0])
        # La même retouche à chaque tour : la boucle reste une boucle.
        for note in clip.events:
            if note.start in (3.0, 11.0):
                note.velocity = 40
        patch, neuf = self._ecrire(projet)
        self.assertEqual(patch.lengths, {})
        self._seules_les_notes_changent(data, neuf, "noteData")
        pas = mesure // 16
        self.assertEqual(
            _notes(Song.load(self.sd.abs(patch.rel)), rang),
            {45: [(0, pas, 64), (3 * pas, pas, 40 * 127 // 100),
                  (6 * pas, pas, 64)]})

    def test_un_tour_qui_differe_deroule_la_boucle(self):
        rel, _data, rang, mesure = self._demi_mesure("DEROULE")
        projet = self._ouvrir(rel)
        clip = self._clip_de_rang(projet, rang)
        clip.events = [e for e in clip.events if e.start != 14.0]
        patch, _neuf = self._ecrire(projet)
        self.assertEqual(patch.lengths, {rang: mesure})
        apres = Song.load(self.sd.abs(patch.rel))
        pas = mesure // 16
        self.assertEqual(apres.clips[rang].length, mesure)
        self.assertEqual(_notes(apres, rang),
                         {45: [(i * pas, pas, 64) for i in (0, 3, 6, 8, 11)]})


# --------------------------------------------------------------------------- #
# La gamme
# --------------------------------------------------------------------------- #

class TestReglerLaGamme(RetoucheCase):
    """La gamme du morceau se règle sans toucher une note : les notes d'un
    fichier sont des hauteurs absolues."""

    def test_regler_la_gamme_ne_touche_aucune_note(self):
        rel, data = morceau_de_la_machine(self.sd, self.lib, "GAMME",
                                          "3.0.4")
        projet = self._ouvrir(rel)
        avant = Song.load(self.sd.abs(rel))
        projet.style.root += 3
        projet.style.scale = ("dorien" if projet.style.scale != "dorien"
                              else "mineur")
        tonique, mode = songwriter.key_of(projet.style.root,
                                          projet.style.scale)

        patch, neuf = self._ecrire(projet)
        self.assertEqual(patch.notes, {})
        self.assertEqual(patch.key, (tonique, tuple(mode)))
        for ligne in _lignes_changees(data, neuf):
            self.assertTrue(ligne.strip().startswith(
                (b"rootNote=", b"<modeNote>")), ligne[:90])
        apres = Song.load(self.sd.abs(patch.rel))
        self.assertEqual(apres.root_note % 12, tonique)
        self.assertEqual(apres.mode_notes, list(mode))
        for rang in range(len(avant.clips)):
            self.assertEqual(_notes(avant, rang), _notes(apres, rang))

    def test_la_tonique_garde_son_octave(self):
        """« Calm Down » range ``rootNote="72"`` : la tonique neuve reste
        dans cette octave."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, "OCTAVE",
                                          "c1.3.0")
        ancienne = int(re.search(rb'\trootNote="(\d+)"', data).group(1))
        data = data.replace(b'\trootNote="%d"' % ancienne,
                            b'\trootNote="%d"' % (72 + ancienne % 12), 1)
        self.sd.abs(rel).write_bytes(data)
        projet = self._ouvrir(rel)
        projet.style.root += 2
        patch, neuf = self._ecrire(projet)
        self.assertIn(b'\trootNote="%d"' % (72 + (ancienne + 2) % 12), neuf)

    def test_une_gamme_et_une_note_se_retouchent_ensemble(self):
        rel, data = morceau_de_la_machine(self.sd, self.lib, "LES DEUX",
                                          "c1.3.0")
        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        clip.events[0].velocity = 35
        projet.style.root += 5
        patch, neuf = self._ecrire(projet)
        self.assertTrue(patch.key)
        self.assertEqual(set(patch.notes), {clip.existing})
        for ligne in _lignes_changees(data, neuf):
            self.assertTrue(ligne.strip().startswith(
                (b"rootNote=", b"<modeNote>", b"noteDataWithSplitProb")),
                ligne[:90])


# --------------------------------------------------------------------------- #
# Écrire, et prouver
# --------------------------------------------------------------------------- #

class TestEcrireLaCopie(RetoucheCase):
    """Toujours un fichier neuf, jamais sans preuve."""

    def _retouche(self, nom="ORIGINE", version="c1.3.0"):
        rel, data = morceau_de_la_machine(self.sd, self.lib, nom, version)
        projet = self._ouvrir(rel)
        _piste, clip = self._synthe(projet)
        clip.events[0].velocity = 35
        return rel, data, projet

    def test_l_original_garde_son_empreinte(self):
        rel, data, projet = self._retouche()
        empreinte = hashlib.sha256(data).hexdigest()
        patch = songpatch.plan(self.sd, projet)
        self.assertEqual(patch.source, rel)
        self.assertEqual(patch.rel, "SONGS/ORIGINE 2.XML")
        ecrit = songpatch.write(self.sd, patch, apply=True)
        self.assertTrue(ecrit.applied, ecrit.error)
        self.assertEqual(ecrit.rel, "SONGS/ORIGINE 2.XML")
        self.assertEqual(
            hashlib.sha256(self.sd.abs(rel).read_bytes()).hexdigest(),
            empreinte)

    def test_sans_apply_rien_n_est_ecrit(self):
        _rel, _data, projet = self._retouche()
        avant = sorted(p.name for p in (self.root / "SONGS").iterdir())
        ecrit = songpatch.write(self.sd, songpatch.plan(self.sd, projet))
        self.assertFalse(ecrit.applied)
        self.assertTrue(ecrit.ok, ecrit.error)
        self.assertEqual(sorted(p.name for p in (self.root / "SONGS")
                                .iterdir()), avant)

    def test_le_plan_dit_ce_qui_change(self):
        rel, _data, projet = self._retouche()
        projet.style.root += 1
        patch = songpatch.plan(self.sd, projet)
        texte = patch.text()
        self.assertIn("ORIGINE 2", texte)
        self.assertIn(Path(rel).stem, texte)
        piste, _clip = self._synthe(projet)
        self.assertIn(atelier.track_label(piste), texte)
        self.assertIn("octet pour octet", texte)

    def test_un_nom_choisi_est_suivi(self):
        _rel, _data, projet = self._retouche()
        patch = songpatch.plan(self.sd, projet, name="Ma version")
        self.assertEqual(patch.rel, "SONGS/Ma version.XML")

    def test_un_fichier_apparu_n_est_pas_remplace(self):
        _rel, _data, projet = self._retouche()
        patch = songpatch.plan(self.sd, projet)
        self.sd.abs(patch.rel).write_bytes(b"deja la")
        ecrit = songpatch.write(self.sd, patch, apply=True)
        self.assertFalse(ecrit.applied)
        self.assertEqual(self.sd.abs(patch.rel).read_bytes(), b"deja la")

    def test_une_preuve_qui_echoue_empeche_l_ecriture(self):
        _rel, data, projet = self._retouche()
        patch = songpatch.plan(self.sd, projet)
        self.assertEqual(songpatch.verify(data, patch), "")
        # Un octet de trop hors des rangées retouchées…
        bon = patch.out
        patch.out = bon.replace(b"<sections>", b"<sections> ", 1)
        self.assertTrue(songpatch.verify(data, patch))
        # … ou, dans une rangée retouchée, une note de plus que prévu : les
        # octets se défont encore, mais le fichier ne dit plus ce que le
        # plan annonce.
        balise = b'noteDataWithSplitProb="0x'
        rang, (position, ancien, neuf) = next(
            (i, e) for i, e in enumerate(patch.edits) if balise in e[2])
        place = neuf.index(balise) + len(balise)
        double = neuf[:place] + neuf[place:place + 28] + neuf[place:]
        patch.edits[rang] = (position, ancien, double)
        patch.out = bon.replace(neuf, double, 1)
        self.assertTrue(songpatch.verify(data, patch))
        patch.error = songpatch.verify(data, patch)
        ecrit = songpatch.write(self.sd, patch, apply=True)
        self.assertFalse(ecrit.applied)
        self.assertFalse(self.sd.abs(patch.rel).exists())

    def test_un_projet_sans_morceau_ne_se_retouche_pas(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        with self.assertRaises(ValueError):
            songpatch.plan(self.sd, projet)


# --------------------------------------------------------------------------- #
# Choisir l'écriture
# --------------------------------------------------------------------------- #

class TestChoisirLEcriture(RetoucheCase):
    """L'atelier choisit l'écriture la plus fidèle qui dise tout le projet :
    retoucher, compléter, ou récrire — chacune par le geste qui y mène."""

    def _morceau(self, nom, version="c1.3.0"):
        rel, data = morceau_de_la_machine(self.sd, self.lib, nom, version)
        return rel, data, self._ouvrir(rel)

    def _hauteur_libre(self, clip):
        return next(n for n in range(40, 90)
                    if n not in {e.note for e in clip.events})

    def test_un_projet_neuf_s_ecrit_a_neuf(self):
        projet = atelier.new_project(atelier.Style(genre="house", seed=2),
                                     sd=self.sd, lib=self.lib,
                                     structure=False)
        self.assertEqual(atelier.writing_mode(projet), "new")

    def test_un_morceau_ouvert_sans_rien_changer_n_a_rien_a_ecrire(self):
        _rel, _data, projet = self._morceau("INTACT")
        self.assertTrue(atelier.untouched(projet))
        piste, clip = self._synthe(projet)
        libre = self._hauteur_libre(clip)
        atelier.toggle_note(projet, piste.uid, clip.key, libre, 0)
        self.assertFalse(atelier.untouched(projet), "une note de plus")
        atelier.toggle_note(projet, piste.uid, clip.key, libre, 0)
        self.assertTrue(atelier.untouched(projet), "la note retirée")
        # Une section de plus, un tempo changé : il y a quelque chose à
        # écrire.
        atelier.add_section(projet, "Pont", bars=4)
        projet.sections[-1].cells = dict(projet.sections[0].cells)
        self.assertFalse(atelier.untouched(projet))
        _rel, _data, autre = self._morceau("TEMPO")
        autre.style.bpm = float(autre.style.tempo()) + 7
        self.assertFalse(atelier.untouched(autre))
        # Un projet neuf a tout à écrire.
        neuf = atelier.new_project(atelier.Style(genre="house", seed=2),
                                   sd=self.sd, lib=self.lib,
                                   structure=False)
        self.assertFalse(atelier.untouched(neuf))

    def test_une_note_dessinee_retouche_et_la_retirer_defait(self):
        _rel, _data, projet = self._morceau("DESSINE")
        self.assertEqual(atelier.writing_mode(projet), "complete")
        piste, clip = self._synthe(projet)
        self.assertFalse(atelier.clip_touched(clip))
        libre = self._hauteur_libre(clip)
        self.assertTrue(atelier.toggle_note(projet, piste.uid, clip.key,
                                            libre, 0))
        self.assertTrue(atelier.clip_touched(clip))
        self.assertEqual(atelier.writing_mode(projet), "patch")
        # Le même clic la retire : le clip est de nouveau celui du morceau.
        self.assertFalse(atelier.toggle_note(projet, piste.uid, clip.key,
                                             libre, 0))
        self.assertFalse(atelier.clip_touched(clip))
        self.assertEqual(atelier.writing_mode(projet), "complete")

    def test_un_clip_du_deluge_prend_tous_les_gestes(self):
        """La règle d'avant — « déjà sur le Deluge : dupliquez-le » — est
        tombée le 25 novembre 2026 : la sortie est toujours un fichier
        neuf, l'original ne risque rien."""
        _rel, _data, projet = self._morceau("GESTES")
        piste, clip = self._synthe(projet)
        premiere = min(clip.events, key=lambda e: (e.start, e.note))
        mesures = clip.bars
        self.assertIsNotNone(atelier.accent_note(
            projet, piste.uid, clip.key, premiere.note, int(premiere.start)))
        self.assertTrue(atelier.set_note_condition(
            projet, piste.uid, clip.key, premiere.note, int(premiere.start),
            conditions.Condition(probability=50)))
        atelier.double_clip(projet, piste.uid, clip.key)
        self.assertEqual(clip.bars, 2 * mesures)
        self.assertTrue(atelier.transpose_clip(projet, piste.uid, clip.key,
                                               12))
        batterie, motif = self._batterie(projet)
        rangee = atelier.drum_rows(batterie)[0]
        atelier.toggle_hit(projet, batterie.uid, motif.key, rangee, 5)
        self.assertTrue(atelier.clip_touched(clip))
        self.assertTrue(atelier.clip_touched(motif))
        self.assertEqual(atelier.writing_mode(projet), "patch")
        patch = songpatch.plan(self.sd, projet)
        self.assertFalse(patch.error, patch.error)
        self.assertEqual(set(patch.notes), {clip.existing, motif.existing})

    def test_la_gamme_reglee_se_retouche(self):
        _rel, _data, projet = self._morceau("TON", "3.0.4")
        projet.style.root += 3
        self.assertEqual(atelier.writing_mode(projet), "patch")

    def test_un_morceau_ancien_se_retouche_aussi(self):
        _rel, _data, projet = self._morceau("ANCIEN RETOUCHE", "3.0.4")
        piste, clip = self._synthe(projet)
        atelier.toggle_note(projet, piste.uid, clip.key,
                            self._hauteur_libre(clip), 0)
        self.assertEqual(atelier.writing_mode(projet), "patch")

    def test_une_piste_et_une_section_ajoutees_completent(self):
        _rel, _data, projet = self._morceau("COMPLETE")
        neuve = atelier.add_track(projet, "midi", "Basse", channel=6)
        refrain = atelier.add_section(projet, "Refrain", bars=8)
        refrain.cells[neuve.uid] = neuve.clips[0].key
        self.assertEqual(atelier.writing_mode(projet), "complete")
        self.assertEqual(atelier.writing_notes(projet), [])
        # Une retouche en plus : compléter la porte aussi.
        piste, clip = self._synthe(projet)
        atelier.toggle_note(projet, piste.uid, clip.key,
                            self._hauteur_libre(clip), 0)
        self.assertEqual(atelier.writing_mode(projet), "complete")

    def test_un_clip_neuf_dans_une_section_neuve_complete(self):
        _rel, _data, projet = self._morceau("VARIANTE")
        piste, clip = self._synthe(projet)
        neuf = atelier.vary_clip(projet, piste.uid, clip.key, "notes", seed=1)
        suite = atelier.add_section(projet, "Suite", bars=4)
        suite.cells[piste.uid] = neuf.key
        self.assertEqual(atelier.writing_mode(projet), "complete")

    def test_un_morceau_ancien_developpe_se_recrit(self):
        """Compléter écrit des instruments au format c1.2 : dans un morceau
        qui se déclare 3.0.4, la machine les convertirait une seconde
        fois."""
        _rel, _data, projet = self._morceau("ANCIEN DEVELOPPE", "3.0.4")
        neuve = atelier.add_track(projet, "midi", "Basse", channel=6)
        # Une piste qui ne joue nulle part ne s'écrit pas : rien à ajouter.
        self.assertEqual(atelier.writing_mode(projet), "complete")
        atelier.set_cell(projet, 0, neuve.uid, neuve.clips[0].key)
        self.assertEqual(atelier.writing_mode(projet), "rewrite")
        self.assertIn("3.0.4", " ".join(atelier.writing_notes(projet)))
        # Une section de plus, sans piste neuve : pareil.
        _rel, _data, projet = self._morceau("ANCIEN ALLONGE", "3.0.4")
        atelier.add_section(projet, "Suite", bars=8)
        self.assertEqual(atelier.writing_mode(projet), "rewrite")

    def test_ce_que_ni_retoucher_ni_completer_ne_disent_se_recrit(self):
        gestes = {
            "un son changé": lambda p: atelier.regenerate_sound(
                p, self._synthe(p)[0].uid),
            "une piste retirée": lambda p: atelier.remove_track(
                p, self._synthe(p)[0].uid),
            "un clip retiré": lambda p: atelier.remove_clip(
                p, self._synthe(p)[0].uid, self._synthe(p)[1].key),
            "une case vidée": lambda p: atelier.set_cell(
                p, 0, self._synthe(p)[0].uid, None),
            "le tempo": lambda p: setattr(p.style, "bpm", p.style.bpm + 7),
            "une section rallongée": lambda p: setattr(
                p.sections[0], "bars", p.sections[0].bars * 2),
            "la structure refaite": lambda p: setattr(
                p, "sections", atelier.default_sections(p)),
            "une rangée de plus au kit": lambda p: atelier.add_euclid(
                p, self._batterie(p)[0].uid, self._batterie(p)[1].key, 5),
            "une courbe": lambda p: atelier.set_automation(
                p, self._synthe(p)[0].uid, self._synthe(p)[1].key,
                "lpfFrequency", "montée", 10, 40),
        }
        # Ce que la raison donnée doit dire, quand plusieurs se recoupent.
        dit = {"une piste retirée": "une piste du morceau a été retirée",
               "un clip retiré": "un clip du morceau a été retiré"}
        for rang, (quoi, geste) in enumerate(gestes.items()):
            with self.subTest(geste=quoi):
                _rel, _data, projet = self._morceau("RECRIT %d" % rang)
                self.assertEqual(atelier.writing_mode(projet), "complete")
                geste(projet)
                self.assertEqual(atelier.writing_mode(projet), "rewrite")
                raisons = " | ".join(atelier.writing_notes(projet))
                self.assertTrue(raisons, "la récriture ne dit pas pourquoi")
                self.assertIn(dit.get(quoi, ""), raisons)

    def test_chaque_clip_de_kit_a_ses_rangees(self):
        """Sur la machine, un clip de kit ne porte pas une rangée par son du
        kit : « ATELIER BERLIN SCHOOL » a trente sons et des clips de
        vingt-deux rangées, jamais les mêmes. Ouvert sans rien y changer, il
        passait pour un morceau à récrire (mesuré le 25 novembre 2026)."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, "RANGEES",
                                          "c1.3.0")
        # Le clip de kit, recopié dans une seconde section…
        debut = [m.start() for m in re.finditer(rb"\t\t<instrumentClip\b",
                                                data)]
        kit = next(d for d in debut if b"<kitParams" in data[
            d:data.index(b"</instrumentClip>", d)])
        fin = data.index(b"</instrumentClip>\n", kit) \
            + len(b"</instrumentClip>\n")
        bloc = data[kit:fin]
        second = re.sub(rb'(\n\t+section=")0(")', rb"\g<1>1\g<2>", bloc,
                        count=1)
        self.assertNotEqual(second, bloc)
        # … et le premier perd la rangée d'un son que le second joue.
        joue = re.search(rb'noteDataWithSplitProb="[^"]+"\n\t+drumIndex='
                         rb'"(\d+)">', bloc)
        tete = bloc.rfind(b"\t\t\t\t<noteRow", 0, joue.start())
        queue = bloc.index(b"</noteRow>\n", joue.end()) + len(b"</noteRow>\n")
        premier = bloc[:tete] + bloc[queue:]
        fin_clips = data.index(b"\t</sessionClips>")
        data = (data[:kit] + premier + data[fin:fin_clips] + second
                + data[fin_clips:])
        self.sd.abs(rel).write_bytes(data)

        projet = self._ouvrir(rel)
        batterie = next(t for t in projet.tracks if t.is_drums)
        self.assertEqual(len(batterie.clips), 2)
        un, deux = batterie.clips
        son = next(n for n in deux.rows if n not in un.rows)
        self.assertTrue(deux.pattern.tracks.get(son))
        self.assertEqual(atelier.writing_mode(projet), "complete",
                         atelier.writing_notes(projet))
        # Un coup de plus sur cette rangée, dans le clip qui la porte…
        libre = next(c for c in range(16) if not any(
            int(s.pos) == c for s in deux.pattern.tracks[son]))
        atelier.toggle_hit(projet, batterie.uid, deux.key, son, libre)
        self.assertEqual(atelier.writing_mode(projet), "patch")
        self.assertFalse(songpatch.plan(self.sd, projet).error)
        # … mais pas dans celui qui ne l'a pas.
        atelier.toggle_hit(projet, batterie.uid, un.key, son, 0)
        self.assertEqual(atelier.writing_mode(projet), "rewrite")

    def test_une_section_placee_avant_celles_du_morceau_se_recrit(self):
        """Compléter numérote les sections neuves après celles du morceau :
        une intro posée devant ne serait pas jouée devant."""
        _rel, _data, projet = self._morceau("INTRO")
        atelier.add_section(projet, "Intro", bars=4, index=0)
        self.assertEqual(atelier.writing_mode(projet), "rewrite")

    def test_un_brouillon_d_avant_la_refonte_repart_de_ce_qu_il_porte(self):
        """Ses clips du Deluge ne se retouchaient pas : ils sont donc tels
        qu'à l'ouverture, et une retouche faite depuis se voit."""
        _rel, _data, projet = self._morceau("BROUILLON")
        del projet.__dict__["opened"]
        for piste in projet.tracks:
            for clip in piste.clips:
                del clip.__dict__["imprint"]
        repris, _meta = atelier.load_draft(atelier.dump_draft(projet))
        self.assertEqual(atelier.writing_mode(repris), "complete")
        piste, clip = self._synthe(repris)
        atelier.toggle_note(repris, piste.uid, clip.key,
                            self._hauteur_libre(clip), 0)
        self.assertEqual(atelier.writing_mode(repris), "patch")


class TestUnBrouillonDeLa110(RetoucheCase):
    """Un brouillon que la 1.1.0 a gardé d'un morceau de la carte
    (``donnees/brouillon-1.1.0.pickle``, écrit par son code).

    Elle ne lisait pas les sons du morceau : une piste portait le preset de
    la carte du même nom, ou rien. Rebâti ainsi, le morceau s'écrivait avec
    un autre kit et d'autres synthés, sans un mot (24 décembre 2026 : 30
    morceaux de la carte de l'auteur sur 57).
    """

    REL = "SONGS/TEMOIN 110.XML"

    def setUp(self):
        super().setUp()
        self.donnees = Path(__file__).resolve().parent / "donnees"
        self.sd.abs(self.REL).write_bytes(
            (self.donnees / "brouillon-1.1.0.XML").read_bytes())

    def _brouillon(self):
        projet, _meta = atelier.load_draft(
            (self.donnees / "brouillon-1.1.0.pickle").read_bytes())
        self.assertEqual(projet.song_rel, self.REL)
        return projet

    def _regler(self, projet):
        """Un cran de la console : le morceau doit être rebâti."""
        projet.mix.strip(projet.tracks[0].uid).deluge.hpf = 20
        self.assertEqual(atelier.writing_mode(projet, True), "rewrite")

    def _sons_ecrits(self, projet):
        spec = atelier.to_song_spec(projet, "ESSAI", sd=self.sd,
                                    lib=self.lib, report_mix=True)
        return [(t.kind, t.name, tuple(t.samples)) for t in spec.tracks]

    def test_le_brouillon_temoin_n_a_pas_ses_sons(self):
        projet = self._brouillon()
        self.assertTrue(projet.tracks)
        for piste in projet.tracks:
            self.assertIsNone(piste.kit if piste.is_drums else piste.preset)

    def test_il_reprend_les_sons_de_son_morceau(self):
        projet = self._brouillon()
        repris = atelier.restore_song_sounds(projet, self.sd)
        self.assertEqual(len(repris), len(projet.tracks))
        self.assertTrue(all(atelier.source_kept(t) for t in projet.tracks))
        # Rien d'autre n'a changé : il n'y a toujours rien à écrire.
        self.assertTrue(atelier.untouched(projet))

    def test_rebati_il_s_ecrit_comme_le_morceau_rouvert(self):
        projet, rouvert = self._brouillon(), self._ouvrir(self.REL)
        atelier.restore_song_sounds(projet, self.sd)
        self._regler(projet)
        self._regler(rouvert)
        self.assertEqual(self._sons_ecrits(projet),
                         self._sons_ecrits(rouvert))

    def test_il_reprend_la_reverberation_et_le_compresseur_du_morceau(self):
        projet = self._brouillon()
        data = self.sd.abs(self.REL).read_bytes()
        self.assertEqual(data.count(b'roomSize="'), 1)
        self.sd.abs(self.REL).write_bytes(re.sub(
            rb'roomSize="[^"]*"', b'roomSize="100000000"', data))
        rouvert = self._ouvrir(self.REL)
        self.assertNotEqual(projet.mix.song, rouvert.mix.song)
        atelier.restore_song_sounds(projet, self.sd)
        self.assertEqual(projet.mix.song, rouvert.mix.song)

    def test_un_son_choisi_dans_la_1_1_0_reste(self):
        """« Autre son » et « Choisir sur la carte » marchaient déjà sur une
        piste du morceau : ce choix-là n'est pas à défaire."""
        projet = self._brouillon()
        tire, choisi = [t for t in projet.tracks if t.kind == "synth"][:2]
        atelier.regenerate_sound(projet, tire.uid, seed=5)
        _options, autre = atelier._sound_for(projet.style, choisi.part, 9)
        autre.name = "UN PRESET DE LA CARTE"
        choisi.preset = autre
        gardes = (tire.preset, choisi.preset)
        repris = atelier.restore_song_sounds(projet, self.sd)
        self.assertEqual(len(repris), len(projet.tracks) - 2)
        self.assertIs(tire.preset, gardes[0])
        self.assertIs(choisi.preset, gardes[1])

    def test_le_preset_du_meme_nom_cede_la_place_au_son_du_morceau(self):
        """La 1.1.0 le prenait faute de lire le morceau ; personne ne l'a
        choisi."""
        projet = self._brouillon()
        piste = next(t for t in projet.tracks if t.kind == "synth")
        _options, piste.preset = atelier._sound_for(projet.style,
                                                    piste.part, 9)
        piste.preset.name = piste.existing["name"]
        piste.preset.path = self.sd.abs("SYNTHS/%s.XML" % piste.preset.name)
        atelier.restore_song_sounds(projet, self.sd)
        self.assertTrue(atelier.source_kept(piste))

    def test_un_kit_retire_au_hasard_reste_meme_homonyme(self):
        """« Autre son » nomme son kit ATELIER, comme celui d'un morceau
        composé dans l'atelier : le nom ne dit pas qui l'a choisi."""
        projet = self._brouillon()
        piste = next(t for t in projet.tracks if t.is_drums)
        piste.kit = atelier._build_kit(self.sd, self.lib, projet.style, 7)
        self.assertEqual(piste.kit.name, piste.existing["name"])
        garde = piste.kit
        atelier.restore_song_sounds(projet, self.sd)
        self.assertIs(piste.kit, garde)

    def test_un_son_remplace_depuis_l_ouverture_reste(self):
        """Un projet d'aujourd'hui a lu ses sons à l'ouverture : ce qui n'est
        plus le son du morceau a été choisi."""
        projet = self._ouvrir(self.REL)
        piste = next(t for t in projet.tracks if t.kind == "synth")
        nom = piste.existing["name"]
        atelier.regenerate_sound(projet, piste.uid, seed=5)
        piste.options, piste.preset.name = None, nom
        garde = piste.preset
        self.assertEqual(atelier.restore_song_sounds(projet, self.sd), [])
        self.assertIs(piste.preset, garde)

    def test_sans_son_morceau_le_plan_nomme_ce_qui_sera_remplace(self):
        projet = self._brouillon()
        self.sd.abs(self.REL).unlink()
        self.assertEqual(atelier.restore_song_sounds(projet, self.sd), [])
        # Rien à dire tant que rien ne s'écrit.
        self.assertEqual(atelier.writing_notes(projet, True), [])
        # Un autre tempo : le morceau doit être rebâti.
        projet.style.bpm += 5.0
        self.assertEqual(atelier.writing_mode(projet, True), "rewrite")
        plan = " ; ".join(atelier.writing_notes(projet, True))
        for piste in projet.tracks:
            self.assertIn(atelier.track_label(piste), plan)
        self.assertIn("introuvable", plan)

    def test_avec_ses_sons_le_plan_n_annonce_aucun_remplacement(self):
        projet = self._brouillon()
        atelier.restore_song_sounds(projet, self.sd)
        self._regler(projet)
        self.assertNotIn("introuvable",
                         " ; ".join(atelier.writing_notes(projet, True)))


class TestUnMorceauDisparuSeDitPourChaquePiste(RetoucheCase):
    """Le morceau d'un brouillon de la 1.1.0 n'est plus sur la carte : le
    plan nomme les pistes sans son, et celles qui n'ont que le preset de la
    carte du même nom, que la 1.1.0 prenait d'office."""

    def test_le_preset_du_meme_nom_aussi(self):
        from types import SimpleNamespace

        rel, _data = morceau_de_la_machine(self.sd, self.lib, "PARTI",
                                           "c1.3.0")
        projet = self._ouvrir(rel)
        piste, _clip = self._synthe(projet)
        # Comme la 1.1.0 l'aurait laissée.
        projet.opened["tracks"][piste.uid]["sound"] = False
        piste.existing["name"] = "07-Stranger"
        piste.preset = SimpleNamespace(name="07-Stranger", path="x.XML",
                                       sound=piste.preset.sound)
        projet.style.bpm += 5.0
        dites = [n for n in atelier.writing_notes(projet)
                 if "celui de la carte" in n]
        self.assertEqual(len(dites), 1, atelier.writing_notes(projet))
        self.assertIn(atelier.track_label(piste), dites[0])
        # Son vrai son retrouvé, il n'y a plus rien à dire.
        projet.opened["tracks"][piste.uid]["sound"] = True
        self.assertFalse([n for n in atelier.writing_notes(projet)
                          if "celui de la carte" in n])


class TestCompleterAvecDesRetouches(RetoucheCase):
    """Un morceau complété porte aussi ses retouches : la copie est
    retouchée d'abord, complétée ensuite, chaque étape prouvée."""

    def test_un_morceau_a_192_garde_toutes_les_conditions(self):
        """Ramenée aux tics d'un morceau à 192 par mesure, une note garde
        sa probabilité **et** son itération, et son FILL : elle jouait sinon
        à chaque tour."""
        from delugeapp.core import conditions, songwriter
        from delugeapp.core.model import Note

        une_sur_deux = conditions.iterance(2, 1)
        rangees = {60: [
            Note(pos=0, length=24, velocity=90, condition=50, lift=64),
            Note(pos=96, length=24, velocity=90, iterance=une_sur_deux),
            Note(pos=192, length=24, velocity=90, fill=conditions.FILL)]}
        ramenees, longueur = atelier._rows_for(192, rangees, songwriter.BAR)
        self.assertEqual(longueur, 192)
        self.assertEqual(
            [(n.pos, n.condition, n.iterance, n.fill)
             for n in ramenees[60]],
            [(n.pos // 2, n.condition, n.iterance, n.fill)
             for n in rangees[60]])

    def test_le_fichier_porte_la_retouche_et_les_ajouts(self):
        from delugeapp.core import songinsert

        rel, data = morceau_de_la_machine(self.sd, self.lib, "LES DEUX",
                                          "c1.3.0")
        projet = self._ouvrir(rel)
        piste, clip = self._synthe(projet)
        libre = next(n for n in range(40, 90)
                     if n not in {e.note for e in clip.events})
        atelier.toggle_note(projet, piste.uid, clip.key, libre, 0)
        neuve = atelier.add_track(projet, "midi", "Basse", channel=6)
        refrain = atelier.add_section(projet, "Refrain", bars=8)
        self.assertEqual(refrain.cells[piste.uid], clip.key)
        refrain.cells[neuve.uid] = neuve.clips[0].key
        self.assertEqual(atelier.writing_mode(projet), "complete")

        plan, _remarques = atelier.insertion_plan(projet, self.sd, self.lib)
        self.assertFalse(plan.error, plan.error)
        self.assertIn(atelier.track_label(piste), plan.text())
        ecrit = songinsert.write_insert(self.sd, plan, apply=True)
        self.assertTrue(ecrit.applied, ecrit.error)
        self.assertEqual(self.sd.abs(rel).read_bytes(), data,
                         "l'original a changé")
        avant = Song.load(self.sd.abs(rel))
        apres = Song.load(self.sd.abs(plan.rel))
        pas = apres.ticks_per_bar // 16
        # La retouche, dans le clip d'origine…
        self.assertIn(libre, _notes(apres, clip.existing))
        self.assertNotIn(libre, _notes(avant, clip.existing))
        # … et dans sa copie, que la section neuve joue.
        nom = avant.clips[clip.existing].preset_name
        copies = [rang for rang in range(len(avant.clips), len(apres.clips))
                  if apres.clips[rang].preset_name == nom]
        self.assertEqual(len(copies), 1)
        self.assertEqual(_notes(apres, copies[0]),
                         _notes(apres, clip.existing),
                         "la copie du clip n'a pas la retouche")
        self.assertEqual(_notes(apres, copies[0])[libre][0][:2],
                         (0, 2 * pas))
        # Les ajouts.
        self.assertIn("midi", {c.kind for c in apres.clips})
        self.assertGreater(len(apres.clips), len(avant.clips))
        # Tout ce qui n'est ni retouché ni ajouté est resté, octet pour
        # octet : les lignes de l'original se retrouvent dans le neuf.
        neuf = self.sd.abs(plan.rel).read_bytes()
        a, b = data.split(b"\n"), neuf.split(b"\n")
        perdues = [ligne for nature, i1, i2, _j1, _j2
                   in difflib.SequenceMatcher(None, a, b, autojunk=False)
                   .get_opcodes() if nature in ("replace", "delete")
                   for ligne in a[i1:i2]]
        for ligne in perdues:
            self.assertTrue(ligne.strip().startswith(
                (b"<noteRow", b'y="', b"noteDataWithSplitProb", b"<section ")),
                ligne[:90])


if __name__ == "__main__":
    unittest.main()
