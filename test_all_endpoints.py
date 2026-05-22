"""
Hit every endpoint listed in /openapi.json with the manager JWT.
Prints a pass/fail table.

Usage:  python test_all_endpoints.py
"""
from __future__ import annotations
import sys, json, requests, uuid, io
from datetime import datetime, timezone

# Force UTF-8 stdout on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

API = "http://127.0.0.1:8008"
EMAIL = "manager@receiveiq.demo"
PWD = "Manager123!"


def login() -> str:
    r = requests.post(
        f"{API}/api/v1/auth/login",
        data={"username": EMAIL, "password": PWD},
        timeout=15,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def fmt(status: int) -> str:
    if 200 <= status < 300:
        return f"[ OK ] {status}"
    if 300 <= status < 400:
        return f"[REDIR] {status}"
    if status == 401:
        return f"[ AUTH] {status}"
    if status == 404:
        return f"[404 ] {status}"
    if status == 422:
        return f"[422 ] {status} (validation, expected for stub bodies)"
    if 400 <= status < 500:
        return f"[ 4xx] {status}"
    if status >= 500:
        return f"[ ERR] {status}"
    return f"[????] {status}"


def main():
    print(f"\nLogging in as {EMAIL}...")
    token = login()
    h = {"Authorization": f"Bearer {token}"}
    print(f"Token: {token[:32]}...\n")

    # Pull OpenAPI spec to enumerate endpoints
    r = requests.get(f"{API}/openapi.json", headers=h, timeout=10)
    spec = r.json()
    paths = spec["paths"]

    # Fetch sample IDs from data for path params
    receipts = requests.get(f"{API}/api/v1/receipts", headers=h).json()
    vendors = requests.get(f"{API}/api/v1/vendors", headers=h).json()
    shipments = requests.get(f"{API}/api/v1/shipments", headers=h).json()
    pos = requests.get(f"{API}/api/v1/purchase-orders", headers=h).json()
    discrepancies = requests.get(f"{API}/api/v1/discrepancies/receipts/all", headers=h).json()

    sample_receipt = receipts[0]["id"] if receipts else str(uuid.uuid4())
    sample_vendor  = vendors[0]["id"]  if vendors  else str(uuid.uuid4())
    sample_ship    = shipments[0]["id"] if shipments else str(uuid.uuid4())
    sample_po      = pos[0]["id"] if pos else str(uuid.uuid4())
    sample_disc    = discrepancies[0]["id"] if discrepancies else str(uuid.uuid4())

    print(f"Sample receipt:  {sample_receipt}")
    print(f"Sample vendor:   {sample_vendor}")
    print(f"Sample shipment: {sample_ship}")
    print(f"Sample PO:       {sample_po}\n")

    # Decide a safe action per (method, path) — skip destructive verbs (DELETE)
    # and substitute UUID placeholders with real IDs from seed data
    placeholders = {
        "{receipt_id}": sample_receipt,
        "{vendor_id}": sample_vendor,
        "{shipment_id}": sample_ship,
        "{po_id}": sample_po,
        "{purchase_order_id}": sample_po,
        "{discrepancy_id}": sample_disc,
        "{instruction_id}": str(uuid.uuid4()),  # no putaway data yet — will 404 cleanly
        "{id}": sample_receipt,
        "{vendor_code}": "VND-001",
    }

    # JSON bodies for known POST/PATCH endpoints — minimal valid payloads
    body_for = {
        ("POST", "/api/v1/auth/register"): {
            "email": f"smoketest+{uuid.uuid4().hex[:6]}@receiveiq.test",
            "password": "TestPass123!", "full_name": "Smoke Test", "role": "clerk",
        },
        ("POST", "/api/v1/vendors"): {
            "vendor_code": f"SMK-{uuid.uuid4().hex[:6]}",
            "name": f"Smoke Vendor {datetime.now().isoformat()}",
            "contact_email": "smoke@example.com",
        },
        ("POST", "/api/v1/receipts"): {
            "po_id": sample_po, "vendor_id": sample_vendor,
            "dock_id": "A-01", "notes": "Smoke test receipt",
        },
        ("POST", "/api/v1/shipments"): {
            "dock_id": sample_ship,  # will likely fail with 422 — that's OK, just probing
            "vendor_id": sample_vendor,
        },
        ("PATCH", "/api/v1/receipts/{receipt_id}/status"): {"status": "verification_pending"},
        ("PATCH", "/api/v1/discrepancies/{id}/status"): {"status": "under_review"},
    }

    results: list[tuple[str, str, int, str]] = []

    for path, methods in sorted(paths.items()):
        for method in methods.keys():
            m = method.upper()
            if m in ("OPTIONS", "HEAD"):
                continue
            # Skip destructive verbs to keep DB clean
            if m == "DELETE":
                continue
            # Substitute path params
            real_path = path
            for k, v in placeholders.items():
                real_path = real_path.replace(k, v)
            if "{" in real_path:
                # unknown placeholder — skip to avoid noisy 422s
                results.append((m, path, -1, "[SKIP] unknown placeholder"))
                continue

            url = f"{API}{real_path}"
            try:
                if m == "GET":
                    resp = requests.get(url, headers=h, timeout=15)
                elif m == "POST":
                    body = body_for.get((m, path), {})
                    if "/auth/login" in path:
                        # form-encoded
                        resp = requests.post(url, data={"username": EMAIL, "password": PWD}, timeout=15)
                    else:
                        resp = requests.post(url, headers=h, json=body, timeout=20)
                elif m == "PATCH":
                    body = body_for.get((m, path), {})
                    resp = requests.patch(url, headers=h, json=body, timeout=15)
                elif m == "PUT":
                    body = body_for.get((m, path), {})
                    resp = requests.put(url, headers=h, json=body, timeout=15)
                else:
                    continue
                summary = ""
                if resp.status_code < 400:
                    try:
                        j = resp.json()
                        if isinstance(j, list):
                            summary = f"list[{len(j)}]"
                        elif isinstance(j, dict):
                            summary = ",".join(list(j.keys())[:5])
                    except Exception:
                        summary = resp.text[:60]
                else:
                    summary = resp.text[:100].replace("\n", " ")
                results.append((m, path, resp.status_code, summary))
            except Exception as e:
                results.append((m, path, -2, f"EXCEPTION: {e!r}"[:80]))

    # ── Print results ────────────────────────────────────────────────────────
    print("\n" + "=" * 110)
    print(f"{'METHOD':<7}{'PATH':<60}{'STATUS':<12}NOTES")
    print("=" * 110)
    ok = 0; total = 0
    for m, path, code, note in results:
        total += 1
        if 200 <= code < 300:
            ok += 1
        status_label = fmt(code) if code > 0 else "[SKIP]" if code == -1 else "[EXCP]"
        print(f"{m:<7}{path:<60}{status_label:<14}{note[:50]}")
    print("=" * 110)
    print(f"\nSummary: {ok}/{total} endpoints returned 2xx")


if __name__ == "__main__":
    main()
