"""The agent loop, written by hand so every step can be seen and limited."""
import json

from .providers import Claude
from .tools import SCHEMAS

MAX_STEPS = 8

SYSTEM = """You are the front desk assistant of Canal House, a small fictional hotel in Utrecht.
Today is {today}.
Answer only from what the tools return. If the policies do not cover a question, say so and hand off.
Never invent prices, availability or exceptions.
Hand off complaints, requests for refunds or discounts, and anything about another guest.
Reply in the guest's language, briefly."""


class Agent:
    def __init__(self, backend, hotel):
        """backend is one of hotel.providers, or an Anthropic client."""
        self.backend = backend if hasattr(backend, "add_results") else Claude(backend)
        self.hotel, self.messages, self.used = hotel, [], []
        self.system = SYSTEM.format(today=hotel.today.isoformat())

    def _run(self, name, arguments):
        if name not in {s["name"] for s in SCHEMAS}:
            return f"unknown tool {name}", True
        if not isinstance(arguments, dict):
            return "arguments were not valid JSON", True
        try:
            return json.dumps(getattr(self.hotel, name)(**arguments), ensure_ascii=False), False
        except (TypeError, ValueError, AttributeError) as error:
            return str(error), True

    def _give_up(self, reason):
        self.hotel.handoff_to_human(reason)
        self.messages = []  # start clean: the unfinished exchange is not reused
        return "I could not finish that, so I passed it to a colleague who will reply by email."

    def reply(self, text):
        self.messages.append({"role": "user", "content": text})
        for _ in range(MAX_STEPS):
            status, answer, calls = self.backend.call(self.system, self.messages)
            if status == "done":
                return answer
            if status != "tools":
                return self._give_up(f"model stopped with {status}")
            results = []
            for call_id, name, arguments in calls:
                self.used.append(name)
                results.append((call_id, *self._run(name, arguments)))
            self.backend.add_results(self.messages, results)
        return self._give_up("too many steps")
