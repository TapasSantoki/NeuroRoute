import os
from dataclasses import dataclass

import httpx


class ProviderError(Exception):
    """Safe message for the UI. Never include request headers or server bodies."""


@dataclass
class Completion:
    text: str
    input_tokens: int | None
    output_tokens: int | None


class GroqProvider:
    def __init__(self):
        self.key = os.getenv("GROQ_API_KEY")
        self.models = {"small": os.getenv("SMALL_MODEL", "openai/gpt-oss-20b"),
                       "strong": os.getenv("STRONG_MODEL", "openai/gpt-oss-120b")}

    def generate(self, question, passages, tier="small"):
        if not self.key:
            raise ProviderError("Configure GROQ_API_KEY in the backend environment.")
        instruction = "Answer the question concisely."
        content = question
        if passages:
            instruction += (" Use only the supplied handbook sections. For deadlines, include the full "
                            "date, time and timezone when available. Cite each supporting section "
                            "as [REG-1] using its actual ID. If unsupported, reply exactly "
                            "'The handbook does not provide this information.'")
            content += "\n\nHandbook:\n" + "\n".join(f"[{p.section_id}] {p.text}" for p in passages)
        try:
            response = httpx.post("https://api.groq.com/openai/v1/chat/completions",
                                  headers={"Authorization": f"Bearer {self.key}"},
                                  json={"model": self.models[tier], "max_completion_tokens": 768,
                                        "messages": [{"role": "system", "content": instruction},
                                                     {"role": "user", "content": content}]}, timeout=30)
            response.raise_for_status()
            body = response.json()
            answer = body["choices"][0]["message"]["content"]
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("Empty answer")
            usage = body.get("usage") or {}
            return Completion(answer.strip(), usage.get("prompt_tokens"), usage.get("completion_tokens"))
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Groq returned HTTP {exc.response.status_code}. Check key, model and quota.") from exc
        except (httpx.RequestError, ValueError, IndexError, KeyError, TypeError) as exc:
            raise ProviderError("Groq request failed or returned an unreadable answer.") from exc
