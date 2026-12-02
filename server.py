"""Local HTTP server. No paid APIs, no external listener."""
import argparse, json, mimetypes, os, secrets, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from agent import Store, Ollama, agent, ROLES
from nexora import api, automation, personalization, workflows, models
from nexora.mobile import MobileAccess

BASE=Path(__file__).resolve().parent

def build_server(store,client,port=8765,mobile=None,running=None):
    token=secrets.token_urlsafe(32); running=running or threading.Lock(); model_manager=models.Manager(client)
    class Handler(BaseHTTPRequestHandler):
        def send(self,code,data,ctype='application/json'):
            if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False).encode()
            self.send_response(code); self.send_header('Content-Type',ctype); self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('X-Frame-Options','DENY')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers(); self.wfile.write(data)
        def valid(self,write=False):
            allowed={f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
            host=self.headers.get('Host')
            origin=self.headers.get('Origin')
            if mobile:
                if host!=mobile.host: return False
                if origin and origin!='https://'+mobile.host: return False
                if not mobile.auth(self.headers.get('Authorization','')): return False
            else:
                if any(self.headers.get(h) for h in ("X-Forwarded-Host","X-Forwarded-Proto","Tailscale-User-Login")):
                    return False
                if host not in allowed: return False
                if origin and origin!='http://'+host: return False
            if self.headers.get('Sec-Fetch-Site')=='cross-site': return False
            return not write or secrets.compare_digest(self.headers.get('X-Nexora-Token',''),token)
        def do_GET(self):
            if not self.valid():
                if mobile and self.headers.get('Host')==mobile.host and not mobile.auth(self.headers.get('Authorization','')):
                    self.send_response(401)
                    self.send_header('WWW-Authenticate','Basic realm="NEXORA phone access", charset="UTF-8"')
                    self.send_header('Cache-Control','no-store')
                    self.send_header('Content-Length','0')
                    self.end_headers()
                    return
                return self.send(403,{'error':'Local access only'})
            u=urlsplit(self.path); p=u.path; q=parse_qs(u.query)
            try:
                if p=='/api/comparison':
                    return self.send(200,workflows.comparison(store,int(q['id'][0])))
                if p=='/api/comparison/export':
                    kind=q['format'][0]
                    try:
                        data=workflows.export(store,int(q['id'][0]),kind)
                    except ImportError:
                        raise ValueError("Run Launch_NEXORA.bat to install Word and Excel export support.")
                    return self.send(200,data,'application/octet-stream')
                if p=='/api/book/pdf':
                    rows=store.rows('SELECT pdf FROM originals WHERE document=?',(int(q['id'][0]),))
                    if not rows: return self.send(404,{'error':'Original PDF unavailable'})
                    return self.send(200,rows[0]['pdf'],'application/pdf')
                if p=='/api/bootstrap': return self.send(200,{'token':token,'last_chat':next((int(r['value']) for r in store.rows("SELECT value FROM preferences WHERE key='last_chat'")),None),'books':store.rows('SELECT document,chat FROM book_sessions'),'wakeAvailable': mobile is None,'roles':list(ROLES),'chats':store.chats()})
                if p=='/api/models':
                    return self.send(200,models.view(client,model_manager))
                if p=='/api/status':
                    try: return self.send(200,{'online':True,'models':client.models()})
                    except Exception as e: return self.send(200,{'online':False,'models':[],'error':str(e)})
                if p=='/api/state': return self.send(200,{'workflows':workflows.overview(store),'learning':personalization.profile(store),'chats':store.chats(),'memory':store.memory(),'tasks':store.tasks(),'approvals':store.approvals(),'files':store.files(),'documents':store.rows('SELECT d.id,d.name,s.chat FROM documents d LEFT JOIN book_sessions s ON s.document=d.id ORDER BY d.id DESC'),'briefs':store.rows('SELECT * FROM briefs ORDER BY id DESC LIMIT 60'),'schedules':store.rows('SELECT * FROM schedules ORDER BY id DESC')})
                if p=='/api/history': return self.send(200,{'messages':store.history(int(q['id'][0]))})
                if p=='/api/file':
                    f=store.path(q['name'][0])
                    with f.open('rb') as file: data=file.read(60001)
                    return self.send(200,{'name':f.name,'content':data[:60000].decode('utf-8',errors='replace'),'truncated':len(data)>60000})
                files={'/':'index.html','/style.css':'style.css','/app.js':'app.js','/studio.js':'studio.js','/capture.js':'capture.js','/reader.js':'reader.js','/workflows.js':'workflows.js','/wake.js':'wake.js','/manifest.webmanifest':'manifest.webmanifest','/nexora-mascot.webp':'nexora-mascot.webp',**{f'/nexora-{size}.png':f'nexora-{size}.png' for size in (32,180,192,512)}}
                if p in files:
                    f=BASE/'web'/files[p]
                    kind = mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
                    if f.suffix=='.webmanifest': kind='application/manifest+json'
                    return self.send(200,f.read_bytes(),kind)
                return self.send(404,{'error':'Not found'})
            except Exception as e: return self.send(400,{'error':str(e)[:500]})
        def do_POST(self):
            if not self.valid(True): return self.send(403,{'error':'Invalid local request. Reload the page.'})
            try:
                if not self.headers.get('Content-Type','').startswith('application/json'): raise ValueError('JSON required')
                n=int(self.headers.get('Content-Length','0'))
                path=urlsplit(self.path).path
                limit = {'/api/document':56_000_000,'/api/voice':2_600_000,'/api/wake':175_000}.get(path, 800_000)
                if not 0<n<=limit: raise ValueError('Invalid request size')
                d=json.loads(self.rfile.read(n)); p=urlsplit(self.path).path
                if p=='/api/models/download':
                    return self.send(202,model_manager.start(d.get('name','')))
                if p=='/api/wake' and mobile:
                    return self.send(403,{'error':'Wake phrase is available on the laptop dashboard.'})
                extra = api.handle(store,p,d)
                if extra is not None: return self.send(200,extra)
                if p=='/api/chat/new': return self.send(200,{'id':store.create_chat()})
                if p=='/api/chat':
                    text=d.get('text',''); model=d.get('model','')
                    if not isinstance(text,str) or not text.strip() or len(text)>16000: raise ValueError('Enter 1–16000 characters')
                    if not isinstance(model,str) or len(model)>150: raise ValueError('Invalid model')
                    if not running.acquire(False): return self.send(409,{'error':'An agent run is already active'})
                    try: out=agent(store,client,int(d['chat']),text,model,d.get('role','auto'),d.get('web') is True)
                    finally: running.release()
                    return self.send(200,out)
                if p=='/api/approval':
                    if type(d.get('approve')) is not bool: raise ValueError('Approval decision required')
                    return self.send(200,store.decide(int(d['id']),d['approve']))
                if p=='/api/task':
                    if type(d.get('done')) is not bool: raise ValueError('Task state required')
                    store.run('UPDATE tasks SET done=? WHERE id=?',(int(d['done']),int(d['id']))); return self.send(200,{'ok':True})
                if p=='/api/memory/delete':
                    store.run('DELETE FROM memory WHERE id=?',(int(d['id']),)); return self.send(200,{'ok':True})
                if p=='/api/file/import':
                    f=store.path(d['name']); content=d['content']
                    if not isinstance(content,str) or len(content)>120000: raise ValueError('Text file too large')
                    with f.open('x',encoding='utf-8') as out: out.write(content)
                    return self.send(200,{'ok':True})
                return self.send(404,{'error':'Unknown endpoint'})
            except Exception as e: return self.send(400,{'error':str(e)[:500]})
    class LocalServer(ThreadingHTTPServer):
        def service_actions(self):
            super().service_actions()
            if mobile: return
            import time
            if time.monotonic() >= getattr(self, "next_tick", 0):
                self.next_tick = time.monotonic() + 5
                try:
                    automation.tick(store)
                    if store.rows("SELECT id FROM briefs WHERE status='queued' LIMIT 1") and running.acquire(False):
                        def generate():
                            try:
                                automation.run_brief(store, client)
                            finally:
                                running.release()
                        threading.Thread(target=generate, daemon=True).start()
                except Exception as exc:
                    print("Schedule check failed:", exc, flush=True)
    instance = LocalServer(('127.0.0.1',port),Handler)
    if not mobile: store.run("UPDATE briefs SET status='failed',detail='Interrupted. Retry to generate the brief.' WHERE status='running'")
    return instance

def main():
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=8765); p.add_argument('--no-browser',action='store_true'); p.add_argument('--data',default=str(BASE/'data')); p.add_argument('--mobile-host'); p.add_argument('--mobile-port',type=int,default=8766); a=p.parse_args()
    mobile=MobileAccess(a.mobile_host) if a.mobile_host else None
    store, client, running = Store(a.data), Ollama(), threading.Lock()
    phone = None
    server=build_server(store,client,a.port,running=running)
    try:
        if mobile:
            phone=build_server(store,client,a.mobile_port,mobile=mobile,running=running)
            threading.Thread(target=phone.serve_forever,daemon=True).start()
            print(f"Phone URL: https://{mobile.host}\nUsername: nexora\nPhone password: {mobile.password}",flush=True)
            print(f"Tailscale Serve target: 127.0.0.1:{phone.server_port}",flush=True)
        url=f'http://127.0.0.1:{server.server_port}'
        print(f'NEXORA is running at {url}\nCtrl+C to stop.',flush=True)
        if not a.no_browser: webbrowser.open(url)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if phone:
            phone.shutdown()
            phone.server_close()
        server.server_close()
if __name__=='__main__': main()
