# AgentForge - Setup Guide

## Prerequisites

- **Python 3.12+**
- **Node.js 18+** and **npm**
- **Git**

Optional (for production):
- Docker & Docker Compose
- PostgreSQL 16
- ChromaDB

## Quick Start (Development)

Development uses SQLite — no external database needed.

### 1. Clone the repository

```bash
git clone https://github.com/gitjuzer/agentforge.git
cd agentforge
```

### 2. Backend setup

```bash
cd backend

# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Linux/macOS
# .venv\Scripts\activate    # Windows

# Install dependencies
pip install -e ".[dev]"

# Create a .env file (optional — defaults work for dev)
cat > .env << 'EOF'
DATABASE_URL=sqlite+aiosqlite:///./dev.db
SECRET_KEY=change-me-in-production
ANTHROPIC_API_KEY=your-key-here
EOF

# Seed the database with sample data
PYTHONPATH=. DATABASE_URL="sqlite+aiosqlite:///./dev.db" python3 scripts/seed_data.py

# Start the backend
PYTHONPATH=. DATABASE_URL="sqlite+aiosqlite:///./dev.db" python3 -m uvicorn app.main:app --host 0.0.0.0 --port 3001 --reload
```

The backend API will be available at `http://localhost:3001`.

### 3. Frontend setup

Open a new terminal:

```bash
cd frontend

# Install dependencies
npm install

# Start the dev server
npx vite --host 0.0.0.0 --port 3000
```

The frontend will be available at `http://localhost:3000`.
The Vite dev server proxies `/api` and `/ws` requests to the backend on port 3001.

### 4. Access the app

Open `http://localhost:3000` in your browser.

**Default credentials** (created by seed script):
- Email: `admin@agentforge.dev`
- Password: `admin123`

## Docker Setup (Production-like)

```bash
# Set your Anthropic API key
export ANTHROPIC_API_KEY=your-key-here

# Start all services (PostgreSQL, ChromaDB, Backend)
docker-compose up -d

# Backend will be at http://localhost:8080
# PostgreSQL at localhost:5432
# ChromaDB at localhost:8000
```

Note: The Docker setup does not include the frontend. Run the frontend separately with `npm run build` and serve the `dist/` folder, or use `npm run dev` for development.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `postgresql://user:password@localhost/agentforge` | Database connection string. Use `sqlite+aiosqlite:///./dev.db` for dev. |
| `SECRET_KEY` | `your-secret-key-change-in-production` | JWT signing key. **Change in production.** |
| `ANTHROPIC_API_KEY` | _(empty)_ | Anthropic API key for LLM features. |
| `CHROMADB_HOST` | `localhost` | ChromaDB host for vector storage. |
| `CHROMADB_PORT` | `8000` | ChromaDB port. |
| `DEBUG` | `false` | Enable debug mode. |
| `LOG_LEVEL` | `INFO` | Logging level. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | JWT access token lifetime. |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | JWT refresh token lifetime. |
| `CORS_ORIGINS` | `["http://localhost:3000", "http://localhost:8080"]` | Allowed CORS origins. |

## Project Structure

```
agentforge/
├── backend/
│   ├── app/
│   │   ├── api/          # REST & WebSocket endpoints
│   │   ├── core/         # Config, database, security
│   │   ├── models/       # SQLAlchemy models
│   │   ├── schemas/      # Pydantic schemas
│   │   ├── services/     # Business logic
│   │   ├── router/       # Adaptive model routing
│   │   ├── skills/       # Skill detection & calibration
│   │   ├── memory/       # Memory management
│   │   └── main.py       # FastAPI app entry point
│   ├── scripts/          # Seed data, migrations
│   └── pyproject.toml    # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── pages/        # Dashboard, TaskBoard, Chat, Metrics, etc.
│   │   ├── components/   # Reusable UI components
│   │   ├── stores/       # Zustand state management
│   │   ├── hooks/        # Custom React hooks
│   │   └── utils/        # API client, helpers
│   ├── package.json      # Node dependencies
│   └── vite.config.ts    # Vite configuration
└── docker-compose.yml    # Docker services
```

## Running Tests

```bash
# Backend tests
cd backend
PYTHONPATH=. pytest

# Frontend tests
cd frontend
npm test
```

## Common Issues

**"Module not found" errors in backend:**
Make sure you're running with `PYTHONPATH=.` from the `backend/` directory.

**Frontend can't reach backend:**
Verify the backend is running on port 3001. The Vite proxy in `vite.config.ts` forwards `/api` to `http://localhost:3001`.

**Database errors:**
For a fresh start, delete `backend/dev.db` and re-run the seed script.
