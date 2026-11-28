# Cinq espaces, une façade (chantier 3) — plan de réalisation

> **Pour qui exécute :** le plan se suit tâche par tâche (`superpowers:executing-plans`), dans
> cette session, sans sous-agent. Les cases `- [x]` se cochent au fur et à mesure.

**But :** douze pages rangées en cinq espaces, sous une seule façade — la colonne et la barre
du haut de la maquette validée, le lecteur du studio dans la barre du haut, les mêmes surfaces
partout — et un manuel refait autour du parcours.

**Architecture :** les douze pages restent ce qu'elles sont (clés, commandes, essais) ; un
module sans Qt (`ui/spaces.py`) dit à quel espace chacune appartient ; la fenêtre
(`ui/mainwindow.py`) n'a plus que cinq pads et loge dans sa barre du haut le lecteur que la
page affichée lui offre (`Page.top_deck()`) ; l'en-tête commun (`ui/pages/base.py`) montre
les onglets de l'espace ; les pièces de façade sont tracées au `QPainter`
(`ui/widgets/chrome.py`).

**Outils :** Python 3.13, PyQt6, numpy ; `unittest` et `pytest` ; **aucun paquet nouveau**.

**Conception :** `docs/superpowers/specs/2026-11-27-studio-chantier-3-cinq-espaces-design.md`

## Contraintes de tout le plan

* Celles des chantiers 1 et 2 : français partout (docstrings, commentaires, noms de tests ;
  identifiants en ASCII) ; tout texte visible par `tr()` / `N_()` / `plural()`, sa traduction
  dans `delugeapp/i18n/en/<module>.py` (`catalogue.py MODULE.py AJOUTS.py`) ; toute commande
  neuve expliquée (`ui/aide.py`, ou son infobulle pour une pièce de façade) et citée sous son
  libellé exact dans les deux manuels ; un test d'interface **clique** ; chaque correctif
  retiré une fois (`mutation.py`, en arrière-plan) ; aucune écriture sur la carte ; fichiers
  en CRLF, aucun correctif par heredoc (`remplace.py`, Write, Edit) ; de 980 × 640 à
  1 920 px sans barre horizontale, chaque écran regardé en PNG ; **pas de commit**, un
  instantané par tâche (`instantane.py c3-tN`).
* **Les clés des douze pages ne changent pas**, ni leurs adresses (`Health#Doublons`).
* **Une page se suffit** : construite seule, elle garde toutes ses commandes à l'écran.
* Une pièce tracée à la main et de taille fixe est un `QAbstractButton`, jamais un
  `QPushButton` (la feuille de style lui impose une hauteur).
* La plateforme des essais n'a pas de police : une mesure de texte s'y remplace, et ce qui
  dépend des vraies polices se **regarde** (`rendu_pages.py`, sans `QT_QPA_PLATFORM`).
* On ne modifie ni source, ni essai, ni manuel, ni catalogue pendant qu'une suite ou une
  campagne de mutations tourne.
* Suite complète : `python -m pytest tests -q -p no:cacheprovider`, sortie gardée dans un
  fichier ; registre : `.superpowers/sdd/2026-11-27-studio-chantier-3/progress.md`
  (`registre3.py`).
* **Clôture d'une tâche** : ses essais au vert, puis la suite entière ; ses écrans en PNG à
  980 × 640 et 1 440 × 900, regardés ; ses mutations (`mutations_c3_tN.py`) ; l'instantané ;
  ses lignes au registre, décisions (`Ruling:`) comprises.

## Ce que la relecture doit viser

1. **L'état de fenêtre d'avant** (`window/rail = narrow`, `window/page = Generator`, pas de
   `window/spaces`) : la fenêtre s'ouvre sur le générateur, dans « Sons », colonne intacte —
   tâches 1 et 3.
2. **Une page qui ne se construit pas**, ou dont le lecteur lève : la barre du haut montre le
   lecteur commun, les autres pages restent atteignables — tâches 2 et 5.
3. **Sans sortie audio, sous `winsound`, sans lecteur** (`ctx.player` à `None`) : le niveau de
   sortie reste au repos, la touche d'écoute est éteinte ou joue en silence, rien ne lève —
   tâches 4 et 6.
4. **980 × 640 en anglais, et 1 920 px** : rien de coupé ni de débordant dans la colonne, la
   barre du haut, l'en-tête d'une page — tâches 2, 4, 5 et 10.
5. **Quitter l'atelier pendant qu'il joue, et fermer la fenêtre son lecteur logé en haut** :
   l'écoute s'arrête depuis n'importe quelle page, rien ne plante à la fermeture — tâche 5.

---

### Tâche 1 : Les cinq espaces — le modèle et la navigation

**Fichiers :** créer `delugeapp/ui/spaces.py`, `delugeapp/i18n/en/ui_spaces.py` ; modifier
`delugeapp/ui/mainwindow.py`, `delugeapp/i18n/en/ui_mainwindow.py`, `delugeapp/autotest.py`
si besoin ; essais : `tests/test_ui.py` (`TestLesEspaces`, `TestLesCinqEspaces`).

**Interfaces — produit :**

```python
# ui/spaces.py — sans Qt
@dataclass(frozen=True)
class PageInfo:  key: str; title: str; icon: str; hint: str      # textes N_()
@dataclass(frozen=True)
class Space:     key: str; title: str; icon: str; pages: tuple[str, ...]; hint: str
SPACES: tuple[Space, ...]     # accueil, studio, sons, deluge, reglages
PAGES: dict[str, PageInfo]    # les douze pages, dans l'ordre des espaces
def space(key: str) -> Space | None
def space_of(page: str) -> Space | None
def siblings(page: str) -> tuple[str, ...]     # () pour une clé inconnue
def mark(space_key: str) -> str                # "1" … "5"
def remembered(text: str) -> dict[str, str]    # « sons=Kits;deluge=Health » → dict, clés et pages connues seulement
def remember(pages: dict[str, str]) -> str

# ui/mainwindow.py
def open_space(self, key: str) -> None    # la dernière page vue de l'espace, la première à défaut
def open_tab(self, index: int) -> None    # la page de ce rang dans l'espace affiché ; rien au-delà
def current_space(self) -> str
self._space_page: dict[str, str]
_SPACES_KEY = "window/spaces"
```

Valeurs : `accueil` = (`Dashboard`, `Toolbox`) ; `studio` = (`Atelier`,) ; `sons` =
(`Synths`, `Kits`, `Samples`, `Generator`) ; `deluge` = (`Songs`, `Health`, `Hub`, `Daw`) ;
`reglages` = (`Settings`,). Titres : Accueil, Atelier, Sons, Deluge, Réglages. Icônes :
`home`, `atelier`, `samples`, `deluge` (neuve, tâche 3 ; `midi` d'ici là), `settings`.
`_page_classes()` rend les classes dans l'ordre de `PAGES`.

- [x] **Étape 1 : les essais du modèle** (`TestLesEspaces`, sans fenêtre) —
  `test_chaque_page_a_un_espace_et_un_seul` (les douze clés de `_page_classes()`, une fois
  chacune) ; `test_titre_et_icone_sont_ceux_de_la_page` (`PAGES[k].title == classe.TITLE`,
  de même l'icône) ; `test_les_onglets_d_une_page` (`siblings("Kits") == ("Synths", "Kits",
  "Samples", "Generator")`, `siblings("Nulle") == ()`) ; `test_la_memoire_ne_garde_que_le_connu`
  (`remembered("sons=Kits;deluge=Nulle;x=y") == {"sons": "Kits"}` ; aller-retour par
  `remember`).
- [x] **Étape 2 : les voir échouer** — `python -m pytest tests/test_ui.py -q -p
  no:cacheprovider -k TestLesEspaces` → `ModuleNotFoundError`.
- [x] **Étape 3 : écrire `ui/spaces.py`** et son catalogue.
- [x] **Étape 4 : les essais de la navigation** (`TestLesCinqEspaces(MainWindowCase)`) —
  `test_ouvrir_un_espace_montre_sa_premiere_page` (`open_space("sons")` → `Synths`) ;
  `test_un_espace_se_souvient_de_sa_page` (`go_to("Kits")`, `open_space("accueil")`,
  `open_space("sons")` → `Kits`) ; `test_ctrl_1_a_5_menent_aux_espaces` (les actions de la
  fenêtre : `Ctrl+3` → `sons`, `Ctrl+5` et `Ctrl+,` → `Settings` ; plus de `Ctrl+6` à
  `Ctrl+0`) ; `test_alt_1_a_4_menent_aux_onglets` (dans `sons`, `Alt+3` → `Samples` ; dans
  `studio`, `Alt+2` ne fait rien) ; `test_ctrl_g_et_ctrl_m_tiennent` ;
  `test_la_memoire_des_espaces_se_retient` (fermer, rouvrir : `open_space("sons")` → `Kits`) ;
  `test_un_etat_d_avant_s_ouvre_sans_surprise` (magasin : `window/rail = narrow`,
  `window/page = Generator`, rien d'autre → page `Generator`, `current_space() == "sons"`) ;
  `test_un_espace_inconnu_est_ignore`.
- [x] **Étape 5 : les voir échouer**, puis écrire `open_space`, `open_tab`,
  `current_space`, la mémoire (lue dans `_restore_state`, écrite dans `_save_state`) et les
  raccourcis ; `_page_marks` et les chiffres des pads de la colonne s'en vont (la colonne
  elle-même attend la tâche 3) ; `_show_shortcuts` dit les nouveaux raccourcis.
- [x] **Étape 6 :** récrire les essais que cela change (`test_raccourcis_de_navigation`,
  `TestLesFiguresDuManuelSuiventLesPages` si elle lit `_page_marks` — la figure se refait à la
  tâche 12 : d'ici là l'essai ne compare que l'ordre des pages). **Clôture.**

### Tâche 2 : L'en-tête d'une page — les onglets de l'espace

**Fichiers :** modifier `delugeapp/ui/widgets/chrome.py`, `delugeapp/ui/pages/base.py`,
`delugeapp/ui/mainwindow.py` (rien, si `navigateRequested` est déjà branché), catalogues ;
essais : `tests/test_ui.py` (`TestLesOngletsDeLEspace`, `TestLaFacadePages` récrit).

**Interfaces — consomme :** `spaces.siblings`, `spaces.PAGES`, `spaces.space_of`.
**Produit :**

```python
# ui/widgets/chrome.py
class TabPad(QAbstractButton):          # cochable ; coché = la page affichée
    HAUTEUR = 34
    def __init__(self, key: str, title: str, icon_name: str, color: str, parent=None)
    def key(self) -> str
    def color(self) -> str
    def set_compact(self, compact: bool) -> None      # l'icône seule
    def is_compact(self) -> bool

# ui/pages/base.py
class Page:
    navigateRequested = pyqtSignal(str)               # un onglet demande une page
class PageHero(QFrame):
    tabClicked = pyqtSignal(str)
    HAUTEUR = 50
    def __init__(self, title, subtitle="", color=GOLD, icon_name="", seed=0, key="", parent=None)
    tabs: dict[str, TabPad]       # l'espace de `key`, dans l'ordre ; la page seule à défaut
    hint: QLabel | None           # la phrase de la page
    actions: QHBoxLayout
    def title(self) -> str
    def color(self) -> str
def page_header(title, subtitle="", color=GOLD, icon_name="", seed=0, key="")
```

Un onglet prend la couleur de **sa** page (`page_color`) : allumé plein pour la page
affichée, en veilleuse pour les autres. Infobulle : « Kits — ce qu'on y fait  (Alt+2) »,
d'après `PAGES[k].hint`. Un clic sur un autre onglet émet `tabClicked` sans le cocher : c'est
la fenêtre qui change de page. Quand la place manque, dans l'ordre : la phrase s'efface, les
libellés des actions se replient (les trois états d'aujourd'hui), puis les onglets non
affichés passent à leur icône.

- [x] **Étape 1 : les essais** — `test_une_page_montre_les_onglets_de_son_espace` (Kits :
  quatre onglets, dans l'ordre, « Kits » seul coché) ; `test_un_onglet_a_la_couleur_de_sa_page` ;
  `test_cliquer_un_onglet_demande_la_page` (un vrai clic sur « Échantillons » :
  `navigateRequested` reçoit `"Samples"`, « Kits » reste coché) ;
  `test_une_page_seule_montre_son_titre` (Réglages : un onglet, coché) ;
  `test_dans_la_fenetre_un_onglet_mene_a_sa_page` (fenêtre sur `Kits`, clic sur
  « Générateur » → `_current_key() == "Generator"`, pad de l'espace inchangé) ;
  `test_l_en_tete_fait_50_px` ; `test_chaque_onglet_s_explique` ;
  `test_a_980_px_onglets_et_actions_tiennent` (fenêtre de 980, page Échantillons en avancé :
  aucun onglet ni bouton ne dépasse le bord droit de l'en-tête ; la phrase a cédé avant les
  libellés) ; `test_une_page_qui_ne_se_construit_pas_laisse_les_autres` (une classe de page
  dont `build` lève : la fenêtre l'affiche vide, `go_to` vers une voisine marche).
- [x] **Étape 2 : les voir échouer**, puis écrire `TabPad`, refaire `PageHero`
  (`_ActionsCompactes` compte la phrase et les onglets) ; `Page.header` passe `key` et relie
  `tabClicked` à `navigateRequested` ; le treillis et `REVEAL_MS` quittent l'en-tête.
- [x] **Étape 3 :** adapter `TestLaFacadePages`, `test_la_barre_d_actions_se_replie…`,
  `test_le_nom_reste_toujours_visible`. PNG des douze pages. **Clôture.**

### Tâche 3 : La colonne — cinq pads

**Fichiers :** modifier `delugeapp/ui/widgets/chrome.py`, `delugeapp/ui/widgets/common.py`
(`PadEmblem.set_animated`), `delugeapp/ui/icons.py` (`deluge`), `delugeapp/ui/mainwindow.py`,
catalogues ; essais : `tests/test_ui.py` (`TestLaColonne` ; `TestMainWindowAssemblage`,
`TestLaFacadeFenetre` récrits).

**Interfaces — produit :**

```python
# ui/widgets/chrome.py — NavPad et RailGroup retirés
class SpacePad(QAbstractButton):        # cochable
    LARGEUR = 64 ; PAD = 42 ; HAUTEUR = 60
    def __init__(self, title: str, icon_name: str, parent=None)
    def set_color(self, color: str) -> None
    def color(self) -> str
    def light(self) -> float            # 0 éteint … 1 allumé
# ui/mainwindow.py
RAIL_WIDTH = 64
self._space_pads: dict[str, SpacePad]   # remplace _buttons
self._emblem: PadEmblem
```

La colonne court sur toute la hauteur : `central = QHBoxLayout(colonne | QVBoxLayout(barre
du haut, pile))`. `toggle_rail`, `_fit_rail`, `_fold_button`, `RAIL_GROUPS`, `RAIL_WIDE`,
`RAIL_NARROW`, `_RAIL_KEY` et l'entrée de menu « Replier la barre latérale » s'en vont.
L'emblème s'anime tant qu'un son joue (`_tick`).

- [x] **Étape 1 : les essais** (`TestLaColonne`) — `test_cinq_pads_dans_l_ordre` (clés,
  titres, Réglages sous le ressort) ; `test_la_colonne_fait_64_px_sur_toute_la_hauteur`
  (`_rail.y() == 0`, la barre du haut commence à `x == 64`) ;
  `test_cliquer_un_pad_ouvre_son_espace_et_l_allume` (clic sur « Sons » : page `Synths`, pad
  coché, `light()` à 1 après 320 ms, les autres à 0, le filet à la couleur de la page) ;
  `test_le_pad_prend_la_couleur_de_la_page_montree` (`go_to("Kits")` → `color()` vert) ;
  `test_un_pad_est_carre_sous_la_feuille_de_style` (64 × 60 mesurés) ;
  `test_a_640_px_de_haut_tout_tient` ; `test_chaque_pad_s_explique` (titre, ce qu'on y fait,
  `Ctrl+n`) ; `test_l_embleme_scintille_quand_un_son_joue` (faux lecteur :
  `is_playing` vrai → animé ; faux → au repos).
- [x] **Étape 2 : les voir échouer**, écrire `SpacePad`, l'icône `deluge`,
  `PadEmblem.set_animated`, la colonne et la disposition ; `go_to` allume le pad de l'espace.
- [x] **Étape 3 :** récrire `test_titre_et_structure`,
  `test_le_bouton_de_la_page_courante_est_coche`, `test_barre_laterale_se_replie` (retiré),
  `test_cliquer_un_pad_mene_a_sa_page_et_l_allume`, `test_replier_la_colonne_garde_les_pads`
  (retiré), `TestPetitEcran` si elle replie la colonne ; manuel : ne citer plus [Replier].
  PNG. **Clôture.**

### Tâche 4 : La barre du haut

**Fichiers :** modifier `delugeapp/ui/widgets/chrome.py`, `delugeapp/ui/widgets/studio.py`
(`PadButton` part dans `chrome.py`, réexporté), `delugeapp/ui/mainwindow.py`, catalogues,
manuels (ne plus citer la recherche ni les menus en ligne) ; essais : `tests/test_ui.py`
(`TestLaBarreDuHaut` ; `TestLaFacadeFenetre`, `TestMenusEtRaccourcis`,
`TestLeNiveauDeLInterface`, `TestInterfaceEnAnglais`, `TestMenuLangue` adaptés).

**Interfaces — produit :**

```python
# ui/widgets/chrome.py — LedButton retiré
class PadButton(QAbstractButton)                 # venu de studio.py, inchangé
class TransportPill(QWidget):
    def __init__(self, loop: bool = False, parent=None)
    play_button: PadButton        # rond, 36 px, vert, allumé
    stop_button: PadButton        # 30 px
    loop_button: PadButton | None # 30 px, ambre, cochable
class LevelSwitch(QAbstractButton):              # même interface ; hauteur au choix
    def __init__(self, parent=None, height: int = 30)
class Wordmark(QWidget)                          # « NOCTILUCA » seul
# ui/mainwindow.py
TOPBAR_HEIGHT = 58
def main_menu(self) -> QMenu          # Fichier, Édition, Outils, Langue, Aide en sous-menus
self._menu_button, self._help_button: PadButton
self._deck_stack: QStackedWidget ; self._deck: QWidget        # le lecteur commun
self._play_button, self._stop_button: PadButton               # ceux du lecteur commun
self._card_button: OledDisplay                                # dans le lecteur commun
self._level_switch: LevelSwitch                               # dans la barre d'état, 22 px
def _fit_header(self, largeur: int) -> None    # paliers 0 (tout) … 3 (au plus serré)
def header_tier(self) -> int
```

`menuBar()` n'est plus redéfinie ni appelée : aucun `QMenuBar` dans la fenêtre. Chaque
action à raccourci est aussi ajoutée à la fenêtre (`addAction`). `F10` ouvre le menu. La
recherche « partout » s'en va : `_focus_search` vise le champ `_search` de la page affichée ;
à défaut, il ouvre `sons` sur sa dernière page à champ (`Synths` d'abord) et l'y place. Le
lecteur commun : [Écouter] fait ce que fait `Espace` (`toggle_play`), éteint avec son
infobulle quand la page n'a rien à écouter ; [Arrêter] arrête le lecteur.

- [x] **Étape 1 : les essais** (`TestLaBarreDuHaut`) —
  `test_aucune_barre_de_menus` (`findChildren(QMenuBar) == []`) ;
  `test_le_pad_menu_ouvre_les_cinq_menus` (clic : le menu montré est `main_menu()`, ses
  sous-menus sont « &Fichier », « &Édition », « &Outils », « &Langue », « &Aide ») ;
  `test_f10_ouvre_le_menu` ; `test_le_pad_aide_ouvre_le_manuel_a_la_page` ;
  `test_ecouter_fait_ce_que_fait_espace` (page Échantillons, une ligne choisie, faux lecteur :
  clic sur `_play_button` → `play_file` appelé) ; `test_ecouter_est_eteint_ou_rien_ne_s_ecoute`
  (Réglages : désactivé, infobulle non vide) ; `test_arreter_arrete` ;
  `test_sans_lecteur_rien_ne_leve` (`ctx.player = None` : clics sans exception) ;
  `test_plus_de_recherche_en_haut` ; `test_ctrl_f_vise_le_champ_de_la_page` (sur `Kits` :
  `page._search` a le focus ; sur `Settings` : la page devient `Synths`, son champ a le
  focus) ; `test_la_bascule_du_niveau_vit_dans_la_barre_d_etat` (parent, 22 px de haut, un
  clic bascule tout) ; `test_la_barre_fait_58_px` ;
  `test_a_980_px_rien_ne_sort_de_la_barre` (français puis anglais : chaque pièce visible
  finit avant le bord droit, aucune ne se chevauche) ; `test_les_paliers_reviennent`
  (`_fit_header(980)` puis `(2400)` : palier 0, l'écran à sa pleine largeur).
- [x] **Étape 2 : les voir échouer**, puis écrire — `TransportPill`, `LevelSwitch`,
  `Wordmark`, la barre et ses paliers, le menu, l'aide, la recherche.
- [x] **Étape 3 :** adapter les essais d'avant (`menuBar()` → `main_menu()` ;
  `_play_button.state()` → `isEnabled()` / icône ; `_search` retiré) ; le manuel et l'aide ne
  citent plus ce qui n'existe plus ; PNG à 980, 1 440 et 1 920, en français et en anglais.
  **Clôture.**

### Tâche 5 : Le lecteur du studio monte

**Fichiers :** modifier `delugeapp/ui/pages/base.py`, `delugeapp/ui/widgets/studio.py`,
`delugeapp/ui/widgets/chrome.py` (`Readout`), `delugeapp/ui/pages/atelier.py`,
`delugeapp/ui/mainwindow.py`, catalogues, manuels ; essais : `tests/test_ui.py`
(`TestLaBarreDuMorceau` complété, `TestLeLecteurMonte(MainWindowCase)`).

**Interfaces — consomme :** `TransportPill`, `OledDisplay`, `_deck_stack`,
`_fit_header`. **Produit :**

```python
# ui/pages/base.py
def top_deck(self) -> QWidget | None       # None : la page n'a pas de lecteur à elle
# ui/widgets/chrome.py
class Readout(QWidget):                    # une valeur en chasse fixe, son nom en capitales dessous
    def __init__(self, label: str, parent=None)
    def set_value(self, text: str) -> None ; def value(self) -> str
    def set_label(self, text: str) -> None ; def label(self) -> str
# ui/widgets/studio.py — SongDisplay retiré
class SongBar(QFrame):
    pill: TransportPill ; display: OledDisplay
    play_button, stop_button, loop_button, undo_button, redo_button, menu_button   # comme avant
    readouts: dict[str, Readout]           # "tempo", "key", "position"
    def set_song(self, origin: str, tempo: str, key: str, length: str, heard: bool = False) -> None
    def set_summary(self, origin: str, summary: str) -> None      # sans morceau
    def summary(self) -> tuple[str, str]   # ce que l'écran montre, hors message
    def set_position(self, text: str) -> None
    def set_docked(self, docked: bool) -> None ; def is_docked(self) -> bool
    def set_tier(self, tier: int) -> None ; def tier(self) -> int
    def flash(self, message: str, ms: int | None = None) -> None
# ui/mainwindow.py
def _host_deck(self, page) -> None         # loge le lecteur de la page, une fois ; montre le bon
def current_deck(self) -> QWidget
```

Afficheurs : « BPM » ; « ENTENDU » quand le guide a lu le ton (`heard`), « TON » sinon ;
« POSITION » — `mesure . temps . double croche` de ce qui joue, « — » à l'arrêt. Palier 0 :
afficheurs visibles, seconde ligne de l'écran = la durée (`length`) ; palier ≥ 1 : afficheurs
cachés, seconde ligne = `tempo · ton · durée` (ce qu'elle dit aujourd'hui). Logée
(`set_docked(True)`), la barre n'a plus ni fond ni marges. Les messages de la barre d'état
passent sur l'écran du lecteur **affiché**.

- [x] **Étape 1 : les essais de la barre** (`TestLaBarreDuMorceau`) —
  `test_ses_afficheurs_disent_tempo_ton_position` ; `test_entendu_ou_ton` ;
  `test_au_palier_1_l_ecran_redit_tempo_et_ton` ; `test_un_message_passe_sur_son_ecran` ;
  `test_logee_elle_n_a_plus_de_fond` (le coin n'est pas de la teinte `SURFACE_LO`) ; les essais
  d'avant tiennent (`set_summary`, 700 px).
- [x] **Étape 2 : les essais du logement** (`TestLeLecteurMonte`) —
  `test_seule_la_page_garde_sa_barre` (`AtelierCase` : la barre est dans la page) ;
  `test_dans_la_fenetre_la_barre_est_en_haut` (ancêtre : l'en-tête ; la page commence par le
  ruban) ; `test_ses_touches_sont_les_memes` (`page._undo_button` est dans la barre du haut,
  un clic défait) ; `test_une_autre_page_montre_le_lecteur_commun` puis retour : l'écran dit
  toujours le morceau ; `test_les_messages_passent_sur_l_ecran_affiche` ;
  `test_la_position_suit_l_ecoute` (faux lecteur à 1,5 s, 120 BPM → « 1 . 4 . 1 ») ;
  `test_quitter_l_atelier_qui_joue_laisse_arreter` (le lecteur commun : [Arrêter] actif,
  l'écoute s'arrête, l'atelier le sait) ; `test_un_lecteur_qui_leve_laisse_le_commun` ;
  `test_fermer_la_fenetre_lecteur_loge` ; `test_a_980_px_le_lecteur_du_studio_tient`
  (français, anglais).
- [x] **Étape 3 : les voir échouer**, écrire — `Readout`, `SongBar`, `Page.top_deck`,
  `AtelierPage.top_deck` (bâtit la page s'il le faut), `_update_hero` → `set_song`,
  `_follow_playback` → `set_position`, `_host_deck` appelé par `go_to`.
- [x] **Étape 4 :** manuel (l'atelier : « la barre du morceau » est dans la barre du haut) ;
  PNG des six étapes à 980 et 1 440 (`rendu_pages.py`, `rendu_atelier.py`). **Clôture.**

### Tâche 6 : Le niveau de sortie

**Fichiers :** modifier `delugeapp/core/audio_out.py`, `delugeapp/ui/widgets/chrome.py`,
`delugeapp/ui/pages/base.py`, `delugeapp/ui/pages/atelier.py`, `delugeapp/ui/mainwindow.py`,
catalogues, manuels ; essais : `tests/test_ecoute.py` (le lecteur), `tests/test_ui.py`
(`TestLeNiveauDeSortie`).

**Interfaces — produit :**

```python
# core/audio_out.py
def output_levels(self) -> tuple[float, float]
    # crêtes gauche et droite du dernier bloc sorti, en linéaire ; (0.0, 0.0) à l'arrêt,
    # sans flux, ou quand le dernier bloc date de plus de 0,25 s
# ui/widgets/chrome.py
class OutputMeter(QWidget):
    FLOOR_DB = -48.0
    def set_levels(self, left: float, right: float) -> None
    def levels(self) -> tuple[float, float]       # ce qu'il montre, après retombée
    def set_reading(self, text: str) -> None ; def reading(self) -> str
    def set_compact(self, compact: bool) -> None  # les barres seules
# ui/pages/base.py
def output_reading(self) -> str        # "" ; l'atelier : « −16,8 LUFS » tant que le moteur joue
# ui/mainwindow.py
self._meter: OutputMeter               # suivi par une minuterie de 50 ms
```

Le rappel de PortAudio garde sa forme : son corps devient `_fill`, et `_callback` mesure
`outdata` après lui, y compris quand il s'arrête (`CallbackStop`). Sous `winsound` ou sans
sortie, les niveaux restent à zéro.

- [x] **Étape 1 : les essais du lecteur** — `test_les_niveaux_suivent_ce_qui_sort` (un
  rappel servi d'un tableau stéréo de crêtes 0,5 et 0,25, volume 1 → `(0.5, 0.25)` à 1e-6) ;
  `test_un_son_mono_donne_deux_fois_la_meme_crete` ; `test_a_l_arret_les_niveaux_retombent` ;
  `test_un_bloc_vieux_ne_compte_plus` ; `test_une_source_se_mesure_aussi` (`play_source`) ;
  `test_sans_sortie_les_niveaux_sont_nuls`.
- [x] **Étape 2 : les essais de l'écran** — `test_les_barres_suivent_le_lecteur` (faux
  lecteur : `output_levels` → `(0.5, 0.1)` ; après un pas de minuterie `levels()` suit) ;
  `test_les_barres_retombent_doucement` ; `test_le_rouge_au_dela_de_la_pleine_echelle`
  (pixel de droite rouge pour 1,2) ; `test_la_valeur_ne_s_affiche_que_dans_l_atelier` ;
  `test_sans_lecteur_rien_ne_leve`.
- [x] **Étape 3 : les voir échouer, écrire.** Mesurer le rappel avant et après, en
  alternance (ancien code exporté par `git archive`), au meilleur de N — au registre.
  PNG. **Clôture.**

### Tâche 7 : La pastille du Deluge

**Fichiers :** modifier `delugeapp/ui/widgets/chrome.py`, `delugeapp/ui/mainwindow.py`,
catalogues, manuels ; essais : `tests/test_ui.py` (`TestLaPastilleDuDeluge` ;
`TestLaFacadeFenetre`, `TestCopieDeTravail`, `TestDelugeEnDirect` adaptés).

**Interfaces — produit :**

```python
class DelugePill(QAbstractButton):
    def set_state(self, color: str, lit: bool) -> None ; def state(self) -> tuple[str, bool]
    def set_label(self, text: str) -> None ; def label(self) -> str      # « Deluge branché »
    def set_detail(self, text: str) -> None ; def detail(self) -> str    # « 3 à envoyer »
    def set_compact(self, level: int) -> None     # 0 tout, 1 le mot, 2 le point seul
# ui/mainwindow.py : self._deluge_chip: DelugePill
```

- [x] **Étape 1 : les essais** — `test_ses_trois_etats` (gris « Deluge », or « Deluge
  détecté », vert « Deluge branché », ports simulés) ; `test_elle_dit_ce_qui_attend_la_carte`
  (copie de travail, trois fichiers en attente → « 3 à envoyer » ; pendant l'échange →
  « synchronisation… ») ; `test_le_clic_garde_ses_trois_gestes` ; `test_serree_elle_garde_son
  _point` ; `test_elle_fait_30_px_de_haut`.
- [x] **Étape 2 : les voir échouer, écrire** ; l'écran de la carte garde ce qu'il dit.
  PNG. **Clôture.**

### Tâche 8 : Des surfaces, pas des cadres — partout

**Fichiers :** modifier `delugeapp/ui/widgets/common.py`, `delugeapp/ui/theme.py`,
`delugeapp/ui/mainwindow.py`, `delugeapp/ui/widgets/chrome.py` ; essais : `tests/test_ui.py`
(`TestLesSurfacesPartout`).

Ce qui change : `Card` se peint comme une `Zone` (`SURFACE`, filet `SURFACE_EDGE` en haut,
rayon `SURFACE_RADIUS`, pas de bordure) ; `QTabWidget::pane` et `QGroupBox` de même ; une vue
(table, arbre, liste, texte) posée sur un panneau prend `SURFACE_LO` sans cadre ; le fond de
la fenêtre porte la lueur de la maquette ; `ActionPad` et `OledDisplay` sont **mesurés** sous
la feuille de style (`sonde_pads.py`) et passent à `QAbstractButton` s'ils sont déformés.

- [x] **Étape 1 : mesurer** les touches tracées à la main (taille voulue, taille obtenue) —
  au registre.
- [x] **Étape 2 : les essais** — `test_un_panneau_est_une_surface` (pixel du centre de la
  teinte `SURFACE`, pixel du bord gauche à mi-hauteur aussi : plus de bordure) ;
  `test_une_table_sur_un_panneau_n_a_plus_de_cadre` ; `test_un_panneau_dans_une_zone_ne_se
  _peint_pas` (la règle du chantier 1 tient) ; `test_les_onglets_d_une_page_sont_une_surface` ;
  un essai de taille par touche déformée ; `test_le_fond_porte_la_lueur` (un pixel du haut
  plus clair que celui du bas).
- [x] **Étape 3 : les voir échouer, écrire.**
- [x] **Étape 4 : regarder les douze pages** à 980 × 640 et 1 440 × 900, en simple et en
  avancé ; chaque défaut vu devient un essai, puis un correctif. **Clôture.**

### Tâche 9 : L'accueil autour du parcours

**Fichiers :** modifier `delugeapp/ui/pages/atelier.py`, `delugeapp/ui/pages/dashboard.py`,
`delugeapp/ui/aide.py`, catalogues, manuels ; essais : `tests/test_ui.py`
(`TestLAccueilMontreLeParcours` ; `TestDashboardPage`, `TestLAccueilMeneAuTravail` adaptés).

**Interfaces — produit :**

```python
# ui/pages/atelier.py
ctx.atelier_state = {"summary": str, "step": str, "origin": str,
                     "stage": int, "stages": [(texte, fait), …], "lang": str}
def draft_state() -> dict | None      # les mêmes clés, lues de la fiche (« stages » si elle les a)
# ui/pages/dashboard.py
self._song_card ; self._song_ribbon: StageRibbon ; self._resume_button
self._new_song_pad, self._continue_pad, self._sound_pad, self._explore_pad
```

La fiche du brouillon (`brouillon.json`) reçoit `stage`, `stages`, `origin` et `lang` à
chaque enregistrement ; une fiche d'avant, ou d'une autre langue, donne un ruban aux seuls
noms d'étapes. Le ruban de l'accueil est celui de l'atelier (`StageRibbon`) : un clic sur
une étape émet `navigateRequested("Atelier#<étape>")`. La carte porte le treillis du guide,
à la couleur de l'étape où l'on en est.

- [x] **Étape 1 : les essais** — `test_la_carte_dit_le_morceau_et_ses_etapes` (un état à six
  étapes : résumé, l'étape courante cochée, les états de chacune) ;
  `test_cliquer_une_etape_ouvre_l_atelier_dessus` (clic sur « Mixer » →
  `"Atelier#Mixer"`) ; `test_reprendre_ouvre_l_atelier_ou_on_l_a_laisse` ;
  `test_sans_morceau_la_carte_propose_les_deux_departs` (une boucle du Deluge → `songRequested` ;
  un genre → `"Atelier#Style"`) ; `test_une_fiche_d_avant_donne_un_ruban_sans_etats` ;
  `test_une_fiche_d_une_autre_langue_ne_montre_pas_ses_phrases` ;
  `test_reprendre_n_est_dit_qu_une_fois` (aucune porte ne dit « Reprendre ») ;
  `test_la_fiche_garde_les_etapes` (`save_draft` puis `draft_state()`) ;
  `test_l_atelier_tient_l_accueil_au_courant` (après `_guide_now`, `ctx.atelier_state["stages"]`
  a six lignes).
- [x] **Étape 2 : les voir échouer, écrire.** Aide, anglais, manuel (chapitre Accueil).
  PNG de l'accueil : avec son brouillon, sans brouillon, sans carte ; 980 et 1 440.
  **Clôture.**

### Tâche 10 : Chaque page dans sa nouvelle tenue

**Fichiers :** ceux que la revue désigne (`delugeapp/ui/pages/*.py`, `ui/widgets/*.py`,
`ui/theme.py`) ; essais : `tests/test_ui.py`.

- [x] **Étape 1 : rendre** les douze pages (`rendu_pages.py`) à 980 × 640, 1 440 × 900 et
  1 920 × 1 080, en simple et en avancé, en français et en anglais ; les six étapes de
  l'atelier de même (`rendu_c2_revue.py`).
- [x] **Étape 2 : regarder** chaque image, et noter au registre ce qui jure : texte coupé,
  bouton rogné, défilement horizontal, cadre resté, couleur qui ne dit plus rien, place
  perdue, libellé qui parle encore de « la colonne », des « douze pages », de « la recherche
  en haut ».
- [x] **Étape 3 : pour chaque défaut**, un essai qui le montre (il échoue), puis le
  correctif ; les défauts qu'un essai ne peut pas voir (une police) sont corrigés, regardés
  de nouveau, et dits au registre.
- [x] **Étape 4 :** les textes qui citent la navigation d'avant (`grep` : « colonne »,
  « barre latérale », « page Santé », « Rechercher partout ») sont repris, avec leur anglais.
  **Clôture.**

### Tâche 11 : Les messages comptés

**Fichiers :** `delugeapp/i18n/__init__.py` (`counted`), les 35 modules de
`sonde_pluriels.py`, leurs catalogues ; essais : `tests/test_i18n.py`, et les essais qui
citent ces messages.

**Interfaces — produit :**

```python
# delugeapp/i18n/__init__.py
def counted(count: int, one: str, many: str) -> str
    # plural(count, one, many) % count — « 1 piste », « 3 pistes » ; les gabarits se marquent N_()
```

- [x] **Étape 1 : l'essai** — `test_aucun_pluriel_entre_parentheses` : aucun texte
  traduisible du code (`i18n_analyse`) ne porte `\w\((s|x|es|e|aux|ux)\)` ; ni aucune valeur
  d'un catalogue anglais `\w\(s\)`. Il échoue : 140.
- [x] **Étape 2 :** `counted`, ses essais (français : 0 et 1 au singulier ; anglais : 1
  seul).
- [x] **Étape 3 : module par module** — le cœur d'abord (`core/`), puis l'écran (`ui/`) :
  chaque texte devient un `plural()` ou une suite de `counted()` jointes ; le catalogue
  reçoit le singulier et le pluriel ; les essais qui attendaient « (s) » attendent la phrase
  accordée, dans les deux nombres pour au moins un message par module.
- [x] **Étape 4 :** l'essai de l'étape 1 passe ; PNG des écrans qui comptent (pied des
  listes, accueil, santé). **Clôture.**

### Tâche 12 : Le manuel, autour du parcours

**Fichiers :** `delugeapp/docs/manuel.fr.md`, `delugeapp/docs/manuel.en.md` (LF),
`delugeapp/ui/manuel_dessins.py`, `delugeapp/ui/manuel.py` si une partie sans page le
demande, `delugeapp/ui/aide.py` ; essais : `tests/test_ui.py` (`TestLeManuelSeLit`,
`TestLeManuelSuitLeParcours`, `TestLesFiguresDuManuelSuiventLesPages`).

Sept parties, dans l'ordre de la conception (§9). Récrits : « Se repérer dans la fenêtre »
(les cinq espaces, la colonne, la barre du haut et son lecteur, les onglets, la barre
d'état, simple ou avancé, les raccourcis), « Le parcours : de la boucle au morceau fini »
(ancre `premiers-pas` gardée), le chapitre Accueil, les raccourcis, les entrées du dépannage
qui citent la façade. Figures : `fenetre` (ses repères), `espaces` (les cinq espaces et leurs
pages — remplace `pages`), `ecrans`, `pastille` redessinées ; `lecteur` (neuve : les deux
lecteurs de la barre du haut).

- [x] **Étape 1 : les essais** — `test_les_parties_suivent_les_espaces` (les sept
  identifiants, dans l'ordre, des deux côtés) ; `test_chaque_page_est_dans_la_partie_de_son
  _espace` ; `test_les_ancres_d_avant_existent_toujours` (la liste des ancres relevée avant
  de toucher au texte, rangée dans l'essai) ; `test_le_parcours_va_de_la_boucle_au_fichier`
  (le chapitre cite, dans l'ordre, les six étapes par leur libellé) ;
  `test_la_figure_des_espaces_suit_le_code` (`spaces.SPACES`) ;
  `test_le_manuel_ne_cite_plus_la_facade_d_avant` (ni [Replier], ni « Rechercher partout »,
  ni « douze pads »).
- [x] **Étape 2 : les voir échouer**, puis déplacer les chapitres, récrire, redessiner — en
  français, puis en anglais ; `TestLeManuelDecritChaqueCommande` au vert dans les deux
  langues.
- [x] **Étape 3 : regarder** le manuel (`rendu_manuel.py`) : le sommaire, « Se repérer »,
  « Le parcours », chaque figure refaite, dans les deux langues. **Clôture.**

### Tâche 13 : Le README, les documents

**Fichiers :** `README.md`, `.github/captures/*.png`, `SPEC.md` (§5.42 : la façade et les
cinq espaces), `REPRISE.md` (§3 trisexagies ; « rien n'est commité » corrigé pour les
chantiers 1 et 2), `ameliorations.md`, `packaging/` si un module neuf le demande.

- [x] **Étape 1 :** le README — « Se repérer », « Les cinq espaces » (à la place des douze
  pages), les captures refaites en français et en anglais (atelier, générateur, accueil), à
  la taille de celles d'aujourd'hui.
- [x] **Étape 2 :** `SPEC.md`, `REPRISE.md`, `ameliorations.md` : ce qui est fait, ce qui
  est mesuré, ce qui l'attend (son oreille, la machine, la recherche globale, le Mémo à
  part).
- [x] **Étape 3 :** la suite entière (les essais lisent le README et les documents).
  **Clôture.**

### Tâche 14 : Regarder, mesurer, consigner

- [x] **Étape 1 : la revue des écrans** — tout, une dernière fois : douze pages, six étapes,
  le manuel ; 980 × 640, 1 440 × 900, 1 920 × 1 080 ; simple et avancé ; français et
  anglais ; son brouillon et SONG047.
- [x] **Étape 2 : les mesures**, en alternance avec le code de `01d158d` exporté
  (`git archive`) : l'ouverture de la fenêtre, le passage d'une page à l'autre, l'entrée
  dans l'atelier, le rappel audio ; l'état de fenêtre de **son** registre copié dans un
  magasin d'essai.
- [x] **Étape 3 : les mutations** — la campagne entière (`mutations_c3_t1.py` … `t13.py`),
  et celles des chantiers 1 et 2 que ce chantier a pu périmer (`mutations_perimees.py`).
- [x] **Étape 4 : la relecture finale**, d'un seul tenant, contre la conception et « Ce que
  la relecture doit viser » ; chaque défaut important : un essai qui échoue, le correctif,
  la suite.
- [x] **Étape 5 :** le document des décisions (`docs/superpowers/decisions/`), la mémoire, le
  compte rendu.
