"""Dashboard commands, usable with Ollama offline."""
import base64
import json
from . import automation, books, documents, integrations, personalization, wake, workflows


def handle(store, path, data):
    from agent import bounded, execute
    if path == "/api/library/search":
        return {"matches": workflows.find(store,bounded(data,"query",16000),data.get("project"))}
    if path == "/api/project":
        if data.get("id"):
            store.run("UPDATE projects SET notes=? WHERE id=?",(bounded(data,"notes",12000,True),int(data["id"])))
            return {"ok":True}
        return {"id":store.run("INSERT INTO projects(name) VALUES(?)",(bounded(data,"name",120).strip(),))}
    if path == "/api/project/document":
        store.run("""INSERT OR IGNORE INTO project_documents
                   SELECT p.id,d.id FROM projects p CROSS JOIN documents d WHERE p.id=? AND d.id=?""",
                  (int(data["project"]),int(data["document"])))
        return {"ok":True}
    if path == "/api/comparison":
        first,second = int(data["first"]),int(data["second"])
        if first==second or len(store.rows("SELECT id FROM documents WHERE id IN (?,?)",(first,second)))!=2:
            raise ValueError("Choose two different indexed datasheets")
        project = data.get("project")
        if project is not None and len(store.rows("SELECT document FROM project_documents WHERE project=? AND document IN (?,?)",(project,first,second)))!=2:
            raise ValueError("Add both documents to the project first")
        return {"id":store.run("INSERT INTO comparisons(project,first,second,requirements) VALUES(?,?,?,?)",
                               (project,first,second,bounded(data,"requirements",6000,True)))}
    if path == "/api/comparison/step":
        return workflows.step(store,int(data["id"]))
    if path == "/api/learning":
        return personalization.change(store,data.get("action"),data.get("key"))
    if path == "/api/book/match":
        return {"matches":books.matches(store,data["text"][:16000])}
    if path == "/api/book/open":
        return books.open_book(store,data.get("document"),int(data.get("move",0)),data.get("passage"))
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
    if path == "/api/wake":
        raw = base64.b64decode(data["pcm"], validate=True)
        if not 32000 <= len(raw) <= 128000:
            raise ValueError("Wake audio must be one to four seconds")
        text = integrations.transcribe(raw, [*wake.PHRASES[1:],"[unk]"])
        return {"detected":wake.matches(text), "heard":text}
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
