# SPEC — Noctiluca (application Python pour Synthstrom Deluge)

> L'application s'est appelée **Deluge Companion** jusqu'au 5 novembre 2026 ; le nom était
> pris par un autre outil de la communauté, et « DELUGE » est une marque de Synthstrom
> Audible. Le changement de nom et la reprise des dossiers : §4.1.

**Projet racine :** `C:\Users\sebas\Desktop\Informatique\Deluge app`
**Package :** `delugeapp/` — **Point d'entrée :** `main.py` à la racine du projet.
**Python cible :** 3.11+ (testé 3.11 et 3.13, Windows).
**Dépendances autorisées :** `PyQt6`, `numpy`, `numba` (recommandé : il compile le moteur
d'écoute, §4.41), `matplotlib` (optionnel), `sounddevice` (optionnel), `Pillow` (optionnel).
**Rien d'autre.** Tout import optionnel doit être protégé par `try/except ImportError`
avec dégradation gracieuse (pas de crash si absent). La construction des paquets
distribués emploie en plus PyInstaller et Pillow, que l'application n'importe jamais (§8).
**Langues de l'interface : français et anglais**, au choix dans le menu « Langue » (§5.26).
Le français est la langue **source** : chaque libellé, menu, message et infobulle s'écrit en
français dans le code, et c'est ce texte qui sert de clé à sa traduction anglaise
(`delugeapp/i18n/`). Les noms de code (classes, fonctions, variables) en anglais.

---

## 0. Règles générales impératives

1. **Encodage** : tous les fichiers `.py` en UTF-8, avec `# -*- coding: utf-8 -*-` en tête.
2. **Aucune écriture destructive sans confirmation** : toute fonction qui modifie/déplace/supprime
   sur la carte SD doit être *dry-run par défaut* (`apply: bool = False`) et retourner la liste des
   opérations prévues.
3. **Jamais de `print()`** dans `delugeapp/` — utiliser le module `logging` (`log = logging.getLogger(__name__)`).
4. **Chemins** : toujours `pathlib.Path`. Les chemins internes à la carte SD sont stockés en
   **relatif, séparateur `/`**, exactement comme le Deluge les écrit (`SAMPLES/DRUMS/Kick/808 Kick.wav`).
5. **Comparaison de chemins insensible à la casse** (la carte est en FAT32) — voir `core.sdcard.norm_rel()`.
6. Pas de travail bloquant long dans le thread UI : utiliser `QThread`/`QRunnable` (voir §6.1).
7. Chaque module core doit être importable sans Qt (`import delugeapp.core.X` ne doit jamais importer PyQt6).
8. Docstrings en français, concises.

---

## 1. Faits vérifiés sur le format Deluge (NE PAS RE-DÉDUIRE — c'est mesuré sur la carte réelle)

> **Le firmware de la machine (5 novembre 2026) : la 1.3.0 définitive.** Tag `v1.3.0`,
> commit `156500e`, fichier `deluge-c1_3_0.bin` à la racine de sa carte ; identité SysEx
> `01 03 00` et `firmwareVersion="c1.3.0"` dans les fichiers, comme la bêta. Le code cité
> dans cette SPEC l'a été au commit `102cf9f` (la bêta du 18 octobre), dont la définitive
> descend en 54 corrections. Relues une à une : seuls changent, pour l'application,
> l'élément `<performanceView>` des morceaux (plus écrit, plus lu — les morceaux de la bêta
> le portent, sans effet sur nos lectures), l'`outputRecordingIndex` d'une piste audio sans
> source (`-1`), le passe-haut de la réverbération du morceau, enfin appliqué au chargement
> (nos morceaux écrivent `hpf="0"`, celui de l'écoute), la somme des câbles vers un
> paramètre exponentiel, qui sature au lieu de déborder (l'écoute la bornait déjà), et le
> DX7, permis dans un kit (lu, écouté en dent de scie). Protocole des fichiers par SysEx,
> écran, identité : inchangés, sauf un bloc d'écriture sans mémoire, qui répond désormais
> par une erreur. Rien à modifier dans le code ; détail dans REPRISE §3 sexquadragies.

### 1.1 Arborescence de la carte SD
```
<racine>/
  SONGS/*.XML            morceaux
  SYNTHS/**/*.XML        presets de synthé (sous-dossiers autorisés, profondeur quelconque)
  KITS/**/*.XML          kits de batterie
  SAMPLES/               échantillons (.wav, .aiff)
    DRUMS/<Kick|Snare|HatC|HatO|Clap|Rim|TomH|TomM|TomL|Crash|Ride|China|Cowbell|Block|
           Claves|ConH|ConM|ConL|Guiro|Shaker|Tambourine|Timpany|Other>/
    MULTISAMPLES/<instrument>/...
    Artists/<nom>/...
    CLIPS/ RECORD/ RESAMPLE/ STEMS/
  deluge-*.bin           firmware (UN SEUL autorisé à la racine)
  CommunityFeatures.XML  réglages firmware communautaire
  MIDIFollow.XML
```
Dossiers à ignorer systématiquement : `System Volume Information`, `.Spotlight-V100`,
`.Trashes`, `.Trash-*`, `.fseventsd`, `$RECYCLE.BIN`, `.git`.
Fichiers à ignorer : tout nom commençant par `._` (AppleDouble macOS), `.DS_Store`, `Thumbs.db`.

### 1.2 Deux dialectes XML coexistent sur la même carte
- **Dialecte « éléments »** (firmware 2.x) : `<osc1><type>saw</type><transpose>0</transpose></osc1>`
- **Dialecte « attributs »** (firmware 3.0+) : `<osc1 type="saw" transpose="0" />`
Le lecteur doit gérer les deux de façon transparente. L'écrivain doit **conserver le dialecte
d'origine** lors d'une modification, et utiliser le dialecte « attributs » pour les fichiers créés.

### 1.3 Anomalies réelles présentes sur la carte (le parseur DOIT les absorber)
| Anomalie | Exemple | Traitement |
|---|---|---|
| Document multi-racines (fw 2.x) | `<firmwareVersion>2.0.0-beta</firmwareVersion>` puis `<sound>` en frères | envelopper dans une racine de synthèse `<delugeFile>` |
| `&` non échappé dans un attribut | `fileName="…/Tenor & Alto Sax G2.wav"` | remplacer `&` non suivi d'une entité valide par `&amp;` |
| Octets non-UTF-8 / caractères XML interdits | `name="\xff\xff…"` dans `<device>` MIDI | décoder `utf-8, errors='replace'` puis filtrer les caractères hors plage XML 1.0 |
| Déclaration XML puis contenu | — | retirer la déclaration avant d'envelopper |
Sur 1000 fichiers de la carte, ce traitement fait passer le taux d'échec de 14 % à 0,1 %.

### 1.4 Paramètres en virgule fixe
Les valeurs `0x…` sont des entiers **32 bits signés** (complément à 2).
- `0x80000000` = −2147483648 = **minimum**
- `0x00000000` = 0 = **milieu**
- `0x7FFFFFFF` = +2147483647 = **maximum**

Deux familles :
- **unipolaire** (volume, résonance, attaque, reverbAmount…) : l'écran du Deluge affiche **0 à 50**.
  `affichage = round((v + 2147483648) / 4294967295 * 50)`
- **bipolaire** (pan, patchCable amount, equalizer bass/treble…) : affichage **−25 à +25**
  (pan) ou **−50 à +50** (patch cables). `amount` de patchCable : **`0x40000000` = +50**
  (corrigé le 10/10/2026, cf. encadré ci-dessous).

> **Correction mesurée (10/10/2026) — l'échelle des câbles de modulation.**
> La rédaction initiale annonçait `0x7FFFFFFF` = +50 pour l'`amount` d'un `patchCable`,
> comme pour les autres paramètres. C'est le **double** de la réalité.
> Mesure sur les **7 025 câbles** des presets, kits et morceaux de la carte :
> * aucune valeur ne dépasse `0x40000000` (ni en positif, ni en négatif) ;
> * **1 925 valent exactement `0x3FFFFFE8` ≈ `0x40000000`** — c'est la valeur la plus
>   fréquente, cinq fois plus que la suivante, signature du maximum de l'interface ;
> * avec l'échelle `0x40000000` → 50, les profondeurs tombent exactement dans [−50, +50].
>
> L'échelle pleine est donc `model.PATCH_CABLE_FULL = 0x40000000`, soit **la moitié** de
> celle des paramètres ordinaires. Utiliser `to_display(..., scale=100)` sur l'échelle
> int32 complète divisait toutes les profondeurs affichées par deux, et faisait écrire au
> générateur des modulations deux fois trop faibles.
> Passer par `PatchCable.display()` / `PatchCable.amount_from_display()`, jamais par
> `fixedpoint.to_display` directement. Couvert par `TestPatchCableScale`.

Champs entiers bruts (pas hex) : `transpose`, `cents`, `num`, `detune`, `spread`, `syncLevel`,
`numOctaves`, `retrigPhase`, `attack`/`release` du compresseur, `rangeTopNote`,
`startMilliseconds`/`endMilliseconds`, `startSamplePos`/`endSamplePos`, `clippingAmount`, `maxVoices`.

### 1.5 Vocabulaire vérifié (valeurs réellement rencontrées + valeurs connues du firmware)
```
osc type      : sine square triangle saw analogSquare analogSaw sample wavetable
                inLeft inRight dx7 (dx7 = firmware communautaire c1.x)
lfo type      : sine triangle square saw sah rwalk warbler
mode (sound)  : subtractive fm ringmod
polyphonic    : poly mono legato choke auto (anciens fichiers : 0 = auto, 2 = choke,
                tout autre nombre = poly)
lpfMode       : 24dB 12dB 24dBDrive SVF_Band SVF_Notch (c1.x ajoute les SVF)
hpfMode       : HPLadder SVF_Band SVF_Notch
filterRoute   : H2L L2H PARA
modFXType     : none flanger chorus phaser StereoChorus TapeWarble dimension grainFX
arp mode      : off up down both random  (c1.x : arpMode off/arp + noteMode + octaveMode)
noteMode      : up down upDown asPlayed random   (c1.2.1 ; pas de « downUp »)
octaveMode    : up down upDown alt random        (c1.2.1 ; « alt » et non « alternate »)
patchCable source      : envelope1 envelope2 lfo1 lfo2 velocity note aftertouch random
                         compressor sidechain x y
patchCable destination : volume pitch lpfFrequency lpfResonance hpfFrequency hpfResonance
                         oscAVolume oscBVolume oscAPitch oscBPitch oscAPhaseWidth oscBPhaseWidth
                         oscAWavetablePosition oscBWavetablePosition noiseVolume
                         modulator1Volume modulator2Volume modulator1Pitch modulator2Pitch
                         carrier1Feedback carrier2Feedback modFXRate modFXDepth modFXFeedback
                         modFXOffset delayRate delayFeedback reverbAmount arpRate
                         arpGate stutterRate sampleRateReduction bitcrushAmount pan range
                         portamento env1Attack env1Decay env1Sustain env1Release
                         env2Attack env2Decay env2Sustain env2Release lfo1Rate lfo2Rate
                         lpfMorph hpfMorph waveFold compressorThreshold
```
`syncLevel` : 0 = off, 1..9 = 2^n divisions (7 ≈ noire/16ᵉ selon contexte).

> **Correction mesurée (12 octobre 2026).** Cette liste donnait des noms que le firmware
> ne connaît pas : `SVF_Bandpass`, `stereoChorus`, `warble`, `grain`, `sampleAndHold`,
> `randomWalk`. Les bons noms viennent du code du firmware communautaire
> (`util/functions.cpp`, `filters/filter_config.cpp`, `modulation/params/param.cpp`).
> Une chaîne inconnue est lue comme la valeur par défaut (LFO triangle, aucun effet…).
> Surtout, **une destination de câble ne porte pas toujours le nom du paramètre** :
> `oscAPulseWidth` se vise par `oscAPhaseWidth` (295 câbles sur la carte, aucun
> autrement), `modulator1Amount` par `modulator1Volume`, `bitCrush` par
> `bitcrushAmount`. La table est `model.CABLE_DESTINATIONS`.

> **Correction mesurée (15 octobre 2026) — trois noms que le firmware lit mal.**
> Lus dans le code de la machine (tag `release_1_2_1`, `util/functions.cpp` et
> `filters/filter_config.cpp`) :
> * `octaveMode="upDown"` est **relu comme `random`** (`stringToArpOctaveMode`), alors
>   que la machine l'écrit pour le mode aller-retour : ce mode ne survit pas à un
>   enregistrement ;
> * le mode de filtre **éteint** n'a pas de nom (`filterMap` s'arrête avant `OFF`) : la
>   machine écrit ce qui suit en mémoire — `lpfMode="flanger"`, six fois dans quatre
>   morceaux de la carte — et relit **tout nom inconnu comme éteint**. `"off"` s'écrit donc sans risque ;
> * l'ancien câble `destination="range"` + `rangeAdjustable="1"` (avant 3.2) est relu par
>   toutes les versions ; la machine le réécrit en `<depthControlledBy>`.

### 1.6 Notes des morceaux
`<noteRow y="81" noteDataWithLift="0x…" />` ou `noteData="0x…"`.
Blob hexadécimal, **une note par groupe fixe de caractères** :
- `noteData` → **20 caractères** : `pos(8) length(8) velocity(2) condition(2)`
- `noteDataWithLift` → **22 caractères** : `pos(8) length(8) velocity(2) lift(2) condition(2)`
  — **le lift précède la condition** (corrigé le 10/10/2026, cf. encadré ci-dessous).
Valeurs signées 32 bits pour `pos` et `length`. Résolution : **une mesure 4/4 vaut
`96 << inputTickMagnitude` ticks** (`Song::getBarLength`) — 192 dans les morceaux 3.x
(magnitude 1), **384 dans les morceaux c1.2.1** (magnitude 2), où une double-croche vaut
24 ticks. `length="1536"` fait donc 8 mesures en 3.x, **4 en c1.2.1**.
`y` = numéro de ligne (note MIDI pour un clip mélodique, index de rangée pour un kit).
`condition` : 0x14 (20) = toujours ; valeurs < 20 = probabilité (×5 %) ; ≥ 0x80 = itération.
Des valeurs 21 à 26 existent aussi sur la carte (conditions spéciales du firmware) :
les traiter comme « toujours » plutôt que comme une probabilité.

> **Correction mesurée (10/10/2026) — ordre des champs de `noteDataWithLift`.**
> La version initiale de ce paragraphe annonçait `… condition(2) lift(2)`. C'est l'inverse.
> Mesure sur les 403 notes de la carte qui portent un lift :
> l'octet en position 18–20 vaut `0x40` pour **100 %** d'entre elles — c'est le `lift`,
> dont la valeur par défaut est 64 ; l'octet en position 20–22 vaut `0x14` pour **92,8 %**
> — c'est la `condition` « toujours », le reste étant des probabilités (2 à 16) et une
> itération (134). L'ordre retenu dans `core/model.py` est donc
> `pos(8) length(8) velocity(2) lift(2) condition(2)`, couvert par le test
> `TestNotes.test_blob_22_caracteres`.

> **Correction mesurée (14 octobre 2026) — la résolution dépend du morceau.** Ce
> paragraphe disait « une noire = 24 ticks, une mesure = 96 » : c'est l'horloge
> **extérieure** (celle de la formule du tempo, §4.5), pas celle des notes. Mesuré sur
> les notes des 46 morceaux de la carte : à magnitude 1, les clips font 192, 384, 768
> ticks et l'écart minimal entre deux notes est 12 (la double-croche) ; à magnitude 2,
> 384, 1 536, 3 072 et 24. Conséquences corrigées : la page Morceaux comptait 2 à 4 fois
> trop de mesures, et les exports « Clip en MIDI » / « Morceau en MIDI » sortaient 2 à 4
> fois trop lents. `model.ticks_per_bar(m)`, `Clip.ticks_per_bar` (posé par le morceau),
> `midifile._ratio` ; l'index relit une fois les morceaux déjà analysés
> (`scan.SONG_READER`).
>
> Autre règle du lecteur (`NoteRow::readFromFile`) : sur une même rangée, une note qui
> commence **avant la fin de la précédente est ignorée**. Un écrivain doit raccourcir la
> première (`songwriter._clean_notes`).

> **Correction mesurée (22 octobre 2026) — le firmware 1.3 lit un autre format.**
> Lu dans le code de la machine (1.3, commit `102cf9f`, `NoteRow::readFromFile`) : un
> morceau qui se **déclare** `c1.3.0` ou plus récent ne lit ses notes que dans
> `noteDataWithSplitProb`, **28 caractères** par note :
> `pos(8) length(8) velocity(2) lift(2) probabilité(2) iterance(4) fill(2)` — probabilité
> 20 = toujours, iterance `0000` = éteinte, fill `00` = aucun. `noteDataWithLift` n'y est
> lu que pour les morceaux plus anciens ; la branche de développement écrit
> `noteDataWithIteranceAndFill` (26 caractères). Un morceau enregistré une fois en 1.3 ne
> parle donc plus que ce format. `model.NOTE_BLOBS` lit les quatre
> (`decode_notes(blob, width=)`), `model.note_blob_tag(firmware)` dit lequel écrire, et
> `Note` porte `iterance` et `fill`. Vérifié sur 195 morceaux : **aucune note lue
> autrement** qu'avant. La copie de travail, le soir même : 52 morceaux — 40 en 3.0.4
> (`noteData`), 11 en c1.2.1 (`noteDataWithLift`) et **Calm Down, réenregistré par la
> machine en 1.3** à 17 h 15 (`firmwareVersion="c1.3.0"`,
> `earliestCompatibleFirmware="4.1.0-alpha"`). Ses 162 notes confirment l'ordre des
> champs : probabilité 20 pour 160 d'entre elles, iterance `0000` pour 154 (huit en
> portent une : `0201`, `0301`, `0401`), fill `00` pour toutes ; une note garde une
> ancienne condition 134. Une copie complétée par `songinsert` (§4.37) relit ses 318
> notes, toutes au format 28 caractères, arrangement identique à l'octet.
>
> Les clips d'une piste MIDI ou CV se lisent aussi : `Clip.kind` (`midi`, `cv`, `kit`,
> `synth`, `audio`), `Clip.channel` (attribut `midiChannel` ou `cvChannel`, compté de 0),
> `Clip.suffix` (`midiChannelSuffix`). Les morceaux de l'utilisateur ont 20 pistes MIDI,
> aucune CV.

### 1.7 Chemins d'échantillons
`fileName` est relatif à la racine SD, séparateur `/`, **casse non fiable**
(`SAMPLES/Multisamples/…` alors que le dossier réel est `SAMPLES/MULTISAMPLES`).
La résolution doit donc être insensible à la casse.

### 1.8 Ce que le Deluge lit comme échantillon

Lu dans le code du firmware de la machine (1.3 bêta, tag `beta` = commit `102cf9f`,
celui du fichier `deluge-v1_3_0-beta+2026_10_18-102cf9f.bin` de sa carte) :
`AudioFileManager::loadAudioFile`, `AudioFile::loadFile`, `isAudioFilename`.

| | accepté | refusé (`FILE_UNSUPPORTED`) |
|---|---|---|
| nom | `.wav`, `.aif`, `.aiff`, sans point initial | tout le reste, `.aifc` compris |
| conteneur | `RIFF…WAVE`, `FORM…AIFF` | `RIFX`, `RF64`/`BW64`, `FORM…AIFC` |
| codage WAV | PCM 8/16/24/32 bits, flottant 32 bits | **`WAVE_FORMAT_EXTENSIBLE` (0xFFFE)**, A-law, µ-law, flottant 64, compressés |
| AIFF | bloc `COMM` de 18 octets exactement, 8/16/24/32 bits | |
| canaux | 1 ou 2 | 3 et plus |
| fréquence | 5 000 à 96 000 Hz | au-delà |

L'en-tête étendu est écrit par beaucoup de logiciels de MAO pour le 24 bits : le Deluge
le refuse alors qu'il lirait les mêmes données sous un en-tête simple.

> **Mesuré** (18 octobre 2026) : les 1 745 échantillons de la carte et les 1 125 vrais
> WAV du PC de l'utilisateur (deux packs téléchargés) respectent tous ces règles ;
> 169 autres fichiers `.wav` du PC sont des parasites `._*` de macOS. L'écrivain de
> l'application (`wav.write`) produit des fichiers lisibles, sauf deux cas absents de
> la carte : le flottant 64 bits, et l'AIFF flottant (écrit en AIFC).

---

## 2. Identité graphique (reprise du « Guide du Deluge » de l'utilisateur)

Source : `C:\Users\sebas\Desktop\Informatique\Guide deluge\build\style.py`.
**Palette à reproduire exactement** dans `delugeapp/ui/theme.py` :
```python
INK="#15181E"  INK_SOFT="#3B424E"  GREY="#7A828F"  GREY_LIGHT="#C3C9D2"
PAPER="#FFFFFF"  PAPER_WARM="#FAF8F4"
PANEL="#171C25"  PANEL_HI="#222934"  PANEL_LO="#0A0D12"  # cf. encadré ci-dessous
GOLD="#C79A22"  GOLD_HI="#EBC65C"  GOLD_LO="#8A6A12"
PAD_RED="#F2453D"    PAD_ORANGE="#FF8C1A"  PAD_AMBER="#FFC400"  PAD_YELLOW="#F5E13C"
PAD_GREEN="#3DD160"  PAD_MINT="#2FD3A6"    PAD_CYAN="#28C4E0"   PAD_BLUE="#3E86F5"
PAD_INDIGO="#6B5CE7" PAD_PURPLE="#A85BE0"  PAD_MAGENTA="#F04FA8" PAD_PINK="#FF7BB0"
PAD_OFF="#262A33"    PAD_DIM="#3A404C"     PAD_WHITE="#F2F4F8"
ACCENT="#1F7A8C"  ACCENT_2="#C4543C"  WASH="#EEF1F5"  WASH_2="#F6EEE4"
PAD_CYCLE = [RED, ORANGE, AMBER, YELLOW, GREEN, MINT, CYAN, BLUE, INDIGO, PURPLE, MAGENTA, PINK]
```
**Langage visuel :** fond `PANEL_LO`, panneaux `PANEL`, surfaces relevées `PANEL_HI`,
texte `PAD_WHITE`, texte secondaire `GREY`. Carrés arrondis (rayon 6–10 px) partout,
façon pads. L'emblème = grille 4×4 de pads colorés dans un disque sombre cerclé d'or.

**Deux corrections au dessin d'origine**, l'une et l'autre mesurées sur l'écran :

1. **Les trois surfaces se distinguent.** Elles ne se séparaient que de douze
   points de luminance : panneau et fond se confondaient, et l'écran entier
   paraissait d'un seul gris. Le fond descend à `#0A0D12`, les panneaux
   montent à `#171C25`, les bordures deviennent visibles (`BORDER="#333B48"`).

2. **L'accent n'est plus unique.** « Accent unique = `GOLD` » donnait neuf
   écrans rigoureusement identiques : rien ne disait où l'on était. L'or
   reste l'accent de l'application (en-tête, action principale, focus), mais
   **chaque page porte sa couleur**, prise dans les pads de la machine :

   | Page | Couleur | | Page | Couleur |
   |---|---|---|---|---|
   | Tableau de bord | `PAD_AMBER` | | Générateur | `PAD_MAGENTA` |
   | Échantillons | `PAD_CYAN` | | Boîte à outils | `PAD_MINT` |
   | Presets | `PAD_PURPLE` | | Santé | `PAD_ORANGE` |
   | Kits | `PAD_GREEN` | | Réglages | `PAD_INDIGO` |
   | Morceaux | `PAD_BLUE` | | | |

   Cette couleur sert, **et toujours de la même façon** : icône et liseré du
   bouton de navigation, bande de 3 px sous l'en-tête, pad à gauche du titre
   de la page, trait et libellé des titres de section, tuiles et raccourcis
   qui mènent à cette page. Un raccourci montre la couleur de **sa
   destination**, jamais celle de la page qui l'héberge — c'est tout
   l'intérêt.
Police : `Segoe UI` puis `DejaVu Sans` en repli ; monospace `Cascadia Mono`/`Consolas`.

**Troisième temps : la façade** (14 octobre 2026, voir §5.22). L'utilisateur
jugeait l'interface « trop classique » et « manquant cruellement de fun ».
Elle reprenait la palette du guide, pas ses signatures. Elle les reprend
désormais, tracées par `ui/art.py` d'après `build/figs_schema.py` et
`build/style.py` du guide :

* **le treillis** des ouvertures de partie — blocs de traitement (gain,
  oscillateur, filtre, mélange, modulation, matrice, retard) reliés par des
  pistes orthogonales à l'or sourd — en tête de chaque page, à sa couleur ;
* **le pad allumé** (halo de sa couleur, reflet en haut) et **le pad au
  repos** (cadre à l'or sourd et quatre points, « comme une diode au
  repos ») ;
* **l'écran OLED** de la machine (`figs_oled.py`) dans la barre du haut ;
* **la typographie de la couverture** : « DELUGE » en magenta, capitales
  espacées pour les étiquettes, titres de page en capitales.

Teintes ajoutées, toutes mesurées (§5.22) :
```python
CHROME="#0E1218"  CHROME_EDGE="#1E2530"     # la façade : barre du haut, colonne, barre d'état
OLED_BG="#04060A" OLED_FG="#FFFFFF" OLED_DIM="#8FB6CC" OLED_HI="#7FE3FF" OLED_EDGE="#1B3E52"
PAD_ETEINT="#191D25"                         # pad éteint de la couverture
CARD_TOP="#1B212B" BORDER_TOP="#323B4A"      # chanfrein des panneaux
```

La couleur d'une page ne se limite plus au décor : **ses contrôles la
prennent** — bouton principal, sélections, onglets, cases, curseurs,
jauges, jusqu'aux fenêtres de dialogue qu'elle ouvre. La couleur d'accent
des réglages devient celle de **la façade** (barre du haut, menus, fenêtres
ouvertes hors des pages).

---

## 3. Arborescence des fichiers à produire

```
main.py
requirements.txt
README.md
delugeapp/
  __init__.py                 __version__ = "1.0.0"
  config.py
  i18n/
    __init__.py               # tr, N_, untranslated, plural, tr_stored, formats (§5.26)
    en/
      __init__.py             # MODULES : les fichiers du catalogue ; load()
      ui_pages_health.py      # TEXTS : un fichier par module du code, nommé d'après lui
      …
  core/
    __init__.py
    fixedpoint.py
    units.py
    dxml.py
    sdcard.py
    model.py
    wav.py
    audio_out.py
    db.py
    scan.py
    analysis.py
    deps.py
    organize.py
    health.py
    backup.py
    genres.py
    synthgen.py
    kitgen.py
    theory.py
    rhythm.py
    accomp.py
    sketch.py
    midifile.py
    render.py
    samplefix.py
    similarity.py
    slicer.py
    songpack.py
    songwriter.py               # écrire un morceau du Deluge (§4.31)
    midiport.py                 # MIDI et SysEx par winmm (§4.28)
    midifollow.py               # la carte des contrôleurs (§4.29)
    midihub.py                  # le hub MIDI : claviers, Deluge et DAW reliés (§4.52)
    delugelink.py               # le lien vivant avec la machine (§4.30)
    delugesysex.py              # identité, ping, écran (§4.32)
    delugefiles.py              # la carte par USB, firmware 1.3 (§4.33)
    cardsync.py                 # copie de travail et synchronisation (§4.34)
    cardimport.py               # envoyer au Deluge, du PC vers la carte (§4.35)
    variation.py                # variations d'un clip (§4.36)
    songinsert.py               # compléter un morceau sans le réécrire (§4.37)
    atelier.py                  # le projet de l'atelier (§4.38)
    paramlaws.py                # les lois des réglages, lues dans le firmware (§4.39)
    soundedit.py                # les réglages d'un son, modifiables à la main (§4.40)
    dsp.py                      # le traitement du signal du firmware, porté (§4.41)
    songpatch.py                # retoucher un morceau dans une copie (§4.59)
    guide/                      # le guide du studio : lire, relever, juger, proposer (§4.59)
  data/
    deluge_tables.npz           # les tables du firmware (formes d'onde, tanh…) (§4.41)
  ui/
    __init__.py
    theme.py
    icons.py
    tasks.py
    aide.py                     # ce que fait chaque commande (§5.18)
    art.py
    songexport.py               # nommer, montrer le plan, écrire (§5.23)
    livewindow.py               # « Deluge en direct » (§5.17)
    cardwork.py                 # la copie de travail, côté interface (§5.24)
    sendfiles.py                # envoyer au Deluge : dépôt, plan, copie (§5.25)
    widgets/
      __init__.py
      common.py
      chrome.py
      padgrid.py
      waveform.py
      envelope.py
      knob.py
      piano.py
      filtercurve.py
      delugescreen.py           # l'écran de la machine, pixel pour pixel
      atelierviews.py           # le clip et la grille des sections (§5.28)
      hubviews.py               # la baie de brassage du hub MIDI (§5.37)
      soundeditor.py            # l'éditeur de son et sa fenêtre (§5.29)
      studio.py                 # les pièces du studio : zones, ruban, guide, tranche (§5.40)
      console.py                # la console de l'étape Mixer (§5.41)
    pages/
      __init__.py
      dashboard.py
      samples.py
      synths.py
      kits.py
      songs.py
      generator.py
      atelier.py                # l'Atelier (§5.28)
      toolbox.py
      hub.py                    # le hub MIDI (§5.37)
      health.py
      settings.py
    mainwindow.py
    spaces.py                   # les cinq espaces et leurs pages, sans Qt (§5.42)
tests/
  test_core.py                  # format, bibliothèque, audits (§7)
  test_generateurs.py           # découpés de test_core.py le 20 novembre 2026
  test_ecoute.py
  test_outils_audio.py
  test_deluge.py
  test_daw.py
  aides_coeur.py                # aides partagées par ces six fichiers
  test_ui.py
  test_i18n.py                  # le catalogue suit le code (§5.26)
  test_atelier.py               # variations, atelier, compléter, jouer calé (§4.36-4.38)
  test_hub.py                   # le hub MIDI, ports simulés (§4.52)
  test_retouche.py              # retoucher dans une copie, choisir l'écriture (§4.59)
  test_guide.py                 # le guide, sur un banc de morceaux (§4.59)
  aides_atelier.py              # une carte jetable, un morceau « à la manière de la machine »
  aides_guide.py                # des morceaux d'essai, des erreurs et des procédés à y glisser
  ports_simules.py              # des claviers et des sorties simulés, pour le hub
  i18n_analyse.py               # lecture du code par son arbre, sans l'importer
  deluge_simule.py              # un Deluge simulé, fidèle aux mesures
```

---

## 4. Contrats des modules core (signatures EXACTES — à respecter à la lettre)

### 4.1 `delugeapp/config.py`
```python
APP_NAME = "Noctiluca"
APP_ORG  = "Noctiluca"
LEGACY_APP_NAME = "Deluge Companion"; LEGACY_APP_ORG = "DelugeCompanion"
CONFIG_DIR: Path            # %APPDATA%/Noctiluca (créé au besoin)
DB_PATH: Path               # CONFIG_DIR/library.db
CONFIG_ENV = "NOCTILUCA_CONFIG"; LEGACY_CONFIG_ENV = "DELUGE_COMPANION_CONFIG"
def config_impose() -> str     # le dossier imposé (nouvelle variable, puis l'ancienne) ou ""
REPRISES: list[tuple[Path, Path, bool]]   # dossiers de l'ancien nom repris à ce lancement
def chemin_actuel(chemin: str) -> str     # un chemin sous un dossier renommé, traduit

@dataclass
class Settings:
    sd_path: str = ""              # racine de la carte SD (MODIFIABLE par l'utilisateur)
    recent_paths: list[str] = field(default_factory=list)
    audio_device: str | None = None
    autoplay: bool = True
    preview_volume: float = 0.8
    confirm_writes: bool = True
    always_backup_before_write: bool = True
    backup_dir: str = ""
    theme_accent: str = "#C79A22"
    language: str = "fr"
    scan_hash: bool = True         # calculer les empreintes (doublons)
    scan_analyze: bool = False     # analyse BPM/tonalité au scan (lent)
    index_on_start: bool = True    # au démarrage, analyse incrémentale en arrière-plan
                                   # (lecture seule ; 0,2 s sur la carte de référence)
    midi_out / midi_in / midi_channel / midi_autoconnect / midi_audition /
    midi_follow_tempo              # le Deluge branché (§5.17)
    work_dir: str = ""             # copie de travail ; vide = DEFAULT_WORK_DIR
    card_backup: str = ""          # sauvegarde de la carte : lue, jamais écrite
    auto_sync: bool = True         # synchroniser d'office quand le Deluge est là
    def work_path() -> Path
    def card_backup_path() -> Path | None
    def adopt_card_roles() -> bool # l'ancien dossier de travail -> sauvegarde
    def card_role(root) -> str     # "travail" | "sauvegarde" | "carte" | "dossier"
    def open_card(root) -> SDCard  # en lecture seule si c'est la sauvegarde
    def relocate() -> bool         # chemins enregistrés sous l'ancien nom -> nouveau

DEFAULT_WORK_DIR: Path         # %LOCALAPPDATA%/Noctiluca/Carte
def load_settings() -> Settings
def save_settings(s: Settings) -> None
AppContext.sd_or_warn(parent, write=False)   # write=True refuse la sauvegarde
```

**La sauvegarde de la carte n'est jamais un dossier de travail.**
L'utilisateur, le 18 octobre 2026 : « SDCARD Deluge est un emplacement de
sauvegarde de ma carte SD qui n'est pas destiné à être le répertoire de
travail ». L'application y avait pourtant réparé dix presets le
11 octobre — que la carte n'a jamais reçus (mesuré par USB). Désormais :
`SDCard.read_only` ; chaque fonction du cœur qui écrit appelle
`sd.require_writable()` (`songwriter.write_song`, `organize.Plan.apply`,
`samplefix.FixPlan.apply`, `deps.relink[_many]`, `slicer.save_sliced_kit`,
`slicer.export_slices`, `backup.restore_backup`) ; l'interface prévient
avant (`Page.writable_card`). Au démarrage, un dossier de travail qui n'est
ni la racine d'un lecteur ni la copie de travail devient la sauvegarde.

**`NOCTILUCA_CONFIG`** impose le dossier de configuration
(`CONFIG_ENV` dans le module ; l'ancienne `DELUGE_COMPANION_CONFIG` vaut
toujours, après elle — `config_impose()`). Deux usages : une installation portable, et
l'isolement obligatoire de tout script ou test qui lance l'application —
celle-ci enregistre les réglages en quittant, et un script d'essai qui coupe
la confirmation d'écriture la laisserait coupée chez l'utilisateur. C'est
arrivé trois fois ; cf. §7. **Tout ce qui lit l'environnement passe par
`config_impose()`** : `MainWindow._settings_store` lisait la variable lui-même,
et un script resté sur l'ancienne aurait écrit l'état de fenêtre dans le
registre réel.

**Le changement de nom (5 novembre 2026).** À l'import du module, et
seulement si rien n'est imposé, `_reprendre(ancien, nouveau)` **renomme**
`%APPDATA%/DelugeCompanion` et `%LOCALAPPDATA%/DelugeCompanion` — un
renommage sur le même disque, pas une copie : 1,1 Go et 1,4 Go chez
l'utilisateur. Si le nouveau dossier existe déjà, rien n'est touché ; si le
renommage échoue (un fichier tenu ouvert par une fenêtre de l'ancienne
version), l'ancien dossier sert tel quel et le renommage est retenté au
lancement suivant (`REPRISES`, inscrit au journal par `main.py`).
`_config_dir()` reste un **calcul sans effet** : les tests l'appellent sans
variable, et une version qui renommait aurait renommé les dossiers réels
pendant la suite. Ce que le nom touchait encore :

| Trace de l'ancien nom | Reprise |
|---|---|
| `sd_path`, `recent_paths`… dans `settings.json` (`…/DelugeCompanion/Carte`) | `Settings.relocate()` dans `load_settings()` ; enregistré à la sortie |
| `last_scan_root` de l'index (sinon `forget_other_card` le vidait) | `chemin_actuel()` dans `scan.forget_other_card` |
| `.deluge-companion/` de la copie de travail (manifeste, historique, échanges) | `cardsync.adopt_legacy_meta()` au démarrage (`main._build_context`) |
| `.deluge-companion/remplaces/` de la sauvegarde | `adopt_legacy_meta()` dans `update_backup(apply=True)` seulement : la sauvegarde n'est jamais écrite d'office |
| état de fenêtre (registre `DelugeCompanion\Deluge Companion`) | `adopt_window_state()` si le nouveau est vide ; l'ancien n'est pas touché |
| temporaires `.dc-tmp` laissés par un arrêt brutal | toujours `is_junk` ; les nouveaux s'appellent `.noct-tmp` |
| `tag` de la session SysEx | `"Noctiluca"` : le firmware le renvoie tel quel et choisit la session par ancienneté (`smSysex::assignSession`, identique de la bêta 1.3 à la 1.3.0) |

`KITS/COMPAGNON 1.XML`, dans les tests et en §4.34, est un kit réel de la
carte de l'utilisateur, pas l'ancien nom : il reste tel quel.

### 4.2 `delugeapp/core/fixedpoint.py`
```python
INT32_MIN = -2147483648 ; INT32_MAX = 2147483647

def parse_fixed(text: str | int | None, default: int = 0) -> int
    """'0x7FFFFFFF' | '-601295438' | None -> entier signé 32 bits."""
def format_fixed(value: int) -> str          # -> '0x7FFFFFFF' (8 chiffres, majuscules)
def to_unit(value: int) -> float             # int32 -> 0.0..1.0
def from_unit(u: float) -> int               # 0.0..1.0 -> int32 (saturé)
def to_bipolar(value: int) -> float          # int32 -> -1.0..1.0
def from_bipolar(b: float) -> int
def to_display(value: int, bipolar: bool = False, scale: int = 50) -> int
    """Valeur affichée par le Deluge : 0..50 (unipolaire) ou -25..+25 (bipolaire, scale=50)."""
def from_display(disp: int, bipolar: bool = False, scale: int = 50) -> int
def parse_int(text, default: int = 0) -> int  # entier brut tolérant ('', None, '0x..')
```
Tests attendus : `to_display(parse_fixed('0x80000000'))==0`,
`to_display(parse_fixed('0x7FFFFFFF'))==50`, `to_display(parse_fixed('0x00000000'))==25`,
`format_fixed(from_display(50))=='0x7FFFFFFF'`, aller-retour stable sur 0..50.

### 4.3 `delugeapp/core/dxml.py` — lecture/écriture tolérante
```python
class DelugeXMLError(Exception): ...

@dataclass
class DelugeDoc:
    path: Path | None
    root: ET.Element          # élément racine RÉEL (<sound>, <kit>, <song>, <runtimeFeatureSettings>)
    preamble: dict[str, str]  # éléments frères hors racine (fw 2.x) : {'firmwareVersion': '2.0.0-beta', ...}
    dialect: str              # 'attr' | 'elem'
    firmware: str             # version détectée ('' si inconnue)
    repaired: list[str]       # anomalies corrigées à la lecture (pour le rapport de santé)

def repair_text(raw: bytes) -> tuple[str, list[str]]
    """Décode + répare : caractères XML invalides, '&' nu, BOM. Retourne (texte, anomalies)."""
def load(path: Path) -> DelugeDoc          # lève DelugeXMLError si irrécupérable
def loads(data: bytes, path: Path | None = None) -> DelugeDoc
def detect_dialect(root: ET.Element) -> str
def dump(doc: DelugeDoc) -> str            # sérialise au format Deluge (voir §4.3.1)
def save(doc: DelugeDoc, path: Path | None = None, backup: bool = True) -> Path
    """Écriture atomique : fichier temporaire + os.replace. backup=True -> .bak horodaté."""

# Accès indifférent au dialecte :
def get(el: ET.Element, name: str, default: str | None = None) -> str | None
    """Lit un attribut OU un sous-élément texte de même nom."""
def set_(el: ET.Element, name: str, value: str, dialect: str = 'attr') -> None
def get_child(el: ET.Element, name: str) -> ET.Element | None
def ensure_child(el: ET.Element, name: str) -> ET.Element
def iter_children(el: ET.Element, name: str) -> Iterator[ET.Element]
def remove_child(el: ET.Element, name: str) -> None
```
**§4.3.1 Style de sérialisation Deluge** (impératif pour que le Deluge relise les fichiers) :
- `<?xml version="1.0" encoding="UTF-8"?>` puis `\n`
- indentation par **tabulations**
- un élément avec > 2 attributs : un attribut par ligne, indenté d'une tabulation de plus,
  `>` ou ` />` collé au dernier attribut
- un élément avec ≤ 2 attributs et sans enfant : sur une seule ligne `<lfo1 type="sine" syncLevel="0" />`
- fins de ligne `\n`, encodage UTF-8 sans BOM
- échapper `&`, `<`, `>`, `"` dans les valeurs.

### 4.4 `delugeapp/core/sdcard.py`
```python
STD_DIRS = ("SONGS", "SYNTHS", "KITS", "SAMPLES")
IGNORED_DIRS  = frozenset({...})   # cf. §1.1
IGNORED_FILES_PREFIX = ("._",)
AUDIO_EXT = (".wav", ".aif", ".aiff")

@dataclass
class SDCard:
    root: Path
    def rel(self, p: Path) -> str            # chemin relatif '/' depuis la racine
    def abs(self, rel: str) -> Path
    def resolve_sample(self, rel: str) -> Path | None   # insensible à la casse, None si absent
    def songs(self) -> list[Path]
    def synths(self) -> list[Path]
    def kits(self) -> list[Path]
    def samples(self) -> list[Path]
    def firmware_files(self) -> list[Path]
    def is_valid(self) -> bool               # au moins 2 des STD_DIRS présents
    def free_space(self) -> tuple[int, int]  # (libre, total) en octets
    is_volume: bool                          # racine d'un lecteur (vraie carte, Deluge en USB) ;
                                             # faux pour une copie dans un dossier : l'espace
                                             # libre est alors celui du disque, et l'interface le dit

def norm_rel(rel: str) -> str        # casse basse + '/' — clé de comparaison
def detect_sd_cards() -> list[Path]  # lecteurs amovibles Windows contenant SONGS+SYNTHS
def is_deluge_root(p: Path) -> bool
def safe_deluge_name(name: str) -> str   # nom compatible FAT32 (ASCII, <= 63 car., sans <>:"/\|?*)
def check_name(name: str) -> list[str]   # liste des problèmes du nom
```

### 4.5 `delugeapp/core/model.py` — modèle objet (lecture ET écriture)
Toutes les classes exposent `from_xml(el, dialect) -> Self` et `to_xml(el, dialect) -> None`
(écrit dans l'élément fourni).
```python
@dataclass
class Zone:         start: int = 0; end: int = -1; unit: str = "samples"  # 'samples' | 'ms'
@dataclass
class SampleRange:  top_note: int = 127; file_name: str = ""; transpose: int = 0
                    cents: int = 0; zone: Zone = Zone()
@dataclass
class Osc:
    type: str = "square"; transpose: int = 0; cents: int = 0; retrig_phase: int = -1
    file_name: str = ""; loop_mode: int = 0; reversed: int = 0
    time_stretch_enable: int = 0; time_stretch_amount: int = 0
    zone: Zone | None = None; ranges: list[SampleRange] = []
    wavetable_position: int = 0
    @property
    def is_sample(self) -> bool
@dataclass
class Envelope:     attack:int=INT32_MIN; decay:int=INT32_MIN; sustain:int=INT32_MAX; release:int=INT32_MIN
@dataclass
class LFO:          type: str = "triangle"; sync_level: int = 0; sync_type: int = 0
@dataclass
class PatchCable:   source: str; destination: str; amount: int; range_amount: int | None = None
@dataclass
class Arpeggiator:  mode:str="off"; num_octaves:int=2; sync_level:int=7; arp_mode:str=""
                    note_mode:str=""; octave_mode:str=""; mpe_velocity:str=""
@dataclass
class ModKnob:      controls_param: str = ""; patch_amount_from_source: str = ""
@dataclass
class Sound:
    name: str = ""
    mode: str = "subtractive"          # subtractive | fm | ringmod
    polyphonic: str = "poly"
    voice_priority: int = 1
    lpf_mode: str = "24dB"; hpf_mode: str = ""; filter_route: str = ""
    mod_fx_type: str = "none"
    clipping_amount: int = 0; max_voices: int = 0; transpose: int = 0
    osc1: Osc; osc2: Osc
    lfo1: LFO; lfo2: LFO
    unison_num: int = 1; unison_detune: int = 8; unison_spread: int = 0
    env1: Envelope; env2: Envelope
    params: dict[str, int]             # TOUS les paramètres hex de <defaultParams>/<soundParams>
    patch_cables: list[PatchCable]
    eq: dict[str, int]                 # bass treble bassFrequency trebleFrequency
    arp: Arpeggiator
    mod_knobs: list[ModKnob]
    delay_ping_pong: int = 1; delay_analog: int = 0; delay_sync_level: int = 7
    comp_sync_level: int = 6; comp_attack: int = 327244; comp_release: int = 936
    firmware: str = ""
    def param(self, key: str, default: int = INT32_MIN) -> int
    def set_param(self, key: str, value: int) -> None
    def display(self, key: str) -> int                 # 0..50 pour l'affichage
    def summary(self) -> dict                          # {'oscs':…, 'filter':…, 'fx':[…]}
    def sample_paths(self) -> list[str]                # tous les fileName référencés
    def category_guess(self) -> str                    # 'Bass'|'Lead'|'Pad'|'Pluck'|'Keys'|'FX'|'Drone'|'Arp'|'Autre'
    def tonal_tags(self) -> list[str]                  # ex. ['brillant','résonant','long release']

PARAM_KEYS: tuple[str, ...]            # liste ordonnée de tous les noms de paramètres hex connus
PARAM_BIPOLAR: frozenset[str]          # paramètres bipolaires (pan, eq…)
DEFAULT_PARAMS: dict[str, int]         # valeurs neutres d'un preset vierge
DEFAULT_MOD_KNOBS: list[ModKnob]       # 16 modKnobs par défaut (cf. presets d'usine)

@dataclass
class SynthPreset:
    path: Path | None; name: str; folder: str; sound: Sound; doc: DelugeDoc | None
    @classmethod
    def load(cls, path: Path) -> SynthPreset
    def save(self, path: Path | None = None, backup: bool = True) -> Path
    @classmethod
    def new(cls, name: str = "NEW") -> SynthPreset    # preset neutre jouable

@dataclass
class KitRow:  name: str; sound: Sound
@dataclass
class Kit:
    path: Path | None; name: str; rows: list[KitRow]; params: dict[str, int]
    lpf_mode: str; mod_fx_type: str; doc: DelugeDoc | None
    @classmethod
    def load(cls, path: Path) -> Kit
    def save(self, path=None, backup=True) -> Path
    def sample_paths(self) -> list[str]
    @classmethod
    def new(cls, name: str = "KIT") -> Kit

@dataclass
class Note:      pos:int; length:int; velocity:int; condition:int; lift:int = 0
@dataclass
class NoteRow:   y:int; notes:list[Note]; muted:bool=False; colour_offset:int=0
@dataclass
class Clip:
    name:str; length:int; section:int; colour_offset:int
    preset_name:str; preset_folder:str; is_kit:bool
    note_rows:list[NoteRow]
    @property
    def bars(self) -> float          # length / ticks_per_bar (96 << inputTickMagnitude,
                                     # posé par le morceau : 384 en c1.2.1)
    @property
    def note_count(self) -> int
@dataclass
class Song:
    path: Path | None; name: str
    tempo_bpm: float; root_note: int; mode_notes: list[int]
    swing_amount: int; swing_interval: int
    clips: list[Clip]; arrangement_clips: list[Clip]
    instruments: list[dict]          # {'kind':'sound'|'kit'|'midi'|'cv', 'name':…, 'folder':…}
    preview: str                     # hex de la vignette 144 pads
    firmware: str; doc: DelugeDoc | None
    @classmethod
    def load(cls, path: Path) -> Song
    def sample_paths(self) -> list[str]
    def scale_name(self) -> str      # 'Do majeur', 'La mineur', 'Ré dorien'…
    def stats(self) -> dict          # {'clips':…, 'notes':…, 'bars':…, 'sections':…, 'density':…}
    def preview_colors(self) -> list[list[str]]   # matrice 8x18 de couleurs hex depuis `preview`,
                                                  # première ligne = rangée du HAUT (le fichier
                                                  # commence par celle du bas, cf. §5.23)

def tempo_from_song_attrs(time_per_timer_tick: int, timer_tick_fraction: int,
                          input_tick_magnitude: int) -> float
    """BPM = 60 / ((timePerTimerTick + fraction/2^32) * 2^inputTickMagnitude / 44100 * 48)
       — utiliser la formule du firmware : voir implémentation de référence ci-dessous."""
```
> **Formule tempo Deluge** — *corrigée le 10/10/2026 sur les 46 morceaux de la carte* :
> `ticks = time_per_timer_tick + (timer_tick_fraction & 0xFFFFFFFF) / 4294967296`
> `samples_per_tick = ticks * (2 ** input_tick_magnitude)`
> `bpm = 44100.0 * 60.0 / (samples_per_tick * 24.0)`
>
> Deux points que la rédaction initiale avait manqués :
> 1. **`timer_tick_fraction` est une fraction NON SIGNÉE**, alors que l'attribut XML est écrit
>    en entier 32 bits signé (`timerTickFraction="-1342177280"`). Sans le `& 0xFFFFFFFF`,
>    8 morceaux sur 46 tombent à ~0,3 BPM de la bonne valeur.
> 2. **Le diviseur est 24, pas 48** — 24 ticks par noire, conformément au §1.6 de ce même
>    document. Preuves : `DEFAULT.XML` donne alors exactement **120 BPM** (défaut d'usine du
>    Deluge) au lieu de 60, et les 46 morceaux donnent **tous** un BPM entier, dans une plage
>    de 69 à 124 BPM. Avec 48, la plage était 34–62 BPM, invraisemblable pour ce répertoire.
>
> Ces 24 ticks sont ceux de l'horloge extérieure : **les notes**, elles, comptent
> `96 << inputTickMagnitude` ticks par mesure (§1.6, corrigé le 14 octobre 2026) — un clip
> de `length=1536` fait 4 mesures en c1.2.1. Si le calcul donne une valeur hors
> de [20, 400], retourner 120.0 et journaliser le rejet.
> Couvert par les tests `TestTempo.*`.

### 4.6 `delugeapp/core/wav.py` — audio sans dépendance externe
```python
@dataclass
class AudioInfo:
    path: Path; sample_rate: int; channels: int; bit_depth: int; frames: int
    duration: float; fmt: str            # 'pcm' | 'float' | 'aiff'
    loop_start: int | None; loop_end: int | None      # chunk 'smpl' si présent
    root_note: int | None                             # chunk 'smpl' MIDI unity note
    ok: bool; error: str = ""

def probe(path: Path) -> AudioInfo                    # lecture des en-têtes seulement (rapide)
def read(path: Path, max_frames: int | None = None, mono: bool = False) -> tuple[np.ndarray, int]
    """Retourne (données float32 dans [-1,1], forme (frames, channels) ou (frames,) si mono, sr)."""
def write(path: Path, data: np.ndarray, sample_rate: int, bit_depth: int = 16) -> None
def peaks(path: Path, buckets: int = 1200) -> np.ndarray
    """Enveloppe min/max pour affichage : tableau (buckets, 2) float32. Lecture par blocs."""
def convert(src: Path, dst: Path, sample_rate: int | None = None, bit_depth: int | None = None,
            mono: bool | None = None, normalize_db: float | None = None,
            trim_silence_db: float | None = None, fade_ms: float = 0.0) -> AudioInfo
```
Formats à gérer en lecture : WAV PCM 8/16/24/32 bits, WAV float 32/64, WAV extensible
(`WAVE_FORMAT_EXTENSIBLE`), AIFF/AIFF-C PCM. Ne jamais lever d'exception : retourner
`AudioInfo(ok=False, error=…)`.

```python
DELUGE_MIN_RATE = 5000; DELUGE_MAX_RATE = 96000; DELUGE_EXT = (".wav", ".aif", ".aiff")
def deluge_problem(path) -> tuple[str, bool]   # ("", False) si le Deluge le lit,
                                               # sinon (raison, réparable par convert)
```
`deluge_problem` applique les règles du firmware (§1.8) en parcourant les blocs comme lui ;
*réparable* : en-tête étendu, RIFX, RF64, AIFC, A-law/µ-law, flottant 64, résolution
inhabituelle, fréquence hors bornes — à condition que l'application sache lire le
fichier. Jamais réparable : trois canaux et plus, codage compressé, fichier abîmé.

### 4.7 `delugeapp/core/audio_out.py`
```python
class Player:
    """Lecture d'aperçu. Utilise sounddevice si disponible, sinon winsound (WAV 16 bits), sinon muet."""
    def __init__(self) -> None
    @property
    def available(self) -> bool
    @property
    def backend(self) -> str                  # 'sounddevice' | 'winsound' | 'none'
    def devices(self) -> list[str]
    def set_device(self, name: str | None) -> None
    def set_volume(self, v: float) -> None
    def play_file(self, path: Path, loop: bool = False) -> None
    def play_array(self, data: np.ndarray, sample_rate: int, loop: bool = False) -> None
    def replace_array(self, data: np.ndarray, sample_rate: int) -> bool   # §4.51
    def stop(self) -> None
    @property
    def is_playing(self) -> bool
    def position(self) -> float               # secondes écoulées (0.0 si inconnu)
```

### 4.8 `delugeapp/core/db.py` — index SQLite
Schéma (créé/migré par `init_db`) :
```sql
meta(key TEXT PRIMARY KEY, value TEXT)
samples(id INTEGER PK, rel TEXT UNIQUE, name TEXT, folder TEXT, ext TEXT, size INT, mtime REAL,
        sr INT, channels INT, bit_depth INT, frames INT, duration REAL,
        hash TEXT, peak REAL, rms REAL, bpm REAL, key TEXT, category TEXT,
        used_count INT DEFAULT 0, ok INT DEFAULT 1, error TEXT)
presets(id INTEGER PK, rel TEXT UNIQUE, kind TEXT, name TEXT, folder TEXT, size INT, mtime REAL,
        firmware TEXT, mode TEXT, category TEXT, osc1 TEXT, osc2 TEXT, filter TEXT,
        fx TEXT, uses_samples INT, summary TEXT, ok INT DEFAULT 1, error TEXT)
songs(id INTEGER PK, rel TEXT UNIQUE, name TEXT, size INT, mtime REAL, firmware TEXT,
      tempo REAL, scale TEXT, clips INT, notes INT, bars REAL, instruments INT,
      preview TEXT, ok INT DEFAULT 1, error TEXT)
links(src_kind TEXT, src_rel TEXT, dst_rel TEXT, dst_norm TEXT, missing INT)
tags(id INTEGER PK, name TEXT UNIQUE, color TEXT)
item_tags(kind TEXT, rel TEXT, tag_id INT)
ratings(kind TEXT, rel TEXT, stars INT, favorite INT, notes TEXT, PRIMARY KEY(kind, rel))
```
Index : `links(dst_norm)`, `samples(hash)`, `samples(folder)`, `presets(kind, folder)`.

Colonnes ajoutées après la rédaction initiale, car les contrôles de santé du §4.13 les
exigent : `samples.rel_norm`, `samples.hash_full`, `samples.dc_offset`, `samples.clipped`,
`presets.rel_norm`, `presets.repaired`, `songs.rel_norm`, `songs.repaired`.

> **Règle de migration (établie le 10/10/2026).** `CREATE TABLE IF NOT EXISTS` ne modifie
> **pas** une table déjà présente : une base écrite par une version antérieure garde ses
> anciennes colonnes, et toute insertion citant une colonne neuve échoue. Monter
> `SCHEMA_VERSION` ne suffit donc pas. `Library` procède en trois temps, dans cet ordre :
> 1. créer les tables manquantes ;
> 2. `ALTER TABLE … ADD COLUMN` pour chaque colonne absente (`Library._ADDED_COLUMNS`) —
>    les données de l'utilisateur (tags, notes, favoris) sont **conservées** ;
> 3. **créer les index seulement ensuite** — un index portant sur une colonne encore absente
>    fait échouer tout le script, ce qui s'est produit avec `idx_samples_hashf`.
>
> Après une montée de version, `Library.needs_rescan` vaut vrai : les colonnes neuves sont
> vides jusqu'à la prochaine analyse. Couvert par `TestLibraryAndScan` et vérifié sur une
> base v1 réelle.
```python
class Library:
    def __init__(self, db_path: Path)
    def close(self) -> None
    def init_db(self) -> None
    def clear(self) -> None
    def begin(self) / def commit(self)
    def upsert_sample(self, row: dict) -> None
    def upsert_preset(self, row: dict) -> None
    def upsert_song(self, row: dict) -> None
    def replace_links(self, src_kind: str, src_rel: str, dsts: list[tuple[str,bool]]) -> None
    def search_samples(self, text: str = "", folder: str = "", category: str = "",
                       tag: str = "", min_dur: float = 0, max_dur: float = 0,
                       only_unused: bool = False, only_missing: bool = False,
                       favorite: bool = False, limit: int = 5000) -> list[sqlite3.Row]
    def search_presets(self, kind: str = "synth", text: str = "", folder: str = "",
                       category: str = "", tag: str = "", limit: int = 5000) -> list[sqlite3.Row]
    def search_songs(self, text: str = "") -> list[sqlite3.Row]
    def folders(self, kind: str) -> list[tuple[str, int]]
    def stats(self) -> dict
    def duplicates(self) -> list[list[sqlite3.Row]]        # groupes par hash identique
    def unused_samples(self) -> list[sqlite3.Row]
    def missing_links(self) -> list[sqlite3.Row]
    def set_rating(self, kind, rel, stars=None, favorite=None, notes=None) -> None
    def get_rating(self, kind, rel) -> dict
    def add_tag(self, kind, rel, tag: str, color: str = "") -> None
    def remove_tag(self, kind, rel, tag: str) -> None
    def tags_of(self, kind, rel) -> list[str]
    def all_tags(self) -> list[tuple[str, str, int]]
    def recompute_usage(self) -> None                       # met à jour samples.used_count
```

**L'index est sûr entre fils d'exécution.** ``check_same_thread=False`` ne
rend pas une connexion SQLite partageable : il désactive seulement la
vérification de Python. La connexion est donc enveloppée dans un proxy qui
prend un verrou réentrant (``Library.lock``, public) **et matérialise le
résultat sous ce verrou** : un curseur lu plus tard, pendant qu'un autre fil
interroge la même connexion, entrelace les appels à SQLite. Mesuré avant
correction, sur douze diagnostics de santé lancés en parallèle : « bad
parameter or other API misuse », des lignes tronquées, et **deux notes
différentes pour la même carte** (85 ou 90 selon la course). Un contrôle de
santé avale ses erreurs : le rapport avait l'air normal.

### 4.9 `delugeapp/core/scan.py`
```python
@dataclass
class ScanProgress: phase:str; current:int; total:int; message:str
@dataclass
class ScanResult:   samples:int; presets:int; kits:int; songs:int; errors:list[str]; seconds:float

def scan_card(sd: SDCard, lib: Library, *, compute_hash: bool = True,
              analyze: bool = False, full: bool = True,
              progress: Callable[[ScanProgress], None] | None = None,
              should_stop: Callable[[], bool] | None = None) -> ScanResult
    """Indexe toute la carte. `full=False` = incrémental (mtime/size inchangés -> ignoré).
       Doit rester interruptible et ne jamais lever : toute erreur va dans ScanResult.errors."""
def file_hash(path: Path, quick: bool = True) -> str
    """quick=True : SHA-1 sur taille + 64 Kio de tête + 64 Kio de MILIEU + 64 Kio de queue.
       Sinon SHA-1 complet."""
def confirm_duplicates(sd, lib, progress=None, should_stop=None) -> list[list[str]]
    """Confirme par empreinte COMPLÈTE les seuls groupes soupçonnés. Obligatoire."""
```

> **Correction mesurée (10/10/2026) — l'empreinte rapide ne prouve pas un doublon.**
> La rédaction initiale ne prenait que la tête et la queue du fichier. Sur cette carte, les
> fichiers `SAMPLES/Artists/Danny Taurus/MoDrama/Upper{01,14,20}.wav` ont **la même taille**
> et **les mêmes 64 Kio de tête et de queue** (du silence), alors qu'ils diffèrent sur
> **1 407 blocs de 1 Kio sur 1 722**. L'empreinte initiale les déclarait donc doublons :
> proposés à la suppression, l'utilisateur perdait trois échantillons bien réels.
>
> Deux corrections, les deux nécessaires :
> 1. l'empreinte rapide intègre désormais **un bloc du milieu** — ce qui suffit à écarter ce
>    cas précis (la carte ne contient en réalité **aucun** doublon) ;
> 2. mais un bloc de plus ne démontre rien, donc **`Library.duplicates()` ne renvoie que des
>    groupes confirmés octet pour octet**. `Library.duplicate_candidates()` donne les
>    soupçons, `scan.confirm_duplicates()` les vérifie en lisant les fichiers en entier — ce
>    qui reste peu coûteux, puisque seuls les candidats sont relus.
>
> **Règle à maintenir : jamais de suppression proposée sur la foi d'une empreinte partielle.**
> Couvert par `TestLibraryAndScan.test_empreinte_rapide_ne_suffit_pas` et
> `test_doublon_reel_est_confirme`.

### 4.10 `delugeapp/core/analysis.py` (numpy seul)
```python
def detect_bpm(data: np.ndarray, sr: int, lo: float = 60, hi: float = 200) -> tuple[float, float]
    """(bpm, confiance 0..1) par flux spectral + autocorrélation de l'enveloppe d'attaque."""
def detect_key(data: np.ndarray, sr: int) -> tuple[str, float]
    """('C#m', confiance) via chromagramme + corrélation aux profils Krumhansl-Schmuckler."""
def loudness(data: np.ndarray) -> dict      # {'peak_db','rms_db','crest','dc_offset','true_peak_db'}
def spectral(data: np.ndarray, sr: int) -> dict   # {'centroid','rolloff85','flatness','bandwidth'}
def transients(data: np.ndarray, sr: int, sensitivity: float = 1.0) -> np.ndarray  # positions (frames)
def silence_bounds(data: np.ndarray, threshold_db: float = -60.0) -> tuple[int, int]
def classify_drum(name: str, info: dict, spec: dict) -> str
    """Catégorie DRUMS du Deluge ('Kick','Snare','HatC',…) par nom + descripteurs."""
def estimate_root_note(data: np.ndarray, sr: int) -> int | None   # note MIDI fondamentale
def note_name(midi: int, french: bool = True) -> str              # 60 -> 'Do3' / 'C3'
def chromagram(data: np.ndarray, sr: int) -> np.ndarray           # (12,)
```
Algorithmes : DFT par `np.fft.rfft` sur fenêtres de Hann 2048/hop 512. Ne jamais dépasser
30 s de signal (sous-échantillonner) pour rester rapide.

### 4.11 `delugeapp/core/deps.py`
```python
@dataclass
class DepGraph:
    used_by: dict[str, list[tuple[str, str]]]   # norm_rel(sample) -> [(kind, rel_source), …]
    missing: list[tuple[str, str, str]]          # (kind, source_rel, sample_rel)
    unused: list[str]
    def usage_count(self, rel: str) -> int

def build_graph(sd: SDCard, lib: Library) -> DepGraph
def samples_of_song(song: Song) -> list[str]
def presets_of_song(song: Song) -> list[tuple[str, str]]     # (folder, name)
def relink(sd: SDCard, old_rel: str, new_rel: str, apply: bool = False,
           progress=None) -> list[tuple[Path, int]]
    """Réécrit fileName dans TOUS les XML concernés. Retourne [(fichier, nb remplacements)].
       apply=False -> simulation."""
def find_replacement(sd: SDCard, missing_rel: str, lib: Library) -> list[str]
    """Candidats de remplacement pour un échantillon manquant (même nom, nom proche, même durée)."""
```

### 4.12 `delugeapp/core/organize.py`
```python
@dataclass
class Op:   kind:str; src:Path; dst:Path|None; note:str      # kind: 'move'|'rename'|'delete'|'mkdir'|'relink'
@dataclass
class Plan:
    ops: list[Op]
    size: int = 0      # octets concernés quand le plan les a comptés (parasites)
    def summary(self) -> str
    def apply(self, sd: SDCard, lib: Library, progress=None) -> tuple[int, list[str]]
        """Exécute. Déplace d'abord, puis relink les XML. Retourne (réussies, erreurs)."""

def plan_auto_classify_drums(sd, lib) -> Plan        # range SAMPLES/**/ vers SAMPLES/DRUMS/<cat>/
def plan_dedupe(sd, lib, keep: str = "shortest_path") -> Plan
def plan_rename(sd, items: list[str], pattern: str, apply_case: str = "") -> Plan
    """pattern accepte {name} {n} {n:03} {folder} {cat} {bpm} {key} {sr} {dur}"""
def plan_flatten(sd, folder: str) -> Plan
def plan_group_by(sd, lib, key: str) -> Plan          # key: 'category'|'bpm'|'key'|'duration'|'artist'
def plan_purge_junk(sd) -> Plan                       # ._*, .DS_Store, Thumbs.db ; corbeilles et
                                                      # dossiers système élagués du parcours (os.scandir :
                                                      # 0,82 s -> 0,04 s sur 16 936 fichiers)
def plan_archive_unused(sd, lib, dest: str = "_UNUSED") -> Plan
def plan_fix_names(sd, lib) -> Plan                   # noms non compatibles FAT32/Deluge
def suggest_folder(name: str, category: str) -> str
```

### 4.13 `delugeapp/core/health.py`
```python
SEVERITY = ("info", "warn", "error")
@dataclass
class Issue:
    code:str; severity:str; title:str; detail:str
    items:list[str]; fix:str = ""; auto_fixable:bool = False
@dataclass
class HealthReport:
    issues:list[Issue]; score:int                     # 0..100
    def by_severity(self, sev) -> list[Issue]
    def to_text(self) -> str
    def to_html(self) -> str

def check_card(sd: SDCard, lib: Library, progress=None) -> HealthReport
def autofix(sd: SDCard, lib: Library, codes: list[str], apply: bool = False) -> Plan
```
Contrôles attendus (codes) : `MISSING_SAMPLE`, `ORPHAN_SAMPLE`, `DUPLICATE_SAMPLE`,
`MAC_JUNK`, `MULTI_FIRMWARE`, `NO_FIRMWARE`, `BAD_NAME`, `LONG_PATH`, `DEEP_FOLDER`,
`UNREADABLE_XML`, `REPAIRED_XML`, `ODD_SAMPLE_RATE`, `BIG_SAMPLE`, `EMPTY_FOLDER`,
`MISSING_STD_DIR`, `LOW_SPACE`, `NON_AUDIO_IN_SAMPLES`, `DC_OFFSET`, `CLIPPED_SAMPLE`,
`SILENT_SAMPLE`, `STEREO_DRUM`, `NO_BACKUP`.
Score : 100 − (5 × erreurs + 2 × avertissements), borné à [0, 100].

### 4.14 `delugeapp/core/backup.py`
```python
@dataclass
class BackupInfo: path:Path; when:datetime; files:int; bytes:int; label:str

def list_backups(backup_dir: Path) -> list[BackupInfo]
def create_backup(sd: SDCard, backup_dir: Path, label: str = "",
                  include_samples: bool = True, zip_it: bool = False,
                  progress=None, should_stop=None) -> BackupInfo
def restore_backup(info: BackupInfo, sd: SDCard, progress=None) -> tuple[int, list[str]]
def diff_backup(info: BackupInfo, sd: SDCard) -> dict   # {'added':[…],'removed':[…],'changed':[…]}
def snapshot_xml(path: Path) -> Path                    # copie .bak horodatée d'un seul fichier
```

### 4.15 `delugeapp/core/genres.py`
```python
@dataclass
class GenreProfile:
    key:str; label:str; color:str; bpm:tuple[int,int]
    description:str
    osc_types:list[tuple[str,float]]          # (type, poids)
    filter_mode:list[tuple[str,float]]
    cutoff:tuple[int,int]                     # en unités d'affichage 0..50
    resonance:tuple[int,int]
    env1:dict[str,tuple[int,int]]             # attack/decay/sustain/release en 0..50
    env2:dict[str,tuple[int,int]]
    unison:tuple[int,int]; detune:tuple[int,int]
    lfo_rate:tuple[int,int]; lfo_types:list[str]
    fx:dict[str,tuple[int,int]]               # reverbAmount, delayFeedback, delayRate, modFXDepth…
    cable_recipes:list[list[tuple[str,str,tuple[int,int]]]]   # jeux de patch cables alternatifs
    arp_probability:float
    roles:dict[str, dict]                     # surcharges par rôle : bass/lead/pad/pluck/keys/fx/drone/arp

GENRES: dict[str, GenreProfile]
ROLES: tuple[str, ...] = ("bass","lead","pad","pluck","keys","stab","fx","drone","arp","bell")
def genre(key: str) -> GenreProfile
def genre_keys() -> list[str]
```
**Genres à fournir (au moins 18)** : `acid`, `techno`, `detroit`, `minimal`, `house`, `deep_house`,
`trance`, `psytrance`, `dnb`, `jungle`, `dubstep`, `ambient`, `berlin_school`, `synthwave`,
`lofi`, `idm`, `industrial`, `electro`, `hardcore`, `downtempo`, `funk`, `boards_of_canada`.
Chaque profil doit avoir une `description` en français d'une phrase, une couleur de `PAD_CYCLE`,
et une plage de BPM réaliste.

### 4.16 `delugeapp/core/synthgen.py` — générateur de presets
```python
@dataclass
class GenOptions:
    genre:str = "techno"; role:str = "bass"; seed:int | None = None
    brightness:float = 0.5      # 0..1, décale le cutoff
    movement:float = 0.5        # 0..1, intensité des LFO/enveloppes de modulation
    space:float = 0.5           # 0..1, reverb/delay
    dirt:float = 0.5            # 0..1, distorsion/bitcrush/résonance
    width:float = 0.5           # 0..1, unison/detune/chorus
    complexity:float = 0.5      # 0..1, nombre de patch cables
    mode:str = ""               # '' = choisi par le genre ; sinon subtractive|fm|ringmod
    use_samples:list[str] = []  # échantillons à utiliser (osc type 'sample')
    name:str = ""

def generate(opts: GenOptions) -> SynthPreset
def randomize(seed: int | None = None, role: str = "") -> SynthPreset
def mutate(preset: SynthPreset, amount: float = 0.25, seed=None) -> SynthPreset
def morph(a: SynthPreset, b: SynthPreset, t: float) -> SynthPreset      # t 0..1
def variations(preset: SynthPreset, n: int = 8, amount: float = 0.3, seed=None) -> list[SynthPreset]
def describe(preset: SynthPreset) -> str        # description du son, dans la langue de l'interface
def suggest_name(opts: GenOptions, seed: int) -> str
    """Nom évocateur à partir d'un lexique FR/EN : 'ACID GROWL 3', 'NEON PAD'…"""
```
Exigences : le preset produit doit **toujours être audible et jouable** — volume principal non nul,
au moins un oscillateur audible, enveloppe 1 avec un sustain ou un decay non nul, cutoff jamais
totalement fermé sans modulation qui l'ouvre. Toute génération est **reproductible** à partir
de `seed`. `generate()` doit utiliser `random.Random(seed)` — jamais le `random` global.

> **Correction mesurée (13 octobre 2026) — ce que le firmware et la carte imposent.**
> - **Arpégiateur** : un fichier qui se déclare c1.2.0 ou plus récent n'a plus son attribut
>   `mode` lu (`sound.cpp` de la 1.2.1). Il faut écrire `arpMode="arp"`, `noteMode`
>   (`up`, `down`, `upDown`, `random`, `asPlayed`) et `octaveMode` (`up`, `down`, `upDown`,
>   `alt`, `random`). Le générateur écrit les deux, `mode` restant pour les vieux firmwares.
> - **`syncLevel`** (valeur du fichier) : `2^(3 − niveau)` mesures — 5 = noire,
>   7 = double-croche. Les arpèges se tirent en 6, 7 ou 8, jamais 9 (quadruple-croche).
> - **Playabilité** : `velocity → volume` est posé sur **tous** les presets (778 réels sur 911).
> - **Recalage** : les plages par rôle visent l'écart interquartile des 911 presets de la carte.
>   Plausibilité mesurée (médiane générée dans l'écart interquartile réel) : **56 % → 97 %**,
>   les six signatures de genre contrôlées tenant toujours.
> - **FM** : `Sound.modulator1`/`modulator2` (accord en demi-tons et cents, `toModulator1`),
>   tirés dans la distribution des 145 presets FM de la carte ; écrits seulement en FM.

> **Correction mesurée (14 octobre 2026) — les traits que le générateur ignorait.**
> Relevés par rôle sur les 911 presets, et tenus à quelques points près (880 tirages par rôle) :
> portamento (33 % des basses, 25 % des leads ; facteur de genre `GenreProfile.glide` :
> 70 % des basses acid, 20 % des basses house), saturation `clippingAmount` 2 à 5 (27 à 56 %
> selon le rôle, modulée par le curseur de saleté), synchro du délai (croche pour les sons
> joués, double-croche pour nappes et bourdons), passe-haut, effet de modulation (11 à 38 %
> selon le rôle, chorus pour basses et claviers, phaser pour leads et nappes), mode de jeu des
> basses et leads (un tiers poly, un tiers legato, un quart mono), variantes « analog » des
> formes d'onde. **La graine du tirage mêle graine, genre et rôle** (`"{seed}|{genre}|{rôle}"`) :
> une même graine ne fait plus les mêmes choix dans tous les genres. Une graine donne donc un
> autre son qu'avant ce recalage — la reproductibilité vaut à version égale du générateur.

#### 4.16.1 Des tirages nommés, et des variantes qui restent dans le style

Chaque décision du son a **son propre tirage** : `_Tirages(base)("coupure")` rend un
`random.Random` tiré de la graine de l'aspect et du nom de la décision. Un aspect
(`FACETS` : moteur, timbre, filtre, enveloppes, mouvement, largeur, espace,
modulations, arpège) a sa graine, `GenOptions.facets[aspect]`, la graine générale par
défaut.

> **Pourquoi (mesuré).** Tous les tirages passaient par un seul générateur : un curseur
> qui ouvrait une branche consommait un nombre de plus et décalait tout ce qui suivait.
> À graine égale, 0,5 → 0,7 de saleté changeait **18 réglages** en médiane et la
> structure du son (oscillateurs, câbles, mode de jeu) dans **584 cas sur 660**. Après :
> 1 réglage en médiane, **0** changement de structure. La mesure de plausibilité (102
> sur 104) et les 6 signatures de genre sont inchangées ; les dix poussées sont
> monotones (0 violation sur 660).

```python
NUDGES: dict[str, tuple[str, float]]     # « Plus brillant » -> ("brightness", +0.2)…
VARIABLE_FACETS: tuple[str, ...]          # les aspects qu'une variante retire
def nudged(opts, label) -> GenOptions | None      # None : curseur déjà en butée
def rerolled(opts, facet, seed) -> GenOptions     # un seul aspect retiré
@dataclass
class Variant: label: str; options: GenOptions; preset: SynthPreset; changed: str = ""
               retouched: bool = False   # porte des retouches (§4.40)
def style_variations(opts, n=8, seed=None) -> list[Variant]
```

`style_variations` alterne un aspect retiré et un curseur poussé : le reste du son ne
bouge pas, et le genre ne change jamais. Les noms suivent celui du son
(`« SOFT BRIQUE 62 3 »`). Les noms des tirages sont des graines, pas des textes : ils ne
se traduisent pas (l'analyse des textes exempte `tirage(…)`).

### 4.17 `delugeapp/core/kitgen.py`
```python
@dataclass
class KitSlot: role:str; rel:str; name:str; family:str   # role: 'Kick','Snare','HatC',…
def build_kit(sd: SDCard, lib: Library, name: str, genre: str = "techno",
              seed: int | None = None, slots: list[str] | None = None,
              prefer_folder: str = "") -> Kit
    """Kit bâti autour d'une famille principale (machine ou banque), complété ailleurs."""
def family_of(rel: str) -> str        # '909', 'Linndrum', 'SAMPLES/Artists/…/Y2K', 'Synthstrom n°'
def library_families(lib: Library) -> dict[str, dict[str, list]]   # famille -> rôle -> lignes
def kit_from_folder(sd: SDCard, folder: str, name: str = "") -> Kit
def suggest_slots(genre: str) -> list[str]
def row_role(row: KitRow) -> str      # rôle d'une rangée : son nom (« HATC ») ou son fichier
def reroll_row(kit: Kit, index: int, lib: Library, genre: str = "techno",
               seed=None, avoid=()) -> KitSlot | None
    """Autre échantillon du même rôle pour une rangée : même famille d'abord, puis les
    familles du genre ; jamais un fichier du kit ni un de `avoid` (déjà essayés).
    None s'il n'y a plus de candidat — la rangée reste alors telle quelle."""
DEFAULT_SLOTS: tuple[str, ...]
GENRE_AFFINITY: dict[str, tuple[str, ...]]   # machines qu'un genre appelle ('909' pour la techno…)
ROLE_VOLUME: dict[str, int]                  # médianes réelles : grosse caisse 38, ride 30…
ROLE_PAN: dict[str, int]                     # médianes réelles : TomL +9, TomH −12, ride +5…
```
Les rangées sont réglées comme le Deluge les crée (`Kit.add_row`) : enveloppe ouverte
(attaque 0, sustain 50, release 0), `velocity → volume` à pleine échelle, fin de zone = longueur
réelle, et `loopMode` selon `model.repeat_mode_for(secondes)` : `ONCE` (1) sous 2,002 s,
`CUT` (0) au-delà — la règle du firmware (`sample_browser.cpp`, `slicer.cpp`). Mesuré sur les
523 rangées des 43 kits de la carte : `loopMode` 1 dans 83 %, `velocity → volume` sur 505.
Familles par kit : 9,9 → **1,9** ; rôle confirmé par le nom ou le dossier : 100 %.
Volume et panoramique par rôle : médianes des 523 rangées réelles (41 kits sur 43 règlent leurs
rangées une à une). Pas de compensation selon le niveau des fichiers : la loi du paramètre
`volume` du firmware n'a pas été établie, et rien ne se code sur une loi supposée.

### 4.18 `delugeapp/core/theory.py`
```python
NOTE_NAMES_FR = ("Do","Do#","Ré","Mib","Mi","Fa","Fa#","Sol","Sol#","La","Sib","Si")
NOTE_NAMES_EN = ("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")
SCALES: dict[str, tuple[int, ...]]        # >=20 gammes : majeur, mineur naturel/harmonique/mélodique,
                                          # dorien, phrygien, lydien, mixolydien, locrien,
                                          # pentatonique maj/min, blues, gamme par tons,
                                          # diminuée, hongroise, japonaise (in sen), arabe (hijaz)…
CHORDS: dict[str, tuple[int, ...]]        # maj, min, dim, aug, 6, m6, 7, maj7, m7, m7b5, dim7,
                                          # sus2, sus4, 9, maj9, m9, add9, 11, 13, 7b9, 7#9…
PROGRESSIONS: dict[str, list[list[str]]]  # par genre/humeur : ['i','VI','III','VII'] …
CHORD_COLORS: dict[str, str]              # triades, septièmes, neuvièmes, suspendus
AMBIANCE_COLORS: dict[str, str]           # jazz/house -> septièmes, deep/ambient -> neuvièmes

def scale_notes(root: int, scale: str, octaves: int = 1) -> list[int]
def chord_notes(root: int, chord: str, inversion: int = 0, voicing: str = "close") -> list[int]
def diatonic_chords(root: int, scale: str, sevenths: bool = False) -> list[tuple[str, list[int]]]
def colored_chord(root: int, scale: str, degree: int, color: str = "triades"
                  ) -> tuple[list[int], list[int], str]   # (empilement, notes jouées, suffixe)
    """Neuvièmes jouées SANS fondamentale (tierce, quinte, septième, neuvième : la basse tient
    la fondamentale) ; pas de neuvième mineure, pas de « sus4 » sur une quarte augmentée."""
def progression(root: int, scale: str, name: str = "", seed=None, bars: int = 4,
                color: str = "") -> list[dict]
    """[{'degree':'i','symbol':'i','name':'Lam','root':57,'quality':'min',
         'notes':[57,60,64],'bass':45,'bars':1,'color':'triades',
         'function':'tonique'}, …]
    Le nom vient de la fondamentale et de la qualité AVANT conduite des voix (le VI de la
    mineur s'appelait « La » quand on le lisait sur la note grave déplacée)."""
FUNCTIONS: dict[int, str]       # degré -> tonique (I, iii, vi), sous-dominante (ii, IV), dominante (V, vii°)
def substitute(progression, position, root, scale, seed=None) -> list[dict]
    """Nouvelle progression où l'accord `position` prend un autre degré de même fonction,
    même couleur, ni égal à lui ni (sauf faute d'autre choix) à ses voisins ; l'accord
    suivant est reconduit depuis lui. L'originale n'est pas modifiée."""
def circle_of_fifths() -> list[tuple[str, str]]          # (majeur, relatif mineur)
def camelot(key_name: str) -> str                        # '8A', '5B'… pour le mixage harmonique
def compatible_keys(key_name: str) -> list[str]
def note_to_name(midi: int, french: bool = True, with_octave: bool = True) -> str
def name_to_note(name: str) -> int
def deluge_mode_notes(scale: str, official: bool = False) -> list[int]
    """<modeNotes> : la gamme telle quelle (c1.x accepte 5, 6 ou 7 notes) ; official=True
    donne sept valeurs, une gamme courte étant complétée par son mode parent."""
def deluge_scale_name(scale: str) -> str      # 'PENTATONIC MINOR', … ou 'USER'
def scale_spelling(root: int, scale: str, french: bool = True) -> dict[int, str]
    """Orthographe selon la tonalité : do mineur = Do Ré Mib Fa Sol Lab Sib."""
def spell(midi: int, spelling: dict | None, with_octave: bool = True, french: bool = True) -> str
def chord_quality(notes: list[int]) -> str     # clé de CHORDS d'après les intervalles réels
def transpose(notes: list[int], semis: int) -> list[int]
def voice_leading(a: list[int], b: list[int]) -> list[int]  # b réagencé pour minimiser le mouvement
def frequency(midi: int, a4: float = 440.0) -> float
```

### 4.19 `delugeapp/core/rhythm.py`
```python
@dataclass
class Step: pos:int; velocity:int; length:int; probability:int = 100; grid:int|None = None
    # pos en pas, fractionnaire après swing/groove ; velocity et probability en POUR-CENT
    # (1..100) ; grid = case d'origine, pour réappliquer un groove depuis le motif droit
@dataclass
class Pattern:
    name:str; steps:int; ppq:int = 24              # 24 ticks par noire -> pas de 1/16 = 6 ticks
    tracks:dict[str, list[Step]]                   # 'Kick' -> [Step…]
    def to_notes(self, row_map: dict[str, int]) -> dict[int, list[Note]]
    def ascii(self) -> str

def euclid(pulses: int, steps: int, rotate: int = 0) -> list[bool]
def euclid_pattern(spec: dict[str, tuple[int,int,int]]) -> Pattern
def genre_beat(genre: str, bars: int = 1, seed=None, fills: bool = True) -> Pattern
    """Motifs idiomatiques : four-on-the-floor, breakbeat, amen, half-time, gabber…"""
def humanize(p: Pattern, timing: float = 0.0, velocity: float = 0.0, seed=None) -> Pattern
def swing(p: Pattern, amount: float) -> Pattern
def polyrhythm(a: int, b: int, steps: int) -> list[bool]
GROOVES: dict[str, list[float]]                     # ticks de retard : 'MPC 54 %'…'MPC 71 %',
                                                    # 'laid-back', 'en avant', 'droit'
def swing_offsets(percent: float) -> list[float]    # swing MPC : (2·p/100 − 1)·6 ticks
def deluge_swing(groove: str) -> int | None         # réglage de swing du Deluge équivalent
def apply_groove(p: Pattern, groove: str, strength: float = 1.0) -> Pattern
def straighten(p: Pattern) -> Pattern               # chaque pas remis à sa case d'origine
BACKBONE = ("Kick", "Snare", "Clap")                # jamais un coup retiré par une variation
VARIATIONS: dict[str, str]                          # fantômes, charleys, percussion, grosse caisse, ouverture
def variation(p: Pattern, genre: str = "", seed=None, amount: float = 0.5) -> Pattern
    """Ornements tirés (1 à 3 selon amount), ossature intacte ; pas de charleys serrés
    pour ambient, downtempo, dubstep, Boards of Canada."""
def loop(p: Pattern, bars: int) -> Pattern           # motif répété sur `bars` mesures
def delay_times(bpm: float) -> list[dict]
    """Table des temps de delay/LFO : [{'div':'1/8','ms':…,'hz':…,'dotted_ms':…,'triplet_ms':…}, …]"""
def bars_to_ticks(bars: float) -> int               # 96 ticks / mesure 4/4
```

### 4.20 `delugeapp/core/midifile.py` (écriture MIDI pure stdlib)
```python
@dataclass
class MidiTrack: name:str; channel:int; events:list[tuple[int,int,int,int]]  # (tick, note, vel, dur)
def write_midi(path: Path, tracks: list[MidiTrack], bpm: float = 120.0, ppq: int = 96,
               markers: list[tuple[int, str]] | None = None) -> None   # repères (méta 0x06)
def pattern_to_midi(path: Path, pattern: Pattern, row_map: dict[str,int], bpm: float) -> None
def progression_to_midi(path: Path, chords: list[dict], bpm: float, ppq: int = 96) -> None
def parts_to_midi(path: Path, parts: dict[str, list[NoteEvent]], bpm: float,
                  ppq: int = 96, markers=None) -> int   # une piste par partie, chacune
                                                        # sur son canal ; repères en pas
def clip_to_midi(path: Path, clip: Clip, bpm: float) -> None
```

### 4.20 bis `delugeapp/core/accomp.py` — accompagnement d'une progression
```python
@dataclass
class NoteEvent: start:float; length:float; note:int; velocity:int = 90   # pas de 1/16, pour-cent
CHORD_STYLES: dict[str, tuple[tuple[float, float], ...]]  # tenu, blanches, contretemps, stabs, charleston
BASS_STYLES: dict[str, str]          # fondamentale, pulsée, contretemps, roulante, octaves, syncopée,
                                     # marche, acide (303 : silences, accents, octaves, glissés)
GENRE_STYLES: dict[str, tuple[str, str, bool]]            # genre -> (accords, basse, arpège ?)
def chord_part(progression, style="tenu", velocity=80) -> list[NoteEvent]
def bass_part(progression, style="fondamentale", velocity=92) -> list[NoteEvent]
def arp_part(progression, order="montant", rate=2, octaves=1, velocity=76, seed=None) -> list[NoteEvent]
MELODY_STYLES: dict[str, str]        # posée, chantante, syncopée
GENRE_MELODY: dict[str, str]         # genre -> allure
def melody_part(progression, root=None, scale="", style="", genre="", seed=None,
                velocity=92) -> list[NoteEvent]
    """Phrases de quatre mesures A A B fin ; notes de l'accord sur les temps forts ; la
    mesure 2 reprend la 1 en marche ; mouvement surtout conjoint ; fin sur la fondamentale."""
def drum_part(pattern, bars=None) -> list[NoteEvent]  # motif -> notes General MIDI (GM_DRUMS)
def accompany(progression, genre="", chords="", bass="", arp=None, arp_order="montant",
              arp_rate=1, seed=None, melody=False, melody_style="", root=None, scale="",
              drums=None) -> dict[str, list[NoteEvent]]   # + 'Batterie' si drums (un Pattern)
def total_steps(parts) -> float
```
Canaux MIDI (`midifile.PART_CHANNELS`) : accords 1, basse 2, arpège 3, mélodie 4, batterie 10
(0 à 3 et 9 dans le fichier). Un glissé de la basse acide chevauche la note suivante, toujours
d'une autre hauteur : deux notes identiques qui se chevauchent se couperaient en MIDI.

### 4.20 ter `delugeapp/core/sketch.py` — esquisse d'un morceau
```python
ARRANGEMENTS: dict[str, tuple[tuple[str, int], ...]]   # modèle de structure par genre
SECTION_KINDS: dict[str, str]        # intro, montée, pic, cassure, fin
SECTION_PARTS: dict[str, tuple[str, ...]]
    # intro/fin : batterie légère + accords ; montée : + basse, arpège ;
    # pic : tout, mélodie comprise ; cassure : accords, arpège, mélodie
LIGHT_DRUMS = ("Kick", "HatC", "HatO", "Shaker", "Ride", "Rim")
GENRE_AMBIANCE: dict[str, str]       # ambiance de progression par défaut d'un genre
def section_kind(name: str) -> str   # « Refrain final » -> pic (les mots du sommet d'abord)
def plan(genre, arp=None, melody=True) -> list[Section]   # Section(name, kind, start, bars, parts)
def default_progression(genre, seed=None, root=57, scale="mineur") -> list[dict]
def sketch(progression, genre="techno", pattern=None, root=None, scale="", arp=None,
           melody=True, seed=None) -> Sketch    # Sketch(parts, sections, drums, bars) ; .markers()
def excerpt(result, index, max_bars=8) -> tuple[dict, Pattern | None, int]   # début d'une section, ramené à 0
```
La progression tourne sur toute la structure ; chaque section ne garde que les parties de son
rôle ; les sections au sommet jouent une variation du rythme (`rhythm.variation`) et une crash
marque leur entrée.
Écoute : `render.render_parts(parts, sounds, bpm, sr, sd)` — chaque partie jouée par un son généré
pour le genre ; une même note de même durée n'est rendue qu'une fois (quatre mesures : ~1 s).

### 4.21 `delugeapp/core/render.py` — moteur d'écoute hors-ligne (le calcul du Deluge)
```python
def render_sound(sound: Sound, note: int = 48, seconds: float = 2.5, sr: int = 44100,
                 gate: float = 0.7, velocity: float = 0.9,
                 sd: SDCard | None = None, bpm: float = 120.0,
                 glide_from: float = 0.0, effects: bool = True) -> np.ndarray
    """Rend un son stéréo float32, au niveau de la sortie du Deluge. Gère : subtractive
       (2 osc + bruit + unisson), fm (2 modulateurs, 2 porteuses), ringmod ; échelles
       12/24 dB et drive, passe-haut en échelle ; enveloppes et LFO par blocs ; câbles ;
       saturation ; réduction, mod FX, égaliseur, delay, réverbération du morceau.
       Si osc type == 'sample' et `sd` fourni, lit l'échantillon (zone, sens, boucle)."""
def sound_effects(sound, audio, sr=44100, bpm=120.0, limit_feedback=True) -> np.ndarray
    """Les effets du son entier sur ses voix additionnées (``effects=False``)."""
def filter_response(freqs, cutoff, resonance, mode="24dB", hpf=None) -> np.ndarray
    """Réponse en dB des filtres du firmware, linéarisée, pour la courbe de l'interface."""
def render_preview(preset: SynthPreset, notes: list[int] | None = None, sr: int = 44100,
                   sd: SDCard | None = None) -> np.ndarray
    """Petite phrase (par défaut accord/arpège selon la catégorie) pour l'audition."""
def render_kit(kit: Kit, pattern: Pattern | None = None, bpm: float = 128, sr: int = 44100,
               sd: SDCard | None = None) -> np.ndarray
SYNTH_DRUM_ROLES: tuple[str, ...]    # les 22 rôles de la batterie synthétisée
def synth_drum(role: str, sr: int = 44100, velocity: float = 1.0) -> np.ndarray
    """Coup de batterie calculé (sinus tombants, bruit filtré par bande, partiels
    inharmoniques) : grosse caisse ~47 Hz, toms graves → aigus, charleys ~12 kHz."""
def render_pattern(pattern, bpm=120.0, sr=44100, kit=None, sd=None, bars=None,
                   tail=0.8) -> np.ndarray
    """Motif bouclé sur `bars` mesures ; chaque piste jouée par la rangée du kit de même nom,
    sinon par la batterie synthétisée (une piste euclidienne sonne aussi)."""
def mix(*tracks, levels=None) -> np.ndarray   # somme de rendus de longueurs différentes
def spectrum(data: np.ndarray, sr: int, n: int = 4096) -> tuple[np.ndarray, np.ndarray]
```
Qualité attendue : le calcul du firmware de la machine (§4.41), depuis le 23 octobre 2026 —
c'était « plausible, pas exact ». Dépend de numpy, et de numba s'il est installé (§4.41,
« Coût »). Doit rendre 2,5 s en moins de 600 ms au pire cas (une nappe à huit voix
d'unisson) ; un preset de la carte rend 1,5 s en 0,1 s (médiane de 200), en 0,2 s pour
90 % d'entre eux.

`render_parts` calcule ses voix distinctes en parallèle, sur `WORKERS` fils (quatre au
plus), puis les effets de chaque son ; **chaque voix tire son hasard de sa note** (graine :
le nom du son et la clé de la voix — note, durées, vélocité, glissé), et non plus d'un
tirage partagé par la partie. Le mélange se fait dans l'ordre des notes : un rendu redonne
le même son à l'échantillon près, quel que soit le nombre de fils. Sans numba, les voix se
suivent dans un seul fil. `render_preview`, `render_kit` et `render_pattern` ne changent
pas.

> **Correction mesurée (5 novembre 2026) — la vitesse.** « Faire les deux améliorations
> proposées » : numba, et les voix en parallèle. Écouter une section de huit mesures à
> l'atelier prenait, sur sa machine, 4,0 s (techno), 3,5 (house), 5,3 (trance) et 8,6
> (ambient) ; désormais 0,27, 0,47, 0,63 et 0,95 s — mesuré en alternance avec l'ancien
> code, au meilleur de plusieurs écoutes, la machine faisant varier une mesure isolée du
> simple au double. Les boucles compilées rendent les nombres de l'ancien code à
> l'échantillon près, sauf le lissage à un pôle (10⁻¹⁵ de la crête, l'arrondi). Ce qui
> change à l'oreille : les phases de départ, la gigue du filtre et *random* de chaque note,
> tirés autrement — d'une note à l'autre, comme sur la machine, ils changeaient déjà.
> Au-delà de quatre fils, le calcul ralentit : la part de Python de chaque voix ne se
> partage pas, et sous Windows chaque grand tableau neuf coûte de la mémoire fraîche que
> les fils se disputent — d'où les tampons réutilisés (`oscillator(out=…)`,
> `dsp.mix_into`) et les boucles qui calculent elles-mêmes phases, gigue et garde.

> **Correction mesurée (23 octobre 2026) — le calcul de la machine.** « C'est presque
> parfait, je voudrais encore que tu améliores la similarité entre l'écoute sur le PC et
> sur le Deluge. » Les lois des réglages étaient justes (22 octobre) ; le traitement du
> signal ne l'était pas. Relevé contre le code du firmware : panoramique à −3 dB au centre
> (la machine garde tout le niveau) ; unisson divisé par `n` après le filtre (la machine :
> `1/√n` avant) ; bruit gaussien 7 dB trop bas ; formes d'onde normalisées (le carré sort
> 5 dB au-dessus de la dent de scie) ; FM aux modulateurs croisés et à l'indice de 1,5 rad
> (±2π au réglage 25) ; delay de 0,134 s au réglage neutre (0,37 s) et de retour 0,5
> (l'unité) ; réverbération inventée ; et surtout un filtre par blocs FFT qui **laissait
> fuir l'aigu** — une dent de scie filtrée à 59 Hz y gardait un centroïde de 3 kHz, quand la
> basse acide de la machine est sombre. Le `volume` d'un preset, enfin, est le volume
> **post-effets** du son : il ne pousse pas la saturation. Le moteur appelle désormais
> `core/dsp.py` (§4.41), porté étage par étage et vérifié contre des transcriptions
> entières du C. Rendus par les deux moteurs, les 911 presets de synthé de la carte :
> aucun muet ; niveau médian −19,3 dBFS (−19,2 avant) ; 137 dépassent la pleine échelle
> au niveau de la machine et sont ramenés sous 0,99 ; centroïde médian des soustractifs
> 853 Hz (2 060 avant, la fuite du filtre), des FM 448 Hz (196 avant, l'indice). À
> l'atelier, les parties reçoivent la carte (un son à échantillon y jouait une dent de
> scie), batterie et synthés gardent leurs niveaux de machine et seul le mélange est ramené
> sous la pleine échelle ; un kit passe par l'étage de son volume (`kit_gain`). La courbe de
> filtre de l'interface est la réponse exacte de l'échelle (`filter_response`).

> **Correction mesurée (22 octobre 2026) — « plausible » ne suffisait pas.**
> L'utilisateur a écrit un morceau dans l'atelier, l'a chargé sur le Deluge : les sons
> écoutés sur le PC n'avaient « rien à voir ». Le moteur traduisait les réglages par des
> courbes estimées. Relevé sur ses trois synthés, contre le portage entier du code du
> firmware (1.3, commit `102cf9f`) : un decay de 13 durait **36 ms au lieu de 1,8 s**, un
> release de 24 0,19 s au lieu de 2,2 s ; un vibrato de 5 balançait ±1,2 demi-ton au lieu
> de ±0,34 ; `random → oscAPitch` faisait **dériver** la hauteur à 3 Hz quand le firmware
> tire une valeur par note ; les enveloppes et la vélocité, sources **bipolaires** pour un
> câble sans polarité, étaient lues de 0 à 1 — la nappe que l'enveloppe 2 referme sur la
> machine restait ouverte ; les volumes, quadratiques, étaient linéaires ; l'unisson était
> quatre fois trop désaccordé. Les réglages passent désormais par `paramlaws` (§4.39) ; le
> traitement du signal reste approché (formes d'onde, résonance d'une échelle à
> transistors rendue par un filtre à deux pôles, effets). Mesuré après : sur HARD CLOUD,
> la hauteur varie de 10 cents d'écart-type au lieu de 77, et le niveau tombe de 25 dB en
> une seconde au lieu de monter ; aucun des 228 presets de l'utilisateur rendus n'est
> muet. `render_sound` prend `bpm` (LFO et delay calés) et `glide_from` (glissé) ;
> `render_parts` coupe la note précédente d'un son mono, fait glisser, et laisse à chaque
> note le release de son son (`tail_seconds`, 4 s au plus). Un réglage se lit dans
> l'entier du fichier (`paramlaws.raw_unit`), pas dans l'affichage arrondi : celui-ci
> montre le panoramique en bipolaire, 0 au centre.

### 4.22 `delugeapp/core/samplefix.py` — correction des défauts audio

Corrige les quatre défauts que `health` ne savait que signaler : percussions en
stéréo, fréquence d'échantillonnage inhabituelle, écrêtage, composante
continue. Les plans sont des **intentions** : `simulate()` les chiffre sans
rien écrire, `apply()` exécute.

```python
ACTIONS = ("trim", "mono", "dc", "rate", "normalize", "fade", "depth")
LENGTH_SAFE = ("mono", "dc", "normalize", "fade", "depth")   # trames inchangées
LENGTH_CHANGING = ("rate", "trim")                           # trames modifiées
HEALTH_CODES = ("STEREO_DRUM", "ODD_SAMPLE_RATE", "DC_OFFSET", "CLIPPED_SAMPLE")
BACKUP_ROOT = "_BACKUP"        # à la racine de la carte, comme _UNUSED

# Seuils et fréquences : IMPORTÉS de health, jamais redéfinis.
DC_THRESHOLD = health.DC_OFFSET_LIMIT
CLIP_THRESHOLD = health.CLIPPED_RATIO
STANDARD_RATES = health.GOOD_SAMPLE_RATES

@dataclass
class Edit:
    rel: str; actions: dict; reason: str
    before: dict; after: dict; skipped: str; error: str
    @property changes_length -> bool
    @property label -> str          # « stéréo → mono », « 32000 → 44100 Hz »…

@dataclass
class FixPlan:
    title: str; edits: list[Edit]; skipped: list[Edit]
    def counts() -> dict[str,int]; def summary() -> str; def to_text() -> str
    @property changes_length -> bool
    def simulate(sd, lib) -> FixResult                       # n'écrit rien
    def apply(sd, lib, backup=True, progress=None, should_stop=None) -> FixResult

@dataclass
class FixResult:
    done: list[str]; failed: list[tuple[str,str]]
    bytes_before: int; bytes_after: int
    retargeted: list[str]; zones_moved: int
    backup_dir: str; applied: bool
    @property bytes_saved -> int; def summary() -> str

def plan_mono(sd, lib, rels=None) -> FixPlan
def plan_standard_rate(sd, lib, rels=None, rate=44100) -> FixPlan
def plan_remove_dc(sd, lib, rels=None) -> FixPlan
def plan_headroom(sd, lib, rels=None, target_db=-1.0) -> FixPlan
def plan_custom(sd, lib, rels, mono=False, rate=None, dc=False,
                normalize_db=None, trim_db=None, fade_ms=0.0, depth=None) -> FixPlan
def plan_from_health(sd, lib, codes: list[str]) -> FixPlan
def song_locked_samples(sd) -> dict[str, list[str]]
def retarget_zones(sd, ratios: dict[str,float], apply=False) -> tuple[int, list[str]]
def restore(sd, backup_rel: str, lib=None, apply=False) -> tuple[int, list[str]]
```

`wav.convert()` gagne un paramètre `remove_dc: bool = False`. Ordre des
traitements : coupe du silence → mono/stéréo → **retrait du continu** →
rééchantillonnage → normalisation → fondus.

#### 4.22.1 Correction mesurée — les bornes en trames

**1 191 des 1 497 références de presets et de kits de la carte réelle bornent
leur échantillon en nombre de trames** (`startSamplePos`, `endSamplePos`,
`startLoopPos`, `endLoopPos`) ; les 306 autres sont en millisecondes. Changer
le nombre de trames d'un fichier décale donc la lecture des presets qui le
citent. `retarget_zones()` remet ces bornes à l'échelle dans la même
opération ; les zones en millisecondes sont laissées telles quelles, puisque
la durée réelle du fichier n'a pas bougé.

#### 4.22.2 Correction mesurée — les morceaux interdisent de changer la longueur

**Les 28 morceaux qui citent des échantillons les bornent tous en trames**
(884 références). `Song` étant volontairement en lecture seule (§0),
l'application ne peut pas recaler un morceau. Tout fichier cité par un
morceau est donc **écarté** des corrections qui changent sa longueur
(`rate`, `trim`), avec le motif en clair dans `FixPlan.skipped`. Les
corrections qui conservent les trames restent permises.

#### 4.22.3 Correction mesurée — recentrer peut écrêter

Retirer la composante continue d'un fichier déjà chaud le pousse à pleine
échelle : un signal dont les sommets atteignent 0,9999 avec un continu de
+0,062 sature une fois recentré. Trois fichiers de la carte d'essai
basculaient ainsi dans l'écrêtage, le diagnostic passant de 35 à 38 fichiers
écrêtés **après** une correction censée améliorer les choses.
`plan_remove_dc()` accompagne donc le retrait d'une baisse de niveau à
`DC_SAFE_CEILING_DB` dès que `peak + |dc| >= 0,9995` — ce qui met à l'échelle
au lieu de raboter.

#### 4.22.4 Ce que la correction ne fait pas

**L'écrêtage ne se répare pas.** `plan_headroom()` rend de la marge en
abaissant le niveau ; les sommets rabotés à l'enregistrement ne reviennent
pas. Le libellé doit le dire, pour ne pas laisser croire à une restauration.

#### 4.22.5 Sauvegarde

Chaque fichier réécrit laisse son original dans
`_BACKUP/samplefix-<horodatage>/<chemin relatif à la carte>`. Deux points
impératifs :

* le chemin conservé est celui **de la carte**, pas celui du disque : une
  première version stockait `_BACKUP/…/Users/sebas/AppData/…`, et la
  restauration recréait cette arborescence absurde dans la carte au lieu de
  remettre le fichier à sa place ;
* l'horodatage à la seconde ne suffit pas à distinguer deux exécutions
  lancées coup sur coup : un suffixe numérique est ajouté si le dossier
  existe déjà.

`_BACKUP/` est à la racine de la carte, hors de `SAMPLES/`, pour que ni le
Deluge ni `NON_AUDIO_IN_SAMPLES` ne prennent les copies pour des
échantillons.

### 4.23 `delugeapp/core/slicer.py` — découpage d'une boucle en kit

```python
MODES = ("transients", "grid", "manual")
DEFAULT_SLICES = 16
MAX_SLICES = 32
MIN_SLICE_MS = 20.0
MAX_ROW_NAME = 12

@dataclass
class Slice:
    start: int; end: int; label: str          # `end` EXCLUSIF
    @property frames -> int
    def seconds(sr) -> float
    def zone() -> Zone

@dataclass
class SliceSet:
    rel: str; sr: int; frames: int
    slices: list[Slice]; bpm: float; mode: str
    @property duration -> float; @property covered -> int
    def summary() -> str; def to_text() -> str
    def quantize(bpm, division=16) -> SliceSet

def detect_slices(data, sr, sensitivity=1.0, max_slices=16) -> list[int]
def grid_slices(frames, sr, count=16) -> list[int]
def slice_sample(sd, rel, mode="transients", count=16, sensitivity=1.0,
                 bpm=0.0, positions=None, lib=None, quantize=False) -> SliceSet
def slices_to_kit(sliceset, name="") -> Kit
def save_sliced_kit(sd, sliceset, name="", folder="KITS",
                    apply=False) -> tuple[str, str]
def render_slice(sd, sliceset, index) -> np.ndarray
def export_slices(sd, sliceset, folder, apply=False,
                  bit_depth=None) -> tuple[list[str], list[str]]
```

#### 4.23.1 Fait vérifié — le Deluge joue des portions de fichier

Un découpage **ne duplique aucun fichier audio** : les rangées du kit pointent
toutes le même échantillon avec leurs propres `startSamplePos` /
`endSamplePos`. Ce n'est pas une hypothèse, c'est mesuré sur la carte réelle :

* **19 zones** ne jouent qu'une portion de leur fichier. `021 hodeur 1.XML`
  joue les 10 à 55 % de six enregistrements ; `015 Andrew Stirton Frugal.XML`
  démarre `frugalriser.wav` à la trame **113 403** (donc `start > 0`
  fonctionne) ;
* **un kit de la carte référence déjà deux fois le même fichier avec des
  bornes différentes** (`snare smack.wav` dans
  `020 Leonard Ludvigsen Beatbox.XML`), c'est-à-dire un découpage à deux
  tranches.

Les bornes sont **exclusives** : une zone qui couvre tout le fichier porte
`endSamplePos` égal au nombre de trames, pas au dernier indice (`clap1.wav` :
384 → 12259 pour 12259 trames).

Le plus gros kit de la carte compte **19 rangées**. Rien dans le format ne
plafonne ce nombre ; `MAX_SLICES = 32` est un choix d'ergonomie.

#### 4.23.2 `grid` ne s'aligne PAS sur le tempo

Sur une boucle correctement coupée, la division égale **est déjà** la grille
musicale : les 4,0 s de `Bricky-NoKS-120.wav` donnent 16 tranches de 250 ms,
soit la croche à 120 BPM. Ramener ces bornes sur un tempo *détecté* —
120,2 BPM au lieu de 120 — déplaçait les coupes et faisait sortir une tranche
à 256 ms : **l'alignement dégradait un découpage déjà juste.**

L'alignement n'a de sens que pour les coupes issues des attaques, qui tombent
réellement à côté de la grille. Il est donc dans `SliceSet.quantize()`, et là
seulement.

#### 4.23.3 Les tranches trop courtes se filtrent sur les BORNES

Une tranche sous `MIN_SLICE_MS` ne produit qu'un clic. La première version
fusionnait une tranche trop courte dans la précédente — mais la **première**
tranche n'a pas de précédente, et restait à 30 trames. Le filtrage porte donc
sur les bornes : on ne garde une borne que si elle est à `MIN_SLICE_MS` au
moins de la dernière retenue, et une queue trop courte rejoint la tranche
précédente.

#### 4.23.4 Garanties

* les tranches **couvrent tout le fichier**, sans trou ni chevauchement :
  `slices[0].start == 0`, `slices[-1].end == frames`, et
  `slices[i].end == slices[i+1].start` ;
* `save_sliced_kit(..., apply=False)` n'écrit rien et retourne le chemin
  prévu ;
* **un kit existant n'est jamais écrasé** : le nom est numéroté ;
* `export_slices()` existe pour sortir des échantillons autonomes, mais n'est
  pas le mode normal : la somme des trames exportées doit égaler celle du
  fichier d'origine.

### 4.24 `delugeapp/core/similarity.py` — recherche par ressemblance

```python
FEATURES = ("centroid", "rolloff", "flatness", "bandwidth",
            "low_ratio", "high_ratio", "crest", "attack")
LOG_FEATURES = {"centroid", "rolloff", "bandwidth", "crest", "attack"}
WEIGHTS = {...}            # low_ratio et attack pèsent le plus

@dataclass
class Match:
    rel: str; distance: float; row: object
    @property closeness -> int          # 0–100, indicatif

@dataclass
class Space:
    rels: list[str]; vectors: np.ndarray; rows: dict; index: dict
    def has(rel) -> bool

def build_space(lib, rows=None, folder="", category="") -> Space
def similar(lib, rel, limit=20, space=None, same_category=False,
            max_distance=0.0) -> list[Match]
def describe(row) -> str
```

Le schéma de l'index passe en **version 4** : huit colonnes s'ajoutent à
`samples` (`centroid`, `rolloff`, `flatness`, `bandwidth`, `low_ratio`,
`high_ratio`, `crest`, `attack`), remplies par `scan_card(analyze=True)`.
`analysis.attack_time(data, sr)` complète `analysis.spectral()`, qui existait
mais que `scan` n'appelait pas : les descripteurs étaient calculables et
jamais conservés.

#### 4.24.1 Normalisation

Les grandeurs en hertz et en secondes passent au **logarithme** : l'oreille
entend des rapports. Chaque dimension est ensuite divisée par l'écart-type de
la population, puis pondérée. Une dimension d'écart-type nul est neutralisée
plutôt que divisée par zéro. **Une ligne dont un seul descripteur manque est
écartée** : un vecteur incomplet donnerait des voisins faux sans le signaler.

#### 4.24.2 Mesure de qualité

Sur la carte de référence, en comparant la catégorie des 5 plus proches
voisins à celle du départ, sur les 22 catégories d'au moins 12 fichiers :

* **aucune catégorie ne fait moins bien que le hasard** ;
* la **marge disponible gagnée** — `(mesuré − hasard) / (1 − hasard)` — vaut
  0,45 en médiane, jusqu'à 0,99 ;
* facteur brut : médiane **10,8×** le hasard, jusqu'à 24×.

⚠️ **Deux pièges dans cette mesure, tous deux rencontrés.** La moyenne
*pondérée* est trompeuse, parce qu'une bibliothèque pèse 46 % de la carte et
domine numérateur comme dénominateur (elle ramenait le résultat à 2,8×). Et
le *facteur brut* a un plafond arithmétique : une catégorie occupant 46,1 %
ne peut pas dépasser 2,17×, si bien qu'exiger 3× d'elle est impossible même
avec une recherche parfaite. D'où la marge gagnée, bornée à 1.

Les voisins sont musicalement justes et pas toujours du même dossier : un
kick trouve des toms, une caisse claire trouve des rim et des cowbells. Le
score par catégorie **sous-estime** donc la qualité réelle.

#### 4.24.3 Ce que ce module ne fait PAS

**Pas de détection de quasi-doublons.** Le descripteur est aveugle à la
hauteur, et une bibliothèque multi-échantillon est faite de fichiers de même
timbre et de même longueur à des hauteurs différentes. Mesuré : à une
distance de 0,45 le regroupement avale 59 % de la bibliothèque ; serré à 0,12
**avec** une durée à 2 % près, les 15 paires trouvées sont **toutes** deux
notes voisines du même instrument (`Cello B3` avec `Cello C4`).
`Library.duplicates()` répond déjà à la question du doublon, octet pour
octet. Ne pas remplacer une certitude par une ressemblance.

#### 4.24.4 Coût

Construction de l'espace : **0,017 s** pour 1 741 échantillons (8 nombres
chacun). En revanche l'analyse acoustique complète de la carte passe de
**76 s à 203 s**, le temps de mesurer les descripteurs. Elle reste désactivée
par défaut (`scan_analyze`), et une analyse incrémentale saute les fichiers
inchangés.

#### 4.24.5 `needs_rescan` doit être lu

`Library.init_db` posait déjà `needs_rescan` lors d'une mise à niveau du
schéma, mais **rien ne le lisait**. `scan_card` le consulte maintenant :
une analyse incrémentale est forcée en complète quand le drapeau est levé,
sinon les colonnes neuves resteraient vides — les fichiers n'ayant pas
changé, elles seraient sautées. Le drapeau n'est baissé qu'au terme d'une
analyse **complète et acoustique**.

⚠️ `Library.needs_rescan` est une **propriété**, pas une méthode.

### 4.25 `delugeapp/core/songpack.py` — rassembler un morceau

Réunit dans un dossier tout ce dont un morceau a besoin : le morceau, les
presets qu'il nomme, les échantillons que ces presets lisent.

```python
STD_DIRS = ("SONGS", "SYNTHS", "KITS", "SAMPLES")

@dataclass
class SongPack:
    song_rel: str; name: str
    presets: list[str]; samples: list[str]
    missing_presets: list[str]; missing_samples: list[str]
    bytes_total: int
    def files() -> list[str]
    @property complete -> bool
    def summary() -> str; def to_text() -> str

def collect(sd, song_rel) -> SongPack
def write_pack(sd, pack, dest, apply=False, progress=None,
               should_stop=None) -> tuple[list[str], list[str]]
def safe_folder_name(name) -> str
```

Le dossier produit **a la forme d'une carte** : le recopier à la racine d'une
autre suffit à y jouer le morceau.

**Rien n'est déplacé ni modifié sur la carte** : tout est copié, et un test
compare l'empreinte de chaque fichier avant et après. `apply=False` (défaut)
ne crée même pas le dossier.

#### 4.25.1 Un morceau nomme ses presets, il ne les situe pas

Un morceau porte `presetName` et `presetFolder`, pas un chemin. La casse n'est
pas fiable (FAT32) et le dossier annoncé peut omettre la racine — `acid`
plutôt que `SYNTHS/acid`. `_find_preset()` essaie donc, dans l'ordre : le
dossier annoncé tel quel, le même préfixé de `SYNTHS/` ou `KITS/`, puis le
premier preset de ce nom où qu'il soit.

#### 4.25.2 Deux sources d'échantillons

Les échantillons viennent **à la fois** du morceau (il embarque une copie des
définitions d'instruments) **et** des presets qu'il nomme. Les deux sont
nécessaires : un morceau peut citer un échantillon qu'aucun preset de la carte
ne lit.

#### 4.25.3 Mesure

Sur les 46 morceaux de la carte de référence : inventaire complet en
**0,7 s**, soit 15 ms par morceau, et **46 morceaux complets sur 46** — les
125 références cassées de la carte sont dans des presets qu'aucun morceau
n'utilise. Le morceau le plus lourd réunit 22 fichiers pour 1,2 Mio.

### 4.26 `midifile.song_to_midi` — le morceau entier en MIDI

```python
def song_to_midi(path, song, max_clips=64) -> int   # nombre de pistes écrites
```

Une piste MIDI par clip, les clips de kit sur le canal des percussions.
Retourne 0 — et **n'écrit rien** — si aucun clip ne porte de note.

⚠️ **Toutes les pistes démarrent au même point, et c'est une contrainte des
données, pas un raccourci.** Les clips du Deluge vivent dans une grille de
session : ce sont des boucles qu'on déclenche, et le fichier ne porte aucune
position absolue pour elles. Vérifié : **aucun des 46 morceaux de la carte
n'utilise la vue arrangement**, et aucun attribut de position n'apparaît dans
leur XML. Inventer un placement dans le temps serait une fiction.

> **Correction mesurée (22 octobre 2026) — des morceaux ont un arrangement.** La
> phrase ci-dessus valait pour les 46 morceaux d'alors, tous en 3.0.4. Sur la copie de
> travail du 22 octobre (52 morceaux), **quatre morceaux du compositeur**, faits sur la
> machine, ont des `clipInstances` : Calm Down (146 instances, et des clips
> d'**arrangement seul** dans `<arrangementOnlyTracks>`), Nimp1 et Nimp1 2 (52), SONG1
> (21) ; les morceaux écrits par l'application en ont aussi. L'export MIDI place encore
> toutes les pistes au même départ : c'est désormais une **limite** de `song_to_midi`,
> plus une contrainte des données.
>
> Une instance vaut `pos(8) length(8) code(8)`. Le code est le rang du clip **parmi les
> clips de session**, ou, bit 31 levé, parmi les clips d'arrangement seul ;
> `0xFFFFFFFF` = aucun clip (`Output::writeDataToFile`,
> `Song::setupClipIndexesForSaving`, 1.3 commit `102cf9f`). Calm Down désigne ainsi les
> siens par `80000000`, `80000002`, `80000001`. Les clips neufs de `songinsert` (§4.37)
> vont donc **à la fin de `<sessionClips>`** : aucune référence ne bouge
> (`test_l_arrangement_seul_ne_bouge_pas`).

### 4.27 `delugeapp/core/units.py` — grandeurs mises en forme

```python
BYTE_UNITS = ("o", "Kio", "Mio", "Gio")

def human_size(size: int | float | None) -> str      # « 1,4 Mio », None -> « — »
def human_duration(seconds: int | float | None) -> str   # « 3 min 07 s »
def file_size(path: Path | str) -> int               # 0 si illisible
```

**Une seule implémentation, pour le noyau et pour l'interface.**
`ui/widgets/common.py` réexporte `human_size` et `human_duration` ; les noms
y restent valables, tout l'affichage les appelle déjà.

⚠️ **Il y en a eu trois.** Une dans l'interface, et deux recopiées dans
`core/samplefix.py` et `core/songpack.py` — où elles écrivaient le séparateur
décimal **à l'anglaise**. Les messages de correction d'échantillons et de
rassemblement de morceau annonçaient donc « libérés 9.9 Mio » au milieu d'une
application en français. Ce module n'importe que la bibliothèque standard :
le noyau peut s'en servir sans toucher à Qt.

---

### 4.28 `delugeapp/core/midiport.py` — MIDI temps réel, sans dépendance

```python
def available() -> bool                      # winmm chargé ?
def outputs() -> list[MidiDevice]            # ports de sortie
def inputs() -> list[MidiDevice]
def cable_of(name: str) -> int               # « MIDIOUT3 (Deluge) » -> 3
def deluge_ports(kind="out", devices=None) -> list[MidiDevice]   # par câble
def find(kind="out", cable=None) -> MidiDevice | None            # le Deluge
def error_text(code: int) -> str             # MMSYSERR_* en clair
def short_message(status, data1=0, data2=0) -> int
class MidiDevice: index, name, kind ; is_deluge, cable
class MidiOut:  open/close/send/send_sysex(data, timeout=2.0)/note_on/
                note_off/control_change/program_change/pitch_bend/realtime/
                all_notes_off/play_note ; last_error
class MidiIn(maxsize=4096, sysex=True):  open/close/poll -> list[MidiMessage]
                                          ; dropped ; set_sysex_tap(tap)
@dataclass(frozen=True)
class MidiMessage: status, data1, data2, millis, stamp=0, data=b"",
                   arrived=0.0               # kind, channel, is_sysex
```

**Aucune bibliothèque tierce.** Ni `mido`, ni `python-rtmidi`, ni `pygame` :
aucune n'est installée chez l'utilisateur, et le projet ne dépend que de
`numpy` et PyQt6 (numba, recommandé, n'accélère que l'écoute). Windows expose
tout dans `winmm.dll`, appelé par `ctypes`.
Hors Windows, `available()` rend `False` et tout devient silencieux.

Règles non négociables :

* **les octets de données sont bornés à 0..127** avant l'envoi : un message
  illégal bloque le flux de certains appareils ;
* **le rappel d'entrée ne fait qu'empiler** dans une `queue` — il est appelé
  par un fil de Windows, et une exception qui remonterait dans du code C
  tuerait le processus ;
* **l'objet `CFUNCTYPE` est gardé sur l'instance** tant que le port est
  ouvert : s'il est ramassé pendant que Windows le tient, le processus tombe ;
* `all_notes_off` envoie un `note off` pour **chaque note réellement
  allumée**, en plus du CC 123 que certains appareils ignorent ;
* **SysEx en entrée** : six tampons `MIDIHDR` de 4 096 octets, préparés à
  l'ouverture. Le rappel ne fait que recoller les morceaux et noter le
  tampon à rendre : `midiInAddBuffer` est **interdit dans le rappel**
  (documentation WinMM). Un fil de recyclage le rend, et il ne connaît que
  *sa* session : un fil en retard ne peut pas rendre un tampon à un port
  rouvert. Fermeture dans cet ordre : `midiInStop`, `midiInReset` (qui rend
  tous les tampons), fin du fil, `midiInUnprepareHeader` de chacun,
  `midiInClose`. Les rappels d'une session close, et un tampon que Windows
  refuse de rendre, sont **gardés** (`_RAPPELS_GARDES`, `_TAMPONS_GARDES`) :
  un rappel tardif sur une mémoire libérée tue le processus ;
* **SysEx en sortie** : `midiOutLongMsg`, puis attente de `MHDR_DONE` (deux
  secondes au plus) avant `midiOutUnprepareHeader` ; `MIDIERR_STILLPLAYING`
  (65) veut dire « attendre », pas « échouer » ;
* **`arrived`** est l'instant de réception (`perf_counter`), posé par le
  rappel : un aller-retour se mesure avec lui, pas au moment où la file est
  vidée ;
* **fermer un port qui n'a rien joué n'envoie rien.** `close()` n'éteint —
  seize CC 123, puis `midiOutReset`, qui peut émettre un relâchement par note
  et un CC 64 par canal — que si le port a porté un message de canal pendant
  la session. Avant, chaque fermeture le faisait, port des SysEx compris :
  du bruit pour une machine à qui l'on n'avait rien joué. Mesuré ensuite,
  l'application entière face au Deluge : connexion, écran recopié, fermeture
  — **0 message court, 7 SysEx de lecture**.

> **Mesuré sur le Deluge branché** (15 octobre 2026, firmware c1.2.1,
> Windows 11). Trois câbles dans chaque sens : `Deluge`,
> `MIDIOUT2 (Deluge)`, `MIDIOUT3 (Deluge)` en sortie ; `Deluge`,
> `MIDIIN2 (Deluge)`, `MIDIIN3 (Deluge)` en entrée. Identité reçue en
> 2,8 ms ; aller-retour d'un ping **0,3 ms**, compté à l'arrivée ; image de
> l'écran en 110 octets compressée, 888 brute, les deux décodages
> identiques ; aucune perte ; ports refermés, **aucun tampon gardé**.

### 4.29 `delugeapp/core/midifollow.py` — la carte des contrôleurs

```python
DEFAULT_CC: dict[str, int]            # noms du firmware -> CC (mesurés)
FOLLOW_TO_PARAM: dict[str, str]       # noms du firmware -> clés du modèle
SANS_EQUIVALENT: frozenset[str]
HALF_RANGE = {"oscAPulseWidth", "oscBPulseWidth"}
PARAM_LABELS: dict[str, str]          # clé -> libellé (les 52), traduit par label_of
def load_map(card=None, path=None) -> dict[str, int]   # clé app -> CC
def load_map_with_source(card=None, path=None) -> tuple[dict[str, int], str]
                                      # "" : valeurs d'usine du firmware
FOLLOW_PLACES = ("SETTINGS/MIDIFollow.XML", "MIDIFollow.XML")   # 1.3, puis avant
@dataclass(frozen=True)
class FollowSettings: channel_a, channel_b, channel_c, kit_root_note, feedback
def read_settings(card=None, path=None) -> FollowSettings | None
def reverse_map(mapping) -> dict[int, str]             # CC -> clé
def cc_value(raw: int, key: str = "") -> int           # 32 bits -> 0..127
def raw_from_cc(value: int, key: str = "") -> int      # 0..127 -> 32 bits
def label_of(key: str) -> str
def sound_messages(sound, mapping=None, keys=None) -> list[tuple[int, int]]
```

**La conversion est celle du firmware, à l'unité près** (`release_1_2_1`) :
une valeur reçue devient la position de bouton `cc − 64`, et 127 vaut le
maximum (`INT32_MAX`) ; dans l'autre sens, `((v + 2^24) >> 25) + 64`, et
tout ce qui dépasse `0x7F000000` vaut 127. Les largeurs d'impulsion
(`HALF_RANGE`) n'occupent que la moitié positive : `v >> 24`.

**Sur une machine neuve, MIDI Follow est éteint** — canaux A, B et C non
réglés (`resetMidiFollowSettings`) — **et son retour aussi**. Rien ne revient
tant que l'utilisateur n'a pas réglé MIDI ▸ MIDI-Follow ▸ Channel ▸
Channel A, puis MIDI-Follow ▸ Feedback ▸ Channel = A. Retour actif, la
machine envoie chaque paramètre appris au changement d'instrument, puis à
chaque bouton tourné. Un kit répond à partir de la note 36 (MIDI-Follow ▸
Kit Root Note).

> **Correction mesurée (21 octobre 2026).** Les chemins écrits jusque-là
> (« MIDI ▸ Follow ▸ Channel A », « Feedback = Channel A », « MIDI ▸ Clock ▸
> Out ») n'étaient pas ceux de l'écran. Lus dans `gui/ui/menus.cpp` et
> `gui/l10n/english.json` du firmware de la machine (commit `102cf9f`), et
> identiques en `release_1_2_1` : le sous-menu s'intitule « MIDI-Follow »,
> Channel A est dans « Channel », le retour est « Feedback ▸ Channel », et
> l'horloge sortante « Clock ▸ Output » (`midiOutClockEnabled = true` d'usine).
> Corrigés dans l'interface, le manuel et le README. L'interface dit d'où vient la table
(`load_map_with_source`) : sans `MIDIFollow.XML` lu, ce sont les valeurs
d'usine, et l'annoncer « lue sur la carte » serait faux.

> **Mesuré en firmware 1.3** (18 octobre 2026). Le fichier a déménagé dans
> `SETTINGS/MIDIFollow.XML`, ses assignations s'appellent `<cc_mappings>`
> (`<defaultCCMappings>` en 1.2.1) — faute de le reconnaître, canaux et
> note de base passaient pour des contrôleurs —, elles sont **79** (les 52
> d'avant, inchangées, plus enveloppes 3 et 4, LFO 3 et 4, probabilités
> d'arpège…), et le fichier porte enfin **les réglages de la machine** :
> `<settings><channels><a><channel>` vaut le canal **+ 1** (256 = aucun),
> `<kit_root_note><note>`, `<feedback><channel>a</channel>`. Chez
> l'utilisateur : Channel A = 1, retour sur A, note 36. `read_settings` les
> lit ; « Deluge en direct » les constate au lieu de les réclamer, et
> signale un canal différent de celui de l'application.

**Mesuré sur la carte de l'utilisateur** (firmware communautaire c1.2.1,
`MIDIFollow.XML`, 56 entrées) :

| | |
|---|---|
| noms déjà identiques à ceux du modèle | **31** (`lpfFrequency`, `pan`, `reverbAmount`…) |
| noms à traduire | **21** (`volumePostFX`→`volume`, `oscAPitch`→`oscAPitchAdjust`, les 8 segments d'enveloppe…) |
| sans équivalent dans le modèle | **3** (`modulator1Pitch`, `modulator2Pitch`, `volumePostReverbSend`) |
| sans contrôleur assigné | **1** (`stutterRate` = 255, hors de 0..127) |
| **pilotables** | **52** |

Une valeur hors de 0..127 veut dire « non assigné » et doit être écartée.
Un paramètre **absent du son n'est pas envoyé** : écrire une valeur par
défaut écraserait sur la machine un réglage que l'application ne connaît pas.

### 4.30 `delugeapp/core/delugelink.py` — jouer sur la machine

```python
SYSEX_CABLE = 3; CLOCK_TIMEOUT = 1.0; CLOCK_WINDOW = 24; SCREEN_REFRESH = 1.0
IDENTITY_RETRY = 2.0; IDENTITY_TRIES = 3; SYNC_TIMEOUT = 0.2; SYNC_FALLBACK = 0.03
def tempo_from_ticks(stamps) -> float | None   # horodatages du pilote, en ms
def latency_text(ms) -> str                    # « 0,3 ms », « 41 ms »
def takeover_steps(target, current=None, playing=False) -> list[int]
                                               # de quoi rattraper un bouton

class DelugeLink:
    connect(out_name="", in_name="", card=None) -> bool   # câbles 1 et 3
    disconnect() / close()
    state() -> LinkState                 # ports, noms, résumé dans la langue de l'interface
    service() -> set[str]                # identity, ping, screen, tempo,
                                         # transport, params, notes
    identify() / ping() / hello() / set_screen(on) -> bool   # SysEx
    identity, latency_ms, screen, segments, tempo, running, machine, held,
    follow_source                        # ce que la machine a dit
    files: DelugeFiles | None            # la carte par USB (§4.33), créé à la
    wait_files(timeout) -> bool | None   # connexion, sondé en arrière-plan
    machine_values() -> dict[str, int]   # comme son écran : 0..50, ±25
    send_sound(sound, keys=None) -> int  # nombre de réglages envoyés, cadencés
    send_param(key, raw) -> bool         # un bouton qui tourne
    play_notes(notes, velocity, seconds, gap, sound) -> bool   # sans bloquer
    play_pattern(pattern, bpm, row_notes, repeats, clock, channel) -> bool
    stop_playing() / panic() / poll_input()

@dataclass
class LinkState: supported, out_name, in_name, deluge_out, deluge_in,
                 ports_out, ports_in, follow_count, follow_source, sysex_name,
                 firmware, latency_ms, tempo, running, clock_alive, screen_on,
                 screen_frames, feedback, error, files
                                          # connected, verified, summary()
```

**Les notes par le premier câble, les SysEx par le troisième.** Le firmware
ne fait rien d'autre du troisième, et chaque réponse repart par le câble de
la demande (`MIDIDeviceUSB::sendSysex`). Sans troisième câble, les SysEx
passent par le premier. `connect` n'envoie que deux SysEx de lecture —
identité, ping —, jamais une note ni un contrôleur. Mais les trois câbles
partagent **un seul tuyau USB** : pendant que la machine envoie l'image de son
écran, elle perd des contrôleurs (mesuré le 22 octobre 2026, ci-dessous).

**Les réglages envoyés** (`send_sound`, l'écoute sur la machine). Mesuré le
22 octobre 2026 sur la machine de l'utilisateur, retour MIDI Follow comparé
réglage par réglage et « Display Param » allumé pour voir chaque réglage
appliqué :

* **Takeover.** En Pickup (son réglage) ou en Scale, une valeur reçue d'un
  coup est ignorée tant qu'elle n'a pas croisé la position du bouton
  (`MidiTakeover::calculateKnobPos`) : 45 contrôleurs envoyés, aucun
  appliqué. `takeover_steps` envoie donc la position connue (retour MIDI
  Follow) puis la valeur ; sans position, machine à l'arrêt, 0, 127 puis la
  valeur ; machine qui joue, la valeur seule. Relative n'est pas pris en
  charge. Les valeurs envoyées sont retenues dans `machine` : la machine ne
  renvoie pas ce qu'elle reçoit.
* **Pertes.** D'une salve de 135 contrôleurs en 0,2 s, la machine n'a
  appliqué que les trois premiers ; espacés de 30 ms, recopie de l'écran
  allumée, encore la moitié. Un ping ne revient qu'une fois lus les messages
  partis avant lui **par le même port** : `_sync_point` en envoie un **par le
  port des notes** entre deux réglages et attend son pong, pris dès son
  arrivée par le robinet SysEx (`_tap`). Ainsi cadencés, sans recopie, les
  45 réglages d'un preset sont tous passés, en 0,8 s (14 à 22 ms chacun).
  Parti par le troisième câble, depuis l'application, le ping revenait en
  4 ms et les réglages se perdaient : il a très probablement doublé les
  contrôleurs — deux ports Windows sont deux files. Hypothèse, pas mesure.
* **Recopie de l'écran.** Pendant un envoi, elle n'est plus renouvelée, et
  l'envoi attend qu'elle expire chez la machine (`_hold_screen`, deux
  secondes au plus).

Le Deluge simulé des tests (`tests/deluge_simule.py`) applique Takeover
(`Boutons`) et perd les contrôleurs au-delà de trois d'affilée sans SysEx
(`salve`). **Vérifié sur la machine le 22 octobre 2026 au matin**, seul client,
par le vrai bouton « Écouter » : 45/45 réglages appliqués, positions connues
(position puis valeur) comme inconnues (0, 127, valeur), y compris dès la
connexion — trois envois sur quatre ; le premier, à 11 h 19, n'a rien
appliqué et ne s'est pas reproduit.

**Le service.** Ce qui arrive s'accumule dans des files ; `service()` les
vide, met l'état à jour, renouvelle l'abonnement à l'écran avant ses deux
secondes et redemande l'identité (trois fois au plus) tant que la machine se
tait. La fenêtre principale l'appelle toutes les 40 ms et réagit aux
évènements rendus. Le tempo se lit sur les horodatages **du pilote**, sur une
noire d'impulsions ; une horloge muette depuis une seconde vaut « arrêté ».

> **Mesuré sur la machine** (15 octobre 2026). Connexion en 82 ms, identité
> présente dès le premier service, pings de 0,31 à 0,39 ms. L'abonnement
> forcé (mode 3) ne répond **pas par une image** mais par une différence qui
> couvre tout l'écran (début 0, 96 blocs) : `OledScreen.complete` la compte
> comme une image. Écran immobile : rien n'est envoyé (un seul message en
> six secondes). « Faire signe » : une différence 3 ms plus tard (blocs 19
> à 76), une autre à 801 ms quand le message s'efface, et l'écran revient à
> l'identique. Machine à l'arrêt : ni horloge ni rien d'autre sur le premier
> câble.

**Le Deluge joue l'instrument sélectionné sur lui.** Aucun message MIDI
standard ne permet de lui dire « charge ce preset » : c'est une limite de la
machine, et l'interface le dit au lieu de laisser croire à un pilotage
complet.

**Un motif n'est pas une suite de 0 et de 1.** `pattern.tracks[nom]` est une
liste éparse de `Step(pos, velocity, length, probability)` ; la grille se lit
dans `pattern.steps`, `pattern.ppq` et `pattern.ticks_per_step`. Mesuré :
16 pas, 24 ppq, 6 ticks par pas, soit une double-croche par pas et deux
secondes la mesure à 120 BPM. Le séquenceur vise des instants **absolus**
depuis le départ, sinon l'erreur s'accumule : mesuré à ±11 ms sur 4 secondes.

#### 4.30.1 Jouer calé sur la machine

```python
TICKS_PER_STEP = 6        # impulsions d'horloge par double-croche (24 ppq)
SEND_LEAD = 0.002         # s : une note part un peu avant son instant
class Transport:          # DelugeLink.transport, nourri par l'entrée MIDI
    def feed(status, data1=0, data2=0, at=None)   # CLOCK, START, CONTINUE, STOP, SPP
    def snapshot() -> (joue, impulsions, dernière, durée d'une impulsion)
    def position(at=None) -> float | None         # en impulsions
    def time_of(tick) -> float | None
    def next_boundary(every) -> int | None        # prochain multiple de `every`
    def tempo() -> float | None
DelugeLink.play_synced(notes, steps, *, channel=None, loops=1, bpm=120.0,
                       wait_start=0.0) -> bool   # sans bloquer ; loops=0 : jusqu'à l'arrêt
```

`START` remet la position à zéro : la première impulsion qui suit est l'impulsion 0.
`SONG_POSITION` (0xF2, en doubles-croches) puis `CONTINUE` reprennent ailleurs. Sans
horloge depuis `CLOCK_TIMEOUT`, la machine est tenue pour arrêtée. `MidiIn` passe chaque
message de transport, horodaté par `perf_counter`, à `set_realtime_tap` — avant la file
des messages, que l'écran recopié encombre.

Machine en lecture, le clip part au prochain début de boucle **de sa longueur**, compté
depuis le départ du morceau — là où commencent les clips de la machine —, et chaque note
vise l'instant que donne l'horloge, sans dériver. Machine arrêtée : il joue tout de
suite, au tempo `bpm`. Les notes vont au canal du lien, celui que suit MIDI Follow ; la
machine en enregistrement les inscrit dans le clip ouvert. Mesuré face à une horloge
simulée, sur cet ordinateur : **−1,7 ms** d'écart médian à l'instant visé, 1,5 ms
d'étendue. **Non encore essayé sur la machine de l'utilisateur** : cela demande son
accord.

### 4.31 `delugeapp/core/songwriter.py` — écrire un morceau du Deluge

Fait d'une création de l'application un fichier `SONGS/*.XML` neuf, au format qu'écrit
la machine (c1.2.1, `Song::writeToFile`), relevé sur `DEFAULT.XML` et les cinq autres
morceaux c1.2.1 de la carte.

```python
FIRMWARE = "c1.2.1"; MAGNITUDE = 2; BAR = 384; STEP = 24; MAX_SECTIONS = 12

@dataclass
class Track:      kind: str; name: str; folder: str; body: Element; params: Element
                  arp: dict; drum_params: list[Element]; samples: list[str]
                  unconverted: list[str]
@dataclass
class ClipSpec:   track: int; length: int; rows: dict[int, list[Note]]
                  section: int = 0; name: str = ""; playing: bool = True
@dataclass
class SectionSpec: name: str; length: int
@dataclass
class SongSpec:   name: str; bpm: float; root: int; mode_notes: tuple
                  tracks: list[Track]; clips: list[ClipSpec]
                  sections: list[SectionSpec] = []; summary: list[str] = []

synth_track(source, name="", folder="SYNTHS", version=None, sd=None, arp=None) -> Track
kit_track(source, name="", folder="KITS", version=None, sd=None) -> Track
upgrade_sound(sound, version, sd=None) -> list[str]     # conversions d'époque
upgrade_kit(kit, version, sd=None) -> list[str]
events_to_rows(events, length, offset=0.0) -> dict[int, list[Note]]
pattern_rows(pattern, row_map, length=None, start=0.0, end=None) -> (rows, length)
fold(rows, length) -> (rows, length)                    # plus courte boucle exacte
tempo_attrs(bpm, magnitude=2) -> (timePerTimerTick, timerTickFraction)
build(spec) -> DelugeDoc
write_song(sd, spec, apply=False) -> SongWrite          # simule par défaut
free_song_name(sd, name) -> str                         # jamais un nom pris, ni DEFAULT

# Recettes, une par outil
progression_song(parts, *, name, bpm, genre, root, scale, sounds=None,
                 drums=None, kit=None, row_map=None) -> SongSpec
pattern_song(pattern, kit, row_map, *, name, bpm, version=None, kit_name="",
             folder="KITS") -> SongSpec
sketch_song(result, *, name, bpm, genre, root, scale, sounds=None, kit=None,
            row_map=None) -> SongSpec
preset_song(preset, *, name, bpm, genre, role, seed=1, root=57, scale="mineur",
            drums=None, kit=None, row_map=None) -> SongSpec
slices_song(sliceset, *, name, bpm=None) -> SongSpec
part_presets(parts, genre, seed=7) -> dict        # les sons de l'écoute, arpège éteint
drum_kit_for(sd, lib, genre, tracks, base=None, seed=1) -> (Kit|None, {piste: rangée}, perdues)
drum_rows(tracks, kit) -> dict[str, int]          # même nom, sinon même rôle
```

**Ce qui va où.** Un instrument est **intégré** : le `<sound>` ou le `<kit>` du preset
sans ses paramètres. Ses `<defaultParams>` deviennent le `<soundParams>` de **chaque**
clip (synthé), le `<kitParams>` (kit) et un `<soundParams>` par rangée de kit
(`<noteRow drumIndex=…>`, une rangée par son, dans l'ordre des sons). L'arpégiateur d'un
synthé passe dans le clip, son `syncLevel` en **valeur interne** (fichier + 1 −
magnitude : 7 devient 6 — `DEFAULT.XML`) ; celui d'une rangée de kit reste dans le son.
Attributs propres au morceau devant l'instrument : `presetName`, `presetFolder`,
`defaultVelocity="64"`, `isArmedForRecording`, `activeModFunction`, `clipInstances`,
`colour`. Un clip retrouve son instrument par type, nom et dossier **sans la casse**
(`getInstrumentFromPresetSlot`) : les noms sont rendus uniques.

**Sections.** Une section passe à la suivante après `numRepeats` boucles de son **plus
long clip** (`armNextSection`, quantification sur le plus long clip actif) ; 0 = sans fin.
En disposition « rangées » (`sessionLayout="0"`, celle des six morceaux c1.2.1), la
suivante est la section du clip **d'en dessous** : les clips de la première section ont
les index les plus élevés. La dernière section arrête la lecture. L'enchaînement ne part
qu'après le **lancement** d'une section pendant la lecture : PLAY joue la première en
boucle, lancer la deuxième déroule la suite. L'arrangement (`clipInstances` : position,
longueur, index de session ; bit 31 pour un clip réservé à l'arrangement) place les mêmes
clips ; une instance plus longue que son clip le fait boucler.

**Un preset ancien ne s'intègre pas tel quel.** Le morceau entier est lu avec la version
de `<song>` ; **un `firmwareVersion` laissé dans un `<sound>` ou un `<kit>` change la
version de lecture de tout ce qui suit** (`tryReadingFirmwareTagFromFile` est appelé par
les lecteurs de son et de kit). Les déclarations de version sont retirées à toute
profondeur, et les conversions que fait la machine en chargeant un preset ancien sont
appliquées :

| avant | conversion |
|---|---|
| c1.2.0 | ancien `mode` d'arpège éclaté en `arpMode`/`noteMode`/`octaveMode` (`off`, `up`, `down`, `both` → arp/up/alt, `random`) ; son FM : `lpfMode`/`hpfMode` éteints |
| 4.0.0-beta | câbles d'expression si aucun câble ne part d'aftertouch, x ou y : aftertouch → volume `0x2A3D7094`, y → lpfFrequency `0x19999990` (FM : y → modulator1Volume `0x1333332C`), rangés après les câbles de même destination |
| 2.1.0-beta | bornes `start/endMilliseconds` → trames (`ms × fréquence / 1000`, entier ; une fin qui dépasse la longueur d'au plus 45 trames vaut la longueur ; inversé : bornes retournées) |
| 1.2.0 | compensation de résonance (`oldResonanceCompensation`, `shiftVolumeByDB` avec son défaut) puis résonance à mi-course ramenée à 0 si le filtre est ouvert ; au niveau du kit, la règle du passe-haut teste la résonance du **passe-bas** (comme le firmware) |

Polyphonie numérique (`0`, `2`) réécrite en clair ; `<compressor>` renommé
`<sidechain>` (les deux sont lus) ; `maxVoices="0"` — que les premiers presets générés
écrivaient pour les sons non polyphoniques — remis à 8, la valeur que la machine écrit pour
**tous** ses sons (94 sur 94 dans les morceaux de la carte, legato et auto compris) et
qu'elle lirait comme un plafond de zéro voix (`AudioEngine::solicitVoice`).

**Mesure.** Chaque instrument des six morceaux c1.2.1 a été reconstruit depuis son preset
d'origine et comparé à ce que la machine a écrit : TB01 (3.1.5) dans `DEFAULT.XML`
ressort **à l'identique** ; le TR-808 sans version de `SONG1.XML` aussi pour ce qui
dépend des conversions — bornes à la trame près, résonances, câbles. Les écarts restants
sont des retouches de l'utilisateur (valeurs de potentiomètre, multiples de 2^25 ;
automatisations ; types d'oscillateur changés).

**Notes.** Positions et durées en ticks du morceau (24 par double-croche) ; vélocités en
pourcentage ramenées à 1–127 comme `Pattern.to_notes` ; notes triées, coupées au bout
du clip, chevauchements raccourcis. `fold` replie une partie sur sa plus courte boucle
exacte (période qui divise la longueur, aucune note à cheval) : les accords d'une
progression de quatre mesures sur une section de seize tiennent dans un clip de quatre.
Une crash à l'entrée d'une section au sommet empêche ce repli : la batterie de cette
section garde sa longueur entière (32 mesures pour un thème techno), plutôt qu'une
boucle d'une mesure qui frapperait la crash à chaque tour.
Un clip de synthé n'est « dans la gamme » (`inKeyMode="1"`) que si toutes ses notes y
sont ; un clip de kit l'est toujours, comme les écrit la machine.

**Non-destruction.** `write_song` simule sans `apply` et rend le plan (fichier, tempo,
instruments, clips, sections, échantillons absents, bornes non converties). Le fichier
est toujours **nouveau** : nom assaini, numéroté s'il est pris (`Essai 2`), jamais
`DEFAULT` (le morceau de départ de la machine) ; un fichier apparu entre la simulation et
l'écriture n'est pas remplacé.

**Non vérifié sur la machine.** Tout ce qui précède vient du code du firmware et des
fichiers de la carte ; aucun morceau écrit ici n'a encore été chargé sur le Deluge.

### 4.32 `delugeapp/core/delugesysex.py` — ce que le firmware dit en SysEx

Lu dans le code de la machine (`release_1_2_1` : `io/midi/midi_engine.cpp`,
`hid/hid_sysex.cpp`, `util/pack.c`), puis vérifié sur elle.

```python
DELUGE_ID = b"\x00\x21\x7b\x01"
CMD_PING = 0x00; CMD_POPUP = 0x01; CMD_HID = 0x02; CMD_DEBUG = 0x03; CMD_PONG = 0x7F
OLED_WIDTH = 128; OLED_HEIGHT = 48; OLED_BYTES = 768
DISPLAY_FULL = 0; DISPLAY_FULL_RLE = 1; DISPLAY_STREAM = 2; DISPLAY_STREAM_FORCE = 3
STREAM_SECONDS = 2.0
def identity_request() -> bytes            # F0 7E 7F 06 01 F7
def ping(token=0) -> bytes                 # le pong rend le même octet
def popup() -> bytes                       # « HELLO SYSEX », un instant
def display_request(mode=DISPLAY_STREAM_FORCE) -> bytes   # mode 4 : ValueError
def seven_segment_request() -> bytes
def parse(message) -> Identity | Pong | OledFrame | OledDelta | SevenSegment
                      | DebugText | None
class OledScreen: pixels, frames, complete ; apply(event), clear(),
                  pixel(x, y), lit_count(), text()
pack_8bit_to_7bit / unpack_7bit_to_8bit / pack_8to7_rle / unpack_7to8_rle
```

* **Lecture seule.** Le mode 4 (`swapDisplayType`) change le type d'écran de
  la machine : `display_request(4)` lève, il ne part jamais.
* **L'écran** : 128 × 48, six pages de huit lignes, 128 octets par page, bit
  0 = pixel du haut. Une différence porte un début et une longueur en blocs
  de huit octets.
* **Le firmware c1.2.1 n'ouvre pas ses fichiers en USB** : pas de transfert
  par SysEx, la carte reste le seul chemin pour les fichiers.
* Les tests gardent **des octets venus de la machine** — l'image « SYNTH /
  TB01 » (110 octets) et la réponse d'identité : un portage fautif et des
  vecteurs qu'il aurait produits seraient d'accord entre eux. Notre codeur
  redonne exactement les 110 octets émis.

### 4.33 `delugeapp/core/delugefiles.py` — la carte, par le câble USB

Le firmware **1.3** ouvre sa carte au PC par SysEx
(`storage/smsysex.cpp`) ; la 1.2.1 non. Lu dans le code, puis mesuré sur la
machine de l'utilisateur, mise à jour pour l'occasion.

```python
BLOCK = 1024; MAX_INCOMING = 1024; DIR_LINES = 25; MAX_PATH = 256; TIMEOUT = 5.0
READ_RATE = 155 Kio/s; WRITE_RATE = 60 Kio/s; READ_AHEAD = 2; WRITE_AHEAD = 2  # mesurés
STOPPED = -2; NOT_CONNECTED = -3          # codes du client, à côté des FRESULT
def fat_stamp(epoch) -> (date, heure)     # FAT, heure locale, 2 s
def from_fat(date, heure) -> float
def result_text(code) -> str              # FRESULT, dans la langue de l'interface
def cable_time(read_bytes=0, write_bytes=0) -> str   # « environ 7 min »
@dataclass(frozen=True)
class CardEntry: name, size, date, time, attr ; is_dir, stamp, mtime, addressable
class FileError(OSError): code, path
class DelugeFiles(send, timeout=5.0):
    feed(data, arrived) -> bool           # branché sur MidiIn.set_sysex_tap
    probe(timeout=1.5) -> bool            # ping JSON ; la 1.2.1 se tait
    open_session(tag) -> int              # numéros de message réservés
    listdir(chemin) / exists(chemin) / walk(chemin, skip, progress)
    read(chemin, progress) -> bytes       # deux demandes en vol
    write_new(chemin, data, mtime, progress)  # jamais sur un nom pris
    replace(chemin, data, mtime, progress)    # sans fenêtre de perte
    mkdir / rename / delete / touch
    stop_check: Callable[[], bool] | None # consulté entre deux blocs -> STOPPED
```

**Deux lectures d'avance, pas plus.** La machine met chaque SysEx de fichiers reçu en
file (`smSysex::sysexReceived`, `deluge::deque`) et les traite un à un toutes les
0,2 ms (`handleNextSysEx`, tâche répétée) : envoyer la demande suivante sans attendre la
réponse est prévu. Mais elle **jette en silence** ce qui dépasse 1 024 paquets USB en
attente d'envoi (`ConnectedUSBMIDIDevice::bufferMessage`, `MIDI_SEND_BUFFER_LEN_RING`), et
une réponse de lecture de 1 024 octets en occupe environ 410 : deux tiennent, trois
pourraient se perdre. Mesuré sur la machine, lecture seule : 126 à 129 Ko/s une demande
à la fois, **154 à 160 Ko/s** avec deux, contenus identiques, aucune perte.

**L'écriture garde deux blocs en vol** (`WRITE_AHEAD`, `_write_blocks`). Un SysEx de
1 000 octets met 11 ms du PC à la machine, un bloc d'écriture de 848 octets 18 en tout :
les 7 ms restantes (travail de la carte, réponse) se chevauchent avec l'envoi suivant.
La machine range les requêtes dans une file dynamique (`SysExQ`, une `deque`) et les
traite dans l'ordre. **Mesuré le 22 octobre 2026**, avec son accord, dans un dossier
neuf ensuite retiré : six fichiers de 150 Ko aléatoires, modes alternés, tous relus
identiques — **48 et 50 Ko/s un bloc à la fois, 63 et 61 avec deux, 61 et 61 avec
trois**. Deux, donc.

**S'arrêter entre deux blocs.** `stop_check` est consulté avant chaque bloc lu ou écrit
et à chaque dossier parcouru : un fichier de 8 Mo met trois minutes à monter, et l'on
ne joue pas sur le Deluge pendant qu'on écrit sur sa carte. Une écriture interrompue
retire son temporaire de la carte ; l'original n'a pas bougé. Plus de port (câble
débranché) : `NOT_CONNECTED`, aussitôt, sans attendre cinq secondes de délai.

Protocole : requête `F0 00 21 7B 01 04 <msgId> <JSON> [00 <7 bits>] F7`,
réponse en `05` (en `04`, numéro 0, pour `session`). Le JSON de la machine
n'échappe rien.

**Ce que le code de la machine impose — et que ce module s'interdit :**

* `open` en écriture **écrase** (`FA_CREATE_ALWAYS`) : on n'ouvre en
  écriture qu'un nom temporaire neuf (`~DCxxxx.TMP`), puis `rename`, que la
  machine refuse sur un nom pris (`FR_EXIST`) ;
* `move` et `copy` **écrasent** la destination quand le renommage échoue :
  jamais envoyés (un test le vérifie face au simulateur, qui les imite) ;
* un SysEx **reçu** de plus de **1 024 octets** est abandonné sans réponse
  (`incomingSysexBuffer[1024]`) : un bloc d'écriture de 1 024 octets codés
  en faisait 1 230, et restait sans réponse. Les blocs écrits sont taillés
  pour tenir (848 octets) ;
* le bit 7 des noms se perd en route (le « è » de « dièse », 0x8A, arrive
  en 0x0A) : lecture tolérante, nom abîmé mis à part (`unreachable`) ; un
  nom non ASCII n'est jamais envoyé ;
* **la machine n'a pas d'horloge** : ce qu'elle enregistre porte la date
  nulle.

> **Mesuré sur la machine** (firmware 1.3.0, 18 octobre 2026). Ping 1 ms ;
> une page de dossier 5 à 17 ms ; toute la carte (4 318 fichiers, 182
> dossiers) parcourue en 3,6 s ; lecture 113 à 128 Ko/s, écriture 45 Ko/s ;
> contenus relus identiques octet pour octet. Essai d'écriture accordé par
> l'utilisateur, dans un dossier neuf retiré ensuite : fichier neuf,
> relecture, refus d'écrire sur un nom pris (l'original intact),
> remplacement sans temporaire laissé, datation — tout vérifié.

### 4.34 `delugeapp/core/cardsync.py` — la copie de travail

```python
META_DIR = ".noctiluca"; MANIFEST = META_DIR + "/synchro.json"
LEGACY_META_DIR = ".deluge-companion"   # l'ancien nom : is_junk, repris par adopt_legacy_meta
def adopt_legacy_meta(root) -> bool    # renomme l'ancien dossier s'il est seul
EXCHANGES = META_DIR + "/echanges.json"; BACKUP_STATE = META_DIR + "/sauvegarde.json"
MAX_EXCHANGES = 200; MAX_NAMED = 300
def is_junk(rel) -> bool              # corbeilles, Spotlight, ._*, temporaires
                                      # (~DC*, .noct-tmp, .dc-tmp, .tmp~, *.xxxxxxxx.tmp),
                                      # .bak et _BACKUP/ : restent sur le PC
def scan_local(work) -> dict[str, LocalFile]
def load_manifest(work) / save_manifest(work, records)
class UsbCard(files, should_stop=None) / FolderCard(root)   # par USB, ou un dossier
    walk() / walk_folders(folders)        # toute la carte, ou ces dossiers
def plan_sync(card, local, manifest, backup=None) -> SyncPlan
def changed_folders(work) -> [dossier]   # créés, modifiés, supprimés ici
def plan_folders(card, local, manifest, folders) -> SyncPlan   # scope = folders
def merge_plans(partial, previous) -> SyncPlan   # garde ce qui attend ailleurs
def parent_folder(rel) -> str
def apply_plan(plan, transport, work, manifest, *, allow_card_deletes=False,
               progress=None, should_stop=None) -> SyncResult
SyncResult: done, errors, renamed, stopped, items[(nature, chemin)], lost
def pending_changes(work) -> [(chemin, taille)]       # ce qui attend le Deluge
@dataclass class Exchange: when, reason, seconds, received, sent, conflicts,
                           removed, deleted, errors, counts, stopped ; summary()
def exchange_of(result, reason, seconds) -> Exchange
def record_exchange(work, exchange) -> bool           # rien si l'échange est vide
def load_exchanges(work, limit=None) -> [Exchange]    # le plus récent d'abord
def recent_arrivals(work, limit=12, since=0) -> [(instant, chemin)]
def update_backup(work, backup, apply=False, progress, should_stop) -> BackupUpdate
def backup_state(work, backup=None) -> {"updated", "same"}
SyncPlan.actions: Action(kind, rel, size, date, time, on_card, source)
    kind ∈ adopt | copy_backup | pull | push | conflict | delete_local | delete_card
```

Synchronisation **à trois voies** — la carte, la copie, le manifeste de la
dernière fois :

* changé sur la carte seulement -> **reçu** ; dans la copie seulement ->
  **envoyé** (`write_new` si la carte ne l'a pas, `replace` sinon) ;
* changé des deux côtés -> **conflit** : la version du Deluge garde le nom,
  celle du PC devient « … (PC) » des deux côtés ; rien n'est écrasé ;
* supprimé sur le Deluge -> retiré de la copie, **dans son historique**
  (`.noctiluca/historique/<date>/`) ;
* supprimé sur le PC -> **proposé** (`needs_consent`), jamais fait sans
  `allow_card_deletes` ;
* disparu des deux côtés -> oublié du manifeste.

**La première fois**, la copie se bâtit face à la carte depuis la
sauvegarde : même chemin, même taille, date décalée d'un fuseau constant ->
copié localement (`copy_backup`). Mesuré : 4 295 fichiers sur 4 318 à
exactement −7 200 s (une copie faite sur un Mac) ; la sauvegarde comptait
en plus 4,2 Go de corbeilles et d'index de macOS. Copie de travail créée
face au vrai Deluge, en isolement et sans rien écrire sur la carte :
2 734 fichiers repris, 23 reçus par USB, **52 s** ; 2 757 fichiers à la
bonne taille, 15 tirés au hasard relus identiques ; sauvegarde inchangée.

**Ce que la sauvegarde a seule** (`SyncPlan.backup_only`, `backup_music()`)
n'est jamais repris d'office — un fichier supprimé exprès sur le Deluge
reviendrait —, mais **proposé** à la création de la copie de travail, pour
la musique seulement (morceaux, presets, kits, échantillons) ;
`take_from_backup` le recopie dans la copie, d'où la synchronisation
l'envoie. Mesuré chez l'utilisateur : `KITS/COMPAGNON 1.XML`, créé par
l'application **dans la sauvegarde** le 15 octobre, jamais arrivé sur la
carte ; les quatre autres (ancien firmware, réglages déplacés par la 1.3,
`README.txt`) restent dans la sauvegarde.

**Reconnaître ce que le Deluge réécrit** : il date tout à zéro ; après
chaque réception d'un fichier à date nulle, l'application le **date** sur
la carte (métadonnée seule). Une réécriture par la machine le remet à zéro :
le changement se voit sans relire le contenu.

**La sauvegarde** ne change que par `update_backup(..., apply=True)` :
ajouts, remplacements (l'ancienne version gardée dans
`<sauvegarde>/.noctiluca/remplaces/<date>/`), **aucune
suppression** — ce que la carte n'a plus reste dans la sauvegarde.

**Ne relire que ce qui a bougé.** Le plan comparait le contenu de chaque fichier commun :
1,4 Go lus à chaque fois, **11,3 s à froid et 3,4 s ensuite** chez l'utilisateur — dans
le fil de l'interface. Un fichier vérifié identique est désormais retenu dans
`BACKUP_STATE` (taille et date des deux côtés) et n'est relu que si l'un d'eux bouge ;
la mémoire ne vaut que pour la sauvegarde qu'elle nomme. `updated` garde la date de la
dernière mise à jour faite par l'application.

**Ce qui attend, ce qui a voyagé.** `pending_changes` compte, sans le câble, ce que la
prochaine synchronisation enverrait (0,11 s sur les 2 758 fichiers). Chaque
synchronisation qui a fait quelque chose est gardée (`record_exchange`) : ce qui est
reçu, envoyé, changé des deux côtés, retiré, supprimé avec accord, les erreurs, la
durée — les noms jusqu'à `MAX_NAMED` par échange, les nombres toujours. Une
synchronisation qui n'a rien fait (celle du retour dans la fenêtre, le plus souvent)
n'est pas gardée. `recent_arrivals` en tire la musique reçue du Deluge encore présente.

**S'arrêter proprement.** `apply_plan` s'arrête sur `STOPPED` (demandé : la machine
joue, la fenêtre se ferme) sans compter d'erreur, et sur `NOT_CONNECTED` ou deux délais
dépassés de suite (`lost`) au lieu d'attendre cinq secondes par fichier restant. Ce qui
est fait reste au manifeste. Un conflit écrit d'abord la version du PC sur la carte, puis
la copie locale : un arrêt entre les deux ne laisse rien de local à moitié fait.

> **Mesuré** (18 octobre 2026) : le manifeste de l'utilisateur dit que les dix presets
> `rephazer` réparés dans la copie de travail sont partis sur la carte à 14 h 53 ; son
> journal n'en disait rien. Les échanges s'y écrivent désormais (`ui/cardwork.py`).

### 4.35 `delugeapp/core/cardimport.py` — envoyer au Deluge

Depuis que la carte reste dans la machine, l'Explorateur ne l'atteint plus : ce module
pose sur la carte de l'application — la copie de travail, d'où la synchronisation
l'envoie, ou une carte dans un lecteur — les sons, presets, kits, morceaux et packs du PC.

```python
CARD_DIRS = ("SAMPLES", "SYNTHS", "KITS", "SONGS")
def card_name(nom) -> str                 # ASCII, sans interdit FAT32, jamais tronqué
def card_path(rel) -> str
def scan_sources(chemins, progress=None, should_stop=None) -> ImportScan
ImportScan: found [Found(path, size, kind, pack_rel, loose_rel, problem, fixable, refs)],
            ignored [(chemin, raison)], junk, stopped ; has_loose_samples
def card_files(racine) -> {clé : (chemin, taille)}
def sample_folders(racine, depth=2) -> [str]           # SAMPLES, SAMPLES/DRUMS…
def plan_import(scan, card_root, dest="SAMPLES", existing=None) -> ImportPlan
ImportPlan: items [ImportItem(source, rel, kind, size, action, reason, original)],
            ignored, junk, dest, missing {xml : [réfs]}, retarget {xml : {ancienne : nouvelle}}
    action ∈ copy | convert | same | kept | refused ; to_copy, bytes_to_copy(),
    cable_time(), summary(), to_text(), counts(), empty
def apply_import(plan, sd, progress=None, should_stop=None) -> ImportResult
ImportResult: written, converted, errors, stopped ; summary()
```

**Où va chaque fichier.**

* un dossier déposé qui **a la forme d'une carte** — un enfant `SAMPLES`, `SYNTHS`,
  `KITS` ou `SONGS`, cherché jusqu'à deux niveaux (« TJ SYNTHS/SYNTHS ») — garde ses
  chemins : ses presets les citent ;
* le reste est **en vrac** : les sons vont sous le dossier de destination (`SAMPLES` par
  défaut, celui choisi dans l'arbre de la page Échantillons, ou celui du dialogue), en
  gardant le nom du dossier déposé ; un preset (`<sound>`) va dans `SYNTHS`, un kit
  (`<kit>`) dans `KITS`, un morceau (`<song>`) dans `SONGS` ;
* un XML d'une autre racine (réglages de la machine), un MP3, un fichier MIDI, la
  documentation, un firmware : **restent sur le PC**, avec leur raison ;
* `._*`, `.DS_Store`, `__MACOSX`, les `.reapeaks` et `.asd` : écartés sans un mot.

**Rien d'existant n'est remplacé.** Un fichier identique, octet pour octet, est « déjà
sur la carte » ; un homonyme différent fait numéroter le nouveau (« Kick 2.wav ») — sauf
dans un pack, où la carte garde le sien (« laissé tel quel »), le dire valant mieux
que casser les chemins des presets. La copie ouvre un fichier **neuf** en exclusif : un
fichier apparu entre le plan et la copie n'est pas écrasé. La sauvegarde, en lecture
seule, refuse (`PermissionError`).

**Les noms passent par le câble.** Le bit 7 s'y perd (mesuré) : `card_name` translittère
(« Été » -> « Ete »), remplace les interdits de FAT32 par « _ », retire point et espace
finaux, évite les noms réservés de Windows, et ne tronque rien — sauf un chemin au-delà
de 240 signes. Dans un pack, **les presets suivent** : leurs références aux fichiers
renommés sont réécrites dans la copie (`retarget`).

**Ce que la machine refuserait** (§1.8) n'est pas copié tel quel : converti par
`wav.convert` dans un dossier temporaire hors de la carte, revérifié, puis copié ;
refusé avec sa raison quand ce n'est pas réparable. Un preset dont un échantillon
resterait introuvable est signalé (`missing`).

> **Mesuré** sur les deux packs téléchargés de l'utilisateur, face à sa copie de
> travail, en simulation : « TJontheRoad Delugetions Free Pack » — 77 fichiers,
> 18,3 Mio, environ 7 min par le câble, 6 parasites écartés, ses 36 presets dans
> `SYNTHS` ; « postsolarpunk Multisamples » — 1 094 fichiers, 271 Mio, **environ
> 1 h 43** par le câble, ses 766 références toutes résolues. Lecture des en-têtes et
> plan : 0,02 à 0,27 s.

### 4.36 `delugeapp/core/variation.py` — les variations d'un clip

```python
MELODIC: dict[str, str]   # rythme, notes, plus, moins, réponse, octave, fin (N_)
DRUMS: dict[str, str]     # ornements, remplissage, légère, cassure, doublée,
                          # demi-temps, montée (N_)
def vary_part(events, how, *, part="Mélodie", bars=0, chords=None, root=None,
              scale="", seed=None, genre="", mono=False) -> list[NoteEvent]
def vary_drums(pattern, how, *, genre="", seed=None) -> rhythm.Pattern
def similarity(a, b) -> float        # mêmes notes aux mêmes instants (Jaccard)
def kinship(a, b) -> float           # ½ attaques + ½ (attaque, classe de hauteur)
def drum_similarity(a, b) -> float
def clean_part(events, total_steps, mono=False) -> list[NoteEvent]
```

Mesuré sur les 136 morceaux de l'utilisateur : **400 pistes sur 472 n'ont qu'un clip**, la
moitié des morceaux qu'une section. Ce qui manque pour passer de la boucle au morceau, ce
sont les variations. Règles, toutes couvertes par `tests/test_atelier.py` :

* **dans la gamme** — une note ajoutée ou déplacée en est toujours. La quinte d'une basse
  est celle de l'accord si elle est dans la gamme, sinon la quinte diatonique (avant :
  94 notes sur 6 225 sortaient de la gamme) ;
* **apparentée** — `kinship` reste au-dessus d'un seuil. `similarity` valait **0,00**
  pour toute variation « octave », qui est pourtant la même ligne : d'où `kinship`, qui
  compare les hauteurs à l'octave près (1,00 pour ces variations). Le rythme ne déplace
  que **40 %** des attaques (une contretemps décalée presque entière n'avait plus que
  0,19 de parenté) ;
* **jouable** — pas de note qui en chevauche une autre de même hauteur
  (`NoteRow::readFromFile` l'ignorerait), une partie mono reste mono ;
* une variation de batterie qui ne change rien (un motif sans charleys à doubler) retombe
  sur `rhythm.variation`, les ornements ;
* **reproductible** — même graine, même variation.

### 4.37 `delugeapp/core/songinsert.py` — compléter un morceau sans le réécrire

```python
MIN_FIRMWARE = "c1.2.0"
def read_target(sd, rel) -> SongTarget        # .ok, .reason, .max_sections, .free_sections()
@dataclass
class NewClip: track: int; section: int; rows: dict[int, list[Note]] = {}; length: int = 0
               name: str = ""; new_track: int = -1; copy_of: int | None = None
def next_version(sd, stem) -> str             # « Cool1 5 » après « Cool1 4 »
def plan_insert(sd, target, new_tracks, clips, repeats=None, name="") -> InsertPlan
def verify(original: bytes, plan) -> str      # "" : la preuve tient
def write_insert(sd, plan, apply=False)       # création exclusive ("xb")
```

La règle de non-destruction interdit de réécrire un morceau ; ce module n'en réécrit
aucun. Il écrit un **fichier neuf**, l'original **octet pour octet** plus des ajouts,
placés par un lecteur d'octets (pas d'aller-retour XML) :

* les pistes neuves à la fin de `<instruments>` ; les clips neufs à la fin de
  `<sessionClips>`, jamais au milieu (les `clipInstances` désignent les clips par rang) ;
* une copie d'un clip du morceau dans une section neuve : ses attributs et ses enfants
  recopiés, son numéro de section changé, l'automation longue réduite à sa première
  valeur ; les rangées d'un kit suivent `drumIndex`, pas leur ordre (l'utilisateur a pu
  les déplacer) ;
* `numRepeats` des sections **neuves** seulement — 0 vaut « Repeats: infinite » sur la
  machine (`SessionView::drawSectionRepeatNumber`), et le plan dit « répétée sans
  fin » ;
* les notes au format du morceau (`note_blob_tag`, §1.6), la mesure à
  `96 << inputTickMagnitude`.

**La preuve** (`verify`) : retirer les ajouts et défaire les remplacements redonne les
octets d'origine, et le fichier se relit avec chaque élément d'origine identique. Une
preuve qui échoue, rien n'est écrit. Refusés, avec leur raison : un fichier qui n'est pas
un morceau, le format 2.x, un firmware antérieur à `c1.2.0` ou officiel (3.x, 4.x), un
morceau vide. En disposition grille (73 morceaux sur 136), une case piste × section ne
montre qu'un clip : un clip neuf d'une piste qui y joue déjà est refusé et signalé. Le
firmware c1.2.1 connaît 12 sections, la 1.3 en connaît 24 (`kMaxNumSections`).

> **Mesuré** sur des copies de 83 morceaux c1.x réels : chaque insertion prouvée,
> relue par `Song.load`, les seuls refus voulus
> (anciens firmwares, presets rangés dans SONGS). Six échecs tenaient aux noms de
> version accentués (« D dièse Major 3 ») : `next_version` translittère comme l'envoi
> par câble (`cardimport.card_name`). Empreintes de la copie de travail inchangées.

### 4.38 `delugeapp/core/atelier.py` — le projet du compositeur

```python
KINDS = {"kit": N_("Kit"), "synth": N_("Synthé"), "midi": "MIDI", "cv": "CV"}
PARTS = ("Batterie", "Basse", "Accords", "Arpège", "Mélodie")
@dataclass
class Style: genre="techno"; bpm=0.0; root=57; scale="mineur"; ambiance=""; color=""
             macros={six curseurs: 0.5}; seed=1        # tempo(), mood(), options()
class AtelierClip: key; bars=4; events=[]; pattern=None; origin=N_("généré"); parent="";
                   seed=0; existing: int | None       # rang du clip dans le morceau d'origine
class AtelierTrack: uid; kind; part; name=""; channel=1; options; preset; kit; clips;
                    existing: dict | None
class AtelierSection: name; kind="montée"; bars=16; cells: {uid: clé}; existing: int | None
class Project: style; progression; tracks; sections; song_rel=""; song_name="";
               song_firmware=""
def add_track(project, kind, part="", *, channel=1, sd=None, lib=None, seed=None,
              clip=True) -> AtelierTrack
def generate_clip(project, uid, bars=None, seed=None) -> AtelierClip
def vary_clip(project, uid, key, how, seed=None) -> AtelierClip      # toujours un clip neuf
def set_cell / add_section / remove_section / move_section / default_sections
def new_project(style, kinds=None, *, sd=None, lib=None, structure=True) -> Project
def sound_variations(project, uid, n=8, seed=None) -> list[synthgen.Variant]
                                       # un son retouché les garde (§4.40)
def clip_parts / section_parts(project, index, max_bars=8)   # pour l'écoute
def live_notes(project, uid, key, kit_root=36) -> (notes, steps)   # pour play_synced
def to_song_spec(project, name, sd=None, lib=None)           # morceau neuf (§4.31)
def infer_progression(events, root, scale, bars) -> list[dict]
def from_song(song, sd=None) -> Project
def insertion_plan(project, sd, lib=None, name="") -> (InsertPlan, remarques)
```

* **Le style** est commun à tous les sons : les six curseurs du générateur valent pour
  chaque synthé du morceau, c'est ce qui les fait sonner ensemble.
* `default_sections` suit `sketch.plan` du genre ; la batterie y est légère pour une intro
  ou une fin, cassée pour une cassure, ornée pour un sommet ; au second sommet, la
  mélodie prend sa réponse et la basse sa version « plus ».
* `from_song` regroupe les clips en pistes (nature, nom, dossier, canal), nomme les
  rangées d'un kit par `drumIndex`, garde les sections du morceau (`existing`) et devine
  chaque partie clip par clip. `infer_progression` choisit, mesure par mesure, l'accord
  — triade ou septième — qui couvre le plus de notes ; à égalité, le plus simple (sans les
  septièmes, Fmaj7 était lu la mineur).
* `insertion_plan` laisse les sections du morceau telles quelles : elles reçoivent les
  clips des **pistes neuves**, et ceux d'une piste qui n'y jouait rien ; les sections
  neuves prennent des numéros libres, et les clips du morceau qu'elles reprennent y sont
  recopiés (`copy_of`).
* `songwriter` gagne `midi_track(channel, name="")` et `cv_track(channel, name="")` :
  `<midi channel="N-1" suffix=…>` et `<cvChannel channel=…>`, le clip portant
  `midiChannel` ou `cvChannel` et un arpégiateur sans `soundParams`, comme les écrit la
  machine.

### 4.39 `delugeapp/core/paramlaws.py` — les lois des réglages du Deluge

```python
SAMPLE_RATE = 44100
def unit(display) -> u            # affichage 0..50 -> -1..+1 (25 = 0)
def raw_unit(value) -> u          # entier du fichier -> -1..+1 (0x80000000 = -1)
def exp_range(name) -> float      # octaves par unité : 5,6 coupure, 6 attaques, 4 hauteurs, 8 sinon
def lpf_hz(octaves) / hpf_hz(octaves)     # 602 Hz / 805 Hz au réglage 25, 20 214 Hz au plus
def lfo_hz(octaves)               # 1,25 Hz au réglage 25 (aussi le mod FX)
def attack_seconds(octaves)       # 0 quand le firmware saute l'attaque
def decay_seconds(units) / release_seconds(units)   # releaseRateTable64
def glide_seconds(display)        # portamento ; 0 = coupé
def attack_curve(x) / decay_curve(x)      # (2^(4(1-x))-1)/15, (2^(8(1-x))-1)/255
def volume_gain(f) / linear_level(f) / sustain_level(f) / ladder_resonance(f)
def velocity_source(v) / note_source(n) / envelope_source(level)    # bipolaires
def to_polarity(value, source, polarity="")    # sans attribut : bipolaire
def cable_strength(amount) / cable_octaves(v, a, destination, source) / cable_factor(v, a)
def unison_cents(detune, voices)  # de -detune/2 à +detune/2
PARAM_CLASS / param_class(name)   # volume, linear, hybrid, exp (param.h)
```

Chaque loi cite son origine dans le firmware (docstring du module). Les règles qui
changent ce qu'on entend :

* **un paramètre exponentiel** vaut `neutre · 2^(u·étendue + Σ câbles)` : une octave par
  2²⁶ (`getExp`) ; un câble y ajoute `v·a·8` octaves, et `v·a·|a|·4` vers une hauteur ou
  le temps du delay (`getModifiedPatchCableAmount`), `× 1/√2` vers la hauteur générale ;
* **un paramètre de volume** vaut `((1 + u)·Π(1 + v·a))²` (`getFinalParameterValueVolume`) :
  le réglage 25 sonne 12 dB sous le 50 ; **un paramètre linéaire** vaut `(1 + u)·Π(1 + v·a)` ;
* **les sources** : enveloppe `2·niveau − 1`, vélocité et note `(x − 64)/64`, LFO ±1,
  *random* tiré une fois par note (`voice.cpp:163`), aftertouch 0..1 ; un câble lu sans
  `polarity` est bipolaire (`patch_cable_set.cpp:834`), `polarity="unipolar"` ramène la
  source dans 0..1 — `PatchCable.polarity` le lit et l'écrit ;
* **les enveloppes** : chaque étape dure `2²³ / vitesse` échantillons ; l'enveloppe 1
  multiplie le volume, linéairement (`voice.cpp:986`) ; le glissé ne joue pas en legato.

Les tables du firmware ont des formes exactes, recalculées ; seule `releaseRateTable64`
est reprise telle quelle (65 valeurs). Vérifié contre un portage entier : moins de 0,01 %
d'écart sur les coupures, 0 % sur decay et release (le firmware tronque les vitesses
lentes : 3,83 devient 3 au réglage 50), moins de 0,8 % sur les attaques
(`TestLoisDuFirmware`, `TestEcouteFidele`).

### 4.40 `delugeapp/core/soundedit.py` — modifier un son à la main

```python
@dataclass(frozen=True)
class Control: key; label (N_); section (N_); kind="knob"|"choice"; minimum=0;
               maximum=50; bipolar=False; choices=((valeur, N_), …); tip (N_)
SECTIONS = ("Voix", "Oscillateurs", "Filtres", "Enveloppes", "LFO", "Effets")
CONTROLS: tuple[Control, ...]        # 56 réglages
def value(sound, key) / set_value(sound, key, valeur)   # cran ou choix
def describe(sound, key) -> str      # « 1,8 s », « 237 Hz », « -12,0 dB », « centre »
def visible(sound, key) -> bool      # modulateurs en FM seulement ; formes hors FM
CABLE_SOURCES / CABLE_DESTINATIONS
def describe_cable(cable) -> str     # « ±4,0 octaves », « ±0,34 demi-ton », « ×0,00 à ×4,00 »
def add_cable / set_cable / remove_cable
def copy_sound(sound) / differences(avant, apres) -> list[str]
def carry_edits(depart, retouche, variante) -> Sound   # la variante du son retouché
```

Clés : un paramètre patché sous son nom de fichier (`lpfFrequency`), un champ du modèle
sous un nom pointé (`osc1.transpose`, `env2.decay`, `lfo1.sync`, `unison.detune`,
`delay.sync`), ou un champ simple (`mode`, `polyphonic`, `lpf_mode`, `hpf_mode`,
`mod_fx_type`, `clipping`). Les crans sont ceux de l'affichage de la machine ;
`describe` passe par `paramlaws` (§4.39) — décrire et entendre suivent la même loi.

Bornes des menus du firmware (`gui/menu_item`) : saturation 0 à 15
(`fx/clipping.h`), unisson 1 à 8 voix, désaccord et étalement 0 à 50. Passer en FM éteint
les deux filtres et en revenir les rallume (`Sound::setSynthMode`) ; un `hpfMode` absent
vaut `HPLadder`. « Note » est déjà traduit « Rating » ailleurs : la source s'appelle
« Note jouée ».

`atelier.edit_sound(project, uid, sound)` donne le son retouché à une piste neuve de
synthé (`AtelierTrack.edited`) ; une piste du morceau d'origine refuse — compléter le
morceau ne réécrit rien de ce qu'il contient. `regenerate_sound` et un preset de la carte
effacent le drapeau ; `adopt_sound` le prend de la variante (`Variant.retouched`). Vérifié
par le fichier : une coupure à 44, un release à 30 et un câble `polarity="unipolar"` se
relisent dans le `<soundParams>` du clip écrit (`TestLesReglagesDuSon`).

**Les variantes d'un son retouché gardent les retouches** (demande du 23 octobre 2026).
`sound_variations` refait le son de départ — `generate(options)`, arpégiateur éteint,
identique au preset de la piste dans 114 sons sur 114 (six genres, six graines) — puis
`carry_edits(depart, retouche, variante)` reporte sur chaque variante ce qui sépare le
son retouché du son de départ :

* un réglage tourné l'est d'autant : `variante + (retouche − depart)`, dans les bornes
  du menu ;
* un choix (forme, type de filtre, calage, polarité) reste le vôtre, sauf si la variante
  change ce choix-là — « Autre filtre » change le filtre, c'est ce qu'on lui demande ;
* les câbles, appariés par `(source, destination, rang)` : ajouté à la main, il reste ;
  retiré à la main, il le reste ; sa profondeur retouchée l'est d'autant ; retiré par la
  variante, il disparaît.

Passer en FM éteint les filtres : quel que soit l'ordre des réglages, un filtre que la
variante tire reste éteint (vérifié en mettant le moteur en premier, puis en dernier :
même résultat). Une variante que les retouches rendent identique au son de la piste est
écartée et la suivante prend sa place (douze candidates : sept aspects, cinq curseurs).
Les variantes prennent le nom donné à la main, numéroté à partir de 2. Mesuré sur 114 sons :
huit variantes chaque fois, aucune retouche perdue.

### 4.41 `delugeapp/core/dsp.py` — le traitement du signal du firmware, porté

Le moteur d'écoute (§4.21) appelle ce module pour tout ce qui fait le son ; `paramlaws`
(§4.39) donne les valeurs des réglages, `dsp` les calcule comme la machine (communautaire
1.3, commit `102cf9f`). Les signaux sont des `float64` **à l'échelle des entiers du
firmware** (±2³¹) : `multiply_32x32_rshift32(a, b)` s'écrit `a * b / 2³²`, et les seuils de
saturation, les plafonds et les rapports de niveau tombent là où ils tombent sur la machine.

```python
SR = 44100; BLOCK = 128                 # paramètres, enveloppes, LFO : une fois par bloc
def table(name) -> np.ndarray            # une table du firmware (data/deluge_tables.npz)
def note_increment(note_code) -> int     # noteFrequencyTable >> (20 − octave)
def sample_increment(note_code, sample_rate) -> int  # noteIntervalTable × (fréquence << 24) / 44 100
CENT_SCALE = 42949672                    # un cent de réglage fin
def fine_tuner(scaled) -> int            # multiplicateur lu dans centAdjustTableSmall, 2³⁰ à zéro
def fine_tune(increment, multiplier) -> int  # (inc × mult) >> 32 << 2
def unison_detuners(detune, voices) -> list[int]   # Sound::setupUnisonDetuners
def adjust_pitch(increment, adjustment) / pitch_adjustment(octaves)  # Voice::adjustPitch
def oscillator(kind, inc_blocks, n, phase0, amp=None, pulse_blocks=None,
               retrig=0xFFFFFFFF) -> (signal, phase)       # Oscillator::renderOsc
def fm_operator(inc_blocks, n, phase0, amp, modulation=None, feedback_blocks=None,
                last=0.0) -> (signal, phase, dernière valeur)
SAMPLE_UNITY = 1 << 24                   # incrément d'un échantillon lu à sa hauteur
def sample_kernel(increment) -> int      # getWhichKernel : noyau 0 à 6 selon la transposition
def read_sample(data, inc_blocks, n, loop=False)  # (n,) ou (canaux, n) ; sinc 16 points
def lpf_config(mode, freq, res, morph=None) -> LadderConfig  # 12dB, 24dB, 24dBDrive
def lpf_process(x, cfg, jitter, state=None) / lpf_response(cfg, freqs)
def hpf_config(freq, res) -> HpfConfig / hpf_process(x, cfg) / hpf_response(cfg, freqs)
def ladder_jitter(n, rng)                # la gigue de coupure, ±0,5 %
def saturate(x, clipping, last)          # getTanHAntialiased(x, 5 + écrêtage) << (écrêtage − 2)
class Envelope                           # envelope.cpp, par bloc
def lfo_blocks(kind, inc_blocks, phase0, rng) / lfo_start_phase(kind, local)
def pan_amplitudes(pan)                  # shouldDoPanning : linéaire, centre à plein niveau
def bitcrush_srr(stereo, bitcrush, srr, post_fx) -> (stereo, post_fx)
def mod_fx(stereo, kind, rate_inc, depth, offset, feedback, post_fx) -> (stereo, post_fx)
def equalizer(stereo, bass, treble, bass_freq, treble_freq)
def delay_samples(rate) / delay(stereo, length, feedback, ping_pong, analog)
@dataclass class ReverbSettings(model=1, room_size=0.6, damping=0.72, width=1.0,
                                hpf=0.0, lpf=1.0, pan=0)  # celle d'un morceau neuf
def reverb(send, settings) -> stereo     # Mutable (1) ; Freeverb (0) ; Digital → Mutable
OUTPUT_GAIN                              # mélange → sortie : 2²⁴ sort à 0,29 de pleine échelle
def output_stage(stereo) -> stereo       # OUTPUT_GAIN et la saturation adoucie du compresseur maître
```

Ce que le portage change à l'oreille, mesuré contre l'ancien moteur :

* **formes d'onde** : les tables du firmware, choisies selon la hauteur (`getTableNumber`) ;
  sous 72 Hz, dent de scie et carré « crus », sans table ; à amplitude égale, le carré sort
  5 dB au-dessus de la dent de scie (l'ancien moteur les normalisait) ; les formes
  « analog » sont les tables relevées par Synthstrom. La largeur d'impulsion d'un carré
  multiplie deux carrés décalés ; celle des autres formes passe par une **synchronisation**
  interne (l'onde court `1 + largeur` fois plus vite et repart à chaque période) — 400 sons
  de la carte s'en servent ;
* **niveaux** : unisson réduit de `1/√n` avant le filtre (au lieu de `1/n` après) ; bruit
  uniforme deux fois plus fort qu'une dent de scie au même réglage (il était 7 dB trop
  bas) ; panoramique linéaire, plein niveau au centre (−3 dB avant) ; un échantillon plein
  sort huit fois plus fort qu'une dent de scie ; le `volume` d'un preset est le volume
  **post-effets** (`Sound::readParamTagFromFile`), il ne pousse pas la saturation ;
* **filtres** : l'échelle à transistors échantillon par échantillon, avec sa rétroaction
  saturée au-delà d'une résonance de 13, sa gigue de coupure et la compensation de niveau
  (×0,5 sans résonance, ×1,25 au réglage 25) ; un filtre fermé est vraiment fermé —
  l'ancien filtrage par blocs FFT laissait fuir l'aigu (une dent de scie filtrée à 59 Hz
  y gardait un centroïde de 3 kHz) ; un son FM d'un firmware antérieur au communautaire
  1.2.0 a ses filtres éteints ;
* **FM** : les deux modulateurs s'additionnent (ou le second passe dans le premier) et
  modulent **les deux** porteuses ; l'indice vaut ±2π au réglage 25 (1,5 rad avant) ; la
  rétroaction est écrêtée à un huitième de période ;
* **effets** : delay de 0,37 s au réglage neutre (0,134 s avant), rétroaction unité au
  réglage 25 (0,5 avant), ping-pong, mode analogique (filtre de 26 coefficients et
  saturation) ; chorus, flanger, phaser du firmware ; égaliseur ; réverbération
  « Mutable » d'un morceau neuf (Freeverb pour un morceau sans modèle) ;
* **échantillons** (depuis la vérification sur la machine, ci-dessous) : un fichier stéréo
  se joue en stéréo, chaque canal au gain d'un mono — les sources mono de la voix sont
  alors recopiées sur les deux canaux (`Voice::render`) ; transposé, il se relit par sinus
  cardinal fenêtré à 16 points (`Interpolator::interpolate`, lecture « smooth » par
  défaut), sur 16 bits, le noyau choisi par bloc selon la vitesse (`getWhichKernel`) ; la
  sortie `t` lit la position `(t + 1)·r − 1`. À sa hauteur exacte, il sort tel quel.

Vérifié contre des transcriptions **entières** du code C (`TestTraitementDuFirmware`) :
l'échelle passe-bas à 6·10⁻⁵ près de la crête, le passe-haut à 2·10⁻⁵, les formes d'onde à
6·10⁻⁸, les impulsions à 4·10⁻⁵ ; la FM à rétroaction garde les mêmes harmoniques à 0,01 dB
près (sa boucle, en flottants, laisse dériver la phase de quelques pour cent). La réponse
de l'échelle linéarisée, calculée en z (`lpf_response`), redonne la réponse impulsionnelle
à 0,01 dB : c'est elle que trace la courbe de filtre de l'interface.

**Vérifié sur la machine** (23 octobre 2026, avec l'accord de l'utilisateur). Un morceau
d'essai, `SONGS/ESSAI ECOUTE.XML`, écrit par le câble : douze clips, un point du traitement
chacun, oscillateurs à phase redémarrée à zéro pour que la forme d'onde se compare
échantillon par échantillon. L'utilisateur en a lancé l'**export de pistes** (vue morceau,
lecture arrêtée : SAVE maintenu + RECORD) ; les WAV, relus par le câble dans
`SAMPLES/EXPORTS/ESSAI ECOUTE/CLIPS/`, sont le canal **MIX** de `Song::renderAudio` : la
somme des sons **avant** réverbération et volume du morceau, ×32 saturé, 24 bits, sans
normalisation — un niveau absolu, comparable au signal sec du moteur divisé par 2²⁶.

| son d'essai | écart de niveau | écart de forme d'onde |
|---|---|---|
| sinus, impulsion, FM à rétroaction, unisson de 4 | 0,00 à 0,01 dB | −75 à −81 dB pendant la note |
| dent de scie en échelle 24 dB, « drive » saturée, enveloppe de filtre | 0,00 à 0,02 dB | −13 à −32 dB, autant que deux rendus entre eux (gigue tirée au hasard) ; harmoniques à ±0,5 dB |
| bruit, passe-haut et passe-bas 12 dB | +0,04 dB | spectre dans la dispersion du hasard (±1 dB grave, ±0,2 dB aigu) |
| kit (48 kHz stéréo, 44,1 kHz mono), piano stéréo transposé | 0,00 dB | −69 à −81 dB |
| delay ping-pong, retour 25 | 0,00 dB | −36 dB, échos calés à l'échantillon sur 6 s |
| chorus | vitesse, profondeur, centre identiques | phase du LFO libre (selon ce que la machine a joué avant) |
| égaliseur, graves et aigus relevés (second export, 4 novembre) | 0,00 dB | −80 dB |
| phaser, flanger | 0,00 dB | −62 et −54 dB, la phase de départ du LFO retrouvée |
| LFO 2 vers la hauteur (vibrato) | 0,00 dB | hauteur à 0,01 Hz près sur tout le cycle |
| réduction d'échantillonnage et de résolution | −0,01 dB | −33 dB au point de départ retrouvé (quantification grossière) |
| sortie audio, Song FX allumé (troisième export) : sinus sec | 0,00 dB | −75 dB, aigus extrêmes compris |
| réverbération « Mutable », pincement et nappe | −0,2 et +0,1 dB | queue à ±1 dB par demi-seconde jusqu'à −125 dB |

Quatre écarts trouvés, corrigés, et retestés contre les mêmes fichiers : l'échantillon
stéréo rendu en mono (le piano d'essai, aux canaux en partie opposés, perdait 5 dB et sa
largeur) ; l'interpolation linéaire (−19 dB sur le piano à l'octave, −33 dB sur la caisse
claire à 48 kHz) ; le temps du delay — l'écho revient à la longueur du tampon **moins un**
(le tampon a 20 cases de plus, l'écriture se fait 20 cases derrière la lecture), sauf au
premier tour, écrit dans un tampon secondaire une case plus loin ; avant, les échos
dérivaient d'un échantillon par répétition ; la hauteur calculée en flottants — la machine
passe les cents, le réglage fin du son et le désaccord d'unisson par `centAdjustTableSmall`
(257 points de 16 bits) en tronquant chaque produit, puis arrondit les réglages de hauteur
à 2⁸ près (`adjustPitch`) : un dixième de cent d'écart, qui faisait dériver un unisson de
−60 à −28 dB en une demi-seconde ; en entiers, −80 dB d'un bout à l'autre. Un cinquième,
au troisième export (Song FX allumé : la machine enregistre après la réverbération et le
compresseur maître, ×32, soit le quart de la sortie) : **l'écoute du PC sortait 4,4 dB trop
fort** — le compresseur maître d'un morceau a un gain de base de 0,85 (`Song::Song`), non
1,35 (valeur par défaut de la classe) — **et un peu trop brillante** : sa saturation adoucie
(`getTanHAntialiased`, 3) moyenne deux échantillons successifs, −1,6 dB à 8 kHz, −7,6 dB à
16 kHz (`output_stage`). Deux pièges de mesure : l'export rend par
fenêtres de **32 échantillons** (`AudioEngine::routine`, rendu hors ligne), là où le jeu
direct en prend de 12 à 128 selon la charge — comparé avec des blocs de 32, le pincement
du delay passe de −0,08 à 0,00 dB ; et les clips s'exportent l'un après l'autre, si bien
que la queue d'un delay sans fin (retour 25 : la machine ne l'abandonne jamais) déborde
sur le clip suivant.

Restent approchés : le glissé (en demi-tons, le
firmware travaille en fréquence), le LFO 1 global (il repart à chaque note), la
compression par son et le sidechain, la taille des fenêtres de rendu (128,
le plafond du jeu direct), et l'abandon d'un delay après quelques répétitions sans son
(`repeatsUntilAbandon`, de 4 à 110 selon le retour : sous −45 dB, inaudible). Le LFO des
effets de modulation et la réduction d'échantillonnage gardent leur phase d'une note à
l'autre sur la machine ; le moteur les fait partir de zéro. **Non vérifiés sur la
machine** : la réverbération Freeverb (morceaux sans modèle), et ce que le 14 novembre 2026
a porté d'après le code seul (§4.54) — le SVF, le « tape warble », l'arpégiateur, le
compresseur maître au travail —, la table d'onde parcourue (§4.55), l'étirement (§4.56) et
l'arpégiateur communautaire (§4.57).

**Tables.** `delugeapp/data/deluge_tables.npz` (85 tables, 271 Ko) : les formes d'onde
« analog », les dents de scie et carrés à bande limitée, sinus et triangles anti-repliement,
`tanHSmall` et `tanH2d`, les courbes d'enveloppe, `tanTable`, les tables des notes et des
cents (`centAdjustTableSmall`) — extraites de `src/deluge/util/lookuptables/` du
firmware —, et les sept noyaux de lecture
des échantillons (`windowedSincKernel`, `dsp/interpolate/interpolate.cpp`). Le firmware est
sous licence GPL 3 : distribuer l'application avec ces tables obligerait à la publier sous
la même licence.

**Coût.** Les boucles échantillon par échantillon — échelles, passe-haut, oscillateurs à
table et à impulsion, rétroaction de la FM, enveloppes, gigue, saturation adoucie,
réduction, phaser, flanger, chorus, réverbérations, lissage à un pôle — sont écrites
**une fois**, dans un Python que numba compile (`_Boucle`, depuis le 5 novembre 2026) :
compilées au premier appel, gardées sur disque dans `__pycache__` (recompilées après une
modification de `dsp.py`), elles laissent les autres fils calculer pendant qu'elles
tournent (`nogil`). Sans numba — non installé, ou une version de Python qu'il ne connaît
pas encore —, ou si une compilation échoue (une trace au journal), la même fonction tourne
en Python sur des listes, comme avant : 0,2 µs par échantillon et par étage environ.
`compiled()` dit lequel ; numba ne s'importe qu'au premier calcul (une demi-seconde que le
tracé d'un filtre, dans le fil de l'interface, n'a pas à payer). `prepare()` charge le code
compilé de chaque boucle avec les types de l'écoute (1,4 s, quatre après une modification) :
les pages qui font écouter (`Page.LISTENS`) la lancent 1,5 s après leur première apparition
(`tasks.PREPARATION_DELAY_MS` : lancée aussitôt, elle ralentissait d'un tiers les pages
bâties dans la foulée), dans un fil Python hors du registre des traitements, que
`tasks.stop_all` arrête entre deux boucles ou empêche de partir. **En code compilé, un index hors du tableau ne lève rien et lit n'importe où** :
chaque index tiré d'un signal est borné, NaN compris (`not v <= borne`). Une garde de 10⁻³
à l'entrée des boucles (`DENORMAL_GUARD`, mille fois sous le bit de poids faible du
firmware) empêche les nombres sous-normaux, qui doublaient le coût d'un filtre s'éteignant
dans le silence.

### 4.42 Le pont vers les DAW : `daw.py`, `dawimport.py`, `dawlive.py`, `dawals.py`

Trois sens, au choix de l'utilisateur, autour d'un **modèle commun** en noires
(`daw.DawSong` : `bpm`, mesure, tonique, `tracks`, `scenes`, `markers`, `arranged` ;
`DawTrack` : `kind` synth/kit/midi/cv/audio, `channel` 0–15, `clips`, `placements`,
`scenes` {scène: clip}, `drums` {hauteur: (rangée, nom)} ; `DawClip` : une boucle et ses
`DawNote(pitch, start, length, velocity)` ; `Placement(clip, start, length)` : un clip posé
qui boucle s'il dure plus que lui).

```python
# daw.py — du Deluge vers le DAW
def from_deluge(path, name="") -> DawSong      # clipInstances, sinon arrangement déduit des sections
def clip_sound(track, clip) -> Sound | Kit     # instrument + réglages propres du clip
def render_stems(song, sd, folder, progress=None, should_stop=None) -> list[Path]
def machine_stems(sd, song_name) -> list[Path] # SAMPLES/EXPORTS/<morceau>/TRACKS, TRACKS-00…
def write_midi(song, path, ppq=960) -> int     # type 1, repères, batterie canal 10
def dawproject_xml(song, audio=None) -> (bytes, bytes); def write_dawproject(song, path)
def rpp_text(song, audio=None) -> str;         def write_rpp(song, path, audio=None)
def write_folder(song, dest, formats=("midi", "dawproject", "rpp"), samples=None,
                 als_template=None, machine_audio=None) -> {"folder", "files", "skipped"}
# dawimport.py — du DAW vers le Deluge
EXTENSIONS = (".mid", ".midi", ".dawproject", ".als", ".rpp")
def read_project(path) -> DawSong              # ValueError lisible, fichier abîmé compris
def default_choices(song) -> list[ImportChoice]; def guess_role(track) -> str
def looks_like_drums(track) -> bool;  def sections_of(song, bars=8) -> [(début, fin, nom)]
def uses_scenes(song, source="auto") -> bool
def build_song(song, choices, *, name, sd=None, lib=None, genre="", bars=8,
               source="auto", seed=7) -> songwriter.SongSpec
# dawlive.py — jouer ensemble
def read_routes(sd, rel) -> list[LiveRoute];  def propose_channels(routes, avoid, keep_existing=True)
def plan_live(sd, rel, routes, name="", follow=None) -> LivePlan
def verify_live(original, plan) -> str;       def write_live(sd, plan, apply=False) -> SongWrite
def setup_steps(daw="ableton", platform=None) -> list[str]   # + l'horloge sous Windows
# daw.py — ce qu'un instrument écoute sur la machine (9 novembre 2026)
def listened_channel(el, kind) -> int | None   # DawTrack.listens ; le .als route vers le Deluge
```

**Mesuré.**

* Aller-retour sur les 53 morceaux de la carte qui ont des notes : Deluge → MIDI,
  DAWproject et Reaper → relecture, **chaque note déroulée identique** dans les trois
  formats. Le DAWproject est validé contre le schéma officiel (`Project.xsd`,
  `MetaData.xsd`). Reaper écrit ses positions en secondes à six décimales : à 129 BPM,
  32 noires se relisent 32,00000015 et ajoutaient un tour de boucle de durée nulle
  (« Calm Down ») ; les positions sont recalées sur la grille de 960 par noire.
* Import des sets de référence Live 8, 9 et 12 (dépôt libre `dawtool`) : pistes MIDI,
  clips de l'arrangement (`ClipTimeable/ArrangerAutomation/Events/MidiClip`) et du
  lanceur (`ClipSlotList/ClipSlot/ClipSlot/Value/MidiClip`), notes
  (`KeyTrack/MidiKey` + `MidiNoteEvent`), scènes (`Scenes/Scene/Name` depuis Live 10,
  `SceneNames/Scene Value` avant), repères, tempo (`MainTrack`, `MasterTrack` avant
  Live 12). Sur le set Live 8, 324 notes sur 1 975 sont hors de la boucle de leur clip :
  Live ne les joue pas, l'import non plus.
* Chaîne complète, écrite sur une carte factice puis relue comme un morceau du Deluge : les
  synthés reviennent note pour note ; seules diffèrent les notes qui chevauchent la
  suivante sur la même hauteur — le firmware ignore une note qui commence avant la fin de la
  précédente (`NoteRow::readFromFile`), l'import raccourcit donc la première.
* Batteries reconnues sur les 128 pistes des morceaux exportés puis relus : 126 avec le
  canal (le DAWproject et Reaper le portent note par note), le nom et le jeu ; le jeu seul
  en reconnaît 106 (il manque les kits qui ne jouent qu'une ou deux rangées).
* Sections : repères du projet, douze au plus (les plus courtes fusionnent), puis tranches
  de `bars` mesures pour les longues — le morceau écrit enchaîne ses sections dans son
  arrangement (`_instances`), le déroulé est donc le même avec des clips à la taille de la
  machine.

**Jouer ensemble — lu dans le firmware 1.3.** Un synthé porte `inputMidiChannel` (canal
depuis 0, écrit après `activeModFunction` par `writeMelodicInstrumentAttributesToFile`) ;
sans `inputMidiDevice`, tout appareil le fait jouer (`LearnedMIDI::equalsCable`). Chaque son
d'un kit peut porter `<midiInput channel note />`, écrit à la fin du son
(`SoundDrum::writeToFile`) ; un `<MIDIInput>` de kit entier passe avant
(`Kit::offerReceivedNote`, la note étant la rangée du bas). Les sons d'un kit reçoivent les
notes General MIDI de l'export (`daw.drum_pitch`). **Sur la carte de l'utilisateur, 42
synthés écoutent déjà le canal 1**, celui de son MIDI Follow A : une écoute existante est
gardée sauf demande, et le plan signale canaux partagés et MIDI Follow. Sur demande (un
autre canal choisi dans le tableau, ou « Garder les canaux déjà réglés » décoché), **un
kit qui écoute un seul canal en change en entier** : la valeur `channel` seule est
remplacée, dans le `<midiInput>` de chaque son comme dans le `<MIDIInput>` du kit, et la
preuve le vérifie ; un kit dont les sons écoutent des canaux différents les leur laisse, et
seuls ses sons muets prennent le canal. (Avant le 4 novembre 2026, ces sons étaient sautés
en silence : sur une copie « DAW » relue, changer le canal du kit n'écrivait rien, alors que
le plan annonçait « canal 5 (au lieu du canal 10) ».) La copie
« *morceau* DAW » est prouvée comme celles de §4.37 : défaire les ajouts redonne
l'original à l'octet, et chaque instrument relu, ajouts retirés, est identique ; les 54
morceaux de la carte passent la preuve. Horloge : SETTINGS ▸ MIDI ▸ Clock ▸ Input / Output.

**Ableton Live (`dawals`), mesuré sur le Live 12.4.16 Lite de l'utilisateur
(`D:\Ableton`).** Un `.als` est un XML compressé sans format publié : rien n'est inventé,
tout part de fichiers **écrits par le Live installé**, au même format (`12.0_12402`) — le
set de base et sa piste MIDI (`Core Library/Defaults/Creating Tracks/MIDI Track/Default
MIDI Track.als`), la piste audio (`…/Audio Track/Default Audio Track.als`), un clip MIDI
`.alc` de la Core Library, un clip audio d'un set de démonstration. Live se trouve par son
journal (`%APPDATA%/Ableton/Live */Preferences/Log.txt` cite ses `Resources`) ; l'édition
par le nom de l'exécutable (`Ableton Live 12 Lite.exe`), et le set suit ses limites
(`dawals.EDITIONS`, tableau d'Ableton, https://www.ableton.com/en/upgrade-live/) : **Lite
8 pistes audio et MIDI, 16 scènes ; Intro 16 et 16 ; Standard et Suite sans limite**. Au-delà,
les pistes de notes passent d'abord, l'audio prend les places libres, les premières scènes
sont gardées, et c'est annoncé. Mesuré sur Live 12 Lite : « 9 pistes ; (limité à 8) » à
l'ouverture, douze scènes sans avertissement ; Live charge quand même tout après « Continuer ». Les fichiers d'Ableton n'entrent pas dans le dépôt : les tests bâtissent
une installation factice, et un test lit le vrai Live s'il est là.

* Numéros globaux : toute balise finissant par « Target », plus `Pointee` et
  `ControllerTargets.N`, porte un numéro unique sous `NextPointeeId` (578 dans le set
  vide, 8 980 dans la démo, aucun doublon) ; les enveloppes les citent par `PointeeId`.
  Chaque piste clonée est renumérotée à partir de `NextPointeeId`.
* Le tempo vit deux fois : `MainTrack/…/Tempo/Manual` et l'enveloppe qui désigne sa
  cible — sans elle, l'automation l'emporte.
* Une case par scène dans **deux** listes par piste (`MainSequencer` et
  `FreezeSequencer/ClipSlotList`) ; clips en boucle (`Loop`), notes groupées par hauteur
  (`KeyTrack/MidiKey`, `MidiNoteEvent … NoteId`), repères (`Locator`).
* Pistes audio : `FileRef` de type 1 (relatif au set), deux repères de calage
  (0 s → 0 noire, durée → durée × BPM / 60), mode « Beats ».
* Hors ligne : le `.als` de cinq morceaux, relu par `dawimport.from_als`, rend chaque note
  à l'identique. **Dans Live** : « Cool1 4 » (6 pistes MIDI, 6 pistes audio rendues,
  4 scènes) s'ouvre sans avertissement (« Loaded document was created by Ableton Live
  12.4d1 ») ; noms, couleurs, scènes, clips, arrangement, repères et formes d'onde à leur
  place, 108 BPM.

**« MIDI To », mesuré le 9 novembre 2026** sur un set que Live (autorisé depuis) a
enregistré après un routage à la main : `MidiTrack/DeviceChain/MidiOutputRouting` porte
`Target` = `MidiOut/External.Dev:Deluge{16D0-0CE2-0-out-0}/N` (identifiant USB du Deluge,
premier port, canal N compté depuis 0), `UpperDisplayString` = « Deluge »,
`LowerDisplayString` = « Ch. N+1 » (`dawals.DELUGE_OUT`). Une piste dont l'instrument
**écoute un canal sur la machine** (`daw.listened_channel` : `inputMidiChannel` d'un synthé,
canal commun des `midiInput` des sons d'un kit — un kit à l'écoute en entier ne compte pas,
ses notes General MIDI ne le joueraient pas) sort sur ce canal (`DawTrack.listens`, que
`channel` reprend, dans tous les formats) et son `.als` est routé ; une note apprise d'un
son de kit l'emporte sur General MIDI (`daw._drum_map`). Exporter la copie « DAW » donne donc
un set qui joue le Deluge sans réglage : **vérifié sur la machine** (« Cool1 DAW », trois
pistes, Live 12.4.16 Lite, Windows 11). L'identifiant n'est mesuré que sous Windows.

**L'horloge, mesurée le même jour.** Les notes de Live passent ; son horloge, son Start et son
Stop, non — ni ceux d'un script par `winmm`. Le pilote USB MIDI 2 de Windows (`usbmidi2.inf`,
Windows MIDI Services) code un octet temps réel avec le CIN 0x5 tant que le drapeau
`Feature_Servicing_MIDI2USBSystemRealTimeCin` n'est pas actif (`Device.cpp` de
microsoft/MIDI), et `MidiEngine::checkIncomingUsbMidi` traite tout CIN < 8 hors 2 et 3 comme
un morceau de SysEx. Le sens inverse marche : le Deluge (Clock ▸ Output) envoie Start,
horloge et Stop sur ses câbles 1 et 2, et Live suit avec Sync en entrée et **EXT** allumé
(tant qu'EXT est allumé, le bouton Play de Live ne fait rien). `dawlive.setup_steps` ajoute
la mise en garde sous Windows (`_WINDOWS_CLOCK`, « firmware 1.3 »). Un firmware corrigé
(CIN 0x5 ≥ 0xF8 pris comme temps réel) a été compilé et vérifié sur la machine le même jour :
Live mène, le Deluge suit (REPRISE §3 duoquinquagies). Réglages de Live laissés : entrée
« Deluge » en Piste et Sync, sortie « Deluge » en Piste.

**Non vérifié sur la machine** : le chargement d'une copie « DAW » et son jeu depuis Live.

---

### 4.43 `delugeapp/core/multisample.py` — un instrument depuis un dossier (7 novembre 2026)

```python
note_from_name(stem) -> (int | None, int | None, tuple[int, int] | None)
    # (note en « C4 = 60 », note certaine si un numéro MIDI l'accompagne,
    #  plage de vélocités écrite après la note)
plan_instrument(sd, folder, name="", detect=True) -> InstrumentPlan
build_presets(plan) -> list[SynthPreset]        # un par couche de vélocité
write_instruments(sd, plan, folder="Multi", apply=False) -> InstrumentWrite
default_name(folder) -> str ; note_label(note) -> str   # 60 = « C3 »
```

Ce qui est repris du firmware 1.3.0 (`sample_browser.cpp`, `sample_holder_for_voice.cpp`) :
tranches à mi-chemin (`rangeTopNote = (note + suivante) // 2`, la dernière sans note haute),
second échantillon d'une même note écarté, `transpose = 60 − note`, zone et points de boucle
du bloc `smpl` (`sampleBeenSet`), mode de lecture (`loadAllSamplesInFolder`), et « tous la
même note dans le fichier : on l'oublie ». Ce qui est ajouté : la hauteur **lue dans le nom**
(numéro MIDI > nom de note > bloc `smpl` > écoute), la convention d'octave décidée à l'écoute
de 8 fichiers (« C4 = 60 » à défaut), les couches de vélocité — une tranche du Deluge n'a pas
de vélocité, donc un preset par couche. Vérifié contre `rephazer/1. Lite Piano` (fait par la
machine) : tranches 14/16 identiques, zones 14/16 (les deux autres rognées à la main), mode
identique. Écrit dans `SYNTHS/Multi`, nom pris numéroté.

### 4.44 `delugeapp/core/favourites.py` — les favoris du Deluge

`SETTINGS/FAVOURITES/<CATÉGORIE>_Bank<N>.xml`, 16 banques de 16 pads
(`favourite_manager.cpp`) ; `<favourite position colour instrumentPresetFolder />`, ce dernier
étant le **chemin complet** du fichier ; couleur par défaut 4. Format lu dans le code : les
banques de la carte étaient vides. `read`, `favourite_of`, `plan_add` (premier pad libre,
banque par banque), `plan_remove`, `write(…, apply)` (banque réécrite entière, l'ancienne
dans `_BACKUP/favoris-…`), `import_samples(sd, lib)` (appelé en fin d'analyse ; ne retire
jamais un favori de l'application).

### 4.45 `delugeapp/core/wavetable.py` — des tables d'onde

Cycle de 2 048 par défaut, ou bloc `clm ` « `<!>2048` » (`audio_file.cpp`, sept octets lus) ;
plusieurs cycles en puissance de deux (`wave_table.cpp`). `from_sound(data, sr)` : 64 périodes
prélevées sur la partie sonore d'un son tenu (hauteur par `estimate_root_note`), départ au
passage par zéro montant, rééchantillonnées sur 2 048 points, recentrées, −1 dBFS.
`write_wavetable(sd, rel, name, apply)` → `SAMPLES/WAVETABLES/<nom>.wav`, 16 bits, bloc
`clm `. `synthgen.GenOptions.wavetables` : avec des tables, le moteur *wavetable* d'un genre
devient tirable (tirages nommés « table A/B », rien ne change sans tables). L'écoute
(`render._wavetable_cycle`) joue le cycle de la position au départ de la note, bouclé —
**approché** : ni bandes limitées ni parcours de la position.

### 4.46 `delugeapp/core/updates.py` — une version plus récente ?

`latest_release(timeout, opener) -> Release | None` (API publique des versions GitHub, rien
d'autre envoyé que le `User-Agent`), `is_newer`, `due` (une fois par jour). Jamais appelé sans
demande : Aide ▸ Rechercher une nouvelle version, ou `Settings.check_updates`, **faux** par
défaut. Depuis la 1.1.0, l'installation automatique : §4.58.

### 4.47 Ce qui a changé dans les modules existants (7 novembre 2026)

* `dxml.FIRMWARE_QUIRKS` : le nom d'un contrôleur MIDI appris en octets 0xFF (effacé avant le
  décodage) et les balises numériques du `<performanceView>` de la bêta 1.3 (renommées
  `<n8>`) ne sont plus des réparations ; `health.BENIGN_REPAIRS` les écarte, note par note.
* `scan` : `SONG_READER = "3"`, `PRESET_READER = "2"` (relecture unique) ; l'incrémentale
  mesure les sons restés sans mesures acoustiques (`Library.unanalyzed_samples`) ;
  `ANALYSIS_WORKERS` fils pour l'analyse acoustique (8 au plus ; 117 s → 47 s sur la carte) ;
  `index_samples`.
* `analysis.estimate_root_note` : autocorrélation par FFT, premier pic à 95 % du plus haut
  (`ROOT_PEAK_SHARE`) — 943 notes exactes sur 1 073 au lieu de 908.
* `organize.RECORDING_DIRS`, `is_recording` : `SAMPLES/CLIPS`, `RECORD`, `RESAMPLE`, `EXPORTS`
  hors de l'archivage des inutilisés et de leur décompte.
* `samplefix.fix_backups`, `restore` garde la version remplacée (`_BACKUP/avant-annulation-…`)
  et marque la sauvegarde remise (`-annule`).
* `songwriter.write_song(…, replace="", expected_sha="")` : remplace un morceau **que l'atelier
  a écrit**, si son empreinte SHA-256 est toujours celle laissée ; l'ancien dans
  `_BACKUP/remplaces-…`. `file_sha256`.
* `atelier.Project.written` (chemin → empreinte), `toggle_note`, `dump_draft` / `load_draft`
  (`pickle`, `DRAFT_FORMAT = 1`, champs ajoutés depuis remplis par `_fill_defaults`).
* `render._sample_source` : la note choisit sa tranche (`Source::getRange`), et c'est la
  transposition de la tranche qui joue — un multi-échantillon s'entendait en dent de scie.

### 4.48 `delugeapp/core/firmware.py` — préparer une mise à jour du firmware (8 novembre 2026)

`latest_release(timeout, opener) -> FirmwareRelease | None` : la plus récente version **stable**
(ni brouillon ni pre-release) de `SynthstromAudible/DelugeFirmware`, son fichier — un
`deluge*.bin`, sinon le `.zip`, jamais le `.elf`. `download(release)` (taille vérifiée),
`firmware_from(data, name)` : l'unique `deluge*.bin` d'une archive, `__MACOSX/` et `._*`
écartés, CRC vérifié, taille dans `SAFE_SIZE` (256 Kio – 3 Mio : le guide craint pour les
Deluge 7 segments au-delà de 3,5 Mo). `plan_install(sd, name, data) -> FirmwarePlan` (n'écrit
rien), `install(sd, plan)` : anciens `.bin` rangés dans `_BACKUP/firmware-…` (que la
synchronisation ignore), nouveau écrit par `.noct-tmp` puis renommé. `version_of` (« 1.3.0 »
de « deluge-c1_3_0.bin », « c1.3.0 », « release_1_2_1 »), `is_newer`, `card_version`.
**Ne flashe jamais** ; aucune requête sans demande. Mesuré : `v1.3.0.zip` contient
`v1.3.0/deluge-c1_3_0.bin`, identique à celui de la carte de l'utilisateur.

### 4.49 Ce qui a changé dans les modules existants (8 novembre 2026)

* **Noms courts de FAT** — `sdcard.short_name_basis`, `short_name_matches`,
  `short_name_target`, `is_short_name` (règles de `create_name`/`gen_numname` de FatFs) ;
  `resolve_sample` rapporte « CB1-BD~1.WAV » au seul nom long possible, sans se fier aux noms
  courts de Windows. `scan._links` range la référence sous le chemin réel (`Library.replace_links`
  accepte `(référence, manquante, chemin réel)`) ; `PRESET_READER = "3"`, `SONG_READER = "4"`.
  `deps.relink_many` réécrit aussi une référence par nom court quand le fichier part
  (`_short_name_new`) ; `samplefix.song_locked_samples` et `retarget_zones` la suivent.
* **Sidechain** (`sidechain.cpp`, `Sound::render`, `renderReverb`) — `dsp.sidechain_blocks`,
  `sidechain_rate` (synchronisée : `réglage · BPM · 2^(4+niveau) / 165 375`),
  `combine_hit_strengths` ; `model.Sound.side_chain_send` (`sideChainSend`, lu et écrit s'il
  n'est pas nul) ; `render.render_parts(…, sidechain_hits=None)` : chaque note d'un son qui
  envoie est un coup, la source module `volumePostReverbSend` (désormais destination connue),
  la réverbération suit le câble du son le plus réverbéré (réglage « auto »).
  `daw.sidechain_hits(song)` : les coups du morceau entier, donnés à chaque piste rendue seule.
* **LFO 1 global** — `render._lfo1_phase` : la voix prend le LFO 1 là où il en est depuis le
  début du morceau (s'il module quelque chose et qu'il est périodique), à 1/16ᵉ de cycle
  (`LFO1_PHASE_STEPS`) ; coût mesuré : +41 % sur un morceau entier de l'atelier.
* **Glissé en fréquence** — `render._glide_octaves`, `dsp.decay4` (`Voice::render`).
* `daw.render_clip`, `render_mix`, `DawSong.clip_order` (l'ordre de la page Morceaux) ;
  `render_stems` partage `_track_audio`.
* `audio_out.Player.silence_reason()`, `silent_plays` : pourquoi rien ne s'entend.

### 4.50 Ce qui a changé après les essais sur la machine (9 novembre 2026)

* **Instrument multi-échantillon** — `multisample.RELEASE` : la relâche de l'enveloppe 1 au
  réglage 8 (0,5 s, `8 × 85 899 345 − 2³¹`), celle du piano multi-échantillon que REPHAZER a
  bâti sur la machine ; à 0, la note s'éteignait sèchement au relâcher (essai du Steinway).
* **Envoi au Deluge** — un fichier d'un pack qui tomberait à la racine d'un dossier de la carte
  (`SYNTHS/`, `KITS/`…) va dans un dossier au nom du pack (`Found.pack`, `card_name`) ; un
  fichier identique déjà ailleurs sur la carte n'est pas recopié (`_by_size`, `_twin`, hors
  dossiers « _ ») et les presets du pack le citent là (« déjà sur la carte, identique : … »).
* **Vers le DAW** — `daw.listened_channel`, `_drum_inputs`, `DawTrack.listens` ; `_drum_map`
  garde les notes apprises ; `dawals.DELUGE_OUT`, `_route_to_deluge` ; le lisez-moi le dit
  (§4.42).
* **Jouer ensemble** — `dawlive.setup_steps(daw, platform)` : Live suit le Deluge par EXT, le
  set exporté de la copie est déjà routé, et sous Windows l'horloge du DAW ne passe pas
  (`_WINDOWS_CLOCK`, §4.42).

### 4.51 L'atelier : reprendre un clip à la main, écouter en contexte, garder ses morceaux (10 novembre 2026)

`delugeapp/core/atelier.py` (§4.38) gagne :

```python
MAX_BARS = 16                       # longueur qu'un clip doublé ne dépasse pas
LEVELS = (100, 70, 40)              # fort, moyen, doux — la force d'un coup ou d'une note
KIT_VOLUME = 0x3504F334             # le volume d'un kit qui n'en dit rien (render.SONG_VOLUME)
class AtelierTrack: …; level: int | None = None       # volume choisi pour la piste, cran 0–50
class Project: …; ident: str (uuid4) ; edits: int = 0  # identité du morceau, gestes faits
def empty_clip(project, uid, bars=None) -> AtelierClip           # origine « vide »
def duplicate_clip(project, uid, key) -> AtelierClip             # origine « copie », existing=None
def double_clip(project, uid, key) -> AtelierClip                # en place ; ValueError > MAX_BARS
def transpose_clip(project, uid, key, semitones) -> int          # ValueError hors de 0–127
def accent_hit(project, uid, key, row, step) -> int | None       # tourne dans LEVELS
def accent_note(project, uid, key, note, step) -> int | None
def duplicate_section(project, index) -> int                     # juste après, nom numéroté
def section_parts(project, index, max_bars=8, only=None)         # only : les uid qui sonnent
def context_parts(project, uid, key, section=None, max_bars=8, only=None)
        -> (parties, batterie, mesures, section)                 # un clip avec le morceau
def track_volume(track) -> int | None ; def set_track_volume(project, uid, value) -> bool
def keep_level(track) -> None ; def describe_volume(track) -> str      # « -6,2 dB »
```

* **Un clip du morceau d'origine ne se retouche toujours pas** (`double_clip`,
  `transpose_clip`, `accent_*` lèvent `ValueError`) ; sa **copie** est un clip neuf, qui se
  dessine — le chemin qui manquait pour le reprendre à la main.
* **`context_parts`** : les autres pistes jouent ce qu'elles jouent dans la première section où
  le clip est placé, à défaut dans `section`, à défaut dans la plus pleine ; la durée est celle
  du plus long des clips entendus, `max_bars` au plus ; la piste du clip sonne toujours, même
  hors de `only`.
* **Le volume d'une piste** est celui du son d'un synthé (`soundedit`, réglage `volume`) ou du
  kit (`Kit.params["volume"]`), au cran de la machine. `AtelierTrack.level` le **garde quand
  la piste change de son** : `regenerate_sound`, `adopt_sound`, `use_preset`, `use_kit` et
  les variantes (`sound_variations`) le reposent (`keep_level`) ; un volume réglé dans
  l'éditeur devient celui de la piste. Une piste du morceau d'origine garde le sien. Dans le
  morceau écrit, il vit dans chaque clip de l'instrument (`soundParams`, `kitParams` —
  vérifié en relisant le fichier).
* **`Project.ident`** fait d'un morceau le même d'une séance à l'autre ; `edits` compte les
  gestes faits depuis sa composition. Un brouillon d'avant ces champs les reçoit à la lecture
  (`_fill_defaults`).
* `render.loop_fold(audio, seconds, sr=44100)` : un rendu ramené à sa durée musicale, sa queue
  — réverbération, relâchements — **repliée sur le début**, prêt à tourner en boucle en mesure.
* `audio_out.Player.replace_array(data, sample_rate) -> bool` (§4.7) : remplace ce qui tourne
  en boucle par un tableau de même durée **sans interrompre la lecture** — le rappel de
  PortAudio reprend au même échantillon. Faux, sans rien changer, quand rien ne tourne en
  boucle, quand la durée ou la fréquence diffèrent, ou sous `winsound` ; sans sortie, seule la
  durée compte.

`delugeapp/core/atelierstore.py` — **les brouillons** : les morceaux de l'atelier gardés sur
l'ordinateur, un par `Project.ident`, dans le dossier que l'appelant désigne
(`<configuration>/atelier/brouillons`).

```python
KEEP = 40
@dataclass
class Entry: ident; name=""; saved=0.0; meta={}        # .worked : retouché ou écrit
def shelve(base, project, meta=None, keep=KEEP) -> Entry    # <ident>.pickle + <ident>.json
def entries(base) -> list[Entry]                            # le plus récent d'abord
def load(base, ident) -> (Project, meta)                    # ValueError, OSError
def remove(base, ident) -> bool
def prune(base, keep=KEEP) -> int      # partent d'abord les non travaillés, puis les anciens
```

Écriture d'un seul geste (fichier provisoire puis `os.replace`) ; un identifiant qui n'est pas
un hexadécimal de 8 à 64 chiffres est refusé (`ValueError`) : aucun chemin ne se fabrique
depuis un nom de fichier étranger. Comme le brouillon de séance, ces `pickle` ne se lisent que
depuis le dossier de configuration, qui les a écrits.

### 4.52 Le hub MIDI : `delugeapp/core/midihub.py` (12 novembre 2026)

Le Deluge n'a qu'une prise USB : relié à l'ordinateur, il ne reçoit plus de clavier. Le hub
relie n'importe quelle entrée MIDI à n'importe quelle sortie, l'ordinateur au centre.

```python
DELUGE = "@deluge"                  # le Deluge, tel que le lien de l'application le tient
FOLLOW_TARGETS = ("a", "b", "c", "track_1", …, "track_16")
RATE_MAX = 4000 ; REPEAT_MAX = 64   # au-delà, par seconde et par source : une boucle
SWITCH_INTERVAL = 0.0002            # la bascule des fils de Python, tant qu'une entrée est ouverte
@dataclass
class Route: source; dest; enabled=True; channel_in=0; channel_out=0; follow="";
             transpose=0; low=0; high=127; notes=True; bend=True; controllers=True;
             programs=False; clock=False; cc_map={}; uid
    clone() ; to_dict() ; from_dict(data) -> Route | None     # tout se répare, sauf les bouts
def default_route(source, dest) -> Route        # vers le Deluge : follow="a"
class Backend(link=None):                       # les ports de la machine, vus par le hub
    inputs() ; outputs() ; deluge_detected() ; open_input(name, push) ; open_output(name)
class MidiHub(backend=None):
    enabled ; set_enabled(on) ; routes ; route(uid) ; find(source, dest)
    refusal(source, dest) -> str                # « » : rien ne s'y oppose
    set_routes(routes) ; connect(source, dest, **réglages) -> Route   # ValueError si refusé
    update(uid, **changes) ; remove(uid)
    follow ; set_follow(FollowSettings | None, default_channel) ; channel_for(route)
    advice(route) -> str                        # ce qu'il reste à régler sur le Deluge
    rescan() -> bool                            # accorde les ports ; une fois par seconde
    rearm(source="") ; flush(timeout) ; panic() -> int ; close()
    state(uid) -> "active"|"off"|"hub_off"|"no_source"|"no_dest"|"no_channel"|"tripped"
    sources() ; destinations() -> list[Endpoint] ; counts() ; stats() -> HubStats
    monitor(after=0) -> list[Event] ; last_controller(source) ; overview() ; summary()
def load_config(path) -> (enabled, routes) ; def save_config(path, enabled, routes) -> bool
def role_of(name) ; endpoint_label(name) ; target_label(follow, channel) ;
def describe_route(route, channel) ; describe_message(status, d1, d2)
```

* **Le Deluge passe par le lien** (`DelugeLink`) : ses ports, ceux que le lien tient
  (`DelugeLink.open_ports()`) et tout port nommé « Deluge », sont retirés des listes et
  remplacés par `DELUGE`, présent en sortie quand le lien est connecté, en entrée quand son
  entrée est ouverte. Le hub ne les rouvre jamais — un pilote à un seul client ne refuse rien,
  et le hub ne ferme pas ce qui n'est pas à lui. Vers le Deluge : `DelugeLink.send_short`
  (le port des notes) ; depuis : `DelugeLink.set_listener(fn)`, qui fait suivre chaque message
  court **sans rien retirer** au lien (tempo, notes, retour MIDI Follow), et survit à une
  reconnexion.
* **`midiport`** : `MidiIn.set_message_tap(tap)` confie chaque message court à `tap(statut,
  d1, d2, instant) -> bool` dans le rappel du pilote (vrai : il le garde, la file reste
  vide) ; `MidiOut(reset_on_close=False)` se ferme sans seize « silence » ni remise à zéro —
  le hub relâche lui-même ce qu'il a fait passer.
* **Le chemin** : le rappel empile `(source, statut, d1, d2, instant)` dans une
  `SimpleQueue` ; le fil `hub-midi` dépile et passe le message à chaque voie de la source.
  L'« active sensing » (`0xFE`) est écarté dès le rappel ; les SysEx ne traversent pas.
* **Une voie** (`_Voie`) par branchement en service : canal d'arrivée résolu, notes tenues
  `(canal, note) reçus -> (canal, note) envoyés`, pédales, molettes. Un relâchement part où
  l'appui est parti ; une note de force nulle est un relâchement ; la pression par touche suit
  la note transposée ; une note qui sortirait de 0–127 n'est pas jouée. **Rien ne reste
  coincé** : modifier une voie (canal, cible, transposition…), la couper, la retirer, perdre
  sa source ou sa sortie, arrêter ou fermer le hub la relâche (`note off`, CC 64 à 0, molette
  au centre). Une voie dont rien n'a changé n'est pas recréée : `rescan` ne relâche rien.
* **Les cibles du Deluge** : `follow` vaut `a`, `b`, `c` (l'instrument du clip où l'on est)
  ou `track_N` (« Channel Track N », firmware 1.3 : cette piste, quelle que soit celle qu'on
  regarde — `MidiFollow::noteMessageReceivedForSpecificTrack`). Le canal est lu dans
  `SETTINGS/MIDIFollow.XML` (`midifollow.read_settings`, qui lit désormais les seize
  `track_N` dans `FollowSettings.tracks` et ramène `track_a` à `a`). Sans réglages lus, ou
  si la carte dit A non réglé, A prend le canal de l'application ; une autre cible non
  réglée laisse la voie en attente (`no_channel`), et `advice` dit le menu à régler.
* **Les ports** : `rescan` n'ouvre que les ports d'un branchement **en service**, ferme ce
  qui ne sert plus ou a disparu, note l'erreur d'un refus (une fois au journal). Hub arrêté :
  aucun port tenu.
* **Le fusible** : par source et par seconde, plus de `RATE_MAX` messages, ou la même note à
  la même force plus de `REPEAT_MAX` fois, coupent la source (`tripped`), ses notes relâchées ;
  `rearm` la rend.
* **La bascule des fils** — mesuré le 12 novembre 2026 (`scratchpad/mesure_hub.py`, ports
  simulés, 2 000 contrôleurs espacés de 2 ms) : au repos, 0,04 ms de retard médian, 1 ms au
  pire ; **fil principal occupé par du Python : 8,7 ms de médiane, 32 au pire** — le fil du
  hub attend la main de Python au battement de l'ordonnanceur de Windows. Bascule à 1 ms :
  inchangé ; à 0,2 ms : 0,04 ms de médiane, 2,8 à 7 au pire, sans coût mesurable pour le fil
  occupé. Pendant un rendu de l'écoute (boucles `nogil`) : 0,04 ms, 2,6 au pire. Le hub
  raccourcit donc la bascule (`sys.setswitchinterval`) tant qu'une entrée est ouverte, compté
  sur tous les hubs, et rend la valeur trouvée quand le dernier n'en a plus besoin.
* **`hub.json`** (`config.HUB_PATH`, dossier de configuration) : `{"version": 1, "enabled",
  "routes": [...]}`, écrit d'un geste ; illisible, il donne un hub en marche et vide, sans
  lever. Un branchement d'un appareil sur lui-même, ou sans bouts, est écarté.
* `AppContext.ensure_hub()` le crée au premier besoin avec ses branchements ;
  `refresh_hub_follow()` lui redit les réglages MIDI Follow de la carte ; `save_hub()` ;
  `close()` ferme le hub **avant** le lien.

### 4.53 L'atelier et le générateur, plus puissants (13–14 novembre 2026)

**`delugeapp/core/conditions.py`** — les conditions d'une note, comme le firmware 1.3 les
joue (`model/clip/instrument_clip.cpp`, `model/iterance/iterance.h`,
`model/note/note_row.cpp`, `model/iterance/iterance_migration.cpp`, lus le 13 novembre).

```python
ALWAYS = 20 ; NOT_FILL = 1 ; FILL = 2
LEGACY_ITERANCES                  # (diviseur, pas) de l'ancien menu : 21 = 1 sur 2 … 55 = 8 sur 8
def iterance(divisor, step) -> int           # diviseur << 8 | 1 << (pas - 1)
def iterance_of(value) -> (diviseur, masque) # (0, 0) : aucune, ou écartée par Iterance::fromInt
def probability_byte(pct) -> int             # 1 à 20 — jamais 0 (le remplissage d'un c1.2)
def percent(byte) -> int
def legacy_byte(pct, iterance, fill) -> int  # l'octet d'une note c1.2 : une condition à la fois
def from_legacy(byte) -> (pct, iterance, fill)        # comme le relit le firmware 1.3
def from_note(note) -> (pct, iterance, fill)          # un octet c1.2 ou les trois champs 1.3
@dataclass(frozen=True)
class Condition: probability=100; iterance=0; fill=0  # .always, .label()
CHOICES                            # ce que propose l'atelier : 75/50/25 %, 1 sur 2 … 8 sur 8, FILL
def label(...) ; def short_label(...)                 # « 1 sur 4 » ; « 1/4 », « F », « ¬F »
def of(item) ; def has_condition(item)                # d'un NoteEvent ou d'un rhythm.Step
def cycle(items, limit=8) -> int   # tours à écouter : ppcm des diviseurs, 2 pour du hasard
def fill_button_ready(card) -> bool | None   # SYNC-SCALING en « Fill mode » ? (SETTINGS/
                                   # CommunityFeatures.XML, syncScalingAction ; None sans fichier)
def playing(items, repeat, rng=None, *, position=None, get=None, fill_held=False,
            ending=False) -> list
```

`playing` suit l'ordre du firmware : probabilité (notes d'un même instant **du clip entier**,
toutes rangées : même probabilité, un seul tirage ; toutes incertaines et sommant 100 %, **une
seule** joue), puis itération (`masque >> (tour % diviseur)`, diviseur 0 : première ou dernière
fois), puis remplissage. Sans `rng`, toute note incertaine joue (export MIDI).

> **Mesuré sur la carte** (56 morceaux) : 13 portent des probabilités, 8 des itérations
> (octets c1.2 21, 24, 26 ; champs 1.3 0x0201, 0x0301, 0x0401, 0x0002), aucun de remplissage ;
> 4 de l'automation (18 courbes : volume 9, coupure 5, résonance 2, panoramique 2 ; d'abord
> comptés 11, `clipInstances` pris pour une courbe — corrigé le 14 novembre).

> **Correction mesurée — l'octet de condition d'un c1.2.** Dans un morceau c1.2
> (`noteDataWithLift`), **0 n'est pas une probabilité nulle mais le remplissage**, 128 le
> « sauf remplissage », 21 à 55 une itération, et le bit 7 d'une probabilité « suit la
> précédente ». `songwriter` et `rhythm` tiraient `int(p / 5)` : une probabilité sous 5 %
> devenait un coup de remplissage ; désormais `probability_byte`, jamais 0. Et un octet
> ≥ 0x80 n'est pas « une itération d'avant 1.3 » (ce que disait un test) : en 28 caractères,
> `encode_notes` le garde tel quel (probabilité liée) et convertit 0, 128 et 21–55 en leurs
> trois champs.

Ce qui change ailleurs :

* `accomp.NoteEvent` et `rhythm.Step` gagnent `probability` (pour cent, `NoteEvent`),
  `iterance`, `fill` ; toute copie d'un coup ou d'une note les garde (`rhythm.loop`,
  `rhythm._copy`, `variation._copy`, `variation._copy_pattern`, `atelier.double_clip`).
  Valeurs par défaut de classe : un brouillon d'avant les lit sans conversion.
* `model.encode_notes` : une note qui porte itération ou remplissage les ramène, en 20 et
  22 caractères, à l'octet c1.2 (`legacy_byte`).
* `songwriter.events_to_rows`, `pattern_rows`, `_clean_notes`, `fold` gardent les trois
  champs ; **`fold` ne replie pas un clip qui porte une itération** (replié de quatre mesures à
  une, « 1 sur 2 » compterait quatre fois plus vite) ; `_repeats` compare aussi les conditions.
* `atelier` : `set_hit_condition`, `set_note_condition`, `condition_at`, `clip_conditions`,
  `clip_items`, `tile_clip(clip, pas, rng=None, fill=False)` (un clip bouclé, ses conditions
  jouées tour par tour), `CONDITION_BARS = 8`. `clip_parts` déroule un clip conditionné sur
  `cycle` tours (`mesures` en est un multiple) ; `_mixed_parts` et `arrangement_parts` passent
  par `tile_clip` (le hasard de l'écoute, `_condition_rng`, tient au morceau, à la piste et au
  clip : un geste ne rebat pas les cartes) ; `from_song` reprend les conditions des notes.
* `variation` : `MELODIC["vivante"]` (les notes de « plus » à 50 % — 45 % quand deux tombent
  au même instant, qui feraient 100 % —, des notes hors des temps à 75 %), `DRUMS["vivante"]`
  (`_alive_drums` : coups fantômes à 25/50 %, charleys à 50 %, charley ouverte « 2 sur 2 »,
  relance de grosse caisse « 4 sur 4 », seulement sur les rangées du motif) et
  `DRUMS[FILL_ROLL]` (`_fill_roll` : un roulement sur les deux derniers temps qui ne joue que
  FILL tenu, ce qui jouait là — sauf la grosse caisse — en « sauf remplissage », jamais deux
  coups au même instant d'une rangée).

**Générateur** (`synthgen`) :

```python
def random_options(seed=None, role="") -> GenOptions    # randomize() s'en sert
def facet_seed(opts, facet) -> int | None
def reseeded(opts, seed, keep=()) -> GenOptions          # nouvelle graine, aspects gardés
def restyled(before, after, edited=None) -> SynthPreset  # retouches à la main reportées
def edited_variations(opts, edited, n=8, seed=None, prepare=None) -> list[Variant]
```

`atelier.sound_variations` passe désormais par `edited_variations` (`prepare` : arpégiateur
éteint, volume de la piste). **Mesuré** sur 22 genres × 10 rôles × 3 graines : un aspect gardé
n'a jamais bougé sous une nouvelle graine, et le reste du son a changé à chaque fois.

**Kits** (`kitgen`) : `ROLES` (les 22 rôles, ceux d'un kit par défaut d'abord),
`ordered_slots(genre, voulus)`, `available_roles(lib)`, `row_candidates(kit, i, lib, genre,
limit=400)` (même rôle ; la même famille d'abord, puis les familles du genre, puis les autres ;
le son actuel en tête, `current` ; jamais un autre son du kit), `use_sample(kit, i, candidat)`.
`reroll_row` et `use_sample` partagent `_replace_row`.

**Import MIDI** : `midifile.GM_DRUM_EXTRA`, `midifile.drum_role(note)` (« Timpany » et
« Other » laissent leur note au tom) ; `dawimport._GM_EXTRA` en est un alias.
`atelier.midi_choices(data, drums=False)` (les pistes du canal 10 d'abord pour une batterie),
`atelier.import_midi_clip(projet, uid, data, rang) -> (clip, laissées)` : temps du fichier en
pas (`ppq` lu, tempo ignoré), mesures entières, `MAX_BARS` au plus, origine « MIDI importé ».

**Audio** : `atelier.song_parts(projet, only=None) -> (parties, batterie, mesures)` (le
morceau section après section, le hasard des conditions changeant d'une section à l'autre),
`render_tracks(projet, sd=None, sr=44100, should_stop=None, progress=None)` (chaque piste,
sans normalisation), `export_audio(projet, chemin, sd=None, stems=False, …)` (WAV 24 bits ; le
mélange et, avec `stems`, « NOM - Piste.wav » ; **un même gain pour tous**, celui qui ramène
le mélange sous 0,98). **Mesuré** sur une copie de son brouillon (downtempo, 72 mesures,
2 min 56 s, quatre pistes jouées) : 11,6 à 14,5 s ; la somme des pistes redonne le mélange à
4·10⁻⁷ près.

### 4.54 Ce qui restait du relevé : automation, flux, envoi, étages du firmware (14 novembre 2026)

**`delugeapp/core/automation.py`** — l'automation d'un clip (format `AutoParam` du
firmware, lu dans le code et sur la carte : 4 morceaux, 18 courbes).

```python
AUTOMATABLE = {"lpfFrequency", "lpfResonance", "volume", "pan"}   # nom de preset -> libellé
SHAPES ; PER_BAR
def shape_nodes(shape, steps, low, high, key) -> [(pas, entier)]
def encode(key, nodes, ticks_per_step, length) -> str     # "0x" + valeur + (valeur+pos) par nœud
def decode(text) -> (courant, [(pos, valeur, interpolé)])
def value_at(nodes, pos) ; tile(nodes, clip_steps, total_steps, offset) ; describe(key, nodes)
def sampled(decoded, ticks_per_step, length_ticks, key) -> [(pas, entier)]
```

`AtelierClip.automation`, `set_automation`, `clear_automation`, `section_rise(projet, i,
param="lpfFrequency", depth=20)` ; `Parts.automation` (les courbes de l'écoute) ;
`ClipSpec.automation`, `NewClip.automation`, `Clip.automation`. **L'écoute** les suit
(`render_parts(..., automation=, cache=)`) : coupure, résonance et panoramique note par note,
bloc par bloc ; le volume sur le son entier. **Le cache** (`render_parts(cache=)`, empreinte
par partie) ne refait que ce qui change : une boucle de section passe de 1,90 à 0,27 s, au
même son.

**Le morceau entier en flux** : `Player.play_stream(données, taux) -> bool`,
`extend_stream(données) -> bool`, `end_stream()` (`audio_out`, faux sous winsound) ;
`daw.render_mix(..., until=None, contained=True)`, `song_length(song)`,
`render_progressively(song, sd, first=32.0, progress=, should_stop=)` (fenêtres qui
doublent, le morceau entier dès les trois quarts, coupes entre deux blocs de 128 ;
`AudioChunk(audio, message)`). Le calcul étant causal, les tranches sont celles du rendu
complet à l'échantillon près. **Mesuré** (downtempo, 173 s) : premier son à 2,9 s au lieu
de 41, total 66 s, dernière tranche prête 13 s avant d'être jouée.

**L'envoi des sons compressés** : `delugeapp/core/compressed.py` (`EXTENSIONS = (".mp3",
".flac", ".ogg")`, `available()`, `probe(path) -> CompressedInfo` avec `wav_size`,
`to_wav(src, dst)`), par **miniaudio** (facultatif, MIT, ajouté aux paquets). Décodé à la
fréquence, aux canaux et à la profondeur d'origine (mesuré : `decode_file` rendait tout en
stéréo 44,1 kHz sans le dire), puis par les règles de conversion de l'envoi ; le plan compte
la taille du WAV. `sendfiles.open_filter()`. L'autovérification du paquet a une étape
« decodeur ».

**Les étages portés d'après le firmware** (1.3, `102cf9f`), chacun contre une transcription
entière dans les tests :

* `dsp.SvfConfig`, `svf_config(mode, freq, res, morph)`, `svf_process`, `svf_response` —
  `dsp/filter/svf.cpp`, passe-bas **et passe-haut** (le passe-haut forcé en échelle
  jusque-là) ; coupure × **1,125** (le code ajoute un huitième ; le commentaire dit 1,25) ;
  écart à la référence entière < 10⁻⁴ ;
* `dsp.MasterCompressor` (lu par `daw._master_compressor` dans l'`audioCompressor` du
  morceau et ses `songParams`), `output_stage(stéréo, compresseur=None)` —
  `RMSFeedbackCompressor` : à rétroaction, par blocs de 128, **limiteur même à seuil nul**
  (au-delà du volume du morceau) ; au repos, l'ancienne sortie à 10⁻⁶ près.
  `daw.render_mix` additionne les pistes **avant** une sortie unique
  (`render_parts(output=False)`) ;
* le « tape warble » (`mod_fx(..., "TapeWarble", ...)`, `CONG_SEED`) —
  `processOneModFXSample<WARBLE>` et le LFO « warbler » : retard avec rétroaction, sortie
  mouillée seule ; écart < 2·10⁻⁵ ;
* `delugeapp/core/arpeggio.py` — l'arpégiateur, que l'écoute ignorait :
  `ArpSettings`, `settings_of(son)`, `expand(notes, réglages, seed=0)`, `apply(parties,
  sons)` ; `Arpeggiator.step_repeat` (« stepRepeat »). Le cœur déterministe d'
  `arpeggiator.cpp` ; les tirages et découpes communautaires au neutre.

**Polices** : `theme.fonts_for(platform)` — Helvetica Neue et Menlo sous macOS, Segoe UI et
Consolas sous Windows, DejaVu ailleurs.

### 4.55 La table d'onde parcourue (20 novembre 2026)

`dsp.wavetable_oscillator(table, inc_blocks, n, phase0, amp, position) -> (onde, phase)` —
`table` en `(cycles, taille)`, `position` de 0 à 1 par échantillon. D'après
`WaveTable::render` (1.3) : la phase avance avant la lecture ; la position tombe entre deux
cycles voisins (`firstCycleNumber`), fondus au prorata (`crossCycleStrength2`) ; lecture dans
le cycle par Hermite cubique (le firmware : noyau sinc sur ses bandes). `render._wavetable_table
(sd, osc, max_increment)` : la table dans la bande de la note (harmoniques sous Nyquist,
puissance de deux, par FFT), seize en cache. Dans la voix, la position est
`(_final_hybrid("oscXWavetablePosition") + 1) / 2` — la valeur finale plus 2³⁰ —, en rampe
d'un bloc au suivant ; `oscAWavetablePosition` et `oscBWavetablePosition` sont des
destinations de câbles entendues (`KNOWN_DESTINATIONS`).

### 4.56 L'étirement des échantillons : `delugeapp/core/timestretch.py` (20 novembre 2026)

```python
UNITY = 1 << 24
def speed_ratio(phase_increment, neutral, independent, amount) -> int   # getSpeedParamForNoSyncing
def percussiveness(samples) -> np.ndarray      # fillPercCache : un octet (0..63) par pixel de 128
def stretch(samples, inc_blocks, ratio_blocks, n, sample_rate, loop=False,
            seed=dsp.CONG_SEED) -> np.ndarray   # (n,) d'un mono, (canaux, n) d'un stéréo
def warm_up() -> None                           # appelé par dsp.prepare()
```
D'après `TimeStretcher` (1.3) : `timeStretchEnable` rend la vitesse indépendante de la
hauteur (rapport `(neutre << 24) / incrément`), `timeStretchAmount` la multiplie par
`timeStretchAdjustTable[amount + 48]`. Rapport neutre partout : la lecture ordinaire,
inchangée. Sinon deux têtes : premier saut à 200 ± 32 échantillons ; à chaque fin de saut
(`hopEnd`), bornes tirées des tables `minHopSize…` selon `quickLog(rapport)` (fines sur ±1
octave, grossières au-delà), borne basse écartée au hasard (`CONG`), longueur choisie vers la
zone la plus percussive du cache calculé (six échantillons de cache par échantillon rendu,
jusqu'à `incrément >> 10` devant), fondu linéaire d'une part du saut plus 4 × une longueur
fixe (le `<< 8` de la part déborde 32 bits au ralenti : le fondu prend alors la moitié du
saut), tête neuve calée par trois moyennes glissantes de 35 échantillons (fois la hauteur),
recherchées des deux côtés jusqu'à quatre changements de signe, et entre deux échantillons
quand la note est transposée. Chaque tête lit par `dsp.read_positions` (le sinc de
`read_sample`). La voix s'arrête quand la position étirée atteint la fin du fichier ou que
les deux têtes l'ont dépassée ; en boucle, elle repart du début (`reInit`). Dans la voix
(`render._sample_wave`), les réglages viennent de l'oscillateur ; chaque voix d'unisson a sa
graine (`CONG_SEED + u`). Hors du portage : clips audio calés sur le tempo, saut dans la
pré-marge d'une boucle, sauts différés entre voix, cache de percussivité gardé d'une note à
l'autre. Coût mesuré : 1,6 s pour 2,5 s d'un son à huit voix d'unisson (0,6 s sans
étirement) — au ralenti, l'ancienne tête sonne 87 % du temps.

### 4.57 L'arpégiateur communautaire : `delugeapp/core/arpeggio.py` (21 novembre 2026)

```python
RHYTHMS: tuple[str, ...]                 # arpRhythmPatterns, sous les noms du menu (51)
@dataclass class ArpNote(NoteEvent): reversed: bool = False
@dataclass class ArpSettings:            # + sync_type, free_rate, rhythm, sequence_length (crans 0–50),
    ...                                  #   chord_polyphony, ratchet_amount, *_probability, spread_*
                                         #   (uint32), randomizer_lock, locked, last_locked, note_pattern
def settings_of(sound) -> ArpSettings | None   # niveau 0 : vitesse libre, plus None
def expand(events, s, seed=0, key=None, bpm=120.0) -> list[ArpNote]
def apply(parts, sounds, bpm=120.0, key=None) -> dict
```
D'après `ArpeggiatorBase` (1.3) : `executeArpStep` (rythme — un pas muet n'avance pas la
suite —, longueur de séquence, tirages, « ratchets »), `switchNoteOn` (basse : la note la plus
grave sans octave ; échange : une note et une octave au hasard ; accord : `min(3,
getRandomWeighted2BitsAmount(chordPolyphony))` notes de plus aux degrés +4, +2/+4, +2/+4/+6 de
la gamme, si la note y est et que la gamme a cinq notes ; étalement d'octave), `switchAnyNoteOff`
(glissé : la note tient jusqu'à la fin de la suivante), `render` (durée étalée, divisée par
`2^multiplicateur` en « ratchet » ; sans synchronisation, `gatePos += (arpRate >> 13) × 128`
par passe), `calculateRandomizerAmounts` (verrou : seize tirages, régénérés quand
`lastLocked…` diffère du réglage). Les tirages passent par `dsp.Cong` (`random(65535)`,
`getRandom255`, `sampleTriangleDistribution` saturé) : 0, 1, 2 et 3 sortent à 18, 32, 32 et
18 %. Limites des « ratchets » prises telles quelles : 2 en niveau 8, **au moins** 4 en niveau
7 (`std::max`), aucun en 9 pair. Modèle : `PARAM_KEYS` gagne `noteProbability`,
`bassProbability`, `swapProbability`, `glideProbability`, `reverseProbability`,
`chordProbability`, `chordPolyphony`, `spreadVelocity`, `spreadGate`, `spreadOctave` ;
`Arpeggiator` lit et réécrit `syncType`, `randomizerLock`, `lastLocked…`, `locked…Array` (et
les fautes `lockeReverseProbArray`…) et `notePattern`. `render.render_parts(song_key=…)` :
la gamme, passée par la page Morceaux (`DawSong.root`, `mode_notes`) et l'atelier
(`songwriter.key_of`) ; do majeur sans elle. Une `ArpNote` inversée se rend avec
`render._reversed(sound)`. Approchés : tirages sans verrou, verrou relancé au début du morceau
seulement (la machine : à chaque tour de clip), câble vers `arpRate`, vélocité MPE, arpège de
kit.

### 4.58 La mise à jour automatique : `delugeapp/core/updates.py` (21 novembre 2026)

```python
@dataclass(frozen=True) class Asset: name; url; size; sha256      # un fichier d'une version
@dataclass(frozen=True) class Release: version; url; assets: tuple = ()
@dataclass(frozen=True) class Pending: kind; file: Path; target: Path | None; version
class UpdateError(Exception)
DOWNLOADS = __repo__ + "/releases/download/"     # les seules adresses acceptées
SUFFIXES = {"windows": "-windows-x64-setup.exe", "macos": "-macos-arm64.dmg",
            "appimage": "-linux-x86_64.AppImage"}
def install_kind(platform=None, frozen=None, environ=None, executable=None) -> str | None
def asset_for(release, kind) -> Asset | None
def download(asset, destination, progress=None, should_stop=None, opener=None) -> Path
def prepare(release, asset, kind, progress=None, should_stop=None, ...) -> Pending
def launch(pending, pid=None, popen=None, startfile=None) -> None
SCRIPTS: dict[str, str]                           # macOS et AppImage : attendre, échanger, relancer
```
`latest_release` lit aussi les fichiers de la version : seulement ceux du dépôt, avec une
taille et une empreinte `digest` (`sha256:…`, publiée par GitHub pour chaque fichier, relevée
sur la 1.0.3). `install_kind` : `None` depuis les sources (`sys.frozen` faux), l'archive Linux
(pas d'`APPIMAGE`), une application macOS déplacée par le système (`AppTranslocation`) ou un
dossier qu'on ne peut pas réécrire — la page de la version s'ouvre alors. `download` : HTTPS
seulement, au plus la taille annoncée, puis taille et SHA-256 vérifiées ; un fichier faux est
effacé, un fichier déjà là et juste n'est pas retéléchargé ; `DownloadProgress` en mégaoctets.
`prepare` : Windows, l'installateur dans `%TEMP%\noctiluca-mise-a-jour` ; AppImage, téléchargée
à côté de celle qui tourne (`.<nom>.nouveau`, exécutable) ; macOS, `Noctiluca.app` copiée de
l'image disque (`hdiutil attach`, `ditto`, `detach`) en `.Noctiluca-<version>.app` à côté de
l'actuelle. `launch`, appelé par `main._install_update` une fois la fenêtre fermée et le canal
d'instance fermé : Windows, `os.startfile(installateur, arguments="/S /RELANCER")` (UAC) ;
macOS et Linux, un `sh -c` détaché qui attend la fin du processus, échange (l'ancienne
application macOS n'est effacée qu'une fois la nouvelle en place, et revient sinon) et relance.
L'installateur NSIS, sans pages : attend une minute au plus que `Noctiluca.exe` se libère
(`AttendreFermeture`), ne recoche pas le raccourci du Bureau retiré (`GarderLeBureau`), relance
par l'Explorateur avec `/RELANCER` (`.onInstSuccess`). Fenêtre : `_announce_update` propose
[Télécharger et installer] / [Voir les nouveautés] / [Plus tard] (sinon [Ouvrir la page]),
`_download_update` (tâche modale annulable), `_offer_install` ([Installer maintenant] ferme
la fenêtre, [À la fermeture]), `_update_failed`, `pending_update`. **Jamais essayé de bout en
bout** : ni l'installateur silencieux sur un vrai Windows (il écrirait sur l'installation de
l'utilisateur), ni macOS (pas de Mac) ; les scripts de macOS et de Linux tournent dans les tests
sous Linux et macOS (GitHub).

### 4.59 Le studio accompagné : un morceau garde ses sons, trois écritures, le guide (24–25 novembre 2026)

Conception : `docs/superpowers/specs/2026-11-25-studio-accompagne-design.md` ; plan :
`docs/superpowers/plans/2026-11-25-studio-chantier-1.md` (chantier 1 de trois).

**Un morceau du Deluge garde ses sons.** `atelier.from_song` donne à chaque piste le son que
le morceau porte (`preset.doc` / `kit.doc` bâtis sur l'élément du morceau,
`daw.sound_element(instrument, clip_el, kind, magnitude=1, version=None)` : les conversions
de la machine à la lecture, l'arpégiateur du clip) ; `atelier.source_kept(track) -> bool`.
Mesuré sur sa carte : 56 morceaux ouverts, aucune piste sans son.

**Savoir ce qui a changé.**
```python
@dataclass class AtelierClip: ... imprint: str = ""; rows: list[str]; loop: float = 0.0
@dataclass class Project: ... song_firmware: str = ""; opened: dict; guide_ok: set
def clip_print(clip) -> str            # mesures + chaque note : place, durée, force, condition
def clip_touched(clip) -> bool         # un clip du Deluge retouché depuis l'ouverture
def key_touched(project) -> bool
WRITINGS = ("new", "patch", "complete", "rewrite")
def writing_mode(project) -> str
def writing_notes(project) -> list[str]     # pourquoi « rewrite », en phrases
def untouched(project) -> bool              # rien à écrire
def insertion_plan(project, sd, lib=None, name="")    # retouche PUIS complète
def section_parts(project, index, max_bars=8, only=None, first=0) -> (parties, batterie, mesures)
def default_sections(project, template=None) -> list[AtelierSection]
```
`writing_mode` : `"new"` sans morceau d'origine ; `"rewrite"` dès que `writing_notes` dit
quelque chose — tempo, son, volume ou automation changés, piste, clip ou section du morceau
retirés ou déplacés, case d'une section du morceau changée, section neuve **avant** celles du
morceau, rangée qu'un clip de kit n'a pas dans le morceau, ou un ajout à un morceau d'avant
c1.2.0 — ; `"complete"` quand des clips s'ajoutent (section neuve, case vide d'une section du
morceau) — il porte aussi les retouches — ; `"patch"` quand seules des notes de clips du
morceau, ou sa gamme, ont changé ; `"complete"` sans ajout = rien n'a changé (`untouched`).

**Retoucher dans une copie : `delugeapp/core/songpatch.py`.**
```python
@dataclass class Patch: source; rel; lines; data; out; edits; notes; blobs; lengths; key; error
    ok: bool ; text() -> str
def plan(sd, project, name="") -> Patch     # ValueError : rien à retoucher, morceau absent…
def verify(original: bytes, patch) -> str   # "" quand les deux preuves passent
def write(sd, patch, apply=False)
```
La copie est l'original **octet pour octet**, sauf les rangées retouchées
(`noteData`/`noteDataWithLift`…, une note intacte gardant son écriture au caractère près), la
longueur d'un clip rallongé, `rootNote` et `modeNotes` (sept exactement pour un morceau
officiel 3.x : `theory.deluge_mode_notes(official=True)`). Deux preuves avant d'écrire : les
modifications **défaites** rendent l'original à l'octet ; l'arbre relu est celui attendu. Quel
que soit le firmware du morceau. `songinsert.read_target(sd, rel, data=None)` complète sur
ces octets-là.

**Récrire avec les sons du morceau.** `to_song_spec` écrit le son du morceau tel qu'on
l'entend (arpégiateur gardé), `AtelierClip.loop` déroule un clip plus court qu'une mesure,
`songwriter.fold(rows, length, period=0)`, `songwriter.file_velocity(item)` (vélocité et
durée exactes : `NoteEvent.raw_velocity`, `Step.raw_velocity`/`span`). Mesuré : 46 morceaux
non arrangés récrits, 46 rendus identiques à l'original (corrélation 1,000) ; l'arrangement
en mode arrangeur n'est pas repris.

**Le guide : `delugeapp/core/guide/`** (sans Qt, sans réseau).
```python
# reading.py — lire
@dataclass class Key: root; scale; confidence; second          # .classes
@dataclass class Chord: root; quality; clarity                 # .classes
@dataclass class Motif: kind; period; shift; count; notes; source
    # kind : "ostinato", "periode", "transposition", "miroir"
@dataclass class Reading: key; declared; declared_fits; chords; roles; motifs; played; classes
    decisions(uid, key, pitch_class) -> int ; motif_of(uid, key, note, kind=None)
def read(project) -> Reading
# verdict.py — juger
ERROR, LISTEN, MEANT, SETTING = "erreur", "ecouter", "voulu", "reglage"
ERROR_AT = 2.0 ; MEANT_AT = -1.0
@dataclass class Evidence: doubts; excuses    # blame(poids, phrase), excuse(…), balance(habit)
def judge(evidence, habit=1.0) -> (verdict, confiance)
# findings.py — relever
KINDS = {"gamme": 1, "hors_ton": 1, "degre_double": 1, "basse_accord": 1, "effleurement": 1,
         "double": 1, "hors_grille": 1, "jeu": 1, "couture": 1, "registre": 1, "structure": 2}
@dataclass class Finding: ident; kind; verdict; confidence; title; text; doubts; excuses;
    technique; uid; clip; notes; other; stage; fixes; data     # .reasons
def find(project, reading, memory=None) -> list[Finding]
def facts(project, reading) -> list[str]     # « ton La mineur », « 72 BPM », « jeu calé », « 3 pistes »
def key_name(root, scale) -> str
# fixes.py — corriger sur une copie
@dataclass class Fix: key; label; opinion; apply; why
def attach(project, reading, findings) ; def apply(project, finding, fix_key)
def preview(project, finding, fix_key)       # une copie du projet, corrigée
def listen_span(project, finding) -> (section, première mesure, mesures)
# advice.py — proposer la suite
STAGES = ("Idée", "Développer", "Structurer", "Mixer", "Masteriser", "Sortir")
@dataclass class Advice: ident; stage; title; text; why; options: list[Fix]
def advise(project, reading, stage) -> list[Advice]
def stage_status(project, reading, findings) -> list[(ligne, faite ?)]
# memory.py — apprendre
HALF_LIFE = 5 ; FLOOR = 0.25
class Memory(path=None): count(kind); weight(kind); note(kind); accept(finding); save()
def accept(project, finding, memory=None)    # « C'est voulu » : Project.guide_ok + mémoire
# __init__.py
@dataclass class Bilan: reading; findings; advice; status
def analyse(project, stage=1, memory=None) -> Bilan
```
Trois règles : **l'unité est la décision, pas la note** (seize notes d'un ostinato font un
constat) ; **un procédé reconnu est dit** (figure transposée, note de passage, note
d'approche, clip joué à la main → constat « voulu ») ; **rien n'est relevé deux fois**. Le
ton entendu : celui d'une gamme choisie tant qu'il a les mêmes notes ; sous la gamme d'usine
(do majeur), le mode dont la tonique s'entend. « Joué à la main » se mesure aux attaques hors
d'une grille de triples croches et de triolets. La basse « contre l'accord » ne se relève
que lorsqu'elle frotte (1, 11 ou 13 demi-tons) un accord plaqué. Les propositions viennent
des générateurs de l'application (`accomp`, `variation`, `rhythm`, `sketch.plan(template=)`),
composées dans le ton **entendu** sur les accords **lus**. La mémoire (`config.GUIDE_PATH`,
`guide.json`) ne garde que des comptes par genre de constat : cinq « C'est voulu » divisent
par deux les doutes du détecteur, plancher 0,25. Les phrases du guide qui comptent
s'accordent (`plural`) : « 1 note sort », « 3 notes sortent », « d'une octave ».

**Banc** (`tests/test_guide.py`, `tests/aides_guide.py`) : 66 morceaux composés (22 genres ×
3 graines) → aucune erreur, aucun « à écouter » ; erreurs glissées retrouvées — demi-ton
65/66, effleurement, double déclenchement et hors grille 66/66 — ; procédés posés reconnus à
90 % et plus. **Sa carte** (56 morceaux) : 13 gammes d'usine à régler, SONG047 « à écouter »
(Fa contre Fa dièse), SONG038 « voulu » (figure transposée d'un ton), aucune erreur probable ;
lecture et constats en 4 ms de médiane, 10 ms au plus.

**Devant de la musique publiée** (échantillon de 300 fichiers du sous-ensemble « clean MIDI »
du Lakh MIDI Dataset, 268 boucles de huit mesures ; rien du corpus n'est dans le dépôt, ce
sont des comptes) : une boucle sur deux portait une « erreur probable » (49 % ; 37 % des 81
boucles calées sur la grille). Trois réglages en sont tirés, dans `findings.py` :

* `_LANGUAGE_FINDINGS = 4`, `_LANGUAGE_PITCHES = 3` — un morceau dont les notes hors du ton
  font quatre constats, de trois hauteurs, **parle un langage** : chacune reste « à
  écouter », aucune n'est une erreur probable (`_language`, appliqué avant d'écarter ce que
  l'utilisateur a déclaré voulu) ;
* `_COLOUR_FINDINGS = 3` — la même note hors du ton relevée à trois endroits est **une
  couleur** : à écouter aussi ;
* `_ORNAMENTS = 4` — quatre notes très brèves dans un clip sont **une manière de jouer** : un
  seul constat « voulu » (« notes d'ornement »), plus quatre pads effleurés.

La note seule d'un morceau sage — l'erreur du débutant — reste une erreur probable : le banc
ne bouge pas. Après réglage : 32 % des boucles (21 % des boucles calées) portent encore une
erreur probable, 135 en tout contre 384 ; celles qui restent sont une ou deux notes
étrangères dans un passage par ailleurs diatonique, un double déclenchement ou une note hors
grille isolés — ce qu'aucune règle d'ici ne sépare d'un faux pas.

**Un long clip se lit par passages** (`reading.PASSAGE_NOTES = 256`). La recherche des motifs
compare chaque note à toutes les autres : un fichier MIDI importé dans un clip — 64 mesures,
2 000 notes — gelait l'écran 1,9 s à chaque geste, 38 s pour 8 000 notes, 174 s pour 16 000
(trouvé à la relecture finale, le guide tournant dans le fil de l'interface). Au-delà de 256
notes, `_clip_motifs` coupe les mesures du clip en deux jusqu'à ce que chaque passage en porte
256 au plus (`_passages`), lit chacun comme un clip (`_read_motifs`, en mémoire par passage :
après un geste, seul le passage touché est relu) et rend les motifs à leur vraie place ; deux
passages ne partagent pas de décision ; une mesure seule de plus de 256 notes ne se compare
pas. Après : 39 ms pour 2 000 notes, 0,23 s pour 8 000, 0,45 s pour 16 000 à la première
lecture, puis 16, 81 et 165 ms. Les clips de 256 notes au plus — tous ceux de sa carte et du
banc — se lisent comme avant.

**Remis au chantier 2** : un seul chemin d'écoute (l'équilibre kit/synthés diffère encore
entre l'atelier et la page Morceaux), le volume, le son et le mixage des pistes venues du
Deluge, « deux pistes dans la même octave » (masquage). **À vérifier sur la machine** : un
morceau retouché, un morceau 3.0.4 récrit, l'automation d'un clip rallongé, la fenêtre d'un
clip en mode gamme après un réglage de gamme.

### 4.60 Mixer, masteriser, sortir : le son (25–27 novembre 2026)

> **Chantier 4, partie C (28 novembre – 2 décembre 2026)** : le studio de l'ordinateur décrit ici — égaliseur, compresseur et pompe d'une tranche, retours — est parti ; voir §4.63.

Conception : `docs/superpowers/specs/2026-11-25-studio-chantier-2-mixer-masteriser-sortir-design.md` ;
plan : `docs/superpowers/plans/2026-11-25-studio-chantier-2.md` (chantier 2 de trois). **Aucun
paquet nouveau.** Unité partout : 44 100 Hz ; 1,0 = la pleine échelle de la sortie de la
machine (une piste brute × `dsp.OUTPUT_GAIN`) ; un signal est `(2, n)` en `float64` dans les
traitements, `(n, 2)` en `float32` aux frontières (pistes, lecteur, fichiers).

**Des traitements « un bloc, un état » : `delugeapp/core/mixdsp.py`.** Rejoué par blocs de
64, de 1 024 ou d'un seul tenant, chacun rend **les mêmes échantillons** ; avec ou sans
numba, **le même son** (`dsp._Boucle`).
```python
low_cut(freq) ; low_shelf(freq, gain_db) ; high_shelf(freq, gain_db) ; bell(freq, gain_db, q=0.9)
strip_eq(low_cut_hz, low_db, mid_db, mid_freq, high_db) -> (4, 5)   # passe-haut, 100 Hz, médium, 8 kHz
tilt(tone) -> (2, 5)                 # le ton de la sortie : ±3 dB de part et d'autre
new_state(sections) ; filter_block(x, coefs, state) ; response_db(coefs, freqs)
comp_settings(amount, ref_db) -> (seuil, taux, rattrapage)    # un seul bouton, de 0 à 1
glue_settings(amount, ref_db)                                 # « la colle » de la sortie
compress_block(x, key, threshold_db, ratio, makeup_db, attack_ms, release_ms, state,
               knee_db=6.0) -> (bloc, réduction)
low_key(x, state) ; duck_block(x, key_low, depth_db, floor_db, release_ms, state)   # la pompe
class Reverb: set(size, tone) ; rt60() ; process(x)   # huit lignes bouclées, 0,3 à 6 s
reverb_seconds(size) ; class Echo: set(seconds, feedback, tone) ; process(x)     # ping-pong
ECHO_TIMES ; echo_seconds(division, bpm)
width_state() ; width_block(x, width, state)          # 0 mono … 2, le grave au centre
class Limiter(ceiling_db=-1.0): process(x, drive_db=0.0) -> (bloc, réduction) ; clipped
                                LOOKAHEAD = 220
```
Le limiteur regarde 5 ms en avance, mesure la crête vraie (suréchantillonnage 4×), relâche en
80 ms. La réverbération mesurée : 0,29 s pour 0,30 visé, 4,07 pour 4,45 ; 930 fois le temps
réel.

**Le niveau perçu : `delugeapp/core/loudness.py`** (UIT-R BS.1770-4, EBU Tech 3341/3342).
```python
k_coefs(sr) ; k_weighted(x, sr) ; momentary(x) ; short_term(x)
integrated(x) -> LUFS ; loudness_range(x) -> LU ; oversampled(x, 4) ; true_peak_db(x) -> dBTP
class Meter            # feed(bloc) ; momentary() ; short() — les vumètres
class Integrator       # feed(x) ; integrated() ; loudness_range() ; true_peak_db() ; seconds()
BANDS                  # 29 tiers d'octave, de 25 Hz à 16 kHz
class BandMeter ; band_spectrum(audio) -> dB par tiers d'octave
```
Les coefficients recalculés à 48 kHz sont ceux de la norme à 1e-7 ; les cas 1 à 4 de la note
EBU refaits en synthèse tombent à 0,1 LU.

**La sortie du Deluge par tranches : `dsp.OutputStage`** — `dsp.output_stage` (inchangé,
vérifié contre la machine) repris bloc après bloc, l'état porté.

**Le mixage d'un projet et son moteur : `delugeapp/core/mixer.py`.**
```python
@dataclass class Strip: gain, pan, low_cut, low, mid, mid_freq, high, comp, duck, reverb, echo
@dataclass class Space: reverb_size, reverb_tone, echo_time, echo_feedback, reverb_level, echo_level
@dataclass class Master: gain (la marge), machine, tone, glue, width, target, drive, ceiling, reference
@dataclass class Mix: strips {uid: Strip}, space, master ; strip(uid) ; neutral() ; forget(present)
TARGETS = {"streaming": -14, "club": -9, "dynamique": -18, "libre": None}   # LUFS
class Engine:
    BLOCK = 2048
    load(tracks {uid: (n, 2) float32}, frames, loop, bpm, keep=False) ; replace(uid, audio)
    set_mix(mix, audible=None, source=None)     # pris à la tranche de calcul suivante, en fondu
    seek(frame) ; position() ; frames() ; read(n) -> (n, 2) | None ; meters(at=None) -> Meters
    taps: dict | None        # {} : garde chaque piste après sa tranche (uid), la même avant
                             # sa pompe ((uid, "unducked")), le mélange ("sum"), la sortie
                             # du Deluge ("machine")
live() -> bool ; prepare(should_stop=None)      # les boucles compilées, chargées d'avance
reference_level(audio) ; fold(audio, frames) ; pan_gains(gain_db, pan)
bounce(tracks, mix, frames=None, bpm, audible, source, loop, should_stop, progress) -> (n, 2)
@dataclass class SongMeasure: integrated, true_peak, lra, limiter, seconds, spectrum
measure_song(tracks, mix, bpm, audible, source, should_stop, progress) -> SongMeasure
master_song(...) -> (son, mesure)               # ce que l'export écrit, et ce qu'il annonce
reach_target(tracks, mix, bpm, target, ...) -> drive   # trois mesures au plus
reference_measure(path) -> SongMeasure          # WAV, AIFF, MP3, FLAC, Ogg
```
L'ordre du son : chaque piste passe par **sa tranche** — égaliseur, compresseur, pompe
(commandée par la batterie du passage, `source`), niveau et place à puissance constante —,
envoie aux **deux retours** (réverbération, écho) ; la somme prend **la marge**
(`Master.gain`), puis **la sortie** : celle du Deluge (`machine`), le ton, la colle, la
largeur, le limiteur. Un réglage qui change glisse sur une tranche de calcul (pas de clic) ;
la première tranche d'un son prend ses réglages tels quels. Le moteur calcule en avance et
date ses vumètres (`Meters.frame`). `Project.mix` : un brouillon d'avant se rouvre console au
neutre ; `atelier.remove_track` oublie la tranche.

**Un seul chemin d'écoute** (`core/atelier.py`). L'écoute, la mesure et l'export partent des
mêmes **pistes brutes** — celles du chemin vérifié contre la machine —, mêlées par le même
moteur :
```python
@dataclass class PassageTrack ; @dataclass class Passage      # des copies : le fil calcule
passage(project, parts, bars=0) -> Passage                    # pendant qu'on dessine
raw_tracks(passage, sd, cache, should_stop, progress, sr, store) -> {uid: (n, 2) float32}
song_passage(project) ; section_frames(project, index) ; fullest_section(project)
class SongTracks: render(passage, sd, should_stop, progress) ; folder ; close() ; purge()
START_MARGIN_DB = -12.0 ; starting_mix() -> Mix
```
Le cache se tient par piste (`piste#uid`), par partie et par rangée de kit. Un morceau
composé ici part avec **douze décibels de marge** (mesuré : sans elle, sa section la plus
pleine dépasse la pleine échelle de 6 à 13 dB) ; un morceau ouvert depuis la carte part à
zéro. `SongTracks` range les pistes du morceau entier **sur le disque**
(`%TEMP%/noctiluca-pistes-*`, relues par `numpy.memmap`) : calculées une fois, elles servent
à l'écoute du morceau entier, à sa mesure et à l'export ; `close()` les retire.

**Jouer une source : `audio_out.Player.play_source(source, sample_rate) -> bool`.** Un fil
tire `source.read(2048)` avec trois blocs d'avance ; le rappel de PortAudio ne fait que
copier ; `underruns` compte le silence sorti faute de son prêt. Faux quand la sortie ne sait
pas (`winsound`, PortAudio qui refuse) : l'appelant calcule alors le passage d'avance
(`mixer.bounce`), **le même son**. `source_position()`.

**Sortir** (`core/atelier.py`).
```python
EXPORT_BITS = (24, 16) ; EXPORT_STEMS = ("", "mixed", "raw")
@dataclass class ExportResult: files, measure, complete
export_files(project, path, stems="", audible=None) -> [chemins]     # sans rien calculer
export_master(project, path, sd, bits=24, stems="", audible, should_stop, progress, store)
mix_report(project) -> [(uid, cran, place, phrase)]
to_song_spec(project, name, sd, lib, report_mix=False)
```
Le fichier fini est un WAV à 44,1 kHz, 24 bits, ou 16 bits avec un bruit de dispersion ; ses
pistes, à côté, en 32 bits flottants — **mixées** (chacune par sa tranche et ses retours,
sans le mastering) ou **brutes**. Un fichier existant n'est remplacé qu'après le plan ; un
échec ne laisse pas de fichier tronqué. `report_mix` : le niveau de chaque tranche et la
marge deviennent le **volume** de la piste au cran de la machine, sa place son
**panoramique** ; l'égaliseur, la compression, la pompe, les retours et le mastering restent
sur l'ordinateur. `Project.exported` : le chemin du dernier fichier exporté.

**Ce que le guide mesure : `delugeapp/core/mixanalysis.py`.**
```python
@dataclass class TrackMeasure: uid, level (LUFS, lu AVANT la pompe), peak, crest, spectrum,
                               low (part d'énergie sous 120 Hz), width, correlation, wet
@dataclass class MixMeasure: tracks, sum_peak, machine_peak, overlap, overlap_need, source,
                             section, bars
measure(tracks, mix, bpm, roles, audible, source, wet, section, bars, should_stop) -> MixMeasure
```
Le **grave disputé** : une fenêtre d'un vingtième de seconde qui glisse de 12,5 ms, lue de 40
à 120 Hz ; deux pistes s'y disputent quand elles sont **fortes en même temps** (à moins de
6 dB de leur niveau fort) et à moins de 6 dB l'une de l'autre, 50 ms d'un seul tenant et
0,3 s en tout ; `overlap_need` dit ce qu'il faudrait retirer à la seconde.

**Les points du guide : `delugeapp/core/guide/mixing.py`.**
```python
MIX_POINTS = ("niveaux", "place", "grave", "espace", "marge")
MASTER_POINTS = ("couleur", "niveau", "cretes")
@dataclass class Point: key, title, state ("ok" | "voir" | "attente"), finding
mix_points(project, reading, measure, memory=None) -> [Point]
master_points(project, song, reference=None, memory=None, drive=None) -> [Point]
sound_wets(project) ; spectrum_slope(spectrum)
guide.analyse(project, stage=1, memory=None, measure=None, song=None, reference=None,
              drive=None) -> Bilan          # Bilan.points : ceux de l'étape (3 ou 4)
```
Un point n'a qu'un constat à la fois — un `Finding` comme ceux du chantier 1 : verdict,
preuves, propositions qui **règlent `project.mix`**, « C'est voulu ». Seules la saturation de
la sortie et une piste hors phase sont des « erreurs probables ». *Les niveaux* : chaque
rôle a sa fenêtre sous la batterie la plus forte ; « Équilibré » pose tous les curseurs.
*La place* : tout au centre dès quatre pistes dont deux à écarter. *Le grave* : un
passe-haut sur la piste qui n'a pas ce rôle, la pompe sur la basse. *L'espace* : tout sec,
ou noyé. *La marge* : la crête du mélange avant la sortie. *La couleur* : la pente du
spectre contre −5 dB par décade, ou contre celle de la référence. *Le niveau* : contre la
cible de la destination, `drive` calculé par `reach_target`. *Les crêtes* : le limiteur qui
retient plus de 4 dB. `advice.stage_status` : « 3 points sur 5 », « -14,1 LUFS · prêt »,
« audio exporté ».

**Mesuré.** Le moteur mêle 60 s de cinq pistes, console réglée, en 1,9 s (32 fois le temps
réel). Son brouillon (176 s, quatre pistes qui jouent) : pistes du morceau entier en 9,2 s,
220 Mo sur le disque ; mesure en 2,7 s (64 fois le temps réel) ; trois minutes d'écoute
simulée à la cadence du lecteur pendant 3 552 gestes de console : un bloc calculé en 0,9 ms
(médiane), 5,3 ms au pire, **aucun bloc en retard** ; et pendant que le guide remesure le
mélange sans relâche : 1,7 ms en médiane, 87 ms au pire pour 139 ms d'avance, aucun retard
non plus. **Sans numba**, la mesure du mélange va à 0,3 fois le temps réel : elle ne part
qu'en entrant à l'étape Mixer ou en gardant une proposition, et le niveau à pousser ne se
calcule pas (`mixer.live()`). Banc du guide, 66 morceaux composés
menés par ses seules propositions : 1 à 5 gestes par morceau, aucun constat qui reste. Son
brouillon, du neutre au fichier : deux propositions au mixage, « Atteindre -14 LUFS » au
mastering — le fichier relu fait −14,0 LUFS, crête vraie −1,1 dB, plage 3,3 LU. **Relevé** :
le rendu d'une piste de trois minutes demande jusqu'à 1,7 Go le temps du calcul
(`core/render.py` travaille sur le son d'un seul tenant) — un morceau de dix minutes en
demanderait trois fois plus ; et les morceaux que l'application compose sont déséquilibrés
(basse 10 à 14 dB sous la batterie en médiane) : le guide le répare, composer équilibré
serait mieux.

Tests : `tests/test_mixdsp.py`, `tests/test_loudness.py`, `tests/test_mixer.py`,
`tests/test_mixguide.py`, `tests/test_atelier.py` (`TestLeCheminUnique`, `TestJouerUneSource`,
`TestLeMorceauEnAudio`, `TestReporterLeMixage`), aides `tests/aides_mix.py`,
`tests/aides_points.py`. **À entendre et à vérifier sur la machine** : la réverbération, la
console, le mastering, les propositions du guide — rien de tout cela n'a été écouté, tout
est mesuré ; un morceau écrit avec sa marge reportée.

### 4.61 Tirer une note : la déplacer, la rallonger, régler sa force (28 novembre 2026)

Chantier 4, partie A (conception :
`docs/superpowers/specs/2026-11-28-chantier-4-finir-des-deux-cotes-design.md`, §5). Dans
`delugeapp/core/atelier.py`, à la suite de `toggle_note` :

```python
SHORTEST_NOTE = 0.25        # la plus courte note qu'on laisse en la raccourcissant, en pas

def move_note(project, uid: int, key: str, note: int, step: int,
              to_note: int, to_step: int) -> NoteEvent | None
def resize_note(project, uid: int, key: str, note: int, step: int,
                length: float) -> NoteEvent | None
def set_note_velocity(project, uid: int, key: str, note: int, step: int,
                      velocity: int) -> int | None
```

* **`(note, step)` désigne la note présente dans la case** : celle qui y **part**, sinon celle
  qui y sonne encore (`_note_in_cell`). Une note hors de la grille — partie à 2,37 pas — est
  dans la case 2 dès son départ ; l'ancienne règle (`accent_note` : « partie avant, pas
  finie ») ne l'y voyait pas.
* **`move_note`** : le départ avance de `to_step − step` pas **entiers** (2,37 reste à x,37,
  aux bords du clip aussi), la hauteur devient `to_note` ; ramené dans le clip (premier pas,
  dernier pas, hauteurs 0 à 127) ; la durée est gardée, coupée à la fin du clip et au départ
  de la note suivante de même hauteur. **Refusé** (`None`, rien ne bouge) si le nouveau départ
  tombe *dans* une autre note de même hauteur — la machine ignorerait la seconde. Piste à une
  voix (CV) : les notes que la note déplacée recouvre sont retirées, comme quand on en pose
  une. Lâchée où elle était : `None`.
* **`resize_note`** : la durée devient `length` pas — `SHORTEST_NOTE` au moins —, jamais
  au-delà de la fin du clip ni du départ de la note suivante de même hauteur (de la note
  suivante tout court sur une piste à une voix, où rallonger ne retire rien). `None` s'il n'y
  a pas de note là, ou si sa durée ne change pas.
* **`set_note_velocity`** : une force de 1 à 100 ; rend la force posée, `None` sans note.
* Les trois lèvent `ValueError("clip inconnu")` pour une batterie.

Tests : `tests/test_atelier.py::TestDeplacerUneNote`.

### 4.62 Les lots de volume : relever, prévoir, écrire, revenir (28 novembre 2026)

Chantier 4, partie B (conception :
`docs/superpowers/specs/2026-11-28-chantier-4-finir-des-deux-cotes-design.md`, §6 ; la demande
d'un utilisateur : régler d'un coup le volume des synthés et des kits, par un filtre, tout le
reste suivant en proportion). `delugeapp/core/batch.py`, sans Qt :

```python
SHIFT_RANGE = (-12.0, 12.0); SHIFT_STEP = 0.5
KINDS = ("synth", "kit", "song")
ROLES = {"synth": ("synth",), "kit": ("kit",), "song": ("synth", "kit")}
KEPT = 10                                   # lots gardés

def level_of(raw: int) -> float             # le cran, 0 à 50 (fixedpoint.to_unit × 50)
def raw_of(level: float) -> int
def shifted(raw: int, db: float) -> int     # cran × 10^(dB/40), buté à 50

@dataclass(frozen=True) class Setting: shift = 0.0; level = None
@dataclass(frozen=True) class Spot: start, end, role, owner, raw
@dataclass class Reading: rel, size, mtime_ns, digest, spots, left, error = ""
def read_spots(data: bytes, kind: str) -> tuple[list[Spot], list[str]]
def survey(sd, kind, rels, progress=None, should_stop=None) -> list[Reading]

@dataclass class Plan: kind, settings, items ; changed(), counts(), summary(), to_text()
def plan(kind, readings, settings: dict[str, Setting]) -> Plan      # pur calcul

def edit(data: bytes, changes) -> bytes
def verify(original: bytes, edited: bytes, kind, changes) -> str    # "" : prouvé
@dataclass class Outcome: written, refused, folder, undone, stopped ; summary()
@dataclass class Batch: folder, when, kind, settings, files, undone
def apply(sd, plan, store, progress=None, should_stop=None, now=None) -> Outcome
def batches(store) -> list[Batch]; def last_batch(store, sd=None) -> Batch | None
# Le ménage (_prune) garde les KEPT = 10 derniers lots de chaque nature : des lots de presets
# ne chassent pas l'original d'un morceau.
def undo(sd, batch, progress=None, should_stop=None) -> Outcome
```

* **La loi.** Le cran va de 0 à 50 ; le niveau suit le **carré** du cran (firmware de la
  machine, `getFinalParameterValueVolume` — la même loi pour le volume d'un son
  (`GLOBAL_VOLUME_POST_FX`), d'un kit et du morceau (`UNPATCHED_VOLUME`)). Décaler de *d* dB :
  cran × 10^(*d*/40). −6 dB ramènent 40 à 28,3 ; −12 dB le divisent par deux. Au-delà de 50, le
  volume **bute** (`CAPPED`) ; un volume à zéro reste à zéro. Le cran se convertit par
  `fixedpoint.to_unit/from_unit` : un cran 40 écrit par l'application (`0x4CCCCCCC`) se relit
  40,0 et « le même cran 40 » ne le récrit pas.
* **Le relevé travaille sur les octets** (`songinsert._elements`), pas sur le modèle : quatre
  fichiers de sa carte ne sont pas de l'UTF-8 valide, et c'est dans les octets qu'on écrit.
  Porteurs du volume : `sound/defaultParams` (preset), `kit/defaultParams` (kit — le volume du
  kit entier, pas celui de ses rangées), et, dans un morceau, `instrumentClip/soundParams`,
  `instrumentClip/kitParams`, `instruments/sound|kit/defaultParams`. Le volume est l'attribut
  `volume` de la balise ouvrante, sinon l'enfant direct `<volume>` ; sa valeur doit être
  `0x` + 8 chiffres hexadécimaux — une courbe est **laissée** (`AUTOMATED`), toute autre forme
  aussi (`ODD_VALUE`) ; un fichier sans volume (`NO_VOLUME`) ou illisible (`UNREADABLE`) est
  laissé, et le plan le dit. Mesuré sur sa carte : 912 presets (741 en attribut, 171 en
  élément ; crans 13,3 à 50, **103 au cran 50**), 44 kits (crans 22,7 à 43,4), 56 morceaux
  (150 volumes de clips de synthé, 79 de kits, un seul automatisé).
* **Le plan est un pur calcul** : par rôle, un `Setting` — un écart, ou un cran (le cran
  l'emporte). Un fichier **change**, reste **le même**, ou est **laissé** ; `summary()` le dit
  en une phrase (« Volume −3 dB : 37 presets changent, 2 butent au maximum, 1 laissé. »).
* **Écrire** (`apply`) : carte ouverte en écriture (`require_writable`) ; **un morceau aussi,
  en place** (3 décembre 2026, à sa demande, plutôt qu'une version neuve numérotée) — la
  seule réécriture d'un morceau que fait l'application : la règle tient à ce qu'un
  aller-retour par le modèle n'est pas prouvé stable à l'octet, et le lot n'en fait pas
  (vérifié sur une vraie copie de ses 56 morceaux : −3 dB, +12 dB, cran 25 — seules les places
  des volumes changent, le modèle relit chacun, l'annulation rend l'octet d'origine). Pour
  chaque fichier qui change : relu, refusé si son
  empreinte n'est plus celle du relevé (« a changé depuis l'aperçu ») ; les dix caractères de
  chaque valeur sont remplacés par dix caractères (`0x%08X`) ; `verify` prouve sur les octets
  que rien d'autre ne diffère et que le relevé du nouveau texte donne les valeurs voulues ;
  l'original est copié dans `store/<AAAAMMJJ-HHMMSS>/fichiers/<rel>` — **hors de la carte** —
  et relu ; **sa ligne est écrite au journal** ; alors seulement le fichier est écrit à côté
  puis remplacé (`os.replace`), et relu. Les `KEPT` derniers lots sont gardés. Il n'y a
  **pas de `.bak`** à côté des fichiers : le lot peut en toucher des centaines.
* **Ce qu'une coupure laisse.** La ligne de journal **précède** l'écriture : tout s'arrête
  net juste après le remplacement, le fichier récrit a son retour ; juste avant, il reste une
  ligne pour un fichier intact, que l'annulation passe. `journal.json` s'écrit **à côté puis
  remplace l'ancien** : coupée au milieu, son écriture ne rend pas le lot illisible. Un
  arrêt demandé (`Outcome.stopped`) laisse de même un lot qu'on peut annuler.
* **Chaque étape qui échoue défait les précédentes** : la ligne qui ne s'écrit pas, l'écriture
  qui échoue — le fichier n'est pas touché, il quitte le journal, sa copie gardée s'en va ;
  le fichier relu qui n'est pas celui voulu, **ou qu'on ne peut pas relire** — l'original est
  remis, avec sa date ; et si même la remise échoue, l'original est **mis à part** dans
  `store/a-remettre/<date>/<rel>`, que le ménage n'efface jamais, et le refus dit où il est.
  Un journal sans fichier n'est pas un lot ; un dossier sans journal n'est jamais effacé.
* **Revenir** (`undo`) : chaque fichier encore tel que le lot l'a laissé retrouve ses octets
  **et sa date d'avant** (une copie de travail qui n'avait pas envoyé le lot n'a plus rien à
  envoyer) ; un fichier changé depuis est laissé, et c'est dit ; un fichier **déjà tel
  qu'avant le lot** est passé sans un mot. Arrêtée en chemin, l'annulation se **reprend** — la
  même commande remet le reste.
* **Quand un lot se referme** (relecture à regard neuf, 28 novembre). Il reste « à annuler »
  tant qu'une remise peut encore se faire : l'annulation a été arrêtée (`Outcome.stopped`),
  ou un fichier n'a pas pu être remis **pour l'instant** — verrouillé, illisible, la carte
  qui décroche (`Outcome.pending`, `_Later`). Il est marqué annulé quand il n'y a **plus rien
  à y faire** : chaque fichier est remis, l'était déjà, a changé depuis le lot, n'existe
  plus, ou a perdu son original gardé — sinon il resterait « le dernier lot » pour toujours
  et cacherait ceux d'avant.
* **Un lot ne s'annule que sur sa carte** : le journal note sa racine (`Batch.card`) ;
  `last_batch(store, sd)` ne rend que le dernier lot de cette carte, et `undo` lève
  `PermissionError` ailleurs — sur une copie faite avant le lot, tout y serait « déjà tel
  qu'avant », et le lot se refermerait sans rien remettre.
* **L'ordre des lots est celui des dossiers, pas de l'horloge** : un dossier neuf se range
  après tous ceux qui existent (`_new_folder`, `_rank` : la date, puis un numéro) — une
  horloge qui recule ferait sinon passer le lot qu'on écrit pour le plus ancien, que le
  ménage efface. L'heure vraie est dans le journal (`when`).
* **Le son d'un preset, le kit d'un kit, est la racine de son fichier** (`_holder`) : un
  morceau relevé comme un preset n'a aucun volume — un lot de presets ne touche jamais un
  morceau, et cela tient au fichier, pas à l'étiquette du lot.

Vérifié sur une vraie copie des 912 presets et des 44 kits de sa carte
(`.superpowers/outils/c4b_verifie_carte.py`) : −3 dB, +12 dB, cran 25 — chaque fichier écrit
ne diffère de l'original qu'aux places des volumes, le modèle relit les valeurs voulues, le
rendu baisse de 3,00 dB, l'annulation rend chaque fichier octet pour octet ; ses 56 morceaux
aussi, depuis le 3 décembre (seules les places changent, le modèle relit chacun, l'annulation
rend les 56 empreintes) ; la copie fantôme est intacte.

Tests : `tests/test_lots.py` (la loi, le relevé, le plan, écrire, annuler, la copie de
travail).

---

### 4.63 Le mixage est celui du Deluge : la tranche, le master du morceau, l'écoute, l'écriture (28 novembre – 2 décembre 2026)

Chantier 4, partie C (conception :
`docs/superpowers/specs/2026-11-28-chantier-4-finir-des-deux-cotes-design.md`, §7 ; plan :
`docs/superpowers/plans/2026-11-28-chantier-4c-mixage-du-deluge.md`). **Remplace** la part de
§4.60 qui portait le studio de l'ordinateur : l'égaliseur à trois bandes, le compresseur et la
pompe d'une tranche, les deux retours (réverbération, écho) ne sont plus dans le moteur ni dans
`mixdsp` ; chaque bouton de la console est un réglage de l'instrument sur la machine, rendu par
le calcul du firmware (`v1.3.0`) et écrit dans le morceau.

**La tranche** — `delugeapp/core/mixer.py` et `delugeapp/core/strip.py`, sans Qt :

```python
@dataclass class DelugeStrip:        # au cran du Deluge ; None : « tel que le son le porte »
    hpf, bass, treble, comp, duck, reverb, echo                     # 0..50 (grave, aigu ±25)
    bass_freq, treble_freq, comp_ratio, comp_attack, comp_release, echo_time   # avancé
    def neutral(self) -> bool
@dataclass class Strip: gain = 0.0; pan = 0.0; deluge: DelugeStrip
@dataclass class DelugeMaster: comp, room, comp_ratio, comp_attack, comp_release,
                               comp_hpf, comp_blend, damping, width     # None : le morceau
@dataclass class Mix: strips; master; song: songmaster.SongMaster   # song : lu, pas réglé
# DelugeStrip, Strip, DelugeMaster, Master, Mix refusent un attribut qui n'est pas un champ
# (_OnlyFields) : un réglage du studio d'avant posé dessus lève AttributeError.

# strip.py
KEYS = ("hpf", "bass", "treble", "comp", "duck", "reverb", "echo")
ADVANCED = ("bass_freq", "treble_freq", "comp_ratio", "comp_attack", "comp_release",
            "echo_time")
def carried(target, key) -> int          # ce que le son ou le kit porte, au cran
def shown(target, settings, key) -> int  # le voulu, sinon le porté
def changes(target, settings) -> list[tuple[str, int, int]]   # (bouton, avant, après)
def applied(target, settings, source=False)   # une copie réglée ; au neutre = l'original
def pump_source(kit)                      # une copie dont la grosse caisse (sinon la
                                          # première rangée) envoie au sidechain
def describe(target, settings, key) -> str    # « ≈ 266 Hz », « 4 : 1 »…
def threshold_raw(level) -> int; def threshold_level(raw) -> int
```

* Une seule fonction (`applied`) fait la copie réglée, pour l'écoute et pour l'écriture. Seul
  ce qui change est posé : un réglage déjà au cran voulu garde sa valeur exacte.
* La pompe d'un synthé est le câble « compressor » → `volumePostReverbSend`, force positive
  `(922337203685477 × 100 × k) >> 32` ; celle d'un kit, `sidechainCompressorVolume`. Le seuil
  du compresseur est `compressorThreshold` au cran « demi-précision » (`(k × 85899345) >> 1`),
  recopié dans `thresh` de l'`<audioCompressor>`.

**Le master du morceau** — `delugeapp/core/songmaster.py` : `SongMaster` (dictionnaires de
textes bruts de `<reverb>`, de son `<compressor>`, de l'`<audioCompressor>` du morceau) ;
`new()`, `read(root)`, `model(master)` (sans attribut `model` : Freeverb, 0) ; `KEYS = ("comp",
"room")`, `ADVANCED` (taux, attaque, relâche, passe-haut de détection, dosage, amortissement,
largeur) ; `carried/shown/changes/applied/describe` comme une tranche ;
`reverb_settings(master, settings) -> dsp.ReverbSettings` ; `compressor(master, settings) ->
dsp.MasterCompressor`. Seuil : bouton `L << 24`, affiché `L × 50 / 128` ; réverbération : cran
`round(valeur / 2³¹ × 50)`. Un morceau écrit sans `model` reçoit `model="0"`.

**L'écoute** — `render.py`, `dsp.py`, `atelier.py` :

* `dsp.instrument_compressor(stereo, threshold, post_fx, settings)` : le compresseur d'un son
  (`RMSFeedbackCompressor::renderVolNeutral`, gain de base 1,35) ; `dsp.OutputStage.set(comp)`
  change les réglages du compresseur maître sans repartir de zéro.
* `render.kit_stage(kit, dry, send, bpm, hits, reverb, pump)` : l'étage d'un kit
  (`GlobalEffectableForClip::renderOutput`) — saturation, filtres, réduction, mod FX,
  égaliseur, écho, envoi, place, pompe, compresseur, dans l'ordre du firmware.
* `render.ReverbPump`, `render.reverb_pump(things, manual, floor)` : la réverbération unique du
  morceau pompe avec le son — ou le kit — qui lui envoie le plus (`updateReverbParams`) ;
  `render_parts(…, reverb=None, pump=_OWN)`.
* Cache à deux étages : `"voix#" + partie` garde les voix additionnées (vue `_voice_view`,
  sans ce que seuls les effets lisent) ; un réglage d'effets ne refait que les effets.
* `atelier.passage` applique la tranche à une **copie** du son ou du kit (le projet ne bouge
  pas) ; une piste MIDI ou CV n'en reçoit rien. Une tranche qui **demande** une pompe
  (`deluge.duck > 0`) quand aucune rangée de la batterie ne l'envoie arme la grosse caisse
  (`strip.pump_source`) — à l'écoute comme à l'écriture (`_armed_source`) ; une pompe que le
  son porte sans y être demandée reste ce qu'elle est sur la machine. La question se pose au
  kit, pas aux coups du passage.
* `atelier.CacheView(shared, prefix)` (`MutableMapping`) : lit tout le cache partagé — chaque
  entrée porte son empreinte —, n'écrit que sous `(prefix, clé)` ; la mesure du guide
  (`"guide"`), la copie d'une proposition (`"jumeau"`) et le rendu sans pompe (`"sans-pompe"`)
  s'en servent : rien ne chasse ce que la boucle garde.
* `atelier.unpumped_tracks(passage, sd, cache, should_stop, sr) -> dict | None` : les pistes
  qui pompent, rendues sans leur pompe ; `atelier.measure_mix(passage, mix, sd, cache, roles,
  wet, audible, section, bars, should_stop)` : la mesure du guide, le niveau d'une piste qui
  pompe lu **avant** sa pompe (décision 107 du chantier 2) — `mixanalysis.measure(…,
  unducked=)` ajoute au niveau lu l'écart des deux rendus bruts.
* `raw_tracks(…, only=None)` : seules ces pistes, les coups de sidechain restant ceux du
  passage entier.

**L'écriture** — `atelier.to_song_spec(…, report_mix=True)` : le niveau de la tranche et la
marge deviennent le volume, la place le panoramique (celui de l'étage d'un kit aussi) ; chaque
réglage de la tranche se pose sur le son ou le kit écrit (`_report_on`), la rangée armée
envoie au sidechain, `master.deluge` s'applique au master du morceau. `mix_report(project)`,
`master_report(project)` et le plan disent chaque changement (« passe-haut 0 → 20 », « Sortie
du Deluge : colle 0 → 20 », « Batterie : sa rangée « KICK » déclenche la pompe ») et ce qui
reste sur l'ordinateur. `reportable(project)` ; `writing_mode/writing_notes/untouched(project,
report=False)` : un morceau de la carte dont le mixage est à reporter est **rebâti**.
`strip_target(project, uid)` : ce que règle la tranche — le son (même généré), le kit, `None`
pour MIDI et CV. Un synthé sans preset s'écrit avec la graine de l'écoute
(`style.seed + uid`). Un kit sans document dont l'écho est réglé gagne son `<delay>`.

**Les brouillons d'avant** — `load_draft` reconnaît une console du studio d'avant et la
convertit (`_convert_mix`, lue dans `__dict__`) au plus proche réglage de la machine : passe-haut
par la loi du cran, égaliseur par `40·log10(1 + c/25)`, compression ×40, pompe au cran qui retire
autant, envois par les équivalences du guide ; le médium et les deux retours partent ; la note
(`meta["converted"]`) se dit une fois.

**Mesuré** : sur sa carte, l'étage des 44 kits et le compresseur des sons sont au neutre (rien
à comparer : portés d'après le firmware) ; 40 de ses 56 morceaux sont en Freeverb implicite ; un
envoi de réverbération recalcule sa boucle de 8 mesures en 0,12 s (0,24 s sans le second étage
du cache) ; sur la basse du projet d'essai, la pompe à 45 retire 0,12 dB au niveau lu.

### 4.64 Deux masterings : le Deluge et le fichier audio (2 décembre 2026)

Chantier 4, partie D (conception :
`docs/superpowers/specs/2026-11-28-chantier-4-finir-des-deux-cotes-design.md`, §8 ; plan :
`docs/superpowers/plans/2026-11-28-chantier-4d-master-audio.md`). **Remplace** la part de §4.60
qui portait la sortie de l'ordinateur (ton, colle, largeur, niveau poussé, plafond, à même
`Master`) : ce qui reste sur la machine est le master du Deluge (§4.63) ; ce qui n'est que dans
le fichier exporté est le **master du fichier**, une chaîne de six modules.

**La chaîne** — `delugeapp/core/mixer.py`, `delugeapp/core/mixdsp.py`, sans Qt :

```python
@dataclass class AudioMaster:      # dans Master.audio ; tout au neutre : pas un échantillon touché
    clean_hpf = 0.0; mono_below = 0.0                       # 1. nettoyer (Hz, 0 : éteint)
    eq_low, eq_lowmid, eq_highmid, eq_high = 0.0            # 2. égaliser (dB, ±12)
    eq_low_hz=200, eq_lowmid_hz=500, eq_highmid_hz=2500, eq_high_hz=5000
    eq_lowmid_q = eq_highmid_q = 0.7                        #    (avancé)
    dyn_low, dyn_mid, dyn_high = 0.0; dyn_x1=200; dyn_x2=2500; glue = 0.0   # 3. dynamique
    warmth = 0.0                                            # 4. chaleur (0..1)
    width = 1.0                                             # 5. largeur (0..2)
    drive = 0.0; ceiling = -1.0                             # 6. niveau (dB ; dBTP)
    def neutral(self) -> bool
    def tilted(self, tone) -> AudioMaster   # la bascule d'avant : plateaux ∓3·tone à 250 Hz / 4 kHz
MODULES = {"clean": …, "eq": …, "dyn": …, "warmth": …, "width": …, "level": …}  # ses champs
LISTEN_MODES = ("fichier", "deluge"); CHECKS = ("mono", "phone")
Engine.set_listen(mode); Engine.set_check(mode | None); Engine.set_match(db)
Engine.input_meter: _InputMeter | None     # posé par la mesure : l'entrée de la chaîne

# mixdsp
clean_block(x, hpf_hz, state)        # passe-haut Butterworth 24 dB/oct
mono_bass_block(x, below_hz, state)  # le côté seul, passe-haut Linkwitz-Riley 24 dB/oct
eq4(low, lowmid, highmid, high, low_hz…, lowmid_q, highmid_q) -> (4, 5)  # plateau, 2 cloches, plateau
split3(x, low_hz, high_hz, state) -> (grave, médium, aigu)   # LR4 ; somme au module plat
band_settings(amount, ref_db) -> (seuil, taux, rattrapage)   # 3..12 dB sous ref, 1..3, moitié
warmth_block(x, amount)              # x + a·(tanh(k·x)/k − x), k = 1 + 3a
phone_filter() -> (4, 5)             # 150 Hz – 6 kHz, 24 dB/oct
```

* **L'ordre** (`Engine._output`, `_chain`, `_run_chain`) : la marge, la sortie du Deluge
  (`_deluge_stage` — elle tourne toujours), puis la chaîne, qui part de la machine
  (`master.machine`) ou du mélange net : nettoyer, égaliser, trois bandes (chacune contre le
  niveau fort du mélange et la part qu'un spectre équilibré lui donne, `BAND_OFFSETS_DB`), la
  colle, la chaleur, la largeur, le limiteur. À l'écoute « fichier », on entend la chaîne ; à
  l'écoute « deluge », la sortie de la machine **retardée comme la chaîne** (`_delayed`, 220
  échantillons : le limiteur anticipe) et écrêtée à la pleine échelle, sa crête lue avant. La
  chaîne tourne aussi à l'écoute « deluge ». Enfin, pour l'oreille seule (`_ear`), l'écoute de
  contrôle et le gain du niveau égal.
* **Rien ne saute** (relecture finale) : quand la chaîne change — un bouton, [Avec] / [Tel quel]
  —, la tranche se rend avec l'ancienne (sur `_ChainState.copy()`) et la nouvelle, et la sortie
  fond de l'une à l'autre **à l'heure du limiteur** (`Engine._late` : rien sur les 220 premiers
  échantillons, que l'anticipation tient des deux côtés, puis une rampe) ; le limiteur change de
  plafond sans repartir de zéro (`Limiter.set_ceiling`, `Limiter.copy`). Fondent de même : une
  écoute à l'autre (`_late`), une écoute de contrôle à l'autre, la machine au mélange net
  (l'entrée de la chaîne), le gain du niveau égal (`_late`). Un module au neutre ne calcule rien.
* `Engine.set_listening(mix, audible, source, listen, check, match)` : tout ce qu'on entend sous
  un seul verrou. `Engine.set_refs(refs)` : le niveau fort de chaque piste sur le morceau entier
  (`SongMeasure.refs`, rempli par la mesure) — une section en boucle règle sa colle et sa
  dynamique comme l'export ; sans lui, contre ce qui est chargé.
* **L'écoute « fichier » est l'export** (une section l'est dès que le morceau est mesuré) ;
  l'écoute « deluge » est ce que jouera le morceau écrit ; une écoute de contrôle et le gain du
  niveau égal ne passent ni dans les vumètres, ni dans la mesure, ni dans l'export, ni dans le
  projet. `master_song` (l'export) ne mesure pas l'entrée de la chaîne.

**La mesure de l'entrée** — `InputMeasure` (dans `SongMeasure.input`) : continu (< 5 Hz),
infra-grave (5–30 Hz), côté du grave (< 120 Hz) et au-dessus, en pour-cent de l'énergie
(corrigés par Parseval) ; corrélation ; niveau fort (95ᵉ centile des fenêtres de 400 ms) et
plage (95ᵉ − 10ᵉ, fenêtres à plus de 40 dB sous la plus forte écartées) de trois bandes
(`INPUT_SPLIT = (200, 2500)`, Butterworth d'ordre 8, complémentaires en puissance) ; spectre,
niveau, crête vraie ; crête de la machine avant l'écrêtage ; niveau de chaque section.
`measure_song(…, sections=None, inputs=True)` ; `reach_target` ne la refait pas
(`inputs=False`). `loudness.Integrator.section_levels(starts, end)` : la moyenne des niveaux
courts d'une section (une fenêtre sous 3 s, `-inf` sous 400 ms, silence sous la porte absolue).

**L'assistant** — `delugeapp/core/mastering.py` :

```python
STRENGTHS = ("leger", "equilibre", "appuye")          # ×0,5, ×1, ×1,5 — l'égaliseur : la
                                                      # moitié du chemin, tout, tout à ±6 dB
@dataclass class ModuleAdvice: module; state ("ok"|"voir"|"attente"); measured; proposal; why
def advise(measure, master, reference=None, drive=None) -> dict[str, ModuleAdvice]
def propose(measure, master, strength="equilibre", reference=None, drive=None) -> AudioMaster
def spectrum_slope(spectrum) -> float | None           # dB par décade, 50 Hz – 10 kHz
def target_slope(reference) -> (pente, d_après_la_référence)
```

Il lit l'entrée de la chaîne (jamais sa sortie : il courrait après ses propres réglages).
Nettoyer : plus de 1 % de continu et d'infra → passe-haut 25 Hz ; plus de 10 % de côté dans le
grave → grave en mono sous 120 Hz. Égaliser : une pente à plus de 3 dB par décade de −5 (ou de
la référence) → deux plateaux, trouvés par dichotomie, ±4 dB (±6 « appuyé ») ; une bosse du
bas-médium (200–500 Hz) de plus de 3 dB → la cloche en retire la moitié ; « réglé » quand la
chaîne tient la bosse au moins comme la proposition (à 0,3 dB près). Dynamique : une bande dont
la plage dépasse la plus grande des deux autres de plus de 6 dB → son bouton, l'excès sur 12 dB
(au plus 1). Chaleur : un goût, « appuyé » seul (0,25). Largeur : sous 0,5 % de côté au-dessus
du grave le morceau est mono, rien ; de 0,5 à 4 % → 1,15 ; au-delà, une corrélation sous 0,3 →
0,9 ; bornée à 0,5–1,5. Niveau : la destination (`reach_target`), plafond −1 dBTP ;
un limiteur qui retient plus de 1,5 dB est « à voir ». Nettoyer et le niveau ne dépendent pas
de la force. Sans mesure, tout attend et `propose` rend la chaîne telle quelle.

**Le guide** — sept points (`MASTER_POINTS = ("sortie", "grave", "couleur", "dynamique",
"largeur", "niveau", "cretes")`) : le premier pour la sortie du Deluge (saturée, trop basse),
les six autres reprennent les états et les propositions de l'assistant, sur le fichier. Le
ruban de l'étape dit les deux côtés : « Deluge prêt · fichier … ».

**L'écriture et l'export** — `atelier.to_song_spec` n'écrit rien du master du fichier ; le plan
le dit (« Ne contient pas : le master audio — il n'est que dans le fichier exporté — … »).
`atelier.file_contents(project)` dit ce que contient le fichier (la sortie choisie, les modules
réglés) ; `export_master` passe par le même moteur que l'écoute « fichier ».

**Les brouillons d'avant** — `load_draft` passe la sortie d'un brouillon d'avant la partie D
dans le master du fichier (`_convert_master`, lue dans `__dict__`) : le ton devient la bascule
de l'égaliseur (`AudioMaster.tilted`, les plateaux exacts de `mixdsp.tilt`) ; colle, largeur,
niveau poussé, plafond à l'identique — le son ne change pas.

**Mesuré** (2 décembre 2026, sa machine) : la chaîne, tous modules ouverts, 0,94 ms par tranche
de 2 048 échantillons (médiane ; 0,39 au neutre). Après la relecture (3 décembre, ancien et
nouveau code en alternance, la machine plus chargée ce jour-là) : neutre et chaîne ouverte
inchangés (1,2 et 2,8 ms des deux côtés) ; l'écoute « deluge », où la chaîne tourne maintenant
aussi, passe de 0,7 à 2,8 ms — 6 % d'une tranche de 46 ms ; la mesure d'un
morceau passe de 3,0 à 5,2 s avec l'entrée ; l'export de son brouillon de 176 s, 23 à 27 s
(pistes refaites). Sur 66 compositions et ses 11 morceaux de plus de 30 s, la proposition
« équilibrée » n'en dégrade aucun ; son brouillon, du neutre (−20,9 LUFS, −2,3 dBTP), finit à
−18,1 LUFS pour −18, −1,1 dBTP, les sept points réglés.

## 5. Contrats de l'interface

### 5.1 `delugeapp/ui/theme.py`
```python
# Toutes les constantes de §2, plus :
FONT_UI = "Segoe UI"; FONT_MONO = "Consolas"
RADIUS = 8; PAD = 12
def qss(accent: str = GOLD) -> str          # feuille de style complète de l'application
def apply_theme(app: QApplication, accent: str = GOLD) -> None
def pad_color(i: int) -> str                # PAD_CYCLE[i % 12]
def category_color(name: str) -> str        # couleur stable par nom de catégorie (hash)
def severity_color(sev: str) -> str
def mix(c1: str, c2: str, t: float) -> str
def with_alpha(c: str, a: float) -> str     # 'rgba(…)'
def accent_qss(accent: str) -> str          # la seule partie colorée, que chaque page pose sur elle
def accent_values(accent: str) -> dict      # teintes dérivées d'un accent
def lit_fill(color: str) -> tuple[str, str, str]   # (haut, bas, encre) d'un pad allumé, lisible à 4,5
```
`qss(accent)` = partie commune + `accent_qss(accent)`. **Toute propriété de
couleur d'un contrôle vit dans la partie colorée, avec tous ses états** —
voir §5.22.
Le QSS doit couvrir : `QMainWindow`, `QWidget`, `QLineEdit`, `QPushButton` (normal/hover/pressed/
checked/disabled), `QToolButton`, `QComboBox` + vue déroulante, `QTableView`/`QTreeView` +
`QHeaderView` (lignes alternées, sélection en or translucide), `QScrollBar` fins, `QSlider`,
`QProgressBar`, `QTabWidget`, `QSplitter`, `QMenu`, `QToolTip`, `QGroupBox`, `QCheckBox`,
`QRadioButton`, `QSpinBox`/`QDoubleSpinBox`, `QStatusBar`, `QDialog`, `QListView`, `QTextEdit`.

### 5.2 `delugeapp/ui/icons.py`
```python
def icon(name: str, color: str = PAD_WHITE, size: int = 20) -> QIcon
    """Icônes dessinées en QPainter (aucun fichier externe). Noms requis :
       dashboard, samples, synth, kit, song, wand, tools, health, settings, play, stop, search,
       refresh, folder, save, export, import, trash, star, tag, wave, dice, copy, link, warning,
       check, chevron-right, chevron-down, chevron-left, plus, minus, filter, grid, list, info,
       backup, midi."""
def app_icon(size: int = 256) -> QIcon      # emblème : 4x4 pads colorés, disque sombre, anneau or
def pad_pixmap(colors, size=64) -> QPixmap
```

### 5.3 `delugeapp/ui/tasks.py`
```python
class Worker(QObject):
    progress = pyqtSignal(object); finished = pyqtSignal(object); failed = pyqtSignal(str)
    def __init__(self, fn, *args, **kwargs)
    def run(self) -> None
    def cancel(self) -> None
    @property
    def cancelled(self) -> bool
def run_task(parent, fn, *args, on_result=None, on_progress=None, on_error=None,
             title="Traitement…", modal=False, **kwargs) -> Worker
    """Lance fn dans un QThread, affiche une barre de progression dans la barre d'état
       (ou une QProgressDialog si modal). La fonction reçoit `progress=` et `should_stop=`
       si elle les accepte (inspection par `inspect.signature`)."""
```

### 5.4 Widgets (`delugeapp/ui/widgets/`)
```python
# common.py
class Card(QFrame)          # panneau arrondi avec titre optionnel et trait or
    def __init__(self, title="", parent=None); def body(self) -> QVBoxLayout
class StatTile(QFrame)      # grande valeur + libellé + couleur de pad + icône
    def __init__(self, label, value="—", color=GOLD, icon_name="", parent=None)
    def set_value(self, v): ...
class SectionTitle(QWidget) # titre + trait or (title_block du guide)
class TagChip(QWidget)      # étiquette colorée cliquable, signal clicked/removed
class SearchBar(QLineEdit)  # avec icône loupe et effacement, signal searchChanged (debounce 250 ms)
class Badge(QLabel)
class EmptyState(QWidget)   # illustration + message + bouton d'action
class BusyBar(QProgressBar)
class ElidedLabel(QLabel)
class StarRating(QWidget)   # 0..5 étoiles, signal changed(int)
class KeyValueTable(QTableWidget)   # affichage clé/valeur en lecture seule
class LitPad(QWidget)       # icône sur un pad allumé, halo compris
class PadEmblem(QWidget)    # l'emblème du guide, qui joue tant qu'il est visible
class ScoreRing(QLabel)     # note de santé dans une couronne d'encodeur (setText comme un QLabel)
class SegmentMeter(QWidget) # jauge en segments, comme une rangée de pads
class GrilleAdaptative(QObject)  # grille qui passe de N à M colonnes selon la place visible
class RangeeAdaptative(QObject)  # rangée de panneaux qui s'empile quand la place manque
def glow(widget, color, blur=26, alpha=0.55)  # halo d'un pad allumé, éteint avec son bouton
def pad_dot(color, size=11) -> QPixmap        # pastille d'une ligne de liste, en cache
# RowTableModel : colonne (libellé, extracteur, largeur, alignement[, formateur[, pastille]]),
# `pastille(valeur brute) -> couleur` pose un petit pad devant le texte (DecorationRole).

# chrome.py — la façade (§5.42)
class Wordmark(QWidget)     # « NOCTILUCA », en magenta espacé
class OledDisplay(QPushButton)   # l'écran : set_display(étiquette, ligne, ton), flash(message)
class SpacePad(QAbstractButton)  # le pad d'un espace dans la colonne : 64 × 60, son nom dessous
class TabPad(QAbstractButton)    # l'onglet d'une page dans l'en-tête ; width_for, set_compact
class PadButton(QAbstractButton) # une touche ronde tracée à la main (lecteur, « ? », « ≡ »)
class TransportPill(QWidget)     # la pastille des touches : écouter, arrêter — et la boucle
class TopDeck(QWidget)           # le lecteur commun de la barre du haut
class Readout(QWidget)           # un afficheur : une valeur, son nom dessous
class OutputMeter(QWidget)       # le niveau de sortie : dix-sept voyants par canal
class DelugePill(QAbstractButton)  # la pastille du Deluge : set_state, set_label, set_detail
class LevelSwitch(QAbstractButton) # Simple | Avancé, dans la barre d'état
class LedStrip(QWidget)     # filet lumineux à la couleur de la page
class Backdrop(QWidget)     # le fond de la fenêtre, et sa lueur à la couleur de la page

# art.py (ui/) — dessins du guide, QtGui seul
def circuit(w, h, color, seed=0, dpr=1.0, density=0.42, fade=(0.20, 0.62)) -> QPixmap  # en cache
def paint_pad(p, rect, color, glow=0.30, radius=None, sheen=True)
def paint_off_pad(p, rect, diode=True, radius=None, tint="", alpha=1.0)
def paint_glow(p, rect, color, strength=0.35, spread=0.9)
def palette_for(color) -> list[str]   # la couleur de la page cinq fois sur neuf

# padgrid.py
class PadGrid(QWidget)
    """Grille de pads façade Deluge (par défaut 16x8). set_colors(matrice), signal padClicked(x,y),
       padHovered(x,y). Utilisé pour la vignette des morceaux, l'éditeur de motifs, le visualiseur."""
    def set_grid(self, cols, rows); def set_colors(self, m); def set_cell(self, x, y, color)
    def set_playhead(self, col: int | None)
class SongPreview(PadGrid)  # 18x8 depuis Song.preview_colors()
class StepSequencer(PadGrid)# édition de Pattern, signal patternChanged(Pattern)

# waveform.py
class WaveformView(QWidget)
    """Affiche des pics (numpy (N,2)), sélection par glisser, curseur de lecture, zoom molette,
       marqueurs de zone (start/end), grille temporelle. Signaux : selectionChanged(a,b),
       positionClicked(t), zoneChanged(start,end)."""
    def set_peaks(self, peaks, duration, sample_rate=44100)
    def set_position(self, t); def set_zone(self, a, b); def clear()

# envelope.py
class EnvelopeEditor(QWidget)
    """ADSR interactif (4 poignées). Signal changed(dict) avec attack/decay/sustain/release en 0..50."""
    def set_adsr(self, a, d, s, r); def adsr(self) -> tuple[int,int,int,int]

# knob.py
class Knob(QWidget)
    """Encodeur doré (cf. style.py). Molette et glisser vertical. Signal valueChanged(int).
       Affiche le nom et la valeur 0..50 (ou -25..25 si bipolaire)."""
    def __init__(self, label="", value=25, minimum=0, maximum=50, bipolar=False, color=GOLD)

# piano.py
class PianoKeys(QWidget)
    """Clavier 3 octaves, notes surlignables (gamme/accord), signal noteOn(int)/noteOff(int)."""
    def set_highlight(self, notes: list[int], color=GOLD); def set_range(self, lo, hi)

# filtercurve.py
class FilterCurve(QWidget)  # réponse LPF/HPF + résonance, mise à jour en direct
class SpectrumView(QWidget) # spectre (depuis render.spectrum) en échelle log
```

### 5.5 Pages (`delugeapp/ui/pages/`)
Chaque page est une `QWidget` avec ce contrat :
```python
class XxxPage(QWidget):
    status = pyqtSignal(str)                 # message pour la barre d'état
    def __init__(self, ctx: AppContext, parent=None)
    def refresh(self) -> None                # appelée quand la page devient visible ou après un scan
    TITLE: str ; ICON: str                   # titre (français, marqué N_) et nom d'icône
```
`AppContext` (défini dans `mainwindow.py`, importable sans cycle — le placer dans `delugeapp/ui/context.py`
si nécessaire… **NON : le placer dans `delugeapp/config.py`** pour éviter tout cycle) :
```python
@dataclass
class AppContext:
    settings: Settings
    sd: SDCard | None
    lib: Library
    player: Player           # instance unique
    def sd_or_warn(self, parent) -> SDCard | None   # affiche un avertissement si pas de carte
```
> **Note d'implémentation :** `AppContext` vit dans `delugeapp/config.py` et n'importe **aucun**
> module UI. Ses champs `sd`, `lib`, `player` sont typés en commentaire pour éviter les imports
> circulaires (`from __future__ import annotations` + `typing.TYPE_CHECKING`).

**dashboard.py — « Accueil »** (refonte du 23 octobre 2026, §5.30)
« Que voulez-vous faire ? » : quatre portes (`ActionPad`) vers l'atelier, le générateur, un
morceau du Deluge à continuer, la bibliothèque ; le bandeau « À faire maintenant » (§5.20),
caché quand rien ne cloche ; sans carte, « Votre carte Deluge » ; le Deluge et le PC
(§5.25) ; vignettes statistiques ; carte, analyse et [Analyser la carte] ; santé ; en mode
avancé, la répartition des échantillons par dossier. Les « actions rapides » ont disparu :
les portes et le bandeau les remplacent.

**samples.py — « Échantillons »**
Arbre des dossiers à gauche ; table filtrable à droite (nom, dossier, durée, SR, bits, canaux,
taille, BPM, tonalité, utilisations, note) ; panneau d'aperçu en bas (WaveformView + lecture +
infos + étiquettes + étoiles) ; barre de recherche + filtres (catégorie, durée, inutilisés,
manquants, favoris) ; actions : lecture, révéler dans l'explorateur, renommer, déplacer,
convertir (lot), normaliser, couper le silence, mono/stéréo, rééchantillonner, détecter BPM/
tonalité, marquer, supprimer, voir les utilisations, remplacer partout. Import par glisser-déposer
vers un dossier de la carte, avec conversion automatique si nécessaire.

**synths.py — « Presets »**
Liste des presets SYNTHS (arbre par dossier + table : nom, dossier, moteur, oscillateurs,
filtre, fx, firmware, catégorie) ; panneau de détail : résumé lisible du son, Knobs des
principaux paramètres (volume, cutoff, résonance, ADSR ×2, LFO, fx), EnvelopeEditor,
FilterCurve, liste des patch cables, modKnobs, échantillons utilisés ; boutons :
Écouter (render), Dupliquer, Renommer, Déplacer, Éditer (modifie et enregistre le XML),
Variations, Comparer deux presets (diff des paramètres), Exporter la fiche.

**kits.py — « Kits »**
Table des kits ; détail : rangées du kit avec le nom, l'échantillon, sa présence (✓/✗),
l'enveloppe, le volume, le pan ; audition d'une rangée ; remplacer un échantillon ;
créer un kit (kitgen) ; construire depuis un dossier ; détecter les rangées cassées ;
StepSequencer pour essayer un motif et l'exporter en MIDI.

**songs.py — « Morceaux »**
Table des morceaux (nom, BPM, tonalité, clips, notes, mesures, firmware, taille, date) ;
détail : SongPreview (vignette 18×8 en couleurs), statistiques, liste des clips
(nom, preset, longueur, notes, section), instruments utilisés, échantillons utilisés avec
état, presets manquants ; actions : rapport HTML, export MIDI d'un clip, ouvrir le dossier,
dupliquer, renommer.

**generator.py — « Générateur »**
Le cœur créatif. Colonne gauche : choix du genre (grille de pastilles colorées avec
description et plage BPM), du rôle, curseurs macro (Brillance, Mouvement, Espace, Saleté,
Largeur, Complexité), graine (avec bouton dé), mode moteur. Centre : aperçu du son généré —
description française, EnvelopeEditor, FilterCurve, SpectrumView, WaveformView du rendu,
Knobs principaux. Droite : file de variations (8 vignettes cliquables), historique.
Barre d'action : Générer, Aléatoire total, Muter, Morpher entre deux, Écouter, Enregistrer
dans SYNTHS/<dossier> (avec choix du nom et du sous-dossier), Générer un lot (n presets
dans un nouveau dossier). Onglet secondaire : générateur de kit (kitgen) avec choix des rôles.

**toolbox.py — « Mémo »** (refonte du 23 octobre 2026, §5.30)
Quatre onglets : Gammes et accords, Calculatrice, Mixage harmonique, Aide-mémoire. Les
onglets *Rythme* et *Arrangement*, et la progression de *Théorie*, sont passés dans
l'atelier (§5.28). La liste d'origine, pour mémoire :
- *Théorie* : tonique + gamme -> PianoKeys surligné, notes, accords diatoniques, générateur
  de progression (par genre/humeur), voicings, export MIDI, `<modeNotes>` à recopier dans le Deluge.
- *Rythme* : générateur euclidien (pulses/steps/rotation par piste) + motifs par genre +
  groove + humanisation -> StepSequencer, export MIDI, ASCII à recopier.
- *Calculatrice* : BPM -> temps de delay/LFO (droite/pointée/triolet, Hz, syncLevel Deluge),
  table des fréquences de notes, durée d'une mesure, conversion ticks/mesures,
  taille mémoire d'un échantillon, temps d'enregistrement restant.
- *Mixage harmonique* : roue de Camelot cliquable, tonalités compatibles, recherche dans la
  bibliothèque par tonalité/BPM compatibles.
- *Arrangement* : modèles de structure par genre (intro/build/drop/break…) avec durée en
  mesures et barre visuelle, conseils, export en sections de morceau Deluge.
- *Aide-mémoire Deluge* : raccourcis essentiels, plages de valeurs, correspondance
  syncLevel ↔ division rythmique, limites de la machine.

**health.py — « Santé »**
Bouton d'analyse ; score en grand (jauge colorée) ; liste des anomalies par gravité avec
le détail des fichiers concernés ; sélection multiple -> « Corriger automatiquement »
(affiche le plan avant application) ; onglet Doublons (groupes, choix du gardé) ;
onglet Manquants (avec suggestions de remplacement et bouton relier) ;
onglet Inutilisés (archiver) ; onglet Sauvegardes (créer/restaurer/comparer) ;
export du rapport en HTML.

**settings.py — « Réglages »**
**Chemin de la carte SD modifiable** (champ + parcourir + détection automatique des lecteurs
amovibles + validation visuelle + chemins récents), dossier de sauvegarde, périphérique audio
et volume d'aperçu, options de scan (empreintes, analyse), confirmations et sauvegardes
automatiques avant écriture, couleur d'accent, à propos (version, palette, crédits, lien vers
le guide de l'utilisateur), bouton « Réinitialiser l'index ».

### 5.6 `delugeapp/ui/mainwindow.py`
```python
class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext)
```
- Colonne de gauche (64 px, sur toute la hauteur) : l'emblème et cinq `SpacePad`, un par
  espace — Accueil, Atelier, Sons, Deluge, Réglages ; celui de l'espace affiché s'allume à
  la couleur de la page montrée (§5.42 ; jusqu'au 27 novembre 2026 : douze `NavPad` rangés
  en groupes, dans une colonne repliable).
- **Une seule barre du haut** (58 px, `CHROME`), à droite de la colonne : le nom, le lecteur
  de la page, l'écran OLED (cliquable : ouvre les réglages ; reprend chaque message de la
  barre d'état), le niveau de sortie, la pastille du Deluge, les pads « ? » et « ≡ » — le
  menu, que rend `main_menu()`. Elle cède par paliers calculés sur ce qu'elle demande
  (§5.42). Dessous, un filet lumineux à la couleur de la page.
- `QStackedWidget` pour les pages, création paresseuse (page instanciée au premier affichage).
- Barre d'état : message, barre de progression des tâches, la pastille du hub MIDI,
  indicateur de lecture, l'interrupteur « Simple | Avancé » (`LevelSwitch`, §5.30), espace
  libre.
- Menus, derrière « ≡ » : Fichier (Choisir la carte, Scanner, Sauvegarder, Quitter),
  Édition, Outils (Nouveau morceau, Ouvrir un morceau du Deluge…, Générateur de presets,
  Mémo, Santé, Deluge en direct, Synchroniser, Mode avancé), Langue, Aide (Manuel, Premiers
  pas, Raccourcis, À propos).
- Raccourcis : `Ctrl+R` scanner, `Ctrl+F` le champ de recherche de la page, `Ctrl+G`
  générateur, `Ctrl+N` nouveau morceau, `Ctrl+E` mode avancé, `Espace` écouter/arrêter,
  `Ctrl+,` réglages, `F1` aide, `F10` le menu, `Ctrl+1` à `Ctrl+5` les espaces, `Alt+1` à
  `Alt+4` les onglets de l'espace affiché, `Ctrl+M` le hub MIDI.
- Restaure la géométrie et la dernière page via `QSettings`.
- Au démarrage : si `settings.sd_path` est vide ou invalide -> propose la détection automatique
  puis un dialogue de choix de dossier, et affiche l'`EmptyState` du tableau de bord.

### 5.7 `main.py`
```python
#!/usr/bin/env python3
# Lance l'application. Gère --sd <chemin>, --reset-db, --no-splash, --version.
# Installe un hook d'exception qui affiche une QMessageBox lisible + trace dans le journal.
# Journal : %APPDATA%/Noctiluca/app.log (RotatingFileHandler, 1 Mo, 3 fichiers).
INSTANCE_NAME = "Noctiluca-instance"
def _log_reprises(log)      # inscrit au journal les dossiers repris de l'ancien nom
def _already_running(name=INSTANCE_NAME) -> bool   # et prie l'autre de se montrer
class _Instance(name=INSTANCE_NAME): window, server, listening
```

**Une seule fenêtre.** Un second lancement se connecte au canal local de la
première (`QLocalServer`, un tube nommé sous Windows), qui se montre, et
s'arrête aussitôt (216 ms mesurées). Vu le 22 octobre 2026 : sous Windows 11,
deux programmes ouvrent les ports du Deluge en même temps, et chaque réponse
de la machine arrive aux deux — deux fenêtres synchroniseraient chacune la
carte. Les tests et les scripts qui bâtissent `MainWindow` directement ne
passent pas par là.

---

### 5.11 Correction audio dans l'interface

`PlanDialog` vit dans `ui/widgets/common.py` (et non plus dans la page Santé)
parce que deux pages s'en servent. Il n'exige de son plan que `summary()`,
`counts()` et `to_text()`, ce qui lui permet d'afficher aussi bien un
`organize.Plan` qu'un `samplefix.FixPlan`. Il avertit en rouge quand le plan
comporte des suppressions **ou** quand `plan.changes_length` est vrai.

* **Page Santé** — les quatre codes de `samplefix.HEALTH_CODES` reçoivent une
  case à cocher au même titre que les codes de `health.AUTOFIX_CODES`, et le
  bouton « Corriger » s'active même si aucune anomalie `organize` n'est
  présente. Les codes cochés sont répartis entre les deux moteurs, chacun
  avec sa propre confirmation.
* **Page Échantillons** — un bouton « Traiter… » ouvre `ProcessDialog`
  (mono, continu, normalisation, coupe du silence, fondus,
  rééchantillonnage), puis `plan_custom` → `PlanDialog` → exécution dans un
  fil. La page émet `cardModified` pour que les autres se rafraîchissent.

⚠️ **En Qt 6.11, `ItemIsUserCheckable` fait partie des drapeaux par défaut
d'un `QListWidgetItem`.** Tester ce drapeau pour savoir si un élément porte
une case renvoie vrai partout ; ce qui fait apparaître la case, c'est l'appel
à `setCheckState`, donc la présence de `CheckStateRole`.

### 5.12 Découpage dans l'interface

`WaveformView` gagne `set_markers(times, active=-1)`, `markers()` et
`marker_at(x)` : des coupes numérotées, la tranche active légèrement remplie.
La transparence se règle avec `QColor.setAlphaF` — `theme.with_alpha` rend une
chaîne QSS `rgba(...)` que `QColor` **ne sait pas lire**.

La page Échantillons gagne un bouton « Découper… » qui ouvre `SliceDialog` :
onde avec les coupes, choix du placement (attaques / divisions égales), nombre
de tranches, sensibilité, alignement sur le tempo, tableau des tranches avec
écoute au clic, puis « Écrire le kit » ou « Exporter en fichiers… ». Le
découpage porte sur **une** boucle à la fois.

### 5.13 Recherche par ressemblance dans l'interface

`RowTableModel` gagne `set_columns()`, symétrique de `set_rows()` : la page
Échantillons ajoute une colonne « Proximité » dans la vue « sons proches » et
la retire en revenant à la liste.

Le bouton « Sons proches » bascule : il entre dans la vue, puis devient
« Toute la liste ». Les lignes y sont des `ScoredRow`, une enveloppe autour de
la ligne d'index — un `sqlite3.Row` ne se modifie pas — qui ajoute
`closeness` et `distance` sans toucher aux extracteurs de colonnes.

### 5.14 Exports de la page Morceaux

La page reste **entièrement en lecture seule** pour la carte : ses deux
nouveaux boutons écrivent ailleurs.

* « Morceau en MIDI » — `midifile.song_to_midi`, avec un message qui dit
  explicitement que les clips étant des boucles, toutes les pistes démarrent
  au début ;
* « Rassembler… » — `songpack.collect` puis `PlanDialog` puis
  `songpack.write_pack` dans un fil. La classe `_PackPlan` enveloppe un
  `SongPack` pour le dialogue : celui-ci n'exige que `summary()`, `counts()`
  et `to_text()`, ce qui évite un second dialogue de confirmation.

### 5.15 `Page.guard` ne transmet que ce que le destinataire accepte

```python
def guard(self, fn) -> Callable[..., None]   # try/except + troncature
def _arite(fn) -> int | None                 # None = variadique
```

⚠️ **Une enveloppe variadique défait la troncature d'arguments de PyQt.**
PyQt supprime normalement les arguments excédentaires d'un signal selon
l'arité du destinataire : `clicked(bool)` branché sur une méthode sans
paramètre fonctionne. Mais un `wrapper(*args, **kwargs)` paraît accepter
tout, et le booléen arrive à une méthode qui n'en veut pas :

```
TypeError: _listen() takes 1 positional argument but 2 were given
```

**55 boutons** étaient inertes pour cette raison. `guard` tronque donc
explicitement, en préservant les gestionnaires qui attendent vraiment un
argument. **Ne pas réintroduire d'enveloppe variadique** autour d'un
connecteur Qt.

#### 5.15.1 Les tests doivent cliquer, pas appeler

Un test qui appelle `page._methode()` ne vérifie pas ce que fait
l'utilisateur. `tests/test_ui.py::TestClicsReels` clique **réellement** sur
chaque bouton de chaque page, sur une carte jetable, toutes boîtes modales
neutralisées — dont `QDialog.exec` sur la **classe de base**, ce qui couvre
tous les dialogues de l'application, et les `QInputDialog` de la page
Générateur. Vérifié par retrait du correctif : 56 échecs sans, 0 avec.

#### 5.15.2 Toute la surface interactive est couverte

Trois classes se partagent le travail, sur la fixture commune
`InteractionCase` (hériter d'une classe de tests les rejouerait) :

| Classe | Ce qu'elle actionne |
|---|---|
| `TestClicsReels` | chaque bouton de chaque page |
| `TestInteractionsReelles` | onglets, lignes de tableau, listes déroulantes, cases à cocher, curseurs, champs de saisie |
| `TestMenusEtRaccourcis` | chaque entrée de menu et chaque raccourci de la fenêtre principale |

Mesuré à l'écriture : **398 interactions hors boutons, 0 erreur**. Les
boutons étaient donc le seul chemin cassé, parce que seuls eux passaient par
une enveloppe variadique branchée sur un signal porteur d'un argument
indésirable. Les autres connexions guardées emploient des lambdas à la bonne
arité (`lambda _t:`, `lambda _i:`) ou des méthodes qui veulent vraiment
l'argument (`_set_favorite(checked)`, `_apply_volume(value)`).

La fenêtre principale protège ses actions avec `_safely`, **un rempart
distinct de `Page.guard`** : il a maintenant son propre test.

### 5.18 Aucune commande ne laisse deviner

```python
# delugeapp/ui/aide.py
COMMUNES: dict[str, str]                     # libellés partagés
EXPLICATIONS: dict[str, dict[str, str]]      # par page, puis par commande
def expliquer(page, key) -> int              # pose les infobulles manquantes
def manquantes(page, key) -> list[str]       # ce qui n'explique toujours rien
```

**Mesuré avant** : 102 des 174 commandes de l'application (59 %)
n'expliquaient rien, dont « Supprimer les doublons », « Relier
automatiquement », « Archiver dans _UNUSED » et « Restaurer » — quatre
actions qui écrivent sur la carte. **Après** : 0 sur 184.

Règles :

* les clés sont `"@_attribut"` (le widget est un attribut de la page, le
  plus stable) ou le libellé exact ; `COMMUNES` sert aux libellés partagés ;
* une explication **ne répète pas le libellé** et dit ce qui va se passer,
  pas ce que le bouton s'appelle ; une action qui écrit sur la carte
  **l'annonce en gras** ;
* une infobulle posée à la création l'emporte : elle est plus proche du
  code ;
* quatre tests gardent l'état : aucune commande muette, aucune explication
  orpheline, les quatre actions destructrices annoncent qu'elles écrivent,
  et une explication n'est jamais son propre libellé.

### 5.19 Le premier écran accueille

Sans carte, les neuf pages montraient un triangle d'alerte et « Aucune carte
SD ». C'est pourtant l'état normal du premier démarrage. Désormais :
l'icône **de la page** dans sa couleur, « Où est votre carte Deluge ? », et
**deux chemins** — « Indiquer le dossier » et « Détecter la carte », le
second étant le plus court (`EmptyState(action2=…)`, `Page.detectRequested`).

L'en-tête est juste **dès la première image** : l'invitation « Aucune carte
— cliquez pour choisir » et la pastille du Deluge étaient peintes après
150 ms, puis après une seconde. Et « Analyser » est éteint tant qu'il n'y a
pas de carte : ne pas proposer ce qui ne peut pas marcher.

### 5.20 « À faire maintenant »

Un bandeau en tête du tableau de bord donne **une** suggestion, la plus
urgente, avec le bouton qui l'exécute ou qui mène à l'endroit exact. L'ordre
suit le risque, pas les fonctions :

1. carte jamais lue → analyser ;
2. aucune sauvegarde → sauvegarder (avant toute correction) ;
3. échantillons manquants → les retrouver ;
4. doublons → les voir ;
5. plus de 200 orphelins → les ranger ;
6. rien à signaler → générer un preset.

`_fill_health` rend son rapport pour que le bandeau s'en serve : le
recalculer serait absurde. Trois tests fixent l'ordre, le cas sans carte, et
le fait que le bouton mène où il annonce.

### 5.21 Lisible, et à toutes les tailles

**Le contraste se calcule** : ``theme.contrast`` et ``theme.readable``. La
norme demande 4,5 pour un texte courant. Mesuré avant correction :

| texte | fond | ratio |
|---|---|---|
| secondaire | surface relevée | **3,78** |
| secondaire | panneau | 4,41 |
| titre « Presets » (violet) | panneau | 4,26 |
| titre « Réglages » (indigo) | panneau | **3,51** |

Deux règles en découlent :

* ``TEXT_SOFT`` (#8E95A0) pour les **textes** secondaires, distinct de
  ``GREY`` qui reste celui du décor : éclaircir le gris en bloc aurait aussi
  éclairci traits et icônes, qui ont le droit d'être discrets ;
* ``readable(couleur)`` éclaircit une teinte **juste** assez pour atteindre
  4,5 ; un titre de section garde la couleur exacte de sa page pour son
  trait, et la variante lisible pour son libellé. Les teintes déjà
  lisibles ne bougent pas.

**La feuille de style doit se construire.** ``qss()`` attrape une
substitution manquante et rend un style minimal : l'application démarre,
mais grise et plate, et seule une ligne de journal le dit. C'est arrivé en
ajoutant ``TEXT_SOFT`` sans le déclarer. Deux tests le vérifient, pour
l'accent par défaut et pour trois autres.

**Les listes tiennent à toutes les tailles.** Mesuré : les largeurs avaient
été réglées pour 1 440 px ; à 1 366 × 768 deux listes débordaient, à
980 × 640 les quatre. ``_ColonnesAdaptatives`` cache les dernières colonnes
— elles sont déclarées par ordre d'importance — et les redonne dès que la
place revient. La première ne disparaît jamais. Vérifié de 980 à 1 920 :
aucun débordement.

**L'aperçu cède la place à la liste.** Son minimum atteignait 346 px : sur
un portable de 720 px de haut, la liste tombait à **une ligne visible**.
Placé dans une zone défilante, son minimum tombe à 131 px et la liste garde
cinq lignes.

**La barre d'actions se replie** plutôt que de couper ses libellés en plein
mot (« Dans l'explorat »). Trois états : tous les textes, seul le principal,
que des icônes — et l'infobulle nomme toujours le bouton. Le seuil dépend
de la police, donc il ne se teste pas sous la plateforme « offscreen » : le
test porte sur le mécanisme, la mesure du seuil se fait à la main.

### 5.22 La façade : le guide, pas seulement sa palette

L'interface reprenait la palette du guide et restait un tableau de bord de
bureautique : barre de menus Windows, rail de texte, cartes identiques,
tableaux partout. Elle reprend maintenant ses signatures (§2).

**Chaque page pose sa couleur sur elle-même** : `Page.__init__` appelle
`setStyleSheet(accent_qss(self.color))` avant de créer le moindre enfant.
Piège de Qt, et règle qui en découle : la feuille d'un parent l'emporte
**toujours** sur celle de l'application, quelle que soit la spécificité des
sélecteurs. Si la page fixait le fond des boutons sans fixer celui des
boutons désactivés, un bouton éteint garderait le fond vif de la page — et
de même pour le survol, l'appui, l'état coché. Toute propriété de couleur
d'un contrôle vit donc dans la partie colorée, **avec tous ses états** ; la
partie commune ne garde que la géométrie et les conteneurs.

**`Page._light_up()`** suit `build()` : chaque bouton `#Primary` rayonne de la
couleur de la page (`glow`, éteint avec le bouton) et son icône est retracée
à l'encre qui se lit sur elle (`iconName`) ; chaque widget qui a
`set_accent` (forme d'onde, courbe de filtre, spectre, enveloppe) prend la
couleur de la page. Les encodeurs restent dorés, comme sur la machine.

**Les listes portent la couleur de leurs catégories** : une pastille devant
la catégorie d'un échantillon ou d'un preset, comme la couleur d'un clip sur
la machine (`category_color`, stable d'une session à l'autre).

**L'en-tête de page est une ouverture de partie** (`PageHero`) : pad allumé,
titre en capitales, treillis à la couleur de la page tiré d'une graine
propre (`art.seed_of(clé)`), qui s'efface vers le titre et apparaît en une
demi-seconde à chaque affichage. Le contrat `page_header() -> (hôte,
actions)` est inchangé.

**Mesuré, et corrigé :**

| défaut | mesure | correction |
|---|---|---|
| bouton principal violet, indigo | bas 4,43, haut 4,42 | `lit_fill` pousse chaque extrémité à 4,5 |
| barre d'actions à 980 px | 6 boutons coupés, ajusteur à l'état 0 | réveil à l'affichage, boutons « non masqués » |
| tableau de bord à 980 px | 900 px demandés pour 720 | tuiles sur 2 colonnes, panneaux empilés, phrase repliée |
| répartition des échantillons | jauge dessinée sur le nom | politique fixe du libellé élidé |
| questions de `QMessageBox` | « Yes », « No » | traduction `qtbase_fr` chargée au lancement |

Tous, sauf le premier, dataient d'avant la refonte : ils ne se voyaient
qu'à 980 px, en faisant défiler le tableau de bord, ou en ouvrant une
question.

**Les adaptations observent la place visible**, pas leur propre largeur : un
contenu trop large ne rétrécit jamais de lui-même, il pousse la page sous
une barre de défilement horizontale. `GrilleAdaptative` et
`RangeeAdaptative` écoutent donc la zone visible du défilement.

**Ce qui ne change pas** : l'ordre et les clés des pages, les raccourcis,
les menus et leurs actions, les adresses `Page#Partie`, le registre
d'explications, les attributs que les tests lisent (`_card_button.text()`,
`_score.text()`, `_tiles[…]._value`…). L'écran OLED est un `QPushButton` dont
le texte garde le chemin complet ; l'anneau de note est un `QLabel`.

### 5.17 Le Deluge branché

* **Pastille dans l'en-tête** : grise s'il est absent, or s'il est détecté
  mais pas connecté, verte s'il est connecté (infobulle : firmware, tempo).
  Un clic connecte quand c'est le geste évident, ouvre « Deluge en direct »
  quand la machine est connectée, et mène aux réglages sinon.
* **« Deluge en direct »** (`ui/livewindow.py` ; Outils ▸ Deluge en direct,
  Ctrl+D ; Réglages ; pastille) : une fenêtre à garder à côté. L'écran de la
  machine recopié — la recopie part à l'ouverture —, « Faire signe »,
  « Vérifier », « Tout éteindre » ; le tempo et la lecture lus dans
  l'horloge ; les notes tenues et leur accord — celles des **pistes MIDI**
  seulement : un synthé ou un kit joué sur les pads n'envoie rien (code du
  firmware), et la fenêtre le dit au lieu de « Aucune note tenue » ; le son
  sélectionné, d'après
  le retour MIDI Follow ; les réglages à faire sur la machine, cochés à
  mesure que le lien les constate. Recopie arrêtée : un message, **jamais
  une image figée** qu'on prendrait pour la machine. Déconnectée : le
  bouton se décoche ; reconnectée fenêtre ouverte : la recopie reprend.
  Fermer la fenêtre arrête l'abonnement.
* **Le tempo de la machine passe aux outils** (`midi_follow_tempo`, actif
  par défaut) : les trois tempos de la boîte à outils suivent l'horloge
  quand son arrondi change ; une page ouverte pendant que la machine joue le
  prend une fois, à sa première visite — ensuite l'utilisateur décide.
* **Surveillance au battement de seconde** : énumérer les ports coûte
  quelques microsecondes, moins cher qu'un bouton « rafraîchir ». Le
  branchement et le débranchement sont annoncés dans la barre d'état ; un
  débranchement referme le port, qui pointerait sinon sur un appareil
  disparu.
* **Réglages** : section « Deluge branché » — état, ce que la machine a
  dit d'elle (firmware, aller-retour, port SysEx), ports, canal, connexion
  automatique, écoute sur la machine, suivi du tempo, « Jouer un do »,
  « Tout éteindre », « Deluge en direct… », et les réglages à faire **sur**
  le Deluge (MIDI-Follow ▸ Channel ▸ Channel A, Feedback ▸ Channel).
* **Écoute** : `Page.audition(sound)` rend `True` quand la machine a pris le
  relais ; la page retombe sinon sur son rendu habituel. Le réglage est
  explicite (`midi_audition`), parce qu'envoyer du son dans une machine
  branchée sur un ampli ne doit jamais être une surprise.
* **Anomalies cliquables** : chaque anomalie du tableau de bord mène à
  l'onglet qui la répare, via `ISSUE_DESTINATION` et les adresses
  `Page#Partie` de §5.16. `health.ISSUE_CODES` fige le vocabulaire des
  codes, et deux tests vérifient qu'aucune destination ne vise un code mort.

### 5.16 Refonte de l'interface : où suis-je, que puis-je faire

L'utilisateur a jugé l'interface « triste et assez compliquée à utiliser » et
a désigné quatre maux : on ne sait pas où l'on est ni où cliquer ; les listes
sont des tableaux illisibles ; c'est terne ; il y a trop d'écrans et trop
d'étapes. Les règles qui en découlent :

**Où suis-je.** Une couleur par page (§2), déclinée partout de la même
manière. `Page.color` et `Page.header()` la posent sans que chaque page ait à
la répéter ; `Page._tint_sections()` l'applique après `build()` à tous les
`SectionTitle` **qui n'ont pas choisi la leur** — un panneau qui montre une
autre destination garde la couleur de cette destination.

**Où cliquer.** Une seule action principale par écran (`#Primary`, plus
grande et pleine) ; les actions qui exigent une sélection sont **éteintes**
tant qu'il n'y en a pas, au lieu de répondre « Aucune sélection » après coup.
Un contrôle qui ne mène nulle part n'affiche pas de curseur de main
(`StatTile.set_clickable`). Deux commandes différentes ne portent pas le même
mot : la barre d'en-tête garde « Analyser » (relire la carte), la page Santé
dit « Diagnostiquer » (lire l'index).

**Les listes.** Une colonne qui répète la même valeur partout ne mérite pas
une colonne. Mesuré sur 1 741 échantillons : `sr` vaut 44 100 dans 90,7 % des
cas, `bit_depth` vaut 16 dans 87,7 %, et **`bpm` est vide dans 96,2 %**. Les
onze colonnes tombent à huit, dont une colonne « Format » qui ne montre que
l'exception (vide quand le fichier est 44 100/16/mono). Une colonne de chemin
montre le dernier segment (« Mellotron »), pas le chemin entier tronqué.

**Les vides.** Un écran vide est un moment où l'utilisateur a besoin qu'on le
guide : c'est le pire endroit pour économiser l'encre. Tout vide porte un
emblème à la couleur de la page, dit ce qui manque et propose le geste
(`EmptyState`, `hint_in_list`, `WaveformView.set_empty_text`,
`SpectrumView.set_empty_text`). Un message d'attente doit parler de **cet**
écran : « choisissez-en un dans la liste » n'a aucun sens dans le générateur,
où il n'y a pas de liste.

**Moins d'étapes.** `MainWindow.go_to` accepte une adresse `Page#Partie` :
`Health#Sauvegardes` ouvre la page **et** son onglet. `Page.focus_on(hint)`
compare le libellé des onglets sans tenir compte de la casse ni des accents,
et ne fait rien si le libellé est inconnu — un raccourci approximatif ne doit
jamais empêcher d'arriver sur la page. Le diagnostic de santé part de
lui-même au premier affichage (il lit l'index, ne touche pas à la carte,
0,7 s sur la carte réelle) plutôt que d'attendre un clic devant deux cadres
vides.

### 5.23 Des morceaux du Deluge depuis les outils de création

> **Depuis la refonte du 23 octobre 2026 (§5.30)**, seuls l'atelier ([Écrire le morceau],
> [Compléter le morceau]) et le découpeur ([Écrire en morceau]) écrivent un morceau. Les
> boutons « en morceau » des outils, des kits et du générateur ont disparu : le générateur,
> les presets et les kits **donnent** leur son à l'atelier ([Essayer dans l'atelier],
> [Utiliser dans l'atelier]). Le parcours ci-dessous reste celui de toute écriture ; le
> tableau est celui d'avant la refonte.

Un bouton par outil, tous sur le même parcours (`ui/songexport.export_song`,
`Page.write_song`) : construire le morceau (une erreur d'usage s'annonce avant toute
question), demander le nom (`QInputDialog.getText`), montrer le plan et le faire
confirmer si « Confirmer chaque écriture » est coché (`QMessageBox.question`), écrire,
indexer (`scan.index_songs`, qui **ne marque pas** la relecture des morceaux comme faite),
émettre `Page.songWritten(rel)` — la fenêtre rafraîchit alors toutes les pages.

| page | bouton | morceau |
|---|---|---|
| Outils › Théorie | `_song_prog_button` « En morceau » | une piste et un clip par partie (accords, basse, arpège, mélodie) avec **les sons de l'écoute** (`part_presets`), plus la batterie si cochée ; tout boucle ensemble |
| Outils › Rythme | `_song_beat_button` « En morceau » | le motif affiché, joué par le kit de l'écoute complété (`drum_kit_for`) : une piste sans son reçoit une percussion |
| Outils › Arrangement | `_song_sketch_button` « Esquisse en morceau » | une section du Deluge par section du modèle, répétitions calculées, arrangement complet |
| Kits | « Motif en morceau » | le kit de la carte **tel qu'il est dans son fichier** (conversions d'époque) et le motif d'essai |
| Générateur › Preset | « Essayer en morceau » | le son, une phrase faite pour son rôle et la batterie du genre ; son arpège est gardé |
| Générateur › Kit | « Kit en morceau » | le kit construit et le rythme de son genre |
| Échantillons › Découper | « Écrire en morceau » (dialogue) | le kit des tranches et un clip qui rejoue chaque tranche à sa place |

Les explications de l'aide annoncent toutes « **Écrit sur la carte.** ». Tests :
`TestMorceauxDepuisLesOutils` et `TestBoucleDecoupeeEnMorceau` cliquent chaque bouton sur
une carte jetable et relisent le fichier ; `TestSongWriter` couvre le module.

**Vignettes.** La première rangée du `preview` d'un morceau est celle **du bas**
(`imageStore[0]`) ; `Song.preview_colors` rend désormais la matrice première ligne en
haut. Avant le 15 octobre 2026, la page Morceaux montrait les vignettes à l'envers. Les
morceaux écrits ici portent une vignette de leur vue Morceau : une rangée par clip, la
section et l'état dans la barre latérale.

---

### 5.24 La carte reste dans le Deluge

`ui/cardwork.py` (`CardWork`, porté par la fenêtre et posé sur
`ctx.card_work`) tient la copie de travail à l'image de la carte :

* **à la connexion** d'un Deluge qui ouvre sa carte (évènement `files` du
  lien) : synchronisation, ou invitation à créer la copie de travail ;
* **après chaque écriture** de l'application (`cardModified`,
  `presetSaved`, `songWritten`) : envoi deux secondes après la dernière.
  Seuls les dossiers où la copie a changé sont listés sur la carte
  (`changed_folders`, `UsbCard.walk_folders`, `plan_folders`) : mesuré le
  22 octobre 2026 sur la carte de l'utilisateur, 5 requêtes et 0,07 s pour
  SONGS, 1 et 0,01 s pour un dossier de presets, contre 292 requêtes et
  3,4 s pour le parcours complet (12 ms par page de 25 entrées, le temps de
  la machine). `plan_sync` décide de chaque fichier d'après son seul
  triplet : restreint aux mêmes dossiers des trois côtés, il rend pour eux
  le plan complet, et rien ailleurs (test qui couvre les cinq natures). Les
  suppressions à confirmer vues hors de ces dossiers sont gardées
  (`merge_plans`) ; une synchronisation complète en attente l'emporte sur
  une restreinte (`_plus_large`) ; un dossier illisible ainsi fait revenir
  au parcours complet ;
* **au retour dans la fenêtre** (au plus toutes les 30 s) : réception de ce
  que le Deluge a enregistré ;
* **jamais pendant que la machine joue** : sa carte sert à jouer ; la
  synchronisation attend l'arrêt (`on_transport`).

Ce qui est reçu passe à l'index par l'analyse incrémentale du tableau de
bord. Créer la copie de travail montre d'abord le plan (combien repris de
la sauvegarde, combien par le câble, en combien de temps), puis la copie
devient la carte de l'application et l'analyse part.

**Réglages ▸ Carte du Deluge** : état (le Deluge ouvre-t-il sa carte ?
quelle copie ?), « Créer la copie de travail » / « Synchroniser
maintenant », « Suppressions à confirmer (N)… », synchronisation d'office,
la sauvegarde (« lue, jamais écrite »), « Choisir la sauvegarde… »,
« Mettre à jour la sauvegarde ». L'ancienne section devient « Autre
emplacement de carte » : une carte glissée dans un lecteur du PC, pour un
firmware sans accès USB. Menu Outils ▸ « Synchroniser avec le Deluge »
(Ctrl+Maj+D). L'en-tête dit sur quoi l'on travaille : « CARTE DU DELUGE ·
COPIE DE TRAVAIL », ou « SAUVEGARDE · LECTURE SEULE ».

### 5.25 Le PC et le Deluge, dans les deux sens

**Envoyer au Deluge** (`ui/sendfiles.py`) — un seul parcours, d'où qu'on parte :
glisser-déposer de fichiers ou de dossiers **n'importe où sur la fenêtre** ; Fichier ▸
« Envoyer des fichiers au Deluge… » (Ctrl+I) et « Envoyer un dossier au Deluge… »
(Ctrl+Maj+I) ; « Envoyer au Deluge… » de la page Échantillons (dans le dossier choisi
dans son arbre) ; « Envoyer des fichiers… » du tableau de bord.

1. la lecture de ce qui est déposé (`scan_sources`) part hors du fil de l'interface ;
2. `SendDialog` montre le plan : résumé, destination des sons hors d'un pack (le plan se
   recalcule au changement), où part l'envoi et combien de temps le câble y mettra
   (« Le Deluge ne doit pas jouer pendant l'envoi » ; au-delà de 30 min, conseil de
   n'envoyer qu'une partie), avertissements (refusés, convertis, laissés, échantillons
   introuvables), détail en chasse fixe — par la feuille de style (`role="mono"`), un
   `setFont` y serait écrasé ;
3. « Envoyer » : `apply_import` dans un fil, avec une boîte de progression ;
4. l'index relit ce qui est arrivé (`update_index`), `_card_written` lance la
   synchronisation : sur la copie de travail, les fichiers partent sur le Deluge deux
   secondes plus tard, ou à sa prochaine connexion.

Rien n'est écrit sans le plan accepté. Ce qui n'est pas du Deluge le dit (« Rien à
envoyer au Deluge », avec les raisons) ; la sauvegarde refuse (« Rien n'est écrit
ici »). Le dépôt est traité **après** son retour (`QTimer.singleShot(0)`) : une question
posée pendant le dépôt figerait l'Explorateur qui l'attend. Les champs de recherche
n'acceptent plus de dépôt (ils y écrivaient l'adresse du fichier).

**Le voile** (`chrome.DropVeil`) couvre la fenêtre pendant le glisser : le treillis du
guide en vert, un grand pad allumé, « DÉPOSEZ POUR ENVOYER AU DELUGE », et où partira le
dépôt (`where_it_goes` : la copie de travail puis le câble, la prochaine connexion, une
carte dans un lecteur, ou la sauvegarde qui refusera).

**Vers le PC** : la liste des échantillons se glisse vers l'Explorateur ou un logiciel de
MAO (`_SampleModel` : `ItemIsDragEnabled`, `mimeData` en adresses de fichiers) — une
copie, la carte n'est pas touchée.

**« Le Deluge et le PC »**, panneau du tableau de bord, juste sous « À faire
maintenant », à la couleur de la pastille du Deluge connecté : un pad d'état (vert, la
carte s'ouvre par USB ; or, branché sans firmware 1.3 ; gris, débranché ; ambre,
synchronisation), ce qui attend le Deluge et le temps du câble, le dernier échange,
« Reçu du Deluge » (six derniers fichiers de musique, chacun ouvre sa page sur lui :
`Songs#SONGS/Cool1.XML`), « Synchroniser », « Envoyer des fichiers… », la zone de dépôt.
Sur la sauvegarde ouverte : « lecture seule » et « Carte du Deluge… ». Sur une carte
ouverte directement : la copie y est immédiate.

**La sauvegarde en retard.** `CardWork.check_backup` compare, hors du fil de l'interface
et sans rien dans la barre d'état (`run_task(quiet=True)`), la carte à la sauvegarde :
au démarrage et après chaque réception. « À faire maintenant » propose alors « Mettre à
jour la sauvegarde » — avant les échantillons manquants ; avec le miroir de la carte
réglé, « Aucune sauvegarde de cette carte » ne s'affiche plus, puisqu'il en est une. Le
panneau ne répète pas la phrase que le bandeau dit déjà, et le bandeau se recalcule sur
le dernier diagnostic quand seul l'état de la carte change. Un clic sur « Mettre à jour »
pendant une comparaison attend sa réponse.

**L'en-tête** dit ce qui attend : « COPIE DE TRAVAIL · 3 À ENVOYER », ou
« SYNCHRONISATION… ». Le compte (`refresh_pending`) passe hors du fil de l'interface —
dans le fil, il figeait la fenêtre 0,3 s de plus au démarrage (mesuré : 0,52 s sans,
0,84 s avec ; 0,57 s une fois déplacé) — et porte un numéro : un compte ancien, fini
après une synchronisation, ne la contredit pas.

**Pendant que la machine joue**, un transfert s'arrête entre deux blocs
(`UsbCard(should_stop)`), et reprend à l'arrêt (`on_transport`) : « Le Deluge joue : la
synchronisation s'est arrêtée et reprendra à l'arrêt ». Débranché pendant un transfert :
« reprendra à sa prochaine connexion ». Chaque échange est gardé et écrit au journal :
« Deluge — synchronisation (écriture) : 2 envoyés, en 0,4 s », puis un fichier par
ligne tant qu'ils sont quarante au plus.

**Ouvrir un fichier par son chemin** : `Page.focus_on` reconnaît un chemin de la carte ;
`Page.reveal_item` le sélectionne dans la liste de la page, en retirant d'abord recherche,
filtres et dossier qui le cacheraient.

### 5.26 Deux langues : français et anglais

**Choisir.** Le menu « Langue », entre « Outils » et « Aide », propose « Français » et
« English », chacun écrit dans sa propre langue : qui ne lit pas la langue affichée doit
retrouver la sienne. La langue retenue est cochée. Le choix est enregistré tout de suite
(`Settings.language`, `"fr"` ou `"en"`, normalisé à la lecture — l'inconnu donne
l'anglais), puis une question, **posée dans les deux langues**, propose de redémarrer.
**Une installation neuve démarre en anglais** (`i18n.FIRST_RUN`, demandé le 9 novembre
2026 : la plupart de ceux qui téléchargent l'application sont anglophones) ; `i18n.DEFAULT`
reste le français, langue des textes du code et clé des traductions. À la question :

- « Oui » : `MainWindow.restart()` ferme la fenêtre comme à l'ordinaire (question si un
  traitement tourne, état et page gardés, fils arrêtés, contexte fermé) et lève
  `restart_requested` ; `main._run_windows` reconstruit alors contexte et fenêtre **dans le
  même processus**, dans la nouvelle langue. L'index ne se vide qu'au premier démarrage,
  même si `--reset-db` était demandé ;
- « Non » : la barre d'état dit, dans la langue encore affichée, que la nouvelle langue
  s'appliquera au prochain démarrage.

`main._choose_language()` lit la langue avant même la ligne de commande : son aide parle la
langue choisie. Les boutons standard de Qt (« Oui », « Non », « Annuler ») viennent de la
traduction `qtbase_fr` livrée avec PyQt6, installée **seulement** en français — sinon elle
resterait d'une fenêtre à l'autre.

**Écrire un texte.** Quatre règles, vérifiées par `tests/test_i18n.py` :

1. un texte visible passe par `tr()` **au moment où il s'affiche**, jamais à l'import d'un
   module : la fenêtre se reconstruit dans le même processus, et un texte traduit à
   l'import resterait dans la langue précédente ;
2. une constante de module ou de classe se marque par `N_()`, qui ne fait rien, et se
   traduit là où elle s'affiche — `tr(self.TITLE)` ;
3. un gabarit garde ses marques, et sa traduction porte exactement les mêmes :
   `tr("Carte : %s") % chemin` ; une f-string devient un gabarit. Un message qui **compte**
   s'accorde, dans les deux langues — jamais « %d fichier(s) » (27 novembre 2026) :
   `counted(n, N_("%d mesure"), N_("%d mesures"))` rend le compte accordé, et
   `plural(n, un, plusieurs) % valeurs` un gabarit qui porte autre chose que son nombre.
   Le français garde le singulier en dessous de deux (« 0 mesure », « 1,5 mesure »),
   l'anglais seulement pour un (« 0 bars », « 1.5 bars »), sans regarder le signe
   (« −1 demi-ton », « −1 semitone »). Quatre essais lisent le code
   (`TestLesMessagesComptes`) : aucun pluriel entre parenthèses, en français ni en
   anglais ; les deux gabarits d'un accord portent les mêmes marques ; chaque accord reçoit
   autant de valeurs que son gabarit a de marques ; un compte suivi d'un pluriel passe par
   une fonction d'accord, sauf dans la liste des textes au pluriel à bon droit (un plafond,
   un compte que la logique tient à deux ou plus, un numéro) ;
4. ce que l'application **écrit** — noms de clips d'un morceau (« Chords », « Build-up
   Bass »), dossiers d'un rangement par durée (« Under 1 s »), dossiers de sauvegarde,
   pistes et repères d'un export MIDI, nom de repli « SANS NOM » / « UNTITLED » — prend
   la langue de l'interface **au moment de l'écriture** : `tr()` s'applique là, sur une
   clé française qui ne change pas (`songwriter.part_label("Arpège")` → « Arpege » ou
   « Arpeggio », ASCII pour l'écran de la machine). Ce qui est déjà sur la carte ne
   change pas quand on change de langue. Les **identifiants**, eux, ne se traduisent pas
   (`untranslated()`) : clés comparées dans le code (parties « Accords », rôles de
   sections), balises XML, dossiers système, catégories « Bass » ou « Autre » gardées
   telles quelles dans l'index et traduites là où elles s'affichent. Le libellé d'une
   sauvegarde reste une clé dans son manifeste ; seul le nom de son dossier se traduit.

La traduction anglaise d'un module vit dans `i18n/en/`, dans le fichier nommé d'après lui
(`ui/pages/health.py` → `en/ui_pages_health.py`), listé dans `en.MODULES`. Une même phrase
a une seule traduction dans tout le catalogue ; deux sens différents s'écrivent donc
différemment en français (« Lecture impossible » joue un son ; « Lecture de l'échantillon
impossible » lit un fichier). `python tests/i18n_analyse.py <fichier>` liste ce qui manque
à un module et en donne le squelette.

**Les textes gardés.** Ce que l'index et l'historique conservent reste en français, quelle
que soit la langue : les anomalies réparées à la lecture d'un XML (`dxml`, marquées `N_`),
le résumé d'un kit (« 16 rangées »). La page Santé écarte les documents multi-racines en
cherchant « multi-racines » dans la note gardée : cette note ne doit pas changer avec la
langue. Ces textes se traduisent **à l'affichage** par `tr_stored()` : la clé exacte, ou le
gabarit dont le texte est issu, rempli avec les mêmes valeurs (« 70 '&' non échappés
corrigés » → « 70 unescaped '&' fixed »), morceau par morceau entre « ; ». Un texte gardé
s'accorde selon le français quelle que soit la langue (`stored_plural`), et ne compte pas
zéro (« aucune rangée ») : l'anglais, qui reconnaît le gabarit français, rendrait
« 0 row ». Un texte gardé **avant** le 27 novembre 2026 — « 3 erreur(s) », « 1 rangées » —
est remis à son nombre à l'affichage, dans les deux langues (`i18n._accorder`). Un gabarit de
moins de quatre lettres fixes (« %s à %s », « %s : %s ») reconnaîtrait n'importe quelle
phrase : il est écarté. Le journal (`app.log`) reste en français : il sert au diagnostic.

**Nombres, dates, unités, notes.** `decimal(1.5)` → « 1,5 » / « 1.5 » ; `integer(12345)` →
« 12 345 » / « 12,345 » ; `clock` → « 14h53 » / « 14:53 » ; `full_date` → « 15/10/2026 » /
« 15 Oct 2026 » (les mois anglais sont écrits dans le code : `strftime` suit la langue du
système, pas celle de l'interface) ; `human_size` → « 1,5 Mio » / « 1.5 MiB » ; les notes →
« Do3 Lam Sib3 » / « C3 Am Bb3 ». Lire un nom de note marche dans les deux langues.

**Mesures (19 octobre 2026).** 2 025 phrases traduites dans 54 fichiers. L'interface
anglaise, ses neuf pages et tous leurs onglets parcourus, montre 8 606 textes — libellés,
titres, infobulles, entrées de listes, en-têtes et premières lignes des tableaux — dont
**aucun** en français ; le même relevé en signale 459 distincts quand l'interface est en
français. Chaque bouton cliqué en anglais (barre d'état, boîtes, dialogues, sélecteurs de
fichiers : 2 538 textes) : aucun français ; 543 en français. Les commandes s'expliquent
aussi en anglais : le registre d'aide désigne un bouton par son libellé français, et
`sources()` retrouve ce libellé derrière l'anglais affiché.

### 5.27 Le manuel, dans l'onglet Aide

```python
# delugeapp/docs/manuel.fr.md, manuel.en.md    le texte, un fichier par langue
# delugeapp/ui/manuel.py
def charger(langue) -> Manuel                   # lit et met en page
def lire(texte, langue) -> Manuel
class Manuel:  parties, chapitres, html, ancres, liens, figures, libelles, images,
               larges, erreurs ; chapitre_de_page(cle), chapitre_de(ancre), texte_brut()
class PageDeLecture(QTextBrowser)               # colonne centrée ≤ 780 px, images à sa largeur
class FenetreManuel(QMainWindow)                # navigateRequested(str), liveRequested()
    def set_language(code) ; aller(ancre) ; montrer_page(cle) ; exporter_pdf() -> str
def ecrire_pdf(manuel, chemin) -> None          # A4, sans les liens vers l'application
# delugeapp/ui/manuel_dessins.py
FIGURES: dict[str, (dessin, nombre de libellés)]
def ouverture(numero, titre, sous_titre, couleur) ; pad_chapitre ; puce ; filet ; figure
# MainWindow
def open_manual(ancre="")                       # Aide ▸ Manuel (F1), Aide ▸ Premiers pas
```

**Où.** Menu Aide : « Manuel » (F1) ouvre le chapitre **de la page affichée** ;
« Premiers pas » ouvre le parcours guidé ; « Raccourcis clavier » perd F1. La fenêtre est
à part, non modale, fermée avec l'application. Elle s'ouvre dans la langue de
l'interface ; ses boutons « Français » et « English » changent la langue **du manuel
seul** (le nom de chaque langue écrit dans la sienne, comme le menu Langue).

**Le thème est celui du guide** (`build/docxkit.py`, `build/style.py`, `figs_couverture.py`)
et non celui de l'application : page de papier `#FAF8F4`, texte en Georgia justifié,
titres en Trebuchet sarcelle `#145F70`, surtitre « PARTIE II · CHAPITRE 7 » en capitales
d'or espacées, filet d'or sous le titre, accroche en Trebuchet italique sarcelle, chasse
fixe Consolas sarcelle pour les mots de la machine, tableaux à en-tête pétrole `#1C4854`
et lignes zébrées, les cinq encadrés du guide (ASTUCE, ATTENTION, LE MOT DU PRO, À
RETENIR, ATELIER) avec leur filet et leur fond, « Figure N » en or. Chaque partie s'ouvre
sur le cartouche sombre du guide : treillis à sa couleur, chiffre romain, rangée de pads.
Le sommaire, lui, est de la façade : pads de couleur, une couleur par page.

**Le balisage** est décrit en tête de `manuel.py` : titres avec ancres explicites
`{#id page=Samples}`, accroche `> `, encadrés `!!! sorte titre` au corps indenté,
figures `[[figure nom | légende | libellé ; libellé]]`, touches `[[Ctrl+R]]`, libellés de
boutons `[Analyser]`, renvois `[texte](#ancre)` et liens `[texte](app:Health#Manquants)`
qui ouvrent la page — la fenêtre principale vient devant, sur l'onglet nommé. Le
français reçoit ses espaces insécables (« : ; ? ! » et guillemets) à la mise en page.

**Les deux langues partagent leurs ancres** : la bascule garde la place du lecteur. Les
dessins n'écrivent aucune phrase : leurs libellés viennent du texte, dans sa langue.

**Mesuré, et corrigé :**

| défaut | mesure | correction |
|---|---|---|
| images remises à la largeur de la colonne par `QTextCursor.setCharFormat` | 392 blocs sur 1 038 à hauteur nulle : paragraphes invisibles | `markContentsDirty` sur tout le document après la retouche |
| ancre posée sur l'image d'une ouverture | Qt la reportait au paragraphe suivant : le sommaire menait sous l'ouverture | ancre sur une espace insécable avant l'image |
| couleur des entrées du sommaire | la feuille de style de l'application fixe celle des listes : les parties perdaient leur couleur | délégué qui écrit le texte dans la couleur de l'élément |
| colonnes des tableaux | Qt les partage à parts égales : « Repère » prenait le tiers | parts tirées du plus long texte de chaque colonne |
| légendes des figures dans une fenêtre de 980 px | 9,5 points ramenés sous 6 | corps de 12,5 et 15 points (`TEXTE_FIG`, `TITRE_FIG`) |
| PDF | Qt ajoute 2 cm de marge à l'impression : les images de 640 px débordaient | largeur tirée de la page imprimable |
| gras autour d'un libellé (`**[Analyser]**`) | les astérisques restaient à l'écran | gras et italique posés sur le texte réuni |

**Ce que le manuel a relevé dans l'application** : trois infobulles disaient faux.
« Enregistrer dans SYNTHS » et « Enregistrer dans KITS » annonçaient une confirmation
qui n'existe que si le nom est déjà pris ; « Exporter le rapport » annonçait un fichier
texte pour une page HTML. Corrigées, en français et en anglais.

**Tests** (`tests/test_ui.py`) : `TestLeManuelSeLit` — les deux manuels sans erreur de
balisage, même structure (ancres, chapitres, sections, figures, liens), un chapitre par
page, chaque renvoi mène quelque part, chaque figure a ses libellés et se dessine,
aucun reste de balisage à l'écran, espaces insécables du français, l'anglais en anglais
(hors cinq citations voulues), recherche insensible aux accents ;
`TestLeManuelDansLAide` — F1 sur trois pages, Premiers pas, la langue de l'interface, un
lien vers `Health#Manquants`, un renvoi, un **clic** dans le sommaire, la bascule de
langue aller-retour, la recherche tapée puis parcourue, le PDF écrit et relu (plus de 30
pages), la fermeture avec l'application ; `TestLeManuelDecritChaqueCommande` — **chaque
bouton et chaque case des dix pages et de leurs onglets est cité dans le manuel**, sous
le libellé qu'il porte à l'écran, en français et en anglais. Le contrôle des textes
français de l'interface anglaise ignore la page du manuel (`objectName` « PageManuel »),
qui cite exprès des mots de l'autre langue.

### 5.28 L'Atelier (`delugeapp/ui/pages/atelier.py`)

`AtelierPage` — `TITLE = N_("Atelier")` (« Studio » en anglais), icône `atelier`, couleur
`PAD_RED`, deuxième page depuis la refonte (`Ctrl+2`, §5.30) ; la dixième, Réglages, prend
`Ctrl+0`. Les quatre onglets ci-dessous sont devenus **cinq étapes** (§5.30), puis **le studio en six étapes** (§5.40) ; ce qui suit
décrit la première version, dont le contenu a été gardé.
`NEEDS_CARD = False` : l'atelier compose sans carte, il la demande pour écrire.

* En-tête : `_compose_button` [Composer], `_import_button` [Partir d'un morceau…],
  `_write_button` [Écrire le morceau] (`Page.write_song`, §5.23), `_complete_button`
  [Compléter le morceau] (`songexport.export_insert` : plan, question, `write_insert`,
  indexation).
* Quatre onglets : **Style** (genres, tonalité, tempo, ambiance, couleur, graine, six
  curseurs, les parties et leur nature), **Sons** (pistes, son, huit variantes, ajouter ou
  retirer une piste), **Clips** (`ClipView`, écouter, [Jouer sur le Deluge] — bouton à
  bascule, `play_synced(loops=0)` —, [Varier] et son menu, nouveau clip, supprimer),
  **Morceau** (`SectionMatrix` dans une zone défilante, la section choisie et ses
  boutons).
* `widgets/atelierviews.py` : `PART_COLORS` (batterie verte, basse bleue, accords
  violets, arpège cyan, mélodie orange), `ClipView` (rangées d'un kit de bas en haut, ou
  notes sur leur hauteur), `SectionMatrix` (`cellClicked(section, uid)`,
  `sectionClicked(index)` ; un clip repris du morceau a un liseré pointillé).
* `focus_on("SONGS/…")` ouvre un morceau dans l'atelier.

> **Mesuré à 980 × 700** (rendu dans la vraie fenêtre) : l'onglet Style coupait son
> troisième panneau et les noms de genre (« ards of Cana… »), les rangées de boutons des
> Clips et du Morceau coupaient leurs libellés, et la grille chevauchait sa légende. Les
> trois panneaux passent sur deux colonnes sous 1 080 px visibles (`GrilleAdaptative` ;
> 732 px visibles à 980, 1 192 à 1 440), les pads de genre sur deux colonnes sous 470 px,
> les boutons sur deux rangées, et l'onglet Morceau défile.

**Tests** : `TestLAtelierCompose`, `TestLAtelierClips`, `TestLAtelierMorceau`,
`TestLAtelierSurLeDeluge` (`tests/test_ui.py`), **en cliquant** : composer, refuser sans
partie, une basse MIDI et son canal, huit variantes puis l'adoption, ajouter et retirer
une piste CV, varier (l'original intact), une cassure sans grosse caisse, nouveau clip et
suppression, écouter sans sortie audio, jouer sans machine, la grille (chaque clip puis
le silence), ajouter, déplacer et retirer une section, la structure du genre, écrire sur
la carte jetable, partir de ce morceau et le compléter (l'original identique à l'octet),
refuser le plan, un morceau 3.0.4 refusé, et le jeu en direct face au Deluge simulé
(notes sur le canal du lien, arrêt au second clic). Retirer le branchement de la grille
ou de l'adoption les fait échouer (vérifié).

### 5.29 L'éditeur de son (`delugeapp/ui/widgets/soundeditor.py`)

`SoundEditor(sound, color)` modifie le son qu'on lui donne : sept onglets (les six de
`soundedit.SECTIONS` et Modulations) ; chaque réglage est un `_KnobControl` — titre au-dessus
(deux lignes réservées : le libellé dessiné par l'encodeur était coupé à 58 px), `Knob`,
et dessous `describe()` — ou un `_ChoiceControl`. Filtres : la `FilterCurve` ; Enveloppes :
deux `EnvelopeEditor` tirables, synchronisés avec les encodeurs. Modulations : une ligne par
câble (source, destination, profondeur −50..+50, polarité, effet, [Retirer]) et
[Ajouter une modulation]. Signal `changed`.

`SoundEditorDialog(ctx, sound, title, color)` travaille sur une **copie** : [Écouter]
(`render_preview` dans un fil, puis `ctx.player`), [Écouter en réglant] (rejoue 450 ms
après un geste), [Revenir au son de départ], [Annuler], [Garder ce son] ; une ligne résume
`differences()`. `edited_sound()`, `changes()`. Rien n'est écrit sur la carte.

Ouvert par `AtelierPage._edit_sound_button` [Modifier le son…] (onglet Sons, synthé neuf
seulement) et `GeneratorPage._edit_button` [Modifier le son…] (le son retouché rejoint
l'historique).

> **Mesuré à 720 × 540** (la plus petite fenêtre) : huit encodeurs d'enveloppe par rangée
> débordaient et coupaient l'enveloppe 2 — quatre par rangée, enveloppe 1 puis 2 ; les lignes
> de modulation sortaient de la fenêtre, [Retirer] compris — listes resserrées. À 980 × 700,
> l'onglet Sons de l'Atelier coupait ses quatre boutons et écrasait la description du son :
> deux rangées de boutons, colonne défilante.

**Tests** : `TestEditeurDeSon` (encodeurs au clavier, la FM qui montre ses modulateurs et
éteint les filtres, ajouter, régler et retirer une modulation, revenir au départ, garder ou
annuler, écouter sans sortie) et `TestEditeurDansLesPages` (l'Atelier retouche une piste et
le morceau écrit porte la retouche ; annuler ne touche à rien ; une piste MIDI ne se retouche
pas ; le Générateur ajoute le son retouché à l'historique). Débrancher le bouton de l'Atelier
ou la valeur sous l'encodeur les fait échouer (vérifié).

### 5.30 Refonte : un parcours de création, deux niveaux (23 octobre 2026)

**La demande** : « revoir entièrement l'interface : simple à utiliser et à comprendre,
un workflow logique de création musicale, pour le novice comme pour le producteur
confirmé ».

**Deux niveaux.** `Settings.interface_level` (`"simple"` par défaut, ou `"avance"` ;
`config.normalize_level` accepte aussi « avancé », « advanced », « expert ») et
`Settings.advanced`. Dans les pages :

```python
avance(widget)          # propriété Qt « niveau » = « avance » : caché au niveau simple
contexte(widget, nom)   # propriété « contexte » : visible quand la page est dans ce contexte
Page.apply_level()      # appelée après build(), à chaque changement de niveau et par set_context
Page.set_context(nom)   # ex. le générateur : « preset » ou « kit », selon l'onglet
Page._level_changed(advanced)   # crochet des pages (Réglages : ses deux boutons radio)
```

`apply_level` montre ou cache les widgets marqués, et les onglets marqués d'un
`QTabWidget` (`setTabVisible`). **On ne marque jamais un widget que la logique de la page
montre ou cache** (le canal d'une piste MIDI, les outils de batterie) : on marque son
conteneur. La barre d'actions (`_ActionsCompactes`) se recalcule quand un bouton
apparaît (`_incoherent`). Le niveau se change par l'interrupteur de la barre du haut
(`chrome.LevelSwitch`, compact sous 1 180 px), Outils ▸ Mode avancé (`Ctrl+E`) ou
Réglages ▸ Niveau de l'interface ; `MainWindow.set_interface_level` enregistre, synchronise
les trois et réapplique toutes les pages bâties.

**Le parcours.** Ordre des pages (`_page_classes`) : Dashboard (« Accueil », icône `home`),
Atelier, Generator, Toolbox (« Mémo », icône `memo` ; « Notebook » en anglais), Samples,
Synths, Kits, Songs, Health, Settings ; `RAIL_GROUPS` titre les groupes Créer, Bibliothèque,
La carte. Les pages se passent la main :

| d'où | bouton | signal | où |
|---|---|---|---|
| Accueil | 4 portes (`_song_pad`, `_sound_pad`, `_continue_pad`, `_explore_pad`) | `navigateRequested`, `songRequested` | Atelier (`#Style`, ou l'étape en cours), Générateur, choix d'un morceau, Échantillons |
| Générateur | `_try_preset_button`, `_try_kit_button` [Essayer dans l'atelier] | `toAtelier({"preset", "part", "options", "edited"})` / `toAtelier({"kit"})` | `AtelierPage.offer_preset` / `offer_kit` |
| Presets, Kits | `_use_button` [Utiliser dans l'atelier] | `toAtelier` | idem |
| Morceaux | `_open_button` [Ouvrir dans l'atelier] | `navigateRequested("Atelier#SONGS/…")` | `AtelierPage.focus_on` → `open_song` |
| Atelier | `_show_song_button` [Voir dans Morceaux] | `navigateRequested("Songs#…")` | Morceaux, le morceau choisi |

`MainWindow._to_atelier` met l'atelier devant et lui remet l'offre. Sans morceau,
`offer_*` **retient** le son pour la prochaine composition (`_pending_sounds`,
`_pending_kit`, montrés à l'étape Style) ; avec un morceau, `atelier.use_preset` (la piste de
son rôle, `part_for`) ou `use_kit` (la batterie). `ctx.atelier_state` (`{"summary", "step"}`)
dit à l'accueil qu'un morceau est en cours : la première porte devient « Reprendre le
morceau ».

**L'atelier en cinq étapes** (`STEPS`, `STYLE … DELUGE`) : `StepBar` (`stepClicked`,
`set_current`, `set_reached`) au-dessus d'un `QTabWidget` à barre cachée ; [Étape
précédente] / [Étape suivante] dessous ; les étapes 2 à 5 montrent un `EmptyState` sans
morceau. Style : genres, tempo et tonalité (Couleur, Graine : avancé), accords (avancé :
[Écouter les accords], [Autres accords], [Autre accord] — la suite retouchée sert à la
composition), parties, caractère (avancé), [Composer le morceau] / [Recomposer le morceau]
(question avant de remplacer). Sons : colonne Pistes commune aux sons et aux clips
([Ajouter] ; la nature, avancée, sinon déduite de la partie), [Autre son pour la rangée]
(`kitgen.reroll_row`). Clips : grille de batterie **cliquable** (`ClipView.set_clip(…,
rows, editable=True)`, `hitToggled` → `atelier.toggle_hit`), et en avancé `groove_clip`
(toujours depuis le motif droit), `add_euclid`, le style de jeu (`AtelierTrack.feel`,
`FEELS` : un clip neuf), [Clip en MIDI…]. Structure : la grille des sections. Deluge : nom
du morceau, [Écrire le morceau], [Voir dans Morceaux], [Compléter le morceau], l'état de la
machine ([Deluge en direct…], [Synchroniser]), et en avancé [Morceau en MIDI…]
(`atelier.export_midi`, sections en repères). En-tête : [Ouvrir un morceau du Deluge…],
[Écouter un extrait] (`fullest_section`), [Arrêter]. Recliquer le genre en cours ne défait
rien (`_genre_clicked`).

**Générateur à 980 px.** `_ColonneDeReglages` : une colonne défilante dont
`minimumSizeHint` vaut la largeur de son contenu — le séparateur ne la comprime plus (il
laissait 153 px sur 284). Pads de genre sur deux colonnes au-dessus de 270 px visibles,
une en dessous ; encodeurs du centre sur quatre colonnes au-dessus de 300, deux en dessous
(`GrilleAdaptative`) ; listes de « Rôle du son » à sept caractères au moins, graine à 72 px.
`_level_changed` relit la largeur minimale des deux colonnes. Accueil : `ActionPad` prend
la hauteur de sa phrase (`hauteur_voulue`), et `ActionPad.grouper` aligne les portes d'une
rangée. Accords : [Autres accords] et [Autre accord] restent ouverts après la composition ;
la suite retouchée marque le style comme changé (`_style_touched`).

**Kits anciens.** `songwriter.current_kit(kit, sd)` met un kit de la carte au niveau c1.2.1
— bornes en millisecondes converties en trames, résonance, polyphonie — **avant** que
`drum_kit_for` le complète de rangées neuves ; il s'écrit ensuite en attributs. Avant la
refonte, seul l'ancien « Motif en morceau » des Kits convertissait : un kit 2.x choisi dans
l'atelier gardait des bornes que la machine ignore.

**Tests** (`tests/test_ui.py`, en cliquant) : `TestLAtelierEnEtapes` (étapes vides, barre
et boutons, recomposer après question, l'en-tête, le mode simple, [Autre accord], un
accord retouché après composition, la couleur des accords), `TestLAtelierDessineLesClips` (un clic dans la grille, groove non
cumulé, rangée euclidienne, style de jeu, exports MIDI, extrait, [Voir dans Morceaux]),
`TestLesSonsRejoignentLAtelier`, `TestMorceauxDepuisLesOutils` (dans la vraie fenêtre :
générateur, kit construit, preset et kit de la carte, kit 2.x converti, morceau ouvert
depuis Morceaux), `TestLAccueilMeneAuTravail`, `TestLeNiveauDeLInterface` ;
`TestLeManuelDecritChaqueCommande` tourne en mode avancé, un morceau composé.
`TestSongWriter.test_un_kit_ancien_de_la_carte_est_converti_avant_d_etre_complete`
(`tests/test_core.py`).

### 5.31 La page DAW (`delugeapp/ui/pages/daw.py`)

Onzième page, après Morceaux, couleur `PAD_PINK`, icône `link`, raccourci `Ctrl+9` ;
Santé passe sur `Ctrl+0`, Réglages n'a plus de chiffre et garde `Ctrl+,`. Le pad de la
dixième page affiche enfin son « 0 » (`NavPad` prenait 0 pour « pas de chiffre »).

Trois onglets :

* **Vers le DAW** — liste des morceaux, résumé (tempo, pistes, clips, notes, sections,
  arrangement réel ou déduit), cases des formats (MIDI, DAWproject, Reaper), « Joindre
  l'export de pistes du Deluge » (grisée sans export), « Rendre chaque piste sur
  l'ordinateur » (avancé) ; « Exporter pour le DAW… » demande un dossier du PC et écrit
  dans un fil un dossier **neuf**.
* **Depuis le DAW** — « Ouvrir un projet… », une ligne par piste avec ce qu'elle devient
  (synthé d'un rôle, kit, piste MIDI, laisser de côté), sections selon l'arrangement ou
  les scènes, tranches et style (avancé) ; « Écrire le morceau… » passe par
  `songexport.export_song` (nom, plan, accord, fichier neuf).
* **Jouer ensemble** — liste des morceaux, canal de chaque piste (liste par ligne),
  « Garder les canaux déjà réglés », note MIDI Follow, mode d'emploi pas à pas pour
  Ableton Live ou un autre DAW ; « Écrire la copie… » montre le plan et demande l'accord.

À 980 × 640, les colonnes de droite défilent au lieu d'écraser leurs cartes (rendu vérifié
en PNG, français et anglais).

### 5.32 Ce que l'atelier garde (7 novembre 2026)

* **Défaire, refaire** : `_checkpoint(geste)` garde un clone du projet (2 ms) avant chaque
  geste qui le change — composer, ouvrir, pistes, sons, coups, notes, clips, cases, sections,
  tempo et noms (fusionnés à 1,5 s) ; 60 au plus. Boutons [Défaire], [Refaire] dans l'en-tête,
  Ctrl+Z / Ctrl+Y sur la page (un champ de texte garde les siens). Défaire ne défait pas
  `Project.written`.
* **Sons essayés** : chaque son remplacé (autre son, kit, carte, retouche, variante, son venu
  d'une autre page) rejoint une liste par piste, hors du projet (40 au plus) ; [Reprendre ce
  son].
* **Notes d'un synthé** : `ClipView.noteToggled(note, pas)` ; plage gardée d'un clic à l'autre,
  deux octaves au moins, un trait par demi-ton.
* **Brouillon** : `atelier/brouillon.pickle` et sa fiche JSON dans le dossier de configuration,
  écrits 0,8 s après un geste (minuterie branchée sur la **méthode** — par `guard`, elle tirait
  sur une page détruite : plantage de la suite), à l'écriture d'un morceau et à la fermeture ;
  repris à la construction de la page ; l'accueil lit la fiche (`draft_state`). Un brouillon
  illisible devient `.illisible`.
* **Remplacer** : `export_song(…, written=)` propose [Oui] remplacer / [Non] numéroter /
  [Annuler] quand le nom désigne un morceau écrit par l'atelier et inchangé.

### 5.33 Échantillons : étiquettes, annulation, instrument, table d'onde, favoris

`_tag_edit` + `_tag_add` (Entrée ou bouton, complétion), `_tag_filter` (visible dès qu'une
étiquette existe) ; `_undo_fix_button` (avancé) ; `_instrument_button` → `InstrumentDialog`
(plan dans un fil) ; `_wavetable_button` (avancé, un son) ; `_deluge_fav_button` dans
l'aperçu. La liste « Inutilisés » de la Santé écarte les prises du Deluge.

### 5.34 Aide et réglages

Aide ▸ [Signaler un problème…] (`ui/report.py` : rapport éditable, dossier personnel → `~`,
copié, page « New issue » ouverte ; rien n'est envoyé par l'application) ; Aide ▸
[Rechercher une nouvelle version] ; Réglages ▸ À propos ▸ [Vérifier une fois par jour s'il
existe une nouvelle version] (décochée). Réglages ▸ Analyse ▸ [Tout réanalyser] ; le bouton,
Ctrl+R et le bandeau font une analyse **incrémentale** (`_start_scan(full=False)`).

### 5.35 Ce qui s'est ajouté le 8 novembre 2026

* **Morceaux** : `_listen_song_button` (en-tête), `_listen_clip_button` et `_stop_button`
  (onglet Clips), double-clic et Espace (`_listen`) ; le calcul part dans un fil
  (`daw.render_clip`, `render_mix`), un calcul dépassé ou arrêté ne joue pas (`_ecoute`).
* **Outils ▸ Firmware du Deluge…** (`ui/firmwaredialog.py`) : versions de la machine et de la
  carte, [Chercher la dernière version], [Préparer la carte…] (téléchargement, plan, accord,
  pose), puis les trois gestes qui restent sur la machine.
* **Écoute muette** : l'indicateur de lecture devient « ● lecture muette » (ambre, la raison en
  infobulle), la barre d'état le dit à la première écoute, l'accueil en fait sa suggestion et
  Réglages ▸ Écoute l'affiche (`_silence_label`).
* **Fenêtre d'erreur** (`main._install_excepthook`) : [Signaler ce problème…] ouvre le rapport,
  la trace dedans (`ReportDialog(…, detail=…)`).
* `widgets.common.RangeeSouple` : une rangée qui passe à la ligne ; les rangées de l'étape
  Clips de l'atelier en sont faites — à 980 px, le panneau (470 px) perdait sa droite.

### 5.36 L'atelier : écouter en boucle, dessiner, choisir, retrouver ses morceaux (10 novembre 2026)

**Le style suit le morceau** — `AtelierPage._show_style(project)`, appelé par `_set_project`
et `_restore` : genre, tempo, tonique, gamme, ambiance, couleur, graine, curseurs et parties
cochées reprennent ceux du morceau (repris au lancement, rouvert d'un brouillon, rendu par
Défaire). Avec un morceau en cours, choisir un genre ne touche plus à son tempo
(`_next_tempo` : la prochaine composition prend celui du genre, sauf compteur réglé entre-temps,
et la ligne du bas le dit) ; pour un morceau venu de la carte, le pad choisi devient son genre.

**L'en-tête** : `_import_button`, `_drafts_button` [Brouillons…], `_listen_song_button`, puis
trois boutons sans libellé — `_stop_button` (carré), `_undo_button`, `_redo_button` (icônes
`undo`, `redo`), nommés par leur infobulle et leur nom accessible. Mesuré à 1 360 px : six
libellés demandaient 762 px pour 733, et tout l'en-tête se repliait sur ses icônes.
`_ActionsCompactes._largeur_propre` borne la largeur d'un bouton par celle qu'on lui a fixée.

**L'écoute** — une seule entrée, `_start_listening(fn, *args, title, heard, bpm, loop)` : chaque
écoute prend un numéro (`_listen_serial`) ; un rendu qui arrive avec un numéro dépassé — autre
écoute demandée, ou arrêt — est jeté, et le rendu en cours reçoit `cancel()`. `_render(parts,
drums, title, heard, bars, loop)` ; `_render_mix(…, loop_bars)` replie le rendu
(`render.loop_fold`).
* `_loop_button` et `_loop_section_button` [En boucle] : un seul réglage (`_loop_on`, allumé
  d'office) pour le clip, la section et l'extrait ; l'écoute d'un son ne boucle jamais.
* `_context_button` [Avec le morceau] : `atelier.context_parts`.
* `_mute_button`, `_solo_button` et les pads de `SectionMatrix` : `_muted`, `_solo`,
  `_audible()` — pour l'écoute seulement, remis à zéro par `_set_project`.
* La tête de lecture : `_play_timer` (40 ms) lit `Player.position()` — `ClipView.set_playhead`
  ou `SectionMatrix.set_playing(colonne, part)` ; elle s'efface quand le lecteur s'arrête,
  y compris par Espace, qui ne passe pas par la page.
* **La boucle suit les gestes** : `_checkpoint(…, edit=True)` — par où passe tout geste qui
  retouche le morceau —, `_toggle_mute`, `_toggle_solo` et `_context_toggled` appellent
  `_relisten()` ; si une boucle tourne, `_relisten_timer` (180 ms, relancé à chaque geste)
  déclenche `_relisten_now()`, qui refait le rendu (`seamless=True`, sans message) et
  l'échange en place par `Player.replace_array` — ou relance la lecture si la durée a changé.
  Plus rien à faire tourner (clip vidé, pistes toutes muettes) : la boucle s'arrête. Une
  section ajoutée, retirée ou déplacée arrête la boucle d'une section (`_stop_section_loop`) ;
  éteindre [En boucle] l'arrête ; `hideEvent` l'arrête en quittant la page. Le rendu reçoit ses
  propres copies des notes, du motif et du kit : on dessine pendant qu'il calcule.

**Les clips** — l'écoute est **au-dessus** de la grille (dessous, à 980 × 700, il fallait défiler
pour entendre ce qu'on venait de dessiner). `_ClipChips` : la liste des clips prend une rangée,
deux au plus. Boutons : `_empty_clip_button` [Clip vide], `_copy_clip_button` [Dupliquer],
`_double_clip_button` [Doubler la longueur], `_octave_down_button`, `_octave_up_button`.
`ClipView` : numéros de mesure (`HEAD`), barres de mesure sur une batterie de plus d'une mesure,
`noteDrawn(note, pas, durée)` en tirant depuis une case vide, `hitAccented(rangée, pas)` et
`noteAccented(note, pas)` au clic droit, tête de lecture blanche.

**La structure** — `SectionMatrix` : `cellMenuRequested(section, uid, point)` au clic droit
(`AtelierPage.cell_menu` : chaque clip, « Silence », « Ouvrir le clip … à l'étape Clips »),
`muteToggled(uid)` au clic sur le pad ou le nom d'une piste, `soloToggled(uid)` au clic droit ou
Maj+clic, `set_listening(muted, solo)`, `set_playing(index, fraction)`. `_copy_section_button`
[Dupliquer la section]. La seconde rangée de boutons est une `RangeeSouple`.

**Les sons** — `_volume` (curseur 0–50) et sa valeur en décibels, cachés pour une piste MIDI ou
CV ; `_listen_row_button` [Écouter la rangée] (`_render_row` : un kit d'une seule rangée) ;
choisir une rangée la joue si `Settings.autoplay` ; [Autre son] d'un kit et [Autre son pour la
rangée] s'entendent aussitôt.

**Les brouillons** — `_shelve()` range le morceau en cours (`atelierstore.shelve`,
`drafts_dir()`) avant chaque geste qui le remplace (composer, `open_song`, `open_draft`) et
après chaque écriture ; `_checkpoint(…, edit=False)` pour ces gestes-là. `ui/draftsdialog.py`,
`DraftsDialog(entries, summary, current, color)` : [Ouvrir] (ou double-clic), [Supprimer]
(`deleteRequested`, question posée par la page), [Fermer] ; `chosen()`, `forget(ident)`.
Écrire un morceau donne son nom au champ **Nom du morceau**.

Icônes ajoutées (`ui/icons.py`) : `loop`, `undo`, `redo`, `mute`, `solo`.

**Tests** (`tests/test_ui.py`, en cliquant) : `TestLeStyleSuitLeMorceau`,
`TestLAtelierEcouteEnBoucle` (lecteur factice : boucle en mesure, tête de lecture, arrêt pendant
le calcul, deux écoutes coup sur coup), `TestLaBoucleSuitCeQuOnChange`,
`TestLAtelierMuetEtSolo`, `TestLAtelierDessineALaMain`, `TestLAtelierStructureAuChoix`,
`TestLeVolumeDUnePisteDansLAtelier`, `TestLesRangeesDuKitSEcoutent`,
`TestLesBrouillonsDansLAtelier` ; `tests/test_atelier.py` : `TestLesClipsALaMain`,
`TestLaStructureEtLEcoute`, `TestLeVolumeDUnePiste`, `TestLeLecteurEchangeEnPlace`,
`TestLesBrouillonsDeLAtelier`. Vingt-cinq correctifs retirés tour à tour font échouer leurs
tests.

### 5.37 La page Hub MIDI (`delugeapp/ui/pages/hub.py`, 12 novembre 2026)

**Douze pages.** `HubPage` (`TITLE` « Hub MIDI », icône `hub`, couleur `PAD_LIME` — hors du
cycle des douze teintes des pads, toutes prises —, `NEEDS_CARD = False`) se place après le
DAW, sous un nouveau groupe de la colonne, **Relier** (`RAIL_GROUPS["Daw"]`). Son raccourci
est une lettre, `SHORTCUT = "M"` : `mainwindow._page_marks(classes)` donne aux autres pages les
chiffres qu'elles avaient (`Ctrl+0` reste la santé) et la virgule aux Réglages ; `NavPad`
accepte une lettre. Douze pads de 40 px et quatre titres demandent 640 px quand une fenêtre de
640 en laisse 556 à la colonne : `MainWindow._fit_rail` (filtre d'évènements sur `_rail`) passe
les pads à `NavPad.DENSE` (32) et efface les cales des titres, et revient quand la place
revient.

**Le hub vit avec la fenêtre**, quelle que soit la page : `MainWindow.__init__` appelle
`ctx.ensure_hub()` ; `_poll_hub()`, chaque seconde après `_poll_midi()`, fait `hub.rescan()`,
annonce un clavier qu'on branche (« … branché : ses branchements reprennent », ou « le hub MIDI
peut le relier au Deluge (Ctrl+M) ») ou qu'on retire — rien au démarrage ;
`_refresh_hub_chip()` tient la pastille de la barre d'état (`_hub_chip` : grise sans
branchement ou à l'arrêt, « Hub 2/5 » verte si tout passe, ambre si un branchement attend,
rouge si une source est coupée ; un clic ouvre la page). `_card_changed` et `_work_received`
appellent `ctx.refresh_hub_follow()` ; `closeEvent` enregistre (`ctx.save_hub()`).

**La page** : `_power_button` [Hub en marche] (pad à la couleur de la page, cochable),
`_panic_button` [Tout éteindre]. Carte « Qui joue quoi » : `_hint`, une offre (`_offer`,
`_suggest_button` [Brancher sur le Deluge] pour le premier clavier présent relié à rien,
`_connect_button` [Connecter le Deluge] quand il est détecté sans être connecté), la grille
`_matrix` dans `_matrix_area` (défilement horizontal seulement), `_state_label`. Carte « Le
branchement choisi » : `_route_title`, `_route_text` (état, erreur du port, conseil, note de
base des kits), `_form` — `_enabled_box`, `_target_box` (données `follow:a`, `channel:10` —
des chaînes : Qt ne compare pas un tuple Python), `_octave_down_button`, `_octave_up_button`,
`_transpose_label` ; en mode avancé (`_fine`) `_transpose_spin`, `_channel_in_box`,
`_low_spin`, `_high_spin`, `_range_label`, les cases `_pass_notes`, `_pass_bend`,
`_pass_controllers`, `_pass_programs`, `_pass_clock`, la table des boutons `_cc_table`
(colonne 2 : une liste des réglages MIDI Follow par leur nom, puis les 128 numéros),
`_learn_button` [Apprendre un bouton] (le prochain contrôleur venu de la source,
`hub.last_controller`), `_forget_button` ; `_rearm_button` [Rétablir la source] pour une
source coupée, `_remove_button`. Carte « Ce qui passe » (mode avancé) : `_monitor_list`
(200 lignes), `_stats_label`, `_clear_button`. Carte « Et le DAW ? » : `_daw_label`, qui
nomme les ports virtuels trouvés ou dit comment en créer. Fiche et moniteur côte à côte, l'un
sous l'autre sous 900 px (`RangeeAdaptative`) ; les rangées de la fiche sont des
`RangeeSouple`.

`ui/widgets/hubviews.py`, `PatchMatrix` : sources en rangées, destinations en colonnes ; une
diode par port (couleur de son rôle, `ROLE_COLORS` ; cercle vide s'il est débranché ; rouge
s'il est coupé ; blanche un instant au passage d'un message, `pulse()`/`fading()`), un pad par
croisement : éteint et cerclé (« + » au survol), plein (`active`), sombre cerclé (`off`),
pointillé ambre (`waiting`), rouge « ! » (`tripped`), entouré de blanc s'il est choisi.
`cellClicked(source, dest)`, `cellMenuRequested(source, dest, point)` (clic droit sur un pad
branché : `HubPage.cell_menu` — Couper / Remettre en service, Retirer le branchement) ; un
croisement d'un port avec lui-même ne répond pas ; `tip_at(x, y)` donne l'infobulle.

**Le battement** : `_timer` (100 ms, seulement page visible) appelle `_tick`, **méthode liée**
— PyQt débranche une méthode quand la page est détruite, pas une fermeture `guard` : par
`guard`, la minuterie tirait sur une page détruite et la suite de tests tombait (violation
d'accès, comme le brouillon de l'atelier le 7 novembre). `_beat` redessine si l'état a changé
(`_etat`), fait briller ce qui est passé (compteurs), allonge le moniteur, apprend un bouton.

**Tests** : `tests/test_hub.py` (65, ports simulés — `tests/ports_simules.py`, partagé avec
l'interface — et le Deluge simulé au bout d'un vrai `DelugeLink`) ; `tests/test_ui.py` :
`TestLeHubBranche`, `TestLaFicheDuBranchement`, `TestLeHubEnMarche`, `TestLeHubDansLaFenetre`
(pastille, annonces, relais quelle que soit la page, fermeture, reprise des branchements,
`MIDIFollow.XML` lu, colonne resserrée, page à 980 × 640 sans défilement horizontal),
`TestLesFiguresDuManuelSuiventLesPages`. `PageCase` détourne aussi `config.HUB_PATH` et ferme
le hub du contexte.

### 5.38 L'atelier et le générateur, plus puissants (13–14 novembre 2026)

**Générateur** (`ui/pages/generator.py`) :

* `_generate_button` [Générer] → `_generate_new` : **une nouvelle graine à chaque clic**
  (`synthgen.reseeded`, aspects gardés). Mesuré avant : au niveau simple, où la graine est
  cachée, recliquer redonnait le même son. `_generate()` garde le sens « la graine affichée » :
  la graine (`_seed`, avancé, sans dé désormais) refait son son après Entrée (`_seed_entered`).
* `_show_options(options)` : les réglages de gauche **suivent le son affiché** (genre, rôle,
  moteur, graine, curseurs, `_facets`), sans relancer de rendu.
* **Retoucher** (`_build_nudges`, centre, niveau simple) : `NUDGE_PAIRS`, une colonne par curseur
  (Brillance, Saleté, Espace, Largeur, Mouvement), deux pads sans libellé (`minus`, `plus`),
  propriété `nudge` = la clé de `synthgen.NUDGES`, nom accessible et infobulle. `_nudge` →
  `synthgen.nudged` puis `_restyle` (`synthgen.restyled`, retouches à la main gardées) ; en
  butée, on le dit. Éteints pour un son qui ne vient pas du générateur (`_nudge_hint`).
  `GrilleAdaptative` : cinq colonnes, trois sous 330 px.
* **Garder en générant** (`KEEPABLE`, carte avancée à gauche) : huit pads cochables
  (`_keep_buttons`), à la couleur de la page.
* Les curseurs **retouchent le son affiché** : `valueChanged` → `_slider_timer`
  (`SLIDER_DELAY_MS` = 250, branché sur la méthode liée `_sliders_settled`).
* [Produire 8 variantes] : `style_variations`, ou `edited_variations` pour un son retouché ;
  la liste montre ce que change chaque variante ; l'adopter reprend ses réglages. Un son venu
  d'ailleurs garde les mutations. L'historique note le geste (« · Plus sombre »). Listes sans
  barre horizontale (l'élision n'y jouait pas).
* Onglet Kit : **Rangées** (`_kit_roles`, 22 pads cochables, `GrilleAdaptative` 6/4 colonnes
  sous 760 px ; ceux du genre allumés au changement de genre et au premier affichage ; éteints
  et désactivés sans échantillon dans la bibliothèque, `_mark_kit_roles`), [Celles du genre],
  `_pick_sample_button` [Choisir l'échantillon…] (et double-clic sur une rangée). L'onglet
  défile (à 980 × 700, les pads se chevauchaient).

**`ui/rowsampledialog.py`** : `RowSampleDialog(candidats, rôle, row_name, play, color)` — filtre,
liste (un clic joue, `play(candidat)`), [Utiliser ce son], [Écouter], [Fermer] ; `chosen()`.
`choose_row_sample(page, kit, i, genre)` l'ouvre sur la bibliothèque de la page et joue chaque
son par `player.play_file`.

**Atelier** (`ui/pages/atelier.py`) :

* Étape Clips : `_brush_tools` (avancé) — **Clic gauche** (`_brush`) : « Poser ou retirer des
  notes », ou une condition de `conditions.CHOICES` ; `_hit_toggled`, `_note_toggled` et
  `_note_drawn` posent alors la condition (`_condition_at`), un second clic rend « Toujours » ;
  case vide : on le dit, aucun instantané. `_clip_info` compte les notes conditionnées.
  `_fill_warning()` : choisir un remplissage au pinceau, ou [Varier] ▸ roulement FILL, rappelle
  le réglage *Sync Scaling Action ▸ Fill mode* quand la carte dit qu'il manque (mesuré : sur la
  sienne, il manque).
* `ClipView` (`widgets/atelierviews.py`) : `_condition_shade` (assombrie selon la probabilité,
  veilleuse pour le remplissage), `_condition_rect` (plus petite selon la probabilité : à 8 px
  de côté, c'est ce qui se voit), `_paint_condition` (liseré d'or pointillé pour FILL, plein
  pour « sauf FILL », cartouche « 50 », « 1/2 », « F », ou un point blanc ; `save`/`restore`
  autour : la police du cartouche ne doit pas passer aux noms des rangées).
* `_midi_clip_button` [Importer un clip MIDI…] (avancé) : fichier, piste du fichier
  (`QInputDialog.getItem` s'il y en a plusieurs), instantané, message (notes laissées).
* Étape Sons : `_pick_row_button` [Choisir l'échantillon…] (et double-clic sur une rangée),
  instantané, rangée entendue aussitôt ; activé comme [Autre son pour la rangée].
* Étape Deluge : `_audio_button` [Morceau en audio…] (carte avancée « Exporter ») : le mélange
  seul, ou une piste par fichier (`_AUDIO_CHOICES`), rendu dans un fil sur une copie du projet
  (`clone_project`), bouton éteint pendant le calcul (`_exporting`).

**Tests** : `tests/test_atelier.py` — `TestGarderEtRetoucher`, `TestLesConditionsDesNotes`,
`TestLesConditionsDansLAtelier`, `TestUnClipDepuisUnFichierMidi`, `TestLeMorceauEnAudio`,
`TestLesRangeesChoisies`, `TestNotesDuFirmware13.test_un_octet_c1_2_garde_son_sens_en_1_3` ;
`tests/test_ui.py`, en cliquant — `TestLeGenerateurRetoucheEtGarde`,
`TestLesRangeesDuKitAuChoix`, `TestLesConditionsDansLaGrille`, `TestUnClipMidiDansLAtelier`,
`TestLeMorceauEnAudio`, `TestLesRangeesDuKitSEcoutent.test_choisir_l_echantillon_d_une_rangee`.
Sous la plateforme « offscreen », `QTest.mouseDClick` n'arrive pas à une `QListWidget`
(vérifié) : le test émet `itemDoubleClicked`, comme le reste de la suite.

### 5.39 Automation, écoute en flux, envoi des sons compressés (14 novembre 2026)

* **Atelier** (mode avancé, clip de synthé) : rangée `_auto_tools` — `_auto_param`,
  `_auto_shape`, `_auto_low`, `_auto_high`, [Poser la courbe] (`_auto_apply_button`),
  [Retirer la courbe] (`_auto_clear_button`) ; dans la structure, [Montée du filtre]
  (`_rise_button`, actif si un synthé joue dans la section). La vue du clip trace la courbe
  et son résumé (`ClipView.automation_points`). `self._render_cache` est rendu à
  `_render_mix(..., automation=, cache=)`, oublié à chaque projet. Défaire couvre tout.
* **Morceaux** : [Écouter le morceau] joue en flux quand le lecteur sait
  (`hasattr(player, "play_stream")`) — `_render_song_progressively`, `_stream_chunk` (le
  premier morceau lance, les suivants s'ajoutent ; une autre lecture qui a pris le lecteur
  fait abandonner le calcul, `_drop_render`, sans couper ce qu'elle joue), `_stream_end`
  (la queue, puis `end_stream`) ; sans flux, tout est joué d'un coup à la fin.
* **Envoyer au Deluge** : les deux dialogues d'ouverture prennent `sendfiles.open_filter()`
  (MP3, FLAC, OGG en plus quand miniaudio est là).

Explications (`aide.py`) et manuel (fr, en) : « L'automation d'un clip », la lecture en
flux, les sons compressés à l'envoi. Tests, en cliquant : `TestLAutomationDansLAtelier`,
`TestLeMorceauJoueEnSeCalculant`, `TestEnvoyerAuDelugeFenetre.test_un_flac_s_envoie_et_arrive_en_wav`,
`TestAutoverification.test_le_decodeur_manque_aux_sources_et_manquerait_au_paquet`,
`TestLesPolicesSelonLeSysteme`.

### 5.40 Le studio accompagné : l'écran (25 novembre 2026)

La page Atelier devient **le studio** : un écran, trois zones — *le morceau* toujours en vue,
*le plan de travail* qui change avec l'étape, *le guide* à droite —, six étapes : Idée,
Développer, Structurer, Mixer, Masteriser, Sortir (`guide.STAGES`). Forme, dessin et guide
validés par l'utilisateur sur maquettes (`.superpowers/brainstorm/`). Ce paragraphe remplace
la description de l'écran des §5.28, §5.30 et §5.36 ; leurs commandes, sauf celles nommées
plus bas, sont gardées dans le plan de travail.

**Thème** (`ui/theme.py`) : `SURFACE_LO`, `SURFACE`, `SURFACE_HI`, `SURFACE_EDGE`,
`SURFACE_RADIUS = 14` ; `STAGE_COLORS` (ambre, vert, bleu, violet, magenta, cyan) ;
`VERDICT_COLORS` (`erreur` rouge, `ecouter` ambre, `voulu` vert, `reglage` cyan). Une zone est
une surface sans bordure lourde ; les cartes qu'elle contient n'en redessinent pas.

**Pièces** (`ui/widgets/studio.py`) :
```python
class Zone(title, color)                 # body(), header(), lead(), set_title, set_color,
                                         # set_notes(textes) : pastilles qui s'effacent une à une
class StageButton(number, title, color)  # set_status(texte, faite), set_hint, pad_rect,
                                         # name_hint() : la largeur de son nom entier
class StageRibbon(titles, colors=STAGE_COLORS)   # stageClicked(int) ; buttons, set_current,
                                                 # set_status(i, texte, faite) — un clic DEMANDE
    share(width, names, wanted) -> list[int]     # le nom de chaque étape avant l'état d'aucune
class PadButton(icon_name, color, size, lit, round_)
class SongBar                            # play_button, stop_button, loop_button, undo_button,
                                         # redo_button, display (SongDisplay), menu_button, menu(),
                                         # set_summary(origine, résumé)
class VerdictChip(verdict) ; class FindingCard(finding, choice, reasons)
class AdviceCard(advice, choice)
class GuidePanel                         # WIDTH = 320, TAB_WIDTH = 40
    listenRequested(ident, clé)          # « » : tel quel
    adviceRequested(ident, clé)          # écouter une proposition
    applyRequested(ident, clé)           # garder — un constat comme une proposition
    meantRequested(ident) ; selected(ident) ; nextRequested() ; collapsedChanged(bool)
    set_bilan(bilan, facts=(), next_text="", stage=None)
    cards() ; advice_cards() ; card(ident) ; next_button ; collapse_button ; set_collapsed(bool)
class MixStrip(uid, name, color)         # levelChanged(uid, valeur), muteToggled(uid),
                                         # soloToggled(uid) ; set_level, set_locked(raison),
                                         # set_listening(muted, solo) ; HAUTEUR_MIN = 150 ;
                                         # shown_name() : un nom long s'abrège (ElidedLabel)
FREE_LABEL = "libelleLibre"              # un bouton qui porte le nom d'une correction
```
Le ruban **place lui-même ses étapes** (plus de disposition en rangée) : chacune reçoit
d'abord la largeur de son nom, les états se partagent ce qui reste, et les noms ne cèdent —
tous en proportion — que lorsque la place leur manque ; à 980 px, l'état long de la première
(« Downtempo · 100 BPM · Do majeur ») mangeait le nom des autres. `set_bilan(stage=…)`
montre d'abord les constats de l'étape affichée, puis ce qu'elle propose, puis les constats
des autres étapes : sur une boucle du Deluge, la structure proposée à l'étape Structurer
passait sous le bord du panneau. Un bouton du guide (`_FlowButton`) s'abrège à la graisse
dans laquelle il s'écrit (`measure_font`, `shown_text`), et seulement s'il déborde de plus de
`TOLERANCE` points.
Un bouton au libellé libre (« Jouer Si », « Garder « Jouer Si » ») porte la propriété
`libelleLibre` : son infobulle commence par son libellé, et le test du manuel ne lui demande
pas d'y être cité. **Un widget ne se montre qu'une fois dans son parent** : montré avant, il
s'ouvre en fenêtre le temps d'un éclair et la vraie perd la main (trouvé sur
`AdviceCard.why_label` et `FindingCard.why_button` : Ctrl+Z ne répondait plus) —
`tests/test_ui._fenetres_montrees` le garde.

**La grille du morceau** (`SectionMatrix`, `ui/widgets/atelierviews.py`) : chaque case montre
les notes de son clip en miniature (`set_previews(previews, bars=None)`, `preview_rects`) ;
devant chaque rangée le pad d'écoute, le nom, le son, les touches M et S ; `trackSelected(uid)`
(clic sur le nom), `cellOpened(section, uid)` ou `cellClicked` selon
`set_click_mode("open" | "cycle")`, `suiteClicked()` (colonne « la suite du morceau » d'une
boucle d'une section), `set_compact(bool)`, `tip_at(x, y)`. `COL_W`, `ROW_H`, `HEAD_H`,
`LABEL_W` se lisent sur l'**instance** : les colonnes se serrent de `MAX_COL` à `MIN_COL`
(`WIDE_COL` pour une ou deux sections). Un clip venu de la carte porte un coin clair.
L'en-tête d'une section montre **son nom d'abord** : sa durée ne paraît à côté que s'il tient
entier (`bars_fit(width, name, bars)`) — et les durées se montrent **toutes, ou aucune**
(`bars_shown(col)`) : « Intro 8 mes. » à côté d'une « Boucle A » sans durée se lisait comme un
oubli. L'infobulle d'un en-tête dit toujours les deux.
`StepBar` et `StepButton` sont retirés.

**Le rouleau** (`ClipView`) : clavier à gauche (`KEYS_W`, `key_rect(note)`), tonique dorée et
gamme éclaircie (`set_key(root, scale)`), une autre piste en fantôme (`set_ghost(events,
color, steps)`), des notes cerclées avec leur mot (`set_marks(marks, text)`), la bande des
forces sous la grille (`FORCE_H`, `force_rects()`), `automation_points(param)` calculé à la
demande. Signaux et gestes de dessin inchangés.

**La page** (`ui/pages/atelier.py`) : `STAGES` (aide et vues de chaque étape), `stage_of(vue)`,
`stage_name(étape)`, `IDEA … OUTPUT` ; les **vues** gardent leurs numéros et leurs noms
(`STEPS` : Style, Sons, Clips, Structure, Deluge, + Mixer, Masteriser ; `STYLE … MASTER`) —
les brouillons rangés et les adresses `Atelier#Clips` y mènent toujours. `show_stage(étape)`,
`current_stage()`, `show_step(vue)`, `current_step()` ; `focus_on` accepte le nom d'une étape,
dans les deux langues. `AtelierPage.color` est la couleur de l'étape affichée.

* `_song_bar` : `_listen_song_button` (la **section choisie** ; sans morceau, les accords),
  `_stop_button`, `_loop_song_button`, `_undo_button`, `_redo_button`, menu [Morceau] (ouvrir
  un morceau du Deluge, brouillons). Espace : le clip ou le son à l'étape Développer, la
  section ailleurs.
* `_ribbon` : l'état de chaque étape vient de `guide.stage_status`.
* `_song_zone` : `_matrix` (toujours visible), `_new_part`, `_new_kind` (avancé),
  `_add_track_button` (la piste joue d'office dans la section choisie),
  `_remove_track_button`, `_grid_hint`. Un clic sur une case ouvre le clip (volet Notes) ; à
  l'étape Structurer il change le clip joué.
* `_work_zone` : `_compose_button` en tête ; à l'étape Développer, les volets `_notes_tab` et
  `_sound_tab`. Idée : `_recent_list` (huit morceaux, les derniers reçus du Deluge en tête),
  `_open_recent_button`, `_import_button`, `_drafts_button`, puis le style. Mixer : `_strips`
  (une `MixStrip` par piste ; verrouillée pour une piste MIDI/CV ou venue du Deluge).
  Masteriser : `_master_hint`, `_master_next_button`. Sortir : `_write_button` seul —
  `_write_song` suit `atelier.writing_mode` : rien à écrire, `songexport.export_patch(parent,
  ctx, build_patch, say)`, `export_insert`, ou `_write_whole(preface)` (`export_song(…,
  preface="")`, `Page.write_song(…, preface="")`) ; `_write_hint` annonce l'écriture avant le
  clic, et suit chaque geste.
* `_guide` (`GuidePanel`, posé hors disposition sur `_guide_slot`) : `_guide_now` refait le
  bilan (3 à 10 ms) à l'ouverture, au changement d'étape, après chaque geste — 300 ms après
  un geste de dessin (`_guide_timer`) ; `_listen_fix` / `_listen_advice` jouent une **copie**
  (`guide.preview`) ; `_apply_fix` est un geste que [Défaire] rend ; `_accept_finding` écrit
  `guide_path()` ; `_show_finding` ouvre la piste et le clip, cercle les notes
  (`ClipView.set_marks`) et montre l'autre piste en fantôme. Sous `GUIDE_FLOATS_UNDER`
  (1 100 px) le guide est replié d'office et s'ouvre par-dessus le plan de travail ; sous
  `COMPACT_UNDER` (640 px de haut) la grille serre ses rangées ; sous `MIX_HINT_OVER`
  (680 px) l'étape Mixer laisse la place de son mot d'explication aux tranches.

Retirés : l'en-tête et son sous-titre, la barre des cinq étapes, [Étape précédente], la
colonne des pistes avec [Muet] et [Solo], [Écouter un extrait], [Compléter le morceau]
(`_complete_button`).

Explications (`aide.py`), anglais (`i18n/en/ui_widgets_studio.py`, `core_guide_*.py`,
`core_songpatch.py`, catalogues de la page, de l'aide et de l'export repris), manuel (fr,
en : chapitre Atelier récrit — l'écran, le morceau, le guide, les six étapes ; figure
`atelier` redessinée). Tests, en cliquant : `TestLesTonsDuStudio`, `TestLaZoneDuStudio`,
`TestLesEtapesDuStudio`, `TestLaBarreDuMorceau`, `TestLaPastilleDuVerdict`,
`TestLePanneauDuGuide`, `TestLaTrancheDeMixage`, `TestLaGrilleDuMorceau`, `TestLeRouleau`,
`TestLeGuideDansLAtelier`, `TestLesPortesDeLIdee`, `TestLaConsoleDeLAtelier`, et les classes
`TestLAtelier…` adaptées (`AtelierCase._onglet`, `_piste`).

### 5.41 Le studio : la console, le mastering, la sortie, le guide qui mesure (25–27 novembre 2026)

> **Chantier 4, partie C** : les retours et le volet Tranche du studio sont remplacés ; voir §5.45.

Les étapes Mixer, Masteriser et Sortir du studio (§5.40), sur le son du §4.60. Ce paragraphe
remplace ce que §5.40 disait de « la tranche de mixage » (`MixStrip`, retirée).

**Pièces de la console** (`ui/widgets/console.py`) :
```python
fader_db(position) ; fader_position(db) ; db_text(db)
class Fader            # −60 à +12 dB, course non linéaire ; souris, Maj, molette, double-clic
class MixKnob          # un bouton rond et sa valeur en clair ; pressed / released
class LevelMeter       # crête qui tient puis retombe, niveau moyen
class ConsoleStrip     # nom, place, réverbération, curseur, deux vumètres, M, S
class ReturnStrip ; class OutputStrip     # la marge, les vumètres, les LUFS, le limiteur
class StripPane        # le volet Tranche : tous les réglages de la piste choisie, ou d'un retour
class MasterPane       # couleur Deluge / Nette, ton, colle, largeur, niveau
class MixSpectrum      # set_tracks([(uid, couleur, fréquences, dB)]), set_overlap(bande)
class LoudnessMeter    # le niveau contre sa cible, la crête vraie, la plage, le limiteur
```

**L'écoute en direct.** Avec numba et une sortie qui sait jouer une source, la page charge
les pistes brutes dans un `mixer.Engine` que le lecteur tire : un geste de console, une piste
coupée ou isolée s'entendent à la tranche de calcul suivante, **sans rendu** ; sinon le
passage se calcule d'avance, et sonne pareil. [Défaire] d'un geste de console ne coupe pas
l'écoute (`MIX_GESTURES`).

**L'étape Mixer** : une tranche par piste, les deux retours, la sortie ; à gauche, les
volets [Spectre] et [Tranche] (les deux l'un sous l'autre dans une fenêtre haute). Les
tranches se serrent dans une fenêtre basse, défilent quand elles sont nombreuses ; la sortie
reste en vue. **L'étape Masteriser** : la destination (quatre boutons), [Mesurer le morceau]
(le morceau entier, dans un fil ; relancée seule une seconde après un réglage fait à cette
étape), les colonnes Niveau, Équilibre et Master, [Morceau de référence…] en avancé.
[Morceau entier] joue le morceau depuis la section choisie. **L'étape Sortir** : « Le
fichier fini » ([Exporter le morceau fini…], 24 ou 16 bits, ses pistes en avancé, après un
plan qui dit sa durée, son niveau, sa crête vraie, les pistes muettes qui n'y seront pas) et
« Écrire le morceau sur la carte » ([Reporter le mixage sur le Deluge], cochée d'office dès
que la console a un niveau ou une place à donner).

**Le guide aux étapes 3 et 4** (`ui/widgets/studio.py`, `ui/pages/atelier.py`) :
```python
class PointRow(point)          # ✓ réglé, ● à voir (à la couleur du verdict), ○ pas encore mesuré
GuidePanel.set_points(points, note="") ; point_rows() ; point_row(key) ; points_note()
GuidePanel.set_bilan(bilan, facts, next_text, stage, note)
```
La liste des points est en tête du panneau, hors de la zone qui défile ; un clic sur un point
à voir amène **le haut** de sa carte sous les yeux. Sous des points qui attendent, le guide
ne dit pas que tout tient debout : une ligne dit ce qu'il fait, ou ce qu'il attend. La page
**mesure le mélange** dans un fil (`mixanalysis.measure` sur la section la plus pleine) en
entrant à l'étape Mixer et 600 ms après un geste de console fait à cette étape ; ailleurs, un
geste périme la mesure sans la refaire ; une mesure dépassée est arrêtée et jetée. « Avec… »
et [Tel quel] d'une proposition de mixage se comparent **pendant que la boucle tourne**
(`Engine.set_mix` de la copie, puis du projet) ; [Garder] règle la console d'un geste que
[Défaire] rend, et la mesure repart ; « C'est voulu » ne change pas le son et ne périme
rien. Le spectre trace la bande que désigne le constat choisi. À l'étape Masteriser, les
points attendent [Mesurer le morceau] ; « Atteindre -14 LUFS » est calculé dans un fil à la
suite de la mesure (`mixer.reach_target`), à cette étape seulement.

**Deux règles de dessin, trouvées en regardant.** Un widget tracé à la main qu'on veut à une
taille fixe est un `QAbstractButton`, pas un `QPushButton` : la feuille de style de
l'application donne aux `QPushButton` une hauteur minimale (20 px et 12 de marge) qui passe
devant `setFixedHeight` — un point du guide faisait 34 px au lieu de 24, un pad de la barre
30 × 34 (`PointRow`, `PadButton`). Un bouton qu'on peut cocher se taille sur son libellé **en
gras** (`_FlowButton.sizeHint`, `_bold_excess`) : coché, sa feuille l'écrit ainsi, et le
gras demande 4 % de plus — le libellé débordait de sa place et se lisait rogné.

Aide (`ui/aide.py`), anglais (`i18n/en/` : `ui_widgets_console.py`, `core_mixer.py`,
`core_guide_mixing.py`, catalogues de la page et du panneau repris), manuel (fr, en :
sections 4, 5 et 6, « Les cinq points du guide », « Les trois points du guide », figure
`console`, glossaire). Tests, en cliquant : `TestLesPiecesDeLaConsole`,
`TestLaConsoleDeLAtelier`, `TestLeVoletTranche`, `TestLEcouteEnDirect`,
`TestLEtapeMasteriser`, `TestExporterLeMorceauFini`, `TestLeGuideAuxEtapesMixerEtMasteriser`,
`TestLeGuideCompareEnDirect`, `TestLePanneauDuGuide` (les points). Un essai d'écoute en
direct qui veut prouver qu'aucune boucle n'est refaite compte les rendus de boucle
(`EcouteCase._rendus_de_boucle`), pas les lectures des pistes brutes : le guide les relit
pour sa mesure.

### 5.42 La façade : cinq espaces, la barre du haut, des surfaces (27–28 novembre 2026)

Le chantier 3 du studio accompagné : le reste de l'application dans le dessin du studio.
Conception : `docs/superpowers/specs/2026-11-27-studio-chantier-3-cinq-espaces-design.md`.
Les douze pages sont **regroupées**, pas fondues : chacune garde sa clé (`Samples`,
`Health`…), que l'aide, le manuel et les adresses `Page#Partie` citent toujours.

**Les espaces** (`ui/spaces.py`, sans Qt) :

```python
@dataclass(frozen=True) class PageInfo: key, title, icon, hint
@dataclass(frozen=True) class Space:    key, title, icon, pages, hint
SPACES   # accueil (Dashboard, Toolbox) · studio (Atelier) · sons (Synths, Kits, Samples,
         # Generator) · deluge (Songs, Health, Hub, Daw) · reglages (Settings)
PAGES    # {clé: PageInfo}, dans l'ordre des espaces
space(key) ; space_of(page) ; siblings(page) ; mark(space_key)   # « 1 » … « 5 »
remembered(text) -> {espace: page} ; remember({espace: page}) -> str   # « sons=Kits;… »
```

Un essai tient les titres et les icônes de `PAGES` d'accord avec `TITLE` et `ICON` des
pages. Le nom français de l'atelier reste « Atelier » (« Studio » en anglais).

**La fenêtre** (`ui/mainwindow.py`). `go_to(clé de page)` garde son sens ;
`open_space(clé d'espace)` montre la dernière page vue de l'espace, et sa première page
quand l'espace est déjà affiché ; `open_tab(rang)` ; `current_space()`. La mémoire des
espaces se lit et s'écrit dans l'état de la fenêtre (`window/spaces`). Raccourcis :
`Ctrl+1` à `Ctrl+5` (les espaces), `Alt+1` à `Alt+4` (les onglets de l'espace affiché),
`Ctrl+G`, `Ctrl+M`, `Ctrl+,` ; `Ctrl+6` à `Ctrl+0` et `Ctrl+B` n'existent plus.
`Ctrl+F` vise le champ de recherche de la page affichée, ou celui de la dernière liste de
sons regardée (`SEARCHABLE`). Le widget central est un `Backdrop` : le fond, et sa lueur à
la couleur de la page.

* **La colonne** (`RAIL_WIDTH = 64`, sur toute la hauteur) : l'emblème, qui scintille tant
  qu'un son joue, et cinq `SpacePad` (`QAbstractButton`, 64 × 60 : un pad de 42 px, le nom
  dessous). Le pad de l'espace affiché s'allume **à la couleur de la page montrée**.
  Réglages en bas. Plus de groupes ni de repli.
* **La barre du haut** (`TOPBAR_HEIGHT = 58`), de gauche à droite : `Wordmark` (le nom) ;
  **le lecteur de la page** ; `OutputMeter` ; `DelugePill` ; le pad « ? » (F1) ; le pad
  « ≡ » (`main_menu()`, F10 — chaque action à raccourci est aussi une action de la
  fenêtre, pour valoir menu fermé). La recherche « partout » est retirée ; la bascule
  Simple | Avancé (`LevelSwitch`) est dans la barre d'état.
* **Le lecteur** : une page peut offrir le sien — `Page.top_deck() -> QWidget | None` —,
  que la fenêtre loge dans la barre tant que la page est affichée (`_host_deck` : la pièce
  est d'abord dite logée, `set_docked(True)`, puis déplacée ; une pièce qui refuse reste
  dans sa page). À défaut, `TopDeck` : `TransportPill` (écouter, arrêter — ce que fait
  `Espace` sur la page) et l'écran de la carte (`OledDisplay`). Dans l'atelier, c'est la
  barre du morceau (`studio.SongBar`) : la boucle, l'écran du morceau, trois `Readout` —
  le tempo, le ton **entendu** par le guide, la position pendant l'écoute —, défaire,
  refaire, le menu du morceau. Construite seule, la page garde sa barre en tête.
* **Quand la place manque** (`HEADER_TIERS = 5`, `_fit_header`, `_set_tier`) : les
  paliers se calculent sur ce que la barre **demande** dans la langue et la police
  affichées (`minimumSizeHint`), jamais sur des largeurs écrites d'avance. Cèdent, dans
  l'ordre : les trois afficheurs (1), le nom (2), le texte du niveau et le détail de la
  pastille (3), le mot de la pastille (4).
* **Le niveau de sortie** : `core/audio_out.Player.output_levels() -> (gauche, droite)` —
  la crête de ce qui est sorti au dernier rappel audio, ramenée au volume d'aperçu, `(0, 0)`
  passé `LEVELS_FRESH = 0,25` s sans rappel ou à l'arrêt ; le relevé (`_tap`) est fait dans
  un `finally` du rappel et ne peut pas le faire échouer. `OutputMeter` : dix-sept voyants
  par canal, 3 dB chacun de −48 dB à la pleine échelle (`FLOOR_DB`, `STEP_DB`), ambre dès
  −12 dB (`AMBER_DB`), le dernier rouge au-delà de la pleine échelle (`OVER`) ; il retombe
  de 1,2 dB par pas (`FALL_DB`). La fenêtre le nourrit toutes les 50 ms ; à côté, la
  lecture que la page lui donne (`Page.output_reading()` : dans l'atelier, les LUFS de
  l'écoute en direct).
* **La pastille du Deluge** (`DelugePill`, `QAbstractButton`, 30 px) : un point et un mot
  — gris « Deluge », or « Deluge détecté », vert « Deluge connecté » — et ce qui attend la
  carte quand on travaille sur sa copie (`set_detail` : « 3 à envoyer »,
  « synchronisation… »). `set_compact(0|1|2)` : tout, sans le détail, le point seul.

**L'en-tête d'une page** (`ui/pages/base.py`, `PageHero`, 50 px) : à gauche les onglets
de l'espace — un `TabPad` par page, à sa couleur, celui de la page affichée allumé ; un
clic demande (`Page.navigateRequested`) sans cocher — ; puis la phrase qui dit à quoi sert
la page ; à droite ses actions. Quand la place manque : la phrase cède, puis les libellés
des actions, puis ceux des onglets. L'atelier n'a pas d'en-tête : son ruban en tient lieu.

**Les surfaces** (`ui/art.py`, `ui/widgets/common.py`, `ui/theme.py`). Un panneau n'a plus
de cadre : `art.paint_surface(p, rect, top, bottom="", radius=14, edge=SURFACE_EDGE)` — le
ton `SURFACE`, un filet clair en haut. `Card` se peint lui-même, et ne se peint pas quand
il est posé sur une zone ou sur un autre panneau (`Card.SURFACES`, `on_surface()`) : plus
de boîte dans une boîte. Les vues — tables, arbres, listes — et les textes à lire prennent
le ton du creux (`SURFACE_LO`) sans cadre ; un champ où l'on écrit garde son bord ; un
volet d'onglets a 6 px de marge. `art.paint_backdrop(p, rect, base, color)` : la lueur du
fond, en haut à droite. Un widget tracé à la main est un `QAbstractButton` : la feuille de
style ne tient pas la hauteur d'un `QPushButton`.

**L'accueil** (`ui/pages/dashboard.py`). En tête, `SongCard` « Votre morceau » : le
résumé, le ruban des six étapes (`studio.StageRibbon`), [Reprendre] ; sans morceau, les
deux départs. L'accueil ne lit pas le brouillon et ne fait tourner aucun guide : il redit
ce que l'atelier lui laisse dans `ctx.atelier_state` — `summary`, `step`, `stage`,
`origin`, `stages` (les six lignes du ruban), `lang` — et que la fiche du brouillon garde
(`draft_state()` ne rend les lignes que dans leur langue). Un clic sur une étape ouvre
`"Atelier#<nom de l'étape>"`.

**Les tâches de fond** (`ui/tasks.py`). Le `Worker` — un objet Qt écrit en Python — **reste
dans le fil de l'interface** : il y est créé, il y meurt ; seule sa méthode `run` s'exécute
ailleurs (`_TaskThread.run`). Déplacé dans le fil de travail et détruit là, il figeait
l'application une fois sur quelques milliers de tâches (un verrou de Qt pris par un fil,
celui de Python par l'autre ; `tests/sonde_fin_de_tache.py` le reproduisait). Et **contexte
fermé, plus rien ne part** : `CardWork` ne lance ni synchronisation, ni compte, ni
comparaison une fois `ctx.closed` (`_closed()`) — un fil encore en marche à la sortie fait
tomber l'application.

**Des listes qui tiennent** (`ui/widgets/common.py`) : `ColonnesPartagees(view, parts)` —
la largeur d'un petit tableau partagée à proportion ; `GrilleAdaptative(…, seuil=0,
marge=)` — le seuil se **mesure** (`threshold()` : ce que les colonnes demandent) ;
`LignesRepliees` — le retour à la ligne d'une liste compte la boîte que la feuille de
style ajoute à l'élément (mesurée : la demande d'un élément vide), au pixel près, parce
que Qt range les éléments sur la largeur de la vue et les dessine sur celle du contenu.

**Le manuel** (`docs/manuel.*.md`, `ui/manuel_dessins.py`) : sept parties — `prise-en-main`,
puis `espace-<clé>` pour chacun des cinq espaces, `reference` ; chaque page dans la partie
de son espace, dans l'ordre de ses onglets ; les 178 ancres de chapitres et de sections
d'avant gardées. « Premiers pas » devient « Le parcours : de la boucle au morceau fini »
(ancre `premiers-pas`) : les six étapes dans l'ordre, par le libellé de leur bouton.
Figures : `fenetre` (`REPERES_FENETRE`, onze repères nommés — le tableau du manuel en a
autant de lignes), `espaces` (lue de `spaces.SPACES` ; remplace `pages`), `pastille` (dix
libellés : ses mots), `lecteur` (treize : les deux lecteurs).

**Ce que la fenêtre dit d'elle-même** (relecture finale, 28 novembre). Quatre textes
décrivaient encore la façade d'avant, comptaient sans accorder ou ne tenaient plus dans
leur rangée ; chacun a son essai :

* Aide ▸ Raccourcis clavier (`_show_shortcuts`) cite **chaque** raccourci des actions de la
  fenêtre — `F10` et `Ctrl+Maj+I` y manquaient —, et rien d'autre que `Ctrl+Z` et `Ctrl+Y`,
  ceux de l'atelier ; `Ctrl+F` y est « le champ de recherche de la page affichée », plus une
  « recherche globale ».
* La phrase des Réglages qui renvoie à la bascule Simple | Avancé la situe dans **la barre
  d'état, en bas de la fenêtre**.
* Le contenu de la carte, en tête de l'écran (`_card_counts`), accorde chaque mot avec son
  compte : « 1 morceau », « 56 morceaux ». Les mots étaient assemblés hors de toute phrase :
  l'essai des messages comptés ne les voyait pas.
* La liste des clips d'une piste abrège ses mesures comme l'en-tête d'une section
  (« 4 mes. », « 1 mesure ») : écrit en entier, le quatrième clip passait à la ligne à 980 px.
  Le menu d'une case, lui, écrit « 4 mesures ».

Tests, en cliquant : `TestLesEspaces`, `TestLesCinqEspaces`, `TestLesOngletsDeLEspace`,
`TestLaColonne`, `TestLaBarreDuHaut`, `TestLeLecteurMonte`,
`TestLEchelleDeSortie`, `TestLeNiveauDeSortie`, `TestLaPastilleDuDeluge`,
`TestLaPastilleDansLaFenetre`, `TestLesSurfacesPartout`, `TestLeFondDeLaFenetre`,
`TestLAccueilMontreLeParcours`, `TestTasks` (mille tâches sans interblocage),
`TestLeManuelSuitLeParcours` ; `tests/test_atelier.py::TestLeLecteurDitCeQuiSort`.

### 5.43 Le grand rouleau : tirer une note, l'éditeur de clip (28 novembre 2026)

Chantier 4, partie A. Demandé le 28 novembre : « en mode édition avancée, la vue piano roll
est trop petite pour être exploitable […] un pop-up […] scrollable ». Mesuré sur sa capture :
8 à 10 px par note, ni défilement ni grossissement, et pas moyen de déplacer une note.

**Les gestes — dans les deux rouleaux** (`ClipView`, `ui/widgets/atelierviews.py`) :

```python
noteMoved = pyqtSignal(int, int, int, int)   # hauteur, case où elle part, hauteur et case d'arrivée
noteResized = pyqtSignal(int, int, int)      # hauteur, case où elle part, durée en pas
noteForced = pyqtSignal(int, int, int)       # hauteur, case où elle part, force 1–100
keyPressed = pyqtSignal(int)                 # une touche du clavier
rowPressed = pyqtSignal(str)                 # le nom d'une rangée de batterie
cellHovered = pyqtSignal(object)             # (hauteur ou rangée, case), ou None
```

* Une note **tenue par son corps** et tirée d'au moins une case se déplace ; **par son bord
  droit**, elle se rallonge ; lâchée sans être sortie de sa case, elle se retire, comme avant.
  Tirée puis ramenée, elle ne bouge pas et ne s'efface pas. Le bord fait `EDGE` = 6 px, un
  tiers de case au plus ; une note de moins de `EDGE_MIN` = 12 px n'en a pas.
* Une **barre de la bande des forces** se tire : la force exacte. De deux barres au même
  endroit (un accord), on tient celle dont le sommet est le plus près de la souris.
* Le curseur dit le geste (↔, main ouverte, main fermée) ; un contour doré montre où la note
  ira (`moving()`, `stretching()`, `forcing()` le disent aux essais).
* Un clic sur une case vide pose la note **où l'on a appuyé**.
* **Un geste ne commence qu'à `DRAG_MIN` = 4 px de l'appui** — une note tenue, un bord, une
  barre de force, une note qu'on dessine : en deçà, c'est un clic (au bord d'une case, deux
  pixels de tremblement suffisaient à en changer). Parti, il suit la souris où qu'elle aille,
  jusque sur le point d'appui.
* Pour viser : `note_rect(note, step)`, `edge_point`, `force_point(rang, force)`, `row_rect`.

**Le mode défilant** — `ClipView(scrollable=True)`, choisi à la construction :

* tout le clavier (0 à 127) ; une rangée de `ROW_PX` = 18 px (10 à 36), une rangée de batterie
  de `DRUM_PX` = 34 px (20 à 60) — peu de rangées remplissent la vue — ; un pas jusqu'à
  `STEP_PX_MAX` = 64 px, jamais plus étroit que ce qui remplit la largeur ;
* **une grille entière et une vue** : `_virtual_grid()` rend la grille de tout le contenu,
  décalée du défilement — toutes les places se calculent sur elle —, `_view_grid()` ce qu'on
  en voit ; le tracé est rogné par bandes (`_clip`, `_bands` : numéros de mesure, clavier ou
  noms, forces, tête de lecture). Sans le mode défilant les deux n'en font qu'une, et rien
  n'est rogné : **le rouleau de l'atelier est le même au pixel** (comparé à `33802ac`) ;
* `scroll_to`, `scroll_offset`, `set_row_px`, `set_step_px`, `zoom_rows`, `zoom_time`,
  `fit`, `visible_notes`, `visible_steps`, `view_rect`, `scroll_bars`, `row_px`, `step_px` ;
* la molette défile en hauteur (trois rangées par cran) ; avec Maj — ou une molette qui
  penche — dans le temps (quatre pas) ; avec Ctrl elle grossit les rangées, avec Ctrl+Maj le
  temps, autour de la souris. Hors du mode défilant, elle passe son chemin ;
* les notes du clip sont **au milieu** tant qu'on n'a pas défilé ou grossi soi-même ;
  `fit()` et un autre clip les y remettent ; le même clip réaffiché garde sa place ;
* tirer une note à moins de `EDGE_SCROLL` = 18 px d'un bord fait défiler — une fois le geste
  commencé : une note tenue sans bouger près du bord ne fait rien défiler — ; hors de la vue,
  elle vise le bord de ce qu'on voit ; la tête de lecture fait avancer la vue, jamais sous
  la main.

**L'éditeur de clip** (`ui/clipeditor.py`) : une fenêtre non modale de la fenêtre principale,
qui n'est qu'une **seconde vue** du clip choisi dans l'atelier.

```python
class ClipEditor(QWidget):
    playRequested = pyqtSignal()               # Espace
    title: QLabel ; view: ClipView             # le rouleau, défilant
    listen_button, loop_button, context_button, undo_button, redo_button
    brush: QComboBox                           # le pinceau des conditions, niveau avancé
    zoom_out_rows, zoom_in_rows, zoom_out_time, zoom_in_time, fit_button
    info: QLabel ; readout: QLabel             # « 16 notes sur 4 mesures. » ; « Mi3 — mesure 2, temps 3 »
    octave_down_button, octave_up_button
    def show_clip(self, clip, color=GOLD, rows=None, editable=False,
                  title="", info="", notes=True) -> None
    def set_advanced(self, advanced: bool) -> None
def place_text(step: int) -> str               # « mesure 2, temps 3[, double croche 2] »
```

* **[Agrandir]** (volet Notes, rangée d'écoute) et **F11** l'ouvrent
  (`AtelierPage._open_clip_editor`, `clip_editor()`). La page branche le rouleau de l'éditeur
  sur les mêmes gestes que le sien (`_wire_clip_view`), nourrit les deux ensemble
  (`_clip_views`, `_show_in_editor`, `_mark_view`, `_set_playhead`), et tient pour un seul
  réglage [En boucle], [Avec le morceau], défaire et refaire, le pinceau, le niveau.
* Échap ferme ; Espace écoute ou arrête — un `QShortcut` de la fenêtre, pas une touche
  qu'elle reçoit : un bouton cliqué garde le clavier et la prenait pour lui — ; Ctrl+Z et
  Ctrl+Y défont et refont ; la fenêtre garde sa place (`clipeditor/geometry`, dans `common.window_store()` — le magasin de l'état
  des fenêtres, que `MainWindow._settings_store` emploie aussi) ; `release_audio` la ferme
  avec l'application.
* Une touche du clavier ou le nom d'une rangée fait entendre la note ou le coup, seul
  (`_key_pressed`, `_row_pressed`) — sauf pendant une écoute du morceau, qu'elle n'interrompt
  pas.
* `fit_font(police, texte, largeur)` : le nom de la bande des forces tient dans la colonne
  du clavier (« VELOCITY » y perdait sa première lettre).

Tests, en cliquant : `TestLesGestesDuRouleau`, `TestLeRouleauQuiDefile`,
`TestLAtelierDessineALaMain` (déplacer, rallonger, force), `TestLeRouleauFaitEntendre`,
`TestLEditeurDeClip`.

### 5.44 Le volume par lots : la fenêtre, le parcours, les deux pages (28 novembre 2026)

Chantier 4, partie B. La demande d'un utilisateur, transmise le 28 novembre : « une fonction
permettant d'effectuer des opérations par lots, par exemple pour ajuster le volume des synthés
et des kits sur tous les programmes (via un filtre ou autre) […] on règle le volume une bonne
fois pour toutes, et comme tout le reste suit proportionnellement, on évite d'avoir à tout
modifier manuellement ». Le cœur : §4.62.

**[Volume par lots…]** — pages Presets, Kits et Morceaux, au niveau avancé (icône `levels`) ;
sa bulle commence par « Écrit sur la carte, après un aperçu ». Sur la page Morceaux (depuis
le 3 décembre 2026), deux réglages — pistes de synthé, pistes de kit — et le morceau récrit
**en place**, ses seuls volumes de piste : la seule commande de la page qui écrit dans un
morceau (`SongsPage._batch_volume` → `open_batch(self, "song", …)`). Relecture du 3 décembre :
[Appliquer] sur des morceaux pose une question, « non » par défaut, qui dit combien
(`_songs_confirmed`) ; au même cran, « tel quel » (le bas du champ, −1) laisse un rôle tel
qu'il est — le départ des deux réglages d'un morceau ; le lot et l'annulation attendent la fin
d'une synchronisation (`_syncing` : `ctx.card_work.busy`, au clic et encore à [Appliquer]) ;
une écriture ou une annulation émet `Page.cardModified` — la fenêtre rafraîchit et envoie au
Deluge (avant, rien ne partait, pour les presets et les kits non plus) ; la question
d'annulation dit la nature de ce qu'elle remet ; l'écart dit toujours son signe (« +2,0 dB »,
`_SignedSpin`).

**Le filtre, c'est la liste.** Le lot porte sur ce que la liste montre sous sa recherche et sa
catégorie, ou — proposé d'abord — sur les lignes choisies quand il y en a plusieurs.

**Le parcours** (`ui/batchrun.py`) :

```python
def store() -> Path                       # config.CONFIG_DIR / "lots", lu à chaque appel
def targets(page) -> tuple[list[str], list[str]]   # (affichés, choisis), dans l'ordre de la liste
def filter_text(page) -> str              # « recherche « bass », catégorie Bass »
def open_batch(page, kind: str, done) -> None
```

1. `page.writable_card()` — la sauvegarde de la carte refuse, et le dit ; une liste vide dit
   « La liste est vide : rien à régler. » ;
2. le **relevé** des fichiers part en tâche de fond (`batch.survey` ; un tiers de seconde pour
   912 presets) ;
3. la **fenêtre** montre le plan — c'est elle, le plan montré avant d'écrire : [Appliquer]
   vaut accord, sans seconde question ;
4. l'**écriture** (`batch.apply`) ou l'**annulation** (`batch.undo`, après une question dont
   « Non » est le bouton par défaut) part en tâche de fond **avec sa boîte de progression et
   son [Annuler]** (`modal=True`) ;
5. le bilan, dans la barre d'état : « Volume par lots : 37 fichiers récrits. [Annuler le
   dernier lot] revient en arrière. » — la commande n'est proposée que s'il y a eu écriture ;
   « Volume par lots arrêté : … » après un arrêt en chemin ; « Lot annulé : 37 fichiers
   remis. » ; « Annulation arrêtée : 12 fichiers remis. [Annuler le dernier lot] remet le
   reste. ». Les fichiers laissés sont nommés dans une boîte, avec la raison — douze au plus
   (`_NAMED`), puis « … et N autres. » ;
6. `done()` : la page relit la fiche de droite (`_on_selected`, `_on_kit_selected`) —
   l'écouter joue le nouveau volume.

**La fenêtre** (`ui/batchdialog.py`) ne lit ni n'écrit aucun fichier : on lui donne les
fichiers relevés, elle refait le plan (`batch.plan`) à chaque réglage.

```python
class BatchDialog(QDialog):
    def __init__(self, kind, shown, chosen=(), filter_text="", last=None,
                 color=GOLD, parent=None)
    scope: QComboBox                      # « Les 5 presets choisis », « Les 37 presets affichés — catégorie Bass »
    shift_mode, level_mode: QRadioButton  # [Décaler le volume], [Donner le même cran]
    shifts: dict[str, QDoubleSpinBox]     # par rôle : −12 à +12 dB, pas de 0,5
    levels: dict[str, QSpinBox]           # par rôle : 0 à 50, 25 au départ
    table: QTableWidget                   # Fichier | Avant | Après | Remarque
    summary: QLabel                       # la phrase du plan
    undo_button, close_button, apply_button
    def plan(self) -> batch.Plan
    def wants(self) -> str                # "apply", "undo" ou ""
```

* Les lignes choisies ne passent devant que s'il y en a **plusieurs** : une seule ligne
  choisie, c'est la ligne où l'on est.
* L'aperçu montre **ce qui change d'abord**, en clair ; ce qui ne change pas et ce qui est
  laissé suivent, effacés. La colonne des remarques (« bute au maximum », « volume
  automatisé : laissé », « fichier illisible : laissé ») ne paraît que s'il y en a.
* **Les colonnes des crans ont une largeur fixe, mesurée une fois le tableau rempli**
  (`resizeColumnToContents` à la fin de `_refresh`) — jamais « à la largeur du contenu »
  (`ResizeToContents`) : elles se remesuraient à chaque case écrite, et refaire l'aperçu de
  ses 912 presets prenait 34 s. Mesuré depuis : 30 ms par réglage, 38 ms pour ouvrir la
  fenêtre.
* [Appliquer] ne s'allume que s'il y a quelque chose à écrire.
* **Aucun bouton par défaut** : Entrée dans un champ valide le champ, rien de plus (le
  premier bouton d'une fenêtre Qt est sinon son bouton par défaut — c'était [Annuler le
  dernier lot]).
* [Annuler le dernier lot] ne propose que le dernier lot **de la carte ouverte** ; une
  remise qui bute dit « Annulation incomplète : … [Annuler le dernier lot] réessaie. » ; une
  erreur inattendue en plein lot est dite dans une boîte, avec ce qu'il reste à faire, et la
  page relit ce qu'elle montre (`batchrun._failed`).
* [Annuler le dernier lot] est gris sans lot ; sa bulle nomme le lot (« Lot du 28/11 à
  10h42 : 37 presets, −3 dB ») — sans date si le journal n'en a plus de lisible.
* Chaque commande s'explique par une infobulle posée dans le code (pas de bloc au registre
  d'aide) ; `aide.manquantes(fenetre, "BatchDialog")` le vérifie.
* La fenêtre sait montrer un lot de **morceaux** — deux réglages, « Pistes de synthé » et
  « Pistes de kit », le détail piste par piste sous la souris —, qu'aucune page n'ouvre.

**À savoir** : [Écouter le kit] ramène un kit trop fort sous la saturation (un garde-fou de
l'aperçu, `render.render_kit`) : un écart de volume ne s'y entend pas toujours ; sur la
machine, il s'applique (`render.kit_gain` : −3,00 dB).

Tests, en cliquant : `TestLaFenetreDesLots`, `TestLeVolumeParLots` (dont l'arrêt en chemin :
le bouton [Annuler] de la boîte de progression est cliqué pendant que le travail attend).

---

### 5.45 La console règle le Deluge (28 novembre – 2 décembre 2026)

Chantier 4, partie C (§4.63 pour le cœur). **Remplace** la part de §5.41 qui décrivait les
retours de l'ordinateur et le volet Tranche du studio.

* **La tranche** (`ConsoleStrip`) : son nom, la place, l'envoi vers la réverbération **du
  Deluge** (0 à 50, verrouillé pour une piste MIDI ou CV), le curseur de niveau, les vumètres,
  [M] et [S]. Plus de retours [Réverb.] et [Écho] à droite des pistes : la sortie seule.
* **Le volet Tranche** (`StripPane`) : la place, puis `MACHINE_KEYS` — Passe-haut, Grave, Aigu,
  Compress., Pompe, Réverb., Écho ; en avancé Fréq. grave, Fréq. aigu, Taux, Attaque, Relâche,
  Temps. Chaque bouton part de ce que le son porte (son arc aussi) ; y revenir rend `None` ;
  dessous, `machine_text` : « 20 · 266 Hz », « éteinte », « +3 · +1,9 dB », « 4 : 1 ». Une
  piste MIDI ou CV (`set_subject("computer")`) n'a que sa place, et le volet le dit ; une
  batterie sans kit verrouille la pompe, et le dit.
* **Un réglage de la machine recalcule sa piste en fond** (`_machine_set`, `_song_master_set` →
  `_mix_changed(recompute=True)`) : la boucle — ou le morceau entier qui joue en direct — ne
  s'arrête pas ; `set_busy` affiche « La piste se recalcule : le réglage s'entend dans un
  instant. » jusqu'aux pistes neuves ; au morceau entier, la lecture garde sa place
  (`_play_tracks`, `keep` ou `seek`). Le niveau, la place, la marge s'entendent à l'instant.
* **« Sur le Deluge »** (`DelugeMasterPane`), à l'étape Masteriser, sous l'équilibre : Colle
  et Taille ; en avancé les six réglages du compresseur maître, l'amortissement et la largeur
  (« Diffusion » en modèle Mutable). La colle s'entend avec la couleur [Deluge].
* **Une proposition du guide qui règle la machine** se rend une fois sur une copie du projet,
  dans le cache partagé sous `"jumeau"`, puis « Avec… » et « Tel quel » basculent sans couper
  la boucle.
* **La case [Reporter le mixage sur le Deluge]** paraît dès que la console a quelque chose à
  donner (`reportable`) ; cochée d'office ; cochée, un morceau de la carte est rebâti, et
  l'étape le dit.
* **La figure « console » du manuel** : spectre, tranche, envoi, sortie, guide — cinq repères,
  sans retours.

### 5.46 L'étape Masteriser : deux volets, l'écoute dite, l'assistant (2 décembre 2026)

Chantier 4, partie D (§4.64 pour le cœur). **Remplace** le volet de la sortie de §5.41
(`MasterPane`, ses quatre boutons ton, colle, largeur, niveau poussé — retirés de
`console.py`).

* **« À l'écoute : Deluge | Fichier »**, dans l'en-tête de la zone de l'atelier, aux étapes
  Mixer, Masteriser et Sortir : on sait toujours laquelle on entend (`_set_listen` →
  `Engine.set_listen`). À l'étape Masteriser, le volet ouvert la choisit.
* **Deux volets** — [Sur le Deluge] et [Fichier audio] — et, sur la même rangée, les écoutes de
  contrôle [Mono] et [Petit haut-parleur] (`_set_check`, pour l'oreille seule). Sous chaque
  volet, une phrase : « Ces réglages partent avec le morceau. » / « Ces réglages ne sont que
  dans le fichier exporté. »
* **Sur le Deluge** : `DelugeMasterPane` (§5.45), la crête de la sortie de la machine sur le
  morceau entier (saturée au-dessus de 0 dBFS), l'équilibre.
* **Fichier audio** — `delugeapp/ui/widgets/mastering.py` :
  * `AudioMasterPane` : d'où part la chaîne — [Deluge] (la sortie de la machine) ou [Nette] (le
    mélange) — puis six rangées (`_ModuleRow`), une par module, dans l'ordre du son ; chaque
    rangée a sa marque d'état (`paint_point_mark`, partagée avec le guide), sa ligne de
    l'assistant, ses boutons (`audio_text` : « 25 Hz », « +2,0 dB », « 1,15 ») — en avancé, les
    fréquences, les largeurs de cloche, les coupures, le plafond —, [Écouter] (sa proposition,
    sur la chaîne du projet ; un second clic rend le morceau tel quel) et [Garder] (la prendre,
    d'un geste que [Défaire] rend). Signaux `changed(clé,
    valeur)`, `pressed`, `released`, `listen(module)`, `keep(module)`.
  * `LevelTimeline` (le niveau de chaque section contre la cible), `GainReduction` (ce que
    retient chaque bande, la colle, le limiteur ; échelle 12 dB), `CorrelationMeter`.
  * `MixSpectrum.set_target(slope, slack, pivot)` : la pente visée et sa bande de tolérance sur
    le spectre ; `set_eq_curve` : la courbe de l'égaliseur. `LoudnessMeter.set_before` : « avant
    … LUFS, crête … dB ».
* **[Proposer un mastering]** et ses trois forces ([Léger], [Équilibré], [Appuyé]) :
  `mastering.propose` rend une chaîne candidate (`_set_candidate`) ; changer de force la refait
  (et la fait entendre, si on l'écoutait). [Avec] / [Tel quel] basculent de l'une à l'autre sans
  couper la boucle (`_hear_candidate`), **au même niveau** : le plus fort des deux est baissé au
  niveau de l'autre, rien n'est jamais monté (`_match_db`, lu sur la mesure ; aucun limiteur ne
  suit). Le niveau égal ne vaut que dans la comparaison (`_comparing`) : à l'étape Masteriser, à
  l'écoute « Fichier », le projet ou la copie de la proposition au moteur, et le niveau de la
  proposition mesuré avec la mesure d'aujourd'hui — un geste qui périme la mesure le retire, et
  la mesure suivante le remesure. On entend la proposition tant que le moteur joue sa copie
  (`_hearing_candidate`, `_set_preview` : l'arrêt, une autre écoute, un geste la lui retirent,
  et la barre le dit). La proposition d'un module ne pose que ses réglages
  (`_candidate_fields`, `_candidate_audio`) ; un autre morceau l'efface. [Garder] la prend,
  [Laisser] la retire.
* **Les écoutes de contrôle** ne valent qu'à l'étape Masteriser, en mode avancé : ailleurs, en
  mode simple, sur un autre morceau, elles s'éteignent (`_end_checks`). Aux étapes sans
  interrupteur (Idée, Développer, Structurer), on entend le fichier.
* **Une autre destination** jette le niveau à pousser calculé pour l'ancienne et le recalcule
  (`_forget_reach`, `_reach`) ; le module « 6. Niveau » dit le niveau calculé, comme le guide.
* **La mesure** (`_measure_song`, en fond, avec les débuts des sections) remplit l'entrée de la
  chaîne ; l'assistant (`mastering.advise`) en dit l'état de chaque module, et le guide ses sept
  points.
* **Sortir** : le plan du fichier dit ce qu'il contient (`atelier.file_contents`) — « tel que
  l'écoute « Fichier » le fait entendre » —, et qu'une proposition de l'assistant en attente
  n'y est pas (3 décembre) ; celui du morceau écrit, ce qu'il ne contient pas (le master
  audio).

## 6. Contraintes de robustesse

1. **L'application doit démarrer même sans carte SD valide** (toutes les pages affichent un
   `EmptyState` explicite).
2. Le scan d'une carte de 8 500 échantillons + 6 100 XML doit rester utilisable : progression
   affichée, annulable, < 3 minutes avec empreintes rapides.
3. Aucune exception non capturée ne doit atteindre la boucle Qt : chaque `refresh()` et chaque
   gestionnaire de signal enveloppe son corps dans `try/except` avec journalisation.
   **Et aucun résultat tardif ne doit réveiller une page éteinte** : un travail
   lancé dans un fil rend son résultat par un signal *mis en file*, qui peut
   être délivré après `AppContext.close()`. `AppContext.closed` le dit, et
   `Page.guard` s'arrête là. Sans ce rempart, le diagnostic de santé — qui
   part tout seul à l'affichage — laissait trois « Cannot operate on a
   closed database » dans le journal à chaque fermeture.
4. Toute écriture sur la carte passe par `dxml.save(..., backup=True)` si
   `settings.always_backup_before_write`.
5. Les listes de 8 500 lignes doivent utiliser `QAbstractTableModel` + `QTableView`
   (**jamais** `QTableWidget` pour ces volumes) avec tri et filtrage via `QSortFilterProxyModel`.

---

## 7. Tests (`tests/test_core.py` et ses voisins)

Le noyau se teste en six fichiers par thème, découpés de `test_core.py` (14 000 lignes) le
20 novembre 2026 : `test_core` (format, bibliothèque, audits), `test_generateurs`,
`test_ecoute`, `test_outils_audio`, `test_deluge`, `test_daw`. Les trois aides qu'ils se
partagent (`_son`, `_SortieFactice`, `lire_midi`) sont dans `tests/aides_coeur.py`, chargé par
son nom, le dossier `tests/` ajouté au chemin : `unittest discover -s tests` charge les
modules à plat, pytest en paquet.

**Bac à sable obligatoire.** Les quatre premières lignes de chaque module de
test posent `NOCTILUCA_CONFIG` sur un dossier temporaire, **avant tout
import de `delugeapp`** — qui calcule ses chemins à l'import. Elles sont
répétées dans chaque module, et non dans `tests/__init__.py` : `unittest
discover` charge les modules à plat, sans importer le paquet, et le garde-fou
posé dans le paquet ne protégeait donc rien de la commande réellement
employée. `MainWindow._settings_store` suit la même variable, pour que l'état
de fenêtre n'aille pas non plus dans le registre réel.

`TestDossierDeConfiguration.test_la_suite_n_ecrit_pas_chez_l_utilisateur`
échoue si on retire ces lignes — vérifié en les retirant.

Pourquoi tant de soin : mes propres essais ont trois fois modifié les
réglages réels de l'utilisateur, dont une fois en éteignant `confirm_writes`
et `always_backup_before_write`, les deux filets qui protègent une carte
contenant des mois de travail.

**Remplacer une méthode héritée : `mock.patch.object`.** Sauvegarder
`PlanDialog.exec` lit la méthode **héritée** de `QDialog` — le rempart de
la suite — et la réaffecter ensuite l'épingle sur `PlanDialog` : les tests
suivants qui neutralisent `QDialog.exec` ne touchent plus ce dialogue. Vu le
15 octobre 2026 sous pytest, qui suit l'ordre du fichier ; `unittest`, qui
trie les classes, le masquait. `WidgetCase._aucun_rempart_epingle` échoue
désormais dès qu'un test l'oublie, dans n'importe quel ordre.

**Éprouver un correctif en le retirant : sans `.pyc`.** Python juge un
`.pyc` à jour sur la taille et la *seconde* du source. Une mutation de même
longueur, restaurée dans la même seconde, laisse le code mutilé en cache :
lancer les essais avec `PYTHONDONTWRITEBYTECODE=1`.

`unittest` (stdlib). Doit passer sans carte SD (créer une carte factice dans un `tempfile.TemporaryDirectory`).
Couvrir : conversions fixed-point (aller-retour), réparation XML des 3 anomalies de §1.3,
lecture/écriture d'un preset (le XML réécrit doit se relire à l'identique), décodage des blobs de
notes (20 et 22 caractères), calcul du tempo, lecture/écriture WAV 16/24/32 bits,
gammes/accords, euclidien (E(3,8) = `x..x..x.`), génération de preset reproductible pour une
graine donnée, plan d'organisation en simulation qui ne touche à rien.

---

## 8. Distribution (`packaging/`, 5 novembre 2026)

Les utilisateurs reçoivent l'application toute prête, sans Python. Mode d'emploi :
`packaging/LISEZMOI.md` ; historique et mesures : REPRISE §3 octoquadragies.

| Système | Paquet | Construit par |
|---|---|---|
| Windows 10/11 x64 | installateur NSIS `Noctiluca-<v>-windows-x64-setup.exe` | `construire-windows.ps1` |
| macOS arm64 | image disque `Noctiluca-<v>-macos-arm64.dmg` (`Noctiluca.app`) | `construire-macos.sh` |
| Linux x86_64 | `Noctiluca-<v>-linux-x86_64.AppImage` et `.tar.gz` | `construire-linux.sh` |

Les trois aussi par `.github/workflows/paquets.yml` (à la demande, ou sur une étiquette `v*`).

1. **Un dossier, pas un exécutable unique** (PyInstaller *onedir*, `noctiluca.spec`, commun
   aux trois systèmes) : pas de décompression à chaque lancement, moins de soupçons des
   antivirus, bibliothèques Qt remplaçables (LGPL). Pas d'UPX.
2. **Environnement de construction neuf**, aux versions exactes de
   `packaging/requirements-construction.txt` — jamais le Python de tous les jours (PyQt5 et
   WebEngine y sont installés). Les scripts posent `NOCTILUCA_CONFIG` sur un dossier
   temporaire pendant toute la construction.
3. **Ce que la recette nomme, parce que l'analyse ne le voit pas** : chaque module du paquet,
   lu sur le disque (le catalogue anglais s'importe par son nom ; `collect_submodules`
   importerait le paquet, donc la configuration) ; `delugeapp/data/` et `delugeapp/docs/` ;
   les licences (`*.dist-info` seulement) et `AVIS-DE-TIERS.txt`, dans `_internal/licences/`.
   Ce qu'elle écarte : les traductions de Qt hors `qt_fr`/`qtbase_fr`, la PortAudio ASIO.
4. **Autovérification** (`delugeapp/autotest.py`, `Noctiluca --self-test [RAPPORT]`, absente
   de `--help`) : Qt et sa traduction française, import de chaque module, catalogue, manuel,
   tables, PortAudio, une demi-seconde de son **compilée par numba**, puis la fenêtre ouverte
   et refermée. Code 0 si tout l'essentiel est en ordre ; PortAudio absent sous Linux est un
   manque, pas un échec. Configuration dans un dossier temporaire neuf posé **avant**
   l'import de `config`, ports MIDI masqués, aucune carte cherchée, modales refusées ;
   refus net (code 1) si la configuration réelle est déjà chargée. Aucun paquet n'est
   emballé sans l'avoir passée, **lancée hors de la racine du projet** (voir 6).
5. **L'installateur Windows** (`windows/noctiluca.nsi`, NSIS 3, MUI2, compilé avec
   `/INPUTCHARSET UTF8`) : `Program Files` 64 bits pour tous, anglais ou français selon
   Windows, menu Démarrer et Bureau (option), clé de désinstallation en vue 64 bits, mise à
   jour au même endroit (ancien `_internal` retiré d'abord), refus tant que l'exécutable est
   tenu ouvert, relance **non élevée** par l'Explorateur. Le désinstallateur retire ce qui a
   été posé, fichier par fichier, sans `RMDir /r` sur le dossier d'installation, et **ne
   touche jamais** `%APPDATA%\Noctiluca`. Page de licence seulement si `LICENSE.txt` (ou
   `LICENCE.txt`, `LICENSE`, `LICENCE`) existe à la racine.
6. **numba dans un paquet** : le module n'y est connu que par un chemin relatif
   (`delugeapp\core\dsp.py`). Ce chemin n'existant pas chez l'utilisateur, numba range son
   cache dans `%LOCALAPPDATA%\numba\Cache` (`UserWideCacheLocator`, daté par l'exécutable :
   une mise à jour le renouvelle). Lancé depuis la racine du projet, il prendrait les sources
   pour les siennes et écrirait dans leur `__pycache__`.
7. **Le MIDI reste propre à Windows** (`midiport.py` sur `winmm`) : sous macOS et Linux,
   tout ce qui passe par le câble est éteint, la carte se lit par un lecteur.
8. **Licence** : PyQt6 (GPL v3) et les tables et algorithmes du firmware (GPL v3, §4.41)
   font distribuer l'ensemble sous GPL v3, sauf licence commerciale de PyQt6 **et** retrait
   de ce qui vient du firmware.
