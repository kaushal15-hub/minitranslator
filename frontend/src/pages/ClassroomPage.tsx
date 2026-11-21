import React, { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Mic, MicOff, Volume2, VolumeX, Send } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { apiFetch, getToken, WS_BASE, type Classroom } from "../services/api";
import { MicAudioStreamer } from "../utils/audioStreamer";

interface MatchedTerm {
  source: string;
  target: string;
}

interface FeedItem {
  id: string;
  original_text: string;
  translated_text?: string;
  matched_terms?: MatchedTerm[];
  target_lang?: string;
  timestamp: string;
}

export default function ClassroomPage() {
  const { id } = useParams<{ id: string }>();
  const { user } = useAuth();

  const [classroom, setClassroom] = useState<Classroom | null>(null);
  const [wsStatus, setWsStatus] = useState<"connecting" | "connected" | "disconnected">(
    "connecting"
  );
  const [feed, setFeed] = useState<FeedItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Teacher controls
  const [micActive, setMicActive] = useState(false);
  const [textInput, setTextInput] = useState("");

  // Student controls
  const [ttsEnabled, setTtsEnabled] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const streamerRef = useRef<MicAudioStreamer | null>(null);
  const ttsEnabledRef = useRef(ttsEnabled);
  ttsEnabledRef.current = ttsEnabled;

  const isHost =
    classroom !== null &&
    (user?.id === classroom.host_id || user?.role === "admin");

  useEffect(() => {
    if (!id) return;
    apiFetch<Classroom>(`/classrooms/${id}`)
      .then(setClassroom)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load room"));
  }, [id]);

  useEffect(() => {
    if (!id || !classroom || classroom.status === "ended") return;

    const token = getToken();
    if (!token) return;

    const ws = new WebSocket(`${WS_BASE}/ws/classrooms/${id}?token=${token}`);
    ws.binaryType = "arraybuffer";
    wsRef.current = ws;

    ws.onopen = () => setWsStatus("connected");
    ws.onclose = () => setWsStatus("disconnected");
    ws.onerror = () => setError("WebSocket connection error.");

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data as string);
        if (data.type === "transcript" || data.type === "subtitle") {
          const item: FeedItem = {
            id: `${data.timestamp}-${Math.random()}`,
            original_text: data.original_text,
            translated_text: data.translated_text,
            matched_terms: data.matched_terms,
            target_lang: data.target_lang,
            timestamp: data.timestamp,
          };
          setFeed((prev) => [item, ...prev]);

          if (data.type === "subtitle" && ttsEnabledRef.current && data.translated_text) {
            const utterance = new SpeechSynthesisUtterance(data.translated_text);
            if (data.target_lang) utterance.lang = data.target_lang;
            window.speechSynthesis.speak(utterance);
          }
        }
      } catch {
        // ignore non-JSON messages
      }
    };

    return () => {
      streamerRef.current?.stop();
      ws.close();
    };
  }, [id, classroom?.status]);

  const handleRoomAction = async (action: "start" | "stop") => {
    if (!id) return;
    try {
      const updated = await apiFetch<Classroom>(`/classrooms/${id}/${action}`, {
        method: "POST",
      });
      setClassroom(updated);
      if (action === "stop" && micActive) {
        toggleMic();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to ${action} room`);
    }
  };

  const toggleMic = async () => {
    if (micActive) {
      streamerRef.current?.stop();
      setMicActive(false);
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: "flush" }));
      }
      return;
    }

    try {
      const streamer = new MicAudioStreamer();
      streamerRef.current = streamer;
      await streamer.start((pcmBuffer) => {
        if (wsRef.current?.readyState === WebSocket.OPEN) {
          wsRef.current.send(pcmBuffer);
        }
      });
      setMicActive(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Microphone permission denied");
    }
  };

  const handleSendText = (e: React.FormEvent) => {
    e.preventDefault();
    if (!textInput.trim() || wsRef.current?.readyState !== WebSocket.OPEN) return;
    wsRef.current.send(JSON.stringify({ type: "text_input", text: textInput.trim() }));
    setTextInput("");
  };

  if (!classroom) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-300 p-8">
        {error ? <p className="text-red-400">{error}</p> : "Loading classroom..."}
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-6">
      <div className="max-w-4xl mx-auto">
        <header className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4 mb-6">
          <div>
            <Link to="/dashboard" className="text-xs text-indigo-400 hover:underline">
              ← Back to Dashboard
            </Link>
            <h1 className="text-2xl font-bold mt-1">{classroom.title}</h1>
            <p className="text-xs text-slate-400 mt-0.5">
              Room Code:{" "}
              <span className="font-mono text-slate-100 bg-slate-800 px-2 py-0.5 rounded">
                {classroom.room_code}
              </span>{" "}
              · Status: <span className="uppercase">{classroom.status}</span> · Socket:{" "}
              <span
                className={
                  wsStatus === "connected" ? "text-emerald-400" : "text-amber-400"
                }
              >
                {wsStatus}
              </span>
            </p>
          </div>

          <div className="flex items-center gap-2">
            {isHost ? (
              <>
                {classroom.status === "idle" && (
                  <button
                    onClick={() => handleRoomAction("start")}
                    className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-sm font-medium"
                  >
                    Start Session
                  </button>
                )}
                {classroom.status !== "ended" && (
                  <button
                    onClick={() => handleRoomAction("stop")}
                    className="px-4 py-2 rounded-lg bg-red-600 hover:bg-red-500 text-sm font-medium"
                  >
                    End Session
                  </button>
                )}
              </>
            ) : (
              <button
                onClick={() => setTtsEnabled((v) => !v)}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium ${
                  ttsEnabled
                    ? "bg-indigo-600 text-white"
                    : "bg-slate-800 text-slate-300"
                }`}
              >
                {ttsEnabled ? <Volume2 size={16} /> : <VolumeX size={16} />}
                {ttsEnabled ? "TTS On" : "TTS Off"}
              </button>
            )}
          </div>
        </header>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-950/60 border border-red-700 text-red-200 text-sm">
            {error}
          </div>
        )}

        {/* Teacher Broadcast Controls */}
        {isHost && classroom.status !== "ended" && (
          <section className="mb-6 bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-sm text-slate-300">
                Live Microphone Stream (16kHz PCM16)
              </span>
              <button
                onClick={toggleMic}
                disabled={wsStatus !== "connected"}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium disabled:opacity-50 ${
                  micActive
                    ? "bg-red-600 hover:bg-red-500 text-white"
                    : "bg-indigo-600 hover:bg-indigo-500 text-white"
                }`}
              >
                {micActive ? <MicOff size={16} /> : <Mic size={16} />}
                {micActive ? "Stop Mic" : "Start Mic"}
              </button>
            </div>

            <form onSubmit={handleSendText} className="flex gap-2">
              <input
                type="text"
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
                placeholder="Or type a sentence directly to test real-time translation..."
                className="flex-1 px-3 py-2 rounded-lg bg-slate-800 border border-slate-700 text-sm"
              />
              <button
                type="submit"
                disabled={wsStatus !== "connected"}
                className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-sm font-medium"
              >
                <Send size={15} /> Send
              </button>
            </form>
          </section>
        )}

        {/* Live Feed */}
        <section className="space-y-3">
          {feed.length === 0 ? (
            <div className="bg-slate-900/50 border border-slate-800 rounded-xl p-8 text-center text-slate-500 text-sm">
              {isHost
                ? "Start speaking or send a test sentence to broadcast."
                : "Waiting for the teacher to speak..."}
            </div>
          ) : (
            feed.map((item) => (
              <div
                key={item.id}
                className="bg-slate-900 border border-slate-800 rounded-xl p-4"
              >
                {item.translated_text ? (
                  <>
                    <p className="text-lg font-medium text-white leading-relaxed">
                      {item.translated_text}
                    </p>
                    <p className="text-xs text-slate-400 mt-1">
                      Original: {item.original_text}
                    </p>
                    {item.matched_terms && item.matched_terms.length > 0 && (
                      <div className="flex flex-wrap gap-1.5 mt-2">
                        {item.matched_terms.map((t, idx) => (
                          <span
                            key={idx}
                            className="text-xs px-2 py-0.5 rounded bg-indigo-950 text-indigo-300 border border-indigo-800"
                          >
                            {t.source} → {t.target}
                          </span>
                        ))}
                      </div>
                    )}
                  </>
                ) : (
                  <p className="text-sm text-slate-200">{item.original_text}</p>
                )}
              </div>
            ))
          )}
        </section>
      </div>
    </div>
  );
}