# Le mixage est celui du Deluge (chantier 4, partie C) — plan de réalisation

> **Pour qui exécute :** le plan se suit tâche par tâche (`superpowers:executing-plans`), dans
> cette session, sans sous-agent. Les cases `- [ ]` se cochent au fur et à mesure.

**But :** ce qu'on règle à l'étape Mixer **reste dans le morceau** écrit pour le Deluge. Chaque
bouton de la console devient un réglage de l'instrument de la machine ; l'écoute le fait
entendre par le calcul du firmware ; [Écrire le morceau] l'écrit tel quel. L'écoute et le
morceau écrit sortent du même calcul, et un essai l'exige.

**Architecture :** la tranche (`mixer.Strip`) ne porte plus des traitements du studio mais des
**valeurs voulues de réglages de la machine** (`None` : « tel que le son le porte »), plus le
niveau et la place, qui restent en direct dans le moteur. `core/strip.py` (neuf, sans Qt) lit
et pose ces réglages sur une **copie** du son ou du kit d'une piste — la même copie sert à
l'écoute (`atelier.passage`) et à l'écriture (`atelier.to_song_spec`). `core/render.py` gagne
ce qui manquait au calcul : le compresseur d'un instrument, l'étage d'un kit, la
réverbération réglable du morceau, un cache à deux étages. Le moteur (`mixer.Engine`) perd
l'égaliseur, le compresseur, la pompe et les retours de ses tranches ; il garde niveau, place,
et la sortie.

**Outils :** Python 3.13, PyQt6, numpy, numba ; `unittest` et `pytest` ; **aucun paquet nouveau**.

**Conception :** `docs/superpowers/specs/2026-11-28-chantier-4-finir-des-deux-cotes-design.md` (§7)

## Contraintes de tout le plan

* Celles des parties A et B (`2026-11-28-chantier-4a-grand-rouleau.md`, « Contraintes de tout
  le plan ») : français partout, `tr()` et catalogues, chaque commande expliquée et citée dans
  les deux manuels, des essais qui cliquent, chaque correctif retiré une fois, 980 × 640 à
  1 920 px, chaque écran regardé en PNG, CRLF, aucun heredoc, **pas de commit**, un
  instantané par tâche (`instantane.py c4c-tN`), le registre (`registre4.py c LIGNES.txt`).
* **Le firmware se lit en `v1.3.0`** — `git -C C:/Users/sebas/dfw/DelugeFirmware show
  v1.3.0:src/deluge/…`, sans changer de branche chez lui : l'arbre de travail de ce dossier
  est sur `main`.
* **Une fenêtre ou un calcul neuf se mesure à sa taille à lui** avant la relecture : une
  boucle de 8 mesures et un morceau entier, sur ses morceaux (copie fantôme, lue seulement).
* Rien n'est écrit sur sa carte ni sur sa copie de travail par mes outils ; un morceau n'est
  jamais réécrit en place (le morceau écrit par l'atelier est un fichier neuf, ou le sien).
* **Mesuré le 28 novembre** (copie fantôme, `c4c_mesure_etage_kit.py`,
  `.superpowers/sdd/2026-11-28-chantier-4c-mixage-du-deluge/mesure_etage_kit.txt`) :
  * ses **44 kits** ont l'étage du kit au neutre — place 0, envoi de réverbération au
    minimum, ni `sidechainCompressorVolume` ni `compressorThreshold` — sauf le volume
    (3 valeurs) ; 43 sur 44 sont dans l'ancien dialecte (éléments) ;
  * dans ses **56 morceaux** : 79 `kitParams`, tous au neutre sauf le volume ; 153
    `soundParams` — `hpfFrequency` réglé dans 92, `reverbAmount` dans 109, `delayFeedback`
    dans 143, `pan` dans 16 ; `compressorThreshold` **toujours à 0** ;
  * donc : ni le compresseur d'un instrument ni les effets de l'étage d'un kit ne servent sur
    sa carte — **rien n'y permet de les mesurer** ; ils reposent sur la lecture du firmware
    et sur le portage du compresseur maître, vérifié contre la machine le 4 novembre.
* **Lu dans le firmware `v1.3.0`** :
  * un son (`processing/sound/sound.cpp`, fin de `Sound::render`) : `processSRRAndBitcrushing`
    → `processFX` (mod FX, égaliseur, delay) → `processStutter` →
    `processReverbSendAndVolume(…, pan 0, true)` → **si `UNPATCHED_COMPRESSOR_THRESHOLD > 0`**,
    `compressor.renderVolNeutral(sound_stereo, postFXVolume)` ;
  * `RMSFeedbackCompressor` (`dsp/compressor/rms_feedback.cpp`) : `renderVolNeutral(buffer,
    finalVolume)` = `render(buffer, 1 << 27, 1 << 27, finalVolume >> 3)` ; constructeur :
    attaque `5 << 24`, relâche `5 << 24`, taux `64 << 24`, passe-haut de détection 0, part
    compressée `ONE_Q31`, `baseGain_ = 1.35` (le morceau, lui, pose 0,85) ;
  * l'étage d'un kit (`model/global_effectable/global_effectable_for_clip.cpp`,
    `renderOutput`) : `volumeAdjustment = getFinalParameterValueVolume(134217728,
    cableToLinearParamShortcut(UNPATCHED_VOLUME)) >> kClipVolumeAdjustmentShift` ;
    `volumePostFX = volumeAdjustment + (volumeAdjustment >> 2)` ; les rangées envoient à la
    réverbération par `reverbAmountAdjustForDrums = mul(reverbAmountAdjust, volumeAdjustment)
    << 5` (le volume du kit, **pas** ses filtres ni sa place) ; puis, dans l'ordre :
    saturation (`clippingAmount`) → filtres (`setupFilterSetConfig` : passe-bas si la
    fréquence est sous 2147483602 ou le morphing réglé, passe-haut si la fréquence dépasse le
    minimum ; il corrige `volumePostFX`) → réduction → `processFXForGlobalEffectable` (mod FX,
    égaliseur, delay) → stutter → `processReverbSendAndVolume(…, pan, true)` avec
    `reverbSendAmount = getFinalParameterValueVolume(reverbAmountAdjust,
    cableToLinearParamShortcut(UNPATCHED_REVERB_SEND_AMOUNT))`, `pan = UNPATCHED_PAN >> 1` et,
    si `UNPATCHED_SIDECHAIN_VOLUME` n'est pas au minimum, `postReverbVolume = (p >> 15) *
    (p >> 16)` où `p = mul(sidechainOutput, (param >> 2) + 536870912) + 536870912` →
    compresseur `renderVolNeutral(audio, volumePostFX)` si le seuil est positif ;
  * ce que le fichier porte (`GlobalEffectable::writeParamAttributesToFile`,
    `writeParamTagsToFile`, `ModControllableAudio::writeTagsToFile`) : attributs
    `reverbAmount`, `volume`, `pan`, `sidechainCompressorVolume` (seulement s'il n'est pas au
    minimum), `sidechainCompressorShape`, `compressorThreshold`… ; groupes `delay` (`rate`,
    `feedback`), `lpf`, `hpf` (`frequency`, `resonance`), `equalizer` (`bass`, `treble`,
    `bassFrequency`, `trebleFrequency`) ; élément `audioCompressor` (`attack`, `release`,
    `ratio`, `compHPF`, `compBlend`) pour un son comme pour un kit.
* **Contre-lecture du firmware `v1.3.0` par trois lecteurs indépendants** (28 novembre au
  soir ; le détail, avec fichiers et lignes :
  `.superpowers/sdd/2026-11-28-chantier-4c-mixage-du-deluge/firmware_contre_lecture.txt`). Les
  faits ci-dessus sont justes mais **incomplets** ; ce qui change le calcul :
  * **le compresseur** : le seuil d'un son ou d'un kit est le réglage `compressorThreshold`,
    au cran « demi-précision » — cran *k* → `(k × 85899345) >> 1`, 50 → 2147483647 — ;
    `thresh` de l'`audioCompressor` n'en est que la copie (à écrire égale) ; attaque,
    relâche, taux, passe-haut et mélange sont des **positions de bouton 0 à 127**
    (`<< 24`), affichées en ms, « : 1 », Hz et % — pas des crans 0 à 50 ; dès le cran 1 le
    son passe par la saturation de la classe (−0,3 dB, et de l'aigu en moins) ; le gain de
    rattrapage dépend du volume post-effets ; sur la machine un compresseur neuf part de
    zéro et monte en un tampon (le portage part établi) ;
  * **l'étage d'un kit** : partir de `volumePostFX = f²/2 × 1,25` et le faire corriger par
    les filtres (0,8009 **toujours**, puis la résonance), la réduction et le mod FX — pas
    multiplier par `kit_gain` puis filtrer ; **les envois des rangées vont droit à la
    réverbération**, au seul facteur f²/2, sans passer par l'étage ; la place est en fin de
    chaîne et ne touche pas l'envoi (contrairement à `_sound_chain`, qui penche en tête : ne
    pas le réutiliser tel quel) ; le mod FX d'un kit est coupé quand le réglage désigné par
    `modFXCurrentParam` est au minimum ; le passe-bas tourne aussi en « 24dBDrive », le
    passe-haut aussi quand `hpfMorph` est réglé ; la pompe du kit lit l'élément `<sidechain>`
    (ou `<compressor>`) du kit — attaque, relâche, calage — et `sidechainCompressorShape` ;
    dans un morceau les valeurs viennent du `<kitParams>` du **clip**, les modes restent sur
    l'instrument ; un kit sans `volume` vaut 0 sur la machine (−6 dB), pas `0x3504F334` ;
    négligés et dits : `pitchAdjust` (absent de sa carte), filtres et réduction arrêtés
    après la dernière rangée, le stutter ;
  * **la pompe d'un synthé** : câble source « compressor », destination
    « volumePostReverbSend », force **positive** `(922337203685477 × 100 × k) >> 32`
    (25 → 536870911, 50 → 1073741823), polarité bipolaire ou absente ; la profondeur dépend
    aussi de l'envoi de la source (`sideChainSend`, à poser à 2147483647) ; un synthé peut
    être la source ; l'attaque, la relâche et la forme viennent du son ; **la
    réverbération du morceau pompe avec le son — ou le kit — le plus réverbéré** : régler
    la pompe d'une piste change le retour de toutes (le cache par piste ne tient pas là) ;
    un kit qui pompe et porte la source se baisse lui-même ;
  * **le master du morceau** : le compresseur maître tourne **toujours** (gain de base
    0,85), son seuil est l'attribut `thresh` de l'`<audioCompressor>` du morceau — bouton
    `L << 24`, affiché `L × 50 / 128` — et non `compressorThreshold` ; la réverbération :
    cran = `round(valeur / 2³¹ × 50)` ; en modèle Mutable (le défaut d'un morceau neuf)
    « width » est la **diffusion** et « roomSize » le **temps** ; un morceau sans attribut
    `model` est en Freeverb ; le modèle Digital est rendu comme Mutable ; `<reverb>` porte
    aussi `hpf`, `lpf` et un sous-élément `compressor`, à garder.
* **Ce qui existe déjà et sert** : `render._sound_chain` (place, réduction, mod FX, égaliseur,
  delay, envoi, volume, pompe par câble) ; `dsp.MasterCompressor`, `output_stage`,
  `OutputStage`, `_compressor_loop` (le compresseur maître, la même classe) ;
  `dsp.ReverbSettings` et `dsp.reverb` ; `soundedit.value / set_value / describe` (le cran de
  la machine d'un réglage, et ce qu'il vaut) ; `atelier._reported / mix_report / _report_on`
  (le volume et la place déjà reportés à l'écriture) ; `daw._master_compressor` (le
  compresseur du morceau lu dans son fichier).
* Suite complète : `python -m pytest tests -q -p no:cacheprovider`, sortie gardée ;
  registre : `.superpowers/sdd/2026-11-28-chantier-4c-mixage-du-deluge/progress.md`.

## Ce que la relecture doit viser

1. **Un morceau de la carte ouvert sans rien toucher** sonne comme avant ce chantier, à
   l'échantillon près, et s'écrit de la même façon : une tranche « tel que le son le porte »
   ne change rien — tâches 4 et 8.
2. **L'écoute et le morceau écrit** : un réglage qu'on entend et qui ne s'écrit pas, ou qui
   s'écrit autrement qu'on l'entend (une pompe sans source, un passe-haut de kit, une place
   de batterie) — tâche 9.
3. **Un brouillon d'avant** rouvert : rien ne plante, ses niveaux et ses places sont les
   mêmes, ce qui a été converti est dit une fois — tâche 11.
4. **Une piste qui ne sonne pas sur la machine** (MIDI, CV) : sa tranche ne promet rien que
   le Deluge ne fera pas — tâche 7.
5. **Le temps d'un geste** : tourner un bouton pendant qu'une boucle joue ne coupe pas le
   son et ne fige pas la fenêtre ; sur un morceau entier, l'attente est dite — tâches 5 et 7.

---

### Tâche 1 : le compresseur d'un instrument

**Fichiers :** `delugeapp/core/model.py` (`Sound.compressor`, `Kit.compressor`), `core/dsp.py`
(`instrument_compressor`), `core/render.py` (`_sound_chain`), `tests/test_ecoute.py`
(`TestLeCompresseurDUnInstrument`), `tests/test_core.py` (lecture et écriture).

**Interfaces — produit :**

```python
# model.py — lu et écrit dans <audioCompressor>, pour un son comme pour un kit
COMPRESSOR_DEFAULTS = {"attack": 5 << 24, "release": 5 << 24, "ratio": 64 << 24,
                       "compHPF": 0, "compBlend": 2147483647}
Sound.compressor: dict[str, int]      # vide : rien dans le fichier, valeurs d'usine
Kit.compressor: dict[str, int]

# dsp.py
def instrument_compressor(stereo, threshold: float, post_fx: float,
                          settings: dict | None = None) -> np.ndarray
    # stereo (2, n) à l'échelle entière ; threshold : valeur brute du réglage (> 0) ;
    # post_fx : le volume post-effets du son ; rend (2, n), même échelle.
```

- [x] **Étape 1 : les essais, qui échouent.** `test_au_seuil_nul_le_son_ne_change_pas` (un
  preset rendu avant et après : identique au bit) ; `test_un_seuil_resserre_les_ecarts`
  (seuil au cran 40 sur une suite de notes fortes et douces : l'écart entre le niveau fort et
  le niveau doux diminue, la crête ne dépasse pas celle d'avant de plus de 1 dB) ;
  `test_il_part_d_une_machine_qui_tournait` (un silence reste un silence ; le premier bloc
  n'a pas de saut) ; `test_ses_reglages_viennent_du_fichier` (un taux plus fort comprime
  plus) ; `test_l_audio_compressor_se_lit_et_se_recrit` (aller-retour d'un `<sound>` et d'un
  `<kit>` : mêmes attributs, un son sans élément n'en gagne pas).
- [x] **Étape 2 :** les voir échouer.
- [x] **Étape 3 :** le modèle, `instrument_compressor` (les boucles de `_compressor_loop`,
  gain de base 1,35, `volAdjust = 1 << 27`, `finalVolume = post_fx >> 3`, sans la mise à
  l'échelle de la sortie), l'appel à la fin de `_sound_chain` sur le son sec.
- [x] **Étape 4 :** les voir passer ; `tests/test_ecoute.py`, `tests/test_core.py` entiers.
- [x] **Étape 5 :** mutations (`mutations_c4c_t1.py`), registre, instantané.

### Tâche 2 : l'étage d'un kit

**Fichiers :** `core/model.py` (l'égaliseur et `sidechainCompressorVolume` d'un kit),
`core/render.py` (`kit_stage`, `render_parts(split=True)`), `core/atelier.py` (`_raw_kit`),
`core/daw.py` (le même étage pour la page Morceaux), `tests/test_ecoute.py`
(`TestLEtageDUnKit`).

**Interfaces — produit :**

```python
# model.py : Kit.params porte aussi "bass", "treble", "bassFrequency", "trebleFrequency"
# (groupe <equalizer>) et "sidechainCompressorVolume" ; écrits seulement s'ils y sont.

# render.py
def render_parts(..., split: bool = False)
    # split : rend (sec (n, 2), envoi (n,)) à l'échelle entière, avant la réverbération.
def kit_stage(kit, dry, send, bpm: float, hits=None, reverb=None) -> np.ndarray
    # dry (2, n) : les rangées additionnées ; send (n,) : leur envoi vers la
    # réverbération ; rend (2, n) : l'étage du kit et la réverbération, échelle entière.
```

- [x] **Étape 1 : les essais.** `test_au_neutre_c_est_le_gain_d_avant` (un kit de la carte au
  neutre : le sec égale l'ancien `kit_gain` au millième près, la réverbération des rangées
  suit le volume du kit) ; `test_le_passe_haut_retire_le_grave` ; `test_la_place_penche`
  (le canal du côté choisi reste, l'autre baisse — la loi de la machine) ;
  `test_l_envoi_nourrit_la_reverberation` ; `test_la_pompe_baisse_sur_chaque_coup` (le
  volume de sidechain au cran 25 : le niveau tombe après un coup et remonte) ;
  `test_le_seuil_comprime` ; `test_l_egaliseur` (grave +, aigu −) ;
  `test_l_egaliseur_et_la_pompe_se_lisent_et_se_recrivent`.
- [x] **Étape 2 :** les voir échouer.
- [x] **Étape 3 :** `kit_stage` dans l'ordre du firmware — saturation, filtres, réduction,
  mod FX, égaliseur, delay, envoi et volume et place (rampe de la pompe), compresseur — avec
  les fonctions de `dsp` déjà portées pour un son ; `_raw_kit` et `daw` l'appellent.
- [x] **Étape 4 :** les voir passer ; le banc des morceaux de la carte (`tests/test_daw.py`,
  `tests/test_atelier.py`) inchangé.
- [x] **Étape 5 :** mutations, registre, instantané.

### Tâche 3 : la tranche règle la machine

**Fichiers :** `delugeapp/core/strip.py` (neuf), `core/mixer.py` (`Strip`, `Space` retiré),
`core/soundedit.py` (les réglages qui manquent), `tests/test_tranche.py` (neuf).

**Interfaces — produit :**

```python
# mixer.py
@dataclass
class Strip:
    gain: float = 0.0            # dB, en direct
    pan: float = 0.0             # −1 … +1, en direct
    # Les réglages de la machine, au cran qu'elle affiche. None : tel que le son le porte.
    hpf: int | None = None       # passe-haut, 0 à 50
    bass: int | None = None      # grave, −25 à +25
    treble: int | None = None    # aigu, −25 à +25
    comp: int | None = None      # seuil du compresseur, 0 à 50
    duck: int | None = None      # pompe, 0 à 50
    reverb: int | None = None    # envoi vers la réverbération, 0 à 50
    echo: int | None = None      # quantité d'écho, 0 à 50
    bass_freq: int | None = None     # avancé, 0 à 50
    treble_freq: int | None = None
    comp_ratio: int | None = None
    comp_attack: int | None = None
    comp_release: int | None = None
    echo_time: int | None = None     # le calage du delay (soundedit « delay.sync »)
    def neutral(self) -> bool    # gain et pan à 0, tout le reste None

# strip.py
KEYS = ("hpf", "bass", "treble", "comp", "duck", "reverb", "echo")
ADVANCED = ("bass_freq", "treble_freq", "comp_ratio", "comp_attack", "comp_release",
            "echo_time")
def carried(target, key: str) -> int          # ce que le son (Sound) ou le kit (Kit) porte
def shown(target, strip, key: str) -> int     # ce que la tranche veut, sinon carried
def describe(target, strip, key: str) -> str  # « ≈ 180 Hz », « éteint », « 4:1 », « 1/8 »
def applied(target, strip, source: bool = False)   # une COPIE du son ou du kit, réglée
def changes(target, strip) -> list[tuple[str, int, int]]   # (clé, avant, après) qui diffèrent
def pump_ready(project) -> tuple[bool, str]   # la pompe a-t-elle une source ? sinon pourquoi
def pump_source(kit)                          # une COPIE du kit dont une rangée envoie
```

* Un synthé : `hpf` → `hpfFrequency` ; `bass`, `treble` → l'égaliseur du son ; `comp` →
  `compressorThreshold` ; `duck` → la force du câble *sidechain* → volume (créé s'il manque,
  retiré à 0) ; `reverb` → `reverbAmount` ; `echo` → `delayFeedback` ; avancés :
  `bassFrequency`, `trebleFrequency`, l'`audioCompressor`, `delay.sync`.
* Un kit : les mêmes noms dans `kit.params` (l'étage du kit) ; `duck` →
  `sidechainCompressorVolume`.
* `source=True` : la copie d'un kit dont **aucune** rangée n'envoie au sidechain reçoit un
  envoi sur sa grosse caisse (la rangée nommée KICK, sinon la première) — la pompe a besoin
  d'une source ; un kit qui en a une la garde.

- [x] **Étape 1 : les essais** (`tests/test_tranche.py`) : une tranche neutre rend une copie
  **égale** au son ; chaque clé posée se relit par `soundedit.value` ou `kit.params` ; la
  pompe crée, règle et retire son câble ; `changes` ne dit que ce qui diffère ; `describe`
  parle (Hz, « éteint », taux) ; `pump_ready` dit non sans batterie, et pourquoi ;
  `pump_source` ne touche pas un kit qui envoie déjà.
- [x] **Étapes 2 à 5 :** rouge, code, vert, mutations, registre, instantané.

### Tâche 4 : l'écoute passe par le calcul

**Fichiers :** `core/atelier.py` (`passage`, `_track_print`, `raw_tracks`, `listen_sounds`),
`core/mixer.py` (`Engine` : tranches réduites au niveau et à la place ; retours retirés ;
`bounce`, `measure_song`, `master_song`), `core/mixdsp.py` (ce qui ne sert plus s'en va),
`core/mixanalysis.py`, `tests/test_mixer.py`, `tests/test_mixdsp.py`, `tests/test_atelier.py`.

* `passage()` donne à chaque piste la copie réglée (`strip.applied`) ; la piste source de la
  pompe reçoit `source=True` si une tranche pompe.
* Le moteur ne fait plus que `gain`, `pan`, la marge, la sortie du Deluge et le reste de la
  sortie (ton, colle, largeur, limiteur — le « master audio » d'aujourd'hui, que la partie D
  reprendra). `Mix.space` et `Meters.returns` disparaissent.
* Une piste MIDI ou CV garde son son d'essai ; sa tranche n'a que `gain` et `pan`.

- [x] **Étape 1 : les essais.** `test_une_console_au_neutre_sonne_comme_avant` (les pistes
  brutes d'un morceau de la carte, avant et après ce chantier : identiques — l'ancien rendu
  exporté de `33802ac` sert de témoin) ; `test_un_passe_haut_s_entend` ;
  `test_la_pompe_s_entend_et_a_sa_source` ; `test_un_reglage_ne_recalcule_que_sa_piste` ;
  `test_le_moteur_ne_fait_plus_que_niveau_et_place`.
- [x] **Étapes 2 à 5.**

### Tâche 5 : un cache à deux étages

**Fichiers :** `core/render.py` (`render_parts`, `_part_fingerprint`), `tests/test_ecoute.py`.

* Ce qui fait les **voix** d'une partie (notes, oscillateurs, filtres, enveloppes…) et ce qui
  fait ses **effets** (`_sound_chain` : place, réduction, mod FX, égaliseur, delay, envoi,
  volume, pompe, compresseur) ont chacun leur empreinte ; le cache garde les voix
  additionnées d'une boucle. Un réglage d'effets ne recalcule pas les voix.
* Un morceau entier ne garde pas ses voix (`_TrackCache`) : elles pèseraient autant que lui.

- [x] **Étape 1 : les essais.** `test_un_envoi_ne_recalcule_pas_les_voix` (compter les voix
  rendues) ; `test_un_passe_haut_les_recalcule` ; `test_le_son_est_le_meme_avec_ou_sans_cache`
  (au bit) ; `test_un_morceau_entier_ne_garde_pas_ses_voix`.
- [x] **Étapes 2 à 5**, puis **mesurer** sur une boucle de 8 mesures et sur un morceau entier
  de sa carte : le temps d'un réglage d'effets, d'un passe-haut.

### Tâche 6 : le master du Deluge

**Fichiers :** `core/mixer.py` (`Master`), `core/atelier.py` (`Project`, `from_song`,
`passage`, `raw_tracks`), `core/songwriter.py` (`<reverb>`, `<audioCompressor>` du morceau),
`core/daw.py` (la réverbération du morceau lue), `tests/test_mixer.py`, `tests/test_core.py`.

```python
@dataclass
class DelugeMaster:                 # ce que la machine porte pour le morceau entier
    comp: int | None = None         # « Colle » : le seuil du compresseur maître, 0 à 50
    comp_ratio, comp_attack, comp_release, comp_hpf, comp_blend: int | None = None
    room: int | None = None         # la réverbération du morceau : taille, 0 à 50
    damping: int | None = None      # amortissement
    width: int | None = None        # largeur (avancé)
Master.deluge: DelugeMaster         # None partout : ce que le morceau porte déjà
```

* Un morceau ouvert de la carte arrive avec **les siens** (lus dans son fichier) ; un morceau
  composé ici, avec ceux d'un morceau neuf.
* L'écoute : `dsp.OutputStage(compressor)` et `render_parts(reverb=…)` les prennent.
* La marge reste ce qu'elle est (reportée dans le volume des pistes à l'écriture).

- [x] **Étapes 1 à 5** : `test_la_colle_resserre_la_sortie`, `test_la_taille_allonge_la_queue`,
  `test_un_morceau_de_la_carte_garde_les_siens`, `test_ils_s_ecrivent_dans_le_morceau`.

### Tâche 7 : la console

**Fichiers :** `ui/widgets/console.py` (`_PANE_KNOBS`, `StripPane`, `ConsoleStrip`,
`ReturnStrip` retiré, le volet de la sortie), `ui/pages/atelier.py` (l'étape Mixer, l'étape
Masteriser), `ui/aide.py`, les catalogues, `tests/test_ui.py`.

* Le bouton montre **le cran de la machine** (« Réverb. 12 ») et, dessous, ce qu'il veut dire
  (« ≈ 180 Hz ») ; tant qu'on n'y touche pas, la tranche ne dit rien et le bouton montre ce
  que porte le son. Un double-clic rend « tel que le son le porte ».
* Niveau simple : Place, Passe-haut, Grave, Aigu, Compression, Pompe, Réverb., Écho. Niveau
  avancé : les fréquences du grave et de l'aigu ; le taux, l'attaque et la relâche du
  compresseur ; le temps de l'écho.
* La pompe sans batterie est éteinte et dit pourquoi ; une piste MIDI ou CV n'a que le
  niveau et la place, et une phrase : « sur l'ordinateur seulement ».
* Les deux retours du studio et le médium s'en vont ; la réverbération et le compresseur du
  morceau se règlent à l'étape Masteriser, sous « Sur le Deluge » (la partie D en fera un
  volet).
* Un réglage qui recalcule une piste le fait en fond, sans couper la boucle ; pendant le
  calcul la tranche le dit.

- [x] **Étapes 1 à 5**, essais qui cliquent ; rendus à 980, 1 440 et 1 920 px, deux langues,
  deux niveaux, regardés.

### Tâche 8 : l'écriture

**Fichiers :** `core/atelier.py` (`_reported`, `mix_report`, `_report_on`, `to_song_spec`,
`writing_mode`), `ui/pages/atelier.py` (le plan d'écriture), `tests/test_atelier.py`,
`tests/test_ui.py`.

* [Reporter le mixage sur le Deluge] reporte **tout** : le volume et la place (comme
  aujourd'hui, la place d'une batterie désormais aussi), et chaque réglage de la tranche ;
  la source de la pompe ; le compresseur et la réverbération du morceau.
* Le plan dit, piste par piste, ce qui change : « Basse : volume 50 → 25, passe-haut 0 → 12,
  pompe 0 → 20 ».
* Un morceau de la carte dont le mixage est à reporter est **rebâti** (c'est déjà la règle
  quand un volume a changé), et le plan dit pourquoi ; décoché, l'écriture est celle d'avant.

- [x] **Étapes 1 à 5.**

### Tâche 9 : l'essai d'égalité

**Fichiers :** `tests/test_atelier.py` (`TestLEcouteEstLeMorceauEcrit`), `core/atelier.py`.

* Un projet composé, mixé (un passe-haut, une pompe, un envoi, une place de batterie, la
  colle, la taille de la réverbération), écrit sur une carte jetable, relu
  (`atelier.from_song`) : les pistes brutes du morceau relu **égalent** celles de l'écoute du
  projet avec son mixage — à la quantification près du niveau (un cran se relit exact : le
  volume s'écrit plus fin qu'un cran) ; la sortie aussi.
* Le même pour un morceau de la carte (`morceau_de_la_machine`) complété et mixé.

- [x] **Étapes 1 à 5.** Ce que l'essai montre de travers se corrige ici, essai rouge d'abord.

### Tâche 10 : le guide parle la machine

**Fichiers :** `core/guide/mixing.py`, `core/mixanalysis.py`, `tests/test_mixguide.py`, le banc
des morceaux (`.superpowers/outils/`), `ui/pages/atelier.py` (l'écoute « Tel quel » / « Avec… »).

* Les cinq points restent ; leurs propositions se disent au cran de la machine (un passe-haut
  à 12, une pompe à 20, un envoi à 8) et se posent dans les champs neufs de la tranche.
* Leurs seuils sont repassés au banc de ses morceaux ; ce qui change est consigné.
* « Tel quel » et « Avec… » restent sans attente : les deux versions de la piste sont
  rendues une fois, puis le moteur bascule.

- [x] **Étapes 1 à 5.**

### Tâche 11 : les brouillons d'avant

**Fichiers :** `core/atelier.py` (`load_draft`, `_convert_mix`), `core/guide/` (le mot dit une
fois), `tests/test_atelier.py`.

* Niveaux et places à l'identique ; passe-haut (Hz), grave et aigu (dB), compression, pompe
  et envois convertis au plus proche cran de la machine ; le médium, les retours et leurs
  réglages retirés.
* Le guide le dit **une fois**, à l'ouverture : ce qui a été converti, ce qui est parti.

- [x] **Étapes 1 à 5.**

### Tâche 12 : le manuel et les explications

**Fichiers :** `delugeapp/docs/manuel.fr.md`, `manuel.en.md`, `ui/aide.py`, `README.md`.

- [x] L'étape Mixer récrite (la tranche règle la machine ; ce qui se recalcule ; la pompe et
  sa source ; MIDI et CV) ; « Sur le Deluge » à l'étape Masteriser ; le plan d'écriture ;
  « Ce qui écrit sur la carte » ; les essais du manuel.

### Tâche 13 : regarder, mesurer, consigner

- [x] **Étape 1 :** les mesures à sa taille (une boucle, un morceau entier de sa carte : un
  réglage d'effets, un passe-haut, l'ouverture de l'étape Mixer) — **avant** la relecture.
- [x] **Étape 2 :** la revue des écrans contre `33802ac` (machine au repos).
- [x] **Étape 3 :** la relecture (les cinq points ci-dessus), ses correctifs par essai rouge.
- [x] **Étape 4 :** la campagne de mutations de la partie ; les mutations des chantiers 1 à 3
  et des parties A et B que celle-ci a périmées (`mutations_perimees.py`,
  `mutations_selecteurs.py`) ; la suite entière, pytest et unittest.
- [x] **Étape 5 :** SPEC, REPRISE, `ameliorations.md`, README ; le document des décisions ;
  la mémoire.

---

## Ce qui s'est écarté du plan (registre de la partie)

* **La tranche porte `Strip.deluge`** (un `DelugeStrip`), plutôt que ses réglages de machine à
  plat dans `Strip` : le niveau et la place restent du moteur, le reste est de la machine.
* **La tâche 8 (l'écriture) est passée avant la tâche 7 (la console)** : son cœur n'en dépend pas.
* **Un nettoyage s'est ajouté après la tâche 11** — « le studio d'avant s'en va » : le moteur et
  `mixdsp` perdent l'égaliseur, le compresseur, la pompe et les retours de l'ordinateur ; le
  guide lit le niveau d'une piste avant sa pompe (rendu sans pompe) ; les classes de réglages
  refusent un champ inconnu (`mixer._OnlyFields`).
* **La relecture finale** a été faite par un agent neuf, en lecture seule, sur tout le diff de
  la partie : trois défauts importants et des mineurs, corrigés avec un essai vu rouge
  (registre, lignes « Final: »).
