# -*- coding: utf-8 -*-
"""Aides partagées entre les fichiers de tests de l'atelier.

Pas un module de tests (son nom ne commence pas par ``test_``) : chaque
fichier l'importe par son nom, le dossier ``tests/`` ajouté au chemin, quelle
que soit la façon dont la suite est lancée.
"""

from __future__ import annotations

import re
import tempfile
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

from delugeapp.core import (atelier, db, scan, sdcard,       # noqa: E402
                            songwriter, wav)
from delugeapp.core.model import decode_notes, encode_notes  # noqa: E402


def _carte(racine: Path, avec_sons: bool = True) -> sdcard.SDCard:
    """Une carte jetable ; avec des échantillons de batterie, de quoi bâtir
    un kit."""
    for sous in ("SONGS", "SYNTHS", "KITS", "SAMPLES"):
        (racine / sous).mkdir(parents=True, exist_ok=True)
    if avec_sons:
        t = np.linspace(0, 0.3, 13230, endpoint=False, dtype=np.float32)
        for i, role in enumerate(("Kick", "Snare", "HatC", "HatO", "Clap",
                                  "Rim", "Crash", "Shaker", "Ride",
                                  "Cowbell", "TomL", "TomM", "TomH")):
            dossier = racine / "SAMPLES" / "DRUMS" / role
            dossier.mkdir(parents=True, exist_ok=True)
            signal = (0.5 * np.sin(2 * np.pi * (60 + 40 * i) * t)
                      * np.exp(-t * 6)).astype(np.float32)
            wav.write(dossier / f"909 {role}.wav", signal, 44100)
    return sdcard.SDCard(racine)


class CarteCase(unittest.TestCase):
    """Une carte jetable indexée, pour les kits."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "carte"
        self.sd = _carte(self.root)
        self.lib = db.Library(Path(self._tmp.name) / "i.db")
        scan.scan_card(self.sd, self.lib, compute_hash=False)

    def tearDown(self):
        self.lib.close()
        self._tmp.cleanup()


# --------------------------------------------------------------------------- #
# Un morceau comme la machine l'écrit
# --------------------------------------------------------------------------- #

#: Balise et largeur des notes selon le firmware qui a enregistré le morceau
#: — mesuré sur la carte de l'utilisateur le 25 novembre 2026 : ses 40
#: morceaux 3.0.4 sont en ``noteData``, ses 11 c1.2.1 en ``noteDataWithLift``,
#: ses 5 c1.3.0 en ``noteDataWithSplitProb``.
NOTES_DE = {"3.0.4": ("noteData", 20),
            "c1.2.1": ("noteDataWithLift", 22),
            "c1.3.0": ("noteDataWithSplitProb", 28)}

_RANGEE_SUR_UNE_LIGNE = re.compile(
    rb'(?P<marge>\t+)<noteRow y="(?P<y>-?\d+)"'
    rb'(?: (?P<balise>\w+)="(?P<notes>[^"]*)")? />')
_RANGEE_DE_KIT_SUR_UNE_LIGNE = re.compile(
    rb'(?P<marge>\t+)<noteRow colourOffset="(?P<couleur>-?\d+)" '
    rb'drumIndex="(?P<son>\d+)">')


def a_la_machine(data: bytes, version: str) -> bytes:
    """Un morceau écrit par l'application, remis **à la manière de la
    machine** : il se déclare du firmware ``version``, range ses notes dans
    la balise de ce firmware, et écrit chaque rangée — de synthé comme de
    kit — sur plusieurs lignes, un attribut par ligne."""
    balise, largeur = NOTES_DE[version]

    def notes(match):
        lues = decode_notes(match.group(1).decode("ascii"), width=22)
        return ('%s="%s"' % (balise, encode_notes(lues, width=largeur))
                ).encode("ascii")

    def rangee(match):
        marge = match.group("marge")
        lignes = [marge + b"<noteRow",
                  marge + b'\ty="' + match.group("y") + b'"']
        if match.group("balise"):
            lignes.append(marge + b"\t" + match.group("balise") + b'="'
                          + match.group("notes") + b'"')
        return b"\n".join(lignes) + b" />"

    def rangee_de_kit(match):
        marge = match.group("marge")
        return (marge + b"<noteRow\n" + marge + b'\tcolourOffset="'
                + match.group("couleur") + b'"\n' + marge + b'\tdrumIndex="'
                + match.group("son") + b'">')

    data = re.sub(rb'noteDataWithLift="([^"]*)"', notes, data)
    data = _RANGEE_SUR_UNE_LIGNE.sub(rangee, data)
    data = _RANGEE_DE_KIT_SUR_UNE_LIGNE.sub(rangee_de_kit, data)
    return data.replace(b'firmwareVersion="c1.2.1"',
                        b'firmwareVersion="%s"' % version.encode("ascii"), 1)


def morceau_de_la_machine(sd, lib, nom: str = "ORIGINE",
                          version: str = "c1.3.0", genre: str = "house",
                          graine: int = 2, machine: bool = True
                          ) -> tuple[str, bytes]:
    """Écrit sur la carte jetable une boucle de quatre mesures — batterie,
    basse, accords… — telle que la machine l'aurait enregistrée sous le
    firmware ``version`` ; rend ``(chemin, octets)``. Sans ``machine``, le
    morceau reste tel que l'application l'écrit (c1.2.1, une rangée de
    synthé par ligne)."""
    projet = atelier.new_project(atelier.Style(genre=genre, seed=graine),
                                 sd=sd, lib=lib, structure=False)
    projet.sections = [atelier.AtelierSection(
        name="Boucle", bars=4, cells={t.uid: "A" for t in projet.tracks})]
    spec = atelier.to_song_spec(projet, nom, sd=sd, lib=lib)
    ecrit = songwriter.write_song(sd, spec, apply=True)
    chemin = sd.abs(ecrit.rel)
    data = chemin.read_bytes()
    if machine:
        data = a_la_machine(data, version)
        chemin.write_bytes(data)
    return ecrit.rel, data
