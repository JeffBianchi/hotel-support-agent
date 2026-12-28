"""The actions the agent can take. All checks live here, not in the prompt."""
import itertools
from datetime import date

from .search import search

ROOMS = {"standard": {"rooms": 6, "guests": 2, "price": 119},
         "family": {"rooms": 2, "guests": 4, "price": 169}}


class Hotel:
    def __init__(self, today=None, confirm=None):
        """confirm(summary) -> bool is asked by the program, never answered by the model."""
        self.today = today or date.today()
        self.confirm = confirm or (lambda summary: False)
        self.quotes, self.bookings, self.handoffs = {}, {}, []
        self._ids = itertools.count(1)

    def search_policies(self, question):
        return search(question) or {"found": False, "advice": "Nothing on this. Do not guess; offer a handoff."}

    def check_availability(self, room_type, arrival, departure, guests):
        room = ROOMS.get(room_type)
        if not room:
            raise ValueError(f"room_type must be one of {sorted(ROOMS)}")
        start, end = date.fromisoformat(arrival), date.fromisoformat(departure)
        if start < self.today:
            raise ValueError("arrival is in the past")
        nights = (end - start).days
        if not 1 <= nights <= 30:
            raise ValueError("a stay is between 1 and 30 nights")
        if not 1 <= guests <= room["guests"]:
            raise ValueError(f"a {room_type} room holds up to {room['guests']} guests")
        if self._taken(room_type, start, end) >= room["rooms"]:
            return {"available": False}
        quote = {"quote_id": f"Q{next(self._ids)}", "room_type": room_type, "arrival": arrival,
                 "departure": departure, "guests": guests, "total_eur": nights * room["price"]}
        self.quotes[quote["quote_id"]] = quote
        return {"available": True, **quote}

    def _taken(self, room_type, start, end):
        """Busiest night of the stay."""
        stays = [(date.fromisoformat(b["arrival"]), date.fromisoformat(b["departure"]))
                 for b in self.bookings.values() if b["room_type"] == room_type]
        return max(sum(a <= date.fromordinal(n) < d for a, d in stays)
                   for n in range(start.toordinal(), end.toordinal()))

    def create_booking(self, quote_id, guest_name, email):
        quote = self.quotes.get(quote_id)
        if not quote:
            raise ValueError("unknown quote_id: check availability first")
        if "@" not in email or not guest_name.strip():
            raise ValueError("a name and a valid email are required")
        start, end = date.fromisoformat(quote["arrival"]), date.fromisoformat(quote["departure"])
        if self._taken(quote["room_type"], start, end) >= ROOMS[quote["room_type"]]["rooms"]:
            return {"booked": False, "reason": "the last room was just taken"}
        summary = (f"{quote['room_type']} room, {quote['arrival']} to {quote['departure']}, "
                   f"{quote['guests']} guest(s), €{quote['total_eur']}, for {guest_name} <{email}>")
        if not self.confirm(summary):
            return {"booked": False, "reason": "the guest did not confirm"}
        reference = f"H{next(self._ids):04}"
        self.bookings[reference] = {**self.quotes.pop(quote_id), "guest_name": guest_name, "email": email}
        return {"booked": True, "reference": reference}

    def handoff_to_human(self, reason):
        self.handoffs.append(reason)
        return {"handed_off": True, "tell_the_guest": "A colleague will reply by email within one business day."}


def _tool(name, description, **properties):
    return {"name": name, "description": description, "strict": True,
            "input_schema": {"type": "object", "properties": properties,
                             "required": list(properties), "additionalProperties": False}}


TEXT = {"type": "string"}
SCHEMAS = [
    _tool("search_policies", "Search the hotel's policies. Use it before answering any question about the hotel.",
          question=TEXT),
    _tool("check_availability", "Check a room and get a quote. Dates are YYYY-MM-DD.",
          room_type={"type": "string", "enum": sorted(ROOMS)}, arrival=TEXT, departure=TEXT,
          guests={"type": "integer"}),
    _tool("create_booking", "Book a quoted room. The program asks the guest to confirm before it is made.",
          quote_id=TEXT, guest_name=TEXT, email=TEXT),
    _tool("handoff_to_human", "Pass to hotel staff: complaints, refunds outside policy, anything you cannot do.",
          reason=TEXT),
]
