import React, { useState, useRef, useEffect } from "react";

const SCAN_STEPS = [
  "Extracting document structure & page geometry...",
  "Auditing author byline, institutional affiliation & abstract limits...",
  "Verifying IMRAD section hierarchy, tables & figure captions...",
  "Cross-referencing in-text citations against bibliography...",
];

const INITIAL_FORM = {
  name: "",
  publisher: "Universitas Pendidikan Indonesia (ejournal.upi.edu)",
  citation_style: "apa",
  abstract_min: 150,
  abstract_max: 250,
  keywords_min: 3,
  keywords_max: 6,
  title_max_words: 18,
  required_font: "Times New Roman",
  required_font_size_pt: 12,
  recency_years: 5,
  recency_min_pct: 60,
  require_doi: true,
  check_orcid_and_blind: false,
};

export default function UploadDropzone({
  presets = [],
  cslStyles = [],
  auditMode, // "journal" | "csl"
  onAuditModeChange,
  selectedPresetId,
  onPresetChange,
  selectedCslFile,
  onCslChange,
  cslExample = "",
  onCreatePreset,
  onDeletePreset,
  onUpload,
  loading,
  revisionTarget,
  onClearRevisionTarget,
}) {
  const [isDrag, setIsDrag] = useState(false);
  const [stepIdx, setStepIdx] = useState(0);
  const [activeFileName, setActiveFileName] = useState("");
  const [showBuilder, setShowBuilder] = useState(false);
  const [savingRule, setSavingRule] = useState(false);
  const [form, setForm] = useState(INITIAL_FORM);
  const inputRef = useRef(null);

  const isCslMode = auditMode === "csl";
  const currentPresetObj =
    presets.find((p) => p.id === selectedPresetId) || presets[0];
  const currentCslObj =
    cslStyles.find((s) => s.filename === selectedCslFile) || cslStyles[0];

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

  const handleSaveNewJournal = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) {
      alert("Please enter the journal name.");
      return;
    }
    setSavingRule(true);
    try {
      await onCreatePreset({
        ...form,
        abstract_min: Number(form.abstract_min) || 150,
        abstract_max: Number(form.abstract_max) || 250,
        keywords_min: Number(form.keywords_min) || 3,
        keywords_max: Number(form.keywords_max) || 6,
        title_max_words: Number(form.title_max_words) || 20,
        required_font_size_pt: form.required_font_size_pt
          ? Number(form.required_font_size_pt)
          : null,
        recency_years: Number(form.recency_years) || 5,
        recency_min_pct: Number(form.recency_min_pct) || 60,
      });
      setForm(INITIAL_FORM);
      setShowBuilder(false);
    } catch (err) {
      alert(err.message);
    } finally {
      setSavingRule(false);
    }
  };

  return (
    <div className="card card-accent-top">
      {/* Переключатель двух режимов: Полная проверка журнала vs Проверка стиля Mendeley CSL */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          gap: "10px",
          marginBottom: "18px",
          paddingBottom: "14px",
          borderBottom: "1px solid #ece7dc",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
          <button
            type="button"
            onClick={() => onAuditModeChange("journal")}
            style={{
              padding: "9px 16px",
              borderRadius: "8px",
              border: !isCslMode ? "1.5px solid var(--forest)" : "1px solid #d8d1c5",
              background: !isCslMode ? "var(--forest)" : "#faf8f4",
              color: !isCslMode ? "#fff" : "var(--forest)",
              fontWeight: 700,
              fontSize: "13px",
              cursor: "pointer",
            }}
          >
            1. Journal Editorial Audit ({presets.length} Journals)
          </button>

          <button
            type="button"
            onClick={() => onAuditModeChange("csl")}
            style={{
              padding: "9px 16px",
              borderRadius: "8px",
              border: isCslMode ? "1.5px solid var(--forest)" : "1px solid #d8d1c5",
              background: isCslMode ? "var(--forest)" : "#faf8f4",
              color: isCslMode ? "#fff" : "var(--forest)",
              fontWeight: 700,
              fontSize: "13px",
              cursor: "pointer",
            }}
          >
            2. Mendeley CSL Style Check ({cslStyles.length} Styles)
          </button>
        </div>

        {!isCslMode && (
          <div style={{ display: "flex", gap: "8px" }}>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setShowBuilder((prev) => !prev)}
              style={{
                fontSize: "13px",
                fontWeight: 700,
                borderColor: "var(--forest)",
                color: "var(--forest)",
              }}
            >
              {showBuilder ? "Close Rules Manager" : "+ Add Journal Rules"}
            </button>

            {currentPresetObj?.is_custom && (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => onDeletePreset(currentPresetObj.id)}
                style={{ fontSize: "13px", color: "#991b1b", borderColor: "#fecaca" }}
              >
                Delete Custom
              </button>
            )}
          </div>
        )}
      </div>

      {/* Модальная / раскрывающаяся форма Journal Rules Manager */}
      {!isCslMode && showBuilder && (
        <form
          onSubmit={handleSaveNewJournal}
          style={{
            background: "#faf8f3",
            border: "1.5px solid #d6cbb8",
            borderRadius: "10px",
            padding: "18px",
            marginBottom: "18px",
          }}
        >
          <div style={{ marginBottom: "12px" }}>
            <h3 style={{ fontSize: "16px", color: "var(--forest)", marginBottom: "2px" }}>
              Journal Rules Manager (Save Custom OJS Preset to Neon Cloud DB)
            </h3>
            <p style={{ fontSize: "12.5px", color: "var(--muted)" }}>
              Enter rules from any journal&apos;s Author Guidelines to create a reusable preflight preset without editing code.
            </p>
          </div>

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(210px, 1fr))",
              gap: "12px",
              marginBottom: "14px",
            }}
          >
            <div>
              <label style={{ display: "block", fontSize: "12px", fontWeight: 700, marginBottom: "4px" }}>
                Journal Name *
              </label>
              <input
                type="text"
                required
                placeholder="e.g., UPI — Jurnal Pendidikan Bahasa"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                style={{ width: "100%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
              />
            </div>

            <div>
              <label style={{ display: "block", fontSize: "12px", fontWeight: 700, marginBottom: "4px" }}>
                Publisher / Institution
              </label>
              <input
                type="text"
                value={form.publisher}
                onChange={(e) => setForm({ ...form, publisher: e.target.value })}
                style={{ width: "100%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
              />
            </div>

            <div>
              <label style={{ display: "block", fontSize: "12px", fontWeight: 700, marginBottom: "4px" }}>
                Citation Standard
              </label>
              <select
                value={form.citation_style}
                onChange={(e) => setForm({ ...form, citation_style: e.target.value })}
                style={{ width: "100%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
              >
                <option value="apa">APA / Harvard (Author, Year)</option>
                <option value="ieee">IEEE / Vancouver Numeric [1]</option>
              </select>
            </div>

            <div>
              <label style={{ display: "block", fontSize: "12px", fontWeight: 700, marginBottom: "4px" }}>
                Abstract Words (Min – Max)
              </label>
              <div style={{ display: "flex", gap: "6px" }}>
                <input
                  type="number"
                  value={form.abstract_min}
                  onChange={(e) => setForm({ ...form, abstract_min: e.target.value })}
                  style={{ width: "50%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
                />
                <input
                  type="number"
                  value={form.abstract_max}
                  onChange={(e) => setForm({ ...form, abstract_max: e.target.value })}
                  style={{ width: "50%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
                />
              </div>
            </div>

            <div>
              <label style={{ display: "block", fontSize: "12px", fontWeight: 700, marginBottom: "4px" }}>
                Title Max Words / Max Keywords
              </label>
              <div style={{ display: "flex", gap: "6px" }}>
                <input
                  type="number"
                  title="Max Title Words"
                  value={form.title_max_words}
                  onChange={(e) => setForm({ ...form, title_max_words: e.target.value })}
                  style={{ width: "50%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
                />
                <input
                  type="number"
                  title="Max Keywords"
                  value={form.keywords_max}
                  onChange={(e) => setForm({ ...form, keywords_max: e.target.value })}
                  style={{ width: "50%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
                />
              </div>
            </div>

            <div>
              <label style={{ display: "block", fontSize: "12px", fontWeight: 700, marginBottom: "4px" }}>
                Recency (% within Years)
              </label>
              <div style={{ display: "flex", gap: "6px" }}>
                <input
                  type="number"
                  title="Min % recent sources"
                  value={form.recency_min_pct}
                  onChange={(e) => setForm({ ...form, recency_min_pct: e.target.value })}
                  style={{ width: "50%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
                />
                <input
                  type="number"
                  title="Within N years"
                  value={form.recency_years}
                  onChange={(e) => setForm({ ...form, recency_years: e.target.value })}
                  style={{ width: "50%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
                />
              </div>
            </div>

            <div>
              <label style={{ display: "block", fontSize: "12px", fontWeight: 700, marginBottom: "4px" }}>
                Required Font & Size (pt)
              </label>
              <div style={{ display: "flex", gap: "6px" }}>
                <input
                  type="text"
                  placeholder="Times New Roman"
                  value={form.required_font}
                  onChange={(e) => setForm({ ...form, required_font: e.target.value })}
                  style={{ width: "65%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
                />
                <input
                  type="number"
                  placeholder="12"
                  value={form.required_font_size_pt}
                  onChange={(e) => setForm({ ...form, required_font_size_pt: e.target.value })}
                  style={{ width: "35%", padding: "8px", borderRadius: "6px", border: "1px solid #ccc" }}
                />
              </div>
            </div>

            <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", gap: "6px" }}>
              <label style={{ fontSize: "12.5px", fontWeight: 600, display: "flex", alignItems: "center", gap: "6px" }}>
                <input
                  type="checkbox"
                  checked={form.require_doi}
                  onChange={(e) => setForm({ ...form, require_doi: e.target.checked })}
                />
                Require DOI links in References
              </label>
              <label style={{ fontSize: "12.5px", fontWeight: 600, display: "flex", alignItems: "center", gap: "6px" }}>
                <input
                  type="checkbox"
                  checked={form.check_orcid_and_blind}
                  onChange={(e) => setForm({ ...form, check_orcid_and_blind: e.target.checked })}
                />
                Enforce ORCID & Double-Blind check
              </label>
            </div>
          </div>

          <div style={{ display: "flex", gap: "10px", justifyContent: "flex-end" }}>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setShowBuilder(false)}
            >
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={savingRule}>
              {savingRule ? "Saving to Neon DB..." : "Save Journal Preset to Cloud DB"}
            </button>
          </div>
        </form>
      )}

      {/* Заголовок и селектор (отдельный для Журналов, отдельный для Mendeley CSL) */}
      <div className="controls-row" style={{ justifyContent: "space-between", gap: "16px" }}>
        <div>
          <h2 style={{ fontSize: "20px", marginBottom: "2px", color: "var(--forest)" }}>
            {isCslMode
              ? "Mendeley CSL Citation & Reference Audit"
              : "Journal Editorial Preflight Inspection"}
          </h2>
          <p style={{ fontSize: "13.5px", color: "var(--muted)" }}>
            {isCslMode
              ? "Verify in-text citations, reference list formatting, and structure for external journals not in your preset registry"
              : "Full compliance audit against OJS journal templates, typography, IMRAD structure, and bibliography rules"}
          </p>
        </div>

        <div className="controls-row" style={{ marginBottom: 0 }}>
          {!isCslMode ? (
            <>
              <label style={{ fontSize: "13.5px", fontWeight: 700, color: "var(--forest)" }}>
                Target Journal:
              </label>
              <select
                value={selectedPresetId}
                onChange={(e) => onPresetChange(e.target.value)}
                disabled={loading}
                style={{ minWidth: "350px", maxWidth: "430px", fontWeight: 600 }}
              >
                {presets.some((p) => p.is_custom) && (
                  <optgroup label="Custom Editorial Presets (Neon DB)">
                    {presets
                      .filter((p) => p.is_custom)
                      .map((p) => (
                        <option key={p.id} value={p.id}>
                          ★ {p.name}
                        </option>
                      ))}
                  </optgroup>
                )}
                <optgroup label="Built-in UPI & International Journals">
                  {presets
                    .filter((p) => !p.is_custom)
                    .map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                </optgroup>
              </select>
            </>
          ) : (
            <>
              <label style={{ fontSize: "13.5px", fontWeight: 700, color: "var(--forest)" }}>
                Mendeley CSL Style:
              </label>
              <select
                value={selectedCslFile}
                onChange={(e) => onCslChange(e.target.value)}
                disabled={loading}
                style={{ minWidth: "350px", maxWidth: "430px", fontWeight: 600 }}
              >
                {cslStyles.map((s) => (
                  <option key={s.id} value={s.filename}>
                    {s.title}
                  </option>
                ))}
              </select>
            </>
          )}
        </div>
      </div>

      {/* Информационная плашка выбранного журнала или CSL стиля */}
      {!isCslMode && currentPresetObj && (
        <div className="preset-meta-bar">
          <span>
            Publisher: <strong>{currentPresetObj.publisher || "Academic Journal"}</strong>
          </span>
          <span>•</span>
          <span>
            Citation Rule:{" "}
            <strong>
              {currentPresetObj.citation_label || currentPresetObj.citation_style?.toUpperCase()}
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

      {isCslMode && currentCslObj && (
        <>
          <div className="preset-meta-bar">
            <span>
              Mode: <strong>External Journal / Thesis Citation Audit (Mendeley CSL)</strong>
            </span>
            <span>•</span>
            <span>
              Style: <strong>{currentCslObj.title}</strong>
            </span>
            <span>•</span>
            <span>
              Format Type: <strong>{currentCslObj.citation_format}</strong>
            </span>
          </div>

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
        </>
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