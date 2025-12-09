"""
Dynamic Agent API - FastAPI application for managing Claude agents.

This API allows frontends to:
1. Discover available tools and skills
2. Configure and create agent sessions
3. Query agents with selected capabilities
4. Manage session lifecycle
"""

import asyncio
import time
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Dict, List, Optional

from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sse_starlette.sse import EventSourceResponse
import json

from .models import (
    AgentConfigRequest,
    AgentConfigValidation,
    CreateSessionRequest,
    CreateSessionResponse,
    QueryRequest,
    QueryResponse,
    AgentMessage,
    MessageContent,
    SessionInfo,
    ListSessionsResponse,
    HealthResponse,
    CapabilitiesResponse,
    ToolManifest,
    SkillManifest,
    AgentPreset,
    PresetListResponse,
)
from .factory import AgentFactory, AgentConfig, AgentInstance
from .registry import tool_registry, skill_registry


# ============ Application Setup ============

# Global factory instance
agent_factory = AgentFactory()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler for startup/shutdown."""
    # Startup: Load skills from default directories
    from pathlib import Path
    
    # Load built-in skills
    skills_dir = Path(__file__).parent / "skills"
    if skills_dir.exists():
        skill_registry.load_from_directory(skills_dir)
    
    # Import built-in tools to register them
    from . import builtin_tools
    
    print(f"Loaded {len(tool_registry.get_all())} tools")
    print(f"Loaded {len(skill_registry.get_all())} skills")
    
    # Start background cleanup task
    cleanup_task = asyncio.create_task(periodic_cleanup())
    
    yield
    
    # Shutdown: Clean up all agents
    cleanup_task.cancel()
    for agent_id in list(agent_factory._active_agents.keys()):
        await agent_factory.destroy_agent(agent_id)


async def periodic_cleanup():
    """Periodically clean up idle sessions."""
    while True:
        try:
            await asyncio.sleep(300)  # Every 5 minutes
            cleaned = await agent_factory.cleanup_inactive(max_idle_seconds=3600)
            if cleaned > 0:
                print(f"Cleaned up {cleaned} idle sessions")
        except asyncio.CancelledError:
            break
        except Exception as e:
            print(f"Cleanup error: {e}")


app = FastAPI(
    title="Dynamic Agent API",
    description="API for creating and managing Claude agents with dynamic tool/skill selection",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============ Discovery Endpoints ============

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        version="0.1.0",
        active_sessions=len(agent_factory._active_agents),
    )


@app.get("/capabilities", response_model=CapabilitiesResponse)
async def get_capabilities():
    """
    Get all available capabilities (tools, skills, models).
    Use this to populate the frontend's configuration UI.
    """
    return CapabilitiesResponse(
        tools=ToolManifest(**tool_registry.get_frontend_manifest()),
        skills=SkillManifest(**skill_registry.get_frontend_manifest()),
        builtin_tools=[
            "Read", "Write", "Edit", "Bash", "Glob", "Grep",
            "LS", "WebFetch", "WebSearch", "TodoRead", "TodoWrite",
        ],
        models=[
            "claude-sonnet-4-5-20250929",
            "claude-opus-4-5-20251101",
            "claude-haiku-3-5-20241022",
        ],
    )


@app.get("/tools")
async def list_tools(
    category: Optional[str] = Query(None, description="Filter by category"),
    tags: Optional[str] = Query(None, description="Comma-separated tags to filter by"),
):
    """List available tools with optional filtering."""
    manifest = tool_registry.get_frontend_manifest()
    
    if category:
        manifest["tools"] = {
            k: v for k, v in manifest["tools"].items() 
            if k == category
        }
    
    if tags:
        tag_list = [t.strip() for t in tags.split(",")]
        filtered_tools = tool_registry.get_by_tags(tag_list)
        tool_names = {t.name for t in filtered_tools}
        for cat in manifest["tools"]:
            manifest["tools"][cat] = [
                t for t in manifest["tools"][cat] 
                if t["name"] in tool_names
            ]
    
    return manifest


@app.get("/skills")
async def list_skills(
    skill_type: Optional[str] = Query(None, description="Filter by skill type"),
    tags: Optional[str] = Query(None, description="Comma-separated tags to filter by"),
):
    """List available skills with optional filtering."""
    manifest = skill_registry.get_frontend_manifest()
    
    if skill_type:
        manifest["skills"] = {
            k: v for k, v in manifest["skills"].items()
            if k == skill_type
        }
    
    if tags:
        tag_list = [t.strip() for t in tags.split(",")]
        filtered_skills = skill_registry.get_by_tags(tag_list)
        skill_ids = {s.id for s in filtered_skills}
        for stype in manifest["skills"]:
            manifest["skills"][stype] = [
                s for s in manifest["skills"][stype]
                if s["id"] in skill_ids
            ]
    
    return manifest


@app.get("/skills/{skill_id}")
async def get_skill_detail(skill_id: str):
    """Get full details of a skill including content."""
    skill = skill_registry.get(skill_id)
    if not skill:
        raise HTTPException(status_code=404, detail=f"Skill {skill_id} not found")
    
    return {
        **skill.to_frontend_schema(),
        "content": skill.content,  # Include full content
    }


# ============ Configuration Validation ============

@app.post("/validate", response_model=AgentConfigValidation)
async def validate_config(config: AgentConfigRequest):
    """
    Validate an agent configuration before creating a session.
    Returns validation results including any conflicts or missing dependencies.
    """
    errors = []
    warnings = []
    
    # Validate tools
    tool_validation = tool_registry.validate_tool_selection(config.tool_ids)
    
    # Validate skills
    all_tools = config.tool_ids + config.builtin_tools
    skill_validation = skill_registry.validate_skill_selection(
        config.skill_ids,
        selected_tools=all_tools
    )
    
    # Build error/warning messages
    if tool_validation["invalid"]:
        errors.append(f"Invalid tools: {', '.join(tool_validation['invalid'])}")
    
    if skill_validation["invalid"]:
        errors.append(f"Invalid skills: {', '.join(skill_validation['invalid'])}")
    
    if skill_validation["conflicts"]:
        for conflict in skill_validation["conflicts"]:
            errors.append(
                f"Skill '{conflict['skill']}' conflicts with '{conflict['conflicts_with']}'"
            )
    
    if skill_validation["missing_tools"]:
        for missing in skill_validation["missing_tools"]:
            warnings.append(
                f"Skill '{missing['skill']}' requires tool '{missing['requires']}'"
            )
    
    if tool_validation["requires_auth"]:
        for auth_req in tool_validation["requires_auth"]:
            warnings.append(
                f"Tool '{auth_req['name']}' requires {auth_req['auth_type']} authentication"
            )
    
    return AgentConfigValidation(
        valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        valid_tools=tool_validation["valid"],
        invalid_tools=tool_validation["invalid"],
        tools_requiring_auth=tool_validation["requires_auth"],
        valid_skills=skill_validation["valid"],
        invalid_skills=skill_validation["invalid"],
        skill_conflicts=skill_validation["conflicts"],
        missing_tool_dependencies=skill_validation["missing_tools"],
    )


# ============ Session Management ============

@app.post("/sessions", response_model=CreateSessionResponse)
async def create_session(request: CreateSessionRequest):
    """
    Create a new agent session with the specified configuration.
    Returns a session ID to use for subsequent queries.
    """
    # Validate first
    validation = await validate_config(request.config)
    if not validation.valid:
        raise HTTPException(
            status_code=400,
            detail={"message": "Invalid configuration", "errors": validation.errors}
        )
    
    # Convert request to internal config
    config = AgentConfig(
        name=request.config.name,
        description=request.config.description,
        tool_ids=request.config.tool_ids,
        skill_ids=request.config.skill_ids,
        builtin_tools=request.config.builtin_tools,
        base_system_prompt=request.config.base_system_prompt,
        additional_instructions=request.config.additional_instructions,
        max_turns=request.config.max_turns,
        max_tokens=request.config.max_tokens,
        permission_mode=request.config.permission_mode.value,
        cwd=request.config.cwd,
        model=request.config.model,
        session_id=request.session_id,
    )
    
    # Create agent instance
    instance = await agent_factory.create_agent(config)
    
    return CreateSessionResponse(
        session_id=instance.id,
        agent_name=config.name,
        tools_enabled=config.tool_ids + config.builtin_tools,
        skills_enabled=config.skill_ids,
        created_at=instance.created_at or time.time(),
    )


@app.get("/sessions", response_model=ListSessionsResponse)
async def list_sessions():
    """List all active sessions."""
    sessions = agent_factory.list_agents()
    return ListSessionsResponse(
        sessions=[SessionInfo(**s) for s in sessions],
        total=len(sessions),
    )


@app.get("/sessions/{session_id}")
async def get_session(session_id: str):
    """Get details of a specific session."""
    instance = agent_factory.get_agent(session_id)
    if not instance:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return SessionInfo(
        id=instance.id,
        name=instance.config.name,
        created_at=instance.created_at or 0,
        last_activity=instance.last_activity or 0,
        message_count=instance.message_count,
    )


@app.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    """Delete a session and clean up resources."""
    success = await agent_factory.destroy_agent(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return {"status": "deleted", "session_id": session_id}


# ============ Query Endpoints ============

@app.post("/query", response_model=QueryResponse)
async def query_agent(request: QueryRequest):
    """
    Send a query to an agent session (non-streaming).
    Returns all messages once the agent completes.
    """
    instance = agent_factory.get_agent(request.session_id)
    if not instance:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if not instance.client:
        raise HTTPException(status_code=500, detail="Agent client not initialized")
    
    messages = []
    error = None
    
    try:
        async with instance.client as client:
            await client.query(request.prompt)
            
            async for msg in client.receive_response():
                # Convert SDK message to our format
                messages.append(_convert_message(msg))
        
        instance.last_activity = time.time()
        instance.message_count += 1
        
    except Exception as e:
        error = str(e)
    
    return QueryResponse(
        session_id=request.session_id,
        messages=messages,
        completed=error is None,
        error=error,
    )


@app.post("/query/stream")
async def query_agent_stream(request: QueryRequest):
    """
    Send a query to an agent session with SSE streaming.
    Returns messages as they arrive via Server-Sent Events.
    """
    instance = agent_factory.get_agent(request.session_id)
    if not instance:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if not instance.client:
        raise HTTPException(status_code=500, detail="Agent client not initialized")
    
    async def event_generator() -> AsyncIterator[Dict[str, Any]]:
        try:
            async with instance.client as client:
                await client.query(request.prompt)
                
                async for msg in client.receive_response():
                    yield {
                        "event": "message",
                        "data": json.dumps(_convert_message(msg).model_dump())
                    }
            
            instance.last_activity = time.time()
            instance.message_count += 1
            
            yield {"event": "done", "data": json.dumps({"completed": True})}
            
        except Exception as e:
            yield {
                "event": "error",
                "data": json.dumps({"error": str(e)})
            }
    
    return EventSourceResponse(event_generator())


# ============ Preset Endpoints ============

# In-memory preset storage (use a database in production)
_presets: Dict[str, AgentPreset] = {}


@app.get("/presets", response_model=PresetListResponse)
async def list_presets(
    tags: Optional[str] = Query(None, description="Filter by tags"),
    public_only: bool = Query(False, description="Only show public presets"),
):
    """List available agent presets."""
    presets = list(_presets.values())
    
    if public_only:
        presets = [p for p in presets if p.is_public]
    
    if tags:
        tag_list = [t.strip() for t in tags.split(",")]
        presets = [
            p for p in presets
            if any(t in p.tags for t in tag_list)
        ]
    
    return PresetListResponse(presets=presets, total=len(presets))


@app.post("/presets")
async def create_preset(preset: AgentPreset):
    """Create a new agent preset."""
    if preset.id in _presets:
        raise HTTPException(status_code=409, detail="Preset ID already exists")
    
    _presets[preset.id] = preset
    return {"status": "created", "id": preset.id}


@app.get("/presets/{preset_id}")
async def get_preset(preset_id: str):
    """Get a specific preset."""
    preset = _presets.get(preset_id)
    if not preset:
        raise HTTPException(status_code=404, detail="Preset not found")
    return preset


@app.post("/presets/{preset_id}/instantiate", response_model=CreateSessionResponse)
async def instantiate_preset(preset_id: str, session_id: Optional[str] = None):
    """Create a new session from a preset."""
    preset = _presets.get(preset_id)
    if not preset:
        raise HTTPException(status_code=404, detail="Preset not found")
    
    request = CreateSessionRequest(
        config=preset.config,
        session_id=session_id,
    )
    
    return await create_session(request)


# ============ Helper Functions ============

def _convert_message(msg: Any) -> AgentMessage:
    """Convert SDK message to API message format."""
    # Handle different message types from the SDK
    content = []
    
    if hasattr(msg, 'content'):
        for block in msg.content:
            if hasattr(block, 'text'):
                content.append(MessageContent(type="text", text=block.text))
            elif hasattr(block, 'name'):  # Tool use
                content.append(MessageContent(
                    type="tool_use",
                    tool_name=block.name,
                    tool_input=getattr(block, 'input', {}),
                ))
    else:
        # Fallback for simple messages
        content.append(MessageContent(type="text", text=str(msg)))
    
    role = getattr(msg, 'role', 'assistant')
    
    return AgentMessage(
        role=role,
        content=content,
        timestamp=time.time(),
    )
