# -*- coding: utf-8 -*-
"""Anglais de ``delugeapp/ui/aide.py`` : ce que fait chaque commande."""

TEXTS = {
    "Au démarrage, au plus une fois par jour, lit sur GitHub le numéro de la "
    "dernière version, et vous prévient si elle est plus récente. Rien "
    "d'autre ne part sur le réseau":
        "At start-up, at most once a day, reads the number of the latest "
        "version on GitHub, and tells you if it is newer. Nothing else goes "
        "out on the network",
    "**Écrit sur la carte.** Tire du son choisi une table d'onde — une "
    "période prélevée 64 fois, du début à la fin — et l'écrit dans "
    "SAMPLES/WAVETABLES, après votre accord":
        "**Writes to the card.** Draws a wavetable from the chosen sound — one "
        "period taken 64 times, from start to end — and writes it into "
        "SAMPLES/WAVETABLES, after your go-ahead",
    "**Écrit sur la carte.** Pose le son sur le premier pad libre des "
    "favoris d'échantillons du Deluge — ou l'en retire —, après votre accord":
        "**Writes to the card.** Puts the sound on the first free pad of the "
        "Deluge's sample favourites — or takes it off —, after your go-ahead",
    "Fait des sons d'un dossier un preset multi-échantillon : une tranche du "
    "clavier par son, la hauteur lue dans le nom ou à l'écoute. Le plan est "
    "montré avant d'écrire dans SYNTHS":
        "Turns a folder's sounds into a multisample preset: one keyboard "
        "range per sound, the pitch read from the name or by listening. The "
        "plan is shown before writing into SYNTHS",
    "Les sons que la piste a eus avant celui-ci, du plus récent au plus "
    "ancien : ce que « Autre son » a remplacé n'est pas perdu":
        "The sounds the track had before this one, newest first: what "
        "“Another sound” replaced is not lost",
    "Rend à la piste le son choisi dans la liste d'à côté ; le son actuel y "
    "prend sa place":
        "Gives the track back the sound chosen in the list next to it; the "
        "current sound takes its place there",
    "Le nom est demandé et le plan montré avant d'écrire ; aucun fichier "
    "existant n'est remplacé":
        "You are asked for a name and shown the plan before anything is "
        "written; no existing file is replaced",
    "Coupe l'écoute en cours  (Espace)": "Stops the current playback  (Space)",
    "Aller choisir l'emplacement de la carte dans les réglages":
        "Go and choose the card's location in the settings",
    "Cherche une carte Deluge sur les lecteurs branchés : est reconnu tout "
    "dossier contenant au moins deux des dossiers SONGS, SYNTHS, KITS et "
    "SAMPLES":
        "Looks for a Deluge card on the connected drives: any folder holding "
        "at least two of the SONGS, SYNTHS, KITS and SAMPLES folders is "
        "recognised",
    "Ouvre le dossier du fichier dans l'explorateur Windows — rien n'est "
    "modifié":
        "Opens the file's folder in Windows Explorer — nothing is changed",

    # -- Échantillons --------------------------------------------------------
    "Joue l'échantillon sélectionné sur l'ordinateur  (ou sur le Deluge si "
    "vous l'avez demandé dans les réglages)":
        "Plays the selected sample on the computer  (or on the Deluge if you "
        "asked for it in the settings)",
    "Filtre la liste sur le nom du fichier ; la recherche part toute seule "
    "après une courte pause":
        "Filters the list by file name; the search starts by itself after a "
        "short pause",
    "Ne montre que les échantillons d'une catégorie — celle-ci vient du "
    "dossier où ils sont rangés":
        "Shows only the samples of one category — it comes from the folder "
        "they are stored in",
    "Ne montre que les sons d'une certaine longueur : utile pour isoler les "
    "frappes courtes des nappes":
        "Shows only sounds of a certain length: handy to tell short hits "
        "from pads",
    "Ne montre que les échantillons marqués d'une étoile pleine dans "
    "l'aperçu":
        "Shows only the samples marked with a full star in the preview",
    "Marque ce son comme favori ; le filtre « Favoris » au-dessus s'en sert":
        "Marks this sound as a favourite; the “Favourites” filter above uses "
        "it",
    "Ne montre que les sons qu'aucun preset, kit ni morceau n'utilise — "
    "candidats au rangement":
        "Shows only the sounds that no preset, kit or song uses — candidates "
        "for tidying up",
    "Ne montre que les fichiers réclamés par un preset mais absents de la "
    "carte":
        "Shows only the files a preset asks for but that are missing from "
        "the card",
    "**Écrit sur la carte.** Choisissez des sons ou des presets du PC : le "
    "plan montre où chacun ira, ce qui est déjà sur la carte et ce que le "
    "Deluge refuserait, avant toute copie. Un dossier ou un pack entier se "
    "glisse sur la fenêtre  (Ctrl+I)":
        "**Writes to the card.** Choose sounds or presets on the PC: the plan "
        "shows where each one will go, what is already on the card and what "
        "the Deluge would refuse, before anything is copied. A folder or a "
        "whole pack can be dropped on the window  (Ctrl+I)",

    # -- Presets -------------------------------------------------------------
    "Rend le preset et le joue — approximation calculée par l'ordinateur, ou "
    "vrai son de la machine si le Deluge est branché et l'écoute réglée sur "
    "lui":
        "Renders the preset and plays it — an approximation computed by the "
        "computer, or the machine's real sound if the Deluge is plugged in and "
        "playback is set to it",
    "Filtre les presets sur leur nom": "Filters the presets by name",
    "Ne montre que les presets d'une catégorie, déduite de leur dossier et "
    "de leur contenu":
        "Shows only the presets of one category, worked out from their "
        "folder and their content",
    "Copie le preset sous un nouveau nom, dans le même dossier de la carte — "
    "l'original n'est pas touché":
        "Copies the preset under a new name, in the same folder of the card "
        "— the original is not touched",
    "Ouvre ce preset dans le générateur pour le muter ou en tirer des "
    "variantes — l'original n'est jamais réécrit":
        "Opens this preset in the generator to mutate it or draw variations "
        "from it — the original is never rewritten",

    # -- Kits ----------------------------------------------------------------
    "Joue l'échantillon de la rangée choisie dans le tableau":
        "Plays the sample of the row chosen in the table",
    "Joue le motif d'essai avec les sons du kit : sur le Deluge s'il est "
    "branché, sinon en rendu approché":
        "Plays the test pattern with the kit's sounds: on the Deluge if it is "
        "plugged in, otherwise as an approximate render",
    "Filtre les kits sur leur nom": "Filters the kits by name",
    "Charge un motif rythmique typique du genre, limité aux rangées que ce "
    "kit possède":
        "Loads a rhythm pattern typical of the genre, limited to the rows "
        "this kit has",
    "Écrit le motif d'essai dans un fichier .mid, à l'endroit que vous "
    "choisirez — hors de la carte":
        "Writes the test pattern to a .mid file, wherever you choose — "
        "outside the card",

    # -- Morceaux ------------------------------------------------------------
    "Filtre les morceaux sur leur nom": "Filters the songs by name",
    "Écrit le clip choisi dans un fichier .mid, à l'endroit que vous "
    "choisirez":
        "Writes the chosen clip to a .mid file, wherever you choose",
    "Écrit toutes les pistes du morceau dans un seul fichier .mid, une piste "
    "par clip":
        "Writes all the song's tracks to a single .mid file, one track per "
        "clip",
    "Copie le morceau **et tout ce dont il dépend** (presets, kits, "
    "échantillons) dans un dossier à part : de quoi l'emporter ailleurs sans "
    "rien perdre":
        "Copies the song **and everything it depends on** (presets, kits, "
        "samples) into a separate folder: enough to take it elsewhere without "
        "losing anything",
    "Écrit une page web décrivant le morceau : tempo, clips, instruments, "
    "échantillons utilisés":
        "Writes a web page describing the song: tempo, clips, instruments, "
        "samples used",

    # -- Générateur ----------------------------------------------------------
    "Fabrique un autre son du genre et du rôle choisis, sous une nouvelle "
    "graine à chaque clic — sauf pour les aspects allumés dans « Garder en "
    "générant »  (rien n'est encore écrit sur la carte)":
        "Makes another sound of the chosen genre and role, under a new seed "
        "at each click — except for the aspects lit in “Keep when "
        "generating”  (nothing is written to the card yet)",
    "Tire un genre, un rôle et une graine au hasard, puis génère":
        "Picks a genre, a role and a seed at random, then generates",
    "Repart du son actuel et en change quelques réglages : de quoi explorer "
    "autour d'une idée qui plaît":
        "Starts from the current sound and changes a few settings: a way to "
        "explore around an idea you like",
    "Joue le son généré — sur le Deluge s'il est branché et l'écoute réglée "
    "sur lui, sinon en rendu approché":
        "Plays the generated sound — on the Deluge if it is plugged in and "
        "playback is set to it, otherwise as an approximate render",
    "**Écrit sur la carte.** Demande un nom et un sous-dossier de SYNTHS, "
    "puis y écrit le preset ; un fichier du même nom n'est remplacé qu'après "
    "une question":
        "**Writes to the card.** Asks for a name and a SYNTHS subfolder, then "
        "writes the preset there; a file with the same name is only replaced "
        "after a question",
    "Ce que le son doit faire dans un morceau : une basse ne se règle pas "
    "comme une nappe":
        "What the sound has to do in a song: a bass is not set up like a pad",
    "Moteur de synthèse. « Choisi par le genre » laisse le générateur "
    "décider, ce qui donne les sons les plus typés":
        "Synthesis engine. “Chosen by the genre” lets the generator decide, "
        "which gives the most characteristic sounds",
    "Deux générations avec la même graine et les mêmes réglages donnent "
    "exactement le même son":
        "Two generations with the same seed and the same settings give "
        "exactly the same sound",
    "Crée huit cousins du son actuel, dans son style : chacun change un seul "
    "aspect ou pousse un seul curseur. Un clic les écoute, un double-clic en "
    "adopte un":
        "Creates eight cousins of the current sound, in its style: each one "
        "changes a single aspect or pushes a single slider. A click plays "
        "one, a double-click adopts it",
    "Mélange le son courant avec celui choisi dans l'historique : les "
    "réglages se mélangent selon le dosage, les formes d'onde basculent à "
    "mi-chemin":
        "Blends the current sound with the one chosen in the history: the "
        "settings mix according to the amount, the waveforms switch halfway",
    "Dosage du fondu : à gauche le son courant, à droite le son choisi dans "
    "l'historique":
        "Morph amount: on the left the current sound, on the right the sound "
        "chosen in the history",
    "Fabrique plusieurs presets d'un coup et les écrit dans un dossier de la "
    "carte que vous choisirez":
        "Builds several presets at once and writes them to a folder of the "
        "card you choose",
    "Assemble un kit autour d'une machine ou d'une banque de la carte (909, "
    "Linndrum, un kit d'artiste…), choisie selon le genre, puis complète les "
    "rôles manquants  (rien n'est encore écrit)":
        "Assembles a kit around a drum machine or a bank from the card (909, "
        "Linndrum, an artist kit…), chosen for the genre, then fills in the "
        "missing roles  (nothing is written yet)",
    "**Écrit sur la carte.** Écrit le kit dans KITS/, sous le nom indiqué ; "
    "un fichier du même nom n'est remplacé qu'après une question":
        "**Writes to the card.** Writes the kit into KITS/, under the name "
        "given; a file with the same name is only replaced after a question",
    "Remplace le son de la rangée choisie dans la liste par un autre du même "
    "rôle — de la même machine d'abord, puis d'une machine voisine — sans "
    "toucher au reste du kit  (rien n'est encore écrit)":
        "Replaces the sound of the row chosen in the list with another one "
        "of the same role — from the same machine first, then from a similar "
        "machine — without touching the rest of the kit  (nothing is written "
        "yet)",
    "Oriente le choix des sons : une grosse caisse techno ne ressemble pas à "
    "une grosse caisse funk ; il rallume les rangées que le genre conseille":
        "Steers the choice of sounds: a techno kick does not sound like a "
        "funk kick; it lights up again the rows the genre suggests",
    "Ouvre la liste de tous les sons de votre bibliothèque qui peuvent jouer "
    "la rangée choisie, la même machine d'abord ; un clic en écoute un, "
    "« Utiliser ce son » le met à la rangée  (rien n'est encore écrit)":
        "Opens the list of all the sounds in your library that can play the "
        "selected row, the same machine first; a click plays one, “Use this "
        "sound” puts it on the row  (nothing is written yet)",
    "Le réglage du son que la courbe fait bouger au cours du clip : coupure, "
    "résonance, volume ou panoramique":
        "The sound setting the curve moves over the clip: cutoff, resonance, "
        "volume or pan",
    "La forme de la courbe : montée, descente, vague, montée à chaque "
    "mesure, balancement à chaque temps":
        "The shape of the curve: build-up, fall, wave, a rise each bar, a "
        "swing on each beat",
    "La première valeur de la courbe, au cran de la machine : d'où part une "
    "montée":
        "The curve's first value, at the machine's step: where a rise starts",
    "La seconde valeur de la courbe : où arrive une montée ; proposée à la "
    "valeur du son":
        "The curve's second value: where a rise ends; offered at the sound's "
        "value",
    "Pose la courbe sur le clip : le réglage suit la forme d'un bout à "
    "l'autre du clip, et s'entend aussitôt. Une courbe du même réglage est "
    "remplacée  (rien n'est écrit sur la carte)":
        "Sets the curve on the clip: the setting follows the shape from one "
        "end of the clip to the other, and you hear it at once. A curve of "
        "the same setting is replaced  (nothing is written to the card)",
    "Retire du clip la courbe du réglage choisi : il reprend la valeur du "
    "son":
        "Removes the chosen setting's curve from the clip: it goes back to "
        "the sound's value",
    "La montée d'un morceau d'un geste : chaque synthé de la section joue "
    "une copie de son clip, à la durée de la section, dont la coupure "
    "s'ouvre jusqu'à la valeur du son. Les autres sections gardent leurs "
    "clips  (rien n'est écrit sur la carte)":
        "A song's build-up in one gesture: each synth in the section plays a "
        "copy of its clip, as long as the section, whose cutoff opens up to "
        "the sound's value. The other sections keep their clips  (nothing "
        "is written to the card)",
    "Fait d'un fichier MIDI un clip neuf de la piste choisie — une ligne "
    "faite dans le DAW, un rythme ; une batterie General MIDI trouve ses "
    "rangées. On choisit la piste du fichier s'il en a plusieurs  (rien "
    "n'est écrit sur la carte)":
        "Turns a MIDI file into a new clip of the chosen track — a line made "
        "in the DAW, a beat; a General MIDI drum part finds its rows. You "
        "pick the file's track if it has several  (nothing is written to "
        "the card)",
    "Ouvre la liste de tous les sons de votre bibliothèque qui peuvent jouer "
    "la rangée choisie, la même machine d'abord ; un clic en écoute un, "
    "« Utiliser ce son » le met à la rangée  (rien n'est écrit sur la "
    "carte)":
        "Opens the list of all the sounds in your library that can play the "
        "selected row, the same machine first; a click plays one, “Use this "
        "sound” puts it on the row  (nothing is written to the card)",
    "Même graine, même kit : de quoi retrouver un assemblage qui vous "
    "plaisait":
        "Same seed, same kit: a way to get back a combination you liked",
    "Nom du fichier qui sera écrit dans KITS/":
        "Name of the file that will be written to KITS/",
    "Limite la recherche d'échantillons à un dossier de la carte ; vide, "
    "toute la bibliothèque est candidate":
        "Limits the sample search to one folder of the card; when empty, the "
        "whole library is a candidate",

    # -- Outils --------------------------------------------------------------
    "Note de départ de la gamme": "Starting note of the scale",
    "Type de gamme : change les notes proposées et les accords ci-dessous":
        "Type of scale: changes the suggested notes and the chords below",
    "Copie la liste de notes dans le presse-papier, au format que le Deluge "
    "écrit dans ses fichiers":
        "Copies the list of notes to the clipboard, in the format the Deluge "
        "writes in its files",
    "Décale le motif d'un ou plusieurs pas, sans changer ses coups":
        "Shifts the pattern by one or more steps, without changing its hits",
    "Swing d'échantillonneur en pourcentage (58 % léger, 66 % ternaire), ou "
    "jeu derrière / devant le temps. Le même pourcentage se règle dans le "
    "swing du Deluge":
        "Sampler-style swing as a percentage (58% light, 66% triplet), or "
        "playing behind / ahead of the beat. The same percentage can be set "
        "in the Deluge's swing",
    "Swing libre ajouté au groove, de droit à ternaire":
        "Free swing added to the groove, from straight to triplet",
    "Tempo servant à tous les calculs de cette page":
        "Tempo used for all the calculations on this page",
    "Fréquence d'échantillonnage supposée pour le calcul de place":
        "Sample rate assumed for the space calculation",
    "Résolution supposée : 24 bits occupe une fois et demie la place de 16":
        "Assumed bit depth: 24 bits takes one and a half times the space of 16",
    "Une piste stéréo occupe deux fois la place d'une mono":
        "A stereo track takes twice the space of a mono one",
    "Durée totale d'audio dont vous voulez connaître le poids":
        "Total length of audio whose size you want to know",
    "Tapez une tonalité (Am, C, F#m) pour voir ses voisines sur la roue":
        "Type a key (Am, C, F#m) to see its neighbours on the wheel",
    "Montre les échantillons de la carte dans cette tonalité et dans les "
    "tonalités compatibles":
        "Shows the card's samples in this key and in the compatible keys",

    # -- Santé ---------------------------------------------------------------
    "Relit l'index déjà constitué et cherche les anomalies : ne touche pas à "
    "la carte, et prend moins d'une seconde":
        "Reads the existing index again and looks for problems: does not "
        "touch the card, and takes less than a second",
    "Montre d'abord le plan exact des opérations ; rien n'est fait avant "
    "votre accord":
        "Shows the exact plan of operations first; nothing is done without "
        "your consent",
    "Écrit le diagnostic dans une page HTML, à l'endroit que vous "
    "choisirez — hors de la carte":
        "Writes the diagnosis to an HTML page, wherever you choose — off the "
        "card",
    "Lequel des doublons garder : les autres seront proposés à la "
    "suppression":
        "Which of the duplicates to keep: the others will be offered for "
        "deletion",
    "**Écrit sur la carte.** Montre d'abord la liste exacte des fichiers à "
    "supprimer ; seuls les fichiers rigoureusement identiques, vérifiés "
    "octet par octet, sont concernés":
        "**Writes to the card.** Shows the exact list of files to delete "
        "first; only strictly identical files, checked byte by byte, are "
        "affected",
    "Cherche sur la carte des fichiers qui pourraient remplacer les "
    "échantillons manquants — ne modifie rien":
        "Looks on the card for files that could replace the missing samples "
        "— changes nothing",
    "**Écrit sur la carte.** Corrige les presets pour qu'ils pointent vers "
    "les remplaçants trouvés ; une copie .bak est laissée à côté de chaque "
    "fichier modifié":
        "**Writes to the card.** Fixes the presets so they point to the "
        "replacements found; a .bak copy is left next to each modified file",
    "**Déplace des fichiers.** Les échantillons inutilisés vont dans un "
    "dossier _UNUSED de la carte : rien n'est supprimé, tout est "
    "récupérable":
        "**Moves files.** Unused samples go into an _UNUSED folder on the "
        "card: nothing is deleted, everything can be recovered",
    "Compresse la sauvegarde : plus lente à écrire, bien plus petite sur le "
    "disque":
        "Compresses the backup: slower to write, much smaller on the disk",
    "Copie toute la carte dans le dossier de sauvegarde indiqué dans les "
    "réglages":
        "Copies the whole card to the backup folder set in the settings",
    "Montre ce qui a changé entre la sauvegarde choisie et la carte telle "
    "qu'elle est aujourd'hui":
        "Shows what changed between the chosen backup and the card as it is "
        "today",
    "**Écrase des fichiers de la carte** par ceux de la sauvegarde. Le plan "
    "exact est montré avant, et rien ne part sans votre accord":
        "**Overwrites files on the card** with those from the backup. The "
        "exact plan is shown first, and nothing happens without your consent",

    # -- Réglages ------------------------------------------------------------
    "Dossier racine de la carte : celui qui contient SONGS, SYNTHS, KITS et "
    "SAMPLES":
        "Root folder of the card: the one that holds SONGS, SYNTHS, KITS and "
        "SAMPLES",
    "Choisir un dossier dans une fenêtre, plutôt que de taper son chemin":
        "Choose a folder in a window, rather than typing its path",
    "Adopte ce chemin et relit la carte":
        "Uses this path and reads the card again",
    "Cartes utilisées récemment": "Recently used cards",
    "Cherche une carte Deluge sur les lecteurs branchés : est reconnu tout "
    "dossier qui contient au moins deux dossiers du Deluge":
        "Looks for a Deluge card on the connected drives: any folder holding "
        "at least two Deluge folders is recognised",
    "Où l'application joue ses aperçus audio":
        "Where the application plays its audio previews",
    "Volume des aperçus, sans effet sur le Deluge":
        "Volume of the previews, with no effect on the Deluge",
    "Un simple clic dans la liste joue le son, sans avoir à viser le bouton "
    "Écouter":
        "A single click in the list plays the sound, without having to aim "
        "for the Listen button",
    "Calcule une empreinte de chaque fichier : l'analyse est plus lente, "
    "mais les doublons sont détectés par leur contenu et non par leur nom":
        "Computes a fingerprint of each file: the scan is slower, but "
        "duplicates are detected by their content rather than their name",
    "Mesure tempo, tonalité et niveaux de chaque échantillon : beaucoup plus "
    "lent, mais c'est ce qui alimente la recherche par ressemblance":
        "Measures the tempo, key and levels of each sample: much slower, but "
        "it is what feeds the similarity search",
    "À chaque démarrage, relit seulement les fichiers de la carte modifiés "
    "depuis la dernière analyse, en arrière-plan — la carte n'est que lue":
        "At each start, reads again only the card files changed since the "
        "last scan, in the background — the card is only read",
    "Vide l'index de l'application. **La carte n'est pas touchée** ; il "
    "faudra relancer une analyse":
        "Empties the application's index. **The card is not touched**; you "
        "will need to run a scan again",
    "Relit chaque fichier de la carte, même ceux qui n'ont pas changé, et "
    "refait empreintes et mesures. La carte n'est que lue ; [Analyser la "
    "carte] suffit d'ordinaire":
        "Reads every file of the card again, even unchanged ones, and redoes "
        "fingerprints and measurements. The card is only read; [Scan card] "
        "is usually enough",
    "Le nom d'une étiquette à poser sur ce son — « sombre », « à garder », "
    "« live »… Entrée l'ajoute ; elle reste sur l'ordinateur, pas sur la "
    "carte":
        "The name of a tag to put on this sound — “dark”, “keeper”, "
        "“live”… Enter adds it; it stays on the computer, not on the card",
    "Pose l'étiquette écrite à côté sur le son choisi":
        "Puts the tag typed next to it on the chosen sound",
    "**Écrase des fichiers.** Remet les originaux d'un traitement précédent, "
    "gardés dans _BACKUP ; la version actuelle y est mise de côté avant":
        "**Overwrites files.** Puts back the originals of an earlier "
        "treatment, kept in _BACKUP; the current version is set aside there "
        "first",
    "Ne montre que les sons qui portent une étiquette ; il apparaît dès que "
    "vous en avez posé une":
        "Shows only the sounds that carry a tag; it appears as soon as you "
        "have put one",
    "Garde-fou : aucune écriture sur la carte sans une question préalable":
        "Safeguard: nothing is written to the card without asking first",
    "Garde-fou : chaque XML réécrit laisse une copie .bak datée à côté de lui":
        "Safeguard: each rewritten XML leaves a dated .bak copy next to it",
    "Où les sauvegardes complètes de la carte sont écrites ; vide, elles "
    "vont dans le dossier de configuration de l'application":
        "Where the full backups of the card are written; when empty, they go "
        "into the application's configuration folder",
    "Ouvre le dossier de configuration de l'application (réglages, index, "
    "journal)":
        "Opens the application's configuration folder (settings, index, log)",
    "Ouvre les ports dès que la machine apparaît, sans rien demander":
        "Opens the ports as soon as the machine appears, without asking",
    "Les presets sonneront sur le Deluge : l'instrument sélectionné sur lui "
    "prend leurs filtres, enveloppes et effets, mais garde ses propres "
    "oscillateurs":
        "Presets will sound on the Deluge: the instrument selected on it takes "
        "their filters, envelopes and effects, but keeps its own oscillators",
    "Port par lequel l'application parle au Deluge":
        "Port through which the application talks to the Deluge",
    "Port par lequel elle l'écoute ; facultatif":
        "Port through which it listens to it; optional",
    "Canal que le Deluge écoute en mode MIDI Follow : il doit être réglé sur "
    "la machine aussi (MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel A)":
        "Channel the Deluge listens to in MIDI Follow mode: it must be set on "
        "the machine too (MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel A)",
    "Quand la machine joue, son horloge donne le tempo des outils : écoutes, "
    "fichiers MIDI et morceaux de la boîte à outils":
        "When the machine plays, its clock sets the tempo of the tools: "
        "playback, MIDI files and songs from the toolbox",
    "Ouvre une fenêtre à garder à côté : l'écran du Deluge recopié, son "
    "tempo, les notes de ses pistes MIDI et les réglages du son sélectionné — "
    "rien n'est écrit sur la machine":
        "Opens a window to keep alongside: the Deluge's mirrored screen, its "
        "tempo, the notes of its MIDI tracks and the settings of the selected "
        "sound — nothing is written to the machine",
    "Ouvre les ports du Deluge : notes et contrôleurs par le premier, SysEx "
    "par le troisième ; la machine dit alors sa version":
        "Opens the Deluge's ports: notes and controllers through the first, "
        "SysEx through the third; the machine then reports its version",
    "Envoie une note au Deluge pour vérifier le câble":
        "Sends a note to the Deluge to check the cable",
    "Relâche toutes les notes, sur tous les canaux : le bouton de secours si "
    "un son reste coincé":
        "Releases all notes, on all channels: the emergency button if a "
        "sound gets stuck",

    # -- Tableau de bord -----------------------------------------------------
    "Ouvre le diagnostic complet de la carte":
        "Opens the card's full diagnosis",
    "Fait la chose proposée ci-contre, ou vous mène directement à l'endroit "
    "où elle se fait":
        "Does the suggested task, or takes you straight to where it is done",
    "Relit la carte et met l'index à jour  (Ctrl+R)":
        "Reads the card again and updates the index  (Ctrl+R)",
    "Interrompt l'analyse ; ce qui a déjà été lu est conservé":
        "Stops the scan; what has already been read is kept",
    "Échange tout de suite avec le Deluge branché : ce qu'il a enregistré "
    "descend, ce que l'application a créé ou reçu du PC monte  (Ctrl+Maj+D)":
        "Exchanges with the connected Deluge right now: what it saved comes "
        "down, what the application created or received from the PC goes up  "
        "(Ctrl+Shift+D)",
    "**Écrit sur la carte.** Choisir des fichiers du PC à envoyer au Deluge "
    "; le plan est montré avant toute copie. Un dossier ou un pack se glisse "
    "sur la fenêtre  (Ctrl+I)":
        "**Writes to the card.** Choose files on the PC to send to the "
        "Deluge; the plan is shown before anything is copied. A folder or a "
        "pack can be dropped on the window  (Ctrl+I)",
    "Ouvre les réglages de la carte du Deluge : copie de travail, "
    "synchronisation et sauvegarde":
        "Opens the Deluge card settings: working copy, sync and backup",
    "**Écrit dans votre sauvegarde.** Y ajoute ce qui lui manque et remplace "
    "ce qui a changé, l'ancienne version gardée à côté ; rien n'y est "
    "supprimé. Le plan est montré d'abord":
        "**Writes to your backup.** Adds what it is missing and replaces what "
        "changed, keeping the old version alongside; nothing in it is "
        "deleted. The plan is shown first",
    "(%s sans nom)": "(unnamed %s)",
    "Ouvre dans l'atelier un morceau de la carte — les derniers reçus du "
    "Deluge en tête : ses pistes, ses clips, son tempo et sa gamme deviennent "
    "ceux du projet, sa progression est lue dans ses notes. Rien n'est modifié":
        "Opens a song from the card in the studio — the latest received from "
        "the Deluge first: its tracks, its clips, its tempo and its scale "
        "become the project's, its progression is read from its notes. "
        "Nothing is changed",
    "Tonique du morceau : accords, basse et mélodie restent dans sa gamme":
        "Root of the song: chords, bass and melody stay in its scale",
    "Gamme du morceau ; le morceau écrit la donne au mode gamme du Deluge":
        "Scale of the song; the written song gives it to the Deluge's scale "
        "mode",
    "Tempo du morceau ; choisir un genre le place au milieu de sa plage":
        "Tempo of the song; choosing a genre puts it in the middle of its "
        "range",
    "Ambiance de la progression d'accords — mélancolique, house, jazz… ; par "
    "défaut, celle du genre":
        "Mood of the chord progression — melancholic, house, jazz…; by "
        "default, the genre's",
    "Triades, septièmes, neuvièmes ou suspendus ; par défaut, ce que "
    "l'ambiance appelle":
        "Triads, sevenths, ninths or suspended chords; by default, what the "
        "mood calls for",
    "Même graine et mêmes réglages, même morceau : notez-la pour retrouver "
    "une composition":
        "Same seed and same settings, same song: note it down to find a "
        "composition again",
    "Nouvelle graine au hasard": "New random seed",
    "Nature de la piste à ajouter : un kit, un synthé du Deluge, une piste "
    "MIDI vers un appareil extérieur, ou une piste CV vers un modulaire":
        "Kind of track to add: a kit, a Deluge synth, a MIDI track to an "
        "external device, or a CV track to a modular",
    "Ce que jouera la piste ajoutée": "What the added track will play",
    "Retire la piste choisie du projet, et ses cases de toutes les sections":
        "Removes the chosen track from the project, and its cells from every "
        "section",
    "Joue le son de la piste — sur le Deluge si l'écoute y est réglée, sinon "
    "en rendu approché ; une batterie joue son premier clip":
        "Plays the track's sound — on the Deluge if listening is set to it, "
        "otherwise as an approximate render; drums play their first clip",
    "Un autre son du même style pour un synthé, ou un autre kit bâti dans "
    "votre bibliothèque":
        "Another sound in the same style for a synth, or another kit built "
        "from your library",
    "Prend pour la piste un preset ou un kit de la carte, choisi dans l'index":
        "Takes a preset or a kit from the card for the track, chosen in the "
        "index",
    "Canal MIDI (1 à 16) ou sortie CV (1 ou 2) de la piste":
        "MIDI channel (1 to 16) or CV output (1 or 2) of the track",
    "Huit variantes du son, toutes dans le style : un seul aspect tiré à "
    "nouveau (filtre, enveloppes, espace…) ou un curseur poussé (plus "
    "brillant, plus sale…), le reste du son restant le même. Un son retouché "
    "à la main garde ses retouches":
        "Eight variations of the sound, all in the style: a single facet "
        "drawn again (filter, envelopes, space…) or a slider pushed "
        "(brighter, dirtier…), the rest of the sound staying the same. A "
        "sound edited by hand keeps its edits",
    "La piste prend le son de la variante choisie":
        "The track takes the sound of the chosen variation",
    "Joue le clip choisi sur l'ordinateur, avec le son de sa piste ; une "
    "barre blanche suit la lecture dans la grille  (Espace)":
        "Plays the chosen clip on the computer, with its track's sound; a "
        "white bar follows playback in the grid  (Space)",
    "Les morceaux de l'atelier gardés sur l'ordinateur : chaque morceau "
    "remplacé ou écrit y est rangé tel quel — sons, clips, sections. En "
    "rouvrir un le remet dans l'atelier ; la carte n'est pas touchée":
        "The studio's songs kept on the computer: every song you replace or "
        "write is put away there as it is — sounds, clips, sections. "
        "Reopening one puts it back in the studio; the card is not touched",
    "Le niveau de la piste dans le morceau, au cran de la machine (0 à 50) "
    ": celui du son pour un synthé, celui du kit pour une batterie. Il "
    "s'entend dès l'écoute suivante, s'écrit avec le morceau, et reste "
    "celui de la piste quand elle change de son":
        "The track's level in the song, in the machine's steps (0 to 50): "
        "the sound's for a synth, the kit's for drums. You hear it at the "
        "next listen, it is written with the song, and it stays the "
        "track's when its sound changes",
    "Joue le son de la rangée choisie, tel que le kit le joue : son "
    "échantillon, ses réglages, le volume du kit":
        "Plays the sound of the chosen row as the kit plays it: its sample, "
        "its settings, the kit's volume",
    "L'écoute tourne en boucle jusqu'à « Arrêter » (Espace) : le clip ou la "
    "section repart à son début, en mesure, sa réverbération enchaînée — et "
    "ce que vous dessinez pendant qu'elle tourne s'entend sans la relancer. "
    "Éteint, il joue une fois":
        "Listening loops until “Stop” (Space): the clip or the section "
        "starts again from its beginning, in time, its reverb carried "
        "over — and what you draw while it turns is heard without "
        "restarting it. Off, it plays once",
    "Un clip sans note, de la longueur choisie à côté, à dessiner dans la "
    "grille":
        "A clip with no notes, of the length chosen alongside, to draw in "
        "the grid",
    "Une copie du clip choisi, ajoutée à la piste : retouchez-la sans "
    "toucher à l'original. La copie d'un clip venu du Deluge se dessine, "
    "elle":
        "A copy of the chosen clip, added to the track: edit it without "
        "touching the original. The copy of a clip that came from the "
        "Deluge can be drawn",
    "Rend le clip deux fois plus long en répétant son contenu, jusqu'à "
    "seize mesures : de quoi varier la seconde moitié":
        "Makes the clip twice as long by repeating its content, up to "
        "sixteen bars: room to vary the second half",
    "Descend toutes les notes du clip d'une octave — une basse composée "
    "trop haut":
        "Moves every note of the clip down an octave — a bass line composed "
        "too high",
    "Monte toutes les notes du clip d'une octave":
        "Moves every note of the clip up an octave",
    "Ajoute juste après la section choisie sa copie — même durée, mêmes "
    "clips, nom numéroté —, à faire varier":
        "Adds a copy of the chosen section right after it — same length, "
        "same clips, numbered name — for you to vary",
    "Joue le clip en boucle sur le Deluge, dans le clip que suit MIDI Follow "
    ": machine en lecture, calé sur sa mesure ; en enregistrement (REC), il "
    "s'y inscrit. Recliquez pour arrêter":
        "Loops the clip on the Deluge, in the clip MIDI Follow is following: "
        "machine playing, locked to its bar; recording (REC), it is written "
        "into it. Click again to stop",
    "Une variation du clip, ajoutée à la piste : rythme, notes, plus ou moins "
    "de notes, réponse, octave, fin de phrase, vivante — pour une batterie, "
    "ornements, remplissage, cassure, montée, roulement FILL…":
        "A variation of the clip, added to the track: rhythm, notes, more or "
        "fewer notes, answer, octave, end of phrase, alive — for drums, "
        "ornaments, fill, breakdown, build-up, FILL roll…",
    "Ce que fait un clic gauche dans la grille : poser ou retirer des notes, "
    "ou poser sur la note touchée une condition de la machine — une "
    "probabilité, « 1 sur 2 », le remplissage du bouton FILL. Un second clic "
    "la rend à « Toujours »  (rien n'est écrit sur la carte)":
        "What a left click does in the grid: place or remove notes, or set "
        "one of the machine's conditions on the note you touch — a "
        "probability, “1 of 2”, the FILL button's fill. A second click "
        "returns it to “Always”  (nothing is written to the card)",
    "Un clip neuf pour la piste, sur la progression du morceau":
        "A new clip for the track, on the song's progression",
    "Longueur du prochain clip, neuf ou vide":
        "Length of the next clip, new or empty",
    "Retire le clip de la piste ; les sections qui le jouaient se taisent "
    "pour elle  (rien n'est écrit sur la carte)":
        "Removes the clip from the track; the sections that played it fall "
        "silent for it  (nothing is written to the card)",
    "Nom de la section ; ses clips le portent sur le Deluge":
        "Name of the section; its clips carry it on the Deluge",
    "Durée de la section, en mesures : ses clips y bouclent":
        "Length of the section, in bars: its clips loop in it",
    "Joue le début de la section (huit mesures au plus), les pistes "
    "muettes en moins ; une barre blanche traverse sa colonne  (Espace)":
        "Plays the start of the section (eight bars at most), without the "
        "muted tracks; a white bar crosses its column  (Space)",
    "Ajoute une section après celle choisie, avec les mêmes clips":
        "Adds a section after the chosen one, with the same clips",
    "Retire la section choisie du morceau":
        "Removes the chosen section from the song",
    "Avance la section d'un cran dans le morceau":
        "Moves the section one step later in the song",
    "Recule la section d'un cran dans le morceau":
        "Moves the section one step earlier in the song",
    "Remplace les sections par la structure du genre — intro, montée, thème, "
    "cassure… —, avec les variations qu'elle appelle ; un morceau d'origine "
    "garde ses propres sections":
        "Replaces the sections with the genre's structure — intro, build-up, "
        "theme, breakdown… —, with the variations it calls for; a song you "
        "started from keeps its own sections",
    "Ouvre l'éditeur du son courant : oscillateurs, filtres, enveloppes, LFO, "
    "effets et modulations, chaque réglage au cran de la machine et en clair. "
    "Le son retouché rejoint l'historique  (rien n'est écrit sur la carte)":
        "Opens the editor of the current sound: oscillators, filters, "
        "envelopes, LFOs, effects and modulation, each setting at the "
        "machine's step and in plain terms. The edited sound joins the "
        "history  (nothing is written to the card)",
    "Ouvre l'éditeur du son de la piste : chaque réglage au cran de la "
    "machine, et ce qu'il vaut sur le Deluge (1,8 s, 237 Hz…). « Garder ce "
    "son » le donne à la piste  (rien n'est écrit sur la carte)":
        "Opens the editor of the track's sound: each setting at the machine's "
        "step, and what it is worth on the Deluge (1.8 s, 237 Hz…). “Keep "
        "this sound” gives it to the track  (nothing is written to the card)",
    "Donne ce son au morceau de l'atelier, à la piste de sa catégorie "
    "— une basse à la basse, une nappe aux accords —, ou le garde pour "
    "le prochain morceau. Rien n'est écrit sur la carte":
        "Gives this sound to the studio's song, on the track of its "
        "category — a bass to the bass, a pad to the chords —, or keeps it "
        "for the next song. Nothing is written to the card",
    "Fait de ce kit la batterie du morceau de l'atelier, ou du "
    "prochain : il y joue les clips de batterie, et s'écrit avec le "
    "morceau. Rien n'est écrit sur la carte":
        "Makes this kit the drums of the studio's song, or of the next "
        "one: it plays the drum clips there, and is written with the song. "
        "Nothing is written to the card",
    "Ouvre le morceau choisi dans l'atelier : ses pistes, ses clips et "
    "ses sections deviennent ceux du projet, et l'atelier le complète "
    "sans le réécrire. Rien n'est modifié":
        "Opens the chosen song in the studio: its tracks, clips and "
        "sections become the project's, and the studio completes it "
        "without rewriting it. Nothing is changed",
    "Calcule le morceau entier sur l'ordinateur, sur son arrangement et "
    "avec les sons de chaque clip, et le joue pendant que la suite se "
    "calcule. Rien n'est écrit":
        "Computes the whole song on the computer, along its arrangement and "
        "with each clip's sounds, and plays it while the rest is being "
        "computed. Nothing is written",
    "Calcule le clip choisi comme la machine le joue, sur toute sa boucle, "
    "puis le joue. Un double-clic sur un clip fait de même":
        "Computes the chosen clip the way the machine plays it, over its "
        "whole loop, then plays it. Double-clicking a clip does the same",
    "Arrête l'écoute, et le calcul s'il tourne encore":
        "Stops the playback, and the computation if it is still running",
    "Le son rejoint le morceau de l'atelier, à la piste de son rôle — "
    "la basse pour une basse, les accords pour une nappe —, ou le "
    "prochain morceau s'il n'y en a pas : vous l'entendez en "
    "situation, et ses variantes restent dans le style. Rien n'est "
    "écrit sur la carte":
        "The sound joins the studio's song, on the track of its role — the "
        "bass for a bass, the chords for a pad —, or the next song if "
        "there is none: you hear it in context, and its variants stay in "
        "the style. Nothing is written to the card",
    "Le kit devient la batterie du morceau de l'atelier, ou du "
    "prochain : vous l'entendez jouer les clips du morceau. Rien n'est "
    "écrit sur la carte":
        "The kit becomes the drums of the studio's song, or of the next "
        "one: you hear it play the song's clips. Nothing is written to the "
        "card",
    "Joue chaque rangée du kit construit, l'une après l'autre — rien "
    "n'est écrit":
        "Plays each row of the built kit, one after the other — nothing is "
        "written",
    "Fabrique un morceau neuf dans le style choisi : une piste par "
    "partie cochée, un premier clip chacune, et la structure du genre "
    "avec les variations qu'elle appelle. Un morceau en cours est "
    "remplacé, après une question  (rien n'est encore écrit sur la "
    "carte)":
        "Makes a new song in the chosen style: one track per ticked part, "
        "a first clip for each, and the genre's structure with the "
        "variations it calls for. A song in progress is replaced, after a "
        "question  (nothing is written to the card yet)",
    "Ouvre dans l'atelier un morceau de la carte : ses pistes, ses "
    "clips et ses sections deviennent ceux du projet. Rien n'est "
    "modifié":
        "Opens a song from the card in the studio: its tracks, clips and "
        "sections become the project's. Nothing is changed",
    "Mène à la première étape : choisir un style, puis composer":
        "Leads to the first step: choose a style, then compose",
    "Passe à l'étape suivante du morceau ; toutes restent ouvertes, "
    "dans l'ordre que vous voulez":
        "Moves on to the song's next step; all of them stay open, in the "
        "order you like",
    "Joue les accords du morceau, tenus, sur un son de nappe du style":
        "Plays the song's chords, held, on a pad sound of the style",
    "Tire une autre suite d'accords dans la même ambiance ; elle "
    "servira à la prochaine composition":
        "Draws another chord sequence in the same mood; it will be used "
        "for the next composition",
    "Remplace l'accord choisi dans la liste par un autre de même "
    "fonction (tonique, sous-dominante, dominante) — le reste de la "
    "suite ne bouge pas":
        "Replaces the chord chosen in the list with another of the same "
        "function (tonic, subdominant, dominant) — the rest of the "
        "sequence stays",
    "Remplace le son de la rangée choisie par un autre du même rôle — "
    "de la même machine d'abord, puis d'une voisine — sans toucher au "
    "reste du kit  (rien n'est écrit sur la carte)":
        "Replaces the sound of the chosen row with another of the same "
        "role — from the same machine first, then a neighbouring one — "
        "without touching the rest of the kit  (nothing is written to the "
        "card)",
    "Écrit le clip choisi dans un fichier .mid, à l'endroit que vous "
    "choisirez — hors de la carte ; une batterie part sur le canal 10":
        "Writes the chosen clip to a .mid file, wherever you choose — off "
        "the card; drums go on channel 10",
    "Pose le groove sur le clip de batterie choisi, toujours depuis le "
    "motif droit : un second clic remplace le premier groove au lieu "
    "de s'y ajouter":
        "Applies the groove to the chosen drum clip, always from the "
        "straight pattern: a second click replaces the first groove "
        "instead of adding to it",
    "Nombre de coups à répartir dans la rangée":
        "Number of hits to spread across the row",
    "Longueur du motif euclidien, en pas : 16 pas = une mesure en "
    "double-croches ; il se répète sur tout le clip":
        "Length of the Euclidean pattern, in steps: 16 steps = one bar of "
        "sixteenths; it repeats over the whole clip",
    "Ajoute au clip de batterie une rangée dont les coups sont "
    "répartis au mieux — sur la carte, elle reçoit une percussion de "
    "votre bibliothèque":
        "Adds to the drum clip a row whose hits are spread as evenly as "
        "possible — on the card, it gets a percussion sound from your "
        "library",
    "Façon de poser les accords ou la basse dans la mesure — tenus, en "
    "blanches, sur les contretemps, en stabs ; fondamentale, croches, "
    "roulante… Choisir une façon fait un clip neuf, joué ainsi":
        "How the chords or the bass sit in the bar — held, in half notes, "
        "on the offbeats, as stabs; root, eighths, rolling… Choosing one "
        "makes a new clip, played that way",
    "Nom du morceau dans SONGS : il est assaini pour la carte, et "
    "numéroté s'il est déjà pris":
        "Name of the song in SONGS: it is cleaned up for the card, and "
        "numbered if already taken",
    "Ouvre la page Morceaux sur le morceau qui vient d'être écrit":
        "Opens the Songs page on the song just written",
    "Ouvre une fenêtre à garder à côté : l'écran du Deluge recopié, "
    "son tempo, le son sélectionné — rien n'est écrit sur la machine":
        "Opens a window to keep alongside: the Deluge's screen mirrored, "
        "its tempo, the selected sound — nothing is written to the machine",
    "Échange tout de suite avec le Deluge branché : ce qu'il a "
    "enregistré descend, le morceau écrit ici monte  (Ctrl+Maj+D)":
        "Exchanges with the plugged-in Deluge right away: what it saved "
        "comes down, the song written here goes up  (Ctrl+Shift+D)",
    "Écrit le morceau entier dans un fichier .mid, à l'endroit que "
    "vous choisirez — hors de la carte : une piste par piste, la "
    "batterie en piste 10, le nom des sections en repères":
        "Writes the whole song to a .mid file, wherever you choose — off "
        "the card: one track per track, the drums on track 10, the section "
        "names as markers",
    "Chaque page ne montre que l'essentiel : de quoi créer sans se perdre":
        "Each page shows only the essentials: enough to create without "
        "getting lost",
    "Chaque page montre tous ses réglages et toutes ses commandes : "
    "graines, moteurs, exports, retouches de fichiers":
        "Each page shows all its settings and all its commands: seeds, "
        "engines, exports, file edits",
    "Ouvre le générateur : un preset de synthé ou un kit, par genre ou "
    "au hasard, à écouter puis enregistrer sur la carte":
        "Opens the generator: a synth preset or a kit, by genre or at "
        "random, to listen to and then save on the card",
    "Choisit un morceau de la carte — les derniers reçus du Deluge en "
    "tête — et l'ouvre dans l'atelier pour le compléter. Rien n'est "
    "modifié":
        "Picks a song from the card — the latest received from the Deluge "
        "first — and opens it in the studio to complete it. Nothing is "
        "changed",
    "Ouvre la bibliothèque : échantillons, presets, kits et morceaux "
    "de la carte, à écouter et ranger":
        "Opens the library: the card's samples, presets, kits and songs, "
        "to listen to and organise",
    # La page DAW.
    "**Écrit sur la carte.** Crée dans SONGS un morceau neuf : une piste par "
    "piste retenue, un clip par section où elle joue. ":
        "**Writes to the card.** Creates a new song in SONGS: one track per "
        "track kept, one clip per section where it plays. ",
    "**Écrit sur la carte.** Une copie du morceau où chaque piste écoute son "
    "canal ; le plan est montré avant, l'original n'est pas touché":
        "**Writes to the card.** A copy of the song where each track listens "
        "to its channel; the plan is shown first, the original is not "
        "touched",
    "Calcule sur l'ordinateur une piste audio par synthé et par kit, avec "
    "l'écoute fidèle au Deluge, toutes calées au début du morceau — "
    "plusieurs minutes pour un long morceau":
        "Computes on the computer one audio track per synth and per kit, "
        "with the listening that is faithful to the Deluge, all aligned to "
        "the start of the song — several minutes for a long song",
    "Copie dans le dossier les pistes que le Deluge a exportées lui-même "
    "(Export Tracks), le rendu le plus fidèle ; grisé s'il n'y en a pas pour "
    "ce morceau":
        "Copies into the folder the tracks the Deluge exported itself "
        "(Export Tracks), the most faithful rendering; greyed out if there "
        "are none for this song",
    "Demande un dossier du PC, puis y écrit un dossier **neuf** pour le DAW, "
    "avec un lisez-moi ; le morceau et la carte ne changent pas":
        "Asks for a folder on the PC, then writes a **new** folder for the "
        "DAW in it, with a readme; the song and the card do not change",
    "Le DAW dont les réglages s'affichent pas à pas ci-dessous":
        "The DAW whose settings are shown step by step below",
    "Le style des sons générés pour les pistes devenues synthés et kits":
        "The style of the sounds generated for the tracks that become synths "
        "and kits",
    "Les sections du nouveau morceau suivent l'arrangement du projet (coupé "
    "à ses repères) ou ses scènes ; grisé si le projet n'a que l'un des "
    "deux":
        "The new song's sections follow the project's arrangement (cut at "
        "its markers) or its scenes; greyed out if the project has only one "
        "of the two",
    "Lit un fichier MIDI, un set Ableton Live, un DAWproject ou un projet "
    "Reaper, et propose ce que devient chaque piste — rien n'est encore "
    "écrit":
        "Reads a MIDI file, an Ableton Live set, a DAWproject or a Reaper "
        "project, and suggests what each track becomes — nothing is written "
        "yet",
    "Ouvre dans l'explorateur Windows le dernier dossier exporté pour le "
    "DAW, ou celui du projet ouvert — rien n'est modifié":
        "Opens in Windows Explorer the last folder exported for the DAW, or "
        "the open project's — nothing is changed",
    "Un fichier .mid : tempo, repères de section, une piste par piste du "
    "morceau, la batterie sur le canal 10. Tous les DAW l'ouvrent":
        "A .mid file: tempo, section markers, one track per track of the "
        "song, the drums on channel 10. Every DAW opens it",
    "Un set Ableton Live : une piste MIDI par piste du morceau, une scène par "
    "section, l'arrangement entier, les repères, le tempo, et les pistes "
    "audio. Bâti avec les fichiers du Live installé sur ce PC ; grisé s'il "
    "n'est pas trouvé":
        "An Ableton Live set: one MIDI track per track of the song, one scene "
        "per section, the whole arrangement, the markers, the tempo, and the "
        "audio tracks. Built from the files of the Live installed on this PC; "
        "greyed out if it is not found",
    "Un projet .dawproject : pistes, clips en boucles, arrangement, scènes, "
    "repères, et les pistes audio. Bitwig Studio l'ouvre, Studio One et "
    "Cubase l'importent":
        "A .dawproject project: tracks, looping clips, arrangement, scenes, "
        "markers, and the audio tracks. Bitwig Studio opens it, Studio One "
        "and Cubase import it",
    "Un projet Reaper .rpp : pistes, objets MIDI en boucles, repères, et les "
    "pistes audio":
        "A Reaper .rpp project: tracks, looping MIDI items, markers, and the "
        "audio tracks",
    "Une longue section de l'arrangement est coupée en tranches de cette "
    "taille, pour des clips à la mesure de la machine ; le déroulé ne "
    "change pas":
        "A long section of the arrangement is cut into slices of this size, "
        "for clips that suit the machine; the running order does not change",
    "Une piste qui écoute déjà un canal le garde ; décochée, chacune reçoit "
    "un canal libre":
        "A track that already listens to a channel keeps it; unticked, each "
        "one gets a free channel",

    # -- le hub MIDI --------------------------------------------------------- #
    "Met le hub en marche ou à l'arrêt. À l'arrêt, rien ne passe et ses "
    "ports sont rendus aux autres logiciels ; les branchements restent en "
    "place":
        "Starts or stops the hub. Stopped, nothing goes through and its "
        "ports are given back to the other programs; the patches stay in "
        "place",
    "Relâche tout ce que le hub tient — notes, pédale, molette — puis "
    "demande le silence à chaque sortie ouverte, sur les seize canaux : le "
    "bouton de secours si un son reste coincé":
        "Releases everything the hub holds — notes, pedal, bend — then asks "
        "each open output for silence, on all sixteen channels: the "
        "emergency button if a sound gets stuck",
    "Branche ce clavier sur le Deluge : ce que vous jouez part vers "
    "l'instrument du clip où vous êtes sur la machine (MIDI Follow A). Rien "
    "n'est écrit sur la carte":
        "Patches this keyboard to the Deluge: what you play goes to the "
        "instrument of the clip you are in on the machine (MIDI Follow A). "
        "Nothing is written to the card",
    "Ouvre les ports du Deluge, comme la pastille de la barre du haut : la "
    "machine dit sa version, et le hub peut la brancher":
        "Opens the Deluge's ports, like the chip in the top bar: the "
        "machine gives its version, and the hub can patch it",
    "Décoché, le branchement garde sa place dans la grille mais ne laisse "
    "plus rien passer ; ses ports sont rendus s'ils ne servent à rien "
    "d'autre":
        "Unticked, the patch keeps its place in the grid but lets nothing "
        "through; its ports are given back if nothing else uses them",
    "Où arrive ce qui passe. Sur le Deluge : l'instrument du clip où vous "
    "êtes (MIDI Follow A), ou une piste précise (Channel Track, firmware "
    "1.3) — le canal est lu sur la carte de la machine. Ailleurs : le canal "
    "d'origine, ou un canal imposé":
        "Where what goes through arrives. On the Deluge: the instrument of "
        "the clip you are in (MIDI Follow A), or a given track (Channel "
        "Track, firmware 1.3) — the channel is read from the machine's "
        "card. Elsewhere: the original channel, or a forced one",
    "Transpose ce qui passe d'une octave vers le grave ; une note qui "
    "sortirait du clavier MIDI n'est pas jouée":
        "Transposes what goes through one octave down; a note that would "
        "fall off the MIDI keyboard is not played",
    "Transpose ce qui passe d'une octave vers l'aigu ; une note qui "
    "sortirait du clavier MIDI n'est pas jouée":
        "Transposes what goes through one octave up; a note that would fall "
        "off the MIDI keyboard is not played",
    "La transposition au demi-ton près, de −60 à +60 ; une note tenue est "
    "relâchée avant de changer de hauteur":
        "The transposition by semitones, from −60 to +60; a held note is "
        "released before its pitch changes",
    "N'écouter qu'un canal de la source : pour une surface dont les pads et "
    "les touches sortent sur des canaux différents":
        "Listen to one channel of the source only: for a surface whose pads "
        "and keys come out on different channels",
    "La note la plus grave qui passe, de 0 à 127 : de quoi partager un "
    "clavier entre deux destinations":
        "The lowest note let through, from 0 to 127: a way to split one "
        "keyboard between two destinations",
    "La note la plus aiguë qui passe, de 0 à 127":
        "The highest note let through, from 0 to 127",
    "Les touches enfoncées et relâchées, avec leur force":
        "The keys pressed and released, with their velocity",
    "La molette de hauteur et la pression, par canal et par touche":
        "The pitch bend wheel and the pressure, per channel and per key",
    "Les boutons, les curseurs, la pédale et la molette de modulation "
    "(contrôleurs continus)":
        "The knobs, the faders, the pedal and the modulation wheel "
        "(continuous controllers)",
    "Les changements de programme : fermés d'office, parce qu'ils changent "
    "de son sur beaucoup d'appareils":
        "Program changes: closed by default, because they change the sound "
        "on many devices",
    "L'horloge, le départ, l'arrêt et la position : à n'ouvrir que vers "
    "l'appareil qui doit suivre le tempo de la source":
        "The clock, start, stop and position: open only towards the device "
        "that must follow the source's tempo",
    "Tournez ensuite un bouton de la surface : il s'ajoute à la table, où "
    "vous choisissez le réglage du Deluge qu'il pilote":
        "Then turn a knob of the surface: it is added to the table, where "
        "you choose the Deluge setting it drives",
    "Retire de la table le bouton sélectionné : il repasse sous son propre "
    "numéro":
        "Removes the selected knob from the table: it goes through under "
        "its own number again",
    "Rend la source coupée pour emballement. Défaites d'abord la boucle : "
    "un appareil ou un port qui renvoie ce qu'il reçoit":
        "Gives back the source cut for running away. Undo the loop first: a "
        "device or a port that sends back what it receives",
    "Retire ce branchement ; les notes qu'il tenait sont relâchées. Rien "
    "n'est écrit sur la carte":
        "Removes this patch; the notes it held are released. Nothing is "
        "written to the card",
    "Efface les lignes du moniteur ; le hub, lui, continue de relayer":
        "Clears the monitor's lines; the hub itself keeps relaying",
    # L'atelier en studio : les commandes neuves, celles qui ont changé.
    "Joue la section choisie dans la grille du morceau — huit mesures au "
    "plus, les pistes muettes en moins —, en boucle si « En boucle » est "
    "allumé ; sans morceau, les accords du style. Espace fait de même, sauf "
    "à l'étape Développer, où il joue le clip ou le son affiché ; rien n'est "
    "écrit":
        "Plays the section chosen in the song grid — eight bars at most, "
        "without the muted tracks —, looping if “Loop” is on; without a "
        "song, the chords of the style. Space does the same, except at the "
        "Develop step, where it plays the clip or the sound on show; nothing "
        "is written",
    "Ouvre dans l'atelier le morceau choisi dans la liste : ses pistes, ses "
    "clips, ses sons et ses sections deviennent ceux du projet ; un "
    "double-clic sur son nom fait de même. Rien n'est modifié sur la carte":
        "Opens the song chosen in the list in the studio: its tracks, its "
        "clips, its sounds and its sections become the project's; a "
        "double-click on its name does the same. Nothing is changed on the "
        "card",
    "Le volet des notes de la piste choisie : ses clips, le rouleau ou la "
    "grille de batterie, les variations":
        "The notes pane of the chosen track: its clips, the piano roll or "
        "the drum grid, the variations",
    "Le volet du son de la piste choisie : l'écouter, en changer, le "
    "nuancer, régler son volume":
        "The sound pane of the chosen track: play it, change it, refine it, "
        "set its volume",
    "L'écoute tourne en boucle jusqu'à « Arrêter » (Espace) : la section "
    "repart à son début, en mesure. Éteint, elle joue une fois — le même "
    "réglage que dans la barre du morceau":
        "Listening loops until “Stop” (Space): the section starts again from "
        "its beginning, in time. Off, it plays once — the same setting as in "
        "the song bar",
    "Écoute le clip avec les autres pistes : celles de la première section "
    "où il joue — ou, s'il ne joue nulle part, de la section choisie dans la "
    "grille du morceau. Éteint, le clip joue seul":
        "Plays the clip with the other tracks: those of the first section "
        "where it plays — or, if it plays nowhere, of the section chosen in "
        "the song grid. Off, the clip plays alone",
    "**Écrit sur la carte.** Écrit le morceau dans SONGS, toujours dans un "
    "fichier nouveau. Un morceau composé ici s'écrit en entier : sections, "
    "clips, répétitions, arrangement. Un morceau ouvert depuis la carte "
    "s'écrit de la façon la plus fidèle qui dise tout ce que vous y avez "
    "fait — copie retouchée, version complétée ou morceau rebâti —, annoncée "
    "au-dessus du bouton. Le plan est montré avant d'écrire ; le morceau "
    "d'origine n'est jamais remplacé":
        "**Writes to the card.** Writes the song to SONGS, always in a new "
        "file. A song composed here is written in full: sections, clips, "
        "repeats, arrangement. A song opened from the card is written in the "
        "most faithful way that says everything you did to it — edited copy, "
        "completed version or rebuilt song —, announced above the button. "
        "The plan is shown before writing; the original song is never "
        "replaced",
    "Ajoute la piste au projet, avec un son du style et un premier clip, "
    "qu'elle joue dans la section choisie  (rien n'est écrit sur la carte)":
        "Adds the track to the project, with a sound in the style and a "
        "first clip, which it plays in the chosen section  (nothing is "
        "written to the card)",
    # Les volets de la console
    "Le volet du spectre : ce que chaque piste occupe, du grave à l'aigu, et "
    "en ambre la bande où deux pistes se recouvrent":
        "The spectrum pane: what each track takes up, from lows to highs, "
        "and in amber the band where two tracks overlap",
    # L'étape Masteriser, le morceau entier
    "Joue le morceau entier, section après section, depuis le début de la "
    "section choisie — avec le mixage et le mastering. Espace l'arrête":
        "Plays the whole song, section after section, from the start of the "
        "chosen section — with the mix and the master. Space stops it",
    "Mesure le morceau entier, tel qu'il sortira : son niveau moyen (LUFS), "
    "sa crête vraie, sa plage de niveaux et son équilibre du grave à l'aigu. "
    "Quand le mixage change, la mesure se refait":
        "Measures the whole song, as it will come out: its average level "
        "(LUFS), its true peak, its range of levels and its balance from "
        "lows to highs. When the mix changes, the measurement is done again",
    "Choisit un morceau fini que vous aimez, en fichier audio : son niveau "
    "et son équilibre s'affichent à côté des vôtres, pour comparer. Rien "
    "n'en est copié":
        "Picks a finished song you like, as an audio file: its level and its "
        "balance show next to yours, to compare. Nothing is copied from it",
    "Retire le morceau de référence : il ne reste que les mesures de votre "
    "morceau":
        "Removes the reference song: only your song's measurements remain",
    # L'étape Sortir : le fichier fini, le mixage reporté
    "La finesse du fichier fini : 24 bits pour le garder, l'envoyer, le "
    "publier ; 16 bits pour un CD ou un appareil qui ne lit que cela — un "
    "souffle imperceptible y remplace alors l'erreur d'arrondi (le bruit de "
    "dispersion)":
        "The resolution of the finished file: 24-bit to keep it, send it, "
        "publish it; 16-bit for a CD or a device that reads nothing else — "
        "an imperceptible hiss then replaces the rounding error (dither)",
    "Ouvre l'atelier sur un morceau neuf, à l'étape Idée : un style, puis le "
    "morceau entier. Celui qui est en cours est rangé parmi les brouillons":
        "Opens the studio on a fresh song, at the Idea step: a style, then "
        "the whole song. The one in progress is put away among the drafts",
    # Chantier 4 : l'éditeur de clip
    "Ouvre le clip dans l'éditeur de clip : le rouleau en grand, dans une "
    "fenêtre à part qui défile et se grossit ; elle suit le clip choisi ici  "
    "(F11)":
        "Opens the clip in the clip editor: the piano roll enlarged, in a "
        "separate window that scrolls and zooms; it follows the clip chosen "
        "here  (F11)",
    "Joue le clip montré — seul, ou avec le morceau si « Avec le morceau » "
    "est allumé  (Espace)":
        "Plays the clip shown — alone, or with the song if “With the song” "
        "is on  (Space)",
    "L'écoute tourne en boucle jusqu'à ce qu'on l'arrête — le même réglage "
    "que dans l'atelier":
        "Playback loops until it is stopped — the same setting as in the "
        "studio",
    "Le clip s'écoute avec les autres pistes de la section choisie — le même "
    "réglage que dans l'atelier":
        "The clip plays with the other tracks of the chosen section — the "
        "same setting as in the studio",
    "Défait le dernier geste  (Ctrl+Z)": "Undoes the last action  (Ctrl+Z)",
    "Refait le geste défait  (Ctrl+Y)": "Redoes the undone action  (Ctrl+Y)",
    "Ce que pose le clic gauche : des notes, ou une condition sur la note "
    "touchée — une probabilité, une itération, un remplissage":
        "What the left click places: notes, or a condition on the note "
        "touched — a probability, an iteration, a fill",
    "Des rangées plus fines : plus d'octaves à l'écran  (Ctrl+molette)":
        "Thinner rows: more octaves on screen  (Ctrl+wheel)",
    "Des rangées plus hautes : chaque note est plus facile à viser  "
    "(Ctrl+molette)":
        "Taller rows: each note is easier to aim at  (Ctrl+wheel)",
    "Un temps plus serré, jusqu'à tenir dans la largeur  (Ctrl+Maj+molette)":
        "A tighter time axis, until it fits the width  (Ctrl+Shift+wheel)",
    "Un temps plus large ; la vue défile alors dans le temps  (Maj+molette)":
        "A wider time axis; the view then scrolls in time  (Shift+wheel)",
    "Remet tout le clip dans la largeur, et ses notes au milieu":
        "Fits the whole clip to the width again, with its notes in the middle",
    "Descend toutes les notes du clip d'une octave":
        "Moves every note of the clip down an octave",
    "Le volet de la tranche choisie : sa place, puis les réglages de son "
    "instrument sur le Deluge, au cran de la machine — passe-haut, "
    "égaliseur, compression, pompe, envoi vers la réverbération, écho. Un "
    "clic sur le nom d'une tranche l'ouvre":
        "The chosen strip's pane: its pan, then the settings of its "
        "instrument on the Deluge, in the machine's steps — high-pass, EQ, "
        "compression, pump, reverb send, echo. A click on a strip's name "
        "opens it",
    "Ce qui s'écrit à côté du morceau : rien ; ou une piste par fichier, "
    "pour la retravailler dans un autre logiciel — mixée (à son niveau et à "
    "sa place, sans le mastering) ou brute (avant le niveau et la place de "
    "la console). Les deux portent les réglages de la tranche sur le Deluge":
        "What is written next to the song: nothing; or one track per file, "
        "to rework in another program — mixed (at its level and pan, without "
        "the master) or raw (before the console's level and pan). Both carry "
        "the strip's settings on the Deluge",
    "Le morceau écrit pour le Deluge emporte le mixage de la console : le "
    "niveau de chaque tranche et la marge de la sortie deviennent le volume "
    "de la piste, sa place son panoramique ; les réglages de chaque tranche "
    "et ceux de « Sur le Deluge » se posent sur ses sons et sur le morceau. "
    "Sans cela, la machine jouerait le morceau comme si la console était au "
    "neutre. Le mastering audio reste sur l'ordinateur":
        "The song written for the Deluge takes the console's mix with it: "
        "each strip's level and the output's headroom become the track's "
        "volume, its pan its pan; each strip's settings and those of “On the "
        "Deluge” are set on its sounds and on the song. Without this, the "
        "machine would play the song as if the console were neutral. The "
        "audio master stays on the computer",
    # Sortir : le fichier fini est l'écoute « Fichier »
    "Écrit le morceau fini — mixé et masterisé, tel que l'écoute « Fichier » "
    "le fait entendre — dans un fichier WAV, à l'endroit que vous choisirez, "
    "hors de la carte. Le morceau est mesuré d'abord : son plan dit sa "
    "durée, son niveau, sa crête, et les pistes muettes, qui n'y seront pas":
        "Writes the finished song — mixed and mastered, as \"Listening: "
        "File\" plays it — to a WAV file, wherever you choose, off the card. "
        "The song is measured first: its plan states its length, its level, "
        "its peak, and the muted tracks, which will not be in it",
}
