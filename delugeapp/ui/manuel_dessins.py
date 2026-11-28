# -*- coding: utf-8 -*-
"""Les dessins du manuel : ouvertures de partie, pads de chapitre, figures.

Tout est tracé au QPainter, dans le langage du *Guide du Deluge* que
l'application reprend déjà (:mod:`.art`) :

* **l'ouverture de partie** est celle du guide — le treillis à la couleur de
  la partie, le cartouche sombre au chiffre romain, la rangée de pads ;
* **le pad de chapitre** est l'onglet allumé de la page qu'il décrit, avec
  son icône ;
* **les figures** sont des schémas sur papier, comme celles du guide : des
  panneaux sombres, des pads, des numéros d'or.

Aucune figure n'écrit de phrase de son cru : ses légendes viennent du texte
du manuel, dans sa langue (``[[figure nom | légende | libellés]]``). Les
dessins sont donc les mêmes en français et en anglais, et seul le texte
change. :data:`FIGURES` dit combien de libellés chacune attend ; un test le
vérifie sur les deux manuels.

Les images sont rendues à deux fois leur taille logique : le manuel les
réduit à la largeur de sa colonne, et elles restent nettes sur un écran à
haute densité comme dans le PDF.
"""

from __future__ import annotations

import logging
import math
import random
from typing import Callable

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
)

from ..i18n import untranslated
from . import art, icons, spaces
from .theme import (
    GOLD,
    GOLD_HI,
    GOLD_LO,
    GREY,
    INK,
    INK_SOFT,
    OLED_BG,
    OLED_DIM,
    OLED_EDGE,
    OLED_HI,
    PAD_AMBER,
    PAD_BLUE,
    PAD_CYAN,
    PAD_CYCLE,
    PAD_GREEN,
    PAD_MAGENTA,
    PAD_ORANGE,
    PAD_PURPLE,
    PAD_WHITE,
    PAGE_COLORS,
    PANEL,
    PANEL_LO,
    STAGE_COLORS,
    lit_fill,
)

log = logging.getLogger(__name__)

#: Polices du guide : Trebuchet pour les titres et les schémas.
TITRES = untranslated(["Trebuchet MS", "DejaVu Sans", "Segoe UI"])
#: Encre des libellés sur papier, et leur gris.
ENCRE = "#1A1D23"
ENCRE_DOUCE = "#6E7684"
#: Fond des pages du manuel : le papier chaud du guide.
PAPIER = "#FAF8F4"
#: Fond des ouvertures de partie (``PANEL`` du guide).
FOND_OUVERTURE = "#1C1F26"
CARTOUCHE = "#101319"

#: Les couleurs des six étapes de l'atelier, celles de son ruban.
COULEURS_ETAPES = STAGE_COLORS

#: Échelle de rendu : les images sont dessinées deux fois plus grandes que
#: leur taille logique.
ECHELLE = 2.0

#: Corps des libellés des figures, dessinées sur 1 000 points de large. Le
#: manuel les réduit à sa colonne : 780 points au plus, 600 dans une fenêtre
#: de 980. Mesuré : à 9,5 points, une légende y tombait sous les 6 points,
#: illisible ; à 12,5, elle reste au-dessus de 7,5.
TITRE_FIG = 15.0
TEXTE_FIG = 12.5


def romain(nombre: int) -> str:
    """``4`` -> ``IV`` : les parties du guide sont numérotées ainsi."""
    valeurs = ((10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))
    reste, texte = max(1, int(nombre)), ""
    for valeur, lettres in valeurs:
        while reste >= valeur:
            texte += lettres
            reste -= valeur
    return texte


def couleur_de(nom: str, defaut: str = GOLD) -> str:
    """Une couleur désignée par une clé de page, un nom de la palette
    (``PAD_GREEN``, ``GOLD``) ou un code ``#RRGGBB``."""
    texte = str(nom or "").strip()
    if not texte:
        return defaut
    if texte.startswith("#") and len(texte) == 7:
        return texte.upper()
    if texte in PAGE_COLORS:
        return PAGE_COLORS[texte]
    from . import theme

    valeur = getattr(theme, texte.upper(), None)
    return valeur if isinstance(valeur, str) and valeur.startswith("#") \
        else defaut


# --------------------------------------------------------------------------- #
# Infrastructure
# --------------------------------------------------------------------------- #

class _Toile:
    """Une image et son peintre, en unités logiques.

    ``with _Toile(1000, 400) as (p, toile):`` — le peintre est fermé à la
    sortie, même si le dessin lève : un ``QPainter`` resté ouvert sur une
    image fait planter Qt à la destruction de celle-ci.
    """

    def __init__(self, largeur: float, hauteur: float,
                 fond: str | None = PAPIER) -> None:
        self.largeur = float(largeur)
        self.hauteur = float(hauteur)
        self.image = QImage(int(round(largeur * ECHELLE)),
                            int(round(hauteur * ECHELLE)),
                            QImage.Format.Format_ARGB32_Premultiplied)
        self.image.fill(QColor(fond) if fond else QColor(0, 0, 0, 0))
        self.peintre = QPainter()

    def __enter__(self):
        p = self.peintre
        p.begin(self.image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.scale(ECHELLE, ECHELLE)
        return p, self

    def __exit__(self, *_exc) -> bool:
        if self.peintre.isActive():
            self.peintre.end()
        return False


def _police(taille: float, graisse: int = 400, espacement: float = 0.0,
            italique: bool = False) -> QFont:
    police = QFont()
    police.setFamilies(list(TITRES))
    police.setPointSizeF(float(taille))
    police.setWeight(QFont.Weight(int(graisse)))
    police.setItalic(bool(italique))
    if espacement:
        police.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing,
                                float(espacement))
    return police


def _crayon(couleur: str, largeur: float = 1.0, alpha: float = 1.0,
            pointille: bool = False) -> QPen:
    teinte = QColor(couleur)
    teinte.setAlphaF(max(0.0, min(1.0, alpha)))
    crayon = QPen(teinte)
    crayon.setWidthF(largeur)
    crayon.setCapStyle(Qt.PenCapStyle.RoundCap)
    crayon.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    if pointille:
        crayon.setDashPattern([3.0, 2.5])
    return crayon


def _texte(p: QPainter, x: float, y: float, texte: str, police: QFont,
           couleur: str, aligne: str = "gauche", largeur: float = 0.0,
           lignes: int = 1) -> float:
    """Écrit ``texte`` ; rend la hauteur occupée.

    ``aligne`` : ``gauche``, ``centre`` ou ``droite`` par rapport à ``x``.
    Avec une ``largeur``, le texte passe à la ligne, sur ``lignes`` lignes au
    plus, et la dernière s'élide.
    """
    p.setFont(police)
    p.setPen(QColor(couleur))
    metrique = QFontMetricsF(police)
    morceaux = [str(texte or "")]
    if largeur > 0:
        morceaux = _couper(str(texte or ""), metrique, largeur, lignes)
    hauteur = metrique.height()
    for rang, morceau in enumerate(morceaux):
        mesure = metrique.horizontalAdvance(morceau)
        if aligne == "centre":
            depart = x - mesure / 2.0
        elif aligne == "droite":
            depart = x - mesure
        else:
            depart = x
        p.drawText(QPointF(depart, y + metrique.ascent() + rang * hauteur),
                   morceau)
    return hauteur * len(morceaux)


def _couper(texte: str, metrique: QFontMetricsF, largeur: float,
            lignes: int) -> list[str]:
    """Le texte en lignes qui tiennent dans ``largeur``."""
    mots = texte.split()
    resultat: list[str] = []
    courante = ""
    for mot in mots:
        essai = (courante + " " + mot).strip()
        if metrique.horizontalAdvance(essai) <= largeur or not courante:
            courante = essai
        else:
            resultat.append(courante)
            courante = mot
    if courante:
        resultat.append(courante)
    if len(resultat) > lignes:
        reste = " ".join(resultat[lignes - 1:])
        resultat = resultat[:lignes - 1] + [metrique.elidedText(
            reste, Qt.TextElideMode.ElideRight, largeur)]
    return resultat or [""]


def _boite(p: QPainter, rect: QRectF, fond: str, bord: str | None = None,
           rayon: float = 8.0, largeur: float = 1.0) -> None:
    p.setPen(_crayon(bord, largeur) if bord else Qt.PenStyle.NoPen)
    p.setBrush(QColor(fond))
    p.drawRoundedRect(rect, rayon, rayon)


def _fleche(p: QPainter, x1: float, y1: float, x2: float, y2: float,
            couleur: str = INK_SOFT, largeur: float = 1.6,
            deux_sens: bool = False, pointille: bool = False) -> None:
    """Une flèche droite, à pointe pleine — celle des schémas du guide."""
    p.setPen(_crayon(couleur, largeur, pointille=pointille))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    pointes = [((x1, y1), (x2, y2))]
    if deux_sens:
        pointes.append(((x2, y2), (x1, y1)))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(couleur))
    for (ax, ay), (bx, by) in pointes:
        angle = math.atan2(by - ay, bx - ax)
        longueur = 8.0 + largeur
        chemin = QPainterPath(QPointF(bx, by))
        chemin.lineTo(bx - longueur * math.cos(angle - 0.42),
                      by - longueur * math.sin(angle - 0.42))
        chemin.lineTo(bx - longueur * math.cos(angle + 0.42),
                      by - longueur * math.sin(angle + 0.42))
        chemin.closeSubpath()
        p.drawPath(chemin)


def _numero(p: QPainter, x: float, y: float, nombre: int,
            rayon: float = 11.0) -> None:
    """Le repère numéroté d'une figure : un disque d'or, chiffre à l'encre."""
    p.setPen(_crayon("#FFFFFF", 1.6))
    p.setBrush(QColor(GOLD))
    p.drawEllipse(QPointF(x, y), rayon, rayon)
    police = _police(rayon * 0.95, 800)
    p.setFont(police)
    p.setPen(QColor(INK))
    metrique = QFontMetricsF(police)
    texte = str(nombre)
    p.drawText(QPointF(x - metrique.horizontalAdvance(texte) / 2.0,
                       y + (metrique.ascent() - metrique.descent()) / 2.0),
               texte)


def _repere(p: QPainter, nombre: int, cible: tuple[float, float],
            pastille: tuple[float, float]) -> None:
    """Un numéro relié par un filet à l'élément qu'il désigne."""
    p.setPen(_crayon(GOLD, 1.2))
    p.drawLine(QPointF(*cible), QPointF(*pastille))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(GOLD))
    p.drawEllipse(QPointF(*cible), 2.6, 2.6)
    _numero(p, pastille[0], pastille[1], nombre)


def _pad_icone(p: QPainter, rect: QRectF, couleur: str, icone: str = "",
               halo: float = 0.30) -> None:
    """Un pad allumé, avec l'icône d'une page à l'encre qui se lit dessus."""
    art.paint_pad(p, rect, couleur, glow=halo)
    if icone:
        encre = lit_fill(couleur)[2]
        cote = int(rect.width() * 0.56 * ECHELLE)
        pixmap = icons.icon(icone, encre, cote).pixmap(cote, cote)
        interieur = QRectF(rect.center().x() - rect.width() * 0.28,
                           rect.center().y() - rect.height() * 0.28,
                           rect.width() * 0.56, rect.height() * 0.56)
        p.drawPixmap(interieur, pixmap, QRectF(pixmap.rect()))


def _libelle(libelles: list[str], rang: int) -> str:
    return libelles[rang] if 0 <= rang < len(libelles) else ""


# --------------------------------------------------------------------------- #
# Éléments de page
# --------------------------------------------------------------------------- #

def ouverture(numero: int, titre: str, sous_titre: str, couleur: str,
              largeur: float = 1000.0) -> QImage:
    """L'ouverture d'une partie : le treillis, le cartouche, les pads.

    Reprise des ouvertures du guide (``figs_couverture``), couchée en
    bandeau : le treillis occupe le haut, le cartouche au chiffre romain
    vient s'y poser, la rangée de pads ferme le bas.
    """
    hauteur = largeur * 0.40
    teinte = couleur_de(couleur)
    with _Toile(largeur, hauteur, FOND_OUVERTURE) as (p, _t):
        haut = hauteur * 0.70
        treillis = art.circuit(int(largeur), int(haut), teinte,
                               seed=art.seed_of("manuel-%d" % numero),
                               density=0.36, fade=(0.0, 0.0))
        p.drawPixmap(QRectF(0, 6, largeur, haut), treillis,
                     QRectF(treillis.rect()))

        # Le cartouche, posé dans le treillis, haut juste de ce qu'il
        # porte : le chiffre, son filet, le titre, la phrase.
        larg_cartouche = largeur * 0.56
        police_titre = _police(22, 800, 1.6)
        police_sous = _police(13, 400)
        lignes_titre = _couper(str(titre or "").upper(),
                               QFontMetricsF(police_titre),
                               larg_cartouche * 0.86, 2)
        lignes_sous = _couper(str(sous_titre or ""),
                              QFontMetricsF(police_sous),
                              larg_cartouche * 0.80, 2) if sous_titre else []
        contenu = (QFontMetricsF(_police(34, 900)).height() + 18
                   + QFontMetricsF(police_titre).height() * len(lignes_titre)
                   + (8 + QFontMetricsF(police_sous).height()
                      * len(lignes_sous) if lignes_sous else 0))
        cartouche = QRectF(largeur * 0.22, 0, larg_cartouche, contenu + 44)
        cartouche.moveCenter(QPointF(largeur / 2.0, haut * 0.56))
        _boite(p, cartouche, CARTOUCHE, rayon=14)
        cx = cartouche.center().x()
        y = cartouche.top() + 22
        y += _texte(p, cx, y, romain(numero), _police(34, 900), teinte,
                    "centre")
        p.setPen(_crayon(teinte, 3.0))
        p.drawLine(QPointF(cx - cartouche.width() * 0.22, y + 6),
                   QPointF(cx + cartouche.width() * 0.22, y + 6))
        y += 18
        y += _texte(p, cx, y, str(titre or "").upper(), police_titre,
                    PAD_WHITE, "centre", cartouche.width() * 0.86, 2)
        if lignes_sous:
            _texte(p, cx, y + 8, sous_titre, police_sous, "#B9C0CB",
                   "centre", cartouche.width() * 0.80, 2)

        # La rangée de pads : la couleur de la partie domine, comme sur les
        # ouvertures du guide.
        tirage = random.Random(art.seed_of("pads-%d" % numero))
        palette = art.palette_for(teinte)
        rangees, colonnes = 2, 24
        marge = largeur * 0.05
        pas = (largeur - 2 * marge) / colonnes
        cote = pas * 0.74
        y0 = hauteur - (rangees * pas) - hauteur * 0.035
        for r in range(rangees):
            for c in range(colonnes):
                cadre = QRectF(marge + c * pas + (pas - cote) / 2,
                               y0 + r * pas + (pas - cote) / 2, cote, cote)
                if tirage.random() < 0.45:
                    art.paint_pad(p, cadre,
                                  palette[tirage.randrange(len(palette))],
                                  glow=0.22, sheen=False)
                else:
                    art.paint_off_pad(p, cadre)
    return _t.image


def pad_chapitre(couleur: str, icone: str, cote: float = 46.0) -> QImage:
    """Le pad allumé qui ouvre un chapitre, avec son icône.

    Sur le papier, le halo est celui des figures du guide (``style.pad``) :
    un carré arrondi translucide, un peu plus grand que le pad. Le halo
    radial de l'écran sombre débordait de l'image et s'y coupait net.
    """
    teinte = couleur_de(couleur)
    marge = cote * 0.18
    with _Toile(cote + 2 * marge, cote + 2 * marge, None) as (p, _t):
        halo = QColor(teinte)
        halo.setAlphaF(0.22)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawRoundedRect(QRectF(marge * 0.15, marge * 0.15,
                                 cote + marge * 1.7, cote + marge * 1.7),
                          cote * 0.30, cote * 0.30)
        _pad_icone(p, QRectF(marge, marge, cote, cote), teinte, icone,
                   halo=0.0)
    return _t.image


def puce(couleur: str, cote: float = 14.0) -> QImage:
    """Un petit pad allumé, pour le sommaire et les liens vers une page."""
    marge = cote * 0.15
    with _Toile(cote + 2 * marge, cote + 2 * marge, None) as (p, _t):
        art.paint_pad(p, QRectF(marge, marge, cote, cote),
                      couleur_de(couleur), glow=0.0)
    return _t.image


def filet(couleur: str, largeur: float = 1000.0) -> QImage:
    """Le filet d'or sous un titre de chapitre."""
    with _Toile(largeur, 3, couleur_de(couleur)) as (_p, _t):
        pass
    return _t.image


# --------------------------------------------------------------------------- #
# Figures
# --------------------------------------------------------------------------- #

def _icone(p: QPainter, rect: QRectF, nom: str, couleur: str) -> None:
    """Une icône de l'application, à l'encre ``couleur``, dans ``rect``."""
    cote = int(max(rect.width(), rect.height()) * ECHELLE)
    pixmap = icons.icon(nom, couleur, cote).pixmap(cote, cote)
    p.drawPixmap(rect, pixmap, QRectF(pixmap.rect()))


def _barre_grise(p: QPainter, x: float, y: float, largeur: float,
                 hauteur: float = 6.0, couleur: str = "#4A515E") -> None:
    """Un texte qu'on ne lit pas : sa place, en gris."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(couleur))
    p.drawRoundedRect(QRectF(x, y, largeur, hauteur), hauteur / 2.0,
                      hauteur / 2.0)


def _touches(p: QPainter, pastille: QRectF, couleurs: tuple) -> None:
    """La pastille des touches d'un lecteur : écouter, arrêter — et, dans
    l'atelier, la boucle. Chaque touche : ``(icône, couleur ou "")``, une
    couleur vide pour une touche éteinte."""
    _boite(p, pastille, "#0A0D12", "#2A3240", rayon=pastille.height() / 2.0)
    cote = pastille.height() - 10.0
    pas = (pastille.width() - 10.0) / float(len(couleurs))
    for rang, (icone, couleur) in enumerate(couleurs):
        centre = QPointF(pastille.left() + 5.0 + pas * (rang + 0.5),
                         pastille.center().y())
        touche = QRectF(centre.x() - cote / 2.0, centre.y() - cote / 2.0,
                        cote, cote)
        if couleur:
            art.paint_pad(p, touche, couleur, glow=0.35, radius=cote / 2.0)
            encre = lit_fill(couleur)[2]
        else:
            _boite(p, touche, "#1B212B", "#3A414D", rayon=cote / 2.0)
            encre = PAD_WHITE
        marge = cote * 0.27
        _icone(p, touche.adjusted(marge, marge, -marge, -marge), icone, encre)


def _ecran(p: QPainter, ecran: QRectF, petit: str = "",
           grand: str = "") -> None:
    """L'écran de la barre du haut. Sans texte, deux barres en tiennent
    lieu."""
    _boite(p, ecran, OLED_BG, OLED_EDGE, rayon=5)
    if petit or grand:
        _texte(p, ecran.left() + 10, ecran.top() + 4, petit,
               _police(8.5, 700, 1.4), OLED_DIM, largeur=ecran.width() - 20)
        _texte(p, ecran.left() + 10, ecran.top() + 17, grand,
               _police(11.5, 800, 0.4), OLED_HI, largeur=ecran.width() - 20)
        return
    _barre_grise(p, ecran.left() + 10, ecran.top() + 7, 64, 4, OLED_DIM)
    _barre_grise(p, ecran.left() + 10, ecran.top() + 16, 112, 8, "#FFFFFF")


def _niveau(p: QPainter, x: float, y: float, voyants: int = 12,
            allumes: int = 0) -> float:
    """Le niveau de sortie : deux rangées de voyants, verts, puis ambre,
    puis le rouge de la saturation. Rend sa largeur."""
    pas = 6.0
    p.setPen(Qt.PenStyle.NoPen)
    for rangee in range(2):
        for rang in range(voyants):
            teinte = (PAD_GREEN if rang < voyants - 4
                      else "#FF4D4D" if rang == voyants - 1 else PAD_AMBER)
            couleur = QColor(teinte)
            couleur.setAlphaF(1.0 if rang < allumes - rangee else 0.28)
            p.setBrush(couleur)
            p.drawRoundedRect(QRectF(x + rang * pas, y + rangee * 7.0, 4.0,
                                     5.0), 1.0, 1.0)
    return voyants * pas


def _capsule(p: QPainter, capsule: QRectF, couleur: str, allume: bool,
             mot: str = "", detail: str = "") -> None:
    """La pastille du Deluge : un point, un mot, et ce qui attend la
    carte. Sans mot, une barre en tient lieu."""
    _boite(p, capsule, "#0E1218", "#2A3240", rayon=capsule.height() / 2.0)
    cote = min(12.0, capsule.height() - 12.0)
    point = QRectF(capsule.left() + 11, capsule.center().y() - cote / 2.0,
                   cote, cote)
    if allume:
        art.paint_pad(p, point, couleur, glow=0.6, radius=cote / 2.0)
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#5A6270"))
        p.drawEllipse(point)
    x = point.right() + 8
    if not mot:
        _barre_grise(p, x, capsule.center().y() - 3,
                     capsule.right() - x - 12, 6,
                     "#C8CDD5" if allume else "#5A6270")
        return
    police = _police(11.5, 600)
    _texte(p, x, capsule.center().y() - QFontMetricsF(police).height() / 2.0,
           mot, police, PAD_WHITE if allume else "#9AA2AE")
    if detail:
        x += QFontMetricsF(police).horizontalAdvance(mot) + 10
        petite = _police(10.5, 600)
        _texte(p, x,
               capsule.center().y() - QFontMetricsF(petite).height() / 2.0,
               detail, petite, PAD_AMBER)


#: Les repères de la figure de la fenêtre, dans l'ordre de leurs numéros :
#: le tableau du manuel en a autant de lignes, dans le même ordre.
REPERES_FENETRE = ("colonne", "lecteur", "ecran", "niveau", "pastille",
                   "aide", "menu", "filet", "en-tete", "etat",
                   "interrupteur")
#: La page que montre la figure de la fenêtre — les échantillons, dans
#: l'espace « Sons » — et sa couleur.
PAGE_FENETRE = "Samples"
TEINTE_FENETRE = PAGE_COLORS[PAGE_FENETRE]


def _fenetre(libelles: list[str]) -> QImage:
    """La fenêtre principale et ses onze repères : la colonne des cinq
    espaces sur toute la hauteur, la barre du haut à sa droite — le nom, le
    lecteur, l'écran, le niveau, la pastille, « ? », « ≡ » —, l'en-tête à
    onglets, la page, la barre d'état."""
    largeur, hauteur = 1000.0, 600.0
    teinte = TEINTE_FENETRE
    espace = spaces.space_of(PAGE_FENETRE)
    with _Toile(largeur, hauteur) as (p, _t):
        cadre = QRectF(70, 40, 860, 520)
        _boite(p, cadre.adjusted(-2, -2, 2, 2), "#2A2E37", rayon=12)
        _boite(p, cadre, PANEL_LO, rayon=10)

        # La barre d'état, sur toute la largeur.
        etat = QRectF(cadre.left(), cadre.bottom() - 26, cadre.width(), 26)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0E1218"))
        p.drawRoundedRect(etat, 10, 10)
        p.drawRect(QRectF(etat.left(), etat.top(), etat.width(), 12))
        _barre_grise(p, etat.left() + 14, etat.top() + 10, 200)
        _barre_grise(p, etat.right() - 100, etat.top() + 10, 84)
        # L'interrupteur Simple / Avancé : la moitié du niveau choisi est
        # allumée à la couleur de la façade.
        bouton = QRectF(etat.right() - 190, etat.top() + 4, 74, 18)
        _boite(p, bouton, "#151A22", "#333B48", rayon=9)
        moitie = QRectF(bouton.center().x(), bouton.top() + 2,
                        bouton.width() / 2.0 - 2, bouton.height() - 4)
        _boite(p, moitie, GOLD, rayon=7)
        _barre_grise(p, bouton.left() + 8, bouton.center().y() - 2, 22, 4)

        # La colonne : l'emblème, cinq pads et leur nom, sur toute la
        # hauteur.
        colonne = QRectF(cadre.left(), cadre.top(), 56,
                         etat.top() - cadre.top())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0E1218"))
        p.drawRoundedRect(colonne, 10, 10)
        p.drawRect(QRectF(colonne.left() + 20, colonne.top(),
                          colonne.width() - 20, colonne.height()))
        p.drawRect(QRectF(colonne.left(), colonne.top() + 20,
                          colonne.width(), colonne.height() - 20))
        logo = icons.app_icon(64).pixmap(64, 64)
        p.drawPixmap(QRectF(colonne.center().x() - 15, colonne.top() + 9,
                            30, 30), logo, QRectF(logo.rect()))
        pads = {}
        for rang, lieu in enumerate(spaces.SPACES):
            dernier = rang == len(spaces.SPACES) - 1
            y = (colonne.bottom() - 52 if dernier
                 else colonne.top() + 56 + rang * 54)
            cellule = QRectF(colonne.center().x() - 16, y, 32, 32)
            pads[lieu.key] = cellule
            if lieu is espace:
                # La barre claire, à gauche du pad de l'espace affiché.
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(PAD_WHITE))
                p.drawRoundedRect(QRectF(colonne.left() + 2, y + 4, 3, 24),
                                  1.5, 1.5)
                _pad_icone(p, cellule, teinte, lieu.icon, 0.4)
            else:
                _icone(p, cellule.adjusted(7, 7, -7, -7), lieu.icon,
                       "#7A828F")
            _barre_grise(p, cellule.center().x() - 13, y + 37, 26, 4,
                         "#C8CDD5" if lieu is espace else "#4A515E")

        # La barre du haut, à droite de la colonne.
        barre = QRectF(colonne.right(), cadre.top(),
                       cadre.right() - colonne.right(), 46)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#0E1218"))
        p.drawRoundedRect(barre, 10, 10)
        p.drawRect(QRectF(barre.left(), barre.top(), barre.width() - 20,
                          barre.height()))
        p.drawRect(QRectF(barre.left(), barre.top() + 20, barre.width(),
                          barre.height() - 20))
        _texte(p, barre.left() + 16, barre.top() + 15, "NOCTILUCA",
               _police(10.5, 900, 2.2), PAD_MAGENTA)
        lecteur = QRectF(barre.left() + 138, barre.top() + 8, 70, 30)
        _touches(p, lecteur, (("play", PAD_GREEN), ("stop", "")))
        ecran = QRectF(lecteur.right() + 12, barre.top() + 8, 216, 30)
        _ecran(p, ecran)
        x_niveau = barre.right() - 300
        _niveau(p, x_niveau, barre.top() + 15, allumes=7)
        pastille = QRectF(barre.right() - 208, barre.top() + 10, 112, 26)
        _capsule(p, pastille, PAD_GREEN, True)
        aide = QRectF(barre.right() - 84, barre.top() + 11, 24, 24)
        menu = QRectF(barre.right() - 48, barre.top() + 11, 24, 24)
        for pad, icone in ((aide, "help"), (menu, "menu")):
            _boite(p, pad, "#1B212B", "#333B48", rayon=7)
            _icone(p, pad.adjusted(5, 5, -5, -5), icone, "#C8CDD5")

        # Le filet lumineux, à la couleur de la page affichée.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(teinte))
        p.drawRect(QRectF(barre.left(), barre.bottom(), barre.width(), 2.5))

        # L'en-tête de la page : les onglets de son espace, sa phrase, ses
        # actions.
        zone = QRectF(colonne.right() + 16, barre.bottom() + 14,
                      cadre.right() - colonne.right() - 32, 30)
        x = zone.left()
        for cle in espace.pages:
            couleur = PAGE_COLORS[cle]
            onglet = QRectF(x, zone.top(), 78 if cle == PAGE_FENETRE else 62,
                            zone.height())
            if cle == PAGE_FENETRE:
                art.paint_glow(p, onglet, couleur, 0.28)
                _boite(p, onglet, couleur, rayon=8)
                encre = lit_fill(couleur)[2]
            else:
                _boite(p, onglet, "#151A22", couleur, rayon=8, largeur=1.2)
                encre = couleur
            _icone(p, QRectF(onglet.left() + 8, onglet.center().y() - 7, 14,
                             14), spaces.PAGES[cle].icon, encre)
            _barre_grise(p, onglet.left() + 28, onglet.center().y() - 3,
                         onglet.width() - 38, 6,
                         encre if cle == PAGE_FENETRE else "#8A93A0")
            x = onglet.right() + 8
        _barre_grise(p, x + 8, zone.center().y() - 3, 120, 6, "#5A6270")
        for rang in range(4):
            action = QRectF(zone.right() - 76 - rang * 66,
                            zone.top() + 2, 60 if rang else 76, 26)
            if rang == 3:
                art.paint_glow(p, action, teinte, 0.3)
                _boite(p, action, teinte, rayon=7)
            else:
                _boite(p, action, "#1B212B", "#333B48", rayon=7)

        # Les surfaces de la page : une liste, un aperçu, une forme d'onde.
        corps = QRectF(zone.left(), zone.bottom() + 16, zone.width(),
                       etat.top() - zone.bottom() - 30)
        gauche = QRectF(corps.left(), corps.top(), 150, corps.height())
        droite = QRectF(gauche.right() + 12, corps.top(),
                        corps.width() - 162, corps.height() * 0.58)
        bas = QRectF(droite.left(), droite.bottom() + 12, droite.width(),
                     corps.bottom() - droite.bottom() - 12)
        for surface in (gauche, droite, bas):
            art.paint_surface(p, surface, PANEL, radius=10)
        for rang in range(9):
            y = droite.top() + 14 + rang * 20
            if y + 8 > droite.bottom():
                break
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(teinte if rang == 2 else "#3A414D"))
            p.drawRoundedRect(QRectF(droite.left() + 14, y, 8, 8), 2, 2)
            _barre_grise(p, droite.left() + 30, y + 1,
                         120 + (rang * 37) % 90)
        for rang in range(8):
            _barre_grise(p, gauche.left() + 14,
                         gauche.top() + 16 + rang * 22,
                         70 + (rang * 29) % 50)
        onde = QPainterPath(QPointF(bas.left() + 14, bas.center().y()))
        for i in range(1, 160):
            x = bas.left() + 14 + i * (bas.width() - 28) / 159.0
            amplitude = math.exp(-i / 70.0) * (bas.height() * 0.32)
            onde.lineTo(x, bas.center().y() + math.sin(i * 0.9) * amplitude)
        p.setPen(_crayon(teinte, 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(onde)

        # Les repères : ce que chacun désigne, et où se pose son numéro.
        sons = pads[espace.key]
        cibles = {
            "colonne": ((sons.left() + 2, sons.center().y()),
                        (36, sons.center().y())),
            "lecteur": ((lecteur.center().x(), lecteur.top()),
                        (lecteur.center().x(), 18)),
            "ecran": ((ecran.center().x(), ecran.top()),
                      (ecran.center().x(), 18)),
            "niveau": ((x_niveau + 36, barre.top() + 15),
                       (x_niveau + 36, 18)),
            "pastille": ((pastille.center().x(), pastille.top()),
                         (pastille.center().x(), 18)),
            "aide": ((aide.center().x(), aide.top()),
                     (aide.center().x() - 6, 18)),
            "menu": ((menu.center().x(), menu.top()),
                     (menu.center().x() + 14, 18)),
            "filet": ((cadre.right() - 30, barre.bottom() + 1.2),
                      (958, 110)),
            "en-tete": ((zone.right() - 20, zone.center().y()), (958, 160)),
            "etat": ((etat.left() + 110, etat.center().y()), (110, 582)),
            "interrupteur": ((bouton.center().x(), bouton.bottom()),
                             (bouton.center().x(), 582)),
        }
        for nombre, nom in enumerate(REPERES_FENETRE, start=1):
            _repere(p, nombre, *cibles[nom])
    return _t.image


#: Le raccourci propre à une page, en plus de celui de son onglet.
RACCOURCIS_PAGES = {"Generator": "Ctrl+G", "Hub": "Ctrl+M",
                    "Settings": "Ctrl+,"}


def _espaces(libelles: list[str]) -> QImage:
    """Les cinq espaces et leurs pages : le pad de la colonne, son nom et
    son raccourci ; dessous, un onglet par page, à sa couleur. Les libellés
    suivent ``spaces.SPACES`` : le nom de l'espace, puis celui de chacune de
    ses pages."""
    largeur, hauteur = 1000.0, 262.0
    with _Toile(largeur, hauteur) as (p, _t):
        pages = sum(len(lieu.pages) for lieu in spaces.SPACES)
        ecart = 22.0
        pas = (largeur - 16.0 - ecart * (len(spaces.SPACES) - 1)) / pages
        x, rang = 8.0, 0
        for numero, lieu in enumerate(spaces.SPACES, start=1):
            etendue = pas * len(lieu.pages)
            centre = x + etendue / 2.0
            couleur = PAGE_COLORS[lieu.pages[0]]
            _pad_icone(p, QRectF(centre - 22, 12, 44, 44), couleur,
                       lieu.icon, 0.42)
            _texte(p, centre, 62, _libelle(libelles, rang),
                   _police(TITRE_FIG, 800), ENCRE, "centre")
            _texte(p, centre, 84, "Ctrl+%d" % numero, _police(11.5, 600),
                   ENCRE_DOUCE, "centre")
            rang += 1
            # Le filet qui réunit les pages de l'espace.
            p.setPen(_crayon(GOLD, 1.2, 0.7))
            p.drawLine(QPointF(x + 10, 112), QPointF(x + etendue - 10, 112))
            p.drawLine(QPointF(centre, 104), QPointF(centre, 112))
            for place, cle in enumerate(lieu.pages):
                cx = x + pas * (place + 0.5)
                p.setPen(_crayon(GOLD, 1.2, 0.7))
                p.drawLine(QPointF(cx, 112), QPointF(cx, 122))
                _pad_icone(p, QRectF(cx - 17, 126, 34, 34),
                           PAGE_COLORS[cle], spaces.PAGES[cle].icon, 0.3)
                # En quinconce : « Échantillons » déborde de sa case et
                # recouvrait « Générateur ».
                _texte(p, cx, 168 + (place % 2) * 19,
                       _libelle(libelles, rang), _police(12, 700), ENCRE,
                       "centre")
                touches = []
                if len(lieu.pages) > 1:
                    touches.append("Alt+%d" % (place + 1))
                if cle in RACCOURCIS_PAGES:
                    touches.append(RACCOURCIS_PAGES[cle])
                for ligne, touche in enumerate(touches):
                    _texte(p, cx, 214 + ligne * 18, touche,
                           _police(11.5, 600), ENCRE_DOUCE, "centre")
                rang += 1
            x += etendue + ecart
    return _t.image


def _flux(libelles: list[str]) -> QImage:
    """La carte reste dans le Deluge : copie de travail et sauvegarde."""
    largeur, hauteur = 1000.0, 490.0
    lib = lambda rang: _libelle(libelles, rang)   # noqa: E731 - lisibilité
    with _Toile(largeur, hauteur) as (p, _t):
        # Le Deluge, sa façade et sa carte.
        deluge = QRectF(40, 70, 300, 210)
        _boite(p, deluge, PANEL, "#3A414D", rayon=14, largeur=1.4)
        ecran = QRectF(deluge.left() + 18, deluge.top() + 18, 110, 34)
        _boite(p, ecran, OLED_BG, OLED_EDGE, rayon=4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(OLED_DIM))
        p.drawRoundedRect(QRectF(ecran.left() + 8, ecran.top() + 8, 40, 4),
                          2, 2)
        p.setBrush(QColor(OLED_HI))
        p.drawRoundedRect(QRectF(ecran.left() + 8, ecran.top() + 17, 76, 8),
                          2, 2)
        tirage = random.Random(7)
        for r in range(6):
            for c in range(12):
                cellule = QRectF(deluge.left() + 18 + c * 22,
                                 deluge.top() + 66 + r * 22, 17, 17)
                if tirage.random() < 0.4:
                    art.paint_pad(p, cellule,
                                  PAD_CYCLE[tirage.randrange(12)], glow=0.0,
                                  sheen=False)
                else:
                    art.paint_off_pad(p, cellule, diode=False)
        carte = QRectF(deluge.right() - 96, deluge.top() + 18, 74, 34)
        _boite(p, carte, GOLD, rayon=4)
        _texte(p, carte.center().x(), carte.top() + 8, "SD",
               _police(10, 900), INK, "centre")
        _texte(p, deluge.center().x(), deluge.bottom() + 12, lib(0),
               _police(TITRE_FIG, 800, 1.0), ENCRE, "centre")
        _texte(p, deluge.center().x(), deluge.bottom() + 38, lib(1),
               _police(TEXTE_FIG), ENCRE_DOUCE, "centre", 300, 2)

        # La copie de travail, sur le PC.
        copie = QRectF(620, 104, 340, 128)
        _boite(p, copie, "#EAF2F4", "#145F70", rayon=12, largeur=1.6)
        _pad_icone(p, QRectF(copie.left() + 18, copie.top() + 18, 40, 40),
                   PAD_GREEN, "refresh", 0.3)
        _texte(p, copie.left() + 72, copie.top() + 18, lib(3),
               _police(TITRE_FIG, 800, 1.0), "#145F70")
        _texte(p, copie.left() + 72, copie.top() + 46, lib(4),
               _police(TEXTE_FIG), ENCRE_DOUCE, largeur=copie.width() - 86,
               lignes=3)

        # Le câble, dans les deux sens.
        _fleche(p, deluge.right() + 14, copie.center().y(),
                copie.left() - 14, copie.center().y(), PAD_GREEN, 3.0,
                deux_sens=True)
        _texte(p, (deluge.right() + copie.left()) / 2.0,
               copie.center().y() - 48, lib(2), _police(13, 700),
               "#1F6B3A", "centre", 260, 2)
        _texte(p, (deluge.right() + copie.left()) / 2.0,
               copie.center().y() + 12, lib(5), _police(11.5), ENCRE_DOUCE,
               "centre", 260, 5)

        # L'application, au-dessus de la copie.
        appli = QRectF(copie.left() + 40, 14, copie.width() - 80, 50)
        _boite(p, appli, PANEL_LO, GOLD, rayon=10, largeur=1.4)
        logo = icons.app_icon(64).pixmap(64, 64)
        p.drawPixmap(QRectF(appli.left() + 12, appli.top() + 10, 30, 30),
                     logo, QRectF(logo.rect()))
        _texte(p, appli.left() + 52, appli.top() + 13, lib(6),
               _police(13, 800, 1.0), PAD_WHITE)
        _fleche(p, appli.center().x(), appli.bottom() + 4,
                appli.center().x(), copie.top() - 4, GOLD, 2.0,
                deux_sens=True)

        # La sauvegarde, lue et jamais écrite par le travail courant.
        sauvegarde = QRectF(620, 344, 340, 128)
        _boite(p, sauvegarde, "#FDF6E3", GOLD_LO, rayon=12, largeur=1.4)
        _pad_icone(p, QRectF(sauvegarde.left() + 18, sauvegarde.top() + 18,
                             40, 40), PAD_ORANGE, "backup", 0.3)
        _texte(p, sauvegarde.left() + 72, sauvegarde.top() + 18, lib(7),
               _police(TITRE_FIG, 800, 1.0), "#8A6A12")
        _texte(p, sauvegarde.left() + 72, sauvegarde.top() + 46, lib(8),
               _police(TEXTE_FIG), ENCRE_DOUCE,
               largeur=sauvegarde.width() - 86, lignes=3)
        _fleche(p, copie.center().x() - 60, copie.bottom() + 6,
                copie.center().x() - 60, sauvegarde.top() - 6, "#8A6A12", 2.0,
                pointille=True)
        _texte(p, copie.center().x() - 72, copie.bottom() + 24, lib(9),
               _police(11.5, 600), "#8A6A12", "droite", 250, 3)
    return _t.image


def _plan(libelles: list[str]) -> QImage:
    """Rien ne s'écrit sans plan : les quatre temps d'une écriture."""
    largeur, hauteur = 1000.0, 205.0
    couleurs = (PAD_CYAN, PAD_AMBER, PAD_GREEN, PAD_ORANGE)
    icones = ("search", "list", "check", "save")
    with _Toile(largeur, hauteur) as (p, _t):
        pas = largeur / 4.0
        for rang in range(4):
            cx = pas * rang + pas / 2.0
            _pad_icone(p, QRectF(cx - 28, 18, 56, 56), couleurs[rang],
                       icones[rang], 0.4)
            _numero(p, cx - 30, 20, rang + 1, 10)
            _texte(p, cx, 88, _libelle(libelles, rang * 2),
                   _police(TITRE_FIG, 800), ENCRE, "centre", pas - 20, 1)
            _texte(p, cx, 116, _libelle(libelles, rang * 2 + 1),
                   _police(TEXTE_FIG), ENCRE_DOUCE, "centre", pas - 24, 4)
            if rang < 3:
                _fleche(p, cx + 40, 46, cx + pas - 40, 46, GREY, 1.8)
    return _t.image


def _pastille(libelles: list[str]) -> QImage:
    """Les trois états de la pastille du Deluge, dans la barre du haut : un
    point et un mot — et, quand on travaille sur la copie de la carte, ce
    qui attend. Par état : le mot de la pastille, son nom, ce qu'il veut
    dire ; le dixième libellé est ce qui attend, écrit après le mot de la
    pastille verte."""
    largeur, hauteur = 1000.0, 150.0
    etats = ((GREY, False), (GOLD, True), (PAD_GREEN, True))
    with _Toile(largeur, hauteur) as (p, _t):
        pas = largeur / 3.0
        for rang, (couleur, allume) in enumerate(etats):
            cx = pas * rang + pas / 2.0
            mot = _libelle(libelles, rang * 3)
            detail = _libelle(libelles, 9) if rang == 2 else ""
            police = _police(11.5, 600)
            large = 46.0 + QFontMetricsF(police).horizontalAdvance(mot)
            if detail:
                large += 10.0 + QFontMetricsF(
                    _police(10.5, 600)).horizontalAdvance(detail)
            _capsule(p, QRectF(cx - large / 2.0, 20, large, 34), couleur,
                     allume, mot, detail)
            _texte(p, cx, 72, _libelle(libelles, rang * 3 + 1),
                   _police(TITRE_FIG, 800), ENCRE, "centre", pas - 20)
            _texte(p, cx, 100, _libelle(libelles, rang * 3 + 2),
                   _police(TEXTE_FIG), ENCRE_DOUCE, "centre", pas - 30, 3)
    return _t.image


def _sante(libelles: list[str]) -> QImage:
    """La note de santé, et ce que dit sa couleur."""
    largeur, hauteur = 1000.0, 200.0
    notes = ((96, PAD_GREEN), (78, GOLD), (52, PAD_ORANGE), (24, PAD_MAGENTA))
    with _Toile(largeur, hauteur) as (p, _t):
        pas = largeur / 4.0
        for rang, (note, couleur) in enumerate(notes):
            cx = pas * rang + pas / 2.0
            centre = QPointF(cx, 58)
            rayon = 38.0
            p.setPen(_crayon("#DDE1E6", 7))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawArc(QRectF(cx - rayon, 58 - rayon, 2 * rayon, 2 * rayon),
                      225 * 16, -270 * 16)
            p.setPen(_crayon(couleur, 7))
            p.drawArc(QRectF(cx - rayon, 58 - rayon, 2 * rayon, 2 * rayon),
                      225 * 16, int(-270 * 16 * note / 100.0))
            _texte(p, centre.x(), 58 - 15, str(note), _police(18, 900),
                   ENCRE, "centre")
            _texte(p, cx, 108, _libelle(libelles, rang * 2),
                   _police(TITRE_FIG, 800), ENCRE, "centre", pas - 20)
            _texte(p, cx, 136, _libelle(libelles, rang * 2 + 1),
                   _police(TEXTE_FIG), ENCRE_DOUCE, "centre", pas - 24, 3)
    return _t.image


def _gabarit(libelles: list[str], zones: tuple, teinte: str,
             hauteur: float = 400.0) -> QImage:
    """Le plan d'une page : des zones numérotées, la légende à côté.

    ``zones`` : ``(x, y, largeur, hauteur, garni)`` en fractions de la zone
    de page ; ``garni`` dit comment la remplir (``liste``, ``onde``,
    ``arbre``, ``pads``, ``boutons``, ``curseurs``, ``rien``).
    """
    largeur = 1000.0
    with _Toile(largeur, hauteur) as (p, _t):
        page = QRectF(30, 20, 560, hauteur - 40)
        _boite(p, page.adjusted(-2, -2, 2, 2), "#2A2E37", rayon=10)
        _boite(p, page, PANEL_LO, rayon=9)
        tirage = random.Random(art.seed_of(teinte))
        for rang, (fx, fy, fl, fh, garni) in enumerate(zones):
            zone = QRectF(page.left() + 10 + fx * (page.width() - 20),
                          page.top() + 10 + fy * (page.height() - 20),
                          fl * (page.width() - 20) - 6,
                          fh * (page.height() - 20) - 6)
            _boite(p, zone, PANEL, "#2A3240", rayon=7)
            _garnir(p, zone, garni, teinte, tirage)
            _numero(p, zone.left() + 2, zone.top() + 2, rang + 1, 10)
            y = 24 + rang * ((hauteur - 40) / max(1, len(zones)))
            _numero(p, 630, y + 11, rang + 1, 12)
            _texte(p, 654, y, _libelle(libelles, rang * 2),
                   _police(TITRE_FIG, 800), ENCRE, largeur=336)
            _texte(p, 654, y + 26, _libelle(libelles, rang * 2 + 1),
                   _police(TEXTE_FIG), ENCRE_DOUCE, largeur=336, lignes=2)
    return _t.image


def _garnir(p: QPainter, zone: QRectF, garni: str, teinte: str,
            tirage: random.Random) -> None:
    """Remplit une zone de plan de page d'un motif qui dit ce qu'elle est."""
    p.setPen(Qt.PenStyle.NoPen)
    interieur = zone.adjusted(16, 16, -10, -8)
    if garni in ("liste", "arbre"):
        for rang in range(int(interieur.height() // 16)):
            y = interieur.top() + rang * 16
            retrait = (rang % 3) * 10 if garni == "arbre" else 0
            p.setBrush(QColor(teinte if rang == 1 else "#3A414D"))
            p.drawRoundedRect(QRectF(interieur.left() + retrait, y + 3, 7, 7),
                              2, 2)
            p.setBrush(QColor("#4A515E"))
            p.drawRoundedRect(QRectF(interieur.left() + retrait + 13, y + 4,
                                     min(interieur.width() - retrait - 16,
                                         40 + tirage.random() * 140), 5),
                              2, 2)
    elif garni == "onde":
        chemin = QPainterPath()
        for i in range(120):
            x = interieur.left() + i * interieur.width() / 119.0
            amplitude = math.exp(-i / 55.0) * interieur.height() * 0.40
            y = interieur.center().y() + math.sin(i * 0.8) * amplitude
            if i == 0:
                chemin.moveTo(x, y)
            else:
                chemin.lineTo(x, y)
        p.setPen(_crayon(teinte, 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(chemin)
    elif garni == "pads":
        colonnes = max(1, int(interieur.width() // 20))
        rangees = max(1, int(interieur.height() // 20))
        for r in range(rangees):
            for c in range(colonnes):
                cellule = QRectF(interieur.left() + c * 20,
                                 interieur.top() + r * 20, 15, 15)
                if tirage.random() < 0.35:
                    art.paint_pad(p, cellule, teinte, glow=0.0, sheen=False)
                else:
                    art.paint_off_pad(p, cellule, diode=False)
    elif garni == "boutons":
        x = interieur.left()
        premier = True
        while x + 50 < interieur.right():
            cadre = QRectF(x, interieur.top(), 50, min(20.0,
                                                      interieur.height()))
            _boite(p, cadre, teinte if premier else "#1B212B",
                   None if premier else "#333B48", rayon=5)
            premier = False
            x += 58
    elif garni == "filtres":
        recherche = QRectF(interieur.left(), interieur.top() - 4,
                           interieur.width() * 0.34, 18)
        _boite(p, recherche, "#111620", "#333B48", rayon=9)
        p.setPen(_crayon("#7A828F", 1.3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(recherche.left() + 11, recherche.center().y()),
                      4, 4)
        x = recherche.right() + 8
        for largeur_ in (70.0, 70.0):
            _boite(p, QRectF(x, recherche.top(), largeur_, 18), "#111620",
                   "#333B48", rayon=5)
            x += largeur_ + 8
        while x + 52 < interieur.right():
            case = QRectF(x, recherche.top() + 4, 10, 10)
            _boite(p, case, teinte if x < recherche.right() + 200 else
                   "#111620", "#444E5F", rayon=2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#4A515E"))
            p.drawRoundedRect(QRectF(x + 15, recherche.top() + 7, 30, 4), 2,
                              2)
            x += 56
    elif garni == "curseurs":
        for rang in range(int(interieur.height() // 18)):
            y = interieur.top() + rang * 18 + 6
            p.setBrush(QColor("#3A414D"))
            p.drawRoundedRect(QRectF(interieur.left(), y, interieur.width(),
                                     4), 2, 2)
            curseur = interieur.left() + interieur.width() * (
                0.2 + tirage.random() * 0.6)
            p.setBrush(QColor(teinte))
            p.drawRoundedRect(QRectF(interieur.left(), y,
                                     curseur - interieur.left(), 4), 2, 2)
            p.setBrush(QColor(PAD_WHITE))
            p.drawEllipse(QPointF(curseur, y + 2), 5, 5)


def _echantillons(libelles: list[str]) -> QImage:
    teinte = PAGE_COLORS["Samples"]
    zones = ((0.0, 0.0, 1.0, 0.10, "boutons"), (0.0, 0.11, 1.0, 0.09,
                                                 "filtres"),
             (0.0, 0.21, 0.30, 0.79, "arbre"), (0.30, 0.21, 0.70, 0.45,
                                                 "liste"),
             (0.30, 0.66, 0.70, 0.34, "onde"))
    return _gabarit(libelles, zones, teinte, 430)


def _generateur(libelles: list[str]) -> QImage:
    teinte = PAGE_COLORS["Generator"]
    zones = ((0.0, 0.0, 1.0, 0.10, "boutons"), (0.0, 0.11, 0.30, 0.89,
                                                 "curseurs"),
             (0.30, 0.11, 0.45, 0.89, "onde"), (0.75, 0.11, 0.25, 0.89,
                                                "liste"))
    return _gabarit(libelles, zones, teinte, 400)


def _atelier(libelles: list[str]) -> QImage:
    """Le studio : les six étapes en chaîne, puis l'écran — le morceau, le
    plan de travail et le guide."""
    largeur, hauteur = 1000.0, 520.0
    icones = ("dice", "grid", "song", "filter", "wave", "save")
    # Les couleurs des parties, celles de la page : batterie, basse,
    # accords, mélodie.
    parties = (PAD_GREEN, PAD_BLUE, PAD_PURPLE, PAD_ORANGE)
    grille = ("BAACB", " AAAB", "AAAAA", "  AA ")
    # Les notes d'un clip, en miniature : (départ, hauteur), de 0 à 1.
    miniature = ((0.06, 0.62), (0.30, 0.30), (0.54, 0.62), (0.78, 0.18))
    nombre = len(COULEURS_ETAPES)
    with _Toile(largeur, hauteur) as (p, _t):
        pas = largeur / float(nombre)
        for rang, (couleur, icone) in enumerate(zip(COULEURS_ETAPES,
                                                    icones)):
            cx = pas * rang + pas / 2.0
            if rang < nombre - 1:
                # Le trait d'or qui relie une étape à la suivante.
                p.setPen(_crayon(GOLD, 2.0))
                p.drawLine(QPointF(cx + 32, 42), QPointF(cx + pas - 32, 42))
            _pad_icone(p, QRectF(cx - 24, 18, 48, 48), couleur, icone, 0.4)
            _numero(p, cx - 26, 20, rang + 1, 10)
            _texte(p, cx, 80, _libelle(libelles, rang * 2),
                   _police(TITRE_FIG, 800), ENCRE, "centre", pas - 12, 1)
            _texte(p, cx, 104, _libelle(libelles, rang * 2 + 1),
                   _police(TEXTE_FIG), ENCRE_DOUCE, "centre", pas - 14, 4)
        p.setPen(_crayon("#DDD8CF", 1.0))
        p.drawLine(QPointF(30, 196), QPointF(largeur - 30, 196))

        # L'écran, en petit : le morceau en haut, le plan de travail
        # dessous, le guide à droite.
        ecran = QRectF(30, 214, 560, 290)
        _boite(p, ecran, CARTOUCHE, rayon=12)
        morceau = QRectF(ecran.left() + 12, ecran.top() + 12, 380, 124)
        travail = QRectF(morceau.left(), morceau.bottom() + 8, 380,
                         ecran.bottom() - 12 - morceau.bottom() - 8)
        guide = QRectF(morceau.right() + 8, morceau.top(),
                       ecran.right() - 12 - morceau.right() - 8,
                       ecran.height() - 24)
        for zone in (morceau, travail, guide):
            _boite(p, zone, "#1A2029", rayon=9)

        # Le morceau : une rangée par piste, une colonne par section, les
        # notes de chaque clip en miniature.
        gauche, haut = morceau.left() + 34, morceau.top() + 12
        case_l, case_h, ecart = 62.0, 20.0, 5.0
        for rangee, (couleur, motif) in enumerate(zip(parties, grille)):
            y = haut + rangee * (case_h + ecart)
            art.paint_pad(p, QRectF(morceau.left() + 12, y + 3, 14, 14),
                          couleur, glow=0.0, radius=3, sheen=False)
            for colonne, lettre in enumerate(motif):
                case = QRectF(gauche + colonne * (case_l + ecart), y,
                              case_l, case_h)
                if lettre == " ":
                    # Une case muette : la piste se tait dans la section.
                    _boite(p, case, "#232A35", rayon=5)
                    continue
                art.paint_pad(p, case, couleur, glow=0.0, radius=5,
                              sheen=False)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(lit_fill(couleur)[2]))
                decale = 0.08 if lettre == "B" else 0.0
                for depart, niveau in miniature:
                    p.drawRoundedRect(QRectF(
                        case.left() + 5 + depart * (case_l - 22),
                        case.top() + 4 + ((niveau + decale) % 0.8)
                        * (case_h - 10), 10, 2.6), 1.3, 1.3)

        # Le plan de travail : le rouleau d'un clip, son clavier à gauche,
        # une note cerclée — celle que le guide désigne.
        clavier = QRectF(travail.left() + 12, travail.top() + 12, 22,
                         travail.height() - 24)
        touches = 9
        touche_h = clavier.height() / touches
        for rang in range(touches):
            noire = rang in (1, 3, 6, 8)
            _boite(p, QRectF(clavier.left(), clavier.top() + rang * touche_h,
                             clavier.width(), touche_h - 1.5),
                   "#2B3340" if noire else "#E9E4DA", rayon=2)
        # La tonique, dorée.
        _boite(p, QRectF(clavier.left(), clavier.top() + 5 * touche_h,
                         clavier.width(), touche_h - 1.5), GOLD, rayon=2)
        rouleau = QRectF(clavier.right() + 6, clavier.top(),
                         travail.right() - 12 - clavier.right() - 6,
                         clavier.height())
        p.setPen(_crayon("#2B3340", 1.0))
        for mesure in range(1, 4):
            x = rouleau.left() + rouleau.width() * mesure / 4.0
            p.drawLine(QPointF(x, rouleau.top()), QPointF(x, rouleau.bottom()))
        notes = ((0.02, 5, 0.10), (0.14, 3, 0.08), (0.27, 5, 0.10),
                 (0.40, 2, 0.16), (0.60, 5, 0.10), (0.73, 4, 0.08),
                 (0.86, 7, 0.10))
        for depart, rang, duree in notes:
            art.paint_pad(p, QRectF(rouleau.left() + depart * rouleau.width(),
                                    rouleau.top() + rang * touche_h + 1,
                                    duree * rouleau.width(), touche_h - 3.5),
                          PAD_BLUE, glow=0.0, radius=3, sheen=False)
        cerclee = QPointF(rouleau.left() + 0.77 * rouleau.width(),
                          rouleau.top() + 4.5 * touche_h)
        p.setPen(_crayon(PAD_AMBER, 1.8))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(cerclee, 19, 11)

        # Le guide : son orbe, puis ses cartes — une pastille de verdict,
        # deux lignes, un bouton d'or sur celle qu'on écoute.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(PAD_CYAN))
        p.drawEllipse(QPointF(guide.left() + 20, guide.top() + 20), 7, 7)
        p.setBrush(QColor(OLED_DIM))
        p.drawRoundedRect(QRectF(guide.left() + 36, guide.top() + 17,
                                 guide.width() - 52, 5), 2.5, 2.5)
        verdicts = (PAD_AMBER, PAD_GREEN, GOLD)
        carte_h = 62.0
        for rang, teinte in enumerate(verdicts):
            carte = QRectF(guide.left() + 10,
                           guide.top() + 38 + rang * (carte_h + 8),
                           guide.width() - 20, carte_h)
            _boite(p, carte, "#232A35", rayon=7)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(teinte))
            p.drawEllipse(QPointF(carte.left() + 12, carte.top() + 13), 4, 4)
            p.setBrush(QColor(OLED_DIM))
            for ligne, part in enumerate((0.62, 0.86, 0.48)):
                p.drawRoundedRect(QRectF(
                    carte.left() + (22 if ligne == 0 else 10),
                    carte.top() + 11 + ligne * 11,
                    (carte.width() - 32) * part, 4), 2, 2)
            if rang == 0:
                _boite(p, QRectF(carte.left() + 10, carte.bottom() - 17,
                                 carte.width() * 0.5, 10), GOLD, rayon=5)

        # Les trois zones, nommées : un numéro sur chacune, repris devant
        # sa légende — des filets auraient traversé le guide.
        for rang, zone in enumerate((morceau, travail, guide)):
            y = 226 + rang * 96
            _numero(p, zone.right() - 4, zone.top() + 4, rang + 1, 10)
            _numero(p, 622.0, y + 12.0, rang + 1)
            _texte(p, 644, y, _libelle(libelles, 12 + rang * 2),
                   _police(TITRE_FIG, 800), ENCRE, largeur=330)
            _texte(p, 644, y + 24, _libelle(libelles, 13 + rang * 2),
                   _police(TEXTE_FIG), ENCRE_DOUCE, largeur=330, lignes=3)
    return _t.image


def _ecrans(libelles: list[str]) -> QImage:
    """L'écran de la barre du haut, dans ses trois états principaux."""
    largeur, hauteur = 1000.0, 175.0
    styles = ((OLED_DIM, "#FFFFFF"), (PAD_AMBER, "#FFFFFF"),
              (PAD_AMBER, "#FFFFFF"))
    with _Toile(largeur, hauteur) as (p, _t):
        pas = largeur / 3.0
        for rang, (petit, grand) in enumerate(styles):
            cx = pas * rang + pas / 2.0
            ecran = QRectF(cx - 150, 16, 300, 66)
            _boite(p, ecran.adjusted(-3, -3, 3, 3), "#0E1218", rayon=8)
            _boite(p, ecran, OLED_BG, OLED_EDGE, rayon=6)
            _texte(p, ecran.left() + 14, ecran.top() + 9,
                   _libelle(libelles, rang * 3), _police(10, 700, 1.0),
                   petit, largeur=ecran.width() - 28)
            _texte(p, ecran.left() + 14, ecran.top() + 30,
                   _libelle(libelles, rang * 3 + 1), _police(15, 800, 0.5),
                   grand, largeur=ecran.width() - 28)
            _texte(p, cx, 96, _libelle(libelles, rang * 3 + 2),
                   _police(TEXTE_FIG), ENCRE_DOUCE, "centre", pas - 24, 3)
    return _t.image


def _lecteur(libelles: list[str]) -> QImage:
    """Les deux lecteurs de la barre du haut : celui d'une page — écouter,
    arrêter, l'écran de la carte — et celui de l'atelier, avec la boucle,
    l'écran du morceau, ses trois afficheurs, défaire et refaire, le menu
    du morceau.

    Libellés : pour la page, son titre, ce qu'il fait, les deux lignes de
    l'écran ; pour l'atelier, de même, puis le nom des trois afficheurs,
    celui du menu, et le ton que le guide entend."""
    largeur, hauteur = 1000.0, 276.0
    lib = lambda rang: _libelle(libelles, rang)   # noqa: E731 - lisibilité
    with _Toile(largeur, hauteur) as (p, _t):
        for rangee, haut in enumerate((8.0, 144.0)):
            base = rangee * 4
            _texte(p, 8, haut, lib(base), _police(TITRE_FIG, 800), ENCRE)
            _texte(p, 8, haut + 24, lib(base + 1), _police(TEXTE_FIG),
                   ENCRE_DOUCE, largeur=980, lignes=2)
            barre = QRectF(8, haut + 70, 984, 54)
            _boite(p, barre, "#0E1218", rayon=10)
            touches = [("play", PAD_GREEN), ("stop", "")]
            if rangee:
                touches.append(("loop", PAD_AMBER))
            pastille = QRectF(barre.left() + 12, barre.top() + 9,
                              20 + 34 * len(touches), 36)
            _touches(p, pastille, tuple(touches))
            ecran = QRectF(pastille.right() + 12, barre.top() + 9, 300, 36)
            _ecran(p, ecran, lib(base + 2), lib(base + 3))
            if not rangee:
                continue
            # Les trois afficheurs : la valeur, et son nom dessous.
            x = ecran.right() + 18
            for valeur, nom in (("100", lib(8)), (lib(12), lib(9)),
                                ("1.2.3", lib(10))):
                police = _police(11.5, 800)
                petite = _police(7.5, 700, 1.2)
                large = max(QFontMetricsF(police).horizontalAdvance(valeur),
                            QFontMetricsF(petite).horizontalAdvance(nom))
                _texte(p, x, barre.top() + 11, valeur, police, PAD_WHITE)
                _texte(p, x, barre.top() + 31, nom, petite, "#7A828F")
                x += large + 18
            # À droite : défaire, refaire, puis le menu du morceau.
            police = _police(11.5, 600)
            large = QFontMetricsF(police).horizontalAdvance(lib(11)) + 40
            menu = QRectF(barre.right() - large - 12, barre.top() + 12,
                          large, 30)
            _boite(p, menu, "#1B212B", "#333B48", rayon=8)
            _texte(p, menu.left() + 12,
                   menu.center().y() - QFontMetricsF(police).height() / 2.0,
                   lib(11), police, PAD_WHITE)
            p.setPen(_crayon("#C8CDD5", 1.4))
            p.setBrush(Qt.BrushStyle.NoBrush)
            pointe = QPointF(menu.right() - 14, menu.center().y() + 2)
            p.drawLine(QPointF(pointe.x() - 4, pointe.y() - 4), pointe)
            p.drawLine(pointe, QPointF(pointe.x() + 4, pointe.y() - 4))
            for rang, icone in enumerate(("redo", "undo")):
                touche = QRectF(menu.left() - 36 - rang * 32,
                                barre.top() + 14, 26, 26)
                _boite(p, touche, "#1B212B", "#333B48", rayon=7)
                _icone(p, touche.adjusted(6, 6, -6, -6), icone, "#C8CDD5")
    return _t.image


def _boucle(libelles: list[str]) -> QImage:
    """Une boucle découpée : les coupes sur l'onde, un pad par tranche."""
    largeur, hauteur = 1000.0, 250.0
    teinte = PAGE_COLORS["Samples"]
    with _Toile(largeur, hauteur) as (p, _t):
        onde = QRectF(40, 20, 600, 120)
        _boite(p, onde, PANEL_LO, "#2A3240", rayon=8)
        tirage = random.Random(11)
        attaques = [0.0, 0.11, 0.24, 0.37, 0.5, 0.61, 0.75, 0.87]
        chemin = QPainterPath()
        for i in range(600):
            t = i / 599.0
            depuis = max(a for a in attaques if a <= t + 1e-9)
            enveloppe = math.exp(-(t - depuis) * 26.0)
            y = onde.center().y() + (tirage.random() * 2 - 1) * enveloppe * 48
            x = onde.left() + 10 + t * (onde.width() - 20)
            if i == 0:
                chemin.moveTo(x, y)
            else:
                chemin.lineTo(x, y)
        p.setPen(_crayon(teinte, 0.9))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(chemin)
        for rang, a in enumerate(attaques):
            x = onde.left() + 10 + a * (onde.width() - 20)
            p.setPen(_crayon(GOLD_HI, 1.4))
            p.drawLine(QPointF(x, onde.top() + 6), QPointF(x, onde.bottom()
                                                           - 6))
            _texte(p, x + 4, onde.top() + 6, str(rang + 1), _police(10, 800),
                   GOLD_HI)
        _texte(p, onde.center().x(), onde.bottom() + 10,
               _libelle(libelles, 0), _police(13, 700), ENCRE, "centre",
               onde.width())

        # Le kit : un pad par tranche, tous sur le même fichier.
        kit = QRectF(700, 20, 260, 120)
        _boite(p, kit, PANEL, "#2A3240", rayon=8)
        for rang in range(8):
            c, r = rang % 4, rang // 4
            cellule = QRectF(kit.left() + 22 + c * 58, kit.top() + 14 + r * 52,
                             42, 42)
            art.paint_pad(p, cellule, PAD_CYCLE[(rang * 3) % 12], glow=0.25)
            _texte(p, cellule.center().x(), cellule.top() + 12,
                   str(rang + 1), _police(10, 900), INK, "centre")
        _texte(p, kit.center().x(), kit.bottom() + 10, _libelle(libelles, 1),
               _police(13, 700), ENCRE, "centre", kit.width() + 60)
        _fleche(p, onde.right() + 8, onde.center().y(), kit.left() - 8,
                onde.center().y(), GREY, 1.8)
        _texte(p, largeur / 2.0, 196, _libelle(libelles, 2),
               _police(TEXTE_FIG),
               ENCRE_DOUCE, "centre", 860, 2)
    return _t.image


def _console(libelles: list[str]) -> QImage:
    """La console de l'étape Mixer : le spectre, une tranche par piste, les
    deux retours, la sortie — et le guide, ses cinq points en tête."""
    largeur, hauteur = 1000.0, 356.0
    parties = (PAD_GREEN, PAD_BLUE, PAD_PURPLE, PAD_ORANGE)
    with _Toile(largeur, hauteur) as (p, _t):
        ecran = QRectF(30, 16, 560, 324)
        _boite(p, ecran, CARTOUCHE, rayon=12)
        spectre = QRectF(ecran.left() + 12, ecran.top() + 12, 138,
                         ecran.height() - 24)
        console = QRectF(spectre.right() + 8, spectre.top(), 250,
                         spectre.height())
        guide = QRectF(console.right() + 8, spectre.top(),
                       ecran.right() - 12 - console.right() - 8,
                       spectre.height())
        for zone in (spectre, console, guide):
            _boite(p, zone, "#1A2029", rayon=9)

        # Le spectre : ce que chaque piste occupe, du grave à l'aigu — une
        # courbe pleine par piste, à sa couleur.
        base = spectre.bottom() - 14
        formes = (
            ((0.0, 0.25), (0.14, 0.86), (0.32, 0.5), (0.62, 0.42),
             (1.0, 0.3)),
            ((0.0, 0.55), (0.14, 0.7), (0.34, 0.2), (0.5, 0.0), (1.0, 0.0)),
            ((0.0, 0.0), (0.3, 0.1), (0.5, 0.62), (0.72, 0.3), (1.0, 0.05)),
            ((0.0, 0.0), (0.45, 0.05), (0.7, 0.5), (0.86, 0.36),
             (1.0, 0.1)))
        for couleur, forme in zip(parties, formes):
            points = [QPointF(spectre.left() + 10 + x * (spectre.width() - 20),
                              base - y * (spectre.height() - 44))
                      for x, y in forme]
            chemin = QPainterPath(QPointF(spectre.left() + 10, base))
            chemin.lineTo(points[0])
            # D'un point au suivant, une courbe à tangentes plates : un
            # spectre n'a pas d'angles.
            for avant, apres in zip(points, points[1:]):
                milieu = (avant.x() + apres.x()) / 2.0
                chemin.cubicTo(QPointF(milieu, avant.y()),
                               QPointF(milieu, apres.y()), apres)
            chemin.lineTo(spectre.right() - 10, base)
            chemin.closeSubpath()
            fond = QColor(couleur)
            fond.setAlphaF(0.4)
            p.setPen(_crayon(couleur, 1.2))
            p.setBrush(fond)
            p.drawPath(chemin)

        def tranche(x: float, couleur: str, niveau: float,
                    piste: bool = True) -> QRectF:
            """Une tranche : son nom, ses deux boutons, son curseur et ses
            vumètres, M et S — un retour ou la sortie n'ont que le curseur
            et un vumètre."""
            haut = console.top() + 10
            art.paint_pad(p, QRectF(x, haut, 27, 12), couleur, glow=0.0,
                          radius=3, sheen=False)
            if piste:
                for rang in range(2):
                    centre = QPointF(x + 7 + rang * 13, haut + 25)
                    p.setPen(_crayon(OLED_DIM, 1.2))
                    p.setBrush(QColor("#232A35"))
                    p.drawEllipse(centre, 5.5, 5.5)
                    p.setPen(_crayon(couleur, 1.5))
                    p.drawLine(centre, QPointF(
                        centre.x() + (3.0 if rang else -2.0),
                        centre.y() - 4.2))
            course = QRectF(x + 5, haut + 40, 4,
                            console.bottom() - 34 - (haut + 40))
            _boite(p, course, "#0E1218", rayon=2)
            poignee = course.bottom() - niveau * course.height()
            _boite(p, QRectF(course.left(), poignee, course.width(),
                             course.bottom() - poignee), couleur, rayon=2)
            _boite(p, QRectF(x + 1, poignee - 4, 12, 8), "#E9E4DA", rayon=2)
            for rang in range(2 if piste else 1):
                barre = QRectF(x + 17 + rang * 5, course.top(), 3.5,
                               course.height())
                _boite(p, barre, "#0E1218", rayon=1.5)
                part = niveau * (0.92 if rang == 0 else 0.7)
                _boite(p, QRectF(barre.left(),
                                 barre.bottom() - part * barre.height(),
                                 barre.width(), part * barre.height()),
                       PAD_GREEN, rayon=1.5)
            if piste:
                for rang in range(2):
                    _boite(p, QRectF(x + rang * 14, console.bottom() - 24,
                                     12, 12), "#232A35", OLED_DIM, rayon=3)
            return QRectF(x, haut, 27, console.height() - 20)

        gauche = console.left() + 8
        pistes = [tranche(gauche + rang * 31, couleur, niveau)
                  for rang, (couleur, niveau) in enumerate(
                      zip(parties, (0.74, 0.62, 0.48, 0.58)))]
        retours = [tranche(gauche + 132 + rang * 31, couleur, 0.5,
                           piste=False)
                   for rang, couleur in enumerate((PAD_CYAN, PAD_MAGENTA))]
        sortie = tranche(gauche + 204, GOLD, 0.66, piste=False)

        # Le guide : son orbe, ses cinq points — réglé, à voir, pas encore
        # mesuré —, puis la carte du point à voir.
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(PAD_CYAN))
        p.drawEllipse(QPointF(guide.left() + 18, guide.top() + 18), 7, 7)
        p.setBrush(QColor(OLED_DIM))
        p.drawRoundedRect(QRectF(guide.left() + 32, guide.top() + 15,
                                 guide.width() - 46, 5), 2.5, 2.5)
        for rang, etat in enumerate(("ok", "voir", "ok", "ok", "attente")):
            centre = QPointF(guide.left() + 17, guide.top() + 44 + rang * 19)
            if etat == "ok":
                p.setPen(_crayon(PAD_GREEN, 2.2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                coche = QPainterPath(QPointF(centre.x() - 4.5, centre.y()))
                coche.lineTo(centre.x() - 1, centre.y() + 3.5)
                coche.lineTo(centre.x() + 4.5, centre.y() - 3.5)
                p.drawPath(coche)
            elif etat == "voir":
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(PAD_AMBER))
                p.drawEllipse(centre, 4.5, 4.5)
            else:
                p.setPen(_crayon(OLED_DIM, 1.4))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(centre, 4.0, 4.0)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#E9E4DA" if etat == "voir" else OLED_DIM))
            p.drawRoundedRect(QRectF(
                centre.x() + 11, centre.y() - 2.5,
                (guide.width() - 44) * (0.74, 0.6, 0.66, 0.7, 0.62)[rang],
                5), 2.5, 2.5)
        carte = QRectF(guide.left() + 8, guide.top() + 142,
                       guide.width() - 16, 96)
        _boite(p, carte, "#232A35", PAD_AMBER, rayon=7)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(PAD_AMBER))
        p.drawEllipse(QPointF(carte.left() + 12, carte.top() + 13), 4, 4)
        p.setBrush(QColor(OLED_DIM))
        for ligne, part in enumerate((0.6, 0.9, 0.82, 0.5)):
            p.drawRoundedRect(QRectF(
                carte.left() + (22 if ligne == 0 else 10),
                carte.top() + 11 + ligne * 12,
                (carte.width() - 32) * part, 4), 2, 2)
        _boite(p, QRectF(carte.left() + 10, carte.bottom() - 22,
                         carte.width() * 0.62, 12), GOLD, rayon=6)

        # Cinq repères : un numéro sur chaque élément, repris devant sa
        # légende.
        reperes = (
            (spectre.right() - 6, spectre.top() + 6),
            (pistes[1].center().x(), pistes[1].center().y() + 26),
            (retours[0].right() + 2, retours[0].center().y() + 26),
            (sortie.center().x() - 2, sortie.center().y() + 26),
            (guide.right() - 6, guide.top() + 6))
        for rang, (x, y) in enumerate(reperes):
            _numero(p, x, y, rang + 1, 10)
            ligne = 16.0 + rang * 67.0
            _numero(p, 622.0, ligne + 12.0, rang + 1)
            _texte(p, 644, ligne, _libelle(libelles, rang * 2),
                   _police(TITRE_FIG, 800), ENCRE, largeur=330)
            _texte(p, 644, ligne + 24, _libelle(libelles, rang * 2 + 1),
                   _police(TEXTE_FIG), ENCRE_DOUCE, largeur=330, lignes=2)
    return _t.image


#: Les figures, et combien de libellés chacune attend.
FIGURES: dict[str, tuple[Callable[[list[str]], QImage], int]] = {
    "fenetre": (_fenetre, 0),
    "espaces": (_espaces, len(spaces.SPACES) + len(spaces.PAGES)),
    "lecteur": (_lecteur, 13),
    "flux": (_flux, 10),
    "plan": (_plan, 8),
    "pastille": (_pastille, 10),
    "sante": (_sante, 8),
    "echantillons": (_echantillons, 10),
    "generateur": (_generateur, 8),
    "atelier": (_atelier, 18),
    "ecrans": (_ecrans, 9),
    "boucle": (_boucle, 3),
    "console": (_console, 10),
}


def figure(nom: str, libelles: list[str]) -> QImage:
    """La figure ``nom``, avec ses libellés ; une image vide si elle
    n'existe pas ou ne se dessine pas — un dessin manqué ne doit pas priver
    le lecteur du texte qui l'entoure."""
    entree = FIGURES.get(nom)
    if entree is None:
        log.warning("figure inconnue dans le manuel : %s", nom)
        return QImage()
    try:
        return entree[0](list(libelles))
    except Exception:                   # noqa: BLE001 - un dessin ne casse rien
        log.exception("figure %s impossible à dessiner", nom)
        return QImage()
