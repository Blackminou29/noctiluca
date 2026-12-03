# -*- coding: utf-8 -*-
"""L'assistant du master du fichier (chantier 4, partie D).

Il lit **l'entrée de la chaîne** (:class:`.mixer.InputMeasure`) — ce que la
sortie choisie donne avant le master du fichier ; le proposer d'après ce qui
en sort le ferait courir après ses propres réglages — et propose chaque
module de :class:`.mixer.AudioMaster`, dans l'ordre où le son les traverse :

1. **nettoyer** — le continu et l'infra-grave appellent le passe-haut, un
   grave en stéréo le grave en mono ;
2. **égaliser** — un spectre qui penche loin d'un morceau équilibré (ou de
   la référence) : deux plateaux le redressent ; une bosse du bas-médium :
   la cloche en retire la moitié ;
3. **la dynamique** — une bande qui varie bien plus que les autres : son
   compresseur la tient ;
4. **la chaleur** — un goût, que la force « appuyée » seule propose ;
5. **la largeur** — un morceau presque mono s'ouvre un peu, une gauche et
   une droite sans rien de commun se rapprochent ;
6. **le niveau** — la destination, par le limiteur.

:func:`advise` dit, pour chaque module, ce qui est mesuré, ce qu'il propose
et pourquoi : « ok » quand rien n'est à faire ou que c'est déjà réglé,
« voir » sinon, « attente » sans mesure. :func:`propose` remplit toute la
chaîne d'un coup, à trois forces : léger, équilibré, appuyé — une correction
à moitié, entière, une fois et demie, dans ses bornes ; nettoyer et le
niveau ne dépendent pas de la force.

Les seuils ont été posés sur ses morceaux, mesurés le 2 décembre 2026.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

import numpy as np

from ..i18n import N_, decimal, tr
from . import mixdsp, mixer

__all__ = ["STRENGTHS", "ModuleAdvice", "advise", "propose",
           "spectrum_slope", "target_slope", "SLOPE_TARGET", "SLOPE_SLACK",
           "SLOPE_BAND", "LEVEL_SLACK_LU", "LIMITER_BUSY", "BAND_NAMES",
           "DYN_FIELDS"]

#: Les trois forces d'une proposition.
STRENGTHS: tuple[str, ...] = ("leger", "equilibre", "appuye")
#: Ce que chaque force fait d'une correction.
_SCALE = {"leger": 0.5, "equilibre": 1.0, "appuye": 1.5}
#: La colle et la chaleur ne corrigent rien : chaque force a les siennes.
GLUE = {"leger": 0.0, "equilibre": 0.2, "appuye": 0.4}
WARMTH = {"leger": 0.0, "equilibre": 0.0, "appuye": 0.25}

# 1. Nettoyer.
#: Le continu et l'infra-grave, en pour-cent de l'énergie, au-delà desquels
#: le passe-haut se propose (son brouillon : 14 % ; un morceau sur dix
#: dépasse 1,5 %).
DIRT_SHARE = 1.0
CLEAN_HPF = 25.0
#: La part du côté dans le grave, en pour-cent, au-delà de laquelle le
#: grave se met en mono (un morceau sur dix dépasse 15 %).
LOW_SIDE_SHARE = 10.0
MONO_BELOW = 120.0

# 2. Égaliser.
#: La pente visée, en dB par décade de 50 Hz à 10 kHz, et sa tolérance :
#: celles du guide depuis le chantier 2 (ses morceaux longs : −6,3 en
#: médiane).
SLOPE_TARGET = -5.0
SLOPE_SLACK = 3.0
SLOPE_BAND = (50.0, 10000.0)
#: Le gain des deux plateaux, au plus, en dB — et « appuyé ».
EQ_LIMIT = 4.0
EQ_LIMIT_PUSHED = 6.0
#: Le bas-médium, où une bosse de plus de 3 dB au-dessus de la droite du
#: spectre épaissit le morceau.
LOWMID_BAND = (200.0, 500.0)
LOWMID_BUMP = 3.0
#: Ce qu'une bosse peut garder de plus que la proposition n'en laisse, en
#: dB, quand l'égaliseur est réglé à la main.
BUMP_MARGIN = 0.3

# 3. La dynamique.
#: L'écart de plage (dB, sur 400 ms) d'une bande au-dessus des deux autres
#: qui appelle son compresseur ; l'écart qui l'ouvre en grand.
RANGE_GAP = 6.0
RANGE_SPAN = 12.0

# 5. La largeur.
#: Sous 0,5 % de côté au-dessus du grave, le morceau est mono : rien à
#: ouvrir ; sous 4 %, il s'ouvre (1,15). Une corrélation sous 0,3 : il se
#: resserre (0,9).
MONO_SIDE = 0.5
NARROW_SIDE = 4.0
WIDEN = 1.15
LOOSE_CORR = 0.3
NARROW = 0.9
WIDTH_RANGE = (0.5, 1.5)

# 6. Le niveau.
CEILING = -1.0
LEVEL_SLACK_LU = 1.0
#: Ce que le limiteur retient déjà, en dB, au-delà de quoi un morceau sous
#: sa cible ne se pousse plus : il s'écraserait — c'est aux crêtes de parler
#: (le guide, :mod:`.guide.mixing`).
LIMITER_BUSY = 1.5

#: Les trois bandes de la dynamique, et leurs boutons.
BAND_NAMES = (N_("le grave"), N_("le médium"), N_("l'aigu"))
DYN_FIELDS = ("dyn_low", "dyn_mid", "dyn_high")


@dataclass
class ModuleAdvice:
    """Ce que l'assistant dit d'un module : ``state`` — ``"ok"`` (rien à
    faire, ou c'est réglé), ``"voir"``, ``"attente"`` (pas de mesure) ;
    ``measured``, ce qui est mesuré, en clair ; ``proposal``, les réglages
    qu'il propose (``{}`` : rien) ; ``why``, pourquoi."""

    module: str
    state: str = "attente"
    measured: str = ""
    proposal: dict = field(default_factory=dict)
    why: str = ""


# --------------------------------------------------------------------------- #
# La pente d'un spectre
# --------------------------------------------------------------------------- #

def _inside(spectrum) -> tuple[np.ndarray, np.ndarray] | None:
    """Les bandes d'un spectre ``(fréquences, dB)`` où la pente se lit — de
    50 Hz à 10 kHz, là où quelque chose sonne —, ou ``None``."""
    try:
        freqs = np.asarray(spectrum[0], dtype=float)
        levels = np.asarray(spectrum[1], dtype=float)
    except (TypeError, ValueError, IndexError):
        return None
    if freqs.shape != levels.shape or freqs.ndim != 1:
        return None
    keep = (freqs >= SLOPE_BAND[0]) & (freqs <= SLOPE_BAND[1]) \
        & (levels > mixer.FLOOR + 1.0) & np.isfinite(levels)
    if int(keep.sum()) < 8:
        return None
    return freqs[keep], levels[keep]


def spectrum_slope(spectrum) -> float | None:
    """La pente d'un spectre par tiers d'octave — ``(fréquences, dB)``,
    celui d'une :class:`.mixer.SongMeasure` —, en dB par décade, de 50 Hz
    à 10 kHz : 0 pour un bruit rose, négative quand l'aigu descend. ``None``
    quand il n'y a pas de quoi la lire."""
    inside = _inside(spectrum)
    if inside is None:
        return None
    return float(np.polyfit(np.log10(inside[0]), inside[1], 1)[0])


def _eq_coefs(audio: mixer.AudioMaster, low: float, lowmid: float,
              high: float, lowmid_hz: float) -> np.ndarray:
    return mixdsp.eq4(low, lowmid, audio.eq_highmid, high, audio.eq_low_hz,
                      lowmid_hz, audio.eq_highmid_hz, audio.eq_high_hz,
                      audio.eq_lowmid_q, audio.eq_highmid_q)


def _shaped(spectrum, coefs) -> tuple:
    """Le spectre passé par l'égaliseur ``coefs``, d'après sa réponse."""
    freqs = np.asarray(spectrum[0], dtype=float)
    return freqs, np.asarray(spectrum[1], dtype=float) \
        + mixdsp.response_db(coefs, freqs)


def _bump(spectrum) -> tuple[float, float] | None:
    """La bosse du bas-médium : ``(dB au-dessus de la droite, fréquence)``
    du tiers d'octave le plus haut entre 200 et 500 Hz — s'il dépasse la
    droite de plus de 3 dB."""
    inside = _inside(spectrum)
    if inside is None:
        return None
    freqs, levels = inside
    logs = np.log10(freqs)
    slope, offset = np.polyfit(logs, levels, 1)
    zone = (freqs >= LOWMID_BAND[0]) & (freqs <= LOWMID_BAND[1])
    if not zone.any():
        return None
    above = levels[zone] - (slope * logs[zone] + offset)
    rank = int(np.argmax(above))
    if float(above[rank]) <= LOWMID_BUMP:
        return None
    return float(above[rank]), float(freqs[zone][rank])


def _tilt(spectrum, audio: mixer.AudioMaster, aim: float, limit: float,
          lowmid: float, lowmid_hz: float) -> float:
    """Le gain ``g`` des deux plateaux — le grave à −g, l'aigu à +g — qui
    porte la pente du spectre à ``aim``, borné à ``limit`` : cherché par
    dichotomie sur la réponse calculée (la pente croît avec ``g``)."""
    def slope(gain: float) -> float:
        return spectrum_slope(_shaped(spectrum, _eq_coefs(
            audio, -gain, lowmid, gain, lowmid_hz))) or 0.0

    if slope(limit) <= aim:
        return limit
    if slope(-limit) >= aim:
        return -limit
    low, high = -limit, limit
    for _ in range(40):
        middle = (low + high) / 2.0
        if slope(middle) < aim:
            low = middle
        else:
            high = middle
    return (low + high) / 2.0


# --------------------------------------------------------------------------- #
# Chaque module
# --------------------------------------------------------------------------- #

def _signed(value: float) -> str:
    return ("+" if value > 0 else "") + decimal(value, 1)


def _clean(seen: mixer.InputMeasure, audio: mixer.AudioMaster
           ) -> ModuleAdvice:
    dirt = float(seen.dc) + float(seen.infra)
    measured = tr("continu et infra-grave : %s %% de l'énergie ; côté du "
                  "grave : %s %%") % (decimal(dirt, 1),
                                      decimal(seen.low_side, 0))
    proposal, why = {}, []
    if dirt > DIRT_SHARE:
        proposal["clean_hpf"] = CLEAN_HPF
        why.append(tr("le continu et l'infra-grave ne s'entendent pas mais "
                      "occupent la marge : le limiteur les retiendrait à la "
                      "place de la musique"))
    if float(seen.low_side) > LOW_SIDE_SHARE:
        proposal["mono_below"] = MONO_BELOW
        why.append(tr("un grave en stéréo s'affaiblit en mono et fait boiter "
                      "les enceintes : sous 120 Hz, le centre suffit"))
    if not proposal:
        return ModuleAdvice("clean", "ok", measured, {},
                            tr("rien à retirer : ni continu, ni grave en "
                               "stéréo"))
    done = all(float(getattr(audio, key)) >= value
               for key, value in proposal.items())
    return ModuleAdvice("clean", "ok" if done else "voir", measured, proposal,
                        " ; ".join(why))


def target_slope(reference) -> tuple[float, bool]:
    """La pente visée — celle de la référence, si elle se lit — et si c'est
    elle."""
    theirs = spectrum_slope(reference.spectrum) \
        if reference is not None else None
    if theirs is None:
        return SLOPE_TARGET, False
    return theirs, True


def _eq(seen: mixer.InputMeasure, audio: mixer.AudioMaster, reference,
        part: float = 1.0, bell: float = 1.0, limit: float = EQ_LIMIT
        ) -> ModuleAdvice:
    spectrum = seen.spectrum
    slope = spectrum_slope(spectrum)
    target, compared = target_slope(reference)
    if slope is None:
        return ModuleAdvice("eq", "ok", tr("pas assez de son pour lire sa "
                                           "couleur"), {},
                            tr("rien à corriger : le spectre ne se lit pas"))
    measured = (tr("pente : %s dB par décade ; celle de la référence : %s")
                if compared else
                tr("pente : %s dB par décade ; celle d'un morceau équilibré "
                   ": %s")) % (_signed(slope), _signed(target))
    proposal, why = {}, []
    bump = _bump(spectrum)
    lowmid, lowmid_hz = 0.0, float(audio.eq_lowmid_hz)
    if bump is not None:
        lowmid = max(-limit, -bump[0] / 2.0 * bell)
        lowmid_hz = bump[1]
        proposal["eq_lowmid"] = round(lowmid, 1) + 0.0
        proposal["eq_lowmid_hz"] = round(lowmid_hz)
        why.append(tr("le bas-médium s'épaissit vers %d Hz, %s dB au-dessus "
                      "du reste : la cloche en retire la moitié")
                   % (round(lowmid_hz), decimal(bump[0], 1)))
    gain = 0.0
    if abs(slope - target) > SLOPE_SLACK:
        aim = slope + (target - slope) * part
        gain = round(_tilt(spectrum, audio, aim, limit, lowmid, lowmid_hz), 1)
        proposal["eq_low"], proposal["eq_high"] = -gain + 0.0, gain + 0.0
        if slope < target:
            why.append(tr("l'aigu manque à côté de votre référence : deux "
                          "plateaux, l'aigu monte, le grave descend, "
                          "redressent tout le spectre") if compared
                       else tr("l'aigu manque : deux plateaux, l'aigu monte, "
                               "le grave descend, redressent tout le "
                               "spectre"))
        else:
            why.append(tr("l'aigu domine à côté de votre référence : deux "
                          "plateaux, l'aigu descend, le grave monte, "
                          "redressent tout le spectre") if compared
                       else tr("l'aigu domine : deux plateaux, l'aigu "
                               "descend, le grave monte, redressent tout le "
                               "spectre"))
    if not proposal:
        return ModuleAdvice("eq", "ok", measured, {},
                            tr("rien à corriger : la couleur est dans la "
                               "tolérance"))
    # Réglé si l'égaliseur d'aujourd'hui redresse la pente et tient la
    # bosse au moins aussi bien que la proposition : la cloche, large, en
    # retire moins que son gain — ce qui reste peut passer encore trois
    # décibels (trouvé au banc).
    current = _shaped(spectrum, _eq_coefs(audio, audio.eq_low,
                                          audio.eq_lowmid, audio.eq_high,
                                          audio.eq_lowmid_hz))
    now = spectrum_slope(current)
    left = _bump(current)
    if left is not None and bump is not None:
        kept = _bump(_shaped(spectrum, _eq_coefs(audio, -gain, lowmid, gain,
                                                 lowmid_hz)))
        held = kept is not None and left[0] <= kept[0] + BUMP_MARGIN
    else:
        held = left is None
    done = now is not None and abs(now - target) <= SLOPE_SLACK and held
    return ModuleAdvice("eq", "ok" if done else "voir", measured, proposal,
                        " ; ".join(why))


def _dyn(seen: mixer.InputMeasure, audio: mixer.AudioMaster,
         scale: float = 1.0) -> ModuleAdvice:
    ranges = [float(value) for value in seen.ranges]
    measured = tr("plage sur 400 ms : grave %s dB, médium %s dB, aigu %s dB") \
        % tuple(decimal(value, 0) for value in ranges)
    proposal, why = {}, []
    for rank, value in enumerate(ranges):
        others = max(ranges[:rank] + ranges[rank + 1:])
        excess = value - others
        if excess > RANGE_GAP:
            knob = min(1.0, excess / RANGE_SPAN * scale)
            proposal[DYN_FIELDS[rank]] = round(knob, 2)
            why.append(tr("%s varie de %s dB de plus que le reste : son "
                          "compresseur le tient sans toucher aux autres "
                          "bandes") % (tr(BAND_NAMES[rank]),
                                       decimal(excess, 0)))
    if not proposal:
        return ModuleAdvice("dyn", "ok", measured, {},
                            tr("rien à tenir : les trois bandes varient "
                               "autant"))
    done = all(float(getattr(audio, key)) >= value / 2.0
               for key, value in proposal.items())
    return ModuleAdvice("dyn", "ok" if done else "voir", measured, proposal,
                        " ; ".join(why))


def _warmth() -> ModuleAdvice:
    return ModuleAdvice("warmth", "ok",
                        tr("une question de goût : rien ne se mesure"), {},
                        tr("la chaleur ne corrige rien ; la proposition "
                           "appuyée en met un peu"))


def _width(seen: mixer.InputMeasure, audio: mixer.AudioMaster
           ) -> ModuleAdvice:
    side, corr = float(seen.side), float(seen.corr)
    measured = tr("côté au-dessus de 120 Hz : %s %% ; corrélation %s") \
        % (decimal(side, 1), decimal(corr, 2))
    if side < MONO_SIDE:
        return ModuleAdvice("width", "ok", measured, {},
                            tr("le morceau est mono : il n'y a pas de "
                               "largeur à ouvrir"))
    if side < NARROW_SIDE:
        done = float(audio.width) >= 1.0 + (WIDEN - 1.0) / 2.0
        return ModuleAdvice(
            "width", "ok" if done else "voir", measured, {"width": WIDEN},
            tr("le morceau est presque mono au-dessus du grave : un peu de "
               "largeur l'ouvre, le grave reste au centre"))
    if corr < LOOSE_CORR:
        done = float(audio.width) <= 1.0 - (1.0 - NARROW) / 2.0
        return ModuleAdvice(
            "width", "ok" if done else "voir", measured, {"width": NARROW},
            tr("la gauche et la droite ont peu en commun : en mono, des sons "
               "s'annuleraient — un peu moins de largeur les rapproche"))
    return ModuleAdvice("width", "ok", measured, {},
                        tr("rien à changer : la largeur est ordinaire"))


def _wanted_drive(song: mixer.SongMeasure, master: mixer.Master, drive
                  ) -> float | None:
    """Le niveau à pousser pour la destination : ``drive`` s'il est donné
    (:func:`.mixer.reach_target`), sinon l'estimation d'un décibel pour un
    décibel, au demi-décibel ; ``None`` pour une destination libre."""
    target = mixer.TARGETS.get(master.target)
    if target is None:
        return None
    if drive is not None:
        wanted = float(drive)
    else:
        gap = float(target) - float(song.integrated)
        wanted = round((float(master.audio.drive) + gap) * 2.0) / 2.0
    return min(mixer.DRIVE_MAX, max(mixer.DRIVE_MIN, wanted)) + 0.0


def _level(song: mixer.SongMeasure, master: mixer.Master, drive
           ) -> ModuleAdvice:
    target = mixer.TARGETS.get(master.target)
    measured_level = decimal(song.integrated, 1)
    if target is None:
        return ModuleAdvice("level", "ok",
                            tr("%s LUFS ; destination libre") % measured_level,
                            {}, tr("une destination libre ne vise aucun "
                                   "niveau"))
    measured = tr("%s LUFS ; la destination en vise %s") \
        % (measured_level, decimal(target, 0))
    gap = float(target) - float(song.integrated)
    if abs(gap) <= LEVEL_SLACK_LU:
        return ModuleAdvice("level", "ok", measured, {},
                            tr("le morceau est à son niveau"))
    if gap > 0 and float(song.limiter) >= LIMITER_BUSY:
        return ModuleAdvice("level", "ok", measured, {},
                            tr("le limiteur retient déjà : le pousser "
                               "davantage écraserait le morceau"))
    return ModuleAdvice(
        "level", "voir", measured,
        {"drive": _wanted_drive(song, master, drive), "ceiling": CEILING},
        tr("le niveau se pousse dans le limiteur, qui tient les crêtes sous "
           "le plafond"))


# --------------------------------------------------------------------------- #
# Les deux entrées
# --------------------------------------------------------------------------- #

def _measured(song) -> mixer.InputMeasure | None:
    """L'entrée de la chaîne, si le morceau a de quoi être lu."""
    if song is None or getattr(song, "input", None) is None:
        return None
    seen = song.input
    if not (math.isfinite(float(seen.integrated))
            and math.isfinite(float(song.integrated))):
        return None
    return seen


def advise(measure, master: mixer.Master, reference=None,
           drive: float | None = None) -> dict[str, ModuleAdvice]:
    """Ce que l'assistant dit de chaque module de :data:`.mixer.MODULES`,
    dans l'ordre, d'après ``measure`` (:func:`.mixer.measure_song`) :
    l'entrée de la chaîne pour les cinq premiers, la sortie pour le niveau.
    ``reference`` : la mesure du morceau de référence, s'il y en a un — sa
    couleur devient la cible ; ``drive`` : le niveau à pousser, s'il a été
    calculé (:func:`.mixer.reach_target`). Sans mesure, tout attend."""
    seen = _measured(measure)
    if seen is None:
        return {key: ModuleAdvice(key) for key in mixer.MODULES}
    audio = master.audio
    return {"clean": _clean(seen, audio),
            "eq": _eq(seen, audio, reference),
            "dyn": _dyn(seen, audio),
            "warmth": _warmth(),
            "width": _width(seen, audio),
            "level": _level(measure, master, drive)}


def propose(measure, master: mixer.Master, strength: str = "equilibre",
            reference=None, drive: float | None = None) -> mixer.AudioMaster:
    """Toute la chaîne proposée, à la force ``strength``
    (:data:`STRENGTHS`) : les corrections que :func:`advise` trouve — à
    moitié, entières ou une fois et demie, dans leurs bornes (l'égaliseur
    ramène la pente sans la dépasser, ±4 dB, ±6 « appuyé ») —, la colle et
    la chaleur de la force, le niveau de la destination. Les fréquences de
    l'égaliseur et les coupures de la dynamique restent celles choisies.
    Sans mesure, la chaîne d'aujourd'hui, telle quelle."""
    if strength not in STRENGTHS:
        raise ValueError(strength)
    audio = master.audio
    seen = _measured(measure)
    if seen is None:
        return copy.deepcopy(audio)
    scale = _SCALE[strength]
    out = copy.deepcopy(audio)
    for key in ("clean_hpf", "mono_below", "eq_low", "eq_lowmid",
                "eq_highmid", "eq_high", "dyn_low", "dyn_mid", "dyn_high"):
        setattr(out, key, 0.0)
    out.width = 1.0
    out.ceiling = CEILING
    for key, value in _clean(seen, audio).proposal.items():
        setattr(out, key, float(value))
    # Les plateaux se cherchent sur la chaîne proposée — le haut-médium
    # d'aujourd'hui, remis à zéro, n'y compte pas.
    eq = _eq(seen, out, reference, part=min(scale, 1.0), bell=scale,
             limit=EQ_LIMIT_PUSHED if strength == "appuye" else EQ_LIMIT)
    for key, value in eq.proposal.items():
        setattr(out, key, float(value))
    for key, value in _dyn(seen, audio, scale).proposal.items():
        setattr(out, key, float(value))
    out.glue = GLUE[strength]
    out.warmth = WARMTH[strength]
    wide = _width(seen, audio).proposal.get("width")
    if wide is not None:
        out.width = round(min(WIDTH_RANGE[1], max(
            WIDTH_RANGE[0], 1.0 + (float(wide) - 1.0) * scale)), 3)
    wanted = _wanted_drive(measure, master, drive)
    level = _level(measure, master, drive)
    if wanted is not None and level.state == "voir":
        out.drive = wanted
    return out
