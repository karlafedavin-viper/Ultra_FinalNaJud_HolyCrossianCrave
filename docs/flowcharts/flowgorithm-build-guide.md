# The flowchart and the Flowgorithm files

HolyCrossiansCrave: login → role routing → student / vendor / administrator → logout.

| File | What it is | Use it for |
|---|---|---|
| [`system-flowchart.png`](system-flowchart.png) · [`.svg`](system-flowchart.svg) · [`.pdf`](system-flowchart.pdf) | The full three-lane diagram | **Submit this picture** in the paper and slides |
| [`build-sheet.png`](build-sheet.png) · [`.pdf`](build-sheet.pdf) · [`.txt`](build-sheet.txt) | One numbered row per shape, with short labels | **Copy from this** when drawing by hand |
| [`flowgorithm-step-by-step.md`](flowgorithm-step-by-step.md) | Click-by-click manual built from the same rows | Follow this while building |
| [`holycrossianscrave-clean.fprg`](holycrossianscrave-clean.fprg) | The short-label chart, ready to run | **Open this** in Flowgorithm if you don't want to draw |
| [`holycrossianscrave-simulation.fprg`](holycrossianscrave-simulation.fprg) | The same logic with the diagram's full-length labels | Run or inspect the detailed wording |
| [`holycrossianscrave-algorithm-demo.fprg`](holycrossianscrave-algorithm-demo.fprg) | Extra demo: bubble sort, linear search, order queue | Only if the panel asks to see the algorithms |

The `.fprg` files are for **Flowgorithm 3.0 or newer**. Open the app first, then **File → Open** — don't double-click a `.fprg` in Finder, macOS has no app registered for it.

---

## 1. Run it without drawing anything

1. Open Flowgorithm on any Windows machine (lab PC, classmate's laptop, Windows VM).
2. **File → Open → `holycrossianscrave-clean.fprg`** → **Run** (F5).

| Role | Email | Password | Prompts |
|---|---|---|---|
| Student | `student@holycrossianscrave.test` | `Student123!` | quantity `2` |
| Approved vendor | `siomai@holycrossianscrave.test` | `Siomai123!` | cash `150`, orders `2` |
| Pending vendor | `newvendor@holycrossianscrave.test` | `New123!` | — |
| Administrator | `admin@holycrossianscrave.test` | `Admin123!` | `True` or `False` |

Three failed logins end the program with `Too many attempts` so a live demo cannot hang.

---

## 2. Build it by hand

1. Add the **12 Declare shapes** listed at the top of the build sheet.
2. Follow `build-sheet.png` from row 1 to row 62. One row = one shape.
   - Rows indented under an `If` go on its **true (down)** branch.
   - After an **ELSE** row, click the arrow on the **false (right)** branch and continue there.
   - Rows inside a `Do` go under the Do shape; the loop repeats while its condition is true.
3. Press **Run** and test the four logins above.

The step-by-step manual has the exact text for every dialog, plus a troubleshooting table. Label text in the sheet is short on purpose: Flowgorithm shortens long labels to `Di...` inside the shape, even though the full text is still stored.

---

## 3. Why the Flowgorithm chart is not pixel-identical to the PNG

Flowgorithm draws and runs console programs. Three limits are unavoidable:

| Diagram | In Flowgorithm | Why |
|---|---|---|
| One column per role | Three flat `If` shapes, one after another | Flowgorithm lays every shape out in a single vertical column |
| White process rectangle | Output parallelogram carrying the same step text | There is no free-text process shape; an `Assign` would show `variable ← value` instead of the sentence |
| Return arrow "No → retry" | `Do … Loop` around the input | Flowgorithm has no goto; the loop is the same idea |

Database reads and writes are simulated with shapes and variables, because Flowgorithm cannot open SQLite. The Flask app remains the real implementation.

The diagram's three-way **Role?** diamond is built as three `If` diamonds in a row: each is false for the other two roles, so the outcome is identical, and no branch has to be dragged across the page.

---

## 4. Shape key

| Shape in the diagram | Flowgorithm shape | Used for |
|---|---|---|
| Rounded green oval | **Start / End** (added automatically) | Begin and end of the program |
| Blue parallelogram | **Input** or **Output** | Read a value, or display a message |
| White rounded rectangle | **Output** with the step text (or **Comment**) | Database reads, writes, and other processing |
| Yellow diamond | **If** | Decisions with a True/False branch |
| Return arrow | `Do … Loop` | Retry and invalid-cart loops |

---

## 5. Text-only version for the appendix

```text
START
  Display login page
  INPUT email, password
  Hash-check credentials against users table
  IF credentials valid?
     No  -> display "Incorrect email or password" -> retry input
     Yes -> load user role and approval status
  IF role = student
       browse stalls and menus
       search and sort products
       INPUT products and quantities
       IF cart and stock valid?
          No  -> show error -> back to product selection
          Yes -> create order and deduct stock (one transaction)
                 show receipt and order status
  ELSE IF role = vendor
       IF vendor approved?
          No  -> waiting-for-approval page
          Yes -> vendor dashboard
                 manage stall, products, and stock
                 process orders and confirm cash payment
                 update the open sales period
  ELSE
       admin dashboard
       review vendor applications
       IF approve applicant?
          No  -> reject application
          Yes -> create or link the stall
                 manage users, stalls, and orders
  Log out and end session
END
```

---

## 6. Submission checklist

- [ ] Put `system-flowchart.png` in the paper as **Figure 1 — System Flowchart**.
- [ ] Caption note: database reads/writes are drawn as process boxes because Flowgorithm has no database symbol.
- [ ] Keep `system-flowchart.svg` for A3 printing or slides.
- [ ] Submit `holycrossianscrave-clean.fprg` with the source code so the panel can open and run it.
- [ ] Run the student path once before the demo so the answers are fresh.
