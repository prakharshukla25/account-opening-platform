import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx

import main


def run_once(status_code, dequeue_count):
    msg = SimpleNamespace(content=json.dumps({"applicationId": "a1"}), dequeue_count=dequeue_count)
    queue, poison, table = MagicMock(), MagicMock(), MagicMock()
    transport = httpx.MockTransport(lambda request: httpx.Response(status_code))
    with httpx.Client(base_url="http://kyc", transport=transport) as http:
        result = main.process(msg, "kyc", queue, poison, table, http)
    return result, queue, poison


def test_success_deletes_the_message():
    result, queue, poison = run_once(200, 1)
    assert result == "DELIVERED"
    queue.delete_message.assert_called_once()
    poison.send_message.assert_not_called()


def test_failure_keeps_the_message_for_retry():
    result, queue, _ = run_once(503, 1)
    assert result == "RETRY"
    queue.delete_message.assert_not_called()
    assert queue.update_message.call_args.kwargs["visibility_timeout"] == 5


def test_fifth_failure_goes_to_the_poison_queue():
    result, queue, poison = run_once(503, 5)
    assert result == "FAILED"
    poison.send_message.assert_called_once()
    queue.delete_message.assert_called_once()
