import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Trash2, Upload } from "lucide-react";
import { apiFetch, type Domain } from "../services/api";

interface GlossaryTerm {
  id: string;
  domain_id: string;
  source_term: string;
  target_term: string;
  source_lang: string;
  target_lang: string;
  context_note: string | null;
}

interface UploadSummary {
  filename: string;
  total_rows_read: number;
  valid_unique_rows: number;
  skipped_invalid_rows: number;
  upserted_rows: number;
}

export default function AdminGlossaryPage() {
  const [domains, setDomains] = useState<Domain[]>([]);
  const [selectedDomain, setSelectedDomain] = useState("");
  const [terms, setTerms] = useState<GlossaryTerm[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [summary, setSummary] = useState<UploadSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  useEffect(() => {
    apiFetch<Domain[]>("/domains")
      .then((data) => {
        setDomains(data);
        if (data.length > 0) setSelectedDomain(data[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load domains"));
  }, []);

  const loadTerms = async (domainId: string) => {
    if (!domainId) return;
    try {
      const data = await apiFetch<GlossaryTerm[]>(`/glossary/${domainId}`);
      setTerms(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load terms");
    }
  };

  useEffect(() => {
    if (selectedDomain) void loadTerms(selectedDomain);
  }, [selectedDomain]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !selectedDomain) return;
    setError(null);
    setSummary(null);
    setUploading(true);
    try {
      const formData = new FormData();
      formData.append("domain_id", selectedDomain);
      formData.append("file", file);
      const res = await apiFetch<UploadSummary>("/glossary/upload", {
        method: "POST",
        body: formData,
      });
      setSummary(res);
      setFile(null);
      await loadTerms(selectedDomain);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (termId: string) => {
    try {
      await apiFetch<void>(`/glossary/${termId}`, { method: "DELETE" });
      setTerms((prev) => prev.filter((t) => t.id !== termId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-6">
      <div className="max-w-5xl mx-auto">
        <Link to="/dashboard" className="text-xs text-indigo-400 hover:underline">
          ← Back to Dashboard
        </Link>
        <h1 className="text-2xl font-bold mt-1 mb-6">Admin Dataset & Glossary Manager</h1>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-950/60 border border-red-700 text-red-200 text-sm">
            {error}
          </div>
        )}

        <section className="bg-slate-900 border border-slate-800 rounded-xl p-5 mb-6">
          <form onSubmit={handleUpload} className="grid grid-cols-1 md:grid-cols-3 gap-3 items-center">
            <select
              value={selectedDomain}
              onChange={(e) => setSelectedDomain(e.target.value)}
              className="px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-sm"
            >
              {domains.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>

            <input
              type="file"
              accept=".csv,.xlsx,.json,.txt"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="text-sm text-slate-300"
            />

            <button
              type="submit"
              disabled={!file || uploading}
              className="flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-sm font-medium"
            >
              <Upload size={15} />
              {uploading ? "Uploading..." : "Upload Dataset"}
            </button>
          </form>

          {summary && (
            <p className="mt-3 text-xs text-emerald-400">
              Uploaded {summary.filename}: read {summary.total_rows_read}, upserted{" "}
              {summary.upserted_rows}, skipped {summary.skipped_invalid_rows}.
            </p>
          )}
        </section>

        <section className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-800/70 text-slate-400 text-xs uppercase">
              <tr>
                <th className="p-3">Source Term</th>
                <th className="p-3">Target Term</th>
                <th className="p-3">Languages</th>
                <th className="p-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {terms.map((t) => (
                <tr key={t.id}>
                  <td className="p-3 font-medium">{t.source_term}</td>
                  <td className="p-3">{t.target_term}</td>
                  <td className="p-3 text-xs text-slate-400">
                    {t.source_lang} → {t.target_lang}
                  </td>
                  <td className="p-3 text-right">
                    <button
                      onClick={() => handleDelete(t.id)}
                      className="text-red-400 hover:text-red-300"
                      title="Delete term"
                    >
                      <Trash2 size={15} />
                    </button>
                  </td>
                </tr>
              ))}
              {terms.length === 0 && (
                <tr>
                  <td colSpan={4} className="p-6 text-center text-slate-500">
                    No terms in this domain yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  );
}