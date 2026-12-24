# Menu

The badge's home screen: a launcher that lists every installed app and starts the one you pick.

## Usage

Use the LEFT, RIGHT, UP, and DOWN buttons to move between app icons and SELECT to launch the highlighted app. Apps appear automatically when they contain an `__init__.py` and a 24x24 `icon.png`.

## LCARS screen

The launcher includes an optional LCARS-style screen with the time, weather, GitHub stats, and more. Press BACK in the app list to open it, and SELECT to return.

## Settings

The launcher starts out as it comes on a new badge. To change it, edit these settings, or let the [LCARS installer](../../../tools/lcars/README.md) set them for you:

| Setting | File | Default | What it does |
| --- | --- | --- | --- |
| `START_ON_LCARS` | `__init__.py` | `False` | Start on the LCARS screen, and return to it with HOME |
| `SHOW_MONA` | `__init__.py` | `True` | Show the 3D Mona in the corner of the app list |
| `SHOW_EXPEDITION` | `app.py` | `True` | Show the Mona's Expedition tile and listen for the infrared (IR) beacons that unlock achievements. Progress is kept if you turn it off. |
