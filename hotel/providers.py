"""One small adapter per API shape. The loop, the tools and the limits stay the same.

Each backend keeps the history in the format its API expects and returns
(status, text, calls), where status is "done", "tools" or the reason it stopped,
and calls is a list of (id, name, arguments).
"""
import json
import os
import uuid

from .tools import SCHEMAS

# name: (base URL, environment variable with the key, default model)
COMPATIBLE = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY", "gemini-3.8-flash"),
    "opencode": ("https://opencode.ai/inference/openai/v1", "OPENCODE_API_KEY", "glm-5.3-flash"),
    "opencode-go": ("https://opencode.ai/inference/go/openai/v1", "OPENCODE_API_KEY", "glm-5.3-flash"),
}
PROVIDERS = ["claude", *COMPATIBLE]


class Claude:
    model = "claude-opus-5-6"

    def __init__(self, client, model=None):
        self.client, self.model = client, model or self.model

    def call(self, system, history):
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system,
            tools=SCHEMAS,
            messages=history,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason not in ("end_turn", "tool_use"):
            return response.stop_reason, "", []
        # Keep the whole content: thinking blocks must go back unchanged.
        history.append({"role": "assistant", "content": response.content})
        text = "".join(b.text for b in response.content if b.type == "text")
        calls = [(b.id, b.name, b.input) for b in response.content if b.type == "tool_use"]
        return ("tools" if response.stop_reason == "tool_use" else "done"), text, calls

    def add_results(self, history, results):
        history.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": call_id, "content": output, "is_error": failed}
            for call_id, output, failed in results]})


class ChatCompletions:
    """Any OpenAI-compatible endpoint with function calling."""

    tools = [{"type": "function", "function": {
        "name": s["name"], "description": s["description"], "parameters": s["input_schema"]}} for s in SCHEMAS]

    def __init__(self, client, model):
        self.client, self.model = client, model

    def call(self, system, history):
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system}, *history],
            tools=self.tools,
        )
        choice = response.choices[0]
        message = choice.message
        calls = message.tool_calls or []
        if not calls and choice.finish_reason != "stop":
            return choice.finish_reason or "no finish reason", "", []
        # Send the message back as received: some providers need their extra fields.
        history.append(message.model_dump(exclude_none=True))
        parsed = []
        for call in calls:
            try:
                arguments = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                arguments = None
            parsed.append((call.id, call.function.name, arguments))
        return ("tools" if parsed else "done"), message.content or "", parsed

    def add_results(self, history, results):
        for call_id, output, failed in results:
            history.append({"role": "tool", "tool_call_id": call_id,
                            "content": f"ERROR: {output}" if failed else output})


def backend(provider="claude", model=None):
    """Build a backend; the key is read from the environment and never stored."""
    if provider == "claude":
        import anthropic

        return Claude(anthropic.Anthropic(), model)
    import openai

    base_url, variable, default = COMPATIBLE[provider]
    key = os.environ.get(variable)
    if not key:
        raise SystemExit(f"Set {variable} to use --provider {provider}.")
    client = openai.OpenAI(
        api_key=key,
        base_url=os.environ.get("LLM_BASE_URL", base_url),
        # OpenCode Go asks clients to name themselves and keep one id per conversation.
        default_headers={"User-Agent": "hotel-support-agent/1.0", "x-opencode-session": uuid.uuid4().hex}
        if provider.startswith("opencode") else None,
    )
    return ChatCompletions(client, model or default)
