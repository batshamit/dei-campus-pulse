"use client";

import React, { useState, useEffect, useRef } from "react";
import { 
  Send, BookOpen, AlertCircle, FileText, User as UserIcon, LogOut, 
  Upload, Terminal, Sparkles, ChevronRight, X, Layers, Trash2, CheckCircle2,
  Menu, Paperclip
} from "lucide-react";

// Types & Interfaces
interface UserProfile {
  id: string;
  username: string;
  full_name: string;
  role: string;
  course_codes: string[];
}

interface Citation {
  index: number;
  filename: string;
  source_type: string;
  page_num: number;
  course_code: string | null;
  score: number;
}

interface Message {
  role: "user" | "assistant";
  text: string;
  persona?: string;
  citations?: Citation[];
  loading?: boolean;
}

interface DocumentLedgerItem {
  id: string;
  filename: string;
  course_code: string | null;
  source_type: string;
  size_bytes: number;
  chunk_count: number;
  status: string;
  uploader_id?: string | null;
  uploaded_at: string;
}

const BACKEND_URL = "";

// Markdown Response Formatter Utility
function renderFormattedResponse(text: string) {
  if (!text) return null;

  const lines = text.split("\n");
  const elements: React.ReactNode[] = [];
  let currentList: React.ReactNode[] = [];
  let inList = false;
  let inTable = false;
  let tableHeaders: string[] = [];
  let tableRows: string[][] = [];

  const parseInlineMarkdown = (line: string): React.ReactNode => {
    const parts = line.split(/\*\*([^*]+)\*\*/g);
    return parts.map((part, idx) => {
      if (idx % 2 === 1) {
        return <strong key={idx} style={{ color: "#ffffff", fontWeight: 700 }}>{part}</strong>;
      }
      return part;
    });
  };

  const flushList = (key: number) => {
    if (currentList.length > 0) {
      elements.push(
        <ul key={`ul-${key}`} style={{ listStyleType: "disc", paddingLeft: "1.5rem", margin: "0.5rem 0", display: "flex", flexDirection: "column", gap: "0.35rem" }}>
          {currentList}
        </ul>
      );
      currentList = [];
      inList = false;
    }
  };

  const flushTable = (key: number) => {
    if (inTable) {
      elements.push(
        <div key={`table-wrapper-${key}`} style={{ overflowX: "auto", margin: "0.75rem 0", border: "1px solid var(--gemini-border)", borderRadius: "8px", background: "rgba(255,255,255,0.01)", width: "100%" }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.85rem", textAlign: "left" }}>
            {tableHeaders.length > 0 && (
              <thead>
                <tr style={{ borderBottom: "2px solid var(--gemini-border)", background: "rgba(255,255,255,0.02)" }}>
                  {tableHeaders.map((h, i) => (
                    <th key={i} style={{ padding: "0.6rem 0.8rem", fontWeight: 700, color: "#ffffff" }}>{h}</th>
                  ))}
                </tr>
              </thead>
            )}
            <tbody>
              {tableRows.map((row, i) => (
                <tr key={i} style={{ borderBottom: "1px solid var(--gemini-border)", background: i % 2 === 1 ? "rgba(255,255,255,0.005)" : "transparent" }}>
                  {row.map((cell, j) => (
                    <td key={j} style={{ padding: "0.6rem 0.8rem", color: "var(--gemini-ink)" }}>{parseInlineMarkdown(cell)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      tableHeaders = [];
      tableRows = [];
      inTable = false;
    }
  };

  for (let idx = 0; idx < lines.length; idx++) {
    const line = lines[idx];
    const trimmed = line.trim();

    // 1. Table Processing
    if (trimmed.startsWith("|")) {
      flushList(idx);
      inTable = true;
      const cells = line.split("|").map(c => c.trim()).filter((_, i, arr) => i > 0 && i < arr.length - 1);
      
      if (cells.every(c => c.startsWith("-"))) {
        continue;
      }
      
      if (tableHeaders.length === 0 && tableRows.length === 0) {
        tableHeaders = cells;
      } else {
        tableRows.push(cells);
      }
      continue;
    } else if (inTable) {
      flushTable(idx);
    }

    // 2. List Processing
    if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
      inList = true;
      const listContent = trimmed.substring(2);
      currentList.push(
        <li key={currentList.length} style={{ color: "var(--gemini-ink)", fontSize: "0.88rem", lineHeight: 1.5 }}>
          {parseInlineMarkdown(listContent)}
        </li>
      );
      continue;
    } else if (inList) {
      flushList(idx);
    }

    // 3. Warning Notification block
    if (trimmed.startsWith("WARNING:")) {
      elements.push(
        <div key={idx} className="gemini-pill gemini-pill-danger" style={{ display: "flex", flexDirection: "column", gap: "0.25rem", borderRadius: "10px", padding: "0.65rem 0.85rem", textTransform: "none", fontSize: "0.82rem", margin: "0.75rem 0", background: "rgba(239, 68, 68, 0.08)", border: "1px solid rgba(239, 68, 68, 0.25)", width: "100%" }}>
          <strong style={{ display: "flex", alignItems: "center", gap: "0.35rem", color: "#f87171" }}>
            <span style={{ display: "inline-block", width: "6px", height: "6px", background: "#ef4444", borderRadius: "50%" }} />
            {trimmed}
          </strong>
        </div>
      );
      continue;
    }

    // 4. Headings
    if (trimmed.startsWith("### ")) {
      elements.push(
        <h4 key={idx} style={{ fontSize: "1.02rem", fontWeight: 700, color: "#ffffff", margin: "0.75rem 0 0.35rem 0", letterSpacing: "-0.01em" }}>
          {parseInlineMarkdown(trimmed.substring(4))}
        </h4>
      );
      continue;
    } else if (trimmed.startsWith("## ")) {
      elements.push(
        <h3 key={idx} style={{ fontSize: "1.18rem", fontWeight: 800, color: "#ffffff", margin: "1rem 0 0.5rem 0", letterSpacing: "-0.02em" }}>
          {parseInlineMarkdown(trimmed.substring(3))}
        </h3>
      );
      continue;
    }

    // 5. Normal paragraphs
    if (trimmed) {
      elements.push(
        <p key={idx} style={{ margin: "0.4rem 0", color: "var(--gemini-ink)", fontSize: "0.88rem", lineHeight: 1.5 }}>
          {parseInlineMarkdown(line)}
        </p>
      );
    } else {
      elements.push(<div key={idx} style={{ height: "0.5rem" }} />);
    }
  }

  flushList(lines.length);
  flushTable(lines.length);

  return <div style={{ display: "flex", flexDirection: "column" }}>{elements}</div>;
}

export default function CampusPulseDashboard() {
  // Authentication & Session state
  const [user, setUser] = useState<UserProfile | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [authTab, setAuthTab] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [authRole, setAuthRole] = useState("student");
  const [authCourses, setAuthCourses] = useState("");
  const [authError, setAuthError] = useState("");

  // RAG Chat console state
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessionId, setSessionId] = useState("");
  const [persona, setPersona] = useState("newcomer");
  const [isStreaming, setIsStreaming] = useState(false);
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);

  // History states
  const [conversations, setConversations] = useState<{ session_id: string; title: string; updated_at: string }[]>([]);
  const [conversationsLoading, setConversationsLoading] = useState(false);


  // Ledger catalog and comparison state
  const [documents, setDocuments] = useState<DocumentLedgerItem[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<DocumentLedgerItem | null>(null);
  const [compareDocA, setCompareDocA] = useState<DocumentLedgerItem | null>(null);
  const [compareDocB, setCompareDocB] = useState<DocumentLedgerItem | null>(null);
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadCourseCode, setUploadCourseCode] = useState("");
  const [uploadStatus, setUploadStatus] = useState("");
  const [docSearchQuery, setDocSearchQuery] = useState("");
  const [selectedSourceType, setSelectedSourceType] = useState<string>("all");

  // Live Admissions-Assistant Styled Counter states
  const [totalQueries, setTotalQueries] = useState<number | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const fetchQueryStats = async () => {
    try {
      const res = await fetch(`${BACKEND_URL}/api/chat/query-stats`);
      if (res.ok) {
        const data = await res.json();
        setTotalQueries(data.total_queries);
        if (data.last_updated) {
          const date = new Date(data.last_updated);
          const timeStr = date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
          setLastUpdated(timeStr);
        }
      }
    } catch (err) {
      console.error("Failed to fetch query stats", err);
    }
  };

  // Restore authenticated profiles and fetch stats
  useEffect(() => {
    setSessionId(Math.random().toString(36).substring(7));
    fetchDocuments();
    fetchQueryStats();
    const savedToken = localStorage.getItem("dei_rag_token");
    if (savedToken) {
      setToken(savedToken);
      fetchProfile(savedToken);
      fetchConversations(savedToken);
    } else {
      fetchConversations();
    }

    // Auto-update query stats every 15 seconds for a dynamic feel
    const interval = setInterval(fetchQueryStats, 15000);
    return () => clearInterval(interval);
  }, []);



  // Scroll to bottom of message logs
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Read documents list from database gateway
  const fetchDocuments = async (authToken?: string) => {
    try {
      const headers: HeadersInit = authToken ? { Authorization: `Bearer ${authToken}` } : {};
      const res = await fetch(`${BACKEND_URL}/api/documents/ledger`, { headers });
      if (res.ok) {
        const data = await res.json();
        setDocuments(data);
      }
    } catch (e) {
      console.error("Failed to load documents ledger", e);
    }
  };

  // Fetch logged in profile details
  const fetchProfile = async (authToken: string) => {
    try {
      const res = await fetch(`${BACKEND_URL}/api/auth/me`, {
        headers: { Authorization: `Bearer ${authToken}` }
      });
      if (res.ok) {
        const data = await res.json();
        setUser(data);
        fetchDocuments(authToken);
        fetchConversations(authToken);
      } else {
        handleLogout();
      }
    } catch (e) {
      handleLogout();
    }
  };

  // Clear local profile and authentication keys
  const handleLogout = () => {
    setUser(null);
    setToken(null);
    localStorage.removeItem("dei_rag_token");
    setSelectedDoc(null);
    setCompareDocA(null);
    setCompareDocB(null);
    fetchConversations(undefined);
    fetchDocuments();
  };

  const fetchConversations = async (authToken?: string) => {
    const activeToken = authToken || token;
    if (!activeToken) {
      try {
        const stored = localStorage.getItem("dei_anon_conversations");
        if (stored) {
          setConversations(JSON.parse(stored));
        } else {
          setConversations([]);
        }
      } catch (e) {
        setConversations([]);
      }
      return;
    }
    setConversationsLoading(true);
    try {
      const res = await fetch(`${BACKEND_URL}/api/chat/conversations`, {
        headers: { Authorization: `Bearer ${activeToken}` }
      });
      if (res.ok) {
        const data = await res.json();
        setConversations(data);
      }
    } catch (e) {
      console.error("Failed to load conversations history", e);
    } finally {
      setConversationsLoading(false);
    }
  };

  const loadConversation = async (sid: string) => {
    if (!token) {
      try {
        const stored = localStorage.getItem(`dei_anon_messages_${sid}`);
        if (stored) {
          setMessages(JSON.parse(stored));
          setSessionId(sid);
          setActiveCitation(null);
        }
      } catch (e) {
        console.error("Failed to load anonymous conversation messages", e);
      }
      return;
    }
    try {
      const res = await fetch(`${BACKEND_URL}/api/chat/conversations/${sid}`, {
        headers: { Authorization: `Bearer ${token}` }
      });
      if (res.ok) {
        const data = await res.json();
        setMessages(data);
        setSessionId(sid);
        setActiveCitation(null);
      } else {
        console.error("Failed to load conversation messages");
      }
    } catch (e) {
      console.error("Error loading conversation messages", e);
    }
  };

  const deleteConversation = async (sid: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm("Are you sure you want to delete this chat session?")) return;
    if (!token) {
      try {
        const stored = localStorage.getItem("dei_anon_conversations");
        if (stored) {
          const list = JSON.parse(stored) as any[];
          const filtered = list.filter(c => c.session_id !== sid);
          localStorage.setItem("dei_anon_conversations", JSON.stringify(filtered));
          setConversations(filtered);
        }
        localStorage.removeItem(`dei_anon_messages_${sid}`);
        if (sessionId === sid) {
          startNewChat();
        }
      } catch (err) {
        console.error("Error deleting anonymous conversation", err);
      }
      return;
    }
    try {
      const res = await fetch(`${BACKEND_URL}/api/chat/conversations/${sid}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` }
      });
      if (res.ok) {
        fetchConversations(token);
        if (sessionId === sid) {
          startNewChat();
        }
      }
    } catch (e) {
      console.error("Error deleting conversation", e);
    }
  };

  const startNewChat = () => {
    setMessages([]);
    setQuery("");
    setSessionId(Math.random().toString(36).substring(7));
    setActiveCitation(null);
  };


  // Register or Login form submission handler
  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError("");

    if (authTab === "login") {
      try {
        const formData = new URLSearchParams();
        formData.append("username", username);
        formData.append("password", password);

        const res = await fetch(`${BACKEND_URL}/api/auth/login`, {
          method: "POST",
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
          body: formData.toString()
        });

        if (!res.ok) {
          const data = await res.json();
          throw new Error(data.detail || "Authentication failed.");
        }

        const data = await res.json();
        setToken(data.access_token);
        setUser(data.user);
        localStorage.setItem("dei_rag_token", data.access_token);
        setShowAuthModal(false);
        fetchDocuments(data.access_token);
        fetchConversations(data.access_token);
        setUsername("");
        setPassword("");
      } catch (err: any) {
        setAuthError(err.message || "Invalid Roll Number/Staff ID or password.");
      }
    } else {
      try {
        const payload = {
          username,
          password,
          full_name: fullName,
          role: authRole,
          course_codes: authCourses ? authCourses.split(",").map(c => c.trim().toUpperCase()) : []
        };

        const res = await fetch(`${BACKEND_URL}/api/auth/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });

        if (!res.ok) {
          const data = await res.json();
          throw new Error(data.detail || "Registration failed.");
        }

        setAuthTab("login");
        setAuthError("Registration successful! Please login.");
      } catch (err: any) {
        setAuthError(err.message || "Failed to register profile.");
      }
    }
  };

  // Upload syllabus/regulations PDFs
  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) return;

    setUploadStatus("Extracting paragraphs & parsing tables...");
    const formData = new FormData();
    formData.append("file", uploadFile);
    if (uploadCourseCode) {
      formData.append("course_code", uploadCourseCode.trim());
    }

    try {
      const res = await fetch(`${BACKEND_URL}/api/documents/upload`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: formData
      });

      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || "Ingestion process failed.");
      }

      setUploadStatus("Successfully vectorized and loaded into Qdrant!");
      setTimeout(() => {
        setShowUploadModal(false);
        setUploadFile(null);
        setUploadCourseCode("");
        setUploadStatus("");
        fetchDocuments(token || undefined);
      }, 1200);
    } catch (err: any) {
      setUploadStatus(`Error: ${err.message}`);
    }
  };

  // Delete syllabus from RAG indexes
  const handleDeleteDocument = async (docId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm("Are you sure you want to delete this document from the ledger?")) return;

    try {
      const res = await fetch(`${BACKEND_URL}/api/documents/${docId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` }
      });

      if (res.ok) {
        if (selectedDoc && selectedDoc.id === docId) {
          setSelectedDoc(null);
        }
        fetchDocuments(token || undefined);
      } else {
        const err = await res.json();
        alert(err.detail || "Failed to delete document.");
      }
    } catch (err) {
      console.error(err);
    }
  };

  // RAG query streamer connection
  const sendQuery = async (queryOverride?: string) => {
    const userText = queryOverride || query;
    if (!userText.trim() || isStreaming) return;

    setQuery("");
    setIsStreaming(true);

    const userMessage: Message = { role: "user", text: userText, persona };
    const assistantMessage: Message = { role: "assistant", text: "", loading: true };

    setMessages(prev => [...prev, userMessage, assistantMessage]);

    try {
      const headers: HeadersInit = { "Content-Type": "application/json" };
      if (token) {
        headers["Authorization"] = `Bearer ${token}`;
      }

      const response = await fetch(`${BACKEND_URL}/api/chat/query`, {
        method: "POST",
        headers,
        body: JSON.stringify({
          query: userText,
          session_id: sessionId,
          persona
        })
      });

      if (!response.ok) {
        throw new Error("RAG API gateway connection error.");
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();
      let accumText = "";
      let foundCitations: Citation[] = [];

      if (!reader) throw new Error("Stream not readable.");

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split("\n");

        for (const line of lines) {
          if (line.startsWith("data:")) {
            const dataStr = line.substring(5).trim();
            if (dataStr === "[DONE]") break;

            try {
              const parsed = JSON.parse(dataStr);
              if (parsed.citations) {
                foundCitations = parsed.citations;
              } else if (parsed.token) {
                accumText += parsed.token;
                
                setMessages(prev => {
                  const updated = [...prev];
                  const lastIdx = updated.length - 1;
                  updated[lastIdx] = {
                    role: "assistant",
                    text: accumText,
                    citations: foundCitations,
                    loading: false
                  };
                  return updated;
                });
              } else if (parsed.error) {
                accumText = `Error: ${parsed.error}`;
                setMessages(prev => {
                  const updated = [...prev];
                  const lastIdx = updated.length - 1;
                  updated[lastIdx] = { role: "assistant", text: accumText, loading: false };
                  return updated;
                });
              }
            } catch (je) {
              // Ignore incomplete JSON chunks
            }
          }
        }
      }

      // Save anonymous conversation in localStorage
      if (!token) {
        const finalAssistantMessage: Message = {
          role: "assistant",
          text: accumText,
          citations: foundCitations,
          loading: false
        };
        setMessages(prev => {
          const updated = [...prev];
          const lastIdx = updated.length - 1;
          updated[lastIdx] = finalAssistantMessage;
          localStorage.setItem(`dei_anon_messages_${sessionId}`, JSON.stringify(updated));
          return updated;
        });

        // Update anonymous conversations list
        const storedList = localStorage.getItem("dei_anon_conversations");
        let list = [];
        if (storedList) {
          try {
            list = JSON.parse(storedList);
          } catch (e) {}
        }
        
        const existingIdx = list.findIndex((c: any) => c.session_id === sessionId);
        if (existingIdx !== -1) {
          list[existingIdx].updated_at = new Date().toISOString();
        } else {
          list.unshift({
            session_id: sessionId,
            title: userText.length > 50 ? userText.substring(0, 47) + "..." : userText,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString()
          });
        }
        localStorage.setItem("dei_anon_conversations", JSON.stringify(list));
      }
    } catch (e: any) {
      console.error(e);
      setMessages(prev => {
        const updated = [...prev];
        const lastIdx = updated.length - 1;
        updated[lastIdx] = {
          role: "assistant",
          text: `Failed to fetch response: ${e.message || "server port closed."}`,
          loading: false
        };
        return updated;
      });
    } finally {
      setIsStreaming(false);
      setTimeout(fetchQueryStats, 2500);
      fetchConversations();
    }
  };

  // Badges styling helpers
  const getProvenanceBadgeClass = (sourceType: string) => {
    switch (sourceType.toLowerCase()) {
      case "academic_rules": return "gemini-pill-rules";
      case "course_materials": return "gemini-pill-syllabus";
      case "web_cache": return "gemini-pill-web";
      case "social_notifications": return "gemini-pill-social";
      default: return "gemini-pill-rules";
    }
  };

  const getSourceTypeName = (sourceType: string) => {
    switch (sourceType.toLowerCase()) {
      case "academic_rules": return "Official Rules";
      case "course_materials": return "Syllabus";
      case "web_cache": return "Official Website";
      case "social_notifications": return "LinkedIn Board";
      default: return sourceType;
    }
  };

  const hasConflictWarning = (docName: string) => {
    return docName.toLowerCase().includes("syllabus") || docName.toLowerCase().includes("credit");
  };

  return (
    <div className="gemini-app-layout">
      
      {/* Collapsible Sidebar Drawer (Claude/Gemini Style) */}
      <aside className={`gemini-sidebar ${sidebarCollapsed ? "collapsed" : ""}`}>
        {/* Drawer Header */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "1.25rem", borderBottom: "1px solid var(--gemini-border)", flexShrink: 0 }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <div className="bg-gradient-to-tr from-indigo-500 via-purple-500 to-pink-500 p-1 rounded-lg">
              <Sparkles className="w-4 h-4 text-white animate-pulse" />
            </div>
            <span style={{ fontSize: "0.95rem", fontWeight: 700, letterSpacing: "-0.02em" }}>
              <span className="gemini-gradient-text">DEI Campus Pulse</span>
            </span>
          </div>
          
          <button 
            onClick={() => setSidebarCollapsed(true)}
            style={{ background: "none", border: "none", color: "var(--gemini-ink-soft)", cursor: "pointer", display: "flex", padding: "0.2rem" }}
            title="Collapse sidebar"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Telemetry Counter Widget Inside Sidebar (Claude style) */}
        <div style={{ padding: "1rem 1.25rem 0.5rem 1.25rem", flexShrink: 0 }}>
          <div className="gemini-telemetry-chip" style={{ width: "100%", justifyContent: "center", boxSizing: "border-box" }}>
            <span className="gemini-live-dot" />
            <span style={{ fontSize: "0.68rem" }}>
              DECODED &bull; {totalQueries !== null ? totalQueries : "---"} RAG QUERIES
            </span>
          </div>
        </div>

        {/* New Chat Button */}
        <div style={{ padding: "0.75rem 1.25rem", flexShrink: 0 }}>
          <button 
            onClick={startNewChat}
            className="gemini-btn gemini-btn-ghost"
            style={{ width: "100%", borderRadius: "10px", justifyContent: "center", padding: "0.55rem", fontSize: "0.85rem" }}
          >
            <span>+ New Conversation</span>
          </button>
        </div>

        {/* Saved Conversations list */}
        <div style={{ flex: "1 1 0%", overflowY: "auto", padding: "0.5rem 1.25rem", display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          <h4 style={{ fontSize: "0.72rem", color: "var(--gemini-ink-soft)", textTransform: "uppercase", letterSpacing: "0.05em", fontWeight: 700, marginBottom: "0.25rem", paddingLeft: "0.25rem" }}>
            Saved Conversations
          </h4>
          {conversationsLoading ? (
            <div style={{ fontSize: "0.75rem", color: "var(--gemini-ink-faint)", paddingLeft: "0.25rem" }}>Loading history...</div>
          ) : conversations.length > 0 ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.25rem" }}>
              {conversations.map(conv => {
                const isActive = sessionId === conv.session_id;
                return (
                  <div
                    key={conv.session_id}
                    onClick={() => loadConversation(conv.session_id)}
                    className={`gemini-history-item ${isActive ? "active" : ""}`}
                    style={{
                      fontSize: "0.78rem",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      paddingRight: "0.4rem"
                    }}
                  >
                    <div style={{ display: "flex", alignItems: "center", gap: "0.45rem", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", flex: 1 }}>
                      <FileText className="w-3.5 h-3.5 text-purple-400 shrink-0" />
                      <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={conv.title}>
                        {conv.title}
                      </span>
                    </div>
                    <button
                      onClick={(e) => deleteConversation(conv.session_id, e)}
                      style={{
                        background: "none",
                        border: "none",
                        color: "var(--gemini-ink-faint)",
                        cursor: "pointer",
                        display: "flex",
                        padding: "0.2rem",
                        borderRadius: "4px"
                      }}
                      className="hover:text-red-400 hover:bg-red-400/10 shrink-0"
                      title="Delete chat"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                );
              })}
              {!user && (
                <div style={{ fontSize: "0.65rem", color: "var(--gemini-ink-faint)", padding: "0.5rem 0.25rem 0 0.25rem", borderTop: "1px dashed var(--gemini-border)", marginTop: "0.25rem", fontStyle: "italic", lineHeight: 1.3 }}>
                  Saved locally on this device. Sign in to sync.
                </div>
              )}
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
              <div style={{ fontSize: "0.74rem", color: "var(--gemini-ink-faint)", paddingLeft: "0.25rem", fontStyle: "italic" }}>
                No saved chats yet.
              </div>
              {!user && (
                <div style={{ fontSize: "0.68rem", color: "var(--gemini-ink-faint)", paddingLeft: "0.25rem", lineHeight: 1.3 }}>
                  Sign in to sync your conversation history across devices.
                </div>
              )}
            </div>
          )}
        </div>

        {/* Quick Links instead of ledger catalog */}
        <div style={{ flex: "0 0 auto", padding: "0.75rem 1.25rem", borderTop: "1px solid var(--gemini-border)", display: "flex", flexDirection: "column", minHeight: 0 }}>
          <h4 style={{ fontSize: "0.72rem", color: "var(--gemini-ink-soft)", textTransform: "uppercase", letterSpacing: "0.05em", fontWeight: 700, marginBottom: "0.5rem", paddingLeft: "0.25rem", flexShrink: 0 }}>
            Campus Quick Links
          </h4>
          <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem", maxHeight: "170px", overflowY: "auto", paddingRight: "0.2rem" }}>
            {[
              { label: "Vision 2031 Goals", query: "What are the key initiatives under DEI's Vision 2031?" },
              { label: "B.Tech Curriculums", query: "Which branches of engineering (B.Tech) can one pursue at Dayalbagh Educational Institute?" },
              { label: "B.Arch Architecture", query: "What are the details of the B.Arch program at DEI, including duration, intake, and eligibility?" },
              { label: "AYUSH (BHMS) Medicine", query: "What courses are offered by the Faculty of Integrated Medicine (AYUSH), and what is the admission criteria?" },
              { label: "Non-University Courses", query: "What non-university and modular certificate courses are offered at the Women's Polytechnic or DEI?" },
              { label: "Outreach Program (ICT)", query: "List the ICT campuses and distance education centres of DEI along with their Deans." },
              { label: "Tribal Upliftment Outreach", query: "How does DEI support tribal communities in Rajaborari and Timarni through its school systems?" },
              { label: "Anti-Ragging Policy", query: "Explain the anti-ragging policy, rules, and punishments for perpetrators at DEI." },
              { label: "UGC Student Grievance", query: "Explain the UGC regulations for redressal of student grievances in 2023." },
              { label: "Hostel Accommodations", query: "Is hostel accommodation available for students?" },
              { label: "Admissions & Deadlines", query: "What is the admission process, timeline, including deadlines?" },
              { label: "Evaluation Criteria", query: "Explain the continuous evaluation system and grading structure at DEI" }
            ].map((link, idx) => (
              <div 
                key={idx}
                onClick={() => sendQuery(link.query)}
                className="gemini-history-item"
                style={{ fontSize: "0.78rem" }}
              >
                <Sparkles className="w-3 h-3 text-purple-400 shrink-0" />
                <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }} title={link.label}>
                  {link.label}
                </span>
              </div>
            ))}
          </div>
        </div>




        {/* Sidebar Bottom: User Profile Section & Ingest triggers */}
        <div style={{ padding: "1.25rem", borderTop: "1px solid var(--gemini-border)", flexShrink: 0, display: "flex", flexDirection: "column", gap: "0.75rem" }}>
          {user ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <div style={{ display: "flex", flexDirection: "column" }}>
                  <span style={{ fontSize: "0.82rem", fontWeight: 600, color: "#f3f4f6" }}>{user.full_name}</span>
                  <span style={{ fontSize: "0.7rem", color: "var(--gemini-violet)", fontWeight: 700, textTransform: "uppercase" }}>{user.role}</span>
                </div>
                <button 
                  onClick={handleLogout}
                  style={{ background: "none", border: "none", color: "#f87171", cursor: "pointer", fontSize: "0.75rem", fontWeight: 600 }}
                >
                  Sign Out
                </button>
              </div>
              
              {/* Go to Admin workspace inside sidebar bottom if verified faculty */}
              {user && (user.role === "faculty" || user.role === "admin") && (
                <button 
                  onClick={() => window.location.href = "/admin"}
                  className="gemini-btn gemini-btn-primary animate-pulse"
                  style={{ width: "100%", borderRadius: "8px", padding: "0.45rem", fontSize: "0.78rem" }}
                >
                  <Layers className="w-3.5 h-3.5" />
                  <span>Go to Admin Console</span>
                </button>
              )}
            </div>
          ) : (
            <button 
              onClick={() => { setAuthTab("login"); setAuthError(""); setShowAuthModal(true); }}
              className="gemini-btn gemini-btn-primary"
              style={{ width: "100%", borderRadius: "8px", padding: "0.5rem", fontSize: "0.8rem", justifyContent: "center" }}
            >
              <UserIcon className="w-3.5 h-3.5" />
              <span>Verify roll profile</span>
            </button>
          )}
        </div>
      </aside>

      {/* Immersive Main Chat matrices (Gemini/Claude style) */}
      <main className="gemini-main" style={{ display: "flex", flexDirection: "column", height: "100%", overflow: "hidden" }}>
        
        {/* Immersive top header console */}
        <header className="gemini-matrix-header">
          <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
            {sidebarCollapsed && (
              <button 
                onClick={() => setSidebarCollapsed(false)}
                style={{ background: "none", border: "none", color: "#f3f4f6", cursor: "pointer", display: "flex", padding: "0.25rem" }}
                title="Expand sidebar"
              >
                <Menu className="w-5 h-5 text-gray-300 hover:text-white" />
              </button>
            )}
            <span style={{ fontSize: "1rem", fontWeight: 700, color: "#f3f4f6", letterSpacing: "-0.01em" }}>
              DEI Campus Pulse <span style={{ color: "var(--gemini-violet)", fontSize: "0.75rem", fontStyle: "italic", marginLeft: "4px" }}>RAG Matrix v1</span>
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
            {/* Go to Admin workspace if verified faculty */}
            {user && (user.role === "faculty" || user.role === "admin") && (
              <button 
                onClick={() => window.location.href = "/admin"}
                className="gemini-btn gemini-btn-primary animate-pulse"
                style={{ padding: "0.4rem 0.95rem", fontSize: "0.75rem", borderRadius: "8px" }}
              >
                <Layers className="w-3.5 h-3.5" />
                <span>Admin Console</span>
              </button>
            )}

            <div className="flex items-center gap-1.5 px-3 py-1 bg-white/5 border border-white/5 rounded-full text-[10px] text-gray-400 font-semibold uppercase tracking-wide">
              <span className="gemini-live-dot" />
              <span>Local GPU V100 ACTIVE</span>
            </div>
          </div>
        </header>

        {/* Full-width Chat Viewport (Centered, clean workspace) */}
        <div style={{ flex: 1, display: "flex", flexDirection: "column", overflow: "hidden", position: "relative", width: "100%", alignItems: "center" }}>
          
          {/* Centered Scrollable Chat Container */}
          <div className="gemini-chat-container" style={{ flex: 1, width: "100%", maxWidth: "820px", padding: "2rem 1.5rem 1rem 1.5rem" }}>
            <div className="gemini-chat-viewport" style={{ maxWidth: "100%", width: "100%" }}>
              
              {messages.length === 0 && (
                <>
                  {/* Watermark backdrop */}
                  <div className="gemini-watermark-container">
                    <svg className="gemini-watermark-svg text-purple-500/20 watermark-spin" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
                      <circle cx="50" cy="50" r="45" stroke="currentColor" strokeWidth="0.2" strokeDasharray="3 3" />
                      <circle cx="50" cy="50" r="35" stroke="currentColor" strokeWidth="0.4" />
                      <path d="M50 10 L50 90 M10 50 L90 50" stroke="currentColor" strokeWidth="0.2" strokeDasharray="2 2" />
                      <circle cx="50" cy="50" r="4" fill="currentColor" opacity="0.4" />
                      <path d="M25 45 Q37.5 30 50 45 T75 45" stroke="currentColor" strokeWidth="0.6" fill="none" />
                      <path d="M25 55 Q37.5 70 50 55 T75 55" stroke="currentColor" strokeWidth="0.6" fill="none" />
                      <text x="50" y="27" textAnchor="middle" fill="currentColor" fontSize="3.5" fontWeight="bold" letterSpacing="0.1em" opacity="0.7">DEI</text>
                      <text x="50" y="78" textAnchor="middle" fill="currentColor" fontSize="2.8" fontWeight="bold" letterSpacing="0.05em" opacity="0.6">CAMPUS PULSE</text>
                    </svg>
                  </div>

                  {/* Centered Welcome Header */}
                  <div style={{ display: "flex", flexDirection: "column", alignItems: "center", textAlign: "center", margin: "4rem auto 1.5rem auto", maxWidth: "620px", gap: "1rem", position: "relative", zIndex: 10 }}>
                    <div className="bg-gradient-to-tr from-indigo-500 via-purple-500 to-pink-500 p-3 rounded-2xl" style={{ display: "inline-flex", boxShadow: "var(--gemini-glow-shadow)" }}>
                      <Sparkles className="w-7 h-7 text-white" />
                    </div>
                    <h2 className="gemini-gradient-text" style={{ fontSize: "2.3rem", fontWeight: 800, letterSpacing: "-0.03em", margin: 0 }}>
                      How can I help you today?
                    </h2>
                    <p style={{ fontSize: "0.95rem", color: "var(--gemini-ink-soft)", lineHeight: 1.6, margin: 0 }}>
                      Access localized RAG Intelligence. Ask the Local Advisor regarding engineering program specialist branches, hostel logistics, admissions schedules, and academic rules.
                    </p>
                  </div>

                  {/* 4 Cognitive Prompt Channel Nodes */}
                  <div className="gemini-suggestion-grid" style={{ position: "relative", zIndex: 10, marginBottom: "2rem" }}>
                    
                    <div 
                      onClick={() => sendQuery("What are the key initiatives under DEI's Vision 2031?")}
                      className="gemini-suggestion-box"
                    >
                      <div className="gemini-suggestion-node-icon" style={{ background: "rgba(236, 72, 153, 0.12)", color: "#ec4899", border: "1px solid rgba(236, 72, 153, 0.25)", boxShadow: "0 0 10px rgba(236, 72, 153, 0.15)" }}>
                        <Sparkles className="w-4 h-4" />
                      </div>
                      <div className="gemini-suggestion-node-content">
                        <h4 style={{ fontSize: "0.85rem", fontWeight: 700, color: "#f3f4f6", margin: 0 }}>DEI Vision Mandates</h4>
                        <p style={{ fontSize: "0.72rem", color: "var(--gemini-ink-soft)", lineHeight: 1.4, margin: 0 }}>
                          Explore strategic initiatives, green goals, and environmental prospectuses under DEI's Vision 2031.
                        </p>
                      </div>
                    </div>
                    
                    <div 
                      onClick={() => sendQuery("Which branches of engineering (B.Tech) can one pursue at Dayalbagh Educational Institute?")}
                      className="gemini-suggestion-box"
                    >
                      <div className="gemini-suggestion-node-icon" style={{ background: "rgba(139, 92, 246, 0.12)", color: "#8b5cf6", border: "1px solid rgba(139, 92, 246, 0.25)", boxShadow: "0 0 10px rgba(139, 92, 246, 0.15)" }}>
                        <BookOpen className="w-4 h-4" />
                      </div>
                      <div className="gemini-suggestion-node-content">
                        <h4 style={{ fontSize: "0.85rem", fontWeight: 700, color: "#f3f4f6", margin: 0 }}>Academic Curriculums</h4>
                        <p style={{ fontSize: "0.72rem", color: "var(--gemini-ink-soft)", lineHeight: 1.4, margin: 0 }}>
                          Review active branches of B.Tech offering admissions, specialty courses, and credit modules.
                        </p>
                      </div>
                    </div>

                    <div 
                      onClick={() => sendQuery("Is hostel accommodation available for students?")}
                      className="gemini-suggestion-box"
                    >
                      <div className="gemini-suggestion-node-icon" style={{ background: "rgba(16, 185, 129, 0.12)", color: "#10b981", border: "1px solid rgba(16, 185, 129, 0.25)", boxShadow: "0 0 10px rgba(16, 185, 129, 0.15)" }}>
                        <Layers className="w-4 h-4" />
                      </div>
                      <div className="gemini-suggestion-node-content">
                        <h4 style={{ fontSize: "0.85rem", fontWeight: 700, color: "#f3f4f6", margin: 0 }}>Campus Logistics</h4>
                        <p style={{ fontSize: "0.72rem", color: "var(--gemini-ink-soft)", lineHeight: 1.4, margin: 0 }}>
                          Track student accommodation rules, boarding guidelines, and resource allocations.
                        </p>
                      </div>
                    </div>

                    <div 
                      onClick={() => sendQuery("What is the admission process, timeline, including application deadlines and entrance test dates?")}
                      className="gemini-suggestion-box"
                    >
                      <div className="gemini-suggestion-node-icon" style={{ background: "rgba(79, 70, 229, 0.12)", color: "#4f46e5", border: "1px solid rgba(79, 70, 229, 0.25)", boxShadow: "0 0 10px rgba(79, 70, 229, 0.15)" }}>
                        <Terminal className="w-4 h-4" />
                      </div>
                      <div className="gemini-suggestion-node-content">
                        <h4 style={{ fontSize: "0.85rem", fontWeight: 700, color: "#f3f4f6", margin: 0 }}>Admissions Schedule</h4>
                        <p style={{ fontSize: "0.72rem", color: "var(--gemini-ink-soft)", lineHeight: 1.4, margin: 0 }}>
                          Check entrance test schedules, deadlines, cutoff details, and application workflows.
                        </p>
                      </div>
                    </div>

                  </div>
                </>
              )}

              {messages.map((msg, idx) => (
                <div 
                  key={idx}
                  className="fade-in-message"
                  style={{
                    display: "flex",
                    gap: "0.75rem",
                    justifyContent: msg.role === "user" ? "flex-end" : "flex-start",
                    alignItems: "flex-start"
                  }}
                >
                  {msg.role === "assistant" && (
                    <div style={{ width: "2rem", height: "2rem", borderRadius: "50%", background: "linear-gradient(135deg, var(--gemini-indigo) 0%, var(--gemini-fuchsia) 100%)", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, boxShadow: "0 0 10px rgba(139, 92, 246, 0.4)" }}>
                      <Sparkles className="w-4 h-4 text-white" />
                    </div>
                  )}

                  <div style={{ maxWidth: "80%", display: "flex", flexDirection: "column", gap: "0.35rem" }}>
                    <div 
                      className={msg.role === "user" ? "gemini-chat-bubble-user" : "gemini-chat-bubble-assistant"}
                      style={{
                        padding: "0.85rem 1.1rem",
                        fontSize: "0.94rem",
                        lineHeight: 1.6,
                        color: "#f3f4f6",
                        boxShadow: msg.role === "assistant" ? "0 4px 20px rgba(0,0,0,0.15)" : "none"
                      }}
                    >
                      {msg.loading ? (
                        <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", fontSize: "0.78rem", color: "var(--gemini-ink-soft)" }}>
                          <span className="w-1.5 h-1.5 bg-purple-400 rounded-full animate-bounce" />
                          <span className="w-1.5 h-1.5 bg-purple-400 rounded-full animate-bounce [animation-delay:0.2s]" />
                          <span className="w-1.5 h-1.5 bg-purple-400 rounded-full animate-bounce [animation-delay:0.4s]" />
                          <span>Scanning local RAG models...</span>
                        </div>
                      ) : (
                        <div className="font-medium" style={{ width: "100%" }}>
                          {renderFormattedResponse(msg.text)}
                        </div>
                      )}
                    </div>

                  </div>

                  {msg.role === "user" && (
                    <div style={{ width: "2rem", height: "2rem", borderRadius: "50%", background: "rgba(255, 255, 255, 0.05)", border: "1px solid var(--gemini-border)", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
                      <UserIcon className="w-4 h-4 text-gray-300" style={{ margin: "auto" }} />
                    </div>
                  )}
                </div>
              ))}
              <div ref={chatEndRef} />
            </div>
          </div>

          {/* Floating Glass Capsule Input Bar Container (Centered) */}
          <div className="gemini-input-pill-container" style={{ width: "100%", maxWidth: "820px" }}>
            
            {activeCitation && (
              <div style={{ padding: "0.5rem 1rem", background: "rgba(18, 16, 32, 0.5)", border: "1px solid var(--gemini-border)", borderRadius: "12px", display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: "0.78rem", marginBottom: "0.6rem" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", color: "var(--gemini-ink-soft)" }}>
                  <span style={{ fontWeight: 600, color: "#a5b4fc" }}>Citation [{activeCitation.index}]:</span>
                  <span style={{ fontWeight: 600, color: "#f3f4f6" }}>{activeCitation.filename}</span>
                  <span>(Page {activeCitation.page_num})</span>
                  <span style={{ color: "var(--gemini-ink-faint)" }}>| Score: {activeCitation.score.toFixed(4)}</span>
                </div>
                <button 
                  onClick={() => setActiveCitation(null)}
                  style={{ background: "none", border: "none", color: "#f87171", cursor: "pointer", fontWeight: 600 }}
                >
                  Close
                </button>
              </div>
            )}

            {/* Floating learning persona select tags */}
            <div className="gemini-floating-personas">
              {[
                { key: "default", label: "Core Advisor" },
                { key: "newcomer", label: "Newcomer Mode" },
                { key: "evaluator", label: "Evaluator Mode" },
                { key: "speed_runner", label: "Speed Summary" }
              ].map(item => (
                <div
                  key={item.key}
                  onClick={() => setPersona(item.key)}
                  className={`gemini-persona-pill ${persona === item.key ? "active" : ""}`}
                >
                  {item.label}
                </div>
              ))}
            </div>

            {/* Capsule input pill */}
            <div className="gemini-input-pill">
              <div style={{ display: "flex", color: "var(--gemini-ink-faint)", padding: "0.2rem" }}>
                <Terminal className="w-5 h-5 text-gray-600" />
              </div>

              <textarea 
                value={query}
                onChange={e => setQuery(e.target.value)}
                onKeyDown={e => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    sendQuery();
                  }
                }}
                placeholder={
                  isStreaming 
                    ? "Decoding context matrices..." 
                    : user 
                      ? "Ask local Advisor regarding regulations, guidelines, or courses..." 
                      : "Ask admissions assistant: eligibility, deadlines, prospectuses..."
                }
                disabled={isStreaming}
                className="gemini-input-textarea"
                rows={1}
                style={{ height: "38px" }}
              />

              <button 
                onClick={() => sendQuery()}
                disabled={!query.trim() || isStreaming}
                className="gemini-btn gemini-btn-primary"
                style={{ width: "2.4rem", height: "2.4rem", borderRadius: "50%", padding: 0, flexShrink: 0 }}
              >
                <Send className="w-3.5 h-3.5" />
              </button>
            </div>
            
            <div style={{ fontSize: "0.7rem", color: "var(--gemini-ink-faint)", textAlign: "center", marginTop: "0.5rem" }}>
              DEI Campus Pulse Local RAG system guidelines may contain variance. Double-check official prospectuses directly.
            </div>
          </div>

        </div>
      </main>

      {/* AUTH VERIFY PROFILES MODAL */}
      {showAuthModal && (
        <div className="bzp-modal-overlay">
          <div className="bzp-modal" style={{ background: "#0c0b18", border: "1px solid var(--gemini-border)", boxShadow: "var(--gemini-glow-shadow-lg)" }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", borderBottom: "1px solid var(--gemini-border)", paddingBottom: "0.75rem", marginBottom: "1rem" }}>
              <h3 style={{ fontSize: "1.1rem", margin: 0, fontWeight: 700 }} className="gemini-gradient-text">
                {authTab === "login" ? "Verify Advisor Profile" : "Create Profile"}
              </h3>
              <button 
                onClick={() => setShowAuthModal(false)} 
                style={{ background: "none", border: "none", fontSize: "1.2rem", cursor: "pointer", color: "var(--gemini-ink-soft)" }}
              >
                &times;
              </button>
            </div>

            <form onSubmit={handleAuthSubmit} className="space-y-4">
              {authTab === "register" && (
                <div>
                  <label className="bzp-label" style={{ color: "var(--gemini-ink-soft)" }}>Full Name</label>
                  <input 
                    type="text" 
                    value={fullName}
                    onChange={e => setFullName(e.target.value)}
                    required
                    placeholder="Dr. Radhasoami Prasad"
                    className="gemini-input"
                  />
                </div>
              )}

              <div>
                <label className="bzp-label" style={{ color: "var(--gemini-ink-soft)" }}>
                  {authTab === "login" ? "Roll Number / Staff ID" : "Choose Username / Roll No."}
                </label>
                <input 
                  type="text" 
                  value={username}
                  onChange={e => setUsername(e.target.value)}
                  required
                  placeholder="e.g. 101234 or F8801"
                  className="gemini-input"
                />
              </div>

              <div>
                <label className="bzp-label" style={{ color: "var(--gemini-ink-soft)" }}>Password</label>
                <input 
                  type="password" 
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                  required
                  placeholder="••••••••"
                  className="gemini-input"
                />
              </div>

              {authTab === "register" && (
                <>
                  <div>
                    <label className="bzp-label" style={{ color: "var(--gemini-ink-soft)" }}>Role Scope</label>
                    <select 
                      value={authRole}
                      onChange={e => setAuthRole(e.target.value)}
                      className="gemini-input"
                      style={{ background: "#0c0b18" }}
                    >
                      <option value="student">Student Profile</option>
                      <option value="faculty">Faculty Advisor</option>
                    </select>
                  </div>

                  <div>
                    <label className="bzp-label" style={{ color: "var(--gemini-ink-soft)" }}>
                      Enrolled Courses (separated by comma)
                    </label>
                    <input 
                      type="text" 
                      value={authCourses}
                      onChange={e => setAuthCourses(e.target.value)}
                      placeholder="CS101, EE102"
                      className="gemini-input"
                    />
                  </div>
                </>
              )}

              {authError && (
                <div className="gemini-pill gemini-pill-danger" style={{ width: "100%", borderRadius: "var(--gemini-radius)", padding: "0.5rem 0.75rem", display: "block", textTransform: "none", fontSize: "0.78rem" }}>
                  {authError}
                </div>
              )}

              <button type="submit" className="gemini-btn gemini-btn-primary" style={{ width: "100%", justifyContent: "center", padding: "0.75rem" }}>
                {authTab === "login" ? "Login & Validate" : "Submit Registration"}
              </button>
            </form>

            <div style={{ textAlign: "center", fontSize: "0.85rem", color: "var(--gemini-ink-soft)", borderTop: "1px solid var(--gemini-border)", paddingTop: "1rem", marginTop: "1.25rem" }}>
              {authTab === "login" ? (
                <span>
                  Newcomer student?{" "}
                  <button 
                    onClick={() => { setAuthError(""); setAuthTab("register"); }} 
                    style={{ background: "none", border: "none", color: "#a5b4fc", fontWeight: 600, cursor: "pointer", textDecoration: "underline" }}
                  >
                    Register Profile
                  </button>
                </span>
              ) : (
                <span>
                  Already verified?{" "}
                  <button 
                    onClick={() => { setAuthError(""); setAuthTab("login"); }} 
                    style={{ background: "none", border: "none", color: "#a5b4fc", fontWeight: 600, cursor: "pointer", textDecoration: "underline" }}
                  >
                    Sign In
                  </button>
                </span>
              )}
            </div>
          </div>
        </div>
      )}

    </div>
  );
}
