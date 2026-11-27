# Mixer, masteriser, sortir (chantier 2) — plan de réalisation

> **Pour qui exécute :** le plan se suit tâche par tâche (`superpowers:executing-plans`), dans
> cette session, sans sous-agent. Les cases `- [ ]` se cochent au fur et à mesure.

**But :** mener le morceau structuré jusqu'au fichier audio fini — une console qui répond
pendant l'écoute, un mastering mesuré, et un guide qui tient le mixage en cinq points.

**Architecture :** le son d'abord, sans Qt — des traitements « un bloc, un état »
(`core/mixdsp.py`, `core/loudness.py`), un moteur qui mélange par tranches des pistes déjà
calculées (`core/mixer.py`), les pistes brutes du chemin vérifié contre la machine
(`atelier.raw_tracks`), un lecteur nourri par un fil (`Player.play_source`) — puis l'écran
(`ui/widgets/console.py`, les étapes Mixer, Masteriser, Sortir), puis le guide
(`core/mixanalysis.py`, `core/guide/mixing.py`).

**Outils :** Python 3.13, PyQt6, numpy, numba quand il est là ; `unittest` et `pytest` ;
**aucun paquet nouveau**.

**Conception :** `docs/superpowers/specs/2026-11-25-studio-chantier-2-mixer-masteriser-sortir-design.md`

## Contraintes de tout le plan

* Celles du chantier 1 : français partout (docstrings, commentaires, noms de tests ;
  identifiants en ASCII) ; tout texte visible par `tr()` / `N_()` / `plural()`, sa traduction
  dans `delugeapp/i18n/en/` ; toute commande neuve expliquée dans `ui/aide.py` et citée sous
  son libellé exact dans les deux manuels ; un test d'interface **clique** ; chaque correctif
  retiré une fois (`.superpowers/outils/mutation.py`) ; aucune écriture sur la carte sans plan
  montré ; fichiers en CRLF, aucun correctif par heredoc (`remplace.py`) ; de 980 × 640 à
  1 920 px sans barre horizontale, chaque écran regardé en PNG ; **pas de commit**, un
  instantané par tâche (`instantane.py`).
* Une boucle échantillon par échantillon est une `dsp._Boucle` : compilée par numba, la même
  en Python sans lui. **Le même son dans les deux cas** — chaque traitement a un test qui le
  rejoue avec `dsp._compiled = False`.
* Tout traitement est « un bloc, un état » : rejoué par blocs de 64, de 1 024 ou d'un seul
  tenant, il rend **les mêmes échantillons** — un test par traitement.
* Le fil de l'interface ne calcule pas de son : `Page.run`, progression, arrêt.
* Fréquence : 44 100 Hz partout ; un signal du moteur est un tableau `(2, n)` de `float64`
  dans les traitements, `(n, 2)` de `float32` aux frontières (pistes, lecteur, fichiers).
* Unité : 1,0 = la pleine échelle de la sortie de la machine (piste brute ×
  `dsp.OUTPUT_GAIN`).
* Mesures sur sa carte et son brouillon : scripts du scratchpad, carte fantôme, lecture
  seule, empreintes avant et après ; `NOCTILUCA_CONFIG` détourné avant tout import.
* Suite complète : `python -m pytest tests -q` ; registre :
  `.superpowers/sdd/2026-11-25-studio-chantier-2/progress.md`.

## Ce que la relecture doit viser

1. **Rien ne sonne** (projet vide, toutes les pistes muettes, section sans clip) aux étapes
   Mixer et Masteriser et à l'export : rien ne lève, l'écran et le plan le disent — tâches 6,
   11, 13.
2. **Un brouillon d'avant ce chantier** (sans `mix`) et **un projet dont on retire une piste
   mixée** : console au neutre pour le premier, tranche orpheline oubliée pour le second —
   tâches 6 et 11.
3. **Sans numba**, et **sans sortie audio ou sous `winsound`** : l'écoute passe par le calcul
   d'avance, le même son ; `play_source` rend faux sans rien casser — tâches 8 et 10.
4. **Une piste recalculée pendant l'écoute en direct**, de la même longueur ou non : la
   boucle continue, ou repart proprement — tâches 6 et 10.
5. **L'export vers un fichier qui existe ou un dossier où l'on ne peut pas écrire** : rien
   n'est remplacé sans le dire, l'échec se dit sans laisser de fichier tronqué — tâche 13.

---

## A. Le son

### Tâche 1 — L'égaliseur

**Fichiers :** créer `delugeapp/core/mixdsp.py`, `tests/test_mixdsp.py`.

**Produit :**
```python
SR = 44100
IDENTITY = (1.0, 0.0, 0.0, 0.0, 0.0)                  # b0, b1, b2, a1, a2
def low_cut(freq: float) -> tuple          # passe-haut 12 dB/oct, Q 0,707 ; freq <= 0 : IDENTITY
def low_shelf(freq, gain_db) -> tuple ; def high_shelf(freq, gain_db) -> tuple   # pente 1
def bell(freq, gain_db, q=0.9) -> tuple
def strip_eq(low_cut_hz, low_db, mid_db, mid_freq, high_db) -> np.ndarray   # (4, 5), 100 Hz et 8 kHz
def tilt(tone: float) -> np.ndarray        # (2, 5) : plateau grave 250 Hz −3·tone dB, aigu 4 kHz +3·tone
def new_state(sections: int) -> np.ndarray              # (2, sections, 2), zéros
def filter_block(x, coefs, state) -> np.ndarray         # (2, n) ; state modifié en place
def response_db(coefs, freqs) -> np.ndarray             # la réponse calculée, en dB
```
Formules de l'*Audio EQ Cookbook* (R. Bristow-Johnson), forme transposée II ; un gain de 0 dB
rend `IDENTITY` exactement.

- [x] Tests (`TestLEgaliseur`) : pour chaque forme, la réponse **mesurée** sur des sinus de
  50, 100, 1 000, 8 000 et 15 000 Hz (1 s, moitié finale) égale `response_db` à 0,1 dB ; un
  passe-haut à 120 Hz perd 12 ± 1 dB à 60 Hz ; `strip_eq(0, 0, 0, 1000, 0)` rend le signal
  **à l'identique** ; par blocs de 64, de 1 024 ou d'un seul tenant, mêmes échantillons ;
  avec `dsp._compiled = False`, mêmes échantillons à 1e-12.

### Tâche 2 — Le compresseur et la pompe

**Fichiers :** `core/mixdsp.py`, `tests/test_mixdsp.py`.

**Produit :**
```python
def comp_settings(amount: float, ref_db: float) -> tuple[float, float, float]
    # seuil = ref − 6 − 18·amount ; taux = 1 + 3·amount ; rattrapage = (ref − seuil)·(1 − 1/taux)/2
def compress_block(x, key, threshold_db, ratio, makeup_db, attack_ms, release_ms,
                   state, knee_db=6.0) -> tuple[np.ndarray, float]   # (sortie, réduction max en dB)
def duck_block(x, key_low, depth_db, floor_db, release_ms, state) -> np.ndarray
def low_key(x, state) -> np.ndarray         # le grave (< 150 Hz, 24 dB/oct) qui commande la pompe
```
Détection de crête liée (le plus fort des deux canaux de `key`), en dB ; `state` : un tableau
d'un flottant (l'enveloppe). `amount = 0` → taux 1 : le signal ressort **à l'identique**. La
pompe : réduction `depth_db · clip((enveloppe − floor_db) / 18, 0, 1)`, attaque 2 ms.

- [x] Tests (`TestLeCompresseur`) : courbe statique — un sinus 6 dB au-dessus du seuil, taux
  4, ressort 1,5 ± 0,3 dB au-dessus (hors genou : essai à +20 dB → +5 ± 0,3) ; sous le seuil
  moins le genou, intact ; attaque : après un saut de +20 dB, 63 % de la réduction en
  10 ± 3 ms ; relâche de même ; `amount = 0` identique ; blocs et sans numba comme en tâche 1.
- [x] Tests (`TestLaPompe`) : une impulsion grave toutes les noires à 120 BPM sur la clé → la
  piste baisse de `depth` ± 1 dB à chaque coup et revient à moins de 1 dB avant le suivant ;
  clé muette → intact.

### Tâche 3 — La réverbération et l'écho

**Fichiers :** `core/mixdsp.py`, `tests/test_mixdsp.py`.

**Produit :**
```python
ECHO_TIMES = {"1/4": 1.0, "1/8.": 0.75, "1/8": 0.5, "1/8T": 1.0 / 3.0, "1/16": 0.25}   # en temps
def echo_seconds(division: str, bpm: float) -> float
class Reverb:
    def __init__(self, size: float = 0.5, tone: float = 0.5) ; def set(self, size, tone)
    def process(self, x) -> np.ndarray      # (2, n) → (2, n), le son réverbéré seul
    def rt60(self) -> float                 # 0,3 · 20^size secondes
class Echo:
    def __init__(self, seconds: float, feedback: float = 0.35, tone: float = 0.5)
    def set(self, seconds, feedback, tone) ; def process(self, x) -> np.ndarray
```
Réverbération : pré-retard 12 ms, deux passe-tout de diffusion, huit lignes à retard
(1 009, 1 151, 1 283, 1 423, 1 567, 1 709, 1 867, 2 003 échantillons) bouclées par une matrice
de Hadamard normée, le gain de chaque ligne `10^(−3·L/(rt60·SR))`, un passe-bas d'un pôle dans
chaque boucle (1,5 kHz à 12 kHz selon `tone`), sorties gauche et droite par signes alternés.
Écho : ping-pong, passe-bas d'un pôle dans la boucle, rétroaction bornée à 0,9.

- [x] Tests (`TestLaReverberation`) : sur une impulsion, la durée de résonance mesurée
  (intégration de Schroeder, −5 à −35 dB) vaut `rt60()` à 25 % près pour `size` 0,2, 0,5 et
  0,9 ; l'énergie reste bornée à `size = 1` (10 s de bruit) ; gauche ≠ droite ; silence en
  entrée après la queue → silence (< −120 dB) ; déterministe ; blocs et sans numba.
- [x] Tests (`TestLEcho`) : une impulsion à gauche revient à droite après `seconds`, à gauche
  après `2·seconds`, chaque retour `feedback` fois le précédent (± 1 dB, `tone = 1`) ;
  `echo_seconds("1/8.", 120) == 0.375` ; blocs et sans numba.

### Tâche 4 — Le niveau : LUFS et crête vraie

**Fichiers :** créer `delugeapp/core/loudness.py`, `tests/test_loudness.py`.

**Produit :**
```python
def k_weighted(x, sr: int = 44100) -> np.ndarray         # (n, 2) ou (2, n) → même forme
def integrated(x, sr: int = 44100) -> float              # LUFS ; −inf (float) sous la porte absolue
def momentary(x, sr=44100) -> np.ndarray ; def short_term(x, sr=44100) -> np.ndarray   # un par 100 ms
def loudness_range(x, sr=44100) -> float                 # LU (EBU Tech 3342)
def oversampled(x, factor: int = 4) -> np.ndarray        # filtre à phase linéaire, 12 passages par zéro
def true_peak_db(x, sr=44100) -> float                   # dBTP, suréchantillonnage 4×
class Meter:                                             # pour le moteur : nourri bloc par bloc
    def feed(self, block) -> None ; def momentary(self) -> float ; def short(self) -> float
```
UIT-R BS.1770-4 : pondération K (plateau +4 dB à 1 682 Hz, Q 0,7072 ; passe-haut 38,1 Hz,
Q 0,5003 — coefficients recalculés pour 44,1 kHz), blocs de 400 ms recouverts aux trois
quarts, porte absolue −70 LUFS, porte relative −10 LU, `−0,691 + 10·log10(Σ)`.

- [x] Tests (`TestLeNiveau`, signaux de la note EBU Tech 3341 refaits en synthèse) : sinus
  stéréo 1 kHz à −23 dBFS, 20 s → −23,0 ± 0,1 LUFS ; à −33 dBFS → −33,0 ± 0,1 ; trois paliers
  −36 / −23 / −36 (10 s, 60 s, 10 s) → −23,0 ± 0,1 (la porte relative) ; −23 puis du silence
  → −23,0 (la porte absolue) ; silence → `-inf` sans rien lever ; un sinus 25 Hz pèse moins
  qu'à 1 kHz de plus de 10 LU.
- [x] Tests (`TestLaCreteVraie`) : sinus à fs/4, phase 45° , crête des échantillons −3,01 dBFS
  → crête vraie 0,0 ± 0,2 dBTP ; un sinus 1 kHz → sa crête, à 0,1 dB.

### Tâche 5 — La sortie : le Deluge par tranches, la colle, la largeur, le limiteur

**Fichiers :** `core/dsp.py` (`output_stage` par tranches), `core/mixdsp.py`,
`tests/test_mixdsp.py`.

**Produit :**
```python
# dsp.py
class OutputStage:                       # dsp.output_stage, son état porté d'un bloc à l'autre
    def __init__(self, compressor: MasterCompressor | None = None)
    def process(self, stereo) -> np.ndarray     # (2, n) échelle entière → (2, n) pleine échelle 1
# mixdsp.py
def glue_settings(amount, ref_db) -> tuple      # seuil = ref − 2 − 8·amount ; taux 1,5 + amount ; rattrapage moitié
def width_block(x, width, state) -> np.ndarray  # côté × width ; sous 120 Hz le côté est retiré ; width == 1 : identique
class Limiter:
    LOOKAHEAD = 220                              # 5 ms
    def __init__(self, ceiling_db: float = -1.0)
    def process(self, x, drive_db: float = 0.0) -> tuple[np.ndarray, float]   # (sortie retardée de LOOKAHEAD, réduction max)
```
Les blocs de `OutputStage` sont ceux du firmware (128) : `process` accepte toute longueur et
garde le reste. Limiteur : gain demandé d'après la **crête vraie** (`loudness.oversampled`,
suréchantillonnage 4×), minimum glissant sur l'anticipation, relâche 80 ms ; un écrêtage de
sûreté au plafond en dernier recours.

- [x] Tests (`TestLaSortieDuDeluge`) : `OutputStage().process` par blocs de 100, 128, 1 000
  et d'un seul tenant = `dsp.output_stage` à 1e-9, sur un bruit qui fait travailler le
  compresseur ; sans numba aussi.
- [x] Tests (`TestLeLimiteur`) : un bruit 12 dB trop fort → **aucune** crête vraie au-dessus
  du plafond (mesurée par `loudness.true_peak_db`) ; un sinus
  3 dB sous le plafond ressort identique, retardé de `LOOKAHEAD` ; `drive_db = 6` monte un
  signal faible de 6 dB ; blocs et sans numba.
- [x] Tests (`TestLaLargeur`) : `width = 1` identique ; `width = 0` → gauche = droite ; un
  signal mono reste mono à toute largeur ; à `width = 1.5` un sinus de 60 Hz hors phase
  (côté pur) est retiré de plus de 20 dB.

### Tâche 6 — Le mixage dans le projet, le moteur

**Fichiers :** créer `delugeapp/core/mixer.py`, `tests/test_mixer.py` ; `core/atelier.py`
(`Project.mix`).

**Produit :** `Strip`, `Space`, `Master`, `Mix` (conception §5.2, valeurs par défaut au
neutre) ; `Mix.strip(uid)` rend la tranche (créée au neutre) ; `Mix.neutral()` ; `Mix.forget
(uids_presents)` retire les tranches orphelines ; `TARGETS = {"streaming": -14.0, "club":
-9.0, "dynamique": -18.0, "libre": None}`.
```python
@dataclass
class Meters:
    frame: int ; strips: dict[int, tuple[float, float]]   # crête, niveau moyen (dBFS) après la tranche
    returns: tuple ; master_peak: float ; momentary: float ; short: float
    comp: dict[int, float] ; limiter: float               # réductions, en dB
def reference_level(audio) -> float        # dB : 95ᵉ centile du niveau moyen par blocs de 1 024, silences écartés
def fold(audio, frames: int) -> np.ndarray # la queue repliée sur le début, sans ramener la crête
class Engine:
    BLOCK = 2048
    def load(self, tracks, frames: int, loop: bool, bpm: float, keep: bool = False) -> None
    def replace(self, uid, audio) -> None
    def set_mix(self, mix, audible=None, source=None) -> None
    def seek(self, frame) ; def position(self) -> int ; def frames(self) -> int
    def read(self, frames) -> np.ndarray | None     # None : fini (sans boucle, queue éteinte)
    def meters(self, at=None) -> Meters | None
def bounce(tracks, mix, frames=None, bpm=120.0, audible=None, source=None,
           loop=False, should_stop=None, progress=None) -> np.ndarray | None
def live() -> bool
```
Ordre d'une tranche et de la sortie : conception §5.1. Les rampes : niveau, panoramique
(loi à puissance constante, −3 dB au centre compensés : centre = identique), envois — en
ligne droite sur le bloc ; un égaliseur qui change : le bloc est calculé avec l'ancien et le
nouveau, fondus. `keep=True` garde position et états (une boucle qui tourne reçoit des pistes
neuves). `bounce` : état vierge, mêmes appels, le retard du limiteur retiré ; sans boucle, la
queue des retours est gardée jusqu'à −90 dB (8 s au plus). `Project.mix: Mix =
field(default_factory=Mix)`.

- [x] Tests (`TestLeMixageDuProjet`) : un brouillon d'avant (pickle sans `mix`) se relit,
  `mix.neutral()` ; `strip(uid)` d'une piste inconnue est au neutre ; `forget` retire
  l'orpheline ; `copy.deepcopy(project)` copie le mixage.
- [x] Tests (`TestLeMoteur`) : au neutre et `master.machine = False`, sous le plafond, la
  sortie **est** la somme des pistes (1e-6) ; par `read` de 64, 2 048, 5 000 ou par `bounce`,
  mêmes échantillons ; un niveau de −6 dB sur une piste la baisse de 6,0 ± 0,05 dB, sans clic
  (aucun saut plus grand que le pas d'un sinus) ; le panoramique à droite éteint la gauche ;
  `audible` fait taire ; une boucle tourne (position modulo, deux tours identiques sans
  retours) ; sans boucle, `read` finit par rendre `None` ; `replace` d'une piste en cours de
  lecture ne déplace pas la position ; `keep=True` avec une longueur différente repart de 0 ;
  `meters()` donne la crête d'un sinus connu à 0,2 dB ; aucune piste → silence, rien ne lève
  (relecture 1) ; sans numba, `bounce` identique à 1e-9.

### Tâche 7 — Un seul chemin d'écoute

**Fichiers :** `core/atelier.py`, `ui/pages/atelier.py` (`_render`, `_render_mix`),
`tests/test_atelier.py`, `tests/test_ui.py`.

**Produit :**
```python
class Parts(dict): ... kits: dict[int, rhythm.Pattern]     # le motif de chaque piste de batterie
@dataclass
class PassageTrack: uid: int; label: str; kind: str        # "synth" | "kit"
                    key: str; events: list; curves: dict; sound: object | None
                    pattern: object | None; kit: object | None
@dataclass
class Passage: bpm: float; bars: int; song_key: tuple; tracks: list[PassageTrack]
def passage(project, parts, bars) -> Passage               # des copies : il part dans un fil
def raw_tracks(passage, sd=None, cache=None, should_stop=None, progress=None,
               sr=44100) -> dict[int, np.ndarray] | None   # {uid: (n, 2) float32}, unité du moteur
```
`_mixed_parts`, `song_parts`, `clip_parts`, `_from_bar` remplissent `parts.kits` (la batterie
fondue `drums` reste rendue, pour qui s'en sert). `raw_tracks` : conception §5.1 — un appel
à `render.render_parts(output=False, sidechain_hits=…)` par piste, les coups de sidechain du
passage entier (`[(secondes, force)]`, synthés et rangées de kit), clés de cache
`"<clé de partie>"` et `"kit#<uid>#<rangée>"`. `_render_mix(passage, mix, audible, source, sd,
loop_bars, cache, should_stop)` = `raw_tracks` puis `mixer.fold` et `mixer.bounce`.
`render_tracks` rend les pistes brutes du morceau entier.

- [x] Tests (`TestLeCheminUnique`) : deux kits dans un projet ont chacun leur piste brute ;
  une rangée absente du kit sonne (batterie synthétisée) ; une piste muette n'est pas rendue ;
  le cache : un second appel ne recalcule rien (espion sur `render._run_all`), une note
  changée ne recalcule que sa piste ; l'arrêt demandé rend `None`.
- [x] Tests d'interface : la suite de `test_ui.py` reste verte (les écoutes existantes
  passent par le nouveau chemin) ; `test_l_ecoute_passe_par_le_moteur` — un niveau de tranche
  à −60 dB fait taire la piste dans le son joué.
- [x] **Mesure** (scratchpad, carte fantôme) : pour chaque morceau non arrangé de sa carte,
  `from_song` puis la première section par le studio, console au neutre, contre
  `daw.render_mix` : corrélation et écart de niveau, consignés ; cible : corrélation
  ≥ 0,999, écart ≤ 0,1 dB, les exceptions expliquées une à une.
- [x] **Mesure** : son brouillon avant et après (niveau, crête, équilibre batterie/synthés) —
  ce qui change à l'oreille s'écrit dans le registre.

### Tâche 8 — Jouer une source

**Fichiers :** `core/audio_out.py`, `tests/test_core*.py` (là où `Player` est essayé).

**Produit :** `Player.play_source(source, sample_rate: int = 44100) -> bool` ;
`Player.underruns: int` ; `Player.source_position() -> int` (trames sorties). Un fil
(`threading.Thread`, démon) tient trois blocs d'avance dans une file ; le rappel copie ;
`source.read(n)` rend `(n, 2)` ou `None` (fini) ; `stop()` arrête le fil et le joint (1 s).
Sans sortie (« none ») : un fil tire la source au rythme de l'horloge. `winsound` : rend
`False`, ne joue rien.

- [x] Tests (`TestJouerUneSource`, faux `sounddevice` comme les essais existants du
  lecteur) : la source est lue en avance (trois blocs) puis au rythme des rappels ;
  `source_position` suit ce qui est sorti ; une source lente → silence, `underruns` compte,
  la lecture reprend ; une source finie → `is_playing` devient faux ; `stop()` pendant la
  lecture arrête le fil (plus aucun `read` après) ; `play_array` pendant une source arrête la
  source ; « none » : la source est tirée, rien ne lève ; `winsound` : `False`.

---

## B. L'écran

### Tâche 9 — Les pièces de la console

**Fichiers :** créer `delugeapp/ui/widgets/console.py`,
`delugeapp/i18n/en/ui_widgets_console.py` ; `tests/test_ui.py`.

**Produit :**
```python
def fader_db(position: float) -> float ; def fader_position(db: float) -> float
    # 0 → silence (−inf rendu −120) ; 0,75 → 0 dB ; 1 → +12 dB ; entre 0,03 et 0,75 : −60 à 0 dB
class Knob(QWidget):            # valueChanged(float) ; set_value, value, set_range(min, max, neutre),
                                # set_text(valeur en clair), set_color ; glisser vertical, molette,
                                # flèches, double-clic = neutre ; arc doré depuis le neutre
class LevelMeter(QWidget):      # set_levels(crête_db, moyen_db) ; la crête retombe (20 dB/s), tenue 1 s
class ConsoleStrip(QFrame):     # gainChanged(uid, dB), panChanged(uid, v), sendChanged(uid, v),
                                # muteToggled(uid), soloToggled(uid), selected(uid)
    def set_strip(self, strip) ; def set_meters(self, crete, moyen) ; def set_listening(muted, solo)
    def set_chosen(bool) ; fader, pan_knob, send_knob, mute_button, solo_button, name_label
class ReturnStrip(QFrame) ; class OutputStrip(QFrame)      # niveau du retour ; marge, vumètres, LUFS
class SpectrumView(QWidget):    # set_tracks([(uid, couleur, fréquences, dB)]), set_overlap((f1, f2) | None)
class LoudnessMeter(QWidget):   # set_reading(intégré, cible, crête_vraie, plage) ; set_live(court)
```
Dessin au `QPainter`, dans les tons du studio (`theme.SURFACE*`, or, couleur de la piste).

- [x] Tests (en cliquant et en tirant, `QTest`) : `fader_db` et son inverse, aller-retour ;
  tirer le curseur émet `gainChanged` une fois par pas ; double-clic → 0 dB ; la molette sur
  un bouton change sa valeur d'un cran ; M et S émettent sans se cocher seuls (la page dit ce
  qui s'entend) ; un nom long s'abrège ; `LevelMeter` : la crête tient puis retombe (horloge
  injectée) ; `SpectrumView` trace une bande ambre là où `set_overlap` le dit (pixel) ;
  `LoudnessMeter` sans mesure écrit « à mesurer », jamais un chiffre.

### Tâche 10 — L'écoute en direct

**Fichiers :** `ui/pages/atelier.py`, `tests/test_ui.py`.

**Produit :** `AtelierPage._engine` (un `mixer.Engine`, créé à la première écoute) ;
`_can_live()` — `mixer.live()` et un lecteur qui sait `play_source` ; `_render` choisit : en
direct, le fil rend les pistes brutes puis `_play_tracks(tracks, …)` charge le moteur
(`keep=True` si la même boucle tourne) et lance `play_source` ; sinon `_render_mix` puis
`_play_audio`, comme avant. `_mix_changed()` — tout geste de console : `engine.set_mix`
tout de suite, point de retour fusionné, brouillon, guide différé. M, S : `set_mix(audible=)`
sans recalcul. `_meter_timer` (33 ms) pendant l'écoute en direct. `_stop` arrête le moteur.

- [x] Tests (`TestLEcouteEnDirect`, un faux lecteur qui sait `play_source` et tire la source
  à la demande) : écouter une section charge le moteur et joue la source ; changer un niveau
  pendant l'écoute **ne relance aucun rendu** (compteur de `raw_tracks`) et change le son
  tiré ; M fait taire sans rendu ; dessiner une note pendant la boucle remplace la piste sans
  repartir de zéro (relecture 4) ; un clip d'une autre longueur repart proprement ; [Arrêter]
  arrête la source ; sans `play_source` (le faux lecteur d'avant) ou sans numba, le passage
  est calculé puis joué — même son que le direct à 1e-6 (relecture 3).

### Tâche 11 — L'étape Mixer

**Fichiers :** `ui/pages/atelier.py`, `ui/widgets/studio.py` (`MixStrip` retiré),
`ui/aide.py`, catalogues ; `tests/test_ui.py`.

**Produit :** la console de la conception §6.1 — `_strips: dict[int, ConsoleStrip]`,
`_return_strips`, `_output_strip`, `_mix_panes` (volets `_spectrum_tab`, `_strip_tab`),
`_spectrum` (`SpectrumView`), `_strip_knobs: dict[str, Knob]` (`low_cut`, `low`, `mid`,
`high`, `comp`, `duck`, `reverb`, `echo` ; en avancé `mid_freq`, `reverb_size`,
`reverb_tone`, `echo_time`, `echo_feedback`), `_whole_button` ([Morceau entier]).
`_chosen_strip` suit la piste choisie dans la grille. Chaque geste passe par `_mix_changed`.

- [x] Tests (`TestLaConsoleDeLAtelier`, refaite) : une tranche par piste, plus les deux
  retours et la sortie ; tirer un curseur règle `project.mix` et [Défaire] le rend d'un pas ;
  un clic sur le nom ouvre le volet Tranche à son nom ; chaque bouton règle son champ et dit
  sa valeur en clair ; la pompe sans batterie est éteinte et dit pourquoi ; retirer une piste
  retire sa tranche et son mixage (relecture 2) ; un projet sans piste : la console le dit
  (relecture 1) ; plus aucune tranche verrouillée ; le mixage survit au brouillon ; à
  980 × 640 curseur, vumètres, M et S restent à portée, sans barre horizontale de page.

### Tâche 12 — L'étape Masteriser

**Fichiers :** `ui/pages/atelier.py`, `core/mixer.py` (`measure_song`), `ui/aide.py`,
catalogues ; `tests/test_ui.py`, `tests/test_mixer.py`.

**Produit :**
```python
@dataclass
class SongMeasure: integrated: float; true_peak: float; lra: float; limiter: float
                   seconds: float; spectrum: tuple   # (fréquences, dB) par tiers d'octave
def measure_song(tracks, mix, bpm, audible=None, source=None, should_stop=None,
                 progress=None) -> SongMeasure | None
def reach_target(tracks, mix, bpm, target: float, …) -> float   # le niveau (drive) qui mène à la cible, 3 passes au plus
def reference_measure(path) -> SongMeasure                    # ValueError si le fichier ne se lit pas
```
L'écran de la conception §6.2 : `_target_buttons`, `_loudness` (`LoudnessMeter`),
`_balance` (`SpectrumView` : le morceau, la cible, la référence), `_colour_buttons`
(« Deluge », « Nette »), `_master_knobs` (`tone`, `glue`, `width`, `drive`),
`_measure_button`, `_reference_button` (avancé). La mesure tourne dans un fil, relancée 1 s
après un réglage ; les pistes du morceau entier restent en mémoire (`numpy.memmap` dans le
dossier temporaire, retirées à la fermeture).

- [x] Tests : `measure_song` d'un sinus connu rend son niveau à 0,1 LU ; `reach_target`
  mène un bruit rose à −14,0 ± 0,3 LUFS, crête vraie sous le plafond ; `reference_measure`
  d'un fichier abîmé lève `ValueError`, d'un mono ou d'un 48 kHz rend une mesure.
- [x] Tests d'interface : avant toute mesure l'écran dit « à mesurer » ; [Mesurer le morceau]
  lance le fil et affiche le niveau ; choisir une destination change la cible ; « Nette »
  éteint `master.machine` ; un bouton tourné relance la mesure (minuteur) ; rien ne sonne →
  dit, sans lever (relecture 1) ; une référence illisible se dit dans la barre d'état.

### Tâche 13 — Sortir : le fichier fini, le mixage reporté

**Fichiers :** `core/atelier.py` (`export_master`, `mix_report`, `to_song_spec`),
`ui/songexport.py`, `ui/pages/atelier.py`, `ui/aide.py`, catalogues ; `tests/test_atelier.py`,
`tests/test_ui.py`.

**Produit :**
```python
def export_master(project, path, sd=None, bits: int = 24, stems: str = "",   # "" | "mixed" | "raw"
                  audible=None, should_stop=None, progress=None) -> ExportResult | None
@dataclass
class ExportResult: files: list; measure: SongMeasure
def mix_report(project) -> list[tuple[int, int | None, int | None, str]]
    # (uid, cran neuf, panoramique neuf, phrase du plan) pour chaque piste dont le morceau écrit porte le son
def to_song_spec(project, name, sd=None, lib=None, report_mix: bool = False)
```
WAV 24 bits, ou 16 bits avec bruit de dispersion triangulaire ; écrit sous un nom provisoire
puis renommé ; un fichier qui existe n'est remplacé qu'après la question. Le report : cran
neuf `clip(round(cran · 10^(dB/40)), 0, 50)` (marge de la sortie comprise), panoramique
`clip(pan_son + round(25·pan), −25, 25)` — posés sur une **copie** du son, le projet ne bouge
pas. [Exporter le morceau fini…] (`_export_button`) remplace [Morceau en audio…].

- [x] Tests : le fichier exporté se relit, son niveau est celui du plan à 0,1 LU, sa crête
  vraie sous le plafond ; 16 bits : le bruit de dispersion est là (un silence n'est pas un
  zéro constant) ; l'export suit les muettes, pas le solo, et le plan le dit ; un dossier où
  l'on ne peut pas écrire → message, aucun fichier provisoire laissé ; un nom existant →
  question, refus = rien n'est écrit (relecture 5) ; rien ne sonne → `ValueError` dite.
- [x] Tests du report : −6 dB sur une piste au cran 35 → cran 25 dans le morceau écrit, le
  projet garde 35 ; un panoramique reporté ; une copie retouchée ou complétée ne reporte
  rien et le plan le dit ; console au neutre : la case n'apparaît pas, le morceau écrit est
  celui d'avant ce chantier à l'octet.
- [x] Mesure : un morceau écrit avec report, relu par `daw.render_mix`, contre la console
  (égaliseur, compression, retours et mastering au neutre) : écart par piste ≤ 0,5 dB.

---

## C. Le guide

### Tâche 14 — Ce que le guide mesure

**Fichiers :** créer `delugeapp/core/mixanalysis.py`, `tests/test_mixguide.py`,
`tests/aides_mix.py` (des pistes d'essai : bruits filtrés, sinus, impulsions).

**Produit :**
```python
BANDS: np.ndarray                                    # centres des tiers d'octave, 25 Hz à 16 kHz
@dataclass
class TrackMeasure: uid: int; level: float           # LUFS court, médiane des blocs où elle joue
                    peak: float; crest: float; spectrum: np.ndarray   # dB par bande
                    low: float                       # part de l'énergie sous 120 Hz
                    width: float; correlation: float; wet: float      # part de réverbération envoyée
@dataclass
class MixMeasure: tracks: dict[int, TrackMeasure]; sum_peak: float; machine_peak: float
                  overlap: tuple | None              # (uid_a, uid_b, f1, f2, dB communs) dans le grave
                  section: int; bars: int
def measure(tracks, mix, bpm, roles: dict[int, str], audible=None, source=None) -> MixMeasure
def band_spectrum(audio, sr=44100) -> np.ndarray
```
Chaque piste est mesurée **après sa tranche** (égaliseur, compression, pompe, niveau). Le
recouvrement : deux pistes dont l'énergie entre 40 et 120 Hz est, **dans les mêmes blocs de
100 ms**, à moins de 6 dB l'une de l'autre et à moins de 12 dB de leur propre crête.

- [x] Tests : un bruit rose a un spectre plat à ± 1 dB par bande ; un sinus de 60 Hz a
  `low > 0.95` ; deux pistes graves simultanées → `overlap` nomme les deux et leur bande ;
  alternées (jamais ensemble) → `None` ; une piste dont la droite est la gauche inversée →
  `correlation < -0.9` ; un niveau de tranche de −6 dB baisse `level` de 6,0 ± 0,2.

### Tâche 15 — Les cinq points, les trois points

**Fichiers :** créer `delugeapp/core/guide/mixing.py`, catalogues ; `core/guide/__init__.py`,
`advice.py` (`stage_status`), `findings.py` (`KINDS`) ; `tests/test_mixguide.py`.

**Produit :**
```python
MIX_POINTS = ("niveaux", "place", "grave", "espace", "marge")
MASTER_POINTS = ("couleur", "niveau", "cretes")
LEVEL_WINDOWS = {"Batterie": (0.0, 0.0), "Basse": (-5.0, -1.0), "Accords": (-12.0, -6.0),
                 "Arpège": (-12.0, -6.0), "Mélodie": (-8.0, -3.0)}      # dB sous la batterie
@dataclass
class Point: key: str; title: str; state: str        # "ok" | "voir" | "attente"
             finding: Finding | None; advice: Advice | None
def mix_points(project, reading, measure: MixMeasure | None, memory=None) -> list[Point]
def master_points(project, song: SongMeasure | None, reference=None, memory=None) -> list[Point]
def analyse(project, stage=1, memory=None, measure=None, song=None, reference=None) -> Bilan
    # Bilan.points : ceux de l'étape 3 ou 4 ; leurs constats et conseils rejoignent findings et advice
```
Les propositions sont des `Fix` qui posent des réglages dans `project.mix` (conception §7.2,
§7.3) ; `guide.preview` les pose sur une copie. Constats : genres `mix_niveaux`,
`mix_place`, `mix_grave`, `mix_espace`, `mix_marge`, `master_couleur`, `master_niveau`,
`master_cretes` (étapes 3 et 4). Seuils : niveaux — plus de 5 dB hors de la fenêtre ; place —
quatre pistes ou plus, toutes à moins de 0,05 du centre, ou corrélation < −0,3 (erreur
probable) ; grave — `overlap` de moins de 6 dB, ou `low > 0.25` pour une piste qui n'est ni
basse ni batterie ; espace — aucun envoi et `wet < 0.02` partout, ou envois > 0,6 sur trois
pistes ; marge — `machine_peak > −0,3 dBFS` avec `sum_peak > +3 dBFS` (erreur probable), ou
`sum_peak < −18 dBFS`. Mastering : couleur — pente du spectre à plus de 3 dB/décade de la
cible ; niveau — plus de 1 LU de la cible ; crêtes — limiteur > 4 dB ou plage < 4 LU.
`stage_status` : Mixer « %d points sur 5 », Masteriser « à mesurer » / « %s LUFS · prêt » /
« %s LUFS · %s », Sortir « écrit sur la carte », « audio exporté ».

- [x] Tests : un mélange équilibré, réparti, propre, avec de la marge → cinq points « ok »,
  aucun constat ; chaque défaut glissé seul → son point « voir », son constat, sa proposition
  qui, appliquée, rend le point « ok » à la mesure suivante ; sans mesure → cinq points
  « attente », aucun chiffre ; « C'est voulu » range le constat et le point compte comme
  réglé ; l'équilibre de départ pose les curseurs dans les fenêtres ; `reach_target` est la
  proposition du point niveau ; l'état du ruban dans chaque cas.
- [x] Banc : les 66 morceaux que l'application compose, mesurés au neutre — combien de points
  « voir » chacun, consigné ; **aucune « erreur probable » de mixage hors la marge**.

### Tâche 16 — Le guide branché aux étapes Mixer et Masteriser

**Fichiers :** `ui/pages/atelier.py`, `ui/widgets/studio.py` (`GuidePanel` : la liste des
points), catalogues ; `tests/test_ui.py`.

**Produit :** `GuidePanel.set_points(points)` — la liste de la maquette (✓ réglé, ● à voir,
○ pas encore mesuré), en tête du panneau aux étapes 3 et 4 ; un clic sur un point choisit sa
carte. La page : `_measure_mix()` (fil ; à l'entrée de l'étape Mixer et 600 ms après un
geste de console : pistes brutes de la section la plus pleine, `mixanalysis.measure`),
`_mix_measure`, `_song_measure` ; `_listen_fix` / `_listen_advice` d'une proposition de
mixage : pendant l'écoute en direct, `engine.set_mix` de la copie (« Avec… ») ou du projet
(« Tel quel »), sans rendu ; à l'arrêt, le moteur reprend le mixage du projet. Le spectre
montre le recouvrement du constat choisi.

- [x] Tests : à l'étape Mixer le panneau montre cinq points ; « Avec… » pendant l'écoute ne
  lance aucun rendu et change le son tiré, « Tel quel » le rend ; [Garder] pose le réglage
  (les boutons de la console le montrent) et [Défaire] le rend ; « C'est voulu » range ;
  après [Garder], la mesure se refait et le point passe à « réglé » ; à l'étape Masteriser,
  trois points, « atteindre −14 LUFS » règle le niveau.

---

## D. Finir

### Tâche 17 — Aide, anglais, manuel

**Fichiers :** `ui/aide.py`, `i18n/en/*`, `docs/manuel.fr.md`, `docs/manuel.en.md`,
`ui/manuel_dessins.py` (figure `console`).

- [x] Chaque commande neuve a son explication, sa traduction, sa citation dans les deux
  manuels ; les sections « 4. Mixer », « 5. Masteriser », « 6. Sortir » sont récrites — la
  console, les cinq points, les destinations, le fichier fini, le report — ; le glossaire
  reçoit LUFS, crête vraie, pompe (sidechain), passe-haut, marge ; `TestChaqueCommandeSExplique`,
  `TestLeManuelDecritChaqueCommande`, `TestInterfaceEnAnglais`, `TestClicsEnAnglais`,
  `test_i18n` au vert.

### Tâche 18 — Regarder, mesurer, consigner

- [x] Les étapes Mixer, Masteriser, Sortir en PNG à 1 440 × 900 et 980 × 640, son brouillon
  puis SONG047, simple et avancé : regardées une à une, défauts corrigés par un test d'abord.
- [x] Mesures : le moteur (temps d'un morceau entier, blocs en retard sur trois minutes
  d'écoute simulée pendant des gestes) ; son brouillon mené du neutre au fichier par les
  seules propositions du guide (niveau, crête vraie, plage) ; mémoire des pistes d'un
  morceau entier.
- [x] Suite entière sous pytest et sous unittest ; toutes les mutations du chantier.
- [x] `SPEC.md` (§4 et §5), `REPRISE.md` (§3), `ameliorations.md` (ce qui attend son oreille
  et la machine) ; le document des décisions (`decisions.py`) ; la relecture finale.
