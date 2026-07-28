"""Thin wrapper around the Groq API (free tier, no credit card).

This is the ONLY file that talks to the model directly. Every agent uses one of
these three helpers, which keeps the agents readable:

  - chat_text(...)   -> free-form text answer
  - chat_json(...)   -> a parsed Python dict (we ask the model for JSON)
  - web_research(...) -> answer a question by USING A TOOL: it picks a search
                          query, calls the DuckDuckGo search tool, and reasons
                          over the results. This is the visible "agent uses a
                          tool" loop.

Why Groq: it's genuinely free (no credit card) and very fast. If you'd rather
use a different provider, this is the only file you'd need to change.
"""

import json
import re
import time

from groq import Groq

from .config import GROQ_API_KEY, GROQ_MODEL

_client = None

# How many times to retry when we hit the free-tier rate limit, and the longest
# we're willing to wait on a single retry.
_MAX_RETRIES = 6
_MAX_WAIT = 30.0


def _create_with_retry(**kwargs):
    """Call the Groq API, and if we hit a rate limit (HTTP 429), wait the amount
    Groq asks for and try again. This makes the free tier's tokens-per-minute
    cap invisible: the app pauses for a second or two instead of erroring."""
    attempt = 0
    while True:
        try:
            return client().chat.completions.create(**kwargs)
        except Exception as exc:  # noqa: BLE001 - we re-raise anything non-retryable
            message = str(exc)
            is_rate_limit = "429" in message or "rate_limit" in message.lower()
            if not is_rate_limit or attempt >= _MAX_RETRIES:
                raise
            # Groq tells us how long to wait ("try again in 1.31s"); honour it.
            match = re.search(r"try again in ([0-9.]+)s", message)
            wait = float(match.group(1)) + 0.4 if match else min(2 ** attempt, _MAX_WAIT)
            time.sleep(min(wait, _MAX_WAIT))
            attempt += 1


def client() -> "Groq":
    """Lazily create one shared client so we fail fast with a clear message if
    the API key is missing."""
    global _client
    if _client is None:
        if not GROQ_API_KEY:
            raise RuntimeError(
                "GROQ_API_KEY is not set. Copy .env.example to .env and paste "
                "your free key from https://console.groq.com/keys"
            )
        _client = Groq(api_key=GROQ_API_KEY)
    return _client


def _complete(system: str, prompt: str, max_tokens: int, temperature: float,
              json_mode: bool = False) -> str:
    kwargs = dict(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        max_tokens=max_tokens,
        temperature=temperature,
    )
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}
    resp = _create_with_retry(**kwargs)
    return (resp.choices[0].message.content or "").strip()


def chat_text(system: str, prompt: str, max_tokens: int = 1500,
              temperature: float = 0.4) -> str:
    """Send one prompt, get the text back."""
    return _complete(system, prompt, max_tokens, temperature)


def chat_json(system: str, prompt: str, max_tokens: int = 1500,
              temperature: float = 0.2) -> dict:
    """Ask for JSON and return it as a dict. Lower temperature = more reliable."""
    system = system + "\n\nRespond with ONLY valid JSON (a single JSON object)."
    text = _complete(system, prompt, max_tokens, temperature, json_mode=True)
    return _parse_json(text)


def chat_text_stream(system: str, prompt: str, max_tokens: int = 1200,
                     temperature: float = 0.5):
    """Like chat_text, but yields the answer in pieces as the model writes it.

    Powers the 'watch it write' cover-letter feature: Streamlit's
    st.write_stream() consumes this generator and shows the text appearing live.
    """
    stream = _create_with_retry(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        max_tokens=max_tokens,
        temperature=temperature,
        stream=True,
    )
    for chunk in stream:
        delta = chunk.choices[0].delta.content
        if delta:
            yield delta


def web_research(system: str, prompt: str, max_tokens: int = 2000,
                 max_results: int = 5) -> str:
    """Answer the prompt by searching the web first (TOOL USE).

    The loop, step by step:
      1. Ask the model for one focused search query.
      2. Call the DuckDuckGo search tool with that query.
      3. Ask the model to answer, grounded in the search results.
    """
    from .tools.web_search import search_web

    # 1. decide what to search for
    query = _complete(
        "You write ONE concise web search query. Output only the query text.",
        f"What single web search would best help with this request?\n\n{prompt[:1500]}",
        max_tokens=40, temperature=0.0,
    ).strip().strip('"')

    # 2. call the tool
    results = search_web(query, max_results=max_results)

    # 3. reason over the results
    grounded_prompt = (
        f"{prompt}\n\n---\nWeb search results for '{query}':\n{results}\n---\n"
        "Use these search results where helpful. If they are empty or unhelpful, "
        "reason from the job posting itself."
    )
    return _complete(system, grounded_prompt, max_tokens, temperature=0.3)


# --- internal helpers -------------------------------------------------------

def _parse_json(text: str) -> dict:
    """Best-effort JSON parsing. Models sometimes wrap JSON in ```fences``` or
    add a stray sentence, so we strip fences and slice to the outermost braces."""
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lstrip().lower().startswith("json"):
            text = text.lstrip()[4:]
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1:
        text = text[start:end + 1]
    return json.loads(text)
