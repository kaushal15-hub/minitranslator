import os
from pathlib import Path

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

from dataclasses import dataclass

import ctranslate2
import torch
from transformers import AutoTokenizer

from app.services.glossary_matcher import DomainGlossaryMatcher
from app.services.language_codes import to_nllb_code

BACKEND_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class TranslationOutput:
    original_text: str
    translated_text: str
    source_lang: str
    target_lang: str
    matched_terms: list[dict[str, str]]


class DomainTranslatorService:
    """Fast CTranslate2 NLLB-200 engine (INT8 on CPU) with glossary masking."""

    def __init__(
        self,
        model_name: str = "facebook/nllb-200-distilled-600M",
        ct2_dir: str | None = None,
        device: str | None = None,
    ) -> None:
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        compute_type = "float16" if self.device == "cuda" else "int8"

        ct2_path = Path(ct2_dir) if ct2_dir else (BACKEND_ROOT / "models_ct2" / "nllb-200-600M")
        if not ct2_path.exists():
            ctranslate2.converters.TransformersConverter(model_name).convert(
                str(ct2_path),
                quantization=compute_type,
                force=True,
            )

        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.translator = ctranslate2.Translator(
            str(ct2_path),
            device=self.device,
            compute_type=compute_type,
            inter_threads=2,
            intra_threads=max(2, (os.cpu_count() or 4) // 2),
        )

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
        source_ids = self.tokenizer.encode(masked_text, truncation=True, max_length=256)
        source_tokens = self.tokenizer.convert_ids_to_tokens(source_ids)

        results = self.translator.translate_batch(
            [source_tokens],
            target_prefix=[[tgt_nllb]],
            beam_size=1,
            max_decoding_length=256,
        )

        target_tokens = results[0].hypotheses[0]
        if target_tokens and target_tokens[0] == tgt_nllb:
            target_tokens = target_tokens[1:]

        target_ids = self.tokenizer.convert_tokens_to_ids(target_tokens)
        raw_translation = self.tokenizer.decode(
            target_ids,
            skip_special_tokens=True,
        ).strip()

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
