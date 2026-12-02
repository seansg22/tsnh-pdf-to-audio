# pdf-to-audio

Turns a PDF (text or scanned) into an audiobook, one mp3 per chapter. Vietnamese and English.

## How it works

1. Read the PDF text (OCR with tesseract if it is scanned).
2. Clean the text (page numbers, broken words).
3. (Optional, for scanned books) Claude Haiku proofreads the OCR text using `ocr-rules.md`: fixes misread words from context and removes non-story parts (headers, index, footnotes).
4. Split into chapters, then into short pieces at `, . ? !` and line breaks.
5. Speak each piece with a TTS voice, add a pause after each one.
6. Join the pieces into `<name>_audio/00.mp3, 01.mp3, ...`.

Voices: `vieneu` ([VieNeu-TTS v3 Turbo](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo), offline, male "Thiện Minh", default; model ~600 MB, downloaded by `make install`), `male` / `female` (Microsoft Edge voices, online), `offline` (macOS `say`).

## Install (macOS, needs Homebrew)

```bash
git clone https://github.com/seansg22/tsnh-pdf-to-audio.git && cd tsnh-pdf-to-audio
make install
```

## Run

```bash
make run PDF=~/Downloads/book.pdf
make run PDF=~/Downloads/book.pdf VOICE=female
```

Output goes next to the PDF. Re-running skips chapters already done.

## Optional: better text for scanned books

Step 3 is not automatic. Give the OCR text (`<name>.txt`) to Claude (Haiku is enough) with the rules in `ocr-rules.md`, save the result as `<name>.fixed.txt` next to the PDF. The tool uses it automatically.
