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
from . import dsp, loudness, mixdsp

__all__ = ["SR", "TARGETS", "Strip", "Space", "Master", "Mix", "Meters",
           "Engine", "bounce", "live", "prepare", "reference_level", "fold",
           "pan_gains",
           "SongMeasure", "measure_song", "master_song", "reach_target",
           "reference_measure",
           "GAIN_FLOOR", "GAIN_MAX", "DUCK_DB", "DRIVE_MIN", "DRIVE_MAX"]

SR = mixdsp.SR

#: Les destinations d'un morceau fini, et le niveau intégré que chacune
#: vise, en LUFS : l'écoute en ligne (les plateformes ramènent tout à −14),
#: le club, un mastering qui garde sa dynamique ; « libre » ne vise rien.
TARGETS: dict[str, float | None] = {
    "streaming": -14.0, "club": -9.0, "dynamique": -18.0, "libre": None}

#: La course du niveau d'une tranche, en dB : tout en bas, le silence.
GAIN_FLOOR, GAIN_MAX = -60.0, 12.0
#: Ce que la pompe retire au plus, bouton à fond.
DUCK_DB = 12.0
#: La course du niveau poussé dans le limiteur (``Master.drive``), en dB.
DRIVE_MIN, DRIVE_MAX = -12.0, 18.0
#: La relâche de la pompe : une double croche, entre ces deux bornes (ms).
_DUCK_RELEASE = (80.0, 200.0)
#: Ce qu'un vumètre lit quand rien ne sonne.
FLOOR = -120.0
#: La plus longue queue qu'une lecture sans boucle laisse à ses retours :
#: un écho qui n'en finit pas est coupé là.
_TAIL_SECONDS = 8.0


@dataclass
class Strip:
    """La tranche d'une piste. Tout au neutre : le son passe tel quel."""

    gain: float = 0.0           # dB, de −60 (silence) à +12
    pan: float = 0.0            # −1 (gauche) à +1 (droite)
    low_cut: float = 0.0        # Hz ; 0 : éteint
    low: float = 0.0            # dB à 100 Hz
    mid: float = 0.0            # dB
    mid_freq: float = 1000.0    # Hz
    high: float = 0.0           # dB à 8 kHz
    comp: float = 0.0           # 0 à 1 : un seul bouton
    duck: float = 0.0           # 0 à 1 : la pompe
    reverb: float = 0.0         # envoi, 0 à 1
    echo: float = 0.0           # envoi, 0 à 1


@dataclass
class Space:
    """Les deux retours : la réverbération et l'écho."""

    reverb_size: float = 0.5    # 0,3 à 6 s de résonance
    reverb_tone: float = 0.5    # sombre … claire
    echo_time: str = "1/8."     # division calée sur le tempo
    echo_feedback: float = 0.35
    reverb_level: float = 0.0   # dB du retour
    echo_level: float = 0.0


@dataclass
class Master:
    """La sortie."""

    gain: float = 0.0           # dB : la marge, avant tout le reste
    machine: bool = True        # la sortie du Deluge
    tone: float = 0.0           # −1 sombre … +1 brillant
    glue: float = 0.0           # 0 à 1 : la colle
    width: float = 1.0          # 0 mono … 1 tel quel … 2
    target: str = "streaming"   # une clé de TARGETS
    drive: float = 0.0          # dB poussés dans le limiteur
    ceiling: float = -1.0       # dBTP
    reference: str = ""         # un morceau de référence, ou rien


@dataclass
class Mix:
    """Les réglages de la console d'un projet."""

    strips: dict[int, Strip] = field(default_factory=dict)
    space: Space = field(default_factory=Space)
    master: Master = field(default_factory=Master)

    def strip(self, uid: int) -> Strip:
        """La tranche de la piste ``uid`` — créée au neutre s'il n'y en a
        pas encore."""
        return self.strips.setdefault(int(uid), Strip())

    def neutral(self) -> bool:
        """Rien n'est réglé : le studio joue ce que joue le Deluge."""
        return (all(strip == Strip() for strip in self.strips.values())
                and self.space == Space() and self.master == Master())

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
    #: Crête du retour de la réverbération, de celui de l'écho.
    returns: tuple[float, float] = (FLOOR, FLOOR)
    master_peak: float = FLOOR
    #: Niveau momentané et niveau court de la sortie, en LUFS.
    momentary: float = float("-inf")
    short: float = float("-inf")
    #: Piste -> ce que son compresseur retient, en dB.
    comp: dict[int, float] = field(default_factory=dict)
    #: Ce que retient le limiteur, en dB.
    limiter: float = 0.0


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
    # Du son : un envoi qui ne porte que du silence ne nourrit pas les
    # retours, et leurs boucles resteraient à charger.
    tracks = {uid: (rng.standard_normal((frames, 2)) * 0.05)
              .astype(np.float32) for uid in (1, 2)}
    mix = Mix()
    for uid in tracks:
        mix.strips[uid] = Strip(pan=0.2, low_cut=80.0, low=1.0, mid=-1.0,
                                high=1.0, comp=0.5, duck=0.5, reverb=0.5,
                                echo=0.5)
    mix.master = Master(tone=0.2, glue=0.5, width=1.2, drive=1.0)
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

_FLAT_STRIP = mixdsp.strip_eq(0.0, 0.0, 0.0, 1000.0, 0.0)
_FLAT_TILT = mixdsp.tilt(0.0)
_NEUTRAL = Strip()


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

    __slots__ = ("eq", "coefs", "comp", "duck", "left", "right", "reverb",
                 "echo", "ref")

    def __init__(self, ref: float) -> None:
        self.eq = mixdsp.new_state(4)
        self.coefs = _FLAT_STRIP
        self.comp = np.zeros(1)
        self.duck = np.zeros(1)
        #: Les gains du bloc précédent ; ``None`` avant le premier — une
        #: tranche qui commence n'a pas de réglage d'avant d'où glisser :
        #: elle prend ceux de la console tels quels.
        self.left = self.right = None
        self.reverb = self.echo = 0.0
        self.ref = float(ref)


def _ramp(start: float, end: float, slope: np.ndarray):
    """Un gain qui glisse de ``start`` à ``end`` sur le bloc — ou le
    nombre lui-même, s'il ne bouge pas."""
    if start == end:
        return end
    return start + (end - start) * slope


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
        #: Ce qu'un appelant veut voir passer, tranche de calcul après
        #: tranche de calcul (:func:`.mixanalysis.measure`) : ``{clé: [blocs
        #: (2, n)]}`` — chaque piste mélangée, **après sa tranche** ; pour
        #: une piste qui pompe, ``(piste, "unducked")`` : la même, telle
        #: qu'elle en sortirait sans sa pompe ; puis ``"sum"``, le mélange
        #: et ses retours à la marge de la sortie, et ``"machine"``, ce
        #: qu'en fait la sortie du Deluge quand elle est allumée. ``None`` :
        #: rien n'est gardé.
        self.taps: dict | None = None
        self._reset()

    # -- l'état ------------------------------------------------------------- #

    def _reset(self) -> None:
        """Un moteur qui n'a encore rien joué."""
        self._strips: dict[int, _StripState] = {}
        self._reverb: mixdsp.Reverb | None = None
        self._echo: mixdsp.Echo | None = None
        self._reverb_tail = self._echo_tail = 0
        self._key_state = mixdsp.new_state(2)
        self._key_floor: tuple | None = None
        self._out_gain: float | None = None
        self._machine: dsp.OutputStage | None = None
        self._tilt_state = mixdsp.new_state(2)
        #: Le ton du bloc précédent ; ``None`` avant le premier.
        self._tilt: np.ndarray | None = None
        self._glue_state = np.zeros(1)
        self._width_state = mixdsp.width_state()
        self._limiter: mixdsp.Limiter | None = None
        self._ceiling: float | None = None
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
            self._key_floor = None
            self._done = False

    def replace(self, uid: int, audio) -> None:
        """Une piste recalculée prend la place de l'ancienne, sans que la
        lecture bouge."""
        with self._lock:
            self._tracks[uid] = audio
            self._state(uid).ref = reference_level(audio)
            if uid == self._source:
                self._key_floor = None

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

    def _floor(self, source: int) -> float:
        """Le plancher de la pompe : 18 dB sous le niveau du grave de la
        batterie quand elle frappe fort — à ce niveau, la pompe est
        entière."""
        if self._key_floor is None or self._key_floor[0] != source:
            audio = self._tracks[source]
            # Le début de la piste suffit (30 s) : sans numba, filtrer un
            # morceau entier prendrait plus que le morceau.
            head = np.asarray(audio[:30 * SR], dtype=np.float64).T
            low = mixdsp.low_key(head, mixdsp.new_state(2)) if head.size \
                else head
            self._key_floor = (source, reference_level(low.T)
                               - mixdsp.DUCK_RANGE_DB)
        return self._key_floor[1]

    def _block(self) -> np.ndarray | None:
        """La tranche de calcul suivante, ``(BLOCK, 2)`` — ou ``None`` quand
        une lecture sans boucle a fini : ses pistes sont passées, une
        tranche de plus a vidé le limiteur, et la queue des retours est
        passée elle aussi."""
        n = self.BLOCK
        ended = not self._loop and self._pos >= self._frames
        if ended:
            # Un écho d'une seconde se tait entre deux retours : le silence
            # d'une tranche ne dit pas que la queue est passée, le compte
            # des retours, si.
            sounding = self._reverb_tail > 0 or self._echo_tail > 0
            if self._after and (not sounding
                                or self._after * n > _TAIL_SECONDS * SR):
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
        mix, pos, slope = self._mix, self._pos, self._slope
        audible, source = self._audible, self._source
        meters = Meters(frame=self._made)
        total = np.zeros((2, n))
        to_reverb = to_echo = None

        key = None
        if source in self._tracks and any(
                strip.duck > 0 for strip in mix.strips.values()):
            key = mixdsp.low_key(self._slice(self._tracks[source], pos, n),
                                 self._key_state)
            floor = self._floor(source)
            release = min(max(60000.0 / self._bpm / 4.0, _DUCK_RELEASE[0]),
                          _DUCK_RELEASE[1])

        for uid, audio in self._tracks.items():
            state = self._state(uid)
            strip = mix.strips.get(uid, _NEUTRAL)
            heard = audible is None or uid in audible
            left, right = pan_gains(strip.gain, strip.pan) if heard \
                else (0.0, 0.0)
            fresh = state.left is None
            if fresh:
                state.left, state.right = left, right
            if not (left or right or state.left or state.right):
                # Muette, et elle l'était déjà : rien à calculer.
                meters.strips[uid] = (FLOOR, FLOOR)
                continue
            x = self._slice(audio, pos, n)

            coefs = mixdsp.strip_eq(strip.low_cut, strip.low, strip.mid,
                                    strip.mid_freq, strip.high)
            if fresh:
                state.coefs = coefs
            if not np.array_equal(coefs, state.coefs):
                # L'égaliseur a changé : l'ancien et le nouveau, fondus.
                old = mixdsp.filter_block(x, state.coefs, state.eq.copy())
                new = mixdsp.filter_block(x, coefs, state.eq)
                x = old + (new - old) * slope
                state.coefs = coefs
            elif not np.array_equal(coefs, _FLAT_STRIP):
                x = mixdsp.filter_block(x, coefs, state.eq)

            if strip.comp > 0:
                threshold, ratio, makeup = mixdsp.comp_settings(strip.comp,
                                                                state.ref)
                x, held = mixdsp.compress_block(
                    x, x, threshold, ratio, makeup, mixdsp.COMP_ATTACK_MS,
                    mixdsp.COMP_RELEASE_MS, state.comp)
                meters.comp[uid] = held
            unducked = None
            if strip.duck > 0 and key is not None and uid != source:
                if self.taps is not None:
                    unducked = x
                x = mixdsp.duck_block(x, key, DUCK_DB * min(strip.duck, 1.0),
                                      floor, release, state.duck)

            if not (left == right == state.left == state.right == 1.0):
                gains = (_ramp(state.left, left, slope),
                         _ramp(state.right, right, slope))
                x = np.vstack([x[0] * gains[0], x[1] * gains[1]])
                if unducked is not None:
                    unducked = np.vstack([unducked[0] * gains[0],
                                          unducked[1] * gains[1]])
            state.left, state.right = left, right
            peak = float(np.max(np.abs(x)))
            meters.strips[uid] = (_db(peak), _db(math.sqrt(float(
                np.mean(np.square(x))))))
            total += x
            if self.taps is not None:
                self.taps.setdefault(uid, []).append(x)
                if unducked is not None:
                    self.taps.setdefault((uid, "unducked"), []).append(
                        unducked)

            send = min(max(float(strip.reverb), 0.0), 1.0)
            if fresh:
                state.reverb = send
            if send or state.reverb:
                piece = x * _ramp(state.reverb, send, slope)
                to_reverb = piece if to_reverb is None else to_reverb + piece
                state.reverb = send
            send = min(max(float(strip.echo), 0.0), 1.0)
            if fresh:
                state.echo = send
            if send or state.echo:
                piece = x * _ramp(state.echo, send, slope)
                to_echo = piece if to_echo is None else to_echo + piece
                state.echo = send

        total, meters.returns = self._returns(total, to_reverb, to_echo, n)
        out = self._output(total, meters)
        return out, meters

    def _returns(self, total, to_reverb, to_echo, n: int):
        """Les deux retours, ajoutés au mélange ; rend aussi leur crête.
        Un retour qu'on ne nourrit plus est calculé jusqu'à ce que sa queue
        soit passée, puis laissé en paix."""
        space = self._mix.space
        peaks = [FLOOR, FLOOR]
        # Un envoi qui ne porte que du silence — une piste finie, une piste
        # qui se tait — ne nourrit plus rien.
        if to_reverb is not None and not np.any(to_reverb):
            to_reverb = None
        if to_echo is not None and not np.any(to_echo):
            to_echo = None
        if to_reverb is not None or self._reverb_tail > 0:
            if self._reverb is None:
                self._reverb = mixdsp.Reverb()
            self._reverb.set(space.reverb_size, space.reverb_tone)
            wet = self._reverb.process(
                to_reverb if to_reverb is not None else np.zeros((2, n))) \
                * 10.0 ** (float(space.reverb_level) / 20.0)
            if to_reverb is not None:
                self._reverb_tail = 2 + int(
                    (self._reverb.rt60() * 1.5 + 0.1) * SR / n)
            else:
                self._reverb_tail -= 1
            peaks[0] = _db(float(np.max(np.abs(wet))))
            total = total + wet
        if to_echo is not None or self._echo_tail > 0:
            seconds = mixdsp.echo_seconds(space.echo_time, self._bpm)
            feedback = min(max(float(space.echo_feedback), 0.0),
                           mixdsp.ECHO_FEEDBACK_MAX)
            if self._echo is None:
                self._echo = mixdsp.Echo(seconds, feedback)
            self._echo.set(seconds, feedback, 0.5)
            wet = self._echo.process(
                to_echo if to_echo is not None else np.zeros((2, n))) \
                * 10.0 ** (float(space.echo_level) / 20.0)
            if to_echo is not None:
                # Assez de retours pour perdre 60 dB.
                repeats = 1.0 if feedback < 0.01 \
                    else 1.0 + math.log(0.001) / math.log(feedback)
                self._echo_tail = 2 + int(seconds * repeats * SR / n)
            else:
                self._echo_tail -= 1
            peaks[1] = _db(float(np.max(np.abs(wet))))
            total = total + wet
        return total, (peaks[0], peaks[1])

    def _mix_ref(self) -> float:
        """Le niveau du mélange quand il joue fort, estimé des pistes et
        de leurs curseurs : c'est contre lui que la colle pose son seuil."""
        power = 0.0
        for uid, state in self._strips.items():
            if self._audible is not None and uid not in self._audible:
                continue
            gain = _gain(self._mix.strips.get(uid, _NEUTRAL).gain)
            if gain > 0.0 and state.ref > FLOOR:
                power += 10.0 ** (state.ref / 10.0) * gain * gain
        if power <= 0.0:
            return FLOOR
        return 10.0 * math.log10(power) + float(self._mix.master.gain)

    def _output(self, x: np.ndarray, meters: Meters) -> np.ndarray:
        """La sortie : la marge, la sortie du Deluge, le ton, la colle, la
        largeur, le limiteur."""
        master, slope = self._mix.master, self._slope
        gain = _gain(master.gain)
        if self._out_gain is None:
            self._out_gain = gain
        if not (gain == self._out_gain == 1.0):
            x = x * _ramp(self._out_gain, gain, slope)
        self._out_gain = gain
        if self.taps is not None:
            self.taps.setdefault("sum", []).append(np.array(x))

        if master.machine:
            if self._machine is None:
                self._machine = dsp.OutputStage()
            x = self._machine.process(x / dsp.OUTPUT_GAIN)
            if self.taps is not None:
                self.taps.setdefault("machine", []).append(np.array(x))
        else:
            # Rallumée, elle repartira d'une machine au repos.
            self._machine = None

        coefs = mixdsp.tilt(master.tone)
        if self._tilt is None:
            self._tilt = coefs
        if not np.array_equal(coefs, self._tilt):
            old = mixdsp.filter_block(x, self._tilt, self._tilt_state.copy())
            new = mixdsp.filter_block(x, coefs, self._tilt_state)
            x = old + (new - old) * slope
            self._tilt = coefs
        elif not np.array_equal(coefs, _FLAT_TILT):
            x = mixdsp.filter_block(x, coefs, self._tilt_state)

        if master.glue > 0:
            threshold, ratio, makeup = mixdsp.glue_settings(master.glue,
                                                            self._mix_ref())
            x, _held = mixdsp.compress_block(
                x, x, threshold, ratio, makeup, mixdsp.GLUE_ATTACK_MS,
                mixdsp.GLUE_RELEASE_MS, self._glue_state)

        x = mixdsp.width_block(x, master.width, self._width_state)

        if self._limiter is None or self._ceiling != master.ceiling:
            self._limiter = mixdsp.Limiter(master.ceiling)
            self._ceiling = master.ceiling
        x, meters.limiter = self._limiter.process(x, master.drive)

        meters.master_peak = _db(float(np.max(np.abs(x))))
        self._meter.feed(x)
        meters.momentary = self._meter.momentary()
        meters.short = self._meter.short()
        return x


def bounce(tracks: dict, mix: Mix, frames: int | None = None,
           bpm: float = 120.0, audible=None, source: int | None = None,
           loop: bool = False, should_stop=None, progress=None
           ) -> np.ndarray | None:
    """Le mélange calculé d'un seul tenant, ``(n, 2)`` en ``float32`` — le
    son même que le moteur joue par tranches, le retard du limiteur retiré.

    Sans ``loop`` : les ``frames`` trames des pistes (la plus longue, à
    défaut), puis la queue des retours jusqu'à ce qu'elle se taise. Avec :
    ``frames`` trames exactement, prêtes à tourner — c'est le **deuxième**
    tour de la boucle, celui où la queue du premier est déjà là.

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


def _spectrum(bands: loudness.BandMeter) -> tuple:
    return (tuple(float(f) for f in loudness.BANDS),
            tuple(float(level) for level in bands.bands()))


def _song_pass(tracks: dict, mix: Mix, bpm: float, audible, source,
               should_stop, progress, keep: bool):
    """Le morceau entier mélangé par le moteur, tranche après tranche :
    ``(mesure, son)`` — le son seulement si ``keep`` —, ou ``None`` si
    l'arrêt est demandé."""
    frames = max((int(audio.shape[0]) for audio in tracks.values()),
                 default=0)
    engine = Engine()
    engine.load(tracks, frames, False, bpm)
    engine.set_mix(mix, audible, source)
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
    measure = SongMeasure(level.integrated(), level.true_peak_db(),
                          level.loudness_range(),
                          float(np.mean(held)) if held else 0.0,
                          level.seconds(), _spectrum(bands))
    if pieces is None:
        return measure, None
    return measure, (np.ascontiguousarray(np.concatenate(pieces)) if pieces
                     else np.zeros((0, 2), dtype=np.float32))


def measure_song(tracks: dict, mix: Mix, bpm: float = 120.0, audible=None,
                 source: int | None = None, should_stop=None, progress=None
                 ) -> SongMeasure | None:
    """Mélange le morceau entier par le moteur — le son même de l'écoute
    et de l'export — et le mesure au passage, sans le garder : niveau
    intégré, crête vraie, plage, travail du limiteur, spectre.

    ``should_stop`` : consulté à chaque tranche ; vrai, la mesure s'arrête
    et rend ``None``. ``progress(part)`` : de 0 à 1."""
    done = _song_pass(tracks, mix, bpm, audible, source, should_stop,
                      progress, keep=False)
    return None if done is None else done[0]


def master_song(tracks: dict, mix: Mix, bpm: float = 120.0, audible=None,
                source: int | None = None, should_stop=None, progress=None
                ) -> tuple[np.ndarray, SongMeasure] | None:
    """Le morceau fini, en un passage : ``(son, mesure)`` — le son que
    :func:`bounce` rend, ``(n, 2)`` en ``float32``, et la mesure que
    :func:`measure_song` en donne. C'est ce que l'export écrit, et ce qu'il
    annonce. ``None`` si l'arrêt est demandé."""
    done = _song_pass(tracks, mix, bpm, audible, source, should_stop,
                      progress, keep=True)
    return None if done is None else (done[1], done[0])


def reach_target(tracks: dict, mix: Mix, bpm: float, target: float,
                 audible=None, source: int | None = None, should_stop=None,
                 progress=None) -> float | None:
    """Le niveau à pousser dans le limiteur (``Master.drive``, en dB) pour
    que le morceau entier atteigne ``target`` LUFS — sur une copie de la
    console, en trois mesures au plus : loin du plafond, un décibel poussé
    est un décibel de niveau, et la deuxième mesure le vérifie ; quand le
    limiteur retient, elle dit de combien, et la troisième vérifie.

    ``None`` si l'arrêt est demandé ; le niveau de départ si rien ne
    sonne."""
    trial = copy.deepcopy(mix)
    drive = float(trial.master.drive)
    previous = None                 # (niveau poussé, niveau lu) d'avant
    for step in range(3):
        measured = measure_song(
            tracks, trial, bpm, audible, source, should_stop,
            None if progress is None
            else lambda part, s=step: progress((s + part) / 3.0))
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
        drive = trial.master.drive = pushed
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
