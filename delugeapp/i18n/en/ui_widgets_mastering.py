# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/ui/widgets/mastering.py`` : ce qu'on voit du
master du fichier."""

TEXTS = {
    # Chantier 4, partie D : le master du fichier, à l'écran
    "1. Nettoyer": "1. Clean",
    "2. Égaliser": "2. Equalize",
    "3. Dynamique": "3. Dynamics",
    "4. Chaleur": "4. Warmth",
    "5. Largeur": "5. Width",
    "6. Niveau": "6. Level",
    "Passe-haut": "High-pass",
    "Retire le continu et l'infra-grave, qui ne s'entendent pas mais "
    "occupent la marge ; éteint tout en bas":
        "Removes DC offset and infrasound, which can't be heard but take up "
        "headroom; off at the very bottom",
    "Grave mono": "Mono low end",
    "Sous cette fréquence, le grave passe au centre : il tient en mono et "
    "sur toutes les enceintes ; éteint tout en bas":
        "Below this frequency, the low end moves to the centre: it holds in "
        "mono and on every speaker; off at the very bottom",
    "Grave": "Low",
    "Le plateau grave de l'égaliseur : monte ou baisse tout ce qui est sous "
    "sa fréquence":
        "The equalizer's low shelf: raises or lowers everything below its "
        "frequency",
    "Bas-médium": "Low mid",
    "La cloche du bas-médium : là où un morceau s'épaissit, vers 300 à 500 Hz":
        "The low-mid bell: where a song gets thick, around 300 to 500 Hz",
    "Haut-médium": "High mid",
    "La cloche du haut-médium : la présence, vers 2 à 3 kHz":
        "The high-mid bell: presence, around 2 to 3 kHz",
    "Aigu": "High",
    "Le plateau aigu de l'égaliseur : monte ou baisse tout ce qui est "
    "au-dessus de sa fréquence":
        "The equalizer's high shelf: raises or lowers everything above its "
        "frequency",
    "Fréq. grave": "Bass freq.",
    "La fréquence du plateau grave": "The low shelf's frequency",
    "Fréq. bas-méd.": "Low-mid freq.",
    "La fréquence de la cloche du bas-médium": "The low-mid bell's frequency",
    "Fréq. haut-méd.": "High-mid freq.",
    "La fréquence de la cloche du haut-médium":
        "The high-mid bell's frequency",
    "Fréq. aigu": "Treble freq.",
    "La fréquence du plateau aigu": "The high shelf's frequency",
    "Largeur bas-méd.": "Low-mid width",
    "La largeur de la cloche du bas-médium : petite, elle est large ; "
    "grande, elle est étroite":
        "The low-mid bell's width: small, it is wide; large, it is narrow",
    "Largeur haut-méd.": "High-mid width",
    "La largeur de la cloche du haut-médium : petite, elle est large ; "
    "grande, elle est étroite":
        "The high-mid bell's width: small, it is wide; large, it is narrow",
    "Le compresseur du grave : il tient le grave qui varie trop, sans "
    "toucher au reste":
        "The low band's compressor: it holds a low end that varies too much, "
        "without touching the rest",
    "Médium": "Mid",
    "Le compresseur du médium : il tient le médium qui varie trop, sans "
    "toucher au reste":
        "The mid band's compressor: it holds mids that vary too much, "
        "without touching the rest",
    "Le compresseur de l'aigu : il tient l'aigu qui varie trop, sans toucher "
    "au reste":
        "The high band's compressor: it holds highs that vary too much, "
        "without touching the rest",
    "Coupure basse": "Low split",
    "Où le grave s'arrête et où le médium commence, pour la dynamique":
        "Where the low band ends and the mid band begins, for dynamics",
    "Coupure haute": "High split",
    "Où le médium s'arrête et où l'aigu commence, pour la dynamique":
        "Where the mid band ends and the high band begins, for dynamics",
    "Colle": "Glue",
    "Une compression douce de tout le mélange, qui soude les pistes entre "
    "elles":
        "A gentle compression of the whole mix, which binds the tracks "
        "together",
    "Chaleur": "Warmth",
    "Une saturation douce, qui épaissit et arrondit : un goût, à doser à "
    "l'oreille":
        "A gentle saturation, which thickens and rounds: a matter of taste, "
        "to dose by ear",
    "Largeur": "Width",
    "La largeur stéréo du morceau, de mono à élargi ; le grave reste au "
    "centre":
        "The song's stereo width, from mono to widened; the lows stay in the "
        "centre",
    "Niveau": "Level",
    "Ce qu'on pousse dans le limiteur : le morceau sonne plus fort, au prix "
    "de ses crêtes":
        "What is pushed into the limiter: the song sounds louder, at the "
        "cost of its peaks",
    "Plafond": "Ceiling",
    "La crête vraie que le limiteur ne laisse jamais passer":
        "The true peak the limiter never lets through",
    "%s kHz": "%s kHz",
    "%d Hz": "%d Hz",
    "éteint": "off",
    "sous %s": "below %s",
    "%s dBTP": "%s dBTP",
    "mono": "mono",
    "tel quel": "as is",
    "%d %%": "%d%%",
    "Écouter": "Listen",
    "Écoute ce que propose l'assistant pour ce module ; un second clic rend "
    "le réglage d'avant — à niveau égal":
        "Plays what the assistant suggests for this module; a second click "
        "brings back the previous setting — at matched level",
    "Garder": "Keep",
    "Pose dans ce module ce que propose l'assistant ; [Défaire] le rend "
    "(rien n'est écrit sur la carte)":
        "Sets in this module what the assistant suggests; [Undo] brings it "
        "back (nothing is written to the card)",
    "Couleur": "Colour",
    "Deluge": "Deluge",
    "La sortie du Deluge : ses aigus adoucis, et sa saturation quand le "
    "mélange est fort — le morceau sonne comme sur la machine":
        "The Deluge's output: its softened highs, and its saturation when "
        "the mix is loud — the song sounds as it does on the machine",
    "Nette": "Clean",
    "Sans la sortie du Deluge : le mélange tel quel, plus clair, sans "
    "saturation":
        "Without the Deluge's output: the mix as it is, clearer, with no "
        "saturation",
    "en attente de la mesure du morceau": "waiting for the song's measurement",
    "proposé : %s": "suggested: %s",
    "Le niveau de chaque section vient avec la mesure du morceau":
        "Each section's level comes with the song's measurement",
    "Le niveau court de chaque section du morceau entier, contre la cible de "
    "sa destination (le trait doré) : un refrain porte plus qu'une intro ; "
    "au-dessus de la cible, la plateforme baissera le morceau":
        "The short-term level of each section of the whole song, against its "
        "destination's target (the golden line): a chorus carries more than "
        "an intro; above the target, the platform will turn the song down",
    "Limiteur": "Limiter",
    "Ce que retient, en écoute, le compresseur de chaque bande, la colle et "
    "le limiteur du master du fichier, en décibels : une barre longue, un "
    "étage qui travaille fort":
        "What each band's compressor, the glue and the limiter of the file's "
        "master hold back while listening, in decibels: a long bar, a stage "
        "working hard",
    "La corrélation de la gauche et de la droite, mesurée sur le morceau "
    "entier : +1, il est mono ; vers 0, elles n'ont rien de commun ; sous 0, "
    "elles s'opposent, et des sons s'annulent en mono":
        "The correlation of left and right, measured on the whole song: +1, "
        "it is mono; near 0, they have nothing in common; below 0, they "
        "oppose each other, and sounds cancel out in mono",
    "corrélation à mesurer": "correlation to measure",
    "corrélation %s": "correlation %s",
}
