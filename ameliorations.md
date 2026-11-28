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

Les trois chantiers sont faits. Le studio et son guide, puis mixer, masteriser, sortir (REPRISE §3 unsexagies et duosexagies) sont commités ensemble (`01d158d`, 27 novembre) : l'envoi reste à faire par toi. Le troisième — le reste de l'application dans le nouveau dessin : cinq espaces, la barre du haut, des surfaces, les messages comptés, le manuel par espaces, le README et ses captures (REPRISE §3 trisexagies) — est **non commité**. Chaque décision prise pour toi est dans `docs/superpowers/decisions/` — un document par chantier, chaque décision avec ce qu'elle coûte si elle est fausse.

Relevé pendant les chantiers, à décider avec toi :

* **Composer déjà équilibré.** Les morceaux que l'application compose partent déséquilibrés (la basse 10 à 14 dB sous la batterie en médiane, sur 66 morceaux ; 20,8 dB sur le morceau House composé pour la capture du README) ; le guide le répare en trois gestes à l'étape Mixer. Poser l'équilibre dès la composition serait mieux.
* **Le rendu d'une piste demande beaucoup de mémoire** : jusqu'à 1,7 Go le temps du calcul pour une piste de trois minutes (mesuré sur ton brouillon), parce que l'écoute calcule le son d'un seul tenant. Un morceau de dix minutes en demanderait trois fois plus ; en cas de manque, le calcul devrait s'arrêter sur un message, sans rien abîmer — non essayé. Remède : rendre par tranches.
* **À 980 px de large**, la rangée des tranches de la console défile un peu même avec trois pistes : le volet de gauche garde sa largeur.
* **Le hasard d'une voix se tire du nom du son** : un son sans nom ne sonne pas tout à fait pareil à la page Morceaux et à l'atelier, ni en français et en anglais.
* **Une recherche sur toute la carte.** Le champ « Rechercher partout » de la barre du haut est retiré : il ne cherchait que des échantillons. `Ctrl+F` vise le champ de la page affichée. Chercher d'un seul geste dans les presets, les kits, les morceaux et les échantillons reste à faire.
* **Le Mémo en fenêtre à part**, à garder ouvert à côté de l'atelier.
* **En anglais, la durée d'une section** se cache dans l'en-tête de la grille du morceau dès qu'un nom est long (« Breakdown » et « 16 bars » ne tiennent pas ensemble ; toutes les durées se montrent, ou aucune). Voulu ; à revoir si cela te gêne.
* **En anglais, à 980 px de large, la rangée des clips d'une batterie** passe sur deux lignes (quatre clips, « D · breakdown of A · 4 bars ») : les commandes du clip demandent alors de défiler dans le plan de travail. C'était déjà ainsi avant le chantier 3 ; en français la rangée tient (« 4 mes. »). À voir si tu travailles en anglais dans une fenêtre étroite — ta fenêtre fait 1 022 px de large d'après l'état gardé dans ton registre.
* **Hors de l'atelier, à 1 440 px et plus, la barre du haut est à moitié vide** : l'écran de la carte garde sa largeur, le niveau et la pastille sont à droite, rien entre les deux. Dans l'atelier, les afficheurs (tempo, ton, position) remplissent la place. À ton œil de dire si cela gêne.
* **Revenir à l'accueil prend 0,2 s** (201 ms mesurés, 180 avant le chantier 3) : il relit l'état de la carte à chaque visite. Les autres pages reviennent en moins de 0,1 s.
* **Une demande d'un utilisateur**, déposée dans le dépôt le 27 novembre (`Requetes utilisateurs/1.txt`) : des **opérations par lots** — par exemple régler d'un coup le volume de tous les presets de synthé et de tous les kits, par un filtre, le reste suivant en proportion. Rien n'en est fait : à décider avec toi. À savoir avant : le volume d'un preset est appliqué après ses effets sur la machine, et une écriture par lots sur la carte demande son plan montré avant, fichier par fichier, comme toute écriture.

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
* **Le hub MIDI**, éprouvé sur des ports simulés seulement :
  * **Un clavier USB sur le Deluge** : page Hub MIDI ([[Ctrl+M]]), [Brancher sur le Deluge] ; jouer dans un clip de synthé, puis de kit (à partir de la note 36) ; la molette, la pédale ; débrancher le clavier en tenant une note — elle doit s'éteindre.
  * **Le retard réel** par `winmm` : le moniteur (mode avancé) l'affiche.
  * **Une surface et ses boutons** : [Apprendre un bouton], le poser sur « Fréquence du filtre » ; ton Takeover est en Pickup, le bouton doit croiser la valeur avant de la prendre.
  * **Deux surfaces sur deux pistes** : SHIFT + SELECT ▸ MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel Track 1 et 2, laisser la carte se synchroniser, puis « La piste 1 » et « La piste 2 » dans la fiche.
  * **Avec Live** : un port en boucle (outils de Windows MIDI Services, ou loopMIDI) doit paraître dans la grille ; y brancher le clavier, le choisir comme entrée dans Live.
* **Mixer, masteriser, sortir** (27 novembre) — rien de ce chantier n'a été **entendu**, tout est mesuré :
  * **Écouter le studio** : une boucle à l'étape Mixer, les curseurs, la réverbération et l'écho, la pompe ; puis les propositions du guide — « Équilibré » sonne-t-il équilibré, « Une répartition légère » ouvre-t-elle le mélange ? À l'étape Masteriser : [Deluge] contre [Nette], le ton, la colle, « Atteindre -14 LUFS ».
  * **Le fichier fini** : [Exporter le morceau fini…], puis l'écouter ailleurs — un téléphone, une voiture.
  * **Sur la machine** : un morceau composé dans l'atelier, écrit avec [Reporter le mixage sur le Deluge] cochée (elle l'est d'office). Ses volumes sont divisés par deux au cran de la machine, pour les douze décibels de marge : sature-t-il encore, sonne-t-il trop bas à côté de tes autres morceaux ? Sans ce report, le calcul le donne 6 à 13 dB au-dessus de la pleine échelle.
  * **La place d'une batterie** ne se reporte pas (un kit n'a pas de panoramique d'ensemble dans le morceau écrit) : à savoir.
* **Le studio** (25 novembre), sur la machine :
  * **Un morceau retouché** : ouvrir un morceau de la carte à l'étape Idée, corriger une note au volet Notes, [Écrire le morceau] — une copie retouchée, « NOM 2 » —, la charger sur le Deluge : elle doit sonner comme l'original, à cette note près.
  * **Une gamme réglée** par le guide (carte « Réglage » d'un morceau resté en do majeur d'usine, SONG050 par exemple) : dans la copie, en mode gamme, la fenêtre d'un clip peut se trouver décalée d'une octave au plus — à regarder.
  * **Un morceau 3.0.4 rebâti** : ouvrir un ancien morceau (firmware officiel), lui ajouter une section, écrire : le morceau rebâti doit garder ses sons — son arrangement en mode arrangeur, lui, n'est pas repris.
  * **Un clip rallongé** qui porte une automation, dans une copie retouchée : la courbe tient sa dernière valeur sur la partie ajoutée — à entendre.
  * **L'écoute des morceaux anciens** a changé (les conversions de la machine sont appliquées à la lecture : SONG049, FM sans filtres, +5,3 dB ; les morceaux arpégés — Calm Down, Truc 1, SONG027) : comparer à la machine.
* **Relectures** : le manuel devant la machine (surtout la partie III), et l'anglais par quelqu'un qui joue du Deluge en anglais.
* **Rappels** : *Display Param* est peut-être resté allumé (MIDI-Follow ▸ Display Param). Sur la carte restent, de nos essais : `SONGS/Cool1 DAW.XML` et `SAMPLES/RESAMPLE/ESSAI SIDECHAIN/output_000.wav`. Sur le PC, dans `Desktop\musique\Cool1 — pour le DAW` : les trois sets Live de l'essai. Sur le Deluge, SETTINGS ▸ MIDI ▸ Clock ▸ Output est sur ON, et le firmware est la 1.3.0 corrigée ; l'officiel est rangé dans `_BACKUP/firmware-20261109-111704` de la copie de travail. `C:\Users\sebas\dfw` (≈ 2 Go) sert encore si les relecteurs de #5276 demandent une retouche ; à supprimer ensuite.
