"""Dashboard commands, usable with Ollama offline."""
import base64
import json
from . import automation, books, documents, integrations, personalization


def handle(store, path, data):
    from agent import execute
    if path == "/api/learning":
        return personalization.change(store,data.get("action"),data.get("key"))
    if path == "/api/book/match":
        return {"matches":books.matches(store,data["text"][:16000])}
    if path == "/api/book/open":
        return books.open_book(store,data.get("document"),int(data.get("move",0)))
    if path == "/api/session":
        chat = int(data["chat"])
        if not store.rows("SELECT id FROM chats WHERE id=?", (chat,)):
            raise ValueError("Unknown chat")
        store.run("INSERT OR REPLACE INTO preferences VALUES('last_chat',?)",(str(chat),))
        return {"ok":True}
    if path == "/api/document":
        return documents.index_document(store, data["name"], base64.b64decode(data["base64"], validate=True))
    if path == "/api/passages":
        return execute(store, "search_document", data)
    if path == "/api/brief/retry":
        with store.connect() as db:
            if not db.execute("UPDATE briefs SET status='queued',detail='' WHERE id=? AND status='failed'",(int(data["id"]),)).rowcount:
                raise ValueError("Only failed briefs can be retried")
        return {"ok":True}
    if path == "/api/schedule" and data.get("mode") == "brief":
        from agent import bounded
        payload = automation.schedule_payload(bounded(data,"title",200), bounded(data,"due",50), bounded(data,"frequency",10))
        return store.propose("schedule",dict(payload, mode="brief",model=bounded(data,"model",150)))
    if path == "/api/schedule":
        return execute(store, "propose_schedule", data)
    if path == "/api/schedule/cancel":
        with store.connect() as db:
            if not db.execute("UPDATE schedules SET status='cancelled' WHERE id=? AND status='active'", (int(data["id"]),)).rowcount:
                raise ValueError("Schedule is no longer active")
        return {"ok":True}
    if path == "/api/calculator":
        return execute(store, "propose_calculator", {})
    if path == "/api/desktop":
        return execute(store, "propose_open_workspace", {})
    if path == "/api/github":
        result = integrations.repository(data["repository"])
        name = result["full_name"].replace("/", "-")[:95] + "-github.txt"
        return documents.index_document(store, name, json.dumps(result, indent=2).encode())
    if path == "/api/voice":
        raw = base64.b64decode(data["pcm"], validate=True)
        # Preserve the original recognizer for older clients without this field.
        engine = data.get("engine", "english")
        if engine in ("auto", "hi"):
            return {"text": integrations.transcribe_multilingual(raw, "hi" if engine == "hi" else None)}
        if engine == "english":
            return {"text": integrations.transcribe(raw)}
        raise ValueError("Unknown speech recognition mode")
    return None
