"""Draw the Dry Creek Outfit, a pixel-art outlaw camp whose fortunes follow your commits.

    python scripts/camp.py LOGIN camp     # needs GITHUB_TOKEN; writes camp/camp.svg
    python scripts/camp.py --gallery camp # writes camp/stage-1.svg ... stage-6.svg
"""
import json
import os
import random
import sys
import urllib.request
from datetime import date
from pathlib import Path

W, H, GROUND = 288, 132, 66
INK = "#1d1722"


# ---------- which stage ----------

def pick_stage(counts, today):
    """counts maps date -> contributions. Returns (stage, status line)."""
    active = [d for d, n in counts.items() if n > 0 and d <= today]
    if not active:
        return 6, "NO COMMITS IN SIGHT"
    quiet = (today - max(active)).days
    recent = sum(1 for d in active if (today - d).days < 14)
    if quiet <= 3:
        status = f"{recent} ACTIVE DAY{'S' * (recent != 1)} IN 14"
        return (2 if recent >= 3 else 1), status
    stage = 3 if quiet <= 7 else 4 if quiet <= 14 else 5 if quiet <= 29 else 6
    return stage, f"{quiet} QUIET DAYS"


def fetch_counts(login, token):
    query = """query($login:String!){user(login:$login){contributionsCollection{
      contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "camp"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {date.fromisoformat(d["date"]): d["contributionCount"]
            for w in weeks for d in w["contributionDays"]}


# ---------- pixels ----------

def tint(color, rgb):
    return "#" + "".join(
        f"{min(255, round(int(color[i:i + 2], 16) * k)):02x}" for i, k in zip((1, 3, 5), rgb))


def shade(color, k=0.75):
    return tint(color, (k, k, k))


class Px(dict):
    """A sparse pixel grid: (x, y) -> colour."""

    def rect(self, x, y, w, h, c):
        for j in range(y, y + h):
            for i in range(x, x + w):
                self[i, j] = c
        return self

    def line(self, x0, y0, x1, y1, c, thick=1):
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            x, y = round(x0 + (x1 - x0) * i / n), round(y0 + (y1 - y0) * i / n)
            self.rect(x, y, 1, thick, c)
        return self

    def disc(self, cx, cy, rx, ry, c):
        for y in range(cy - ry, cy + ry + 1):
            for x in range(cx - rx, cx + rx + 1):
                if ((x - cx) / (rx + .3)) ** 2 + ((y - cy) / (ry + .3)) ** 2 <= 1:
                    self[x, y] = c
        return self

    def tri(self, cx, top, base, slope, c):
        for y in range(top, base):
            half = int((y - top) * slope)
            self.rect(cx - half, y, 2 * half + 1, 1, c)
        return self

    def blit(self, other, x=0, y=0, flip=False):
        for (i, j), c in other.items():
            self[x + (-i if flip else i), y + j] = c
        return self

    def outlined(self):
        out = Px()
        for x, y in self:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if y + dy < 0:
                    out[x + dx, y + dy] = INK
        return out.blit(self)

    def svg(self, grade=(1, 1, 1)):
        todo, paths = dict(self), {}
        for x, y in sorted(self, key=lambda p: (p[1], p[0])):
            c = todo.get((x, y))
            if c is None:
                continue
            w = h = 1
            while todo.get((x + w, y)) == c:
                w += 1
            while all(todo.get((x + i, y + h)) == c for i in range(w)):
                h += 1
            for j in range(h):
                for i in range(w):
                    del todo[x + i, y + j]
            paths.setdefault(c, []).append(f"M{x} {y}h{w}v{h}h-{w}z")
        return "".join(f'<path fill="{tint(c, grade)}" d="{"".join(d)}"/>'
                       for c, d in paths.items())


# ---------- the cast (drawn facing right, feet at 0,0) ----------

SKIN, TAN, BROWN, DEEP = "#e8b48c", "#cf9468", "#a06a45", "#74492f"
CAST = {
    "silas": dict(skin=SKIN, hair="#d9d9d4", beard="#d9d9d4", hat="flat", hatc="#4b4038",
                  coat="#3f7a4c", long=True, pants="#4a4550"),
    "mae": dict(skin=TAN, hair="#5b2d1c", hat="flat", hatc="#8a5a34", coat="#e6dcc4",
                scarf="#d23b34", pants="#4d6285"),
    "otis": dict(skin=DEEP, hair="#241a18", beard="#241a18", hat=None, coat="#b5533c",
                 apron="#eee3cb", wide=True, pants="#54483f"),
    "wren": dict(skin=BROWN, hair="#2b1c1a", braid=True, hat=None, coat="#f0c43c",
                 skirt="#8c4f7d", pants="#8c4f7d"),
    "doc": dict(skin=SKIN, hair="#8e5a33", hat="bowler", hatc="#3a3544", coat="#7b4a9c",
                glasses=True, pants="#5d5a63"),
    "cass": dict(skin=TAN, hair="#30211c", hat="wide", hatc="#c9a266",
                 stripes=("#d9542f", "#f2dfb5"), coat="#d9542f", pants="#5a4a3e"),
    "boone": dict(skin=TAN, hair="#30211c", beard="#30211c", hat="wide", hatc="#6e4a2f",
                  stripes=("#2f86a8", "#f2dfb5"), coat="#2f86a8", pants="#5a4a3e"),
    "tully": dict(skin=SKIN, hair="#d98a3a", hat="straw", hatc="#ecc766", coat="#dfe3ea",
                  braces="#8a3b2c", pants="#56719c"),
    "ines": dict(skin=BROWN, hair="#1f1719", braid=True, hat="wide", hatc="#e9e0cd",
                 coat="#1fa396", pants="#6b4b39"),
    "harlan": dict(skin=SKIN, hair="#b9b2a6", beard="#b9b2a6", hat="bent", hatc="#77624a",
                   coat="#8a7560", pants="#676257"),
    "juno": dict(skin=BROWN, hair="#2b1c1a", hat="wide", hatc="#a5552f", coat="#f08a4b",
                 kid=True, pants="#4f6a4a"),
    "you": dict(skin=TAN, hair="#231a1c", hat="hood", hatc="#5b6ee1", coat="#5b6ee1",
                long=True, pants="#39405e"),
}


def body(name, hands=(), seated=False, back=False, step=0, nod=0):
    m, p = CAST[name], Px()
    kid, half = m.get("kid"), 4 if m.get("wide") else 2 if m.get("kid") else 3
    hip, tall = (-5 if seated or kid else -7), (5 if kid else 8)
    neck, coat, pants = hip - tall, m["coat"], m["pants"]
    duster = "#8d6a45" if name == "you" else coat

    if seated:
        p.rect(-2, -5, 7, 2, pants).rect(3, -3, 2, 2, pants).rect(3, -1, 3, 1, "#3a2a22")
        if m.get("skirt"):
            p.rect(-3, -5, 8, 4, pants)
    else:
        for x, k in ((-half - step, .8), (1 + step, 1)):
            p.rect(x, hip, half, -hip, shade(pants, k))
            p.rect(x, -2, half + 1, 2, "#3a2a22")
        if m.get("skirt"):
            p.rect(-half - 1, hip, 2 * half + 3, 6, pants)

    p.rect(-half, neck, 2 * half + 1, tall, coat)
    p.rect(-half, neck, 1, tall, shade(coat))
    if m.get("long"):
        p.rect(-half - 1, neck + 1, 3, tall + (3 if seated else 4), duster)
        if not seated:
            p.rect(1, hip, half, 4, duster)
    if m.get("stripes"):
        for j in range(tall - 1):
            wide = half + (j > 2)
            p.rect(-wide, neck + j, 2 * wide + 1, 1, m["stripes"][j // 2 % 2])
    else:
        p.rect(-half, hip - 1, 2 * half + 1, 1, "#4a3022")
        p[1, hip - 1] = "#e8c65a"
    if m.get("braces"):
        p.rect(-2, neck, 1, tall - 1, m["braces"]).rect(2, neck, 1, tall - 1, m["braces"])
    if m.get("apron"):
        p.rect(0, neck + 2, half + 1, tall + (0 if seated else 3), m["apron"])

    top = neck - 5 + nod
    p.rect(-2, top, 5, 5, m["skin"]).rect(-2, top, 5, 1, m["hair"]).rect(-2, top, 1, 4, m["hair"])
    if back:
        p.rect(-2, top, 5, 4, m["hair"])
    else:
        p[1, top + 2] = INK
        if m.get("glasses"):
            p.rect(0, top + 2, 3, 1, "#cfeaf2")
            p[1, top + 2] = INK
        if m.get("beard"):
            p.rect(0, top + 3, 3, 3, m["beard"])
            p[2, top + 3] = m["skin"]
    if m.get("braid"):
        p.rect(-3, top + 1, 1, 9, m["hair"])
        p[-3, top + 9] = "#d23b34"
    if m.get("scarf"):
        p.rect(-2, neck, 5, 2, m["scarf"])

    hat, hc = m["hat"], m.get("hatc")
    band = shade(hc, .55) if hc else None
    if hat == "flat":
        p.rect(-4, top, 9, 1, hc).rect(-2, top - 3, 5, 3, hc).rect(-2, top - 1, 5, 1, band)
    elif hat == "wide":
        p.rect(-5, top, 11, 1, hc).rect(-2, top - 2, 5, 2, hc).rect(-1, top - 3, 3, 1, hc)
        p.rect(-2, top - 1, 5, 1, band)
        p[-5, top - 1] = p[5, top - 1] = hc
    elif hat == "straw":
        p.rect(-4, top, 9, 1, hc).rect(-1, top - 2, 3, 2, hc).rect(-1, top - 1, 3, 1, "#b5533c")
    elif hat == "bowler":
        p.rect(-3, top, 7, 1, hc).rect(-2, top - 2, 5, 2, hc).rect(-1, top - 3, 3, 1, hc)
    elif hat == "bent":
        p.rect(-3, top, 7, 1, hc).rect(-2, top - 2, 4, 2, hc).rect(-4, top + 1, 2, 1, hc)
        p[4, top + 1] = hc
    elif hat == "hood":
        p.rect(-3, top - 1, 5, 2, hc).rect(-3, top, 2, 6, hc)

    sleeve = shade(m["skin"] if name == "mae" else duster if m.get("long") else coat, .85)
    for hx, hy in hands:
        p.line(0, neck + 2, hx, hy, sleeve, 2)
        p.rect(hx, hy, 2, 2, m["skin"])
    return p


def seat(p, c="#7a5233"):
    return Px().rect(-4, -4, 7, 4, c).rect(-4, -4, 7, 1, shade(c, 1.3)).blit(p)


def warm(name, seated=False):
    y = -9 if seated else -11
    frames = [body(name, [(5, y)], seated), body(name, [(6, y - 1)], seated)]
    return [seat(f) for f in frames] if seated else frames


def silas(_):
    return [body("silas", [(6, -15)]), body("silas", [(5, -12)], step=1)]


def silas_turned(_):
    return [body("silas", [(-1, -8)], back=True)]


def mae(stage):
    if stage == 6:
        return [seat(body("mae", [(2, -8)], True, nod=n)) for n in (0, 1)]
    out = []
    for d in (0, 2):
        p = body("mae", [(3, -8)], True).rect(4, -7, 6, 2, "#8d8f96")
        out.append(seat(p.line(4 + d, -9, 9 + d, -9, "#eef4f8").rect(3 + d, -9, 2, 2, TAN)))
    return out


def otis(_):
    return [body("otis", [(h, -10)]).line(h + 1, -10, h + 3, -5, "#d9b27a") for h in (7, 9, 8)]


def wren(_):
    out = []
    for d in (0, 1):
        p = body("wren", (), True)
        p.line(3, -9, 11, -13, "#5a3520", 2).rect(11, -15, 2, 3, "#3a2015")
        p.disc(1, -7, 3, 2, "#c8803c").rect(1, -7, 1, 1, INK)
        out.append(seat(p.rect(1, -9 + 2 * d, 2, 2, BROWN).rect(8, -12, 2, 2, BROWN)))
    return out


def doc(_):
    out = []
    for page in (0, 0, 0, 1):
        p = body("doc", [(4, -9)], True, nod=1)
        p.rect(5, -11, 2, 4, "#a13d33").rect(7, -12, 3, 4, "#f6efdc")
        out.append(seat(p.rect(7, -13, 1, 2, "#ffffff") if page else p))
    return out


def player(name, angry):
    if angry:
        return [body(name, [(6, -17)]), body(name, [(7, -13)])]
    return [seat(body(name, [(5, y)], True).rect(7, y - 2, 2, 3, "#ffffff")
                 .rect(7, y - 1, 1, 1, "#d23b34")) for y in (-9, -9, -11)]


def tully(_):
    up = body("tully", [(-1, -19)]).line(0, -19, -6, -23, "#a9753f").rect(-8, -25, 3, 4, "#dfe6ec")
    down = body("tully", [(6, -9)]).line(7, -9, 12, -8, "#a9753f").rect(12, -9, 3, 4, "#dfe6ec")
    return [up, up, down]


def ines(_):
    return [body("ines", [(x, y)]).rect(x + 1, y, 3, 2, "#e0b04f") for x, y in ((5, -13), (7, -10))]


def harlan(_):
    out = []
    for n in (1, 2):
        p = body("harlan", [(4, -7)], True, nod=n).rect(5, -9, 2, 4, "#4f9a5b")
        p.rect(5, -11, 1, 2, "#4f9a5b").rect(-3, -8, 7, 4, "#a8483f").rect(-3, -6, 7, 1, "#e3c98f")
        out.append(seat(p, "#6b4a30"))
    return out


def juno(_):
    return [body("juno", [(5, -9)]), body("juno", [(4, -11)], step=1)]


def you(_):
    out = []
    for d in (0, 1):
        p = body("you", (), True)
        p.rect(3, -7, 6, 1, "#9aa3b5").line(9, -7, 11, -12, "#c4ccdc", 1)
        p.line(8, -8, 10, -12, "#7df3c8").line(1, -11, 4 + d, -8, shade("#8d6a45", .85), 2)
        out.append(seat(p.rect(4 + d, -8, 2, 1, TAN)))
    return out


def biscuit():
    out = []
    for s in (0, 1):
        p = Px().rect(-4, -6, 8, 3, "#e0a458").rect(3, -9, 4, 4, "#e0a458").rect(6, -7, 2, 2, "#f5deb0")
        p.rect(3, -9, 1, 3, "#8a552c").rect(-6, -8 + s, 2, 2, "#e0a458").rect(-1, -6, 3, 2, "#f5deb0")
        p[5, -8] = p[8, -7] = INK
        for x in ((-4, 2) if s else (-3, 1)):
            p.rect(x, -3, 1, 3, "#b97c3a").rect(x + 2 * s + 1, -3, 1, 3, "#b97c3a")
        out.append(p)
    return out


def horse():
    out = []
    for s in (0, 1):
        c, dark = "#a7643a", "#4a2a1c"
        p = Px().rect(-10, -17, 19, 8, c).rect(-10, -10, 19, 1, shade(c))
        for x in (-10, -6, 4, 7):
            p.rect(x, -9, 2, 8, shade(c, .85)).rect(x, -2, 2, 2, "#f0e2cc")
        p.rect(6, -22, 5, 7, c).rect(8, -26, 5, 6, c).rect(12, -24, 5, 4, c).rect(15, -23, 2, 3, "#e9c9a8")
        p.rect(6, -25, 2, 9, dark).rect(8, -28, 2, 2, c).rect(-12 - s, -16, 2, 9, dark)
        p.rect(-4, -18, 8, 5, "#c9463d").rect(-4, -14, 8, 1, "#f0c43c")
        p[12, -24] = INK
        out.append(p)
    return out


# ---------- animation ----------

def animate(frames, seconds, grade, delay=0.0):
    n = len(frames)
    if n == 1:
        return frames[0].svg(grade)
    return "".join(
        f'<g opacity="{int(i == 0)}" style="animation:k{n} {seconds}s step-end '
        f'{i * seconds / n - seconds - delay:.4f}s infinite">{f.svg(grade)}</g>'
        for i, f in enumerate(frames))


def place(frames, x, y, seconds, grade, flip=False, outline=True):
    if outline:
        frames = [f.outlined() for f in frames]
    turn = " scale(-1 1)" if flip else ""
    return f'<g transform="translate({x} {y}){turn}">{animate(frames, seconds, grade, x % 7 / 9)}</g>'


def roam(inner, x, y, distance, seconds, delay=0):
    return (f'<g transform="translate({x} {y})"><g class="roam" style="--d:{distance}px;'
            f'animation-duration:{seconds}s;animation-delay:{delay}s">{inner}</g></g>')


def drift(px, x, y, dx, dy, seconds, delay):
    return (f'<g transform="translate({x} {y})"><g class="drift" style="--x:{dx}px;--y:{dy}px;'
            f'animation-duration:{seconds}s;animation-delay:-{delay}s">{px.svg()}</g></g>')


# ---------- scenery ----------

def sky(colors):
    p, band = Px(), GROUND // len(colors) + 1
    for i, c in enumerate(colors):
        p.rect(0, i * band, W, band, c)
        if i:
            for x in range(0, W, 2):
                p[x, i * band - 1] = c
                p[x + 1, i * band] = colors[i - 1]
    return p


def ridge(p, rng, base, low, high, c, cap=None, step=22):
    for cx in range(-10, W + 20, step):
        peak = base - rng.randint(low, high)
        p.tri(cx + rng.randint(-5, 5), peak, GROUND + 1, .9, c)
    if cap:
        for (x, y) in [k for k, v in p.items() if v == c]:
            if y < base - low + rng.randint(-2, 2):
                p[x, y] = cap


def ground(p, rng, c, specks, n=260):
    p.rect(0, GROUND, W, H - GROUND, c)
    for x in range(W):
        if rng.random() < .5:
            p[x, GROUND] = shade(c, 1.12)
    for _ in range(n):
        x, y = rng.randrange(W - 3), rng.randrange(GROUND + 2, 118)
        p.rect(x, y, rng.randint(1, 3), 1, rng.choice(specks))


def pine(p, x, y, c, snow=None):
    p.rect(x - 1, y - 4, 2, 4, "#4b3527")
    for i, t in enumerate((-24, -18, -12)):
        p.tri(x, y + t, y + t + 9, .55 + .12 * i, c)
        if snow:
            p.tri(x, y + t, y + t + 3, .8, snow)


def tent(p, x, y, c, torn=False):
    for j in range(20):
        half = j * 16 // 20
        p.rect(x - half, y - 20 + j, 2 * half + 1, 1, c)
        p.rect(x + half // 3, y - 20 + j, half - half // 3 + 1, 1, shade(c, .82))
    p.tri(x, y - 13, y, .45, "#33261f")
    p.rect(x, y - 23, 1, 4, "#5a3e2a")
    if torn:
        p.disc(x + 9, y - 6, 2, 3, "#33261f").rect(x - 10, y - 5, 3, 5, "#33261f")


def wagon(p, x, y, cover, ruined=False, grade=(1, 1, 1)):
    full, p = p, Px()
    if not ruined:
        dome = Px().disc(x, y - 15, 17, 9, cover)
        p.update({k: c for k, c in dome.items() if k[1] < y - 7})
        for i in (-11, -4, 3, 10):
            p.rect(x + i, y - 23, 1, 14, shade(cover, .82))
    p.rect(x - 18, y - 13, 37, 6, "#8a5a34").rect(x - 18, y - 11, 37, 1, "#6a4226")
    for wx in (x - 11, x + 11):
        p.disc(wx, y - 5, 5, 5, "#4e3322").disc(wx, y - 5, 3, 3, "#b98b5a")
        p.rect(wx, y - 9, 1, 9, "#4e3322").rect(wx - 4, y - 5, 9, 1, "#4e3322")
    full.update({k: tint(c, grade) for k, c in p.items()})


def scene(stage, rng):
    """Backdrop and camp furniture for one stage, before colour grading of people."""
    if stage == 1:
        p = sky(["#7f97b3", "#93a9c1", "#aabccf", "#c3cfdc", "#d9e0e8"])
        ridge(p, rng, 56, 22, 42, "#6d7f98", "#f4f7fb", 34)
        ground(p, rng, "#e6edf5", ["#cfdae8", "#ffffff", "#bccbdd"])
        for x in (6, 22, 112, 128, 160, 250, 268, 283):
            pine(p, x, 70 + x % 5, "#3f5f5a", "#f4f8fc")
        tent(p, 88, 80, "#c9b48c")
        wagon(p, 200, 80, "#eef1f2")
    elif stage == 2:
        p = sky(["#5fa8d8", "#8cc0d8", "#f7d48a", "#fbbd6a", "#f79a5b"])
        p.disc(214, 40, 11, 11, "#fff0b5").disc(214, 40, 8, 8, "#fffbe6")
        ridge(p, rng, 60, 10, 22, "#b27a86", None, 30)
        for x in range(W):
            p.rect(x, 56 + round(4 * abs((x % 96) / 48 - 1)), 1, 12, "#6f9a55")
        ground(p, rng, "#7cb04e", ["#94c65c", "#639a41", "#639a41", "#a9d66c"], 420)
        for x in range(W):
            y = 72 + round(2 * abs((x % 60) / 30 - 1))
            p.rect(x, y, 1, 3, "#66b9d9" if x % 9 else "#dff6fb")
        for _ in range(60):
            p[rng.randrange(W), rng.randrange(78, 118)] = rng.choice(["#fff3c4", "#ff8fa3", "#f6d13d", "#c79bf2"])
        p.rect(10, 34, 6, 42, "#6b4529").rect(10, 34, 2, 42, "#8a5c38")
        for cx, cy, rx in ((12, 24, 18), (-2, 30, 13), (27, 31, 12), (13, 14, 12)):
            p.disc(cx, cy, rx, 9, "#4f8a3c").disc(cx - 2, cy - 3, rx - 4, 5, "#74ad4a")
        tent(p, 92, 82, "#f2e2b8")
        tent(p, 116, 79, "#e8c98e")
        wagon(p, 192, 82, "#fbf3dd")
    elif stage == 3:
        p = sky(["#e8a15a", "#efb36a", "#f5c680", "#f9d79a", "#fbe4b4"])
        p.disc(60, 18, 7, 7, "#fff6d8")
        for x, w, top, c in ((0, 60, 30, "#b85c3a"), (74, 34, 42, "#c96d45"), (128, 72, 26, "#b85c3a"),
                             (214, 28, 44, "#c96d45"), (246, 42, 22, "#a84e33")):
            p.rect(x, top, w, GROUND - top, c)
            for i, y in enumerate(range(top + 4, GROUND, 6)):
                p.rect(x, y, w, 2, shade(c, .85 if i % 2 else 1.15))
        ground(p, rng, "#d99a5e", ["#c5834a", "#e6b077", "#b5743f"])
        for _ in range(9):
            x, y = rng.randrange(W), rng.randrange(76, 116)
            p.line(x, y, x + 7, y + 2, "#a86a3c").line(x + 7, y + 2, x + 11, y, "#a86a3c")
        for x in (16, 150, 278):
            p.rect(x, 54, 3, 18, "#5d8a4a").rect(x - 4, 59, 4, 2, "#5d8a4a").rect(x - 4, 56, 2, 4, "#5d8a4a")
            p.rect(x + 3, 62, 4, 2, "#5d8a4a").rect(x + 6, 57, 2, 6, "#5d8a4a")
        tent(p, 92, 82, "#e3cb98")
        wagon(p, 192, 82, "#ead9b4")
    elif stage == 4:
        p = sky(["#4d5a5e", "#5a686b", "#697778", "#788584", "#87918d"])
        for x, w, top in ((2, 38, 30), (44, 30, 40), (120, 44, 26), (168, 28, 38), (222, 34, 32), (260, 28, 42)):
            c = rng.choice(["#5b4b42", "#4f4640", "#645246"])
            p.rect(x, top, w, 72 - top, c).rect(x - 2, top - 2, w + 4, 3, shade(c, .7))
            for y in range(top + 5, 72, 4):
                p.rect(x, y, w, 1, shade(c, .85))
            for wx in range(x + 5, x + w - 6, 12):
                p.rect(wx, top + 8, 6, 8, "#23262a").line(wx - 1, top + 10, wx + 6, top + 13, "#8a7460")
        ground(p, rng, "#5d5a48", ["#4c4a3b", "#6d6a55", "#454336"])
        for x, y, r in ((70, 106, 13), (240, 112, 15), (150, 84, 10)):
            p.disc(x, y, r, 2, "#7d8c90").disc(x - 2, y, r - 5, 1, "#a2b0b2")
        tent(p, 92, 82, "#a59b7d")
        wagon(p, 192, 82, "#b0a78c")
    elif stage == 5:
        p = sky(["#8a6238", "#9c7142", "#ad804c", "#bb8f59", "#c69c66"])
        ridge(p, rng, 64, 3, 9, "#a87c4b", None, 40)
        ground(p, rng, "#a97b49", ["#946839", "#bd8f59", "#855c32"])
        for x, y in ((30, 72), (150, 74), (262, 73)):
            p.rect(x, y - 16, 2, 16, "#5a3f29").line(x, y - 10, x + 7, y - 16, "#5a3f29").line(x, y - 7, x - 6, y - 12, "#5a3f29")
        tent(p, 92, 82, "#a98f66", torn=True)
        wagon(p, 192, 82, "#a98f66", ruined=True)
    else:
        p = sky(["#0d0f1c", "#111424", "#161a2b", "#1c2032", "#232738"])
        p.disc(236, 16, 6, 6, "#b9bfd0").disc(233, 14, 6, 6, "#0d0f1c")
        for _ in range(16):
            p[rng.randrange(W), rng.randrange(28)] = "#59607a"
        for x in range(4, W, 15):
            top, x = rng.randint(8, 34), x + rng.randint(-4, 4)
            c = rng.choice(["#0a0b13", "#12131d"])
            p.rect(x, top, 3, 74 - top, c).line(x, top + 14, x - 6, top + 6, c).line(x + 2, top + 20, x + 9, top + 11, c)
        ground(p, rng, "#262530", ["#1d1c26", "#312f3c", "#3a3744"])
        p.rect(78, 78, 30, 4, "#4b463f").tri(88, 73, 80, 1.4, "#57514a")
        wagon(p, 192, 82, "#4b463f", ruined=True, grade=(.45, .43, .55))
    return p


def table(p, x, y):
    p.rect(x - 7, y - 9, 15, 2, "#9a693d").rect(x - 5, y - 7, 2, 7, "#6d4829").rect(x + 4, y - 7, 2, 7, "#6d4829")
    p.rect(x - 2, y - 10, 3, 1, "#ffffff")


def left_behind(p, gone):
    """What people leave when they go."""
    if "harlan" in gone:
        p.rect(186, 106, 6, 2, "#4f9a5b").rect(192, 106, 2, 1, "#4f9a5b")
    if "wren" in gone:
        p.rect(103, 100, 9, 4, "#6b4a30").disc(108, 96, 3, 3, "#a86a32").rect(107, 84, 2, 10, "#5a3520")
        p[108, 96] = INK
    if "doc" in gone:
        p.rect(212, 84, 6, 2, "#a13d33").rect(212, 83, 6, 1, "#f6efdc")
    if "ines" in gone:
        p.rect(34, 74, 2, 12, "#6d4829").rect(50, 74, 2, 12, "#6d4829").rect(32, 77, 22, 2, "#8a5a34")
    if "juno" in gone:
        p.rect(48, 111, 9, 1, "#a5552f").rect(50, 109, 5, 2, "#a5552f")
    if "tully" in gone:
        p.line(282, 100, 275, 92, "#a9753f").rect(281, 99, 3, 3, "#b9c2c9")


def fire(stage):
    size = {1: 7, 2: 11, 3: 9, 4: 6, 5: 5, 6: 3}[stage]
    frames = []
    for d in (0, 1, 2):
        p = Px().rect(-7, -2, 15, 2, "#5a3a24").rect(-5, -3, 11, 1, "#3b2416")
        top = -3 - size + (d == 1) * 2
        p.tri(d - 1, top, -2, .55, "#e8542a").tri(1 - d // 2, top + size // 3, -2, .5, "#f9a03a")
        p.tri(0, top + 2 * size // 3, -2, .5, "#ffe9a0")
        frames.append(p)
    return frames


def pot(p, x, y):
    p.line(x - 10, y, x, y - 24, "#3a3134").line(x + 10, y, x, y - 24, "#3a3134")
    p.rect(x, y - 24, 1, 7, "#3a3134").rect(x - 5, y - 17, 11, 6, "#4a4650").rect(x - 6, y - 18, 13, 1, "#6d6874")


# ---------- weather and small moving things ----------

def weather(stage, rng):
    out = []
    def many(n, px, dx, dy, lo, hi, top=-6, bottom=0):
        for _ in range(n):
            s = round(rng.uniform(lo, hi), 1)
            out.append(drift(px, rng.randrange(-20, W), rng.randint(top, bottom), dx, dy, s, round(rng.uniform(0, s), 1)))
    if stage == 1:
        many(46, Px().rect(0, 0, 1, 1, "#ffffff"), 18, 128, 6, 12)
        many(16, Px().rect(0, 0, 2, 2, "#ffffff"), 26, 128, 5, 9)
    elif stage == 2:
        bird = Px().rect(0, 1, 2, 1, "#4a4a5e").rect(2, 2, 1, 1, "#4a4a5e").rect(3, 1, 2, 1, "#4a4a5e")
        for i in range(4):
            out.append(drift(bird, -10 - 9 * i, 12 + 5 * (i % 3), 320, -6, 26, 8))
        for c in ("#ff8fa3", "#fff3c4", "#c79bf2"):
            many(2, Px().rect(0, 0, 1, 2, c).rect(2, 0, 1, 2, c), 34, -14, 7, 11, 88, 112)
    elif stage == 3:
        bird = Px().rect(0, 0, 3, 1, "#3a2a2a").rect(3, 1, 2, 1, "#3a2a2a").rect(5, 0, 3, 1, "#3a2a2a")
        for i in range(3):
            out.append(drift(bird, 40 + 60 * i, 10 + 4 * i, 90, 6, 14, 3 * i))
    elif stage == 4:
        many(70, Px().rect(0, 0, 1, 5, "#b4c4c8"), -10, 134, .7, 1.2, -12, -4)
    elif stage == 5:
        many(50, Px().rect(0, 0, 9, 1, "#dcb67c"), 330, 8, 1.4, 3.2, 4, 114)
        weed = Px().disc(0, 0, 4, 4, "#6b4a2a").disc(0, 0, 2, 2, "#a97b49").line(-3, -2, 3, 2, "#6b4a2a")
        out += [drift(weed, -20, 112, 330, -3, 7, 2), drift(weed, -20, 78, 330, 3, 10, 6)]
    else:
        for y, s in ((70, 30), (92, 38), (106, 26)):
            fog = "".join(f'<ellipse cx="{x}" cy="{y}" rx="60" ry="6"/>' for x in range(-280, 320, 80))
            out.append(f'<g class="drift fog" style="--x:240px;--y:0px;animation-duration:{s}s">{fog}</g>')
    return "".join(out)


ROWS = {  # 3x5 glyphs, one octal digit per row
    "A": "25755", "B": "65656", "C": "34443", "D": "65556", "E": "74647", "F": "74644", "G": "34553",
    "H": "55755", "I": "72227", "J": "11152", "K": "55655", "L": "44447", "M": "57755", "N": "65555",
    "O": "25552", "P": "65644", "Q": "25563", "R": "65655", "S": "34216", "T": "72222", "U": "55557",
    "V": "55552", "W": "55775", "X": "55255", "Y": "55222", "Z": "71247", "0": "75557", "1": "26227",
    "2": "61247", "3": "61216", "4": "55711", "5": "74616", "6": "34757", "7": "71222", "8": "75757",
    "9": "75716", ":": "02020", "-": "00700",
}


def text(p, s, x, y, c):
    for ch in s:
        for j, row in enumerate(ROWS.get(ch, "")):
            for i in range(3):
                if int(row) >> (2 - i) & 1:
                    p[x + i, y + j] = c
        x += 4


# ---------- putting a stage together ----------

NAMES = {1: "SNOWBOUND PASS", 2: "GOLDEN MEADOW", 3: "RED CANYON",
         4: "GHOST TOWN RAIN", 5: "DUST STORM FLATS", 6: "THE BURNT WOODS"}
GRADE = {1: (.93, .98, 1.08), 2: (1.06, 1.0, .92), 3: (1.05, .95, .85),
         4: (.72, .8, .82), 5: (.9, .76, .58), 6: (.5, .48, .62)}
GLOW = {1: .35, 2: .3, 3: .2, 4: .4, 5: .35, 6: .5}
GONE = {1: set(), 2: set(), 3: {"harlan"}, 4: {"harlan", "wren", "juno", "cass"},
        5: {"harlan", "wren", "juno", "cass", "boone", "doc", "tully"}}
GONE[6] = set(CAST) - {"silas", "mae", "you"}


def people(stage):
    """(depth, svg) for everyone still in camp."""
    g, here, out = GRADE[stage], set(CAST) - GONE[stage], []

    def add(name, frames, x, y, seconds, flip=False):
        if name in here:
            out.append((y, place(frames, x, y, seconds, g, flip)))

    if stage == 6:
        add("silas", silas_turned(stage), 222, 90, 1, True)
        add("mae", mae(stage), 76, 92, 4, True)
    else:
        add("mae", mae(stage), 72, 92, .7)
        if stage != 1:
            pace = animate([f.outlined() for f in silas(stage)], .8, g)
            out.append((86, roam(pace, 126, 86, 38, 11)))
    if "ines" in here:
        out.append((84, place(horse(), 46, 86, 2.4, g)))
        add("ines", ines(stage), 28, 88, 1)
    add("otis", otis(stage), 129, 105, 1.5)
    add("you", you(stage), 168, 108, .4, True)
    add("doc", doc(stage), 210, 87, 6)
    add("tully", tully(stage), 265, 110, 1.5)

    if stage == 1:
        add("silas", warm("silas"), 118, 92, 1.1)
        add("cass", warm("cass"), 172, 90, .9, True)
        add("boone", warm("boone"), 188, 94, 1.2, True)
        add("harlan", warm("harlan", True), 190, 112, 1.3, True)
        add("juno", warm("juno"), 92, 112, .6)
        add("wren", warm("wren", True), 108, 109, 1)
        out.append((113, place(biscuit()[:1], 78, 114, 1, g)))
    else:
        add("wren", wren(stage), 106, 108, .6)
        add("harlan", harlan(stage), 192, 110, 3, True)
        angry = stage == 3
        add("cass", player("cass", angry), 225, 90, .8 if angry else 3)
        add("boone", player("boone", angry), 249, 90, .7 if angry else 4, True)
        if "juno" in here:
            run = [animate([f.outlined() for f in fr], .36, g) for fr in (juno(stage), biscuit())]
            out.append((115, roam(run[0], 14, 115, 60, 5)))
            out.append((116, roam(run[1], 28, 116, 60, 5)))
    return out


def bubbles(stage):
    """Notes, snores and arguments floating above people's heads."""
    out = []
    note = Px().rect(2, 0, 1, 5, "#fff6d8").rect(0, 4, 3, 2, "#fff6d8").rect(3, 0, 2, 1, "#fff6d8")
    zed, bang = Px(), Px().rect(0, 0, 2, 5, "#d23b34").rect(0, 6, 2, 2, "#d23b34")
    text(zed, "Z", 0, 0, "#ffffff")
    if stage in (2, 3):
        out += [f'<g class="rise" style="animation-delay:-{d}s"><g transform="translate({x} 84)">{note.svg()}</g></g>'
                for x, d in ((112, 0), (119, 1.3))]
    if stage == 2:
        out += [f'<g class="rise" style="animation-delay:-{d}s"><g transform="translate({x} 86)">{zed.svg()}</g></g>'
                for x, d in ((184, .4), (179, 1.9))]
    if stage == 3:
        out.append(f'<g transform="translate(236 60)">{animate([bang, Px()], .9, (1, 1, 1))}</g>')
    return "".join(out)


STYLE = """
@keyframes k2{0%{opacity:1}50%,to{opacity:0}}
@keyframes k3{0%{opacity:1}33.3333%,to{opacity:0}}
@keyframes k4{0%{opacity:1}25%,to{opacity:0}}
@keyframes roam{0%{transform:translateX(0) scaleX(1)}49.9%{transform:translateX(var(--d)) scaleX(1)}
50%{transform:translateX(var(--d)) scaleX(-1)}99.9%{transform:translateX(0) scaleX(-1)}to{transform:translateX(0) scaleX(1)}}
@keyframes drift{to{transform:translate(var(--x),var(--y))}}
@keyframes rise{0%{transform:translateY(0);opacity:0}20%{opacity:1}to{transform:translateY(-16px);opacity:0}}
@keyframes glow{50%{opacity:.65}}
.roam{animation:roam linear infinite}.drift{animation:drift linear infinite}
.rise{animation:rise 3s linear infinite}.glow{animation:glow 1.3s ease-in-out infinite}
.fog{fill:#8d93ab;opacity:.13}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def draw(stage, status):
    rng = random.Random(stage)
    back, props = scene(stage, rng), Px()
    left_behind(props, GONE[stage])
    if stage != 1:
        table(props, 237, 90)
    props.rect(275, 102, 9, 8, "#7a5233").rect(275, 102, 9, 1, "#d8a767")
    if "tully" not in GONE[stage]:
        props.rect(277, 98, 5, 4, "#b98046")
    hearth = Px()
    pot(hearth, 146, 108)

    layers = people(stage) + [(108, place(fire(stage), 146, 108, .5, (1, 1, 1), outline=False)
                               + hearth.svg(GRADE[stage]))]
    crowd = "".join(svg for _, svg in sorted(layers, key=lambda item: item[0]))

    bar = Px().rect(0, 120, W, 12, INK)
    text(bar, "THE DRY CREEK OUTFIT", 5, 124, "#f0c43c")
    middle = f"{stage}: {NAMES[stage]}"
    text(bar, middle, (W - 4 * len(middle)) // 2 + 4, 124, "#f6efdc")
    text(bar, status, W - 4 * len(status) - 4, 124, "#9fb0c4")

    count = len(CAST) - len(GONE[stage])
    label = f"Pixel-art outlaw camp, stage {stage} of 6, {NAMES[stage].title()}: {count} of {len(CAST)} members in camp."
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W * 4}" height="{H * 4}" viewBox="0 0 {W} {H}" '
        f'shape-rendering="crispEdges" role="img" aria-label="{label}"><title>{label}</title>'
        f'<style>{STYLE}</style><defs><radialGradient id="g"><stop stop-color="#ffb347" stop-opacity="{GLOW[stage]}"/>'
        f'<stop offset="1" stop-color="#ffb347" stop-opacity="0"/></radialGradient></defs>'
        f'{back.svg()}{props.svg(GRADE[stage])}{crowd}'
        f'<ellipse class="glow" cx="146" cy="100" rx="78" ry="36" fill="url(#g)"/>'
        f'{bubbles(stage)}{weather(stage, rng)}{bar.svg()}</svg>\n')


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    who, folder = sys.argv[1], Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    if who == "--gallery":
        for stage in NAMES:
            here = len(CAST) - len(GONE[stage])
            (folder / f"stage-{stage}.svg").write_text(draw(stage, f"{here} IN CAMP"), encoding="utf-8", newline="\n")
        return
    counts = fetch_counts(who, os.environ["GITHUB_TOKEN"])
    stage, status = pick_stage(counts, max(counts))
    (folder / "camp.svg").write_text(draw(stage, status), encoding="utf-8", newline="\n")
    print(f"stage {stage}: {status}")


if __name__ == "__main__":
    main()
