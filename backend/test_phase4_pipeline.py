import time

import numpy as np
from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.classroom import Domain
from app.services.asr import ASRService
from app.services.glossary_matcher import DomainGlossaryMatcher
from app.services.translator import DomainTranslatorService


def main() -> None:
    print("1. Loading ASR (Faster-Whisper + Silero VAD)...")
    t0 = time.perf_counter()
    asr = ASRService(model_size="small")
    print(f"   ASR ready on {asr.device} in {time.perf_counter() - t0:.2f}s")

    silence = np.zeros(16000, dtype=np.float32)
    res = asr.transcribe_array(silence, source_language="en")
    assert res.has_speech is False, "Silence should not trigger transcription."
    print("   Silero VAD silence gate: PASSED")

    print("2. Loading NLLB-200 translator...")
    t1 = time.perf_counter()
    translator = DomainTranslatorService()
    print(f"   Translator ready on {translator.device} in {time.perf_counter() - t1:.2f}s")

    print("3. Loading Technology glossary from PostgreSQL...")
    db = SessionLocal()
    try:
        tech_domain = db.scalar(select(Domain).where(Domain.slug == "technology"))
        if tech_domain:
            matcher = DomainGlossaryMatcher.from_db(db, tech_domain.id, "en", "hi")
        else:
            matcher = DomainGlossaryMatcher(
                {"gradient descent": "ग्रेडिएंट डिसेंट", "backpropagation": "बैकप्रोपेगेशन"}
            )
    finally:
        db.close()

    sample_sentence = "Today we will optimize the neural network using gradient descent and backpropagation."
    t2 = time.perf_counter()
    output = translator.translate(
        text=sample_sentence,
        source_lang="en",
        target_lang="hi",
        glossary=matcher,
    )
    elapsed_ms = (time.perf_counter() - t2) * 1000

    print("\n--- PHASE 4 RESULT ---")
    print(f"Original   : {output.original_text}")
    print(f"Translated : {output.translated_text}")
    print(f"Matched    : {output.matched_terms}")
    print(f"Latency    : {elapsed_ms:.1f} ms")


if __name__ == "__main__":
    main()
