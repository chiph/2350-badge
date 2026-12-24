import calendar
import importlib.util
import math
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "badge" / "apps" / "menu" / "lcars_sky.py"
SPEC = importlib.util.spec_from_file_location("lcars_sky", SOURCE)
sky = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sky)

# Published by the US Naval Observatory: https://aa.usno.navy.mil/data/api
# place, date, latitude, longitude, UTC offset, sunrise, sunset, moonrise, moonset, percent lit
PUBLISHED = (
    ("Texas", (2026, 12, 24), 32.84, -97.08, -6, "07:28", "17:28", "18:19", "08:16", 99),
    ("Texas", (2027, 1, 1), 32.84, -97.08, -6, "07:31", "17:33", "02:08", "12:58", 31),
    ("Texas", (2027, 3, 8), 32.84, -97.08, -6, "06:48", "18:31", "06:46", "19:04", 0),
    ("Texas", (2027, 6, 21), 32.84, -97.08, -5, "06:21", "20:40", "22:51", "08:30", 94),
    ("Sydney", (2027, 1, 15), -33.87, 151.21, 11, "05:59", "20:09", "12:34", "23:53", 42),
    ("London, no moonset", (2027, 4, 10), 51.51, -0.13, 1, "06:16", "19:48", "07:17", None, 14),
    ("Quito, no moonrise", (2027, 9, 23), -0.18, -78.47, -5, "06:03", "18:09", None, "12:22", 47),
    ("Tromso, polar night", (2026, 12, 24), 69.65, 18.96, 1, None, None, None, None, 100),
    ("Tokyo", (2028, 2, 29), 35.68, 139.69, 9, "06:12", "17:36", "07:33", "21:14", 12),
)
TOLERANCE_MINUTES = 3


class LcarsSkyTest(unittest.TestCase):
    def check_time(self, expected, actual, midnight):
        if expected is None or actual is None:
            self.assertEqual(expected, actual)
            return
        hours, minutes = expected.split(":")
        self.assertAlmostEqual(int(hours) * 60 + int(minutes), (actual - midnight) / 60, delta=TOLERANCE_MINUTES)

    def test_times_match_published_ones(self):
        for place, date, lat, lon, offset, sunrise, sunset, moonrise, moonset, _ in PUBLISHED:
            midnight = calendar.timegm(date + (0, 0, 0)) - offset * 3600
            sun = sky.crossings(sky.sun_height, midnight, lat, lon)
            moon = sky.crossings(sky.moon_height, midnight, lat, lon)
            for name, expected, actual in zip(
                ("sunrise", "sunset", "moonrise", "moonset"), (sunrise, sunset, moonrise, moonset), sun + moon
            ):
                with self.subTest(place=place, date=date, event=name):
                    self.check_time(expected, actual, midnight)

    def test_phase_matches_published_light(self):
        for place, date, _, _, offset, *_, lit in PUBLISHED:
            with self.subTest(place=place, date=date):
                turned, _ = sky.phase(calendar.timegm(date + (12, 0, 0)) - offset * 3600)
                self.assertAlmostEqual(50 * (1 - math.cos(math.radians(turned))), lit, delta=2)

    def test_phase_names_on_known_dates(self):
        for when, name in (
            ((2026, 12, 24, 1, 28, 0), "FULL MOON"),
            ((2026, 12, 30, 18, 59, 0), "LAST QUARTER"),
            ((2027, 1, 15, 20, 34, 0), "FIRST QUARTER"),
            ((2027, 3, 8, 9, 29, 0), "NEW MOON"),
            ((2027, 1, 4, 0, 0, 0), "WANING CRESCENT"),
            ((2027, 1, 11, 0, 0, 0), "WAXING CRESCENT"),
            ((2027, 1, 19, 0, 0, 0), "WAXING GIBBOUS"),
            ((2026, 12, 27, 0, 0, 0), "WANING GIBBOUS"),
        ):
            with self.subTest(when=when):
                self.assertEqual(sky.phase(calendar.timegm(when))[1], name)


if __name__ == "__main__":
    unittest.main()
