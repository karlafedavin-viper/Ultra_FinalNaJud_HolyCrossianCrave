# HolyCrossiansCrave — Presentation Outline

A 15-minute team presentation aligned with the DSA final-project rubric. Adjust slide count to the allotted time; the order below follows the rubric's flow: problem → solution → design → data structures and algorithms → demonstration → testing → limitations → conclusion.

---

## Before the presentation

- [ ] Run the app on the presentation laptop: `.venv/bin/python -m flask --app app run --port 5055`.
- [ ] Reset to clean demo data if needed: `.venv/bin/python -m flask --app app init-db`.
- [ ] Prepare two browsers: one logged in as admin, one logged in as a student.
- [ ] Register one fresh vendor account so the approval step can be demonstrated live.
- [ ] Keep `docs/architecture.md`, `docs/testing.md`, and `docs/project-report.md` open for questions.
- [ ] Confirm every member knows which slides and which demo steps they own.

---

## Slide plan

### Slide 1 — Title (30 seconds)
- Project title, course, section, institution, team names.
- One-line pitch: “Order ahead, skip the line.”
- **Speaker:** Team lead.

### Slide 2 — Problem (1 minute)
- Long physical lines during short breaks.
- Sold-out items discovered only at the counter.
- Vendors keep manual, error-prone sales records.
- Admins lack a single view of stalls, applications, and orders.
- **Speaker:** Member handling the problem statement.

### Slide 3 — Objectives and scope (1 minute)
- Four objectives: student ordering, vendor management, admin oversight, secure role access.
- In scope: catalog, search, sort, cart, checkout, order workflow, sales periods, approvals.
- Out of scope: online payments, delivery, native app.
- **Speaker:** Same member as Slide 2.

### Slide 4 — Solution overview and architecture (1.5 minutes)
- Flask + SQLite, no external services.
- Four blueprints: `auth`, `student`, `vendor`, `admin`, with shared `services` for business logic.
- Role-based flow diagram (refer to `docs/architecture.md`, Section 7).
- **Speaker:** Backend lead.

### Slide 5 — Live demonstration, part 1: student (2.5 minutes)
- Register/log in, browse stalls, search “siomai”, sort by price.
- Add items, change quantity, undo, check out.
- Show the order in **Orders** and the notification.
- **Speaker:** Member driving the student demo; narrator points out features.

### Slide 6 — Live demonstration, part 2: vendor and sales (2.5 minutes)
- Log in as the stall vendor; show the pending order at the top of the queue.
- Move it to **PREPARING**, then **READY**; confirm cash and complete.
- Open **Sales tracking**; show money collected, items sold, product breakdown.
- Click **New Record**; show the closed record in **Sales history**.
- **Speaker:** Vendor demo driver.

### Slide 7 — Live demonstration, part 3: admin (2 minutes)
- Show the applicant badge; approve the fresh vendor application.
- Show **Stalls**, **Users** filters, and a vendor message.
- Show an order in the monitoring view.
- **Speaker:** Admin demo driver.

### Slide 8 — Database design (1 minute)
- Nine tables and their relationships.
- Key rules: snapshots in `order_items`, `RESTRICT` on stalls with orders, one open sales period per stall.
- Show the ERD from `docs/architecture.md`, Section 1.
- **Speaker:** Database owner.

### Slide 9 — Data structures (1.5 minutes)
- **Dictionary** — session cart and checkout lookup maps.
- **List** — catalog rows, cart lines, order items.
- **Stack** — bounded 25-step cart undo (`push_undo`, `pop`).
- **Set** — allowed status transitions and image types.
- State the cost of each operation and why the structure fits.
- **Speaker:** Algorithms owner.

### Slide 10 — Algorithms and complexity (2 minutes)
- **Linear search** for menu filtering — O(n).
- **Comparison sort** for name/price — O(n log n).
- **Priority order queue** (pending first, then FIFO) — O(n log n) with indexes.
- **Order state machine** — O(1) transition check.
- Mention checkout transaction O(k) and sales aggregation O(m).
- **Speaker:** Algorithms owner.

### Slide 11 — Validation and security (1 minute)
- Required fields, length limits, stock checks, ownership and role checks.
- Hashed passwords with Werkzeug; HTTP-only `SameSite=Lax` sessions.
- Vendor approval gate; 403/404 handling.
- **Speaker:** Backend lead or QA.

### Slide 12 — Testing evidence (1 minute)
- 28 automated tests, all passing.
- Normal, boundary, and invalid cases from `docs/testing.md`.
- Examples: duplicate e-mail, 201-character vendor description, stock limit, wrong password, cross-stall access, payment-before-completion.
- Browser checks at desktop/tablet/mobile widths.
- **Speaker:** QA member.

### Slide 13 — Limitations and future improvements (1 minute)
- Cash only; one stall per checkout; SQLite; in-app notifications only; manual sales periods; simple search; no pagination.
- Future: online payments, pagination and global search, e-mail/SMS, date-range reports, PostgreSQL.
- **Speaker:** Any member; keep it brief and confident.

### Slide 14 — Conclusion (30 seconds)
- Restate the problem and the delivered solution.
- Emphasize the data structures, algorithms, CRUD, validation, and role-based security.
- **Speaker:** Team lead.

### Slide 15 — Contribution summary and Q&A (1 minute)
- One row per member: role, work completed, percentage.
- Invite questions; each member answers in their area.
- **Speaker:** Team lead, then all members.

---

## Rubric mapping

| Rubric criterion | Where it is addressed |
|---|---|
| **Teamwork (25)** | Every member presents; clear ownership in Slides 2–15; contribution table on Slide 15 |
| **Contribution (10)** | Objectives and scope on Slide 3; every stated requirement demonstrated and traced in Appendix A of the report |
| **Subject Knowledge (15)** | Slides 8–10: database design, data structures, algorithms, and complexity |
| **Supporting Material (15)** | ERD and diagrams from `docs/architecture.md`; test matrix from `docs/testing.md`; citations on the final slide or report |
| **Composition (10)** | Consistent slide template, one idea per slide, screenshots and diagrams instead of text walls |
| **Speaking Skills and Participation (10)** | Balanced speaking plan; rehearsed transitions; each member handles at least one demo segment |
| **Coherence and Organization (15)** | Fixed flow: problem → objectives → solution → demo → design → structures/algorithms → testing → limitations → conclusion |

---

## Speaking and participation plan

| Member | Slides | Demo responsibility |
|---|---|---|
| _[Member 1]_ | 1, 4, 14, 15 | Start the demo, answer architecture questions |
| _[Member 2]_ | 2, 3 | Answer problem/scope questions |
| _[Member 3]_ | 5, 9, 10 | Student demo and data-structure/algorithm explanations |
| _[Member 4]_ | 6, 7 | Vendor and admin demo |
| _[Member 5]_ | 8, 11, 12, 13 | Database, validation/security, testing, limitations |

> Merge or split rows so every member speaks for a roughly equal time. The rubric rewards balanced participation, not one dominant speaker.

---

## Likely technical questions and short answers

- **Why SQLite?** It is file-based, requires no server, supports transactions and foreign keys, and is sufficient for one campus. PostgreSQL is the upgrade path for heavier concurrency.
- **Why a dictionary for the cart?** Product ID is the natural key, so updates and lookups are O(1) average instead of scanning a list.
- **Why a stack for undo?** Undo is last-in-first-out; the most recent snapshot must be restored first.
- **Why not a heap for the vendor queue?** The queue lives in the database; SQL ordering keeps it consistent across sessions and avoids synchronizing an in-memory heap.
- **Where is the sorting algorithm?** `student.stall_detail` uses Python's Timsort through `sorted()` with key functions.
- **How is stock protected?** Checkout and cancellation run inside transactions, and stock updates use a guarded `WHERE stock >= ?` condition.
- **How are passwords stored?** As Werkzeug hashes; plain-text passwords are never persisted.
- **What happens if a vendor is not approved?** They are redirected to a waiting page and cannot reach stall management routes.

---

## Demo fallbacks

- If the live server fails, show the saved screenshots and the test output (`28 tests, OK`).
- If the network is unavailable, the app still runs locally because there are no CDNs or external services.
- Keep a pre-seeded database copy ready to restore before the demo.
