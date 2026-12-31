# PocketLM

PocketLM is a local-first document Q&A app. Django serves both the web interface and the REST API; Ollama runs the local language model. The frontend has no Node.js or npm dependencies.

## Requirements

- Python 3.12 or newer
- Ollama installed and available on your machine

## Windows quick start

On Windows, the installer can install missing prerequisites automatically:

- If Python 3.12+ is missing, `install.bat` tries to install Python through `winget`.
- If Ollama is missing, `install.bat` tries `winget` first, then downloads and launches the official Ollama installer.
- If `winget` is unavailable or either installation fails, install Python 3.12+ or Ollama manually and rerun `install.bat`.

1. Extract the project folder and open it in File Explorer.
2. Double-click `install.bat`. It checks for Python and Ollama, attempts installation when either is missing, creates `myenv`, installs the requirements, creates `.env` from `.env.example` without replacing an existing `.env`, applies migrations, and downloads the default Ollama model.
3. When installation finishes, double-click `PocketLM.bat`. It starts Ollama if needed, launches Django, and opens the app in your browser at [http://127.0.0.1:8000](http://127.0.0.1:8000).

Python auto-install requires `winget`; if it is unavailable, install Python 3.12+ manually and rerun `install.bat`. Ollama installation tries `winget` first, then the official Windows installer.

## First-time setup

Run these commands from the project root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If you already have this project's `myenv` environment, activate that instead:

```sh
source myenv/bin/activate
python -m pip install -r requirements.txt
```

## Start the app

1. In a terminal, download the default model:

   ```sh
   ollama pull qwen2.5:1.5b
   ```

2. Make sure the Ollama service is running. If it is not already running as a service, start it and leave this terminal open:

   ```sh
   ollama serve
   ```

3. In another terminal, from the project root, activate the Python environment and start Django:

   ```sh
   source .venv/bin/activate
   python manage.py migrate
   python manage.py runserver
   ```

   If you are using the existing `myenv` environment, activate `myenv` instead of `.venv`.

4. Open [http://localhost:8000](http://localhost:8000) in your browser. Upload a TXT, PDF, or DOCX file, select it, and ask a question. Use the delete button beside a document in the library to remove the file and its chat history.

Stop Django and Ollama with `Ctrl+C` in their respective terminals.

## Configuration

The backend defaults to the Ollama URL `http://localhost:11434` and model `qwen2.5:1.5b`. Set `OLLAMA_BASE_URL` or `OLLAMA_MODEL` in the environment (or the backend's `.env` file) if you use different values. Pull the model you configure before asking questions.

The UI defaults to the API URL `http://localhost:8000`. To override it, set `POCKETLM_API_BASE_URL` before starting Django. For example:

```sh
POCKETLM_API_BASE_URL=http://127.0.0.1:8000 python manage.py runserver
```

The SQLite database and uploaded files are stored locally. Chat history is saved in browser `localStorage` per document; use **Clear chat** in the document workspace to remove that document's saved conversation. Documents are split into 500-word chunks by the backend during upload.
