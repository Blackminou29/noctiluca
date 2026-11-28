# -*- coding: utf-8 -*-
"""Les cinq espaces de l'application, et les pages que chacun réunit.

Douze pages de même poids alignées dans une colonne ne disaient ni que
l'atelier est le centre, ni que « Presets », « Kits », « Échantillons » et
« Générateur » parlent de la même chose. Elles sont rangées par ce qu'on
vient y faire :

* **Accueil** — par où commencer, et le mémo du musicien ;
* **Atelier** — le morceau, de l'idée au fichier fini ;
* **Sons** — choisir, écouter, ranger, créer un son ;
* **Deluge** — ce que la machine contient et ce qui s'y relie ;
* **Réglages**.

Les pages gardent leur clé (``Samples``, ``Health``…) : l'aide, le manuel et
les adresses ``Page#Partie`` les citent. Ce module ne connaît pas Qt : la
fenêtre s'en sert pour sa colonne, l'en-tête d'une page pour ses onglets, les
figures du manuel pour se dessiner. Un essai tient ses titres et ses icônes
d'accord avec ceux des pages (``TITLE``, ``ICON``).
"""

from __future__ import annotations

from dataclasses import dataclass

from ..i18n import N_

__all__ = ["PageInfo", "Space", "SPACES", "PAGES", "space", "space_of",
           "siblings", "mark", "remembered", "remember"]


@dataclass(frozen=True)
class PageInfo:
    """Ce que la navigation dit d'une page : son nom, son icône, et ce qu'on
    y fait — en français, traduits à l'affichage."""

    key: str
    title: str
    icon: str
    hint: str


@dataclass(frozen=True)
class Space:
    """Un espace : son pad dans la colonne, et ses pages dans l'ordre de
    leurs onglets."""

    key: str
    title: str
    icon: str
    pages: tuple[str, ...]
    hint: str


_PAGES = (
    PageInfo("Dashboard", N_("Accueil"), "home",
             N_("par où commencer, et où en sont le morceau, la carte et "
                "le Deluge")),
    PageInfo("Toolbox", N_("Mémo"), "memo",
             N_("gammes, accords, tempos et valeurs du Deluge")),
    PageInfo("Atelier", N_("Atelier"), "atelier",
             N_("le morceau, de l'idée au fichier fini")),
    PageInfo("Synths", N_("Presets"), "synth",
             N_("les sons de synthé de la carte : écouter, comprendre, "
                "utiliser")),
    PageInfo("Kits", N_("Kits"), "kit",
             N_("les kits de batterie, rangée par rangée")),
    PageInfo("Samples", N_("Échantillons"), "samples",
             N_("les échantillons : écouter, ranger, traiter, découper")),
    PageInfo("Generator", N_("Générateur"), "wand",
             N_("créer un son ou un kit, par genre ou au hasard")),
    PageInfo("Songs", N_("Morceaux"), "song",
             N_("les morceaux de la machine : leur contenu, les écouter, "
                "les exporter")),
    PageInfo("Health", N_("Santé"), "health",
             N_("ce qui va mal sur la carte et comment le réparer ; les "
                "sauvegardes")),
    PageInfo("Hub", N_("Hub MIDI"), "hub",
             N_("claviers, Deluge et DAW reliés par l'ordinateur")),
    PageInfo("Daw", N_("DAW"), "link",
             N_("le pont entre le Deluge et votre logiciel de musique")),
    PageInfo("Settings", N_("Réglages"), "settings",
             N_("la carte, le Deluge branché, l'écoute, l'apparence")),
)

#: Les douze pages par leur clé, dans l'ordre des espaces.
PAGES: dict[str, PageInfo] = {page.key: page for page in _PAGES}

#: Les cinq espaces, dans l'ordre de la colonne. « Sons » s'ouvre sur les
#: presets : sur la machine on choisit un synthé ou un kit, l'échantillon
#: en est la matière.
SPACES: tuple[Space, ...] = (
    Space("accueil", N_("Accueil"), "home", ("Dashboard", "Toolbox"),
          N_("par où commencer ; le mémo du musicien")),
    Space("studio", N_("Atelier"), "atelier", ("Atelier",),
          N_("le morceau, de l'idée au fichier fini")),
    Space("sons", N_("Sons"), "samples",
          ("Synths", "Kits", "Samples", "Generator"),
          N_("presets, kits, échantillons ; créer un son")),
    Space("deluge", N_("Deluge"), "deluge",
          ("Songs", "Health", "Hub", "Daw"),
          N_("les morceaux de la machine, sa carte, ses branchements")),
    Space("reglages", N_("Réglages"), "settings", ("Settings",),
          N_("la carte, le Deluge branché, l'écoute, l'apparence")),
)

_PAR_CLE = {espace.key: espace for espace in SPACES}
_DE_LA_PAGE = {page: espace for espace in SPACES for page in espace.pages}


def space(key: str) -> Space | None:
    """L'espace de cette clé (``"sons"``), ou rien."""
    return _PAR_CLE.get(str(key or ""))


def space_of(page: str) -> Space | None:
    """L'espace qui réunit la page ``page`` (``"Kits"``), ou rien."""
    return _DE_LA_PAGE.get(str(page or ""))


def siblings(page: str) -> tuple[str, ...]:
    """Les pages de l'espace de ``page``, elle comprise, dans l'ordre de
    leurs onglets ; rien pour une page inconnue."""
    espace = space_of(page)
    return espace.pages if espace is not None else ()


def mark(space_key: str) -> str:
    """Le chiffre du raccourci d'un espace, après ``Ctrl+`` : ``"1"`` pour
    l'accueil … ``"5"`` pour les réglages ; rien pour une clé inconnue."""
    for rang, espace in enumerate(SPACES, 1):
        if espace.key == space_key:
            return str(rang)
    return ""


def remembered(text: str) -> dict[str, str]:
    """La dernière page vue de chaque espace, relue de l'état de la
    fenêtre : ``"sons=Kits;deluge=Health"``. Ne garde que des espaces
    connus et des pages qui leur appartiennent."""
    pages: dict[str, str] = {}
    for morceau in str(text or "").split(";"):
        cle, _, page = morceau.partition("=")
        espace = space(cle.strip())
        if espace is not None and page.strip() in espace.pages:
            pages[espace.key] = page.strip()
    return pages


def remember(pages: dict[str, str]) -> str:
    """L'inverse de :func:`remembered`, dans l'ordre des espaces."""
    return ";".join("%s=%s" % (espace.key, pages[espace.key])
                    for espace in SPACES
                    if pages.get(espace.key) in espace.pages)
