"""The agent loop, written by hand so every step can be seen and limited."""
import json

MODEL = "claude-opus-5-6"
MAX_STEPS = 8

SYSTEM = """You are the front desk assistant of Canal House, a small fictional hotel in Utrecht.
Today is {today}.
Answer only from what the tools return. If the policies do not cover a question, say so and hand off.
Never invent prices, availability or exceptions.
Hand off complaints, requests for refunds or discounts, and anything about another guest.
Reply in the guest's language, briefly."""


class Agent:
    def __init__(self, client, hotel):
        self.client, self.hotel, self.messages = client, hotel, []
        self.system = SYSTEM.format(today=hotel.today.isoformat())

    def _run(self, name, arguments):
        from .tools import SCHEMAS
        if name not in {s["name"] for s in SCHEMAS}:
            return f"unknown tool {name}", True
        try:
            return json.dumps(getattr(self.hotel, name)(**arguments), ensure_ascii=False), False
        except (TypeError, ValueError) as error:
            return str(error), True

    def _give_up(self, reason):
        self.hotel.handoff_to_human(reason)
        self.messages = []  # start clean: the unfinished exchange is not reused
        return "I could not finish that, so I passed it to a colleague who will reply by email."

    def reply(self, text):
        from .tools import SCHEMAS
        self.messages.append({"role": "user", "content": text})
        for _ in range(MAX_STEPS):
            response = self.client.beta.messages.create(
                model=MODEL,
                max_tokens=16000,
                system=self.system,
                tools=SCHEMAS,
                messages=self.messages,
                output_config={"effort": "medium"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            if response.stop_reason not in ("end_turn", "tool_use"):
                return self._give_up(f"model stopped with {response.stop_reason}")
            # Keep the whole content: thinking blocks must go back unchanged.
            self.messages.append({"role": "assistant", "content": response.content})
            if response.stop_reason == "end_turn":
                return "".join(b.text for b in response.content if b.type == "text")
            results = []
            for block in response.content:
                if block.type == "tool_use":
                    output, failed = self._run(block.name, block.input)
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": output, "is_error": failed})
            self.messages.append({"role": "user", "content": results})
        return self._give_up("too many steps")
