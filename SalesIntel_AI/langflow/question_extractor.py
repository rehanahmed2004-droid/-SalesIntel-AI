import json
from lfx.custom.custom_component.component import Component
from lfx.io import MessageTextInput, Output
from lfx.schema.message import Message

class SalesQuestion(Component):
    display_name = "Sales Question"
    description = "Extract the question from the JSON request for RAG and action selection."
    icon = "MessageSquare"
    name = "SalesQuestion"
    inputs = [MessageTextInput(name="request", display_name="Form Request", required=True)]
    outputs = [Output(display_name="Question", name="question", method="get_question")]

    def get_question(self) -> Message:
        raw = str(getattr(self.request, "text", self.request) or "")
        try:
            payload = json.loads(raw)
            question = str(payload["question"])
        except (ValueError, TypeError, KeyError):
            question = raw
        return Message(text=question)
