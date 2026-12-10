"""A small creator-commerce workflow around two Infrai capabilities."""

from __future__ import annotations

import base64
import json
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request failed: {code}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class ListingRequest:
    listing_id: str
    image_base64: str
    subscribers: tuple[str, ...]


class InfraiClient:
    def __init__(self, api_key: str, opener: Callable[..., Any] = urlopen):
        self.api_key = api_key
        self.opener = opener
        base_url = "https://api.infrai.cc/v1"
        self.base_url = base_url

    def _request(self, method: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        request = Request(
            self.base_url + path,
            data=payload,
            method=method,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )
        for attempt in range(3):
            try:
                response = self.opener(request, timeout=30)
                status = getattr(response, "status", 200)
                envelope = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode("utf-8"))
            except URLError:
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error", {})
                if status == 429 and attempt < 2:
                    retry_after = getattr(response, "headers", {}).get("Retry-After", "1")
                    time.sleep(max(1, int(retry_after)))
                    continue
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            return envelope
        raise RuntimeError("request retries exhausted")

    def ensure_bucket(self, bucket: str) -> dict[str, Any]:
        return self._request("POST", "/storage/bucket/create", {"name": bucket})

    def remove_background(self, image: str) -> dict[str, Any]:
        return self._request("POST", "/image/background_remove", {"image": image, "format": "png"})

    def presign_cutout(self, bucket: str, key: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/storage/object/presign/{bucket}/{key}",
            {"op": "put", "expires_seconds": 900, "content_type": "image/png", "idempotency_key": key},
        )

    def upload_cutout(self, url: str, image: str) -> None:
        if image.startswith("data:"):
            image = image.split(",", 1)[1]
        request = Request(
            url,
            data=base64.b64decode(image),
            method="PUT",
            headers={"Content-Type": "image/png"},
        )
        self.opener(request, timeout=30)


def publish_listing(request: ListingRequest, client: InfraiClient, bucket: str = "creator-listings") -> dict[str, Any]:
    client.ensure_bucket(bucket)
    cutout = client.remove_background(request.image_base64)
    data = cutout["data"]
    image = data.get("image", data.get("data_base64"))
    if not image:
        raise ValueError("background removal returned no image")
    object_key = f"{request.listing_id}.png"
    delivery = client.presign_cutout(bucket, object_key)
    delivery_url = delivery["data"].get("url", delivery["data"].get("presigned_url"))
    if not delivery_url:
        raise ValueError("presign returned no upload URL")
    client.upload_cutout(delivery_url, image)
    return {
        "listing_id": request.listing_id,
        "cutout": image,
        "delivery_url": delivery_url,
        "subscriber_updates": [f"{subscriber}: {object_key} is ready" for subscriber in request.subscribers],
    }


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    source = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4//8/AAX+Av4N70a4AAAAAElFTkSuQmCC"
    result = publish_listing(ListingRequest("mug-042", source, ("reader@example.com",)), InfraiClient(key))
    print(json.dumps({"listing_id": result["listing_id"], "subscriber_updates": result["subscriber_updates"]}, indent=2))


if __name__ == "__main__":
    main()
