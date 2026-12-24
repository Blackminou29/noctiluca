# Améliorations possibles — Noctiluca

**Relevé du 7 novembre 2026**, tenu à jour depuis. **Une ligne s'efface dès que la tâche est faite** ; le détail de ce qui a été fait, mesuré et vérifié est dans `REPRISE.md` (§3 quinquagies et suivants). Il ne reste ici que ce qui n'est pas fait.

---

## 1. À signaler au firmware

### 1.1 Le nom de contrôleur fait de 0xFF

Un contrôleur Novation branché sur le Deluge (vendorId 0x1235) est enregistré avec un nom de **32 octets 0xFF** (`ATELIER AMBIENT`, `Truc 1`). Vérifié dans le code de la 1.3.0 : le pilote USB remplit son tampon de 0xFF avant de demander le nom de l'appareil, puis le recopie sans vérifier qu'un descripteur est arrivé (`r_usb_hmidi_driver.c`). Le signalement, en anglais et prêt à poster, est dans `C:\Users\sebas\dfw\ISSUE-nom-0xFF.md`. **À poster par toi** sur le dépôt DelugeFirmware : c'est ton compte.

### 1.2 L'horloge d'un DAW sous Windows 11

Le correctif du firmware (un octet temps réel reçu sous le code USB 0x5) est proposé au dépôt officiel : [#5276](https://github.com/SynthstromAudible/DelugeFirmware/pull/5276). À suivre : l'autorisation de ses vérifications par un mainteneur, leurs remarques, et l'étiquette « backport: release/1.3 » qu'eux seuls peuvent poser. Tant qu'il n'est pas dans une version officielle, une mise à jour officielle du firmware le retirera de ta machine ; en attendant, c'est le Deluge qui mène l'horloge.

---

## 2. L'écoute sur le PC

Plus rien d'approché à porter : le dernier, l'arpégiateur communautaire, l'est depuis le 21 novembre (REPRISE §3 novoquinquagies). Ce qui reste à entendre sur la machine est au §5.

---

## 3. Diffusion et maintenance

### 3.2 Le MIDI hors Windows

Le MIDI ne passe que par `winmm` ([midiport.py](delugeapp/core/midiport.py)). Les paquets Mac et Linux ne parlent donc pas au Deluge branché : ni copie de travail par USB, ni écoute sur la machine, ni hub. Deux voies : `python-rtmidi` (une dépendance, dont le paquet pour Python 3.13 sous Linux n'est pas assuré), ou CoreMIDI et ALSA par `ctypes`, comme pour `winmm`. Dans les deux cas, il faut un Mac ou un Linux avec le Deluge : les noms de ses ports ne se mesurent qu'avec la machine. De même pour le routage « MIDI To » des sets Live (`Dev:Deluge{16D0-0CE2-0-out-0}`, mesuré sous Windows seulement).

### 3.3 L'installateur et la signature

Jamais essayés : la désinstallation ; le refus quand l'application est ouverte ; les paquets Mac et Linux chez un vrai utilisateur. Les essais demandent ta présence (fenêtre UAC). La signature évite l'avertissement SmartScreen ; la demande à la fondation SignPath vient de l'auteur (`packaging/LISEZMOI.md`).

### 3.4 Plus loin

* **Une troisième langue** : l'allemand ou le japonais, où la communauté du Deluge est importante. Le guide des traducteurs est écrit (`CONTRIBUTING.md`) ; il manque quelqu'un qui joue du Deluge dans cette langue.

### 3.5 La refonte : ce qui reste

Les trois chantiers sont faits. Le studio et son guide, puis mixer, masteriser, sortir (REPRISE §3 unsexagies et duosexagies) sont commités ensemble (`01d158d`, 27 novembre) : l'envoi reste à faire par toi. Le troisième — le reste de l'application dans le nouveau dessin : cinq espaces, la barre du haut, des surfaces, les messages comptés, le manuel par espaces, le README et ses captures (REPRISE §3 trisexagies) — est commité à son tour (`33802ac`, 28 novembre) : deux commits à envoyer. Chaque décision prise pour toi est dans `docs/superpowers/decisions/` — un document par chantier, chaque décision avec ce qu'elle coûte si elle est fausse.

Relevé pendant les chantiers, à décider avec toi :

* **Composer déjà équilibré.** Les morceaux que l'application compose partent déséquilibrés (la basse 10 à 14 dB sous la batterie en médiane, sur 66 morceaux ; 20,8 dB sur le morceau House composé pour la capture du README) ; le guide le répare en trois gestes à l'étape Mixer. Poser l'équilibre dès la composition serait mieux.
* **Le rendu d'une piste demande beaucoup de mémoire** : jusqu'à 1,7 Go le temps du calcul pour une piste de trois minutes (mesuré sur ton brouillon), parce que l'écoute calcule le son d'un seul tenant. Un morceau de dix minutes en demanderait trois fois plus. Le morceau entier, mesuré le 24 décembre : 3,4 Go engagés pour 3 min 46. En cas de manque, le calcul s'arrête sur un message et rien n'est abîmé (éprouvé en provoquant le manque). Remède : rendre par tranches.
* **À 980 px de large**, la rangée des tranches de la console défile un peu même avec trois pistes : le volet de gauche garde sa largeur.
* **Le hasard d'une voix se tire du nom du son** : un son sans nom ne sonne pas tout à fait pareil à la page Morceaux et à l'atelier, ni en français et en anglais.
* **Une recherche sur toute la carte.** Le champ « Rechercher partout » de la barre du haut est retiré : il ne cherchait que des échantillons. `Ctrl+F` vise le champ de la page affichée. Chercher d'un seul geste dans les presets, les kits, les morceaux et les échantillons reste à faire.
* **Le Mémo en fenêtre à part**, à garder ouvert à côté de l'atelier.
* **En anglais, la durée d'une section** se cache dans l'en-tête de la grille du morceau dès qu'un nom est long (« Breakdown » et « 16 bars » ne tiennent pas ensemble ; toutes les durées se montrent, ou aucune). Voulu ; à revoir si cela te gêne.
* **En anglais, à 980 px de large, la rangée des clips d'une batterie** passe sur deux lignes (quatre clips, « D · breakdown of A · 4 bars ») : les commandes du clip demandent alors de défiler dans le plan de travail. C'était déjà ainsi avant le chantier 3 ; en français la rangée tient (« 4 mes. »). À voir si tu travailles en anglais dans une fenêtre étroite — ta fenêtre fait 1 022 px de large d'après l'état gardé dans ton registre.
* **Hors de l'atelier, à 1 440 px et plus, la barre du haut est à moitié vide** : l'écran de la carte garde sa largeur, le niveau et la pastille sont à droite, rien entre les deux. Dans l'atelier, les afficheurs (tempo, ton, position) remplissent la place. À ton œil de dire si cela gêne.
* **Revenir à l'accueil prend 0,2 s** (201 ms mesurés, 180 avant le chantier 3) : il relit l'état de la carte à chaque visite. Les autres pages reviennent en moins de 0,1 s.

### 3.6 Le chantier 4 : ce qui reste

Ta demande du 28 novembre — un rouleau où l'on travaille, le mixage et le mastering gardés sur le Deluge, un mastering plus guidé et plus puissant, des opérations par lots — est conçue en quatre parties (`docs/superpowers/specs/2026-11-28-chantier-4-finir-des-deux-cotes-design.md`). **La partie A, le grand rouleau, est faite** (REPRISE §3 quatersexagies), **la partie B, les lots de volume, aussi** (REPRISE §3 quinsexagies — la demande de l'utilisateur déposée le 27 novembre dans `Requetes utilisateurs/1.txt`), **la partie C, le mixage est celui du Deluge, aussi** (REPRISE §3 sexsexagies), **la partie D, deux masterings — le Deluge et le fichier audio —, aussi** (REPRISE §3 septsexagies) ; **rien n'est commité**. Chaque décision prise pour toi : `docs/superpowers/decisions/2026-11-28-chantier-4-decisions.md`.

Laissé par la partie D (deux masterings, REPRISE §3 septsexagies) :

* **La ligne d'un module** compare la proposition au bouton arrondi à son pas : un niveau poussé de 3,1 dB, affiché 3,0, peut s'y dire « proposé » alors qu'il est posé (seulement si le module reste « à voir »).
* **Sept compositions ont une couleur que « Équilibré » rapproche sans la ramener** (ambient 1 et 2, boards of canada 1 et 2, synthwave 2, trance 2, ATELIER BOARDS OF CANADA : plus de 6 dB par décade de la pente visée, quand les plateaux à ±4 dB en font environ 3). « Appuyé » va jusqu'à ±6 dB ; au-delà, le guide renvoie au mixage. Si tu veux que le master aille plus loin, des plateaux plus forts — mais c'est le mixage qui corrige une couleur, pas le master.
* **Le niveau d'une proposition** est celui que la destination demande si le guide l'a déjà calculé, sinon une estimation (un décibel pour un décibel) qui peut tomber à un décibel près ; après [Garder], le point « Niveau » du guide l'affine.
* **L'écoute « Deluge | Fichier », les écoutes de contrôle, [Avec] / [Tel quel] et le niveau égal** ne valent que pour l'écoute en direct, celle du moteur compilé — c'est l'écoute de l'atelier sur ta machine ; sans lui (une installation où numba manquerait), le passage rendu joue le fichier du projet.
* **Pas de figure de la chaîne dans le manuel** : le tableau des six modules (ce que fait chacun, ses boutons) le dit en mots, dans les deux langues.

* **La chaleur du master du fichier ne suréchantillonne pas.** Mesuré sur un sinus à −6 dBFS : au réglage que l'assistant propose en « appuyé » (0,25), la raie repliée la plus forte est à −62 dB pour 5 kHz, à −39 dB (vers 20 kHz) pour 8 kHz ; chauffé à fond, −28 et −16 dB. L'aigu d'un morceau, bien plus bas que −6 dBFS, replie bien moins (les harmoniques croissent comme le cube du niveau). Remède : un suréchantillonnage ×2 par filtres IIR autour de la saturation.

Laissé par la partie C (le mixage est celui du Deluge, REPRISE §3 sexsexagies) :

* **La pompe que le guide propose sature avec tes kits** : sur le banc, avec tes kits, 22 propositions ne rangent pas leur constat du premier coup (21 pompes). La pompe du Deluge creuse fort mais brièvement — la loi qui choisit le cran (`mixing.pump_cut_db`) est à recaler sur des mesures de la machine (un kit « detroit » retire 3 à 6 dB aux crans 10 à 50).
* **Les seuils de « L'espace »** (envoi de la pièce 8, de l'écho 12, « tout baigne » au-dessus de 30) n'ont pas été passés au banc depuis qu'ils sont au cran de la machine.
* **Au morceau entier, un envoi refait toutes les pistes** (Cool1 4 : 4,6 s ; un long morceau, peut-être une minute) : il change le son qui fait pomper la réverbération du morceau. Deux pistes : n'inclure cette pompe que dans l'empreinte des pistes qui envoient à la réverbération, ou garder les voix d'un morceau entier sur le disque.
* **La page Morceaux** n'élit pas la pompe de la réverbération comme l'atelier (chaque son rendu seul y suit la sienne).
* **Le volume du morceau** (`songParams`) n'est pas dans `Mix.song`.
* **Le mode manuel de la pompe de la réverbération** (un `<compressor>` de `<reverb>` au volume positif) est lu tel que le fichier le dit, jamais vérifié : aucun de tes morceaux ne s'en sert.
* **Les pompes que portent les rangées d'un kit** ne sont pas retirées pour lire le niveau (seules celles d'un synthé et de l'étage d'un kit le sont) ; **un synthé sans preset** entend les réglages de sa tranche mais ne les écrit pas.

Laissé par les lots de morceaux (3 décembre, REPRISE §3 octosexagies) :

* **Un clip au volume automatisé** est laissé tel quel, et les autres clips du même instrument bougent : dans l'arrangement, ce clip ressort de l'écart. L'aperçu dit « volume automatisé : laissé » pour le fichier, sans nommer la piste.
* **Un brouillon de l'atelier ouvert avant le lot** garde les volumes d'avant : l'écoute et le guide du mixage les jugent, et si l'atelier rebâtit ce morceau, le fichier neuf les reprend. Rouvrir le morceau depuis la page Morceaux, après le lot, repart des bons.
* **L'annulation ne relit pas** le fichier qu'elle remet (l'écriture, elle, relit ce qu'elle écrit).

Laissé par la partie B, à décider avec toi (les morceaux, eux, sont dans le lot depuis le 3 décembre, **en place**, comme tu l'as choisi) :
* **Le champ des décibels suit le séparateur décimal de Windows** plutôt que celui de la langue de l'interface, comme les autres champs numériques de l'application (son signe +, lui, s'affiche depuis le 3 décembre).
* **[Écouter le kit] ne fait pas toujours entendre un écart de volume** : l'écoute d'un kit entier ramène sa crête sous la saturation. Le manuel le dit ; sur la machine, l'écart s'applique. À revoir si tu veux juger un lot de kits à l'oreille depuis l'application.
* **Seul le volume se règle par lots.** La demande disait « par exemple » : d'autres réglages (le panoramique, un envoi de réverbération, la transposition) se feraient de la même façon — même relevé, même preuve, même retour. À demander.

Laissé par la partie A, à décider avec toi :

* **Choisir plusieurs notes**, les déplacer ensemble, **copier et coller** ; une **grille plus fine** que la double croche ; un **repli sur la gamme** (ne montrer que ses notes). Non-buts de la conception : le rouleau en grand, le défilement et les notes qu'on tire passaient d'abord.
* **Une figure de l'éditeur de clip** dans le manuel : il y est décrit en mots et par un tableau des gestes.
* **Dans une fenêtre étroite** (980 px), [Agrandir] passe sur une seconde ligne de la rangée d'écoute.
* **F11 sans morceau** ouvre l'éditeur sur un écran vide (« Aucune piste choisie ») au lieu de ne rien faire ; le bouton, lui, est gris.
* **Pendant l'écoute, l'éditeur suit la tête de lecture** dès que le temps dépasse la largeur : on ne peut pas regarder ailleurs dans le clip tant qu'il joue. À ton usage de dire s'il faut un bouton pour le débrayer.

### 3.7 Laissé pour la 1.2.1 par l'expertise (REPRISE §3 novosexagies)

* **L'étiquette et la version** : rien ne vérifie, dans `paquets.yml`, que l'étiquette posée (`v1.2.0`) est bien `__version__`. Une étiquette en avance publierait des paquets au nom d'avant, et la mise à jour automatique se proposerait sans fin.
* **Sur Mac, un dossier `noctiluca-dmg-…`** reste dans le dossier temporaire quand la mise à jour échoue en route (`updates._stage_dmg`).
* **Un morceau rebâti perd ce que l'atelier ne lit pas** : les pistes audio, les réglages propres à chaque clip, les clips sans notes ou en double dans une section, l'effet de modulation. L'annonce le dit depuis la 1.2.0 ; le mieux serait de les garder, d'abord les réglages par clip.
* **Deux clips du même instrument dans une section** : l'atelier prend le premier du fichier, pas celui qui est actif.
* **Un brouillon de la 1.1.0 dont le morceau est là, mais plus l'instrument**, relit le morceau à chaque [Défaire]. Aucun cas dans tes données.
* **Deux variables inutiles** : `block` dans `core/render.py`, `_width` dans `ui/widgets/common.py`.

---

## 4. Ce que les essais du 9 novembre ont laissé ouvert

* **Le Deluge s'est figé** après l'envoi du pack (77 fichiers en 299 s) ; Windows a perdu l'appareil, il a fallu le redémarrer. Cause inconnue. À surveiller au prochain gros envoi : si cela se reproduit, envoyer par lots plus petits.
* **Ensuite, plus aucune note ne passait**, alors que les SysEx répondaient. Après le redémarrage du service MIDI de Windows (`Restart-Service midisrv`, en administrateur), tout est revenu, sans preuve que ce soit lui. Si cela se reproduit : redémarrer ce service, ou le PC, et le noter.

---

## 5. Ce qui attend la machine et ton accord

* **Un favori posé sur la machine**, puis retrouvé dans l'application.
* **Outils ▸ [Firmware du Deluge…]** le jour d'une nouvelle version stable : la machine s'installe-t-elle avec le `.bin` posé ?
* **L'atelier** : charger « Calm Down 2 » complété.
* **L'atelier** : écrire un morceau dont le **volume d'une piste** a été réglé, avec un **clip doublé** et un coup **doux** (vélocité 40), et l'entendre sur la machine.
* **L'automation** : écrire depuis l'atelier un morceau avec [Montée du filtre] sur une section, et l'entendre s'ouvrir sur la machine (format lu dans le firmware et sur ta carte, jamais encore joué par elle depuis l'atelier).
* **Les conditions des notes** : écrire depuis l'atelier un morceau dont la batterie porte une note à 50 %, une charley « 2 sur 2 » ([Varier] ▸ vivante) et un roulement FILL, puis l'écouter sur la machine. Pour le roulement : **régler d'abord SETTINGS ▸ COMMUNITY FEATURES ▸ Sync Scaling Action ▸ Fill mode** (sur ta carte, il est sur « Sync Scaling »).
* **L'écoute de ce qui vient d'être porté** (14 novembre), comparée à la machine sur un même son : un **arpège** (accord tenu, modes « up » puis « upDown », deux octaves), un **filtre SVF** (passe-bas « notch » puis passe-haut « band »), un **tape warble**, et un morceau dont le **compresseur maître** a un seuil réglé. Ta carte n'en contient aucun : il faut les régler sur la machine, sauver, puis écouter le même morceau dans la page Morceaux.
* **L'arpégiateur communautaire** (21 novembre), de même : un synthé arpégé avec un **rythme** (« 0-0 »), une **longueur de séquence** de 3, des **ratchets** (probabilité et nombre au maximum, en croches), une **probabilité d'accord** et la **polyphonie d'accord** au maximum dans un morceau en la mineur, puis le **verrou** (Randomizer Lock) allumé ; et un arpège **sans synchronisation**. Avec le verrou, l'application rejoue les tirages que la machine a écrits : les deux doivent coïncider note pour note. Sans lui, seuls le caractère et la densité se comparent.
* **L'étirement** (20 novembre), de même : un synthé à échantillon (une boucle de batterie, puis une note tenue), menu de l'oscillateur ▸ **Pitch/Speed** ▸ **Independent** ; jouer la note une octave au-dessus (la boucle doit garder sa durée), puis **Speed** à +12 sur la note d'origine (deux fois plus vite, même hauteur). Sauver, et écouter le même son dans l'application. Les sauts de l'étireur se tirent au hasard sur la machine : d'une écoute à l'autre, les deux ne coïncideront pas à l'échantillon près.
* **Un lot de volume** (28 novembre) : page Presets, niveau avancé, filtrer quelques presets, [Volume par lots…], −6 dB, [Appliquer] ; laisser la carte se synchroniser, charger un de ces presets sur la machine — son volume doit afficher le cran « Après » de l'aperçu (un cran 40 devient 28) — ; puis [Annuler le dernier lot] : le preset retrouve son cran, et il n'y a plus rien à envoyer. Mes essais n'ont rien écrit sur ta carte ni sur ta copie de travail : tout s'est fait sur une copie de tes 912 presets et de tes 44 kits.
* **Un lot de volume sur un morceau** (3 décembre) : d'abord sur un morceau dont tu as une sauvegarde — page Morceaux, niveau avancé, une recherche qui ne laisse qu'un morceau, [Volume par lots…], pistes de synthé −6 dB, [Appliquer] ; laisser la carte se synchroniser, charger le morceau sur la machine : chaque piste de synthé doit afficher le cran « Après » de l'aperçu, et le morceau sonner comme avant, plus bas pour ces pistes ; puis [Annuler le dernier lot] : il retrouve ses crans. Mes essais n'ont rien écrit sur ta carte : tout s'est fait sur une copie de tes 56 morceaux (−3 dB, +12 dB, cran 25 — seules les places des volumes changent, le modèle relit chacun, l'annulation rend l'octet d'origine).
* **Le hub MIDI**, éprouvé sur des ports simulés seulement :
  * **Un clavier USB sur le Deluge** : page Hub MIDI ([[Ctrl+M]]), [Brancher sur le Deluge] ; jouer dans un clip de synthé, puis de kit (à partir de la note 36) ; la molette, la pédale ; débrancher le clavier en tenant une note — elle doit s'éteindre.
  * **Le retard réel** par `winmm` : le moniteur (mode avancé) l'affiche.
  * **Une surface et ses boutons** : [Apprendre un bouton], le poser sur « Fréquence du filtre » ; ton Takeover est en Pickup, le bouton doit croiser la valeur avant de la prendre.
  * **Deux surfaces sur deux pistes** : SHIFT + SELECT ▸ MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel Track 1 et 2, laisser la carte se synchroniser, puis « La piste 1 » et « La piste 2 » dans la fiche.
  * **Avec Live** : un port en boucle (outils de Windows MIDI Services, ou loopMIDI) doit paraître dans la grille ; y brancher le clavier, le choisir comme entrée dans Live.
* **Le grand rouleau** (28 novembre) — vu en image seulement, éprouvé par des essais qui cliquent, jamais par une main : dans l'atelier, étape Développer, volet [Notes] d'un synthé — tirer une note par son milieu (elle se déplace), par son bord droit (elle se rallonge), tirer une barre de la bande des forces, cliquer une touche du clavier (la note s'entend) ; puis [Agrandir] ou [[F11]] : la molette, [[Maj]], [[Ctrl]], [[Ctrl+Maj]], tirer une note jusqu'au bord de la fenêtre (elle défile), [[Espace]] après avoir cliqué [En boucle], une batterie. À dire : le bord d'une note s'attrape-t-il bien, le défilement au bord va-t-il trop vite, la taille d'ouverture (18 px par note) convient-elle.
* **La console règle le Deluge** (partie C du chantier 4) — porté d'après le firmware, rien n'a été **entendu** ni comparé à la machine :
  * **Un réglage, ici et là-bas** : un morceau composé, au volet [Tranche] d'un synthé un passe-haut à 20, une compression à 15, un écho à 10 ; [Écrire le morceau], case du report cochée ; sur le Deluge, les mêmes crans doivent s'afficher (passe-haut 20…), et le son doit être celui de l'atelier.
  * **La pompe** : la pompe à 25 sur la basse d'un morceau dont aucune rangée de la batterie n'envoie au sidechain — le plan dit « sa rangée « KICK » déclenche la pompe » ; sur la machine, la basse doit pomper sous la grosse caisse comme à l'écoute.
  * **Le compresseur d'un son et l'étage d'un kit** (filtres, égaliseur, écho, place, compresseur d'un kit) : rien sur ta carte ne s'en sert — un kit réglé ici, écrit, puis écouté sur la machine, dira si le portage est juste.
  * **« Sur le Deluge »** : la colle à 30 et la taille à 40 à l'étape Masteriser, écrites ; sur la machine, le compresseur maître et la réverbération du morceau doivent sonner comme l'atelier (couleur [Deluge]).
  * **Un morceau de ta carte en Freeverb** (40 sur 56 n'ont pas d'attribut `model`) : l'écoute le joue maintenant en Freeverb, comme la machine — à comparer.
* **Deux masterings** (partie D du chantier 4) — mesuré sur tes morceaux, rien n'a été **entendu** :
  * **Les deux écoutes** : à l'étape Masteriser, le morceau entier qui joue, basculer [Sur le Deluge] et [Fichier audio] (ou « À l'écoute : Deluge | Fichier ») — on doit entendre la machine seule, puis le fichier avec son master.
  * **L'assistant** : [Proposer un mastering] en « Équilibré », puis [Avec] et [Tel quel] — à niveau égal, la différence doit être celle du master, pas du volume ; essayer « Léger » et « Appuyé ». [Mono] et [Petit haut-parleur] pendant ce temps.
  * **Le fichier** : [Exporter le morceau fini…] après [Garder], puis l'écouter ailleurs (un téléphone, une voiture) ; et le même morceau écrit sur la carte : sur la machine, il doit sonner comme l'écoute « Deluge », sans rien du master du fichier.
* **Mixer, masteriser, sortir** (27 novembre) — rien de ce chantier n'a été **entendu**, tout est mesuré :
  * **Écouter le studio** : une boucle à l'étape Mixer, les curseurs, les envois et la pompe — réglages de la machine depuis la partie C ; puis les propositions du guide — « Équilibré » sonne-t-il équilibré, « Une répartition légère » ouvre-t-elle le mélange ? À l'étape Masteriser, volet [Fichier audio] : [Deluge] contre [Nette], l'égaliseur, la colle, « Atteindre -14 LUFS ».
  * **Le fichier fini** : [Exporter le morceau fini…], puis l'écouter ailleurs — un téléphone, une voiture.
  * **Sur la machine** : un morceau composé dans l'atelier, écrit avec [Reporter le mixage sur le Deluge] cochée (elle l'est d'office). Ses volumes sont divisés par deux au cran de la machine, pour les douze décibels de marge : sature-t-il encore, sonne-t-il trop bas à côté de tes autres morceaux ? Sans ce report, le calcul le donne 6 à 13 dB au-dessus de la pleine échelle.
  * **La place d'une batterie** se reporte depuis la partie C, sur le panoramique de l'étage du kit : à entendre sur la machine.
* **Le studio** (25 novembre), sur la machine :
  * **Un morceau retouché** : ouvrir un morceau de la carte à l'étape Idée, corriger une note au volet Notes, [Écrire le morceau] — une copie retouchée, « NOM 2 » —, la charger sur le Deluge : elle doit sonner comme l'original, à cette note près.
  * **Une gamme réglée** par le guide (carte « Réglage » d'un morceau resté en do majeur d'usine, SONG050 par exemple) : dans la copie, en mode gamme, la fenêtre d'un clip peut se trouver décalée d'une octave au plus — à regarder.
  * **Un morceau 3.0.4 rebâti** : ouvrir un ancien morceau (firmware officiel), lui ajouter une section, écrire : le morceau rebâti doit garder ses sons — son arrangement en mode arrangeur, lui, n'est pas repris.
  * **Un clip rallongé** qui porte une automation, dans une copie retouchée : la courbe tient sa dernière valeur sur la partie ajoutée — à entendre.
  * **L'écoute des morceaux anciens** a changé (les conversions de la machine sont appliquées à la lecture : SONG049, FM sans filtres, +5,3 dB ; les morceaux arpégés — Calm Down, Truc 1, SONG027) : comparer à la machine.
* **Relectures** : le manuel devant la machine (surtout la partie III), et l'anglais par quelqu'un qui joue du Deluge en anglais.
* **Rappels** : *Display Param* est peut-être resté allumé (MIDI-Follow ▸ Display Param). Sur la carte restent, de nos essais : `SONGS/Cool1 DAW.XML` et `SAMPLES/RESAMPLE/ESSAI SIDECHAIN/output_000.wav`. Sur le PC, dans `Desktop\musique\Cool1 — pour le DAW` : les trois sets Live de l'essai. Sur le Deluge, SETTINGS ▸ MIDI ▸ Clock ▸ Output est sur ON, et le firmware est la 1.3.0 corrigée ; l'officiel est rangé dans `_BACKUP/firmware-20261109-111704` de la copie de travail. `C:\Users\sebas\dfw` (≈ 2 Go) sert encore si les relecteurs de #5276 demandent une retouche ; à supprimer ensuite.
