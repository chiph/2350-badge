# LCARS start screen

An LCARS-style start screen for the GitHub Universe 2026 badge. It replaces the intro animation and opens before the app list.

<img src="./screenshot.png" width="480" alt="LCARS screen with a clock, weather, GitHub stats, a map showing the space station, and battery and storage">

It shows:

- The time, date, and Wi-Fi status
- The weather where you are
- Your GitHub followers, repositories, contributions, and the last 12 weeks of activity
- The position of the International Space Station (ISS)
- Battery level, free storage, and a tilt gauge

| Button | What it does |
| --- | --- |
| SELECT | Open the app list |
| BACK | Return to LCARS from the app list |
| HOME | Return to LCARS from any app |

## Before you start

You need:

- A Universe 2026 badge with the October 2026 firmware, [mona-os-V4.0.d71d98d](https://github.com/badger/home/releases/tag/mona-os-V4.0.d71d98d). The installer checks this and stops if your launcher is a different version. It will not work on a 2025 badge.
- A USB-C cable that carries data.
- Python 3.10 or newer on your computer.

This changes the badge's launcher, not just one app. It also hides the Mona's Expedition tile and the 3D Mona in the corner of the app list. To keep them, set `SHOW_EXPEDITION = True` in [`app.py`](../../badge/apps/menu/app.py) or `SHOW_MONA = True` in [`__init__.py`](../../badge/apps/menu/__init__.py) before you install.

## Install

1. Download this repository and open a terminal in its folder:

   ```bash
   git clone https://github.com/chiph/2350-badge.git
   cd 2350-badge
   ```

2. Install `mpremote`, which lets your computer talk to the badge:

   ```bash
   python3 -m pip install mpremote
   ```

   If Python refuses, create a virtual environment first with `python3 -m venv .venv`, then `source .venv/bin/activate`.

3. Connect the badge and run the installer:

   ```bash
   python3 tools/lcars/install.py
   ```

   It lists the files it will change and asks before writing anything. It then makes a backup, copies the files, and restarts the badge.

4. On the badge, open **Settings** and enter your Wi-Fi network, password, and GitHub username.

On Windows, use `python` instead of `python3`, and `.venv\Scripts\activate` to activate the virtual environment.

To update, get the latest version of this repository and run the installer again.

### Options

| Option | What it does |
| --- | --- |
| `--font FILE` | Use your own font; see [Font](#font) |
| `--keep-intro` | Still play the intro animation at power-on |
| `--dry-run` | Show what would change without writing anything |
| `--undo` | Remove LCARS |
| `--mount PATH` | Use this BADGER drive if it is not found automatically |
| `--yes` | Do not ask for confirmation |

## Remove

```bash
python3 tools/lcars/install.py --undo
```

This puts back the launcher and intro that were on the badge before LCARS. Your apps and their saved data are not affected. Backups stay on the badge in the hidden folder `.badge-app-backups`.

## Font

The screen uses [Antonio](https://fonts.google.com/specimen/Antonio) Bold, a free font in a similar style to the original LCARS typeface. It is included under the [SIL Open Font License](../../badge/apps/menu/lcars-font-license.txt).

To use another TTF or OTF font you have the right to use:

```bash
python3 -m pip install freetype-py
python3 tools/lcars/install.py --font MyFont.ttf
```

Tall, narrow fonts look best. Use `--font` again when you update, or the installer puts Antonio back.

## How it gets its data

| Data | Source | What is sent |
| --- | --- | --- |
| Location | [GeoJS](https://www.geojs.io/) | Nothing extra; it uses your internet address |
| Weather and time zone | [Open-Meteo](https://open-meteo.com/) | The approximate location |
| GitHub stats | GitHub | Your GitHub username |
| ISS position | [Where the ISS at?](https://wheretheiss.at/) | Nothing extra |

Like any website, each service can see your internet address. The results are saved on the badge in `/state/lcars.json`.

- **Location is approximate.** The city is often a nearby one, and can be wrong on a phone hotspot or VPN. It is looked up again on a different network, or every six hours.
- **Temperatures** use °F or °C to suit the country.
- **On battery**, the screen updates less often and turns Wi-Fi off between updates.

## If something goes wrong

| Problem | What to do |
| --- | --- |
| The badge is not found | Quickly press RESET twice. When the BADGER drive appears, run the installer again. |
| "Different version of the launcher" | Nothing was changed. Back up your badge, then update to the firmware listed above. Installing firmware erases the badge's files. |
| The clock says "SETTING CLOCK" | The badge loses the time when it is fully powered off. It is set again once Wi-Fi connects. |
| A panel says "OLD DATA" or "NO DATA" | The last update failed. It tries again every minute. |
| The badge opens the app list instead | The screen could not load. Run the installer again, or connect with `mpremote repl` to see the error. |
| The launcher does not start | Quickly press RESET twice, then run the installer with `--undo`. |

## Files

| File | Purpose |
| --- | --- |
| [`lcars.py`](../../badge/apps/menu/lcars.py) | The screen itself |
| [`install.py`](./install.py) | Installs and removes it |
| [`make_font.py`](./make_font.py) | Converts a font to the badge's format |
| [`test_install_lcars.py`](../../tests/test_install_lcars.py) | Installer tests: `python3 -m unittest tests.test_install_lcars` |

This is an unofficial fan project. LCARS and Star Trek are trademarks of CBS Studios Inc., which has not endorsed it.
