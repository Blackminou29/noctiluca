# Finir des deux côtés — conception du chantier 4

**28 novembre 2026.** La refonte du studio est commitée (`01d158d`, `33802ac`). Ce chantier
répond à ta demande du 28 novembre, en quatre parties :

> « En mode édition avancée, la vue piano roll est trop petite pour être exploitable. Il faut
> trouver une solution pour rendre la saisie de note à la souris plus facile, peut-être en
> ouvrant un pop-up […] scrollable afin de pouvoir accéder à toutes les notes. Il faut aussi
> que lorsqu'on réexporte le morceau dans le Deluge après le traitement de mixage et
> mastering, ces traitements soient retenus sur le Deluge. Il faut améliorer la partie
> mastering pour mieux aider et guider l'utilisateur avec un outil puissant. De plus, un
> utilisateur m'a formulé une requête […] : une fonction permettant d'effectuer des opérations
> par lots, par exemple pour ajuster le volume des synthés et des kits sur tous les
> programmes (via un filtre ou autre). »

et à ta précision du même jour : « il faut clairement séparer ce qui va rester sur le morceau
dans le Deluge et le mastering de la piste audio avant export […], peut-être faire deux types
de mastering différents (un très puissant pour l'export audio et un autre plus limité pour le
Deluge) ».

Quatre parties, quatre plans, dans cet ordre : **A** le grand rouleau, **B** les lots,
**C** le mixage est celui du Deluge, **D** le master audio. Chaque plan est écrit juste avant
d'être suivi (`docs/superpowers/plans/2026-11-28-chantier-4…`).

---

## 1. Ce que l'écran, le code et la machine montrent

**Le rouleau.** `ClipView` (`ui/widgets/atelierviews.py`) loge toutes ses hauteurs dans la
hauteur du panneau : deux octaves au moins dans 190 à 240 px, soit 8 à 10 px par note au niveau
avancé (ta capture). Ni défilement, ni zoom. Trois gestes : un clic pose ou retire, tirer vers
la droite donne la longueur, un clic droit change la force (fort, moyen, doux). On ne déplace
pas une note, on ne la rallonge pas : il faut la retirer et la reposer.

**Ce que le Deluge reçoit du mixage.** `atelier.to_song_spec(report_mix=True)` reporte le
volume de chaque piste et le panoramique des synthés, et dit : « Restent sur l'ordinateur :
l'égaliseur, la compression, la pompe, les retours et le mastering. » La console du chantier 2
est un traitement **à part** (`core/mixdsp.py` : ses propres filtres, son compresseur, sa
réverbération) posé sur des pistes déjà calculées.

**Ce que la machine sait garder** (firmware de ta machine, `C:\Users\sebas\dfw`, lu le 28) :

* par instrument — synthé ou kit — : volume, panoramique, passe-haut, égaliseur grave et aigu
  (et leurs fréquences), compresseur (éteint quand son seuil est à zéro), sidechain (la
  pompe), envoi vers la réverbération, écho ;
* pour le morceau : son volume, le compresseur maître (six réglages), la réverbération
  (taille, amortissement, largeur) ;
* elle n'a **pas** : de bande médium, de largeur stéréo, de limiteur, de niveau cible.

**Ce que tes sons emploient déjà** (mesuré le 28 sur la copie fantôme de ta carte, lecture
seule, `c4_mesure_blocs.py`) : sur 912 presets de synthé, 73 % ont leur écho en service, 59 %
leur réverbération, 40 % leur passe-haut, 29 % leur égaliseur, 20 % un câble de sidechain.
Les 44 kits, eux, ont tous l'étage du kit au neutre. Conséquence : on ne peut pas « ajouter »
un passe-haut ou un écho à un son qui se sert déjà du sien — la machine n'en a qu'un par son.
Reporter un mixage, c'est régler **ceux du son**.

**Le mastering.** Une destination, une mesure, quatre boutons (ton, colle, largeur, niveau),
un choix de couleur, et trois points du guide. Rien ne dit dans quel ordre s'y prendre, ni ce
qui partira sur la machine.

**Les lots.** Rien : un preset se règle un par un, dans l'atelier. La demande vient d'un
utilisateur (`Requetes utilisateurs/1.txt`) : régler le volume « une bonne fois pour toutes »,
tout le reste suivant « proportionnellement ».

## 2. Buts, non-buts, anti-buts

**Buts**

1. **Un rouleau où l'on travaille** : une fenêtre en grand, tout le clavier, qui défile et se
   grossit dans les deux sens ; une note se déplace et se rallonge en la tirant.
2. **« Ce qui se règle à l'étape Mixer est dans le morceau du Deluge »** — tout, et à
   l'identique : la console règle les réglages de mixage des instruments de la machine, et
   l'écoute les calcule comme son firmware.
3. **Deux masterings, séparés à l'écran** : celui **du Deluge**, limité à ce que la machine
   porte, écrit dans le morceau ; celui **du fichier audio**, puissant, guidé pas à pas, qui
   n'existe que dans le fichier exporté.
4. **Des opérations par lots** : décaler d'un même écart le volume des presets de synthé, des
   kits, ou des pistes d'un ensemble de morceaux, choisis par un filtre — avec un plan avant
   et un retour possible après.

**Non-buts**

* Dans le rouleau : sélection de plusieurs notes, copier-coller, grille plus fine que la
  double croche, repli sur la gamme. Notés pour plus tard.
* Une bande médium par piste, la réverbération et l'écho propres au studio : la machine ne les
  a pas, ils quittent la console (décision 3).
* Retoucher le mixage **dans** un morceau de la carte sans le rebâtir : un mixage reporté fait
  récrire le morceau (c'était déjà le cas d'un volume changé).
* Poser le fichier masterisé sur la carte en clip audio ; exporter en FLAC ou MP3 (il faudrait
  une dépendance). Notés.
* D'autres opérations par lots que le volume : le cadre les accueillera.

**Anti-buts** — ce qui ferait de ce chantier un échec même s'il « marche »

* Un morceau écrit qui ne sonne pas comme l'écoute du studio.
* Un mixage existant — ton brouillon — changé ou perdu sans que ce soit dit.
* Un lot qui abîme un preset au-delà de son volume, ou sans retour possible.
* Une console devenue trop lente pour mixer en écoutant.
* Deux masterings qu'on confond : ne plus savoir ce qui part sur la machine.
* Quoi que ce soit écrit sur ta carte sans plan montré.

## 3. Contraintes

Celles de la refonte, inchangées : tout en français (docstrings, commentaires, essais) ;
chaque texte visible par `tr()`, traduit dans `i18n/en/` ; chaque commande expliquée (aide) et
citée dans les deux manuels ; deux niveaux, simple et avancé ; de 980 × 640 à 1 920 px sans
barre horizontale ; chaque écran regardé en PNG ; les essais **cliquent** ; chaque correctif
retiré une fois ; rien sur le format du Deluge sans l'avoir mesuré sur la carte ou lu dans le
firmware de la machine ; rien n'est écrit sur la vraie carte par mes outils ; les essais sur la
machine attendent ton accord ; pas de commit sans ta demande. Je ne peux pas écouter : le son
se prouve par des mesures et par l'égalité de deux calculs.

## 4. Les approches

### 4.1 Garder le mixage sur le Deluge

| | Approche | Ce qu'elle donne | Ce qu'elle coûte |
|---|---|---|---|
| a | **Traduire à l'écriture** : la console reste un traitement à part ; à l'écriture, chaque réglage est converti au plus proche réglage de la machine, et l'écart est mesuré | peu de code touché | deux sons — celui du studio et celui de la machine — à réconcilier ; impossible quand le son se sert déjà de son passe-haut ou de son écho (40 % et 73 % de tes presets) |
| b | **La console règle les réglages de la machine** : chaque bouton est un réglage de l'instrument du Deluge ; l'écoute les rend par le calcul du firmware | un seul son ; l'égalité entre l'écoute et le morceau écrit se **prouve** par un essai ; le bouton montre le même nombre que l'écran de la machine | le moteur de mixage du chantier 2 est repris ; la bande médium et la réverbération du studio s'en vont |
| c | **Poser l'audio** : écrire le fichier fini sur la carte, dans un morceau qui le joue | le son exact du master | ce n'est plus un morceau qu'on peut reprendre sur la machine |

**Choisie : b.** Tu composes sur le Deluge et tu y reviens ; ce que tu règles doit s'y
retrouver sous les mêmes boutons. (a) ne tient pas devant tes propres sons. (c) reste une
bonne idée à côté — notée, pas faite.

### 4.2 Le rouleau

Une **fenêtre à part** (choisie : c'est ce que tu proposes ; elle se met en plein écran, ou sur
un second écran, et l'atelier reste visible), plutôt qu'agrandir le rouleau sur place (il
prendrait la place de la grille du morceau, qu'on veut garder en vue) ou qu'un mode plein
écran sans fenêtre.

### 4.3 Les lots

**Depuis les listes** (choisie) : le filtre, c'est celui de la page — la recherche et la
catégorie qu'on a déjà sous les yeux, ou les lignes choisies. Une page « Lots » à part
demanderait de redire ce filtre ailleurs.

### 4.4 Le mastering du fichier

Une **chaîne en modules** que l'on parcourt dans l'ordre, chacun avec sa mesure, sa
proposition et son écoute avant/après, plus un bouton qui propose la chaîne entière (choisie) ;
plutôt qu'ajouter des boutons au panneau actuel (plus puissant, pas plus guidé), ou qu'un
bouton unique « masteriser » (guidé, mais on n'y apprend rien et on n'y règle rien).

## 5. Partie A — le grand rouleau

### 5.1 La fenêtre

* **[Agrandir]** — un pad dans le coin du rouleau de l'atelier (et F11) — ouvre
  l'**éditeur de clip** : une fenêtre à part, non modale, qu'on agrandit à volonté (elle
  retient sa place et sa taille). L'atelier reste utilisable derrière elle.
* Elle montre **le clip choisi dans l'atelier** et le suit : changer de piste ou de clip dans
  la grille du morceau change ce qu'elle montre. Ce qu'on y dessine se voit aussitôt dans
  l'atelier, et inversement : c'est le même clip, [Défaire] vaut pour les deux.
* En tête : le pad et le nom de la piste, la lettre du clip, sa longueur ; [Écouter le clip],
  [En boucle], [Avec le morceau] (les commandes de l'atelier, au même état) ; [Défaire],
  [Refaire] ; le pinceau des conditions (avancé) ; le grossissement (hauteurs, temps) et
  [Tout voir].
* Au pied : sous la souris, **le nom de la note et sa place** (« Mi 3 · mesure 2, temps 3 ») ;
  [Octave −], [Octave +].
* Échap ferme la fenêtre ; espace écoute ou arrête.

### 5.2 Le rouleau qui défile

`ClipView` gagne un mode défilant (`set_scrollable`) : chaque hauteur a une taille fixe
(18 px par défaut, de 10 à 36), et le rouleau montre **tout le clavier** (do −2 à sol 8) ; une
batterie montre toutes ses rangées (34 px, de 20 à 60). Le temps tient dans la largeur par
défaut, et se grossit (jusqu'à 64 px le pas).

* La molette défile en hauteur ; Maj+molette, dans le temps ; Ctrl+molette grossit les
  hauteurs, Ctrl+Maj+molette le temps. Deux barres de défilement, à droite et en bas.
* Le clavier (à gauche), les numéros de mesure (en haut) et la bande des forces (en bas)
  restent en place quand le reste défile.
* À l'ouverture, les notes du clip sont au milieu ; un clip vide s'ouvre autour du do 3.
* Tirer une note vers un bord fait défiler ; pendant l'écoute, la vue suit la tête de lecture
  quand le temps dépasse la largeur.

Dans le code : la géométrie rend une grille **virtuelle** (plus grande que la vue, décalée du
défilement) et le tracé est rogné à la vue ; les formules d'aujourd'hui valent telles quelles,
le rouleau de l'atelier (non défilant) ne change pas d'un pixel.

### 5.3 Les gestes — dans les deux rouleaux

| Geste | Effet |
|---|---|
| clic sur une case vide | pose une note (une croche) — inchangé |
| tirer depuis une case vide | pose une note de la longueur tirée — inchangé |
| clic sur une note, sans bouger | la retire — inchangé |
| **tirer une note** | la déplace, en temps et en hauteur, calée sur la double croche |
| **tirer le bord droit d'une note** | change sa longueur |
| clic droit sur une note | sa force : fort, moyen, doux — inchangé |
| **tirer une barre de la bande des forces** | la force exacte, de 1 à 100 |
| **clic sur une touche du clavier** | fait entendre la note, avec le son de la piste |

Les règles de la machine tiennent : deux notes de même hauteur ne se chevauchent pas (la
note déplacée ou rallongée s'arrête où commence la suivante), une piste à une voix ne garde
qu'une note à la fois. Dans `core/atelier.py` : `move_note`, `resize_note`,
`set_note_velocity`.

## 6. Partie B — les lots

### 6.1 Ce que fait un lot

Un **décalage de volume**, en décibels (de −12 à +12, par demi-décibel) : chaque fichier garde
son écart avec les autres — « tout suit proportionnellement ». Ou, au choix, **un même
cran** pour tous (0 à 50). Sur :

* les **presets de synthé** affichés ou choisis (page Synthés) ;
* les **kits** affichés ou choisis (page Kits) — le volume du kit entier ;
* les **morceaux** affichés ou choisis (page Morceaux) — deux décalages, un pour leurs pistes
  de synthé, un pour leurs pistes de kit.

« Affichés » : ce que la liste montre sous la recherche et la catégorie en cours — c'est le
filtre. « Choisis » : les lignes sélectionnées (la liste accepte désormais plusieurs lignes).

La loi est celle de la machine : le volume va de 0 à 50, et le niveau suit `(cran / 25)²` —
40 dB par décade. Un décalage de −6 dB ramène un cran de 40 à 28,3 ; la valeur s'écrit exacte,
la machine affiche le cran le plus proche. Ce qui dépasserait 50 bute, et le plan le dit.

### 6.2 Le plan, l'écriture, le retour

* **[Volume par lots…]** (niveau avancé) ouvre une fenêtre : sur quoi (« les 37 presets
  affichés — catégorie Basse »), quoi (le décalage ou le cran), et **l'aperçu** : chaque
  fichier, son cran avant et après, et ce qui lui arrive d'autre (« bute au maximum »,
  « volume automatisé : laissé », « illisible : laissé »).
* **[Appliquer]** écrit sur la copie de travail (ou la carte) : pour chaque fichier, une copie
  de l'original rangée hors de la carte (`lots/<date>/` dans le dossier de l'application),
  puis **le seul volume** changé dans le texte du fichier — rien d'autre n'est récrit —, puis
  une relecture : le fichier doit se lire, et ne différer de l'original que par ce volume.
  Sinon l'original est remis, et c'est dit.
* **[Annuler le dernier lot]** remet les originaux — fichier par fichier, et seulement ceux
  qui n'ont pas changé depuis le lot.
* Les dix derniers lots sont gardés.

Dans le code : `core/batch.py` (sans Qt : `plan`, `apply`, `undo`, le journal) ;
`ui/batchdialog.py` ; un bouton sur les trois pages. Où le volume est écrit — preset, kit,
chaque clip d'un morceau, chaque dialecte de firmware — se **mesure d'abord** sur la copie
fantôme de la carte.

> **Corrigé à la réalisation (28 novembre).** Les **morceaux ne sont pas écrits** : cette
> conception oubliait la règle de l'application — un morceau n'est jamais réécrit (SPEC §0).
> Le bouton est sur deux pages, Presets et Kits ; le cœur relève et prévoit un lot de
> morceaux, la fenêtre sait le montrer, et `apply` le refuse. Les écrire — en place avec la
> même preuve, ou en versions neuves — est une question posée à l'utilisateur
> (`ameliorations.md` §3.6). Ajouté en chemin : un [Annuler] pendant l'écriture et
> l'annulation ; la ligne de journal écrite *avant* le fichier ; une annulation qui se
> reprend. Le contrat tel qu'il est : SPEC §4.62 et §5.44.

## 7. Partie C — le mixage est celui du Deluge

### 7.1 Le principe

La console de l'étape Mixer ne traite plus le son à part : **chaque bouton est un réglage de
l'instrument du Deluge**, celui qu'on tournerait sur la machine. Le studio le fait entendre en
recalculant la piste comme le firmware (`core/render.py`, le chemin d'écoute vérifié contre la
machine) ; [Écrire le morceau] l'écrit tel quel. L'écoute et le morceau écrit sortent **du
même calcul** : un essai rend les pistes depuis le projet, puis depuis le morceau écrit, et
exige l'égalité.

```
pistes rendues comme le firmware (réglages de la console compris)
    → niveau, place (en direct)  → somme → marge
    → MASTER DU DELUGE : compresseur maître, saturation de la sortie      ← ce que joue la machine
    → MASTER AUDIO : nettoyage, égaliseur, dynamique, chaleur, largeur, limiteur   ← le fichier
```

### 7.2 La tranche

| Bouton | Réglage de la machine | Synthé | Kit |
|---|---|---|---|
| Niveau (curseur) | volume | le son | l'étage du kit |
| Place | panoramique | le son | l'étage du kit (neuf) |
| Passe-haut | fréquence du passe-haut | le son | l'étage du kit |
| Grave, Aigu | égaliseur | le son | l'étage du kit |
| Compression | seuil du compresseur | le son | l'étage du kit |
| Pompe | profondeur du sidechain | câble sidechain → volume | volume de sidechain du kit |
| Réverb. | envoi vers la réverbération | le son | l'étage du kit |
| Écho | quantité d'écho | le son | l'étage du kit |

* **Le bouton montre la valeur du son** — celle que la machine affichera : « Réverb. 12 ». Tant
  qu'on n'y touche pas, la tranche ne dit rien (`None` : « tel que le son le porte ») ; dès
  qu'on le tourne, elle porte la valeur voulue. Sous le nombre, ce qu'il veut dire (« ≈ 180 Hz »).
* Niveau avancé : les fréquences du grave et de l'aigu ; le taux, l'attaque et la relâche du
  compresseur ; le temps de l'écho.
* **La pompe** a besoin d'une source : les rangées du kit qui envoient déjà au sidechain
  gardent leur envoi ; s'il n'y en a aucune, la grosse caisse l'envoie. Sans batterie, le
  bouton est éteint et le dit.
* **Le médium** s'en va, et avec lui les deux retours du studio : la réverbération et l'écho
  qu'on entend sont ceux de la machine. Une piste MIDI ou CV ne sonne pas sur le Deluge : sa
  tranche ne garde que le niveau et la place, « sur l'ordinateur seulement ».
* Niveau et place restent **en direct** dans le moteur (un curseur ne recalcule rien) ; les
  autres boutons recalculent la piste — ses effets seulement, pas ses voix, quand le réglage
  vit après les voix (égaliseur, envois, pompe, compression) : quelques dizaines de
  millisecondes sur une boucle. Le passe-haut d'un synthé vit dans ses voix : une demi-seconde.

### 7.3 Le master du Deluge

Ce que la machine porte pour le morceau entier, et rien d'autre :

* **la marge** (comme aujourd'hui : elle se reporte dans le volume des pistes) ;
* **le compresseur maître** — au niveau simple un seul bouton, « Colle » ; au niveau avancé
  ses six réglages (seuil, taux, attaque, relâche, filtre de détection, dosage) ;
* **la réverbération du morceau** — taille, amortissement (avancé : largeur).

Un morceau ouvert depuis la carte arrive avec **les siens** (son compresseur, sa
réverbération) ; un morceau composé ici, avec ceux d'un morceau neuf.

### 7.4 Ce qu'il faut au calcul

* **L'étage du kit** (`GlobalEffectableForClip`) : passe-haut et passe-bas, égaliseur, écho,
  envoi vers la réverbération, panoramique, volume de sidechain, compresseur — dans l'ordre du
  firmware. Aujourd'hui seul son volume est rendu.
* **Le compresseur d'un instrument** (`RMSFeedbackCompressor::renderVolNeutral`) — celui du
  morceau est déjà rendu, c'est la même classe.
* **La réverbération réglable** : `render_parts` la prend en argument au lieu d'une constante.
* **Deux étages de cache** : les voix d'une piste d'un côté, ses effets de l'autre — un bouton
  qui ne touche qu'aux effets ne recalcule pas les voix.

### 7.5 Le guide, les brouillons, l'écriture

* **Le guide** garde ses cinq points ; ses propositions parlent les unités de la machine (une
  pompe à 20, un passe-haut à 12) et ses seuils sont repassés au banc des 66 morceaux.
  « Tel quel » et « Avec… » restent sans attente : les deux versions de la piste sont
  rendues une fois.
* **Un brouillon d'avant** garde son mixage : niveaux et places à l'identique ; passe-haut,
  grave, aigu, compression, pompe et envois convertis au plus proche réglage de la machine ;
  le médium retiré. Le guide le dit une fois, à l'ouverture.
* **L'écriture** : un morceau neuf ou rebâti porte tout. Pour un morceau de la carte, un
  mixage à reporter le fait **rebâtir** (c'est déjà la règle quand un volume a changé), et le
  plan dit pourquoi ; décocher [Reporter le mixage sur le Deluge] garde l'écriture d'avant.
  Le plan liste, piste par piste, chaque réglage qui change (« Basse : volume 50 → 25,
  passe-haut 0 → 12, pompe 0 → 20 »).

## 8. Partie D — le master audio

### 8.1 Deux masterings à l'écran

L'étape Masteriser a **deux volets** :

* **« Sur le Deluge »** — le master du Deluge (§7.3). Une phrase en tête : « Ces réglages
  partent avec le morceau. »
* **« Fichier audio »** — la chaîne ci-dessous. « Ces réglages ne sont que dans le fichier
  exporté. »

Le volet choisi règle aussi **l'écoute** : sur le premier on entend ce que jouera la machine,
sur le second ce que sera le fichier. Un interrupteur « Écoute : Deluge | Fichier » le redit à
l'étape Mixer et à l'étape Sortir, où chaque sortie nomme ce qu'elle contient.

### 8.2 La chaîne

Elle part de la sortie du Deluge, ou du mélange net (le choix « Couleur » d'aujourd'hui).

| Module | Ce qu'il fait | Réglages (simple ; avancé) |
|---|---|---|
| **1. Nettoyer** | retire l'infra-grave ; passe le grave en mono | passe-haut ; « grave mono sous » |
| **2. Égaliser** | quatre bandes : grave, bas-médium, haut-médium, aigu | un gain par bande ; fréquences et largeurs |
| **3. Dynamique** | compresseur à trois bandes, puis la colle | un bouton par bande, la colle ; les deux fréquences de coupure |
| **4. Chaleur** | une saturation douce | la quantité |
| **5. Largeur** | resserre ou élargit, sans toucher au grave | la largeur |
| **6. Niveau** | limiteur à crête vraie, vers la destination | la destination, le niveau poussé ; le plafond |

### 8.3 L'assistant

Chaque module se présente de la même façon : **ce qui est mesuré** (« le grave du morceau
est en stéréo sous 120 Hz »), **ce qu'il propose** et pourquoi, **[Écouter avant / après]**,
**[Garder]**. On les parcourt dans l'ordre ; un module réglé ou jugé sans objet se coche.

* **[Proposer un mastering]** remplit toute la chaîne d'après les mesures du morceau, sa
  destination et — s'il y en a un — le morceau de référence, à trois forces : léger,
  équilibré, appuyé. C'est une proposition : elle s'écoute avant de se garder, et [Défaire]
  la rend.
* **L'écoute à niveau égal** : « avant » est ramené au niveau d'« après ». Plus fort paraît
  toujours meilleur ; à niveau égal on entend ce que le mastering change vraiment.
* **Les écoutes de contrôle** : [Mono], [Petit haut-parleur] (un téléphone : rien sous
  150 Hz, rien au-dessus de 6 kHz, en mono).

### 8.4 Ce qu'on voit

* Le spectre du morceau, sa cible et sa tolérance, la courbe de l'égaliseur par-dessus ;
* **le niveau dans le temps** : le niveau court du morceau entier, section par section,
  contre la cible — on voit que le refrain porte plus que l'intro ;
* ce que retiennent chaque bande du compresseur et le limiteur ;
* la corrélation gauche-droite ; les chiffres d'avant et d'après, côte à côte.

### 8.5 Le guide

Un point pour le master du Deluge — **la sortie** (elle sature, ou la marge est trop grande) —
et six pour le fichier : **le grave, la couleur, la dynamique, la largeur, le niveau, les
crêtes**. Le ruban dit les deux : « Deluge prêt · fichier −14,1 LUFS ».

### 8.6 Sortir

[Exporter le morceau fini…] écrit le fichier **avec** le master audio ; [Écrire le morceau]
écrit le morceau **avec** le mixage et le master du Deluge. Chaque plan nomme ce qu'il
contient et ce qu'il ne contient pas.

## 9. Ce qui bouge dans le code

| Fichier | Changement |
|---|---|
| `ui/widgets/atelierviews.py` | `ClipView` : mode défilant, déplacer, rallonger, forces tirées, touches du clavier |
| `ui/clipeditor.py` | neuf : la fenêtre de l'éditeur de clip |
| `core/atelier.py` | `move_note`, `resize_note`, `set_note_velocity` ; `passage` et `to_song_spec` passent par `delugemix` ; `mix_report` étendu ; brouillons convertis |
| `core/batch.py`, `ui/batchdialog.py` | neufs : les lots |
| `core/delugemix.py` | neuf : de la tranche aux réglages de l'instrument, et retour (lire, poser, décrire) |
| `core/render.py`, `core/dsp.py` | l'étage du kit ; le compresseur d'instrument ; la réverbération en argument ; le cache à deux étages |
| `core/mixer.py` | `Strip` redéfinie ; `DelugeMaster` ; `AudioMaster` ; le moteur ne garde que niveau, place et les deux masters ; l'écoute « Deluge » ou « Fichier » |
| `core/mixdsp.py` | s'en vont : pompe, réverbération, écho du studio ; arrivent : coupures à trois bandes, saturation, grave mono |
| `core/mastering.py` | neuf : ce que l'assistant mesure et propose |
| `core/mixanalysis.py`, `core/guide/mixing.py` | mesurent et proposent dans les unités de la machine ; les points du mastering |
| `core/songwriter.py`, `core/daw.py` | le compresseur maître et la réverbération du morceau lus et écrits |
| `ui/widgets/console.py`, `ui/pages/atelier.py` | la console, les deux volets du mastering, l'assistant |
| `ui/pages/synths.py`, `kits.py`, `songs.py` | [Volume par lots…], plusieurs lignes choisies |
| `ui/aide.py`, `docs/manuel.*.md`, `i18n/en/` | suivent chaque commande |
| `tests/` | suivent ; neufs : `test_batch.py`, `test_delugemix.py`, `test_mastering.py` |

## 10. Vérifier

* La suite entière au vert, sous pytest et sous unittest ; chaque correctif retiré une fois.
* **A** : les gestes éprouvés par de vrais clics ; la fenêtre rendue en PNG (1 440 × 900,
  980 × 640, synthé et batterie, français et anglais).
* **B** : sur une **copie** de la carte fantôme, un lot sur tous les presets, tous les kits,
  tous les morceaux, puis son annulation : après le lot, chaque fichier ne diffère que par
  son volume ; après l'annulation, chaque fichier est l'original, octet pour octet.
* **C** : l'égalité de l'écoute et du morceau écrit, sur le banc des 66 morceaux et sur ton
  brouillon, réglages de console tirés au hasard ; l'étage du kit et le compresseur
  d'instrument contre les formules du firmware ; le temps d'un geste de console, mesuré ; ton
  brouillon converti, son niveau avant et après.
* **D** : chaque module contre sa réponse calculée ; l'assistant sur le banc — il ne dégrade
  pas un morceau déjà équilibré, il ramène un morceau déséquilibré dans la tolérance ; ton
  brouillon mené du neutre au fichier par les seules propositions, chiffres consignés.
* Les étapes Mixer, Masteriser et Sortir rendues aux trois tailles, deux niveaux, deux
  langues, comparées par programme à celles d'avant.

## 11. Ce qui reste ouvert

* **L'oreille.** Que la proposition de l'assistant *sonne* bien, que la chaleur soit belle :
  c'est toi qui le diras.
* **La machine**, avec ton accord : un morceau écrit avec tout son mixage — passe-haut, grave
  et aigu d'un kit, compression, pompe, envois, compresseur maître — doit sonner sur le Deluge
  comme dans le studio. L'étage du kit et le compresseur d'instrument sont rendus d'après le
  code du firmware ; ils n'ont jamais été comparés à un enregistrement de la machine.
* Le sens de « programmes » dans la demande des lots : presets ou morceaux — les deux sont
  servis.

## 12. Décisions prises pour toi

1. Quatre parties dans l'ordre A, B, C, D : d'abord ce qui gêne tous les jours et la demande
   de l'utilisateur, puis le fond.
2. **La console règle les réglages de la machine** (approche b) : un seul son, une égalité
   prouvée, les mêmes nombres que sur l'écran du Deluge.
3. La bande médium, la réverbération et l'écho du studio quittent la console : ce que la
   machine n'a pas n'est plus à l'étape Mixer. Si c'est une erreur : ils reviendraient comme
   traitements « fichier seulement », dans le master audio.
4. Un bouton de console montre la valeur **du son**, dans l'unité de la machine ; tant qu'on
   n'y touche pas, le son reste tel quel.
5. La marge continue de se reporter dans le volume des pistes, pas dans le volume du morceau
   (qui déplace le seuil du compresseur maître).
6. Un mixage à reporter sur un morceau de la carte le fait rebâtir.
7. Un brouillon d'avant est converti, le médium retiré, et le guide le dit.
8. L'éditeur de clip est une fenêtre non modale qui suit le clip choisi dans l'atelier.
9. Un clic sur une note la retire toujours ; c'est en la **tirant** qu'on la déplace.
10. Les lots partent des listes ; le filtre est celui de la page ; l'écriture ne touche que le
    volume, dans le texte du fichier, et garde l'original hors de la carte.
11. Les lots vivent au niveau avancé.
12. Le master audio est une chaîne de six modules parcourue avec un assistant ; l'écoute
    avant/après se fait à niveau égal.
13. Le volet du mastering qu'on regarde règle ce qu'on entend.
14. Export en WAV seulement, comme avant.
