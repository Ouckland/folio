# Folio — Implementation Tracker

## Current Phase: Phase 4D — Knowledge Exploration

**Objective:** Let users discover, search, filter, visualize, and navigate their project-scoped references and manual connections without changing their saved canvas layout.

Phase 1, Phase 2, Phase 4A, Phase 4B, and Phase 4C are implemented. Phase 3's core workspace is in place; some final signed-in browser verification remains outstanding. Phase 4D adds an owner-protected project Knowledge Map, independent of the persistent canvas.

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

**Next milestone:** Complete Phase 4C automated and interactive desktop/mobile verification.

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

## Phase 2 — Document Management and PDF Reading

### Upload and metadata
- [x] Add server-side PDF extension, signature, parser, encryption, and size validation.
- [x] Save a default filename-derived title, original filename, byte size, page count, upload date, and processing status.
- [x] Keep upload validation in forms and PDF parsing/file lifecycle helpers in `documents`.
- [x] Add `MAX_PDF_UPLOAD_SIZE_MB` (default: 25 MB) to settings and `.env.example`.
- [x] Add a database migration for document page counts.

### Document management and ownership
- [x] List only documents in an authenticated user's owned library.
- [x] Support rename, validated PDF replacement, owned download, and delete with stored-file cleanup.
- [x] Protect reader and PDF-file routes with authentication and library ownership checks.
- [x] Remove Django's public debug media route so stored PDFs are served only through protected views.
- [x] Add upload progress and validation feedback, empty states, metadata, and processing status.

### PDF reader
- [x] Integrate pinned PDF.js 4.10.38 for page rendering.
- [x] Add page navigation, zoom, fit-to-width, selectable text, and document search.
- [x] Fit pages to the viewport by default and adapt to mobile widths.
- [x] Verify the reader and document-management pages in desktop and mobile browsers.

### Tests and completion checks
- [x] Cover upload, invalid/corrupt/encrypted/oversized PDF rejection, listing metadata, and file lifecycle.
- [x] Cover login requirements, cross-user access, owned-library enforcement, and protected reader/file/download routes.
- [x] Run Django system checks, migration checks, and the full project test suite.
- [x] Complete desktop and mobile browser verification.

### Phase 2 implementation notes
- PDF parsing is synchronous and uses the existing `pypdf` dependency; no background worker was introduced.
- PDF.js and its worker are loaded as pinned ES modules from cdnjs; PDF content remains served by Folio.
- Local media storage remains under `MEDIA_ROOT`; deployers must not expose that directory as a public static/media URL.
- Deleting a library also removes the stored PDFs for its cascaded documents.
- No Konva canvas or spatial-workspace interactions were added.

## Phase 3 — Spatial Library Canvas

### Workspace and persistence
- [x] Route owned library details into a responsive Konva.js workspace.
- [x] Represent each library PDF as a selectable, draggable canvas object with a PDF.js first-page preview.
- [x] Support multi-selection, group dragging, keyboard shortcuts, panning, zooming, fit-to-view, and reset.
- [x] Persist document positions, stacking order, and camera position/zoom per library.
- [x] Validate workspace updates, cap request size, and enforce authentication and library ownership.

### Theme and reader integration
- [x] Add an account-level dark/light theme preference with server-side validation and CSRF protection.
- [x] Add an embedded reader overlay that uses the existing PDF.js route and can return to the canvas.
- [x] Keep Konva responsible for document objects only; PDF.js continues to render the PDF pages.
- [ ] Verify desktop/mobile interaction, theme propagation, persistence after browser reload, and reader overlay behavior.

### Outstanding Phase 3 scope
- [ ] Add interactive document-to-document connections (the existing model is only a foundation).
- [ ] Complete browser verification and resolve any issues found.

### Phase 3 environment and dependencies
- No new environment variables are required.
- Konva.js 9.3.18 is loaded from jsDelivr; PDF.js 4.10.38 is loaded from cdnjs. The browser needs network access to both CDNs.

### Phase 3 project workspace and visual system
- [x] Present `Library` as the product-facing Project model; retain existing ownership and avoid a duplicate project model.
- [x] Create `WorkspaceState` transactionally when a project is created, including for empty canvases.
- [x] Build a responsive project overview with search, starred filters, recent projects, canvas-content previews, document counts, and activity dates.
- [x] Reuse persisted document canvas positions to render project previews.
- [x] Add a shared, collapsible sidebar shell to authenticated project, document, reader, workspace, and account-settings pages.
- [x] Keep the richer project-dashboard navigation and filters while ensuring the theme toggle has one active control.
- [x] Unify fonts with DM Serif Display, Manrope, and DM Mono tokens; use local inline Lucide-style SVG icons without a new dependency.
- [x] Replace warm/colored accents with a monochrome black, white, and gray palette across marketing, authentication, library, workspace, and document styles.
- [x] Apply the shared sidebar as a desktop-collapsible rail and mobile navigation drawer; preserve standalone public and embedded-reader layouts.
- [x] Add focused tests for shell rendering, theme endpoints, project ownership, workspace state, and allauth account pages.
- [ ] Complete signed-in browser checks of sidebar collapse/drawer, theme save/restore, project creation, and workspace reader integration at desktop and mobile sizes.

### Remaining Phase 3 work
- [ ] Add canvas-item connection controls and visualization (distinct from Phase 4B reference relationships).
- [ ] Run the final full-suite and migration checks after the UI changes.
- [ ] Complete signed-in browser verification; public marketing layout and mobile navigation have been checked, but the authenticated shell still needs direct browser interaction checks.

## Phase 4A — Page and Passage References

### Data and integrity
- [x] Add `DocumentReference` for page and passage references, storing the source document, creator, page, optional label, excerpt, location data, revision, and creation time.
- [x] Derive project ownership from the referenced `Document` instead of adding a duplicate library relationship.
- [x] Increment `Document.file_revision` on successful replacement and identify references from previous revisions as needing review.
- [x] Cascade references on document deletion.
- [x] Validate page bounds, reference kind, selected-text length, and location payload server-side.

### Reader and navigation
- [x] Add an accessible contextual composer for page and selected-passage references.
- [x] Capture PDF.js text-item offsets and normalized page-relative selection geometry where available.
- [x] List saved references in the reader and link to that list from document actions.
- [x] Open references at their saved page, attempt passage highlighting, and retain an excerpt fallback.
- [x] Show replacement warnings and preserve old excerpts rather than silently treating them as content in the replacement PDF.
- [x] Keep document ownership checks on reference creation and navigation.

### Verification
- [x] Test page/passage creation, persistence, route rendering, invalid pages/locations/text, access control, replacement staleness, and deletion cascades.
- [x] Run focused document/reference tests, Django system checks, migration checks, and JavaScript syntax validation.
- [x] Run the complete project test suite and verify passage selection, reference creation/navigation, and responsive reader layout at desktop and mobile sizes.
- No new dependencies or environment variables are required.

## Phase 4B — Manual Knowledge Connections

### Data and integrity
- [x] Extend `CanvasConnection` to support either existing canvas-item links or two `DocumentReference` endpoints, without introducing a second connection model.
- [x] Store relationship type, optional label and explanation, creator, and update timestamp.
- [x] Enforce endpoint-mode, self-connection, duplicate, and same-project validation; cascade connections when an endpoint reference is deleted.
- [x] Normalize symmetric `related_to` and `contradicts` endpoints; retain source-to-target direction for the other relationship types.

### Workflow and access
- [x] Add project-owner-scoped create, detail, update, and delete APIs with CSRF protection.
- [x] Add reader workflows for creating, inspecting, editing, and deleting connections, including inside the workspace reader overlay.
- [x] Show both source and target documents, excerpts, creation metadata, and navigation links; keep stale references visibly flagged after PDF replacement.
- [x] Preserve underlying references and documents when a connection is deleted.

### Verification
- [x] Test page, passage, and mixed reference connections; relationship types; symmetric duplicate prevention; edits/deletion; cross-project and cross-user access; CSRF; reference deletion; and legacy canvas-item links.
- [x] Run the full project suite, Django checks, migration checks, and JavaScript syntax validation.
- [x] Complete interactive desktop/mobile browser verification of connection creation, edit, delete, and reference navigation; confirm no horizontal overflow at 390px.
- No new dependencies or environment variables are required.

## Phase 4C — Visual Knowledge Connections

### Canvas rendering and interaction
- [x] Serialize only same-project reference connections with their current document canvas endpoints.
- [x] Add an SVG overlay that follows the Konva camera transform without persisting redundant connector coordinates.
- [x] Render relationship labels, directional arrows, distinct line patterns, keyboard focus, and selectable hit targets.
- [x] Update affected connectors as documents move and update the overlay transform during pan, zoom, and resize.
- [x] Inspect connection endpoints, excerpts, stale-reference warnings, explanation, creation metadata, and navigation in the canvas inspector.
- [x] Show connected references in a selected document's inspector.
- [x] Reuse the embedded PDF reader for connection creation/editing and synchronize create, update, and delete events without reloading the canvas.
- [x] Verify desktop/mobile interaction, camera alignment/restoration, both themes, and multiple-connection rendering in a browser.

### Verification
- [x] Add focused workspace payload coverage for serialized reference connections and their canvas endpoints.
- [x] Run the full project suite, Django checks, migration checks, and JavaScript syntax validation after Phase 4C changes.
- [x] Verify selection, drag updates, camera alignment, reader synchronization, deletion, and responsive use in the browser.
- No new dependencies or environment variables are required.

## Phase 4D — Knowledge Exploration

### Connection discovery and search
- [x] Add an owner-protected project Knowledge Map route and link to it from the project canvas.
- [x] List project connections and references with pagination and recent-created/recent-updated sorting.
- [x] Search document titles, reference labels and passage excerpts, connection labels, and explanations.
- [x] Filter connections by relationship type and source/target document, validating filter values against the owned project.
- [x] Show counts for project references, connections, connected documents, relationship types, and most-connected documents.
- [x] Provide distinct empty states for projects without references, projects without connections, and filters with no matches.

### Independent map and navigation
- [x] Render a separate SVG document network with labeled, selectable relationship edges and directional arrows.
- [x] Support keyboard selection, connection details, source/target reference navigation, and document reader navigation.
- [x] Focus on a document's direct connections or a selected reference's connections, with a reset-to-full-map action.
- [x] Keep graph rendering read-only and independent of persisted canvas positions and camera state.
- [x] Add responsive styling using shared Folio theme tokens and relationship line patterns.

### Verification
- [x] Add tests for listing, project statistics, relationship/source/target filters, connection and reference search, invalid filters, ownership, and a 47-connection network.
- [x] Run workspace tests and JavaScript syntax validation.
- [x] Run the complete project test suite (73 tests), Django system checks, and migration checks.
- [ ] Verify the Knowledge Map in desktop and mobile browsers in both themes, including filtering, focus/reset, and reference/document navigation.
- Targeted Knowledge Map checks were completed during Phase 4F Stage 1 verification; the broader theme, filtering, focus/reset, and reference/document navigation matrix remains outstanding.
- No new dependencies or environment variables are required.

## Phase 4F — Page-Level Canvas and Multi-Format Documents

### Stage 1 — PDF page cards and direct canvas linking
- [x] Add persistent page-reference canvas items with a reference foreign key, uniqueness/type constraints, and ownership checks.
- [x] Allow selecting one or more PDF pages in the reader and adding them to the canvas without duplicating current-revision references or cards.
- [x] Render page-specific PDF previews and persist page-card positions without changing existing document positions.
- [x] Support direct connections between two selected page cards using the existing `CanvasConnection` API.
- [x] Resolve connection endpoints to represented page cards, with containing-document cards as fallback; keep new links visible in the Knowledge Map.
- [x] Ensure removing a page card preserves its reference and relationships.
- [x] Run the complete test suite (81 tests), Django system check, migration check, Python syntax checks, and JavaScript syntax checks.
- [x] Verify page selection and direct linking in authenticated desktop/mobile browsers and both themes; confirm no mobile horizontal overflow.

#### Authenticated browser verification — 2026-12-16
- Used the normal email-code sign-in flow with temporary QA accounts and synthetic PDFs; no authentication or production permissions were changed.
- On desktop, added one page and multiple pages, repeated the same selection without duplicates, refreshed to confirm cards/positions persisted, and created directional and symmetric relationships. Opposite-direction `explains` links retained directionality; `related_to` rendered symmetrically; a duplicate symmetric link returned the expected 409 without adding a connection.
- Moved a connected card and confirmed its SVG connectors followed it and its position persisted after refresh. Opened a page card at its exact PDF page. Removing a card preserved its reference and relationships, which remained visible in the Knowledge Map.
- Replaced the four-page source with a two-page PDF. All four saved references were marked stale; opening the old page-4 reference clamped to page 2 with a stale-reference notice, and the Knowledge Map retained the references and relationships.
- At 390×844, added page 4 idempotently and verified a page-card relationship. Testing exposed a mobile selection defect: the details sheet obscured other cards, and closing it cleared the first selection. Fixed the close action to preserve selection and enabled touch selection of up to two reference cards; re-tested selecting page 4, closing details, selecting page 2, and opening the correct connection dialog in both themes.
- Confirmed mobile workspace/Knowledge Map had no horizontal overflow. A second authenticated user received 404 for the first user's project, documents, reader, Knowledge Map, and connection detail; method-only endpoints returned 405 for GET. A same-user second project remained empty, and a cross-project page-card creation probe returned 404 without exposing content.
- Browser audit found no uncaught JavaScript errors or console errors during successful workflows. The only `requestfailed` events during normal canvas loads were PDF.js preview cancellations (`net::ERR_ABORTED`) after the protected PDF endpoint had responded 200; intentional negative probes produced expected 409/404/405 responses. No normal asset or application request returned an error status.
- Re-ran the complete suite after the mobile fix: 81 tests passed. Django system and migration checks passed; workspace JavaScript syntax validation passed.

### Stage 2 — Image documents
- [x] Validate PNG, JPG/JPEG, and WEBP uploads by file content, configured byte limit, image dimensions, and total pixel count; generate bounded WEBP thumbnails.
- [x] Keep originals and thumbnails behind ownership-checked routes; preserve and clean generated files on replacement/deletion.
- [x] Add whole-image and normalized image-region references, source navigation, canvas cards, resizing, idempotent image-card insertion, and shared reference relationships.
- [x] Integrate image references into the Knowledge Map and preserve references/connections when removing their canvas cards.
- [x] Add focused automated coverage for upload, thumbnail, private delivery, region validation, card idempotency, and reference retention.

### Stage 3 — DOCX/PPTX documents
- [x] Validate DOCX/PPTX ZIP structure and configured file limits; retain the uploaded original and queue preview processing.
- [x] Add a scheduled management command to convert with isolated headless LibreOffice profiles, enforce time/output limits, validate PDF derivatives, and recover interrupted jobs.
- [x] Bind derivatives to the source revision, reject stale conversion results, expose protected PDF previews, and retain original downloads.
- [x] Support page/slide references, reader navigation, canvas cards, relationships, and Knowledge Map labels.
- [x] Add focused automated coverage for PPTX preview/page-card integration, Office failure reporting, and stale-result rejection.
- [ ] Verify real DOCX and PPTX conversion on a deployment host with LibreOffice installed and configured. LibreOffice is unavailable in the current development environment.

#### Current automated verification
- `.\.venv\Scripts\python.exe manage.py test`: 89 tests passed.
- `manage.py check` and `manage.py makemigrations --check --dry-run` passed; `git diff --check` passed.
- `node --check` passed for the image reader, Office processing, PDF reader, canvas, and Knowledge Map modules.
- Pylance syntax checks passed for the new handlers, preview processor, management command, services, views, and tests.
- No authenticated image/Office browser verification was performed in this environment.
- LibreOffice is not installed or on PATH, so actual DOCX/PPTX conversion remains to be verified on a host with LibreOffice configured.