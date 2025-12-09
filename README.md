# Dynamic Claude Agent Framework

A flexible FastAPI-based framework for creating Claude agents with dynamically configurable tools and skills. Users can select capabilities through a frontend, and the API instantiates agents with exactly those capabilities.

## Features

- **Dynamic Tool Selection**: Register custom tools and enable/disable them per agent session
- **Skill System**: Load specialized knowledge and workflows from SKILL.md files
- **Frontend-Friendly API**: Full discovery endpoints for building configuration UIs
- **Session Management**: Create, query, and manage multiple agent sessions
- **Streaming Support**: SSE streaming for real-time responses
- **Presets**: Save and share agent configurations
- **Docker Ready**: Production-ready containerization

## Quick Start

### 1. Install Dependencies

```bash
# Optional: virtual env
python -m venv venv
source venv/bin/activate

# Install requirements
pip install -r requirements.txt
```

### 2. Set API Key

```bash
export ANTHROPIC_API_KEY=your-api-key
```

OR

```bash
touch app/.env
echo "ANTHROPIC_API_KEY=sk-ant-your-actual-key-here" > .env # set API key
```

### 3.a. Run the Server

From root, run the API:

```bash
python -m uvicorn app.api:app --reload
```

### 3.b. Run the FE

```bash
cd frontend
npm install
npm run dev # available at port 3000
```

### 4. Try It Out

```bash
# Get available capabilities
curl http://localhost:8000/capabilities

# Create a session
curl -X POST http://localhost:8000/sessions \
  -H "Content-Type: application/json" \
  -d '{
    "config": {
      "name": "Research Assistant",
      "tool_ids": ["web_search", "summarize_text"],
      "skill_ids": ["research-methodology"],
      "builtin_tools": ["Read", "Write", "Bash"]
    }
  }'

# Query the agent
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "your-session-id",
    "prompt": "Research recent developments in AI agents"
  }'
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend                              │
│  (Tool/Skill Selection UI, Chat Interface)                  │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                     FastAPI Server                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │  Discovery  │  │   Session   │  │      Query          │  │
│  │  Endpoints  │  │  Management │  │    Endpoints        │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                    Agent Factory                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐  │
│  │    Tool     │  │    Skill    │  │   Claude SDK        │  │
│  │  Registry   │  │   Registry  │  │   Client Builder    │  │
│  └─────────────┘  └─────────────┘  └─────────────────────┘  │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  Claude Agent SDK                            │
│  (MCP Servers, Claude Code CLI, Tools)                      │
└─────────────────────────────────────────────────────────────┘
```

## API Endpoints

### Discovery

| Endpoint        | Method | Description                                 |
| --------------- | ------ | ------------------------------------------- |
| `/capabilities` | GET    | Get all available tools, skills, and models |
| `/tools`        | GET    | List tools with optional filtering          |
| `/skills`       | GET    | List skills with optional filtering         |
| `/skills/{id}`  | GET    | Get full skill details including content    |

### Configuration

| Endpoint    | Method | Description                     |
| ----------- | ------ | ------------------------------- |
| `/validate` | POST   | Validate an agent configuration |

### Sessions

| Endpoint         | Method | Description                |
| ---------------- | ------ | -------------------------- |
| `/sessions`      | POST   | Create a new agent session |
| `/sessions`      | GET    | List active sessions       |
| `/sessions/{id}` | GET    | Get session details        |
| `/sessions/{id}` | DELETE | Destroy a session          |

### Queries

| Endpoint        | Method | Description                            |
| --------------- | ------ | -------------------------------------- |
| `/query`        | POST   | Query an agent (returns when complete) |
| `/query/stream` | POST   | Query with SSE streaming               |

### Presets

| Endpoint                    | Method | Description                |
| --------------------------- | ------ | -------------------------- |
| `/presets`                  | GET    | List saved presets         |
| `/presets`                  | POST   | Create a preset            |
| `/presets/{id}`             | GET    | Get preset details         |
| `/presets/{id}/instantiate` | POST   | Create session from preset |

## Adding Custom Tools

```python
# app/my_tools.py
from app.registry import tool_registry, ToolCategory

@tool_registry.register(
    name="my_tool",
    description="What this tool does",
    category=ToolCategory.CUSTOM,
    input_schema={
        "type": "object",
        "properties": {
            "param1": {"type": "string", "description": "First parameter"}
        },
        "required": ["param1"]
    },
    tags=["custom", "example"],
)
async def my_tool(args):
    result = do_something(args["param1"])
    return {
        "content": [{"type": "text", "text": result}]
    }
```

Then import in your app initialization:

```python
from . import my_tools  # Registers tools on import
```

## Adding Skills

Create a SKILL.md file in `app/skills/your-skill/`:

```markdown
---
id: your-skill
name: Your Skill Name
description: What this skill provides
skill_type: workflow # domain_knowledge, workflow, output_format, persona
requires_tools: [tool1, tool2]
tags: [tag1, tag2]
---

# Your Skill

Instructions and knowledge for the agent...
```

## Frontend Integration

### Fetching Capabilities

```typescript
// Fetch all available tools and skills
const response = await fetch("/capabilities");
const { tools, skills, builtin_tools, models } = await response.json();

// Display in a selection UI
tools.tools.forEach((category) => {
  category.forEach((tool) => {
    // Render tool checkbox with tool.name, tool.description
  });
});
```

### Creating a Session

```typescript
const response = await fetch("/sessions", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    config: {
      name: "My Agent",
      tool_ids: selectedTools, // ['web_search', 'calculate']
      skill_ids: selectedSkills, // ['research-methodology']
      builtin_tools: ["Read", "Bash"],
    },
  }),
});
const { session_id } = await response.json();
```

### Streaming Queries

```typescript
const eventSource = new EventSource("/query/stream", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ session_id, prompt: userMessage }),
});

eventSource.addEventListener("message", (e) => {
  const message = JSON.parse(e.data);
  appendToChat(message);
});

eventSource.addEventListener("done", () => {
  eventSource.close();
});
```

## Docker Deployment

### Build and Run

```bash
# Build the image
docker build -t agent-framework .

# Run with API key
docker run -p 8000:8000 -e ANTHROPIC_API_KEY=your-key agent-framework
```

### Docker Compose

```bash
# Set your API key
export ANTHROPIC_API_KEY=your-key

# Start the service
docker-compose up -d
```

### Kubernetes

See the `k8s/` directory for example manifests (create based on your needs):

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: agent-api
spec:
  replicas: 2
  template:
    spec:
      containers:
        - name: agent-api
          image: your-registry/agent-framework:latest
          env:
            - name: ANTHROPIC_API_KEY
              valueFrom:
                secretKeyRef:
                  name: anthropic-secrets
                  key: api-key
```

## Configuration Options

### Agent Configuration

| Field             | Type     | Default                 | Description                                   |
| ----------------- | -------- | ----------------------- | --------------------------------------------- |
| `name`            | string   | "Assistant"             | Agent display name                            |
| `tool_ids`        | string[] | []                      | Custom tools to enable                        |
| `skill_ids`       | string[] | []                      | Skills to enable                              |
| `builtin_tools`   | string[] | ["Read","Write","Bash"] | Claude Code tools                             |
| `max_turns`       | int      | 10                      | Max agent iterations                          |
| `model`           | string   | "claude-sonnet-4-5"     | Model to use                                  |
| `permission_mode` | string   | "default"               | "default", "acceptEdits", "bypassPermissions" |

### Built-in Tools

These are Claude Code's native tools:

- `Read` - Read file contents
- `Write` - Write to files
- `Edit` - Edit files
- `Bash` - Execute shell commands
- `Glob` - Find files by pattern
- `Grep` - Search file contents
- `LS` - List directory
- `WebFetch` - Fetch URL content
- `WebSearch` - Search the web

## Production Considerations

1. **Authentication**: Add API key or OAuth authentication
2. **Rate Limiting**: Implement per-user rate limits
3. **Session Storage**: Use Redis for distributed session storage
4. **Logging**: Add structured logging and tracing
5. **Monitoring**: Add Prometheus metrics endpoint
6. **Security**: Run containers as non-root, use network policies

## License

MIT
