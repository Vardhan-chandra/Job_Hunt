import asyncio
import random
from pathlib import Path
from playwright.async_api import async_playwright, BrowserContext, Page


class BrowserManager:
    def __init__(self, config):
        self.config = config
        self.playwright = None
        self.context: BrowserContext = None

    async def __aenter__(self):
        self.playwright = await async_playwright().start()

        user_data_dir = str(Path(self.config.BROWSER_DATA_DIR).resolve())
        Path(user_data_dir).mkdir(parents=True, exist_ok=True)

        self.context = await self.playwright.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=self.config.HEADLESS,
            viewport={"width": 1366, "height": 768},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
            ignore_https_errors=True,
        )

        # Mask automation signals on every new page
        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            Object.defineProperty(navigator, 'languages', { get: () => ['en-US', 'en'] });
            Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3] });
        """)

        return self

    async def __aexit__(self, *_):
        if self.context:
            await self.context.close()
        if self.playwright:
            await self.playwright.stop()

    async def new_page(self) -> Page:
        return await self.context.new_page()


async def human_delay(min_sec: float = 1.0, max_sec: float = 3.0):
    """Pause for a random human-like duration."""
    await asyncio.sleep(random.uniform(min_sec, max_sec))


async def human_type(element, text: str):
    """Type text character-by-character with natural timing."""
    for char in text:
        await element.type(char, delay=random.randint(60, 160))
    await asyncio.sleep(random.uniform(0.2, 0.5))
