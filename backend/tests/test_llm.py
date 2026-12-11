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
        self.content: list = [{"type": "text", "text": "Hola [1]"}]
        self.usage: dict = {"input_tokens": 1, "output_tokens": 1}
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
                        "content": outer.content,
                        "stop_reason": outer.stop_reason,
                        "stop_sequence": None,
                        "usage": outer.usage,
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


def test_run_turn_parses_tool_calls_and_replays_the_model_content_unchanged(
    api: FakeAnthropicServer,
):
    api.stop_reason = "tool_use"
    api.content = [
        {"type": "thinking", "thinking": "", "signature": "firma-opaca"},
        {"type": "text", "text": "Voy a buscar."},
        {"type": "tool_use", "id": "toolu_9", "name": "list_documents", "input": {}},
    ]
    llm = make_llm(api)
    tools = [{"name": "list_documents", "description": "d", "input_schema": {"type": "object"}}]

    turn = llm.run_turn("sistema", [{"role": "user", "content": "hola"}], tools)

    assert turn.text == "Voy a buscar."
    assert [(c.id, c.name, c.input) for c in turn.tool_calls] == [("toolu_9", "list_documents", {})]
    assert api.received["tools"] == tools

    # Segundo turno: se reenvía el contenido del modelo y el resultado de la herramienta.
    api.stop_reason, api.content = "end_turn", [{"type": "text", "text": "Listo"}]
    history = [
        {"role": "user", "content": "hola"},
        {"role": "assistant", "content": turn.raw_content},
        {
            "role": "user",
            "content": [{"type": "tool_result", "tool_use_id": "toolu_9", "content": "[]"}],
        },
    ]
    final = llm.run_turn("sistema", history, tools)

    assert final.text == "Listo" and final.tool_calls == []
    replayed = api.received["messages"][1]["content"]
    assert [block["type"] for block in replayed] == ["thinking", "text", "tool_use"]
    assert replayed[0]["signature"] == "firma-opaca"  # el razonamiento vuelve intacto
    assert replayed[2]["id"] == "toolu_9"


def test_run_turn_fails_if_the_response_was_cut_off(api: FakeAnthropicServer):
    api.stop_reason = "max_tokens"

    with pytest.raises(LLMError):
        make_llm(api).run_turn("s", [{"role": "user", "content": "u"}], [])


def test_complete_reports_token_usage_and_latency(api: FakeAnthropicServer):
    api.usage = {
        "input_tokens": 120,
        "output_tokens": 30,
        "cache_read_input_tokens": 50,
        "cache_creation_input_tokens": None,
    }
    seen = []

    make_llm(api).complete("s", "u", on_usage=seen.append)

    assert len(seen) == 1
    assert seen[0].model == "claude-opus-5-5"
    assert (seen[0].input_tokens, seen[0].output_tokens) == (120, 30)
    assert (seen[0].cache_read_tokens, seen[0].cache_write_tokens) == (50, 0)
    assert seen[0].latency_ms >= 0


def test_complete_raises_refused_when_the_model_refuses(api: FakeAnthropicServer):
    api.stop_reason = "refusal"

    with pytest.raises(LLMRefused):
        make_llm(api).complete("s", "u")


def test_complete_wraps_api_errors(api: FakeAnthropicServer):
    api.status = 500

    with pytest.raises(LLMError):
        make_llm(api).complete("s", "u")
