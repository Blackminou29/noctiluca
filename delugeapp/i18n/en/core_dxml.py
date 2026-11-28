# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/core/dxml.py`` : la lecture des XML du Deluge.

Les anomalies réparées se gardent en français dans l'index ; elles se
traduisent à l'affichage, par ``tr_stored``."""

TEXTS = {
    "BOM UTF-8 retiré": "UTF-8 BOM removed",
    "fichier UTF-16 converti en UTF-8": "UTF-16 file converted to UTF-8",
    "caractères interdits par XML 1.0 supprimés":
        "characters forbidden by XML 1.0 removed",
    "octets non UTF-8 remplacés": "non-UTF-8 bytes replaced",
    "nom d'appareil MIDI en octets 0xFF, écrit par le firmware":
        "MIDI device name in 0xFF bytes, written by the firmware",
    "balises numériques de la bêta 1.3 (performanceView) renommées":
        "numeric tags of the 1.3 beta (performanceView) renamed",
    "document multi-racines enveloppé dans <%s>":
        "multi-root document wrapped in <%s>",
    "XML illisible : %s": "unreadable XML: %s",
    "structure XML reconstruite par l'analyseur tolérant":
        "XML structure rebuilt by the tolerant parser",
    "XML illisible : aucune racine exploitable":
        "unreadable XML: no usable root",
    "fichier vide": "empty file",
    "lecture impossible de %s : %s": "could not read %s: %s",
    "%s : %s": "%s: %s",
    "document vide : rien à sérialiser": "empty document: nothing to write",
    "aucun chemin de destination pour l'enregistrement":
        "no destination path to save to",
    "dossier inaccessible %s : %s": "folder not accessible %s: %s",
    "sauvegarde .bak impossible : %s laissé intact":
        "could not make the .bak copy: %s left untouched",
    "écriture impossible de %s : %s": "could not write %s: %s",
    # Les messages comptés : le singulier et le pluriel.
    "%d '&' non échappé corrigé": "%d unescaped '&' fixed",
    "%d '&' non échappés corrigés": "%d unescaped '&' fixed",
    "%d attribut dupliqué supprimé": "%d duplicate attribute removed",
    "%d attributs dupliqués supprimés": "%d duplicate attributes removed",
    "%d balise non fermée refermée": "%d unclosed tag closed",
    "%d balises non fermées refermées": "%d unclosed tags closed",
    "%d balise fermée dans le désordre": "%d tag closed out of order",
    "%d balises fermées dans le désordre": "%d tags closed out of order",
    "%d balise fermante orpheline ignorée": "%d orphan closing tag ignored",
    "%d balises fermantes orphelines ignorées":
        "%d orphan closing tags ignored",
    "%d élément de premier niveau ignoré : %s":
        "%d top-level element ignored: %s",
    "%d éléments de premier niveau ignorés : %s":
        "%d top-level elements ignored: %s",
}
