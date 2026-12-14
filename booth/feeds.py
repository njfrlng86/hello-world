"""Loopback preview readers shared by Fundy and the standalone diagnostic."""

import http.client
import time

MAX_BYTES = 4 * 1024 * 1024


def read_jpeg(port):
    # No external host, system proxies, redirect following or on-disk cache.
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        conn.request("GET", "/liveview.jpg", headers={"Cache-Control": "no-cache"})
        response = conn.getresponse()
        if response.status != 200:
            raise OSError(f"Live View returned HTTP {response.status}")
        data = response.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES or not data.startswith(b"\xff\xd8"):
            raise ValueError("Expected a live JPEG from digiCamControl")
        return data
    finally:
        conn.close()


def read_mjpeg(port):
    """Sample one complete JPEG per connection to avoid accumulating old frames."""
    if port >= 65535:
        raise ValueError("No adjacent stream port")
    conn = http.client.HTTPConnection("127.0.0.1", port + 1, timeout=1)
    try:
        conn.request("GET", "/live")
        response = conn.getresponse()
        if response.status != 200:
            raise OSError(f"Stream returned HTTP {response.status}")
        data = bytearray()
        deadline = time.monotonic() + 1.5
        while len(data) < MAX_BYTES and time.monotonic() < deadline:
            chunk = response.read1(min(65536, MAX_BYTES - len(data)))
            if not chunk:
                break
            data.extend(chunk)
            start = data.find(b"\xff\xd8")
            if start >= 0:
                end = data.find(b"\xff\xd9", start + 2)
                if end >= 0:
                    return bytes(data[start : end + 2])
        raise ValueError("Incomplete MJPEG frame")
    finally:
        conn.close()
