"""Terminal chat entry point."""

import asyncio
import warnings

from dotenv import load_dotenv

from .planning import handle_request

warnings.filterwarnings("ignore", category=UserWarning, module="google.adk")


async def run_chat():
    load_dotenv()
    print("======================================================")
    print(" Apply Flow planner. Type 'exit' to quit. ")
    print("======================================================")

    while True:
        try:
            user_input = input("\nYou: ")
        except (EOFError, KeyboardInterrupt):
            break
        if user_input.strip().lower() in {"exit", "quit"}:
            print("Goodbye!")
            break
        if user_input.strip():
            result = await handle_request(user_input)
            if result["plan"]:
                print("[Plan] " + " → ".join(result["plan"]))
            print(f"[Execution] {result['status']} (trace {result['trace_id']})")
            if result.get("langsmith_trace"):
                print(f"[LangSmith trace] {result['langsmith_trace']}")
            elif result.get("tracing_note"):
                print(f"[LangSmith] {result['tracing_note']}")
            print("Assistant: " + result["message"])


def main():
    """Entry point for the apply-flow CLI command."""
    asyncio.run(run_chat())


if __name__ == "__main__":
    main()
