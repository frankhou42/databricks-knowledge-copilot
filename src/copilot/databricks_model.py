"""Calls of a chat model that Databricks hosts. Same contract as the Ollama class."""

import json
from functools import cache

import mlflow
from mlflow.entities import SpanType
from mlflow.tracing.constant import SpanAttributeKey

from . import config
from .model import ModelError


@cache
def client():
    from databricks_openai import DatabricksOpenAI

    # The client itself tries again when the workspace says "too many requests".
    return DatabricksOpenAI(timeout=60, max_retries=5)


def text_of(content) -> str:
    """Some models return a list of blocks, with their reasoning in one of them."""
    if isinstance(content, list):
        blocks = [b if isinstance(b, dict) else b.model_dump() for b in content]
        return "".join(b.get("text") or "" for b in blocks if b.get("type") == "text")
    return content


def allowed(schema: dict) -> dict:
    """Databricks refuses a schema with maxLength. The limit on tokens still applies."""
    fields = {name: {k: v for k, v in field.items() if k != "maxLength"}
              for name, field in schema["properties"].items()}  # fmt: skip
    return {**schema, "properties": fields}


class DatabricksModel:
    def __init__(self, name: str = config.CHAT, api=None):
        self.name, self.calls = name, []
        self.api = api or client()

    def ask(self, system: str, user: str, schema: dict, limit: int = 400) -> dict:
        with mlflow.start_span("model", span_type=SpanType.CHAT_MODEL) as span:
            span.set_inputs({"system": system, "user": user})
            span.set_attributes({"model": self.name, "limit": limit})
            try:
                r = self.api.chat.completions.create(
                    model=self.name, temperature=0, max_tokens=limit,
                    messages=[{"role": "system", "content": system},
                              {"role": "user", "content": user}],
                    response_format={"type": "json_schema",
                                     "json_schema": {"name": "out", "schema": allowed(schema)}},
                )  # fmt: skip
            except Exception as e:
                raise ModelError(f"the model didn't answer ({type(e).__name__})") from e
            try:
                text = text_of(r.choices[0].message.content)
                call = {"output": text, "tokens_in": r.usage.prompt_tokens,
                        "tokens_out": r.usage.completion_tokens}  # fmt: skip
                self.calls.append(call)
                span.set_outputs(text)
                # MLflow adds these up for each trace and shows them.
                span.set_attribute(SpanAttributeKey.CHAT_USAGE, {
                    "input_tokens": call["tokens_in"], "output_tokens": call["tokens_out"],
                    "total_tokens": call["tokens_in"] + call["tokens_out"]})  # fmt: skip
                out = json.loads(text)
            except (AttributeError, IndexError, TypeError, ValueError) as e:
                raise ModelError("the model's answer can't be read") from e
            if not isinstance(out, dict):
                raise ModelError("the model's answer can't be read")
            return out
