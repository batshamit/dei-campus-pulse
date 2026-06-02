"use client";

import React, { useState, useEffect, useRef } from "react";
import { 
  Send, BookOpen, AlertCircle, FileText, User as UserIcon, LogOut, 
  Upload, Terminal, Sparkles, ChevronRight, X, Layers, Trash2,
  Menu, Paperclip, ArrowLeft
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

export default function FacultyAdminDashboard() {
  // Authentication state
  const [user, setUser] = useState<UserProfile | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  
  // Login form fallback
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [authError, setAuthError] = useState("");

  // RAG Chat console state
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessionId, setSessionId] = useState("");
  const [persona, setPersona] = useState("newcomer");
  const [isStreaming, setIsStreaming] = useState(false);
  const [activeCitation, setActiveCitation] = useState<Citation | null>(null);

  // Ledger catalog and comparison state
  const [documents, setDocuments] = useState<DocumentLedgerItem[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<DocumentLedgerItem | null>(null);
  const [compareDocA, setCompareDocA] = useState<DocumentLedgerItem | null>(null);
  const [compareDocB, setCompareDocB] = useState<DocumentLedgerItem | null>(null);
  const [showUploadModal, setShowUploadModal] = useState(false);
  const [uploadFiles, setUploadFiles] = useState<File[]>([]);
  const [uploadCourseCode, setUploadCourseCode] = useState("");
  const [uploadStatus, setUploadStatus] = useState("");

  // Filtering states
  const [docSearchQuery, setDocSearchQuery] = useState("");
  const [selectedSourceType, setSelectedSourceType] = useState<string>("all");

  const chatEndRef = useRef<HTMLDivElement | null>(null);

  // Scroll to bottom of message logs
  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  // Load and authenticate
  useEffect(() => {
    setSessionId(Math.random().toString(36).substring(7));
    const savedToken = localStorage.getItem("dei_rag_token");
    if (savedToken) {
      setToken(savedToken);
      fetchProfile(savedToken);
    } else {
      setAuthLoading(false);
    }
  }, []);

  // Fetch profiles
  const fetchProfile = async (authToken: string) => {
    try {
      const res = await fetch(`${BACKEND_URL}/api/auth/me`, {
        headers: { Authorization: `Bearer ${authToken}` }
      });
      if (res.ok) {
        const data = await res.json();
        setUser(data);
        fetchDocuments(authToken);
      } else {
        handleLogout();
      }
    } catch (e) {
      handleLogout();
    } finally {
      setAuthLoading(false);
    }
  };

  // Logout
  const handleLogout = () => {
    setUser(null);
    setToken(null);
    localStorage.removeItem("dei_rag_token");
    setDocuments([]);
    setSelectedDoc(null);
    setCompareDocA(null);
    setCompareDocB(null);
    setUploadFiles([]);
  };

  // Fetch document lists
  const fetchDocuments = async (authToken: string) => {
    try {
      const res = await fetch(`${BACKEND_URL}/api/documents/ledger`, {
        headers: { Authorization: `Bearer ${authToken}` }
      });
      if (res.ok) {
        const data = await res.json();
        setDocuments(data);
      }
    } catch (e) {
      console.error("Failed to load documents ledger", e);
    }
  };

  // Handle Login Form Submit
  const handleLoginSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError("");
    setAuthLoading(true);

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
      
      if (data.user.role !== "faculty" && data.user.role !== "admin") {
        throw new Error("Access denied. Admin portal is strictly restricted to Faculty and Administrators.");
      }

      setToken(data.access_token);
      setUser(data.user);
      localStorage.setItem("dei_rag_token", data.access_token);
      fetchDocuments(data.access_token);
      setUsername("");
      setPassword("");
    } catch (err: any) {
      setAuthError(err.message || "Invalid Roll Number/Staff ID or password.");
    } finally {
      setAuthLoading(false);
    }
  };

  // Upload syllabus PDF (supporting multiple files)
  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (uploadFiles.length === 0 || !token) return;

    let successCount = 0;
    let failedFiles: string[] = [];

    for (let i = 0; i < uploadFiles.length; i++) {
      const file = uploadFiles[i];
      setUploadStatus(`Ingesting file ${i + 1} of ${uploadFiles.length}: ${file.name}...`);
      
      const formData = new FormData();
      formData.append("file", file);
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
        successCount++;
      } catch (err: any) {
        console.error(`Failed to upload ${file.name}`, err);
        failedFiles.push(`${file.name} (${err.message})`);
      }
    }

    if (failedFiles.length === 0) {
      setUploadStatus(`Successfully vectorized and uploaded all ${successCount} files to Qdrant!`);
      setTimeout(() => {
        setShowUploadModal(false);
        setUploadFiles([]);
        setUploadCourseCode("");
        setUploadStatus("");
        fetchDocuments(token);
      }, 1500);
    } else {
      setUploadStatus(
        `Uploaded ${successCount} files. Failed ${failedFiles.length}: ${failedFiles.join(", ")}`
      );
      fetchDocuments(token);
    }
  };

  // Delete document
  const handleDeleteDocument = async (docId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!token || !confirm("Are you sure you want to delete this document from the RAG indexes?")) return;

    try {
      const res = await fetch(`${BACKEND_URL}/api/documents/${docId}`, {
        method: "DELETE",
        headers: { Authorization: `Bearer ${token}` }
      });

      if (res.ok) {
        if (selectedDoc && selectedDoc.id === docId) {
          setSelectedDoc(null);
        }
        fetchDocuments(token);
      } else {
        const err = await res.json();
        alert(err.detail || "Failed to delete document.");
      }
    } catch (err) {
      console.error(err);
    }
  };

  // Run chat query
  const sendQuery = async (queryOverride?: string) => {
    const userText = queryOverride || query;
    if (!userText.trim() || isStreaming || !token) return;

    setQuery("");
    setIsStreaming(true);

    const userMessage: Message = { role: "user", text: userText, persona };
    const assistantMessage: Message = { role: "assistant", text: "", loading: true };

    setMessages(prev => [...prev, userMessage, assistantMessage]);

    try {
      const response = await fetch(`${BACKEND_URL}/api/chat/query`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          query: userText,
          session_id: sessionId,
          persona
        })
      });

      if (!response.ok) {
        throw new Error("RAG Gateway returned error.");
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
              }
            } catch (e) {
              // Ignore incomplete JSON chunks
            }
          }
        }
      }
    } catch (e: any) {
      console.error(e);
      setMessages(prev => {
        const updated = [...prev];
        const lastIdx = updated.length - 1;
        updated[lastIdx] = {
          role: "assistant",
          text: `Streaming interrupted: ${e.message || "check server."}`,
          loading: false
        };
        return updated;
      });
    } finally {
      setIsStreaming(false);
    }
  };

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

  // Render loading state
  if (authLoading) {
    return (
      <div className="gemini-app-layout" style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "100vh" }}>
        <div style={{ textAlign: "center", display: "flex", flexDirection: "column", gap: "1rem" }}>
          <span className="w-8 h-8 bg-purple-500 rounded-full animate-ping" style={{ margin: "0 auto" }} />
          <span style={{ fontSize: "0.85rem", color: "var(--gemini-ink-soft)" }}>Verifying credentials...</span>
        </div>
      </div>
    );
  }

  // Render Login Prompt if not logged in as Admin/Faculty
  if (!user || (user.role !== "faculty" && user.role !== "admin")) {
    return (
      <div className="gemini-app-layout" style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
        <div className="bzp-modal" style={{ background: "#0c0b18", border: "1px solid var(--gemini-border)", width: "400px", padding: "2rem", boxShadow: "var(--gemini-glow-shadow-lg)" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.75rem" }}>
            <ArrowLeft 
              className="w-5 h-5 text-gray-400 hover:text-white cursor-pointer" 
              onClick={() => window.location.href = "/"}
            />
            <span style={{ fontSize: "0.85rem", color: "var(--gemini-ink-soft)" }}>Back to student portal</span>
          </div>

          <h3 className="gemini-gradient-text" style={{ fontSize: "1.25rem", fontWeight: 800, marginBottom: "1.25rem" }}>
            Verify Faculty Credentials
          </h3>
          
          <form onSubmit={handleLoginSubmit} style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
            <div>
              <label className="bzp-label">Staff ID</label>
              <input 
                type="text" 
                value={username}
                onChange={e => setUsername(e.target.value)}
                required
                placeholder="e.g. F8801"
                className="gemini-input"
              />
            </div>

            <div>
              <label className="bzp-label">Password</label>
              <input 
                type="password" 
                value={password}
                onChange={e => setPassword(e.target.value)}
                required
                placeholder="••••••••"
                className="gemini-input"
              />
            </div>

            {authError && (
              <div className="gemini-pill gemini-pill-danger" style={{ width: "100%", borderRadius: "var(--gemini-radius)", padding: "0.5rem 0.75rem", display: "block", textTransform: "none", fontSize: "0.75rem" }}>
                {authError}
              </div>
            )}

            <button type="submit" className="gemini-btn gemini-btn-primary" style={{ width: "100%", justifyContent: "center", padding: "0.75rem", marginTop: "0.5rem" }}>
              Validate Staff Profile
            </button>
          </form>
        </div>
      </div>
    );
  }

  // Render the full Tri-Column HUD Workspace
  return (
    <div className="gemini-app-layout" style={{ flexDirection: "column" }}>
      
      {/* Immersive Main Chat matrices (Gemini/Claude style) */}
      <main className="gemini-main">
        
        {/* Immersive top header console */}
        <header className="gemini-matrix-header" style={{ padding: "0 1.25rem" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
            <button 
              onClick={() => window.location.href = "/"}
              className="gemini-btn gemini-btn-ghost"
              style={{ padding: "0.35rem 0.75rem", fontSize: "0.75rem", borderRadius: "8px", display: "flex", gap: "0.35rem" }}
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Student App</span>
            </button>
            <span style={{ fontSize: "0.95rem", fontWeight: 700, color: "#f3f4f6", letterSpacing: "-0.01em" }}>
              DEI Campus Pulse &bull; <span style={{ color: "var(--gemini-violet)", fontSize: "0.78rem", fontWeight: 800 }}>FACULTY MATRIX</span>
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
            <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", fontSize: "0.74rem" }}>
              <span style={{ fontWeight: 600, color: "#f3f4f6" }}>{user.full_name}</span>
              <span style={{ color: "var(--gemini-violet)", fontWeight: 700, fontSize: "0.64rem", textTransform: "uppercase" }}>{user.role}</span>
            </div>
            
            <button 
              onClick={() => setShowUploadModal(true)}
              className="gemini-btn gemini-btn-primary"
              style={{ padding: "0.38rem 0.85rem", fontSize: "0.75rem", borderRadius: "8px" }}
            >
              <Upload className="w-3.5 h-3.5" />
              <span>Ingest PDF</span>
            </button>
            
            <button 
              onClick={handleLogout}
              style={{ background: "none", border: "none", color: "#f87171", cursor: "pointer", fontSize: "0.74rem", fontWeight: 600 }}
              title="Logout Profile"
            >
              Sign Out
            </button>
          </div>
        </header>

        {/* Dynamic Tri-Column HUD Workspace */}
        <div className="gemini-hud-workspace" style={{ height: "calc(100vh - 56px)" }}>
          
          {/* COLUMN 1: Ledger Index (Left column) */}
          <div className="hud-col ledger-col">
            <div className="hud-panel">
              <div className="hud-panel-header">
                <div className="hud-panel-title">
                  <BookOpen className="w-4 h-4 text-purple-400" />
                  <span>Vector Catalog Ledger</span>
                </div>
              </div>
              
              <div className="hud-panel-content">
                {/* Search document box */}
                <input 
                  type="text"
                  placeholder="Search files..."
                  value={docSearchQuery}
                  onChange={e => setDocSearchQuery(e.target.value)}
                  className="gemini-input"
                  style={{ fontSize: "0.8rem", padding: "0.45rem 0.75rem", borderRadius: "8px" }}
                />

                {/* Filter tabs */}
                <div style={{ display: "flex", flexWrap: "wrap", gap: "0.3rem" }}>
                  {[
                    { key: "all", label: "All" },
                    { key: "academic_rules", label: "Rules" },
                    { key: "course_materials", label: "Syllabus" },
                    { key: "web_cache", label: "Web" },
                    { key: "social_notifications", label: "Social" }
                  ].map(tab => (
                    <button
                      key={tab.key}
                      onClick={() => setSelectedSourceType(tab.key)}
                      style={{
                        background: selectedSourceType === tab.key ? "rgba(139, 92, 246, 0.15)" : "rgba(255,255,255,0.02)",
                        border: "1px solid " + (selectedSourceType === tab.key ? "rgba(139, 92, 246, 0.4)" : "var(--gemini-border)"),
                        color: selectedSourceType === tab.key ? "#c084fc" : "var(--gemini-ink-soft)",
                        fontSize: "0.68rem",
                        padding: "0.2rem 0.5rem",
                        borderRadius: "99px",
                        cursor: "pointer"
                      }}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>

                {/* Documents list */}
                <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem", overflowY: "auto", flex: 1 }}>
                  {documents
                    .filter(doc => {
                      const matchesSearch = doc.filename.toLowerCase().includes(docSearchQuery.toLowerCase());
                      const matchesType = selectedSourceType === "all" || doc.source_type.toLowerCase() === selectedSourceType.toLowerCase();
                      return matchesSearch && matchesType;
                    })
                    .map(doc => {
                      const isSelected = selectedDoc?.id === doc.id;
                      const isCompareA = compareDocA?.id === doc.id;
                      const isCompareB = compareDocB?.id === doc.id;
                      return (
                        <div
                          key={doc.id}
                          onClick={() => setSelectedDoc(doc)}
                          className={`hud-card ${isSelected ? "active" : ""}`}
                          style={{
                            border: isCompareA ? "1px solid #8b5cf6" : isCompareB ? "1px solid #ec4899" : undefined
                          }}
                        >
                          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: "0.5rem" }}>
                            <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", flex: 1, minWidth: 0 }}>
                              <FileText className="w-4 h-4 text-purple-400 shrink-0" />
                              <span style={{ fontSize: "0.82rem", fontWeight: 600, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", color: "#f3f4f6" }} title={doc.filename}>
                                {doc.filename}
                              </span>
                            </div>
                            
                            <button
                              onClick={(e) => handleDeleteDocument(doc.id, e)}
                              style={{ background: "none", border: "none", color: "#f87171", cursor: "pointer", display: "flex", padding: "0.25rem", borderRadius: "4px" }}
                              className="hover:bg-red-500/10"
                              title="Delete document"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                          
                          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: "0.68rem", marginTop: "0.2rem" }}>
                            <span className={`gemini-pill ${getProvenanceBadgeClass(doc.source_type)}`} style={{ fontSize: "0.58rem" }}>
                              {getSourceTypeName(doc.source_type)}
                            </span>
                            <span style={{ color: "var(--gemini-ink-soft)" }}>
                              {doc.course_code ? doc.course_code : "General Rules"}
                            </span>
                          </div>

                          {(isCompareA || isCompareB) && (
                            <div style={{ display: "flex", gap: "0.3rem", marginTop: "0.25rem" }}>
                              {isCompareA && <span className="gemini-pill" style={{ background: "rgba(139, 92, 246, 0.15)", color: "#c084fc", border: "1px solid rgba(139, 92, 246, 0.3)", fontSize: "0.58rem" }}>Syllabus A</span>}
                              {isCompareB && <span className="gemini-pill" style={{ background: "rgba(236, 72, 153, 0.15)", color: "#f472b6", border: "1px solid rgba(236, 72, 153, 0.3)", fontSize: "0.58rem" }}>Syllabus B</span>}
                            </div>
                          )}
                        </div>
                      );
                    })}

                  {documents.length === 0 && (
                    <div style={{ textAlign: "center", color: "var(--gemini-ink-soft)", fontSize: "0.8rem", padding: "1.5rem 0" }}>
                      No cataloged files indexed.
                    </div>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* COLUMN 2: Conversational Matrix (Center column) */}
          <div className="hud-col chat-col" style={{ flex: 1 }}>
            <div className="hud-panel" style={{ position: "relative" }}>
              <div className="hud-panel-header">
                <div className="hud-panel-title">
                  <Sparkles className="w-4 h-4 text-purple-400" />
                  <span>Real-Time AI Oracle</span>
                </div>
                {isStreaming && (
                  <div style={{ display: "flex", alignItems: "center", gap: "0.3rem", fontSize: "0.68rem", color: "#10b981" }}>
                    <span className="gemini-live-dot" />
                    <span>Streaming</span>
                  </div>
                )}
              </div>

              {/* Chat messages viewport */}
              <div className="gemini-chat-container" style={{ flex: 1, padding: "1.25rem", minHeight: 0 }}>
                <div className="gemini-chat-viewport" style={{ maxWidth: "100%", width: "100%", height: "100%" }}>
                  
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
                      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", textAlign: "center", margin: "2rem auto 1rem auto", maxWidth: "100%", gap: "0.75rem", position: "relative", zIndex: 10 }}>
                        <div className="bg-gradient-to-tr from-indigo-500 via-purple-500 to-pink-500 p-2.5 rounded-2xl" style={{ display: "inline-flex", boxShadow: "var(--gemini-glow-shadow)" }}>
                          <Sparkles className="w-5 h-5 text-white" />
                        </div>
                        <h2 className="gemini-gradient-text" style={{ fontSize: "1.6rem", fontWeight: 800, letterSpacing: "-0.03em", margin: 0 }}>
                          RAG Oracle Matrix
                        </h2>
                        <p style={{ fontSize: "0.85rem", color: "var(--gemini-ink-soft)", lineHeight: 1.5, margin: 0, maxWidth: "450px" }}>
                          Access localized RAG Intelligence. Select files to analyze from the catalog, compare multiple syllabi, or run reasoning queries.
                        </p>
                      </div>

                      {/* 4 Cognitive Prompt Channel Nodes */}
                      <div className="gemini-suggestion-grid" style={{ position: "relative", zIndex: 10, marginBottom: "1rem", gap: "0.6rem" }}>
                        <div 
                          onClick={() => sendQuery("What are the key initiatives under DEI's Vision 2031?")}
                          className="gemini-suggestion-box"
                          style={{ padding: "0.85rem", borderRadius: "12px" }}
                        >
                          <div className="gemini-suggestion-node-icon" style={{ background: "rgba(236, 72, 153, 0.12)", color: "#ec4899", border: "1px solid rgba(236, 72, 153, 0.25)", width: "1.8rem", height: "1.8rem" }}>
                            <Sparkles className="w-3.5 h-3.5" />
                          </div>
                          <div className="gemini-suggestion-node-content">
                            <h4 style={{ fontSize: "0.78rem", fontWeight: 700, color: "#f3f4f6", margin: 0 }}>Vision 2031 Goals</h4>
                            <p style={{ fontSize: "0.65rem", color: "var(--gemini-ink-soft)", lineHeight: 1.3, margin: 0 }}>
                              Strategic environmental and green initiatives under Vision 2031.
                            </p>
                          </div>
                        </div>
                        
                        <div 
                          onClick={() => sendQuery("Which branches of engineering (B.Tech) can one pursue at Dayalbagh Educational Institute?")}
                          className="gemini-suggestion-box"
                          style={{ padding: "0.85rem", borderRadius: "12px" }}
                        >
                          <div className="gemini-suggestion-node-icon" style={{ background: "rgba(139, 92, 246, 0.12)", color: "#8b5cf6", border: "1px solid rgba(139, 92, 246, 0.25)", width: "1.8rem", height: "1.8rem" }}>
                            <BookOpen className="w-3.5 h-3.5" />
                          </div>
                          <div className="gemini-suggestion-node-content">
                            <h4 style={{ fontSize: "0.78rem", fontWeight: 700, color: "#f3f4f6", margin: 0 }}>B.Tech Specializations</h4>
                            <p style={{ fontSize: "0.65rem", color: "var(--gemini-ink-soft)", lineHeight: 1.3, margin: 0 }}>
                              Active B.Tech engineering branches, admission pathways, and credits.
                            </p>
                          </div>
                        </div>

                        <div 
                          onClick={() => sendQuery("Is hostel accommodation available for students?")}
                          className="gemini-suggestion-box"
                          style={{ padding: "0.85rem", borderRadius: "12px" }}
                        >
                          <div className="gemini-suggestion-node-icon" style={{ background: "rgba(16, 185, 129, 0.12)", color: "#10b981", border: "1px solid rgba(16, 185, 129, 0.25)", width: "1.8rem", height: "1.8rem" }}>
                            <Layers className="w-3.5 h-3.5" />
                          </div>
                          <div className="gemini-suggestion-node-content">
                            <h4 style={{ fontSize: "0.78rem", fontWeight: 700, color: "#f3f4f6", margin: 0 }}>Hostel Boarding Rules</h4>
                            <p style={{ fontSize: "0.65rem", color: "var(--gemini-ink-soft)", lineHeight: 1.3, margin: 0 }}>
                              Logistics, availability, rules, and accommodation parameters.
                            </p>
                          </div>
                        </div>

                        <div 
                          onClick={() => sendQuery("What is the admission process, timeline, including application deadlines and entrance test dates?")}
                          className="gemini-suggestion-box"
                          style={{ padding: "0.85rem", borderRadius: "12px" }}
                        >
                          <div className="gemini-suggestion-node-icon" style={{ background: "rgba(79, 70, 229, 0.12)", color: "#4f46e5", border: "1px solid rgba(79, 70, 229, 0.25)", width: "1.8rem", height: "1.8rem" }}>
                            <Terminal className="w-3.5 h-3.5" />
                          </div>
                          <div className="gemini-suggestion-node-content">
                            <h4 style={{ fontSize: "0.78rem", fontWeight: 700, color: "#f3f4f6", margin: 0 }}>Admissions Pipeline</h4>
                            <p style={{ fontSize: "0.65rem", color: "var(--gemini-ink-soft)", lineHeight: 1.3, margin: 0 }}>
                              Entrance examination dates, cutoffs, eligibility, and steps.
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
                        gap: "0.65rem",
                        justifyContent: msg.role === "user" ? "flex-end" : "flex-start",
                        alignItems: "flex-start"
                      }}
                    >
                      {msg.role === "assistant" && (
                        <div style={{ width: "1.75rem", height: "1.75rem", borderRadius: "50%", background: "linear-gradient(135deg, var(--gemini-indigo) 0%, var(--gemini-fuchsia) 100%)", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, boxShadow: "0 0 8px rgba(139, 92, 246, 0.3)" }}>
                          <Sparkles className="w-3.5 h-3.5 text-white" />
                        </div>
                      )}

                      <div style={{ maxWidth: "85%", display: "flex", flexDirection: "column", gap: "0.3rem" }}>
                        <div 
                          className={msg.role === "user" ? "gemini-chat-bubble-user" : "gemini-chat-bubble-assistant"}
                          style={{
                            padding: "0.75rem 0.95rem",
                            fontSize: "0.88rem",
                            lineHeight: 1.5,
                            color: "#f3f4f6",
                            boxShadow: msg.role === "assistant" ? "0 4px 15px rgba(0,0,0,0.12)" : "none"
                          }}
                        >
                          <div className="font-medium" style={{ width: "100%" }}>
                            {renderFormattedResponse(msg.text)}
                          </div>
                        </div>

                      </div>

                      {msg.role === "user" && (
                        <div style={{ width: "1.75rem", height: "1.75rem", borderRadius: "50%", background: "rgba(255, 255, 255, 0.05)", border: "1px solid var(--gemini-border)", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
                          <UserIcon className="w-3.5 h-3.5 text-gray-300" />
                        </div>
                      )}
                    </div>
                  ))}
                  <div ref={chatEndRef} />
                </div>
              </div>

              {/* Floating Input area inside column 2 */}
              <div style={{ padding: "0.85rem 1.1rem", borderTop: "1px solid var(--gemini-border)", background: "rgba(8, 7, 18, 0.2)", flexShrink: 0 }}>
                {activeCitation && (
                  <div style={{ padding: "0.45rem 0.85rem", background: "rgba(18, 16, 32, 0.5)", border: "1px solid var(--gemini-border)", borderRadius: "8px", display: "flex", alignItems: "center", justifyContent: "space-between", fontSize: "0.72rem", marginBottom: "0.5rem" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.4rem", color: "var(--gemini-ink-soft)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                      <span style={{ fontWeight: 600, color: "#a5b4fc" }}>[{activeCitation.index}]:</span>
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
                <div className="gemini-floating-personas" style={{ marginBottom: "0.45rem" }}>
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
                      style={{ fontSize: "0.68rem", padding: "0.15rem 0.6rem" }}
                    >
                      {item.label}
                    </div>
                  ))}
                </div>

                {/* Capsule input pill */}
                <div className="gemini-input-pill" style={{ borderRadius: "18px", padding: "0.2rem 0.4rem 0.2rem 0.9rem" }}>
                  <div style={{ display: "flex", color: "var(--gemini-ink-faint)", padding: "0.25rem" }}>
                    <Terminal className="w-4 h-4 text-gray-600" />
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
                    placeholder="Ask Llama 3.3 regarding catalog details, comparison queries, or course coordination..."
                    disabled={isStreaming}
                    className="gemini-input-textarea"
                    rows={1}
                    style={{ height: "34px", padding: "0.35rem 0", fontSize: "0.88rem" }}
                  />

                  <button 
                    onClick={() => sendQuery()}
                    disabled={!query.trim() || isStreaming}
                    className="gemini-btn gemini-btn-primary"
                    style={{ width: "2.1rem", height: "2.1rem", borderRadius: "50%", padding: 0, flexShrink: 0 }}
                  >
                    <Send className="w-3 h-3" />
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* COLUMN 3: Workspace Matrix (Right column) */}
          <div className="hud-col workspace-col">
            <div className="hud-panel">
              <div className="hud-panel-header">
                <div className="hud-panel-title">
                  <Layers className="w-4 h-4 text-purple-400" />
                  <span>Workspace Matrix</span>
                </div>
                {(compareDocA || compareDocB) && (
                  <button
                    onClick={() => {
                      setCompareDocA(null);
                      setCompareDocB(null);
                    }}
                    style={{ background: "rgba(239, 68, 68, 0.1)", border: "1px solid rgba(239, 68, 68, 0.2)", borderRadius: "4px", color: "#f87171", fontSize: "0.64rem", padding: "0.15rem 0.4rem", cursor: "pointer" }}
                  >
                    Clear Compare
                  </button>
                )}
              </div>

              <div className="hud-panel-content">
                {/* 1. Comparison Board Widget */}
                <div style={{ background: "rgba(255,255,255,0.01)", border: "1px solid var(--gemini-border)", borderRadius: "10px", padding: "0.75rem", display: "flex", flexDirection: "column", gap: "0.6rem" }}>
                  <h4 style={{ fontSize: "0.74rem", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.04em", color: "var(--gemini-ink-soft)", margin: 0 }}>
                    Syllabus Comparison Engine
                  </h4>
                  
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.5rem" }}>
                    {/* Slot A */}
                    <div style={{ background: compareDocA ? "rgba(139, 92, 246, 0.05)" : "rgba(255,255,255,0.01)", border: "1px dashed " + (compareDocA ? "rgba(139, 92, 246, 0.3)" : "var(--gemini-border)"), borderRadius: "8px", padding: "0.5rem", display: "flex", flexDirection: "column", gap: "0.25rem", minHeight: "55px", justifyContent: "center" }}>
                      <span style={{ fontSize: "0.6rem", color: "#c084fc", fontWeight: 700, textTransform: "uppercase" }}>Syllabus A</span>
                      {compareDocA ? (
                        <span style={{ fontSize: "0.7rem", fontWeight: 600, color: "#f3f4f6", overflow: "hidden", textOverflow: "ellipsis", display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical" }} title={compareDocA.filename}>
                          {compareDocA.filename}
                        </span>
                      ) : (
                        <span style={{ fontSize: "0.65rem", color: "var(--gemini-ink-faint)", fontStyle: "italic" }}>Not set</span>
                      )}
                    </div>

                    {/* Slot B */}
                    <div style={{ background: compareDocB ? "rgba(236, 72, 153, 0.05)" : "rgba(255,255,255,0.01)", border: "1px dashed " + (compareDocB ? "rgba(236, 72, 153, 0.3)" : "var(--gemini-border)"), borderRadius: "8px", padding: "0.5rem", display: "flex", flexDirection: "column", gap: "0.25rem", minHeight: "55px", justifyContent: "center" }}>
                      <span style={{ fontSize: "0.6rem", color: "#f472b6", fontWeight: 700, textTransform: "uppercase" }}>Syllabus B</span>
                      {compareDocB ? (
                        <span style={{ fontSize: "0.7rem", fontWeight: 600, color: "#f3f4f6", overflow: "hidden", textOverflow: "ellipsis", display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical" }} title={compareDocB.filename}>
                          {compareDocB.filename}
                        </span>
                      ) : (
                        <span style={{ fontSize: "0.65rem", color: "var(--gemini-ink-faint)", fontStyle: "italic" }}>Not set</span>
                      )}
                    </div>
                  </div>

                  {compareDocA && compareDocB ? (
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.4rem", marginTop: "0.2rem" }}>
                      <button
                        onClick={() => {
                          const queryText = `Compare course specifications and curriculum parameters of syllabus A: "${compareDocA.filename}" and syllabus B: "${compareDocB.filename}". Identify any credit discrepancies, course coordination gaps, and content overlap.`;
                          sendQuery(queryText);
                        }}
                        className="gemini-btn gemini-btn-primary animate-pulse"
                        style={{ width: "100%", padding: "0.45rem", fontSize: "0.74rem", borderRadius: "8px" }}
                      >
                        Run Deep AI Comparison
                      </button>
                    </div>
                  ) : (
                    <div style={{ fontSize: "0.64rem", color: "var(--gemini-ink-faint)", textAlign: "center" }}>
                      Select a file from the catalog to assign it to compare slots.
                    </div>
                  )}
                </div>

                {/* 2. active Doc Hologram Peek / Static checks */}
                {selectedDoc ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem", flex: 1 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <h4 style={{ fontSize: "0.74rem", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.04em", color: "var(--gemini-ink-soft)", margin: 0 }}>
                        Holographic Peek View
                      </h4>
                      <button 
                        onClick={() => setSelectedDoc(null)}
                        style={{ background: "none", border: "none", color: "#f87171", cursor: "pointer", fontSize: "0.7rem", fontWeight: 600 }}
                      >
                        Close
                      </button>
                    </div>

                    {/* Metadata hologram terminal console */}
                    <div className="hologram-console">
                      <div>SYS.FILE_ID: {selectedDoc.id.substring(0, 18)}...</div>
                      <div>SYS.FILE_NAME: {selectedDoc.filename}</div>
                      <div>SYS.SOURCE_TYPE: {selectedDoc.source_type.toUpperCase()}</div>
                      <div>SYS.COURSE_LINK: {selectedDoc.course_code || "NONE (PUBLIC_RULES)"}</div>
                      <div>SYS.SIZE_BYTES: {selectedDoc.size_bytes.toLocaleString()} BYTES (~{(selectedDoc.size_bytes / 1024).toFixed(1)} KB)</div>
                      <div>SYS.CHUNK_COUNT: {selectedDoc.chunk_count} VECTORS</div>
                      <div>SYS.UPLOAD_TIME: {new Date(selectedDoc.uploaded_at).toLocaleString()}</div>
                      <div>SYS.STATUS: {selectedDoc.status.toUpperCase()}</div>
                    </div>

                    {/* Mismatch Warning Card if file is syllabus & matches conflict check */}
                    {hasConflictWarning(selectedDoc.filename) && (
                      <div className="gemini-pill gemini-pill-danger" style={{ display: "flex", flexDirection: "column", gap: "0.3rem", borderRadius: "10px", padding: "0.65rem 0.85rem", textTransform: "none", fontSize: "0.74rem", width: "100%", background: "rgba(239, 68, 68, 0.08)", border: "1px solid rgba(239, 68, 68, 0.25)" }}>
                        <div style={{ display: "flex", alignItems: "center", gap: "0.35rem", fontWeight: 700 }}>
                          <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                          <span>WARNING: Discrepancy Detected</span>
                        </div>
                        <span style={{ fontSize: "0.65rem", opacity: 0.9, lineHeight: 1.3 }}>
                          Credit allocations for {selectedDoc.course_code || "this course"} might conflict between general university announcements and this curriculum blueprint. Run comparison to check.
                        </span>
                      </div>
                    )}

                    {/* Assignment controls */}
                    <div style={{ display: "flex", gap: "0.5rem" }}>
                      <button
                        onClick={() => setCompareDocA(selectedDoc)}
                        className="gemini-btn gemini-btn-ghost"
                        style={{ flex: 1, padding: "0.45rem", fontSize: "0.72rem", borderRadius: "8px" }}
                      >
                        Set Syllabus A
                      </button>
                      <button
                        onClick={() => setCompareDocB(selectedDoc)}
                        className="gemini-btn gemini-btn-ghost"
                        style={{ flex: 1, padding: "0.45rem", fontSize: "0.72rem", borderRadius: "8px" }}
                      >
                        Set Syllabus B
                      </button>
                    </div>

                    <button
                      onClick={() => {
                        const queryStr = `Synthesize a comprehensive summary of syllabus rules, credit weight distributions, evaluation splits, and requirements for document: "${selectedDoc.filename}"`;
                        sendQuery(queryStr);
                      }}
                      className="gemini-btn gemini-btn-primary"
                      style={{ width: "100%", padding: "0.5rem", fontSize: "0.74rem", borderRadius: "8px", marginTop: "auto" }}
                    >
                      Summarize
                    </button>
                  </div>
                ) : (
                  <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", textAlign: "center", padding: "2rem 1rem", border: "1px dashed var(--gemini-border)", borderRadius: "12px", background: "rgba(255,255,255,0.005)", minHeight: "150px" }}>
                    <Layers className="w-8 h-8 text-purple-400/30 mb-2 animate-pulse" />
                    <span style={{ fontSize: "0.78rem", fontWeight: 600, color: "var(--gemini-ink)" }}>STANDBY TELEMETRY ACTIVE</span>
                    <span style={{ fontSize: "0.65rem", color: "var(--gemini-ink-soft)", maxWidth: "200px", marginTop: "0.25rem", lineHeight: 1.4 }}>
                      Select any catalog document card to decode vectors and load details onto this dashboard.
                    </span>
                  </div>
                )}
              </div>
            </div>
          </div>

        </div>
      </main>

      {/* UPLOAD DOCUMENT DIALOG */}
      {showUploadModal && (
        <div className="bzp-modal-overlay">
          <div className="bzp-modal" style={{ background: "#0c0b18", border: "1px solid var(--gemini-border)", boxShadow: "var(--gemini-glow-shadow-lg)" }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", borderBottom: "1px solid var(--gemini-border)", paddingBottom: "0.75rem", marginBottom: "1rem" }}>
              <h3 style={{ fontSize: "1.1rem", margin: 0, fontWeight: 700 }} className="gemini-gradient-text">
                Ingest Syllabus PDF
              </h3>
              <button 
                onClick={() => setShowUploadModal(false)} 
                style={{ background: "none", border: "none", fontSize: "1.2rem", cursor: "pointer", color: "var(--gemini-ink-soft)" }}
              >
                &times;
              </button>
            </div>

            <form onSubmit={handleUploadSubmit} className="space-y-4">
              <div>
                <label className="bzp-label" style={{ color: "var(--gemini-ink-soft)" }}>PDF File</label>
                <input 
                  type="file" 
                  accept=".pdf"
                  onChange={e => setUploadFiles(e.target.files ? Array.from(e.target.files) : [])}
                  multiple
                  required
                  className="gemini-input"
                  style={{ fontSize: "0.8rem", padding: "0.5rem" }}
                />
              </div>

              <div>
                <label className="bzp-label" style={{ color: "var(--gemini-ink-soft)" }}>Course Code Link</label>
                <input 
                  type="text" 
                  value={uploadCourseCode}
                  onChange={e => setUploadCourseCode(e.target.value)}
                  placeholder="e.g. CS101 (or blank for rules)"
                  className="gemini-input"
                />
              </div>

              {uploadStatus && (
                <div className="gemini-pill gemini-pill-syllabus" style={{ width: "100%", borderRadius: "var(--gemini-radius)", padding: "0.5rem 0.75rem", display: "block", textTransform: "none", fontSize: "0.78rem" }}>
                  {uploadStatus}
                </div>
              )}

              <button type="submit" className="gemini-btn gemini-btn-primary" style={{ width: "100%", justifyContent: "center", padding: "0.75rem" }}>
                Start PDF Ingestor Pipeline
              </button>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}
