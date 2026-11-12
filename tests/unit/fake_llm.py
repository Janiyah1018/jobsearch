"""Offline stand-in for OpenAIJSONClient: answers from the field labels, deliberately tries Lucina as a company."""
import json

from apply import rules
from apply.answer_planner import LLMStats

PERSON = {"first name": "LinFeng", "last name": "Zhou", "email": "ryanzhou@andrew.cmu.edu", "full name": "LinFeng Zhou",
          "city": "Pittsburgh", "school": "Carnegie Mellon University", "degree": "Bachelor of Science"}


class FakeClient:
    def __init__(self):
        self.stats = LLMStats()
        self.seen = []

    def complete_json(self, messages):
        self.stats.calls += 1
        page = json.loads(messages[-1]["content"])
        self.seen.append(page)
        out = []
        for f in page["fields"]:
            label = f["label"].lower()
            entry = f.get("entry")
            if entry and entry["section"] == "experience":
                e = rules.experience_entry(entry["index"]) or {}
                if "company" in label:
                    val = "Lucina - Personal AI Agent"  # must be overridden by code
                elif "title" in label:
                    val = e.get("title")
                elif "location" in label:
                    val = e.get("location")
                elif label.startswith(("start", "from")):
                    val = e.get("start", "")[5:] + "/" + e.get("start", "")[:4] if e else None
                elif label.startswith(("end", "to")):
                    val = e.get("end", "")[5:] + "/" + e.get("end", "")[:4] if e else None
                elif "description" in label:
                    val = "Built internal data tools."
                elif "currently" in label:
                    out.append({"key": f["key"], "action": "uncheck"}); continue
                else:
                    val = None
                out.append({"key": f["key"], "action": "fill" if val else "skip", "value": val})
                continue
            val = next((v for k, v in PERSON.items() if k in label), None)
            out.append({"key": f["key"], "action": "fill" if val else "skip", "value": val})
        return {"actions": out}
