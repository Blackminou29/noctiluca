# Cinq espaces, une façade (chantier 3) — les décisions prises pour toi

**27–28 novembre 2026.** Tu as demandé de coder sans attendre, en décidant à ta place.
Voici **chaque décision prise pour toi** pendant le chantier 3, dans l'ordre où elle l'a
été : ce qui est décidé, pourquoi, et — après « si faux » — ce que cela coûte si je me
suis trompé. Chacune se reprend : dis-moi laquelle. Rien de ce chantier n'a été **vu à
l'écran par toi** : je ne regarde l'application qu'en image — la façade entière attend ton œil.

Source : le registre du chantier (`.superpowers/sdd/2026-11-27-studio-chantier-3/progress.md`,
hors de git) ; les mesures sont dans `REPRISE.md`, §3 trisexagies ; le contrat dans `SPEC.md`,
§5.42 ; les douze décisions de la conception, dans son §13.

88 décisions, 5 points mineurs laissés.

## Avant de commencer

1. Comme aux chantiers 1 et 2, travail dans la copie de travail de master, sans branche ni commit (les commits se font à sa demande) ; les scripts task-start/task-done ne servent pas, le registre est tenu à la main (registre3.py), un instantané par tâche (instantane.py c3-tN) — si faux : pas de point de retour par tâche dans git, seulement les instantanés.

2. La relecture de la conception par un « bâtisseur » neuf (builder check) est faite par moi, sans sous-agent (il n'en a pas demandé) — si faux : une ambiguïté de la conception trouvée en codant, tranchée alors au registre.

3. Les douze pages sont regroupées, pas fondues (conception §4.1) : la colonne passe à cinq pads, les pages d'un espace se choisissent par des onglets dans leur en-tête ; leurs clés, leurs commandes et leurs essais restent — si faux : un chantier de plus pour les fondre.

4. Le nom français de l'espace reste « Atelier » (« Studio » en anglais) : 120 textes et 113 lignes du manuel le nomment ainsi, et la décision 2 du chantier 1 le gardait — la liste validée disait « Studio » — si faux : un mot à changer partout.

5. Mémo à l'accueil ; Morceaux, Santé, Hub MIDI et DAW dans « Deluge » ; Presets, Kits, Échantillons, Générateur dans « Sons », qui s'ouvre sur les Presets (sur la machine on choisit un synthé ou un kit ; l'échantillon est la matière) — si faux : une ligne de ui/spaces.py.

6. Les menus passent derrière un pad « ≡ » (F10), la bascule Simple | Avancé dans la barre d'état, la recherche « partout » (qui ne cherchait que des échantillons) est retirée — Ctrl+F vise le champ de la page affichée — si faux : trois pièces à remettre dans la barre du haut.

7. Le lecteur appartient à la page et la fenêtre le loge (Page.top_deck) : seule, l'atelier garde sa barre du morceau en tête de page — 110 essais cliquent ses touches — si faux : rien de visible.

8. Hors de l'atelier, le lecteur de la barre du haut joue la sélection de la page (ce que fait Espace), pas le morceau : le lecteur audio est unique, une écoute en remplace une autre — si faux : un morceau qu'on aimerait relancer depuis les sons.

9. La colonne nomme ses cinq pads (petites capitales sous le pad) et ne se replie plus ; l'emblème en tête de colonne scintille quand un son joue — la maquette validée montrait des pads sans nom — si faux : 12 px de hauteur par pad, une animation à retirer.

10. Ctrl+1 à Ctrl+5 mènent aux cinq espaces, Alt+1 à Alt+4 aux onglets de l'espace affiché ; Ctrl+6 à Ctrl+0 et Ctrl+B disparaissent ; Ctrl+G, Ctrl+M et Ctrl+, tiennent — si faux : des raccourcis à rendre.

11. Le treillis du guide quitte les en-têtes de page (50 px au lieu de 74) pour la carte du morceau de l'accueil — si faux : il se remet en fond de la rangée d'onglets.

12. Les messages comptés sont 140 dans 35 modules (sonde_pluriels.py), pas « une quarantaine » comme le disait la décision 63 du chantier 1 : tous passent par plural(), un essai lit le code et refuse toute parenthèse de pluriel — si faux : une tâche plus longue que prévu, rien d'autre.

13. LedButton n'est retiré qu'à la tâche 7 (la pastille du Deluge s'en sert jusque-là) ; le plan disait la tâche 4 — si faux : rien.

## Tâche 1 — les cinq espaces : le modèle et la navigation

14. Les clés des espaces sont « accueil », « studio », « sons », « deluge », « reglages » — « studio » et non « atelier », pour qu'aucune clé d'espace ne soit celle d'une page à la casse près (la page reste « Atelier ») — si faux : rien de visible, ces clés ne s'affichent pas.

15. Jusqu'à la tâche 3, la colonne garde ses douze pads, rangés dans l'ordre des espaces sous les titres ATELIER, SONS, DELUGE, RÉGLAGES (regardé en PNG) ; les chiffres des pads ont disparu avec les raccourcis par page — si faux : rien, la tâche 3 la remplace.

16. La figure « pages » du manuel (douze pads, leurs raccourcis d'avant, les groupes d'avant) reste telle quelle jusqu'à la tâche 12 ; son essai ne compare plus que les pages et leurs icônes — si faux : une figure fausse dans le manuel entre deux tâches, jamais commitée telle quelle sans la tâche 12.

17. Ctrl+5 mène aux réglages comme Ctrl+, (« Ctrl+1 à Ctrl+5 : les cinq espaces » se retient d'une phrase) — si faux : un raccourci en double.

18. La mémoire des espaces se relit sans rempart (spaces.remembered ne garde que des espaces et des pages connus, quoi qu'on lui donne) : un try/except autour ne se laissait éprouver par aucun essai — si faux : rien.

## Tâche 2 — l'en-tête d'une page : les onglets de l'espace

19. L'onglet de la page affichée porte son nom court (« Santé », « Presets »), celui de la colonne d'avant ; le titre long (« Santé de la carte », « Presets de synthé ») ne s'affiche plus — l'infobulle dit ce qu'on fait sur la page — si faux : un titre long à remettre sur l'onglet allumé, qui changerait alors de largeur en s'allumant.

20. Quand la place manque, la phrase de la page cède d'abord, puis les libellés des actions (le principal en dernier), puis les noms des onglets qu'on ne regarde pas ; regardé à 980 px sur la page la plus chargée (Échantillons, avancé : trois onglets en icône, l'onglet affiché avec son nom, onze actions en icône, rien de coupé). À 1 440 px avec l'ancienne colonne, la phrase n'apparaît que sur les pages de peu d'actions (Réglages, Accueil, Mémo) — si faux : une phrase à faire passer avant les libellés.

21. L'espace redemandé alors qu'il est affiché (son pad, Ctrl+son chiffre) revient à sa première page — c'est aussi ce qui sort d'une page qui n'a pas su se construire, et n'a donc pas d'onglets (« Ce que la relecture doit viser », 2) — si faux : un second clic qui surprend ; la mémoire de l'espace reste celle qu'on attend en venant d'ailleurs.

22. Le filet du guide (la couleur de la page, franche à gauche, estompée vers la droite) reste sous la rangée d'onglets ; le treillis et son animation d'ouverture quittent l'en-tête (PageHero.reveal, REVEAL_MS, heading, pad retirés) — si faux : rien de fonctionnel.

23. Le paramètre seed de page_header est retiré avec le treillis (il n'avait plus d'emploi) — si faux : rien.

## Tâche 3 — la colonne : cinq pads

24. Un pad d'espace éteint ne montre que son icône et son nom, en gris — pas la couleur d'une page en veilleuse, comme le faisaient les douze pads d'avant : un espace n'a pas de couleur à lui, il prend celle de la page qu'il montre (maquette validée : pads gris, celui de l'espace affiché allumé) — si faux : une veilleuse à la couleur de la dernière page vue.

25. L'emblème de la colonne ne se clique pas (ni menu, ni retour à l'accueil) : le premier pad est déjà l'accueil, et le menu a son pad à la tâche 4 — si faux : un geste à lui donner.

26. Le disque de l'emblème est centré dans son widget quand il n'a pas de médaillon (il était calé en haut à gauche pour lui laisser le coin : vu de travers en PNG) ; l'emblème des états vides, qui a son médaillon, ne bouge pas — si faux : rien.

27. Wordmark perd son emblème dès cette tâche (deux emblèmes côte à côte sinon), son « POUR DELUGE » à la tâche 4 — si faux : rien.

28. À 980 px la page gagne 148 px : la grille du hub MIDI à quatre sorties y tient maintenant entière — l'essai qui la voulait défilante passe à six sorties — si faux : rien.

## Tâche 4 — la barre du haut

29. La touche d'écoute du lecteur commun n'arrête plus : écouter et arrêter sont deux touches, comme dans la barre du morceau ; [Espace] garde ses deux sens — si faux : rien.

30. Le menu s'ouvre sous son pad, calé sur son bord droit (le pad est au bout de la barre) ; les cinq menus y sont des sous-menus, dans l'ordre d'avant ; aucun menu « Aller à » n'est ajouté pour les espaces — leurs raccourcis sont dans l'infobulle de chaque pad et dans Aide ▸ Raccourcis clavier — si faux : un menu à ajouter.

31. Ctrl+F sur une page sans champ mène à la dernière liste de sons regardée (Presets à défaut), pas à la page que l'espace « Sons » rouvrirait — le générateur n'a rien à chercher — si faux : rien.

32. Les paliers de la barre du haut se calculent sur ce que la disposition demande (QLayoutItem.minimumSize), plus sur des largeurs de fenêtre écrites d'avance ; mesuré avec de vraies polices : à 980 px, en anglais comme en français, tout tient au palier 0 tant que le lecteur est le commun — si faux : rien.

33. La barre du manuel garde l'emblème (un QLabel) devant le nom : dans la fenêtre principale il est passé à la colonne — si faux : rien.

## Tâche 5 — le lecteur du studio monte

34. Le lecteur appartient à la page (Page.top_deck), la fenêtre le loge ; une page construite seule — les essais, un outil — garde sa barre en tête, avec l'écran qui dit tout — si faux : rien.

35. Les trois afficheurs ne paraissent qu'au palier 0 de la barre du haut ; dès le palier 1 (980 px), la seconde ligne de l'écran redit le tempo et le ton, et raccourcit au lieu de se couper : la durée tombe d'abord, puis le ton — si faux : un ordre à changer.

36. L'afficheur du ton s'appelle « Tonalité » (« Ton » est déjà traduit « Tone » dans la console : une clé française n'a qu'une traduction) et devient « Entendu » quand le guide a lu le morceau ; son infobulle dit la tonalité réglée quand elle diffère — si faux : un mot.

37. La position se dit « mesure . temps . double croche », comptés de 1, comme sur une boîte à rythmes ; en boucle elle repart de la mesure 1 ; à l'arrêt, un tiret — si faux : rien.

38. Les commandes du lecteur logé restent des commandes de la page pour l'aide et le manuel (aide.commandes) : il n'est plus parmi ses enfants — si faux : des commandes muettes.

## Tâche 6 — le niveau de sortie

39. Les essais du lecteur vont dans tests/test_atelier.py, à côté de ceux qui existent (TestLeLecteurEchangeEnPlace, TestLeLecteurEnFlux), dont ils reprennent la mise en place — le plan disait tests/test_ecoute.py, qui ne tient pas le lecteur — si faux : un déplacement.

40. Le niveau s'appelle « Niveau » (« Level »), pas « Sortie » comme l'écrit la conception : « Sortie » est déjà le nom d'une section de morceau, traduit « Outro », et une clé française n'a qu'une traduction — si faux : un mot à changer, et une clé à distinguer.

41. Des voyants plutôt que deux barres pleines — seize par rangée et un rouge, comme les pads de la machine ; le rouge ne dit pas « fort » mais « sature » : il ne s'allume qu'au-delà de la pleine échelle (1,001 pour qu'un son à 1,0 juste ne l'allume pas sur un arrondi), un morceau masterisé à −1 dB reste ambre — si faux : des seuils à déplacer.

42. Les voyants mesurent le son, pas le bouton : la crête est ramenée au niveau d'avant le « Volume d'aperçu » (divisée par lui) ; volume à zéro, rien ne sort et rien ne se lit — si faux : retirer une division.

43. La valeur écrite à côté des voyants est celle de la tranche de sortie de la console — le niveau court, en LUFS —, seulement dans l'atelier, seulement pendant l'écoute en direct, seulement quand le moteur en a une : jamais un tiret, jamais un chiffre d'une autre page — si faux : rien.

44. La minuterie du niveau tourne toujours (50 ms), comme celle du lien MIDI ; l'échelle ne se retrace que si un voyant change — au repos, rien n'est tracé (essayé) — si faux : la démarrer à la lecture.

45. La barre du haut a cinq paliers au lieu de quatre, dans l'ordre de la conception : les afficheurs (1), le nom (2), le texte du niveau (3), le mot de la pastille (4), puis l'écran — si faux : rien.

## Tâche 7 — la pastille du Deluge

46. Verte, la pastille dit « Deluge connecté », pas « Deluge branché » comme l'écrit la conception : dans toute l'application « branché » parle du câble et « connecté » des ports ouverts (son infobulle dit déjà « connecté »), et « Deluge branché » est le titre d'un groupe des réglages, traduit « Connected Deluge » — si faux : un mot.

47. Ce qui attend la carte s'écrit en ambre après le mot, et cède le premier quand la barre se serre (palier 3, avec le texte du niveau) ; l'écran de la carte le dit toujours, en capitales, comme avant — si faux : rien.

48. Débranchée, la pastille annonce quand même les fichiers qui attendent (« Deluge · 12 à envoyer ») : c'est le moment où il faut le savoir — si faux : une condition.

49. La pastille n'a pas de texte de bouton (text() reste vide) : son mot change avec l'état, le manuel ne peut pas le citer comme une commande ; elle a une infobulle et un nom accessible, qui suit le mot — si faux : rien.

## Tâche 8 — des surfaces, pas des cadres

50. Un panneau posé dans un autre panneau ne se peint pas non plus — la règle du chantier 1 (« plus de boîte dans une boîte ») valait pour les zones, elle vaut pour toutes les surfaces ; son titre et son filet d'or suffisent à le séparer — si faux : retirer « Card » de Card.SURFACES.

51. Un panneau dans un volet d'onglets se peint (le volet n'est ni un panneau ni une zone) : même ton, seul son filet se voit, et il sépare — regardé sur le mémo et le générateur — si faux : ajouter le volet aux surfaces.

52. La lueur du fond prend la couleur de la page affichée, dix pour cent au coin haut droit, plus rien aux trois quarts de la fenêtre : elle teinte sans éclairer, et redit où l'on est — la conception disait seulement « la lueur de la maquette » — si faux : une couleur fixe.

53. QTextBrowser (un texte qu'on lit) devient un creux sans cadre, y compris quand il a le curseur ; QTextEdit et QPlainTextEdit (où l'on écrit) gardent leur bord de champ — si faux : rien.

54. Le survol d'un panneau n'éclaircit plus rien (il éclaircissait sa bordure) : une surface n'a pas de bord — si faux : rien.

## Tâche 9 — l'accueil autour du parcours

55. L'accueil ne lit pas le brouillon et ne fait tourner aucun guide : il redit ce que l'atelier lui laisse ; au lancement, les lignes du ruban sont celles de la dernière séance (« 3 points sur 5 » même si la mesure est à refaire) — l'atelier les corrige dès qu'il rouvre le morceau — si faux : effacer les états de Mixer et Masteriser à la lecture de la fiche.

56. « d'où vient le morceau » n'est pas gardé dans la fiche : il se recompose du nom ou du genre, dans la langue affichée ; le rang de l'étape non plus : il se lit du nom de la vue, que la fiche gardait déjà — si faux : rien.

57. Sans morceau, la carte propose les deux départs et le ruban est caché ; les deux portes du dessous disent la même chose avec plus de mots (« Un nouveau morceau », « Continuer un morceau du Deluge ») : la carte est le début du parcours, les portes restent la liste de tous les gestes — si faux : retirer les deux portes quand la carte propose déjà.

58. Avec un morceau en cours, [Un nouveau morceau] ouvre l'étape Idée sans rien effacer : le morceau en cours n'est rangé parmi les brouillons qu'au moment de composer le suivant (comme avant) — si faux : rien.

59. Le treillis du guide est tracé dans la carte (SongCard), en haut à droite, estompé vers la gauche et vers le bas ; sa couleur est celle de l'étape où l'on en est, comme le titre de la carte — si faux : rien.

## Tâche 10 — chaque page dans sa nouvelle tenue

60. Les colonnes des rangées d'un kit se partagent la largeur à proportion (18, 34, 12, 12, 10, 14) plutôt que de suivre leur contenu : sous les polices de la plateforme d'essai, deux fois plus larges, « à la mesure du contenu » ne tenait pas ; un en-tête trop long s'abrège — si faux : une liste de parts.

61. Le plan demandait un essai par défaut « qui le montre » ; pour deux défauts de police (« Arpeggio », la phrase des Réglages) aucun essai ne peut les voir sous la plateforme d'essai : corrigés, regardés, dits ici — comme le plan le prévoit.

62. La rangée des tranches de la console défile de côté à 980 px (32 px) : voulu depuis le chantier 2 (neuf pistes ne tiennent pas, la rangée défile plutôt que de rétrécir les curseurs) — laissé ; si faux : des tranches plus étroites sous 1 100 px.

63. Deux réglages de la liste des anomalies (ResizeMode.Adjust, barre horizontale interdite) retirés : leur retrait ne faisait échouer aucun essai, et la barre interdite cachait le défaut au lieu de le corriger (la phrase était abrégée, son compte « (89) » perdu) — si faux : rien.

## Tâche 11 — les messages comptés

64. Le plan demandait, par module, un essai dans les deux nombres. Fait pour les modules dont le message se fait naître sans montage (scan, cardimport, cardsync, dxml, soundedit, settings, atelier) ; pour tous, trois essais lisent le code sans le jouer : aucun pluriel entre parenthèses (français et anglais), les deux gabarits d'un accord portent les mêmes marques, chaque accord reçoit autant de valeurs que son gabarit a de marques (244 accords lus) — un message qu'aucun essai ne fait naître ne peut plus tomber le jour où il s'affiche — si faux : des essais de plus, un par message.

65. Une phrase qui compte une seule chose s'accorde entière (plural, deux phrases complètes) : c'est ce qu'un traducteur attend ; une phrase qui compte plusieurs choses se compose de ses comptes (« Morceau composé : %s, %s, %s. ») — si faux : rien.

66. La seconde passe déborde le plan (qui ne visait que les parenthèses) : « 1 fichiers écrits », « Index : 1 échantillons » sont le même défaut, et se voyaient. Un essai garde la règle : un compte suivi d'un pluriel passe par counted ou plural, ou s'inscrit dans une liste de 37 textes au pluriel à bon droit (un plafond, un compte que la logique tient à deux, un numéro), avec sa raison ; la liste ne peut pas nommer un texte disparu — si faux : la liste à entretenir quand un de ces textes change.

67. Un texte gardé dans l'index avant ce chantier (« 70 '&' non échappé(s) corrigé(s) », « 1 rangées ») est accordé à l'affichage, dans les deux langues ; l'index n'est pas relu de force (PRESET_READER inchangé) — si faux : monter la version du lecteur, une relecture de toute la carte au prochain lancement.

68. « %d mes. », que l'anglais rendait « %d bar(s) » : le mot entier là où il y a la place (la liste des clips, le menu d'une case) ; dans l'en-tête étroit d'une section l'abréviation reste — « 8 mes. », « 8 bars » — et une seule mesure s'écrit « 1 mesure », « 1 bar » — si faux : un second dictionnaire de pluriels anglais pour les mots que le français n'accorde pas.

69. Un texte gardé ne compte pas zéro (« aucune rangée ») : l'anglais reconnaît le gabarit français et rendrait « 0 row » — si faux : une table de paires pour tr_stored.

## Tâche 12 — le manuel, autour du parcours

70. Les parties du manuel s'appellent « espace-accueil », « espace-studio », « espace-sons », « espace-deluge », « espace-reglages » (la clé de l'espace, précédée de « espace- » : « atelier » est déjà l'ancre du chapitre) ; les cinq ancres des parties d'avant (« creer », « bibliotheque », « relier », « entretien », « deluge ») disparaissent — aucun lien n'y menait ; les 178 ancres de chapitres et de sections du commit 01d158d sont toutes là, un essai en tient la liste — si faux : un lecteur dont le manuel s'était fermé sur une ouverture de partie le rouvre au début.

71. Chaque partie prend la couleur de la première page de son espace (ambre, rouge, violet, bleu, indigo) : l'ambre de l'accueil suit l'or de la prise en main — proches, mais c'est la couleur que l'application montre — si faux : une couleur par ligne @partie.

72. La figure de la fenêtre a onze repères, pas dix : le niveau de sortie a le sien, et l'ordre suit la lecture (la colonne, puis la barre de gauche à droite, le filet, l'en-tête, la barre d'état et son interrupteur) ; le tableau du manuel suit, un essai compare — si faux : rien.

73. Le menu Aide garde son entrée « Premiers pas » : c'est le mot qu'un nouveau venu cherche ; elle ouvre le chapitre du parcours — si faux : un libellé.

74. La figure « ecrans » n'est pas redessinée (le plan la citait) : l'écran n'a pas changé, ses trois états non plus — si faux : rien.

75. Dans la figure des espaces, les noms des pages sont en quinconce : « Échantillons » débordait de sa case et recouvrait « Générateur » (vu en PNG) — si faux : un corps plus petit, moins lisible une fois la figure réduite.

## Tâche 13 — le README, les documents

76. Une capture de l'étape Mixer s'ajoute aux trois du plan (mixer-fr.png, mixer-en.png) : le chantier 2 — mixer, masteriser — est ce que le README promet de neuf, et aucune des trois autres ne le montre — si faux : deux fichiers à retirer et une ligne du tableau d'images.

77. Les captures sont prises à 100 % vrai (QT_ENABLE_HIGHDPI_SCALING=0 et QT_FONT_DPI=96), sans carte ni index, sur un morceau composé sur place : rien de lui n'y paraît, et elles ne dépendent pas de l'échelle de son écran (125 %) — si faux : les captures ne montrent pas l'application telle qu'il la voit, à 125 % ; elles montrent celle d'un écran à 100 %.

78. La capture de l'atelier attend que le message de la composition quitte l'écran (14 s), celle du Mixer que le guide ait mesuré (30 s) : des attentes écrites en dur dans un outil qui ne sert qu'à refaire ces images — si faux : une capture prise trop tôt sur une machine plus lente, visible à l'œil ; relancer.

79. Le README garde ses sections d'installation, de construction et de licence telles quelles ; seul ce qui décrit l'interface change — si faux : rien.

## Tâche 14 — regarder, mesurer, consigner

80. La campagne de mutations passe après la relecture finale, pas avant comme l'écrit le plan : elle éprouve le code tel qu'il reste, correctifs de la relecture compris — si faux : rien.

81. La revue finale ne regarde pas les 228 images une à une : un programme les compare à celles de la tâche 10, déjà regardées (constats nouveaux ou disparus, part de chaque écran qui a changé), et je regarde celles qui ont changé plus une soixantaine — tout 980 × 640 en anglais simple, puis des écrans de chaque taille, de chaque niveau, SONG047, le manuel — si faux : un défaut de dessin de moins de 0,5 % d'un écran, dans une configuration que je n'ai pas regardée.

82. Les 1 671 mutations des chantiers 1 et 2 sont rejouées en entier, alors que le plan ne demandait que celles que ce chantier avait périmées : un essai mis d'accord avec un texte qui change peut ne plus rien garder (c'est ce que la revue venait de montrer), et seule la campagne le dit — une heure de calcul ; si faux : rien.

83. Deux mutations du chantier 2 (la largeur d'une tranche de console, 62 → 72 px) passaient : la colonne de 64 px rend 148 px à la page, des tranches de 72 px tiennent maintenant à 1 366 et à 1 440 px ; les essais gardent leur exigence (rien ne défile à ces tailles), les mutations vont à 92 px — les tranches, elles, restent à 62 px ; si faux : des tranches qu'on pourrait élargir de 10 px à ces tailles.

84. 24 mutations du chantier 1 visaient du code que le chantier 2 a récrit (périmées avant ce chantier, mutations_etat.py --depuis 01d158d ne les compte pas) : laissées telles quelles, les 1 348 mutations du chantier 2 couvrent ce qui les remplace — si faux : un correctif du chantier 1 repris au chantier 2 sans mutation à lui.

85. Une mutation du chantier 1 passait déjà au commit 01d158d (la tolérance d'un libellé de bouton du guide : le bouton, taillé depuis le chantier 2 sur son libellé en gras, garde deux points de marge — vérifié sur le code exporté, mutation_avant.py) : hors de ce chantier, mais un essai la reprend (test_un_libelle_qui_remplit_sa_place_s_ecrit_en_entier, deux mutations) — si faux : rien.

## Relecture finale

86. La liste des clips abrège (« 4 mes. », « 1 mesure »), le menu d'une case écrit « 4 mesures » en entier : la rangée est étroite, un menu ne l'est pas — avant la tâche 11 les deux abrégeaient ; si faux : un mot dans le menu.

87. Revenir à une page coûte un peu plus qu'avant (douze pages : 658 → 731 ms ; l'atelier 64 → 92 ms, parce que la fenêtre loge son lecteur et recalcule les paliers de la barre) : laissé, chaque page revient en moins de 0,1 s sauf l'accueil — si faux : garder en mémoire ce que la barre demande à chaque palier.

88. Les cinq points que la relecture devait viser (l'état de fenêtre d'avant ; une page ou un lecteur qui lève ; sans lecteur audio ; 980 × 640 en anglais et 1 920 px ; quitter l'atelier qui joue, fermer lecteur logé) ont chacun leur essai depuis leur tâche, et l'état de fenêtre de son registre a été ouvert pour de bon (window/rail = wide, window/page = Dashboard, pas de window/spaces : la fenêtre s'ouvre sur l'accueil) — rien à corriger ; si faux : rien.

## Points mineurs, laissés et notés

Sauf mention, aucun n'a été corrigé — à toi de dire lesquels le méritent.

* En anglais, à 980 px de large, la rangée des clips d'une batterie passe sur deux lignes et les commandes du clip demandent de défiler — déjà ainsi avant le chantier (relecture finale)
* Hors de l'atelier, à 1 440 px et plus, la barre du haut reste vide entre l'écran de la carte et le niveau de sortie (relecture finale)
* Revenir à l'accueil prend 0,2 s (201 ms, 180 avant le chantier) : il relit l'état de la carte à chaque visite (relecture finale)
* [Arrêter] dit « Lecture arrêtée. » même quand rien ne jouait — déjà ainsi avant le chantier (relecture finale)
* Un essai de la mise à jour pour macOS laisse un dossier « noctiluca-dmg-… » par passage dans le dossier temporaire (154 dossiers, 77 Ko depuis le 21 novembre) — d'avant ce chantier (relecture finale)
