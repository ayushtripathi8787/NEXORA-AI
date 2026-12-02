"""Local document extraction and passage retrieval."""
import io
import re
import zipfile
from pathlib import Path

MAX_BYTES = 40 * 1024 * 1024
MAX_TEXT = 8_000_000


def sections(name, data):
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Choose a nonempty document up to 40 MiB")
    suffix = Path(name).suffix.lower()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ValueError("Install pypdf to import PDFs") from exc
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted or len(reader.pages) > 2000:
            raise ValueError("Choose an unlocked PDF of up to 2,000 pages")
        for index, page in enumerate(reader.pages, 1):
            yield f"page {index}", page.extract_text() or ""
    elif suffix == ".docx":
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > 8_000_000:
                raise ValueError("Word document exceeds extraction limit")
            xml = archive.read(info)
            from defusedxml.ElementTree import fromstring
            root = fromstring(xml)
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            for i, paragraph in enumerate(root.iter(ns + "p"), 1):
                yield f"paragraph {i}", "".join(t.text or "" for t in paragraph.iter(ns + "t"))
    elif suffix in (".txt", ".md", ".csv"):
        yield "text", data.decode("utf-8-sig")
    else:
        raise ValueError("Supported documents are PDF, DOCX, TXT, MD and CSV")


def index_document(store, name, data):
    if not isinstance(name,str) or not name.strip() or len(name)>200 or any(ord(c)<32 or c in "/\\" for c in name):
        raise ValueError("Choose a simple document title, up to 200 characters")
    with store.connect() as db:
        if db.execute("SELECT 1 FROM documents WHERE name=?", (name,)).fetchone():
            raise ValueError("A document with this name already exists")
        doc = db.execute("INSERT INTO documents(name) VALUES(?)", (name,)).lastrowid
        total = count = 0
        for location, body in sections(name, data):
            body = body.strip()
            total += len(body)
            if total > MAX_TEXT:
                raise ValueError("Extracted text exceeds 8,000,000 characters")
            for offset in range(0, len(body), 1600):
                count += 1
                db.execute("INSERT INTO passages(document,location,body) VALUES(?,?,?)",
                           (doc, location, body[offset:offset+1600]))
        if name.lower().endswith(".pdf"):
            db.execute("INSERT INTO originals VALUES(?,?)",(doc,data))
        if not count:
            raise ValueError("No readable text found. Scanned pages require OCR before import.")
    return {"id": doc, "passages": count}


def search(store, name, query):
    terms = set(re.findall(r"\w+", query.casefold()))
    rows = store.rows("""SELECT passages.id, name,location,body FROM passages JOIN documents
                         ON document=documents.id WHERE name=? ORDER BY passages.id""", (name,))
    if not rows:
        raise ValueError("Unknown document")
    ranked = [(sum(r["body"].casefold().count(t) for t in terms), r) for r in rows]
    ranked.sort(key=lambda pair: -pair[0])
    return [r for score, r in ranked if score or not terms][:6]
