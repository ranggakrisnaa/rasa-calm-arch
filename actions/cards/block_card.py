from typing import Any, Dict, List, Text

from rasa_sdk import Action, Tracker
from rasa_sdk.events import SlotSet
from rasa_sdk.executor import CollectingDispatcher
from sqlalchemy.orm import Session

from actions.db import CardRow, engine, _get_or_create_user


class ActionBlockCard(Action):
    def name(self) -> Text:
        return "action_block_card"

    def run(
        self,
        dispatcher: CollectingDispatcher,
        tracker: Tracker,
        domain: Dict[Text, Any],
    ) -> List[Dict[Text, Any]]:
        session_id = tracker.sender_id
        card_number = tracker.get_slot("bank_card_number")
        block_type = tracker.get_slot("card_block_type")

        new_status = "blocked" if block_type == "permanent" else "frozen"

        with Session(engine) as s:
            user = _get_or_create_user(s, session_id)
            card = s.query(CardRow).filter_by(
                user_id=user.id, number=card_number
            ).first()

            if not card:
                dispatcher.utter_message(text="Kartu tidak ditemukan.")
                return [SlotSet("return_value", False)]

            card.status = new_status
            s.commit()

        if new_status == "blocked":
            dispatcher.utter_message(response="utter_block_card_successful")
        else:
            dispatcher.utter_message(response="utter_freeze_card_successful")

        return [SlotSet("return_value", True)]
