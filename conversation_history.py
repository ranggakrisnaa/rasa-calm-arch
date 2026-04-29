import sys
import requests


RASA_URL = "http://localhost:5005"


def get_history(sender_id: str):
    resp = requests.get(f"{RASA_URL}/conversations/{sender_id}/tracker")
    if resp.status_code == 404:
        print(f"Percakapan '{sender_id}' tidak ditemukan.")
        return
    resp.raise_for_status()

    events = resp.json().get("events", [])
    print(f"\n=== History Percakapan: {sender_id} ===\n")

    for event in events:
        if event["event"] == "user" and event.get("text"):
            print(f"User : {event['text']}")
        elif event["event"] == "bot" and event.get("text"):
            print(f"Bot  : {event['text']}")

    print("\n=====================================")


if __name__ == "__main__":
    sender_id = sys.argv[1] if len(sys.argv) > 1 else "user1"
    get_history(sender_id)
