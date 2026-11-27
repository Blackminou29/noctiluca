# Mixer, masteriser, sortir — conception du chantier 2

**25 novembre 2026.** Deuxième des trois chantiers du studio accompagné
(`2026-11-25-studio-accompagne-design.md`, §5 et §7). Le premier a donné l'écran, le guide et
le chemin de la boucle au morceau structuré ; celui-ci mène le morceau **jusqu'au fichier audio
fini**. Ce document en fixe la conception ; le plan de réalisation le suit
(`docs/superpowers/plans/2026-11-25-studio-chantier-2.md`). `SPEC.md` et `REPRISE.md` restent
les documents d'autorité : le chantier terminé y verse ses contrats et ses mesures.

Tu as demandé de décider à ta place et de ne pas m'arrêter : les décisions sont réunies au §11,
chacune se reprend.

---

## 1. Pourquoi

Ce que tu as dit : « je souhaite que le logiciel devienne suffisamment puissant pour en sortir
un morceau complet, **bien mixé et masterisé** » ; « je suis débutant en musique électronique,
je ne connais pas toutes les techniques, j'ai besoin d'être **accompagné** ».

Ce que tu as vu et validé (maquette « C2 — Mixer », `.superpowers/brainstorm/`) : la console
dans le plan de travail — une tranche par piste, la réverbération, l'écho, la sortie —, à sa
gauche **ce que chaque piste occupe du grave à l'aigu**, le recouvrement en ambre ; et, dans
le guide, **le mixage en cinq points** — les niveaux, la place de chaque piste, le grave,
l'espace, la marge avant le mastering —, chacun avec sa carte : ce qui ne va pas, pourquoi,
« Avant / Après », [Appliquer].

Ce que le chantier 1 a laissé (son registre, REPRISE §3 unsexagies) :

* l'étape **Mixer** n'a que le volume des pistes, celles venues du Deluge sont verrouillées ;
  **Masteriser** est une page d'attente ;
* **deux chemins d'écoute** qui ne s'accordent pas : celui de la page Morceaux
  (`daw.render_mix`, vérifié contre la machine) et celui de l'atelier, où la batterie passe
  par un autre calcul — jusqu'à 7 dB d'écart d'équilibre sur ATELIER DOWNTEMPO ;
* « deux pistes dans la même octave » (du masquage) remis à ce chantier.

Ce qui se mesure aujourd'hui (25 novembre, son brouillon et sa carte, en lecture seule) :

| mesure | valeur |
|---|---|
| son brouillon : 72 mesures, 173 s, 4 pistes qui sonnent | rendues piste par piste en 9,0 s (19 fois le temps réel) |
| la somme de ces pistes, sans rien y toucher | crête à **+10,7 dBFS** : le morceau est dix décibels trop fort |
| SONG047 (7,5 s) par le chemin vérifié | 0,3 s |
| un moteur d'essai — 8 pistes, égaliseur 4 bandes et compresseur chacune, compresseur et limiteur de sortie — en boucles compilées | **90 fois le temps réel** ; identique à l'échantillon près par tranches de 1 024 ou de 2 048 |
| le même en Python pur (sans numba) | une fois le temps réel pour 2 pistes : quatre fois trop lent pour 8 |
| dépendances | numpy seul obligatoire ; numba recommandé, **dans les trois paquets publiés** |

Le calcul du son par piste est donc trop lent pour se refaire à chaque geste (9 s), mais le
**mélange** de pistes déjà calculées est presque gratuit : c'est là que passe la frontière du
moteur.

## 2. Buts, non-buts, anti-buts

**Buts**

1. **Un seul chemin d'écoute** : ce qu'on entend à l'étape Développer, à l'étape Mixer, dans
   le fichier exporté et sur la page Morceaux vient du même calcul ; console au neutre, le
   studio joue ce que joue le Deluge.
2. **Une console qui répond pendant l'écoute** : on tire un curseur, on tourne un bouton, cela
   s'entend dans le dixième de seconde, sans relancer.
3. **Un mixage accompagné** : le guide écoute les pistes, tient les cinq points de la maquette,
   propose pour chacun un geste qu'on écoute avant de le garder, et dit pourquoi — on apprend le
   mixage en l'entendant.
4. **Un mastering accompagné** : une destination (écoute en ligne, club…), un niveau mesuré
   comme le mesurent les plateformes (LUFS, crête vraie), et le guide qui y mène sans écraser
   le morceau.
5. **Un fichier audio fini**, écrit hors de la carte ; et ce que la machine sait porter du
   mixage — niveaux, panoramiques — reporté dans le morceau écrit pour le Deluge.

**Non-buts**

* Un DAW : pas d'automation du mixage, pas de greffons, pas de piste audio libre, pas de bus
  au choix. Deux envois (réverbération, écho), une sortie.
* Refaire sur l'ordinateur les effets du Deluge : ceux des sons sont déjà dans les pistes.
* Un mastering « magique » : le guide mesure, propose, fait entendre ; il ne promet pas le son
  d'un studio.

**Anti-buts**

* Une console qu'un débutant n'ose pas toucher : douze boutons par tranche, des mots de métier
  sans explication.
* Un guide qui normalise le mixage : imposer « le bon » équilibre. Il propose, fait entendre,
  et « C'est voulu » le fait taire comme pour les notes.
* Un son qui change en douce : l'écoute de l'atelier change avec le chemin unique (§5.1) — cela
  se mesure, se dit, et s'explique.
* Un morceau plus fort mais plus laid : un limiteur qui pompe pour atteindre un chiffre.

## 3. Contraintes

Celles du chantier 1 tiennent toutes (non-destruction, mesurer avant de croire, deux langues,
chaque commande s'explique et se cite dans le manuel, les tests cliquent, chaque correctif
retiré une fois, chaque écran regardé en PNG de 980 × 640 à 1 920, commits à ta demande). S'y
ajoutent :

* **Aucune dépendance nouvelle** : numpy, et numba quand il est là. Les boucles échantillon
  par échantillon passent par `dsp._Boucle` — compilées avec numba, en Python sans lui, le même
  son dans les deux cas.
* **Le fil de l'interface ne calcule pas de son** : rendu des pistes, mesure du morceau entier
  et export tournent dans des fils de travail (`Page.run`), avec leur progression et leur
  arrêt.
* **Rien ne s'écrit sur la carte** pour mixer ou masteriser : les fichiers audio sortent
  ailleurs ; seul [Écrire le morceau] touche la carte, comme avant, plan montré.
* **Les réglages du mixage vivent dans le projet** (et son brouillon) : un brouillon d'avant
  ce chantier se rouvre, console au neutre.
* **Reproductible** : le même projet et les mêmes réglages donnent le même fichier, à
  l'échantillon près, que le son ait été joué par tranches ou calculé d'un coup.

## 4. Approches

### 4.1 Le moteur

| | approche | ce qu'elle donne | ce qu'elle coûte |
|---|---|---|---|
| A | **recalculer puis remplacer** : chaque geste refait le mélange du passage écouté et le pose sous la lecture (`Player.replace_array`, qui existe) | le plus simple ; un seul code pour l'écoute et l'export | une seconde de retard sur un morceau entier ; pas de vumètres vivants ; chaque geste recalcule tout |
| **B** | **un moteur par tranches, en avance sur la lecture** : un fil mélange les pistes déjà calculées par blocs de 2 048 échantillons, un dixième de seconde avant qu'on les entende ; le rappel audio ne fait que copier | la console répond en 0,1 à 0,15 s, les vumètres suivent ce qu'on entend, et **le même `process` calcule l'export** | un état à tenir par tranche, par bus et pour la sortie ; un fil et une file de plus |
| C | tout le traitement **dans le rappel audio** | le retard le plus court (10 ms) | le rappel est en Python : la moindre retenue du fil de l'interface s'entend ; aucun bénéfice sans entrée à écouter en direct |

**Retenue : B.** Rien ne se joue en direct dans le studio (pas d'entrée audio) : 0,1 s de
retard sur un curseur ne se sent pas, un craquement, si. Sans numba, le moteur ne tient pas le
temps réel : il **calcule le passage avant de le jouer** (la voie A, par le même `process`) —
c'est le « tout fonctionne, au même son, plus lentement » de l'application.

### 4.2 D'où viennent les pistes

| | approche | pourquoi oui, pourquoi non |
|---|---|---|
| 1 | garder le calcul de l'atelier (batterie à part, chaque piste par sa propre sortie) | rien à changer, mais l'écart avec la machine reste, et la saturation de la sortie se ferait piste par piste |
| **2** | **les pistes brutes du chemin vérifié** : chaque piste rendue comme `daw` le fait — les rangées d'un kit par `render_parts` et `kit_gain`, les coups de sidechain du morceau entier, **avant** la sortie de la machine — et la sortie une seule fois, sur le mélange | un seul chemin ; console au neutre = la machine ; c'est le but 1 |

**Retenue : 2.**

### 4.3 Jusqu'où va la console

| | approche | pourquoi oui, pourquoi non |
|---|---|---|
| a | une tranche complète : égaliseur paramétrique, compresseur à cinq réglages, envois, largeur | tout y est ; c'est l'écran qu'un débutant n'ose pas toucher |
| **b** | **peu de gestes, bien nommés** : niveau, gauche-droite, passe-haut, grave, médium, aigu, compression (un bouton), pompe (un bouton), réverbération, écho — et le guide pour dire lequel tourner | ce que la maquette validée montre ; le mode avancé ouvre la fréquence du médium et les réglages du compresseur |

**Retenue : b.**

## 5. Le son

### 5.1 Un seul chemin

```
piste i  ──  pistes brutes (calcul du firmware, avant la sortie de la machine)
              │  mises en mémoire par piste : refaites seulement quand ses notes ou son son changent
              ▼
tranche i     passe-haut → grave / médium / aigu → compresseur → pompe → niveau, gauche-droite
              ├── envoi → réverbération ──┐
              └── envoi → écho ───────────┤
                                          ▼
sortie        marge → [la sortie du Deluge] → ton → colle → largeur → limiteur → fichier, haut-parleurs
```

* **Les pistes brutes** : `atelier.raw_tracks(project, …) -> {uid: audio}`. Un synthé :
  `render.render_parts(…, output=False)` ; un kit : ses rangées par `render_parts` avec le son
  de chacune, fois `render.kit_gain` — comme `daw._clip_audio` ; une rangée que le kit n'a pas
  garde la batterie synthétisée de l'atelier. Les coups de sidechain sont ceux **du passage
  entier**, toutes pistes confondues. Deux kits dans un morceau ont enfin chacun le leur.
* **L'unité** : une piste brute multipliée par `dsp.OUTPUT_GAIN` — 1,0 est alors la pleine
  échelle de la sortie de la machine, compresseur maître au repos.
* **La sortie du Deluge** (`dsp.output_stage` : compresseur maître et saturation adoucie) est
  un étage de la sortie du studio, **allumé d'office**. Console au neutre et cet étage allumé,
  le studio rend ce que rend `daw.render_mix` : c'est le test qui tient le but 1, mesuré sur
  les morceaux non arrangés de sa carte.
* **Toute écoute de l'atelier y passe** : `_render_mix` (clip, section, passage du guide)
  devient « pistes brutes du passage, puis le moteur » ; l'export aussi.

**Ce qui change à l'oreille, et qu'il faut dire** : aujourd'hui l'atelier ramène tout mélange
sous la pleine échelle (`render.mix`) ; la machine, elle, sature. Son brouillon dépasse de
10 dB : après ce chantier il s'entendra **comme le Deluge le jouerait** — saturé —, et le
cinquième point du guide, « la marge », le dira d'emblée avec son remède. C'est une vérité
utile ; elle se mesure à la tâche du chemin unique et s'écrit dans REPRISE.

### 5.2 Le moteur (`core/mixer.py`)

```python
@dataclass
class Strip:            # la tranche d'une piste — tout au neutre par défaut
    gain: float = 0.0           # dB, de −60 (silence) à +12
    pan: float = 0.0            # −1 (gauche) à +1 (droite)
    low_cut: float = 0.0        # Hz ; 0 : éteint (20 à 400)
    low: float = 0.0            # dB à 100 Hz, plateau (±12)
    mid: float = 0.0            # dB, cloche (±12)
    mid_freq: float = 1000.0    # Hz (200 à 6 000) — mode avancé
    high: float = 0.0           # dB à 8 kHz, plateau (±12)
    comp: float = 0.0           # 0 à 1 : un seul bouton
    duck: float = 0.0           # 0 à 1 : la pompe, jusqu'à −12 dB à chaque coup grave
    reverb: float = 0.0         # envoi, 0 à 1
    echo: float = 0.0           # envoi, 0 à 1

@dataclass
class Space:            # les deux retours
    reverb_size: float = 0.5    # 0,3 à 6 s de résonance
    reverb_tone: float = 0.5    # sombre … claire
    echo_time: str = "1/8."     # division calée sur le tempo
    echo_feedback: float = 0.35
    reverb_level: float = 0.0   # dB du retour
    echo_level: float = 0.0

@dataclass
class Master:           # la sortie
    gain: float = 0.0           # dB : la marge, avant tout le reste
    machine: bool = True        # la sortie du Deluge
    tone: float = 0.0           # −1 sombre … +1 brillant (bascule de ±3 dB autour de 1 kHz)
    glue: float = 0.0           # 0 à 1 : la colle
    width: float = 1.0          # 0 mono … 1 tel quel … 1,5 élargi ; le grave reste au centre
    target: str = "streaming"   # destination : "streaming", "club", "dynamique", "libre"
    drive: float = 0.0          # dB poussés dans le limiteur
    ceiling: float = -1.0       # dBTP
    reference: str = ""         # un morceau de référence (chemin), ou rien

@dataclass
class Mix:
    strips: dict[int, Strip]; space: Space; master: Master
    def strip(self, uid) -> Strip          # la tranche d'une piste, au neutre à défaut
    def neutral(self) -> bool

class Engine:
    def __init__(self, sr: int = 44100)
    def load(self, tracks: dict[int, np.ndarray], frames: int, loop: bool, bpm: float)
    def replace(self, uid: int, audio)     # une piste recalculée, sans couper la lecture
    def set_mix(self, mix: Mix, audible=None, source: int | None = None)
    def seek(self, frame: int) ; def position(self) -> int
    def read(self, frames: int) -> np.ndarray      # la suite, (frames, 2) float32
    def meters(self, at: int | None = None) -> Meters
def bounce(tracks, mix, frames=None, bpm=120.0, audible=None, tail=True) -> np.ndarray
def live() -> bool                                  # dsp.compiled()
```

* `Project.mix: Mix` — un champ neuf, au neutre ; `load_draft` le donne aux brouillons d'avant.
* Les réglages arrivent au moteur par **instantané** (`set_mix` copie) ; d'une tranche de
  calcul à la suivante, niveaux, panoramiques et envois glissent en rampe, et un égaliseur qui
  change est fondu entre l'ancien et le nouveau : aucun clic.
* Une boucle : chaque piste a sa queue **repliée sur son début** (`render.loop_fold`, piste par
  piste) ; le moteur tourne modulo la longueur, la réverbération et l'écho passent le raccord
  comme dans le morceau.
* `bounce` part d'un état vierge et appelle le même `process` : **joué par tranches ou calculé
  d'un coup, le son est le même à l'échantillon près** — c'est un test.
* `audible` : les pistes qui s'entendent (muettes, seule) ; `source` : la piste dont le grave
  commande la pompe — la première batterie du morceau ; sans batterie, la pompe ne fait rien
  et son bouton le dit.
* **La mémoire** : une piste de trois minutes pèse 61 Mo (stéréo, flottants de 32 bits). Les
  pistes d'un **morceau entier** se rangent donc dans des fichiers du dossier temporaire, lus
  par tranches (`numpy.memmap`) et retirés à la fermeture ; celles d'une section restent en
  mémoire.
* Les vumètres (`Meters`) : crête et niveau moyen de chaque tranche, réduction du compresseur
  et du limiteur, niveau momentané et court de la sortie (LUFS), crête vraie — datés de leur
  place dans le son, pour que l'écran montre ceux de ce qu'on **entend**, pas de ce qui est
  calculé d'avance.

### 5.3 Les traitements (`core/mixdsp.py`, `core/loudness.py`)

Chacun est une fonction « un bloc, un état » — boucle compilée par numba, la même en Python
sans lui — et chacun a sa mesure dans les tests :

| traitement | ce que c'est | ce qui le prouve |
|---|---|---|
| égaliseur | biquads en cascade (formules du *Audio EQ Cookbook*) : passe-haut 12 dB/oct, plateaux, cloche | réponse mesurée sur des sinus = réponse calculée, à 0,1 dB |
| compresseur | détection de crête liée gauche-droite, genou doux, attaque 10 ms, relâche 120 ms ; un bouton règle seuil (0 à −30 dB), taux (1 à 4) et rattrapage | courbe statique mesurée ; temps d'attaque et de relâche |
| pompe | le même, commandé par le grave (< 150 Hz) de la batterie | −N dB à chaque coup, retour en une noire |
| réverbération | réseau de huit lignes à retard bouclées (matrice de Hadamard), amorties ; taille → durée de résonance | durée mesurée sur une impulsion ; énergie bornée ; déterministe |
| écho | retard calé sur le tempo, ping-pong, amorti dans la boucle | échos aux instants attendus, décroissance = rétroaction |
| sortie du Deluge | `dsp.output_stage`, rendu **par tranches** (son état porté de l'une à l'autre) | égal à `dsp.output_stage` d'un seul tenant |
| ton, colle, largeur | bascule grave-aigu ; compresseur doux (1,5 à 2,5, attaque 30 ms) ; côté × largeur, grave du côté retiré sous 120 Hz | réponses mesurées ; mono reste mono |
| limiteur | anticipation de 5 ms, relâche adaptative, détection suréchantillonnée 4× | **jamais** au-dessus du plafond, crête vraie comprise ; un sinus sous le plafond ressort intact |
| niveau (LUFS) | UIT-R BS.1770-4 : pondération K, blocs de 400 ms, portes à −70 LUFS et −10 LU ; momentané, court, intégré ; plage (LRA) | signaux de la note EBU Tech 3341 refaits en synthèse : −23,0 et −33,0 LUFS à 0,1 près, portes comprises |
| crête vraie | suréchantillonnage 4× | sinus à fs/4 déphasé de 45° : +3,0 dB au-dessus de la crête des échantillons |

### 5.4 Jouer (`core/audio_out.py`)

`Player.play_source(source, sample_rate) -> bool` : un fil nourrit une file de trois blocs avec
`source.read` ; le rappel audio copie, comme aujourd'hui. `position()` suit ce qui est
**sorti**. Un bloc en retard donne du silence et se compte (`underruns`) ; `stop()` arrête le
fil. Sans sortie audio (essais, « none »), la source est tirée au rythme de l'horloge : les
vumètres vivent quand même. `winsound` ne sait pas : `play_source` rend faux, et la page
calcule le passage avant de le jouer.

## 6. L'écran

### 6.1 Mixer — la console

```
┌ PLAN DE TRAVAIL · MIXER ───────────────────────────────────────────────────────────┐
│ [Spectre | Tranche]         │ Batterie  Basse   Accords  Mélodie │ Réverb.  Écho │ Sortie │
│ ┌────────────────────────┐  │  ◐  ◐     ◐  ◐    ◐  ◐     ◐  ◐    │   ◐       ◐    │        │
│ │ ce que chaque piste    │  │  ┃▮▮      ┃▮▮     ┃▮▮      ┃▮▮     │   ┃▮▮     ┃▮▮   │  ┃▮▮   │
│ │ occupe, du grave à     │  │  ┃▮▮      ┃▮▮     ┃▮▮      ┃▮▮     │   ┃▮▮     ┃▮▮   │  ┃▮▮   │
│ │ l'aigu ; en ambre,     │  │ −2,0 dB  0,0 dB  −6,5 dB  −3,0 dB  │                │ −14 LUFS│
│ │ le recouvrement        │  │  M  S     M  S    M  S     M  S    │                │        │
│ └────────────────────────┘  │                                    │                │        │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

* **Une tranche** (`ui/widgets/console.py`, `ConsoleStrip`) : le pad et le nom de la piste ;
  deux petits boutons — **gauche-droite** et **réverbération** ; le **curseur de niveau** en
  décibels avec ses deux vumètres (crête qui retombe, niveau moyen) ; M et S. Un double-clic
  sur un bouton ou sur le curseur le remet au neutre ; la molette et les flèches règlent fin.
* **Les retours** : une tranche Réverb. et une tranche Écho (niveau du retour, vumètres) ; **la
  sortie** : la marge, les vumètres, le niveau en LUFS.
* **À gauche, deux volets** : *Spectre* — ce que chaque piste occupe du grave à l'aigu, à sa
  couleur, le recouvrement que relève le guide en ambre (`SpectrumView`) ; *Tranche* — les
  boutons de la piste choisie (un clic sur son nom) : passe-haut, grave, médium, aigu,
  compression, pompe, réverbération, écho ; en mode avancé, la fréquence du médium, la taille
  et la couleur de la réverbération, le temps et la répétition de l'écho. Sous chaque bouton,
  sa valeur en clair (« −3,0 dB », « 120 Hz », « éteint »).
* **L'écoute** : la touche de la barre joue, comme partout, **la section choisie**, en boucle
  si la boucle est allumée — mélangée **en direct**. Les pistes brutes de la section se
  calculent une fois (0,3 à 1 s), puis plus rien ne se recalcule quand on mixe. [Morceau
  entier] joue le morceau du début de la section choisie (ses pistes se calculent une fois,
  avec leur progression ; elles restent en mémoire).
* Sous 1 100 px de large les deux volets passent **au-dessus** des tranches en bandeau ; sous
  640 px de haut le spectre s'efface, les tranches gardent curseur, vumètres, M et S.
* Tout geste de console est un geste que [Défaire] rend (tirer un curseur ne fait qu'un pas).
  Plus aucune tranche verrouillée : une piste venue du Deluge, une piste MIDI ou CV (son de
  remplacement) se mixent comme les autres — sur l'ordinateur.

### 6.2 Masteriser

```
┌ PLAN DE TRAVAIL · MASTERISER ──────────────────────────────────────────────────────┐
│ Destination  [Écoute en ligne −14] [Club −9] [Dynamique −18] [Libre]                │
│ ┌ NIVEAU ──────────────┐  ┌ ÉQUILIBRE ───────────────────────┐   Couleur [Deluge|Nette]│
│ │  −13,8 LUFS          │  │ le spectre du morceau, sa cible, │   ◐ Ton   ◐ Colle       │
│ │  ▮▮▮▮▮▮▮▮▮▮▮▯▯  −14  │  │ et la référence si elle est là   │   ◐ Largeur  ◐ Niveau   │
│ │  crête vraie −1,0 dB │  │                                  │   [Mesurer le morceau]  │
│ │  plage 6,2 LU        │  └──────────────────────────────────┘   [Morceau de référence…]│
│ └──────────────────────┘                                                              │
└─────────────────────────────────────────────────────────────────────────────────────┘
```

* **La destination** fixe la cible : écoute en ligne −14 LUFS, club −9 LUFS, dynamique
  −18 LUFS ; « libre » n'en a pas. Plafond : −1 dB de crête vraie.
* **Le niveau** (`LoudnessMeter`) : le niveau **intégré** du morceau entier contre la cible, la
  crête vraie, la plage ; en écoute, le niveau court suit la lecture.
* **Mesurer le morceau** : les pistes du morceau entier (une fois), le mélange par le moteur,
  la mesure — dans un fil, avec sa progression ; relancé de lui-même une seconde après un
  réglage. Tant que rien n'est mesuré, l'écran le dit (« à mesurer »), il n'affiche aucun
  chiffre inventé.
* **Les quatre boutons** : ton, colle, largeur, niveau (ce qu'on pousse dans le limiteur) ; et
  **la couleur** — « Deluge » (sa sortie : aigus adoucis, saturation) ou « Nette ».
* **Un morceau de référence** (mode avancé) : un fichier audio de son choix ; le studio en
  mesure le niveau et le spectre, les trace à côté des siens, et le guide s'en sert de cible
  d'équilibre. Rien n'en est copié.

### 6.3 Sortir

L'étape garde [Écrire le morceau] et ses plans. S'y ajoutent :

* **[Exporter le morceau fini…]** — le fichier audio masterisé : WAV 24 bits (ou 16 bits avec
  bruit de dispersion), 44,1 kHz, hors de la carte. Le plan dit avant d'écrire : la durée, le
  niveau mesuré, la crête vraie, les pistes muettes qui n'y seront pas (le solo, lui, ne
  compte pas). En mode avancé : les pistes séparées, mixées ou brutes.
* **Reporter le mixage sur le Deluge** — une case du plan d'écriture, cochée dès qu'un niveau
  ou un panoramique a bougé : le volume (au cran de la machine, loi `(cran/25)²`) et le
  panoramique de chaque piste **dont le morceau écrit porte le son** suivent la console ;
  le plan le dit piste par piste, et dit ce qui reste sur l'ordinateur (égaliseur, compression,
  retours, mastering). Une copie retouchée ou complétée garde les sons du morceau tels quels :
  rien n'y est reporté, et c'est dit.
* [Morceau en audio…] et ses pistes « telles que l'ordinateur les entend » deviennent cet
  export ; [Morceau en MIDI…] ne bouge pas.

## 7. Le guide au mixage et au mastering

### 7.1 Ce qu'il mesure (`core/mixanalysis.py`)

Sur **la section la plus pleine** — là où tout joue, c'est là qu'on équilibre — : pour chaque
piste après sa tranche, son niveau quand elle joue (LUFS court, portes comprises), son spectre
par tiers d'octave, sa largeur et sa corrélation gauche-droite, son facteur de crête ; pour le
mélange, la crête avant la sortie, le grave commun à deux pistes en même temps. Sur **le
morceau entier** (étape Masteriser) : niveau intégré, crête vraie, plage, spectre, travail du
limiteur. Les mesures tournent dans un fil ; le guide les lit quand elles sont là.

### 7.2 Le mixage en cinq points (`core/guide/mixing.py`)

Chaque point a un état — réglé, à voir, pas encore mesuré — et, quand il est à voir, une carte :
ce qui est mesuré, pourquoi cela gêne, une à trois propositions à écouter sur une copie
(« Tel quel », « Avec… »), [Garder], « C'est voulu ».

| point | ce que le guide relève | ce qu'il propose |
|---|---|---|
| **1. Les niveaux** | une piste à plus de 5 dB de la fenêtre de son rôle (batterie en repère ; basse −1 à −5 ; accords et arpège −6 à −12 ; mélodie −3 à −8) | « un équilibre de départ » : les curseurs posés d'un geste — trois versions (équilibré, batterie en avant, mélodie en avant) |
| **2. La place** | quatre pistes ou plus, toutes au centre ; ou une piste hors phase (corrélation négative) | une répartition : grosse caisse, basse et mélodie au centre, les autres de part et d'autre |
| **3. Le grave** | basse et grosse caisse fortes ensemble entre 40 et 120 Hz ; une piste qui n'est ni l'une ni l'autre et qui porte du grave | la pompe sur la basse ; un passe-haut sur les autres |
| **4. L'espace** | tout est sec (aucun envoi, presque pas de réverbération dans les sons) ; ou tout baigne | une même réverbération pour les accords et la mélodie ; un écho sur la mélodie ; ou moins |
| **5. La marge** | le mélange dépasse la pleine échelle, ou sature la sortie du Deluge ; ou il est très bas | « baisser l'ensemble de N dB » (la marge de la sortie) |

**Avant / Après sans attendre** : une proposition de mixage ne recalcule aucune piste — pendant
l'écoute, « Avec… » pose ses réglages dans le moteur, « Tel quel » rend ceux du projet ; on
passe de l'un à l'autre sans que la boucle s'arrête.

Verdicts : au mixage rien n'est une « erreur probable », sauf la saturation (point 5) et la
piste hors phase ; le reste est « à écouter ». Les seuils sont larges — le guide ne doit pas
normaliser — et un constat déclaré voulu ne revient pas (`Project.guide_ok`, `guide.json`,
comme au chantier 1).

### 7.3 Le mastering en trois points

| point | ce qu'il relève | ce qu'il propose |
|---|---|---|
| **1. La couleur** | l'équilibre du spectre loin de la cible (pente d'un bruit rose adouci, ou la référence) : sourd, creusé, criard ; la sortie du Deluge qui sature | un ton ; « Nette » |
| **2. Le niveau** | le niveau intégré loin de la cible de la destination | « atteindre −14 LUFS » : le niveau à pousser, calculé, à écouter |
| **3. Les crêtes** | le limiteur qui travaille trop (plus de 4 dB en moyenne, plage sous 4 LU) : le morceau s'écrase | une destination moins forte, ou moins de niveau |

### 7.4 Le ruban et le panneau

`guide.stage_status` dit : Mixer « 3 points sur 5 » (faite quand les cinq sont réglés ou
déclarés voulus) ; Masteriser « à mesurer », puis « −14,1 LUFS · prêt » ; Sortir « écrit sur la
carte », « audio exporté ». Le panneau montre, aux étapes Mixer et Masteriser, la liste des
points avec leur état en tête, puis les cartes — celles de l'étape d'abord (règle du
chantier 1). « Deux pistes dans la même octave », remis par le chantier 1, est le point 3.

## 8. Ce qui bouge dans le code

| fichier | changement |
|---|---|
| `core/mixdsp.py` | nouveau : égaliseur, compresseur, pompe, réverbération, écho, largeur, limiteur — un bloc, un état |
| `core/loudness.py` | nouveau : pondération K, LUFS momentané, court, intégré, plage, crête vraie |
| `core/mixer.py` | nouveau : `Strip`, `Space`, `Master`, `Mix`, `Engine`, `bounce`, `Meters` |
| `core/mixanalysis.py` | nouveau : ce que le guide mesure des pistes et du mélange |
| `core/guide/mixing.py` | nouveau : les cinq points, les trois points, leurs propositions ; `advice.stage_status` les lit |
| `core/dsp.py` | `output_stage` par tranches (état porté) |
| `core/atelier.py` | `Project.mix` ; `raw_tracks` ; `export_audio` par le moteur ; le report du mixage dans `to_song_spec` |
| `core/audio_out.py` | `Player.play_source`, le fil nourricier, `underruns` |
| `ui/widgets/console.py` | nouveau : `Knob`, `LevelMeter`, `ConsoleStrip`, `SpectrumView`, `LoudnessMeter` ; `studio.MixStrip` s'en va |
| `ui/pages/atelier.py` | l'écoute par le moteur ; les étapes Mixer, Masteriser, Sortir ; le guide aux étapes 3 et 4 |
| `ui/songexport.py` | le plan de l'export audio ; la case du report |
| `ui/aide.py`, `docs/manuel.*.md`, `i18n/en/` | suivent chaque commande |
| `tests/` | `test_mixdsp.py`, `test_loudness.py`, `test_mixer.py`, `test_mixguide.py` ; `test_ui.py` et `test_atelier.py` suivent |

## 9. Vérifier

* La suite entière au vert, sous pytest et sous unittest ; chaque correctif retiré une fois.
* **Le chemin unique** : console au neutre, la section d'un morceau de la carte rendue par le
  studio contre `daw.render_mix` — corrélation et écart de niveau, sur ses morceaux non
  arrangés (script du scratchpad, carte fantôme, lecture seule).
* **Le moteur** : par tranches = d'un seul tenant, à l'échantillon ; temps de calcul d'un
  morceau entier ; blocs en retard comptés sur une écoute de trois minutes pendant qu'on
  dessine ; sans numba, le même son.
* **Les mesures** : LUFS et crête vraie contre les signaux de référence.
* **Son brouillon** : mixé et masterisé par les propositions du guide seules, du neutre au
  fichier — le niveau, la crête vraie et la plage obtenus sont consignés.
* Les étapes Mixer, Masteriser et Sortir rendues en PNG à 1 440 × 900 et 980 × 640, son
  brouillon puis SONG047, en simple et en avancé, regardées une à une.

## 10. Ce qui reste ouvert

* **L'oreille** : je ne peux pas écouter. Le moteur se prouve par des mesures ; que la
  réverbération soit *belle*, que les propositions du guide *sonnent* juste, c'est toi qui le
  diras — c'est le premier essai à faire à ton retour.
* **Sur la machine**, avec ton accord : un morceau écrit avec le mixage reporté (volumes,
  panoramiques) doit sonner, sur le Deluge, comme la console au neutre des autres réglages.
* Les fenêtres de niveau par rôle (point 1) viennent de l'usage, pas d'une mesure sur un
  corpus : elles sont larges, et « à écouter ».

## 11. Décisions prises pour toi

1. Un moteur par tranches en avance sur la lecture (0,1 à 0,15 s de retard), pas un traitement
   dans le rappel audio ; sans numba, le passage se calcule avant de se jouer.
2. Un seul chemin d'écoute, celui qui est vérifié contre la machine : l'écoute de l'atelier
   change (un morceau trop fort s'entend saturé, comme sur le Deluge).
3. La sortie du Deluge est un étage de la sortie du studio, allumé d'office ; « Nette »
   l'éteint.
4. Le niveau d'une tranche est un gain en décibels sur l'ordinateur, pour toutes les pistes ;
   le volume « au cran de la machine » reste au volet Son. Plus de tranche verrouillée.
5. Une console de peu de gestes (dix par tranche, quatre à la sortie) ; le mode avancé en ouvre
   quelques autres. Deux retours seulement : réverbération et écho.
6. Le guide mixe en cinq points et masterise en trois, sur la section la plus pleine puis sur
   le morceau entier ; rien n'est « erreur » au mixage, sauf la saturation et le hors-phase.
7. Trois destinations : −14, −9 et −18 LUFS, plafond à −1 dB de crête vraie.
8. Le fichier fini est un WAV (24 ou 16 bits) ; ni MP3 ni FLAC — il faudrait une dépendance.
9. L'export suit les pistes muettes, pas le solo, et le dit.
10. Le report sur le Deluge ne touche que niveaux et panoramiques, et seulement quand le
    morceau écrit porte le son de la piste (morceau neuf ou rebâti).
11. La réverbération du studio est un réseau de retards écrit ici, pas celle du Deluge : celle
    du Deluge est déjà dans les pistes, par les sons.

## 12. Corrigé en cours de route

* **La marge de départ (tâche 7, corrige le §5.1 et la décision 2).** Mesuré sur 44
  compositions de l'application, deux par genre : leur section la plus pleine sort de 6 à
  13 dB au-dessus du plafond — l'application écrit ses notes à 80–90 % de force, la machine
  pose les siennes à 50 % (vélocité 64), et son câble « vélocité → volume » met une dizaine de
  décibels entre les deux. Laisser chaque écoute s'écraser de 10 dB dans le limiteur n'aidait
  personne. **Un morceau composé ici part donc avec 12 dB de marge** à la sortie de sa console
  (`atelier.START_MARGIN_DB`) — son brouillon s'entend alors à −16,1 LUFS, contre −16,0 avant
  le chantier ; un morceau **venu de la carte** reste au neutre : il sonne comme la machine le
  joue. Le point « la marge » du guide affine ; à l'écriture, la marge se reporte sur le
  Deluge (§6.3), sans quoi la machine jouerait 12 dB plus fort que le studio.
* **La loi gauche-droite (tâche 6).** À puissance constante, centre exact ; ce n'est pas celle
  du Deluge (linéaire, la voie du côté choisi à l'unité) : le report convertit — niveau = la
  plus forte des deux voies, place = 1 − la plus faible sur la plus forte.
* **`_render_mix(passage, mix, sd, loop_bars, cache, should_stop)` (tâche 7).** La batterie qui
  commande la pompe est dans le passage ; une piste muette n'est pas rendue, jusqu'à l'écoute
  en direct.
