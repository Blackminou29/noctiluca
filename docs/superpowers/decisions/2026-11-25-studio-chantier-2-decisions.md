# Mixer, masteriser, sortir (chantier 2) — les décisions prises pour toi

**25–27 novembre 2026.** Tu as demandé de coder sans attendre, en décidant à ta place.
Voici **chaque décision prise pour toi** pendant le chantier 2, dans l'ordre où elle l'a
été : ce qui est décidé, pourquoi, et — après « si faux » — ce que cela coûte si je me
suis trompé. Chacune se reprend : dis-moi laquelle. Rien de ce chantier n'a été **entendu** :
tout est mesuré — ce qui touche au son attend ton oreille.

Source : le registre du chantier (`.superpowers/sdd/2026-11-25-studio-chantier-2/progress.md`,
hors de git) ; les mesures sont dans `REPRISE.md`, §3 duosexagies ; les contrats dans `SPEC.md`,
§4.60 et §5.41 ; les onze décisions de la conception, dans son §11.

140 décisions, 5 points mineurs laissés.

## Avant de commencer

1. Comme au chantier 1, travail dans la copie de travail de master, sans branche ni commit (les commits se font à la demande de l'utilisateur) ; les scripts task-start/task-done ne servent pas, le registre est tenu à la main, un instantané par tâche (instantane.py) — si faux : pas de point de retour git, d'où les instantanés.

2. La conception du chantier 2 n'a pas été soumise avant de coder (mandat du 25 novembre : « je te laisse prendre les décisions à ma place, ne t'arrête pas avant d'avoir fini ») ; ses onze décisions sont listées en §11 de la conception et reprises dans le document des décisions à la fin — si faux : un choix de fond (moteur par tranches, chemin unique qui change l'écoute, sortie du Deluge allumée d'office) est à reprendre après coup.

## Tâche 1 — l'égaliseur

3. La mémoire d'un biquad est remise à zéro sous 1e-30 dans la boucle même (pas en fin de bloc) : dans le silence elle n'atteint pas les nombres sous-normaux, et le son reste le même quelle que soit la taille des blocs — si faux : rien d'audible (−600 dB).

## Tâche 2 — le compresseur et la pompe

4. L'attaque et la relâche du compresseur se mesurent sur une clé au niveau tenu (un palier), pas sur un sinus : avec une détection instantanée la cible retombe à chaque passage par zéro, et le temps mesuré sur un sinus dépend de sa fréquence — c'est la conception de Giannoulis, Massberg et Reiss (lissage après la courbe, en dB) — si faux : rien, c'est la façon de mesurer.

5. La pompe n'a pas de tenue de crête sur sa clé : sa relâche (80 ms et plus) tient déjà la réduction entre deux crêtes d'un 50 Hz (ondulation mesurée sous 0,6 dB) ; un essai de tenue de 20 ms n'apportait rien que les tests voient, retiré — si faux : à une relâche très courte la piste tremblerait à deux fois la fréquence du grave ; le moteur ne descendra pas sous 80 ms.

6. La réduction d'un compresseur ou d'une pompe s'éteint sous un milliardième de décibel : après un passage fort le signal ressort à l'identique, au lieu de garder un gain de 0,999999… sans fin — si faux : rien d'audible.

## Tâche 3 — la réverbération et l'écho

7. La durée de résonance se prouve sous 1 kHz (± 20 %), là où le ton n'assombrit pas, et l'effet du ton par un second test (l'aigu s'éteint au moins deux fois plus vite au ton le plus sombre) — le plan demandait la durée d'ensemble à 25 % : sur un clic, les trois quarts de l'énergie sont au-dessus de 5 kHz, que le passe-bas des boucles éteint exprès plus vite — si faux : rien, c'est la façon de mesurer.

8. Pas de pré-retard à part : rien ne sort avant la plus courte ligne (1 009 échantillons, 23 ms), qui en tient lieu — si faux : un réglage de pré-retard manquera à qui veut détacher la réverbération d'une voix ; une ligne à retard de plus suffirait.

9. Le niveau du retour est fixé pour qu'un bruit tenu, envoi à fond et retour à 0 dB, ressorte 6 dB sous lui-même à 1,3 s de résonance (mesuré d'abord à 18 dB, corrigé par un test) ; une résonance plus longue s'entend plus (2 dB à 4,5 s) — si faux : la course du bouton d'envoi est à recaler à l'oreille.

10. L'écho part à gauche (premier retour à gauche au niveau de l'envoi, le deuxième à droite) et l'envoi y entre en mono — le plan disait « revient à droite » : le sens du premier rebond est arbitraire — si faux : un signe à changer.

11. L'état des retours (douze mille nombres pour la réverbération, cent soixante-seize mille pour l'écho) reste dans la forme que la boucle demande — tableau avec numba, liste sans — au lieu d'être converti à chaque bloc ; il change de forme si numba cesse de compiler en cours de route, sans rien perdre du son (testé) — si faux : rien.

## Tâche 4 — le niveau et la crête vraie

12. Le vumètre du moteur lit « silence » (−inf) sous −70 LUFS, la porte absolue de la norme — la queue d'un filtre qui s'éteint se lisait « −561 LUFS » — si faux : rien, aucun morceau ne se mesure là.

13. La crête vraie se lit par un sinus cardinal fenêtré de 24 points par phase (erreur mesurée : 1,3e-4, un millième de décibel), pas par le filtre de 48 points que la norme imprime pour 48 kHz : le sien ne vaut qu'à cette fréquence — si faux : une crête vraie lue 0,1 dB à côté d'un autre appareil de mesure.

## Tâche 5 — la sortie

14. La sortie du Deluge par tranches est une boucle neuve à côté de _compressor_loop, qui n'est pas touchée — une centaine de lignes en double — : output_stage est vérifié contre la machine et sert à la page Morceaux ; le test tient les deux égales à 1e-9 par tranches de 100, 128 et 1 000 — si faux : une retouche de l'une oubliée dans l'autre ferait échouer ce test.

15. La colle va d'un taux de 1 (rien, à zéro) à 2,5, pas de 1,5 à 2,5 comme l'écrivait la conception : un bouton à zéro ne doit rien toucher, comme celui des tranches — si faux : un mot à changer dans glue_settings.

16. Élargir ne RETIRE pas le grave du côté (le plan disait : retiré sous 120 Hz), il ne l'élargit pas : à 1,5 le médium monte de 3,5 dB, 50 Hz de 1,1 dB, 30 Hz de 0,4 — retirer aurait supprimé du son que personne n'a demandé d'enlever — si faux : un grave hors phase reste hors phase (il l'était déjà) ; resserrer sous 1 resserre tout, 0 donne du mono.

17. Le limiteur vise 0,1 dB sous le plafond (le gain appliqué à un son qui bouge peut faire renaître une crête entre deux échantillons : 0,004 dB mesurés sur un bruit) et rend le gain pour de bon quand il n'en reste que cent-millième à rendre (une relâche exponentielle n'arrive jamais, et le son doit redevenir exact) — si faux : 0,1 dB de niveau perdu au plafond.

18. Sur un bruit dense douze décibels trop fort, le limiteur baisse tout de onze décibels — c'est son travail, pas un défaut : chaque fenêtre de cinq millisecondes contient une crête ; l'essai qui attendait un niveau gardé a été retiré — si faux : rien.

## Tâche 6 — le mixage dans le projet, le moteur

19. Le moteur calcule par tranches fixes de 2 048 échantillons (46 ms), quelle que soit la taille des lectures qu'on lui demande : le son ne dépend que d'elle, et l'export (bounce) rend les mêmes échantillons que l'écoute — vérifié par lectures de 1, 777, 2 048 et 5 000 trames — si faux : un réglage s'entend 46 ms après le geste, plus l'avance du lecteur.

20. Un réglage qui change glisse sur une tranche (gains, envois, marge : une rampe ; égaliseur et ton : l'ancien filtre et le nouveau, fondus) — un saut de coefficients claquait de 0,2 dans un grave tenu, mesuré (sonde_fondu_eq.py) — si faux : deux filtres calculés pendant une tranche, le temps d'un geste.

21. Le seuil du compresseur d'une tranche se pose par rapport au niveau de SA piste quand elle joue fort (reference_level : 95e centile du niveau par blocs de 1 024, silences écartés), pas en dB absolus : un seul bouton doit agir pareil sur une basse à −6 et sur une nappe à −30 — si faux : une piste dont le niveau change beaucoup d'une section à l'autre est jugée sur ses passages forts ; la colle se règle de même sur le niveau du mélange, ESTIMÉ des pistes et de leurs curseurs (somme des puissances, sans l'égaliseur ni les retours) — si faux : un seuil de colle à 2–3 dB près.

22. Gauche-droite à puissance constante, centre exact (au centre le gain est 1, pas 0,707 : la console au neutre doit rendre la somme des pistes à l'échantillon près) ; à fond d'un côté la voie qui reste monte de 3 dB — si faux : une piste très écartée sonne 3 dB plus fort en mono que centrée. Ce n'est PAS la loi du Deluge (dsp.pan_amplitudes, shouldDoPanning : linéaire, la voie du côté choisi reste à l'unité, l'autre descend seule) : le report vers le Deluge (tâche 13) devra convertir — niveau = la plus forte des deux voies, place = 1 − la plus faible sur la plus forte —, ce qui est exact.

23. La fin d'une lecture sans boucle se décide au COMPTE des retours, pas au silence : une tranche de plus après la fin des pistes (elle vide le limiteur), puis tant que la réverbération (1,5 × sa durée) ou l'écho (ses retours jusqu'à −60 dB) n'ont pas fini, huit secondes au plus — un écho d'une seconde se tait entre deux retours, et la première version le coupait (trouvé par l'essai) — si faux : une queue comptée un peu longue, du silence en fin de fichier, que l'export rognera.

24. Un envoi qui ne porte que du silence ne nourrit plus son retour : sans cela une piste finie, envoi ouvert, relançait le compte de la queue à chaque tranche et la lecture durait huit secondes — si faux : rien d'audible (du silence envoyé donne du silence).

25. Pas de raccourci « tout se tait » dans le moteur (_quiet retiré) : la règle de fin suffit, et un raccourci de plus était un second chemin à tenir égal au premier — si faux : quelques tranches de silence calculées pour rien en fin de lecture.

26. Le plancher de la pompe se mesure sur les trente premières secondes de la batterie, pas sur le morceau entier : sans numba, filtrer un morceau prendrait plus que le morceau — si faux : une batterie qui n'entre qu'après trente secondes donne un plancher à −138 dB, et la pompe est entière dès qu'elle frappe (c'est ce qu'on veut entendre).

## Tâche 7 — un seul chemin d'écoute

27. _render_mix ne prend ni « audible » ni « source » (le plan les nommait) : la batterie qui commande la pompe est dans le passage (Passage.source, la première qui s'entend), et une piste muette n'est pas rendue du tout — si faux : rien avant l'écoute en direct (tâche 10), où les pistes muettes sont rendues et tues par le moteur.

28. Toute écoute du projet passe par les pistes brutes et le moteur — plus de batterie rendue à part (un coup = un son de 1,2 s sorti seul, render_pattern), plus de mélange ramené sous la pleine échelle à chaque écoute. render_pattern ne sert plus qu'à l'écoute d'UNE rangée de kit (_render_row) et à la Boîte à outils — si faux : un clip écouté seul sonne maintenant moins fort que le morceau entier (c'est vrai sur la machine aussi) ; avant, chaque écoute était ramenée à la même crête.

29. Deux kits d'un même projet ont chacun leur piste, jouée par LEUR kit (avant : fondues en une batterie, jouée par le premier kit) — si faux : rien, c'était un défaut.

30. À l'écoute, une note a la force que le fichier porte ou portera, arrondie comme le fait le chemin vérifié contre la machine (_heard_velocity : file_velocity/127, arrondi au pour-cent) ; le pour-cent de l'atelier, tronqué, jouait 68 % une note que la page Morceaux joue à 69 % — et une note changeait de tirage aléatoire en changeant de palier. Le projet garde ce qu'il montre — si faux : une note affichée 70 % s'entend à 69 % (c'est ce que jouera la machine : 88 sur 127).

31. UN MORCEAU COMPOSÉ ICI PART AVEC 12 dB DE MARGE (atelier.START_MARGIN_DB, la sortie de sa console) : new_project, [Composer] de la page, les accords écoutés seuls, et un brouillon d'avant ce chantier s'il a été composé ici ; un morceau venu de la carte reste au neutre. Mesuré (sonde_niveaux.py, 44 compositions, deux par genre) : la section la plus pleine sort de +6 à +13 dB au-dessus du plafond (somme des pistes : +6 à +23 dBFS, médiane +11), parce que l'application écrit ses notes à 80–90 % quand la machine pose les siennes à 50 % (vélocité 64) — à 50 % partout, la somme perd 8 à 11 dB (sonde_velocite.py). Sans marge, le limiteur écrasait chaque écoute de 10 dB ; avec elle, son brouillon s'entend à −16,1 LUFS, contre −16,0 avant le chantier. Cela corrige la décision 2 de la conception (« un morceau chaud sonnera saturé ») et l'essai de la tâche 6 (un brouillon d'avant se rouvrait au neutre) — si faux : un curseur à remonter ; et à l'écriture, la marge doit être reportée (tâche 13) ou le Deluge jouera 12 dB plus fort que le studio.

32. Une piste dont rien n'a changé reprend son tableau tel quel (cache « piste#uid », empreinte de ses notes, son son, ses courbes, le tempo, la gamme, la fréquence et les coups de sidechain du passage) — sans cela chaque écoute refaisait la réverbération et le rééchantillonnage de chaque piste (0,45 s de plus par geste sur son brouillon). Les coups de sidechain sont dans l'empreinte de TOUTES les pistes : même sans câble, la réverbération d'un son les suit — si faux : un coup de grosse caisse déplacé fait refaire la fin de chaque piste (leurs voix, elles, restent en cache) ; mémoire : un tableau par piste écoutée (le morceau entier ne passe pas par ce cache).

33. Un arrêt demandé pendant le rendu rend None même si toutes les pistes étaient faites, et n'annonce plus de piste — si faux : rien (l'écoute est abandonnée de toute façon).

34. Une rangée que le kit n'a pas (piste euclidienne, rôle sans échantillon, projet sans carte) sonne par la batterie synthétisée, posée telle quelle dans l'unité du moteur, à la force entendue (_heard_velocity) — si faux : son niveau n'est pas celui d'un vrai kit (il ne l'était pas avant non plus).

## Tâche 8 — jouer une source

35. Les trois blocs d'avance sont tirés AVANT d'ouvrir le flux, dans le fil de l'appelant : le premier rappel de PortAudio ne sort pas du silence — si faux : un premier calcul lent (boucles pas encore compilées) retient l'appelant ; la page échauffe le moteur dans son fil de rendu (tâche 10).

36. Chaque lecture d'une source porte un numéro (_ticket) ; un fil resté pris dans un calcul plus long que la patience de l'arrêt (1 s) voit son bloc jeté au lieu de nourrir la lecture suivante — la page rejoue le MÊME moteur, l'identité de la source ne les distinguait pas — si faux : un bloc du moteur perdu (46 ms) dans ce cas, qui demande un calcul d'une seconde.

37. Quand PortAudio refuse d'ouvrir, play_source rend faux sans basculer sur winsound (qui joue un fichier entier) : c'est l'appelant qui calcule le passage et le joue par play_array, lequel bascule comme avant — si faux : rien, c'est le repli prévu.

38. Sans sortie audio, la source est tirée au rythme de l'horloge par blocs de 2 048 trames au plus, et oubliée ; un bloc peut encore être tiré juste après l'arrêt — si faux : rien d'audible ; le moteur avance d'un bloc que personne n'entend.

39. Une source qui rend un bloc vide, ou qui lève, a fini (la panne est journalisée) : la lecture s'arrête au bout de ce qui est prêt au lieu de tourner à vide — si faux : une panne passagère du moteur arrête l'écoute ; on relance.

40. Underruns compte les RAPPELS servis de silence (pas des trames), depuis le début de la source en cours — si faux : un chiffre à lire autrement dans la mesure de la tâche 18.

41. Les essais remplacent sounddevice par un faux module (flux qui note ses réglages, CallbackStop) : l'ouverture du flux, son refus et la fin d'une source s'essaient sur toute machine, PortAudio ou non — si faux : le vrai flux n'est essayé qu'à la main, comme play_array l'était déjà.

## Tâche 9 — les pièces de la console

42. Le bouton et le spectre de la console s'appellent MixKnob et MixSpectrum, pas Knob et SpectrumView comme le plan l'écrivait : ces deux noms existent déjà (widgets/knob.py, l'encodeur doré des pages de sons, qui compte en crans de la machine ; widgets/filtercurve.py, le spectre d'un seul signal) et restent aux pages de sons — si faux : deux classes à rapprocher un jour, rien à l'écran.

43. Le curseur est une pièce dessinée (Fader), pas un QSlider : sa course est en décibels par segments (0 dB aux trois quarts, dix décibels sur le quart de course en dessous, le silence sous 3 %), le geste part de là où l'on clique (la poignée ne saute pas), Maj règle quatre fois plus fin, la molette et les flèches montent d'un demi-décibel, un double-clic rend le neutre ; il dit quand on le prend et le lâche — si faux : une course à redessiner ; les essais tiennent ses valeurs.

44. Les vumètres ont l'échelle du curseur (0 dB à la hauteur de sa poignée à 0 dB) ; la crête tient une seconde puis retombe de 20 dB/s. LE ROUGE NE S'ALLUME QU'À LA SORTIE : une piste brute dépasse 0 dB sans que rien n'écrête (les batteries composées ici crêtent à +8 dB, la marge est à la sortie), et une console où chaque batterie est au rouge aurait fait croire à une faute — sur une tranche le vumètre passe du vert à l'ambre au-dessus de 0 dB ; sur le Master : vert jusqu'à −6, ambre jusqu'à 0, rouge au-dessus — si faux : des seuils de couleur à déplacer (LevelMeter(zones=…)).

45. La tranche de sortie s'appelle « Master », pas « Sortie » comme sur la maquette : « Sortie » est déjà le nom d'une section du morceau (traduit « Outro »), le catalogue ne donne qu'une traduction par texte, et les deux mots se seraient croisés à l'écran — si faux : un mot à changer (et une clé de catalogue distincte à trouver).

46. Une tranche serrée (fenêtre basse) perd ses deux boutons, gauche-droite et envoi, et garde l'étiquette, le curseur, les vumètres, le niveau en clair, M et S — si faux : sous 640 px, gauche-droite et l'envoi ne se règlent qu'au volet Tranche.

47. Le niveau du morceau (LoudnessMeter) n'écrit aucun chiffre tant que rien n'est mesuré (« à mesurer »), dit la cible dès qu'elle est choisie, et marque une mesure périmée en deuxième ligne (« à remesurer ») — vu au rendu : en cinquième ligne elle sortait du cadre — si faux : rien.

48. Le tracé des pièces (poignée, bouton, surface des tranches, barre du niveau) se juge à l'œil sur les PNG ; seuls les vumètres (zones), le spectre (bande ambre, piste choisie devant) et la géométrie ont des essais au pixel — si faux : un défaut de dessin passerait la suite ; les rendus de la tâche 18 le rattrapent.

## Tâche 10 — l'écoute en direct

49. En direct, TOUTES les pistes du passage sont rendues, même celles qu'on a coupées (_only() rend None), et c'est le moteur qui fait taire (set_mix(audible=)) : M et S ne relancent aucun rendu, une piste rendue à l'écoute s'entend à la tranche suivante — si faux : le premier rendu d'une section dont on a coupé la moitié des pistes calcule deux fois trop (0,3 à 1 s de plus, une fois).

50. Une boucle en direct dont tout est coupé continue de tourner en silence, et suit quand même ce qu'on change (ses pistes sont refaites) ; la redemander ne la relance pas, la page dit pourquoi l'on n'entend rien ; une section qu'on vide pendant sa boucle s'arrête et le dit — si faux : un silence qui tourne et qu'on prend pour une panne ; la barre d'état le dit, et [Arrêter] reste.

51. Quand la sortie audio refuse de jouer une source (winsound, PortAudio qui refuse), le passage est mixé d'avance (_bounce) avec les mêmes pistes, puis joué — et la page ne redemande plus le direct jusqu'à sa fermeture (_live_refused) — si faux : une sortie qui aurait refusé une seule fois, par accident, reste en calcul d'avance jusqu'au relancement de l'application ; le son est le même.

52. Le moteur de mixage charge son code compilé au lancement (mixer.prepare, après dsp.prepare, dans le fil de préparation) et, par sécurité, dans le fil du rendu — jamais dans le fil de l'interface, qui le tire ensuite — si faux : la première écoute en direct attendrait la compilation (plusieurs secondes) dans le fil de l'interface.

53. Pour faire taire un flux, l'application appelle désormais abort() et non stop(), partout (Player._hush) : 9 ms contre 195 ms mesurés sur sa machine, le rappel de fin de flux arrive dans les deux cas ; et play_source réemploie le flux ouvert quand la fréquence, les voies et la sortie sont les mêmes (4 ms au lieu de 125 à 227) — si faux : sur macOS ou Linux, où je n'ai rien mesuré, un flux abandonné pourrait ne pas rendre son rappel de fin ; un flux sans abort() retombe sur stop().

54. Écarts au plan — l'essai « changer un niveau pendant l'écoute », _mix_changed et _meter_timer passent à la tâche 11 (avant elle, aucun curseur ne règle le mixage) ; l'écoute d'une proposition de mixage du guide (le moteur qui prend le mixage d'une copie) passe à la tâche 16 ; [Morceau entier] (_whole_button) à la tâche 12, avec les pistes du morceau entier rangées sur le disque — si faux : rien, les tâches qui en ont besoin les portent.

## Tâche 11 — l'étape Mixer

55. Le volet Tranche est une pièce de console.py (StripPane : ses boutons, leurs bornes, leur valeur en clair, la pompe verrouillée), pas du code de page — la page, qui fait déjà 5 700 lignes, garde ses noms du plan en alias (_strip_title, _strip_knobs) — si faux : rien à l'écran ; une classe à déplacer.

56. Le volet Tranche porte aussi la place (gauche-droite), que le plan n'y mettait pas : une tranche serrée (fenêtre basse) perd ses deux petits boutons, et la place n'aurait plus été réglable sous 640 px de haut — dix boutons en avancé, neuf sinon, cinq par rangée quelle que soit la largeur — si faux : un bouton en double avec celui de la tranche, sans conséquence.

57. Les réglages des retours (taille et couleur de la réverbération, temps et répétition de l'écho) se montrent au volet Tranche quand on clique le nom du retour, en mode avancé ; au niveau simple, le volet dit ce qu'est le retour et comment on l'alimente — si faux : au niveau simple la taille de la réverbération ne se règle pas (0,5 : 1,3 s).

58. La console garde ses volets à GAUCHE des tranches à toute largeur ; la conception (§6.1) les passait au-dessus, en bandeau, sous 1 100 px. Mesuré : à 980 × 640 le plan de travail n'offre que 157 px de haut à la console — un bandeau n'aurait rien laissé aux curseurs. Les tranches des pistes et les retours défilent en largeur quand la place manque ; la sortie (Master) reste en vue — si faux : une disposition à refaire pour les petites fenêtres ; son écran fait 2 048 × 1 232.

59. Les tranches font 62 px de large (72 pour la sortie, qui écrit « limiteur -1,8 dB »), contre 72 à la tâche 9 : vu sur le rendu à 1 440 × 900, guide ouvert, cinq pistes, deux retours et la sortie demandaient 540 px pour 470 et l'écho restait caché derrière une barre de défilement. À 62 px : cinq pistes tiennent à 1 440, quatre à 1 366 ; au-delà, elles défilent. Mesuré sous Segoe UI : « Batterie », « Mélodie », « SYNT012 » tiennent sur l'étiquette ; au-delà elle abrège — si faux : des noms de piste abrégés plus tôt (« 47 - ST… »).

60. Une console HAUTE (400 px et plus — son écran lui en donne 620) montre le spectre et la tranche choisie l'un sous l'autre, sans volets à choisir ; LARGE, elle donne au spectre la largeur dont les tranches n'ont pas besoin, jusqu'à 460 px — vu sur le rendu à 2 048 × 1 232 : le volet réduit à un coin, 600 px de vide — si faux : deux bornes (MIX_BOTH_OVER, MIX_PANE_MAX) à déplacer.

61. Un geste de console est UN pas de [Défaire] tant que la souris tient le curseur ou le bouton, quelle que soit sa durée (pris/lâché), et un autre dès qu'on le reprend ; à la molette et au clavier, une suite rapide du même réglage (moins de 1,5 s) n'en fait qu'un ; deux réglages différents sont toujours deux pas — si faux : trop ou trop peu de pas à défaire, rien de perdu.

62. [Défaire] et [Refaire] d'un geste de console NE COUPENT PAS l'écoute (le moteur prend le mixage rendu, ou la boucle se refait sans direct) : mixer, c'est comparer. Les autres gestes défaits arrêtent l'écoute, comme avant — si faux : on relance l'écoute après un Ctrl+Z, comme avant ce chantier.

63. La pompe d'une piste suit la première batterie du morceau ; son bouton est éteint, et dit pourquoi, sur cette batterie elle-même et dans un morceau sans batterie — si faux : avec deux batteries, c'est toujours la première qui commande.

64. Le niveau d'une tranche est désormais un gain en décibels sur l'ordinateur, pour toutes les pistes (venues du Deluge, MIDI, CV) ; le volume « au cran de la machine » ne se règle plus qu'au volet Son — si faux : rien de perdu, les deux réglages existent toujours.

65. La section « 4. Mixer » des deux manuels est récrite dès cette tâche (le plan la mettait à la tâche 17) : l'essai du manuel exige que chaque bouton à l'écran y soit cité, et la suite doit rester verte d'une tâche à l'autre — si faux : rien ; la tâche 17 la complète (les cinq points du guide).

66. Jusqu'à la tâche 16 le volet Spectre est vide et le dit (« Le spectre vient avec la première mesure du mélange ») ; le ruban dit encore « volumes des pistes » sous Mixer (tâche 15) — si faux : rien, deux textes provisoires.

## Tâche 12 — l'étape Masteriser et le morceau entier

67. Le niveau, la plage et la crête vraie du morceau entier se mesurent AU FIL DU SON (loudness.Integrator : énergies par dixième de seconde, fenêtres par convolution, crête par morceaux avec 23 échantillons d'attente), sans jamais tenir le morceau en mémoire ; mêmes chiffres que la mesure d'un seul tenant, à 1e-6 près — si faux : rien à l'oreille ; un chiffre de mesure à reprendre.

68. BANDS, BandMeter et band_spectrum (tiers d'octave, 25 Hz à 16 kHz, FFT de 32 768, fenêtres recouvertes de moitié) vivent dans core/loudness.py et non dans core/mixanalysis.py (tâche 14) : mixer.measure_song en a besoin, et mixanalysis importera mixer — la tâche 14 les réexporte — si faux : un nom à déplacer.

69. Les pistes du morceau entier sont rangées par atelier.SongTracks dans un dossier à elle du dossier temporaire (« noctiluca-pistes-… », un fichier .f32 par piste, relu par numpy.memmap) : calculées une fois, une piste inchangée n'est pas refaite ; son cache ne garde que les pistes finies (_TrackCache) ; un rendu à la fois (verrou) ; les fichiers s'en vont à la fermeture de l'application (AtelierPage.release_audio, appelée par la fenêtre), et les restes d'un arrêt brutal, vieux de plus de 24 h, au premier rendu suivant — si faux : jusqu'à 80 Mo par piste laissés un jour dans le dossier temporaire.

70. Un dossier de pistes disparu en cours de séance (nettoyage du dossier temporaire, autre fenêtre) se refait au rendu suivant — si faux : « Mesure impossible » jusqu'au relancement.

71. La mesure SUIT LES PISTES MUETTES, PAS LE SOLO : une piste coupée n'est ni dans la mesure ni, à la tâche 13, dans le fichier ; le solo n'est que pour l'oreille. Couper ou rendre une piste périme donc la mesure (et la relance à l'étape Masteriser) — si faux : un morceau mesuré sans une piste qu'on croyait seulement écoutée à part ; le plan d'export le dira.

72. La mesure repart D'ELLE-MÊME une seconde après un réglage de console ou de sortie fait à l'étape Masteriser, et après toute retouche faite pendant qu'elle tourne ; ailleurs, une retouche laisse les chiffres en place, marqués « à remesurer » (refaire les pistes d'un morceau entier coûte des secondes : on le demande). La destination et le morceau de référence ne changent pas le son : ils ne périment rien (MIX_SILENT) — si faux : une mesure de trop, ou un clic de plus.

73. La mesure relancée d'elle-même ANNONCE son résultat dans la barre d'état, comme celle qu'on demande (vu au rendu : la barre gardait « -18,8 LUFS » sous un écran qui disait « -14,4 ») — si faux : un message d'état de trop pendant qu'on règle.

74. L'étape montre aussi ce que le LIMITEUR retient en moyenne (« limiteur -2,3 dB », cinquième ligne du niveau, absente sous 0,05 dB) : pousser le niveau a un prix que l'étape ne montrait nulle part — la moyenne se prend là où le morceau sonne, le silence ne compte pas — si faux : une ligne de trop.

75. [Mesurer le morceau], [Morceau de référence…] et [Sans référence] sont dans la rangée de la destination, qui passe à la ligne quand la place manque — la conception (§6.2) les mettait sous les boutons de la sortie, où ils débordaient de 19 px à 980 px ; la colonne de droite s'intitule « Master », comme la tranche (« Sortie » est le nom d'une section, « Outro » en anglais) — si faux : trois boutons à déplacer.

76. Les quatre boutons de la sortie sont CÔTE À CÔTE (volet de 276 px, 66 px par bouton : « sombre 100 % » en demande 63) — vu au rendu à 1 440 × 900 : sur deux rangs l'étape défilait, le second rang coupé sous le bord. À 980 × 640 l'étape défile encore en hauteur (237 px demandés pour 157) : c'est la plus petite fenêtre, la tâche 18 y revient — si faux : à revoir avec le partage des zones.

77. L'équilibre montre le spectre du morceau et, en gris, celui de la référence RAMENÉ AU NIVEAU DU MORCEAU entre 100 Hz et 3 kHz (on compare la forme, pas la force) ; la courbe de cible du guide arrive avec les tâches 15 et 16 — si faux : une référence plus forte paraîtrait plus pleine partout.

78. Un morceau de référence illisible ou disparu se DIT dans la barre d'état, une fois, sans entrée d'erreur au journal ni geste à défaire ; celle d'un brouillon rouvert se mesure à l'ouverture de l'étape Masteriser — si faux : rien.

79. mixer.reach_target (le niveau qui mène à la cible) est écrit et éprouvé — trois mesures au plus, pente apprise quand le limiteur retient, bornes −12 à +18 dB, au dixième — mais AUCUN bouton ne l'appelle encore : c'est la proposition du point « niveau » du guide (tâches 15 et 16) — si faux : rien d'ici là.

80. [Morceau entier] paraît aux étapes Mixer et Masteriser, joue depuis le début de la section choisie jusqu'à la fin, sans boucle, en direct (console et sortie se règlent en l'écoutant) ; sans écoute en direct, le morceau est mixé d'avance depuis cette section — si faux : rien.

81. Un travail fini (ui.tasks.Worker) LÂCHE ses arguments : Qt garde son objet un moment encore, et les pistes qu'il avait reçues ne pouvaient pas rendre leurs fichiers à la fermeture — si faux : rien ; un travail ne se relance pas.

82. La section « 5. Masteriser » des deux manuels est récrite dès cette tâche, [Morceau entier] cité à la section 4 (même raison qu'à la tâche 11) — si faux : rien ; la tâche 17 la complète (les trois points du guide).

## Tâche 13 — Sortir : le fichier fini, le mixage reporté

83. L'export se fait en UN passage du moteur — mixer.master_song rend le son que rend bounce ET la mesure que donne measure_song (mêmes chiffres, à l'égalité) : le fichier est donc exactement au niveau que son plan annonce — si faux : rien ; une fonction à défaire en deux.

84. atelier.export_master remplace export_audio (plus aucun appelant) ; il reçoit en plus store= (les pistes du morceau entier que la page a déjà — rien n'est recalculé après une mesure ou une écoute) et rend ExportResult(files, measure, complete) — complete faux quand l'arrêt tombe pendant les pistes séparées : le morceau est écrit, entier, ses pistes en partie, et c'est dit — si faux : deux noms de plus que le plan.

85. Les pistes séparées s'écrivent en WAV 32 bits FLOTTANTS, quel que soit le format du morceau : ce sont des fichiers de travail pour un autre logiciel, rien n'y écrête, et il n'y a plus de « même gain pour toutes » à calculer ni à expliquer. « Mixées » : chaque piste seule dans la console (sa tranche, la pompe, ses retours), la sortie réduite à sa marge — ni sortie du Deluge, ni ton, ni colle, ni limiteur — : leur somme est le mélange d'avant la sortie, à 1e-4 près ; « brutes » : telles que le Deluge les calcule — si faux : un logiciel qui ne lirait pas le flottant (aucun DAW courant).

86. Le bruit de dispersion du 16 bits est triangulaire, d'un pas de part et d'autre, et son tirage est toujours le même (deux exports du même morceau donnent le même fichier, à l'octet) ; à 24 bits rien n'est ajouté — si faux : rien d'audible.

87. [Exporter le morceau fini…] est au niveau SIMPLE, en tête de l'étape Sortir (carte « Le fichier fini ») : c'est le but qu'il a dit — un morceau fini, mixé, masterisé. Le format (24 ou 16 bits) et, en avancé, les pistes à côté se choisissent dans deux listes à côté du bouton, plus dans une boîte de dialogue ; [Morceau en MIDI…] reste seul dans la carte avancée « Exporter » — si faux : des cartes à réordonner.

88. L'export MESURE D'ABORD le morceau si sa mesure manque ou est périmée, puis dit son plan avec les vrais chiffres (fichier, format, durée, niveau contre la cible, crête vraie, plage, écart à la cible au-delà d'1 LU, pistes muettes, solo qui ne compte pas, pistes à côté, fichiers remplacés), puis écrit dans un fil. Le plan se demande toujours quand un fichier serait remplacé, même « Confirmer chaque écriture » éteint ; le sélecteur de fichier ne pose plus la question lui-même (il ne connaît pas les pistes à côté). Un morceau qui change pendant cette mesure abandonne l'export, et le dit — si faux : une question de trop, ou un export à redemander.

89. [Reporter le mixage sur le Deluge] est une CASE DE L'ÉTAPE Sortir, sous l'annonce de l'écriture, et non une case dans la boîte du plan (conception §6.3, §8) : elle se voit avant de cliquer, s'explique par son infobulle, et le plan — qui reste la question ordinaire — dit le report piste par piste. Elle ne paraît que si la console a un niveau ou une place à donner ET que le morceau écrit porte ses sons (neuf ou rebâti) ; cochée d'office, décochée elle le reste pour ce morceau — si faux : une case à déplacer.

90. UN MORCEAU COMPOSÉ ICI S'ÉCRIT DÉSORMAIS AVEC SA MARGE REPORTÉE (case cochée d'office, marge de départ −12 dB) : ses volumes sont divisés par deux au cran de la machine (35 → 18, son brouillon : batterie 35 → 18, basse 50 → 25, accords 38 → 19, mélodie 36 → 18). C'est le remède au constat de la tâche 7 (ces morceaux sortaient 6 à 13 dB au-dessus de la pleine échelle de la machine) et ce que dit la conception §12 ; décochée, l'écriture est celle d'avant, à l'octet — si faux : des morceaux écrits plus bas qu'avant sur le Deluge ; la case se décoche. À ÉCOUTER SUR LA MACHINE, avec son accord.

91. Le report convertit la loi gauche-droite — la console place à puissance constante, le Deluge laisse la voie du côté choisi à l'unité et baisse l'autre : niveau = la plus forte des deux voies, place = 1 − la plus faible sur la plus forte, ajoutée à la place du son et bornée à ±25. Le volume s'écrit EXACT (plus fin qu'un cran, la machine l'affiche au cran le plus proche) : arrondi au cran, l'écart atteignait 0,6 dB vers le cran 12. Mesuré : le morceau écrit avec report, relu par le calcul du firmware, sort voie par voie à moins de 0,5 dB de ce que la console donnait — si faux : un volume « entre deux crans » dans le fichier, que la machine lit sans peine (c'est un entier de 32 bits).

92. La PLACE D'UNE BATTERIE ne se reporte pas (le panoramique d'ensemble d'un kit n'est pas rendu par l'écoute de l'application : rien à mesurer, donc rien d'écrit) ; son volume, si ; le plan dit « sa place reste sur l'ordinateur ». Une piste MIDI ou CV n'a rien à reporter — si faux : une batterie placée sur le côté dans le studio revient au centre sur la machine.

93. Une copie retouchée ou une version complétée ne reportent rien (elles gardent les sons du morceau, octet pour octet) : la case ne paraît pas, l'annonce de l'étape et le plan le disent (export_patch et export_insert reçoivent note=) — si faux : rien.

94. mix_report rend (piste, cran neuf, place neuve, phrase) pour les seules pistes dont quelque chose change — ou dont la place ne peut pas suivre —, pas pour toutes ; un cran qui buterait au-delà de 50 s'arrête à 50 et le plan le dit — si faux : rien.

## Tâche 14 — ce que le guide mesure

95. Les pistes sont mesurées par le MOTEUR lui-même, qui laisse voir ce qu'il mélange (Engine.taps), pas par un second calcul de la tranche : une passe du moteur donne chaque piste après sa tranche, le mélange et la sortie du Deluge — c'est le son de l'écoute qui est mesuré — si faux : rien ; un attribut de plus sur le moteur.

96. measure() reçoit trois mots-clés que le plan n'avait pas — wet= (ce que le son de chaque piste envoie déjà à la réverbération : c'est un réglage du son, pas une chose qu'on lit dans l'audio), section= et bars= (le passage mesuré), should_stop= (elle tournera dans un fil) — et ne mesure que la durée des pistes, pas la queue des retours — si faux : des mots-clés à renommer.

97. Le niveau d'une piste « quand elle joue » est la médiane de son niveau court sur les fenêtres à moins de 3 LU de la plus forte (10 LU lisaient 1,3 dB trop bas une piste qui joue quatre secondes sur seize) ; un passage de moins de trois secondes se lit sur le niveau momentané, de moins de 0,4 s d'un seul tenant — si faux : un niveau lu à 1 dB près sur les pistes clairsemées.

98. Le grave disputé (overlap) se cherche par dixièmes de seconde fenêtrés (Hann), entre 40 et 120 Hz : deux pistes se recouvrent quand, dans au moins TROIS dixièmes de seconde, chacune est à moins de 12 dB de sa propre crête grave et à moins de 6 dB de l'autre ; un grave à plus de 18 dB sous le plus fort du mélange, ou sous −60 dB, ne compte pas (sans quoi deux pistes sans grave « se recouvraient ») ; le couple se nomme batterie d'abord, basse ensuite ; la bande rendue est celle des tiers d'octave qu'elles ont en commun, le cinquième nombre l'écart médian de leurs niveaux — si faux : des seuils à déplacer ; la tâche 15 les éprouve sur 66 morceaux.

99. machine_peak est la crête APRÈS la sortie du Deluge, qui n'est pas bornée à la pleine échelle (mesuré : un mélange à +5,1 dBFS en sort à +4,5) ; sortie éteinte, c'est sum_peak — si faux : rien, c'est la machine qui est ainsi.

100. Largeur = part de l'énergie hors du centre (0 mono, 0,5 deux voies sans rapport, 1 hors phase) ; le rapport de phase est nul quand une voie se tait — si faux : rien.

## Tâche 15 — les cinq points, les trois points

101. Un point n'a qu'un constat à la fois, et c'est toujours un Finding (verdict, preuves, propositions, « C'est voulu ») — le champ Point.advice du plan n'existe pas : une carte de conseil n'a pas de « C'est voulu », et la conception en veut un sur chaque point — si faux : un champ à ajouter.

102. Les niveaux — le repère est la batterie la PLUS FORTE (une seconde batterie n'a pas de fenêtre) ; sans batterie, le repère qui met au mieux les pistes au milieu de leur fenêtre (médiane) ; « l'équilibre de départ » pose TOUS les curseurs (les pistes déjà à leur place aussi), au demi-décibel ; un curseur qui bute à +12 fait descendre tout le reste, et la SORTIE REMONTE D'AUTANT (mesuré : sans cela un morceau composé tombait à −35 LUFS, hors de portée du mastering) — si faux : des cibles à déplacer dans _BALANCES.

103. La place — « tout au centre » ne se dit que s'il y a au moins deux pistes à écarter (ni batterie ni basse) : une seule, écartée seule, ferait pencher le mélange ; la première mélodie reste au centre, les autres vont de part et d'autre deux par deux (0,25 puis 0,15 ; 0,5 puis 0,3) ; une piste hors phase (rapport < −0,3) est la seule « erreur probable » avec la saturation, et n'a PAS de proposition (la console n'y peut rien) — si faux : des placements à revoir à l'oreille.

104. Le grave — la proposition vise toujours la SECONDE piste du recouvrement ; la pompe n'est proposée que contre la piste qui la commande ; un passe-haut pour toute piste qui n'est ni la batterie ni la première basse, choisi sur son spectre mesuré (il retire ce qu'il faut dans 40–120 Hz, plus 1 dB ; ou ramène le grave à 15 % de l'énergie) ; la pompe = (ce qu'il faut retirer + 3 dB) / 12 ; une piste « porte du grave » au-delà de 25 % d'énergie sous 120 Hz, seulement s'il y a une basse et si ce grave est à moins de 12 dB de celui de la basse ou de la batterie ; deux batteries dans le même grave : rien — si faux : des seuils à déplacer.

105. Quand la pompe est à fond et le passe-haut en butée, le guide SE TAIT (le point compte comme réglé) au lieu de redire un constat sans proposition — il a été suivi jusqu'au bout — si faux : un grave encore un peu disputé n'est plus signalé ; une ligne à retirer.

106. La mesure du grave disputé a changé (écart au plan, qui disait « blocs de 100 ms, à moins de 12 dB de leur crête ») : une fenêtre d'un vingtième de seconde qui GLISSE de 12,5 ms ; « fort » = à moins de 6 dB du NIVEAU FORT de la piste (celui que 9 instants sur 10 ne dépassent pas), plus de sa crête ; une dispute ne compte que si elle dure 50 ms d'un seul tenant, et 0,3 s en tout. Mesuré sur le banc : avec la règle du plan, la pompe à fond laissait le grave « disputé » dans 44 morceaux sur 66 (la queue de la grosse caisse comptait pour un coup ; la basse d'avant le coup et le coup tombaient dans la même tranche) ; avec la règle neuve, 0 — si faux : deux constantes (_RUN_HOPS, _OVERLAP_HOPS) et un seuil.

107. Le NIVEAU d'une piste se lit AVANT sa pompe (le moteur laisse voir la piste « unducked ») : mesuré après, il tombait de 5 dB, « l'équilibre » remontait la basse, le grave se disputait de nouveau — les deux points se renvoyaient la balle (hardcore, jungle : bloqués) — si faux : une basse très pompée se lit un peu plus forte qu'on ne l'entend.

108. L'espace — « sec » : aucun envoi et moins de 0,02 de réverbération dans chaque son, où 0,02 est l'AMPLITUDE de l'envoi rapportée à son maximum, soit le cran 7 du Deluge (l'envoi suit la loi du volume : (cran/50)²) ; les propositions envoient 0,10 à la réverbération (mesuré : retour 11 à 17 dB sous la piste ; à 0,25 il n'était qu'à 3–9 dB) et 0,25 à l'écho (−15 dB) ; « tout baigne » : trois pistes au-dessus de 0,6 — si faux : des envois à doser à l'oreille.

109. La marge — « erreur probable » seulement si la sortie du Deluge est allumée, que la crête du mélange passe +3 dBFS ET qu'elle est encore au-dessus de −0,3 après la sortie ; au-dessus de 0 dBFS sans cela : « à écouter » ; les propositions ramènent la crête à −3 ou −6 dBFS, au demi-décibel ; sous −18 : « monter l'ensemble » jusqu'à −6 — si faux : rien.

110. Le mastering — la couleur se juge sur la PENTE du spectre seule (dB par décade des tiers d'octave, 50 Hz–10 kHz) ; « creusé » n'est pas relevé (le ton de la sortie ne le corrigerait pas) et « Nette » n'est pas une proposition (la saturation est l'affaire du point « marge », et l'étape a déjà son bouton) ; cible −5 dB/décade (mesuré : médiane −4,9 sur les 66 compositions, −4,2 avec ses kits), écart toléré 3 ; le ton corrige 2,7 dB/décade au plus — au-delà le constat reste, sans proposition, et renvoie au mixage — si faux : des morceaux sombres par nature (lo-fi, ambient) sont dits « sourds » : « C'est voulu ».

111. Le mastering — les crêtes se relèvent quand le limiteur retient plus de 4 dB en moyenne, et PAS sur la plage seule (écart au plan, « ou plage < 4 LU ») : mesurée, la plage d'une boucle est de 2,1 LU en médiane sans aucun limiteur ; et un morceau SOUS sa cible ne se pousse plus dès que le limiteur retient 1,5 dB — sans cela le niveau et les crêtes se renvoyaient la balle — si faux : un morceau peut rester 2 ou 3 LU sous sa cible, dit « prêt ».

112. guide.analyse rend les constats des points de l'étape SEULE (3 ou 4), mais le ruban dit l'état du mixage et du mastering à TOUTES les étapes — si faux : rien.

113. Le moteur fondait sa première tranche de calcul depuis une console au neutre : les 46 premières millisecondes d'un export avaient l'égaliseur en train d'arriver, le premier coup du morceau presque pas d'écho ni de réverbération ; corrigé (une tranche qui commence prend les réglages tels quels) — trouvé en mesurant un passe-haut — si faux : rien ; le début d'un fichier exporté change de quelques millisecondes.

## Tâche 16 — le guide branché aux étapes Mixer et Masteriser

114. La mesure du mélange est périmée d'entrée ; elle part en ENTRANT à l'étape Mixer si elle est périmée et qu'aucune n'est en cours (y revenir sans rien avoir changé ne mesure pas de nouveau), et 600 ms après le dernier geste de console fait à cette étape ; ailleurs, un geste la périme sans la refaire ; une piste muette n'en est pas, le solo n'est que pour l'oreille ; une mesure dépassée par un geste est arrêtée et jetée — si faux : une mesure de trop ou de moins, jamais un jugement sur un mélange d'avant.

115. Garder une proposition de mixage est un geste de console (« proposition de mixage », dans MIX_GESTURES) : [Défaire] le rend sans couper l'écoute ; la mesure d'avant est jetée aussitôt — les points attendent, le constat réglé ne reste pas sous les yeux — et refaite sans attendre la minuterie — si faux : rien.

116. « Avec… » hors écoute en direct joue la section la PLUS PLEINE (celle que le guide a mesurée), pas la section choisie dans la grille ; en direct, le moteur prend le mixage de la copie sans aucun rendu, et le rend à « Tel quel », à un geste de console, à une autre écoute, à l'arrêt — si faux : une section à changer.

117. À l'étape Masteriser, RIEN ne se mesure en entrant (mesuré : 10,6 s pour un morceau de 4 min 25) : les trois points attendent [Mesurer le morceau], et le guide nomme le bouton ; une mesure périmée remet les points en attente, et le mot du guide dit ce qu'il fait VRAIMENT — « Je mesure », « Je remesure » (un réglage fait à cette étape la relance seul), ou « Le morceau a changé depuis sa mesure : [Mesurer le morceau] la refait » (changé ailleurs, rien ne la relance) — si faux : une mesure automatique à l'entrée, une ligne.

118. Le niveau à pousser (« Atteindre −14 LUFS ») est calculé par mixer.reach_target dans un fil, à la suite de la mesure du morceau, À L'ÉTAPE MASTERISER SEULEMENT (pas après la mesure qu'un export demande, pendant que le fichier s'écrit), une fois par mesure, en y entrant si la mesure a fini ailleurs ; d'ici là la proposition porte son estimation ; un calcul dépassé est arrêté et jeté. Mesuré : 13 s de plus pour 4 min 25 — si faux : une proposition gardée dans les premières secondes pose l'estimation, que la mesure suivante affine.

119. « C'est voulu » ne passe plus par un geste qui s'entend (point de retour sans réécoute) — pour TOUS les constats, ceux du chantier 1 compris : la boucle ne se refait plus, les mesures ne sont plus périmées. Vu à l'étape Masteriser : déclarer un point voulu remettait les trois points en attente jusqu'à une nouvelle mesure du morceau entier — si faux : rien, le son ne change pas.

120. Le projet garde le fichier audio exporté (Project.exported, posé à la fin d'un export réussi, gardé par [Défaire] comme ce qui est écrit sur la carte) : le ruban dit « audio exporté », et le brouillon part se ranger — si faux : rien.

121. Un point de la liste est un QAbstractButton tracé à la main, pas un QPushButton — vu en PNG : la feuille de style de l'application donne aux QPushButton une hauteur minimale (20 px + 12 de marge) qui passe devant setFixedHeight ; chaque point faisait 34 px au lieu de 24, et cinq points débordaient de leur hôte. Les PadButton de la barre (QPushButton à taille fixe) subissent sans doute la même règle : à regarder à la tâche 18 — si faux : rien.

122. Sous des points qui attendent leur mesure, le guide ne dit plus « Rien n'accroche : ce que vous entendez tient debout » — son en-tête dit « a lu le morceau · pas encore mesuré » ; deux essais du chantier 1 qui se tenaient à l'étape Mixer (alors vide) retrouvent « Rien n'accroche » à l'étape Sortir — si faux : rien.

123. Un clic sur un point amène le HAUT de sa carte en haut de la zone qui défile (ensureWidgetVisible montrait le pied d'une carte plus haute que la zone, et faisait défiler une carte déjà en vue) ; la liste des points reste hors de cette zone — si faux : rien.

124. Quand rien ne sonne à l'étape Mixer (aucune section ne joue de clip, ou toutes les pistes sont muettes), les points attendent et le guide dit la phrase que la page dit déjà du morceau entier ; aucun fil n'est lancé pour un morceau sans clip placé — si faux : rien.

125. Une référence mesurée APRÈS le morceau (projet rouvert, fichier long) relance le guide : la couleur se juge alors contre elle — si faux : rien.

126. Écart au plan — _listen_advice n'a pas de branche « mixage » : le guide n'a pas de conseil (Advice) aux étapes 3 et 4, seulement des constats de points ; et l'étiquette « libellé libre » n'est pas posée sur les points (ils n'ont pas de texte de bouton : le manuel n'a rien à citer) — si faux : une branche à ajouter le jour où un conseil de mixage existe.

127. Trois essais d'écoute en direct (régler la console, défaire un geste de console, « Avec… ») comptaient les appels à atelier.raw_tracks pour prouver qu'aucune boucle n'est refaite ; le guide relit maintenant ces pistes pour sa mesure : ils comptent _render_tracks, le fil de l'écoute (aide EcouteCase._rendus_de_boucle). Deux d'entre eux ne passaient que parce que la minuterie de la mesure (600 ms) sonnait après leur attente (400 ms) : sur une machine lente — GitHub — ils auraient basculé. Les neuf mutations anciennes qui les visent échouent toujours — si faux : rien.

## Tâche 17 — aide, anglais, manuel

128. Les sections 4, 5 et 6 du manuel ne sont pas récrites de zéro (le plan disait « récrites ») : la console, les destinations, le fichier fini et le report y étaient déjà, écrits avec les tâches 11 à 13 ; s'y ajoutent ce qui manquait — les points du guide, la figure, le ruban — si faux : une relecture de style à faire d'un seul tenant.

129. Les noms des propositions du guide (« Équilibré », « Une répartition légère », « Atteindre -14 LUFS ») sont cités entre guillemets, pas entre crochets : ce ne sont pas des commandes au libellé fixe — si faux : rien.

130. La figure « console » montre le guide à côté de la console (cinq repères : le spectre, une tranche, les retours, la sortie, le guide), dessinée au QPainter comme les autres, mêmes libellés tirés du texte dans les deux langues ; son essai regarde qu'elle se dessine, à sa largeur, avec l'or des repères, le vert et l'ambre des marques — le reste se juge en PNG (regardée dans les deux langues, et dans la page de lecture) — si faux : rien.

## Tâche 18 — regarder, mesurer, consigner

131. Un bouton qu'on peut cocher se taille sur son libellé EN GRAS (_FlowButton.sizeHint, _bold_excess), et un libellé qui dépasse sa place d'un point s'abrège au lieu d'être rogné (TOLERANCE 6 → 1) — vu sur son brouillon : « 3aisser l'ensemble de 3,5 dE » ; mesuré avec de vraies polices : 141 px de place, 146 demandés par le gras. La plateforme des essais n'a pas de police (le gras y mesure comme le maigre) : l'essai remplace la mesure, le reste se regarde (sonde_bouton_gras.py) — si faux : des boutons plus larges de 2 à 6 px.

132. « Un passe-haut à 180 Hz sur Mélodie » devient « Passe-haut 180 Hz sur Mélodie » (29 signes au lieu de 34) : il tient dans son bouton et dans « Garder « … » » — le mineur de la tâche 16 est corrigé — si faux : un libellé à redire.

133. PadButton (les pads de la barre du morceau, la languette du guide) est un QAbstractButton, comme PointRow : sous la feuille de style ils faisaient 30 × 34 au lieu de 30 × 30, 26 × 34 pour la languette (mesuré). Les autres touches tracées à la main de l'application (NavPad, LedButton, LevelSwitch, ActionPad, OledDisplay) restent des QPushButton : hors de ce chantier, à mesurer au chantier 3 — si faux : rien.

134. À 980 px de large, la rangée des tranches défile de quelques dizaines de points même avec trois pistes (le retour Écho à moitié caché) : laissé — le volet de gauche garde la largeur dont le volet Tranche a besoin, et le rétrécir ferait sauter la console quand on change de volet — si faux : une largeur minimale à revoir.

135. La mémoire du rendu n'est PAS corrigée ici : rendre une piste de trois minutes demande jusqu'à 1,7 Go le temps du calcul (accords de son brouillon ; core/render.py travaille sur le son d'un seul tenant, une dizaine de tableaux de 124 Mo) ; les pistes gardées, elles, sont sur le disque (220 Mo) et ne pèsent rien en mémoire. Rendre par tranches toucherait le chemin d'écoute vérifié contre la machine : dit dans ameliorations.md, à décider avec lui — si faux : un morceau de dix minutes peut manquer de mémoire sur une machine de 8 Go ; le calcul devrait alors s'arrêter sur un message (non essayé).

136. 39 mutations des tâches 2 à 12 ne retrouvaient plus leur texte (code récrit par les tâches suivantes) : 34 mises à jour par rang dans un bloc « rafraîchi à la tâche 18 » en fin de fichier, 5 retirées (celles de _render_mix, remplacé à la tâche 10 par _render_tracks et _bounce, qui ont les leurs) — si faux : rien.

137. atelier.render_tracks n'a plus d'appelant hors des essais depuis la tâche 13 (l'export passe par export_master) : gardée, comme les autres fonctions publiques éprouvées et décrites dans SPEC.md ; l'arrêt qu'elle rend est de nouveau regardé par un essai — si faux : une fonction morte à retirer.

138. Les sections 4.60 et 5.41 de SPEC.md décrivent le chantier d'un seul tenant (le son, puis l'écran) plutôt que tâche par tâche ; REPRISE.md §3 duosexagies est le journal (mesures, revue des écrans, relecture, erreurs) ; le document des décisions reprend chaque ligne « Ruling » du registre, tâche par tâche — si faux : rien.

## Relecture finale

139. Sans moteur compilé, la mesure du mélange ne part qu'en entrant à l'étape Mixer ou en gardant une proposition ; après un geste, les points attendent et le guide dit « je ne le remesure qu'en revenant à cette étape » ; le niveau à pousser ne se calcule pas (la proposition garde son estimation) — une installation avec numba, la sienne et les paquets publiés, n'en voit rien — si faux : sans numba, le guide du mixage demande un aller-retour d'étape après chaque geste.

140. La mesure du guide et l'écoute peuvent rendre deux fois la même piste quand elles partent ensemble (elles partagent le cache de la page, sans verrou) : laissé — même résultat, du calcul en trop, une fois ; un verrou ferait attendre l'écoute derrière la mesure — si faux : un verrou à poser.

## Points mineurs, laissés et notés

Sauf mention, aucun n'a été corrigé — à toi de dire lesquels le méritent.

* Le hasard d'une voix est tiré du nom affiché du son (render._graine(sound.name)) : un son sans nom ne sonne pas pareil à la page Morceaux et à l'atelier, ni en français et en anglais. (tâche 7)
* Sur son brouillon, le libellé « Un passe-haut à 180 Hz sur Mélodie » est coupé dans son bouton et dans « Garder « … » » — à la revue des écrans (tâche 18). (tâche 16) — **corrigé à la tâche 18**
* Après une mesure du mélange qui échoue, la barre d'état dit l'erreur mais le mot du guide dit « Rien ne sonne dans ce morceau » (relecture finale)
* Un point de la liste du guide (PointRow) ne dessine pas d'anneau de focus au clavier (relecture finale)
* Le manuel ne dit pas que, sans numba, le guide ne remesure le mélange qu'en revenant à l'étape — l'écran le dit (relecture finale)
