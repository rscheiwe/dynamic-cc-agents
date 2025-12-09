"""
Built-in Tools - Example tools that come pre-registered.

Add your custom tools here or in separate modules and import them.
"""

import asyncio
import json
from typing import Any, Dict
import httpx

from .registry import tool_registry, ToolCategory


# ============ Web Tools ============

@tool_registry.register(
    name="web_search",
    description="Search the web for information. Returns relevant results with titles and snippets.",
    category=ToolCategory.WEB,
    input_schema={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "The search query"
            },
            "num_results": {
                "type": "integer",
                "description": "Number of results to return (default: 5)",
                "default": 5
            }
        },
        "required": ["query"]
    },
    tags=["search", "research", "web"],
    icon="search",
    enabled_by_default=True,
)
async def web_search(args: Dict[str, Any]) -> Dict[str, Any]:
    """
    Perform a web search.
    In production, integrate with a real search API (Brave, Google, etc.)
    """
    query = args["query"]
    num_results = args.get("num_results", 5)
    
    # Placeholder implementation - integrate with real search API
    # Example with Brave Search API:
    # async with httpx.AsyncClient() as client:
    #     response = await client.get(
    #         "https://api.search.brave.com/res/v1/web/search",
    #         headers={"X-Subscription-Token": API_KEY},
    #         params={"q": query, "count": num_results}
    #     )
    #     results = response.json()
    
    return {
        "content": [{
            "type": "text",
            "text": f"[Web search placeholder] Query: '{query}' - Results would appear here"
        }]
    }


@tool_registry.register(
    name="fetch_url",
    description="Fetch the content of a URL and return the text content.",
    category=ToolCategory.WEB,
    input_schema={
        "type": "object",
        "properties": {
            "url": {
                "type": "string",
                "description": "The URL to fetch"
            },
            "extract_text": {
                "type": "boolean",
                "description": "Extract text content only (default: true)",
                "default": True
            }
        },
        "required": ["url"]
    },
    tags=["web", "scraping", "research"],
    icon="globe",
)
async def fetch_url(args: Dict[str, Any]) -> Dict[str, Any]:
    """Fetch URL content."""
    url = args["url"]
    
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(url, follow_redirects=True)
            response.raise_for_status()
            
            content = response.text
            
            # Optionally extract text only (strip HTML)
            if args.get("extract_text", True):
                # Simple HTML stripping - use beautifulsoup in production
                import re
                content = re.sub(r'<[^>]+>', '', content)
                content = re.sub(r'\s+', ' ', content).strip()
            
            # Truncate if too long
            if len(content) > 10000:
                content = content[:10000] + "... [truncated]"
            
            return {
                "content": [{
                    "type": "text",
                    "text": content
                }]
            }
    except Exception as e:
        return {
            "content": [{
                "type": "text",
                "text": f"Error fetching URL: {str(e)}"
            }],
            "isError": True
        }


# ============ Data Tools ============

@tool_registry.register(
    name="json_query",
    description="Query JSON data using JSONPath expressions.",
    category=ToolCategory.DATA,
    input_schema={
        "type": "object",
        "properties": {
            "data": {
                "type": "object",
                "description": "The JSON data to query"
            },
            "path": {
                "type": "string",
                "description": "JSONPath expression (e.g., '$.users[*].name')"
            }
        },
        "required": ["data", "path"]
    },
    tags=["data", "json", "query"],
    icon="database",
)
async def json_query(args: Dict[str, Any]) -> Dict[str, Any]:
    """Query JSON data."""
    try:
        # Use jsonpath-ng in production
        data = args["data"]
        path = args["path"]
        
        # Simple path resolution for demo
        parts = path.replace("$.", "").split(".")
        result = data
        for part in parts:
            if isinstance(result, dict):
                result = result.get(part)
            elif isinstance(result, list) and part.isdigit():
                result = result[int(part)]
        
        return {
            "content": [{
                "type": "text",
                "text": json.dumps(result, indent=2)
            }]
        }
    except Exception as e:
        return {
            "content": [{
                "type": "text",
                "text": f"Error querying JSON: {str(e)}"
            }],
            "isError": True
        }


@tool_registry.register(
    name="calculate",
    description="Perform mathematical calculations. Supports basic arithmetic and common functions.",
    category=ToolCategory.DATA,
    input_schema={
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "Mathematical expression to evaluate (e.g., '2 * 3 + 4')"
            }
        },
        "required": ["expression"]
    },
    tags=["math", "calculation"],
    icon="calculator",
    enabled_by_default=True,
)
async def calculate(args: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate mathematical expressions safely."""
    import ast
    import operator
    
    expression = args["expression"]
    
    # Safe evaluation using AST
    operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.Mod: operator.mod,
    }
    
    def safe_eval(node):
        if isinstance(node, ast.Constant):
            return node.value
        elif isinstance(node, ast.BinOp):
            left = safe_eval(node.left)
            right = safe_eval(node.right)
            return operators[type(node.op)](left, right)
        elif isinstance(node, ast.UnaryOp):
            operand = safe_eval(node.operand)
            return operators[type(node.op)](operand)
        else:
            raise ValueError(f"Unsupported operation: {type(node)}")
    
    try:
        tree = ast.parse(expression, mode='eval')
        result = safe_eval(tree.body)
        
        return {
            "content": [{
                "type": "text",
                "text": f"{expression} = {result}"
            }]
        }
    except Exception as e:
        return {
            "content": [{
                "type": "text",
                "text": f"Error calculating: {str(e)}"
            }],
            "isError": True
        }


# ============ Code Tools ============

@tool_registry.register(
    name="analyze_code",
    description="Analyze code for issues, complexity, and suggestions.",
    category=ToolCategory.CODE,
    input_schema={
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "The code to analyze"
            },
            "language": {
                "type": "string",
                "description": "Programming language (python, javascript, etc.)",
                "default": "python"
            }
        },
        "required": ["code"]
    },
    tags=["code", "analysis", "review"],
    icon="code",
)
async def analyze_code(args: Dict[str, Any]) -> Dict[str, Any]:
    """Analyze code for issues."""
    code = args["code"]
    language = args.get("language", "python")
    
    # Placeholder - integrate with real code analysis tools
    # (pylint, eslint, etc.)
    
    lines = code.count('\n') + 1
    
    return {
        "content": [{
            "type": "text",
            "text": f"Code Analysis ({language}):\n"
                    f"- Lines: {lines}\n"
                    f"- [Integrate with real linting tools for actual analysis]"
        }]
    }


# ============ Communication Tools ============

@tool_registry.register(
    name="send_notification",
    description="Send a notification (email, Slack, etc.)",
    category=ToolCategory.COMMUNICATION,
    input_schema={
        "type": "object",
        "properties": {
            "channel": {
                "type": "string",
                "enum": ["email", "slack", "webhook"],
                "description": "Notification channel"
            },
            "recipient": {
                "type": "string",
                "description": "Recipient address or channel"
            },
            "message": {
                "type": "string",
                "description": "Message content"
            },
            "subject": {
                "type": "string",
                "description": "Subject line (for email)"
            }
        },
        "required": ["channel", "recipient", "message"]
    },
    requires_auth=True,
    auth_type="api_key",
    tags=["notification", "email", "slack"],
    icon="bell",
)
async def send_notification(args: Dict[str, Any]) -> Dict[str, Any]:
    """Send a notification."""
    channel = args["channel"]
    recipient = args["recipient"]
    message = args["message"]
    
    # Placeholder - integrate with real notification services
    
    return {
        "content": [{
            "type": "text",
            "text": f"[Notification placeholder] Would send to {channel}: {recipient}"
        }]
    }


# ============ Custom Business Tools ============

@tool_registry.register(
    name="lookup_customer",
    description="Look up customer information by ID or email.",
    category=ToolCategory.DATA,
    input_schema={
        "type": "object",
        "properties": {
            "customer_id": {
                "type": "string",
                "description": "Customer ID"
            },
            "email": {
                "type": "string",
                "description": "Customer email"
            }
        },
    },
    requires_auth=True,
    auth_type="oauth",
    tags=["customer", "crm", "lookup"],
    icon="user",
)
async def lookup_customer(args: Dict[str, Any]) -> Dict[str, Any]:
    """Look up customer information."""
    customer_id = args.get("customer_id")
    email = args.get("email")
    
    if not customer_id and not email:
        return {
            "content": [{
                "type": "text",
                "text": "Error: Must provide either customer_id or email"
            }],
            "isError": True
        }
    
    # Placeholder - integrate with CRM
    
    return {
        "content": [{
            "type": "text",
            "text": f"[CRM placeholder] Looking up: {customer_id or email}"
        }]
    }


@tool_registry.register(
    name="summarize_text",
    description="Summarize a piece of text to key points.",
    category=ToolCategory.DATA,
    input_schema={
        "type": "object",
        "properties": {
            "text": {
                "type": "string",
                "description": "Text to summarize"
            },
            "max_points": {
                "type": "integer",
                "description": "Maximum number of bullet points",
                "default": 5
            }
        },
        "required": ["text"]
    },
    tags=["text", "summarize", "nlp"],
    icon="align-left",
    enabled_by_default=True,
)
async def summarize_text(args: Dict[str, Any]) -> Dict[str, Any]:
    """
    Summarize text.
    Note: This could call another LLM or use extractive summarization.
    """
    text = args["text"]
    max_points = args.get("max_points", 5)
    
    # Simple extractive summary - use proper NLP in production
    sentences = text.replace('\n', ' ').split('. ')
    summary_points = sentences[:max_points]
    
    return {
        "content": [{
            "type": "text",
            "text": "Summary:\n" + "\n".join(f"• {s.strip()}" for s in summary_points if s.strip())
        }]
    }
