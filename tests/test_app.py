import os
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from orchestrator import Orchestrator
from qa_system import explanation


@patch.dict(os.environ, {"HEALTHCARE_MEDQA": "0", "HEALTHCARE_GENERATE": "0"})
class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.agent = Orchestrator()
        self.ask = self.agent.run
        self.addCleanup(self.agent.db.conn.close)
        self.day = (date.today() + timedelta(days=1)).isoformat()
        explanation.cache_clear()

    def test_source_and_unknown(self):
        self.assertIn(
            "who.int/news-room/fact-sheets/detail/hypertension",
            self.ask("High blood pressure?"),
        )
        self.assertIn("single study topic", self.ask("unknown condition"))
        self.assertIn("single study topic", self.ask("flu and asthma"))
        self.assertIn("qualified clinician", self.ask("What medication for asthma?"))

    def test_generation_only_uses_curated_content(self):
        with patch.dict(
            os.environ, {"HEALTHCARE_GENERATE": "1", "OPENAI_API_KEY": "fake"}
        ):
            with patch(
                "qa_system.generate", return_value="A study explanation."
            ) as model:
                self.assertIn("AI explanation", self.ask("Asthma symptoms? SECRET123"))
                self.assertNotIn("SECRET123", str(model.call_args))
                self.assertIn(
                    "Saved", self.ask("enter note: Test Person, 2001-01-01, asthma")
                )
                model.assert_called_once()
            with patch("qa_system.generate", side_effect=TimeoutError("SECRET123")):
                reply = self.ask("What is diabetes?")
                self.assertIn("Source summary", reply)
                self.assertNotIn("SECRET123", reply)

    def test_booking_retries(self):
        self.assertIn("full name", self.ask("Schedule an appointment"))
        self.assertIn("Which date", self.ask("Alex Ray"))
        self.assertIn("valid date", self.ask("2027-02-30"))
        self.assertIn("future", self.ask("2021-04-20"))
        self.assertIn("hospital", self.ask(self.day))
        self.assertIn("Confirmed", self.ask("City Clinic"))
        self.assertFalse(self.agent.state)
        self.assertEqual(
            self.ask("get appointments for Alex Ray"), self.day + " at City Clinic"
        )
        self.assertIn(
            "already exists",
            self.ask(f"book appointment for alex ray on {self.day} at City Clinic"),
        )

    def test_prefilled_booking_and_cancel(self):
        self.ask(f"schedule an appointment on {self.day} at Test Hospital")
        self.assertIn("Test Hospital", self.ask("Asha Roy"))
        self.ask("book an appointment")
        self.ask("cancel")
        self.assertFalse(self.agent.state)
        self.assertIn("Source summary", self.ask("What is dengue?"))

    def test_note_changes_and_isolation(self):
        other = Orchestrator()
        self.addCleanup(other.db.conn.close)
        self.assertIn(
            "Saved", self.ask("enter note: Alex Ray, 2000-04-01, first, visit")
        )
        self.assertIn("first, visit", self.ask("summary for Alex Ray"))
        self.assertIn("No matching", other.run("summary for Alex Ray"))
        self.assertIn(
            "different birth date", self.ask("enter note: Alex Ray, 2000-04-02, copy")
        )
        self.ask("enter note: Alex Ray, 2000-04-01, second visit")
        self.ask("update note for Alex Ray: completed")
        self.assertIn("completed", self.ask("summary for alex ray"))
        self.assertIn("first, visit", self.ask("summary for alex ray"))
        self.assertIn("No matching", self.ask("delete notes for Alex"))
        self.assertIn("complete fictional", self.ask("delete notes for %"))
        self.assertIn("confirm delete", self.ask("delete notes for Alex Ray"))
        self.ask("cancel")
        self.assertIn("completed", self.ask("summary for Alex Ray"))
        self.ask("delete notes for Alex Ray")
        self.assertIn("Deleted 2", self.ask("confirm delete"))
        self.assertIn("No matching", self.ask("summary for Alex Ray"))

    def test_pasted_lookups(self):
        self.ask(f"book appointment for Michael Chen on {self.day} at City Clinic")
        result = self.ask(
            "summary for Sarah Tancredi\r\n \r\n get appointments for Michael Chen"
        )
        self.assertIn("Routine follow-up requested", result)
        self.assertIn(self.day + " at City Clinic", result)
        self.assertLess(result.index("Sarah Tancredi"), result.index("Michael Chen"))

    def test_pasted_writes_and_pending_tasks(self):
        result = self.ask(
            "update note for Sarah Tancredi: changed\ndelete notes for Sarah Tancredi"
        )
        self.assertIn("No changes made", result)
        self.assertFalse(self.agent.state)
        self.ask("delete notes for Sarah Tancredi")
        self.assertIn(
            "one reply", self.ask("confirm delete\nsummary for Sarah Tancredi")
        )
        self.ask("cancel")
        self.assertIn(
            "Routine follow-up requested", self.ask("summary for Sarah Tancredi")
        )
        self.ask("schedule an appointment")
        self.ask("summary for Sarah Tancredi\nget appointments for Michael Chen")
        self.assertEqual(self.agent.state["booking"], {})

    def test_streamlit_reruns(self):
        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20
        ).run()
        self.assertFalse(app.exception)
        self.assertTrue(all("\n" not in example.value for example in app.sidebar.code))
        app.chat_input[0].set_value(
            "summary for Sarah Tancredi\nget appointments for Michael Chen"
        ).run()
        self.assertIn("Routine follow-up requested", app.text[-1].value)
        self.assertIn("No demo appointments found", app.text[-1].value)
        app.chat_input[0].set_value("schedule an appointment").run()
        for value in ("Asha Roy", self.day, "City Hospital"):
            app.chat_input[0].set_value(value).run()
        self.assertFalse(app.exception)
        self.assertIn("Confirmed demo appointment", app.text[-1].value)
        app.sidebar.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.session_state["history"])
