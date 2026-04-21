from abc import ABC, abstractmethod
from typing import List
from models import Job
from database.db import Database
from agent.job_matcher import JobMatcher
from agent.cover_letter import CoverLetterGenerator
from models import UserProfile
from utils.logger import logger


class BaseScraper(ABC):
    """Base class every platform scraper inherits from."""

    platform: str = ""

    def __init__(self, page, config, db: Database, matcher: JobMatcher,
                 cover_gen: CoverLetterGenerator, profile: UserProfile):
        self.page = page
        self.config = config
        self.db = db
        self.matcher = matcher
        self.cover_gen = cover_gen
        self.profile = profile

    @abstractmethod
    async def login(self) -> bool: ...

    @abstractmethod
    async def search_jobs(self, keyword: str) -> List[Job]: ...

    @abstractmethod
    async def get_description(self, job: Job) -> str: ...

    @abstractmethod
    async def apply(self, job: Job, cover_letter: str) -> bool: ...

    async def run(self) -> int:
        """Full search → score → apply loop. Returns number of successful applications."""
        applied = 0

        if not await self.login():
            logger.error(f"[{self.platform}] Login failed — skipping platform")
            return applied

        for keyword in self.config.JOB_PREFERENCES.roles:
            if applied >= self.config.MAX_APPLICATIONS_PER_RUN:
                break

            logger.info(f"[{self.platform}] Searching: '{keyword}'")
            jobs = await self.search_jobs(keyword)
            logger.info(f"[{self.platform}] {len(jobs)} new jobs found for '{keyword}'")

            for job in jobs:
                if applied >= self.config.MAX_APPLICATIONS_PER_RUN:
                    break
                try:
                    applied += await self._process_job(job)
                except Exception as exc:
                    logger.error(f"[{self.platform}] Error processing {job.title}: {exc}")
                    self.db.save_application(job, status="error")

        return applied

    async def _process_job(self, job: Job) -> int:
        """Score, generate cover letter, and apply to one job. Returns 1 on success, 0 otherwise."""
        job.description = await self.get_description(job)

        score, reason = await self.matcher.score(job)
        job.match_score = score
        job.match_reason = reason

        if score < self.config.JOB_PREFERENCES.min_match_score:
            logger.info(
                f"[{self.platform}] Skip — {job.title} @ {job.company} "
                f"(score {score:.0%}: {reason})"
            )
            self.db.save_application(job, status="skipped")
            return 0

        logger.info(
            f"[{self.platform}] Applying — {job.title} @ {job.company} (score {score:.0%})"
        )

        cover_letter = await self.cover_gen.generate(job)
        success = await self.apply(job, cover_letter)

        status = "applied" if success else "failed"
        self.db.save_application(job, cover_letter=cover_letter, status=status)

        if success:
            logger.info(f"[{self.platform}] ✓ Applied to {job.title} @ {job.company}")
            return 1

        logger.warning(f"[{self.platform}] ✗ Application failed for {job.title} @ {job.company}")
        return 0
