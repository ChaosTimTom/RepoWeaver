# **RepoWeaver — All‑in‑One, Always‑On Local App (Production Spec)**
### *Single click to run. No dev servers. Persistent local DB. Offline by default.*

This document **replaces** earlier “dev-mode” instructions. It defines a **production, all‑in‑one** build where **opening the app automatically starts everything** (backend + UI) and uses a **persistent local database**. Hand this to GitHub Copilot and say:

> **“This is what I want to build. Figure out the best implementation and do it.”**

---

## 0) Goals (What “Done” looks like)
- **One entrypoint** (EXE/App/CLI): double‑click or run a single command and the app **just works**.
- **No dev servers**. The React app is **compiled** and served by the FastAPI backend (static files).
- **Persistent local vector DB** stored under the OS‑native app‑data folder (not a temp dev path).
- **Offline‑first**: uses **Ollama** locally; fails gracefully and guides if Ollama isn’t installed.
- **First‑run bootstrap**: auto‑pulls models if missing; initializes DB directories; writes config.
- **Self‑monitoring**: detects whether `ollama serve` is running; starts it if safe; retries on failure.
- **Single URL/Window**: opens the app UI automatically at a stable port (e.g., `http://localhost:19191`). Optionally bundles a native window (Electron/Tauri) so no browser is needed.
- **Safe write path**: all writes/diffs constrained to the selected repository root.
- **Logs** and **crash reports** saved to persistent logs directory.

---

## 1) Production Architecture (No Dev Servers)

```
RepoWeaver/
├── backend/
│   ├── main.py               # FastAPI server; also serves compiled frontend via StaticFiles
│   ├── rag_engine.py         # Chunking, embeddings, retrieval (Chroma)
│   ├── graph_engine.py       # Optional: symbols/call graph
│   ├── patch_engine.py       # Unified diff validate/apply/rollback
│   ├── requirements.txt
│   └── appdata/              # (empty in git) placeholder for first‑run to create data paths
├── frontend/
│   ├── src/ ...              # React source (Vite)
│   └── dist/                 # Compiled production build (generated)
├── scripts/
│   ├── run_windows.ps1       # Starts everything (and opens UI)
│   ├── run_linux.sh
│   └── run_mac.command
├── packaging/
│   ├── pyinstaller.spec      # Backend pack into single binary
│   ├── electron/ (optional)  # Electron wrapper to ship a native window
│   └── tauri/ (optional)     # Tauri wrapper alternative
└── RepoWeaver.md             # This spec file
```

**Key production behavior**:
- `frontend/dist/` is built **once** and then **served by FastAPI** under `/` and `/assets/*` via `StaticFiles`.  
- **No `vite dev`**, **no `npm run dev`**, **no separate frontend server**.

---

## 2) Persistent Data Locations (OS‑Native)

All persistent app data lives under an OS‑specific folder so it survives restarts and upgrades:

- **Windows**: `%LOCALAPPDATA%\RepoWeaver\` (e.g., `C:\Users\<you>\AppData\Local\RepoWeaver\`)  
- **macOS**: `~/Library/Application Support/RepoWeaver/`  
- **Linux**: `~/.local/share/RepoWeaver/`

Under that root, we keep:

```
/chroma/              # ChromaDB persistent store
/models/              # (optional) cache; Ollama stores models itself; keep metadata here
/logs/                # Rotating logs
/config.json          # Model names, ports, feature flags, last-repo, etc.
/first_run_done       # Presence file for idempotent bootstrap
```

> **Copilot: Implement a small utility** (`paths.py`) to resolve these platform‑specific paths and create them on startup if missing.

---

## 3) First‑Run Bootstrap (Idempotent “It Just Works”)

On first launch (or if bootstrap marker missing):

1. **Create app‑data directories** (see §2).  
2. **Check Ollama**:  
   - If not installed, show a UI modal with OS‑specific install instructions and a **“Retry”** button.  
   - If installed, continue.  
3. **Ensure models are available**:  
   - `qwen2.5-coder:14b` and `nomic-embed-text`.  
   - If missing, **run** `ollama pull ...` (show console/inline progress).  
4. **Start `ollama serve` if not running** (child process; detect existing service to avoid duplicates).  
5. **Initialize ChromaDB** at the persistent path.  
6. Write default **`config.json`** (ports, model names, feature flags) if absent.  
7. Mark **`first_run_done`**.

> **Copilot: Add retries** with backoff for Ollama startup and pull operations. Surface status in UI.

---

## 4) Single Entrypoint & Ports

- **Backend**: FastAPI + Uvicorn bound to `127.0.0.1:19191` (fixed).  
- **Static Frontend**: served by FastAPI from `frontend/dist` at `/`.  
- On launch, the app **opens the default browser** to `http://localhost:19191/` (or uses Electron/Tauri to embed).

**Rationale**: fixed port + single process = simple, reliable, no dev servers.

---

## 5) Build & Packaging (Production)

### 5.1 Build the Frontend (one‑time during packaging)
```
cd frontend
npm ci
npm run build     # outputs to frontend/dist
```

### 5.2 Wire the Backend to Serve Frontend
- `main.py` mounts `StaticFiles(directory="../frontend/dist", html=True)` under `/`.  
- API lives under `/api/*`.  
- A catch‑all route returns `index.html` for SPA routing.

### 5.3 Produce a Single Binary for the Backend
Use **PyInstaller** (or `pyoxidizer`) to package backend into a single file:

```
pyinstaller packaging/pyinstaller.spec
```

The spec should:
- Include `frontend/dist` as a data bundle.  
- Include any minimal assets (icons, license).  
- Set entrypoint to start Uvicorn programmatically (`uvicorn.run(app, host="127.0.0.1", port=19191)`) and **open the browser** after server is listening.

**Deliverable (Windows)**: `RepoWeaver.exe`  
**macOS**: a `.app` bundle (optionally via py2app or Electron/Tauri)  
**Linux**: an ELF binary (`repo-weaver`)

### 5.4 Optional Native Window
If desired, ship a native window with **Electron** or **Tauri** pointing at `http://localhost:19191`.  
- The backend binary is launched as a child process on app start; killed on app exit.  
- This gives a “single icon, single window” experience.

---

## 6) Runtime Behavior (Production Loop)

1. **Process starts**  
2. Resolve app‑data paths; **bootstrap** if needed (§3).  
3. **Probe Ollama** (`GET http://127.0.0.1:11434/api/tags`) and/or spawn `ollama serve`.  
4. **Pull models** if missing.  
5. **Start Chroma** with persistent path (§2).  
6. **Mount static frontend**; expose API under `/api`.  
7. **Open UI** (browser or Electron/Tauri).  
8. **Health monitor** loop: if Ollama dies, notify and retry.

**On exit**: graceful shutdown; kill child processes if we launched them; flush logs.

---

## 7) API (Same as previous spec, Production‑ready)

- `POST /api/ingest` → `{ "path": "<absolute repo path>" }`  
  - Walk repo; chunk; embed (batch); upsert to Chroma; persistent store.
- `POST /api/chat` → `{ "prompt": "...", "mode": "explain|refactor|patch|tests|doc" }`  
  - Hybrid retrieval (vector + BM25 + optional graph).  
  - Mode‑specific prompting; may return unified diffs.

**Security**: validate paths are within selected root; reject symlinks/parent escapes.

---

## 8) Persistent Storage & Logs

- **Chroma**: `${APPDATA_ROOT}/chroma` (see §2).  
- **Logs**: `${APPDATA_ROOT}/logs/RepoWeaver-YYYY-MM-DD.log` (rotating).  
- **Config**: `${APPDATA_ROOT}/config.json`.  
- **Telemetry**: **OFF** by default. No external calls besides Ollama localhost.

---

## 9) First‑Run UI Wizard (Minimal)

- Page 1: Check Ollama → Install guide or “Continue”  
- Page 2: Pull Models → Show progress; “Continue when done”  
- Page 3: Choose default repo path (optional)  
- Page 4: Done → “Open App” (goes to main UI)

> **Copilot: Make this also work headless** (no UI)—CLI flags `--bootstrap` `--pull-models` for advanced users.

---

## 10) Copilot Execution Prompts (Production‑Only)

### 10.1 “Build the Production App”
```
You are to build RepoWeaver as a PRODUCTION all‑in‑one app (no dev servers).

Implement exactly:
- Frontend compiled to frontend/dist and served by FastAPI as static files.
- FastAPI runs on 127.0.0.1:19191 and exposes /api/* and serves the SPA at /.
- Persistent app‑data folders as specified in RepoWeaver.md §2.
- First‑run bootstrap flow §3 (create paths, check Ollama, pull models, start ollama serve).
- ChromaDB persistent path under the app‑data root.
- Health monitoring of the Ollama process.
- One entrypoint binary built with PyInstaller (packaging/pyinstaller.spec). This binary opens a browser to http://localhost:19191 after the server is ready.
- (Optional) Electron/Tauri wrapper that launches the backend binary as a child process and shows the UI in a native window.

Do not create `npm run dev` or run Vite dev server. Build the SPA and let FastAPI serve it.
```

### 10.2 “Package It for My OS”
```
Package RepoWeaver for my OS as a single distributable:
- Windows: RepoWeaver.exe
- macOS: RepoWeaver.app (or binary)
- Linux: repo-weaver

Include frontend/dist inside the package so the app works offline out of the box. Ensure first‑run bootstrap executes as defined.
```

### 10.3 “Create One‑Click Launchers”
```
Create the launch scripts:
- scripts/run_windows.ps1
- scripts/run_mac.command
- scripts/run_linux.sh

Each script should:
- Start the backend (binary or python -m run) on 127.0.0.1:19191
- Open the UI (browser) when ready
- Trap exit and shut down child processes cleanly
```

---

## 11) Non‑Goals & Guardrails
- **No docker required** (okay to add later, not necessary for all‑in‑one).  
- **No cloud calls**; everything must function offline after models are pulled.  
- **No dev servers** in production run paths.  
- **Avoid breaking ports**: must use 19191 by default; expose config.json override only.

---

## 12) Acceptance Checklist
- [ ] Double‑click `RepoWeaver.exe` → UI opens → works with no extra terminals.  
- [ ] Closing the window/process shuts down everything cleanly.  
- [ ] Restarting the app remembers prior state (persistent DB + config).  
- [ ] Without internet, app still runs (assuming models already pulled).  
- [ ] Fresh machine: first‑run wizard guides to install/pull then runs.  
- [ ] No “npm run dev”, no “uvicorn main:app --reload” instructions in user docs.  
- [ ] Logs are written to app‑data/logs and rotate.  

---

## 13) Why This Design Solves Your Issue
- **No more local dev chores**: compiled SPA + backend serves static → **single process**.
- **Persistence**: Chroma & config live in app‑data → survives reboots, no temp paths.
- **One click**: packaged binary opens the app and handles Ollama + models behind the scenes.
- **Optional native window**: Electron/Tauri wrapper gives a “real app” feel without extra servers.

---

### End of Spec — Build Exactly This
