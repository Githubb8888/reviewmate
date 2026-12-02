const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

export async function fetchPresets() {
  const res = await fetch(`${API_BASE}/presets`);
  if (!res.ok) throw new Error("Failed to load journal style presets.");
  return res.json();
}

export async function auditManuscript(file, presetId, manuscriptId = null) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("preset_id", presetId);
  if (manuscriptId) {
    formData.append("manuscript_id", manuscriptId);
  }

  const res = await fetch(`${API_BASE}/audit`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || "Manuscript audit failed.");
  }
  return res.json();
}

export async function fetchManuscripts() {
  const res = await fetch(`${API_BASE}/manuscripts`);
  if (!res.ok) throw new Error("Failed to fetch manuscript registry.");
  return res.json();
}

export async function saveDecision(manuscriptId, status, reviewerNotes) {
  const res = await fetch(`${API_BASE}/manuscripts/${manuscriptId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status, reviewer_notes: reviewerNotes }),
  });
  if (!res.ok) throw new Error("Failed to save editorial decision.");
  return res.json();
}

export async function deleteManuscript(manuscriptId) {
  const res = await fetch(`${API_BASE}/manuscripts/${manuscriptId}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error("Failed to delete manuscript entry.");
  return res.json();
}