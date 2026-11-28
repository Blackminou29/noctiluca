# Cinq espaces, une façade — conception du chantier 3

**27 novembre 2026.** Troisième et dernier chantier de la refonte demandée les 24 et
25 novembre (`2026-11-25-studio-accompagne-design.md`, §5 et §7) : *le reste de l'application
dans le nouveau dessin*. Les chantiers 1 et 2 sont commités (`01d158d`) : le studio, son
guide, la console, le mastering, le fichier fini. Ce document fixe ce que le chantier 3
change, et pourquoi ; son plan est dans `docs/superpowers/plans/2026-11-27-studio-chantier-3.md`.

La maquette validée reste `.superpowers/brainstorm/1631-1795560101/content/guide-et-dessin.html`
(hors de git) : la colonne de cinq pads, la barre du haut — nom, lecteur, écran, tempo, ton,
position, niveau de sortie, pastille du Deluge.

---

## 1. Pourquoi

Le cadre validé le 25 novembre : « cinq espaces au lieu de douze pages (Accueil, Studio, Sons,
Deluge, Réglages), la barre du haut et la colonne refaites, le lecteur du studio monte dans la
barre du haut, le manuel refait autour du parcours ».

Ce que l'écran d'aujourd'hui montre (les douze pages rendues en PNG le 27 novembre, à
1 440 × 900, sur une copie fantôme de sa carte) :

* **Deux façades dans la même fenêtre.** L'atelier a ses surfaces, ses pads, son écran ; les
  onze autres pages gardent l'en-tête à treillis, les cadres dans les cadres, et un bouton
  d'écoute à elles.
* **Douze destinations de même poids.** La colonne (212 px) aligne douze pads sous quatre
  titres ; rien ne dit que l'atelier est le centre, ni que « Générateur », « Presets »,
  « Kits » et « Échantillons » parlent de la même chose.
* **Deux écrans, deux lecteurs.** L'écran de la barre du haut dit la carte ; celui de
  l'atelier, juste dessous, dit le morceau. La touche ronde de la barre du haut et le pad vert
  de l'atelier lancent tous deux une écoute.
* **Une barre du haut pleine de ce qui sert peu** : cinq menus (330 px), une recherche
  « partout » qui ne cherche que des échantillons, la bascule Simple | Avancé. À 980 px il a
  fallu trois paliers de repli pour que le menu Aide ne sorte pas.
* **Un manuel rangé par pages**, pas par ce qu'on veut faire : le parcours — de la boucle au
  fichier fini — n'y apparaît qu'au chapitre de l'atelier.

## 2. Buts, non-buts, anti-buts

**Buts**

1. **Cinq espaces** : Accueil, Atelier, Sons, Deluge, Réglages. On sait où aller sans lire
   douze étiquettes ; l'atelier est à un clic de partout.
2. **Une seule façade** : la colonne et la barre du haut de la maquette ; les douze pages
   habillées des mêmes surfaces que le studio.
3. **Un seul lecteur, un seul écran**, dans la barre du haut : dans l'atelier ils sont ceux du
   morceau ; ailleurs, ceux de la page.
4. **Le parcours visible dès l'accueil** : où en est le morceau, étape par étape.
5. **Un manuel refait autour du parcours** et des cinq espaces, dans les deux langues.

**Non-buts**

* Récrire les pages : leurs commandes, leur logique et leurs essais restent.
* Une recherche globale (échantillons, presets, kits, morceaux à la fois) : notée pour plus
  tard, pas faite ici.
* Toucher au son, au guide, au format du Deluge : rien de ce chantier n'écrit sur la carte
  autrement qu'avant.

**Anti-buts** — ce qui ferait de ce chantier un échec même s'il « marche »

* Une commande perdue en route, ou devenue introuvable (les menus, le niveau avancé, la
  recherche, un raccourci).
* Une adresse cassée : l'aide, le manuel, l'accueil et les brouillons citent les douze pages
  par leur clé (`Samples`, `Health#Doublons`, `Atelier#Style`).
* Une fenêtre de 980 × 640 où quelque chose déborde, en français ou en anglais.
* Un dessin plus propre mais sans caractère : la machine doit rester reconnaissable (pads,
  écran OLED, or, treillis).

## 3. Contraintes

Celles des chantiers 1 et 2, inchangées : non-destruction ; mesurer avant de croire ; deux
langues (`tr()`, catalogues `i18n/en/`) ; chaque commande s'explique (`ui/aide.py`) et se
cite dans les deux manuels ; les essais cliquent ; chaque correctif retiré une fois ; chaque
écran regardé en PNG, de 980 × 640 à 1 920 px, sans barre horizontale ; Qt seul, tracé au
`QPainter` ; pas de commit sans sa demande.

Propres à ce chantier :

* **Les clés des douze pages ne changent pas** (`Dashboard`, `Atelier`, `Generator`,
  `Toolbox`, `Samples`, `Synths`, `Kits`, `Songs`, `Daw`, `Hub`, `Health`, `Settings`).
* **Une page se suffit** : construite seule, sans fenêtre — c'est ainsi que 1 400 essais la
  tiennent —, elle garde toutes ses commandes à l'écran.
* **Son installation se met à jour sans rien perdre** : l'état de fenêtre déjà rangé dans son
  registre (dernière page, colonne repliée) doit s'ouvrir sans surprise.

## 4. Approches

### 4.1 Douze pages, cinq espaces

| | approche | ce qu'elle donne | ce qu'elle coûte |
|---|---|---|---|
| A | **fondre** : une page neuve par espace (un seul navigateur de sons, un seul écran « Deluge ») | l'intégration la plus poussée | 5 600 lignes de pages et 300 essais à refaire ; le risque de perdre des commandes (anti-but) |
| **B** | **regrouper** : les douze pages restent ce qu'elles sont ; la colonne n'a plus que cinq pads, et les pages d'un même espace se choisissent par des onglets, dans leur en-tête | aucune commande ne bouge ; clés, adresses, aide et essais tiennent ; le chantier porte sur la façade | deux niveaux de navigation au lieu d'un |
| C | garder douze pads, dans le nouveau dessin | le moins de travail | ne tient pas le cadre validé |

**Retenue : B** (ma décision). Le second niveau ne coûte pas de place : les onglets prennent
celle du titre de l'en-tête, qui disparaît.

### 4.2 Le lecteur dans la barre du haut

| | approche | pourquoi oui, pourquoi non |
|---|---|---|
| a | la fenêtre possède les touches et les relaie à la page par un protocole | deux jeux de boutons à tenir d'accord (allumé, coché, grisé, infobulle) ; 110 essais cliquent ceux de l'atelier |
| **b** | **la page possède son lecteur, la fenêtre le loge** : construite seule, l'atelier garde sa barre du morceau en tête de page ; dans la fenêtre, cette barre monte telle quelle dans la barre du haut | un seul jeu de vrais boutons ; les essais de la page ne voient pas la différence |
| c | laisser le lecteur dans la page, n'en montrer qu'un reflet en haut | ne tient pas « le lecteur du studio monte » ; deux écrans restent |

**Retenue : b** (ma décision).

### 4.3 Les menus

| | approche | pourquoi oui, pourquoi non |
|---|---|---|
| 1 | les garder en ligne dans la barre du haut | 330 px en français : ni la maquette ni 980 px ne les logent |
| 2 | les ouvrir depuis l'emblème, en tête de colonne | élégant, mais un logo ne dit pas « menu » |
| **3** | **un pad « ≡ » au bout de la barre du haut** ; [[F10]] l'ouvre | l'endroit où les navigateurs ont appris à chercher ; les raccourcis ne changent pas |

**Retenue : 3** (ma décision). Mesuré avant de décider (`sonde_menu_cache.py`) : une barre de
menus cachée **perd ses raccourcis** ; un menu attaché à un bouton visible les garde.

### 4.4 Habiller les onze autres pages

| | approche | pourquoi oui, pourquoi non |
|---|---|---|
| i | redessiner chaque page en zones, comme l'atelier | le plus beau, page par page ; onze chantiers en un |
| **ii** | **changer les pièces communes** — l'en-tête, le panneau (`Card`), les onglets, le fond de la fenêtre — puis regarder chaque page en PNG et corriger ce qui jure | les 93 panneaux de l'application changent d'un geste ; ce qui reste se voit et se corrige |

**Retenue : ii** (ma décision).

## 5. Les cinq espaces

| espace | pages, dans l'ordre des onglets | ce qu'on y fait |
|---|---|---|
| **Accueil** | Accueil · Mémo | par où commencer, où en est le morceau, ce qui attend ; le carnet du musicien |
| **Atelier** | Atelier | le morceau, de l'idée au fichier fini — une seule page, pas d'onglets |
| **Sons** | Presets · Kits · Échantillons · Générateur | choisir, écouter, ranger, créer un son |
| **Deluge** | Morceaux · Santé · Hub MIDI · DAW | ce que la machine contient et ce qui s'y relie |
| **Réglages** | Réglages | une seule page |

* **Le nom français de l'atelier reste « Atelier »** (« Studio » en anglais, comme
  aujourd'hui) : 120 textes et 113 lignes du manuel le nomment ainsi.
* **L'espace prend la couleur de la page qu'il montre** : le pad « Sons » est violet sur les
  presets, vert sur les kits, cyan sur les échantillons, magenta dans le générateur. « Une
  couleur par page » tient.
* **Un espace se souvient** de sa dernière page : revenir à « Sons » rouvre le générateur si
  on l'y a laissé. Retenu d'une séance à l'autre.
* Le Mémo va à l'accueil : c'est un carnet, pas un outil de la carte ni un son. Les morceaux
  vont à « Deluge » : ce sont ceux de la machine ; l'atelier les ouvre déjà par sa première
  étape et par son menu.

**Raccourcis.** [[Ctrl+1]] à [[Ctrl+5]] : les cinq espaces ([[Ctrl+,]] reste aux réglages) ;
[[Alt+1]] à [[Alt+4]] : les onglets de l'espace affiché ; [[Ctrl+G]] et [[Ctrl+M]] mènent
toujours au générateur et au hub MIDI. [[Ctrl+6]] à [[Ctrl+0]] et [[Ctrl+B]] (replier la
colonne) disparaissent.

**Dans le code.** `ui/spaces.py`, sans Qt : `SPACES`, `space_of(page)`, `siblings(page)`.
`MainWindow.go_to(clé de page)` garde son sens ; `open_space(clé d'espace)` montre la dernière
page de l'espace.

## 6. La façade

```
┌────┬──────────────────────────────────────────────────────────────────────────────┐
│ ◉  │ NOCTILUCA  (▶ ■ ⟲) ▐ DOWNTEMPO · BROUILLON ▌ 100  Do maj  1.2.3  ↶ ↷ Morceau▾ │
│    │                    ▐ 72 mesures · 2 min 53 ▌ BPM  ENTENDU POSITION            │
│ ⌂  │                                   SORTIE −16,8 LUFS ▬▬▬  ● Deluge branché ? ≡ │
│ ▦  ├──────────────────────────────────────────────────────────────────────────────┤
│ ∿  │ [Presets] [Kits] [Échantillons] [Générateur]   à quoi sert la page   actions… │
│ ▭  │                                                                              │
│    │                              la page                                         │
│ ⚙  │                                                                              │
├────┴──────────────────────────────────────────────────────────────────────────────┤
│ message                                    ▓▓ Hub 2/2   SIMPLE|AVANCÉ   109 Gio  │
└───────────────────────────────────────────────────────────────────────────────────┘
```

(La barre du haut tient sur une ligne de 58 px ; le croquis la plie pour la page.)

### 6.1 La colonne (64 px)

* En tête, **l'emblème** — seize pads dans un disque cerclé d'or. Il scintille **quand un son
  joue**, comme la noctiluque quand l'eau bouge ; au repos il ne bouge pas.
* **Cinq pads** de 42 px, chacun avec son nom en petites capitales dessous : un débutant n'a
  pas à survoler pour savoir. Le pad de l'espace affiché s'allume à la couleur de sa page, avec
  la barre claire à sa gauche ; les autres sont gris. Réglages est en bas.
* Plus de groupes, plus de repli : la colonne a toujours la largeur de ses pads. La page gagne
  148 px à toutes les tailles.

### 6.2 La barre du haut (58 px)

De gauche à droite :

1. **NOCTILUCA**, en magenta espacé.
2. **Le lecteur de la page** (§6.3) : la pastille des touches et l'écran.
3. **Le niveau de sortie** : « SORTIE », deux barres (gauche, droite) qui suivent **ce qui sort
   de l'application**, quelle que soit la page, vertes puis ambre puis rouges ; dans l'atelier,
   la valeur en LUFS quand le moteur la connaît.
4. **La pastille du Deluge** : un point et un mot — gris « Deluge », or « Deluge détecté »,
   vert « Deluge branché » — et ce qui attend la carte (« 3 à envoyer », « synchronisation… »).
   Le clic garde ses trois gestes : connecter, ouvrir Deluge en direct, ou mener aux réglages.
5. **« ? »** : le manuel, au chapitre de la page ([[F1]]).
6. **« ≡ »** : les menus Fichier, Édition, Outils, Langue, Aide ([[F10]]).

Ce qui quitte la barre du haut :

* **Les menus** en ligne → le pad « ≡ ».
* **La recherche « partout »**, qui ne cherchait que des échantillons : chaque page de la
  bibliothèque a déjà son champ. [[Ctrl+F]] vise celui de la page affichée ; sur une page qui
  n'en a pas, il mène à « Sons ».
* **La bascule Simple | Avancé** → la barre d'état, en bas à droite, toujours visible.
  [[Ctrl+E]], le menu et les réglages la doublent toujours.
* **Le filet lumineux** reste sous la barre, à la couleur de la page.

**Quand la place manque**, la barre cède dans cet ordre, et tout revient en élargissant : les
trois afficheurs (tempo, ton, position — l'écran les redit alors sur sa seconde ligne), le
nom, le texte du niveau de sortie, le mot de la pastille, puis l'écran jusqu'à 170 px. Les
paliers se calculent sur ce que la barre **demande** dans la langue affichée, pas sur des
largeurs de fenêtre écrites d'avance.

### 6.3 Le lecteur et l'écran

Une page peut offrir son **lecteur** (`Page.top_deck()`) ; la fenêtre le loge dans la barre du
haut tant que la page est affichée, et montre le sien pour les autres.

* **Dans l'atelier** : la barre du morceau, telle qu'elle est — écouter, arrêter, boucle ;
  l'écran du morceau ; défaire, refaire ; le menu Morceau — plus trois afficheurs : le
  **tempo**, le **ton entendu** par le guide, la **position** (mesure . temps . double croche)
  pendant l'écoute. L'atelier y gagne une rangée de 54 px.
* **Ailleurs** : écouter et arrêter — ce que fait [[Espace]] sur la page —, et l'écran de la
  carte, comme aujourd'hui. Sur une page où rien ne s'écoute, la touche est éteinte et le dit.
* **Un seul écran** : chaque message de la barre d'état y passe quelques secondes, dans
  l'atelier comme ailleurs. L'écran du morceau et celui de la carte sont la même pièce
  (`OledDisplay`).
* Construite seule (les essais, un autre hôte), l'atelier garde sa barre en tête de page.

### 6.4 L'en-tête d'une page

Le bandeau à treillis (74 px) laisse place à une rangée de 50 px :

* à gauche, **les onglets de l'espace** : des pads à la couleur de leur page, celui de la page
  affichée allumé — c'est lui, le titre. Une page seule dans son espace montre son seul pad ;
* puis la phrase qui dit à quoi sert la page, tant qu'elle tient ;
* à droite, **les actions**, comme aujourd'hui (le bouton principal plein et lumineux ; les
  libellés se replient sur leur icône quand la place manque — puis les onglets eux-mêmes).

L'atelier n'a pas d'en-tête : son ruban d'étapes en tient lieu.

### 6.5 Les surfaces

* **Le panneau** (`Card`, 93 emplois) devient une surface du studio : ton `#161B24`, filet
  clair en haut, rayon 14, plus de bordure. Une liste, une table ou un arbre posé dessus
  prend le ton du creux (`#10141B`) sans cadre.
* **Les onglets internes** d'une page (Rapport, Doublons… ; Gammes, Calculatrice…) et les
  boîtes à titre suivent.
* **Le fond de la fenêtre** : la lueur de la maquette, en haut à droite.
* **Les touches tracées à la main** qui sont encore des `QPushButton` (`ActionPad`,
  `LevelSwitch`, `OledDisplay`) sont mesurées sous la feuille de style ; celles qu'elle
  déforme passent à `QAbstractButton`, comme `PadButton` au chantier 2.
* **Le treillis du guide** ne disparaît pas : il quitte les en-têtes pour la carte du morceau,
  sur l'accueil.

## 7. L'accueil autour du parcours

En tête de l'accueil, **« Votre morceau »** : son nom et son résumé, et **le ruban des six
étapes** de l'atelier — le même, avec ce que chaque étape dit d'elle (« 6 sections · 2 min 53 »,
« à mesurer », « écrit sur la carte »). Un clic sur une étape ouvre l'atelier dessus ;
[Reprendre] l'ouvre où on l'a laissé. Sans morceau en cours, la carte propose les deux
départs : une boucle du Deluge, ou un morceau selon un genre.

* Ce que le ruban dit vient de **la fiche du brouillon**, que l'atelier complète en
  l'enregistrant : l'accueil n'ouvre pas le brouillon et ne fait tourner aucun guide.
* Les portes deviennent celles des autres gestes : un nouveau morceau, continuer un morceau du
  Deluge, créer un son, explorer mes sons. « Reprendre » n'est plus dit deux fois.
* Le reste de l'accueil — à faire maintenant, le Deluge et le PC, la carte — ne change pas.

## 8. Les messages comptés

Remis du chantier 1 (décision 63) : les « %d piste(s), %d clip(s) » de la barre d'état, des
plans et de quelques libellés passent par `plural()`, dans les deux langues : « 1 piste,
3 clips ». Mesuré le 27 novembre (`sonde_pluriels.py`) : **140 textes** dans 35 modules — les
écrans d'aujourd'hui disent « 912 preset(s) affiché(s) », « 56 morceau(x) », « 1 fichier(s)
attendent le Deluge ». Un essai lit le code et refuse tout texte traduisible qui garde une
parenthèse de pluriel.

## 9. Le manuel, autour du parcours

Sept parties aujourd'hui, rangées par sorte de page ; sept demain, rangées par ce qu'on fait :

| partie | chapitres |
|---|---|
| **Prendre en main** | Bienvenue · Installation · Se repérer (récrit : cinq espaces, la barre du haut, les onglets) · La carte et l'index · **Le parcours : de la boucle au morceau fini** (les premiers pas, récrits) |
| **L'accueil** | Accueil · Mémo |
| **L'atelier** | Atelier (ses six étapes — inchangé, sauf le lecteur) |
| **Les sons** | Presets · Kits · Échantillons · Générateur |
| **Le Deluge** | Morceaux · Santé de la carte · Hub MIDI · DAW · Brancher le Deluge · La carte reste dans le Deluge · Échanger des fichiers · Deluge en direct · Écrire des morceaux pour le Deluge |
| **Les réglages** | Réglages |
| **Référence** | La règle de non-destruction · Raccourcis · Questions et dépannage · Glossaire · Où l'application range ses fichiers |

* Les **ancres** ne changent pas : les liens de l'aide, de l'application et des deux manuels
  tiennent. [[F1]] ouvre toujours le chapitre de la page affichée.
* Les **figures** de la fenêtre sont redessinées : la fenêtre et ses repères, les cinq espaces
  et leurs pages, l'écran, la pastille.
* Le `README.md` suit (se repérer, les cinq espaces), avec ses captures.

## 10. Ce qui bouge dans le code

| fichier | changement |
|---|---|
| `ui/spaces.py` | nouveau : les cinq espaces, sans Qt |
| `ui/mainwindow.py` | la disposition (colonne sur toute la hauteur, barre du haut à sa droite), `open_space`, la mémoire des espaces, les raccourcis, le menu « ≡ », le logement des lecteurs, les paliers de la barre |
| `ui/widgets/chrome.py` | `SpacePad`, `TabPad`, `TransportPill`, `OutputMeter`, `DelugePill` ; `Wordmark` sans emblème ; `NavPad`, `RailGroup`, `LedButton` retirés |
| `ui/widgets/studio.py` | `SongBar` : la pastille des touches, l'écran commun, les afficheurs, la tenue « logée » |
| `ui/pages/base.py` | `PageHero` refait (onglets, phrase, actions), `Page.top_deck()`, `Page.navigateRequested` |
| `ui/pages/atelier.py` | `top_deck()`, les afficheurs, la fiche du brouillon complétée |
| `ui/pages/dashboard.py` | « Votre morceau », les portes |
| `ui/widgets/common.py`, `ui/theme.py` | le panneau en surface, les vues, le fond |
| `core/audio_out.py` | `Player.output_levels()` : la crête de ce qui sort |
| `ui/aide.py`, `i18n/en/`, `docs/manuel.*.md`, `ui/manuel_dessins.py`, `README.md` | suivent |
| `tests/test_ui.py`, `tests/test_ecoute.py` | suivent ; les essais de la colonne, de la barre du haut et des raccourcis sont récrits |

## 11. Vérifier

* La suite entière au vert, sous `pytest` et sous `unittest` ; chaque correctif retiré une fois.
* Les douze pages et les six étapes rendues en PNG à 980 × 640, 1 440 × 900 et 1 920 × 1 080,
  en simple et en avancé, en français et en anglais, regardées une à une
  (`.superpowers/outils/rendu_pages.py`).
* Mesuré avant et après, en alternance : l'ouverture de la fenêtre, le passage d'une page à
  l'autre, le rappel audio avec la mesure de la crête.
* L'état de fenêtre de **son** registre (copié, jamais touché) : la fenêtre s'ouvre sur la
  page qu'il avait laissée.
* Empreintes de sa configuration et de sa carte avant et après chaque essai.

## 12. Ce qui reste ouvert

* **Rien ne s'entend d'ici** : le niveau de sortie se mesure, il ne s'écoute pas.
* La recherche globale ; le Mémo en fenêtre à part, à garder ouvert à côté de l'atelier.
* Les essais des chantiers 1 et 2 qui attendent la machine et son oreille n'avancent pas ici.

## 13. Décisions prises pour toi

Tu as demandé de décider à ta place et de ne pas m'arrêter. Voici celles de la conception ;
celles de la réalisation iront, comme aux chantiers 1 et 2, dans
`docs/superpowers/decisions/`.

1. Les douze pages sont **regroupées**, pas fondues — si faux : un chantier de plus pour les
   fondre, rien de perdu d'ici là.
2. Le nom français reste **« Atelier »** — si faux : un mot à changer dans 120 textes et
   113 lignes du manuel.
3. **Mémo** à l'accueil, **Morceaux** dans « Deluge », **Générateur** en quatrième onglet de
   « Sons », qui s'ouvre sur les **Presets** — si faux : une ligne de `ui/spaces.py`.
4. La colonne **nomme ses pads** et ne se replie plus — si faux : 12 px de hauteur par pad.
5. Les **menus** derrière « ≡ », la **bascule du niveau** dans la barre d'état, la
   **recherche « partout »** retirée — si faux : trois pièces à remettre en haut, à la place
   des afficheurs.
6. Le **lecteur** appartient à la page et la fenêtre le loge — si faux : rien de visible.
7. Hors de l'atelier, le lecteur de la barre du haut joue **la sélection de la page**, pas le
   morceau — si faux : un morceau qu'on aimerait relancer depuis les sons.
8. Le **niveau de sortie** suit tout ce qui sort ; sa valeur en LUFS ne s'affiche que dans
   l'atelier — si faux : une valeur de crête à afficher ailleurs.
9. [[Ctrl+6]] à [[Ctrl+0]] et [[Ctrl+B]] disparaissent ; [[Alt+1]] à [[Alt+4]] arrivent — si
   faux : des raccourcis à rendre.
10. L'emblème **scintille quand un son joue** — si faux : une ligne à retirer.
11. Le **treillis** quitte les en-têtes de page pour l'accueil — si faux : il se remet en fond
    de la rangée d'onglets.
12. Le manuel garde **ses ancres** et change **ses parties** — si faux : rien de cassé, un
    ordre à revoir.
