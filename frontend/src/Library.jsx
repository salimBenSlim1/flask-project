import { useRef, useState } from "react";
import { ErrorBanner } from "./components";

function statusText(doc) {
  if (doc.status === "processing") return "Reading…";
  if (doc.status === "failed") return "Couldn't read this file";
  return doc.page_count === 1 ? "1 page" : `${doc.page_count} pages`;
}

export default function Library({ docs, selectedId, onSelect, onUpload, uploads, onCancelUpload, onCancelProcessing, error, onToggleLibrary, hidden }) {
  const input = useRef(null);
  const [dragging, setDragging] = useState(false);

  function pick(files) {
    const file = files?.[0];
    if (file) onUpload(file);
  }

  return (
    <aside
      id="document-library"
      className={`library${dragging ? " dragging" : ""}`}
      hidden={hidden}
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => { e.preventDefault(); setDragging(false); pick(e.dataTransfer.files); }}
    >
      <div className="library-head">
        <h2>Documents</h2>
        <div className="library-actions">
          <button type="button" className="library-collapse" onClick={onToggleLibrary} aria-label="Hide document library" title="Hide document library">←</button>
          <button className="btn primary small" onClick={() => input.current.click()}>
            Upload PDF
          </button>
        </div>
        <input
          ref={input}
          type="file"
          accept="application/pdf"
          hidden
          onChange={(e) => { pick(e.target.files); e.target.value = ""; }}
        />
      </div>

      <ErrorBanner error={error} />

      {uploads.length > 0 && (
        <ul className="upload-list" aria-label="Uploads in progress" aria-live="polite">
          {uploads.map((upload) => (
            <li className="upload-item" key={upload.id}>
              <span className="upload-name" title={upload.filename}>{upload.filename}</span>
              <span className="upload-progress">Uploading…</span>
              <button type="button" className="upload-cancel" onClick={() => onCancelUpload(upload.id)} aria-label={`Cancel upload of ${upload.filename}`}>Cancel</button>
            </li>
          ))}
        </ul>
      )}

      {docs === null && <p className="muted pad">Loading…</p>}
      {docs?.length === 0 && (
        <p className="muted pad">Drop a PDF here or use Upload PDF. Your files are private to you.</p>
      )}

      <ul className="doc-list">
        {docs?.map((d) => (
          <li className="doc-entry" key={d.id}>
            <button
              className={`doc ${d.status}`}
              aria-current={d.id === selectedId ? "true" : undefined}
              onClick={() => onSelect(d.id)}
            >
              <span className="doc-name">{d.filename}</span>
              <span className="doc-status">{statusText(d)}</span>
              {d.status === "processing" && <span className="bar" aria-hidden="true" />}
            </button>
            {d.status === "processing" && (
              <button
                type="button"
                className="doc-cancel"
                onClick={() => onCancelProcessing(d)}
                aria-label={`Cancel processing of ${d.filename}`}
                title="Cancel processing"
              >
                Cancel
              </button>
            )}
          </li>
        ))}
      </ul>
    </aside>
  );
}
