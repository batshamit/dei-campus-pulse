# DEI Campus Pulse - Retrieval-Augmented Generation (RAG) System

DEI Campus Pulse is a localized, role-based Retrieval-Augmented Generation (RAG) chat application designed for Dayalbagh Educational Institute (DEI). It provides students, faculty, administrators, and the general public with accurate answers regarding syllabus, credits, rules, admissions, and other academic/general policies of the institute.

---

## 🏛️ System Architecture

The application is structured into three main components: a FastAPI backend, a Next.js frontend, and a localized microservice pipeline for retrieval and LLM processing.

```mermaid
graph TD
    Client[Next.js React Client] <-->|HTTP/SSE| Backend[FastAPI Backend Gateway]
    Backend <-->|SQLAlchemy| DB[(SQLite / Postgres DB)]
    Backend -->|Two-Stage Retrieval| RetrievalEngine[Retrieval Engine]
    
    RetrievalEngine -->|Vector Search| Qdrant[(Qdrant Vector DB: 6333)]
    RetrievalEngine -->|Query Embeddings| Embedder[TEI Embedder: 8081 | BAAI/bge-m3]
    RetrievalEngine -->|Cross-Encoder Rerank| Reranker[TEI Reranker: 8082 | bge-reranker-v2-m3]
    
    Backend <-->|Academic Persona / Advisor| LLM_Acad[Academic LLM: 8801 | Llama-3.3-70B]
    Backend <-->|General Persona / Public| LLM_Pub[Public LLM: 8800 | Qwen-14B]
```

### 1. Two-Stage Retrieval Engine
- **Stage 1 (Vector Retrieval)**: The user query is vectorized using a localized Text Embeddings Inference (TEI) server on port `8081` using the `BAAI/bge-m3` model. A similarity search is performed in Qdrant (port `6333`) utilizing strict role-based collection filters.
- **Stage 2 (Cross-Encoder Reranking)**: Retrieved candidates are scored and re-ordered using a TEI Reranking server on port `8082` using `BAAI/bge-reranker-v2-m3` to obtain the top `N` most relevant chunks.
- **Role Isolation & Security Filters**:
  - `admin`/`faculty`: Access to all collections.
  - `student`: Access restricted to general rules and course materials matching their enrolled course list.
  - `public`: Access strictly restricted to general prospectus rules and cache datasets, excluding course materials.

### 2. Multi-tenant LLM Routing
- **Public Visitors**: Routed to the Public LLM (Qwen-14B on port `8800`) using general admissions and campus rules prompts.
- **Enrolled Students & Faculty**: Routed to the Academic LLM (Llama-3.3-70B on port `8801`) utilizing detailed grading policies, syllabus structures, and course configurations.

---

## 🌐 Multilingual Detection & Guardrails

The RAG engine dynamically detects the input language and adapts its behavior:
- **English**: Responds purely in English.
- **Hindi (Devanagari)**: Responds in Hindi.
- **Hinglish (Hindi in Roman script)**: Responds in Hinglish.

### Crucial Fixes Implemented:
* **Repetition Mitigation**: Instruct-tuned LLMs can sometimes get stuck in generation loops under low temperature (`0.2`). We implemented a `"frequency_penalty": 0.5` guardrail in the LLM payload to completely eliminate token loop repetitions during Hinglish and Hindi generation.
* **Typo Filtering**: Injected a streaming token regex filter to hot-patch translation anomalies in real-time (e.g., auto-correcting typos like `"देवलबाग"` or `"देवी याग"` to `"दयालबाग"`).

---

## 🛠️ Step-by-Step Installation & Execution

### Prerequisites
Make sure Qdrant, TEI Embeddings, TEI Reranker, and the vLLM model endpoints are running.

### 1. Backend Server Setup
1. Navigate to the `backend/` directory:
   ```bash
   cd backend
   ```
2. Create and activate a Python virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Start the FastAPI server on port `8010`:
   ```bash
   python -m uvicorn backend.src.main:app --host 0.0.0.0 --port 8010
   ```

### 2. Frontend Server Setup
1. Navigate to the `frontend/` directory:
   ```bash
   cd ../frontend
   ```
2. Install npm dependencies:
   ```bash
   npm install
   ```
3. Start the dev server on port `3000`/`3001`:
   ```bash
   npm run dev
   ```

---

## ⚙️ Backend Endpoints Configuration

Defined in [chat.py](file:///raid/amit/mylearning/dei-campus-pulse/backend/src/api/chat.py):
- `POST /api/chat/query`: Streams responses in real-time. Expects `ChatRequestSchema` payload.
- `POST /api/chat/feedback`: Submits thumbs up/down and text feedback.
- `GET /api/chat/conversations`: Lists user conversations history.
- `DELETE /api/chat/conversations/{session_id}`: Deletes a conversation session.
