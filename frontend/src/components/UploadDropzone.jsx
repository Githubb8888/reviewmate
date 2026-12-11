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
  onAddCustomJournal,
}) {
  const fileInputRef = useRef(null);
  const [dragActive, setDragActive] = useState(false);
  const [localError, setLocalError] = useState("");
  const [mode, setMode] = useState(
    selectedStandard?.startsWith("csl:") ? "csl" : "journal"
  );
  const [showAddForm, setShowAddForm] = useState(false);
  const [customRule, setCustomRule] = useState({
    name: "",
    publisher: "",
    citation_label: "APA 7th (Author, Year)",
    abstract_min: 150,
    abstract_max: 250,
  });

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

  const handleCreateCustomJournal = (e) => {
    e.preventDefault();
    if (!customRule.name.trim()) return;
    const id = customRule.name
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/^_|_$/g, "");
    const created = {
      id: id || `custom_${Date.now()}`,
      name: customRule.name.trim(),
      publisher: customRule.publisher.trim() || "Custom Editorial Standard",
      citation_label: customRule.citation_label.trim() || "APA 7th",
      abstract_min: Number(customRule.abstract_min) || 150,
      abstract_max: Number(customRule.abstract_max) || 250,
    };
    if (onAddCustomJournal) {
      onAddCustomJournal(created);
    }
    setMode("journal");
    onStandardChange(`preset:${created.id}`);
    setCustomRule({
      name: "",
      publisher: "",
      citation_label: "APA 7th (Author, Year)",
      abstract_min: 150,
      abstract_max: 250,
    });
    setShowAddForm(false);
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
          <button
            type="button"
            className="btn"
            onClick={() => setShowAddForm((v) => !v)}
          >
            {showAddForm ? "Close Form" : "+ Add Journal Rules"}
          </button>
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

      {showAddForm && (
        <form
          onSubmit={handleCreateCustomJournal}
          style={{
            backgroundColor: "#f6f8fa",
            border: "1px solid #d0d7de",
            borderRadius: "6px",
            padding: "12px",
            marginBottom: "14px",
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
            gap: "10px",
            alignItems: "end",
          }}
        >
          <div>
            <label style={{ display: "block", fontSize: "12px", fontWeight: 600, marginBottom: "3px" }}>
              Journal Name
            </label>
            <input
              type="text"
              required
              placeholder="e.g. Jurnal Pendidikan UPI"
              value={customRule.name}
              onChange={(e) => setCustomRule({ ...customRule, name: e.target.value })}
              style={{ width: "100%" }}
            />
          </div>

          <div>
            <label style={{ display: "block", fontSize: "12px", fontWeight: 600, marginBottom: "3px" }}>
              Publisher / Institution
            </label>
            <input
              type="text"
              placeholder="e.g. Universitas Pendidikan Indonesia"
              value={customRule.publisher}
              onChange={(e) => setCustomRule({ ...customRule, publisher: e.target.value })}
              style={{ width: "100%" }}
            />
          </div>

          <div>
            <label style={{ display: "block", fontSize: "12px", fontWeight: 600, marginBottom: "3px" }}>
              Citation Style
            </label>
            <input
              type="text"
              value={customRule.citation_label}
              onChange={(e) => setCustomRule({ ...customRule, citation_label: e.target.value })}
              style={{ width: "100%" }}
            />
          </div>

          <div>
            <label style={{ display: "block", fontSize: "12px", fontWeight: 600, marginBottom: "3px" }}>
              Abstract Min–Max Words
            </label>
            <div style={{ display: "flex", gap: "6px" }}>
              <input
                type="number"
                min={50}
                max={1000}
                value={customRule.abstract_min}
                onChange={(e) => setCustomRule({ ...customRule, abstract_min: e.target.value })}
                style={{ width: "50%" }}
              />
              <input
                type="number"
                min={100}
                max={2000}
                value={customRule.abstract_max}
                onChange={(e) => setCustomRule({ ...customRule, abstract_max: e.target.value })}
                style={{ width: "50%" }}
              />
            </div>
          </div>

          <div>
            <button type="submit" className="btn btn-primary" style={{ width: "100%" }}>
              Save Journal
            </button>
          </div>
        </form>
      )}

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
