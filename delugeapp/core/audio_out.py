# -*- coding: utf-8 -*-
"""Lecture audio d'aperçu (aucune dépendance obligatoire).

Trois backends, choisis automatiquement dans cet ordre :
  * ``sounddevice`` : flux non bloquant à callback, volume, boucle, position ;
  * ``winsound``    : repli Windows (un WAV 16 bits temporaire est écrit) ;
  * ``none``        : silencieux mais non bloquant (l'interface continue de
    fonctionner, la position avance comme si le son était joué).

On lui donne un fichier, un tableau — entier, ou qui s'allonge
(:meth:`Player.play_stream`) — ou une **source** qui fabrique le son à
mesure (:meth:`Player.play_source`) : le moteur de mixage du studio.

La classe :class:`Player` est sûre vis-à-vis des threads : deux verrous sont
utilisés, ``_api_lock`` pour les appels PortAudio (jamais pris par le callback)
et ``_state_lock`` pour l'état partagé avec le callback. L'ordre d'acquisition
est toujours ``_api_lock`` puis ``_state_lock``, ce qui exclut tout interblocage.
"""

from __future__ import annotations

import atexit
import logging
import os
import sys
import tempfile
import threading
import time
from collections import deque
from pathlib import Path

import numpy as np

from ..i18n import tr
from . import wav

log = logging.getLogger(__name__)

__all__ = ["Player"]

# --- Dépendances optionnelles ---------------------------------------------

#: Pourquoi ``sounddevice`` n'a pas pu se charger : ``"absent"`` (paquet
#: non installé), le message de l'erreur (PortAudio introuvable, le cas de
#: l'AppImage sans ``libportaudio2``), ou ``""``.
_SD_PROBLEM = ""

try:                                    # pilote audio temps réel (optionnel)
    import sounddevice as _sd
except ImportError:
    _sd = None
    _SD_PROBLEM = "absent"
except Exception as _exc:               # PortAudio absent ou DLL illisible
    log.info("sounddevice indisponible : %s", _exc)
    _sd = None
    _SD_PROBLEM = str(_exc) or type(_exc).__name__

try:                                    # repli Windows
    import winsound as _winsound
except ImportError:
    _winsound = None

#: Taux d'échantillonnage utilisé quand rien n'est connu.
DEFAULT_SR = 44100


def _as_frames(data) -> np.ndarray:
    """Normalise un tableau en float32 de forme ``(frames, channels)``."""
    a = np.asarray(data)
    if a.dtype.kind in "iu":
        info = np.iinfo(a.dtype)
        if a.dtype.kind == "u":
            mid = (float(info.max) + 1.0) / 2.0
            a = (a.astype(np.float32) - np.float32(mid)) / np.float32(mid)
        else:
            a = a.astype(np.float32) / np.float32(float(info.max) + 1.0)
    else:
        a = a.astype(np.float32, copy=False)
    if a.ndim == 1:
        a = a.reshape(-1, 1)
    elif a.ndim != 2:
        a = a.reshape(a.shape[0], -1)
    a = np.nan_to_num(a, nan=0.0, posinf=1.0, neginf=-1.0)
    return np.ascontiguousarray(a, dtype=np.float32)


def _fit_channels(a: np.ndarray, target: int) -> np.ndarray:
    """Adapte le nombre de canaux (duplication mono, troncature au-delà)."""
    ch = a.shape[1]
    if ch == target:
        return a
    if ch == 1:
        return np.ascontiguousarray(np.repeat(a, target, axis=1))
    if ch > target:
        return np.ascontiguousarray(a[:, :target])
    pad = np.zeros((a.shape[0], target - ch), dtype=np.float32)
    return np.ascontiguousarray(np.concatenate([a, pad], axis=1))


#: Aucun bloc n'est sorti : des niveaux nuls, d'il y a une éternité.
_AU_REPOS = (0.0, 0.0, float("-inf"))


class Player:
    """Lecture d'aperçu d'un échantillon ou d'un tableau numpy.

    Utilise ``sounddevice`` s'il est disponible, sinon ``winsound``
    (WAV 16 bits temporaire), sinon un backend muet mais non bloquant.
    """

    #: Une source se tire par blocs de 2 048 trames (46 ms), avec trois
    #: blocs d'avance sur ce qui sort : assez pour qu'un calcul qui traîne
    #: ne s'entende pas, assez peu pour qu'un geste s'entende aussitôt.
    SOURCE_BLOCK = 2048
    SOURCE_AHEAD = 3
    #: Ce qu'on attend, au plus, le fil d'une source qu'on arrête (s).
    SOURCE_JOIN = 1.0
    #: Passé ce délai (s) sans rappel, les niveaux de sortie ne disent plus
    #: rien : le flux s'est arrêté, ou il n'y en a pas.
    LEVELS_FRESH = 0.25

    def __init__(self) -> None:
        self._api_lock = threading.RLock()      # protège les appels PortAudio
        self._state_lock = threading.RLock()    # partagé avec le callback
        self._volume = 0.8
        self._device_name: str | None = None
        self._device_index: int | None = None
        self._stream = None
        self._stream_sr = 0
        self._stream_ch = 0
        self._stream_dev: int | None = None
        self._data: np.ndarray | None = None
        self._sr = DEFAULT_SR
        self._pos = 0
        self._loop = False
        self._playing = False
        #: Une lecture en flux attend la suite au lieu de finir
        #: (:meth:`play_stream`).
        self._streaming = False
        self._start_time = 0.0
        self._duration = 0.0
        self._tmp_files: list[Path] = []
        self._max_ch_cache: dict[int | None, int] = {}
        #: Lectures jouées en silence, faute de sortie audio.
        self.silent_plays = 0
        #: La source en cours (:meth:`play_source`) ; ce qu'elle a déjà
        #: rendu attend dans une file que le rappel de PortAudio vide.
        self._source = None
        #: Le numéro de la lecture d'une source : un fil resté pris dans une
        #: lecture d'avant ne nourrit pas la suivante.
        self._ticket = 0
        self._queue: deque = deque()
        self._queue_offset = 0      # ce qui est déjà sorti du premier bloc
        self._queued = 0            # trames en attente
        self._source_done = False   # la source a dit qu'elle n'a plus rien
        self._source_out = 0        # trames sorties
        self._source_ch = 2
        self._feeder: threading.Thread | None = None
        #: Rappels servis de silence, faute de son prêt, depuis le début de
        #: la source en cours.
        self.underruns = 0
        #: Les crêtes du dernier bloc sorti — gauche, droite, hors volume
        #: d'écoute — et l'heure du rappel qui l'a écrit
        #: (:meth:`output_levels`). Un seul tuple, posé d'un coup : qui le
        #: lit d'un autre fil ne le voit jamais à moitié changé.
        self._levels: tuple[float, float, float] = _AU_REPOS
        self._backend = self._pick_backend()
        atexit.register(self._shutdown)

    # -- choix du backend ---------------------------------------------------

    @staticmethod
    def _pick_backend() -> str:
        """Détermine le backend utilisable au démarrage."""
        if _sd is not None:
            try:
                devs = _sd.query_devices()
                if any(int(d.get("max_output_channels", 0)) > 0 for d in devs):
                    return "sounddevice"
                log.info("Aucune sortie audio détectée par sounddevice.")
            except Exception as exc:
                log.info("sounddevice inutilisable (%s), repli.", exc)
        if _winsound is not None:
            return "winsound"
        return "none"

    # -- propriétés ---------------------------------------------------------

    @property
    def available(self) -> bool:
        """Vrai si un son peut réellement être entendu."""
        return self._backend != "none"

    def silence_reason(self) -> str:
        """Pourquoi rien ne s'entend, avec le remède ; ``""`` si le son sort.

        Sans sortie, la lecture « joue » en silence pour que l'interface
        suive : c'est cette phrase qui le dit à l'utilisateur.
        """
        if self.available:
            return ""
        if _sd is None and _SD_PROBLEM == "absent":
            return tr("le paquet Python sounddevice n'est pas installé "
                      "(pip install sounddevice)")
        if _sd is None and _SD_PROBLEM:
            if sys.platform.startswith("linux"):
                return tr("la bibliothèque PortAudio manque : installez le "
                          "paquet libportaudio2 (sudo apt install "
                          "libportaudio2), puis relancez l'application")
            return tr("la bibliothèque PortAudio n'a pas pu être chargée "
                      "(%s)") % _SD_PROBLEM
        return tr("aucune sortie audio n'a été trouvée sur cet ordinateur")

    @property
    def backend(self) -> str:
        """Nom du backend : 'sounddevice', 'winsound' ou 'none'."""
        return self._backend

    @property
    def is_playing(self) -> bool:
        """Vrai si une lecture est en cours."""
        with self._state_lock:
            if not self._playing:
                return False
            if self._backend == "sounddevice" or self._source is not None:
                return True
            if self._loop or self._streaming:
                return True
            if self._duration <= 0:
                self._playing = False
                return False
            if (time.monotonic() - self._start_time) >= self._duration:
                self._playing = False
                return False
            return True

    # -- périphériques ------------------------------------------------------

    def devices(self) -> list[str]:
        """Liste des périphériques de sortie disponibles (vide si inconnu)."""
        if _sd is None or self._backend != "sounddevice":
            return []
        try:
            out: list[str] = []
            for d in _sd.query_devices():
                if int(d.get("max_output_channels", 0)) > 0:
                    name = str(d.get("name", "")).strip()
                    if name and name not in out:
                        out.append(name)
            return out
        except Exception as exc:
            log.debug("devices() : %s", exc)
            return []

    def set_device(self, name: str | None) -> None:
        """Choisit le périphérique de sortie (``None`` = celui par défaut)."""
        index: int | None = None
        if name and _sd is not None and self._backend == "sounddevice":
            try:
                devs = list(_sd.query_devices())
                low = name.strip().lower()
                for i, d in enumerate(devs):
                    if int(d.get("max_output_channels", 0)) <= 0:
                        continue
                    if str(d.get("name", "")).strip() == name.strip():
                        index = i
                        break
                if index is None:
                    for i, d in enumerate(devs):
                        if int(d.get("max_output_channels", 0)) <= 0:
                            continue
                        if low in str(d.get("name", "")).strip().lower():
                            index = i
                            break
                if index is None:
                    log.warning("Périphérique audio introuvable : %s", name)
            except Exception as exc:
                log.debug("set_device(%s) : %s", name, exc)
        with self._api_lock:
            changed = (index != self._device_index)
            self._device_name = name or None
            self._device_index = index
            if changed:
                self._close_stream()

    def set_volume(self, v: float) -> None:
        """Règle le volume d'aperçu (0.0 à 2.0, 1.0 = niveau du fichier)."""
        try:
            val = float(v)
        except (TypeError, ValueError):
            return
        val = min(max(val, 0.0), 2.0)
        with self._state_lock:
            self._volume = val

    # -- lecture ------------------------------------------------------------

    def play_file(self, path: Path, loop: bool = False) -> None:
        """Joue un fichier audio. N'échoue jamais bruyamment."""
        p = Path(path)
        self._stop_source()
        try:
            if self._backend == "winsound":
                self._play_file_winsound(p, loop)
                return
            if self._backend == "none":
                info = wav.probe(p)
                self._start_silent(info.duration if info.ok else 0.0, loop)
                return
            data, sr = wav.read(p)
            if sr <= 0 or data.size == 0:
                log.warning("Fichier audio illisible : %s", p)
                self.stop()
                return
            self.play_array(data, sr, loop)
        except Exception:
            log.debug("play_file(%s) : erreur", p, exc_info=True)
            self.stop()

    def play_array(self, data: np.ndarray, sample_rate: int,
                   loop: bool = False) -> None:
        """Joue un tableau numpy (float dans [-1, 1] ou entier)."""
        self._stop_source()
        with self._state_lock:
            self._streaming = False
        try:
            arr = _as_frames(data)
            sr = int(sample_rate) if int(sample_rate) > 0 else DEFAULT_SR
            if arr.shape[0] == 0:
                self.stop()
                return
            if self._backend == "sounddevice":
                self._play_sounddevice(arr, sr, bool(loop))
            elif self._backend == "winsound":
                self._play_winsound_array(arr, sr, bool(loop))
            else:
                self._start_silent(arr.shape[0] / float(sr), bool(loop))
        except Exception:
            log.debug("play_array : erreur", exc_info=True)
            self.stop()

    def replace_array(self, data: np.ndarray, sample_rate: int) -> bool:
        """Remplace ce qui tourne en boucle par un tableau de même durée,
        **sans interrompre la lecture** ; rend vrai si c'est fait.

        Pour l'atelier : on allume un coup pendant que le clip tourne, le
        rendu est refait, et la boucle continue à la même mesure avec le
        nouveau son. Rend faux, sans rien changer, quand rien ne tourne en
        boucle, quand la durée ou la fréquence diffèrent, ou quand la sortie
        ne sait pas échanger (``winsound`` joue un fichier) : l'appelant
        relance alors la lecture avec :meth:`play_array`.
        """
        try:
            arr = _as_frames(data)
        except Exception:
            log.debug("replace_array : tableau illisible", exc_info=True)
            return False
        with self._api_lock:
            with self._state_lock:
                if not self._playing or not self._loop \
                        or int(sample_rate) <= 0:
                    return False
                if self._backend == "none":
                    # Rien ne sort : seule la durée compte, pour que la
                    # position simulée garde son sens.
                    return abs(arr.shape[0] / float(sample_rate)
                               - self._duration) < 1e-3
                current = self._data
                if self._backend != "sounddevice" or current is None \
                        or int(sample_rate) != int(self._sr):
                    return False
                arr = _fit_channels(arr, current.shape[1])
                if arr.shape != current.shape:
                    return False
                # Le rappel de PortAudio lit ``_data`` sous ce même verrou :
                # il reprend au même échantillon, dans le nouveau tableau.
                self._data = arr
                return True

    # -- lecture en flux ---------------------------------------------------

    def play_stream(self, data: np.ndarray, sample_rate: int) -> bool:
        """Commence une lecture qu'on prolongera par :meth:`extend_stream`
        — le début d'un morceau dont la suite se calcule. Arrivée au bout
        de ce qu'elle a, elle attend en silence la suite, jusqu'à
        :meth:`end_stream`. Rend faux, sans rien jouer, quand la sortie ne
        sait pas (``winsound`` joue un fichier entier) : l'appelant attend
        alors la fin du calcul."""
        if self._backend == "winsound":
            return False
        sr = int(sample_rate) if int(sample_rate) > 0 else DEFAULT_SR
        self.play_array(data, sr)
        if self._backend == "winsound":
            # PortAudio a refusé et la lecture a basculé : un fichier joué
            # par winsound ne s'allonge pas.
            self.stop()
            return False
        with self._state_lock:
            self._sr = sr
            self._streaming = bool(self._playing)
            return self._streaming

    def extend_stream(self, data: np.ndarray) -> bool:
        """Ajoute ``data`` au bout de la lecture en flux ; faux si aucune
        ne tourne (arrêtée entre-temps)."""
        try:
            arr = _as_frames(data)
        except Exception:
            log.debug("extend_stream : tableau illisible", exc_info=True)
            return False
        with self._api_lock:
            with self._state_lock:
                if not self._streaming or not self._playing:
                    return False
                current = self._data
                if arr.shape[0] == 0:
                    return True
                if current is None:
                    # Sortie muette : seule la durée compte.
                    self._duration += arr.shape[0] / float(self._sr)
                    return True
            # La copie d'un long tableau se fait hors du verrou que prend le
            # rappel de PortAudio ; seul l'échange se fait dessous. Personne
            # d'autre ne touche à ``_data`` : ``_api_lock`` est tenu.
            longer = np.concatenate([current,
                                     _fit_channels(arr, current.shape[1])])
            with self._state_lock:
                if self._data is not current or not self._streaming:
                    return False
                self._data = longer
                self._duration = longer.shape[0] / float(self._sr)
                return True

    def end_stream(self) -> None:
        """Plus rien ne viendra : la lecture finira au bout de ce qu'elle
        a."""
        with self._state_lock:
            self._streaming = False

    # -- lecture d'une source ----------------------------------------------

    def play_source(self, source, sample_rate: int = DEFAULT_SR) -> bool:
        """Joue une **source** — un objet dont ``read(n)`` rend la suite du
        son, ``(n, 2)`` en flottants, ou ``None`` quand il n'y en a plus :
        le moteur de mixage, qui fabrique le son pendant qu'on règle la
        console.

        Un fil tire la source avec trois blocs d'avance ; le rappel de
        PortAudio ne fait que copier ce qui est prêt, et sort du silence —
        compté dans :attr:`underruns` — si la source a pris du retard. Sans
        sortie audio, elle est tirée au rythme de l'horloge, pour que
        l'écran suive. Rend faux, sans rien jouer, quand la sortie ne sait
        pas (``winsound`` joue un fichier entier ; PortAudio refuse
        d'ouvrir) : l'appelant calcule alors le passage avant de le jouer
        (:meth:`play_array`)."""
        if self._backend == "winsound" \
                or not callable(getattr(source, "read", None)):
            return False
        sr = int(sample_rate) if int(sample_rate) > 0 else DEFAULT_SR
        self._stop_source()
        with self._api_lock:
            heard = self._backend == "sounddevice"
            channels = self._output_channels(2) if heard else 2
            if heard:
                # Ouvrir un flux prend 0,2 s : celui qui est là ressert,
                # s'il convient.
                if (self._stream_sr, self._stream_ch, self._stream_dev) \
                        == (sr, channels, self._device_index):
                    self._stop_stream_only()
                else:
                    self._close_stream()
            with self._state_lock:
                ticket = self._ticket       # neuf : l'arrêt l'a avancé
                self._data = None
                self._loop = False
                self._streaming = False
                self._source = source
                self._source_done = False
                self._source_ch = channels
                self.underruns = 0
                self._sr = sr
                self._start_time = time.monotonic()
                self._playing = True
                if not heard:
                    self.silent_plays += 1
            if heard:
                # L'avance d'abord : le premier rappel ne sort pas du
                # silence.
                while self._feed_once(source, ticket):
                    pass
                if not self._open_source_stream(sr, channels):
                    self._stop_source()
                    with self._state_lock:
                        self._playing = False
                    return False
            thread = threading.Thread(target=self._feed,
                                      args=(source, ticket, heard),
                                      name="source-audio", daemon=True)
            with self._state_lock:
                self._feeder = thread
            thread.start()
        return True

    def source_position(self) -> int:
        """Les trames de la source en cours déjà sorties ; 0 sans source."""
        with self._state_lock:
            return int(self._source_out)

    def _feed_once(self, source, ticket: int) -> bool:
        """Tire un bloc de la source si la file en manque ; rend vrai s'il
        en a tiré un."""
        with self._state_lock:
            if self._source_done \
                    or self._queued >= self.SOURCE_AHEAD * self.SOURCE_BLOCK:
                return False
            channels = self._source_ch
        block = self._read_source(source, self.SOURCE_BLOCK)
        if block is not None:
            block = _fit_channels(block, channels)
        with self._state_lock:
            if self._ticket != ticket:
                return False            # une autre lecture a commencé
            if block is None:
                self._source_done = True
                return False
            self._queue.append(block)
            self._queued += block.shape[0]
            return True

    @staticmethod
    def _read_source(source, frames: int) -> np.ndarray | None:
        """``frames`` trames de la source, ou ``None`` si elle n'a plus rien
        — ou si elle lève : une source en panne se tait, elle ne fait pas
        tomber le fil qui la tire."""
        try:
            data = source.read(frames)
            if data is None:
                return None
            block = _as_frames(data)
        except Exception:      # noqa: BLE001
            log.exception("la source audio a levé : la lecture s'arrête")
            return None
        return block if block.shape[0] else None

    def _feed(self, source, ticket: int, heard: bool) -> None:
        """Le fil d'une source : il tient la file pleine — ou, sans sortie,
        tire la source au rythme de l'horloge."""
        while True:
            if heard:
                self._feed_once(source, ticket)
                with self._state_lock:
                    alive = self._ticket == ticket and not self._source_done
            else:
                alive = self._pull_silently(source, ticket)
            if not alive:
                return
            time.sleep(0.005)

    def _pull_silently(self, source, ticket: int) -> bool:
        """Sans sortie : tire de la source ce que l'horloge a laissé passer,
        et l'oublie. Rend faux quand elle a fini."""
        with self._state_lock:
            due = int((time.monotonic() - self._start_time) * self._sr) \
                - self._source_out
        while due > 0:
            frames = min(due, self.SOURCE_BLOCK)
            block = self._read_source(source, frames)
            with self._state_lock:
                if self._ticket != ticket:
                    return False
                if block is None:
                    self._playing = False
                    return False
                self._source_out += frames
            due -= frames
        return True

    def _copy_source(self, outdata, frames: int) -> bool:
        """Le rappel de PortAudio, pour une source : copie ce qui est prêt,
        complète de silence. Rend vrai quand la source a fini et que tout
        est sorti. Appelé sous ``_state_lock``."""
        vol = np.float32(self._volume)
        filled = 0
        while filled < frames and self._queue:
            block = self._queue[0]
            take = min(frames - filled, block.shape[0] - self._queue_offset)
            outdata[filled:filled + take, :] = \
                block[self._queue_offset:self._queue_offset + take] * vol
            filled += take
            self._queue_offset += take
            if self._queue_offset == block.shape[0]:
                self._queue.popleft()
                self._queue_offset = 0
        self._queued -= filled
        self._source_out += filled
        if filled < frames:
            outdata[filled:, :] = 0.0
            if self._source_done:
                return True
            self.underruns += 1
        return False

    def _open_source_stream(self, sr: int, channels: int) -> bool:
        """Lance le flux PortAudio d'une source — celui qui est ouvert, ou
        un neuf ; faux si PortAudio refuse. Appelé sous ``_api_lock``."""
        try:
            if self._stream is None:
                self._stream = _sd.OutputStream(
                    samplerate=sr, channels=channels, dtype="float32",
                    device=self._device_index, callback=self._callback,
                    finished_callback=self._on_finished)
                self._stream_sr = sr
                self._stream_ch = channels
                self._stream_dev = self._device_index
            self._stream.start()
        except Exception as exc:
            log.warning("Flux audio impossible pour une source : %s", exc)
            self._close_stream()
            return False
        return True

    def _stop_source(self) -> None:
        """Arrête la source en cours, s'il y en a une : son fil ne la tire
        plus — on l'attend une seconde au plus —, la file est vidée."""
        with self._state_lock:
            thread = self._feeder
            self._feeder = None
            self._ticket += 1
            self._source = None
            self._source_out = 0
            self._queue.clear()
            self._queue_offset = 0
            self._queued = 0
        if thread is not None:
            thread.join(self.SOURCE_JOIN)

    def stop(self) -> None:
        """Arrête immédiatement la lecture et libère les ressources."""
        self._stop_source()
        with self._api_lock:
            if self._backend == "sounddevice":
                self._close_stream()
            elif self._backend == "winsound" and _winsound is not None:
                try:
                    _winsound.PlaySound(None, _winsound.SND_PURGE)
                except Exception as exc:
                    log.debug("winsound stop : %s", exc)
            with self._state_lock:
                self._playing = False
                self._loop = False
                self._streaming = False
                self._pos = 0
                self._duration = 0.0
            self._levels = _AU_REPOS
            self._purge_temp()

    def position(self) -> float:
        """Secondes écoulées depuis le début de la lecture (0.0 si inconnu)."""
        with self._state_lock:
            if not self._playing:
                return 0.0
            if self._source is not None:
                return float(self._source_out) / float(self._sr)
            if self._backend == "sounddevice":
                if self._sr <= 0:
                    return 0.0
                return float(self._pos) / float(self._sr)
            elapsed = time.monotonic() - self._start_time
            if elapsed < 0:
                return 0.0
            if self._loop and self._duration > 0:
                return float(elapsed % self._duration)
            if self._duration > 0:
                return float(min(elapsed, self._duration))
            return float(elapsed)

    # -- backend sounddevice ------------------------------------------------

    def _play_sounddevice(self, arr: np.ndarray, sr: int, loop: bool) -> None:
        with self._api_lock:
            target_ch = self._output_channels(arr.shape[1])
            arr = _fit_channels(arr, target_ch)
            need_new = (self._stream is None or self._stream_sr != sr
                        or self._stream_ch != target_ch
                        or self._stream_dev != self._device_index)
            if need_new:
                self._close_stream()
            else:
                self._stop_stream_only()
            with self._state_lock:
                self._data = arr
                self._sr = sr
                self._pos = 0
                self._loop = loop
                self._duration = arr.shape[0] / float(sr)
                self._start_time = time.monotonic()
                self._playing = True
            if need_new:
                try:
                    self._stream = _sd.OutputStream(
                        samplerate=sr, channels=target_ch, dtype="float32",
                        device=self._device_index, callback=self._callback,
                        finished_callback=self._on_finished)
                    self._stream_sr = sr
                    self._stream_ch = target_ch
                    self._stream_dev = self._device_index
                except Exception as exc:
                    log.warning("Ouverture du flux audio impossible : %s", exc)
                    self._stream = None
                    with self._state_lock:
                        self._playing = False
                    self._fallback_after_failure(arr, sr, loop)
                    return
            try:
                self._stream.start()
            except Exception as exc:
                log.warning("Démarrage du flux audio impossible : %s", exc)
                self._close_stream()
                with self._state_lock:
                    self._playing = False
                self._fallback_after_failure(arr, sr, loop)

    def _output_channels(self, wanted: int) -> int:
        """Nombre de canaux à ouvrir pour le périphérique courant (mis en cache)."""
        dev = self._device_index
        maxi = self._max_ch_cache.get(dev)
        if maxi is None:
            maxi = 2
            if _sd is not None:
                try:
                    info = _sd.query_devices(dev if dev is not None else None, "output")
                    maxi = max(1, int(info.get("max_output_channels", 2)))
                except Exception:
                    maxi = 2
            self._max_ch_cache[dev] = maxi
        return max(1, min(max(wanted, 1), maxi, 2))

    def _callback(self, outdata, frames, time_info, status) -> None:
        """Callback PortAudio : ne prend que ``_state_lock`` (jamais bloquant).

        Il remplit le bloc (:meth:`_fill`), puis relève ce qu'il y a mis —
        aussi quand il arrête le flux : le dernier bloc d'un son compte."""
        try:
            self._fill(outdata, frames, status)
        finally:
            self._tap(outdata)

    def _tap(self, outdata) -> None:
        """Relève les crêtes du bloc qui sort, ramenées au niveau du son
        avant le volume d'écoute. Ne lève jamais : une mesure ne coupe pas
        le son. Volume à zéro, rien ne sort et rien ne se lit — la division
        le dit d'elle-même."""
        try:
            vol = float(self._volume)
            # Colonne par colonne, sans tableau intermédiaire : 5 µs de plus
            # par rappel, mesuré contre l'ancien code — moitié moins que
            # ``abs().max(axis=0)``.
            gauche, droite = outdata[:, 0], outdata[:, -1]
            self._levels = (
                max(float(gauche.max()), -float(gauche.min())) / vol,
                max(float(droite.max()), -float(droite.min())) / vol,
                time.monotonic())
        except Exception:      # noqa: BLE001
            self._levels = _AU_REPOS

    def output_levels(self) -> tuple[float, float]:
        """Les crêtes — gauche, droite, en linéaire — du dernier bloc sorti,
        ramenées au niveau du son avant le volume d'écoute : c'est le son
        qu'on mesure, pas le bouton de volume.

        ``(0.0, 0.0)`` à l'arrêt, sans flux (``winsound``, sortie muette),
        ou quand le dernier bloc date de plus de :attr:`LEVELS_FRESH`."""
        gauche, droite, quand = self._levels
        if time.monotonic() - quand > self.LEVELS_FRESH:
            return (0.0, 0.0)
        return (gauche, droite)

    def _fill(self, outdata, frames, status) -> None:
        """Le corps du rappel : écrit dans ``outdata`` ce qui doit sortir, et
        lève ``CallbackStop`` quand la lecture est finie."""
        if status:
            log.debug("état du flux audio : %s", status)
        over = False
        with self._state_lock:
            from_source = self._source is not None and self._playing
            if from_source:
                # Une source : son fil a préparé le son, on le copie.
                over = self._copy_source(outdata, frames)
                if over:
                    self._playing = False
        if from_source:
            if over:
                raise _sd.CallbackStop()
            return
        done = False
        with self._state_lock:
            data = self._data
            if data is None or not self._playing:
                outdata[:] = 0.0
                raise _sd.CallbackStop()
            n = data.shape[0]
            pos = self._pos
            vol = np.float32(self._volume)
            loop = self._loop
            filled = 0
            while filled < frames:
                if pos >= n:
                    if loop and n > 0:
                        pos = 0
                    else:
                        break
                take = min(frames - filled, n - pos)
                outdata[filled:filled + take, :] = data[pos:pos + take] * vol
                pos += take
                filled += take
            if filled < frames:
                outdata[filled:, :] = 0.0
                # En flux, la suite se calcule encore : on attend en silence.
                done = not self._streaming
            self._pos = pos
            if done:
                self._playing = False
        if done:
            raise _sd.CallbackStop()

    def _on_finished(self) -> None:
        """Appelé par PortAudio quand le flux s'arrête."""
        with self._state_lock:
            self._playing = False

    @staticmethod
    def _hush(stream) -> None:
        """Fait taire un flux tout de suite. ``stop`` laisse finir ce qui
        attend dans ses tampons — 0,2 s mesurés, que l'interface passait à
        attendre à chaque arrêt et à chaque écoute relancée ; ``abort`` les
        jette (9 ms)."""
        (getattr(stream, "abort", None) or stream.stop)()

    def _stop_stream_only(self) -> None:
        """Arrête le flux sans le fermer (réutilisation immédiate)."""
        stream = self._stream
        if stream is None:
            return
        try:
            self._hush(stream)
        except Exception as exc:
            log.debug("stop du flux : %s", exc)
            self._close_stream()

    def _close_stream(self) -> None:
        """Ferme le flux courant (appelé hors de ``_state_lock``)."""
        stream = self._stream
        self._stream = None
        self._stream_sr = 0
        self._stream_ch = 0
        self._stream_dev = None
        if stream is None:
            return
        try:
            self._hush(stream)
        except Exception as exc:
            log.debug("arrêt du flux : %s", exc)
        try:
            stream.close()
        except Exception as exc:
            log.debug("fermeture du flux : %s", exc)

    def _fallback_after_failure(self, arr: np.ndarray, sr: int, loop: bool) -> None:
        """Bascule vers winsound (ou le silence) si PortAudio refuse de jouer."""
        if _winsound is not None:
            log.info("Bascule du backend audio vers winsound.")
            self._backend = "winsound"
            self._play_winsound_array(arr, sr, loop)
        else:
            self._backend = "none"
            self._start_silent(arr.shape[0] / float(sr), loop)

    # -- backend winsound ---------------------------------------------------

    def _play_file_winsound(self, p: Path, loop: bool) -> None:
        """Joue un fichier via winsound, en le convertissant si nécessaire."""
        info = wav.probe(p)
        if not info.ok:
            log.warning("Fichier audio illisible : %s (%s)", p, info.error)
            self.stop()
            return
        with self._state_lock:
            vol = self._volume
        direct = (info.fmt == "pcm" and info.bit_depth == 16
                  and info.channels <= 2 and abs(vol - 1.0) < 0.01
                  and p.suffix.lower() == ".wav")
        if direct:
            self._winsound_play_path(p, loop, info.duration, temporary=False)
            return
        data, sr = wav.read(p)
        if sr <= 0 or data.size == 0:
            log.warning("Fichier audio illisible : %s", p)
            self.stop()
            return
        self._play_winsound_array(data, sr, loop)

    def _play_winsound_array(self, arr: np.ndarray, sr: int, loop: bool) -> None:
        """Écrit un WAV 16 bits temporaire puis le joue."""
        arr = _as_frames(arr)
        with self._state_lock:
            vol = np.float32(self._volume)
        out = np.clip(arr * vol, -1.0, 1.0).astype(np.float32)
        tmp = self._new_temp_path()
        try:
            wav.write(tmp, out, sr, 16)
        except Exception as exc:
            log.warning("Écriture du fichier d'aperçu impossible : %s", exc)
            self.stop()
            return
        self._winsound_play_path(tmp, loop, out.shape[0] / float(sr), temporary=True)

    def _winsound_play_path(self, p: Path, loop: bool, duration: float,
                            temporary: bool) -> None:
        """Lance ``winsound.PlaySound`` en mode asynchrone."""
        if _winsound is None:
            self._start_silent(duration, loop)
            return
        flags = _winsound.SND_FILENAME | _winsound.SND_ASYNC | _winsound.SND_NODEFAULT
        if loop:
            flags |= _winsound.SND_LOOP
        with self._api_lock:
            try:
                _winsound.PlaySound(None, _winsound.SND_PURGE)
            except Exception:
                pass
            self._purge_temp(keep=p if temporary else None)
            if temporary:
                self._tmp_files.append(p)
            try:
                _winsound.PlaySound(str(p), flags)
            except Exception as exc:
                log.warning("Lecture winsound impossible : %s", exc)
                self._start_silent(duration, loop)
                return
            with self._state_lock:
                self._data = None
                self._sr = DEFAULT_SR
                self._pos = 0
                self._loop = bool(loop)
                self._duration = float(max(0.0, duration))
                self._start_time = time.monotonic()
                self._playing = True

    # -- backend silencieux -------------------------------------------------

    def _start_silent(self, duration: float, loop: bool) -> None:
        """Simule une lecture : non bloquante, position cohérente, aucun son.

        Chaque lecture muette est comptée (:attr:`silent_plays`) : la fenêtre
        principale le lit, et dit pourquoi rien ne s'entend.
        """
        with self._state_lock:
            self.silent_plays += 1
            self._data = None
            self._pos = 0
            self._loop = bool(loop)
            self._duration = float(max(0.0, duration))
            self._start_time = time.monotonic()
            self._playing = self._duration > 0.0 or bool(loop)

    # -- fichiers temporaires ----------------------------------------------

    def _new_temp_path(self) -> Path:
        """Chemin d'un nouveau WAV temporaire d'aperçu."""
        d = Path(tempfile.gettempdir()) / "Noctiluca"
        try:
            d.mkdir(parents=True, exist_ok=True)
        except OSError:
            d = Path(tempfile.gettempdir())
        return d / ("apercu_%d_%d.wav" % (os.getpid(), int(time.monotonic() * 1000)))

    def _purge_temp(self, keep: Path | None = None) -> None:
        """Supprime les WAV temporaires qui ne servent plus."""
        rest: list[Path] = []
        for f in self._tmp_files:
            if keep is not None and f == keep:
                rest.append(f)
                continue
            try:
                f.unlink()
            except OSError:
                rest.append(f)               # encore verrouillé : plus tard
        self._tmp_files = rest

    def _shutdown(self) -> None:
        """Nettoyage à la fermeture de l'application."""
        try:
            self.stop()
        except Exception:
            pass
        try:
            self._purge_temp()
        except Exception:
            pass
