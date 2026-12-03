# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/core/mastering.py`` : l'assistant du master du
fichier."""

TEXTS = {
    # Chantier 4, partie D : les bandes
    "le grave": "the bass",
    "le médium": "the mids",
    "l'aigu": "the highs",
    # Nettoyer
    "continu et infra-grave : %s %% de l'énergie ; côté du grave : %s %%":
        "DC offset and infrasound: %s%% of the energy; side in the bass: %s%%",
    "le continu et l'infra-grave ne s'entendent pas mais occupent la marge : "
    "le limiteur les retiendrait à la place de la musique":
        "DC offset and infrasound can't be heard but take up headroom: the "
        "limiter would hold them back instead of the music",
    "un grave en stéréo s'affaiblit en mono et fait boiter les enceintes : "
    "sous 120 Hz, le centre suffit":
        "stereo bass weakens in mono and unbalances the speakers: below "
        "120 Hz, the centre is enough",
    "rien à retirer : ni continu, ni grave en stéréo":
        "nothing to remove: no DC offset, no stereo bass",
    # Égaliser
    "pas assez de son pour lire sa couleur":
        "not enough sound to read its colour",
    "rien à corriger : le spectre ne se lit pas":
        "nothing to correct: the spectrum can't be read",
    "pente : %s dB par décade ; celle de la référence : %s":
        "slope: %s dB per decade; the reference's: %s",
    "pente : %s dB par décade ; celle d'un morceau équilibré : %s":
        "slope: %s dB per decade; a balanced song's: %s",
    "le bas-médium s'épaissit vers %d Hz, %s dB au-dessus du reste : la "
    "cloche en retire la moitié":
        "the low mids thicken around %d Hz, %s dB above the rest: the bell "
        "takes out half",
    "l'aigu manque à côté de votre référence : deux plateaux, l'aigu monte, "
    "le grave descend, redressent tout le spectre":
        "the highs are lacking next to your reference: two shelves, the "
        "highs up and the bass down, straighten the whole spectrum",
    "l'aigu manque : deux plateaux, l'aigu monte, le grave descend, "
    "redressent tout le spectre":
        "the highs are lacking: two shelves, the highs up and the bass down, "
        "straighten the whole spectrum",
    "l'aigu domine à côté de votre référence : deux plateaux, l'aigu "
    "descend, le grave monte, redressent tout le spectre":
        "the highs dominate next to your reference: two shelves, the highs "
        "down and the bass up, straighten the whole spectrum",
    "l'aigu domine : deux plateaux, l'aigu descend, le grave monte, "
    "redressent tout le spectre":
        "the highs dominate: two shelves, the highs down and the bass up, "
        "straighten the whole spectrum",
    "rien à corriger : la couleur est dans la tolérance":
        "nothing to correct: the colour is within tolerance",
    # La dynamique
    "plage sur 400 ms : grave %s dB, médium %s dB, aigu %s dB":
        "range over 400 ms: bass %s dB, mids %s dB, highs %s dB",
    "%s varie de %s dB de plus que le reste : son compresseur le tient sans "
    "toucher aux autres bandes":
        "%s varies %s dB more than the rest: its compressor holds it without "
        "touching the other bands",
    "rien à tenir : les trois bandes varient autant":
        "nothing to hold: the three bands vary alike",
    # La chaleur
    "une question de goût : rien ne se mesure":
        "a matter of taste: nothing to measure",
    "la chaleur ne corrige rien ; la proposition appuyée en met un peu":
        "warmth corrects nothing; the strong proposal adds a little",
    # La largeur
    "côté au-dessus de 120 Hz : %s %% ; corrélation %s":
        "side above 120 Hz: %s%%; correlation %s",
    "le morceau est mono : il n'y a pas de largeur à ouvrir":
        "the song is mono: there is no width to open",
    "le morceau est presque mono au-dessus du grave : un peu de largeur "
    "l'ouvre, le grave reste au centre":
        "the song is almost mono above the bass: a little width opens it "
        "up, the bass stays in the centre",
    "la gauche et la droite ont peu en commun : en mono, des sons "
    "s'annuleraient — un peu moins de largeur les rapproche":
        "left and right have little in common: in mono, some sounds would "
        "cancel out — a little less width brings them together",
    "rien à changer : la largeur est ordinaire":
        "nothing to change: the width is ordinary",
    # Le niveau
    "%s LUFS ; destination libre": "%s LUFS; free destination",
    "une destination libre ne vise aucun niveau":
        "a free destination aims at no level",
    "%s LUFS ; la destination en vise %s":
        "%s LUFS; the destination aims at %s",
    "le morceau est à son niveau": "the song is at its level",
    "le niveau se pousse dans le limiteur, qui tient les crêtes sous le "
    "plafond":
        "the level is pushed into the limiter, which keeps the peaks under "
        "the ceiling",
    # Le niveau : un limiteur qui retient déjà
    "le limiteur retient déjà : le pousser davantage écraserait le morceau":
        "the limiter is already holding back: pushing further would crush "
        "the song",
}
