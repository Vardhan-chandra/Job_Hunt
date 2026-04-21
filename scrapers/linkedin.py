import urllib.parse
from typing import List
from playwright.async_api import Page
from models import Job
from scrapers.base import BaseScraper
from utils.browser import human_delay, human_type
from utils.logger import logger


class LinkedInScraper(BaseScraper):
    platform = "linkedin"
    BASE = "https://www.linkedin.com"

    # ── Auth ────────────────────────────────────────────────────────────────

    async def login(self) -> bool:
        if not self.config.LINKEDIN_EMAIL or not self.config.LINKEDIN_PASSWORD:
            logger.warning("[linkedin] Credentials not configured — skipping")
            return False

        await self.page.goto(f"{self.BASE}/login", wait_until="domcontentloaded")
        await human_delay(1, 2)

        await self.page.fill("#username", self.config.LINKEDIN_EMAIL)
        await human_delay(0.4, 0.8)
        await self.page.fill("#password", self.config.LINKEDIN_PASSWORD)
        await human_delay(0.4, 0.8)
        await self.page.click('button[type="submit"]')
        await self.page.wait_for_load_state("networkidle", timeout=15000)

        if "/feed" in self.page.url or "/mynetwork" in self.page.url or "/jobs" in self.page.url:
            logger.info("[linkedin] Login successful")
            return True

        # Might need OTP / CAPTCHA — user must handle manually
        logger.warning("[linkedin] Login page unexpected — may need manual verification")
        await human_delay(20, 25)  # Give the user time to solve CAPTCHA
        return "/feed" in self.page.url or "/jobs" in self.page.url

    # ── Search ──────────────────────────────────────────────────────────────

    async def search_jobs(self, keyword: str) -> List[Job]:
        params = urllib.parse.urlencode({
            "keywords": keyword,
            "f_AL": "true",   # Easy Apply only
            "f_TPR": "r86400",  # Last 24 hours
        })
        url = f"{self.BASE}/jobs/search?{params}"
        await self.page.goto(url, wait_until="domcontentloaded")
        await human_delay(2, 4)

        # Scroll once to trigger lazy-loaded cards
        await self.page.evaluate("window.scrollBy(0, 800)")
        await human_delay(1, 2)

        cards = await self.page.query_selector_all(".job-search-card, .base-card")
        jobs: List[Job] = []

        for card in cards[:25]:
            try:
                job_id = (
                    await card.get_attribute("data-job-id")
                    or await card.get_attribute("data-entity-urn", timeout=500) or ""
                )
                if not job_id or self.db.is_job_seen(self.platform, job_id):
                    continue

                title_el = await card.query_selector(".job-search-card__title, .base-search-card__title")
                company_el = await card.query_selector(".job-search-card__company-name, .base-search-card__subtitle")
                location_el = await card.query_selector(".job-search-card__location, .job-search-card__location")
                link_el = await card.query_selector("a[href*='/jobs/view/']")

                title = (await title_el.inner_text()).strip() if title_el else ""
                company = (await company_el.inner_text()).strip() if company_el else ""
                location = (await location_el.inner_text()).strip() if location_el else ""
                href = await link_el.get_attribute("href") if link_el else ""
                # Normalise URL — keep only path (strip tracking params)
                job_url = f"{self.BASE}{href.split('?')[0]}" if href.startswith("/") else href.split("?")[0]

                job = Job(
                    platform=self.platform,
                    job_id=job_id,
                    title=title,
                    company=company,
                    location=location,
                    url=job_url,
                )
                self.db.mark_job_seen(self.platform, job_id)
                jobs.append(job)
            except Exception as exc:
                logger.debug(f"[linkedin] Card parse error: {exc}")

        return jobs

    # ── Description ─────────────────────────────────────────────────────────

    async def get_description(self, job: Job) -> str:
        if not job.url:
            return ""
        try:
            await self.page.goto(job.url, wait_until="domcontentloaded")
            await human_delay(1.5, 3)
            # Expand "See more" if present
            see_more = await self.page.query_selector(".job-view-layout button.show-more-less-html__button")
            if see_more:
                await see_more.click()
                await human_delay(0.5, 1)
            desc_el = await self.page.query_selector(".description__text, .jobs-description")
            return (await desc_el.inner_text()).strip() if desc_el else ""
        except Exception as exc:
            logger.debug(f"[linkedin] Description error: {exc}")
            return ""

    # ── Apply ────────────────────────────────────────────────────────────────

    async def apply(self, job: Job, cover_letter: str) -> bool:
        try:
            await self.page.goto(job.url, wait_until="domcontentloaded")
            await human_delay(1, 2)

            btn = (
                await self.page.query_selector('.jobs-apply-button--top-card button')
                or await self.page.query_selector('button.jobs-apply-button')
            )
            if not btn:
                return False

            btn_text = (await btn.inner_text()).strip()
            if "Easy Apply" not in btn_text:
                logger.info(f"[linkedin] Not Easy Apply for {job.title} — skipping")
                return False

            await btn.click()
            await human_delay(1, 2)

            return await self._complete_easy_apply_flow(job, cover_letter)

        except Exception as exc:
            logger.error(f"[linkedin] Apply error: {exc}")
            return False

    async def _complete_easy_apply_flow(self, job: Job, cover_letter: str) -> bool:
        """Walk through Easy Apply modal steps."""
        for _step in range(12):
            modal = await self.page.query_selector('.jobs-easy-apply-modal, [data-test-modal]')
            if not modal:
                break

            # Submit button present — we're on the final review step
            submit = await modal.query_selector('button[aria-label="Submit application"]')
            if submit:
                await submit.click()
                await human_delay(2, 3)
                # Wait for confirmation
                await self.page.wait_for_timeout(2000)
                return True

            await self._fill_modal_fields(modal, cover_letter)

            # Navigate forward
            review = await modal.query_selector('button[aria-label="Review your application"]')
            next_btn = await modal.query_selector('button[aria-label="Continue to next step"]')

            if review:
                await review.click()
            elif next_btn:
                await next_btn.click()
            else:
                break  # Stuck — bail out

            await human_delay(1, 2)

        return False

    async def _fill_modal_fields(self, modal, cover_letter: str):
        """Fill whatever fields are visible in the current modal step."""
        # Resume upload
        file_input = await modal.query_selector('input[type="file"]')
        if file_input:
            name_shown = await modal.query_selector(
                '.jobs-document-upload-redesign-card__file-name, .artdeco-card__actions'
            )
            if not name_shown:
                await file_input.set_input_files(self.config.RESUME_PATH)
                await human_delay(1, 2)

        # Phone number
        phone_inp = await modal.query_selector('input[id*="phone-number"], input[id*="phoneNumber"]')
        if phone_inp and not await phone_inp.input_value():
            await human_type(phone_inp, self.profile.phone or "")

        # Cover letter textarea
        cl_ta = await modal.query_selector('textarea[id*="coverLetter"], textarea[id*="cover-letter"]')
        if cl_ta and not await cl_ta.input_value() and cover_letter:
            await cl_ta.fill(cover_letter)
            await human_delay(0.3, 0.7)

        # Generic text inputs
        inputs = await modal.query_selector_all('input[type="text"]:not([readonly]):not([disabled])')
        for inp in inputs:
            if await inp.input_value():
                continue
            label = await self._label_for(inp)
            value = self._value_for_label(label)
            if value:
                await human_type(inp, value)

        # Number inputs (years of experience, etc.)
        num_inputs = await modal.query_selector_all('input[type="number"]:not([readonly])')
        for inp in num_inputs:
            if await inp.input_value():
                continue
            label = await self._label_for(inp)
            value = self._value_for_label(label)
            if value:
                await inp.fill(value)

        # Dropdowns — pick first non-empty option
        selects = await modal.query_selector_all('select')
        for sel in selects:
            current = await sel.input_value()
            if not current or current in ("", "Select an option"):
                options = await sel.query_selector_all('option')
                if len(options) > 1:
                    await sel.select_option(index=1)

        # Radio buttons — pick "Yes" or first option
        radio_groups = await modal.query_selector_all('fieldset')
        for group in radio_groups:
            checked = await group.query_selector('input[type="radio"]:checked')
            if not checked:
                yes_opt = await group.query_selector('input[type="radio"][value*="yes" i]')
                first_opt = await group.query_selector('input[type="radio"]')
                target = yes_opt or first_opt
                if target:
                    await target.check()

    async def _label_for(self, element) -> str:
        try:
            elem_id = await element.get_attribute("id")
            if elem_id:
                lbl = await self.page.query_selector(f'label[for="{elem_id}"]')
                if lbl:
                    return (await lbl.inner_text()).strip()
        except Exception:
            pass
        return ""

    def _value_for_label(self, label: str) -> str:
        lbl = label.lower()
        if any(k in lbl for k in ("year", "experience")):
            return str(self.config.EXPERIENCE_YEARS)
        if "salary" in lbl or "ctc" in lbl:
            return self.config.EXPECTED_SALARY
        if any(k in lbl for k in ("city", "location")):
            return self.profile.location
        if "linkedin" in lbl:
            return self.profile.linkedin_url
        if "github" in lbl:
            return self.profile.github_url
        if any(k in lbl for k in ("website", "portfolio")):
            return self.profile.portfolio_url
        return ""
