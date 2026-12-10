import json
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import anthropic
import pytest

from app.services.llm import AnthropicLLM, LLMError, LLMRefused


class FakeAnthropicServer:
    """Servidor HTTP local que imita la API de Mensajes y guarda lo que recibe."""

    def __init__(self) -> None:
        self.received: dict = {}
        self.stop_reason = "end_turn"
        self.status = 200
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                outer.received = json.loads(self.rfile.read(int(self.headers["content-length"])))
                if outer.status == 200:
                    payload = {
                        "id": "msg_1",
                        "type": "message",
                        "role": "assistant",
                        "model": "claude-opus-5-5",
                        "content": [{"type": "text", "text": "Hola [1]"}],
                        "stop_reason": outer.stop_reason,
                        "stop_sequence": None,
                        "usage": {"input_tokens": 1, "output_tokens": 1},
                    }
                else:
                    payload = {"type": "error", "error": {"type": "api_error", "message": "boom"}}
                data = json.dumps(payload).encode()
                self.send_response(outer.status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_port}"


@pytest.fixture
def api() -> Iterator[FakeAnthropicServer]:
    server = FakeAnthropicServer()
    yield server
    server.server.shutdown()


def make_llm(api: FakeAnthropicServer) -> AnthropicLLM:
    llm = AnthropicLLM("test-key", "claude-opus-5-5", 1000, "low")
    llm._client = anthropic.Anthropic(api_key="test-key", base_url=api.url, max_retries=0)
    return llm


def test_complete_sends_system_user_and_settings_and_returns_text(api: FakeAnthropicServer):
    text = make_llm(api).complete("reglas", "pregunta")

    assert text == "Hola [1]"
    assert api.received["model"] == "claude-opus-5-5"
    assert api.received["system"] == "reglas"
    assert api.received["messages"] == [{"role": "user", "content": "pregunta"}]
    assert api.received["max_tokens"] == 1000
    assert api.received["output_config"] == {"effort": "low"}


def test_complete_raises_refused_when_the_model_refuses(api: FakeAnthropicServer):
    api.stop_reason = "refusal"

    with pytest.raises(LLMRefused):
        make_llm(api).complete("s", "u")


def test_complete_wraps_api_errors(api: FakeAnthropicServer):
    api.status = 500

    with pytest.raises(LLMError):
        make_llm(api).complete("s", "u")
