"""Unified BYOK script generator for Gemini (Interactions API), Claude, Grok, OpenAI, DeepSeek, and free local Ollama."""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from apps.api.config import get_env_value, get_ollama_base_url

SYSTEM_PROMPT = (
    "You are RePlace Auto Video Studio's concise short-form scriptwriter. "
    "Write crisp, punchy, speakable narration scripts in plain text with NO markdown headings, "
    "NO emojis, NO stage directions, and NO invented fake statistics. "
    "Structure: 1) Scroll-stopping hook sentence, 2) 3 tight insight sentences, 3) Memorable takeaway."
)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def _redact_secret(text: str, secret: str = "") -> str:
    cleaned = str(text or "")
    if secret and len(secret) >= 8:
        cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned[:260]


def _extract_gemini_text(data: Dict[str, Any]) -> str:
    """Extract text from Gemini Interactions API response (defensive across response shapes)."""
    if not isinstance(data, dict):
        return ""
    if isinstance(data.get("output_text"), str) and data["output_text"].strip():
        return data["output_text"].strip()

    chunks: List[str] = []
    # Interactions API outputs / steps arrays
    for container_key in ("outputs", "steps", "messages"):
        arr = data.get(container_key)
        if not isinstance(arr, list):
            continue
        for item in arr:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "text" and isinstance(item.get("text"), str):
                chunks.append(item["text"])
            content = item.get("content")
            if isinstance(content, str) and content.strip():
                chunks.append(content)
            elif isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and isinstance(part.get("text"), str):
                        chunks.append(part["text"])
    if chunks:
        return "\n".join(c.strip() for c in chunks if c and c.strip()).strip()

    # Fallback parser if upstream returned candidates shape
    candidates = data.get("candidates")
    if isinstance(candidates, list) and candidates:
        parts = (((candidates[0] or {}).get("content") or {}).get("parts")) or []
        part_texts = [p["text"].strip() for p in parts if isinstance(p, dict) and isinstance(p.get("text"), str) and p["text"].strip()]
        if part_texts:
            return "\n".join(part_texts)
    return ""


def _call_gemini_interactions(api_key: str, model: str, user_prompt: str, system_prompt: str = SYSTEM_PROMPT, max_tokens: int = 450) -> Tuple[str, str]:
    """Call Gemini Developer API via Interactions REST endpoint using x-goog-api-key header."""
    url = "https://generativelanguage.googleapis.com/v1beta/interactions"
    headers = {
        "x-goog-api-key": api_key,
        "Content-Type": "application/json",
    }
    models_to_try: List[str] = []
    for m in (model.strip(), DEFAULT_GEMINI_MODEL, "gemini-3.5-flash"):
        if m and m not in models_to_try:
            models_to_try.append(m)

    last_err = ""
    with httpx.Client(timeout=30.0) as client:
        for idx, candidate_model in enumerate(models_to_try):
            payload: Dict[str, Any] = {
                "model": candidate_model,
                "system_instruction": system_prompt,
                "input": user_prompt,
                "generation_config": {
                    "temperature": 0.7,
                    "max_output_tokens": max_tokens,
                },
            }
            resp = client.post(url, headers=headers, json=payload)
            if resp.status_code == 200:
                text = _extract_gemini_text(resp.json())
                if text:
                    return text, candidate_model
                raise RuntimeError(f"Gemini ({candidate_model}) returned empty text output.")

            # Retry fallback model only on 404 (model not found / unavailable)
            err_msg = _redact_secret(resp.text, api_key)
            last_err = f"HTTP {resp.status_code} ({candidate_model}): {err_msg}"
            if resp.status_code == 404 and idx + 1 < len(models_to_try):
                continue
            raise RuntimeError(last_err)

    raise RuntimeError(last_err or "Gemini request failed.")


def test_gemini_connection(api_key: Optional[str] = None, model: Optional[str] = None) -> Dict[str, Any]:
    """Verify Gemini API connectivity cleanly without ever exposing the plaintext key."""
    key = (api_key or "").strip() or get_env_value("GEMINI_API_KEY")
    target_model = (model or "").strip() or get_env_value("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    if not key:
        return {
            "ok": False,
            "configured": False,
            "model": target_model,
            "error": "No GEMINI_API_KEY configured yet. Paste your key in Settings or the Studio bar to connect.",
        }
    t0 = time.monotonic()
    try:
        reply, used_model = _call_gemini_interactions(
            api_key=key,
            model=target_model,
            user_prompt="Reply with exactly: OK",
            system_prompt="You are a concise connectivity probe. Follow the instruction exactly.",
            max_tokens=16,
        )
        latency_ms = int((time.monotonic() - t0) * 1000)
        return {
            "ok": True,
            "configured": True,
            "model": used_model,
            "latency_ms": latency_ms,
            "reply": reply[:60],
        }
    except Exception as exc:
        latency_ms = int((time.monotonic() - t0) * 1000)
        return {
            "ok": False,
            "configured": True,
            "model": target_model,
            "latency_ms": latency_ms,
            "error": _redact_secret(str(exc), key),
        }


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
    keywords = [
        w
        for w in re.findall(r"[a-zA-Z0-9]{4,}", clean_topic.lower())
        if w not in {"with", "from", "that", "this", "what", "when", "your", "about", "into"}
    ][:4]
    if not keywords:
        keywords = ["technology", "creative", "studio", "minimal"]
    return {
        "script": full_script,
        "scenes": scenes,
        "keywords": keywords,
        "provider_used": "local_blueprint",
        "demo_script": True,
        "note": f"Generated using RePlace offline script blueprint ({duration_hint}). Connect GEMINI_API_KEY above or start Ollama for custom AI scripts.",
    }


def _split_into_scenes(script_text: str) -> List[str]:
    clean = re.sub(r"\s+", " ", (script_text or "").strip())
    if not clean:
        return []
    parts = [p.strip() for p in re.split(r"(?<=[.!?।])\s+", clean) if p.strip()]
    if len(parts) <= 6:
        return parts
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
    seen: List[str] = []
    for w in words:
        if w not in stop and w not in seen:
            seen.append(w)
        if len(seen) >= 5:
            break
    return seen or ["minimal", "studio", "creative", "focus"]


def _call_openai_compat(
    url: str,
    api_key: str,
    model: str,
    user_prompt: str,
    extra_headers: Dict[str, str] | None = None,
    system_prompt: str = SYSTEM_PROMPT,
    max_tokens: int = 450,
) -> str:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.7,
        "max_tokens": max_tokens,
    }
    with httpx.Client(timeout=45.0) as client:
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
        detail_suffix = ""

        if p == "gemini":
            key = get_env_value("GEMINI_API_KEY")
            if not key:
                fb = _fallback_script(topic, aspect_ratio)
                fb["note"] = "GEMINI_API_KEY not connected — used offline blueprint. Paste your key in the Studio bar or Settings for custom AI scripts."
                return fb
            model = get_env_value("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
            text, used_model = _call_gemini_interactions(api_key=key, model=model, user_prompt=user_prompt)
            detail_suffix = f" ({used_model})"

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

        clean_text = re.sub(r"[#*_`]+", "", text).strip()
        return {
            "script": clean_text,
            "scenes": _split_into_scenes(clean_text),
            "keywords": _extract_keywords(topic, clean_text),
            "provider_used": provider_used,
            "demo_script": False,
            "note": f"Script generated via {provider_used.upper()}{detail_suffix}.",
        }
    except Exception as exc:
        fb = _fallback_script(topic, aspect_ratio)
        secret_key = get_env_value("GEMINI_API_KEY") if p == "gemini" else ""
        fb["note"] = f"{p.upper()} error ({_redact_secret(str(exc), secret_key)}) — used offline blueprint so your render completed."
        return fb


def prepare_edited_script(topic: str, edited_script: str) -> Tuple[str, List[str], List[str]]:
    """Normalize user-edited script text into visual beats and stock search keywords."""
    clean = re.sub(r"\s+", " ", (edited_script or "").strip())
    scenes = _split_into_scenes(clean)
    keywords = _extract_keywords(topic, clean)
    return clean, scenes, keywords


# ── RePlace v2.5: Skill-Locked Director Scene Plan Generator ─────────────────

_ALLOWED_SCENE_TYPES = {
    "two_line_anton_title",
    "split_flap_counter",
    "pinned_source_card",
    "red_thread_dossier",
    "terminal_flip",
    "stamp_slam",
    "isometric_chart",
    "illustrated_stage",
}
_ALLOWED_MOODS = {"dark_tension", "warm_editorial", "calm_reveal"}
_ALLOWED_SFX = {"whoosh", "pop", "stamp_slam", "split_flap", "typewriter", "suspense_hit"}
_ALLOWED_CAMERAS = {"push_in", "whip_pan_left", "subtle_float", "shake_hit"}


def _extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    """Robustly parse JSON returned by any LLM (strips markdown fences & trailing commas)."""
    text = (raw_text or "").strip()
    if not text:
        return None
    # Strip fenced code blocks if present
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    # Try direct load
    for candidate in (text, re.sub(r",\s*([}\]])", r"\1", text)):
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    # Locate outermost braces
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        slice_txt = text[start : end + 1]
        for candidate in (slice_txt, re.sub(r",\s*([}\]])", r"\1", slice_txt)):
            try:
                obj = json.loads(candidate)
                if isinstance(obj, dict):
                    return obj
            except Exception:
                pass
    return None


def _build_master_skill_prompt(topic: str, skill_dna: Any, language: str, aspect_ratio: str) -> str:
    """Build the exact system + user Master Skill Prompt saved with the finished video."""
    lang_label = "Roman Hinglish (crisp creator tone, Roman script — NO Devanagari)" if language == "hinglish" else "Crisp English (punchy short-form creator tone)"
    n_scenes = int(getattr(skill_dna, "scene_count", 6) or 6)
    supported = ", ".join(getattr(skill_dna, "supported_scene_types", []) or list(_ALLOWED_SCENE_TYPES))
    tags = " • ".join(getattr(skill_dna, "dna_tags", []) or [])
    return (
        f"You are RePlace's Skill-Locked Video Director executing the exact skill '{skill_dna.title}' ({skill_dna.skill_id}).\n"
        f"Archetype: {skill_dna.archetype} ({skill_dna.style_variant})\n"
        f"Style DNA: {tags}\n"
        f"Aspect Ratio: {aspect_ratio} | Target Language: {lang_label}\n\n"
        f"AUTHORITATIVE SKILL.MD RULES:\n"
        f"{skill_dna.raw_skill_markdown}\n\n"
        f"TASK:\n"
        f"Create a strict JSON Scene Plan for topic: \"{topic}\"\n"
        f"Use EXACTLY {n_scenes} scenes matching the skill's hook, pacing, visual grammar, and editorial guardrails.\n"
        f"Never invent fake studies, fake URLs, or unverified statistics.\n"
        f"Preferred scene_type values: {supported}\n"
        f"Return ONLY valid JSON matching this schema (no prose outside JSON):\n"
        "{\n"
        '  "title": "...",\n'
        '  "hook_line": "...",\n'
        f'  "aspect_ratio": "{aspect_ratio}",\n'
        '  "scenes": [\n'
        "    {\n"
        '      "scene_index": 1,\n'
        '      "chapter_label": "THE MYTH",\n'
        '      "scene_type": "two_line_anton_title | split_flap_counter | pinned_source_card | red_thread_dossier | terminal_flip | stamp_slam | isometric_chart | illustrated_stage",\n'
        '      "mood": "dark_tension | warm_editorial | calm_reveal",\n'
        '      "narration": "Speakable 1-2 short sentences...",\n'
        '      "headline_top": "LINE 1 (2-4 words)",\n'
        '      "headline_bottom": "LINE 2 (2-5 words)",\n'
        '      "counter_value": "optional short value like 3X or 05 MIN",\n'
        '      "source_badge": "optional short label like FACT CHECK",\n'
        '      "visual_prompt": "Clean prop/illustration description matching skill look",\n'
        '      "sfx_cue": "whoosh | pop | stamp_slam | split_flap | typewriter | suspense_hit",\n'
        '      "camera_motion": "push_in | whip_pan_left | subtle_float | shake_hit"\n'
        "    }\n"
        "  ],\n"
        '  "upload_package": {\n'
        '    "youtube_title": "...",\n'
        '    "instagram_caption": "...",\n'
        '    "hashtags": ["#..."],\n'
        '    "thumbnail_prompt": "..."\n'
        "  }\n"
        "}"
    )


def _short_topic_words(topic: str, max_words: int = 4) -> str:
    words = re.findall(r"[A-Za-z0-9']+|[₹%]", topic or "")
    cleaned = [w for w in words if len(w) > 1 or w in ("₹", "%")][:max_words]
    return " ".join(cleaned).upper() or "THIS MYTH"


def _build_fallback_scene_plan(topic: str, skill_dna: Any, language: str, aspect_ratio: str) -> Dict[str, Any]:
    """Deterministic archetype-authentic fallback Scene Plan when no BYOK LLM responds."""
    t = (topic or "How Creator Skills Work").strip()
    t_short = _short_topic_words(t, 4)
    is_hi = language == "hinglish"
    arch = getattr(skill_dna, "archetype", "dev_neobrutalist")
    tag_slug = re.sub(r"[^a-zA-Z0-9]+", "", skill_dna.title)[:18] or "RePlace"

    if arch == "meanwhile_mayank":
        scenes = [
            {
                "scene_index": 1,
                "chapter_label": "THE MYTH",
                "scene_type": "two_line_anton_title",
                "mood": "dark_tension",
                "narration": (
                    f"Ghar mein sabne suna hoga ki {t}. Lekin asli science isse kaafi alag hai."
                    if is_hi
                    else f"Almost everyone repeats this belief about {t}. But the real science tells a different story."
                ),
                "headline_top": t_short,
                "headline_bottom": "SACH YA MYTH?" if is_hi else "FACT OR MYTH?",
                "counter_value": "",
                "source_badge": "HOOK CHECK",
                "visual_prompt": f"Tactile 3D matte clay diorama illustrating {t}, dramatic dark slate studio lighting, warm amber rim light, clean minimal background, no text.",
                "sfx_cue": "whoosh",
                "camera_motion": "push_in",
            },
            {
                "scene_index": 2,
                "chapter_label": "WAIT A SEC",
                "scene_type": "split_flap_counter",
                "mood": "dark_tension",
                "narration": (
                    f"Pehle teen second mein dimaag shortcut leta hai. {t} ke peeche log bas purani aadat dohrate hain."
                    if is_hi
                    else f"Within three seconds, our brain jumps to the old habit. Most claims about {t} skip the actual mechanism."
                ),
                "headline_top": "FIRST REACTION" if not is_hi else "PEHLA REACTION",
                "headline_bottom": "STOP & CHECK" if not is_hi else "RUK KE SOCHO",
                "counter_value": "03 SEC",
                "source_badge": "PATTERN CHECK",
                "visual_prompt": "Tactile 3D vintage mechanical stopwatch made of brushed brass and matte cream clay on dark teal desk, studio rim light, no text.",
                "sfx_cue": "split_flap",
                "camera_motion": "whip_pan_left",
            },
            {
                "scene_index": 3,
                "chapter_label": "REAL MECHANISM",
                "scene_type": "pinned_source_card",
                "mood": "warm_editorial",
                "narration": (
                    "Asal baat yeh hai ki body ya system ek balanced rule par kaam karta hai. Timing aur context sabse zyada matter karte hain."
                    if is_hi
                    else "Here is the real mechanism: timing, dosage, and context decide the outcome far more than a viral slogan."
                ),
                "headline_top": "ASLI WAZAH" if is_hi else "REAL REASON",
                "headline_bottom": "CONTEXT & TIMING MATTER MOST" if not is_hi else "TIMING AUR CONTEXT ASLI KEY",
                "counter_value": "",
                "source_badge": "SCIENCE BRIEF",
                "visual_prompt": "Warm editorial 3D magnifying glass hovering over golden paper science diagram, soft shadow, tactile studio aesthetic, no text.",
                "sfx_cue": "pop",
                "camera_motion": "subtle_float",
            },
            {
                "scene_index": 4,
                "chapter_label": "BIG MISTAKE",
                "scene_type": "stamp_slam",
                "mood": "warm_editorial",
                "narration": (
                    "Sabse badi galti? Aadha sach maan kar dar jaana. Fear wale forward messages proof nahi hote."
                    if is_hi
                    else "The biggest trap is accepting a scary half-truth as proof. Loud warnings rarely equal solid evidence."
                ),
                "headline_top": "AADHA SACH" if is_hi else "HALF TRUTH",
                "headline_bottom": "PROOF NAHI HOTA" if is_hi else "IS NOT PROOF",
                "counter_value": "MYTH BUSTED",
                "source_badge": "REALITY CHECK",
                "visual_prompt": "Bold 3D clay warning stamp resting on warm wooden desk, dramatic spotlight, tactile textures, no text.",
                "sfx_cue": "stamp_slam",
                "camera_motion": "shake_hit",
            },
            {
                "scene_index": 5,
                "chapter_label": "CALM FIX",
                "scene_type": "illustrated_stage",
                "mood": "calm_reveal",
                "narration": (
                    f"Ab shaanti se simple rule yaad rakho: {t} par blind believe mat karo, pehle practical signals dekho."
                    if is_hi
                    else f"Here is the calm takeaway: skip the panic around {t} and rely on clear, practical signals instead."
                ),
                "headline_top": "SIMPLE RULE",
                "headline_bottom": "VERIFY THEN ACT",
                "counter_value": "",
                "source_badge": "CALM SHIFT",
                "visual_prompt": "Calm sunlit cream studio with a green matte clay shield and glowing lightbulb floating cleanly, soft shadows, no text.",
                "sfx_cue": "whoosh",
                "camera_motion": "push_in",
            },
            {
                "scene_index": 6,
                "chapter_label": "YOUR TURN",
                "scene_type": "two_line_anton_title",
                "mood": "calm_reveal",
                "narration": (
                    "Aapke ghar mein kaunsa myth sabse zyada chalta hai? Comment mein likho, agli reel usi par banegi."
                    if is_hi
                    else "Which everyday myth did you grow up hearing? Drop it in the comments for the next breakdown."
                ),
                "headline_top": "COMMENT NOW",
                "headline_bottom": "NEXT MYTH?",
                "counter_value": "",
                "source_badge": "REPLACE STUDIO",
                "visual_prompt": "Friendly minimalist 3D clay megaphone on calm cream studio background, soft daylight, no text.",
                "sfx_cue": "pop",
                "camera_motion": "subtle_float",
            },
        ]
    elif arch == "paise_decode":
        scenes = [
            {
                "scene_index": 1,
                "chapter_label": "THE PARADOX",
                "scene_type": "two_line_anton_title",
                "mood": "dark_tension",
                "narration": (
                    f"Bahar se lagta hai {t} mein bas paisa hi paisa hai. Chalo asli rupee math decode karte hain."
                    if is_hi
                    else f"From the outside, {t} looks effortless cash flow. Let us break down the real unit economics."
                ),
                "headline_top": t_short,
                "headline_bottom": "ASLI RUPEE MATH" if is_hi else "REAL UNIT MATH",
                "counter_value": "₹100",
                "source_badge": "BUSINESS DECODE",
                "visual_prompt": "Isometric 3D clay miniature storefront with stacks of shiny gold rupee coins on cream backdrop, crisp soft shadow, no text.",
                "sfx_cue": "whoosh",
                "camera_motion": "push_in",
            },
            {
                "scene_index": 2,
                "chapter_label": "UNIT BREAKDOWN",
                "scene_type": "isometric_chart",
                "mood": "warm_editorial",
                "narration": (
                    "Revenue dekh kar sab khush ho jaate hain. Lekin rent, stock loss, aur staff salary sabse bada cut lete hain."
                    if is_hi
                    else "Gross revenue grabs all the headlines. Fixed rent, shrinkage, and payroll quietly take the biggest slice."
                ),
                "headline_top": "GROSS VS NET",
                "headline_bottom": "FIXED COSTS FIRST",
                "counter_value": "",
                "source_badge": "COST LADDER",
                "visual_prompt": "Clean isometric 3D bar chart blocks made of glossy terracotta and emerald clay rising on warm paper surface, no text.",
                "sfx_cue": "pop",
                "camera_motion": "whip_pan_left",
            },
            {
                "scene_index": 3,
                "chapter_label": "VOLUME SECRET",
                "scene_type": "split_flap_counter",
                "mood": "warm_editorial",
                "narration": (
                    "Is business mein margin patla hota hai. Asli khel daily volume aur repeat customers ka hai."
                    if is_hi
                    else "Margins stay razor thin here. Real profit compounds through repeat buyers and daily turnover."
                ),
                "headline_top": "REAL ENGINE",
                "headline_bottom": "DAILY REPEAT FLOW",
                "counter_value": "3X FLOW",
                "source_badge": "MARGIN RULE",
                "visual_prompt": "3D isometric golden coin machine with sleek geometric conveyor, cream minimal background, no text.",
                "sfx_cue": "split_flap",
                "camera_motion": "push_in",
            },
            {
                "scene_index": 4,
                "chapter_label": "VS BOARD",
                "scene_type": "stamp_slam",
                "mood": "warm_editorial",
                "narration": (
                    "Naya banda headline sales dekhta hai. Smart operator hamesha haath mein bacha net cash count karta hai."
                    if is_hi
                    else "Beginners chase vanity sales. Smart operators only measure net cash left after every bill clears."
                ),
                "headline_top": "SMART FILTER",
                "headline_bottom": "NET CASH WINS",
                "counter_value": "NET",
                "source_badge": "REALITY CHECK",
                "visual_prompt": "Bold 3D green and red balance scale resting on warm ruled notebook surface, crisp lighting, no text.",
                "sfx_cue": "stamp_slam",
                "camera_motion": "shake_hit",
            },
            {
                "scene_index": 5,
                "chapter_label": "THE LESSON",
                "scene_type": "pinned_source_card",
                "mood": "calm_reveal",
                "narration": (
                    "Koi bhi business start karne se pehle uske hidden fixed costs ek page par zaroor likho."
                    if is_hi
                    else "Before backing any business idea, write every hidden fixed cost on one single sheet first."
                ),
                "headline_top": "GOLDEN RULE",
                "headline_bottom": "CHECK COSTS BEFORE SCALE",
                "counter_value": "01 SHEET",
                "source_badge": "PAISE LESSON",
                "visual_prompt": "Minimalist cream notebook with brass fountain pen and calculator in isometric angle, soft shadow, no text.",
                "sfx_cue": "pop",
                "camera_motion": "subtle_float",
            },
            {
                "scene_index": 6,
                "chapter_label": "NEXT DECODE",
                "scene_type": "two_line_anton_title",
                "mood": "calm_reveal",
                "narration": (
                    "Agla business kaunsa decode karein? Comment mein naam likho aur follow karlo."
                    if is_hi
                    else "Which business should we decode next? Drop the name below and follow for more."
                ),
                "headline_top": "NEXT TOPIC?",
                "headline_bottom": "COMMENT BUSINESS",
                "counter_value": "",
                "source_badge": "REPLACE STUDIO",
                "visual_prompt": "Isometric 3D rupee coin stack glowing softly on warm cream studio desk, no text.",
                "sfx_cue": "whoosh",
                "camera_motion": "push_in",
            },
        ]
    elif arch == "crime_dossier":
        scenes = [
            {
                "scene_index": 1,
                "chapter_label": "CASE OPENED",
                "scene_type": "red_thread_dossier",
                "mood": "dark_tension",
                "narration": (
                    f"Ek ajeeb sawaal jo file band hone ke baad bhi zinda hai: {t}."
                    if is_hi
                    else f"One unanswered question kept this archive file open: {t}."
                ),
                "headline_top": t_short,
                "headline_bottom": "OPEN CASE FILE" if not is_hi else "BAND FILE KA RAAZ",
                "counter_value": "FILE 01",
                "source_badge": "ARCHIVE ENTRY • OPEN",
                "visual_prompt": f"Vintage sepia crime dossier folder with brass paperclip and torn polaroid clue related to {t}, moody desk lamp lighting, no text.",
                "sfx_cue": "suspense_hit",
                "camera_motion": "push_in",
            },
            {
                "scene_index": 2,
                "chapter_label": "EXHIBIT A",
                "scene_type": "pinned_source_card",
                "mood": "warm_editorial",
                "narration": (
                    "Pehla clue sirf ek chhota contradiction tha. Surface par sab normal dikh raha tha."
                    if is_hi
                    else "The first clue was a quiet contradiction buried beneath a completely normal timeline."
                ),
                "headline_top": "The First Clue",
                "headline_bottom": "EVERY DETAIL SEEMED ROUTINE" if not is_hi else "UPAR SE SAB NORMAL THA",
                "counter_value": "",
                "source_badge": "LOGBOOK • EXHIBIT A",
                "visual_prompt": "Aged cream parchment evidence note pinned with red pushpin under warm desk spotlight, film grain, no text.",
                "sfx_cue": "typewriter",
                "camera_motion": "whip_pan_left",
            },
            {
                "scene_index": 3,
                "chapter_label": "RED THREAD",
                "scene_type": "red_thread_dossier",
                "mood": "warm_editorial",
                "narration": (
                    "Jab timeline ko jod kar dekha gaya, toh do alag records aapas mein takra gaye."
                    if is_hi
                    else "Once the timeline was connected on paper, two separate records refused to line up."
                ),
                "headline_top": "The Missing Link",
                "headline_bottom": "TIMELINE DID NOT ALIGN" if not is_hi else "RECORD MATCH NAHI HUA",
                "counter_value": "CLUE 02",
                "source_badge": "TIMELINE • VERIFY",
                "visual_prompt": "Corkboard evidence map with red string connecting vintage black-and-white abstract silhouettes, atmospheric archive lighting, no text.",
                "sfx_cue": "typewriter",
                "camera_motion": "subtle_float",
            },
            {
                "scene_index": 4,
                "chapter_label": "THE TURN",
                "scene_type": "stamp_slam",
                "mood": "dark_tension",
                "narration": (
                    "Yahin par kahani palat gayi. Jo assumption sabne maani thi, woh sirf aadhi kahaani thi."
                    if is_hi
                    else "That is the exact turn. The assumption everyone repeated left out the most crucial piece."
                ),
                "headline_top": "The Turning Point",
                "headline_bottom": "ASSUMPTION BROKEN",
                "counter_value": "TURN",
                "source_badge": "STAMP • REVIEWED",
                "visual_prompt": "Close-up of vintage red rubber ink stamp on aged manila folder, dramatic noir shadows, no text.",
                "sfx_cue": "stamp_slam",
                "camera_motion": "shake_hit",
            },
            {
                "scene_index": 5,
                "chapter_label": "VERIFIED NOTE",
                "scene_type": "pinned_source_card",
                "mood": "warm_editorial",
                "narration": (
                    "Sirf documented facts par tika jaa sakta hai. Jo confirm nahi hai, use sawaal rehne dena zaroori hai."
                    if is_hi
                    else "Only documented facts belong in the record. Anything uncertain stays clearly marked as an open question."
                ),
                "headline_top": "What We Know",
                "headline_bottom": "FACTS ONLY • NO GUESSING",
                "counter_value": "",
                "source_badge": "EDITORIAL GUARDRAIL",
                "visual_prompt": "Vintage typewriter keys and magnifying glass on aged paper desk, sepia documentary look, no text.",
                "sfx_cue": "typewriter",
                "camera_motion": "push_in",
            },
            {
                "scene_index": 6,
                "chapter_label": "OPEN FILE",
                "scene_type": "red_thread_dossier",
                "mood": "dark_tension",
                "narration": (
                    "Aapka theory kya hai? Comment mein likho, aur agli file ke liye follow zaroor karna."
                    if is_hi
                    else "What is your theory on the open question? Share it below and follow for the next archive file."
                ),
                "headline_top": "Case Still Open",
                "headline_bottom": "DROP YOUR THEORY BELOW",
                "counter_value": "UNSOLVED",
                "source_badge": "ARCHIVE • NEXT FILE",
                "visual_prompt": "Manila archive drawer slightly open under single beam of warm light, vintage film dust, no text.",
                "sfx_cue": "suspense_hit",
                "camera_motion": "subtle_float",
            },
        ]
    elif arch == "dev_neobrutalist":
        n_target = 9 if skill_dna.skill_id == "unable-tech-dev-reel" else int(getattr(skill_dna, "scene_count", 6) or 6)
        templates = [
            ("THE HOOK", "two_line_anton_title", "warm_editorial", t_short, "OLD WAY IS SLOW", "01", "whoosh", "push_in",
             f"Most builders still waste hours on {t}. Here is the clean local-first blueprint." if not is_hi else f"Zyada tar creators {t} par ghante waste karte hain. Yeh dekho clean blueprint."),
            ("THE PROBLEM", "terminal_flip", "dark_tension", "WHY IT BREAKS", "TOO MANY MANUAL STEPS", "PAIN", "typewriter", "whip_pan_left",
             "Scattered tools, fragile scripts, and zero consistency kill momentum fast." if not is_hi else "Alag-alag tools aur broken scripts aapka flow turant tod dete hain."),
            ("THE SHIFT", "two_line_anton_title", "warm_editorial", "SKILL-FIRST FLOW", "ONE LOCKED PIPELINE", "SHIFT", "stamp_slam", "shake_hit",
             "Instead of generic templates, lock every render directly to a real skill spec." if not is_hi else "Generic templates chhodo, har render ko real SKILL.md rules se lock karo."),
            ("CAPABILITY 01", "terminal_flip", "dark_tension", "STRICT JSON PLAN", "HOOK TO UPLOAD PACK", "JSON", "typewriter", "push_in",
             "One structured prompt maps narration, scene mood, counters, and SFX cues cleanly." if not is_hi else "Ek clean JSON scene plan narration, counters, aur SFX ko sync rakhta hai."),
            ("CAPABILITY 02", "pinned_source_card", "warm_editorial", "AUDIO-FIRST SYNC", "ZERO DRIFT TIMING", "SYNC", "pop", "subtle_float",
             "Generate narration per beat first so every animation hits on the exact syllable." if not is_hi else "Pehle voiceover generate hota hai, taaki har animation exact word par hit kare."),
            ("CAPABILITY 03", "stamp_slam", "warm_editorial", "1080P CODE RENDER", "CRISP 30FPS FRAMES", "1080P", "stamp_slam", "shake_hit",
             "Deterministic HTML, Canvas, and Three.js frames pipe straight into FFmpeg H.264." if not is_hi else "HTML aur Canvas frames seedha FFmpeg H.264 mein 30fps par encode hote hain."),
            ("UNDER THE HOOD", "terminal_flip", "dark_tension", "LOCAL ENGINE", "ZERO CLOUD LOCK-IN", "LOCAL", "typewriter", "whip_pan_left",
             "Your scripts, voiceover, fonts, SFX, and MP4 exports stay right on your machine." if not is_hi else "Aapki scripts, fonts, SFX, aur final MP4 sab kuch locally save rehta hai."),
            ("REALITY CHECK", "pinned_source_card", "warm_editorial", "HONEST LIMIT", "FULL RENDER TAKES TIME", "REAL", "pop", "subtle_float",
             "Real 1080p frame capture takes longer than slideshows, so use Draft 720p to check beats first." if not is_hi else "Full 1080p render time leta hai, isliye quick check ke liye Draft 720p use karo."),
            ("YOUR TURN", "two_line_anton_title", "calm_reveal", "SHIP IT TODAY", "PICK SKILL & RENDER", "GO", "whoosh", "push_in",
             "Pick your style, paste your topic, and render your first skill-matched MP4 today." if not is_hi else "Apni skill choose karo, topic daalo, aur pehla real MP4 aaj render karo."),
        ]
        scenes = []
        picked = templates[:n_target]
        for idx, (chap, st, mood, h1, h2, cv, sfx, cam, narr) in enumerate(picked, start=1):
            scenes.append({
                "scene_index": idx,
                "chapter_label": chap,
                "scene_type": st,
                "mood": mood,
                "narration": narr,
                "headline_top": h1,
                "headline_bottom": h2,
                "counter_value": cv if st == "stamp_slam" or idx in (1, 6, 9) else "",
                "source_badge": f"BEAT {idx:02d}/{len(picked):02d}",
                "visual_prompt": f"Neo-brutalist crisp graphic prop representing {h1}, thick black ink outline, flat cream white background with signal yellow accent, no text.",
                "sfx_cue": sfx,
                "camera_motion": cam,
            })
    elif arch == "voxel_3d":
        scenes = [
            {
                "scene_index": 1,
                "chapter_label": "VERSE 01",
                "scene_type": "two_line_anton_title",
                "mood": "dark_tension",
                "narration": f"Raat ke lantern jale, aur khayaal chal pade: {t}." if is_hi else f"Lanterns flicker over the voxel street as a quiet thought hits: {t}.",
                "headline_top": t_short,
                "headline_bottom": "LANTERN HOURS",
                "counter_value": "01",
                "source_badge": "VOXEL STREET",
                "visual_prompt": "Blocky voxel lantern-lit alleyway at twilight, warm amber glow, soft shadows, stylized 3D game cinema aesthetic, no text.",
                "sfx_cue": "whoosh",
                "camera_motion": "push_in",
            },
            {
                "scene_index": 2,
                "chapter_label": "DRIFT",
                "scene_type": "illustrated_stage",
                "mood": "dark_tension",
                "narration": "Har block ki tarah har chhota kadam ek nayi roshni banata hai." if is_hi else "Like every placed block, every quiet step builds something that lasts.",
                "headline_top": "SLOW GLOW",
                "headline_bottom": "BLOCK BY BLOCK",
                "counter_value": "",
                "source_badge": "EMBER BEAT",
                "visual_prompt": "Glowing floating voxel ember lanterns above emerald blocky rooftop, twilight fog, no text.",
                "sfx_cue": "pop",
                "camera_motion": "subtle_float",
            },
            {
                "scene_index": 3,
                "chapter_label": "CHORUS",
                "scene_type": "two_line_anton_title",
                "mood": "warm_editorial",
                "narration": "Shanti se chalo, apni raftaar mat todo, raasta khud dikh jaayega." if is_hi else "Keep moving at your own pace and the street lights up right ahead.",
                "headline_top": "KEEP WALKING",
                "headline_bottom": "LIGHT THE PATH",
                "counter_value": "",
                "source_badge": "HOOK DROP",
                "visual_prompt": "Wide voxel horizon with golden sunrise behind green blocky mountains, atmospheric depth fog, no text.",
                "sfx_cue": "whoosh",
                "camera_motion": "whip_pan_left",
            },
            {
                "scene_index": 4,
                "chapter_label": "ECHO",
                "scene_type": "split_flap_counter",
                "mood": "warm_editorial",
                "narration": "Bas ek chhota pause lo aur yeh moment save karlo." if is_hi else "Pause for a breath, hear the rain, and hold onto this frame.",
                "headline_top": "STAY HERE",
                "headline_bottom": "ONE QUIET NIGHT",
                "counter_value": "24/7",
                "source_badge": "LOOP MODE",
                "visual_prompt": "Cozy voxel window glowing warm amber against deep green forest night, no text.",
                "sfx_cue": "pop",
                "camera_motion": "push_in",
            },
            {
                "scene_index": 5,
                "chapter_label": "BRIDGE",
                "scene_type": "illustrated_stage",
                "mood": "calm_reveal",
                "narration": "Kal subah phir nayi shuruaat, naye blocks, nayi kahani." if is_hi else "Tomorrow brings fresh blocks, open skies, and a brand-new verse.",
                "headline_top": "FRESH START",
                "headline_bottom": "NEW HORIZON",
                "counter_value": "",
                "source_badge": "DAWN SHIFT",
                "visual_prompt": "Golden dawn breaking over tranquil voxel village with soft clouds, no text.",
                "sfx_cue": "whoosh",
                "camera_motion": "subtle_float",
            },
            {
                "scene_index": 6,
                "chapter_label": "OUTRO",
                "scene_type": "two_line_anton_title",
                "mood": "calm_reveal",
                "narration": "Yeh reel kiske saath share karoge? Tag karo ya comment mein likho." if is_hi else "Tag someone who needs this late-night voxel calm tonight.",
                "headline_top": "SAVE & SHARE",
                "headline_bottom": "REPLACE STUDIO",
                "counter_value": "",
                "source_badge": "FINALE",
                "visual_prompt": "Warm glowing lantern cube floating on soft night mist, minimalist voxel art, no text.",
                "sfx_cue": "pop",
                "camera_motion": "push_in",
            },
        ]
    else:
        # animated_2d_story (water_deep / cartoon_stage / overthinking_lamp / kaagaz_thriller / felt_diorama)
        is_water = skill_dna.style_variant == "water_deep"
        scenes = [
            {
                "scene_index": 1,
                "chapter_label": "SURFACE" if is_water else "DAY 01",
                "scene_type": "illustrated_stage",
                "mood": "dark_tension",
                "narration": (
                    f"Aaj phir wahi sawaal dimaag mein ghoom raha hai: {t}."
                    if is_hi
                    else f"It starts with one small moment that refuses to go quiet: {t}."
                ),
                "headline_top": t_short,
                "headline_bottom": "WHAT HAPPENS NEXT?" if not is_hi else "AB KYA HOGA?",
                "counter_value": "0M" if is_water else "DAY 01",
                "source_badge": "OPENING FRAME",
                "visual_prompt": f"Expressive 2D illustrated story scene for {t}, {skill_dna.style_variant} lighting and palette, crisp silhouette, no text.",
                "sfx_cue": "whoosh",
                "camera_motion": "push_in",
            },
            {
                "scene_index": 2,
                "chapter_label": "THE SPIRAL" if not is_water else "DESCENDING",
                "scene_type": "illustrated_stage",
                "mood": "dark_tension",
                "narration": (
                    "Ek second mein dimaag das worst-case scenarios bana leta hai, jabki reality kaafi simple hoti hai."
                    if is_hi
                    else "In seconds, the story spirals ten steps further, even though reality is usually far calmer."
                ),
                "headline_top": "GOING DEEPER",
                "headline_bottom": "TEN WHAT-IF LOOPS" if not is_hi else "DAS WHAT-IF SCENARIOS",
                "counter_value": "",
                "source_badge": "BEAT 02",
                "visual_prompt": "Warm lamp-lit illustrated room or atmospheric deep-blue parallax layer, gentle glowing mood, no text.",
                "sfx_cue": "pop",
                "camera_motion": "subtle_float",
            },
            {
                "scene_index": 3,
                "chapter_label": "THE DETAIL" if not is_water else "TWILIGHT ZONE",
                "scene_type": "pinned_source_card",
                "mood": "warm_editorial",
                "narration": (
                    "Jab hum ruk kar observe karte hain, toh chhote clues saaf dikhne lagte hain."
                    if is_hi
                    else "When we pause and actually observe, the overlooked detail pops right into focus."
                ),
                "headline_top": "PAUSE & LOOK",
                "headline_bottom": "SIGNAL OVER NOISE",
                "counter_value": "",
                "source_badge": "KEY OBSERVATION",
                "visual_prompt": "Stylized 2D hand-crafted lantern or glowing beacon cutting through atmospheric shadows, no text.",
                "sfx_cue": "whoosh",
                "camera_motion": "whip_pan_left",
            },
            {
                "scene_index": 4,
                "chapter_label": "PLOT TWIST" if not is_water else "PRESSURE ZONE",
                "scene_type": "stamp_slam",
                "mood": "warm_editorial",
                "narration": (
                    "Asli sach yeh hai: har darr real signal nahi hota, aur har delay bura nahi hota."
                    if is_hi
                    else "The real twist is simple: not every alarm means danger, and pausing beats reacting fast."
                ),
                "headline_top": "HONEST TWIST",
                "headline_bottom": "PAUSE > PANIC",
                "counter_value": "REFRAME",
                "source_badge": "SHIFT",
                "visual_prompt": "Clean handcrafted storybook illustration showing balance and calm contrast, tactile texture, no text.",
                "sfx_cue": "stamp_slam",
                "camera_motion": "shake_hit",
            },
            {
                "scene_index": 5,
                "chapter_label": "CALM REFRAME",
                "scene_type": "illustrated_stage",
                "mood": "calm_reveal",
                "narration": (
                    "Ek gehri saans lo, agla chhota step chuno, aur baaki noise ko yahin chhod do."
                    if is_hi
                    else "Take one slow breath, pick the single next honest step, and leave the extra noise behind."
                ),
                "headline_top": "GROUNDED NOW",
                "headline_bottom": "ONE SMALL STEP",
                "counter_value": "",
                "source_badge": "TAKEAWAY",
                "visual_prompt": "Warm peaceful sunlit illustrated window or glowing calm horizon, comforting palette, no text.",
                "sfx_cue": "pop",
                "camera_motion": "subtle_float",
            },
            {
                "scene_index": 6,
                "chapter_label": "YOUR STORY",
                "scene_type": "two_line_anton_title",
                "mood": "calm_reveal",
                "narration": (
                    "Aapka 'Day X' moment kaunsa tha? Comment mein batao aur save karke rakh lo."
                    if is_hi
                    else "Which moment feels like your own version of this? Share it in the comments below."
                ),
                "headline_top": "SHARE YOURS",
                "headline_bottom": "SAVE FOR LATER",
                "counter_value": "",
                "source_badge": "REPLACE STUDIO",
                "visual_prompt": "Minimalist storybook note card floating with warm golden glow, soft shadows, no text.",
                "sfx_cue": "whoosh",
                "camera_motion": "push_in",
            },
        ]

    return {
        "title": t,
        "hook_line": scenes[0]["narration"],
        "aspect_ratio": aspect_ratio,
        "scenes": scenes,
        "upload_package": {
            "youtube_title": f"{t} — Explained in {skill_dna.title} Style",
            "instagram_caption": (
                f"{t}\n\n"
                + (f"Simple breakdown in {skill_dna.title} style. Save karo & comment mein apna take likho!\n" if is_hi else f"Crisp breakdown rendered in {skill_dna.title} style. Save & share your take below!\n")
                + "Everything can be replaced, but not RePlace."
            ),
            "hashtags": [f"#{tag_slug}", "#RePlaceStudio", "#AIVideo", "#Shorts", "#Hinglish" if is_hi else "#Explainer"],
            "thumbnail_prompt": f"High-contrast {skill_dna.title} style thumbnail for '{t}', {' • '.join(skill_dna.dna_tags[:3])}, bold focal subject, clean space for 3-word headline.",
        },
    }


def _normalize_scene_plan(raw_plan: Dict[str, Any], topic: str, skill_dna: Any, language: str, aspect_ratio: str) -> Dict[str, Any]:
    """Validate and sanitize LLM-generated scene JSON so renderers never crash on missing keys."""
    fb = _build_fallback_scene_plan(topic, skill_dna, language, aspect_ratio)
    raw_scenes = raw_plan.get("scenes")
    if not isinstance(raw_scenes, list) or len(raw_scenes) < 2:
        return fb

    norm_scenes: List[Dict[str, Any]] = []
    for idx, sc in enumerate(raw_scenes[:10], start=1):
        if not isinstance(sc, dict):
            continue
        narr = re.sub(r"[#*_`]+", "", str(sc.get("narration") or "").strip())
        if not narr:
            continue
        st = str(sc.get("scene_type") or skill_dna.supported_scene_types[0]).strip().lower()
        if st not in _ALLOWED_SCENE_TYPES:
            st = skill_dna.supported_scene_types[0] if skill_dna.supported_scene_types else "two_line_anton_title"
        mood = str(sc.get("mood") or ("dark_tension" if idx <= 2 else "calm_reveal")).strip().lower()
        if mood not in _ALLOWED_MOODS:
            mood = "warm_editorial"
        sfx = str(sc.get("sfx_cue") or skill_dna.default_sfx).strip().lower()
        if sfx not in _ALLOWED_SFX:
            sfx = skill_dna.default_sfx if skill_dna.default_sfx in _ALLOWED_SFX else "whoosh"
        cam = str(sc.get("camera_motion") or "push_in").strip().lower()
        if cam not in _ALLOWED_CAMERAS:
            cam = "push_in"
        norm_scenes.append({
            "scene_index": idx,
            "chapter_label": str(sc.get("chapter_label") or f"BEAT {idx:02d}").strip()[:28],
            "scene_type": st,
            "mood": mood,
            "narration": narr[:260],
            "headline_top": str(sc.get("headline_top") or _short_topic_words(topic, 3)).strip()[:48],
            "headline_bottom": str(sc.get("headline_bottom") or "").strip()[:76],
            "counter_value": str(sc.get("counter_value") or "").strip()[:18],
            "source_badge": str(sc.get("source_badge") or "").strip()[:32],
            "visual_prompt": str(sc.get("visual_prompt") or f"Minimalist tactile illustration for {topic}, no text.").strip()[:280],
            "sfx_cue": sfx,
            "camera_motion": cam,
        })

    if len(norm_scenes) < 2:
        return fb

    up = raw_plan.get("upload_package") if isinstance(raw_plan.get("upload_package"), dict) else {}
    tags = up.get("hashtags")
    if not isinstance(tags, list) or not tags:
        tags = fb["upload_package"]["hashtags"]
    norm_tags = [str(tg).strip() if str(tg).strip().startswith("#") else f"#{str(tg).strip()}" for tg in tags[:10] if str(tg).strip()]

    return {
        "title": str(raw_plan.get("title") or topic).strip()[:90],
        "hook_line": str(raw_plan.get("hook_line") or norm_scenes[0]["narration"]).strip()[:200],
        "aspect_ratio": aspect_ratio,
        "scenes": norm_scenes,
        "upload_package": {
            "youtube_title": str(up.get("youtube_title") or fb["upload_package"]["youtube_title"]).strip()[:100],
            "instagram_caption": str(up.get("instagram_caption") or fb["upload_package"]["instagram_caption"]).strip()[:600],
            "hashtags": norm_tags or fb["upload_package"]["hashtags"],
            "thumbnail_prompt": str(up.get("thumbnail_prompt") or fb["upload_package"]["thumbnail_prompt"]).strip()[:320],
        },
    }


def generate_skill_scene_plan(
    topic: str,
    skill_dna: Any,
    language: str = "hinglish",
    aspect_ratio: str = "9:16",
    provider: str = "gemini",
) -> Dict[str, Any]:
    """Generate a skill-locked JSON Scene Plan via the user's BYOK LLM (or rich archetype fallback)."""
    p = (provider or "gemini").strip().lower()
    lang = "english" if str(language).lower() == "english" else "hinglish"
    master_prompt = _build_master_skill_prompt(topic, skill_dna, lang, aspect_ratio)
    sys_msg = (
        f"You are a precision JSON video director locked to the '{skill_dna.title}' ({skill_dna.skill_id}) skill. "
        "Output ONLY a single valid JSON object. No markdown explanation, no preamble."
    )
    user_msg = master_prompt

    raw_reply = ""
    used_provider = p
    detail_suffix = ""
    secret_key = ""
    error_note = ""

    try:
        if p == "gemini":
            key = get_env_value("GEMINI_API_KEY")
            secret_key = key
            if not key:
                raise RuntimeError("GEMINI_API_KEY not configured")
            model = get_env_value("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
            raw_reply, used_model = _call_gemini_interactions(
                api_key=key,
                model=model,
                user_prompt=user_msg,
                system_prompt=sys_msg,
                max_tokens=2200,
            )
            detail_suffix = f" ({used_model})"

        elif p == "claude":
            key = get_env_value("ANTHROPIC_API_KEY")
            secret_key = key
            if not key:
                raise RuntimeError("ANTHROPIC_API_KEY not configured")
            payload = {
                "model": "claude-3-5-haiku-latest",
                "max_tokens": 2200,
                "system": sys_msg,
                "messages": [{"role": "user", "content": user_msg}],
            }
            headers = {
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
            with httpx.Client(timeout=45.0) as client:
                resp = client.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
                resp.raise_for_status()
                raw_reply = resp.json()["content"][0]["text"].strip()

        elif p == "grok":
            key = get_env_value("XAI_API_KEY")
            secret_key = key
            if not key:
                raise RuntimeError("XAI_API_KEY not configured")
            raw_reply = _call_openai_compat(
                "https://api.x.ai/v1/chat/completions", key, "grok-2-latest", user_msg, system_prompt=sys_msg, max_tokens=2200
            )

        elif p == "openai":
            key = get_env_value("OPENAI_API_KEY")
            secret_key = key
            if not key:
                raise RuntimeError("OPENAI_API_KEY not configured")
            raw_reply = _call_openai_compat(
                "https://api.openai.com/v1/chat/completions", key, "gpt-4o-mini", user_msg, system_prompt=sys_msg, max_tokens=2200
            )

        elif p == "deepseek":
            key = get_env_value("DEEPSEEK_API_KEY")
            secret_key = key
            if not key:
                raise RuntimeError("DEEPSEEK_API_KEY not configured")
            raw_reply = _call_openai_compat(
                "https://api.deepseek.com/chat/completions", key, "deepseek-chat", user_msg, system_prompt=sys_msg, max_tokens=2200
            )

        elif p == "ollama":
            base_url = get_ollama_base_url()
            with httpx.Client(timeout=60.0) as client:
                tags_resp = client.get(f"{base_url}/api/tags")
                tags_resp.raise_for_status()
                models = tags_resp.json().get("models") or []
                model_name = models[0]["name"] if models else "llama3.2"
                gen_resp = client.post(
                    f"{base_url}/api/generate",
                    json={"model": model_name, "prompt": f"{sys_msg}\n\n{user_msg}", "stream": False},
                )
                gen_resp.raise_for_status()
                raw_reply = (gen_resp.json().get("response") or "").strip()
                detail_suffix = f" ({model_name})"
        else:
            raise RuntimeError(f"Unsupported provider: {p}")

        parsed = _extract_json_object(raw_reply)
        if not parsed:
            raise RuntimeError("LLM reply did not contain parseable JSON")
        plan = _normalize_scene_plan(parsed, topic, skill_dna, lang, aspect_ratio)
        return {
            "scene_plan": plan,
            "master_skill_prompt": master_prompt,
            "provider_used": used_provider,
            "demo_plan": False,
            "note": f"Skill-locked JSON ({len(plan['scenes'])} scenes) generated via {used_provider.upper()}{detail_suffix}.",
        }
    except Exception as exc:
        error_note = _redact_secret(str(exc), secret_key)
        plan = _build_fallback_scene_plan(topic, skill_dna, lang, aspect_ratio)
        return {
            "scene_plan": plan,
            "master_skill_prompt": master_prompt,
            "provider_used": "skill_blueprint_fallback",
            "demo_plan": True,
            "note": f"Used '{skill_dna.title}' offline skill blueprint ({len(plan['scenes'])} scenes) — {p.upper()}: {error_note}",
        }
