"""
evaluation/setup_eval_account.py

Creates the local account that owns one dataset's documents, so they never mix with a real user's
documents or with another dataset's. The password is random and is added to evaluation/.env
(gitignored); it is only used by the eval scripts, never shown here.

Usage (from backend/):
    .venv/bin/python evaluation/setup_eval_account.py                  # mini_wikipedia
    .venv/bin/python evaluation/setup_eval_account.py --dataset bg
"""
import argparse
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.dependencies import DatabasePool
from app.services.auth_service import EmailAlreadyRegisteredError, create_user
from eval_accounts import ACCOUNTS

ENV_FILE = Path(__file__).resolve().parent / ".env"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="mini_wikipedia", choices=sorted(ACCOUNTS))
    email, suffix = ACCOUNTS[parser.parse_args().dataset]

    db_pool = DatabasePool()
    try:
        password = secrets.token_urlsafe(24)
        try:
            user = create_user(db_pool, email, password)
        except EmailAlreadyRegisteredError:
            print(f"Account {email} already exists; {ENV_FILE} is left as it is.")
            return
        # Appended, not overwritten: the file also holds the other datasets' accounts
        old = ENV_FILE.read_text(encoding="utf-8") if ENV_FILE.exists() else ""
        if old and not old.endswith("\n"):
            old += "\n"
        ENV_FILE.write_text(
            f"{old}EVAL_USER_EMAIL{suffix}={email}\nEVAL_USER_PASSWORD{suffix}={password}\n", encoding="utf-8"
        )
        print(f"Created user id {user.id} ({email}); credentials added to {ENV_FILE}")
    finally:
        db_pool.close_all()


if __name__ == "__main__":
    main()
