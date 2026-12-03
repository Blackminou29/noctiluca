# Le grand rouleau (chantier 4, partie A) — plan de réalisation

> **Pour qui exécute :** le plan se suit tâche par tâche (`superpowers:executing-plans`), dans
> cette session, sans sous-agent. Les cases `- [ ]` se cochent au fur et à mesure.

**But :** un rouleau de piano où l'on travaille — une fenêtre en grand qui défile et se
grossit, et des notes qu'on déplace et qu'on rallonge en les tirant.

**Architecture :** `ClipView` (`ui/widgets/atelierviews.py`) apprend quatre gestes et un mode
défilant, par une grille **virtuelle** : sa géométrie rend une grille plus grande que la vue,
décalée du défilement, et le tracé est rogné — les formules d'aujourd'hui tiennent, le rouleau
de l'atelier ne change pas d'un pixel. La fenêtre (`ui/clipeditor.py`) n'est qu'une seconde
vue du clip choisi : ses signaux vont aux mêmes gestes de la page Atelier, qui nourrit les
deux vues ensemble. Les règles des notes vivent dans `core/atelier.py`, sans Qt.

**Outils :** Python 3.13, PyQt6, numpy ; `unittest` et `pytest` ; **aucun paquet nouveau**.

**Conception :** `docs/superpowers/specs/2026-11-28-chantier-4-finir-des-deux-cotes-design.md` (§5)

## Contraintes de tout le plan

* Celles de la refonte : français partout (docstrings, commentaires, noms d'essais ;
  identifiants en ASCII) ; tout texte visible par `tr()` / `N_()` / `plural()`, sa traduction
  dans `delugeapp/i18n/en/<module>.py` (`catalogue.py MODULE.py AJOUTS.py`) ; toute commande
  neuve expliquée (`ui/aide.py`) et citée sous son libellé exact dans les deux manuels ; un
  essai d'interface **clique** ; chaque correctif retiré une fois (`mutation.py`) ; aucune
  écriture sur la carte ; fichiers en CRLF, aucun correctif par heredoc ; de 980 × 640 à
  1 920 px sans barre horizontale, chaque écran regardé en PNG ; **pas de commit**, un
  instantané par tâche (`instantane.py c4a-tN`).
* Les essais d'interface vont dans `tests/test_ui.py` (son application Qt et ses remparts sont
  ceux du module) ; ceux du cœur dans `tests/test_atelier.py`.
* Une pièce tracée à la main et de taille fixe est un `QAbstractButton`.
* On ne modifie ni source, ni essai, ni manuel, ni catalogue pendant qu'une suite ou une
  campagne de mutations tourne.
* Suite complète : `python -m pytest tests -q -p no:cacheprovider`, sortie gardée dans un
  fichier ; registre : `.superpowers/sdd/2026-11-28-chantier-4a-grand-rouleau/progress.md`
  (`registre4.py a LIGNES.txt`).
* **Clôture d'une tâche** : ses essais au vert, puis la suite entière ; ses écrans en PNG,
  regardés ; ses mutations (`mutations_c4a_tN.py`) ; l'instantané ; ses lignes au registre,
  décisions (`Ruling:`) comprises.

## Ce que la relecture doit viser

1. **Un clip qui change sous la fenêtre** : on change de piste, on défait, on supprime le
   clip, on ouvre un autre morceau pendant que l'éditeur est ouvert — il montre le clip
   choisi, ou son écran vide ; jamais un clip qui n'existe plus — tâche 5.
2. **Tirer hors de la grille** : une note tirée au-delà du clip, sous le do −2, sur une autre
   note, ou lâchée hors de la fenêtre — rien ne lève, la note reste entière et dans le clip —
   tâches 1 et 2.
3. **Des notes qui ne tombent pas sur la grille** (un MIDI importé, un groove : départ à
   2,37 pas) : on les attrape, on les déplace d'un nombre entier de pas, elles gardent leur
   écart — tâches 1 et 2.
4. **Le rouleau de l'atelier inchangé** quand il ne défile pas : mêmes pixels qu'avant — tâche 4.
5. **Fermer l'application, l'éditeur ouvert ; quitter l'atelier, l'éditeur ouvert** : pas de
   fenêtre orpheline, pas de plantage — tâche 5.

---

### Tâche 1 : les règles — déplacer, rallonger, forcer

**Fichiers :** `delugeapp/core/atelier.py` ; `tests/test_atelier.py` ;
`delugeapp/i18n/en/core_atelier.py`.

**Interfaces — produit :**

```python
def move_note(project, uid: int, key: str, note: int, step: int,
              to_note: int, to_step: int) -> NoteEvent | None
def resize_note(project, uid: int, key: str, note: int, step: int,
                length: float) -> NoteEvent | None
def set_note_velocity(project, uid: int, key: str, note: int, step: int,
                      velocity: int) -> int | None
```

`(note, step)` désigne la note de hauteur `note` qui **sonne** à la case `step` (comme
`accent_note`). `None` : pas de note là, ou le geste est refusé.

* `move_note` : le départ avance de `to_step − step` pas entiers (un départ à 2,37 reste à
  x,37), la hauteur devient `to_note` ; ramené dans le clip (départ ≥ 0, départ < longueur du
  clip, hauteur 0–127) ; la durée est gardée, coupée à la fin du clip et au départ de la
  note suivante de même hauteur. Refusé (`None`, rien ne bouge) si le nouveau départ tombe
  **dans** une autre note de même hauteur. Piste à une voix : les notes que la note déplacée
  recouvre sont retirées (comme `toggle_note`). Une note lâchée où elle était : `None`.
* `resize_note` : la durée devient `length` pas (au moins 0,25), coupée à la fin du clip et
  au départ de la note suivante de même hauteur — de la note suivante tout court sur une
  piste à une voix.
* `set_note_velocity` : force de 1 à 100 pour toutes les notes touchées ; rend la force posée.
* Tous lèvent `ValueError("clip inconnu")` pour une batterie, comme `toggle_note`.

- [x] **Étape 1 : les essais d'abord** — classe `TestDeplacerUneNote` dans `test_atelier.py` :
  `test_une_note_se_deplace_en_temps_et_en_hauteur`,
  `test_un_depart_hors_grille_garde_son_ecart` (2,37 → +3 pas → 5,37),
  `test_elle_reste_dans_le_clip` (au-delà de la fin, avant 0, sous 0, au-dessus de 127),
  `test_sa_duree_s_arrete_a_la_note_suivante_de_meme_hauteur`,
  `test_elle_ne_se_pose_pas_dans_une_autre_note` (refus, rien ne bouge),
  `test_une_piste_a_une_voix_perd_les_notes_recouvertes`,
  `test_lachee_ou_elle_etait_rien_ne_change`,
  `test_rallonger_s_arrete_a_la_fin_du_clip_et_a_la_suivante`,
  `test_raccourcir_garde_un_quart_de_pas`,
  `test_la_force_exacte_se_pose_entre_1_et_100`,
  `test_une_batterie_refuse_ces_gestes`.
- [x] **Étape 2 :** les lancer — ils échouent (`AttributeError`).
- [x] **Étape 3 :** écrire les trois fonctions, après `toggle_note`.
- [x] **Étape 4 :** les essais passent ; `test_atelier.py` entier au vert.

### Tâche 2 : les gestes du rouleau

**Fichiers :** `delugeapp/ui/widgets/atelierviews.py` ; `tests/test_ui.py`.

**Interfaces — produit (signaux de `ClipView`) :**

```python
noteMoved = pyqtSignal(int, int, int, int)    # hauteur, case saisie, hauteur d'arrivée, case d'arrivée
noteResized = pyqtSignal(int, int, int)       # hauteur, une case où elle sonne, durée en pas
noteForced = pyqtSignal(int, int, int)        # hauteur, une case où elle sonne, force 1–100
keyPressed = pyqtSignal(int)                  # une touche du clavier
rowPressed = pyqtSignal(str)                  # le nom d'une rangée de batterie
cellHovered = pyqtSignal(object)              # (hauteur ou rangée, case) ou None
```

et, pour les essais : `note_rect(note, step) -> QRectF` (le pad de la note qui sonne là),
`edge_point(note, step) -> QPointF` (un point de son bord droit), `force_point(index, force)`.

* Appui gauche sur une note : à moins de 6 px de son bord droit (et si elle fait au moins
  12 px) → on la **rallonge** ; ailleurs → on la **tient**. Tenue et lâchée dans la même
  case : `noteToggled` (elle se retire, comme avant). Tenue et tirée d'au moins une case :
  son contour suit la souris, et le lâcher émet `noteMoved`.
* Appui sur une barre de la bande des forces : tirer en hauteur règle la force (aperçu en
  direct), le lâcher émet `noteForced`.
* Appui sur le clavier : `keyPressed` ; sur le nom d'une rangée de batterie : `rowPressed`.
* Le curseur dit le geste : ↔ sur un bord, main ouverte sur une note, doigt ailleurs.
* Lâcher hors de la grille : la note va à la case la plus proche (temps et hauteur bornés).

- [x] **Étape 1 : les essais** — classe `TestLesGestesDuRouleau` (vue seule, sans page) :
  `test_tirer_une_note_la_deplace` (appui, mouvement, lâcher réels ; le signal porte les
  quatre nombres), `test_un_clic_sans_bouger_la_retire_encore`,
  `test_tirer_son_bord_droit_la_rallonge`, `test_une_note_courte_se_tient_tout_entiere`,
  `test_tirer_une_barre_de_force`, `test_une_touche_du_clavier_s_annonce`,
  `test_le_nom_d_une_rangee_s_annonce`, `test_lachee_hors_de_la_grille_elle_y_revient`,
  `test_le_curseur_dit_le_geste`, `test_la_case_survolee_s_annonce`.
- [x] **Étape 2 :** ils échouent.
- [x] **Étape 3 :** les gestes dans `ClipView` (`mousePressEvent`, `mouseMoveEvent`,
  `mouseReleaseEvent`, aperçus dans `_paint_notes`).
- [x] **Étape 4 :** au vert, ainsi que les essais d'avant du rouleau
  (`TestLAtelierDessineALaMain`, `-k "rouleau or dessine or clip"`).

### Tâche 3 : la page écoute les gestes

**Fichiers :** `delugeapp/ui/pages/atelier.py` ; `delugeapp/ui/aide.py` ;
`delugeapp/i18n/en/ui_pages_atelier.py` ; `tests/test_ui.py`.

* `_note_moved`, `_note_resized`, `_note_forced` : un point de retour chacun (« note
  déplacée », « longueur d'une note », « force d'une note »), le geste du cœur, `_show_clip`,
  un mot (« Mi 3 : déplacée au pas 5 », « … : 6 pas », « … : force 82 ») ; un geste refusé
  rend son point de retour et dit pourquoi.
* `_key_pressed(note)` / `_row_pressed(name)` : la note seule, avec le son de la piste
  (`render.render_sound`, 1,2 s ; pour une batterie, le coup de la rangée) — sauf si une
  écoute est en cours : « L'écoute en cours joue déjà ce son. »
* La phrase sous le rouleau dit les gestes neufs.

- [x] **Étape 1 : les essais** — dans `TestLAtelierDessineALaMain` :
  `test_tirer_une_note_la_deplace_dans_le_morceau` (souris réelle sur `page._clip_view` ;
  [Défaire] la rend), `test_un_deplacement_refuse_ne_laisse_pas_de_pas_a_defaire`,
  `test_rallonger_une_note_a_la_souris`, `test_la_force_tiree_se_lit_dans_le_message`,
  `test_une_touche_fait_entendre_la_note` (le rendu demandé porte la hauteur),
  `test_une_touche_n_interrompt_pas_l_ecoute`.
- [x] **Étape 2 :** ils échouent.
- [x] **Étape 3 :** les quatre gestes, branchés dans `_build_notes…` ; le catalogue.
- [x] **Étape 4 :** au vert ; `test_i18n.py` au vert.

### Tâche 4 : le rouleau qui défile

**Fichiers :** `delugeapp/ui/widgets/atelierviews.py` ; `tests/test_ui.py`.

**Interfaces — produit :**

```python
ClipView.set_scrollable(on: bool) -> None
ClipView.is_scrollable() -> bool
ClipView.row_px() -> float ; ClipView.set_row_px(px: float) -> None      # 10–36 (batterie 20–60)
ClipView.step_px() -> float ; ClipView.set_step_px(px: float | None) -> None   # None : tient dans la largeur
ClipView.scroll_offset() -> tuple[float, float] ; ClipView.scroll_to(x: float, y: float) -> None
ClipView.fit() -> None                    # temps dans la largeur, notes du clip au milieu
ClipView.visible_notes() -> tuple[int, int]
```

* `_note_geometry()` et `_drum_geometry()` rendent la grille **virtuelle** ; `_view_grid()`
  rend la partie visible ; le tracé des notes, du fantôme, des marques et des courbes est
  rogné à la vue ; clavier, numéros de mesure et bande des forces rognés à leur bande.
* Mode défilant : toutes les hauteurs (0–127) ; deux `QScrollBar` enfants ; molette, Maj,
  Ctrl, Ctrl+Maj (§5.2 de la conception) ; tirer près d'un bord fait défiler (minuterie de
  40 ms) ; `set_playhead` fait suivre la vue quand le temps dépasse la largeur.
* `set_clip` d'un **autre** clip recentre ; le même clip garde le défilement.

- [x] **Étape 1 : les essais** — classe `TestLeRouleauQuiDefile` :
  `test_il_montre_tout_le_clavier`, `test_ses_notes_sont_au_milieu_a_l_ouverture`,
  `test_un_clip_vide_s_ouvre_autour_du_do_3`, `test_la_molette_defile_en_hauteur`,
  `test_maj_molette_defile_dans_le_temps`, `test_ctrl_molette_grossit_les_hauteurs`,
  `test_un_clic_apres_defilement_pose_la_bonne_note` (aller-retour `note_center` /
  `note_at`), `test_le_clavier_reste_en_place`, `test_tirer_pres_du_bord_fait_defiler`,
  `test_la_tete_de_lecture_est_suivie`, `test_une_batterie_defile_aussi`,
  `test_le_meme_clip_garde_son_defilement`,
  `test_sans_defilement_rien_ne_change` (l'image d'un rouleau non défilant, comparée à celle
  gardée de `33802ac`).
- [x] **Étape 2 :** ils échouent.
- [x] **Étape 3 :** le mode défilant.
- [x] **Étape 4 :** au vert ; les essais des tâches 2 et 3 aussi.

### Tâche 5 : l'éditeur de clip

**Fichiers :** `delugeapp/ui/clipeditor.py` (neuf) ; `delugeapp/ui/pages/atelier.py` ;
`delugeapp/ui/icons.py` (« expand ») ; `delugeapp/ui/aide.py` (`"ClipEditor"`) ;
`delugeapp/ui/mainwindow.py` (la fenêtre des raccourcis, la fermeture) ;
`delugeapp/i18n/en/ui_clipeditor.py` (neuf) ; `tests/test_ui.py`.

**Interfaces — produit :**

```python
class ClipEditor(QWidget):                 # Qt.WindowType.Window, non modale
    view: ClipView                         # en mode défilant
    listen_button, loop_button, context_button, undo_button, redo_button
    brush: QComboBox ; zoom_in_rows, zoom_out_rows, zoom_in_time, zoom_out_time, fit_button
    octave_down_button, octave_up_button ; readout: QLabel ; info: QLabel
    def show_clip(self, track, clip, rows, color, editable) -> None
    def set_title(self, text: str) -> None
AtelierPage._open_clip_editor() -> None    # le pad [Agrandir] du rouleau, et F11
AtelierPage.clip_editor() -> ClipEditor | None
```

* La page nourrit les deux vues dans `_show_clip`, `_mark_clip`, `_follow_playback`,
  `_end_playback` (une seule boucle sur « les vues du clip »).
* Les commandes de l'éditeur appellent les gestes de la page ; [En boucle] et [Avec le
  morceau] gardent le même état que ceux de l'atelier ; [Défaire] et [Refaire] s'allument
  ensemble.
* Le pinceau de l'éditeur et celui de la page sont le même réglage.
* Sa place et sa taille se gardent (`clipeditor/geometry`, le magasin de la fenêtre).
* Échap la ferme ; Espace écoute ou arrête ; la fermer ne change rien au morceau.
* La fenêtre de l'application la ferme en se fermant ; quitter l'atelier la laisse ouverte
  (elle montre toujours le clip choisi).

- [x] **Étape 1 : les essais** — classe `TestLEditeurDeClip` :
  `test_agrandir_ouvre_la_fenetre_sur_le_clip_choisi` (clic sur le pad),
  `test_f11_l_ouvre_aussi`, `test_dessiner_dans_l_editeur_dessine_dans_le_morceau`,
  `test_il_suit_la_piste_choisie`, `test_un_clip_supprime_le_vide`,
  `test_defaire_depuis_l_editeur`, `test_la_boucle_est_le_meme_reglage`,
  `test_le_pinceau_est_le_meme_reglage`, `test_la_souris_dit_la_note_et_sa_place`,
  `test_ses_commandes_s_expliquent` (`aide.manquantes(fenetre, "ClipEditor") == []`),
  `test_echap_la_ferme`, `test_fermer_l_application_la_ferme`,
  `test_il_retient_sa_place`, `test_la_fenetre_des_raccourcis_dit_f11`.
- [x] **Étape 2 :** ils échouent.
- [x] **Étape 3 :** la fenêtre, le pad, le raccourci, le registre des explications.
- [x] **Étape 4 :** au vert ; rendue en PNG (1 440 × 900 et 980 × 640, synthé et batterie,
  français et anglais), regardée.

### Tâche 6 : le manuel

**Fichiers :** `delugeapp/docs/manuel.fr.md`, `manuel.en.md` ; `delugeapp/ui/manuel_dessins.py`
(si une figure aide) ; `tests/test_ui.py` (les essais du manuel).

* Le chapitre de l'atelier, volet Notes : les gestes (tableau), l'éditeur de clip
  ([Agrandir], F11, molette, grossissement), les touches du clavier.
* Le tableau des raccourcis : F11.

- [x] **Étape 1 :** les essais du manuel disent ce qui manque (`-k manuel`) — au rouge.
- [x] **Étape 2 :** écrire, dans les deux langues.
- [x] **Étape 3 :** au vert.

### Tâche 7 : regarder, mesurer, consigner

- [x] **Étape 1 :** la revue des écrans — l'éditeur (deux tailles, synthé et batterie, deux
  langues), l'étape Développer de l'atelier aux trois tailles, comparée par programme à
  celle de `33802ac`.
- [x] **Étape 2 :** les mesures — le tracé d'un rouleau défilant de 128 hauteurs × 16
  mesures ; un déplacement de note de bout en bout.
- [x] **Étape 3 :** la relecture (les cinq points ci-dessus), ses correctifs par essai rouge.
- [x] **Étape 4 :** la campagne de mutations de la partie ; la suite entière, pytest et
  unittest.
- [x] **Étape 5 :** SPEC, REPRISE, `ameliorations.md`, README (compte des essais) ; le
  document des décisions ; la mémoire.
