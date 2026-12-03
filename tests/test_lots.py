# -*- coding: utf-8 -*-
"""Tests des opérations par lots (:mod:`delugeapp.core.batch`) : régler d'un
coup le volume de presets, de kits, des pistes de morceaux.

* la loi du volume de la machine — le cran, les décibels ;
* le relevé : où le volume est écrit dans chaque fichier, à l'octet près, et
  ce qui n'en est pas un ;
* le plan, pur calcul ;
* l'écriture — seuls les octets du volume changent, l'original est gardé
  hors de la carte — et l'annulation, octet pour octet.

Les textes d'essai ont la forme des fichiers de sa carte (mesurée le
28 novembre 2026 sur sa copie : presets en attributs et en éléments, kits,
morceaux 3.0.4 et c1.3.0). Sans carte réelle ni Qt.

    python -m unittest tests.test_lots -v
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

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

from delugeapp.core import batch, cardsync, render, sdcard   # noqa: E402
from delugeapp.core.model import Kit, Song, SynthPreset      # noqa: E402

import sys as _sys                                           # noqa: E402

_DOSSIER = str(Path(__file__).resolve().parent)
if _DOSSIER not in _sys.path:
    _sys.path.insert(0, _DOSSIER)
from aides_atelier import CarteCase, morceau_de_la_machine   # noqa: E402

MAXI, MINI = 2 ** 31 - 1, -2 ** 31

# --------------------------------------------------------------------------- #
# Des fichiers à la forme de ceux de la carte
# --------------------------------------------------------------------------- #

#: Un preset comme la machine les écrit depuis la 3.0 : un attribut par
#: ligne. Son volume est au cran 40 ; « volume » revient ailleurs — un
#: oscillateur, le bruit, la destination d'un câble — et n'y est pas le sien.
PRESET_ATTR = b"""<?xml version="1.0" encoding="UTF-8"?>
<sound
\tfirmwareVersion="3.1.5"
\tearliestCompatibleFirmware="3.1.0-beta"
\tpolyphonic="legato"
\tvoicePriority="1"
\tmode="subtractive"
\tlpfMode="24dB"
\tmodFXType="none">
\t<osc1
\t\ttype="saw"
\t\ttranspose="-24"
\t\tcents="0"
\t\tretrigPhase="-1" />
\t<defaultParams
\t\tarpeggiatorGate="0x00000000"
\t\toscAVolume="0x7FFFFFFF"
\t\tnoiseVolume="0x80000000"
\t\tvolume="0x4CCCCCCC"
\t\tpan="0x00000000"
\t\tlpfFrequency="0x8E000000">
\t\t<envelope1
\t\t\tattack="0x80000000"
\t\t\tdecay="0xE6666654"
\t\t\tsustain="0x7FFFFFFF"
\t\t\trelease="0x80000000" />
\t\t<patchCables>
\t\t\t<patchCable
\t\t\t\tsource="velocity"
\t\t\t\tdestination="volume"
\t\t\t\tamount="0x3FFFFFE8" />
\t\t</patchCables>
\t</defaultParams>
</sound>
"""

#: Un preset d'avant la 3.0 : tout en éléments, sans version. Cran 40,6.
PRESET_ELEM = b"""<?xml version="1.0" encoding="UTF-8"?>
<sound>
\t<osc1>
\t\t<type>saw</type>
\t\t<transpose>0</transpose>
\t</osc1>
\t<defaultParams>
\t\t<oscAVolume>0x7FFFFFFF</oscAVolume>
\t\t<noiseVolume>0x80000000</noiseVolume>
\t\t<volume>0x50000000</volume>
\t\t<pan>0x00000000</pan>
\t\t<patchCables>
\t\t\t<patchCable>
\t\t\t\t<source>velocity</source>
\t\t\t\t<destination>volume</destination>
\t\t\t\t<amount>0x3FFFFFE8</amount>
\t\t\t</patchCable>
\t\t</patchCables>
\t</defaultParams>
</sound>
"""

#: Un kit en éléments : son volume (cran 35,4), et celui de chaque rangée.
KIT_ELEM = b"""<?xml version="1.0" encoding="UTF-8"?>
<kit>
\t<lpfMode>24dB</lpfMode>
\t<defaultParams>
\t\t<reverbAmount>0x80000000</reverbAmount>
\t\t<volume>0x3504F334</volume>
\t\t<pan>0x00000000</pan>
\t</defaultParams>
\t<soundSources>
\t\t<sound>
\t\t\t<name>KICK</name>
\t\t\t<defaultParams>
\t\t\t\t<noiseVolume>0x80000000</noiseVolume>
\t\t\t\t<volume>0x50000000</volume>
\t\t\t</defaultParams>
\t\t</sound>
\t\t<sound>
\t\t\t<name>SNARE</name>
\t\t\t<defaultParams>
\t\t\t\t<volume>0x40000000</volume>
\t\t\t</defaultParams>
\t\t</sound>
\t</soundSources>
</kit>
"""

#: Un kit en attributs, comme l'application et la machine d'aujourd'hui les
#: écrivent : les rangées d'abord.
KIT_ATTR = b"""<?xml version="1.0" encoding="UTF-8"?>
<kit
\tfirmwareVersion="c1.2.1"
\tlpfMode="24dB">
\t<soundSources>
\t\t<sound
\t\t\tname="KICK"
\t\t\tmode="subtractive">
\t\t\t<defaultParams
\t\t\t\tnoiseVolume="0x80000000"
\t\t\t\tvolume="0x428F5C28"
\t\t\t\tpan="0x00000000" />
\t\t</sound>
\t</soundSources>
\t<defaultParams
\t\treverbAmount="0x80000000"
\t\tvolume="0x30000000"
\t\tpan="0x00000000" />
</kit>
"""

#: Un morceau : une basse sur deux clips (un de session, un d'arrangement),
#: un kit ; le volume du morceau, celui d'une rangée du kit et le « volume »
#: du compresseur de la réverbération, qui ne sont pas des volumes de piste.
MORCEAU = b"""<?xml version="1.0" encoding="UTF-8"?>
<song
\tfirmwareVersion="3.0.4"
\tearliestCompatibleFirmware="3.0.0">
\t<reverb
\t\troomSize="774763251"
\t\tpan="0">
\t\t<compressor
\t\t\tattack="327244"
\t\t\trelease="936"
\t\t\tvolume="-601295438"
\t\t\tshape="-601295438"
\t\t\tsyncLevel="6" />
\t</reverb>
\t<songParams
\t\treverbAmount="0x80000000"
\t\tvolume="0x33333333"
\t\tpan="0x00000000" />
\t<instruments>
\t\t<sound
\t\t\tpresetName="BASSE"
\t\t\tpolyphonic="poly" />
\t\t<kit
\t\t\tpresetName="KIT 909">
\t\t\t<soundSources>
\t\t\t\t<sound
\t\t\t\t\tname="KICK" />
\t\t\t</soundSources>
\t\t</kit>
\t</instruments>
\t<sessionClips>
\t\t<instrumentClip
\t\t\tinstrumentPresetName="BASSE"
\t\t\tlength="192">
\t\t\t<soundParams
\t\t\t\toscAVolume="0x7FFFFFFF"
\t\t\t\tvolume="0x3E000000"
\t\t\t\tpan="0x00000000" />
\t\t</instrumentClip>
\t\t<instrumentClip
\t\t\tinstrumentPresetName="KIT 909"
\t\t\tlength="192">
\t\t\t<kitParams
\t\t\t\treverbAmount="0x80000000"
\t\t\t\tvolume="0x3504F334"
\t\t\t\tpan="0x00000000" />
\t\t\t<noteRows>
\t\t\t\t<noteRow
\t\t\t\t\tdrumIndex="0">
\t\t\t\t\t<soundParams
\t\t\t\t\t\tvolume="0x50000000"
\t\t\t\t\t\tpan="0x00000000" />
\t\t\t\t</noteRow>
\t\t\t</noteRows>
\t\t</instrumentClip>
\t</sessionClips>
\t<arrangementOnlyTracks>
\t\t<instrumentClip
\t\t\tinstrumentPresetName="BASSE"
\t\t\tlength="192">
\t\t\t<soundParams
\t\t\t\tvolume="0x4CCCCCCC" />
\t\t</instrumentClip>
\t</arrangementOnlyTracks>
</song>
"""


def _valeurs(data: bytes, spots) -> list[bytes]:
    return [data[s.start:s.end] for s in spots]


def _lecture(data: bytes, kind: str, rel: str = "X.XML") -> "batch.Reading":
    spots, left = batch.read_spots(data, kind)
    return batch.Reading(rel=rel, size=len(data), mtime_ns=0,
                         digest=hashlib.sha1(data).hexdigest(), spots=spots,
                         left=left)


# --------------------------------------------------------------------------- #
# La loi
# --------------------------------------------------------------------------- #

class TestLaLoiDuVolume(unittest.TestCase):
    """Le volume de la machine va de 0 à 50, et le niveau suit
    ``(cran / 25)²`` (``getFinalParameterValueVolume``)."""

    def test_le_cran_va_de_0_a_50(self):
        self.assertEqual(batch.level_of(MINI), 0.0)
        self.assertAlmostEqual(batch.level_of(0), 25.0)
        self.assertAlmostEqual(batch.level_of(MAXI), 50.0, places=6)
        self.assertAlmostEqual(batch.level_of(0x4CCCCCCC), 40.0, places=6)
        self.assertEqual(batch.raw_of(0.0), MINI)
        self.assertEqual(batch.raw_of(25.0), 0)
        self.assertEqual(batch.raw_of(50.0), MAXI)
        # Hors de l'échelle, la valeur bute : elle ne fait pas le tour.
        self.assertEqual(batch.raw_of(80.0), MAXI)
        self.assertEqual(batch.raw_of(-3.0), MINI)

    def test_moins_six_decibels_sur_40_donne_28_3(self):
        apres = batch.shifted(batch.raw_of(40.0), -6.0)
        self.assertAlmostEqual(batch.level_of(apres), 40.0 * 10 ** (-6 / 40),
                               places=5)
        self.assertAlmostEqual(batch.level_of(apres), 28.3, places=1)

    def test_douze_decibels_doublent_ou_divisent_le_cran(self):
        # 40 dB par décade : 12 dB font ×1,995 sur le cran.
        plus = batch.level_of(batch.shifted(batch.raw_of(20.0), 12.0))
        moins = batch.level_of(batch.shifted(batch.raw_of(20.0), -12.0))
        self.assertAlmostEqual(plus / 20.0, 1.995, places=3)
        self.assertAlmostEqual(20.0 / moins, 1.995, places=3)

    def test_le_decalage_bute_a_50(self):
        self.assertEqual(batch.shifted(batch.raw_of(40.0), 12.0), MAXI)
        self.assertEqual(batch.shifted(MAXI, 0.5), MAXI)

    def test_un_volume_nul_reste_nul(self):
        """Un son muet ne se décale pas : zéro fois quoi que ce soit."""
        self.assertEqual(batch.shifted(MINI, 12.0), MINI)
        self.assertEqual(batch.shifted(MINI, -12.0), MINI)

    def test_zero_decibel_ne_change_rien(self):
        for brut in (MINI, -123456789, 0, 0x3504F334, 0x4CCCCCCC, MAXI):
            self.assertEqual(batch.shifted(brut, 0.0), brut)

    def test_un_aller_retour_revient_au_cran_pres(self):
        for cran in (5.0, 13.28, 25.0, 35.36, 40.0, 49.0):
            brut = batch.raw_of(cran)
            retour = batch.shifted(batch.shifted(brut, -7.5), 7.5)
            self.assertAlmostEqual(batch.level_of(retour), cran, places=5)

    def test_la_loi_est_celle_du_calcul_de_l_ecoute(self):
        """Trois décibels demandés font trois décibels entendus : l'écoute
        refait le calcul du firmware, et le volume d'un preset s'y applique
        après ses effets."""
        def niveau(brut: int) -> float:
            preset = SynthPreset.new("LOT")
            preset.sound.set_param("volume", brut)
            audio = render.render_sound(preset.sound, 48, 1.0, 22050)
            return 20.0 * np.log10(float(np.sqrt(np.mean(audio ** 2))))

        depart = batch.raw_of(30.0)
        avant = niveau(depart)
        self.assertAlmostEqual(niveau(batch.shifted(depart, -3.0)) - avant,
                               -3.0, delta=0.05)
        self.assertAlmostEqual(niveau(batch.shifted(depart, 4.5)) - avant,
                               4.5, delta=0.05)


# --------------------------------------------------------------------------- #
# Le relevé
# --------------------------------------------------------------------------- #

class TestLeReleve(unittest.TestCase):
    """Où le volume est écrit — et ce qui n'est pas lui."""

    def test_un_preset_en_attributs(self):
        spots, left = batch.read_spots(PRESET_ATTR, "synth")
        self.assertEqual(_valeurs(PRESET_ATTR, spots), [b"0x4CCCCCCC"])
        self.assertEqual(left, [])
        (spot,) = spots
        self.assertEqual((spot.role, spot.owner), ("synth", ""))
        self.assertEqual(spot.raw, 0x4CCCCCCC)
        # La place est celle de la valeur, entre ses guillemets.
        self.assertEqual(PRESET_ATTR[spot.start - 8:spot.start], b'volume="')
        self.assertEqual(PRESET_ATTR[spot.end:spot.end + 1], b'"')

    def test_un_preset_en_elements(self):
        spots, left = batch.read_spots(PRESET_ELEM, "synth")
        self.assertEqual(_valeurs(PRESET_ELEM, spots), [b"0x50000000"])
        self.assertEqual(left, [])
        (spot,) = spots
        self.assertEqual(PRESET_ELEM[spot.start - 8:spot.start], b"<volume>")
        self.assertEqual(PRESET_ELEM[spot.end:spot.end + 9], b"</volume>")

    def test_un_kit_son_volume_pas_ses_rangees(self):
        for data, attendu in ((KIT_ELEM, b"0x3504F334"),
                              (KIT_ATTR, b"0x30000000")):
            with self.subTest(valeur=attendu):
                spots, left = batch.read_spots(data, "kit")
                self.assertEqual(_valeurs(data, spots), [attendu])
                self.assertEqual(spots[0].role, "kit")
                self.assertEqual(left, [])

    def test_une_valeur_sous_le_milieu(self):
        """Sous le cran 25, la valeur s'écrit en complément à deux
        (``0xA0000000`` : cran 6,25)."""
        data = PRESET_ATTR.replace(b"0x4CCCCCCC", b"0xA0000000")
        (spot,), _left = batch.read_spots(data, "synth")
        self.assertEqual(spot.raw, 0xA0000000 - 2 ** 32)
        self.assertAlmostEqual(batch.level_of(spot.raw), 6.25, places=4)

    def test_le_volume_d_un_groupe_imbrique_n_est_pas_le_sien(self):
        """Le volume d'un porteur est son attribut ou son enfant direct :
        pas celui d'un groupe qu'il contient."""
        data = PRESET_ELEM.replace(
            b"\t\t<oscAVolume>",
            b"\t\t<compressor>\n\t\t\t<volume>-21474836</volume>\n"
            b"\t\t</compressor>\n\t\t<oscAVolume>")
        self.assertIn(b"<volume>-21474836</volume>", data)
        spots, left = batch.read_spots(data, "synth")
        self.assertEqual(_valeurs(data, spots), [b"0x50000000"])
        self.assertEqual(left, [])
        # Ni celui d'un voisin : seul <defaultParams> porte le volume du son.
        voisin = PRESET_ELEM.replace(
            b"\t<defaultParams>",
            b"\t<compressor>\n\t\t<volume>-21474836</volume>\n"
            b"\t</compressor>\n\t<defaultParams>")
        self.assertIn(b"</compressor>\n\t<defaultParams>", voisin)
        spots, left = batch.read_spots(voisin, "synth")
        self.assertEqual(_valeurs(voisin, spots), [b"0x50000000"])
        self.assertEqual(left, [])

    def test_un_morceau_pris_pour_un_preset_n_a_pas_de_volume(self):
        """Un lot de presets ou de kits ne touche jamais un morceau, et cela
        tient au fichier, pas à l'étiquette du lot : relevé comme un preset
        ou comme un kit, un
        morceau ne donne aucun volume — le son d'un preset, le kit d'un
        kit, est la **racine** de son fichier."""
        for nature in ("synth", "kit"):
            with self.subTest(nature=nature):
                spots, left = batch.read_spots(MORCEAU, nature)
                self.assertEqual(spots, [])
                self.assertEqual(left, [batch.NO_VOLUME])
        morceau = (b'<?xml version="1.0"?>\n<song>\n<instruments>\n'
                   b'<sound presetName="X">\n'
                   b'<defaultParams volume="0x4CCCCCCC" />\n</sound>\n'
                   b'<kit presetName="K">\n'
                   b'<defaultParams volume="0x3504F334" />\n</kit>\n'
                   b'</instruments>\n</song>\n')
        self.assertEqual(batch.read_spots(morceau, "synth")[0], [])
        self.assertEqual(batch.read_spots(morceau, "kit")[0], [])
        self.assertEqual(len(batch.read_spots(morceau, "song")[0]), 2)

    def test_un_porteur_sans_volume_ne_prend_pas_celui_du_voisin(self):
        """L'attribut se cherche dans la balise du porteur, pas plus loin :
        un clip dont les réglages n'ont pas de volume ne reçoit pas celui du
        clip suivant."""
        data = MORCEAU.replace(b'\t\t\t\tvolume="0x3E000000"\n', b"")
        self.assertNotIn(b"0x3E000000", data)
        spots, left = batch.read_spots(data, "song")
        self.assertEqual(
            [(s.role, data[s.start:s.end]) for s in spots],
            [("kit", b"0x3504F334"), ("synth", b"0x4CCCCCCC")])
        self.assertEqual(left, [])

    def test_un_morceau_ses_clips_de_synthe_et_de_kit(self):
        spots, left = batch.read_spots(MORCEAU, "song")
        self.assertEqual(
            [(s.role, s.owner, MORCEAU[s.start:s.end]) for s in spots],
            [("synth", "BASSE", b"0x3E000000"),
             ("kit", "KIT 909", b"0x3504F334"),
             ("synth", "BASSE", b"0x4CCCCCCC")])
        self.assertEqual(left, [])

    def test_un_morceau_ni_ses_rangees_ni_son_volume_ni_sa_reverberation(
            self):
        spots, _left = batch.read_spots(MORCEAU, "song")
        valeurs = _valeurs(MORCEAU, spots)
        self.assertNotIn(b"0x50000000", valeurs, "une rangée du kit")
        self.assertNotIn(b"0x33333333", valeurs, "le volume du morceau")
        self.assertNotIn(b"-601295438", valeurs,
                         "le compresseur de la réverbération")
        self.assertEqual(len(spots), 3)

    def test_un_instrument_sans_clip(self):
        """Un instrument qu'aucun clip ne joue garde ses réglages chez lui
        (``Sound::writeToFile`` : ``if (paramManager)``) : le lot le prend,
        sans toucher aux rangées de son kit."""
        data = MORCEAU.replace(
            b'\t\t<sound\n\t\t\tpresetName="BASSE"\n\t\t\tpolyphonic="poly" />',
            b'\t\t<sound\n\t\t\tpresetName="NAPPE"\n\t\t\tpolyphonic="poly">\n'
            b'\t\t\t<defaultParams\n\t\t\t\tvolume="0x20000000" />\n'
            b'\t\t</sound>').replace(
            b'\t\t\t\t<sound\n\t\t\t\t\tname="KICK" />\n\t\t\t</soundSources>',
            b'\t\t\t\t<sound\n\t\t\t\t\tname="KICK">\n'
            b'\t\t\t\t\t<defaultParams\n\t\t\t\t\t\tvolume="0x55555555" />\n'
            b'\t\t\t\t</sound>\n\t\t\t</soundSources>\n'
            b'\t\t\t<defaultParams\n\t\t\t\tvolume="0x2AAAAAAA" />')
        self.assertIn(b"0x20000000", data)
        self.assertIn(b"0x2AAAAAAA", data)
        spots, _left = batch.read_spots(data, "song")
        trouves = {(s.role, s.owner, data[s.start:s.end]) for s in spots}
        self.assertIn(("synth", "NAPPE", b"0x20000000"), trouves)
        self.assertIn(("kit", "KIT 909", b"0x2AAAAAAA"), trouves)
        self.assertNotIn(b"0x55555555", {v for _r, _o, v in trouves})
        self.assertEqual(len(spots), 5)

    def test_une_courbe_est_laissee(self):
        """Un volume automatisé s'écrit en courbe — la valeur, puis ses
        nœuds : il n'est pas décalé, et c'est dit."""
        courbe = b"0x3E000000" + b"3E00000000000000" * 3
        data = MORCEAU.replace(b'volume="0x3E000000"',
                               b'volume="' + courbe + b'"')
        spots, left = batch.read_spots(data, "song")
        self.assertEqual(len(spots), 2)
        self.assertNotIn(courbe, _valeurs(data, spots))
        self.assertEqual(left, [batch.AUTOMATED])
        # Deux clips automatisés : la raison ne se dit qu'une fois.
        deux = data.replace(b'volume="0x4CCCCCCC"',
                            b'volume="' + courbe + b'"')
        spots, left = batch.read_spots(deux, "song")
        self.assertEqual([s.role for s in spots], ["kit"])
        self.assertEqual(left, [batch.AUTOMATED])

    def test_une_valeur_d_une_autre_forme_est_laissee(self):
        data = PRESET_ATTR.replace(b'volume="0x4CCCCCCC"',
                                   b'volume="1288490188"')
        spots, left = batch.read_spots(data, "synth")
        self.assertEqual(spots, [])
        self.assertEqual(left, [batch.ODD_VALUE])

    def test_des_octets_qui_ne_sont_pas_de_l_utf8(self):
        """Quatre fichiers de sa carte ne sont pas de l'UTF-8 valide : le
        relevé travaille sur les octets, et trouve la même place."""
        data = PRESET_ATTR.replace(b'\tmode="subtractive"',
                                   b'\tname="Caf\xe9"\n\tmode="subtractive"')
        with self.assertRaises(UnicodeDecodeError):
            data.decode("utf-8")
        spots, left = batch.read_spots(data, "synth")
        self.assertEqual(_valeurs(data, spots), [b"0x4CCCCCCC"])
        self.assertEqual(left, [])

    def test_un_fichier_sans_volume(self):
        spots, left = batch.read_spots(
            b'<?xml version="1.0" encoding="UTF-8"?>\n<sound\n\tmode="fm" />\n',
            "synth")
        self.assertEqual((spots, left), ([], [batch.NO_VOLUME]))
        self.assertEqual(batch.read_spots(b"", "kit"),
                         ([], [batch.NO_VOLUME]))
        # Un élément <volume /> vide n'a pas de valeur.
        vide = PRESET_ELEM.replace(b"<volume>0x50000000</volume>",
                                   b"<volume />")
        self.assertEqual(batch.read_spots(vide, "synth"),
                         ([], [batch.NO_VOLUME]))

    def test_un_porteur_sans_parent_n_est_a_personne(self):
        """Des réglages posés à la racine d'un fichier ne sont ceux de
        rien : le relevé ne prend pas le dernier élément du fichier pour
        leur parent."""
        orphelin = (b'<defaultParams\n\tvolume="0x40000000" />\n'
                    b'<sound\n\tmode="subtractive" />\n')
        self.assertEqual(batch.read_spots(orphelin, "synth"),
                         ([], [batch.NO_VOLUME]))
        # Un preset lu comme un morceau : son <sound> n'est pas dans
        # <instruments>, même si le fichier finit par un tel élément.
        faux = PRESET_ATTR + b"<instruments />\n"
        self.assertEqual(batch.read_spots(faux, "song"),
                         ([], [batch.NO_VOLUME]))

    def test_une_nature_inconnue_est_refusee(self):
        with self.assertRaises(ValueError):
            batch.read_spots(PRESET_ATTR, "sample")


class TestLeReleveDeLaCarte(CarteCase):
    """Le relevé lit les fichiers de la carte, une fois chacun."""

    def _poser(self, rel: str, data: bytes) -> Path:
        chemin = self.sd.abs(rel)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_bytes(data)
        return chemin

    def test_il_dit_la_taille_la_date_et_l_empreinte(self):
        chemin = self._poser("SYNTHS/A.XML", PRESET_ATTR)
        (lu,) = batch.survey(self.sd, "synth", ["SYNTHS/A.XML"])
        self.assertEqual(lu.rel, "SYNTHS/A.XML")
        self.assertEqual(lu.size, len(PRESET_ATTR))
        self.assertEqual(lu.mtime_ns, chemin.stat().st_mtime_ns)
        self.assertEqual(lu.digest, hashlib.sha1(PRESET_ATTR).hexdigest())
        self.assertEqual(lu.error, "")
        self.assertEqual(len(lu.spots), 1)

    def test_un_fichier_absent_ou_vide(self):
        self._poser("SYNTHS/VIDE.XML", b"")
        absent, vide = batch.survey(
            self.sd, "synth", ["SYNTHS/ABSENT.XML", "SYNTHS/VIDE.XML"])
        self.assertTrue(absent.error)
        self.assertEqual(absent.spots, [])
        self.assertEqual(vide.error, "")
        self.assertEqual((vide.spots, vide.left), ([], [batch.NO_VOLUME]))

    def test_il_avance_et_s_arrete_quand_on_le_lui_dit(self):
        for nom in "ABC":
            self._poser("SYNTHS/%s.XML" % nom, PRESET_ATTR)
        rels = ["SYNTHS/%s.XML" % nom for nom in "ABC"]
        vus = []
        batch.survey(self.sd, "synth", rels,
                     progress=lambda fait, total, nom: vus.append(
                         (fait, total, nom)))
        self.assertEqual([v[:2] for v in vus], [(1, 3), (2, 3), (3, 3)])
        self.assertEqual(vus[0][2], "A.XML")
        lus = batch.survey(self.sd, "synth", rels,
                           should_stop=lambda: True)
        self.assertEqual(lus, [])

    def test_un_morceau_ecrit_par_l_application(self):
        """Batterie, basse, accords : chaque clip a son volume, et le lot
        les trouve à la place où le modèle les lit."""
        for version in ("c1.3.0", "3.0.4"):
            with self.subTest(version=version):
                rel, data = morceau_de_la_machine(
                    self.sd, self.lib, "LOT %s" % version.replace(".", ""),
                    version=version)
                (lu,) = batch.survey(self.sd, "song", [rel])
                self.assertEqual(lu.error, "")
                roles = [s.role for s in lu.spots]
                morceau = Song.load(self.sd.abs(rel))
                clips = morceau.clips + morceau.arrangement_clips
                kits = sum(1 for c in clips if c.kind == "kit")
                synthes = sum(1 for c in clips if c.kind == "sound")
                self.assertEqual((roles.count("kit"), roles.count("synth")),
                                 (kits, synthes))
                self.assertGreaterEqual(kits, 1)
                self.assertGreaterEqual(synthes, 2)
                for spot in lu.spots:
                    self.assertRegex(data[spot.start:spot.end],
                                     rb"^0x[0-9A-F]{8}$")
                    self.assertTrue(spot.owner)


# --------------------------------------------------------------------------- #
# Le plan
# --------------------------------------------------------------------------- #

class TestLePlan(unittest.TestCase):
    """Le plan est un calcul : rien n'est lu, rien n'est écrit."""

    def test_un_decalage(self):
        lus = [_lecture(PRESET_ATTR, "synth", "SYNTHS/A.XML"),
               _lecture(PRESET_ELEM, "synth", "SYNTHS/B.XML")]
        plan = batch.plan("synth", lus,
                          {"synth": batch.Setting(shift=-6.0)})
        self.assertEqual([i.state for i in plan.items], ["change", "change"])
        self.assertEqual(plan.changed(), plan.items)
        (premier,) = plan.items[0].changes
        self.assertEqual(premier.after, batch.shifted(0x4CCCCCCC, -6.0))
        self.assertFalse(premier.capped)
        self.assertEqual(plan.items[0].notes, [])
        self.assertEqual(plan.counts(), {"change": 2, "same": 0, "left": 0,
                                         "capped": 0})

    def test_un_meme_cran(self):
        lus = [_lecture(PRESET_ATTR, "synth"), _lecture(PRESET_ELEM, "synth")]
        plan = batch.plan("synth", lus, {"synth": batch.Setting(level=25.0)})
        self.assertEqual([c.after for i in plan.items for c in i.changes],
                         [0, 0])
        # Le cran l'emporte sur un décalage donné avec lui.
        autre = batch.plan("synth", lus, {"synth": batch.Setting(
            shift=-6.0, level=25.0)})
        self.assertEqual([c.after for i in autre.items for c in i.changes],
                         [0, 0])

    def test_les_pistes_de_kit_ont_leur_reglage(self):
        lu = _lecture(MORCEAU, "song")
        plan = batch.plan("song", [lu], {"synth": batch.Setting(shift=-3.0),
                                         "kit": batch.Setting(shift=2.0)})
        (item,) = plan.items
        self.assertEqual(
            [(c.spot.role, c.after) for c in item.changes],
            [("synth", batch.shifted(0x3E000000, -3.0)),
             ("kit", batch.shifted(0x3504F334, 2.0)),
             ("synth", batch.shifted(0x4CCCCCCC, -3.0))])
        # Un seul réglage : les autres pistes ne bougent pas.
        seul = batch.plan("song", [lu], {"kit": batch.Setting(shift=2.0)})
        self.assertEqual([c.spot.role for c in seul.items[0].changes],
                         ["kit"])
        neutre = batch.plan("song", [lu], {"synth": batch.Setting(),
                                           "kit": batch.Setting(shift=2.0)})
        self.assertEqual([c.spot.role for c in neutre.items[0].changes],
                         ["kit"])
        # Le résumé dit chaque réglage ; l'aperçu, l'étendue de ses pistes.
        self.assertIn("pistes de synthé −3 dB, pistes de kit +2 dB",
                      plan.summary())
        self.assertIn("1 morceau change", plan.summary())
        self.assertNotIn("synthé", neutre.summary())
        self.assertIn("pistes de kit +2 dB", neutre.summary())
        self.assertEqual(batch.levels(item, in_song=True),
                         ("synthés 37,1–40,0 · kits 35,4",
                          "synthés 31,2–33,7 · kits 39,7"))
        self.assertEqual(batch.levels(seul.items[0], in_song=True),
                         ("synthés 37,1–40,0 · kits 35,4",
                          "synthés 37,1–40,0 · kits 39,7"))
        self.assertEqual(plan.to_text(),
                         "X.XML : synthés 37,1–40,0 · kits 35,4 → "
                         "synthés 31,2–33,7 · kits 39,7")
        # Plusieurs pistes butent : c'est dit une fois.
        (haut,) = batch.plan("song", [lu], {
            "synth": batch.Setting(shift=12.0),
            "kit": batch.Setting(shift=12.0)}).items
        self.assertEqual([c.capped for c in haut.changes], [True] * 3)
        self.assertEqual(haut.notes, [batch.CAPPED])

    def test_bute_au_maximum_est_dit(self):
        haut = PRESET_ATTR.replace(b"0x4CCCCCCC", b"0x73333333")   # cran 47,5
        plein = PRESET_ATTR.replace(b"0x4CCCCCCC", b"0x7FFFFFFF")  # cran 50
        plan = batch.plan("synth", [_lecture(haut, "synth"),
                                    _lecture(plein, "synth")],
                          {"synth": batch.Setting(shift=6.0)})
        monte, deja = plan.items
        self.assertEqual(monte.state, "change")
        self.assertEqual(monte.changes[0].after, MAXI)
        self.assertTrue(monte.changes[0].capped)
        self.assertEqual(monte.notes, [batch.CAPPED])
        # Déjà au maximum : rien à écrire, mais il ne suit pas — c'est dit.
        self.assertEqual(deja.state, "same")
        self.assertEqual(deja.changes, [])
        self.assertEqual(deja.notes, [batch.CAPPED])
        self.assertEqual(plan.counts()["capped"], 2)
        self.assertEqual(plan.changed(), [monte])
        # La butée est au cran 50, pas au-delà : 49 + 0,5 dB ferait 50,4.
        limite = PRESET_ATTR.replace(
            b"0x4CCCCCCC", b"0x%08X" % (batch.raw_of(49.0) & 0xFFFFFFFF))
        (juste,) = batch.plan("synth", [_lecture(limite, "synth")],
                              {"synth": batch.Setting(shift=0.5)}).items
        self.assertTrue(juste.changes[0].capped)
        self.assertEqual(juste.notes, [batch.CAPPED])
        (dessous,) = batch.plan("synth", [_lecture(limite, "synth")],
                                {"synth": batch.Setting(shift=0.1)}).items
        self.assertFalse(dessous.changes[0].capped)
        self.assertEqual(dessous.notes, [])

    def test_rien_a_changer(self):
        lus = [_lecture(PRESET_ATTR, "synth")]
        for reglage in (batch.Setting(), batch.Setting(shift=0.0),
                        batch.Setting(level=40.0)):
            with self.subTest(reglage=reglage):
                plan = batch.plan("synth", lus, {"synth": reglage})
                self.assertEqual(plan.changed(), [])
                self.assertEqual(plan.items[0].state, "same")
        self.assertEqual(batch.plan("synth", lus, {}).summary(),
                         "Volume inchangé : 0 preset change, 1 inchangé.")
        self.assertEqual(
            batch.plan("song", [_lecture(MORCEAU, "song")],
                       {"synth": batch.Setting()}).summary(),
            "Volume inchangé : 0 morceau change, 1 inchangé.")
        with self.assertRaises(ValueError):
            batch.plan("sample", lus, {})
        self.assertTrue(batch.Setting().neutral())
        self.assertFalse(batch.Setting(shift=0.5).neutral())
        self.assertFalse(batch.Setting(level=0.0).neutral())

    def test_ce_qui_est_laisse_le_reste(self):
        courbe = b"0x3E000000" + b"3E00000000000000" * 3
        automatise = PRESET_ATTR.replace(b'volume="0x4CCCCCCC"',
                                         b'volume="' + courbe + b'"')
        casse = batch.Reading(rel="SYNTHS/CASSE.XML", size=0, mtime_ns=0,
                              digest="", spots=[], left=[],
                              error="introuvable")
        plan = batch.plan("synth", [_lecture(automatise, "synth"), casse],
                          {"synth": batch.Setting(shift=-3.0)})
        self.assertEqual([i.state for i in plan.items], ["left", "left"])
        self.assertEqual(plan.items[0].notes, [batch.AUTOMATED])
        self.assertEqual(plan.items[1].notes, [batch.UNREADABLE])
        self.assertEqual(plan.changed(), [])
        self.assertEqual(plan.counts()["left"], 2)
        # Un morceau dont une piste est automatisée : les autres suivent,
        # et la piste laissée est dite.
        morceau = MORCEAU.replace(b'volume="0x3E000000"',
                                  b'volume="' + courbe + b'"')
        (item,) = batch.plan("song", [_lecture(morceau, "song")],
                             {"synth": batch.Setting(shift=-3.0),
                              "kit": batch.Setting(shift=-3.0)}).items
        self.assertEqual(item.state, "change")
        self.assertEqual(len(item.changes), 2)
        self.assertEqual(item.notes, [batch.AUTOMATED])

    def test_le_resume_compte(self):
        plein = PRESET_ATTR.replace(b"0x4CCCCCCC", b"0x7FFFFFFF")
        lus = [_lecture(PRESET_ATTR, "synth", "SYNTHS/A.XML"),
               _lecture(PRESET_ELEM, "synth", "SYNTHS/B.XML"),
               _lecture(plein, "synth", "SYNTHS/C.XML")]
        plan = batch.plan("synth", lus, {"synth": batch.Setting(shift=3.0)})
        resume = plan.summary()
        self.assertIn("+3 dB", resume)
        self.assertIn("2 presets changent", resume)
        self.assertIn("1 déjà au maximum", resume)
        texte = plan.to_text()
        self.assertIn("SYNTHS/A.XML : 40,0 → 47,5", texte)
        self.assertIn("SYNTHS/C.XML", texte)
        self.assertEqual(len(texte.splitlines()), 3)
        self.assertEqual(batch.describe(batch.Setting(shift=-3.0)), "−3 dB")
        self.assertEqual(batch.describe(batch.Setting(shift=4.5)), "+4,5 dB")
        self.assertEqual(batch.describe(batch.Setting(level=25.0)),
                         "au cran 25")
        un = batch.plan("kit", [_lecture(KIT_ELEM, "kit", "KITS/K.XML")],
                        {"kit": batch.Setting(level=30.0)})
        self.assertIn("1 kit change", un.summary())
        self.assertIn("au cran 30", un.summary())
        # Un de chaque : qui bute en montant, qui ne change pas, qui est
        # laissé.
        haut = PRESET_ATTR.replace(b"0x4CCCCCCC", b"0x73333333")   # 47,5
        casse = batch.Reading(rel="SYNTHS/CASSE.XML", size=0, mtime_ns=0,
                              digest="", error="introuvable")
        meme = batch.plan("synth", [_lecture(haut, "synth", "SYNTHS/H.XML"),
                                    _lecture(PRESET_ATTR, "synth"), casse],
                          {"synth": batch.Setting(level=50.0)})
        self.assertEqual(meme.summary(), "Volume au cran 50 : 2 presets "
                                         "changent, 1 laissé.")
        mixte = batch.plan("synth", [_lecture(haut, "synth", "SYNTHS/H.XML"),
                                     _lecture(plein, "synth"), casse,
                                     _lecture(PRESET_ATTR, "synth")],
                           {"synth": batch.Setting(shift=3.0)})
        self.assertEqual(mixte.summary(),
                         "Volume +3 dB : 2 presets changent, 1 bute au "
                         "maximum, 1 déjà au maximum, 1 laissé.")
        pareil = batch.plan("synth", [_lecture(PRESET_ATTR, "synth")] * 2,
                            {"synth": batch.Setting(level=40.0)})
        self.assertEqual(pareil.summary(),
                         "Volume au cran 40 : 0 preset change, 2 inchangés.")
        self.assertEqual(batch.item_text(pareil.items[0]), "40,0")
        self.assertEqual(batch.item_text(mixte.items[0]),
                         "47,5 → 50,0 — bute au maximum")
        self.assertEqual(batch.item_text(mixte.items[2]),
                         "fichier illisible : laissé")
        self.assertEqual(batch.describe(batch.Setting()), "inchangé")


# --------------------------------------------------------------------------- #
# Écrire, prouver, revenir
# --------------------------------------------------------------------------- #

class _LotCase(CarteCase):
    """Une carte jetable, trois presets, un kit, et où ranger les lots."""

    def setUp(self):
        super().setUp()
        self.store = Path(self._tmp.name) / "lots"
        self.rels = []
        for nom, data in (("A", PRESET_ATTR), ("B", PRESET_ELEM),
                          ("C", PRESET_ATTR.replace(b"0x4CCCCCCC",
                                                    b"0x20000000"))):
            rel = "SYNTHS/%s.XML" % nom
            self.sd.abs(rel).write_bytes(data)
            self.rels.append(rel)
        self.sd.abs("KITS/K.XML").write_bytes(KIT_ELEM)
        self.avant = {rel: self.sd.abs(rel).read_bytes() for rel in self.rels}

    def _plan(self, db: float = -3.0, rels=None):
        lus = batch.survey(self.sd, "synth", rels or self.rels)
        return batch.plan("synth", lus, {"synth": batch.Setting(shift=db)})

    def _appliquer(self, db: float = -3.0, rels=None, **plus):
        return batch.apply(self.sd, self._plan(db, rels), self.store, **plus)


class TestEcrireUnLot(_LotCase):

    def test_seuls_les_octets_du_volume_changent(self):
        plan = self._plan(-3.0)
        fait = batch.apply(self.sd, plan, self.store)
        self.assertEqual(fait.written, self.rels)
        self.assertEqual(fait.refused, [])
        self.assertFalse(fait.stopped)
        for item in plan.items:
            rel = item.reading.rel
            apres = self.sd.abs(rel).read_bytes()
            avant = self.avant[rel]
            self.assertEqual(len(apres), len(avant))
            differents = [i for i in range(len(avant))
                          if avant[i] != apres[i]]
            (spot,) = item.reading.spots
            self.assertTrue(differents)
            self.assertTrue(all(spot.start <= i < spot.end
                                for i in differents), rel)
            self.assertEqual(apres[spot.start:spot.end],
                             b"0x%08X" % (item.changes[0].after & 0xFFFFFFFF))

    def test_l_original_est_garde_hors_de_la_carte(self):
        fait = self._appliquer(-3.0, now=datetime(2026, 11, 28, 10, 42, 7))
        self.assertEqual(fait.folder, self.store / "20261128-104207")
        self.assertFalse(str(fait.folder).startswith(str(self.root)))
        for rel in self.rels:
            self.assertEqual((fait.folder / "fichiers" / rel).read_bytes(),
                             self.avant[rel])
        journal = json.loads((fait.folder / "journal.json").read_text(
            encoding="utf-8"))
        self.assertEqual(journal["kind"], "synth")
        self.assertEqual(journal["when"], "2026-11-28T10:42:07")
        self.assertEqual(journal["card"], str(self.root))
        self.assertEqual([f["rel"] for f in journal["files"]], self.rels)
        premier = journal["files"][0]
        self.assertEqual(premier["avant"],
                         hashlib.sha1(self.avant[self.rels[0]]).hexdigest())
        self.assertEqual(premier["apres"], hashlib.sha1(
            self.sd.abs(self.rels[0]).read_bytes()).hexdigest())
        # Rien n'est laissé à côté des presets : ni copie, ni fichier
        # temporaire.
        self.assertEqual(sorted(p.name for p in
                                (self.root / "SYNTHS").iterdir()),
                         ["A.XML", "B.XML", "C.XML"])

    def test_le_fichier_se_relit_au_nouveau_cran(self):
        self._appliquer(-6.0)
        relu = SynthPreset.load(self.sd.abs("SYNTHS/A.XML"))
        self.assertEqual(relu.sound.param("volume"),
                         batch.shifted(0x4CCCCCCC, -6.0))
        self.assertAlmostEqual(batch.level_of(relu.sound.param("volume")),
                               28.3, places=1)
        # Un kit : son volume, pas ses rangées.
        lus = batch.survey(self.sd, "kit", ["KITS/K.XML"])
        batch.apply(self.sd, batch.plan("kit", lus, {
            "kit": batch.Setting(level=25.0)}), self.store)
        kit = Kit.load(self.sd.abs("KITS/K.XML"))
        self.assertEqual(kit.params["volume"], 0)
        self.assertEqual([r.sound.param("volume") for r in kit.rows],
                         [0x50000000, 0x40000000])

    def test_un_cran_sous_le_milieu_s_ecrit_en_complement_a_deux(self):
        lus = batch.survey(self.sd, "synth", ["SYNTHS/A.XML"])
        plan = batch.plan("synth", lus, {"synth": batch.Setting(level=10.0)})
        (change,) = plan.items[0].changes
        self.assertLess(change.after, 0)
        batch.apply(self.sd, plan, self.store)
        data = self.sd.abs("SYNTHS/A.XML").read_bytes()
        spot = change.spot
        self.assertEqual(data[spot.start:spot.end], b"0xB3333333")
        relu = SynthPreset.load(self.sd.abs("SYNTHS/A.XML"))
        self.assertAlmostEqual(batch.level_of(relu.sound.param("volume")),
                               10.0, places=5)

    def test_un_original_mal_copie_arrete_tout(self):
        """La copie de l'original est relue avant de toucher au fichier :
        infidèle, rien n'est écrit."""
        vraie = Path.write_bytes

        def tronquee(chemin, data, *reste, **options):
            if "fichiers" in chemin.parts:
                data = data[:-5]
            return vraie(chemin, data, *reste, **options)

        with mock.patch.object(Path, "write_bytes", tronquee):
            fait = self._appliquer(-3.0, rels=["SYNTHS/A.XML"])
        self.assertEqual(fait.written, [])
        ((rel, raison),) = fait.refused
        self.assertIn("l'original n'a pas pu être gardé", raison)
        self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        # La copie infidèle ne reste pas : elle passerait pour un original.
        self.assertIsNone(fait.folder)
        self.assertEqual(list(self.store.iterdir()), [])

    def test_un_fichier_mal_ecrit_est_remis(self):
        """Le fichier est relu après l'écriture : s'il n'est pas celui
        voulu, l'original revient, à sa date."""
        vrai = batch._replace
        ancien = 1_700_000_000_000_000_000
        os.utime(self.sd.abs("SYNTHS/B.XML"), ns=(ancien, ancien))
        appels = []

        def abime(chemin, data, *reste):
            appels.append(chemin.name)
            if chemin.name == "B.XML" and appels.count("B.XML") == 1:
                data = data[:40] + b"?" + data[41:]
            return vrai(chemin, data, *reste)

        with mock.patch.object(batch, "_replace", abime):
            fait = self._appliquer(-3.0)
        self.assertEqual(fait.written, ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        ((rel, raison),) = fait.refused
        self.assertEqual(rel, "SYNTHS/B.XML")
        self.assertIn("l'original est remis", raison)
        self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        self.assertEqual(self.sd.abs(rel).stat().st_mtime_ns, ancien)
        (lot,) = batch.batches(self.store)
        self.assertEqual([f["rel"] for f in lot.files],
                         ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        self.assertFalse((lot.folder / "fichiers" / rel).exists())

    def test_si_meme_la_remise_echoue_l_original_reste_garde(self):
        vrai = batch._replace
        appels = []

        def abime(chemin, data, *reste):
            appels.append(chemin.name)
            if chemin.name == "B.XML":
                if appels.count("B.XML") == 1:
                    return vrai(chemin, data[:40] + b"?" + data[41:], *reste)
                raise OSError("carte retirée")
            return vrai(chemin, data, *reste)

        with mock.patch.object(batch, "_replace", abime), \
                self.assertLogs("delugeapp.core.batch", level="ERROR"):
            fait = self._appliquer(-3.0, now=datetime(2026, 11, 28, 9, 0, 0))
        self.assertEqual(fait.written, ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        ((rel, raison),) = fait.refused
        self.assertIn("gardé dans", raison)
        # L'original est mis à part, hors du dossier du lot : celui-ci ne
        # tient que les fichiers qu'il a récrits.
        garde = self.store / "a-remettre" / "20261128-090000" / "SYNTHS/B.XML"
        self.assertEqual(garde.read_bytes(), self.avant["SYNTHS/B.XML"])
        self.assertIn(str(garde), raison)
        self.assertEqual(list(self.store.rglob("B.XML")), [garde])
        (lot,) = batch.batches(self.store)
        self.assertEqual([f["rel"] for f in lot.files],
                         ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        # Douze lots plus tard, le dossier du lot est parti ; l'original mis
        # à part est toujours là.
        for tour in range(12):
            self._appliquer(-0.5 if tour % 2 else 0.5,
                            rels=["SYNTHS/A.XML"],
                            now=datetime(2026, 11, 28, 10, 0, tour))
        self.assertFalse(lot.folder.exists())
        self.assertEqual(garde.read_bytes(), self.avant["SYNTHS/B.XML"])

    def test_un_original_orphelin_n_est_jamais_efface(self):
        """Le pire cas : le fichier est mal écrit, l'original ne peut pas
        être remis, et c'était le seul fichier du lot. La copie gardée est
        alors la seule bonne : elle est mise à part, et aucun lot suivant
        ne l'emporte."""
        vrai = batch._replace
        appels = []

        def abime(chemin, data, *reste):
            appels.append(chemin.name)
            if len(appels) == 1:
                return vrai(chemin, data[:40] + b"?" + data[41:], *reste)
            raise OSError("carte retirée")

        with mock.patch.object(batch, "_replace", abime), \
                self.assertLogs("delugeapp.core.batch", level="ERROR"):
            fait = self._appliquer(-3.0, rels=["SYNTHS/B.XML"],
                                   now=datetime(2026, 11, 28, 9, 0, 0))
        self.assertEqual(fait.written, [])
        garde = self.store / "a-remettre" / "20261128-090000" / "SYNTHS/B.XML"
        self.assertEqual(garde.read_bytes(), self.avant["SYNTHS/B.XML"])
        self.assertIsNone(fait.folder)
        self.assertFalse((self.store / "20261128-090000").exists())
        self.assertEqual(batch.batches(self.store), [])
        # Douze lots plus tard, il est toujours là.
        for tour in range(12):
            self._appliquer(-0.5 if tour % 2 else 0.5,
                            rels=["SYNTHS/A.XML"],
                            now=datetime(2026, 11, 28, 10, 0, tour))
        self.assertEqual(len(batch.batches(self.store)), batch.KEPT)
        self.assertEqual(garde.read_bytes(), self.avant["SYNTHS/B.XML"])

    def test_si_meme_la_mise_a_part_echoue_le_dossier_du_lot_reste(self):
        """Le pire du pire : mal écrit, pas remis, et l'original ne peut
        pas être mis à part. Il reste où il est, dans le dossier du lot, qui
        n'est alors ni effacé ni compté parmi les lots."""
        vrai = batch._replace
        deplacer = os.replace
        appels = []

        def abime(chemin, data, *reste):
            appels.append(chemin.name)
            if len(appels) == 1:
                return vrai(chemin, data[:40] + b"?" + data[41:], *reste)
            raise OSError("carte retirée")

        def fige(source, cible, *reste, **options):
            if "a-remettre" in Path(cible).parts:
                raise OSError("dossier verrouillé")
            return deplacer(source, cible, *reste, **options)

        with mock.patch.object(batch, "_replace", abime), \
                mock.patch.object(os, "replace", fige), \
                self.assertLogs("delugeapp.core.batch", level="ERROR"):
            fait = self._appliquer(-3.0, rels=["SYNTHS/B.XML"],
                                   now=datetime(2026, 11, 28, 9, 0, 0))
        garde = self.store / "20261128-090000" / "fichiers" / "SYNTHS/B.XML"
        self.assertEqual(garde.read_bytes(), self.avant["SYNTHS/B.XML"])
        ((_rel, raison),) = fait.refused
        self.assertIn(str(garde), raison)
        self.assertEqual(fait.folder, self.store / "20261128-090000")
        self.assertEqual(batch.batches(self.store), [])
        for tour in range(12):
            self._appliquer(-0.5 if tour % 2 else 0.5,
                            rels=["SYNTHS/A.XML"],
                            now=datetime(2026, 11, 28, 10, 0, tour))
        self.assertEqual(garde.read_bytes(), self.avant["SYNTHS/B.XML"])

    def test_un_journal_qu_on_ne_peut_pas_corriger_ne_gene_pas(self):
        """Un fichier dont l'écriture échoue est retiré du journal ; si
        même cela échoue, sa ligne reste — sans conséquence : l'annulation
        passe un fichier resté tel qu'avant le lot."""
        vrai = os.replace
        journaux = []

        def capricieux(source, cible, *reste, **options):
            cible = Path(cible)
            if cible.name == "B.XML" and "fichiers" not in cible.parts:
                raise OSError("disque plein")
            if cible.name == "journal.json":
                journaux.append(cible)
                if len(journaux) == 3:
                    raise OSError("journal verrouillé")
            return vrai(source, cible, *reste, **options)

        with mock.patch.object(os, "replace", capricieux), \
                self.assertLogs("delugeapp.core.batch", level="WARNING"):
            fait = self._appliquer(-3.0, rels=["SYNTHS/A.XML",
                                               "SYNTHS/B.XML"])
        self.assertEqual(fait.written, ["SYNTHS/A.XML"])
        ((rel, raison),) = fait.refused
        self.assertEqual(rel, "SYNTHS/B.XML")
        self.assertIn("disque plein", raison)
        self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        (lot,) = batch.batches(self.store)
        retour = batch.undo(self.sd, lot)
        self.assertEqual((retour.written, retour.refused),
                         (["SYNTHS/A.XML"], []))

    def test_un_fichier_recrit_qu_on_ne_peut_pas_relire_est_remis(self):
        """Le fichier est récrit, mais sa relecture échoue : on ne sait pas
        ce qu'il contient — l'original revient, et le lot ne le compte
        pas."""
        vraie = Path.read_bytes
        lectures = []

        def capricieuse(chemin):
            if chemin.name == "B.XML" and "fichiers" not in chemin.parts:
                lectures.append(chemin.name)
                if len(lectures) == 2:
                    raise OSError("lecture impossible")
            return vraie(chemin)

        plan = self._plan(-3.0)
        with mock.patch.object(Path, "read_bytes", capricieuse):
            fait = batch.apply(self.sd, plan, self.store)
        self.assertEqual(lectures, ["B.XML", "B.XML"])
        self.assertEqual(fait.written, ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        ((rel, raison),) = fait.refused
        self.assertEqual(rel, "SYNTHS/B.XML")
        self.assertIn("l'original est remis", raison)
        self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        (lot,) = batch.batches(self.store)
        self.assertEqual([f["rel"] for f in lot.files],
                         ["SYNTHS/A.XML", "SYNTHS/C.XML"])

    def test_un_journal_sans_fichier_n_est_pas_un_lot(self):
        """Tout s'arrête après qu'un fichier refusé a été retiré du journal,
        et avant le ménage : le dossier garde un journal vide. Ce n'est pas
        un lot — il n'y a rien à y annuler, et il ne cache pas le lot
        d'avant."""
        self._appliquer(-3.0, now=datetime(2026, 11, 28, 9, 0, 0))
        vide = self.store / "20261128-100000"
        vide.mkdir()
        (vide / "journal.json").write_text(json.dumps({
            "version": 1, "when": "2026-11-28T10:00:00", "kind": "synth",
            "card": str(self.root), "settings": {}, "files": [],
            "undone": False}), encoding="utf-8")
        (lot,) = batch.batches(self.store)
        self.assertEqual(lot.folder, self.store / "20261128-090000")
        self.assertEqual(batch.last_batch(self.store).folder, lot.folder)

    def test_une_panne_en_chemin_laisse_un_lot_annulable(self):
        """Le journal est écrit après chaque fichier : si tout s'arrête
        net, ce qui est déjà récrit peut encore être remis."""
        def panne(fait, total, nom):
            raise RuntimeError("coupure")

        with self.assertRaises(RuntimeError):
            self._appliquer(-3.0, progress=panne)
        self.assertNotEqual(self.sd.abs("SYNTHS/A.XML").read_bytes(),
                            self.avant["SYNTHS/A.XML"])
        (lot,) = batch.batches(self.store)
        self.assertEqual([f["rel"] for f in lot.files], ["SYNTHS/A.XML"])
        batch.undo(self.sd, lot)
        self.assertEqual(self.sd.abs("SYNTHS/A.XML").read_bytes(),
                         self.avant["SYNTHS/A.XML"])

    def test_le_journal_precede_l_ecriture(self):
        """Tout s'arrête net juste après qu'un fichier a été récrit : il
        est déjà au journal, et l'annulation le remet — un fichier récrit
        sans ligne de journal n'aurait plus de retour."""
        vrai = batch._replace

        def coupe(chemin, data, *reste):
            vrai(chemin, data, *reste)
            if chemin.name == "B.XML":
                raise RuntimeError("coupure")

        with mock.patch.object(batch, "_replace", coupe), \
                self.assertRaises(RuntimeError):
            self._appliquer(-3.0)
        for rel in ("SYNTHS/A.XML", "SYNTHS/B.XML"):
            self.assertNotEqual(self.sd.abs(rel).read_bytes(),
                                self.avant[rel], rel)
        (lot,) = batch.batches(self.store)
        self.assertEqual([f["rel"] for f in lot.files],
                         ["SYNTHS/A.XML", "SYNTHS/B.XML"])
        fait = batch.undo(self.sd, lot)
        self.assertEqual(fait.refused, [])
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])

    def test_une_coupure_avant_l_ecriture_ne_gene_pas_l_annulation(self):
        """Tout s'arrête net entre la ligne de journal et l'écriture : le
        fichier est au journal sans avoir changé — l'annulation le passe
        sans un mot."""
        vrai = batch._replace

        def coupe(chemin, data, *reste):
            if chemin.name == "B.XML":
                raise RuntimeError("coupure")
            vrai(chemin, data, *reste)

        with mock.patch.object(batch, "_replace", coupe), \
                self.assertRaises(RuntimeError):
            self._appliquer(-3.0)
        self.assertEqual(self.sd.abs("SYNTHS/B.XML").read_bytes(),
                         self.avant["SYNTHS/B.XML"])
        (lot,) = batch.batches(self.store)
        fait = batch.undo(self.sd, lot)
        self.assertEqual((fait.written, fait.refused),
                         (["SYNTHS/A.XML"], []))
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        self.assertIsNone(batch.last_batch(self.store))

    def test_un_journal_coupe_en_cours_d_ecriture_garde_le_precedent(self):
        """Le journal s'écrit à côté puis remplace l'ancien : une écriture
        coupée au milieu ne laisse pas un journal illisible — tout le lot
        serait sans retour. Le fichier dont la ligne n'a pas pu être écrite
        n'est pas touché."""
        vraie = Path.write_text
        journaux = []

        def coupee(chemin, texte, *reste, **options):
            if chemin.name.startswith("journal"):
                journaux.append(chemin.name)
                if len(journaux) == 2:
                    vraie(chemin, texte[:len(texte) // 2], *reste, **options)
                    raise OSError("disque plein")
            return vraie(chemin, texte, *reste, **options)

        with mock.patch.object(Path, "write_text", coupee):
            fait = self._appliquer(-3.0)
        self.assertEqual(fait.written, ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        ((rel, raison),) = fait.refused
        self.assertEqual(rel, "SYNTHS/B.XML")
        self.assertIn("journal", raison)
        self.assertIn("disque plein", raison)
        self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        (lot,) = batch.batches(self.store)
        self.assertEqual([f["rel"] for f in lot.files],
                         ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        # L'original d'un fichier qu'on n'a pas touché ne reste pas dans le
        # lot, et rien ne traîne à côté du journal.
        self.assertFalse((lot.folder / "fichiers" / rel).exists())
        self.assertEqual(sorted(p.name for p in lot.folder.iterdir()),
                         ["fichiers", "journal.json"])
        batch.undo(self.sd, lot)
        for chemin in self.rels:
            self.assertEqual(self.sd.abs(chemin).read_bytes(),
                             self.avant[chemin])

    def test_un_journal_coupe_au_dernier_fichier_reste_lisible(self):
        """La coupure tombe sur la dernière écriture du journal, qu'aucune
        autre ne viendra réparer : écrit à côté puis remplacé, il reste
        celui d'avant — lisible, et le lot garde son retour."""
        vraie = Path.write_text
        journaux = []

        def coupee(chemin, texte, *reste, **options):
            if chemin.name.startswith("journal"):
                journaux.append(chemin.name)
                if len(journaux) == 3:
                    vraie(chemin, texte[:len(texte) // 2], *reste, **options)
                    raise OSError("disque plein")
            return vraie(chemin, texte, *reste, **options)

        with mock.patch.object(Path, "write_text", coupee):
            fait = self._appliquer(-3.0)
        self.assertEqual(fait.written, ["SYNTHS/A.XML", "SYNTHS/B.XML"])
        self.assertEqual([rel for rel, _raison in fait.refused],
                         ["SYNTHS/C.XML"])
        self.assertEqual(self.sd.abs("SYNTHS/C.XML").read_bytes(),
                         self.avant["SYNTHS/C.XML"])
        (lot,) = batch.batches(self.store)
        self.assertEqual([f["rel"] for f in lot.files],
                         ["SYNTHS/A.XML", "SYNTHS/B.XML"])
        self.assertEqual(sorted(p.name for p in lot.folder.iterdir()),
                         ["fichiers", "journal.json"])
        batch.undo(self.sd, lot)
        for chemin in self.rels:
            self.assertEqual(self.sd.abs(chemin).read_bytes(),
                             self.avant[chemin])

    def test_si_rien_ne_s_ecrit_il_ne_reste_pas_de_dossier(self):
        with mock.patch.object(os, "replace",
                               side_effect=OSError("carte verrouillée")):
            fait = self._appliquer(-3.0)
        self.assertEqual(fait.written, [])
        self.assertEqual(len(fait.refused), 3)
        self.assertIsNone(fait.folder)
        self.assertEqual(list(self.store.iterdir())
                         if self.store.exists() else [], [])
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])

    def test_un_morceau_se_regle_en_place(self):
        """Le seul cas où l'application réécrit un morceau (3 décembre
        2026, à sa demande) : en place, ses seuls volumes de piste — dix
        caractères pour dix, rien d'autre ne change —, l'original gardé
        hors de la carte, et l'annulation rend l'octet d'origine."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, "LOT")
        lus = batch.survey(self.sd, "song", [rel])
        plan = batch.plan("song", lus, {"synth": batch.Setting(shift=-3.0),
                                        "kit": batch.Setting(shift=1.5)})
        (item,) = plan.changed()
        self.assertGreaterEqual(len(item.changes), 3)
        fait = batch.apply(self.sd, plan, self.store)
        self.assertEqual((fait.written, fait.refused), ([rel], []))
        ecrit = self.sd.abs(rel).read_bytes()
        self.assertEqual(len(ecrit), len(data))
        places = [(c.spot.start, c.spot.end) for c in item.changes]
        for rang, (avant, apres) in enumerate(zip(data, ecrit)):
            if avant != apres:
                self.assertTrue(any(debut <= rang < fin
                                    for debut, fin in places), rang)
        # Le modèle le relit, et chaque volume est à sa valeur.
        Song.load(self.sd.abs(rel))
        (relu,) = batch.survey(self.sd, "song", [rel])
        voulu = {c.spot.start: c.after for c in item.changes}
        self.assertEqual([s.raw for s in relu.spots],
                         [voulu.get(s.start, s.raw)
                          for s in item.reading.spots])
        # L'original est hors de la carte ; l'annulation le remet.
        (lot,) = batch.batches(self.store)
        self.assertEqual(lot.kind, "song")
        self.assertEqual((lot.folder / "fichiers" / rel).read_bytes(), data)
        batch.undo(self.sd, lot)
        self.assertEqual(self.sd.abs(rel).read_bytes(), data)

    def test_un_fichier_change_depuis_l_apercu_est_laisse(self):
        plan = self._plan(-3.0)
        change = PRESET_ELEM.replace(b"<transpose>0", b"<transpose>7")
        self.sd.abs("SYNTHS/B.XML").write_bytes(change)
        # Et un fichier qui n'est plus là.
        self.sd.abs("SYNTHS/C.XML").unlink()
        fait = batch.apply(self.sd, plan, self.store)
        self.assertEqual(fait.written, ["SYNTHS/A.XML"])
        raisons = dict(fait.refused)
        self.assertEqual(sorted(raisons), ["SYNTHS/B.XML", "SYNTHS/C.XML"])
        self.assertIn("changé depuis l'aperçu", raisons["SYNTHS/B.XML"])
        self.assertIn("illisible", raisons["SYNTHS/C.XML"])
        self.assertEqual(self.sd.abs("SYNTHS/B.XML").read_bytes(), change)
        self.assertFalse(self.sd.abs("SYNTHS/C.XML").exists())

    def test_une_ecriture_qui_echoue_laisse_l_original(self):
        vrai = os.replace

        def capricieux(source, cible, *reste, **options):
            if Path(cible).name == "B.XML":
                raise OSError("disque plein")
            return vrai(source, cible, *reste, **options)

        with mock.patch.object(os, "replace", capricieux):
            fait = self._appliquer(-3.0)
        self.assertEqual(fait.written, ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        ((rel, raison),) = fait.refused
        self.assertEqual(rel, "SYNTHS/B.XML")
        self.assertIn("disque plein", raison)
        self.assertEqual(self.sd.abs("SYNTHS/B.XML").read_bytes(),
                         self.avant["SYNTHS/B.XML"])
        self.assertEqual(sorted(p.name for p in
                                (self.root / "SYNTHS").iterdir()),
                         ["A.XML", "B.XML", "C.XML"])
        # Le journal ne compte que ce qui est écrit, et le lot ne garde pas
        # l'original d'un fichier qu'il n'a pas touché.
        (lot,) = batch.batches(self.store)
        self.assertEqual([f["rel"] for f in lot.files],
                         ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        self.assertFalse((lot.folder / "fichiers" / "SYNTHS/B.XML").exists())

    def test_une_copie_gardee_qu_on_ne_peut_pas_retirer_n_arrete_pas_le_lot(
            self):
        """L'écriture d'un fichier échoue, et sa copie gardée — tenue par
        un antivirus, une synchronisation — ne se retire pas : le lot
        continue, le fichier est dit laissé. Avant, l'erreur sortait du lot
        et l'arrêtait net, sans bilan."""
        remplacer = os.replace
        retirer = Path.unlink

        def capricieux(source, cible, *reste, **options):
            if Path(cible).name == "B.XML":
                raise OSError("disque plein")
            return remplacer(source, cible, *reste, **options)

        def tenue(chemin, *reste, **options):
            if chemin.name == "B.XML" and "fichiers" in chemin.parts:
                raise PermissionError("fichier tenu par un autre programme")
            return retirer(chemin, *reste, **options)

        with mock.patch.object(os, "replace", capricieux), \
                mock.patch.object(Path, "unlink", tenue), \
                self.assertLogs("delugeapp.core.batch", level="WARNING"):
            fait = self._appliquer(-3.0)
        self.assertEqual(fait.written, ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        self.assertEqual([rel for rel, _r in fait.refused], ["SYNTHS/B.XML"])
        self.assertEqual(self.sd.abs("SYNTHS/B.XML").read_bytes(),
                         self.avant["SYNTHS/B.XML"])

    def test_une_preuve_qui_echoue_n_ecrit_rien(self):
        with mock.patch.object(batch, "verify",
                               return_value="un octet de trop"):
            fait = self._appliquer(-3.0)
        self.assertEqual(fait.written, [])
        self.assertEqual([r for r, _raison in fait.refused], self.rels)
        self.assertIn("un octet de trop", fait.refused[0][1])
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        self.assertEqual(batch.batches(self.store), [])
        self.assertIsNone(fait.folder)

    def test_la_preuve_refuse_un_octet_hors_des_places(self):
        plan = self._plan(-3.0)
        item = plan.items[0]
        avant = self.avant[item.reading.rel]
        bon = batch.edit(avant, item.changes)
        self.assertEqual(batch.verify(avant, bon, "synth", item.changes), "")
        ailleurs = bon.replace(b'transpose="-24"', b'transpose="-12"')
        self.assertTrue(batch.verify(avant, ailleurs, "synth", item.changes))
        plus_long = bon.replace(b"<sound", b"<sound ")
        self.assertTrue(batch.verify(avant, plus_long, "synth",
                                     item.changes))
        self.assertTrue(batch.verify(avant, avant, "synth", item.changes),
                        "rien n'a changé : la valeur voulue n'y est pas")
        # Après le dernier volume aussi — et à taille égale.
        casse = bon.replace(b"</sound>", b"</sounD>", 1)
        self.assertEqual(len(casse), len(bon))
        self.assertIn("hors du volume",
                      batch.verify(avant, casse, "synth", item.changes))
        # À la place du volume, autre chose qu'une valeur : le relevé du
        # texte récrit ne retrouve plus ses volumes.
        (spot,) = item.reading.spots
        faux = avant[:spot.start] + b"0xZZZZZZZZ" + avant[spot.end:]
        self.assertIn("mêmes volumes",
                      batch.verify(avant, faux, "synth", item.changes))
        self.assertIn("valeur voulue",
                      batch.verify(avant, avant, "synth", item.changes))
        self.assertIn("taille", batch.verify(avant, plus_long, "synth",
                                             item.changes))
        self.assertIn("hors du volume",
                      batch.verify(avant, ailleurs, "synth", item.changes))

    def test_la_carte_en_lecture_seule_refuse(self):
        plan = self._plan(-3.0)
        fermee = sdcard.SDCard(self.root, read_only=True,
                               read_only_reason="La sauvegarde se lit.")
        with self.assertRaises(PermissionError):
            batch.apply(fermee, plan, self.store)
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        self.assertFalse(self.store.exists())

    def test_un_arret_en_chemin_laisse_un_lot_annulable(self):
        vus = []

        def assez() -> bool:
            return len(vus) >= 1

        fait = self._appliquer(-3.0, should_stop=assez,
                               progress=lambda f, t, n: vus.append((f, t, n)))
        self.assertEqual(fait.written, ["SYNTHS/A.XML"])
        self.assertTrue(fait.stopped)
        self.assertEqual(vus, [(1, 3, "A.XML")])
        (lot,) = batch.batches(self.store)
        self.assertEqual([f["rel"] for f in lot.files], ["SYNTHS/A.XML"])
        batch.undo(self.sd, lot)
        self.assertEqual(self.sd.abs("SYNTHS/A.XML").read_bytes(),
                         self.avant["SYNTHS/A.XML"])

    def test_rien_a_ecrire_ne_laisse_pas_de_lot(self):
        fait = self._appliquer(0.0)
        self.assertEqual((fait.written, fait.refused, fait.folder),
                         ([], [], None))
        self.assertFalse(self.store.exists()
                         and any(self.store.iterdir()))

    def test_dix_lots_sont_gardes(self):
        # Un dossier qui n'est pas un lot — rangé là par l'utilisateur, avec
        # la copie d'un journal — : ni compté, ni retiré.
        self._appliquer(-0.5, now=datetime(2026, 11, 28, 9, 0, 0))
        autre = self.store / "0-a-garder"
        autre.mkdir()
        (autre / "journal.json").write_bytes(
            (self.store / "20261128-090000" / "journal.json").read_bytes())
        for tour in range(12):
            self._appliquer(-0.5 if tour % 2 else 0.5,
                            now=datetime(2026, 11, 28, 10, 0, tour))
        lots = batch.batches(self.store)
        self.assertEqual(len(lots), batch.KEPT)
        self.assertEqual(batch.KEPT, 10)
        self.assertEqual(lots[0].folder.name, "20261128-100011")
        self.assertEqual(lots[-1].folder.name, "20261128-100002")
        self.assertEqual(sorted(p.name for p in self.store.iterdir())[0],
                         "0-a-garder")
        self.assertEqual(len(list(self.store.iterdir())), 11)

    def test_dix_lots_de_chaque_nature(self):
        """Le ménage compte par nature : dix lots de presets écrits après un
        lot de morceaux ne font pas disparaître l'original des morceaux
        (relecture du 3 décembre : il était effacé au onzième lot, toutes
        natures confondues)."""
        rel, data = morceau_de_la_machine(self.sd, self.lib, "MENAGE")
        lus = batch.survey(self.sd, "song", [rel])
        morceaux = batch.apply(self.sd, batch.plan(
            "song", lus, {"synth": batch.Setting(shift=-3.0)}), self.store,
            now=datetime(2026, 12, 3, 9, 0, 0))
        for tour in range(12):
            self._appliquer(-0.5 if tour % 2 else 0.5,
                            now=datetime(2026, 12, 3, 10, 0, tour))
        lots = batch.batches(self.store)
        self.assertEqual([lot.kind for lot in lots].count("synth"),
                         batch.KEPT)
        self.assertIn(morceaux.folder, [lot.folder for lot in lots])
        (lot,) = [lot for lot in lots if lot.kind == "song"]
        self.assertEqual((lot.folder / "fichiers" / rel).read_bytes(), data)

    def test_une_horloge_qui_recule_n_efface_pas_le_lot_qu_on_ecrit(self):
        """Dix lots à 23 h, puis l'horloge recule (changement d'heure,
        fuseau) et un lot s'écrit « à 18 h » : il reste le dernier — celui
        qu'on annule —, et le ménage retire le plus ancien, pas lui."""
        for tour in range(10):
            self._appliquer(-0.5 if tour % 2 else 0.5,
                            rels=["SYNTHS/A.XML"],
                            now=datetime(2026, 11, 28, 23, 0, tour))
        avant = self.sd.abs("SYNTHS/B.XML").read_bytes()
        fait = self._appliquer(-3.0, rels=["SYNTHS/B.XML"],
                               now=datetime(2026, 11, 28, 18, 0, 0))
        self.assertTrue(fait.folder.is_dir(), "le lot écrit est gardé")
        lots = batch.batches(self.store)
        self.assertEqual(len(lots), batch.KEPT)
        self.assertEqual(lots[0].folder, fait.folder)
        self.assertEqual(lots[0].when, "2026-11-28T18:00:00")
        self.assertNotIn("20261128-230000", [l.folder.name for l in lots])
        batch.undo(self.sd, batch.last_batch(self.store))
        self.assertEqual(self.sd.abs("SYNTHS/B.XML").read_bytes(), avant)

    def test_deux_lots_dans_la_meme_seconde(self):
        quand = datetime(2026, 11, 28, 10, 42, 7)
        un = self._appliquer(-1.0, now=quand)
        deux = self._appliquer(-1.0, now=quand)
        self.assertNotEqual(un.folder, deux.folder)
        self.assertEqual(len(batch.batches(self.store)), 2)
        self.assertEqual(batch.batches(self.store)[0].folder, deux.folder)

    def test_le_bilan_se_dit(self):
        fait = self._appliquer(-3.0)
        self.assertIn("3 fichiers récrits", fait.summary())
        plan = self._plan(-3.0)
        self.sd.abs("SYNTHS/B.XML").write_bytes(self.avant["SYNTHS/B.XML"])
        autre = batch.apply(self.sd, plan, self.store)
        self.assertIn("2 fichiers récrits", autre.summary())
        self.assertIn("1 laissé", autre.summary())


class TestAnnulerUnLot(_LotCase):

    def test_tout_revient_octet_pour_octet(self):
        self._appliquer(-4.5)
        lot = batch.last_batch(self.store)
        self.assertIsNotNone(lot)
        self.assertEqual(lot.kind, "synth")
        self.assertEqual(lot.settings["synth"], batch.Setting(shift=-4.5))
        self.assertFalse(lot.undone)
        vus = []
        fait = batch.undo(self.sd, lot,
                          progress=lambda f, t, n: vus.append((f, t, n)))
        self.assertEqual(fait.written, self.rels)
        self.assertEqual(fait.refused, [])
        self.assertFalse(fait.stopped)
        self.assertEqual(fait.summary(), "3 fichiers remis")
        self.assertEqual(vus, [(1, 3, "A.XML"), (2, 3, "B.XML"),
                               (3, 3, "C.XML")])
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        self.assertEqual(sorted(p.name for p in
                                (self.root / "SYNTHS").iterdir()),
                         ["A.XML", "B.XML", "C.XML"])

    def test_on_peut_l_arreter_en_chemin(self):
        self._appliquer(-3.0)
        vus = []
        fait = batch.undo(self.sd, batch.last_batch(self.store),
                          progress=lambda f, t, n: vus.append(n),
                          should_stop=lambda: len(vus) >= 1)
        self.assertEqual(fait.written, ["SYNTHS/A.XML"])
        self.assertTrue(fait.stopped)
        self.assertNotEqual(self.sd.abs("SYNTHS/B.XML").read_bytes(),
                            self.avant["SYNTHS/B.XML"])

    def test_une_annulation_arretee_se_reprend(self):
        """Arrêtée en chemin, l'annulation laisse le lot à annuler : la
        reprendre remet le reste, sans se plaindre de ce qui l'est déjà."""
        self._appliquer(-3.0)
        lot = batch.last_batch(self.store)
        vus = []
        batch.undo(self.sd, lot, progress=lambda f, t, n: vus.append(n),
                   should_stop=lambda: len(vus) >= 1)
        encore = batch.last_batch(self.store)
        self.assertIsNotNone(encore, "le lot reste à annuler")
        self.assertEqual(encore.folder, lot.folder)
        suite = batch.undo(self.sd, encore)
        self.assertFalse(suite.stopped)
        self.assertEqual(suite.written, ["SYNTHS/B.XML", "SYNTHS/C.XML"])
        self.assertEqual(suite.refused, [])
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        self.assertIsNone(batch.last_batch(self.store))

    def test_un_lot_deja_remis_mais_pas_marque_se_referme(self):
        """L'application quittée après la remise du dernier fichier et avant
        la marque : l'annulation suivante n'a rien à remettre, ne se plaint
        de rien, et le lot n'est plus proposé."""
        self._appliquer(-3.0)
        lot = batch.last_batch(self.store)
        for rel in self.rels:
            self.sd.abs(rel).write_bytes(self.avant[rel])
        fait = batch.undo(self.sd, lot)
        self.assertEqual((fait.written, fait.refused), ([], []))
        self.assertIsNone(batch.last_batch(self.store))

    def test_un_original_garde_abime_ou_perdu_n_est_pas_remis(self):
        self._appliquer(-3.0)
        lot = batch.last_batch(self.store)
        apres = {rel: self.sd.abs(rel).read_bytes() for rel in self.rels}
        (lot.folder / "fichiers" / "SYNTHS/A.XML").write_bytes(b"<sound />")
        (lot.folder / "fichiers" / "SYNTHS/B.XML").unlink()
        fait = batch.undo(self.sd, lot)
        self.assertEqual(fait.written, ["SYNTHS/C.XML"])
        raisons = dict(fait.refused)
        self.assertIn("n'est plus le bon", raisons["SYNTHS/A.XML"])
        self.assertIn("remise impossible", raisons["SYNTHS/B.XML"])
        for rel in ("SYNTHS/A.XML", "SYNTHS/B.XML"):
            self.assertEqual(self.sd.abs(rel).read_bytes(), apres[rel])

    def test_un_lot_dont_plus_rien_ne_peut_revenir_ne_cache_pas_le_precedent(
            self):
        """Les fichiers du dernier lot ont tous changé depuis, ou n'existent
        plus : il n'y a plus rien à y annuler, jamais. Il se referme — sinon
        il resterait « le dernier lot » pour toujours, et le lot d'avant
        n'aurait plus de retour (relecture, 28 novembre)."""
        self._appliquer(-3.0, now=datetime(2026, 11, 28, 9, 0, 0))
        self._appliquer(2.0, rels=["SYNTHS/A.XML", "SYNTHS/B.XML"],
                        now=datetime(2026, 11, 28, 10, 0, 0))
        apres_premier = self.sd.abs("SYNTHS/C.XML").read_bytes()
        self.sd.abs("SYNTHS/A.XML").write_bytes(self.avant["SYNTHS/A.XML"]
                                                + b"\n")
        self.sd.abs("SYNTHS/B.XML").unlink()
        dernier = batch.last_batch(self.store)
        self.assertEqual(dernier.folder.name, "20261128-100000")
        fait = batch.undo(self.sd, dernier)
        self.assertEqual(fait.written, [])
        raisons = dict(fait.refused)
        self.assertIn("a changé depuis le lot", raisons["SYNTHS/A.XML"])
        self.assertIn("n'existe plus", raisons["SYNTHS/B.XML"])
        self.assertFalse(fait.pending)
        # Le lot d'avant redevient le dernier, et s'annule pour ce qui peut
        # l'être.
        avant_dernier = batch.last_batch(self.store)
        self.assertEqual(avant_dernier.folder.name, "20261128-090000")
        self.assertEqual(self.sd.abs("SYNTHS/C.XML").read_bytes(),
                         apres_premier)

    def test_une_remise_impossible_laisse_le_lot_a_annuler(self):
        """Un fichier verrouillé, une carte qui décroche : la remise échoue
        sans que rien soit perdu. Le lot n'est pas marqué annulé — la même
        commande réessaie, et ne refait que ce qui reste."""
        self._appliquer(-3.0)
        lot = batch.last_batch(self.store)
        vrai = batch._replace

        def verrou(chemin, data, *reste):
            if chemin.name == "B.XML":
                raise OSError("fichier verrouillé")
            return vrai(chemin, data, *reste)

        with mock.patch.object(batch, "_replace", verrou):
            fait = batch.undo(self.sd, lot)
        self.assertEqual(fait.written, ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        ((rel, raison),) = fait.refused
        self.assertEqual(rel, "SYNTHS/B.XML")
        self.assertIn("remise impossible", raison)
        self.assertTrue(fait.pending)
        encore = batch.last_batch(self.store)
        self.assertIsNotNone(encore, "le lot reste à annuler")
        suite = batch.undo(self.sd, encore)
        self.assertEqual((suite.written, suite.refused, suite.pending),
                         (["SYNTHS/B.XML"], [], False))
        for chemin in self.rels:
            self.assertEqual(self.sd.abs(chemin).read_bytes(),
                             self.avant[chemin])
        self.assertIsNone(batch.last_batch(self.store))

    def test_une_lecture_impossible_laisse_le_lot_a_annuler(self):
        """Le fichier de la carte ne se lit pas — sans avoir disparu : on
        ne sait pas ce qu'il est, on réessaiera."""
        self._appliquer(-3.0)
        lot = batch.last_batch(self.store)
        vraie = Path.read_bytes

        def muette(chemin):
            if chemin.name == "B.XML" and "fichiers" not in chemin.parts:
                raise PermissionError("accès refusé")
            return vraie(chemin)

        with mock.patch.object(Path, "read_bytes", muette):
            fait = batch.undo(self.sd, lot)
        self.assertTrue(fait.pending)
        self.assertIsNotNone(batch.last_batch(self.store))

    def test_un_original_garde_perdu_referme_le_lot_illisible_le_laisse(
            self):
        """La copie gardée a disparu : plus rien à faire pour ce fichier,
        jamais — le lot se referme. Elle est seulement illisible pour
        l'instant (tenue par un autre programme) : on réessaiera."""
        self._appliquer(-3.0)
        lot = batch.last_batch(self.store)
        garde = lot.folder / "fichiers" / "SYNTHS/B.XML"
        vraie = Path.read_bytes

        def tenue(chemin):
            if chemin == garde:
                raise PermissionError("accès refusé")
            return vraie(chemin)

        with mock.patch.object(Path, "read_bytes", tenue):
            fait = batch.undo(self.sd, lot)
        self.assertEqual(fait.written, ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        self.assertTrue(fait.pending)
        self.assertIsNotNone(batch.last_batch(self.store))
        garde.unlink()
        suite = batch.undo(self.sd, batch.last_batch(self.store))
        ((rel, raison),) = suite.refused
        self.assertEqual(rel, "SYNTHS/B.XML")
        self.assertIn("remise impossible", raison)
        self.assertFalse(suite.pending)
        self.assertIsNone(batch.last_batch(self.store))

    def test_un_journal_sans_carte_vaut_pour_toutes(self):
        """Un lot écrit avant que le journal ne note sa carte s'annule où
        l'on est."""
        self._appliquer(-3.0)
        lot = batch.last_batch(self.store)
        journal = lot.folder / "journal.json"
        contenu = json.loads(journal.read_text(encoding="utf-8"))
        del contenu["card"]
        journal.write_text(json.dumps(contenu), encoding="utf-8")
        ancien = batch.last_batch(self.store, self.sd)
        self.assertIsNotNone(ancien)
        self.assertEqual(ancien.card, "")
        self.assertEqual(batch.undo(self.sd, ancien).written, self.rels)

    def test_onze_lots_dans_la_meme_seconde_gardent_leur_ordre(self):
        """« -10 » vient après « -9 », pas entre « -1 » et « -2 »."""
        for tour in range(11):
            self._appliquer(-0.5 if tour % 2 else 0.5, rels=["SYNTHS/A.XML"],
                            now=datetime(2026, 11, 28, 10, 0, 0))
        lots = batch.batches(self.store)
        self.assertEqual(lots[0].folder.name, "20261128-100000-11")
        self.assertEqual(lots[1].folder.name, "20261128-100000-10")
        self.assertEqual(lots[-1].folder.name, "20261128-100000-2")

    def test_un_lot_ne_s_annule_que_sur_sa_carte(self):
        """Le lot est noté avec sa carte. Sur une autre — une copie faite
        avant le lot, où chaque fichier est encore « tel qu'avant » —,
        l'annuler ne remettrait rien et le marquerait annulé : il n'aurait
        plus de retour sur la sienne."""
        self._appliquer(-3.0)
        lot = batch.last_batch(self.store)
        self.assertEqual(lot.card, str(self.root))
        ailleurs = Path(self._tmp.name) / "autre-carte"
        for rel in self.rels:
            cible = ailleurs / rel
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(self.avant[rel])
        autre = sdcard.SDCard(ailleurs)
        # Le dernier lot d'une carte n'est pas celui d'une autre.
        self.assertIsNone(batch.last_batch(self.store, autre))
        self.assertEqual(batch.last_batch(self.store, self.sd).folder,
                         lot.folder)
        with self.assertRaises(PermissionError) as refus:
            batch.undo(autre, lot)
        self.assertIn("autre carte", str(refus.exception))
        self.assertFalse(batch.batches(self.store)[0].undone)
        fait = batch.undo(self.sd, batch.last_batch(self.store, self.sd))
        self.assertEqual(fait.written, self.rels)

    def test_la_date_d_avant_revient(self):
        """Le Deluge n'avait pas encore reçu le lot : annulé, la copie de
        travail n'a plus rien à lui envoyer — le fichier retrouve aussi sa
        date."""
        ancien = 1_700_000_000_000_000_000
        for rel in self.rels:
            os.utime(self.sd.abs(rel), ns=(ancien, ancien))
        self._appliquer(-3.0)
        self.assertNotEqual(self.sd.abs(self.rels[0]).stat().st_mtime_ns,
                            ancien)
        batch.undo(self.sd, batch.last_batch(self.store))
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).stat().st_mtime_ns, ancien)

    def test_un_fichier_change_depuis_le_lot_est_laisse(self):
        self._appliquer(-3.0)
        retouche = self.sd.abs("SYNTHS/B.XML").read_bytes().replace(
            b"<transpose>0", b"<transpose>7")
        self.sd.abs("SYNTHS/B.XML").write_bytes(retouche)
        fait = batch.undo(self.sd, batch.last_batch(self.store))
        self.assertEqual(fait.written, ["SYNTHS/A.XML", "SYNTHS/C.XML"])
        ((rel, raison),) = fait.refused
        self.assertEqual(rel, "SYNTHS/B.XML")
        self.assertIn("changé depuis le lot", raison)
        self.assertEqual(self.sd.abs("SYNTHS/B.XML").read_bytes(), retouche)

    def test_deux_lots_s_annulent_l_un_apres_l_autre(self):
        self._appliquer(-3.0, now=datetime(2026, 11, 28, 10, 0, 0))
        entre = {rel: self.sd.abs(rel).read_bytes() for rel in self.rels}
        self._appliquer(-2.0, now=datetime(2026, 11, 28, 10, 5, 0))
        second = batch.last_batch(self.store)
        self.assertEqual(second.folder.name, "20261128-100500")
        batch.undo(self.sd, second)
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), entre[rel])
        premier = batch.last_batch(self.store)
        self.assertEqual(premier.folder.name, "20261128-100000")
        batch.undo(self.sd, premier)
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])
        self.assertIsNone(batch.last_batch(self.store))

    def test_un_lot_annule_ne_l_est_pas_deux_fois(self):
        self._appliquer(-3.0)
        lot = batch.last_batch(self.store)
        batch.undo(self.sd, lot)
        self.assertTrue(batch.batches(self.store)[0].undone)
        self.assertIsNone(batch.last_batch(self.store))
        # Le rejouer quand même : les fichiers sont déjà tels qu'avant le
        # lot — rien à remettre, rien à dire, rien ne bouge.
        encore = batch.undo(self.sd, lot)
        self.assertEqual((encore.written, encore.refused), ([], []))
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), self.avant[rel])

    def test_la_carte_en_lecture_seule_refuse(self):
        self._appliquer(-3.0)
        apres = {rel: self.sd.abs(rel).read_bytes() for rel in self.rels}
        fermee = sdcard.SDCard(self.root, read_only=True)
        with self.assertRaises(PermissionError):
            batch.undo(fermee, batch.last_batch(self.store))
        for rel in self.rels:
            self.assertEqual(self.sd.abs(rel).read_bytes(), apres[rel])

    def test_un_journal_abime_ne_casse_rien(self):
        self._appliquer(-3.0, now=datetime(2026, 11, 28, 10, 0, 0))
        self._appliquer(-1.0, now=datetime(2026, 11, 28, 10, 5, 0))
        (self.store / "20261128-100500" / "journal.json").write_text(
            "{ pas du json", encoding="utf-8")
        (self.store / "notes.txt").write_text("rien", encoding="utf-8")
        lots = batch.batches(self.store)
        self.assertEqual([lot.folder.name for lot in lots],
                         ["20261128-100000"])
        self.assertEqual(batch.batches(self.store / "absent"), [])


class TestLaCopieDeTravailLeVoit(_LotCase):
    """La taille d'un fichier ne change pas : c'est sa date qui dit à la
    synchronisation qu'il est à envoyer."""

    def test_un_lot_est_a_envoyer_puis_plus_rien_apres_l_annulation(self):
        ancien = 1_700_000_000_000_000_000
        for rel in self.rels + ["KITS/K.XML"]:
            os.utime(self.sd.abs(rel), ns=(ancien, ancien))
        local = cardsync.scan_local(self.root)
        carte = cardsync.FolderCard(self.root).walk()
        manifeste = {
            rel: cardsync.Record(rel, carte[rel].size, carte[rel].date,
                                 carte[rel].time, fichier.size,
                                 fichier.mtime_ns)
            for rel, fichier in local.items() if rel in carte}

        def a_envoyer() -> list[str]:
            plan = cardsync.plan_sync(carte, cardsync.scan_local(self.root),
                                      manifeste)
            return sorted(a.rel for a in plan.of("push"))

        self.assertEqual(a_envoyer(), [])
        self._appliquer(-3.0)
        self.assertEqual(a_envoyer(), self.rels)
        batch.undo(self.sd, batch.last_batch(self.store))
        self.assertEqual(a_envoyer(), [])


if __name__ == "__main__":
    unittest.main()
