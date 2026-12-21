import io, re
MAX = 5 * 1024 * 1024

def extract_text(filename, data):
    name = (filename or "").lower()
    if len(data) > MAX:
        raise ValueError("File is larger than 5 MB")
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(data))
        text = "\n".join((p.extract_text() or "") for p in r.pages)
    elif name.endswith(".docx"):
        import docx
        d = docx.Document(io.BytesIO(data))
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for row in t.rows:
                parts += [c.text for c in row.cells]
        text = "\n".join(parts)
    elif name.endswith(".txt"):
        text = data.decode("utf-8", "replace")
    else:
        raise ValueError("Upload a PDF, DOCX or TXT file")
    text = re.sub(r"[ \t]+", " ", text).strip()
    if len(text) < 50:
        raise ValueError("Could not read text from this file (scanned image?). Paste your skills manually instead.")
    return text[:30000]

def guess_years(text):
    ys = [int(m) for m in re.findall(r"(\d{1,2})\+?\s*(?:years|yrs)", text.lower()) if int(m) < 45]
    return max(ys) if ys else None

def guess_headline(text):
    for line in text.splitlines()[:8]:
        l = line.strip()
        if 8 <= len(l) <= 80 and "@" not in l and not re.search(r"\d{5,}", l) and len(l.split()) >= 2 and l.lower() not in ("resume", "curriculum vitae"):
            if re.search(r"engineer|developer|manager|analyst|designer|lead|architect|consultant|specialist|scientist|executive|officer|head|director|accountant|marketer", l.lower()):
                return l
    return ""
