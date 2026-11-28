# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/core/songwriter.py`` : l'écriture d'un morceau
pour le Deluge. Les noms de clips écrits dans le morceau restent en
français, comme tout ce qui va sur la carte."""

TEXTS = {
    "un morceau sans instrument ni clip ne s'écrit pas":
        "a song with no instrument and no clip cannot be written",
    "au plus %d sections": "%d sections at most",
    "trop de morceaux portent déjà ce nom":
        "too many songs already have this name",
    "%s existe déjà : rien n'a été écrit":
        "%s already exists: nothing was written",
    "écriture impossible : %s": "could not write: %s",
    "Nouveau fichier : %s": "New file: %s",
    "Remplace %s, écrit par l'atelier et inchangé depuis ; l'ancienne "
    "version est gardée dans _BACKUP":
        "Replaces %s, written by the studio and unchanged since; the old "
        "version is kept in _BACKUP",
    "%s a changé depuis que l'atelier l'a écrit : rien n'est remplacé":
        "%s has changed since the studio wrote it: nothing is replaced",
    "ancienne version non mise de côté (%s) : rien n'est remplacé":
        "old version not set aside (%s): nothing is replaced",
    "Sections : %s": "Sections: %s",
    "%d mesure": "%d bar",
    "%d mesures": "%d bars",
    "%s mesure": "%s bars",
    "aucune partie à écrire": "no part to write",
    "%s : %s, clip de %s": "%s: %s, %s clip",
    "le motif ne joue aucune rangée du kit":
        "the pattern plays none of the kit's rows",
    "esquisse vide": "empty sketch",
    "le Deluge connaît %d sections au plus":
        "the Deluge knows %d sections at most",
    "Parties : %s": "Parts: %s",
    "aucune tranche": "no slice",
    "SANS NOM": "UNTITLED",
    "Boucle": "Loop",
    # Les messages comptés : le singulier et le pluriel.
    "Tempo : %g BPM — %s, %s": "Tempo: %g BPM — %s, %s",
    "%d instrument": "%d instrument",
    "%d instruments": "%d instruments",
    "%d clip": "%d clip",
    "%d clips": "%d clips",
    "%d échantillon absent de la carte : ce son restera muet.":
        "%d sample missing from the card: this sound will stay silent.",
    "%d échantillons absents de la carte : ces sons resteront muets.":
        "%d samples missing from the card: these sounds will stay silent.",
    "%d échantillon ancien garde ses bornes d'origine.":
        "%d old sample keeps its original points.",
    "%d échantillons anciens gardent leurs bornes d'origine.":
        "%d old samples keep their original points.",
    "Batterie : kit %s, %d rangée, clip de %s":
        "Drums: kit %s, %d row, %s clip",
    "Batterie : kit %s, %d rangées, clip de %s":
        "Drums: kit %s, %d rows, %s clip",
    "Boucle : %d tranche de %s, clip de %s à %g BPM":
        "Loop: %d slice of %s, %s clip at %g BPM",
    "Boucle : %d tranches de %s, clip de %s à %g BPM":
        "Loop: %d slices of %s, %s clip at %g BPM",
}
