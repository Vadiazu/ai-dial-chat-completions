import asyncio
import requests
from typing import List, Any

from task.clients.client import DialClient
from task.clients.custom_client import DialClient as CustomDialClient
from task.constants import DEFAULT_SYSTEM_PROMPT, DIAL_ENDPOINT, API_KEY
from task.models.conversation import Conversation
from task.models.message import Message
from task.models.role import Role


async def start(stream: bool) -> None:
    # Allow listing available deployments by typing 'list' at the prompt
    def fetch_deployments() -> List[Any]:
        url = f"{DIAL_ENDPOINT}/openai/deployments"
        headers = {"api-key": API_KEY}
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            resp.raise_for_status()
        except Exception as e:
            print("Failed to fetch deployments:", e)
            try:
                print("Response text:", resp.text)
            except Exception:
                pass
            return []
        data = resp.json()
        # Normalize: look for lists in common keys or top-level list
        candidates = []
        if isinstance(data, list):
            candidates = data
        elif isinstance(data, dict):
            for key in ("data", "deployments", "value", "items", "resources"):
                if key in data and isinstance(data[key], list):
                    candidates = data[key]
                    break
            if not candidates:
                # maybe the dict itself represents a single deployment
                candidates = [data]
        # Create a display name for each item
        out = []
        for it in candidates:
            if isinstance(it, str):
                out.append(it)
                continue
            if isinstance(it, dict):
                for k in ("id", "name", "deployment", "deployment_name"):
                    if k in it:
                        out.append(it[k])
                        break
                else:
                    out.append(str(it))
            else:
                out.append(str(it))
        return out

    deployment = None
    while not deployment:
        raw = input("Deployment name (e.g. gpt-4o) [gpt-4o] (type 'list' to show available): ").strip()
        if not raw:
            deployment = "gpt-4o"
            break
        if raw.lower() in ("list", "l", "?"):
            deps = fetch_deployments()
            if not deps:
                print("No deployments found or failed to fetch.")
                continue
            for i, name in enumerate(deps):
                print(f"[{i}] {name}")
            pick = input("Choose deployment index or press Enter to cancel: ").strip()
            if pick == "":
                continue
            try:
                idx = int(pick)
                deployment = deps[idx]
                break
            except Exception:
                print("Invalid index")
                continue
        else:
            deployment = raw

    use_custom = input("Use custom (verbose) client? [y/N]: ").strip().lower() == "y"
    client = CustomDialClient(deployment) if use_custom else DialClient(deployment)

    conv = Conversation()

    sys_prompt = input("System prompt (leave empty for default): ").strip()
    if not sys_prompt:
        sys_prompt = DEFAULT_SYSTEM_PROMPT
    conv.add_message(Message(role=Role.SYSTEM, content=sys_prompt))

    print("Type messages; type 'exit' to quit.")
    try:
        while True:
            user_text = input("You: ").strip()
            if not user_text:
                continue
            if user_text.lower() == "exit":
                print("Exiting.")
                break

            conv.add_message(Message(role=Role.USER, content=user_text))

            # prepare messages list from conversation
            messages = conv.get_messages() if hasattr(conv, "get_messages") else getattr(conv, "messages", [])

            if stream:
                try:
                    assistant_msg = await client.stream_completion(messages)
                except Exception as e:
                    print("API error:", e)
                    print("Tip: type 'list' at the deployment prompt to see available deployments")
                    continue
            else:
                try:
                    assistant_msg = await asyncio.to_thread(client.get_completion, messages)
                except Exception as e:
                    print("API error:", e)
                    print("Tip: type 'list' at the deployment prompt to see available deployments")
                    continue

            conv.add_message(assistant_msg)

    except KeyboardInterrupt:
        print("\nInterrupted. Exiting.")


asyncio.run(
    start(True)
)
