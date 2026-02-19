import React, { useEffect, useMemo, useRef, useState } from "react";
import axios from "axios";
import { ViewToggle } from "./components/ViewToggle";
import { PDFPreview } from "./components/PDFPreview";

type Run = {
  id: number;
  text: string;
  bold?: boolean;
  italic?: boolean;
  size?: number | null;
};

type Paragraph = {
  id: number;
  text: string;
  is_heading?: boolean;
  heading_confidence?: "high" | "medium" | "low" | null;
  heading_source?: string | null;
  heading_override?: boolean | null;
  heading_level?: number;
  runs: Run[];
};

type DocxState = {
  source: "docx";
  paragraphs: Paragraph[];
  docling_markdown?: string | null;
  docling?: unknown;
  docling_headings?: string[];
};

type PdfState = {
  source: "pdf";
  markdown: string;
  docling: unknown;
};

type DocumentState = DocxState | PdfState;

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

type Proposal = {
  section_name: string;
  scope: "full" | "last_sentence" | "selection" | "multi_selection";
  instruction: string;
  paragraph_ids: number[];
  old_text: string;
  new_text: string;
  match_source?: "heading" | "docling" | "selection" | "multi_selection";
  confidence?: "high" | "medium" | "low";
  paragraph_id?: number;
  sentence_index?: number;
  selections?: Array<{
    paragraph_id: number;
    selection_start: number;
    selection_end: number;
    old_text: string;
    new_text: string;
  }>;
};

type TextSelection = {
  segments: Array<{
    text: string;
    paragraphId: number;
    startOffset: number;
    endOffset: number;
  }>;
  fullText: string;
};

export default function App() {
  const [doc, setDoc] = useState<DocumentState | null>(null);
  const [docId, setDocId] = useState<string | null>(null);
  const [history, setHistory] = useState<DocumentState[]>([]);
  const [future, setFuture] = useState<DocumentState[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [chatInput, setChatInput] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [proposal, setProposal] = useState<Proposal | null>(null);
  const [selectedParagraphId, setSelectedParagraphId] = useState<number | null>(null);
  const [llmStatus, setLlmStatus] = useState<{
    configured: boolean;
    model?: string | null;
  } | null>(null);

  // Text selection state
  const [selectionContext, setSelectionContext] = useState<TextSelection | null>(null);
  const [showSelectionToolbar, setShowSelectionToolbar] = useState(false);
  const [toolbarPosition, setToolbarPosition] = useState({ x: 0, y: 0 });
  const [isContextExpanded, setIsContextExpanded] = useState(false);
  const previewRef = useRef<HTMLDivElement>(null);
  const chatInputRef = useRef<HTMLInputElement>(null);
  const chatHistoryRef = useRef<HTMLDivElement>(null);

  // Dual-view system state
  const [currentView, setCurrentView] = useState<'edit' | 'preview'>('edit');
  const [isGeneratingPreview, setIsGeneratingPreview] = useState(false);
  const [hasPreview, setHasPreview] = useState(false);

  const paragraphCount = useMemo(() => {
    if (!doc || doc.source !== "docx") return 0;
    return doc.paragraphs.length;
  }, [doc]);

  const headings = useMemo(() => {
    if (!doc || doc.source !== "docx") return [];
    return doc.paragraphs.filter((p) => p.is_heading && p.text.trim()).map((p) => p.text.trim());
  }, [doc]);

  const headingsAmbiguous = useMemo(() => {
    if (!doc || doc.source !== "docx") return false;
    return doc.paragraphs.some(
      (p) => p.is_heading && p.heading_confidence && p.heading_confidence !== "high"
    );
  }, [doc]);

  const highlightedParagraphs = useMemo(() => {
    if (!proposal || !doc || doc.source !== "docx") return new Set<number>();
    return new Set(proposal.paragraph_ids);
  }, [proposal, doc]);

  const findNearestHeading = (paragraphId: number) => {
    if (!doc || doc.source !== "docx") return "";
    for (let i = paragraphId; i >= 0; i -= 1) {
      const para = doc.paragraphs[i];
      if (para?.is_heading && para.text.trim()) return para.text.trim();
    }
    return "";
  };

  // Text selection handlers
  const handleTextSelection = () => {
    const selection = window.getSelection();
    if (!selection || selection.isCollapsed || !doc || doc.source !== "docx") {
      setShowSelectionToolbar(false);
      return;
    }

    const selectedText = selection.toString().trim();
    if (!selectedText) {
      setShowSelectionToolbar(false);
      return;
    }

    // Get all paragraphs in the preview
    const preview = previewRef.current;
    if (!preview) {
      setShowSelectionToolbar(false);
      return;
    }

    // Get all paragraph elements
    const paragraphElements = preview.querySelectorAll('p[data-paragraph-id]');
    
    // Find which paragraphs are included in the selection
    const segments: Array<{text: string; paragraphId: number; startOffset: number; endOffset: number}> = [];
    
    // Get the selected range
    const range = selection.getRangeAt(0);
    const selectionRange = range.cloneRange();
    
    paragraphElements.forEach((paraElem: Element) => {
      const paraId = parseInt(paraElem.getAttribute("data-paragraph-id") || "-1");
      if (paraId === -1) return;
      
      // Check if this paragraph intersects with the selection
      const paraRange = document.createRange();
      paraRange.selectNodeContents(paraElem);
      
      // Check if paragraph overlaps with selection
      try {
        // Try to extract text from this paragraph that's within the selection
        const paraRect = paraElem.getBoundingClientRect();
        const selectionRect = range.getBoundingClientRect();
        
        // Simple check: if paragraph overlaps with selection vertically
        const verticalOverlap = !(paraRect.bottom < selectionRect.top || paraRect.top > selectionRect.bottom);
        
        if (verticalOverlap) {
          // Get the full paragraph text
          const fullParaText = paraElem.textContent || "";
          
          // For multi-paragraph selection, we need to find which part is selected
          // This is a simplified approach - we check if any of the selected text
          // appears in this paragraph
          const selectedInPara = selectedText.split('\n').find(line => 
            fullParaText.includes(line.trim())
          );
          
          if (selectedInPara || selection.containsNode(paraElem, true)) {
            // Determine the actual selected text from this paragraph
            let paraSelectedText = "";
            
            if (selection.containsNode(paraElem, true)) {
              // Entire paragraph or part of it is selected
              // Try to get the exact text by creating a range
              const tempRange = document.createRange();
              
              if (paraElem === range.startContainer || paraElem.contains(range.startContainer)) {
                // Selection starts in this paragraph
                tempRange.setStart(range.startContainer, range.startOffset);
                if (paraElem === range.endContainer || paraElem.contains(range.endContainer)) {
                  // Selection also ends in this paragraph
                  tempRange.setEnd(range.endContainer, range.endOffset);
                } else {
                  // Selection continues beyond this paragraph
                  tempRange.setEndAfter(paraElem.lastChild || paraElem);
                }
                paraSelectedText = tempRange.toString();
              } else if (paraElem === range.endContainer || paraElem.contains(range.endContainer)) {
                // Selection ends in this paragraph (started in earlier one)
                tempRange.setStartBefore(paraElem.firstChild || paraElem);
                tempRange.setEnd(range.endContainer, range.endOffset);
                paraSelectedText = tempRange.toString();
              } else if (range.compareBoundaryPoints(Range.START_TO_START, paraRange) < 0 &&
                        range.compareBoundaryPoints(Range.END_TO_END, paraRange) > 0) {
                // This paragraph is fully contained in the selection
                paraSelectedText = fullParaText;
              }
            }
            
            // Clean up the selected text
            paraSelectedText = paraSelectedText.trim();
            
            if (paraSelectedText) {
              // Find the offset in the paragraph
              const startOffset = fullParaText.indexOf(paraSelectedText);
              const endOffset = startOffset + paraSelectedText.length;
              
              segments.push({
                text: paraSelectedText,
                paragraphId: paraId,
                startOffset: startOffset >= 0 ? startOffset : 0,
                endOffset: endOffset
              });
            }
          }
        }
      } catch (e) {
        console.error("Error processing paragraph:", e);
      }
    });

    if (segments.length === 0) {
      setShowSelectionToolbar(false);
      return;
    }

    // Sort segments by paragraph ID to maintain order
    segments.sort((a, b) => a.paragraphId - b.paragraphId);

    // Calculate position for toolbar based on the first segment
    const firstParaElem = preview.querySelector(`p[data-paragraph-id="${segments[0].paragraphId}"]`);
    if (firstParaElem) {
      const rect = firstParaElem.getBoundingClientRect();
      const previewRect = preview.getBoundingClientRect();
      
      setToolbarPosition({
        x: rect.left + rect.width / 2,
        y: rect.top - previewRect.top + 40
      });
    }

    setShowSelectionToolbar(true);
    
    // Create full text with clear delineation
    const fullText = segments.map((seg, index) => 
      `[PARAGRAPH_${index + 1}]: ${seg.text}`
    ).join('\n\n');
    
    // Store multi-paragraph selection info
    setSelectionContext({
      segments,
      fullText
    });
  };

  const addSelectionToContext = () => {
    if (selectionContext) {
      setShowSelectionToolbar(false);
      // Focus chat input
      chatInputRef.current?.focus();
    }
  };

  const clearSelectionContext = () => {
    setSelectionContext(null);
    setShowSelectionToolbar(false);
    setIsContextExpanded(false);
    window.getSelection()?.removeAllRanges();
  };

  // Handle clicks outside to clear selection
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      const target = e.target as HTMLElement;
      if (!target.closest('.selection-toolbar') && !target.closest('.preview')) {
        setShowSelectionToolbar(false);
        // Don't clear context here, only the toolbar
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Keyboard shortcut: Escape to clear selection
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        clearSelectionContext();
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, []);

  // Autoscroll chat to bottom when messages change
  useEffect(() => {
    if (chatHistoryRef.current) {
      chatHistoryRef.current.scrollTop = chatHistoryRef.current.scrollHeight;
    }
  }, [messages]);

  const onUpload: React.ChangeEventHandler<HTMLInputElement> = async (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    setError(null);
    setLoading(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const response = await axios.post<{ doc_id: string; state: DocumentState }>(
        "http://localhost:8000/upload",
        form,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      setDocId(response.data.doc_id);
      setDoc(response.data.state);
      setHistory([]);
      setFuture([]);
      setProposal(null);
      setMessages([]);
      setSelectedParagraphId(null);
      setSelectionContext(null);
    } catch (err: any) {
      const message =
        err?.response?.data?.detail ||
        err?.message ||
        "Upload failed. Check the backend logs.";
      setError(message);
    } finally {
      setLoading(false);
      event.target.value = "";
    }
  };

  const pushHistory = (nextState: DocumentState) => {
    if (doc) {
      setHistory((prev: DocumentState[]) => [...prev, doc]);
      setFuture([]);
    }
    setDoc(nextState);
    // Invalidate preview when document is modified
    invalidatePreview();
  };

  const syncStateWithServer = async (stateToSync: DocumentState) => {
    if (!docId || stateToSync.source !== "docx") return;
    try {
      await axios.post("http://localhost:8000/sync-state", {
        state: stateToSync,
        doc_id: docId
      });
    } catch (err) {
      console.error("Failed to sync state with server:", err);
    }
  };

  const undo = async () => {
    if (history.length === 0) return;
    const prev = history[history.length - 1];
    setHistory((h: DocumentState[]) => h.slice(0, -1));
    if (doc) setFuture((f: DocumentState[]) => [doc, ...f]);
    setDoc(prev);
    // Sync the reverted state back to the server
    await syncStateWithServer(prev);
  };

  const redo = async () => {
    if (future.length === 0) return;
    const next = future[0];
    setFuture((f: DocumentState[]) => f.slice(1));
    if (doc) setHistory((h: DocumentState[]) => [...h, doc]);
    setDoc(next);
    // Sync the redone state back to the server
    await syncStateWithServer(next);
  };

  useEffect(() => {
    const loadStatus = async () => {
      try {
        const response = await axios.get<{
          configured: boolean;
          model?: string | null;
        }>("http://localhost:8000/llm-status");
        setLlmStatus(response.data);
      } catch {
        setLlmStatus({ configured: false, model: null });
      }
    };
    loadStatus();
  }, []);

  const sendChat = async () => {
    if (!doc || !chatInput.trim()) return;
    const message = chatInput.trim();
    setChatInput("");
    setMessages((prev: ChatMessage[]) => [...prev, { role: "user", content: message }]);
    setLoading(true);
    setError(null);
    
    // Prepare message with context
    let finalMessage = message;
    if (selectionContext) {
      // Multi-paragraph selection with clear delineation
      if (selectionContext.segments.length === 1) {
        // Single paragraph selection
        finalMessage = `[Context: "${selectionContext.segments[0].text}"]\n\n${message}`;
      } else {
        // Multi-paragraph selection with markers
        const segmentsWithMarkers = selectionContext.segments.map((seg, index) => 
          `[PARAGRAPH_${index + 1}]: "${seg.text}"`
        ).join('\n\n');
        finalMessage = `[Context:\n${segmentsWithMarkers}\n]\n\n${message}`;
      }
    }
    
    try {
      const response = await axios.post<{
        state: DocumentState;
        assistant_message: string;
        proposal?: Proposal | null;
        doc_id?: string | null;
      }>("http://localhost:8000/chat", { 
        message: finalMessage, 
        state: doc, 
        doc_id: docId 
      });
      pushHistory(response.data.state);
      if (response.data.doc_id) setDocId(response.data.doc_id);
      setMessages((prev: ChatMessage[]) => [
        ...prev,
        { role: "assistant", content: response.data.assistant_message },
      ]);
      setProposal(response.data.proposal || null);
      // Clear selection context after sending
      clearSelectionContext();
    } catch (err: any) {
      const messageText =
        err?.response?.data?.detail ||
        err?.message ||
        "Chat request failed. Check the backend logs.";
      setError(messageText);
    } finally {
      setLoading(false);
    }
  };

  const applyProposal = async (accept: boolean) => {
    if (!proposal || !doc) return;
    if (!accept) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Proposal rejected. No changes applied." },
      ]);
      setProposal(null);
      return;
    }

    try {
      const response = await axios.post<{ state: DocumentState }>(
        "http://localhost:8000/apply-proposal",
        { proposal, state: doc, doc_id: docId }
      );
      pushHistory(response.data.state);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "Proposal applied." },
      ]);
    } catch (err: any) {
      const messageText =
        err?.response?.data?.detail ||
        err?.message ||
        "Failed to apply proposal.";
      setError(messageText);
    } finally {
      setProposal(null);
    }
  };

  const exportDoc = async () => {
    if (!doc || doc.source !== "docx") return;
    try {
      const response = await axios.post(
        "http://localhost:8000/export",
        { state: doc, doc_id: docId },
        { responseType: "blob" }
      );
      const url = window.URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = "edited.docx";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } catch (err: any) {
      const messageText =
        err?.response?.data?.detail ||
        err?.message ||
        "Export failed. Check the backend logs.";
      setError(messageText);
    }
  };

  // Dual-view system functions
  const generatePreview = async () => {
    if (!docId || !doc || doc.source !== "docx") return;
    setIsGeneratingPreview(true);
    setError(null);
    try {
      const response = await axios.post<{
        status: string;
        message: string;
        url: string;
      }>("http://localhost:8000/preview/generate", { doc_id: docId });
      if (response.data.status === "ready") {
        setHasPreview(true);
        setCurrentView("preview");
      }
    } catch (err: any) {
      const messageText =
        err?.response?.data?.detail ||
        err?.message ||
        "Failed to generate preview.";
      setError(messageText);
    } finally {
      setIsGeneratingPreview(false);
    }
  };

  const refreshPreview = async () => {
    if (!docId) return;
    // Delete old preview and generate new one
    try {
      await axios.delete(`http://localhost:8000/preview/${docId}`);
      setHasPreview(false);
      await generatePreview();
    } catch (err: any) {
      console.error("Failed to refresh preview:", err);
      // If delete fails, try generating anyway
      await generatePreview();
    }
  };

  const checkPreviewStatus = async () => {
    if (!docId) return;
    try {
      const response = await axios.get<{
        exists: boolean;
      }>(`http://localhost:8000/preview/status/${docId}`);
      setHasPreview(response.data.exists);
    } catch (err) {
      setHasPreview(false);
    }
  };

  // Check preview status when doc changes
  useEffect(() => {
    if (docId) {
      checkPreviewStatus();
    } else {
      setHasPreview(false);
      setCurrentView("edit");
    }
  }, [docId]);

  // Reset preview when document is modified
  const invalidatePreview = () => {
    setHasPreview(false);
    if (currentView === "preview") {
      setCurrentView("edit");
    }
  };

  const updateHeading = async (enable: boolean) => {
    if (!doc || doc.source !== "docx" || selectedParagraphId === null) return;
    try {
      const response = await axios.post<{ state: DocumentState }>(
        "http://localhost:8000/set-heading",
        { state: doc, paragraph_id: selectedParagraphId, enable, doc_id: docId }
      );
      pushHistory(response.data.state);
    } catch (err: any) {
      const messageText =
        err?.response?.data?.detail ||
        err?.message ||
        "Failed to update heading.";
      setError(messageText);
    }
  };

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark">AR</span>
          <div>
            <div className="brand-title">Academic Refinery</div>
            <div className="brand-subtitle">Document formatting MVP</div>
          </div>
        </div>
        <div className="status">
          <div>
            Backend: <code>http://localhost:8000</code>
          </div>
          <div className={`badge ${llmStatus?.configured ? "ok" : "warn"}`}>
            LLM {llmStatus?.configured ? "Ready" : "Not configured"}
            {llmStatus?.configured && llmStatus?.model
              ? ` • ${llmStatus.model}`
              : ""}
          </div>
        </div>
        <div className="toolbar">
          <button onClick={undo} disabled={history.length === 0}>
            Undo
          </button>
          <button onClick={redo} disabled={future.length === 0}>
            Redo
          </button>
          <button onClick={exportDoc} disabled={!doc || doc.source !== "docx"}>
            Export .docx
          </button>
        </div>
      </header>

      <main className="main">
        <section className="panel left">
          <div className="panel-header">
            <h2>Upload & Chat</h2>
            <p>Upload a .docx file and preview its formatting.</p>
          </div>

          <label className="upload">
            <input type="file" accept=".docx,.pdf" onChange={onUpload} />
            <span>Choose .docx</span>
          </label>

          {loading && <div className="notice">Parsing document...</div>}
          {error && <div className="notice error">{error}</div>}

          <div className="card">
            <div className="card-title">Document Summary</div>
            <div className="card-body">
              <div>Source: {doc ? doc.source : "none"}</div>
              <div>Paragraphs: {paragraphCount}</div>
              <div>Chat tools: bold, italic, font size</div>
            </div>
          </div>

          {doc?.source === "docx" && headings.length > 0 && (
            <details className="card details">
              <summary>Headings</summary>
              {headingsAmbiguous && (
                <div className="notice error">
                  Some headings were inferred. If selection seems off, click a paragraph to adjust.
                </div>
              )}
              <div className="section-list">
                {headings.map((heading) => (
                  <span key={heading} className="section-item">
                    {heading}
                  </span>
                ))}
              </div>
            </details>
          )}

          <div className="card chat">
            <div className="card-title">Chat</div>
            <div className="chat-history" ref={chatHistoryRef}>
              {messages.length === 0 && (
                <div className="empty">
                  Ask: "Make paragraph 1 bold"
                </div>
              )}
              {messages.map((msg, idx) => (
                <div key={idx} className={`bubble ${msg.role}`}>
                  {msg.content}
                </div>
              ))}
            </div>
            
            {/* Context chips area */}
            {selectionContext && (
              <div className="context-chips">
                {selectionContext.segments.length === 1 ? (
                  // Single paragraph selection
                  <div 
                    className={`context-chip ${isContextExpanded ? 'expanded' : ''}`}
                    onClick={(e) => {
                      // Don't expand if clicking the remove button
                      if ((e.target as HTMLElement).classList.contains('context-remove')) {
                        return;
                      }
                      setIsContextExpanded(!isContextExpanded);
                    }}
                    title={isContextExpanded ? "Click to collapse" : "Click to expand full text"}
                  >
                    <div className="context-header">
                      <span className="context-label">Context:</span>
                      {!isContextExpanded && selectionContext.segments[0].text.length > 40 && (
                        <span className="context-expand-hint">(click to expand)</span>
                      )}
                    </div>
                    <span className="context-text">
                      "{isContextExpanded 
                        ? selectionContext.segments[0].text 
                        : (selectionContext.segments[0].text.length > 40 
                            ? selectionContext.segments[0].text.substring(0, 40) + "..." 
                            : selectionContext.segments[0].text)}"
                    </span>
                    <button 
                      className="context-remove"
                      onClick={(e) => {
                        e.stopPropagation();
                        clearSelectionContext();
                      }}
                      title="Remove context (Esc)"
                    >
                      ×
                    </button>
                  </div>
                ) : (
                  // Multi-paragraph selection
                  <div className="context-multi">
                    <div className="context-multi-header">
                      <span className="context-label">Context ({selectionContext.segments.length} paragraphs):</span>
                      <button 
                        className="context-remove"
                        onClick={clearSelectionContext}
                        title="Remove context (Esc)"
                      >
                        ×
                      </button>
                    </div>
                    {selectionContext.segments.map((segment, index) => (
                      <div 
                        key={index}
                        className="context-segment"
                        title={`Paragraph ${segment.paragraphId + 1}`}
                      >
                        <span className="context-segment-label">P{segment.paragraphId + 1}:</span>
                        <span className="context-segment-text">
                          "{segment.text.length > 50 
                            ? segment.text.substring(0, 50) + "..." 
                            : segment.text}"
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
            
            <div className="chat-input">
              <input
                ref={chatInputRef}
                type="text"
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                placeholder={selectionContext ? "Ask about the selected text..." : "Type a formatting request..."}
                disabled={!doc || loading}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    sendChat();
                  }
                }}
              />
              <button onClick={sendChat} disabled={!doc || loading}>
                Send
              </button>
            </div>
          </div>

          {doc?.source === "docx" && selectedParagraphId !== null && (
            <div className="card">
              <div className="card-title">Heading Actions</div>
              <div className="card-body">
                Selected paragraph: {selectedParagraphId + 1}
              </div>
              <div className="actions">
                <button onClick={() => updateHeading(true)}>Mark as heading</button>
                <button className="danger" onClick={() => updateHeading(false)}>
                  Remove heading
                </button>
              </div>
            </div>
          )}
          {proposal && (
            <div className="card diff">
              <div className="card-title">Proposed Change</div>
              {proposal.confidence && proposal.confidence !== "high" && (
                <div className="notice error">
                  Target detection confidence: {proposal.confidence}. Please verify the highlighted
                  text before applying.
                </div>
              )}
              <div className="diff-meta">
                Section: {proposal.section_name} • Scope: {proposal.scope}
              </div>
              
              {/* Multi-selection display */}
              {proposal.scope === "multi_selection" && proposal.selections ? (
                <div className="multi-selection-diff">
                  {proposal.selections.map((sel, idx) => (
                    <div key={idx} className="selection-diff-item">
                      <div className="selection-diff-header">
                        Paragraph {sel.paragraph_id + 1}
                      </div>
                      <div className="diff-block removed">
                        <div className="diff-label">Current</div>
                        <pre>{sel.old_text}</pre>
                      </div>
                      <div className="diff-block added">
                        <div className="diff-label">Proposed</div>
                        <pre>{sel.new_text}</pre>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <>
                  <div className="diff-block removed">
                    <div className="diff-label">Current</div>
                    <pre>{proposal.old_text}</pre>
                  </div>
                  <div className="diff-block added">
                    <div className="diff-label">Proposed</div>
                    <pre>{proposal.new_text}</pre>
                  </div>
                </>
              )}
              
              <div className="diff-actions">
                <button className="accept" onClick={() => applyProposal(true)}>
                  Apply
                </button>
                <button className="reject" onClick={() => applyProposal(false)}>
                  Reject
                </button>
              </div>
            </div>
          )}
        </section>

        <section className="panel right">
          <div className="panel-header">
            <div>
              <h2>{currentView === 'edit' ? 'Edit View' : 'Preview'}</h2>
              <p>
                {currentView === 'edit' 
                  ? 'Select text for AI context' 
                  : 'Exact rendering via LibreOffice'}
              </p>
            </div>
            {doc?.source === "docx" && (
              <ViewToggle
                currentView={currentView}
                onViewChange={setCurrentView}
                hasPreview={hasPreview}
                isGenerating={isGeneratingPreview}
                onGeneratePreview={generatePreview}
                disabled={!doc}
              />
            )}
          </div>
          
          {currentView === 'preview' && doc?.source === "docx" && docId ? (
            <PDFPreview
              docId={docId}
              onClose={() => setCurrentView('edit')}
              onRefresh={refreshPreview}
            />
          ) : (
            <div 
              className="preview" 
              ref={previewRef}
              onMouseUp={handleTextSelection}
            >
              {!doc && (
                <div className="empty">
                  Upload a .docx file to render the preview.
                </div>
              )}
              {doc?.source === "docx" && (
                <div className="preview-hint">
                  Tip: Select text to add it as context for your queries
                </div>
              )}
              
              {/* Selection Toolbar */}
              {showSelectionToolbar && (
                <div 
                  className="selection-toolbar"
                  style={{
                    position: 'absolute',
                    left: `${toolbarPosition.x}px`,
                    top: `${toolbarPosition.y}px`,
                    transform: 'translateX(-50%)'
                  }}
                >
                  <button 
                    className="toolbar-btn primary"
                    onClick={addSelectionToContext}
                  >
                    <span className="btn-icon">💬</span>
                    Ask AI
                  </button>
                  <button 
                    className="toolbar-btn"
                    onClick={() => {
                      navigator.clipboard.writeText(selectionContext?.fullText || "");
                      setShowSelectionToolbar(false);
                    }}
                  >
                    Copy
                  </button>
                </div>
              )}
              
              {doc?.source === "docx" &&
                doc.paragraphs.map((para) => (
                  <p
                    key={para.id}
                    data-paragraph-id={para.id}
                    className={`paragraph ${
                      highlightedParagraphs.has(para.id) ? "highlight" : ""
                    } ${para.is_heading ? "heading" : ""} ${
                      para.is_heading && para.heading_level
                        ? `heading-${para.heading_level}`
                        : ""
                    }`}
                    onClick={() => {
                      setSelectedParagraphId(para.id);
                    }}
                    data-selected={selectedParagraphId === para.id ? "true" : "false"}
                  >
                    {para.runs.map((run) => {
                      const style: React.CSSProperties = {
                        fontWeight: run.bold ? "700" : "400",
                        fontStyle: run.italic ? "italic" : "normal",
                        fontSize: run.size ? `${run.size}pt` : undefined,
                      };
                      return (
                        <span key={run.id} className="run" style={style}>
                          {run.text}
                        </span>
                      );
                    })}
                  </p>
                ))}
              {doc?.source === "pdf" && (
                <pre className="pdf-preview">{doc.markdown}</pre>
              )}
            </div>
          )}
        </section>
      </main>
    </div>
  );
}
