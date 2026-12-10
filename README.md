# Sadra Ako — back office (`sadra-ako-admin`)

Staff panel for Sadra Ako: a Django + HTMX **backend-for-frontend** with **no business database**. Every read and
write goes to the core's internal API (`/api/internal/v1/`, repo `sadra-ako`), which owns the data and
enforces permissions, record scopes and escalation rules. Staff tokens live only in the server-side session (Redis).

## New machine: clone and run

Start the core first (`sadra-ako` → `python3 scripts/dev_setup.py`, which also restores the shared dev
data), then here: `python3 scripts/dev_setup.py`. It copies `.env.dev` (shared **development** settings — private
repository) to `.env` when missing and starts the panel on http://localhost:8101. `.env` stays untracked.

## Run it

```bash
cd ../sadra-ako && make up          # core stack first: PostgreSQL, Redis, core web on :8100
cd ../sadra-ako-admin
cp .env.example .env                        # set DJANGO_SECRET_KEY
make up                                     # admin on http://127.0.0.1:8101 (+ CSS watcher)
```

First staff account (one-off, audited, refused once a Super Admin exists) — run in the core:
`docker compose exec web python manage.py create_super_admin --phone 09… --name "…"`.

## What is here

- Login / logout (phone + password; throttled and audited by the core), dashboard, "my access".
- Access control: staff directory (cards/table, filters), staff profile (overview, roles, permissions, effective
  access, activity, audit; disable/enable, reset sessions, add/remove roles), roles (system/custom, create, copy,
  rename, grant editor with change preview, enable/disable, delete), permission matrix (single role + compare).
- Catalog: models and variants list, create/edit a device with every field the public page shows (brand, category,
  technology, applications, benefits, certifications, media upload, FAQs), variants (specs, inspection, stock),
  publish/unpublish, prices in toman (only with `catalog.pricing.update`).
- Catalog list as cards with content checklist, filters (category, time, price) and sorting; media manager,
  FAQ order, brand/category editors, variant form grouped by where fields show on the site, SKU generator.
  Delete an unpublished model nobody refers to (and an empty brand) — audited.
- Customer devices (`/devices`): register (customer lookup/creation), service history, verify, transfer, retire,
  printable QR sticker.
- Showroom (`/showroom`): today by sales rep + KPIs, visits needing an outcome (quick «نیامد»), week calendar
  (close/reopen a day), visit page (attended / no-show + outcome, move, cancel), paged search, slot generator
  with preview, waitlist offers, sales reps.
- CRM (`/crm`): pipeline board with KPIs and one-click next stage, lead page (stage stepper, call/note
  composer, timeline, follow-ups, owner, customer link), «پیگیری‌های من»; customers (`/customers`) + 360 view.
- Every date field is a Jalali calendar (`static/js/jdate-picker.js`, same file as the core's
  `static/js/components/jdate-picker.js`); forms still post ISO dates to the core.
- Inventory (`/inventory`): overview (KPIs, low stock, recent movements, customer print requests), parts (cards
  with stock per warehouse, filters), part editor (details, price, images, compatibility, specs, «پیشنهاد ویژه»,
  stock per warehouse with bin / reorder level, movement drawers with a balance preview, کاردکس, archive /
  delete), stock matrix, ledger with CSV, 3D-print board (quote, print, finish into stock), warehouses and
  categories. Customer reviews (`/reviews`, tabs «قطعات» / «تعمیرات»): moderation queue, publish / reject / reply.
- Repairs (`/repairs`, core proposal 008): overview (KPIs, «نیازمند اقدام», technician load), Kanban board by
  status with SLA countdown and filters, list with CSV, staff intake for walk-in / phone customers, and the
  ticket page (allowed next steps, assignment and onsite visit, intake checklist, triage override, quote
  builder with stock parts and live total, phone approval, work log and tests, parts used / returned from
  stock, private photos via signed links, timeline with customer messages and internal notes, delivery).
  Technicians see only their own tickets.
- Orders (`/orders`, core proposal 007): overview with work queues (to prepare, waiting for print / import,
  balance due, shipped) and money KPIs for finance, list with CSV, the order page (readiness per line from stock
  reservations, prepare, «کالا رسید؛ رزرو کن», ship drawer with tracking code, showroom pickup with code, deliver,
  cancel → refund, notes, payments), returns (approve / reject / receive into a warehouse), payments and refunds
  (finance records the bank transfer), abandoned carts → CRM lead. Warehouse staff never see amounts.
  Pricing (`/inventory/pricing`: tiers, store quantity ladder, effective-discount matrix), coupons
  (`/marketing/coupons`) and the customer's price tier on `/customers/<id>`.
- **«باشگاه مشتریان»** (core proposal 010, `marketing.club.view / manage / adjust`): `/club` overview (members per
  tier, points earned / spent, outstanding points and their estimated value, most-liked parts and devices, top
  referrers), `/club/members` (+ member page with ledger, codes, referrals, likes and a correction drawer),
  `/club/rewards`, `/club/tiers`. The customer page shows a club card; orders and repair tickets show the tier.
- **«دوره‌ها و آموزش»** (core proposal 015, `training.*`): overview (active students, waitlist, completion,
  revenue, cohorts in the next 30 days, alerts), courses (details, prices per format, payment plans, pass rules,
  syllabus with sections / lessons / free preview video and reorder, private handouts, FAQ, quiz bank), cohorts
  (class days from a weekly pattern, attendance sheet per class day, exam scores, close grades, certificates,
  free seats, waitlist offers, cancel / transfer with refund), enrollments, SpotPlayer licenses, certificates,
  instructors, graduate reviews. The «مدرس» role sees only «کلاس‌ها» for the cohorts they teach (phones masked).
  The customer page shows a courses card; «دریافت‌ها» records a clinic's course transfer by its SA-A- code.
- Dev only: the login page lists the test accounts; clicking a card fills phone + password and signs in.
- Other modules show «در حال آماده‌سازی» until their domain exists in the core.

Look and behaviour follow the prototype's `/admin` (visual reference `/home/farhad/projects/sadra`):
same design system (`frontend/src/css/`, compiled to `static/dist/admin.css`), same markup, HTMX instead of a
client-side router. Node is build-time only.

## Commands

```bash
uv run pytest            # BFF tests against a fake core (httpx MockTransport) + Redis
# end-to-end browser tests (both sites) live in the core: uv run pytest -m e2e tests/e2e
make lint
npm run build            # admin.css + htmx
```
