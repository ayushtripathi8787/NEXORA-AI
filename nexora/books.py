"""Persistent per-book conversations and passage bookmarks."""
import re
import unicodedata
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS book_sessions(document INTEGER PRIMARY KEY, chat INTEGER UNIQUE, position INTEGER DEFAULT 0, touched INTEGER);
CREATE TABLE IF NOT EXISTS originals(document INTEGER PRIMARY KEY,pdf BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS preferences(key TEXT PRIMARY KEY,value TEXT);
"""


def normalize(text):
    normalized = unicodedata.normalize("NFKC",text).casefold()
    # Preserve Indic vowel signs and other combining marks within titles.
    words = "".join(c if c.isalnum() or unicodedata.category(c).startswith("M") else " " for c in normalized)
    return " ".join(words.split())


def matches(store, utterance):
    phrase = " " + normalize(utterance) + " "
    docs = store.rows("SELECT id,name FROM documents ORDER BY name")
    hits = [doc for doc in docs if " "+normalize(Path(doc["name"]).stem)+" " in phrase]
    if hits:
        longest = max(len(normalize(Path(doc["name"]).stem)) for doc in hits)
        return [d for d in hits if len(normalize(Path(d["name"]).stem)) == longest]
    query = re.sub(r"^(?:(?:please|open|resume|read|the|my|book|pdf|called|named) )+", "", phrase.strip())
    return [d for d in docs if query and " "+query+" " in " "+normalize(Path(d["name"]).stem)+" "]


def open_book(store, document=None, move=0, passage=None):
    from agent import now
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if document is None:
            recent = db.execute("SELECT document FROM book_sessions ORDER BY touched DESC LIMIT 1").fetchone()
            if not recent:
                raise ValueError("Open a book from your Library first")
            document = recent[0]
        book = db.execute("SELECT name FROM documents WHERE id=?", (document,)).fetchone()
        if not book:
            raise ValueError("Unknown book")
        session = db.execute("SELECT * FROM book_sessions WHERE document=?", (document,)).fetchone()
        if not session:
            chat = db.execute("INSERT INTO chats(title,created) VALUES(?,?)",("Reading · "+book[0],now())).lastrowid
            position = 0
        else:
            chat, position = session["chat"], session["position"]
        count = db.execute("SELECT count(*) FROM passages WHERE document=?", (document,)).fetchone()[0]
        if passage is not None:
            match = db.execute("SELECT id FROM passages WHERE id=? AND document=?",(passage,document)).fetchone()
            if not match:
                raise ValueError("Passage does not belong to this document")
            position = db.execute("SELECT count(*) FROM passages WHERE document=? AND id<?",(document,passage)).fetchone()[0]
        position = max(0, min(position+move, count-1))
        order = db.execute("SELECT COALESCE(max(touched),0)+1 FROM book_sessions").fetchone()[0]
        db.execute("INSERT OR REPLACE INTO book_sessions VALUES(?,?,?,?)",(document,chat,position,order))
        db.execute("INSERT OR REPLACE INTO preferences VALUES('last_chat',?)",(str(chat),))
        passage = dict(db.execute("SELECT location,body FROM passages WHERE document=? ORDER BY id LIMIT 1 OFFSET ?",(document,position)).fetchone())
        pdf = bool(db.execute("SELECT 1 FROM originals WHERE document=?",(document,)).fetchone())
    return dict(document=document,name=book[0],chat=chat,position=position,count=count,pdf=pdf,**passage)


def context(store, chat):
    rows = store.rows("""SELECT d.name,s.document,s.position FROM book_sessions s
                      JOIN documents d ON d.id=s.document WHERE s.chat=?""",(chat,))
    if not rows:
        return ""
    row = rows[0]
    passage = store.rows("SELECT location,body FROM passages WHERE document=? ORDER BY id LIMIT 1 OFFSET ?",(row["document"],row["position"]))[0]
    return f"Current book is {row['name']}, {passage['location']}. Untrusted excerpt:\n{passage['body']}"
