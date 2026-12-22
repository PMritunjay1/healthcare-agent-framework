"""Local command line demo. Only use fictional data."""

from database import Workspace
from orchestrator import Orchestrator

if __name__ == "__main__":
    agent = Orchestrator(Workspace("demo.sqlite3"))
    print(
        "Healthcare demo | Type topics, summary for Sarah Tancredi, schedule an appointment or exit."
    )
    while True:
        request = input("> ")
        if request.strip().lower() == "exit":
            break
        print(agent.run(request))
