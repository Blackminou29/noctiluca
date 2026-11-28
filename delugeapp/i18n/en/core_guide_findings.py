# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/core/guide/findings.py`` : ce que le guide du
studio relève, et ses preuves."""

TEXTS = {
    # De combien, et où
    "d'un demi-ton": "by a semitone",
    "d'un ton": "by a whole tone",
    "d'une octave": "by an octave",
    "de %d demi-tons": "by %d semitones",
    "un demi-ton": "a semitone",
    "un ton": "a whole tone",
    "une octave": "an octave",
    "%d demi-tons": "%d semitones",
    "haut": "higher",
    "bas": "lower",
    "après": "after",
    "avant": "before",
    "mesure %d, temps %s": "bar %d, beat %s",
    # La gamme
    "aucune ne sort de %s": "none falls outside %s",
    "%d seulement sortent de %s": "only %d fall outside %s",
    "%s est la gamme d'usine : elle n'a sans doute jamais été réglée":
        "%s is the factory scale: it has probably never been set",
    "La gamme réglée n'est pas celle du morceau":
        "The scale that is set is not the song's",
    "Le Deluge est réglé sur %s ; le morceau, lui, est en %s. Rien n'est "
    "faux dans la musique : c'est un réglage à faire, pour que la machine "
    "propose les bonnes notes.":
        "The Deluge is set to %s; the song itself is in %s. Nothing is wrong "
        "in the music: it is a setting to make, so that the machine offers "
        "the right notes.",
    # Les procédés
    "note de passage": "passing note",
    "%s relie %s à %s, entre deux temps : une note de passage":
        "%s links %s to %s, between two beats: a passing note",
    "broderie": "neighbour note",
    "%s quitte %s et y revient aussitôt : une broderie":
        "%s leaves %s and comes straight back: a neighbour note",
    "note d'approche": "approach note",
    "%s mène %s à %s, sur le temps qui suit : une note d'approche, comme en "
    "joue une basse qui marche":
        "%s leads %s to %s, on the beat that follows: an approach note, as "
        "a walking bass plays them",
    "figure transposée %s": "figure transposed %s",
    "ce sont les notes d'une figure rejouée %s plus %s":
        "they are the notes of a figure replayed %s %s",
    "note répétée": "repeated note",
    "%s : %s": "%s: %s",
    # Une note hors du ton
    "elle est seule : rien d'autre dans le clip ne la répète":
        "it stands alone: nothing else in the clip repeats it",
    "elle ne revient que deux fois": "it only comes back twice",
    "%s ne revient nulle part ailleurs dans le morceau":
        "%s comes back nowhere else in the song",
    "elle est tenue : on l'entend": "it is held: one hears it",
    "elle tombe sur un temps": "it falls on a beat",
    "elle revient %d fois dans un motif : une seule décision, répétée":
        "it comes back %d times in a pattern: a single decision, repeated",
    "%s la joue aussi": "%s plays it too",
    "l'accord qu'elle forme se retrouve ailleurs dans le clip, %s plus %s":
        "the chord it forms is found elsewhere in the clip, %s %s",
    "elle sonne en même temps que %s (%s), à un demi-ton : les deux "
    "frottent":
        "it sounds at the same time as %s (%s), a semitone away: the two "
        "rub",
    "de chaque côté, une seule décision : rien d'autre dans le morceau ne "
    "confirme l'une ou l'autre":
        "on each side, a single decision: nothing else in the song confirms "
        "either one",
    "%s contre %s": "%s against %s",
    "%s hors du ton": "%s out of key",
    "%s joue %s pendant que %s joue %s : deux versions de la même note, à "
    "un demi-ton l'une de l'autre.":
        "%s plays %s while %s plays %s: two versions of the same note, a "
        "semitone apart.",
    "%s, %s : %s n'est pas dans %s.": "%s, %s: %s is not in %s.",
    # Les notes trop brèves, les doubles déclenchements
    "elle ne dure que %d ms, bien moins que les autres notes du clip":
        "it lasts only %d ms, far less than the other notes of the clip",
    "elle est collée à %s, la note d'à côté":
        "it is stuck to %s, the note next to it",
    "elle tombe dans une figure rythmique que d'autres notes jouent":
        "it falls within a rhythmic figure that other notes play",
    "Une note effleurée ?": "A brushed note?",
    "%s, %s : %s ne dure que %d ms.": "%s, %s: %s lasts only %d ms.",
    "les deux attaques sont à %d ms l'une de l'autre":
        "the two attacks are %d ms apart",
    "le clip en compte %d : un effet de roulement":
        "the clip has %d of them: a roll effect",
    "cela arrive deux fois dans le clip : peut-être un effet":
        "it happens twice in the clip: perhaps an effect",
    "cela n'arrive qu'ici dans le clip": "it only happens here in the clip",
    "Un double déclenchement ?": "A double trigger?",
    "%s, %s : %s est joué deux fois à %d ms d'écart.":
        "%s, %s: %s is played twice, %d ms apart.",
    # La grille
    "%s : joué à la main": "%s: played by hand",
    "%s : %d %% des notes tombent entre les pas. C'est ce qui le fait "
    "vivre : je ne propose pas de le caler.":
        "%s: %d %% of the notes fall between the steps. That is what makes "
        "it live: I do not offer to quantize it.",
    "le clip entier est joué, pas une note isolée":
        "the whole clip is played, not a single note",
    "rythme joué à la main": "rhythm played by hand",
    "le reste du clip est calé sur la grille":
        "the rest of the clip sits on the grid",
    "c'est la seule note du clip dans ce cas":
        "it is the only note of the clip in this case",
    "Une note a glissé hors de la grille": "A note has slipped off the grid",
    "%s, %s : %s tombe %s de pas %s la grille.":
        "%s, %s: %s falls %s of a step %s the grid.",
    # La boucle, la basse, le registre, la structure
    "%s pas ne font pas une mesure entière (16)":
        "%s steps do not make a whole bar (16)",
    "Une boucle de %s pas": "A loop of %s steps",
    "%s : la boucle dure %s pas. Contre les autres pistes, elle se décale à "
    "chaque tour — un effet (une polymétrie), ou un clip trop court ?":
        "%s: the loop lasts %s steps. Against the other tracks, it shifts on "
        "every turn — an effect (a polymetre), or a clip that is too short?",
    "l'accord est net : %s": "the chord is clear: %s",
    "%s est à un demi-ton de %s, que tient l'accord":
        "%s is a semitone away from %s, which the chord holds",
    "La basse sort de l'accord": "The bass leaves the chord",
    "%s, %s : l'accord est %s, et la basse attaque sur %s, qui n'en fait "
    "pas partie.":
        "%s, %s: the chord is %s, and the bass comes in on %s, which is not "
        "part of it.",
    "ses notes tournent autour de %s": "its notes sit around %s",
    "La basse joue haut": "The bass plays high",
    "%s : une basse porte le morceau une ou deux octaves plus bas. Ici, "
    "elle se mêle aux autres pistes.":
        "%s: a bass carries the song an octave or two lower. Here, it gets "
        "mixed up with the other tracks.",
    "%d n'est ni 4, ni 8, ni 16": "%d is neither 4, nor 8, nor 16",
    "Une section de %d mesures": "A section of %d bars",
    "« %s » dure %d mesures. La plupart des morceaux avancent par 4, 8 ou "
    "16 : une mesure de plus ou de moins se remarque — si c'est voulu, "
    "c'est un effet.":
        "\"%s\" lasts %d bars. Most songs move by 4, 8 or 16: one bar more "
        "or less gets noticed — if it is meant, it is an effect.",
    # Ce que le guide a lu, en quelques mots.
    "ton %s": "key of %s",
    "%d BPM": "%d BPM",
    "joué à la main": "played by hand",
    "jeu calé": "quantised",
    "%d piste": "%d track",
    "%d pistes": "%d tracks",
    # Réglé sur de la musique publiée : un langage, une couleur, des ornements.
    "%s : des notes d'ornement": "%s: grace notes",
    "%s : %d notes très brèves dans le clip. À ce nombre, c'est une manière "
    "de jouer, pas des pads effleurés : je ne corrige rien.":
        "%s: %d very short notes in the clip. That many is a way of playing, "
        "not brushed pads: I correct nothing.",
    "le clip en compte %d : une seule décision, répétée":
        "the clip has %d of them: a single decision, repeated",
    "notes d'ornement": "grace notes",
    "le morceau sort du ton à %d endroits, de %d hauteurs : c'est peut-être "
    "son langage":
        "the song leaves the key in %d places, on %d pitches: it may be its "
        "language",
    "%s revient à %d endroits du morceau : une couleur, plus qu'une fausse "
    "note isolée":
        "%s comes back in %d places of the song: a colour, rather than a "
        "lone wrong note",
    # Les phrases qui comptent s'accordent
    "%d note sort de %s ; %s": "%d note falls outside %s; %s",
    "%d notes sortent de %s ; %s": "%d notes fall outside %s; %s",
    "%s : %d note sort de %s, mais %s. C'est un procédé, pas une faute : je "
    "ne corrige rien.":
        "%s: %d note falls outside %s, but %s. It is a device, not a "
        "mistake: I correct nothing.",
    "%s : %d notes sortent de %s, mais %s. C'est un procédé, pas une faute : "
    "je ne corrige rien.":
        "%s: %d notes fall outside %s, but %s. It is a device, not a "
        "mistake: I correct nothing.",
    # Les messages comptés : le singulier et le pluriel.
    "%d seulement sort de %s": "only %d falls outside %s",
}
