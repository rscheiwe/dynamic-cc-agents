import React, { useState, useEffect, useCallback } from 'react';

// Use proxy configured in vite.config.ts
const API_BASE = '/api';

// ============ Types ============

interface Tool {
  name: string;
  description: string;
  category: string;
  requires_auth: boolean;
  enabled_by_default: boolean;
  icon?: string;
  tags: string[];
}

interface Skill {
  id: string;
  name: string;
  description: string;
  skill_type: string;
  requires_tools: string[];
  tags: string[];
  icon?: string;
}

interface Capabilities {
  tools: { tools: { [category: string]: Tool[] } };
  skills: { skills: { [type: string]: Skill[] } };
  builtin_tools: string[];
  models: string[];
}

interface AgentConfig {
  name: string;
  tool_ids: string[];
  skill_ids: string[];
  builtin_tools: string[];
  model: string;
}

interface Message {
  role: string;
  content: { type: string; text?: string; tool_name?: string }[];
}

// ============ Agent Configuration Component ============

function AgentConfigurator({ onSessionCreated }: { onSessionCreated: (sessionId: string) => void }) {
  const [capabilities, setCapabilities] = useState<Capabilities | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  
  const [config, setConfig] = useState<AgentConfig>({
    name: 'My Assistant',
    tool_ids: [],
    skill_ids: [],
    builtin_tools: ['Read', 'Write', 'Bash'],
    model: 'claude-sonnet-4-5-20250929',
  });

  useEffect(() => {
    fetch(`${API_BASE}/capabilities`)
      .then(res => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then(data => {
        setCapabilities(data);
        // Select default tools
        const allTools = Object.values(data.tools.tools || {}).flat() as Tool[];
        const defaultTools = allTools
          .filter((t) => t.enabled_by_default)
          .map((t) => t.name);
        setConfig(prev => ({ ...prev, tool_ids: defaultTools }));
        setLoading(false);
      })
      .catch(err => {
        console.error('Failed to load capabilities:', err);
        setError(`Failed to connect to API: ${err.message}`);
        setLoading(false);
      });
  }, []);

  const toggleTool = (toolName: string) => {
    setConfig(prev => ({
      ...prev,
      tool_ids: prev.tool_ids.includes(toolName)
        ? prev.tool_ids.filter(t => t !== toolName)
        : [...prev.tool_ids, toolName]
    }));
  };

  const toggleSkill = (skillId: string) => {
    setConfig(prev => ({
      ...prev,
      skill_ids: prev.skill_ids.includes(skillId)
        ? prev.skill_ids.filter(s => s !== skillId)
        : [...prev.skill_ids, skillId]
    }));
  };

  const toggleBuiltinTool = (tool: string) => {
    setConfig(prev => ({
      ...prev,
      builtin_tools: prev.builtin_tools.includes(tool)
        ? prev.builtin_tools.filter(t => t !== tool)
        : [...prev.builtin_tools, tool]
    }));
  };

  const createSession = async () => {
    setCreating(true);
    try {
      const response = await fetch(`${API_BASE}/sessions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ config }),
      });
      
      if (!response.ok) {
        const errorData = await response.json();
        alert(`Error: ${errorData.detail?.message || JSON.stringify(errorData.detail) || 'Failed to create session'}`);
        return;
      }
      
      const { session_id } = await response.json();
      onSessionCreated(session_id);
    } catch (err) {
      console.error('Failed to create session:', err);
      alert(`Failed to create session: ${err}`);
    } finally {
      setCreating(false);
    }
  };

  if (loading) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
        <p>Loading capabilities...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="error-container">
        <h2>⚠️ Connection Error</h2>
        <p>{error}</p>
        <p className="hint">Make sure the API server is running at <code>localhost:8000</code></p>
        <button onClick={() => window.location.reload()}>Retry</button>
      </div>
    );
  }

  if (!capabilities) {
    return <div className="error-container">Failed to load capabilities</div>;
  }

  const tools = capabilities.tools.tools || {};
  const skills = capabilities.skills.skills || {};

  return (
    <div className="agent-configurator">
      <h2>Configure Your Agent</h2>
      
      {/* Agent Name */}
      <div className="config-section">
        <label>
          <span className="label-text">Agent Name</span>
          <input
            type="text"
            value={config.name}
            onChange={e => setConfig(prev => ({ ...prev, name: e.target.value }))}
          />
        </label>
      </div>

      {/* Model Selection */}
      <div className="config-section">
        <label>
          <span className="label-text">Model</span>
          <select
            value={config.model}
            onChange={e => setConfig(prev => ({ ...prev, model: e.target.value }))}
          >
            {capabilities.models.map(model => (
              <option key={model} value={model}>{model}</option>
            ))}
          </select>
        </label>
      </div>

      {/* Built-in Tools */}
      <div className="config-section">
        <h3>Built-in Tools</h3>
        <p className="section-desc">Core Claude Code capabilities</p>
        <div className="checkbox-grid">
          {capabilities.builtin_tools.map(tool => (
            <label key={tool} className="checkbox-item">
              <input
                type="checkbox"
                checked={config.builtin_tools.includes(tool)}
                onChange={() => toggleBuiltinTool(tool)}
              />
              <span>{tool}</span>
            </label>
          ))}
        </div>
      </div>

      {/* Custom Tools */}
      <div className="config-section">
        <h3>Custom Tools</h3>
        <p className="section-desc">Additional capabilities for your agent</p>
        {Object.entries(tools).map(([category, categoryTools]) => (
          <div key={category} className="category-group">
            <h4>{category.replace('_', ' ').toUpperCase()}</h4>
            <div className="checkbox-grid">
              {(categoryTools as Tool[]).map(tool => (
                <label key={tool.name} className="checkbox-item" title={tool.description}>
                  <input
                    type="checkbox"
                    checked={config.tool_ids.includes(tool.name)}
                    onChange={() => toggleTool(tool.name)}
                  />
                  <span>{tool.name}</span>
                  {tool.requires_auth && <span className="badge">🔐</span>}
                </label>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Skills */}
      <div className="config-section">
        <h3>Skills</h3>
        <p className="section-desc">Specialized knowledge and workflows</p>
        {Object.entries(skills).map(([type, typeSkills]) => (
          <div key={type} className="category-group">
            <h4>{type.replace('_', ' ').toUpperCase()}</h4>
            <div className="checkbox-grid">
              {(typeSkills as Skill[]).map(skill => (
                <label key={skill.id} className="checkbox-item" title={skill.description}>
                  <input
                    type="checkbox"
                    checked={config.skill_ids.includes(skill.id)}
                    onChange={() => toggleSkill(skill.id)}
                  />
                  <span>{skill.name}</span>
                </label>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Summary */}
      <div className="config-summary">
        <p>
          <strong>{config.builtin_tools.length}</strong> built-in tools, 
          <strong> {config.tool_ids.length}</strong> custom tools, 
          <strong> {config.skill_ids.length}</strong> skills selected
        </p>
      </div>

      {/* Create Button */}
      <button 
        onClick={createSession} 
        className="create-button"
        disabled={creating}
      >
        {creating ? 'Creating...' : 'Create Agent Session'}
      </button>
    </div>
  );
}


// ============ Chat Interface Component ============

function AgentChat({ sessionId, onBack }: { sessionId: string; onBack: () => void }) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const sendMessage = useCallback(async () => {
    if (!input.trim() || loading) return;
    
    const userMessage = input;
    setInput('');
    setLoading(true);
    
    // Add user message to UI
    setMessages(prev => [...prev, {
      role: 'user',
      content: [{ type: 'text', text: userMessage }]
    }]);

    try {
      const response = await fetch(`${API_BASE}/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          prompt: userMessage,
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data = await response.json();
      
      if (data.messages) {
        setMessages(prev => [...prev, ...data.messages]);
      }
      
      if (data.error) {
        setMessages(prev => [...prev, {
          role: 'assistant',
          content: [{ type: 'text', text: `Error: ${data.error}` }]
        }]);
      }
    } catch (err) {
      console.error('Query failed:', err);
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: [{ type: 'text', text: `Error: ${err}` }]
      }]);
    } finally {
      setLoading(false);
    }
  }, [input, loading, sessionId]);

  const handleKeyPress = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div className="agent-chat">
      <div className="chat-header">
        <button onClick={onBack} className="back-button">
          ← New Agent
        </button>
        <span className="session-id">Session: {sessionId.slice(0, 8)}...</span>
      </div>

      <div className="messages">
        {messages.length === 0 && (
          <div className="empty-state">
            <p>Start a conversation with your agent</p>
          </div>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={`message ${msg.role}`}>
            <div className="message-role">{msg.role}</div>
            <div className="message-content">
              {msg.content.map((block, j) => (
                <span key={j}>
                  {block.type === 'text' && block.text}
                  {block.type === 'tool_use' && (
                    <span className="tool-use">🔧 Using {block.tool_name}...</span>
                  )}
                </span>
              ))}
            </div>
          </div>
        ))}
        {loading && (
          <div className="message assistant">
            <div className="message-role">assistant</div>
            <div className="message-content loading-dots">Thinking...</div>
          </div>
        )}
      </div>
      
      <div className="input-area">
        <textarea
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyPress={handleKeyPress}
          placeholder="Type your message... (Enter to send)"
          disabled={loading}
          rows={2}
        />
        <button onClick={sendMessage} disabled={loading || !input.trim()}>
          Send
        </button>
      </div>
    </div>
  );
}


// ============ Main App Component ============

export default function App() {
  const [sessionId, setSessionId] = useState<string | null>(null);

  return (
    <div className="app">
      <header className="app-header">
        <h1>🤖 Dynamic Agent Framework</h1>
        <p>Configure and chat with customized Claude agents</p>
      </header>
      
      <main>
        {!sessionId ? (
          <AgentConfigurator onSessionCreated={setSessionId} />
        ) : (
          <AgentChat sessionId={sessionId} onBack={() => setSessionId(null)} />
        )}
      </main>
    </div>
  );
}
