import urllib.request
import json

base = "https://belobridge-production.up.railway.app"

print("--- 1. VERIFYING LIVE / INDEX.HTML ---")
req = urllib.request.Request(f"{base}/", headers={"User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req) as resp:
    html = resp.read().decode("utf-8")
    assert "userRegionSelect" in html, "Missing userRegionSelect in production HTML"
    assert "REGION_INFO" in html, "Missing REGION_INFO in production HTML"
    assert "setUserRegion" in html, "Missing setUserRegion in production HTML"
    print("[PASS] Production HTML updated with regional selector and JS logic.")

print("\n--- 2. VERIFYING LIVE REGIONAL VOICE ENDPOINTS ---")
test_cases = [
    ("AR", "v_dkzut3dth2ll4c", "Argentina"),
    ("MX", "v_388px7oworq2gt", "México"),
    ("CO", "v_aaasbr3650tioh", "Colombia"),
    ("VE", "v_zfm9s109d6naqd", "Venezuela"),
    ("PE", "v_pckmx71rc38qog", "Perú")
]

for region, expected_id, label in test_cases:
    url = f"{base}/api/voice/welcome?region={region}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as resp:
        content_type = resp.headers.get("Content-Type")
        voice_id = resp.headers.get("X-Voice-Id")
        voice_region = resp.headers.get("X-Voice-Region")
        data = resp.read()
        assert resp.status == 200, f"Status {resp.status} for {region}"
        assert "audio/mpeg" in content_type, f"Invalid content type {content_type}"
        assert voice_id == expected_id, f"Voice ID mismatch: expected {expected_id}, got {voice_id}"
        assert len(data) > 50000, f"Audio data too small: {len(data)} bytes"
        print(f"[PASS] {label} ({region}): Voice ID={voice_id} | Size={len(data)} bytes | Region={voice_region}")

print("\n--- 3. VERIFYING LIVE CHAT REGIONAL INTENT DETECTION ---")
chat_url = f"{base}/api/chat"
chat_payload = json.dumps({"message": "Hola, soy de Argentina, hablame como argentino"}).encode("utf-8")
req = urllib.request.Request(chat_url, data=chat_payload, headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
with urllib.request.urlopen(req) as resp:
    chat_resp = json.loads(resp.read().decode("utf-8"))
    assert chat_resp.get("userRegion") == "AR", f"Expected AR, got {chat_resp.get('userRegion')}"
    print(f"[PASS] Chat Intent detected: userRegion={chat_resp.get('userRegion')} | reply: {chat_resp.get('reply')[:60]}...")

print("\n🎉 ALL LIVE PRODUCTION REGIONAL VOICE CHECKS PASSED 100%!")
