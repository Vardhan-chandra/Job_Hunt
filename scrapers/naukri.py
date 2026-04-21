import urllib.parse
from typing import List
from models import Job
from scrapers.base import BaseScraper
from utils.browser import human_delay, human_type
from utils.logger import logger


class NaukriScraper(BaseScraper):
    platform = "naukri"
    BASE = "https://www.naukri.com"

    # ── Auth ─────────────────────────────────────────────────────────────────

    async def login(self) -> bool:
        if not self.config.NAUKRI_EMAIL or not self.config.NAUKRI_PASSWORD:
            logger.warning("[naukri] Credentials not configured — skipping")
            return False

        await self.page.goto(f"{self.BASE}/nlogin/login", wait_until="domcontentloaded")
        await human_delay(1.5, 2.5)

        email_inp = await self.page.query_selector(
            'input[placeholder*="Email"], input[type="email"], input[name="username"]'
        )
        pass_inp = await self.page.query_selector(
            'input[placeholder*="password" i], input[type="password"]'
        )

        if not email_inp or not pass_inp:
            logger.error("[naukri] Login form not found")
            return False

        await human_type(email_inp, self.config.NAUKRI_EMAIL)
        await human_delay(0.4, 0.8)
        await human_type(pass_inp, self.config.NAUKRI_PASSWORD)
        await human_delay(0.4, 0.8)

        submit = await self.page.query_selector('button[type="submit"], button.loginButton')
        if submit:
            await submit.click()
        await self.page.wait_for_load_state("networkidle", timeout=15000)

        if "mnjuser" in self.page.url or self.page.url == f"{self.BASE}/":
            logger.info("[naukri] Login successful")
            return True

        # CAPTCHA / OTP scenario
        logger.warning("[naukri] Unexpected URL after login — may need manual verification")
        await human_delay(20, 25)
        return "mnjuser" in self.page.url or self.page.url == f"{self.BASE}/"

    # ── Search ───────────────────────────────────────────────────────────────

    async def search_jobs(self, keyword: str) -> List[Job]:
        slug = urllib.parse.quote_plus(keyword.lower())
        url = f"{self.BASE}/{slug}-jobs"
        await self.page.goto(url, wait_until="domcontentloaded")
        await human_delay(2, 4)

        jobs: List[Job] = []
        cards = await self.page.query_selector_all(
            "article.jobTuple, div.jobTuple, div.cust-job-tuple"
        )

        for card in cards[:25]:
            try:
                job_id = (
                    await card.get_attribute("data-job-id")
                    or await card.get_attribute("data-id") or ""
                )
                if not job_id or self.db.is_job_seen(self.platform, job_id):
                    continue

                title_el = await card.query_selector("a.title, .title a")
                company_el = await card.query_selector(".company-name, .companyInfo a")
                location_el = await card.query_selector(".location, li.location")
                link_el = await card.query_selector("a.title, a[href*='naukri.com']")

                title = (await title_el.inner_text()).strip() if title_el else ""
                company = (await company_el.inner_text()).strip() if company_el else ""
                location = (await location_el.inner_text()).strip() if location_el else ""
                href = await link_el.get_attribute("href") if link_el else ""

                if not title:
                    continue

                job = Job(
                    platform=self.platform,
                    job_id=job_id,
                    title=title,
                    company=company,
                    location=location,
                    url=href,
                )
                self.db.mark_job_seen(self.platform, job_id)
                jobs.append(job)
            except Exception as exc:
                logger.debug(f"[naukri] Card parse error: {exc}")

        return jobs

    # ── Description ──────────────────────────────────────────────────────────

    async def get_description(self, job: Job) -> str:
        if not job.url:
            return ""
        try:
            await self.page.goto(job.url, wait_until="domcontentloaded")
            await human_delay(1.5, 3)
            desc_el = await self.page.query_selector(".job-desc, .dang-inner-html, .jobDescription")
            return (await desc_el.inner_text()).strip() if desc_el else ""
        except Exception as exc:
            logger.debug(f"[naukri] Description error: {exc}")
            return ""

    # ── Apply ────────────────────────────────────────────────────────────────

    async def apply(self, job: Job, cover_letter: str) -> bool:
        try:
            await self.page.goto(job.url, wait_until="domcontentloaded")
            await human_delay(1, 2)

            apply_btn = (
                await self.page.query_selector('button#apply-button, button.apply-button')
                or await self.page.query_selector('a#apply-button, a.apply-button')
                or await self.page.query_selector('[data-ga-track*="Apply"]')
            )

            if not apply_btn:
                logger.info(f"[naukri] No Apply button found for {job.title}")
                return False

            await apply_btn.click()
            await human_delay(2, 3)

            # Wait for potential modal / redirect
            await self.page.wait_for_load_state("networkidle", timeout=10000)

            # Handle cover letter prompt if present
            cl_area = await self.page.query_selector(
                'textarea[placeholder*="cover" i], textarea.coverLetter'
            )
            if cl_area and cover_letter:
                await cl_area.fill(cover_letter)
                await human_delay(0.5, 1)

            # Submit button inside application flow
            submit = await self.page.query_selector(
                'button[type="submit"].apply, button.submit-btn, button#submit-button'
            )
            if submit:
                await submit.click()
                await human_delay(2, 3)
                return True

            # Some Naukri listings navigate directly (no extra modal)
            # Success indicator: URL changed or "Applied" badge
            applied_badge = await self.page.query_selector(
                '.applied-badge, [class*="applied"]'
            )
            if applied_badge:
                return True

            return False

        except Exception as exc:
            logger.error(f"[naukri] Apply error for {job.title}: {exc}")
            return False
