# -*- coding: utf-8 -*-
"""Tests de la traduction anglaise.

Le français est la langue source : chaque texte de l'application est écrit
en français dans le code, et c'est lui la clé de sa traduction
(:mod:`delugeapp.i18n`). Ces tests lisent le code **sans l'importer** —
par son arbre syntaxique, avec ``i18n_analyse.py`` — et vérifient que le
catalogue le suit : chaque texte visible traduit, aucune traduction
orpheline, des gabarits aux marques identiques, rien de traduit à l'import.

Ils n'importent pas Qt : l'interface en anglais, écran par écran, se
vérifie dans ``test_ui.py`` (``TestInterfaceEnAnglais``).
"""

from __future__ import annotations

import re
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import i18n_analyse as analyse                               # noqa: E402

from delugeapp import i18n                                   # noqa: E402
from delugeapp.i18n import en                                # noqa: E402

#: Des lettres accentuées : une traduction anglaise n'en a pas.
_ACCENTS = set("éèêëàâçùûôîïœÉÈÊÀÂÇÔÎ")


class LangueCase(unittest.TestCase):
    """Rend le français après chaque test : la suite entière le suppose."""

    def tearDown(self):
        i18n.set_language("fr")


class TestLeCatalogueSuitLeCode(unittest.TestCase):
    """Chaque module du code et son fichier de catalogue, l'un face à
    l'autre."""

    @classmethod
    def setUpClass(cls):
        cls.analyses = {chemin: analyse.analyser(chemin)
                        for chemin in analyse.sources()}

    def _rapporter(self, problemes: dict[str, list[str]], quoi: str) -> None:
        self.assertEqual(
            problemes, {},
            "%s :\n%s" % (quoi, "\n".join(
                "  %s : %s" % (m, " | ".join(p[:6]))
                for m, p in sorted(problemes.items()))))

    def test_aucun_texte_visible_n_echappe_a_la_traduction(self):
        oublis = {}
        for chemin, a in self.analyses.items():
            if a.oublis:
                oublis[analyse.nom_catalogue(chemin)] = [
                    "l.%d %r" % (ligne, texte[:60])
                    for ligne, texte in a.oublis]
        self._rapporter(oublis, "textes visibles hors de tr() et N_()")

    def test_rien_ne_se_traduit_a_l_import(self):
        """La fenêtre se reconstruit dans la nouvelle langue sans relancer
        le processus : un texte traduit à l'import resterait dans
        l'ancienne."""
        fautes = {}
        for chemin, a in self.analyses.items():
            if a.a_l_import:
                fautes[analyse.nom_catalogue(chemin)] = [
                    "l.%d %r" % (ligne, texte[:60])
                    for ligne, texte in a.a_l_import]
        self._rapporter(fautes, "tr() appelé à l'import")

    def test_chaque_cle_a_sa_traduction(self):
        manquantes = {}
        for chemin, a in self.analyses.items():
            nom = analyse.nom_catalogue(chemin)
            textes = analyse.lire_catalogue(nom) or {}
            absentes = [repr(c[:60]) for c in a.cles if c not in textes]
            if absentes:
                manquantes[nom] = absentes
        self._rapporter(manquantes, "clés sans traduction")

    def test_aucune_traduction_orpheline(self):
        """Une traduction dont le texte français a changé ne sert plus à
        rien — et la nouvelle phrase, elle, n'est pas traduite."""
        orphelines = {}
        for chemin, a in self.analyses.items():
            nom = analyse.nom_catalogue(chemin)
            textes = analyse.lire_catalogue(nom) or {}
            restes = [repr(c[:60]) for c in textes if c not in a.cles]
            if restes:
                orphelines[nom] = restes
        self._rapporter(orphelines, "traductions sans texte dans le code")

    def test_un_gabarit_garde_ses_marques(self):
        """``tr("%d fichier(s)") % n`` : la traduction doit porter le même
        ``%d``, sinon le remplissage lève ou mélange les valeurs."""
        fautes = {}
        for nom in en.MODULES:
            for cle, valeur in (analyse.lire_catalogue(nom) or {}).items():
                if analyse.marques(cle) != analyse.marques(valeur):
                    fautes.setdefault(nom, []).append(
                        "%r %s != %s" % (cle[:40], analyse.marques(cle),
                                         analyse.marques(valeur)))
        self._rapporter(fautes, "gabarits aux marques différentes")

    def test_aucune_traduction_vide_ou_accentuee(self):
        fautes = {}
        for nom in en.MODULES:
            for cle, valeur in (analyse.lire_catalogue(nom) or {}).items():
                if not valeur.strip() or _ACCENTS & set(valeur):
                    fautes.setdefault(nom, []).append(repr(valeur[:60]))
        self._rapporter(fautes, "traductions vides ou en français")

    def test_une_cle_n_a_qu_une_traduction(self):
        """Les fichiers du catalogue se fondent en un seul dictionnaire : une
        même phrase traduite deux fois différemment, l'une écraserait
        l'autre en silence."""
        vues: dict[str, tuple[str, str]] = {}
        conflits = {}
        for nom in en.MODULES:
            for cle, valeur in (analyse.lire_catalogue(nom) or {}).items():
                if cle in vues and vues[cle][1] != valeur:
                    conflits.setdefault(cle[:60], []).append(
                        "%s=%r, %s=%r" % (vues[cle][0], vues[cle][1], nom,
                                          valeur))
                vues.setdefault(cle, (nom, valeur))
        self._rapporter(conflits, "une clé, plusieurs traductions")

    def test_chaque_fichier_du_catalogue_est_charge(self):
        fichiers = {p.stem for p in analyse.CATALOGUE.glob("*.py")
                    if p.stem != "__init__"}
        self.assertEqual(fichiers, set(en.MODULES))
        avec_cles = {analyse.nom_catalogue(c)
                     for c, a in self.analyses.items() if a.cles}
        self.assertEqual(avec_cles - fichiers, set(),
                         "modules dont les textes n'ont pas de catalogue")

    def test_le_catalogue_reunit_tous_les_fichiers(self):
        cles = set()
        for nom in en.MODULES:
            cles |= set(analyse.lire_catalogue(nom) or {})
        self.assertEqual(set(en.load()), cles)

    def test_l_analyse_voit_les_oublis(self):
        """Sans cela, les tests précédents passeraient sur un analyseur
        aveugle."""
        with tempfile.TemporaryDirectory() as dossier:
            source = Path(dossier) / "essai.py"
            source.write_text(
                "from delugeapp.i18n import tr\n"
                "TITRE = tr('Réglages')\n"
                "def f(label):\n"
                "    label.setText('Écouter')\n"
                "    return tr('Carte : %s') % 'x'\n", encoding="utf-8")
            a = analyse.analyser(source)
        self.assertEqual([t for _l, t in a.oublis], ["Écouter"])
        self.assertEqual([t for _l, t in a.a_l_import], ["Réglages"])
        self.assertIn("Carte : %s", a.cles)


class TestLaLangue(LangueCase):

    def test_un_code_de_langue_inconnu_donne_l_anglais(self):
        """L'anglais, langue d'une installation neuve (9 novembre 2026) ;
        le français reste la langue des textes du code."""
        self.assertEqual(i18n.normalize("EN "), "en")
        self.assertEqual(i18n.normalize("English"), "en")
        self.assertEqual(i18n.normalize("FR"), "fr")
        self.assertEqual(i18n.normalize("de"), "en")
        self.assertEqual(i18n.normalize(None), "en")
        self.assertEqual((i18n.DEFAULT, i18n.FIRST_RUN), ("fr", "en"))

    def test_tr_suit_la_langue_choisie(self):
        self.assertEqual(i18n.tr("Quitter"), "Quitter")
        self.assertEqual(i18n.set_language("en"), "en")
        self.assertTrue(i18n.is_english())
        self.assertEqual(i18n.tr("Quitter"), "Quit")
        # Une donnée de la carte n'a pas de traduction : elle passe.
        self.assertEqual(i18n.tr("SYNTHS/BASSE.XML"), "SYNTHS/BASSE.XML")
        self.assertEqual(i18n.tr(""), "")

    def test_sources_retrouve_le_francais_d_un_libelle(self):
        self.assertEqual(i18n.sources("Quit"), [])
        i18n.set_language("en")
        self.assertIn("Quitter", i18n.sources("Quit"))

    def test_le_pluriel_suit_la_regle_de_chaque_langue(self):
        un, plusieurs = "%d mesure", "%d mesures"
        self.assertEqual(i18n.plural(0, un, plusieurs) % 0, "0 mesure")
        self.assertEqual(i18n.plural(2, un, plusieurs) % 2, "2 mesures")
        i18n.set_language("en")
        self.assertEqual(i18n.plural(0, un, plusieurs) % 0, "0 bars")
        self.assertEqual(i18n.plural(1, un, plusieurs) % 1, "1 bar")

    def test_nombres_et_dates_dans_l_usage_de_la_langue(self):
        moment = datetime(2026, 10, 15, 14, 53)
        self.assertEqual(i18n.decimal(1.5), "1,5")
        self.assertEqual(i18n.integer(12345), "12 345")
        self.assertEqual(i18n.clock(moment), "14h53")
        self.assertEqual(i18n.day_month(moment), "15/10")
        self.assertEqual(i18n.full_date(moment), "15/10/2026")
        i18n.set_language("en")
        self.assertEqual(i18n.decimal(1.5), "1.5")
        self.assertEqual(i18n.integer(12345), "12,345")
        self.assertEqual(i18n.clock(moment), "14:53")
        self.assertEqual(i18n.day_month(moment), "15 Oct")
        self.assertEqual(i18n.full_date(moment), "15 Oct 2026")

    def test_les_unites_suivent_la_langue(self):
        from delugeapp.core import units

        self.assertEqual(units.human_size(1536 * 1024), "1,5 Mio")
        i18n.set_language("en")
        self.assertEqual(units.human_size(1536 * 1024), "1.5 MiB")

    def test_les_notes_suivent_la_langue(self):
        from delugeapp.core import theory

        self.assertEqual(theory.note_to_name(60), "Do3")
        i18n.set_language("en")
        self.assertEqual(theory.note_to_name(60), "C3")
        # Lire un nom de note marche dans les deux langues, quelle que soit
        # celle de l'interface.
        self.assertEqual(theory.name_to_note("Do3"), 60)


class TestLesTextesGardes(LangueCase):
    """Ce que l'index et l'historique gardent reste en français, et se
    traduit à l'affichage par :func:`~delugeapp.i18n.tr_stored`."""

    def test_un_texte_garde_se_traduit_a_l_affichage(self):
        self.assertEqual(i18n.tr_stored("3 erreurs"), "3 erreurs")
        i18n.set_language("en")
        self.assertEqual(i18n.tr_stored("%d erreurs"), "%d errors")
        self.assertEqual(i18n.tr_stored("3 erreurs"), "3 errors")
        self.assertEqual(i18n.tr_stored("1 erreur"), "1 error")
        self.assertEqual(i18n.tr_stored("16 rangées"), "16 rows")
        self.assertEqual(
            i18n.tr_stored("BOM UTF-8 retiré ; 2 '&' non échappés "
                           "corrigés"),
            "UTF-8 BOM removed; 2 unescaped '&' fixed")
        self.assertEqual(
            i18n.tr_stored("DelugeXMLError: XML illisible : ligne 3"),
            "DelugeXMLError: unreadable XML: ligne 3")

    def test_un_gabarit_trop_vague_ne_traduit_rien(self):
        """« %s à %s » reconnaîtrait n'importe quelle phrase : « lecture à
        faire » deviendrait « lecture at faire »."""
        i18n.set_language("en")
        self.assertEqual(i18n.tr_stored("lecture à faire"), "lecture à faire")
        self.assertEqual(i18n.tr_stored("inconnu"), "inconnu")

    def test_les_reparations_xml_restent_en_francais_dans_l_index(self):
        """La page Santé écarte les documents multi-racines, normaux en
        firmware 2.x, en cherchant « multi-racines » dans la note gardée :
        la note ne doit pas changer avec la langue."""
        from delugeapp.core import dxml, health

        i18n.set_language("en")
        doc = dxml.loads(b"\xef\xbb\xbf<firmwareVersion>2.1</firmwareVersion>"
                         b"<sound><name>A</name></sound>")
        self.assertIn("BOM UTF-8 retiré", doc.repaired)
        self.assertTrue(any(benin in note for note in doc.repaired
                            for benin in health.BENIGN_REPAIRS))


class TestLesMessagesComptes(LangueCase):
    """« 1 piste, 3 clips » : un message qui compte s'accorde, dans les deux
    langues — plus de « %d fichier(s) » nulle part (décision 63 du chantier
    1 ; mesuré le 27 novembre 2026 : 140 textes dans 35 modules)."""

    #: Un pluriel entre parenthèses : « fichier(s) », « morceau(x) »,
    #: « canal(aux) », « laissée(s) ».
    MOTIF = re.compile(r"\w\((s|x|es|e|aux|ux)\)")
    #: Les fonctions qui accordent : leurs deux gabarits vont ensemble.
    ACCORDS = ("plural", "counted", "stored_plural")

    def test_aucun_pluriel_entre_parentheses(self):
        fautes = {}
        for chemin in analyse.sources():
            a = analyse.analyser(chemin)
            trouves = sorted({str(cle) for cle in a.cles
                              if self.MOTIF.search(str(cle))})
            if trouves:
                fautes[analyse.nom_catalogue(chemin)] = [
                    repr(texte[:60]) for texte in trouves]
        self.assertEqual(fautes, {}, "pluriels entre parenthèses :\n%s"
                         % "\n".join("  %s : %s" % (m, " | ".join(t[:4]))
                                     for m, t in sorted(fautes.items())))

    def test_aucun_pluriel_entre_parentheses_en_anglais(self):
        fautes = {}
        for nom in en.MODULES:
            for cle, valeur in (analyse.lire_catalogue(nom) or {}).items():
                if re.search(r"\w\((s|es|ies)\)", valeur):
                    fautes.setdefault(nom, []).append(repr(valeur[:60]))
        self.assertEqual(fautes, {}, "pluriels anglais entre parenthèses")

    def _accords(self):
        """Chaque appel à une fonction d'accord dont les deux gabarits sont
        écrits sur place : ``(fichier, appel, nom, un, plusieurs, valeurs)``.

        ``valeurs`` : le membre droit du ``%`` qui suit l'appel — à travers
        un ``a if x else b`` —, ou ``None`` quand rien ne le remplit ici."""
        import ast

        for chemin in analyse.sources():
            arbre = ast.parse(chemin.read_text(encoding="utf-8"))
            parents = {enfant: noeud for noeud in ast.walk(arbre)
                       for enfant in ast.iter_child_nodes(noeud)}
            for noeud in ast.walk(arbre):
                if not isinstance(noeud, ast.Call) or len(noeud.args) != 3:
                    continue
                nom = getattr(noeud.func, "id",
                              getattr(noeud.func, "attr", ""))
                if nom not in self.ACCORDS:
                    continue
                gabarits = [a.args[0].value for a in noeud.args[1:]
                            if isinstance(a, ast.Call) and a.args
                            and isinstance(a.args[0], ast.Constant)]
                if len(gabarits) != 2:
                    continue             # des gabarits venus d'une table
                monte = noeud
                while (isinstance(parents.get(monte), ast.IfExp)
                       and parents[monte].test is not monte):
                    monte = parents[monte]
                parent = parents.get(monte)
                suivi = (isinstance(parent, ast.BinOp)
                         and isinstance(parent.op, ast.Mod)
                         and parent.left is monte)
                yield (chemin, noeud, nom, gabarits[0], gabarits[1],
                       parent.right if suivi else None)

    def test_les_deux_gabarits_d_un_accord_portent_les_memes_marques(self):
        """``plural(n, un, plusieurs) % valeurs`` : un gabarit qui n'aurait
        pas les marques de l'autre ferait tomber le message à l'un des deux
        nombres — celui qu'aucun essai n'a joué."""
        fautes, vus = [], 0
        for chemin, noeud, _nom, un, plusieurs, _valeurs in self._accords():
            vus += 1
            if analyse.marques(un) != analyse.marques(plusieurs):
                fautes.append("%s:%d %r / %r" % (chemin.name, noeud.lineno,
                                                 un[:50], plusieurs[:50]))
        self.assertEqual(fautes, [])
        self.assertGreater(vus, 150)

    def test_chaque_accord_recoit_autant_de_valeurs_que_de_marques(self):
        """Lu dans le code, sans le jouer : ``counted`` remplit lui-même son
        unique nombre, et rien ne le suit ; ``plural`` est suivi d'autant de
        valeurs que son gabarit a de marques. Un message qu'aucun essai ne
        fait naître tomberait sinon le jour où il s'affiche."""
        import ast

        fautes, suivis = [], 0
        for chemin, noeud, nom, un, _plusieurs, valeurs in self._accords():
            marques = len([m for m in analyse.marques(un)[0] if m != "%%"])
            lieu = "%s:%d %r" % (chemin.name, noeud.lineno, un[:50])
            if nom == "counted":
                if marques != 1 or valeurs is not None:
                    fautes.append(lieu + " : counted veut une marque, et "
                                  "rien derrière")
                continue
            if valeurs is None:
                continue                 # rempli plus loin, ou gardé tel quel
            suivis += 1
            recues = (len(valeurs.elts) if isinstance(valeurs, ast.Tuple)
                      else 1)
            if recues != marques:
                fautes.append("%s : %d marque(s), %d valeur(s)"
                              % (lieu, marques, recues))
        self.assertEqual(fautes, [])
        self.assertGreater(suivis, 80)

    #: « %d fichiers », « %d nouveaux presets » : un compte, et le mot qui
    #: le suit, au pluriel.
    COMPTE_PLURIEL = re.compile(r"%\+?d\s+([^\W\d]+(?:-[^\W\d]+)*[sx])\b")
    #: Les mots qui ne s'accordent pas, et les unités dont le nombre n'est
    #: jamais un : « 3 voix », « 4 pas », « 12 ms », « 16 bits ».
    INVARIABLES = frozenset({"ms", "bits", "octets", "voix", "pas", "fois"})
    #: Au pluriel à bon droit : un plafond écrit dans le code, un compte que
    #: la logique tient au-dessus de un, un numéro qui n'est pas un compte.
    TOUJOURS_PLUSIEURS = frozenset({
        # -- un plafond, une constante ------------------------------------- #
        "un clip ne dépasse pas %d mesures",
        "le Deluge connaît %d sections au plus",
        "au plus %d sections",
        "Ces chemins dépassent %d caractères. FAT32 s'arrête à 255, et le "
        "Deluge peut tronquer avant.",
        "Plus de %d niveaux de dossiers : la navigation sur l'écran de la "
        "machine devient fastidieuse.",
        "Le nom fait %d caractères (maximum %d).",
        "tranches de %d mesures",
        "Les %d plus récents ; « Ouvrir un morceau du Deluge… » montre les "
        "%d de la carte.",
        "Écrire %s : %d cycles de %d échantillons, prélevés du début à la "
        "fin de « %s ». Aucun fichier existant n'est remplacé.%sContinuer ?",
        # -- un compte que la logique tient à deux ou plus ------------------- #
        "l'archive contient %d firmwares au lieu d'un seul",
        "de %d demi-tons",
        "%d demi-tons",
        "le morceau sort du ton à %d endroits, de %d hauteurs : c'est "
        "peut-être son langage",
        "%s revient à %d endroits du morceau : une couleur, plus qu'une "
        "fausse note isolée",
        "%s : %d notes très brèves dans le clip. À ce nombre, c'est une "
        "manière de jouer, pas des pads effleurés : je ne corrige rien.",
        "Une section de %d mesures",
        "« %s » dure %d mesures. La plupart des morceaux avancent par 4, 8 "
        "ou 16 : une mesure de plus ou de moins se remarque — si c'est "
        "voulu, c'est un effet.",
        "Descendre la basse de %d octaves",
        "Porter la section à %d mesures",
        "les %d pistes sont toutes à moins de 5 %% du centre",
        "Les %d pistes jouent toutes au milieu : elles se masquent les unes "
        "les autres. Écarter celles qui ne portent ni le grave ni le chant "
        "ouvre le mélange.",
        "%d pistes envoient plus de %d à la réverbération du Deluge : son "
        "retour couvre le son direct",
        "%d pistes envoient beaucoup à la réverbération : les attaques se "
        "noient, et le mélange recule.",
        "La dernière sauvegarde date de %d jours.",
        "%s (gamme libre, %d notes)",
        "%d canaux",
        "%d canaux : le Deluge ne lit que le mono et la stéréo",
        "Vérification de %d fichiers soupçonnés en double…",
        "%d variantes du son, toutes dans le style. Cliquez pour écouter.",
        "%d variantes du son retouché, toutes dans le style et avec vos "
        "retouches. Cliquez pour écouter.",
        "Clip %s : %d mesures, la seconde moitié répète la première — "
        "variez-la.",
        "Structure du genre : %d sections, les variations qu'elles appellent "
        "ajoutées aux pistes.",
        "Écoute des %d premières mesures de « %s ».",
        # -- une progression, « 3/12 fichiers » -------------------------------- #
        "Sauvegarde — %d/%d fichiers",
        # -- un numéro, pas un compte ------------------------------------------ #
        "Contrôleur %d appris : choisissez ce qu'il règle.",
        "« %s » quitte le pad %d de la banque %d des favoris d'échantillons "
        "du Deluge.",
        "« %s » va sur le pad %d de la banque %d des favoris d'échantillons "
        "du Deluge.",
    })

    def _comptes_sans_accord(self) -> dict[str, str]:
        """Les textes traduisibles qui portent « %d mot au pluriel » sans
        passer par une fonction d'accord : ``{texte: fichier}``."""
        import ast

        trouves = {}
        for chemin in analyse.sources():
            arbre = ast.parse(chemin.read_text(encoding="utf-8"))
            parents = {enfant: noeud for noeud in ast.walk(arbre)
                       for enfant in ast.iter_child_nodes(noeud)}

            def nom(appel) -> str:
                return getattr(appel.func, "id",
                               getattr(appel.func, "attr", ""))

            for noeud in ast.walk(arbre):
                if not (isinstance(noeud, ast.Call)
                        and nom(noeud) in ("tr", "N_") and noeud.args
                        and isinstance(noeud.args[0], ast.Constant)
                        and isinstance(noeud.args[0].value, str)):
                    continue
                texte = noeud.args[0].value
                mots = set(self.COMPTE_PLURIEL.findall(texte))
                if not mots - self.INVARIABLES:
                    continue
                parent = parents.get(noeud)
                if isinstance(parent, ast.Call) \
                        and nom(parent) in self.ACCORDS:
                    continue
                # Une paire rangée dans une table, donnée plus loin à une
                # fonction d'accord.
                if isinstance(parent, ast.Tuple) and sum(
                        isinstance(e, ast.Call) and nom(e) == "N_"
                        for e in parent.elts) == 2:
                    continue
                trouves[texte] = chemin.name
        return trouves

    def test_aucun_compte_au_pluriel_sans_accord(self):
        """« %d fichiers » écrit tel quel dit « 1 fichiers » : un compte suivi
        d'un pluriel passe par ``counted`` ou ``plural`` — ou s'inscrit dans
        la liste de ceux qui sont au pluriel à bon droit, avec sa raison."""
        trouves = self._comptes_sans_accord()
        neufs = {texte: fichier for texte, fichier in trouves.items()
                 if texte not in self.TOUJOURS_PLUSIEURS}
        self.assertEqual(neufs, {}, "comptes au pluriel sans accord")
        perimes = sorted(self.TOUJOURS_PLUSIEURS - set(trouves))
        self.assertEqual(perimes, [], "la liste nomme des textes disparus")

    def test_counted_accorde_et_remplit(self):
        un, plusieurs = "%d mesure", "%d mesures"
        self.assertEqual(i18n.counted(0, un, plusieurs), "0 mesure")
        self.assertEqual(i18n.counted(1, un, plusieurs), "1 mesure")
        self.assertEqual(i18n.counted(2, un, plusieurs), "2 mesures")
        i18n.set_language("en")
        self.assertEqual(i18n.counted(0, un, plusieurs), "0 bars")
        self.assertEqual(i18n.counted(1, un, plusieurs), "1 bar")
        self.assertEqual(i18n.counted(2, un, plusieurs), "2 bars")

    def test_un_nombre_a_virgule_suit_la_regle_de_sa_langue(self):
        """« 1,5 octave » en français — le pluriel commence à deux —,
        « 1.5 octaves » en anglais, où seul « un » est singulier."""
        un, plusieurs = "%s octave", "%s octaves"
        for nombre, attendu in ((0.5, un), (1.0, un), (1.5, un),
                                (2.0, plusieurs), (-1.5, un),
                                (-2.0, plusieurs)):
            self.assertEqual(i18n.plural(nombre, un, plusieurs), attendu)
        i18n.set_language("en")
        for nombre, attendu in ((0.5, plusieurs), (1.0, un),
                                (1.5, plusieurs), (2.0, plusieurs),
                                # Le signe ne compte pas : « −1 semitone ».
                                (-1.0, un), (-2.0, plusieurs)):
            self.assertEqual(i18n.plural(nombre, un, plusieurs), attendu)

    def test_un_texte_garde_s_accorde_en_francais(self):
        """Un texte gardé (l'index, l'historique) reste en français quelle
        que soit la langue : son pluriel suit la règle du français."""
        un, plusieurs = "%d rangée", "%d rangées"
        for langue in ("fr", "en"):
            i18n.set_language(langue)
            self.assertEqual(i18n.stored_plural(1, un, plusieurs) % 1,
                             "1 rangée")
            self.assertEqual(i18n.stored_plural(2, un, plusieurs) % 2,
                             "2 rangées")
            self.assertEqual(i18n.stored_plural(1.5, un, plusieurs), un)

    def test_un_texte_garde_avant_s_accorde_a_l_affichage(self):
        """L'index d'avant garde « 3 '&' non échappé(s) corrigé(s) » : à
        l'affichage, chaque parenthèse suit le nombre qui la précède."""
        for avant, apres in (
                ("3 erreur(s)", "3 erreurs"),
                ("1 erreur(s)", "1 erreur"),
                ("0 erreur(s)", "0 erreur"),
                ("2 '&' non échappé(s) corrigé(s)",
                 "2 '&' non échappés corrigés"),
                ("1 balise(s) fermante(s) orpheline(s) ignorée(s)",
                 "1 balise fermante orpheline ignorée"),
                ("4 balise(s) non fermée(s) refermée(s)",
                 "4 balises non fermées refermées"),
                ("BOM UTF-8 retiré ; 2 attribut(s) dupliqué(s) supprimé(s)",
                 "BOM UTF-8 retiré ; 2 attributs dupliqués supprimés"),
                ("3 erreur(s), 1 avertissement(s), 0 remarque(s)",
                 "3 erreurs, 1 avertissement, 0 remarque"),
                ("5 preset(s), kit(s) ou morceau(x)",
                 "5 presets, kits ou morceaux"),
                ("1 preset(s), kit(s) ou morceau(x)",
                 "1 preset, kit ou morceau"),
                ("2 canal(aux)", "2 canaux"),
                ("1 canal(aux)", "1 canal"),
                # Le résumé d'un kit se gardait « %d rangées » à tout compte.
                ("1 rangées", "1 rangée"),
                ("0 rangées", "aucune rangée"),
                ("16 rangées", "16 rangées"),
                # Sans nombre devant, rien ne dit le compte : tel quel.
                ("fichier(s) écarté(s)", "fichier(s) écarté(s)"),
                # Une parenthèse qui n'est pas un pluriel reste.
                ("3 fichiers (dont 2 neufs)", "3 fichiers (dont 2 neufs)")):
            with self.subTest(avant=avant):
                self.assertEqual(i18n.tr_stored(avant), apres)
        i18n.set_language("en")
        for avant, apres in (
                ("3 erreur(s)", "3 errors"),
                ("1 erreur(s)", "1 error"),
                ("BOM UTF-8 retiré ; 2 '&' non échappé(s) corrigé(s)",
                 "UTF-8 BOM removed; 2 unescaped '&' fixed"),
                ("1 balise(s) fermée(s) dans le désordre",
                 "1 tag closed out of order"),
                ("3 balises fermées dans le désordre",
                 "3 tags closed out of order"),
                ("1 rangées", "1 row"),
                ("1 rangée", "1 row"),
                ("0 rangées", "no rows"),
                ("16 rangées", "16 rows")):
            with self.subTest(avant=avant, langue="en"):
                self.assertEqual(i18n.tr_stored(avant), apres)


class TestLesBilansSAccordent(LangueCase):
    """Les bilans que le cœur écrit, dans les deux nombres et les deux
    langues : « 1 fichier posé », « 3 fichiers posés »."""

    def test_le_bilan_d_une_analyse(self):
        from delugeapp.core.scan import ScanResult

        un = ScanResult(samples=1, presets=1, kits=1, songs=1, errors=["x"],
                        skipped=1, seconds=2.0)
        plusieurs = ScanResult(samples=3, presets=0, kits=2, songs=5,
                               errors=["x", "y"], skipped=4, seconds=2.0)
        self.assertEqual(
            un.summary(),
            "Analyse terminée : 1 échantillon, 1 preset, 1 kit, 1 morceau "
            "(1 inchangé) en 2,0 s — 1 erreur")
        self.assertEqual(
            plusieurs.summary(),
            "Analyse terminée : 3 échantillons, 0 preset, 2 kits, 5 morceaux "
            "(4 inchangés) en 2,0 s — 2 erreurs")
        i18n.set_language("en")
        for morceau in ("1 sample, 1 preset, 1 kit, 1 song", "(1 unchanged)",
                        "— 1 error"):
            self.assertIn(morceau, un.summary())
        for morceau in ("3 samples, 0 presets, 2 kits, 5 songs",
                        "(4 unchanged)", "— 2 errors"):
            self.assertIn(morceau, plusieurs.summary())

    def test_le_resume_d_un_kit_se_garde_accorde(self):
        from delugeapp.core import scan

        self.assertEqual([scan._rows_summary(n) for n in (0, 1, 2, 16)],
                         ["aucune rangée", "1 rangée", "2 rangées",
                          "16 rangées"])
        i18n.set_language("en")
        # Gardé en français quelle que soit la langue…
        self.assertEqual(scan._rows_summary(2), "2 rangées")
        # … et traduit à l'affichage.
        self.assertEqual([i18n.tr_stored(scan._rows_summary(n))
                          for n in (0, 1, 16)],
                         ["no rows", "1 row", "16 rows"])

    def test_le_bilan_d_un_envoi(self):
        from delugeapp.core.cardimport import ImportResult

        un = ImportResult(written=["a"], converted=["a"], errors=["e"],
                          stopped=True)
        plusieurs = ImportResult(written=["a", "b", "c"],
                                 converted=["a", "b"], errors=["e", "f"])
        self.assertEqual(un.summary(), "1 fichier posé sur la carte, dont 1 "
                         "converti, 1 erreur, interrompu")
        self.assertEqual(plusieurs.summary(), "3 fichiers posés sur la "
                         "carte, dont 2 convertis, 2 erreurs")
        i18n.set_language("en")
        self.assertEqual(un.summary(), "1 file put on the card, 1 of them "
                         "converted, 1 error, interrupted")
        self.assertEqual(plusieurs.summary(), "3 files put on the card, 2 of "
                         "them converted, 2 errors")

    def test_les_bilans_d_une_synchronisation(self):
        from collections import Counter

        from delugeapp.core import cardsync

        effet = cardsync.SyncResult(
            done=Counter(pull=1, push=2, conflict=1, delete_local=3),
            errors=["e"])
        self.assertEqual(
            effet.summary(),
            "1 changé des deux côtés, 3 supprimés sur le Deluge, 1 reçu du "
            "Deluge, 2 envoyés au Deluge, 1 erreur")
        echange = cardsync.Exchange(
            when=0.0, counts={"pull": 1, "push": 2, "delete_local": 1,
                              "delete_card": 3}, errors=["a", "b"])
        self.assertEqual(
            echange.summary(),
            "1 reçu, 2 envoyés, 1 retiré, le Deluge ne l'a plus, 3 supprimés "
            "de la carte, 2 erreurs")
        plan = cardsync.SyncPlan(actions=[
            cardsync.Action("pull", "a"), cardsync.Action("conflict", "b"),
            cardsync.Action("delete_local", "c"),
            cardsync.Action("delete_local", "d")])
        self.assertEqual(plan.summary(), "1 à recevoir, 1 changé des deux "
                         "côtés, 2 supprimés sur le Deluge")
        seule = cardsync.BackupUpdate(added=["a"], replaced=["b"],
                                      kept=["c"], errors=["d"])
        self.assertEqual(
            seule.summary(),
            "1 ajouté, 1 remplacé (ancienne version gardée), 1 absent de la "
            "carte, gardé, 1 erreur")
        double = cardsync.BackupUpdate(added=["a"] * 2, replaced=["b"] * 2,
                                       kept=["c"] * 2, errors=["d"] * 2)
        self.assertEqual(
            double.summary(),
            "2 ajoutés, 2 remplacés (anciennes versions gardées), 2 absents "
            "de la carte, gardés, 2 erreurs")
        i18n.set_language("en")
        self.assertEqual(
            effet.summary(),
            "1 changed on both sides, 3 deleted on the Deluge, 1 received "
            "from the Deluge, 2 sent to the Deluge, 1 error")
        self.assertEqual(
            echange.summary(),
            "1 received, 2 sent, 1 removed, the Deluge no longer has it, 3 "
            "deleted from the card, 2 errors")
        self.assertEqual(
            seule.summary(),
            "1 added, 1 replaced (old version kept), 1 missing from the "
            "card, kept, 1 error")


class TestCeQueLApplicationEcritSuitLaLangue(LangueCase):
    """Ce que l'application écrit — sur la carte, dans un fichier — se
    nomme dans la langue de l'interface au moment de l'écriture. Les clés
    du code, elles, restent en français."""

    def _deux_langues(self, fabriquer):
        francais = fabriquer()
        i18n.set_language("en")
        try:
            return francais, fabriquer()
        finally:
            i18n.set_language("fr")

    def test_les_clips_d_un_morceau(self):
        from delugeapp.core import songwriter
        from delugeapp.core.model import SynthPreset

        def noms():
            return [songwriter.preset_song(
                SynthPreset.new("S"), name="S", bpm=120, genre="techno",
                role=role).clips[0].name
                for role in ("bass", "lead", "pluck", "pad")]

        fr, en = self._deux_langues(noms)
        self.assertEqual(fr, ["Basse", "Melodie", "Arpege", "Accords"])
        self.assertEqual(en, ["Bass", "Melody", "Arpeggio", "Chords"])

    def test_les_sections_d_une_esquisse(self):
        from delugeapp.core import sketch, songwriter, theory

        progression = theory.progression(57, "mineur", "techno", bars=4,
                                         seed=1)

        def noms():
            resultat = sketch.sketch(progression, genre="techno", seed=1)
            spec = songwriter.sketch_song(resultat, name="E", bpm=124,
                                          genre="techno")
            doc = songwriter.build(spec)
            return [el.get("clipName") for el in doc.root.iter()
                    if el.get("clipName")]

        fr, en = self._deux_langues(noms)
        self.assertIn("Intro Accords", fr)
        self.assertIn("Montee Basse", fr)
        self.assertIn("Intro Chords", en)
        self.assertIn("Build-up Bass", en)
        self.assertEqual(len(fr), len(en))
        self.assertTrue(all(n.isascii() for n in fr + en))
        # Les rôles des sections tiennent toujours à leur nom français.
        self.assertEqual(sketch.section_kind("Montée"), "montée")

    def test_une_boucle_decoupee(self):
        from delugeapp.core import slicer, songwriter

        tranches = slicer.SliceSet(
            rel="SAMPLES/DRUMS/Kick/808.wav", sr=44100, frames=88200,
            slices=[slicer.Slice(i * 22050, (i + 1) * 22050)
                    for i in range(4)], bpm=120.0)
        fr, en = self._deux_langues(
            lambda: songwriter.slices_song(tranches, name="B").clips[0].name)
        self.assertEqual((fr, en), ("Boucle", "Loop"))

    def test_les_dossiers_d_un_rangement_par_duree(self):
        from delugeapp.core import organize

        def dossiers():
            return [organize._bucket_for({"duration": d}, "duration")
                    for d in (0.5, 2.0, 10.0, 60.0)]

        fr, en = self._deux_langues(dossiers)
        self.assertEqual(fr, ["Moins de 1 s", "1 a 5 s", "5 a 30 s",
                              "Plus de 30 s"])
        self.assertEqual(en, ["Under 1 s", "1 to 5 s", "5 to 30 s",
                              "Over 30 s"])

    def test_un_nom_vide(self):
        from delugeapp.core import sdcard

        fr, en = self._deux_langues(lambda: sdcard.safe_deluge_name(""))
        self.assertEqual((fr, en), ("SANS NOM", "UNTITLED"))

    def test_le_dossier_d_une_sauvegarde(self):
        """Le dossier se nomme dans la langue ; le manifeste garde le
        libellé en clé, que la page Santé traduit à l'affichage."""
        from delugeapp.core import backup, sdcard

        with tempfile.TemporaryDirectory() as dossier:
            racine = Path(dossier) / "carte"
            for sous in ("SONGS", "SYNTHS", "KITS", "SAMPLES"):
                (racine / sous).mkdir(parents=True)
            (racine / "SONGS" / "A.XML").write_text("<song/>",
                                                     encoding="utf-8")
            carte = sdcard.SDCard(racine)
            fr, en = self._deux_langues(lambda: backup.create_backup(
                carte, Path(dossier) / "sauvegardes", label="manuelle"))
            self.assertTrue(fr.path.name.endswith("_manuelle"), fr.path)
            self.assertTrue(en.path.name.endswith("_manual"), en.path)
            relus = backup.list_backups(Path(dossier) / "sauvegardes")
            self.assertEqual({b.label for b in relus}, {"manuelle"})

    def test_les_pistes_d_un_export_midi(self):
        from delugeapp.core import midifile
        from delugeapp.core.accomp import NoteEvent

        parties = {"Accords": [NoteEvent(0, 16, 60, 90)],
                   "Basse": [NoteEvent(0, 4, 36, 100)]}
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "e.mid"

            def ecrire():
                midifile.parts_to_midi(chemin, parties, 120,
                                       markers=[(0.0, "Montée")])
                return chemin.read_bytes()

            fr, en = self._deux_langues(ecrire)
        for texte in (b"Accords", b"Basse", b"Montee"):
            self.assertIn(texte, fr)
        for texte in (b"Chords", b"Bass", b"Build-up"):
            self.assertIn(texte, en)
        self.assertNotIn(b"Accords", en)


class TestLeLanceur(LangueCase):

    def test_la_langue_des_reglages_est_prise_au_demarrage(self):
        import main as lanceur
        from delugeapp import config

        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "settings.json"
            chemin.write_text('{"language": "en"}', encoding="utf-8")
            with mock.patch.object(config, "SETTINGS_PATH", chemin):
                self.assertEqual(lanceur._choose_language(), "en")
            self.assertEqual(i18n.language(), "en")
            chemin.write_text('{"language": "fr"}', encoding="utf-8")
            with mock.patch.object(config, "SETTINGS_PATH", chemin):
                self.assertEqual(lanceur._choose_language(), "fr")
            chemin.write_text('{"language": "klingon"}', encoding="utf-8")
            with mock.patch.object(config, "SETTINGS_PATH", chemin):
                self.assertEqual(lanceur._choose_language(), "en")

    def test_une_installation_neuve_demarre_en_anglais(self):
        """Pas encore de réglages : l'anglais, comme la plupart de ceux qui
        téléchargent l'application. Qui a choisi le français le garde."""
        import main as lanceur
        from delugeapp import config

        self.assertEqual(config.Settings().language, "en")
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "settings.json"
            with mock.patch.object(config, "SETTINGS_PATH", chemin):
                self.assertFalse(chemin.exists())
                self.assertEqual(lanceur._choose_language(), "en")
                self.assertEqual(i18n.language(), "en")
                reglages = config.load_settings()
                reglages.language = "fr"
                config.save_settings(reglages)
                self.assertEqual(lanceur._choose_language(), "fr")

    def test_l_aide_de_la_ligne_de_commande_parle_la_langue(self):
        import main as lanceur

        i18n.set_language("en")
        with self.assertRaises(SystemExit), \
                mock.patch("sys.stdout") as sortie:
            lanceur._parse_args(["--help"])
        texte = "".join(str(appel.args[0]) for appel in sortie.write.mock_calls
                        if appel.args)
        self.assertNotIn("vide l'index", texte)
        self.assertIn("SD card", texte)
        self.assertFalse(_ACCENTS & set(texte), texte)


if __name__ == "__main__":
    unittest.main()
