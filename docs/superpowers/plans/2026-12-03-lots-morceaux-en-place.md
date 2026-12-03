# Les lots de volume touchent aussi les morceaux, en place

> Suite de la partie B du chantier 4 (`2026-11-28-chantier-4b-lots.md`). Le
> 3 décembre 2026, à la question laissée par la partie B — régler les pistes
> des morceaux en place, ou en versions neuves numérotées —, l'utilisateur a
> répondu : **en place**. Registre : celui de la partie B
> (`.superpowers/sdd/2026-11-28-chantier-4b-lots/progress.md`), lignes
> « Suite (3 décembre) ».

**But :** [Volume par lots…] sur la page Morceaux : le volume des pistes de
synthé et des pistes de kit des morceaux affichés (ou choisis) décale d'un
même écart — ou se met au même cran —, en réécrivant le morceau **en place**,
avec la même preuve, le même original gardé hors de la carte et le même
retour que pour les presets et les kits.

**Pourquoi c'est une exception à la règle, et pourquoi elle tient :** la
règle « un morceau n'est jamais réécrit » vient de ce qu'on ne sait pas
prouver qu'un aller-retour lecture/écriture par le modèle est stable à
l'octet (mémoire « Règle de non-destruction »). Le lot ne fait pas cet
aller-retour : il remplace dix caractères par dix dans le texte du fichier,
prouve qu'aucun autre octet ne change et que le relevé du texte récrit
retrouve les mêmes volumes (`batch.verify`), garde l'original hors de la
carte et sait le remettre (`batch.undo`). C'est la seule écriture d'un
morceau que l'application fait en place ; elle s'écrit noir sur blanc dans
la SPEC et le manuel.

**Ce qui existe déjà** (partie B) : le relevé des morceaux
(`batch.read_spots(…, "song")` — `instrumentClip/soundParams` et
`instrumentClip/kitParams`, l'instrument d'aucun clip chez lui), le plan à
deux réglages (pistes de synthé, pistes de kit), la fenêtre qui sait montrer
un lot de morceaux. `batch.apply` refuse (`PermissionError`).

## Tâche 1 — le cœur écrit un morceau

- [x] Essai rouge d'abord : `test_un_morceau_se_regle_en_place`
  (remplace `test_un_morceau_ne_se_reecrit_pas`) — un morceau écrit par
  l'application, −3 dB aux synthés, +1,5 dB aux kits : récrit ; même
  taille ; seuls les octets des volumes diffèrent ; relu par le modèle
  (`Song.load`) ; relevé de nouveau, chaque volume à sa valeur ; l'original
  dans le dossier du lot ; [Annuler le dernier lot] rend l'octet d'origine.
- [x] `batch.apply` accepte les morceaux ; la docstring du module dit
  l'exception et pourquoi elle tient.
- [x] Mutations (`mutations_c4b_t8.py`).

## Tâche 2 — sur une vraie copie de ses 56 morceaux

- [x] `c4b_verifie_carte.py` : la branche des morceaux écrit sur la copie
  (jamais dans la copie fantôme) — chaque morceau comparé à son original
  (seules les places des volumes), relu par le modèle, relevé de nouveau ;
  puis annulé : chaque empreinte d'origine retrouvée.

## Tâche 3 — la page Morceaux

- [x] Essais qui cliquent : [Volume par lots…] au niveau avancé, son
  infobulle ; les morceaux affichés baissent ; [Annuler le dernier lot]
  les remet ; la fenêtre montre les deux réglages.
- [x] Le bouton (comme Presets et Kits) ; les textes qui disaient « un
  morceau n'est jamais réécrit » ; catalogue anglais ; aide.

## Tâche 4 — dire et clore

- [x] Manuels (fr, en) : la page Morceaux, la section du volume par lots
  (l'encadré « Ce qu'un lot ne change pas » change), le tableau des
  commandes ; SPEC §4.62 et §5.44 ; REPRISE ; `ameliorations.md` (la
  question part ; un essai sur la machine entre en §5) ; mémoire.
- [x] Relecteur neuf sur tout le travail (il écrit sur sa carte), essais
  rouges pour ce qu'il trouve ; suites entières ; mutations.
