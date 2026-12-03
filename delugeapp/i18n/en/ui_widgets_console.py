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
    "Place": "Pan",
    "Passe-haut": "High-pass",
    "Grave": "Low",
    "Aigu": "High",
    "Pompe": "Pump",
    "Réverb.": "Reverb",
    "Écho": "Echo",
    "Taille": "Size",
    "Temps": "Time",
    "G %d %%": "L %d%%",
    "D %d %%": "R %d%%",
    "Compress.": "Compress.",
    # Le volet de la sortie
    "Colle": "Glue",
    "Largeur": "Width",
    # Le niveau du morceau, limiteur compris
    "Le niveau du morceau entier (LUFS intégré) contre la cible de sa "
    "destination, sa crête vraie, sa plage, et ce que le limiteur retient en "
    "moyenne quand il travaille. Le trait clair suit le niveau de ce qui joue":
        "The level of the whole song (integrated LUFS) against the target of "
        "its destination, its true peak, its range, and what the limiter "
        "holds back on average when it works. The light line follows the "
        "level of what is playing",
    # Chantier 4 : la console règle la machine
    "Ce que le son envoie à la réverbération du morceau, au cran du Deluge ; "
    "un double-clic rend ce que le son porte":
        "What the sound sends to the song's reverb, at the Deluge's step; a "
        "double-click gives back what the sound carries",
    "Sur l'ordinateur seulement : cette piste ne sonne pas sur le Deluge":
        "On the computer only: this track does not play on the Deluge",
    "Le passe-haut du son sur le Deluge, au cran de la machine : il retire "
    "le grave sous sa coupure, pour laisser la place à la basse et à la "
    "grosse caisse ; 0 l'éteint":
        "The sound's high-pass on the Deluge, at the machine's step: it "
        "removes the lows under its cutoff, to make room for the bass and "
        "the kick; 0 turns it off",
    "Le grave de l'égaliseur du son sur le Deluge, de −25 à +25 : plus de "
    "corps, ou moins ; 0 n'y touche pas":
        "The bass of the sound's EQ on the Deluge, from −25 to +25: more "
        "body, or less; 0 leaves it alone",
    "L'aigu de l'égaliseur du son sur le Deluge, de −25 à +25 : plus d'air, "
    "ou moins ; 0 n'y touche pas":
        "The treble of the sound's EQ on the Deluge, from −25 to +25: more "
        "air, or less; 0 leaves it alone",
    "Le seuil du compresseur du son sur le Deluge : 0 l'éteint ; plus haut, "
    "il retient davantage ses notes fortes":
        "The threshold of the sound's compressor on the Deluge: 0 turns it "
        "off; higher, it holds back its loud notes more",
    "La pompe du sidechain sur le Deluge : la piste baisse à chaque coup de "
    "la grosse caisse, et remonte entre deux ; 0 l'éteint":
        "The sidechain pump on the Deluge: the track dips on every kick hit, "
        "and comes back in between; 0 turns it off",
    "Ce que le son envoie à la réverbération du morceau, sur le Deluge comme "
    "à l'écoute ; 0 l'éteint":
        "What the sound sends to the song's reverb, on the Deluge as in "
        "listening; 0 turns it off",
    "La quantité d'écho du son sur le Deluge — ce que chaque répétition "
    "garde de la précédente ; 0 l'éteint":
        "The amount of the sound's echo on the Deluge — what each repeat "
        "keeps of the one before; 0 turns it off",
    "Fréq. grave": "Bass freq.",
    "Où agit le bouton Grave : plus bas ou plus haut que ses 200 Hz":
        "Where the Bass knob acts: lower or higher than its 200 Hz",
    "Fréq. aigu": "Treble freq.",
    "Où agit le bouton Aigu : plus bas ou plus haut que ses 2,8 kHz":
        "Where the Treble knob acts: lower or higher than its 2.8 kHz",
    "Taux": "Ratio",
    "De combien le compresseur du son retient ce qui passe son seuil":
        "How much the sound's compressor holds back what goes over its "
        "threshold",
    "Attaque": "Attack",
    "Le temps que met le compresseur du son à retenir":
        "How long the sound's compressor takes to hold back",
    "Relâche": "Release",
    "Le temps que met le compresseur du son à rendre":
        "How long the sound's compressor takes to let go",
    "Le temps entre deux répétitions de l'écho, calé sur le tempo":
        "The time between two echo repeats, locked to the tempo",
    "La piste se recalcule : le réglage s'entend dans un instant.":
        "The track is being recomputed: the setting will be heard in a "
        "moment.",
    "Le seuil du compresseur maître du Deluge, qui tient le morceau entier : "
    "plus haut, il resserre davantage ; il s'écrit dans le morceau":
        "The threshold of the Deluge's master compressor, which holds the "
        "whole song: higher, it tightens more; it is written into the song",
    "La taille de la réverbération du morceau sur le Deluge — celle où "
    "chaque piste envoie son bouton Réverb. ; elle s'écrit dans le morceau":
        "The size of the song's reverb on the Deluge — the one every track "
        "sends its Reverb knob to; it is written into the song",
    "De combien le compresseur maître retient ce qui passe son seuil":
        "How much the master compressor holds back what goes over its "
        "threshold",
    "Le temps que met le compresseur maître à retenir":
        "How long the master compressor takes to hold back",
    "Le temps que met le compresseur maître à rendre":
        "How long the master compressor takes to let go",
    "Filtre dét.": "Detect. filter",
    "Le passe-haut de la détection du compresseur maître : le grave le fait "
    "moins réagir":
        "The high-pass of the master compressor's detection: the lows make "
        "it react less",
    "Dosage": "Blend",
    "La part compressée du son ; le reste passe tel quel":
        "The compressed share of the sound; the rest goes through as is",
    "Amorti": "Damping",
    "L'amortissement de la réverbération : plus haut, sa queue est plus "
    "sombre":
        "The reverb's damping: higher, its tail is darker",
    "La largeur de la réverbération — sa diffusion, dans le modèle d'un "
    "morceau neuf":
        "The reverb's width — its diffusion, in a new song's model",
    "Diffusion": "Diffusion",
    # Chantier 4, partie D : avant le master du fichier
    "avant %s LUFS, crête %s dB": "before %s LUFS, peak %s dB",
}
