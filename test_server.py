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

# 전송: Enter 대기를 기다리지 않고 바로 응답하고, Enter는 대기 뒤에 눌린다. 다음 전송은 그 Enter 뒤로 밀린다
import time
PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
keys = []
with mock.patch.object(server, "WAIT", 0.3), mock.patch.object(server, "set_clipboard_png", lambda p: None), \
        mock.patch("pyautogui.hotkey", lambda *k: keys.append("paste")), \
        mock.patch("pyautogui.press", lambda k: keys.append(k)):
    t0 = time.perf_counter()
    assert server.send(server.SendReq(png=PNG), x_ink_token=server.TOKEN)["ok"]
    took = time.perf_counter() - t0
    assert took < 0.1 and keys == ["paste"], (took, keys)
    assert server.send(server.SendReq(png=PNG, enter=False), x_ink_token=server.TOKEN)["ok"]
    assert keys == ["paste", "enter", "paste"], keys
    assert not server.enter_lock.locked()
    assert not server.send(server.SendReq(png="AAAA"), x_ink_token=server.TOKEN)["ok"] and not server.enter_lock.locked()
    print(f"send 응답 {took * 1000:.1f} ms")

print("ok")
