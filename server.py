"""ink2clip 서버 (macOS·Windows): iPad에서 받은 손글씨 PNG를 클립보드에 넣고 붙여넣기(+Enter)한다."""
import base64
import binascii
import ipaddress
import json
import os
import secrets
import socket
import sys
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pyautogui
import uvicorn
from fastapi import FastAPI, Header
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

WAIT = float(os.environ.get("INK_IMAGE_WAIT", "0.5"))
HERE = Path(__file__).parent
MAC = sys.platform == "darwin"
if MAC:
    import AppKit  # pyautogui와 함께 설치되는 pyobjc
pyautogui.PAUSE = 0  # 기본값은 키 입력마다 0.1초씩 쉰다
PNG_PATH = Path(tempfile.gettempdir()) / "ink2clip.png"
TOKEN_FILE = HERE / ".ink2clip_token"
API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
LATEX_PROMPT = ("이 이미지는 손으로 쓴 수학 풀이다. 그대로 Markdown으로 옮겨 적어라. "
                "수식은 인라인이면 $...$, 별도 줄이면 $$...$$ LaTeX로 쓴다. "
                "옮겨 적은 내용만 출력하고 설명이나 코드블록 표시는 붙이지 마라. 읽을 수 없는 부분은 [?]로 둔다.")


def load_token():
    # 한 번 만든 토큰을 파일에 저장해 두므로 iPad 홈 화면 주소가 계속 유효하다
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text().strip()
    t = secrets.token_urlsafe(24)
    TOKEN_FILE.write_text(t)
    TOKEN_FILE.chmod(0o600)
    return t


TOKEN = load_token()

app = FastAPI()


class SendReq(BaseModel):
    png: str  # base64 (data URL 접두어 허용)
    enter: bool = True
    latex: bool = False


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, timeout=15, **kw)
    if r.returncode != 0:
        err = (r.stderr or r.stdout or b"").decode(errors="replace").strip()
        raise RuntimeError(f"클립보드 실패: {err}")


# Windows: 추가 패키지 없이 PowerShell로 클립보드를 쓴다. 경로·글자는 환경 변수로 넘겨 따옴표 문제를 피한다
PS = ["powershell", "-NoProfile", "-NonInteractive", "-STA", "-Command"]
# 브라우저는 'PNG' 형식을 먼저 읽고, 못 읽는 앱을 위해 일반 비트맵도 함께 넣는다
PS_PNG = ("Add-Type -AssemblyName System.Windows.Forms, System.Drawing; "
          "$b = [IO.File]::ReadAllBytes($env:INK_PNG); "
          "$d = New-Object Windows.Forms.DataObject; "
          "$d.SetImage([Drawing.Image]::FromStream((New-Object IO.MemoryStream(,$b)))); "
          "$d.SetData('PNG', (New-Object IO.MemoryStream(,$b))); "
          "[Windows.Forms.Clipboard]::SetDataObject($d, $true)")


def set_clipboard_png(path: Path):
    if MAC:
        # osascript를 띄우면 70ms, 직접 넣으면 1ms 미만
        pb = AppKit.NSPasteboard.generalPasteboard()
        pb.clearContents()
        if not pb.setData_forType_(AppKit.NSData.dataWithContentsOfFile_(str(path)), AppKit.NSPasteboardTypePNG):
            raise RuntimeError("클립보드 실패")
    else:
        run(PS + [PS_PNG], env={**os.environ, "INK_PNG": str(path)})


def set_clipboard_text(text: str):
    if MAC:
        run(["pbcopy"], input=text.encode(), env={**os.environ, "LC_CTYPE": "UTF-8"})  # 한글 깨짐 방지
    else:
        run(PS + ["Set-Clipboard -Value $env:INK_TEXT"], env={**os.environ, "INK_TEXT": text})


def to_latex(png: bytes) -> str:
    # 의존성을 늘리지 않으려고 SDK 대신 표준 라이브러리로 Messages API를 직접 호출한다
    body = {
        "model": "claude-opus-5-5",
        "max_tokens": 4096,
        "output_config": {"effort": "low"},  # 받아쓰기는 단순 작업이라 빠르게
        "fallbacks": "default",  # 안전 필터가 거절하면 서버가 다른 모델로 다시 시도
        "messages": [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                         "data": base64.b64encode(png).decode()}},
            {"type": "text", "text": LATEX_PROMPT},
        ]}],
    }
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(), headers={
        "content-type": "application/json",
        "x-api-key": API_KEY,
        "anthropic-version": "2026-10-21",
        "anthropic-beta": "server-side-fallback-2026-07-01",
    })
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Claude API {e.code}: {e.read().decode(errors='replace')[:300]}")
    if res.get("stop_reason") == "refusal":
        raise RuntimeError("Claude가 변환을 거절함")
    text = "".join(b["text"] for b in res.get("content", []) if b.get("type") == "text").strip()
    if not text:
        raise RuntimeError("변환 결과가 비었음")
    return text


@app.get("/")
def index():
    # 매번 서버에 바뀌었는지 묻게 한다: 안 그러면 브라우저가 고치기 전 페이지를 계속 쓴다
    return FileResponse(HERE / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/apple-touch-icon.png")
def icon():
    return FileResponse(HERE / "apple-touch-icon.png")


@app.get("/config")
def config():
    return {"latex": bool(API_KEY)}


enter_lock = threading.Lock()  # 앞 전송의 Enter가 눌리기 전에 다음 붙여넣기가 끼어들지 않게 한다


def enter_later(wait):
    try:
        time.sleep(wait)
        pyautogui.press("enter")
    finally:
        enter_lock.release()


@app.post("/send")
def send(req: SendReq, x_ink_token: str = Header(default="")):  # sync 함수라 락 대기가 이벤트 루프를 막지 않는다
    if not secrets.compare_digest(x_ink_token, TOKEN):
        return JSONResponse({"ok": False, "text": "토큰 불일치: 서버가 출력한 주소로 다시 여세요"}, status_code=403)
    enter_lock.acquire()
    handed = False  # 락을 enter_later에 넘겼는지
    try:
        b64 = req.png.split(",", 1)[-1]
        data = base64.b64decode(b64, validate=True)
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            return {"ok": False, "text": "PNG가 아님"}
        if req.latex:
            if not API_KEY:
                return {"ok": False, "text": "ANTHROPIC_API_KEY가 없어 LaTeX 모드를 쓸 수 없음"}
            set_clipboard_text(to_latex(data))
            wait = 0.3  # 텍스트는 업로드가 없어 짧게
        else:
            PNG_PATH.write_bytes(data)
            set_clipboard_png(PNG_PATH)
            wait = WAIT  # 채팅창이 이미지 업로드를 끝낼 때까지 대기
        pyautogui.hotkey("command" if MAC else "ctrl", "v")
        if req.enter:
            # Enter를 기다리지 않고 바로 응답해 iPad에서 곧장 이어 쓸 수 있다
            threading.Thread(target=enter_later, args=(wait,), daemon=True).start()
            handed = True
        kind = "LaTeX " if req.latex else ""
        return {"ok": True, "text": kind + ("전송됨" if req.enter else "붙여넣음")}
    except (binascii.Error, ValueError):
        return {"ok": False, "text": "base64 디코딩 실패"}
    except Exception as e:
        return {"ok": False, "text": str(e)}
    finally:
        if not handed:
            enter_lock.release()


def tailscale_ip():
    # 100.100.100.100은 Tailscale 내부 DNS 주소. 경로가 Tailscale을 타면 내 100.x IP가 나온다 (패킷은 안 보냄)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("100.100.100.100", 80))
            ip = s.getsockname()[0]
        except OSError:
            return None
    return ip if ipaddress.ip_address(ip) in ipaddress.ip_network("100.64.0.0/10") else None


if __name__ == "__main__":
    if sys.platform not in ("darwin", "win32"):
        sys.exit("ink2clip은 macOS와 Windows에서만 동작합니다.")
    if MAC:
        # pyautogui가 첫 키를 누르면 python이 Dock 앱으로 등록돼 아이콘이 계속 튄다. 미리 Dock 표시를 막는다
        AppKit.NSApplication.sharedApplication().setActivationPolicy_(AppKit.NSApplicationActivationPolicyProhibited)
    # 카페·학교 Wi-Fi에 열리지 않도록 Tailscale 주소에만 연다 (WireGuard로 암호화, 내 기기만 접근)
    ip = tailscale_ip()
    if not ip:
        sys.exit("Tailscale이 꺼져 있습니다. 노트북과 iPad에서 Tailscale을 켠 뒤 다시 실행하세요 (README 참고).")
    print("  LaTeX 모드: " + ("켜짐" if API_KEY else "꺼짐 (ANTHROPIC_API_KEY 없음)"), flush=True)
    print(f"\n  iPad Safari에서 열기 → http://{ip}:8000/?t={TOKEN}\n", flush=True)
    uvicorn.run(app, host=ip, port=8000)
