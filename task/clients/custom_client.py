import json
import aiohttp
import requests

from task.clients.base import BaseClient
from task.constants import DIAL_ENDPOINT
from task.models.message import Message
from task.models.role import Role


class DialClient(BaseClient):
    _endpoint: str
    _api_key: str

    def __init__(self, deployment_name: str):
        super().__init__(deployment_name)
        self._endpoint = DIAL_ENDPOINT + f"/openai/deployments/{deployment_name}/chat/completions"

    def get_completion(self, messages: list[Message]) -> Message:
        """
        Send synchronous request to DIAL API and return AI response.
        """
        headers = {"api-key": self._api_key, "Content-Type": "application/json"}
        request_data = {"messages": [m.to_dict() for m in messages]}

        resp = requests.post(self._endpoint, headers=headers, json=request_data)
        if resp.status_code == 200:
            data = resp.json()
            choices = data.get("choices", [])
            if choices:
                content = choices[0].get("message", {}).get("content", "")
                print(content)
                return Message(role=Role.AI, content=content)
            raise ValueError("No Choice has been present in the response")
        raise Exception(f"HTTP {resp.status_code}: {resp.text}")

    async def stream_completion(self, messages: list[Message]) -> Message:
        """
        Send asynchronous streaming request to DIAL API and return AI response.
        """
        headers = {"api-key": self._api_key, "Content-Type": "application/json"}
        request_data = {"stream": True, "messages": [m.to_dict() for m in messages]}
        contents: list[str] = []

        async with aiohttp.ClientSession() as session:
            async with session.post(self._endpoint, json=request_data, headers=headers) as response:
                if response.status == 200:
                    async for raw in response.content:
                        try:
                            line_str = raw.decode("utf-8").strip() if isinstance(raw, (bytes, bytearray)) else str(raw).strip()
                        except Exception:
                            line_str = ""
                        if not line_str:
                            continue
                        if line_str.startswith("data: "):
                            data = line_str[6:].strip()
                            if data != "[DONE]":
                                snippet = self._get_content_snippet(data)
                                print(snippet, end="", flush=True)
                                contents.append(snippet)
                            else:
                                print()
                else:
                    error_text = await response.text()
                    print(f"{response.status} {error_text}")

        return Message(role=Role.AI, content="".join(contents))

    def _get_content_snippet(self, data: str) -> str:
        """
        Extract content from streaming data chunk.
        """
        try:
            parsed = json.loads(data)
        except json.JSONDecodeError:
            return ""
        choices = parsed.get("choices", [])
        if choices:
            delta = choices[0].get("delta", {})
            return delta.get("content", "") or ""
        return ""
