%% Manuel de Noctiluca — texte français, langue source.
%% Le balisage est décrit en tête de delugeapp/ui/manuel.py.
%% Les ancres {#…} sont communes aux deux langues : ne pas les traduire.

@partie prise-en-main GOLD | Prendre en main | Installer l'application, s'y repérer, et suivre le parcours : de la boucle au morceau fini

# Bienvenue {#bienvenue icone=info}

> Noctiluca accompagne votre Synthstrom Deluge sur l'ordinateur : il mène vos boucles jusqu'au morceau fini, fabrique des sons, et tient sa carte en ordre.

Le Deluge est une machine qui se suffit à elle-même. Mais tout ce qu'elle sait — vos morceaux, vos presets, vos kits, des milliers d'échantillons — vit sur une petite carte SD, et cette carte, la machine ne vous aide guère à la tenir en ordre. Un échantillon déplacé rend un kit muet sans prévenir ; un preset en double ne se repère pas sur l'écran ; une sauvegarde, on y pense toujours après.

Noctiluca est l'atelier qui manquait à côté de la machine. Il reprend la boucle que vous y avez enregistrée et la mène, étape par étape, jusqu'au morceau mixé et masterisé — un guide lit le morceau avec vous et dit ce qui accroche. Il lit aussi la carte, vous montre ce qu'elle contient et dans quel état elle est, répare ce qui est cassé, et ajoute une série d'outils de création qui écrivent directement dans le format du Deluge.

Son nom est celui d'un plancton de la mer, *Noctiluca scintillans* : la nuit, il s'allume quand l'eau bouge — comme les pads du Deluge sous les doigts.

## Ce que fait l'application {#ce-que-fait}

- **Composer** dans l'atelier, en six étapes — une idée, la développer, la structurer, la mixer, la masteriser, la sortir —, avec un guide qui lit le morceau et dit ce qui accroche : un morceau composé selon un genre, ou une boucle faite sur le Deluge et menée au bout, dans une nouvelle version.
- **Créer des sons** : des presets de synthé par genre musical, des kits de batterie tirés de votre bibliothèque, à essayer aussitôt dans le morceau en cours.
- **Parcourir la carte** : les échantillons avec leur forme d'onde, leur tempo et leur tonalité ; les presets de synthé avec leurs oscillateurs, filtres et modulations ; les kits rangée par rangée ; les morceaux, clip par clip.
- **Écouter** chaque son d'un clic — calculé par l'ordinateur, ou joué par le Deluge lui-même s'il est branché.
- **Soigner la carte** : vingt et un contrôles, une note sur 100, des réparations guidées (échantillons manquants, doublons, noms interdits, fichiers parasites, défauts audio) et des sauvegardes.
- **Travailler avec le Deluge branché** : sa carte reste dedans et s'ouvre par le câble USB, son écran se recopie sur l'ordinateur, son tempo pilote l'atelier.

L'application s'adresse autant à qui découvre le Deluge qu'au producteur aguerri. Au premier démarrage, son interface est **simple** : chaque page ne montre que l'essentiel. Le mode **avancé** montre tout — voir [Simple ou avancé](#niveau).

## Ce qu'elle ne fait pas {#ce-quelle-ne-fait-pas}

- Elle **ne remplace pas le séquenceur** du Deluge : l'atelier compose, vous choisissez, variez et retouchez à la souris ; le jeu, lui, reste celui de la machine.
- Elle **ne remplace jamais un morceau** existant : une nouvelle version s'écrit toujours à côté. Retouchée ou complétée, elle garde l'original octet pour octet ; rebâtie, elle ne garde que ce que l'atelier sait lire, et le dit avant d'écrire. Seule exception, à votre demande : une version que l'atelier a écrite lui-même et que rien n'a changée depuis (voir [6. Sortir](#atelier-ecrire)).
- Elle **ne peut pas charger un preset sur la machine à distance** : aucun message MIDI ne le permet. Le Deluge joue toujours l'instrument sélectionné sur lui.
- Elle n'a besoin **ni d'Internet, ni d'un compte** : tout se passe sur votre ordinateur. Elle ne va sur le réseau que si vous le lui demandez : pour savoir s'il existe une nouvelle version d'elle-même, ou pour chercher et télécharger le firmware du Deluge ([Mettre le firmware à jour](#firmware)).

## La règle d'or {#regle-dor}

!!! retenir Rien ne s'écrit sans votre accord
    Une carte de Deluge contient des mois de travail. L'application ne modifie rien sans qu'on le lui demande : tout rangement, toute réparation, toute suppression est d'abord **simulé**, et le plan exact — fichier par fichier — s'affiche avant le moindre changement. Chaque fichier XML réécrit laisse une copie `.bak` à côté de lui. Le chapitre [La règle de non-destruction](#non-destruction) détaille ces garde-fous.

## Comment lire ce manuel {#lire-ce-manuel}

Le manuel reprend les conventions du *Guide du Deluge*.

| Écriture | Signification |
|---|---|
| [Analyser la carte] | un bouton, une case ou un onglet de l'application, tel qu'il est écrit à l'écran |
| [[Ctrl+R]] | une touche ou une combinaison de touches |
| `SAMPLES/DRUMS` | un dossier, un fichier, ou un mot du Deluge |
| Réglages ▸ Carte du Deluge | un chemin : la page, puis la partie de la page |
| [Ouvrir la santé de la carte](app:Health) | un lien qui ouvre la page dans l'application |

Cinq sortes d'encadrés ponctuent le texte, comme dans le guide :

!!! astuce Un raccourci, une façon plus rapide
    Les astuces font gagner du temps ; on peut s'en passer.

!!! attention Un piège à connaître
    Ce qui peut surprendre, ou faire perdre du travail si on l'ignore.

!!! pro Une habitude qui a fait ses preuves
    Ce que font les utilisateurs aguerris, et pourquoi.

!!! atelier Pas à pas
    Un exercice à faire en lisant, l'application ouverte à côté.

Le manuel est rangé comme l'application : après la prise en main, une partie par espace — l'accueil, l'atelier, les sons, le Deluge, les réglages —, puis la référence. Pressé de faire de la musique ? Le chapitre [Le parcours : de la boucle au morceau fini](#premiers-pas) y mène d'une traite.

Ce manuel s'ouvre par **Aide ▸ Manuel**, par le pad « ? » de la barre du haut, ou par la touche [[F1]] : il s'ouvre alors directement au chapitre de la page que vous regardez. La colonne de gauche est son sommaire ; le champ de recherche, en haut, ignore les accents et les majuscules ; les boutons [Français] et [English] changent sa langue sans quitter votre page ; [PDF…] l'enregistre pour l'imprimer.

# Installation et démarrage {#installation icone=settings}

> Une minute suffit : l'installateur fait tout, et l'application s'ouvre — même sans carte.

## Ce qu'il faut {#prerequis}

- **Windows 10 ou 11**, en 64 bits, de préférence : c'est là que le lien MIDI avec le Deluge fonctionne. L'application tourne aussi sous **macOS** (Mac à puce Apple) et sous **Linux**, sans ce lien : la carte s'y lit avec un lecteur de cartes.
- Pour le lien avec la machine : un câble USB, et le **firmware communautaire** du Deluge — la version 1.3 ou plus récente pour que la carte s'ouvre par le câble.

## Installer {#installer}

- **Windows** : lancez `Noctiluca-…-windows-x64-setup.exe` et suivez l'installateur. Noctiluca rejoint le menu Démarrer, et le Bureau si la case est cochée. Pour une nouvelle version, lancez son installateur : il remplace l'ancienne au même endroit. Depuis la 1.1.0, Noctiluca peut aussi s'en charger lui-même ([Rechercher une nouvelle version](#mise-a-jour)).
- **macOS** : ouvrez `Noctiluca-…-macos-arm64.dmg`, puis glissez Noctiluca dans le dossier Applications.
- **Linux** : rendez `Noctiluca-…-linux-x86_64.AppImage` exécutable (clic droit ▸ Propriétés, ou `chmod +x`), puis lancez-le. L'écoute des sons demande le paquet `libportaudio2`, présent dans toutes les distributions.

Un écran de démarrage aux couleurs du guide s'affiche le temps du chargement, puis la fenêtre principale s'ouvre. La première écoute d'un son prend quelques secondes de plus : le moteur d'écoute se prépare, une fois pour toutes.

!!! attention Désinstaller ne touche pas à vos données
    Retirer Noctiluca (Windows : Paramètres ▸ Applications) laisse en place vos réglages, votre index et les sauvegardes de votre carte, dans `%APPDATA%\Noctiluca` (`~/.config/Noctiluca` sous macOS et Linux). Réinstallé, il les retrouve.

## Depuis les sources {#sources}

Pour qui veut lancer le code lui-même : **Python 3.11** ou plus récent, puis, dans le dossier de l'application, `pip install -r requirements.txt` et `python main.py`. **PyQt6** et **numpy** sont obligatoires ; **numba** rend l'écoute dix fois plus rapide ; sans **sounddevice**, les boutons d'écoute restent muets.

**Une seule fenêtre à la fois** : relancer l'application ramène au premier plan celle qui est déjà ouverte. Deux fenêtres se disputeraient le Deluge branché : chacune synchroniserait sa carte, et chaque réponse de la machine arriverait aux deux.

## Les options de lancement {#options}

| Option | Effet |
|---|---|
| `--sd CHEMIN` | utilise cette carte pour la session, et la retient |
| `--reset-db` | vide l'index avant de démarrer ; il se reconstruit à la prochaine analyse |
| `--no-splash` | sans écran de démarrage |
| `--verbose` | journal détaillé dans la console |
| `--version` | affiche la version, puis quitte |

!!! pro Emporter l'application sur une clé
    La variable d'environnement `NOCTILUCA_CONFIG` déplace le dossier des réglages, de l'index et du journal. Pointée vers une clé USB, elle rend l'installation portable : réglages compris.

## Le premier démarrage {#premier-demarrage}

L'application s'ouvre **même sans carte** : c'est le cas normal la première fois. Si elle trouve une carte du Deluge sur un lecteur branché, elle propose de l'utiliser. Sinon, elle ouvre la page Réglages, et l'écran de la barre du haut affiche « AUCUNE CARTE — CLIQUEZ POUR CHOISIR ».

L'accueil le dit dans son panneau « Votre carte Deluge », avec deux boutons — [Indiquer le dossier], qui mène aux réglages, et [Détecter la carte], qui cherche seul sur les lecteurs branchés. Les pages de la bibliothèque et la santé de la carte montrent le même message. L'atelier, le générateur et le mémo, eux, servent déjà : on compose et on écoute sans carte.

Le chapitre suivant présente la fenêtre ; le chapitre [La carte et l'index](#carte-et-index) explique comment désigner votre carte et la faire lire.

# Se repérer dans la fenêtre {#se-reperer icone=grid}

> La fenêtre reprend la façade du Deluge : une colonne de pads lumineux à gauche, un écran en haut, et une couleur par page.

[[figure fenetre | La fenêtre principale et ses onze repères, décrits ci-dessous. | ]]

| Repère | Élément | Rôle |
|---|---|---|
| 1 | La colonne de pads | les cinq espaces de l'application ; le pad de l'espace affiché s'allume, à la couleur de sa page |
| 2 | Le lecteur | écouter et arrêter ce que montre la page, comme [[Espace]] |
| 3 | L'écran | la carte ouverte, et chaque message de l'application |
| 4 | Le niveau | ce qui sort de l'application, en voyants |
| 5 | La pastille du Deluge | l'état de la machine branchée, et ce qui attend sa carte ; un clic agit |
| 6 | Le pad « ? » | ce manuel, au chapitre de la page affichée |
| 7 | Le menu « ≡ » | Fichier, Édition, Outils, Langue, Aide |
| 8 | Le filet lumineux | la couleur de la page affichée |
| 9 | L'en-tête de la page | les onglets de son espace, la phrase qui dit à quoi elle sert, ses actions |
| 10 | La barre d'état | les messages, l'avancement, l'espace libre |
| 11 | L'interrupteur Simple / Avancé | le niveau de l'interface : l'essentiel, ou tout |

## Une couleur par page {#couleurs}

Comme chaque partie du guide a la sienne, chaque page de l'application porte une couleur, prise dans les pads de la machine. Elle se retrouve partout : son onglet, le pad de son espace dans la colonne tant qu'elle est affichée, le filet sous la barre du haut, le bouton principal, les sélections, les onglets internes, les cases et les curseurs.

[[figure espaces | Les cinq espaces, leurs pages et leurs raccourcis. | Accueil ; Accueil ; Mémo ; Atelier ; Atelier ; Sons ; Presets ; Kits ; Échantillons ; Générateur ; Deluge ; Morceaux ; Santé ; Hub MIDI ; DAW ; Réglages ; Réglages]]

La couleur dit aussi **où mène un raccourci** : sur l'accueil, la porte [Créer un son] est magenta parce qu'elle mène au générateur, et le bouton [Sauvegarder] du bandeau « À faire maintenant » est orange parce qu'il mène à la page Santé — directement sur l'onglet des sauvegardes.

## La colonne de pads {#colonne}

Sous l'emblème de l'application, la colonne porte cinq pads — un par **espace**, chacun avec son nom : **Accueil** (l'accueil et le mémo), **Atelier**, **Sons** (les presets, les kits, les échantillons, le générateur), **Deluge** (les morceaux, la santé de la carte, le [hub MIDI](#hub), le [pont vers le DAW](#daw)) et, en bas, **Réglages**. Un clic ouvre l'espace sur la dernière page qu'on y a regardée ; un second clic revient à sa première page. Le pad de l'espace affiché s'allume, à la couleur de la page qu'on y regarde.

De [[Ctrl+1]] à [[Ctrl+5]] : les cinq espaces, dans l'ordre de la colonne. Les réglages ont aussi [[Ctrl+,]], le générateur [[Ctrl+G]] et le hub MIDI [[Ctrl+M]]. L'emblème scintille tant qu'un son joue.

## La barre du haut {#barre-du-haut}

De gauche à droite, après le nom de l'application : le lecteur, l'écran, le niveau, la pastille du Deluge, le pad « ? » et le menu « ≡ ».

**Le lecteur**, à gauche de l'écran : la touche ronde et verte écoute ce que montre la page — l'échantillon, le preset ou le kit choisi, le morceau — et la touche carrée arrête. [[Espace]] fait l'un ou l'autre. Sur une page où rien ne s'écoute, la touche verte est éteinte. Dans l'atelier, le lecteur est celui du morceau : il ajoute la boucle, trois afficheurs — le tempo, le ton que le guide entend, la position pendant l'écoute —, défaire et refaire, et le menu du morceau (voir [Le morceau, toujours en vue](#atelier-morceau)).

[[figure lecteur | Les deux lecteurs de la barre du haut. | Sur une page ; écouter et arrêter ce qu'elle montre — l'écran dit la carte ouverte ; COPIE DE TRAVAIL · 3 À ENVOYER ; CARTE DU DELUGE ; Dans l'atelier ; écouter, arrêter, en boucle — l'écran dit le morceau, puis viennent le tempo, le ton entendu, la position, défaire et refaire, et le menu du morceau ; DOWNTEMPO ; 72 mesures, 2 min 53 s ; BPM ; ENTENDU ; POSITION ; Morceau ; Do majeur]]

**L'écran** est celui du Deluge. En grand, le nom de la carte ouverte ; en petit, ce qu'elle contient ou ce qui l'attend. Chaque message de l'application y passe quelques secondes — et défile s'il est trop long, comme sur la machine. Un clic sur l'écran ouvre les réglages de la carte.

[[figure ecrans | Trois états de l'écran : la carte du Deluge, la sauvegarde, aucune carte. | COPIE DE TRAVAIL · 3 À ENVOYER ; CARTE DU DELUGE ; vous travaillez sur la copie tenue à l'image de la carte, trois fichiers attendent le Deluge ; SAUVEGARDE · LECTURE SEULE ; SDCARD DELUGE ; la sauvegarde est ouverte, rien n'y sera écrit ; AUCUNE CARTE ; CLIQUEZ POUR CHOISIR ; un clic mène aux réglages de la carte]]

**Le niveau**, à droite de l'écran : deux rangées de voyants — la gauche au-dessus, la droite dessous — suivent ce qui sort de l'application, quelle que soit la page. Chaque voyant vaut 3 dB, de −48 dB à la pleine échelle : verts d'abord, ambre à partir de −12 dB. Le dernier, rouge, ne s'allume que si le son **sature** — il dépasse la pleine échelle, et la sortie l'écrêtera : baissez ce qui joue. Les voyants mesurent le son, pas le bouton : le « Volume d'aperçu » des réglages ne les fait pas bouger. Dans l'atelier, pendant l'écoute en direct, la valeur écrite à côté est le niveau court du morceau, en LUFS — celui de la tranche de sortie de la console. Quand la fenêtre est étroite, il ne reste que les voyants.

**La pastille du Deluge** dit où en est la machine, d'un point et d'un mot : grise, « Deluge » — rien au bout du câble ; or, « Deluge détecté » — un clic le connecte ; verte, « Deluge connecté » — un clic ouvre Deluge en direct. Après le mot, elle dit ce qui attend la carte quand vous travaillez sur sa copie : « 3 à envoyer », ou « synchronisation… » le temps de l'échange. Elle n'apparaît que si l'ordinateur sait parler MIDI ; dans une fenêtre étroite, elle ne garde que son mot, puis que son point.

[[figure pastille | Les trois états de la pastille, et ce qui attend la carte. | Deluge ; Grise ; aucun Deluge au bout du câble ; Deluge détecté ; Or ; le Deluge est branché, un clic le connecte ; Deluge connecté ; Verte ; connecté, un clic ouvre Deluge en direct ; 3 à envoyer]]

**Le pad « ? »**, à côté, ouvre ce manuel au chapitre de la page affichée, comme [[F1]].

**Le menu** s'ouvre par le pad « ≡ », au bout de la barre, ou par [[F10]]. Il regroupe les commandes générales ; leurs raccourcis valent menu fermé :

| Menu | Ce qu'il contient |
|---|---|
| Fichier | choisir la carte [[Ctrl+O]], l'analyser [[Ctrl+R]], la sauvegarder, envoyer des fichiers [[Ctrl+I]] ou un dossier [[Ctrl+Maj+I]] au Deluge, quitter [[Ctrl+Q]] |
| Édition | rechercher [[Ctrl+F]], les réglages [[Ctrl+,]] |
| Outils | un nouveau morceau [[Ctrl+N]], ouvrir un morceau du Deluge, le générateur [[Ctrl+G]], le mémo, la santé de la carte, Deluge en direct [[Ctrl+D]], synchroniser avec le Deluge [[Ctrl+Maj+D]], le mode avancé [[Ctrl+E]] |
| Langue | Français ou English |
| Aide | ce manuel [[F1]], les premiers pas, les raccourcis clavier, à propos |

**Chercher** : chaque liste a son champ, en tête de sa page ; [[Ctrl+F]] y place le curseur. Sur une page qui n'a rien à chercher, il mène aux sons — à la dernière liste qu'on y a regardée.

L'analyse de la carte se lance depuis l'accueil — [Analyser la carte] — ou par Fichier ▸ Analyser la carte [[Ctrl+R]] (voir [L'analyse et l'index](#analyse)).

## L'en-tête de page et ses actions {#en-tete}

Chaque page s'ouvre sur une rangée à sa couleur. À gauche, **les onglets de son espace** : un pad par page, celui de la page affichée allumé — c'est son titre. L'accueil réunit [Accueil] et [Mémo] ; les sons, [Presets], [Kits], [Échantillons] et [Générateur] ; le Deluge, [Morceaux], [Santé], [Hub MIDI] et [DAW] ; les [Réglages] n'ont qu'une page, comme l'atelier. Un clic sur un onglet ouvre sa page ; [[Alt+1]] à [[Alt+4]] font de même. Vient ensuite la phrase qui dit à quoi sert la page, tant qu'elle tient, puis, à droite, la **barre d'actions**, qui porte les boutons de la page. Le bouton **principal** — un seul par écran — est plein et lumineux.

!!! retenir Un bouton éteint attend quelque chose de vous
    La plupart du temps, une ligne choisie dans la liste. [Découper…], par exemple, ne s'allume que lorsqu'un seul échantillon est sélectionné, puisque le découpage porte sur une boucle à la fois.

Sur une fenêtre étroite, la phrase s'efface, puis les boutons de la barre se replient sur leur icône plutôt que de couper leur nom — et, s'il le faut, les onglets des autres pages aussi. Laissez la souris dessus : l'infobulle dit leur nom.

## Simple ou avancé {#niveau}

L'application sert autant à qui découvre le Deluge qu'au producteur aguerri. Elle a donc deux niveaux, et l'interrupteur Simple / Avancé, en bas à droite de la fenêtre, passe de l'un à l'autre — Outils ▸ Mode avancé [[Ctrl+E]] et Réglages ▸ Niveau de l'interface aussi. Le choix est retenu.

| Niveau | Ce que montre chaque page |
|---|---|
| **Simple** — au premier démarrage | l'essentiel, de quoi créer sans se perdre : choisir, écouter, composer, garder |
| **Avancé** | tous les réglages et toutes les commandes : graines, moteurs, curseurs de caractère, accords un à un, groove et rythmes euclidiens, exports MIDI, traitements de fichiers, ports MIDI |

Rien ne change dans ce que fait l'application : une commande cachée n'est pas désactivée, elle attend. Ce manuel les décrit toutes, et signale celles du mode avancé.

!!! astuce Un bouton du manuel n'est pas à l'écran ?
    Il est sans doute du mode avancé : [[Ctrl+E]] le montre, [[Ctrl+E]] le recache.

## Chaque commande s'explique {#infobulles}

Laissez la souris une seconde sur n'importe quel bouton, case, liste ou curseur : une infobulle dit **ce qui va se passer** — pas son nom, que vous lisez déjà. La plupart des commandes qui écrivent sur la carte le disent d'entrée, en gras : « **Écrit sur la carte.** » — on le sait avant de cliquer. Le chapitre [La règle de non-destruction](#ce-qui-ecrit) les réunit toutes.

## La barre d'état {#barre-etat}

En bas de la fenêtre : le dernier message de l'application, une barre d'avancement pendant un travail long, la pastille du [hub MIDI](#hub) — combien de ses branchements passent, d'où que l'on soit ; un clic y mène —, « ● lecture » pendant une écoute, **l'interrupteur Simple / Avancé** — la moitié allumée dit le niveau en cours ; sa couleur est celle de la façade, réglable dans Réglages ▸ Apparence — et l'espace libre de la carte.

## Les travaux longs {#travaux-longs}

Une analyse, un traitement d'échantillons, une sauvegarde, une synchronisation : tout ce qui prend du temps part en arrière-plan, et la fenêtre reste utilisable. Si vous quittez pendant un travail, l'application demande confirmation avant de l'interrompre.

## Changer de langue {#langue}

Au premier lancement, l'application s'ouvre en anglais. Le menu **Langue** (« Language » en anglais) propose « Français » et « English », chacun écrit dans sa langue. Le choix est retenu aussitôt, puis l'application propose de redémarrer — la question est posée dans les deux langues. Refuser garde le choix pour le prochain démarrage.

!!! pro Ce que l'application écrit prend la langue du moment
    Les noms qu'elle donne à ce qu'elle écrit — clips d'un morceau, pistes d'un fichier MIDI, dossiers d'un rangement — suivent la langue de l'interface au moment de l'écriture : « Accords » en français, « Chords » en anglais. Ce qui est déjà sur la carte ne change pas.

# La carte et l'index {#carte-et-index icone=save}

> L'application ne travaille jamais à l'aveugle : elle lit votre carte une fois, en tient un index, et toutes les pages s'en servent.

## Trois façons d'ouvrir la carte {#trois-facons}

| Situation | Où l'indiquer | Ce que fait l'application |
|---|---|---|
| La carte reste dans le Deluge, branché en USB (firmware 1.3 ou plus) | Réglages ▸ Carte du Deluge | elle travaille sur une **copie de travail** tenue à l'image de la carte |
| La carte est glissée dans un lecteur du PC | Réglages ▸ Autre emplacement de carte | elle travaille directement sur la carte |
| Un dossier : une copie de la carte, une sauvegarde | Réglages ▸ Autre emplacement de carte | elle y travaille ; la **sauvegarde** déclarée s'ouvre en lecture seule |

La première façon est la plus confortable : la carte ne quitte plus la machine. Elle a son chapitre, [La carte reste dans le Deluge](#carte-dans-le-deluge).

## Désigner la carte {#designer}

Dans Réglages ▸ Autre emplacement de carte, tapez le chemin de la **racine** de la carte — le dossier qui contient `SONGS`, `SYNTHS`, `KITS` et `SAMPLES` — ou cherchez-le avec [Parcourir…]. Le champ vérifie ce que vous tapez, au fil de la frappe : « Arborescence Deluge reconnue », avec l'espace libre, ou ce qui manque. [Utiliser cette carte] l'adopte.

[Détecter les cartes], en haut de la page, cherche sur tous les lecteurs branchés : est reconnu comme carte du Deluge tout emplacement qui contient **au moins deux** des dossiers `SONGS`, `SYNTHS`, `KITS` et `SAMPLES`. Chaque carte trouvée devient un bouton. Les **chemins récents** restent proposés dans une liste. Le menu Fichier ▸ Choisir la carte… [[Ctrl+O]] ouvre directement le choix d'un dossier.

## L'analyse et l'index {#analyse}

Quand une carte est indiquée, il faut la **lire** : [Analyser la carte], sur l'accueil, ou Fichier ▸ Analyser la carte [[Ctrl+R]]. L'analyse parcourt la carte et remplit l'**index** — une petite base de données, rangée sur l'ordinateur et non sur la carte — avec ce qu'elle trouve : chaque échantillon, chaque preset, chaque kit, chaque morceau, et ce qui relie les uns aux autres.

- L'analyse **ne modifie rien** sur la carte : elle ne fait que lire.
- Elle est **incrémentale** : la deuxième fois, seuls les fichiers changés sont relus. Une carte de 1 700 échantillons se lit en quelques minutes la première fois, puis en quelques secondes.
- Elle s'**interrompt** sans dommage : [Arrêter], sur l'accueil, garde ce qui est déjà lu.
- Au démarrage, l'application relit d'elle-même ce qui a changé depuis la dernière fois (une fraction de seconde) : la case [Mettre l'index à jour au démarrage], dans les réglages.

Deux options, dans Réglages ▸ Analyse de la carte — en mode avancé —, décident de ce que l'analyse mesure :

| Option | Par défaut | Ce qu'elle apporte | Son coût |
|---|---|---|---|
| [Calculer les empreintes (détection des doublons)] | cochée | les doublons se reconnaissent à leur contenu, pas à leur nom | presque rien : trois petits blocs lus par fichier |
| [Analyse acoustique (tempo, tonalité, niveaux)] | décochée | tempo, tonalité, niveaux de chaque son : la recherche par ressemblance, le mixage harmonique, les contrôles d'écrêtage et de continu | nettement plus lent : une minute de plus pour 1 700 sons, la première fois |

!!! astuce Cochez l'analyse acoustique une fois
    Elle allonge la première lecture, puis les suivantes ne relisent que ce qui a changé. C'est elle qui fait vivre « Sons proches », la recherche par tonalité et la moitié des contrôles audio de la santé.

## Quand relancer l'analyse {#quand-analyser}

Les écritures de l'application mettent l'index à jour d'elles-mêmes, comme les fichiers reçus du Deluge. Relancez l'analyse quand la carte a changé **hors de l'application** : des fichiers copiés à la main sur une carte glissée dans le PC, par exemple. En cas de doute, elle ne coûte rien : ce qui n'a pas changé n'est pas relu.

[Réinitialiser l'index], dans les réglages en mode avancé, vide l'index pour le reconstruire à la prochaine analyse. La carte n'est pas touchée, et vos notes, favoris et étiquettes sont conservés.

[Tout réanalyser], à côté, relit au contraire **chaque** fichier, même inchangé, et refait empreintes et mesures : quelques minutes avec l'analyse acoustique. On n'en a presque jamais besoin — une analyse ordinaire mesure aussi les sons restés sans mesures, si vous avez coché l'analyse acoustique après coup.

# Le parcours : de la boucle au morceau fini {#premiers-pas icone=play}

> Une boucle enregistrée sur le Deluge, six étapes, et un morceau mixé, masterisé, prêt à être écouté — le guide à vos côtés.

!!! atelier Votre première séance
    Gardez ce manuel ouvert à côté de l'application, et suivez les étapes dans l'ordre. Rien de ce qui suit ne modifie votre carte sans vous le demander.

**Avant de commencer : la carte.** Trois gestes, une fois pour toutes.

1. **Indiquez la carte.** Si l'application vous a proposé une carte détectée, acceptez. Sinon, sur l'accueil, [Indiquer le dossier] mène aux réglages : désignez la racine de la carte — ou, si votre Deluge a le firmware 1.3, branchez-le et créez la copie de travail (voir [Créer la copie de travail](#creer-copie)).
2. **Lisez-la.** Sur l'accueil, [Analyser la carte]. La barre d'état montre l'avancement ; la première lecture prend quelques minutes sur une grosse carte.
3. **Sauvegardez.** Si le bandeau « À faire maintenant » le propose, suivez-le : [Sauvegarder] mène à l'onglet des sauvegardes de la page Santé, où [Sauvegarder maintenant] copie vos morceaux, presets et kits en moins d'une seconde.

**Le parcours.** L'atelier mène un morceau de l'idée au fichier fini en six étapes ; le ruban, en tête de l'atelier comme sur l'accueil, dit où vous en êtes. À droite, **le guide** lit le morceau à chaque étape : il dit ce qui accroche et ce qui manque, propose un geste, et [Étape suivante] passe à la suite quand vous le voulez (voir [Le guide](#atelier-guide)).

1. **Partez d'une boucle.** Sur l'accueil, [Partir d'une boucle du Deluge] ouvre l'atelier à l'étape [Idée] : la liste montre les derniers morceaux de la carte, ceux que vous venez d'enregistrer sur la machine en tête. [Ouvrir ce morceau] le pose dans l'atelier, avec ses sons — l'original n'est jamais réécrit. Pas encore de boucle ? [Composer selon un genre] part d'un modèle : choisissez un genre, puis [Composer le morceau].
2. **Écoutez.** Le pad vert, dans la barre du haut, joue la section choisie dans la grille du morceau ; [[Espace]] arrête.
3. **Développez-la.** À l'étape [Développer], un clic sur le nom d'une piste montre ses notes : [Varier] en tire une variation, [Nouveau clip] en compose un autre, et le volet [Son] change son son ou le retouche. Il manque une basse, des accords ? Le guide le dit, et [Ajouter] pose la piste.
4. **Donnez-lui une forme.** À l'étape [Structurer], la grille dit quel clip chaque piste joue dans chaque section. [Structure du genre] propose une introduction, un développement, une sortie ; [Ajouter une section] et [Dupliquer la section] font grandir le morceau.
5. **Mixez.** À l'étape [Mixer], la console règle le niveau, la place et l'espace de chaque piste pendant que le morceau joue. Le guide mesure le mélange et le juge en cinq points ; chacune de ses propositions s'écoute avant d'être gardée (voir [4. Mixer](#atelier-mixer)).
6. **Masterisez.** À l'étape [Masteriser], choisissez la destination — [Écoute en ligne -14] convient à la plupart des usages —, puis [Mesurer le morceau] : le guide dit ce qui sépare le morceau de sa cible, et le geste qui l'y mène (voir [5. Masteriser](#atelier-masteriser)).
7. **Sortez-le.** À l'étape [Sortir], [Exporter le morceau fini…] écrit le fichier audio : mixé, masterisé, prêt à être écouté partout. [Écrire le morceau] le pose aussi sur la carte — chargez-le sur la machine et appuyez sur PLAY.

!!! retenir Le guide accompagne, il ne décide pas
    Il distingue ce qui est sans doute une erreur, ce qui mérite une écoute, et ce qui est un choix : [C'est voulu] le fait taire sur ce point, et il s'en souvient.

**Le Deluge au bout du câble.** Branché en USB, la pastille de la barre du haut passe à l'or, puis au vert ; le chapitre [Brancher le Deluge](#brancher) dit les deux réglages à faire une fois sur la machine. Avec le firmware 1.3, la carte reste dans le Deluge : ce que vous enregistrez sur la machine arrive dans l'atelier, et ce que l'atelier écrit lui revient par le câble (voir [La carte reste dans le Deluge](#carte-dans-le-deluge)).

!!! astuce F1, partout
    Sur n'importe quelle page, [[F1]] ouvre ce manuel au chapitre qui la décrit.

!!! pro Quand l'essentiel ne suffit plus
    Graines, accords un à un, groove, rythmes euclidiens, exports MIDI : [[Ctrl+E]] passe en mode avancé (voir [Simple ou avancé](#niveau)).

@partie espace-accueil Dashboard | L'accueil | Par où commencer, où en est le morceau — et le mémo du musicien

# Accueil {#tableau-de-bord page=Dashboard}

> Par où commencer, et où en sont votre carte et votre Deluge.

L'accueil est la première page. Il se lit de haut en bas : votre morceau, ce que vous voulez faire, ce qui demande votre attention, puis l'état de la carte et de la machine.

## Votre morceau {#votre-morceau}

En tête, la carte du morceau en cours : son résumé — genre ou nom, tonalité, longueur —, et **le ruban des six étapes** de l'atelier, [Idée], [Développer], [Structurer], [Mixer], [Masteriser], [Sortir]. Chacune dit où elle en est, comme dans l'atelier : « 6 sections · 2 min 53 », « à mesurer », « écrit sur la carte » ; une étape faite porte une coche. L'étape où vous en étiez est allumée, et le treillis de la carte prend sa couleur.

- Un clic sur **une étape** ouvre l'atelier dessus.
- [Reprendre] l'ouvre là où vous l'avez laissé.

Le ruban redit ce que l'atelier a dit en dernier : au lancement, il le lit dans la fiche que l'atelier garde avec le morceau — sans rouvrir le morceau ni refaire de mesure. Un morceau gardé avant cette version, ou dans l'autre langue, montre ses étapes sans leur état ; il le retrouve dès que l'atelier le rouvre.

**Sans morceau en cours**, la carte propose les deux départs : [Partir d'une boucle du Deluge] — le choix d'un morceau de la carte, qui s'ouvre dans l'atelier — ou [Composer selon un genre], qui ouvre l'atelier sur son étape [Idée].

## Que voulez-vous faire ? {#portes}

Quatre portes, chacune à la couleur de la page où elle mène :

| Porte | Où elle mène |
|---|---|
| [Un nouveau morceau] | l'[atelier](#atelier), sur sa première étape : un genre, puis le morceau entier, composé en une seconde. Le morceau en cours, s'il y en a un, est rangé parmi les brouillons |
| [Continuer un morceau du Deluge] | le choix d'un morceau de la carte — les derniers reçus du Deluge en tête —, qui s'ouvre dans l'atelier |
| [Créer un son] | le [générateur](#generateur), sur son onglet des presets de synthé |
| [Explorer mes sons] | la bibliothèque, en commençant par les échantillons |

## Votre carte Deluge {#accueil-sans-carte}

Sans carte, ce panneau prend la place des chiffres : [Indiquer le dossier] mène aux réglages, [Détecter la carte] cherche sur les lecteurs branchés. Les portes restent ouvertes : l'atelier compose sans carte, et ne la demande que pour écrire.

## À faire maintenant {#a-faire}

Le bandeau ne donne **qu'une** suggestion — la plus utile à cet instant — et le bouton qui l'exécute ou qui mène à l'endroit exact. Son pad prend la couleur de la page où il mène. L'ordre suit le risque, pas les fonctions :

| Situation | Suggestion | Bouton |
|---|---|---|
| la carte n'a jamais été lue | l'analyser | [Analyser la carte] |
| aucune sauvegarde de la carte | sauvegarder, avant toute correction | [Sauvegarder] |
| la sauvegarde n'a pas encore ce que le Deluge a enregistré | la mettre à jour | [Mettre à jour la sauvegarde] |
| des presets réclament des échantillons absents | les retrouver | [Les retrouver] |
| des fichiers en double | les voir | [Voir les doublons] |
| plus de 200 échantillons inutilisés | les ranger | [Les ranger] |

Quand rien ne cloche, le bandeau disparaît : les portes, au-dessus, proposent déjà de créer.

## Le Deluge et le PC {#deluge-et-pc}

Ce panneau dit où en est le lien avec la machine, ce qui attend de partir vers elle, et ce qui en est arrivé. Son pad change de couleur :

| Pad | Signification |
|---|---|
| vert | le Deluge est branché, et sa carte s'ouvre par le câble USB |
| or | le Deluge est branché, mais sa carte ne s'ouvre pas par USB : il faut le firmware 1.3 |
| ambre | synchronisation en cours |
| gris | le Deluge est débranché ; ou bien la sauvegarde est ouverte, en lecture seule |
| cyan | la carte est ouverte directement, dans un lecteur du PC |

Ses commandes : [Synchroniser], pour échanger tout de suite avec le Deluge ; [Envoyer des fichiers…], pour choisir des sons ou des presets du PC à poser sur la carte ; et, quand la sauvegarde est ouverte, [Carte du Deluge…], qui mène aux réglages. La liste **Reçu du Deluge** montre les six derniers morceaux, presets, kits ou sons arrivés de la machine : un clic ouvre chacun sur sa page, sélectionné. Si votre sauvegarde a du retard sur la carte, une ligne le dit, avec [Mettre à jour la sauvegarde].

Le cadre en pointillé le rappelle : des fichiers glissés n'importe où sur la fenêtre partent sur le Deluge (voir [Échanger des fichiers](#echanges)).

## Contenu de la carte {#contenu}

Six tuiles : **Échantillons**, **Presets de synthé**, **Kits**, **Morceaux** — un clic ouvre la page correspondante —, la **durée d'audio** totale des échantillons, et l'**espace libre**. Sur un dossier plutôt qu'une carte, cette dernière tuile dit « Libre sur le disque » : ce sont les chiffres du disque de l'ordinateur.

## Carte {#carte}

Le chemin de la carte, une jauge de remplissage, l'espace occupé dont celui des échantillons, la date de la dernière analyse, et [Analyser la carte] [[Ctrl+R]], qui relit ce qui a changé. Pendant une analyse, [Arrêter] l'interrompt sans rien perdre de ce qui est lu.

## État de santé {#etat-sante}

La note de santé dans son anneau, l'appréciation d'ensemble, et les trois anomalies les plus graves. **Chaque anomalie est un lien** : un clic mène à l'onglet de la page Santé qui la répare. [Voir le détail] ouvre le diagnostic complet. Tant que la carte n'a pas été analysée, aucune note n'est affichée : annoncer une carte en bon état sans l'avoir lue serait un mensonge.

## Répartition des échantillons {#repartition}

En mode avancé, les dix dossiers qui contiennent le plus d'échantillons, regroupés au deuxième niveau (`SAMPLES/DRUMS` plutôt que chacun de ses sous-dossiers), chacun avec une rangée de pads qui se lit comme un niveau sur la machine.

# Mémo {#memo page=Toolbox}

> Les questions qu'on se pose en cours de morceau, et qu'on résout d'habitude avec un carnet : gammes, tempos, tonalités compatibles, valeurs du Deluge.

Quatre onglets : [Gammes et accords], [Calculatrice], [Mixage harmonique] et [Aide-mémoire]. Aucun n'a besoin de la carte, sauf la recherche par tonalité. Ce qui sert à composer — progressions, rythmes, grooves, structures — est passé dans l'[atelier](#atelier), où cela s'écrit en morceau.

## Gammes et accords {#theorie}

**Gamme.** Choisissez une **Tonique** et une **Gamme** parmi vingt-sept — des modes classiques aux gammes du monde (hijaz, hirajoshi, in sen…). Le clavier surligne ses notes, la liste les nomme, et la ligne `<modeNotes>` donne la gamme telle que le Deluge l'écrit dans ses morceaux ; [Copier] la place dans le presse-papier.

**Accords de la gamme.** Le tableau donne chaque degré, son accord et ses notes ; un clic sur une ligne surligne l'accord sur le clavier.

## Calculatrice {#calculatrice}

- **Tempo** : pour le BPM choisi, la durée d'une mesure, et un tableau des divisions — droites, pointées, en triolet — en millisecondes, avec la fréquence d'un LFO calé dessus. De quoi régler un délai ou un LFO à la main.
- **syncLevel du Deluge** : la correspondance entre la valeur écrite dans les fichiers et la division rythmique (7 = double-croche).
- **Mémoire et durée** : le poids d'un enregistrement selon sa durée, sa fréquence, sa résolution et ses canaux — et combien de minutes la place restante sur la carte permet d'enregistrer dans ce format.

## Mixage harmonique {#mixage-harmonique}

La **roue de Camelot** : chaque tonalité majeure, sa relative mineure, leurs codes et les tonalités compatibles. Deux morceaux s'enchaînent sans fausse note si leurs codes sont identiques, voisins d'un cran, ou s'ils échangent majeur et mineur relatif.

**Chercher dans la bibliothèque** : tapez une tonalité (Am, C, F#m), puis [Chercher] — la liste montre les échantillons de la carte dans cette tonalité ou une tonalité compatible, avec leur tempo. Il faut l'analyse acoustique.

## Aide-mémoire {#aide-memoire}

Les valeurs du Deluge qu'on oublie toujours : résolution rythmique, échelle des paramètres et des câbles de modulation, format des notes, conditions de probabilité, gammes, `syncLevel`, arpégiateur, rangées de kit, règles des noms de fichiers, firmware, notes du firmware 1.3, dossiers attendus, fréquence d'échantillonnage.

!!! astuce Le tempo du Deluge
    Quand le Deluge branché joue, son horloge peut donner le tempo de la calculatrice et de l'atelier : la case [Les outils suivent le tempo du Deluge], dans les réglages, cochée par défaut.

@partie espace-studio Atelier | L'atelier | Le morceau, de l'idée au fichier fini, en six étapes

# Atelier {#atelier page=Atelier}

> Du premier motif au morceau fini, en six étapes — une idée, la développer, la structurer, la mixer, la masteriser, la sortir —, avec un guide qui lit votre morceau et dit ce qui accroche.

[[figure atelier | Le studio : ses six étapes, le morceau toujours en vue, le plan de travail et le guide. | Idée ; une boucle du Deluge, ou un modèle composé selon un genre ; Développer ; piste par piste : ses notes, puis son son ; Structurer ; la boucle devient des sections ; Mixer ; la console, et les cinq points du guide ; Masteriser ; le son d'ensemble : niveau, couleur, crêtes ; Sortir ; un fichier audio fini, et le morceau du Deluge ; Le morceau ; une rangée par piste, une colonne par section, les notes de chaque clip en miniature ; Le plan de travail ; ce que demande l'étape affichée — ici, le rouleau d'un clip ; Le guide ; ce qu'il a lu, ce qui accroche, ce qu'il propose : à écouter avant de garder]]

## L'écran et ses six étapes {#atelier-etapes}

L'atelier tient en un écran, comme un studio : **le morceau**, toujours en vue, en haut ; **le plan de travail**, dessous, qui change avec l'étape ; **le guide**, à droite. Au-dessus, le ruban des étapes ; et, dans la barre du haut de la fenêtre, la barre du morceau.

**La barre du morceau** est le lecteur de l'atelier : tant qu'il est affiché, elle prend, dans la barre du haut, la place du lecteur des autres pages. Elle porte ce qui vaut à toute étape :

- le **pad vert** joue la section choisie dans la grille du morceau — huit mesures au plus, les pistes muettes en moins ; tant qu'aucun morceau n'est composé, il joue les accords du style ;
- le **carré** coupe l'écoute, et arrête un calcul en cours : rien ne part après lui. [[Espace]] fait de même, et relance l'écoute : la section choisie — ou, à l'étape Développer, le clip ou le son affiché ;
- le **pad de la boucle**, allumé d'office, fait tourner l'écoute jusqu'à l'arrêt : elle repart à son début, en mesure. Éteint, elle joue une fois ;
- l'**écran**, au milieu, dit le morceau en cours : d'où il vient, son genre ou son nom, sa longueur et sa durée — et son tempo et sa tonalité, quand la fenêtre est trop étroite pour les afficheurs. Chaque message de l'application y passe quelques secondes ;
- **trois afficheurs**, dans une fenêtre assez large : le tempo (« BPM »), la tonalité, et la **position** de ce qui joue — mesure, temps, double croche. La tonalité est celle que le guide **entend** dans le morceau (« Entendu ») dès qu'il l'a lu : elle peut ne pas être celle qui est réglée, et l'infobulle le dit ;
- les **deux flèches** défont et refont. La première revient sur le dernier geste — un son changé, un coup dessiné, un clip supprimé, une piste ou une section retirée, une correction du guide, et même un morceau recomposé —, la seconde le rejoue. [[Ctrl+Z]] et [[Ctrl+Y]] font de même ; l'infobulle de chaque flèche dit quel geste elle défait. Ce qui est déjà écrit sur la carte, lui, ne se défait pas ;
- [Morceau] ouvre un menu de deux entrées : [Ouvrir un morceau du Deluge…] (voir [Ouvrir un morceau du Deluge, et le finir](#atelier-completer)) et [Brouillons…] (voir [Les brouillons](#atelier-brouillons)).

**Le ruban des étapes** les montre dans l'ordre du travail : [Idée], [Développer], [Structurer], [Mixer], [Masteriser] et [Sortir], chacune un pad numéroté à sa couleur, reliées par un trait d'or. Un clic ouvre une étape. Sous son nom, une ligne dit où elle en est — « House · 123 BPM · La mineur », « 1 point à voir », « 6 sections · 3 min 45 », « 3 points sur 5 », « -14,1 LUFS · prêt » —, et une étape faite porte une coche. Les commandes de l'écran prennent la couleur de l'étape affichée.

Rien n'oblige à suivre l'ordre : toutes les étapes restent ouvertes, et l'on revient sur un son après avoir travaillé la structure. Tant qu'aucun morceau n'est composé, les étapes 2 à 6 le disent — « Pas encore de morceau » — et proposent les deux façons de commencer : [Composer un morceau], qui ramène à l'idée, et [Ouvrir un morceau du Deluge…].

Jusqu'à l'écriture, **rien n'est écrit sur la carte** : l'atelier compose même sans carte, et ne la demande que pour écrire, pour ouvrir un de ses morceaux, ou pour bâtir un kit avec vos échantillons.

!!! astuce Reprendre où l'on en était
    L'accueil s'en souvient : sa carte « Votre morceau » montre le ruban de ces six étapes, et [Reprendre] ramène à celle où vous étiez. Le morceau en cours survit aussi à la fermeture de l'application, et au changement de langue qui la relance : il est gardé sur l'ordinateur, et l'atelier le rouvre au lancement suivant, à la même étape.

## Le morceau, toujours en vue {#atelier-morceau}

La zone **Le morceau** montre le morceau entier, comme la grille du Deluge : **une rangée par piste, une colonne par section**. Chaque case est le clip que la piste joue dans la section, à la couleur de sa partie : ses **notes en miniature**, et sa lettre. Une case éteinte, la piste se tait. Les clips repris d'un morceau de la carte portent un coin clair. En tête de la zone, des pastilles disent la longueur et la durée du morceau, et le nombre de ses sections.

- Un clic sur **une case** ouvre son clip dans le plan de travail, au volet Notes de l'étape Développer. À l'étape Structurer, il change le clip que la piste joue là (voir [3. Structurer](#atelier-structure)). Un **clic droit** ouvre la liste des clips de la piste — d'où ils viennent, leur longueur — et le silence.
- Un clic sur **le nom d'une piste** la choisit : le plan de travail montre ses clips et son son.
- Un clic sur **l'en-tête d'une section** la choisit : c'est elle que joue le pad vert de la barre.
- Tant que le morceau n'a qu'une section, une colonne en pointillé — « la suite du morceau » — mène à l'étape Structurer, où la boucle devient des sections.

Devant le nom de chaque piste, **son pad d'écoute**, comme la colonne de pads de la machine : allumé, la piste s'entend. Un clic l'éteint — la piste se tait, ses cases s'estompent —, un second la rend ; un clic droit, ou Maj+clic, l'**isole** : elle joue seule. Après le nom, les touches **M** — muette — et **S** — seule — font de même. Tout cela ne vaut que pour l'écoute de l'ordinateur : le morceau écrit sur la carte garde toutes ses pistes.

En tête de la zone, un menu et deux boutons ajoutent ou retirent une piste : la **partie** qu'elle jouera, puis [Ajouter] — avec un son dans le style et un premier clip, qu'elle joue aussitôt dans la section choisie — ou [Retirer], qui retire la piste choisie, et ses cases de toutes les sections. Au niveau simple, la nature suit la partie : un kit pour la batterie, un synthé du Deluge pour le reste ; en mode avancé, un second menu la choisit — kit, synthé, MIDI ou CV.

Sous la grille, une ligne rappelle ce que fait un clic à l'étape affichée ; les infobulles le disent aussi, endroit par endroit. Dans une fenêtre basse, la grille serre ses rangées pour laisser sa place au plan de travail.

## Le guide {#atelier-guide}

Le guide lit votre morceau comme le ferait un musicien assis à côté de vous : il entend son ton, ses accords, ses motifs, la façon dont il est joué, puis dit **ce qui accroche** — sans prendre un choix pour une faute. Il se refait à chaque geste.

**Ce qu'il a lu** tient en quelques pastilles, en tête du panneau : le ton qu'il entend — qui n'est pas toujours la gamme réglée sur la machine —, le tempo, le jeu — « jeu calé » sur la grille, ou « joué à la main » — et le nombre de pistes. Le rouleau dore la tonique de ce ton-là.

**Ses constats** viennent ensuite, une carte chacun, les plus pressants d'abord. Chaque carte porte un verdict :

| Verdict | Ce qu'il veut dire |
|---|---|
| **Erreur probable**, en rouge | tout plaide la faute : une note isolée hors du ton, une note effleurée, un double déclenchement |
| **À écouter**, en ambre | le doute : cela frotte, mais ce peut être un choix — à vous de trancher, à l'oreille |
| **Voulu**, en vert | ce qu'un contrôle naïf prendrait pour une faute, et qui n'en est pas : le guide nomme le procédé — une figure transposée, une note de passage, un clip joué à la main |
| **Réglage**, en cyan | rien à corriger dans les notes : un réglage du morceau à accorder avec elles — la gamme d'usine, jamais réglée sur la machine |

Il regarde la gamme réglée, les notes hors du ton, deux versions d'un même degré qui sonnent ensemble — un Fa contre un Fa dièse —, la basse contre l'accord, les notes effleurées, les doubles déclenchements, les notes hors de la grille, la couture de la boucle, le registre de chaque partie, et la durée des sections. Seize notes d'un même ostinato font un constat, pas seize. Un morceau qui sort souvent du ton parle un langage, et la même note étrangère à trois endroits est une couleur : le guide n'y voit plus d'erreur probable, seulement des passages à écouter. De même, quatre notes très brèves dans un clip sont pour lui une manière de jouer — des notes d'ornement —, pas des pads effleurés.

Sur une carte :

- un clic la choisit : sa piste et son clip s'ouvrent au volet Notes, **les notes en cause cerclées**, et la piste contre laquelle elles frottent dessinée en filigrane ;
- [Tel quel] joue le passage comme il est ; à côté, un bouton par correction — « Jouer Si », « Retirer la note » — joue le passage **ainsi corrigé, sur une copie** : rien ne change tant que vous n'avez rien gardé. « Mon avis : » dit laquelle le guide choisirait, et pourquoi ;
- le bouton d'or — « Garder », suivi du nom de la correction écoutée — l'applique au morceau ; les flèches de la barre la défont ;
- [C'est voulu] dit au guide que ce n'est pas une erreur : la carte s'en va, il n'en parlera plus dans ce morceau, **et s'en souviendra pour les suivants** — ce que vous dites vouloir, il cesse peu à peu de le relever. Sur un constat « voulu », le bouton se lit [Compris] : il range la remarque ;
- [Pourquoi ?] déplie ses raisons : ce qui fait douter, et ce qui plaide pour un choix.

**Ses propositions**, sous les constats, portent une pastille d'or : ce qui manque à l'étape affichée, et de quoi l'entendre. À l'étape Développer : une partie absente — batterie, basse, accords, mélodie —, composée sur les accords lus dans le morceau ; des variations, quand chaque piste n'a qu'un clip ; une suite de quatre accords, pour sortir d'une boucle d'une mesure. À l'étape Structurer : la structure du genre, pour une boucle d'une seule section ; une entrée et une sortie allégées, quand tout joue partout. Chaque proposition offre jusqu'à trois variantes, qui s'écoutent avec le morceau, sur une copie ; le bouton d'or garde celle que vous avez écoutée, et les flèches la retirent.

**Aux étapes Mixer et Masteriser**, le guide ne lit plus les notes : il **mesure le son**. En tête du panneau, une liste nomme ce qu'il regarde — cinq points pour le mixage, sept pour le mastering —, chacun avec sa marque : une **coche verte**, le point est réglé ; un **rond plein**, il est à voir — ambre pour « à écouter », rouge pour une erreur probable — ; un **cercle vide**, il n'est pas encore mesuré. Un clic sur un point à voir amène sa carte sous les yeux. Tant que les points attendent leur mesure, une ligne, sous la liste, dit ce que fait le guide — « Je mesure le mélange » —, ou ce qu'il attend de vous. Le détail est aux deux étapes : [Les cinq points du guide](#atelier-points-mixage) et [Les points du guide](#atelier-points-mastering).

Quand rien n'accroche, le guide le dit, et vous laisse continuer. Au pied du panneau, « Ensuite : » annonce ce qui vient, et [Étape suivante] y mène.

La flèche, en tête du panneau, le replie en une languette au bord de l'écran, pour laisser la place au plan de travail ; un clic sur la languette le rouvre. Dans une fenêtre étroite, il est replié d'office et s'ouvre par-dessus le plan de travail.

!!! retenir Le guide propose, vous décidez
    Il ne corrige rien de lui-même et n'écrit rien sur la carte. Ses règles sont celles de la théorie musicale, des motifs de votre morceau, et de ce que vous lui avez dit vouloir : aucun service en ligne, aucun compte. Sa mémoire — vos « C'est voulu » — est un petit fichier, `guide.json`, dans le dossier de configuration de l'application.

## 1. L'idée {#atelier-style}

Un morceau commence de deux façons, et l'étape leur ouvre deux portes.

**Partir d'une boucle du Deluge.** La liste montre les huit morceaux les plus récents de la carte, les derniers reçus du Deluge en tête — ce que vous venez d'enregistrer sur la machine est sans doute ce sur quoi vous travaillez. [Ouvrir ce morceau], ou un double-clic sur son nom, ouvre le morceau choisi ; [Ouvrir un morceau du Deluge…] les montre tous ; [Brouillons…] rouvre un morceau gardé sur l'ordinateur. La suite est dite plus bas : [Ouvrir un morceau du Deluge, et le finir](#atelier-completer). Sans carte, la porte dit où l'indiquer ; la seconde reste ouverte.

**Composer un modèle.** À gauche, les vingt-deux **genres** du générateur, un pad chacun ; l'infobulle décrit le caractère du genre et sa plage de tempo. En choisir un place le tempo au milieu de cette plage, et coche l'arpège quand le genre en a l'habitude. Recliquer le genre en cours ne défait rien.

L'étape montre toujours **le style du morceau en cours** — repris au lancement, rouvert d'un brouillon ou rendu par les flèches, il y remet son genre, son tempo, sa tonalité et ses parties. Un morceau déjà composé garde son tempo quand vous essayez un autre genre : c'est la prochaine composition qui prendra celui du genre, à moins que vous ne régliez le compteur entre-temps — une ligne le dit. Pour un morceau venu de la carte, qui ne dit pas son genre, le pad choisi devient le sien : ses sons et ses clips neufs en seront.

**Tempo et tonalité** :

- **Tempo**, en BPM. Un morceau en cours le prend aussitôt.
- **Tonique** et **Gamme** — accords, basse et mélodie restent dans la gamme, que le clavier montre ; le morceau écrit la donne au mode gamme du Deluge.
- **Ambiance** — celle de la progression d'accords : mélancolique, house, jazz… Par défaut, celle du genre.
- En mode avancé, **Couleur** — triades, septièmes, neuvièmes ou accords suspendus ; par défaut, ce que l'ambiance appelle — et **Graine** : même graine et mêmes réglages, même morceau ; le dé en tire une nouvelle.

**Les accords**, en mode avancé, montre la suite d'accords qui servira, chacun avec ses notes ; un clic en surligne un sur le clavier. [Écouter les accords] les joue tenus, sur un son de nappe du style. [Autres accords] tire une autre suite dans la même ambiance ; [Autre accord] remplace l'accord choisi par un autre de même fonction — tonique, sous-dominante, dominante —, et le reste de la suite ne bouge pas.

**Les parties** dit ce que le morceau contient : [Batterie], [Basse], [Accords], [Arpège], [Mélodie]. En mode avancé, la liste à côté de chacune dit où elle joue :

| Nature | Où joue la partie |
|---|---|
| Kit | un kit du Deluge, bâti avec vos échantillons — c'est la batterie |
| Synthé | un synthé du Deluge, dont le son est généré dans le style |
| MIDI | un appareil extérieur, que le Deluge pilote sur le canal choisi (1 à 16) |
| CV | un synthé modulaire, par la sortie CV choisie (1 ou 2) — une note à la fois |

**Caractère des sons**, en mode avancé, reprend les six curseurs du générateur — Brillance, Mouvement, Espace, Saleté, Largeur, Complexité —, mais pour **tous** les synthés du morceau à la fois : c'est ce qui les fait sonner ensemble.

[Composer le morceau], en tête du plan de travail, fabrique alors le projet : une piste par partie cochée, un son dans le style pour chacune, un premier clip, et la **structure du genre** — intro, montée, thème, cassure… — avec les variations qu'elle appelle : une batterie allégée pour l'intro, sans grosse caisse pour la cassure, ornée pour le sommet ; au second sommet, la mélodie répond à la première et la basse s'enrichit. L'atelier passe ensuite à l'étape Développer.

Le morceau composé, le bouton devient [Recomposer le morceau] : il fait un morceau neuf à la place de celui en cours, après une question — l'ancien n'est pas perdu, il rejoint [les brouillons](#atelier-brouillons). Un réglage du style changé ensuite ne touche pas au morceau — le compteur de tempo excepté, qu'il prend aussitôt — : il vaut pour la prochaine composition, et une ligne le rappelle.

## 2. Développer {#atelier-clips}

Le morceau se travaille piste par piste. Choisissez-en une — un clic sur son nom dans la grille du morceau, ou sur une de ses cases — : le plan de travail prend sa couleur et montre ses deux volets, [Notes] et [Son]. Le guide, à côté, dit ce qui accroche dans ses notes, et ce qui manque au morceau.

Au volet [Notes], la piste a ses clips, nommés A, B, C… : la liste dit d'où vient chacun — généré, variation ou copie d'un autre, vide, ou repris du morceau d'origine — et sa longueur. Dessous, le clip lui-même, ses mesures numérotées. Pour une batterie, ses rangées, de bas en haut. Pour un synthé, **le rouleau** : à gauche un clavier, dont la tonique est dorée et les notes de la gamme éclaircies ; les notes sur leur hauteur ; dessous, une bande de barres qui dit la force de chacune. Une ligne dit combien le clip a de notes et dans quelles sections il joue.

L'écoute est au-dessus de la grille :

- [Écouter le clip] le joue sur l'ordinateur, avec le son de sa piste ; une barre blanche suit la lecture dans la grille.
- [En boucle], allumé d'office, le fait tourner jusqu'à l'arrêt — le carré de la barre du morceau, ou [[Espace]] : il repart à son début, en mesure, sa réverbération enchaînée d'un tour au suivant. Éteint, le clip joue une fois. Le même réglage vaut pour les sections, et se lit aussi sur le pad de la boucle ; quitter l'atelier arrête la boucle.
- [Avec le morceau] le fait entendre **avec les autres pistes** : celles de la première section où il est placé, à défaut de la section choisie dans la grille du morceau. C'est ainsi qu'on juge une variation — dans son contexte, pas toute seule. Les pistes muettes se taisent ; la sienne s'entend toujours.
- [Varier] ouvre le menu des variations ; la variation choisie s'**ajoute** à la piste comme un clip neuf, l'original reste.

!!! astuce La boucle suit vos gestes
    Pendant qu'un clip ou une section tourne, ce que vous changez s'entend une fraction de seconde plus tard, **sans relancer la boucle** : un coup allumé, une note tirée, une case de la grille, une piste coupée ou isolée, un volume retouché. Le son est recalculé un instant après votre dernier geste et prend la place de l'ancien à la même mesure. Seul un changement de durée — un clip doublé, un tempo — la fait repartir du début.

**La batterie se dessine à la souris** : un clic dans la grille allume un coup, un second l'éteint ; un **clic droit** change sa force — fort, moyen, doux —, que la teinte du pad montre : de quoi poser des notes fantômes. La grille d'un kit de l'atelier montre toujours la grosse caisse, la caisse claire, le clap et les deux charleys, même sans coup : de quoi ajouter un clap là où il manque. Un clic sur le **nom d'une rangée** fait entendre son coup, seul. **Les notes d'un synthé aussi** : un clic sur une case vide pose une croche à cette hauteur ; **tirer vers la droite** avant de relâcher lui donne la longueur parcourue ; un clic sur une note la retire, un clic droit change sa force.

**Une note se tire aussi** — une fausse note se corrige sans refaire le clip :

| Geste | Effet |
|---|---|
| tirer une note par son corps | elle se déplace, en temps et en hauteur, d'un pas à la fois |
| tirer son bord droit | elle s'allonge ou se raccourcit |
| tirer une barre de la bande des forces | sa force exacte, de 1 à 100 |
| cliquer une touche du clavier | la note s'entend, seule, avec le son de la piste |

Le curseur dit le geste : une double flèche sur le bord d'une note, une main sur son corps ; un contour doré montre où elle ira avant que vous la lâchiez. Deux notes de même hauteur ne se chevauchent pas — la machine ignorerait la seconde — : une note déplacée ou rallongée s'arrête où commence la suivante, et ne se pose pas dans une autre. Pendant une écoute, une touche du clavier ne l'interrompt pas : la boucle joue déjà ce son.

**Le rouleau en grand.** [Agrandir] — ou [[F11]] — ouvre **l'éditeur de clip** : une fenêtre à part, à agrandir à volonté, où le rouleau a toute la place. Tout le clavier y est, du do −2 au sol 8, chaque note sur une rangée de taille fixe ; la fenêtre s'ouvre sur les notes du clip. La molette défile en hauteur ; avec [[Maj]], dans le temps ; avec [[Ctrl]] elle grossit les rangées, avec [[Ctrl+Maj]] le temps. Les touches − et +, après **Hauteurs** et **Temps**, font de même, et [Tout voir] remet le clip entier dans la largeur, ses notes au milieu. Tirer une note près d'un bord fait défiler la vue ; pendant l'écoute, la vue suit la barre blanche. Au pied de la fenêtre, la note que survole la souris et sa place : « Mi3 — mesure 2, temps 3 ».

L'éditeur montre **le clip choisi dans l'atelier** et le suit : changez de piste ou de clip dans la grille du morceau, il change avec vous. Ce que vous y dessinez est dans le morceau ; [Défaire] et [Refaire] — [[Ctrl+Z]], [[Ctrl+Y]] — valent pour les deux fenêtres. [Écouter le clip], [En boucle], [Avec le morceau], [Octave −] et [Octave +] y sont ceux du volet [Notes], au même réglage ; [[Espace]] écoute ou arrête, [[Échap]] ferme la fenêtre, qui retient sa place et sa taille. Une batterie s'y dessine de même, ses rangées plus hautes ; quand le kit en a beaucoup, elles défilent.

**Un clip venu du Deluge se retouche comme les autres** : la ligne sous la grille le rappelle, vos retouches iront dans une nouvelle version du morceau, et l'original reste tel quel (voir [6. Sortir](#atelier-ecrire)). Le clip de batterie d'un morceau du Deluge montre les rangées qu'il porte dans ce morceau ; pour y faire jouer un son qu'il n'a pas, passez par un clip neuf.

Sous la grille, les clips de la piste :

- [Nouveau clip] en fabrique un autre, de la longueur choisie à côté (une, deux, quatre ou huit mesures), sur la progression du morceau.
- [Clip vide] en ouvre un sans note, de la même longueur, à dessiner entièrement.
- [Dupliquer] en fait une copie, à retoucher sans toucher à l'original.
- [Doubler la longueur] le rend deux fois plus long en répétant son contenu, jusqu'à seize mesures — le geste de la machine : quatre mesures en deviennent huit, dont on varie la seconde moitié.
- [Supprimer le clip] le retire ; les sections qui le jouaient se taisent pour cette piste.
- [Clip en MIDI…], en mode avancé, écrit le clip dans un fichier `.mid`, hors de la carte ; une batterie part sur le canal 10.
- [Importer un clip MIDI…], en mode avancé, fait le chemin inverse : un fichier `.mid` — une ligne de basse jouée dans le DAW, un rythme trouvé ailleurs — devient un clip neuf de la piste choisie. S'il a plusieurs pistes, l'application demande laquelle reprendre (pour une batterie, celles du canal 10 sont proposées d'abord). Les temps du fichier deviennent des pas, son tempo est ignoré : le clip prend celui du morceau, et dure les mesures entières que ses notes occupent, seize au plus. Pour une batterie, chaque note prend le rôle que lui donne la batterie General MIDI — 36 la grosse caisse, 38 la caisse claire, 42 la charley fermée… ; une note sans rôle est laissée de côté, et la barre d'état le dit.
- Pour un synthé, **Hauteur** : [Octave −] et [Octave +] déplacent toutes ses notes d'une octave — une basse composée trop haut se descend d'un clic.

| Pour un synthé | Pour une batterie |
|---|---|
| **rythme** — le même dessin, décalé : anticipations, notes répétées | **ornements** — notes fantômes, charleys, percussion ; l'ossature intacte |
| **notes** — le même rythme, d'autres notes : voisines, quinte, renversements | **remplissage** — un roulement sur la fin de la dernière mesure |
| **plus** — des notes de passage, des levées, des relances | **légère** — ni caisse claire ni clap, pour une intro ou une fin |
| **moins** — les temps forts seuls, tenus | **cassure** — sans grosse caisse : la tension retombe |
| **réponse** — la première moitié gardée, la seconde lui répond | **doublée** — des charleys deux fois plus serrés |
| **octave** — des sauts d'octave, ou le registre déplacé | **demi-temps** — la caisse claire sur le troisième temps |
| **fin** — la dernière mesure prépare le retour au début | **montée** — un roulement qui s'accélère jusqu'à la fin |
| **vivante** — des notes en plus, à 50 %, et quelques-unes à 75 % : la ligne change d'un tour à l'autre | **vivante** — coups fantômes au hasard, une charley ouverte une fois sur deux, une relance tous les quatre tours |
| | **roulement FILL** — un roulement qui ne joue que le bouton FILL tenu ; le motif qu'il remplace se tait pendant ce temps |

Une variation garde la tonalité et la progression : une note qui bouge reste dans la gamme, et la quinte d'une basse est celle de l'accord du moment.

### Les conditions des notes {#atelier-conditions}

Comme sur la machine, une note peut ne pas jouer à chaque tour du clip : c'est ce qui fait vivre une boucle de quatre mesures pendant toute une section. L'atelier les écrit dans le morceau, et l'ordinateur les fait entendre selon les règles du firmware.

- **Une probabilité** — 75 %, 50 %, 25 % : à chaque tour, la note est tirée au sort. Deux notes de même probabilité, au même instant, partagent leur tirage ; quand toutes les notes d'un instant sont incertaines et que leurs probabilités font 100 %, **une seule** joue — 30 % et 70 % font un « ou bien, ou bien ».
- **Une itération** — « 1 sur 2 » joue au premier tour, au troisième, au cinquième… ; « 2 sur 2 » aux autres ; « 1 sur 4 » une fois tous les quatre tours : une relance en fin de phrase.
- **Le remplissage** — une note **Remplissage** ne joue que pendant que vous tenez le bouton FILL du Deluge ; une note **Sauf remplissage** se tait pendant ce temps. Un roulement prêt à lancer en direct.

!!! attention Le bouton FILL est à régler sur la machine
    Le bouton FILL du Deluge, c'est SYNC-SCALING, une fois `SETTINGS` ▸ `COMMUNITY FEATURES` ▸ `Sync Scaling Action` réglé sur `Fill mode` (`FILL` sur l'écran à sept segments). D'usine, il garde son rôle de synchronisation, et une note de remplissage ne joue jamais — sauf par la commande MIDI globale « FILL », qu'on peut apprendre à un contrôleur. Quand votre carte dit que le réglage manque, l'atelier vous le rappelle en posant un remplissage.

Une note n'en porte qu'une à la fois : c'est ce que garde un morceau du format de l'atelier (c1.2), que la machine 1.3 relit tel quel. La grille les montre : une note incertaine est plus petite et plus sombre, à proportion de sa chance de jouer ; un cartouche dit sa condition — « 50 », « 1/2 », « F » — ou, quand la case est trop petite, un point blanc ; un liseré d'or pointillé entoure une note de remplissage, un liseré plein une note « sauf remplissage ». La ligne sous la grille compte les notes qui ont une condition.

**Poser une condition**, en mode avancé : au-dessus de la grille, la liste **Clic gauche** — d'ordinaire « Poser ou retirer des notes » — propose les conditions. Choisissez-en une, puis cliquez sur les notes ou les coups à marquer ; un second clic sur une note qui l'a déjà la rend à « Toujours ». Revenez à « Poser ou retirer des notes » pour dessiner de nouveau. Chaque condition posée se défait.

**À l'écoute**, un clip qui porte des conditions se déroule sur assez de tours pour qu'on les entende — deux pour du hasard, quatre pour un « 1 sur 4 », huit mesures au plus — et la boucle tourne sur ces tours-là ; une note de remplissage se tait, comme sur la machine sans le bouton FILL. Dans une section, chaque clip compte ses tours depuis le début de la section.

### L'automation d'un clip {#atelier-automation}

Comme sur la machine, un clip de synthé peut faire bouger un réglage de son son d'un bout à l'autre : une coupure qui s'ouvre sur une montée, un volume qui monte sur une intro, un panoramique qui balance. En mode avancé, dans les réglages fins du clip, la rangée **Automation** :

- le réglage — Coupure, Résonance, Volume ou Panoramique ;
- la forme — **montée** (de la première valeur à la seconde), **descente**, **vague** (jusqu'au milieu, puis retour), **par mesure** (la montée recommence à chaque mesure), **balancement** (d'une valeur à l'autre à chaque temps) ;
- les deux valeurs, au cran de la machine ; la seconde est proposée à la valeur du son, la première vingt crans dessous.

[Poser la courbe] la pose sur le clip — une courbe du même réglage est remplacée — et elle s'entend aussitôt, l'écoute suivant la courbe note par note ; [Retirer la courbe] rend au réglage la valeur du son. La grille la trace en marches blanches, son nom et ses valeurs en tête ; la ligne sous la grille la rappelle. Un clip doublé double sa courbe.

Le morceau écrit garde la courbe dans le clip, au format de la machine : la valeur, puis un nœud par double-croche où elle change. Un clip qui en porte n'est pas replié sur sa plus courte boucle, la courbe courant sur toute sa longueur. Ouvrir un morceau du Deluge reprend les courbes de ses clips — en marches comme en nœuds interpolés — et l'atelier les fait entendre ; en changer une fait rebâtir le morceau à l'écriture.

!!! astuce Une montée d'un clic
    À l'étape Structurer, choisissez la section qui prépare le refrain, puis [Montée du filtre] : chaque synthé qui y joue reçoit une copie de son clip, à la durée de la section (seize mesures au plus), dont la coupure s'ouvre de vingt crans sous la valeur du son jusqu'à elle. Les autres sections gardent leurs clips ; la flèche de retour défait le tout.

!!! astuce Une boucle qui respire
    Partez d'un clip qui vous plaît, puis [Varier] ▸ **vivante** : rien de ce qui fait le motif ne change, mais la machine y ajoute, d'un tour à l'autre, ce qu'un batteur ajouterait. Et [Varier] ▸ **roulement FILL** donne une version à jouer en direct : laissez-la tourner, tenez FILL au moment voulu.

### Les réglages fins, en mode avancé

Pour une batterie :

- **Groove** : swing d'échantillonneur en pourcentage (MPC 54 % à 71 %), jeu « laid-back » derrière le temps ou « en avant » ; le curseur **Swing** en ajoute librement. [Appliquer le groove] part toujours du motif droit : un second clic remplace le premier groove au lieu de s'y ajouter. Quand c'est possible, la barre d'état donne le réglage de swing équivalent sur le Deluge.
- **Euclidien** : un nombre de **coups** répartis le plus régulièrement possible sur un nombre de **pas**, décalé par la **rotation** ; [Ajouter la rangée] l'ajoute au clip, répété sur toute sa longueur. Sur la carte, la rangée reçoit une percussion de votre bibliothèque.

Pour les accords et la basse d'un morceau de l'atelier, **Style de jeu** choisit leur façon d'occuper la mesure : accords tenus, en blanches, sur les contretemps, en stabs, en charleston ; basse sur la fondamentale, pulsée, sur les contretemps, roulante, en octaves, syncopée, en marche, acide. Choisir un style fait un clip neuf, joué ainsi : comparez-le à l'ancien, puis placez-le dans une section.

## Le son d'une piste {#atelier-sons}

Le volet [Son] montre le son de la piste choisie, son nom et sa description.

- [Écouter le son] le joue — sur le Deluge si l'écoute y est réglée, sinon calculé par l'ordinateur comme le Deluge le calcule ; une batterie joue son premier clip.
- [Autre son] en tire un autre du même style pour un synthé ; pour une batterie, un autre kit bâti dans votre bibliothèque. Le son remplacé n'est pas perdu : il rejoint la liste des **sons essayés**, sous les boutons — le plus récent en tête —, et [Reprendre ce son] le rend à la piste.
- [Choisir sur la carte…] prend pour la piste un preset ou un kit de la carte, choisi dans l'index.
- [Modifier le son…], en mode avancé, ouvre l'éditeur du son (voir [Modifier un son à la main](#atelier-modifier-son)).
- **Volume** règle le niveau de la piste dans le morceau, au cran de la machine — de 0 à 50 —, avec sa valeur en décibels : celui du son pour un synthé, celui du kit pour une batterie. Il s'entend dès l'écoute suivante, s'écrit avec le morceau, et **reste celui de la piste** quand elle change de son — [Autre son] ne défait pas un équilibre réglé. C'est le même curseur que la tranche de la piste, à l'étape Mixer. Une piste MIDI ou CV, dont le son est ailleurs, n'en a pas.
- Une piste MIDI ou CV montre son **canal**, qui se change ici.

**Une piste venue du Deluge garde son son** : l'atelier le lit dans le morceau et le fait entendre tel quel, à son niveau. Lui donner un autre son, d'ici, fait rebâtir le morceau à l'écriture (voir [6. Sortir](#atelier-ecrire)) ; son volume et les sons de son kit se règlent sur la machine.

Pour une batterie de l'atelier, **Le kit** liste ses rangées et le son de chacune. [Écouter la rangée] joue la rangée choisie telle que le kit la joue ; si l'écoute au clic est réglée ([Réglages](#reglages-ecoute)), la choisir suffit. Une rangée ne vous plaît pas ? [Autre son pour la rangée] : un autre son du même rôle la remplace — de la même machine d'abord, d'une voisine ensuite —, sans toucher au reste du kit, et s'entend aussitôt. Vous cherchez *la* bonne caisse claire ? [Choisir l'échantillon…], ou un double-clic sur la rangée, montre tous les sons de votre bibliothèque qui peuvent la jouer, la même machine en tête : un clic en écoute un, [Utiliser ce son] le prend (voir [Construire un kit](#construire-kit)). La flèche de retour, ou [[Ctrl+Z]], rend l'ancien.

**Variantes dans le style** : [Proposer 8 variantes] en propose huit du son de la piste. Chacune ne touche qu'**un** aspect : soit un aspect tiré à nouveau — le timbre, le filtre, les enveloppes, le mouvement, l'espace, la largeur, les modulations —, soit un curseur poussé — plus brillant, plus sombre, plus sale, plus large, plus d'espace… Le reste du son ne bouge pas, et rien ne sort du genre. Un clic écoute une variante ; un double-clic, ou [Adopter], la donne à la piste.

!!! retenir Plus sale, c'est le même son en plus sale
    Chaque décision du son — la coupure, la saturation, la forme des LFO — a son propre tirage. Pousser la saleté ne change donc que ce qui dépend d'elle : on obtient le même son, en plus sale, et non un autre son.

## Modifier un son à la main {#atelier-modifier-son}

[Modifier le son…], en mode avancé, ouvre l'éditeur du son de la piste choisie, un synthé neuf ; le son d'une piste du morceau d'origine lui appartient et ne se modifie pas ici. Le même éditeur s'ouvre depuis le [Générateur](#generer).

Ses sept onglets suivent les menus du Deluge : **Voix** (moteur, jeu, transposition, glissé, volume, panoramique, unisson), **Oscillateurs** (formes, accords, niveaux, largeur d'impulsion, bruit ; les modulateurs en FM), **Filtres** (passe-bas et passe-haut, avec leur courbe), **Enveloppes**, **LFO**, **Effets** (réverbération, délai, mod FX, saturation, réductions, égaliseur) et **Modulations**. Passer en FM éteint les filtres, comme sur la machine.

Chaque encodeur montre le cran que vous liriez sur la machine, de 0 à 50, et dessous **ce qu'il vaut sur le Deluge**, calculé par les lois de son firmware : « 1,8 s » pour un decay de 13, « 237 Hz » pour une coupure de 19. Un encodeur se règle en glissant vers le haut ou vers le bas, à la molette ou aux flèches du clavier ; Maj affine le geste, un double-clic le ramène au milieu. Les enveloppes se tirent aussi à la souris, sur leur courbe.

Dans **Modulations**, chaque ligne relie une source à un réglage, avec une profondeur de −50 à +50 et une polarité ; à côté, ce que fait la modulation : « ±4,0 octaves », « ±0,34 demi-ton ». [Ajouter une modulation] en crée une, [Retirer] l'enlève.

!!! retenir Au repos, une enveloppe tire le réglage vers le bas
    Sans polarité, une source va de −1 à +1 : une enveloppe vaut −1 au repos et tire la coupure sous son cran. Unipolaire, elle va de 0 à 1 et ne fait qu'ouvrir.

[Écouter] joue le son tel qu'il est réglé ; avec [Écouter en réglant], il se rejoue un instant après chaque geste. Sous les onglets, une ligne résume ce qui a changé. [Revenir au son de départ] oublie tout, [Annuler] ferme sans rien changer, [Garder ce son] donne le son à la piste. Rien n'est écrit sur la carte : le son le sera avec le morceau. La piste se dit alors retouchée à la main, et ses **variantes dans le style gardent vos retouches** : chacune change au son retouché ce qu'elle aurait changé au son généré. Un réglage que vous avez tourné l'est d'autant ; une forme d'onde ou un type de filtre que vous avez choisis restent, sauf si la variante a pour objet de les changer (« Autre timbre », « Autre filtre ») ; une modulation que vous avez ajoutée reste, une modulation retirée le reste. Une variante qui ne changerait plus rien — la coupure déjà au maximum pour « Plus brillant » — laisse sa place à la suivante.

## Jouer sur le Deluge {#atelier-direct}

Au volet Notes, [Jouer sur le Deluge] envoie le clip à la machine, en boucle, sur le canal réglé pour le Deluge — celui que suit [MIDI Follow](#midi-follow). Le Deluge le joue donc **dans le clip ouvert** sur la machine. Si elle est en lecture, le clip part au début de sa boucle suivante, calé sur son horloge ; à l'arrêt, il joue au tempo du morceau. Un nouveau clic sur le bouton l'arrête.

!!! attention En enregistrement, le clip s'inscrit
    Machine en enregistrement (REC), les notes entrent dans le clip ouvert, comme si vous les jouiez : ouvrez d'abord, sur le Deluge, le clip qui doit les recevoir. Rien d'autre n'est envoyé — ni réglage, ni fichier.

Le Deluge doit être branché et connecté ([Se connecter](#se-connecter)), et MIDI Follow réglé sur la machine ([Deux réglages sur la machine](#reglages-machine)).

## 3. Structurer {#atelier-structure}

Une boucle devient un morceau quand elle a des sections : une entrée, un thème, une cassure, une sortie. À cette étape, la grille du morceau sert à les composer : un clic sur une case fait jouer à la piste son clip suivant, puis le silence, puis à nouveau le premier. Un **clic droit** ouvre la liste de ses clips — d'où ils viennent, leur longueur — et le silence : on choisit d'un geste, au lieu de les faire défiler ; la dernière ligne ouvre le clip joué dans le plan de travail. Un clic sur l'en-tête d'une section la choisit.

**La section choisie** se règle dans le plan de travail : son **nom** — que ses clips portent sur le Deluge — et sa **durée** en mesures, sur laquelle ses clips bouclent.

- [Écouter la section] joue son début — huit mesures au plus —, les pistes muettes en moins ; une barre blanche traverse sa colonne. Avec [En boucle], elle tourne jusqu'à l'arrêt.
- [Ajouter une section] en ajoute une après celle choisie, avec les mêmes clips ; [Dupliquer la section] en fait la copie exacte — durée, clips, nom numéroté —, à faire varier ; [Retirer la section] la retire.
- Les deux flèches la déplacent d'un cran dans le morceau.
- [Structure du genre] remplace les sections par celles du genre, avec leurs variations. Partant d'un de vos morceaux, ses sections restent, et celles du genre s'ajoutent après.
- [Montée du filtre] prépare un sommet d'un geste (voir [L'automation d'un clip](#atelier-automation)).

Une ligne résume le tout : le nombre de sections, de mesures, la durée et le tempo. Le guide, lui, propose la structure du genre à une boucle d'une seule section, et une entrée et une sortie allégées à un morceau où tout joue partout : écoutez, puis gardez.

## 4. Mixer {#atelier-mixer}

L'étape Mixer est une **console** : l'équilibre du morceau s'y règle **en l'écoutant**. Lancez l'écoute de la section choisie — le pad vert de la barre, ou [[Espace]] — : elle tourne en boucle, et ce que vous réglez s'entend sans la relancer.

[[figure console | La console de l'étape Mixer, et le guide à côté d'elle. | Le spectre ; ce que chaque piste occupe, du grave à l'aigu ; Une tranche ; sa place, son envoi, son niveau, ses vumètres, M et S ; L'envoi ; vers la réverbération du morceau, au cran du Deluge ; La sortie ; la marge, le niveau en LUFS, le limiteur ; Le guide ; ses cinq points : réglé, à voir, pas encore mesuré]]

**Une tranche par piste**, à sa couleur. De haut en bas : son nom ; deux petits boutons — sa **place**, de gauche à droite, et ce qu'elle envoie à la **réverbération** du morceau, au cran du Deluge — ; son **curseur de niveau**, en décibels, flanqué de deux vumètres : la crête, qui tient un instant puis retombe, et le niveau moyen ; enfin [M] et [S], qui font taire la piste ou l'isolent à l'écoute, comme dans la grille du morceau. Un curseur ou un bouton se tire à la souris — [[Maj]] pour régler fin — ou se tourne à la molette ; un double-clic le remet au neutre. Tirer un curseur ne fait qu'un geste à défaire.

À droite des pistes, la sortie, [Master] : sa **marge**, c'est-à-dire ce qu'on retire à tout le mélange avant la sortie, ses vumètres, le niveau en LUFS de ce qui joue, et ce que retient le limiteur quand il travaille. Un morceau composé dans l'atelier part avec douze décibels de marge ; un morceau ouvert depuis la carte part à zéro : il sonne comme la machine le joue.

À gauche de la console, deux volets :

- [Spectre] montre ce que chaque piste occupe, du grave à l'aigu, à sa couleur.
- [Tranche] montre la place de la piste choisie, puis **les réglages de son instrument sur le Deluge** : un **passe-haut** qui retire le grave d'une piste qui n'en a pas besoin, le grave et l'aigu de son égaliseur, sa **compression**, la **pompe** — la piste baisse à chaque coup de la batterie, et la grosse caisse passe —, son envoi vers la réverbération, son **écho**. Un clic sur le nom d'une tranche ouvre ce volet et choisit sa piste. En mode avancé s'ajoutent les fréquences du grave et de l'aigu, le taux, l'attaque et la relâche du compresseur, le temps de l'écho.

!!! retenir La console règle le Deluge
    Chaque bouton du volet [Tranche] est un réglage du son sur la machine, **au cran du Deluge** — le nombre que montre son écran : 20 au passe-haut ici, c'est 20 là-bas ; dessous, ce qu'il vaut (« 20 · 266 Hz »). Tant que vous n'y touchez pas, il montre ce que le son porte, et le son reste tel qu'il est ; un double-clic l'y ramène. L'écoute rend ces réglages par le calcul du Deluge, et [Reporter le mixage sur le Deluge], à l'étape Sortir, les écrit dans le morceau : ce que vous entendez ici, la machine le jouera.

Un réglage du son **recalcule sa piste** : ses notes restent calculées, seuls ses effets se refont, et la boucle continue de jouer pendant ce temps — le volet dit « La piste se recalcule », puis le son change. Le niveau, la place et la marge, eux, s'entendent à l'instant.

**La pompe** est le sidechain du Deluge : il lui faut une batterie qui a son kit, et dont une rangée déclenche la pompe. Si aucune ne le fait, l'atelier fait déclencher la grosse caisse — à l'écoute comme dans le morceau écrit. Sans batterie, ou tant que la batterie n'a pas de kit, le bouton est verrouillé, et le volet dit pourquoi. **La réverbération** est celle du morceau entier : chaque piste y envoie son bouton, et sa taille se règle à l'étape Masteriser, sous « Sur le Deluge ». Sur la machine, son retour pompe avec le son qui lui envoie le plus : régler la pompe de celui-là change aussi la réverbération des autres.

Une piste **MIDI ou CV** sonne hors du Deluge : sa tranche n'a que son niveau et sa place, qui jouent à l'écoute, avec un son du style ; le volet le dit.

Dans une fenêtre basse, les tranches se serrent : elles gardent leur curseur, leurs vumètres, [M] et [S], et leurs deux boutons se retrouvent au volet [Tranche]. Quand les pistes sont nombreuses, leurs tranches défilent ; la sortie reste en vue.

Une section seule ne dit pas tout : [Morceau entier], en haut du plan de travail — ici et à l'étape Masteriser —, joue le morceau section après section, depuis le début de la section choisie. Ses pistes se calculent une fois, puis la console se règle en l'écoutant, comme pour une section — un réglage du son y recalcule sa piste sur tout le morceau, ce qui demande plus de temps ; [[Espace]] l'arrête. À côté, « À l'écoute : [Deluge] [Fichier] » choisit ce qu'on entend : la sortie de la machine — ce que jouera le morceau écrit — ou le fichier, avec son master (voir l'étape Masteriser).

### Les cinq points du guide {#atelier-points-mixage}

En entrant à l'étape, le guide **mesure le mélange** : la section la plus pleine du morceau, passée par la console telle qu'elle est réglée, les pistes muettes en moins. Il en juge cinq points, dans l'ordre où un mixage se fait :

| Point | Ce qu'il regarde | Ce qu'il propose |
|---|---|---|
| **Les niveaux** | le niveau de chaque piste contre celui de la batterie : la basse un peu dessous, les accords plus bas, la mélodie entre les deux | un équilibre de départ — tous les curseurs, d'un geste —, ou le même avec la batterie ou la mélodie en avant |
| **La place** | qui joue au centre, qui joue sur les côtés ; une piste dont les deux voies s'annulent, et qui disparaîtrait en mono | écarter les pistes qui ne portent ni le grave ni le chant, peu ou beaucoup |
| **Le grave** | deux pistes fortes en même temps sous 120 Hz ; une piste qui porte du grave sans en avoir besoin | un passe-haut, au cran du Deluge, sur la piste qui peut s'en passer, ou la pompe sur la basse |
| **L'espace** | un mélange où rien ne résonne, ou qui baigne dans la réverbération | une même pièce, légère, sur ce qui n'est ni la batterie ni la basse, un écho sur la mélodie — ou moitié moins d'envoi |
| **La marge** | la crête du mélange avant la sortie : au-dessus de zéro, elle sature | baisser l'ensemble de ce qu'il faut — ou le monter, s'il est très bas |

Chaque point à voir a sa carte, comme tout constat du guide. [Tel quel] et le bouton d'une proposition — « Équilibré », « Une répartition légère » — se comparent **pendant que la boucle tourne** : le son change à l'instant, et rien n'est gardé. Une proposition qui règle le son d'une piste sur le Deluge — un passe-haut, une pompe, un envoi — se calcule d'abord une fois ; puis la boucle passe de l'une à l'autre sans s'arrêter. Si rien ne joue, la section la plus pleine se lance avec la proposition. Le bouton d'or la garde : les curseurs et les boutons de la console prennent ses valeurs, l'écoute continue, et la flèche de la barre la défait d'un geste. [C'est voulu] range le point, sans rien changer au son.

Après chaque geste — une proposition gardée, un curseur tiré, une piste rendue muette —, le guide **remesure** de lui-même, un instant plus tard : le point réglé prend sa coche, et le ruban compte — « 3 points sur 5 ». Quand un constat désigne une bande de fréquences — le grave que deux pistes se disputent —, le volet [Spectre] la trace, et la piste à traiter devient celle de la console.

!!! retenir Cinq points réglés ne font pas encore votre mixage
    Un mélange dont les cinq points sont réglés tient debout : rien ne sature, rien ne se masque, chaque piste a son niveau et sa place. Les propositions du guide sont un point de départ — les valeurs qu'on pose d'habitude pour chaque rôle —, que votre oreille ajuste ensuite.

## 5. Masteriser {#atelier-masteriser}

Le mastering règle **le son d'ensemble du morceau fini** : où il va, à quel niveau, avec quelle couleur. Tout s'y juge sur le **morceau entier**, pas sur une section.

**La destination** fixe le niveau à viser, en **LUFS** — le niveau moyen d'un morceau, tel que l'oreille le perçoit ; plus le chiffre est proche de zéro, plus le morceau est fort :

- [Écoute en ligne -14] : les plateformes d'écoute ramènent tous les morceaux à ce niveau ; un morceau plus fort y est baissé, et n'y gagne rien.
- [Club -9] : pour être joué fort, entre d'autres morceaux, au prix d'une partie de la dynamique.
- [Dynamique -18] : un mastering qui garde ses écarts de niveau, pour une écoute attentive.
- [Libre] : aucune cible ; le niveau se lit, sans verdict.

[Mesurer le morceau] calcule le morceau entier — ses pistes, gardées pour que la mesure suivante aille vite, puis leur mélange. Avant toute mesure, les chiffres disent « à mesurer ».

Le mastering se fait en **deux volets**, et celui qu'on regarde règle **ce qu'on entend** :

- [Sur le Deluge] — « Ces réglages partent avec le morceau. » Ce que la machine porte pour le morceau entier, au cran du Deluge. **Colle** : le seuil de son compresseur maître, qui tient tout le morceau. **Taille** : celle de sa réverbération, où chaque piste envoie son bouton [Réverb.]. En mode avancé s'ajoutent le taux, l'attaque, la relâche, le filtre de détection et le dosage du compresseur, l'amortissement et la largeur de la réverbération — sa diffusion, dans le modèle d'un morceau neuf. Tant que vous n'y touchez pas, chaque bouton montre ce que le morceau porte. Au-dessus, une fois le morceau mesuré, la crête de la sortie du Deluge sur le morceau entier : au-dessus de 0 dBFS, la machine écrête. Tout cela s'écrit dans le morceau avec [Reporter le mixage sur le Deluge]. On y entend la sortie de la machine : ce que jouera le morceau écrit.
- [Fichier audio] — « Ces réglages ne sont que dans le fichier exporté. » Le master du fichier, et ce qu'on en mesure. On y entend le fichier : ce que sera l'export.

Ce qu'on entend se redit en tête du plan de travail, aux étapes Mixer, Masteriser et Sortir : « À l'écoute : [Deluge] [Fichier] » — le même interrupteur, le même état ; la barre d'état le dit quand il change. En mode avancé, deux écoutes de contrôle suivent les deux volets, pour l'oreille seule — rien n'en passe dans le morceau ni dans le fichier : [Mono], où s'entend ce qui s'annule entre la gauche et la droite, et [Petit haut-parleur], comme sur un téléphone : en mono, rien sous 150 Hz ni au-dessus de 6 kHz. Un second clic les retire ; quitter l'étape Masteriser ou le mode avancé les éteint. Aux étapes Idée, Développer et Structurer, où l'interrupteur ne paraît pas, on entend le fichier. Passer de l'une à l'autre écoute, d'une proposition à l'autre ou tourner un bouton ne fait ni clic ni saut : le son fond de l'un à l'autre en une fraction de seconde.

### Le fichier audio {#atelier-fichier-audio}

Le volet [Fichier audio] montre d'abord ce qu'on mesure du fichier :

- **Niveau** : le niveau du morceau en LUFS, contre sa cible ; sa **crête vraie**, le plus haut point du signal, qui doit rester sous zéro ; sa **plage**, l'écart entre ses passages calmes et ses passages forts ; quand il travaille, ce que le **limiteur** retient en moyenne — le prix d'un niveau poussé ; et les chiffres **d'avant** le master du fichier — ce qui entre dans sa chaîne —, à côté de ceux d'après.
- **Équilibre** : le spectre du morceau, du grave à l'aigu ; en pointillé, la pente d'un morceau équilibré — ou celle de votre morceau de référence — et, en gris, sa tolérance ; en doré, la courbe de l'égaliseur du fichier.
- **Dans le temps** : le niveau de chaque section contre la cible — on voit que le refrain porte plus que l'intro ; au-dessus de la cible, une plateforme d'écoute baissera le morceau.
- **Ce que retient chaque étage**, en écoute : le compresseur de chaque bande, la colle, le limiteur ; puis la **corrélation** de la gauche et de la droite — à +1, le morceau est mono ; sous 0, des sons s'annulent en mono.

Puis le **master du fichier**. Il part de la sortie du Deluge — [Deluge] : ses aigus adoucis, et sa saturation quand le mélange est fort — ou du mélange net — [Nette] : le mélange tel quel, plus clair —, et traverse six modules, dans l'ordre :

| Module | Ce qu'il fait | Ses boutons |
|---|---|---|
| **1. Nettoyer** | retire le continu et l'infra-grave, qui ne s'entendent pas mais occupent la marge ; passe le grave en mono | **Passe-haut** ; **Grave mono** |
| **2. Égaliser** | quatre bandes : deux plateaux, deux cloches | **Grave**, **Bas-médium**, **Haut-médium**, **Aigu** ; en mode avancé, leurs fréquences et la largeur des deux cloches |
| **3. Dynamique** | un compresseur par bande — grave, médium, aigu —, puis la colle de tout le mélange | **Grave**, **Médium**, **Aigu**, **Colle** ; en mode avancé, les deux coupures |
| **4. Chaleur** | une saturation douce, qui épaissit et arrondit | **Chaleur** |
| **5. Largeur** | resserre ou élargit, le grave restant au centre | **Largeur** |
| **6. Niveau** | le limiteur à crête vraie, vers la destination | **Niveau** ; en mode avancé, le **Plafond** |

Une fois le morceau mesuré, chaque module dit **ce que l'assistant mesure et ce qu'il propose** — « côté du grave : 22 % · proposé : Grave mono sous 120 Hz » — ou pourquoi il n'y a rien à faire, et prend sa marque : une coche s'il est réglé ou sans objet, un rond s'il est à voir. [Écouter] fait entendre sa proposition, sur une copie ; un second clic rend le morceau tel quel. [Garder] la pose ; [Défaire] la rend.

[Proposer un mastering] remplit toute la chaîne d'après la mesure du morceau, sa destination et — s'il y en a un — le morceau de référence, à la force choisie : [Léger], chaque correction à moitié, ni colle ni chaleur ; [Équilibré], chaque correction entière, un peu de colle ; [Appuyé], des corrections plus fortes, plus de colle, un peu de chaleur. Sans mesure, le morceau se mesure d'abord. La proposition s'écoute avant de se garder : [Avec] la fait entendre, [Tel quel] le morceau — **à niveau égal** : plus fort paraît toujours meilleur ; le plus fort des deux est baissé au niveau de l'autre — rien n'est monté, rien ne sature —, et l'on entend ce qu'elle change vraiment. Le niveau égal ne vaut qu'ici, à l'écoute « Fichier » : il attend que le niveau de la proposition soit mesuré (« mesure de son niveau… ») et se remesure quand le morceau change. Changer de force refait la proposition. [Garder] la pose — celle d'un module ne pose que ses réglages —, [Laisser] l'oublie ; [Défaire] rend la chaîne d'avant. Ouvrir un autre morceau l'oublie aussi.

Un réglage fait à cette étape relance la mesure de lui-même, une seconde après le dernier geste. Un changement fait ailleurs — une note, un clip, une section — laisse les chiffres en place, marqués « à remesurer » : [Mesurer le morceau] les refait. La mesure laisse de côté les pistes muettes, comme le fera le fichier fini ; le solo, lui, n'est que pour l'oreille.

[Morceau entier] joue le morceau avec ce mastering : les boutons de la sortie se règlent en l'écoutant.

En mode avancé, [Morceau de référence…] choisit un morceau fini que vous aimez, en fichier audio : la barre d'état dit son niveau, et son équilibre se dessine en gris derrière le vôtre, ramené au même niveau — c'est la forme qu'on compare, pas la force. Rien n'en est copié. [Sans référence] le retire.

### Les points du guide {#atelier-points-mastering}

Une fois le morceau mesuré, le guide en juge sept points : un pour le Deluge — ce que la machine jouera —, six pour le fichier fini. Ceux du fichier se jugent sur ce qui entre dans son master — la sortie du Deluge, ou le mélange net —, et leurs propositions ne règlent que le fichier : le morceau écrit sur la carte n'en garde rien.

| Point | Ce qu'il regarde | Ce qu'il propose |
|---|---|---|
| **La sortie** | la crête de la sortie du Deluge sur le morceau entier : au-dessus de la pleine échelle, la machine écrête ; sous -18 dBFS, le morceau y sonnera bien plus bas que les autres | baisser, ou monter l'ensemble : la marge, qui part avec le morceau |
| **Le grave** | le continu et l'infra-grave, qui ne s'entendent pas mais occupent la marge ; un grave en stéréo sous 120 Hz, qui s'affaiblit en mono | nettoyer : un passe-haut à 25 Hz, le grave en mono sous 120 Hz |
| **La couleur** | la pente du spectre, du grave à l'aigu, contre celle d'un morceau équilibré — ou contre celle de votre morceau de référence, si vous en avez choisi un ; une bosse du bas-médium, entre 200 et 500 Hz | un ton plus brillant, ou plus sombre — deux plateaux de l'égaliseur du fichier — ; la cloche du bas-médium, qui retire la moitié de la bosse |
| **La dynamique** | la plage de chaque bande — grave, médium, aigu — sur 400 ms : une bande qui varie bien plus que les deux autres | son compresseur, qui ne touche qu'elle |
| **La largeur** | ce qui diffère entre la gauche et la droite au-dessus de 120 Hz, et leur corrélation | ouvrir un peu un morceau presque mono ; resserrer une gauche et une droite qui n'ont presque rien en commun |
| **Le niveau** | le niveau du morceau contre la cible de sa destination | « Atteindre -14 LUFS » : ce qu'il faut pousser dans le limiteur pour y arriver, calculé sur le morceau entier |
| **Les crêtes** | ce que le limiteur retient : au-delà de quatre décibels en moyenne, les attaques s'écrasent | pousser moins, ou viser une destination moins forte |

Tant que le morceau n'est pas mesuré, les points attendent, et le guide nomme le bouton : [Mesurer le morceau]. Garder une proposition règle la sortie et la mesure repart d'elle-même : le point réglé prend sa coche, et le ruban dit les deux masterings — « Deluge prêt · fichier -14,1 LUFS ». Changé à une autre étape, le morceau demande une nouvelle mesure : les points attendent de nouveau, et le guide le dit. [C'est voulu], lui, range un point sans rien remesurer.

« Atteindre -14 LUFS » se calcule juste après la mesure, en arrière-plan : une dizaine de secondes pour un morceau de quatre minutes. Gardée avant la fin de ce calcul, la proposition pose une estimation, que la mesure suivante affine.

## 6. Sortir {#atelier-ecrire}

La dernière étape donne au morceau ses deux sorties : un **fichier audio fini**, à écouter partout, et un **morceau du Deluge**, à jouer sur la machine.

### Le fichier fini {#atelier-fichier-fini}

[Exporter le morceau fini…] écrit le morceau **mixé et masterisé, tel que vous l'entendez dans le studio**, dans un fichier WAV à 44,1 kHz, hors de la carte. Il commence par le mesurer, si ce n'est déjà fait ; puis son plan dit, avant d'écrire : le fichier, **ce qu'il contient** — le mixage, la sortie du Deluge ou le mélange net, et les modules du master audio que vous avez réglés —, sa durée, son niveau en LUFS contre la cible de sa destination, sa crête vraie — et les pistes muettes, **qui n'y seront pas**. C'est le son de « À l'écoute : [Fichier] », à l'échantillon près. Le solo, lui, ne compte pas : il n'est que pour l'oreille. Une proposition de l'assistant qu'on écoute avec [Avec], ou qu'on n'a pas gardée, n'y est pas non plus, et le plan le dit : [Garder] la pose d'abord. Un fichier qui existe déjà n'est remplacé qu'après cette question.

Deux finesses, au choix dans la liste à côté du bouton : **WAV 24 bits**, pour garder le morceau, l'envoyer, le publier ; **WAV 16 bits**, pour un CD ou un appareil qui ne lit que cela — un bruit de dispersion, imperceptible, y remplace l'erreur d'arrondi.

En mode avancé, une seconde liste écrit le morceau **avec ses pistes**, une par fichier à côté de lui (« NOM - Basse.wav », « NOM - Batterie.wav »…) : **mixées** — chacune à son niveau et à sa place, sans le mastering : leur somme est le mélange d'avant la sortie — ou **brutes**, avant le niveau et la place de la console. Les unes comme les autres portent les réglages de leur tranche sur le Deluge — passe-haut, égaliseur, compression, pompe, envois —, qui sont dans le calcul du son. Ce sont des fichiers de travail pour un autre logiciel, en 32 bits flottants : rien n'y écrête.

Le calcul part en arrière-plan, et vous pouvez continuer à travailler ; rien n'est écrit sur la carte. Les conditions des notes y jouent comme à l'écoute, leur hasard changeant d'une section à l'autre ; une note de remplissage se tait. Une piste MIDI ou CV, dont le vrai son est hors du Deluge, y joue avec un son du style.

Le morceau s'en souvient : sous [Sortir], le ruban dit « audio exporté » — ou « écrit et exporté », quand il est aussi sur la carte —, et l'étape porte sa coche.

### Le morceau du Deluge {#atelier-morceau-deluge}

**Nom du morceau** propose un nom — celui du genre, ou celui du morceau d'origine —, que vous changez à votre gré ; il est assaini pour la carte, et numéroté s'il est déjà pris.

[Écrire le morceau] est la seule commande d'écriture : elle choisit d'elle-même la façon la plus fidèle d'écrire ce que vous avez fait, et **l'annonce au-dessus du bouton** avant que vous ne cliquiez. Dans tous les cas, c'est un fichier nouveau dans `SONGS`, écrit après vous avoir montré le plan.

| Le morceau | Ce qu'écrit [Écrire le morceau] |
|---|---|
| composé dans l'atelier | un **morceau neuf** : une section du Deluge par section du projet, chacune avec ses clips et son nombre de répétitions, et l'arrangement complet pour la vue SONG |
| ouvert depuis la carte, sans rien y changer | rien : il est déjà sur la carte, tel que vous l'avez ouvert |
| ouvert depuis la carte, des notes retouchées ou sa gamme réglée | une **copie retouchée** : l'original octet pour octet, sauf les clips retouchés — quel que soit son firmware |
| ouvert depuis la carte, des pistes, des clips ou des sections ajoutés après les siens | une **version complétée** : l'original octet pour octet, vos retouches, plus vos ajouts |
| ouvert depuis la carte, et changé autrement — un tempo, un son, une section retirée, déplacée ou insérée avant les siennes | le morceau **rebâti** depuis le projet, avec ses sons, dans un fichier neuf ; l'annonce dit pourquoi |

Dans un morceau neuf, les synthés portent leur son et leur volume ; la batterie, un kit bâti avec vos échantillons, ou celui que vous avez choisi ; les pistes MIDI et CV, leur canal. Le parcours est celui de tout [morceau écrit](#parcours-morceau) : le nom, le plan, puis l'écriture. Une ligne dit ensuite ce qui est écrit, et [Voir dans Morceaux] l'ouvre sur la page Morceaux. Le nom sous lequel il est écrit devient celui du morceau — la prochaine écriture le propose —, et le morceau rejoint [les brouillons](#atelier-brouillons).

[Reporter le mixage sur le Deluge] — la case paraît dès que la console a quelque chose à donner à la machine — fait suivre au morceau écrit le mixage de la console. Le niveau de chaque tranche et la marge de la sortie deviennent le **volume** de la piste, au cran de la machine ; sa place, son **panoramique** — celle d'une batterie aussi. Chaque réglage du volet [Tranche] est posé sur le son ou le kit de la piste, la rangée de la batterie qui déclenche la pompe est armée comme à l'écoute, et ce que règle « Sur le Deluge » devient le compresseur maître et la réverbération du morceau. Le plan le dit piste par piste — « passe-haut 0 → 20, pompe 0 → 25 ». Un morceau composé dans l'atelier part avec douze décibels de marge : sans ce report, la machine le jouerait douze décibels plus fort que le studio, et saturerait. Ce qu'il ne contient pas, le plan le dit aussi : le master audio — il n'est que dans le fichier exporté — et le niveau et la place des pistes MIDI et CV. « À l'écoute : [Deluge] » fait entendre ce qu'il jouera. Le projet, lui, garde ses sons tels qu'ils sont : le report ne touche que le morceau écrit. Un morceau ouvert depuis la carte dont le mixage est à reporter est **rebâti**, et l'annonce le dit ; décochée, la case garde l'écriture d'avant — une copie retouchée ou une version complétée —, sans rien reporter.

Une exception à « un fichier nouveau » : si le nom est celui d'un morceau **que l'atelier a écrit**, et que ni vous ni le Deluge ne l'avez changé depuis, l'application propose de le **remplacer** par la nouvelle version — [Oui] — plutôt que d'en écrire une seconde à côté — [Non]. L'ancienne est gardée dans `_BACKUP`, à la racine de la carte. Un morceau enregistré sur la machine, lui, n'est jamais remplacé.

Le panneau **Le Deluge** dit où partira le morceau : sur la copie de travail, il monte sur la machine de lui-même, quelques secondes après l'écriture. [Deluge en direct…] ouvre la fenêtre de la machine ; [Synchroniser] échange tout de suite avec elle.

En mode avancé, [Morceau en MIDI…] écrit le morceau entier dans un fichier `.mid`, hors de la carte : une piste par piste, la batterie en piste 10, le nom des sections en repères.

## Ouvrir un morceau du Deluge, et le finir {#atelier-completer}

C'est le chemin le plus court vers un morceau fini : une boucle faite sur la machine, en voyage, que l'atelier aide à mener au bout. La première porte de l'étape Idée, [Ouvrir un morceau du Deluge…] dans le menu [Morceau], [Ouvrir dans l'atelier] sur la page Morceaux et la porte [Continuer un morceau du Deluge] de l'accueil y mènent tous.

L'atelier ouvre le morceau à l'étape Développer. Ses pistes, ses clips, **ses sons**, son tempo et sa gamme deviennent ceux du projet ; sa progression d'accords est lue dans ses notes, pour que les clips neufs s'y accordent. Le guide le lit aussitôt : il dit ce qui accroche — une gamme d'usine jamais réglée, deux notes qui frottent —, et ce qui en ferait un morceau : une partie qui manque, des variations, une structure. Ses clips se retouchent à la souris et se varient comme les autres ; et l'on ajoute des pistes, des clips et des sections. Le morceau que vous quittiez rejoint [les brouillons](#atelier-brouillons).

À l'étape Sortir, [Écrire le morceau] en écrit alors une **nouvelle version** — « Cool1 5 » après « Cool1 4 » —, de la façon la plus fidèle (voir [6. Sortir](#atelier-ecrire)). Une copie retouchée ou une version complétée contiennent le morceau d'origine **octet pour octet**, hors ce que vous avez changé ; le plan détaille chaque retouche et chaque ajout avant d'écrire, et le fichier écrit est relu aussitôt : si le morceau d'origine n'y est pas intact, rien n'est écrit.

!!! retenir Le morceau d'origine n'est jamais réécrit
    La nouvelle version est un fichier à côté de l'ancien ; chargez-la sur le Deluge comme tout morceau. Dans une version complétée, les sections existantes gardent leur durée et leurs clips ; elles reçoivent ceux des pistes neuves, et d'une piste qui n'y jouait rien. Une piste qui y a déjà son clip le garde : en disposition grille, le Deluge n'en montre qu'un par piste et par section. Placez le nouveau dans une section neuve — le plan signale chaque cas.

Compléter demande un morceau d'un firmware 1.2 ou plus récent. Un morceau plus ancien se retouche — la copie retouchée s'écrit quel que soit le firmware — ; lui ajouter des pistes ou des sections le fait rebâtir, ce que l'annonce dit. Un morceau rebâti ne garde pas tout de l'original, qui reste tel quel : il n'a ni son arrangement en mode arrangeur, ni ses pistes audio, ni les réglages de son propres à un clip — une piste garde ceux de son premier clip —, ni les clips sans notes ou en double dans une section, ni son effet de modulation. Les notes neuves sont écrites dans le format du morceau ; le Deluge connaît 24 sections au plus en firmware 1.3, 12 avant.

## Les brouillons {#atelier-brouillons}

L'atelier ne tient qu'un morceau à la fois, mais n'en perd aucun. Chaque morceau qu'il **remplace** — vous recomposez, vous ouvrez un morceau du Deluge ou un autre brouillon — et chaque morceau qu'il **écrit** sur la carte est rangé sur l'ordinateur, tel quel : ses sons, retouchés ou non, ses clips, ses sections, le volume de chaque piste.

[Brouillons…], dans le menu [Morceau] et à l'étape Idée, en ouvre la liste, le plus récent en tête : le nom du morceau, son genre, sa tonalité et sa durée, s'il a été écrit sur la carte, et quand il a été rangé.

- [Ouvrir] — ou un double-clic — remet le brouillon choisi dans l'atelier, à l'étape où vous l'aviez laissé ; le morceau en cours prend sa place dans la liste. Les flèches de la barre du morceau défont aussi ce geste.
- [Supprimer] l'efface de l'ordinateur, après une question : c'est le seul geste de l'atelier qui ne se défait pas.
- [Fermer] ferme la liste sans rien changer.

Un brouillon parti d'un morceau de la carte et rangé par la version 1.1.0 n'avait pas les sons de ce morceau. L'atelier les y relit quand vous rouvrez le brouillon, la carte présente. Si le morceau n'y est plus, le plan d'écriture nomme les pistes dont le son sera remplacé.

!!! retenir Un brouillon n'est pas le morceau de la carte
    Rouvrir un morceau **écrit** par [Ouvrir un morceau du Deluge…] le rend tel que la machine le lit : ses pistes et leurs sons lui appartiennent, et l'atelier en écrira une nouvelle version. Son brouillon, lui, est resté un projet de l'atelier : tout s'y modifie encore, et [Écrire le morceau] propose de remplacer la version écrite. La carte n'est jamais touchée par les brouillons ; les supprimer n'efface aucun morceau du Deluge.

Les brouillons vivent dans le dossier de configuration de l'application. Quarante sont gardés ; au-delà, les plus anciens partent — d'abord ceux qui n'ont été ni retouchés ni écrits.

## Des sons venus d'autres pages {#atelier-venus}

Le générateur, les presets et les kits de la carte rejoignent le morceau d'un clic :

| Page | Bouton | Ce qui rejoint le morceau |
|---|---|---|
| Générateur | [Essayer dans l'atelier] | le son généré, sur la piste de son rôle — une basse à la basse, une nappe aux accords — ; ou le kit construit, comme batterie |
| Presets | [Utiliser dans l'atelier] | le preset choisi, sur la piste de sa catégorie |
| Kits | [Utiliser dans l'atelier] | le kit choisi, comme batterie |

L'atelier vient alors devant, au volet Son de l'étape Développer, la piste concernée choisie : écoutez-la dans le morceau. Sans morceau, le son est **retenu pour le prochain** : l'étape Idée le dit, et la composition le donne à sa partie. Rien n'est écrit sur la carte : le son le sera avec le morceau.

!!! retenir Un kit ancien est mis au format du morceau
    Un kit d'un firmware 2.x borne ses échantillons en millisecondes ; la machine ignore ces bornes dans un morceau. À l'écriture, l'atelier les convertit en trames, comme le Deluge le fait en chargeant le kit — avant d'y ajouter les rangées qui lui manquent. Le kit de la carte, lui, n'est pas touché.

## Travailler en même temps que la machine {#atelier-simultane}

L'atelier et le Deluge travaillent sur le même morceau de deux façons, qui se complètent :

1. **En direct** — un clip fait dans l'atelier part sur la machine avec [Jouer sur le Deluge], calé sur sa mesure ; en enregistrement, il entre dans le clip ouvert. Le morceau grandit sur la machine elle-même.
2. **Par le fichier** — enregistrez le morceau sur le Deluge ; il arrive dans l'application par la [synchronisation](#carte-dans-le-deluge). Ouvrez-le à l'étape Idée, travaillez-le avec le guide, puis [Écrire le morceau] : la nouvelle version repart vers la carte, et se charge sur la machine.

@partie espace-sons Synths | Les sons | Presets, kits, échantillons : choisir, écouter, ranger — et le générateur, pour en créer

# Presets {#presets page=Synths}

> Les presets de synthé de la carte : les parcourir, les écouter, et comprendre ce qui fait leur son.

## La liste {#liste-presets}

Chaque ligne est un preset du dossier `SYNTHS` : son **nom**, son **dossier**, sa **catégorie** (déduite de son dossier et de son contenu, avec sa pastille de couleur), son **moteur** de synthèse et sa **taille**. Le champ « Rechercher un preset… » filtre sur le nom, [Toutes catégories] sur la catégorie. Le compte est écrit sous la liste.

## Vue d'ensemble {#vue-ensemble}

Le premier onglet du panneau de droite décrit le preset choisi :

- une **description** en une phrase, puis une fiche : moteur, polyphonie, les deux oscillateurs, le filtre, les effets, l'unisson, l'arpégiateur, la catégorie devinée, le caractère du son, la version du firmware qui l'a écrit — et, s'il y en a eu, les **réparations faites à la lecture** d'un fichier abîmé ;
- la **forme d'onde** de l'échantillon choisi dans la liste « Échantillons utilisés » ;
- le **spectre** du son, qui apparaît après une écoute ;
- **Échantillons utilisés** : chaque fichier que le preset lit, et s'il est présent — « oui », ou « ABSENT » en rouge.

## Paramètres et Modulations {#parametres}

En mode avancé, deux onglets de plus. [Paramètres] montre les principaux réglages en encodeurs, de 0 à 50 comme sur l'écran du Deluge (le panoramique de −25 à +25) : volume, coupure et résonance du filtre, niveau des deux oscillateurs, réverbération, délai, effet de modulation. Dessous, les deux **enveloppes** et la **courbe du filtre**. Ces encodeurs se lisent ; ils ne se tournent pas.

[Modulations] liste les **câbles de modulation** — source, destination, profondeur — et les **encodeurs assignés** du preset (ses `modKnobs`).

## Écouter un preset {#ecouter-preset}

[Écouter] fait jouer le preset. L'ordinateur **refait les calculs du Deluge** (firmware 1.3) : mêmes formes d'onde, mêmes filtres, mêmes effets, au niveau de sortie de la machine — un son qui y écrêterait est seulement ramené sous la pleine échelle. Si le Deluge est branché et que la case « Écouter les presets sur le Deluge » est cochée dans les réglages, c'est **la machine** qui joue : l'instrument sélectionné sur elle prend les filtres, enveloppes et effets du preset, avec ses propres oscillateurs (voir [Écouter sur la machine](#ecouter-sur-la-machine)). [Arrêter] coupe.

## L'utiliser, le varier {#dupliquer}

- [Utiliser dans l'atelier] donne le preset au morceau de l'atelier, sur la piste de sa catégorie — une basse à la basse, une nappe aux accords —, ou le garde pour le prochain morceau (voir [Des sons venus d'autres pages](#atelier-venus)).
- [Varier dans le générateur] ouvre le preset dans le [Générateur](app:Generator), comme point de départ : [Muter] ou [Produire 8 variantes] en tirent des cousins.
- En mode avancé, [Dupliquer] enregistre une copie du preset **à côté de l'original**, sous le nom « … copie », après confirmation.

L'original n'est jamais réécrit.

## Le volume par lots {#volume-par-lots}

En mode avancé, [Volume par lots…] règle **d'un coup** le volume de tous les presets que la liste montre. Le filtre, c'est la liste : tapez une recherche, choisissez une catégorie, et le lot ne porte que sur ce qui reste affiché. Avec plusieurs lignes choisies ([[Ctrl]] ou [[Maj]] et un clic), il propose d'abord de ne régler que celles-là.

La fenêtre montre le plan avant d'écrire :

- **Sur** dit ce que le lot règle : « Les 37 presets affichés — catégorie Bass », ou « Les 5 presets choisis ».
- [Décaler le volume] bouge chaque volume du **même écart**, en décibels, de −12 à +12 : les sons gardent leurs écarts entre eux. C'est le réglage « une fois pour toutes » — toute une bibliothèque descend, ou monte, ensemble. [Donner le même cran] met au contraire tous les volumes au même cran, de 0 à 50 comme sur l'écran de la machine : les écarts s'effacent. Tout en bas du champ, « tel quel » ne change rien — pour un morceau, c'est le départ de ses deux réglages : on règle les pistes de synthé, les kits restent tels qu'ils sont.
- L'**aperçu** donne, fichier par fichier, le cran d'avant et le cran d'après — ceux qui changent d'abord — et, quand il y a lieu, une remarque : « bute au maximum » pour un son qui ne peut pas monter plus haut que 50, « volume automatisé : laissé », « fichier illisible : laissé ». La phrase sous le tableau compte le tout.

[Appliquer] écrit. Dans chaque fichier, **seul le volume change** : sa valeur est remplacée dans le texte du fichier, après la preuve que rien d'autre ne diffère de l'original, et le fichier est relu. L'original de chacun est gardé **hors de la carte**, dans le dossier de l'application. Un fichier qui a changé entre l'aperçu et l'écriture est laissé tel quel, et une boîte le nomme. Un grand lot prend quelques secondes : sa barre de progression a un bouton [Annuler]. L'écriture s'arrête alors après le fichier en cours, et la barre d'état dit combien sont récrits. Des morceaux ne se récrivent qu'après une question, « non » par défaut, qui dit combien. Pendant que la carte se synchronise, le lot — et son annulation — attendent qu'elle ait fini : la barre d'état le dit. Une fois écrit, le lot part vers le Deluge à la synchronisation suivante, comme tout ce que l'application écrit.

[Annuler le dernier lot], dans la même fenêtre, remet les originaux après votre accord — sauf les fichiers que vous avez modifiés depuis, qui restent comme ils sont. Arrêtée en chemin elle aussi, l'annulation se reprend : la même commande remet le reste. Les dix derniers lots de chaque nature — presets, kits, morceaux — sont gardés. [Fermer] quitte sans rien écrire.

!!! retenir Le cran de la machine n'est pas un décibel
    Le volume va de 0 à 50, et le niveau suit le carré du cran : −6 dB ramènent un cran 40 à 28, −12 dB le divisent par deux. Un preset déjà au cran 50 ne peut plus monter, et l'aperçu le dit : pour garder les écarts d'une bibliothèque dont beaucoup de sons sont au maximum, baissez-la plutôt que de la monter.

!!! pro Les morceaux déjà enregistrés
    Un morceau porte ses propres réglages d'instruments, dans **chaque clip** : un lot de presets ne le change pas — le nouveau volume vaut pour les presets que vous chargerez désormais. Pour régler les morceaux eux-mêmes, la page Morceaux a son [Volume par lots…] (voir [Le volume des pistes, par lots](#lots-morceaux)), avec deux réglages : les pistes de synthé, les pistes de kit. C'est la **seule** commande de l'application qui réécrit un morceau en place : dix caractères pour dix dans le texte du fichier, la preuve faite que rien d'autre ne change, l'original gardé hors de la carte, et [Annuler le dernier lot] le remet. Le volume du morceau entier, celui des rangées d'un kit et un volume automatisé ne bougent pas.

# Kits {#kits page=Kits}

> Les kits de batterie rangée par rangée : ce que joue chaque pad, et surtout ce qui ne joue plus.

## La liste et le détail {#liste-kits}

À gauche, les kits de la carte : nom, dossier, nombre de rangées, taille ; le champ « Rechercher un kit… » filtre sur le nom. À droite, le kit choisi : une phrase résume son état — « 16 rangées, toutes jouables », ou combien n'ont pas d'échantillon jouable.

Le tableau **Rangées** donne, pour chaque rangée : son nom, son échantillon, s'il est **présent** (« oui », « ABSENT », ou « vide » pour une rangée sans son), son volume, son decay et sa polyphonie.

!!! retenir Le Deluge ne prévient pas
    Une rangée dont l'échantillon a disparu reste muette sur la machine, sans message. C'est ici qu'on la voit — et la page [Santé](app:Health#Manquants) sait lui trouver un remplaçant.

## Écouter {#ecouter-kit}

- [Écouter la rangée] joue l'échantillon de la rangée choisie. Avec l'écoute automatique, un clic sur la rangée suffit.
- [Écouter le kit] joue le **motif d'essai** avec les sons du kit, à 128 BPM. Si le Deluge est branché et l'écoute réglée sur lui, le motif part **sur la machine** : les rangées y répondent à partir de la note 36 (C1).
- [Arrêter] coupe.

## Le motif d'essai {#motif-essai}

Sous le tableau, une grille de pas : une ligne par rangée, seize pas par mesure. [Motif de départ] y charge le rythme typique d'un genre, **limité aux rangées que le kit possède** (KICK, SNARE, HAT…). Cliquez les pads pour ajouter ou retirer des coups. Un kit mélodique, sans nom de batterie, part d'une grille vide sur ses premières rangées : la page le dit.

- [Utiliser dans l'atelier] fait de ce kit la batterie du morceau de l'atelier, ou du prochain : il y joue les clips de batterie, et s'écrit avec le morceau (voir [Des sons venus d'autres pages](#atelier-venus)).
- En mode avancé, [Motif en MIDI] écrit le motif dans un fichier `.mid`, à l'endroit choisi, hors de la carte.

## Le volume des kits, par lots {#volume-kits}

En mode avancé, [Volume par lots…] règle d'un coup le volume des kits que la liste montre, ou des lignes choisies — la même fenêtre, le même aperçu et le même retour que pour les presets (voir [Le volume par lots](#volume-par-lots)). C'est le **volume du kit entier** qui change : ses rangées gardent leurs écarts entre elles. À savoir : [Écouter le kit] ramène ici un kit trop fort sous la saturation, si bien qu'un écart de volume ne s'y entend pas toujours ; sur la machine, il s'applique.

# Échantillons {#echantillons page=Samples}

> Toute la bibliothèque de sons : parcourir, écouter, filtrer, traiter, découper, et retrouver un son par ressemblance.

[[figure echantillons | Le plan de la page Échantillons. | Actions ; écouter, traiter, découper, sons proches, envoyer ; Filtres ; recherche, catégorie, durée, inutilisés, favoris, manquants ; Dossiers ; l'arbre de la carte, un clic filtre la liste ; La liste ; un clic choisit, glisser vers le PC copie ; L'aperçu ; forme d'onde, format, note, favori, usages]]

## La liste {#liste-echantillons}

Chaque ligne est un échantillon de la carte. Les colonnes, dans l'ordre de leur importance — sur une fenêtre étroite, les dernières s'effacent :

| Colonne | Contenu |
|---|---|
| Nom | le nom du fichier |
| Dossier | le dernier dossier du chemin (« Kick » plutôt que le chemin entier) |
| Catégorie | déduite du dossier ; une pastille de couleur la repère |
| Durée | la longueur du son |
| Tonalité | détectée par l'analyse acoustique |
| Format | **vide quand tout est normal** (44,1 kHz, 16 bits, mono) ; sinon ce qui sort de l'ordinaire : « 48 k », « 24 b », « stéréo » |
| Taille | le poids du fichier |
| Usages | combien de presets, kits ou morceaux s'en servent |

Un clic sur un en-tête trie la colonne. Un clic sur une ligne choisit le son et l'affiche dans l'aperçu ; [[Ctrl]] ou [[Maj]] en choisissent plusieurs. Le compte des sons affichés est écrit sous la liste.

## Chercher et filtrer {#filtres}

- Le champ « Rechercher un échantillon… » filtre sur le nom ; la recherche part seule après une courte pause.
- [Toutes catégories] ne garde qu'une catégorie ; chacune dit combien elle compte de sons.
- [Toutes durées] isole les sons par longueur : très courts (moins d'une demi-seconde), courts, moyens, longs (plus de dix secondes).
- [Inutilisés] ne montre que les sons qu'aucun preset, kit ni morceau ne cite.
- [Favoris] ne montre que les sons marqués comme favoris.
- [Toutes étiquettes] ne garde que les sons d'une étiquette ; ce filtre apparaît dès que vous en avez posé une.
- [Manquants] ne montre que les fichiers réclamés par un preset mais absents de la carte.

## L'arbre des dossiers {#arbre}

À gauche, l'arborescence des échantillons, avec le nombre de sons de chaque dossier. Un clic sur un dossier limite la liste à son contenu ; le dossier choisi est aussi celui où partent les sons que vous envoyez au Deluge depuis cette page.

## L'aperçu {#apercu}

En bas : le nom et le chemin du son, sa **forme d'onde**, et une fiche — durée, format complet, taille, et, si l'analyse acoustique a tourné, tempo, tonalité et catégorie. À droite :

- la **Note**, de une à cinq étoiles ;
- la case [Favori], que le filtre [Favoris] utilise ;
- [Sur un pad du Deluge] pose le son sur le premier pad libre des **favoris d'échantillons de la machine** — la rangée de pads de son navigateur, seize par banque, seize banques ; une ligne dit alors lesquels. Sur un son qui y est déjà, le bouton devient [Retirer du pad du Deluge]. Le fichier de la banque est réécrit après votre accord, l'ancien gardé dans `_BACKUP`. Quittez le navigateur d'échantillons du Deluge avant l'envoi : il réécrit cette banque au moindre pad changé. Dans l'autre sens, les favoris posés sur la machine deviennent des favoris de l'application à chaque analyse ;
- ses **étiquettes** — la croix d'une étiquette la retire ; tapez-en une nouvelle dans le champ « Nouvelle étiquette… », puis [[Entrée]] ou [Ajouter] : « sombre », « à garder », « live »… Les étiquettes déjà posées sont proposées pendant la frappe ;
- combien de fichiers de la carte l'utilisent.

!!! retenir Notes, favoris et étiquettes restent sur l'ordinateur
    Ils sont gardés dans l'index de l'application, pas sur la carte : le Deluge ne les voit pas, et une réinitialisation de l'index les conserve.

## Écouter {#ecouter-echantillon}

[Écouter] joue le son choisi ; [Arrêter] coupe. Par défaut, **un simple clic dans la liste** suffit à écouter : la case [Écouter automatiquement l'échantillon sélectionné], dans Réglages ▸ Écoute, en décide. [[Espace]] arrête ou relance l'écoute depuis n'importe où, et un clic sur la forme d'onde rejoue le son depuis le début. Le volume d'écoute se règle dans les réglages ; il n'a aucun effet sur le Deluge.

En mode avancé, [Dans l'explorateur] ouvre le dossier du son dans l'Explorateur Windows, sans rien modifier.

## Traiter… {#traiter}

[Traiter…], en mode avancé, applique un ou plusieurs traitements à **tous les sons sélectionnés**. Une fenêtre propose :

| Traitement | Effet |
|---|---|
| [Mélanger en mono] | un seul canal : la taille est divisée par deux, la longueur ne change pas |
| [Retirer la composante continue] | recentre la forme d'onde sur zéro |
| [Normaliser la crête à] | monte ou baisse le niveau pour que la crête atteigne la valeur choisie (−1 dBFS par défaut) |
| [Couper le silence sous] | retire le silence au début et à la fin, sous le seuil choisi (−60 dB par défaut) |
| [Fondus d'entrée et de sortie de] | de courts fondus, pour éviter les clics (5 ms par défaut) |
| [Rééchantillonner à] | convertit à 44 100, 48 000, 32 000 ou 22 050 Hz |

[Simuler] ne traite rien : il calcule le **plan**, fichier par fichier, et l'affiche. Rien n'est écrit avant que vous l'acceptiez. Le traitement part ensuite en arrière-plan.

!!! attention Ce qui change la longueur d'un son
    Le rééchantillonnage et la coupe du silence changent la longueur des fichiers. Les presets qui bornent ce son en nombre d'échantillons sont **recalés dans la même opération**. Mais un morceau n'est jamais réécrit : les sons qu'un morceau utilise sont donc **écartés** de ces deux traitements, et le plan dit pourquoi.

Les originaux sont mis de côté dans le dossier `_BACKUP` à la racine de la carte, à l'octet près. Sur la copie de travail, ce dossier reste sur l'ordinateur et ne part pas sur le Deluge.

[Annuler un traitement…], à côté, remet ces originaux : choisissez le traitement dans la liste — sa date et son nombre de fichiers —, l'application annonce combien de sons seront remis, puis attend votre accord. La version que l'on remplace est d'abord gardée dans `_BACKUP` ; les bornes des presets recalées par un rééchantillonnage reprennent leur échelle d'origine.

!!! pro L'écrêtage ne se répare pas
    Baisser le niveau d'un son écrêté rend de la marge pour le mixage ; les sommets rabotés à l'enregistrement, eux, ne reviennent pas.

## Découper… {#decouper}

Un break, une boucle de batterie, une phrase : [Découper…] en fait un **kit où chaque pad joue une tranche**. Choisissez **un seul** son, puis cliquez.

[[figure boucle | Une boucle découpée : les coupes sur la forme d'onde, un pad par tranche. | les coupes, posées sur les attaques ; un pad par tranche, sur le même fichier ; Aucun fichier audio n'est dupliqué : chaque rangée du kit joue une portion de la boucle.]]

La fenêtre montre la forme d'onde avec ses coupes numérotées, et règle leur placement :

- [Sur les attaques] pose les coupes là où le son frappe. Le curseur **Sensibilité** en trouve plus ou moins ; la case [Aligner sur le tempo] ramène les coupes sur la grille, pour qu'un break rejoué reste en place.
- [En divisions égales] coupe en parts égales — ce qui suffit pour une boucle bien coupée : quatre secondes à 120 BPM donnent seize tranches d'une double-croche.
- **Tranches** fixe leur nombre, jusqu'à 32 (16 par défaut).

Le tableau donne le début, la durée et la longueur de chaque tranche. Un clic sur une ligne, ou sur la forme d'onde, **écoute la tranche** ; [Écouter] la rejoue.

Trois façons de conclure :

- [Écrire le kit] écrit un kit dans `KITS` : chaque rangée joue sa portion du **même fichier**. Rien n'est dupliqué, et rien n'occupe plus de place.
- [Exporter en fichiers…] écrit chaque tranche dans son propre fichier, dans un dossier `SAMPLES/… TRANCHES`. Ce n'est pas nécessaire pour jouer le découpage sur le Deluge, et cela double la place occupée : la fenêtre le rappelle avant d'écrire.
- [Écrire en morceau] écrit dans `SONGS` un morceau neuf : le kit des tranches, et un clip qui rejoue la boucle tranche par tranche, chacune à sa place.

[Fermer] quitte sans rien écrire.

## Créer un instrument… {#instrument}

Un dossier de notes — un piano échantillonné, une guitare jouée note à note — n'est rien sur le Deluge tant qu'aucun preset ne les joue. [Créer un instrument…] en fait un **preset multi-échantillon** : chaque son devient une tranche du clavier, qui va jusqu'à mi-chemin du son suivant, comme le Deluge le fait quand on charge un dossier sur la machine. Choisissez le dossier dans l'arbre — ou un de ses sons dans la liste —, puis cliquez. Relâchée, une note s'éteint en une demi-seconde (relâche 8) : le son neuf du Deluge la couperait net.

La hauteur de chaque son vient, dans l'ordre :

- d'un **numéro MIDI** écrit dans son nom, à côté de la note (« (C#3)_61 ») ;
- du **nom de la note** (« A1 », « Db4 », « C#3 »). Les banques ne comptent pas toutes les octaves de la même façon : le Deluge appelle « C3 » le do 60, la plupart des banques « C4 ». L'application écoute quelques fichiers pour trancher, et le dit ;
- du bloc `smpl` du fichier, sauf si tous les sons y portent la même note — le Deluge s'en méfie, l'application aussi ;
- de l'**écoute** du son.

Une **couche de vélocité** écrite dans le nom (« A1-97-127 ») devient un preset à part : une tranche du Deluge n'a qu'une note haute, pas de vélocité. Deux sons sur la même note : le second est écarté, et la fenêtre le dit.

La fenêtre montre chaque tranche — le fichier, sa note, d'où elle vient, jusqu'où elle va — et propose un **nom** et un **dossier** dans `SYNTHS` (`Multi` par défaut). [Écouter] joue l'instrument sur l'ordinateur, un do par octave. [Créer l'instrument] montre les fichiers à écrire et attend votre accord ; aucun fichier n'est remplacé, et les échantillons ne sont pas touchés.

## Table d'onde… {#table-onde}

En mode avancé, [Table d'onde…] tire du son choisi une **table d'onde** pour le moteur WAVETABLE du Deluge : une période du son, prélevée soixante-quatre fois du début à la fin, chacune sur 2 048 points — ce qu'attend le firmware. Choisissez un son **tenu** : une nappe, une voix, une note qui évolue ; un son sans hauteur nette est refusé. La table part dans `SAMPLES/WAVETABLES`, sous le nom donné, après votre accord ; rien n'est remplacé.

Sur le Deluge, choisissez-la pour un oscillateur de type WAVETABLE, et parcourez-la avec sa position (OSC ▸ WAVE-INDEX). Partez d'un son à **un seul** fichier : sur un instrument multi-échantillon, la machine ne met la table que dans une tranche, et les notes des autres se taisent, sans message. Le [Générateur](#generateur) s'en sert aussi, pour les genres qui emploient ce moteur. L'écoute sur l'ordinateur parcourt la table comme la machine : la position, ses câbles compris (une enveloppe, un LFO), glisse d'un cycle au suivant en les fondant, et une note aiguë perd les harmoniques qu'elle ne peut pas porter. La lecture d'un cycle reste une approche de celle du firmware.

## Sons proches {#sons-proches}

Sur des milliers d'échantillons, le nom et le dossier ne suffisent plus. Choisissez un son, cliquez [Sons proches] : la liste ne montre plus que ce qui lui **ressemble**, du plus proche au plus lointain, avec une colonne **Proximité** en pour cent. Le bouton devient [Toute la liste], qui ramène la liste entière.

La comparaison porte sur huit mesures faites par l'analyse acoustique : brillance, contenu grave et aigu, étalement du spectre, caractère bruité, rapport crête sur moyenne, temps d'attaque. Les voisins viennent souvent d'un autre dossier, et c'est voulu : un kick trouve des toms, une caisse claire trouve des rimshots. C'est ce qui se ressemble à l'oreille, pas ce qui est rangé ensemble.

!!! attention Il faut l'analyse acoustique
    Un son sans mesures acoustiques ne peut pas être comparé : l'application le dit. Cochez « Analyse acoustique » dans les réglages, puis relancez l'analyse.

## Du PC au Deluge, et retour {#envoyer-depuis-echantillons}

[Envoyer au Deluge…] choisit des fichiers sur l'ordinateur et les pose sur la carte, **dans le dossier choisi dans l'arbre**. Le plan est montré avant toute copie (voir [Échanger des fichiers](#echanges)).

Dans l'autre sens, **glissez des lignes de la liste** vers l'Explorateur ou votre logiciel de musique : ils en reçoivent une copie. La carte n'est pas touchée.

# Générateur {#generateur page=Generator}

> Fabriquer des presets de synthé et des kits de batterie, par genre musical ou au hasard, les écouter, puis garder ceux qui plaisent.

[[figure generateur | Le plan de l'onglet « Preset de synthé ». | Actions ; générer, au hasard, écouter, enregistrer, essayer dans l'atelier ; Réglages ; genre, rôle du son — en mode avancé, moteur, graine, six curseurs ; Le son ; description, forme d'onde, spectre, réglages ; Variations ; huit variantes, l'historique, le fondu]]

La page a deux onglets : [Preset de synthé] et [Kit de batterie]. Les boutons de l'en-tête suivent l'onglet : ceux du preset, ou ceux du kit.

## Choisir un genre et un rôle {#genre-role}

À gauche, **vingt-deux genres**, chacun un pad à sa couleur : Acid, Ambient, Berlin school, Boards of Canada, Deep house, Detroit, Downtempo, Drum and bass, Dubstep, Electro, Funk, Hardcore, House, IDM, Industrial, Jungle, Lo-fi, Minimal, Psytrance, Synthwave, Techno, Trance. L'infobulle de chacun décrit son caractère et sa plage de tempo.

Dessous :

- **Rôle du son** — ce que le son doit faire dans un morceau : Basse, Lead, Nappe, Pincé, Clavier, Accord bref, Effet, Bourdon, Arpège, Cloche. Une basse ne se règle pas comme une nappe.
- En mode avancé, **Moteur** — [Choisi par le genre], qui donne les sons les plus typés, ou Soustractive, FM, Ring mod.
- En mode avancé encore, **Graine** — celle du son affiché, le nombre qui le rend reproductible : deux générations avec la même graine et les mêmes réglages donnent **exactement** le même son. Tapez-en une, puis [[Entrée]] : le générateur refait ce son-là.

En mode avancé, **six curseurs** orientent le résultat : **Brillance** (le filtre), **Mouvement** (LFO et enveloppe de modulation), **Espace** (réverbération et délai), **Saleté** (distorsion, résonance, réduction numérique), **Largeur** (unisson, désaccord, chorus) et **Complexité** (le nombre de modulations). Ils orientent le prochain son, et **retouchent le son affiché** quand c'est le générateur qui l'a fait : même graine, même genre, seuls bougent les réglages que règle le curseur.

Les réglages de gauche **suivent le son affiché** : une variante adoptée, un son rappelé de l'historique ou tiré [Au hasard] y remettent son genre, son rôle, sa graine et ses curseurs.

## Générer et écouter {#generer}

- [Générer] fabrique **un autre son** du genre et du rôle choisis, sous une nouvelle graine, à chaque clic. Rien n'est encore écrit sur la carte.
- [Au hasard] tire un genre, un rôle et des curseurs, puis génère.
- [Muter], en mode avancé, repart du son actuel et en change quelques réglages : de quoi explorer autour d'une idée qui plaît.
- [Écouter] joue le son — calculé par l'ordinateur, ou par le Deluge s'il est branché et l'écoute réglée sur lui.
- [Modifier le son…], en mode avancé, ouvre l'éditeur du son courant : chaque réglage à la main, au cran de la machine et en clair (voir [Modifier un son à la main](#atelier-modifier-son)). Le son retouché rejoint l'historique.

Au centre, le son obtenu : son nom et sa description, sa forme d'onde et son spectre ; en mode avancé, ses **réglages obtenus** en encodeurs, son enveloppe d'amplitude et sa courbe de filtre.

!!! retenir Un preset généré fait du son
    Un oscillateur muet, un filtre fermé, une enveloppe sans attaque ni tenue sont rattrapés avant l'écriture.

!!! retenir L'écoute de l'ordinateur refait les calculs du Deluge
    Formes d'onde, filtres, saturation, FM, effets, réverbération et niveaux : l'ordinateur reprend, étage par étage, ce que calcule le firmware de la machine (1.3). Un decay de 13 dure 1,8 seconde ici comme sur le Deluge, une basse au filtre fermé reste sombre, un son poussé sature au même endroit. Le LFO 1 court d'une note à l'autre, comme sur la machine, et le glissé suit la fréquence. Le filtre SVF, le « tape warble » et le compresseur maître du morceau sont ceux du firmware. L'étirement d'un échantillon aussi (Pitch/Speed sur « Independent », ou Speed réglé) : deux têtes de lecture fondues l'une dans l'autre, calées sur la forme d'onde ; la machine tire ses sauts au hasard, ils ne tombent donc pas aux mêmes endroits ici. L'arpégiateur aussi, avec ses fonctions communautaires — rythmes, longueur de séquence, « ratchets », accords dans la gamme du morceau, probabilités, étalements, vitesse libre : avec le verrou (« Randomizer Lock »), ses tirages sont ceux que la machine a écrits dans le fichier, note pour note ; sans lui, ils tombent ailleurs. Reste approchée la lecture des échantillons, plus simple ; pour l'entendre tel quel, faites-le jouer par la machine : [Essayer dans l'atelier], puis écrivez le morceau.

## Retoucher, garder {#retoucher}

Sous le nom du son, **Retoucher** : cinq paires de pads, une par curseur — Brillance, Saleté, Espace, Largeur, Mouvement. Le pad **−** et le pad **+** poussent le curseur d'un cinquième de sa course : *plus sombre* ou *plus brillant*, *plus propre* ou *plus sale*, *plus sec* ou *plus d'espace*, *plus étroit* ou *plus large*, *plus statique* ou *plus de mouvement*. C'est **le même son** : chaque décision du générateur a son propre tirage, et seuls bougent les réglages que ce curseur règle. Un son retouché à la main garde ses retouches. Chaque retouche rejoint l'historique, avec son nom : « ORAGE SUB · Plus sombre ».

Les pads ne s'allument que pour un son fait par le générateur : un preset venu de la carte, un fondu ou une mutation n'ont pas de réglages à refaire — [Modifier le son…] les retouche à la main.

En mode avancé, **Garder en générant** : huit pads, un par aspect du son — [Moteur], [Timbre], [Filtre], [Enveloppes], [Mouvement], [Largeur], [Espace], [Modulations]. Un pad allumé reste quand [Générer] tire un autre son : gardez le filtre et les enveloppes d'une basse qui sonne juste, et faites défiler les timbres.

!!! astuce Trouver, puis affiner
    [Générer] jusqu'à un son qui vous accroche ; allumez ce qui vous plaît (le timbre, les enveloppes) et générez encore ; puis les pads de **Retoucher** pour le régler à l'oreille, et [Produire 8 variantes] pour explorer autour.

## Variations, historique, fondu {#variations}

À droite :

- [Produire 8 variantes] crée huit cousins du son actuel. **Un clic** sur une variante l'écoute, **un double-clic** l'adopte. Pour un son du générateur, ce sont des variantes **dans le style** : chacune tire à nouveau un seul aspect (« Autre filtre », « Autres enveloppes ») ou pousse un seul curseur (« Plus sale »), sans quitter le genre ni le rôle, et garde les retouches faites à la main. Pour un son venu d'ailleurs, chaque variante en déplace un peu tous les réglages.
- **Historique** : chaque son généré s'y empile ; un double-clic le rappelle.
- En mode avancé, **Fondre** : choisissez un son dans l'historique, réglez le curseur — à gauche le son courant, à droite le son choisi — puis cliquez [Fondre]. Les réglages continus se mélangent selon le dosage ; les choix tranchés, comme les formes d'onde, basculent à mi-chemin.
- En mode avancé, [Générer un lot dans un dossier…] fabrique d'un coup jusqu'à 64 presets du genre choisi et les écrit dans un sous-dossier de `SYNTHS`.

## Garder un son {#enregistrer-preset}

[Enregistrer dans SYNTHS] demande un **nom** — assaini pour la carte — puis un **sous-dossier** de `SYNTHS` (« Generes » par défaut ; vide, la racine de `SYNTHS`). Si un fichier porte déjà ce nom, l'application demande avant de le remplacer — et, avec le garde-fou des réglages, garde une copie `.bak` de l'ancien.

[Essayer dans l'atelier] donne le son au morceau de l'atelier, sur la piste de son rôle — la basse pour une basse, les accords pour une nappe —, ou au prochain morceau s'il n'y en a pas : vous l'entendez **en situation**, et ses variantes restent dans le style (voir [Des sons venus d'autres pages](#atelier-venus)).

## Construire un kit {#construire-kit}

L'onglet [Kit de batterie] assemble un kit **à partir de vos échantillons**. Le kit se construit autour d'une machine ou d'une banque de votre bibliothèque — une 909, une Linndrum, un kit d'artiste —, choisie selon le genre ; les rôles qu'elle n'a pas sont complétés ailleurs. Chaque rangée est réglée comme le Deluge la crée : l'échantillon joué jusqu'au bout et sensible à la vélocité ; volume et panoramique suivent les kits de la carte, toms en éventail.

- **Genre** oriente le choix des sons : une grosse caisse techno ne ressemble pas à une grosse caisse funk.
- **Nom du kit** est le nom du fichier qui sera écrit dans `KITS`.
- En mode avancé, **Graine** : même graine, même kit.
- En mode avancé, **Dossier à privilégier**, facultatif, limite la recherche à un dossier de la carte, par exemple `SAMPLES/Artists/…`.
- **Rangées** : un pad par rôle — [Kick], [Snare], [HatC], [HatO], [Clap], [Rim], [TomL], [TomM], [TomH], [Crash], [Ride], [Shaker], puis les percussions [China], [ConL], [ConM], [ConH], [Cowbell], [Block], [Claves], [Tambourine], [Guiro], [Timpany]. Ceux que le genre conseille s'allument quand vous le choisissez ; allumez ou éteignez les autres à votre goût — un kit de house sans tom, un kit de lo-fi avec un tambourin. Un rôle dont votre bibliothèque n'a aucun échantillon reste éteint. [Celles du genre] revient aux rangées conseillées. Le kit range les rangées allumées dans l'ordre du genre, la grosse caisse en bas.

[Construire le kit] l'assemble — rien n'est encore écrit. [Écouter le kit] joue ses rangées l'une après l'autre. Une rangée ne vous plaît pas ? Choisissez-la dans la liste, puis [Autre son] : un autre son du même rôle la remplace, de la même machine d'abord, d'une machine voisine ensuite. Ou [Choisir l'échantillon…] (ou un double-clic sur la rangée) : la liste de **tous** les sons de votre bibliothèque qui peuvent la jouer, ceux de la même machine en tête, puis ceux qui conviennent au genre. **Un clic en écoute un** ; un filtre resserre la liste par le nom ou la machine ; [Utiliser ce son] le met à la rangée — son nom, son volume et son panoramique suivent son rôle. [Enregistrer dans KITS] l'écrit dans `KITS`, sous le nom du kit ; si ce nom est déjà pris, l'application demande avant de remplacer le fichier. [Essayer dans l'atelier] en fait la batterie du morceau de l'atelier, ou du prochain.

!!! attention Le kit puise dans l'index
    Sans analyse de la carte, le générateur de kits ne trouve aucun échantillon. Lancez d'abord [Analyser la carte], sur l'accueil.

@partie espace-deluge Songs | Le Deluge | Ses morceaux, la santé de sa carte, ses branchements — et la machine au bout du câble USB

# Morceaux {#morceaux page=Songs}

> Ce que contient chaque morceau, ce dont il dépend, et ce qui lui manque — à écouter, et à continuer dans l'atelier.

!!! retenir Une page qui touche un morceau d'une seule façon
    Un preset se regénère, un échantillon se retélécharge ; un morceau est du travail. Une seule commande de cette page écrit dans un fichier de morceau : [Volume par lots…], au niveau avancé, qui remplace ses **seuls volumes de piste**, après la preuve que rien d'autre ne change, l'original gardé hors de la carte (voir [Le volume par lots](#volume-par-lots)). Ses exports écrivent **ailleurs**, à l'endroit que vous choisissez.

## La liste et la fiche {#liste-morceaux}

À gauche, les morceaux : nom, tempo, nombre de clips, de notes, de mesures ; le champ « Rechercher un morceau… » filtre sur le nom. À droite, le morceau choisi : une **vignette** en couleurs, celle de la vue Morceau de la machine, et une fiche — tempo, gamme, clips de session et d'arrangement, notes, plus long clip, sections, instruments, densité en notes par mesure, swing, firmware.

## Clips, Instruments, Échantillons {#onglets-morceaux}

| Onglet | Ce qu'il liste |
|---|---|
| [Clips] | chaque clip : son nom, son preset, sa longueur en mesures, son nombre de notes, sa section |
| [Instruments] | chaque instrument — synthé, kit, MIDI, CV, audio —, son nom, son dossier, et s'il est **présent** sur la carte |
| [Échantillons] | chaque fichier audio dont le morceau dépend, et s'il est présent |

Un preset ou un échantillon marqué « ABSENT » rendra le morceau muet par endroits sur la machine.

## Écouter {#ecouter-morceau}

- [Écouter le morceau] calcule le morceau entier sur l'ordinateur, sur son arrangement — ou ses sections dans l'ordre, répétées autant de fois que le morceau le dit —, avec les sons et les réglages de chaque clip, et le joue **pendant que la suite se calcule** : le début sonne au bout d'une seconde ou deux, la suite le rejoint avant que la lecture l'atteigne. Avec la sortie de secours de Windows (celle qui joue un fichier entier), il faut attendre la fin du calcul : un quart de minute environ pour un morceau de trois minutes.
- Dans l'onglet [Clips], [Écouter le clip] joue le clip choisi sur toute sa boucle, comme la machine le joue ; un double-clic sur un clip fait de même, et [[Espace]] aussi.
- [Arrêter] coupe l'écoute, et le calcul s'il tourne encore.

L'écoute est celle de l'atelier, vérifiée contre des exports de pistes de la machine. Les pistes MIDI, CV et audio ne sonnent pas ici : seul le Deluge les fait jouer. Rien n'est écrit sur la carte.

## Le volume des pistes, par lots {#lots-morceaux}

En mode avancé, [Volume par lots…] règle d'un coup le volume des **pistes de synthé** et des **pistes de kit** des morceaux que la liste montre — ou des lignes choisies —, chacune de son réglage : la même fenêtre, le même aperçu et le même retour que pour les presets (voir [Le volume par lots](#volume-par-lots)). Le morceau est réécrit **en place** : seuls ses volumes de piste changent, dans chaque clip qui joue l'instrument.

## Ouvrir dans l'atelier {#morceau-atelier}

[Ouvrir dans l'atelier] ouvre le morceau choisi dans l'[atelier](#atelier-completer) : ses pistes, ses clips, ses sons et ses sections deviennent ceux du projet ; le guide dit ce qui accroche, vous retouchez, et vous ajoutez des pistes, des clips et des sections. L'atelier écrit ensuite une nouvelle version, à côté : le morceau choisi reste tel quel.

## Exporter {#exporter-morceau}

Ces exports sont du mode avancé.

- [Clip en MIDI] écrit le clip choisi dans l'onglet Clips en fichier `.mid`.
- [Morceau en MIDI] écrit tout le morceau dans un seul fichier MIDI, **une piste par clip**, la batterie sur le canal des percussions. Toutes les pistes démarrent au début : les clips du Deluge sont des boucles de la grille de session, et le fichier ne sait pas quand chacune se déclenche.
- [Rassembler…] copie dans un dossier de votre choix le morceau, **les presets qu'il nomme et les échantillons qu'ils lisent**, avec leur arborescence d'origine. Le dossier obtenu a la forme d'une carte : recopié à la racine d'une autre, le morceau y joue tel quel. La liste complète s'affiche avant la première copie, et ce qui manque est signalé.
- [Rapport HTML] enregistre une fiche du morceau en page web : chiffres, clips, instruments, échantillons manquants.
- [Dans l'explorateur] ouvre le dossier du morceau.

!!! pro Archiver un morceau fini
    [Rassembler…] est la bonne façon de mettre un morceau à l'abri ou de le donner : rien n'est oublié, pas même l'échantillon rangé ailleurs qu'un preset réclame.

# Santé de la carte {#sante page=Health}

> Ce qui va mal sur la carte, et comment le réparer — toujours en montrant le plan d'abord.

## Diagnostiquer {#diagnostiquer}

[Diagnostiquer] cherche les anomalies dans l'index déjà constitué : il **ne relit pas la carte** et prend moins d'une seconde. Il part de lui-même à la première visite. Le diagnostic n'a de sens qu'après une analyse : sans index, il n'y a rien à juger.

Le résultat s'affiche dans l'onglet [Rapport] : la **note sur 100**, une appréciation, la liste des **anomalies** classées par gravité, et le **détail** de celle que vous choisissez — ce qu'elle signifie, les fichiers concernés, et comment la corriger.

[[figure sante | La note de santé, et ce que dit sa couleur sur l'accueil. | 90 et plus ; carte en très bon état ; 70 à 89 ; quelques points à surveiller ; 40 à 69 ; une carte à nettoyer ; moins de 40 ; à remettre en ordre]]

La note part de 100 et perd **5 points par sorte d'erreur** et **2 par sorte d'avertissement** : elle compte les catégories de défauts, pas les fichiers. Trois cents fichiers parasites sont un seul problème à régler, pas trois cents.

## Ce que le diagnostic sait trouver {#controles}

| Anomalie | Gravité | Correction automatique |
|---|---|---|
| Dossiers standards absents | erreur | oui : les créer |
| Plusieurs fichiers de firmware à la racine | erreur | — |
| Échantillons référencés mais absents | erreur | oui : relier au remplaçant de même nom |
| Fichiers XML illisibles | erreur | — |
| Espace libre faible | avertissement | — |
| Échantillons en double | avertissement | oui : n'en garder qu'un |
| Fichiers XML réparés à la lecture | avertissement | — |
| Noms de fichiers problématiques | avertissement | oui : renommer |
| Chemins trop longs (plus de 200 caractères) | avertissement | — |
| Échantillons écrêtés | avertissement | oui : rendre de la marge |
| Composante continue | avertissement | oui : la retirer |
| Échantillons muets | avertissement | — |
| Fichiers parasites (`._*`, `.DS_Store`, `Thumbs.db`…) | avertissement | oui : les supprimer |
| Aucune sauvegarde | avertissement | — |
| Échantillons jamais utilisés | information | oui : les archiver dans `_UNUSED` |
| Fréquences d'échantillonnage inhabituelles | information | oui : convertir en 44,1 kHz |
| Échantillons très volumineux (plus de 20 Mio) | information | — |
| Percussions en stéréo | information | oui : passer en mono |
| Arborescence très profonde (plus de 8 niveaux) | information | — |
| Fichiers non audio dans `SAMPLES` | information | — |
| Dossiers vides | information | oui : les supprimer |

Un fichier XML à plusieurs racines est normal dans les anciens firmwares : il n'est pas signalé. Les contrôles d'écrêtage, de continu et de silence demandent l'analyse acoustique.

## Corriger automatiquement {#corriger}

Dans le rapport, **cochez** les anomalies à corriger — seules celles qui le permettent ont une case —, puis [Corriger automatiquement]. Le **plan exact** s'affiche : chaque fichier, chaque opération, en rouge ce qui supprime. Rien n'est fait avant votre accord.

L'ordre des opérations est imposé par la prudence : les références cassées sont réparées **avant** tout archivage, parce qu'un échantillon paraît inutilisé justement quand la référence qui le désigne est cassée.

En mode avancé, [Exporter le rapport] enregistre le diagnostic en page HTML, à l'endroit choisi.

## Doublons {#doublons}

Les groupes de fichiers **rigoureusement identiques**, vérifiés octet par octet — une empreinte partielle ne suffit pas : elle a déjà déclaré identiques des fichiers qui différaient. Le tableau donne chaque groupe, ses fichiers et la place gaspillée.

[Exemplaire à conserver] décide lequel garder : [Chemin le plus court], le plus long, [Le plus utilisé], le plus ancien ou le plus récent. [Supprimer les doublons] montre d'abord la liste exacte des fichiers à supprimer ; les presets qui citaient un doublon sont redirigés vers l'exemplaire gardé.

## Manquants {#manquants}

Les échantillons réclamés par un preset, un kit ou un morceau, mais absents de la carte — avec qui les réclame.

- [Chercher des remplaçants] cherche sur la carte des fichiers qui pourraient les remplacer, par le nom, la taille et l'empreinte. Rien n'est modifié.
- [Relier automatiquement] corrige les presets pour qu'ils pointent vers le remplaçant trouvé — **seulement** quand il porte exactement le même nom de fichier : rediriger vers un nom approchant serait un pari, pas une réparation. Une copie `.bak` reste à côté de chaque fichier modifié.

## Inutilisés {#inutilises}

Les échantillons qu'aucun fichier de la carte ne cite, avec leur durée et leur taille. Ce n'est pas un défaut : une bibliothèque garde des sons en réserve. [Archiver dans _UNUSED] les **déplace** dans un dossier `_UNUSED` à la racine de la carte ; rien n'est supprimé, tout se récupère.

Ce que le Deluge enregistre lui-même — `SAMPLES/RECORD`, `SAMPLES/RESAMPLE`, `SAMPLES/CLIPS`, `SAMPLES/EXPORTS` — n'est cité par aucun preset, et ce sont pourtant vos prises : ces dossiers restent hors de la liste et de l'archivage.

## Sauvegardes {#sauvegardes}

Une sauvegarde copie la carte dans le **dossier des sauvegardes** (Réglages ▸ Sûreté des écritures), dans un sous-dossier daté.

- Par défaut, elle copie les **morceaux, presets et kits**, avec les réglages et les favoris de la machine (le dossier `SETTINGS` du firmware 1.3) : quelques mégaoctets, moins d'une seconde — de quoi sauvegarder souvent.
- [Inclure les échantillons] ajoute les sons : plus d'un gigaoctet sur une carte bien remplie, à réserver aux sauvegardes complètes.
- [Compresser en .zip] la regroupe en une archive, plus lente à écrire, bien plus petite.

[Sauvegarder maintenant] la crée. Dans le tableau — date, libellé, nombre de fichiers, taille — choisissez une sauvegarde, puis :

- [Comparer] montre ce qui a changé depuis : fichiers modifiés, ajoutés, retirés ;
- [Restaurer] remet sur la carte les fichiers de la sauvegarde. Le nombre de fichiers remplacés est annoncé d'abord, et leurs versions actuelles sont mises à l'abri dans une sauvegarde « avant restauration ».

!!! attention Restaurer écrase
    C'est la seule action de la page qui remplace des fichiers de la carte par d'autres. Elle se confirme, et garde les versions remplacées — mais vérifiez avec [Comparer] avant.

!!! pro Deux sauvegardes, deux usages
    Ces sauvegardes datées sont faites **par l'application**. La « sauvegarde de la carte » déclarée dans Réglages ▸ Carte du Deluge est autre chose : votre copie complète de la carte, que l'application lit sans jamais y écrire, et met à jour sur commande (voir [La sauvegarde de la carte](#sauvegarde-carte)).

# Hub MIDI {#hub page=Hub}

> L'ordinateur au centre : vos claviers et vos surfaces de contrôle jouent le Deluge, le DAW s'y joint, et un coup d'œil dit qui joue quoi.

Le Deluge n'a qu'une prise USB : relié à l'ordinateur, il ne peut plus recevoir un clavier. Le hub fait suivre — ce qui arrive d'une entrée MIDI part vers une sortie —, et il le fait tant que l'application est ouverte, quelle que soit la page affichée. [[Ctrl+M]] ouvre la page ; la pastille « Hub », dans la barre d'état, dit partout combien de branchements passent, et y mène d'un clic.

!!! retenir Rien n'est écrit, rien n'est joué sans vous
    Le hub ne touche ni à la carte ni aux réglages du Deluge. Il n'ouvre que les ports de ses branchements, et ne relaie que ce que vos appareils envoient. Les SysEx ne le traversent pas : ceux du Deluge restent le dialogue de l'application avec lui.

## La grille {#hub-grille}

Chaque **source** est une rangée : un clavier, une surface de contrôle, le Deluge lui-même — ce que jouent ses pistes MIDI, son horloge, les réglages qu'il renvoie —, un port venu du DAW. Chaque **destination** est une colonne : le Deluge, le synthé de Windows — de quoi essayer sans rien brancher —, un port vers le DAW, un autre appareil. La diode de chaque port est à sa couleur : l'or pour le Deluge, le cyan pour un clavier ou une surface, le rose pour un port virtuel, le violet pour le synthé de Windows ; un simple cercle, l'appareil est débranché.

Un pad éteint au croisement : cliquez, la rangée est **branchée** sur la colonne. Un pad allumé : cliquez pour le choisir, la fiche du dessous le règle ; un clic droit le coupe ou le retire. Le pad porte sa cible : **A** pour l'instrument sélectionné sur le Deluge, **P2** pour sa piste 2, un chiffre pour un canal imposé, **=** pour le canal d'origine.

| Pad | Ce qu'il dit |
|---|---|
| plein, à la couleur de la page | en service ; il brille quand un message passe |
| cerclé, sombre | coupé : il garde sa place, rien ne passe |
| en pointillés ambre | il attend : un appareil débranché, le hub à l'arrêt, ou une cible que le Deluge n'a pas réglée |
| rouge, marqué « ! » | sa source s'est emballée : une boucle MIDI, coupée d'office |

Un clavier branché, et encore relié à rien ? La page le propose : [Brancher sur le Deluge] le relie à l'instrument que vous regardez sur la machine. Si le Deluge est au bout du câble sans être connecté, [Connecter le Deluge] ouvre ses ports, comme sa pastille de la barre du haut.

[Hub en marche], dans l'en-tête, arrête et relance le tout : à l'arrêt, les ports sont rendus aux autres logiciels et les branchements restent en place. [Tout éteindre] relâche ce que le hub tient et demande le silence à chaque sortie. Les branchements sont retenus d'une séance à l'autre : un clavier rebranché retrouve les siens, et la barre d'état le dit.

!!! retenir Aucune note coincée
    Le hub sait quelles notes il a fait passer. Couper un branchement, le régler touche enfoncée, débrancher un clavier ou quitter l'application relâche ces notes-là, là où elles sont parties — et la pédale, et la molette.

## Jouer le Deluge au clavier {#hub-deluge}

Un branchement vers le Deluge arrive sur une **cible** de son mode MIDI Follow. La liste « Arrive sur » les propose, avec le canal que la machine leur a donné — lu sur sa carte, dans `SETTINGS/MIDIFollow.XML`.

- **L'instrument sélectionné — MIDI Follow A** : le Deluge joue l'instrument du clip où vous êtes. Changez de clip sur la machine, le clavier suit. Un kit répond à partir de la note 36 (Kit Root Note). C'est le choix d'office ; il demande le réglage MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel A, celui de [Deux réglages sur la machine](#reglages-machine).
- **Une piste** (firmware 1.3) : MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel Track 1 à 16 donne un canal à une piste du morceau ; ce qui arrive sur ce canal va à **cette** piste, quelle que soit celle que vous regardez. Deux surfaces jouent ainsi deux pistes à la fois — un clavier sur la basse, des pads sur le kit. Une piste sans canal sur la machine laisse le branchement en attente, et la fiche dit quoi régler. Le niveau simple ne montre que les pistes déjà réglées ; le mode avancé les montre toutes.
- **Un canal** : celui d'origine, ou un canal imposé de 1 à 16 — pour une piste du Deluge qui a appris son propre canal, ou pour tout autre appareil.

[Octave −] et [Octave +] transposent ce qui passe ; la case [En service] coupe le branchement sans le retirer ; [Retirer le branchement] le retire.

!!! astuce Le Deluge change de canal ? Le branchement suit
    Les cibles sont relues sur la carte à chaque synchronisation : changez Channel A sur la machine, le hub envoie sur le nouveau canal — une note tenue est d'abord relâchée sur l'ancien.

## Régler finement un branchement {#hub-reglages}

En mode avancé, la fiche montre le reste :

| Réglage | Ce qu'il fait |
|---|---|
| Écoute | tous les canaux de la source, ou un seul |
| Touches | l'étendue du clavier qui passe : le bas vers une destination, le haut vers une autre |
| Le compteur de demi-tons | la transposition fine, de −60 à +60 |
| [Notes] | les touches, avec leur force |
| [Molette et pression] | la molette de hauteur, la pression par canal et par touche |
| [Contrôleurs] | boutons, curseurs, pédale, molette de modulation |
| [Programmes] | les changements de programme — fermés d'office |
| [Horloge et transport] | l'horloge, le départ, l'arrêt, la position — fermés d'office |

**Les boutons d'une surface de contrôle** se posent sur les réglages du Deluge. Cliquez [Apprendre un bouton], tournez un bouton : il entre dans la table, et la liste de sa ligne propose les réglages que MIDI Follow pilote — fréquence du filtre, résonance, attaque… —, lus dans la [table des contrôleurs](#midi-follow) de votre carte. Le hub traduit alors le numéro que la surface envoie en celui que le Deluge attend. [Oublier ce bouton] retire la ligne choisie.

!!! attention Le réglage Takeover de la machine
    En **Pickup** ou en **Scale**, le Deluge ignore un bouton tant qu'il n'a pas « rattrapé » la valeur du réglage : tournez-le jusqu'à la croiser. C'est le comportement de la machine, voulu pour éviter les sauts.

## Ce qui passe {#hub-moniteur}

En mode avancé, le moniteur écrit chaque message à son passage : sa source, ce qu'il est, et combien de branchements l'ont relayé — « nulle part » veut dire qu'il est arrivé sans trouver de sortie. Dessous, le **retard** mesuré entre l'arrivée d'un message et son départ : quelques centièmes de milliseconde d'ordinaire. [Vider le moniteur] efface les lignes.

!!! pro Une boucle MIDI est coupée d'office
    Un appareil ou un port qui renvoie ce qu'il reçoit fait tourner un message en rond. Une source qui débite plus de 4 000 messages par seconde, ou qui répète la même note plus de 64 fois dans la seconde, est coupée : son pad passe au rouge. Défaites la boucle, puis [Rétablir la source].

## Avec le DAW {#hub-daw}

Sous Windows 11, les ports MIDI se partagent : votre DAW peut ouvrir le clavier et le Deluge en même temps que le hub. Le plus simple est donc souvent de laisser le DAW jouer le Deluge lui-même (voir [Jouer ensemble](#daw-ensemble)), pendant que le hub relie le clavier à la machine.

Pour que le hub parle au DAW — choisir d'ici ce qu'il reçoit, lui envoyer ce que joue le Deluge —, il faut un **port virtuel** : une paire de ports en boucle, créée par l'application « MIDI Settings » — elle vient avec les outils de Windows MIDI Services, à installer depuis le site de Microsoft — ou par loopMIDI. Ils paraissent dans la grille sous leur nom, la diode rose. Branchez le clavier sur l'un, choisissez-le comme entrée dans le DAW ; ce que le DAW envoie sur l'autre paraît en rangée, à brancher sur le Deluge.

!!! attention Un clavier, deux chemins
    Si le DAW ouvre lui-même le clavier **et** renvoie ses notes au Deluge pendant que le hub les y envoie aussi, chaque note arrive deux fois. Gardez un seul chemin : coupez le branchement du hub, ou l'entrée du clavier dans le DAW.

!!! attention L'horloge
    L'horloge du DAW vers le Deluge passe mieux en direct que par le hub, qui ajoute sa gigue à chaque top. La case [Horloge et transport] sert surtout à faire suivre l'horloge **du Deluge** vers un port virtuel.

# DAW {#daw page=Daw}

> Le pont entre le Deluge et votre logiciel de musique : un morceau part vers le DAW, un projet du DAW revient en morceau, et le DAW joue les sons du Deluge en direct.

!!! retenir Rien n'est remplacé
    L'export écrit un dossier **neuf** sur le PC. L'import et la copie pour le direct écrivent des fichiers **neufs** dans SONGS, après le plan et votre accord. Un morceau existant n'est jamais modifié.

## Vers le DAW {#daw-vers}

Choisissez un morceau à gauche : la fiche dit ce que le DAW recevra — tempo, pistes, clips, notes, sections, et si l'arrangement est **celui du morceau** ou s'il est **déduit des sections**, jouées dans l'ordre et répétées autant de fois que le morceau le dit.

| Case | Ce qu'elle écrit |
|---|---|
| [Ableton Live — un set .als prêt à ouvrir] | un set Live : une piste MIDI par piste du morceau, une scène par section, l'arrangement entier, les repères, le tempo et les pistes audio. Il est bâti avec les fichiers de **votre** Live (trouvé tout seul) ; sans Live sur le PC, la case est grisée. le set suit l'**édition** de votre Live, que la page indique sous les cases : Lite 8 pistes et 16 scènes, Intro 16 et 16, Standard et Suite sans limite (tableau d'Ableton). Au-delà, les pistes de notes passent d'abord, les pistes audio prennent les places libres, les autres restent dans le dossier — c'est annoncé |
| [MIDI — tous les DAW] | un fichier `.mid` : tempo, repères de section, une piste par piste du morceau, la batterie sur le canal 10, chaque son du kit sur sa note General MIDI (grosse caisse 36, caisse claire 38…) |
| [DAWproject — Bitwig Studio, Studio One, Cubase] | un projet `.dawproject` : pistes, clips en boucles, arrangement, scènes, repères, pistes audio |
| [Reaper] | un projet `.rpp` : pistes, objets MIDI en boucles, repères, pistes audio |
| [Joindre l'export de pistes du Deluge] | les WAV que la machine a écrits elle-même (SELECT ▸ Export Audio ▸ Export Tracks), dans « Pistes du Deluge » : le rendu le plus fidèle qui soit |
| [Rendre chaque piste sur l'ordinateur] | mode avancé : une piste audio par synthé et par kit, calculée par l'écoute fidèle au Deluge, toutes calées au début du morceau |

[Exporter pour le DAW…] demande un dossier du PC et y écrit « *morceau* — pour le DAW », avec un `LISEZMOI.txt` qui dit comment l'ouvrir dans chaque DAW. [Dans l'explorateur] ouvre ce dossier.

!!! pro Dans Ableton Live
    Ouvrez le set `.als` : les pistes portent les noms et les couleurs du morceau, les scènes ses sections, l'arrangement son déroulé. Les pistes n'ont pas d'instrument : posez-y les vôtres, ou jouez-les sur le Deluge (voir [Jouer ensemble](#daw-ensemble)). Live n'en publie pas le format : l'application ne l'invente pas, elle part des fichiers que votre Live a installés, et chaque set est vérifié en le relisant.

## Depuis le DAW {#daw-depuis}

[Ouvrir un projet…] lit un fichier MIDI (`.mid`), un set Ableton Live (`.als`, de Live 8 à Live 12), un DAWproject ou un projet Reaper (`.rpp`). Le tableau propose ce que devient chaque piste ; changez-le ligne par ligne :

- **Synthé — un rôle** : un synthé au son généré pour ce rôle (basse, lead, nappe…), deviné d'après le nom de la piste, sa tessiture et ses accords ;
- **Kit de batterie** : un kit monté dans votre bibliothèque d'après les notes General MIDI jouées — proposé pour le canal 10, un nom de batterie, ou un jeu de batterie ;
- **Piste MIDI** : une piste du Deluge qui jouera un appareil extérieur sur ce canal ;
- **Laisser de côté**.

Les **sections** du nouveau morceau suivent l'arrangement du projet, coupé à ses repères — ou ses scènes, si vous le choisissez. Une longue section est coupée en tranches de 8 mesures (réglable en mode avancé, avec le style des sons générés) : les clips restent à la taille de la machine, et comme le morceau écrit enchaîne ses sections dans son arrangement, le déroulé ne change pas. Chaque clip est replié sur sa plus courte boucle ; douze sections au plus.

[Écrire le morceau…] demande un nom, montre le plan, puis écrit un morceau **neuf** dans SONGS.

!!! attention Deux notes qui se chevauchent
    La machine ignore, sur une même rangée, une note qui commence avant la fin de la précédente : l'import raccourcit la première plutôt que de perdre la seconde. Une note hors de la boucle d'un clip de Live n'est pas reprise — Live ne la joue pas non plus.

## Jouer ensemble {#daw-ensemble}

Chaque piste du Deluge peut **écouter** un canal MIDI : ce que le DAW y envoie, elle le joue avec son propre son. Choisissez un morceau : le tableau propose un canal par synthé et par kit — le 10 pour la batterie, chaque son du kit sur sa note General MIDI, les mêmes que l'export. Les canaux de MIDI Follow réglés sur votre machine sont évités. Changez un canal dans la liste ; décochée, [Garder les canaux déjà réglés] en donne un libre à chaque piste.

[Écrire la copie…] montre le plan, puis écrit « *morceau* DAW » dans SONGS : le morceau d'origine, octet pour octet, plus ces réglages d'écoute. Chargez-la sur le Deluge.

La liste du bas dit le reste, pas à pas, pour Ableton Live ou un autre DAW : l'horloge — sur le Deluge, SETTINGS ▸ MIDI ▸ Clock ▸ Input pour suivre le DAW, Output pour le mener — puis, dans le DAW, une piste MIDI par piste du tableau, qui sort vers le Deluge sur le canal indiqué.

!!! pro Un set Live déjà réglé
    Exportez ensuite la copie elle-même ([Vers le DAW](#daw-vers), format Ableton Live) : chaque piste dont le son écoute un canal sur le Deluge sort déjà vers lui, sur ce canal — le « MIDI To » de Live est fait. Chargez la copie sur la machine, ouvrez le set : Live la joue. Un son de kit que vous aviez appris vous-même sur une autre note garde sa note, dans la copie comme dans l'export. Vérifié avec Live 12 Lite sous Windows 11 ; ailleurs, si Live ne trouve pas la sortie, choisissez « Deluge » à la main.

!!! attention L'horloge sous Windows 11
    Avec le firmware 1.3, le Deluge y joue les notes du DAW, mais ne suit pas son horloge : le pilote MIDI de Windows l'envoie sous une forme que ce firmware écarte (mesuré le 9 novembre 2026 ; un correctif du firmware a été écrit et vérifié sur la machine). Faites mener le Deluge : SETTINGS ▸ MIDI ▸ Clock ▸ Output sur ON ; dans Live, cochez Sync sur l'entrée du Deluge, puis allumez le bouton **EXT**, en haut à gauche. Live démarre alors avec la touche PLAY du Deluge — tant qu'EXT est allumé, son propre bouton Play ne fait rien.

!!! astuce Aller et retour
    Un clip exporté vers le DAW puis renvoyé sur son canal rejoue les bons sons du kit : les notes sont les mêmes dans les deux sens.

# Brancher le Deluge {#brancher icone=midi}

> Un câble USB, deux réglages sur la machine, et l'application peut jouer sur le Deluge, lire son écran et suivre son tempo.

## Ce qu'il faut {#brancher-prerequis}

- Un câble USB entre le Deluge et l'ordinateur, sous Windows.
- Le **firmware communautaire** : c'est lui qui répond aux messages de l'application (version, écran). Avec la version **1.3** ou plus récente, la carte s'ouvre en plus par le câble.

## Se connecter {#se-connecter}

Branchez le câble : la pastille « Deluge » de la barre du haut passe **à l'or**. Si la case [Se connecter dès que le Deluge apparaît] est cochée — c'est le réglage par défaut —, l'application se connecte d'elle-même et la pastille passe **au vert**. Sinon, un clic sur la pastille or connecte ; [Connecter], dans les réglages, fait de même.

Le Deluge expose plusieurs ports MIDI : l'application envoie notes et contrôleurs par le premier et dialogue en SysEx par le troisième. La machine dit alors sa version, et le temps d'aller-retour est mesuré. Débranché en cours de route, le lien se referme proprement, et la barre d'état l'annonce.

!!! retenir Se connecter ne joue rien
    À la connexion, l'application demande à la machine sa version, mesure le temps d'aller-retour et lui demande si sa carte s'ouvre par USB — des messages de lecture —, et rien d'autre. Aucune note ne part sans que vous la demandiez.

## Deux réglages sur la machine {#reglages-machine}

Le mode **MIDI Follow** du firmware communautaire est éteint sur une machine neuve. Une fois pour toutes, dans le menu des réglages du Deluge ([[SHIFT + SELECT]]) :

1. **MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel A** = le canal de l'application (1 par défaut). Sans ce réglage, la machine ignore ce que l'application lui joue.
2. **MIDI ▸ MIDI-Follow ▸ Feedback ▸ Channel** = A, pour que les réglages du son sélectionné reviennent à l'application.

L'horloge MIDI, elle, sort d'elle-même : **MIDI ▸ Clock ▸ Output** est actif d'usine. Un kit répond à partir de la note 36 (**MIDI ▸ MIDI-Follow ▸ Kit Root Note**). Ces chemins sont les mêmes en firmware 1.2.1 et 1.3.

Avec le firmware 1.3, la machine écrit ces réglages sur sa carte, dans `SETTINGS/MIDIFollow.XML` : l'application les y lit, et la fenêtre [Deluge en direct](#en-direct) les coche dès l'ouverture, sans attendre que la machine les manifeste.

## Vérifier le câble {#verifier}

[Jouer un do] envoie un do central d'une demi-seconde à l'instrument sélectionné : si vous l'entendez, tout est en place. [Tout éteindre] relâche toutes les notes sur tous les canaux — le bouton de secours si un son reste coincé.

## Écouter sur la machine {#ecouter-sur-la-machine}

Cochez [Écouter les presets sur le Deluge plutôt que sur l'ordinateur] : [Écouter], sur les pages Presets et Générateur, fait alors jouer **le moteur de la machine** au lieu du calcul de l'ordinateur ; [Écouter le kit] envoie le motif d'essai au Deluge. Cette écoute ne s'active jamais toute seule : envoyer du son dans une machine branchée sur un ampli ne doit pas être une surprise.

Ce qui part : les réglages du preset **qu'un bouton pilote** — filtres, enveloppes, effets, volumes, une cinquantaine —, puis **la petite phrase que l'ordinateur jouerait**, choisie selon la catégorie du preset : quatre notes graves pour une basse, un accord égrené pour une nappe, une montée pour un lead. Une note toutes les 0,55 seconde, chacune tenue une demi-seconde. Ce qui ne part pas : la forme d'onde des oscillateurs, un échantillon, le mode de l'arpégiateur — aucun contrôleur ne les porte. Vous entendez donc **les oscillateurs de l'instrument sélectionné, réglés comme le preset**. Un preset à l'attaque très lente peut ne presque rien faire entendre en une demi-seconde.

Le Deluge **perd** les contrôleurs qui arrivent pendant qu'il traite les précédents, ou pendant qu'il envoie l'image de son écran. L'application attend donc qu'il ait lu chaque réglage avant d'envoyer le suivant : l'écoute part en une seconde environ. Fenêtre [Deluge en direct](#en-direct) ouverte, la recopie de l'écran se tait le temps de l'envoi, ce qui ajoute jusqu'à deux secondes.

!!! retenir Le réglage Takeover de la machine
    [[SHIFT + SELECT]] ▸ MIDI ▸ **Takeover** dit ce que le Deluge fait d'une valeur reçue. En **Jump** (réglage d'usine), il la prend. En **Pickup** ou **Scale**, il l'ignore tant qu'elle n'a pas « rattrapé » la position du bouton. L'application fait rattraper chaque bouton : quand le retour MIDI Follow lui a dit où il est, elle part de cette position ; sinon, machine à l'arrêt, elle le fait passer un instant par ses deux extrêmes. Machine en lecture et position inconnue, la valeur part seule — en Pickup ou en Scale, elle est alors ignorée. Le mode **Relative**, fait pour les encodeurs sans fin, n'est pas pris en charge.

!!! attention Le Deluge joue l'instrument sélectionné sur lui
    Aucun message MIDI ne permet de lui dire « charge ce preset » : c'est une limite de la machine. Les réglages du preset écouté partent en contrôleurs MIDI Follow juste avant la note, et s'appliquent **à l'instrument sélectionné sur le Deluge**. Son son change donc jusqu'à ce que vous le rechargiez — rien n'est enregistré sur la carte tant que vous ne sauvegardez pas sur la machine. Pour écouter sans risque, chargez d'abord un morceau sans importance.

## Le tempo du Deluge {#tempo}

Quand la machine joue, son horloge MIDI donne son tempo. Avec la case [Les outils suivent le tempo du Deluge] (cochée par défaut), le tempo de l'atelier et celui de la calculatrice du mémo le prennent dès que son arrondi change ; une page ouverte pendant que la machine joue le prend une fois, à sa première visite — ensuite, c'est vous qui décidez.

## La table des contrôleurs {#midi-follow}

Les contrôleurs que le mode MIDI Follow comprend sont lus sur votre carte, dans `SETTINGS/MIDIFollow.XML` avec le firmware 1.3 — à la racine de la carte avec les firmwares plus anciens. Sans ce fichier, ce sont les assignations d'usine : 52 paramètres pilotables. Le fichier du firmware 1.3 en déclare davantage — 79 sur la machine qui a servi à vérifier ce manuel, les réglages d'arpège compris. La section Deluge branché des réglages dit laquelle des deux tables est en usage, et combien de paramètres sont pilotables.

# La carte reste dans le Deluge {#carte-dans-le-deluge icone=refresh}

> Avec le firmware 1.3, la carte ne quitte plus la machine : l'application travaille sur une copie tenue à son image, par le câble USB.

[[figure flux | Le Deluge, la copie de travail et la sauvegarde. | LE DELUGE ; sa carte SD reste dedans ; câble USB, firmware 1.3 ; COPIE DE TRAVAIL ; sur le PC, tenue à l'image de la carte ; à la connexion, après chaque écriture, au retour dans la fenêtre — jamais pendant que la machine joue ; NOCTILUCA ; SAUVEGARDE ; votre copie complète de la carte, lue et jamais écrite par le travail courant ; mise à jour sur commande, rien n'y est supprimé]]

## Pourquoi une copie de travail {#pourquoi-copie}

Lire des milliers de fichiers par le câble USB prendrait des heures : il lit environ 170 Ko par seconde, et en écrit 60. Parcourir leur liste, en revanche, ne prend que quelques secondes — 3,4 s pour près de 3 000 fichiers, mesurées sur une vraie carte. L'application garde donc sur l'ordinateur une **copie de travail** de la carte, et la tient à son image en n'échangeant **que ce qui a changé** : ce que le Deluge a enregistré **descend**, ce que l'application a créé ou modifié **monte**.

## Créer la copie de travail {#creer-copie}

Une fois, Deluge branché : Réglages ▸ Carte du Deluge ▸ [Créer la copie de travail]. Le **plan** s'affiche d'abord : combien de fichiers seront **repris de votre sauvegarde** (une copie locale, rapide), combien viendront **par le câble**, et en combien de temps. Un fichier de votre sauvegarde identique à celui de la carte n'a pas besoin de traverser le câble.

La copie devient alors la carte de l'application, et l'analyse part. L'écran de la barre du haut affiche « CARTE DU DELUGE · COPIE DE TRAVAIL ».

!!! retenir Ce que la création écrit sur la carte
    Rien, sauf la date des fichiers que le Deluge a enregistrés : la machine n'a pas d'horloge et date tout de zéro. Cette date permet ensuite de voir ce qu'il réécrira. Votre sauvegarde, elle, n'est que lue.

## Quand la synchronisation a lieu {#quand-synchroniser}

Avec la case [Synchroniser d'office quand le Deluge est branché], l'application échange d'elle-même :

- **à la connexion** du Deluge ;
- **après chaque écriture** de l'application — deux secondes après la dernière. Seuls les dossiers que l'application a touchés sont relus sur la carte : quelques centièmes de seconde, au lieu des trois secondes et demie d'un parcours complet. Ce que vous avez enregistré sur la machine descend, lui, à la connexion, au retour dans la fenêtre ou sur demande ;
- **au retour dans la fenêtre**, au plus toutes les trente secondes, pour recevoir ce que vous avez enregistré sur la machine ;
- et **jamais pendant que la machine joue** : sa carte sert à jouer. Un transfert en cours s'arrête entre deux blocs, et reprend à l'arrêt.

À tout moment : [Synchroniser] sur l'accueil ou à l'étape Sortir de l'atelier, [Synchroniser maintenant] dans les réglages, ou Outils ▸ Synchroniser avec le Deluge [[Ctrl+Maj+D]]. L'écran dit ce qui attend : « COPIE DE TRAVAIL · 3 À ENVOYER », ou « SYNCHRONISATION… ».

## Les règles des échanges {#regles-echanges}

| Situation | Ce qui se passe |
|---|---|
| un fichier changé sur le Deluge | il descend dans la copie de travail |
| un fichier créé ou modifié dans l'application | il monte sur la carte |
| un fichier changé **des deux côtés** | les deux versions sont gardées : celle du Deluge garde le nom, celle du PC devient « … (PC) » |
| un fichier supprimé dans l'application | il ne disparaît de la carte **qu'avec votre accord** : [Suppressions à confirmer…] |
| un fichier supprimé sur le Deluge | la version de la copie part dans son historique, jamais à la poubelle |
| le Deluge débranché pendant un transfert | l'échange reprend à la prochaine connexion |

Chaque échange s'écrit au journal de l'application, fichier par fichier.

## La sauvegarde de la carte {#sauvegarde-carte}

Réglages ▸ Carte du Deluge ▸ [Choisir la sauvegarde…] désigne le dossier qui garde votre **copie complète de la carte**. L'application le **lit** — pour créer la copie de travail sans tout faire passer par le câble — mais **n'y écrit jamais** au fil du travail. Ouvert comme carte, il s'ouvre **en lecture seule** : l'écran affiche « SAUVEGARDE · LECTURE SEULE ».

[Mettre à jour la sauvegarde] y fait entrer ce que la carte a de nouveau : le plan annonce les fichiers ajoutés, les fichiers remplacés — **l'ancienne version gardée à côté** — et ceux que la carte n'a plus, qui sont **gardés**. Rien n'y est jamais supprimé. Quand la sauvegarde a du retard sur la carte, « À faire maintenant » le propose.

## Avec un firmware plus ancien {#ancien-firmware}

Avec le firmware 1.2.1, la carte ne s'ouvre pas par le câble. Glissez-la dans un lecteur de l'ordinateur et indiquez-la dans Réglages ▸ Autre emplacement de carte : l'application y travaille directement. Le lien MIDI — écoute sur la machine, écran, tempo — fonctionne quand même.

## Mettre le firmware à jour {#firmware}

Outils ▸ [Firmware du Deluge…] dit quelle version tourne sur la machine (Deluge branché) et quel `.bin` est à la racine de la carte. [Chercher la dernière version] lit la liste des versions publiées sur GitHub : c'est la seule requête, et elle ne part que sur ce clic. Seules les versions **stables** sont proposées, jamais les bêtas.

Si la version publiée est plus récente, [Préparer la carte…] la télécharge, en sort le seul `.bin` qu'elle contient — les fichiers parasites des archives faites sur Mac sont écartés —, vérifie sa taille, montre le plan, puis, avec votre accord, pose le `.bin` à la racine et range l'ancien dans `_BACKUP/firmware-…`, qui ne part jamais vers la machine. **Rien n'est flashé** : il reste trois gestes, que le dialogue rappelle.

1. Avec la copie de travail, synchronisez : le nouveau `.bin` part vers la carte, une demi-minute par le câble. Le retrait de l'ancien attend votre accord dans Réglages ▸ Carte du Deluge ▸ [Suppressions à confirmer…] : acceptez-le, le Deluge refuse de s'installer avec deux `.bin` à la racine. Avec une carte dans un lecteur, éjectez-la proprement et remettez-la dans le Deluge.
2. Deluge éteint, maintenez SHIFT et allumez-le : il s'installe, en une minute au plus.
3. Vérifiez : SHIFT et un appui sur SELECT, puis « Firmware Version ».

!!! attention Un Deluge à afficheur 7 segments
    Le guide de mise à jour du firmware prévient qu'un `.bin` vide, ou de 3,5 Mo et plus, peut rendre inutilisable un Deluge 7 segments au vieux chargeur de démarrage. L'application refuse tout `.bin` hors des tailles sûres ; lisez tout de même le guide, dont le dialogue donne le lien, avant d'installer.

# Échanger des fichiers {#echanges icone=import}

> Poser sur la carte des sons et des presets venus du PC, et en sortir ce que le Deluge a enregistré.

## Envoyer au Deluge {#envoyer}

La carte restant dans la machine, l'Explorateur ne l'atteint plus : c'est l'application qui y pose vos fichiers. Quatre chemins, un seul parcours :

- **glissez des fichiers ou un dossier n'importe où sur la fenêtre** — un pack téléchargé, un bounce de votre logiciel de musique. Un voile vert annonce « DÉPOSEZ POUR ENVOYER AU DELUGE » et où partira l'envoi ;
- Fichier ▸ Envoyer des fichiers au Deluge… [[Ctrl+I]] ;
- Fichier ▸ Envoyer un dossier au Deluge… [[Ctrl+Maj+I]] ;
- [Envoyer au Deluge…] sur la page Échantillons, qui envoie dans le dossier choisi dans son arbre, ou [Envoyer des fichiers…] sur l'accueil.

## Le plan avant l'envoi {#plan-envoi}

Avant toute copie, le **plan** s'affiche : où va chaque fichier, ce qui est déjà sur la carte, ce que le Deluge refuserait, et **combien de temps le câble y mettra** — environ 60 Ko/s : un pack de 18 Mo prend cinq minutes, un de 271 Mo près d'une heure vingt. Au-delà d'une demi-heure, le plan conseille de n'envoyer qu'une partie. Une liste règle le dossier de `SAMPLES` où vont les sons hors d'un pack. [Envoyer] lance la copie ; [Annuler] ne copie rien.

Les règles :

- un pack qui a **la forme d'une carte** (`SAMPLES`, `SYNTHS`…) garde ses chemins, que ses presets citent ;
- **rien ne se pose à la racine** d'un dossier de la carte : ce qui y tomberait va dans un dossier au nom du pack (`SYNTHS/TJontheRoad Delugetions Free Pack/…`), et les presets du pack suivent leurs sons ;
- **rien d'existant n'est remplacé** : un fichier identique est laissé — même rangé ailleurs sur la carte, où le plan dit qu'il est déjà ; un homonyme différent fait numéroter le nouveau (« Kick 2.wav ») ;
- les noms deviennent **transmissibles** : sans accents ni caractères interdits (« Été » devient « Ete »), et les presets du pack suivent ;
- un fichier que le Deluge refuserait — un WAV à en-tête étendu, comme en écrivent beaucoup de logiciels — est **converti sans perte audible** ;
- un **MP3, un FLAC ou un Ogg Vorbis**, que la machine ne lit pas, arrive sur la carte **en WAV** (« Kick.flac » devient « Kick.wav »), à sa fréquence et à ses canaux d'origine ; un FLAC 24 bits reste en 24 bits, à l'échantillon près. Le plan compte la taille du WAV, bien plus lourd qu'un MP3, dans le temps du câble ;
- ce qui n'est pas pour le Deluge — un M4A, un Opus, un fichier à quatre canaux, de la documentation — reste sur le PC, et le plan dit pourquoi.

Les fichiers partent ensuite en arrière-plan sur le Deluge, ou à sa prochaine connexion. La sauvegarde ouverte en lecture seule refuse les envois : « Rien n'est écrit ici ».

!!! attention Le Deluge ne doit pas jouer pendant l'envoi
    Pendant que la machine joue, rien ne passe : le transfert s'arrête entre deux blocs, et reprend à l'arrêt.

## Du Deluge vers le PC {#vers-le-pc}

- Le panneau **Le Deluge et le PC** de l'accueil liste ce qui est arrivé de la machine ; un clic ouvre chaque fichier sur sa page.
- Sur la page Échantillons, **glissez un son** vers l'Explorateur ou votre logiciel de musique : il en reçoit une copie, tel qu'il est dans la copie de travail. Un enregistrement fait sur le Deluge se retravaille ainsi sur le PC.
- Les exports — [Morceau en MIDI], [Rassembler…], [Motif en MIDI] — écrivent sur l'ordinateur, à l'endroit choisi.

# Deluge en direct {#en-direct icone=wave}

> Une fenêtre à garder à côté de l'application : l'écran de la machine, son tempo, les notes de ses pistes MIDI, et le son sélectionné.

Elle s'ouvre par Outils ▸ Deluge en direct [[Ctrl+D]], par [Deluge en direct…] dans les réglages ou à l'étape Sortir de l'atelier, ou d'un clic sur la pastille verte. Elle ne fait que **lire** : rien n'est écrit sur la machine.

## Ses quatre panneaux {#panneaux-direct}

| Panneau | Ce qu'il montre |
|---|---|
| Écran de la machine | l'écran OLED du Deluge, recopié au moment où il change |
| Tempo et notes | le tempo lu dans l'horloge, « En lecture » ou « À l'arrêt », les notes tenues sur une **piste MIDI** du Deluge et l'accord qu'elles forment. Un synthé ou un kit joué sur les pads n'envoie pas ses notes : « Aucune note reçue » ne signale pas une panne |
| Son sélectionné sur la machine | les réglages que le retour MIDI Follow renvoie quand vous changez d'instrument ou tournez un bouton |
| Réglages à faire sur le Deluge | la liste des réglages nécessaires, cochés à mesure que la liaison les constate |

## Ses boutons {#boutons-direct}

- [Recopier l'écran] démarre ou arrête la recopie. Elle part d'elle-même à l'ouverture. Arrêtée, la fenêtre l'écrit en clair : elle ne montre jamais une image figée qu'on prendrait pour la machine.
- [Faire signe] affiche « HELLO SYSEX » un instant sur le Deluge : de quoi vérifier qu'on parle bien à lui.
- [Vérifier] redemande sa version à la machine et mesure l'aller-retour.
- [Tout éteindre] relâche toutes les notes.
- [Connecter] ou [Déconnecter], et [Réglages MIDI…], qui mène à la section Deluge branché des réglages.

Fermer la fenêtre arrête la recopie de l'écran.

!!! attention L'économiseur d'écran du firmware 1.3
    Au repos, le Deluge en 1.3 remplace son écran par une animation — des traits qui tombent en diagonale (mode « Deluge »), un champ d'étoiles, ou le noir. La recopie montre fidèlement cette animation, et le message de [Faire signe] reste caché dessous. Seul un geste sur la machine — un bouton, un encodeur — la réveille ; ni le MIDI ni l'application ne le peuvent. Son mode et son délai se règlent dans **Settings ▸ Defaults ▸ Screensaver**.

# Écrire des morceaux pour le Deluge {#morceaux-pour-le-deluge icone=song}

> L'atelier écrit les morceaux du Deluge : un fichier neuf dans SONGS, que la machine charge comme les autres. Les autres pages y mènent.

## Les boutons qui écrivent un morceau {#boutons-morceau}

| Où | Bouton | Ce que contient le morceau |
|---|---|---|
| Atelier ▸ Sortir | [Écrire le morceau] | un morceau composé : une section du Deluge par section, leurs clips, leurs répétitions et l'arrangement complet |
| Atelier ▸ Sortir, pour un morceau ouvert depuis la carte | [Écrire le morceau] | une nouvelle version : votre morceau octet pour octet, plus vos retouches et vos ajouts — ou, quand cela ne suffit pas, le morceau rebâti depuis le projet |
| Échantillons ▸ Découper… | [Écrire en morceau] | le kit des tranches, et un clip qui rejoue la boucle |

Un son du générateur, un preset ou un kit de la carte passent par l'atelier : [Essayer dans l'atelier] et [Utiliser dans l'atelier] les donnent au morceau en cours, qui les écrit avec lui (voir [Des sons venus d'autres pages](#atelier-venus)).

## Le parcours {#parcours-morceau}

1. L'application construit le morceau ; une erreur d'usage — rien à écrire, pas de carte — s'annonce avant toute question.
2. Elle demande son **nom**, assaini pour la carte ; la nouvelle version d'un morceau de la carte garde le sien, numéroté comme le fait la machine.
3. Elle montre le **plan** : le fichier, les instruments, les clips, les échantillons absents de la carte.
4. Elle écrit, puis indexe le nouveau morceau : il apparaît aussitôt sur la page Morceaux.
5. Sur la copie de travail, le Deluge branché le reçoit **de lui-même** : deux secondes après l'écriture, la synchronisation relit les seuls dossiers touchés — quelques centièmes de seconde —, puis envoie le fichier à environ 60 Ko/s : une demi-seconde pour un morceau de 33 Ko, trois pour une esquisse de 165 Ko. Il se charge ensuite sur la machine comme tout autre morceau.

**Aucun fichier existant n'est remplacé** : un nom déjà pris est numéroté.

## Jouer un morceau à sections {#jouer-esquisse}

Un morceau à sections se joue de deux façons sur la machine. **PLAY** fait tourner la première section en boucle ; lancez la suivante, et la suite s'enchaîne jusqu'à la fin. La vue **arrangement** (touche SONG) joue le morceau entier d'un trait. Les parties qui se répètent tiennent dans des clips courts — quatre mesures d'accords, une mesure de batterie —, comme on les construit sur la machine.

!!! retenir Éprouvé sur la machine
    Le 22 octobre 2026, trois morceaux écrits par l'application — une progression avec sa batterie, une esquisse à six sections, un motif sur le kit TR-808 — ont été envoyés par le câble, chargés et joués sur un Deluge en firmware 1.3. Le format écrit est celui du firmware communautaire 1.2.1, que la 1.3 lit aussi, et les conversions des presets anciens ont été comparées aux morceaux enregistrés sur la machine. Chaque morceau est un fichier neuf : il ne touche à rien de ce que la carte contient déjà.

@partie espace-reglages Settings | Les réglages | La carte, le Deluge branché, l'écoute, l'apparence

# Réglages {#reglages page=Settings}

> L'emplacement de la carte, le Deluge branché, l'écoute, l'analyse, la sûreté des écritures, le niveau de l'interface et l'apparence.

C'est la seule page qui fonctionne sans carte : c'est elle qui en désigne une. [Détecter les cartes], dans l'en-tête, cherche une carte Deluge sur les lecteurs branchés. Les sections, de haut en bas :

## Carte du Deluge {#reglages-carte-deluge}

L'état du lien — le Deluge ouvre-t-il sa carte par USB ? existe-t-il une copie de travail, et où ? — et ses commandes : [Créer la copie de travail], qui devient [Synchroniser maintenant] une fois la copie créée ; [Suppressions à confirmer…], quand des fichiers supprimés dans l'application existent encore sur la carte ; la case [Synchroniser d'office quand le Deluge est branché] (cochée par défaut) ; [Choisir la sauvegarde…] et [Mettre à jour la sauvegarde]. Tout est expliqué au chapitre [La carte reste dans le Deluge](#carte-dans-le-deluge).

## Autre emplacement de carte {#reglages-autre}

Pour une carte glissée dans un lecteur du PC, ou un dossier : le champ du chemin, vérifié au fil de la frappe, [Parcourir…], [Utiliser cette carte], les cartes détectées et les **chemins récents**. Voir [Désigner la carte](#designer).

## Deluge branché {#reglages-deluge}

L'état de la liaison MIDI et ce que la machine a dit d'elle (firmware, temps d'aller-retour) ; en mode avancé, la **Sortie MIDI**, l'**Entrée MIDI** — « Chercher le Deluge tout seul » convient presque toujours — et le **Canal** (1 par défaut) ; trois cases : [Se connecter dès que le Deluge apparaît] (cochée), [Écouter les presets sur le Deluge plutôt que sur l'ordinateur] (décochée) et [Les outils suivent le tempo du Deluge] (cochée) ; les boutons [Connecter], [Jouer un do], [Tout éteindre] et [Deluge en direct…] ; enfin les réglages à faire **sur la machine**. Voir [Brancher le Deluge](#brancher).

## Écoute {#reglages-ecoute}

La **Sortie audio** des écoutes (le périphérique par défaut, ou un autre), le moteur audio utilisé, le **Volume d'aperçu** — sans effet sur le Deluge —, et la case [Écouter automatiquement l'échantillon sélectionné] (cochée).

## Analyse de la carte {#reglages-analyse}

En mode avancé, les cases [Calculer les empreintes (détection des doublons)], [Analyse acoustique (tempo, tonalité, niveaux)] et [Mettre l'index à jour au démarrage], les boutons [Réinitialiser l'index] et [Tout réanalyser], et l'état de l'index : combien d'échantillons, presets, kits et morceaux, sa taille, la date de la dernière analyse. Voir [L'analyse et l'index](#analyse).

## Sûreté des écritures {#reglages-surete}

Deux garde-fous, cochés par défaut — **laissez-les** :

- [Demander confirmation avant toute écriture] : aucune écriture sur la carte sans une question préalable ;
- [Créer une copie .bak avant de réécrire un XML] : chaque preset ou kit réécrit laisse une copie datée à côté de lui. Un [lot de volume](#volume-par-lots) fait autrement — il peut toucher des centaines de fichiers : il garde chaque original hors de la carte, dans le dossier de l'application, que cette case soit cochée ou non.

Dessous, le **dossier des sauvegardes** faites depuis la page Santé ; vide, elles vont dans le dossier de configuration de l'application.

## Niveau de l'interface {#reglages-niveau}

[Simple] ou [Avancé] : le même choix que l'interrupteur de la barre d'état, et que [[Ctrl+E]] (voir [Simple ou avancé](#niveau)).

## Apparence et À propos {#reglages-apparence}

**Apparence** : six couleurs pour la façade — or, cyan, menthe, ambre, magenta, indigo. Elle teinte la barre du haut, les menus et les fenêtres ouvertes hors des pages ; chaque page garde sa propre couleur. **À propos** : la version, et le **dossier de configuration**, que [Ouvrir] montre dans l'Explorateur. La case [Vérifier une fois par jour s'il existe une nouvelle version], **décochée** au départ, lit au démarrage, une fois par jour au plus, le numéro de la dernière version publiée sur GitHub, et vous prévient si elle est plus récente ; rien d'autre ne part sur le réseau. Aide ▸ [Rechercher une nouvelle version] fait la même chose sur-le-champ.

## Mettre Noctiluca à jour {#mise-a-jour}

Quand une version plus récente est publiée, Noctiluca le dit — à la vérification du jour si la case est cochée, ou par Aide ▸ [Rechercher une nouvelle version] — et propose [Télécharger et installer], [Voir les nouveautés] (sa page sur GitHub) ou [Plus tard].

[Télécharger et installer] télécharge le fichier de votre système, avec une barre et un bouton [Annuler], puis le **vérifie** : sa taille, et son empreinte SHA-256, celle que GitHub publie pour chaque fichier d'une version. Un fichier qui ne correspond pas est effacé, et rien ne s'installe. Vérifiée, la version attend que vous fermiez Noctiluca : [Installer maintenant] le ferme tout de suite, [À la fermeture] vous laisse finir. Noctiluca se ferme comme à l'ordinaire — votre morceau de l'atelier est gardé —, s'installe, puis se rouvre.

- **Windows** : l'installateur passe sans ses pages ; Windows demande l'autorisation d'installer. Le raccourci du Bureau reste comme vous l'aviez laissé.
- **macOS** : la nouvelle application prend la place de l'ancienne, là où vous l'aviez rangée ; l'ancienne n'est effacée qu'une fois la nouvelle en place.
- **Linux** : l'AppImage est remplacée par la nouvelle, au même endroit et sous le même nom.

Lancée depuis l'archive Linux, depuis ses sources, ou d'un endroit qu'elle ne peut pas réécrire (une application macOS restée dans Téléchargements, que le système déplace en lecture seule), Noctiluca propose seulement [Ouvrir la page] : installez la version à la main, comme la première fois.

!!! retenir La première mise à jour automatique
    Elle arrive avec la 1.1.0 : passer de la 1.0.3 à la 1.1.0 se fait encore à la main. Les suivantes s'installent d'elles-mêmes.

@partie reference PAD_PINK | Référence | Les garde-fous, les raccourcis, les pannes courantes et le vocabulaire

# La règle de non-destruction {#non-destruction icone=check}

> L'application est construite autour d'un principe : elle ne modifie rien sans qu'on le lui demande explicitement.

[[figure plan | Les quatre temps de toute écriture sur la carte. | Vous demandez ; un clic sur un bouton qui écrit ; Le plan ; chaque fichier, chaque opération, avant tout ; Votre accord ; rien ne part sans lui ; L'écriture ; avec une copie .bak de tout XML réécrit]]

## Les garde-fous {#garde-fous}

- **Tout est simulé d'abord.** Rangement, réparation, suppression, traitement, envoi : le plan s'affiche opération par opération, et rien n'est touché avant un clic de confirmation. Un plan qui supprime ou qui change la longueur de fichiers le signale en rouge.
- **Chaque XML réécrit laisse un `.bak` daté** à côté de lui (Réglages ▸ Sûreté des écritures) ; un lot de volume garde ses originaux hors de la carte, et sait les remettre.
- **Un doublon n'est supprimé que s'il est identique octet par octet**, jamais sur la foi d'une empreinte partielle.
- **Les morceaux ne sont jamais réécrits.** L'application en crée de nouveaux ; elle ne modifie pas les vôtres. L'atelier écrit toujours une nouvelle version, à côté de l'ancienne.
- **Le dialecte d'origine est conservé** : un fichier d'un ancien firmware est réécrit dans son format, et le Deluge continue de le lire.
- **Rien ne se perd** : l'archivage déplace dans `_UNUSED`, les traitements audio gardent les originaux dans `_BACKUP`, la restauration garde les versions remplacées, la synchronisation range dans l'historique ce qu'elle retire.
- **La sauvegarde de la carte n'est que lue**, et ne reçoit jamais de suppression.

## Ce qui écrit sur la carte {#ce-qui-ecrit}

Voici réunies toutes les commandes qui écrivent sur la carte. Chacune montre son plan ou pose une question avant d'écrire — seul [Enregistrer dans KITS] écrit d'emblée quand le nom choisi est libre, puisqu'il ne remplace rien :

| Page | Commandes |
|---|---|
| Échantillons | [Traiter…], [Annuler un traitement…], [Écrire le kit], [Exporter en fichiers…], [Écrire en morceau], [Envoyer au Deluge…], [Créer un instrument…], [Table d'onde…], [Sur un pad du Deluge] |
| Presets | [Dupliquer], [Volume par lots…] |
| Kits | [Volume par lots…] |
| Morceaux | [Volume par lots…] — en place, les seuls volumes de piste |
| Générateur | [Enregistrer dans SYNTHS], [Générer un lot dans un dossier…], [Enregistrer dans KITS] |
| Atelier | [Écrire le morceau] |
| Santé | [Corriger automatiquement], [Supprimer les doublons], [Relier automatiquement], [Archiver dans _UNUSED], [Restaurer] |
| Réglages | [Créer la copie de travail], [Synchroniser maintenant], [Suppressions à confirmer…], [Mettre à jour la sauvegarde] — cette dernière écrit dans votre sauvegarde |
| Outils | [Firmware du Deluge…], qui pose un `.bin` à la racine |

Les pages Morceaux et Mémo, elles, n'écrivent jamais sur la carte ; [Essayer dans l'atelier] et [Utiliser dans l'atelier] non plus.

# Raccourcis clavier {#raccourcis icone=list}

> Les combinaisons de la fenêtre principale et de ce manuel.

| Raccourci | Action |
|---|---|
| [[Ctrl+1]] à [[Ctrl+5]] | aller à un espace, dans l'ordre de la colonne : [[Ctrl+1]] l'accueil, [[Ctrl+2]] l'atelier, [[Ctrl+3]] les sons, [[Ctrl+4]] le Deluge, [[Ctrl+5]] les réglages |
| [[Alt+1]] à [[Alt+4]] | aller à un onglet de l'espace affiché, dans l'ordre de ses onglets |
| [[Ctrl+M]] | le hub MIDI |
| [[Ctrl+N]] | un nouveau morceau, dans l'atelier |
| [[Ctrl+E]] | le mode avancé, ou le retour au niveau simple |
| [[Ctrl+R]] | analyser la carte |
| [[Ctrl+F]] | le champ de recherche de la page affichée — ou, sans lui, celui de la dernière liste de sons |
| [[F10]] | le menu de l'application |
| [[Ctrl+O]] | choisir la carte |
| [[Ctrl+G]] | le générateur |
| [[Ctrl+,]] | les réglages |
| [[Ctrl+I]] | envoyer des fichiers au Deluge |
| [[Ctrl+Maj+I]] | envoyer un dossier au Deluge |
| [[Ctrl+D]] | Deluge en direct |
| [[Ctrl+Maj+D]] | synchroniser avec le Deluge |
| [[Ctrl+Z]], [[Ctrl+Y]] | dans l'atelier, défaire le dernier geste, puis le refaire |
| [[F11]] | dans l'atelier, le clip en grand, dans l'éditeur de clip |
| [[Espace]] | écouter, ou arrêter l'écoute |
| [[F1]] | ce manuel, au chapitre de la page affichée |
| [[Ctrl+Q]] | quitter |

Dans la fenêtre du manuel :

| Raccourci | Action |
|---|---|
| [[Ctrl+F]] | chercher dans le manuel |
| [[Entrée]] ou [[F3]] | occurrence suivante |
| [[Maj+F3]] | occurrence précédente |
| [[Échap]] | vider la recherche, puis fermer le manuel |

Aide ▸ Raccourcis clavier rappelle la première liste dans une petite fenêtre.

# Questions et dépannage {#depannage icone=warning}

> Les situations courantes, et ce qu'il faut faire.

## Les pages sont vides {#pages-vides}

Aucune carte n'est indiquée, ou elle n'a pas encore été lue. Indiquez-la ([Désigner la carte](#designer)), puis [Analyser la carte], sur l'accueil. L'écran de la barre du haut dit ce qu'il en est : « AUCUNE CARTE », ou « CARTE · pas encore analysée ».

## « Ce dossier ne contient pas d'arborescence Deluge » {#pas-une-carte}

Vous avez désigné un dossier qui ne contient pas au moins deux des dossiers `SONGS`, `SYNTHS`, `KITS`, `SAMPLES`. Remontez d'un niveau : il faut la **racine** de la carte, pas l'un de ses dossiers.

## Je n'entends rien {#pas-de-son}

- La barre d'état affiche-t-elle « ● lecture muette » ? L'application n'a trouvé aucune sortie audio : l'accueil et Réglages ▸ Écoute disent pourquoi, et quoi faire.
- **Sous Linux**, l'AppImage a besoin du paquet système `libportaudio2` (`sudo apt install libportaudio2`, puis relancez l'application).
- Depuis les sources : le paquet Python **sounddevice** est-il installé ? Sans lui, les écoutes sur l'ordinateur sont muettes.
- Vérifiez la **Sortie audio** et le **Volume d'aperçu** dans Réglages ▸ Écoute.
- Si « Écouter les presets sur le Deluge » est cochée, le son sort **de la machine** : vérifiez ses réglages MIDI Follow et son volume.

## Un bouton reste gris {#bouton-gris}

Il attend une sélection : un son, un preset, une rangée. Son infobulle dit ce qu'il fera. [Découper…] et [Sons proches] veulent un seul son ; [Analyser la carte] veut une carte.

## Un bouton du manuel n'est pas à l'écran {#bouton-absent}

Il est sans doute du mode avancé : l'interrupteur Simple / Avancé de la barre d'état, ou [[Ctrl+E]], le montre. Ce manuel signale les commandes de ce mode (voir [Simple ou avancé](#niveau)).

## La pastille « Deluge » reste grise {#pastille-grise}

L'ordinateur ne voit pas la machine. Vérifiez le câble — certains câbles USB ne transportent que le courant —, que le Deluge est allumé, et qu'aucun autre logiciel n'occupe ses ports MIDI. Hors de Windows, le lien MIDI n'est pas disponible.

## Le Deluge ignore ce que l'application joue {#deluge-ignore}

Le réglage **MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel A** de la machine doit valoir le canal de l'application (1 par défaut, Réglages ▸ Deluge branché). Rappel : la machine joue **l'instrument sélectionné sur elle**. [Jouer un do] permet de vérifier.

## Mon clavier ne joue pas le Deluge {#clavier-muet}

Dans l'ordre, sur la page [Hub MIDI](#hub) :

1. Le bouton [Hub en marche] est-il allumé ? À l'arrêt, rien ne passe.
1. Le pad au croisement du clavier et du Deluge est-il plein ? En pointillés, il attend : son infobulle dit quoi — le Deluge non connecté, ou une cible sans canal.
1. La diode du clavier brille-t-elle quand vous jouez ? Sinon l'ordinateur ne reçoit rien : vérifiez le câble, et qu'aucun autre logiciel ne retient le port.
1. Sur le Deluge, **MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel A** est-il réglé ? Et êtes-vous dans un clip de synthé ou de kit ? En vue morceau, la machine joue l'instrument du dernier clip ouvert.

## L'écoute sur le Deluge ne change pas le son {#ecoute-sans-effet}

- Le Deluge applique les réglages à **l'instrument sélectionné sur lui** : est-ce bien celui que vous écoutez ? En vue morceau, c'est le dernier clip ouvert.
- [[SHIFT + SELECT]] ▸ MIDI ▸ **Takeover** est sur **Relative** : l'application ne sait pas lui parler ainsi. Choisissez Jump, Pickup ou Scale.
- La machine joue, le retour MIDI Follow est éteint, et Takeover est sur Pickup ou Scale : les valeurs sont ignorées. Arrêtez la lecture, ou allumez le retour (MIDI-Follow ▸ Feedback ▸ Channel = A).

Pour voir ce que la machine applique, allumez **MIDI-Follow ▸ Display Param** : le nom et la valeur de chaque réglage reçu s'affichent sur son écran. Voir [Écouter sur la machine](#ecouter-sur-la-machine).

## L'écran recopié montre des traits qui tombent {#economiseur}

C'est l'économiseur d'écran du firmware 1.3 : la machine est au repos, et la recopie montre exactement ce qu'elle affiche. Touchez un bouton ou un encodeur du Deluge pour le réveiller ; Settings ▸ Defaults ▸ Screensaver en règle le mode et le délai.

## « Pas de réponse SysEx » {#pas-de-sysex}

Le Deluge n'a pas répondu aux questions de l'application : il a le firmware officiel, ou un autre logiciel occupe son port SysEx. Les notes passent quand même ; la version, l'écran et la carte par USB demandent le firmware communautaire.

## « Sons proches » refuse de chercher {#sons-proches-refuse}

Le son choisi n'a pas de mesures acoustiques. Cochez « Analyse acoustique » dans Réglages ▸ Analyse de la carte, puis relancez l'analyse. Il en va de même pour la tonalité des sons et la recherche par tonalité.

## Le Deluge joue, et rien ne se synchronise {#sync-attend}

C'est voulu : la carte sert à jouer, et l'application attend l'arrêt de la lecture pour échanger. La barre d'état l'annonce.

## La carte n'est pas à jour dans l'application {#index-ancien}

Des fichiers ont été copiés sur la carte en dehors de l'application. [Analyser la carte] relit ce qui a changé. Si l'index semble vraiment incohérent, [Réinitialiser l'index] le reconstruit, sans toucher à la carte ni à vos notes.

## Où trouver le journal ? {#journal}

Dans le dossier de configuration, fichier `app.log` : Réglages ▸ À propos ▸ [Ouvrir]. Une erreur imprévue s'affiche dans une boîte, et sa trace complète s'y écrit. Le journal reste en français, quelle que soit la langue : il sert au diagnostic.

## Signaler un problème {#signaler}

Aide ▸ [Signaler un problème…] rassemble ce qui aide à comprendre — la version, le système, la fin du journal — dans un texte que vous **relisez et modifiez** : le chemin de votre dossier personnel y est remplacé par `~`. [Copier le rapport] le met dans le presse-papiers ; [Ouvrir la page des problèmes] le copie aussi, puis ouvre la page « New issue » du dépôt sur GitHub, où vous le collez. L'application n'envoie rien elle-même.

Quand une erreur imprévue ouvre la fenêtre « Erreur inattendue », son bouton [Signaler ce problème…] ouvre le même rapport, avec le détail de l'erreur déjà dedans : c'est le moment où il est le plus utile.

## L'application s'est fermée pendant un travail {#fermeture}

Rien d'écrit à moitié ne reste sur la carte : une sauvegarde interrompue est supprimée pour ne pas passer pour complète, une synchronisation reprend à la prochaine connexion, et un traitement d'échantillons garde ses originaux dans `_BACKUP`.

# Glossaire {#glossaire icone=tag}

> Les mots de l'application et du Deluge, en une phrase chacun.

| Terme | Définition |
|---|---|
| Analyse | la lecture de la carte qui remplit l'index ; elle ne modifie rien |
| Analyse acoustique | les mesures faites sur chaque son : tempo, tonalité, niveaux, timbre |
| Arrangement | la vue du Deluge où le morceau se déroule sur une ligne de temps |
| Branchement | dans le hub MIDI, la liaison d'une source à une destination : ce qui arrive de l'une part vers l'autre |
| Câble de modulation | une liaison entre une source (LFO, enveloppe, vélocité…) et un paramètre |
| Camelot | une notation des tonalités qui dit d'un coup d'œil lesquelles s'enchaînent |
| Clip | une boucle de notes d'un instrument, sur la grille de session |
| Composante continue | un décalage de la forme d'onde au-dessus ou au-dessous de zéro ; elle gaspille de la marge |
| Copie de travail | la copie de la carte que l'application tient à son image par USB |
| Crête vraie | le plus haut point du signal tel qu'un appareil le jouera, entre deux échantillons compris ; au-dessus de zéro, il sature |
| Diagnostic | la recherche d'anomalies dans l'index ; il ne relit pas la carte |
| Doublon | un fichier rigoureusement identique à un autre, octet par octet |
| Écrêtage | un son saturé, dont les sommets ont été coupés à l'enregistrement |
| Empreinte | un résumé du contenu d'un fichier, qui reconnaît les doublons |
| Espace | l'un des cinq lieux de l'application — Accueil, Atelier, Sons, Deluge, Réglages —, qui réunit les pages d'un même travail ; un pad chacun, dans la colonne |
| Étape | une des six parties du travail dans l'atelier : idée, développer, structurer, mixer, masteriser, sortir |
| Firmware communautaire | le firmware ouvert du Deluge (versions c1.x) ; il répond aux messages de l'application |
| Graine | le nombre qui rend une génération reproductible |
| Guide | dans l'atelier, le panneau qui lit le morceau, relève ce qui accroche et propose la suite |
| Hub MIDI | la page qui relie par l'ordinateur les claviers, le Deluge et le DAW |
| Index | la base de données de l'application sur la carte ; elle vit sur l'ordinateur |
| Kit | un instrument de batterie : une rangée par son |
| LUFS | la mesure du niveau d'un morceau tel que l'oreille le perçoit ; plus le chiffre est proche de zéro, plus le morceau est fort |
| Marge | ce qu'on retire au mélange avant la sortie, pour que ses crêtes ne saturent pas |
| MIDI Follow | le mode du firmware communautaire où les contrôleurs reçus pilotent l'instrument sélectionné |
| Mode avancé | le niveau de l'interface qui montre toutes les commandes ; le niveau simple n'en garde que l'essentiel |
| Orphelin | un échantillon qu'aucun preset, kit ni morceau ne cite |
| Passe-haut | un filtre qui retire le grave d'une piste, sous une fréquence, et laisse passer le reste |
| Plan | la liste exacte des opérations, montrée avant toute écriture |
| Pompe (sidechain) | une piste qui baisse à chaque coup de grosse caisse, pour lui laisser la place |
| Port virtuel | un port MIDI sans appareil, créé par un logiciel : ce qu'un programme y envoie, un autre le reçoit |
| Preset | un son de synthé enregistré dans `SYNTHS` |
| Rangée | une ligne d'un kit : un son, et ses réglages |
| Section | un groupe de clips qui jouent ensemble dans un morceau du Deluge |
| Sauvegarde de la carte | votre copie complète de la carte, lue sans jamais être écrite par le travail courant |
| SysEx | les messages MIDI propres à une machine ; ceux du Deluge donnent sa version et son écran |
| `syncLevel` | la valeur qui cale un LFO, un délai ou un arpège sur le tempo |

# Où l'application range ses fichiers {#fichiers icone=folder}

> Rien n'est caché : voici où vit chaque chose.

| Quoi | Où |
|---|---|
| Réglages | `settings.json`, dans le dossier de configuration |
| Index | `library.db`, dans le dossier de configuration |
| Mémoire du guide | `guide.json`, dans le dossier de configuration |
| Journal | `app.log`, dans le dossier de configuration (un Mo au plus, et les trois précédents à côté : `app.log.1` à `app.log.3`) |
| Sauvegardes de la page Santé | le dossier choisi dans les réglages ; par défaut `backups`, dans le dossier de configuration |
| Copie de travail | `%LOCALAPPDATA%\Noctiluca\Carte`, sauf réglage contraire |
| Historique de la synchronisation | `.noctiluca` dans la copie de travail |
| Originaux des traitements audio | `_BACKUP` à la racine de la carte |
| Échantillons archivés | `_UNUSED` à la racine de la carte |
| Copies avant réécriture | un `.bak` daté, à côté de chaque XML réécrit |
| Originaux des lots de volume | `lots`, dans le dossier de configuration : un dossier daté par lot, les dix derniers ; `lots/a-remettre` garde, sans limite, l'original d'un fichier mal écrit que l'application n'a pas pu remettre |

Le **dossier de configuration** est `%APPDATA%\Noctiluca` sous Windows, `~/.config/Noctiluca` ailleurs. La variable d'environnement `NOCTILUCA_CONFIG` le déplace — et la copie de travail avec lui. Réglages ▸ À propos ▸ [Ouvrir] l'affiche dans l'Explorateur.

Sous son ancien nom, Deluge Companion, l'application rangeait tout dans des dossiers `DelugeCompanion` : à son premier lancement, elle les renomme, sans rien copier ni rien perdre, et reprend réglages, index et état de la fenêtre. Le dossier de la sauvegarde attend sa prochaine mise à jour. L'ancienne variable, `DELUGE_COMPANION_CONFIG`, vaut toujours.
