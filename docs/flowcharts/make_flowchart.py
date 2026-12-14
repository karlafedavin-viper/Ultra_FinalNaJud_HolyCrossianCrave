"""Generate a clean Flowgorithm-style system flowchart (SVG)."""

from __future__ import annotations

from pathlib import Path

TOP = 90
W, H = 1860, 1750

STROKE = "#263238"
TEXT = "#102027"
GREEN = "#dff3e4"
BLUE = "#e3f2fd"
AMBER = "#fff3cd"
WHITE = "#ffffff"
MUTED = "#5d6d7a"

parts: list[str] = []


def esc(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def wrap(text: str, width: float, size: float) -> list[str]:
    if "\n" in text:
        return text.split("\n")
    max_chars = max(10, int((width - 26) / (size * 0.55)))
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def text_block(cx, cy, lines, size, weight=600, fill=TEXT):
    line_height = size * 1.2
    start = cy - (len(lines) - 1) * line_height / 2
    for index, line in enumerate(lines):
        parts.append(
            f'<text x="{cx}" y="{start + index * line_height}" '
            f'font-family="Segoe UI, Arial, sans-serif" font-size="{size}" '
            f'font-weight="{weight}" fill="{fill}" text-anchor="middle" '
            f'dominant-baseline="middle">{esc(line)}</text>'
        )


def add_text(x, y, value, size=13, weight=700, fill=TEXT, anchor="middle"):
    parts.append(
        f'<text x="{x}" y="{y}" font-family="Segoe UI, Arial, sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" '
        f'text-anchor="{anchor}" dominant-baseline="middle">{esc(value)}</text>'
    )


def arrow(points):
    coords = " ".join(f"{x},{y}" for x, y in points)
    parts.append(
        f'<polyline points="{coords}" fill="none" stroke="{STROKE}" '
        f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" '
        f'marker-end="url(#arrowhead)"/>'
    )


def line(points):
    coords = " ".join(f"{x},{y}" for x, y in points)
    parts.append(
        f'<polyline points="{coords}" fill="none" stroke="{STROKE}" '
        f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
    )


def terminator(cx, cy, label, rx=80, ry=30):
    parts.append(
        f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{GREEN}" '
        f'stroke="{STROKE}" stroke-width="2.2"/>'
    )
    text_block(cx, cy, [label], 17, 700)


def process(cx, cy, w, h, label):
    parts.append(
        f'<rect x="{cx - w / 2}" y="{cy - h / 2}" width="{w}" height="{h}" '
        f'rx="9" ry="9" fill="{WHITE}" stroke="{STROKE}" stroke-width="2.2"/>'
    )
    text_block(cx, cy, wrap(label, w, 16), 16)


def io(cx, cy, w, h, label):
    skew = 18
    x1, x2 = cx - w / 2, cx + w / 2
    y1, y2 = cy - h / 2, cy + h / 2
    points = f"{x1 + skew},{y1} {x2},{y1} {x2 - skew},{y2} {x1},{y2}"
    parts.append(f'<polygon points="{points}" fill="{BLUE}" stroke="{STROKE}" stroke-width="2.2"/>')
    text_block(cx, cy, wrap(label, w, 15), 15)


def decision(cx, cy, w, h, label):
    points = f"{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}"
    parts.append(f'<polygon points="{points}" fill="{AMBER}" stroke="{STROKE}" stroke-width="2.2"/>')
    text_block(cx, cy, wrap(label, w * 0.6, 15), 15)


def tag(x, y, value, color):
    add_text(x, y, value, 13, 800, color)


YES = "#1b5e20"
NO = "#b71c1c"

Y = lambda v: v + TOP  # noqa: E731

SC, VC, AC = 380, 940, 1500

# ------------------------------------------------------------ title
add_text(W / 2, 38, "HolyCrossiansCrave — System Flowchart", 25, 800, "#40060f")
add_text(
    W / 2, 70,
    "Campus canteen pre-ordering and pickup · login → role routing → student, vendor, and admin tasks",
    14, 600, MUTED,
)

# ------------------------------------------------------------ main spine
terminator(VC, Y(80), "Start")
process(VC, Y(170), 290, 58, "Display login page")
io(VC, Y(262), 300, 58, "Enter email and password")
process(VC, Y(356), 400, 62, "Hash-check credentials against the users table")
decision(VC, Y(478), 320, 116, "Credentials valid?")
io(470, Y(478), 270, 66, "Display error: Incorrect email or password")
process(VC, Y(598), 330, 58, "Load user role and approval status")
decision(VC, Y(718), 300, 112, "Role?")

arrow([(VC, Y(110)), (VC, Y(141))])
arrow([(VC, Y(199)), (VC, Y(233))])
arrow([(VC, Y(291)), (VC, Y(325))])
arrow([(VC, Y(387)), (VC, Y(420))])
arrow([(VC, Y(536)), (VC, Y(569))])
tag(VC + 30, Y(556), "Yes", YES)

arrow([(VC - 160, Y(478)), (605, Y(478))])
tag(VC - 118, Y(462), "No", NO)
arrow([(470, Y(445)), (470, Y(262)), (790, Y(262))])
tag(470, Y(352), "retry", MUTED)

# ------------------------------------------------------------ student column
process(SC, Y(860), 280, 58, "Browse stalls and menus")
process(SC, Y(950), 280, 58, "Search and sort products")
io(SC, Y(1040), 300, 58, "Choose products and quantities")
decision(SC, Y(1160), 300, 116, "Cart and stock valid?")
process(SC, Y(1280), 330, 70, "Create order and deduct stock (one transaction)")
io(SC, Y(1372), 300, 58, "Show receipt and order status")

arrow([(VC - 150, Y(718)), (SC, Y(718)), (SC, Y(831))])
tag(650, Y(702), "Student", YES)
arrow([(SC, Y(889)), (SC, Y(921))])
arrow([(SC, Y(979)), (SC, Y(1011))])
arrow([(SC, Y(1069)), (SC, Y(1102))])
arrow([(SC, Y(1218)), (SC, Y(1245))])
tag(SC + 30, Y(1234), "Yes", YES)
arrow([(SC, Y(1315)), (SC, Y(1343))])

# invalid cart / stock loop back up the left margin
arrow([(SC - 150, Y(1160)), (205, Y(1160)), (205, Y(1040)), (SC - 150, Y(1040))])
tag(232, Y(1144), "No", NO)
add_text(198, Y(1200), "show error", 12, 600, MUTED, "end")

# ------------------------------------------------------------ vendor column
decision(VC, Y(860), 280, 116, "Vendor approved?")
io(1220, Y(860), 200, 62, "Waiting-for-approval page")
process(VC, Y(985), 300, 58, "Vendor dashboard")
process(VC, Y(1075), 320, 58, "Manage stall, products, and stock")
process(VC, Y(1165), 340, 58, "Process orders and confirm cash payment")
process(VC, Y(1255), 320, 58, "Update the open sales period")

arrow([(VC, Y(774)), (VC, Y(802))])
tag(VC + 55, Y(788), "Vendor", MUTED)
arrow([(VC, Y(918)), (VC, Y(956))])
tag(VC - 66, Y(950), "Yes", YES)
arrow([(VC + 140, Y(860)), (1112, Y(860))])
tag(VC + 156, Y(842), "No", NO)
arrow([(1150, Y(891)), (1150, Y(1412))])
arrow([(VC, Y(1014)), (VC, Y(1046))])
arrow([(VC, Y(1104)), (VC, Y(1136))])
arrow([(VC, Y(1194)), (VC, Y(1226))])
arrow([(VC, Y(1284)), (VC, Y(1412))])

# ------------------------------------------------------------ admin column
process(AC, Y(860), 290, 58, "Admin dashboard")
process(AC, Y(950), 290, 58, "Review vendor applications")
decision(AC, Y(1072), 280, 112, "Approve applicant?")
process(AC, Y(1195), 280, 58, "Create or link the stall")
io(1262, Y(1195), 160, 58, "Reject application")
process(AC, Y(1315), 330, 58, "Manage users, stalls, and orders")

arrow([(VC + 150, Y(718)), (AC, Y(718)), (AC, Y(831))])
tag(1250, Y(702), "Admin", YES)
arrow([(AC, Y(889)), (AC, Y(921))])
arrow([(AC, Y(979)), (AC, Y(1016))])
arrow([(AC, Y(1128)), (AC, Y(1166))])
tag(AC + 20, Y(1146), "Yes", YES)
arrow([(AC - 140, Y(1072)), (1262, Y(1072)), (1262, Y(1166))])
tag(AC - 118, Y(1054), "No", NO)
arrow([(AC, Y(1224)), (AC, Y(1286))])
arrow([(1262, Y(1224)), (1262, Y(1412))])
arrow([(AC, Y(1344)), (AC, Y(1412))])

# ------------------------------------------------------------ convergence
line([(SC, Y(1401)), (SC, Y(1412)), (AC, Y(1412))])
arrow([(VC, Y(1412)), (VC, Y(1444))])
process(VC, Y(1475), 240, 58, "Log out and end session")
terminator(VC, Y(1560), "End")
arrow([(VC, Y(1504)), (VC, Y(1530))])

add_text(
    40, 1705,
    "Rounded rectangles are processes (database reads and writes); parallelograms are input/output; "
    "diamonds are If decisions, and the return arrows are the loops.",
    12, 500, MUTED, "start",
)

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs>
  <marker id="arrowhead" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto">
    <path d="M0,0 L10,4 L0,8 z" fill="{STROKE}"/>
  </marker>
</defs>
<rect width="{W}" height="{H}" fill="#ffffff"/>
{chr(10).join(parts)}
</svg>
'''

out = Path("docs/flowcharts")
out.mkdir(parents=True, exist_ok=True)
(out / "system-flowchart.svg").write_text(svg)
print(f"wrote {out / 'system-flowchart.svg'} ({len(svg)} bytes)")
