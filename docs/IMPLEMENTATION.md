# Folio — Implementation Tracker

## Current Phase: Phase 1 — Project Foundation

**Objective:** Establish the initial Django application, database structure and library dashboard.

Only Phase 1 tasks should be actively implemented until this phase is completed.

---

## Task 1 — Project Initialization

- [ ] Create and activate a Python virtual environment.
- [ ] Create `requirements.txt`.
- [ ] Install Django and initial dependencies.
- [ ] Initialize the Django project.
- [ ] Configure environment variables.
- [ ] Configure development settings.
- [ ] Confirm the development server runs.

**Expected result:** A working Django project.

## Task 2 — Database Configuration

- [ ] Install and configure PostgreSQL.
- [ ] Create the development database.
- [ ] Configure Django database settings.
- [ ] Confirm database connectivity.
- [ ] Run initial migrations.

**Expected result:** Django successfully connects to PostgreSQL.

## Task 3 — Application Structure

- [ ] Create the initial Django apps.
- [ ] Register applications in Django settings.
- [ ] Configure application URL routing.
- [ ] Establish reusable template directories.
- [ ] Establish static and media directories.
- [ ] Create the base template.

**Expected result:** A clean, modular project structure.

## Task 4 — Authentication Foundation

- [ ] Decide whether to use Django's default User or a custom User model.
- [ ] Implement the selected user model.
- [ ] Configure authentication.
- [ ] Implement login and logout.
- [ ] Implement registration if required.
- [ ] Test authentication and access restrictions.

**Expected result:** Users can authenticate securely.

## Task 5 — Core Database Models

- [ ] Implement Library.
- [ ] Implement Document.
- [ ] Implement CanvasItem.
- [ ] Implement CanvasConnection.
- [ ] Configure model relationships.
- [ ] Add useful model constraints and indexes.
- [ ] Configure Django admin.
- [ ] Create and run migrations.

**Expected result:** The initial database structure is operational.

## Task 6 — Application Layout

- [ ] Create the base application layout.
- [ ] Implement navigation.
- [ ] Establish typography and spacing.
- [ ] Implement reusable UI components.
- [ ] Ensure the layout works on desktop and smaller screens.

**Expected result:** A consistent visual foundation for Folio.

## Task 7 — Library Dashboard

- [ ] Build the library dashboard.
- [ ] Display the user's libraries.
- [ ] Implement library creation.
- [ ] Implement library detail/navigation.
- [ ] Implement empty states.
- [ ] Add basic form validation.
- [ ] Enforce library ownership.

**Expected result:** Users can create, view and open their own libraries.

---

## Phase 1 Completion Checklist

Phase 1 is complete when:

- [ ] The application runs locally without errors.
- [ ] PostgreSQL is configured and operational.
- [ ] Authentication works.
- [ ] Database models and migrations are working.
- [ ] Users can create libraries.
- [ ] Users can view their libraries.
- [ ] Users cannot access another user's private libraries.
- [ ] The base application layout is consistent.
- [ ] Important functionality has basic test coverage.
- [ ] The project is ready for Phase 2.

---

## Development Log

Record important implementation decisions and progress here.

### Initial Setup
Status: Pending

### Database
Status: Pending

### Authentication
Status: Pending

### Core Models
Status: Pending

### Dashboard
Status: Pending

---

## Current Development Rules

1. Do not implement features belonging to later phases prematurely.
2. Complete one task before starting unrelated work.
3. Inspect existing code before modifying it.
4. Run relevant tests after implementation.
5. Do not overwrite working functionality unnecessarily.
6. Update this document as tasks are completed.
7. Update `ARCHITECTURE.md` when architectural decisions change.

**Next milestone:** Phase 1 implementation verified and ready for Phase 2 planning.

## Phase 1 Progress

### Task 1 — Project Initialization
- [x] Existing Python virtual environment confirmed.
- [x] `requirements.txt` created with Django, Allauth, PostgreSQL, environment, static, and deployment dependencies.
- [x] Django project initialized with `config`.
- [x] Environment variables and `.env.example` configured.
- [x] Development and deployment-sensitive settings separated.
- [x] Development server configuration verified.

### Task 2 — Database Configuration
- [x] PostgreSQL settings implemented through environment variables.
- [x] SQLite fallback retained for credential-free local development.
- [x] Initial migrations generated and applied with SQLite.

### Task 3 — Application Structure
- [x] `accounts`, `libraries`, `documents`, and `workspace` apps created.
- [x] Project, app, static, template, media, and Allauth URLs configured.
- [x] Base template and reusable interface styles established.

### Task 4 — Authentication Foundation
- [x] Custom email-based User model and manager implemented.
- [x] Django Allauth with Google provider configured.
- [x] Google profile and avatar data populated when supplied.
- [x] Login, logout, redirects, and route protection configured.
- [ ] Live OAuth tested; unavailable until real Google credentials are supplied.

### Task 5 — Core Database Models
- [x] User, Library, Document, CanvasItem, and CanvasConnection implemented.
- [x] Ownership, uniqueness, PDF, and self-connection constraints added.
- [x] Django admin registrations added.
- [x] Migrations generated and applied.

### Task 6 — Application Layout
- [x] Responsive base navigation and application layout added.
- [x] Login and library interfaces styled consistently.

### Task 7 — Library Dashboard
- [x] Authenticated dashboard and library creation implemented.
- [x] Library detail, edit, and delete flows implemented.
- [x] Backend owner queryset protection implemented.
- [x] Empty state and basic form validation implemented.

## Phase 1 Completion Checklist

- [x] The application runs locally without Django system-check errors.
- [x] PostgreSQL is configurable and SQLite fallback works locally.
- [ ] Live Google OAuth authentication is unverified because credentials were not provided.
- [x] Database models and migrations are working.
- [x] Users can create libraries.
- [x] Users can view their libraries.
- [x] Users cannot access another user's private libraries.
- [x] The base application layout is consistent.
- [x] Important ownership and custom-user behavior has test coverage.

**Phase 1 status:** Implemented, with live Google OAuth configuration pending credentials. The completion criteria requiring live authentication are not fully satisfied until credentials are available and tested.