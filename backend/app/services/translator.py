import os

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

from dataclasses import dataclass

import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

from app.services.glossary_matcher import DomainGlossaryMatcher
from app.services.language_codes import to_nllb_code


@dataclass(frozen=True)
class TranslationOutput:
    original_text: str
    translated_text: str
    source_lang: str
    target_lang: str
    matched_terms: list[dict[str, str]]


class DomainTranslatorService:
    """NLLB-200 translation engine with domain glossary enforcement."""

    def __init__(
        self,
        model_name: str = "facebook/nllb-200-distilled-600M",
        device: str | None = None,
    ) -> None:
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_name).to(self.device)
        self.model.eval()

    def translate(
        self,
        text: str,
        source_lang: str,
        target_lang: str,
        glossary: DomainGlossaryMatcher | None = None,
    ) -> TranslationOutput:
        clean_text = text.strip()
        src_iso = source_lang.lower().strip()
        tgt_iso = target_lang.lower().strip()

        if not clean_text:
            return TranslationOutput(
                original_text="",
                translated_text="",
                source_lang=src_iso,
                target_lang=tgt_iso,
                matched_terms=[],
            )

        matched_terms = glossary.find_matches(clean_text) if glossary else []

        if src_iso == tgt_iso:
            return TranslationOutput(
                original_text=clean_text,
                translated_text=clean_text,
                source_lang=src_iso,
                target_lang=tgt_iso,
                matched_terms=matched_terms,
            )

        masked_text, placeholders = glossary.mask_terms(clean_text) if glossary else (clean_text, {})

        src_nllb = to_nllb_code(src_iso)
        tgt_nllb = to_nllb_code(tgt_iso)

        self.tokenizer.src_lang = src_nllb
        inputs = self.tokenizer(
            masked_text,
            return_tensors="pt",
            truncation=True,
            max_length=256,
        ).to(self.device)

        forced_bos_id = self.tokenizer.convert_tokens_to_ids(tgt_nllb)

        with torch.no_grad():
            generated_tokens = self.model.generate(
                **inputs,
                forced_bos_token_id=forced_bos_id,
                max_new_tokens=256,
                num_beams=1,
            )

        raw_translation = self.tokenizer.batch_decode(
            generated_tokens,
            skip_special_tokens=True,
        )[0].strip()

        final_translation = (
            DomainGlossaryMatcher.restore_terms(raw_translation, placeholders)
            if placeholders
            else raw_translation
        )

        return TranslationOutput(
            original_text=clean_text,
            translated_text=final_translation,
            source_lang=src_iso,
            target_lang=tgt_iso,
            matched_terms=matched_terms,
        )
