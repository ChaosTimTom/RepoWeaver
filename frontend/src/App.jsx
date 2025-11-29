import React, { useState, useRef, useEffect, useCallback } from 'react';
import axios from 'axios';
import ReactMarkdown from 'react-markdown';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism';
import { Send, FolderOpen, Check, X, Loader2, RefreshCcw } from 'lucide-react';

const API_URL = '/api';

function App() {
  const [status, setStatus] = useState(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [repoPath, setRepoPath] = useState('');
  const [ingesting, setIngesting] = useState(false);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [mode, setMode] = useState('explain');
  const [loading, setLoading] = useState(false);
  const [patches, setPatches] = useState(null);
  const [wizardBusy, setWizardBusy] = useState(false);
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(scrollToBottom, [messages]);

  const fetchStatus = useCallback(async () => {
    setStatusLoading(true);
    try {
      const response = await axios.get(`${API_URL}/status`);
      setStatus(response.data);
    } catch (error) {
      console.error('Failed to fetch status', error);
    } finally {
      setStatusLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 10000);
    return () => clearInterval(interval);
  }, [fetchStatus]);

  const isReady = () => {
    if (!status) return false;
    const bootstrap = status.bootstrap || {};
    const models = bootstrap.models || {};
    const allModels = Object.values(models).every(Boolean);
    return bootstrap.ollama_running && allModels && bootstrap.first_run === false;
  };

  const handleBootstrap = async () => {
    setWizardBusy(true);
    try {
      await axios.post(`${API_URL}/bootstrap`);
      await fetchStatus();
    } catch (error) {
      console.error('Bootstrap failed', error);
    } finally {
      setWizardBusy(false);
    }
  };

  const handleIngest = async () => {
    if (!repoPath) return;
    setIngesting(true);
    try {
      await axios.post(`${API_URL}/ingest`, { path: repoPath });
      setMessages(prev => [...prev, { role: 'system', content: `Repository at ${repoPath} ingested successfully.` }]);
    } catch (error) {
      setMessages(prev => [...prev, { role: 'system', content: `Error ingesting repo: ${error.message}` }]);
    } finally {
      setIngesting(false);
    }
  };

  const handleSend = async () => {
    if (!input.trim() || !repoPath) return;

    const userMsg = { role: 'user', content: input };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);
    setPatches(null);

    try {
      const response = await axios.post(`${API_URL}/chat`, {
        message: userMsg.content,
        mode: mode,
        repo_path: repoPath,
        history: messages
      });

      const content = response.data.response;

      try {
        let jsonStr = content;
        if (content.includes('```json')) {
          jsonStr = content.split('```json')[1].split('```')[0];
        } else if (content.includes('```')) {
          jsonStr = content.split('```')[1].split('```')[0];
        }

        const parsed = JSON.parse(jsonStr);
        if (parsed.intent === 'apply_patch' && parsed.patches) {
          setPatches(parsed.patches);
          setMessages(prev => [...prev, { role: 'assistant', content: parsed.notes || "I've generated some patches." }]);
        } else {
          setMessages(prev => [...prev, { role: 'assistant', content: content }]);
        }
      } catch (e) {
        setMessages(prev => [...prev, { role: 'assistant', content: content }]);
      }

    } catch (error) {
      setMessages(prev => [...prev, { role: 'system', content: `Error: ${error.message}` }]);
    } finally {
      setLoading(false);
    }
  };

  const handleApplyPatches = async () => {
    if (!patches) return;
    try {
      const res = await axios.post(`${API_URL}/apply`, { patches, repo_path: repoPath });
      const results = res.data.results;
      const successCount = results.filter(r => r.status === 'success').length;
      setMessages(prev => [...prev, { role: 'system', content: `Applied ${successCount} patches. \nDetails: ${JSON.stringify(results, null, 2)}` }]);
      setPatches(null);
    } catch (error) {
      setMessages(prev => [...prev, { role: 'system', content: `Error applying patches: ${error.message}` }]);
    }
  };

  const renderWizard = () => {
    const bootstrap = status?.bootstrap || {};
    const models = bootstrap.models || {};

    return (
      <div className="flex-1 flex flex-col items-center justify-center text-center p-8">
        <h2 className="text-3xl font-bold text-white mb-6">Welcome to RepoWeaver</h2>
        <p className="mb-4 text-gray-400 max-w-xl">We need to make sure everything is ready. We'll confirm Ollama is running and download required models if needed.</p>
        <div className="bg-vscode-sidebar border border-gray-700 rounded-lg p-6 w-full max-w-lg text-left space-y-4">
          <WizardRow label="Ollama in PATH" value={bootstrap.ollama_in_path} />
          <WizardRow label="Ollama running" value={bootstrap.ollama_running} />
          {Object.keys(models).map(model => (
            <WizardRow key={model} label={`Model ${model}`} value={models[model]} />
          ))}
        </div>
        <button
          onClick={handleBootstrap}
          disabled={wizardBusy}
          className="mt-6 bg-vscode-blue hover:bg-blue-600 text-white px-6 py-2 rounded flex items-center gap-2 disabled:opacity-50"
        >
          {wizardBusy ? <Loader2 className="animate-spin w-4 h-4" /> : <RefreshCcw className="w-4 h-4" />} Run Bootstrap
        </button>
        <p className="mt-4 text-sm text-gray-500">Leave this wizard to rerun automatically when requirements change.</p>
      </div>
    );
  };

  if (statusLoading) {
    return (
      <div className="flex items-center justify-center h-screen bg-vscode-bg text-white">
        <div className="flex items-center gap-3"><Loader2 className="animate-spin w-6 h-6" /> Checking environment...</div>
      </div>
    );
  }

  if (!isReady()) {
    return (
      <div className="flex flex-col h-screen bg-vscode-bg text-gray-300 font-sans">
        {renderWizard()}
      </div>
    );
  }

  return (
    <div className="flex flex-col h-screen bg-vscode-bg text-gray-300 font-sans">
      {/* Header */}
      <div className="flex items-center p-4 bg-vscode-sidebar border-b border-black">
        <h1 className="text-xl font-bold mr-6 text-white">RepoWeaver</h1>
        <div className="flex flex-1 gap-2">
          <input
            type="text"
            value={repoPath}
            onChange={(e) => setRepoPath(e.target.value)}
            placeholder="Absolute path to repository..."
            className="flex-1 bg-vscode-input text-white px-3 py-1 rounded border border-gray-700 focus:border-vscode-blue outline-none"
          />
          <button
            onClick={handleIngest}
            disabled={ingesting || !repoPath}
            className="bg-vscode-blue hover:bg-blue-600 text-white px-4 py-1 rounded flex items-center gap-2 disabled:opacity-50"
          >
            {ingesting ? <Loader2 className="animate-spin w-4 h-4" /> : <FolderOpen className="w-4 h-4" />}
            Ingest
          </button>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Chat Area */}
        <div className="flex-1 flex flex-col">
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {messages.map((msg, idx) => (
              <div key={idx} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-3xl rounded-lg p-3 ${
                  msg.role === 'user' ? 'bg-vscode-blue text-white' : 
                  msg.role === 'system' ? 'bg-red-900/50 text-red-200 border border-red-800' : 
                  'bg-vscode-sidebar border border-gray-700'
                }`}>
                  <ReactMarkdown
                    components={{
                      code({node, inline, className, children, ...props}) {
                        const match = /language-(\w+)/.exec(className || '')
                        return !inline && match ? (
                          <SyntaxHighlighter
                            {...props}
                            style={vscDarkPlus}
                            language={match[1]}
                            PreTag="div"
                          >
                            {String(children).replace(/\n$/, '')}
                          </SyntaxHighlighter>
                        ) : (
                          <code {...props} className={className}>
                            {children}
                          </code>
                        )
                      }
                    }}
                  >
                    {msg.content}
                  </ReactMarkdown>
                </div>
              </div>
            ))}
            
            {patches && (
                <div className="flex justify-start">
                    <div className="max-w-3xl rounded-lg p-4 bg-vscode-sidebar border border-yellow-600/50">
                        <h3 className="text-yellow-500 font-bold mb-2">Proposed Patches</h3>
                        {patches.map((p, i) => (
                            <div key={i} className="mb-2">
                                <div className="font-mono text-sm text-blue-400">{p.path}</div>
                                <pre className="text-xs bg-black p-2 overflow-x-auto mt-1 text-gray-400">
                                    {p.unified_diff}
                                </pre>
                            </div>
                        ))}
                        <div className="flex gap-2 mt-4">
                            <button onClick={handleApplyPatches} className="bg-green-600 hover:bg-green-700 text-white px-3 py-1 rounded flex items-center gap-1">
                                <Check className="w-4 h-4" /> Apply
                            </button>
                            <button onClick={() => setPatches(null)} className="bg-red-600 hover:bg-red-700 text-white px-3 py-1 rounded flex items-center gap-1">
                                <X className="w-4 h-4" /> Reject
                            </button>
                        </div>
                    </div>
                </div>
            )}
            
            {loading && (
                <div className="flex justify-start">
                    <div className="bg-vscode-sidebar p-3 rounded-lg flex items-center gap-2">
                        <Loader2 className="animate-spin w-4 h-4 text-vscode-blue" />
                        <span className="text-gray-400">Thinking...</span>
                    </div>
                </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Input Area */}
          <div className="p-4 bg-vscode-sidebar border-t border-black">
            <div className="flex gap-2 mb-2">
                {['explain', 'refactor', 'patch', 'tests', 'doc'].map(m => (
                    <button
                        key={m}
                        onClick={() => setMode(m)}
                        className={`text-xs px-2 py-1 rounded border ${mode === m ? 'bg-vscode-blue border-vscode-blue text-white' : 'border-gray-600 text-gray-400 hover:border-gray-400'}`}
                    >
                        {m}
                    </button>
                ))}
            </div>
            <div className="flex gap-2">
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                        e.preventDefault();
                        handleSend();
                    }
                }}
                placeholder="Ask RepoWeaver..."
                className="flex-1 bg-vscode-input text-white px-3 py-2 rounded border border-gray-700 focus:border-vscode-blue outline-none resize-none h-20"
              />
              <button
                onClick={handleSend}
                disabled={loading || !input.trim()}
                className="bg-vscode-blue hover:bg-blue-600 text-white px-4 rounded flex items-center justify-center disabled:opacity-50"
              >
                <Send className="w-5 h-5" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default App;

function WizardRow({ label, value }) {
  const ready = value === true;
  const missing = value === false;
  return (
    <div className="flex items-center justify-between">
      <span className="text-sm text-gray-300">{label}</span>
      <span className={`text-sm font-mono ${ready ? 'text-green-400' : missing ? 'text-red-400' : 'text-yellow-400'}`}>
        {ready ? 'Ready' : missing ? 'Missing' : 'Unknown'}
      </span>
    </div>
  );
}
