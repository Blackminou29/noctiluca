# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/ui/widgets/studio.py``."""

TEXTS = {
    # Les verdicts
    "Erreur probable": "Probable mistake",
    "À écouter": "Worth a listen",
    "Voulu": "Intended",
    "Réglage": "Setting",
    "Proposition": "Suggestion",

    # La barre du morceau
    "Écouter": "Listen",
    "Lance l'écoute  (Espace)": "Starts playback  (Space)",
    "Arrêter": "Stop",
    "Arrêter : coupe l'écoute en cours  (Espace)":
        "Stop: cuts the current playback  (Space)",
    "En boucle": "Loop",
    "En boucle : l'écoute repart à son début, en mesure, jusqu'à "
    "« Arrêter ». Éteint, elle joue une fois":
        "Loop: playback starts over, in time, until “Stop”. Off, it plays "
        "once",
    "Défaire": "Undo",
    "Défait le dernier geste  (Ctrl+Z)": "Undoes the last action  (Ctrl+Z)",
    "Refaire": "Redo",
    "Refait le geste défait  (Ctrl+Y)": "Redoes the undone action  (Ctrl+Y)",
    "Morceau": "Song",
    "Ouvrir un morceau du Deluge, reprendre un brouillon":
        "Open a song from the Deluge, pick up a draft",

    # Les cartes du guide
    "Tel quel": "As it is",
    "Joue le passage tel qu'il est, pour le comparer aux corrections ; rien "
    "ne change":
        "Plays the passage as it is, to compare it with the fixes; nothing "
        "changes",
    "joue le passage ainsi corrigé, sur une copie : le morceau ne change pas":
        "plays the passage with this fix, on a copy: the song does not "
        "change",
    "Mon avis :": "My view:",
    "applique cette correction au morceau ; [Défaire] la rend  (rien n'est "
    "écrit sur la carte)":
        "applies this fix to the song; [Undo] takes it back  (nothing is "
        "written to the card)",
    "Compris": "Got it",
    "Range cette remarque : elle ne reviendra pas dans ce morceau":
        "Puts this remark away: it will not come back in this song",
    "C'est voulu": "It's intended",
    "Ce n'est pas une erreur, c'est votre choix : le guide n'en parlera plus "
    "dans ce morceau, et s'en souviendra pour les suivants":
        "Not a mistake, your choice: the guide will not bring it up again "
        "in this song, and will remember it for the next ones",
    "Pourquoi ?": "Why?",
    "Montre ce qui a fait douter le guide, et ce qui plaide pour un choix de "
    "votre part":
        "Shows what made the guide doubt, and what suggests a choice of "
        "yours",
    "Ce qui fait douter :": "What raises a doubt:",
    "Ce qui plaide pour un choix :": "What suggests a choice:",
    "Garder « %s »": "Keep “%s”",
    "joue cette proposition avec le morceau, sur une copie : rien ne change":
        "plays this suggestion with the song, on a copy: nothing changes",
    "ajoute cette proposition au morceau ; [Défaire] la retire  (rien n'est "
    "écrit sur la carte)":
        "adds this suggestion to the song; [Undo] removes it  (nothing is "
        "written to the card)",

    # Le panneau
    "Le guide": "The guide",
    "Étape suivante": "Next step",
    "Passe à l'étape suivante du morceau ; toutes restent ouvertes, dans "
    "l'ordre que vous voulez":
        "Moves on to the song's next step; all of them stay open, in the "
        "order you like",
    "attend un morceau": "is waiting for a song",
    "Composez un morceau, ou ouvrez une boucle faite sur le Deluge : le "
    "guide la lira, dira ce qui accroche et proposera la suite.":
        "Compose a song, or open a loop made on the Deluge: the guide will "
        "read it, say what catches the ear and suggest what comes next.",
    "a lu le morceau · %s": "has read the song · %s",
    "%d point relevé": "%d point noted",
    "%d points relevés": "%d points noted",
    "a lu le morceau · rien n'accroche":
        "has read the song · nothing catches the ear",
    "Rien n'accroche : ce que vous entendez tient debout. Continuez.":
        "Nothing catches the ear: what you hear stands up. Carry on.",
    "Ensuite : %s": "Next: %s",
    "Ouvrir le guide": "Open the guide",
    "Ouvrir le guide : ce qu'il a lu, ce qui accroche, ce qu'il propose":
        "Open the guide: what it has read, what catches the ear, what it "
        "suggests",
    "Replier le guide": "Fold the guide",
    "Replier le guide en une languette, pour laisser la place au plan de "
    "travail ; un clic le rouvre":
        "Fold the guide into a tab, to leave room for the workbench; one "
        "click opens it again",

    # La tranche de mixage
    # Les points d'une étape : réglé, à voir, pas encore mesuré
    "réglé": "settled",
    "%s : réglé — rien à redire, ou vous avez dit que c'était voulu":
        "%s: settled — nothing to say, or you said it was intended",
    "à voir": "to look at",
    "%s : à voir — un clic montre ce que le guide a mesuré, et ce qu'il "
    "propose":
        "%s: to look at — a click shows what the guide measured, and what it "
        "suggests",
    "pas encore mesuré": "not measured yet",
    "%s : pas encore mesuré — le guide le jugera dès que sa mesure sera faite":
        "%s: not measured yet — the guide will judge it as soon as its "
        "measurement is done",
    # Les points d'une étape : réglé, à voir, pas encore mesuré
    "a lu le morceau · pas encore mesuré":
        "has read the song · not measured yet",
    "Le morceau en cours : d'où il vient et ce qu'il est — et, un instant, "
    "chaque message de l'application":
        "The current song: where it comes from and what it is — and, for a "
        "moment, every message from the application",
    "BPM": "BPM",
    "Tonalité": "Key",
    "Position": "Position",
    "Le tempo du morceau": "The song's tempo",
    "Où en est l'écoute : mesure, temps, double croche":
        "Where playback stands: bar, beat, sixteenth",
    "Entendu": "Heard",
    "La tonalité que le guide entend dans le morceau":
        "The key the guide hears in the song",
    "La tonalité que le guide entend dans le morceau — celle qui est réglée "
    "est %s":
        "The key the guide hears in the song — the key that is set is %s",
    "La tonalité réglée du morceau": "The key set for the song",
}
