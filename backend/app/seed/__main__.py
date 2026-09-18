"""python -m app.seed [--reset] — load the deterministic demo dataset."""

import argparse

from app.db.session import SessionLocal
from app.seed import run
from app.seed.demo import DEMO_DOCTOR_EMAIL, DEMO_PASSWORD, UNUSED_INVITE_CODES

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="truncate all tables first")
    args = parser.parse_args()
    with SessionLocal() as session:
        counts = run(session, wipe=args.reset)
    for table, n in counts.items():
        print(f"{table:<18}{n:>4}")
    print(f"\ndoctor login: {DEMO_DOCTOR_EMAIL} / {DEMO_PASSWORD}")
    print(f"patients:     madina@ / nilufar@ / zulfiya@demo.uz / {DEMO_PASSWORD}")
    print(f"free invite codes: {', '.join(UNUSED_INVITE_CODES)}")
