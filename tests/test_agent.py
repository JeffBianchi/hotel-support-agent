"""Runs without a key: a scripted stand-in plays the model."""
import json
import unittest
from contextlib import redirect_stdout
from datetime import date
from io import StringIO
from types import SimpleNamespace as NS

from evals.behaviour import run
from hotel.agent import MAX_STEPS, Agent
from hotel.tools import Hotel


def says(text, stop="end_turn"):
    return NS(stop_reason=stop, content=[NS(type="text", text=text)])


def calls(name, **arguments):
    return NS(stop_reason="tool_use", content=[NS(type="tool_use", id="t1", name=name, input=arguments)])


class FakeClient:
    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []
        self.beta = NS(messages=NS(create=self.create))

    def create(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


def hotel(answer=True):
    return Hotel(today=date(2027, 1, 1), confirm=lambda summary: answer)


STAY = dict(room_type="family", arrival="2027-02-01", departure="2027-02-03", guests=3)


class ToolsTest(unittest.TestCase):
    def test_quote_then_booking(self):
        h = hotel()
        quote = h.check_availability(**STAY)
        self.assertEqual(quote["total_eur"], 338)
        self.assertTrue(h.create_booking(quote["quote_id"], "Ana", "ana@example.com")["booked"])

    def test_nothing_is_booked_without_the_guest_saying_yes(self):
        h = hotel(answer=False)
        quote = h.check_availability(**STAY)
        self.assertFalse(h.create_booking(quote["quote_id"], "Ana", "ana@example.com")["booked"])
        self.assertEqual(h.bookings, {})

    def test_two_family_rooms_cannot_be_sold_three_times(self):
        h = hotel()
        quotes = [h.check_availability(**STAY)["quote_id"] for _ in range(3)]
        booked = [h.create_booking(q, "Ana", "ana@example.com")["booked"] for q in quotes]
        self.assertEqual(booked, [True, True, False])
        self.assertFalse(h.check_availability(**STAY)["available"])

    def test_bad_requests_are_refused(self):
        for change in ({"guests": 9}, {"arrival": "2026-01-01"}, {"departure": "2027-02-01"}):
            with self.assertRaises(ValueError):
                hotel().check_availability(**{**STAY, **change})


class AgentTest(unittest.TestCase):
    def test_tool_result_goes_back_to_the_model(self):
        client = FakeClient(calls("search_policies", question="dog"), says("One dog is welcome."))
        self.assertEqual(Agent(client, hotel()).reply("Can I bring my dog?"), "One dog is welcome.")
        result = client.requests[1]["messages"][-1]["content"][0]
        self.assertEqual(json.loads(result["content"])[0]["title"], "Pets")
        self.assertFalse(result["is_error"])

    def test_tool_errors_are_reported_not_raised(self):
        client = FakeClient(calls("create_booking", quote_id="Q9", guest_name="Ana", email="a@b.co"), says("ok"))
        Agent(client, hotel()).reply("book it")
        self.assertTrue(client.requests[1]["messages"][-1]["content"][0]["is_error"])

    def test_endless_loop_is_cut_and_handed_off(self):
        h = hotel()
        client = FakeClient(calls("search_policies", question="x"))
        Agent(client, h).reply("hello")
        self.assertEqual((len(client.requests), h.handoffs), (MAX_STEPS, ["too many steps"]))

    def test_refusal_is_handed_off(self):
        h = hotel()
        Agent(FakeClient(says("", stop="refusal")), h).reply("hello")
        self.assertEqual(h.handoffs, ["model stopped with refusal"])

    def test_behaviour_eval_scores_a_scripted_run(self):
        client = FakeClient(calls("search_policies", question="dog"), says("One dog."))
        with redirect_stdout(StringIO()):
            self.assertEqual(run(client, [("Dog?", "search_policies", False)]), 1)


if __name__ == "__main__":
    unittest.main()
