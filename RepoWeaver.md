# **RepoWeaver — Local AI Codebase Intelligence Engine**
### *Offline. Secure. Repository‑Native Artificial Intelligence.*

RepoWeaver is a **fully local**, **offline**, **AI‑powered development assistant** capable of ingesting, understanding, searching, reasoning about, and modifying any code repository.  
It is designed to run **entirely on your machine** using:

- **Qwen 2.5 Coder** (reasoning + generation)  
- **nomic‑embed‑text** (embeddings)  
- **ChromaDB** (vector memory)  
- **FastAPI** (backend API)  
- **React/Vite** (frontend UI)

This document defines the *complete architecture, workflow, and system behavior*.  
Provide this file to GitHub Copilot with the instruction:  
**“This is what I want to build. Figure out the best implementation and generate it.”**

---

# **1. System Overview**

RepoWeaver provides:

- **Repository ingestion**
- **Chunking + embeddings**
- **Semantic + lexical + graph‑enhanced RAG search**
- **LLM reasoning with contextual awareness**
- **Patch‑based editing (safe write mode)**
- **VS Code–style UI with chat + diff viewer**
- **Fully offline operation**

The goal:  
A local tool that learns any repository internally, understands its structure, and modifies it safely through unified diff patches.

---

# **2. Core Architecture**

```
RepoWeaver/
├── backend/
│   ├── main.py               # FastAPI server
│   ├── rag_engine.py         # Chunking, embedding, retrieval
│   ├── graph_engine.py       # Symbol graph (optional but powerful)
│   ├── patch_engine.py       # Unified diff generation + apply
│   ├── requirements.txt
│   └── db/                   # Persistent Chroma vector store
└── frontend/
    ├── src/
    │   ├── App.jsx
    │   ├── components/
    │   └── ...
    └── package.json
```

All components run on **localhost**, communicating through HTTP.

---

# **3. Local Models Required**

```
ollama pull qwen2.5-coder:14b
ollama pull nomic-embed-text
```

- **Qwen 2.5 Coder 14B** performs reasoning, code generation, patching.  
- **nomic-embed-text** generates embeddings for RAG retrieval.

Both run through **Ollama**.

---

# **4. Backend Architecture (FastAPI)**

The backend is responsible for:

### ✔ Ingesting a repository  
- Walking the directory  
- Ignoring noise (`node_modules`, `.git`, `__pycache__`, build dirs)  
- Chunking files  
- Generating embeddings  
- Storing vectors in ChromaDB  

### ✔ Searching the codebase  
- Semantic vector search  
- Lexical BM25 reranking  
- Graph expansion (optional)  
- Producing contextual blocks for the LLM

### ✔ LLM orchestration  
- Mode‑based prompting  
- Streaming responses  
- Returning diffs, full files, or explanations

### ✔ Patch safety  
- Unified diff generation  
- Validation  
- Preview  
- Apply/rollback mechanism

### ✔ File access control  
- Safe read‑only mode  
- User‑enabled write mode  
- Path whitelist enforcement

---

# **5. RAG Engine (rag_engine.py)**

### **5.1 Responsibilities**
- Load/scan repo  
- Chunk files  
- Embed chunks in batches  
- Store vectors  
- Retrieve top‑K chunks  
- Optionally expand retrieval via symbol graph  

### **5.2 Chunking**
Chunks are:

- ~800–1,200 tokens  
- AST‑aware for:  
  - Python  
  - JS/TS  
  - JSX/TSX  
- Plain text fallback for all others  
- Chunk metadata includes:
  - path  
  - chunk index  
  - span start/end  
  - language  

### **5.3 Embedding**
Embedding via Ollama:

```
ollama.embeddings(model="nomic-embed-text", prompt=chunk_text)
```

### **5.4 Semantic Search**
Top‑K nearest neighbor search via Chroma.

### **5.5 Lexical Search**
BM25/minibm25 for keyword matching.

### **5.6 Hybrid Retrieval**
Semantic + lexical scores merged.

### **5.7 Graph Expansion**
If symbol graph available:

- Pull related functions  
- Pull test files  
- Pull imports/exports  

---

# **6. Symbol Graph (graph_engine.py)**

This is optional but recommended.

RepoWeaver extracts lightweight symbol information using:

- Tree‑sitter  
- Python `ast`  
- JS parser (`esprima` or similar)

Graph nodes:
- Functions  
- Classes  
- Modules  
- Tests  

Edges:
- Calls  
- Imports  
- References  

Stored in SQLite for fast lookup.

Used to expand retrieval context for LLM prompts.

---

# **7. Patch Engine (patch_engine.py)**

LLM outputs unified diff patches in a strict schema:

```json
{
  "intent": "apply_patch",
  "patches": [
    {
      "path": "src/login.js",
      "unified_diff": "--- original\n+++ new\n@@ ..."
    }
  ],
  "notes": "optional explanation"
}
```

Patch Engine responsibilities:
- Validate paths  
- Ensure patch stays inside repo root  
- Apply patch  
- Rollback if needed  
- Optional test‑runner gate  

---

# **8. Prompting System**

RepoWeaver uses **mode‑based prompting**:

### **Modes**
- `explain` – analysis, Q&A  
- `refactor` – full file rewrites  
- `patch` – produce diffs only  
- `tests` – write or repair tests  
- `doc` – generate documentation  

### **Prompt Format**
System prompt template:

```
You are RepoWeaver, a local repository-aware engineer.
Use ONLY the provided context when reasoning.

Context:
{top_k_chunks}

User Request:
{prompt}

Mode: {mode}

- If writing code, output complete file OR a unified diff patch using the JSON schema.
- Never hallucinate files that do not exist.
- Never modify code outside the repo root.
```

---

# **9. Frontend Architecture**

Frontend built with **React + Vite**.

### **UI Features**
- Path input field  
- “Learn Repo” ingestion button  
- Live ingestion status (files indexed, chunks, etc.)  
- Chat window styled like VS Code  
- Context viewer (“Why these files were selected”)  
- Diff viewer (unified diff with accept/reject)  
- Patch history  
- Toggle: safe write mode  
- Model selector (Qwen versions)  

---

# **10. Running RepoWeaver**

### **Start Ollama**
```
ollama serve
```

### **Start Backend**
```
cd backend
python main.py
```

### **Start Frontend**
```
cd frontend
npm run dev
```

Open browser to:
```
http://localhost:5173
```

---

# **11. Example Workflow**

### 1. User selects repo path  
### 2. RepoWeaver indexes the codebase  
### 3. User asks questions like:
- “Explain the authentication flow”  
- “Fix the bug in login service”  
- “Refactor the database connector”  
- “Generate unit tests for this component”  

### 4. RepoWeaver:
- Performs retrieval  
- Sends context to Qwen  
- Returns explanation, full rewrite, or unified diff  

### 5. User reviews diffs  
### 6. User approves patch  
### 7. RepoWeaver applies update to file system  

---

# **12. How to Use This Document with GitHub Copilot**

### **Prompt to Copilot (General Project Build)**

```
This file (RepoWeaver.md) describes the full architecture and behavior of a local AI assistant named RepoWeaver.

Build the entire project according to this specification, using best practices for:
- FastAPI backend
- React frontend
- Chunking engine
- Embedding and retrieval
- Symbol graph construction
- Patch engine
- Local Ollama model inference
- Chroma vector store

Follow all system behaviors, modes, endpoints, and structures exactly as described.
```

### **Prompt to Copilot (Backend‑Focused)**

```
Inside the backend folder, generate all required code based on RepoWeaver.md.

Implement:
- rag_engine.py
- graph_engine.py
- patch_engine.py
- main.py
- requirements.txt

Follow the architecture, chunking methods, retrieval design, prompting system, and patch protocols exactly.
```

---

# **13. Purpose of This File**

This document exists so you can:

- Drop it into a blank repo
- Let Copilot read it
- And instruct:  
  **“This is what I want to build. Figure out the best implementation and do it.”**

RepoWeaver.md contains everything Copilot needs to design and implement the full application.

---

# **End of RepoWeaver.md**
