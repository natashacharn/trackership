"""Trackership CLI entrypoint: fetch, filter, log to Google Sheets, and notify Discord."""

import argparse

from tracker.config import load_config
from tracker.filters import deduplicate_internships, filter_and_prioritize
from tracker.notifiers import load_discord_webhook_url, print_internships, send_to_discord
from tracker.sheets import log_new_internships_to_sheet
from tracker.sources import fetch_all_internships


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse optional CLI flags for customizing or dry-running Trackership."""
    parser = argparse.ArgumentParser(
        description="Fetch, filter, log, and notify about CS & game dev internships."
    )
    parser.add_argument(
        "--config",
        default="config.json",
        help="Path to JSON config file (default: config.json).",
    )
    parser.add_argument(
        "--keywords",
        nargs="+",
        help="Override search keywords from config (e.g. --keywords python game C++).",
    )
    parser.add_argument(
        "--max-results",
        type=int,
        help="Override max terminal results shown.",
    )
    parser.add_argument(
        "--sheet-name",
        help="Override target Google Sheet title.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print matches to the terminal only (skip Google Sheets and Discord).",
    )
    parser.add_argument(
        "--no-sheets",
        action="store_true",
        help="Skip Google Sheets logging.",
    )
    parser.add_argument(
        "--no-discord",
        action="store_true",
        help="Skip Discord webhook notifications.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Run the full pipeline: fetch -> filter -> print -> Sheets -> Discord."""
    args = parse_args(argv)
    config = load_config(args.config)

    if args.keywords:
        config.keywords = args.keywords
    if args.max_results is not None:
        config.max_results = args.max_results
    if args.sheet_name:
        config.sheet_name = args.sheet_name

    print("Fetching internships from public sources...")
    print(f"Filtering with keywords: {', '.join(config.keywords)}")

    all_internships = fetch_all_internships(config)
    print(f"Loaded {len(all_internships)} active internship listings.")

    prioritized = filter_and_prioritize(all_internships, config)
    unique_matches = deduplicate_internships(prioritized)

    print_internships(unique_matches, max_results=config.max_results)

    if args.dry_run:
        print("\n[Dry run] Skipped Google Sheets logging and Discord notifications.")
        return

    if args.no_sheets:
        new_matches = unique_matches
    else:
        new_matches = log_new_internships_to_sheet(unique_matches, config)

    if args.no_discord:
        return

    if new_matches:
        webhook_url = load_discord_webhook_url()
        send_to_discord(new_matches, webhook_url, max_results=config.max_discord_results)
    elif unique_matches:
        print("Skipping Discord notification (no new roles since last run).")


if __name__ == "__main__":
    main()
