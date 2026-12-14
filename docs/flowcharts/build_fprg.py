"""Build the exact runnable Flowgorithm version of the system flowchart.

Every node from `system-flowchart.png` appears here with the same text, in the
same order and with the same branches:

    Start
      Display login page
      Enter email and password        (input)
      Hash-check credentials ...
      Credentials valid?              (If)
        No  -> Display error -> retry (Do loop)
      Load user role and approval status
      Role?                           (If student / If vendor / admin)
        ...
      Log out and end session
    End

Flowgorithm forces a vertical layout, so the three lanes are nested If blocks
instead of columns. Database steps are simulated because Flowgorithm cannot
open SQLite.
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
    """A step from the diagram, shown as a process/output node."""
    return output(q(text))


# --------------------------------------------------------------- declarations

declares = [
    declare("email", "String"),
    declare("password", "String"),
    declare("role", "String"),
    declare("credentialsValid", "Boolean"),
    declare("vendorApproved", "Boolean"),
    declare("cartValid", "Boolean"),
    declare("approveApplicant", "Boolean"),
    declare("qty", "Integer"),
    declare("stock", "Integer"),
    declare("attempts", "Integer"),
    declare("paid", "Integer"),
    declare("total", "Real"),
    declare("cash", "Real"),
]

# ------------------------------------------------------- login + role routing

login_body: list[str] = [
    assign("attempts", "attempts + 1"),
    output(q("Enter email and password:"), newline=False),
    inp("email"),
    output(q("Password:"), newline=False),
    inp("password"),
    label("Hash-check credentials against the users table"),
    if_(
        'email = "admin@holycrossianscrave.test" and password = "Admin123!"',
        [
            assign("role", q("admin")),
            assign("vendorApproved", "True"),
            assign("credentialsValid", "True"),
        ],
        [
            if_(
                'email = "siomai@holycrossianscrave.test" and password = "Siomai123!"',
                [
                    assign("role", q("vendor")),
                    assign("vendorApproved", "True"),
                    assign("credentialsValid", "True"),
                ],
                [
                    if_(
                        'email = "newvendor@holycrossianscrave.test" and password = "New123!"',
                        [
                            assign("role", q("vendor")),
                            assign("vendorApproved", "False"),
                            assign("credentialsValid", "True"),
                        ],
                        [
                            if_(
                                'email = "student@holycrossianscrave.test" and password = "Student123!"',
                                [
                                    assign("role", q("student")),
                                    assign("credentialsValid", "True"),
                                ],
                                [assign("credentialsValid", "False")],
                            )
                        ],
                    )
                ],
            )
        ],
    ),
    if_(
        "credentialsValid = False",
        [label("Display error: Incorrect email or password")],
    ),
]

# ------------------------------------------------------------------- student

student: list[str] = [
    label("Browse stalls and menus"),
    label("Search and sort products"),
    assign("cartValid", "False"),
    do_(
        "cartValid = False",
        [
            output(q("Choose products and quantities - how many Siomai? "), newline=False),
            inp("qty"),
            if_(
                "qty >= 1 and qty <= stock",
                [assign("cartValid", "True")],
                [
                    output(
                        q("Cart or stock error: stock is ") + ' & stock & " item(s)."'
                    )
                ],
            ),
        ],
    ),
    label("Create order and deduct stock (one transaction)"),
    assign("stock", "stock - qty"),
    assign("total", "qty * 25.0"),
    output(
        q("Show receipt and order status: ")
        + ' & qty & " x Siomai = P" & total & " (PENDING)"'
    ),
]

# -------------------------------------------------------------------- vendor

vendor_approved: list[str] = [
    label("Vendor dashboard"),
    label("Manage stall, products, and stock"),
    label("Process orders and confirm cash payment"),
    output(q("Total cash collected: "), newline=False),
    inp("cash"),
    output(q("Orders paid: "), newline=False),
    inp("paid"),
    output(
        q("Update the open sales period: P") + ' & cash & " from " & paid & " order(s)."'
    ),
]

vendor: list[str] = [
    if_(
        "vendorApproved = True",
        vendor_approved,
        [label("Waiting-for-approval page")],
    )
]

# --------------------------------------------------------------------- admin

admin: list[str] = [
    label("Admin dashboard"),
    label("Review vendor applications"),
    output(q("Approve applicant? Type True or False: "), newline=False),
    inp("approveApplicant"),
    if_(
        "approveApplicant = True",
        [label("Create or link the stall")],
        [label("Reject application")],
    ),
    label("Manage users, stalls, and orders"),
]

# ---------------------------------------------------------------------- main

body: list[str] = [
    label("Display login page"),
    assign("attempts", "0"),
    assign("credentialsValid", "False"),
    assign("vendorApproved", "False"),
    assign("stock", "10"),
    do_(
        "credentialsValid = False and attempts < 3",
        login_body,
    ),
    if_(
        "credentialsValid = False",
        [output(q("Too many failed attempts. Run the flowchart again."))],
        [
            label("Load user role and approval status"),
            if_(
                'role = "student"',
                student,
                [if_('role = "vendor"', vendor, admin)],
            ),
            label("Log out and end session"),
        ],
    ),
]

xml = (
    '<?xml version="1.0"?>\n'
    '<flowgorithm fileversion="3.0">\n'
    "    <attributes>\n"
    '        <attribute name="name" value="HolyCrossiansCrave System Flowchart"/>\n'
    '        <attribute name="authors" value="HolyCrossiansCrave"/>\n'
    '        <attribute name="about" value="Runnable version of the system flowchart: login, credentials check, role routing, student order, vendor sales, admin approval, logout."/>\n'
    "    </attributes>\n"
    '    <function name="Main" type="None" variable="">\n'
    "        <parameters/>\n"
    "        <body>\n"
    + "".join(f"{IND * 3}{line}\n" for line in declares)
    + "".join(f"{IND * 3}{line}\n" for line in body)
    + "        </body>\n"
    "    </function>\n"
    "</flowgorithm>\n"
)

out = Path("docs/flowcharts")
out.mkdir(parents=True, exist_ok=True)
target = out / "holycrossianscrave-simulation.fprg"
target.write_text(xml, encoding="utf-8")
print(f"wrote {target} ({len(xml)} bytes)")
