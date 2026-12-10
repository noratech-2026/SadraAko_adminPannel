You are now extending the existing **Sadra Ako interactive product prototype** into a more realistic and production-oriented **internal administration platform with enterprise-grade access control**.

The current application has already been implemented.

You MUST work on top of the existing codebase.

Do NOT rebuild the application from scratch.

Do NOT replace the current architecture unless there is a strong technical reason.

Your task is to **audit the existing implementation first, understand it, and then extend it cleanly**.

The existing architecture uses:

* HTML5
* CSS3
* Vanilla JavaScript ES modules
* Node.js
* Express
* SQLite / better-sqlite3
* Multi-page application
* JSON APIs
* `/admin/:module`
* `services/permissions`
* authentication middleware
* role-aware admin routes
* modular services
* current Sadra Ako design system

The final architecture must remain compatible with the future migration to:

* Django
* PostgreSQL
* Django Groups / Permissions
* object-level authorization
* Celery
* HTMX

---

# 1. PRIMARY GOAL

Build a complete, professional **Sadra Ako Admin Platform** where different employees can log in and only access the modules and operations relevant to their job.

Examples:

* A technician must NOT see or access Finance.
* A finance employee must NOT be able to manage Products or Repairs.
* A sales employee should manage Catalog/Sales/CRM/Showroom but not Finance or system settings.
* A warehouse employee should manage Inventory and related Orders/Print Jobs but not Finance.
* A training manager should manage Courses and Training operations.
* Marketing should manage Content and Campaigns.
* Repair managers should manage Repairs.
* Super Admin should manage everything, including users, roles, permissions, and system settings.

The system must enforce access at:

1. Navigation level
2. Page level
3. Component/action level
4. API endpoint level
5. Record/object level

Hiding a menu item is NOT sufficient.

The server must be the final authority.

---

# 2. FIRST STEP — AUDIT THE EXISTING PROJECT

Before changing anything:

1. Inspect the full existing project structure.
2. Inspect all current Admin routes.
3. Inspect `services/permissions`.
4. Inspect authentication middleware.
5. Inspect current demo users.
6. Inspect current database schema.
7. Inspect all admin APIs.
8. Inspect current admin frontend modules.
9. Inspect current CSS/design tokens.
10. Inspect README and current architecture.

Do NOT duplicate existing functionality.

Reuse existing:

* components
* API utilities
* state handling
* formatting utilities
* design tokens
* icons
* brand assets
* fonts
* authentication
* database layer
* audit infrastructure

Extend them where necessary.

---

# 3. CORE AUTHORIZATION ARCHITECTURE

Implement a proper authorization architecture based on:

## RBAC + Scope-Based Access Control

The system must have:

```text
User
  ↓
Role(s)
  ↓
Permission(s)
  ↓
Scope
  ↓
Resource / Record
```

A user may have one or multiple roles.

A role contains a set of permissions.

A permission represents an operation.

A scope determines which records the employee can access.

---

# 4. PERMISSION STRUCTURE

Use granular permissions.

The format should conceptually be:

```text
module.resource.action
```

Examples:

```text
catalog.devices.view
catalog.devices.create
catalog.devices.update
catalog.devices.delete
catalog.devices.publish

catalog.pricing.view
catalog.pricing.update

repairs.tickets.view
repairs.tickets.create
repairs.tickets.update
repairs.tickets.assign
repairs.tickets.transition
repairs.quotes.create
repairs.quotes.approve
repairs.worklogs.create
repairs.attachments.manage

finance.invoices.view
finance.invoices.create
finance.invoices.update
finance.payments.view
finance.installments.manage
finance.moadian.submit
finance.export

users.view
users.create
users.update
users.disable

roles.view
roles.create
roles.update
roles.delete

permissions.view
permissions.manage

settings.view
settings.update
```

Create a centralized permission registry instead of scattering strings throughout the application.

Example conceptual structure:

```js
PERMISSIONS = {
  CATALOG_DEVICES_VIEW: "catalog.devices.view",
  CATALOG_DEVICES_CREATE: "catalog.devices.create",
  ...
}
```

---

# 5. PERMISSION CATEGORIES

Create permissions for all current Admin modules.

At minimum:

## Dashboard

```text
dashboard.view
```

## Catalog

```text
catalog.categories.view
catalog.categories.create
catalog.categories.update
catalog.categories.delete

catalog.brands.view
catalog.brands.create
catalog.brands.update
catalog.brands.delete

catalog.models.view
catalog.models.create
catalog.models.update
catalog.models.delete

catalog.variants.view
catalog.variants.create
catalog.variants.update
catalog.variants.delete

catalog.pricing.view
catalog.pricing.update

catalog.media.view
catalog.media.manage

catalog.publish
catalog.reindex
```

---

# 6. SHOWROOM

Permissions:

```text
showroom.view
showroom.slots.manage
showroom.appointments.view
showroom.appointments.update
showroom.waitlist.manage
```

---

# 7. CRM / SALES

```text
crm.leads.view
crm.leads.create
crm.leads.update
crm.leads.delete
crm.followups.manage
crm.customers.view

sales.pipeline.view
sales.pipeline.manage
sales.contracts.view
sales.contracts.create
sales.contracts.update
```

Sales employees should NOT automatically gain access to Finance.

---

# 8. REPAIRS

Create granular repair permissions:

```text
repairs.dashboard.view
repairs.tickets.view
repairs.tickets.create
repairs.tickets.update
repairs.tickets.assign
repairs.tickets.transition

repairs.triage.manage

repairs.quotes.view
repairs.quotes.create
repairs.quotes.update

repairs.worklogs.view
repairs.worklogs.create
repairs.worklogs.update

repairs.attachments.view
repairs.attachments.create

repairs.invoices.view

repairs.sla.view
repairs.sla.manage
```

---

# 9. OBJECT-LEVEL REPAIR ACCESS

This is extremely important.

A technician should NOT automatically see every repair ticket.

Implement scopes such as:

```text
all
team
assigned
own
organization
```

For example:

### Repair Manager

```text
repairs.tickets.view = all
repairs.tickets.update = all
repairs.tickets.assign = all
repairs.quotes.create = all
repairs.tickets.transition = all
```

### Technician

```text
repairs.tickets.view = assigned
repairs.tickets.update = assigned
repairs.tickets.transition = assigned
repairs.worklogs.create = assigned
repairs.attachments.create = assigned
```

If technician A is assigned ticket `REP-1004`, technician A can access it.

If technician A tries to directly request:

```text
/api/admin/repairs/REP-1008
```

where `REP-1008` belongs to technician B, the API must deny access.

Do NOT rely on frontend filtering.

The database query / service layer must enforce the scope.

---

# 10. INVENTORY / WAREHOUSE

Permissions:

```text
inventory.view
inventory.stock.update
inventory.stock.adjust
inventory.reorder.manage

inventory.print_jobs.view
inventory.print_jobs.manage

inventory.parts.view
inventory.parts.update

inventory.compatibility.view
inventory.compatibility.manage
```

Warehouse should also have relevant read/write access to operational Orders.

---

# 11. ORDERS / SHOP

```text
orders.view
orders.update
orders.fulfillment.manage
orders.shipment.manage
orders.returns.manage

parts.view
parts.manage

cart.orders.view
```

Warehouse should manage fulfillment-related actions but should NOT see sensitive financial information that is not required for fulfillment.

---

# 12. TRAINING / ACADEMY

```text
training.courses.view
training.courses.create
training.courses.update
training.courses.delete

training.sessions.manage
training.enrollments.manage
training.attendance.manage
training.exams.manage
training.certificates.manage
training.licenses.manage
```

---

# 13. CONTRACTS / SERVICES

```text
contracts.view
contracts.service_plans.manage
contracts.subscriptions.manage
contracts.installments.view
contracts.installments.manage
contracts.rentals.manage
contracts.tradeins.manage
```

Sales can access the sales-related contract workflow.

Finance gets financial-level visibility.

Do NOT automatically expose all financial information to Sales.

---

# 14. MARKETING / CONTENT

```text
content.blog.view
content.blog.create
content.blog.update
content.blog.delete
content.blog.publish

content.banners.manage

marketing.campaigns.view
marketing.campaigns.create
marketing.campaigns.update

marketing.coupons.manage
marketing.testimonials.manage
```

---

# 15. FINANCE

Finance should have a dedicated permission domain.

```text
finance.dashboard.view

finance.invoices.view
finance.invoices.create
finance.invoices.update

finance.payments.view
finance.payments.reconcile

finance.installments.view
finance.installments.manage

finance.checks.view
finance.checks.manage

finance.moadian.view
finance.moadian.submit

finance.accounting.export
finance.reports.view
```

The Finance role should NOT automatically receive:

* Catalog management
* Repair management
* Training management
* Marketing management
* System administration

Finance access must remain isolated.

---

# 16. USERS / STAFF MANAGEMENT

Create a complete internal employee management module.

Admin should be able to:

* View employees
* Create employee
* Edit employee
* Disable employee
* Reactivate employee
* Reset demo access
* Assign roles
* Remove roles
* View effective permissions
* View last login
* View account status
* View department
* View assigned scope

Employee fields may include:

```text
Employee ID
Full Name
Mobile
Email
Department
Job Title
Status
Roles
Created At
Last Login
```

Do not expose unnecessary sensitive information.

---

# 17. ROLES MANAGEMENT

Create:

```text
Admin → Access Control → Roles
```

Admin should be able to:

* View roles
* Create custom role
* Edit custom role
* Duplicate role
* Disable custom role
* Assign permissions
* Define scopes
* View users using the role

Built-in system roles should be protected from accidental deletion.

---

# 18. DEFAULT ROLES

Keep and formalize the existing roles:

### Super Admin

Full system access.

Includes:

* All operational modules
* User management
* Roles
* Permissions
* System settings
* Audit logs

---

### Admin

Operational administrator.

Access to:

* Dashboard
* Catalog
* Showroom
* CRM
* Repairs
* Inventory
* Orders
* Training
* Contracts
* Marketing
* Finance
* Audit

But define clearly whether system-level security settings are Super Admin-only.

---

### Sales

Access:

* Dashboard
* Catalog
* Products
* Showroom
* CRM
* Leads
* Sales workflow
* Contracts

No:

* Finance administration
* User management
* System settings
* Repair management
* Inventory administration

---

### Repair Manager

Access:

* Repairs
* Technicians
* Quotes
* Work logs
* SLA
* Repair reporting

Read-only:

* Inventory
* CRM

---

### Technician

Access:

* Assigned Repairs
* Assigned Tickets
* Work Logs
* Photos / Videos
* Parts Requests related to assigned repair

Scope:

```text
assigned
```

No:

* Finance
* Catalog administration
* Marketing
* User management
* Global repair visibility

---

### Warehouse

Access:

* Inventory
* Parts
* Stock
* Print Queue
* Fulfillment
* Operational Orders

No:

* Finance administration
* Repairs management
* User management
* Marketing

---

### Training Manager

Access:

* Courses
* Sessions
* Attendance
* Exams
* Certificates
* Licenses

---

### Marketing

Access:

* Blog
* Banners
* Campaigns
* Coupons
* Testimonials

---

### Finance

Access:

* Finance Dashboard
* Invoices
* Payments
* Installments
* Checks
* Moadian
* Accounting Export
* Financial Reports

---

### Support

Access:

* Repairs — read-only
* Orders — read-only
* CRM — read-only

No modification access unless explicitly granted.

---

# 19. PERMISSION MATRIX UI

Create a professional permission-management screen.

Show a matrix such as:

```text
                    View   Create   Update   Delete   Manage
Catalog             ✓      ✓        ✓        —        ✓
Repairs             ✓      ✓        ✓        —        ✓
Inventory           ✓      —        ✓        —        ✓
Finance             ✓      ✓        ✓        —        ✓
Marketing           ✓      ✓        ✓        ✓        ✓
Users               ✓      ✓        ✓        ✓        ✓
Settings            ✓      —        ✓        —        ✓
```

Add scope selection where needed:

```text
All
Team
Assigned
Own
Organization
```

The matrix should be understandable to a non-technical administrator.

---

# 20. EFFECTIVE ACCESS VIEW

For every employee, provide:

**"Effective Access"**

This page should answer:

> What can this employee actually do?

Show:

```text
Role
Permission
Scope
Source
```

Example:

```text
Repair Tickets → View → Assigned → Technician
Repair Tickets → Update → Assigned → Technician
Work Logs → Create → Assigned → Technician
Finance → View → None
Catalog → Update → None
```

This is extremely useful for debugging access problems.

---

# 21. USER-ROLE ASSIGNMENT

Support multiple roles per employee.

For example:

```text
Employee: Ali Ahmadi

Roles:
- Technician
- Warehouse Viewer
```

The effective permission set should be calculated from all assigned roles.

Avoid building a completely separate permission system for each employee.

---

# 22. CUSTOM ROLES

Allow Super Admin to create custom roles.

Example:

```text
Senior Sales
Regional Technician
Finance Supervisor
Warehouse Manager
Content Editor
Read-only Auditor
```

Custom roles should be combinations of existing permissions.

Do not hard-code business logic around role names.

Use permission checks instead.

---

# 23. ACCESS CONTROL PRINCIPLES

Implement these rules:

## Deny by default

A user has no access unless explicitly granted.

## Least privilege

Employees receive only the access needed for their responsibilities.

## Server authoritative

Frontend visibility is only a convenience.

Backend authorization is mandatory.

## Separation of duties

Finance, Repairs, Inventory, Sales and Marketing should be isolated unless permission is granted.

## Auditability

Permission changes must be logged.

---

# 24. AUTHORIZATION SERVICE

Refactor / extend the existing permission service into a central authorization layer.

Conceptually provide methods like:

```js
authorize(user, permission)
authorize(user, permission, resource)
authorize(user, permission, resource, action)
getEffectivePermissions(user)
getScope(user, permission)
canAccessResource(user, permission, resource)
```

Do not duplicate authorization checks in every route.

Routes should call the centralized authorization service.

---

# 25. MIDDLEWARE

Create middleware helpers such as:

```js
requirePermission("finance.invoices.view")
requirePermission("catalog.devices.update")
requirePermission("repairs.tickets.assign")
```

and resource-aware checks:

```js
requireResourceAccess({
    permission: "repairs.tickets.view",
    resource: ticket
})
```

The system should produce proper:

```text
401 Unauthorized
403 Forbidden
```

responses.

Do NOT return fake "not found" responses merely to hide authorization failures unless there is a deliberate security reason.

---

# 26. API SECURITY

Every admin API must verify authorization.

For example:

```text
GET    /api/admin/catalog
PATCH  /api/admin/catalog/variants/:id

GET    /api/admin/repairs
POST   /api/admin/repairs/:code/assign

GET    /api/admin/finance
PATCH  /api/admin/finance/installments/:id
```

must each verify the current user's permission.

Never trust:

* hidden UI controls
* query parameters
* localStorage
* client-side role state
* manually supplied user IDs

---

# 27. PREVENT PRIVILEGE ESCALATION

A regular admin employee must NOT be able to:

* grant themselves Super Admin
* edit their own role into a higher privilege
* modify permissions beyond their own authority
* access hidden admin endpoints
* manipulate role IDs in requests to gain access

Only authorized access-management users can modify roles and permissions.

Super Admin should have exclusive access to critical security settings.

---

# 28. AUDIT LOG

Expand the existing audit system.

Audit:

* Login
* Logout
* Failed login
* User created
* User disabled
* Role assigned
* Role removed
* Role created
* Role modified
* Permission modified
* Sensitive record accessed
* Financial changes
* Price changes
* Repair status changes
* Quote changes
* Inventory changes
* Settings changes

Audit entry should contain:

```text
Timestamp
Actor
Action
Module
Resource
Resource ID
IP / request context if available
Before
After
```

For demo purposes, do not expose real personal or network information unnecessarily.

---

# 29. AUDIT LOG UI

Create a powerful Audit Log screen with:

* Search
* Module filter
* User filter
* Action filter
* Date filter
* Resource filter
* Details drawer
* Before/After comparison

Example:

```text
2026-10-01
Saeed Tehrani
Finance
Updated Invoice INV-1004
```

Clicking it opens:

```text
Before
amount: 540,000,000

After
amount: 560,000,000
```

---

# 30. ADMIN NAVIGATION

The Admin sidebar must be dynamically generated according to the user's effective permissions.

Example Technician:

```text
Dashboard
Repairs
My Assigned Tickets
Profile
```

Example Finance:

```text
Dashboard
Finance
Invoices
Payments
Installments
Checks
Moadian
Reports
```

Example Sales:

```text
Dashboard
Catalog
Showroom
CRM
Sales
Contracts
```

Do NOT show inaccessible sections.

However, remember:

**Navigation filtering is secondary. API authorization is primary.**

---

# 31. DASHBOARD BY ROLE

The Admin dashboard should adapt to the user's role.

### Technician

Show:

* My open tickets
* Today's tasks
* SLA alerts
* Recent assignments

### Finance

Show:

* Receivables
* Due installments
* Unpaid invoices
* Payment reconciliation
* Financial KPIs

### Sales

Show:

* Leads
* Showroom appointments
* Conversion pipeline
* Follow-ups
* Product interest

### Warehouse

Show:

* Low stock
* Pending fulfillment
* Print queue
* Incoming orders

### Training Manager

Show:

* Upcoming classes
* Enrollment
* Attendance
* Completion
* Certificates

### Repair Manager

Show:

* Open repairs
* SLA breaches
* Awaiting quote approval
* Technician workload
* Repair TAT

---

# 32. ROLE SWITCHER

Keep the existing demo role-switching capability.

However:

* When a role is selected, the effective permission system must actually change.
* The sidebar must change.
* Dashboard must change.
* Accessible routes must change.
* API calls must be authorized according to the selected account.

Do not merely change the displayed role label.

---

# 33. ACCESS DENIED EXPERIENCE

Create a professional 403 page.

It should contain:

* Clear message
* Explanation that the user does not have permission
* Current role
* Optional contact administrator CTA
* Return button

Do not expose sensitive system details.

---

# 34. USER DETAILS PAGE

Create:

```text
/admin/users/:id
```

with tabs:

```text
Overview
Roles
Permissions
Effective Access
Activity
Audit
```

This should become the central internal employee profile.

---

# 35. ROLE DETAILS PAGE

Create:

```text
/admin/roles/:id
```

with:

```text
Overview
Permissions
Scopes
Users
Activity
```

Use grouped permissions rather than a giant flat checkbox list.

---

# 36. ACCESS CONTROL CENTER

Create a dedicated section:

```text
Admin
  → Settings
  → Access Control
```

Subsections:

```text
Users
Roles
Permission Matrix
Audit Log
Security
```

Security can include:

* Session status
* Login policy
* Demo authentication state
* Protected system settings

Do not implement production security features that are impossible in the current prototype, but design the architecture for them.

---

# 37. DATABASE CHANGES

Extend the existing SQLite schema.

Do NOT create an unrelated permission database.

Use tables conceptually similar to:

```text
app_user
role
permission
role_permission
user_role

permission_scope
role_permission_scope

audit_log
```

You may normalize the design differently if appropriate.

Foreign keys must be enabled.

Use indexes on frequently queried authorization fields.

---

# 38. RECORD-LEVEL ACCESS MODEL

For object-level access, support ownership / assignment relationships.

For repairs:

```text
repair_ticket.technician_id
repair_ticket.assigned_team_id
```

For CRM where needed:

```text
lead.owner_id
lead.team_id
```

For sales:

```text
appointment.sales_rep_id
```

The authorization layer should use these relationships when evaluating scope.

---

# 39. ACCESS EVALUATION

Conceptually:

```text
User
 ↓
Assigned Roles
 ↓
Role Permissions
 ↓
Permission Scope
 ↓
Resource Ownership / Assignment
 ↓
ALLOW or DENY
```

Example:

```text
Technician A
+
repairs.tickets.view
+
scope = assigned
+
ticket.technician_id = A
=
ALLOW
```

But:

```text
Technician A
+
repairs.tickets.view
+
scope = assigned
+
ticket.technician_id = B
=
DENY
```

---

# 40. FINANCE DATA ISOLATION

Be especially careful with Finance.

Finance screens may contain:

* Invoice data
* Payments
* Installments
* Checks
* Accounting information
* Moadian-related data
* Financial reports

Do not leak finance information into unrelated modules unnecessarily.

For example, Sales may see:

```text
Contract status: Active
```

without automatically seeing:

```text
Payment history
Outstanding balance
Bank details
Accounting notes
```

unless the appropriate permission exists.

---

# 41. SENSITIVE ACTIONS

Mark certain operations as sensitive.

Examples:

* Change product price
* Modify FX coefficient
* Cancel payment
* Mark invoice as paid
* Submit Moadian invoice
* Change repair quote
* Change repair status after approval
* Adjust inventory manually
* Grant role
* Modify permissions
* Disable employee
* Change system settings

Require the appropriate dedicated permission.

For future production migration, these actions should be easy to protect further with re-authentication / 2FA.

---

# 42. ROLE-PERSONALIZED UI

The system should feel like a different professional workspace for each employee.

Do not simply show the same dashboard to everyone.

Use role-specific:

* KPIs
* Quick actions
* Notifications
* Recent activity
* Tables
* Alerts

while keeping the same Sadra Ako design system.

---

# 43. DESIGN

The Admin Panel must use the existing Sadra Ako brand system.

Reuse:

* Existing Peyda typography
* Existing brand colors
* Existing spacing
* Existing border-radius system
* Existing icons
* Existing components

Do not create a separate visual identity.

The Admin should feel like part of the same Sadra Ako product.

---

# 44. ADMIN UX

The admin experience should feel like a modern enterprise SaaS application.

Use:

* Persistent sidebar
* Top navigation
* Breadcrumbs
* Search
* KPI cards
* Tables
* Filters
* Bulk actions
* Drawers
* Modals
* Confirmation dialogs
* Status badges
* Tabs
* Timeline
* Activity feeds
* Empty states
* Loading states
* Skeletons
* Toasts

Avoid generic CRUD UI.

---

# 45. TABLE EXPERIENCE

Admin tables should support where appropriate:

* Sorting
* Filtering
* Pagination
* Search
* Column visibility
* Status filters
* Bulk selection
* Bulk actions
* Row actions
* Detail drawer

Do not add complexity where it doesn't make sense.

---

# 46. EMPLOYEE DIRECTORY

Create an employee directory with:

* Avatar
* Name
* Department
* Job title
* Status
* Roles
* Last activity
* Access summary

Use realistic demo data.

Clearly label demo data.

---

# 47. ACCESS SUMMARY

On employee cards show something like:

```text
5 Modules
18 Permissions
Scope: Assigned Repairs
```

This makes access management understandable for management.

---

# 48. NOTIFICATIONS

Use role-specific notifications.

Examples:

Technician:

> 2 new repair tickets assigned to you.

Finance:

> 4 installments are due within 7 days.

Sales:

> 3 showroom appointments require follow-up.

Warehouse:

> 5 items are below reorder threshold.

Marketing:

> Campaign “Laser Week” ends in 3 days.

These can be seeded demo notifications.

---

# 49. SEARCH ACROSS ADMIN

Implement an Admin global search.

Search:

* Customers
* Devices
* Repair tickets
* Orders
* Invoices
* Leads
* Employees

Only return records the current user is authorized to see.

This is important.

Do not let global search become an authorization bypass.

---

# 50. API RESPONSE SECURITY

Never send unauthorized data to the frontend and merely hide it.

For example:

If Technician requests repairs:

Return only tickets within technician scope.

Do NOT return all tickets and filter them in JS.

This rule applies to:

* Repairs
* CRM
* Finance
* Orders
* Employees
* Customers

---

# 51. TESTING

Create automated authorization tests.

At minimum test:

## Technician

* Can access assigned repair
* Cannot access another technician's repair
* Cannot access finance
* Cannot manage users
* Cannot edit catalog

## Finance

* Can access finance
* Cannot access repair management
* Cannot manage catalog
* Cannot manage users

## Sales

* Can access catalog
* Can access showroom
* Can access CRM
* Cannot access finance administration

## Warehouse

* Can access inventory
* Can update stock
* Can manage fulfillment
* Cannot manage finance

## Marketing

* Can access marketing
* Cannot access repairs
* Cannot access finance

## Super Admin

* Can access everything

---

# 52. NEGATIVE TESTING

Do not only test visible UI.

Directly call protected endpoints as unauthorized roles.

For example:

```text
Technician → GET /api/admin/finance
Technician → PATCH /api/admin/catalog/variants/1
Technician → GET /api/admin/repairs/another-technician-ticket
```

The server must reject these requests.

Test:

```text
401
403
object-level denial
```

---

# 53. SMOKE TEST

Extend the existing:

```bash
npm run smoke
```

to test:

* authentication
* role switching
* permissions
* role-based navigation
* protected APIs
* object-level access
* finance isolation
* technician isolation
* Super Admin access

The smoke test must pass after implementation.

---

# 54. DATABASE MIGRATION / SEED

Update the SQLite database generation / seed process.

The project currently rebuilds and seeds the database.

Maintain that behavior.

Running:

```bash
npm run seed
```

must generate:

* users
* roles
* permissions
* user-role assignments
* scopes
* audit logs
* realistic admin demo data

Do not require manual SQL modifications after running the seed command.

---

# 55. DEMO USERS

Keep the current demo accounts and improve their authorization.

At minimum retain:

```text
Super Admin
Admin
Sales
Repair Manager
Technician
Warehouse
Training Manager
Marketing
Finance
Support
```

Technician accounts should include at least two technicians so object-level access can be demonstrated.

For example:

```text
Technician A → tickets A
Technician B → tickets B
```

Then prove that A cannot see B's tickets.

---

# 56. ACCESS CONTROL DEMO

Create a dedicated demo scenario:

```text
Login as Technician
   ↓
See only Repairs
   ↓
Open assigned ticket
   ↓
Try another technician ticket
   ↓
403 Forbidden

Switch to Finance
   ↓
Finance dashboard visible
   ↓
Catalog management hidden
   ↓
Direct catalog API denied

Switch to Sales
   ↓
Catalog visible
   ↓
Showroom visible
   ↓
CRM visible
   ↓
Finance hidden and API protected

Switch to Super Admin
   ↓
Everything visible
   ↓
Access Control available
```

This should actually work.

---

# 57. SECURITY ARCHITECTURE FOR FUTURE DJANGO MIGRATION

Design your authorization model so it maps naturally to Django.

Future conceptual mapping:

```text
role
    → Django Group

permission
    → Django Permission / custom Permission

user_role
    → Group membership

scope
    → object-level authorization / custom policy layer

authorization service
    → Django permission service / policy layer
```

The existing future migration plan says `permissions.js` should become Django Groups/Permissions plus object-level checks.

Do not design anything that makes this migration unnecessarily difficult.

---

# 58. DO NOT BREAK EXISTING FEATURES

While implementing access control, existing functionality must continue to work:

* Public website
* Catalog
* Search
* Compare
* ROI
* Booking
* Parts
* Cart
* Repairs
* Training
* Customer panel
* Business view
* Admin modules

Do not break their APIs.

Do not rename endpoints without a compelling reason.

If changes are required, preserve backward compatibility where practical.

---

# 59. ROUTE PROTECTION

Every route under:

```text
/admin/*
```

must be protected.

But protection must also happen at the API level:

```text
/api/admin/*
```

Do not assume that hiding the page is sufficient.

---

# 60. ACCESS CONTROL UI FLOW

Implement:

```text
Admin
  ↓
Access Control
  ↓
Users
  ↓
Employee
  ↓
Roles
  ↓
Permissions
  ↓
Scope
  ↓
Effective Access
  ↓
Audit
```

The admin should be able to understand and manage the whole access model without touching the database.

---

# 61. DOCUMENTATION

Create:

```text
docs/access-control.md
```

Document:

* Authorization architecture
* RBAC
* Permission naming convention
* Scope model
* Default roles
* Permission matrix
* Object-level authorization
* API protection
* Audit behavior
* Future Django migration

Update `README.md` with:

* Admin architecture
* Access Control
* Demo roles
* How to test each role

---

# 62. CODE QUALITY

Follow these principles:

* No duplicated authorization logic
* No hard-coded role checks scattered throughout the application
* Prefer permission checks over role-name checks
* Keep role definitions data-driven
* Keep permission definitions centralized
* Keep authorization logic server-side
* Use services for policy decisions
* Keep routes thin
* Keep DB access separate
* Keep frontend role-aware but not authoritative

Avoid code like:

```js
if (user.role === "technician") { ... }
```

throughout the codebase.

Prefer:

```js
authorize(user, "repairs.tickets.view", ticket)
```

This makes custom roles possible.

---

# 63. IMPORTANT: ROLE VS PERMISSION

Never assume:

```text
Technician = Permission X
Finance = Permission Y
```

inside business logic.

The role is a bundle of permissions.

The permission is what should actually control access.

This is essential for future growth of Sadra Ako.

---

# 64. SUPER ADMIN SAFETY

Super Admin should be the only role capable of:

* Managing system roles
* Managing global permissions
* Managing access-control configuration
* Modifying critical system settings

Prevent removal of the last active Super Admin in the UI.

For example:

If there is only one Super Admin, do not allow that account to remove its own Super Admin capability.

---

# 65. ACCESS CHANGE CONFIRMATION

For sensitive access changes, show confirmation dialogs.

Example:

> You are about to grant Finance administration access to this employee.

Show:

* User
* Permission group
* Scope
* Risk level

Require explicit confirmation.

For this prototype, a standard confirmation dialog is enough.

---

# 66. ADMIN INFORMATION ARCHITECTURE

Use this high-level navigation:

```text
Dashboard

Sales
  Catalog
  Showroom
  CRM
  Contracts

Operations
  Repairs
  Inventory
  Orders

Academy
  Courses
  Sessions
  Certificates
  Licenses

Marketing
  Blog
  Campaigns
  Coupons

Finance
  Invoices
  Payments
  Installments
  Checks
  Moadian
  Reports

Network
  Clinics
  Technicians

Access Control
  Users
  Roles
  Permissions

System
  Audit Log
  Settings
```

The actual visible modules must be dynamically filtered by authorization.

---

# 67. ADMIN HOME

Build an executive admin dashboard in addition to role-specific dashboards.

For Super Admin/Admin show:

* Revenue
* Device sales
* Repairs
* Orders
* Appointments
* Inventory alerts
* Training
* Service contracts
* Outstanding financial items
* Recent activity

Again, financial details must be restricted for users without Finance permissions.

---

# 68. RESPONSIVE ADMIN

Admin must be usable on:

```text
360px
390px
768px
1024px
1440px
1920px
```

On mobile:

* Sidebar becomes drawer
* Tables become horizontally scrollable or transform into cards
* Permission matrix becomes mobile-friendly
* Employee detail remains usable
* Action menus remain accessible

---

# 69. VISUAL QUALITY

The Admin must look like a premium B2B SaaS dashboard.

Use the existing Sadra Ako visual identity.

Prioritize:

* hierarchy
* clarity
* information density
* usability
* whitespace
* visual grouping
* consistent iconography
* excellent typography

Do NOT create an ugly enterprise CRUD interface.

---

# 70. ACCEPTANCE CRITERIA

The implementation is complete only when all of the following are true:

### Authorization

* [ ] RBAC implemented
* [ ] Granular permissions
* [ ] Permission registry
* [ ] Role management
* [ ] User-role assignments
* [ ] Custom roles
* [ ] Scope support
* [ ] Object-level access
* [ ] Server-side authorization
* [ ] API protection
* [ ] UI protection
* [ ] 401 / 403 handling
* [ ] Privilege-escalation prevention

### Admin

* [ ] Users
* [ ] Roles
* [ ] Permissions
* [ ] Effective Access
* [ ] Audit Log
* [ ] Security settings

### Business modules

* [ ] Catalog
* [ ] Sales / CRM
* [ ] Showroom
* [ ] Repairs
* [ ] Inventory
* [ ] Orders
* [ ] Training
* [ ] Contracts
* [ ] Marketing
* [Finance
* [ ] Network

### Role behavior

* [ ] Super Admin
* [ ] Admin
* [ ] Sales
* [ ] Repair Manager
* [ ] Technician
* [ ] Warehouse
* [ ] Training Manager
* [ ] Marketing
* [ ] Finance
* [ ] Support

### Object-level

* [ ] Technician A cannot see Technician B's repairs
* [ ] Global search respects authorization
* [ ] API responses respect authorization

### Quality

* [ ] Existing functionality still works
* [ ] Responsive
* [ ] No broken routes
* [ ] No major console errors
* [ ] Smoke tests pass
* [ ] Authorization tests pass
* [ ] Seed works
* [ ] README updated
* [ ] `docs/access-control.md` created

---

# 71. FINAL ARCHITECTURAL PRINCIPLE

Do NOT build an "Admin UI".

Build an **internal operating system for Sadra Ako**.

The architecture should conceptually become:

```text
                    SADRA AKO PLATFORM
                           │
          ┌────────────────┼────────────────┐
          │                │                │
       Public           Customer          Admin
       Website           Panel             Panel
          │                │                │
          └────────────────┼────────────────┘
                           │
                      Shared API
                           │
                     Business Services
                           │
                ┌──────────┴──────────┐
                │                     │
             SQLite                AuthZ
                                      │
                          ┌───────────┴───────────┐
                          │                       │
                         RBAC               Object Scope
                          │                       │
                         Roles                own/assigned
                          │                    team/all
                      Permissions
```

The three interfaces must remain part of the same product and use the same underlying business logic.

The final objective is:

> **One Sadra Ako platform, one source of business truth, one authorization architecture, multiple role-specific workspaces.**

Do not create a separate admin application disconnected from the existing website.

Extend the current `/admin/*`, `/api/admin/*`, database, services, authentication and design system.

Start by auditing the current implementation, then implement the authorization architecture, database changes, backend enforcement, Admin UX, role-specific dashboards, testing, and documentation end-to-end.

Do not stop after creating a plan.

Implement the complete feature.
