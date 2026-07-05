"""Model client. Stdlib only (urllib), OpenAI-compatible chat endpoint.

The endpoint is THE config field (DESIGN.md): default is local Ollama
(http://localhost:11434/v1). Pointing it at a hosted API is a documented
parent/Cyrus action in config.json, never something the app does itself.
"""

import json
import urllib.request
import urllib.error


class ModelClient:
    def __init__(self, config):
        self.base_url = config["model_endpoint"].rstrip("/")
        self.model = config["model_name"]
        self.api_key = config.get("api_key", "")
        self.max_tokens = config.get("max_response_tokens", 250)
        self.temperature = config.get("temperature", 0.3)
        self.timeout = config.get("request_timeout_seconds", 90)

    def chat(self, system_prompt, messages):
        """messages: list of {"role": ..., "content": ...}. Returns text.

        Raises ModelUnavailable on any transport/endpoint problem so the UI
        can show the friendly 'Pip is asleep' message and log the real error.
        """
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "messages": [{"role": "system", "content": system_prompt}] + messages,
        }
        req = urllib.request.Request(
            self.base_url + "/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     **({"Authorization": "Bearer " + self.api_key}
                        if self.api_key else {})},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"]
        except (urllib.error.URLError, OSError, KeyError, IndexError,
                json.JSONDecodeError) as exc:
            raise ModelUnavailable(str(exc)) from exc


class ModelUnavailable(Exception):
    """Endpoint down, timeout, or malformed reply. UI shows 'Pip is asleep,
    ask a grown-up to restart the app'; parent log records the detail."""
