# -*- coding: utf-8 -*-
"""Le guide au mixage et au mastering : cinq points, puis trois — de la
mesure à la proposition.

Composer, le guide sait l'entendre dans les notes. Mixer, il le **mesure**
(:mod:`..mixanalysis`) : la section la plus pleine, passée par la console,
piste par piste. De ces mesures il tire cinq points, dans l'ordre où un
mélange se fait (:func:`mix_points`) :

1. **les niveaux** — chaque piste dans la fenêtre de son rôle, la batterie
   en repère (:data:`LEVEL_WINDOWS`) ;
2. **la place** — tout au centre, ou une piste hors phase ;
3. **le grave** — deux pistes qui se le disputent, une piste qui en porte
   sans en avoir le rôle ;
4. **l'espace** — tout est sec, ou tout baigne ;
5. **la marge** — le mélange sature la sortie, ou reste très bas.

Puis, sur le **morceau entier** passé par la sortie
(:func:`..mixer.measure_song`), trois points (:func:`master_points`) :

1. **la couleur** — son spectre penche trop, vers le sourd ou le brillant,
   à côté d'un morceau équilibré ou de la référence choisie ;
2. **le niveau** — loin de ce que vise sa destination ;
3. **les crêtes** — le limiteur retient trop : le morceau s'écrase.

Chaque point est réglé, à voir, ou pas encore mesuré (:class:`Point`).
« À voir », il porte un constat — un :class:`~.findings.Finding` comme ceux
des notes, avec ses preuves — dont les propositions posent des réglages
dans la console du projet (``project.mix``) : elles s'écoutent sur une copie
(:func:`~.fixes.preview`) et se gardent d'un geste, que [Défaire] rend.

Rien n'est une « erreur probable » au mixage, sauf la saturation et la
piste hors phase ; le reste est « à écouter ». Les seuils sont larges — le
guide accompagne, il ne normalise pas — et un constat déclaré voulu ne
revient pas (``project.guide_ok``) : le défaut suivant du même point se
montre alors, ou le point compte comme réglé.

Les seuils ont été posés sur les 66 morceaux que l'application compose,
mesurés le 26 novembre 2026 : ``tests/test_mixguide.py`` en garde les cas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

import numpy as np

from ...i18n import N_, decimal, plural, tr
from .. import mixanalysis, mixdsp, mixer
from .findings import Finding, _ident, _label, _make
from .fixes import Fix
from .verdict import ERROR, LISTEN, Evidence

__all__ = ["MIX_POINTS", "MASTER_POINTS", "LEVEL_WINDOWS", "LEVEL_SLACK",
           "SLOPE_TARGET", "SLOPE_SLACK", "LIMITER_MAX", "OK", "SEE",
           "WAITING", "Point", "mix_points", "master_points", "sound_wets",
           "spectrum_slope"]

#: Les cinq points du mixage, puis les trois du mastering, dans l'ordre où
#: le guide les montre.
MIX_POINTS: tuple[str, ...] = ("niveaux", "place", "grave", "espace",
                               "marge")
MASTER_POINTS: tuple[str, ...] = ("couleur", "niveau", "cretes")

#: L'état d'un point : réglé (ou déclaré voulu), à voir, pas encore mesuré.
OK, SEE, WAITING = "ok", "voir", "attente"

_TITLES = {"niveaux": N_("Les niveaux"), "place": N_("La place"),
           "grave": N_("Le grave"), "espace": N_("L'espace"),
           "marge": N_("La marge"), "couleur": N_("La couleur"),
           "niveau": N_("Le niveau"), "cretes": N_("Les crêtes")}

#: La fenêtre de chaque rôle : son niveau quand il joue, en dB contre la
#: batterie — ``(le plus bas, le plus haut)``. Une piste ne se relève qu'à
#: plus de :data:`LEVEL_SLACK` dB hors de sa fenêtre.
LEVEL_WINDOWS: dict[str, tuple[float, float]] = {
    "Batterie": (0.0, 0.0), "Basse": (-5.0, -1.0), "Accords": (-12.0, -6.0),
    "Arpège": (-12.0, -6.0), "Mélodie": (-8.0, -3.0)}
LEVEL_SLACK = 5.0

#: Les trois équilibres de départ : où poser chaque rôle, en dB contre la
#: batterie — toujours dans sa fenêtre.
_BALANCES = (
    ("equilibre", N_("Équilibré"),
     {"Basse": -3.0, "Accords": -9.0, "Arpège": -9.0, "Mélodie": -5.5}),
    ("batterie", N_("Batterie en avant"),
     {"Basse": -4.5, "Accords": -11.0, "Arpège": -11.0, "Mélodie": -7.5}),
    ("melodie", N_("Mélodie en avant"),
     {"Basse": -3.0, "Accords": -10.0, "Arpège": -10.0, "Mélodie": -3.5}),
)

#: En deçà, une piste est « au centre » ; il en faut tant, toutes au
#: centre, pour que le guide propose de les répartir.
CENTRE = 0.05
CENTRED_TRACKS = 4
#: Le rapport de phase sous lequel une piste « disparaît en mono ». Mesuré :
#: la plus basse des 66 compositions est à −0,08.
PHASE_LIMIT = -0.3
#: Au-delà, une piste est large d'elle-même.
_WIDE = 0.3
#: Les deux répartitions proposées : de combien s'écartent les premières
#: pistes ; les suivantes, de moins en moins.
_SPREADS = (("legere", N_("Une répartition légère"), 0.25),
            ("large", N_("Une répartition large"), 0.5))

#: La part de son énergie sous 120 Hz au-delà de laquelle une piste qui
#: n'est ni la basse ni la batterie « porte du grave » — si ce grave compte
#: à côté de celui de la basse et de la batterie : à moins de tant de dB.
LOW_SHARE = 0.25
_LOW_MATTERS_DB = 12.0
#: Ce que vise le passe-haut proposé : cette part, au plus.
_LOW_SHARE_AIM = 0.15
#: Les passe-haut proposés, en hertz ; le dernier est la butée du bouton.
_LOW_CUTS = (60, 80, 100, 120, 150, 180, 220, 270, 330, 400)
#: La pompe proposée : ce qu'il faut retirer, plus tant de dB de sûreté —
#: elle se relâche entre deux coups ; déjà posée, un cran de plus.
_PUMP_SAFETY_DB = 3.0
_PUMP_STEP = 0.25
#: Le passe-haut qui lève un recouvrement retire un décibel de plus qu'il
#: ne faut.
_CUT_SAFETY_DB = 1.0

#: « Sec » : aucun envoi, et moins que cela de réverbération dans chaque
#: son — le cran 7 du Deluge, 28 dB sous le son direct.
DRY_WET = 0.02
#: « Tout baigne » : tant de pistes envoient plus que cela à la
#: réverbération — à 0,6, le retour dépasse le son direct (mesuré).
WASHED_SEND = 0.6
WASHED_TRACKS = 3
#: Ce que le guide propose d'envoyer : une réverbération une quinzaine de
#: décibels sous la piste (mesuré : −11 à −17 dB selon le son), un écho à
#: −15 dB.
_ROOM_SEND = 0.1
_ECHO_SEND = 0.25

#: La crête du mélange, en dBFS : au-delà de ``PEAK_SATURATED``, la sortie
#: du Deluge écrête — une erreur probable ; au-delà de ``PEAK_FULL``, le
#: limiteur travaille sans cesse ; sous ``PEAK_LOW``, le mélange est très
#: bas.
PEAK_SATURATED = 3.0
PEAK_FULL = 0.0
PEAK_LOW = -18.0
#: Après la sortie du Deluge, une crête au-dessus de cela a écrêté.
_MACHINE_CLIPPED = -0.3
#: Où les propositions ramènent la crête.
_PEAK_AIM = -3.0
_PEAK_ROOMY = -6.0

#: La pente du spectre d'un morceau équilibré, en dB par décade de ses
#: tiers d'octave, de 50 Hz à 10 kHz — un bruit rose adouci (0 : un bruit
#: rose). Mesuré : −4,9 en médiane sur les 66 compositions, la moitié entre
#: −6,5 et −3,1. À plus de ``SLOPE_SLACK`` de la cible — ou de la
#: référence —, le morceau sonne sourd, ou brillant.
SLOPE_TARGET = -5.0
SLOPE_SLACK = 3.0
SLOPE_BAND = (50.0, 10000.0)
#: Le niveau intégré se relève à plus d'un LU de la cible de la destination.
LEVEL_SLACK_LU = 1.0
#: Ce que le limiteur retient en moyenne, en dB : au-delà de
#: ``LIMITER_MAX``, le morceau s'écrase — « pousser moins » le ramène vers
#: ``_LIMITER_AIM``. Dès ``_LIMITER_BUSY``, un morceau sous sa cible ne se
#: pousse plus : sans cela, le niveau et les crêtes se renverraient la
#: balle.
LIMITER_MAX = 4.0
_LIMITER_AIM = 2.5
_LIMITER_BUSY = 1.5
#: Une plage de niveau plus courte que cela, en LU, se dit à côté d'un
#: limiteur qui écrase ; seule, elle ne dit rien — une boucle garde son
#: niveau (mesuré : 2,1 LU en médiane sur les 66 compositions).
_SHORT_RANGE = 4.0

#: Le poids d'une preuve : à écouter, ou assez pour une erreur probable.
_HEARD = 1.0
_BROKEN = 2.5

_NEUTRAL = mixer.Strip()


@dataclass
class Point:
    """Un point du mixage, ou du mastering."""

    key: str
    title: str
    #: :data:`OK`, :data:`SEE` ou :data:`WAITING`.
    state: str = WAITING
    #: Ce qui est à voir, avec ses propositions.
    finding: Finding | None = None


# --------------------------------------------------------------------------- #
# Ce qu'un détecteur a sous la main
# --------------------------------------------------------------------------- #

class _Mix:
    """Le projet, sa console et la mesure — réduite aux pistes que le
    projet a encore : elle a été prise dans un fil, un instant plus tôt."""

    def __init__(self, project, reading, measure, memory) -> None:
        self.project = project
        self.mix = project.mix
        self.measure = measure
        self.memory = memory
        self.roles = dict(reading.roles)
        #: Les pistes mesurées, dans l'ordre du projet.
        self.order = [track.uid for track in project.tracks
                      if track.uid in measure.tracks]
        self.tracks = {uid: measure.tracks[uid] for uid in self.order}

    def role(self, uid: int) -> str:
        return self.roles.get(uid, "")

    def label(self, uid: int) -> str:
        return _label(self.project, uid)

    def strip(self, uid: int) -> mixer.Strip:
        """La tranche de la piste, **à lire** : juger ne crée rien dans la
        console."""
        return self.mix.strips.get(uid) or _NEUTRAL

    def having(self, *roles: str) -> list[int]:
        return [uid for uid in self.order if self.role(uid) in roles]

    def make(self, kind: str, evidence: Evidence, **fields) -> Finding:
        habit = float(self.memory.weight(kind)) \
            if self.memory is not None else 1.0
        return _make(kind, evidence, habit, **fields)


def _signed(value: float) -> str:
    """« +2,2 », « -18,6 »."""
    return ("+" if value > 0 else "") + decimal(value, 1)


def _half_up(value: float) -> float:
    """Au demi-décibel du dessus."""
    return math.ceil(round(value * 2.0, 6)) / 2.0


def _half_down(value: float) -> float:
    return math.floor(round(value * 2.0, 6)) / 2.0


def _strips(field: str, values: dict) -> Callable:
    """La proposition qui pose ``values`` — piste -> valeur — dans le champ
    ``field`` des tranches."""
    def run(project) -> None:
        for uid, value in values.items():
            setattr(project.mix.strip(uid), field, value)
    return run


def _master(field: str, value) -> Callable:
    def run(project) -> None:
        setattr(project.mix.master, field, value)
    return run


def _both(*runs: Callable) -> Callable:
    def run(project) -> None:
        for each in runs:
            each(project)
    return run


# --------------------------------------------------------------------------- #
# 1. Les niveaux
# --------------------------------------------------------------------------- #

def _balance(seen: _Mix, anchor: float, judged: list[int],
             places: dict) -> Callable:
    """La proposition qui pose le curseur de chaque piste pour que les
    pistes jugées jouent à ``places`` dB du repère. Un curseur qui
    passerait sa butée y reste : c'est tout le reste qui descend d'autant —
    la batterie comprise —, et la sortie qui remonte d'autant, pour que le
    mélange garde sa force. Mesuré sur un morceau composé : sans cela il
    tombait à −35 LUFS, hors de portée du mastering."""
    gains = {uid: float(seen.strip(uid).gain) for uid in seen.order}
    for uid in judged:
        gains[uid] += places[seen.role(uid)] \
            - (seen.tracks[uid].level - anchor)
    over = _half_up(max(gains.values()) - mixer.GAIN_MAX)
    faders = _strips("gain", {
        uid: max(mixer.GAIN_FLOOR + 1.0,
                 round((gain - max(0.0, over)) * 2.0) / 2.0 + 0.0)
        for uid, gain in gains.items()})
    if over <= 0:
        return faders
    return _both(faders, _master("gain", min(mixer.GAIN_MAX, round(
        float(seen.mix.master.gain) + over, 1))))


def _levels(seen: _Mix):
    drums = seen.having("Batterie")
    judged = [uid for uid in seen.order if seen.role(uid) != "Batterie"
              and seen.role(uid) in LEVEL_WINDOWS]
    if not judged:
        return
    if drums:
        # Le repère : la batterie la plus forte ; une autre — un kit de
        # percussions discret — n'a pas de fenêtre.
        anchor = max(seen.tracks[uid].level for uid in drums)
    elif len(judged) >= 2:
        # Sans batterie, le repère qui met au mieux les pistes au milieu
        # de leur fenêtre.
        anchor = float(np.median([
            seen.tracks[uid].level - sum(LEVEL_WINDOWS[seen.role(uid)]) / 2.0
            for uid in judged]))
    else:
        return
    off = []                    # (piste, sa place, son écart à la fenêtre)
    for uid in judged:
        low, high = LEVEL_WINDOWS[seen.role(uid)]
        place = seen.tracks[uid].level - anchor
        if place > high + LEVEL_SLACK:
            off.append((uid, place, place - high))
        elif place < low - LEVEL_SLACK:
            off.append((uid, place, place - low))
    if not off:
        return
    off.sort(key=lambda item: -abs(item[2]))

    def where(place: float, excess: float) -> str:
        if drums:
            return (tr("%s dB au-dessus de la batterie") % decimal(place, 1)
                    if place > 0
                    else tr("%s dB sous la batterie") % decimal(-place, 1))
        return (tr("%s dB au-dessus de sa place parmi les autres pistes")
                % decimal(excess, 1) if excess > 0
                else tr("%s dB sous sa place parmi les autres pistes")
                % decimal(-excess, 1))

    def wanted(uid: int) -> str:
        low, high = LEVEL_WINDOWS[seen.role(uid)]
        return tr("entre %d et %d dB dessous") % (round(-high), round(-low))

    evidence = Evidence()
    for rank, (uid, place, excess) in enumerate(off):
        evidence.blame(_HEARD if rank == 0 else 0.0, (
            tr("%s : %s ; ce rôle se place d'habitude %s") % (
                seen.label(uid), where(place, excess), wanted(uid))
            if drums else tr("%s : %s") % (seen.label(uid),
                                           where(place, excess))))
    evidence.excuse(0.0, tr("ce sont des repères, pas des règles : un genre "
                            "ou une intention peuvent demander autre chose"))
    first, place, excess = off[0]
    text = (tr("%s joue %s ; ce rôle se place d'habitude %s.") % (
        seen.label(first), where(place, excess), wanted(first)) if drums
        else tr("%s joue %s.") % (seen.label(first), where(place, excess)))
    if len(off) > 1:
        text += " " + plural(
            len(off) - 1, N_("%d autre piste est aussi loin de sa place."),
            N_("%d autres pistes sont aussi loin de leur place.")) % (
            len(off) - 1)
        title = tr("L'équilibre des pistes est à revoir")
    elif excess > 0:
        title = tr("%s passe au-dessus du reste") % seen.label(first)
    else:
        title = tr("%s se perd dans le mélange") % seen.label(first)

    fixes = []
    for key, label, places in _BALANCES:
        if key == "batterie" and not drums:
            continue
        if key == "melodie" and not any(seen.role(uid) == "Mélodie"
                                        for uid in judged):
            continue
        fixes.append(Fix(
            key, tr(label), key == "equilibre",
            _balance(seen, anchor, judged, places),
            tr("chaque piste revient à la place habituelle de son rôle ; "
               "c'est un point de départ, que votre oreille ajuste ensuite")
            if key == "equilibre" else ""))
    yield seen.make(
        "mix_niveaux", evidence,
        ident=_ident("mix_niveaux", None, "", *sorted(
            "%d%s" % (uid, "+" if excess > 0 else "-")
            for uid, _place, excess in off)),
        title=title, text=text, uid=first, fixes=fixes,
        data={"point": "niveaux", "tracks": [uid for uid, _p, _e in off]})


# --------------------------------------------------------------------------- #
# 2. La place
# --------------------------------------------------------------------------- #

def _spread(seen: _Mix, movable: list[int], amount: float) -> dict:
    """Où poser les pistes qui s'écartent : la première mélodie reste au
    centre, les autres vont de part et d'autre, deux par deux, de moins en
    moins loin. Deux pistes seulement : toutes deux, un peu."""
    def grid(size: float) -> float:
        return round(round(size * 20.0) / 20.0, 2)

    if len(movable) == 2:
        size = grid(0.6 * amount)
        return {movable[0]: -size, movable[1]: size}
    lead = next((uid for uid in movable if seen.role(uid) == "Mélodie"),
                None)
    pans, rank = {}, 0
    for uid in movable:
        if uid == lead:
            pans[uid] = 0.0
            continue
        size = grid(amount * 0.6 ** (rank // 2))
        pans[uid] = -size if rank % 2 == 0 else size
        rank += 1
    return pans


def _place(seen: _Mix):
    for uid in seen.order:
        track = seen.tracks[uid]
        if track.correlation >= PHASE_LIMIT:
            continue
        evidence = Evidence()
        evidence.blame(_BROKEN, tr(
            "additionnées, ses deux voies s'annulent : leur rapport de "
            "phase est de %s") % decimal(track.correlation, 2))
        evidence.excuse(0.0, tr("un effet stéréo très large peut le "
                                "vouloir — pas sur une enceinte seule"))
        yield seen.make(
            "mix_place", evidence,
            ident=_ident("mix_place", uid, "", "phase"),
            title=tr("%s disparaît en mono") % seen.label(uid),
            text=tr("Les deux voies de %s sont presque l'inverse l'une de "
                    "l'autre : sur une enceinte seule — un téléphone, la "
                    "sono d'un club — la piste s'efface. La console n'y "
                    "peut rien ; c'est dans le son que cela se règle : un "
                    "effet stéréo moins large, ou un autre son.")
            % seen.label(uid),
            uid=uid, data={"point": "place"})

    count = len(seen.order)
    if count < CENTRED_TRACKS or any(abs(seen.strip(uid).pan) >= CENTRE
                                     for uid in seen.order):
        return
    # Ce qui peut s'écarter : ni la batterie ni la basse. Une seule piste,
    # écartée seule, ferait pencher le mélange.
    movable = [uid for uid in seen.order
               if seen.role(uid) not in ("Batterie", "Basse")]
    if len(movable) < 2:
        return
    evidence = Evidence()
    evidence.blame(_HEARD, tr("les %d pistes sont toutes à moins de 5 %% du "
                              "centre") % count)
    evidence.excuse(0.0, tr("un mélange tout au centre garde toute sa force "
                            "sur une enceinte seule"))
    wide = [uid for uid in seen.order if seen.tracks[uid].width > _WIDE]
    if wide:
        evidence.excuse(0.0, plural(
            len(wide), N_("%d piste est déjà large d'elle-même"),
            N_("%d pistes sont déjà larges d'elles-mêmes")) % len(wide))
    yield seen.make(
        "mix_place", evidence,
        ident=_ident("mix_place", None, "", "centre"),
        title=tr("Tout est au centre"),
        text=tr("Les %d pistes jouent toutes au milieu : elles se masquent "
                "les unes les autres. Écarter celles qui ne portent ni le "
                "grave ni le chant ouvre le mélange.") % count,
        fixes=[Fix(key, tr(label), rank == 0,
                   _strips("pan", _spread(seen, movable, amount)),
                   tr("la batterie et la basse restent au centre, la "
                      "mélodie aussi ; le reste s'écarte, à part égale des "
                      "deux côtés") if rank == 0 else "")
               for rank, (key, label, amount) in enumerate(_SPREADS)],
        data={"point": "place"})


# --------------------------------------------------------------------------- #
# 3. Le grave
# --------------------------------------------------------------------------- #

def _band_edges() -> tuple[np.ndarray, np.ndarray]:
    edge = 2.0 ** (1.0 / 6.0)
    return mixanalysis.BANDS / edge, mixanalysis.BANDS * edge


def _low_weights() -> np.ndarray:
    """Ce que chaque tiers d'octave compte « sous 120 Hz » : tout, rien, ou
    sa part pour celui qui est à cheval."""
    lower, upper = _band_edges()
    return np.clip((mixanalysis.LOW_HZ - lower) / (upper - lower), 0.0, 1.0)


def _dispute_weights() -> np.ndarray:
    """Les tiers d'octave de la bande que deux pistes se disputent."""
    lower, upper = _band_edges()
    return ((upper > mixanalysis.OVERLAP_BAND[0])
            & (lower < mixanalysis.OVERLAP_BAND[1])).astype(float)


def _power(seen: _Mix, uid: int) -> np.ndarray | None:
    """La puissance de la piste dans chaque tiers d'octave."""
    spectrum = np.asarray(seen.tracks[uid].spectrum, dtype=float)
    if spectrum.shape != mixanalysis.BANDS.shape:
        return None
    return 10.0 ** (spectrum / 10.0)


def _cuts(seen: _Mix, uid: int):
    """Les passe-haut qu'on peut encore proposer à la piste — plus hauts
    que le sien —, chacun avec ce qu'il laisse passer de chaque tiers
    d'octave, en puissance, par rapport à ce qui passe aujourd'hui."""
    current = float(seen.strip(uid).low_cut)
    now = mixdsp.response_db(mixdsp.low_cut(current), mixanalysis.BANDS)
    for freq in _LOW_CUTS:
        if freq > current:
            then = mixdsp.response_db(mixdsp.low_cut(freq),
                                      mixanalysis.BANDS)
            yield freq, 10.0 ** ((then - now) / 10.0)


def _cut_for_share(seen: _Mix, uid: int) -> int | None:
    """Le plus bas des passe-haut qui ramène le grave de la piste à
    :data:`_LOW_SHARE_AIM` de son énergie — le plus haut, si aucun n'y
    suffit ; ``None`` quand le sien est déjà en butée."""
    power = _power(seen, uid)
    weights = _low_weights()
    last = None
    for freq, kept in _cuts(seen, uid):
        last = freq
        if power is None:
            continue
        total = float(np.sum(power * kept))
        if total > 0.0 and float(np.sum(weights * power * kept)) / total \
                <= _LOW_SHARE_AIM:
            return freq
    return last


def _cut_for_dispute(seen: _Mix, uid: int, need: float) -> int | None:
    """Le plus bas des passe-haut qui retire à la piste ``need`` dB dans la
    bande disputée, et un de sûreté."""
    power = _power(seen, uid)
    weights = _dispute_weights()
    last = None
    for freq, kept in _cuts(seen, uid):
        last = freq
        if power is None:
            continue
        before = float(np.sum(weights * power))
        after = float(np.sum(weights * power * kept))
        if before > 0.0 and after > 0.0 and 10.0 * math.log10(
                before / after) >= need + _CUT_SAFETY_DB:
            return freq
    return last


def _low_power(seen: _Mix, uid: int) -> float:
    power = _power(seen, uid)
    return 0.0 if power is None else float(np.sum(_low_weights() * power))


def _heavy(seen: _Mix) -> list[int]:
    """Les pistes qui portent du grave sans en avoir le rôle, la plus
    grave d'abord : ni basse ni batterie, plus du quart de leur énergie
    sous 120 Hz, et un grave qui compte à côté de celui de la basse et de
    la batterie. Sans basse dans le passage, rien : la piste grave en tient
    lieu."""
    if not seen.having("Basse"):
        return []
    reference = max(_low_power(seen, uid)
                    for uid in seen.having("Basse", "Batterie"))
    floor = reference * 10.0 ** (-_LOW_MATTERS_DB / 10.0)
    found = [uid for uid in seen.order
             if seen.role(uid) not in ("Basse", "Batterie")
             and seen.tracks[uid].low > LOW_SHARE
             and _low_power(seen, uid) >= floor]
    return sorted(found, key=lambda uid: -_low_power(seen, uid))


def _pump(seen: _Mix, uid: int, need: float) -> float | None:
    """La pompe à poser sur la piste pour lui retirer ``need`` dB sous
    chaque coup ; ``None`` quand la sienne est déjà à fond."""
    current = float(seen.strip(uid).duck)
    if current >= 1.0:
        return None
    wanted = min(1.0, math.ceil(round(
        (need + _PUMP_SAFETY_DB) / mixer.DUCK_DB * 20.0, 6)) / 20.0)
    if current >= wanted - 1e-9:
        wanted = min(1.0, current + _PUMP_STEP)
    return round(wanted, 2)


def _cut_fix(seen: _Mix, uid: int, cut: int, why: str) -> Fix:
    return Fix("passe_haut",
               tr("Passe-haut %d Hz sur %s") % (cut, seen.label(uid)),
               True, _strips("low_cut", {uid: float(cut)}), why)


def _dispute(seen: _Mix, heavy: list[int]) -> Finding | None:
    """Deux pistes fortes en même temps dans le grave : la pompe sur la
    basse, un passe-haut sur une piste qui n'a pas ce rôle."""
    overlap = seen.measure.overlap
    if overlap is None:
        return None
    first, second, low, high, gap = overlap
    if first not in seen.tracks or second not in seen.tracks \
            or seen.role(second) == "Batterie":
        return None             # deux batteries : une superposition voulue
    need = float(seen.measure.overlap_need)
    kicked = first == seen.measure.source
    # La seconde est-elle « ni l'une ni l'autre » ? La première basse du
    # morceau garde son grave ; toute autre piste peut le céder.
    bass = seen.having("Basse")
    other = not bass or second != bass[0]
    evidence = Evidence()
    evidence.blame(_HEARD, tr("aux mêmes instants, chacune est près de son "
                              "plus fort, à moins de 6 dB de l'autre"))
    evidence.excuse(0.0, tr("une grosse caisse et une basse qui frappent "
                            "ensemble, c'est aussi le son de bien des "
                            "morceaux"))
    one, two = seen.label(first), seen.label(second)
    fixes = []
    if other:
        cut = _cut_for_dispute(seen, second, need)
        if cut is not None and second in heavy:
            # Elle porte aussi trop de grave : un seul passe-haut pour les
            # deux, le plus haut.
            cut = max(cut, _cut_for_share(seen, second) or cut)
        if cut is not None:
            fixes.append(_cut_fix(seen, second, cut, tr(
                "%s n'a pas besoin de ce grave : le lui retirer laisse la "
                "place à %s") % (two, one)))
    if kicked:
        duck = _pump(seen, second, need)
        if duck is not None:
            fixes.append(Fix(
                "pompe", tr("La pompe sur %s") % two, not fixes,
                _strips("duck", {second: duck}),
                tr("à chaque coup de grosse caisse, %s s'efface un "
                   "instant : les deux ne jouent plus fort ensemble") % two))
    if not fixes:
        # Rien à proposer : la basse contre une batterie qui ne commande
        # pas la pompe — ou la pompe à fond, le passe-haut en butée : le
        # guide a été suivi jusqu'au bout, et ne redit pas un constat sans
        # issue. Mesuré sur les 66 morceaux composés : ce qui reste alors
        # « disputé » tient à un ou deux décibels, sous la queue du coup.
        return None
    return seen.make(
        "mix_grave", evidence,
        ident=_ident("mix_grave", second, "", "dispute", first),
        title=tr("%s et %s se disputent le grave") % (one, two),
        text=tr("Entre %d et %d Hz, %s et %s jouent fort en même temps, à "
                "%s dB d'écart : le grave se brouille, et la sortie sature "
                "plus tôt.") % (round(low), round(high), one, two,
                                decimal(gap, 1)),
        uid=second, other=first, fixes=fixes,
        data={"point": "grave", "band": (low, high)})


def _low_end(seen: _Mix):
    heavy = _heavy(seen)
    yield _dispute(seen, heavy)
    for uid in heavy:
        name = seen.label(uid)
        share = round(100.0 * seen.tracks[uid].low)
        evidence = Evidence()
        evidence.blame(_HEARD, tr("%d %% de son énergie est sous 120 Hz, "
                                  "là où jouent la basse et la grosse "
                                  "caisse") % share)
        evidence.excuse(0.0, tr("un son peut vouloir ce poids : écoutez ce "
                                "qu'il y perd"))
        cut = _cut_for_share(seen, uid)
        if cut is None:
            text = tr("%d %% de l'énergie de %s reste sous 120 Hz malgré "
                      "son passe-haut : la piste joue dans le registre de "
                      "la basse. La console n'y peut plus rien — c'est à "
                      "l'étape Développer que cela se règle, une octave "
                      "plus haut.") % (share, name)
            fixes = []
        else:
            text = tr("%d %% de l'énergie de %s est sous 120 Hz, là où "
                      "jouent la basse et la grosse caisse : ce grave "
                      "s'entend peu et encombre. Un passe-haut l'allège — "
                      "écoutez si la piste y perd.") % (share, name)
            fixes = [_cut_fix(seen, uid, cut, tr(
                "sous cette fréquence, %s laisse le grave à la basse et à "
                "la grosse caisse") % name)]
        yield seen.make(
            "mix_grave", evidence,
            ident=_ident("mix_grave", uid, "", "porte"),
            title=tr("%s porte beaucoup de grave") % name, text=text,
            uid=uid, fixes=fixes, data={"point": "grave"})


# --------------------------------------------------------------------------- #
# 4. L'espace
# --------------------------------------------------------------------------- #

def _space(seen: _Mix):
    spaced = [uid for uid in seen.order
              if seen.role(uid) not in ("Batterie", "Basse")]
    dry = all(seen.strip(uid).reverb <= 0.0 and seen.strip(uid).echo <= 0.0
              and seen.tracks[uid].wet < DRY_WET for uid in seen.order)
    if dry and spaced:
        # L'écho va à ce qui chante : la mélodie, à défaut l'arpège, à
        # défaut la première piste qui n'est ni la batterie ni la basse.
        echoed = next((uid for role in ("Mélodie", "Arpège")
                       for uid in spaced if seen.role(uid) == role),
                      spaced[0])
        room = _strips("reverb", dict.fromkeys(spaced, _ROOM_SEND))
        echo = _strips("echo", {echoed: _ECHO_SEND})
        evidence = Evidence()
        evidence.blame(_HEARD, tr("aucune piste n'envoie rien à la "
                                  "réverbération ni à l'écho, et les sons "
                                  "n'en portent presque pas"))
        evidence.excuse(0.0, tr("un morceau sec frappe plus près : c'est "
                                "aussi un choix"))
        yield seen.make(
            "mix_espace", evidence,
            ident=_ident("mix_espace", None, "", "sec"),
            title=tr("Tout est sec"),
            text=tr("Rien ne résonne : chaque piste sonne seule, comme dans "
                    "une pièce sans murs. Un peu du même espace sur les "
                    "pistes qui chantent les lie entre elles."),
            fixes=[
                Fix("piece", tr("Une même pièce"), True, room,
                    tr("la même réverbération, légère, sur tout ce qui "
                       "n'est ni la batterie ni la basse : elles gardent le "
                       "grave net, le reste partage une pièce")),
                Fix("echo", tr("Un écho sur %s") % seen.label(echoed),
                    False, echo),
                Fix("tout", tr("La pièce et l'écho"), False,
                    _both(room, echo))],
            data={"point": "espace"})

    washed = [uid for uid in seen.order
              if seen.strip(uid).reverb > WASHED_SEND]
    if len(washed) >= WASHED_TRACKS:
        halved = {uid: round(seen.strip(uid).reverb / 2.0, 2)
                  for uid in seen.order if seen.strip(uid).reverb > 0.0}
        evidence = Evidence()
        evidence.blame(_HEARD, tr("%d pistes envoient plus de 60 %% à la "
                                  "réverbération : son retour dépasse le "
                                  "son direct") % len(washed))
        evidence.excuse(0.0, tr("une nappe, une ambiance peuvent vouloir "
                                "se noyer"))
        yield seen.make(
            "mix_espace", evidence,
            ident=_ident("mix_espace", None, "", "noye"),
            title=tr("Tout baigne dans la réverbération"),
            text=tr("%d pistes envoient beaucoup à la réverbération : les "
                    "attaques se noient, et le mélange recule.")
            % len(washed),
            fixes=[Fix("moins", tr("Moitié moins de réverbération"), True,
                       _strips("reverb", halved),
                       tr("la pièce reste la même ; les attaques "
                          "reviennent"))],
            data={"point": "espace"})


# --------------------------------------------------------------------------- #
# 5. La marge
# --------------------------------------------------------------------------- #

def _margin(seen: _Mix):
    peak = float(seen.measure.sum_peak)
    master = seen.mix.master
    gain = float(master.gain)
    if peak > PEAK_FULL:
        saturated = bool(master.machine) and peak > PEAK_SATURATED \
            and float(seen.measure.machine_peak) > _MACHINE_CLIPPED
        evidence = Evidence()
        if saturated:
            evidence.blame(_BROKEN, tr(
                "la crête du mélange est à %s dBFS, et encore à %s après la "
                "sortie du Deluge : elle a écrêté") % (
                _signed(peak), _signed(float(seen.measure.machine_peak))))
            title = tr("Le mélange sature la sortie du Deluge")
            text = tr("Sa crête passe la pleine échelle de %s dB : la "
                      "sortie du Deluge écrête, et tout le morceau se "
                      "salit.") % decimal(peak, 1)
        else:
            evidence.blame(_HEARD, tr("la crête du mélange est à %s dBFS")
                           % _signed(peak))
            title = tr("Le mélange n'a plus de marge")
            text = tr("Sa crête atteint %s dBFS, au-dessus de la pleine "
                      "échelle : le limiteur de la sortie travaille sans "
                      "cesse, et le morceau perd ses attaques.") \
                % _signed(peak)
        evidence.excuse(0.0, tr("le niveau du morceau se règle à l'étape "
                                "Masteriser, pas ici"))
        fixes = []
        for key, aim in (("marge3", _PEAK_AIM), ("marge6", _PEAK_ROOMY)):
            less = _half_up(peak - aim)
            fixes.append(Fix(
                key, tr("Baisser l'ensemble de %s dB") % decimal(less, 1),
                key == "marge3",
                _master("gain", max(mixer.GAIN_FLOOR, round(gain - less,
                                                            1))),
                tr("trois décibels de marge suffisent pour que rien "
                   "n'écrête ; le niveau final se règle à l'étape "
                   "Masteriser") if key == "marge3" else ""))
        yield seen.make(
            "mix_marge", evidence,
            ident=_ident("mix_marge", None, "",
                         "sature" if saturated else "plein"),
            title=title, text=text, fixes=fixes, data={"point": "marge"})
    elif mixer.FLOOR < peak < PEAK_LOW:
        evidence = Evidence()
        evidence.blame(_HEARD, tr("la crête du mélange est à %s dBFS")
                       % _signed(peak))
        evidence.excuse(0.0, tr("un mélange bas ne perd rien : il demande "
                                "seulement plus de niveau ensuite"))
        more = min(_half_down(_PEAK_ROOMY - peak), mixer.GAIN_MAX - gain)
        fixes = []
        if more > 0:
            fixes.append(Fix(
                "monter", tr("Monter l'ensemble de %s dB") % decimal(more,
                                                                     1),
                True, _master("gain", round(gain + more, 1)),
                tr("six décibels sous la pleine échelle : assez haut pour "
                   "bien régler la suite, assez bas pour que rien "
                   "n'écrête")))
        yield seen.make(
            "mix_marge", evidence,
            ident=_ident("mix_marge", None, "", "bas"),
            title=tr("Le mélange est très bas"),
            text=tr("Sa crête n'atteint que %s dBFS : il faudrait le "
                    "pousser de beaucoup à l'étape Masteriser, où le "
                    "moindre réglage pèserait lourd.") % _signed(peak),
            fixes=fixes, data={"point": "marge"})


# --------------------------------------------------------------------------- #
# Les points
# --------------------------------------------------------------------------- #

def _point(project, memory, key: str, title: str, findings) -> Point:
    """Le point ``key`` : à voir, avec le premier de ses constats que
    l'utilisateur n'a pas déclaré voulu ; réglé s'il n'en reste aucun."""
    accepted = set(getattr(project, "guide_ok", None) or ())
    for finding in findings:
        if finding is None or finding.ident in accepted:
            continue
        if memory is not None and finding.verdict in (ERROR, LISTEN) \
                and memory.weight(finding.kind) < 1.0:
            # Un détecteur souvent contredit le dit : c'est pour cela qu'il
            # doute moins.
            finding.excuses.append(memory.note(finding.kind))
        return Point(key, title, SEE, finding)
    return Point(key, title, OK)


_MIX_DETECTORS = (_levels, _place, _low_end, _space, _margin)


def mix_points(project, reading, measure, memory=None) -> list[Point]:
    """Les cinq points du mixage, d'après ``measure``
    (:func:`..mixanalysis.measure` de la section la plus pleine). Sans
    mesure — ou quand rien n'y sonne —, tous attendent.

    ``reading`` (:func:`.reading.read`) donne le rôle de chaque piste ;
    ``memory`` (:class:`.memory.Memory`) rabat les doutes d'un détecteur
    souvent contredit."""
    titles = [tr(_TITLES[key]) for key in MIX_POINTS]
    seen = _Mix(project, reading, measure, memory) \
        if measure is not None else None
    if seen is None or not seen.order:
        return [Point(key, title) for key, title in zip(MIX_POINTS, titles)]
    return [_point(project, memory, key, title, detector(seen))
            for key, title, detector in zip(MIX_POINTS, titles,
                                            _MIX_DETECTORS)]


# --------------------------------------------------------------------------- #
# Le mastering : la couleur, le niveau, les crêtes
# --------------------------------------------------------------------------- #

def spectrum_slope(spectrum) -> float | None:
    """La pente d'un spectre par tiers d'octave — ``(fréquences, dB)``,
    celui d'une :class:`..mixer.SongMeasure` —, en dB par décade, de 50 Hz
    à 10 kHz : 0 pour un bruit rose, négative quand l'aigu descend. ``None``
    quand il n'y a pas de quoi la lire."""
    try:
        freqs = np.asarray(spectrum[0], dtype=float)
        levels = np.asarray(spectrum[1], dtype=float)
    except (TypeError, ValueError, IndexError):
        return None
    if freqs.shape != levels.shape or freqs.ndim != 1:
        return None
    inside = (freqs >= SLOPE_BAND[0]) & (freqs <= SLOPE_BAND[1]) \
        & (levels > mixer.FLOOR + 1.0)
    if int(inside.sum()) < 8:
        return None
    return float(np.polyfit(np.log10(freqs[inside]), levels[inside], 1)[0])


def _tone_slope() -> float:
    """Ce que le ton de la sortie, à fond, fait pencher : 2,7 dB par
    décade."""
    bands = mixanalysis.BANDS
    return spectrum_slope((bands, mixdsp.response_db(mixdsp.tilt(1.0),
                                                     bands)))


def _habit(memory, kind: str) -> float:
    return float(memory.weight(kind)) if memory is not None else 1.0


def _fall(slope: float) -> str:
    """« descend de 8,1 dB », « monte de 1,2 dB » : une pente, en clair."""
    if slope < 0:
        return tr("descend de %s dB") % decimal(-slope, 1)
    return tr("monte de %s dB") % decimal(slope, 1)


def _colour(project, song, reference, memory):
    slope = spectrum_slope(song.spectrum)
    if slope is None:
        return
    target = spectrum_slope(reference.spectrum) \
        if reference is not None else None
    compared = target is not None
    if target is None:
        target = SLOPE_TARGET
    gap = slope - target
    if abs(gap) <= SLOPE_SLACK:
        return
    dull = gap < 0
    master = project.mix.master
    tone = min(1.0, max(-1.0, float(master.tone) - gap / _tone_slope()))
    tone = round(round(tone * 20.0) / 20.0, 2) + 0.0
    mine, theirs = _fall(slope), _fall(target)
    evidence = Evidence()
    evidence.blame(_HEARD, (
        tr("par décade, son spectre %s ; celui de votre référence %s")
        if compared
        else tr("par décade, son spectre %s ; celui d'un morceau équilibré "
                "%s")) % (mine, theirs))
    evidence.excuse(0.0, tr("un genre a sa couleur : le lo-fi est sourd, "
                            "la trance brillante"))
    if dull:
        title = tr("Le morceau sonne sourd")
        text = (tr("À côté de votre référence, l'aigu manque : d'une "
                   "fréquence à dix fois plus haut, son spectre %s — celui "
                   "de la référence %s.") if compared
                else tr("L'aigu manque : d'une fréquence à dix fois plus "
                        "haut, son spectre %s — celui d'un morceau "
                        "équilibré %s.")) % (mine, theirs)
    else:
        title = tr("Le morceau sonne brillant")
        text = (tr("À côté de votre référence, l'aigu domine : d'une "
                   "fréquence à dix fois plus haut, son spectre %s — celui "
                   "de la référence %s.") if compared
                else tr("L'aigu domine : d'une fréquence à dix fois plus "
                        "haut, son spectre %s — celui d'un morceau "
                        "équilibré %s.")) % (mine, theirs)
    fixes = []
    if abs(tone - float(master.tone)) >= 0.05:
        fixes.append(Fix(
            "ton", tr("Un ton plus brillant") if dull
            else tr("Un ton plus sombre"), True, _master("tone", tone),
            tr("le ton de la sortie fait pencher tout le morceau d'un seul "
               "geste, de trois décibels au plus : assez pour une couleur, "
               "pas pour refaire un mixage")))
    else:
        text += " " + tr("Le ton de la sortie est déjà à fond : le reste se "
                         "règle au mixage, avec l'égaliseur des pistes.")
    yield _make(
        "master_couleur", evidence, _habit(memory, "master_couleur"),
        ident=_ident("master_couleur", None, "",
                     "sourd" if dull else "brillant"),
        title=title, text=text, fixes=fixes, data={"point": "couleur"})


def _level(project, song, drive, memory):
    master = project.mix.master
    target = mixer.TARGETS.get(master.target)
    if target is None:
        return                  # « libre » ne vise rien
    gap = float(target) - float(song.integrated)
    if abs(gap) <= LEVEL_SLACK_LU:
        return
    quiet = gap > 0
    if quiet and float(song.limiter) >= _LIMITER_BUSY:
        return                  # le pousser davantage l'écraserait
    current = float(master.drive)
    wanted = float(drive) if drive is not None \
        else round((current + gap) * 2.0) / 2.0
    wanted = min(mixer.DRIVE_MAX, max(mixer.DRIVE_MIN, wanted)) + 0.0
    measured, aimed = decimal(song.integrated, 1), decimal(target, 0)
    evidence = Evidence()
    evidence.blame(_HEARD, tr("le morceau entier mesure %s LUFS ; sa "
                              "destination en vise %s") % (measured, aimed))
    evidence.excuse(0.0, tr("la cible est celle de la destination choisie : "
                            "une autre destination, un autre niveau"))
    text = (tr("Il mesure %s LUFS ; sa destination en vise %s. Plus bas "
               "que les autres morceaux, il paraîtra faible à côté d'eux.")
            if quiet
            else tr("Il mesure %s LUFS ; sa destination en vise %s. Plus "
                    "fort, il y serait baissé d'office : autant garder ses "
                    "crêtes.")) % (measured, aimed)
    fixes = []
    if abs(wanted - current) >= 0.05:
        fixes.append(Fix(
            "atteindre", tr("Atteindre %s LUFS") % aimed, True,
            _master("drive", wanted),
            tr("le niveau se pousse dans le limiteur de la sortie : c'est "
               "lui qui tient les crêtes sous le plafond")))
    else:
        evidence.blame(0.0, tr("le niveau poussé est déjà en butée"))
        text += " " + (
            tr("Le niveau poussé est déjà en butée : c'est le mélange qui "
               "est bas — sa marge se remonte à l'étape Mixer.") if quiet
            else tr("Le niveau poussé est déjà en butée : c'est le mélange "
                    "qui est fort — sa marge se baisse à l'étape Mixer."))
    yield _make(
        "master_niveau", evidence, _habit(memory, "master_niveau"),
        ident=_ident("master_niveau", None, "", "bas" if quiet else "haut"),
        title=tr("Le morceau est sous son niveau") if quiet
        else tr("Le morceau dépasse son niveau"),
        text=text, fixes=fixes, data={"point": "niveau"})


def _peaks(project, song, memory):
    held = float(song.limiter)
    if held <= LIMITER_MAX:
        return
    master = project.mix.master
    current = float(master.drive)
    evidence = Evidence()
    evidence.blame(_HEARD, tr("le limiteur retient %s dB en moyenne ; "
                              "au-delà de %d, les attaques s'aplatissent")
                   % (decimal(held, 1), LIMITER_MAX))
    if float(song.lra) < _SHORT_RANGE:
        evidence.blame(0.0, tr("le niveau ne respire presque plus : %s LU "
                               "de plage") % decimal(song.lra, 1))
    evidence.excuse(0.0, tr("un morceau de club se veut dense : c'est le "
                            "prix de son niveau"))
    fixes = []
    if current > mixer.DRIVE_MIN:
        less = _half_up(held - _LIMITER_AIM)
        fixes.append(Fix(
            "moins", tr("Pousser %s dB de moins") % decimal(less, 1), True,
            _master("drive", max(mixer.DRIVE_MIN, round(current - less, 1))),
            tr("le limiteur ne retient plus alors que deux ou trois "
               "décibels : il tient les crêtes sans aplatir le morceau")))
    # Une destination moins forte : la plus proche sous la sienne.
    target = mixer.TARGETS.get(master.target)
    softer = max(((value, key) for key, value in mixer.TARGETS.items()
                  if value is not None and target is not None
                  and value < target), default=None)
    if softer is not None:
        value, key = softer
        fixes.append(Fix(
            "destination", tr("Viser %s LUFS") % decimal(value, 0),
            not fixes,
            _both(_master("target", key),
                  _master("drive", max(mixer.DRIVE_MIN, round(
                      current - (float(target) - value), 1)))),
            ""))
    yield _make(
        "master_cretes", evidence, _habit(memory, "master_cretes"),
        ident=_ident("master_cretes", None, "", "ecrase"),
        title=tr("Le limiteur écrase le morceau"),
        text=tr("Il retient %s dB en moyenne : à ce point les attaques "
                "s'aplatissent, et le morceau fatigue. Le pousser moins, ou "
                "viser une destination moins forte, lui rend son relief.")
        % decimal(held, 1),
        fixes=fixes, data={"point": "cretes"})


def master_points(project, song, reference=None, memory=None, drive=None
                  ) -> list[Point]:
    """Les trois points du mastering, d'après ``song`` — la mesure du
    morceau entier (:func:`..mixer.measure_song`). Sans mesure — ou quand
    rien n'y sonne —, tous attendent.

    ``reference`` : la mesure du morceau de référence, s'il y en a un —
    c'est à sa couleur que le morceau se compare. ``drive`` : le niveau à
    pousser pour atteindre la cible, s'il a été calculé
    (:func:`..mixer.reach_target`) : c'est lui que le point « niveau »
    propose, plutôt que son estimation. ``memory`` : comme
    :func:`mix_points`."""
    titles = [tr(_TITLES[key]) for key in MASTER_POINTS]
    if song is None or not math.isfinite(float(song.integrated)):
        return [Point(key, title)
                for key, title in zip(MASTER_POINTS, titles)]
    found = (_colour(project, song, reference, memory),
             _level(project, song, drive, memory),
             _peaks(project, song, memory))
    return [_point(project, memory, key, title, findings)
            for key, title, findings in zip(MASTER_POINTS, titles, found)]


def sound_wets(project) -> dict[int, float]:
    """Ce que le son de chaque piste envoie déjà à la réverbération du
    Deluge, de 0 à 1 : l'amplitude de l'envoi rapportée à son maximum. Il
    suit la loi du volume de la machine — le cran 25 envoie le quart du
    cran 50, le cran 7 presque rien (0,02). Pour un kit, la plus mouillée
    de ses rangées ; pour une piste sans son à elle, rien.

    C'est ce que :func:`..mixanalysis.measure` attend pour ``wet``."""
    from ..fixedpoint import to_unit

    out: dict[int, float] = {}
    for track in project.tracks:
        sounds = []
        if track.kind == "synth" and track.preset is not None:
            sounds = [track.preset.sound]
        elif track.kind == "kit" and track.kit is not None:
            sounds = [row.sound for row in track.kit.rows]
        amount = max((to_unit(int(sound.param("reverbAmount")))
                      for sound in sounds), default=0.0)
        out[track.uid] = float(amount) ** 2
    return out
