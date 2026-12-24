"""Sun and moon times and the moon's phase, worked out without a network."""

import math

J2000 = 946728000  # noon on 1 January 2000, in Unix time
DAY = 86400
STEP = 3600
# how far below the horizon the sun's centre is when its edge appears
SUN_HORIZON = -0.833
PRINCIPAL_DEGREES = 10
PHASES = (
    "NEW MOON",
    "WAXING CRESCENT",
    "FIRST QUARTER",
    "WAXING GIBBOUS",
    "FULL MOON",
    "WANING GIBBOUS",
    "LAST QUARTER",
    "WANING CRESCENT",
)
# Angles as (degrees at J2000, degrees per day), in units of 1e-8 degrees. Whole
# numbers keep them exact, as the badge's floats only hold about seven digits.
SUN_LONGITUDE = (28046646000, 98564736)
SUN_ANOMALY = (35752910920, 98560028)
MOON_LONGITUDE = (21831644770, 1317639648)
MOON_ELONGATION = (29785019210, 1219074912)
MOON_ANOMALY = (13496339640, 1306499295)
MOON_NODE = (9327209500, 1322935024)
SIDEREAL = (28046061837, 36098564737)
TURN = 36000000000


def angle(terms, when):
    """An angle in radians that has been turning steadily since J2000."""
    start, rate = terms
    return math.radians((start + rate * (when - J2000) // DAY) % TURN / 100000000)


def sun_longitude(when):
    m = angle(SUN_ANOMALY, when)
    return angle(SUN_LONGITUDE, when) + math.radians(1.914602 * math.sin(m) + 0.019993 * math.sin(2 * m) - 0.00569)


def moon_position(when):
    """The moon's ecliptic longitude and latitude in radians, and distance in km."""
    d, m = angle(MOON_ELONGATION, when), angle(SUN_ANOMALY, when)
    n, f = angle(MOON_ANOMALY, when), angle(MOON_NODE, when)
    sin, cos = math.sin, math.cos
    longitude = (
        6.288774 * sin(n) + 1.274027 * sin(2 * d - n) + 0.658314 * sin(2 * d) + 0.213618 * sin(2 * n)
        - 0.185116 * sin(m) - 0.114332 * sin(2 * f) + 0.058793 * sin(2 * d - 2 * n) + 0.057066 * sin(2 * d - m - n)
        + 0.053322 * sin(2 * d + n) + 0.045758 * sin(2 * d - m) - 0.040923 * sin(m - n) - 0.034720 * sin(d)
        - 0.030383 * sin(m + n)
    )
    latitude = (
        5.128122 * sin(f) + 0.280602 * sin(n + f) + 0.277693 * sin(n - f) + 0.173237 * sin(2 * d - f)
        + 0.055413 * sin(2 * d - n + f) + 0.046271 * sin(2 * d - n - f) + 0.032573 * sin(2 * d + f)
        + 0.017198 * sin(2 * n + f)
    )
    distance = 385001 - 20905 * cos(n) - 3699 * cos(2 * d - n) - 2956 * cos(2 * d) - 570 * cos(2 * n)
    return angle(MOON_LONGITUDE, when) + math.radians(longitude), math.radians(latitude), distance


def altitude(longitude, latitude, when, lat, lon):
    """Degrees above the horizon of a point given in ecliptic coordinates."""
    tilt = math.radians(23.436)
    x = math.cos(latitude) * math.cos(longitude)
    y = math.cos(tilt) * math.cos(latitude) * math.sin(longitude) - math.sin(tilt) * math.sin(latitude)
    z = math.sin(tilt) * math.cos(latitude) * math.sin(longitude) + math.cos(tilt) * math.sin(latitude)
    here = angle(SIDEREAL, when) + math.radians(lon)
    lat = math.radians(lat)
    height = math.sin(lat) * z + math.cos(lat) * (x * math.cos(here) + y * math.sin(here))
    return math.degrees(math.asin(max(-1, min(1, height))))


def sun_height(when, lat, lon):
    return altitude(sun_longitude(when), 0, when, lat, lon) - SUN_HORIZON


def moon_height(when, lat, lon):
    longitude, latitude, distance = moon_position(when)
    parallax = math.degrees(math.asin(6378 / distance))
    return altitude(longitude, latitude, when, lat, lon) - 0.7275 * parallax + 0.567


def crossings(height, start, lat, lon):
    """When something rises and sets in the day from start, as Unix times or None."""
    rises = sets = None
    before = height(start, lat, lon)
    for early in range(start, start + DAY, STEP):
        after = height(early + STEP, lat, lon)
        if (before < 0) != (after < 0):
            low, high = early, early + STEP
            while high - low > 15:
                middle = (low + high) // 2
                if (height(middle, lat, lon) < 0) == (before < 0):
                    low = middle
                else:
                    high = middle
            if before < 0:
                rises = high if rises is None else rises
            else:
                sets = high if sets is None else sets
        before = after
    return rises, sets


def phase(when):
    """How far the moon is round from the sun in degrees (180 is full), and its name."""
    turned = math.degrees(moon_position(when)[0] - sun_longitude(when)) % 360
    quarter = round(turned / 90)
    if abs(turned - quarter * 90) <= PRINCIPAL_DEGREES:
        return turned, PHASES[quarter % 4 * 2]
    return turned, PHASES[int(turned // 90) * 2 + 1]
