import base64
import io
import json
import tempfile
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from agent import Store, agent, execute
from nexora import api, automation, documents, integrations, research


class TeamModel:
    def models(self):
        return ["qwen3:4b"]

    def chat(self, model, messages, tools):
        last = messages[-1]["content"]
        if "Choose two" in last:
            return {"content":json.dumps({"steps":[{"role":"engineering","goal":"Calculate the voltage"},
                                                  {"role":"office","goal":"Draft the result"}]})}
        if "Review these" in last:
            assert "5.0" in last and "Draft:" in last
            return {"role":"assistant","content":"Verified against the calculator receipt: 5 V."}
        if "Draft the result" in last:
            assert "5 V" in last
            return {"role":"assistant","content":"Draft: output is 5 V"}
        if messages[-1]["role"] == "tool":
            return {"role":"assistant","content":"Calculated 5 V"}
        return {"role":"assistant","content":"","tool_calls":[{"function":{"name":"calculate","arguments":{"expression":"250 * 0.02"}}}]}


class StudioTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(tmp.name)
        self.due = datetime.now(timezone.utc) + timedelta(hours=2)

    def schedule(self, frequency="once", **extra):
        data = dict(title="Review today's tasks",due=self.due.isoformat(),frequency=frequency,**extra)
        approval = api.handle(self.store,"/api/schedule",data)
        self.assertFalse(self.store.rows("SELECT * FROM schedules"))
        self.store.decide(approval["approval_id"],True)

    def test_specialist_handoffs_review_and_history(self):
        chat = self.store.create_chat()
        out = agent(self.store,TeamModel(),chat,"Compute and draft","qwen3:4b","team")
        self.assertIn("Verified",out["answer"])
        self.assertEqual([r["tool"] for r in out["trace"]],["team_plan","calculate","specialist_report","specialist_report","team_review"])
        self.assertEqual(json.loads(self.store.history(chat)[-1]["trace"]),out["trace"])

    def test_one_shot_survives_restart_and_concurrent_ticks(self):
        self.schedule()
        restarted = Store(self.store.root)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda _: automation.tick(restarted,self.due), range(2)))
        self.assertEqual(len(restarted.tasks()),1)
        self.assertEqual(restarted.rows("SELECT status FROM schedules")[0]["status"],"finished")

    def test_recurrence_catchup_and_cancel(self):
        self.schedule("weekly")
        automation.tick(self.store,self.due+timedelta(days=16))
        row = self.store.rows("SELECT * FROM schedules")[0]
        self.assertEqual(row["due"],(self.due+timedelta(days=21)).isoformat(timespec="seconds"))
        api.handle(self.store,"/api/schedule/cancel",row)
        automation.tick(self.store,self.due+timedelta(days=22))
        self.assertEqual(len(self.store.tasks()),1)

    def test_scheduled_brief_failure_retry_and_chat(self):
        self.schedule(mode="brief",model="local")
        automation.tick(self.store,self.due)
        class Client:
            def models(self): return ["local"]
            def chat(self, model, messages, tools):
                assert tools == []
                return {"content":"Review the sensor specifications."}
        automation.run_brief(self.store,TeamModel())
        failed = self.store.rows("SELECT * FROM briefs")[0]
        self.assertEqual(failed["status"],"failed")
        api.handle(self.store,"/api/brief/retry",failed)
        automation.run_brief(self.store,Client())
        automation.run_brief(self.store,Client())
        self.assertEqual(len(self.store.chats()),1)
        self.assertEqual(self.store.history(self.store.chats()[0]["id"])[1]["content"],"Review the sensor specifications.")

    def test_index_search_and_rollback(self):
        with self.assertRaises(ValueError):
            documents.index_document(self.store,"empty.txt",b"   ")
        self.assertFalse(self.store.rows("SELECT * FROM documents"))
        documents.index_document(self.store,"notes.md",("a"*1700+" calibration voltage").encode())
        out = execute(self.store,"search_document",dict(name="notes.md",query="voltage"))
        self.assertEqual(len(out["passages"]),1)
        self.assertIn("calibration",out["passages"][0]["body"])
        with self.assertRaises(ValueError):
            documents.index_document(self.store,"notes.md",b"replacement")

    def test_docx_real_container(self):
        try: import defusedxml
        except ImportError: self.skipTest("Install defusedxml")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("word/document.xml",'<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>24 V supply</w:t></w:r></w:p></w:body></w:document>')
        documents.index_document(self.store,"sensor.docx",buf.getvalue())
        r = documents.search(self.store,"sensor.docx","supply")[0]
        self.assertEqual((r["location"],r["body"]),("paragraph 1","24 V supply"))

    def test_pdf_real_page(self):
        try: import pypdf
        except ImportError: self.skipTest("Install pypdf")
        from pathlib import Path
        documents.index_document(self.store,"bench.pdf",(Path(__file__).parent/"fixtures"/"bench.pdf").read_bytes())
        self.assertEqual(documents.search(self.store,"bench.pdf","calibration")[0]["location"],"page 2")

    def test_desktop_only_on_approval(self):
        with patch.object(integrations,"open_workspace") as launch:
            for approve in [False,True]:
                proposal = api.handle(self.store,"/api/desktop",{})
                launch.assert_not_called()
                self.store.decide(proposal["approval_id"],approve)
            launch.assert_called_once_with(self.store.workspace.resolve())
            with self.assertRaises(ValueError):
                self.store.decide(proposal["approval_id"],True)

    def test_repository_import_contract(self):
        with self.assertRaises(ValueError): integrations.repository("https://example.com")
        sample = {"full_name":"sample/demo","html_url":"https://github.com/sample/demo","language":"Python"}
        with patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(sample).encode())) as get:
            api.handle(self.store,"/api/github",{"repository":"sample/demo"})
        self.assertEqual(get.call_args.args[0].full_url,"https://api.github.com/repos/sample/demo")
        self.assertTrue(documents.search(self.store,"sample-demo-github.txt","Python"))

    def test_voice_pcm_contract(self):
        raw = b"\0\0"*16000
        with patch.object(integrations,"transcribe",return_value="test") as recognize:
            self.assertEqual(api.handle(self.store,"/api/voice",{"pcm":base64.b64encode(raw).decode()})["text"],"test")
            recognize.assert_called_once_with(raw)

    def test_research_fallback(self):
        payload = {"query":{"search":[{"pageid":123,"title":"FIFO","snippet":"<b>Queue</b>"}]}}
        with patch.dict("sys.modules",{"ddgs":None}), patch("urllib.request.urlopen",return_value=io.BytesIO(json.dumps(payload).encode())):
            result = execute(self.store,"web_search",{"query":"FIFO"},web=True)
        self.assertEqual(result["results"][0]["body"],"Queue")
        self.assertTrue(result["results"][0]["href"].endswith("123"))
