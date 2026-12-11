import os
from enum import Enum

import requests

TOKEN = os.getenv("TELEGRAM_TOKEN")

CHAT_IDS = [
    "-1004231126426",
    "-1004249984029",
    "-1003932802265",
    "-1004476671228",
    "-1003986838980",
]

additional_chat_id = os.getenv("TELEGRAM_RENT_TROJMIASTO_CHAT_ID", "").strip()
if additional_chat_id and additional_chat_id not in CHAT_IDS:
    CHAT_IDS.append(additional_chat_id)

MESSAGE = """Dziękujemy za dzisiejszy dzień! 💛

Wasza energia, zaangażowanie i każda aktywność naprawdę robią różnicę 💪✨

Przypominamy o aktualizacji aktywności do godziny 20:00 ⏰📲

📝 Formularz aktywności:
👉 https://forms.gle/wBMgLAoHZPyQZezL9

Trzymamy tempo i działamy dalej! 🚀"""

class Delivery(Enum):
    CONFIRMED = "potwierdzono"
    REJECTED = "odrzucono"
    UNKNOWN = "nieustalone"


def send_message(session: requests.Session, chat_id: str, position: int) -> Delivery:
    try:
        response = session.post(
            f"https://api.telegram.org/bot{TOKEN}/sendMessage",
            data={"chat_id": chat_id, "text": MESSAGE},
            timeout=20,
            allow_redirects=False,
        )
    except requests.RequestException as error:
        print(f"Grupa {position}: doręczenie nieustalone ({type(error).__name__})")
        return Delivery.UNKNOWN

    try:
        payload = response.json()
    except ValueError:
        payload = None

    if isinstance(payload, dict):
        if response.ok and payload.get("ok") is True:
            result = payload.get("result")
            message_id = result.get("message_id") if isinstance(result, dict) else None
            if type(message_id) is int and message_id > 0:
                print(f"Grupa {position}: potwierdzono wysyłkę (message_id={message_id})")
                return Delivery.CONFIRMED

        if 400 <= response.status_code < 500 and payload.get("ok") is False:
            print(f"Grupa {position}: Telegram odrzucił żądanie (HTTP {response.status_code})")
            return Delivery.REJECTED

    print(f"Grupa {position}: doręczenie nieustalone (HTTP {response.status_code})")
    return Delivery.UNKNOWN


def main() -> int:
    if not TOKEN:
        print("Brak zmiennej środowiskowej TELEGRAM_TOKEN")
        return 1

    results = []
    # Requests does not retry POST by default. Keep each destination to one call.
    with requests.Session() as session:
        for position, chat_id in enumerate(CHAT_IDS, start=1):
            results.append(send_message(session, chat_id, position))

    confirmed = results.count(Delivery.CONFIRMED)
    rejected = results.count(Delivery.REJECTED)
    unknown = results.count(Delivery.UNKNOWN)
    print(
        f"Wysłano wiadomość do {confirmed}/{len(CHAT_IDS)} grup. "
        f"Odrzucone: {rejected}. Doręczenia nieustalone: {unknown}."
    )
    return int(confirmed != len(CHAT_IDS))


if __name__ == "__main__":
    raise SystemExit(main())
