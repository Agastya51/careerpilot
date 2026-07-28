"""Central configuration.

Reads settings from three places, in order of priority:
  1. A .env file at the repo root (for local development).
  2. Real environment variables.
  3. Streamlit secrets (so the app works when deployed to Streamlit Cloud,
     where you paste your key into the app's Secrets box instead of a .env).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# repo root = one level above this package folder
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _get(key: str, default: str = "") -> str:
    """Look up a setting: environment/.env first, then Streamlit secrets."""
    value = os.getenv(key)
    if value:
        return value
    try:  # only works when running inside a Streamlit app that has secrets set
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key])
    except Exception:
        pass
    return default


# --- API (Groq - free tier, no credit card) ---
GROQ_API_KEY = _get("GROQ_API_KEY", "")

# Any Groq free model. See https://console.groq.com/docs/models
# llama-3.3-70b-versatile = high quality; llama-3.1-8b-instant = faster/lighter.
GROQ_MODEL = _get("GROQ_MODEL", "llama-3.3-70b-versatile")

# --- Storage (the agent's memory) ---
DB_PATH = os.getenv("CAREERPILOT_DB", str(ROOT / "careerpilot.db"))

# --- How hard the agents try ---
# Best-of-N: generate this many drafts, let the Critic judge them, keep the best.
DRAFT_CANDIDATES = int(os.getenv("DRAFT_CANDIDATES", "2"))
# How many times the Writer may revise after the Critic rejects a draft.
MAX_REVISIONS = int(os.getenv("MAX_REVISIONS", "2"))
# Critic score (0-100) at or above which a draft is accepted.
CRITIC_PASS_SCORE = int(os.getenv("CRITIC_PASS_SCORE", "80"))
