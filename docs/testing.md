# HolyCrossiansCrave — Testing Evidence

## How to run

```bash
.venv/bin/python -m unittest discover -s tests -v
```

The suite uses Flask’s test client with a fresh temporary SQLite database for every integration test. Each test receives the seeded catalog, the admin account, five pre-approved vendor accounts, and one open sales period per stall. Tests create any student accounts they need.

Result at time of writing:

```text
Ran 28 tests in ~16s

OK
```

---

## Test matrix

Key: **N** = normal case, **B** = boundary case, **I** = invalid/unauthorized case.

### Authentication, registration, and approval

| ID | Type | Scenario | Expected result | Automated test |
|---|---|---|---|---|
| AUTH-01 | N | Log in as each of the five seeded vendors | Vendor dashboard shows **Money collected** | `test_seeded_vendor_accounts_can_log_in` |
| AUTH-02 | N | Login as a student, vendor, and admin | Correct dashboard for each role | `test_login_and_role_dashboards` |
| AUTH-03 | I | Wrong password | “Incorrect email or password” message; no login | `test_invalid_login_is_rejected` |
| AUTH-04 | N | Register a new student | Account approved immediately; student logged in | `test_registration_and_duplicate_email` |
| AUTH-05 | I | Register duplicate email | Friendly “already exists” error | `test_registration_and_duplicate_email` |
| AUTH-06 | B | Vendor registration with blank description | Validation error; no account created | `test_vendor_registration_requires_stall_name_and_description` |
| AUTH-07 | B | Vendor registration with a 201-character description | Validation error; no account created | `test_vendor_registration_requires_stall_name_and_description` |
| AUTH-08 | N | Register a vendor application with a description | Status pending; vendor sees **Waiting for admin approval**; description stored | `test_vendor_registration_requires_admin_approval` |
| AUTH-09 | I | Pending vendor opens vendor workspace | Redirected to the waiting page | `test_vendor_registration_requires_admin_approval` |
| AUTH-10 | N | Admin approves an applicant | Stall created with the requested description; vendor linked | `test_vendor_registration_requires_admin_approval` |
| AUTH-11 | I | Student opens admin/vendor page | HTTP 403 | `test_role_access_is_enforced` |
| AUTH-12 | I | Vendor opens admin/student page | HTTP 403 | `test_role_access_is_enforced` |
| AUTH-13 | I | Vendor opens another stall’s order | HTTP 404 | `test_vendor_cannot_view_another_stalls_order` |

### Catalog, search, and cart

| ID | Type | Scenario | Expected result | Automated test |
|---|---|---|---|---|
| CAT-01 | N | Open Siomai Stall | Stall info and seeded products shown; no category tabs | `test_stall_catalog_and_exact_search` |
| CAT-02 | N | Exact-name search | One match; page indicates exact-name mode | `test_stall_catalog_and_exact_search` |
| CAT-03 | I | Exact-name search for a missing product | Empty state shown | `test_stall_catalog_and_exact_search` |
| CART-01 | N | Add, update, undo, and remove cart items | Quantities and undo history stay consistent | `test_cart_add_update_remove_and_undo` |
| CART-02 | I | Add product from a different stall | One-stall warning; original cart unchanged | `test_one_stall_per_checkout` |
| CART-03 | I | Quantity above stock | “Only N remain in stock”; no cart created | `test_cart_rejects_quantity_above_stock` |

### Checkout, receipt, and inventory

| ID | Type | Scenario | Expected result | Automated test |
|---|---|---|---|---|
| CHK-01 | I | Checkout empty cart | Redirect with “cart is empty” | `test_empty_cart_cannot_checkout` |
| CHK-02 | N | Successful checkout | Order, number, total, items, and receipt generated | `test_complete_order_workflow` |
| CHK-03 | N | Stock deduction | Stock decreases exactly by purchased quantity | `test_complete_order_workflow` |
| CHK-04 | I | Stock changes after cart is built | Checkout raises stock error; no order created | `test_checkout_revalidates_stock` |
| CHK-05 | N | Student cancels pending order | Status CANCELLED; stock restored exactly | `test_student_cancel_restores_stock` |
| CHK-06 | N | Receipt access by owner | Receipt includes the order number | `test_order_receipt_and_authorization` |
| CHK-07 | I | Another student opens the order | HTTP 404 | `test_order_receipt_and_authorization` |

### Vendor workflow and sales periods

| ID | Type | Scenario | Expected result | Automated test |
|---|---|---|---|---|
| VEN-01 | N | New order appears for correct stall | Order shown in vendor orders | `test_complete_order_workflow` |
| VEN-02 | I | Complete while unpaid | Blocked with “Confirm cash payment” error | `test_complete_order_workflow` |
| VEN-03 | N | PENDING → PREPARING → READY | Status changes and student notifications created | `test_complete_order_workflow` |
| VEN-04 | N | Confirm cash payment at READY | Payment status becomes PAID | `test_complete_order_workflow` |
| VEN-05 | N | READY + PAID → COMPLETED | Order completed; student notification | `test_complete_order_workflow` |
| VEN-06 | N | Paid order total | Vendor dashboard shows current-period **Money collected** | `test_complete_order_workflow` |
| VEN-07 | N | Add/edit/delete own product | Product belongs to the vendor’s stall; no category required | `test_vendor_manages_own_products` |
| VEN-08 | I | Negative price and stock | Validation errors; no product created | `test_vendor_rejects_negative_product_values` |
| VEN-09 | I | Vendor edits another stall’s stock | HTTP 404; stock unchanged | `test_vendor_stock_update_is_scoped_to_own_stall` |
| SALES-01 | N | First paid order | Product name, number of sales, quantity, and total appear in the open period | `test_sales_tracking_accumulates_and_new_record_saves_history` |
| SALES-02 | N | Second paid order on the same period | Totals accumulate; no automatic reset | `test_sales_tracking_accumulates_and_new_record_saves_history` |
| SALES-03 | B | Change the period start date to a previous day | Period stays open with the same totals | `test_sales_tracking_accumulates_and_new_record_saves_history` |
| SALES-04 | N | Click **New Record** | Open period closes; history keeps totals; new period starts at zero | `test_sales_tracking_accumulates_and_new_record_saves_history` |
| SALES-05 | N | Pay after starting a new record | Sale lands only in the new open period; dashboard matches | `test_sales_tracking_accumulates_and_new_record_saves_history` |

### Administrator

| ID | Type | Scenario | Expected result | Automated test |
|---|---|---|---|---|
| ADM-01 | N | Open Applicants | Pending applicants only; no stall directory; seeded vendor emails absent | `test_admin_applicants_stalls_and_read_only_detail` |
| ADM-02 | N | Open Stalls | Separate stall directory with vendors and product counts | `test_admin_applicants_stalls_and_read_only_detail` |
| ADM-03 | N | Open stall detail | Read-only products and vendor contact shown; no **Email vendor** link | `test_admin_applicants_stalls_and_read_only_detail` |
| ADM-04 | I | Admin attempts old stall edit route | HTTP 404; stall editing is vendor-only | `test_admin_applicants_stalls_and_read_only_detail` |
| ADM-05 | I | Old Categories/Products admin pages | HTTP 404; sections removed | `test_admin_applicants_stalls_and_read_only_detail` |
| ADM-06 | N | Admin dashboard | No cash-collected card | `test_admin_applicants_stalls_and_read_only_detail` |
| ADM-07 | N | Users page | **All users / Student users / Vendor users** filters; no **Add user** | `test_admin_users_filters_and_no_add_user` |
| ADM-08 | I | Old add-user route | HTTP 404 | `test_admin_users_filters_and_no_add_user` |
| ADM-09 | N | Admin messages a vendor | Message stored and visible to the vendor | `test_admin_can_message_vendor_and_delete_unused_stall` |
| ADM-10 | N | Delete an unused stall | Stall and its products removed | `test_admin_can_message_vendor_and_delete_unused_stall` |
| ADM-11 | I | Delete a stall with order history | Blocked; stall kept for receipts | `test_admin_cannot_delete_stall_with_order_history` |
| ADM-12 | I | Categories table removed | `categories` table and `products.category_id` do not exist | `test_categories_table_is_gone` |

### Photos

| ID | Type | Scenario | Expected result | Automated test |
|---|---|---|---|---|
| PHO-01 | N | Vendor uploads own stall logo | File saved under `static/uploads/stalls` | `test_vendor_uploads_stall_logo_and_product_photo` |
| PHO-02 | N | Vendor creates a product with a photo | File saved under `static/uploads/products` | `test_vendor_uploads_stall_logo_and_product_photo` |
| PHO-03 | N | Vendor removes a product photo | Database cleared; old file deleted | `test_vendor_uploads_stall_logo_and_product_photo` |
| PHO-04 | I | Vendor uploads a photo for another stall’s product | HTTP 404; photo unchanged | `test_vendor_photo_upload_is_scoped_and_rejects_bad_types` |
| PHO-05 | I | Upload an SVG or unsupported file | Rejected with a friendly format message | `test_vendor_photo_upload_is_scoped_and_rejects_bad_types` |

---

## Browser verification checklist

The following screens should be checked in a real browser after a reset:

- [ ] Login page, desktop and responsive navigation
- [ ] Registration defaults to **Student**; stall name and description fields appear only for **Vendor**
- [ ] Vendor registration with a blank description is rejected; a 201-character description is rejected
- [ ] Vendor registration lands on **Waiting for admin approval**
- [ ] Admin navigation shows a numeric badge next to **Applicants**
- [ ] Admin → Applicants shows applicants only, with the requested description and Approve/Reject buttons
- [ ] Admin → Stalls shows the separate stall directory and read-only stall pages
- [ ] Admin → Users shows **All users**, **Student users**, and **Vendor users** filters; no **Add user**
- [ ] Approved vendor can open **My stall**, upload a logo, and save
- [ ] Vendor can add a product and upload a photo without choosing a category
- [ ] Student homepage shows stall logos and food photos; stall pages have no category tabs
- [ ] Vendor dashboard shows **Money collected** for the current period
- [ ] Vendor **Sales tracking** shows the open period, product breakdown, and **New Record**
- [ ] **New Record** moves totals to **Sales History** and resets the current period to zero
- [ ] Sales history entries expand to show product names, number of sales, quantity, and totals
- [ ] Admin stall page is read-only and includes the message form; no **Email vendor** link
- [ ] Admin dashboard has no **Cash collected** card
- [ ] Pending vendor cannot open products, orders, sales, or stall tools
- [ ] Navigation menu collapses on narrow viewports

## Reproducing the full demo transaction

1. Reset data: `.venv/bin/python -m flask --app app init-db`.
2. Log in as `siomai@holycrossianscrave.test` / `Siomai123!` and open **Sales tracking**. The current period starts at ₱0.00.
3. Register a student account, open Siomai Stall, add a product, and check out.
4. Log in as the Siomai vendor → open the order → Accept & start preparing → Mark ready.
5. Confirm cash payment → Complete order.
6. Open **Sales tracking**: the product breakdown and totals include the paid order.
7. Click **New Record**: the current period resets to zero and the closed record appears under **Sales History**.
8. Check **Money collected** on the vendor dashboard; it reflects the new open period.
9. Log in as the admin → review **Applicants** (badge), **Stalls**, **Users** filters, and send the vendor a message from the stall page.
