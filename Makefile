VENV  := .venv
VOICE ?= vieneu
PIP   := $(VENV)/bin/pip install -q --index-url https://pypi.org/simple

.PHONY: install run

# make install : sets up everything on a plain Mac (Homebrew, Python, OCR, voice model, Claude CLI)
install:
	@command -v brew >/dev/null || test -x /opt/homebrew/bin/brew || test -x /usr/local/bin/brew || { echo "Installing Homebrew (may ask for your Mac password)..."; NONINTERACTIVE=1 /bin/bash -c "$$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"; }
	@B=$$(command -v brew || ls /opt/homebrew/bin/brew /usr/local/bin/brew 2>/dev/null | head -1); \
	set -e; \
	"$$B" install python@3.11 tesseract tesseract-lang poppler; \
	"$$("$$B" --prefix python@3.11)/bin/python3.11" -m venv $(VENV)
	$(PIP) --upgrade pip
	$(PIP) pypdf edge-tts vieneu soundfile
	@echo "Downloading voice model (~600 MB, one time)..."
	$(VENV)/bin/python -c "from vieneu import Vieneu; Vieneu()"
	@command -v claude >/dev/null || { echo "Installing Claude CLI (optional, used for proofreading)..."; curl -fsSL https://claude.ai/install.sh | bash || echo "Claude CLI not installed; proofreading will be skipped."; }
	@echo ""
	@echo "All set. Convert a book with: make run PDF=book.pdf"
	@echo "To use Claude proofreading, run 'claude' once and sign in."

# make run PDF=book.pdf [VOICE=vieneu|male|female|offline]
run:
	@test -n "$(PDF)" || { echo "usage: make run PDF=book.pdf [VOICE=vieneu|male|female|offline]"; exit 1; }
	@test -x $(VENV)/bin/python || { echo "Run 'make install' first"; exit 1; }
	PATH="$$HOME/.local/bin:$$PATH" $(VENV)/bin/python pdf2audio.py "$(PDF)" $(VOICE)
