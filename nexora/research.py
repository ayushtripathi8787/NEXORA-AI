"""Public snippet retrieval. Queries are sent only on explicit opt-in."""
import html
import json
import re
import urllib.parse
import urllib.request


def search(query):
    try:
        from ddgs import DDGS
        rows = DDGS(timeout=15).text(query, max_results=5)
        if rows:
            return {"provider":"DDGS","results":[{k:str(r.get(k,""))[:1000] for k in ("title","href","body")} for r in rows]}
    except Exception:
        pass
    params = urllib.parse.urlencode({"action":"query","list":"search","srsearch":query,"srlimit":5,"format":"json"})
    request = urllib.request.Request("https://en.wikipedia.org/w/api.php?"+params, headers={"User-Agent":"NexoraPersonalAssistant/1.1"})
    with urllib.request.urlopen(request, timeout=15) as response:
        rows = json.load(response)["query"]["search"]
    return {"provider":"English Wikipedia","results":[{"title":r["title"],"href":"https://en.wikipedia.org/?curid="+str(r["pageid"]),
             "body":html.unescape(re.sub(r"<[^>]+>", "", r["snippet"]))} for r in rows]}
