import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Check,
  Copy,
  FileText,
  MessageSquare,
  Mic,
  MicOff,
  RefreshCw,
  Send,
  Volume2,
  VolumeX,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import {
  apiFetch,
  getClassroomSummary,
  getToken,
  WS_BASE,
  type Classroom,
  type ClassroomSummary,
} from "../services/api";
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

const BCP47_MAP: Record<string, string> = {
  en: "en-IN",
  hi: "hi-IN",
  kn: "kn-IN",
  ta: "ta-IN",
  te: "te-IN",
  ml: "ml-IN",
  mr: "mr-IN",
  bn: "bn-IN",
  gu: "gu-IN",
  pa: "pa-IN",
  ur: "ur-IN",
};

function toBcp47(lang?: string): string {
  if (!lang) return "en-IN";
  const key = lang.toLowerCase().trim();
  return BCP47_MAP[key] || key;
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

  // Teacher controls & live speech feedback
  const [micActive, setMicActive] = useState(false);
  const [micLevel, setMicLevel] = useState(0);
  const [liveCaption, setLiveCaption] = useState("");
  const [captureMode, setCaptureMode] = useState<"instant" | "whisper">("instant");
  const [textInput, setTextInput] = useState("");

  // Student controls (TTS ON by default)
  const [ttsEnabled, setTtsEnabled] = useState(true);

  // Summary tab state
  const [activeTab, setActiveTab] = useState<"feed" | "summary">("feed");
  const [summaryData, setSummaryData] = useState<ClassroomSummary | null>(null);
  const [loadingSummary, setLoadingSummary] = useState(false);
  const [copiedSummary, setCopiedSummary] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const streamerRef = useRef<MicAudioStreamer | null>(null);
  const recognitionRef = useRef<any>(null);
  const micActiveRef = useRef(false);
  const liveCaptionRef = useRef("");
  const pauseCommitTimerRef = useRef<number | null>(null);
  const ttsEnabledRef = useRef(ttsEnabled);
  ttsEnabledRef.current = ttsEnabled;

  const isHost =
    classroom !== null &&
    (user?.id === classroom.host_id || user?.role === "admin");

  const speakTranslated = useCallback((text: string, lang?: string) => {
    if (!ttsEnabledRef.current || !text.trim() || !("speechSynthesis" in window)) return;
    const utterance = new SpeechSynthesisUtterance(text);
    const targetBcp = toBcp47(lang);
    utterance.lang = targetBcp;
    utterance.rate = 1.08;

    const voices = window.speechSynthesis.getVoices();
    const exactVoice =
      voices.find((v) => v.lang.toLowerCase() === targetBcp.toLowerCase()) ||
      voices.find((v) =>
        v.lang.toLowerCase().startsWith((lang || "").toLowerCase().slice(0, 2))
      );
    if (exactVoice) {
      utterance.voice = exactVoice;
    }

    if (window.speechSynthesis.paused) {
      window.speechSynthesis.resume();
    }
    window.speechSynthesis.speak(utterance);
  }, []);

  useEffect(() => {
    if ("speechSynthesis" in window) {
      window.speechSynthesis.getVoices();
      window.speechSynthesis.onvoiceschanged = () => {
        window.speechSynthesis.getVoices();
      };
    }
  }, []);

  const loadSummary = useCallback(async () => {
    if (!id) return;
    setLoadingSummary(true);
    try {
      const data = await getClassroomSummary(id);
      setSummaryData(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load session summary");
    } finally {
      setLoadingSummary(false);
    }
  }, [id]);

  useEffect(() => {
    if (!id) return;
    apiFetch<Classroom>(`/classrooms/${id}`)
      .then((room) => {
        setClassroom(room);
        if (room.status === "ended") {
          setActiveTab("summary");
          loadSummary();
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load room"));
  }, [id, loadSummary]);

  useEffect(() => {
    if (activeTab === "summary") {
      loadSummary();
    }
  }, [activeTab, loadSummary]);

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

          if (data.type === "subtitle" && data.translated_text) {
            speakTranslated(data.translated_text, data.target_lang);
          }
        } else if (data.type === "session_summary") {
          setClassroom((prev) => (prev ? { ...prev, status: "ended" } : prev));
          setActiveTab("summary");
          loadSummary();
        }
      } catch {
        // ignore non-JSON messages
      }
    };

    return () => {
      micActiveRef.current = false;
      recognitionRef.current?.stop();
      streamerRef.current?.stop();
      ws.close();
    };
  }, [id, classroom?.status, loadSummary, speakTranslated]);

  const sendTextOverWs = useCallback((text: string) => {
    const clean = text.trim();
    if (!clean || wsRef.current?.readyState !== WebSocket.OPEN) return;
    wsRef.current.send(JSON.stringify({ type: "text_input", text: clean }));
  }, []);

  const stopAllMicCapture = useCallback(() => {
    micActiveRef.current = false;
    setMicActive(false);
    setMicLevel(0);

    if (pauseCommitTimerRef.current) {
      window.clearTimeout(pauseCommitTimerRef.current);
      pauseCommitTimerRef.current = null;
    }

    if (liveCaptionRef.current.trim()) {
      sendTextOverWs(liveCaptionRef.current);
      liveCaptionRef.current = "";
      setLiveCaption("");
    }

    if (recognitionRef.current) {
      try {
        recognitionRef.current.onend = null;
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
      recognitionRef.current = null;
    }

    if (streamerRef.current) {
      streamerRef.current.stop();
      streamerRef.current = null;
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: "flush" }));
      }
    }
  }, [sendTextOverWs]);

  const startFallbackWhisperMic = useCallback(async () => {
    setCaptureMode("whisper");
    const streamer = new MicAudioStreamer();
    streamerRef.current = streamer;
    await streamer.start(
      (pcmBuffer) => {
        if (wsRef.current?.readyState === WebSocket.OPEN) {
          wsRef.current.send(pcmBuffer);
        }
      },
      (lvl) => setMicLevel(lvl)
    );
  }, []);

  const startInstantSpeechRecognition = useCallback(async () => {
    const win = window as unknown as {
      SpeechRecognition?: new () => any;
      webkitSpeechRecognition?: new () => any;
    };
    const SpeechRecognitionCtor = win.SpeechRecognition || win.webkitSpeechRecognition;

    // Also start lightweight audio level monitor so user sees live mic bar
    try {
      const levelStreamer = new MicAudioStreamer();
      streamerRef.current = levelStreamer;
      await levelStreamer.start(
        (pcmBuffer) => {
          // Only stream PCM to backend if browser SpeechRecognition isn't available
          if (!SpeechRecognitionCtor && wsRef.current?.readyState === WebSocket.OPEN) {
            wsRef.current.send(pcmBuffer);
          }
        },
        (lvl) => setMicLevel(lvl)
      );
    } catch (err) {
      throw new Error(
        err instanceof Error
          ? err.message
          : "Microphone access blocked. Allow mic permission in the browser address bar."
      );
    }

    if (!SpeechRecognitionCtor) {
      setCaptureMode("whisper");
      return;
    }

    setCaptureMode("instant");
    const recognition = new SpeechRecognitionCtor();
    recognition.lang = toBcp47(classroom?.source_language || "en");
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;

    recognition.onresult = (event: any) => {
      let finalChunk = "";
      let interimChunk = "";

      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0]?.transcript || "";
        if (event.results[i].isFinal) {
          finalChunk += transcript + " ";
        } else {
          interimChunk += transcript;
        }
      }

      if (finalChunk.trim()) {
        if (pauseCommitTimerRef.current) {
          window.clearTimeout(pauseCommitTimerRef.current);
          pauseCommitTimerRef.current = null;
        }
        liveCaptionRef.current = "";
        setLiveCaption("");
        sendTextOverWs(finalChunk.trim());
      } else if (interimChunk.trim()) {
        const cleanInterim = interimChunk.trim();
        liveCaptionRef.current = cleanInterim;
        setLiveCaption(cleanInterim);

        // If speaker pauses 750ms mid-stream, force-flush interim phrase immediately
        if (pauseCommitTimerRef.current) {
          window.clearTimeout(pauseCommitTimerRef.current);
        }
        pauseCommitTimerRef.current = window.setTimeout(() => {
          try {
            recognition.stop();
          } catch {
            // ignore
          }
        }, 750);
      }
    };

    recognition.onerror = async (event: any) => {
      if (event.error === "no-speech" || event.error === "aborted") {
        return;
      }
      if (event.error === "not-allowed") {
        setError("Microphone permission denied. Click the lock icon in the URL bar and allow Microphone.");
        stopAllMicCapture();
        return;
      }
      // On network/service error, switch seamlessly to backend Whisper PCM streaming
      recognitionRef.current = null;
      streamerRef.current?.stop();
      await startFallbackWhisperMic();
    };

    recognition.onend = () => {
      // Flush any uncommitted interim caption when recognition cycle finishes
      if (liveCaptionRef.current.trim()) {
        sendTextOverWs(liveCaptionRef.current);
        liveCaptionRef.current = "";
        setLiveCaption("");
      }
      if (micActiveRef.current && recognitionRef.current) {
        try {
          recognition.start();
        } catch {
          // ignore rapid restart race
        }
      }
    };

    recognitionRef.current = recognition;
    recognition.start();
  }, [classroom?.source_language, sendTextOverWs, startFallbackWhisperMic, stopAllMicCapture]);

  const toggleMic = async () => {
    setError(null);
    if (micActive) {
      stopAllMicCapture();
      return;
    }

    try {
      micActiveRef.current = true;
      setMicActive(true);
      await startInstantSpeechRecognition();
    } catch (err) {
      micActiveRef.current = false;
      setMicActive(false);
      setError(err instanceof Error ? err.message : "Failed to start microphone");
    }
  };

  const handleRoomAction = async (action: "start" | "stop") => {
    if (!id) return;
    try {
      if (action === "stop" && micActive) {
        stopAllMicCapture();
      }
      const updated = await apiFetch<Classroom>(`/classrooms/${id}/${action}`, {
        method: "POST",
      });
      setClassroom(updated);
      if (action === "stop") {
        setActiveTab("summary");
        await loadSummary();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to ${action} room`);
    }
  };

  const handleSendText = (e: React.FormEvent) => {
    e.preventDefault();
    if (!textInput.trim() || wsRef.current?.readyState !== WebSocket.OPEN) return;
    sendTextOverWs(textInput.trim());
    setTextInput("");
  };

  const handleCopySummary = () => {
    if (!summaryData || summaryData.bullets.length === 0) return;
    const lines = [
      `${classroom?.title || "Lecture"} - Session Summary`,
      ...summaryData.bullets.map((b, i) => `${i + 1}. ${b}`),
    ];
    if (summaryData.key_terms.length > 0) {
      lines.push("", `Key Terms: ${summaryData.key_terms.join(", ")}`);
    }
    navigator.clipboard.writeText(lines.join("\n"));
    setCopiedSummary(true);
    setTimeout(() => setCopiedSummary(false), 2000);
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
              &larr; Back to Dashboard
            </Link>
            <h1 className="text-2xl font-bold text-white mt-1">{classroom.title}</h1>
            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400 mt-1">
              <span>
                Room Code:{" "}
                <strong className="text-indigo-300 font-mono">{classroom.room_code}</strong>
              </span>
              <span>Source: {classroom.source_language.toUpperCase()}</span>
              <span
                className={`px-2 py-0.5 rounded-full font-medium uppercase ${
                  classroom.status === "live"
                    ? "bg-emerald-950 text-emerald-300 border border-emerald-800"
                    : classroom.status === "ended"
                    ? "bg-slate-800 text-slate-400"
                    : "bg-amber-950 text-amber-300 border border-amber-800"
                }`}
              >
                {classroom.status}
              </span>
              {classroom.status !== "ended" && (
                <span
                  className={
                    wsStatus === "connected" ? "text-emerald-400" : "text-amber-400"
                  }
                >
                  WS: {wsStatus}
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            {isHost && classroom.status === "idle" && (
              <button
                onClick={() => handleRoomAction("start")}
                className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-sm font-medium text-white"
              >
                Start Session
              </button>
            )}
            {isHost && classroom.status === "live" && (
              <button
                onClick={() => handleRoomAction("stop")}
                className="px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-500 text-sm font-medium text-white"
              >
                Stop Session
              </button>
            )}
            {!isHost && (
              <button
                onClick={() => {
                  const next = !ttsEnabled;
                  setTtsEnabled(next);
                  if (next && "speechSynthesis" in window) {
                    window.speechSynthesis.resume();
                  } else if (!next && "speechSynthesis" in window) {
                    window.speechSynthesis.cancel();
                  }
                }}
                className={`flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium border ${
                  ttsEnabled
                    ? "bg-indigo-600 border-indigo-500 text-white"
                    : "bg-slate-900 border-slate-700 text-slate-300 hover:bg-slate-800"
                }`}
              >
                {ttsEnabled ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
                {ttsEnabled ? "Voice On" : "Voice Off"}
              </button>
            )}
          </div>
        </header>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-950/60 border border-red-800 text-sm text-red-300">
            {error}
          </div>
        )}

        {/* Teacher Live Controls */}
        {isHost && classroom.status === "live" && (
          <section className="mb-6 bg-slate-900/80 border border-slate-800 rounded-xl p-4 space-y-3">
            <div className="flex flex-col sm:flex-row gap-3">
              <button
                type="button"
                onClick={toggleMic}
                className={`flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  micActive
                    ? "bg-rose-600 hover:bg-rose-500 text-white"
                    : "bg-indigo-600 hover:bg-indigo-500 text-white"
                }`}
              >
                {micActive ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
                {micActive ? "Stop Mic" : "Start Mic"}
              </button>

              <form onSubmit={handleSendText} className="flex-1 flex gap-2">
                <input
                  type="text"
                  value={textInput}
                  onChange={(e) => setTextInput(e.target.value)}
                  placeholder="Type a sentence to broadcast and translate..."
                  className="flex-1 rounded-lg bg-slate-950 border border-slate-700 px-3.5 py-2 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500"
                />
                <button
                  type="submit"
                  disabled={!textInput.trim()}
                  className="flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-sm font-medium text-slate-100"
                >
                  <Send className="w-4 h-4" />
                  Send
                </button>
              </form>
            </div>

            {/* Live Mic Level & Instant Speech-to-Text Preview */}
            {micActive && (
              <div className="pt-2 border-t border-slate-800/80 space-y-2">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span className="flex items-center gap-2">
                    <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                    Listening ({captureMode === "instant" ? "Real-Time Speech" : "Whisper Fallback"})
                  </span>
                  <div className="w-32 h-2 bg-slate-950 rounded-full overflow-hidden border border-slate-800">
                    <div
                      className="h-full bg-emerald-500 transition-all duration-75"
                      style={{ width: `${Math.max(6, micLevel)}%` }}
                    />
                  </div>
                </div>

                <div className="min-h-[2.75rem] rounded-lg bg-slate-950/90 border border-indigo-500/40 px-3.5 py-2 text-sm text-indigo-200 flex items-center">
                  {liveCaption ? (
                    <span>{liveCaption}</span>
                  ) : (
                    <span className="text-slate-500 italic">
                      Speak now â€” words appear here immediately as you talk...
                    </span>
                  )}
                </div>
              </div>
            )}
          </section>
        )}

        {/* Tab Navigation Bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 mb-5">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setActiveTab("feed")}
              className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                activeTab === "feed"
                  ? "border-indigo-500 text-indigo-400"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              <MessageSquare className="w-4 h-4" />
              <span>Live Feed ({feed.length})</span>
            </button>

            <button
              type="button"
              onClick={() => setActiveTab("summary")}
              className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
                activeTab === "summary"
                  ? "border-indigo-500 text-indigo-400"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              <FileText className="w-4 h-4" />
              <span>Session Summary</span>
              {summaryData && summaryData.key_terms.length > 0 && (
                <span className="text-xs px-1.5 py-0.5 rounded-full bg-indigo-950 text-indigo-300 border border-indigo-800">
                  {summaryData.key_terms.length}
                </span>
              )}
            </button>
          </div>

          {activeTab === "summary" && (
            <div className="flex items-center gap-2 pb-1">
              <button
                type="button"
                onClick={loadSummary}
                disabled={loadingSummary}
                className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${loadingSummary ? "animate-spin" : ""}`} />
                {loadingSummary ? "Summarizing..." : "Refresh Summary"}
              </button>

              {summaryData && summaryData.bullets.length > 0 && (
                <button
                  type="button"
                  onClick={handleCopySummary}
                  className="flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white"
                >
                  {copiedSummary ? (
                    <>
                      <Check className="w-3.5 h-3.5" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="w-3.5 h-3.5" />
                      Copy Notes
                    </>
                  )}
                </button>
              )}
            </div>
          )}
        </div>

        {/* Tab 1: Live Feed */}
        {activeTab === "feed" && (
          <section className="space-y-3">
            {feed.length === 0 ? (
              <div className="text-center text-sm text-slate-500 py-12 border border-dashed border-slate-800 rounded-xl">
                {classroom.status === "idle"
                  ? "Click Start Session to begin live transcription and translation."
                  : classroom.status === "ended"
                  ? "This session has ended. Switch to the Session Summary tab to review key notes."
                  : "Waiting for speech or text input..."}
              </div>
            ) : (
              feed.map((item) => (
                <div
                  key={item.id}
                  className="bg-slate-900/70 border border-slate-800 rounded-xl p-4 space-y-2"
                >
                  {item.translated_text && (
                    <p className="text-base font-medium text-white leading-relaxed">
                      {item.translated_text}
                    </p>
                  )}
                  <p
                    className={
                      item.translated_text
                        ? "text-xs text-slate-400"
                        : "text-sm text-slate-200"
                    }
                  >
                    {item.original_text}
                  </p>
                  {item.matched_terms && item.matched_terms.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {item.matched_terms.map((t, idx) => (
                        <span
                          key={`${t.source}-${idx}`}
                          className="text-[11px] px-2 py-0.5 rounded bg-indigo-950 text-indigo-300 border border-indigo-800/70"
                        >
                          {t.source}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}
          </section>
        )}

        {/* Tab 2: Session Summary */}
        {activeTab === "summary" && (
          <section className="bg-slate-900/70 border border-slate-800 rounded-xl p-6 space-y-5">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-lg font-semibold text-white">Lecture Summary</h2>
                <p className="text-xs text-slate-400">
                  {summaryData
                    ? `Distilled from ${summaryData.utterance_count} spoken segments`
                    : "Key takeaways and preserved domain terminology"}
                </p>
              </div>
              <span className="text-xs px-2.5 py-1 rounded-full bg-slate-800 text-slate-300 uppercase">
                {classroom.status}
              </span>
            </div>

            {loadingSummary ? (
              <div className="text-sm text-slate-400 py-8 text-center">
                Generating domain-weighted summary...
              </div>
            ) : !summaryData || summaryData.bullets.length === 0 ? (
              <div className="text-sm text-slate-400 py-8 text-center border border-dashed border-slate-800 rounded-lg">
                No substantial lecture points recorded yet. Speak or send a few sentences in the Live Feed and click Refresh Summary.
              </div>
            ) : (
              <>
                <ul className="space-y-3">
                  {summaryData.bullets.map((bullet, idx) => (
                    <li
                      key={idx}
                      className="flex items-start gap-3 text-sm text-slate-200 bg-slate-950/60 border border-slate-800/80 rounded-lg p-3.5 leading-relaxed"
                    >
                      <span className="text-indigo-400 font-bold mt-0.5">{idx + 1}.</span>
                      <span>{bullet}</span>
                    </li>
                  ))}
                </ul>

                {summaryData.key_terms.length > 0 && (
                  <div className="pt-4 border-t border-slate-800">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2.5">
                      Key Technical Concepts Covered (Preserved)
                    </h3>
                    <div className="flex flex-wrap gap-2">
                      {summaryData.key_terms.map((term) => (
                        <span
                          key={term}
                          className="text-xs px-2.5 py-1 rounded-md bg-indigo-950/80 text-indigo-300 border border-indigo-800/70"
                        >
                          {term}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
