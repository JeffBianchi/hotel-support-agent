"""Chat in the terminal: python -m hotel"""
import anthropic

from .agent import Agent
from .tools import Hotel


def confirm(summary):
    return input(f"\n  Confirm booking: {summary}? [y/N] ").strip().lower() == "y"


def main():
    agent = Agent(anthropic.Anthropic(), Hotel(confirm=confirm))
    print("Canal House (fictional). Empty line to leave.")
    while text := input("\nyou> ").strip():
        try:
            print("desk>", agent.reply(text))
        except anthropic.APIError as error:
            print("desk> The service is unavailable:", type(error).__name__)
            return


if __name__ == "__main__":
    main()
