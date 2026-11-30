import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import Chat from "./Chat";
import Library from "./Library";

export default function Workspace() {
  const [docs, setDocs] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [threads, setThreads] = useState({});
  const [uploads, setUploads] = useState([]);
  const uploadControllers = useRef(new Map());
  const uploadSequence = useRef(0);
  const [libraryOpen, setLibraryOpen] = useState(true);
  const [error, setError] = useState(null);

  const refresh = useCallback(async () => {
    try {
      setDocs(await api.listDocuments());
      setError(null);
    } catch (err) {
      setError(err);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  // Open the newest ready document on desktop; on mobile start from the library.
  useEffect(() => {
    if (docs && selectedId === null && window.matchMedia("(min-width: 861px)").matches) {
      const first = docs.find((d) => d.status === "ready");
      if (first) setSelectedId(first.id);
    }
  }, [docs, selectedId]);

  // Poll while something is being processed.
  const processing = docs?.some((d) => d.status === "processing");
  useEffect(() => {
    if (!processing) return undefined;
    const t = setInterval(refresh, 2000);
    return () => clearInterval(t);
  }, [processing, refresh]);

  const setThread = useCallback(
    (id, update) => setThreads((t) => ({ ...t, [id]: update(t[id] || []) })),
    []
  );

  async function onUpload(file) {
    const id = ++uploadSequence.current;
    const controller = new AbortController();
    uploadControllers.current.set(id, controller);
    setUploads((active) => [...active, { id, filename: file.name }]);
    setError(null);
    try {
      const doc = await api.uploadDocument(file, { signal: controller.signal });
      if (controller.signal.aborted) return;
      setDocs((d) => [doc, ...(d || [])]);
      selectDocument(doc.id);
    } catch (err) {
      if (err.name !== "AbortError" && !controller.signal.aborted) setError(err);
    } finally {
      uploadControllers.current.delete(id);
      setUploads((active) => active.filter((upload) => upload.id !== id));
    }
  }

  function cancelUpload(id) {
    uploadControllers.current.get(id)?.abort();
    uploadControllers.current.delete(id);
    setUploads((active) => active.filter((upload) => upload.id !== id));
  }

  async function cancelProcessing(doc) {
    try {
      await api.deleteDocument(doc.id);
      setDocs((current) => (current || []).filter((item) => item.id !== doc.id));
      setThreads((current) => {
        const { [doc.id]: _cancelled, ...rest } = current;
        return rest;
      });
      if (selectedId === doc.id) setSelectedId(null);
    } catch (err) {
      setError(err);
    }
  }

  function selectDocument(id) {
    setSelectedId(id);
    if (window.matchMedia("(max-width: 860px)").matches) setLibraryOpen(false);
  }

  async function onDelete(doc) {
    if (!window.confirm(`Delete “${doc.filename}” and its conversation?`)) return;
    try {
      await api.deleteDocument(doc.id);
      setDocs((d) => d.filter((x) => x.id !== doc.id));
      setThreads(({ [doc.id]: _gone, ...rest }) => rest);
      setSelectedId(null);
    } catch (err) {
      setError(err);
    }
  }

  const doc = docs?.find((d) => d.id === selectedId) || null;

  return (
    <div className={`workspace${libraryOpen ? " library-open" : ""}`} data-view={doc ? "chat" : "library"} data-library-open={libraryOpen}>
      <Library
        docs={docs}
        selectedId={selectedId}
        onSelect={selectDocument}
        onUpload={onUpload}
        uploads={uploads}
        onCancelUpload={cancelUpload}
        onCancelProcessing={cancelProcessing}
        error={error}
        onToggleLibrary={() => setLibraryOpen(false)}
        hidden={!libraryOpen}
      />

      <main className="stage">
        <div className="stage-toolbar">
          <button
            type="button"
            className="library-toggle"
            onClick={() => setLibraryOpen((open) => !open)}
            aria-expanded={libraryOpen}
            aria-controls="document-library"
            aria-label={libraryOpen ? "Hide document library" : "Show document library"}
            title={libraryOpen ? "Hide document library" : "Show document library"}
          >
            <span aria-hidden="true">{libraryOpen ? "←" : "☰"}</span>
            <span>{libraryOpen ? "Hide library" : "Documents"}</span>
          </button>
        </div>
        {!doc && (
          <div className="state">
            <h2>Ask your documents</h2>
            <p className="muted">Upload a PDF, then ask questions. Every answer points back to the pages it used.</p>
          </div>
        )}

        {doc?.status === "processing" && (
          <div className="state">
            <h2>Reading “{doc.filename}”</h2>
            <p className="muted">Splitting it into passages and indexing them. This usually takes a few seconds.</p>
            <span className="bar wide" aria-hidden="true" />
          </div>
        )}

        {doc?.status === "failed" && (
          <div className="state">
            <h2>We couldn’t read this file</h2>
            <p className="alert" role="alert">{doc.error}</p>
            <button className="btn danger" onClick={() => onDelete(doc)}>Delete file</button>
          </div>
        )}

        {doc?.status === "ready" && (
          <Chat
            key={doc.id}
            doc={doc}
            messages={threads[doc.id] || []}
            setThread={setThread}
            onBack={() => { setSelectedId(null); setLibraryOpen(true); }}
            onDelete={() => onDelete(doc)}
          />
        )}
      </main>
    </div>
  );
}
