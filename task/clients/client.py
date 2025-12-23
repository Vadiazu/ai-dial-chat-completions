from aidial_client import Dial, AsyncDial

from task.clients.base import BaseClient
from task.constants import DIAL_ENDPOINT
from task.models.message import Message
from task.models.role import Role


class DialClient(BaseClient):

    def __init__(self, deployment_name: str):
        super().__init__(deployment_name)
        # Create sync and async aidial clients
        self._client = Dial(base_url=DIAL_ENDPOINT, api_key=self._api_key)
        self._async_client = AsyncDial(base_url=DIAL_ENDPOINT, api_key=self._api_key)

    def _attr(self, obj, name, default=None):
        if isinstance(obj, dict):
            return obj.get(name, default)
        return getattr(obj, name, default)

    def get_completion(self, messages: list[Message]) -> Message:
        response = self._client.chat.completions.create(
            deployment_name=self._deployment_name,
            messages=[m.to_dict() for m in messages],
        )
        choices = self._attr(response, "choices", None)
        if not choices:
            raise Exception("No choices in response found")
        choice = choices[0]
        msg = choice.get("message") if isinstance(choice, dict) else getattr(choice, "message", None)
        if isinstance(msg, dict):
            content = msg.get("content", "")
        else:
            content = getattr(msg, "content", "") if msg is not None else ""
        print(content)
        return Message(role=Role.AI, content=content)

    async def stream_completion(self, messages: list[Message]) -> Message:
        # The aidial Async API's create(...) is a coroutine that returns
        # an async iterator when awaited. Await it first, then iterate.
        stream_obj = await self._async_client.chat.completions.create(
            deployment_name=self._deployment_name,
            messages=[m.to_dict() for m in messages],
            stream=True,
        )
        contents: list[str] = []
        async for chunk in stream_obj:
            choices = chunk.get("choices") if isinstance(chunk, dict) else getattr(chunk, "choices", None)
            if not choices:
                continue
            choice = choices[0]
            delta = choice.get("delta") if isinstance(choice, dict) else getattr(choice, "delta", None)
            content_piece = ""
            if isinstance(delta, dict):
                content_piece = delta.get("content", "") or ""
            else:
                content_piece = getattr(delta, "content", "") if delta is not None else ""
            if content_piece:
                print(content_piece, end="", flush=True)
                contents.append(content_piece)
        print()
        return Message(role=Role.AI, content="".join(contents))
