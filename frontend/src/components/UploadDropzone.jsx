import React, { useState, useRef, useEffect } from "react";

const SCAN_STEPS = [
  "Extracting document structure & page geometry...",
  "Auditing author byline, institutional affiliation & abstract limits...",
  "Verifying IMRAD section hierarchy, tables & figure captions...",
  "Cross-referencing in-text citations against bibliography...",
];

export default function UploadDropzone({
  presets = [],
  cslStyles = [],
  selectedStandard,
  onStandardChange,
  cslExample = "",
  onUpload,
  loading,
  revisionTarget,
  onClearRevisionTarget,
}) {
  const [isDrag, setIsDrag] = useState(false);
  const [stepIdx, setStepIdx] = useState(0);
  const [activeFileName, setActiveFileName] = useState("");
  const inputRef = useRef(null);

  const isCsl = selectedStandard.startsWith("csl:");
  const activeId = isCsl ? selectedStandard.slice(4) : selectedStandard.slice(7);

  const currentPresetObj = isCsl
    ? presets.find((p) => p.id === "apa_sinta") || presets[0]
    : presets.find((p) => p.id === activeId) || presets[0];

  const currentCslObj = isCsl
    ? cslStyles.find((s) => s.filename === activeId)
    : null;

  useEffect(() => {
    if (!loading) {
      setStepIdx(0);
      return;
    }
    const timer = setInterval(() => {
      setStepIdx((prev) => (prev + 1) % SCAN_STEPS.length);
    }, 420);
    return () => clearInterval(timer);
  }, [loading]);

  const handleFile = (file) => {
    if (!file) return;
    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".docx") && !lower.endsWith(".pdf")) {
      alert("Please select a Microsoft Word (.docx) or PDF (.pdf) manuscript file.");
      return;
    }
    setActiveFileName(file.name);
    onUpload(file);
  };

  return (
    <div className="card card-accent-top">
      <div className="controls-row" style={{ justifyContent: "space-between", gap: "16px" }}>
        <div>
          <h2 style={{ fontSize: "20px", marginBottom: "2px", color: "var(--forest)" }}>
            Manuscript Preflight Inspection
          </h2>
          <p style={{ fontSize: "13.5px", color: "var(--muted)" }}>
            Automated technical audit of metadata, IMRAD architecture, tables, figures, and references
          </p>
        </div>

        <div className="controls-row" style={{ marginBottom: 0 }}>
          <label style={{ fontSize: "13.5px", fontWeight: 700, color: "var(--forest)" }}>
            Standard / Style:
          </label>
          <select
            value={selectedStandard}
            onChange={(e) => onStandardChange(e.target.value)}
            disabled={loading}
            style={{ minWidth: "350px", maxWidth: "430px", fontWeight: 600 }}
          >
            <optgroup label={`Journal Templates (${presets.length})`}>
              {presets.map((p) => (
                <option key={p.id} value={`preset:${p.id}`}>
                  {p.name}
                </option>
              ))}
            </optgroup>

            {cslStyles.length > 0 && (
              <optgroup label={`Mendeley CSL Citation Styles (${cslStyles.length})`}>
                {cslStyles.map((s) => (
                  <option key={s.id} value={`csl:${s.filename}`}>
                    {s.title}
                  </option>
                ))}
              </optgroup>
            )}
          </select>
        </div>
      </div>

      {currentPresetObj && (
        <div className="preset-meta-bar">
          <span>
            Publisher / Scope:{" "}
            <strong>
              {currentCslObj
                ? "International Academic Standard (Mendeley CSL)"
                : currentPresetObj.publisher || "Academic Journal"}
            </strong>
          </span>
          <span>•</span>
          <span>
            Citation Style:{" "}
            <strong>
              {currentCslObj
                ? `${currentCslObj.title} (${currentCslObj.citation_format})`
                : currentPresetObj.citation_label || currentPresetObj.citation_style?.toUpperCase()}
            </strong>
          </span>
          <span>•</span>
          <span>
            Abstract Limit:{" "}
            <strong>
              {currentPresetObj.abstract_min}–{currentPresetObj.abstract_max} words
            </strong>
          </span>
        </div>
      )}

      {cslExample && (
        <div
          style={{
            fontSize: "12.5px",
            color: "var(--forest)",
            background: "#f8f6f1",
            border: "1px solid #e5dfd3",
            padding: "9px 14px",
            borderRadius: "8px",
            marginBottom: "14px",
            fontFamily: "Georgia, serif",
          }}
        >
          <strong>Mendeley CSL Format Preview:</strong> {cslExample}
        </div>
      )}

      {revisionTarget && (
        <div
          style={{
            background: "#fdf8ee",
            border: "1px solid #e6c88a",
            padding: "11px 16px",
            borderRadius: "9px",
            marginBottom: "16px",
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            fontSize: "14px",
          }}
        >
          <span>
            Uploading revised manuscript (<strong>Round {revisionTarget.rounds.length + 1}</strong>) for:{" "}
            <em>{revisionTarget.title}</em>
          </span>
          <button className="btn btn-secondary" onClick={onClearRevisionTarget}>
            Cancel Revision
          </button>
        </div>
      )}

      {loading ? (
        <div className="scanner-box">
          <div className="scanner-beam" />
          <div className="doc-emblem">
            <div className="doc-line" style={{ width: "80%" }} />
            <div className="doc-line" style={{ width: "100%" }} />
            <div className="doc-line" style={{ width: "65%" }} />
            <div className="doc-line" style={{ width: "90%" }} />
          </div>
          <p
            className="serif"
            style={{ fontSize: "18px", color: "#f8e3b4", marginBottom: "6px" }}
          >
            Inspecting {activeFileName || "Manuscript"}...
          </p>
          <p style={{ fontSize: "13.5px", color: "#cbd5e1", fontFamily: "'JetBrains Mono', monospace" }}>
            {SCAN_STEPS[stepIdx]}
          </p>
        </div>
      ) : (
        <div
          className={`dropzone ${isDrag ? "drag" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDrag(true);
          }}
          onDragLeave={() => setIsDrag(false)}
          onDrop={(e) => {
            e.preventDefault();
            setIsDrag(false);
            handleFile(e.dataTransfer.files[0]);
          }}
          onClick={() => inputRef.current?.click()}
        >
          <input
            ref={inputRef}
            type="file"
            accept=".docx,.pdf,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            style={{ display: "none" }}
            onChange={(e) => handleFile(e.target.files[0])}
          />
          <p
            className="serif"
            style={{ fontWeight: 700, fontSize: "18px", color: "var(--forest)", marginBottom: "6px" }}
          >
            Drop your .docx or .pdf manuscript here, or click to browse
          </p>
          <p style={{ fontSize: "13px", color: "var(--muted)" }}>
            Dual OpenXML (.docx) &amp; PDF preflight analysis compatible with OJS submissions (ejournal.upi.edu)
          </p>
        </div>
      )}
    </div>
  );
}