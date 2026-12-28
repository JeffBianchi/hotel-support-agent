"""Does a guest question reach the right section? Runs without a model."""
import sys

from hotel.search import search

CASES = [
    ("What time can I check in?", "Check-in and check-out"),
    ("Can I leave the room later on my last day?", "Check-in and check-out"),
    ("How do I cancel and get a refund?", "Cancellation and refunds"),
    ("Is breakfast vegan friendly?", "Breakfast"),
    ("Can I bring my dog?", "Pets"),
    ("Where can I park the car?", "Parking"),
    ("Is there a place for my bicycle?", "Parking"),
    ("I use a wheelchair, is there a lift?", "Accessibility"),
    ("Do you have a swimming pool?", None),
]


def main():
    right = 0
    for question, expected in CASES:
        found = search(question, limit=1)
        got = found[0]["title"] if found else None
        right += got == expected
        if got != expected:
            print(f"miss: {question!r} expected {expected}, got {got}")
    print(f"{right}/{len(CASES)}")
    return 0 if right >= len(CASES) - 1 else 1


if __name__ == "__main__":
    sys.exit(main())
