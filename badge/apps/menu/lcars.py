import gc
import math
import sys
import time

import fetch
import lcars_sky
import missing_details
import ntptime
import ui
import wifi
from badgeware import State

try:
    import secrets
except ImportError:
    secrets = None

FONT_FILE = "/system/apps/menu/lcars.af"
MAP_FILE = "/system/apps/menu/lcars_map.png"
MOON_FILE = "/system/apps/menu/lcars_moon.png"

# finds the rough location of the internet connection, so the city can be a nearby one
PLACE_URL = "https://get.geojs.io/v1/ip/geo.json"
WEATHER_URL = (
    "https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
    "&current=temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m"
    "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
    "&forecast_days=2&timezone=auto"
    "&temperature_unit={units}&wind_speed_unit={wind}"
)
USER_URL = "https://api.github.com/users/{user}"
CONTRIBS_URL = "https://github.com/{user}.contribs"
ISS_URL = "https://api.wheretheiss.at/v1/satellites/25544"
HEADERS = {"User-Agent": "GitHub Universe Badge 2026"}

MINUTE = 60_000
RETRY_MS = MINUTE
CLOCK_SYNC_MS = 360 * MINUTE
# the clock restarts in 2021 after a full power-off, until Wi-Fi sets it again
CLOCK_VALID_YEAR = 2025
GRAPH_WEEKS = 12
FAHRENHEIT_COUNTRIES = ("US", "PR", "GU", "VI", "AS", "MP", "BS", "BZ", "KY", "PW", "FM", "MH", "LR")

orange = color.rgb(255, 153, 0)
tan = color.rgb(255, 204, 153)
lilac = color.rgb(204, 153, 204)
blue = color.rgb(153, 153, 255)
rust = color.rgb(204, 102, 102)
black = color.rgb(0, 0, 0)
dim = color.rgb(60, 60, 110)
white = color.rgb(255, 255, 255)
shadow = color.rgb(0, 0, 0, 225)

SIDEBAR = 56
LEFT = SIDEBAR + 8
RIGHT = 318
UPPER_BAR = 66
LOWER_BAR = 77
BAR = 7
GAP = 4
PANEL_TOP = 91
PANEL_WIDTH = (RIGHT - LEFT - 8) // 2
PANEL_HEIGHT = 73
PANEL_PITCH = PANEL_HEIGHT + 3
HEADER = 14
CLOCK_SIZE = 62
CAPITAL_HEIGHT = 0.75
START_TOP = 122
CONFIRM_MS = 3000
CHOOSE_TOP = 167
APPS_TOP = 211

# what UP and DOWN move between in the sidebar; "start" is the block with the registry number
SIDEBAR_ITEMS = ("start", "panels", "apps")

# the four sections show any of these: top left, top right, bottom left, bottom right
PANELS = ("weather", "forecast", "sky", "github", "iss", "systems")
DEFAULT_PANELS = ["weather", "github", "sky", "systems"]

WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
CONDITIONS = (
    (1, "CLEAR"),
    (2, "PART CLOUDY"),
    (3, "OVERCAST"),
    (48, "FOG"),
    (57, "DRIZZLE"),
    (67, "RAIN"),
    (77, "SNOW"),
    (82, "SHOWERS"),
    (86, "SNOW SHOWERS"),
    (99, "THUNDERSTORM"),
)


def condition(code):
    for highest, name in CONDITIONS:
        if code <= highest:
            return name
    return "UNKNOWN"


def setting(key):
    return str(getattr(secrets, key, "") or "").strip()


def clock_valid():
    return time.gmtime()[0] >= CLOCK_VALID_YEAR


def elbow(width, height, bar, rising):
    """An LCARS corner: a sidebar of the given width turning into a bar, at 0, 0."""
    outer, inner = 24, 12
    points = [vec2(0, 0), vec2(SIDEBAR, 0)]
    for step in range(9):
        angle = math.radians(step * 90 / 8)
        points.append(vec2(SIDEBAR + inner - inner * math.cos(angle), height - bar - inner + inner * math.sin(angle)))
    points += [vec2(width, height - bar), vec2(width, height)]
    for step in range(9):
        angle = math.radians(step * 90 / 8)
        points.append(vec2(outer - outer * math.sin(angle), height - outer + outer * math.cos(angle)))
    if rising:
        points = [vec2(point.x, height - point.y) for point in points]
    return shape.custom(points)


class Feed:
    """One thing to download, how often, and what became of the last attempt."""

    def __init__(self, name, url, every, battery_every, use, panel=None):
        self.name = name
        # the only panel that needs this, or None if it is always wanted
        self.panel = panel
        self.url = url
        self.every = every
        self.battery_every = battery_every
        self.use = use
        self.got_at = None
        self.retry_at = 0
        self.failed = False

    def due(self, charging):
        if self.url is None or badge.ticks < self.retry_at:
            return False
        every = self.every if charging else self.battery_every
        return self.failed or self.got_at is None or badge.ticks - self.got_at >= every

    def succeeded(self):
        self.got_at = badge.ticks
        self.failed = False

    def fail(self, reason):
        print("LCARS: %s: %s" % (self.name, reason))
        self.failed = True
        self.retry_at = badge.ticks + RETRY_MS


class Dashboard:
    def __init__(self):
        self.data = {
            "city": "",
            "lat": None,
            "lon": None,
            "units": "celsius",
            "place_ssid": "",
            "place_at": 0,
            "offset": None,
            "weather": None,
            "weather_at": 0,
            "github": None,
            "github_user_at": 0,
            "github_contribs_at": 0,
            "user": "",
            "panels": DEFAULT_PANELS,
            # read by the launcher, to open this screen before the app list
            "start": False,
        }
        State.load("lcars", self.data)
        self.panels = list(self.data["panels"])
        if len(self.panels) != 4 or len(set(self.panels)) != 4 or not set(self.panels) <= set(PANELS):
            self.panels = list(DEFAULT_PANELS)
        self.user = setting("GITHUB_USERNAME")
        if self.data["user"] != self.user:
            self.data["user"] = self.user
            self.data["github"] = None
            self.data["github_user_at"] = 0
            self.data["github_contribs_at"] = 0
        self.ssid = "" if missing_details.missing("WIFI_SSID") else setting("WIFI_SSID")
        self.iss = None

        user_url = USER_URL.format(user=self.user) if self.user else None
        contribs_url = CONTRIBS_URL.format(user=self.user) if self.user else None
        self.place_feed = Feed("location", PLACE_URL, 360 * MINUTE, 360 * MINUTE, self.use_place)
        self.weather_feed = Feed("weather", self.weather_url(), 15 * MINUTE, 30 * MINUTE, self.use_weather)
        self.user_feed = Feed("github", user_url, 60 * MINUTE, 120 * MINUTE, self.use_user, "github")
        self.contribs_feed = Feed("contributions", contribs_url, 60 * MINUTE, 120 * MINUTE, self.use_contribs, "github")
        self.iss_feed = Feed("iss", ISS_URL, MINUTE, 15 * MINUTE, self.use_iss, "iss")
        self.feeds = (self.place_feed, self.weather_feed, self.iss_feed, self.user_feed, self.contribs_feed)
        self.resume_cached()

        self.request = None
        self.loading = None
        self.synced_at = None
        self.sync_retry_at = 0
        self.wifi_retry_at = 0

        try:
            self.font = font.load(FONT_FILE)
            self.font_scale = 1.0
        except OSError:
            self.font = missing_details.mona_sans()
            self.font_scale = 0.8
        self.map = image.load(MAP_FILE)
        self.moon = image.load(MOON_FILE)
        self.sky = None
        self.sky_key = None
        self.highlighted = "apps"
        self.confirm_until = 0
        # the section being changed, or None on the normal screen
        self.slot = None
        self.before = None
        self.upper_elbow = elbow(196, UPPER_BAR + BAR - 31, BAR, False)
        self.lower_elbow = elbow(150, 42, BAR, True)
        self.tilt = ui.Tilt()
        self.canvas = image(screen.width, screen.height)
        self.canvas.antialias = image.X2
        self.drawn = None

    def resume_cached(self):
        """Carry on from what was saved before the last restart, if it is still fresh."""
        if not clock_valid():
            return
        saved = []
        if self.data["github"] is not None:
            saved.extend((("github_user", self.user_feed), ("github_contribs", self.contribs_feed)))
        if self.data["weather"] and "next" in self.data["weather"]:
            saved.append(("weather", self.weather_feed))
        if self.data["place_ssid"] == self.ssid:
            saved.append(("place", self.place_feed))
        now = time.time()
        for key, feed in saved:
            saved_at = self.data[key + "_at"]
            age = (now - saved_at) * 1000
            if saved_at and 0 <= age < feed.every:
                feed.got_at = badge.ticks - age

    def weather_url(self):
        if self.data["lat"] is None:
            return None
        fahrenheit = self.data["units"] == "fahrenheit"
        return WEATHER_URL.format(
            lat=self.data["lat"], lon=self.data["lon"], units=self.data["units"], wind="mph" if fahrenheit else "kmh"
        )

    # network

    def drop_request(self):
        self.request = None
        self.loading = None

    def online(self):
        return bool(self.ssid) and wifi.is_connected()

    def step_network(self):
        if not self.ssid:
            return
        now = badge.ticks
        if self.loading is not None:
            self.step_request()
            return

        charging = ui.read_battery()[0] or badge.usb_connected()
        sync_due = now >= self.sync_retry_at and (self.synced_at is None or now - self.synced_at >= CLOCK_SYNC_MS)
        wanted = (feed for feed in self.feeds if feed.panel is None or feed.panel in self.panels)
        feed = next((feed for feed in wanted if feed.due(charging)), None)
        if feed is None and not sync_due:
            if not charging and wifi.is_connected():
                wifi.disconnect()
            return

        if now < self.wifi_retry_at:
            return
        if not wifi.connect():
            if wifi.status()[0] < 0:
                self.wifi_retry_at = now + RETRY_MS
            return

        if sync_due:
            self.sync_clock()
        elif feed is not None:
            self.loading = feed
            fetch.AsyncFetch.MAX_HEADER_BYTES = 8192
            self.request = fetch.url(feed.url, headers=HEADERS)

    def sync_clock(self):
        try:
            ntptime.settime()
            self.synced_at = badge.ticks
        except (OSError, OverflowError) as reason:
            print("LCARS: clock:", reason)
            self.sync_retry_at = badge.ticks + RETRY_MS

    def step_request(self):
        feed, request = self.loading, self.request
        try:
            if request:
                feed.use(request.json())
                feed.succeeded()
            elif request.error:
                feed.fail(request.error)
            else:
                return
        except (OSError, ValueError, KeyError, TypeError, IndexError) as reason:
            feed.fail(reason)
        self.drop_request()
        gc.collect()

    def save(self, key):
        self.data[key + "_at"] = time.time() if clock_valid() else 0
        State.save("lcars", self.data)

    def use_place(self, reply):
        lat, lon = float(reply["latitude"]), float(reply["longitude"])
        if (lat, lon) != (self.data["lat"], self.data["lon"]):
            self.data["lat"], self.data["lon"] = lat, lon
            self.data["weather"] = None
            self.weather_feed.got_at = None
            self.weather_feed.retry_at = 0
        self.data["city"] = reply.get("city") or reply.get("region") or reply.get("country") or "WEATHER"
        self.data["units"] = "fahrenheit" if reply.get("country_code") in FAHRENHEIT_COUNTRIES else "celsius"
        self.data["place_ssid"] = self.ssid
        self.weather_feed.url = self.weather_url()
        self.save("place")

    def use_weather(self, reply):
        now, day = reply["current"], reply["daily"]
        self.data["offset"] = reply["utc_offset_seconds"]
        self.data["weather"] = {
            "temp": round(now["temperature_2m"]),
            "sky": condition(now["weather_code"]),
            "wind": round(now["wind_speed_10m"]),
            "humidity": round(now["relative_humidity_2m"]),
            "high": round(day["temperature_2m_max"][0]),
            "low": round(day["temperature_2m_min"][0]),
            "next": {
                "day": day["time"][1],
                "sky": condition(day["weather_code"][1]),
                "high": round(day["temperature_2m_max"][1]),
                "low": round(day["temperature_2m_min"][1]),
                "rain": day["precipitation_probability_max"][1],
            },
        }
        self.save("weather")

    def update_github(self, key, values):
        github = self.data["github"] or {"followers": None, "repos": None, "contribs": None, "weeks": []}
        github.update(values)
        self.data["github"] = github
        self.save(key)

    def use_user(self, reply):
        self.update_github("github_user", {"followers": reply["followers"], "repos": reply["public_repos"]})

    def use_contribs(self, reply):
        weeks = [sum(day["count"] for day in week["contribution_days"]) for week in reply["weeks"][-GRAPH_WEEKS:]]
        self.update_github("github_contribs", {"contribs": reply["total_contributions"], "weeks": weeks})

    def use_iss(self, reply):
        self.iss = (float(reply["latitude"]), float(reply["longitude"]), round(float(reply["altitude"])))

    # drawing

    def text(self, target, value, x, y, size, pen, right=False, width=None):
        size *= self.font_scale
        target.font = self.font
        measured, _ = target.measure_text(value, font_size=size)
        if width is not None and measured > width:
            # keep shrunken text on the same baseline as its neighbours
            y += size * (1 - width / measured) * CAPITAL_HEIGHT
            size *= width / measured
            measured = width
        target.pen = pen
        target.text(value, x - measured if right else x, y, size)
        return measured

    def wifi_label(self):
        if not self.ssid:
            return "NOT SET UP"
        if wifi.is_connected():
            return "ONLINE"
        if badge.ticks < self.wifi_retry_at:
            return "NO SIGNAL"
        if self.synced_at is not None:
            return "STANDBY"
        return "CONNECTING"

    def weather_label(self):
        if self.data["lat"] is None and self.ssid:
            return "NO DATA" if self.place_feed.failed else "LOCATING"
        if self.place_feed.failed and self.data["place_ssid"] != self.ssid:
            return "OLD DATA"
        return self.feed_label(self.weather_feed, self.data["weather"] is not None)

    def feed_label(self, feed, has_data):
        if feed.url is None:
            return "NOT SET"
        if self.loading is feed:
            return "UPDATING"
        if feed.failed:
            return "OLD DATA" if has_data else "NO DATA"
        if feed.got_at is None:
            return "OLD DATA" if has_data else "WAITING"
        minutes = int((badge.ticks - feed.got_at) // MINUTE)
        return "%d MIN AGO" % minutes if minutes else "LIVE"

    def draw_frame(self, target):
        def block(pen, top, height, label=""):
            target.pen = pen
            target.rectangle(0, top, SIDEBAR, height)
            if label:
                self.text(target, label, SIDEBAR - 4, top + height - 17, 16, black, right=True)

        block(orange, 0, 28, "2350")
        target.pen = tan
        self.upper_elbow.transform = mat3().translate(0, 31)
        target.shape(self.upper_elbow)
        target.pen = lilac
        self.lower_elbow.transform = mat3().translate(0, LOWER_BAR)
        target.shape(self.lower_elbow)
        for top, bar in ((UPPER_BAR, ((199, 60, orange), (262, 28, rust), (293, 27, tan))), (LOWER_BAR, ((153, 28, blue), (184, 90, lilac), (277, 43, orange)))):
            for left, width, pen in bar:
                target.pen = pen
                target.rectangle(left, top, width, BAR)
        def pen(item, usual):
            return orange if self.highlighted == item else usual

        block(pen("start", blue), START_TOP, 42, "47-1701")
        block(pen("panels", rust), CHOOSE_TOP, APPS_TOP - 3 - CHOOSE_TOP)
        self.text(target, "PANELS", 6, CHOOSE_TOP + 12, 18, black, width=36)
        target.pen = pen("apps", rust)
        target.shape(shape.rounded_rectangle(0, APPS_TOP, SIDEBAR, 240 - APPS_TOP, 0, 0, 0, 14))
        self.text(target, "APPS", 7, APPS_TOP + 3, 20, black, width=32)
        middle = {"start": START_TOP + 13, "panels": CHOOSE_TOP + 21, "apps": APPS_TOP + 14}[self.highlighted]
        target.pen = black
        target.shape(shape.custom([vec2(45, middle - 5), vec2(52, middle), vec2(45, middle + 5)]))

    @staticmethod
    def corner(slot):
        return LEFT + slot % 2 * (PANEL_WIDTH + 8), PANEL_TOP + slot // 2 * PANEL_PITCH

    def draw_header(self, target, slot, title, label, pen):
        left, top = self.corner(slot)
        target.pen = pen
        target.shape(shape.rounded_rectangle(left, top, PANEL_WIDTH, HEADER, HEADER / 2))
        used = self.text(target, title, left + 8, top - 2, 15, black, width=66)
        self.text(target, label, left + PANEL_WIDTH - 8, top - 2, 15, black, right=True, width=PANEL_WIDTH - 22 - used)
        return left, top + HEADER + 3

    def draw_rows(self, target, rows, left, top, width, pen):
        for index, (name, value) in enumerate(rows):
            y = top + index * 18
            used = self.text(target, name, left, y, 18, pen)
            self.text(target, value, left + width, y, 18, tan, right=True, width=width - used - 4)

    def draw_weather(self, target, slot, label):
        left, top = self.draw_header(target, slot, (self.data["city"] or "WEATHER").upper(), label, orange)
        weather = self.data["weather"]
        if weather is None:
            self.text(target, "STAND BY" if self.ssid else "NEEDS WI-FI", left, top + 14, 24, dim)
            return
        self.text(target, "%d\u00b0" % weather["temp"], left, top + 2, 56, tan, width=52)
        rows = (
            weather["sky"],
            "H %d\u00b0  L %d\u00b0" % (weather["high"], weather["low"]),
            "WIND %d  HUM %d%%" % (weather["wind"], weather["humidity"]),
        )
        for index, row in enumerate(rows):
            self.text(target, row, left + PANEL_WIDTH, top + index * 18, 18, orange, right=True, width=PANEL_WIDTH - 56)

    def draw_github(self, target, slot, label):
        left, top = self.draw_header(target, slot, "GITHUB", label, blue)
        github = self.data["github"]
        if github is None:
            self.text(target, "ADD A USERNAME" if not self.user else "STAND BY", left, top + 14, 24, dim, width=PANEL_WIDTH)
            return

        def number(key):
            return "--" if github[key] is None else str(github[key])

        rows = (("FOLLOWERS", number("followers")), ("REPOS", number("repos")), ("CONTRIBS", number("contribs")))
        self.draw_rows(target, rows, left, top, 82, blue)
        weeks = github["weeks"]
        most = max(weeks) if weeks else 0
        for index, count in enumerate(weeks):
            height = 2 + round(48 * count / most) if most else 2
            target.pen = tan if index == len(weeks) - 1 else lilac
            target.rectangle(left + 88 + index * 3, top + 52 - height, 2, height)

    def draw_iss(self, target, slot, label):
        left, top = self.draw_header(target, slot, "ISS", label, lilac)
        map_top = top + 6
        target.blit(self.map, vec2(left, map_top))
        if self.iss is None:
            return
        lat, lon, altitude = self.iss
        rows = (
            "%.1f %s" % (abs(lat), "N" if lat >= 0 else "S"),
            "%.1f %s" % (abs(lon), "E" if lon >= 0 else "W"),
            "%d KM" % altitude,
        )
        for index, row in enumerate(rows):
            self.text(target, row, left + PANEL_WIDTH, top + index * 18, 18, tan, right=True, width=PANEL_WIDTH - self.map.width - 4)

    def draw_forecast(self, target, slot, label):
        weather = self.data["weather"]
        coming = weather and weather.get("next")
        if not coming:
            left, top = self.draw_header(target, slot, "FORECAST", label, orange)
            self.text(target, "STAND BY" if self.ssid else "NEEDS WI-FI", left, top + 14, 24, dim)
            return
        year, month, day = (int(part) for part in coming["day"].split("-"))
        weekday = WEEKDAYS[time.gmtime(time.mktime((year, month, day, 12, 0, 0, 0, 0)))[6]]
        left, top = self.draw_header(target, slot, "FORECAST " + weekday, label, orange)
        self.text(target, "%d\u00b0" % coming["high"], left, top + 2, 56, tan, width=52)
        rain = "--" if coming["rain"] is None else "%d%%" % coming["rain"]
        for index, row in enumerate((coming["sky"], "LOW %d\u00b0" % coming["low"], "RAIN " + rain)):
            self.text(target, row, left + PANEL_WIDTH, top + index * 18, 18, orange, right=True, width=PANEL_WIDTH - 56)

    def update_sky(self):
        """Work out the sky again each hour, or when the place or time zone changes."""
        if not clock_valid():
            self.sky = self.sky_key = None
            return
        local = int(time.time()) + (self.data["offset"] or 0)
        key = (local // 3600, self.data["lat"], self.data["lon"], self.data["offset"])
        if key == self.sky_key:
            return
        self.sky_key = key
        _, lat, lon, offset = key
        times = ("--:--",) * 4
        if lat is not None and offset is not None:
            midnight = local // 86400 * 86400 - offset
            found = lcars_sky.crossings(lcars_sky.sun_height, midnight, lat, lon)
            found += lcars_sky.crossings(lcars_sky.moon_height, midnight, lat, lon)
            minutes = [None if when is None else (when - midnight + 30) // 60 for when in found]
            times = tuple("--" if m is None else "%02d:%02d" % (m // 60, m % 60) for m in minutes)
        self.sky = lcars_sky.phase(local - (offset or 0)) + (times,)

    def draw_moon(self, target, x, y, turned):
        """The moon as seen from here, with the part in shadow darkened."""
        radius = self.moon.width / 2
        southern = (self.data["lat"] or 0) < 0
        disc = shape.circle(0, 0, radius)
        disc.transform = mat3().translate(x, y).rotate(180 if southern else 0)
        target.pen = brush.image(self.moon, mat3().translate(-radius, -radius), image.NEAREST)
        target.shape(disc)

        # the shadow runs from one edge of the disc to the curve where the light ends
        side = -1 if turned < 180 else 1
        if southern:
            side = -side
        light_ends = -side * math.cos(math.radians(turned))
        radius += 1
        edge, curve = [], []
        for step in range(25):
            angle = math.radians(step * 7.5 - 90)
            across, down = radius * math.cos(angle), radius * math.sin(angle)
            edge.append(vec2(x + side * across, y + down))
            curve.append(vec2(x + light_ends * across, y + down))
        target.pen = shadow
        target.shape(shape.custom(edge + curve[::-1]))

    def draw_sky(self, target, slot, _):
        left, top = self.draw_header(target, slot, "SKY", self.sky[1] if self.sky else "", blue)
        if self.sky is None:
            self.text(target, "STAND BY" if self.ssid else "NEEDS WI-FI", left, top + 14, 24, dim)
            return
        turned, _, (sunrise, sunset, moonrise, moonset) = self.sky
        self.draw_moon(target, left + 20, top + 28, turned)
        sun, moon = left + PANEL_WIDTH - 38, left + PANEL_WIDTH
        self.text(target, "SUN", sun, top + 1, 16, orange, right=True)
        self.text(target, "MOON", moon, top + 1, 16, lilac, right=True)
        for y, points, sun_time, moon_time in ((top + 18, 1, sunrise, moonrise), (top + 36, -1, sunset, moonset)):
            middle = y + 10
            target.pen = blue
            target.shape(shape.custom([vec2(left + 44, middle + 3 * points), vec2(left + 47, middle - 3 * points), vec2(left + 50, middle + 3 * points)]))
            self.text(target, sun_time, sun, y, 17, tan, right=True, width=33)
            self.text(target, moon_time, moon, y, 17, tan, right=True, width=33)

    def draw_systems(self, target, slot, label):
        left, top = self.draw_header(target, slot, "SYSTEMS", label, rust)
        rows = (("POWER", "%d%%" % round(ui.read_battery()[1])), ("STORAGE", "%.1f MB FREE" % self.free), ("ATTITUDE", ""))
        self.draw_rows(target, rows, left, top, PANEL_WIDTH, rust)

    def draw_canvas(self, labels):
        target = self.canvas
        target.pen = black
        target.clear()
        self.draw_frame(target)
        self.text(target, "LCARS", RIGHT, 0, 18, orange, right=True)
        self.text(target, self.ssid.upper() or "WI-FI", 262, 46, 18, blue, right=True, width=88)
        self.text(target, self.wifi_label(), RIGHT, 46, 18, tan, right=True, width=52)
        for slot, (panel, label) in enumerate(zip(self.panels, labels)):
            getattr(self, "draw_" + panel)(target, slot, label)
        if self.slot is not None:
            left, top = self.corner(self.slot)
            left, top = left - 5, top - 3
            width = min(left + PANEL_WIDTH + 10, screen.width) - left
            height = min(top + PANEL_PITCH + 2, screen.height) - top
            target.pen = white
            target.rectangle(left, top, width, 2)
            target.rectangle(left, top + height - 2, width, 2)
            target.rectangle(left, top, 2, height)
            target.rectangle(left + width - 2, top, 2, height)

    def draw_live(self):
        now = time.gmtime(time.time() + (self.data["offset"] or 0))
        if clock_valid():
            self.text(screen, "%02d:%02d:%02d" % (now[3], now[4], now[5]), LEFT, 2, CLOCK_SIZE, orange, width=108)
            date = "%s %d %s %d" % (WEEKDAYS[now[6]], now[2], MONTHS[now[1] - 1], now[0])
            stardate = "STARDATE %02d%02d.%02d" % (now[0] % 100, now[1], now[2])
            if self.data["offset"] is None:
                stardate = "UTC TIME"
        else:
            self.text(screen, "--:--:--", LEFT, 2, CLOCK_SIZE, dim, width=108)
            date = "SETTING CLOCK" if self.ssid else "CLOCK NEEDS WI-FI"
            stardate = ""
        if self.slot is not None:
            date, stardate = "SELECT: CHANGE PANEL", "BACK: DONE"
        elif self.highlighted == "start":
            date, stardate = "START ON LCARS: %s" % ("ON" if self.data["start"] else "OFF"), "SELECT: CHANGE"
        self.text(screen, date, RIGHT, 15, 18, tan, right=True)
        self.text(screen, stardate, RIGHT, 30, 18, lilac, right=True)
        if self.confirming():
            self.draw_confirmation()

        for slot, panel in enumerate(self.panels):
            left, top = self.corner(slot)
            if panel == "iss" and self.iss is not None:
                self.draw_station(left, top + HEADER + 9)
            elif panel == "systems":
                self.draw_attitude(left + 54, top + HEADER + 44)

    def confirming(self):
        return self.highlighted == "start" and badge.ticks < self.confirm_until

    def draw_confirmation(self):
        """Cover the clock with what was just set, and what it means."""
        chosen = self.data["start"]
        screen.pen = black
        screen.rectangle(LEFT, 0, screen.width - LEFT, UPPER_BAR)
        self.text(screen, "START ON LCARS: %s" % ("ON" if chosen else "OFF"), LEFT, 0, 42, orange if chosen else rust, width=RIGHT - LEFT)
        opens = "LCARS" if chosen else "THE APP LIST"
        self.text(screen, "SAVED. THE BADGE WILL START ON %s." % opens, LEFT, 41, 18, tan, width=RIGHT - LEFT)

    def draw_station(self, left, top):
        lat, lon, _ = self.iss
        x = left + (lon + 180) / 360 * self.map.width
        y = top + (90 - lat) / 180 * self.map.height
        pulse = (badge.ticks % 1500) / 1500
        screen.pen = color.rgb(255, 153, 0, round(200 * (1 - pulse)))
        screen.shape(shape.circle(x, y, 2 + 6 * pulse))
        screen.pen = tan
        screen.shape(shape.circle(x, y, 1.8))

    def draw_attitude(self, left, top):
        self.tilt.update()
        width = PANEL_WIDTH - 54
        screen.pen = dim
        screen.rectangle(left, top + 4, width, 2)
        screen.rectangle(left + width / 2 - 1, top, 2, 10)
        screen.pen = tan
        screen.rectangle(round(left + (width - 5) * (self.tilt.x + 1) / 2), top, 5, 10)

    # buttons

    def choose_slot(self, slot):
        self.slot = slot
        self.before = list(self.panels)

    def next_panel(self):
        """Show the next panel here, trading places if another section has it."""
        old = self.before[self.slot]
        new = PANELS[(PANELS.index(self.panels[self.slot]) + 1) % len(PANELS)]
        self.panels = [old if panel == new else panel for panel in self.before]
        self.panels[self.slot] = new
        self.data["panels"] = self.panels
        State.save("lcars", self.data)

    def handle_buttons(self):
        """Act on the buttons. Returns True to open the app list."""
        if self.slot is None:
            index = SIDEBAR_ITEMS.index(self.highlighted)
            if badge.pressed(BUTTON_UP):
                index = max(0, index - 1)
            if badge.pressed(BUTTON_DOWN):
                index = min(len(SIDEBAR_ITEMS) - 1, index + 1)
            self.highlighted = SIDEBAR_ITEMS[index]
            if badge.pressed(BUTTON_SELECT):
                if self.highlighted == "apps":
                    self.drop_request()
                    # even while still connecting, as nothing in the app list turns it off
                    wifi.disconnect()
                    return True
                if self.highlighted == "panels":
                    self.choose_slot(0)
                else:
                    self.data["start"] = not self.data["start"]
                    State.save("lcars", self.data)
                    self.confirm_until = badge.ticks + CONFIRM_MS
            return False

        if badge.pressed(BUTTON_BACK):
            self.slot = None
            self.highlighted = "apps"
        elif badge.pressed(BUTTON_SELECT):
            self.next_panel()
        else:
            slot = self.slot
            if badge.pressed(BUTTON_LEFT):
                slot &= ~1
            if badge.pressed(BUTTON_RIGHT):
                slot |= 1
            if badge.pressed(BUTTON_UP):
                slot &= ~2
            if badge.pressed(BUTTON_DOWN):
                slot |= 2
            if slot != self.slot:
                self.choose_slot(slot)
        return False

    def panel_label(self, panel):
        if panel in ("weather", "forecast"):
            return self.weather_label()
        if panel == "github":
            return self.github_label()
        if panel == "iss":
            return self.feed_label(self.iss_feed, self.iss is not None)
        if panel == "systems":
            return "CHARGING" if ui.read_battery()[0] else "ON BATTERY"
        return ""

    def github_label(self):
        github = self.data["github"] or {}
        feeds = (
            (self.user_feed, github.get("followers") is not None or github.get("repos") is not None),
            (self.contribs_feed, github.get("contribs") is not None),
        )
        if any(feed.url is None for feed, _ in feeds):
            return "NOT SET"
        if any(feed.failed for feed, _ in feeds):
            return "OLD DATA" if any(has_data for _, has_data in feeds) else "NO DATA"
        if any(self.loading is feed for feed, _ in feeds):
            return "UPDATING"
        if any(feed.got_at is None for feed, _ in feeds):
            return "OLD DATA" if any(has_data for _, has_data in feeds) else "WAITING"
        minutes = max(int((badge.ticks - feed.got_at) // MINUTE) for feed, _ in feeds)
        return "%d MIN AGO" % minutes if minutes else "LIVE"

    def update(self):
        """Draw a frame. Returns True when it is time to open the app list."""
        if self.handle_buttons():
            return True
        self.step_network()
        if "sky" in self.panels:
            self.update_sky()
        if self.drawn is None:
            self.free = badge.disk_free()[2] / 1048576
        labels = [self.panel_label(panel) for panel in self.panels]
        level = round(ui.read_battery()[1])
        state = (labels, self.panels, self.slot, self.highlighted, self.wifi_label(), level, self.iss, self.sky)
        if state != self.drawn:
            self.draw_canvas(labels)
            self.drawn = state
        screen.blit(self.canvas, vec2(0, 0))
        self.draw_live()
        return False


def create():
    """The dashboard, or None so the launcher can carry on with its app list."""
    try:
        return Dashboard()
    except Exception as reason:
        sys.print_exception(reason)
        return None
