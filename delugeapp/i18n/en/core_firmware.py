# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/core/firmware.py`` : préparer une mise à jour."""

TEXTS = {
    "le fichier téléchargé est anormalement gros":
        "the downloaded file is abnormally large",
    "téléchargement incomplet : %d octets sur %d":
        "incomplete download: %d bytes out of %d",
    "le firmware fait %d octets, hors des tailles sûres (%d à %d) : il "
    "n'est pas posé":
        "the firmware is %d bytes, outside the safe sizes (%d to %d): it is "
        "not put on the card",
    "archive illisible : %s": "unreadable archive: %s",
    "archive abîmée : %s": "damaged archive: %s",
    "Poser %s à la racine de la carte (%s Mio).":
        "Put %s at the root of the card (%s MiB).",
    "Ranger l'ancien %s dans %s.": "Move the old %s into %s.",
    "« %s » n'est pas un nom de firmware": "“%s” is not a firmware name",
    # Les messages comptés : le singulier et le pluriel.
    "l'archive ne contient aucun firmware":
        "the archive holds no firmware file",
    "l'archive contient %d firmwares au lieu d'un seul":
        "the archive holds %d firmware files instead of one",
}
