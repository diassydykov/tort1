"""Response-time smoke tests."""
import os
import statistics
import sys
import time
import urllib.request

BASE = os.environ.get("TORT_URL", "https://tort-omega.vercel.app")
MAX_HEALTH_MS = float(os.environ.get("TORT_MAX_HEALTH_MS", "2500"))
MAX_HTML_MS = float(os.environ.get("TORT_MAX_HTML_MS", "4000"))


def fetch_ms(url: str) -> float:
    t0 = time.perf_counter()
    with urllib.request.urlopen(url, timeout=30) as resp:
        resp.read()
    return (time.perf_counter() - t0) * 1000


def main():
    print(f"Speed checks against {BASE}")
    health_times = [fetch_ms(f"{BASE}/health") for _ in range(3)]
    html_times = [fetch_ms(f"{BASE}/") for _ in range(2)]
    h = statistics.mean(health_times)
    p = statistics.mean(html_times)
    print(f"  /health avg {h:.0f} ms (max {MAX_HEALTH_MS:.0f})")
    print(f"  /       avg {p:.0f} ms (max {MAX_HTML_MS:.0f})")
    if h > MAX_HEALTH_MS:
        print(f"FAIL health too slow")
        sys.exit(1)
    if p > MAX_HTML_MS:
        print(f"FAIL html too slow")
        sys.exit(1)
    print("SPEED OK")


if __name__ == "__main__":
    main()
