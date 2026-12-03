# -*- coding: utf-8 -*-
"""Le parcours de [Volume par lots…], commun aux pages Presets, Kits et
Morceaux.

La page donne ses lignes — celles que sa liste montre sous sa recherche et
son filtre, et celles qu'on y a choisies — ; le relevé des fichiers, puis
l'écriture ou l'annulation, partent en tâche de fond ; entre les deux, la
fenêtre (:class:`~.batchdialog.BatchDialog`) montre le plan. Rien n'est
écrit sans qu'elle ait été validée : c'est elle, le plan montré avant
l'écriture.

L'écriture et l'annulation ont leur boîte de progression, et son
[Annuler] : neuf cents presets ne s'écrivent pas en un instant. Arrêtées en
chemin, elles disent ce qui est fait, et [Annuler le dernier lot] reste là
— pour revenir en arrière, ou pour remettre le reste.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtWidgets import QMessageBox

from ..core import batch
from ..i18n import N_, counted, tr
from .batchdialog import _FILES, BatchDialog

__all__ = ["targets", "filter_text", "open_batch", "store"]

#: Au plus tant de fichiers nommés dans la boîte qui dit ce qui est laissé.
_NAMED = 12


def store() -> Path:
    """Où les lots gardent leurs originaux : dans le dossier de
    l'application, hors de la carte. Lu à chaque appel — la configuration
    peut avoir été déplacée."""
    from .. import config

    return config.CONFIG_DIR / "lots"


def targets(page) -> tuple[list[str], list[str]]:
    """``(chemins affichés, chemins choisis)`` de la liste de la page, dans
    l'ordre où elle les montre."""
    model, proxy = page._model, page._proxy

    def rel(row: int) -> str:
        return model.row_at(proxy.mapToSource(proxy.index(row, 0)).row())["rel"]

    shown = [rel(row) for row in range(proxy.rowCount())]
    rows = sorted(index.row()
                  for index in page._table.selectionModel().selectedRows())
    return shown, [rel(row) for row in rows]


def _steps(progress):
    """La progression du cœur (fait, total, nom), dite à la tâche de fond
    (fait, total)."""
    return lambda done, total, _name: progress((done, total))


def _survey(card, kind, rels, progress, should_stop):
    return batch.survey(card, kind, rels, progress=_steps(progress),
                        should_stop=should_stop)


def _apply(card, plan, progress, should_stop):
    return batch.apply(card, plan, store(), progress=_steps(progress),
                       should_stop=should_stop)


def _undo(card, lot, progress, should_stop):
    return batch.undo(card, lot, progress=_steps(progress),
                      should_stop=should_stop)


def filter_text(page) -> str:
    """Le filtre de la liste, en clair : sa recherche, sa catégorie."""
    parts = []
    text = page._search.text().strip()
    if text:
        parts.append(tr("recherche « %s »") % text)
    category = getattr(page, "_category", None)
    name = category.currentData() if category is not None else ""
    if name:
        parts.append(tr("catégorie %s") % tr(name))
    return ", ".join(parts)


def _syncing(page) -> bool:
    """La carte se synchronise-t-elle ? Un lot — ou une annulation — écrit
    pendant qu'elle envoie ses fichiers laisserait la carte et la copie de
    travail différentes, sans le dire : il attend, et c'est dit."""
    work = getattr(page.ctx, "card_work", None)
    if work is None or not getattr(work, "busy", False):
        return False
    page.say(tr("La carte se synchronise : le lot attend qu'elle ait fini. "
                "Réessayez dans un instant."))
    return True


def _songs_confirmed(page, plan) -> bool:
    """Récrire des morceaux se demande — « non » par défaut : combien, ce
    qui change, et qu'un morceau ouvert sur le Deluge s'y recharge."""
    songs = counted(len(plan.changed()), *_FILES["song"])
    answer = QMessageBox.question(
        page, tr("Volume par lots"),
        tr("Récrire en place %s ?\n\nDans chaque morceau, seuls les volumes "
           "des pistes changent — rien d'autre n'est touché. L'original de "
           "chacun est gardé hors de la carte, et [Annuler le dernier lot] "
           "le remet.\n\nUn morceau ouvert sur le Deluge doit y être "
           "rechargé : l'enregistrer là-bas effacerait le lot.") % songs,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes


def open_batch(page, kind: str, done) -> None:
    """[Volume par lots…] : relève les fichiers de la liste, montre le
    plan, puis écrit — ou annule le dernier lot. ``done()`` est appelé
    après une écriture : la page y relit ce qu'elle montre."""
    card = page.writable_card()
    if card is None or _syncing(page):
        return
    shown, chosen = targets(page)
    if not shown:
        page.say(tr("La liste est vide : rien à régler."))
        return
    filtered = filter_text(page)

    def show(readings) -> None:
        by_rel = {reading.rel: reading for reading in readings}
        # Le dernier lot de **cette** carte : un lot ne s'annule que là où
        # il a été écrit.
        last = batch.last_batch(store(), card)
        dialog = BatchDialog(kind, readings, [by_rel[rel] for rel in chosen],
                             filtered, last, page.color, page)
        dialog.exec()
        if dialog.wants() == "apply":
            plan = dialog.plan()
            # Une synchronisation a pu partir pendant que la fenêtre était
            # ouverte.
            if _syncing(page):
                return
            if kind == "song" and not _songs_confirmed(page, plan):
                return
            page.run(_apply, card, plan,
                     title=tr("Volume par lots…"), modal=True,
                     on_result=lambda outcome: _report(page, outcome, done),
                     on_error=lambda message: _failed(page, message, done))
        elif dialog.wants() == "undo":
            _undo_last(page, card, last, done)

    page.run(_survey, card, kind, shown, title=tr("Lecture des volumes…"),
             on_result=show)


def _undo_last(page, card, lot, done) -> None:
    """Annule le dernier lot — celui que la fenêtre a nommé —, après
    l'avoir demandé : la question dit ce qu'il remet — des presets, des
    kits, des morceaux —, d'où qu'on l'ouvre."""
    if _syncing(page):
        return
    files = counted(len(lot.files), *_FILES.get(
        lot.kind, (N_("%d fichier"), N_("%d fichiers"))))
    answer = QMessageBox.question(
        page, tr("Annuler le dernier lot"),
        tr("Remettre %s tels qu'ils étaient avant le dernier lot ?\n\nUn "
           "fichier qui a changé depuis est laissé tel quel.") % files,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No)
    if answer != QMessageBox.StandardButton.Yes or _syncing(page):
        return
    page.run(_undo, card, lot, title=tr("Annulation du lot…"), modal=True,
             on_result=lambda outcome: _report(page, outcome, done),
             on_error=lambda message: _failed(page, message, done))


def _failed(page, message: str, done) -> None:
    """Le lot — ou son annulation — s'est arrêté sur une erreur qu'il
    n'attendait pas : c'est dit, avec ce qu'il reste à faire, et la page
    relit ce qu'elle montre. Sans cela la boîte de progression se fermait,
    et plus rien."""
    page.say(tr("Volume par lots : arrêté sur une erreur."))
    QMessageBox.warning(
        page, tr("Volume par lots"),
        tr("Le travail s'est arrêté sur une erreur :\n\n%s\n\nCe qui était "
           "déjà fait le reste. [Annuler le dernier lot] remet les fichiers "
           "déjà récrits, ou finit une annulation commencée.") % message)
    # Une partie a pu être écrite : la fenêtre recompte et l'envoie.
    page.cardModified.emit()
    done()


def _said(outcome) -> str:
    """Le bilan en une phrase — et, quand il y a de quoi, la commande qui
    revient en arrière ou qui finit."""
    summary = outcome.summary()
    if outcome.undone:
        if outcome.pending and not outcome.stopped:
            return tr("Annulation incomplète : %s. [Annuler le dernier lot] "
                      "réessaie.") % summary
        if outcome.stopped:
            return tr("Annulation arrêtée : %s. [Annuler le dernier lot] "
                      "remet le reste.") % summary
        return tr("Lot annulé : %s.") % summary
    text = (tr("Volume par lots arrêté : %s.") if outcome.stopped
            else tr("Volume par lots : %s.")) % summary
    if outcome.written:
        text = tr("%s [Annuler le dernier lot] revient en arrière.") % text
    return text


def _report(page, outcome, done) -> None:
    """Dit le bilan ; nomme ce qui est laissé, avec la raison."""
    page.say(_said(outcome))
    if outcome.refused:
        lines = [tr("%s : %s") % (Path(rel).name, reason)
                 for rel, reason in outcome.refused[:_NAMED]]
        more = len(outcome.refused) - _NAMED
        if more > 0:
            lines.append(counted(more, N_("… et %d autre."),
                                 N_("… et %d autres.")))
        QMessageBox.warning(
            page, tr("Volume par lots"),
            tr("Ces fichiers sont laissés tels quels :\n\n%s")
            % "\n".join(lines))
    if outcome.written:
        # Des fichiers de la carte ont changé : la fenêtre rafraîchit et
        # les envoie au Deluge.
        page.cardModified.emit()
    done()
