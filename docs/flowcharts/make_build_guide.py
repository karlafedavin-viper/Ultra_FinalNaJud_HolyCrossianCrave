"""Generate the Flowgorithm build sheet (image + text) from the clean .fprg.

Outputs:
  build-sheet.png            one numbered row per shape, ready to follow
  build-sheet.pdf            same sheet, paginated A4 landscape
  build-sheet.txt            plain-text copy of the numbered rows
  flowgorithm-step-by-step.md  the click-by-click manual

Run from the repository root:

    .venv/bin/python docs/flowcharts/make_build_guide.py
"""

from __future__ import annotations

import html
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE = Path(__file__).parent
SOURCE = HERE / "holycrossianscrave-clean.fprg"

SHAPES = {
    "output": "Output",
    "assign": "Assign",
    "input": "Input",
    "if": "If",
    "do": "Do",
}
COLORS = {
    "output": "#1565c0",
    "assign": "#2e7d32",
    "input": "#00796b",
    "if": "#b26a00",
    "do": "#6a1b9a",
}

# ------------------------------------------------------------------ flattening


def expr_of(el: ET.Element) -> str:
    if el.tag == "if":
        return el.get("expression", "")
    if el.tag == "do":
        return el.get("expression", "")
    if el.tag == "assign":
        return f"{el.get('variable')} = {el.get('expression')}"
    if el.tag == "output":
        return el.get("expression", "")
    if el.tag == "input":
        return el.get("variable", "")
    return ""


def label_of(el: ET.Element) -> str:
    """Short label for the image / shell."""
    tag = el.tag
    if tag == "output":
        return el.get("expression", "")
    if tag == "assign":
        return f"{el.get('variable')} = {el.get('expression')}"
    if tag == "input":
        return el.get("variable", "")
    if tag == "if":
        return el.get("expression", "")
    if tag == "do":
        return el.get("expression", "")
    return ""


def section_for(el: ET.Element) -> str | None:
    if el.tag == "if":
        value = el.get("expression", "")
        if value == 'role = "student"':
            return "Part 2 — Student"
        if value == 'role = "vendor"':
            return "Part 3 — Vendor"
        if value == 'role = "admin"':
            return "Part 4 — Administrator"
    if el.tag == "output" and el.get("expression") == '"Log out"':
        return "Part 5 — Finish"
    return None


def where_text(path: list[tuple[str, int, str]]) -> str:
    """Only the immediate parent; indentation shows the rest."""
    if not path:
        return "main flow"
    kind, number, branch = path[-1]
    if kind == "Do":
        return f"Do #{number}"
    return f"If #{number} {'true' if branch == 'T' else 'false'}"


def flatten(body: ET.Element) -> list[dict]:
    rows: list[dict] = []
    counter = {"n": 0}
    started = {"login": False}

    def walk(node: ET.Element, path: list[tuple[str, int, str]]) -> None:
        for el in node:
            if el.tag in ("then", "else", "body"):
                walk(el, path)
                continue
            if el.tag not in SHAPES:
                continue

            if not started["login"]:
                rows.append({"kind": "header", "text": "Part 1 — Login"})
                started["login"] = True

            section = section_for(el)
            if section:
                rows.append({"kind": "header", "text": section})

            counter["n"] += 1
            number = counter["n"]
            rows.append(
                {
                    "kind": "step",
                    "n": number,
                    "tag": el.tag,
                    "shape": SHAPES[el.tag],
                    "text": label_of(el),
                    "where": where_text(path),
                    "depth": len(path),
                    "newline": el.get("newline", "True") != "False",
                }
            )

            if el.tag == "if":
                then = el.find("then")
                if then is not None:
                    walk(then, path + [("If", number, "T")])
                otherwise = el.find("else")
                if otherwise is not None and len(list(otherwise)):
                    rows.append(
                        {
                            "kind": "else",
                            "text": "Else — put the next rows on the false (right) branch",
                            "where": where_text(path + [("If", number, "F")]),
                            "depth": len(path),
                        }
                    )
                    walk(otherwise, path + [("If", number, "F")])
            elif el.tag == "do":
                walk(el, path + [("Do", number, "B")])

    walk(body, [])
    return rows


# ---------------------------------------------------------------------- files

root = ET.parse(SOURCE).getroot()
body = root.find("function").find("body")
declares = [
    (el.get("name"), el.get("type"))
    for el in body
    if el.tag == "declare"
]
rows = flatten(body)

# ------------------------------------------------------------------- html

ICONS = {
    "output": '<polygon points="7,3 38,3 33,21 2,21"/>',
    "input": '<polygon points="7,3 38,3 33,21 2,21"/>',
    "assign": '<rect x="3" y="3" width="34" height="18" rx="2"/>',
    "if": '<polygon points="20,2 38,12 20,22 2,12"/>',
    "do": '<polygon points="8,3 32,3 38,12 32,21 8,21 2,12"/>',
}


def icon(tag: str, size: int = 26) -> str:
    color = COLORS[tag]
    return (
        f'<svg class="icon" width="{size * 1.6:.0f}" height="{size}" '
        f'viewBox="0 0 40 24" fill="{color}22" stroke="{color}" stroke-width="2">'
        f"{ICONS[tag]}</svg>"
    )


def html_rows() -> str:
    out: list[str] = []
    for row in rows:
        if row["kind"] == "header":
            out.append(f'<div class="section">{html.escape(row["text"])}</div>')
            continue
        if row["kind"] == "else":
            indent = 26 * row["depth"]
            out.append(
                f'<div class="row else"><span class="num"></span>'
                f'<span class="body" style="margin-left:{indent}px">'
                f'<span class="tag" style="color:#8a6d3b">ELSE</span>'
                f'<span class="code muted">next rows go on the false (right) branch</span>'
                f'</span>'
                f'<span class="where">{html.escape(row["where"])}</span></div>'
            )
            continue

        tag = row["tag"]
        text = html.escape(row["text"])
        if tag == "output":
            text = f'<span class="quote">{text}</span>'
        where = html.escape(row["where"])
        indent = 26 * row["depth"]
        out.append(
            f'<div class="row">'
            f'<span class="num">{row["n"]}</span>'
            f'<span class="body" style="margin-left:{indent}px">'
            f'{icon(tag)}'
            f'<span class="tag" style="color:{COLORS[tag]}">{row["shape"].upper()}</span>'
            f'<span class="code">{text}</span>'
            f'</span>'
            f'<span class="where">{where}</span>'
            f"</div>"
        )
    return "\n".join(out)


def declare_cards() -> str:
    cards = []
    for name, type_ in declares:
        cards.append(
            f'<div class="var"><span class="varname">{html.escape(name)}</span>'
            f'<span class="vartype">{html.escape(type_)}</span></div>'
        )
    return "".join(cards)


document = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
  @page {{ size: A4 landscape; margin: 10mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 46px 52px 40px;
    background: #fbfbfd; color: #14202b;
    font-family: "Segoe UI", -apple-system, Helvetica, Arial, sans-serif;
  }}
  h1 {{ margin: 0 0 4px; font-size: 30px; letter-spacing: -0.3px; color: #4a0d16; }}
  .sub {{ margin: 0 0 18px; color: #5d6d7a; font-size: 15px; }}
  .legend {{ display: flex; gap: 18px; align-items: center; padding: 10px 14px;
    background: #fff; border: 1px solid #e2e6ea; border-radius: 10px; margin-bottom: 16px; }}
  .legend .item {{ display: flex; gap: 6px; align-items: center; font-size: 13px;
    font-weight: 700; color: #37474f; }}
  .legend .hint {{ margin-left: auto; font-size: 12px; font-weight: 500; color: #6b7c8a; }}
  .box {{ background: #fff; border: 1px solid #e2e6ea; border-radius: 12px;
    padding: 14px 16px 16px; margin-bottom: 18px; }}
  .box h2 {{ margin: 0 0 10px; font-size: 15px; letter-spacing: .4px;
    text-transform: uppercase; color: #4a0d16; }}
  .hintline {{ font-size: 12.5px; color: #5d6d7a; margin: -4px 0 12px; }}
  .vars {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px 14px; }}
  .var {{ display: flex; justify-content: space-between; align-items: center;
    font-family: Menlo, Consolas, monospace; font-size: 13px;
    background: #f6f8fa; border: 1px solid #e6eaee; border-radius: 7px; padding: 5px 9px; }}
  .varname {{ color: #14202b; }}
  .vartype {{ color: #6a1b9a; font-size: 11px; text-transform: uppercase; letter-spacing: .5px; }}
  .sheet {{ background: #fff; border: 1px solid #e2e6ea; border-radius: 12px;
    padding: 8px 12px 12px; }}
  .section {{ margin: 14px 0 6px; padding: 7px 12px; border-radius: 7px;
    background: #4a0d16; color: #fff; font-size: 13px; font-weight: 800;
    letter-spacing: .6px; text-transform: uppercase; }}
  .section:first-child {{ margin-top: 4px; }}
  .row {{ display: flex; align-items: center; min-height: 33px;
    padding: 2px 6px; border-radius: 6px; break-inside: avoid; }}
  .body {{ display: flex; align-items: center; gap: 10px; flex: 1 1 auto; min-width: 0; }}
  .row:nth-child(even) {{ background: #f7f9fb; }}
  .row.else {{ background: #fff8e1; }}
  .num {{ flex: 0 0 34px; height: 24px; border-radius: 12px; background: #eef1f4;
    color: #37474f; font-size: 12px; font-weight: 800; display: flex;
    align-items: center; justify-content: center; }}
  .icon {{ flex: 0 0 42px; }}
  .tag {{ flex: 0 0 62px; font-size: 10px; font-weight: 800; letter-spacing: .7px; }}
  .code {{ flex: 1 1 auto; font-family: Menlo, Consolas, monospace; font-size: 14.5px;
    line-height: 1.3; color: #14202b; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .code.muted {{ color: #8a6d3b; font-size: 12.5px; }}
  .quote {{ color: #1565c0; }}
  .where {{ flex: 0 0 120px; text-align: right; font-size: 10.5px; color: #96a5b1; white-space: nowrap; }}
  .footer {{ margin-top: 14px; font-size: 11.5px; color: #7b8b98; }}
</style>
</head>
<body>
  <h1>HolyCrossiansCrave — Flowgorithm build sheet</h1>
  <p class="sub">62 shapes, short labels · one row = one shape · indentation = inside the shape above (true branch of an If, or a Do loop)</p>

  <div class="legend">
    <span class="item">{icon('output', 22)} Output</span>
    <span class="item">{icon('assign', 22)} Assign</span>
    <span class="item">{icon('input', 22)} Input</span>
    <span class="item">{icon('if', 22)} If</span>
    <span class="item">{icon('do', 22)} Do</span>
    <span class="hint">Click an arrow, then the shape button · true = down, false = right</span>
  </div>

  <div class="box">
    <h2>First add these {len(declares)} Declare shapes</h2>
    <div class="hintline">The four long If rows (13, 15, 18, 21) are four separate shapes in a row — not nested. Inside each one there is only the assignment shown.</div>
    <div class="vars">{declare_cards()}</div>
  </div>

  <div class="sheet">
    {html_rows()}
  </div>

  <p class="footer">Test logins — student@holycrossianscrave.test / Student123! · siomai@holycrossianscrave.test / Siomai123! · newvendor@holycrossianscrave.test / New123! · admin@holycrossianscrave.test / Admin123!</p>
</body>
</html>
"""

(HERE / "build-sheet.html").write_text(document, encoding="utf-8")

# ------------------------------------------------------------------ markdown

md: list[str] = []
md.append("# Rebuild the flowchart in Flowgorithm — step by step\n")
md.append(
    "**Build sheet:** [`build-sheet.png`](build-sheet.png) · "
    "[`build-sheet.pdf`](build-sheet.pdf) · "
    "[`build-sheet.txt`](build-sheet.txt)\n"
)
md.append(
    "Every row of the build sheet is **one shape**. The number in the left circle is the "
    "step number used below. Indented rows sit inside the shape above them: on the "
    "**True (down)** branch of an `If`, or inside a `Do` loop.\n"
)
md.append(
    "> Shortcut: `holycrossianscrave-clean.fprg` already contains this exact chart. "
    "If you can borrow a Windows PC, open it there and press **Run** — no drawing. "
    "The rest of this page is only for rebuilding it by hand.\n"
)
md.append("---\n")

md.append("## Before you start\n")
md.append(
    "1. Open Flowgorithm. A blank chart appears with **Start** and **End** already in place.\n"
    "2. The shape buttons sit in the shape toolbar: **Declare**, **Input**, "
    "**Output**, **Assign**, **If**, **While**, **For**, **Do**, **Call**, **Comment**. "
    "If your version has a **Variables** button instead of Declare, add the variables there.\n"
    "3. To insert a shape: **click the arrow (the line between two shapes)**, then click "
    "the shape button. The shape is inserted at that arrow. If your version inserts at the "
    "selected shape instead, click the shape button first and then the arrow.\n"
    "4. In every dialog, type the text from the **Type exactly** column. Strings need "
    "their double quotes, e.g. `\"Login page\"`.\n"
    "5. **If** shapes: the **True** branch goes down and the **False** branch goes to the "
    "right. Build the True-branch rows first, then click the arrow on the right branch and "
    "add the rows after an **ELSE** marker.\n"
    "6. **Do** shapes: type the condition, then click the arrow directly below the Do "
    "shape to add its body. The loop repeats while the condition is true.\n"
    "7. To continue **after a Do loop**, click the loop's exit arrow (the one that leaves "
    "the hexagon, normally on the right), not the arrow that loops back up. To continue "
    "**after an If**, click the arrow under the last row of its true branch.\n"
)
md.append("---\n")

md.append(f"## Step 1 — Add the {len(declares)} variables\n")
md.append(
    "Click **Declare**, type the name, choose the type, and click OK. Do this once for "
    "each line below (they can be in any order):\n"
)
md.append("| Variable | Type |")
md.append("|---|---|")
for name, type_ in declares:
    md.append(f"| `{name}` | {type_} |")
md.append("")

md.append("---\n")
md.append("## Step 2 — Build the rest, in order\n")
md.append(
    "Flowgorithm has no free-text process box, so every step from the diagram is an "
    "**Output** shape with the step text in quotes. The only real input shapes are the "
    "ones that read `email`, `password`, `qty`, `cash`, `paid`, and `approve`.\n"
)

current_section = None
for row in rows:
    if row["kind"] == "header":
        current_section = row["text"]
        if md and md[-1].startswith("|"):
            md.append("")
        md.append(f"### {current_section}\n")
        md.append("| # | Shape | Type exactly | Place it |")
        md.append("|---|---|---|---|")
        continue
    if row["kind"] == "else":
        md.append(
            f"| | **ELSE** | *(click the arrow on the false / right branch)* | "
            f"{row['where']} |"
        )
        continue
    md.append(
        f"| {row['n']} | {row['shape']} | `{row['text'].replace('|', '/')}` | {row['where']} |"
    )

md.append("")
md.append("---\n")
md.append("## Step 3 — Run it\n")
md.append(
    "Press **Run** (F5). The console opens and the chart starts asking for input. "
    "Use the four test accounts:\n"
)
md.append("| Log in as | Email | Password | Answer the next prompts with |")
md.append("|---|---|---|---|")
md.append("| Student | `student@holycrossianscrave.test` | `Student123!` | quantity `2` |")
md.append("| Approved vendor | `siomai@holycrossianscrave.test` | `Siomai123!` | cash `150`, orders `2` |")
md.append("| Pending vendor | `newvendor@holycrossianscrave.test` | `New123!` | — |")
md.append("| Administrator | `admin@holycrossianscrave.test` | `Admin123!` | `True` or `False` |")
md.append("")
md.append("### What you should see\n")
md.append("**Student** (`student@…` / `Student123!`, quantity `2`):\n")
md.append("```text\nLogin page\nEmail:\nPassword:\nChecking login\nLoad role\nBrowse stalls\nSearch / sort\nQty:\nCreate order\nReceipt: 2 x Siomai = P50\nLog out\n```\n")
md.append("**Approved vendor** (cash `150`, orders `2`):\n")
md.append("```text\nLogin page\nEmail:\nPassword:\nChecking login\nLoad role\nVendor home\nManage stall\nOrders / cash\nCash:\nPaid:\nSales: P150 from 2 order(s)\nLog out\n```\n")
md.append("**Pending vendor**: `Login page → … → Load role → Wait approval → Log out`\n")
md.append("**Administrator** (`True`): `Load role → Admin home → Applications → Approve? True/False: → Create stall → Users / stalls → Log out`\n")
md.append("**Wrong password**: the Do loop repeats `Email: / Password: / Checking login / Wrong email or password` up to three times, then prints `Too many attempts`.\n")

md.append("---\n")
md.append("## If something looks wrong\n")
md.append("| Symptom | Cause | Fix |")
md.append("|---|---|---|")
md.append(
    "| A shape shows `Di...` or `credentialsV...` | Flowgorithm shortens long labels to fit the box; the full text is still inside | Double-click the shape to see it. This build sheet uses short labels on purpose |"
)
md.append(
    "| `Expected 'Then'` or the If dialog rejects the text | The condition has a bare word instead of a quoted string | Write `role = \"guest\"`, not `role = guest` |"
)
md.append(
    "| `Variable 'role' is not declared` | The Declare shapes are missing or misspelled | Add all 12 from Step 1; names are case-sensitive |"
)
md.append(
    "| The Do loop never stops | The condition is reversed | `Do` repeats **while true**. Use `role = \"guest\" and tries < 3`; it exits when login succeeds or after 3 tries |"
)
md.append(
    "| The program jumps straight to `Log out` | The role Ifs are nested inside each other instead of one after another | All three role Ifs (`student`, `vendor`, `admin`) sit one below the other on the main line, inside the outer `role = \"guest\"` Else |"
)
md.append(
    "| String output shows `\"Login page\"` with quotes | You typed extra quotes inside the dialog | Type `\"Login page\"` once — the dialog itself does not add quotes |"
)
md.append("")
md.append("---\n")
md.append("## How this relates to `system-flowchart.png`\n")
md.append(
    "The picture uses one **Role?** diamond with three exits and one column per role. "
    "Flowgorithm only draws True/False diamonds and always lays shapes out in a single "
    "column, so the runnable version uses:\n"
)
md.append(
    "- four flat `If` shapes for the four test accounts (instead of one long condition),\n"
    "- three flat `If` shapes for the roles (each false for the other two roles, so the "
    "result is the same as one three-way diamond),\n"
    "- `Do … Loop` shapes where the picture draws a return arrow.\n"
)
md.append(
    "Same steps, same decisions, same order — just drawn the way Flowgorithm is able to draw it.\n"
)

(HERE / "flowgorithm-step-by-step.md").write_text("\n".join(md), encoding="utf-8")

# ------------------------------------------------------------------ plain text

plain = [
    "HOLYCROSSIANSCRAVE — FLOWOGRAM BUILD SHEET",
    "One row = one shape. Build top to bottom; indented rows go inside the row above.",
    "",
    "FIRST ADD THESE DECLARE SHAPES:",
]
for name, type_ in declares:
    plain.append(f"  Declare {name:<10} As {type_}")
plain.append("")
for row in rows:
    if row["kind"] == "header":
        plain.append("")
        plain.append(f"=== {row['text'].upper()} ===")
        continue
    if row["kind"] == "else":
        plain.append(f"      {'  ' * row['depth']}ELSE -> false (right) branch")
        continue
    indent = "  " * row["depth"]
    plain.append(
        f"{row['n']:>3}. {row['shape']:<6} {indent}{row['text']}"
        + (f"   [{row['where']}]" if row["where"] != "main flow" else "")
    )
plain.append("")
(HERE / "build-sheet.txt").write_text("\n".join(plain), encoding="utf-8")

# ------------------------------------------------------------------ render

html_path = (HERE / "build-sheet.html").resolve()
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1680, "height": 1200}, device_scale_factor=2)
    page.goto(html_path.as_uri())
    page.wait_for_timeout(300)
    height = page.evaluate("document.body.scrollHeight")
    page.set_viewport_size({"width": 1680, "height": height})
    boxes = page.evaluate(
        """() => Array.from(document.querySelectorAll('.row, .section'))
            .map(e => ({top: e.offsetTop, bottom: e.offsetTop + e.offsetHeight}))"""
    )
    page.screenshot(path=str(HERE / "build-sheet.png"), full_page=True, timeout=120000)
    browser.close()

print(f"wrote build-sheet.png ({height}px tall)")

# A4 landscape pages for the printable PDF, split between rows (never through one)
sheet = Image.open(HERE / "build-sheet.png").convert("RGB")
scale = 2200 / sheet.width
scaled = sheet.resize((2200, int(sheet.height * scale)), Image.LANCZOS)
page_w, page_h = 2339, 1654  # A4 landscape at 200 dpi
margin = 60
usable_h = page_h - 2 * margin

breaks = [0]
for box in boxes:
    bottom = round(box["bottom"] * scale)
    if bottom - breaks[-1] > usable_h and bottom > breaks[-1]:
        breaks.append(round(box["top"] * scale))
breaks.append(scaled.height)

pages = []
for start, end in zip(breaks, breaks[1:]):
    if end <= start:
        continue
    chunk = scaled.crop((0, start, scaled.width, end))
    canvas = Image.new("RGB", (page_w, page_h), "white")
    canvas.paste(chunk, ((page_w - chunk.width) // 2, margin))
    pages.append(canvas)

pages[0].save(
    HERE / "build-sheet.pdf",
    save_all=True,
    append_images=pages[1:],
    resolution=200,
)
print(f"wrote build-sheet.pdf ({len(pages)} pages)")
print(f"wrote build-sheet.txt and flowgorithm-step-by-step.md")
