# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/core/guide/mixing.py`` : les cinq points du
mixage et les trois du mastering — ce que le guide mesure, et ce qu'il
propose."""

TEXTS = {
    "Les niveaux": "Levels",
    "La place": "Placement",
    "Le grave": "Low end",
    "L'espace": "Space",
    "La marge": "Headroom",
    "La couleur": "Colour",
    "Le niveau": "Loudness",
    "Les crêtes": "Peaks",
    "Équilibré": "Balanced",
    "Batterie en avant": "Drums forward",
    "Mélodie en avant": "Melody forward",
    "Une répartition légère": "A gentle spread",
    "Une répartition large": "A wide spread",
    "%s dB au-dessus de la batterie": "%s dB above the drums",
    "%s dB sous la batterie": "%s dB below the drums",
    "%s dB au-dessus de sa place parmi les autres pistes":
        "%s dB above its place among the other tracks",
    "%s dB sous sa place parmi les autres pistes":
        "%s dB below its place among the other tracks",
    "entre %d et %d dB dessous": "%d to %d dB below them",
    "%s : %s ; ce rôle se place d'habitude %s":
        "%s: %s; this role usually sits %s",
    "%s : %s": "%s: %s",
    "ce sont des repères, pas des règles : un genre ou une intention peuvent "
    "demander autre chose":
        "these are landmarks, not rules: a genre or an intention may call "
        "for something else",
    "%s joue %s ; ce rôle se place d'habitude %s.":
        "%s plays %s; this role usually sits %s.",
    "%s joue %s.": "%s plays %s.",
    "%d autre piste est aussi loin de sa place.":
        "%d other track is also far from its place.",
    "%d autres pistes sont aussi loin de leur place.":
        "%d other tracks are also far from their place.",
    "L'équilibre des pistes est à revoir":
        "The balance between tracks needs another look",
    "%s passe au-dessus du reste": "%s rides above the rest",
    "%s se perd dans le mélange": "%s gets lost in the mix",
    "chaque piste revient à la place habituelle de son rôle ; c'est un point "
    "de départ, que votre oreille ajuste ensuite":
        "each track returns to its role's usual place; it is a starting "
        "point, for your ear to adjust afterwards",
    "additionnées, ses deux voies s'annulent : leur rapport de phase est de "
    "%s":
        "summed, its two channels cancel out: their phase correlation is %s",
    "un effet stéréo très large peut le vouloir — pas sur une enceinte seule":
        "a very wide stereo effect may want this — not on a single speaker",
    "%s disparaît en mono": "%s disappears in mono",
    "Les deux voies de %s sont presque l'inverse l'une de l'autre : sur une "
    "enceinte seule — un téléphone, la sono d'un club — la piste s'efface. "
    "La console n'y peut rien ; c'est dans le son que cela se règle : un "
    "effet stéréo moins large, ou un autre son.":
        "The two channels of %s are almost the inverse of each other: on a "
        "single speaker — a phone, a club PA — the track fades away. The "
        "console cannot help; it is fixed in the sound itself: a narrower "
        "stereo effect, or another sound.",
    "les %d pistes sont toutes à moins de 5 %% du centre":
        "all %d tracks are within 5%% of the centre",
    "un mélange tout au centre garde toute sa force sur une enceinte seule":
        "a mix that is all in the centre keeps its full strength on a single "
        "speaker",
    "%d piste est déjà large d'elle-même":
        "%d track is already wide by itself",
    "%d pistes sont déjà larges d'elles-mêmes":
        "%d tracks are already wide by themselves",
    "Tout est au centre": "Everything is in the centre",
    "Les %d pistes jouent toutes au milieu : elles se masquent les unes les "
    "autres. Écarter celles qui ne portent ni le grave ni le chant ouvre le "
    "mélange.":
        "All %d tracks play in the middle: they mask one another. Moving "
        "aside those that carry neither the low end nor the tune opens up "
        "the mix.",
    "la batterie et la basse restent au centre, la mélodie aussi ; le reste "
    "s'écarte, à part égale des deux côtés":
        "the drums and the bass stay in the centre, and so does the melody; "
        "the rest moves aside, evenly on both sides",
    "une grosse caisse et une basse qui frappent ensemble, c'est aussi le "
    "son de bien des morceaux":
        "a kick and a bass hitting together is also the sound of many a song",
    "%s n'a pas besoin de ce grave : le lui retirer laisse la place à %s":
        "%s does not need these lows: taking them away leaves room for %s",
    "à chaque coup de grosse caisse, %s s'efface un instant : les deux ne "
    "jouent plus fort ensemble":
        "on every kick, %s steps back for an instant: the two no longer play "
        "loud together",
    "%s et %s se disputent le grave": "%s and %s fight over the low end",
    "Entre %d et %d Hz, %s et %s jouent fort en même temps, à %s dB d'écart "
    ": le grave se brouille, et la sortie sature plus tôt.":
        "Between %d and %d Hz, %s and %s play loud at the same time, %s dB "
        "apart: the low end blurs, and the output saturates sooner.",
    "%d %% de son énergie est sous 120 Hz, là où jouent la basse et la "
    "grosse caisse":
        "%d%% of its energy is below 120 Hz, where the bass and the kick play",
    "un son peut vouloir ce poids : écoutez ce qu'il y perd":
        "a sound may want this weight: listen to what it loses",
    "%d %% de l'énergie de %s reste sous 120 Hz malgré son passe-haut : la "
    "piste joue dans le registre de la basse. La console n'y peut plus rien "
    "— c'est à l'étape Développer que cela se règle, une octave plus haut.":
        "%d%% of the energy of %s stays below 120 Hz despite its high-pass: "
        "the track plays in the bass register. The console can do no more — "
        "this is fixed at the Develop stage, one octave higher.",
    "%d %% de l'énergie de %s est sous 120 Hz, là où jouent la basse et la "
    "grosse caisse : ce grave s'entend peu et encombre. Un passe-haut "
    "l'allège — écoutez si la piste y perd.":
        "%d%% of the energy of %s is below 120 Hz, where the bass and the "
        "kick play: these lows are barely heard and get in the way. A "
        "high-pass lightens them — listen whether the track loses by it.",
    "sous cette fréquence, %s laisse le grave à la basse et à la grosse "
    "caisse":
        "below this frequency, %s leaves the low end to the bass and the kick",
    "%s porte beaucoup de grave": "%s carries a lot of low end",
    "aucune piste n'envoie rien à la réverbération ni à l'écho, et les sons "
    "n'en portent presque pas":
        "no track sends anything to the reverb or the echo, and the sounds "
        "carry almost none",
    "un morceau sec frappe plus près : c'est aussi un choix":
        "a dry song hits closer: that is a choice too",
    "Tout est sec": "Everything is dry",
    "Rien ne résonne : chaque piste sonne seule, comme dans une pièce sans "
    "murs. Un peu du même espace sur les pistes qui chantent les lie entre "
    "elles.":
        "Nothing resonates: each track sounds alone, as in a room without "
        "walls. A little of the same space on the tracks that sing ties them "
        "together.",
    "Une même pièce": "One shared room",
    "la même réverbération, légère, sur tout ce qui n'est ni la batterie ni "
    "la basse : elles gardent le grave net, le reste partage une pièce":
        "the same light reverb on everything that is neither the drums nor "
        "the bass: they keep the low end clean, the rest shares a room",
    "Un écho sur %s": "An echo on %s",
    "La pièce et l'écho": "The room and the echo",
    "une nappe, une ambiance peuvent vouloir se noyer":
        "a pad, an ambience may want to drown",
    "Tout baigne dans la réverbération": "Everything is soaked in reverb",
    "%d pistes envoient beaucoup à la réverbération : les attaques se "
    "noient, et le mélange recule.":
        "%d tracks send a lot to the reverb: the attacks drown, and the mix "
        "steps back.",
    "Moitié moins de réverbération": "Half as much reverb",
    "la pièce reste la même ; les attaques reviennent":
        "the room stays the same; the attacks come back",
    "la crête du mélange est à %s dBFS, et encore à %s après la sortie du "
    "Deluge : elle a écrêté":
        "the mix peaks at %s dBFS, and still at %s after the Deluge's "
        "output: it has clipped",
    "Le mélange sature la sortie du Deluge":
        "The mix saturates the Deluge's output",
    "Sa crête passe la pleine échelle de %s dB : la sortie du Deluge écrête, "
    "et tout le morceau se salit.":
        "Its peak exceeds full scale by %s dB: the Deluge's output clips, "
        "and the whole song gets dirty.",
    "la crête du mélange est à %s dBFS": "the mix peaks at %s dBFS",
    "Le mélange n'a plus de marge": "The mix has no headroom left",
    "Sa crête atteint %s dBFS, au-dessus de la pleine échelle : le limiteur "
    "de la sortie travaille sans cesse, et le morceau perd ses attaques.":
        "Its peak reaches %s dBFS, above full scale: the output limiter "
        "works all the time, and the song loses its attacks.",
    "le niveau du morceau se règle à l'étape Masteriser, pas ici":
        "the song's loudness is set at the Master stage, not here",
    "Baisser l'ensemble de %s dB": "Lower the whole mix by %s dB",
    "trois décibels de marge suffisent pour que rien n'écrête ; le niveau "
    "final se règle à l'étape Masteriser":
        "three decibels of headroom are enough for nothing to clip; the "
        "final loudness is set at the Master stage",
    "un mélange bas ne perd rien : il demande seulement plus de niveau "
    "ensuite":
        "a quiet mix loses nothing: it only asks for more level afterwards",
    "Monter l'ensemble de %s dB": "Raise the whole mix by %s dB",
    "six décibels sous la pleine échelle : assez haut pour bien régler la "
    "suite, assez bas pour que rien n'écrête":
        "six decibels below full scale: high enough to set what follows "
        "well, low enough for nothing to clip",
    "Le mélange est très bas": "The mix is very quiet",
    "Sa crête n'atteint que %s dBFS : il faudrait le pousser de beaucoup à "
    "l'étape Masteriser, où le moindre réglage pèserait lourd.":
        "Its peak only reaches %s dBFS: it would have to be pushed a great "
        "deal at the Master stage, where the slightest setting would weigh "
        "heavily.",
    "descend de %s dB": "falls by %s dB",
    "monte de %s dB": "rises by %s dB",
    "un genre a sa couleur : le lo-fi est sourd, la trance brillante":
        "a genre has its colour: lo-fi is dull, trance is bright",
    "Le morceau sonne sourd": "The song sounds dull",
    "À côté de votre référence, l'aigu manque : d'une fréquence à dix fois "
    "plus haut, son spectre %s — celui de la référence %s.":
        "Next to your reference, the highs are lacking: from one frequency "
        "to ten times higher, its spectrum %s — that of the reference %s.",
    "L'aigu manque : d'une fréquence à dix fois plus haut, son spectre %s — "
    "celui d'un morceau équilibré %s.":
        "The highs are lacking: from one frequency to ten times higher, its "
        "spectrum %s — that of a balanced song %s.",
    "Le morceau sonne brillant": "The song sounds bright",
    "À côté de votre référence, l'aigu domine : d'une fréquence à dix fois "
    "plus haut, son spectre %s — celui de la référence %s.":
        "Next to your reference, the highs dominate: from one frequency to "
        "ten times higher, its spectrum %s — that of the reference %s.",
    "L'aigu domine : d'une fréquence à dix fois plus haut, son spectre %s — "
    "celui d'un morceau équilibré %s.":
        "The highs dominate: from one frequency to ten times higher, its "
        "spectrum %s — that of a balanced song %s.",
    "Un ton plus brillant": "A brighter tone",
    "Un ton plus sombre": "A darker tone",
    "le morceau entier mesure %s LUFS ; sa destination en vise %s":
        "the whole song measures %s LUFS; its destination aims for %s",
    "la cible est celle de la destination choisie : une autre destination, "
    "un autre niveau":
        "the target is that of the chosen destination: another destination, "
        "another loudness",
    "Atteindre %s LUFS": "Reach %s LUFS",
    "le niveau se pousse dans le limiteur de la sortie : c'est lui qui tient "
    "les crêtes sous le plafond":
        "loudness is pushed into the output limiter: it is the limiter that "
        "keeps the peaks under the ceiling",
    "le niveau poussé est déjà en butée":
        "the level pushed is already at its limit",
    "Le morceau est sous son niveau": "The song is below its loudness",
    "Le morceau dépasse son niveau": "The song is above its loudness",
    "Il mesure %s LUFS ; sa destination en vise %s. Plus bas que les autres "
    "morceaux, il paraîtra faible à côté d'eux.":
        "It measures %s LUFS; its destination aims for %s. Quieter than "
        "other songs, it will seem weak next to them.",
    "Il mesure %s LUFS ; sa destination en vise %s. Plus fort, il y serait "
    "baissé d'office : autant garder ses crêtes.":
        "It measures %s LUFS; its destination aims for %s. Louder, it would "
        "be turned down there anyway: better to keep its peaks.",
    "le limiteur retient %s dB en moyenne ; au-delà de %d, les attaques "
    "s'aplatissent":
        "the limiter holds back %s dB on average; beyond %d, the attacks "
        "flatten",
    "le niveau ne respire presque plus : %s LU de plage":
        "the level hardly breathes any more: %s LU of range",
    "un morceau de club se veut dense : c'est le prix de son niveau":
        "a club song wants to be dense: that is the price of its loudness",
    "Pousser %s dB de moins": "Push %s dB less",
    "le limiteur ne retient plus alors que deux ou trois décibels : il tient "
    "les crêtes sans aplatir le morceau":
        "the limiter then holds back only two or three decibels: it keeps "
        "the peaks without flattening the song",
    "Viser %s LUFS": "Aim for %s LUFS",
    "Le limiteur écrase le morceau": "The limiter squashes the song",
    "Il retient %s dB en moyenne : à ce point les attaques s'aplatissent, et "
    "le morceau fatigue. Le pousser moins, ou viser une destination moins "
    "forte, lui rend son relief.":
        "It holds back %s dB on average: at this point the attacks flatten, "
        "and the song becomes tiring. Pushing it less, or aiming for a "
        "quieter destination, gives it back its relief.",
    "aux mêmes instants, chacune est près de son plus fort, à moins de 6 dB "
    "de l'autre":
        "at the same instants, each is near its loudest, within 6 dB of the "
        "other",
    "Le niveau poussé est déjà en butée : c'est le mélange qui est bas — sa "
    "marge se remonte à l'étape Mixer.":
        "The level pushed is already at its limit: it is the mix that is "
        "quiet — its headroom is raised at the Mix stage.",
    "Le niveau poussé est déjà en butée : c'est le mélange qui est fort — sa "
    "marge se baisse à l'étape Mixer.":
        "The level pushed is already at its limit: it is the mix that is "
        "loud — its headroom is lowered at the Mix stage.",
    # Chantier 4 : le guide parle la machine
    "Passe-haut à %d sur %s": "High-pass at %d on %s",
    "≈ %d Hz : %s": "≈ %d Hz: %s",
    "La pompe à %d sur %s": "Pump at %d on %s",
    "%d pistes envoient plus de %d à la réverbération du Deluge : son retour "
    "couvre le son direct":
        "%d tracks send more than %d to the Deluge's reverb: its return "
        "covers the direct sound",
    # Chantier 4 : le guide parle la machine
    # Chantier 4, partie D : la sortie du Deluge, six points du fichier
    "La sortie": "Output",
    "La dynamique": "Dynamics",
    "La largeur": "Width",
    "sur le morceau entier, la crête de la sortie du Deluge est à %s dBFS : "
    "au-dessus de la pleine échelle, la machine écrête":
        "over the whole song, the Deluge's output peaks at %s dBFS: above "
        "full scale, the machine clips",
    "le niveau du fichier se règle dans son master, pas ici":
        "the file's loudness is set in its master, not here",
    "la marge part avec le morceau : trois décibels sous la pleine échelle, "
    "la machine n'écrête plus":
        "the headroom goes with the song: three decibels below full scale, "
        "the machine no longer clips",
    "La sortie du Deluge sature": "The Deluge's output clips",
    "Sur le morceau entier, sa crête monte à %s dBFS : la machine écrête, et "
    "le morceau écrit sur la carte se salit.":
        "Over the whole song, its peak reaches %s dBFS: the machine clips, "
        "and the song written to the card gets dirty.",
    "sur le morceau entier, la crête de la sortie du Deluge est à %s dBFS":
        "over the whole song, the Deluge's output peaks at %s dBFS",
    "un morceau bas sur la machine ne perd rien : il y sonne seulement moins "
    "fort":
        "a quiet song on the machine loses nothing: it only sounds softer "
        "there",
    "six décibels sous la pleine échelle : assez haut pour la machine, assez "
    "bas pour que rien n'écrête":
        "six decibels below full scale: high enough for the machine, low "
        "enough for nothing to clip",
    "La sortie du Deluge est très basse": "The Deluge's output is very quiet",
    "Sur le morceau entier, sa crête n'atteint que %s dBFS : sur la machine, "
    "il sonnera bien plus bas que les autres morceaux.":
        "Over the whole song, its peak only reaches %s dBFS: on the machine, "
        "it will sound much quieter than other songs.",
    "Le grave est à nettoyer": "The low end needs cleaning",
    "Le morceau porte du continu ou de l'infra-grave":
        "The song carries DC offset or infrasound",
    "Le grave est en stéréo": "The low end is in stereo",
    "Nettoyer le grave": "Clean the low end",
    "le passe-haut et le grave en mono sont dans le master du fichier : le "
    "morceau écrit sur la carte n'en garde rien":
        "the high-pass and the mono low end are in the file's master: the "
        "song written to the card keeps none of it",
    "Le bas-médium s'épaissit": "The low mids thicken",
    "Creuser vers %d Hz": "Cut around %d Hz",
    "la cloche du bas-médium, dans l'égaliseur du fichier, retire la moitié "
    "de la bosse":
        "the low-mid bell, in the file's equalizer, takes out half the bump",
    "Vers %d Hz, le bas-médium s'épaissit aussi : la cloche en retire la "
    "moitié.":
        "Around %d Hz, the low mids thicken too: the bell takes out half.",
    "deux plateaux de l'égaliseur du fichier font pencher tout le morceau, "
    "de quatre décibels au plus : assez pour une couleur, pas pour refaire "
    "un mixage":
        "two shelves of the file's equalizer tilt the whole song, by four "
        "decibels at most: enough for a colour, not to redo a mix",
    "L'égaliseur du fichier est déjà au plus fort que le guide propose : le "
    "reste se règle au mixage, avec l'égaliseur des pistes.":
        "The file's equalizer is already as strong as the guide proposes: "
        "the rest is set in the mix, with the tracks' equalizer.",
    "Une bande varie plus que les autres":
        "One band varies more than the others",
    "Des bandes varient plus que les autres":
        "Some bands vary more than the others",
    "Tenir %s": "Hold %s",
    "Tenir ces bandes": "Hold these bands",
    "le compresseur d'une bande, dans le master du fichier, ne touche qu'elle":
        "a band's compressor, in the file's master, touches only that band",
    "Le morceau est presque mono": "The song is almost mono",
    "La gauche et la droite s'éloignent": "Left and right drift apart",
    "Ouvrir un peu": "Widen a little",
    "Resserrer un peu": "Narrow a little",
    "la largeur du fichier écarte ou rapproche ce qui diffère entre la "
    "gauche et la droite ; le grave reste au centre":
        "the file's width spreads or narrows what differs between left and "
        "right; the low end stays in the centre",
}
