# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/core/atelier.py`` : le projet de l'atelier, ses pistes
et la lecture d'un morceau."""

TEXTS = {
    "Kit": "Kit",
    "Synthé": "Synth",
    "MIDI": "MIDI",
    "CV": "CV",
    "généré": "generated",
    "%s (MIDI %d)": "%s (MIDI %d)",
    "%s (CV %d)": "%s (CV %d)",
    "nature de piste inconnue : %s": "unknown track kind: %s",
    "ATELIER": "STUDIO",
    "piste inconnue": "unknown track",
    "clip inconnu": "unknown clip",
    "clip sans motif": "clip without a pattern",
    "Section": "Section",
    "ajoutez au moins une section": "add at least one section",
    "le Deluge connaît %d sections au plus":
        "the Deluge knows %d sections at most",
    "aucune section ne joue de clip": "no section plays a clip",
    "la batterie n'a pas de kit : branchez la carte, ou choisissez un kit":
        "the drums have no kit: plug in the card, or choose a kit",
    "Style : %s, %s": "Style: %s, %s",
    "morceau illisible": "unreadable song",
    "morceau": "song",
    "Section %d": "Section %d",
    "Rangée %d": "Row %d",
    "ce projet ne part pas d'un morceau de la carte":
        "this project does not start from a song on the card",
    "le morceau n'a plus de section libre (%d au plus)":
        "the song has no free section left (%d at most)",
    "la batterie ajoutée n'a pas de kit": "the added drums have no kit",
    "%s : piste introuvable dans le morceau":
        "%s: track not found in the song",
    "%s, %s : la piste y a déjà son clip ; il reste":
        "%s, %s: the track already has its clip there; it stays",
    "%s, %s : la piste y a déjà un clip ; le nouveau irait dans une section "
    "neuve":
        "%s, %s: the track already has a clip there; the new one would go "
        "into a new section",
    "rien à ajouter : le projet ne contient que ce que le morceau a déjà":
        "nothing to add: the project only holds what the song already has",
    "case hors du clip": "cell outside the clip",
    "brouillon d'une autre version": "draft from another version",
    "vide": "empty",
    "copie": "copy",
    "un clip ne dépasse pas %d mesures": "a clip cannot exceed %d bars",
    "une batterie ne se transpose pas": "drums cannot be transposed",
    "les notes sortiraient de l'étendue du clavier":
        "the notes would leave the range of the keyboard",
    "section inconnue": "unknown section",
    # Un clip depuis un fichier MIDI (13 novembre 2026)
    "Piste %d": "Track %d",
    "piste MIDI inconnue": "unknown MIDI track",
    "aucune note à reprendre dans cette piste":
        "no note to take from this track",
    "MIDI importé": "imported MIDI",
    "aucune note de batterie General MIDI dans cette piste":
        "no General MIDI drum note in this track",
    # Le morceau entier en audio
    "Piste %d sur %d : %s": "Track %d of %d: %s",
    "Écriture de %s": "Writing %s",
    "Piste": "Track",
    # L'automation d'un clip (14 novembre 2026)
    "seul un clip de synthé porte une automation":
        "only a synth clip carries automation",
    "réglage inconnu : %s": "unknown setting: %s",
    "montée": "build-up",
    # Un morceau du Deluge garde ses sons
    " — son du morceau": " — the song's own sound",
    "Kit du morceau": "Song kit",
    # Ce qui a changé depuis l'ouverture, et comment l'écrire
    "le tempo a changé": "the tempo has changed",
    "une piste du morceau a été retirée":
        "a track of the song has been removed",
    "%s : le son a changé": "%s: the sound has changed",
    "%s : le volume a changé": "%s: the volume has changed",
    "%s : un clip du morceau a été retiré":
        "%s: a clip of the song has been removed",
    "%s, clip %s : l'automation a changé":
        "%s, clip %s: the automation has changed",
    "%s : une rangée que le clip n'a pas dans le morceau":
        "%s: a row the clip does not have in the song",
    "les sections du morceau ont été retirées ou déplacées":
        "sections of the song have been removed or moved",
    "une section neuve précède celles du morceau":
        "a new section comes before those of the song",
    "%s : sa durée a changé": "%s: its length has changed",
    "%s : une piste du morceau n'y joue plus son clip":
        "%s: a track of the song no longer plays its clip there",
    "le morceau date du firmware %s : lui ajouter des pistes ou des "
    "sections demande de le récrire":
        "the song dates from firmware %s: adding tracks or sections to it "
        "means rewriting it",
    # Le fichier fini, le mixage reporté (chantier 2, tâche 13)
    "un fichier fini s'écrit en 24 ou en 16 bits":
        "a finished file is written in 24 or 16 bits",
    "pistes séparées inconnues : %r": "unknown separate tracks: %r",
    "aucune piste ne sonne : placez des clips dans les sections, ou rendez "
    "une piste à l'écoute":
        "no track sounds: place clips in the sections, or bring a track back "
        "into the playback",
    "Mixage du morceau : %d %%": "Mixing the song: %d%%",
    "volume %d → %d": "volume %d → %d",
    " (le maximum de la machine)": " (the machine's maximum)",
    "place %s → %s": "pan %s → %s",
    "%s : %s": "%s: %s",
    "Mixage reporté sur le Deluge :": "Mix carried over to the Deluge:",
    # Les messages comptés : le singulier et le pluriel.
    "%s : %d clip": "%s: %d clip",
    "%s : %d clips": "%s: %d clips",
    # Chantier 4 : le mixage reporté sur le Deluge, réglage par réglage
    "passe-haut": "high-pass",
    "grave": "low",
    "aigu": "high",
    "compression": "compression",
    "pompe": "pump",
    "réverbération": "reverb",
    "écho": "echo",
    "fréquence du grave": "bass frequency",
    "fréquence de l'aigu": "treble frequency",
    "taux": "ratio",
    "attaque": "attack",
    "relâche": "release",
    "temps de l'écho": "echo time",
    "%s %s → %s": "%s %s → %s",
    "colle": "glue",
    "taille de la réverbération": "reverb size",
    "amortissement": "damping",
    "largeur": "width",
    "filtre de détection": "detection filter",
    "dosage": "blend",
    "Sortie du Deluge : %s": "Deluge output: %s",
    "%s : son du morceau introuvable, celui de la carte du même nom le "
    "remplacera":
        "%s: the song's sound was not found, the card's sound of the same "
        "name will replace it",
    "%s : son du morceau introuvable, un autre le remplacera":
        "%s: the song's sound was not found, another one will replace it",
    "le mixage de la console se reporte sur le Deluge":
        "the console mix is carried over to the Deluge",
    # Chantier 4 : un brouillon d'avant, converti
    "Ce brouillon date d'avant que la console règle le Deluge : son "
    "passe-haut, son égaliseur, sa compression, sa pompe et ses envois ont "
    "été convertis au plus proche réglage de la machine ; le médium et les "
    "deux retours de l'ordinateur sont partis.":
        "This draft predates the console setting the Deluge: its high-pass, "
        "EQ, compression, pump and sends were converted to the nearest "
        "machine setting; the mid band and the computer's two returns are "
        "gone.",
    "%s : sa rangée « %s » déclenche la pompe":
        "%s: its “%s” row triggers the pump",
    # Chantier 4, partie D : chaque plan dit ce qu'il contient
    "nettoyer": "clean-up",
    "égaliser": "equalizing",
    "la dynamique": "dynamics",
    "la chaleur": "warmth",
    "la largeur": "width",
    "le niveau": "level",
    "la sortie du Deluge": "the Deluge's output",
    "le mélange net": "the clean mix",
    "Contient : le mixage, %s, le master audio au neutre — le limiteur seul.":
        "Contains: the mix, %s, the audio master at neutral — the limiter "
        "alone.",
    "Contient : le mixage, %s, le master audio — %s.":
        "Contains: the mix, %s, the audio master — %s.",
    "Contient : le mixage et le master du Deluge. Ne contient pas : le "
    "master audio — il n'est que dans le fichier exporté —, ni le niveau et "
    "la place des pistes MIDI et CV.":
        "Contains: the mix and the Deluge master. Doesn't contain: the audio "
        "master — it is only in the exported file —, nor the level and "
        "placement of the MIDI and CV tracks.",
    "Ne contient pas : le master audio — il n'est que dans le fichier "
    "exporté.":
        "Doesn't contain: the audio master — it is only in the exported file.",
    "Ne contient pas : le mixage de la console, ni le master audio.":
        "Doesn't contain: the console's mix, nor the audio master.",
}
