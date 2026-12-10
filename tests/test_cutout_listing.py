import json
from src.cutout_listing import InfraiClient, ListingRequest, publish_listing


class Response:
    status = 200

    def __init__(self, value):
        self.value = value

    def read(self):
        return json.dumps(self.value).encode("utf-8")


def test_listing_keeps_one_key_workflow_and_notifies_subscribers():
    replies = iter([
        {"ok": True, "data": {}, "error": None, "metadata": {}},
        {"ok": True, "data": {"image": "Y3V0b3V0LWRhdGE="}, "error": None, "metadata": {}},
        {"ok": True, "data": {"url": "https://objects.example/cutout"}, "error": None, "metadata": {}},
        {"ok": True, "data": {}, "error": None, "metadata": {}},
    ])
    calls = []

    def opener(request, timeout):
        body = json.loads(request.data) if request.method == "POST" else request.data
        calls.append((request.method, request.full_url, body))
        return Response(next(replies))

    result = publish_listing(
        ListingRequest("shirt-7", "source-data", ("alice", "bob")),
        InfraiClient("test-key", opener),
    )

    assert result["cutout"] == "Y3V0b3V0LWRhdGE="
    assert result["subscriber_updates"] == ["alice: shirt-7.png is ready", "bob: shirt-7.png is ready"]
    assert calls[0][0] == "POST" and calls[0][2] == {"name": "creator-listings"}
    assert calls[1][1].endswith("/image/background_remove")
    assert calls[2][1].endswith("/storage/object/presign/creator-listings/shirt-7.png")
    assert calls[3][0] == "PUT"
    assert calls[3][1] == "https://objects.example/cutout"
