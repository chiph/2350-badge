#!/usr/bin/env python3
"""Install the LCARS start screen on a Universe 2026 badge, or remove it again.

    python3 tools/lcars/install.py                    install or update
    python3 tools/lcars/install.py --font LCARS.ttf   install with your own font
    python3 tools/lcars/install.py --undo             put the old launcher back

It shows what it will do and asks before writing anything. See README.md.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MENU = REPO / "badge" / "apps" / "menu"
sys.path.insert(0, str(REPO / ".github" / "skills" / "hyb26-skill" / "scripts"))

import badge_serial  # noqa: E402
from deploy_app import candidate_mounts, find_mount  # noqa: E402
from skill_paths import find_apps_dir  # noqa: E402

INIT = "apps/menu/__init__.py"
APP = "apps/menu/app.py"
LCARS = "apps/menu/lcars.py"
FONT = "apps/menu/lcars.af"
INTRO = "startup/__init__.py"
# written in this order, so the launcher only switches over once the rest is in place
MANAGED = (
    "apps/menu/lcars_sky.py",
    "apps/menu/lcars_map.png",
    "apps/menu/lcars_moon.png",
    FONT,
    LCARS,
    INIT,
)
# earlier versions also changed the app list and the intro, so --undo can put them back
RESTORABLE = (APP, *MANAGED, INTRO)
BACKUPS = ".badge-app-backups"


class InstallError(RuntimeError):
    pass


def read_source(path: Path) -> bytes:
    """Read a file from the repo, undoing any Windows line endings Git added."""
    data = path.read_bytes()
    return data.replace(b"\r\n", b"\n") if path.suffix == ".py" else data


def read_badge(path: Path) -> bytes | None:
    return path.read_bytes() if path.is_file() else None


def check_launcher(system: Path) -> None:
    """Refuse a badge whose other launcher files are from a different version."""
    if b"SHOW_EXPEDITION" in (read_badge(system / APP) or b"") or b"SHOW_INTRO" in (read_badge(system / INTRO) or b""):
        raise InstallError(
            "This badge has an earlier version of LCARS that also changed the app list or intro. "
            "Nothing was changed. Run this again with --undo, then install."
        )
    menu = system / "apps" / "menu"
    names = [path.name for path in sorted(MENU.iterdir()) if path.suffix in (".py", ".mpy", ".p3d")]
    # app.py is left alone, and may have the menu icon patch
    names = [name for name in names if f"apps/menu/{name}" not in (*MANAGED, APP)]
    different = [name for name in names if read_badge(menu / name) != read_source(MENU / name)]
    if different:
        raise InstallError(
            "This badge has a different version of the launcher, so LCARS could stop it from "
            f"starting. Nothing was changed.\nFiles that do not match: {', '.join(different)}\n"
            "LCARS needs the October 2026 firmware; see tools/lcars/README.md."
        )


def convert_font(path: Path) -> bytes:
    try:
        from make_font import convert
    except ImportError as error:
        raise InstallError("Converting a font needs freetype-py: python3 -m pip install freetype-py") from error
    if not path.is_file():
        raise InstallError(f"Font not found: {path}")
    try:
        return convert(str(path))
    except Exception as error:
        raise InstallError(f"Could not convert {path.name}: {error}") from error


def plan_install(system: Path, font: Path | None) -> tuple[dict[str, bytes], list[str]]:
    """Return the files that need writing and anything worth telling the user."""
    wanted = {name: read_source(REPO / "badge" / name) for name in MANAGED if name != FONT}
    notes = []

    if font is not None:
        wanted[FONT] = convert_font(font)
    elif (MENU / "lcars.af").is_file():
        wanted[FONT] = (MENU / "lcars.af").read_bytes()
    elif not (system / FONT).is_file():
        notes.append("No LCARS font: the screen will use Mona Sans. Add one with --font.")

    return {name: data for name, data in wanted.items() if read_badge(system / name) != data}, notes


def write_file(path: Path, data: bytes) -> None:
    temporary = path.with_name(path.name + ".new")
    with open(temporary, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)
    if path.read_bytes() != data:
        raise InstallError(f"{path} did not copy correctly.")


def back_up(system: Path) -> Path:
    fresh = not (system / LCARS).is_file()
    folder = system / BACKUPS / f"lcars-{datetime.now():%Y%m%d-%H%M%S-%f}"
    folder.mkdir(parents=True)
    existed = {}
    for name in MANAGED:
        data = read_badge(system / name)
        existed[name] = data is not None
        if data is not None:
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            write_file(folder / name, data)
    write_file(folder / "manifest.json", json.dumps({"fresh": fresh, "existed": existed}, indent=2).encode())
    return folder


def restore(system: Path, folder: Path) -> None:
    existed = json.loads((folder / "manifest.json").read_text())["existed"]
    # the launcher goes back first, so it never looks for files that have gone
    for name in reversed(RESTORABLE):
        if name not in existed:
            continue
        if existed[name]:
            write_file(system / name, (folder / name).read_bytes())
        else:
            (system / name).unlink(missing_ok=True)


def apply(system: Path, changes: dict[str, bytes]) -> Path:
    folder = back_up(system)
    try:
        for name in MANAGED:
            if name in changes:
                write_file(system / name, changes[name])
    except BaseException:
        print("Something went wrong; putting the old files back.", file=sys.stderr)
        try:
            restore(system, folder)
        except OSError as error:
            raise InstallError(
                f"The old files could not be put back either ({error}). Reconnect the badge, quickly press "
                "RESET twice, and run this again with --undo."
            ) from error
        raise
    return folder


def find_original(system: Path) -> Path:
    """Return the newest backup made before LCARS was on the badge."""
    for manifest in sorted((system / BACKUPS).glob("lcars-*/manifest.json"), reverse=True):
        if json.loads(manifest.read_text())["fresh"]:
            return manifest.parent
    raise InstallError(
        "No backup from before LCARS was found on this badge, so there is nothing to undo. "
        "Backups are only made when this script installs LCARS."
    )


def open_badge(mount: Path | None, port: str | None) -> Path:
    if mount is not None:
        return find_mount(mount)
    mounted = [path for path in candidate_mounts() if path.is_dir()]
    if mounted:
        if port is not None:
            raise InstallError(
                "A BADGER volume is already mounted, so --port cannot identify which badge it belongs to. "
                "Pass --mount /path/to/BADGER for the mounted badge, or eject it before using --port."
            )
        return find_mount(None)
    try:
        mpremote = badge_serial.mpremote_command()
        port = port or badge_serial.find_port(mpremote)
        print(f"Restarting the badge on {port} in USB Disk Mode...")
        found = badge_serial.disk_mode(mpremote, port, 40)
    except badge_serial.SerialError as error:
        raise InstallError(f"{error}\n\nOr quickly press RESET twice, wait for BADGER to appear, and try again.") from error
    if found is None:
        raise InstallError("BADGER did not appear. Quickly press RESET twice, wait for it, and try again.")
    time.sleep(2)
    return found


def confirm(question: str) -> bool:
    try:
        return input(f"{question} [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
        return False


def install(system: Path, args: argparse.Namespace) -> None:
    check_launcher(system)
    changes, notes = plan_install(system, args.font)
    for note in notes:
        print(f"Note: {note}")
    if not changes:
        print("LCARS is already installed and up to date.")
        return
    print("Files to change on the badge:")
    for name in changes:
        print(f"  {'replace' if (system / name).is_file() else 'add    '}  {name}")
    if args.dry_run:
        print("Dry run: nothing was changed.")
    elif args.yes or confirm("Back up the current files and install LCARS?"):
        folder = apply(system, changes)
        print(f"LCARS is installed. Backup: {folder.relative_to(system)}")
        print("Touch the BACK pad in the app list to open it. To always start on it, select 47-1701 there.")
        print("Set your Wi-Fi and GitHub username in the badge's Settings app if you have not already.")
    else:
        print("Nothing was changed.")


def undo(system: Path, args: argparse.Namespace) -> None:
    folder = find_original(system)
    print(f"This puts back the launcher saved in {folder.relative_to(system)}.")
    if args.dry_run:
        print("Dry run: nothing was changed.")
    elif args.yes or confirm("Remove LCARS?"):
        restore(system, folder)
        print("LCARS is removed and the old launcher is back.")
    else:
        print("Nothing was changed.")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--font", type=Path, help="TTF or OTF font to convert and use for the screen")
    parser.add_argument("--undo", action="store_true", help="remove LCARS and restore the launcher it replaced")
    parser.add_argument("--dry-run", action="store_true", help="show what would change without writing anything")
    parser.add_argument("--yes", action="store_true", help="do not ask anything")
    parser.add_argument("--mount", type=Path, help="BADGER drive, if it is not found automatically")
    parser.add_argument("--port", help="serial port, if more than one badge is connected")
    parser.add_argument("--no-eject", action="store_true", help="leave BADGER open afterwards")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    mount = None
    status = 0
    try:
        mount = open_badge(args.mount, args.port)
        system = find_apps_dir(mount).parent
        (undo if args.undo else install)(system, args)
    except (InstallError, OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        print(f"error: {error}", file=sys.stderr)
        status = 1
    if mount is not None and not args.no_eject:
        try:
            status = badge_serial.eject(mount, 40) or status
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            print(f"error: {error}\nEject BADGER yourself before unplugging the badge.", file=sys.stderr)
            status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(main())
