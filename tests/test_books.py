import tempfile
import unittest
from agent import Store
from nexora import books, documents


class BooksTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store = Store(tmp.name)
        self.doc = documents.index_document(self.store,"Digital Electronics.txt",b"x"*1600+b"Last passage.")["id"]

    def test_hindi_titles_keep_vowel_signs(self):
        for name in ["दीन.md","दिन.md"]:
            documents.index_document(self.store,name,b"test")
        self.assertEqual([book["name"] for book in books.matches(self.store,"दिन खोलो")],["दिन.md"])

    def test_spoken_titles_and_ambiguity(self):
        documents.index_document(self.store,"Digital Circuits.md",b"Circuits")
        self.assertEqual(len(books.matches(self.store,"open digital")),2)
        self.assertEqual(books.matches(self.store,"can you open digital electronics please")[0]["id"],self.doc)

    def test_resume_passage_and_chat_after_restart(self):
        initial = books.open_book(self.store,self.doc)
        self.store.message(initial["chat"],"user","What did we cover?")
        last = books.open_book(self.store,self.doc,1)
        reopened = Store(self.store.root)
        self.assertEqual(books.open_book(reopened),last)
        self.assertIn("Last passage.",books.context(reopened,last["chat"]))
        self.assertEqual(reopened.history(last["chat"])[0]["content"],"What did we cover?")
        self.assertEqual(books.open_book(reopened,self.doc,1)["position"],1)
