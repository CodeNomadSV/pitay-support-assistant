import json
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from support.api import create_app
from support.retrieval import terms
from support.settings import Settings
from support.tickets import TicketStore

QUESTION = "زمان ارسال سفارش چقدر است؟"
ENDPOINT = "/api/v1/questions"
QUOTE = "این زمان مربوط به تحویل بسته به شرکت حمل است."


class SupportTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.db = Path(directory.name) / "tickets.sqlite3"

    def client(self, handler=None):
        settings = Settings(
            ticket_db=self.db,
            llm_model="test-model" if handler else "",
            llm_api_key="test-secret" if handler else "",
        )
        transport = httpx.MockTransport(handler) if handler else None
        return TestClient(create_app(settings, transport=transport))

    def ask(self, client, question=QUESTION, **fields):
        return client.post(ENDPOINT, json={"question": question, **fields})

    def test_normalizes_persian_arabic_letters_and_numerals(self):
        self.assertEqual(terms("بسته‌بندي ۵۰۰ گرم"), ["بسته", "بندی", "500", "گرم"])

    def test_homepage_and_grounded_offline_answer(self):
        with self.client() as client:
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.get("/app.js").status_code, 200)
            self.assertEqual(client.get("/health").json()["mode"], "offline")
            response = self.ask(client)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["status"], "answered")
            self.assertEqual(response.json()["source"]["ref"], "shipping#1")
            self.assertIn("۱ تا ۲ روز کاری", response.json()["answer"])
            self.assertEqual(TicketStore(self.db).latest(), [])

    def test_unknown_question_is_recorded_once_across_restarts(self):
        request_id = str(uuid4())
        question = "آیا کارت هدیه بین‌المللی دارید؟"
        with self.client() as client:
            first = self.ask(client, question, request_id=request_id)
        with self.client() as client:
            second = self.ask(client, question, request_id=request_id)
            conflict = self.ask(client, "متن متفاوت", request_id=request_id)
        self.assertEqual(first.json(), second.json())
        self.assertEqual(first.json()["reason"], "no_evidence")
        self.assertEqual(first.json()["ticket_id"], request_id)
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(len(TicketStore(self.db).latest()), 1)

    def test_invalid_input_returns_422(self):
        with self.client() as client:
            for question in ("  ", "x" * 1201):
                with self.subTest(length=len(question)):
                    self.assertEqual(self.ask(client, question).status_code, 422)

    def test_model_can_select_a_verbatim_excerpt(self):
        def handler(request):
            self.assertEqual(request.url.path, "/v1/chat/completions")
            self.assertEqual(request.headers["Authorization"], "Bearer test-secret")
            prompt = json.loads(request.content)["messages"][1]["content"]
            self.assertIn(QUESTION, prompt)
            return self.model_reply("shipping#1", QUOTE)

        with self.client(handler) as client:
            response = self.ask(client)
            self.assertEqual(response.json()["answer"], QUOTE)

    def test_invalid_model_evidence_routes_to_a_human(self):
        cases = [
            ("shipping#1", "ارسال حتماً رایگان و فوری است."),
            ("unknown#2", QUOTE),
        ]
        for ref, quote in cases:
            with self.subTest(ref=ref), self.client(lambda _: self.model_reply(ref, quote)) as client:
                self.assertEqual(self.ask(client).json()["reason"], "model_unavailable")

    def test_model_abstention_routes_to_a_human(self):
        with self.client(lambda _: self.model_reply(None, None)) as client:
            self.assertEqual(self.ask(client).json()["reason"], "no_evidence")

    def test_provider_error_routes_to_a_human(self):
        with self.client(lambda _: httpx.Response(503)) as client:
            self.assertEqual(self.ask(client).json()["reason"], "model_unavailable")

    @staticmethod
    def model_reply(ref, quote):
        content = json.dumps({"ref": ref, "quote": quote})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})
