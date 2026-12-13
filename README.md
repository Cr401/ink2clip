# ink2clip (macOS & Windows)

Write with Apple Pencil on your iPad, tap **Send** once, and the handwriting lands as an image in the AI chat box open in your computer's browser — and gets sent.

## Quick Start (Mac)

```bash
git clone https://github.com/Cr401/ink2clip.git && cd ink2clip
make tailscale      # install Tailscale (once), then sign in on Mac and iPad with the same account
make setup          # create .venv and install dependencies
make accessibility  # allow your terminal app under Accessibility (once)
make run            # start the server; it prints the iPad URL
```

1. On the iPad, open the printed URL (including `?t=...`) in Safari → Share → **Add to Home Screen**.
2. On the Mac, click into the claude.ai (or ChatGPT) message box.
3. Write on the iPad and tap **Send**.

## Quick Start (Windows)

Install [Python](https://www.python.org/downloads/) and [Tailscale](https://tailscale.com/download/windows), sign in to Tailscale on the PC and iPad with the same account, then in PowerShell:

```powershell
git clone https://github.com/Cr401/ink2clip.git; cd ink2clip
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python server.py
```

- No Accessibility permission is needed on Windows. If Windows Firewall asks, allow Python on **private** networks (Tailscale).
- Paste uses Ctrl+V. The clipboard is set through the built-in PowerShell, so no extra packages.
- The `make` commands below are Mac-only. Windows equivalents: LaTeX mode is `$env:ANTHROPIC_API_KEY="sk-ant-..."` then run the server; a new token is `del .ink2clip_token`.

## Mac commands

Run `make help` to see them all.

| Command | What it does |
|---|---|
| `make setup` | Create `.venv` and install dependencies |
| `make tailscale` | Install the Tailscale app with Homebrew (asks for your Mac password) |
| `make run` | Start the server (Tailscale must be connected) |
| `make latex` | Start the server with LaTeX mode (needs `ANTHROPIC_API_KEY`) |
| `make test` | Run the self-check (no network, no API key) |
| `make url` | Print the iPad URL and copy it to the clipboard |
| `make accessibility` | Open System Settings → Privacy & Security → Accessibility |
| `make new-token` | Delete the access token; a new one is created on the next `make run` |

## One-time setup: Tailscale

To stay safe on café or campus Wi-Fi, the server listens **only on your Tailscale address**. Tailscale is a free app that connects only your own devices over an encrypted link. It works even when public Wi-Fi blocks device-to-device traffic.

1. Install Tailscale on the Mac: `make tailscale` (or `brew install --cask tailscale-app`)
2. Install Tailscale on the iPad from the App Store
3. Sign in with the **same account** on both and turn on **Connected**
4. Turn on **Tailnet Lock**. Only devices your own devices have signed can join, so even if Tailscale's servers were compromised, no one else's device could get in.
   - Run `tailscale lock status` on the Mac to see each device's signing key
   - Follow **Settings → Tailnet Lock** in the Tailscale admin console to mark the Mac and iPad as trusted
   - To add a device later, sign it from a trusted device

## Running

```bash
make setup
make run
```

The terminal prints the iPad URL (`http://100.x.x.x:8000/?t=...`). If Tailscale is off, the server won't start.

The first time only, open **the full URL (including `?t=`)** in iPad Safari, then Share → **Add to Home Screen**. After that, just tap the icon. The URL and token don't change. Lost it? `make url` prints it again and copies it.

### Mac: Accessibility permission

`pyautogui` needs permission to press keys. Without it, no keys are pressed and **no error is shown**.

Run `make accessibility` (System Settings → Privacy & Security → **Accessibility**), turn on the app you run the server from (Terminal, iTerm, VS Code, …), then restart the server.

## Using it

1. In the Mac browser, **click into the claude.ai (or ChatGPT) message box** so the cursor is there
2. Write on the iPad and tap **Send**
3. The image is pasted and Enter is pressed 0.5 seconds later

| Button | Action |
|---|---|
| Send (blue circle, top center) | Crops to what you wrote, sends it, and clears the page on success. Undo brings back what you just sent |
| ↶ Undo | Undoes one stroke, erase, or clear at a time |
| Eraser | Rub over strokes to delete them whole. Tap again to return to the pen |
| Trash | Clear all (undoable) |
| Paper | Cycles lined → grid → blank. Lines and grid are on-screen only; the sent image always has a white background |
| Pen only | Only Pencil draws; a finger scrolls up and down (on by default) |
| Auto-send | When off, pastes without pressing Enter (on by default) |
| Keep | When on, the page isn't cleared after sending so you can keep writing (off by default) |
| LaTeX | Converts handwriting to `$...$` LaTeX text instead of an image (shown only when an API key is set) |

**Scribble to erase**: without the eraser, scrub back and forth over writing with the Pencil and that writing plus the scribble are erased. If it erased the wrong thing, tap Undo once. Scribbles on empty space are kept as ink.

**Settings**: the sliders button at the end of the toolbar opens a panel where you can tune scribble-erase sensitivity (small and large scribbles separately), the number of back-and-forth passes needed, and the palm-rejection time. Values are saved on the iPad; **기본값** restores the defaults.

**Palm**: with **Pen only** on, you can rest your hand on the screen while writing. Touches within 0.15 s after lifting the pen and very large contacts are ignored, and if the palm scrolled the page right before the pen touched down, that scroll is reverted. So finger scrolling doesn't work for 0.15 s right after writing (dragging a lasso selection works immediately).

**Lasso**: turn on the lasso tool and draw around the writing you want to move; the strokes inside are grouped (blue dashed box). Drag inside the box with the pen or a finger to move them; draw outside it to make a new selection. Moves undo in one step. After a move, the tool switches back to the pen by itself; so does scrolling or zooming with nothing selected. Tap the lasso button again to return to the pen.

**Three-finger tap**: with **Pen only** on, double-tap with three fingers to undo once; each further tap undoes one more. A single tap is treated as accidental and ignored.

**Zoom**: with **Pen only** on, pinch out to zoom up to 400%; pinch in to go back to 100%. While zoomed, pan with one finger. The sent image is always at original size. On the Mac, pinch on the trackpad.

For long work, push the page up with a finger and keep writing below. Everything you scrolled through is sent as one image. With **Pen only** off, fingers draw, so you can't scroll.

If image upload is slow and Enter fires too early, increase the wait:

```bash
INK_IMAGE_WAIT=3 make run
```

## LaTeX mode (optional)

Reads your handwriting with the Claude API and pastes Markdown LaTeX like `$x^2$`. Useful for chat boxes that can't read images, or when you want equations as text.

1. Create an API key at https://console.anthropic.com (billed by usage)
2. Start the server with the key:

```bash
ANTHROPIC_API_KEY=sk-ant-... make latex
```

3. The terminal shows LaTeX mode is on, and a **LaTeX** button appears at the bottom of the iPad screen

Conversion takes a few seconds. With this mode on, your handwriting images are sent to Anthropic's servers.

## Security

- The server listens only on your Tailscale address (100.x). People on the same café Wi-Fi can't reach it, and Tailscale encrypts the traffic.
- Even your own Tailscale devices are rejected at `/send` without the token. The token is stored in `.ink2clip_token` (git-ignored).
- If you think the token leaked, run `make new-token` and restart the server, then re-create the Home Screen icon from the new URL.
- Each send overwrites whatever was on the Mac clipboard.
