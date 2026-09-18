"""Health-condition options offered in the mother's onboarding (design M4).

Codes that the engine uses as multipliers (rules.yaml → multipliers.conditions) must appear
here with the same spelling; a test enforces it.
"""

from app.models.enums import HealthConditionKind

CATALOG: dict[HealthConditionKind, dict[str, str]] = {
    HealthConditionKind.CHRONIC: {
        "chronic_hypertension": "Surunkali yuqori qon bosimi",
        "diabetes": "Qandli diabet",
        "heart_disease": "Yurak kasalligi",
        "kidney_disease": "Buyrak kasalligi",
        "thyroid_disease": "Qalqonsimon bez kasalligi",
        "asthma": "Astma",
        "anemia": "Kamqonlik",
        "other": "Boshqa",
    },
    HealthConditionKind.PAST_COMPLICATION: {
        "previous_preeclampsia": "Oldingi homiladorlikda preeklampsiya",
        "gestational_diabetes": "Homiladorlik diabeti",
        "previous_cesarean": "Kesar kesish",
        "miscarriage": "Homila tushishi",
        "preterm_birth": "Muddatidan oldin tugʻruq",
        "postpartum_hemorrhage": "Tugʻruqdan keyin qon ketishi",
        "anemia": "Oldingi homiladorlikda kamqonlik",
        "other": "Boshqa",
    },
    HealthConditionKind.ALLERGY: {
        "penicillin": "Penitsillin",
        "medication_other": "Boshqa dori",
        "food": "Oziq-ovqat",
        "other": "Boshqa",
    },
}


def is_known(kind: HealthConditionKind, code: str) -> bool:
    return code in CATALOG[kind]
