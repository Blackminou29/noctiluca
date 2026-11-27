# -*- coding: utf-8 -*-
"""Tests du guide du studio (:mod:`delugeapp.core.guide`).

Le guide lit un morceau — son ton, ses accords, ses motifs, son jeu —,
relève ce qui accroche, et **juge** : erreur probable, à écouter, voulu, ou
simple réglage. Sa compétence se mesure ici : il doit se taire sur de la
musique juste, retrouver les erreurs qu'on y glisse, et reconnaître un
procédé pour ce qu'il est.

Sans carte réelle ni Qt. Les cas « à la manière de sa carte » viennent de
``aides_guide`` ; un dernier banc lit ses vrais morceaux quand le dossier
est là — jamais sur GitHub.

    python -m unittest tests.test_guide -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

# Les aides partagées (``tests/aides_guide.py``), par leur nom : ``unittest
# discover -s tests`` charge les modules à plat, pytest en paquet. Elles
# posent le bac à sable avant tout import de ``delugeapp``.
_DOSSIER = str(Path(__file__).resolve().parent)
if _DOSSIER not in sys.path:
    sys.path.insert(0, _DOSSIER)
import aides_guide as cas                                    # noqa: E402
from aides_guide import notes, piste, projet                 # noqa: E402

from delugeapp.core import atelier, guide                    # noqa: E402


def _motifs(lu, p, partie, genre=None):
    track = piste(p, partie)
    trouves = lu.motifs.get((track.uid, "A"), [])
    return [m for m in trouves if genre is None or m.kind == genre]


# --------------------------------------------------------------------------- #
# Lire
# --------------------------------------------------------------------------- #

class TestLeGuideLitLeMorceau(unittest.TestCase):
    """Le ton entendu, les accords, les rôles, les motifs, le jeu."""

    def test_le_ton_entendu_sous_une_gamme_d_usine(self):
        p = cas.gamme_d_usine()
        lu = guide.read(p)
        self.assertEqual((lu.key.root, lu.key.scale), (5, "mineur"))
        self.assertFalse(lu.declared_fits)
        self.assertGreater(lu.key.confidence, 0.0)

    def test_un_morceau_dans_sa_gamme_y_reste(self):
        """Une gamme majeure et sa relative mineure ont les mêmes notes :
        c'est la tonique — la basse, les notes tenues — qui les départage,
        et à égalité la gamme enregistrée l'emporte."""
        la_mineur = projet([
            ("Basse", 4, notes((0, 8, 45), (16, 8, 41), (32, 8, 48),
                               (48, 8, 43))),
            ("Accords", 4, notes((0, 16, 57), (0, 16, 60), (0, 16, 64),
                                 (16, 16, 57), (16, 16, 60), (16, 16, 65),
                                 (32, 16, 55), (32, 16, 60), (32, 16, 64),
                                 (48, 16, 55), (48, 16, 59), (48, 16, 62))),
        ], racine=57, gamme="mineur")
        lu = guide.read(la_mineur)
        self.assertEqual((lu.key.root, lu.key.scale), (9, "mineur"))
        self.assertTrue(lu.declared_fits)

    def test_la_tonique_depart_deux_gammes_de_memes_notes(self):
        """Les notes de do majeur, autour de la : la mineur — même si le
        morceau se déclare en do majeur, dont rien ne sort."""
        p = projet([
            ("Basse", 2, notes((0, 12, 45), (16, 12, 45), (28, 4, 40))),
            ("Mélodie", 2, notes((0, 4, 69), (4, 4, 72), (8, 4, 76),
                                 (12, 4, 74), (16, 8, 69), (24, 8, 64))),
        ], racine=48, gamme="majeur")
        lu = guide.read(p)
        self.assertEqual((lu.key.root, lu.key.scale), (9, "mineur"))
        self.assertTrue(lu.declared_fits)

    def test_seize_notes_d_ostinato_font_un_motif(self):
        p = cas.gamme_d_usine()
        lu = guide.read(p)
        ostinatos = _motifs(lu, p, "Mélodie", "ostinato")
        self.assertEqual(len(ostinatos), 1)
        self.assertEqual(ostinatos[0].count, 16)
        self.assertEqual(len(ostinatos[0].notes), 16)
        # Une note répétée n'est pas « une période d'un pas » : le motif
        # est l'ostinato, et lui seul.
        self.assertEqual(_motifs(lu, p, "Mélodie"), ostinatos)
        # Seize notes, une décision.
        self.assertEqual(lu.decisions(piste(p, "Mélodie").uid, "A", 5), 1)

    def test_une_figure_transposee_est_reconnue(self):
        p = cas.figure_transposee()
        lu = guide.read(p)
        figures = _motifs(lu, p, "Mélodie", "transposition")
        self.assertEqual(len(figures), 1, figures)
        figure = figures[0]
        self.assertEqual(figure.shift, -2)
        self.assertEqual(figure.count, 3)
        # Les notes de la seconde mesure, si bémol compris, en font partie.
        self.assertIn((58, 17.0), figure.notes)
        self.assertNotIn((60, 1.0), figure.notes)

    def test_une_figure_a_moitie_reprise_n_est_pas_une_transposition(self):
        """Quatre notes sur cinq retrouvées un ton plus haut : une
        ressemblance, pas une figure rejouée — il faut la reprendre
        entière. Une fausse note fait vite ressembler quatre notes à
        quatre autres."""
        figure = (60, 64, 67, 72, 76)
        reprise = (62, 66, 70, 74, 78)       # +2, +2, +3, +2, +2
        melodie = [(pas, 1, h) for pas, h in enumerate(figure)] \
            + [(16 + pas, 1, h) for pas, h in enumerate(reprise)]
        p = projet([("Mélodie", 2, notes(*melodie))])
        self.assertEqual(_motifs(guide.read(p), p, "Mélodie",
                                 "transposition"), [])

    def test_une_gamme_choisie_ne_bascule_pas_pour_une_note_tenue(self):
        """La mineur, réglé par quelqu'un — pas la gamme d'usine. Un si
        bémol tenu une mesure pèse plus que les rares si du morceau : le
        ton reste la mineur, et c'est le si bémol qui en sort. (Trois
        erreurs glissées sur soixante-six retournaient le ton, le 25
        novembre 2026.)"""
        accords = ((0, 16, 57), (0, 16, 60), (0, 16, 64),
                   (16, 16, 55), (16, 16, 58), (16, 16, 62),
                   (32, 16, 53), (32, 16, 57), (32, 16, 60),
                   (48, 16, 52), (48, 16, 55), (48, 8, 59))
        p = projet([("Accords", 4, notes(*accords)),
                    ("Basse", 4, notes((0, 8, 45), (16, 8, 43), (32, 8, 41),
                                       (48, 8, 40)))],
                   racine=57, gamme="mineur")
        lu = guide.read(p)
        self.assertEqual((lu.key.root, lu.key.scale), (9, "mineur"))
        self.assertFalse(lu.declared_fits)

    def test_un_arpege_en_miroir(self):
        p = cas.basse_contre_arpege()
        lu = guide.read(p)
        self.assertTrue(_motifs(lu, p, "Arpège", "miroir"))
        # Les tierces d'un arpège se suivent d'un pas : ce n'est pas « une
        # figure transposée d'une tierce » (lu ainsi dans SONG047, à tort,
        # le 25 novembre 2026). Une basse qui change de note non plus.
        self.assertEqual(_motifs(lu, p, "Arpège", "transposition"), [])
        self.assertEqual(_motifs(lu, p, "Basse", "transposition"), [])
        # Le si bémol de l'arpège : quatre notes, une décision — le miroir
        # et la répétition les tiennent ensemble.
        self.assertEqual(lu.decisions(piste(p, "Arpège").uid, "A", 10), 1)
        # Le si bécarre de la basse : seize notes, une décision aussi.
        self.assertEqual(lu.decisions(piste(p, "Basse").uid, "A", 11), 1)

    def test_des_notes_sans_lien_sont_autant_de_decisions(self):
        p = projet([("Mélodie", 2, notes((0, 2, 60), (3, 1, 67), (7, 3, 60),
                                         (12, 2, 65), (17, 2, 60),
                                         (22, 5, 62)))])
        lu = guide.read(p)
        self.assertEqual(lu.decisions(piste(p, "Mélodie").uid, "A", 0), 3)

    def test_un_clip_joue_a_la_main_se_reconnait(self):
        p = cas.joue_a_la_main()
        lu = guide.read(p)
        self.assertGreater(lu.played[(piste(p, "Mélodie").uid, "A")], 0.3)
        self.assertEqual(lu.played[(piste(p, "Basse").uid, "A")], 0.0)

    def test_les_roles_des_pistes(self):
        p = cas.basse_contre_arpege()
        lu = guide.read(p)
        self.assertEqual({lu.roles[t.uid] for t in p.tracks},
                         {"Batterie", "Basse", "Arpège"})

    def test_les_accords_se_lisent_sans_supposer_la_gamme(self):
        """Un accord de mi majeur dans un morceau en la mineur se lit mi
        majeur, pas l'accord de la gamme qui lui ressemble le plus."""
        p = projet([("Accords", 4, notes(
            (0, 16, 57), (0, 16, 60), (0, 16, 64),        # la mineur
            (16, 16, 53), (16, 16, 57), (16, 16, 60),     # fa majeur
            (32, 16, 52), (32, 16, 56), (32, 16, 59),     # mi majeur
            (48, 16, 57), (48, 16, 60), (48, 16, 64)))],
            racine=57, gamme="mineur")
        lu = guide.read(p)
        self.assertEqual([(c.root, c.quality) for c in lu.chords[0]],
                         [(9, "min"), (5, "maj"), (4, "maj"), (9, "min")])

    def test_un_accord_de_deux_notes_prend_la_plus_presente_pour_fondamentale(
            self):
        """Fa et la bémol : fa mineur sans sa quinte, pas ré bémol majeur
        sans sa fondamentale — c'est fa qu'on entend partout."""
        accords = guide.read(cas.gamme_d_usine()).chords[0]
        self.assertEqual((accords[0].root, accords[0].quality), (5, "min"))

    def test_quand_la_gamme_declaree_convient_le_ton_en_est_un_mode(self):
        """Mi, la, si sous une gamme de do majeur qui les contient : mi
        phrygien — un mode de la gamme réglée sur la machine —, pas un mi
        mineur qui supposerait un fa dièse que personne n'a joué."""
        p = projet([("Basse", 2, notes((0, 16, 40), (16, 8, 45),
                                       (24, 8, 47))),
                    ("Mélodie", 2, notes((0, 4, 64), (4, 4, 69), (8, 8, 71),
                                         (16, 16, 64)))],
                   racine=48, gamme="majeur")
        lu = guide.read(p)
        self.assertTrue(lu.declared_fits)
        self.assertEqual((lu.key.root, lu.key.scale), (4, "phrygien"))

    def test_une_mesure_sans_accord_net_le_dit(self):
        p = projet([("Mélodie", 1, notes((0, 1, 60)))])
        accords = guide.read(p).chords[0]
        self.assertEqual(len(accords), 1)
        self.assertIsNone(accords[0])

    def test_un_clip_vide_ou_d_une_demi_mesure_ne_fait_rien_lever(self):
        p = projet([("Mélodie", 1, []), ("Basse", 1, notes((0, 1, 36))),
                    ("Batterie", 1, {})])
        p.tracks[1].clips[0].loop = 8.0
        vide = atelier.Project()
        for projet_ in (p, vide):
            lu = guide.read(projet_)
            self.assertIsNotNone(lu.key)
        self.assertEqual(guide.read(vide).motifs, {})

    def _lectures(self):
        """Espionne la recherche des motifs : le nombre de notes qu'elle
        compare entre elles, à chaque appel."""
        from delugeapp.core.guide import reading

        vues = []
        vraie = reading._lags

        def espion(events, steps):
            vues.append(len(events))
            return vraie(events, steps)

        reading._lags = espion
        self.addCleanup(setattr, reading, "_lags", vraie)
        reading._CACHE.clear()
        self.addCleanup(reading._CACHE.clear)
        return reading, vues

    def test_un_long_clip_se_lit_par_passages(self):
        """Un fichier MIDI importé dans un clip — 64 mesures, 2 000 notes —
        gelait l'écran deux secondes à chaque geste, et 38 pour 8 000 notes
        (mesuré le 25 novembre 2026) : la recherche des motifs comparait
        chaque note à toutes les autres. Un long clip se lit par passages
        — ses mesures, coupées en deux tant qu'elles portent trop de notes
        —, et le guide y entend la même chose."""
        reading, vues = self._lectures()
        court = cas.figure_transposee()
        melodie = cas.piste(court, "Mélodie").clips[0]
        long_ = cas.figure_transposee()
        clip = cas.piste(long_, "Mélodie").clips[0]
        clip.bars = 64
        clip.events = notes(*[
            (e.start + 32 * tour, e.length, e.note)
            for tour in range(32) for e in melodie.events])
        # Une note restée après la fin du clip se lit avec la dernière
        # mesure, comme dans un clip court.
        clip.events += notes((64 * 16 + 3, 1, 60))
        long_.sections[0].bars = 64
        self.assertGreater(len(clip.events), 3 * reading.PASSAGE_NOTES)

        lu = guide.read(long_)
        self.assertTrue(vues)
        self.assertLessEqual(max(vues), reading.PASSAGE_NOTES, vues)
        # Chaque passage se lit comme le clip court : la figure déplacée
        # d'un ton y est reconnue, ses notes désignées à leur vraie place.
        figures = _motifs(lu, long_, "Mélodie", "transposition")
        siennes = {(int(e.note), round(float(e.start), 3))
                   for e in clip.events}
        for figure in figures:
            self.assertLessEqual(figure.notes | figure.source, siennes)
        for cote in ("notes", "source"):
            self.assertTrue(any(debut >= 32 * 31 for f in figures
                                for _hauteur, debut in getattr(f, cote)),
                            "le dernier passage, %s" % cote)
        self.assertEqual(
            [(f.kind, f.verdict) for f in guide.find(long_, lu)],
            [(f.kind, f.verdict) for f in _constats(court)])
        # Deux notes de deux passages (seize mesures chacun, ici) ne sont
        # pas la même décision.
        classes = lu.classes[(cas.piste(long_, "Mélodie").uid, "A")]
        self.assertNotEqual(classes[(58, 17.0)], classes[(58, 17.0 + 32 * 8)])
        self.assertIn((60, 64 * 16 + 3.0), classes)

    def test_un_passage_trop_fourni_se_coupe_en_deux(self):
        """Huit mesures de cinquante notes : deux passages de quatre mesures,
        où les motifs se cherchent encore."""
        reading, vues = self._lectures()
        p = projet([("Arpège", 8, notes(*[
            (mesure * 16 + rang * 0.32, 0.25, 48 + (rang * 5) % 24)
            for mesure in range(8) for rang in range(50)]))])
        lu = guide.read(p)
        # Le second passage, identique au premier, se relit de mémoire.
        self.assertEqual(vues, [200])
        motifs = lu.motifs[(cas.piste(p, "Arpège").uid, "A")]
        self.assertTrue(any(debut >= 64 for m in motifs
                            for _hauteur, debut in m.notes), motifs)

    def test_une_mesure_trop_fournie_ne_gele_rien(self):
        """Trois cents notes dans une seule mesure : rien à y chercher, et
        rien n'est comparé — chaque note y reste sa propre décision."""
        reading, vues = self._lectures()
        p = projet([("Mélodie", 1, notes(*[
            (rang * 16.0 / 300, 0.05, 48 + rang % 24)
            for rang in range(300)]))])
        lu = guide.read(p)
        self.assertEqual([n for n in vues if n > reading.PASSAGE_NOTES], [])
        uid = cas.piste(p, "Mélodie").uid
        self.assertEqual(lu.motifs[(uid, "A")], [])
        self.assertEqual(len(set(lu.classes[(uid, "A")].values())), 300)
        guide.analyse(p)                        # et rien ne lève


# --------------------------------------------------------------------------- #
# Relever et juger
# --------------------------------------------------------------------------- #

def _constats(p, **filtre):
    """Les constats du projet, filtrés par attributs (``verdict=…``)."""
    trouves = guide.find(p, guide.read(p))
    return [f for f in trouves
            if all(getattr(f, cle) == valeur
                   for cle, valeur in filtre.items())]


#: Une mélodie en do majeur, sage, sur deux mesures : de quoi y glisser une
#: seule chose à la fois.
_SAGE = ((0, 2, 60), (2, 2, 62), (4, 2, 64), (6, 2, 67), (8, 4, 72),
         (12, 2, 67), (14, 2, 64), (16, 2, 65), (18, 2, 64), (20, 2, 62),
         (22, 2, 60), (24, 4, 62), (28, 4, 59))
_ACCORDS = ((0, 16, 48), (0, 16, 52), (0, 16, 55),
            (16, 16, 43), (16, 16, 47), (16, 16, 50))


def _sage(melodie=_SAGE, accords=_ACCORDS, basse=None, **style):
    pistes = [("Mélodie", 2, notes(*melodie)),
              ("Accords", 2, notes(*accords))]
    if basse is not None:
        pistes.append(("Basse", 2, notes(*basse)))
    return projet(pistes, **style)


class TestLeGuideReleveEtJuge(unittest.TestCase):
    """Chaque détecteur, son cas « erreur » et son cas « choix »."""

    def test_un_morceau_sage_ne_fait_rien_relever(self):
        self.assertEqual(_constats(_sage()), [])

    # -- la gamme --------------------------------------------------------- #

    def test_une_gamme_d_usine_est_un_reglage_pas_trente_fautes(self):
        p = cas.gamme_d_usine()
        constats = _constats(p)
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("gamme", guide.SETTING)])
        constat = constats[0]
        self.assertEqual(constat.notes, [])
        self.assertIn("Fa mineur", constat.title + constat.text)
        self.assertIn("Do majeur", constat.text)

    # -- une note hors du ton --------------------------------------------- #

    def test_un_demi_ton_isole_sur_un_temps_fort_est_une_erreur(self):
        faux = list(_SAGE)
        faux[4] = (8, 4, 73)                 # do dièse, tenu, sur le temps
        constats = _constats(_sage(faux))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("hors_ton", guide.ERROR)])
        constat = constats[0]
        self.assertEqual(constat.notes, [(73, 8.0)])
        self.assertEqual(constat.clip, "A")
        self.assertGreater(constat.confidence, 0.6)
        self.assertTrue(constat.doubts and constat.reasons)

    def test_une_fausse_note_sur_le_temps_n_est_pas_une_approche(self):
        """Do dièse sur le troisième temps, puis do sur une croche : la
        seconde ne « reçoit » pas la première — une note d'approche mène à
        un temps plus fort qu'elle, pas l'inverse."""
        faux = list(_SAGE)
        faux[4:6] = [(8, 2, 73), (10, 2, 72), (12, 2, 67)]
        constats = _constats(_sage(faux))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("hors_ton", guide.ERROR)])

    def test_un_morceau_qui_sort_souvent_du_ton_n_a_pas_d_erreur_probable(
            self):
        """Mesuré sur 268 boucles de musique publiée (Lakh MIDI) : une sur
        deux portait une « erreur probable », presque toujours une note
        hors du ton parmi d'autres. Dans un morceau qui sort du ton à
        quatre endroits, de trois hauteurs, c'est un langage : chaque note
        reste à écouter, aucune n'est une erreur probable."""
        quatre = list(_SAGE)
        quatre[2] = (4, 2, 66)               # fa dièse, contre le sol
        quatre[4] = (8, 4, 73)               # do dièse, tenu
        quatre[8] = (18, 2, 70)              # si bémol
        quatre[11] = (24, 4, 63)             # mi bémol, contre le ré
        constats = _constats(_sage(quatre))
        self.assertEqual(sorted((f.kind, f.verdict) for f in constats),
                         [("degre_double", guide.LISTEN)] * 2
                         + [("hors_ton", guide.LISTEN)] * 2)
        for constat in constats:
            self.assertTrue(any("sort du ton à 4 endroits" in raison
                                for raison in constat.excuses),
                            constat.excuses)
        # À trois endroits, pas encore : la note seule d'un morceau sage
        # reste l'erreur probable d'un débutant.
        trois = list(_SAGE)
        trois[0] = (0, 2, 61)
        trois[4] = (8, 4, 75)
        trois[11] = (24, 4, 68)
        self.assertEqual([f.verdict for f in _constats(_sage(trois))],
                         [guide.ERROR] * 3)
        # Quatre endroits, mais de deux hauteurs seulement, chacune deux
        # fois : ni un langage, ni une couleur — quatre erreurs probables.
        deux = list(_SAGE)
        deux[0] = (0, 2, 61)
        deux[1] = (2, 2, 63)
        deux[2] = (4, 2, 73)
        deux[4] = (8, 4, 75)
        self.assertEqual([f.verdict for f in _constats(_sage(deux))],
                         [guide.ERROR] * 4)

    def test_la_meme_note_hors_du_ton_a_trois_endroits_est_une_couleur(self):
        """Même mesure : « Fa dièse hors du ton », onze fois dans une même
        boucle, chaque fois « seule ». Une note qui revient à trois endroits
        du morceau est une couleur, à écouter ; deux fois, deux erreurs
        probables."""
        couleur = list(_SAGE)
        couleur[0] = (0, 2, 61)
        couleur[4] = (8, 4, 73)
        couleur[11] = (24, 4, 61)
        constats = _constats(_sage(couleur))
        self.assertEqual([f.verdict for f in constats], [guide.LISTEN] * 3)
        for constat in constats:
            self.assertTrue(any("revient à 3 endroits" in raison
                                for raison in constat.excuses),
                            constat.excuses)
        deux = list(_SAGE)
        deux[0] = (0, 2, 61)
        deux[11] = (24, 4, 61)
        self.assertEqual([f.verdict for f in _constats(_sage(deux))],
                         [guide.ERROR] * 2)

    def test_une_note_de_passage_est_voulue(self):
        """Ré, ré dièse, mi : un demi-ton bref entre deux notes voisines,
        hors du temps."""
        passage = list(_SAGE)
        passage[1:3] = [(2, 1, 62), (3, 1, 63), (4, 2, 64)]
        constats = _constats(_sage(passage))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("hors_ton", guide.MEANT)])
        self.assertIn("passage", constats[0].technique)
        self.assertEqual(constats[0].notes, [(63, 3.0)])

    def test_une_note_d_approche_est_voulue(self):
        """La basse qui marche : au dernier temps de la mesure, un demi-ton
        sous la note du premier temps suivant. Les morceaux que
        l'application compose en downtempo et en lofi en sont pleins."""
        basse = ((0, 3.6, 36), (4, 3.6, 40), (8, 3.6, 43), (12, 3.6, 37),
                 (16, 3.6, 38), (20, 3.6, 43), (24, 3.6, 47), (28, 3.6, 37))
        constats = _constats(_sage(basse=basse))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("hors_ton", guide.MEANT)])
        self.assertIn("approche", constats[0].technique)
        # Le do dièse monte au ré, puis — le clip boucle — descend au do.
        self.assertEqual(sorted(constats[0].notes),
                         [(37, 12.0), (37, 28.0)])

    def test_une_basse_qui_marche_ne_fait_relever_aucune_faute(self):
        """La basse d'un morceau que l'application a composé en downtempo
        (forme reprise d'un morceau de sa carte) : quatre noires par
        mesure, la dernière menant à la suivante par un demi-ton — ou par
        un ton, sous la tonique. Lue le 25 novembre 2026 comme « trois
        erreurs probables » et « une figure transposée d'une quinte »."""
        marche = (36, 40, 43, 46, 47, 50, 53, 41, 40, 43, 47, 44, 45, 48,
                  52, 46)
        basse = [(4 * rang, 3.58, hauteur)
                 for rang, hauteur in enumerate(marche)]
        accords = ((0, 16, 60), (0, 16, 64), (0, 16, 67), (0, 16, 71),
                   (16, 16, 59), (16, 16, 62), (16, 16, 65), (16, 16, 69),
                   (32, 16, 59), (32, 16, 62), (32, 16, 64), (32, 16, 67),
                   (48, 16, 60), (48, 16, 64), (48, 16, 67), (48, 16, 69))
        p = projet([("Accords", 4, notes(*accords)),
                    ("Basse", 4, notes(*basse))])
        lu = guide.read(p)
        self.assertEqual(_motifs(lu, p, "Basse", "transposition"), [])
        constats = guide.find(p, lu)
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("hors_ton", guide.MEANT)])
        self.assertIn("approche", constats[0].technique)
        self.assertEqual(sorted(constats[0].notes),
                         [(44, 44.0), (46, 12.0), (46, 60.0)])

    def test_un_ostinato_chromatique_est_voulu(self):
        """Une note hors du ton, répétée à intervalle régulier, que rien ne
        contredit : une couleur, pas huit fautes."""
        melodie = list(_SAGE) + [(pas, 1, 87) for pas in range(1, 32, 4)]
        constats = _constats(_sage(melodie))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("hors_ton", guide.MEANT)])
        self.assertEqual(len(constats[0].notes), 8)
        self.assertTrue(constats[0].technique)

    def test_une_note_repetee_qui_change_le_ton_devient_un_reglage(self):
        """Huit fa dièse pour un seul fa : le morceau n'est plus en do
        majeur mais dans la gamme de sol, et c'est le fa qui détonne."""
        melodie = list(_SAGE) + [(pas, 1, 90) for pas in range(1, 32, 4)]
        constats = _constats(_sage(melodie))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("hors_ton", guide.ERROR),
                          ("gamme", guide.SETTING)])
        self.assertEqual(constats[0].notes, [(65, 16.0)])

    def test_une_figure_transposee_est_voulue(self):
        constats = _constats(cas.figure_transposee())
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("hors_ton", guide.MEANT)])
        self.assertIn("figure transposée", constats[0].technique)
        self.assertIn("un ton", constats[0].technique)

    def test_une_fausse_note_dans_un_accord_n_est_pas_une_figure(self):
        """La mineur 7 joué avec un do dièse : l'accord obtenu, la 7, est la
        copie exacte du sol 7 qui suit, un ton plus haut — quatre notes
        pour quatre. Ce n'est pas « une figure transposée » pour autant :
        dans un accord, une note seule qui sort du ton reste à écouter."""
        accords = ((0, 16, 57), (0, 16, 61), (0, 16, 64), (0, 16, 67),
                   (16, 16, 55), (16, 16, 59), (16, 16, 62), (16, 16, 65),
                   (32, 16, 53), (32, 16, 57), (32, 16, 60), (32, 16, 64),
                   (48, 16, 55), (48, 16, 59), (48, 16, 62), (48, 16, 65))
        p = projet([("Accords", 4, notes(*accords)),
                    ("Basse", 4, notes((0, 8, 45), (16, 8, 43), (32, 8, 41),
                                       (48, 8, 43)))],
                   racine=57, gamme="mineur")
        self.assertTrue(_motifs(guide.read(p), p, "Accords",
                                "transposition"),
                        "le cas ne ressemble plus à une figure transposée")
        constats = _constats(p)
        self.assertEqual([f.kind for f in constats], ["hors_ton"])
        self.assertIn(constats[0].verdict, (guide.ERROR, guide.LISTEN))
        self.assertEqual(constats[0].notes, [(61, 0.0)])

    # -- deux versions d'un même degré ------------------------------------ #

    def test_une_basse_contre_un_arpege_est_a_ecouter(self):
        p = cas.basse_contre_arpege()
        constats = _constats(p)
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("degre_double", guide.LISTEN)])
        constat = constats[0]
        self.assertEqual({constat.uid, constat.other},
                         {piste(p, "Basse").uid, piste(p, "Arpège").uid})
        # Les deux notes qui se contredisent sont nommées.
        self.assertIn("Sib", constat.text)
        self.assertIn("Si ", constat.text + " ")
        self.assertTrue(constat.doubts)
        self.assertTrue(constat.excuses)

    def test_un_frottement_isole_est_une_erreur(self):
        """Un seul fa dièse, long, contre le fa que tient l'accord, une
        neuvième mineure plus bas."""
        faux = list(_SAGE)
        faux[7] = (16, 4, 66)
        accords = ((0, 16, 48), (0, 16, 52), (0, 16, 55),
                   (16, 16, 53), (16, 16, 57), (16, 16, 60))
        constats = _constats(_sage(faux, accords))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("degre_double", guide.ERROR)])
        self.assertEqual(constats[0].notes, [(66, 16.0)])

    # -- la basse et l'accord ---------------------------------------------- #

    def test_une_basse_qui_frotte_contre_l_accord_est_a_ecouter(self):
        """Un si à la basse sous l'accord de do majeur, au premier temps :
        à un demi-ton de sa fondamentale, et sans former avec lui un accord
        dont la basse serait la fondamentale."""
        basse = ((0, 8, 35), (8, 8, 43), (16, 8, 43), (24, 8, 38))
        constats = _constats(_sage(basse=basse))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("basse_accord", guide.LISTEN)])
        self.assertEqual(constats[0].notes, [(35, 0.0)])

    def test_une_basse_qui_fait_la_fondamentale_d_un_accord_plus_grand(self):
        """Les nappes que l'application compose omettent la fondamentale :
        do mi sol si au clavier, la à la basse, c'est la mineur 9 — et do
        sous mi sol si ré, do majeur 9, malgré le demi-ton do-si. Relevé à
        tort 69 fois sur 66 morceaux composés, le 25 novembre 2026."""
        accords = ((0, 16, 60), (0, 16, 64), (0, 16, 67), (0, 16, 71),
                   (16, 16, 64), (16, 16, 67), (16, 16, 71), (16, 16, 74))
        basse = ((0, 8, 45), (8, 8, 45), (16, 8, 36), (24, 8, 36))
        self.assertEqual(_constats(_sage(accords=accords, basse=basse)), [])

    def test_une_basse_a_un_ton_de_l_accord_ne_dit_rien(self):
        """Sol si ré sur un la : un accord de onzième, courant. Et sur un
        fa — sol 7, la septième à la basse : rien ne frotte, rien à
        dire."""
        for grave in (45, 41):
            basse = ((0, 8, 36), (8, 8, 43), (16, 8, grave), (24, 8, 43))
            self.assertEqual(_constats(_sage(basse=basse)), [], grave)

    def test_une_pedale_de_basse_n_est_pas_une_faute(self):
        """La basse tient le do sous l'accord de sol : une pédale."""
        basse = ((0, 16, 36), (16, 16, 36))
        self.assertEqual(_constats(_sage(basse=basse)), [])

    # -- les notes trop brèves --------------------------------------------- #

    def test_un_effleurement_colle_a_sa_voisine_est_une_erreur(self):
        brosse = list(_SAGE) + [(8.1, 0.12, 71)]
        constats = _constats(_sage(brosse))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("effleurement", guide.ERROR)])
        self.assertEqual(constats[0].notes, [(71, 8.1)])

    def test_une_note_effleuree_hors_du_ton_n_est_relevee_qu_une_fois(self):
        """Le pad d'à côté est souvent hors du ton : c'est un effleurement,
        pas — en plus — une fausse note."""
        brosse = list(_SAGE) + [(8.1, 0.12, 73)]
        constats = _constats(_sage(brosse))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("effleurement", guide.ERROR)])

    def test_quatre_notes_breves_dans_un_clip_sont_une_maniere_de_jouer(
            self):
        """Sur la musique publiée, les « notes effleurées » venaient par
        grappes — onze, neuf, huit dans un même clip : des notes
        d'ornement, pas des pads effleurés. Une, deux, trois restent des
        erreurs probables ; à quatre, c'est une manière de jouer, dite une
        fois."""
        ligne = [(pas, 2, (60, 64, 67, 72, 71, 67, 64, 62)[pas // 4 % 8])
                 for pas in range(0, 64, 4)]

        def ornee(combien):
            ajout = [(ligne[2 + rang * 3][0] - 0.15, 0.12,
                      ligne[2 + rang * 3][2] - 2) for rang in range(combien)]
            return _constats(projet([("Mélodie", 4,
                                      notes(*(ligne + ajout)))]))

        self.assertEqual([(f.kind, f.verdict) for f in ornee(3)],
                         [("effleurement", guide.ERROR)] * 3)
        constats = ornee(4)
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("effleurement", guide.MEANT)])
        self.assertEqual(len(constats[0].notes), 4)
        self.assertTrue(constats[0].technique)
        self.assertIn("4 notes", constats[0].text)

    def test_un_double_declenchement_est_une_erreur(self):
        double = list(_SAGE) + [(8.2, 3, 72)]
        constats = _constats(_sage(double))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("double", guide.ERROR)])

    def test_deux_coups_doubles_dans_une_batterie_sont_a_ecouter(self):
        """Deux charleys à un quart de pas, deux fois dans la mesure : un
        rebond du pad, ou un effet ? Une fois, c'est une erreur probable ;
        trois, un roulement, et le guide se tait."""
        def batterie(cases):
            p = _sage()
            p.tracks.append(atelier.AtelierTrack(uid=p.new_uid(), kind="kit",
                                                 part="Batterie"))
            clip = atelier.AtelierClip(key="A", bars=1)
            clip.pattern = atelier.rhythm.Pattern(name="", steps=16)
            for case in cases:
                clip.pattern.add("HATC", atelier.rhythm.Step(pos=case))
            p.tracks[-1].clips.append(clip)
            p.sections[0].cells[p.tracks[-1].uid] = "A"
            return [(f.kind, f.verdict) for f in _constats(p)]

        droit = [0, 2, 4, 6, 8, 10, 12, 14]
        self.assertEqual(batterie(droit), [])
        self.assertEqual(batterie(droit + [4.25]),
                         [("double", guide.ERROR)])
        self.assertEqual(batterie(droit + [4.25, 12.25]),
                         [("double", guide.LISTEN)] * 2)
        self.assertEqual(batterie(droit + [0.25, 4.25, 8.25, 12.25]), [])

    def test_une_note_breve_qui_revient_a_chaque_mesure_est_voulue(self):
        """Une note de quelques millisecondes au même endroit de chaque
        mesure : une figure, pas un pad effleuré."""
        figure = [(pas, 2, (60, 62, 64, 67)[pas // 4 % 4])
                  for pas in range(0, 64, 4)] \
            + [(3 + 16 * mesure, 0.2, 67) for mesure in range(4)]
        p = projet([("Mélodie", 4, notes(*figure))])
        self.assertEqual(_constats(p), [])
        seule = figure[:16] + [(3, 0.2, 67)]
        constats = _constats(projet([("Mélodie", 4, notes(*seule))]))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("effleurement", guide.LISTEN)])

    def test_des_notes_breves_dans_une_figure_sont_voulues(self):
        p = cas.joue_a_la_main()
        constats = _constats(p)
        self.assertNotIn(guide.ERROR, [f.verdict for f in constats])
        self.assertNotIn("effleurement",
                         [f.kind for f in constats
                          if f.verdict != guide.MEANT])
        jeu = [f for f in constats if f.kind == "jeu"]
        self.assertEqual([f.verdict for f in jeu], [guide.MEANT])
        self.assertEqual(jeu[0].uid, piste(p, "Mélodie").uid)

    # -- la grille --------------------------------------------------------- #

    def test_une_note_qui_glisse_seule_hors_de_la_grille(self):
        glisse = list(_SAGE)
        glisse[5] = (12.3, 2, 67)
        constats = _constats(_sage(glisse))
        self.assertEqual([f.kind for f in constats], ["hors_grille"])
        self.assertIn(constats[0].verdict, (guide.ERROR, guide.LISTEN))
        self.assertEqual(constats[0].notes, [(67, 12.3)])

    def test_une_triple_croche_ou_un_triolet_sont_sur_la_grille(self):
        """Mesuré sur sa carte le 25 novembre 2026 : toutes ses notes
        tombent sur une double ou une triple croche — la machine cale ce
        qu'il joue. Un demi-pas n'est pas « une note qui a glissé »."""
        triples = list(_SAGE)
        triples[5] = (12.5, 1.5, 67)
        triples[9] = (20 + 1 / 3.0, 1, 62)
        p = _sage(triples)
        self.assertEqual(_constats(p), [])
        self.assertEqual(guide.read(p).played[(piste(p, "Mélodie").uid,
                                               "A")], 0.0)

    # -- la boucle, le registre, la structure ------------------------------ #

    def test_une_boucle_qui_se_decale_contre_la_mesure(self):
        """Cinq pas contre seize : la boucle se décale à chaque tour, et la
        section que l'atelier en a tirée dure cinq mesures. Un seul
        constat — pas un second pour la durée de la section."""
        p = _sage()
        clip = piste(p, "Mélodie").clips[0]
        clip.loop = 5.0
        p.sections[0].bars = 5
        constats = _constats(p)
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("couture", guide.LISTEN)])

    def test_une_demi_mesure_tourne_rond(self):
        """Huit pas tiennent deux fois dans la mesure : rien ne se décale
        (l'arpège de SONG047, relevé à tort)."""
        p = _sage()
        piste(p, "Mélodie").clips[0].loop = 8.0
        self.assertEqual(_constats(p), [])

    def test_une_basse_trop_haute(self):
        basse = ((0, 8, 72), (8, 8, 79), (16, 8, 67), (24, 8, 74))
        constats = _constats(_sage(basse=basse))
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("registre", guide.LISTEN)])

    def test_une_section_de_sept_mesures(self):
        p = _sage()
        p.sections[0].bars = 7
        constats = _constats(p)
        self.assertEqual([(f.kind, f.verdict, f.stage) for f in constats],
                         [("structure", guide.LISTEN, 2)])

    # -- ce qui désigne un constat ----------------------------------------- #

    def test_un_constat_garde_son_nom_quand_on_retouche_ailleurs(self):
        faux = list(_SAGE)
        faux[4] = (8, 4, 73)
        p = _sage(faux)
        avant = _constats(p)[0].ident
        # Une retouche ailleurs : une note de plus à la fin, une autre
        # piste changée.
        piste(p, "Mélodie").clips[0].events.extend(notes((30, 1, 60)))
        piste(p, "Accords").clips[0].events[0].velocity = 80
        self.assertEqual(_constats(p)[0].ident, avant)
        autre = list(_SAGE)
        autre[2] = (4, 2, 63)
        self.assertNotEqual(_constats(_sage(autre))[0].ident, avant)

    def test_les_constats_viennent_les_plus_graves_d_abord(self):
        faux = list(_SAGE)
        faux[4] = (8, 4, 73)
        faux[1:3] = [(2, 1, 62), (3, 1, 63), (4, 2, 64)]
        p = _sage(faux, racine=50, gamme="dorien")
        verdicts = [f.verdict for f in _constats(p)]
        ordre = [guide.ERROR, guide.LISTEN, guide.SETTING, guide.MEANT]
        self.assertEqual(verdicts, sorted(verdicts, key=ordre.index))
        self.assertEqual(verdicts[0], guide.ERROR)

    def test_le_guide_accorde_ses_phrases(self):
        """Vu sur une carte du guide : « 3 note(s) sortent de Do majeur ».
        Une note sort, deux sortent ; une octave, trois octaves."""
        passage = list(_SAGE)
        passage[1:3] = [(2, 1, 62), (3, 1, 63), (4, 2, 64)]
        une = _constats(_sage(passage))[0]
        self.assertIn("1 note sort de Do majeur", une.text)
        approche = ((0, 3.6, 36), (4, 3.6, 40), (8, 3.6, 43), (12, 3.6, 37),
                    (16, 3.6, 38), (20, 3.6, 43), (24, 3.6, 47),
                    (28, 3.6, 37))
        deux = _constats(_sage(basse=approche))[0]
        self.assertIn("2 notes sortent de Do majeur", deux.text)
        usine = _constats(cas.gamme_d_usine())[0]
        self.assertIn("4 notes sortent de Do majeur", usine.excuses[0])

        def descendre(*hauteurs):
            basse = tuple((i * 8, 8, n) for i, n in enumerate(hauteurs))
            constat = [f for f in guide.analyse(_sage(basse=basse)).findings
                       if f.kind == "registre"][0]
            return constat.fixes[0].label

        self.assertEqual(descendre(72, 79, 67, 74),
                         "Descendre la basse de 3 octaves")
        # Un ré tout en bas : elle ne peut descendre que d'une octave.
        self.assertEqual(descendre(72, 79, 14, 74),
                         "Descendre la basse d'une octave")


# --------------------------------------------------------------------------- #
# Corriger sur une copie
# --------------------------------------------------------------------------- #

def _portrait(p) -> list:
    """Tout ce qui s'entend d'un projet, pour voir qu'il n'a pas bougé."""
    return [(p.style.root, p.style.scale)] + [
        (t.uid, c.key, c.bars, c.loop,
         sorted((e.start, e.length, e.note, e.velocity) for e in c.events))
        for t in p.tracks for c in t.clips] + [
        (s.name, s.bars) for s in p.sections]


class TestLeGuideCorrigeSurUneCopie(unittest.TestCase):
    """Une correction s'écoute sur une copie, puis se garde — ou pas."""

    def _premier(self, p, **filtre):
        constats = [f for f in guide.analyse(p).findings
                    if all(getattr(f, c) == v for c, v in filtre.items())]
        self.assertTrue(constats, "aucun constat de ce genre")
        return constats[0]

    def _reste(self, p, constat) -> bool:
        return constat.ident in [f.ident for f in guide.analyse(p).findings]

    def test_ecouter_une_correction_ne_touche_pas_le_projet(self):
        faux = list(_SAGE)
        faux[4] = (8, 4, 73)
        p = _sage(faux)
        constat = self._premier(p, verdict=guide.ERROR)
        self.assertTrue(constat.fixes)
        avant = _portrait(p)
        for correction in constat.fixes:
            copie = guide.preview(p, constat, correction.key)
            self.assertIsNot(copie, p)
            self.assertEqual(_portrait(p), avant, correction.label)
            self.assertNotEqual(_portrait(copie), avant, correction.label)

    def test_une_correction_gardee_fait_partir_le_constat(self):
        """Chaque genre de constat, sa correction conseillée : appliquée,
        le constat ne revient pas."""
        def faux(rang, note):
            melodie = list(_SAGE)
            melodie[rang] = note
            return melodie

        glisse = list(_SAGE)
        glisse[5] = (12.3, 2, 67)
        boucle = _sage()
        piste(boucle, "Mélodie").clips[0].loop = 5.0
        sept = _sage()
        sept.sections[0].bars = 7
        cas_ = {
            "hors_ton": _sage(faux(4, (8, 4, 73))),
            "degre_double": cas.basse_contre_arpege(),
            "basse_accord": _sage(basse=((0, 8, 35), (8, 8, 43),
                                         (16, 8, 43), (24, 8, 38))),
            "effleurement": _sage(list(_SAGE) + [(8.1, 0.12, 71)]),
            "double": _sage(list(_SAGE) + [(8.2, 3, 72)]),
            "hors_grille": _sage(glisse),
            "couture": boucle,
            "registre": _sage(basse=((0, 8, 72), (8, 8, 79), (16, 8, 67),
                                     (24, 8, 74))),
            "structure": sept,
            "gamme": cas.gamme_d_usine(),
        }
        for genre, p in cas_.items():
            with self.subTest(genre=genre):
                constat = self._premier(p, kind=genre)
                conseillees = [c for c in constat.fixes if c.opinion]
                self.assertEqual(len(conseillees), 1,
                                 [c.label for c in constat.fixes])
                guide.apply(p, constat, conseillees[0].key)
                self.assertFalse(self._reste(p, constat),
                                 "%s : « %s » n'a rien changé"
                                 % (genre, conseillees[0].label))

    def test_regler_la_gamme_ne_touche_aucune_note(self):
        p = cas.gamme_d_usine()
        constat = self._premier(p, kind="gamme")
        notes_avant = _portrait(p)[1:]
        guide.apply(p, constat, constat.fixes[0].key)
        self.assertEqual((p.style.root % 12, p.style.scale), (5, "mineur"))
        self.assertEqual(_portrait(p)[1:], notes_avant)
        self.assertEqual(guide.analyse(p).findings, [])

    def test_les_deux_cotes_d_un_frottement_se_corrigent(self):
        """La basse contre l'arpège : jouer si bécarre des deux côtés, ou
        si bémol des deux côtés. Les deux s'écoutent ; chacune fait taire
        le frottement."""
        for cle in ("ton", "autre"):
            with self.subTest(correction=cle):
                p = cas.basse_contre_arpege()
                constat = self._premier(p, kind="degre_double")
                self.assertIn(cle, [c.key for c in constat.fixes])
                guide.apply(p, constat, cle)
                self.assertNotIn("degre_double", [
                    f.kind for f in guide.analyse(p).findings])
        # « ton » ramène la note hors du ton dans le ton : l'arpège.
        p = cas.basse_contre_arpege()
        constat = self._premier(p, kind="degre_double")
        guide.apply(p, constat, "ton")
        arpege = piste(p, "Arpège").clips[0]
        self.assertNotIn(58, [e.note for e in arpege.events])
        self.assertEqual([e.note for e in arpege.events].count(59), 4)

    def test_un_constat_voulu_n_a_rien_a_corriger(self):
        constat = self._premier(cas.figure_transposee(), verdict=guide.MEANT)
        self.assertEqual(constat.fixes, [])

    def test_ou_ecouter_un_constat(self):
        """La section où le clip joue, et les mesures autour de la note :
        de quoi faire entendre « tel quel » puis « corrigé »."""
        faux = list(_SAGE)
        faux[11] = (24, 4, 61)               # seconde mesure
        p = _sage(faux)
        constat = self._premier(p, verdict=guide.ERROR)
        section, mesure, mesures = guide.listen_span(p, constat)
        self.assertEqual(section, 0)
        self.assertLessEqual(mesure, 1)
        self.assertGreaterEqual(mesure + mesures, 2)
        self.assertLessEqual(mesures, 4)

    def test_une_correction_inconnue_est_refusee(self):
        faux = list(_SAGE)
        faux[4] = (8, 4, 73)
        p = _sage(faux)
        constat = self._premier(p, verdict=guide.ERROR)
        with self.assertRaises(ValueError):
            guide.apply(p, constat, "n'existe pas")


# --------------------------------------------------------------------------- #
# Proposer la suite
# --------------------------------------------------------------------------- #

def _conseil(p, etape, nom):
    bilan = guide.analyse(p, stage=etape)
    return next((a for a in bilan.advice if a.ident == nom), None)


def _boucle_complete():
    """Batterie, basse, accords, mélodie : une mesure chacun, en la mineur,
    sur un seul accord — la boucle qu'on fait en voyage."""
    return projet([
        ("Batterie", 1, {"Kick": [0, 4, 8, 12], "HatC": [2, 6, 10, 14]}),
        ("Basse", 1, notes((0, 3, 45), (4, 3, 45), (8, 3, 52), (12, 3, 45))),
        ("Accords", 1, notes((0, 16, 57), (0, 16, 60), (0, 16, 64))),
        ("Mélodie", 1, notes((0, 2, 69), (4, 2, 72), (8, 4, 76),
                             (12, 2, 72))),
    ], racine=57, gamme="mineur")


class TestLeGuideProposeLaSuite(unittest.TestCase):
    """Ce qui manque à l'étape, et trois propositions à écouter."""

    def test_un_morceau_sans_basse_recoit_trois_basses_dans_le_ton_lu(self):
        """Le ton **lu** — fa mineur —, pas la gamme d'usine que le morceau
        déclare : une basse en do majeur y sonnerait faux."""
        p = cas.gamme_d_usine()
        # Comme un morceau ouvert depuis la carte : sa progression a été
        # lue sous la gamme qu'il déclare — des accords de do majeur.
        p.progression = atelier._progression(p.style)
        conseil = _conseil(p, 1, "partie:Basse")
        self.assertIsNotNone(conseil)
        self.assertEqual(len(conseil.options), 3)
        self.assertTrue(conseil.title and conseil.text and conseil.why)
        ton = guide.read(p).key.classes
        avant = len(p.tracks)
        lignes = []
        for option in conseil.options:
            essai = guide.preview(p, conseil, option.key)
            self.assertEqual(len(p.tracks), avant, "le projet a bougé")
            neuve = essai.tracks[-1]
            self.assertEqual((neuve.part, len(essai.tracks)),
                             ("Basse", avant + 1))
            clip = neuve.clips[0]
            self.assertTrue(clip.events)
            self.assertEqual([e.note for e in clip.events
                              if e.note % 12 not in ton], [],
                             "la basse proposée sort du ton lu")
            self.assertLess(max(e.note for e in clip.events), 60)
            # Elle joue là où joue le morceau.
            self.assertEqual(essai.sections[0].cells[neuve.uid], clip.key)
            lignes.append(sorted((e.start, e.note) for e in clip.events))
        self.assertEqual(len({str(ligne) for ligne in lignes}), 3,
                         "les trois basses se ressemblent")
        # La gamme d'usine du projet, elle, n'a pas bougé.
        self.assertEqual((essai.style.root % 12, essai.style.scale),
                         (0, "majeur"))

    def test_une_melodie_proposee_suit_le_ton_lu(self):
        usine = cas.gamme_d_usine()
        p = projet([("Accords", 4, piste(usine, "Accords").clips[0].events),
                    ("Batterie", 1, {"KICK": [0, 4, 8, 12]})],
                   racine=48, gamme="majeur")
        ton = guide.read(p).key.classes
        self.assertEqual(guide.read(p).key.root, 5)
        conseil = _conseil(p, 1, "partie:Mélodie")
        for option in conseil.options:
            essai = guide.preview(p, conseil, option.key)
            melodie = essai.tracks[-1].clips[0].events
            self.assertTrue(melodie)
            self.assertEqual([e.note for e in melodie
                              if e.note % 12 not in ton], [])

    def test_chaque_partie_absente_a_sa_proposition(self):
        p = projet([("Mélodie", 2, notes(*_SAGE))])
        noms = [a.ident for a in guide.analyse(p, stage=1).advice]
        self.assertEqual(noms[:3], ["partie:Batterie", "partie:Basse",
                                    "partie:Accords"])
        batterie = _conseil(p, 1, "partie:Batterie")
        essai = guide.preview(p, batterie, batterie.options[0].key)
        self.assertTrue(essai.tracks[-1].is_drums)
        self.assertTrue(essai.tracks[-1].clips[0].pattern.tracks)

    def test_un_morceau_complet_ne_recoit_rien_a_developper(self):
        p = atelier.new_project(atelier.Style(genre="house", seed=3))
        self.assertEqual(guide.analyse(p, stage=1).advice, [])

    def test_une_boucle_sans_variation_en_recoit(self):
        p = _boucle_complete()
        conseil = _conseil(p, 1, "variations")
        self.assertIsNotNone(conseil)
        clips = sum(len(t.clips) for t in p.tracks)
        guide.apply(p, conseil, conseil.options[0].key)
        self.assertGreater(sum(len(t.clips) for t in p.tracks), clips)
        self.assertTrue(all(len(t.clips) >= 2 for t in p.tracks))
        self.assertIsNone(_conseil(p, 1, "variations"))

    def test_une_boucle_d_un_accord_recoit_une_suite_de_quatre(self):
        """Sortir d'une boucle d'une mesure : la même, promenée sur quatre
        accords du ton, dans une section de plus."""
        p = _boucle_complete()
        conseil = _conseil(p, 1, "suite")
        self.assertIsNotNone(conseil)
        self.assertEqual(len(conseil.options), 3)
        ton = guide.read(p).key.classes
        suites = []
        for option in conseil.options:
            essai = guide.preview(p, conseil, option.key)
            self.assertEqual(len(essai.sections), 2)
            suite = essai.sections[-1]
            basse = piste(essai, "Basse")
            clip = basse.clip(suite.cells[basse.uid])
            self.assertEqual(clip.bars, 4)
            self.assertEqual([e.note for e in clip.events
                              if e.note % 12 not in ton], [])
            # La première mesure est la boucle ; les suivantes s'en vont.
            self.assertEqual(
                sorted((e.start, e.note) for e in clip.events
                       if e.start < 16),
                sorted((e.start, e.note) for e in basse.clips[0].events))
            self.assertGreater(len({e.note for e in clip.events}), 2)
            suites.append(sorted((e.start, e.note) for e in clip.events))
            # La batterie garde son clip.
            batterie = piste(essai, "Batterie")
            self.assertEqual(suite.cells[batterie.uid], "A")
        self.assertEqual(len({str(s) for s in suites}), 3)
        # Un morceau qui change déjà d'accord n'en a pas besoin.
        self.assertIsNone(_conseil(cas.gamme_d_usine(), 1, "suite"))

    def test_une_boucle_d_une_section_recoit_la_structure_de_son_genre(self):
        from delugeapp.core import sketch

        p = _boucle_complete()
        p.style.genre = "house"
        self.assertIsNone(_conseil(p, 1, "structure"),
                          "la structure se propose à l'étape Structurer")
        conseil = _conseil(p, 2, "structure")
        self.assertIsNotNone(conseil)
        guide.apply(p, conseil, conseil.options[0].key)
        self.assertEqual([s.name for s in p.sections],
                         [s.name for s in sketch.plan("house")])
        self.assertIsNone(_conseil(p, 2, "structure"))

    def test_tout_joue_partout_se_propose_d_alleger(self):
        p = _boucle_complete()
        arpege = atelier.AtelierTrack(uid=p.new_uid(), kind="synth",
                                      part="Arpège")
        arpege.clips.append(atelier.AtelierClip(
            key="A", bars=1, events=notes(*[(pas, 1, (69, 72, 76, 72)[
                pas % 4]) for pas in range(16)])))
        p.tracks.append(arpege)
        p.sections[0].cells[arpege.uid] = "A"
        for nom in ("Suite", "Encore", "Fin"):
            atelier.add_section(p, nom, bars=8)
        conseil = _conseil(p, 2, "partout")
        self.assertIsNotNone(conseil)
        guide.apply(p, conseil, conseil.options[0].key)
        joue = [sum(1 for cle in s.cells.values() if cle)
                for s in p.sections]
        # L'entrée et la sortie gardent la batterie, les accords, l'arpège.
        self.assertEqual(joue, [3, 5, 5, 3])
        self.assertIsNone(_conseil(p, 2, "partout"))

    def test_ce_qu_il_a_lu_se_dit_en_quelques_mots(self):
        """Le ton **entendu**, le tempo, le jeu, le nombre de pistes qui
        jouent : ce que l'écran pose en tête du guide."""
        p = cas.basse_contre_arpege()
        self.assertEqual(guide.facts(p, guide.read(p)),
                         ["ton La mineur", "72 BPM", "jeu calé", "3 pistes"])
        joue = cas.joue_a_la_main()
        faits = guide.facts(joue, guide.read(joue))
        self.assertEqual(faits[2], "joué à la main")
        self.assertEqual(faits[3], "2 pistes")
        # Le ton est celui qu'on entend, pas la gamme d'usine déclarée.
        usine = cas.gamme_d_usine()
        self.assertEqual(guide.facts(usine, guide.read(usine))[0],
                         "ton Fa mineur")
        # Une piste sans clip ne compte pas ; une seule s'écrit au singulier.
        seule = projet([("Basse", 1, notes((0, 4, 36)))])
        seule.tracks.append(atelier.AtelierTrack(uid=seule.new_uid(),
                                                 kind="synth",
                                                 part="Mélodie"))
        self.assertEqual(guide.facts(seule, guide.read(seule))[3], "1 piste")

    def test_l_etat_de_chaque_etape(self):
        p = _boucle_complete()
        etat = guide.analyse(p, stage=1).status
        self.assertEqual(len(etat), 6)
        self.assertTrue(all(isinstance(ligne, str) and ligne
                            for ligne, _fait in etat))
        self.assertTrue(etat[0][1], "l'idée est là")
        self.assertFalse(etat[2][1], "une seule section : pas structuré")
        self.assertFalse(etat[5][1], "rien n'est encore écrit")
        vide = guide.analyse(atelier.Project(), stage=0).status
        self.assertFalse(vide[0][1])
        # Le ruban les affiche tels quels : ils s'accordent en nombre.
        self.assertEqual(guide.analyse(cas.basse_contre_arpege(),
                                       stage=1).status[1][0],
                         "1 point à voir")
        self.assertEqual(guide.analyse(cas.figure_transposee(),
                                       stage=1).status[1][0],
                         "2 parties à ajouter")
        self.assertEqual(guide.analyse(cas.gamme_d_usine(),
                                       stage=1).status[1][0],
                         "1 partie à ajouter")
        complet = atelier.new_project(atelier.Style(genre="house", seed=3))
        etat = guide.analyse(complet, stage=2).status
        self.assertTrue(etat[1][1] and etat[2][1])
        self.assertIn("min", etat[2][0])
        # Un morceau composé n'a pas de nom : l'idée porte celui de son
        # genre ; un morceau de la carte, le sien.
        self.assertTrue(etat[0][0].startswith("House · "), etat[0][0])
        complet.song_name = "SONG047"
        self.assertTrue(guide.analyse(complet, stage=2).status[0][0]
                        .startswith("SONG047 · "))
        # La durée s'arrondit comme ailleurs à l'écran : 72 mesures à
        # 100 BPM font 172,8 s — « 2 min 53 », pas « 2 min 52 » sous une
        # zone du morceau qui dit « 2 min 53 s ».
        complet.sections = complet.sections[:3]
        for section in complet.sections:
            section.bars = 24
        complet.style.bpm = 100.0
        self.assertEqual(guide.analyse(complet, stage=2).status[2][0],
                         "3 sections · 2 min 53")


# --------------------------------------------------------------------------- #
# Apprendre
# --------------------------------------------------------------------------- #

class TestLeGuideApprend(unittest.TestCase):
    """« C'est voulu » : le constat ne revient pas dans ce morceau, et le
    guide s'en souvient d'un morceau à l'autre."""

    def setUp(self):
        import tempfile

        self._tmp = tempfile.TemporaryDirectory()
        self.chemin = Path(self._tmp.name) / "guide.json"

    def tearDown(self):
        self._tmp.cleanup()

    def _faux(self, hauteur=73):
        melodie = list(_SAGE)
        melodie[4] = (8, 4, hauteur)
        return _sage(melodie)

    def test_un_constat_accepte_ne_revient_pas_dans_ce_morceau(self):
        p = self._faux()
        memoire = guide.Memory(self.chemin)
        constat = guide.analyse(p, memory=memoire).findings[0]
        guide.accept(p, constat, memoire)
        self.assertIn(constat.ident, p.guide_ok)
        self.assertEqual(guide.analyse(p, memory=memoire).findings, [])
        # Un autre morceau, la même faute : le constat y revient.
        self.assertEqual(len(guide.analyse(self._faux(),
                                           memory=memoire).findings), 1)
        # Et il survit au brouillon.
        repris, _meta = atelier.load_draft(atelier.dump_draft(p))
        self.assertEqual(guide.analyse(repris).findings, [])

    def test_cinq_fois_voulu_et_le_detecteur_doute_deux_fois_moins(self):
        memoire = guide.Memory(self.chemin)
        self.assertEqual(memoire.weight("hors_ton"), 1.0)
        avant = guide.analyse(self._faux(), memory=memoire).findings[0]
        self.assertEqual(avant.verdict, guide.ERROR)
        for hauteur in (73, 70, 66, 68, 63):
            p = self._faux(hauteur)
            constat = next(f for f in guide.analyse(p, memory=memoire)
                           .findings if f.kind in ("hors_ton",
                                                   "degre_double"))
            constat.kind = "hors_ton"
            guide.accept(p, constat, memoire)
        self.assertAlmostEqual(memoire.weight("hors_ton"), 0.5)
        self.assertEqual(memoire.weight("effleurement"), 1.0)
        # La même note, chez quelqu'un qui en joue souvent : à écouter,
        # plus « erreur probable ».
        apres = guide.analyse(self._faux(), memory=memoire).findings[0]
        self.assertEqual(apres.verdict, guide.LISTEN)
        self.assertIn(memoire.note("hors_ton"), apres.excuses)

    def test_la_memoire_se_relit(self):
        memoire = guide.Memory(self.chemin)
        p = self._faux()
        guide.accept(p, guide.analyse(p).findings[0], memoire)
        self.assertTrue(self.chemin.is_file())
        relue = guide.Memory(self.chemin)
        self.assertEqual(relue.count("hors_ton"), 1)
        self.assertEqual(relue.weight("hors_ton"), memoire.weight("hors_ton"))

    def test_un_fichier_abime_repart_de_zero_sans_lever(self):
        for contenu in (b"{ pas du json", b"[1, 2]", b'{"voulus": "non"}',
                        b""):
            self.chemin.write_bytes(contenu)
            memoire = guide.Memory(self.chemin)
            self.assertEqual(memoire.weight("hors_ton"), 1.0)
            memoire.accept_kind("hors_ton")
            memoire.save()
            self.assertEqual(guide.Memory(self.chemin).count("hors_ton"), 1)

    def test_sans_fichier_la_memoire_ne_garde_rien_et_ne_leve_rien(self):
        memoire = guide.Memory(None)
        memoire.accept_kind("double")
        memoire.save()
        self.assertEqual(memoire.count("double"), 1)

    def test_le_guide_reste_sous_cinquante_millisecondes(self):
        """Refait après chaque geste : il ne doit pas se faire sentir."""
        import time

        p = atelier.new_project(atelier.Style(genre="detroit", seed=1))
        guide.analyse(p)                       # à froid : les motifs
        durees = []
        for _ in range(5):
            debut = time.perf_counter()
            guide.analyse(p, stage=1)
            durees.append(time.perf_counter() - debut)
        self.assertLess(min(durees), 0.05)


# --------------------------------------------------------------------------- #
# La compétence se mesure
# --------------------------------------------------------------------------- #

def _compositions():
    """Les morceaux que l'application compose : ses 22 genres, 3 graines."""
    from delugeapp.core import genres

    for genre in genres.genre_keys():
        for graine in (1, 2, 3):
            yield "%s %d" % (genre, graine), atelier.new_project(
                atelier.Style(genre=genre, seed=graine))


class TestLaCompetenceDuGuide(unittest.TestCase):
    """Le banc du guide. Il doit se taire sur de la musique juste, retrouver
    les erreurs qu'on y glisse, et reconnaître un procédé pour ce qu'il
    est. Les seuils de ``verdict`` et de ``findings`` sont réglés ici : un
    détecteur qu'on durcit ou qu'on relâche doit repasser ce banc."""

    def test_il_se_tait_sur_les_morceaux_que_l_application_compose(self):
        erreurs, a_ecouter = [], []
        for nom, p in _compositions():
            for constat in guide.find(p, guide.read(p)):
                if constat.verdict == guide.ERROR:
                    erreurs.append((nom, constat.title, constat.text))
                elif constat.verdict == guide.LISTEN:
                    a_ecouter.append((nom, constat.title))
        self.assertEqual(erreurs, [], "des « erreurs probables » dans de la "
                         "musique que l'application a composée")
        # À écouter : une fois sur dix au plus, pour ne pas lasser.
        self.assertLessEqual(len(a_ecouter), 6, a_ecouter)

    def _glisser(self, geste, attendus, graine):
        """Glisse une erreur dans chaque composition ; rend ``(retrouvées,
        glissées, manquées)``. Retrouvée : un constat « erreur probable »
        ou « à écouter », d'un des genres ``attendus``, qui désigne la
        note."""
        import random

        hasard = random.Random(graine)
        retrouvees, manquees, total = 0, [], 0
        for nom, p in _compositions():
            pose = geste(p, hasard)
            if pose is None:
                continue
            total += 1
            uid, cle, note = pose
            constats = [f for f in guide.find(p, guide.read(p))
                        if f.uid == uid and f.clip == cle
                        and note in f.notes and f.kind in attendus
                        and f.verdict in (guide.ERROR, guide.LISTEN)]
            if constats:
                retrouvees += 1
            else:
                manquees.append((nom, note))
        return retrouvees, total, manquees

    def test_il_retrouve_les_erreurs_qu_on_y_glisse(self):
        """Quatre erreurs de débutant, une par morceau : neuf sur dix au
        moins sont retrouvées."""
        bancs = (
            ("un demi-ton", cas.glisser_un_demi_ton,
             ("hors_ton", "degre_double")),
            ("un effleurement", cas.glisser_un_effleurement,
             ("effleurement",)),
            ("un double déclenchement", cas.glisser_un_double, ("double",)),
            ("une note hors de la grille", cas.glisser_hors_de_la_grille,
             ("hors_grille",)),
        )
        for rang, (quoi, geste, attendus) in enumerate(bancs):
            with self.subTest(erreur=quoi):
                retrouvees, total, manquees = self._glisser(geste, attendus,
                                                            40 + rang)
                self.assertGreaterEqual(total, 50, "trop peu de morceaux "
                                        "se prêtent à cette erreur")
                self.assertGreaterEqual(
                    retrouvees, 0.9 * total,
                    "%s : %d retrouvées sur %d — manquées : %s"
                    % (quoi, retrouvees, total, manquees[:8]))

    def test_il_reconnait_les_procedes_qu_on_y_pose(self):
        """Une figure transposée, une note de passage, un ostinato
        chromatique : des notes hors du ton, toutes voulues."""
        import random

        bancs = (("une figure transposée", cas.poser_une_figure_transposee),
                 ("une note de passage", cas.poser_une_note_de_passage),
                 ("un ostinato chromatique",
                  cas.poser_un_ostinato_chromatique))
        for rang, (quoi, geste) in enumerate(bancs):
            with self.subTest(procede=quoi):
                hasard = random.Random(60 + rang)
                total, reconnus, pris_pour_fautes = 0, 0, []
                for nom, p in _compositions():
                    pose = geste(p, hasard)
                    if pose is None:
                        continue
                    total += 1
                    uid, cle, posees = pose
                    constats = [f for f in guide.find(p, guide.read(p))
                                if f.uid == uid and f.clip == cle
                                and set(f.notes) & set(posees)]
                    if constats and all(f.verdict == guide.MEANT
                                        for f in constats):
                        reconnus += 1
                    else:
                        pris_pour_fautes.append(
                            (nom, [(f.kind, f.verdict) for f in constats]))
                self.assertGreaterEqual(total, 30, "trop peu de morceaux se "
                                        "prêtent à ce procédé")
                self.assertGreaterEqual(
                    reconnus, 0.9 * total,
                    "%s : %d reconnus sur %d — %s"
                    % (quoi, reconnus, total, pris_pour_fautes[:8]))


class TestSurSaCarte(unittest.TestCase):
    """Le banc local : ses vrais morceaux, quand la sauvegarde de sa carte
    est là — jamais sur GitHub. Lecture seule."""

    DOSSIER = Path(__file__).resolve().parent.parent / "SDCARD Deluge" \
        / "SONGS"

    def _constats(self, nom):
        from delugeapp.core.model import Song

        chemin = self.DOSSIER / ("%s.XML" % nom)
        if not chemin.is_file():
            self.skipTest("pas de sauvegarde de la carte ici")
        p = atelier.from_song(Song.load(chemin))
        return p, guide.find(p, guide.read(p))

    def test_la_basse_contre_l_arpege_de_song047(self):
        _p, constats = self._constats("SONG047")
        pressants = [f for f in constats
                     if f.verdict in (guide.ERROR, guide.LISTEN)]
        self.assertEqual([(f.kind, f.verdict) for f in pressants],
                         [("degre_double", guide.LISTEN)])
        self.assertIn("Fa", pressants[0].title)
        self.assertIn("Fa#", pressants[0].title)

    def test_la_gamme_d_usine_de_song050(self):
        _p, constats = self._constats("SONG050")
        self.assertEqual([(f.kind, f.verdict) for f in constats],
                         [("gamme", guide.SETTING)])
        self.assertIn("Mib mineur", constats[0].text)

    def test_la_figure_transposee_de_song038(self):
        _p, constats = self._constats("SONG038")
        self.assertEqual(sorted((f.kind, f.verdict) for f in constats),
                         [("gamme", guide.SETTING),
                          ("hors_ton", guide.MEANT)])
        voulu = next(f for f in constats if f.verdict == guide.MEANT)
        self.assertIn("figure transposée", voulu.technique)

    def test_aucune_erreur_probable_dans_ses_morceaux(self):
        """Relevé le 25 novembre 2026 : ses 56 morceaux ne contiennent
        aucune faute de jeu manifeste. Le guide n'en invente pas."""
        from delugeapp.core.model import Song

        if not self.DOSSIER.is_dir():
            self.skipTest("pas de sauvegarde de la carte ici")
        erreurs = []
        for chemin in sorted(self.DOSSIER.glob("*.XML")):
            try:
                p = atelier.from_song(Song.load(chemin))
            except Exception:           # noqa: BLE001 - morceau illisible
                continue
            erreurs += [(chemin.stem, f.title) for f in guide.find(
                p, guide.read(p)) if f.verdict == guide.ERROR]
        self.assertEqual(erreurs, [])


if __name__ == "__main__":
    unittest.main()
