"""OCR for PRINTED documents only (design §1, E4, §13 sequence C).

Handwriting is deliberately not trusted: a page is treated as printed only when Tesseract
reads enough words with high average confidence; anything else is stored as an image for
the doctor and no numbers are extracted. Extracted values are reference data — they never
move a zone.

OCR runs locally (Tesseract in the worker image): lab slips carry the patient's name and
are not sent to any external service.
"""

import io
import re
from dataclasses import dataclass
from typing import Any

# Printed-vs-handwritten decision. Tesseract gives high, consistent confidence on printed
# forms and low, scattered confidence on handwriting. Tuned conservatively: when unsure,
# the page is treated as handwritten (nothing extracted), never the other way round.
MIN_WORDS = 12
MIN_MEAN_CONFIDENCE = 65.0
LANGS = "rus+uzb+eng"


@dataclass(frozen=True)
class OcrWord:
    text: str
    confidence: float  # 0..100


def looks_printed(words: list[OcrWord]) -> bool:
    readable = [w for w in words if w.text.strip() and w.confidence >= 0]
    if len(readable) < MIN_WORDS:
        return False
    mean = sum(w.confidence for w in readable) / len(readable)
    return mean >= MIN_MEAN_CONFIDENCE


_NUMBER = r"(\d{1,3}(?:[.,]\d{1,2})?)"
_PATTERNS: dict[str, tuple[re.Pattern[str], str]] = {
    # key: (label pattern followed by a number within the same line, unit shown to doctor)
    "hemoglobin": (
        re.compile(
            r"(?:гемоглобин|hemoglobin|gemoglobin|\bhgb\b|\bhb\b)[^\d\n]{0,25}" + _NUMBER, re.I
        ),
        "g/L",
    ),
    "blood_glucose": (
        re.compile(r"(?:глюкоза|glucose|glyukoza|qand)[^\d\n]{0,25}" + _NUMBER, re.I),
        "mmol/L",
    ),
    "urine_protein": (
        re.compile(r"(?:белок|protein|oqsil)[^\d\n]{0,25}" + _NUMBER, re.I),
        "g/L",
    ),
}


def parse_values(text: str) -> dict[str, dict[str, Any]]:
    """Known lab values found in printed text: {key: {value, unit, source_line}}."""
    found: dict[str, dict[str, Any]] = {}
    for line in text.splitlines():
        for key, (pattern, unit) in _PATTERNS.items():
            if key in found:
                continue
            m = pattern.search(line)
            if m:
                found[key] = {
                    "value": float(m.group(1).replace(",", ".")),
                    "unit": unit,
                    "source_line": line.strip()[:120],
                }
    return found


def read_image(data: bytes) -> tuple[list[OcrWord], str]:
    """Run Tesseract. Imported lazily: only the worker image ships the binary."""
    import pytesseract
    from PIL import Image, ImageOps

    image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("L")
    raw = pytesseract.image_to_data(image, lang=LANGS, output_type=pytesseract.Output.DICT)
    words = [
        OcrWord(text=t, confidence=float(c))
        for t, c in zip(raw["text"], raw["conf"], strict=True)
        if str(t).strip()
    ]
    text = pytesseract.image_to_string(image, lang=LANGS)
    return words, text
