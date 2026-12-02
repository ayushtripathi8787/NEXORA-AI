import json, tempfile, threading, unittest, urllib.request, urllib.error
from agent import Store, calculate, execute, agent
from server import build_server

class FakeModel:
    def __init__(self): self.calls=0; self.seen=[]
    def models(self): return ['qwen3:4b']
    def chat(self,model,messages,tools):
        self.calls+=1; self.seen.append(list(messages))
        if self.calls==1:return {'role':'assistant','content':'','tool_calls':[{'function':{'name':'calculate','arguments':{'expression':'250*0.02'}}},{'function':{'name':'propose_task','arguments':{'title':'Test','details':'Check 5V'}}}]}
        return {'role':'assistant','content':'5 V; task awaiting approval.'}

class Tests(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.store=Store(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()
    def test_calculator(self):
        self.assertEqual(calculate('250*0.02'),5)
        for expr in ['__import__("os")','2**99999','1/0']:
            with self.assertRaises(Exception):calculate(expr)
    def test_memory_approval(self):
        p=execute(self.store,'propose_memory',{'key':'preference','value':'Concise'})
        self.assertFalse(self.store.memory()); self.store.decide(p['approval_id'],True)
        self.assertEqual(self.store.memory()[0]['value'],'Concise')
        self.assertEqual(Store(self.tmp.name).memory()[0]['value'],'Concise')
        with self.assertRaises(ValueError):self.store.decide(p['approval_id'],True)
    def test_file_and_rejection(self):
        with self.assertRaises(ValueError):execute(self.store,'propose_file',{'filename':'../escape','content':'x'})
        p=execute(self.store,'propose_file',{'filename':'note.txt','content':'hello'}); self.assertEqual(self.store.files(),[])
        self.store.decide(p['approval_id'],False); self.assertEqual(self.store.files(),[])
        p=execute(self.store,'propose_file',{'filename':'note.txt','content':'hello'}); self.store.decide(p['approval_id'],True)
        self.assertEqual(execute(self.store,'read_file',{'filename':'note.txt'})['text'],'hello')
        with self.assertRaises(ValueError):execute(self.store,'propose_file',{'filename':'note.txt','content':'replace'})
    def test_tools_and_history(self):
        c=self.store.create_chat(); f=FakeModel(); r=agent(self.store,f,c,'Calculate and propose task','qwen3:4b')
        self.assertEqual(f.calls,2); self.assertEqual(r['trace'][0]['result']['result'],5)
        self.assertEqual(f.seen[1][-1]['role'],'tool'); self.assertEqual(len(self.store.history(c)),2)
        self.assertFalse(self.store.tasks()); self.store.decide(r['trace'][1]['result']['approval_id'],True); self.assertEqual(self.store.tasks()[0]['title'],'Test')
        with self.assertRaises(ValueError):execute(self.store,'web_search',{'query':'test'},False)
    def test_http(self):
        s=build_server(self.store,FakeModel(),0); t=threading.Thread(target=s.serve_forever,daemon=True); t.start(); base=f'http://127.0.0.1:{s.server_port}'
        def get(path):
            with urllib.request.urlopen(base+path,timeout=5) as r:return json.load(r)
        def post(path,data,token=''):
            q=urllib.request.Request(base+path,data=json.dumps(data).encode(),headers={'Content-Type':'application/json','X-Nexora-Token':token})
            with urllib.request.urlopen(q,timeout=5) as r:return json.load(r)
        try:
            with urllib.request.urlopen(base) as r:self.assertIn(b'NEXORA',r.read())
            k=get('/api/bootstrap')['token']; self.assertTrue(get('/api/status')['online'])
            with self.assertRaises(urllib.error.HTTPError) as e:post('/api/chat/new',{})
            self.assertEqual(e.exception.code,403)
            c=post('/api/chat/new',{},k)['id']; r=post('/api/chat',{'chat':c,'text':'test','model':'qwen3:4b'},k)
            self.assertEqual(len(r['trace']),2); self.assertEqual(len(get('/api/history?id='+str(c))['messages']),2)
            post('/api/approval',{'id':r['trace'][1]['result']['approval_id'],'approve':True},k);self.assertEqual(len(get('/api/state')['tasks']),1)
        finally:s.shutdown();s.server_close();t.join()
if __name__=='__main__':unittest.main()
