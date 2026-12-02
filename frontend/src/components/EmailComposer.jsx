import React, { useState, useEffect } from "react";

export default function EmailComposer({ manuscript, selectedIssueIds, onSaveDecision }) {
  const [lang, setLang] = useState("en");
  const [decision, setDecision] = useState("Minor Revision");
  const [customNote, setCustomNote] = useState("");
  const [recipientEmail, setRecipientEmail] = useState("");
  const [copied, setCopied] = useState(false);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (manuscript) {
      setDecision(manuscript.status || "Minor Revision");
      setRecipientEmail(manuscript.author_email || "");
      const latest = manuscript.rounds?.[manuscript.rounds.length - 1];
      setCustomNote(latest?.reviewer_notes || "");
    }
  }, [manuscript]);

  if (!manuscript || !manuscript.rounds?.length) return null;

  const latestRound = manuscript.rounds[manuscript.rounds.length - 1];
  const selectedIssues = latestRound.issues.filter((i) => selectedIssueIds.includes(i.id));

  const buildEmailBody = () => {
    const bulletLines = selectedIssues.map((item, idx) => {
      const text = lang === "id" ? item.suggestion_id : item.suggestion_en;
      return `${idx + 1}. ${text}`;
    });

    if (customNote.trim()) {
      bulletLines.push(`${bulletLines.length + 1}. ${customNote.trim()}`);
    }

    if (lang === "id") {
      return `Yth. Bapak/Ibu ${manuscript.author_name},

Terima kasih telah mengirimkan naskah berjudul "${manuscript.title}" (Round ${latestRound.round_number}).
Berdasarkan hasil pemeriksaan awal (Editorial Preflight Check), status naskah Anda saat ini adalah: ${decision.toUpperCase()}.

${
  bulletLines.length > 0
    ? "Mohon melakukan perbaikan pada beberapa poin berikut sebelum proses lanjut:\n\n" +
      bulletLines.join("\n")
    : "Naskah telah memenuhi seluruh standar teknis dan format penulisan jurnal."
}

Mohon unggah kembali versi revisi melalui sistem OJS atau balas email ini setelah perbaikan selesai.

Hormat kami,
Editorial Board`;
    }

    return `Dear ${manuscript.author_name},

Thank you for submitting your manuscript titled "${manuscript.title}" (Round ${latestRound.round_number}).
Following our initial editorial preflight evaluation, the editorial decision for your submission is: ${decision.toUpperCase()}.

${
  bulletLines.length > 0
    ? "Please address the following formatting and structural items before proceeding to peer review:\n\n" +
      bulletLines.join("\n")
    : "Your manuscript satisfies all technical formatting and structural standards."
}

Kindly upload the revised manuscript via the journal portal or reply directly to this correspondence once updated.

Sincerely,
Editorial Board`;
  };

  const emailSubject = `[Editorial Decision — ${decision}] ${manuscript.title}`;
  const emailText = buildEmailBody();

  const handleCopy = () => {
    navigator.clipboard.writeText(emailText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleMailto = () => {
    const url = `mailto:${encodeURIComponent(recipientEmail)}?subject=${encodeURIComponent(
      emailSubject
    )}&body=${encodeURIComponent(emailText)}`;
    window.open(url, "_blank");
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await onSaveDecision(manuscript.id, decision, customNote);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="card card-accent-top animate-reveal">
      <h2 style={{ fontSize: "19px", marginBottom: "16px", color: "var(--forest)" }}>
        Editorial Decision & Correspondence Builder
      </h2>

      <div className="controls-row">
        <div style={{ flex: 1 }}>
          <label style={{ display: "block", fontSize: "12.5px", fontWeight: 700, marginBottom: "5px" }}>
            Editorial Verdict
          </label>
          <select
            style={{ width: "100%", fontWeight: 600 }}
            value={decision}
            onChange={(e) => setDecision(e.target.value)}
          >
            <option value="Accept">Accept (Ready for Peer Review)</option>
            <option value="Minor Revision">Minor Revision</option>
            <option value="Major Revision">Major Revision</option>
            <option value="Desk Reject">Desk Reject (Formatting Non-Compliance)</option>
          </select>
        </div>

        <div>
          <label style={{ display: "block", fontSize: "12.5px", fontWeight: 700, marginBottom: "5px" }}>
            Letter Language
          </label>
          <select value={lang} onChange={(e) => setLang(e.target.value)}>
            <option value="en">English (International)</option>
            <option value="id">Bahasa Indonesia (OJS)</option>
          </select>
        </div>
      </div>

      <div style={{ marginBottom: "14px" }}>
        <label style={{ display: "block", fontSize: "12.5px", fontWeight: 700, marginBottom: "5px" }}>
          Corresponding Author Email
        </label>
        <input
          type="email"
          style={{ width: "100%" }}
          placeholder="author@university.ac.id"
          value={recipientEmail}
          onChange={(e) => setRecipientEmail(e.target.value)}
        />
      </div>

      <div style={{ marginBottom: "14px" }}>
        <label style={{ display: "block", fontSize: "12.5px", fontWeight: 700, marginBottom: "5px" }}>
          Additional Reviewer Note (Optional)
        </label>
        <input
          type="text"
          style={{ width: "100%" }}
          placeholder="e.g., Please verify the spelling of the co-author's surname and table headers..."
          value={customNote}
          onChange={(e) => setCustomNote(e.target.value)}
        />
      </div>

      <div style={{ marginBottom: "16px" }}>
        <label style={{ display: "block", fontSize: "12.5px", fontWeight: 700, marginBottom: "5px" }}>
          Generated Correspondence Preview ({selectedIssues.length} items included)
        </label>
        <textarea
          rows={12}
          style={{
            width: "100%",
            fontFamily: "'JetBrains Mono', monospace",
            fontSize: "12.5px",
            lineHeight: 1.55,
            background: "#fcfaf5",
          }}
          value={emailText}
          readOnly
        />
      </div>

      <div className="controls-row" style={{ marginBottom: 0 }}>
        <button className="btn btn-primary" onClick={handleCopy}>
          {copied ? "Copied to Clipboard" : "Copy Letter"}
        </button>
        <button className="btn btn-gold" onClick={handleMailto}>
          Open in Mail Client
        </button>
        <button className="btn btn-secondary" onClick={handleSave} disabled={saving}>
          {saving ? "Saving..." : "Save to Cloud DB"}
        </button>
      </div>
    </div>
  );
}