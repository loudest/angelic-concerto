"""
Angelic Maestro - Autonomous Multi-Provider AI Orchestration Agent.

Drives the full closed-loop symphonic production workflow from a natural-language brief:
  1. Loads workspace/plugin compositional skills (`rules/AGENTS.md` + `skills/*/SKILL.md`)
  2. Plans an original multi-movement Symphonic Blueprint via Gemini, OpenAI, Anthropic,
     local LM Studio, or deterministic offline mode (`--provider local`)
  3. Validates musical structure, pitch compasses, and exact sample duration
  4. Compiles the safe declarative blueprint (or runs an existing preset) -> `score.json`
  5. Renders all real studio-recorded orchestral stems via native Rust/Go/C++20 SFZ engine + 5-tier IR
  6. Builds, mixes & masters in ArtCraft SoundCraft (`--no-audio --control 0`)
  7. Runs acoustic & visual QC, self-critiques any failing mastering gates, auto-polishes
     bus headroom if needed, encodes 320 kbps MP3, and emits `MAESTRO_NOTES.md`.
"""

import glob
import ipaddress
import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict, Optional, Union

MAX_HTTP_RESPONSE_BYTES = 4 * 1024 * 1024
MAX_QC_PASSES = 5
_MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")
_GEMINI_MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
_BLOCKED_METADATA_HOSTS = {
    "metadata.google.internal",
    "metadata.goog",
    "metadata",
    "169.254.169.254",
    "100.100.100.200",
    "fd00:ec2::254",
}


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject HTTP redirects so validated API URLs cannot be redirected to internal/cleartext hosts."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(
            req.full_url,
            code,
            "HTTP redirects are disabled for LLM API requests",
            headers,
            fp,
        )


def _build_safe_opener(*, allow_http_loopback: bool = False) -> urllib.request.OpenerDirector:
    tls_ctx = ssl.create_default_context()
    tls_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    handlers = [
        urllib.request.HTTPSHandler(context=tls_ctx),
        _NoRedirectHandler(),
        urllib.request.HTTPErrorProcessor(),
    ]
    if allow_http_loopback:
        handlers.insert(0, urllib.request.HTTPHandler())
    opener = urllib.request.OpenerDirector()
    for h in handlers:
        opener.add_handler(h)
    return opener


def _validate_api_url(url: str, *, allow_http_loopback: bool = False) -> str:
    """Validate LLM endpoint URLs: enforce HTTPS for remote hosts and block SSRF/non-HTTP schemes."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("API URL must be a non-empty string.")
    raw = url.strip()
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise ValueError("API URL must not contain control characters.")
    parsed = urllib.parse.urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise ValueError(f"API URL is missing a valid hostname: {url!r}")
    if parsed.username or parsed.password:
        raise ValueError("API URL must not embed credentials.")
    if parsed.query or parsed.fragment:
        raise ValueError("API URL must not contain query strings or fragments.")
    try:
        _ = parsed.port
    except ValueError as exc:
        raise ValueError(f"API URL contains an invalid port: {url!r}") from exc
    if host in _BLOCKED_METADATA_HOSTS:
        raise ValueError(f"Blocked cloud metadata endpoint host: {host!r}")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None:
        if ip.is_link_local or ip.is_unspecified or ip.is_multicast:
            raise ValueError(f"Blocked link-local, unspecified, or multicast API host: {host!r}")
    if scheme == "https":
        return raw
    if scheme == "http" and allow_http_loopback and host in _LOOPBACK_HOSTS:
        return raw
    raise ValueError(
        f"Blocked insecure or unsupported API URL scheme/host: {url!r}. "
        "Use https:// (or http://127.0.0.1 / http://localhost for local LM Studio)."
    )


def _validate_model_name(model: str, *, path_safe: bool = False) -> str:
    rx = _GEMINI_MODEL_NAME_RE if path_safe else _MODEL_NAME_RE
    if not isinstance(model, str) or not rx.fullmatch(model) or ".." in model:
        raise ValueError(f"Invalid model identifier: {model!r}")
    return model


def _validate_header_secret(val: str, env_name: str) -> str:
    if not isinstance(val, str) or any(ch in val for ch in ("\r", "\n", "\x00")):
        raise ValueError(f"{env_name} contains invalid header control characters.")
    return val

from .blueprint_compiler import compile_blueprint_to_score
from .qc import analyze_master
from .renderer import render_score
from .sheet_music import export_sheet_music
from .soundcraft_bridge import (
    DEFAULT_BUS_CONFIGS,
    build_and_bounce_session,
    encode_mp3,
    open_session_in_soundcraft,
)
from .symphony_size import MAX_SYMPHONY_SIZE, MIN_SYMPHONY_SIZE, parse_symphony_size
from .validator import evaluate_qc_gates, validate_blueprint, validate_score_payload


BLUEPRINT_SCHEMA_PROMPT = """Return ONLY valid JSON (no markdown fences) matching this schema:
{
  "title": "Concise Symphonic Title",
  "album": "Album Name",
  "genre": "Orchestral Soundtrack",
  "symphony_size": 200,
  "conductor_notes": "2-3 sentences explaining the thematic arc, soloists, and key lifts.",
  "movements": [
    {
      "name": "I. Movement Title",
      "bars": 12,
      "bpm": 80,
      "rubato_ms": 20,
      "key": "D minor",
      "transpose": 0,
      "style": "pastoral|forest|omen|adventure|battle|nocturne|triumph|epilogue",
      "dynamics": 70,
      "chords": ["i", "IV_dor", "bVI", "bVII", "i", "bVII", "bVI", "V7"],
      "melody": [[0.0, 74, 1.5], [1.5, 76, 0.5], [2.0, 77, 1.0], [3.0, 81, 1.0]]
    }
  ]
}
Allowed symphony_size values: integer in [16, 200] or preset ("small"=35, "medium"=65, "large"=100, "x-large"=200).
Allowed chord symbols: i, IV_dor, bVI, bVII, bIII, iv, V7, v, bII, II7, IMaj, vi, iii, VMaj, IVMaj, trit.
Ensure melody MIDI pitches are in [48, 88] and beat offsets span 4-8 bars cleanly.
Choose clean integer BPMs so total movement durations match the user's requested length."""


def _repo_root() -> str:
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def load_skill_context(root_dir: Optional[str] = None) -> str:
    """Read rules/AGENTS.md and all skills/*/SKILL.md to ground the AI Maestro agent."""
    root = root_dir or _repo_root()
    chunks = []
    rules_p = os.path.join(root, "rules", "AGENTS.md")
    if os.path.isfile(rules_p):
        with open(rules_p, "r", encoding="utf-8") as f:
            chunks.append(f"## Core Rules\n{f.read().strip()}")
    for skill_p in sorted(glob.glob(os.path.join(root, "skills", "*", "SKILL.md"))):
        with open(skill_p, "r", encoding="utf-8") as f:
            chunks.append(f"## Skill: {os.path.basename(os.path.dirname(skill_p))}\n{f.read().strip()}")
    return "\n\n---\n\n".join(chunks)


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    candidates = []
    # Linear fence scanning (avoids regex backtracking on repeated unclosed code fences)
    fence_start = cleaned.find("```")
    if fence_start != -1:
        nl = cleaned.find("\n", fence_start + 3)
        if nl != -1:
            fence_end = cleaned.find("```", nl + 1)
            if fence_end != -1:
                candidates.append(cleaned[nl + 1:fence_end].strip())
    candidates.append(cleaned)
    decoder = json.JSONDecoder()
    for cand in candidates:
        pos = 0
        while True:
            start = cand.find("{", pos)
            if start == -1:
                break
            try:
                obj, _ = decoder.raw_decode(cand, start)
                if isinstance(obj, dict):
                    return obj
            except json.JSONDecodeError:
                pass
            pos = start + 1
    raise ValueError(f"LLM response did not contain a valid JSON object: {text[:300]}")


class LLMClient:
    """Zero-dependency multi-provider LLM client (Gemini, OpenAI, Anthropic, LM Studio, Local)."""

    def __init__(self, provider: str = "local", model: Optional[str] = None, base_url: Optional[str] = None):
        self.provider = provider.lower()
        self.model = model
        self.base_url = base_url

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict:
        if self.provider == "local":
            return self._local_deterministic_blueprint(user_prompt)
        if self.provider == "gemini":
            return self._call_gemini(system_prompt, user_prompt)
        if self.provider in ("openai", "lmstudio"):
            return self._call_openai_compat(system_prompt, user_prompt)
        if self.provider == "anthropic":
            return self._call_anthropic(system_prompt, user_prompt)
        raise ValueError(f"Unsupported provider '{self.provider}'. Use gemini|openai|anthropic|lmstudio|local.")

    def _http_post_json(
        self,
        url: str,
        payload: dict,
        headers: Dict[str, str],
        *,
        allow_http_loopback: bool = False,
    ) -> dict:
        safe_url = _validate_api_url(url, allow_http_loopback=allow_http_loopback)
        body = json.dumps(payload, allow_nan=False).encode("utf-8")
        req = urllib.request.Request(safe_url, data=body, headers=headers, method="POST")
        opener = _build_safe_opener(allow_http_loopback=allow_http_loopback)
        with opener.open(req, timeout=180) as resp:
            raw = resp.read(MAX_HTTP_RESPONSE_BYTES + 1)
            if len(raw) > MAX_HTTP_RESPONSE_BYTES:
                raise ValueError(f"LLM HTTP response exceeded {MAX_HTTP_RESPONSE_BYTES} bytes.")
            return json.loads(raw.decode("utf-8"))

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> dict:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise EnvironmentError("GEMINI_API_KEY is not set.")
        api_key = _validate_header_secret(api_key, "GEMINI_API_KEY")
        model = _validate_model_name(self.model or "gemini-2.5-pro", path_safe=True)
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        data = self._http_post_json(url, {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.7, "responseMimeType": "application/json"},
        }, {"Content-Type": "application/json", "x-goog-api-key": api_key})
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return _extract_json(text)

    def _call_openai_compat(self, system_prompt: str, user_prompt: str) -> dict:
        is_lms = self.provider == "lmstudio"
        base = (self.base_url or os.environ.get("LMSTUDIO_URL" if is_lms else "OPENAI_BASE_URL")
                or ("http://127.0.0.1:1234/v1" if is_lms else "https://api.openai.com/v1")).rstrip("/")
        base = _validate_api_url(base, allow_http_loopback=is_lms).rstrip("/")
        # Isolate LM Studio auth so OPENAI_API_KEY is never leaked to a local/plaintext server.
        api_key = os.environ.get("LMSTUDIO_API_KEY", "lm-studio") if is_lms else os.environ.get("OPENAI_API_KEY", "")
        if not api_key and not is_lms:
            raise EnvironmentError("OPENAI_API_KEY is not set.")
        api_key = _validate_header_secret(api_key, "LMSTUDIO_API_KEY" if is_lms else "OPENAI_API_KEY")
        model = _validate_model_name(self.model or ("local-model" if is_lms else "gpt-4.1"))
        data = self._http_post_json(f"{base}/chat/completions", {
            "model": model,
            "temperature": 0.7,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }, {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
            allow_http_loopback=is_lms)
        return _extract_json(data["choices"][0]["message"]["content"])

    def _call_anthropic(self, system_prompt: str, user_prompt: str) -> dict:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise EnvironmentError("ANTHROPIC_API_KEY is not set.")
        api_key = _validate_header_secret(api_key, "ANTHROPIC_API_KEY")
        model = _validate_model_name(self.model or "claude-sonnet-4-20250514")
        data = self._http_post_json("https://api.anthropic.com/v1/messages", {
            "model": model,
            "max_tokens": 4096,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }, {
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        })
        return _extract_json(data["content"][0]["text"])

    def _local_deterministic_blueprint(self, user_prompt: str) -> dict:
        """Offline deterministic maestro planner: parses duration/mood from prompt with zero API key."""
        brief_clean = user_prompt.split("for this request:\n", 1)[-1].split("\n\nFix these", 1)[0].strip()
        low = brief_clean.lower()
        m_min = re.search(r"(\d{1,4})\s*[-]?\s*(?:min(?:ute)?s?\b)", low)
        target_min = max(1, min(12, int(m_min.group(1)))) if m_min else 4
        is_boss = any(w in low for w in ("boss", "battle", "final fantasy", "epic", "apocalypse", "war"))
        is_mana = any(w in low for w in ("mana", "chrono", "forest", "pastoral", "village", "winter"))

        if target_min >= 6:
            movements = [
                {"name": "I. Dawn of the Ancient Canopy", "bars": 16, "bpm": 80, "rubato_ms": 22, "key": "D minor", "transpose": 0, "style": "pastoral", "dynamics": 66, "chords": ["i", "IV_dor", "bVI", "bVII", "i", "bVII", "bVI", "V7"]},
                {"name": "II. Whispering Woods", "bars": 24, "bpm": 96, "rubato_ms": 14, "key": "A minor", "transpose": -5, "style": "pastoral", "dynamics": 78, "chords": ["i", "bVII", "bVI", "bVII", "i", "v", "bVI", "V7"]},
                {"name": "III. Corridors of Light", "bars": 24, "bpm": 120, "rubato_ms": 6, "key": "E minor", "transpose": 2, "style": "forest", "dynamics": 94, "chords": ["i", "IV_dor", "bVI", "bVII", "bIII", "bVII", "i", "V7"]},
                {"name": "IV. Horizon of Eternity", "bars": 32, "bpm": 128, "rubato_ms": 5, "key": "D minor", "transpose": 0, "style": "adventure", "dynamics": 114, "chords": ["i", "bVI", "bVII", "i", "iv", "bVI", "bVII", "V7"]},
                {"name": "V. Storm at the Summit", "bars": 36, "bpm": 144, "rubato_ms": 4, "key": "F# minor", "transpose": 4, "style": "battle", "dynamics": 124, "chords": ["i", "bII", "bVI", "V7", "i", "bVI", "bVII", "V7"]},
                {"name": "VI. Starlight Nocturne", "bars": 16, "bpm": 80, "rubato_ms": 26, "key": "G major", "transpose": 5, "style": "nocturne", "dynamics": 60, "chords": ["IMaj", "vi", "IV_dor", "VMaj", "iii", "vi", "IV_dor", "VMaj"]},
                {"name": "VII. Celestial Awakening", "bars": 24, "bpm": 96, "rubato_ms": 12, "key": "D major", "transpose": 0, "style": "triumph", "dynamics": 120, "chords": ["IMaj", "vi", "IV_dor", "VMaj", "IMaj", "bVI", "bVII", "IMaj"]},
                {"name": "VIII. Eternal Echoes", "bars": 9, "bpm": 60, "rubato_ms": 24, "key": "D major", "transpose": 0, "style": "epilogue", "dynamics": 68, "chords": ["IMaj", "bVI", "bVII", "IMaj"]},
            ]
        elif is_boss and not is_mana:
            movements = [
                {"name": "I. Crystal Prelude", "bars": 8, "bpm": 80, "rubato_ms": 22, "key": "C minor", "transpose": -2, "style": "pastoral", "dynamics": 64, "chords": ["i", "bVI", "bVII", "V7"]},
                {"name": "II. Omen of the Eclipse", "bars": 8, "bpm": 80, "rubato_ms": 14, "key": "C minor", "transpose": -2, "style": "omen", "dynamics": 98, "chords": ["i", "bII", "i", "trit", "bVI", "bII", "bVII", "V7"]},
                {"name": "III. Clash of Realms", "bars": 28, "bpm": 140, "rubato_ms": 5, "key": "D minor", "transpose": 0, "style": "battle", "dynamics": 118, "chords": ["i", "bVI", "bVII", "i", "iv", "bVI", "bVII", "V7"]},
                {"name": "IV. Memory of Light", "bars": 10, "bpm": 80, "rubato_ms": 24, "key": "F major", "transpose": 3, "style": "nocturne", "dynamics": 62, "chords": ["IMaj", "vi", "IVMaj", "VMaj"]},
                {"name": "V. Apotheosis", "bars": 36, "bpm": 144, "rubato_ms": 4, "key": "F# minor", "transpose": 4, "style": "battle", "dynamics": 126, "chords": ["i", "bII", "bVI", "V7", "i", "bVI", "bVII", "V7"]},
                {"name": "VI. Radiant Finale", "bars": 18, "bpm": 80, "rubato_ms": 18, "key": "D major", "transpose": 0, "style": "triumph", "dynamics": 118, "chords": ["IMaj", "vi", "bVI", "bVII", "IMaj"]},
            ]
        else:
            movements = [
                {"name": "I. Morning Mist", "bars": 12, "bpm": 80, "rubato_ms": 22, "key": "D minor", "transpose": 0, "style": "pastoral", "dynamics": 64, "chords": ["i", "IV_dor", "bVI", "bVII"]},
                {"name": "II. Canopy Trail", "bars": 24, "bpm": 120, "rubato_ms": 6, "key": "E minor", "transpose": 2, "style": "forest", "dynamics": 94, "chords": ["i", "IV_dor", "bVI", "bVII", "bIII", "bVII", "i", "V7"]},
                {"name": "III. Wings Across Time", "bars": 32, "bpm": 128, "rubato_ms": 5, "key": "D minor", "transpose": 0, "style": "adventure", "dynamics": 116, "chords": ["i", "bVI", "bVII", "i", "iv", "bVI", "bVII", "V7"]},
                {"name": "IV. Moonlight Reflection", "bars": 12, "bpm": 80, "rubato_ms": 24, "key": "G major", "transpose": 5, "style": "nocturne", "dynamics": 62, "chords": ["IMaj", "vi", "IV_dor", "VMaj"]},
                {"name": "V. Dawn of Eternity", "bars": 16, "bpm": 96, "rubato_ms": 14, "key": "D major", "transpose": 0, "style": "triumph", "dynamics": 120, "chords": ["IMaj", "vi", "bVI", "bVII", "IMaj"]},
                {"name": "VI. Gentle Sunset", "bars": 5, "bpm": 60, "rubato_ms": 24, "key": "D major", "transpose": 0, "style": "epilogue", "dynamics": 66, "chords": ["IMaj", "bVI", "bVII", "IMaj"]},
            ]

        # Scale bar counts to match requested minute duration cleanly when target_min differs from template length.
        target_sec = float(target_min * 60)
        cur_sec = sum(m["bars"] * 240.0 / float(m["bpm"]) for m in movements)
        if abs(cur_sec - target_sec) > 1.0:
            scale = target_sec / cur_sec
            for idx, mv in enumerate(movements):
                min_b = 4 if idx == len(movements) - 1 else 2
                mv["bars"] = max(min_b, min(64, int(round(mv["bars"] * scale))))
            for _ in range(32):
                cur_sec = sum(m["bars"] * 240.0 / float(m["bpm"]) for m in movements)
                err = target_sec - cur_sec
                if abs(err) <= 0.75:
                    break
                step = 1 if err > 0 else -1
                best_idx = None
                best_rem = abs(err)
                for idx, mv in enumerate(movements):
                    min_b = 4 if idx == len(movements) - 1 else 2
                    cand_b = mv["bars"] + step
                    if min_b <= cand_b <= 64:
                        rem = abs(err - step * (240.0 / float(mv["bpm"])))
                        if rem < best_rem - 1e-6:
                            best_rem = rem
                            best_idx = idx
                if best_idx is None:
                    break
                movements[best_idx]["bars"] += step

        short_brief = brief_clean[:60].rsplit(" ", 1)[0].strip() if len(brief_clean) > 60 else brief_clean
        bp_size: Union[int, str] = 200
        m_sz = re.search(r"\b(\d{1,4})\s*[-]?\s*(?:piece|pieces|person|musicians?|players?)\b", low)
        if m_sz:
            cand_n = int(m_sz.group(1))
            bp_size = max(MIN_SYMPHONY_SIZE, min(MAX_SYMPHONY_SIZE, cand_n))
        elif re.search(r"\b(?:x-?large|extra[- ]large)\b", low):
            bp_size = 200
        elif re.search(r"\b(?:small|chamber)\b", low):
            bp_size = 35
        elif re.search(r"\b(?:medium|studio)\b", low):
            bp_size = 65
        elif re.search(r"\b(?:large|philharmonic)\b", low):
            bp_size = 100
        return {
            "title": f"Angelic Concerto: {short_brief.title()}",
            "album": "Angelic Concerto Autonomous Suite",
            "genre": "Orchestral Symphonic Soundtrack",
            "symphony_size": bp_size,
            "conductor_notes": f"Autonomously planned multi-movement {bp_size}-piece symphonic suite for brief: '{brief_clean}'.",
            "movements": movements,
        }


class AngelicMaestroAgent:
    """Closed-loop Autonomous AI Symphonic Composition, Rendering, Mixing & QC Agent."""

    def __init__(self, provider: str = "local", model: Optional[str] = None,
                 base_url: Optional[str] = None, sso_dir: Optional[str] = None,
                 soundcraft_bin: Optional[str] = None, engine_backend: Optional[str] = None,
                 symphony_size: Optional[Union[int, str]] = None):
        self.llm = LLMClient(provider=provider, model=model, base_url=base_url)
        self.sso_dir = sso_dir
        self.soundcraft_bin = soundcraft_bin
        self.engine_backend = engine_backend
        self.symphony_size = symphony_size
        self.skill_context = load_skill_context()

    def plan_blueprint(self, brief: str, max_retries: int = 2) -> dict:
        system = (
            "You are Angelic Maestro, a master orchestral composer and audio engineer. "
            "Follow the loaded Angelic Concerto compositional rules and skills strictly.\n\n"
            f"{self.skill_context}\n\n{BLUEPRINT_SCHEMA_PROMPT}"
        )
        prompt = f"Compose an original concert grand symphonic blueprint for this request:\n{brief}"
        last_errs = []
        for attempt in range(max_retries + 1):
            if last_errs:
                prompt += f"\n\nFix these validation errors from the previous draft: {last_errs}"
            bp = self.llm.complete_json(system, prompt)
            errs = validate_blueprint(bp)
            if not errs:
                return bp
            last_errs = errs
        raise RuntimeError(f"Agent failed to produce a valid blueprint after retries: {last_errs}")

    def run(self, brief: str, out_dir: str, render_audio: bool = True, mix_soundcraft: bool = True,
            open_gui: bool = False, max_qc_passes: int = 2, export_sheet: bool = False,
            symphony_size: Optional[Union[int, str]] = None) -> dict:
        """Execute the full autonomous Plan -> Compile -> (Sheet) -> Render -> Mix -> QC -> Auto-Polish loop."""
        if not (1 <= int(max_qc_passes) <= MAX_QC_PASSES):
            raise ValueError(f"max_qc_passes must be in [1, {MAX_QC_PASSES}] (got {max_qc_passes}).")
        out = os.path.abspath(out_dir)
        os.makedirs(out, exist_ok=True)

        size_override = symphony_size if symphony_size is not None else self.symphony_size
        if size_override is not None:
            parse_symphony_size(size_override)

        # 1. Plan & Validate Blueprint
        bp = self.plan_blueprint(brief)
        if size_override is not None:
            bp["symphony_size"] = parse_symphony_size(size_override)[0]
        bp_path = os.path.join(out, "blueprint.json")
        with open(bp_path, "w") as f:
            json.dump(bp, f, indent=2)

        # 2. Compile Safe Declarative Blueprint -> Scaled N-Piece Score JSON
        score_path = os.path.join(out, "score.json")
        score = compile_blueprint_to_score(bp, score_path, symphony_size=size_override)
        score_errs = validate_score_payload(score)
        if score_errs:
            raise RuntimeError(f"Compiled score failed validation: {score_errs}")

        report = {
            "brief": brief,
            "provider": self.llm.provider,
            "title": bp["title"],
            "symphony_size": score.get("symphony_size"),
            "blueprint_path": bp_path,
            "score_path": score_path,
            "duration_sec": score["total_seconds"],
            "track_count": len(score["tracks"]),
            "passes": [],
        }

        if export_sheet:
            report["sheet_music"] = export_sheet_music(score_path, out_dir=os.path.join(out, "sheet_music"))

        if not render_audio:
            self._write_maestro_notes(out, bp, report)
            return report

        # 3. Render Real Studio Stems via Native Rust / Go / C++20 Engine + 5-Tier Concert Hall IR
        stems_dir = os.path.join(out, "stems")
        if self.engine_backend:
            render_score(score_path, out_dir=stems_dir, sso_dir=self.sso_dir, backend=self.engine_backend)
        else:
            render_score(score_path, out_dir=stems_dir, sso_dir=self.sso_dir)
        report["stems_dir"] = stems_dir

        if not mix_soundcraft:
            self._write_maestro_notes(out, bp, report)
            return report

        # 4. Closed-Loop SoundCraft Mix -> QC -> Autonomous Self-Critique & Auto-Polish!
        scraft_path = os.path.join(out, "master.scraft")
        wav_path = os.path.join(out, "master_48k24b.wav")
        mp3_path = os.path.join(out, "master_320k.mp3")
        png_path = os.path.join(out, "master_qc.png")

        for p_idx in range(1, max_qc_passes + 1):
            mix_res = build_and_bounce_session(
                score_path, stems_dir, scraft_path, wav_path,
                soundcraft_bin=self.soundcraft_bin,
                clear_cached_audio_files=(p_idx > 1),
            )
            qc_stats = analyze_master(wav_path, score_json_path=score_path, out_png=png_path)
            passed, findings, bus_deltas = evaluate_qc_gates(qc_stats, mix_res.get("bounce"))
            report["passes"].append({
                "pass": p_idx, "passed": passed, "findings": findings,
                "bounce": mix_res.get("bounce"), "health": mix_res.get("health"),
                "qc": {k: v for k, v in qc_stats.items() if k != "sections"},
            })
            if not bus_deltas or p_idx == max_qc_passes:
                break
            # Apply autonomous mastering bus adjustments to score.json before next pass
            self._apply_bus_deltas(score_path, bus_deltas)

        encode_mp3(wav_path, mp3_path, metadata=score.get("metadata"))
        report.update({"session_path": scraft_path, "wav_path": wav_path, "mp3_path": mp3_path, "qc_png": png_path})

        if open_gui:
            open_session_in_soundcraft(scraft_path)

        self._write_maestro_notes(out, bp, report)
        return report

    def _apply_bus_deltas(self, score_path: str, deltas: Dict[str, float]):
        with open(score_path, "r") as f:
            spec = json.load(f)
        bcs = spec.get("bus_configs") or [dict(b) for b in DEFAULT_BUS_CONFIGS]
        all_delta = deltas.get("__all__", 0.0)
        for b in bcs:
            b["fader_db"] = round(float(b.get("fader_db", -3.0)) + all_delta + deltas.get(b["name"], 0.0), 2)
        spec["bus_configs"] = bcs
        with open(score_path, "w") as f:
            json.dump(spec, f)

    def _write_maestro_notes(self, out_dir: str, bp: dict, report: dict):
        with open(os.path.join(out_dir, "agent_session_report.json"), "w") as f:
            json.dump(report, f, indent=2)
        sz = report.get("symphony_size") or {}
        sz_str = f"{sz.get('musicians', 200)} musicians ({sz.get('tier', 'x-large')})" if sz else "200 musicians (x-large)"
        lines = [
            f"# {bp['title']}",
            "",
            f"- **Brief:** {report['brief']}",
            f"- **Provider:** `{report['provider']}`",
            f"- **Symphony Size:** `{sz_str}`",
            f"- **Duration:** `{report['duration_sec']:.3f} s` | **Stems:** `{report['track_count']}`",
            f"- **Conductor Notes:** {bp.get('conductor_notes', '')}",
            "",
            "## Movements",
        ]
        for mv in bp.get("movements", []):
            lines.append(f"- **{mv['name']}** - `{mv['bars']}` bars @ `{mv['bpm']} BPM` ({mv.get('key', '')}, `{mv.get('style', '')}`)")
        if report["passes"]:
            last = report["passes"][-1]
            lines += ["", "## Mastering QC Result", f"- **Passed:** `{last['passed']}`"]
            if last.get("bounce"):
                b = last["bounce"]
                lines.append(f"- **LUFS:** `{b.get('lufs', 0):.2f}` | **Peak:** `{b.get('peak_db', 0):+.2f} dBFS` | **True Peak:** `{b.get('true_peak_db', 0):+.2f} dBTP`")
            for fnd in last.get("findings", []):
                lines.append(f"- {fnd}")
        if report.get("sheet_music"):
            lines += ["", "## Exported Sheet Music"]
            for fmt, info in sorted(report["sheet_music"].get("outputs", {}).items()):
                lines.append(f"- **{fmt.upper()}:** `{info['path']}`")
        with open(os.path.join(out_dir, "MAESTRO_NOTES.md"), "w") as f:
            f.write("\n".join(lines) + "\n")
