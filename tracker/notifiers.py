"""Terminal printing and Discord webhook notification helpers."""

import os
from typing import Any

import requests
from dotenv import load_dotenv

from tracker.models import Internship


def load_discord_webhook_url() -> str:
    """Load DISCORD_WEBHOOK_URL from .env (or discordwebhook.env) if present."""
    load_dotenv()
    load_dotenv("discordwebhook.env")
    return os.getenv("DISCORD_WEBHOOK_URL", "").strip()


def print_internships(internships: list[Internship], max_results: int | None = None) -> None:
    """Print matching internships neatly to the terminal."""
    total_found = len(internships)

    if total_found == 0:
        print("\nNo matching internships found with your filters.")
        return

    to_display = internships[:max_results] if max_results else internships

    print(f"\nFound {total_found} matching internships (showing {len(to_display)}):\n")
    print("-" * 70)

    for index, job in enumerate(to_display, start=1):
        print(f"{index}. {job.title} [{job.priority_label}]")
        print(f"   Company:  {job.company}")
        print(f"   Location: {job.location}")
        print(f"   Term:     {job.term_display()}")
        print(f"   Link:     {job.link}")
        print("-" * 70)


def build_discord_embed(job: Internship) -> dict[str, Any]:
    """Format one internship into a clean Discord embed object."""
    return {
        "title": job.title[:256],
        "url": job.link,
        "description": (
            f"**Priority:** {job.priority_label}\n"
            f"**Company:** {job.company}\n"
            f"**Location:** {job.location}\n"
            f"**Term:** {job.term_display()}\n"
            f"[Apply here]({job.link})"
        ),
        "color": 0x5865F2,
    }


def send_to_discord(
    internships: list[Internship],
    webhook_url: str,
    max_results: int = 10,
) -> None:
    """Send newly discovered internships to a Discord channel via webhook."""
    if not internships:
        return

    if not webhook_url:
        print(
            "\n[Info] DISCORD_WEBHOOK_URL is not set. "
            "Add it to your .env file to enable Discord alerts."
        )
        return

    total_found = len(internships)
    to_send = internships[:max_results] if max_results else internships
    embeds = [build_discord_embed(job) for job in to_send]

    for start in range(0, len(embeds), 10):
        batch = embeds[start:start + 10]
        payload: dict[str, Any] = {"embeds": batch}

        if start == 0:
            payload["content"] = (
                f"Found **{total_found}** matching new internship(s) "
                f"(showing top {len(to_send)} by priority):"
            )

        try:
            response = requests.post(webhook_url, json=payload, timeout=15)
            response.raise_for_status()
        except requests.RequestException as error:
            print(f"\n[Warning] Failed to send Discord message: {error}")
            return

    print(f"\nSent {len(to_send)} internship(s) to Discord!")
