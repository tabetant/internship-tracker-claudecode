"""Diagnose the Anthropic API connection issue."""
import traceback
import httpx
import certifi

API_KEY = __import__("config.settings", fromlist=["ANTHROPIC_API_KEY"]).ANTHROPIC_API_KEY

print(f"certifi path: {certifi.where()}")
print(f"API key: [{API_KEY[:15]}...{API_KEY[-5:]}] (len={len(API_KEY)}, repr_end={repr(API_KEY[-3:])})")
print()

# Step 1: raw httpx request
print("=== Step 1: raw httpx GET to api.anthropic.com ===")
try:
    with httpx.Client(verify=certifi.where(), timeout=10) as c:
        r = c.get("https://api.anthropic.com", follow_redirects=True)
        print(f"Status: {r.status_code}")
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")
    traceback.print_exc()

print()

# Step 2: raw httpx POST to /v1/messages
print("=== Step 2: raw httpx POST to /v1/messages ===")
try:
    with httpx.Client(verify=certifi.where(), timeout=30) as c:
        r = c.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-haiku-4-5-20251001",
                "max_tokens": 16,
                "messages": [{"role": "user", "content": "Say hi"}],
            },
        )
        print(f"Status: {r.status_code}")
        print(f"Body: {r.text[:300]}")
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")
    traceback.print_exc()

print()

# Step 3: anthropic SDK
print("=== Step 3: anthropic SDK ===")
try:
    import anthropic
    client = anthropic.Anthropic(
        api_key=API_KEY,
        http_client=httpx.Client(verify=certifi.where()),
    )
    msg = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=16,
        messages=[{"role": "user", "content": "Say hi"}],
    )
    print(f"OK: {msg.content[0].text}")
except Exception as e:
    print(f"FAILED: {type(e).__name__}: {e}")
    traceback.print_exc()
