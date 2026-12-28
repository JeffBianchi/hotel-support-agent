"""Chat in the terminal: python -m hotel --provider gemini"""
import argparse

from .agent import Agent
from .providers import PROVIDERS, backend
from .tools import Hotel


def confirm(summary):
    return input(f"\n  Confirm booking: {summary}? [y/N] ").strip().lower() == "y"


def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--provider", choices=PROVIDERS, default="claude")
    parser.add_argument("--model", help="override the provider's default model")
    return parser.parse_args()


def main():
    args = arguments(__doc__)
    agent = Agent(backend(args.provider, args.model), Hotel(confirm=confirm))
    print(f"Canal House (fictional), {args.provider}. Empty line to leave.")
    while text := input("\nyou> ").strip():
        try:
            print("desk>", agent.reply(text))
        except Exception as error:  # each SDK has its own error types
            print("desk> The service is unavailable:", type(error).__name__, getattr(error, "status_code", ""))
            return


if __name__ == "__main__":
    main()
