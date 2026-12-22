"""Route explicit demo commands and keep state independent of response wording."""

import re
import sqlite3
from datetime import date

from agents import (
    ClinicalQAAgent,
    DataAgent,
    SchedulingAgent,
    clean_name,
    parse_day,
    validate_facility,
)
from database import Workspace

BOOKING = re.compile(
    r"(?:please )?(?:schedule|book)(?: an?)? appointment"
    r"(?: for (?P<name>.+?))?(?: on (?P<day>\S+))?(?: at (?P<facility>.+))?",
    re.IGNORECASE,
)


class Orchestrator:
    def __init__(self, db=None):
        self.db = db or Workspace()
        self.data = DataAgent(self.db)
        self.scheduler = SchedulingAgent(self.db)
        self.qa = ClinicalQAAgent()
        self.state = {}

    def run(self, user_query):
        text = user_query.strip()
        if not text or len(text) > 1000:
            return "Enter a command of 1 to 1,000 characters."
        try:
            return self._route(text)
        except ValueError as error:
            return str(error)
        except sqlite3.Error:
            return (
                "The demo database is unavailable. Check your records before retrying."
            )

    def _route(self, text):
        if text.casefold() == "cancel":
            self.state.clear()
            return "Cancelled. No pending changes."
        if "deletion" in self.state:
            name = self.state.pop("deletion")
            if text.casefold() == "confirm delete":
                return self.db.delete(name)
            return "Deletion cancelled. Please repeat your new request."
        if "booking" in self.state:
            return self.scheduler.process_booking_request(self.state, text)

        command = text.rstrip("?").strip()
        match = BOOKING.fullmatch(command)
        if match:
            fields = {k: v.strip() for k, v in match.groupdict().items() if v}
            if "name" in fields:
                fields["name"] = clean_name(fields["name"])
            if "day" in fields and parse_day(fields["day"]) < date.today():
                return "Choose today or a future appointment date."
            if "facility" in fields:
                fields["facility"] = validate_facility(fields["facility"])
            self.state["booking"] = fields
            return self.scheduler.process_booking_request(self.state)

        match = re.fullmatch(
            r"(?:get |show |i need a )?(summary|notes|appointments) for (.+)",
            command,
            re.IGNORECASE,
        )
        if match:
            category, name = match.groups()
            if category.lower() == "appointments":
                return self.scheduler.appointments(name)
            return self.data.summary(name)
        match = re.fullmatch(r"enter (?:a new )?note:\s*(.+)", text, re.IGNORECASE)
        if match:
            return self.data.enter(match[1])
        match = re.fullmatch(r"update note for ([^:]+):\s*(.+)", text, re.IGNORECASE)
        if match:
            return self.db.update(clean_name(match[1]), match[2])
        match = re.fullmatch(r"delete notes for (.+)", command, re.IGNORECASE)
        if match:
            name = clean_name(match[1])
            count = len(self.db.notes(name))
            if not count:
                return "No matching notes. Use the full demo name."
            self.state["deletion"] = name
            return f"Delete {count} note(s) for {name}? Type confirm delete or cancel."
        if re.match(r"(?:delete|update|enter|book|schedule)\b", command, re.IGNORECASE):
            return "Please follow the exact command format in the examples. No changes made."
        return self.qa.answer(text)
