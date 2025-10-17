import asyncio

from agent.main import main as agent_main


def main():
    asyncio.run(agent_main())


if __name__ == "__main__":
    main()
