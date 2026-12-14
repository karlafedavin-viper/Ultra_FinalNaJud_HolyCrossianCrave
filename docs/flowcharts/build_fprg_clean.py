"""Build the hand-buildable Flowgorithm version (short labels, flat branches).

This file is the one to recreate by hand. Every branch is either straight
down (the normal path) or a small Else to the right, so the whole chart can be
built in one column without dragging connectors around.

Logic is identical to `holycrossianscrave-simulation.fprg`:

    login (4 demo accounts) -> role -> student / vendor / admin -> logout
"""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

IND = "    "


def attr(value: str) -> str:
    return escape(value, {'"': "&quot;"})


def q(text: str) -> str:
    return f'"{text}"'


def declare(name: str, type_: str) -> str:
    return f'<declare name="{attr(name)}" type="{type_}" array="False" size=""/>'


def assign(name: str, expression: str) -> str:
    return f'<assign variable="{attr(name)}" expression="{attr(expression)}"/>'


def output(expression: str, newline: bool = True) -> str:
    return f'<output expression="{attr(expression)}" newline="{newline}"/>'


def inp(name: str) -> str:
    return f'<input variable="{attr(name)}"/>'


def if_(condition: str, then: list[str], otherwise: list[str] | None = None) -> str:
    parts = [f'<if expression="{attr(condition)}">', "<then>", *then, "</then>"]
    if otherwise:
        parts.extend(["<else>", *otherwise, "</else>"])
    else:
        parts.append("<else/>")
    parts.append("</if>")
    return "".join(parts)


def do_(condition: str, body: list[str]) -> str:
    return f'<do expression="{attr(condition)}">' + "".join(body) + "</do>"


def label(text: str) -> str:
    return output(q(text))


DECLARES = [
    declare("email", "String"),
    declare("password", "String"),
    declare("role", "String"),
    declare("approved", "Boolean"),
    declare("cartOK", "Boolean"),
    declare("approve", "Boolean"),
    declare("qty", "Integer"),
    declare("stock", "Integer"),
    declare("tries", "Integer"),
    declare("cash", "Integer"),
    declare("paid", "Integer"),
    declare("total", "Integer"),
]

STUDENT_EMAIL = "student@holycrossianscrave.test"
VENDOR_EMAIL = "siomai@holycrossianscrave.test"
PENDING_EMAIL = "newvendor@holycrossianscrave.test"
ADMIN_EMAIL = "admin@holycrossianscrave.test"

login_body = [
    assign("tries", "tries + 1"),
    output(q("Email:")),
    inp("email"),
    output(q("Password:")),
    inp("password"),
    label("Checking login"),
    if_(
        f'email = "{STUDENT_EMAIL}" and password = "Student123!"',
        [assign("role", q("student"))],
    ),
    if_(
        f'email = "{VENDOR_EMAIL}" and password = "Siomai123!"',
        [assign("role", q("vendor")), assign("approved", "True")],
    ),
    if_(
        f'email = "{PENDING_EMAIL}" and password = "New123!"',
        [assign("role", q("vendor")), assign("approved", "False")],
    ),
    if_(
        f'email = "{ADMIN_EMAIL}" and password = "Admin123!"',
        [assign("role", q("admin"))],
    ),
    if_('role = "guest"', [output(q("Wrong email or password"))]),
]

student = [
    label("Browse stalls"),
    label("Search / sort"),
    assign("cartOK", "False"),
    do_(
        "cartOK = False",
        [
            output(q("Qty:")),
            inp("qty"),
            if_(
                "qty >= 1 and qty <= stock",
                [assign("cartOK", "True")],
                [output(q("Stock: ") + ' & stock & " item(s)"')],
            ),
        ],
    ),
    label("Create order"),
    assign("stock", "stock - qty"),
    assign("total", "qty * 25"),
    output(q("Receipt: ") + ' & qty & " x Siomai = P" & total'),
]

vendor = [
    if_(
        "approved = True",
        [
            label("Vendor home"),
            label("Manage stall"),
            label("Orders / cash"),
            output(q("Cash:")),
            inp("cash"),
            output(q("Paid:")),
            inp("paid"),
            output(q("Sales: P") + ' & cash & " from " & paid & " order(s)"'),
        ],
        [label("Wait approval")],
    )
]

admin = [
    label("Admin home"),
    label("Applications"),
    output(q("Approve? True/False:")),
    inp("approve"),
    if_(
        "approve = True",
        [label("Create stall")],
        [label("Reject")],
    ),
    label("Users / stalls"),
]

BODY = [
    label("Login page"),
    assign("tries", "0"),
    assign("role", q("guest")),
    assign("approved", "False"),
    assign("stock", "10"),
    do_(
        'role = "guest" and tries < 3',
        login_body,
    ),
    if_(
        'role = "guest"',
        [label("Too many attempts")],
        [
            label("Load role"),
            if_('role = "student"', student),
            if_('role = "vendor"', vendor),
            if_('role = "admin"', admin),
            label("Log out"),
        ],
    ),
]

xml = (
    '<?xml version="1.0"?>\n'
    '<flowgorithm fileversion="3.0">\n'
    "    <attributes>\n"
    '        <attribute name="name" value="HolyCrossiansCrave (hand-build version)"/>\n'
    '        <attribute name="authors" value="HolyCrossiansCrave"/>\n'
    '        <attribute name="about" value="Short-label version of the HolyCrossiansCrave system flowchart: login, role routing, student order, vendor sales, admin approval, logout."/>\n'
    "    </attributes>\n"
    '    <function name="Main" type="None" variable="">\n'
    "        <parameters/>\n"
    "        <body>\n"
    + "".join(f"{IND * 3}{line}\n" for line in DECLARES)
    + "".join(f"{IND * 3}{line}\n" for line in BODY)
    + "        </body>\n"
    "    </function>\n"
    "</flowgorithm>\n"
)

out = Path("docs/flowcharts")
out.mkdir(parents=True, exist_ok=True)
target = out / "holycrossianscrave-clean.fprg"
target.write_text(xml, encoding="utf-8")
print(f"wrote {target} ({len(xml)} bytes)")
