import json
from unittest import mock

from src import agent


def reply(message):
    return mock.Mock(json=lambda: {"choices": [{"message": message}]})


def test_loop_agen_menjalankan_alat():
    call = {"id": "1", "type": "function",
            "function": {"name": "analisis_btc", "arguments": json.dumps({"timeframe": "1h"})}}
    replies = [reply({"role": "assistant", "tool_calls": [call]}),
               reply({"role": "assistant", "content": "selesai"})]
    with mock.patch.object(agent.requests, "post", side_effect=replies) as post:
        assert agent.ask_ai({"1h": {"sinyal": "NAIK"}}, "kunci") == "selesai"
    tool_msg = post.call_args.kwargs["json"]["messages"][-1]
    assert json.loads(tool_msg["content"]) == {"sinyal": "NAIK"}
