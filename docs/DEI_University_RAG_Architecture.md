# Technical Specification Blueprint: Customized University RAG System

This document outlines the end-to-end software architecture, data ingestion strategy, security parameters, and frontend requirements for a multi-tenant, localized Retrieval-Augmented Generation (RAG) platform optimized for Dayalbagh Educational Institute (DEI). 

The platform leverages an existing high-performance local infrastructure pool (8x Tesla V100 GPUs) to serve students, faculty, and the public concurrently without physical resource duplication.

---

* **Role:** Use this to store student user profiles, chat history logs, document metadata (e.g., PDF upload timestamps for syllabi), and access control tokens.

### 4. Local LLMs (Ports 8800 / 8801)
* **How it works:** Your primary model instances (like Llama 3.3 for heavy reasoning or Qwen for faster, lower-latency tasks) sit resident in VRAM.
* **The Setup:** You route requests via different **System Prompts**. For example, when a student queries the frontend, your backend appends a system prompt instructing the model to act as an "Academic Advisor for DEI." When a business search runs, it uses your "Intelligence Orchestrator" system prompt.

---

## 🏗️ The Unified Multi-Agent Architecture

To pull this off seamlessly, your software architecture should use a **Centralized Backend Gateway** (built in Python with FastAPI) that routes traffic based on the incoming request payload.

```text
                                    ┌───► Collection: bizpulse_data
                                    │
  [BizPulse Frontend] ──► FastAPI ──┼───► System Prompt: Lead Orchestrator
                          Gateway   │
                                    └───► Postgres DB: bizpulse_logs
                                    
                                    
                                    ┌───► Collection: dei_syllabi / policies
                                    │
  [DEI Student App]   ──► FastAPI ──┼───► System Prompt: Academic Advisor
                          Gateway   │
                                    └───► Postgres DB: dei_campus_pulse

## 1. System Topology & Logical Isolation Layer

The system runs on a zero-hardware-expansion model. Multi-tenancy and data safety are enforced via strict logical isolation at the database, embedding, and application routing layers.

### Component to Local Port Mapping
*   **Vector DB (Qdrant):** `Port 6333` (Handles high-dimensional chunk storage segmented by structural metadata).
*   **Embeddings Server (TEI):** `Port 8081` (High-throughput text-to-vector transformation microservice).
*   **Reranker Engine (TEI):** `Port 8082` (Cross-Encoder relevance precision checking).
*   **Local LLM Cluster:** 
    *   `Port 8800` -> **Qwen (14B)** (Optimized for low-latency, high-volume transactional public queries).
    *   `Port 8801` -> **Llama 3.3 (70B)** (Optimized for deep reasoning, academic analysis, and multilingual synthesis).
*   **Relational Database (PostgreSQL):** `Port 5432` (Manages user profiles, role-based access, upload ledgers, and conversation logs).

[SOURCE]                [PROCESSING / PARSING]             [EMBEDDING & VECTOR STORAGE]
  DEI Prospectus   ─────► LangChain PyMuPDF Loader  ────────┐
  DEI Policy       ─────► Marker (Markdown Parser)  ────────┼─► TEI (Port 8081) ─► Qdrant (dei_campus)
  DEI Website      ─────► Crawl4AI / Jina Reader API ───────┤
  DEI LinkedIn     ─────► Apify / Official API (JSON) ──────┘

### Infrastructure Isolation Routing
```text
                                    ┌───► Qdrant: `course_materials` (Payload: course_code)
                                    │
  [Authenticated App Engine] ───────┼───► LLM: Llama 3.3 (70B) on Port 8801
                                    │
                                    └───► Postgres: `dei_campus_pulse` (Roll No / Staff ID)
                                    
  ==================== HARD SECURITY PERIMETER FIREWALL ====================
                                    
                                    ┌───► Qdrant: `dei_prospectus` & `dei_web_cache`
                                    │
  [Merged Public Gateway] ──────────┼───► LLM: Qwen (14B) on Port 8800
                                    │
                                    └───► Postgres: Anonymous Sessions Only (No internal DB access)


              ---

[LOGIN TYPE]               [POSTGRES AUTH & TIMEOUT]             [QDRANT ACCESS ALLOWED]
  Student Roll No.  ───► Validate Profile + Expiry Token  ───► Course Notes & Student Cache Only
  Staff ID         ───► Validate Faculty Admin Role      ───► Full Course Management & Ingestion
  Public Gateway   ───► Anonymous Session (No Login)     ───► Prospectus & Public Web/LinkedIn Only

# Appendix: Strategic Implementation Guide & Contextual Roadmap

This section captures the strategic context, architectural decisions, and phased implementation suggestions discussed during the system's design phase. It serves as a developer roadmap to execute the customized DEI University RAG platform using the existing 8x V100 infrastructure.

## Phase 1: Infrastructure Optimization (The Logical Isolation Strategy)
**The Challenge:** Deploying a massive university-wide AI system without duplicating the existing corporate business intelligence infrastructure or causing resource bottlenecks on the V100 cluster.
**The Solution:** * Avoid spinning up new docker containers for TEI or Qdrant. 
* Implement logical isolation. The FastAPI/Node.js backend must act as a strict routing gateway.
* **Developer Action:** Configure the backend to inject dynamic Qdrant collection names (`dei_academic_rules`, `dei_web_cache`) and Postgres database schemas (`dei_campus_pulse`) strictly based on the authenticated user's session token.

## Phase 2: Multi-Modal Data Ingestion (Handling Diverse DEI Formats)
**The Challenge:** The university utilizes disparate data formats—rigid academic PDFs, dynamic HTML web pages, and continuous social media feeds (LinkedIn).
**The Solution:**
* **PDFs (Prospectus/Syllabi):** Use `Marker` or `PyMuPDF` to convert documents to Markdown before chunking. This preserves tabular data (credit systems, fee structures) which is critical for accurate LLM generation.
* **Web (dei.ac.in):** Deploy local headless scrapers (`Crawl4AI`) to strip visual HTML boilerplate and store only the semantic text core.
* **Social (LinkedIn):** Set up a cron-job to fetch JSON arrays of official posts, tagging them with a strict `timestamp` payload in Qdrant for real-time notification feeds.
* **Developer Action:** Build three distinct automated ingestion pipelines in the backend that normalize all incoming data into standardized vectors with strict `source_type` payload tags.

## Phase 3: Frontend UI/UX Architecture (The Ionic/Angular Framework)
**The Challenge:** A standard chat interface is insufficient for complex academic research, syllabus comparisons, and admissions inquiries. 
**The Solution:**
* Develop a **Split-Pane Master-Detail** layout. The left pane acts as a document vault and comparison viewer, while the right pane handles real-time conversational streaming.
* Implement **Source-Provenance Color Tagging** (e.g., Green for Official Policy, Blue for Web Cache) in the Angular component styling to instantly communicate data authority to the student.
* **Developer Action:** Utilize Angular standalone components and Ionic routing to build responsive UI modules that scale cleanly from desktop web to native mobile views.

## Phase 4: Personalized, Multilingual Learning (Course Code Integration)
**The Challenge:** Allowing teachers to upload decentralized course materials and enabling students to learn in their native languages without relying on third-party translation APIs.
**The Solution:**
* **The Metadata Anchor:** Bind every uploaded teacher PDF to a specific `course_code` in PostgreSQL and append it to the Qdrant vector payload. 
* **Native Multilingual Retrieval:** Utilize a cross-lingual embedding model (like `bge-m3`) on Port 8081. This allows a query in Hindi or Tamil to instantly retrieve the corresponding English lecture chunk from the vector space.
* **Developer Action:** Create "Learning Persona" toggles (Newcomer, Evaluator, Speed-Runner) in the frontend that dynamically alter the LLM system prompt on Port 8801 to change the synthesis style (e.g., generating Bloom's Taxonomy quizzes vs. simple analogies).

## Phase 5: Zero-Trust Security & Portal Merging
**The Challenge:** Managing three distinct user groups (Students, Faculty, Public) while preventing accidental leaks of internal academic data to the public web.
**The Solution:**
* **Strict Access Tiers:** * *Students:* Authenticate via Roll Number. Postgres issues a time-bound session token that restricts Qdrant queries to registered `course_codes`.
    * *Faculty:* Authenticate via Staff ID, unlocking write-access to the Document Ledger and analytics.
    * *Public/Admissions:* A merged, zero-login gateway.
* **The Air-Gap:** The backend routing for the Public Gateway must be hardcoded to entirely bypass the internal Postgres student/faculty schemas and restrict vector retrieval strictly to the `dei_prospectus` and `dei_web_cache` collections.
* **Developer Action:** Build robust middleware in Node.js/FastAPI that intercepts every request, validates the JWT (JSON Web Token), and physically appends the required Qdrant payload filters before the vector search is executed.

- Core answers must use short, scannable bullet points with bold key phrases.
- Complex tables (like credit distributions or fee structures) must be rendered in pure Markdown table syntax (`|---|---|`) so the frontend instantly builds it into a crisp UI grid.
- If data across sources is conflicting (e.g., an old syllabus says 4 credits but a new website announcement says 3), the frontend must flag this inside a high-visibility warning container.