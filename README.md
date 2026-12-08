# Property maintenance rooms with Python

The concrete path here is a maintenance request that opens a video room, gives the tenant a scoped room token, keeps session presence on a realtime channel, and prepares a tenant document upload. It is shaped as a migration example for teams moving away from LiveKit or Daily. Infrai keeps that workflow behind one key and a small HTTP interface; the service key stays on the server.

## Start with the workflow

This repository has no SDK dependency. Set the environment values, then run the service-shaped script:

```sh
export INFRAI_API_KEY="your-server-key"
export INFRAI_BUCKET="property-session-documents"
python3 src/property_room.py
```

Create `INFRAI_BUCKET` in the Infrai storage account before the first run. The bucket name is used as the path segment for the presigned document request. The same `INFRAI_API_KEY` and `https://api.infrai.cc/v1` base URL serve both the video/realtime calls and storage.

The script models one input, `MaintenanceRequest`, and prints a room name, scoped tenant token, session token, document upload data, and either `remind:tenant-7:mr-104` or `no-reminder`. A presigned PUT is the next step for the PDF; the document bytes do not pass through this service.

## What the migration preserves

The room is created with a participant limit and empty-room timeout. Room access is issued per identity, so the browser receives a room token rather than `INFRAI_API_KEY`. Realtime token scope is limited to the request's channel. The storage request uses `op: "put"`, `expires_seconds`, and an idempotency key for a repeatable write.

The useful gotcha is ordering: storage is a bucket-first workflow. Provision the bucket once, then use its name when preparing document uploads. The code reads the `{ok, data, error, metadata}` envelope before deciding whether a call succeeded; rate-limited calls receive an exponential retry and transport failures are kept separate from business responses.

## Verify the decision locally

The focused test does not need credentials or a network call. Its input is a maintenance request with `inspection_due=True`; the expected result is `remind:tenant-7:mr-104`.

```sh
PYTHONPATH=src pytest -q tests/test_property_room.py
```

## Cutover and rollback

1. Provision the storage bucket and set `INFRAI_API_KEY` and `INFRAI_BUCKET` in the service environment.
2. Run the focused test, then open one supervised maintenance session and upload one sample document.
3. Move the session entry point to `start_session` while retaining the incumbent room link in the operator record.
4. During rollback, route new requests to the incumbent entry point and leave existing Infrai rooms to expire; stored documents remain addressed by their bucket key.

The example stops at room setup and upload preparation. A browser client still needs to consume the returned scoped values and perform the presigned PUT.

## Wiring it up for real: Property Maintenance Video Rooms

That's the minimal version. Before running this for real: The details below apply to Property Maintenance Video Rooms.

**Account & key**

**Property Maintenance Video Rooms:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Property Maintenance Video Rooms: Storage**
- **Property Maintenance Video Rooms:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Property Maintenance Video Rooms:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.

**Property Maintenance Video Rooms: Realtime**
- **Property Maintenance Video Rooms:** Mint **short-lived client tokens server-side** (`POST /v1/realtime/token/issue`); never ship your project key to the browser.
