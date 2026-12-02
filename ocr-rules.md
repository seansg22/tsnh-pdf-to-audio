# OCR cleanup rules (Vietnamese audiobook)

Used by the Haiku proofreading step. Edit this file to change behavior; no prompt changes needed.

## 1. Fix (from context)
- Wrong or missing Vietnamese accents, e.g. "Cac" -> "Các", "thúc day" -> "thúc đẩy"
- Misread letters, broken or merged words, stray characters
- Fix every error you can identify, including names and common words

## 2. Known fixes
### 2a. Always safe (one possible meaning, replace everywhere)
| Wrong | Right |
|---|---|
| Hồ Chi Minh | Hồ Chí Minh |
| Chuyện với Thanh | Chuyện với Thánh |
| Tân Sơn Nhứt | Tân Sơn Nhất |

### 2b. Ambiguous (NEVER blind replace; decide from the surrounding sentence)
One OCR form can come from several real words. Read the whole sentence and pick the one that fits.
Examples:
- "day" -> "dậy" (thức dậy, ngủ dậy) or "đẩy" (thúc đẩy) or "dạy" (dạy học) or "đây"
- "Cac" -> "Các" (plural marker); "ban" -> "bạn" or "bàn" or "bản" or "ban"
- "va" -> "và" (and) but "va chạm" stays "va"
- "bác di" -> "bác ái" only when the sentence is about love or charity
- "Chi" -> "Chí" in "Hồ Chí Minh"/"ý chí"/"chí khí", but "Chị" (older sister), "chi" (spend) are different
Rule: if context does not make exactly one choice clearly right, keep the original.

## 3. Remove (not for audio)
- Page numbers, running headers and footers
- Repeated book title or author lines ("Chuyện với Thánh", "Nguyễn Thành Nam")
- Cover and back-cover blurbs
- Publisher, copyright, printing, ISBN, barcode info
- Table of contents, index, bibliography, reference lists
- Footnote numbers and footnote text lines
- Photo captions and credits
- Scan garbage (lines of `|`, `~`, `'`, random symbols)

## 4. Keep
- All real story text, word for word, with only OCR fixes
- Never delete or shorten a real sentence or paragraph
- Chapter titles ("CHƯƠNG 10" and its title), each on its own line

## 5. Format
- Join lines that were only broken by page layout into full sentences
- One paragraph per line, blank line between paragraphs
- Normal Vietnamese punctuation (keep commas, periods, quotes); numbers as in the source

## 6. Never
- Do not apply a fix from section 2b without checking the sentence it is in
- Do not summarize, rewrite, translate, or add anything
- If unsure about a word, keep the original
