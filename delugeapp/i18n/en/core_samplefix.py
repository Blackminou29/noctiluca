# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/core/samplefix.py`` : correction des
échantillons."""

TEXTS = {
    "%s : version actuelle non sauvegardée, laissée en place":
        "%s: current version not backed up, left in place",
    "%s → mono": "%s → mono",
    "stéréo": "stereo",
    "%d canaux": "%d channels",
    "multicanal": "multichannel",
    "retrait du continu (%+.3f)": "DC removal (%+.3f)",
    "niveau ramené à %.1f dBFS": "level brought to %.1f dBFS",
    "silence coupé sous %.0f dB": "silence trimmed below %.0f dB",
    "fondus de %.0f ms": "%.0f ms fades",
    "%s → %s bits": "%s → %s bits",
    "aucun changement": "no change",
    "%d en échec": "%d failed",
    "libérés": "freed",
    "ajoutés": "added",
    "Correction d'échantillons": "Sample correction",
    "Rien à corriger.": "Nothing to fix.",
    "passage en mono": "mono conversion",
    "retrait du continu": "DC removal",
    "rééchantillonnage": "resampling",
    "normalisation": "normalisation",
    "coupe du silence": "silence trimming",
    "fondus": "fades",
    "profondeur": "bit depth",
    "Écartés :": "Left out:",
    "fichier introuvable": "file not found",
    "conversion impossible": "conversion failed",
    "sauvegarde de l'original impossible": "could not back up the original",
    "Percussions stéréo → mono": "Stereo drums → mono",
    "Rééchantillonnage à %d Hz": "Resampling to %d Hz",
    "Retrait de la composante continue": "Removing the DC offset",
    "Marge rendue aux échantillons écrêtés": "Headroom given back to clipped samples",
    "(dépendances inconnues)": "(unknown dependencies)",
    "déjà en mono": "already mono",
    "Correction des défauts audio": "Fixing audio defects",
    "sauvegarde introuvable : %s": "backup not found: %s",
    "%s : %s": "%s: %s",
    # Les messages comptés : le singulier et le pluriel.
    "Simulation : %d fichier serait corrigé.":
        "Dry run: %d file would be fixed.",
    "Simulation : %d fichiers seraient corrigés.":
        "Dry run: %d files would be fixed.",
    "%d fichier corrigé": "%d file fixed",
    "%d fichiers corrigés": "%d files fixed",
    "%d preset recalé": "%d preset adjusted",
    "%d presets recalés": "%d presets adjusted",
    "%d borne": "%d point",
    "%d bornes": "%d points",
    "%d fichier — %s": "%d file — %s",
    "%d fichiers — %s": "%d files — %s",
    " ; %d écarté": "; %d left out",
    " ; %d écartés": "; %d left out",
    "cité par %d morceau — %s ; un morceau borne ses échantillons en trames "
    "et n'est jamais réécrit":
        "used by %d song — %s; a song sets its samples' points in frames and "
        "is never rewritten",
    "cité par %d morceaux — %s ; un morceau borne ses échantillons en trames "
    "et n'est jamais réécrit":
        "used by %d songs — %s; a song sets its samples' points in frames "
        "and is never rewritten",
    "Traitement de %d échantillon": "Processing %d sample",
    "Traitement de %d échantillons": "Processing %d samples",
    "cité par %d preset ou kit — %s ; le rognage décale le début du son et "
    "ses bornes ne peuvent pas être recalées":
        "used by %d preset or kit — %s; trimming shifts the start of the "
        "sound and its points cannot be adjusted",
    "cité par %d presets ou kits — %s ; le rognage décale le début du son et "
    "leurs bornes ne peuvent pas être recalées":
        "used by %d presets or kits — %s; trimming shifts the start of the "
        "sound and their points cannot be adjusted",
}
