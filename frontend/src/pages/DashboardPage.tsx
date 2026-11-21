import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiFetch, type Classroom, type Domain } from "../services/api";

const LANGUAGES = [
  { code: "en", label: "English (en)" },
  { code: "hi", label: "Hindi (hi)" },
  { code: "kn", label: "Kannada (kn)" },
  { code: "ta", label: "Tamil (ta)" },
  { code: "te", label: "Telugu (te)" },
  { code: "ml", label: "Malayalam (ml)" },
  { code: "es", label: "Spanish (es)" },
  { code: "fr", label: "French (fr)" },
];

export default function DashboardPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [classrooms, setClassrooms] = useState<Classroom[]>([]);
  const [domains, setDomains] = useState<Domain[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Teacher form state
  const [title, setTitle] = useState("");
  const [domainId, setDomainId] = useState("");
  const [sourceLang, setSourceLang] = useState("en");

  // Student form state
  const [roomCode, setRoomCode] = useState("");
  const [targetLang, setTargetLang] = useState(user?.preferred_language || "hi");

  const loadData = async () => {
    try {
      const [roomsData, domainsData] = await Promise.all([
        apiFetch<Classroom[]>("/classrooms"),
        apiFetch<Domain[]>("/domains"),
      ]);
      setClassrooms(roomsData);
      setDomains(domainsData);
      if (domainsData.length > 0 && !domainId) {
        setDomainId(domainsData[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    }
  };

  useEffect(() => {
    void loadData();
  }, []);

  const handleCreateClassroom = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const created = await apiFetch<Classroom>("/classrooms", {
        method: "POST",
        body: JSON.stringify({
          title,
          domain_id: domainId,
          source_language: sourceLang,
        }),
      });
      setTitle("");
      navigate(`/classroom/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create classroom");
    }
  };

  const handleJoinClassroom = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const joined = await apiFetch<{ classroom_id: string }>("/classrooms/join", {
        method: "POST",
        body: JSON.stringify({
          room_code: roomCode.trim().toUpperCase(),
          target_language: targetLang,
        }),
      });
      navigate(`/classroom/${joined.classroom_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to join classroom");
    }
  };

  const domainName = (id: string) =>
    domains.find((d) => d.id === id)?.name ?? "Unknown Domain";

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-6">
      <div className="max-w-5xl mx-auto">
        <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4 mb-6">
          <div>
            <h1 className="text-2xl font-bold">VoiceTranslate AI</h1>
            <p className="text-sm text-slate-400">
              {user?.full_name} ·{" "}
              <span className="uppercase text-indigo-400 font-medium">{user?.role}</span>
            </p>
          </div>
          <div className="flex items-center gap-3">
            {user?.role === "admin" && (
              <Link
                to="/admin/glossary"
                className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm font-medium"
              >
                Manage Datasets
              </Link>
            )}
            <button
              onClick={logout}
              className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm"
            >
              Logout
            </button>
          </div>
        </header>

        {error && (
          <div className="mb-6 p-3 rounded-lg bg-red-950/60 border border-red-700 text-red-200 text-sm">
            {error}
          </div>
        )}

        {/* Teacher / Admin: Create Classroom */}
        {(user?.role === "teacher" || user?.role === "admin") && (
          <section className="mb-8 bg-slate-900 border border-slate-800 rounded-xl p-5">
            <h2 className="text-lg font-semibold mb-4">Create New Classroom</h2>
            <form
              onSubmit={handleCreateClassroom}
              className="grid grid-cols-1 md:grid-cols-4 gap-3"
            >
              <input
                type="text"
                required
                minLength={3}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Lecture Title (e.g. Neural Networks 101)"
                className="md:col-span-2 px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-sm"
              />
              <select
                value={domainId}
                onChange={(e) => setDomainId(e.target.value)}
                className="px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-sm"
              >
                {domains.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
              <div className="flex gap-2">
                <select
                  value={sourceLang}
                  onChange={(e) => setSourceLang(e.target.value)}
                  className="flex-1 px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-sm"
                >
                  {LANGUAGES.map((l) => (
                    <option key={l.code} value={l.code}>
                      {l.code.toUpperCase()}
                    </option>
                  ))}
                </select>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm font-medium"
                >
                  Create
                </button>
              </div>
            </form>
          </section>
        )}

        {/* Student: Join Classroom */}
        {user?.role === "student" && (
          <section className="mb-8 bg-slate-900 border border-slate-800 rounded-xl p-5">
            <h2 className="text-lg font-semibold mb-4">Join a Classroom</h2>
            <form
              onSubmit={handleJoinClassroom}
              className="grid grid-cols-1 md:grid-cols-3 gap-3"
            >
              <input
                type="text"
                required
                value={roomCode}
                onChange={(e) => setRoomCode(e.target.value.toUpperCase())}
                placeholder="6-Character Room Code (e.g. P7SMQL)"
                className="px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-sm uppercase tracking-wider"
              />
              <select
                value={targetLang}
                onChange={(e) => setTargetLang(e.target.value)}
                className="px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-sm"
              >
                {LANGUAGES.map((l) => (
                  <option key={l.code} value={l.code}>
                    Subtitle Language: {l.label}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm font-medium"
              >
                Join Room
              </button>
            </form>
          </section>
        )}

        {/* Classroom List */}
        <section>
          <h2 className="text-lg font-semibold mb-3">Your Classrooms</h2>
          {classrooms.length === 0 ? (
            <p className="text-sm text-slate-500">No classrooms yet.</p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {classrooms.map((room) => (
                <div
                  key={room.id}
                  className="bg-slate-900 border border-slate-800 rounded-xl p-4 flex flex-col justify-between gap-3"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <h3 className="font-semibold">{room.title}</h3>
                      <span
                        className={`text-xs px-2 py-0.5 rounded-full uppercase font-medium ${
                          room.status === "live"
                            ? "bg-emerald-950 text-emerald-300 border border-emerald-700"
                            : room.status === "ended"
                            ? "bg-slate-800 text-slate-400"
                            : "bg-amber-950 text-amber-300 border border-amber-700"
                        }`}
                      >
                        {room.status}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400">
                      Domain: {domainName(room.domain_id)} · Source:{" "}
                      {room.source_language.toUpperCase()} · Code:{" "}
                      <span className="font-mono text-slate-200">{room.room_code}</span>
                    </p>
                  </div>
                  <Link
                    to={`/classroom/${room.id}`}
                    className="text-center py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm font-medium"
                  >
                    {user?.role === "student" ? "Enter Classroom" : "Open Console"}
                  </Link>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}