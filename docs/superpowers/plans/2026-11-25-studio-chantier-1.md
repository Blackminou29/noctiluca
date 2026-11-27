# Le studio et son guide (chantier 1) — plan de réalisation

> **Pour qui exécute :** le plan se suit tâche par tâche (`superpowers:executing-plans`), dans
> cette session, sans sous-agent. Les cases `- [ ]` se cochent au fur et à mesure.

**But :** ouvrir une boucle du Deluge dans un écran à trois zones, la développer et la
structurer avec un guide qui lit le morceau, et la renvoyer au Deluge en nouvelle version.

**Architecture :** le cœur d'abord, sans Qt — les sons du morceau gardés, trois écritures, le
paquet `core/guide/` — puis l'écran : la page Atelier transformée en place, ses commandes
gardant leurs noms, autour de widgets neufs dessinés au `QPainter`.

**Outils :** Python 3.13, PyQt6, numpy ; `unittest` et `pytest` ; aucun paquet nouveau.

**Conception :** `docs/superpowers/specs/2026-11-25-studio-accompagne-design.md`

## Contraintes de tout le plan

* Français partout : docstrings, commentaires, noms de tests ; identifiants en ASCII.
* Tout texte visible passe par `tr()` / `N_()` ; sa traduction va dans `delugeapp/i18n/en/`.
* Toute commande neuve : une explication dans `ui/aide.py`, une citation sous son libellé
  exact dans `delugeapp/docs/manuel.fr.md` **et** `manuel.en.md`.
* Un test d'interface **clique** ; chaque correctif est retiré une fois pour voir son test
  échouer (`PYTHONDONTWRITEBYTECODE=1`).
* Aucune écriture sur la carte sans plan montré ; toute sortie est un fichier nouveau.
* Rien sur le format du Deluge sans mesure sur la carte (copie fantôme, empreintes avant et
  après).
* Fichiers de travail en CRLF ; aucun correctif par heredoc : outil d'écriture ou d'édition.
* De 980 × 640 à 1 920 px sans barre horizontale ; chaque écran regardé en PNG.
* **Pas de commit** : ils se font à la demande de l'utilisateur. À la fin de chaque tâche,
  un instantané (`git diff` et fichiers neufs) est rangé dans le scratchpad de la session.
* Suite complète : `python -m pytest tests -q -x` ; un module : `python -m pytest
  tests/test_guide.py -q`.

## Ce que la relecture doit viser

1. **Un brouillon d'avant la refonte** (son `ATELIER DOWNTEMPO`, étape « Clips ») : il se
   rouvre, à l'étape Développer, volet Notes — test en tâche 13.
2. **Un morceau du Deluge sans synthé ni kit** (pistes MIDI ou CV seules), ou dont un
   instrument n'a aucun clip : il s'ouvre, s'écoute avec un son du style, s'écrit — tâche 1.
3. **Un clip vide, ou d'une demi-mesure** (SONG047 en a un) : le guide et la grille ne
   divisent pas par zéro ; la miniature se trace — tâches 5 et 11.
4. **Un morceau où le guide n'a rien à dire** : il le dit (« Rien n'accroche »), et propose
   la suite — tâche 14.
5. **Une fenêtre de 980 × 640, guide ouvert** : rien ne sort de l'écran — tâche 17.

---

## A. Le cœur

### Tâche 1 — Un morceau du Deluge garde ses sons

**Fichiers :** `delugeapp/core/atelier.py` (`from_song`, `listen_sounds`, `AtelierTrack`),
`tests/test_atelier.py`.

**Produit :**
* `AtelierTrack.source: str = ""` — le `<sound>` ou le `<kit>` du morceau, réglages du
  premier clip réunis, en texte XML (`daw.clip_sound` en donne la recette) ;
  `AtelierTrack.source_firmware: str = ""`.
* `from_song(song, sd=None)` : `track.preset` (`SynthPreset` bâti sur `Sound.from_xml`) ou
  `track.kit` (`Kit.from_xml`) viennent **du morceau** ; le preset de la carte n'est plus lu.
  Nom d'un son sans nom : `tr("Piste %d")`.
* `load_draft` : les champs neufs prennent leur défaut.

- [x] Tests (classe `TestUnMorceauGardeSesSons`) : un morceau dont le synthé n'a pas de nom
  et dont le preset homonyme de la carte diffère → `listen_sounds` rend le son **du
  morceau** (sa forme d'onde, pas celle de la carte) ; un kit du morceau garde ses rangées ;
  un morceau sans instrument sonore s'ouvre ; un brouillon d'ancien format se relit.
- [x] Les voir échouer, écrire, les voir passer ; suite `test_atelier.py` au vert.
- [x] Mesure sur la carte (script du scratchpad) : pour les 56 morceaux, `from_song` ne lève
  rien, et le rendu d'une section par l'atelier égale à 0,5 dB près celui de `daw.render_mix`.

### Tâche 2 — Récrire un morceau avec ses sons

**Fichiers :** `core/atelier.py` (`to_song_spec`), `tests/test_atelier.py`.

**Produit :** dans `to_song_spec`, une piste dont le son n'a pas été changé depuis
l'ouverture passe son XML d'origine à `songwriter.synth_track(élément, nom,
version=track.source_firmware, sd=sd, arp=None)` ou `kit_track(…)` ; un son remplacé ou
retouché passe par le modèle, comme aujourd'hui. `AtelierTrack.source_kept() -> bool`.
Le résumé du plan dit, par piste, « son du morceau » ou « son neuf ».

- [x] Tests : un morceau 3.0.4 ouvert puis récrit garde `osc1`, le mode et la transposition
  de son synthé ; l'arpégiateur d'origine reste ; `Song.load` du résultat rend les mêmes
  notes ; l'original est intact à l'octet.
- [x] Mesure : les 40 morceaux 3.0.4 de la carte, récrits sur une carte jetable, rendus par
  `daw.render_mix` — écart de niveau et corrélation contre l'original, consignés.

### Tâche 3 — Retoucher un morceau dans une copie

**Fichiers :** créer `delugeapp/core/songpatch.py` ; `tests/test_atelier.py`.

**Produit :**
```python
@dataclass
class Patch:
    rel: str            # le morceau d'origine
    data: bytes         # ses octets, lus une fois
    notes: dict         # index du clip de session -> {y ou drumIndex: [Note]}
    key: tuple | None   # (rootNote, modeNotes) à régler, ou None
    lines: list[str]    # le plan, en clair

def plan(sd, project) -> Patch          # ValueError si rien n'est retouché
def write(sd, patch, name: str = "", apply: bool = False) -> songwriter.SongWrite
```
La copie reprend le texte d'origine et n'y remplace que : l'attribut de notes des rangées
touchées (dans le format du morceau : `NOTE_BLOBS`), les rangées ajoutées ou vidées,
`rootNote` et `<modeNotes>`. Le nom du fichier neuf suit `free_song_name`.

- [x] Tests : une note déplacée d'un demi-ton dans un morceau 3.0.4 et dans un c1.3 → le
  fichier neuf diffère de l'original sur les seules lignes de ces rangées ; `Song.load` voit
  la note à sa nouvelle hauteur ; régler la gamme ne touche aucune note ; l'original garde
  son empreinte ; sans `apply`, rien n'est écrit.
- [x] Mesure : chacun des 56 morceaux, « retouché » sans rien changer, sort identique à
  l'octet.

### Tâche 4 — Savoir ce qui a changé, choisir l'écriture

**Fichiers :** `core/atelier.py`, `tests/test_atelier.py`.

**Produit :** `AtelierClip.origin: str` garde son sens ; `AtelierClip.imprint: str = ""`
(empreinte des notes à l'ouverture) ; `clip_touched(clip) -> bool` ;
`writing_mode(project) -> str` parmi `"new"` (pas de morceau d'origine), `"complete"`,
`"patch"`, `"rewrite"`, selon la table de la conception §6.3 ; `_own_clip` et
`_editable_clip` n'écartent plus un clip existant.

- [x] Tests : les quatre modes, chacun par le geste qui y mène ; défaire une retouche rend
  `"complete"`.

### Tâche 5 — Le guide lit le morceau

**Fichiers :** créer `delugeapp/core/guide/__init__.py`, `reading.py` ;
`tests/test_guide.py`, `tests/aides_guide.py` (fabriques de projets d'essai).

**Produit :**
```python
@dataclass
class Key:      root: int; scale: str; confidence: float; second: tuple | None
@dataclass
class Motif:    kind: str   # "periode" | "transposition" | "miroir" | "ostinato"
                period: float; shift: int; count: int; notes: frozenset
@dataclass
class Reading:  key: Key; declared_fits: bool; chords: list; roles: dict[int, str]
                motifs: dict[tuple, list[Motif]]; played: dict[tuple, float]
def read(project) -> Reading
```
Le ton : score de chaque (tonique, gamme) = poids des notes dans la gamme − 2 × poids hors
gamme + prime à la tonique (note la plus grave et la plus tenue) ; gammes candidates :
majeur, mineur, dorien, phrygien, mixolydien, lydien, mineur harmonique, les deux
pentatoniques. À score égal, la gamme enregistrée l'emporte.

- [x] Tests : les quatre cas « à la manière de sa carte » (fabriques transposées) — ton de
  mi♭ mineur lu sous une gamme enregistrée de do majeur ; figure de cinq notes transposée
  d'un ton, comptée trois fois ; arpège en miroir ; seize notes d'ostinato = un motif ; un
  clip joué à la main a `played > 0,3`, un clip calé `0`.

### Tâche 6 — Relever et juger

**Fichiers :** créer `core/guide/findings.py`, `verdict.py` ; `tests/test_guide.py`.

**Produit :**
```python
ERROR, LISTEN, MEANT, SETTING = "erreur", "ecouter", "voulu", "reglage"
@dataclass
class Finding:
    ident: str; kind: str; verdict: str; confidence: float
    title: str; text: str; reasons: list[str]; technique: str
    uid: int | None; clip: str; notes: list[tuple]   # (hauteur ou rangée, pas)
    other: int | None                                # l'autre piste, en fantôme
    fixes: list                                      # voir tâche 7
def find(project, reading, memory=None) -> list[Finding]
```
Détecteurs et preuves : table de la conception §6.4. `ident` = empreinte stable du genre,
de la piste, du clip et des hauteurs — elle survit à une retouche ailleurs.

- [x] Tests, un par ligne de la table : chaque détecteur, son cas « erreur » et son cas
  « choix ».
- [x] Le banc (classe `TestLaCompetenceDuGuide`) : les morceaux composés par l'application
  dans ses 22 genres, 3 graines chacun → **aucune** `ERROR` ; erreurs injectées (demi-ton
  isolé sur un temps fort, note de 1/16 de pas collée à une voisine, double déclenchement) →
  retrouvées à **90 %** au moins ; procédés injectés → `MEANT`.
- [x] Banc local (sauté sans `SDCARD Deluge`) : SONG047 → un `LISTEN` basse/arpège ; SONG050
  → un `SETTING` et aucune note signalée ; SONG038 → `MEANT`, technique « figure transposée ».

### Tâche 7 — Corriger sur une copie

**Fichiers :** créer `core/guide/fixes.py` ; `tests/test_guide.py`.

**Produit :**
```python
@dataclass
class Fix:  key: str; label: str; opinion: bool   # celle que le guide préfère
            apply: Callable[[Project], None]
def preview(project, finding, fix_key) -> Project    # une copie corrigée
def apply(project, finding, fix_key) -> None         # le projet lui-même
def listen_span(project, finding) -> tuple[int, int] # section et mesures à faire entendre
```
- [x] Tests : `preview` ne touche pas le projet ; après `apply`, `find` ne rend plus ce
  constat ; « régler la gamme » change `style.root`/`style.scale` et aucune note.

### Tâche 8 — Proposer la suite

**Fichiers :** créer `core/guide/advice.py` ; `tests/test_guide.py`.

**Produit :**
```python
@dataclass
class Advice:  ident: str; stage: int; title: str; text: str; why: str
               options: list[Fix]        # trois au plus, à écouter
def advise(project, reading, stage: int) -> list[Advice]
def stage_status(project, reading, findings) -> list[tuple[str, bool]]  # ligne et « fait »
```
Développer : partie absente (accords lus → `accomp`), variations manquantes
(`variation`), suite de quatre accords. Structurer : `default_sections`, sections de
longueur impaire, tout joue partout.

- [x] Tests : un morceau sans basse reçoit trois basses dans le ton lu, toutes différentes ;
  une boucle d'une section reçoit la structure de son genre ; un morceau complet ne reçoit
  rien à Développer.

### Tâche 9 — Apprendre, et tout réunir

**Fichiers :** créer `core/guide/memory.py` ; `core/guide/__init__.py` ;
`delugeapp/config.py` (`GUIDE_PATH`) ; `core/atelier.py` (`Project.guide_ok: set`) ;
`tests/test_guide.py`.

**Produit :**
```python
class Memory:  def __init__(self, path); accept(finding); weight(kind) -> float; save()
@dataclass
class Bilan:   reading: Reading; findings: list[Finding]; advice: list[Advice]
               status: list[tuple[str, bool]]
def analyse(project, stage: int = 1, memory: Memory | None = None) -> Bilan
```
- [x] Tests : un constat accepté ne revient pas pour ce projet ; cinq acceptations d'un même
  procédé divisent par deux la confiance de son détecteur ; le fichier se relit ; un fichier
  abîmé repart de zéro sans lever.
- [x] `analyse` sur son brouillon réel (copie) : moins de 50 ms, chronométré.

---

## B. L'écran

### Tâche 10 — Les widgets du studio

**Fichiers :** créer `delugeapp/ui/widgets/studio.py` ; `ui/theme.py` (tons de surface,
couleurs des verdicts et des étapes) ; `ui/icons.py` si une icône manque ; `tests/test_ui.py`.

**Produit :** `Zone(title, color)` (`body()`, `header()`), `StageRibbon(stages)`
(`stageClicked(int)`, `set_current`, `set_status(i, texte, fait)`, `buttons`),
`SongBar` (lecture, arrêt, boucle, résumé, défaire, refaire, menu), `VerdictChip`,
`GuidePanel` (`set_bilan`, signaux `listenRequested(str, str)`, `applyRequested(str, str)`,
`meantRequested(str)`, `selected(str)`, `adviceRequested(str, str)`, `nextRequested()`),
`MixStrip(uid, name, color)` (`levelChanged`, `muteToggled`, `soloToggled`).

- [x] Tests de widgets, en cliquant ; rendu PNG de chacun, regardé.

### Tâche 11 — La grille du morceau

**Fichiers :** `ui/widgets/atelierviews.py` (`SectionMatrix`), `tests/test_ui.py`.

**Produit :** miniatures des notes (`set_previews({(uid, clé): [(x, y, largeur)]})`),
piste choisie (`trackSelected(int)`, `set_track(uid)`), boutons M et S, colonne « la
suite », `set_click_mode("open" | "cycle")` — `cellOpened(int, int)` en mode « open ».
`label_center`, `LABEL_W`, `COL_W`, `HEAD_H`, `ROW_H` gardent leur sens.

### Tâche 12 — Le rouleau

**Fichiers :** `ui/widgets/atelierviews.py` (`ClipView`), `tests/test_ui.py`.

**Produit :** clavier à gauche, tonique dorée (`set_key(root, scale)`), fantôme
(`set_ghost(events, color)`), marques (`set_marks([(note, pas)], texte)`). Signaux et
géométrie d'essai (`note_center`, `cell_center`) inchangés.

### Tâche 13 — La page en trois zones

**Fichiers :** `ui/pages/atelier.py`, `tests/test_ui.py` (`AtelierCase` et les classes de
l'atelier).

**Produit :** `STAGES` (six), `VIEWS` (les cinq d'avant, plus `MIX`, `MASTER`),
`show_stage(i)`, `current_stage()`, `show_step(vue)` gardé ; `_ribbon`, `_song_bar`,
`_guide` ; la colonne des pistes et le pied de page disparaissent, `_add_track_button` et
`_remove_track_button` passent dans l'en-tête de la zone du morceau ; les étapes
enregistrées sous leurs anciens noms se relisent.

- [x] D'abord `AtelierCase` : `_onglet`, `_piste`, `_case` suivent le nouvel écran ; puis
  chaque classe de test de l'atelier, une à une.

### Tâche 14 — Le guide dans la page

**Fichiers :** `ui/pages/atelier.py`, `tests/test_ui.py`.

**Produit :** `_guide_timer` (300 ms après `_checkpoint`), `_bilan`, écoute d'une
correction (`_listen_fix`), application (`_apply_fix`, un geste défaisable), « C'est
voulu », constat choisi → piste, clip, marques et fantôme.

- [x] Tests, en cliquant dans le panneau : écouter ne change pas le projet ; garder le
  change et [Défaire] le rend ; « C'est voulu » retire la carte et l'écrit en mémoire.

### Tâche 15 — Idée, Mixer, Masteriser, Sortir

**Fichiers :** `ui/pages/atelier.py`, `ui/songexport.py`, `tests/test_ui.py`.

**Produit :** les deux portes de l'étape Idée ; une `MixStrip` par piste ; l'état vide de
Masteriser ; à Sortir, [Écrire le morceau] suit `writing_mode` et le plan dit quelle
écriture et ce qu'elle garde.

### Tâche 16 — L'accueil, l'aide, les deux langues, le manuel

**Fichiers :** `ui/pages/dashboard.py`, `ui/mainwindow.py`, `ui/aide.py`,
`i18n/en/*.py`, `docs/manuel.fr.md`, `docs/manuel.en.md`, `ui/manuel_dessins.py`.

- [x] `TestChaqueCommandeSExplique`, `TestLeManuelDecritChaqueCommande`, `test_i18n.py` au
  vert.

### Tâche 17 — Regarder, mesurer, consigner

- [x] Les six étapes en PNG, à 1 440 × 900 et 980 × 640, avec son brouillon (copie) puis
  SONG047 (copie fantôme) : regardées une à une, défauts corrigés.
- [x] Suite entière sous pytest et sous unittest.
- [x] Mutations : chaque correctif des tâches 1 à 15 retiré une fois.
- [x] `SPEC.md` (§4 et §5), `REPRISE.md` (§3), `ameliorations.md` (ce qui attend la machine),
  `packaging/AVIS-DE-TIERS.txt` si le corpus a servi.

### Tâche 18 — L'étalonnage sur des morceaux existants

- [x] Télécharger Lakh MIDI (lmd_matched) dans le scratchpad ; en lire un échantillon avec
  `midifile.read_midi` ; compter les fausses alertes du guide ; régler les seuils ; consigner
  les chiffres. Si le téléchargement échoue : le dire dans `REPRISE.md` et s'en tenir au banc.
