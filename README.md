# Campus Connection

A responsive college web app that connects students, faculty and administrators. It gives them a secure, searchable library of academic files (previous-year papers, datesheets, syllabi, notes, assignments, notices) and a targeted announcement feed.

- **Roles:** Admin, Faculty and Student, with access limited to each person's **program → branch/specialization → semester**.
- **Programs:** ships with B.Tech (branches), MBA (optional specializations) and BCA (no branches). Admins can change the structure.
- **Themes:** Light, Dark and System; works on phones and desktops.

The original brief and milestone plan are in [CAMPUS_CONNECTION_CLAUDE.md](CAMPUS_CONNECTION_CLAUDE.md).

**Status:** the original five milestones are complete (see the [milestone checklist](#milestone-checklist)). A second phase is in progress:

| # | Milestone | Status |
|---|---|---|
| 6 | Visual refresh and design system | ✅ Complete |
| 7 | Faculty Directory | ✅ Complete |
| 8 | Events & Clubs | Planned |
| 9 | Student Communication hub (discussion boards) | Planned |
| 10 | Smart Notifications (live, in-app) | Planned |

**Phase 2 decisions** (agreed with the project owner before building):
- **Communication hub:** discussion boards per class (program/branch/semester) and per club, using the existing scope rules. Faculty and admins moderate (pin, lock, remove), and anyone can report a post. **No private messages.**
- **Notifications:** **in-app only, live** via Server-Sent Events. A bell with an unread count, plus per-type on/off settings. No email or push, so no external services or keys.
- **Faculty Directory:** **every signed-in user sees all faculty**: name, what they teach, email, office location and office hours. Faculty edit their own entry, and a phone number appears only if the faculty member opts in.
- **Clubs & events:** **admins create clubs** and appoint a faculty advisor and student leads. Advisors and leads post the club's events and manage members, any student can join and RSVP, and staff can post campus-wide events.

---

## Contents

1. [Quick start](#quick-start)
2. [Demo walkthrough](#demo-walkthrough)
3. [Architecture](#architecture)
4. [Security model](#security-model)
5. [Data model and migrations](#data-model-and-migrations)
6. [File storage](#file-storage)
7. [Configuration](#configuration)
8. [Testing and verification](#testing-and-verification)
9. [API reference](#api-reference)
10. [Deployment notes](#deployment-notes)
11. [Design decisions](#design-decisions)
12. [Known limitations](#known-limitations)
13. [Milestone checklist](#milestone-checklist)

---

## Quick start

**You need:** Python 3.12+ and Node.js 20+ (with npm). The project was developed on Python 3.15 and Node 26.

### One-step setup

```powershell
# Windows (PowerShell), from the project root
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1   # venv, dependencies, database, demo data
powershell -ExecutionPolicy Bypass -File scripts\dev.ps1     # starts the API (new window) and the web app
```

```bash
# macOS / Linux
bash scripts/setup.sh
bash scripts/dev.sh
```

Open **<http://localhost:5173>** and sign in with a [demo account](#demo-accounts). The setup scripts are safe to re-run.

### Manual setup

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1               # macOS/Linux: source venv/bin/activate
pip install -r backend\requirements.txt

cd backend
copy .env.example .env                    # optional – defaults work for local development
alembic upgrade head                      # create / upgrade the SQLite database
python -m app.seed --demo-docs            # academic structure + demo accounts, documents, announcements
uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev                               # http://localhost:5173 (forwards /api to port 8000)
```

- **Check the API:** <http://127.0.0.1:8000/api/health> should return `{"status":"ok","database":"ok",…}`.
- **API docs (development only):** <http://127.0.0.1:8000/docs>.
- **If the backend isn't running,** the web app shows **"Server unavailable"** with a **Try again** button.

### Useful commands

| Command (from `backend/`, venv active) | What it does |
|---|---|
| `python -m app.seed` | Add or refresh the academic structure only. |
| `python -m app.seed --demo-users` | Also add or reset the 7 demo accounts. |
| `python -m app.seed --demo-docs` | Also add 13 sample documents and 8 sample announcements (all titled **[Demo]**). |
| `python -m app.reset_demo --yes` | **Rebuild a clean demo:** delete the SQLite database and generated upload files, migrate, re-seed. Stop the backend first. |
| `python -m app.smoke` | Run the end-to-end demo checks against the running app (see [Testing](#testing-and-verification)). |
| `python -m app.create_admin --email you@college.edu --name "Your Name"` | Create a real administrator; the password is asked for at a hidden prompt. |

The seed and reset commands refuse to run when `CC_ENVIRONMENT=production`.

### Demo accounts

**Never use these passwords anywhere real.** In development, the login page has a *Demo accounts* panel that fills them in; it is left out of production builds.

| Email | Password | Role | Scope |
|---|---|---|---|
| admin@campus.local | Admin@1234 | Admin | everything |
| faculty.cse@campus.local | Faculty@1234 | Faculty | B.Tech · CSE · all semesters |
| faculty.mba@campus.local | Faculty@1234 | Faculty | MBA · whole program (phone saved but **private**) |
| faculty.maths@campus.local | Faculty@1234 | Faculty | B.Tech · all branches · Sem 1 and Sem 2 (Dr. Priya Raman) |
| faculty.bca@campus.local | Faculty@1234 | Faculty | BCA · whole program (Prof. Arjun Mehta) |
| student.cse@campus.local | Student@1234 | Student | B.Tech · CSE · Sem 3 |
| student.ece@campus.local | Student@1234 | Student | B.Tech · ECE · Sem 3 |
| student.mba@campus.local | Student@1234 | Student | MBA · FIN · Sem 3 |
| student.bca@campus.local | Student@1234 | Student | BCA · Sem 1 |

---

## Demo walkthrough

A 10-minute tour that shows every feature. Start from a clean demo with `python -m app.reset_demo --yes`.

**1. Student (`student.cse@campus.local`)**
1. **Dashboard:** shows the student's scope (*BTECH · CSE · Sem 3*) and the latest announcements: one for CSE semester 3, one for all of B.Tech, and one for everyone.
2. **Document library:** only B.Tech material for CSE / all branches and Sem 3 / all semesters appears.
   - Try **Search** "data", then filter by *Category: Previous year paper*.
   - Open a document and **Download** it.
   - There is no Upload button, and no Users or Academic structure links.
3. **Announcements:** only live announcements aimed at the student appear. Drafts, scheduled and expired ones are hidden.
4. **Profile & settings:**
   - Switch the theme to **Dark** and reload; it stays dark. Choose **System** to follow the device.
   - Change the display name and password. The student's role and scope can't be changed here.

**2. Faculty (`faculty.cse@campus.local`)**
1. **Upload document:** title, category, branch CSE, semester 3, optionally a subject, then pick a PDF.
   - Try a `.exe` or an over-sized file and the form refuses it before uploading.
   - The "All branches" option isn't offered, because this teacher only teaches CSE.
2. Open the uploaded document → **Edit details** and **Archive**.
   - Sign in as the student in another browser: the document is gone.
   - **Restore** brings it back.
3. Open the *B.Tech end-semester datesheet*. The teacher can see it but **can't edit** it, because it belongs to every branch.
4. **Announcements → New announcement:** try **Schedule for later**, and **Remove automatically after a date**.
   - **Manage** lists drafts, scheduled, live, expired and archived announcements.

**3. Admin (`admin@campus.local`)**
1. **Users:** create a BCA student. There's no branch field, because BCA has no branches.
   - Create an MBA faculty member with a teaching assignment.
   - Edit a user's semester, reset a password, or deactivate an account (that user is signed out immediately).
2. **Academic structure:**
   - Add a branch to B.Tech, or a semester to BCA. Deactivate a subject and see it disappear from the upload form.
   - Try switching B.Tech to "no branches": it's refused with an explanation.
3. **Announcements → New:** choose **Everyone (all programs)**; only admins can do this.
4. **Document library → Show: Archived:** restore a document or **Delete permanently**.

---

## Architecture

```text
 Browser (React SPA)                                   Server
┌──────────────────────────┐   /api/* (same origin)  ┌─────────────────────────────────────────────┐
│ React 19 + React Router  │ ──────────────────────► │ FastAPI app (app/main.py)                   │
│  auth/  AuthContext      │   HttpOnly session      │  middleware: security headers, CSRF header, │
│  theme/ ThemeContext     │   cookie + CSRF header  │              upload size, CORS              │
│  pages/ library, ann.,   │                         │  api/       routers (auth, documents, …)    │
│         admin, profile   │ ◄────────────────────── │  auth/      sessions, deps, scope rules     │
│  api/   fetch client     │   JSON / file stream    │  services/  users, documents, announcements,│
└──────────────────────────┘                         │             files (validation), storage     │
   dev: Vite proxy /api → :8000                      │  models/    SQLAlchemy 2 ORM                │
   prod: nginx serves dist/ and proxies /api         └──────────┬──────────────────────┬───────────┘
                                                                │                      │
                                                     SQLite (or other SQL DB)   uploads/ folder
                                                     via app/db.py + Alembic    via FileStorage
```

```text
Campus_connect/
  backend/
    app/
      main.py              app factory, middleware, error handler, production checks
      config.py            settings (CC_* environment variables)
      db.py                engine/session – the only database-specific module
      models/              academics, user (+sessions, faculty assignments), document, announcement
      auth/                passwords (Argon2), sessions, throttle, scope rules, FastAPI deps
      services/            business rules: users, documents, announcements, files, storage
      api/                 routers: health, auth, admin_users, admin_academics, academics, documents, announcements
      seed.py, demo_*.py   deterministic seed and demo content
      reset_demo.py, smoke.py, create_admin.py   operational commands
    alembic/versions/      0001 structure+users · 0002 sessions+assignments · 0003 documents · 0004 announcements · 0005 faculty profiles
    tests/                 pytest suites (see Testing)
  frontend/
    index.html             includes the tiny pre-paint theme script
    src/
      api/                 fetch client (CSRF header, errors, upload progress), types, useApi hook
      auth/                AuthContext, route guards, formatting helpers
      theme/               ThemeContext, ThemeSelector
      components/          AppShell, ErrorBoundary, StatusMessage, ApiStatus
      pages/               Dashboard, Login, Profile, library/, announcements/, admin/, AcademicStructure
      test/                Vitest + React Testing Library suites
  docs/deploy/             nginx.conf.example
  scripts/                 setup / dev scripts for Windows and macOS/Linux
```

**Request flow, example "student downloads a document":**
1. The browser sends `GET /api/documents/7/download` with the session cookie.
2. `get_current_user` hashes the token and looks up a live session for an active user.
3. The router loads document 7, and `can_see_document` applies the scope rules. A failure returns the same 404 as a missing document.
4. `FileStorage` turns the stored **key**, never a user-supplied name, into a path inside the uploads folder.
5. The file is streamed back as an attachment.

---

## Design system

The frontend's look comes from [frontend/src/styles/](frontend/src/styles/):

| File | Contents |
|---|---|
| `tokens.css` | All colours, radii, shadows and type, for light **and** dark. The dark values are listed twice (OS preference and `data-theme="dark"`); keep both blocks identical. |
| `base.css` | Reset, typography, focus ring, utilities (`visually-hidden`, `muted`, …). |
| `layout.css` | App shell (dark gradient sidebar, sticky top bar, mobile drawer), page headers, sign-in layout. |
| `components.css` | Buttons, forms, cards, badges/tags/chips, avatars, status and empty states, tables, tabs, filters. |
| `features.css` | Dashboard (hero, stat tiles), library cards, announcements, profile, admin screens. |

- **Typeface:** Inter, self-hosted through `@fontsource-variable/inter`.
- **Icons:** Lucide (`lucide-react`). Both are bundled from npm, so the strict production CSP needs no extra domains.
- **Shared building blocks** live in [components/ui.tsx](frontend/src/components/ui.tsx): `PageHeader`, `BackLink`, `Avatar`, `CategoryTag`, `FileIcon`.
- **Colour rules:**
  - Every text/surface pair has been contrast-checked (all ≥ 4.5:1 in both themes).
  - Document categories use a **validated categorical palette** in fixed order (blue, orange, aqua, yellow, magenta, green, violet), shown only as a dot beside the category's text label, so colour is never the only cue.
  - Avatars all share one colour, because colour must not encode a person's identity.
- **Accessibility:**
  - The mobile drawer is removed from the tab order while closed and closes with Escape.
  - Icons are decorative (`aria-hidden`); icon-only buttons have accessible names.

## Security model

### Accounts and sessions
- **Passwords** are hashed with **Argon2id**. Neither passwords nor hashes ever appear in API responses. The minimum is 8 characters with a letter and a number; the maximum length (128) prevents hashing abuse.
- **Sessions** are checked on the server for every request:
  - Sign-in issues a random 256-bit token in an `HttpOnly; SameSite=Lax; Path=/api` cookie (`Secure` in production). Only its SHA-256 hash is stored.
  - Logout, deactivation, role changes and password resets revoke sessions immediately.
  - Sessions expire after 12 hours, and stale rows are purged at each sign-in.
- **CSRF:** besides `SameSite=Lax`, every POST/PUT/PATCH/DELETE must send `X-Requested-With: campus-connection`. Cross-site forms can't add that header, and CORS only allows the configured origins.
- **Brute force:** after 5 failed sign-ins for an email within 15 minutes, further attempts get `429`. An unknown email takes the same time and gets the same message as a wrong password.
- **Account changes:** only admins create accounts and change roles or scopes. Profile updates accept the display name only; anything else gets `422`. Admins can't demote or deactivate themselves.

### Who can see and manage what

Content (documents and announcements) targets **program + optional branch + optional semester**. An empty branch or semester means "whole program" or "every semester". Announcements may also target **everyone** (admins only).

| Role | Can view | Can manage |
|---|---|---|
| Admin | everything | everything |
| Student | same program, **and** the target branch is empty or theirs, **and** the target semester is empty or theirs | nothing |
| Faculty | any teaching assignment *overlaps* the target | any teaching assignment *fully covers* the target |

Example: a CSE-only teacher **sees** program-wide B.Tech notices but **can't edit** them; an MBA-wide teacher manages anything in MBA.

**Where the rules live:**
- **Python rules:** all in [backend/app/auth/scope.py](backend/app/auth/scope.py), as `can_view` / `can_manage`.
- **SQL versions:** the same rules exist as SQL filters, `view_filter` / `manage_filter`, for lists.
- **Proof they match:** tests check, for every demo user, that what the API lists equals what the Python rules allow.

| Operation | Check |
|---|---|
| List documents / feed | SQL filter from the scope rules. Archived documents are listed only for people who can manage them. |
| Detail / download | Visible to the user, otherwise **404, identical to a missing ID**, so guessing IDs reveals nothing. |
| Upload / create | Staff role **and** manage rights on the requested scope. |
| Edit | Manage rights on the current scope **and** on the new one, so content can't be moved out of your area. |
| Archive / restore | Manage rights. |
| Permanent delete | Admins only, and only after archiving. |

### Uploaded files
- **Names:** paths (`/`, `\`, `..`), NUL characters and Windows device names are rejected. Other odd characters are replaced. Names are for display only; files are stored under generated keys.
- **Types:** only an allow-list is accepted, judged by the *last* extension: pdf, doc(x), ppt(x), xls(x), csv, txt, png, jp(e)g.
- **Contents:** the first bytes must match the type. `.docx/.pptx/.xlsx` must be real Office packages, not just any ZIP. Text must be UTF-8. The browser's Content-Type is ignored.
- **Size:** `CC_MAX_UPLOAD_MB` (20 MB), checked up front and again while streaming. Rejected or partial files are deleted.
- **Downloads** are sent as attachments with `nosniff` and `Cache-Control: private, no-store`.

### Faculty directory (Milestone 7)
- **Who can see it:** every signed-in user sees every **active** faculty member, as agreed. Students aren't limited to their own program's teachers.
- **What's shown:** name, email, designation, department, office location, office hours, a short bio, and what they teach (from their teaching assignments). Deactivated faculty disappear from the directory immediately.
- **Phone numbers are private by default.** `show_phone` is off unless the faculty member turns it on. When it's off, the number is **left out of every directory response**, not just hidden on screen; tests and the smoke test check that a private number never appears in any response text.
- **Editing:**
  - Faculty edit their own profile at `/directory/me`.
  - Admins edit anyone's at `/admin/directory/{id}`, which is under `/admin`, so the route inventory checks it automatically.
  - Profile updates can't touch account fields (name, email, role); those get `422`.
- **Department is free text** ("Department of Mathematics") rather than a link to branches, because departments don't map one-to-one onto branches. What someone teaches comes from their teaching assignments, so nothing is duplicated.

### Hardening (Milestone 5)
- **Security headers** on every API response:
  - `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`
  - `Content-Security-Policy: default-src 'none'`
  - `Cache-Control: no-store`
- **Unexpected errors** return JSON (`{"detail": "Something went wrong…"}`) and are logged on the server. Stack traces never reach the browser.
- **Production safety:** the app **refuses to start** in production if `CC_COOKIE_SECURE` isn't true or `CC_CORS_ORIGINS` still points at localhost. API docs (`/docs`, `/openapi.json`) are turned off in production.
- **Route inventory test:** every API route is checked automatically. Anything except health/login/logout must refuse signed-out users. Students are refused on every staff/admin route, and faculty on every admin route. New endpoints are covered without writing new tests.
- **Literal search:** `%` and `_` in search boxes are matched literally, not as wildcards.
- **Frontend:**
  - Announcements are plain text (React escapes them, so they can't inject HTML).
  - An error boundary turns rendering bugs into a recovery message.
  - Demo passwords are left out of production builds.

---

## Data model and migrations

```text
programs     id, code (unique), name, branch_mode (required|optional|none), branch_label, is_active, timestamps
branches     id, program_id→programs, code (unique per program), name, is_active, timestamps
semesters    id, program_id→programs, number (unique per program), is_active, timestamps
subjects     id, program_id→programs, branch_id→branches (null = all branches), semester_id→semesters,
             code (unique per program), name, is_active, timestamps
users        id, full_name, email (unique), password_hash, role (admin|faculty|student), is_active,
             program_id / branch_id / semester_id (students only), timestamps
faculty_assignments
             id, user_id→users, program_id, branch_id (null = all), semester_id (null = all), timestamps
sessions     id, user_id→users, token_hash (SHA-256, unique), created_at, expires_at, revoked_at
documents    id, title, description, category, academic_year ("2025-26"), original_filename, storage_key (unique),
             file_ext, mime_type, size_bytes, sha256, program_id, branch_id (null = all), semester_id (null = all),
             subject_id, status (published|archived), uploaded_by_id / updated_by_id / archived_by_id, archived_at, timestamps
faculty_profiles
             user_id→users (primary key, cascade), designation, department (free text), office_location, office_hours,
             bio, phone, show_phone (default false), timestamps
announcements
             id, title, body (plain text), program_id (null = everyone), branch_id, semester_id,
             status (draft|published|archived), publish_at, expires_at, author_id / updated_by_id, timestamps
```

- **Foreign keys** are indexed, academic ones use `ON DELETE RESTRICT`, and SQLite foreign-key enforcement is on for every connection.
- **Nothing academic is deleted:** rows are deactivated instead, so existing users and content never lose their references.
- **Timestamps** are stored and returned as **UTC with a timezone** through a small `UTCDateTime` column type, because SQLite drops timezone information. The browser shows them in local time.

**Migrations** (Alembic, in `backend/alembic/versions/`):
- **Apply:** `alembic upgrade head`.
- **Create a new one:** after changing models, run `alembic revision --autogenerate -m "describe change"`, review the generated file, and commit it.
- **Check models and migrations agree:** `alembic check`.
- **SQLite support:** migrations use `render_as_batch`, so schema changes work on SQLite.

---

## File storage

- **Location:** files live on disk under `CC_UPLOAD_DIR` (default `backend/uploads/`, which is git-ignored), never in the database.
- **Layout:** each file is stored as `uploads/<first 2 chars>/<32 hex chars>.<ext>`. Keys are generated by the server and checked against that exact pattern before any disk access, so user input never forms a path.
- **Swapping storage:** everything goes through the `FileStorage` interface in [services/storage.py](backend/app/services/storage.py) (`save`, `path_for`, `exists`, `delete`). Adding S3/Azure means writing one more class.
- **Backups:** back up the database **and** the uploads folder together.

---

## Configuration

**Backend:** environment variables, or `backend/.env` (copy from [backend/.env.example](backend/.env.example)).

| Variable | Default | Notes |
|---|---|---|
| `CC_ENVIRONMENT` | `development` | `production` enables the safety checks and hides API docs. |
| `CC_DATABASE_URL` | `sqlite:///backend/campus_connection.db` | Any SQLAlchemy URL (install its driver). |
| `CC_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated. Only needed if the frontend is on another origin. |
| `CC_COOKIE_SECURE` | `false` | **Must be `true` in production** (HTTPS). |
| `CC_SESSION_TTL_HOURS` | `12` | Session lifetime. |
| `CC_LOGIN_MAX_FAILURES` / `CC_LOGIN_WINDOW_MINUTES` | `5` / `15` | Sign-in throttling. |
| `CC_UPLOAD_DIR` | `backend/uploads` | Where files are stored. |
| `CC_MAX_UPLOAD_MB` | `20` | Upload size limit. Keep the proxy's limit in step. |
| `CC_ADMIN_PASSWORD` | – | Only read by `app.create_admin` for scripted setups. |

**Frontend:** `frontend/.env.local` (copy from [frontend/.env.example](frontend/.env.example)).
- `VITE_API_PROXY_TARGET` is where the dev server forwards `/api`.
- `VITE_API_BASE_URL` is the API path (default `/api`).

**No secrets are committed.** Real `.env` files are git-ignored, and only `.env.example` files with placeholders exist. The only fixed passwords are the documented demo ones, which the code refuses to create in production.

---

## Testing and verification

```powershell
# Backend – from backend/ with the venv active
python -m pytest                 # all backend tests (≈300)
alembic check                    # models and migrations agree

# Frontend – from frontend/
npm test                         # Vitest + React Testing Library
npm run typecheck
npm run build

# Running system – with both apps started
python -m app.smoke              # from backend/: end-to-end demo flows against http://localhost:5173
```

| Suite | Covers |
|---|---|
| `tests/test_milestone1.py` | Migrations up/down, repeatable seed, BCA without branches, health, foreign keys. |
| `tests/test_auth.py` | Login/logout, cookie flags, throttling, password hashing, profile can't change role or scope, password change, deactivation. |
| `tests/test_admin_users.py` | Admin-only user management, scope validation per program type, role changes, self-protection. |
| `tests/test_scope_rules.py` | The full view/manage matrix for every role. |
| `tests/test_documents.py` | Upload permissions, list = rules for every user, filters and search, guessed IDs, downloads, edit/move/archive/delete, file-name/type/content/size attacks. |
| `tests/test_announcements.py` | Feed = rules for every user, publishing rights, scheduling/expiry, drafts, archive/delete. |
| `tests/test_admin_academics.py` | Structure editing on an **isolated database**: safety checks and deactivation without breaking records. |
| `tests/test_directory.py` | Directory visible to every role, only active faculty, phone privacy (the number never appears in responses), own-profile vs. admin editing, account fields protected, search/filters. |
| `tests/test_hardening.py` | **Route inventory**, security headers, JSON 500s, production config, session purge, Office files, wildcard escaping, keeping inactive values, reset-demo file safety. |
| `frontend/src/test/*` | Sign-in, role navigation, profile, library, upload form, announcements, admin screens, theme (including the real pre-paint script), error boundary, CSP hash. |
| `python -m app.smoke` | 16 live checks (now including the directory and phone privacy): all roles sign in, scoped library and downloads, guessed IDs, uploads in and out of scope, unsafe files, archive, announcement audience, clean-up, sign-out. Leaves no data behind. |

**Browser checks:** every main page was checked for all roles in a headless browser at **390 px** and **1280 px**, light and dark.
- **Layout:** nothing scrolls sideways (measured against the width *without* the scrollbar), and keyboard focus is visible.
- **Production build:** loads with **zero CSP violations** under the policy in the nginx example.

---

## API reference

All routes are under `/api`. Interactive docs are at `/docs` (development only).

| Method | Path | Who | Notes |
|---|---|---|---|
| GET | `/health` | anyone | API and database status (503 if the database is down). |
| POST | `/auth/login` · `/auth/logout` | anyone | Session cookie in / out. |
| GET · PATCH | `/auth/me` | signed in | Current user; PATCH accepts `{full_name}` only. |
| POST | `/auth/me/password` | signed in | `{current_password, new_password}`; signs out other sessions. |
| GET | `/academics/programs` · `/academics/subjects` | signed in | Academic structure (including inactive items, flagged). |
| GET · POST | `/admin/users` | admin | Search (`q`, `role`, `active`) / create. |
| GET · PATCH | `/admin/users/{id}` | admin | View / update, including role, scope, assignments, password reset and deactivation. |
| POST · PATCH | `/admin/academics/programs[/{id}]` | admin | Create / update programs, with safety checks. |
| POST | `/admin/academics/programs/{id}/branches` · `/semesters` | admin | Add a branch / the next semester. |
| PATCH | `/admin/academics/branches/{id}` · `/semesters/{id}` · `/subjects/{id}` | admin | Rename, deactivate or reactivate. |
| POST | `/admin/academics/subjects` | admin | Create a subject. |
| GET | `/documents/options` | signed in | Filter/upload choices limited to the user's scope, plus upload rules. |
| GET · POST | `/documents` | signed in · staff | Search/filter/sort/page · multipart upload. |
| GET · PATCH · DELETE | `/documents/{id}` | signed in · staff · admin | Details · edit or move · permanent delete (archived only). |
| GET | `/documents/{id}/download` | signed in | File as an attachment. |
| POST | `/documents/{id}/archive` · `/restore` | staff | Soft delete / undo. |
| GET · POST | `/announcements` | signed in · staff | Live feed · create (no `program_id` = everyone, admins only). |
| GET | `/announcements/manage?state=` | staff | All states the user can manage. |
| GET · PATCH · DELETE | `/announcements/{id}` | signed in · staff · admin | Details · edit, publish or archive · permanent delete (archived only). |

| GET | `/directory/faculty?q=&program_id=&branch_id=&department=` · `/directory/faculty/{id}` | signed in | Directory list / one faculty member. The phone is included only if shared. |
| GET | `/directory/departments` | signed in | Departments for the filter. |
| GET · PUT | `/directory/me` | faculty | Your own directory profile, including a private phone and the `show_phone` setting. |
| GET · PUT | `/admin/directory/{id}` | admin | Any faculty member's directory profile. |

**Errors** are always JSON: `{"detail": "message"}`, with codes 401 (sign in), 403 (not allowed), 404 (missing or not visible), 409 (conflict), 413 (too large), 422 (invalid input) and 429 (throttled).

---

## Deployment notes

This is a student project, and the defaults suit a single small server.
1. **Backend:** set `CC_ENVIRONMENT=production`, `CC_COOKIE_SECURE=true`, `CC_CORS_ORIGINS=https://your.site`, `CC_DATABASE_URL` and `CC_UPLOAD_DIR`.
   - Run `alembic upgrade head`, then `python -m app.create_admin …`.
   - Start with `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
   - The app refuses to start if the cookie or CORS settings are unsafe.
2. **Frontend:** `npm ci && npm run build`, then serve `frontend/dist/` as static files.
3. **Reverse proxy:** serve the app and the API from the **same HTTPS origin**, with `/api` proxied to uvicorn.
   - [docs/deploy/nginx.conf.example](docs/deploy/nginx.conf.example) is a complete example, with HTTPS redirect, upload size, a strict Content-Security-Policy, HSTS and single-page-app routing.
   - The CSP contains a hash for the inline theme script; a frontend test fails if the two drift apart.
4. **Workers:** use **one worker process**, or move login throttling to a shared store first (see limitations).
5. **Backups:** back up the database and the uploads folder together.
6. **Bigger scale:** PostgreSQL works by changing `CC_DATABASE_URL` (plus its driver). For files, add an object-storage `FileStorage`.

---

## Design decisions

Decisions that affect who can see what. Each was written down before it was built.

1. **Branch mode per program:** `required` (B.Tech: every student has a branch), `optional` (MBA: a specialization may not be chosen yet), `none` (BCA).
2. **Semesters belong to a program** and are shared by its branches. A subject with no branch belongs to every branch.
3. **Students have one scope** (program and semester, plus a branch if the program requires it). **Faculty** have any number of teaching assignments. **Admins** have no scope and see everything.
4. **MBA students without a specialization** see program-wide material only.
5. **Faculty view vs. manage:** view what overlaps their assignments; manage only what their assignments fully cover.
6. **Deactivate, don't delete.** Inactive items can't be newly chosen, but records that already use them keep working and stay editable. Deactivating a program doesn't lock out its students; deactivate the accounts for that.
7. **Codes are permanent** after creation. Admins can't demote or deactivate themselves.
8. **No self-registration or password-reset email.** Admins create accounts and reset passwords.
9. **Document filters match exactly** ("Semester 3" means documents aimed at semester 3). Without filters, students also see all-semester material.
10. **A chosen subject fills in its branch and semester.** Conflicting choices are rejected.
11. **Academic year is required** (`2025-26`). The form assumes the year starts in July.
12. **No in-place file replacement.** Upload the new version and archive the old one.
13. **Announcements** use the same audience rules as documents, plus "everyone" for admins. The body is plain text.
14. **The theme is saved per browser,** not per account, so it works before sign-in and needs no server call.

---

## Known limitations

- **Login throttling is in memory:** it resets on restart and isn't shared between processes, so run one worker or move it to Redis.
- **Search** is case-insensitive `LIKE` matching, fine for a college's volume but without relevance ranking.
- **No virus scanning** of uploads; add ClamAV (or similar) behind `FileStorage` for production.
- **No dedicated audit-log table.** Uploader, editor, archiver and author are recorded on each record.
- **Announcements** have no attachments, read receipts or notifications (push notifications are out of scope per the brief). Scheduled ones go live at request time, with no background job.
- **The theme** isn't synced across devices.
- **Upload parsing:** the multipart body is parsed before the role check runs. The size limit bounds the cost, and nginx's `client_max_body_size` adds a second limit in production.
- **Dev proxy and oversized uploads:** through the Vite dev proxy, an oversized upload that skips the form's size check shows as a 502 instead of 413 (the dev proxy reports early-closed connections that way). The real API, and nginx in production, return 413.
- **Harmless test warning:** a `StarletteDeprecationWarning` about `httpx` comes from the installed FastAPI/Starlette version.

---

## Milestone checklist

| # | Acceptance check | Evidence |
|---|---|---|
| **1** | A new developer can run frontend and backend from the README | Fresh-copy setup verified in Milestone 5 (see below); `scripts/setup.*` |
| | SQLite initialises through migrations; seed is repeatable | `test_migrations_*`, `test_seed_is_repeatable_without_duplicates`, `alembic check` |
| | Programs/branches modelled; BCA needs no branch | `test_bca_*`, `test_programs_branch_modes` |
| | Frontend reaches health and explains when the API is down | frontend tests "API cannot be reached", "proxy 5xx" |
| **2** | All roles sign in and see appropriate navigation | `test_auth.py`, frontend "Role-aware navigation", smoke test |
| | Passwords never stored or returned in plain text | `test_passwords_are_stored_as_argon2_hashes`, `test_no_endpoint_returns_password_fields` |
| | Unauthenticated users can't use protected APIs | route inventory: **every** non-public route returns 401 |
| | Students can't use admin/faculty actions; no self-change of role or scope | route inventory (403 on every staff/admin route), `test_users_cannot_change_role_or_scope_via_profile` |
| | Backend enforces scope | `test_scope_rules.py`, `test_listing_matches_the_central_scope_rules` |
| **3** | Faculty/admin upload within scope | `test_faculty_uploads_within_scope`, `test_admin_can_upload_anywhere`, smoke test |
| | Students list and download only their scope | `test_cse_student_sees_their_material_only`, `test_authorized_download`, smoke test |
| | No student changes; no faculty out-of-scope changes; admin all | `test_students_cannot_change_documents`, `test_faculty_cannot_manage_out_of_scope_documents` |
| | Guessed IDs and direct download URLs don't bypass checks | `test_guessed_ids_return_404_like_missing_documents`, smoke test |
| | Search and filters combine and return only allowed results | `test_search_and_filters_combine` |
| | Unsafe names, types, sizes and path tricks are rejected | `test_unsafe_filenames_*`, `test_content_must_match_*`, `test_oversized_*`, `test_fake_office_files_*` |
| **4** | Students see only their announcements; publishing rights enforced | `test_feed_matches_the_central_rules`, `test_faculty_cannot_publish_outside_scope` |
| | Admin adds/deactivates structure and users without breaking records | `test_admin_academics.py`, `test_existing_inactive_values_can_be_kept_*` |
| | Theme persists; System follows the OS | frontend "Theme" tests (including the real `index.html` script) |
| | Works on phone and desktop, keyboard accessible, clear focus | headless-browser check: 13 pages × 2 widths × 2 themes, no overflow, 3 px focus outline |
| **5** | Fresh setup migrates, seeds, starts both apps and completes the demo flows | fresh-copy run: install → migrate → seed → tests → `app.smoke` 15/15 |
| | Critical authorization tests cover roles, scopes and downloads | route inventory + the suites above |
| | Clear success/error feedback for upload, filters, edit/archive, announcements, theme | frontend tests for each flow, JSON errors, error boundary |
| | No secrets committed; example env files only | `.gitignore`, `.env.example` files, scan found no secrets; demo passwords absent from the production build |
| | README describes what works and what doesn't | this document |
