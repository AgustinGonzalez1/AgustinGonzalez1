"""Draws the neofetch-style stats card as a hand-written SVG.

Left: a box with the pixel "V" (Vulcanis), the technologies ranking.
Right: "label ..... value" lines grouped into sections, with every value flush
against the right edge.

Output only depends on the stats (no timestamps or randomness), so equal stats
give byte-identical files and the GitHub Action has nothing to commit.
"""
from xml.sax.saxutils import escape

from .classify import COLORS

FONT = "'Cascadia Code','Fira Code',Consolas,'Liberation Mono',Menlo,monospace"

THEMES = {
    "dark": {
        "bg": "#282a36", "panel": "#21222c", "border": "#6272a4", "user": "#50fa7b",
        "label": "#8be9fd", "value": "#f8f8f2", "dots": "#56628f", "dim": "#a4aed0",
        "section": "#ff79c6", "add": "#50fa7b", "del": "#ff6e6e", "mono": "#f8f8f2",
        "logo_from": "#d6bcff", "logo_to": "#9a6cf0", "logo_shadow": "#4b3b70",
    },
    "light": {
        "bg": "#fdf6e3", "panel": "#f7eed6", "border": "#d3c9ae", "user": "#1a7f37",
        "label": "#0860ca", "value": "#24292f", "dots": "#bdb596", "dim": "#656049",
        "section": "#bf2c6b", "add": "#1a7f37", "del": "#cf222e", "mono": "#24292f",
        "logo_from": "#a97bf5", "logo_to": "#6f3fd0", "logo_shadow": "#d5c3ee",
    },
}

FONT_SIZE = 12
CHAR = FONT_SIZE * 0.6
SMALL_SIZE = 11
SMALL_CHAR = SMALL_SIZE * 0.6
TITLE_SIZE = 14
TITLE_CHAR = TITLE_SIZE * 0.6
LINE = 18
SPACER = 9

MARGIN = 24
BOX_WIDTH = 184
BOX_PAD = 16
INFO_X = MARGIN + BOX_WIDTH + 24
RIGHT = round(INFO_X + 59 * CHAR, 2)  # whole characters, so dots fit exactly
WIDTH = round(RIGHT + MARGIN)
# Left column carries the long values ("76 {Contributed: 18}"), right one short numbers.
COL1_END = INFO_X + 34 * CHAR
COL2_X = COL1_END + 3 * CHAR

PIXEL_W, PIXEL_H = 6, 9
LOGO_ROWS, LOGO_COLS, LOGO_STROKE = 11, 23, 4


def _num(value):
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _text(x, y, content, fill, char=CHAR, cls="", end=False, fixed=True):
    """`textLength` pins the width, so columns line up with whichever of the
    fallback fonts the visitor has installed."""
    content = str(content)
    attrs = f' class="{cls}"' if cls else ""
    attrs += ' text-anchor="end"' if end else ""
    attrs += f' textLength="{_num(len(content) * char)}"' if fixed and len(content) > 1 else ""
    return f'<text x="{_num(x)}" y="{_num(y)}" fill="{fill}"{attrs}>{escape(content)}</text>'


class _Info:
    """Right column. Every row fades in slightly after the previous one."""

    def __init__(self, theme):
        self.t = theme
        self.y = 40
        self.parts = []
        self.rows = 0

    def _row(self, *elements):
        self.parts.append(
            f'<g class="in" style="animation-delay:{_num(self.rows * 0.04)}s">{"".join(elements)}</g>'
        )
        self.rows += 1
        self.y += LINE

    def _rule(self, x):
        y = self.y - 4
        return f'<path d="M{_num(x)} {_num(y)}H{RIGHT}" stroke="{self.t["dots"]}" stroke-dasharray="2 2" />'

    def _field(self, x, end, label, value):
        label_end = x + len(label) * CHAR
        dots = int((end - len(value) * CHAR - label_end) / CHAR - 2 + 1e-3)
        # Dots are laid out from the value backwards, so they share one grid.
        dots_x = end - (len(value) + 1 + dots) * CHAR
        return "".join([
            _text(x, self.y, label, self.t["label"]),
            _text(dots_x, self.y, "." * dots, self.t["dots"]) if dots > 0 else "",
            _text(end, self.y, value, self.t["value"], end=True),
        ])

    def header(self, user):
        x = INFO_X
        elements = []
        for word, color in ((user, "user"), ("@", "value"), ("github", "user")):
            elements.append(_text(x, self.y, word, self.t[color], TITLE_CHAR, "title"))
            x += len(word) * TITLE_CHAR
        elements.append(
            f'<rect class="cursor" x="{_num(x + 4)}" y="{self.y - 11}" width="8" height="14" fill="{self.t["user"]}" />'
        )
        elements.append(self._rule(x + 20))
        self._row(*elements)

    def section(self, title):
        self.y += SPACER
        self._row(
            _text(INFO_X, self.y, title, self.t["section"], cls="bold"),
            self._rule(INFO_X + len(title) * CHAR + 9),
        )

    def field(self, label, value):
        self._row(self._field(INFO_X, RIGHT, label, value))

    def pair(self, label1, value1, label2, value2):
        self._row(
            self._field(INFO_X, COL1_END, label1, value1),
            self._field(COL2_X, RIGHT, label2, value2),
        )

    def lines_of_code(self, added, deleted):
        plus, minus = f"{added:,}++", f"{deleted:,}--"
        self._row(
            self._field(INFO_X, COL1_END, "Lines of Code", f"{added - deleted:,}"),
            _text(RIGHT - (len(minus) + 1) * CHAR, self.y, plus, self.t["add"], end=True),
            _text(RIGHT, self.y, minus, self.t["del"], end=True),
        )


def _info_column(stats, theme):
    info = _Info(theme)
    info.header(stats["username"])
    info.field("Role", stats["role"])
    info.field("Location", stats["location"])
    info.field("OS", stats["os_list"])
    info.field("Uptime", stats["uptime"])
    info.field("IDE", stats["ide"])
    info.field("Languages", ", ".join(stats["languages_real"]))
    info.section("Hobbies")
    info.field("Hobbies.Software", stats["hobby_software"])
    info.field("Hobbies.Real", stats["hobby_real"])
    info.section("Contact")
    info.field("Email", stats["contact_email"])
    info.field("LinkedIn", stats["contact_linkedin"])
    info.field("Discord", stats["contact_discord"])
    info.field("Portfolio", stats["contact_portfolio"])
    info.section("GitHub Stats")
    repos = f"{stats['repos_owned']:,} {{Contributed: {stats['repos_contributed']:,}}}"
    info.pair("Repos", repos, "Stars", f"{stats['stars']:,}")
    info.pair("Commits", f"{stats['commits']:,}", "Followers", f"{stats['followers']:,}")
    info.pair("Pull Requests", f"{stats['pull_requests']:,}", "Merged", f"{stats['pull_requests_merged']:,}")
    info.pair("Contributions", f"{stats['contributions']:,}", "Past year", f"{stats['contributions_year']:,}")
    info.lines_of_code(stats["loc_added"], stats["loc_deleted"])
    return info


def _logo(center_x, y, theme):
    """Pixel 'V': one path, drawn twice (offset shadow + gradient face)."""
    path = []
    for row in range(LOGO_ROWS):
        left, right = row, LOGO_COLS - LOGO_STROKE - row
        spans = [(left, LOGO_STROKE), (right, LOGO_STROKE)] if right > left + LOGO_STROKE else [
            (min(left, right), abs(right - left) + LOGO_STROKE)
        ]
        for col, size in spans:
            path.append(f"M{col * PIXEL_W} {row * PIXEL_H}h{size * PIXEL_W}v{PIXEL_H}h-{size * PIXEL_W}z")
    x = center_x - LOGO_COLS * PIXEL_W / 2
    d = "".join(path)
    return (
        f'<g transform="translate({_num(x)} {_num(y)})">'
        f'<path d="{d}" transform="translate(5 5)" fill="{theme["logo_shadow"]}" />'
        f'<path d="{d}" fill="url(#logo)" /></g>'
    )


def _left_box(stats, theme, top, bottom):
    x, end = MARGIN + BOX_PAD, MARGIN + BOX_WIDTH - BOX_PAD
    technologies = stats["technologies"]

    def color(name):
        value = COLORS.get(name, COLORS["Other"])
        return theme["mono"] if value == "mono" else value

    def legend(y, item):
        return (
            f'<rect x="{x}" y="{_num(y - 8)}" width="8" height="8" rx="2" fill="{color(item["name"])}" />'
            + _text(x + 15, y, item["name"], theme["value"], SMALL_CHAR, "small")
            + _text(end, y, f'{item["percent"]:.1f}%', theme["dim"], SMALL_CHAR, "small", end=True)
        )

    logo_h = LOGO_ROWS * PIXEL_H + 5
    row = 18
    list_h = 12 + 24 + row * len(technologies) - 8
    gap = max(10, (bottom - top - logo_h - list_h) / 3)

    parts = [
        f'<rect x="{MARGIN}" y="{top}" width="{BOX_WIDTH}" height="{_num(bottom - top)}" rx="8" '
        f'fill="{theme["panel"]}" stroke="{theme["border"]}" />'
    ]
    y = top + gap
    parts.append(_logo(MARGIN + BOX_WIDTH / 2 - 2, y, theme))

    y += logo_h + gap + 10
    parts.append(_text(x, y, "Technologies", theme["section"], cls="bold"))
    y += 10
    parts.append(f'<clipPath id="bar"><rect x="{x}" y="{_num(y)}" width="{end - x}" height="7" rx="3.5" /></clipPath>')
    segments, segment_x = [], float(x)
    for item in technologies:
        width = (end - x) * item["percent"] / 100
        segments.append(
            f'<rect x="{_num(segment_x)}" y="{_num(y)}" width="{_num(width)}" height="7" fill="{color(item["name"])}" />'
        )
        segment_x += width
    parts.append(f'<g clip-path="url(#bar)"><g class="bar">{"".join(segments)}</g></g>')
    y += 24
    for item in technologies:
        parts.append(legend(y, item))
        y += row
    return parts


def render_svg(stats, mode="dark"):
    theme = THEMES[mode]
    info = _info_column(stats, theme)
    bottom = info.y - LINE + 8
    height = bottom + 20
    body = "\n  ".join(_left_box(stats, theme, 24, bottom) + info.parts)
    summary = ", ".join(f"{i['name']} {i['percent']}%" for i in stats["technologies"])

    return f"""<svg width="{WIDTH}" height="{height}" viewBox="0 0 {WIDTH} {height}" \
xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="card-title">
  <title id="card-title">GitHub stats for {escape(stats['username'])}: {escape(summary)}</title>
  <style>
    text {{ font: {FONT_SIZE}px {FONT}; font-variant-ligatures: none; white-space: pre; }}
    .title {{ font-size: {TITLE_SIZE}px; font-weight: bold; }}
    .bold {{ font-weight: bold; }}
    .small {{ font-size: {SMALL_SIZE}px; }}
    .in {{ animation: in .5s ease-out backwards; }}
    .bar {{ transform-origin: {MARGIN + BOX_PAD}px 0; animation: grow 1s ease-out backwards; }}
    .cursor {{ animation: blink 1.2s step-end infinite; }}
    @keyframes in {{ from {{ opacity: 0; transform: translateX(-4px); }} }}
    @keyframes grow {{ from {{ transform: scaleX(0); }} }}
    @keyframes blink {{ 50% {{ opacity: 0; }} }}
    @media (prefers-reduced-motion: reduce) {{ .in, .bar, .cursor {{ animation: none; }} }}
  </style>
  <linearGradient id="logo" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="{theme['logo_from']}" /><stop offset="1" stop-color="{theme['logo_to']}" />
  </linearGradient>
  <rect x=".5" y=".5" width="{WIDTH - 1}" height="{height - 1}" rx="10" fill="{theme['bg']}" stroke="{theme['border']}" />
  {body}
</svg>
"""
