import React, { useRef, useState } from "react";

export default function UploadDropzone({
  presets = [],
  cslStyles = [],
  selectedStandard,
  onStandardChange,
  cslExample = "",
  onUpload,
  loading = false,
  revisionTarget = null,
  onClearRevisionTarget,
}) {
  const fileInputRef = useRef(null);
  const [dragActive, setDragActive] = useState(false);
  const [localError, setLocalError] = useState("");
  const [mode, setMode] = useState(
    selectedStandard?.startsWith("csl:") ? "csl" : "journal"
  );

  const activePreset =
    presets.find((p) => `preset:${p.id}` === selectedStandard) || null;

  const handleModeSwitch = (nextMode) => {
    setMode(nextMode);
    if (nextMode === "journal") {
      if (!selectedStandard?.startsWith("preset:") && presets[0]) {
        onStandardChange(`preset:${presets[0].id}`);
      }
    } else if (nextMode === "csl") {
      if (!selectedStandard?.startsWith("csl:") && cslStyles.length > 0) {
        const first =
          typeof cslStyles[0] === "string"
            ? cslStyles[0]
            : cslStyles[0].filename || cslStyles[0].id;
        onStandardChange(`csl:${first}`);
      }
    }
  };

  const handleFiles = (files) => {
    setLocalError("");
    const file = files && files[0];
    if (!file) return;

    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".docx") && !lower.endsWith(".pdf")) {
      setLocalError("Please choose a .docx or .pdf manuscript file.");
      return;
    }

    onUpload(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (!loading) {
      handleFiles(e.dataTransfer.files);
    }
  };

  return (
    <section className="card">
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: "10px",
          flexWrap: "wrap",
          marginBottom: "12px",
        }}
      >
        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <button
            type="button"
            className={mode === "journal" ? "btn btn-primary" : "btn"}
            onClick={() => handleModeSwitch("journal")}
          >
            Journal Audit ({presets.length})
          </button>
          <button
            type="button"
            className={mode === "csl" ? "btn btn-primary" : "btn"}
            onClick={() => handleModeSwitch("csl")}
          >
            Citation Styles ({cslStyles.length})
          </button>
        </div>

        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          {revisionTarget && onClearRevisionTarget && (
            <button
              type="button"
              className="btn"
              onClick={onClearRevisionTarget}
            >
              Cancel Revision
            </button>
          )}
        </div>
      </div>

      <div style={{ marginBottom: "10px" }}>
        <h2 style={{ fontSize: "16px", marginBottom: "2px" }}>
          {revisionTarget
            ? `Upload Revision for: ${revisionTarget.title}`
            : "Manuscript Preflight Check"}
        </h2>
        <p style={{ fontSize: "12.5px", color: "#57606a" }}>
          {mode === "csl"
            ? "Select a CSL citation style and upload a .docx or .pdf manuscript."
            : "Select a journal preset and upload a .docx or .pdf manuscript."}
        </p>
      </div>

      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: "10px",
          flexWrap: "wrap",
          marginBottom: "12px",
        }}
      >
        <label htmlFor="standard-select" style={{ fontSize: "13px", fontWeight: 600 }}>
          {mode === "csl" ? "CSL Style:" : "Target Journal:"}
        </label>

        {mode === "journal" ? (
          <select
            id="standard-select"
            value={selectedStandard}
            onChange={(e) => onStandardChange(e.target.value)}
            disabled={loading}
            style={{ minWidth: "260px", maxWidth: "100%" }}
          >
            {presets.map((preset) => (
              <option key={preset.id} value={`preset:${preset.id}`}>
                {preset.name}
              </option>
            ))}
          </select>
        ) : (
          <select
            id="standard-select"
            value={selectedStandard}
            onChange={(e) => onStandardChange(e.target.value)}
            disabled={loading}
            style={{ minWidth: "260px", maxWidth: "100%" }}
          >
            {cslStyles.map((style) => {
              const val = typeof style === "string" ? style : style.filename || style.id;
              const label =
                typeof style === "string"
                  ? style.replace(/\.csl$/i, "")
                  : style.title || style.name || val;
              return (
                <option key={val} value={`csl:${val}`}>
                  {label}
                </option>
              );
            })}
          </select>
        )}
      </div>

      {mode === "journal" && activePreset && (
        <div style={{ fontSize: "12.5px", color: "#57606a", marginBottom: "12px" }}>
          {activePreset.publisher ? `${activePreset.publisher} · ` : ""}
          {activePreset.citation_label ? `${activePreset.citation_label} · ` : ""}
          {typeof activePreset.abstract_min === "number" &&
          typeof activePreset.abstract_max === "number"
            ? `Abstract: ${activePreset.abstract_min}–${activePreset.abstract_max} words`
            : ""}
        </div>
      )}

      {mode === "csl" && cslExample && (
        <div
          style={{
            fontSize: "12.5px",
            color: "#1f2328",
            backgroundColor: "#f6f8fa",
            border: "1px solid #d0d7de",
            borderRadius: "6px",
            padding: "8px 10px",
            marginBottom: "12px",
          }}
        >
          <strong>Example:</strong> {cslExample}
        </div>
      )}

      <div
        role="button"
        tabIndex={0}
        onClick={() => !loading && fileInputRef.current?.click()}
        onKeyDown={(e) => {
          if (!loading && (e.key === "Enter" || e.key === " ")) {
            e.preventDefault();
            fileInputRef.current?.click();
          }
        }}
        onDragOver={(e) => {
          e.preventDefault();
          if (!loading) setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        style={{
          border: `1px dashed ${dragActive ? "#1f2328" : "#8c959f"}`,
          backgroundColor: dragActive ? "#f6f8fa" : "#ffffff",
          borderRadius: "6px",
          padding: "22px 16px",
          textAlign: "center",
          cursor: loading ? "not-allowed" : "pointer",
        }}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".docx,.pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,application/pdf"
          disabled={loading}
          style={{ display: "none" }}
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
        />

        <div style={{ fontSize: "14px", fontWeight: 600, marginBottom: "4px" }}>
          {loading
            ? "Checking manuscript..."
            : "Drop a .docx or .pdf file here, or click to select"}
        </div>
        <div style={{ fontSize: "12px", color: "#57606a" }}>
          Accepts readable academic manuscripts (.docx / .pdf)
        </div>
      </div>

      {localError && (
        <div style={{ fontSize: "12.5px", color: "#991b1b", marginTop: "8px" }}>
          {localError}
        </div>
      )}
    </section>
  );
}