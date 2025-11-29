# RepoWeaver (Production Build)

RepoWeaver is a local AI codebase intelligence engine. This version is designed to run as a standalone application.

## Prerequisites

- Python 3.10 or 3.11 (Chromadb currently requires Pydantic v1 compatibility which is not available on Python 3.14 or newer)
- Node.js 18+ (for building frontend)
- Ollama (installed)

## Building the Application

1.  **Build Frontend**
    ```bash
    cd frontend
    npm install
    npm run build
    cd ..
    ```

2.  **Install Backend Dependencies**
    ```bash
    pip install -r backend/requirements.txt
    ```

## Running

### Windows
Run the PowerShell script:
```powershell
.\scripts\run_windows.ps1
```

### Linux / macOS
Run the shell script:
```bash
./scripts/run_linux.sh
# or
./scripts/run_mac.command
```

The application will:
1.  Bootstrap (check Ollama, pull models, initialize storage).
2.  Start the backend server on port 19191.
3.  Open your default browser to `http://localhost:19191`.

### First-Run Wizard

On the first launch you will see a wizard in the UI confirming:

1.  **Ollama installed and running** – the app attempts to start `ollama serve` if possible.
2.  **Models available** – `qwen2.5-coder:14b` and `nomic-embed-text` are pulled automatically.
3.  Once everything is ready the wizard dismisses itself and the chat UI is revealed.

You can rerun these checks at any time via the **Run Bootstrap** button or `POST /api/bootstrap`.

## Packaging (Optional)

To create a single executable:

1.  Install PyInstaller: `pip install pyinstaller`
2.  Run:
    ```bash
    pyinstaller packaging/pyinstaller.spec
    ```
3.  The executable will be in `dist/RepoWeaver`.

## Data Locations

Persistent data is stored in your OS application data folder:
- **Windows**: `%LOCALAPPDATA%\RepoWeaver`
- **macOS**: `~/Library/Application Support/RepoWeaver`
- **Linux**: `~/.local/share/RepoWeaver`

Inside this folder you will find:
- `chroma/` – vector database for repository embeddings.
- `logs/` – rotating log files for diagnostics.
- `config.json` – user configuration (port, model names, feature flags).
- `first_run_done` – bootstrap marker file.

Logs rotate automatically and are helpful when packaging the application for distribution.
