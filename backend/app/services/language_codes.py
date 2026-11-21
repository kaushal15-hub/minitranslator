ISO_TO_NLLB: dict[str, str] = {
    "en": "eng_Latn",
    "hi": "hin_Deva",
    "kn": "kan_Knda",
    "ta": "tam_Taml",
    "te": "tel_Telu",
    "ml": "mal_Mlym",
    "mr": "mar_Deva",
    "bn": "ben_Beng",
    "gu": "guj_Gujr",
    "pa": "pan_Guru",
    "ur": "urd_Arab",
    "es": "spa_Latn",
    "fr": "fra_Latn",
    "de": "deu_Latn",
    "ja": "jpn_Jpan",
    "ko": "kor_Hang",
    "zh": "zho_Hans",
    "ar": "arb_Arab",
}


def to_nllb_code(iso_code: str) -> str:
    code = iso_code.lower().strip()
    if code not in ISO_TO_NLLB:
        raise ValueError(
            f"Unsupported language code '{iso_code}'. Supported: {', '.join(sorted(ISO_TO_NLLB))}"
        )
    return ISO_TO_NLLB[code]
