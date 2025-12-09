"""
Tool Registry - Dynamic registration and management of agent tools.

Tools are registered with metadata that can be exposed to the frontend,
allowing users to select which capabilities their agent should have.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
from enum import Enum
import asyncio


class ToolCategory(str, Enum):
    """Categories for organizing tools in the UI."""
    FILE_SYSTEM = "file_system"
    WEB = "web"
    CODE = "code"
    DATA = "data"
    COMMUNICATION = "communication"
    CUSTOM = "custom"


@dataclass
class ToolDefinition:
    """
    Metadata for a tool that can be exposed to the frontend.
    """
    name: str
    description: str
    category: ToolCategory
    input_schema: Dict[str, Any]
    handler: Callable  # The actual async function to execute
    requires_auth: bool = False
    auth_type: Optional[str] = None  # e.g., "oauth", "api_key"
    rate_limit: Optional[int] = None  # requests per minute
    enabled_by_default: bool = False
    icon: Optional[str] = None  # Icon name for frontend
    tags: List[str] = field(default_factory=list)
    
    def to_frontend_schema(self) -> Dict[str, Any]:
        """Return a JSON-serializable dict for the frontend."""
        return {
            "name": self.name,
            "description": self.description,
            "category": self.category.value,
            "input_schema": self.input_schema,
            "requires_auth": self.requires_auth,
            "auth_type": self.auth_type,
            "enabled_by_default": self.enabled_by_default,
            "icon": self.icon,
            "tags": self.tags,
        }
    
    def to_mcp_tool_spec(self) -> Dict[str, Any]:
        """Convert to MCP tool specification format."""
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


class ToolRegistry:
    """
    Central registry for all available tools.
    
    Usage:
        registry = ToolRegistry()
        
        @registry.register(
            name="search_database",
            description="Search the customer database",
            category=ToolCategory.DATA,
            input_schema={"query": str, "limit": int}
        )
        async def search_database(args):
            # implementation
            pass
    """
    
    _instance: Optional["ToolRegistry"] = None
    
    def __new__(cls):
        """Singleton pattern for global registry access."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._tools: Dict[str, ToolDefinition] = {}
            cls._instance._initialized = False
        return cls._instance
    
    def register(
        self,
        name: str,
        description: str,
        category: ToolCategory,
        input_schema: Dict[str, Any],
        requires_auth: bool = False,
        auth_type: Optional[str] = None,
        rate_limit: Optional[int] = None,
        enabled_by_default: bool = False,
        icon: Optional[str] = None,
        tags: Optional[List[str]] = None,
    ) -> Callable:
        """
        Decorator to register a tool handler.
        
        Example:
            @registry.register(
                name="fetch_weather",
                description="Get current weather for a location",
                category=ToolCategory.WEB,
                input_schema={"location": str}
            )
            async def fetch_weather(args):
                location = args["location"]
                # ... fetch weather
                return {"content": [{"type": "text", "text": f"Weather for {location}: ..."}]}
        """
        def decorator(func: Callable) -> Callable:
            tool_def = ToolDefinition(
                name=name,
                description=description,
                category=category,
                input_schema=input_schema,
                handler=func,
                requires_auth=requires_auth,
                auth_type=auth_type,
                rate_limit=rate_limit,
                enabled_by_default=enabled_by_default,
                icon=icon,
                tags=tags or [],
            )
            self._tools[name] = tool_def
            return func
        return decorator
    
    def register_tool(self, tool_def: ToolDefinition) -> None:
        """Register a tool definition directly."""
        self._tools[tool_def.name] = tool_def
    
    def get(self, name: str) -> Optional[ToolDefinition]:
        """Get a tool by name."""
        return self._tools.get(name)
    
    def get_all(self) -> Dict[str, ToolDefinition]:
        """Get all registered tools."""
        return self._tools.copy()
    
    def get_by_category(self, category: ToolCategory) -> List[ToolDefinition]:
        """Get all tools in a category."""
        return [t for t in self._tools.values() if t.category == category]
    
    def get_by_tags(self, tags: List[str]) -> List[ToolDefinition]:
        """Get all tools that have any of the specified tags."""
        return [
            t for t in self._tools.values() 
            if any(tag in t.tags for tag in tags)
        ]
    
    def get_frontend_manifest(self) -> Dict[str, Any]:
        """
        Get a complete manifest of all tools for the frontend.
        This can be used to populate a tool selection UI.
        """
        categories = {}
        for tool in self._tools.values():
            cat = tool.category.value
            if cat not in categories:
                categories[cat] = []
            categories[cat].append(tool.to_frontend_schema())
        
        return {
            "version": "1.0",
            "categories": [
                {"name": cat.value, "label": cat.value.replace("_", " ").title()}
                for cat in ToolCategory
            ],
            "tools": categories,
            "total_count": len(self._tools),
        }
    
    def get_handlers_for_tools(self, tool_names: List[str]) -> Dict[str, Callable]:
        """Get the handler functions for a list of tool names."""
        handlers = {}
        for name in tool_names:
            tool = self._tools.get(name)
            if tool:
                handlers[name] = tool.handler
        return handlers
    
    def validate_tool_selection(self, tool_names: List[str]) -> Dict[str, Any]:
        """
        Validate a list of tool names and return any issues.
        """
        result = {
            "valid": [],
            "invalid": [],
            "requires_auth": [],
        }
        
        for name in tool_names:
            tool = self._tools.get(name)
            if tool is None:
                result["invalid"].append(name)
            else:
                result["valid"].append(name)
                if tool.requires_auth:
                    result["requires_auth"].append({
                        "name": name,
                        "auth_type": tool.auth_type,
                    })
        
        return result


# Global registry instance
tool_registry = ToolRegistry()
