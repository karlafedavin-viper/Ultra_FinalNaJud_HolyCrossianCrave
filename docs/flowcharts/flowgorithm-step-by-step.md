# Rebuild the flowchart in Flowgorithm — step by step

**Build sheet:** [`build-sheet.png`](build-sheet.png) · [`build-sheet.pdf`](build-sheet.pdf) · [`build-sheet.txt`](build-sheet.txt)

Every row of the build sheet is **one shape**. The number in the left circle is the step number used below. Indented rows sit inside the shape above them: on the **True (down)** branch of an `If`, or inside a `Do` loop.

> Shortcut: `holycrossianscrave-clean.fprg` already contains this exact chart. If you can borrow a Windows PC, open it there and press **Run** — no drawing. The rest of this page is only for rebuilding it by hand.

---

## Before you start

1. Open Flowgorithm. A blank chart appears with **Start** and **End** already in place.
2. The shape buttons sit in the shape toolbar: **Declare**, **Input**, **Output**, **Assign**, **If**, **While**, **For**, **Do**, **Call**, **Comment**. If your version has a **Variables** button instead of Declare, add the variables there.
3. To insert a shape: **click the arrow (the line between two shapes)**, then click the shape button. The shape is inserted at that arrow. If your version inserts at the selected shape instead, click the shape button first and then the arrow.
4. In every dialog, type the text from the **Type exactly** column. Strings need their double quotes, e.g. `"Login page"`.
5. **If** shapes: the **True** branch goes down and the **False** branch goes to the right. Build the True-branch rows first, then click the arrow on the right branch and add the rows after an **ELSE** marker.
6. **Do** shapes: type the condition, then click the arrow directly below the Do shape to add its body. The loop repeats while the condition is true.
7. To continue **after a Do loop**, click the loop's exit arrow (the one that leaves the hexagon, normally on the right), not the arrow that loops back up. To continue **after an If**, click the arrow under the last row of its true branch.

---

## Step 1 — Add the 12 variables

Click **Declare**, type the name, choose the type, and click OK. Do this once for each line below (they can be in any order):

| Variable | Type |
|---|---|
| `email` | String |
| `password` | String |
| `role` | String |
| `approved` | Boolean |
| `cartOK` | Boolean |
| `approve` | Boolean |
| `qty` | Integer |
| `stock` | Integer |
| `tries` | Integer |
| `cash` | Integer |
| `paid` | Integer |
| `total` | Integer |

---

## Step 2 — Build the rest, in order

Flowgorithm has no free-text process box, so every step from the diagram is an **Output** shape with the step text in quotes. The only real input shapes are the ones that read `email`, `password`, `qty`, `cash`, `paid`, and `approve`.

### Part 1 — Login

| # | Shape | Type exactly | Place it |
|---|---|---|---|
| 1 | Output | `"Login page"` | main flow |
| 2 | Assign | `tries = 0` | main flow |
| 3 | Assign | `role = "guest"` | main flow |
| 4 | Assign | `approved = False` | main flow |
| 5 | Assign | `stock = 10` | main flow |
| 6 | Do | `role = "guest" and tries < 3` | main flow |
| 7 | Assign | `tries = tries + 1` | Do #6 |
| 8 | Output | `"Email:"` | Do #6 |
| 9 | Input | `email` | Do #6 |
| 10 | Output | `"Password:"` | Do #6 |
| 11 | Input | `password` | Do #6 |
| 12 | Output | `"Checking login"` | Do #6 |
| 13 | If | `email = "student@holycrossianscrave.test" and password = "Student123!"` | Do #6 |
| 14 | Assign | `role = "student"` | If #13 true |
| 15 | If | `email = "siomai@holycrossianscrave.test" and password = "Siomai123!"` | Do #6 |
| 16 | Assign | `role = "vendor"` | If #15 true |
| 17 | Assign | `approved = True` | If #15 true |
| 18 | If | `email = "newvendor@holycrossianscrave.test" and password = "New123!"` | Do #6 |
| 19 | Assign | `role = "vendor"` | If #18 true |
| 20 | Assign | `approved = False` | If #18 true |
| 21 | If | `email = "admin@holycrossianscrave.test" and password = "Admin123!"` | Do #6 |
| 22 | Assign | `role = "admin"` | If #21 true |
| 23 | If | `role = "guest"` | Do #6 |
| 24 | Output | `"Wrong email or password"` | If #23 true |
| 25 | If | `role = "guest"` | main flow |
| 26 | Output | `"Too many attempts"` | If #25 true |
| | **ELSE** | *(click the arrow on the false / right branch)* | If #25 false |
| 27 | Output | `"Load role"` | If #25 false |

### Part 2 — Student

| # | Shape | Type exactly | Place it |
|---|---|---|---|
| 28 | If | `role = "student"` | If #25 false |
| 29 | Output | `"Browse stalls"` | If #28 true |
| 30 | Output | `"Search / sort"` | If #28 true |
| 31 | Assign | `cartOK = False` | If #28 true |
| 32 | Do | `cartOK = False` | If #28 true |
| 33 | Output | `"Qty:"` | Do #32 |
| 34 | Input | `qty` | Do #32 |
| 35 | If | `qty >= 1 and qty <= stock` | Do #32 |
| 36 | Assign | `cartOK = True` | If #35 true |
| | **ELSE** | *(click the arrow on the false / right branch)* | If #35 false |
| 37 | Output | `"Stock: " & stock & " item(s)"` | If #35 false |
| 38 | Output | `"Create order"` | If #28 true |
| 39 | Assign | `stock = stock - qty` | If #28 true |
| 40 | Assign | `total = qty * 25` | If #28 true |
| 41 | Output | `"Receipt: " & qty & " x Siomai = P" & total` | If #28 true |

### Part 3 — Vendor

| # | Shape | Type exactly | Place it |
|---|---|---|---|
| 42 | If | `role = "vendor"` | If #25 false |
| 43 | If | `approved = True` | If #42 true |
| 44 | Output | `"Vendor home"` | If #43 true |
| 45 | Output | `"Manage stall"` | If #43 true |
| 46 | Output | `"Orders / cash"` | If #43 true |
| 47 | Output | `"Cash:"` | If #43 true |
| 48 | Input | `cash` | If #43 true |
| 49 | Output | `"Paid:"` | If #43 true |
| 50 | Input | `paid` | If #43 true |
| 51 | Output | `"Sales: P" & cash & " from " & paid & " order(s)"` | If #43 true |
| | **ELSE** | *(click the arrow on the false / right branch)* | If #43 false |
| 52 | Output | `"Wait approval"` | If #43 false |

### Part 4 — Administrator

| # | Shape | Type exactly | Place it |
|---|---|---|---|
| 53 | If | `role = "admin"` | If #25 false |
| 54 | Output | `"Admin home"` | If #53 true |
| 55 | Output | `"Applications"` | If #53 true |
| 56 | Output | `"Approve? True/False:"` | If #53 true |
| 57 | Input | `approve` | If #53 true |
| 58 | If | `approve = True` | If #53 true |
| 59 | Output | `"Create stall"` | If #58 true |
| | **ELSE** | *(click the arrow on the false / right branch)* | If #58 false |
| 60 | Output | `"Reject"` | If #58 false |
| 61 | Output | `"Users / stalls"` | If #53 true |

### Part 5 — Finish

| # | Shape | Type exactly | Place it |
|---|---|---|---|
| 62 | Output | `"Log out"` | If #25 false |

---

## Step 3 — Run it

Press **Run** (F5). The console opens and the chart starts asking for input. Use the four test accounts:

| Log in as | Email | Password | Answer the next prompts with |
|---|---|---|---|
| Student | `student@holycrossianscrave.test` | `Student123!` | quantity `2` |
| Approved vendor | `siomai@holycrossianscrave.test` | `Siomai123!` | cash `150`, orders `2` |
| Pending vendor | `newvendor@holycrossianscrave.test` | `New123!` | — |
| Administrator | `admin@holycrossianscrave.test` | `Admin123!` | `True` or `False` |

### What you should see

**Student** (`student@…` / `Student123!`, quantity `2`):

```text
Login page
Email:
Password:
Checking login
Load role
Browse stalls
Search / sort
Qty:
Create order
Receipt: 2 x Siomai = P50
Log out
```

**Approved vendor** (cash `150`, orders `2`):

```text
Login page
Email:
Password:
Checking login
Load role
Vendor home
Manage stall
Orders / cash
Cash:
Paid:
Sales: P150 from 2 order(s)
Log out
```

**Pending vendor**: `Login page → … → Load role → Wait approval → Log out`

**Administrator** (`True`): `Load role → Admin home → Applications → Approve? True/False: → Create stall → Users / stalls → Log out`

**Wrong password**: the Do loop repeats `Email: / Password: / Checking login / Wrong email or password` up to three times, then prints `Too many attempts`.

---

## If something looks wrong

| Symptom | Cause | Fix |
|---|---|---|
| A shape shows `Di...` or `credentialsV...` | Flowgorithm shortens long labels to fit the box; the full text is still inside | Double-click the shape to see it. This build sheet uses short labels on purpose |
| `Expected 'Then'` or the If dialog rejects the text | The condition has a bare word instead of a quoted string | Write `role = "guest"`, not `role = guest` |
| `Variable 'role' is not declared` | The Declare shapes are missing or misspelled | Add all 12 from Step 1; names are case-sensitive |
| The Do loop never stops | The condition is reversed | `Do` repeats **while true**. Use `role = "guest" and tries < 3`; it exits when login succeeds or after 3 tries |
| The program jumps straight to `Log out` | The role Ifs are nested inside each other instead of one after another | All three role Ifs (`student`, `vendor`, `admin`) sit one below the other on the main line, inside the outer `role = "guest"` Else |
| String output shows `"Login page"` with quotes | You typed extra quotes inside the dialog | Type `"Login page"` once — the dialog itself does not add quotes |

---

## How this relates to `system-flowchart.png`

The picture uses one **Role?** diamond with three exits and one column per role. Flowgorithm only draws True/False diamonds and always lays shapes out in a single column, so the runnable version uses:

- four flat `If` shapes for the four test accounts (instead of one long condition),
- three flat `If` shapes for the roles (each false for the other two roles, so the result is the same as one three-way diamond),
- `Do … Loop` shapes where the picture draws a return arrow.

Same steps, same decisions, same order — just drawn the way Flowgorithm is able to draw it.
