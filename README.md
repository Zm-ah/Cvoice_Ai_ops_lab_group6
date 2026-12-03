# cvoice

> Talk to your CV. Upload a resume and cover letter, get a profile summary, and chat or talk with a bot that speaks as the person behind the documents.

![Profile page](docs/screenshots/profile.png)

<!-- TODO: add the link to the app on Azure here -->

## What it does

Recruiters read many CVs, but a CV cannot answer questions. In cvoice you can ask the CV directly. The people in the screenshots are made up.

### Upload

Upload a CV, a cover letter and similar documents as PDF, TXT or Markdown. A longer and more descriptive CV gives better answers.

![Upload page](docs/screenshots/upload.png)

### Profile

The page at the top of this README. It shows key numbers such as years of experience, a short summary, a menu with the person's jobs and their skills.

### Chat

Ask questions and get answers as if you talked to the person. The bot searches only that person's documents.

![Chat page](docs/screenshots/chat.png)

### Voice

Record a question and hear the answer. Choose between a female and a male voice.

![Voice page](docs/screenshots/voice.png)

### Job match

Match a profile against a job ad. This page is being built.

## Tech stack

| Part | What we use |
|---|---|
| Frontend | Streamlit |
| Backend | FastAPI |
| Agents | PydanticAI |
| Language model and embeddings | Nvidia Build |
| Vector store | LanceDB |
| Voice | Groq: Whisper (speech to text) and Orpheus (text to speech) |
| Traces, prompt versions and evals | Logfire and Pydantic Evals |
| Packages and containers | uv and Docker |
| CI | GitHub Actions: ruff and pytest on every pull request |

## Architecture

![Architecture diagram](docs/architecture/architecture.png)

- `backend/`: FastAPI service that serves the models and agents.
- `backend/evals/`: evals with an LLM judge, see [its README](backend/evals/README.md).
- `frontend/`: Streamlit app for the user interface.
- `dockerfiles/` and `docker-compose.yaml`: run everything with Docker.
- `docs/`: working agreement, architecture notes and screenshots.

Each part is described in [docs/architecture/architecture.md](docs/architecture/architecture.md).

## Setup

```bash
git clone https://github.com/Zm-ah/Cvoice_Ai_ops_lab_group6.git
cd Cvoice_Ai_ops_lab_group6
cp .env.example .env             # then fill in your own keys
```

| Key | Needed for |
|---|---|
| `NVIDIA_API` | Upload, profile and chat. The app does not work without it |
| `GROQ_API_KEY` | Voice. Accept the terms for [Orpheus](https://console.groq.com/playground?model=canopylabs%2Forpheus-v1-english) in Groq first, otherwise the bot cannot speak |
| `LOGFIRE_TOKEN`, `LOGFIRE_API_KEY` | Traces and prompt versions, see [docs/logfire_trace_and_prompts.md](docs/logfire_trace_and_prompts.md). Optional |

`.env` is never committed.

## Run

**With Docker** (starts both, no other installation needed):

```bash
docker compose up --build
```

**Locally**: install [uv](https://docs.astral.sh/uv/) first. Then:

```bash
uv sync --all-packages
uv run pre-commit install        # runs ruff automatically before each commit
```

`uv sync --all-packages` creates one `.venv` in the root and installs both `backend` and `frontend`. Run it again after every `git pull`.

Start the app in two terminals:

```bash
# Terminal 1: backend
uv run uvicorn cvoice_backend.api:app --reload

# Terminal 2: frontend
cd frontend
uv run streamlit run src/cvoice_frontend/app.py
```

- Backend: http://localhost:8000 (API docs at `/docs`)
- Frontend: http://localhost:8501

No CV at hand? Upload one from `backend/src/data/sample_profiles/`.

## Tests

```bash
uv run ruff check
uv run pytest backend/tests frontend/tests
```

## Adding a package

```bash
uv add --package cvoice-backend <package>    # or cvoice-frontend
```

Commit both the `pyproject.toml` and `uv.lock`. Everyone else runs `uv sync --all-packages` after pulling.

## Working agreement

See [docs/working-agreement.md](docs/working-agreement.md).

## Team

- Zakaria
- Marcus
- Nasser
- Zineb
