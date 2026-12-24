%% Noctiluca manual — English text.
%% The markup is described at the top of delugeapp/ui/manuel.py.
%% The {#…} anchors are shared with the French text: never translate them.

@partie prise-en-main GOLD | Getting started | Installing the application, finding your way around, and following the journey: from the loop to the finished song

# Welcome {#bienvenue icone=info}

> Noctiluca keeps your Synthstrom Deluge company on the computer: it takes your loops to finished songs, makes sounds, and keeps its card in order.

The Deluge is a self-sufficient machine. But everything it knows — your songs, your presets, your kits, thousands of samples — lives on a small SD card, and the machine does little to help you keep that card in order. A moved sample silently mutes a kit; a duplicated preset can't be spotted on the screen; a backup is always something you think of afterwards.

Noctiluca is the workshop that was missing next to the machine. It picks up the loop you recorded there and takes it, step by step, to a mixed and mastered song — a guide reads the song with you and says what catches the ear. It also reads the card, shows you what it holds and what state it is in, repairs what is broken, and adds a set of creative tools that write straight into the Deluge's format.

Its name is that of a sea plankton, *Noctiluca scintillans*: at night it lights up when the water moves — like the Deluge's pads under your fingers.

## What the application does {#ce-que-fait}

- **Compose** in the studio, in six steps — an idea, developing it, structuring it, mixing it, mastering it, releasing it —, with a guide that reads the song and says what catches the ear: a song composed in a genre, or a loop made on the Deluge and seen through, in a new version.
- **Create sounds**: synth presets by musical genre, drum kits drawn from your library, to try at once in the song in progress.
- **Browse the card**: samples with their waveform, tempo and key; synth presets with their oscillators, filters and modulation; kits row by row; songs clip by clip.
- **Listen** to every sound with one click — computed by the computer, or played by the Deluge itself when it is connected.
- **Look after the card**: twenty-one checks, a score out of 100, guided repairs (missing samples, duplicates, forbidden names, junk files, audio defects) and backups.
- **Work with the Deluge connected**: its card stays inside and opens over the USB cable, its screen is mirrored on the computer, its tempo drives the studio.

The application is meant as much for someone discovering the Deluge as for the seasoned producer. At first start, its interface is **simple**: each page shows only the essentials. **Advanced** mode shows everything — see [Simple or advanced](#niveau).

## What it does not do {#ce-quelle-ne-fait-pas}

- It **does not replace the Deluge's sequencer**: the studio composes, you choose, vary and edit with the mouse; playing remains the machine's job.
- It **never replaces an existing song**: a new version is always written alongside. Edited or completed, it keeps the original byte for byte; rebuilt, it only keeps what the studio can read, and says so before writing. The only exception, at your request: a version the studio wrote itself and that nothing has changed since (see [6. Release](#atelier-ecrire)).
- It **cannot load a preset on the machine remotely**: no MIDI message allows it. The Deluge always plays the instrument selected on it.
- It needs **neither the Internet nor an account**: everything happens on your computer. It only goes on the network if you ask it to: to find out whether a new version of itself exists, or to look up and download the Deluge firmware ([Updating the firmware](#firmware)).

## The golden rule {#regle-dor}

!!! retenir Nothing is written without your consent
    A Deluge card holds months of work. The application changes nothing unless asked: every tidy-up, every repair, every deletion is **simulated** first, and the exact plan — file by file — is shown before anything changes. Every rewritten XML file leaves a `.bak` copy next to it. The chapter [The no-destruction rule](#non-destruction) details these safeguards.

## How to read this manual {#lire-ce-manuel}

The manual follows the conventions of the *Deluge Guide*.

| Notation | Meaning |
|---|---|
| [Scan card] | a button, check box or tab of the application, exactly as written on screen |
| [[Ctrl+R]] | a key or key combination |
| `SAMPLES/DRUMS` | a folder, a file, or a Deluge word |
| Settings ▸ Deluge card | a path: the page, then the part of the page |
| [Open card health](app:Health) | a link that opens the page in the application |

Five kinds of boxes punctuate the text, as in the guide:

!!! astuce A shortcut, a faster way
    Tips save time; you can do without them.

!!! attention A trap worth knowing
    What may surprise you, or lose work if ignored.

!!! pro A habit that has proved itself
    What seasoned users do, and why.

!!! atelier Step by step
    An exercise to do while reading, with the application open alongside.

The manual is laid out like the application: after getting started, one part per space — home, the studio, sounds, the Deluge, settings —, then the reference. In a hurry to make music? The chapter [The journey: from the loop to the finished song](#premiers-pas) takes you there in one go.

This manual opens from **Help ▸ Manual**, from the “?” pad in the top bar, or with the [[F1]] key: it then opens straight at the chapter of the page you are looking at. The left column is its table of contents; the search field at the top ignores accents and capitals; the [Français] and [English] buttons switch its language without losing your place; [PDF…] saves it for printing.

# Installation and start-up {#installation icone=settings}

> A minute is enough: the installer does everything, and the application opens — even without a card.

## What you need {#prerequis}

- **Windows 10 or 11**, 64-bit, preferably: that is where the MIDI link with the Deluge works. The application also runs on **macOS** (Apple silicon Macs) and **Linux**, without that link: there the card is read with a card reader.
- For the link with the machine: a USB cable, and the Deluge **community firmware** — version 1.3 or newer for the card to open over the cable.

## Installing {#installer}

- **Windows**: run `Noctiluca-…-windows-x64-setup.exe` and follow the installer. Noctiluca joins the Start menu, and the desktop if the box is ticked. For a new version, run its installer: it replaces the old one in the same place. Since 1.1.0, Noctiluca can also do it for you ([Check for a new version](#mise-a-jour)).
- **macOS**: open `Noctiluca-…-macos-arm64.dmg`, then drag Noctiluca into the Applications folder.
- **Linux**: make `Noctiluca-…-linux-x86_64.AppImage` executable (right-click ▸ Properties, or `chmod +x`), then run it. Listening to sounds needs the `libportaudio2` package, available in every distribution.

A splash screen in the guide's colours shows while loading, then the main window opens. The first time you listen to a sound takes a few seconds longer: the listening engine gets ready, once and for all.

!!! attention Uninstalling leaves your data alone
    Removing Noctiluca (Windows: Settings ▸ Apps) leaves your settings, your index and your card backups in place, in `%APPDATA%\Noctiluca` (`~/.config/Noctiluca` on macOS and Linux). Reinstalled, it finds them again.

## From the source code {#sources}

For those who want to run the code themselves: **Python 3.11** or newer, then, in the application folder, `pip install -r requirements.txt` and `python main.py`. **PyQt6** and **numpy** are required; **numba** makes listening ten times faster; without **sounddevice**, the listen buttons stay silent.

**One window at a time**: launching the application again brings the open window to the front. Two windows would fight over the connected Deluge: each would sync its card, and every reply from the machine would reach both.

## Launch options {#options}

| Option | Effect |
|---|---|
| `--sd PATH` | uses this card for the session, and remembers it |
| `--reset-db` | empties the index before starting; it is rebuilt at the next scan |
| `--no-splash` | no splash screen |
| `--verbose` | detailed log in the console |
| `--version` | prints the version, then quits |

!!! pro Carrying the application on a stick
    The `NOCTILUCA_CONFIG` environment variable moves the folder holding the settings, the index and the log. Pointed at a USB stick, it makes the installation portable, settings included.

## The first start {#premier-demarrage}

The application opens **even without a card**: that is the normal case the first time. If it finds a Deluge card on a connected drive, it offers to use it. Otherwise it opens the Settings page, and the screen in the top bar reads “NO CARD — CLICK TO CHOOSE”.

The home page says so in its “Your Deluge card” panel, with two buttons — [Choose the folder], which leads to the settings, and [Detect the card], which searches the connected drives by itself. The library pages and card health show the same message. The studio, the generator and the notebook, on the other hand, already work: you can compose and listen without a card.

The next chapter presents the window; the chapter [The card and the index](#carte-et-index) explains how to designate your card and have it read.

# Finding your way around {#se-reperer icone=grid}

> The window echoes the Deluge's front panel: a column of glowing pads on the left, a screen at the top, and one colour per page.

[[figure fenetre | The main window and its eleven markers, described below. | ]]

| Marker | Element | Role |
|---|---|---|
| 1 | The column of pads | the application's five spaces; the pad of the space shown lights up, in the colour of its page |
| 2 | The player | listen to and stop what the page shows, like [[Space]] |
| 3 | The screen | the open card, and every message from the application |
| 4 | The level | what comes out of the application, in lights |
| 5 | The Deluge chip | the state of the connected machine, and what is waiting for its card; a click acts on it |
| 6 | The “?” pad | this manual, at the chapter of the page shown |
| 7 | The “≡” menu | File, Edit, Tools, Language, Help |
| 8 | The glowing strip | the colour of the page shown |
| 9 | The page header | the tabs of its space, the sentence that says what it is for, its actions |
| 10 | The status bar | messages, progress, free space |
| 11 | The Simple / Advanced switch | the interface level: the essentials, or everything |

## One colour per page {#couleurs}

Just as each part of the guide has its own, each page of the application wears a colour taken from the machine's pads. You find it everywhere: its tab, the pad of its space in the column while it is shown, the strip under the top bar, the main button, selections, inner tabs, check boxes and sliders.

[[figure espaces | The five spaces, their pages and their shortcuts. | Home ; Home ; Notebook ; Studio ; Studio ; Sounds ; Presets ; Kits ; Samples ; Generator ; Deluge ; Songs ; Health ; MIDI hub ; DAW ; Settings ; Settings]]

The colour also tells **where a shortcut leads**: on the home page, the [Create a sound] door is magenta because it leads to the generator, and the [Back up] button of the “Do this now” banner is orange because it leads to the Health page — right on the backups tab.

## The column of pads {#colonne}

Under the application's emblem, the column carries five pads — one per **space**, each with its name: **Home** (the home page and the notebook), **Studio**, **Sounds** (presets, kits, samples, the generator), **Deluge** (the songs, card health, the [MIDI hub](#hub), the [bridge to the DAW](#daw)) and, at the bottom, **Settings**. A click opens the space on the last page you looked at there; a second click goes back to its first page. The pad of the space shown lights up, in the colour of the page you are looking at.

From [[Ctrl+1]] to [[Ctrl+5]]: the five spaces, in the column's order. Settings also has [[Ctrl+,]], the generator [[Ctrl+G]] and the MIDI hub [[Ctrl+M]]. The emblem sparkles while a sound is playing.

## The top bar {#barre-du-haut}

From left to right, after the application's name: the player, the screen, the level, the Deluge chip, the “?” pad and the “≡” menu.

**The player**, left of the screen: the round green key plays what the page shows — the chosen sample, preset or kit, the song — and the square key stops. [[Space]] does one or the other. On a page with nothing to listen to, the green key is off. In the studio, the player is the song's: it adds the loop, three readouts — the tempo, the key the guide hears, the position while listening —, undo and redo, and the song menu (see [The song, always in view](#atelier-morceau)).

[[figure lecteur | The two players of the top bar. | On a page ; listen to and stop what it shows — the screen names the open card ; WORKING COPY · 3 TO SEND ; DELUGE CARD ; In the studio ; listen, stop, loop — the screen names the song, then come the tempo, the key heard, the position, undo and redo, and the song menu ; DOWNTEMPO ; 72 bars, 2 min 53 s ; BPM ; HEARD ; POSITION ; Song ; C major]]

**The screen** is the Deluge's own. In large type, the name of the open card; in small type, what it holds or what is waiting for it. Every message from the application shows there for a few seconds — scrolling if too long, as on the machine. A click on the screen opens the card settings.

[[figure ecrans | Three states of the screen: the Deluge's card, the backup, no card. | WORKING COPY · 3 TO SEND ; DELUGE CARD ; you are working on the copy kept in step with the card, three files are waiting for the Deluge ; BACKUP · READ-ONLY ; SDCARD DELUGE ; the backup is open, nothing will be written to it ; NO CARD ; CLICK TO CHOOSE ; a click leads to the card settings]]

**The level**, right of the screen: two rows of lights — left on top, right below — follow what comes out of the application, whatever the page. Each light is worth 3 dB, from −48 dB to full scale: green first, amber from −12 dB. The last one, red, only lights when the sound is **clipping** — it exceeds full scale, and the output will cut it off: turn down what is playing. The lights measure the sound, not the knob: the “Preview volume” in the settings does not move them. In the studio, during live listening, the value written beside them is the song's short-term level, in LUFS — the one on the console's output strip. In a narrow window, only the lights remain.

**The Deluge chip** tells where the machine stands, with a dot and a word: grey, “Deluge” — nothing at the end of the cable; gold, “Deluge detected” — a click connects it; green, “Deluge connected” — a click opens Deluge live. After the word, it says what is waiting for the card when you work on its copy: “3 to send”, or “syncing…” during the exchange. It only appears if the computer can speak MIDI; in a narrow window, it keeps only its word, then only its dot.

[[figure pastille | The three states of the chip, and what is waiting for the card. | Deluge ; Grey ; no Deluge at the end of the cable ; Deluge detected ; Gold ; the Deluge is plugged in, a click connects it ; Deluge connected ; Green ; connected, a click opens Deluge Live ; 3 to send]]

**The “?” pad**, next to it, opens this manual at the chapter of the page shown, like [[F1]].

**The menu** opens from the “≡” pad at the end of the bar, or with [[F10]]. It gathers the general commands; their shortcuts work with the menu closed:

| Menu | What it holds |
|---|---|
| File | choose the card [[Ctrl+O]], scan it [[Ctrl+R]], back it up, send files [[Ctrl+I]] or a folder [[Ctrl+Shift+I]] to the Deluge, quit [[Ctrl+Q]] |
| Edit | search [[Ctrl+F]], the settings [[Ctrl+,]] |
| Tools | a new song [[Ctrl+N]], open a Deluge song, the generator [[Ctrl+G]], the notebook, card health, Deluge Live [[Ctrl+D]], sync with the Deluge [[Ctrl+Shift+D]], advanced mode [[Ctrl+E]] |
| Language | Français or English |
| Help | this manual [[F1]], the first steps, keyboard shortcuts, about |

**Searching**: each list has its own field, at the top of its page; [[Ctrl+F]] puts the cursor there. On a page with nothing to search, it leads to the sounds — to the last list you looked at there.

Scanning the card is started from the home page — [Scan card] — or with File ▸ Scan card [[Ctrl+R]] (see [Scanning and the index](#analyse)).

## The page header and its actions {#en-tete}

Each page opens on a row in its colour. On the left, **the tabs of its space**: one pad per page, the one for the page on screen lit — that is its title. Home holds [Home] and [Notebook]; sounds, [Presets], [Kits], [Samples] and [Generator]; the Deluge, [Songs], [Health], [MIDI hub] and [DAW]; [Settings] has a single page, like the studio. A click on a tab opens its page; [[Alt+1]] to [[Alt+4]] do the same. Next comes the sentence saying what the page is for, as long as it fits, then, on the right, the **action bar**, which carries the page's buttons. The **main** button — only one per screen — is solid and glowing.

!!! retenir A greyed-out button is waiting for something
    Most of the time, a row picked in the list. [Slice…], for instance, only lights up when a single sample is selected, since slicing works on one loop at a time.

In a narrow window, the sentence goes first, then the bar's buttons fold down to their icon rather than cutting their name — and, if need be, the tabs of the other pages too. Leave the mouse over one: the tooltip gives its name.

## Simple or advanced {#niveau}

The application serves someone discovering the Deluge as well as the seasoned producer. It therefore has two levels, and the Simple / Advanced switch, at the bottom right of the window, moves from one to the other — so do Tools ▸ Advanced mode [[Ctrl+E]] and Settings ▸ Interface level. The choice is remembered.

| Level | What each page shows |
|---|---|
| **Simple** — at first start | the essentials, enough to create without getting lost: choose, listen, compose, keep |
| **Advanced** | every setting and every command: seeds, engines, character sliders, chords one by one, groove and Euclidean rhythms, MIDI exports, file treatments, MIDI ports |

Nothing changes in what the application does: a hidden command is not disabled, it is waiting. This manual describes them all, and points out those of advanced mode.

!!! astuce A button from the manual is not on screen?
    It most likely belongs to advanced mode: [[Ctrl+E]] shows it, [[Ctrl+E]] hides it again.

## Every command explains itself {#infobulles}

Leave the mouse for a second over any button, check box, list or slider: a tooltip says **what will happen** — not its name, which you can already read. Most commands that write to the card say so up front, in bold: “**Writes to the card.**” — you know before clicking. The chapter [The no-destruction rule](#ce-qui-ecrit) gathers them all.

## The status bar {#barre-etat}

At the bottom of the window: the application's latest message, a progress bar during long work, the chip of the [MIDI hub](#hub) — how many of its patches are passing, wherever you are; a click takes you there —, “● playing” during playback, **the Simple / Advanced switch** — the lit half shows the current level; its colour is the front panel's, adjustable in Settings ▸ Appearance — and the card's free space.

## Long tasks {#travaux-longs}

A scan, a sample treatment, a backup, a sync: anything that takes time runs in the background, and the window stays usable. If you quit during a task, the application asks for confirmation before interrupting it.

## Changing the language {#langue}

The application first starts in English. The **Language** menu offers “Français” and “English”, each written in its own language. The choice is kept at once, then the application offers to restart — the question is asked in both languages. Declining keeps the choice for the next start.

!!! pro What the application writes takes the current language
    The names it gives to what it writes — clips of a song, tracks of a MIDI file, folders of a tidy-up — follow the interface language at the moment of writing: “Accords” in French, “Chords” in English. What is already on the card does not change.

# The card and the index {#carte-et-index icone=save}

> The application never works blind: it reads your card once, keeps an index of it, and every page relies on that index.

## Three ways to open the card {#trois-facons}

| Situation | Where to set it | What the application does |
|---|---|---|
| The card stays in the Deluge, connected over USB (firmware 1.3 or newer) | Settings ▸ Deluge card | it works on a **working copy** kept in step with the card |
| The card sits in a reader on the PC | Settings ▸ Other card location | it works directly on the card |
| A folder: a copy of the card, a backup | Settings ▸ Other card location | it works there; the declared **backup** opens read-only |

The first way is the most comfortable: the card never leaves the machine. It has its own chapter, [The card stays in the Deluge](#carte-dans-le-deluge).

## Designating the card {#designer}

In Settings ▸ Other card location, type the path to the card's **root** — the folder that contains `SONGS`, `SYNTHS`, `KITS` and `SAMPLES` — or look for it with [Browse…]. The field checks what you type as you type: “Deluge folder tree recognised”, with the free space, or what is missing. [Use this card] adopts it.

[Detect cards], at the top of the page, searches every connected drive: any location holding **at least two** of the `SONGS`, `SYNTHS`, `KITS` and `SAMPLES` folders is recognised as a Deluge card. Each card found becomes a button. **Recent paths** stay available in a list. The File ▸ Choose card… menu [[Ctrl+O]] opens a folder picker directly.

## Scanning and the index {#analyse}

Once a card is set, it has to be **read**: [Scan card] on the home page, or File ▸ Scan card [[Ctrl+R]]. The scan goes through the card and fills the **index** — a small database kept on the computer, not on the card — with what it finds: every sample, preset, kit and song, and what links them together.

- The scan **changes nothing** on the card: it only reads.
- It is **incremental**: the second time, only changed files are reread. A card of 1,700 samples takes a few minutes the first time, then a few seconds.
- It **stops** without harm: [Stop], on the home page, keeps what has already been read.
- At start-up, the application rereads by itself what has changed since last time (a fraction of a second): the [Update the index at start-up] box in the settings.

Two options, in Settings ▸ Card scanning — in advanced mode —, decide what the scan measures:

| Option | By default | What it brings | Its cost |
|---|---|---|---|
| [Compute fingerprints (duplicate detection)] | on | duplicates are recognised by their content, not their name | almost nothing: three small blocks read per file |
| [Acoustic analysis (tempo, key, levels)] | off | tempo, key and levels of every sound: similarity search, harmonic mixing, the clipping and DC checks | clearly slower: one more minute for 1,700 sounds, the first time |

!!! astuce Turn acoustic analysis on once
    It lengthens the first reading, then later scans only reread what has changed. It is what powers “Similar sounds”, the search by key and half of the audio health checks.

## When to scan again {#quand-analyser}

The application's own writes update the index by themselves, as do files received from the Deluge. Scan again when the card has changed **outside the application**: files copied by hand onto a card in the PC's reader, for instance. When in doubt it costs nothing: what hasn't changed is not reread.

[Reset the index], in the settings in advanced mode, empties the index so it is rebuilt at the next scan. The card is not touched, and your ratings, favourites and tags are kept.

[Rescan everything], next to it, does the opposite: it reads **every** file again, even unchanged ones, and redoes fingerprints and measurements — a few minutes with acoustic analysis. You will hardly ever need it: an ordinary scan also measures the sounds left without measurements, if you ticked acoustic analysis afterwards.

# The journey: from the loop to the finished song {#premiers-pas icone=play}

> A loop recorded on the Deluge, six steps, and a song that is mixed, mastered and ready to be heard — with the guide at your side.

!!! atelier Your first session
    Keep this manual open next to the application and follow the steps in order. Nothing below changes your card without asking you.

**Before you start: the card.** Three moves, once and for all.

1. **Set the card.** If the application offered a detected card, accept. Otherwise, on the home page, [Choose the folder] leads to the settings: designate the card's root — or, if your Deluge has firmware 1.3, connect it and create the working copy (see [Creating the working copy](#creer-copie)).
2. **Read it.** On the home page, [Scan card]. The status bar shows the progress; the first reading takes a few minutes on a big card.
3. **Back up.** If the “Do this now” banner suggests it, follow it: [Back up] leads to the backups tab of the Health page, where [Back up now] copies your songs, presets and kits in under a second.

**The journey.** The studio takes a song from the idea to the finished file in six steps; the ribbon, at the top of the studio and on the home page, shows where you are. On the right, **the guide** reads the song at every step: it says what catches the ear and what is missing, suggests a move, and [Next step] moves on whenever you like (see [The guide](#atelier-guide)).

1. **Start from a loop.** On the home page, [Start from a Deluge loop] opens the studio at the [Idea] step: the list shows the card's latest songs, with those you have just recorded on the machine first. [Open this song] puts it in the studio, with its sounds — the original is never rewritten. No loop yet? [Compose in a genre] starts from a template: pick a genre, then [Compose the song].
2. **Listen.** The green pad, in the top bar, plays the section chosen in the song grid; [[Space]] stops.
3. **Develop it.** At the [Develop] step, a click on a track's name shows its notes: [Vary] draws a variation from it, [New clip] composes another one, and the [Sound] pane changes its sound or touches it up. A bass or some chords missing? The guide says so, and [Add] puts the track in.
4. **Give it a shape.** At the [Structure] step, the grid shows which clip each track plays in each section. [Genre structure] suggests an introduction, a development, an outro; [Add a section] and [Duplicate the section] make the song grow.
5. **Mix.** At the [Mix] step, the console sets the level, the placement and the space of each track while the song plays. The guide measures the mix and judges it on five points; each of its suggestions can be heard before it is kept (see [4. Mix](#atelier-mixer)).
6. **Master.** At the [Master] step, choose the destination — [Streaming -14] suits most uses —, then [Measure the song]: the guide says what separates the song from its target, and the move that takes it there (see [5. Master](#atelier-masteriser)).
7. **Release it.** At the [Release] step, [Export the finished song…] writes the audio file: mixed, mastered, ready to be heard anywhere. [Write the song] also puts it on the card — load it on the machine and press PLAY.

!!! retenir The guide accompanies, it does not decide
    It tells apart what is probably a mistake, what deserves a listen, and what is a choice: [It's intended] silences it on that point, and it remembers.

**The Deluge at the end of the cable.** Connected over USB, the chip in the top bar turns gold, then green; the chapter [Connecting the Deluge](#brancher) gives the two settings to make once on the machine. With firmware 1.3, the card stays in the Deluge: what you record on the machine arrives in the studio, and what the studio writes goes back to it over the cable (see [The card stays in the Deluge](#carte-dans-le-deluge)).

!!! astuce F1, everywhere
    On any page, [[F1]] opens this manual at the chapter describing it.

!!! pro When the essentials are no longer enough
    Seeds, chords one by one, groove, Euclidean rhythms, MIDI exports: [[Ctrl+E]] switches to advanced mode (see [Simple or advanced](#niveau)).

@partie espace-accueil Dashboard | Home | Where to start, where the song stands — and the musician's notebook

# Home {#tableau-de-bord page=Dashboard}

> Where to start, and where your card and your Deluge stand.

The home page is the first page. It reads from top to bottom: your song, what you want to do, what needs your attention, then the state of the card and of the machine.

## Your song {#votre-morceau}

At the top, the card of the song in progress: its summary — genre or name, key, length —, and **the ribbon of the six steps** of the studio, [Idea], [Develop], [Structure], [Mix], [Master], [Release]. Each one says where it stands, as in the studio: “6 sections · 2 min 53”, “to be measured”, “written to the card”; a finished step carries a tick. The step where you were is lit, and the card's lattice takes its colour.

- A click on **a step** opens the studio on it.
- [Resume] opens it where you left it.

The ribbon repeats what the studio said last: at start-up, it reads it from the record the studio keeps with the song — without reopening the song or measuring anything again. A song kept before this version, or in the other language, shows its steps without their state; it gets it back as soon as the studio reopens it.

**With no song in progress**, the card offers the two starts: [Start from a Deluge loop] — a choice of songs from the card, which opens in the studio — or [Compose in a genre], which opens the studio at its [Idea] step.

## What would you like to do? {#portes}

Four doors, each in the colour of the page it leads to:

| Door | Where it leads |
|---|---|
| [A new song] | the [studio](#atelier), at its first step: a genre, then the whole song, composed in a second. The song in progress, if there is one, is put away among the drafts |
| [Continue a Deluge song] | a choice of songs from the card — the latest received from the Deluge first —, which opens in the studio |
| [Create a sound] | the [generator](#generateur), on its synth preset tab |
| [Explore my sounds] | the library, starting with the samples |

## Your Deluge card {#accueil-sans-carte}

Without a card, this panel takes the place of the figures: [Choose the folder] leads to the settings, [Detect the card] searches the connected drives. The doors stay open: the studio composes without a card, and only asks for it to write.

## Do this now {#a-faire}

The banner gives **only one** suggestion — the most useful at this moment — and the button that carries it out or leads to the exact place. Its pad takes the colour of the page it leads to. The order follows the risk, not the features:

| Situation | Suggestion | Button |
|---|---|---|
| the card has never been read | scan it | [Scan card] |
| no backup of the card | back up, before any fix | [Back up] |
| the backup lacks what the Deluge has recorded | update it | [Update the backup] |
| presets ask for missing samples | find them | [Find them] |
| duplicate files | see them | [See the duplicates] |
| more than 200 unused samples | tidy them up | [Tidy them up] |

When nothing is wrong, the banner disappears: the doors, above it, already offer to create.

## The Deluge and the PC {#deluge-et-pc}

This panel tells where the link with the machine stands, what is waiting to go to it, and what has come from it. Its pad changes colour:

| Pad | Meaning |
|---|---|
| green | the Deluge is connected, and its card opens over the USB cable |
| gold | the Deluge is connected, but its card doesn't open over USB: firmware 1.3 is needed |
| amber | sync in progress |
| grey | the Deluge is unplugged; or the backup is open, read-only |
| cyan | the card is open directly, in a reader on the PC |

Its commands: [Sync], to exchange with the Deluge right away; [Send files…], to pick sounds or presets on the PC to put on the card; and, when the backup is open, [Deluge card…], which leads to the settings. The **Received from the Deluge** list shows the last six songs, presets, kits or sounds that arrived from the machine: a click opens each one on its page, selected. If your backup is behind the card, a line says so, with [Update the backup].

The dotted frame is a reminder: files dragged anywhere onto the window go to the Deluge (see [Exchanging files](#echanges)).

## Card contents {#contenu}

Six tiles: **Samples**, **Synth presets**, **Kits**, **Songs** — a click opens the matching page —, the total **audio length** of the samples, and the **free space**. On a folder rather than a card, the last tile reads “Free on the disk”: those are the computer disk's figures.

## Card {#carte}

The card's path, a fill gauge, the space used including the samples' share, the date of the last scan, and [Scan card] [[Ctrl+R]], which rereads what has changed. During a scan, [Stop] interrupts it without losing what has been read.

## Health {#etat-sante}

The health score in its ring, the overall verdict, and the three most serious problems. **Each problem is a link**: a click leads to the Health tab that repairs it. [See the details] opens the full diagnosis. While the card hasn't been scanned, no score is shown: announcing a card in good shape without having read it would be a lie.

## Where the samples are {#repartition}

In advanced mode, the ten folders holding the most samples, grouped at the second level (`SAMPLES/DRUMS` rather than each of its subfolders), each with a row of pads that reads like a level meter on the machine.

# Notebook {#memo page=Toolbox}

> The questions you ask yourself mid-song, usually answered with a notebook: scales, tempos, compatible keys, Deluge values.

Four tabs: [Scales and chords], [Calculator], [Harmonic mixing] and [Cheat sheet]. None needs the card, except the search by key. What is used to compose — progressions, rhythms, grooves, structures — has moved to the [studio](#atelier), where it is written as a song.

## Scales and chords {#theorie}

**Scale.** Pick a **Root** and a **Scale** among twenty-seven — from the classic modes to scales from around the world (hijaz, hirajoshi, in sen…). The keyboard highlights its notes, the list names them, and the `<modeNotes>` line gives the scale as the Deluge writes it in its songs; [Copy] puts it on the clipboard.

**Chords of the scale.** The table gives each degree, its chord and its notes; a click on a row highlights the chord on the keyboard.

## Calculator {#calculatrice}

- **Tempo**: for the chosen BPM, the length of a bar, and a table of divisions — straight, dotted, triplet — in milliseconds, with the frequency of an LFO locked to it. Enough to set a delay or an LFO by hand.
- **Deluge syncLevel**: how the value written in files maps to the rhythmic division (7 = sixteenth note).
- **Memory and length**: the weight of a recording according to its length, rate, resolution and channels — and how many minutes the space left on the card allows you to record in that format.

## Harmonic mixing {#mixage-harmonique}

The **Camelot wheel**: each major key, its relative minor, their codes and the compatible keys. Two tracks blend without a wrong note if their codes are identical, one step apart, or if they swap major and relative minor.

**Search the library**: type a key (Am, C, F#m), then [Search] — the list shows the card's samples in that key or a compatible one, with their tempo. Acoustic analysis is required.

## Cheat sheet {#aide-memoire}

The Deluge values you always forget: rhythmic resolution, the scale of parameters and patch cables, the note format, probability conditions, scales, `syncLevel`, the arpeggiator, kit rows, file name rules, firmware, notes on firmware 1.3, expected folders, sample rate.

!!! astuce The Deluge's tempo
    When the connected Deluge plays, its clock can set the tempo of the calculator and of the studio: the [The tools follow the Deluge's tempo] box in the settings, ticked by default.

@partie espace-studio Atelier | The studio | The song, from the idea to the finished file, in six steps

# Studio {#atelier page=Atelier}

> From the first pattern to the finished song, in six steps — an idea, developing it, structuring it, mixing it, mastering it, releasing it —, with a guide that reads your song and says what catches the ear.

[[figure atelier | The studio: its six steps, the song always in view, the workbench and the guide. | Idea ; a loop from the Deluge, or a template composed in a genre ; Develop ; track by track: its notes, then its sound ; Structure ; the loop becomes sections ; Mix ; the console, and the guide's five points ; Master ; the overall sound: loudness, colour, peaks ; Release ; a finished audio file, and the Deluge song ; The song ; one row per track, one column per section, each clip's notes in miniature ; The workbench ; what the step shown calls for — here, a clip's piano roll ; The guide ; what it read, what catches the ear, what it suggests: listen before you keep]]

## The screen and its six steps {#atelier-etapes}

The studio fits on one screen, like a real one: **the song**, always in view, at the top; **the workbench**, below, which changes with the step; **the guide**, on the right. Above them, the ribbon of steps; and, in the window's top bar, the song bar.

**The song bar** is the studio's player: while the studio is on screen, it takes, in the top bar, the place of the other pages' player. It carries what applies at every step:

- the **green pad** plays the section chosen in the song grid — eight bars at most, without the muted tracks; as long as no song is composed, it plays the chords of the style;
- the **square** cuts the listening, and stops a computation in progress: nothing starts after it. [[Space]] does the same, and starts listening again: the chosen section — or, at the Develop step, the clip or the sound on show;
- the **loop pad**, lit by default, keeps the listening turning until you stop: it starts again from its beginning, in time. Unlit, it plays once;
- the **display**, in the middle, names the song in progress: where it comes from, its genre or its name, its length and its duration — and its tempo and its key, when the window is too narrow for the readouts. Every message from the application shows there for a few seconds;
- **three readouts**, in a wide enough window: the tempo (“BPM”), the key, and the **position** of what is playing — bar, beat, sixteenth. The key is the one the guide **hears** in the song (“Heard”) as soon as it has read it: it may not be the one that is set, and the tooltip says so;
- the **two arrows** undo and redo. The first goes back on the last action — a sound changed, a hit drawn, a clip deleted, a track or a section removed, a correction from the guide, even a song composed again —, the second replays it. [[Ctrl+Z]] and [[Ctrl+Y]] do the same; each arrow's tooltip says which action it undoes. What is already written to the card cannot be undone;
- [Song] opens a menu of two entries: [Open a Deluge song…] (see [Opening a Deluge song, and finishing it](#atelier-completer)) and [Drafts…] (see [The drafts](#atelier-brouillons)).

**The ribbon of steps** shows them in working order: [Idea], [Develop], [Structure], [Mix], [Master] and [Release], each a numbered pad in its colour, joined by a gold line. A click opens a step. Under its name, a line says where it stands — “House · 123 BPM · A minor”, “1 point to look at”, “6 sections · 3 min 45”, “3 points of 5”, “-14.1 LUFS · ready” —, and a step that is done carries a tick. The commands of the screen take the colour of the step shown.

Nothing forces you to follow the order: every step stays open, and you can come back to a sound after working on the structure. As long as no song is composed, steps 2 to 6 say so — “No song yet” — and offer the two ways to begin: [Compose a song], which leads back to the idea, and [Open a Deluge song…].

Until it is written, **nothing is written to the card**: the studio composes even without a card, and only asks for it to write, to open one of its songs, or to build a kit from your samples.

!!! astuce Picking up where you left off
    The home page remembers: its “Your song” card shows the ribbon of these six steps, and [Resume] leads back to the one where you were. The song in progress also survives closing the application, and the language change that restarts it: it is kept on the computer, and the studio opens it again at the next start, at the same step.

## The song, always in view {#atelier-morceau}

**The song** area shows the whole song, like the Deluge's grid: **one row per track, one column per section**. Each cell is the clip the track plays in the section, in the colour of its part: its **notes in miniature**, and its letter. An unlit cell means the track is silent. Clips taken from a song on the card carry a light corner. At the head of the area, chips give the song's length and duration, and the number of its sections.

- A click on **a cell** opens its clip on the workbench, in the Notes pane of the Develop step. At the Structure step, it changes the clip the track plays there (see [3. Structure](#atelier-structure)). A **right-click** opens the list of the track's clips — where they come from, their length — and silence.
- A click on **a track's name** chooses it: the workbench shows its clips and its sound.
- A click on **a section's header** chooses it: it is the one the green pad of the bar plays.
- As long as the song has a single section, a dotted column — “the rest of the song” — leads to the Structure step, where the loop becomes sections.

In front of each track's name, **its listening pad**, like the machine's column of pads: lit, the track is heard. A click turns it off — the track falls silent, its cells fade —, a second click brings it back; a right-click, or Shift+click, **solos** it: it plays alone. After the name, the **M** — mute — and **S** — solo — keys do the same. All this is for listening on the computer only: the song written to the card keeps all its tracks.

At the head of the area, a menu and two buttons add or remove a track: the **part** it will play, then [Add] — with a sound in the style and a first clip, which it plays at once in the chosen section — or [Remove], which removes the chosen track, and its cells from every section. At the simple level, the kind follows the part: a kit for the drums, a Deluge synth for the rest; in advanced mode, a second menu chooses it — kit, synth, MIDI or CV.

Under the grid, a line recalls what a click does at the step shown; the tooltips say it too, spot by spot. In a low window, the grid tightens its rows to leave the workbench its room.

## The guide {#atelier-guide}

The guide reads your song the way a musician sitting next to you would: it hears its key, its chords, its motifs, the way it is played, then says **what catches the ear** — without taking a choice for a mistake. It starts over at every gesture.

**What it read** fits in a few chips, at the head of the panel: the key it hears — which is not always the scale set on the machine —, the tempo, the playing — “quantised” to the grid, or “played by hand” — and the number of tracks. The piano roll gilds the tonic of that key.

**Its findings** come next, one card each, the most pressing first. Each card carries a verdict:

| Verdict | What it means |
|---|---|
| **Probable mistake**, in red | everything points to a slip: a lone note out of key, a brushed note, a double trigger |
| **Worth a listen**, in amber | a doubt: it rubs, but it may be a choice — yours to settle, by ear |
| **Intended**, in green | what a naive check would take for a mistake, and is not: the guide names the device — a transposed figure, a passing note, a clip played by hand |
| **Setting**, in cyan | nothing to fix in the notes: a setting of the song to bring in line with them — the factory scale, never set on the machine |

It looks at the scale that is set, the notes out of key, two versions of the same degree sounding together — an F against an F sharp —, the bass against the chord, brushed notes, double triggers, notes off the grid, the seam of the loop, the register of each part, and the length of the sections. Sixteen notes of the same ostinato make one finding, not sixteen. A song that often leaves its key speaks a language, and the same foreign note in three places is a colour: the guide no longer sees a probable mistake there, only passages worth a listen. Likewise, four very short notes in a clip are a way of playing to it — grace notes —, not brushed pads.

On a card:

- a click chooses it: its track and its clip open in the Notes pane, **the notes concerned ringed**, and the track they rub against drawn as a ghost;
- [As it is] plays the passage as it stands; beside it, one button per correction — “Play B”, “Remove the note” — plays the passage **corrected that way, on a copy**: nothing changes as long as you have kept nothing. “My view:” says which one the guide would choose, and why;
- the gold button — “Keep”, followed by the name of the correction you listened to — applies it to the song; the arrows of the bar undo it;
- [It's intended] tells the guide this is not a mistake: the card goes away, it will not mention it again in this song, **and will remember it for the next ones** — what you say you intend, it gradually stops pointing out. On an “intended” finding, the button reads [Got it]: it puts the remark away;
- [Why?] unfolds its reasons: what raises a doubt, and what suggests a choice.

**Its suggestions**, under the findings, carry a gold chip: what the step shown is missing, and something to hear it with. At the Develop step: a missing part — drums, bass, chords, melody —, composed on the chords read in the song; variations, when each track has a single clip; a sequence of four chords, to get out of a one-bar loop. At the Structure step: the genre's structure, for a loop of a single section; a lighter way in and way out, when everything plays everywhere. Each suggestion offers up to three variants, which you hear with the song, on a copy; the gold button keeps the one you listened to, and the arrows take it away.

**At the Mix and Master steps**, the guide no longer reads the notes: it **measures the sound**. At the head of the panel, a list names what it looks at — five points for the mix, seven for the master —, each with its mark: a **green tick**, the point is settled; a **solid dot**, it is to look at — amber for “worth a listen”, red for a probable error —; an **empty circle**, it has not been measured yet. A click on a point to look at brings its card into view. While the points wait for their measurement, a line under the list says what the guide is doing — “I am measuring the mix” —, or what it expects from you. The detail is at the two steps: [The guide's five points](#atelier-points-mixage) and [The guide's points](#atelier-points-mastering).

When nothing catches the ear, the guide says so, and lets you carry on. At the foot of the panel, “Next:” announces what comes, and [Next step] leads there.

The arrow, at the head of the panel, folds it into a tab at the edge of the screen, to leave room for the workbench; a click on the tab opens it again. In a narrow window, it is folded by default and opens over the workbench.

!!! retenir The guide suggests, you decide
    It corrects nothing by itself and writes nothing to the card. Its rules are those of music theory, of your song's own motifs, and of what you told it you intend: no online service, no account. Its memory — your “It's intended” answers — is a small file, `guide.json`, in the application's configuration folder.

## 1. The idea {#atelier-style}

A song starts in one of two ways, and the step opens two doors onto them.

**Starting from a Deluge loop.** The list shows the eight most recent songs on the card, the latest received from the Deluge first — what you have just saved on the machine is most likely what you are working on. [Open this song], or a double-click on its name, opens the chosen song; [Open a Deluge song…] shows them all; [Drafts…] reopens a song kept on the computer. What follows is told further down: [Opening a Deluge song, and finishing it](#atelier-completer). Without a card, the door says where to point to it; the second one stays open.

**Composing a template.** On the left, the generator's twenty-two **genres**, one pad each; the tooltip describes the genre's character and its tempo range. Choosing one puts the tempo in the middle of that range, and ticks the arpeggio when the genre usually has one. Clicking the current genre again undoes nothing.

The step always shows **the style of the song in progress** — picked up at start-up, reopened from a draft or brought back by the arrows, it puts its genre, its tempo, its key and its parts back there. A song already composed keeps its tempo when you try another genre: it is the next composition that will take the genre's, unless you set the counter in the meantime — a line says so. For a song that came from the card, which does not say its genre, the pad you choose becomes its own: its new sounds and clips will be in it.

**Tempo and key**:

- **Tempo**, in BPM. A song in progress takes it at once.
- **Root** and **Scale** — chords, bass and melody stay in the scale, which the keyboard shows; the written song gives it to the Deluge's scale mode.
- **Mood** — the mood of the chord progression: melancholic, house, jazz… By default, the genre's.
- In advanced mode, **Colour** — triads, sevenths, ninths or suspended chords; by default, what the mood calls for — and **Seed**: same seed and same settings, same song; the die draws a new one.

**The chords**, in advanced mode, shows the chord sequence that will be used, each chord with its notes; a click highlights one on the keyboard. [Play the chords] plays them held, on a pad sound of the style. [Other chords] draws another sequence in the same mood; [Another chord] replaces the chosen chord with another of the same function — tonic, subdominant, dominant —, and the rest of the sequence does not move.

**The parts** says what the song contains: [Drums], [Bass], [Chords], [Arpeggio], [Melody]. In advanced mode, the list beside each one says where it plays:

| Kind | Where the part plays |
|---|---|
| Kit | a Deluge kit, built from your samples — these are the drums |
| Synth | a Deluge synth, whose sound is generated in the style |
| MIDI | an external device, which the Deluge drives on the chosen channel (1 to 16) |
| CV | a modular synth, through the chosen CV output (1 or 2) — one note at a time |

**Character of the sounds**, in advanced mode, takes up the generator's six sliders — Brightness, Movement, Space, Dirt, Width, Complexity —, but for **every** synth of the song at once: that is what makes them sound together.

[Compose the song], at the head of the workbench, then makes the project: one track per ticked part, a sound in the style for each, a first clip, and the **genre's structure** — intro, build-up, theme, breakdown… — with the variations it calls for: lighter drums for the intro, no kick for the breakdown, ornamented for the peak; at the second peak, the melody answers the first one and the bass grows richer. The studio then moves on to the Develop step.

Once the song is composed, the button becomes [Recompose the song]: it makes a new song in place of the one in progress, after a question — the old one is not lost, it joins [the drafts](#atelier-brouillons). A style setting changed afterwards does not touch the song — except the tempo counter, which it takes at once —: it applies to the next composition, and a line says so.

## 2. Develop {#atelier-clips}

The song is worked on track by track. Choose one — a click on its name in the song grid, or on one of its cells —: the workbench takes its colour and shows its two panes, [Notes] and [Sound]. The guide, beside it, says what catches the ear in its notes, and what the song is missing.

In the [Notes] pane, the track has its clips, named A, B, C…: the list says where each one comes from — generated, a variation or a copy of another, empty, or taken from the original song — and its length. Below, the clip itself, its bars numbered. For drums, its rows, from bottom to top. For a synth, **the piano roll**: a keyboard on the left, its tonic gilded and the notes of the scale lightened; the notes at their pitch; below, a band of bars giving the strength of each one. A line says how many notes the clip has and in which sections it plays.

Listening sits above the grid:

- [Play the clip] plays it on the computer, with its track's sound; a white bar follows playback in the grid.
- [Loop], on by default, keeps it turning until you stop — the square of the song bar, or [[Space]]: it starts again from its beginning, in time, its reverb carried over from one turn to the next. Off, the clip plays once. The same setting applies to the sections, and also shows on the loop pad; leaving the studio stops the loop.
- [With the song] lets you hear it **with the other tracks**: those of the first section where it is placed, failing that of the section chosen in the song grid. That is how a variation is judged — in its context, not on its own. Muted tracks stay silent; its own is always heard.
- [Vary] opens the menu of variations; the chosen variation is **added** to the track as a new clip, and the original stays.

!!! astuce The loop follows your gestures
    While a clip or a section is turning, what you change is heard a fraction of a second later, **without restarting the loop**: a hit switched on, a note dragged, a cell of the grid, a track muted or soloed, a volume adjusted. The sound is computed again a moment after your last gesture and takes the place of the old one at the same bar. Only a change of duration — a doubled clip, a tempo — makes it start again from the beginning.

**The drums are drawn with the mouse**: a click in the grid lights a hit, a second click turns it off; a **right-click** changes its strength — strong, medium, soft —, which the shade of the pad shows: enough to place ghost notes. The grid of a studio kit always shows the kick, the snare, the clap and both hi-hats, even with no hit: enough to add a clap where one is missing. A click on a **row's name** plays its hit, alone. **A synth's notes too**: a click on an empty cell puts an eighth note at that pitch; **dragging to the right** before releasing gives it the length you covered; a click on a note removes it, a right-click changes its strength.

**A note can be dragged too** — a wrong note is fixed without redoing the clip:

| Gesture | Effect |
|---|---|
| drag a note by its body | it moves, in time and in pitch, one step at a time |
| drag its right edge | it gets longer or shorter |
| drag a bar of the velocity strip | its exact strength, from 1 to 100 |
| click a key of the keyboard | the note plays, alone, with the track's sound |

The cursor tells the gesture: a double arrow on the edge of a note, a hand on its body; a golden outline shows where it will go before you release it. Two notes of the same pitch never overlap — the machine would ignore the second —: a note you move or lengthen stops where the next one starts, and cannot be dropped inside another. During playback, a key of the keyboard does not interrupt it: the loop already plays that sound.

**The piano roll, enlarged.** [Enlarge] — or [[F11]] — opens **the clip editor**: a separate window, as large as you like, where the piano roll has all the room. The whole keyboard is there, from C−2 to G8, each note on a row of fixed height; the window opens on the clip's notes. The wheel scrolls in pitch; with [[Shift]], in time; with [[Ctrl]] it zooms the rows, with [[Ctrl+Shift]] the time. The − and + keys, after **Pitches** and **Time**, do the same, and [Show all] fits the whole clip to the width again, its notes in the middle. Dragging a note near an edge scrolls the view; during playback, the view follows the white bar. At the foot of the window, the note under the mouse and its place: “E3 — bar 2, beat 3”.

The editor shows **the clip chosen in the studio** and follows it: change track or clip in the song grid, and it changes with you. What you draw there is in the song; [Undo] and [Redo] — [[Ctrl+Z]], [[Ctrl+Y]] — hold for both windows. [Play the clip], [Loop], [With the song], [Octave −] and [Octave +] are those of the [Notes] tab, on the same setting; [[Space]] plays or stops, [[Esc]] closes the window, which remembers its place and size. A drum clip is drawn there the same way, on taller rows; when the kit has many, they scroll.

**A clip from the Deluge is edited like the others**: the line under the grid recalls it, your edits will go into a new version of the song, and the original stays as it is (see [6. Release](#atelier-ecrire)). The drum clip of a Deluge song shows the rows it carries in that song; to make it play a sound it does not have, go through a new clip.

Below the grid, the track's clips:

- [New clip] makes another one, of the length chosen beside it (one, two, four or eight bars), on the song's progression.
- [Empty clip] opens one with no notes, of the same length, to draw from scratch.
- [Duplicate] makes a copy of it, to edit without touching the original.
- [Double the length] makes it twice as long by repeating its content, up to sixteen bars — the machine's own gesture: four bars become eight, of which you vary the second half.
- [Delete the clip] removes it; the sections that played it fall silent for that track.
- [Clip to MIDI…], in advanced mode, writes the clip to a `.mid` file, off the card; drums go on channel 10.
- [Import a MIDI clip…], in advanced mode, goes the other way: a `.mid` file — a bass line played in the DAW, a beat found elsewhere — becomes a new clip of the chosen track. If it has several tracks, the application asks which one to take (for drums, those on channel 10 are offered first). The file's timing becomes steps, its tempo is ignored: the clip takes the song's, and lasts the whole bars its notes take up, sixteen at most. For drums, each note takes the role the General MIDI drum map gives it — 36 the kick, 38 the snare, 42 the closed hi-hat…; a note with no role is left out, and the status bar says so.
- For a synth, **Pitch**: [Octave −] and [Octave +] move all its notes by an octave — a bass line composed too high comes down in one click.

| For a synth | For drums |
|---|---|
| **rhythm** — the same shape, shifted: anticipations, repeated notes | **ornaments** — ghost notes, hi-hats, percussion; the backbone intact |
| **notes** — the same rhythm, other notes: neighbours, fifth, inversions | **fill** — a roll over the end of the last bar |
| **more** — passing notes, pickups, fills | **light** — no snare and no clap, for an intro or an ending |
| **less** — the strong beats alone, held | **breakdown** — no kick: the tension drops |
| **answer** — the first half kept, the second answers it | **doubled** — hi-hats twice as tight |
| **octave** — octave leaps, or the register moved | **half-time** — the snare on the third beat |
| **ending** — the last bar leads back to the start | **build-up** — a roll that speeds up to the end |
| **alive** — extra notes at 50 %, and a few at 75 %: the line changes from one loop to the next | **alive** — random ghost hits, an open hi-hat one time in two, a pickup every four loops |
| | **FILL roll** — a roll that only plays while FILL is held; the pattern it replaces falls silent meanwhile |

A variation keeps the key and the progression: a note that moves stays in the scale, and a bass's fifth is the one of the chord of the moment.

### Note conditions {#atelier-conditions}

As on the machine, a note need not play at every loop of the clip: that is what keeps a four-bar loop alive through a whole section. The studio writes them into the song, and the computer plays them by the firmware's rules.

- **A probability** — 75 %, 50 %, 25 %: at each loop, the note is drawn at random. Two notes with the same probability, at the same instant, share their draw; when all the notes of an instant are uncertain and their probabilities add up to 100 %, **only one** plays — 30 % and 70 % make an “either, or”.
- **An iteration** — “1 of 2” plays at the first loop, the third, the fifth…; “2 of 2” at the others; “1 of 4” once every four loops: a pickup at the end of a phrase.
- **Fill** — a **Fill** note only plays while you hold the Deluge's FILL button; a **Not fill** note falls silent meanwhile. A roll ready to launch live.

!!! attention The FILL button is set on the machine
    The Deluge's FILL button is SYNC-SCALING, once `SETTINGS` ▸ `COMMUNITY FEATURES` ▸ `Sync Scaling Action` is set to `Fill mode` (`FILL` on the seven-segment display). Out of the box it keeps its sync role, and a fill note never plays — except through the global MIDI command “FILL”, which can be learnt by a controller. When your card says the setting is missing, the studio reminds you as you set a fill.

A note carries only one at a time: that is what a song in the studio's format (c1.2) keeps, and the 1.3 machine reads it as it is. The grid shows them: an uncertain note is smaller and darker, in proportion to its chance of playing; a label gives its condition — “50”, “1/2”, “F” — or, when the cell is too small, a white dot; a dotted gold outline surrounds a fill note, a solid one a “not fill” note. The line under the grid counts the notes that have a condition.

**Setting a condition**, in advanced mode: above the grid, the **Left click** list — normally “Place or remove notes” — offers the conditions. Pick one, then click the notes or hits to mark; a second click on a note that already has it returns it to “Always”. Go back to “Place or remove notes” to draw again. Each condition you set can be undone.

**When listening**, a clip that carries conditions unrolls over enough loops for you to hear them — two for chance, four for a “1 of 4”, eight bars at most — and the loop runs over those; a fill note stays silent, as on the machine without the FILL button. In a section, each clip counts its loops from the start of the section.

### A clip's automation {#atelier-automation}

As on the machine, a synth clip can move one of its sound's settings from one end to the other: a cutoff that opens on a build-up, a volume rising on an intro, a swinging pan. In advanced mode, in the clip's fine settings, the **Automation** row:

- the setting — Cutoff, Resonance, Volume or Pan;
- the shape — **build-up** (from the first value to the second), **fall**, **wave** (up to the middle, then back), **each bar** (the rise starts again each bar), **swing** (from one value to the other on each beat);
- the two values, at the machine's step; the second is offered at the sound's value, the first twenty steps below.

[Set the curve] puts it on the clip — a curve of the same setting is replaced — and you hear it at once, listening following the curve note by note; [Remove the curve] gives the setting back the sound's value. The grid draws it as white steps, its name and values on top; the line under the grid recalls it. A doubled clip doubles its curve.

The written song keeps the curve in the clip, in the machine's format: the value, then one node per sixteenth where it changes. A clip that carries one is not folded down to its shortest loop, since the curve runs over its whole length. Opening a song from the Deluge takes back its clips' curves — in steps as well as interpolated nodes — and the studio plays them; changing one makes the song be rebuilt when it is written.

!!! astuce A build-up in one click
    At the Structure step, choose the section that leads into the chorus, then [Filter build-up]: each synth playing there gets a copy of its clip, as long as the section (sixteen bars at most), whose cutoff opens from twenty steps below the sound's value up to it. The other sections keep their clips; the back arrow undoes it all.

!!! astuce A loop that breathes
    Start from a clip you like, then [Vary] ▸ **alive**: nothing that makes the pattern changes, but the machine adds to it, from one loop to the next, what a drummer would add. And [Vary] ▸ **FILL roll** gives a version to play live: let it run, hold FILL when you want.

### Fine settings, in advanced mode

For drums:

- **Groove**: sampler swing in percent (MPC 54 % to 71 %), “laid-back” playing behind the beat or “ahead” of it; the **Swing** slider adds more freely. [Apply the groove] always starts from the straight pattern: a second click replaces the first groove instead of adding to it. When possible, the status bar gives the equivalent swing setting on the Deluge.
- **Euclidean**: a number of **hits** spread as evenly as possible over a number of **steps**, shifted by the **rotation**; [Add the row] adds it to the clip, repeated over its whole length. On the card, the row gets a percussion sound from your library.

For the chords and the bass of a studio song, **Playing style** chooses how they fill the bar: chords held, in half notes, off-beat, as stabs, charleston; bass on the root, pulsing, off-beat, rolling, in octaves, syncopated, walking, acid. Choosing a style makes a new clip, played that way: compare it with the old one, then place it in a section.

## A track's sound {#atelier-sons}

The [Sound] pane shows the sound of the chosen track, its name and its description.

- [Play the sound] plays it — on the Deluge if listening is set to it, otherwise computed by the computer the way the Deluge computes it; drums play their first clip.
- [Another sound] draws another one in the same style for a synth; for drums, another kit built from your library. The replaced sound is not lost: it joins the list of **sounds tried**, under the buttons — newest first —, and [Take this sound back] gives it back to the track.
- [Choose on the card…] takes a preset or a kit from the card for the track, chosen in the index.
- [Edit the sound…], in advanced mode, opens the sound editor (see [Editing a sound by hand](#atelier-modifier-son)).
- **Volume** sets the track's level in the song, in the machine's steps — from 0 to 50 —, with its value in decibels: the sound's for a synth, the kit's for drums. You hear it at the next listen, it is written with the song, and it **stays the track's** when its sound changes — [Another sound] does not undo a balance you have set. It is the same slider as the track's strip, at the Mix step. A MIDI or CV track, whose sound is elsewhere, has none.
- A MIDI or CV track shows its **channel**, which can be changed here.

**A track that came from the Deluge keeps its sound**: the studio reads it in the song and plays it as it is, at its level. Giving it another sound, from here, makes the song be rebuilt when it is written (see [6. Release](#atelier-ecrire)); its volume and the sounds of its kit are set on the machine.

For the drums of a studio song, **The kit** lists its rows and the sound of each one. [Play the row] plays the chosen row as the kit plays it; if listening on click is set ([Settings](#reglages-ecoute)), choosing it is enough. Don't like a row? [Another sound for the row]: another sound of the same role replaces it — from the same machine first, then from a neighbouring one —, without touching the rest of the kit, and you hear it at once. Looking for *the* right snare? [Choose the sample…], or a double-click on the row, shows all the sounds in your library that can play it, the same machine first: a click plays one, [Use this sound] takes it (see [Building a kit](#construire-kit)). The back arrow, or [[Ctrl+Z]], gives the old one back.

**Variations in the style**: [Suggest 8 variations] offers eight of the track's sound. Each one touches **a single** facet: either a facet drawn again — the timbre, the filter, the envelopes, the movement, the space, the width, the modulations —, or a slider pushed — brighter, darker, dirtier, wider, more space… The rest of the sound does not move, and nothing leaves the genre. A click plays a variation; a double-click, or [Adopt], gives it to the track.

!!! retenir Dirtier means the same sound, dirtier
    Each decision of the sound — the cutoff, the drive, the shape of the LFOs — has its own random draw. Pushing the dirt therefore only changes what depends on it: you get the same sound, dirtier, and not another sound.

## Editing a sound by hand {#atelier-modifier-son}

[Edit the sound…], in advanced mode, opens the editor of the chosen track's sound, a new synth; the sound of a track of the original song belongs to it and is not edited here. The same editor opens from the [Generator](#generer).

Its seven tabs follow the Deluge's menus: **Voice** (engine, play mode, transpose, glide, volume, pan, unison), **Oscillators** (shapes, tuning, levels, pulse width, noise; the modulators in FM), **Filters** (low-pass and high-pass, with their curve), **Envelopes**, **LFO**, **Effects** (reverb, delay, mod FX, saturation, reductions, equaliser) and **Modulation**. Switching to FM turns the filters off, as on the machine.

Each encoder shows the step you would read on the machine, from 0 to 50, and below it **what it is worth on the Deluge**, computed with its firmware's laws: “1.8 s” for a decay of 13, “237 Hz” for a cutoff of 19. An encoder is set by dragging up or down, with the wheel or with the arrow keys; Shift makes the gesture finer, a double-click brings it back to the middle. The envelopes can also be dragged with the mouse, on their curve.

In **Modulation**, each line links a source to a setting, with a depth from −50 to +50 and a polarity; beside it, what the modulation does: “±4.0 octaves”, “±0.34 semitone”. [Add a modulation] creates one, [Remove] takes it away.

!!! retenir At rest, an envelope pulls the setting down
    Without polarity, a source goes from −1 to +1: an envelope is worth −1 at rest and pulls the cutoff below its step. Unipolar, it goes from 0 to 1 and only opens.

[Listen] plays the sound as it is set; with [Listen while adjusting], it plays again a moment after each gesture. Under the tabs, a line sums up what has changed. [Back to the original sound] forgets everything, [Cancel] closes without changing anything, [Keep this sound] gives the sound to the track. Nothing is written to the card: the sound will be, with the song. The track is then marked as edited by hand, and its **variations in the style keep your edits**: each one changes in the edited sound what it would have changed in the generated sound. A setting you turned stays turned by as much; a waveform or a filter type you chose stays, unless the variation is meant to change it (“Another timbre”, “Another filter”); a modulation you added stays, a modulation you removed stays removed. A variation that would no longer change anything — the cutoff already at its maximum for “Brighter” — gives its place to the next one.

## Playing on the Deluge {#atelier-direct}

In the Notes pane, [Play on the Deluge] sends the clip to the machine, looping, on the channel set for the Deluge — the one [MIDI Follow](#midi-follow) follows. The Deluge therefore plays it **in the clip open** on the machine. If it is playing, the clip starts at the beginning of its next loop, locked to its clock; when it is stopped, the clip plays at the song's tempo. Another click on the button stops it.

!!! attention When recording, the clip is written in
    With the machine recording (REC), the notes go into the open clip, as if you were playing them: on the Deluge, first open the clip that should receive them. Nothing else is sent — no setting, no file.

The Deluge must be plugged in and connected ([Connecting](#se-connecter)), and MIDI Follow set up on the machine ([Two settings on the machine](#reglages-machine)).

## 3. Structure {#atelier-structure}

A loop becomes a song when it has sections: a way in, a theme, a breakdown, a way out. At this step, the song grid is used to compose them: a click on a cell makes the track play its next clip, then silence, then the first one again. A **right-click** opens the list of its clips — where they come from, their length — and silence: you choose in one gesture, instead of cycling through them; the last line opens the clip being played on the workbench. A click on a section's header chooses it.

**The chosen section** is set on the workbench: its **name** — which its clips carry on the Deluge — and its **length** in bars, over which its clips loop.

- [Play the section] plays its beginning — eight bars at most —, without the muted tracks; a white bar crosses its column. With [Loop], it keeps turning until you stop.
- [Add a section] adds one after the chosen one, with the same clips; [Duplicate the section] makes its exact copy — length, clips, numbered name —, for you to vary; [Remove the section] removes it.
- The two arrows move it one step in the song.
- [Genre structure] replaces the sections with the genre's, with their variations. Starting from one of your songs, its sections stay, and the genre's are added after them.
- [Filter build-up] prepares a peak in one gesture (see [A clip's automation](#atelier-automation)).

A line sums it all up: the number of sections, of bars, the duration and the tempo. The guide, for its part, offers the genre's structure to a loop of a single section, and a lighter way in and way out to a song where everything plays everywhere: listen, then keep.

## 4. Mix {#atelier-mixer}

The Mix step is a **console**: the song's balance is set **while listening to it**. Start listening to the chosen section — the green pad of the bar, or [[Space]] —: it loops, and what you set is heard without restarting it.

[[figure console | The console of the Mix step, and the guide beside it. | The spectrum ; what each track takes up, from lows to highs ; A strip ; its pan, its send, its level, its meters, M and S ; The send ; to the song's reverb, in the Deluge's steps ; The output ; the headroom, the level in LUFS, the limiter ; The guide ; its five points: settled, to look at, not measured yet]]

**One strip per track**, in its colour. From top to bottom: its name; two small knobs — its **pan**, from left to right, and what it sends to the song's **reverb**, in the Deluge's steps —; its **level fader**, in decibels, flanked by two meters: the peak, which holds for a moment then falls back, and the average level; then [M] and [S], which mute the track or solo it when listening, as in the song grid. A fader or a knob is dragged with the mouse — [[Shift]] for fine steps — or turned with the wheel; a double-click resets it. Dragging a fader makes a single action to undo.

To the right of the tracks, the output, [Master]: its **headroom**, that is, what is taken off the whole mix before the output, its meters, the level in LUFS of what is playing, and what the limiter holds back when it works. A song composed in the studio starts with twelve decibels of headroom; a song opened from the card starts at zero: it sounds the way the machine plays it.

To the left of the console, two panes:

- [Spectrum] shows what each track takes up, from lows to highs, in its colour.
- [Strip] shows the chosen track's pan, then **the settings of its instrument on the Deluge**: a **high-pass** that removes the lows from a track that does not need them, the low and high of its EQ, its **compression**, the **pump** — the track dips on every drum hit, and the kick comes through —, its send to the reverb, its **echo**. A click on a strip's name opens this pane and chooses its track. Advanced mode adds the low and high frequencies, the compressor's ratio, attack and release, the echo time.

!!! retenir The console sets the Deluge
    Every knob of the [Strip] pane is a setting of the sound on the machine, **in the Deluge's steps** — the number its screen shows: 20 on the high-pass here is 20 there; underneath, what it is worth (“20 · 266 Hz”). As long as you leave it alone, it shows what the sound carries, and the sound stays as it is; a double-click brings it back there. Listening renders these settings through the Deluge's own computation, and [Carry the mix over to the Deluge], at the Release step, writes them into the song: what you hear here is what the machine will play.

A setting of the sound **recomputes its track**: its notes stay computed, only its effects are redone, and the loop keeps playing meanwhile — the pane says “The track is being recomputed”, then the sound changes. The level, the pan and the headroom are heard at once.

**The pump** is the Deluge's sidechain: it needs a drum track that has its kit, one row of which triggers the pump. If none does, the studio makes the kick trigger it — when listening as in the written song. With no drums, or while the drums have no kit, the knob is locked, and the pane says why. **The reverb** belongs to the whole song: each track sends its knob into it, and its size is set at the Master step, under “On the Deluge”. On the machine, its return pumps with the sound that sends to it the most: setting that sound's pump also changes the others' reverb.

A **MIDI or CV** track sounds outside the Deluge: its strip only has its level and its pan, which play when listening, with a sound of the style; the pane says so.

In a low window, the strips tighten: they keep their fader, their meters, [M] and [S], and their two knobs are found in the [Strip] pane. When there are many tracks, their strips scroll; the output stays in view.

One section does not tell the whole story: [Whole song], at the top of the workbench — here and at the Master step —, plays the song section after section, from the start of the chosen section. Its tracks are computed once, then the console is set while listening, as for a section — a setting of the sound recomputes its track over the whole song there, which takes longer; [[Space]] stops it. Next to it, "Listening: [Deluge] [File]" chooses what you hear: the machine's output — what the written song will play — or the file, with its master (see the Master step).

### The guide's five points {#atelier-points-mixage}

On entering the step, the guide **measures the mix**: the fullest section of the song, run through the console as it is set, muted tracks left out. It judges five points, in the order a mix is made:

| Point | What it looks at | What it suggests |
|---|---|---|
| **Levels** | the level of each track against the drums: the bass a little below, the chords lower, the melody between the two | a starting balance — every fader, in one action —, or the same with the drums or the melody forward |
| **Placement** | who plays in the centre, who plays on the sides; a track whose two channels cancel out, and which would vanish in mono | spreading the tracks that carry neither the lows nor the lead, a little or a lot |
| **Low end** | two tracks loud at the same time below 120 Hz; a track that carries lows it does not need | a high-pass, in the Deluge's steps, on the track that can do without them, or the pump on the bass |
| **Space** | a mix where nothing resonates, or one that is drowned in reverb | one shared room, light, on what is neither drums nor bass, an echo on the melody — or half as much send |
| **Headroom** | the peak of the mix before the output: above zero, it saturates | turning the whole mix down by what it takes — or up, if it is very low |

Each point to look at has its card, like any finding of the guide. [As it is] and the button of a suggestion — “Balanced”, “A gentle spread” — are compared **while the loop is playing**: the sound changes at once, and nothing is kept. A suggestion that sets a track's sound on the Deluge — a high-pass, a pump, a send — is computed once first; then the loop switches from one to the other without stopping. If nothing is playing, the fullest section starts with the suggestion. The gold button keeps it: the faders and knobs of the console take its values, listening goes on, and the arrow of the bar undoes it in one action. [It's intended] puts the point away, without changing the sound.

After every action — a suggestion kept, a fader dragged, a track muted —, the guide **measures again** by itself, a moment later: the settled point gets its tick, and the ribbon counts — “3 points of 5”. When a finding points at a band of frequencies — the lows two tracks are fighting over —, the [Spectrum] pane draws it, and the track to treat becomes the console's.

!!! retenir Five settled points are not your mix yet
    A mix whose five points are settled stands up: nothing saturates, nothing masks anything, each track has its level and its place. The guide's suggestions are a starting point — the values usually set for each role —, which your ear then adjusts.

## 5. Master {#atelier-masteriser}

Mastering sets **the overall sound of the finished song**: where it is going, at what level, with what colour. Everything here is judged on the **whole song**, not on one section.

**The destination** sets the level to aim for, in **LUFS** — the average level of a song, as the ear perceives it; the closer the figure is to zero, the louder the song:

- [Streaming -14]: streaming platforms bring every song to this level; a louder song is turned down there, and gains nothing.
- [Club -9]: to be played loud, between other songs, at the cost of part of the dynamics.
- [Dynamic -18]: a master that keeps its level swings, for attentive listening.
- [Free]: no target; the level is read, with no verdict.

[Measure the song] computes the whole song — its tracks, kept so that the next measurement is quick, then their mix. Before any measurement, the figures say "to be measured".

Mastering happens in **two panels**, and the one you look at sets **what you hear**:

- [On the Deluge] — "These settings go with the song." What the machine carries for the whole song, in the Deluge's steps. **Glue**: the threshold of its master compressor, which holds the whole song together. **Size**: that of its reverb, which each track sends its [Reverb] knob into. Advanced mode adds the compressor's ratio, attack, release, detection filter and blend, and the reverb's damping and width — its diffusion, in a new song's model. As long as you leave them alone, each knob shows what the song carries. Above, once the song is measured, the peak of the Deluge's output over the whole song: above 0 dBFS, the machine clips. All of this is written into the song with [Carry the mix over to the Deluge]. You hear the machine's output there: what the written song will play.
- [Audio file] — "These settings are only in the exported file." The file's master, and what is measured of it. You hear the file there: what the export will be.

What you hear is repeated at the head of the workbench, at the Mix, Master and Release steps: "Listening: [Deluge] [File]" — the same switch, the same state; the status bar says so when it changes. In advanced mode, two check listenings follow the two panels, for the ear only — nothing of them goes into the song or the file: [Mono], where what cancels out between left and right can be heard, and [Small speaker], as on a phone: in mono, nothing below 150 Hz or above 6 kHz. A second click removes them; leaving the Master step or advanced mode turns them off. At the Idea, Develop and Structure steps, where the switch does not appear, you hear the file. Switching from one listening to the other, from one suggestion to another, or turning a knob makes no click and no jump: the sound fades from one to the other in a fraction of a second.

### The audio file {#atelier-fichier-audio}

The [Audio file] panel first shows what is measured of the file:

- **Level**: the song's level in LUFS, against its target; its **true peak**, the highest point of the signal, which must stay below zero; its **range**, the gap between its quiet passages and its loud ones; when it works, what the **limiter** holds back on average — the price of a pushed level; and the figures from **before** the file's master — what goes into its chain —, next to those after.
- **Balance**: the song's spectrum, from lows to highs; dashed, the slope of a balanced song — or that of your reference song — and, in grey, its tolerance; in gold, the curve of the file's equalizer.
- **Over time**: each section's level against the target — you can see the chorus carries more than the intro; above the target, a streaming platform will turn the song down.
- **What each stage holds back**, while listening: each band's compressor, the glue, the limiter; then the **correlation** of left and right — at +1, the song is mono; below 0, sounds cancel out in mono.

Then the **file master**. It starts from the Deluge's output — [Deluge]: its softened highs, and its saturation when the mix is loud — or from the clean mix — [Clean]: the mix as it is, clearer —, and goes through six modules, in order:

| Module | What it does | Its knobs |
|---|---|---|
| **1. Clean** | removes DC offset and infrasound, which can't be heard but take up headroom; puts the low end in mono | **High-pass**; **Mono low end** |
| **2. Equalize** | four bands: two shelves, two bells | **Low**, **Low mid**, **High mid**, **High**; in advanced mode, their frequencies and the width of the two bells |
| **3. Dynamics** | one compressor per band — low, mid, high —, then the glue of the whole mix | **Low**, **Mid**, **High**, **Glue**; in advanced mode, the two splits |
| **4. Warmth** | a gentle saturation, which thickens and rounds | **Warmth** |
| **5. Width** | narrows or widens, the low end staying in the centre | **Width** |
| **6. Level** | the true-peak limiter, towards the destination | **Level**; in advanced mode, the **Ceiling** |

Once the song is measured, each module says **what the assistant measures and what it suggests** — "side in the bass: 22% · suggested: Mono low end below 120 Hz" — or why there is nothing to do, and takes its mark: a tick if it is settled or has nothing to do, a dot if it is to look at. [Listen] plays its suggestion, on a copy; a second click brings back the song as it is. [Keep] sets it; [Undo] brings it back.

[Suggest a mastering] fills the whole chain from the song's measurement, its destination and — if there is one — the reference song, at the chosen strength: [Light], each correction halfway, no glue or warmth; [Balanced], each correction in full, a little glue; [Strong], stronger corrections, more glue, a little warmth. Without a measurement, the song is measured first. The suggestion is listened to before it is kept: [With] plays it, [As it is] the song — **at matched level**: louder always seems better; the louder of the two is brought down to the other's level — nothing is raised, nothing saturates —, and you hear what it really changes. The matched level only applies here, with "Listening: File": it waits for the suggestion's level to be measured ("measuring its level…") and is measured again when the song changes. Changing the strength makes the suggestion again. [Keep] sets it — a module's suggestion only sets that module's settings —, [Leave] forgets it; [Undo] brings back the previous chain. Opening another song forgets it too.

A setting made at this step starts the measurement again by itself, one second after the last action. A change made elsewhere — a note, a clip, a section — leaves the figures in place, marked "measure again": [Measure the song] redoes them. The measurement leaves out muted tracks, as the finished file will; solo is only for the ear.

[Whole song] plays the song with this master: the output's knobs are set while listening.

In advanced mode, [Reference song…] picks a finished song you like, as an audio file: the status bar says its level, and its balance is drawn in grey behind yours, brought to the same level — it is the shape that is compared, not the loudness. Nothing is copied from it. [No reference] removes it.

### The guide's points {#atelier-points-mastering}

Once the song is measured, the guide judges seven points: one for the Deluge — what the machine will play —, six for the finished file. The file's points are judged on what goes into its master — the Deluge's output, or the clean mix —, and their suggestions only set the file: the song written to the card keeps none of them.

| Point | What it looks at | What it suggests |
|---|---|---|
| **Output** | the peak of the Deluge's output over the whole song: above full scale, the machine clips; below -18 dBFS, the song will sound much quieter there than the others | lowering or raising the whole mix: the headroom, which goes with the song |
| **Low end** | DC offset and infrasound, which can't be heard but take up headroom; stereo bass below 120 Hz, which weakens in mono | cleaning: a high-pass at 25 Hz, the low end in mono below 120 Hz |
| **Colour** | the slope of the spectrum, from lows to highs, against that of a balanced song — or against that of your reference song, if you picked one; a bump in the low mids, between 200 and 500 Hz | a brighter tone, or a darker one — two shelves of the file's equalizer —; the low-mid bell, which takes out half the bump |
| **Dynamics** | the range of each band — low, mid, high — over 400 ms: a band that varies much more than the other two | its compressor, which touches only that band |
| **Width** | what differs between left and right above 120 Hz, and their correlation | widening an almost mono song a little; narrowing a left and a right that have almost nothing in common |
| **Loudness** | the song's level against the target of its destination | “Reach -14 LUFS”: what must be pushed into the limiter to get there, worked out on the whole song |
| **Peaks** | what the limiter holds back: beyond four decibels on average, the attacks are squashed | pushing less, or aiming for a quieter destination |

Until the song is measured, the points wait, and the guide names the button: [Measure the song]. Keeping a suggestion sets the output and the measurement starts again by itself: the settled point gets its tick, and the ribbon says both masterings — “Deluge ready · file -14.1 LUFS”. Changed at another step, the song asks for a new measurement: the points wait again, and the guide says so. [It's intended], for its part, puts a point away without measuring anything again.

“Reach -14 LUFS” is worked out right after the measurement, in the background: about ten seconds for a four-minute song. Kept before that is done, the suggestion sets an estimate, which the next measurement refines.

## 6. Release {#atelier-ecrire}

The last step gives the song its two outputs: a **finished audio file**, to listen to anywhere, and a **Deluge song**, to play on the machine.

### The finished file {#atelier-fichier-fini}

[Export the finished song…] writes the song **mixed and mastered, the way you hear it in the studio**, to a 44.1 kHz WAV file, off the card. It starts by measuring it, if that is not done yet; then its plan states, before writing: the file, **what it contains** — the mix, the Deluge's output or the clean mix, and the audio master modules you have set —, its length, its level in LUFS against the target of its destination, its true peak — and the muted tracks, **which will not be in it**. It is the sound of "Listening: [File]", sample for sample. Solo does not count: it is only for the ear. An assistant's suggestion you are hearing with [With], or have not kept, is not in it either, and the plan says so: [Keep] sets it first. A file that already exists is only replaced after this question.

Two resolutions, to pick in the list next to the button: **WAV 24-bit**, to keep the song, send it, publish it; **WAV 16-bit**, for a CD or a device that reads nothing else — an imperceptible dither replaces the rounding error there.

In advanced mode, a second list writes the song **with its tracks**, one per file next to it (“NAME - Bass.wav”, “NAME - Drums.wav”…): **mixed** — each one through its strip and its returns, without the master: their sum is the mix before the output — or **raw**, as the Deluge plays them, before the console. They are working files for another program, in 32-bit float: nothing clips in them.

The computation runs in the background, and you can keep working; nothing is written to the card. Note conditions play as they do when listening, their chance changing from one section to the next; a fill note stays silent. A MIDI or CV track, whose real sound lives outside the Deluge, plays with a sound of the style.

The song remembers it: under [Release], the ribbon says “audio exported” — or “written and exported”, when it is on the card as well —, and the step carries its tick.

### The Deluge song {#atelier-morceau-deluge}

**Song name** suggests a name — the genre's, or the original song's —, which you change as you like; it is cleaned up for the card, and numbered if already taken.

[Write the song] is the only writing command: it chooses by itself the most faithful way to write what you have done, and **announces it above the button** before you click. In every case, it is a new file in `SONGS`, written after showing you the plan.

| The song | What [Write the song] writes |
|---|---|
| composed in the studio | a **new song**: one Deluge section per project section, each with its clips and its number of repeats, and the complete arrangement for the SONG view |
| opened from the card, with nothing changed | nothing: it is already on the card, as you opened it |
| opened from the card, notes edited or its scale set | an **edited copy**: the original byte for byte, except the edited clips — whatever its firmware |
| opened from the card, tracks, clips or sections added after its own | a **completed version**: the original byte for byte, your edits, plus your additions |
| opened from the card, and changed otherwise — a tempo, a sound, a section removed, moved or inserted before its own | the song **rebuilt** from the project, with its sounds, in a new file; the announcement says why |

In a new song, the synths carry their sound and their volume; the drums, a kit built from your samples, or the one you chose; the MIDI and CV tracks, their channel. The route is that of any [written song](#parcours-morceau): the name, the plan, then the writing. A line then says what was written, and [Show in Songs] opens it on the Songs page. The name it is written under becomes the song's own — the next write suggests it —, and the song joins [the drafts](#atelier-brouillons).

[Carry the mix over to the Deluge] — the box appears as soon as the console has something to give the machine — makes the written song follow the console's mix. Each strip's level and the output's headroom become the track's **volume**, in the machine's steps; its pan, its **pan** — a drum track's too. Every setting of the [Strip] pane is set on the track's sound or kit, the drum row that triggers the pump is armed as when listening, and what “On the Deluge” sets becomes the song's master compressor and reverb. The plan says so track by track — “high-pass 0 → 20, pump 0 → 25”. A song composed in the studio starts with twelve decibels of headroom: without this, the machine would play it twelve decibels louder than the studio, and would saturate. What it doesn't contain, the plan says as well: the audio master — it is only in the exported file — and the level and pan of MIDI and CV tracks. "Listening: [Deluge]" plays what it will play. The project keeps its sounds as they are: the carry-over only touches the written song. A song opened from the card whose mix is to be carried over is **rebuilt**, and the announcement says so; unticked, the box keeps the earlier way of writing — an edited copy or a completed version —, carrying nothing over.

One exception to “a new file”: if the name is that of a song **the studio wrote**, and neither you nor the Deluge has changed it since, the application offers to **replace** it with the new version — [Yes] — rather than write a second one next to it — [No]. The old one is kept in `_BACKUP`, at the root of the card. A song saved on the machine is never replaced.

**The Deluge** panel says where the song will go: on the working copy, it goes up to the machine by itself, a few seconds after the write. [Deluge Live…] opens the machine's window; [Sync] exchanges with it right away.

In advanced mode, [Song to MIDI…] writes the whole song to a `.mid` file, off the card: one track per track, the drums on track 10, the section names as markers.

## Opening a Deluge song, and finishing it {#atelier-completer}

This is the shortest route to a finished song: a loop made on the machine, on the road, which the studio helps you see through. The first door of the Idea step, [Open a Deluge song…] in the [Song] menu, [Open in the studio] on the Songs page and the [Continue a Deluge song] door of the home page all lead there.

The studio opens the song at the Develop step. Its tracks, its clips, **its sounds**, its tempo and its scale become the project's; its chord progression is read from its notes, so that the new clips fit it. The guide reads it at once: it says what catches the ear — a factory scale never set, two notes that rub —, and what would make a song of it: a missing part, variations, a structure. Its clips are edited with the mouse and varied like the others; and tracks, clips and sections can be added. The song you were leaving joins [the drafts](#atelier-brouillons).

At the Release step, [Write the song] then writes a **new version** of it — “Cool1 5” after “Cool1 4” —, in the most faithful way (see [6. Release](#atelier-ecrire)). An edited copy or a completed version contain the original song **byte for byte**, apart from what you changed; the plan details every edit and every addition before writing, and the written file is read back at once: if the original song is not intact in it, nothing is written.

!!! retenir The original song is never rewritten
    The new version is a file next to the old one; load it on the Deluge like any song. In a completed version, the existing sections keep their length and their clips; they receive those of the new tracks, and of a track that played nothing in them. A track that already has its clip there keeps it: in grid layout, the Deluge shows only one per track and per section. Put the new one in a new section — the plan flags each case.

Completing takes a song from firmware 1.2 or later. An older song can be edited — the edited copy is written whatever the firmware —; adding tracks or sections to it makes it be rebuilt, which the announcement says. A rebuilt song does not keep everything the original has, which stays as it is: it has neither its arrangement in arranger mode, nor its audio tracks, nor the sound settings of a single clip — a track keeps those of its first clip —, nor the clips without notes or doubled in a section, nor its modulation effect. The new notes are written in the song's format; the Deluge knows 24 sections at most in firmware 1.3, 12 before.

## The drafts {#atelier-brouillons}

The studio holds only one song at a time, but loses none. Every song it **replaces** — you recompose, you open a Deluge song or another draft — and every song it **writes** to the card is put away on the computer, as it is: its sounds, edited or not, its clips, its sections, the volume of each track.

[Drafts…], in the [Song] menu and at the Idea step, opens the list, newest first: the song's name, its genre, its key and its duration, whether it was written to the card, and when it was put away.

- [Open] — or a double-click — puts the chosen draft back in the studio, at the step where you left it; the song in progress takes its place in the list. The arrows of the song bar undo this gesture too.
- [Delete] erases it from the computer, after a question: it is the only gesture of the studio that cannot be undone.
- [Close] closes the list, changing nothing.

A draft that started from a song on the card and was put away by version 1.1.0 did not have that song's sounds. The studio reads them again from the song when you reopen the draft, with the card present. If the song is no longer there, the writing plan names the tracks whose sound will be replaced.

!!! retenir A draft is not the song on the card
    Reopening a **written** song with [Open a Deluge song…] gives it back as the machine reads it: its tracks and their sounds belong to it, and the studio will write a new version of it. Its draft, though, has remained a studio project: everything in it can still be changed, and [Write the song] offers to replace the written version. The card is never touched by the drafts; deleting them erases no Deluge song.

The drafts live in the application's configuration folder. Forty are kept; beyond that, the oldest go — first those that were neither edited nor written.

## Sounds from other pages {#atelier-venus}

The generator, and the card's presets and kits, join the song with one click:

| Page | Button | What joins the song |
|---|---|---|
| Generator | [Try in the studio] | the generated sound, on the track of its role — a bass to the bass, a pad to the chords —; or the built kit, as the drums |
| Presets | [Use in the studio] | the selected preset, on the track of its category |
| Kits | [Use in the studio] | the selected kit, as the drums |

The studio then comes to the front, in the Sound pane of the Develop step, with the track concerned selected: listen to it in the song. Without a song, the sound is **kept for the next one**: the Idea step says so, and the composition gives it to its part. Nothing is written to the card: the sound will be, with the song.

!!! retenir An old kit is brought to the song's format
    A kit from 2.x firmware sets its sample bounds in milliseconds; the machine ignores those bounds in a song. When writing, the studio converts them into frames, as the Deluge does when loading the kit — before adding the rows it lacks. The kit on the card is not touched.

## Working alongside the machine {#atelier-simultane}

The studio and the Deluge work on the same song in two ways, which complement each other:

1. **Live** — a clip made in the studio goes to the machine with [Play on the Deluge], locked to its bar; when recording, it goes into the open clip. The song grows on the machine itself.
2. **Through the file** — save the song on the Deluge; it reaches the application through [synchronisation](#carte-dans-le-deluge). Open it at the Idea step, work on it with the guide, then [Write the song]: the new version goes back to the card, and loads on the machine.

@partie espace-sons Synths | Sounds | Presets, kits, samples: choosing, listening, tidying — and the generator, to create some

# Presets {#presets page=Synths}

> The card's synth presets: browse them, listen to them, and understand what makes their sound.

## The list {#liste-presets}

Each row is a preset from the `SYNTHS` folder: its **name**, its **folder**, its **category** (deduced from its folder and contents, with its coloured dot), its synthesis **engine** and its **size**. The “Search for a preset…” field filters by name, [All categories] by category. The count is written under the list.

## Overview {#vue-ensemble}

The first tab of the right-hand panel describes the selected preset:

- a one-sentence **description**, then a sheet: engine, polyphony, both oscillators, the filter, the effects, unison, the arpeggiator, the guessed category, the character of the sound, the firmware version that wrote it — and, if there were any, the **repairs made while reading** a damaged file;
- the **waveform** of the sample picked in the “Samples used” list;
- the sound's **spectrum**, which appears after listening;
- **Samples used**: every file the preset reads, and whether it is present — “yes”, or “MISSING” in red.

## Parameters and Modulation {#parametres}

In advanced mode, two more tabs. [Parameters] shows the main settings as knobs, from 0 to 50 as on the Deluge's screen (pan from −25 to +25): volume, filter cutoff and resonance, the two oscillator levels, reverb, delay, modulation effect. Below, the two **envelopes** and the **filter curve**. These knobs are for reading; they don't turn.

[Modulation] lists the **patch cables** — source, destination, depth — and the preset's **assigned knobs** (its `modKnobs`).

## Listening to a preset {#ecouter-preset}

[Listen] plays the preset. The computer **redoes the Deluge's computations** (firmware 1.3): the same waveforms, the same filters, the same effects, at the machine's output level — a sound that would clip there is only brought back under full scale. If the Deluge is connected and the “Play presets on the Deluge” box is ticked in the settings, **the machine** plays: the instrument selected on it takes the preset's filters, envelopes and effects, with its own oscillators (see [Listening on the machine](#ecouter-sur-la-machine)). [Stop] cuts it.

## Using it, varying it {#dupliquer}

- [Use in the studio] gives the preset to the studio's song, on the track of its category — a bass to the bass, a pad to the chords —, or keeps it for the next song (see [Sounds from other pages](#atelier-venus)).
- [Vary in the generator] opens the preset in the [Generator](app:Generator) as a starting point: [Mutate] or [Make 8 variations] draw cousins from it.
- In advanced mode, [Duplicate] saves a copy of the preset **next to the original**, under the name “… copy”, after confirmation.

The original is never rewritten.

## Batch volume {#volume-par-lots}

In advanced mode, [Batch volume…] sets the volume of every preset the list shows **in one go**. The filter is the list: type a search, pick a category, and the batch only covers what is still shown. With several rows selected ([[Ctrl]] or [[Shift]] and a click), it first offers to adjust only those.

The window shows the plan before writing:

- **On** says what the batch adjusts: “The 37 presets shown — category Bass”, or “The 5 chosen presets”.
- [Shift the volume] moves each volume by the **same amount**, in decibels, from −12 to +12: the sounds keep their differences. This is the “once and for all” setting — a whole library goes down, or up, together. [Give the same level], on the contrary, puts every volume at the same level, from 0 to 50 as on the machine's display: the differences disappear. At the very bottom of the field, “as is” changes nothing — for a song, both of its settings start there: you set the synth tracks, and the kits stay as they are.
- The **preview** gives, file by file, the level before and the level after — those that change first — and, where there is one, a note: “hits the maximum” for a sound that cannot go above 50, “automated volume: left alone”, “unreadable file: left alone”. The sentence under the table counts it all.

[Apply] writes. In each file, **only the volume changes**: its value is replaced in the text of the file, after proving that nothing else differs from the original, and the file is read back. Each original is kept **off the card**, in the application's folder. A file that changed between the preview and the write is left as it is, and a box names it. A large batch takes a few seconds: its progress bar has a [Cancel] button. Writing then stops after the current file, and the status bar says how many were rewritten. Songs are only rewritten after a question, “no” by default, that says how many. While the card is syncing, the batch — and its undo — wait until it has finished: the status bar says so. Once written, the batch goes to the Deluge at the next sync, like everything the application writes.

[Undo the last batch], in the same window, puts the originals back once you agree — except the files you have modified since, which stay as they are. Stopped midway too, the undo can be resumed: the same command puts the rest back. The last ten batches of each kind — presets, kits, songs — are kept. [Close] leaves without writing anything.

!!! retenir The machine's level is not a decibel
    The volume goes from 0 to 50, and the loudness follows the square of the level: −6 dB bring a level of 40 down to 28, −12 dB halve it. A preset already at level 50 cannot go any higher, and the preview says so: to keep the differences in a library where many sounds are at the maximum, turn it down rather than up.

!!! pro Songs already saved
    A song carries its own instrument settings, in **each clip**: a batch of presets does not change it — the new volume applies to the presets you load from now on. To set the songs themselves, the Songs page has its own [Batch volume…] (see [Track volume, in batches](#lots-morceaux)), with two settings: synth tracks, kit tracks. It is the **only** command in the application that rewrites a song in place: ten characters for ten in the file's text, proof that nothing else changes, the original kept off the card, and [Undo the last batch] puts it back. The volume of the whole song, that of a kit's rows and an automated volume do not move.

# Kits {#kits page=Kits}

> Drum kits row by row: what each pad plays, and above all what no longer plays.

## The list and the details {#liste-kits}

On the left, the card's kits: name, folder, number of rows, size; the “Search for a kit…” field filters by name. On the right, the selected kit: a sentence sums up its state — “16 rows, all playable”, or how many have no playable sample.

The **Rows** table gives, for each row: its name, its sample, whether it is **present** (“yes”, “MISSING”, or “empty” for a row with no sound), its volume, its decay and its polyphony.

!!! retenir The Deluge gives no warning
    A row whose sample has disappeared stays silent on the machine, without a message. This is where you see it — and the [Health](app:Health#Manquants) page knows how to find it a replacement.

## Listening {#ecouter-kit}

- [Play the row] plays the sample of the selected row. With automatic listening, a click on the row is enough.
- [Play the kit] plays the **test pattern** with the kit's sounds, at 128 BPM. If the Deluge is connected and listening is set to it, the pattern goes **to the machine**: its rows answer from note 36 (C1) upwards.
- [Stop] cuts it.

## The test pattern {#motif-essai}

Under the table, a step grid: one line per row, sixteen steps per bar. [Starting pattern] loads a genre's typical rhythm into it, **limited to the rows the kit has** (KICK, SNARE, HAT…). Click the pads to add or remove hits. A melodic kit, with no drum names, starts from an empty grid on its first rows: the page says so.

- [Use in the studio] makes this kit the drums of the studio's song, or of the next one: it plays the drum clips there, and is written with the song (see [Sounds from other pages](#atelier-venus)).
- In advanced mode, [Pattern as MIDI] writes the pattern to a `.mid` file, wherever you choose, off the card.

## The kits' volume, in batches {#volume-kits}

In advanced mode, [Batch volume…] sets in one go the volume of the kits the list shows, or of the selected rows — the same window, the same preview and the same way back as for presets (see [Batch volume](#volume-par-lots)). It is the **volume of the whole kit** that changes: its rows keep their differences. Worth knowing: [Play the kit] here brings a kit that is too loud back under clipping, so a volume change cannot always be heard in it; on the machine, it applies.

# Samples {#echantillons page=Samples}

> The whole sound library: browse, listen, filter, process, slice, and find a sound by similarity.

[[figure echantillons | The layout of the Samples page. | Actions ; listen, process, slice, similar sounds, send ; Filters ; search, category, length, unused, favourites, missing ; Folders ; the card's tree, a click filters the list ; The list ; a click selects, dragging to the PC copies ; The preview ; waveform, format, rating, favourite, uses]]

## The list {#liste-echantillons}

Each row is a sample on the card. The columns, in order of importance — in a narrow window, the last ones fade away:

| Column | Contents |
|---|---|
| Name | the file name |
| Folder | the last folder of the path (“Kick” rather than the whole path) |
| Category | deduced from the folder; a coloured dot marks it |
| Length | the sound's duration |
| Key | detected by the acoustic analysis |
| Format | **empty when all is normal** (44.1 kHz, 16 bits, mono); otherwise what is out of the ordinary: “48 k”, “24 b”, “stereo” |
| Size | the file's weight |
| Uses | how many presets, kits or songs use it |

A click on a header sorts the column. A click on a row selects the sound and shows it in the preview; [[Ctrl]] or [[Shift]] select several. The count of sounds shown is written under the list.

## Searching and filtering {#filtres}

- The “Search for a sample…” field filters by name; the search starts by itself after a short pause.
- [All categories] keeps only one category; each says how many sounds it holds.
- [All lengths] isolates sounds by length: very short (under half a second), short, medium, long (over ten seconds).
- [Unused] shows only sounds that no preset, kit or song refers to.
- [Favourites] shows only sounds marked as favourites.
- [All tags] keeps only the sounds with one tag; this filter appears as soon as you have put one.
- [Missing] shows only files a preset asks for but that are missing from the card.

## The folder tree {#arbre}

On the left, the sample folder tree, with the number of sounds in each folder. A click on a folder limits the list to its contents; the chosen folder is also where sounds you send to the Deluge from this page will go.

## The preview {#apercu}

At the bottom: the sound's name and path, its **waveform**, and a sheet — length, full format, size, and, if the acoustic analysis has run, tempo, key and category. On the right:

- the **Rating**, from one to five stars;
- the [Favourite] box, used by the [Favourites] filter;
- [On a Deluge pad] puts the sound on the first free pad of the **machine's sample favourites** — the row of pads of its browser, sixteen per bank, sixteen banks; a line then says which. On a sound that is already there, the button becomes [Take off the Deluge pad]. The bank file is rewritten after your go-ahead, the old one kept in `_BACKUP`. Leave the Deluge's sample browser before sending: it rewrites this bank at the slightest pad change. The other way round, the favourites set on the machine become favourites of the application at each scan;
- its **tags** — a tag's cross removes it; type a new one in the “New tag…” field, then [[Enter]] or [Add]: “dark”, “keeper”, “live”… Tags already in use are suggested as you type;
- how many files on the card use it.

!!! retenir Ratings, favourites and tags stay on the computer
    They are kept in the application's index, not on the card: the Deluge doesn't see them, and resetting the index keeps them.

## Listening {#ecouter-echantillon}

[Listen] plays the selected sound; [Stop] cuts it. By default, **a single click in the list** is enough to listen: the [Play the selected sample automatically] box, in Settings ▸ Listening, decides. [[Space]] stops or restarts listening from anywhere, and a click on the waveform plays the sound again from the start. The listening volume is set in the settings; it has no effect on the Deluge.

In advanced mode, [Show in Explorer] opens the sound's folder in Windows Explorer, changing nothing.

## Process… {#traiter}

[Process…], in advanced mode, applies one or more treatments to **every selected sound**. A window offers:

| Treatment | Effect |
|---|---|
| [Mix down to mono] | a single channel: the size is halved, the length doesn't change |
| [Remove DC offset] | re-centres the waveform on zero |
| [Normalise peak to] | raises or lowers the level so the peak reaches the chosen value (−1 dBFS by default) |
| [Trim silence below] | removes silence at the start and end, below the chosen threshold (−60 dB by default) |
| [Fade in and out of] | short fades, to avoid clicks (5 ms by default) |
| [Resample to] | converts to 44,100, 48,000, 32,000 or 22,050 Hz |

[Preview] processes nothing: it computes the **plan**, file by file, and shows it. Nothing is written before you accept it. The treatment then runs in the background.

!!! attention What changes a sound's length
    Resampling and trimming silence change the length of files. Presets that bound this sound in sample frames are **readjusted in the same operation**. But a song is never rewritten: sounds used by a song are therefore **left out** of these two treatments, and the plan says why.

The originals are set aside in the `_BACKUP` folder at the root of the card, byte for byte. On the working copy, this folder stays on the computer and doesn't go to the Deluge.

[Undo a treatment…], next to it, puts these originals back: choose the treatment in the list — its date and number of files —, the application says how many sounds will be put back, then waits for your go-ahead. The version being replaced is first kept in `_BACKUP`; preset bounds shifted by a resampling go back to their original scale.

!!! pro Clipping can't be repaired
    Lowering the level of a clipped sound gives back headroom for mixing; the peaks shaved off at recording time don't come back.

## Slice… {#decouper}

A break, a drum loop, a phrase: [Slice…] turns it into a **kit where each pad plays one slice**. Select **a single** sound, then click.

[[figure boucle | A sliced loop: the cuts on the waveform, one pad per slice. | the cuts, placed on the transients ; one pad per slice, on the same file ; No audio file is duplicated: each row of the kit plays a portion of the loop.]]

The window shows the waveform with its numbered cuts, and sets how they are placed:

- [On the transients] places the cuts where the sound hits. The **Sensitivity** slider finds more or fewer; the [Snap to tempo] box brings the cuts back onto the grid, so a replayed break stays in time.
- [In equal divisions] cuts into equal parts — enough for a well-trimmed loop: four seconds at 120 BPM give sixteen slices of a sixteenth note.
- **Slices** sets their number, up to 32 (16 by default).

The table gives each slice's start, length and frame count. A click on a row, or on the waveform, **plays the slice**; [Listen] plays it again.

Three ways to finish:

- [Write the kit] writes a kit into `KITS`: each row plays its portion of the **same file**. Nothing is duplicated, and nothing takes more space.
- [Export as files…] writes each slice to its own file, in a `SAMPLES/… TRANCHES` folder. It isn't needed to play the slicing on the Deluge, and it doubles the space used: the window says so before writing.
- [Write as a song] writes a new song into `SONGS`: the slices' kit, and a clip that replays the loop slice by slice, each in its place.

[Close] leaves without writing anything.

## Create an instrument… {#instrument}

A folder of notes — a sampled piano, a guitar played note by note — is nothing on the Deluge until a preset plays them. [Create an instrument…] makes a **multisample preset** of it: each sound becomes a range of the keyboard, reaching halfway to the next sound, as the Deluge does when you load a folder on the machine. Choose the folder in the tree — or one of its sounds in the list —, then click. Released, a note dies away in half a second (release 8): a fresh Deluge sound would cut it dead.

Each sound's pitch comes, in this order:

- from a **MIDI number** written in its name, next to the note (“(C#3)_61”);
- from the **note name** (“A1”, “Db4”, “C#3”). Libraries don't all count octaves the same way: the Deluge calls note 60 “C3”, most libraries “C4”. The application listens to a few files to decide, and says so;
- from the file's `smpl` chunk, unless every sound carries the same note there — the Deluge distrusts that, and so does the application;
- from **listening** to the sound.

A **velocity layer** written in the name (“A1-97-127”) becomes a preset of its own: a Deluge range has a top note, not a velocity. Two sounds on the same note: the second is left out, and the window says so.

The window shows each range — the file, its note, where it comes from, how far it goes — and suggests a **name** and a **folder** in `SYNTHS` (`Multi` by default). [Listen] plays the instrument on the computer, one C per octave. [Create the instrument] shows the files to write and waits for your go-ahead; no file is replaced, and the samples are not touched.

## Wavetable… {#table-onde}

In advanced mode, [Wavetable…] draws a **wavetable** from the chosen sound for the Deluge's WAVETABLE engine: one period of the sound, taken sixty-four times from start to end, each over 2,048 points — what the firmware expects. Choose a **held** sound: a pad, a voice, an evolving note; a sound without a clear pitch is refused. The table goes into `SAMPLES/WAVETABLES`, under the name given, after your go-ahead; nothing is replaced.

On the Deluge, choose it for an oscillator of type WAVETABLE, and move through it with its position (OSC ▸ WAVE-INDEX). Start from a sound with a **single** file: on a multisample instrument, the machine puts the table in one range only, and the notes of the others stay silent, without a message. The [Generator](#generateur) uses it too, for the genres that use this engine. Listening on the computer moves through the table as the machine does: the position, its cables included (an envelope, an LFO), glides from one cycle to the next by blending them, and a high note loses the harmonics it cannot carry. Reading within a cycle remains an approximation of the firmware's.

## Similar sounds {#sons-proches}

Across thousands of samples, name and folder are no longer enough. Select a sound, click [Similar sounds]: the list now only shows what **resembles** it, from closest to furthest, with a **Closeness** column in percent. The button becomes [Full list], which brings back the whole list.

The comparison uses eight measurements taken by the acoustic analysis: brightness, low and high content, spectral spread, noisiness, peak-to-average ratio, attack time. Neighbours often come from another folder, and that is intended: a kick finds toms, a snare finds rimshots. It is what sounds alike to the ear, not what is filed together.

!!! attention Acoustic analysis is required
    A sound without acoustic measurements can't be compared: the application says so. Tick “Acoustic analysis” in the settings, then scan again.

## From the PC to the Deluge, and back {#envoyer-depuis-echantillons}

[Send to the Deluge…] picks files on the computer and puts them on the card, **in the folder chosen in the tree**. The plan is shown before anything is copied (see [Exchanging files](#echanges)).

The other way round, **drag rows from the list** to Explorer or to your music software: they receive a copy. The card is not touched.

# Generator {#generateur page=Generator}

> Make synth presets and drum kits, by musical genre or at random, listen to them, then keep the ones you like.

[[figure generateur | The layout of the “Synth preset” tab. | Actions ; generate, random, listen, save, try in the studio ; Settings ; genre, role of the sound — in advanced mode, engine, seed, six sliders ; The sound ; description, waveform, spectrum, settings ; Variations ; eight variations, the history, the morph]]

The page has two tabs: [Synth preset] and [Drum kit]. The header buttons follow the tab: the preset's, or the kit's.

## Choosing a genre and a role {#genre-role}

On the left, **twenty-two genres**, each a pad in its colour: Acid, Ambient, Berlin school, Boards of Canada, Deep house, Detroit, Downtempo, Drum and bass, Dubstep, Electro, Funk, Hardcore, House, IDM, Industrial, Jungle, Lo-fi, Minimal, Psytrance, Synthwave, Techno, Trance. Each one's tooltip describes its character and tempo range.

Below:

- **Role of the sound** — what the sound must do in a song: Bass, Lead, Pad, Pluck, Keys, Stab, FX, Drone, Arpeggio, Bell. A bass isn't set up like a pad.
- In advanced mode, **Engine** — [Chosen by the genre], which gives the most characteristic sounds, or Subtractive, FM, Ring mod.
- In advanced mode too, **Seed** — the seed of the sound shown, the number that makes it reproducible: two generations with the same seed and the same settings give **exactly** the same sound. Type one, then [[Enter]]: the generator makes that very sound again.

In advanced mode, **six sliders** steer the result: **Brightness** (the filter), **Movement** (LFOs and modulation envelope), **Space** (reverb and delay), **Dirt** (distortion, resonance, bit reduction), **Width** (unison, detune, chorus) and **Complexity** (the number of modulations). They steer the next sound, and **touch up the sound shown** when the generator made it: same seed, same genre, only the settings that slider controls move.

The settings on the left **follow the sound shown**: an adopted variation, a sound recalled from the history or drawn with [Random] puts its genre, role, seed and sliders back there.

## Generating and listening {#generer}

- [Generate] makes **another sound** of the chosen genre and role, under a new seed, at every click. Nothing is written to the card yet.
- [Random] draws a genre, a role and sliders, then generates.
- [Mutate], in advanced mode, starts from the current sound and changes a few settings: a way to explore around an idea you like.
- [Listen] plays the sound — computed by the computer, or by the Deluge if it is connected and listening is set to it.
- [Edit the sound…], in advanced mode, opens the editor of the current sound: each setting by hand, at the machine's step and in plain terms (see [Editing a sound by hand](#atelier-modifier-son)). The edited sound joins the history.

In the middle, the resulting sound: its name and description, its waveform and spectrum; in advanced mode, its **resulting settings** as knobs, its amplitude envelope and filter curve.

!!! retenir A generated preset makes a sound
    A silent oscillator, a closed filter, an envelope with neither attack nor sustain are caught before writing.

!!! retenir Listening on the computer redoes the Deluge's computations
    Waveforms, filters, saturation, FM, effects, reverb and levels: the computer repeats, stage by stage, what the machine's firmware (1.3) computes. A decay of 13 lasts 1.8 seconds here as on the Deluge, a bass with a closed filter stays dark, a pushed sound saturates at the same point. LFO 1 runs on from one note to the next, as on the machine, and glide follows the frequency. The SVF filter, the tape warble and the song's master compressor are the firmware's own. So is sample time-stretching (Pitch/Speed set to "Independent", or Speed set): two play heads crossfaded into each other, lined up on the waveform; the machine draws its hops at random, so they do not fall in the same places here. So is the arpeggiator, with its community features — rhythms, sequence length, ratchets, chords in the song's scale, probabilities, spreads, free rate: with the lock on ("Randomizer Lock"), its draws are the ones the machine wrote into the file, note for note; without it, they fall elsewhere. Sample playback, which is simpler, remains approximate; to hear it exactly, have the machine play it: [Try in the studio], then write the song.

## Touching up, keeping {#retoucher}

Under the sound's name, **Touch up**: five pairs of pads, one per slider — Brightness, Dirt, Space, Width, Movement. The **−** pad and the **+** pad push the slider by a fifth of its travel: *darker* or *brighter*, *cleaner* or *dirtier*, *drier* or *more space*, *narrower* or *wider*, *more static* or *more movement*. It is **the same sound**: each of the generator's decisions has its own draw, and only the settings that slider controls move. A sound edited by hand keeps its edits. Each touch-up joins the history, with its name: “ORAGE SUB · Darker”.

The pads only light up for a sound the generator made: a preset from the card, a morph or a mutation has no settings to redo — [Edit the sound…] touches them up by hand.

In advanced mode, **Keep when generating**: eight pads, one per aspect of the sound — [Engine], [Timbre], [Filter], [Envelopes], [Movement], [Width], [Space], [Modulation]. A lit pad stays when [Generate] draws another sound: keep the filter and envelopes of a bass that sounds right, and scroll through the timbres.

!!! astuce Find, then refine
    [Generate] until a sound catches you; light up what you like (the timbre, the envelopes) and generate again; then the **Touch up** pads to set it by ear, and [Make 8 variations] to explore around it.

## Variations, history, morph {#variations}

On the right:

- [Make 8 variations] creates eight cousins of the current sound. **One click** on a variation plays it, **a double-click** adopts it. For a sound from the generator, these are variations **in the style**: each one draws a single aspect again (“Another filter”, “Other envelopes”) or pushes a single slider (“Dirtier”), without leaving the genre or the role, and keeps the edits made by hand. For a sound from elsewhere, each variation shifts all its settings a little.
- **History**: every generated sound piles up there; a double-click brings it back.
- In advanced mode, **Morph**: pick a sound in the history, set the slider — the current sound on the left, the chosen sound on the right — then click [Morph]. Continuous settings blend according to the amount; clear-cut choices, like waveforms, switch over halfway.
- In advanced mode, [Generate a batch into a folder…] makes up to 64 presets of the chosen genre at once and writes them into a subfolder of `SYNTHS`.

## Keeping a sound {#enregistrer-preset}

[Save to SYNTHS] asks for a **name** — cleaned up for the card — then a **subfolder** of `SYNTHS` (“Generated” by default; empty for the root of `SYNTHS`). If a file already has that name, the application asks before replacing it — and, with the settings' safeguard, keeps a `.bak` copy of the old one.

[Try in the studio] gives the sound to the studio's song, on the track of its role — the bass for a bass, the chords for a pad —, or to the next song if there is none: you hear it **in context**, and its variations stay in the style (see [Sounds from other pages](#atelier-venus)).

## Building a kit {#construire-kit}

The [Drum kit] tab assembles a kit **from your samples**. The kit is built around a machine or a bank from your library — a 909, a Linndrum, an artist kit —, chosen according to the genre; roles it lacks are filled in from elsewhere. Each row is set up the way the Deluge creates one: the sample played to the end and velocity-sensitive; volume and pan follow the kits on the card, toms fanned out.

- **Genre** steers the choice of sounds: a techno kick doesn't sound like a funk kick.
- **Kit name** is the name of the file written into `KITS`.
- In advanced mode, **Seed**: same seed, same kit.
- In advanced mode, **Preferred folder**, optional, limits the search to one folder of the card, for instance `SAMPLES/Artists/…`.
- **Rows**: one pad per role — [Kick], [Snare], [HatC], [HatO], [Clap], [Rim], [TomL], [TomM], [TomH], [Crash], [Ride], [Shaker], then the percussion [China], [ConL], [ConM], [ConH], [Cowbell], [Block], [Claves], [Tambourine], [Guiro], [Timpany]. Those the genre suggests light up when you choose it; light up or switch off the others as you like — a house kit with no tom, a lo-fi kit with a tambourine. A role your library has no sample for stays off. [The genre's] goes back to the suggested rows. The kit orders the lit rows in the genre's order, the kick at the bottom.

[Build the kit] assembles it — nothing is written yet. [Play the kit] plays its rows one after the other. Don't like a row? Pick it in the list, then [Another sound]: another sound of the same role replaces it, from the same machine first, then from a neighbouring one. Or [Choose the sample…] (or a double-click on the row): the list of **all** the sounds in your library that can play it, those of the same machine first, then those that suit the genre. **A click plays one**; a filter narrows the list by name or machine; [Use this sound] puts it on the row — its name, volume and pan follow its role. [Save to KITS] writes it into `KITS` under the kit's name; if the name is already taken, the application asks before replacing the file. [Try in the studio] makes it the drums of the studio's song, or of the next one.

!!! attention The kit draws on the index
    Without a scan of the card, the kit builder finds no samples. Run [Scan card], on the home page, first.

@partie espace-deluge Songs | The Deluge | Its songs, the health of its card, its connections — and the machine at the end of the USB cable

# Songs {#morceaux page=Songs}

> What each song holds, what it depends on, and what it is missing — to listen to, and to continue in the studio.

!!! retenir A page that touches a song in one way only
    A preset can be regenerated, a sample downloaded again; a song is work. Only one command on this page writes to a song file: [Batch volume…], in advanced mode, which replaces its **track volumes only**, after proving that nothing else changes, the original kept off the card (see [Batch volume](#volume-par-lots)). Its exports write **elsewhere**, wherever you choose.

## The list and the sheet {#liste-morceaux}

On the left, the songs: name, tempo, number of clips, notes, bars; the “Search for a song…” field filters by name. On the right, the selected song: a **thumbnail** in colour, the one from the machine's Song view, and a sheet — tempo, scale, session and arrangement clips, notes, longest clip, sections, instruments, density in notes per bar, swing, firmware.

## Clips, Instruments, Samples {#onglets-morceaux}

| Tab | What it lists |
|---|---|
| [Clips] | each clip: its name, its preset, its length in bars, its number of notes, its section |
| [Instruments] | each instrument — synth, kit, MIDI, CV, audio —, its name, its folder, and whether it is **present** on the card |
| [Samples] | each audio file the song depends on, and whether it is present |

A preset or sample marked “MISSING” will leave the song silent in places on the machine.

## Listening {#ecouter-morceau}

- [Play the song] computes the whole song on the computer, along its arrangement — or its sections in order, repeated as many times as the song says — with each clip's own sounds and settings, and plays it **while the rest is being computed**: the beginning sounds after a second or two, and the rest catches up before playback reaches it. With Windows' fallback output (the one that plays a whole file), you have to wait for the end of the computation: about a quarter of a minute for a three-minute song.
- In the [Clips] tab, [Play the clip] plays the chosen clip over its whole loop, the way the machine plays it; double-clicking a clip does the same, and so does [[Space]].
- [Stop] stops the playback, and the computation if it is still running.

The listening is the studio's, checked against track exports from the machine. MIDI, CV and audio tracks don't sound here: only the Deluge plays them. Nothing is written to the card.

## Track volume, in batches {#lots-morceaux}

In advanced mode, [Batch volume…] sets at once the volume of the **synth tracks** and the **kit tracks** of the songs the list shows — or of the selected rows —, each with its own setting: the same window, the same preview and the same way back as for presets (see [Batch volume](#volume-par-lots)). The song is rewritten **in place**: only its track volumes change, in each clip that plays the instrument.

## Open in the studio {#morceau-atelier}

[Open in the studio] opens the selected song in the [studio](#atelier-completer): its tracks, its clips, its sounds and its sections become the project's; the guide says what catches the ear, you edit, and you add tracks, clips and sections. The studio then writes a new version, alongside: the selected song stays as it is.

## Exporting {#exporter-morceau}

These exports belong to advanced mode.

- [Clip as MIDI] writes the clip selected in the Clips tab to a `.mid` file.
- [Song as MIDI] writes the whole song to a single MIDI file, **one track per clip**, drums on the percussion channel. All tracks start at the beginning: the Deluge's clips are loops of the session grid, and the file can't know when each one is launched.
- [Collect…] copies into a folder of your choice the song, **the presets it names and the samples they read**, with their original folder tree. The resulting folder is shaped like a card: copied to the root of another, the song plays there as is. The full list is shown before the first copy, and anything missing is reported.
- [HTML report] saves a sheet of the song as a web page: figures, clips, instruments, missing samples.
- [Show in Explorer] opens the song's folder.

!!! pro Archiving a finished song
    [Collect…] is the right way to put a song in a safe place or to give it away: nothing is forgotten, not even the sample filed elsewhere that a preset asks for.

# Card health {#sante page=Health}

> What is wrong with the card, and how to repair it — always showing the plan first.

## Diagnosing {#diagnostiquer}

[Diagnose] looks for problems in the index already built: it **doesn't reread the card** and takes under a second. It starts by itself on the first visit. A diagnosis only makes sense after a scan: without an index there is nothing to judge.

The result shows in the [Report] tab: the **score out of 100**, a verdict, the list of **problems** sorted by severity, and the **details** of the one you select — what it means, the files concerned, and how to fix it.

[[figure sante | The health score, and what its colour says on the home page. | 90 and above ; card in very good shape ; 70 to 89 ; a few things to keep an eye on ; 40 to 69 ; a card that needs a clean-up ; under 40 ; needs a serious tidy-up]]

The score starts at 100 and loses **5 points per kind of error** and **2 per kind of warning**: it counts categories of defects, not files. Three hundred junk files are a single problem to solve, not three hundred.

## What the diagnosis can find {#controles}

| Problem | Severity | Automatic fix |
|---|---|---|
| Standard folders missing | error | yes: create them |
| Several firmware files at the root | error | — |
| Samples referenced but missing | error | yes: relink to the replacement with the same name |
| Unreadable XML files | error | — |
| Low free space | warning | — |
| Duplicate samples | warning | yes: keep only one |
| XML files repaired when read | warning | — |
| Problematic file names | warning | yes: rename |
| Paths too long (over 200 characters) | warning | — |
| Clipped samples | warning | yes: give back headroom |
| DC offset | warning | yes: remove it |
| Silent samples | warning | — |
| Junk files (`._*`, `.DS_Store`, `Thumbs.db`…) | warning | yes: delete them |
| No backup | warning | — |
| Samples never used | information | yes: archive them into `_UNUSED` |
| Unusual sample rates | information | yes: convert to 44.1 kHz |
| Very large samples (over 20 MiB) | information | — |
| Stereo drums | information | yes: turn to mono |
| Very deep folder tree (over 8 levels) | information | — |
| Non-audio files in `SAMPLES` | information | — |
| Empty folders | information | yes: delete them |

An XML file with several roots is normal in older firmware: it is not reported. The clipping, DC offset and silence checks require the acoustic analysis.

## Fixing automatically {#corriger}

In the report, **tick** the problems to fix — only those that can be fixed have a box —, then [Fix automatically]. The **exact plan** is shown: every file, every operation, in red what deletes. Nothing is done before your consent.

The order of operations is dictated by caution: broken references are repaired **before** any archiving, because a sample looks unused precisely when the reference pointing to it is broken.

In advanced mode, [Export the report] saves the diagnosis as an HTML page, wherever you choose.

## Duplicates {#doublons}

Groups of **strictly identical** files, checked byte by byte — a partial fingerprint isn't enough: it once declared identical files that differed. The table gives each group, its files and the space wasted.

[Copy to keep] decides which one to keep: [Shortest path], the longest, [Most used], the oldest or the newest. [Delete duplicates] first shows the exact list of files to delete; presets that referred to a duplicate are redirected to the copy kept.

## Missing {#manquants}

Samples a preset, kit or song asks for but that are missing from the card — with who asks for them.

- [Find replacements] looks on the card for files that could replace them, by name, size and fingerprint. Nothing is changed.
- [Relink automatically] fixes the presets so they point to the replacement found — **only** when it has exactly the same file name: redirecting to a similar name would be a gamble, not a repair. A `.bak` copy stays next to each changed file.

## Unused {#inutilises}

Samples no file on the card refers to, with their length and size. It is not a defect: a library keeps sounds in reserve. [Archive into _UNUSED] **moves** them into an `_UNUSED` folder at the root of the card; nothing is deleted, everything can be recovered.

What the Deluge records itself — `SAMPLES/RECORD`, `SAMPLES/RESAMPLE`, `SAMPLES/CLIPS`, `SAMPLES/EXPORTS` — is referred to by no preset, and yet these are your takes: these folders stay out of the list and out of the archiving.

## Backups {#sauvegardes}

A backup copies the card into the **backups folder** (Settings ▸ Write safety), into a dated subfolder.

- By default it copies the **songs, presets and kits**, with the machine's settings and favourites (the `SETTINGS` folder of firmware 1.3): a few megabytes, under a second — so you can back up often.
- [Include the samples] adds the sounds: over a gigabyte on a well-filled card, best kept for full backups.
- [Compress as .zip] packs it into an archive, slower to write, much smaller.

[Back up now] creates it. In the table — date, label, number of files, size — pick a backup, then:

- [Compare] shows what has changed since: files modified, added, removed;
- [Restore] puts the backup's files back on the card. The number of files replaced is announced first, and their current versions are set aside in a “before restoration” backup.

!!! attention Restoring overwrites
    It is the only action on the page that replaces the card's files with others. It asks for confirmation and keeps the replaced versions — but check with [Compare] first.

!!! pro Two backups, two uses
    These dated backups are made **by the application**. The “card backup” declared in Settings ▸ Deluge card is something else: your full copy of the card, which the application reads without ever writing to it, and updates on request (see [The card backup](#sauvegarde-carte)).

# MIDI hub {#hub page=Hub}

> The computer at the centre: your keyboards and control surfaces play the Deluge, the DAW joins in, and one glance tells who plays what.

The Deluge has a single USB socket: linked to the computer, it can no longer take a keyboard. The hub passes things on — what arrives from a MIDI input leaves through an output —, and it does so as long as the application is open, whatever page is shown. [[Ctrl+M]] opens the page; the “Hub” chip, in the status bar, tells everywhere how many patches are passing, and takes you there in one click.

!!! retenir Nothing is written, nothing is played without you
    The hub touches neither the card nor the Deluge's settings. It only opens the ports of its patches, and only relays what your devices send. SysEx does not go through it: the Deluge's stays the application's own conversation with it.

## The grid {#hub-grille}

Each **source** is a row: a keyboard, a control surface, the Deluge itself — what its MIDI tracks play, its clock, the settings it sends back —, a port coming from the DAW. Each **destination** is a column: the Deluge, the Windows synth — a way to try things with nothing plugged in —, a port to the DAW, another device. Each port's LED has its colour: gold for the Deluge, cyan for a keyboard or a surface, pink for a virtual port, purple for the Windows synth; a plain ring, and the device is unplugged.

An unlit pad where they cross: click, and the row is **patched** to the column. A lit pad: click to select it, and the panel below sets it; a right-click turns it off or removes it. The pad shows its target: **A** for the instrument selected on the Deluge, **T2** for its track 2, a number for a forced channel, **=** for the original channel.

| Pad | What it says |
|---|---|
| filled, in the page's colour | active; it flashes when a message goes through |
| outlined, dark | turned off: it keeps its place, nothing goes through |
| dashed amber | waiting: a device unplugged, the hub stopped, or a target the Deluge has not set |
| red, marked “!” | its source ran away: a MIDI loop, cut automatically |

A keyboard plugged in, and still patched to nothing? The page offers it: [Patch to the Deluge] links it to the instrument you are looking at on the machine. If the Deluge is at the end of the cable without being connected, [Connect the Deluge] opens its ports, like its chip in the top bar.

[Hub running], in the header, stops and restarts the lot: stopped, the ports are given back to the other programs and the patches stay in place. [All notes off] releases what the hub holds and asks every output for silence. The patches are remembered from one session to the next: a keyboard plugged back in finds its own again, and the status bar says so.

!!! retenir No stuck note
    The hub knows which notes it let through. Turning a patch off, setting it with a key held down, unplugging a keyboard or quitting the application releases those notes, where they went — and the pedal, and the bend.

## Playing the Deluge from a keyboard {#hub-deluge}

A patch to the Deluge arrives on a **target** of its MIDI Follow mode. The “Arrives on” list offers them, with the channel the machine gave them — read from its card, in `SETTINGS/MIDIFollow.XML`.

- **The selected instrument — MIDI Follow A**: the Deluge plays the instrument of the clip you are in. Change clip on the machine, and the keyboard follows. A kit answers from note 36 upwards (Kit Root Note). It is the default choice; it needs the MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel A setting, the one from [Two settings on the machine](#reglages-machine).
- **A track** (firmware 1.3): MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel Track 1 to 16 gives a channel to a track of the song; what arrives on that channel goes to **that** track, whichever one you are looking at. Two surfaces can thus play two tracks at once — a keyboard on the bass, pads on the kit. A track with no channel on the machine leaves the patch waiting, and the panel says what to set. The simple level only shows the tracks already set; the advanced mode shows them all.
- **A channel**: the original one, or a forced channel from 1 to 16 — for a Deluge track that has learnt its own channel, or for any other device.

[Octave −] and [Octave +] transpose what goes through; the [Active] box turns the patch off without removing it; [Remove the patch] removes it.

!!! astuce The Deluge changes channel? The patch follows
    The targets are read again from the card at every synchronisation: change Channel A on the machine, and the hub sends on the new channel — a held note is first released on the old one.

## Fine-tuning a patch {#hub-reglages}

In advanced mode, the panel shows the rest:

| Setting | What it does |
|---|---|
| Listens to | all the source's channels, or a single one |
| Keys | the range of the keyboard let through: the bottom to one destination, the top to another |
| The semitone counter | the fine transposition, from −60 to +60 |
| [Notes] | the keys, with their velocity |
| [Bend and pressure] | the pitch bend wheel, the pressure per channel and per key |
| [Controllers] | knobs, faders, pedal, modulation wheel |
| [Programs] | program changes — closed by default |
| [Clock and transport] | the clock, start, stop, position — closed by default |

**The knobs of a control surface** can be laid on the Deluge's settings. Click [Learn a knob], turn a knob: it enters the table, and the list on its line offers the settings MIDI Follow drives — filter frequency, resonance, attack… —, read from the [controller table](#midi-follow) of your card. The hub then translates the number the surface sends into the one the Deluge expects. [Forget this knob] removes the selected line.

!!! attention The machine's Takeover setting
    In **Pickup** or **Scale**, the Deluge ignores a knob until it has “caught up” with the setting's value: turn it until it crosses it. That is the machine's behaviour, meant to avoid jumps.

## What goes through {#hub-moniteur}

In advanced mode, the monitor writes each message as it passes: its source, what it is, and how many patches relayed it — “nowhere” means it arrived without finding an output. Below, the **delay** measured between a message's arrival and its departure: a few hundredths of a millisecond as a rule. [Clear the monitor] wipes the lines.

!!! pro A MIDI loop is cut automatically
    A device or a port that sends back what it receives makes a message go round in circles. A source that puts out more than 4,000 messages per second, or repeats the same note more than 64 times within the second, is cut: its pad turns red. Undo the loop, then [Restore the source].

## With the DAW {#hub-daw}

Under Windows 11, MIDI ports are shared: your DAW can open the keyboard and the Deluge at the same time as the hub. The simplest is therefore often to let the DAW play the Deluge itself (see [Play together](#daw-ensemble)), while the hub links the keyboard to the machine.

For the hub to talk to the DAW — to choose from here what it receives, to send it what the Deluge plays —, you need a **virtual port**: a pair of loopback ports, created by the “MIDI Settings” application — it comes with the Windows MIDI Services tools, to be installed from Microsoft's site — or by loopMIDI. They show up in the grid under their name, with the pink LED. Patch the keyboard to one, choose it as an input in the DAW; what the DAW sends to the other shows up as a row, to patch to the Deluge.

!!! attention One keyboard, two paths
    If the DAW opens the keyboard itself **and** sends its notes on to the Deluge while the hub sends them there too, every note arrives twice. Keep a single path: turn off the hub's patch, or the keyboard's input in the DAW.

!!! attention The clock
    The DAW's clock reaches the Deluge better directly than through the hub, which adds its jitter to every tick. The [Clock and transport] box mostly serves to pass the **Deluge's** clock on to a virtual port.

# DAW {#daw page=Daw}

> The bridge between the Deluge and your music software: a song goes to the DAW, a DAW project comes back as a song, and the DAW plays the Deluge's sounds live.

!!! retenir Nothing is replaced
    The export writes a **new** folder on the PC. The import and the copy for playing live write **new** files in SONGS, after the plan and your consent. An existing song is never modified.

## To the DAW {#daw-vers}

Choose a song on the left: the sheet says what the DAW will receive — tempo, tracks, clips, notes, sections, and whether the arrangement is **the song's own** or **derived from the sections**, played in order and repeated as many times as the song says.

| Box | What it writes |
|---|---|
| [Ableton Live — an .als set ready to open] | a Live set: one MIDI track per track of the song, one scene per section, the whole arrangement, the markers, the tempo and the audio tracks. It is built from the files of **your** Live (found automatically); without Live on the PC, the box is greyed out. the set follows the **edition** of your Live, which the page shows under the boxes: Lite 8 tracks and 16 scenes, Intro 16 and 16, Standard and Suite without limit (Ableton's table). Beyond that, note tracks come first, audio tracks take the free places, the others stay in the folder — this is reported |
| [MIDI — every DAW] | a `.mid` file: tempo, section markers, one track per track of the song, the drums on channel 10, each kit sound on its General MIDI note (kick 36, snare 38…) |
| [DAWproject — Bitwig Studio, Studio One, Cubase] | a `.dawproject` project: tracks, looping clips, arrangement, scenes, markers, audio tracks |
| [Reaper] | an `.rpp` project: tracks, looping MIDI items, markers, audio tracks |
| [Include the Deluge's track export] | the WAVs the machine wrote itself (SELECT ▸ Export Audio ▸ Export Tracks), in “Deluge tracks”: the most faithful rendering there is |
| [Render each track on the computer] | advanced mode: one audio track per synth and per kit, computed by the listening that is faithful to the Deluge, all aligned to the start of the song |

[Export for the DAW…] asks for a folder on the PC and writes “*song* — for the DAW” in it, with a `README.txt` that says how to open it in each DAW. [Show in Explorer] opens that folder.

!!! pro In Ableton Live
    Open the `.als` set: the tracks carry the song's names and colours, the scenes its sections, the arrangement its running order. The tracks have no instrument: put yours on them, or play them on the Deluge (see [Play together](#daw-ensemble)). Live does not publish the format: the application does not invent it, it starts from the files your Live installed, and each set is checked by reading it back.

## From the DAW {#daw-depuis}

[Open a project…] reads a MIDI file (`.mid`), an Ableton Live set (`.als`, from Live 8 to Live 12), a DAWproject or a Reaper project (`.rpp`). The table suggests what each track becomes; change it row by row:

- **Synth — a role**: a synth with a sound generated for that role (bass, lead, pad…), guessed from the track's name, its range and its chords;
- **Drum kit**: a kit built in your library from the General MIDI notes played — suggested for channel 10, a drum name, or a drum-like part;
- **MIDI track**: a Deluge track that will play an external device on that channel;
- **Leave out**.

The new song's **sections** follow the project's arrangement, cut at its markers — or its scenes, if you choose so. A long section is cut into slices of 8 bars (adjustable in advanced mode, with the style of the generated sounds): the clips keep the machine's size, and since the written song chains its sections in its arrangement, the running order does not change. Each clip is folded to its shortest loop; twelve sections at most.

[Write the song…] asks for a name, shows the plan, then writes a **new** song in SONGS.

!!! attention Two overlapping notes
    On a given row, the machine ignores a note that starts before the previous one ends: the import shortens the first rather than lose the second. A note outside the loop of a Live clip is not taken — Live does not play it either.

## Play together {#daw-ensemble}

Each Deluge track can **listen** to a MIDI channel: what the DAW sends there, it plays with its own sound. Choose a song: the table suggests one channel per synth and per kit — 10 for the drums, each kit sound on its General MIDI note, the same as the export. The MIDI Follow channels set on your machine are avoided. Change a channel in the list; unticked, [Keep the channels already set] gives each track a free one.

[Write the copy…] shows the plan, then writes “*song* DAW” in SONGS: the original song, byte for byte, plus these listening settings. Load it on the Deluge.

The list at the bottom says the rest, step by step, for Ableton Live or another DAW: the clock — on the Deluge, SETTINGS ▸ MIDI ▸ Clock ▸ Input to follow the DAW, Output to lead it — then, in the DAW, one MIDI track per track of the table, going out to the Deluge on the channel shown.

!!! pro A Live set already set up
    Then export the copy itself ([To the DAW](#daw-vers), Ableton Live format): each track whose sound listens to a channel on the Deluge already goes out to it, on that channel — Live's “MIDI To” is done. Load the copy on the machine, open the set: Live plays it. A kit sound you had learned yourself on another note keeps its note, in the copy as in the export. Checked with Live 12 Lite on Windows 11; elsewhere, if Live does not find the output, choose “Deluge” by hand.

!!! attention The clock on Windows 11
    With firmware 1.3, the Deluge plays the DAW's notes there, but does not follow its clock: the Windows MIDI driver sends it in a form this firmware discards (measured on 9 November 2026; a firmware fix has been written and checked on the machine). Let the Deluge lead: SETTINGS ▸ MIDI ▸ Clock ▸ Output ON; in Live, tick Sync on the Deluge input, then turn on the **EXT** button, at the top left. Live then starts with the Deluge's PLAY button — while EXT is on, its own Play button does nothing.

!!! astuce There and back
    A clip exported to the DAW and sent back on its channel plays the right kit sounds again: the notes are the same both ways.

# Connecting the Deluge {#brancher icone=midi}

> A USB cable, two settings on the machine, and the application can play on the Deluge, read its screen and follow its tempo.

## What you need {#brancher-prerequis}

- A USB cable between the Deluge and the computer, under Windows.
- The **community firmware**: it is what answers the application's messages (version, screen). With version **1.3** or newer, the card also opens over the cable.

## Connecting {#se-connecter}

Plug in the cable: the “Deluge” chip in the top bar turns **gold**. If the [Connect as soon as the Deluge appears] box is ticked — the default —, the application connects by itself and the chip turns **green**. Otherwise a click on the gold chip connects; [Connect], in the settings, does the same.

The Deluge exposes several MIDI ports: the application sends notes and controllers through the first and talks SysEx through the third. The machine then gives its version, and the round-trip time is measured. Unplugged midway, the link closes cleanly, and the status bar says so.

!!! retenir Connecting plays nothing
    On connection, the application asks the machine for its version, measures the round trip and asks whether its card opens over USB — read-only messages — and nothing else. No note is sent unless you ask for it.

## Two settings on the machine {#reglages-machine}

The community firmware's **MIDI Follow** mode is off on a new machine. Once and for all, in the Deluge's settings menu ([[SHIFT + SELECT]]):

1. **MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel A** = the application's channel (1 by default). Without this setting, the machine ignores what the application plays.
2. **MIDI ▸ MIDI-Follow ▸ Feedback ▸ Channel** = A, so the settings of the selected sound come back to the application.

The MIDI clock comes out by itself: **MIDI ▸ Clock ▸ Output** is on from the factory. A kit answers from note 36 upwards (**MIDI ▸ MIDI-Follow ▸ Kit Root Note**). These paths are the same in firmware 1.2.1 and 1.3.

With firmware 1.3, the machine writes these settings to its card, in `SETTINGS/MIDIFollow.XML`: the application reads them there, and the [Deluge Live](#en-direct) window ticks them off as soon as it opens, without waiting for the machine to show them.

## Checking the cable {#verifier}

[Play a C] sends a half-second middle C to the selected instrument: if you hear it, everything is in place. [All notes off] releases every note on every channel — the emergency button if a sound gets stuck.

## Listening on the machine {#ecouter-sur-la-machine}

Tick [Play presets on the Deluge rather than on the computer]: [Listen], on the Presets and Generator pages, then plays **the machine's engine** instead of the computer's computation; [Play the kit] sends the test pattern to the Deluge. This listening never switches on by itself: sending sound into a machine plugged into an amplifier must not come as a surprise.

What goes out: the preset's settings **that a knob controls** — filters, envelopes, effects, levels, some fifty of them —, then **the short phrase the computer would play**, chosen from the preset's category: four low notes for a bass, a spread chord for a pad, a rise for a lead. One note every 0.55 seconds, each held for half a second. What does not: the oscillators' waveform, a sample, the arpeggiator mode — no controller carries them. So you hear **the oscillators of the selected instrument, set like the preset**. A preset with a very slow attack may be barely audible in half a second.

The Deluge **loses** controllers that arrive while it is handling the previous ones, or while it is sending the image of its screen. So the application waits until it has read each setting before sending the next: the listening goes out in about a second. With the [Deluge Live](#en-direct) window open, the screen mirror goes quiet during the sending, which adds up to two seconds.

!!! retenir The machine's Takeover setting
    [[SHIFT + SELECT]] ▸ MIDI ▸ **Takeover** decides what the Deluge does with a value it receives. In **Jump** (the factory setting), it takes it. In **Pickup** or **Scale**, it ignores it until the value has “caught” the knob's position. The application makes each knob catch up: when the MIDI Follow feedback has told it where the knob is, it starts from that position; otherwise, with the machine stopped, it sends the knob briefly through both extremes. With the machine playing and the position unknown, the value goes out alone — in Pickup or Scale, it is then ignored. **Relative** mode, made for endless encoders, is not supported.

!!! attention The Deluge plays the instrument selected on it
    No MIDI message can tell it “load this preset”: it is a limit of the machine. The settings of the preset being played go out as MIDI Follow controllers just before the note, and apply **to the instrument selected on the Deluge**. Its sound therefore changes until you reload it — nothing is saved to the card unless you save on the machine. To listen without risk, load an unimportant song first.

## The Deluge's tempo {#tempo}

When the machine plays, its MIDI clock gives its tempo. With the [The tools follow the Deluge's tempo] box (ticked by default), the studio's tempo and the notebook calculator's take it as soon as its rounded value changes; a page opened while the machine plays takes it once, on its first visit — after that, you decide.

## The controller table {#midi-follow}

The controllers MIDI Follow mode understands are read from your card, in `SETTINGS/MIDIFollow.XML` with firmware 1.3 — at the root of the card with older firmware. Without that file, the factory assignments apply: 52 controllable parameters. The firmware 1.3 file declares more — 79 on the machine used to check this manual, arpeggiator settings included. The Connected Deluge section of the settings says which of the two tables is in use, and how many parameters can be controlled.

# The card stays in the Deluge {#carte-dans-le-deluge icone=refresh}

> With firmware 1.3, the card no longer leaves the machine: the application works on a copy kept in step with it, over the USB cable.

[[figure flux | The Deluge, the working copy and the backup. | THE DELUGE ; its SD card stays inside ; USB cable, firmware 1.3 ; WORKING COPY ; on the PC, kept in step with the card ; on connection, after every write, on returning to the window — never while the machine plays ; NOCTILUCA ; BACKUP ; your full copy of the card, read and never written by everyday work ; updated on request, nothing is ever deleted]]

## Why a working copy {#pourquoi-copie}

Reading thousands of files over the USB cable would take hours: it reads about 170 KB per second, and writes 60. Going through their list, on the other hand, takes only a few seconds — 3.4 s for nearly 3,000 files, measured on a real card. So the application keeps a **working copy** of the card on the computer, and keeps it in step by exchanging **only what has changed**: what the Deluge has recorded **comes down**, what the application has created or changed **goes up**.

## Creating the working copy {#creer-copie}

Once, with the Deluge connected: Settings ▸ Deluge card ▸ [Create the working copy]. The **plan** shows first: how many files will be **taken from your backup** (a fast local copy), how many will come **over the cable**, and how long it will take. A file in your backup identical to the one on the card doesn't need to cross the cable.

The copy then becomes the application's card, and the scan starts. The screen in the top bar reads “DELUGE CARD · WORKING COPY”.

!!! retenir What creating the copy writes to the card
    Nothing, except the date of the files the Deluge has recorded: the machine has no clock and dates everything at zero. That date then shows what it rewrites. Your backup is only read.

## When syncing happens {#quand-synchroniser}

With the [Sync automatically when the Deluge is plugged in] box, the application exchanges by itself:

- **on connection** of the Deluge;
- **after every write** by the application — two seconds after the last one. Only the folders the application touched are read again on the card: a few hundredths of a second, instead of the three and a half seconds of a full walk. What you recorded on the machine comes down on connection, on returning to the window, or on request;
- **on returning to the window**, at most every thirty seconds, to receive what you have recorded on the machine;
- and **never while the machine plays**: its card is busy playing. A transfer in progress stops between two blocks, and resumes when playback stops.

At any time: [Sync] on the home page or at the studio's Release step, [Sync now] in the settings, or Tools ▸ Sync with the Deluge [[Ctrl+Shift+D]]. The screen says what is waiting: “WORKING COPY · 3 TO SEND”, or “WORKING COPY · SYNCING…”.

## The rules of exchange {#regles-echanges}

| Situation | What happens |
|---|---|
| a file changed on the Deluge | it comes down into the working copy |
| a file created or changed in the application | it goes up to the card |
| a file changed **on both sides** | both versions are kept: the Deluge's keeps the name, the PC's becomes “… (PC)” |
| a file deleted in the application | it only disappears from the card **with your consent**: [Deletions to confirm…] |
| a file deleted on the Deluge | the working copy's version goes into its history, never into the bin |
| the Deluge unplugged during a transfer | the exchange resumes at the next connection |

Each exchange is written to the application's log, file by file.

## The card backup {#sauvegarde-carte}

Settings ▸ Deluge card ▸ [Choose the backup…] designates the folder that holds your **full copy of the card**. The application **reads** it — to create the working copy without sending everything over the cable — but **never writes to it** during everyday work. Opened as a card, it opens **read-only**: the screen reads “BACKUP · READ-ONLY”.

[Update the backup] brings in what is new on the card: the plan announces the files added, the files replaced — **the old version kept alongside** — and those the card no longer has, which are **kept**. Nothing is ever deleted from it. When the backup is behind the card, “Do this now” suggests it.

## With older firmware {#ancien-firmware}

With firmware 1.2.1, the card doesn't open over the cable. Slide it into a reader on the computer and set it in Settings ▸ Other card location: the application works on it directly. The MIDI link — listening on the machine, screen, tempo — works anyway.

## Updating the firmware {#firmware}

Tools ▸ [Deluge firmware…] tells which version runs on the machine (Deluge plugged in) and which `.bin` sits at the root of the card. [Look up the latest version] reads the list of published versions on GitHub: it is the only request, and it is only sent on that click. Only **stable** versions are offered, never betas.

If the published version is newer, [Prepare the card…] downloads it, takes out the single `.bin` it holds — the stray files of archives made on a Mac are set aside —, checks its size, shows the plan, then, once you agree, puts the `.bin` at the root and moves the old one into `_BACKUP/firmware-…`, which never goes to the machine. **Nothing is flashed**: three steps remain, which the dialog recalls.

1. With the working copy, sync: the new `.bin` goes to the card, half a minute over the cable. Removing the old one waits for your approval in Settings ▸ Deluge card ▸ [Deletions to confirm…]: accept it, the Deluge refuses to install with two `.bin` files at the root. With a card in a reader, eject it safely and put it back in the Deluge.
2. With the Deluge off, hold SHIFT and switch it on: it installs itself, in a minute at most.
3. Check: SHIFT and a press on SELECT, then “Firmware Version”.

!!! attention A Deluge with a 7-segment display
    The firmware's update guide warns that an empty `.bin`, or one of 3.5 MB or more, can make a 7-segment Deluge with an old bootloader unusable. The application refuses any `.bin` outside the safe sizes; still read the guide, linked from the dialog, before installing.

# Exchanging files {#echanges icone=import}

> Putting sounds and presets from the PC on the card, and getting out what the Deluge has recorded.

## Sending to the Deluge {#envoyer}

With the card staying in the machine, Explorer can no longer reach it: the application puts your files on it. Four ways in, a single route:

- **drag files or a folder anywhere onto the window** — a downloaded pack, a bounce from your music software. A green veil announces “Drop to send to the Deluge” and where the files will go;
- File ▸ Send files to the Deluge… [[Ctrl+I]];
- File ▸ Send a folder to the Deluge… [[Ctrl+Shift+I]];
- [Send to the Deluge…] on the Samples page, which sends into the folder chosen in its tree, or [Send files…] on the home page.

## The plan before sending {#plan-envoi}

Before anything is copied, the **plan** shows: where each file goes, what is already on the card, what the Deluge would refuse, and **how long the cable will take** — about 60 KB/s: an 18 MB pack takes five minutes, a 271 MB one nearly an hour and twenty minutes. Beyond half an hour, the plan suggests sending only part of it. A list sets the `SAMPLES` folder where sounds outside a pack go. [Send] starts the copy; [Cancel] copies nothing.

The rules:

- a pack **shaped like a card** (`SAMPLES`, `SYNTHS`…) keeps its paths, which its presets refer to;
- **nothing lands at the root** of a card folder: what would go there goes into a folder named after the pack (`SYNTHS/TJontheRoad Delugetions Free Pack/…`), and the pack's presets follow their sounds;
- **nothing existing is replaced**: an identical file is left alone — even stored elsewhere on the card, where the plan says it already is; a different file with the same name gets the new one numbered (“Kick 2.wav”);
- names become **transferable**: no accents or forbidden characters (“Été” becomes “Ete”), and the pack's presets follow;
- a file the Deluge would refuse — a WAV with an extended header, as much software writes — is **converted with no audible loss**;
- an **MP3, FLAC or Ogg Vorbis** file, which the machine can't read, arrives on the card **as a WAV** (“Kick.flac” becomes “Kick.wav”), at its original sample rate and channel count; a 24-bit FLAC stays 24-bit, sample for sample. The plan counts the size of the WAV, much heavier than an MP3, in the cable time;
- what isn't for the Deluge — an M4A, an Opus file, a four-channel file, documentation — stays on the PC, and the plan says why.

The files then go to the Deluge in the background, or at its next connection. The backup, open read-only, refuses anything sent to it: “Nothing is written here”.

!!! attention The Deluge must not play while sending
    While the machine plays, nothing goes through: the transfer stops between two blocks, and resumes when playback stops.

## From the Deluge to the PC {#vers-le-pc}

- The **The Deluge and the PC** panel on the home page lists what has arrived from the machine; a click opens each file on its page.
- On the Samples page, **drag a sound** to Explorer or your music software: it receives a copy, as it is in the working copy. A recording made on the Deluge can be reworked on the PC this way.
- The exports — [Song as MIDI], [Collect…], [Pattern as MIDI] — write on the computer, wherever you choose.

# Deluge Live {#en-direct icone=wave}

> A window to keep next to the application: the machine's screen, its tempo, the notes of its MIDI tracks, and the selected sound.

It opens from Tools ▸ Deluge Live [[Ctrl+D]], from [Deluge Live…] in the settings or at the studio's Release step, or with a click on the green chip. It only **reads**: nothing is written to the machine.

## Its four panels {#panneaux-direct}

| Panel | What it shows |
|---|---|
| The machine's screen | the Deluge's OLED screen, mirrored the moment it changes |
| Tempo and notes | the tempo read from the clock, “Playing” or “Stopped”, the notes held on a Deluge **MIDI track** and the chord they form. A synth or kit played on the pads does not send its notes: “No note received” does not mean a fault |
| Sound selected on the machine | the settings the MIDI Follow feedback sends back when you change instrument or turn a knob |
| Settings to make on the Deluge | the list of required settings, ticked off as the link observes them |

## Its buttons {#boutons-direct}

- [Mirror the screen] starts or stops the mirroring. It starts by itself on opening. When stopped, the window says so plainly: it never shows a frozen image you could mistake for the machine.
- [Say hello] shows “HELLO SYSEX” on the Deluge for a moment: a way to check you are talking to it.
- [Check] asks the machine for its version again and measures the round trip.
- [All notes off] releases every note.
- [Connect] or [Disconnect], and [MIDI settings…], which leads to the Connected Deluge section of the settings.

Closing the window stops the screen mirroring.

!!! attention Firmware 1.3's screensaver
    When idle, a Deluge running 1.3 replaces its screen with an animation — streaks falling diagonally (“Deluge” mode), a starfield, or black. The mirror faithfully shows that animation, and the [Say hello] message stays hidden underneath. Only a gesture on the machine — a button, an encoder — wakes it; neither MIDI nor the application can. Its mode and delay are set in **Settings ▸ Defaults ▸ Screensaver**.

# Writing songs for the Deluge {#morceaux-pour-le-deluge icone=song}

> The studio writes the Deluge's songs: a new file in SONGS, which the machine loads like any other. The other pages lead to it.

## The buttons that write a song {#boutons-morceau}

| Where | Button | What the song contains |
|---|---|---|
| Studio ▸ Release | [Write the song] | a composed song: one Deluge section per section, their clips, their repeats and the complete arrangement |
| Studio ▸ Release, for a song opened from the card | [Write the song] | a new version: your song byte for byte, plus your edits and your additions — or, when that is not enough, the song rebuilt from the project |
| Samples ▸ Slice… | [Write as a song] | the slices' kit, and a clip replaying the loop |

A sound from the generator, or a preset or kit from the card, goes through the studio: [Try in the studio] and [Use in the studio] give them to the song in progress, which writes them with it (see [Sounds from other pages](#atelier-venus)).

## The route {#parcours-morceau}

1. The application builds the song; a usage error — nothing to write, no card — is announced before any question.
2. It asks for its **name**, cleaned up for the card; the new version of a song from the card keeps its own, numbered the way the machine does.
3. It shows the **plan**: the file, the instruments, the clips, the samples missing from the card.
4. It writes, then indexes the new song: it appears at once on the Songs page.
5. On the working copy, the connected Deluge receives it **by itself**: two seconds after the write, the sync reads again only the folders touched — a few hundredths of a second —, then sends the file at about 60 KB/s: half a second for a 33 KB song, three for a 165 KB sketch. It then loads on the machine like any other song.

**No existing file is replaced**: a name already taken is numbered.

## Playing a sectioned song {#jouer-esquisse}

A sectioned song plays in two ways on the machine. **PLAY** loops the first section; launch the next one, and the rest follows on to the end. The **arrangement** view (SONG key) plays the whole song in one go. Repeating parts fit in short clips — four bars of chords, one bar of drums —, the way you build them on the machine.

!!! retenir Tried on the machine
    On 22 October 2026, three songs written by the application — a progression with its drums, a six-section sketch, a pattern on the TR-808 kit — were sent over the cable, loaded and played on a Deluge running firmware 1.3. The format written is the one of community firmware 1.2.1, which 1.3 also reads, and the conversions of older presets have been compared with songs recorded on the machine. Each song is a new file: it touches nothing the card already holds.

@partie espace-reglages Settings | Settings | The card, the connected Deluge, listening, appearance

# Settings {#reglages page=Settings}

> The card's location, the connected Deluge, listening, scanning, write safety, the interface level and appearance.

It is the only page that works without a card: it is where you designate one. [Detect cards], in the header, looks for a Deluge card on the connected drives. The sections, from top to bottom:

## Deluge card {#reglages-carte-deluge}

The state of the link — does the Deluge open its card over USB? is there a working copy, and where? — and its commands: [Create the working copy], which becomes [Sync now] once the copy exists; [Deletions to confirm…], when files deleted in the application still exist on the card; the [Sync automatically when the Deluge is plugged in] box (ticked by default); [Choose the backup…] and [Update the backup]. It is all explained in the chapter [The card stays in the Deluge](#carte-dans-le-deluge).

## Other card location {#reglages-autre}

For a card in a reader on the PC, or a folder: the path field, checked as you type, [Browse…], [Use this card], the detected cards and the **recent paths**. See [Designating the card](#designer).

## Connected Deluge {#reglages-deluge}

The state of the MIDI link and what the machine said about itself (firmware, round-trip time); in advanced mode, the **MIDI output**, the **MIDI input** — “Find the Deluge automatically” almost always does — and the **Channel** (1 by default); three boxes: [Connect as soon as the Deluge appears] (ticked), [Play presets on the Deluge rather than on the computer] (unticked) and [The tools follow the Deluge's tempo] (ticked); the [Connect], [Play a C], [All notes off] and [Deluge Live…] buttons; and finally the settings to make **on the machine**. See [Connecting the Deluge](#brancher).

## Listening {#reglages-ecoute}

The **Audio output** for listening (the default device, or another), the audio engine in use, the **Preview volume** — with no effect on the Deluge —, and the [Play the selected sample automatically] box (ticked).

## Card scanning {#reglages-analyse}

In advanced mode, the [Compute fingerprints (duplicate detection)], [Acoustic analysis (tempo, key, levels)] and [Update the index at start-up] boxes, the [Reset the index] and [Rescan everything] buttons, and the state of the index: how many samples, presets, kits and songs, its size, the date of the last scan. See [Scanning and the index](#analyse).

## Write safety {#reglages-surete}

Two safeguards, ticked by default — **leave them on**:

- [Ask for confirmation before any write]: nothing is written to the card without a question first;
- [Create a .bak copy before rewriting an XML]: every rewritten preset or kit leaves a dated copy next to it. A [volume batch](#volume-par-lots) works differently — it can touch hundreds of files: it keeps each original off the card, in the application's folder, whether this box is ticked or not.

Below, the **backups folder** for backups made from the Health page; when empty, they go into the application's configuration folder.

## Interface level {#reglages-niveau}

[Simple] or [Advanced]: the same choice as the switch in the status bar, and as [[Ctrl+E]] (see [Simple or advanced](#niveau)).

## Appearance and About {#reglages-apparence}

**Appearance**: six colours for the front panel — gold, cyan, mint, amber, magenta, indigo. It tints the top bar, the menus and the windows opened outside the pages; each page keeps its own colour. **About**: the version, and the **configuration folder**, which [Open] shows in Explorer. The [Check once a day whether a new version exists] box, **unticked** at first, reads at start-up, at most once a day, the number of the latest version published on GitHub, and tells you if it is newer; nothing else goes out on the network. Help ▸ [Check for a new version] does the same right away.

## Updating Noctiluca {#mise-a-jour}

When a newer version is published, Noctiluca says so — at the daily check if the box is ticked, or through Help ▸ [Check for a new version] — and offers [Download and install], [See what's new] (its page on GitHub) or [Later].

[Download and install] downloads the file for your system, with a progress bar and a [Cancel] button, then **checks** it: its size, and its SHA-256 checksum, the one GitHub publishes for every file of a release. A file that does not match is deleted, and nothing is installed. Once checked, the version waits for you to close Noctiluca: [Install now] closes it right away, [When I close it] lets you finish. Noctiluca closes as usual — your studio song is kept —, installs, then opens again.

- **Windows**: the installer runs without its pages; Windows asks for permission to install. The desktop shortcut stays as you left it.
- **macOS**: the new application takes the place of the old one, wherever you put it; the old one is only deleted once the new one is in place.
- **Linux**: the AppImage is replaced by the new one, in the same place and under the same name.

Run from the Linux archive, from its source code, or from a place it cannot rewrite (a macOS application left in Downloads, which the system moves to a read-only location), Noctiluca only offers [Open the page]: install the version by hand, as the first time.

!!! retenir The first automatic update
    It comes with 1.1.0: moving from 1.0.3 to 1.1.0 is still done by hand. The next ones install themselves.

@partie reference PAD_PINK | Reference | The safeguards, the shortcuts, common problems and the vocabulary

# The no-destruction rule {#non-destruction icone=check}

> The application is built around one principle: it changes nothing unless explicitly asked to.

[[figure plan | The four stages of any write to the card. | You ask ; a click on a button that writes ; The plan ; every file, every operation, up front ; Your consent ; nothing goes ahead without it ; The write ; with a .bak copy of any rewritten XML]]

## The safeguards {#garde-fous}

- **Everything is simulated first.** Tidying, repairing, deleting, processing, sending: the plan is shown operation by operation, and nothing is touched before a confirmation click. A plan that deletes or changes the length of files says so in red.
- **Every rewritten XML leaves a dated `.bak`** next to it (Settings ▸ Write safety); a volume batch keeps its originals off the card, and can put them back.
- **A duplicate is only deleted if it is identical byte for byte**, never on the strength of a partial fingerprint.
- **Songs are never rewritten.** The application creates new ones; it doesn't change yours. The studio always writes a new version, next to the old one.
- **The original dialect is preserved**: a file from older firmware is rewritten in its own format, and the Deluge keeps reading it.
- **Nothing is lost**: archiving moves into `_UNUSED`, audio treatments keep the originals in `_BACKUP`, restoring keeps the replaced versions, syncing files away what it removes in the history.
- **The card backup is only read**, and never receives a deletion.

## What writes to the card {#ce-qui-ecrit}

Here, all together, are the commands that write to the card. Each one shows its plan or asks a question before writing — only [Save to KITS] writes straight away when the chosen name is free, since it replaces nothing:

| Page | Commands |
|---|---|
| Samples | [Process…], [Undo a treatment…], [Write the kit], [Export as files…], [Write as a song], [Send to the Deluge…], [Create an instrument…], [Wavetable…], [On a Deluge pad] |
| Presets | [Duplicate], [Batch volume…] |
| Kits | [Batch volume…] |
| Songs | [Batch volume…] — in place, track volumes only |
| Generator | [Save to SYNTHS], [Generate a batch into a folder…], [Save to KITS] |
| Studio | [Write the song] |
| Health | [Fix automatically], [Delete duplicates], [Relink automatically], [Archive into _UNUSED], [Restore] |
| Settings | [Create the working copy], [Sync now], [Deletions to confirm…], [Update the backup] — the last one writes to your backup |
| Tools | [Deluge firmware…], which puts a `.bin` at the root |

The Songs and Notebook pages, for their part, never write to the card; nor do [Try in the studio] and [Use in the studio].

# Keyboard shortcuts {#raccourcis icone=list}

> The key combinations of the main window and of this manual.

| Shortcut | Action |
|---|---|
| [[Ctrl+1]] to [[Ctrl+5]] | go to a space, in the column's order: [[Ctrl+1]] home, [[Ctrl+2]] the studio, [[Ctrl+3]] sounds, [[Ctrl+4]] the Deluge, [[Ctrl+5]] settings |
| [[Alt+1]] to [[Alt+4]] | go to a tab of the space shown, in the order of its tabs |
| [[Ctrl+M]] | the MIDI hub |
| [[Ctrl+N]] | a new song, in the studio |
| [[Ctrl+E]] | advanced mode, or back to the simple level |
| [[Ctrl+R]] | scan the card |
| [[Ctrl+F]] | the search field of the page shown — or, without one, that of the last list of sounds |
| [[F10]] | the application's menu |
| [[Ctrl+O]] | choose the card |
| [[Ctrl+G]] | the generator |
| [[Ctrl+,]] | the settings |
| [[Ctrl+I]] | send files to the Deluge |
| [[Ctrl+Shift+I]] | send a folder to the Deluge |
| [[Ctrl+D]] | Deluge Live |
| [[Ctrl+Shift+D]] | sync with the Deluge |
| [[Ctrl+Z]], [[Ctrl+Y]] | in the studio, undo the last action, then redo it |
| [[F11]] | in the studio, the clip enlarged, in the clip editor |
| [[Space]] | listen, or stop listening |
| [[F1]] | this manual, at the chapter of the page shown |
| [[Ctrl+Q]] | quit |

In the manual window:

| Shortcut | Action |
|---|---|
| [[Ctrl+F]] | search the manual |
| [[Enter]] or [[F3]] | next match |
| [[Shift+F3]] | previous match |
| [[Esc]] | clear the search, then close the manual |

Help ▸ Keyboard shortcuts recalls the first list in a small window.

# Questions and troubleshooting {#depannage icone=warning}

> Common situations, and what to do.

## The pages are empty {#pages-vides}

No card is set, or it hasn't been read yet. Set it ([Designating the card](#designer)), then [Scan card], on the home page. The screen in the top bar tells you where things stand: “NO CARD”, or “CARD · not scanned yet”.

## “… does not contain a Deluge folder tree” {#pas-une-carte}

You designated a folder that doesn't contain at least two of the `SONGS`, `SYNTHS`, `KITS`, `SAMPLES` folders. Go up one level: the card's **root** is needed, not one of its folders.

## I can't hear anything {#pas-de-son}

- Does the status bar show “● playing silently”? The application found no audio output: the home page and Settings ▸ Listening say why, and what to do.
- **On Linux**, the AppImage needs the system package `libportaudio2` (`sudo apt install libportaudio2`, then restart the application).
- From the sources: is the Python package **sounddevice** installed? Without it, listening on the computer is silent.
- Check the **Audio output** and the **Preview volume** in Settings ▸ Listening.
- If “Play presets on the Deluge” is ticked, the sound comes **from the machine**: check its MIDI Follow settings and its volume.

## A button stays grey {#bouton-gris}

It is waiting for a selection: a sound, a preset, a row. Its tooltip says what it will do. [Slice…] and [Similar sounds] want a single sound; [Scan card] wants a card.

## A button from the manual is not on screen {#bouton-absent}

It most likely belongs to advanced mode: the Simple / Advanced switch in the status bar, or [[Ctrl+E]], shows it. This manual points out the commands of that mode (see [Simple or advanced](#niveau)).

## The “Deluge” chip stays grey {#pastille-grise}

The computer doesn't see the machine. Check the cable — some USB cables only carry power —, that the Deluge is switched on, and that no other software holds its MIDI ports. Outside Windows, the MIDI link isn't available.

## The Deluge ignores what the application plays {#deluge-ignore}

The machine's **MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel A** setting must match the application's channel (1 by default, Settings ▸ Connected Deluge). Remember: the machine plays **the instrument selected on it**. [Play a C] lets you check.

## My keyboard does not play the Deluge {#clavier-muet}

In order, on the [MIDI hub](#hub) page:

1. Is the [Hub running] button lit? Stopped, nothing goes through.
1. Is the pad where the keyboard and the Deluge cross filled? Dashed, it is waiting: its tooltip says for what — the Deluge not connected, or a target with no channel.
1. Does the keyboard's LED flash when you play? If not, the computer receives nothing: check the cable, and that no other program is holding the port.
1. On the Deluge, is **MIDI ▸ MIDI-Follow ▸ Channel ▸ Channel A** set? And are you in a synth or kit clip? In song view, the machine plays the instrument of the last clip you opened.

## Listening on the Deluge does not change the sound {#ecoute-sans-effet}

- The Deluge applies the settings to **the instrument selected on it**: is it the one you are listening to? In song view, it is the last clip you opened.
- [[SHIFT + SELECT]] ▸ MIDI ▸ **Takeover** is set to **Relative**: the application cannot talk to it that way. Choose Jump, Pickup or Scale.
- The machine is playing, the MIDI Follow feedback is off, and Takeover is set to Pickup or Scale: the values are ignored. Stop playback, or turn the feedback on (MIDI-Follow ▸ Feedback ▸ Channel = A).

To see what the machine applies, turn on **MIDI-Follow ▸ Display Param**: the name and value of each setting received appear on its screen. See [Listening on the machine](#ecouter-sur-la-machine).

## The mirrored screen shows falling streaks {#economiseur}

That is firmware 1.3's screensaver: the machine is idle, and the mirror shows exactly what it displays. Touch a button or an encoder on the Deluge to wake it; Settings ▸ Defaults ▸ Screensaver sets its mode and delay.

## “No SysEx reply” {#pas-de-sysex}

The Deluge didn't answer the application's questions: it runs the official firmware, or other software holds its SysEx port. Notes still go through; the version, the screen and the card over USB need the community firmware.

## “Similar sounds” refuses to search {#sons-proches-refuse}

The selected sound has no acoustic measurements. Tick “Acoustic analysis” in Settings ▸ Card scanning, then scan again. The same goes for the sounds' key and the search by key.

## The Deluge is playing, and nothing syncs {#sync-attend}

That is intended: the card is busy playing, and the application waits for playback to stop before exchanging. The status bar says so.

## The application's view of the card is out of date {#index-ancien}

Files were copied onto the card outside the application. [Scan card] rereads what has changed. If the index really seems inconsistent, [Reset the index] rebuilds it, without touching the card or your ratings.

## Where is the log? {#journal}

In the configuration folder, the `app.log` file: Settings ▸ About ▸ [Open]. An unexpected error is shown in a dialog, and its full trace is written there. The log stays in French whatever the language: it is for diagnosis.

## Reporting a problem {#signaler}

Help ▸ [Report a problem…] gathers what helps understand — the version, the system, the end of the log — into a text that you **read and edit**: the path of your home folder is replaced by `~`. [Copy the report] puts it in the clipboard; [Open the issues page] copies it too, then opens the repository's “New issue” page on GitHub, where you paste it. The application sends nothing by itself.

When an unforeseen error opens the “Unexpected error” window, its [Report this problem…] button opens the same report, with the error details already in it: that is when it helps most.

## The application closed during a task {#fermeture}

Nothing half-written stays on the card: an interrupted backup is deleted so it can't pass for complete, a sync resumes at the next connection, and a sample treatment keeps its originals in `_BACKUP`.

# Glossary {#glossaire icone=tag}

> The words of the application and of the Deluge, one sentence each.

| Term | Definition |
|---|---|
| Scan | the reading of the card that fills the index; it changes nothing |
| Acoustic analysis | the measurements taken on every sound: tempo, key, levels, timbre |
| Arrangement | the Deluge view where the song unfolds on a timeline |
| Patch (MIDI hub) | in the MIDI hub, the link from a source to a destination: what arrives from one leaves for the other |
| Patch cable | a link between a source (LFO, envelope, velocity…) and a parameter |
| Camelot | a key notation that shows at a glance which keys blend |
| Clip | a loop of notes for one instrument, on the session grid |
| DC offset | a shift of the waveform above or below zero; it wastes headroom |
| Working copy | the copy of the card the application keeps in step with it over USB |
| True peak | the highest point of the signal as a device will play it, between two samples included; above zero, it saturates |
| Diagnosis | the search for problems in the index; it doesn't reread the card |
| Duplicate | a file strictly identical to another, byte by byte |
| Clipping | a saturated sound whose peaks were cut off at recording |
| Fingerprint | a summary of a file's content, which recognises duplicates |
| Space | one of the application's five places — Home, Studio, Sounds, Deluge, Settings —, which gathers the pages of one kind of work; one pad each, in the column |
| Step | one of the six parts of the work in the studio: idea, develop, structure, mix, master, release |
| Community firmware | the Deluge's open firmware (c1.x versions); it answers the application's messages |
| Seed | the number that makes a generation reproducible |
| Guide | in the studio, the panel that reads the song, points out what catches the ear and suggests what comes next |
| MIDI hub | the page that links keyboards, the Deluge and the DAW through the computer |
| Index | the application's database about the card; it lives on the computer |
| Kit | a drum instrument: one row per sound |
| LUFS | the measure of a song's level as the ear perceives it; the closer the figure is to zero, the louder the song |
| Headroom | what is taken off the mix before the output, so that its peaks do not saturate |
| MIDI Follow | the community firmware mode where incoming controllers drive the selected instrument |
| Advanced mode | the interface level that shows every command; the simple level keeps only the essentials |
| Orphan | a sample no preset, kit or song refers to |
| High-pass | a filter that removes the lows of a track, below a frequency, and lets the rest through |
| Plan | the exact list of operations, shown before any write |
| Pump (sidechain) | a track that dips on every kick hit, to make room for it |
| Virtual port | a MIDI port with no device, created by software: what one program sends to it, another receives |
| Preset | a synth sound saved in `SYNTHS` |
| Row | one line of a kit: a sound and its settings |
| Section | a group of clips that play together in a Deluge song |
| Card backup | your full copy of the card, read and never written by everyday work |
| SysEx | MIDI messages specific to a machine; the Deluge's give its version and screen |
| `syncLevel` | the value that locks an LFO, a delay or an arpeggio to the tempo |

# Where the application keeps its files {#fichiers icone=folder}

> Nothing is hidden: here is where everything lives.

| What | Where |
|---|---|
| Settings | `settings.json`, in the configuration folder |
| Index | `library.db`, in the configuration folder |
| The guide's memory | `guide.json`, in the configuration folder |
| Log | `app.log`, in the configuration folder (one MB at most, with the three previous ones beside it: `app.log.1` to `app.log.3`) |
| Backups from the Health page | the folder chosen in the settings; by default `backups`, in the configuration folder |
| Working copy | `%LOCALAPPDATA%\Noctiluca\Carte`, unless set otherwise |
| Sync history | `.noctiluca` in the working copy |
| Originals of audio treatments | `_BACKUP` at the root of the card |
| Archived samples | `_UNUSED` at the root of the card |
| Copies before rewriting | a dated `.bak`, next to each rewritten XML |
| Originals of volume batches | `lots`, in the configuration folder: one dated folder per batch, the last ten; `lots/a-remettre` keeps, without limit, the original of a badly written file that the application could not put back |

The **configuration folder** is `%APPDATA%\Noctiluca` under Windows, `~/.config/Noctiluca` elsewhere. The `NOCTILUCA_CONFIG` environment variable moves it — and the working copy with it. Settings ▸ About ▸ [Open] shows it in Explorer.

Under its former name, Deluge Companion, the application kept everything in `DelugeCompanion` folders: on its first start it renames them, copying nothing and losing nothing, and takes back the settings, the index and the window state. The backup's folder waits for its next update. The former variable, `DELUGE_COMPANION_CONFIG`, still works.
