# Le studio accompagné — conception

**25 novembre 2026.** Document de conception de la refonte demandée les 24 et 25 novembre.
Il fixe le cadre des trois chantiers et décrit le premier en détail. Les deux suivants
recevront le leur au moment de les ouvrir. `SPEC.md` et `REPRISE.md` restent les documents
d'autorité : chaque chantier terminé y verse ses contrats et ses mesures.

Les maquettes validées sont dans `.superpowers/brainstorm/1631-1795560101/content/`
(`espace-creation.html`, `guide-et-dessin.html`) — hors de git.

---

## 1. Pourquoi

Ce que l'utilisateur a dit, dans ses mots :

* « Retravaille entièrement l'interface utilisateur. Je souhaite que le logiciel soit le plus
  intuitif possible. Les graphismes doivent être parmi ce qui se fait de mieux en respectant
  le thème original. La partie génération et création de morceau doit être très puissante en
  gérant toutes les étapes de création d'une musique électronique moderne, le tout accompagné
  du Deluge. »
* « Pour l'instant le logiciel me sert à composer des modèles que je retravaille derrière, à
  trouver l'inspiration. Mais je souhaite qu'il devienne suffisamment puissant pour en sortir
  un morceau complet, bien mixé et masterisé, dont la composition a été faite à l'aide du
  Deluge. Je compose en voyage mais mes morceaux ne sont jamais finis sur le Deluge. Mon PC et
  Noctiluca sont là pour combler ce vide. »
* Ce qui l'arrête devant une boucle : « Le manque d'inspiration, et je suis débutant en
  musique électronique, donc je ne connais pas toutes les techniques. J'ai besoin d'être
  accompagné dans la création de ma musique. »
* Sur le guide : « une intelligence capable de détecter les anomalies dans la composition et
  de proposer des corrections, suffisamment compétente pour faire la différence entre une
  erreur et un choix délibéré du compositeur », appuyée « sur des morceaux déjà composés et
  sur la théorie musicale ».

Ce que la carte dit (mesuré le 24 novembre sur la copie de travail, 56 morceaux) :

| mesure | valeur |
|---|---|
| morceaux d'une seule section | 43 |
| morceaux de trois clips au plus | 42 |
| morceaux sans clip de plus de quatre mesures | 45 |
| format des morceaux | 40 en 3.0.4, 11 en c1.2.1, 5 en c1.3.0 |
| notes hors de la gamme enregistrée | 166, dans 10 morceaux |
| … dont celles qui tiennent toutes dans une autre gamme | 8 morceaux sur 10 |
| notes qui restent à examiner | 5 (SONG038, SONG047) |
| erreur de jeu nette | aucune trouvée |

Ses morceaux sont des boucles ; la gamme du Deluge y est restée à son réglage d'usine (do
majeur) ; ce qui ressemble à des fautes n'en est presque jamais. Le vide à combler va de la
boucle au fichier audio fini, et celui qui le traverse débute.

## 2. Buts, non-buts, anti-buts

**Buts**

1. Un seul écran pour faire un morceau, de la boucle du Deluge au fichier fini, où l'on sait
   toujours quoi faire ensuite.
2. Un guide qui lit le morceau, dit ce qui manque et ce qui accroche, propose, fait entendre
   avant de changer, et explique : on apprend les techniques en les entendant.
3. Un morceau du Deluge ouvert dans le studio **garde ses sons**, quel que soit son format, et
   revient au Deluge en nouvelle version.
4. Un dessin au niveau des meilleurs logiciels de musique, dans l'identité du guide du Deluge
   (pads, treillis, OLED, or).
5. Un morceau mixé et masterisé qui sort en fichier audio (chantier 2).

**Non-buts**

* Refaire un DAW : pas d'enregistrement audio, pas de greffons, pas de piste audio libre.
* Remplacer le Deluge : la composition s'y fait ; le studio développe et finit.
* Corriger à la place de l'utilisateur : rien ne change sans son clic.

**Anti-buts** — ce qui ferait de la refonte un échec même si elle « marche »

* Un guide qui normalise : signaler comme faute ce qui fait le caractère d'un morceau.
* Une puissance qui se paie en complexité : un écran qu'un débutant n'ose pas toucher.
* Un morceau du Deluge abîmé, ou des sons remplacés sans le dire.
* Des commandes de l'atelier actuel perdues en route.

## 3. Contraintes

* **Non-destruction** (SPEC §0) : aucune écriture sur la carte sans plan montré et confirmé ;
  un morceau existant n'est jamais réécrit en place, toute sortie est un fichier nouveau.
* **Mesurer avant de croire** : rien sur le format du Deluge ne se code sans mesure sur la
  carte ; ce qui écrit du neuf dans un morceau attend un essai sur la machine, avec son accord.
* **Deux langues** : tout texte passe par `tr()` ; anglais dans `delugeapp/i18n/en/`.
* **Chaque commande s'explique** (`ui/aide.py`) et **se cite dans le manuel** (fr et en).
* **Les tests cliquent** ; un correctif se vérifie en le retirant.
* **Regarder l'interface** : chaque écran rendu en PNG à 1 440 et à 980 px, défilé.
* **De 980 × 640 à 1 920** sans barre horizontale.
* **Hors ligne, sans dépendance lourde** : le guide tourne sur la machine de l'utilisateur,
  sans réseau ni clé ; ses résultats sont reproductibles.
* **Qt seul** : le dessin se fait au `QPainter` ; rien de ce qui est maquetté ne suppose un
  moteur web.
* Les commits se font à sa demande.

## 4. Approches

### 4.1 La forme de l'écran

| | forme | ce qu'elle donne | ce qu'elle coûte |
|---|---|---|---|
| A | le parcours guidé : l'atelier actuel porté à sept étapes, un écran par étape | on ne se perd pas ; le moins de travail | on ne voit jamais le morceau entier ; chaque retour du mixage à la structure est un changement d'écran ; le guide se réduit à une phrase |
| B | le studio complet : pistes, ligne de temps, console, inspecteur, tout à la fois | rien n'est caché | la page blanche ; c'est refaire Live, où ses morceaux ne se finissent pas non plus |
| **C** | **le studio accompagné** : le morceau toujours visible, un plan de travail qui change avec l'étape, un guide qui regarde le morceau | guidé et puissant ; un seul repère, celui de la grille du Deluge | le plus gros chantier |

**Choisie par lui : C** (maquette vue le 24 novembre : « La C est très bien, je valide »).

### 4.2 L'intelligence du guide

| | approche | pourquoi oui, pourquoi non |
|---|---|---|
| 1 | des règles de théorie seules | transparentes, mais aveugles au style : 166 fausses alertes sur sa carte |
| **2** | **lire le morceau, puis juger : règles, motifs, habitudes de l'utilisateur, seuils étalonnés sur des morceaux existants** | hors ligne, reproductible, mesurable ; c'est ce qu'il a décrit |
| 3 | un grand modèle de langage en ligne | explique bien, mais demande un réseau, une clé et un coût par analyse à chaque utilisateur de Noctiluca, et ne répond pas deux fois pareil |

**Retenue : 2** (ma décision ; il a validé la voix du guide sur la maquette du 25 novembre).
La 3 reste possible plus tard comme avis complémentaire, jamais comme cœur.

### 4.3 La construction

| | approche | pourquoi oui, pourquoi non |
|---|---|---|
| a | une page neuve écrite à côté de l'atelier, qui le remplace à parité | propre, mais 4 500 lignes de logique à réécrire et 190 tests à refaire d'un coup |
| **b** | **transformer la page Atelier en place : ses commandes gardent leur nom et leur logique, leur maison change** | les 190 tests qui cliquent protègent chaque geste pendant le déménagement |

**Retenue : b** (ma décision). La clé interne reste `Atelier`, comme le nom français de la
page (« Studio » en anglais, déjà) : adresses, aide, manuel et brouillons ne bougent pas.

## 5. Le cadre : trois chantiers

| | chantier | à la fin |
|---|---|---|
| 1 | **Le studio et son guide, de l'idée à la structure** | on ouvre une boucle du Deluge, on en sort un morceau structuré, renvoyé au Deluge en nouvelle version |
| 2 | **Mixer, masteriser, sortir** | un fichier audio fini : moteur de mixage en temps réel, console, chaîne de mastering, mesure du niveau |
| 3 | **Le reste de l'application dans le nouveau dessin** | cinq espaces au lieu de douze pages (Accueil, Studio, Sons, Deluge, Réglages), la barre du haut et la colonne refaites, le manuel refait |

Ordre validé par lui le 25 novembre. Raison : 43 de ses 56 morceaux butent d'abord sur le
développement, et la console a besoin du studio pour exister.

Les six étapes du studio existent dès le chantier 1 ; **Mixer** n'y a que les volumes des
pistes et **Masteriser** attend le chantier 2.

---

## 6. Chantier 1 — le studio et son guide

### 6.1 L'écran

```
┌────────────────────────────────────────────────────────────────────────────┐
│ barre du haut de la fenêtre (inchangée au chantier 1)                      │
├──────┬─────────────────────────────────────────────────────────────────────┤
│      │ ▶ ■ ⟲   Cool1 · 108 BPM · sol majeur          ↶ ↷   [Morceau ▾]     │ barre du morceau
│      │ ①Idée ──── ②Développer ──── ③Structurer ── ④Mixer ── ⑤Master ── ⑥Sortir │ étapes
│ col. ├──────────────────────────────────────────────────┬──────────────────┤
│      │ LE MORCEAU      pistes × sections, clips dessinés │ LE GUIDE         │
│      │                                                   │ ce qu'il entend  │
│      ├───────────────────────────────────────────────────┤ ce qu'il relève  │
│      │ PLAN DE TRAVAIL   (change avec l'étape)           │ ce qu'il propose │
│      │                                                   │ ensuite : …      │
└──────┴───────────────────────────────────────────────────┴──────────────────┘
```

**La barre du morceau** remplace l'en-tête à treillis de la page : lecture, arrêt, boucle ;
le nom et le résumé du morceau ; défaire, refaire ; un menu **Morceau** (ouvrir un morceau
du Deluge, brouillons).

**Les étapes** (`StageRibbon`) : six pads reliés par une trace dorée. Chacun dit où il en est
d'une ligne (« 3 points à voir », « 6 sections · 2 min 22 », « à faire »). Toutes s'ouvrent
d'un clic, dans le désordre si l'on veut. Leur couleur : ambre, vert, bleu, violet, magenta,
cyan ; les commandes de l'écran prennent celle de l'étape affichée.

**Le morceau** (`SectionMatrix`, enrichie) reste visible à toutes les étapes :

* une rangée par piste — pad d'écoute (clic : muette), nom et son, **M** et **S** ; un clic
  sur le nom **choisit la piste** ;
* une colonne par section ; chaque case montre **les notes du clip en miniature** et sa lettre ;
* la tête de lecture ; la section choisie ; une colonne en pointillé invite à la suite tant
  que le morceau n'a qu'une section ;
* le geste d'un clic sur une case dépend de l'étape, et la ligne d'aide sous la grille le dit :
  à **Structurer** il change le clip joué (comme aujourd'hui), ailleurs il **ouvre le clip**
  dans le plan de travail. Le clic droit garde son menu partout.

**Le plan de travail** — ce que montre chaque étape :

| étape | plan de travail | vient de |
|---|---|---|
| 1 Idée | deux portes : une boucle du Deluge (les derniers morceaux reçus en tête), ou un modèle selon un genre (genre, tempo, tonalité, parties, accords) | étape Style |
| 2 Développer | la piste choisie, deux volets : **Notes** (clips de la piste, rouleau ou grille, variations, outils fins) et **Son** (écouter, autre son, choisir sur la carte, modifier, variantes, kit) | étapes Clips et Sons |
| 3 Structurer | la section choisie : nom, durée, écouter, ajouter, dupliquer, déplacer, montée du filtre, structure du genre | étape Structure |
| 4 Mixer | une tranche par piste : volume, muet, solo (le reste au chantier 2) | nouveau, sur le volume existant |
| 5 Masteriser | ce qui viendra, dit en clair | chantier 2 |
| 6 Sortir | écrire sur la carte, compléter, voir dans Morceaux, le Deluge, exports MIDI et audio | étape Deluge |

**Le guide** (`GuidePanel`), colonne de droite de 320 px, repliable en une languette ; sous
1 100 px de page il s'ouvre par-dessus le plan de travail au lieu de le pousser.

Les deux niveaux, simple et avancé, restent : ils règlent la densité des outils fins.

### 6.2 Le dessin

Règles tirées de la maquette validée :

* **Des surfaces, pas des cadres** : trois tons (`#10141B`, `#161B24`, `#1D2430`), un filet
  clair d'un pixel en haut de chaque zone, rayon 14 ; plus de boîte dans une boîte.
* **Un héros par étape**, dessiné à la main et vivant : la grille du morceau, le rouleau, la
  console ; la tête de lecture et les niveaux bougent.
* **La couleur porte du sens** : une teinte par piste (celles des parties), une par étape,
  l'or pour ce que propose le guide, l'ambre pour ce qu'il demande d'écouter, le vert pour ce
  qu'il reconnaît voulu, le rouge pour l'erreur probable, le cyan pour un réglage.
* **Les signatures du guide du Deluge** : pads à halo, traces dorées entre les étapes, écran
  OLED, capitales espacées pour les titres.
* Le rouleau a un vrai clavier ; la tonique y est dorée, les notes de la gamme plus claires ;
  une autre piste s'y montre **en fantôme** ; ce que le guide désigne y est cerclé d'ambre.

Widgets neufs (`ui/widgets/studio.py`) : `Zone`, `StageRibbon`, `SongBar`, `GuidePanel` et ses
cartes, `VerdictChip`, `MixStrip`. `ClipView` et `SectionMatrix` évoluent sans changer de
signaux.

### 6.3 Un morceau du Deluge garde ses sons

**Constat** (lu dans le code, vérifié sur SONG047) : `atelier.from_song` donne à chaque piste
le preset *de la carte* qui porte son nom, et `listen_sounds` remplace par un son généré tout
son introuvable — donc tout son sans nom, ou retouché dans le morceau. `daw.clip_sound`, lui,
rend le son du morceau tel que la machine le joue (instrument et réglages du clip réunis).

**Ce qui change**

* `from_song` prend le son de chaque piste **dans le morceau** (`daw.clip_sound` sur son
  premier clip) : `track.preset` pour un synthé, `track.kit` pour un kit. Le nom d'un son sans
  nom est celui de la piste. Mesuré : sur les 56 morceaux, aucun n'a deux instruments de même
  clé et aucun clip ne reste sans piste.
* Un clip venu du Deluge **se retouche** : la règle « déjà sur le Deluge, dupliquez-le » tombe.
* **Trois écritures**, toutes vers un fichier nouveau, plan montré d'abord :

| écriture | quand | ce qu'elle garde |
|---|---|---|
| **retoucher** (`songpatch`, neuve) | des notes changées dans des clips existants, un clip rallongé, ou la gamme réglée, sans rien de neuf — quel que soit le firmware du morceau | l'original octet pour octet, sauf les rangées de notes touchées, la longueur du clip et les attributs de gamme |
| **compléter** (`songinsert`, existante) | morceau c1.2 ou plus : des pistes, des clips, des sections s'ajoutent **après** ce qu'il contient — avec ou sans retouches, que la copie reçoit d'abord | l'original octet pour octet, ses retouches, plus les pistes, clips et sections neuves |
| **récrire** (`songwriter`, existante) | le reste : un ajout à un morceau 3.0.4 ; un son, un volume, une automation ou le tempo changés ; une piste, un clip ou une section du morceau retirés, déplacés ou rejoués autrement | notes, sections, sons repris du morceau ; le plan dit pourquoi il faut récrire |

Le studio choisit l'écriture la plus fidèle qui convient (`atelier.writing_mode`) et le dit
dans le plan (`atelier.writing_notes`). *Révisé le 25 novembre en cours de réalisation :
compléter porte aussi les retouches, au lieu de renvoyer « retouches et ajouts mêlés » à la
récriture — les morceaux qu'il fera désormais sur sa machine (1.3) y gagnent le plus.*

Mesuré sur sa carte : ouverts sans rien y changer, les 56 morceaux n'ont rien à retoucher
(chaque note retrouve son écriture au caractère près) ; une note dessinée se retouche dans
les 56, preuve passée ; une section de plus se complète dans les 16 morceaux c1.2 et 1.3,
et demande la récriture des 40 morceaux 3.0.4.

* **Mesure avant de livrer** : pour chaque morceau de la carte, le rendu de l'original
  (`daw.render_mix`) est comparé à celui de sa récriture ; l'écart de niveau et le résidu vont
  dans `REPRISE.md`. Les réglages de morceau que `songwriter` ne reprend pas encore
  (réverbération, compresseur, swing) sont repris s'ils se mesurent.
* **Attend la machine et son accord** : charger sur le Deluge un morceau 3.0.4 récrit, un
  morceau retouché.

### 6.4 Le guide

Paquet `delugeapp/core/guide/`, sans Qt.

```
reading.py    lire : ton, accords, rôles, motifs, jeu
findings.py   relever : les détecteurs, chacun rend des constats avec leurs preuves
verdict.py    juger : erreur probable, à écouter, voulu, réglage
fixes.py      proposer : les corrections d'un constat, appliquées à une copie pour l'écoute
advice.py     avancer : ce qui manque à l'étape, trois propositions à écouter
memory.py     apprendre : « C'est voulu », par morceau et d'un morceau à l'autre
__init__.py   analyse(project, memory) -> Bilan
```

**Lire** (`Reading`)

* *Le ton entendu* : tonique et mode d'après les notes pondérées par leur durée, la basse
  comptant double ; rendu avec son second choix et sa confiance ; comparé à la gamme
  enregistrée.
* *Les accords* par mesure, sans supposer la gamme.
* *Le rôle* de chaque piste (basse, accords, arpège, mélodie, batterie).
* *Les motifs* de chaque clip : période qui se répète, figure transposée, miroir, note tenue
  en ostinato. **L'unité d'intention est la décision, pas la note** : seize Fa♯ d'un ostinato
  comptent pour un choix.
* *Le jeu* : calé sur la grille ou joué à la main (part des attaques hors grille, vélocités).

**Relever, puis juger** — un constat porte : où (piste, clip, notes), quoi, ses preuves en
clair, sa confiance, ses corrections, le nom du procédé quand c'en est un.

| détecteur | ce qui plaide l'erreur | ce qui plaide le choix |
|---|---|---|
| gamme enregistrée ≠ ton entendu | — (c'est un **réglage**) | toutes les notes tiennent dans une autre gamme |
| note hors du ton | isolée, longue, sur un temps fort, frotte avec une autre piste | répétée dans un motif, figure transposée, note de passage brève entre deux degrés voisins |
| deux versions d'un même degré en même temps (Fa et Fa♯) | une seule décision d'un côté, tout le reste dans l'autre ton | les deux pistes s'y tiennent ailleurs dans le morceau |
| basse hors de l'accord au premier temps | l'accord est net, la basse seule en sort | pédale, basse qui marche |
| effleurement, double déclenchement | bien plus brève que les notes du clip, hors de toute figure, collée à une voisine | elle tombe dans une figure rythmique que d'autres notes jouent |
| note qui glisse hors grille | seule dans un clip calé | le clip entier est joué à la main |
| couture de la boucle | note coupée par la fin du clip, clip qui n'est pas un nombre entier de mesures | — |
| registre | basse au-dessus du médium, deux pistes dans la même octave | — |
| structure (étape 3) | section de 7 ou 9 mesures | — ; « tout joue partout », « une seule section » sont des **propositions**, pas des fautes |

**Les verdicts**

* **Erreur probable** (rouge) — confiance haute : la correction est proposée d'abord.
* **À écouter** (ambre) — le guide fait entendre « tel quel » et chaque correction, donne son
  avis et sa raison, et laisse trancher.
* **Voulu** (vert) — il nomme le procédé (« figure transposée d'un ton », « note de passage »,
  « rythme joué à la main ») : rien à corriger, une chose apprise.
* **Réglage** (cyan) — rien n'est faux dans la musique, un réglage n'a pas suivi.

Les constats « voulu » ne s'affichent que pour ce qu'un contrôle naïf aurait pris pour une
faute : le guide dit *pourquoi il se tait*.

**Avancer** (`advice`) — par étape, ce qui manque et trois propositions à écouter :

* *Développer* : une partie absente (basse, accords, mélodie, batterie) composée sur les
  accords lus dans le morceau ; des variations pour le break et la relance ; une suite de
  quatre accords pour sortir d'une boucle d'une mesure.
* *Structurer* : la structure du genre, les sections qui manquent, les transitions.
* Les propositions viennent des générateurs existants (`accomp`, `variation`, `sketch`),
  accordés au ton et aux accords **lus** dans le morceau.

**Apprendre** (`memory`) — « C'est voulu » range la signature du constat dans le projet
(il ne reviendra pas) et compte le procédé dans `guide.json` du dossier de configuration :
passé un seuil, ce détecteur baisse sa confiance pour cet utilisateur.

**Le savoir**

* La théorie : `core/theory.py`, complété de ce qu'il faut (gammes candidates, qualités
  d'accord hors gamme).
* **Les morceaux existants** servent à *étalonner et à vérifier*, pas à imiter : les seuils
  des détecteurs sont réglés pour se taire sur de la vraie musique. Corpus retenu : Lakh MIDI
  (CC-BY 4.0 pour la collection), dont on ne garde que des comptes — aucune note n'est
  embarquée —, cité dans `packaging/AVIS-DE-TIERS.txt`. mshoxxDB et GigaMIDI sont écartés
  (clauses non commerciales, incompatibles avec la GPL). Si le corpus ne se télécharge pas,
  l'étalonnage se fait sur les morceaux que l'application compose et sur la carte, et
  `REPRISE.md` le dit.
* Ses habitudes : `memory`.

**La compétence se mesure** (`tests/test_guide.py`)

| banc | ce qu'on attend |
|---|---|
| morceaux justes — ceux que l'application compose dans ses 22 genres | aucune « erreur probable » |
| erreurs injectées dans ces morceaux (demi-ton, effleurement, double déclenchement, glissement) | retrouvées, à un taux écrit dans le test |
| procédés injectés (transposition d'une figure, note de passage, ostinato chromatique) | jugés « voulu » |
| cas à la manière de sa carte (basse contre arpège, gamme d'usine, figure déplacée d'un ton, rythme à la main) | le verdict de la maquette |
| sa vraie carte, quand le dossier est là (jamais sur GitHub) | SONG047 « à écouter », SONG050 « réglage », SONG038 « voulu » |

**Dans la page**

* Le guide se refait un instant après chaque geste (`_checkpoint`) ; le calcul reste sous
  50 ms pour un morceau de sa carte, sinon il part dans un fil.
* Écouter une correction : le guide l'applique à une **copie** du projet et fait jouer le
  passage, en contexte ; rien ne change.
* Garder une correction : un geste comme un autre, que [Défaire] rend.
* Le constat choisi s'allume dans le rouleau (notes cerclées, autre piste en fantôme).

### 6.5 Ce qui bouge dans le code

| fichier | changement |
|---|---|
| `core/guide/` | nouveau paquet (6.4) |
| `core/atelier.py` | `from_song` garde les sons du morceau ; clips existants modifiables ; `Project.guide_ok` ; choix de l'écriture |
| `core/songpatch.py` | nouveau : la retouche d'un morceau existant dans une copie |
| `core/songwriter.py` | reprend ce qui se mesure des réglages de morceau |
| `ui/widgets/studio.py` | nouveau : zones, étapes, barre du morceau, guide, tranche |
| `ui/widgets/atelierviews.py` | `ClipView` (clavier, fantôme, marques), `SectionMatrix` (miniatures, sélection, M/S) ; `StepBar` retiré |
| `ui/pages/atelier.py` | la disposition en trois zones ; les commandes gardent leurs noms |
| `ui/pages/dashboard.py`, `ui/mainwindow.py` | les noms d'étapes, les portes |
| `ui/aide.py`, `docs/manuel.*.md`, `i18n/en/` | suivent chaque commande |
| `tests/test_guide.py` | nouveau ; `tests/test_ui.py` et `tests/test_atelier.py` suivent |

Le Générateur garde sa page au chantier 1 ; ses commandes pour le son d'une piste sont déjà
dans le volet Son. Il rejoindra l'espace « Sons » au chantier 3.

**Ce qui doit continuer de marcher sans y penser** : les brouillons déjà rangés sur son
ordinateur se rouvrent (un champ neuf du projet prend sa valeur par défaut, une étape
enregistrée sous son ancien nom — « Clips », « Sons » — mène à l'étape qui la contient) ; les
adresses `Atelier#…` de l'accueil, de l'aide et du manuel arrivent toujours quelque part.

### 6.6 Vérifier

* La suite entière au vert, sous unittest et sous pytest.
* Chaque correctif neuf retiré une fois pour voir son test échouer.
* Les six étapes rendues en PNG à 1 440 × 900 et à 980 × 640, avec son brouillon réel copié
  et avec SONG047 ouvert, regardées une à une.
* Empreintes de sa configuration et de sa carte avant et après chaque essai.

---

## 7. Les chantiers 2 et 3, en bref

**Chantier 2.** Chaque piste est rendue une fois par le calcul du firmware (`render_tracks`,
`daw.render_stems` existent), puis mêlée en direct par un moteur neuf dans le rappel audio :
gain, panoramique, égaliseur, compresseur, sidechain, envois vers une réverbération et un
écho, bus de sortie avec chaîne de mastering et mesure du niveau (LUFS, crête vraie). Le guide
y gagne ses points de mixage et de mastering ; un morceau de référence peut servir de cible.
Ce que la machine sait porter (volumes, panoramiques) lui revient.

**Chantier 3.** La barre du haut et la colonne prennent le dessin validé ; douze pages
deviennent cinq espaces ; le lecteur du studio monte dans la barre du haut ; le manuel est
refait autour du parcours.

## 8. Ce qui reste ouvert

* Les essais sur la machine (6.3), à faire avec lui.
* Le corpus : téléchargement et temps de calcul à vérifier ; repli prévu.
* La fidélité d'un morceau 3.0.4 récrit : chiffrée avant d'être promise.

## 9. Décisions prises pour lui

Il a demandé, le 25 novembre, d'écrire ce document puis de coder sans attendre, en décidant à
sa place. Les voici, pour qu'il puisse les reprendre :

1. Le guide repose sur des règles, des motifs, ses habitudes et un étalonnage ; pas de modèle
   de langage en ligne.
2. La page Atelier est transformée en place ; son nom français reste « Atelier ».
3. Un clic sur une case de la grille ouvre le clip, sauf à l'étape Structurer où il change
   le clip joué.
4. Un clip venu du Deluge se retouche ; la sortie est toujours un fichier nouveau.
5. Trois écritures, la plus fidèle choisie d'office et annoncée dans le plan.
6. Les deux niveaux, simple et avancé, restent.
7. Le Générateur garde sa page jusqu'au chantier 3.
8. La barre du haut et la colonne ne changent qu'au chantier 3.
9. Les morceaux de sa carte ne servent de banc d'essai que sur son ordinateur ; les tests
   publiés utilisent des cas écrits à leur manière.
