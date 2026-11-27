# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/ui/widgets/console.py``."""

TEXTS = {
    # La console du studio
    "silence": "silence",
    "%s dB": "%s dB",
    "%d %%": "%d%%",
    "centre": "centre",
    "à gauche %d %%": "%d%% left",
    "à droite %d %%": "%d%% right",
    "éteint": "off",
    "Un niveau, en décibels : tirez le curseur (Maj pour régler fin), ou la "
    "molette ; un double-clic le remet au neutre":
        "A level, in decibels: drag the fader (Shift for fine steps), or use "
        "the wheel; a double-click resets it",
    "un clic choisit la piste et montre tous les réglages de sa tranche":
        "a click selects the track and shows every setting of its strip",
    "La place de la piste, de gauche à droite ; un double-clic la recentre":
        "Where the track sits, from left to right; a double-click centres it",
    "Ce que la piste envoie à la réverbération ; un double-clic l'éteint":
        "What the track sends to the reverb; a double-click turns it off",
    "Le niveau de la piste dans le mélange, en décibels : tirez le curseur "
    "(Maj pour régler fin), ou la molette ; un double-clic le remet à 0 dB. "
    "Il vaut sur l'ordinateur — et sur le Deluge si vous y reportez le "
    "mixage en écrivant le morceau":
        "The track's level in the mix, in decibels: drag the fader (Shift "
        "for fine steps), or use the wheel; a double-click resets it to 0 "
        "dB. It applies on the computer — and on the Deluge if you carry the "
        "mix over when writing the song",
    "Muette : fait taire la piste à l'écoute de l'ordinateur ; un second "
    "clic la rend. Le morceau écrit garde toutes ses pistes":
        "Mute: silences the track in the computer's playback; a second click "
        "brings it back. The written song keeps all its tracks",
    "Seule : n'écoute que cette piste ; un second clic rend les autres. Pour "
    "l'oreille seulement":
        "Solo: plays this track only; a second click brings the others back. "
        "For the ear only",
    "un clic montre les réglages de ce retour":
        "a click shows this return's settings",
    "Le niveau de ce qui revient dans le mélange, en décibels ; un "
    "double-clic le remet à 0 dB":
        "The level of what comes back into the mix, in decibels; a "
        "double-click resets it to 0 dB",
    "Master": "Master",
    "la sortie du mélange : sa marge, son niveau":
        "the mix output: its headroom, its level",
    "La marge : baisse ou monte tout le mélange avant la sortie. Un morceau "
    "composé ici part avec douze décibels de marge ; un double-clic la remet "
    "à 0 dB":
        "Headroom: lowers or raises the whole mix before the output. A song "
        "composed here starts with twelve decibels of headroom; a "
        "double-click resets it to 0 dB",
    "%s LUFS": "%s LUFS",
    "limiteur -%s dB": "limiter -%s dB",
    "Le spectre vient avec la première mesure du mélange":
        "The spectrum comes with the first measurement of the mix",
    "Ce que chaque piste occupe, du grave à l'aigu, à sa couleur. En ambre : "
    "la bande où deux pistes se recouvrent":
        "What each track takes up, from lows to highs, in its colour. In "
        "amber: the band where two tracks overlap",
    "%d–%d Hz": "%d–%d Hz",
    "à mesurer": "to be measured",
    "cible %s LUFS": "target %s LUFS",
    "sans cible": "no target",
    "crête vraie %s dB": "true peak %s dB",
    "plage %s LU": "range %s LU",
    "à remesurer": "measure again",
    # Le volet Tranche
    "1/16": "1/16",
    "1/8 triolet": "1/8 triplet",
    "1/8": "1/8",
    "1/8 pointé": "1/8 dotted",
    "1/4": "1/4",
    "Place": "Pan",
    "Passe-haut": "High-pass",
    "Retire le grave sous cette fréquence, pour laisser la place à la basse "
    "et à la grosse caisse ; tout en bas, il est éteint":
        "Removes the lows below this frequency, to leave room for the bass "
        "and the kick; all the way down, it is off",
    "Grave": "Low",
    "Le grave de la piste, autour de 100 Hz : plus de corps, ou moins":
        "The track's lows, around 100 Hz: more body, or less",
    "Médium": "Mid",
    "Le médium de la piste : sa présence, ou un creux qui laisse passer une "
    "autre piste":
        "The track's mids: its presence, or a dip that lets another track "
        "through",
    "Fréq. méd.": "Mid freq.",
    "La fréquence où agit le bouton Médium, de 200 Hz à 6 kHz":
        "The frequency the Mid knob works at, from 200 Hz to 6 kHz",
    "Aigu": "High",
    "L'aigu de la piste, au-dessus de 8 kHz : plus d'air, ou moins":
        "The track's highs, above 8 kHz: more air, or less",
    "Resserre les écarts de niveau de la piste : ses notes fortes sont "
    "retenues, et l'ensemble remonté":
        "Narrows the track's level swings: its loud notes are held back, and "
        "the whole is brought up",
    "Pompe": "Pump",
    "Baisse la piste à chaque coup grave de la batterie, jusqu'à 12 dB : la "
    "grosse caisse passe, et le reste respire avec elle":
        "Lowers the track on every low drum hit, by up to 12 dB: the kick "
        "comes through, and the rest breathes with it",
    "Réverb.": "Reverb",
    "Écho": "Echo",
    "Ce que la piste envoie à l'écho ; un double-clic l'éteint":
        "What the track sends to the echo; a double-click turns it off",
    "Taille": "Size",
    "La durée de la résonance, de 0,3 à 6 secondes":
        "How long the reverb rings, from 0.3 to 6 seconds",
    "Couleur": "Colour",
    "La couleur de la réverbération, de sombre à claire":
        "The colour of the reverb, from dark to bright",
    "Temps": "Time",
    "Le temps entre deux répétitions, calé sur le tempo du morceau":
        "The time between two repeats, locked to the song's tempo",
    "Répétition": "Feedback",
    "Ce que chaque répétition garde de la précédente : plus il y en a, plus "
    "l'écho dure":
        "What each repeat keeps of the one before: the more of it, the "
        "longer the echo lasts",
    "G %d %%": "L %d%%",
    "D %d %%": "R %d%%",
    "%d Hz": "%d Hz",
    "%s s": "%s s",
    "Compress.": "Compress.",
    # Le volet de la sortie
    "Ton": "Tone",
    "Le ton d'ensemble du morceau : plus sombre ou plus brillant, de trois "
    "décibels au plus":
        "The song's overall tone: darker or brighter, by three decibels at "
        "most",
    "Colle": "Glue",
    "Une compression douce de tout le mélange, qui soude les pistes entre "
    "elles":
        "A gentle compression of the whole mix, which binds the tracks "
        "together",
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
    "neutre": "neutral",
    "sombre %d %%": "dark %d%%",
    "brillant %d %%": "bright %d%%",
    "mono": "mono",
    "tel quel": "as is",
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
    # Le niveau du morceau, limiteur compris
    "Le niveau du morceau entier (LUFS intégré) contre la cible de sa "
    "destination, sa crête vraie, sa plage, et ce que le limiteur retient en "
    "moyenne quand il travaille. Le trait clair suit le niveau de ce qui joue":
        "The level of the whole song (integrated LUFS) against the target of "
        "its destination, its true peak, its range, and what the limiter "
        "holds back on average when it works. The light line follows the "
        "level of what is playing",
}
