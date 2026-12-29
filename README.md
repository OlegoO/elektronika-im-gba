<p align="center"><img src="docs/media/elektronika-im-gba-cover.png" alt="Elektronika IM for Game Boy Advance" width="800"></p>

<h1 align="center">Elektronika IM for Game Boy Advance</h1>

<p align="center"><b>English</b> · <a href="README.ru.md">Русский</a></p>

<p align="center"><i>Made with love for the games of our childhood</i></p>

The Soviet pocket games «Электроника ИМ», the ones with the wolf catching eggs, on a Game Boy Advance.
The project emulates the KB1013VK1-2 processor (a Sharp SM5A equivalent) and runs the original program of the device, so the rules, the pace, the beeps and even the quirks are the real ones.

[![Gameplay: Just You Wait!, Hockey, Cat the Fisherman, Car Slalom, Secrets of the Ocean](docs/media/demo.gif)](docs/media/demo-en.mp4)

▶ **[Watch the video with sound](docs/media/demo-en.mp4)** (1.5 min)

## What is inside

- 17 games in one ROM with a selection menu
- Six languages: Russian, English, Spanish, German, French, Chinese
- Sound taken straight from the processor pin, one sample per clock tick, with no resampling
- LCD segments that fade in and out like real liquid crystals
- Clock, alarm and records, saved together with the whole state of the device
- Automatic tests that play the games in an emulator

| Game | Model | Firmware file |
| --- | --- | --- |
| Just You Wait! (Ну, погоди!) ¹ | IM-02 | `im-02.bin` |
| Hockey | IM-10 | `im-02.bin` |
| Hunting | IM-16 | `im-02.bin` |
| Biathlon | IM-19 | `im-02.bin` |
| Merry Footballers | IM-22 | `im-02.bin` |
| Cat the Fisherman | IM-32 | `im-02.bin` |
| Boastful Frog | IM-33 | `im-02.bin` |
| Night Thieves | IM-49 | `im-02.bin` |
| Space Flight | IM-50 | `im-02.bin` |
| Sea Attack | IM-51 | `im-02.bin` |
| Asteroid Attack | IM-53 | `im-02.bin` |
| Circus | unknown | `im-02.bin` |
| Secrets of the Ocean | IM-03 | `im-03.bin` |
| Merry Cook | IM-04 | `im-04.bin` |
| Space Bridge | IM-09 | `im-09.bin` |
| Space Scouts | IM-13 | `im-13.bin` |
| Car Slalom | IM-23 | `im-23.bin` |

Twelve games share one program, only the picture on the glass differs. That is why one file gives so many games.

¹ IM-02 also needs its LCD drawing, `nupogodi.svg`. See [Original artwork](#original-artwork-optional).

## How to play

**In an emulator.** Build the game first ([Quick start](#quick-start)), then open `dist/elektronika-im.gba` in [mGBA](https://mgba.io/). In mGBA the default keys are the arrows, `X` = A, `Z` = B, `A` = L, `S` = R, `Enter` = START, `Backspace` = SELECT.

**On a console.** Copy the file to a flash cartridge and choose the SRAM save type (32 KB). The ROM has been tested in mGBA only. If you try it on a real console, please tell how it went in [Issues](https://github.com/OlegoO/elektronika-im-gba/issues).

### First start

The language list opens after the title picture. Choose with Up and Down, then press A. In the game list, Left and Right change the game, A starts it, SELECT changes the language and START opens "About".

### In a game

| Button | What it does |
| --- | --- |
| START / SELECT | Game A / Game B: starts a new game |
| Up, Down | left red buttons: upper, lower |
| A, B | right red buttons: upper, lower |
| Left / Right (or A) | IM-03, IM-04, IM-09: the only two buttons |
| Left / Right, A, B | IM-23: steering, start, speed |
| R | Time |
| L | menu: alarm, clock, sound, language, controls, choose a game |

If nothing moves, press START: like the real device, the game shows the clock until you start a round.
In Car Slalom, press A after START. The car leaves in about eight seconds.

### Rules of the "egg" games

- You have four positions. Be where the next egg (puck, fish, duck…) is about to fall.
- Three misses end the game. A miss while the Hare is on the screen costs half a point.
- Misses are cleared at 200 and 500 points.

### Clock and saves

To set the clock, open the L menu and choose "Reset and clock (ACL)". Then Up sets hours, A sets minutes, R finishes. This clears the records, as on the real device.
The state is saved every 10 seconds and each time you open the menu. The clock stands still while the console is off.

## Quick start

1. Install the tools from [For developers](#what-to-install). It is needed once.
2. Get the source:

   ```powershell
   git clone https://github.com/OlegoO/elektronika-im-gba
   ```

   ```powershell
   cd elektronika-im-gba
   ```

3. Import your firmware dumps. Give the script a file, a ZIP or a folder. It recognises dumps by checksum, whatever their names are:

   ```powershell
   python tools/import_roms.py D:\my-dumps
   ```

   The sizes and checksums are in [roms/README.md](roms/README.md). Games without firmware are left out of the menu.

4. Build:

   ```powershell
   pwsh -File build.ps1
   ```

The result is `dist/elektronika-im.gba`.

## For developers

### What to install

The build has been checked on Windows 11 with Python 3.12, Node.js 22, PowerShell 7.6 and Ubuntu 24.04 in WSL (GCC 13.2). It uses Windows fonts, so Linux and macOS are not supported yet.

1. Programs:

   ```powershell
   winget install Git.Git Python.Python.3.12 OpenJS.NodeJS.LTS Microsoft.PowerShell JeffreyPfau.mGBA
   ```

2. Linux inside Windows (WSL), for the ARM compiler. Restart the computer if asked, and create the Ubuntu user on its first start:

   ```powershell
   wsl --install -d Ubuntu
   ```

3. In a new terminal, from the project folder, the compiler:

   ```powershell
   wsl -d Ubuntu -u root -- bash tools/setup-wsl.sh
   ```

4. Python and Node.js packages:

   ```powershell
   python -m pip install -r requirements.txt
   ```

   ```powershell
   npm --prefix tools ci
   ```

`python` and `node` must be available in the terminal, and the WSL distribution must be called `Ubuntu`.

### Build and run

```powershell
pwsh -File build.ps1
```

```powershell
& "C:\Program Files\mGBA\mGBA.exe" -4 dist\elektronika-im.gba
```

Add `-Preview` to the build to get pictures of every game in `build/`.

### Tests

They need `im-02.bin` and the other five dumps, mGBA in `C:\Program Files\mGBA` and Git Bash. From Git Bash, about a minute:

```bash
bash tests/run-all.sh
```

- The C processor core is compared with an independent JavaScript one: 9600 checkpoints.
- Every game is played in mGBA through the console buttons.
- The sound in the GBA buffer is compared with the reference, edge by edge.
- Languages, menus, records and saves are checked.

Do not run them from the Windows temporary folder: mGBA shows a warning there and the tests never start.

### Project map

| Path | What is there |
| --- | --- |
| [source/](source/) | the ROM: `sm5a.c` is the processor, `main.c` is screen, sound, menu, saves |
| [games.json](games.json) | list of games, colours, firmware checksums |
| [strings.json](strings.json) | all texts in six languages |
| [tools/](tools/) | picture and font converters, import of your files |
| [tests/](tests/) | automatic tests and the script that records the video |
| [knowledge-base/](knowledge-base/README.md) | research notes, in Russian: hardware, sound, how to add a game |

A new game for the same processor needs no code, only a record in `games.json` and its titles in `strings.json`. Details: [how to add a game](knowledge-base/04-add-game.md) (in Russian).

To record the video again, build the ROM with all games, run `python -m pip install imageio-ffmpeg`, then `python tools/make_video.py`.

### Contributing

Pull requests are welcome, especially translation fixes, reports from real consoles.

## Licence

The project's own code is under [GPL-2.0](LICENSE). The processor core comes from MAME and is under BSD-3-Clause, the tape pictures are under MIT. 

This is an unofficial fan project. It is not connected with the makers of «Электроника», with Nintendo or with the owners of the characters.
