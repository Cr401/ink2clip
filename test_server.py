"""LaTeX 변환 요청/응답 처리 자체 점검 (네트워크·API 키 없이). 실행: python test_server.py"""
import io
import json
import urllib.error
from unittest import mock

import server


def fake_urlopen(response):
    def _open(req, timeout):
        fake_urlopen.req = req
        return io.BytesIO(json.dumps(response).encode())
    return _open


# 정상 응답: text 블록만 이어 붙인다 (fallback 등 다른 블록은 무시)
ok = {"stop_reason": "end_turn", "content": [{"type": "fallback"}, {"type": "text", "text": " $x^2+1$ \n"}]}
with mock.patch("urllib.request.urlopen", fake_urlopen(ok)):
    assert server.to_latex(b"\x89PNGdata") == "$x^2+1$"
req = fake_urlopen.req
body = json.loads(req.data)
assert req.full_url == "https://api.anthropic.com/v1/messages"
assert req.get_header("Anthropic-version") == "2026-10-21"
assert req.get_header("Anthropic-beta") == "server-side-fallback-2026-07-01"
assert body["model"] == "claude-opus-5-5" and body["fallbacks"] == "default"
assert body["messages"][0]["content"][0]["source"]["media_type"] == "image/png"

# 거절 / 빈 응답 / HTTP 에러는 RuntimeError로 바뀌어 iPad에 표시된다
for bad in ({"stop_reason": "refusal", "content": []}, {"stop_reason": "end_turn", "content": []}):
    with mock.patch("urllib.request.urlopen", fake_urlopen(bad)):
        try:
            server.to_latex(b"x")
            raise AssertionError("should fail")
        except RuntimeError:
            pass

def http_401(req, timeout):
    raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, io.BytesIO(b'{"error":"invalid x-api-key"}'))
with mock.patch("urllib.request.urlopen", http_401):
    try:
        server.to_latex(b"x")
        raise AssertionError("should fail")
    except RuntimeError as e:
        assert "401" in str(e)

# Windows 분기: PowerShell에 경로·글자를 환경 변수로 넘기고, 실패하면 RuntimeError
calls = []
def fake_run(cmd, **kw):
    calls.append((cmd, kw))
    return mock.Mock(returncode=0)
with mock.patch.object(server, "MAC", False), mock.patch("subprocess.run", fake_run):
    server.set_clipboard_png(server.Path("C:/tmp/a b.png"))
    server.set_clipboard_text("한글 $x$\n둘째 줄")
(png_cmd, png_kw), (txt_cmd, txt_kw) = calls
assert png_cmd[0] == "powershell" and "-STA" in png_cmd and "'PNG'" in png_cmd[-1]
assert png_kw["env"]["INK_PNG"] == "C:/tmp/a b.png"
assert txt_kw["env"]["INK_TEXT"] == "한글 $x$\n둘째 줄"
with mock.patch.object(server, "MAC", False), \
        mock.patch("subprocess.run", lambda *a, **k: mock.Mock(returncode=1, stderr=b"denied", stdout=b"")):
    try:
        server.set_clipboard_text("x")
        raise AssertionError("should fail")
    except RuntimeError as e:
        assert "denied" in str(e)

print("ok")
