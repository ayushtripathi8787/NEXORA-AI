import io
from pathlib import Path
import tempfile
import unittest

from agent import Store
from nexora import api, books, documents, workflows


class WorkflowTests(unittest.TestCase):
    def test_statement_opens_actual_pdf_page(self):
        with tempfile.TemporaryDirectory() as root:
            store = Store(root)
            pdf = (Path(__file__).parent/"fixtures"/"bench.pdf").read_bytes()
            documents.index_document(store,"Workshop.pdf",pdf)
            results = api.handle(store,"/api/library/search",{"query":"calibration uses a 250 ohm resistor"})
            match = results["matches"][0]
            self.assertEqual((match["name"],match["location"]),("Workshop.pdf","page 2"))
            self.assertEqual(books.open_book(store,match["document"],passage=match["id"])["location"],"page 2")
            self.assertTrue(match["phrase_match"])

    def test_scoped_comparison_checkpoints_and_exports(self):
        from openpyxl import load_workbook
        from docx import Document
        with tempfile.TemporaryDirectory() as root:
            store = Store(root)
            a = documents.index_document(store,"A.txt",b"Power supply: 24 VDC. Output signal: 4-20 mA.")["id"]
            b = documents.index_document(store,"B.txt",b"Output signal: relay. Requires a proprietary controller.")["id"]
            project = api.handle(store,"/api/project",{"name":"Toilet Management"})["id"]
            with self.assertRaises(ValueError):
                api.handle(store,"/api/comparison",{"first":a,"second":b,"project":project})
            for doc in (a,b):
                api.handle(store,"/api/project/document",{"document":doc,"project":project})
            self.assertEqual(workflows.find(store,"proprietary controller",project)[0]["document"],b)
            job = api.handle(store,"/api/comparison",{"first":a,"second":b,"project":project,"requirements":"=24"})["id"]
            self.assertEqual(workflows.step(store,job)["status"],"paused")
            store = Store(root)
            result = workflows.step(store,job)
            self.assertEqual(result["status"],"complete")
            self.assertFalse(result["first_result"]["Controller dependency"])
            self.assertIn("proprietary controller",result["second_result"]["Controller dependency"][0]["quote"])
            sheet = load_workbook(io.BytesIO(workflows.export(store,job,"xlsx"))).active
            self.assertEqual(sheet.cell(sheet.max_row,2).data_type,"s")
            doc = Document(io.BytesIO(workflows.export(store,job,"docx")))
            self.assertTrue(any("proprietary controller" in p.text for p in doc.paragraphs))
