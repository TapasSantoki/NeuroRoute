import asyncio
import json
import os
from dataclasses import dataclass

import httpx


class ProviderError(Exception):
    """Messages safe to include in a trace."""


@dataclass
class Completion:
    text: str
    input_tokens: int | None
    output_tokens: int | None


def messages_for(question, passages, step, draft="", feedback=""):
    instruction = ("Give a concise general-knowledge answer. For acronyms give the common meaning. "
                   "Only reply INSUFFICIENT_EVIDENCE if essential details are missing.")
    if passages:
        instruction = ("Use only the provided handbook. If unsupported reply INSUFFICIENT_EVIDENCE. "
                        "Cite each supporting section in separate square brackets as [REG-1] "
                        "using their actual IDs. Give full dates, times and zones for deadlines.")
    if step == "small_verify":
        instruction = ("Check whether the draft fully answers the question and all material claims follow "
                       "from the cited handbook passages. Reject unsupported claims, missing citations, "
                       "and requests for clarification. Return only JSON with supported (boolean), "
                       "reason (nonempty string) and evidence_ids (array of supporting section IDs).")
    content = {"question": question}
    if passages:
        content["passages"] = {p.section_id: p.text for p in passages}
    if draft:
        content["draft"] = draft
    if feedback:
        content["revision_instruction"] = feedback
    return [{"role": "system", "content": instruction},
            {"role": "user", "content": json.dumps(content, ensure_ascii=False)}]


class GroqProvider:
    def __init__(self):
        self.key = os.getenv("GROQ_API_KEY")
        self.models = {"small": os.getenv("SMALL_MODEL", "openai/gpt-oss-20b"),
                       "strong": os.getenv("STRONG_MODEL", "openai/gpt-oss-120b")}

    def complete(self, messages, tier, step, timeout, max_tokens):
        if not self.key:
            raise ProviderError("Configure GROQ_API_KEY in the backend environment.")
        payload = {"model": self.models[tier], "messages": messages, "max_completion_tokens": max_tokens}
        if step == "small_verify":
            payload["response_format"] = {"type": "json_object"}
        try:
            body = asyncio.run(self._post(payload, timeout))
            choice = body["choices"][0]
            text = choice["message"].get("content") or ""
            if choice.get("finish_reason") == "length":
                text = ""
            usage = body.get("usage") or {}
            return Completion(text.strip(), usage.get("prompt_tokens"), usage.get("completion_tokens"))
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 429:
                delay = exc.response.headers.get("retry-after", "60")
                seconds = float(delay) if delay.replace(".", "", 1).isdigit() else 60
                raise ProviderError(f"Groq returned HTTP 429; retry after {seconds} seconds.") from exc
            raise ProviderError(f"Groq returned HTTP {exc.response.status_code}. Check key, model and quota.") from exc
        except (httpx.TimeoutException, TimeoutError) as exc:
            raise TimeoutError("Provider deadline exceeded.") from exc
        except (httpx.RequestError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderError("Groq request failed or returned an unreadable answer.") from exc

    async def _post(self, payload, timeout):
        async with asyncio.timeout(timeout):
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post("https://api.groq.com/openai/v1/chat/completions", json=payload,
                                             headers={"Authorization": f"Bearer {self.key}"})
                response.raise_for_status()
                return response.json()

    def generate(self, question, passages, tier="small"):
        return self.complete(messages_for(question, passages, "answer"), tier, "answer", 30, 768)
