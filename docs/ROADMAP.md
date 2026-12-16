# Folio — Development Roadmap

## Vision

Folio is a spatial learning and knowledge workspace where documents become interactive environments.

The goal is to make learning materials easier to organize, explore, understand and connect.

Folio is initially being developed as a personal-use product, with the architecture kept extensible for future growth.

## Development Philosophy

- Build incrementally.
- Prioritize working features over unnecessary complexity.
- Keep the architecture simple and maintainable.
- Complete and test each phase before moving to the next.
- Avoid introducing dependencies without a clear reason.
- Keep the initial experience focused on PDF-based learning.

---

## Phase 1 — Project Foundation

**Objective:** Establish the Django application and its core structure.

### Planned work
- Initialize the Django project.
- Configure environment variables and settings.
- Configure PostgreSQL.
- Establish the Django application structure.
- Create initial database models.
- Configure static and media files.
- Create the base application layout.
- Build the library dashboard.
- Implement library creation and navigation.

### Completion criteria
- Folio runs locally.
- Database migrations work correctly.
- Users can create and view libraries.
- The application has a consistent base layout.
- The project structure is ready for future features.

---

## Phase 2 — Document Management and PDF Reading

**Objective:** Let authenticated users manage private PDF collections and read documents inside Folio.

### Planned work
- Upload PDFs into an owned library with server-side validation and metadata extraction.
- List, rename, replace, download, and delete library documents.
- Enforce authentication and library ownership for every document and file endpoint.
- Render PDFs in-browser with PDF.js, including page navigation, zoom, fit-to-width, text selection, and search.
- Provide responsive document-management and reader interfaces.
- Keep stored PDFs private behind authenticated file-serving views.

### Completion criteria
- Users can upload valid PDFs and receive clear feedback for invalid, corrupted, oversized, or password-protected files.
- Document metadata and file lifecycle operations work reliably.
- Users cannot view, download, change, or delete documents outside their owned libraries.
- The reader works on desktop and mobile without rendering pages in Konva.

---

## Phase 3 — Spatial Library Canvas

**Objective:** Transform libraries into interactive spatial workspaces.

### Planned work
- Present libraries as projects in a workspace-oriented overview with search, starred projects, activity metadata, and previews of actual canvas contents.
- Create persistent canvas state atomically with every new project; support empty canvases before document upload.
- Use a shared collapsible sidebar across authenticated project, document, reader, workspace, and account-settings pages.
- Unify marketing/product typography and icon treatment; support monochrome light and dark themes through the saved account preference.
- Integrate Konva.js for a spatial document canvas.
- Add dark/light account preferences and a responsive workspace.
- Support document selection, dragging, multi-selection, panning, zooming, and fit-to-view.
- Persist document positions, stacking order, and per-library camera state.
- Add PDF previews and open the existing PDF.js reader in a workspace overlay.

### Completion criteria
- Every project opens an independent persistent canvas, including when it has no documents.
- Project previews reflect persisted canvas contents.
- Authenticated product pages share responsive, collapsible navigation.
- Typography, icons, and black/white theme styling are consistent across marketing and product surfaces.
- A library opens into an interactive canvas.
- Documents can be arranged spatially.
- Canvas positions and camera state persist between visits.
- Users can open and close the PDF.js reader without losing their workspace.
- Theme preference is saved to the user's account.
- Ownership checks protect workspace and theme update endpoints.

---

## Phase 4 — Knowledge Foundations and Visualization

**Objective:** Let users preserve, connect, and visually explore source-grounded knowledge across their project documents.

### Phase 4A — Page and Passage References

**Objective:** Let users save precise, revisitable locations in private PDF documents as the source foundation for later knowledge connections.

#### Planned work
- Save page references and selected-text passage references from the PDF.js reader.
- Preserve page number, optional label, excerpt, creator, and available text offsets/page-relative selection bounds.
- List references in the reader and open them at the associated page, highlighting passages when their saved location is still valid.
- Enforce document/library ownership on reference reads and writes.
- Keep references visibly flagged for review after PDF replacement; remove them when the source document is deleted.
- Keep the compact reference interface usable in both themes and on mobile.

#### Completion criteria
- Users can save page or passage references and reopen them at the correct page.
- Passage excerpts and location information persist, with graceful fallback when exact highlighting is unavailable.
- Invalid pages, oversized excerpts, unauthorized access, document deletion, and PDF replacement have explicit, tested behavior.

**Status:** Implemented; automated coverage and final browser verification are tracked in `docs/IMPLEMENTATION.md`.

### Phase 4B — Manual Knowledge Connections

Build directly on the Phase 4A reference foundation. Connections are user-authored; do not generate AI relationships in this phase.

#### Planned work
- Connect page and passage references within the same project.
- Support related to, explains, contradicts, depends on, example of, extends, and causes relationships.
- Define symmetric versus directional types and prevent duplicate relationships.
- Let users add optional labels and explanations, inspect details, edit, delete, and navigate to either reference.
- Enforce project ownership, endpoint integrity, and graceful behavior when references are deleted or PDFs are replaced.
- Provide connection creation and management from the PDF reader, including when opened from the workspace.

#### Completion criteria
- Users can create, inspect, edit, delete, and navigate connections between page and passage references.
- Cross-project and cross-user relationships are rejected.
- Removing a connection preserves its documents and references.

**Status:** Implemented; automated coverage is tracked in `docs/IMPLEMENTATION.md`.

### Phase 4C — Visual Knowledge Connections

**Objective:** Show and manage Phase 4B reference relationships directly on each project's spatial canvas.

#### Planned work
- Draw reference connections in an SVG overlay above the existing Konva document workspace.
- Keep lines aligned during document movement, camera pan/zoom, workspace restoration, and resize without persisting redundant connector geometry.
- Use relationship labels, directional arrows, line patterns, and selection state to make relationship types discoverable in both themes.
- Let users select a connector, inspect both reference endpoints and excerpts, and navigate to either source.
- Show connected references from a selected document.
- Reuse the embedded reader and Phase 4B APIs for creating/editing relationships; synchronize changes back to the canvas without reloading it.

#### Completion criteria
- Saved connections are visible and selectable on the project canvas.
- Connectors remain aligned as documents and the camera move.
- Users can inspect and navigate both references and update or delete connections.
- Reader changes update the canvas, and desktop/mobile and dark/light themes remain usable.

**Status:** Implemented; see `docs/IMPLEMENTATION.md` for verification.

### Phase 4D — Knowledge Exploration

**Objective:** Help users discover, search, visualize, filter, and navigate their manually created project knowledge network without changing their saved canvas layout.

#### Planned work
- Provide an owner-protected project view of reference connections with search across document titles, reference labels and passages, connection labels, and explanations.
- Filter connections by relationship type and source or target document; sort by recent creation or update.
- Show project reference, connection, connected-document, and relationship-type statistics.
- Display an independent, keyboard-accessible knowledge map with document nodes, labeled relationship edges, and selectable detail panels.
- Focus the map on a document's direct connections or a selected reference's connections, and navigate back to the source documents and references.
- Keep exploration separate from and read-only with respect to the saved canvas arrangement.
- Provide useful empty states, pagination, responsive layouts, and both-theme support.

#### Completion criteria
- Users can search, filter, and browse saved connections and references in their project.
- Users can inspect the network, focus documents or references, and navigate to source content.
- Statistics reflect project data; unauthorized project access is rejected.
- Exploration does not change canvas positions or camera state.
- Large networks remain usable and exploration works on desktop and mobile in both themes.

**Status:** In progress; see `docs/IMPLEMENTATION.md` for verification.

### Phase 4E — AI Learning and Cross-Document Intelligence

#### Planned work
- Extract PDF text page by page.
- Preserve document and page references.
- Implement document-level AI chat.
- Implement library-level AI chat.
- Allow users to select pages from multiple documents.
- Support cross-document comparisons and explanations.
- Generate source-grounded answers.
- Implement clickable document and page citations.

#### Completion criteria
- AI can answer questions about individual PDFs and across a library.
- Users can compare selected pages from different documents.
- Answers reference the correct source documents and pages.
- Citations navigate to the relevant page.

---

## Phase 4F — Page-Level Canvas and Multi-Format Documents

**Objective:** Let users place selected PDF pages on the canvas and create manual relationships between those page objects, then extend the same document/reference architecture to images and Office formats.

### Staged delivery
- **Stage 1 — PDF page cards and direct canvas linking:** Complete. Select one or more pages from the reader, add persistent page-reference cards idempotently, connect selected cards through the existing `CanvasConnection` API, and resolve connection endpoints to page cards with document-card fallback. Preserve document positions and keep Knowledge Map data backed by the existing reference/connection records.
- **Stage 2 — Images:** Complete in code and covered by focused automated tests. Support PNG, JPG, JPEG, and WEBP uploads, protected originals and generated thumbnails, image-level and normalized region references, canvas cards, resizing, and relationships through the shared reference/connection system.
- **Stage 3 — DOCX/PPTX:** Complete in code and covered by automated conversion-pipeline tests. Originals are preserved; Office uploads are queued for revision-bound PDF preview generation by the `process_office_documents` management command. Deployment requires LibreOffice and a scheduled command. Actual LibreOffice conversion is not verified in the current development environment because LibreOffice is unavailable.

### Completion criteria
- Each stage is implemented and tested before the next begins.
- Existing PDF references, connections, permissions, and saved canvas layouts remain intact.
- Page-card creation is idempotent and deleting a card does not delete its reference or relationships.

**Status:** All three stages are implemented. Stage 1 has authenticated desktop/mobile browser verification. Stages 2–3 have automated integration coverage; real Office conversion and authenticated Stage 2–3 browser checks remain deployment/environment validation items, recorded in `docs/IMPLEMENTATION.md`.

---

## Phase 5 — Product Polish and Extended Canvas Tools

**Objective:** Refine Folio's knowledge workspace and add carefully scoped canvas tools after the reference-connection foundation is verified.

### Planned work
- Improve annotations and notes where needed.
- Improve loading states and error handling.
- Improve responsiveness and usability.
- Address issues discovered through actual personal use.

### Completion criteria
- Users can save meaningful relationships between pages.
- Connections remain accessible.
- The core learning workflow is reliable.
- Folio is usable for everyday study.

---

## Outside Initial Scope

The following are intentionally excluded from the initial development:

- Subscription and billing systems.
- Team collaboration.
- Public document sharing.
- Mobile applications.
- Voice tutoring.
- Flashcards and automatic quizzes.
- Autonomous AI agents.
- Complex automatic concept mapping.
- Support for every document format.

These can be reconsidered after the core product is working.

## Current Status

| Phase | Status |
|---|---|
| Phase 1 — Project Foundation | Implemented |
| Phase 2 — Document Management and PDF Reading | Implemented |
| Phase 3 — Spatial Canvas | In progress |
| Phase 4A — Page and Passage References | Implemented |
| Phase 4B — Manual Knowledge Connections | Implemented |
| Phase 4C — Visual Knowledge Connections | Implemented |
| Phase 4D — Knowledge Exploration | In progress |
| Phase 4E — AI Intelligence | Not started |
| Phase 4F — Page-Level Canvas and Multi-Format Documents | Stages 1–3 implemented; Stage 1 browser-verified; Stages 2–3 automated-tested, with host/browser verification outstanding |
| Phase 5 — Product Polish and Extended Canvas Tools | Not started |

**Current focus:** Complete and verify Phase 4D knowledge exploration. Relationships remain user-created; AI-generated relationships are not part of this phase.