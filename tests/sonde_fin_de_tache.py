# -*- coding: utf-8 -*-
"""La fin d'une tâche de fond, sous charge — lancée dans un processus à part
par ``TestTasks.test_mille_taches_sans_interblocage``.

    python sonde_fin_de_tache.py [TÂCHES] [GESTES]

L'application se figeait une fois sur quelques milliers de tâches (deux
suites d'essais arrêtées, le 27 novembre 2026). À la fin d'une tâche, le fil
de travail détruisait son ``Worker`` — un objet Qt écrit en Python — et ses
relais de signaux : il y prenait un verrou de Qt, puis attendait le verrou
de Python. Le fil de l'interface, qui tient le verrou de Python dans le
rappel du résultat, créait ou détruisait au même moment des objets Qt
branchés à des signaux — le panneau du guide refait ses cartes — et
attendait le premier verrou. Personne ne cédait.

Ce programme lance ``TÂCHES`` tâches vides (1 000 à défaut) ; le rappel de
chacune crée, branche et détruit ``GESTES`` objets Qt (300 à défaut). Le
chien de garde est celui de ``faulthandler``, en C : il écrit la pile de
chaque fil et arrête tout si une tâche ne finit pas en vingt secondes. Un
fil de Python n'y verrait rien — le fil figé tient le verrou de Python.

Rien n'est écrit chez l'utilisateur : la configuration est détournée avant
tout import de l'application ; rien n'est montré à l'écran.
"""
import faulthandler
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["NOCTILUCA_CONFIG"] = tempfile.mkdtemp(prefix="noctiluca-tests-")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PyQt6.QtCore import QObject, QTimer                      # noqa: E402
from PyQt6.QtWidgets import QApplication, QLabel, QWidget     # noqa: E402

from delugeapp.ui import tasks                                # noqa: E402

TACHES = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
GESTES = int(sys.argv[2]) if len(sys.argv) > 2 else 300
#: Ce qu'on laisse à une tâche pour finir, en secondes.
ATTENTE = 20

app = QApplication(sys.argv[:1])
hote = QWidget()
etat = {"faites": 0}


def armer() -> None:
    """Vingt secondes pour finir la tâche suivante — sinon les piles, et
    l'arrêt."""
    faulthandler.dump_traceback_later(ATTENTE, exit=True)


def gestes() -> None:
    """Ce que fait le rappel d'un résultat dans l'application : des pièces
    créées, branchées, détruites."""
    for _ in range(GESTES):
        objet = QObject()
        objet.destroyed.connect(lambda *_a: None)
        minuterie = QTimer()
        minuterie.timeout.connect(lambda: None)
        etiquette = QLabel("x", hote)
        etiquette.setParent(None)
        del objet, minuterie, etiquette


def resultat(_valeur) -> None:
    gestes()
    etat["faites"] += 1
    armer()
    if etat["faites"] < TACHES:
        lancer()
    else:
        app.quit()


def lancer() -> None:
    tasks.run_task(hote, lambda: 1, on_result=resultat, quiet=True)


armer()
debut = time.monotonic()
QTimer.singleShot(0, lancer)
app.exec()
faulthandler.cancel_dump_traceback_later()
tasks.stop_all(2000)
print("%d tâches, %d gestes chacune : aucun interblocage (%.1f s)"
      % (etat["faites"], GESTES, time.monotonic() - debut))
