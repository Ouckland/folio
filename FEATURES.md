# FOLIO — FEATURES & AI DEVELOPMENT SCOPE

## 1. Product Overview

**Folio** is a spatial knowledge workspace that helps students, researchers, and knowledge workers organize documents, connect information, and understand relationships between ideas.

Instead of simply storing files, Folio allows users to explore their documents visually, extract important information, connect related concepts, and eventually use AI to understand information across multiple sources.

**Core idea:** Documents unfold into knowledge.

### Technology Stack

The existing application is built with:

- Backend: Django
- Frontend: Django Templates, HTML, CSS, Vanilla JavaScript
- Database: PostgreSQL
- Canvas: Konva.js
- Connections: SVG
- PDF rendering: PDF.js
- Animations: GSAP where appropriate

Do not introduce React or replace the existing architecture.

---

## 2. Existing Platform Features

These features are part of the existing Folio platform. The AI developer should integrate with them rather than rebuild them.

### A. Authentication & User Accounts

- Email-based registration and login.
- Google authentication.
- User account management.
- Private, user-owned projects and documents.
- Ownership-based access control.

### B. Projects / Libraries

- Create, rename, and delete projects.
- Open projects in their individual workspaces.
- Each project has its own persistent canvas.
- Project-level document organization.
- Saved canvas positions and camera state.

### C. Document Management

- Upload and manage supported documents.
- Rename, replace, download, and delete documents.
- Private document access.
- Document metadata and revision tracking.
- Processing and file validation safeguards.

### D. Document Reading

- PDF document reading.
- Page navigation.
- Zoom and fit-to-width.
- Text selection.
- Document search.
- Page-specific navigation.
- Saved page and passage references.

### E. Spatial Workspace

- Infinite canvas for arranging knowledge objects.
- Move, select, and organize canvas objects.
- Persistent object positions.
- Multiple document and page objects.
- Multi-selection and group movement.
- Saved workspace layout.

### F. Page References

- Select individual pages from a document.
- Add selected pages directly to the canvas.
- Create reusable references to specific document locations.
- Open a reference and navigate to its original source.
- Detect references affected by document replacement.
- Prevent duplicate references when adding the same page repeatedly.

### G. Knowledge Connections

Users can connect references to represent relationships between information.

Supported relationship types:

- Related to
- Explains
- Contradicts
- Depends on
- Example of
- Extends
- Causes

Features include:

- Create, edit, and delete connections.
- Directional and non-directional relationships.
- Visual connection lines on the canvas.
- Connections remain associated with their underlying references.
- Navigate between connected information.

### H. Knowledge Map

- Explore connections across a project.
- Search references and relationships.
- Filter connections by relationship type.
- View connected documents and references.
- Navigate from the map to the original source.
- View project-level knowledge statistics.

### I. Multi-format Documents

The document system is being extended beyond PDFs.

Target formats:

- PDF
- DOCX
- PPTX
- PNG
- JPG / JPEG
- WEBP

The intended experience:

- Images can be viewed and referenced.
- Word documents can be explored through their converted page representation.
- PowerPoint presentations can be explored slide by slide.
- Office documents retain their original files as the source of truth.
- Converted PDF derivatives are used for visual reading where appropriate.
- References should point to the original document and its revision, not become dependent on a temporary derivative file.

---

# 3. AI FEATURES — NEW DEVELOPMENT SCOPE

The following features are the main responsibility of the AI developer.

The goal is to make Folio understand the content of a user's documents and help the user discover, connect, and explore knowledge.

Build these features incrementally, beginning with reliable document processing and retrieval.

## Phase 1: Document Intelligence Foundation

### 1. Document Text Extraction

Folio should be able to extract useful text from uploaded documents.

Requirements:

- Extract text from PDFs.
- Extract text from DOCX documents.
- Extract text from PPTX presentations.
- Extract text from images using OCR where necessary.
- Preserve page numbers, slide numbers, and source locations.
- Preserve document and revision identity.
- Handle documents with little or no extractable text.
- Detect extraction failures and expose processing status.

The extraction system should make it possible to trace every extracted piece of text back to its original document location.

### 2. Document Processing Pipeline

Every supported document should have a processing lifecycle.

Suggested statuses:

- Pending
- Processing
- Completed
- Failed
- Needs reprocessing

The pipeline should:

- Process newly uploaded documents.
- Avoid processing the same revision repeatedly.
- Reprocess documents when their source revision changes.
- Record extraction errors.
- Allow failed processing jobs to be retried.
- Avoid blocking normal web requests during processing.

### 3. Text Chunking

Extracted text should be divided into manageable chunks for AI retrieval.

Requirements:

- Chunk documents into meaningful sections.
- Preserve document identity.
- Preserve page or slide numbers.
- Preserve source location metadata.
- Avoid splitting content unnecessarily.
- Maintain the relationship between chunks and original documents.
- Support retrieval across multiple documents.

### 4. Embeddings and Semantic Search

Generate embeddings for document chunks and store them in a searchable vector store.

Requirements:

- Search by meaning rather than exact keywords alone.
- Retrieve relevant passages from a document.
- Retrieve relevant passages across an entire project.
- Filter results by user and project.
- Return source document, page/slide, and relevant text.
- Support future replacement of the embedding provider.

Do not lock the system to one AI provider unnecessarily.

---

## Phase 2: Ask Folio

Build an AI assistant that allows users to ask questions about their documents.

### Core Features

- Ask questions about one document.
- Ask questions across multiple documents in a project.
- Retrieve relevant passages before generating answers.
- Generate answers based on retrieved sources.
- Display citations alongside answers.
- Allow users to click a citation and open the exact source page or slide.
- Show which documents were used to generate an answer.
- Support follow-up questions within the conversation.
- Maintain conversation history within the appropriate project.

### Important Behaviour

Folio should prioritize information from the user's documents.

If the available documents do not contain enough information to answer a question:

- Say that the information could not be found.
- Do not invent facts.
- Do not present unsupported conclusions as facts.
- Make it clear when an answer is an inference rather than a directly supported statement.

### Citation Requirements

Every factual answer should be traceable to its sources.

A citation should ideally contain:

- Document title.
- Page number or slide number.
- Relevant passage.
- Reference to the original document location.

Clicking a citation should navigate to the relevant source.

Citation accuracy is more important than generating long answers.

---

## Phase 3: AI Summaries and Concept Extraction

Help users understand the content of their documents more quickly.

### A. Document Summaries

- Generate document summaries.
- Summarize individual pages or sections.
- Identify key points.
- Extract important definitions.
- Identify major arguments and conclusions.
- Allow users to regenerate summaries when documents change.

### B. Concept Extraction

Identify important concepts within documents.

Examples:

- Important terms.
- Definitions.
- People and organizations.
- Topics and subtopics.
- Theories and principles.
- Important events.
- Technical concepts.

Each extracted concept should retain its source document and location.

### C. Project-Level Summaries

Allow users to understand an entire project through:

- Project overview.
- Key themes across documents.
- Frequently recurring concepts.
- Important findings.
- Potential contradictions between sources.
- Important relationships between documents.

Summaries must be grounded in retrieved source material.

---

## Phase 4: Intelligent Knowledge Connections

Folio already supports manual connections between references.

AI should help users discover relationships they may have missed.

### Features

- Suggest related pages and passages.
- Identify similar concepts across documents.
- Identify passages that explain one another.
- Identify possible contradictions.
- Suggest examples of concepts.
- Suggest prerequisite relationships.
- Identify information that extends an existing concept.

### Connection Suggestions

Each suggestion should include:

- Source reference.
- Suggested target reference.
- Suggested relationship type.
- Short explanation of why the relationship exists.
- Supporting passages or citations.
- Confidence or relevance indicator where useful.

### User Control

AI suggestions must not automatically modify the user's knowledge map.

Users should be able to:

- Accept a suggestion.
- Reject a suggestion.
- Open both source references.
- Review the explanation before creating the connection.

Accepted suggestions should use Folio's existing knowledge connection system.

Do not create a separate AI-only relationship system.

---

## Phase 5: Knowledge Exploration Assistant

Create an AI-assisted way to explore a project's knowledge.

Possible capabilities:

- Ask questions about a concept.
- Find where a concept appears across documents.
- Explain how two references are connected.
- Identify missing information in a topic.
- Find related concepts.
- Explain a difficult passage in simpler language.
- Compare how different documents discuss the same subject.
- Identify disagreements between sources.
- Suggest what the user should read next based on their current exploration.

The assistant should use the existing references, documents, and knowledge connections as context.

This phase can build on the Ask Folio and intelligent connection systems rather than introducing a separate AI architecture.

---

# 4. Expected User Experience

The AI features should feel like a natural extension of the existing workspace.

Examples of intended interactions:

### Example 1: Asking a Question

A student uploads three lecture PDFs into a project.

They ask:

"Explain the difference between process scheduling and CPU scheduling using my lecture materials."

Folio retrieves relevant passages, generates an explanation, and provides citations to the original pages.

### Example 2: Understanding a Page

A user opens a page reference and asks:

"Explain this page in simpler terms."

Folio explains the selected content while retaining its source context.

### Example 3: Discovering Relationships

A user has two pages on the canvas.

Folio identifies that one page explains a concept introduced in the other and suggests an "Explains" relationship.

The user reviews and accepts the suggestion.

### Example 4: Exploring a Topic

A user asks:

"Where else in this project is this concept discussed?"

Folio searches across the project's documents and returns relevant pages and passages.

### Example 5: Comparing Sources

A user asks:

"Do these two documents agree on this topic?"

Folio retrieves the relevant passages, compares them, and cites both sources.

---

# 5. Technical Expectations

The AI implementation should follow these principles:

1. **Reuse the existing Django application.** Do not create a separate frontend or duplicate project/document systems.

2. **Respect ownership and project boundaries.** A user must never retrieve another user's documents, chunks, embeddings, conversations, or AI results.

3. **Preserve source references.** Every retrieved passage must be traceable to its original document and location.

4. **Support document revisions.** Replaced documents must not silently reuse stale extracted content, chunks, or embeddings.

5. **Use asynchronous processing.** Heavy extraction, OCR, embedding, and AI tasks should not block ordinary web requests.

6. **Use modular services.** Keep extraction, chunking, embedding, retrieval, generation, and citation resolution separate enough to maintain and replace independently.

7. **Make providers configurable.** Avoid coupling the application to one model or embedding provider.

8. **Control costs.** Avoid unnecessary repeated embedding and generation requests. Support sensible limits and caching.

9. **Handle failures properly.** AI provider errors, extraction failures, and processing interruptions should not break the rest of Folio.

10. **Keep AI output grounded.** The assistant should not invent citations, page numbers, or document content.

11. **Use existing models and relationships where possible.** Extend the current architecture rather than creating duplicate systems.

12. **Document setup requirements.** Clearly explain required API keys, services, background workers, storage, and deployment dependencies.

---

# 6. Development Priorities

Build in this order:

| Priority | Feature | Importance |
|---|---|---|
| 1 | Document extraction | Critical |
| 2 | Processing pipeline | Critical |
| 3 | Text chunking and source metadata | Critical |
| 4 | Embeddings and semantic retrieval | Critical |
| 5 | Ask Folio with citations | Critical |
| 6 | Document and project summaries | High |
| 7 | Concept extraction | High |
| 8 | AI connection suggestions | High |
| 9 | Knowledge exploration assistant | Later |

Do not start by building a polished chatbot interface.

The retrieval and citation foundation must work first.

---

# 7. Out of Scope for the Initial AI Implementation

Avoid spending time on these until the core AI features are reliable:

- Training a custom language model.
- Building a custom vector database.
- Replacing the existing frontend.
- Rebuilding authentication or project management.
- Rebuilding the canvas or connection system.
- Automatic modification of the knowledge map without user approval.
- Public document sharing or social features.
- Complex autonomous AI agents.
- Voice conversations.
- Real-time collaborative editing.
- Mobile applications.

---

# 8. Definition of Done

The AI integration should be considered successful when:

- Uploaded supported documents can be processed reliably.
- Extracted content retains accurate page and slide locations.
- Documents can be searched semantically within their projects.
- Users can ask questions across multiple documents.
- Answers include accurate, clickable source citations.
- Users can generate useful summaries.
- Important concepts can be extracted with source references.
- AI can suggest meaningful relationships between existing references.
- Users remain in control of accepting or rejecting suggestions.
- Document replacement correctly invalidates outdated AI data.
- User and project data remain isolated.
- Tests cover normal operation, failures, permissions, and revision changes.
- Setup and handoff documentation are complete.

---

## 9. Final Product Direction

Folio should not become just another chatbot with PDF uploads.

Its main value is the relationship between documents, pages, concepts, and ideas.

The AI should make the existing workspace more intelligent by helping users:

- Understand what they read.
- Find information across their documents.
- Discover relationships between ideas.
- Build a connected body of knowledge.
- Explore topics more deeply.

**The ultimate goal:** A workspace where users do not just store information; they understand it, connect it, and build knowledge from it.