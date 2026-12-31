# LCARS start screen

An LCARS-style start screen for the GitHub Universe 2026 badge. It is optional: open it from the app list with BACK, or [have the badge start on it](#start-on-lcars).

<img src="./screenshot.png" width="480" alt="LCARS screen with a clock, weather, GitHub stats, a picture of the moon with sun and moon times, and battery and storage">

The top shows the time, date, and Wi-Fi status. Below it are four sections, and you choose what each one shows:

| Panel | What it shows |
| --- | --- |
| Weather | Conditions where you are now |
| Forecast | Tomorrow's weather and chance of rain |
| Sky | The moon's phase, and when the sun and moon rise (▲) and set (▼) today |
| GitHub | Your followers, repositories, contributions, and the last 12 weeks of activity |
| ISS | The position of the International Space Station |
| Systems | Battery level, free storage for apps, and a tilt gauge |

## Use it

| Button | What it does |
| --- | --- |
| UP, DOWN | Highlight **47-1701**, **PANELS**, or **APPS** in the sidebar |
| SELECT | Use the highlighted one: **47-1701** sets the [start screen](#start-on-lcars), **PANELS** changes the panels, and **APPS** opens the app list |
| BACK | Open LCARS from the app list |
| HOME | Leave an app and return to your start screen: the app list, or LCARS if you chose that |

BACK is a touch pad: the large round one just below SELECT. The other controls work with either the buttons or the touch pads. To check which pad is which, open **Input Test** in the app list and touch them.

To change the panels, open **PANELS**. Move the white box with the direction buttons, press SELECT until the section shows what you want, then press BACK. If another section already has that panel, the two trade places. Your choices are saved on the badge.

### Start on LCARS

The badge starts on the app list until you change it:

1. In the app list, touch BACK to open LCARS.
2. Press UP until **47-1701** is highlighted. The top right of the screen shows **START ON LCARS: OFF**.
3. Press SELECT. A message at the top confirms that it is now **ON** and that the badge will start on LCARS.

LCARS now opens when the badge starts and when you press HOME in an app. To go back to starting on the app list, do the same again to turn it **OFF**. The choice is saved on the badge and kept when you update.

## Before you start

You need:

- A Universe 2026 badge with the October 2026 firmware, [mona-os-V4.0.d71d98d](https://github.com/badger/home/releases/tag/mona-os-V4.0.d71d98d). The installer checks this and stops if your launcher is a different version. It will not work on a 2025 badge.
- A USB-C cable that carries data.
- Python 3.10 or newer on your computer.

## What changes on your badge

LCARS is part of the launcher, so the installer updates the launcher's files. By default, the badge still starts, looks, and works as before, except that BACK in the app list opens LCARS.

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

   It lists the files it will change and asks before writing anything. If you agree, it makes a backup, copies the files, and restarts the badge.

4. On the badge, open **Settings** and enter your Wi-Fi network, password, and GitHub username.

On Windows, use `python` instead of `python3`, and `.venv\Scripts\activate` to activate the virtual environment.

To update, get the latest version of this repository and run the installer again. Your panels and start screen are kept.

### Options

| Option | What it does |
| --- | --- |
| `--font FILE` | Use your own font |
| `--dry-run` | Show what would change without writing anything |
| `--undo` | Remove LCARS |
| `--mount PATH` | Select this BADGER drive directly |
| `--port PORT` | Select this badge's serial port when more than one badge is connected |
| `--yes` | Do not ask anything |
| `--no-eject` | Leave the BADGER drive mounted after the installer finishes |

If a BADGER drive is already mounted, use `--mount PATH` to select it. When using `--port`, eject any mounted BADGER drive first so the installer does not mistake a different badge's drive for the selected badge.

## Remove

```bash
python3 tools/lcars/install.py --undo
```

This puts back the launcher that was on the badge before LCARS. Your apps and their saved data are not affected. Backups stay on the badge in the hidden folder `.badge-app-backups`.

## How it gets its data

| Data | Source | What is sent |
| --- | --- | --- |
| Location | [GeoJS](https://www.geojs.io/) | Nothing extra; it uses your internet address |
| Weather and time zone | [Open-Meteo](https://open-meteo.com/) | The approximate location |
| GitHub stats | GitHub | Your GitHub username |
| ISS position | [Where the ISS at?](https://wheretheiss.at/) | Nothing extra |

Sun and moon times are worked out on the badge from the date and your approximate location, and are usually within a minute or two. Panels you are not showing do not download anything, except the weather, which also sets the time zone.

Like any website, each service can see your internet address. The badge caches location, weather, and GitHub data in `/state/lcars.json`. GitHub profile stats and contributions refresh independently, so a successful update of one does not delay retries for the other.

- **Location is approximate.** The city is often a nearby one, and can be wrong on a phone hotspot or VPN. It is looked up again on a different network, or every six hours.
- **Temperatures** use °F or °C to suit the country.
- **On battery**, the screen updates less often and turns Wi-Fi off between updates.
- **Opening the app list** turns Wi-Fi off. Apps that need it connect for themselves.

## If something goes wrong

| Problem | What to do |
| --- | --- |
| The badge is not found | Quickly press RESET twice. When the BADGER drive appears, run the installer again. |
| "Different version of the launcher" | Nothing was changed. Back up your badge, then update to the firmware listed above. Installing firmware erases the badge's files. |
| "Earlier version of LCARS" | Nothing was changed. Run the installer with `--undo`, then install again. |
| The clock says "SETTING CLOCK" | The badge loses the time when it is fully powered off. It is set again once Wi-Fi connects. |
| A panel says "OLD DATA" or "NO DATA" | The last update failed. It tries again every minute. |
| LCARS does not open, or goes back to the app list | The screen could not load. Run the installer again, or connect with `mpremote repl` to see the error. |
| The launcher does not start | Quickly press RESET twice, then run the installer with `--undo`. |

## Files

| File | Purpose |
| --- | --- |
| [`lcars.py`](../../badge/apps/menu/lcars.py) | The screen itself |
| [`lcars_sky.py`](../../badge/apps/menu/lcars_sky.py) | Works out the sun and moon times and the moon's phase |
| [`install.py`](./install.py) | Installs and removes it |
| [`make_font.py`](./make_font.py) | Converts a font to the badge's format |
| [`test_install_lcars.py`](../../tests/test_install_lcars.py) | Installer tests: `python3 -m unittest tests.test_install_lcars` |
| [`test_lcars_cache.py`](../../tests/test_lcars_cache.py) | GitHub cache tests: `python3 -m unittest tests.test_lcars_cache` |
| [`test_lcars_sky.py`](../../tests/test_lcars_sky.py) | Checks the sun and moon against US Naval Observatory data: `python3 -m unittest tests.test_lcars_sky` |

The moon picture is from [NASA's Goddard Space Flight Center](https://images.nasa.gov/details/GSFC_20171208_Archive_e001861).

## Disclaimer

This interface is inspired by the LCARS computer interface featured in Star Trek, originally designed by Michael Okuda.

Star Trek and all related trademarks and intellectual property belong to their respective owners, including Paramount.

This is an independently fan-developed project and is not affiliated with, endorsed by, or sponsored by Paramount or Star Trek.
