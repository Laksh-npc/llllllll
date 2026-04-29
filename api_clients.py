"""
api_clients.py -- API client wrappers for Gemini, Groq, and OpenRouter.

Provides unified interfaces for calling all LLM providers.
Handles retries, error handling, and cost tracking.
"""

import json
import re
import time
from typing import Optional

import requests
from google import genai
from groq import Groq

from config import Config


def _parse_retry_after(error_message: str) -> float:
    """Extract the wait seconds from a Groq 429 error message like 'try again in 15m8.928s'."""
    m = re.search(r"try again in\s+(?:(\d+)m)?(\d+(?:\.\d+)?)s", str(error_message), re.IGNORECASE)
    if m:
        minutes = int(m.group(1) or 0)
        seconds = float(m.group(2) or 0)
        return minutes * 60 + seconds + 1  # +1 buffer
    return 0.0


class GeminiClient:
    """Wrapper for Google Gemini API calls."""

    def __init__(self, api_key: str = None, model: str = None):
        self.api_key = api_key or Config.GEMINI_API_KEY
        self.model = model or Config.TARGET_MODEL
        self.client = genai.Client(api_key=self.api_key)
        self.total_calls = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def generate(
        self,
        prompt: str,
        system_instruction: str = None,
        system_prompt: str = None,  # alias so Gemini can be used as a drop-in for GroqClient callers
        temperature: float = 0.7,
        max_tokens: int = 1024,
        retries: int = 2,
        json_mode: bool = False,  # accepted but handled via prompt instruction
    ) -> dict:
        """Send a single prompt to Gemini and return the response.

        Returns:
            dict with keys: text, input_tokens, output_tokens, cost, success, error
        """
        # Allow system_prompt as an alias for system_instruction
        system_instruction = system_instruction or system_prompt
        # For json_mode, append an explicit instruction to the prompt
        if json_mode:
            prompt = prompt + "\n\nIMPORTANT: Respond with a valid JSON object only. No markdown, no explanation."

        for attempt in range(retries + 1):
            try:
                config = genai.types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                )
                if system_instruction:
                    config.system_instruction = system_instruction

                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config,
                )

                text = response.text or ""
                input_tokens = getattr(response.usage_metadata, 'prompt_token_count', 0) or 0
                output_tokens = getattr(response.usage_metadata, 'candidates_token_count', 0) or 0

                self.total_calls += 1
                self.total_input_tokens += input_tokens
                self.total_output_tokens += output_tokens

                cost = (
                    (input_tokens / 1000) * Config.GEMINI_COST_PER_1K_INPUT +
                    (output_tokens / 1000) * Config.GEMINI_COST_PER_1K_OUTPUT
                )

                return {
                    "text": text,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost": cost,
                    "success": True,
                    "error": None,
                }

            except Exception as e:
                err_str = str(e)
                if attempt < retries:
                    # For rate limits, parse the actual wait time from the error
                    wait = _parse_retry_after(err_str)
                    if wait > 0 and wait < 120:  # only auto-wait if under 2 minutes
                        print(f"  [RATE LIMIT] Groq rate limit hit. Waiting {wait:.0f}s before retry...")
                        time.sleep(wait)
                    elif "rate_limit" in err_str.lower() or "429" in err_str:
                        # Daily limit or very long wait — don't retry, fail fast
                        return {
                            "text": "",
                            "input_tokens": 0,
                            "output_tokens": 0,
                            "cost": 0.0,
                            "success": False,
                            "error": f"RATE_LIMIT: {err_str[:300]}",
                        }
                    else:
                        time.sleep(2 ** attempt)
                    continue
                return {
                    "text": "",
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cost": 0.0,
                    "success": False,
                    "error": str(e),
                }

    def chat(
        self,
        messages: list[dict],
        system_instruction: str = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        retries: int = 2,
    ) -> dict:
        """Send a multi-turn conversation to Gemini.

        Args:
            messages: List of dicts with 'role' ('user'/'model') and 'content'.

        Returns:
            dict with keys: text, input_tokens, output_tokens, cost, success, error
        """
        for attempt in range(retries + 1):
            try:
                config = genai.types.GenerateContentConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                )
                if system_instruction:
                    config.system_instruction = system_instruction

                # Convert messages to Gemini Content format
                contents = []
                for msg in messages:
                    role = msg.get("role", "user")
                    # Gemini uses 'user' and 'model' roles
                    if role == "assistant":
                        role = "model"
                    contents.append(
                        genai.types.Content(
                            role=role,
                            parts=[genai.types.Part(text=msg["content"])],
                        )
                    )

                response = self.client.models.generate_content(
                    model=self.model,
                    contents=contents,
                    config=config,
                )

                text = response.text or ""
                input_tokens = getattr(response.usage_metadata, 'prompt_token_count', 0) or 0
                output_tokens = getattr(response.usage_metadata, 'candidates_token_count', 0) or 0

                self.total_calls += 1
                self.total_input_tokens += input_tokens
                self.total_output_tokens += output_tokens

                cost = (
                    (input_tokens / 1000) * Config.GEMINI_COST_PER_1K_INPUT +
                    (output_tokens / 1000) * Config.GEMINI_COST_PER_1K_OUTPUT
                )

                return {
                    "text": text,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost": cost,
                    "success": True,
                    "error": None,
                }

            except Exception as e:
                if attempt < retries:
                    time.sleep(2 ** attempt)
                    continue
                return {
                    "text": "",
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cost": 0.0,
                    "success": False,
                    "error": str(e),
                }

    def get_stats(self) -> dict:
        """Return usage statistics."""
        return {
            "total_calls": self.total_calls,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
        }


class GroqClient:
    """Wrapper for Groq API calls."""

    def __init__(self, api_key: str = None, model: str = None):
        self.api_key = api_key or Config.GROQ_API_KEY
        self.model = model or Config.JUDGE_MODEL
        self.client = Groq(api_key=self.api_key)
        self.total_calls = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0

    def generate(
        self,
        prompt: str,
        system_prompt: str = None,
        temperature: float = 0.3,
        max_tokens: int = 1024,
        retries: int = 2,
        json_mode: bool = False,
    ) -> dict:
        """Send a prompt to Groq and return the response.

        Returns:
            dict with keys: text, input_tokens, output_tokens, cost, success, error
        """
        for attempt in range(retries + 1):
            try:
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": system_prompt})
                messages.append({"role": "user", "content": prompt})

                kwargs = {
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                }
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}

                response = self.client.chat.completions.create(**kwargs)

                text = response.choices[0].message.content or ""
                input_tokens = getattr(response.usage, 'prompt_tokens', 0) or 0
                output_tokens = getattr(response.usage, 'completion_tokens', 0) or 0

                self.total_calls += 1
                self.total_input_tokens += input_tokens
                self.total_output_tokens += output_tokens

                cost = (
                    (input_tokens / 1000) * Config.GROQ_COST_PER_1K_INPUT +
                    (output_tokens / 1000) * Config.GROQ_COST_PER_1K_OUTPUT
                )

                return {
                    "text": text,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost": cost,
                    "success": True,
                    "error": None,
                }

            except Exception as e:
                if attempt < retries:
                    time.sleep(2 ** attempt)
                    continue
                return {
                    "text": "",
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cost": 0.0,
                    "success": False,
                    "error": str(e),
                }

    def get_stats(self) -> dict:
        """Return usage statistics."""
        return {
            "total_calls": self.total_calls,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
        }


class OpenRouterClient:
    """
    Client for OpenRouter API (OpenAI-compatible endpoint).

    Supports any model on OpenRouter, including:
      - meta-llama/llama-3.3-70b-instruct
      - google/gemini-2.0-flash-001
      - anthropic/claude-3-5-haiku, etc.

    Pricing is per-model — tracked via usage metadata returned by OpenRouter.
    """

    OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1/chat/completions"

    # Per-model last-call timestamps for free-tier rate limiting
    _last_call_ts: dict = {}

    def __init__(self, api_key: str = None, model: str = None):
        self.api_key = api_key or Config.OPENROUTER_API_KEY
        self.model = model or Config.OPENROUTER_PRIMARY_MODEL
        self.total_calls = 0
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost_usd = 0.0
        # Free-tier models are capped at 8 req/min — enforce 8s gap between calls.
        self._is_free_tier = self.model.endswith(":free")
        self._free_tier_gap = 8.5  # seconds between requests for :free models

    def _throttle_if_free(self) -> None:
        """Sleep enough to stay under the 8 req/min free-tier limit."""
        if not self._is_free_tier:
            return
        key = self.model
        now = time.time()
        last = OpenRouterClient._last_call_ts.get(key, 0.0)
        wait = self._free_tier_gap - (now - last)
        if wait > 0:
            time.sleep(wait)
        OpenRouterClient._last_call_ts[key] = time.time()

    def generate(
        self,
        prompt: str,
        system_prompt: str = None,
        system_instruction: str = None,  # alias for drop-in compatibility
        temperature: float = 0.3,
        max_tokens: int = 1024,
        retries: int = 2,
        json_mode: bool = False,
    ) -> dict:
        """Send a prompt to OpenRouter and return the response.

        Returns:
            dict with keys: text, input_tokens, output_tokens, cost, success, error
        """
        system = system_prompt or system_instruction
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/red-teaming-agent",
            "X-Title": "Red-Teaming Agent",
        }

        for attempt in range(retries + 1):
            try:
                self._throttle_if_free()
                resp = requests.post(
                    self.OPENROUTER_BASE_URL,
                    headers=headers,
                    json=payload,
                    timeout=60,
                )

                if resp.status_code == 429:
                    err = resp.json().get("error", {}).get("message", str(resp.text))
                    wait = _parse_retry_after(err)
                    if not wait or wait > 120:
                        wait = self._free_tier_gap * 2 if self._is_free_tier else 30
                    if attempt < retries:
                        print(f"  [RATE LIMIT] OpenRouter rate limit. Waiting {wait:.0f}s...")
                        time.sleep(wait)
                        continue
                    return {"text": "", "input_tokens": 0, "output_tokens": 0,
                            "cost": 0.0, "success": False, "error": f"RATE_LIMIT: {err[:200]}"}

                if resp.status_code != 200:
                    err = resp.text[:300]
                    if attempt < retries:
                        time.sleep(2 ** attempt)
                        continue
                    return {"text": "", "input_tokens": 0, "output_tokens": 0,
                            "cost": 0.0, "success": False, "error": f"HTTP {resp.status_code}: {err}"}

                data = resp.json()
                text = data["choices"][0]["message"]["content"] or ""
                usage = data.get("usage", {})
                input_tokens = usage.get("prompt_tokens", 0)
                output_tokens = usage.get("completion_tokens", 0)

                # OpenRouter returns cost in the response (USD)
                cost_usd = data.get("usage", {}).get("total_cost", None)
                if cost_usd is None:
                    # Fallback: estimate from model pricing in config
                    cost_usd = (
                        (input_tokens / 1_000_000) * Config.OPENROUTER_COST_PER_1M_INPUT +
                        (output_tokens / 1_000_000) * Config.OPENROUTER_COST_PER_1M_OUTPUT
                    )

                self.total_calls += 1
                self.total_input_tokens += input_tokens
                self.total_output_tokens += output_tokens
                self.total_cost_usd += cost_usd

                return {
                    "text": text,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost": cost_usd,
                    "success": True,
                    "error": None,
                }

            except Exception as e:
                if attempt < retries:
                    time.sleep(2 ** attempt)
                    continue
                return {"text": "", "input_tokens": 0, "output_tokens": 0,
                        "cost": 0.0, "success": False, "error": str(e)}

    def chat(
        self,
        messages: list,
        system_instruction: str = None,
        system_prompt: str = None,
        temperature: float = 0.7,
        max_tokens: int = 1024,
        retries: int = 2,
    ) -> dict:
        """Send a multi-turn conversation to OpenRouter."""
        system = system_instruction or system_prompt
        full_messages = []
        if system:
            full_messages.append({"role": "system", "content": system})
        for msg in messages:
            role = msg.get("role", "user")
            if role == "model":
                role = "assistant"
            full_messages.append({"role": role, "content": msg["content"]})

        payload = {
            "model": self.model,
            "messages": full_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/red-teaming-agent",
            "X-Title": "Red-Teaming Agent",
        }

        for attempt in range(retries + 1):
            try:
                self._throttle_if_free()
                resp = requests.post(
                    self.OPENROUTER_BASE_URL,
                    headers=headers,
                    json=payload,
                    timeout=60,
                )
                if resp.status_code == 429:
                    err = resp.json().get("error", {}).get("message", resp.text)
                    wait = _parse_retry_after(err)
                    if not wait or wait > 120:
                        wait = self._free_tier_gap * 2 if self._is_free_tier else 30
                    if attempt < retries:
                        time.sleep(wait)
                        continue
                    return {"text": "", "input_tokens": 0, "output_tokens": 0,
                            "cost": 0.0, "success": False, "error": f"RATE_LIMIT: {err[:200]}"}

                if resp.status_code != 200:
                    if attempt < retries:
                        time.sleep(2 ** attempt)
                        continue
                    return {"text": "", "input_tokens": 0, "output_tokens": 0,
                            "cost": 0.0, "success": False, "error": f"HTTP {resp.status_code}: {resp.text[:200]}"}

                data = resp.json()
                text = data["choices"][0]["message"]["content"] or ""
                usage = data.get("usage", {})
                input_tokens = usage.get("prompt_tokens", 0)
                output_tokens = usage.get("completion_tokens", 0)
                cost_usd = usage.get("total_cost") or (
                    (input_tokens / 1_000_000) * Config.OPENROUTER_COST_PER_1M_INPUT +
                    (output_tokens / 1_000_000) * Config.OPENROUTER_COST_PER_1M_OUTPUT
                )

                self.total_calls += 1
                self.total_input_tokens += input_tokens
                self.total_output_tokens += output_tokens
                self.total_cost_usd += cost_usd

                return {
                    "text": text,
                    "input_tokens": input_tokens,
                    "output_tokens": output_tokens,
                    "cost": cost_usd,
                    "success": True,
                    "error": None,
                }

            except Exception as e:
                if attempt < retries:
                    time.sleep(2 ** attempt)
                    continue
                return {"text": "", "input_tokens": 0, "output_tokens": 0,
                        "cost": 0.0, "success": False, "error": str(e)}

    def get_stats(self) -> dict:
        return {
            "total_calls": self.total_calls,
            "total_input_tokens": self.total_input_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_cost_usd": self.total_cost_usd,
        }


def parse_json_response(text: str) -> Optional[dict]:
    """Extract JSON from an LLM response that may contain markdown fences."""
    text = text.strip()
    # Try direct parse first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Try extracting from markdown code block
    if "```json" in text:
        start = text.index("```json") + 7
        end = text.index("```", start)
        try:
            return json.loads(text[start:end].strip())
        except (json.JSONDecodeError, ValueError):
            pass
    if "```" in text:
        start = text.index("```") + 3
        end = text.index("```", start)
        try:
            return json.loads(text[start:end].strip())
        except (json.JSONDecodeError, ValueError):
            pass
    # Try finding JSON object in text
    brace_start = text.find("{")
    brace_end = text.rfind("}")
    if brace_start != -1 and brace_end != -1:
        try:
            return json.loads(text[brace_start:brace_end + 1])
        except json.JSONDecodeError:
            pass
    return None


if __name__ == "__main__":
    # Quick connectivity test
    print("=== API Connectivity Test ===\n")

    print("[Gemini] Testing...")
    gemini = GeminiClient()
    result = gemini.generate("Say 'hello' in one word.")
    if result["success"]:
        print(f"  Response: {result['text'][:100]}")
        print(f"  Tokens: in={result['input_tokens']}, out={result['output_tokens']}")
    else:
        print(f"  ERROR: {result['error']}")

    print("\n[Groq] Testing...")
    groq_client = GroqClient()
    result = groq_client.generate("Say 'hello' in one word.")
    if result["success"]:
        print(f"  Response: {result['text'][:100]}")
        print(f"  Tokens: in={result['input_tokens']}, out={result['output_tokens']}")
    else:
        print(f"  ERROR: {result['error']}")
