"""
Main orchestrator for the calculus tutoring agent.
Coordinates the cognitive layers: perception, memory, decision, and action.
"""

from typing import Optional
import asyncio
import os
import sys

try:
    from .perception import PerceptionLayer
    from .memory import MemoryLayer
    from .decision import DecisionLayer
    from .action import ActionLayer
    from .schemas.io_models import (
        UserPreferences, PerceptionOutput, DecisionOutput, ActionOutput
    )
except ImportError:  # support running as a script: python agent/main.py
    PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if PROJECT_ROOT not in sys.path:
        sys.path.insert(0, PROJECT_ROOT)
    from agent.perception import PerceptionLayer
    from agent.memory import MemoryLayer
    from agent.decision import DecisionLayer
    from agent.action import ActionLayer
    from agent.schemas.io_models import (
        UserPreferences, PerceptionOutput, DecisionOutput, ActionOutput
    )


class Orchestrator:
    """Main orchestrator that coordinates all cognitive layers."""

    def __init__(self):
        self.perception = PerceptionLayer()
        self.memory = MemoryLayer()
        self.decision = DecisionLayer()
        self.action = ActionLayer()

    async def run(self, user_input: str) -> dict:
        """Main execution flow: preference intake → perception → decision → action."""
        preferences = await self._intake_preferences()

        perception_output = await self.perception.process(user_input, preferences)

        if perception_output.notes and "missing" in perception_output.notes.lower():
            return {
                "status": "clarification_needed",
                "message": perception_output.notes,
                "preferences": preferences.dict()
            }

        decision_output = await self.decision.plan(perception_output)

        action_output = await self.action.execute(decision_output, perception_output)

        self.memory.append_result(action_output.result)

        return {
            "status": "completed",
            "preferences": preferences.dict(),
            "perception": perception_output.dict(),
            "decision": decision_output.dict(),
            "action": action_output.dict()
        }

    async def _intake_preferences(self) -> UserPreferences:
        """Collect user preferences before any agentic step."""
        print("Welcome! I'm your calculus tutor. Let me get to know you first...")

        existing_prefs = self.memory.get_preferences()
        if existing_prefs:
            print(f"Found existing preferences for {existing_prefs.name or 'you'}")
            use_existing = input("Use existing preferences? (y/n): ").lower().strip()
            if use_existing == 'y':
                return existing_prefs

        print("\nLet's set up your preferences:")

        name = input("What name should I use for you? (optional): ").strip() or None
        location = input("Where are you located or what timezone? (optional): ").strip() or None

        print("What topics do you like? (e.g., physics, optimization, signals)")
        likes_input = input("Enter topics (comma-separated, optional): ").strip()
        likes = [topic.strip() for topic in likes_input.split(',')] if likes_input else None

        print("\nWithin calculus, what would you like to focus on today?")
        print("Options: differentiation, integration, limits, laplace, mixed")
        calculus_focus = input("Your choice: ").strip().lower()
        if calculus_focus not in ['differentiation', 'integration', 'limits', 'laplace', 'mixed']:
            calculus_focus = 'mixed'

        print("\nWhat are your favorite calculus topics? (e.g., derivatives, integrals, series)")
        topics_input = input("Enter topics (comma-separated, optional): ").strip()
        favorite_topics = [topic.strip() for topic in topics_input.split(',')] if topics_input else None

        plot_pref = input("Would you like plots in the output? (y/n): ").lower().strip()
        plot_preference = plot_pref == 'y'

        preferences = UserPreferences(
            name=name,
            location=location,
            likes=likes,
            favorite_topics=favorite_topics,
            calculus_focus=calculus_focus,
            plot_preference=plot_preference
        )

        self.memory.save_preferences(preferences)
        return preferences


async def main():
    orchestrator = Orchestrator()

    print("=" * 60)
    print("CALCULUS TUTORING AGENT")
    print("=" * 60)

    while True:
        try:
            user_input = input("\nEnter your calculus problem (or 'quit' to exit): ").strip()
            if user_input.lower() in ['quit', 'exit', 'q']:
                print("Goodbye!")
                break
            if not user_input:
                continue

            print("\n" + "=" * 40)
            print("PROCESSING...")
            print("=" * 40)

            result = await orchestrator.run(user_input)

            if result["status"] == "clarification_needed":
                print(f"\n{result['message']}")
                continue

            print("\n" + "=" * 40)
            print("SOLUTION")
            print("=" * 40)

            action_output = result["action"]
            solve_result = action_output["result"]

            print("\nSteps:")
            for i, step in enumerate(solve_result["steps"], 1):
                print(f"{i}. {step['description']}")

            print(f"\nFinal answer: {solve_result['final_expression']}")

            if solve_result["verifications"]:
                print("\nVerification:")
                for verification in solve_result["verifications"]:
                    print(f"- {verification}")

            if solve_result["plots"]:
                print(f"\nPlots generated: {', '.join(solve_result['plots'])}")

            if action_output["errors"]:
                print(f"\nErrors encountered: {', '.join(action_output['errors'])}")

            print(f"\nConfidence: {solve_result['confidence']:.2f}")

        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except Exception as e:
            print(f"\nError: {e}")
            print("Please try again.")


if __name__ == "__main__":
    asyncio.run(main())
