"""
Agent Factory - Dynamically creates Claude agents based on configuration.

The factory takes a configuration (selected tools, skills, system prompt, etc.)
and produces a configured ClaudeSDKClient ready for use.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, AsyncIterator
from uuid import uuid4
import asyncio

from claude_agent_sdk import (
    ClaudeAgentOptions,
    ClaudeSDKClient,
    tool as mcp_tool,
    create_sdk_mcp_server,
)

from .registry import tool_registry, skill_registry, ToolDefinition


@dataclass
class AgentConfig:
    """
    Configuration for creating an agent instance.
    This is what the frontend sends to configure an agent.
    """
    # Basic identity
    name: str = "Assistant"
    description: str = ""
    
    # Selected capabilities
    tool_ids: List[str] = field(default_factory=list)
    skill_ids: List[str] = field(default_factory=list)
    
    # Built-in Claude Code tools to enable
    builtin_tools: List[str] = field(default_factory=lambda: ["Read", "Write", "Bash"])
    
    # System prompt customization
    base_system_prompt: Optional[str] = None
    additional_instructions: Optional[str] = None
    
    # Behavior settings
    max_turns: int = 10
    max_tokens: Optional[int] = None
    permission_mode: str = "default"  # "default", "acceptEdits", "bypassPermissions"
    
    # Working directory
    cwd: Optional[str] = None
    
    # Session settings
    session_id: Optional[str] = None
    resume_session: bool = False
    
    # Model selection
    model: str = "claude-sonnet-4-5-20250929"
    
    def to_dict(self) -> Dict[str, Any]:
        """Serialize config for storage/transmission."""
        return {
            "name": self.name,
            "description": self.description,
            "tool_ids": self.tool_ids,
            "skill_ids": self.skill_ids,
            "builtin_tools": self.builtin_tools,
            "base_system_prompt": self.base_system_prompt,
            "additional_instructions": self.additional_instructions,
            "max_turns": self.max_turns,
            "max_tokens": self.max_tokens,
            "permission_mode": self.permission_mode,
            "cwd": self.cwd,
            "model": self.model,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AgentConfig":
        """Deserialize config from storage/transmission."""
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass 
class AgentInstance:
    """
    A running agent instance with its client and metadata.
    """
    id: str
    config: AgentConfig
    client: Optional[ClaudeSDKClient] = None
    created_at: Optional[float] = None
    last_activity: Optional[float] = None
    message_count: int = 0
    
    async def cleanup(self):
        """Clean up resources when done."""
        if self.client:
            # ClaudeSDKClient handles cleanup via context manager
            pass


class AgentFactory:
    """
    Factory for creating and managing dynamic agent instances.
    
    Usage:
        factory = AgentFactory()
        
        # Create agent from config
        config = AgentConfig(
            name="Research Assistant",
            tool_ids=["web_search", "summarize"],
            skill_ids=["research-methodology"],
        )
        
        agent = await factory.create_agent(config)
        
        # Use the agent
        async with agent.client as client:
            await client.query("Research the latest AI trends")
            async for msg in client.receive_response():
                print(msg)
    """
    
    def __init__(self):
        self._active_agents: Dict[str, AgentInstance] = {}
    
    def _build_mcp_server(self, tool_ids: List[str]) -> Optional[Any]:
        """
        Build an in-process MCP server from selected tools.
        """
        if not tool_ids:
            return None
        
        # Get tool definitions from registry
        tools = []
        for tool_id in tool_ids:
            tool_def = tool_registry.get(tool_id)
            if tool_def:
                # Wrap the handler with MCP tool decorator
                wrapped = mcp_tool(
                    tool_def.name,
                    tool_def.description,
                    tool_def.input_schema
                )(tool_def.handler)
                tools.append(wrapped)
        
        if not tools:
            return None
        
        # Create the MCP server
        server = create_sdk_mcp_server(
            name="dynamic-tools",
            version="1.0.0",
            tools=tools
        )
        
        return server
    
    def _build_system_prompt(self, config: AgentConfig) -> str:
        """
        Build the complete system prompt from config.
        """
        sections = []
        
        # Base prompt
        if config.base_system_prompt:
            sections.append(config.base_system_prompt)
        else:
            sections.append(f"""You are {config.name}, an AI assistant.""")
            if config.description:
                sections.append(config.description)
        
        # Add skill content
        if config.skill_ids:
            skill_prompt = skill_registry.build_combined_prompt(config.skill_ids)
            if skill_prompt:
                sections.append(skill_prompt)
        
        # Additional instructions
        if config.additional_instructions:
            sections.append(f"""
<additional_instructions>
{config.additional_instructions}
</additional_instructions>
""")
        
        return "\n\n".join(sections)
    
    def _build_allowed_tools(self, config: AgentConfig) -> List[str]:
        """
        Build the list of allowed tools combining builtins and custom tools.
        """
        allowed = list(config.builtin_tools)
        
        # Add MCP tool references for custom tools
        for tool_id in config.tool_ids:
            tool_def = tool_registry.get(tool_id)
            if tool_def:
                # MCP tools are prefixed with mcp__{server}__{tool}
                allowed.append(f"mcp__dynamic-tools__{tool_def.name}")
        
        return allowed
    
    async def create_agent(self, config: AgentConfig) -> AgentInstance:
        """
        Create a new agent instance from configuration.
        """
        import time
        
        # Generate ID if not provided
        agent_id = config.session_id or str(uuid4())
        
        # Build components
        mcp_server = self._build_mcp_server(config.tool_ids)
        system_prompt = self._build_system_prompt(config)
        allowed_tools = self._build_allowed_tools(config)
        
        # Build options
        options_kwargs = {
            "system_prompt": system_prompt,
            "allowed_tools": allowed_tools,
            "max_turns": config.max_turns,
            "model": config.model,
        }
        
        if mcp_server:
            options_kwargs["mcp_servers"] = {"dynamic-tools": mcp_server}
        
        if config.cwd:
            options_kwargs["cwd"] = config.cwd
        
        if config.max_tokens:
            options_kwargs["max_tokens"] = config.max_tokens
        
        if config.permission_mode == "acceptEdits":
            options_kwargs["permission_mode"] = "acceptEdits"
        elif config.permission_mode == "bypassPermissions":
            options_kwargs["permission_mode"] = "bypassPermissions"
        
        # Handle session resumption
        if config.resume_session and config.session_id:
            options_kwargs["session_id"] = config.session_id
            options_kwargs["resume"] = True
        
        options = ClaudeAgentOptions(**options_kwargs)
        client = ClaudeSDKClient(options=options)
        
        instance = AgentInstance(
            id=agent_id,
            config=config,
            client=client,
            created_at=time.time(),
            last_activity=time.time(),
        )
        
        self._active_agents[agent_id] = instance
        return instance
    
    def get_agent(self, agent_id: str) -> Optional[AgentInstance]:
        """Get an existing agent instance by ID."""
        return self._active_agents.get(agent_id)
    
    async def destroy_agent(self, agent_id: str) -> bool:
        """Destroy an agent instance and clean up resources."""
        instance = self._active_agents.pop(agent_id, None)
        if instance:
            await instance.cleanup()
            return True
        return False
    
    def list_agents(self) -> List[Dict[str, Any]]:
        """List all active agent instances."""
        return [
            {
                "id": inst.id,
                "name": inst.config.name,
                "created_at": inst.created_at,
                "last_activity": inst.last_activity,
                "message_count": inst.message_count,
            }
            for inst in self._active_agents.values()
        ]
    
    async def cleanup_inactive(self, max_idle_seconds: int = 3600) -> int:
        """Clean up agents that have been idle too long."""
        import time
        
        now = time.time()
        to_remove = []
        
        for agent_id, instance in self._active_agents.items():
            if instance.last_activity and (now - instance.last_activity) > max_idle_seconds:
                to_remove.append(agent_id)
        
        for agent_id in to_remove:
            await self.destroy_agent(agent_id)
        
        return len(to_remove)


# Convenience function for creating agents
async def create_agent_from_config(config: AgentConfig) -> AgentInstance:
    """
    Convenience function to create an agent from configuration.
    
    Example:
        config = AgentConfig(
            name="Code Reviewer",
            tool_ids=["analyze_code", "suggest_fixes"],
            skill_ids=["code-review-best-practices"],
            builtin_tools=["Read", "Bash"],
        )
        
        agent = await create_agent_from_config(config)
    """
    factory = AgentFactory()
    return await factory.create_agent(config)
