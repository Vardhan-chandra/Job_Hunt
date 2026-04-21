import json
import pdfplumber
import google.generativeai as genai
from models import UserProfile
from utils.logger import logger

_SYSTEM = """You are a resume parser. Extract structured information from resume text and return it as JSON.

Return a JSON object with exactly these fields (omit if not found, use empty string / empty list):
{
  "name": "Full Name",
  "email": "email@example.com",
  "phone": "+91-9876543210",
  "location": "City, Country",
  "linkedin_url": "https://linkedin.com/in/...",
  "github_url": "https://github.com/...",
  "portfolio_url": "https://...",
  "current_title": "Most recent job title",
  "years_of_experience": 2,
  "skills": ["Python", "Machine Learning", "SQL"],
  "education": [
    {"degree": "B.Tech Computer Science", "institution": "IIT Delhi", "year": "2023"}
  ],
  "work_experience": [
    {"title": "SDE Intern", "company": "Google", "duration": "Jun 2023 - Aug 2023", "description": "..."}
  ],
  "expected_salary": ""
}

Return ONLY valid JSON. No markdown fences, no explanation."""


class ProfileExtractor:
    def __init__(self, config):
        genai.configure(api_key=config.GEMINI_API_KEY)
        self.model = genai.GenerativeModel(
            model_name=config.GEMINI_MODEL,
            system_instruction=_SYSTEM,
        )

    async def extract(self, pdf_path: str) -> UserProfile:
        logger.info(f"Extracting profile from {pdf_path} ...")
        resume_text = self._read_pdf(pdf_path)
        if not resume_text.strip():
            logger.warning("Could not extract text from PDF — returning empty profile")
            return UserProfile()

        response = await self.model.generate_content_async(
            f"Parse this resume:\n\n{resume_text}"
        )

        raw = response.text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.error(f"Failed to parse Gemini JSON response: {exc}")
            return UserProfile()

        valid_fields = UserProfile.__dataclass_fields__
        filtered = {k: v for k, v in data.items() if k in valid_fields}
        profile = UserProfile(**filtered)
        logger.info(f"Profile extracted: [bold]{profile.name}[/bold] — {profile.current_title}")
        return profile

    @staticmethod
    def _read_pdf(path: str) -> str:
        pages = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages.append(text)
        return "\n\n".join(pages)
