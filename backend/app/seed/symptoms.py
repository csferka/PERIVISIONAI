"""The symptom catalogue shown on the Shikoyat screen.

The design says "16 symptoms" but names 20 (15 in the weight table + 5 red-flag
conditions). Agreed resolution: 20 rows. The top section "Shoshilinch belgilar" holds the
four standalone red flags; "Koʻrish buzilishi" is a normal row whose combination with
"Bosh ogʻrigʻi" is the preeclampsia red flag (a rule in the engine config, not a row flag).

Weights come from design §7 stage 2. Two values are NOT in the design and are marked
ASSUMPTION for the clinical lead to confirm:
  - koʻrish_buzilishi alone: 2 (same group as headache)
  - red-flag symptoms outside their week window: 3 (contractions at >= 37 weeks,
    "no movement" before week 24)
"""

from decimal import Decimal
from typing import TypedDict


class SymptomSeed(TypedDict):
    code: str
    label_uz: str
    emoji: str
    weight: Decimal
    is_red_flag: bool
    min_week: int | None
    max_week: int | None


def _s(
    code: str,
    label: str,
    emoji: str,
    weight: str,
    *,
    red_flag: bool = False,
    min_week: int | None = None,
    max_week: int | None = None,
) -> SymptomSeed:
    return {
        "code": code,
        "label_uz": label,
        "emoji": emoji,
        "weight": Decimal(weight),
        "is_red_flag": red_flag,
        "min_week": min_week,
        "max_week": max_week,
    }


SYMPTOMS: list[SymptomSeed] = [
    # --- Shoshilinch belgilar (standalone red flags, design §7 stage 1) ---
    _s("qon_ketishi", "Qon ketishi", "🩸", "3", red_flag=True),
    _s("tolgoq_tutishi", "Toʻlgʻoq tutishi", "⏱️", "3", red_flag=True, max_week=36),  # < 37
    _s("suv_ketishi", "Suv ketishi", "💧", "3", red_flag=True),
    _s("harakat_yoqligi", "Bola harakati sezilmayapti", "👶", "3", red_flag=True, min_week=24),
    # --- weight 3 ---
    _s("oyoq_shishi", "Oyoqlarda shish", "🦶", "3"),
    _s("nafas_qisishi", "Nafas qisishi", "😮‍💨", "3"),
    # --- weight 2 ---
    _s("bosh_ogrigi", "Bosh ogʻrigʻi", "🤕", "2"),
    _s("korish_buzilishi", "Koʻrish buzilishi", "👁️", "2"),  # ASSUMPTION: weight not in design
    _s("bosh_aylanishi", "Bosh aylanishi", "😵‍💫", "2"),
    _s("yurak_urishi", "Yurak urishini sezish", "💓", "2"),
    # --- weight 1 ---
    _s("bel_ogrigi", "Bel ogʻrigʻi", "🧍‍♀️", "1"),
    _s("tez_siyish", "Tez-tez siyish", "🚻", "1"),
    _s("uyqu_buzilishi", "Uyqu buzilishi", "😴", "1"),
    # --- weight 0.5 ---
    _s("kongil_aynishi", "Koʻngil aynishi", "🤢", "0.5"),
    _s("jigildon", "Jigʻildon qaynashi", "🔥", "0.5"),
    _s("qabziyat", "Qabziyat", "😣", "0.5"),
    _s("ishtaha", "Ishtaha buzilishi", "🍽️", "0.5"),
    _s("terlash", "Terlash", "💦", "0.5"),
    _s("kokrak_ogrigi", "Koʻkrak ogʻrigʻi", "💢", "0.5"),
    _s("charchash", "Charchash", "🥱", "0.5"),
]

WEIGHT_BY_CODE = {s["code"]: s["weight"] for s in SYMPTOMS}
