# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/ui/batchrun.py`` : le parcours des lots."""

TEXTS = {
    # Chantier 4 : le parcours des lots de volume
    "recherche « %s »": "search “%s”",
    "catégorie %s": "category %s",
    "La liste est vide : rien à régler.":
        "The list is empty: nothing to adjust.",
    "Volume par lots…": "Batch volume…",
    "Lecture des volumes…": "Reading the volumes…",
    "%d fichier": "%d file",
    "%d fichiers": "%d files",
    "Annuler le dernier lot": "Undo the last batch",
    "Annulation du lot…": "Undoing the batch…",
    "Lot annulé : %s.": "Batch undone: %s.",
    "%s : %s": "%s: %s",
    "… et %d autre.": "… and %d more.",
    "… et %d autres.": "… and %d more.",
    "Volume par lots": "Batch volume",
    "Ces fichiers sont laissés tels quels :\n\n%s":
        "These files are left as they are:\n\n%s",
    "Remettre %s tels qu'ils étaient avant le dernier lot ?\n\nUn fichier "
    "qui a changé depuis est laissé tel quel.":
        "Put %s back as they were before the last batch?\n\nA file that has "
        "changed since is left as it is.",
    "Annulation arrêtée : %s. [Annuler le dernier lot] remet le reste.":
        "Undo stopped: %s. [Undo the last batch] puts the rest back.",
    "Volume par lots arrêté : %s.": "Batch volume stopped: %s.",
    "Volume par lots : %s.": "Batch volume: %s.",
    "%s [Annuler le dernier lot] revient en arrière.":
        "%s [Undo the last batch] goes back.",
    "Volume par lots : arrêté sur une erreur.":
        "Batch volume: stopped on an error.",
    "Le travail s'est arrêté sur une erreur :\n\n%s\n\nCe qui était déjà "
    "fait le reste. [Annuler le dernier lot] remet les fichiers déjà "
    "récrits, ou finit une annulation commencée.":
        "The work stopped on an error:\n\n%s\n\nWhat was already done stays "
        "done. [Undo the last batch] puts back the files already rewritten, "
        "or finishes an undo that had started.",
    "Annulation incomplète : %s. [Annuler le dernier lot] réessaie.":
        "Undo incomplete: %s. [Undo the last batch] tries again.",
    # Les morceaux, en place ; la synchronisation (3 décembre 2026)
    "La carte se synchronise : le lot attend qu'elle ait fini. Réessayez "
    "dans un instant.":
        "The card is syncing: the batch waits until it has finished. Try "
        "again in a moment.",
    "Récrire en place %s ?\n\nDans chaque morceau, seuls les volumes des "
    "pistes changent — rien d'autre n'est touché. L'original de chacun est "
    "gardé hors de la carte, et [Annuler le dernier lot] le remet.\n\nUn "
    "morceau ouvert sur le Deluge doit y être rechargé : l'enregistrer "
    "là-bas effacerait le lot.":
        "Rewrite %s in place?\n\nIn each song, only the track volumes change "
        "— nothing else is touched. The original of each one is kept off the "
        "card, and [Undo the last batch] puts it back.\n\nA song open on the "
        "Deluge must be reloaded there: saving it there would erase the "
        "batch.",
}
