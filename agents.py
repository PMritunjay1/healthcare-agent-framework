"""Small task handlers for the synthetic demo. Model output never selects a write."""

import re
from datetime import date
from pathlib import Path

from qa_system import QASystem


def clean_name(value):
    name = " ".join(value.split())
    if (
        not 2 <= len(name) <= 64
        or not name[0].isalpha()
        or not all(ch.isalpha() or ch in " .'-" for ch in name)
    ):
        raise ValueError("Use a complete fictional name, for example Sarah Tancredi.")
    return name


def parse_day(text):
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return date.fromisoformat(text)
    except ValueError:
        pass
    raise ValueError("Enter a valid date in YYYY-MM-DD format.")


def validate_facility(text):
    if not re.fullmatch(r"[\w .&'-]{2,80}", text) or not any(
        ch.isalpha() for ch in text
    ):
        raise ValueError("Enter a fictional hospital or clinic name.")
    return text


class DataAgent:
    def __init__(self, db):
        self.db = db

    def summary(self, name):
        notes = self.db.notes(clean_name(name))
        if not notes:
            return "No matching notes. Use the full demo name."
        return f"Notes for {name}\n" + "\n".join(
            f"{day} · {text}" for day, text in notes
        )

    def enter(self, payload):
        fields = [part.strip() for part in payload.split(",", 2)]
        if len(fields) != 3 or not fields[-1]:
            return "Use enter note: Name, YYYY-MM-DD, note text"
        name, dob, body = fields
        if parse_day(dob) > date.today():
            return "The birth date cannot be in the future."
        return self.db.add(clean_name(name), dob, body)


class SchedulingAgent:
    def __init__(self, db):
        self.db = db

    def appointments(self, name):
        rows = self.db.appointments(clean_name(name))
        return (
            "\n".join(f"{day} at {place}" for day, place in rows)
            or "No demo appointments found."
        )

    def process_booking_request(self, state, reply=None):
        fields = state["booking"]
        if reply is not None:
            if "name" not in fields:
                fields["name"] = clean_name(reply)
            elif "day" not in fields:
                if parse_day(reply) < date.today():
                    raise ValueError(
                        "Choose today or a future date in YYYY-MM-DD format."
                    )
                fields["day"] = reply
            else:
                fields["facility"] = validate_facility(reply)
        for field, prompt in (
            ("name", "What is the demo patient's full name?"),
            ("day", "Which date? Use YYYY-MM-DD."),
            ("facility", "Which hospital or clinic?"),
        ):
            if field not in fields:
                return prompt + " Type cancel to stop."
        result = self.db.book(**fields)
        del state["booking"]
        return result


class ClinicalQAAgent:
    def __init__(self):
        self.qa = QASystem()

    def answer(self, question):
        return self.qa.answer_question(question)


class WebAgent:
    """Local-only automation of a fictional HTML form. No database writes."""

    def login_and_enter_note(self, patient_name, dob, note):
        from selenium import webdriver
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait

        path = Path(__file__).parent / "templates/mock_emr.html"
        with webdriver.Chrome() as driver:
            driver.get(path.resolve().as_uri())
            driver.find_element(By.ID, "username").send_keys("doctor")
            driver.find_element(By.ID, "password").send_keys("password")
            driver.find_element(By.TAG_NAME, "button").click()
            for key, value in (
                ("patient-name", patient_name),
                ("dob", dob),
                ("note", note),
            ):
                driver.find_element(By.ID, key).send_keys(value)
            driver.find_element(By.CSS_SELECTOR, "#data-entry button").click()
            return WebDriverWait(driver, 5).until(
                lambda page: page.find_element(By.ID, "submission-status").text
            )
