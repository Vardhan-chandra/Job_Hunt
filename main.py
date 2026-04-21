"""
Job Hunt Agent — main entry point.

Usage:
    python main.py              # Run once
    python main.py --loop       # Run continuously on a schedule
    python main.py --stats      # Show application statistics
"""
import asyncio
import argparse
import sys
from config import Config
from utils.logger import logger, console
from utils.browser import BrowserManager
from database.db import Database
from agent.profile_extractor import ProfileExtractor
from agent.job_matcher import JobMatcher
from agent.cover_letter import CoverLetterGenerator
from scrapers.linkedin import LinkedInScraper
from scrapers.naukri import NaukriScraper


async def run_cycle(config: Config, db: Database, matcher: JobMatcher,
                    cover_gen: CoverLetterGenerator, profile) -> int:
    """Run one full search-and-apply cycle across all platforms."""
    total_applied = 0

    async with BrowserManager(config) as browser:

        # ── LinkedIn ──────────────────────────────────────────────────────
        if config.LINKEDIN_EMAIL and config.LINKEDIN_PASSWORD:
            page = await browser.new_page()
            scraper = LinkedInScraper(page, config, db, matcher, cover_gen, profile)
            applied = await scraper.run()
            total_applied += applied
            await page.close()
            logger.info(f"LinkedIn cycle done — {applied} applications submitted")
        else:
            logger.warning("LinkedIn credentials not set — skipping")

        # ── Naukri ────────────────────────────────────────────────────────
        if config.NAUKRI_EMAIL and config.NAUKRI_PASSWORD:
            page = await browser.new_page()
            scraper = NaukriScraper(page, config, db, matcher, cover_gen, profile)
            applied = await scraper.run()
            total_applied += applied
            await page.close()
            logger.info(f"Naukri cycle done — {applied} applications submitted")
        else:
            logger.warning("Naukri credentials not set — skipping")

    return total_applied


async def main(loop_mode: bool = False):
    config = Config()

    # Validate setup
    errors = config.validate()
    if errors:
        for err in errors:
            logger.error(f"Config error: {err}")
        sys.exit(1)

    # Init DB
    db = Database(config.DB_PATH)
    db.init()

    # Extract profile from resume (one-time)
    extractor = ProfileExtractor(config)
    profile = await extractor.extract(config.RESUME_PATH)

    if not profile.name:
        logger.warning("Profile extraction incomplete — continuing with empty profile")

    matcher = JobMatcher(config, profile)
    cover_gen = CoverLetterGenerator(config, profile)

    console.rule("[bold green]Job Hunt Agent Started[/bold green]")

    cycle = 0
    while True:
        cycle += 1
        logger.info(f"── Cycle {cycle} ──────────────────────────────────────────")
        try:
            applied = await run_cycle(config, db, matcher, cover_gen, profile)
            stats = db.stats()
            logger.info(
                f"Cycle {cycle} complete | applied={applied} | "
                f"all-time stats: {stats}"
            )
        except Exception as exc:
            logger.error(f"Cycle {cycle} failed: {exc}", exc_info=True)

        if not loop_mode:
            break

        wait = config.CHECK_INTERVAL_HOURS * 3600
        logger.info(
            f"Sleeping {config.CHECK_INTERVAL_HOURS}h before next cycle "
            f"(Ctrl-C to stop)"
        )
        try:
            await asyncio.sleep(wait)
        except asyncio.CancelledError:
            break

    console.rule("[bold red]Agent Stopped[/bold red]")


def show_stats():
    config = Config()
    db = Database(config.DB_PATH)
    stats = db.stats()
    if not stats:
        console.print("No applications recorded yet.")
        return
    console.print("\n[bold]Application Stats[/bold]")
    for status, count in sorted(stats.items()):
        console.print(f"  {status:12s}: {count}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Job Hunt Agent")
    parser.add_argument("--loop", action="store_true", help="Run continuously on a schedule")
    parser.add_argument("--stats", action="store_true", help="Show application statistics and exit")
    args = parser.parse_args()

    if args.stats:
        show_stats()
    else:
        try:
            asyncio.run(main(loop_mode=args.loop))
        except KeyboardInterrupt:
            console.print("\n[yellow]Stopped by user.[/yellow]")
