# Claude Code Handoff: Dynamic Agent Framework

## Project Summary

A monorepo with FastAPI backend + React frontend that lets users dynamically configure Claude agents. Users pick tools and skills in the UI, the API instantiates an agent with those exact capabilities using the Claude Agent SDK.

## Architecture

```
Frontend (React/Vite on :3000)
    → /api proxy → FastAPI API (:8000)
    → Agent Factory (builds ClaudeSDKClient with selected capabilities)
    → Claude Agent SDK (wraps Claude Code CLI)
```

## Project Structure

```
dynamic-agent-framework/
├── app/                      # Python backend
│   ├── __init__.py
│   ├── api.py               # FastAPI endpoints
│   ├── factory.py           # Agent factory
│   ├── models.py            # Pydantic models
│   ├── builtin_tools.py     # Example tools
│   ├── registry/
│   │   ├── tools.py         # Tool registry
│   │   └── skills.py        # Skill registry
│   └── skills/              # SKILL.md files
├── frontend/                 # React frontend
│   ├── package.json
│   ├── vite.config.ts       # Proxies /api → :8000
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx          # Main UI components
│   │   └── index.css
│   └── index.html
├── package.json             # Root monorepo scripts
├── requirements.txt         # Python deps
└── .env.example
```

## To Get Running

### 1. Backend Setup

```bash
# Install Python deps
pip install -r requirements.txt

# Add python-dotenv (not yet in requirements.txt)
pip install python-dotenv

# Add to top of app/api.py:
from dotenv import load_dotenv
load_dotenv()

# Create .env file
echo "ANTHROPIC_API_KEY=sk-ant-..." > .env

# Run backend
uvicorn app.api:app --reload --port 8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

### 3. Open http://localhost:3000

The frontend proxies `/api/*` to `localhost:8000` via vite.config.ts.

## Quick Test (Backend Only)

```bash
curl http://localhost:8000/capabilities
```

## Prerequisites

- Python 3.10+
- Node.js (Claude Agent SDK bundles Claude Code CLI which requires it)
- `ANTHROPIC_API_KEY` set

## What's Built

- ✅ Tool registry with decorator-based registration
- ✅ Skill registry with SKILL.md file loading
- ✅ Agent factory for dynamic instantiation
- ✅ Full REST API with SSE streaming
- ✅ Pydantic models for validation
- ✅ Example tools and skills
- ✅ Dockerfile and docker-compose.yml
- ✅ Example React frontend component

## What May Need Work

- Add `python-dotenv` for .env file support
- Test the full flow end-to-end
- May need to adjust Claude Agent SDK imports based on actual package structure
- Add authentication/authorization for production
- Add proper error handling for missing Node.js

## API Quick Reference

```bash
# Get available tools/skills
GET /capabilities

# Create session with selected tools/skills
POST /sessions
{"config": {"name": "My Agent", "tool_ids": ["web_search"], "skill_ids": ["research-methodology"]}}

# Query (returns when complete)
POST /query
{"session_id": "...", "prompt": "Hello"}

# Query with streaming
POST /query/stream
{"session_id": "...", "prompt": "Hello"}
```

## Notes

- The Claude Agent SDK spawns Claude Code CLI as a subprocess
- Custom tools run in-process via MCP servers (no separate process)
- Skills inject content into the system prompt
- Sessions are stored in-memory (use Redis for production)
