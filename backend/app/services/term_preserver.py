import re
from typing import Iterable, Tuple, List, Dict


class TermPreserver:
    """
    Single-pass O(L) longest-match-first term masker.
    Protects domain terminology from being translated by NLLB-200 across all target languages.
    """

    def __init__(self, preserve_terms: Iterable[str]):
        # Sort longest-first so "convolutional neural network" matches before "neural network"
        cleaned = sorted(
            {t.strip() for t in preserve_terms if t and t.strip()},
            key=len,
            reverse=True,
        )
        self.terms = cleaned
        if cleaned:
            escaped = [re.escape(t) for t in cleaned]
            # Whole-word/phrase boundary matching, case-insensitive
            self._pattern = re.compile(
                r"(?<![A-Za-z0-9_])(" + "|".join(escaped) + r")(?![A-Za-z0-9_])",
                flags=re.IGNORECASE,
            )
            self._canonical_map = {t.lower(): t for t in cleaned}
        else:
            self._pattern = None
            self._canonical_map = {}

    def mask(self, text: str) -> Tuple[str, Dict[str, str], List[Dict[str, str]]]:
        """
        Replaces preserved terms with neutral placeholders before NLLB-200 inference.
        Returns: (masked_text, placeholder_map, matched_terms_metadata)
        """
        if not self._pattern or not text:
            return text, {}, []

        placeholder_map: Dict[str, str] = {}
        matched_meta: List[Dict[str, str]] = []
        counter = 0

        def _replacer(match: re.Match) -> str:
            nonlocal counter
            raw = match.group(0)
            canonical = self._canonical_map.get(raw.lower(), raw)
            token = f"__KEEP_{counter}__"
            counter += 1
            placeholder_map[token] = canonical
            matched_meta.append({"source": canonical, "target": canonical})
            return token

        masked = self._pattern.sub(_replacer, text)
        return masked, placeholder_map, matched_meta

    @staticmethod
    def unmask(translated_text: str, placeholder_map: Dict[str, str]) -> str:
        """Restores original English terms into the NLLB-200 output."""
        if not placeholder_map or not translated_text:
            return translated_text

        result = translated_text
        for token, original_term in placeholder_map.items():
            # NLLB occasionally adds spaces around underscores (e.g., "__ KEEP_0 __")
            idx = token.replace("__KEEP_", "").replace("__", "")
            fuzzy_token = re.compile(rf"__\s*KEEP\s*_\s*{idx}\s*__", flags=re.IGNORECASE)
            result = fuzzy_token.sub(original_term, result)
        return result
