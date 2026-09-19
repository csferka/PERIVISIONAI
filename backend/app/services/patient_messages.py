"""Fixed Uzbek texts the mother sees after a report (design §6 Shikoyat result screen).

Rule-based and instant — she never waits on the LLM (design §10). These texts never name a
zone or a colour. TO REVIEW with the clinical lead before the demo.
"""

from dataclasses import dataclass

AMBULANCE_NUMBER = "103"


@dataclass(frozen=True)
class PatientMessage:
    urgent: bool
    title_uz: str
    message_uz: str
    instructions_uz: tuple[str, ...]


def urgent(doctor_phone: str | None) -> PatientMessage:
    """Only for a danger sign SHE tapped (bleeding, fluid leak, early contractions, no
    movement): it answers what she reported, not anything the system computed about her."""
    call_doctor = (
        f"Hoziroq shifokoringizga qoʻngʻiroq qiling: {doctor_phone}."
        if doctor_phone
        else "Hoziroq shifokoringizga qoʻngʻiroq qiling."
    )
    return PatientMessage(
        urgent=True,
        title_uz="Darhol yordam oling",
        message_uz="Siz belgilagan belgi shoshilinch koʻrikni talab qiladi. "
        "Shifokoringiz xabardor qilindi.",
        instructions_uz=(
            call_doctor,
            f"Javob boʻlmasa, {AMBULANCE_NUMBER} ga qoʻngʻiroq qiling yoki eng yaqin "
            "tugʻruqxonaga boring.",
        ),
    )


# One identical screen for EVERY report without a danger sign she tapped herself — Green,
# Yellow, and score/BP-based Red all look the same to her, so the screen reveals nothing
# about the zone. The doctor is alerted separately and calls her when needed.
RECEIVED = PatientMessage(
    urgent=False,
    title_uz="Shikoyatingiz yuborildi",
    message_uz="Rahmat. Shikoyatingiz shifokoringizga yetkazildi. Shifokoringiz uni koʻrib "
    "chiqadi va kerak boʻlsa siz bilan bogʻlanadi.",
    instructions_uz=(
        "Oʻzingizni yomonroq his qilsangiz yoki yangi belgi paydo boʻlsa, qayta xabar bering.",
    ),
)

# Body of the design's Yellow "advice push" (lands in Xabarlar, not on the result screen).
ADVICE_BODY = (
    "Dam oling, yetarlicha suyuqlik iching va holatingizni kuzatib boring. Belgilar kuchaysa "
    "yoki yangi belgi paydo boʻlsa, shifokoringizga xabar bering."
)

ADVICE_NOTIFICATION_TITLE = "Maslahat"

# After a Yellow/Red checkup (design §13 sequence B: "push advice in Uzbek").
CHECKUP_ADVICE_TITLE = "Koʻrik natijasi"
CHECKUP_ADVICE = (
    "Koʻrik natijalariga koʻra shifokoringiz sizni diqqat bilan kuzatadi. Uning "
    "tavsiyalariga amal qiling va oʻzingizni yomon his qilsangiz, darhol xabar bering."
)

# ---------------------------------------------------------------- doctor → mother messages

ACTION_TITLES = {
    "come_in": "Klinikaga keling",
    "repeat_test": "Tahlilni qayta topshiring",
    "rest": "Dam oling va kuzating",
}

# Default texts the doctor can edit before sending (design D7).
ACTION_DEFAULTS = {
    "come_in": "Iltimos, bugun klinikaga keling — sizni koʻrishim kerak.",
    "repeat_test": "Iltimos, tahlilni qayta topshiring va natijasini menga yuboring.",
    "rest": "Dam oling va holatingizni kuzatib boring. Belgilar kuchaysa, darhol xabar bering.",
}

APPOINTMENT_TITLE = "Qabulga taklif"

_MONTHS = (
    "yanvar", "fevral", "mart", "aprel", "may", "iyun",
    "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr",
)  # fmt: skip


def appointment_body(when_local) -> str:
    """`when_local` is an aware datetime already in clinic time."""
    return (
        f"Shifokoringiz sizni {when_local.day}-{_MONTHS[when_local.month - 1]} kuni soat "
        f"{when_local:%H:%M} da qabulga taklif qildi. Iltimos, tasdiqlang yoki rad eting."
    )
