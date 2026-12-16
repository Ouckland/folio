# Folio

**Documents unfold into knowledge.**

Folio is a spatial learning and knowledge workspace that reimagines how people organize, explore, understand, and connect information.

Instead of traditional folder-based file management, Folio provides an interactive canvas where documents exist as visual objects that users can explore.

Users can zoom into documents, navigate individual pages, connect related materials, and interact with AI to understand concepts across multiple sources.

## The Vision

Transform static documents into an interconnected, explorable learning environment.

Folio is initially being developed as a personal learning tool, with a focus on making university study materials easier to navigate, understand, and revise.

## Core Concepts

### 1. Spatial Libraries
Create libraries around courses, subjects, or topics. Each library provides an interactive workspace for its documents.

### 2. Infinite Canvas
Documents appear as visual objects rather than conventional file listings. Users can move, arrange, group, and connect them on an interactive canvas.

### 3. Nested Document Navigation
Zoom into a document to explore its pages. Navigate through its contents and zoom back out to return to the document and library workspace.

### 4. Contextual AI Learning
Interact with AI models that understand uploaded documents. Ask questions about individual documents, entire libraries, or selected pages.

### 5. Cross-Document Intelligence
Select specific pages from different documents and ask AI to explain their relationships, identify shared concepts, compare explanations, and connect related information.

### 6. Knowledge Connections
Save relationships between documents, pages, and concepts as persistent connections within the visual workspace.

## Core Experience

The intended workflow:

`LIBRARY → DOCUMENT → PAGE → CONTEXT → CONNECTION → UNDERSTANDING`

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python / Django |
| Frontend | Django Templates, HTML, CSS, JavaScript |
| Database | PostgreSQL |
| PDF Rendering | PDF.js |
| Canvas | Konva.js |
| AI Integration | LLM APIs |
| Background Tasks | Celery (when needed) |
| Vector Search | pgvector (when needed) |

## Development Principles

- Spatial organization over traditional folder structures.
- Exploration over conventional file navigation.
- Contextual understanding over isolated AI conversations.
- Source-grounded AI responses with document and page references.
- Simplicity and usability over unnecessary features.

## Initial Scope

The first version focuses on:

- Creating and managing libraries.
- Uploading and organizing PDF documents.
- Interactive infinite canvas.
- Zoom-based PDF navigation.
- AI-powered document conversations.
- Page-level contextual selection.
- Cross-document explanations and comparisons.
- Persistent document and page connections.

## Project Status

Early development.

Folio is being built for personal use first. Product decisions and additional features will be guided by actual learning and usage.

## Long-Term Direction

Folio aims to become a spatial knowledge environment for students, researchers, and anyone working with large collections of information.

**The goal is not just to store knowledge, but to make it explorable and understandable.**

## Phase 1 Local Development

### Requirements
- Python 3.12+ (the existing virtual environment may be reused)
- PostgreSQL 14+ for the production-style database
- A Google OAuth 2.0 web application

### Setup

```powershell
cd C:\Users\isele\Desktop\Code\startup\folio
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

For the default development database, leave `POSTGRES_DB` empty to use SQLite. To use PostgreSQL, create a database and set all `POSTGRES_*` variables.

### Google OAuth
1. Open Google Cloud Console and create or select a project.
2. Configure the OAuth consent screen and add `email` and `profile` scopes.
3. Create an OAuth 2.0 Client ID with application type **Web application**.
4. Add `http://127.0.0.1:8000/accounts/google/login/callback/` as an authorized redirect URI.
5. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env`.

Live Google login cannot be validated until real OAuth credentials and redirect URLs are configured.

### Environment variables
- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG`
- `DJANGO_ALLOWED_HOSTS`
- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`
- `MAX_PDF_UPLOAD_SIZE_MB` (optional; defaults to `25`)

### Phase 2 — PDF documents

Authenticated users can upload PDFs into their own libraries, manage document titles and files, and read PDFs with the built-in PDF.js reader. Uploads are limited to 25 MB by default; set `MAX_PDF_UPLOAD_SIZE_MB` to change the limit. The setting must be a positive integer.

PDF files are private and are delivered through authenticated, ownership-checked routes. Do not configure a web server or CDN to expose the `media/` directory publicly. PDF.js 4.10.38 and its worker are loaded from cdnjs; serving the reader therefore requires browser access to that CDN.

### Phase 3 — Spatial workspace

Libraries are presented as projects. Each project is created with a persistent canvas and opens to a responsive workspace where PDF documents can be previewed, selected, arranged, and read in an overlay. Per-project document positions and camera state are persisted.

Authenticated project, document, reader, workspace, and account-settings pages share a collapsible Folio navigation shell. Marketing, authentication-entry, and embedded-reader pages retain their focused layouts. The account-level dark/light preference is saved to the signed-in user's account and uses a monochrome black, white, and gray palette. Marketing and product pages share DM Serif Display, Manrope, and DM Mono typography tokens. Interface icons use local inline SVGs in a Lucide-style stroke system; no icon package is required.

Konva.js 9.3.18 is loaded from jsDelivr; PDF.js continues to render PDFs separately from the canvas. No additional environment variables are required. The browser needs access to both CDNs.

### Temporary client demo login

For a temporary demo where Google OAuth cannot be used, enable the passcode-only demo sign-in in the local `.env`:

```text
DEMO_LOGIN_ENABLED=True
DEMO_LOGIN_EMAIL=the-existing-account-email
DEMO_LOGIN_PASSCODE=<random secret of at least 24 characters>
```

The configured email must already belong to a Folio account. The passcode is shared with the client separately; do not commit it or send it in chat. Demo sign-in uses that account's normal permissions, including access to its other projects and the ability to change or delete data. Disable it after the demo. Do not expose the development server publicly with `DJANGO_DEBUG=True`.

### Phase 4A — Page and passage references

In the PDF reader, save a reference to the current page or select text to save a passage reference. Each reference keeps its document page, optional label, excerpt, and available text-layer offsets and page-relative selection bounds. Saved references are listed in the reader and can be reopened at their original page; passage highlights are restored when the saved location still matches.

References inherit ownership from their document and are available only through authenticated, ownership-checked routes. Replacing a PDF marks its existing references as needing review and preserves their excerpts; deleting the document removes its references. This phase adds no environment variables or frontend dependencies.

### Phase 4B — Manual knowledge connections

Connect saved page and passage references within a project using Related to, Explains, Contradicts, Depends on, Example of, Extends, or Causes. Symmetric relationships are normalized to prevent reversed duplicates; other types preserve source-to-target direction. Users can add an optional title and explanation, inspect or edit the connection, delete it without deleting its references, and navigate to either source from the PDF reader. The reader workflow is also available when opened as a workspace overlay. Project ownership and CSRF protection are enforced server-side. This phase adds no frontend dependencies or environment variables and does not generate AI relationships.

### Phase 4C — Visual knowledge connections

Saved reference relationships appear as selectable, labeled SVG connectors between their documents on the spatial canvas. Connectors track document movement and the persisted camera view without storing duplicate line coordinates. The workspace inspector shows both reference locations, passage excerpts, stale-PDF warnings, relationship details, and navigation actions; selected documents also list their connected references. Create and edit workflows remain in the embedded PDF reader, which synchronizes changes to the canvas without a reload. No frontend dependencies or environment variables are added.

### Phase 4D — Knowledge exploration

Open **Knowledge map** from a project canvas to search and filter manual connections by relationship type and source or target document, and find document titles, reference labels and passages, connection labels, and explanations. The independent map shows project documents and their labeled relationships, with connection details and navigation back to source references. Project statistics summarize references, connections, connected documents, and relationship types. The map can focus on a document or reference and does not change saved canvas positions or camera state. Relationships remain user-created; AI-generated connections are not included.

### Phase 4F — Multi-format source cards

The reader supports PDF pages, PNG/JPG/JPEG/WEBP images, and DOCX/PPTX documents. Image references can point to the whole image or a normalized selected region; image and page/slide reference cards can be moved, resized where applicable, and connected on the canvas. Adding an image or the same page/slide again reuses its existing card. Removing a card preserves its reference and relationships.

DOCX/PPTX originals are preserved. Their navigable previews are revision-bound PDFs generated asynchronously with LibreOffice. Install LibreOffice on the host and configure `LIBREOFFICE_PATH` to its executable, then schedule this command (for example, once per minute):

```powershell
.\.venv\Scripts\python.exe manage.py process_office_documents --limit 10
```

The command recovers interrupted jobs and reports conversion failures in the reader/library. Configure image and Office upload limits, image dimensions, conversion timeout, and preview output size with the corresponding variables in `.env.example`. The development environment used for implementation does not have LibreOffice installed, so real LibreOffice conversion must still be verified on the deployment host before enabling DOCX/PPTX previews for users.

### Tests

```powershell
.\.venv\Scripts\python.exe manage.py test
.\.venv\Scripts\python.exe manage.py check
```
