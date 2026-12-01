import math
import re
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Set

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "when", "at",
    "by", "for", "with", "about", "against", "between", "into", "through",
    "during", "before", "after", "above", "below", "to", "from", "up", "down",
    "in", "out", "on", "off", "over", "under", "again", "further", "once",
    "here", "there", "where", "why", "how", "all", "any", "both", "each",
    "few", "more", "most", "other", "some", "such", "no", "nor", "not", "only",
    "own", "same", "so", "than", "too", "very", "can", "will", "just", "should",
    "now", "i", "you", "he", "she", "it", "we", "they", "me", "him", "her",
    "us", "them", "my", "your", "his", "its", "our", "their", "this", "that",
    "these", "those", "am", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "doing", "okay", "ok", "right",
    "well", "um", "uh", "like", "basically", "actually", "going"
}

FILLER_PATTERNS = re.compile(
    r"^(hello|hi|good morning|good afternoon|can you hear me|am i audible|"
    r"is my screen visible|let's start|let us start|thank you|any doubts|"
    r"any questions|okay|ok|yes|no|alright)[\s\.\!\?]*$",
    flags=re.IGNORECASE,
)


class SessionSummarizer:
    def __init__(self) -> None:
        self._utterances: Dict[str, List[str]] = defaultdict(list)
        self._terms: Dict[str, Set[str]] = defaultdict(set)

    def add_utterance(
        self,
        classroom_id: str,
        text: str,
        matched_terms: Optional[List[Dict[str, str]]] = None,
    ) -> None:
        cleaned = " ".join(text.strip().split())
        if not cleaned:
            return
        self._utterances[classroom_id].append(cleaned)
        if matched_terms:
            for item in matched_terms:
                src = item.get("source", "").strip()
                if src:
                    self._terms[classroom_id].add(src)

    def clear(self, classroom_id: str) -> None:
        self._utterances.pop(classroom_id, None)
        self._terms.pop(classroom_id, None)

    def generate_summary(self, classroom_id: str, max_bullets: int = 5) -> Dict:
        raw_sentences = self._utterances.get(classroom_id, [])
        key_terms = sorted(self._terms.get(classroom_id, set()), key=str.lower)

        candidates = [
            s for s in raw_sentences
            if len(s.split()) >= 4 and not FILLER_PATTERNS.match(s)
        ]

        if not candidates:
            return {
                "bullets": [],
                "key_terms": key_terms,
                "utterance_count": len(raw_sentences),
                "summary_text": "",
            }

        if len(candidates) <= max_bullets:
            return {
                "bullets": candidates,
                "key_terms": key_terms,
                "utterance_count": len(raw_sentences),
                "summary_text": "\n".join(f"- {s}" for s in candidates),
            }

        word_counts: Counter = Counter()
        tokenized_sentences: List[List[str]] = []
        for s in candidates:
            words = [
                w.lower()
                for w in re.findall(r"[A-Za-z0-9\-]+", s)
                if w.lower() not in STOPWORDS and len(w) > 2
            ]
            tokenized_sentences.append(words)
            word_counts.update(words)

        max_freq = max(word_counts.values(), default=1)
        norm_freq = {w: count / max_freq for w, count in word_counts.items()}
        lower_terms = [t.lower() for t in key_terms]

        scored: List[tuple[float, int, str]] = []
        total = len(candidates)

        for idx, sentence in enumerate(candidates):
            words = tokenized_sentences[idx]
            if not words:
                continue

            keyword_score = sum(norm_freq.get(w, 0.0) for w in words) / math.sqrt(len(words))
            s_lower = sentence.lower()
            term_hits = sum(1 for t in lower_terms if t in s_lower)
            term_score = term_hits * 1.5

            pos_ratio = idx / max(total - 1, 1)
            position_bonus = 0.25 if (pos_ratio <= 0.15 or pos_ratio >= 0.85) else 0.0

            scored.append((keyword_score + term_score + position_bonus, idx, sentence))

        top_selected = sorted(scored, key=lambda x: x[0], reverse=True)[:max_bullets]
        chronological = [s for _, _, s in sorted(top_selected, key=lambda x: x[1])]

        return {
            "bullets": chronological,
            "key_terms": key_terms,
            "utterance_count": len(raw_sentences),
            "summary_text": "\n".join(f"- {s}" for s in chronological),
        }


session_summarizer = SessionSummarizer()
