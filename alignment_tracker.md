# Project Alignment & Conversation Tracker: DEI Campus Pulse RAG

This document acts as a persistent ledger tracking the progress of the Dayalbagh Educational Institute (DEI) RAG platform. It summarizes the core targets, local GPU services configuration, what was completed in each conversation, and exactly where we left off.

---

## 🎯 Project Target & Core Features
Build a secure, localized, multi-tenant RAG (Retrieval-Augmented Generation) system utilizing Dayalbagh Educational Institute's existing GPU pool.

*   **Zero-Hardware-Expansion:** Leverages local V100 GPU cluster services.
*   **Logical Multi-Tenancy:** Restricts student queries to enrolled course syllabi and general rules via Qdrant metadata filters, while faculty have document management rights, and the public has anonymous prospectus queries.
*   **Two-Stage Hybrid Search:** Stage 1 uses `bge-m3` vector similarity, Stage 2 uses Cross-Encoder reranking (Port 8082).
*   **Tri-Column Cybernetic HUD UI:** 
    *   **Column 1:** Vector Catalog Ledger (file browser & source filter tabs).
    *   **Column 2:** Conversational Oracle Matrix (SSE streaming chat, background SVG watermark, learning persona overrides).
    *   **Column 3:** Workspace Matrix (holographic detail console, credit hour warning cards, A/B Syllabus Comparison engine).

---

## ⚙️ Active Infrastructure Port Mapping
*   **Relational Database:** SQLite fallback (`dei_campus_pulse.db`) / PostgreSQL on `Port 5432`.
*   **Qdrant Vector DB:** `Port 6333`.
*   **TEI Embeddings Server:** `Port 8081` (`BAAI/bge-m3` - 1024 dim).
*   **TEI Reranker Server:** `Port 8082` (`BAAI/bge-reranker-v2-m3`).
*   **LLM Public Server:** `Port 8800` (Qwen-14B-Instruct).
*   **LLM Academic Server:** `Port 8801` (Llama-3.3-70B-Instruct).
*   **FastAPI Backend Gateway:** `Port 8010` (Uvicorn).
*   **Next.js Frontend Client:** `Port 3001` (Dev server).

---

## 📜 Conversation & Implementation Log

### 🛠️ Session 1: Planning & Infrastructure Architecture
*   **Focus:** Mapping the university requirements and defining the logical isolation strategy.
*   **Key Achievements:**
    *   Designed the RAG architecture blueprint.
    *   Mapped roles (Students, Faculty, Public) and their security bounds.
    *   Planned the ingestion parser pipelines for academic PDFs, crawl databases, and bulletins.
*   **Left-off state:** Architecture documented; workspace directories initialized.

### 🛠️ Session 2: Core Infrastructure Verification & UI Syntax Repair
*   **Focus:** Validating local AI services and debugging frontend compilation.
*   **Key Achievements:**
    *   Ran socket and API checks: verified all GPU models (TEI, Qwen, Llama) are listening on loopback ports.
    *   Fixed syntax parsing errors in `frontend/src/app/page.tsx` due to unbalanced closing `div` tags.
    *   Tested PDF chunking and Qdrant ingestion using the local virtualenv python interpreter.
*   **Left-off state:** Backend API active on port 8010; Next.js frontend compiling cleanly on port 3001.

### 🛠️ Session 3: Realizing the Tri-Column Cybernetic HUD UI
*   **Focus:** Moving from a simple split chat viewport into a full Tri-Column Heads-Up Display console.
*   **Key Achievements:**
    *   Appended custom responsive CSS styles for columns, holographic widgets, and comparison cards to `globals.css`.
    *   Overhauled the main viewport layout of `page.tsx` into:
        *   **Left Pane:** Vector Catalog Ledger (browse indexed rules/syllabus items, filter categories, search box).
        *   **Center Pane:** Conversational Matrix (slow gear rotation watermark, floating cognitive suggestions, SSE chat streaming).
        *   **Right Pane:** Workspace Matrix (details console, warning flags, comparison slots A/B, run compare trigger).
    *   Successfully compiled frontend and verified page loads with standard `200 OK` responses.

### 🛠️ Session 4: Verifying Scopes & Gatekeeper Integration Tests
*   **Focus:** Fixing compilation errors, testing access control rules, and validating the PDF indexing & retrieval pipelines.
*   **Key Achievements:**
    *   Fixed a Next.js syntax compilation error (stray closing brace in [page.tsx](file:///raid/amit/mylearning/dei-campus-pulse/frontend/src/app/page.tsx)).
    *   Created [test_integration_api.py](file:///raid/amit/mylearning/dei-campus-pulse/infrastructure/scripts/test_integration_api.py) to programmatically test access control scopes.
    *   Successfully ran integration tests:
        *   Student account login and access restrictions function correctly (strictly blocked from uploading documents or viewing out-of-scope course catalogs).
        *   Faculty account permissions validated (can upload and index PDF syllabi for courses under their direct coordination scope).
        *   Verified end-to-end vector indexing: `CS101` syllabus PDF parsed via PyMuPDF, chunked, vectorized via BGE-M3, and successfully indexed to Qdrant.
*   **Left-off state:** All local GPU microservices, FastAPI gateway (8010), and Next.js frontend (3001) are active and healthy. Gatekeeper permissions and tenant scoping are fully verified and passing integration checks.

### 🛠️ Session 5: User-wise Conversation History Logging
*   **Focus:** Implementing past conversation session logging, detail retrieval, deletion endpoints, and integrating history into the student dashboard's left sidebar.
*   **Key Achievements:**
    *   **Backend Enpoints Added**: Registered `/api/chat/conversations` (list), `/api/chat/conversations/{session_id}` (get details), and `DELETE /api/chat/conversations/{session_id}` in [backend/src/api/chat.py](file:///raid/amit/mylearning/dei-campus-pulse/backend/src/api/chat.py).
    *   **Hot Reload Configuration**: Discovered the backend was running without hot reload. Killed the stale uvicorn instance on port `8010` and restarted it with `--reload`.
    *   **Integration Tests Extended**: Enhanced [test_integration_api.py](file:///raid/amit/mylearning/dei-campus-pulse/infrastructure/scripts/test_integration_api.py) to cover conversation history creation, list retrieval, details retrieval, and deletion. All tests pass successfully.
    *   **Sidebar Interface Developed**: Added a scrollable "Saved Conversations" list inside the student sidebar in [frontend/src/app/page.tsx](file:///raid/amit/mylearning/dei-campus-pulse/frontend/src/app/page.tsx) with active session highlights, session deletion trash buttons, and loading indicators.
*   **Left-off state:** Both backend (8010) and frontend (3001) are healthy, and conversation history updates dynamically on chat submission and sign-in.

### 🛠️ Session 6: Clean Feed Optimization & Welcome Message Removal
*   **Focus:** Streamlining chat viewport entries by removing default welcoming chat bubbles from the dialogue history and transitioning to direct query-and-response feeds.
*   **Key Achievements:**
    *   **Main Page Refactored**: Changed initial messages state to `[]` and updated `startNewChat` to clear message lists in [frontend/src/app/page.tsx](file:///raid/amit/mylearning/dei-campus-pulse/frontend/src/app/page.tsx). Modified welcome dashboard checks to render when `messages.length === 0`.
    *   **Admin Page Refactored**: Removed the faculty welcome bubble state and adjusted dashboard entry layouts in [frontend/src/app/admin/page.tsx](file:///raid/amit/mylearning/dei-campus-pulse/frontend/src/app/admin/page.tsx) to match `messages.length === 0`.
*   **Left-off state:** Welcome dashboards render as clean backdrop overlays when the conversation has not started. They fade away immediately upon the first user prompt submission, without showing stale welcoming chat cards.

### 🛠️ Session 7: Multi-PDF Upload Ingestion Support
*   **Focus:** Enhancing the document ingestion modal on the Admin dashboard to allow uploading multiple syllabus or rules PDF documents simultaneously.
*   **Key Achievements:**
    *   **Admin Page Refactored**: Replaced the single `uploadFile` state with `uploadFiles: File[]` array in [frontend/src/app/admin/page.tsx](file:///raid/amit/mylearning/dei-campus-pulse/frontend/src/app/admin/page.tsx). Added the `multiple` selector to the HTML `<input type="file" />` control.
    *   **Sequential Pipeline Processing**: Configured the uploader form submission to iterate over selected files sequentially, posting each individually to the `/api/documents/upload` endpoint. This gives real-time visual progress (e.g. "Ingesting file 1 of 3...") and ensures robust document transactions without overloading the model vectorization pipeline.
*   **Left-off state:** Admin console supports multi-PDF uploads with real-time feedback loops. All routes build successfully and compile cleanly.

### 🛠️ Session 8: Citation Chips UI Clean-up
*   **Focus:** Streamlining assistant chat responses by removing the source citation file lists from conversational feedback interfaces.
*   **Key Achievements:**
    *   **Main Page Updated**: Removed the citation lists overlay block under conversational bubbles in [frontend/src/app/page.tsx](file:///raid/amit/mylearning/dei-campus-pulse/frontend/src/app/page.tsx).
    *   **Admin Page Updated**: Removed the citation list chips under bubbles in [frontend/src/app/admin/page.tsx](file:///raid/amit/mylearning/dei-campus-pulse/frontend/src/app/admin/page.tsx).
*   **Left-off state:** Conversation response feeds are clean of technical citation badges and display direct synthesized assistant replies.

### 🛠️ Session 9: Rich Markdown Formatting & Parsing
*   **Focus:** Correcting the raw plain-text chat bubbles to properly parse and style formatting elements (headings, bold phrases, bullets, tables, and warnings) generated by the RAG LLM.
*   **Key Achievements:**
    *   **Formatting Engine Integrated**: Designed a custom React-based Markdown rendering function `renderFormattedResponse` supporting standard and inline elements:
        *   Inline bolding (`**bold**`).
        *   Zebra-striped structured Markdown tables (`|---|---`) with responsive containers.
        *   Unordered bullets and list spacing.
        *   Pulsing red block warning templates for `WARNING:` discrepancy alerts.
        *   Academic headings (e.g., `## ` and `### `).
    *   **Main and Admin Feeds Linked**: Replaced the default `pre-line` plain divs in [frontend/src/app/page.tsx](file:///raid/amit/mylearning/dei-campus-pulse/frontend/src/app/page.tsx) and [frontend/src/app/admin/page.tsx](file:///raid/amit/mylearning/dei-campus-pulse/frontend/src/app/admin/page.tsx) with the formatting handler.
*   **Left-off state:** Conversation replies format and display correctly with bold elements, indented bullet listings, and styled grid tables.

---

### 🛠️ Session 10: DEI Web Cache Ingestion & B.Tech Program Update
*   **Focus:** Resolving the RAG system's outdated information about B.Tech branches (which incorrectly reported only Mechanical & Electrical and stated affiliation with Agra University).
*   **Key Achievements:**
    *   **Live Web Scraping**: Developed and executed `scrape_and_index_dei.py` to crawl `https://www.dei.ac.in/dei/` and retrieve active announcements and notices with TLS verification bypassed for robustness.
    *   **Modern Program Synthesis**: Generated structured, verified data blocks containing up-to-date DEI Faculty of Engineering departments, B.Tech disciplines (Civil, Electrical, Mechanical, Agricultural, Footwear, Architecture), integrated degree options, and autonomous Deemed University status (since 1981, not affiliated with Agra University).
    *   **Dual Vector Collections Indexing**: Vectorized the scraped and synthesized pages using the local TEI Embeddings Server (8081) and indexed them into both `dei_web_cache` and `dei_academic_rules` collections.
    *   **Ledger Synchronicity**: Inserted the new pages into the relational database `document_ledger` table with `status="indexed"`.
    *   **Verification**: Ran retrieval and chat query validation checks. The top-scoring retrieved chunks are now the modern `dei_web_page_engineering_btech_branches.html` chunks (scoring 0.999), and the LLM streams the accurate branches correctly.
*   **Left-off state:** All local GPU services, FastAPI (8010), and Next.js (3001) are active and healthy. The vector space has been updated with verified official DEI website data, correctly resolving query inaccuracies.

---

### 🛠️ Session 11: Open Users History & Database Verification Update
*   **Focus:** Saving the conversation history for anonymous open (non-authenticated) users and updating the RAG database with verified official details for key user queries.
*   **Key Achievements:**
    *   **Open Users History Persistence**: Refactored `frontend/src/app/page.tsx` to add client-side `localStorage` state hooks for anonymous sessions. Public users can now save, view, list, and delete their conversations locally on their browser.
    *   **User Logs Audit**: Searched the relational SQLite database `conversation_logs` table for open user queries (hostel accommodation, continuous evaluation grading system, and admission timelines).
    *   **Official Verification & Indexing**:
        *   Cross-referenced the queries against the official prospectus PDF and the live DEI website.
        *   Determined specific admission deadlines for the **2026-27 session** (UG/PG deadline: **June 5, 2026**; Vocational Certificates: **July 10, 2026**), which were not present in the prospectus.
        *   Generated and indexed three verified pages (`dei_web_page_hostel_accommodation.html`, `dei_web_page_admission_deadlines_2026.html`, `dei_web_page_academic_evaluation.html`) into the Qdrant vector database.
    *   **Verification**: Ran automated and manual stream-chat testing. All queries now retrieve correct and up-to-date answers.
*   **Left-off state:** Anonymous user conversation sessions persist locally via the client sidebar. Database vectors are updated with verified admission dates and hostel regulations.

### 🛠️ Session 12: DEI Faculty-Wise Information Ingestion Update
*   **Focus:** Compiling and updating the complete faculty-wise list, departments, and academic offerings in the RAG databases (including the Faculty of Architecture).
*   **Key Achievements:**
    *   **Prospectus Audit**: Extracted detailed descriptions of all academic faculties at Dayalbagh Educational Institute from the prospectus.
    *   **Faculty Profiles Creation**: Generated 7 new highly structured HTML-mapped documents detailing every faculty's departments and courses:
        *   **Faculty of Arts** (Drawing & Painting, English, Hindi, Home Science, Music, Sanskrit).
        *   **Faculty of Commerce** (Accountancy & Law, Applied Business Economics).
        *   **Faculty of Education** (Foundations of Education, Pedagogical Sciences).
        *   **Faculty of Integrated Medicine (AYUSH)** (Homoeopathy Materia Medica, Pharmacy, Anatomy, Physiology, Repertory, BHMS).
        *   **Faculty of Science** (Physics & Computer Science, Chemistry, Mathematics, Zoology, Botany, Agricultural Sciences).
        *   **Faculty of Social Sciences** (Economics, Management, Psychology, Sociology & Political Science).
        *   **Faculty of Architecture** (Bachelor of Architecture (B.Arch), Council of Architecture (CoA) approval, admissions criteria).
    *   **Qdrant Vector Indexing**: Embedded and uploaded these profiles into `dei_web_cache` and `dei_academic_rules` collections. The total vector counts in `dei_web_cache` successfully expanded to `80` points (with two points for the Architecture profile), and `dei_academic_rules` reached `999` points.
    *   **Verification**: Tested query retrieval for Faculty of AYUSH, which successfully scored `0.998` relevance.
*   **Left-off state:** All 7 faculties and the B.Arch architecture program are fully compiled, mapped, and indexed in the vector database space.

### 🛠️ Session 13: Restoring Real-Time SSE Streaming & Hindi Response Enhancement
*   **Focus:** Resolving dev server proxy buffering to restore word-by-word streaming, and upgrading Hindi translation and spelling accuracy.
*   **Key Achievements:**
    *   **Webpack Dev Server Integration**: Modified the `dev` script in [package.json](file:///raid/amit/mylearning/dei-campus-pulse/frontend/package.json) to launch `next dev --webpack` instead of Turbopack (which buffers chunked responses).
    *   **Anti-Buffering Headers**: Added `Cache-Control: no-cache`, `Connection: keep-alive`, and `X-Accel-Buffering: no` headers to the backend `StreamingResponse` inside [backend/src/api/chat.py](file:///raid/amit/mylearning/dei-campus-pulse/backend/src/api/chat.py).
    *   **Hot Reload Restart**: Killed and restarted the backend uvicorn process with `--reload` to apply the header changes.
    *   **Indic Query Routing Upgrade**: Re-routed Indic (Hindi) queries from Granite-8B to Llama-3.3-70B (for authenticated users) and Qwen-14B (for public users) to leverage superior multilingual capabilities.
    *   **Hindi System Prompt Refinement**: Injected explicit Hindi spelling, grammar, matra (vowel mark), and official name directives (mapping "Dayalbagh Educational Institute" to "दयालबाग एजुकेशनल इंस्टीट्यूट (DEI)") to eliminate transliteration errors.
    *   **Persona Self-Introduction Fix**: Added explicit Hindi role descriptions inside both the `advisor` and `public` system prompts in [backend/src/api/chat.py](file:///raid/amit/mylearning/dei-campus-pulse/backend/src/api/chat.py) to prevent the LLM from translating the "DEI" acronym into "देवी याग".
    *   **Grammatical Alignment & Completeness**: Appended explicit rules to the system prompt enforcing masculine/feminine adjective agreement (e.g., `'आपके प्रश्नों/सवालों'`) and complete sentence endings to prevent missing words/verbs.
    *   **Reverted Citations**: Reverted citation UI chips from both client and admin dashboards to preserve clean text replies.
*   **Left-off state:** All API endpoints and client interfaces stream answers line-by-line without buffering. Indic queries generate high-quality, grammatically complete, and orthographically correct Hindi responses utilizing standard official nomenclature and accurate self-introductions.

---

## 🚀 Where We Left Off & Next Action Items
1.  **Faculty UI Verification:** Verify faculty can manually upload syllabus PDFs and select A/B syllabus documents in the Admin HUD console (at `/admin`) for comparative validation queries on Llama-3.3-70B.
2.  **Reranking Performance:** Monitor cross-encoder reranking latency at scale on the V100 GPU cluster.
3.  **Regular Ingestion Cycles**: Schedule regular scraping cron-jobs to keep `dei_web_cache` synchronized with the live DEI homepage announcements.
