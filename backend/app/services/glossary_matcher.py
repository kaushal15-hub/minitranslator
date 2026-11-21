import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.glossary import GlossaryTerm


class DomainGlossaryMatcher:
    """Fast in-memory terminology matcher and placeholder protector."""

    def __init__(self, term_map: dict[str, str]) -> None:
        # term_map: {normalized_source_term: target_term}
        self._term_map = term_map
        if term_map:
            sorted_terms = sorted(term_map.keys(), key=len, reverse=True)
            pattern = r"\b(" + "|".join(re.escape(t) for t in sorted_terms) + r")\b"
            self._regex: re.Pattern[str] | None = re.compile(pattern, re.IGNORECASE)
        else:
            self._regex = None

    @classmethod
    def from_db(
        cls,
        db: Session,
        domain_id: UUID,
        source_lang: str,
        target_lang: str,
    ) -> "DomainGlossaryMatcher":
        rows = db.execute(
            select(GlossaryTerm.source_term_normalized, GlossaryTerm.target_term).where(
                GlossaryTerm.domain_id == domain_id,
                GlossaryTerm.source_lang == source_lang.lower().strip(),
                GlossaryTerm.target_lang == target_lang.lower().strip(),
            )
        ).all()
        return cls({norm: target for norm, target in rows})

    def find_matches(self, text: str) -> list[dict[str, str]]:
        if not self._regex or not text:
            return []
        seen: set[str] = set()
        matches: list[dict[str, str]] = []
        for match in self._regex.finditer(text):
            key = match.group(0).lower()
            if key not in seen:
                seen.add(key)
                matches.append({"source": match.group(0), "target": self._term_map[key]})
        return matches

    def mask_terms(self, text: str) -> tuple[str, dict[str, str]]:
        """Replace matched domain terms with numeric placeholders before MT."""
        if not self._regex or not text:
            return text, {}

        placeholders: dict[str, str] = {}
        counter = 0

        def _replacer(match: re.Match[str]) -> str:
            nonlocal counter
            token = f"__TERM_{counter}__"
            placeholders[token] = self._term_map[match.group(0).lower()]
            counter += 1
            return token

        masked = self._regex.sub(_replacer, text)
        return masked, placeholders

    @staticmethod
    def restore_terms(translated_text: str, placeholders: dict[str, str]) -> str:
        """Restore protected placeholders with exact domain target terms."""
        result = translated_text
        for token, target_term in placeholders.items():
            result = result.replace(token, target_term)
        return result