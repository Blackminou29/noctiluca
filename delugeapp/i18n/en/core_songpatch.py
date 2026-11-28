# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/core/songpatch.py`` : retoucher un morceau dans
une copie."""

TEXTS = {
    "« %s » n'est pas une rangée du kit du morceau : la retouche ne peut "
    "pas l'écrire":
        "\"%s\" is not a row of the song's kit: the touch-up cannot write it",
    "deux rangées du clip désignent le même son : la retouche ne peut pas "
    "les départager":
        "two rows of the clip point to the same sound: the touch-up cannot "
        "tell them apart",
    "le clip n'a pas de rangée pour ce son du kit : la retouche ne peut pas "
    "l'écrire":
        "the clip has no row for this sound of the kit: the touch-up cannot "
        "write it",
    "rangée de notes illisible : la retouche ne peut pas la récrire":
        "unreadable row of notes: the touch-up cannot rewrite it",
    "clip sans longueur écrite : il ne se rallonge pas":
        "clip without a written length: it cannot be lengthened",
    "clip sans contenu : la retouche ne peut pas y poser de notes":
        "clip without content: the touch-up cannot put notes in it",
    "morceau sans gamme écrite : elle ne se règle pas":
        "song without a written scale: it cannot be set",
    "ce projet ne part pas d'un morceau de la carte":
        "this project does not start from a song on the card",
    "ce fichier n'est pas un morceau": "this file is not a song",
    "morceau d'un ancien firmware (format 2.x)":
        "song from an old firmware (2.x format)",
    "structure du morceau illisible": "unreadable song structure",
    "le morceau n'est plus celui que le projet a ouvert":
        "the song is no longer the one the project opened",
    "Rangée %d": "Row %d",
    "rien n'est retouché : le projet ne change ni les notes ni la gamme du "
    "morceau":
        "nothing is touched up: the project changes neither the notes nor "
        "the scale of the song",
    "Nouveau fichier : %s": "New file: %s",
    "Le morceau %s reste tel quel ; le nouveau le reprend octet pour octet, "
    "sauf ce qui suit.":
        "The song %s stays as it is; the new one takes it byte for byte, "
        "except for what follows.",
    "Gamme réglée : %s %s": "Scale set: %s %s",
    "Sons, réglages, sections et arrangement : ceux du morceau, inchangés.":
        "Sounds, settings, sections and arrangement: those of the song, "
        "unchanged.",
    "le fichier ne redonne pas l'original : rien n'est écrit":
        "the file does not give back the original: nothing is written",
    "le fichier ne se relit pas : %s": "the file cannot be read back: %s",
    "le fichier ne dit pas ce que le plan annonce : rien n'est écrit":
        "the file does not say what the plan announces: nothing is written",
    # Les messages comptés : le singulier et le pluriel.
    "%s, clip %s : %d rangée de notes retouchée":
        "%s, clip %s: %d row of notes touched up",
    "%s, clip %s : %d rangées de notes retouchées":
        "%s, clip %s: %d rows of notes touched up",
    ", longueur portée à %s mesure": ", length brought to %s bar",
    ", longueur portée à %s mesures": ", length brought to %s bars",
}
