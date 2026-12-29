"""Draws the profile card and the contact buttons as hand-written SVGs.

Card: the faceted "V" (Vulcanis) inside a radar with the personal info on the
left; GitHub numbers and the technologies ranking in tiles on the right.
Buttons: one small SVG each, because links inside an image don't work in a
README. README.md wraps every button in its own link.

Output only depends on the stats (no timestamps or randomness), so equal stats
give byte-identical files and the GitHub Action has nothing to commit.
"""
from xml.sax.saxutils import escape

from .classify import COLORS

SANS = "-apple-system,'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif"
MONO = "'Cascadia Code','Fira Code',Consolas,'Liberation Mono',Menlo,monospace"

THEMES = {
    "dark": {
        "bg": "#0c0d18", "tile": "#141626", "border": "#2b2f4a", "track": "#262a42", "dots": "#1d2036",
        "text": "#f5f3ff", "dim": "#a3a8c6", "accent": "#bd93f9", "glow": "#7c3aed", "glow_opacity": ".42",
        "add": "#4ade80", "del": "#ff7b86", "mono": "#f1f0fa",
        "facets": ("#e2ccff", "#bd93f9", "#8b5cf6", "#6d28d9"), "tip": "#ff79c6",
    },
    "light": {
        "bg": "#fbfaff", "tile": "#ffffff", "border": "#ddd6ee", "track": "#e9e4f5", "dots": "#ebe6f6",
        "text": "#1f1b33", "dim": "#625c7d", "accent": "#7440d4", "glow": "#a78bfa", "glow_opacity": ".38",
        "add": "#15803d", "del": "#c8303f", "mono": "#24292f",
        "facets": ("#c9a8fb", "#a373f2", "#7c4be0", "#5521b5"), "tip": "#e0559f",
    },
}

WIDTH, HEIGHT = 850, 486
LEFT, LEFT_END = 32, 276
RIGHT, RIGHT_END = 312, 818
RADAR_X, RADAR_Y = 154, 162

# The row of buttons is as wide as the card. Each image is an equal slice of
# that row (README.md shows them at 33.33%), and the button sits at a different
# offset in each slice: first and last touch the card's edges, gaps are equal.
BUTTONS_PER_ROW, BUTTON_GAP, BUTTON_HEIGHT = 3, 16, 62
BUTTON_SLICE = WIDTH / BUTTONS_PER_ROW
BUTTON_WIDTH = (WIDTH - (BUTTONS_PER_ROW - 1) * BUTTON_GAP) / BUTTONS_PER_ROW


def _num(value):
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _text(x, y, content, fill, size=13, weight=400, anchor="start", mono=False):
    attrs = ' class="m"' if mono else ""
    attrs += f' text-anchor="{anchor}"' if anchor != "start" else ""
    return (
        f'<text x="{_num(x)}" y="{_num(y)}" fill="{fill}" font-size="{size}" '
        f'font-weight="{weight}"{attrs}>{escape(str(content))}</text>'
    )


def _tile(theme, x, y, width, height, *content):
    return (
        f'<rect x="{_num(x + .5)}" y="{y + .5}" width="{_num(width - 1)}" height="{height - 1}" rx="10" '
        f'fill="{theme["tile"]}" stroke="{theme["border"]}" />' + "".join(content)
    )


def _logo(theme, x, y, width, height):
    """The faceted V, drawn on a 100x100 grid."""
    facets = (
        ((0, 0), (16, 0), (50, 74), (50, 88), (41, 88)),
        ((16, 0), (32, 0), (50, 44), (50, 74)),
        ((68, 0), (84, 0), (50, 74), (50, 44)),
        ((84, 0), (100, 0), (59, 88), (50, 88), (50, 74)),
    )
    shapes = list(zip(facets, theme["facets"])) + [(((50, 74), (59, 88), (50, 100), (41, 88)), theme["tip"])]
    return "".join(
        '<polygon points="{}" fill="{}" />'.format(
            " ".join(f"{_num(x + px * width / 100)},{_num(y + py * height / 100)}" for px, py in points), color
        )
        for points, color in shapes
    )


def _identity(stats, theme):
    cx, cy = RADAR_X, RADAR_Y
    ticks = "".join(
        f'<path d="M{cx} {cy - 90}v14" transform="rotate({angle} {cx} {cy})" stroke="{theme["accent"]}" />'
        for angle in (0, 90, 180, 270)
    )
    parts = [
        f'<circle cx="{cx}" cy="{cy}" r="120" fill="url(#glow)" />',
        f'<circle class="spin" cx="{cx}" cy="{cy}" r="78" fill="none" stroke="{theme["accent"]}" '
        f'stroke-opacity=".7" stroke-dasharray="6 5" />',
        f'<circle class="spin back" cx="{cx}" cy="{cy}" r="64" fill="none" stroke="{theme["accent"]}" '
        f'stroke-opacity=".55" stroke-width="1.5" pathLength="100" stroke-dasharray="14 6 3 10" />',
        ticks,
        _logo(theme, cx - 43, cy - 40, 86, 90),
        _text(cx, 276, stats["username"], theme["text"], 20, 700, "middle"),
        _text(cx, 297, stats["role"], theme["accent"], 14, 600, "middle"),
        f'<path d="M{LEFT} 313.500H{LEFT_END}" stroke="{theme["border"]}" />',
    ]
    rows = [
        ("OS", stats["os_list"]),
        ("IDE", stats["ide"]),
        ("Languages", ", ".join(stats["languages_real"])),
        ("Discord", stats["contact_discord"]),
        ("Hobbies", stats["hobby_software"]),
        ("", stats["hobby_real"]),
    ]
    for i, (label, value) in enumerate(rows):
        y = 339 + i * 22.4
        parts.append(_text(LEFT, y, label, theme["dim"]) if label else "")
        parts.append(_text(LEFT_END, y, value, theme["text"], 13, 600, "end"))
    return parts


def _numbers(stats, theme):
    gap = 10
    width = (RIGHT_END - RIGHT - 3 * gap) / 4
    parts = []

    def label(x, y, content):
        return _text(x, y, content.upper(), theme["dim"], 12, 600, mono=True)

    counters = [
        ("Commits", stats["commits"], f"{stats['repos_owned']:,} repos"),
        ("Contributions", stats["contributions"], f"{stats['contributions_year']:,} past year"),
        ("Pull requests", stats["pull_requests"], "opened"),
    ]
    for i, (title, number, note) in enumerate(counters):
        x = RIGHT + i * (width + gap)
        parts.append(_tile(
            theme, x, 74, width, 88,
            label(x + 12, 96, title),
            _text(x + 12, 126, f"{number:,}", theme["text"], 25, 700),
            _text(x + 12, 148, note, theme["accent"], 12.5, 500),
        ))

    x = RIGHT + 3 * (width + gap)
    community = []
    for i, (number, note) in enumerate((
        (stats["repos_contributed"], "contributed"), (stats["stars"], "stars"), (stats["followers"], "followers"),
    )):
        y = 99 + i * 23
        community.append(_text(x + 36, y, f"{number:,}", theme["accent"], 14, 700, "end"))
        community.append(_text(x + 42, y, note, theme["text"], 12.5))
    parts.append(_tile(theme, x, 74, width, 88, *community))

    # Lines of code: the bar splits added vs deleted.
    added, deleted = stats["loc_added"], stats["loc_deleted"]
    code_width = 2.6 * width + 2 * gap
    bar_x, bar_width = RIGHT + 14, code_width - 28
    split = bar_width * added / ((added + deleted) or 1)
    parts.append(_tile(
        theme, RIGHT, 172, code_width, 104,
        label(bar_x, 195, "Lines of code"),
        _text(bar_x, 226, f"{added - deleted:,}", theme["text"], 27, 700),
        f'<clipPath id="loc"><rect x="{bar_x}" y="236" width="{_num(bar_width)}" height="7" rx="3.5" /></clipPath>'
        f'<g clip-path="url(#loc)"><rect x="{bar_x}" y="236" width="{_num(bar_width)}" height="7" fill="{theme["del"]}" />'
        f'<rect x="{bar_x}" y="236" width="{_num(split)}" height="7" fill="{theme["add"]}" /></g>',
        _text(bar_x, 263, f"+{added:,} added", theme["add"], 12.5, 600),
        _text(bar_x + bar_width, 263, f"−{deleted:,} deleted", theme["del"], 12.5, 600, "end"),
    ))

    # Merged pull requests ring.
    x = RIGHT + code_width + gap
    merged = stats["pull_requests_merged"]
    percent = round(merged * 100 / (stats["pull_requests"] or 1))
    cx, cy = x + 48, 224
    ring = f'cx="{_num(cx)}" cy="{cy}" r="31" fill="none" stroke-width="7"'
    parts.append(_tile(
        theme, x, 172, RIGHT_END - x, 104,
        f'<circle {ring} stroke="{theme["track"]}" />',
        f'<circle class="ring" {ring} stroke="{theme["accent"]}" stroke-linecap="round" pathLength="100" '
        f'stroke-dasharray="{percent} 100" transform="rotate(-90 {_num(cx)} {cy})" />' if percent else "",
        _text(cx, cy + 5, f"{percent}%", theme["text"], 14, 700, "middle"),
        _text(x + 94, 222, f"{merged:,}", theme["add"], 22, 700),
        _text(x + 94, 242, "merged", theme["dim"], 13),
    ))
    return parts


def _technologies(stats, theme):
    items = stats["technologies"]

    def color(name):
        value = COLORS.get(name, COLORS["Other"])
        return theme["mono"] if value == "mono" else value

    total_width = RIGHT_END - RIGHT
    parts = [_text(RIGHT, 304, "TECHNOLOGIES", theme["accent"], 13, 700, mono=True)]
    bars, x = [], float(RIGHT)
    for item in items:
        width = total_width * item["percent"] / 100
        bars.append(f'<rect x="{_num(x)}" y="315" width="{_num(width)}" height="12" fill="{color(item["name"])}" />')
        x += width
    parts.append(
        f'<clipPath id="bar"><rect x="{RIGHT}" y="315" width="{total_width}" height="12" rx="6" /></clipPath>'
        f'<g clip-path="url(#bar)"><g class="grow">{"".join(bars)}</g></g>'
    )
    gap = 8
    width = (total_width - 4 * gap) / 5
    for i, item in enumerate(items):
        x, y = RIGHT + (i % 5) * (width + gap), 341 + (i // 5) * 58
        parts.append(_tile(
            theme, x, y, width, 50,
            f'<circle cx="{_num(x + 14)}" cy="{y + 17}" r="4" fill="{color(item["name"])}" />',
            _text(x + 24, y + 21.5, item["name"], theme["text"], 12.5, 600),
            _text(x + 24, y + 39, f'{item["percent"]:.1f}%', theme["dim"], 13, 600),
        ))
    return parts


def _style(extra=""):
    return (
        f"<style>text{{font-family:{SANS}}}.m{{font-family:{MONO}}}{extra}"
        "@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>"
    )


def render_svg(stats, mode="dark"):
    theme = THEMES[mode]
    corner = f'<path d="M12 28V12H28" fill="none" stroke="{theme["accent"]}" stroke-opacity=".8" stroke-width="1.5" />'
    corners = "".join(
        f'<g transform="translate({x} {y}) scale({sx} {sy})">{corner}</g>'
        for x, y, sx, sy in ((0, 0, 1, 1), (WIDTH, 0, -1, 1), (0, HEIGHT, 1, -1), (WIDTH, HEIGHT, -1, -1))
    )
    rail = f'<path d="M294.500 78V449" stroke="{theme["border"]}" />' + "".join(
        f'<circle cx="294.500" cy="{y}" r="3.500" fill="{theme["accent"]}" />' for y in (78, 172, 300, 449)
    )
    header = "".join([
        f'<circle class="pulse" cx="{LEFT + 4}" cy="37.500" r="4" fill="{theme["add"]}" />',
        _text(LEFT + 16, 42, stats["location"].upper(), theme["accent"], 13, 700, mono=True),
        _text(RIGHT_END, 42, f"UPTIME {stats['uptime'].upper()}", theme["dim"], 13, 600, "end", mono=True),
        f'<path d="M{LEFT} 57.500H{RIGHT_END}" stroke="url(#line)" />',
    ])
    body = "\n  ".join(_identity(stats, theme) + [rail] + _numbers(stats, theme) + _technologies(stats, theme))
    summary = ", ".join(f"{i['name']} {i['percent']}%" for i in stats["technologies"])
    css = (
        f".spin{{transform-origin:{RADAR_X}px {RADAR_Y}px;animation:spin 60s linear infinite}}"
        ".back{animation-direction:reverse;animation-duration:40s}"
        ".pulse{animation:pulse 2.4s ease-in-out infinite}"
        f".grow{{transform-origin:{RIGHT}px 0;animation:grow 1.1s cubic-bezier(.2,.8,.2,1) backwards}}"
        ".ring{animation:ring 1.3s ease-out backwards}"
        "@keyframes spin{to{transform:rotate(360deg)}}@keyframes pulse{50%{opacity:.3}}"
        "@keyframes grow{from{transform:scaleX(0)}}@keyframes ring{from{stroke-dasharray:0 100}}"
    )
    return f"""<svg width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" \
xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="card-title">
  <title id="card-title">GitHub stats for {escape(stats['username'])}: {escape(summary)}</title>
  {_style(css)}
  <defs>
    <radialGradient id="glow"><stop offset="0" stop-color="{theme['glow']}" stop-opacity="{theme['glow_opacity']}" /><stop offset="1" stop-color="{theme['glow']}" stop-opacity="0" /></radialGradient>
    <linearGradient id="line" gradientUnits="userSpaceOnUse" x1="{LEFT}" y1="0" x2="{RIGHT_END}" y2="0"><stop offset="0" stop-color="{theme['accent']}" /><stop offset="1" stop-color="{theme['border']}" /></linearGradient>
    <pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="12" cy="12" r="1" fill="{theme['dots']}" /></pattern>
  </defs>
  <rect x=".5" y=".5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="16" fill="{theme['bg']}" stroke="{theme['border']}" />
  <rect width="{WIDTH}" height="{HEIGHT}" rx="16" fill="url(#dots)" />
  {corners}
  {header}
  {body}
</svg>
"""


def render_button(label, value, position, mode="dark"):
    """`position` is the place in the row, starting at 0."""
    theme = THEMES[mode]
    x = position * (BUTTON_WIDTH + BUTTON_GAP - BUTTON_SLICE)
    end = x + BUTTON_WIDTH
    return f"""<svg width="{_num(BUTTON_SLICE)}" height="{BUTTON_HEIGHT}" viewBox="0 0 {_num(BUTTON_SLICE)} {BUTTON_HEIGHT}" \
xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(label)}">
  {_style()}
  <rect x="{_num(x + .5)}" y="5.500" width="{_num(BUTTON_WIDTH - 1)}" height="{BUTTON_HEIGHT - 7}" rx="12" fill="{theme['bg']}" stroke="{theme['accent']}" stroke-opacity=".55" />
  {_text(x + 18, 28, label.upper(), theme['accent'], 12, 700, mono=True)}
  {_text(x + 18, 47, value, theme['text'], 14, 500)}
  <path d="M{_num(end - 28)} 38l10 -10m-8 0h8v8" fill="none" stroke="{theme['accent']}" stroke-width="1.800" stroke-linecap="round" stroke-linejoin="round" />
</svg>
"""
