"""A small allowlisted model shelf with background Ollama pull status."""
import json
import threading
import urllib.request

CATALOG = [
    {"name":"qwen3:0.6b","size":"~522 MB","use":"Lightweight general assistant"},
    {"name":"qwen3:1.7b","size":"~1.4 GB","use":"General assistant for modest laptops"},
    {"name":"qwen3:4b","size":"~2.5 GB","use":"Balanced general assistant"},
    {"name":"gemma3:1b","size":"~815 MB","use":"Lightweight multilingual assistant"},
    {"name":"llama3.2:1b","size":"~1.3 GB","use":"Lightweight general assistant"},
    {"name":"deepseek-r1:1.5b","size":"~1.1 GB","use":"Reasoning and step-by-step work"},
]


class Manager:
    def __init__(self, client):
        self.client=client
        self.lock=threading.Lock()
        self.job=None

    def status(self):
        with self.lock:
            return dict(self.job) if self.job else {"state":"idle"}

    def start(self, name):
        if name not in {item["name"] for item in CATALOG}:
            raise ValueError("Choose a model from the NEXORA model shelf")
        if name in self.client.models():
            raise ValueError("This model is already installed")
        with self.lock:
            if self.job and self.job["state"]=="downloading":
                raise ValueError("A model download is already running")
            self.job={"name":name,"state":"downloading","status":"Preparing download","completed":0,"total":0,"error":""}
        threading.Thread(target=self._pull,args=(name,),daemon=True).start()
        return self.status()

    def _pull(self,name):
        request=urllib.request.Request(self.client.base+"/api/pull",
                    data=json.dumps({"name":name,"stream":True}).encode(),
                    headers={"Content-Type":"application/json"})
        try:
            with self.client.opener.open(request,timeout=3600) as response:
                for raw in response:
                    if not raw.strip():
                        continue
                    item=json.loads(raw)
                    with self.lock:
                        if self.job and self.job["name"]==name:
                            self.job["status"]=item.get("status","Downloading")
                            self.job["completed"]=item.get("completed",self.job["completed"])
                            self.job["total"]=item.get("total",self.job["total"])
                            if item.get("error"):
                                raise RuntimeError(item["error"])
            with self.lock:
                self.job.update(state="complete",status="Installed")
        except Exception as exc:
            with self.lock:
                self.job.update(state="failed",status="Download failed",error=str(exc)[:400])


def view(client,manager):
    installed=set(client.models())
    return {"catalog":[{**item,"installed":item["name"] in installed} for item in CATALOG],
            "download":manager.status()}
