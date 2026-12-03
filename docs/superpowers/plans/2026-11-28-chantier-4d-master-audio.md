# Chantier 4, partie D — le master audio : plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development
> (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal :** à l'étape Masteriser, deux masterings séparés — « Sur le Deluge » (ce que la machine
porte, écrit dans le morceau) et « Fichier audio » (une chaîne de six modules guidée par un
assistant, qui n'existe que dans le fichier exporté) — et une écoute qui dit toujours lequel on
entend.

**Architecture :** `mixer.AudioMaster` porte les six modules ; le moteur les enchaîne après la
sortie du Deluge, en mode d'écoute « fichier », ou s'arrête à la sortie de la machine en mode
« deluge » ; `mixdsp` reçoit les blocs neufs (coupures à trois bandes, compresseur à trois
bandes, chaleur, grave mono, égaliseur à quatre bandes) ; `core/mastering.py` mesure l'entrée
de la chaîne et propose chaque module ; le guide juge un point du Deluge et six du fichier ; la
page montre les deux volets, l'interrupteur d'écoute, l'assistant et les écoutes de contrôle.

**Tech :** Python 3.13, NumPy, numba (`dsp._Boucle`), PyQt6 ; pas de dépendance neuve.

**Spec :** `docs/superpowers/specs/2026-11-28-chantier-4-finir-des-deux-cotes-design.md`, §8
(et §2 « Buts », §10 « Vérifier », §12 décisions 12 à 14).

## Contraintes de tout le plan

* Celles des parties A à C : français partout (docstrings, commentaires, noms d'essais ;
  identifiants ASCII), `tr()` et catalogues `i18n/en/` (`catalogue.py`), chaque commande
  expliquée (`ui/aide.py` ou infobulle) et citée dans les deux manuels, essais qui **cliquent**,
  chaque correctif retiré une fois (`mutation.py`), de 980 × 640 à 1 920 px sans barre
  horizontale, chaque écran regardé en PNG, CRLF (`fins_de_ligne.py`), aucun heredoc, **pas de
  commit**, un instantané par tâche (`instantane.py c4d-tN`), le registre
  (`registre4.py d LIGNES.txt` → `.superpowers/sdd/2026-11-28-chantier-4d-master-audio/
  progress.md`).
* Rien n'est écrit sur sa carte ni dans sa copie de travail ; la copie fantôme se lit
  seulement ; ses réglages réels ne sont jamais touchés (`NOCTILUCA_CONFIG` avant tout import).
* **Un traitement neuf se prouve** : sa réponse calculée contre sa réponse mesurée ; par blocs
  ou d'un seul tenant, le même son ; compilé ou en Python, le même son (`SansNumba`).
* **L'écoute, la mesure et l'export restent le même code** (`Engine._output`) : une chaîne qui
  ne s'entend pas comme elle s'exporte est un défaut.
* **Mesuré le 2 décembre** (copie fantôme et brouillon lus seulement ;
  `c4d_mesure_morceaux.py`, `.superpowers/sdd/c4d_mesure_morceaux.txt`) — son brouillon et ses
  55 morceaux, console au neutre, sortie du Deluge allumée :
  * **le continu** : nul pour la plupart, au-dessus de 1,5 % de l'énergie pour un morceau sur
    dix (jusqu'à 28 %) ; dans son brouillon, 12,7 % (13,0 % au fil du son, tâche 3) — chiffres
    corrigés à la tâche 3 : l'outil sommait le spectre sans le poids de Parseval, le continu y
    pesait double (il lisait 3 %, 44 % et 22,5 %) —, porté par la piste « Accords » (deux sinus
    dont la largeur d'impulsion est modulée : le firmware `v1.3.0` la fait par une
    synchronisation qui relance la phase, `dsp/oscillators/oscillator.cpp` l. 107-130 — c'est
    fidèle ; la sortie analogique de la machine le retire, un fichier WAV le garde) ;
  * **le grave en stéréo** : la part du côté sous 120 Hz dépasse 15 % pour un morceau sur dix
    (jusqu'à 49 %) ;
  * **la couleur** : ses 12 morceaux de plus de 30 s ont une pente médiane de −6,3 dB/décade
    (−9,0 à −4,4) — la cible du guide (−5, tolérance 3) tient ; les boucles courtes sont plus
    sombres (médiane −14), souvent des boucles partielles ;
  * **la dynamique** : facteur de crête médian 16 / 17 / 25 dB (grave / médium / aigu) ;
  * sa « Reference du commerce.wav » est un bruit d'essai, pas un morceau : rien à en tirer.
* La cible de couleur reste `SLOPE_TARGET = -5.0`, `SLOPE_SLACK = 3.0` (guide du chantier 2).

## Ce que la relecture doit viser

1. **Un brouillon d'avant** rouvert : son ton, sa colle, sa largeur, son niveau poussé et son
   plafond deviennent ceux de la chaîne ; le fichier exporté a le même niveau à 0,1 LU près.
2. **Le temps réel** : la chaîne entière tient dans une tranche de calcul (2 048 échantillons,
   46 ms) avec de la marge, sur sa machine ; l'export d'un morceau entier, chronométré.
3. **Ce qu'on entend et ce qui sort** : l'écoute « Deluge » est la sortie de la machine, sans
   rien de la chaîne ; l'écoute « Fichier » est l'export ; le morceau écrit ne porte rien du
   master audio, le fichier ne porte que le master audio en plus de la sortie choisie.
4. **Avant / après à niveau égal** : « avant » n'est jamais plus fort qu'« après » de plus de
   0,5 LU ; une écoute de contrôle (mono, petit haut-parleur) ne passe jamais dans un export.
5. **L'assistant devant l'inattendu** : silence, boucle de deux secondes, morceau mono,
   référence absente ou illisible — rien ne plante, chaque proposition reste dans ses bornes
   (égaliseur ±6 dB, largeur 0,5 à 1,5, niveau poussé dans `DRIVE_MIN … DRIVE_MAX`).

---

### Tâche 1 : les blocs de traitement

**Fichiers :** `delugeapp/core/mixdsp.py` ; `tests/test_mixdsp.py`.

**Produit :**

```python
def eq4(low_db, lowmid_db, highmid_db, high_db, low_hz=200.0, lowmid_hz=500.0,
        highmid_hz=2500.0, high_hz=5000.0, lowmid_q=0.7, highmid_q=0.7) -> np.ndarray  # (4, 5)
def crossover_state() -> np.ndarray
def split3(x, low_hz, high_hz, state) -> tuple[np.ndarray, np.ndarray, np.ndarray]
    # Linkwitz-Riley 24 dB/oct ; le grave passe par le passe-tout de la seconde coupure :
    # la somme des trois bandes a un module plat
def band_settings(amount: float, ref_db: float) -> tuple[float, float, float]
    # (seuil, taux, rattrapage) : seuil ref − 3 − 9·a, taux 1 + 2·a, rattrapage la moitié de
    # ce que la courbe retire au niveau de référence ; à 0, rien
def warmth_block(x, amount: float) -> np.ndarray          # sans état ; à 0 : x tel quel
def mono_bass_state() -> np.ndarray
def mono_bass_block(x, below_hz: float, state) -> np.ndarray   # le côté passe-haut 24 dB/oct
def clean_state() -> np.ndarray
def clean_block(x, hpf_hz: float, state) -> np.ndarray   # passe-haut 24 dB/oct ; 0 : rien
```

`warmth_block` : `y = x + a·(tanh(k·x)/k − x)`, `k = 1 + 3·a` — à petit signal, `y ≈ x`.

- [x] **Étape 1 : les essais, qui échouent** — `TestLeNettoyage` : sous 20 Hz −24 dB à 30 Hz
  de coupure ; le continu retiré (un décalage de 0,2 sort sous 1e-4 après une seconde) ;
  `hpf_hz=0` rend `x` à l'identique ; le grave mono : sous la coupure, gauche = droite à 1 %
  près, au-dessus d'une octave le côté passe à 0,5 dB près. `TestLesTroisBandes` : la somme des
  bandes plate à 0,1 dB de 30 Hz à 16 kHz ; chaque bande −6 dB à sa coupure. `TestLaChaleur` :
  à −30 dBFS, gain à 0,1 dB près ; à 0 dBFS et `a = 1`, la crête baisse et l'harmonique 3
  monte au-dessus de −40 dB ; à 0, l'identité. `TestLEgaliseurDuMaster` : `eq4` mesuré contre
  `response_db` à 0,1 dB (la méthode de `TestLEgaliseur`) ; au neutre, quatre `IDENTITY`.
  Pour chaque bloc : par blocs ou d'un seul tenant, le même son ; compilé ou en Python, le même.
- [x] **Étape 2 :** les voir échouer.
- [x] **Étape 3 :** les blocs (boucles `_Boucle` pour les filtres, `filter_block` réutilisé).
- [x] **Étape 4 :** les voir passer ; `tests/test_mixdsp.py` entier.
- [x] **Étape 5 :** mutations (`mutations_c4d_t1.py`), registre, instantané.

### Tâche 2 : le master audio dans le moteur

**Fichiers :** `delugeapp/core/mixer.py`, `delugeapp/core/atelier.py` (brouillons) ;
`tests/test_mixer.py`, `tests/test_tranche.py` (brouillons d'avant), et les essais qui
réglaient `master.tone/glue/width/drive/ceiling`.

**Produit :**

```python
@dataclass class AudioMaster(_OnlyFields):
    clean_hpf: float = 0.0;  mono_below: float = 0.0                    # Hz ; 0 : éteint
    eq_low = eq_lowmid = eq_highmid = eq_high = 0.0                    # dB, ±12
    eq_low_hz = 200.0; eq_lowmid_hz = 500.0; eq_highmid_hz = 2500.0; eq_high_hz = 5000.0
    eq_lowmid_q = 0.7; eq_highmid_q = 0.7
    dyn_low = dyn_mid = dyn_high = 0.0; dyn_x1 = 200.0; dyn_x2 = 2500.0  # 0 à 1 ; Hz
    glue: float = 0.0; warmth: float = 0.0; width: float = 1.0
    drive: float = 0.0; ceiling: float = -1.0
    def neutral(self) -> bool
MODULES: dict[str, tuple[str, ...]]   # "clean", "eq", "dyn", "warmth", "width", "level" → champs
@dataclass class Master(_OnlyFields): gain, machine, target, reference, deluge,
                                      audio: AudioMaster        # tone, glue, width, drive, ceiling partent
class Engine: set_listen(mode: str)   # "deluge" | "fichier"
              set_check(mode: str | None)   # None | "mono" | "phone" — l'écoute seule
              set_match(db: float)          # le gain d'« avant », à niveau égal
```

Ordre dans `_output`, mode « fichier » : marge → sortie du Deluge (si `machine`) → nettoyer →
égaliser → dynamique (trois bandes, puis la colle) → chaleur → largeur → limiteur → contrôle
→ rattrapage. Mode « deluge » : marge → sortie du Deluge, toujours → rien d'autre (la
conversion de la machine écrête à la pleine échelle). `bounce`, `measure_song`, `master_song`,
`reach_target` : toujours « fichier », jamais de contrôle ni de rattrapage. Les coefficients
qui changent fondent sur une tranche (comme la bascule d'aujourd'hui). La référence de chaque
bande se calcule une fois par chargement (comme `_mix_ref`).

Brouillons : `atelier._convert_master(master)` — lu dans `master.__dict__` : `tone` *t* →
`eq_low = −3·t` à 250 Hz, `eq_high = +3·t` à 4 kHz (la bascule d'avant, exactement) ;
`glue`, `width`, `drive`, `ceiling` passent dans `audio`.

- [x] **Étape 1 : les essais** — `TestLeMasterAudio` : au neutre, le mode « fichier » rend ce
  que rendait le moteur au neutre (à l'échantillon) ; chaque module allumé seul change le son
  comme son bloc ; le mode « deluge » est `dsp.output_stage` du mélange, sans limiteur, même
  avec une chaîne réglée ; `set_check("mono")` rend gauche = droite et ne change pas `bounce` ;
  `set_match(-3)` baisse de 3 dB ; un changement d'égaliseur ne fait pas de clic. `TestUnBrouillonDAvant`
  (test_tranche) : un `Master` d'avant avec `tone=0.5, glue=0.3, width=1.2, drive=4, ceiling=-2`
  se relit converti, et son export a le même niveau intégré à 0,1 LU près.
- [x] **Étapes 2 à 5** : rouge, code, vert (`test_mixer`, `test_tranche`, `test_mixguide`,
  `test_atelier` — les essais qui posaient `master.tone` lèvent grâce au garde : les porter),
  mutations, registre, instantané.

### Tâche 3 : ce que la chaîne mesure

**Fichiers :** `delugeapp/core/mixer.py` (`SongMeasure`, `_song_pass`) ; `tests/test_mixer.py`.

**Produit :** `SongMeasure.input: InputMeasure | None` — mesurée à l'entrée de la chaîne (après
la sortie du Deluge) — et les champs d'aujourd'hui, à la sortie :

```python
@dataclass class InputMeasure:
    dc: float          # part de l'énergie sous 5 Hz, %
    infra: float       # 5 à 30 Hz, %
    low_side: float    # part du côté sous 120 Hz, %
    side: float        # part du côté au-dessus de 120 Hz, %
    corr: float        # corrélation gauche-droite
    bands: tuple[float, float, float]   # niveau fort de chaque bande (dB)
    ranges: tuple[float, float, float]  # plage sur 400 ms, 95ᵉ − 10ᵉ centile (dB)
    spectrum: tuple    # comme SongMeasure.spectrum
    integrated: float; true_peak: float; machine_peak: float
    sections: tuple[float, ...]   # niveau court moyen de chaque section (si donné)
```

Mesurée au fil du son (accumulateurs, filtres) ; les parts par filtres sont vérifiées contre la
transformée de Fourier de `c4d_mesure_morceaux.py` (à 1 point de pour-cent près sur des
signaux d'essai). `measure_song(…, sections=None)` reçoit les trames de début des sections.

- [x] **Étapes 1 à 5** : `test_le_continu_et_l_infra_grave`, `test_le_grave_stereo`,
  `test_les_trois_bandes_et_leur_plage`, `test_le_niveau_par_section`,
  `test_la_mesure_d_entree_ne_depend_pas_de_la_chaine` (une chaîne réglée ne change pas
  `input`) ; rouge, code, vert, mutations, registre, instantané.

### Tâche 4 : l'assistant

**Fichiers :** `delugeapp/core/mastering.py` (neuf), `i18n/en/core_mastering.py` ;
`tests/test_mastering.py` (neuf).

**Produit :**

```python
STRENGTHS = ("leger", "equilibre", "appuye")
@dataclass class ModuleAdvice: module: str; state: str  # "ok" | "voir" | "attente"
                               measured: str; proposal: dict[str, float]; why: str
def advise(measure: SongMeasure, master: Master, reference=None,
           drive: float | None = None) -> dict[str, ModuleAdvice]   # une par module
def propose(measure, master, strength="equilibre", reference=None,
            drive=None) -> AudioMaster
```

Règles (seuils en constantes nommées, calés sur la mesure du 2 décembre) : **nettoyer** —
continu + infra > 1 % → `clean_hpf = 25` ; côté sous 120 Hz > 10 % → `mono_below = 120` ;
**égaliser** — l'écart de pente à la cible (ou à la référence) au-delà de la tolérance :
les deux plateaux choisis par recherche sur `response_db` pour ramener la pente, bornés ±4 dB
(±6 en « appuyé ») ; un tiers d'octave entre 200 et 500 Hz à plus de 3 dB au-dessus de la droite
→ la cloche du bas-médium le retire à moitié ; **dynamique** — la plage d'une bande au-delà de
celle des autres de 6 dB → son bouton ; la colle selon la force (0 / 0,2 / 0,4) ;
**chaleur** — seulement « appuyé » (0,25) ; **largeur** — côté au-dessus de 120 Hz < 4 % →
1,15 ; corrélation < 0,3 → 0,9 ; **niveau** — `reach_target` (ou `drive` donné), plafond −1.
Les trois forces mettent à l'échelle (×0,5, ×1, ×1,5) dans les bornes.

- [x] **Étapes 1 à 5** : `test_un_morceau_equilibre_reste_au_neutre`,
  `test_un_grave_stereo_se_met_en_mono`, `test_le_continu_appelle_le_passe_haut`,
  `test_une_couleur_sombre_s_eclaircit_dans_la_tolerance` (la pente après, calculée par
  `response_db`, revient dans ±3), `test_les_forces_s_ordonnent`,
  `test_l_inattendu` (silence, deux secondes, mono, référence absente) ; rouge, code, vert,
  mutations, registre, instantané.

### Tâche 5 : le guide — un point du Deluge, six du fichier

**Fichiers :** `delugeapp/core/guide/mixing.py` (points du mastering),
`delugeapp/core/guide/advice.py` (ruban), catalogues ; `tests/test_mixguide.py`.

**Produit :** `MASTER_POINTS = ("sortie", "grave", "couleur", "dynamique", "largeur",
"niveau", "cretes")` ; `master_points(project, song, reference, memory, drive)` lit
`mastering.advise` pour les six points du fichier (même mesure, même proposition) ; « la
sortie » juge la sortie du Deluge (`input.machine_peak` > 0 dBFS : elle sature ; la crête du
mélange sous −18 dBFS : trop de marge) et propose la marge. Le ruban : « Deluge prêt ·
fichier −14,1 LUFS », « Deluge à voir · fichier 2 points à voir », « à mesurer ».

- [x] **Étapes 1 à 5** : `TestLesTroisPointsDuMastering` devient `TestLesPointsDuMastering`
  (les essais de la couleur, du niveau et des crêtes portés sur `AudioMaster`), plus
  `test_la_sortie_du_deluge_sature`, `test_le_grave_du_fichier`, `test_la_dynamique`,
  `test_la_largeur`, `test_le_ruban_dit_les_deux` ; rouge, code, vert, mutations, registre,
  instantané.

### Tâche 6 : ce qu'on voit

**Fichiers :** `delugeapp/ui/widgets/console.py` (ou `ui/widgets/mastering.py` s'il dépasse),
catalogues ; `tests/test_ui.py`.

**Produit :** `AudioMasterPane` — six modules en rangées, dans l'ordre : leur titre, leur
coche (réglé / à voir / en attente), une ligne « mesuré · proposé », leurs boutons (simple :
un ou deux par module ; avancé : fréquences, largeurs, coupures, plafond) — signaux
`changed(key, value)`, `pressed`, `released`, `listen(module)`, `keep(module)` ;
`MixSpectrum` reçoit la cible de couleur (la droite de pente −5, ou la référence) et sa
tolérance en bande grisée, et la courbe de l'égaliseur du master par-dessus
(`response_db(eq4(…))`) ;
`LevelTimeline` (le niveau court de chaque section contre la cible et sa tolérance) ;
`GainReduction` (trois bandes, la colle, le limiteur) ; la corrélation ; les chiffres d'avant
et d'après côte à côte dans `LoudnessMeter`.

- [x] **Étapes 1 à 5** : essais qui cliquent (chaque bouton règle son champ, un double-clic
  le remet au neutre, la coche suit l'état, l'avancé montre les fréquences) ; rendus PNG à
  980, 1 440 et 1 920 px, deux langues ; mutations, registre, instantané.

### Tâche 7 : l'étape Masteriser — deux volets, l'écoute, l'assistant

**Fichiers :** `delugeapp/ui/pages/atelier.py`, catalogues ; `tests/test_ui.py`.

**Produit :**

* deux onglets « Sur le Deluge » (« Ces réglages partent avec le morceau. ») et « Fichier
  audio » (« Ces réglages ne sont que dans le fichier exporté. ») ; l'onglet choisi règle
  l'écoute ;
* l'interrupteur « Écoute : Deluge | Fichier », aux étapes Mixer, Masteriser et Sortir — le
  même état ; il se dit dans la barre d'état quand il change ;
* `MIX_GESTURES` : une clé par champ d'`AudioMaster` (« audio_… »), un geste à défaire ;
* [Proposer un mastering] (léger, équilibré, appuyé) : la chaîne proposée s'écoute (« Avec »
  / « Tel quel ») avant de se garder ; [Défaire] la rend ;
* l'écoute avant/après **à niveau égal** : le niveau intégré des deux versions de la boucle
  (ou du morceau) se mesure, et « avant » reçoit l'écart (`Engine.set_match`) ;
* [Mono] et [Petit haut-parleur] (mode avancé), qui ne touchent que l'écoute ;
* la mesure du morceau donne l'entrée (pour l'assistant) et la sortie (pour les chiffres).

- [x] **Étapes 1 à 5** : essais qui cliquent — l'onglet change l'écoute, l'interrupteur
  aussi et se voit aux trois étapes ; proposer puis écouter puis garder puis défaire ; le
  niveau égal ; mono et petit haut-parleur n'entrent pas dans l'export ; un brouillon d'avant
  rouvert montre sa chaîne convertie ; mesures à sa taille (le temps d'une tranche de la
  chaîne entière, en direct) ; rendus ; mutations, registre, instantané.

### Tâche 8 : sortir — chaque plan dit ce qu'il contient

**Fichiers :** `delugeapp/core/atelier.py` (`export_master`, plans), `ui/pages/atelier.py`
(plans), catalogues ; `tests/test_atelier.py`, `tests/test_ui.py`.

- [x] **Étapes 1 à 5** : le plan du fichier : « Contient : le mixage, la sortie du Deluge
  (ou le mélange net), le master audio — nettoyer, égaliser… (les modules réglés). » ; le plan
  du morceau écrit : « Contient : le mixage et le master du Deluge. Ne contient pas : le master
  audio. » ; l'export est l'écoute « fichier » à l'échantillon (`bounce` contre le fichier
  relu) ; rouge, code, vert, mutations, registre, instantané.

### Tâche 9 : le banc

**Fichiers :** `.superpowers/outils/c4d_banc_master.py` (neuf).

- [x] **Étape 1 :** les 66 morceaux composés du banc et ses morceaux de plus de 30 s : la
  proposition « équilibrée » ne dégrade pas un morceau déjà dans ses tolérances (pente,
  grave, niveau) et ramène les autres dedans ; chiffres consignés.
- [x] **Étape 2 :** son brouillon mené du neutre au fichier par les seules propositions de
  l'assistant et du guide ; chiffres consignés (registre, REPRISE).
- [x] **Étape 3 :** ce que le banc montre de travers se corrige, essai rouge d'abord.

### Tâche 10 : le manuel et les explications

**Fichiers :** `delugeapp/docs/manuel.fr.md`, `manuel.en.md`, `ui/aide.py`, `README.md`,
catalogues ; une figure « chaîne » (`ui/manuel_dessins.py`) si le texte ne suffit pas.

- [x] L'étape Masteriser récrite (deux volets, la chaîne, l'assistant, les écoutes, le niveau
  égal) ; l'interrupteur d'écoute aux étapes Mixer et Sortir ; les plans de Sortir ; l'aide de
  chaque commande neuve ; les essais du manuel.

### Tâche 11 : regarder, mesurer, consigner

- [x] **Étape 1 :** les mesures à sa taille (une tranche de la chaîne en direct, l'export d'un
  morceau entier, la mesure d'entrée) — avant la relecture.
- [x] **Étape 2 :** la revue des écrans contre l'état de clôture de la partie C (machine au
  repos).
- [x] **Étape 3 :** la relecture par un agent neuf (les cinq points ci-dessus), ses
  correctifs par essai rouge.
- [x] **Étape 4 :** la campagne de mutations de la partie ; les mutations périmées
  (`mutations_perimees.py`, agent `mutations`) ; la suite entière, pytest et unittest.
- [x] **Étape 5 :** SPEC, REPRISE, `ameliorations.md`, README ; le document des décisions ;
  la mémoire.
