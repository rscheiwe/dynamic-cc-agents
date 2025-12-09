"""
API Models - Pydantic models for request/response validation.
"""

from pydantic import BaseModel, Field
from typing import Any, Dict, List, Optional
from enum import Enum


# ============ Enums ============

class ToolCategory(str, Enum):
    FILE_SYSTEM = "file_system"
    WEB = "web"
    CODE = "code"
    DATA = "data"
    COMMUNICATION = "communication"
    CUSTOM = "custom"


class SkillType(str, Enum):
    DOMAIN_KNOWLEDGE = "domain_knowledge"
    WORKFLOW = "workflow"
    OUTPUT_FORMAT = "output_format"
    INTEGRATION = "integration"
    PERSONA = "persona"


class PermissionMode(str, Enum):
    DEFAULT = "default"
    ACCEPT_EDITS = "acceptEdits"
    BYPASS = "bypassPermissions"


# ============ Tool Models ============

class ToolSchema(BaseModel):
    """Tool information for frontend display."""
    name: str
    description: str
    category: ToolCategory
    input_schema: Dict[str, Any]
    requires_auth: bool = False
    auth_type: Optional[str] = None
    enabled_by_default: bool = False
    icon: Optional[str] = None
    tags: List[str] = []


class ToolManifest(BaseModel):
    """Complete tool manifest for frontend."""
    version: str
    categories: List[Dict[str, str]]
    tools: Dict[str, List[ToolSchema]]
    total_count: int


# ============ Skill Models ============

class SkillSchema(BaseModel):
    """Skill information for frontend display."""
    id: str
    name: str
    description: str
    skill_type: SkillType
    version: str = "1.0.0"
    author: Optional[str] = None
    requires_tools: List[str] = []
    conflicts_with: List[str] = []
    tags: List[str] = []
    icon: Optional[str] = None
    enabled_by_default: bool = False
    content_preview: str = ""


class SkillManifest(BaseModel):
    """Complete skill manifest for frontend."""
    version: str
    skill_types: List[Dict[str, str]]
    skills: Dict[str, List[SkillSchema]]
    total_count: int


# ============ Agent Configuration Models ============

class AgentConfigRequest(BaseModel):
    """Request to create/configure an agent."""
    name: str = Field(default="Assistant", description="Display name for the agent")
    description: str = Field(default="", description="Agent description")
    
    tool_ids: List[str] = Field(default=[], description="IDs of custom tools to enable")
    skill_ids: List[str] = Field(default=[], description="IDs of skills to enable")
    builtin_tools: List[str] = Field(
        default=["Read", "Write", "Bash"],
        description="Built-in Claude Code tools to enable"
    )
    
    base_system_prompt: Optional[str] = Field(
        default=None,
        description="Override the base system prompt"
    )
    additional_instructions: Optional[str] = Field(
        default=None,
        description="Additional instructions to append"
    )
    
    max_turns: int = Field(default=10, ge=1, le=100)
    max_tokens: Optional[int] = Field(default=None, ge=100, le=100000)
    permission_mode: PermissionMode = Field(default=PermissionMode.DEFAULT)
    
    cwd: Optional[str] = Field(default=None, description="Working directory")
    model: str = Field(default="claude-sonnet-4-5-20250929")
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "Research Assistant",
                "description": "An assistant specialized in research tasks",
                "tool_ids": ["web_search", "summarize"],
                "skill_ids": ["research-methodology"],
                "builtin_tools": ["Read", "Write", "Bash"],
                "max_turns": 15,
            }
        }


class AgentConfigValidation(BaseModel):
    """Validation result for agent configuration."""
    valid: bool
    errors: List[str] = []
    warnings: List[str] = []
    
    # Tool validation
    valid_tools: List[str] = []
    invalid_tools: List[str] = []
    tools_requiring_auth: List[Dict[str, Any]] = []
    
    # Skill validation
    valid_skills: List[str] = []
    invalid_skills: List[str] = []
    skill_conflicts: List[Dict[str, str]] = []
    missing_tool_dependencies: List[Dict[str, str]] = []


# ============ Session Models ============

class CreateSessionRequest(BaseModel):
    """Request to create a new agent session."""
    config: AgentConfigRequest
    session_id: Optional[str] = Field(
        default=None,
        description="Optional custom session ID"
    )


class CreateSessionResponse(BaseModel):
    """Response after creating a session."""
    session_id: str
    agent_name: str
    tools_enabled: List[str]
    skills_enabled: List[str]
    created_at: float


class SessionInfo(BaseModel):
    """Information about an active session."""
    id: str
    name: str
    created_at: float
    last_activity: float
    message_count: int


class ListSessionsResponse(BaseModel):
    """Response listing all active sessions."""
    sessions: List[SessionInfo]
    total: int


# ============ Query Models ============

class QueryRequest(BaseModel):
    """Request to query an agent."""
    prompt: str = Field(..., min_length=1, description="The user's message")
    session_id: str = Field(..., description="Session ID to use")


class MessageContent(BaseModel):
    """A piece of content in a message."""
    type: str  # "text", "tool_use", "tool_result", etc.
    text: Optional[str] = None
    tool_name: Optional[str] = None
    tool_input: Optional[Dict[str, Any]] = None
    tool_result: Optional[Any] = None


class AgentMessage(BaseModel):
    """A message from the agent."""
    role: str  # "assistant", "user", "system"
    content: List[MessageContent]
    timestamp: float


class QueryResponse(BaseModel):
    """Response from a query (non-streaming)."""
    session_id: str
    messages: List[AgentMessage]
    completed: bool
    error: Optional[str] = None


# ============ Preset Models ============

class AgentPreset(BaseModel):
    """A saved agent configuration preset."""
    id: str
    name: str
    description: str
    config: AgentConfigRequest
    icon: Optional[str] = None
    tags: List[str] = []
    created_by: Optional[str] = None
    is_public: bool = False


class PresetListResponse(BaseModel):
    """Response listing available presets."""
    presets: List[AgentPreset]
    total: int


# ============ Health/Status Models ============

class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    version: str
    active_sessions: int


class CapabilitiesResponse(BaseModel):
    """Response describing available capabilities."""
    tools: ToolManifest
    skills: SkillManifest
    builtin_tools: List[str]
    models: List[str]
