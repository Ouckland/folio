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
- Integrate Konva.js.
- Build the infinite canvas experience.
- Implement canvas panning and zooming.
- Represent documents as visual objects.
- Support dragging and positioning documents.
- Persist document positions.
- Implement basic connections between documents.
- Restore canvas state when reopening a library.

### Completion criteria
- A library opens into an interactive canvas.
- Documents can be arranged spatially.
- Canvas positions persist between sessions.
- Users can navigate around the workspace smoothly.

---

## Phase 4 — AI Learning and Cross-Document Intelligence

**Objective:** Enable contextual AI understanding of learning materials.

### Planned work
- Extract PDF text page by page.
- Preserve document and page references.
- Implement document-level AI chat.
- Implement library-level AI chat.
- Allow users to select pages from multiple documents.
- Support cross-document comparisons and explanations.
- Generate source-grounded answers.
- Implement clickable document and page citations.

### Completion criteria
- AI can answer questions about individual PDFs.
- AI can answer questions across a library.
- Users can compare selected pages from different documents.
- Answers reference the correct source documents and pages.
- Citations navigate to the relevant page.

---

## Phase 5 — Knowledge Connections and Polish

**Objective:** Turn useful discoveries into persistent knowledge connections.

### Planned work
- Save AI-generated explanations and relationships.
- Display page-level connections on the canvas.
- Allow users to revisit saved connections.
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
| Phase 2 — Document Management and PDF Reading | In progress |
| Phase 3 — Spatial Canvas | Not started |
| Phase 4 — AI Intelligence | Not started |
| Phase 5 — Knowledge Connections | Not started |

**Current focus:** Complete and verify Phase 2. Do not begin the spatial canvas until this phase is complete.