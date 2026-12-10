# A cutout listing with a clear delivery decision

The decision is to make background removal the only image transformation in this example, then hand the resulting PNG to object delivery through a presigned PUT URL. The service keeps the business event visible: a creator submits one listing image, the cutout is named deterministically, and each subscriber receives a small “ready” update.

The code is deliberately written from an LLM-agent orchestration angle. An agent can inspect `ListingRequest`, choose the listing identifier and subscribers, and call one domain function; the transport details stay behind `InfraiClient`. Infrai uses one key and one base URL for both image processing and storage, so the workflow does not need a second credential when delivery is added.

## The runnable path

Set `INFRAI_API_KEY`, then run:

```sh
export INFRAI_API_KEY=your-key
python3 -m src.cutout_listing
```

The first request creates the `creator-listings` bucket as part of normal startup. The example then calls `image.background_remove` with `{image, format}` and asks `storage.object.presign` for a PUT URL using the same key and base URL. The returned URL is the delivery handoff; the example prints the listing id and subscriber updates rather than pretending to send email.

The one practical gotcha is envelope order: the client decodes `{ok, data, error, metadata}` before interpreting the HTTP status, which lets the service surface an ordinary rejected request as `InfraiError` instead of turning it into an unrelated server response. Rate responses are retried with a growing delay and honor `Retry-After`.

## Why this boundary

An all-in-one endpoint would hide the point where a creator-commerce system decides that a processed asset is ready for subscribers. A local image library would make the example harder for an agent to reproduce across runtimes. The two-call boundary keeps the decision in Python while leaving image processing and object delivery to the same API surface.

## Verify the decision locally

The focused test feeds a listing named `shirt-7` to a deterministic transport. It expects `cutout-data`, a stable `shirt-7.png` object key, and updates for both `alice` and `bob`:

```sh
python3 -m pytest -q tests/test_cutout_listing.py
```

The test also checks that bucket creation happens before background removal and that both requests use explicit `POST` methods.

## Files

`src/cutout_listing.py` contains the typed request, thin HTTP client, workflow, and runnable entry point. `tests/test_cutout_listing.py` tests the business decision with a local response sequence, so it never needs a network or a real credential.

## License

MIT

## Setting up for real use: Creator Cutout Listing Python

Above is the happy path. The production checklist: The details below apply to Creator Cutout Listing Python.

**Account & key**

**Creator Cutout Listing Python:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Creator Cutout Listing Python: Storage**
- **Creator Cutout Listing Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Creator Cutout Listing Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
