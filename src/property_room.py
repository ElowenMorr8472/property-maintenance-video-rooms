"""Property-management room workflow using Infrai's HTTP envelope."""
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc/v1"):
        # Canonical Infrai base URL: base_url="https://api.infrai.cc/v1"
        self.key = key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(
            self.base_url + path,
            data=payload,
            method=method,
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
        )
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    status = response.status
                    raw = response.read().decode("utf-8")
            except urllib.error.HTTPError as error:
                status = error.code
                raw = error.read().decode("utf-8")
            except urllib.error.URLError as error:
                if attempt == 2:
                    raise RuntimeError(f"transport error: {error.reason}") from error
                time.sleep(2**attempt)
                continue
            envelope = json.loads(raw)
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                if status == 429 and attempt < 2:
                    retry_after = detail.get("retry_after", 2**attempt)
                    time.sleep(float(retry_after))
                    continue
                raise InfraiError(detail.get("code", "REQUEST_REJECTED"), detail, status)
            return envelope
        raise RuntimeError("request retry limit reached")

    def create_room(self, name: str) -> dict[str, Any]:
        return self.request("POST", "/v1/rtc/room/create", {
            "name": name, "max_participants": 8, "empty_timeout_s": 900, "region": "auto"
        })

    def issue_room_token(self, room: str, identity: str, display_name: str) -> dict[str, Any]:
        return self.request("POST", "/v1/rtc/token/issue", {
            "room": room, "identity": identity, "display_name": display_name,
            "ttl_s": 3600, "can_publish": True, "can_subscribe": True
        })

    def issue_session_token(self, client_id: str, channel: str) -> dict[str, Any]:
        return self.request("POST", "/v1/realtime/token/issue", {
            "client_id": client_id, "channels": [channel],
            "capabilities": ["publish", "presence"], "ttl_seconds": 3600
        })

    def presign_document(self, bucket: str, key: str) -> dict[str, Any]:
        return self.request("POST", f"/v1/storage/object/presign/{bucket}/{key}", {
            "op": "put", "expires_seconds": 900,
            "content_type": "application/pdf", "max_bytes": 10_000_000,
            "response_disposition": "attachment", "idempotency_key": f"document:{key}"
        })


@dataclass(frozen=True)
class MaintenanceRequest:
    request_id: str
    tenant_id: str
    summary: str
    inspection_due: bool


def inspection_reminder(request: MaintenanceRequest) -> str:
    """Make the visible workflow decision used by the service and its test."""
    if request.inspection_due:
        return f"remind:{request.tenant_id}:{request.request_id}"
    return "no-reminder"


def start_session(request: MaintenanceRequest, document_key: str) -> dict[str, Any]:
    key = os.environ["INFRAI_API_KEY"]
    bucket = os.environ["INFRAI_BUCKET"]
    client = InfraiClient(key)
    room = client.create_room(f"maintenance-{request.request_id}")
    room_name = room["data"]["name"]
    return {
        "room": room_name,
        "tenant_token": client.issue_room_token(room_name, request.tenant_id, "Tenant")["data"],
        "session_token": client.issue_session_token(request.tenant_id, room_name)["data"],
        "document_upload": client.presign_document(bucket, document_key)["data"],
        "decision": inspection_reminder(request),
    }


if __name__ == "__main__":
    example = MaintenanceRequest("mr-104", "tenant-7", "Leaking kitchen tap", True)
    print(json.dumps(start_session(example, "tenant-7/inspection.pdf"), indent=2))
