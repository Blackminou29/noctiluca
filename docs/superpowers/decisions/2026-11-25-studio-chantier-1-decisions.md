# Le studio et son guide (chantier 1) — les décisions prises pour toi

**25 novembre 2026.** Tu as demandé d'écrire la conception puis de coder sans attendre, en
décidant à ta place. Voici **chaque décision prise pour toi** pendant le chantier, dans
l'ordre où elle l'a été : ce qui est décidé, pourquoi, et — après « si faux » — ce que cela
coûte si je me suis trompé. Chacune se reprend : dis-moi laquelle.

Source : le registre du chantier (`.superpowers/sdd/2026-11-25-studio-chantier-1/progress.md`,
hors de git) ; les mesures sont dans `REPRISE.md`, §3 unsexagies ; les contrats dans `SPEC.md`,
§4.59 et §5.40.

68 décisions, 6 points mineurs laissés.

## Avant de commencer

1. Travail dans la copie de travail de master, sans branche ni commit — les commits se font à la demande de l'utilisateur (mémoire sebastien-deluge-profil) ; les scripts task-start/task-done, qui reposent sur des commits, ne servent pas : le registre est tenu à la main — si faux : pas de point de retour git, d'où les instantanés du scratchpad.

## Tâche 1 — un morceau du Deluge garde ses sons

2. AtelierTrack.source (texte XML) du plan remplacé par preset.doc / kit.doc (DelugeDoc bâti sur l'élément du morceau) — songwriter._source_element s'en sert déjà, aucun champ neuf, les brouillons gardent leur format — si faux : rien, c'est un détail de représentation.

3. La cible « 0,5 dB » ne se juge pas sur les 22 autres : morceaux arrangés (le début de l'arrangement n'est pas la section 0 : SONG1, Nimp1) et écart d'équilibre kit/synthé entre les deux chemins d'écoute (ATELIER DOWNTEMPO : 7 dB ; render_pattern contre render_parts+kit_gain, sidechain et sortie maître absents de l'atelier) — pré-existant, reporté au chantier 2 où il ne restera qu'un chemin d'écoute — si faux : l'atelier garde un équilibre batterie/synthés différent de la page Morceaux jusque-là.

## Tâche 2 — l'écoute et l'écriture reprennent le son du morceau

4. daw.clip_sound applique désormais les conversions de version et lit l'arpégiateur du clip : l'écoute de la page Morceaux change pour les morceaux anciens (FM sans filtres : SONG049 +5,3 dB) et arpégés (Calm Down, Truc 1, SONG027…) — c'est ce que fait la machine en chargeant ; à vérifier sur elle — si faux : l'écoute des morceaux 3.x s'éloigne de la machine au lieu de s'en rapprocher.

5. to_song_spec écrit l'arpégiateur du son tel qu'on l'entend (arp=None) au lieu de l'éteindre d'office — un preset de la carte arpégé garde son arpège dans le morceau écrit — si faux : un preset arpégé choisi pour une partie déjà arpégée note par note arpège deux fois (mais on l'entend à l'écoute).

## Tâche 3 — retoucher dans une copie

6. Patch reprend les noms d'InsertPlan (source = l'original, rel = le fichier neuf, lines, error, ok, text()) au lieu du croquis du plan (rel = l'original) ; le nom du fichier se donne à plan(sd, project, name) et write(sd, patch, apply) ne le prend plus — l'écran traitera les deux plans pareil, et le plan montré dit déjà le nom — si faux : rien, détail d'interface interne.

7. La retouche porte aussi la longueur d'un clip (attribut length) : un clip doublé puis varié, ou une boucle plus courte qu'une mesure dont un tour diffère, s'allonge dans la copie — sans cela le geste le plus courant de l'étape Développer forçait une récriture — si faux : l'automation d'un clip rallongé n'est pas répétée sur la partie ajoutée (elle tient sa dernière valeur) ; à entendre sur la machine.

8. La mesure du plan (« 56 morceaux retouchés sans rien changer sortent identiques à l'octet ») est tenue sous une forme plus forte : sans changement il n'y a RIEN à écrire (plan lève ValueError), chaque note retrouvant son écriture — si faux : rien.

9. Régler la gamme ne touche ni yScroll ni inKeyMode des clips — la fenêtre d'un clip en mode gamme peut se trouver décalée d'au plus une octave sur la machine — si faux : il fait défiler ; à regarder lors de l'essai machine.

10. Un morceau officiel (3.x) reçoit sept modeNotes exactement (theory.deluge_mode_notes(official=True)), un communautaire la gamme telle quelle — si faux : une gamme de cinq notes réglée dans un morceau 3.0.4 y est écrite complétée par son mode parent.

## Tâche 4 — choisir l'écriture

11. writing_mode suit une table plus fidèle que celle de la conception §6.3 : « complete » porte AUSSI les retouches (la copie est retouchée par songpatch puis complétée par songinsert sur ces octets : songinsert.read_target(data=), atelier.insertion_plan) ; « rewrite » ne vient que pour ce que ni l'une ni l'autre ne savent dire (son, volume ou automation changés, piste, clip ou section du morceau retirés ou déplacés, case d'une section du morceau changée, section neuve avant celles du morceau, tempo, rangée absente d'un clip de kit) ou pour un ajout à un morceau d'avant c1.2.0 ; writing_notes(project) dit pourquoi — si faux : un morceau c1.2+ retouché ET complété sortirait d'une double preuve au lieu d'une récriture ; rien n'est perdu.

12. Un projet venu d'un morceau garde un relevé d'ouverture (Project.opened : tempo, gamme, pistes, clips, sections) et chaque clip son empreinte (AtelierClip.imprint) et ses rangées (AtelierClip.rows) ; un brouillon d'avant repart de ce qu'il porte (_adopt_origin) — si faux : un brouillon ancien dont la structure avait déjà été refaite passe pour « complete » au lieu de « rewrite », comme avant la refonte où l'utilisateur choisissait.

13. Les gardes « piste du morceau » sur le SON (edit_sound, set_track_volume, use_preset, use_kit) restent : le mixage d'un morceau du Deluge est l'affaire du chantier 2 — si faux : d'ici là le volume d'une piste venue du Deluge ne se règle pas dans l'atelier.

## Tâche 5 — le guide lit le morceau

14. Reading porte plus que le croquis du plan — declared, classes et decisions(), motif_of(), Chord — parce que les détecteurs en ont besoin ; Motif.notes sont les notes DÉPLACÉES d'une transposition, Motif.source l'original — si faux : rien, interface interne au paquet.

15. Le ton d'une gamme CHOISIE (tout sauf celle d'usine, do majeur) reste le sien tant que le ton entendu a les mêmes notes, et garde 0,10 d'avance sur tout autre ; sous la gamme d'usine, le ton entendu est le mode dont la tonique s'entend ; quand rien ne sort de la gamme réglée, le ton entendu en est un mode — si faux : un morceau qui module vraiment sous une gamme choisie voit sa modulation lue comme des notes hors du ton (à écouter) plutôt que comme un réglage.

16. « joué à la main » se mesure aux ATTAQUES hors d'une grille de triples croches et de triolets, pas aux durées — mesuré : toutes les attaques de sa carte sont calées par la machine (2 096 sur la double croche, 149 sur la triple), et les durées des morceaux composés ne sont pas rondes — si faux : un clip joué puis calé n'est pas dit « joué » ; rien n'en dépend pour lui.

17. Une figure transposée demande quatre notes, de deux hauteurs, reprises à 90 % des deux côtés — à trois notes ou 60 %, une basse qui marche et une fausse note dans un arpège passaient pour des figures — si faux : une figure de trois notes déplacée reste « à écouter ».

## Tâche 6 — le guide relève et juge

18. « la basse hors de l'accord » ne se relève que lorsqu'elle FROTTE (à un demi-ton d'une note d'un accord plaqué par une piste d'accords) sans être la fondamentale d'un accord plus grand — la règle de la conception relevait 69 fois, à tort, les nappes sans fondamentale que l'application compose — si faux : une basse simplement « à côté » de l'accord (à un ton) n'est pas signalée.

19. Registre = la basse au-dessus du médium seulement ; « deux pistes dans la même octave » est remis au chantier 2 (c'est du masquage, affaire de mixage) ; couture = la boucle qui se décale contre la mesure seulement (8 pas tournent rond), « note coupée par la fin du clip » non relevée ; structure = sections de 3, 5, 7, 9… mesures — si faux : ces cas restent muets au chantier 1.

20. Une note d'approche vaut à un demi-ton (par-dessus ou par-dessous) ou à un ton par-dessous, octave indifférente, sur le temps qui suit et plus fort qu'elle ; frotter = seconde mineure, septième majeure ou neuvième mineure (1, 11, 13 demi-tons) en même temps — si faux : une fausse note sur un 4e temps qui mène par hasard à la suivante passe pour une approche (dans le budget des 10 % manqués).

21. Les constats « voulu » d'un même procédé dans un clip sont réunis en un seul ; une note brève prise dans une figure rythmique ne donne aucun constat — si faux : moins de cartes vertes que de procédés.

## Tâche 7 — les corrections

22. Pour deux versions d'un même degré, la correction conseillée ramène dans le ton entendu la note qui en sort (« ton ») ; l'autre (« autre ») aligne l'autre piste — après quoi le ton change, et un réglage de gamme peut paraître — si faux : l'avis du guide penche du côté le moins joué ; les deux s'écoutent de toute façon.

## Tâche 8 — proposer la suite

23. Une partie proposée se compose dans le ton entendu SANS régler la gamme du projet (rendue après la composition) : régler la gamme reste un geste à part, que le constat « réglage » propose — si faux : après avoir gardé une basse proposée, la gamme du projet reste celle d'usine tant qu'il ne la règle pas ; les notes, elles, sont justes.

24. La « suite de quatre accords » (non détaillée par le plan) promène la boucle par degrés de la gamme dans une SECTION NEUVE, sans toucher aux clips d'origine ; les propositions portent le nom des accords obtenus — si faux : rien de détruit ; il retire la section.

## Tâche 9 — apprendre

25. Cinq « C est voulu » d'un même genre divisent par deux les DOUTES du détecteur (poids appliqué à ce qui plaide l'erreur), plancher 0,25 ; seul un constat « erreur » ou « à écouter » compte — si faux : après cinq contradictions, une erreur probable de ce genre devient « à écouter » au lieu de garder sa confiance divisée par deux.

## Tâche 10 — les pièces du studio

26. Les conseils du guide sont des cartes dorées « Proposition » dans la même liste que les constats (jusqu'à trois versions à écouter, puis [Garder « … »]) ; le pied « Ensuite : … » mène à l'étape suivante (nextRequested) au lieu du bouton [Proposer] de la maquette — un débutant voit d'un coup ce qui accroche, ce qui manque, et où aller — si faux : la colonne défile davantage quand trois parties manquent.

27. Sens des signaux du panneau — listenRequested(constat, clé) (« » = tel quel) ; adviceRequested(conseil, clé) = ÉCOUTER une proposition ; applyRequested(ident, clé) = garder, pour un constat comme pour un conseil ; écouter un constat choisit sa carte (selected) ; la correction gardée est celle conseillée puis la dernière écoutée ; un clic sur une étape du ruban DEMANDE (la page allume) — si faux : interface interne, rien pour lui.

28. Un constat « réglage » n'a pas d'écoutes (rien ne s'entend d'une gamme réglée), son bouton porte le nom de la correction ; un constat « voulu » a [Compris], qui le range dans ce morceau sans rien apprendre au guide ; les boutons dont le libellé vient de la musique (« Jouer Si », « Basse « pulsée » », « Garder « … » ») portent la propriété libelleLibre : le manuel cite la commande, pas chaque libellé — si faux : une commande au libellé changeant échappe au test du manuel.

29. Le panneau garde, d'un bilan au suivant, la carte choisie, la correction choisie et les raisons ouvertes (le guide se refait après chaque geste) ; il se replie en languette de 40 px (collapse_button, collapsedChanged) — si faux : rien.

## Tâche 11 — la grille du morceau

30. COL_W, ROW_H et HEAD_H se lisent sur la GRILLE (attributs d'instance qui suivent la largeur offerte et la hauteur de fenêtre), plus sur la classe ; LABEL_W passe à 184 ; un clic sur le NOM d'une piste la choisit (il la faisait taire) — le pad et la touche M font taire, S, le clic droit et Maj+clic isolent — si faux : qui avait l'habitude de cliquer le nom pour couper une piste clique désormais le pad ou M, à 20 px de là.

31. Le halo par case de la section choisie est remplacé par une bande derrière sa colonne (le halo, coupé au carré, déteignait sur le nom des pistes) ; un clip venu de la carte porte un coin clair au lieu d'un liseré pointillé (les notes s'y lisent) — si faux : affaire de goût, deux lignes à changer.

## Tâche 12 — le rouleau

32. Une note du fantôme hors de ce que montre le rouleau y est ramenée par octaves (elle garde son nom de note : c'est ce qu'il faut pour voir « Si contre Sib ») ; un fantôme plus court que le clip se répète, plus long il s'arrête avec lui — si faux : une basse montrée en fantôme deux octaves trop haut peut surprendre ; la légende de la page dira « en fantôme ».

33. La bande « Force » (une barre par note) est ajoutée sous la grille dès 200 px de haut, en lecture — le clic droit sur la note change toujours sa force ; elle est dans la maquette validée, pas dans le plan — si faux : 30 px de moins pour les notes dans une vue haute.

## Tâche 13 — la page en trois zones

34. Composer, reprendre un brouillon sans étape connue et ouvrir un morceau du Deluge mènent à l'étape Développer, volet Notes (avant : Sons, Sons, Structure) — c'est là que le guide lit le morceau et que la grille et le rouleau se répondent — si faux : un clic sur une autre étape.

35. La touche d'écoute de la barre joue la SECTION CHOISIE dans la grille (toutes les pistes qui s'entendent, en boucle si la boucle est allumée) ; « Écouter un extrait » — le passage le plus plein — disparaît ; Espace fait de même hors de l'étape Développer, où il joue le clip (Notes) ou le son (Son) — si faux : pour entendre le passage le plus plein, il clique sa section d'abord.

36. Une piste ajoutée joue d'office dans la section choisie (elle ne s'entendait nulle part) — reste un « complément » pour un morceau c1.2+ — si faux : il la retire de la case d'un clic à l'étape Structurer.

37. Plus de pied de page : [Composer le morceau] est en tête du plan de travail, « Étape précédente » disparaît (le ruban suffit), « Étape suivante » est au pied du guide ; l'aide de chaque étape est dans l'infobulle de son bouton — si faux : un débutant qui cherchait « Étape suivante » en bas la trouve dans le guide, replié dans une fenêtre étroite.

38. Les commandes de la page prennent la couleur de l'étape affichée (AtelierPage.color ; la feuille colorée est reposée à chaque changement d'étape) ; le plan de travail prend celle de la piste choisie à l'étape Développer ; la zone du morceau reste verte, la colonne de navigation garde le rouge de l'atelier — si faux : une constante à changer.

39. Sous 1 100 px de page le guide s'ouvre par-dessus le plan de travail (replié d'office) ; au-dessus il le pousse (ouvert d'office) ; chaque largeur retient son état pour la séance, pas dans les réglages — si faux : il rouvre le guide à chaque lancement dans une petite fenêtre.

40. Sous 640 px de haut de page, la grille du morceau serre ses rangées (28 px), n'en garantit que deux et perd sa ligne d'aide (l'infobulle la dit) ; le plan de travail garde 220 px — si faux : à 980×640 le rouleau demande de défiler.

41. Un clip de kit venu du Deluge montre dans la grille les rangées qu'il porte dans le morceau (AtelierClip.rows), sans les rangées de base ajoutées — un coup sur une autre rangée forcerait une récriture — si faux : pour ajouter un son absent du clip, il passe par un clip neuf.

## Tâche 14 — le guide branché

42. Le guide montre TOUS ses constats à toutes les étapes, et les conseils de l'étape affichée seulement (Développer, Structurer) ; le ruban porte l'état de chaque étape — si faux : un constat de structure se lit aussi à l'étape Développer.

43. Écouter un constat joue le PASSAGE où il est (guide.listen_span : deux à quatre mesures de la section où le clip sonne), toutes les pistes qui s'entendent, en boucle si la boucle est allumée, sans tête de lecture ni relance automatique ; écouter une proposition joue la section la plus pleine de la copie — sa première section pour une structure — si faux : pour une structure, l'écoute ne dit que l'entrée.

44. « C est voulu » est un geste que [Défaire] rend (la carte revient) ; le compte écrit dans guide.json, lui, reste — si faux : un « C est voulu » défait compte quand même pour un cinquième de demi-vie.

45. Le rouleau dore la tonique du ton ENTENDU par le guide (pas la gamme déclarée) dès qu'un bilan existe — sous une gamme d'usine, c'est sa vraie tonique qu'il voit ; après « Régler la gamme », les deux coïncident — si faux : le clavier et la gamme de l'étape Idée ne disent pas la même chose tant que le réglage n'est pas fait, et c'est ce que dit la carte « Réglage ».

46. Le bilan se refait dans le fil de l'interface (3 à 10 ms mesurés) : tout de suite à l'ouverture, au changement d'étape, à [Défaire] et après tout geste qui rafraîchit l'écran ; 300 ms après un geste de dessin — si faux : sur un morceau dix fois plus gros, un à-coup de 100 ms par geste.

## Tâche 15 — Idée, Mixer, Masteriser, Sortir

47. [Écrire le morceau] est la seule commande d'écriture : elle choisit d'office l'écriture la plus fidèle (atelier.writing_mode) et la dit avant d'écrire ; « Compléter le morceau » disparaît — si faux : il ne peut pas forcer une récriture complète d'un morceau qu'il n'a que retouché (il faudrait une commande avancée).

48. Un morceau de la carte ouvert sans rien y changer n'a « rien à écrire » : la commande le dit dans la barre d'état et n'écrit pas de copie identique — si faux : pour dupliquer un morceau tel quel, il passe par la page Morceaux.

49. Une section ajoutée AVANT la dernière d'un morceau de la carte le fait rebâtir (compléter ne sait ajouter qu'après) ; l'annonce le dit, avec la raison, avant le plan — si faux : il ajoute sa section à la fin puis la déplace… ce qui rebâtit aussi ; seul un compléteur plus savant y changerait quelque chose.

50. À l'étape Mixer, la tranche d'une piste MIDI ou CV et celle d'une piste venue du Deluge sont verrouillées (l'infobulle dit pourquoi) ; M et S restent ; le mixage des pistes du Deluge attend le moteur du chantier 2 — si faux : d'ici là, le niveau d'une piste du Deluge se règle sur la machine.

51. La première porte montre huit morceaux (RECENT_SONGS) et dit combien la carte en porte ; « Ouvrir un morceau du Deluge… » (menu Morceau) les montre tous — si faux : une constante.

52. L'étape Masteriser existe dès maintenant, avec un texte qui dit ce qui viendra et un bouton vers Sortir, plutôt que d'être cachée jusqu'au chantier 2 — les six étapes sont la forme validée ; si faux : une étape qui ne fait encore rien peut décevoir.

53. Dans le ruban, l'étape Idée d'un morceau composé porte le nom de son genre (« House · 123 BPM · La mineur »), celle d'un morceau de la carte son nom — si faux : un mot à changer dans advice.stage_status.

## Tâche 16 — aide, anglais, manuel

54. Ce que joue la touche d'écoute de la barre se dit dans le registre des explications (la page vide l'infobulle générique de la barre) : la section choisie, les accords sans morceau, et ce que fait Espace selon l'étape — si faux : une infobulle un peu longue.

55. En anglais, les six étapes se nomment Idea, Develop, Structure, Mix, Master, Release ; le plan de travail « workbench » ; « jeu calé » « quantised », « joué à la main » « played by hand » ; la page reste « Studio » — si faux : des mots à changer dans les catalogues et le manuel anglais, à faire relire par quelqu'un qui joue du Deluge en anglais.

56. Dans le manuel, l'ancre atelier-morceau désigne désormais la zone du morceau (la grille toujours en vue) ; l'étape Structurer prend atelier-structure ; ancres neuves atelier-guide, atelier-mixer, atelier-masteriser ; atelier-style, atelier-clips, atelier-sons, atelier-ecrire, atelier-completer gardent leur nom — si faux : un lien externe vers #atelier-morceau mène à la grille plutôt qu'à la structure.

57. « Ce qu'elle ne fait pas » ne dit plus « elle ne réécrit jamais un morceau » mais « elle ne remplace jamais un morceau » : l'atelier sait désormais rebâtir un morceau de la carte dans un fichier neuf, et le manuel dit ce qu'un morceau rebâti ne garde pas — si faux : rien, c'est ce que fait le code.

58. Le README et ses captures (« l'atelier en cinq étapes ») ne sont pas repris maintenant : ils décrivent la version publiée, et l'écran changera encore aux chantiers 2 et 3 — si faux : entre-temps le README d'une copie de travail non publiée décrit l'ancien écran.

## Tâche 17 — regarder, mesurer, consigner

59. Dans l'en-tête d'une section de la grille, le nom passe avant la durée : elle ne paraît que si chaque nom tient entier à côté de la sienne — toutes, ou aucune —, et l'infobulle dit les deux — trois sections « Boucl… » ne se distinguaient plus, puis « Intro 8 mes. » à côté d'une « Boucle A » nue se lisait comme un oubli — si faux : dans une grille de six sections la durée ne se lit qu'au survol.

60. Le ruban des étapes n'a plus de disposition en rangée : il donne à chaque étape la largeur de son nom, partage le reste entre les états, et ne rogne les noms — tous en proportion — que sous 700 px de page (français) — si faux : à 980 px l'état d'une étape s'abrège plus tôt qu'avant.

61. Le guide montre d'abord les constats de l'étape affichée, puis ce qu'elle propose, puis les constats des autres étapes (le plan disait : tous les constats, puis les conseils) — sur SONG047, à l'étape Structurer, la structure proposée passait sous le bord — si faux : à l'étape Structurer un constat de notes pressant se lit après la proposition.

62. Sous 680 px de haut de page, l'étape Mixer ne montre plus ses deux lignes d'explication (les infobulles des tranches les disent) ; une tranche tient en 150 px — si faux : dans une fenêtre basse, qui ne survole rien ne lit pas que l'égaliseur viendra.

63. Seules les phrases du guide sont accordées (plural) ; les messages « %d piste(s), %d clip(s) » de la barre d'état et de deux libellés du plan de travail — une vingtaine dans l'atelier, autant dans les autres pages, la convention de l'application depuis toujours — sont remis au chantier 3, pour être accordés d'un seul geste partout — si faux : le studio garde d'ici là des « (s) » visibles sous son écran refait.

## Tâche 18 — le guide devant de la musique publiée

64. L'étalonnage se fait sur « clean MIDI » (234 Mo) et non sur lmd_matched (1,4 Go) que nommait le plan : même origine, même musique, six fois moins à télécharger pour un échantillon de 300 fichiers — si faux : rien, l'échantillon se retire de l'un comme de l'autre.

65. Les seuils qui font une « erreur probable » de la note seule d'un morceau sage ne sont PAS relâchés : c'est le cas du débutant, et le banc l'exige ; seuls sont adoucis les morceaux qui sortent souvent du ton (langage), la note étrangère qui revient (couleur) et les grappes de notes brèves (ornements) — si faux : sur une chanson publiée, une note étrangère isolée reste dite « erreur probable » (une boucle calée sur cinq).

66. Dans un langage ou une couleur, l'erreur probable devient « à écouter » — pas « voulu » : la carte reste, avec ses écoutes ; un enregistrement maladroit à cinq fausses notes éparses y perd seulement l'étiquette — si faux : le panneau du guide reste long sur une musique très chromatique (sept « à écouter » par boucle publiée en moyenne).

67. Pas de règle d'appoggiature ni d'analyse des accords empruntés : elles auraient fait manquer au banc des demi-tons glissés (une fausse note « résout » souvent par hasard sur sa voisine) — si faux : ce sont les erreurs probables qui restent sur la musique publiée.

## Relecture finale

68. Un clip de plus de 256 notes se lit par passages — ses mesures coupées en deux jusqu'à 256 notes au plus, la mesure seule trop fournie n'étant pas comparée — plutôt que dans un fil à part ou avec un bouton [Relire] : aucun texte ni commande de plus, et les clips de 256 notes au plus (sa carte, le banc) se lisent comme avant — si faux : dans un très long clip, un motif qui enjambe deux passages n'est plus reconnu d'un seul tenant (deux décisions au lieu d'une : le guide y doute un peu moins, jamais plus).

## Points mineurs, laissés et notés

Trouvés à la relecture finale ; aucun n'a été corrigé — à toi de dire lesquels le méritent.

* fixes._for_register propose « Descendre la basse de 0 octaves » quand une note de la basse est sous do0 (octaves = min(…, plus grave // 12) = 0) : ne pas proposer la correction.
* Un détecteur ou un bâtisseur de corrections qui lèverait fait taire tout le guide (rempart global de _guide_now) et le panneau garde son dernier bilan ; aucun cas connu (56 morceaux de la carte, 66 du banc, 268 boucles publiées sans levée) : isoler chaque détecteur, et vider le panneau quand la lecture échoue.
* songinsert._write_new écrit directement le fichier neuf : une écriture interrompue (carte pleine, carte retirée) y laisse un morceau tronqué — jamais l'original ; écrire sous un nom provisoire puis renommer.
* La barre du morceau dit la gamme réglée (« Do majeur ») quand le ruban et le guide disent le ton entendu (« La dorien ») : voulu — le constat « réglage » les réunit —, mais trois mots pour deux choses sur un écran.
* « Ensuite : Structurer — 6 sections · 2 min 53 » passe sur deux lignes au pied d'un guide de 320 px.
* Les messages comptés de l'atelier gardent leurs « (s) » (barre d'état, résumé du clip, résumé des sections) — remis au chantier 3 (Ruling de la tâche 17).
