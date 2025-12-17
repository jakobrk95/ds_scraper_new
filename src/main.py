from datetime import datetime, timezone

from src.config import LEAD_TIME_MINUTES
from src.db import (
    get_connection,
    save_odds,
    ensure_notified_table,
    is_event_notified,
    mark_event_notified,
)
from src.events import fetch_events_raw, extract_events_basic
from src.games import fetch_game_raw, parse_game_markets
from src.telegram import send_telegram_message

TELEGRAM_MAX_LEN = 500  # safe margin under 4096

def truncate_for_telegram(text: str) -> str:
    if len(text) <= TELEGRAM_MAX_LEN:
        return text
    return text[:TELEGRAM_MAX_LEN] + "\n…(truncated)"


def main():
    print(f"[MAIN] Starting scraper with LEAD_TIME_MINUTES={LEAD_TIME_MINUTES}")

    # --------------------------------------------------
    # Database setup
    # --------------------------------------------------
    conn = get_connection()
    ensure_notified_table(conn)

    # --------------------------------------------------
    # Fetch & parse events
    # --------------------------------------------------
    raw_events = fetch_events_raw()
    events = extract_events_basic(raw_events) or []

    if not events:
        print("[MAIN] No events returned — exiting")
        return

    now = datetime.now(timezone.utc)
    print(f"[MAIN] Current UTC time: {now.isoformat()}")

    scraped_count = 0

    # --------------------------------------------------
    # Process events
    # --------------------------------------------------
    for idx, event in enumerate(events, start=1):
        event_id = event["event_id"]
        home = event["home_team"]
        away = event["away_team"]
        start_time = event["start_time"]

        minutes_to_kickoff = (start_time - now).total_seconds() / 60

        print(
            f"[MAIN] ({idx}/{len(events)}) {event_id}: "
            f"{home} vs {away} | start={start_time.isoformat()} | "
            f"Δt={minutes_to_kickoff:.1f} min"
        )

        # ----------------------------------------------
        # Lead-time filter
        # ----------------------------------------------
        if minutes_to_kickoff > LEAD_TIME_MINUTES:
            print(
                f"[MAIN] Skipping event {event_id} "
                f"(minutes_to_kickoff={minutes_to_kickoff:.1f})"
            )
            continue

        # ----------------------------------------------
        # Deduplication
        # ----------------------------------------------
        if is_event_notified(conn, event_id):
            print(f"[MAIN] Event {event_id} already notified")
            continue

        # ----------------------------------------------
        # Fetch odds
        # ----------------------------------------------
        odds = fetch_game_raw(event_id)
        odds = parse_game_markets(odds)

        if not odds:
            print(f"[MAIN] No odds found for event {event_id}")
            continue

        # ----------------------------------------------
        # Save odds
        # ----------------------------------------------
        save_odds(event, odds)


        scraped_count += 1

        # ----------------------------------------------
        # Telegram notification (SAFE PLAIN TEXT)
        # ----------------------------------------------
        lines = []

        lines.append("🎯 New Event")
        lines.append("")
        lines.append(f"{str(home)} vs {str(away)}")
        lines.append(f"🕒 {start_time.isoformat()}")
        lines.append("")
        lines.append("Odds:")

        if not odds:
            lines.append("No odds available")
        else:
            for market, entries in odds.items():
                if not entries:
                    continue

                lines.append(f"\n{market.replace('_', ' ').title()}:")

                for entry in entries:
                    name = (
                        entry.get("team")
                        or entry.get("outcome")
                        or "Unknown"
                    )
                    price = entry.get("price")

                    if name and price:
                        lines.append(f"  • {name}: {price}")


        message = "\n".join(lines)

        # Final safety: force valid UTF-8
        message = message.encode("utf-8", errors="ignore").decode("utf-8")

        message = truncate_for_telegram(message)

        send_telegram_message(message)
        mark_event_notified(conn, event_id)

        print(f"[MAIN] Event {event_id} processed & notified")


if __name__ == "__main__":
    main()
