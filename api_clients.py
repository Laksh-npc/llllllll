"""
api_clients.py -- API client wrappers for Gemini and Groq.

Provides unified interfaces for calling both LLM providers.
Handles retries, error handling, and cost tracking.
"""

import json
import time
from typing import Optional

from google import genai
from groq import Groq

from config import Config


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
        temperature: float = 0.7,
        max_tokens: int = 1024,
        retries: int = 2,
    ) -> dict:
        """Send a single prompt to Gemini and return the response.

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
                if attempt < retries:
                    time.sleep(2 ** attempt)  # exponential backoff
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
