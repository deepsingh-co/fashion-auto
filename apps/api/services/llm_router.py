"""Unified BYOK script generator for Gemini, Claude, Grok, OpenAI, DeepSeek, and free local Ollama."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Tuple

import httpx

from apps.api.config import get_env_value, get_ollama_base_url

SYSTEM_PROMPT = (
    "You are RePlace Auto Video Studio's concise short-form scriptwriter. "
    "Write crisp, punchy, speakable narration scripts in plain text with NO markdown headings, "
    "NO emojis, NO stage directions, and NO invented fake statistics. "
    "Structure: 1) Scroll-stopping hook sentence, 2) 3 tight insight sentences, 3) Memorable takeaway."
)


def _fallback_script(topic: str, aspect_ratio: str) -> Dict[str, Any]:
    clean_topic = topic.strip() or "How to Create Faster Videos Locally"
    duration_hint = "45 seconds" if aspect_ratio == "16:9" else "28 seconds"
    scenes = [
        f"Most people overcomplicate {clean_topic}, when the winning system takes just four crisp beats.",
        f"First, anchor every viewer with one concrete question about {clean_topic} inside the opening two seconds.",
        "Next, pair each spoken sentence with one clean visual card so the story moves without clutter.",
        "Keep captions bold, margins clean, and audio normalized so it plays sharply on every phone.",
        "Start simple, ship today, and remember: everything can be replaced, but not RePlace.",
    ]
    full_script = " ".join(scenes)
    keywords = [w for w in re.findall(r"[a-zA-Z0-9]{4,}", clean_topic.lower()) if w not in {"with", "from", "that", "this", "what", "when", "your", "about", "into"}][:4]
    if not keywords:
        keywords = ["technology", "creative", "studio", "minimal"]
    return {
        "script": full_script,
        "scenes": scenes,
        "keywords": keywords,
        "provider_used": "local_blueprint",
        "demo_script": True,
        "note": f"Generated using RePlace offline script blueprint ({duration_hint}). Add an API key in Settings or start Ollama for custom AI scripts.",
    }


def _split_into_scenes(script_text: str) -> List[str]:
    clean = re.sub(r"\s+", " ", (script_text or "").strip())
    if not clean:
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?।])\s+", clean) if p.strip()]
    if len(parts) <= 6:
        return parts
    # Group cleanly into 5-6 visual beats
    grouped: List[str] = []
    chunk_size = max(1, (len(parts) + 4) // 5)
    for i in range(0, len(parts), chunk_size):
        grouped.append(" ".join(parts[i : i + chunk_size]))
    return grouped[:6]


def _extract_keywords(topic: str, script_text: str) -> List[str]:
    stop = {
        "this", "that", "with", "from", "into", "your", "about", "they", "have",
        "will", "what", "when", "where", "which", "most", "just", "every", "more",
        "than", "then", "also", "been", "very", "like", "make", "only", "here",
    }
    words = re.findall(r"[a-zA-Z]{4,}", f"{topic} {script_text}".lower())
    seen = []
    for w in words:
        if w not in stop and w not in seen:
            seen.append(w)
        if len(seen) >= 5:
            break
    return seen or ["minimal", "studio", "creative", "focus"]


def _call_openai_compat(url: str, api_key: str, model: str, user_prompt: str, extra_headers: Dict[str, str] | None = None) -> str:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.7,
        "max_tokens": 450,
    }
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    return data["choices"][0]["message"]["content"].strip()


def generate_script(topic: str, provider: str = "gemini", aspect_ratio: str = "9:16") -> Dict[str, Any]:
    """Generate narration script via the selected BYOK provider, or clean offline blueprint fallback."""
    p = (provider or "gemini").strip().lower()
    target_words = "110-140 words" if aspect_ratio == "16:9" else "65-85 words"
    user_prompt = (
        f"Write a {target_words} narration script about: {topic}\n"
        f"Aspect ratio: {aspect_ratio}. Return ONLY the spoken narration paragraphs."
    )

    try:
        text = ""
        provider_used = p

        if p == "gemini":
            key = get_env_value("GEMINI_API_KEY")
            if not key:
                return _fallback_script(topic, aspect_ratio)
            model = get_env_value("GEMINI_MODEL", "gemini-2.0-flash")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            payload = {
                "contents": [{"parts": [{"text": f"{SYSTEM_PROMPT}\n\n{user_prompt}"}]}],
                "generationConfig": {"temperature": 0.7, "maxOutputTokens": 450},
            }
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(url, params={"key": key}, json=payload)
                resp.raise_for_status()
                data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()

        elif p == "claude":
            key = get_env_value("ANTHROPIC_API_KEY")
            if not key:
                return _fallback_script(topic, aspect_ratio)
            payload = {
                "model": "claude-3-5-haiku-latest",
                "max_tokens": 450,
                "system": SYSTEM_PROMPT,
                "messages": [{"role": "user", "content": user_prompt}],
            }
            headers = {
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
            with httpx.Client(timeout=30.0) as client:
                resp = client.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
                resp.raise_for_status()
                data = resp.json()
            text = data["content"][0]["text"].strip()

        elif p == "grok":
            key = get_env_value("XAI_API_KEY")
            if not key:
                return _fallback_script(topic, aspect_ratio)
            text = _call_openai_compat("https://api.x.ai/v1/chat/completions", key, "grok-2-latest", user_prompt)

        elif p == "openai":
            key = get_env_value("OPENAI_API_KEY")
            if not key:
                return _fallback_script(topic, aspect_ratio)
            text = _call_openai_compat("https://api.openai.com/v1/chat/completions", key, "gpt-4o-mini", user_prompt)

        elif p == "deepseek":
            key = get_env_value("DEEPSEEK_API_KEY")
            if not key:
                return _fallback_script(topic, aspect_ratio)
            text = _call_openai_compat("https://api.deepseek.com/chat/completions", key, "deepseek-chat", user_prompt)

        elif p == "ollama":
            base_url = get_ollama_base_url()
            with httpx.Client(timeout=45.0) as client:
                tags_resp = client.get(f"{base_url}/api/tags")
                tags_resp.raise_for_status()
                models = tags_resp.json().get("models") or []
                model_name = models[0]["name"] if models else "llama3.2"
                gen_resp = client.post(
                    f"{base_url}/api/generate",
                    json={"model": model_name, "prompt": f"{SYSTEM_PROMPT}\n\n{user_prompt}", "stream": False},
                )
                gen_resp.raise_for_status()
                text = (gen_resp.json().get("response") or "").strip()
        else:
            return _fallback_script(topic, aspect_ratio)

        if not text:
            return _fallback_script(topic, aspect_ratio)

        # Strip accidental markdown decorations
        clean_text = re.sub(r"[#*_`]+", "", text).strip()
        return {
            "script": clean_text,
            "scenes": _split_into_scenes(clean_text),
            "keywords": _extract_keywords(topic, clean_text),
            "provider_used": provider_used,
            "demo_script": False,
            "note": f"Script generated via {provider_used.upper()}.",
        }
    except Exception as exc:
        fb = _fallback_script(topic, aspect_ratio)
        fb["note"] = f"{provider.upper()} unavailable ({exc.__class__.__name__}); used offline blueprint so your render continues smoothly."
        return fb


def prepare_edited_script(topic: str, edited_script: str) -> Tuple[str, List[str], List[str]]:
    """Normalize user-edited script text into visual beats and stock search keywords."""
    clean = re.sub(r"\s+", " ", (edited_script or "").strip())
    scenes = _split_into_scenes(clean)
    keywords = _extract_keywords(topic, clean)
    return clean, scenes, keywords
