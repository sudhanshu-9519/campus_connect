# Campus Connection — Claude Code Project Brief

Build a responsive college management web app called **Campus Connection**. It should bring students, faculty, and administrators together and provide a secure, searchable library for academic files such as previous-year question papers (PYQs), datesheets, syllabi, notes, assignments, and notices.

This file is the project brief and milestone plan. Implement one milestone at a time, keep the application runnable at each milestone, and update the README with setup and progress notes. Do not claim a milestone is complete until its acceptance checks pass.

## Product goals

- Provide role-based accounts for **Admin**, **Faculty**, and **Student**.
- Organize users and documents by **program/course**, **branch or specialization where applicable**, **semester**, and optionally **subject**.
- Initially support **B.Tech**, **MBA**, and **BCA**. B.Tech can have branches; MBA can have specializations if configured; BCA should not require branches. An administrator must be able to configure the available academic structure.
- Give each user access only to documents authorized for their course and branch/specialization.
- Allow authorized users to download files. Only admins and faculty can create or edit official academic files; students have read/download access only.
- Provide search, useful filters, sorting, and Light, Dark, and System themes.
- Keep the first release achievable as a student project. Use sensible defaults and avoid implementing unrelated enterprise features.

## Recommended technology

- **Frontend:** React, TypeScript, and Vite; React Router for navigation; a small, consistent CSS/design system (CSS modules or plain CSS are fine).
- **Backend:** Python 3 with FastAPI and Pydantic.
- **Database:** SQLite for local development and the project demo, using SQLAlchemy 2. Keep database configuration isolated so another database can be substituted later.
- **Schema changes:** Alembic migrations.
- **Authentication:** secure password hashing (Argon2 or bcrypt) and server-validated sessions or short-lived access tokens with a safe refresh strategy. Never store plain-text passwords.
- **File handling:** store uploaded files on the server in a configured local uploads directory for development; store file metadata and access scope in SQLite. Keep file storage behind a small service boundary so object storage can be added later. Do not put file bytes in SQLite.
- **Validation:** backend request validation with Pydantic; frontend form validation for usability. Enforce permissions on the backend for every read, edit, delete, and download operation.
- **Testing:** use pytest for backend tests and Vitest/React Testing Library for essential frontend behavior. Add tests as part of each milestone, especially for authorization rules.

Keep the frontend and backend in one repository, for example:

```text
campus-connection/
  frontend/
  backend/
  README.md
  CAMPUS_CONNECTION_CLAUDE.md
```

## Roles and permission rules

### Admin

- Manage users, roles, academic programs, branches/specializations, semesters, and subjects.
- View and manage all documents and announcements.
- Create, edit, publish, archive, or remove documents and announcements.

### Faculty

- View documents in their assigned program/branch/specialization and teaching scopes.
- Upload documents and edit/archive only materials they are authorized to manage. The initial implementation may let faculty manage materials in their assigned scope; keep this rule explicit and centralized.
- Create announcements for their assigned scope.

### Student

- View and download documents and announcements available to their assigned program/branch/specialization and semester scope.
- Cannot upload, edit, replace, publish, archive, or delete official documents.

### Authorization requirements

- Treat the server as the source of truth. Hiding a button in React is not authorization.
- Check access for document listings, document details, file downloads, edits, and deletes. A user must not gain access by guessing an ID or calling an API directly.
- Define scope matching clearly: a document can target an entire program, a specific branch/specialization, and optionally a semester/subject. Broader program-wide materials can be available to all eligible users in that program.
- Avoid exposing filesystem paths. Validate file names and types, generate storage names, enforce a configurable size limit, and prevent path traversal.
- Record uploader and timestamps. Prefer archive/soft-delete for published academic documents so accidental removal is recoverable.

## Core data model

Design and document the schema before implementing the API. Include at least:

- User: name, email or username, password hash, role, active state, academic scope, created/updated timestamps.
- Program: name and code (B.Tech, MBA, BCA).
- Branch/specialization: name, code, program relationship, active state; optional for programs that do not use one.
- Semester and Subject: linked to the appropriate program and, where needed, branch/specialization.
- Document: title, description, category, original filename, generated storage key, MIME type, size, academic year, semester/subject where relevant, program and optional branch/specialization scope, uploader, status, timestamps.
- Announcement: title, body, author, audience scope, publish/expiry dates, status, timestamps.
- Optional audit record for important admin and faculty changes.

Use foreign keys and indexes for common filters. Do not duplicate branch names as free text on every user/document when a relationship is appropriate.

## Main user experience

- A clean responsive dashboard with navigation appropriate to each role.
- Login and a clear account/profile view showing the user’s assigned academic scope.
- A document library with search and filters for category, program, branch/specialization, semester, subject, academic year, and file type where relevant. Users should only see filter choices and results they are permitted to access.
- Sort by newest/oldest and make empty states, loading states, and errors understandable.
- Document detail/download action with useful metadata and uploader/date.
- Faculty/admin upload form with title, category, academic scope, academic year, optional semester/subject, description, and file selection. Validate before upload and show progress/result.
- Admin screens for managing users and the academic structure. Keep these usable but appropriately scoped for a project demo.
- Announcement feed with audience targeting and expiry/publish status.
- Theme setting with **Light**, **Dark**, and **System**. Persist the explicit user choice and follow the operating-system preference when System is selected. Avoid flashes of the wrong theme on load where practical.
- Accessible labels, keyboard operation, clear focus states, and readable contrast.

## Five milestones

### Milestone 1 — Project foundation and academic structure

**Build:** repository layout, React/Vite/TypeScript frontend, FastAPI backend, SQLite/SQLAlchemy setup, Alembic, environment/config handling, initial schema for users/programs/branches/semesters/subjects, seed data for B.Tech/MBA/BCA, and a basic responsive app shell.

**Deliverables:** setup instructions, database initialization/migration, development seed command, health endpoint, navigation shell, initial dashboard placeholder, and documented schema/role assumptions.

**Acceptance checks:**

- A new developer can follow the README to run frontend and backend locally.
- SQLite initializes through migrations; seed data is repeatable and does not create duplicates.
- Programs and optional branch/specialization relationships are represented without requiring a branch for BCA.
- Frontend can reach the backend health endpoint and shows a useful error if the API is unavailable.

### Milestone 2 — Authentication, roles, and scoped access

**Build:** login/logout, secure password hashing, user profile, role checks, and academic scope assignment. Add admin user management sufficient to create demo users and assign roles/program/branch/semester. Add centralized backend authorization helpers/dependencies.

**Deliverables:** role-aware navigation, demo account/seed approach documented for local use, protected backend routes, and initial authorization tests.

**Acceptance checks:**

- Admin, faculty, and student accounts can sign in and see appropriate navigation.
- Passwords are never stored or returned in plain text.
- Unauthenticated users cannot access protected APIs.
- Tests prove that students cannot access admin/faculty-only actions and that users cannot change their own role or academic scope through profile updates.
- Backend checks scope access; frontend-only checks are not relied on.

### Milestone 3 — Academic document library and downloads

**Build:** upload, list, detail, edit, archive, and authorized download flows for PYQs, datesheets, syllabi, notes, assignments, notices, and other files. Implement metadata, safe local file storage, file validation, scope checks, and filter/search/sort APIs and screens.

**Deliverables:** usable document library, faculty/admin upload form, student read/download experience, sample documents or clearly labeled demo data, and tests for permissions and filtering.

**Acceptance checks:**

- Faculty/admin can upload a valid file with required metadata in their permitted scope.
- Students can list and download only documents matching their assigned academic scope.
- A student cannot upload/edit/archive/delete; a faculty member cannot manage an out-of-scope document; an admin can manage all scopes.
- Guessed document IDs and direct download URLs do not bypass authorization.
- Search and filters work together and return only authorized results.
- Unsafe filenames, disallowed file types, oversized files, and path traversal attempts are rejected safely.

### Milestone 4 — Announcements, administration, and themes

**Build:** scoped announcement feed and publishing controls; complete the admin screens for users and academic structure; add persistent Light/Dark/System theme selection; improve responsive and accessible UI states.

**Deliverables:** announcement creation/listing/expiry behavior, admin tools for academic structures, theme selector in profile/settings, consistent polished interface.

**Acceptance checks:**

- Students see only announcements intended for their scope; faculty/admin publishing rights are enforced by the API.
- Admin can add/deactivate programs, branches/specializations, semesters, subjects, and users without breaking existing records.
- Theme choice persists after reload; System follows the OS preference.
- Primary flows work at narrow mobile and desktop widths, with keyboard-accessible controls and clear focus states.

### Milestone 5 — Hardening, verification, and demo readiness

**Build:** review security and error handling, finish tests for critical flows, add demo seed content/accounts, improve setup and user documentation, and provide a repeatable local demo workflow. Fix issues found during the review.

**Deliverables:** final README with architecture, setup, migrations, demo accounts, feature walkthrough, file storage location/configuration, known limitations, and deployment notes; clean demo dataset; final milestone checklist.

**Acceptance checks:**

- A fresh local setup can run migrations, seed data, start both apps, and complete the demo flows.
- Critical authorization tests cover role and academic scope boundaries, including document downloads.
- Upload, filtering, editing/archiving, announcements, and theme flows have clear success/error feedback.
- No secrets are committed; local config uses an example environment file.
- README accurately describes what works and what remains a limitation.

## Working instructions for Claude Code

1. Start by inspecting the repository and this brief. If the repository already contains work, preserve it and adapt rather than replacing it blindly.
2. State a short plan for the current milestone, then implement that milestone only. Do not silently skip ahead.
3. Before making assumptions that affect authorization or data visibility, record the assumption in the README or ask the project owner if it cannot be safely inferred.
4. Keep secrets out of source control. Provide `.env.example` with placeholders only.
5. Use migrations for schema changes and keep seed data deterministic.
6. Add/update tests for each milestone, run the relevant checks, and report the exact commands and results. Fix failures introduced by the work.
7. Review API authorization separately for list, detail, mutation, and file download routes.
8. At the end of each milestone, summarize changed areas, how to run the app, checks performed, and any remaining issues. Wait for the user to request the next milestone before continuing.

## Initial scope limits

Unless requested later, keep these out of the first project release: fee payments, attendance tracking, grade/transcript systems, private chat, parent accounts, push notifications, native mobile apps, and production-scale institutional integrations. The app is a web application; it should work well on phones through responsive layouts.
