"""Generate a fresh agent API key + the bcrypt hash for AGENT_API_KEY_HASH.

Usage:
    python scripts/generate_agent_key.py

Prints the plaintext (give to the agent operator) and the hash (put in .env).
"""
from __future__ import annotations

import secrets

import bcrypt


def main() -> None:
    plaintext = secrets.token_urlsafe(32)
    hashed = bcrypt.hashpw(plaintext.encode(), bcrypt.gensalt()).decode()
    print("New agent API key:")
    print(f"  plaintext (give to operator): {plaintext}")
    print(f"  hash (put in .env as AGENT_API_KEY_HASH): {hashed}")


if __name__ == "__main__":
    main()
