# Menu

The badge's home screen: a launcher that lists every installed app and starts the one you pick.

## Usage

Use the LEFT, RIGHT, UP, and DOWN buttons to move between app icons and SELECT to launch the highlighted app. Apps appear automatically when they contain an `__init__.py` and a 24x24 `icon.png`.

The Mona's Expedition tile is hidden. Set `SHOW_EXPEDITION = True` in `app.py` to bring it back, along with the infrared (IR) beacon listener that unlocks achievements. Saved progress is kept either way.

The animated 3D Mona in the lower-right corner is also hidden. Set `SHOW_MONA = True` in `__init__.py` to bring her back.
