import re
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.classroom import Domain
from app.models.glossary import GlossaryTerm
from app.services.master_terms import get_preserved_terms_for_domain


class DomainGlossaryMatcher:
    """Fast in-memory terminology matcher and placeholder protector."""

    def __init__(self, term_map: dict[str, str]) -> None:
        self._term_map = term_map
        if term_map:
            sorted_terms = sorted(term_map.keys(), key=len, reverse=True)
            pattern = r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(t) for t in sorted_terms) + r")(?![A-Za-z0-9_])"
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
        domain = db.get(Domain, domain_id)
        merged = get_preserved_terms_for_domain(domain.slug if domain else None)

        preserved_rows = db.execute(
            select(GlossaryTerm.source_term_normalized, GlossaryTerm.target_term).where(
                GlossaryTerm.domain_id == domain_id,
                GlossaryTerm.source_lang == source_lang.lower().strip(),
            )
        ).all()
        for norm, target in preserved_rows:
            if norm == target.lower().strip():
                merged[norm] = target

        lang_rows = db.execute(
            select(GlossaryTerm.source_term_normalized, GlossaryTerm.target_term).where(
                GlossaryTerm.domain_id == domain_id,
                GlossaryTerm.source_lang == source_lang.lower().strip(),
                GlossaryTerm.target_lang == target_lang.lower().strip(),
            )
        ).all()
        for norm, target in lang_rows:
            merged[norm] = target

        return cls(merged)

    def find_matches(self, text: str) -> list[dict[str, str]]:
        if not self._regex or not text:
            return []
        seen: set[str] = set()
        matches: list[dict[str, str]] = []
        for match in self._regex.finditer(text):
            key = match.group(0).lower()
            if key not in seen:
                seen.add(key)
                matches.append({"source": self._term_map[key], "target": self._term_map[key]})
        return matches

    def mask_terms(self, text: str) -> tuple[str, dict[str, str]]:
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
        result = translated_text
        for token, target_term in placeholders.items():
            idx = token.replace("__TERM_", "").replace("__", "")
            fuzzy = re.compile(rf"__\s*TERM\s*_\s*{idx}\s*__", flags=re.IGNORECASE)
            result = fuzzy.sub(target_term, result)
        return result
