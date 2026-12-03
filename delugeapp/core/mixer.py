# -*- coding: utf-8 -*-
"""Le moteur de mixage du studio : des pistes déjà calculées, une console,
un son.

Calculer le son d'une piste prend du temps (:mod:`.render` refait les
calculs du firmware) ; **mélanger** des pistes déjà calculées n'en prend
presque pas. Le moteur fait donc cela, et seulement cela : chaque piste
passe par sa tranche — passe-haut, égaliseur, compresseur, pompe, niveau,
gauche-droite —, deux envois nourrissent une réverbération et un écho, et la
somme traverse la sortie : la marge, la sortie du Deluge, le ton, la colle,
la largeur, le limiteur.

::

    piste i ─ tranche i ─┬──────────────────────────┐
                         ├─ envoi ─ réverbération ──┤
                         └─ envoi ─ écho ───────────┤
                                                    ▼
          marge → [sortie du Deluge] → ton → colle → largeur → limiteur

Il calcule **par tranches** de :data:`Engine.BLOCK` échantillons, en avance
sur la lecture : :meth:`Engine.read` rend la suite du son à qui la demande —
le lecteur, pendant l'écoute, ou :func:`bounce`, qui les enchaîne d'un seul
tenant pour l'export. Le son est le même dans les deux cas, à l'échantillon
près ; un réglage qui change glisse sur une tranche au lieu de sauter.

Une piste est un tableau ``(n, 2)`` de ``float32`` — en mémoire, ou dans un
fichier lu par tranches (``numpy.memmap``) pour un morceau entier. 1,0 est
la pleine échelle de la sortie de la machine.

Module sans Qt.
"""

from __future__ import annotations

import copy
import math
import threading
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from ..i18n import tr
from . import dsp, loudness, mixdsp, songmaster

__all__ = ["SR", "TARGETS", "DelugeStrip", "Strip", "Space", "DelugeMaster",
           "AudioMaster", "MODULES", "Master", "Mix", "Meters",
           "LISTEN_MODES", "CHECKS", "BAND_OFFSETS_DB",
           "Engine", "bounce", "live", "prepare", "reference_level", "fold",
           "pan_gains",
           "InputMeasure", "SongMeasure", "measure_song", "master_song",
           "reach_target", "reference_measure",
           "DC_HZ", "INFRA_HZ", "LOW_HZ", "INPUT_SPLIT",
           "GAIN_FLOOR", "GAIN_MAX", "DUCK_DB", "DRIVE_MIN", "DRIVE_MAX"]

SR = mixdsp.SR

#: Les destinations d'un morceau fini, et le niveau intégré que chacune
#: vise, en LUFS : l'écoute en ligne (les plateformes ramènent tout à −14),
#: le club, un mastering qui garde sa dynamique ; « libre » ne vise rien.
TARGETS: dict[str, float | None] = {
    "streaming": -14.0, "club": -9.0, "dynamique": -18.0, "libre": None}

#: La course du niveau d'une tranche, en dB : tout en bas, le silence.
GAIN_FLOOR, GAIN_MAX = -60.0, 12.0
#: Ce que la pompe du studio d'avant retirait au plus, bouton à fond : de
#: quoi convertir un brouillon d'alors (:func:`.atelier._convert_mix`).
DUCK_DB = 12.0
#: La course du niveau poussé dans le limiteur (``Master.drive``), en dB.
DRIVE_MIN, DRIVE_MAX = -12.0, 18.0
#: Ce qu'un vumètre lit quand rien ne sonne.
FLOOR = -120.0


class _OnlyFields:
    """Des réglages qui n'ont que leurs champs : en poser un autre — un
    réglage du studio d'avant le chantier 4, une faute de frappe — lève une
    erreur au lieu de ne rien faire. Relire un brouillon ou copier passent
    par ``__dict__`` : ce qu'une version d'avant y portait se relit encore,
    pour être converti (:func:`.atelier._convert_mix`)."""

    __slots__ = ()

    def __setattr__(self, name: str, value) -> None:
        if name not in type(self).__dataclass_fields__:
            raise AttributeError("%s.%s" % (type(self).__name__, name))
        object.__setattr__(self, name, value)


@dataclass
class DelugeStrip(_OnlyFields):
    """Ce que la tranche veut des réglages de l'instrument **sur la
    machine**, au cran du Deluge. ``None`` : « tel que le son le porte » —
    rien n'est touché. :mod:`.strip` pose ces valeurs sur une copie du son
    ou du kit, pour l'écoute comme pour l'écriture."""

    hpf: "int | None" = None        # coupure du passe-haut, 0 à 50
    bass: "int | None" = None       # grave de l'égaliseur, −25 à +25
    treble: "int | None" = None     # aigu de l'égaliseur, −25 à +25
    comp: "int | None" = None       # seuil du compresseur, 0 (éteint) à 50
    duck: "int | None" = None       # pompe (sidechain), 0 à 50
    reverb: "int | None" = None     # envoi vers la réverbération, 0 à 50
    echo: "int | None" = None       # quantité d'écho, 0 à 50
    # -- niveau avancé ----------------------------------------------------- #
    bass_freq: "int | None" = None      # −25 à +25
    treble_freq: "int | None" = None    # −25 à +25
    comp_ratio: "int | None" = None     # bouton de la machine, 0 à 127
    comp_attack: "int | None" = None    # 0 à 127
    comp_release: "int | None" = None   # 0 à 127
    echo_time: "int | None" = None      # calage de l'écho (1 à 9)

    def neutral(self) -> bool:
        """Rien n'est voulu : le son reste tel qu'il est."""
        return all(value is None for value in vars(self).values())


@dataclass
class Strip(_OnlyFields):
    """La tranche d'une piste. Tout au neutre : le son passe tel quel."""

    gain: float = 0.0           # dB, de −60 (silence) à +12
    pan: float = 0.0            # −1 (gauche) à +1 (droite)
    #: Les réglages de la machine que la tranche veut (chantier 4) : le
    #: passe-haut, l'égaliseur, la compression, la pompe, les envois — dans
    #: le calcul des pistes, plus dans le moteur.
    deluge: DelugeStrip = field(default_factory=DelugeStrip)


@dataclass
class Space:
    """Les deux retours du studio d'avant le chantier 4 — la réverbération
    et l'écho de l'ordinateur. Ils ne jouent plus ; la classe reste pour
    relire un brouillon d'alors (:func:`.atelier._convert_mix`)."""

    reverb_size: float = 0.5    # 0,3 à 6 s de résonance
    reverb_tone: float = 0.5    # sombre … claire
    echo_time: str = "1/8."     # division calée sur le tempo
    echo_feedback: float = 0.35
    reverb_level: float = 0.0   # dB du retour
    echo_level: float = 0.0


@dataclass
class DelugeMaster(_OnlyFields):
    """Ce que la sortie veut de ce que la machine porte pour le morceau
    entier, au cran du Deluge (:mod:`.songmaster`). ``None`` : ce que le
    morceau porte déjà."""

    comp: "int | None" = None           # « Colle » : seuil du compresseur
    room: "int | None" = None           # taille de la réverbération, 0 à 50
    # -- niveau avancé ----------------------------------------------------- #
    comp_ratio: "int | None" = None     # boutons du compresseur, 0 à 127
    comp_attack: "int | None" = None
    comp_release: "int | None" = None
    comp_hpf: "int | None" = None
    comp_blend: "int | None" = None
    damping: "int | None" = None        # amortissement, 0 à 50
    width: "int | None" = None          # largeur (diffusion en Mutable)

    def neutral(self) -> bool:
        """Rien n'est voulu : le morceau garde les siens."""
        return all(value is None for value in vars(self).values())


@dataclass
class AudioMaster(_OnlyFields):
    """Le master du fichier (chantier 4, partie D) : six modules, dans
    l'ordre où le son les traverse, après la sortie du Deluge. Il n'est que
    dans l'écoute « fichier » et dans le fichier exporté — jamais dans le
    morceau écrit. Tout au neutre, il ne touche pas un échantillon."""

    # 1. Nettoyer : le passe-haut (le continu et l'infra-grave), le grave
    #    en mono sous une fréquence — en Hz, 0 : éteint.
    clean_hpf: float = 0.0
    mono_below: float = 0.0
    # 2. Égaliser : quatre bandes, en dB (±12) ; leurs fréquences et la
    #    largeur des deux cloches (niveau avancé).
    eq_low: float = 0.0
    eq_lowmid: float = 0.0
    eq_highmid: float = 0.0
    eq_high: float = 0.0
    eq_low_hz: float = 200.0
    eq_lowmid_hz: float = 500.0
    eq_highmid_hz: float = 2500.0
    eq_high_hz: float = 5000.0
    eq_lowmid_q: float = 0.7
    eq_highmid_q: float = 0.7
    # 3. La dynamique : un bouton par bande (0 à 1), les deux coupures, puis
    #    la colle de tout le mélange (0 à 1).
    dyn_low: float = 0.0
    dyn_mid: float = 0.0
    dyn_high: float = 0.0
    dyn_x1: float = 200.0
    dyn_x2: float = 2500.0
    glue: float = 0.0
    # 4. La chaleur : une saturation douce, 0 à 1.
    warmth: float = 0.0
    # 5. La largeur : 0 mono … 1 tel quel … 2 (le grave reste au centre).
    width: float = 1.0
    # 6. Le niveau : ce qu'on pousse dans le limiteur, en dB ; son plafond,
    #    en dBTP.
    drive: float = 0.0
    ceiling: float = -1.0

    def neutral(self) -> bool:
        """Rien n'est réglé : le fichier est la sortie choisie, limitée à son
        plafond."""
        return self == AudioMaster()

    def tilted(self, tone: float) -> "AudioMaster":
        """Une copie dont l'égaliseur fait la **bascule** d'avant la partie D
        — ``tone`` de −1 (sombre) à +1 (brillant) : deux plateaux, à 250 Hz
        et 4 kHz, de ∓3·``tone`` et ±3·``tone`` dB, exactement ceux de
        :func:`.mixdsp.tilt`."""
        amount = mixdsp.TILT_DB * min(max(float(tone), -1.0), 1.0)
        out = copy.copy(self)
        out.eq_low, out.eq_high = -amount, amount
        out.eq_low_hz, out.eq_high_hz = mixdsp.TILT_LOW, mixdsp.TILT_HIGH
        return out


#: Les six modules du master du fichier et leurs réglages, dans l'ordre.
MODULES: dict[str, tuple[str, ...]] = {
    "clean": ("clean_hpf", "mono_below"),
    "eq": ("eq_low", "eq_lowmid", "eq_highmid", "eq_high", "eq_low_hz",
           "eq_lowmid_hz", "eq_highmid_hz", "eq_high_hz", "eq_lowmid_q",
           "eq_highmid_q"),
    "dyn": ("dyn_low", "dyn_mid", "dyn_high", "dyn_x1", "dyn_x2", "glue"),
    "warmth": ("warmth",),
    "width": ("width",),
    "level": ("drive", "ceiling"),
}


@dataclass
class Master(_OnlyFields):
    """La sortie : la marge, la couleur de l'entrée du fichier, la
    destination, ce que la sortie veut du master du Deluge, et le master du
    fichier."""

    gain: float = 0.0           # dB : la marge, avant tout le reste
    machine: bool = True        # le fichier part de la sortie du Deluge
    target: str = "streaming"   # une clé de TARGETS
    reference: str = ""         # un morceau de référence, ou rien
    #: Ce que la sortie veut du master du Deluge (chantier 4).
    deluge: DelugeMaster = field(default_factory=DelugeMaster)
    #: Le master du fichier (chantier 4, partie D).
    audio: AudioMaster = field(default_factory=AudioMaster)


@dataclass
class Mix(_OnlyFields):
    """Les réglages de la console d'un projet."""

    strips: dict[int, Strip] = field(default_factory=dict)
    master: Master = field(default_factory=Master)
    #: Ce que le morceau porte pour le morceau entier — sa réverbération,
    #: son compresseur maître (:mod:`.songmaster`) : lu dans son fichier,
    #: ou ceux d'un morceau neuf. Ce n'est pas un réglage de la console :
    #: :meth:`neutral` ne le regarde pas ; ``master.deluge`` dit ce qu'on en
    #: change.
    song: songmaster.SongMaster = field(default_factory=songmaster.new)

    def strip(self, uid: int) -> Strip:
        """La tranche de la piste ``uid`` — créée au neutre s'il n'y en a
        pas encore."""
        return self.strips.setdefault(int(uid), Strip())

    def neutral(self) -> bool:
        """Rien n'est réglé : le studio joue ce que joue le Deluge."""
        return (all(strip == Strip() for strip in self.strips.values())
                and self.master == Master())

    def forget(self, present) -> None:
        """Oublie les tranches des pistes qui ne sont plus là."""
        present = {int(uid) for uid in present}
        for uid in [uid for uid in self.strips if uid not in present]:
            del self.strips[uid]


@dataclass
class Meters:
    """Ce que montrent les vumètres pour une tranche de calcul."""

    #: La place de cette tranche dans le son produit, en trames.
    frame: int = 0
    #: Piste -> (crête, niveau moyen) après sa tranche, en dBFS.
    strips: dict[int, tuple[float, float]] = field(default_factory=dict)
    master_peak: float = FLOOR
    #: Niveau momentané et niveau court de la sortie, en LUFS.
    momentary: float = float("-inf")
    short: float = float("-inf")
    #: Ce que retient le limiteur, en dB.
    limiter: float = 0.0
    #: Ce que retient chaque bande de la dynamique du fichier (grave,
    #: médium, aigu), au plus fort de la tranche, en dB.
    bands: tuple[float, float, float] = (0.0, 0.0, 0.0)
    #: Ce que retient la colle du fichier, au plus fort de la tranche, en dB.
    glue: float = 0.0


def live() -> bool:
    """Le moteur tient-il le temps réel ? Avec ses boucles compilées, oui ;
    en Python, le passage se calcule avant de se jouer (:func:`bounce`)."""
    return bool(dsp.compiled())


#: Les boucles du moteur sont chargées (:func:`prepare`).
_PREPARED = False


def prepare(should_stop=None) -> bool:
    """Charge le code compilé de chaque boucle du moteur — égaliseur,
    compresseur, pompe, réverbération, écho, sortie du Deluge, limiteur —
    en mélangeant une fois deux tranches de bruit, tous réglages ouverts :
    rien de neuf ne se compile à la première écoute en direct, qui tire le
    moteur depuis le fil de l'interface. À lancer dans un fil à part, après
    :func:`.dsp.prepare`. Rend faux sans numba — en Python il n'y a rien à
    charger — ou si l'arrêt est demandé."""
    global _PREPARED
    if not live():
        return False
    if _PREPARED:
        return True
    frames = 2 * Engine.BLOCK
    rng = np.random.default_rng(0)
    # Du son, placé, et toute la sortie ouverte : chaque boucle se charge.
    tracks = {uid: (rng.standard_normal((frames, 2)) * 0.05)
              .astype(np.float32) for uid in (1, 2)}
    mix = Mix()
    for uid in tracks:
        mix.strips[uid] = Strip(pan=0.2)
    mix.master = Master(audio=AudioMaster(
        clean_hpf=25.0, mono_below=120.0, eq_low=2.0, eq_lowmid=-1.0,
        eq_highmid=1.0, eq_high=-2.0, dyn_low=0.5, dyn_mid=0.5,
        dyn_high=0.5, glue=0.5, warmth=0.3, width=1.2, drive=1.0))
    done = bounce(tracks, mix, frames=frames, source=1, loop=True,
                  should_stop=should_stop)
    _PREPARED = done is not None
    return _PREPARED


# --------------------------------------------------------------------------- #
# Deux mesures et un pliage
# --------------------------------------------------------------------------- #

def _db(value: float) -> float:
    return 20.0 * math.log10(value) if value > 1e-6 else FLOOR


def reference_level(audio) -> float:
    """Le niveau d'une piste **quand elle joue fort**, en dB : le 95ᵉ
    centile de son niveau moyen par blocs de 1 024 échantillons, silences
    écartés. C'est par rapport à lui que le bouton de compression pose son
    seuil. −120 pour une piste muette."""
    frames = int(getattr(audio, "shape", (0,))[0])
    size = 1024
    energies = []
    # Par morceaux d'un million d'échantillons : une piste d'un morceau
    # entier est un fichier de 60 Mo, qu'on ne recopie pas en mémoire.
    for start in range(0, frames - frames % size, size * 1024):
        piece = np.asarray(audio[start:start + size * 1024], dtype=np.float64)
        piece = piece[:piece.shape[0] - piece.shape[0] % size]
        if piece.size:
            energies.append(np.mean(np.square(piece).reshape(
                -1, size * piece.shape[1]), axis=1))
    if not energies and frames:
        energies.append(np.array([float(np.mean(np.square(
            np.asarray(audio, dtype=np.float64))))]))
    if not energies:
        return FLOOR
    energy = np.concatenate(energies)
    kept = energy[energy > 1e-7]
    if kept.size == 0:
        return FLOOR
    return 10.0 * math.log10(float(np.percentile(kept, 95.0)))


def fold(audio, frames: int) -> np.ndarray:
    """Une piste prête à tourner en boucle sur ``frames`` trames : sa queue
    — relâchements, réverbération des sons — repliée sur son début, là où
    elle sonnera au tour suivant. Rien n'est ramené : la marge est l'affaire
    de la console (:func:`.render.loop_fold` ramenait sous 0,98)."""
    data = np.asarray(audio, dtype=np.float32)
    if data.ndim == 1:
        data = data[:, None]
    frames = max(0, int(frames))
    out = np.zeros((frames, data.shape[1]), dtype=np.float32)
    if frames:
        for start in range(0, data.shape[0], frames):
            piece = data[start:start + frames]
            out[:piece.shape[0]] += piece
    return out


# --------------------------------------------------------------------------- #
# Le moteur
# --------------------------------------------------------------------------- #


_FLAT_EQ = mixdsp.eq4(0.0, 0.0, 0.0, 0.0)
_NEUTRAL = Strip()
#: Ce que le moteur tenait « avant le premier bloc » : rien d'où fondre.
_UNSET = "?"

#: Ce qu'on entend : la chaîne du fichier, ou la sortie de la machine.
LISTEN_MODES = ("fichier", "deluge")
#: Les écoutes de contrôle : le mono, un petit haut-parleur.
CHECKS = ("mono", "phone")
#: La référence de chaque bande de la dynamique du fichier, contre le
#: niveau fort du mélange : ce qu'un spectre équilibré — la pente de −5 dB
#: par décade que vise le guide — met dans chacune (grave sous 200 Hz,
#: médium, aigu au-dessus de 2,5 kHz), en dB.
BAND_OFFSETS_DB = (-1.5, -6.3, -12.2)
#: L'attaque et la relâche de chaque bande, en ms : le grave lentement,
#: l'aigu vite.
BAND_ATTACK_MS = (30.0, 15.0, 5.0)
BAND_RELEASE_MS = (250.0, 150.0, 80.0)


def _gain(db: float) -> float:
    """Le gain d'un niveau en dB — nul tout en bas de la course."""
    db = min(float(db), GAIN_MAX)
    return 0.0 if db <= GAIN_FLOOR else 10.0 ** (db / 20.0)


def pan_gains(gain_db: float, pan: float) -> tuple[float, float]:
    """Le gain de chaque voie : le niveau, et la place — à puissance
    constante, si bien qu'une piste garde sa force en se déplaçant (+3 dB
    sur la voie qui reste, à fond d'un côté). Au centre, rien ne bouge."""
    gain = _gain(gain_db)
    pan = min(max(float(pan), -1.0), 1.0)
    if pan == 0.0 or gain == 0.0:
        return gain, gain
    angle = (pan + 1.0) * math.pi / 4.0
    root = math.sqrt(2.0)
    return gain * root * math.cos(angle), gain * root * math.sin(angle)


class _StripState:
    """Ce qu'une tranche garde d'une tranche de calcul à la suivante."""

    __slots__ = ("left", "right", "ref")

    def __init__(self, ref: float) -> None:
        #: Les gains du bloc précédent ; ``None`` avant le premier — une
        #: tranche qui commence n'a pas de réglage d'avant d'où glisser :
        #: elle prend ceux de la console tels quels.
        self.left = self.right = None
        self.ref = float(ref)


def _ramp(start: float, end: float, slope: np.ndarray):
    """Un gain qui glisse de ``start`` à ``end`` sur le bloc — ou le
    nombre lui-même, s'il ne bouge pas."""
    if start == end:
        return end
    return start + (end - start) * slope


class _ChainState:
    """La mémoire de la chaîne du fichier : celle de chaque module, d'une
    tranche de calcul à la suivante. :meth:`copy` en fait une qui poursuit
    à part — pour rendre la tranche où l'on passe d'une chaîne à une
    autre avec l'ancienne, sans toucher à la vraie."""

    def __init__(self) -> None:
        self.clean = mixdsp.clean_state()
        self.mono = mixdsp.mono_bass_state()
        self.eq = mixdsp.new_state(4)
        self.split = mixdsp.crossover_state()
        self.bands = [np.zeros(1) for _ in range(3)]
        self.glue = np.zeros(1)
        self.width = mixdsp.width_state()
        self.limiter: mixdsp.Limiter | None = None

    def copy(self) -> "_ChainState":
        twin = _ChainState.__new__(_ChainState)
        twin.clean, twin.mono = self.clean.copy(), self.mono.copy()
        twin.eq, twin.split = self.eq.copy(), self.split.copy()
        twin.bands = [state.copy() for state in self.bands]
        twin.glue, twin.width = self.glue.copy(), self.width.copy()
        twin.limiter = None if self.limiter is None else self.limiter.copy()
        return twin


class Engine:
    """Le moteur : on lui donne des pistes (:meth:`load`), des réglages
    (:meth:`set_mix`), et l'on tire le son (:meth:`read`).

    Ses méthodes se prennent de deux fils — celui qui nourrit le lecteur
    appelle :meth:`read`, celui de l'interface tout le reste : un verrou les
    départage, tenu le temps d'une tranche de calcul."""

    #: La tranche de calcul, en échantillons (46 ms). Un réglage qui change
    #: glisse sur une tranche ; le son ne dépend pas de la taille des
    #: lectures, seulement de celle-ci.
    BLOCK = 2048

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._tracks: dict[int, np.ndarray] = {}
        self._frames = 0
        self._loop = False
        self._bpm = 120.0
        self._mix = Mix()
        self._audible: set | None = None
        self._source: int | None = None
        self._slope = np.arange(1, self.BLOCK + 1, dtype=np.float64) \
            / float(self.BLOCK)
        #: Le fondu d'une sortie à une autre **après** le limiteur : il
        #: attend le son que l'anticipation retient encore — le même dans
        #: les deux —, puis glisse sur le reste de la tranche.
        lag = mixdsp.Limiter.LOOKAHEAD
        self._late = np.concatenate([
            np.zeros(lag), np.arange(1, self.BLOCK - lag + 1,
                                     dtype=np.float64) / float(self.BLOCK - lag)])
        #: Le niveau fort de chaque piste sur le morceau entier, s'il est
        #: donné (:meth:`set_refs`) : la colle et la dynamique du fichier se
        #: règlent contre lui, comme dans l'export.
        self._refs: dict[int, float] = {}
        #: Ce qu'un appelant veut voir passer, tranche de calcul après
        #: tranche de calcul (:func:`.mixanalysis.measure`) : ``{clé: [blocs
        #: (2, n)]}`` — chaque piste mélangée, **après sa tranche** (son
        #: niveau, sa place) ; puis ``"sum"``, le mélange à la marge de la
        #: sortie, et ``"machine"``, ce qu'en fait la sortie du Deluge quand
        #: elle est allumée. ``None`` : rien n'est gardé.
        self.taps: dict | None = None
        #: La mesure de l'entrée du master du fichier (:func:`measure_song`,
        #: partie D) : elle reçoit, tranche après tranche, l'entrée de la
        #: chaîne et la sortie du Deluge — calculée à part pour elle seule
        #: quand le fichier part du mélange net. ``None`` : rien n'est
        #: mesuré.
        self.input_meter: "_InputMeter | None" = None
        #: Ce qu'on entend (partie D) : ``"fichier"`` — la chaîne du
        #: fichier, ce que sera l'export — ou ``"deluge"`` — la sortie de la
        #: machine seule, ce que jouera le morceau écrit.
        self._listen = "fichier"
        #: Une écoute de contrôle — ``"mono"``, ``"phone"`` (un petit
        #: haut-parleur) — ou rien ; pour l'oreille seule.
        self._check: str | None = None
        #: Le gain d'« avant » quand on compare à niveau égal, en dB.
        self._match_db = 0.0
        self._reset()

    # -- l'état ------------------------------------------------------------- #

    def _reset(self) -> None:
        """Un moteur qui n'a encore rien joué."""
        self._strips: dict[int, _StripState] = {}
        self._out_gain: float | None = None
        #: La sortie du Deluge — ``{"main": [étage, compresseur réglé]}`` :
        #: elle tourne toujours, que le fichier parte d'elle ou du mélange
        #: net, pour qu'une bascule de l'un à l'autre ne réveille pas une
        #: machine au repos.
        self._stages: dict[str, list] = {}
        #: Le fichier partait-il de la machine au bloc précédent ?
        self._machine_held: bool | None = None
        # La chaîne du fichier (partie D) : la mémoire de chaque module, et
        # les réglages du bloc précédent — ``None`` avant le premier.
        self._chain_state = _ChainState()
        self._chain_audio: AudioMaster | None = None
        #: La sortie de la machine, retardée comme la chaîne (le limiteur
        #: anticipe de 5 ms) : passer d'une écoute à l'autre ne décale pas
        #: le son.
        self._delay = np.zeros((2, mixdsp.Limiter.LOOKAHEAD))
        #: L'écoute, l'écoute de contrôle et le gain du niveau égal du bloc
        #: précédent — ``None`` avant le premier.
        self._listen_held: str | None = None
        self._check_held: str | None = _UNSET
        self._check_state = mixdsp.new_state(4)
        self._match_gain: float | None = None
        self._meter = loudness.Meter()
        self._pos = 0           # la place, dans les pistes, de la tranche à venir
        self._made = 0          # trames calculées
        self._served = 0        # trames rendues par ``read``
        self._ready: deque = deque()
        self._offset = 0        # ce qui est déjà rendu du premier bloc prêt
        self._after = 0         # tranches calculées après la fin des pistes
        self._done = False
        self._history: deque = deque(maxlen=256)

    def load(self, tracks: dict, frames: int, loop: bool, bpm: float,
             keep: bool = False) -> None:
        """Charge des pistes ``{uid: (n, 2)}`` à jouer sur ``frames``
        trames — en boucle ou non. ``keep`` : une boucle de la même longueur
        tourne déjà, et ces pistes prennent la place des anciennes sans
        que la lecture bouge ; sinon elle repart du début."""
        with self._lock:
            frames, loop = max(0, int(frames)), bool(loop)
            same = bool(keep) and frames == self._frames \
                and loop == self._loop and frames > 0
            self._tracks = dict(tracks)
            self._frames, self._loop = frames, loop
            self._bpm = float(bpm) if bpm and float(bpm) > 0 else 120.0
            if not same:
                self._reset()
            for uid in [uid for uid in self._strips
                        if uid not in self._tracks]:
                del self._strips[uid]
            for uid, audio in self._tracks.items():
                self._state(uid).ref = reference_level(audio)
            self._done = False

    def replace(self, uid: int, audio) -> None:
        """Une piste recalculée prend la place de l'ancienne, sans que la
        lecture bouge."""
        with self._lock:
            self._tracks[uid] = audio
            self._state(uid).ref = reference_level(audio)

    def set_mix(self, mix: Mix, audible=None, source: int | None = None
                ) -> None:
        """Les réglages de la console, pris en **copie** — ils s'entendent
        à la tranche de calcul suivante. ``audible`` : les pistes qui
        s'entendent (``None`` : toutes) ; ``source`` : celle dont le grave
        commande la pompe."""
        with self._lock:
            self._mix = copy.deepcopy(mix)
            self._audible = None if audible is None else set(audible)
            self._source = source

    def set_listen(self, mode: str) -> None:
        """Ce qu'on entend : ``"fichier"`` (la chaîne du master du fichier,
        ce que sera l'export) ou ``"deluge"`` (la sortie de la machine
        seule, ce que jouera le morceau écrit)."""
        if mode not in LISTEN_MODES:
            raise ValueError(mode)
        with self._lock:
            self._listen = mode

    def set_check(self, mode: str | None) -> None:
        """Une écoute de contrôle — ``"mono"``, ``"phone"`` — ou ``None``.
        Elle ne touche que ce qu'on entend : ni les vumètres, ni la mesure,
        ni l'export."""
        if mode is not None and mode not in CHECKS:
            raise ValueError(mode)
        with self._lock:
            self._check = mode

    def set_match(self, db: float) -> None:
        """Le gain qu'on donne à ce qu'on entend pour le comparer à niveau
        égal, en dB (0 : rien). Pour l'oreille seule."""
        with self._lock:
            self._match_db = float(db)

    def set_listening(self, mix: Mix, audible=None, source: int | None = None,
                      listen: str = "fichier", check: str | None = None,
                      match: float = 0.0) -> None:
        """Tout ce qu'on entend, d'un seul coup — :meth:`set_mix`,
        :meth:`set_listen`, :meth:`set_check`, :meth:`set_match` sous un
        seul verrou : aucune tranche ne se calcule avec la moitié des
        réglages (une copie qu'on compare, jouée avec le rattrapage de
        l'autre)."""
        if listen not in LISTEN_MODES:
            raise ValueError(listen)
        if check is not None and check not in CHECKS:
            raise ValueError(check)
        # Le verrou est réentrant : le mixage passe par set_mix, dans le
        # même coup.
        with self._lock:
            self.set_mix(mix, audible, source)
            self._listen = listen
            self._check = check
            self._match_db = float(match)

    def set_refs(self, refs: dict | None) -> None:
        """Le niveau fort de chaque piste sur le morceau entier
        (:attr:`SongMeasure.refs`), ou ``None`` : celui de ce qui est
        chargé. Une section qu'on écoute en boucle règle alors sa colle et
        sa dynamique comme l'export du morceau."""
        with self._lock:
            self._refs = {} if not refs else {int(uid): float(level)
                                              for uid, level in refs.items()}

    def seek(self, frame: int) -> None:
        """Va à la trame ``frame`` des pistes."""
        with self._lock:
            frame = max(0, int(frame))
            if self._loop and self._frames:
                frame %= self._frames
            self._pos = self._served = frame
            self._ready.clear()
            self._offset = 0
            self._after = 0
            self._done = False

    def position(self) -> int:
        """La trame des pistes où en est ce que :meth:`read` a rendu."""
        with self._lock:
            if self._loop and self._frames:
                return self._served % self._frames
            return self._served

    def frames(self) -> int:
        return self._frames

    def _state(self, uid: int) -> _StripState:
        state = self._strips.get(uid)
        if state is None:
            state = self._strips[uid] = _StripState(FLOOR)
        return state

    # -- lire --------------------------------------------------------------- #

    def read(self, frames: int) -> np.ndarray | None:
        """La suite du son : ``(frames, 2)`` en ``float32`` — complétée de
        silence si la lecture finit en chemin — ou ``None`` quand il n'y a
        plus rien (une lecture sans boucle dont la queue s'est éteinte)."""
        frames = max(0, int(frames))
        with self._lock:
            if not self._tracks and self._frames <= 0:
                return None
            ready = sum(block.shape[0] for block in self._ready) \
                - self._offset
            while ready < frames and not self._done:
                block = self._block()
                if block is None:
                    self._done = True
                    break
                self._ready.append(block)
                ready += block.shape[0]
            if ready <= 0:
                return None
            out = np.zeros((frames, 2), dtype=np.float32)
            filled = 0
            while filled < frames and self._ready:
                block = self._ready[0]
                take = min(frames - filled, block.shape[0] - self._offset)
                out[filled:filled + take] = \
                    block[self._offset:self._offset + take]
                filled += take
                self._offset += take
                if self._offset == block.shape[0]:
                    self._ready.popleft()
                    self._offset = 0
            self._served += filled
            return out

    def meters(self, at: int | None = None) -> Meters | None:
        """Les vumètres de la dernière tranche calculée — ou de celle qui
        contenait la trame ``at`` du son produit : l'écran montre ce qu'on
        **entend**, pas ce qui est calculé d'avance. ``None`` tant que rien
        n'est calculé."""
        with self._lock:
            if not self._history:
                return None
            if at is None:
                return self._history[-1]
            for entry in reversed(self._history):
                if entry.frame <= at:
                    return entry
            return self._history[0]

    # -- calculer ----------------------------------------------------------- #

    def _slice(self, audio, pos: int, n: int) -> np.ndarray:
        """``n`` trames de la piste à partir de ``pos``, en ``(2, n)`` —
        du silence après sa fin, le début à la suite de la fin en boucle."""
        out = np.zeros((2, n))
        length = int(audio.shape[0])
        if not self._loop or self._frames <= 0:
            if pos < length:
                piece = np.asarray(audio[pos:pos + n], dtype=np.float64)
                out[:, :piece.shape[0]] = piece.T
            return out
        done = 0
        while done < n:
            start = (pos + done) % self._frames
            take = min(n - done, self._frames - start)
            if start < length:
                piece = np.asarray(audio[start:min(length, start + take)],
                                   dtype=np.float64)
                out[:, done:done + piece.shape[0]] = piece.T
            done += take
        return out

    def _block(self) -> np.ndarray | None:
        """La tranche de calcul suivante, ``(BLOCK, 2)`` — ou ``None`` quand
        une lecture sans boucle a fini : ses pistes sont passées, et une
        tranche de plus a vidé le limiteur. (Les réverbérations et les échos
        sont dans les pistes : leurs queues aussi.)"""
        n = self.BLOCK
        ended = not self._loop and self._pos >= self._frames
        if ended:
            if self._after:
                return None
            self._after += 1
        out, meters = self._mixdown(n)
        self._history.append(meters)
        # En boucle, c'est la lecture des pistes qui revient au début
        # (:meth:`_slice`) : la place, elle, avance toujours.
        self._pos += n
        self._made += n
        return out.T.astype(np.float32)

    def _mixdown(self, n: int) -> tuple[np.ndarray, Meters]:
        """Le mélange d'une tranche : chaque piste à son niveau et à sa
        place, puis la sortie. Tout ce qui règle la machine est déjà dans
        les pistes (:mod:`.strip`)."""
        mix, pos, slope = self._mix, self._pos, self._slope
        audible = self._audible
        meters = Meters(frame=self._made)
        total = np.zeros((2, n))
        for uid, audio in self._tracks.items():
            state = self._state(uid)
            strip = mix.strips.get(uid, _NEUTRAL)
            heard = audible is None or uid in audible
            left, right = pan_gains(strip.gain, strip.pan) if heard \
                else (0.0, 0.0)
            if state.left is None:
                state.left, state.right = left, right
            if not (left or right or state.left or state.right):
                # Muette, et elle l'était déjà : rien à calculer.
                meters.strips[uid] = (FLOOR, FLOOR)
                continue
            x = self._slice(audio, pos, n)
            if not (left == right == state.left == state.right == 1.0):
                x = np.vstack([x[0] * _ramp(state.left, left, slope),
                               x[1] * _ramp(state.right, right, slope)])
            state.left, state.right = left, right
            peak = float(np.max(np.abs(x)))
            meters.strips[uid] = (_db(peak), _db(math.sqrt(float(
                np.mean(np.square(x))))))
            total += x
            if self.taps is not None:
                self.taps.setdefault(uid, []).append(x)
        out = self._output(total, meters)
        return out, meters

    def _mix_ref(self) -> float:
        """Le niveau du mélange quand il joue fort, estimé des pistes et
        de leurs curseurs : c'est contre lui que la colle et la dynamique du
        fichier posent leurs seuils. Le niveau fort de chaque piste est celui
        du morceau entier quand il est donné (:meth:`set_refs`), sinon celui
        de ce qui est chargé."""
        power = 0.0
        refs = self._refs
        for uid, state in self._strips.items():
            if self._audible is not None and uid not in self._audible:
                continue
            gain = _gain(self._mix.strips.get(uid, _NEUTRAL).gain)
            ref = refs.get(uid, state.ref)
            if gain > 0.0 and ref > FLOOR:
                power += 10.0 ** (ref / 10.0) * gain * gain
        if power <= 0.0:
            return FLOOR
        return 10.0 * math.log10(power) + float(self._mix.master.gain)

    def _output(self, x: np.ndarray, meters: Meters) -> np.ndarray:
        """La sortie : la marge, la sortie du Deluge — qui tourne toujours —,
        puis la chaîne du master du fichier (:meth:`_chain`), qui part de la
        machine ou du mélange net. À l'écoute « fichier », on entend la
        chaîne ; à l'écoute « deluge », la sortie de la machine seule,
        écrêtée à la pleine échelle comme sa conversion et retardée comme la
        chaîne. La chaîne tourne aussi à l'écoute « deluge » : au retour, elle
        ne rejoue pas 5 ms d'un son d'avant. Une bascule — d'une écoute à
        l'autre, de la machine au mélange net — fond sur la tranche. Enfin,
        pour l'oreille seule, l'écoute de contrôle et le niveau égal
        (:meth:`_ear`)."""
        master, slope = self._mix.master, self._slope
        listen = self._listen
        gain = _gain(master.gain)
        if self._out_gain is None:
            self._out_gain = gain
        if not (gain == self._out_gain == 1.0):
            x = x * _ramp(self._out_gain, gain, slope)
        self._out_gain = gain
        if self.taps is not None:
            self.taps.setdefault("sum", []).append(np.array(x))

        machine = self._deluge_stage(x)
        if self.taps is not None and (master.machine or listen == "deluge"):
            self.taps.setdefault("machine", []).append(np.array(machine))
        # L'entrée de la chaîne : la machine, ou le mélange net — d'une
        # tranche à l'autre si l'on vient de basculer.
        source = bool(master.machine)
        if self._machine_held is None:
            self._machine_held = source
        entry = machine if source else x
        if source != self._machine_held:
            before = machine if self._machine_held else x
            entry = before + (entry - before) * slope
            self._machine_held = source
        if self.input_meter is not None:
            self.input_meter.feed(entry, machine)

        chained = self._chain(entry, meters if listen == "fichier"
                              else Meters())
        delayed = self._delayed(machine)
        outs = {"fichier": chained, "deluge": np.clip(delayed, -1.0, 1.0)}
        if self._listen_held is None:
            self._listen_held = listen
        out = outs[listen]
        if listen != self._listen_held:
            before = outs[self._listen_held]
            out = before + (out - before) * self._late
            self._listen_held = listen
        # La crête de la machine se lit avant l'écrêtage, pour qu'une
        # saturation se voie.
        meters.master_peak = _db(float(np.max(np.abs(
            delayed if listen == "deluge" else chained))))
        self._meter.feed(out)
        meters.momentary = self._meter.momentary()
        meters.short = self._meter.short()
        return self._ear(out)

    def _delayed(self, x: np.ndarray) -> np.ndarray:
        """``x`` retardé de :attr:`.mixdsp.Limiter.LOOKAHEAD` échantillons,
        comme la chaîne : la sortie de la machine à l'heure du fichier."""
        joined = np.concatenate([self._delay, x], axis=1)
        self._delay = joined[:, joined.shape[1] - self._delay.shape[1]:]
        return joined[:, :x.shape[1]]

    def _deluge_stage(self, x: np.ndarray) -> np.ndarray:
        """La sortie du Deluge — le compresseur maître du morceau réglé comme
        la sortie le veut ; un réglage qui change se prend sans repartir de
        zéro."""
        comp = songmaster.compressor(self._mix.song, self._mix.master.deluge)
        held = self._stages.get("main")
        if held is None:
            held = self._stages["main"] = [dsp.OutputStage(comp), comp]
        elif comp != held[1]:
            held[0].set(comp)
            held[1] = comp
        return held[0].process(x / dsp.OUTPUT_GAIN)

    def _chain(self, x: np.ndarray, meters: Meters) -> np.ndarray:
        """Le master du fichier (:class:`AudioMaster`). Quand ses réglages
        changent — un bouton, ou [Avec] et [Tel quel] qui passent d'une
        chaîne à une autre —, la tranche se rend avec les deux, l'ancienne
        sur une copie de la mémoire, et la sortie fond de l'une à l'autre à
        l'heure du limiteur : rien ne saute, ni le niveau poussé, ni un
        passe-haut, ni une colle qui s'allume, ni un plafond neuf."""
        audio = self._mix.master.audio
        held = self._chain_audio
        if held is not None and held != audio:
            spare = self._chain_state.copy()
            before = self._run_chain(x, held, spare, Meters())
            after = self._run_chain(x, audio, self._chain_state, meters)
            x = before + (after - before) * self._late
        else:
            x = self._run_chain(x, audio, self._chain_state, meters)
        self._chain_audio = copy.copy(audio)
        return x

    def _run_chain(self, x: np.ndarray, audio: AudioMaster,
                   state: _ChainState, meters: Meters) -> np.ndarray:
        """La chaîne, réglée par ``audio``, sur la mémoire ``state``, dans
        l'ordre : nettoyer, égaliser, la dynamique en trois bandes puis la
        colle, la chaleur, la largeur, le limiteur. Un module au neutre ne
        touche pas un échantillon."""
        x = mixdsp.clean_block(x, audio.clean_hpf, state.clean)
        x = mixdsp.mono_bass_block(x, audio.mono_below, state.mono)
        coefs = mixdsp.eq4(audio.eq_low, audio.eq_lowmid, audio.eq_highmid,
                           audio.eq_high, audio.eq_low_hz, audio.eq_lowmid_hz,
                           audio.eq_highmid_hz, audio.eq_high_hz,
                           audio.eq_lowmid_q, audio.eq_highmid_q)
        if not np.array_equal(coefs, _FLAT_EQ):
            x = mixdsp.filter_block(x, coefs, state.eq)
        x = self._dynamics(x, audio, state, meters)
        if audio.glue > 0:
            threshold, ratio, makeup = mixdsp.glue_settings(audio.glue,
                                                            self._mix_ref())
            x, meters.glue = mixdsp.compress_block(
                x, x, threshold, ratio, makeup, mixdsp.GLUE_ATTACK_MS,
                mixdsp.GLUE_RELEASE_MS, state.glue)
        x = mixdsp.warmth_block(x, audio.warmth)
        x = mixdsp.width_block(x, audio.width, state.width)
        if state.limiter is None:
            state.limiter = mixdsp.Limiter(audio.ceiling)
        elif state.limiter.ceiling_db != float(audio.ceiling):
            state.limiter.set_ceiling(audio.ceiling)
        x, meters.limiter = state.limiter.process(x, audio.drive)
        return x

    def _dynamics(self, x: np.ndarray, audio: AudioMaster,
                  state: _ChainState, meters: Meters) -> np.ndarray:
        """Le compresseur à trois bandes : chaque bande, de son bouton, contre
        sa référence (le niveau fort du mélange et la part qu'un spectre
        équilibré lui donne, :data:`BAND_OFFSETS_DB`), puis la somme. Il ne
        joue que si un bouton est ouvert."""
        amounts = (audio.dyn_low, audio.dyn_mid, audio.dyn_high)
        held = [0.0, 0.0, 0.0]
        if any(float(a) > 0.0 for a in amounts):
            bands = list(mixdsp.split3(x, audio.dyn_x1, audio.dyn_x2,
                                       state.split))
            ref = self._mix_ref()
            for rank, amount in enumerate(amounts):
                if float(amount) > 0.0 and ref > FLOOR:
                    threshold, ratio, makeup = mixdsp.band_settings(
                        amount, ref + BAND_OFFSETS_DB[rank])
                    bands[rank], held[rank] = mixdsp.compress_block(
                        bands[rank], bands[rank], threshold, ratio, makeup,
                        BAND_ATTACK_MS[rank], BAND_RELEASE_MS[rank],
                        state.bands[rank])
            x = bands[0] + bands[1] + bands[2]
        meters.bands = (held[0], held[1], held[2])
        return x

    def _checked(self, x: np.ndarray, check: str | None, state
                 ) -> np.ndarray:
        """``x`` à l'écoute de contrôle ``check`` : tel quel, en mono, ou au
        petit haut-parleur (mono, rien sous 150 Hz ni au-dessus de
        6 kHz)."""
        if check is None:
            return x
        mono = ((x[0] + x[1]) / 2.0)[None, :]
        if check == "phone":
            mono = mixdsp.filter_block(mono, mixdsp.phone_filter(), state[:1])
        return np.vstack([mono[0], mono[0]])

    def _ear(self, x: np.ndarray) -> np.ndarray:
        """Pour l'oreille seule : l'écoute de contrôle — qui fond de l'une à
        l'autre quand elle change — et le gain du niveau égal, qui glisse à
        l'heure du limiteur, avec la chaîne qu'on compare."""
        check = self._check
        if self._check_held == _UNSET:
            self._check_held = check
        before = None
        if check != self._check_held:
            before = self._checked(x, self._check_held,
                                   self._check_state.copy())
        heard = self._checked(x, check, self._check_state)
        if before is not None:
            heard = before + (heard - before) * self._slope
            self._check_held = check
        gain = _gain(self._match_db) if self._match_db else 1.0
        if self._match_gain is None:
            self._match_gain = gain
        if not (gain == self._match_gain == 1.0):
            heard = heard * _ramp(self._match_gain, gain, self._late)
        self._match_gain = gain
        return heard


def bounce(tracks: dict, mix: Mix, frames: int | None = None,
           bpm: float = 120.0, audible=None, source: int | None = None,
           loop: bool = False, should_stop=None, progress=None
           ) -> np.ndarray | None:
    """Le mélange calculé d'un seul tenant, ``(n, 2)`` en ``float32`` — le
    son même que le moteur joue par tranches, le retard du limiteur retiré.

    Sans ``loop`` : les ``frames`` trames des pistes (la plus longue, à
    défaut), et une tranche de plus pour vider le limiteur — la queue des
    réverbérations et des échos est dans les pistes. Avec : ``frames``
    trames exactement, prêtes à tourner — c'est le **deuxième** tour de la
    boucle, celui où la sortie garde l'état que le premier lui a laissé.

    ``should_stop`` : consulté à chaque tranche ; vrai, le calcul s'arrête
    et rend ``None``. ``progress(part)`` : de 0 à 1."""
    if frames is None:
        frames = max((int(audio.shape[0]) for audio in tracks.values()),
                     default=0)
    engine = Engine()
    engine.load(tracks, frames, loop, bpm)
    engine.set_mix(mix, audible, source)
    lag = mixdsp.Limiter.LOOKAHEAD
    wanted = lag + 2 * frames if loop else None
    expected = float(max(1, wanted if loop else frames + lag))
    blocks, made = [], 0
    while wanted is None or made < wanted:
        if should_stop is not None and should_stop():
            return None
        block = engine._block()
        if block is None:
            break
        blocks.append(block)
        made += block.shape[0]
        if progress is not None:
            progress(min(1.0, made / expected))
    if progress is not None:
        progress(1.0)
    if not blocks:
        return np.zeros((0, 2), dtype=np.float32)
    whole = np.concatenate(blocks)
    if loop:
        return np.ascontiguousarray(whole[lag + frames:lag + 2 * frames])
    return np.ascontiguousarray(whole[lag:])


# --------------------------------------------------------------------------- #
# Mesurer le morceau entier
# --------------------------------------------------------------------------- #

#: Les coupures de la mesure d'entrée, en Hz : le continu, l'infra-grave, le
#: grave (où le côté se juge à part).
DC_HZ, INFRA_HZ, LOW_HZ = 5.0, 30.0, 120.0
#: Les trois bandes de la mesure d'entrée, coupées comme la dynamique du
#: fichier à ses réglages d'origine — fixes : la mesure ne dépend pas de
#: la chaîne.
INPUT_SPLIT = (200.0, 2500.0)
#: Les quatre biquads d'un Butterworth d'ordre 8 (48 dB/oct) : à l'ordre 4,
#: une basse à 80 Hz laissait 4 % de son énergie au-dessus de 120 Hz.
_BUTTER8_Q = tuple(1.0 / (2.0 * math.cos(math.pi * (2 * k - 1) / 16.0))
                   for k in range(1, 5))
#: La fenêtre de la plage d'une bande, en secondes ; la porte, en dB sous sa
#: fenêtre la plus forte ; les deux centiles.
RANGE_WINDOW, RANGE_GATE = 0.4, 40.0
RANGE_LOW, RANGE_HIGH = 10.0, 95.0


@dataclass
class InputMeasure:
    """Ce qu'on mesure à l'entrée du master du fichier — la sortie du
    Deluge, ou le mélange net — : ce que l'assistant lit pour proposer
    chaque module. Les parts sont en pour-cent de l'énergie."""

    dc: float = 0.0                 # sous 5 Hz, du son entier
    infra: float = 0.0              # de 5 à 30 Hz, du son entier
    low_side: float = 0.0           # le côté, dans le grave sous 120 Hz
    side: float = 0.0               # le côté, au-dessus de 120 Hz
    #: La corrélation de la gauche et de la droite : 1 en mono — et dans le
    #: silence, où rien ne diffère —, 0 quand elles n'ont rien de commun.
    corr: float = 1.0
    #: Le niveau fort de chaque bande — grave, médium, aigu
    #: (:data:`INPUT_SPLIT`) —, en dB efficaces : le 95ᵉ centile de ses
    #: fenêtres de 400 ms.
    bands: tuple = (FLOOR, FLOOR, FLOOR)
    #: La plage de chaque bande : le 95ᵉ moins le 10ᵉ centile, en dB, les
    #: fenêtres à plus de 40 dB sous la plus forte écartées ; 0 à moins de
    #: trois fenêtres.
    ranges: tuple = (0.0, 0.0, 0.0)
    #: Comme :attr:`SongMeasure.spectrum`.
    spectrum: tuple = ((), ())
    integrated: float = float("-inf")
    true_peak: float = float("-inf")
    #: La crête de la sortie du Deluge, en dBFS, avant l'écrêtage de sa
    #: conversion — qu'il colore le fichier ou non : au-dessus de 0, la
    #: machine sature.
    machine_peak: float = FLOOR
    #: Le niveau court moyen de chaque section (LUFS), si on les a données.
    sections: tuple = ()


@dataclass
class SongMeasure:
    """Ce qu'on mesure d'un morceau entier, une fois mixé et masterisé."""

    integrated: float = float("-inf")       # niveau intégré, en LUFS
    true_peak: float = float("-inf")        # crête vraie, en dBTP
    lra: float = 0.0                        # plage du niveau, en LU
    #: Ce que retient le limiteur, en dB : la moyenne des tranches où le
    #: morceau sonne.
    limiter: float = 0.0
    seconds: float = 0.0
    #: ``(fréquences, dB)`` : sa puissance par tiers d'octave
    #: (:data:`.loudness.BANDS`).
    spectrum: tuple = ((), ())
    #: L'entrée du master du fichier (partie D) — ``None`` pour un morceau
    #: de référence, qui n'en a pas.
    input: InputMeasure | None = None
    #: Le niveau court moyen de chaque section, à la sortie (LUFS).
    sections: tuple = ()
    #: Le niveau fort de chaque piste sur le morceau entier
    #: (:func:`reference_level`) : l'écoute d'une section y règle sa colle
    #: et sa dynamique (:meth:`Engine.set_refs`), comme l'export.
    refs: dict = field(default_factory=dict)


def _spectrum(bands: loudness.BandMeter) -> tuple:
    return (tuple(float(f) for f in loudness.BANDS),
            tuple(float(level) for level in bands.bands()))


def _share(part: float, whole: float) -> float:
    """``part`` en pour-cent de ``whole``, entre 0 et 100 ; 0 sans rien."""
    if whole <= 0.0:
        return 0.0
    return 100.0 * min(max(part / whole, 0.0), 1.0)


class _InputMeter:
    """La mesure de l'entrée du master du fichier, au fil du son : des
    sommes et des filtres, sans jamais tenir le morceau. Les parts sous une
    fréquence se lisent par des passe-bas de Butterworth (48 dB/oct) — dont
    le passe-haut jumeau prend exactement le reste de l'énergie : au-dessus
    d'une fréquence, c'est le tout moins le dessous."""

    def __init__(self) -> None:
        self._level = loudness.Integrator(SR)
        self._spectrum = loudness.BandMeter(SR)
        self._lows = [mixdsp._cascade(False, hz, _BUTTER8_Q)
                      for hz in (DC_HZ, INFRA_HZ, LOW_HZ)]
        self._low_states = [mixdsp.new_state(len(_BUTTER8_Q))
                            for _ in self._lows]
        #: L'énergie du milieu et du côté : en tout, puis sous chaque
        #: coupure.
        self._energy = np.zeros(2)
        self._below = np.zeros((len(self._lows), 2))
        #: ΣL², ΣR², ΣLR.
        self._lr = np.zeros(3)
        #: Les bandes se coupent dans le milieu seul (une voie) : leur
        #: niveau est celui du mono.
        self._split = mixdsp.crossover_state()[:, :1].copy()
        self._window = int(round(RANGE_WINDOW * SR))
        self._sum = np.zeros(3)
        self._count = 0
        #: La puissance de chaque bande dans chaque fenêtre de 400 ms.
        self._windows: list[np.ndarray] = []
        self._peak = 0.0

    def feed(self, x: np.ndarray, machine: np.ndarray) -> None:
        """Une tranche : l'entrée de la chaîne et la sortie du Deluge, en
        ``(2, n)``."""
        x = np.asarray(x, dtype=np.float64)
        n = x.shape[1]
        if n == 0:
            return
        self._level.feed(x)
        self._spectrum.feed(x)
        ms = np.vstack([(x[0] + x[1]) / 2.0, (x[0] - x[1]) / 2.0])
        self._energy += np.einsum("ij,ij->i", ms, ms)
        for rank, coefs in enumerate(self._lows):
            low = mixdsp.filter_block(ms, coefs, self._low_states[rank])
            self._below[rank] += np.einsum("ij,ij->i", low, low)
        self._lr += (float(np.dot(x[0], x[0])), float(np.dot(x[1], x[1])),
                     float(np.dot(x[0], x[1])))
        bands = mixdsp.split3(ms[:1], INPUT_SPLIT[0], INPUT_SPLIT[1],
                              self._split)
        power = np.vstack([np.square(band[0]) for band in bands])
        start = 0
        while start < n:
            take = min(self._window - self._count, n - start)
            self._sum += power[:, start:start + take].sum(axis=1)
            self._count += take
            start += take
            if self._count == self._window:
                self._windows.append(self._sum / self._window)
                self._sum, self._count = np.zeros(3), 0
        self._peak = max(self._peak, float(np.max(np.abs(machine))))

    def _bands(self) -> tuple[tuple, tuple]:
        """Le niveau fort et la plage de chaque bande."""
        if not self._windows:
            return (FLOOR,) * 3, (0.0,) * 3
        levels = 10.0 * np.log10(np.maximum(np.array(self._windows), 1e-12))
        strong, ranges = [], []
        for rank in range(3):
            column = levels[:, rank]
            if column.max() <= FLOOR:
                strong.append(FLOOR)
                ranges.append(0.0)
                continue
            kept = column[column > column.max() - RANGE_GATE]
            strong.append(float(np.percentile(kept, RANGE_HIGH)))
            ranges.append(float(np.percentile(kept, RANGE_HIGH)
                                - np.percentile(kept, RANGE_LOW))
                          if kept.size >= 3 else 0.0)
        return tuple(strong), tuple(ranges)

    def result(self, sections=None, end: int | None = None
               ) -> InputMeasure:
        """Ce que l'entrée a donné ; ``sections`` : la trame où commence
        chacune, ``end`` celle où le morceau finit."""
        mid, side = (float(v) for v in self._energy)
        total = mid + side
        dc = float(self._below[0].sum())
        low_mid, low_side = (float(v) for v in self._below[2])
        ll, rr, lr = (float(v) for v in self._lr)
        if ll > 0.0 and rr > 0.0:
            corr = lr / math.sqrt(ll * rr)
        else:
            corr = 1.0 if ll == rr == 0.0 else 0.0
        strong, ranges = self._bands()
        return InputMeasure(
            dc=_share(dc, total),
            infra=_share(float(self._below[1].sum()) - dc, total),
            low_side=_share(low_side, low_mid + low_side),
            side=_share(side - low_side,
                        (mid - low_mid) + (side - low_side)),
            corr=corr, bands=strong, ranges=ranges,
            spectrum=_spectrum(self._spectrum),
            integrated=self._level.integrated(),
            true_peak=self._level.true_peak_db(),
            machine_peak=_db(self._peak),
            sections=(() if sections is None
                      else self._level.section_levels(sections, end)))


def _song_pass(tracks: dict, mix: Mix, bpm: float, audible, source,
               should_stop, progress, keep: bool, sections=None,
               inputs: bool = True):
    """Le morceau entier mélangé par le moteur, tranche après tranche :
    ``(mesure, son)`` — le son seulement si ``keep`` —, ou ``None`` si
    l'arrêt est demandé. ``inputs`` : mesurer aussi l'entrée du master du
    fichier ; ``sections`` : la trame où commence chacune."""
    frames = max((int(audio.shape[0]) for audio in tracks.values()),
                 default=0)
    engine = Engine()
    engine.load(tracks, frames, False, bpm)
    engine.set_mix(mix, audible, source)
    if inputs:
        engine.input_meter = _InputMeter()
    level, bands = loudness.Integrator(SR), loudness.BandMeter(SR)
    lag = mixdsp.Limiter.LOOKAHEAD
    expected = float(max(1, frames + lag))
    made, held = 0, []
    pieces: list | None = [] if keep else None
    while True:
        if should_stop is not None and should_stop():
            return None
        block = engine._block()
        if block is None:
            break
        # Le limiteur rend le son cinq millisecondes plus tard : ce silence
        # de tête n'est pas du morceau.
        piece = block[max(0, lag - made):]
        made += block.shape[0]
        level.feed(piece.T)
        bands.feed(piece.T)
        if pieces is not None and piece.shape[0]:
            pieces.append(piece)
        meters = engine.meters()
        if meters.master_peak > FLOOR:
            held.append(meters.limiter)
        if progress is not None:
            progress(min(1.0, made / expected))
    measure = SongMeasure(
        level.integrated(), level.true_peak_db(), level.loudness_range(),
        float(np.mean(held)) if held else 0.0, level.seconds(),
        _spectrum(bands),
        input=(None if engine.input_meter is None
               else engine.input_meter.result(sections, frames)),
        sections=(() if sections is None
                  else level.section_levels(sections, frames)),
        refs={uid: state.ref for uid, state in engine._strips.items()})
    if pieces is None:
        return measure, None
    return measure, (np.ascontiguousarray(np.concatenate(pieces)) if pieces
                     else np.zeros((0, 2), dtype=np.float32))


def measure_song(tracks: dict, mix: Mix, bpm: float = 120.0, audible=None,
                 source: int | None = None, should_stop=None, progress=None,
                 sections=None, inputs: bool = True) -> SongMeasure | None:
    """Mélange le morceau entier par le moteur — le son même de l'écoute
    et de l'export — et le mesure au passage, sans le garder : niveau
    intégré, crête vraie, plage, travail du limiteur, spectre ; et, si
    ``inputs``, l'entrée du master du fichier (:class:`InputMeasure`).
    ``sections`` : la trame où commence chacune — le niveau court de
    chacune, à l'entrée et à la sortie.

    ``should_stop`` : consulté à chaque tranche ; vrai, la mesure s'arrête
    et rend ``None``. ``progress(part)`` : de 0 à 1."""
    done = _song_pass(tracks, mix, bpm, audible, source, should_stop,
                      progress, keep=False, sections=sections, inputs=inputs)
    return None if done is None else done[0]


def master_song(tracks: dict, mix: Mix, bpm: float = 120.0, audible=None,
                source: int | None = None, should_stop=None, progress=None,
                sections=None) -> tuple[np.ndarray, SongMeasure] | None:
    """Le morceau fini, en un passage : ``(son, mesure)`` — le son que
    :func:`bounce` rend, ``(n, 2)`` en ``float32``, et la mesure que
    :func:`measure_song` en donne — sans l'entrée de la chaîne, que l'export
    ne lit pas. C'est ce que l'export écrit, et ce qu'il annonce. ``None``
    si l'arrêt est demandé."""
    done = _song_pass(tracks, mix, bpm, audible, source, should_stop,
                      progress, keep=True, sections=sections, inputs=False)
    return None if done is None else (done[1], done[0])


def reach_target(tracks: dict, mix: Mix, bpm: float, target: float,
                 audible=None, source: int | None = None, should_stop=None,
                 progress=None) -> float | None:
    """Le niveau à pousser dans le limiteur du master du fichier
    (``AudioMaster.drive``, en dB) pour que le morceau entier atteigne
    ``target`` LUFS — sur une copie de la
    console, en trois mesures au plus : loin du plafond, un décibel poussé
    est un décibel de niveau, et la deuxième mesure le vérifie ; quand le
    limiteur retient, elle dit de combien, et la troisième vérifie.

    ``None`` si l'arrêt est demandé ; le niveau de départ si rien ne
    sonne."""
    trial = copy.deepcopy(mix)
    drive = float(trial.master.audio.drive)
    previous = None                 # (niveau poussé, niveau lu) d'avant
    for step in range(3):
        # Le niveau seul : l'entrée de la chaîne n'y sert pas.
        measured = measure_song(
            tracks, trial, bpm, audible, source, should_stop,
            None if progress is None
            else lambda part, s=step: progress((s + part) / 3.0),
            inputs=False)
        if measured is None:
            return None
        gap = float(target) - measured.integrated
        if not math.isfinite(gap) or abs(gap) <= 0.1:
            break
        # Ce qu'un décibel poussé donne de niveau : un, tant que le limiteur
        # ne retient rien ; moins ensuite.
        slope = 1.0
        if previous is not None and abs(drive - previous[0]) > 0.05:
            slope = min(1.0, max(0.25, (measured.integrated - previous[1])
                                 / (drive - previous[0])))
        previous = (drive, measured.integrated)
        pushed = min(max(drive + gap / slope, DRIVE_MIN), DRIVE_MAX)
        if pushed == drive:
            break                   # en butée : rien de plus à essayer
        drive = trial.master.audio.drive = pushed
    return round(drive, 1)


def reference_measure(path) -> SongMeasure:
    """Mesure un morceau de référence — un fichier audio de son choix,
    WAV, AIFF, MP3, FLAC ou Ogg, à sa fréquence et à ses voies : niveau,
    crête vraie, plage, spectre. Rien n'en est gardé que ces chiffres.
    ``ValueError`` s'il ne se lit pas."""
    from pathlib import Path

    from . import compressed, wav

    source = Path(path)
    if source.suffix.lower() in compressed.EXTENSIONS:
        audio, sr = compressed.read(source)
    else:
        audio, sr = wav.read(source)
    if sr <= 0 or audio.shape[0] == 0:
        raise ValueError(tr("ce fichier ne se lit pas comme un son"))
    level, bands = loudness.Integrator(sr), loudness.BandMeter(sr)
    step = 1 << 18
    for start in range(0, audio.shape[0], step):
        piece = np.asarray(audio[start:start + step], dtype=np.float64).T
        level.feed(piece)
        bands.feed(piece)
    return SongMeasure(level.integrated(), level.true_peak_db(),
                       level.loudness_range(), 0.0, level.seconds(),
                       _spectrum(bands))
