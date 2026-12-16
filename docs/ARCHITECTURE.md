# Folio — Technical Architecture

## 1. Architecture Overview

Folio will initially use a Django monolithic architecture.

The backend, application logic, authentication, database operations and server-rendered pages will live within one Django project.

The frontend will use Django templates, HTML, CSS and vanilla JavaScript.

Specialized JavaScript libraries will handle complex interactive experiences such as the spatial canvas and PDF rendering.

The architecture should remain modular without introducing unnecessary services or microservices.

## 2. Technology Stack

| Layer | Technology | Responsibility |
|---|---|---|
| Backend | Python / Django | Application logic and server-side functionality |
| Frontend | Django Templates | Server-rendered interface |
| Styling | HTML / CSS | Application presentation |
| Interactivity | Vanilla JavaScript | Client-side interactions |
| Database | PostgreSQL | Persistent application data |
| Canvas | Konva.js | Spatial document workspace |
| PDF Rendering | PDF.js | PDF page rendering |
| AI | External LLM API | Document understanding and tutoring |
| PDF Extraction | pypdf | Initial PDF text extraction |
| Static Files | WhiteNoise | Static asset serving |
| Deployment | Gunicorn | Production application server |

Additional technologies should only be introduced when required.

## 3. Initial Django Application Structure

The project should begin with a small number of Django apps.

### `config`
Responsible for:
- Django settings.
- URL configuration.
- WSGI and ASGI configuration.
- Environment-specific configuration.

### `accounts`
Responsible for:
- User authentication.
- User registration.
- Login and logout.
- User profile information.

### `libraries`
Responsible for:
- Library creation and management.
- Library listing.
- Library-specific settings.
- Library navigation.

### `documents`
Responsible for:
- PDF, raster-image, DOCX, and PPTX uploads.
- Document metadata.
- Document ownership and library relationships.
- Protected source and preview delivery.
- Image thumbnails and Office preview processing.

### `workspace`
Responsible for:
- Canvas data.
- Document positions.
- Canvas connections.
- Workspace state.

### Future applications

Additional applications may be introduced when their functionality becomes necessary.

Potential future apps include:
- `ai_assistant`
- `knowledge`

These should not be created prematurely during Phase 1.

## 4. Core Data Models

The initial domain model should be designed around the following entities.

### User
Represents an authenticated Folio user.

### Library
Represents a collection of learning materials.

Initial fields:
- owner
- name
- description
- created_at
- updated_at

### Document
Represents an uploaded source document belonging to a library. Supported formats are PDF, PNG, JPG/JPEG, WEBP, DOCX, and PPTX.

Initial fields:
- library
- title
- file
- original_filename
- file_size
- page_count
- document_type and mime_type
- thumbnail_file and preview_file
- preview_revision and processing_error
- processing_status
- file_revision
- created_at
- updated_at

### DocumentReference
Represents a saved page/slide, passage, whole-image, or image-region location in a source document.

Fields:
- document
- created_by
- kind (`page`, `passage`, or `image`)
- nullable page_number (images do not use page numbers)
- label
- selected_text
- position (PDF text-item offsets and normalized page/image-relative rectangles)
- document_revision
- created_at

The owning library is derived from the referenced document, avoiding a second ownership relationship. References are authorized through the same `Library.owner` checks as document access. Deleting a document cascades its references. Replacing a PDF increments `Document.file_revision`; references retain their saved revision and excerpt, and are visibly marked for review rather than silently treated as locations in the replacement.

### CanvasItem
Represents a document or page/image reference's visual placement on a library canvas. A document item targets one `Document`; page- and image-reference items target a matching `DocumentReference`. Database constraints prevent duplicate document cards and duplicate cards for the same reference. Removing a reference card leaves its reference and knowledge connections intact.

Initial fields:
- library
- document or reference
- object_type
- object_data
- position_x
- position_y
- width
- height
- rotation
- z_index

### CanvasConnection
Represents either an existing visual canvas-item link or a user-authored relationship between two document references. The existing model is extended rather than creating a parallel connection system.

Canvas-item links use `source_item`, `target_item`, and `label`. Knowledge connections use `source_reference`, `target_reference`, `relationship_type`, optional `label` and `explanation`, `created_by`, `created_at`, and `updated_at`. Database constraints enforce one valid endpoint pair mode, disallow self-links, and prevent duplicate reference pairs of the same type. Deleting a reference cascades its connections; deleting a connection never deletes its references or documents.

Reference connections are project-scoped through their `Library`. The server verifies that both references' documents belong to that library on create and update, and every API query is restricted to the signed-in project owner. `related_to` and `contradicts` are symmetric and their endpoint IDs are normalized to prevent reverse-order duplicates. `explains`, `depends_on`, `example_of`, `extends`, and `causes` are directional from source to target. One pair may have distinct relationship types, but may not have duplicate connections of the same type. Relationship types are defined as `TextChoices` so new supported values can be added without changing the model shape.

## 5. Important Architectural Decisions

### Django Monolith
Start with one Django project. Do not introduce microservices.

### Server-Rendered Frontend
Use Django templates rather than React.

Vanilla JavaScript will handle interactive components.

### Canvas and Document Reader Separation
The canvas and PDF reader are separate experiences.

Konva.js handles the spatial workspace and its interactive objects.

PDF.js handles actual PDF page rendering.

PDF pages should not be rendered entirely inside Konva.

### Persistent Canvas State
`Library` remains the ownership model and is presented as a project in the product interface. A `WorkspaceState` is created with every new library, so every project has a persistent canvas even before its first document is uploaded. Document and page-card positions and stacking order are stored in `CanvasItem`; camera position, zoom, and layout settings are stored in the one-to-one per-library `WorkspaceState`. Both are restored when the project is reopened. Reference connections can be created from the PDF reader or directly between selected page cards and are visualized on the canvas.

### Visual Reference Connections
The workspace keeps Konva responsible for document and page-reference objects and uses a separate SVG overlay for reference relationships. Each connection endpoint resolves to a page-reference `CanvasItem` when that exact reference is represented on the canvas, otherwise it falls back to the referenced document's card. SVG paths are calculated from live item positions and transformed with the Konva camera; connector coordinates are not persisted. Drags update adjacent paths, while pan, zoom, and resize update the overlay transform. The SVG hit targets expose keyboard selection, and the workspace inspector displays connection details and navigation. Users can connect two selected page cards directly; the canvas and reader both use the same project-scoped connection API, and reader updates notify the parent workspace without a reload. Adding pages reuses current-revision page references and existing cards, and does not move existing canvas objects.

### Knowledge Exploration
The project Knowledge Map is a separate, owner-scoped server-rendered view backed by the existing `DocumentReference` and `CanvasConnection` records. Search, relationship/document filters, pagination, sorting, and project statistics are derived from data scoped to the requested owned `Library`. A small vanilla JavaScript module renders an independent SVG network of documents and labeled reference relationships; it supports keyboard selection, document/reference focus, and source navigation. The explorer never reads or writes `CanvasItem` positions or `WorkspaceState`, so entering or filtering the map cannot rearrange the user's saved canvas. No AI-generated relationships or separate graph persistence model are introduced.

### Authenticated Product Shell
Authenticated project, document-management, PDF-reader, canvas, and account-settings pages use a shared Folio sidebar shell. The sidebar can collapse on desktop and becomes a mobile navigation drawer. The project overview retains its project-specific filters and previews while using the same visual language. Public marketing and sign-in pages, plus the embedded PDF reader, intentionally remain focused standalone layouts.

Marketing and product pages share the DM Serif Display, Manrope, and DM Mono type tokens. Interface icons are rendered from a local inline SVG component using a consistent Lucide-style stroke treatment, avoiding a runtime icon dependency. Light and dark themes use shared black, white, and neutral-gray surfaces; the account preference is stored on `accounts.User`.

### AI Independence
AI functionality should be implemented later through a provider-independent service layer.

Avoid coupling the entire application to one LLM provider.

### Page-Level Source References
AI processing must preserve document identity and page numbers.

Every extracted page or text chunk should retain enough metadata to support accurate citations later.

## 6. File Storage

Uploaded sources and generated previews should be stored using Django's file storage system.

Development should use local media storage.

Production storage can be reconsidered before deployment.

Uploaded sources and generated previews are private user data. Do not expose `MEDIA_ROOT` through a public web-server or CDN route. Document reader, inline-file, thumbnail, and download requests must pass through authenticated views that verify the owning library. Upload size, image dimensions, thumbnail size, Office conversion timeout, and preview output limits are configurable in `.env.example`.

PDF uploads are checked for extension, signature, size, encryption, and parseability; `pypdf` extracts the page count synchronously. Images are verified by Pillow and receive bounded WEBP thumbnails. DOCX/PPTX archives are checked before queueing isolated headless LibreOffice conversion to revision-bound PDF derivatives. A scheduled `process_office_documents` management command performs conversions and reports failures. PDF.js 4.10.38 is loaded as pinned ES modules from cdnjs for browser rendering; source and preview bytes are fetched from Folio's protected endpoint.

## 7. Security and Data Ownership

- Users must only access their own libraries and documents.
- Every relevant database query must respect ownership.
- Uploaded files must be validated.
- File access must not rely solely on hiding frontend links.
- Sensitive configuration must use environment variables.

## 8. Development Principles

1. Keep business logic out of templates.
2. Avoid unnecessarily large Django views.
3. Use reusable templates and components.
4. Validate user input on the server.
5. Keep JavaScript organized into separate modules.
6. Avoid unnecessary dependencies.
7. Write tests for important application behavior.
8. Preserve existing working functionality when extending the project.

---

**Architecture status:** Initial proposal. Update this document whenever an important technical decision changes.

## Phase 1 Implementation Decisions

- Folio uses a custom `accounts.User` model with email as the unique identifier.
- Authentication is implemented with Django Allauth and the Google provider; local password authentication is not part of the user experience.
- PostgreSQL is selected when `POSTGRES_DB` is set. SQLite remains a development fallback for environments without a database server.
- Library routes always filter by `owner=request.user`; templates do not provide the security boundary.
- Canvas models are persisted as foundations for Phase 3, but no canvas interactions are exposed until that phase.

## Phase 2 Implementation Decisions

- Document access is scoped through `Library.owner`; document IDs alone are never used as an authorization boundary.
- PDFs are served only through private inline and download endpoints. Django's debug-only public media route is disabled.
- Replacement validates the new PDF before changing the saved document; failed validation preserves the existing file.
- Synchronous PDF parsing is adequate for the current 25 MB limit. Revisit background processing if usage or latency warrants it.
- The PDF reader uses PDF.js independently of Konva. Spatial-canvas functionality remains Phase 3.

## Phase 3 Implementation Decisions

- The authenticated library detail route renders the spatial workspace; document management remains available at its existing route.
- Konva.js 9.3.18 is loaded from jsDelivr. PDF.js remains responsible for rendering document previews and the reader; PDF pages are not rendered inside Konva.
- `WorkspaceState` stores camera coordinates and zoom per library. `CanvasItem` stores each owned document's position and stacking order.
- Workspace JSON updates are authenticated, CSRF-protected, size-limited, validated, and scoped to the owning library.
- Dark/light preference is stored on the authenticated user. Workspace theme colors are CSS tokens, and the embedded PDF reader receives theme updates via same-origin messages.
- Projects are the product-facing name for `Library`; new project creation transactionally creates its `WorkspaceState`.
- Authenticated product templates share a collapsible sidebar shell. The dashboard adds project search, starred filters, recent links, and previews from persisted canvas items.
- Typography is shared through `design-tokens.css`; icons use local inline SVGs with Lucide-style strokes and add no package dependency.
- Marketing, authentication, and product accents have been reduced to monochrome black, white, and grayscale values.
- No new server environment variables or frontend framework are required. The browser needs access to jsDelivr for Konva and cdnjs for PDF.js.

## Phase 4A Implementation Decisions

- Page and passage references are stored in the `documents` app and point to the existing `Document`; no duplicate project, document, or canvas ownership model was introduced.
- Reference create and open routes validate the owned library, document, reference relationship, page bounds, passage length, and selection-location payload on the server.
- PDF.js's existing selectable text layer captures page-local text-item offsets and normalized page-relative bounds. These are stored with the selected excerpt so the reader can try exact restoration and still show the excerpt if it cannot be matched.
- Each saved reference records the document's current file revision. Replacement increments that revision; older references remain available with a stale warning and are opened at their original page when possible.
- Deleting a document cascades its references. All reference routes use authentication and the document's library ownership boundary.
- The reader's reference composer, saved-reference list, and excerpt/highlight states use existing Folio styles and require no new frontend dependencies or environment variables.

## Phase 4B Implementation Decisions

- Manual connections extend `workspace.CanvasConnection` and coexist with legacy canvas-item links; no second relationship or ownership model is introduced.
- Connection endpoints are `DocumentReference` records, whose documents derive the project's `Library`. Server routes reject references outside the URL project's owner scope and validate both endpoint documents against that project.
- Symmetric `related_to` and `contradicts` relations normalize endpoint IDs before persistence. Other initial types are directional from source to target. A unique constraint prevents duplicate same-type pairs while allowing a different relationship type between the same references.
- The reader provides create, inspect, edit, delete, and navigation controls for project connections. The same reader interface is available in the workspace's embedded-reader overlay.
- Deleting a reference cascades to its connections; connection deletion preserves references and documents. Replaced-PDF references remain visible with the existing Phase 4A stale warning.
- State-changing endpoints retain Django CSRF protection. This phase adds no frontend dependencies or environment variables.

## Phase 4F Implementation Decisions

- `Document.file` always retains the uploaded original. Image thumbnails and Office PDF previews are separate generated assets; replacing or deleting a source also removes its obsolete generated files.
- Image originals and thumbnails are delivered only through authenticated ownership-checked routes. Whole-image and normalized image-region references reuse `DocumentReference`; image cards reuse `CanvasItem` and `CanvasConnection`.
- DOCX/PPTX previews are generated asynchronously by `process_office_documents`, not during the upload request. Each derivative is bound to `file_revision`; a worker cannot publish a result for a replaced source. Production must install LibreOffice, configure `LIBREOFFICE_PATH`, and schedule the command.
- Page references use the same PDF.js reader for PDF and Office-derived PDF previews. `content_unit_label` keeps PowerPoint navigation and Knowledge Map locations labeled as slides.
- Office conversion was verified with focused mocked-converter tests because LibreOffice is not installed in the current development environment; real converter behavior remains a deployment verification item.