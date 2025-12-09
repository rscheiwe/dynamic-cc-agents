"""
Skill Registry - Dynamic registration and management of agent skills.

Skills are specialized knowledge domains that enhance agent behavior.
They can be loaded from SKILL.md files or defined programmatically.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from pathlib import Path
from enum import Enum
import yaml


class SkillType(str, Enum):
    """Types of skills based on their function."""
    DOMAIN_KNOWLEDGE = "domain_knowledge"  # Expertise in a subject area
    WORKFLOW = "workflow"  # Step-by-step processes
    OUTPUT_FORMAT = "output_format"  # Document/output generation
    INTEGRATION = "integration"  # External service patterns
    PERSONA = "persona"  # Behavior/personality modifications


@dataclass
class SkillDefinition:
    """
    Metadata and content for a skill.
    """
    id: str  # Unique identifier
    name: str
    description: str
    skill_type: SkillType
    content: str  # The actual skill instructions (markdown)
    version: str = "1.0.0"
    author: Optional[str] = None
    requires_tools: List[str] = field(default_factory=list)  # Tools this skill needs
    conflicts_with: List[str] = field(default_factory=list)  # Skills that conflict
    tags: List[str] = field(default_factory=list)
    icon: Optional[str] = None
    enabled_by_default: bool = False
    
    def to_frontend_schema(self) -> Dict[str, Any]:
        """Return a JSON-serializable dict for the frontend."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "skill_type": self.skill_type.value,
            "version": self.version,
            "author": self.author,
            "requires_tools": self.requires_tools,
            "conflicts_with": self.conflicts_with,
            "tags": self.tags,
            "icon": self.icon,
            "enabled_by_default": self.enabled_by_default,
            # Don't include full content - too large for listing
            "content_preview": self.content[:200] + "..." if len(self.content) > 200 else self.content,
        }
    
    def to_system_prompt_section(self) -> str:
        """Convert skill to a section that can be injected into system prompt."""
        return f"""
<skill name="{self.name}" id="{self.id}">
{self.content}
</skill>
"""


class SkillRegistry:
    """
    Central registry for all available skills.
    
    Skills can be loaded from:
    1. SKILL.md files in a directory
    2. Programmatic registration
    3. Database (for user-created skills)
    """
    
    _instance: Optional["SkillRegistry"] = None
    
    def __new__(cls):
        """Singleton pattern for global registry access."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._skills: Dict[str, SkillDefinition] = {}
            cls._instance._initialized = False
        return cls._instance
    
    def register(
        self,
        id: str,
        name: str,
        description: str,
        skill_type: SkillType,
        content: str,
        version: str = "1.0.0",
        author: Optional[str] = None,
        requires_tools: Optional[List[str]] = None,
        conflicts_with: Optional[List[str]] = None,
        tags: Optional[List[str]] = None,
        icon: Optional[str] = None,
        enabled_by_default: bool = False,
    ) -> SkillDefinition:
        """Register a skill programmatically."""
        skill = SkillDefinition(
            id=id,
            name=name,
            description=description,
            skill_type=skill_type,
            content=content,
            version=version,
            author=author,
            requires_tools=requires_tools or [],
            conflicts_with=conflicts_with or [],
            tags=tags or [],
            icon=icon,
            enabled_by_default=enabled_by_default,
        )
        self._skills[id] = skill
        return skill
    
    def load_from_file(self, path: Path) -> Optional[SkillDefinition]:
        """
        Load a skill from a SKILL.md file.
        
        Expected format:
        ---
        id: my-skill
        name: My Skill
        description: What this skill does
        skill_type: domain_knowledge
        requires_tools: [tool1, tool2]
        tags: [tag1, tag2]
        ---
        
        # Skill Content
        
        Your skill instructions here...
        """
        try:
            content = path.read_text()
            
            # Parse YAML frontmatter
            if content.startswith("---"):
                parts = content.split("---", 2)
                if len(parts) >= 3:
                    frontmatter = yaml.safe_load(parts[1])
                    markdown_content = parts[2].strip()
                else:
                    return None
            else:
                # No frontmatter, use filename as ID
                frontmatter = {
                    "id": path.stem,
                    "name": path.stem.replace("-", " ").replace("_", " ").title(),
                    "description": "Loaded from file",
                    "skill_type": "domain_knowledge",
                }
                markdown_content = content
            
            skill = SkillDefinition(
                id=frontmatter.get("id", path.stem),
                name=frontmatter.get("name", path.stem),
                description=frontmatter.get("description", ""),
                skill_type=SkillType(frontmatter.get("skill_type", "domain_knowledge")),
                content=markdown_content,
                version=frontmatter.get("version", "1.0.0"),
                author=frontmatter.get("author"),
                requires_tools=frontmatter.get("requires_tools", []),
                conflicts_with=frontmatter.get("conflicts_with", []),
                tags=frontmatter.get("tags", []),
                icon=frontmatter.get("icon"),
                enabled_by_default=frontmatter.get("enabled_by_default", False),
            )
            
            self._skills[skill.id] = skill
            return skill
            
        except Exception as e:
            print(f"Error loading skill from {path}: {e}")
            return None
    
    def load_from_directory(self, directory: Path) -> List[SkillDefinition]:
        """Load all SKILL.md files from a directory."""
        loaded = []
        if directory.exists():
            for skill_file in directory.glob("**/SKILL.md"):
                skill = self.load_from_file(skill_file)
                if skill:
                    loaded.append(skill)
        return loaded
    
    def get(self, id: str) -> Optional[SkillDefinition]:
        """Get a skill by ID."""
        return self._skills.get(id)
    
    def get_all(self) -> Dict[str, SkillDefinition]:
        """Get all registered skills."""
        return self._skills.copy()
    
    def get_by_type(self, skill_type: SkillType) -> List[SkillDefinition]:
        """Get all skills of a specific type."""
        return [s for s in self._skills.values() if s.skill_type == skill_type]
    
    def get_by_tags(self, tags: List[str]) -> List[SkillDefinition]:
        """Get all skills that have any of the specified tags."""
        return [
            s for s in self._skills.values()
            if any(tag in s.tags for tag in tags)
        ]
    
    def get_frontend_manifest(self) -> Dict[str, Any]:
        """Get a complete manifest of all skills for the frontend."""
        by_type = {}
        for skill in self._skills.values():
            stype = skill.skill_type.value
            if stype not in by_type:
                by_type[stype] = []
            by_type[stype].append(skill.to_frontend_schema())
        
        return {
            "version": "1.0",
            "skill_types": [
                {"name": st.value, "label": st.value.replace("_", " ").title()}
                for st in SkillType
            ],
            "skills": by_type,
            "total_count": len(self._skills),
        }
    
    def validate_skill_selection(
        self, 
        skill_ids: List[str],
        selected_tools: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Validate a list of skill IDs and check for conflicts.
        """
        result = {
            "valid": [],
            "invalid": [],
            "conflicts": [],
            "missing_tools": [],
        }
        
        selected_tools = selected_tools or []
        selected_skill_ids = set(skill_ids)
        
        for skill_id in skill_ids:
            skill = self._skills.get(skill_id)
            if skill is None:
                result["invalid"].append(skill_id)
                continue
            
            result["valid"].append(skill_id)
            
            # Check for conflicts with other selected skills
            for conflict_id in skill.conflicts_with:
                if conflict_id in selected_skill_ids:
                    result["conflicts"].append({
                        "skill": skill_id,
                        "conflicts_with": conflict_id,
                    })
            
            # Check for required tools
            for required_tool in skill.requires_tools:
                if required_tool not in selected_tools:
                    result["missing_tools"].append({
                        "skill": skill_id,
                        "requires": required_tool,
                    })
        
        return result
    
    def build_combined_prompt(self, skill_ids: List[str]) -> str:
        """Build a combined system prompt section from multiple skills."""
        sections = []
        for skill_id in skill_ids:
            skill = self._skills.get(skill_id)
            if skill:
                sections.append(skill.to_system_prompt_section())
        
        if not sections:
            return ""
        
        return f"""
<enabled_skills>
{"".join(sections)}
</enabled_skills>
"""


# Global registry instance
skill_registry = SkillRegistry()
