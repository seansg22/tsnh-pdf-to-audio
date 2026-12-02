# pdf-to-audio

Turn a PDF book into an audiobook. Works with Vietnamese and English, scanned or normal PDFs. You get one mp3 per chapter.

## How it works

1. Reads the text from your PDF (scanned pages are read with OCR).
2. Optional: Claude fixes reading mistakes and removes page numbers, headers and other non-story parts.
3. Reads the text aloud, with short pauses at commas, full stops and line breaks.
4. Saves the audio, one file per chapter.

Default voice: a natural male Vietnamese voice ("Thiện Minh", from [VieNeu-TTS](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo)). It runs on your computer, so no internet is needed after install.

## Install (any Mac, nothing needed first)

```bash
git clone https://github.com/seansg22/tsnh-pdf-to-audio.git
cd tsnh-pdf-to-audio
make install
```

This installs everything for you: Homebrew, Python, the text reader (OCR), the voice (about 600 MB, one time) and the Claude app. It may ask for your Mac password.

![make install](docs/install.png)

## Run

```bash
make run PDF=path/to/book.pdf
```

It asks you two questions:

- Use Claude to proofread the text? (better quality for scanned books, uses your Claude usage). If Claude is not installed or signed in, it shows a warning and carries on. To sign in, run `claude` once.
- Run in parallel? (faster, but your computer works harder)

When it finishes, it shows where the text and audio files are.

![make run](docs/run.png)

Other voices: add `VOICE=female`, `VOICE=male` (online voices) or `VOICE=offline`.

If you stop halfway, run the same command again. Finished chapters are skipped.

## Example

The [examples](examples) folder has a small sample:

- [book.pdf](examples/book.pdf): the input
- [book.txt](examples/book.txt): the text read from it
- [book.mp3](examples/book.mp3): the audio ([click to play in your browser](https://github.com/seansg22/tsnh-pdf-to-audio/raw/main/examples/book.mp3))

## Tip: scanned books

For the best result, let Claude proofread (answer `y` to the first question). The proofreading rules are in [ocr-rules.md](ocr-rules.md). You can edit them to fit your book.
