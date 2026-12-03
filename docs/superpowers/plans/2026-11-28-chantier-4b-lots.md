# Les lots (chantier 4, partie B) — plan de réalisation

> **Pour qui exécute :** le plan se suit tâche par tâche (`superpowers:executing-plans`), dans
> cette session, sans sous-agent. Les cases `- [ ]` se cochent au fur et à mesure.

**But :** régler d'un coup le volume de tous les presets de synthé, de tous les kits, ou des
pistes d'un ensemble de morceaux — ceux que la liste montre, ou ceux qu'on y a choisis — d'un
même écart en décibels (« tout suit proportionnellement ») ou à un même cran, avec un aperçu
avant et un retour possible après.

**Architecture :** `core/batch.py` (sans Qt) sépare **lire** (`survey` : où le volume est écrit
dans chaque fichier, à l'octet près), **décider** (`plan` : pur calcul, refait à chaque
réglage) et **écrire** (`apply` : l'original copié hors de la carte, les dix caractères de la
valeur remplacés dans le texte du fichier — rien d'autre n'est récrit —, la preuve, le
journal ; `undo` : les originaux remis). `ui/batchdialog.py` montre le plan ; les pages
Presets, Kits et Morceaux lui donnent leurs lignes et lancent l'écriture en tâche de fond.

**Outils :** Python 3.13, PyQt6 ; `unittest` et `pytest` ; **aucun paquet nouveau**.

**Conception :** `docs/superpowers/specs/2026-11-28-chantier-4-finir-des-deux-cotes-design.md` (§6)

> **Corrigé à la réalisation (28 novembre).** Ce plan, comme la conception, mettait les
> morceaux dans le lot ; la règle de l'application — un morceau n'est jamais réécrit — l'a
> emporté : **deux pages** (Presets, Kits), pas trois ; `apply` refuse un lot de morceaux ;
> le relevé, le plan et la fenêtre savent toujours les montrer. Ajouté en chemin, et absent
> d'ici : `Outcome.stopped` et le [Annuler] des deux écritures ; la ligne de journal écrite
> **avant** le fichier, le journal écrit à côté puis remplacé ; une annulation qui se
> reprend ; `lots/a-remettre/`. Le contrat tel qu'il est : SPEC §4.62 et §5.44 ; chaque
> décision : le registre et `docs/superpowers/decisions/2026-11-28-chantier-4-decisions.md`.

## Contraintes de tout le plan

* Celles de la refonte et de la partie A (`2026-11-28-chantier-4a-grand-rouleau.md`,
  « Contraintes de tout le plan ») : français partout, `tr()` et catalogues, chaque commande
  expliquée et citée dans les deux manuels, des essais qui cliquent, chaque correctif retiré
  une fois, 980 × 640 à 1 920 px, chaque écran regardé en PNG, CRLF, aucun heredoc, **pas de
  commit**, un instantané par tâche (`instantane.py c4b-tN`), le registre
  (`registre4.py b LIGNES.txt`).
* **Rien n'est écrit sur sa carte ni sur sa copie de travail par mes outils.** La copie
  fantôme (`<scratchpad>/ombre`) est faite de liens physiques vers ses fichiers : écrire
  dedans, c'est écrire chez lui. Tout essai d'écriture se fait sur une **vraie copie** des
  fichiers (`shutil.copyfile`), dans le scratchpad.
* Rien sur le format sans mesure ni lecture du firmware. Mesuré (28 novembre, copie fantôme,
  `c4b_mesure_volume.py`, `c4b_mesure_formes.py`) et lu (firmware de la machine,
  `C:\Users\sebas\dfw\DelugeFirmware`) :
  * **preset de synthé** (912) : un volume, `sound/defaultParams` — attribut `volume="0x…"`
    (741 fichiers) ou élément `<volume>0x…</volume>` (171) ;
  * **kit** (44) : le volume du kit, `kit/defaultParams` (élément ; attribut dans les kits
    écrits par l'application) ; chaque rangée a le sien sous
    `kit/soundSources/sound/defaultParams` — **pas touché** ;
  * **morceau** (56) : `instrumentClip/soundParams@volume` (piste de synthé, un par clip),
    `instrumentClip/kitParams@volume` (piste de kit, un par clip), sous `sessionClips` et
    `arrangementOnlyTracks` ; `noteRows/noteRow/soundParams` (rangées), `song/songParams`
    (le morceau) et le `volume` décimal du compresseur de la réverbération — **pas
    touchés** ; un instrument sans clip écrit ses réglages dans `instruments/…/defaultParams`
    (`Sound::writeToFile`, `GlobalEffectable::writeTagsToFile` : `if (paramManager)`) — aucun
    sur sa carte, mais le lot le prend ;
  * la valeur : toujours `0x` + 8 chiffres hexadécimaux en capitales (2 945 valeurs, rangées
    de kits comprises) ; 9 valeurs de morceaux sont des **courbes** (automation) — laissées ;
    pas de BOM, pas de retour chariot ; 4 fichiers ne sont pas de l'UTF-8 valide — le lot
    travaille sur les octets ;
  * la loi (`getFinalParameterValueVolume`, la même pour `GLOBAL_VOLUME_POST_FX` d'un son et
    `UNPATCHED_VOLUME` d'un kit) : le cran va de 0 à 50, le niveau suit `(cran / 25)²` ;
  * **ce que le lot trouve, relevé par `batch.survey` sur toute la carte** (tâche 1,
    `c4b_releve_carte.py`) : 912 volumes de presets (crans 13,3 à 50 ; **103 déjà au
    cran 50**), 44 volumes de kits (22,7 à 43,4 : aucun au maximum), et dans les 56 morceaux
    150 volumes de clips de synthé et 79 de clips de kit, un seul morceau ayant un clip au
    volume automatisé. (Le premier relevé, fait sur le texte, comptait à tort les rangées
    des kits : « 117 presets et 21 kits au cran 50 », « 1 330 volumes de synthé ».)
* Suite complète : `python -m pytest tests -q -p no:cacheprovider`, sortie gardée ;
  registre : `.superpowers/sdd/2026-11-28-chantier-4b-lots/progress.md`.

## Ce que la relecture doit viser

1. **Un fichier qui change entre l'aperçu et l'écriture** (la synchronisation avec le Deluge
   en ramène une version, on l'a modifié ailleurs) : il est laissé, c'est dit, rien n'est
   écrasé — tâche 2.
2. **Des volumes qui n'en sont pas** : une rangée de kit, le volume du morceau, le `volume`
   du compresseur de la réverbération, une courbe d'automation, un texte qui n'est pas de
   l'UTF-8 — rien de cela n'est récrit — tâche 1.
3. **Annuler après coup** : le fichier a changé depuis le lot (il est laissé) ; deux lots à la
   suite, annulés l'un après l'autre (tout revient, octet pour octet) — tâche 2.
4. **Une écriture qui échoue en chemin** (carte en lecture seule, fichier verrouillé, disque
   plein) : l'original est intact, le journal ne compte que ce qui est écrit — tâche 2.
5. **Rien à faire** : aucune ligne affichée, un écart de 0 dB, des volumes déjà au maximum
   ou à zéro — [Appliquer] ne s'allume que s'il y a quelque chose à écrire — tâches 1 et 3.

---

### Tâche 1 : lire et décider — la loi, le relevé, le plan

**Fichiers :** `delugeapp/core/batch.py` (neuf) ; `tests/test_lots.py` (neuf) ;
`delugeapp/i18n/en/core_batch.py` (neuf, inscrit dans `i18n/en/__init__.py`).

**Interfaces — produit :**

```python
SHIFT_RANGE = (-12.0, 12.0)     # décibels
SHIFT_STEP = 0.5
KINDS = ("synth", "kit", "song")
ROLES = {"synth": ("synth",), "kit": ("kit",), "song": ("synth", "kit")}

def level_of(raw: int) -> float          # cran exact, 0.0 à 50.0
def raw_of(level: float) -> int          # entier 32 bits, saturé
def shifted(raw: int, db: float) -> int  # même loi que la machine ; 0 reste 0

@dataclass(frozen=True)
class Setting:                  # ce que fait le lot pour un rôle
    shift: float = 0.0          # décibels
    level: float | None = None  # un même cran (0–50) ; l'emporte sur shift
    def neutral(self) -> bool

@dataclass(frozen=True)
class Spot:                     # un volume écrit dans un fichier
    start: int                  # premier octet de la valeur
    end: int                    # après le dernier
    role: str                   # "synth" | "kit"
    owner: str                  # le nom de la piste (morceau) ; "" sinon
    raw: int

@dataclass
class Reading:                  # un fichier relevé
    rel: str
    size: int
    mtime_ns: int
    digest: str                 # sha1 des octets lus
    spots: list[Spot]
    left: list[str]             # ce qui est laissé, et pourquoi (clés N_)
    error: str = ""             # illisible : rien ne sera fait

def read_spots(data: bytes, kind: str) -> tuple[list[Spot], list[str]]
def survey(sd, kind: str, rels, progress=None, should_stop=None) -> list[Reading]

@dataclass
class Change:
    spot: Spot
    after: int
    capped: bool                # a buté au cran 50

@dataclass
class Item:
    reading: Reading
    changes: list[Change]       # ce qui sera écrit (after != raw)
    notes: list[str]            # « bute au maximum », « volume automatisé : laissé »…
    @property
    def state(self) -> str      # "change" | "same" | "left"

@dataclass
class Plan:
    kind: str
    settings: dict[str, Setting]
    items: list[Item]
    def changed(self) -> list[Item]
    def counts(self) -> dict    # {"change", "same", "left", "capped"}
    def summary(self) -> str
    def to_text(self) -> str

def plan(kind: str, readings, settings: dict[str, Setting]) -> Plan
def describe(setting: Setting) -> str    # « −3 dB », « au cran 25 »
```

* `level_of` : `(raw + 2³¹) / 2³² × 50`. `shifted` : `cran × 10^(dB / 40)`, borné à 50 ;
  un cran 0 reste 0 (un son muet ne se décale pas). −6 dB sur 40 donne 28,3 ; −12 dB divise
  le cran par deux.
* `read_spots` travaille sur les **octets** (`songinsert._elements`) : il ne retient un
  volume que dans un porteur connu, par son chemin — preset : `sound/defaultParams` ; kit :
  `kit/defaultParams` ; morceau : `…/instrumentClip/soundParams`, `…/instrumentClip/kitParams`,
  `instruments/sound/defaultParams`, `instruments/kit/defaultParams` — en attribut ou en
  élément enfant direct. Une valeur qui n'a pas la forme `0x` + 8 chiffres hexadécimaux est
  laissée : « volume automatisé : laissé » pour une courbe, « valeur illisible : laissé »
  sinon. `owner` : pour un clip, le nom de son instrument (`presetName` du clip, à défaut
  `presetSlot`).
* `survey` lit chaque fichier une fois ; un fichier absent ou illisible donne une `Reading`
  avec `error`. `progress(fait, total, nom)` et `should_stop()` comme les autres travaux.
* `plan` est pur : pour chaque volume, son rôle choisit le `Setting` ; neutre ou absent, le
  volume ne bouge pas. État d'un fichier : `left` s'il n'a aucun volume à changer **et** une
  raison (`error`, tout automatisé) ; `same` si rien ne change ; `change` sinon.
* `summary` : « 37 presets : volume −3 dB — 35 changent, 2 déjà à cette valeur » ; `to_text` :
  une ligne par fichier (`nom : 40,0 → 28,3`), pour le journal.

- [x] **Étape 1 : les essais d'abord** — `tests/test_lots.py`, classes `TestLaLoiDuVolume`
  (`test_le_cran_va_de_0_a_50`, `test_moins_six_decibels_sur_40_donne_28_3`,
  `test_douze_decibels_doublent_ou_divisent_le_cran`, `test_le_decalage_bute_a_50`,
  `test_un_volume_nul_reste_nul`, `test_un_aller_retour_revient_au_cran_pres`,
  `test_la_loi_est_celle_du_calcul_de_l_ecoute` — `render` rend un preset 3,0 dB plus bas),
  `TestLeReleve` (`test_un_preset_en_attributs`, `test_un_preset_en_elements`,
  `test_un_kit_son_volume_pas_ses_rangees`, `test_un_morceau_ses_clips_de_synthe_et_de_kit`,
  `test_un_morceau_ni_ses_rangees_ni_son_volume_ni_sa_reverberation`,
  `test_un_instrument_sans_clip`, `test_une_courbe_est_laissee`,
  `test_des_octets_qui_ne_sont_pas_de_l_utf8`, `test_un_fichier_absent_ou_vide`,
  `test_les_places_sont_celles_de_la_valeur` — `data[start:end]` vaut le texte de la
  valeur), `TestLePlan` (`test_un_decalage`, `test_un_meme_cran`,
  `test_les_pistes_de_kit_ont_leur_reglage`, `test_bute_au_maximum_est_dit`,
  `test_rien_a_changer`, `test_le_resume_compte`). Les fichiers d'essai sont des textes
  écrits dans l'essai, à la forme de ceux de la carte (attributs, éléments, morceau 3.0.4 et
  c1.3.0) — et les presets que l'application écrit elle-même.
- [x] **Étape 2 :** ils échouent (`ModuleNotFoundError`).
- [x] **Étape 3 :** écrire le module ; le catalogue anglais.
- [x] **Étape 4 :** au vert ; `test_i18n.py` au vert.
- [x] **Étape 5 : mesurer sur la carte** — `c4b_releve_carte.py` (lecture seule, sur la
  copie fantôme) : chaque preset, kit et morceau relevé ; attendu 912 / 44 / 56 fichiers sans
  erreur, 912 + 44 volumes de presets et de kits, ceux des clips de synthé et de kit dans
  les morceaux (trouvé : 150 + 79, un morceau avec un clip automatisé) ;
  le temps du relevé de chaque dossier (il décide si la fenêtre s'ouvre après une tâche de
  fond : oui dès 0,3 s).

### Tâche 2 : écrire, prouver, revenir

**Fichiers :** `delugeapp/core/batch.py` ; `tests/test_lots.py` ; `core_batch.py`.

**Interfaces — produit :**

```python
KEPT = 10                       # lots gardés

def edit(data: bytes, changes) -> bytes
def verify(original: bytes, edited: bytes, kind: str, changes) -> str   # "" : prouvé

@dataclass
class Outcome:
    written: list[str]                  # chemins récrits (ou remis)
    refused: list[tuple[str, str]]      # (chemin, raison)
    folder: Path | None = None          # le journal du lot
    def summary(self) -> str

@dataclass
class Batch:                    # un lot gardé
    folder: Path
    when: str                   # ISO, à la seconde
    kind: str
    settings: dict[str, Setting]
    files: list[dict]           # rel, avant (sha1), apres (sha1), mtime_ns
    undone: bool

def apply(sd, plan: Plan, store: Path, progress=None, should_stop=None,
          now=None) -> Outcome
def batches(store: Path) -> list[Batch]         # du plus récent au plus ancien
def last_batch(store: Path) -> Batch | None     # le plus récent qui n'est pas annulé
def undo(sd, batch: Batch, progress=None, should_stop=None) -> Outcome
```

* `edit` remplace chaque valeur par `0x%08X` : dix caractères pour dix — la taille du
  fichier ne change pas. `verify` : même longueur ; aucun octet ne diffère hors des places ;
  le relevé du texte récrit donne les mêmes places, aux valeurs voulues ; `dxml.loads` le
  lit.
* `apply`, fichier par fichier : relire ; **refuser** si son empreinte n'est plus celle du
  relevé (« a changé depuis l'aperçu ») ; copier l'original dans
  `store/<AAAAMMJJ-HHMMSS>/fichiers/<rel>` et le relire ; `edit`, `verify` ; écrire à côté
  (fichier temporaire, `os.replace`) ; relire le fichier écrit — s'il n'est pas ce qu'on
  voulait, remettre l'original. Le journal (`journal.json`) est écrit après chaque fichier :
  un arrêt en chemin laisse un lot qu'on peut annuler. Un lot sans fichier écrit ne laisse
  pas de dossier. À la fin, seuls les `KEPT` derniers lots restent.
* `store` est donné par l'appelant (`config.CONFIG_DIR / "lots"`) : le cœur ne sait pas où
  l'application range ses fichiers.
* `undo` : pour chaque fichier du lot, si son empreinte est celle d'après le lot, l'original
  revient (mêmes précautions) avec **sa date d'avant** — une copie de travail que le lot
  n'avait pas encore envoyée au Deluge n'a alors plus rien à envoyer ; sinon il est laissé
  (« a changé depuis le lot »). Le lot est marqué annulé dès qu'un fichier est remis.
* La carte en lecture seule (`sd.read_only`) : `apply` et `undo` lèvent `PermissionError`
  avant de rien toucher.

- [x] **Étape 1 : les essais** — `TestEcrireUnLot` (`test_seuls_les_octets_du_volume_changent`,
  `test_l_original_est_garde_hors_de_la_carte`, `test_le_fichier_se_relit_au_nouveau_cran`
  — par `SynthPreset`, `Kit`, `Song`, `test_un_fichier_change_depuis_l_apercu_est_laisse`,
  `test_une_ecriture_qui_echoue_laisse_l_original` — `os.replace` qui lève,
  `test_une_preuve_qui_echoue_n_ecrit_rien`, `test_la_carte_en_lecture_seule_refuse`,
  `test_un_arret_en_chemin_laisse_un_lot_annulable`, `test_rien_a_ecrire_ne_laisse_pas_de_lot`,
  `test_dix_lots_sont_gardes`), `TestAnnulerUnLot` (`test_tout_revient_octet_pour_octet`,
  `test_la_date_d_avant_revient`, `test_un_fichier_change_depuis_le_lot_est_laisse`,
  `test_deux_lots_s_annulent_l_un_apres_l_autre`, `test_un_lot_annule_ne_l_est_pas_deux_fois`),
  `TestLaCopieDeTravailLeVoit` (`test_un_lot_est_a_envoyer_puis_plus_rien_apres_l_annulation`
  — `cardsync.plan_sync` sur un manifeste d'avant).
- [x] **Étape 2 :** ils échouent.
- [x] **Étape 3 :** écrire.
- [x] **Étape 4 :** au vert.
- [x] **Étape 5 : sur une copie de sa carte** — `c4b_verifie_carte.py BAC` : copie
  (`shutil.copyfile`) les XML de SYNTHS, KITS et SONGS de la copie fantôme dans
  `BAC/c4b_carte/`, puis, pour chaque nature : −3 dB sur tout, chaque fichier comparé à son
  original (seules les places diffèrent), relu par le modèle ; cinq presets et un kit rendus
  avant et après (`render`) : −3,0 dB à 0,1 près ; l'annulation : chaque fichier a
  l'empreinte de celui de la copie fantôme. Puis +12 dB (ce qui bute est compté) et le cran
  25. La copie fantôme : empreintes inchangées avant et après.

### Tâche 3 : la fenêtre

**Fichiers :** `delugeapp/ui/batchdialog.py` (neuf) ; `delugeapp/ui/aide.py` (bloc
`"BatchDialog"`) ; `delugeapp/i18n/en/ui_batchdialog.py` (neuf) ; `tests/test_ui.py`
(`TestLaFenetreDesLots`).

**Interfaces — consomme :** tâche 1 (`plan`, `Setting`, `Reading`, `ROLES`, `SHIFT_RANGE`,
`SHIFT_STEP`, `describe`), tâche 2 (`Batch`).

**Interfaces — produit :**

```python
class BatchDialog(QDialog):
    def __init__(self, kind: str, shown: list[Reading], chosen: list[Reading] = (),
                 filter_text: str = "", last: Batch | None = None, parent=None)
    scope: QComboBox                 # « les N affichés » / « les N choisis »
    shift_mode: QRadioButton         # [Décaler le volume]
    level_mode: QRadioButton         # [Donner le même cran]
    shifts: dict[str, QDoubleSpinBox]    # par rôle, en dB
    levels: dict[str, QSpinBox]          # par rôle, 0 à 50
    table: QTableWidget              # Fichier | Avant | Après | Remarque
    summary: QLabel
    apply_button: QPushButton        # [Appliquer]
    undo_button: QPushButton         # [Annuler le dernier lot]
    close_button: QPushButton        # [Fermer]
    def plan(self) -> Plan           # le plan montré
    def wants(self) -> str           # "apply" | "undo" | "" — après exec()
```

* La portée : avec plusieurs lignes choisies, « Les 5 presets choisis » d'abord, puis « Les 37
  presets affichés — … » ; sinon la seule seconde. `filter_text` dit le filtre (« recherche
  « bass », catégorie Basse »).
* Un réglage par rôle : une ligne pour les presets ou pour les kits ; deux pour les
  morceaux (« Pistes de synthé », « Pistes de kit »). En mode décalage, le champ en dB
  (−12 à +12, pas de 0,5, 0 d'office) ; en mode cran, le champ 0–50 (25 d'office).
* L'aperçu se refait à chaque réglage : cran d'avant et d'après à une décimale (« 40,0 →
  28,3 ») — pour un morceau, l'étendue de ses pistes par rôle (« synthés 25,0–40,0 → 21,0–
  33,7 · kit 35,4 → 29,7 ») ; la remarque (« bute au maximum », « volume automatisé :
  laissé », « illisible : laissé », « inchangé »). Les fichiers qui changent d'abord.
* [Appliquer] ne s'allume que si un fichier change ; [Annuler le dernier lot] que s'il y en
  a un, et son infobulle le dit (« Lot du 28 nov. à 10 h 42 : 37 presets, −3 dB »).
* La fenêtre ne lit ni n'écrit aucun fichier.

- [x] **Étape 1 : les essais** — `test_elle_dit_sur_quoi_elle_porte`,
  `test_des_lignes_choisies_passent_devant`, `test_l_apercu_suit_le_reglage` (le champ
  rempli au clavier, la table relue), `test_le_meme_cran`, `test_un_morceau_a_deux_reglages`,
  `test_ce_qui_bute_est_dit`, `test_appliquer_attend_qu_il_y_ait_a_ecrire`,
  `test_annuler_le_dernier_lot_dit_lequel`, `test_ses_commandes_s_expliquent`,
  `test_tout_tient_dans_980_de_large` ; la fenêtre ajoutée à
  `TestChaqueCommandeSExplique._fenetres_a_part`.
- [x] **Étape 2 :** ils échouent.
- [x] **Étape 3 :** la fenêtre, ses explications, son catalogue.
- [x] **Étape 4 :** au vert ; rendue en PNG (presets, kits, morceaux ; 980 × 640 et
  1 440 × 900 ; deux langues), regardée.

### Tâche 4 : les trois pages

**Fichiers :** `delugeapp/ui/pages/synths.py`, `kits.py`, `songs.py` ; `delugeapp/ui/batchrun.py`
(neuf : le parcours commun) ; `delugeapp/ui/icons.py` (icône `levels`) ; `aide.py` ; les
catalogues ; `tests/test_ui.py` (`TestLeVolumeParLots`).

**Interfaces — produit :**

```python
# ui/batchrun.py
def targets(page) -> tuple[list[str], list[str]]   # (chemins affichés, chemins choisis)
def open_batch(page, kind: str, filter_text: str = "") -> None
```

* Chaque page gagne **[Volume par lots…]** (icône `levels`), au niveau avancé, dans sa barre
  d'actions : `page._batch_button`.
* `open_batch` : la carte doit pouvoir s'écrire (`page.writable_card()`) ; le relevé des
  lignes en tâche de fond (`page.run(batch.survey, …)`, « Lecture des volumes… ») ; la
  fenêtre ; puis, selon `wants()` : l'écriture (`batch.apply`, « Volume par lots… ») ou
  l'annulation (`batch.undo`, après une question qui dit combien de fichiers reviennent) —
  en tâche de fond ; à la fin, l'index des fichiers touchés est refait
  (`scan.index_presets` / `index_songs`), la liste et la fiche se rechargent, et la barre
  d'état dit le bilan (« Volume par lots : 35 presets récrits, 2 laissés. [Annuler le dernier
  lot] les remet. »). Des fichiers refusés : une boîte les nomme, avec la raison.
* « Affichés » : toutes les lignes du modèle filtré de la page ; « choisis » : les lignes
  sélectionnées quand il y en a plus d'une.
* Le filtre dit en clair : Presets — la recherche et la catégorie ; Kits et Morceaux — la
  recherche.

- [x] **Étape 1 : les essais** — `test_le_bouton_est_au_niveau_avance` (les trois pages),
  `test_les_presets_affiches_baissent_de_trois_decibels` (clic, fenêtre remplie, [Appliquer],
  fichiers relus), `test_la_recherche_borne_le_lot`, `test_des_lignes_choisies_bornent_le_lot`,
  `test_les_kits`, `test_les_morceaux_leurs_pistes`, `test_annuler_le_dernier_lot_remet_tout`,
  `test_la_sauvegarde_de_la_carte_refuse`, `test_la_fiche_montre_le_nouveau_volume`,
  `test_un_fichier_refuse_est_nomme`.
- [x] **Étape 2 :** ils échouent.
- [x] **Étape 3 :** le parcours, le bouton sur les trois pages, l'icône, les explications,
  les catalogues.
- [x] **Étape 4 :** au vert ; les trois pages rendues en PNG au niveau avancé, 980 et
  1 440 px, regardées (la barre d'actions des Morceaux porte huit boutons).

### Tâche 5 : le manuel

**Fichiers :** `delugeapp/docs/manuel.fr.md`, `manuel.en.md` ; `tests/test_ui.py`.

* Presets : une section « Le volume par lots » (`#volume-par-lots`) — ce que fait un lot, la
  portée, les deux réglages, l'aperçu, [Appliquer], [Annuler le dernier lot], ce qui est
  laissé ; Kits et Morceaux : un paragraphe qui y renvoie et dit ce qui leur est propre.
* « Ce qui écrit sur la carte » : la ligne du lot. « Où l'application range ses fichiers » :
  `lots/`.

- [x] **Étape 1 :** les essais du manuel disent ce qui manque — au rouge.
- [x] **Étape 2 :** écrire, dans les deux langues.
- [x] **Étape 3 :** au vert.

### Tâche 6 : regarder, mesurer, consigner

- [x] **Étape 1 :** la revue des écrans (les trois pages et la fenêtre, comparées à
  `33802ac` pour le reste).
- [x] **Étape 2 :** les mesures — le relevé et l'écriture de 912 presets, de 56 morceaux ;
  ouvrir la fenêtre sur 912 lignes ; refaire l'aperçu.
- [x] **Étape 3 :** la relecture (les cinq points ci-dessus), ses correctifs par essai rouge.
- [x] **Étape 4 :** la campagne de mutations de la partie ; la suite entière, pytest et
  unittest.
- [x] **Étape 5 :** SPEC, REPRISE, `ameliorations.md` (la demande de l'utilisateur est
  faite), README ; le document des décisions ; la mémoire.
