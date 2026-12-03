# Finir des deux côtés (chantier 4) — les décisions prises pour toi

**28 novembre 2026 et après.** Tu as demandé de commencer le chantier sans attendre ; j'ai
décidé à ta place, comme pour la refonte. Voici **chaque décision prise pour toi**, partie
par partie et dans l'ordre : ce qui est décidé, pourquoi, et — après « si faux » — ce que
cela coûte si je me suis trompé. Chacune se reprend : dis-moi laquelle. Rien de ce chantier
n'a été **vu à l'écran ni entendu par toi** : je ne regarde l'application qu'en image, et je
ne peux pas écouter.

Source : les registres du chantier (`.superpowers/sdd/2026-11-28-chantier-4…/progress.md`,
hors de git) ; les mesures sont dans `REPRISE.md`, §3 ; le contrat dans `SPEC.md` ; les
quatorze décisions de la conception, dans son §12 (`docs/superpowers/specs/
2026-11-28-chantier-4-finir-des-deux-cotes-design.md`).

Parties closes : A, B, C, D. 176 décisions, 20 points mineurs laissés.

## Partie A — le grand rouleau

### Avant de commencer

1. Quatre parties, un plan et un registre chacune (A le grand rouleau, B les lots, C le mixage du Deluge, D le master audio), chaque plan écrit juste avant d'être suivi — les parties C et D demandent des mesures que les parties A et B n'attendent pas — si faux : rien, l'ordre se change entre deux parties.

2. Comme pour la refonte, travail dans la copie de travail de master, sans branche ni commit (les commits se font à sa demande) ; le registre est tenu à la main (registre4.py a), un instantané par tâche (instantane.py c4a-tN) — si faux : rien de perdu, l'instantané tient lieu de point de retour.

3. La relecture de la conception par un « bâtisseur » neuf est faite par moi, sans sous-agent (il n'en a pas demandé) — si faux : une ambiguïté trouvée en codant, tranchée alors au registre.

4. L'éditeur de clip est une fenêtre à part, non modale, qui suit le clip choisi dans l'atelier (conception §4.2, §5.1) : c'est ce qu'il propose (« un pop-up »), elle se met en plein écran ou sur un second écran, et l'atelier reste en vue — si faux : la même vue, posée sur place.

5. Le raccourci de l'éditeur est F11 (« en grand ») ; Ctrl+G est pris par le générateur, et la conception disait d'abord Ctrl+Maj+G — si faux : une touche à changer.

6. Un clic sur une note la retire toujours ; c'est en la tirant qu'on la déplace, et par son bord droit qu'on la rallonge — les gestes d'avant ne changent pas de sens — si faux : un clic qui retire là où l'on voulait saisir.

7. Pas de sélection multiple, de copier-coller, de grille plus fine que la double croche, ni de repli sur la gamme dans cette partie (non-buts de la conception) — si faux : une partie de plus.

8. Les essais d'interface restent dans tests/test_ui.py (24 645 lignes) : son application Qt et ses remparts sont posés par son setUpModule, un second module d'interface devrait les partager — si faux : un fichier d'essais encore plus long.

### Tâche 1 — les notes se déplacent (le cœur)

9. (hauteur, case) désigne la note présente dans la case — celle qui y part, sinon celle qui y sonne encore —, pas « celle qui sonne à la case » au sens de accent_note (partie avant, pas finie) : une note partie à 2,37 pas se voit dans la case 2 et s'y attrape. Le plan disait « comme accent_note » — si faux : deux notes de même hauteur dans la même case (une finit, l'autre part), où l'on prend celle qui part.

10. Un déplacement vers le début ou la fin du clip garde l'écart de la note à la grille (2,37 → 0,37, pas 0) — si faux : rien d'audible, un groove conservé au bord.

11. Rallonger une note sur une piste à une voix s'arrête à la note suivante, sans rien retirer ; la déplacer retire ce qu'elle recouvre (comme en poser une) — si faux : un geste de rallonge qui efface des notes, ce que personne n'attend d'un bord tiré.

12. Un geste qui ne change rien (lâchée où elle était, même longueur) rend None : la page n'en fait pas un pas à défaire — si faux : rien.

### Tâche 2 — les gestes du rouleau

13. Le bord droit d'une note fait six pixels, un tiers de case au plus, et une note de moins de douze pixels n'en a pas — à 9 px le pas (le rouleau de l'atelier sur quatre mesures dans une fenêtre de 1 000 px), six pixels de bord prenaient une croche par le milieu de son second pas, et « tirer une note » la rallongeait (vu par l'essai de la page) — si faux : un bord plus difficile à viser dans une grille serrée, ce pour quoi l'éditeur existe.

14. Une note tirée puis ramenée à sa case ne bouge pas et ne s'efface pas ; seul un appui lâché sans être sorti de la case retire la note — si faux : rien.

15. La vue annonce un déplacement par la case où part la note et celle où elle doit partir (qui peut sortir du clip : le cœur l'y ramène) ; un clic sur une note hors grille désigne une case où l'ancienne règle la voit sonner, pour que la page la retire — si faux : rien de visible.

16. Un clic sur une case vide pose la note où l'on a appuyé, même si la souris a glissé d'une rangée avant de lâcher (avant : là où on lâchait) ; un appui commencé hors de la grille puis lâché dedans ne pose plus rien — si faux : un geste rare qui change de sens.

17. De deux barres de force au même endroit (un accord), on tient celle dont le sommet est le plus près de la souris — si faux : une barre d'accord qu'on n'attrape pas du premier coup.

### Tâche 3 — l'atelier branche les gestes

18. Une touche du clavier ou le nom d'une rangée n'interrompt pas une écoute du morceau en cours (clip, section, morceau entier) et le dit ; une note seule, elle, se laisse remplacer par la suivante — le lecteur audio est unique — si faux : il faut arrêter la boucle pour entendre une touche.

19. La force tirée ne se lit que si la bande des forces est là (rouleau d'au moins 222 px de haut, comme avant) : dans une fenêtre basse elle manque, et c'est l'éditeur qui la montre — si faux : rien.

20. Quand un geste est refusé, la page dit « ne peut pas se poser là » ou « ne peut pas aller plus loin » sans en dire la cause (une autre note de même hauteur, le bord du clip) — si faux : une phrase à préciser.

### Tâche 4 — le rouleau qui défile

21. Le mode défilant se choisit à la construction (ClipView(scrollable=True)), pas par set_scrollable comme l'écrivait le plan : la page n'allume ni n'éteint jamais ce mode sur une vue vivante, et l'éteindre demandait un code que rien n'emploie — si faux : une méthode à ajouter.

22. L'égalité des pixels du rouleau non défilant ne vit pas dans la suite (une empreinte d'image dépend de la plateforme : GitHub rend sous Ubuntu et macOS) ; elle est établie une fois par programme, contre le code de 33802ac exporté, et la suite garde un essai de comportement (test_sans_defilement_la_molette_passe_son_chemin, test_sans_defilement_un_pad_reste_carre) — si faux : un changement de tracé du rouleau de l'atelier que seul l'œil verrait.

23. Tant qu'on n'a pas défilé ou grossi soi-même, les notes du clip restent au milieu quand la vue change de taille (une fenêtre prend la sienne en plusieurs fois) ; dès qu'on a défilé, c'est sa place qu'on garde ; [Tout voir] et un autre clip remettent les notes au milieu — si faux : rien.

24. Hors de la vue, une note qu'on tire vise le bord de ce qu'on voit (et la vue défile sous elle), pas le bout du clavier ni la fin du clip — si faux : rien.

25. En mode défilant, peu de rangées de batterie remplissent la vue (elles ne restent pas à 34 px en laissant un vide), et un pas ne se trace jamais plus étroit que ce qui remplit la largeur — si faux : rien.

26. La tête de lecture fait avancer la vue dès qu'elle atteint les deux derniers pas visibles, par sauts (elle revient un dixième de largeur après le bord gauche), jamais pendant qu'on tient une note — si faux : un saut de vue au lieu d'un glissement.

### Tâche 5 — l'éditeur de clip

27. L'éditeur est une fenêtre de la fenêtre principale (elle reste devant elle, se réduit avec elle), comme « Deluge en direct » — si faux : une fenêtre indépendante, qu'on fait passer derrière.

28. [Agrandir] est un bouton de la rangée d'écoute du volet Notes (avec F11), pas un pad dessiné dans le coin du rouleau comme l'écrivait la conception : un bouton de la page s'explique, se cite dans le manuel et se replie avec la rangée — si faux : un geste de plus à apprendre.

29. Ctrl+Z, Ctrl+Y et Espace sont repris par la fenêtre de l'éditeur (ceux de l'atelier ne portent pas jusqu'à elle) ; F11 n'y fait rien — si faux : rien.

30. Pas de figure de l'éditeur dans le manuel : un tableau des gestes et deux paragraphes — si faux : une figure à dessiner.

### Relecture finale

31. Une barre de force attend elle aussi quatre pixels avant de suivre la souris (la bande fait 22 px pour cent crans : quatre pixels y valent dix-huit crans) ; pour un petit réglage on s'éloigne puis on revient — un clic sur une barre ne change plus rien, alors qu'un pixel de tremblement au milieu d'une barre haute divisait la force par deux — si faux : un réglage fin de force plus malaisé dans le petit rouleau, ce pour quoi l'éditeur existe.

32. Seul Espace devient un raccourci ; Échap, Ctrl+Z et Ctrl+Y restent des touches reçues par la fenêtre (un bouton ou une liste qui tient le clavier ne les prend pas pour lui, elles remontent) — si faux : une touche à passer en raccourci.

33. Un essai écrit pendant la relecture ([Défaire] et [Refaire] à l'ouverture de l'éditeur) passait du premier coup — la page les met déjà d'accord en montrant le clip — : retiré, il ne prouvait rien de plus que test_defaire_depuis_l_editeur — si faux : rien.

34. L'essai des explications visite désormais les fenêtres à part (TestChaqueCommandeSExplique._fenetres_a_part) et refuse un bloc d'explications qu'il ne visite pas : une fenêtre neuve qui s'explique doit s'y inscrire — si faux : un essai à compléter à chaque fenêtre neuve, ce qui est le but.

## Partie B — les lots

### Avant de commencer

35. Comme pour la partie A, travail dans la copie de travail de master, sans branche ni commit ; registre tenu à la main (registre4.py b), un instantané par tâche (instantane.py c4b-tN) — si faux : rien de perdu.

36. Le lot retouche le **texte** du fichier — les dix caractères de la valeur du volume, rien d'autre —, il ne relit ni ne récrit le fichier par le modèle (un aller-retour lecture/écriture n'est pas prouvé stable à l'octet, et 4 fichiers de sa carte ne sont pas de l'UTF-8 valide) ; la preuve se fait sur les octets — si faux : une forme de fichier que le relevé ne reconnaît pas, qui est alors laissée et dite.

37. Le décalage suit la loi exacte de la machine (le niveau va comme le carré du cran : cran × 10^(dB/40), getFinalParameterValueVolume), pas la table par paliers que son firmware emploie pour ses propres conversions (shiftVolumeByDB, dbIntervals : une approximation de cette même loi) — si faux : un écart de quelques centièmes de décibel avec ce que la machine ferait d'elle-même.

38. Un volume automatisé (une courbe) est laissé et dit, comme la conception le prévoit — le firmware, lui, sait décaler ses nœuds ; 9 valeurs sur 2 945 sur sa carte — si faux : dans un morceau, une piste automatisée ne suit pas les autres.

39. Dans un morceau, le lot prend le volume de chaque clip de synthé et de kit (soundParams, kitParams) et celui d'un instrument sans clip (instruments/…/defaultParams, lu dans le firmware : aucun sur sa carte) ; ni les rangées d'un kit, ni le volume du morceau, ni les pistes audio — si faux : un porteur de volume oublié, que le lot ne touche pas.

40. Un volume à zéro reste à zéro (un son muet ne se décale pas), et un volume déjà au cran 50 qu'on demande de monter est dit « déjà au maximum » sans être récrit — 117 presets et 21 kits de sa carte sont au cran 50 — si faux : rien.

41. À l'annulation, le fichier retrouve aussi sa date d'avant : une copie de travail qui n'avait pas encore envoyé le lot au Deluge n'a alors plus rien à envoyer — si faux : un envoi de trop, sans effet.

42. [Volume par lots…] passe par une fenêtre qui montre le plan (l'aperçu fichier par fichier) ; [Appliquer] vaut accord — pas de seconde question — ; l'annulation, elle, demande confirmation — si faux : une question à ajouter.

### Tâche 1 — la loi, le relevé, le plan

43. Le cran se convertit comme partout ailleurs dans l'application (fixedpoint.to_unit / from_unit, étendue 2^32 − 1) : un cran 40 écrit par l'application (0x4CCCCCCC) se relit 40,0, et « le même cran 40 » ne le récrit pas — ma première conversion (étendue 2^32) le récrivait pour rien — si faux : un cran affiché à un dix-millième près.

### Tâche 2 — écrire, prouver, revenir

44. Un lot ne laisse pas de .bak à côté des fichiers, que la case « Créer une copie .bak » soit cochée ou non : il peut toucher des centaines de fichiers, et garde chaque original hors de la carte, dans le dossier de l'application (lots/) ; le manuel le dit aux deux endroits qui parlent du .bak — si faux : des centaines de .bak à écrire sur la carte quand la case est cochée.

45. Les dix derniers lots sont gardés (KEPT = 10), les plus anciens effacés ; seul le dernier s'annule depuis la fenêtre — si faux : un nombre à changer.

46. L'index n'est pas refait après un lot : la liste ne montre pas le volume, et l'index ne tient d'un fichier que sa taille et sa date — le prochain parcours de la carte relira les fichiers touchés — si faux : rien de visible.

### Tâche 3 — la fenêtre

47. Les explications de la fenêtre sont des infobulles posées dans son code, pas un bloc du registre d'aide ; l'essai des explications la visite (aide.manquantes) — si faux : un bloc à écrire dans le registre.

### Tâche 4 — les pages

48. **les morceaux sont retirés du lot.** La conception (§6.1) les y mettait ; la règle de l'application — « un morceau n'est jamais réécrit », SPEC §0 et manuel, page Morceaux « qui ne modifie jamais un morceau » — l'interdit, et je ne l'ai vu qu'en écrivant le manuel. La page Morceaux n'a pas le bouton ; le cœur refuse d'écrire un lot de morceaux (PermissionError) ; le relevé, le plan et la fenêtre savent toujours les montrer (essayés, prouvés sur ses 56 morceaux) ; l'instantané c4b-avec-morceaux tient la version qui les écrivait. À te soumettre : les écrire en place avec la même preuve à l'octet, ou en écrire des versions numérotées neuves — si faux : une commande à rebrancher, une demi-heure.

49. L'écriture et l'annulation ont une boîte de progression avec son [Annuler] (neuf cents presets prennent huit secondes) ; le relevé, lui, tient en un tiers de seconde et n'en a pas. Arrêtée en chemin, l'écriture dit combien de fichiers sont récrits, et [Annuler le dernier lot] les remet — si faux : rien.

50. Une annulation arrêtée en chemin laisse le lot **à annuler**, et se reprend : la même commande remet le reste, et passe sans un mot les fichiers déjà tels qu'avant le lot. Avant, le lot était marqué annulé dès le premier fichier remis : le reste ne pouvait plus revenir par l'application — trouvé en préparant les mutations, essais d'abord (test_une_annulation_arretee_se_reprend, test_un_lot_deja_remis_mais_pas_marque_se_referme, vus échouer) — si faux : rejouer un lot déjà remis ne se plaint plus de fichiers « changés depuis le lot ».

51. La phrase du bilan ne propose [Annuler le dernier lot] que s'il y a eu écriture (tous les fichiers refusés : aucun lot n'est gardé, rien à annuler) — si faux : une phrase.

### Tâche 5 — le manuel

52. Le manuel prévient que [Écouter le kit] ne fait pas toujours entendre un écart de volume — l'écoute d'un kit entier ramène sa crête sous la saturation (un garde-fou de l'aperçu) ; sur la machine, l'écart s'applique (vérifié sur le gain du kit : −3,00 dB) — si faux : une phrase de trop.

### Relecture finale

53. Deux essais écrits pendant la relecture sont passés du premier coup — test_une_coupure_avant_l_ecriture_ne_gene_pas_l_annulation (l'ancien code n'écrivait pas la ligne en avance : rien à passer) et test_si_meme_la_mise_a_part_echoue_le_dossier_du_lot_reste (l'ancien code laissait déjà l'original sur place) ; je les garde : ils décrivent ce que le nouvel ordre d'écriture doit tenir, et les mutations prouvent qu'ils échouent quand la règle est retirée (mutations_c4b_t4 n° 56, mutations_c4b_t6 n° 19 à 21) — si faux : deux essais de trop.

54. 17 mutations de la tâche 2 ne retrouvaient plus leur texte après la restructuration de l'écriture : 9 sont remises sur le code d'aujourd'hui, 8 sont retirées parce que mutations_c4b_t6.py les remplace par de plus précises (le fichier de la tâche 2 passe de 80 à 73) ; une dix-huitième, sur le résumé, était périmée depuis la tâche 3 sans que je l'aie rejouée — si faux : rien, la campagne entière est rejouée à la clôture.

### La suite du 3 décembre — les morceaux, en place

55. C'est la seule réécriture d'un morceau que fait l'application, et elle est compatible avec la règle — la règle tient à ce qu'un aller-retour par le modèle n'est pas prouvé stable à l'octet ; le lot n'en fait pas (dix caractères pour dix, verify, original hors de la carte, undo) ; écrit dans batch.py, la page, SPEC §4.62 et §5.44, les deux manuels, la mémoire — si faux : un morceau que la preuve laisserait passer mal écrit ; l'original reste hors de la carte et l'annulation le remet.

56. Le bouton de la page Morceaux est au niveau avancé, comme sur Presets et Kits — une écriture de morceaux ne se propose pas au débutant — si faux : un clic sur le niveau avancé.

57. Un seul morceau choisi reste « la ligne où l'on est », comme pour les presets (règle de la partie B) ; c'est la question avant d'écrire qui protège — si faux : un clic sur « non », puis une recherche.

58. (laissé par le relecteur) attributs volume en double, morceaux d'avant le firmware 2.0 : comptés sur ses 56 morceaux (c4b_compte_morceaux.py), aucun — si faux : sur une autre carte, un tel morceau serait laissé ou réglé en partie.

## Partie C — le mixage est celui du Deluge

### Avant de commencer

59. Comme pour les parties A et B, travail dans la copie de travail de master, sans branche ni commit ; registre tenu à la main (registre4.py c), un instantané par tâche (instantane.py c4c-tN) — si faux : rien de perdu.

60. Le firmware se lit en v1.3.0 par git show, sans changer de branche dans son dépôt (l'arbre de travail de C:\Users\sebas\dfw\DelugeFirmware est sur la branche de la proposition #5276, basée sur main) — si faux : un calcul porté d'une version que sa machine ne tourne pas.

61. La tranche garde le niveau et la place en direct (en dB et de −1 à +1, comme aujourd'hui : un curseur ne recalcule rien, et ils se reportent dans le volume et le panoramique à l'écriture) ; tous les autres boutons deviennent le cran de la machine d'un réglage du son ou du kit, None voulant dire « tel que le son le porte » — si faux : rien, c'est la conception (§7.2).

62. Une même fonction (strip.applied) fait la copie réglée du son ou du kit pour l'écoute et pour l'écriture : il n'y a pas deux chemins à tenir d'accord — si faux : l'essai d'égalité (tâche 9) le montre.

63. Le compresseur d'un instrument et l'étage d'un kit (filtres, égaliseur, écho, envoi, place, pompe, compresseur) ne servent nulle part sur sa carte — mesuré : compressorThreshold toujours à 0, les 44 kits et les 79 kitParams de ses morceaux au neutre sauf le volume ; ils sont donc portés d'après la lecture du firmware v1.3.0 et le compresseur maître déjà vérifié contre la machine, sans mesure possible sur sa carte — si faux : un écart entre l'écoute et la machine sur ces réglages-là, à entendre par lui (ameliorations.md §5 le demandera).

64. Les réglages du morceau entier que la machine porte (compresseur maître, réverbération) entrent dans Master.deluge et se règlent à l'étape Masteriser sous « Sur le Deluge » ; le ton, la colle, la largeur et le limiteur d'aujourd'hui restent tels quels — ils ne sont que dans le fichier audio, et la partie D en fera le master audio — si faux : rien, la partie D reprend l'écran.

65. Un morceau entier ne garde pas en cache les voix de ses pistes (elles pèseraient autant que lui, 200 Mo par piste pour cinq minutes) : le cache à deux étages vaut pour une boucle ; sur un morceau entier, un réglage recalcule la piste, et l'attente est dite — si faux : un cache sur disque à ajouter.

### Tâche 1 — le compresseur d'un instrument

66. Le portage part d'une machine qui tournait déjà (gain établi, rattrapage er constant) alors que sur la machine un compresseur neuf monte de zéro en un tampon et lisse son rattrapage — comme le compresseur maître déjà porté ; l'écart tient dans les premières millisecondes d'un son — si faux : un fondu d'entrée de 3 ms à ajouter.

### Tâche 2 — l'étage d'un kit

67. Au neutre le son sec d'un kit égale l'ancien kit_gain, mais la réverbération de ses rangées suit le firmware (le volume du kit seul, f²/2) : −0,01 dB par rapport à l'écoute d'avant — si faux : rien d'audible.

68. La rampe de la pompe d'un kit garde la convention de _sound_chain (interpolée dans le bloc), pas l'extrapolation que le firmware fait dans processReverbSendAndVolume (lue par la fiche, non mesurée : sur un coup fort le gain y passerait sous zéro 2,9 ms) ; la question vaut aussi pour la pompe d'un synthé, déjà livrée — si faux : un essai sur la machine (un kit qui pompe, exporté) trancherait, à lui proposer.

69. Un kit dont le fichier ne dit pas son volume prend le défaut du firmware (0, soit −6 dB), pas 0x3504F334 ; tous les kits de sa carte et tous ceux que l'application écrit le disent — si faux : rien sur sa carte.

70. Le pompage de la réverbération reste traité piste par piste (sur la machine il est global au morceau : la réverbération suit le son ou le kit le plus réverbéré) ; régler la pompe d'une piste ne change donc pas, à l'écoute, le retour des autres — si faux : un écart d'écoute sur la réverbération des autres pistes d'un morceau qui pompe, à dire dans le manuel.

71. Négligés, et dits dans le code : les filtres, la réduction et le mod FX arrêtés après la dernière rangée (la queue de l'écho du kit sort non filtrée sur la machine), pitchAdjust (absent de sa carte), le stutter, le grain, syncType, l'automation de l'étage — si faux : des écarts sur des réglages qu'aucun de ses kits ne porte.

72. Les aperçus de la page Kits et du séquenceur de pas (render_kit, render_pattern) gardent kit_gain — le volume seul — : ils ne font entendre qu'un kit de la carte, dont l'étage est au neutre — si faux : un kit dont l'étage est réglé sonnerait sans ses effets dans la page Kits.

### Tâche 3 — la tranche règle la machine

73. Les réglages de machine vont dans un sous-objet ajouté, Strip.deluge (mixer.DelugeStrip, tout à None = « tel que le son le porte »), au lieu de remplacer les champs de Strip comme le plan l'écrivait — les anciens champs (comp, duck, reverb, echo, de 0 à 1) portent les mêmes noms et servent encore au moteur, à la console et au guide jusqu'aux tâches 4, 7 et 10 ; la suite reste verte tâche après tâche — si faux : un renommage de plus à la fin (Strip.deluge.hpf au lieu de Strip.hpf), rien d'audible.

74. Applied ne pose que ce qui change (changes) : un réglage que le son porte déjà au cran voulu garde sa valeur exacte, plus fine que le cran — si faux : aucun écart, la machine montre le même cran.

75. L'égaliseur se règle de −25 à +25 (grave, aigu et leurs fréquences), comme la page Synthés le montre déjà, pas de 0 à 50 — si faux : la machine montre peut-être 0–50 dans son menu ; à vérifier sur l'écran du Deluge, c'est un affichage, pas une valeur.

76. pump_ready(project) quitte cette tâche pour la tâche 8, qui le consomme et a le projet en main — si faux : rien, la fonction n'a pas encore d'appelant.

77. Describe ne dit rien (chaîne vide) pour un seuil, une pompe, une réverbération ou un écho allumés : le cran est l'unité de la machine, aucune grandeur physique honnête ne s'en déduit sans le signal — si faux : un bouton sans légende à ces crans.

### Tâche 4 — l'écoute passe par le calcul

78. La seconde moitié de la tâche (le moteur réduit au niveau et à la place, Mix.space et Meters.returns retirés, mixdsp allégé) part après les tâches 7 et 10, dans une étape à elle (« le studio d'avant s'en va ») — la console, le guide et la page de l'atelier règlent encore les anciens boutons (83 occurrences dans 12 fichiers) ; les retirer avant les rendrait inertes et la suite rouge pendant six tâches — si faux : pendant ces tâches, les deux jeux de réglages coexistent ; les nouveaux sont à None par défaut, rien ne s'entend en double tant que la console ne les règle pas.

79. La copie d'un kit (strip._copy) ne recopie que l'étage — réglages, compresseur, liste des rangées — et garde les sons des rangées de l'original ; pump_source remplace la rangée qu'il arme par une copie — recopier 40 rangées et leurs documents à chaque écoute coûtait sans rien changer — si faux : un code qui modifierait une rangée de la copie toucherait l'original ; aucun ne le fait.

### Tâche 5 — le cache à deux étages

80. Les voix gardées restent en double précision (88 Mo de plus pour sa boucle de 8 mesures, 250 Mo en tout) — en simple précision le son repris différerait d'un rendu complet, et l'essai « au bit » est ce qui prouve que l'écoute est le calcul — si faux : 44 Mo de mémoire en trop pour une boucle ; le cache ne s'accumule pas d'une section à l'autre (mêmes clés).

81. La vue des voix (_voice_view) retire le volume d'un preset — son volume post-effets — et les câbles vers les destinations d'effets ; la place (pan) y reste, la voix la lit quand elle est câblée ou automatisée — si faux : un réglage de place refait les voix pour rien ; la place est un réglage du moteur, pas de la tranche.

### Tâche 6 — le master du Deluge

82. L'écoute joue désormais chaque morceau de la carte avec SA réverbération — 45 de ses 56 morceaux sont en Freeverb, que l'application rendait en Mutable 30/36 ; ils ne sonnent donc plus « comme avant ce chantier » mais comme la machine (le firmware tranche : song.cpp l.1445-1447) — si faux : rien, c'est le calcul du firmware ; à écouter sur la machine.

83. Ce que le morceau porte vit dans Mix.song, hors de Mix.neutral — le moteur, l'export, la mesure et la recherche du niveau le reçoivent sans changer dix signatures — si faux : un réglage « fantôme » ; aucun, neutral ne le regarde pas et la console ne le change pas.

84. Un morceau écrit porte toujours ce que le morceau d'origine porte (réverbération, sa pompe, compresseur maître) ; ce que la sortie y change ne s'écrit que si le mixage se reporte, comme les tranches (conception §7.5) — si faux : sans report, un morceau rebâti garde sa réverbération d'origine au lieu de celle d'un morceau neuf : c'était une perte avant ce chantier.

85. La pompe de la réverbération du morceau est élue sur tout le passage (render.reverb_pump, fiche_pompe_reverb.md, lue au firmware v1.3.0 par un agent indépendant) et chaque piste rendue seule suit la même courbe — la réverbération est linéaire, la somme des pistes est la réverbération unique de la machine, et le cache par piste tient ; le plan ne la prévoyait pas, la contre-lecture l'avait signalée (OUBLI 127, 129) — si faux : seule la pompe du retour change ; une piste élue n'est que parmi celles du passage, pas parmi les pistes muettes d'une section.

86. La page Morceaux (daw.py) garde l'élection par rendu (chaque rendu choisit parmi ses propres sons ; un kit parmi son étage et ses rangées) — son rendu est clip par clip, l'élection globale y demanderait le son de chaque piste à chaque instant — si faux : un retour de réverbération qui pompe autrement que sur la machine dans la page Morceaux ; à reprendre (ameliorations.md).

87. Un son chargé sans compressorShape prend la forme 2147483647 (sound.cpp l.3299, vérifié moi-même en v1.3.0) au lieu de −601295438 — écart d'avant ce chantier dans _sidechain_source ; aucun des 912 presets de sa carte ne manque de compressorShape, les sons de l'application l'écrivent — si faux : rien d'audible sur ses fichiers.

88. Le mode manuel de la pompe de la réverbération (volume du <compressor> de <reverb> positif ou nul) prend l'attaque, la relâche et le calage du fichier tels quels — aucun de ses morceaux ne s'en sert, rien n'est mesuré — si faux : un retour qui pompe à une autre vitesse ; à vérifier sur la machine si un morceau s'en sert un jour.

89. Le volume du morceau (songParams volume, référence du seuil du compresseur maître) n'entre pas dans Mix.song — ses 56 morceaux et les morceaux écrits sont au défaut 0x3504F334 — si faux : un seuil de colle décalé pour un morceau dont le volume a été changé sur la machine.

90. Les essais du plan (test_la_colle_resserre_la_sortie, test_la_taille_allonge_la_queue, test_un_morceau_de_la_carte_garde_les_siens, test_ils_s_ecrivent_dans_le_morceau) vivent dans tests/test_maitre.py, avec ceux du module, plutôt que dans test_mixer et test_core — si faux : rien.

### Tâche 7 — la console règle la machine

91. « Sur le Deluge » vit sous l'équilibre, à l'étape Masteriser, plutôt que dans un volet à lui — sous le master l'étape défilait de 74 px à 1 440 × 900 en avancé, à côté elle débordait de 124 px en largeur à 980 ; sous l'équilibre, ses boutons se rangent sur la largeur de la colonne et le spectre cède sa hauteur ; la partie D en fera un volet — si faux : une place à revoir quand le master audio arrivera.

92. La pompe d'une batterie se règle (la machine baisse un kit avec son propre coup) ; seul un morceau sans batterie la verrouille — avant, le studio la verrouillait pour la batterie qui « commande » la pompe — si faux : rien, c'est ce que fait le firmware ; à écouter sur la machine.

93. La mise en page des boutons sous la tranche : le cran nu pour les envois, la compression et la pompe, « cran · sens » pour le passe-haut et l'égaliseur, l'unité seule pour les boutons avancés du compresseur et le temps de l'écho (54 px de large : une dizaine de caractères) ; tout est dans l'infobulle — si faux : un mot à retoucher au rendu des écrans.

94. Le compresseur maître se règle en direct dans le moteur (OutputStage.set) ; la taille, l'amortissement et la largeur de la réverbération recalculent les pistes — si faux : un réglage de réverbération qu'on entend une boucle plus tard.

### Tâche 8 — l'écriture reporte tout

95. La tâche 8 passe avant la tâche 7 — son cœur ne dépend pas de la console, et un agent cartographiait la console en même temps (carte_console.md) — si faux : rien, les deux tâches ne partagent que Strip.deluge.

96. Un morceau de la carte dont le mixage est à reporter est rebâti dès que la case est cochée (conception §7.5), et la case est cochée d'office ; deux essais de l'interface disaient l'ancienne règle (« une copie retouchée ne reporte rien ») et ont été récrits — si faux : un morceau de la carte rebâti perd ce que l'atelier ne lit pas (son arrangement en mode arrangeur) ; le plan le dit, l'original reste, et décocher garde l'écriture d'avant.

97. Les essais de l'écriture vivent dans tests/test_tranche.py (TestLaTrancheSEcrit), avec ceux de la tranche, plutôt que dans tests/test_atelier.py — si faux : rien.

### Tâche 9 — l'écoute est le morceau écrit

98. L'égalité se juge sur le niveau et le spectre (trois bandes), pas sur la forme d'onde — deux rendus des mêmes notes n'ont pas les mêmes phases de départ quand la graine de la voix diffère, et la machine elle-même n'en joue jamais deux pareilles — si faux : un écart de phase entre l'écoute et le relu passerait ; il ne s'entend pas.

99. Les essais d'égalité vivent dans tests/test_tranche.py, avec ceux de la tranche, plutôt que dans tests/test_atelier.py — si faux : rien.

### Tâche 10 — le guide parle la machine

100. La loi de la pompe du guide reste celle de la machine (coup plein), au prix de propositions répétées (+12 crans) — une seule mesure ne fonde pas une loi nouvelle ; à reprendre sur plus de morceaux (ameliorations.md) — si faux : il faut deux ou trois clics « La pompe » au lieu d'un, et la pompe finit plus profonde que nécessaire.

101. Les seuils de l'espace en crans (envoi 8, écho 12, « tout baigne » au-delà de 30) ne sont pas repassés au banc — aucun des 66 morceaux composés n'est sec (leurs presets portent réverbération et écho : 0 point « espace » au départ) ni noyé — si faux : un morceau sec ou noyé de la carte recevrait un envoi ou une moitié mal dosés ; ils s'écoutent avant d'être gardés.

102. Dans les essais du guide, les pistes de synthèse jouent les réglages de la machine par l'ancien studio du moteur (comme_la_machine) — c'est le modèle même dont le guide tire ses propositions ; quand le studio d'avant s'en ira, ce double devra filtrer les tableaux lui-même — si faux : un essai qui passerait sans que la machine fasse ce que le modèle dit ; le banc et les essais d'égalité (tâche 9) jugent sur le vrai calcul.

### Tâche 11 — les brouillons d'avant

103. Un brouillon d'avant reçoit, pour ce que le morceau porte, celui d'un morceau neuf — même venu de la carte, il ne relit pas le fichier du morceau (load_draft n'a pas la carte) — si faux : un brouillon d'un morceau Freeverb de la carte s'écoute en Mutable jusqu'à ce qu'on le rouvre depuis la carte ; à reprendre (ameliorations.md).

104. Les envois d'avant (0 à 1, retours de l'ordinateur) se convertissent par les équivalences du guide d'avant (0,1 ≈ cran 8, 0,25 ≈ cran 12) — rien de mesuré n'y répond mieux : le retour du studio et l'envoi de la machine ne sont pas la même chose — si faux : un brouillon rouvert sonne plus ou moins réverbéré qu'avant ; le guide le dit, à l'écoute de juger.

### Le nettoyage — le studio d'avant s'en va

105. La pompe du Deluge vit dans le calcul du son — la mesure du guide lisait donc le niveau d'une piste APRÈS sa pompe, ce que la décision 107 du chantier 2 avait interdit (va-et-vient de « l'équilibre » et du recouvrement) — rétabli : atelier.unpumped_tracks rend une seconde fois, sans pompe, les seules pistes qui pompent (voix et rangées reprises du cache de l'écoute, le reste rangé à part sous « sans-pompe# » par _Unpumped), atelier.measure_mix passe ces pistes à mixanalysis.measure(unducked=…), qui ajoute au niveau lu l'écart mesuré entre les deux rendus bruts ; la page appelle measure_mix — mesuré (c4c_mesure_pompe_niveau.py, mesure_pompe_niveau.txt) : sur la basse du projet d'essai house, la pompe à 10/25/45/50 retire 0,04/0,09/0,12/0,13 dB au niveau lu, rendu identique d'une fois à l'autre, sans pompe la basse vaut au millième celle d'avant — la pompe du Deluge creuse fort mais peu de temps ; l'écart compte sur les pompes profondes (les kits detroit du banc retiraient 3 à 6 dB) — si faux : un rendu d'effets de plus par piste pompée à chaque mesure du guide (ses voix viennent du cache).

106. Mixdsp perd ce que la spécification (ligne 410) fait partir — la pompe, la réverbération, l'écho du studio — et ce que plus rien n'appelait : l'égaliseur à quatre bandes d'une tranche (strip_eq) et le bouton de compression d'une tranche (comp_settings, COMP_ATTACK/RELEASE_MS) ; les biquads (plateaux, cloche, passe-haut), le compresseur et la colle restent pour la sortie et le master audio (partie D) — le double d'essai de la pompe passe dans tests/aides_mix.py (cle_grave, pompe : la boucle d'avant, au niveau du module pour que numba la garde) ; tests/test_mixdsp.py perd TestLaPompe, TestLaReverberation, TestLEcho et les deux essais du bouton de compression, ceux de l'égaliseur passent sur une cascade de biquads — si faux : la partie D devra réécrire une réverbération si elle en veut une.

107. Les classes de réglages (DelugeStrip, Strip, DelugeMaster, Master, Mix) refusent tout attribut qui n'est pas un de leurs champs (mixer._OnlyFields) — une tranche acceptait en silence « .reverb = 0,3 », « .duck », « .low_cut », « .space » : vingt-trois essais du cœur réglaient ainsi des champs disparus et passaient sans rien vérifier ; pickle et deepcopy restaurent par __dict__, les brouillons d'avant se relisent encore (TestUnBrouillonDAvant) ; aucun chemin de l'application n'en posait (interface : 1 177 réussis avec le garde) — essai test_un_reglage_inconnu_ne_passe_pas_en_silence, vu échouer ; les essais morts portés sur strip.deluge / master.deluge ou récrits (test_mixer : le brouillon et la copie, regarder passer chaque tranche, par tranches ou d'un seul tenant, la boucle calculée d'avance, sans numba, sans clic ; test_atelier : la console réglée de l'export, les pistes mixées, le report au neutre — le mastering audio seul ; test_mixguide : le mélange sans histoire) — si faux : un code qui posait un attribut privé sur une tranche lèverait (aucun aujourd'hui).

### Relecture finale

108. L'alignement de la graine dans l'écriture de la version complétée n'a pas d'essai à lui (il faudrait un morceau de la carte complété d'un synthé sans preset) — si faux : rien, c'est la même ligne que dans to_song_spec.

109. Mineur 7 (l'écoute arrondit les notes d'un morceau de la carte au tic du morceau écrit, 24 par double croche) laissé — mesuré sur sa carte (copie fantôme, lecture seule) : 45 morceaux en magnitude 1, 11 en magnitude 2, aucun plus fin : l'arrondi y est exact — si faux : un morceau d'une magnitude 3 s'entendrait décalé d'un 48e de double croche au plus.

110. L'envoi au morceau entier refait toutes les pistes (4,6 s sur 13 mesures ; une minute peut-être sur quatre minutes) — gardé : l'élection de la pompe de la réverbération est ce que fait le firmware, et le volet dit que la piste se recalcule ; noté dans ameliorations.md (n'inclure la pompe de la réverbération dans l'empreinte que des pistes qui lui envoient, ou garder les voix d'un morceau entier sur le disque) — si faux : une attente longue sur un long morceau, dite mais pas chiffrée.

## Partie D — deux masterings, le Deluge et le fichier audio

### Avant de commencer

111. La cible de couleur du guide reste −5 dB/décade, tolérance 3 — ses morceaux longs (−6,3 médiane) y tiennent, les boucles courtes plus sombres sont souvent partielles — si faux : l'assistant éclaircit trop ou trop peu ; le morceau de référence, quand il en choisit un, remplace la cible.

112. AudioMaster est une dataclass à part dans Master (spec §9) ; le ton, la colle, la largeur, le niveau poussé et le plafond y passent, et un brouillon d'avant est converti (le ton → les deux plateaux de l'égaliseur à 250 Hz et 4 kHz, ∓3·t et ±3·t : la bascule d'avant, exactement) — si faux : des essais et des gestes à porter, que le garde _OnlyFields fait lever.

113. L'égaliseur du master a, par défaut, un plateau grave à 200 Hz, deux cloches à 500 Hz et 2,5 kHz (Q 0,7), un plateau aigu à 5 kHz ; l'assistant choisit les gains par la réponse calculée (response_db), quelles que soient les fréquences — si faux : des fréquences à déplacer, sans rien d'autre à changer.

114. L'écoute « Deluge | Fichier » est un état de la page (pas du projet), « Fichier » par défaut (le son d'aujourd'hui) ; l'onglet du master qu'on regarde la règle, l'interrupteur la redit aux étapes Mixer, Masteriser et Sortir — si faux : un état à garder dans le brouillon.

115. L'écoute « Deluge » est la sortie de la machine écrêtée à la pleine échelle, sans limiteur ni rien de la chaîne, quelle que soit la couleur choisie pour le fichier — si faux : rien, c'est ce que joue la machine.

116. La chaleur est une saturation douce sans suréchantillonnage (y = x + a·(tanh(kx)/k − x)) ; le repliement se mesure à la tâche 1 — si faux : un suréchantillonnage à ajouter.

### Tâche 1 — les blocs du master audio

117. La chaleur reste sans suréchantillonnage (mesure ci-dessus) ; noté dans ameliorations.md (un suréchantillonnage ×2 par filtres IIR) — si faux : un aigu fort, chauffé à fond, replie un peu sous 20 kHz.

118. Le compresseur à trois bandes se compose dans le moteur (tâche 2) avec split3 + compress_block, comme la colle aujourd'hui ; ses temps par bande (attaque 30/15/5 ms, relâche 250/150/80 ms) y sont des constantes nommées — si faux : rien, un bloc à déplacer.

### Tâche 2 — le master du fichier dans le moteur

119. L'ordre de la chaîne du fichier — marge, sortie du Deluge (si la couleur de la machine est choisie), nettoyer, égaliser, trois bandes, colle, chaleur, largeur, limiteur : la dynamique serre ce que l'égaliseur a fait, la chaleur vient après les compresseurs pour que ses harmoniques ne les fassent pas pomper — si faux : un ordre à changer dans _chain, aucun réglage ni brouillon à reprendre.

120. Chaque bande de la dynamique se règle contre le niveau fort du mélange moins la part qu'un spectre à −5 dB/décade lui donne (BAND_OFFSETS_DB = −1,5 / −6,3 / −12,2 dB, grave sous 200 Hz, aigu au-dessus de 2,5 kHz) ; attaques 30/15/5 ms, relâches 250/150/80 ms — si faux : au même bouton, une bande serre plus ou moins que les autres ; l'assistant (tâche 4) mesure ce qu'il propose, il le verra.

121. L'écoute « deluge » écrête à la pleine échelle et la crête se lit avant l'écrêtage, pour que la saturation se voie au vumètre — si faux : rien, la machine écrête de même.

122. tone() arrondit à six décimales (le ton relu d'une bascule tombait à 0,30000000000000004 et l'écran affichait un écart) — si faux : rien d'audible.

### Tâche 3 — ce que la chaîne mesure

123. Les parts sous une fréquence se lisent par des passe-bas de Butterworth d'ordre 8 (48 dB/oct), complémentaires en puissance : au-dessus, c'est le tout moins le dessous — à l'ordre 4, une basse à 80 Hz laissait 4 % de son énergie au-dessus de 120 Hz (le côté lu 46,5 % pour 50 %) — si faux : rien, la mesure est un peu plus lente.

124. Les trois bandes de la mesure d'entrée sont coupées à 200 Hz et 2,5 kHz, fixes (les réglages d'origine de la dynamique), dans le mono — la mesure ne dépend pas de la chaîne — si faux : quand on déplace les coupures (niveau avancé), l'assistant lit ses bandes un peu à côté.

125. Le niveau fort d'une bande est le 95e centile de ses fenêtres de 400 ms (porte : 40 dB sous la plus forte ; la plage, 95e moins 10e centile, 0 à moins de trois fenêtres) — un éclat seul ne fait pas le niveau — si faux : l'assistant règle un compresseur sur un niveau un peu bas.

126. La corrélation du silence vaut 1 (rien n'y diffère), celle d'une voie muette 0 — l'assistant ne resserre pas un silence — si faux : rien.

127. machine_peak est toujours la crête de la sortie du Deluge, avant l'écrêtage : quand le fichier part du mélange net, la mesure fait tourner une seconde sortie du Deluge à part (Engine._stages « side », jamais à l'écoute) — le point « la sortie » du guide juge la machine, pas la couleur du fichier — si faux : rien, une mesure un peu plus lente dans ce cas.

128. Le niveau par section se mesure aussi à la sortie (SongMeasure.sections) — le ruban du niveau dans le temps (tâche 6) compare le fichier à sa destination, un niveau de sortie ; une fenêtre sous la porte absolue (−70 LUFS) est du silence (la traîne d'un filtre lisait −72,8 LUFS) ; la dernière section s'arrête à la fin des pistes — si faux : rien.

129. reach_target mesure sans l'entrée (inputs=False) : il ne lit que le niveau — si faux : rien.

### Tâche 4 — l'assistant

130. L'assistant lit l'entrée de la chaîne pour nettoyer, égaliser, la dynamique et la largeur, et la sortie pour le niveau — le proposer d'après ce qui sort le ferait courir après ses propres réglages — si faux : rien, c'est ce que le plan voulait.

131. « ok » veut dire rien à faire, ou déjà réglé (nettoyer : le réglage atteint la proposition ; l'égaliseur d'aujourd'hui ramène la pente dans la tolérance sans bosse ; un bouton de bande ouvert à la moitié de la proposition au moins ; la largeur à mi-chemin) ; la proposition reste ce que les mesures demandent ({} quand rien) — si faux : un module coché trop tôt ou trop tard.

132. La colle et la chaleur ne sont pas des corrections : advise ne les propose jamais ; propose donne à chaque force les siennes (colle 0 / 0,2 / 0,4 ; chaleur 0,25 en « appuyé ») — un morceau équilibré, proposé « équilibré », reçoit 0,2 de colle ; l'essai « reste au neutre » vérifie les modules qui corrigent — si faux : une colle légère sur un morceau qui n'en demandait pas.

133. Écart au plan — les forces de l'égaliseur ne font pas ×0,5 / ×1 / ×1,5 : « léger » fait la moitié du chemin vers la pente visée, « équilibré » tout le chemin, « appuyé » tout le chemin avec ±6 dB au lieu de ±4 ; jamais au-delà de la cible, une fois et demie l'aurait dépassée — la cloche du bas-médium, elle, suit ×0,5 / ×1 / ×1,5 de la moitié de la bosse, à la fréquence de la bosse — si faux : « appuyé » corrige moins fort qu'on ne l'attend.

134. Le bouton d'une bande vaut l'écart de sa plage sur la plus vivante des deux autres, divisé par 12 dB (6 dB : 0,5), fois la force, borné à 1 — si faux : une bande trop ou pas assez tenue ; le banc (tâche 9) le dira.

135. Un morceau mono (moins de 0,5 % de côté au-dessus de 120 Hz) n'a pas de largeur à ouvrir — la largeur n'écarte que ce qui diffère — si faux : rien.

136. Le niveau proposé est celui que donne reach_target s'il est fourni, sinon l'estimation d'un décibel pour un décibel sur la sortie mesurée, au demi-décibel, bornée ; il ne bouge que si le niveau est à voir (à plus d'un LU de la cible) ; le plafond proposé est −1 dBTP — si faux : la page recalcule le niveau sur la chaîne proposée (tâche 7).

137. Une proposition repart de zéro (tous les gains, la largeur, la colle, la chaleur, le plafond) mais garde les fréquences de l'égaliseur, ses largeurs et les coupures de la dynamique choisies au niveau avancé — si faux : un réglage avancé à refaire.

### Tâche 6 — ce qu'on voit

138. Les vues neuves vont dans ui/widgets/mastering.py (AudioMasterPane, LevelTimeline, GainReduction, CorrelationMeter, audio_text) — console.py passait 1 870 lignes ; MixSpectrum (cible, tolérance, courbe de l'égaliseur) et LoudnessMeter (chiffres d'avant) restent dans console.py, qu'ils étendent — si faux : rien.

139. AudioMasterPane porte aussi d'où part la chaîne — [Deluge] [Nette], les textes de la couleur d'aujourd'hui — : c'est le premier choix du master du fichier ; MasterPane reste jusqu'à la tâche 7, qui le remplace dans la page — si faux : rien.

140. La ligne d'un module dit « mesuré · proposé : … » avec les seuls réglages que la proposition change (un plafond déjà à −1 dBTP ne se propose pas) ; un module réglé ou sans objet dit pourquoi ; en attente, « en attente de la mesure du morceau » — si faux : des mots.

141. [Écouter] d'un module ne se coche pas au clic : la page dit ce qu'on entend (set_listening) — comme les cartes du guide ; [Garder] et [Écouter] ne servent qu'à un module « à voir » qui propose quelque chose — si faux : rien.

142. La marque d'un module est celle des points du guide (studio.paint_point_mark, sortie de PointRow) — si faux : rien.

143. La tolérance de la couleur se dessine en éventail autour d'une droite qui passe par un pivot que la page donne (le niveau du spectre à 1 kHz) ; la courbe de l'égaliseur, autour du milieu du tracé, sur l'échelle du spectre — si faux : un dessin à reprendre.

144. Le niveau des sections se colore vert à la cible (±1 LU), ambre au-dessus (la plateforme baissera le morceau), menthe au-dessous (une intro plus calme n'est pas une faute) — si faux : des couleurs.

145. Meters.glue — ce que retient la colle, tranche par tranche — s'ajoute au moteur pour la retenue de chaque étage — si faux : rien.

146. Les rendus de la tâche 6 sont ceux des vues seules, dans les deux langues (c4d_rendre_vues.py) — regardés : des noms de boutons coupés (« Bas-médium ») ont conduit à des boutons de 84 px — ; les rendus de la page à 980, 1 440 et 1 920 px viennent à la tâche 7, quand les vues y entrent — si faux : rien.

### Tâche 7 — l'étape Masteriser

147. L'étape Masteriser défile en hauteur à 1 440 × 900 (la tête — destination, volets, niveau, équilibre — tient ; les six modules se trouvent en descendant) ; jamais en largeur — si faux : une étape plus compacte à dessiner.

148. Les deux volets sont deux boutons au-dessus d'une pile (pas des onglets Qt) ; le volet choisi est le mode d'écoute ; l'interrupteur « À l'écoute : Deluge | Fichier » est un seul widget, dans l'en-tête du plan de travail, montré aux étapes Mixer, Masteriser et Sortir — le même état par construction — et, à l'étape Masteriser, il change aussi le volet : ce qu'on regarde est ce qu'on entend — si faux : rien.

149. « À l'écoute : » au lieu de « Écoute : » — cette clé est déjà traduite « Listens to: » au hub MIDI, et un catalogue refuse une clé traduite deux fois — si faux : un mot.

150. [Mono] et [Petit haut-parleur] sont à l'étape Masteriser, dans la rangée des volets (mode avancé) — dans l'en-tête du plan de travail, ils écrasaient ses boutons à 980 px (rendu : « elug », « Monc ») ; la spec les met avec l'assistant — si faux : on ne les a pas à l'étape Mixer.

151. Le mode d'écoute, l'écoute de contrôle et le niveau égal se donnent au moteur à chaque mixage envoyé (_send_mix) : le moteur naît paresseusement ; ils ne valent que pour l'écoute en direct — sans moteur compilé, le passage rendu joue le fichier — si faux : sans numba, « Deluge » s'entend comme « Fichier ».

152. Une seule mécanique de proposition (« candidate ») pour [Proposer un mastering] (trois forces, « équilibré » par défaut) et pour [Écouter] d'un module ; [Avec] et [Tel quel] passent par l'aperçu du guide (_preview_mix) et lancent le morceau entier si rien ne joue ; [Garder] est un geste (« mastering proposé », « proposition de l'assistant ») que [Défaire] rend ; [Laisser] l'oublie ; un geste de console lâche l'écoute de la proposition mais la garde — si faux : rien.

153. Le niveau égal : le niveau intégré de la proposition se mesure en tâche de fond (morceau entier, sans l'entrée) ; « Tel quel » reçoit l'écart ; tant qu'il n'est pas mesuré, pas de rattrapage et la barre dit « mesure de son niveau… » — si faux : une comparaison d'abord à niveaux inégaux, une seconde ou deux.

154. La proposition prend le niveau calculé par reach_target s'il l'est déjà, sinon l'estimation ; la page ne le recalcule pas pour la chaîne proposée — le guide l'affine après [Garder] — si faux : le niveau proposé tombe à un décibel près de la cible, pas au dixième.

155. [Proposer un mastering] sans mesure fraîche lance la mesure, puis propose — si faux : rien.

156. « Sur le Deluge » montre la crête de la sortie de la machine (InputMeasure.machine_peak) au-dessus du master du Deluge ; le niveau, l'équilibre, le temps, la retenue et la corrélation sont du volet « Fichier audio » — si faux : rien.

157. La courbe de l'égaliseur ne se dessine que s'il fait quelque chose (une ligne dorée droite à travers le spectre ne disait rien, vu au rendu) — si faux : rien.

158. L'étape Masteriser des manuels est récrite dès maintenant (le test qui veut chaque commande citée l'exige) : deux volets, l'écoute, les écoutes de contrôle, le fichier audio, les six modules, l'assistant, le niveau égal ; la tâche 10 reprend le reste — si faux : rien.

159. Les essais d'écoute de l'étape vont dans TestLesDeuxMasteringsALEcoute (le lecteur qui tire le moteur, comme TestLEcouteEnDirect) ; _AuMastering garde les deux gestes partagés — si faux : rien.

### Tâche 8 — sortir

160. Un module du fichier compte dans le plan dès qu'un de ses réglages quitte le neutre (le niveau : le niveau poussé ou le plafond) — si faux : un module nommé pour un réglage de fréquence seul.

161. Le plan du morceau écrit a trois phrases : mixage reporté (« Contient : le mixage et le master du Deluge. Ne contient pas : le master audio — il n'est que dans le fichier exporté —, ni le niveau et la place des pistes MIDI et CV. ») ; report demandé sans rien à reporter (« Ne contient pas : le master audio… ») ; sans report (« Ne contient pas : le mixage de la console, ni le master audio. ») — si faux : des mots.

### Tâche 9 — le banc

162. Un morceau à plus de 6 dB par décade de la pente visée est rapproché mais pas ramené par « équilibré » (ses plateaux de ±4 dB font environ 3 dB par décade) : ambient 1 et 2, boards of canada 1 et 2, synthwave 2, trance 2, ATELIER BOARDS OF CANADA — des genres qui ont leur couleur ; « appuyé » va jusqu'à ±6 dB, et le guide dit alors que l'égaliseur est au plus fort et renvoie au mixage — si faux : des plateaux plus forts à proposer.

### Tâche 10 — le manuel et les explications

163. Pas de figure « chaîne » dans le manuel : le tableau des six modules (ce qu'il fait, ses boutons) dit la même chose, dans les deux langues — si faux : une figure à dessiner.

164. Les explications des commandes neuves sont leurs infobulles, pas des entrées de ui/aide.py : le test de couverture les accepte, comme pour les commandes des parties A à C — si faux : rien.

### Relecture finale

165. Au niveau égal, le plus fort des deux est baissé au niveau de l'autre, rien n'est monté — le rattrapage passe après le limiteur, monter écrêterait ; Windows reçoit donc toujours un son sous la pleine échelle (le point que le relecteur n'a pas pu trancher ne se pose plus) — si faux : la comparaison s'entend un peu moins fort que la proposition seule.

166. La sortie du Deluge tourne toujours (elle repartait au repos quand le fichier partait du mélange net) et la chaîne du fichier tourne aussi à l'écoute « deluge » — les bascules ne réveillent plus une mémoire froide ; l'essai test_la_sortie_rallumee_repart_au_repos devient test_la_sortie_du_deluge_tourne_toujours — si faux : environ 0,7 ms de calcul de plus par tranche à l'écoute « deluge ».

167. L'écoute « deluge » est retardée de 220 échantillons, comme la chaîne — passer de l'une à l'autre ne décale plus le son — si faux : 5 ms de retard de plus à l'écoute de la machine, inaudibles.

168. Un fondu générique de la chaîne entière (l'ancienne sur une copie de sa mémoire, la nouvelle, à l'heure du limiteur) remplace les glissements propres à l'égaliseur, à la chaleur et à la dynamique — un seul mécanisme pour tous les réglages, et ceux qu'on ajoutera — si faux : une tranche sur deux chaînes coûte le double, le temps d'un geste.

169. Aux étapes sans interrupteur (Idée, Développer, Structurer), on entend le fichier : entrer dans l'une remet l'écoute sur « Fichier », sans le dire — l'interrupteur n'y tient pas à 980 px — si faux : revenu à l'étape Mixer, il faut recliquer [Deluge].

170. Les écoutes de contrôle s'éteignent hors de l'étape Masteriser, en mode simple et sur un autre morceau — on ne les voit qu'à l'étape Masteriser en avancé — si faux : un clic de plus pour les remettre.

171. Une nouvelle proposition pendant [Avec] fait entendre le morceau tel quel ; changer de force refait la proposition et, si on l'écoutait, fait entendre la nouvelle — si faux : un clic sur [Avec].

172. Le niveau fort de chaque piste vient de la dernière mesure du morceau, même périmée — il est d'avant le curseur, un geste de console ne le change pas ; des notes changées le décalent jusqu'à la mesure suivante — si faux : la colle d'une section à l'écoute diffère un peu de l'export jusqu'à la mesure.

173. (laissé par le relecteur) le niveau égal se cale sur le niveau intégré du morceau entier, pas section par section — c'est la mesure de l'intensité perçue d'un morceau, et la comparaison ne bouge pas quand la boucle change de section — si faux : dans un refrain que la proposition limite fort, « avant » peut y dépasser « après » d'un LU.

174. (laissé par le relecteur) le grave mono passe le seul côté dans un passe-haut de Linkwitz-Riley : entre 120 et 500 Hz, la phase du côté tourne contre le milieu — c'est la façon ordinaire de mettre le grave en mono par milieu et côté — si faux : une image un peu brouillée dans le bas-médium, à entendre.

175. (laissé par le relecteur) une bande qui ne joue que par moments : ses fenêtres muettes sont sous la porte (40 dB sous la plus forte), la plage ne se lit que sur ce qui joue ; le banc (tâche 9) n'a dégradé aucun morceau — si faux : une bande très inégale reçoit un bouton trop ouvert.

176. Les six campagnes c2_t3, c2_t6, c2_t7, c2_t9, c2_t10, c2_t11 ne se chargent plus (IndexError : leur bloc _T18 vise des rangs hors de leur liste) — un défaut des fichiers eux-mêmes, d'avant la partie D, qui ne dépend pas du code ; laissées telles — si faux : leurs mutations ne se rejouent pas tant que le bloc n'est pas réparé.

## Points mineurs, laissés et notés

Sauf mention, aucun n'a été corrigé — à toi de dire lesquels le méritent.

* F11 sans morceau ouvre l'éditeur sur un écran vide (« Aucune piste choisie ») au lieu de ne rien faire ; le bouton [Agrandir], lui, est gris. (partie A, relecture finale)
* De deux notes de même hauteur parties dans la même case (deux triples croches), c'est la première qu'on déplace, même si l'on a pris la seconde. (partie A, relecture finale)
* À 980 px de large, [Agrandir] passe sur une seconde ligne de la rangée d'écoute (il tient à 1 022 px, sa fenêtre). (partie A, relecture finale)
* Pendant l'écoute, l'éditeur ramène la vue sur la tête de lecture dès que le temps dépasse la largeur ; on ne peut pas regarder ailleurs dans le clip tant qu'il joue. (partie A, relecture finale)
* Le rouleau défilant retrace toutes les notes du clip à chaque tracé, même hors de la vue (22,7 ms pour 384 notes sur 16 mesures) ; ne tracer que celles qu'on voit irait plus vite sur de très longs clips. (partie A, relecture finale)
* Dans la fenêtre des lots, le champ des décibels n'affiche pas le signe + d'un écart positif (« 6,0 dB »), et suit le séparateur décimal du système plutôt que celui de la langue de l'interface — comme les autres champs numériques de l'application. (partie B, tâche 4)
* La conversion du cran en texte dans la fenêtre des lots refait toutes les cases du tableau à chaque réglage (30 ms pour 912 presets) ; ne récrire que les cases « Après » irait plus vite sur une bibliothèque de plusieurs milliers de sons. (partie B, relecture finale)
* Une annulation dont aucun fichier ne revient (tous changés depuis le lot) laisse le lot « à annuler » : il reste le dernier lot, et les lots plus anciens ne s'annulent plus depuis la fenêtre (leurs originaux restent gardés dans le dossier lots). (partie B, relecture finale)
* Pour un preset écrit par un firmware d'avant la 1.2.0 officielle, la machine remonte le volume au chargement selon la résonance du filtre (compensateVolumeForResonance) : le cran que l'aperçu annonce n'est alors pas celui que la machine affiche, et une butée peut ne pas être vue. L'écart demandé en décibels, lui, reste juste. À vérifier sur sa carte (171 presets sont dans l'ancien dialecte). (partie B, relecture finale)
* Un clip au volume automatisé laissé dans une piste dont les autres clips bougent (l'aperçu ne nomme pas la piste). (partie B, suite (3 décembre))
* Un brouillon de l'atelier ouvert avant le lot garde les volumes d'avant. (partie B, suite (3 décembre))
* L'annulation ne relit pas le fichier qu'elle remet. (partie B, suite (3 décembre))
* Les pompes que portent les rangées d'un kit (un câble de sidechain sur le son d'une rangée) ne sont pas retirées pour lire le niveau : seule la pompe de l'étage du kit et celle d'un synthé le sont (mineur 11). (partie C, relecture finale)
* Un synthé sans preset entend les réglages de sa tranche mais _reported le saute (pas de volume connu) : ses réglages de machine ne s'écrivent pas (mineur 5, second volet). (partie C, relecture finale)
* La ligne d'un module compare la proposition au bouton arrondi à son pas (un niveau poussé de 3,1 affiché 3,0 se dit « proposé ») — rare : il faut que le module reste « à voir » avec ce réglage déjà posé. (partie D, relecture finale)
* Exporter pendant [Avec] écrit le fichier sans la proposition ; le plan de l'export dit ce que le fichier contient, sans dire qu'on écoutait autre chose. (partie D, relecture finale)
* Sans moteur compilé (numba absent), [Avec] joue le mixage du projet et les écoutes de contrôle ne font rien — l'application l'emporte toujours ; noté dans ameliorations.md. (partie D, relecture finale)
* Le paramètre « source » du moteur (Engine.set_mix, set_listening, bounce, measure_song…) n'est plus lu depuis que la pompe est dans les pistes (partie C) : à retirer de l'interface du moteur. (partie D, relecture finale)
* Trois gestes du volet « Fichier audio » sans essai (relevés au tri des mutations) : « mono » quand la largeur est à 0, la garde d'un clic sur la couleur déjà choisie, le texte d'un bouton juste après un tour hors de la page. (partie D, relecture finale)
* La garde de _drive_reached contre un calcul fait pour une autre destination n'a pas d'essai (une course entre deux fils) — l'annulation du calcul la couvre presque toujours. (partie D, relecture finale)
