# -*- coding: utf-8 -*-
"""Fabriques de projets d'essai pour le guide du studio.

Les cas « à la manière de sa carte » reprennent la **forme** de morceaux de
l'utilisateur — une gamme d'usine jamais réglée, une basse qui frotte contre
un arpège, une figure déplacée d'un ton, un clip joué à la main —,
transposés et récrits : aucune de ses notes n'est ici (décision 9 de la
conception du 25 novembre 2026).

Pas un module de tests : chaque fichier l'importe par son nom.
"""

from __future__ import annotations

from pathlib import Path

# --------------------------------------------------------------------------- #
# Bac à sable — avant tout import de ``delugeapp``
# --------------------------------------------------------------------------- #
# Rien ici ne doit toucher aux réglages réels de l'utilisateur : voir
# ``test_core.py``, où ces lignes sont expliquées.
import os as _os                                             # noqa: E402
import tempfile as _tempfile                                 # noqa: E402

BAC_A_SABLE = Path(_tempfile.gettempdir()) / "noctiluca-tests"
BAC_A_SABLE.mkdir(parents=True, exist_ok=True)
_os.environ["NOCTILUCA_CONFIG"] = str(BAC_A_SABLE)

from delugeapp.core import atelier, rhythm                   # noqa: E402
from delugeapp.core.accomp import NoteEvent                  # noqa: E402

#: Do central de l'application : MIDI 60 s'y nomme « Do3 ».
DO3 = 60


def notes(*triplets) -> list[NoteEvent]:
    """``(début, durée, hauteur[, force])`` en pas -> des notes."""
    return [NoteEvent(float(t[0]), float(t[1]), int(t[2]),
                      int(t[3]) if len(t) > 3 else 50) for t in triplets]


def projet(pistes, racine: int = 48, gamme: str = "majeur",
           bpm: float = 120.0, genre: str = "house") -> atelier.Project:
    """Un projet d'une section, une piste par élément de ``pistes`` :
    ``(partie, mesures, notes)`` — ``notes`` une liste de
    :class:`NoteEvent` (:func:`notes`), ou, pour la partie « Batterie », un
    ``{rangée: [pas]}``. La gamme donnée est celle que le morceau
    **déclare** ; ce qu'on y entend peut être autre chose."""
    p = atelier.Project(style=atelier.Style(genre=genre, bpm=bpm,
                                            root=racine, scale=gamme))
    longueur = 1
    for partie, mesures, contenu in pistes:
        batterie = partie == "Batterie"
        piste = atelier.AtelierTrack(uid=p.new_uid(),
                                     kind="kit" if batterie else "synth",
                                     part=partie)
        clip = atelier.AtelierClip(key="A", bars=int(mesures))
        if batterie:
            clip.pattern = rhythm.Pattern(name="", steps=clip.steps)
            for rangee, cases in dict(contenu).items():
                for case in cases:
                    clip.pattern.add(rangee, rhythm.Step(pos=case))
        else:
            clip.events = list(contenu)
        piste.clips.append(clip)
        p.tracks.append(piste)
        longueur = max(longueur, int(mesures))
    p.sections = [atelier.AtelierSection(
        name="Boucle", bars=longueur, cells={t.uid: "A" for t in p.tracks})]
    return p


def piste(p: atelier.Project, partie: str) -> atelier.AtelierTrack:
    return next(t for t in p.tracks if t.part == partie)


# --------------------------------------------------------------------------- #
# Le banc : glisser une erreur, ou un procédé, dans un morceau juste
# --------------------------------------------------------------------------- #

def _nom(note: NoteEvent) -> tuple[int, float]:
    return int(note.note), round(float(note.start), 3)


def _clips_joues(p: atelier.Project, minimum: int = 8) -> list:
    """``(piste, clip)`` des clips de hauteurs qu'une section fait sonner,
    assez fournis pour qu'une note de plus s'y remarque."""
    places = {(uid, cle) for section in p.sections
              for uid, cle in section.cells.items() if cle}
    return [(t, c) for t in p.tracks if not t.is_drums for c in t.clips
            if c.pattern is None and len(c.events) >= minimum
            and (t.uid, c.key) in places]


def _dans_le_ton(p: atelier.Project) -> set[int]:
    from delugeapp.core import theory

    return {(int(p.style.root) + i) % 12
            for i in theory.SCALES[p.style.scale]}


def glisser_un_demi_ton(p: atelier.Project, hasard):
    """Une note tenue, sur un temps, déplacée d'un demi-ton hors du ton.
    Rend ``(piste, clé, note)``, ou ``None`` si le morceau n'a pas de note
    qui s'y prête."""
    ton = _dans_le_ton(p)
    candidats = [(t, c, e) for t, c in _clips_joues(p) for e in c.events
                 if float(e.start) % 4 == 0 and float(e.length) >= 2.0]
    hasard.shuffle(candidats)
    for track, clip, note in candidats:
        for ecart in (1, -1):
            if (int(note.note) + ecart) % 12 not in ton and not any(
                    int(o.note) == int(note.note) + ecart
                    and abs(float(o.start) - float(note.start)) < 0.01
                    for o in clip.events):
                note.note = int(note.note) + ecart
                return track.uid, clip.key, _nom(note)
    return None


def glisser_un_effleurement(p: atelier.Project, hasard):
    """Une note de quelques millisecondes, un ton à côté d'une note tenue,
    un dixième de pas après elle : le pad voisin, touché en passant."""
    candidats = [(t, c, e) for t, c in _clips_joues(p) for e in c.events
                 if float(e.length) >= 1.0]
    if not candidats:
        return None
    track, clip, note = hasard.choice(candidats)
    brosse = NoteEvent(float(note.start) + 0.1, 0.1,
                       int(note.note) + hasard.choice((-2, -1, 1, 2)), 40)
    clip.events.append(brosse)
    return track.uid, clip.key, _nom(brosse)


def glisser_un_double(p: atelier.Project, hasard):
    """La même note une seconde fois, un cinquième de pas plus tard."""
    candidats = [(t, c, e) for t, c in _clips_joues(p) for e in c.events
                 if float(e.length) >= 1.0]
    if not candidats:
        return None
    track, clip, note = hasard.choice(candidats)
    double = NoteEvent(float(note.start) + 0.2, float(note.length),
                       int(note.note), int(note.velocity))
    clip.events.append(double)
    return track.uid, clip.key, _nom(double)


def glisser_hors_de_la_grille(p: atelier.Project, hasard):
    """Une note d'un clip calé, poussée de trois dixièmes de pas."""
    candidats = [(t, c, e) for t, c in _clips_joues(p, minimum=10)
                 for e in c.events]
    if not candidats:
        return None
    track, clip, note = hasard.choice(candidats)
    note.start = float(note.start) + 0.3
    return track.uid, clip.key, _nom(note)


def poser_une_figure_transposee(p: atelier.Project, hasard):
    """Un clip de deux mesures : une figure, puis la même plus haut ou plus
    bas, assez pour que des notes sortent du ton. Rend ``(piste, clé,
    notes déplacées hors du ton)``."""
    ton = _dans_le_ton(p)
    candidats = [(t, c) for t, c in _clips_joues(p, minimum=4)
                 if len({int(e.note) for e in c.events
                         if float(e.start) < 16}) >= 2
                 and sum(1 for e in c.events if float(e.start) < 16) >= 4]
    hasard.shuffle(candidats)
    for track, clip in candidats:
        figure = [e for e in clip.events if float(e.start) < 16]
        for ecart in (2, -2, 1, -1, 3, -3):
            dehors = [e for e in figure
                      if (int(e.note) + ecart) % 12 not in ton]
            if not dehors:
                continue
            copie = [NoteEvent(float(e.start) + 16, float(e.length),
                               int(e.note) + ecart, int(e.velocity))
                     for e in figure]
            clip.events = figure + copie
            clip.bars = 2
            return track.uid, clip.key, [
                _nom(e) for e in copie if int(e.note) % 12 not in ton]
    return None


def poser_une_note_de_passage(p: atelier.Project, hasard):
    """Entre deux notes à un ton l'une de l'autre, le demi-ton qui les
    relie, bref, hors du temps."""
    ton = _dans_le_ton(p)
    candidats = []
    for track, clip in _clips_joues(p, minimum=4):
        ligne = sorted(clip.events, key=lambda e: float(e.start))
        for avant, apres in zip(ligne, ligne[1:]):
            milieu = (int(avant.note) + int(apres.note)) // 2
            if abs(int(apres.note) - int(avant.note)) == 2 \
                    and milieu % 12 not in ton \
                    and float(apres.start) % 2 == 0 \
                    and float(apres.start) - float(avant.start) >= 2 \
                    and not any(abs(float(o.start) - float(apres.start) + 1)
                                < 0.01 for o in clip.events):
                candidats.append((track, clip, apres, milieu))
    if not candidats:
        return None
    track, clip, apres, milieu = hasard.choice(candidats)
    passage = NoteEvent(float(apres.start) - 1, 1.0, milieu, 60)
    clip.events.append(passage)
    return track.uid, clip.key, [_nom(passage)]


def poser_un_ostinato_chromatique(p: atelier.Project, hasard):
    """Huit fois la même note hors du ton, hors des temps, bien au-dessus
    de tout le reste : une couleur que rien ne contredit."""
    ton = _dans_le_ton(p)
    clips = _clips_joues(p, minimum=4)
    if not clips:
        return None
    track, clip = hasard.choice(clips)
    sommet = max(int(e.note) for t in p.tracks for c in t.clips
                 for e in c.events)
    hauteur = next(h for h in range(sommet + 14, sommet + 26)
                   if h % 12 not in ton)
    pas = max(2, int(clip.steps) // 8)
    ajout = [NoteEvent(float(1 + rang * pas), 1.0, hauteur, 60)
             for rang in range(8) if 1 + rang * pas < clip.steps]
    clip.events.extend(ajout)
    return track.uid, clip.key, [_nom(e) for e in ajout]


# --------------------------------------------------------------------------- #
# À la manière de sa carte
# --------------------------------------------------------------------------- #

def gamme_d_usine() -> atelier.Project:
    """Un morceau en fa mineur dont la gamme est restée celle d'usine, do
    majeur : une note tenue en ostinato, une nappe de quintes à vide, et
    quelques notes aiguës. Un contrôle naïf y relèverait trente fausses
    notes ; il n'y a qu'un réglage à faire."""
    fa2, fa3, do3, lab2 = 53 - 12, 53, 48, 44
    ostinato = notes(*[(pas, 1, fa3) for pas in range(16)])
    nappe = notes(
        (0, 16, lab2), (0, 16, fa3), (16, 16, fa2), (16, 16, do3),
        (30, 1, 72), (32, 16, lab2), (32, 16, fa3), (36, 0.67, 65, 76),
        (40, 0.75, 68, 68), (46, 0.92, 72, 70), (48, 16, fa2),
        (48, 16, do3), (52, 0.75, 65, 67), (56, 0.33, 70, 84))
    return projet([("Mélodie", 1, ostinato),
                   ("Batterie", 1, {"KICK": [0, 4, 8, 12],
                                    "HATC": list(range(16))}),
                   ("Accords", 4, nappe)], racine=48, gamme="majeur",
                  bpm=100.0)


def basse_contre_arpege() -> atelier.Project:
    """Tout tient en ré mineur — un arpège en miroir, ré fa la si♭ la fa —,
    sauf la basse, qui tient un si **bécarre** pendant que l'arpège joue si
    bémol. Une seule décision de chaque côté, répétée : ni une faute
    certaine, ni un choix certain. À écouter."""
    re2, fa2, la2, sib2, re3 = 50, 53, 57, 58, 62
    si1, sol1, la1 = 47, 43, 45
    figure = (re2, fa2, la2, sib2, re3, sib2, la2, fa2)
    arpege = notes(*[(pas, 1, figure[pas % 8]) for pas in range(16)])
    basse = notes(*([(pas, 0.5, si1) for pas in range(16)]
                    + [(pas, 0.5, sol1) for pas in range(16, 24)]
                    + [(pas, 0.5, la1) for pas in range(24, 32)]))
    return projet([("Batterie", 1, {"KICK": [0, 3, 6, 8, 11, 14]}),
                   ("Basse", 2, basse),
                   ("Arpège", 1, arpege)], racine=48, gamme="majeur",
                  bpm=72.0)


def figure_transposee() -> atelier.Project:
    """Une figure de cinq notes jouée trois fois, puis trois fois encore
    **un ton plus bas** : les notes de la seconde mesure sortent du ton de
    la première, et c'est exactement ce qu'on a voulu."""
    haut = (57, 60, 62, 64, 71)          # la do ré mi si
    melodie = []
    for mesure, decalage in ((0, 0), (1, -2)):
        for tour in range(3):
            for rang, hauteur in enumerate(haut):
                melodie.append((mesure * 16 + tour * 5 + rang, 1,
                                hauteur + decalage))
    melodie.append((31, 1, 64))
    return projet([("Batterie", 2, {"KICK": [0, 4, 8, 12, 16, 20, 24, 28]}),
                   ("Mélodie", 2, notes(*melodie))], racine=57,
                  gamme="mineur", bpm=84.0)


def joue_a_la_main() -> atelier.Project:
    """Un clip enregistré en jouant, **sans calage** : attaques entre les
    pas, durées de toutes sortes, quelques notes très brèves prises dans une
    figure régulière de croches pointées.

    Sur la carte de l'utilisateur, la machine cale ce qu'il joue — toutes
    ses attaques tombent sur une double ou une triple croche (mesuré le 25
    novembre 2026) — et seules les durées gardent la trace du jeu. Ce cas
    est celui d'un enregistrement que rien n'a calé."""
    jeu = notes((0, 11.54, 60, 37), (11.4, 1.12, 67, 37),
                (13.62, 14.33, 60, 37), (28.1, 3.25, 62, 37),
                (31.42, 11.96, 60, 37), (43.56, 0.83, 69, 37),
                (45.4, 14.58, 60, 37), (60, 3.58, 62, 37),
                # La figure : toutes les six doubles croches.
                (64, 0.21, 60), (70, 0.38, 60), (76, 2, 60), (82, 8, 60),
                (88, 7.25, 72), (96, 0.5, 60), (101.6, 0.46, 60),
                (107.42, 0.67, 60), (112, 6, 60), (118.2, 2, 62),
                (124, 2, 60))
    cale = notes(*[(pas, 2, 36 + (0, 2, 4, -1)[pas // 8 % 4])
                   for pas in range(0, 32, 4)])
    return projet([("Mélodie", 8, jeu), ("Basse", 2, cale)], racine=48,
                  gamme="majeur", bpm=129.0)
