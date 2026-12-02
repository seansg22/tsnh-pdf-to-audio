PY      ?= $(shell command -v python3.11 || command -v python3.12 || command -v python3.10 || echo python3)
VENV    := .venv
VOICE   ?= vieneu
PIP     := $(VENV)/bin/pip install -q --index-url https://pypi.org/simple

.PHONY: install run

# make install : set up everything after cloning (macOS, needs Homebrew)
install:
	@command -v brew >/dev/null || { echo "Install Homebrew first: https://brew.sh"; exit 1; }
	brew install tesseract tesseract-lang poppler
	$(PY) -m venv $(VENV)
	$(PIP) --upgrade pip
	$(PIP) pypdf edge-tts vieneu soundfile
	@echo "Downloading voice model (~600 MB, one time)..."
	$(VENV)/bin/python -c "from vieneu import Vieneu; Vieneu()"
	@echo "Done. Try: make run PDF=book.pdf"

# make run PDF=book.pdf [VOICE=vieneu|male|female|offline] 
run:
	@test -n "$(PDF)" || { echo "usage: make run PDF=book.pdf [VOICE=vieneu|male|female|offline]"; exit 1; }
	@test -x $(VENV)/bin/python || { echo "Run 'make install' first"; exit 1; }
	$(VENV)/bin/python pdf2audio.py "$(PDF)" $(VOICE)
