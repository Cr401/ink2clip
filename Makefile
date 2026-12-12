# macOS-only helper commands. Run `make help` to list them.
PY := .venv/bin/python

.PHONY: help setup tailscale run latex test url accessibility new-token

help:
	@grep -E '^[a-z-]+:.*## ' Makefile | awk -F':.*## ' '{printf "  make %-14s %s\n", $$1, $$2}'

setup: ## Create .venv and install dependencies
	python3 -m venv .venv
	$(PY) -m pip install -r requirements.txt

tailscale: ## Install the Tailscale app with Homebrew
	brew install --cask tailscale-app

run: ## Start the server (Tailscale must be connected)
	$(PY) server.py

latex: ## Start the server with LaTeX mode (needs ANTHROPIC_API_KEY)
	@test -n "$$ANTHROPIC_API_KEY" || { echo "Set ANTHROPIC_API_KEY first"; exit 1; }
	$(PY) server.py

test: ## Run the self-check (no network, no API key)
	$(PY) test_server.py

url: ## Print the iPad URL and copy it to the clipboard
	@u="http://$$(tailscale ip -4 | head -1):8000/?t=$$(cat .ink2clip_token)"; echo "$$u"; printf %s "$$u" | pbcopy; echo "(copied)"

accessibility: ## Open System Settings > Privacy & Security > Accessibility
	open "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"

new-token: ## Delete the access token; a new one is made on next `make run`
	rm -f .ink2clip_token
	@echo "Token removed. Restart the server and re-add the Home Screen icon on iPad."
