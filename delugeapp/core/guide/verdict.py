# -*- coding: utf-8 -*-
"""Juger un constat : erreur probable, à écouter, voulu, ou simple réglage.

Un détecteur ne tranche pas : il apporte des **preuves**, dans les deux
sens — ce qui plaide l'erreur (la note est seule, longue, sur un temps fort,
elle frotte contre une autre piste), ce qui plaide le choix (elle revient
dans un motif, elle fait partie d'une figure transposée, une autre piste la
joue aussi). Le verdict est leur balance, et chaque preuve reste lisible :
l'écran les montre telles quelles.

* **erreur probable** — la balance penche nettement : la correction est
  proposée d'abord ;
* **à écouter** — elle ne penche pas : le guide fait entendre les deux
  versions, donne son avis, et laisse trancher ;
* **voulu** — un procédé reconnu, ou des preuves de choix nettes : rien à
  corriger, une chose apprise ;
* **réglage** — rien n'est faux dans la musique, un réglage n'a pas suivi
  (posé par le détecteur, sans balance).
"""

from __future__ import annotations

from dataclasses import dataclass, field

__all__ = ["ERROR", "LISTEN", "MEANT", "SETTING", "VERDICTS", "Evidence",
           "judge"]

ERROR, LISTEN, MEANT, SETTING = "erreur", "ecouter", "voulu", "reglage"

#: Les verdicts, du plus pressant au moins pressant : l'ordre de l'écran.
VERDICTS: tuple[str, ...] = (ERROR, LISTEN, SETTING, MEANT)

#: La balance à partir de laquelle un constat est une erreur probable, et
#: celle en deçà de laquelle il est voulu. Entre les deux : à écouter.
#: Réglées sur les morceaux que l'application compose (aucune erreur à y
#: trouver) et sur des erreurs glissées dans ces morceaux
#: (``tests/test_guide.py``, ``TestLaCompetenceDuGuide``).
ERROR_AT = 2.0
MEANT_AT = -1.0


@dataclass
class Evidence:
    """Les preuves d'un constat : ``(poids, phrase)`` de chaque côté."""

    doubts: list[tuple[float, str]] = field(default_factory=list)
    excuses: list[tuple[float, str]] = field(default_factory=list)

    def blame(self, weight: float, reason: str) -> None:
        """Une preuve qui plaide l'erreur."""
        self.doubts.append((float(weight), reason))

    def excuse(self, weight: float, reason: str) -> None:
        """Une preuve qui plaide le choix."""
        self.excuses.append((float(weight), reason))

    def balance(self, habit: float = 1.0) -> float:
        """Ce qui plaide l'erreur moins ce qui plaide le choix. ``habit``
        (0 à 1) rabat les doutes d'un détecteur que l'utilisateur a souvent
        contredit (:mod:`.memory`)."""
        return float(habit) * sum(w for w, _r in self.doubts) \
            - sum(w for w, _r in self.excuses)


def judge(evidence: Evidence, habit: float = 1.0) -> tuple[str, float]:
    """``(verdict, confiance de 0 à 1)`` d'un constat."""
    balance = evidence.balance(habit)
    if balance >= ERROR_AT:
        return ERROR, min(1.0, 0.5 + (balance - ERROR_AT) / 3.0)
    if balance <= MEANT_AT:
        return MEANT, min(1.0, 0.5 + (MEANT_AT - balance) / 3.0)
    # À écouter : d'autant plus sûr qu'on est loin des deux seuils.
    middle = (ERROR_AT + MEANT_AT) / 2.0
    half = (ERROR_AT - MEANT_AT) / 2.0
    return LISTEN, max(0.2, 1.0 - abs(balance - middle) / half)
