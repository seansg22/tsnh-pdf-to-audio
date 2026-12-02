#!/usr/bin/env python3
"""usage: python pdf2audio.py book.pdf [male|female|offline|vieneu|voice-name]   -> book.mp3, or one mp3 per chapter in book_audio/ (Windows + macOS)
First run installs its own dependencies (pypdf, edge-tts). Needs Python 3 + internet.
Voice: natural Microsoft neural voice (free, no key). Auto-picks Vietnamese or English, female by default;
list voices with: edge-tts --list-voices
Pauses (total gap): comma ~0.4s, dot/?/! ~1s, line end and paragraph ~1.5s (edit PAUSE below).
Scanned PDFs: OCR needs `tesseract` (+vie data) and `pdftoppm` on PATH; text cached as book.txt.
ponytail: OCR language fixed to vie+eng; one mp3 for the whole book."""
import asyncio, hashlib, os, re, shutil, subprocess, sys, tempfile, unicodedata
from collections import Counter
from pathlib import Path

try:
    from pypdf import PdfReader
    import edge_tts
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "pypdf", "edge-tts"])
    from pypdf import PdfReader
    import edge_tts

PAUSE = {",": 0.05, ";": 0.15, ":": 0.15, ".": 0.65, "!": 0.65, "?": 0.65, "line": 1.15, "para": 1.15}  # on top of ~0.35s kept around each clip
SILENCE = b"\xff\xf3\x64\xc4" + b"\0" * 140  # 1 silent mp3 frame (24kHz mono) = 24ms
VOICES = {"vi": ("vi-VN-HoaiMyNeural", "vi-VN-NamMinhNeural"), "en": ("en-US-AriaNeural", "en-US-AndrewNeural")}  # (female, male)
VI = re.compile("[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", re.I)

def pieces(text):
    """-> [(speech, pause_seconds)]"""
    out = []
    for para in re.split(r"\n\s*\n", text):
        segs, buf = [], ""
        for line in (l.strip() for l in para.splitlines()):
            if not line: continue
            buf += (" " if buf else "") + line
            if line[-1] in ".!?:":  # real line end; otherwise it is just a PDF layout wrap
                segs.append(buf); buf = ""
        if buf: segs.append(buf)
        for seg in segs:
            ps = re.findall(r".+?(?:[,;:!?.](?=\s|$)|$)", seg)
            for i, p in enumerate(ps):
                pause = PAUSE.get(p[-1], PAUSE["."])
                if i == len(ps) - 1: pause = max(pause, PAUSE["line"])
                out.append([p.strip(), pause])
        if out: out[-1][1] = PAUSE["para"]
    return out

def _base(w):  # "Các" -> "cac"
    return "".join(c for c in unicodedata.normalize("NFD", w.lower().replace("đ", "d")) if not unicodedata.combining(c))

def clean(text):
    """Post-OCR cleanup: hyphen joins, page numbers, junk symbols, and rare words that
    differ from a very common word only by accents (Cac -> Các). Learns from the book itself.
    ponytail: accent-only fixes; a real word seen <=3 times with a 30x commoner accent twin gets changed."""
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = "\n".join(l for l in text.splitlines() if not re.fullmatch(r"\W*\d{0,4}\W*", l.strip()) or not l.strip())
    text = re.sub(r"[|_~^*#\\<>{}\[\]=]+", " ", text)
    cnt = Counter(w for w in re.findall(r"\w+", text.lower()))
    twins = {}
    for w, c in cnt.items():
        if c >= 20 and w.isalpha(): twins.setdefault(_base(w), []).append((c, w))
    def fix(m):
        w = m.group(0); lw = w.lower()
        if cnt[lw] > 3 or not w.isalpha(): return w
        best = max(twins.get(_base(w), []), default=None)
        if best and best[1] != lw and best[0] >= 30 * cnt[lw]:
            return best[1].capitalize() if w[0].isupper() else best[1]
        return w
    return re.sub(r"\w+", fix, text)

SKIPPED = []
SHARD = tuple(map(int, os.environ['SHARD'].split('/'))) if os.environ.get('SHARD') else None  # e.g. SHARD=0/5

async def speak(text, voice, sem, cache, done):
    if not any(c.isalnum() for c in text): return b""
    f = cache / (hashlib.sha1((voice + text).encode()).hexdigest()[:20] + ".mp3")  # finished pieces survive a crash
    if f.exists():
        return f.read_bytes()
    async with sem:
        for attempt in range(8):
            try:
                c = edge_tts.Communicate(text, voice, boundary="WordBoundary")
                audio, end = b"", 0
                async for m in c.stream():
                    if m["type"] == "audio": audio += m["data"]
                    elif m["type"] == "WordBoundary": end = m["offset"] + m["duration"]  # 100ns units
                # the service pads every clip with ~0.85s of silence at the end: cut it (48kbps mp3 = 6000 B/s, 144B frames)
                if end: audio = audio[: int((end / 1e7 + 0.1) * 6000) // 144 * 144]
                f.write_bytes(audio)
                done.append(1)
                if len(done) % 200 == 0: print(f"{len(done)} pieces done", flush=True)
                return audio
            except Exception:
                if attempt == 7:  # one stubborn piece should not kill a whole book; many failures means an outage
                    SKIPPED.append(text)
                    print("SKIPPED:", text[:80], flush=True)
                    if len(SKIPPED) > 50: raise
                    return b""
                await asyncio.sleep(2 ** attempt)  # 1,2,4..64s: also rides out rate limiting

def ocr_page(src, n, lang):
    with tempfile.TemporaryDirectory() as d:
        img = f"{d}/p"
        subprocess.run(["pdftoppm", "-r", "150", "-gray", "-png", "-singlefile", "-f", str(n), "-l", str(n), str(src), img], check=True)
        return subprocess.run(["tesseract", img + ".png", "-", "-l", lang], capture_output=True, check=True).stdout.decode("utf-8")

def get_text(src):
    if src.suffix.lower() == ".txt": return src.read_text(encoding="utf-8")  # plain text input
    txt = src.with_suffix(".txt")  # cached, so OCR runs once
    if txt.exists(): return txt.read_text(encoding="utf-8")
    pages = PdfReader(src).pages
    text = "\n".join(p.extract_text() or "" for p in pages).strip()
    if not text:  # scanned PDF -> OCR (needs poppler + tesseract; Vietnamese pack = tesseract lang "vie")
        from concurrent.futures import ThreadPoolExecutor
        lang = "vie+eng"
        print(f"scanned PDF, running OCR on {len(pages)} pages (slow, one time) ...")
        with ThreadPoolExecutor() as ex:
            text = "\n\n".join(ex.map(lambda n: ocr_page(src, n, lang), range(1, len(pages) + 1)))
    txt.write_text(text, encoding="utf-8")
    return text

def proofread(text):
    """Ask Claude Haiku (via the `claude` CLI) to fix OCR errors using ocr-rules.md. Chunks run in parallel; a failed chunk stays as is."""
    from concurrent.futures import ThreadPoolExecutor
    rules = (Path(__file__).parent / "ocr-rules.md").read_text(encoding="utf-8")
    chunks, buf = [], ""
    for para in re.split(r"\n\s*\n", text):
        if len(buf) + len(para) > 15000 and buf: chunks.append(buf); buf = ""
        buf += para + "\n\n"
    chunks.append(buf)
    def fix(c):
        prompt = f"{rules}\n\nProofread the text below following these rules. Output ONLY the cleaned text, no comments.\n\n{c}"
        r = subprocess.run(["claude", "-p", "--model", "haiku", "--tools", "", "--no-session-persistence"], input=prompt, capture_output=True, text=True)
        out = r.stdout.strip()
        return out + "\n\n" if r.returncode == 0 and len(out) > len(c) * 0.3 else c  # ponytail: tiny output = refusal/error, keep original
    done = 0
    with ThreadPoolExecutor(4) as ex:
        res = []
        for o in ex.map(fix, chunks):
            res.append(o); done += 1; print(f"proofread {done}/{len(chunks)}", flush=True)
    if "".join(res) == text.strip() + "\n\n" or all(o is c for o, c in zip(res, chunks)):
        print("WARNING: Claude did not return anything (not signed in? run 'claude' once). Text left as is.")
    return "".join(res)

def prepare(src):
    """Offer to proofread the text with Claude (once, before any audio work). Never fails the run."""
    fixed = src.with_suffix(".fixed.txt")
    if fixed.exists() or src.suffix.lower() != ".pdf" or not (os.environ.get("PROOFREAD") or sys.stdin.isatty()): return
    ans = os.environ.get("PROOFREAD") or input("Use Claude (Haiku) to proofread the text first? Better quality, uses your Claude usage. [y/N] ")
    if not ans.strip().lower().startswith("y"): return
    os.environ["PATH"] += os.pathsep + str(Path.home() / ".local" / "bin")
    if not shutil.which("claude"):
        print("WARNING: Claude CLI is not installed (run 'make install'). Skipping proofreading."); return
    try: fixed.write_text(proofread(clean(get_text(src))), encoding="utf-8")
    except Exception as e: print(f"WARNING: proofreading failed ({e}). Skipping."); fixed.unlink(missing_ok=True)

def report(src):
    """Print where the text and audio ended up."""
    fixed, d = src.with_suffix(".fixed.txt"), src.with_name(src.stem + "_audio")
    txt = src if src.suffix.lower() == ".txt" else fixed if fixed.exists() else src.with_suffix(".txt")
    if txt.exists(): print("Text :", txt.resolve())
    if d.exists(): print("Audio:", d.resolve(), f"({len(list(d.glob('*.*3')) + list(d.glob('*.m4a')))} files)")
    elif src.with_suffix(".mp3").exists(): print("Audio:", src.with_suffix(".mp3").resolve())

async def main(src, voice):
    fixed = src.with_suffix(".fixed.txt")  # optional hand/LLM-corrected text wins over auto cleanup
    prepare(src)
    text = fixed.read_text(encoding="utf-8") if fixed.exists() else clean(get_text(src))
    if not text.strip(): sys.exit("no text found")
    if voice in (None, "male", "female"):
        voice = VOICES["vi" if VI.search(text) else "en"][voice == "male"]
    # one mp3 per chapter (heading lines like "CHƯƠNG 5"); no headings -> one file
    secs = [x for x in re.split(r"(?m)^(?=(?:CHƯƠNG|CHAPTER|PHẦN)\s+\w+\s*$)", text) if x.strip()]
    plist = [pieces(x) for x in secs]
    if voice.startswith("vieneu"):  # offline neural voice: pip install vieneu (Python 3.10-3.12). "vieneu:Thiện Minh" picks a preset
        import numpy as np, soundfile as sf
        from vieneu import Vieneu
        name = voice.partition(":")[2] or "Thiện Minh"
        tts = Vieneu(); sr = tts.sample_rate
        if len(secs) == 1: outs = [src.with_suffix(".mp3")]
        else:
            d = src.with_name(src.stem + "_audio"); d.mkdir(exist_ok=True)
            outs = [d / f"{i:02d}.mp3" for i in range(len(secs))]
        for i, (out, ps) in enumerate(zip(outs, plist)):
            if out.exists(): continue  # resume: finished chapters are skipped
            if SHARD and i % SHARD[1] != SHARD[0]: continue  # run N copies in parallel: SHARD=k/N python ...
            parts = []
            for t, pause in ps:
                if any(c.isalnum() for c in t):
                    for attempt in range(2):
                        try: a = np.asarray(tts.infer(t, voice=name), dtype="float32").ravel(); break
                        except Exception: a = None
                    if a is not None:
                        nz = np.flatnonzero(np.abs(a) > 0.01)  # trim the clip's own silence, keep 50ms
                        if len(nz): a = a[max(nz[0] - sr // 20, 0): nz[-1] + sr // 20]
                        parts.append(a)
                    else: SKIPPED.append(t); print("SKIPPED:", t[:80], flush=True)
                parts.append(np.zeros(int((pause + 0.25) * sr), "float32"))
            tmp = out.with_suffix(".part.mp3")
            sf.write(str(tmp), np.concatenate(parts), sr, format="MP3"); tmp.rename(out)
            print(f"file {i + 1}/{len(plist)} done", flush=True)
        print("wrote", outs[0].parent if len(outs) > 1 else outs[0], f"({len(SKIPPED)} pieces skipped)" if SKIPPED else ""); return
    if voice == "offline":  # macOS only: built-in `say`, no internet. Vietnamese voice = Linh (female only)
        v = "Linh" if VI.search(text) else "Samantha"
        d = src.with_name(src.stem + "_audio"); d.mkdir(exist_ok=True)
        for i, ps in enumerate(plist):
            body = "\n".join(f"{t.replace('[[', ' ')}[[slnc {round((pause + 0.25) * 1000)}]]" for t, pause in ps)
            with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8") as tf:
                tf.write(body); tf.flush()
                subprocess.run(["say", "-v", v, "-f", tf.name, "-o", str(d / f"{i:02d}.m4a"), "--data-format=aac"], check=True)
            print(f"file {i + 1}/{len(plist)} done", flush=True)
        print("wrote", d); return
    allp = [p for ps in plist for p in ps]
    print(f"{len(allp)} pieces in {len(secs)} files, voice {voice} ...")
    cache = src.with_suffix(".cache"); cache.mkdir(exist_ok=True)  # rerun after a failure resumes from here
    sem, done = asyncio.Semaphore(4), []
    audio = await asyncio.gather(*(speak(t, voice, sem, cache, done) for t, _ in allp))
    if len(secs) == 1: outs = [src.with_suffix(".mp3")]
    else:
        d = src.with_name(src.stem + "_audio"); d.mkdir(exist_ok=True)
        outs = [d / f"{i:02d}.mp3" for i in range(len(secs))]
    i = 0
    for out, ps in zip(outs, plist):
        with open(out, "wb") as f:
            for a, (_, pause) in zip(audio[i:i + len(ps)], ps):
                f.write(a + SILENCE * round(pause / 0.024))
        i += len(ps)
    shutil.rmtree(cache, ignore_errors=True)
    print("wrote", outs[0].parent if len(outs) > 1 else outs[0], f"({len(SKIPPED)} pieces skipped)" if SKIPPED else "")

if len(sys.argv) not in (2, 3) or not sys.argv[1].lower().endswith((".pdf", ".txt")):
    sys.exit(__doc__)
src, voice = Path(sys.argv[1]), sys.argv[2] if len(sys.argv) == 3 else None
if not SHARD and sys.stdin.isatty():
    prepare(src); os.environ["PROOFREAD"] = "n"  # ask once, up front
if voice and voice.startswith("vieneu") and not SHARD and sys.stdin.isatty():
    cpu = os.cpu_count() or 4
    ans = os.environ.get("WORKERS") or input(f"Run in parallel? Faster, but heavier on your computer. Workers 1-{cpu} (Enter = 1): ")
    n = min(int(ans), cpu) if ans.strip().isdigit() else 1
    if n > 1:
        env = dict(os.environ, OMP_NUM_THREADS=str(max(1, cpu // n)))
        for p in [subprocess.Popen([sys.executable, __file__, sys.argv[1], voice], env=dict(env, SHARD=f"{k}/{n}")) for k in range(n)]: p.wait()
        report(src); sys.exit()
asyncio.run(main(src, voice))
if not SHARD: report(src)
