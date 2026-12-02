import React, { useState, useEffect } from "react";
import {
  fetchPresets,
  fetchCslStyles,
  fetchCslPreview,
  auditManuscript,
  fetchManuscripts,
  saveDecision,
  deleteManuscript,
} from "./services/api";
import UploadDropzone from "./components/UploadDropzone";
import AuditReport from "./components/AuditReport";
import EmailComposer from "./components/EmailComposer";
import HistoryTable from "./components/HistoryTable";

export default function App() {
  const [presets, setPresets] = useState([
    {
      id: "apa_sinta",
      name: "APA 7th Edition / SINTA 1–2 General",
      publisher: "Accredited National & International Journals",
      citation_label: "APA 7th (Author, Year)",
      abstract_min: 150,
      abstract_max: 250,
    },
  ]);
  const [cslStyles, setCslStyles] = useState([]);
  // Единый выбор: "preset:<id>" или "csl:<filename>"
  const [selectedStandard, setSelectedStandard] = useState("preset:jurnal_pencerahan");
  const [cslExample, setCslExample] = useState("");
  const [manuscripts, setManuscripts] = useState([]);
  const [activeManuscript, setActiveManuscript] = useState(null);
  const [selectedIssueIds, setSelectedIssueIds] = useState([]);
  const [revisionTarget, setRevisionTarget] = useState(null);
  const [loading, setLoading] = useState(false);

  const selectManuscriptWithDefaults = (m) => {
    setActiveManuscript(m);
    const latest = m?.rounds?.[m.rounds.length - 1];
    if (latest) {
      const actionable = latest.issues
        .filter((i) => i.severity !== "passed")
        .map((i) => i.id);
      setSelectedIssueIds(actionable);
    } else {
      setSelectedIssueIds([]);
    }
  };

  useEffect(() => {
    fetchPresets().then(setPresets).catch(() => {});
    fetchCslStyles().then(setCslStyles).catch(() => {});
    fetchManuscripts()
      .then((list) => {
        setManuscripts(list);
        if (list.length > 0) selectManuscriptWithDefaults(list[0]);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedStandard.startsWith("csl:")) {
      setCslExample("");
      return;
    }
    const filename = selectedStandard.slice(4);
    fetchCslPreview(filename)
      .then((data) => setCslExample(data.example || ""))
      .catch(() => setCslExample(""));
  }, [selectedStandard]);

  const handleUpload = async (file) => {
    setLoading(true);
    const isCsl = selectedStandard.startsWith("csl:");
    const presetId = isCsl ? "apa_sinta" : selectedStandard.slice(7);
    const cslFile = isCsl ? selectedStandard.slice(4) : "";

    try {
      const [updatedManuscript] = await Promise.all([
        auditManuscript(
          file,
          presetId,
          revisionTarget ? revisionTarget.id : null,
          cslFile
        ),
        new Promise((resolve) => setTimeout(resolve, 1500)),
      ]);
      setRevisionTarget(null);
      const refreshed = await fetchManuscripts();
      setManuscripts(refreshed);
      selectManuscriptWithDefaults(updatedManuscript);
    } catch (err) {
      alert(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleToggleIssue = (id) => {
    setSelectedIssueIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleSaveDecision = async (id, status, notes) => {
    const updated = await saveDecision(id, status, notes);
    const refreshed = await fetchManuscripts();
    setManuscripts(refreshed);
    setActiveManuscript(updated);
    alert("Editorial verdict and notes saved to Neon Cloud PostgreSQL.");
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Remove this manuscript record from the editorial registry?")) return;
    await deleteManuscript(id);
    const refreshed = await fetchManuscripts();
    setManuscripts(refreshed);
    if (activeManuscript?.id === id) {
      selectManuscriptWithDefaults(refreshed[0] || null);
    }
  };

  return (
    <div>
      <header className="topbar">
        <div className="brand-wrap">
          <div className="brand-crest">R</div>
          <div>
            <h1>
              Review<span>Mate</span>
            </h1>
            <div className="topbar-sub">
              Editorial Manuscript Preflight & Academic Compliance Suite
            </div>
          </div>
        </div>
        <div className="badge-cloud">
          <span className="live-dot" />
          Neon Cloud PostgreSQL Connected
        </div>
      </header>

      <main className="container">
        <UploadDropzone
          presets={presets}
          cslStyles={cslStyles}
          selectedStandard={selectedStandard}
          onStandardChange={setSelectedStandard}
          cslExample={cslExample}
          onUpload={handleUpload}
          loading={loading}
          revisionTarget={revisionTarget}
          onClearRevisionTarget={() => setRevisionTarget(null)}
        />

        {activeManuscript && (
          <div className="split-grid">
            <AuditReport
              manuscript={activeManuscript}
              selectedIssueIds={selectedIssueIds}
              onToggleIssue={handleToggleIssue}
            />
            <EmailComposer
              manuscript={activeManuscript}
              selectedIssueIds={selectedIssueIds}
              onSaveDecision={handleSaveDecision}
            />
          </div>
        )}

        <HistoryTable
          manuscripts={manuscripts}
          activeId={activeManuscript?.id}
          onSelect={selectManuscriptWithDefaults}
          onUploadNewRound={(m) => {
            setRevisionTarget(m);
            window.scrollTo({ top: 0, behavior: "smooth" });
          }}
          onDelete={handleDelete}
        />
      </main>
    </div>
  );
}