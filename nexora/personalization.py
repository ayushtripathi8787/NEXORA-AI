"""Local, bounded behavior signals. No prompts or document contents in this profile."""
import re
from collections import Counter

SCHEMA = """
CREATE TABLE IF NOT EXISTS learning_events(id INTEGER PRIMARY KEY, topic TEXT, style TEXT);
CREATE TABLE IF NOT EXISTS hidden_suggestions(key TEXT PRIMARY KEY);
"""
# Each recommendation opens an editable draft. Sending it is a separate user action.
ACTIVITIES = {
    "engineering": ("Review a technical specification", "Review my next specification. Ask for the requirements, then identify the checks I should run."),
    "coding": ("Practice a coding task", "Help me choose a small coding exercise and a test for it."),
    "research": ("Compare research findings", "Help me compare sources for my current research question."),
    "office": ("Draft a work update", "Help me turn my recent work into a concise update. Ask me what I completed."),
    "tasks": ("Plan my next task", "Help me pick the next action from my current tasks."),
    "reading": ("Review what I read", "Quiz me on the passage I last studied. Ask one question at a time."),
}
TOPICS = {
    "engineering": r"\b(sensor|sensors|datasheet|voltage|circuit|modbus|rtl|vlsi)\b|सेंसर|सर्किट",
    "coding": r"\b(python|javascript|debug|function|compiler)\b|कोडिंग",
}
STYLES = {
    "steps": (r"step[ -]by[ -]step|स्टेप बाय स्टेप|चरण दर चरण", "step-by-step instructions"),
    "table": (r"\b(in a table|as a table|table format|table mein|table me)\b|टेबल में|तालिका में", "a comparison table when appropriate"),
    "brief": (r"\b(keep it short|brief answer|short answer|short mein|short me)\b|संक्षेप में", "a concise answer"),
}


def enabled(db):
    row = db.execute("SELECT value FROM preferences WHERE key='learning'").fetchone()
    return bool(row and row[0] == "on")


def observe(store, role, prompt, reading=False):
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if not enabled(db):
            return
        topic = "reading" if reading else role if role in ACTIVITIES else next(
            (key for key, pattern in TOPICS.items() if re.search(pattern,prompt,re.I)), "")
        # Ignore mixed/negative format instructions rather than treating them as approval.
        negative = re.search(r"\b(no|not|never|avoid|don't|without|mat|nahi|nahin)\b|नहीं|मत ",prompt,re.I)
        styles = [k for k,(pattern,_) in STYLES.items() if re.search(pattern,prompt,re.I)]
        style = styles[0] if len(styles)==1 and not negative else ""
        db.execute("INSERT INTO learning_events(topic,style) VALUES(?,?)",(topic,style))
        db.execute("DELETE FROM learning_events WHERE id NOT IN (SELECT id FROM learning_events ORDER BY id DESC LIMIT 30)")


def profile(store):
    with store.connect() as db:
        if not enabled(db):
            return {"enabled":False,"suggestions":[],"style":None}
        hidden = {row[0] for row in db.execute("SELECT key FROM hidden_suggestions")}
        rows = db.execute("SELECT topic,style FROM learning_events ORDER BY id DESC").fetchall()
    suggestions = []
    for topic,count in Counter(r["topic"] for r in rows if r["topic"]).most_common():
        if count >= 2 and topic not in hidden:
            title,prompt = ACTIVITIES[topic]
            suggestions.append(dict(key=topic,title=title,prompt=prompt,count=count))
    style = next((dict(key=k,label=STYLES[k][1],count=n) for k,n in
                  Counter(r["style"] for r in rows if r["style"]).most_common()
                  if n>=2 and k not in hidden),None)
    return {"enabled":True,"suggestions":suggestions[:3],"style":style}


def change(store, action, key=None):
    with store.connect() as db:
        db.execute("BEGIN IMMEDIATE")
        if action in ("enable","pause"):
            db.execute("INSERT OR REPLACE INTO preferences VALUES('learning',?)",("on" if action=="enable" else "off",))
        elif action == "dismiss" and key in {*ACTIVITIES,*STYLES}:
            db.execute("INSERT OR IGNORE INTO hidden_suggestions VALUES(?)",(key,))
        elif action == "reset":
            db.execute("DELETE FROM learning_events")
            db.execute("DELETE FROM hidden_suggestions")
        else:
            raise ValueError("Unknown learning preference")
    return {"ok":True}
