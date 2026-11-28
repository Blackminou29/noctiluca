# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/core/songinsert.py`` : compléter un morceau sans
le réécrire."""

TEXTS = {
    "ce fichier n'est pas un morceau": "this file is not a song",
    "morceau d'un ancien firmware (format 2.x)":
        "song from an old firmware (2.x format)",
    "morceau du firmware %s : enregistrez-le une fois sur le Deluge, qui le "
    "convertit, puis recommencez":
        "song from firmware %s: save it once on the Deluge, which converts "
        "it, then try again",
    "structure du morceau illisible": "unreadable song structure",
    "morceau sans instruments ni clips": "song without instruments or clips",
    "morceau sans clip": "song without a clip",
    "trop de morceaux portent déjà ce nom":
        "too many songs already have this name",
    "le Deluge connaît %d sections au plus":
        "the Deluge knows %d sections at most",
    "la piste %s a déjà un clip dans la section %d : en disposition grille, "
    "le nouveau y serait caché":
        "track %s already has a clip in section %d: in grid layout, the new "
        "one would be hidden there",
    "la piste %s n'a aucun clip qui serve de modèle":
        "track %s has no clip to serve as a model",
    "la section %d appartient déjà au morceau : sa durée ne change pas":
        "section %d already belongs to the song: its length does not change",
    "le fichier ne redonne pas l'original : rien n'est écrit":
        "the file does not give back the original: nothing is written",
    "le fichier ne se relit pas : %s": "the file cannot be read back: %s",
    "des éléments du morceau ont disparu":
        "elements of the song have disappeared",
    "un élément du morceau a changé : rien n'est écrit":
        "an element of the song has changed: nothing is written",
    "Nouveau fichier : %s": "New file: %s",
    "Le morceau %s reste tel quel ; le nouveau le contient octet pour octet, "
    "plus ce qui suit.":
        "The song %s stays as it is; the new one contains it byte for byte, "
        "plus what follows.",
    "Piste ajoutée : %s": "Track added: %s",
    ", répétée sans fin": ", repeated endlessly",
    "Notes au format %s (firmware %s).":
        "Notes in the %s format (firmware %s).",
    "%s existe déjà : rien n'a été écrit":
        "%s already exists: nothing was written",
    "écriture impossible : %s": "could not write: %s",
    # Les messages comptés : le singulier et le pluriel.
    "Section %d : %d clip neuf, %d repris du morceau":
        "Section %d: %d new clip, %d taken from the song",
    "Section %d : %d clips neufs, %d repris du morceau":
        "Section %d: %d new clips, %d taken from the song",
    ", %d répétition": ", %d repeat",
    ", %d répétitions": ", %d repeats",
}
