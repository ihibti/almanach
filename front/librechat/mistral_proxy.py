"""Small relay between LibreChat and the Mistral API.

Mistral Large 4 streams its reasoning as structured "thinking" chunks before the answer.
LibreChat's custom endpoint expects plain text deltas and loses the first words of the
answer when the stream switches from one to the other. This relay forwards every request
unchanged and, on the way back, drops the thinking chunks and turns structured content
into plain text. It keeps nothing and logs nothing about the requests.
"""
import json
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = os.environ.get("MISTRAL_UPSTREAM", "https://api.mistral.ai")


def plain(content):
    """Structured content -> the text parts only. Plain strings pass through."""
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if part.get("type") == "text")
    return content


def clean_chunk(line: bytes):
    """One server-sent event line -> the line to forward, or None to drop it."""
    if not line.startswith(b"data: ") or line.strip() == b"data: [DONE]":
        return line
    try:
        event = json.loads(line[6:])
    except json.JSONDecodeError:
        return line
    keep = False
    for choice in event.get("choices", []):
        delta = choice.get("delta", {})
        if "content" in delta:
            delta["content"] = plain(delta["content"])
        if delta.get("content") or delta.get("role") or delta.get("tool_calls") or choice.get("finish_reason"):
            keep = True
    if not keep and "usage" not in event:
        return None
    return b"data: " + json.dumps(event, ensure_ascii=False).encode() + b"\n"


class Relay(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def relay(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() in ("authorization", "content-type", "accept")}
        request = urllib.request.Request(UPSTREAM + self.path, data=body, headers=headers, method=self.command)
        try:
            upstream = urllib.request.urlopen(request, timeout=300)
        except urllib.error.HTTPError as error:
            upstream = error
        with upstream:
            kind = upstream.headers.get("Content-Type", "application/json")
            self.send_response(upstream.status)
            self.send_header("Content-Type", kind)
            if "text/event-stream" in kind:
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                for line in upstream:
                    out = clean_chunk(line) if line.strip() else line
                    if out is not None:
                        self.wfile.write(out)
                        self.wfile.flush()
                return
            data = upstream.read()
            if "json" in kind:
                try:
                    payload = json.loads(data)
                    for choice in payload.get("choices", []):
                        message = choice.get("message", {})
                        if "content" in message:
                            message["content"] = plain(message["content"])
                    data = json.dumps(payload, ensure_ascii=False).encode()
                except (json.JSONDecodeError, AttributeError):
                    pass
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    do_GET = do_POST = relay

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Relay).serve_forever()
