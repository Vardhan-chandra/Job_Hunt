import os
from dotenv import load_dotenv
from dataclasses import dataclass, field
from typing import List

load_dotenv()


@dataclass
class JobPreferences:
    roles: List[str] = field(default_factory=lambda: [
        "Software Developer",
        "Software Engineer",
        "AI Engineer",
        "Data Scientist",
        "Machine Learning Engineer",
        "ML Engineer",
        "Data Engineer",
        "Backend Developer",
        "Full Stack Developer",
        "Python Developer",
        "AI/ML Developer",
        "Deep Learning Engineer",
        "NLP Engineer",
        "Computer Vision Engineer",
    ])
    locations: List[str] = field(default_factory=lambda: [
        loc.strip()
        for loc in os.getenv("PREFERRED_LOCATIONS", "Remote,Bangalore,Hyderabad").split(",")
    ])
    min_match_score: float = float(os.getenv("MIN_MATCH_SCORE", "0.65"))


class Config:
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")

    LINKEDIN_EMAIL: str = os.getenv("LINKEDIN_EMAIL", "")
    LINKEDIN_PASSWORD: str = os.getenv("LINKEDIN_PASSWORD", "")
    NAUKRI_EMAIL: str = os.getenv("NAUKRI_EMAIL", "")
    NAUKRI_PASSWORD: str = os.getenv("NAUKRI_PASSWORD", "")

    RESUME_PATH: str = os.getenv("RESUME_PATH", "resume/resume.pdf")
    DB_PATH: str = os.getenv("DB_PATH", "applications.db")
    BROWSER_DATA_DIR: str = "./browser_data"

    CHECK_INTERVAL_HOURS: int = int(os.getenv("CHECK_INTERVAL_HOURS", "3"))
    MAX_APPLICATIONS_PER_RUN: int = int(os.getenv("MAX_APPLICATIONS_PER_RUN", "15"))
    EXPERIENCE_YEARS: int = int(os.getenv("EXPERIENCE_YEARS", "0"))
    EXPECTED_SALARY: str = os.getenv("EXPECTED_SALARY", "")
    HEADLESS: bool = os.getenv("HEADLESS", "false").lower() == "true"

    JOB_PREFERENCES: JobPreferences = field(default_factory=JobPreferences)

    def __init__(self):
        self.JOB_PREFERENCES = JobPreferences()

    def validate(self) -> list[str]:
        errors = []
        if not self.GEMINI_API_KEY:
            errors.append("GEMINI_API_KEY is not set")
        if not os.path.exists(self.RESUME_PATH):
            errors.append(f"Resume not found at: {self.RESUME_PATH}")
        return errors
