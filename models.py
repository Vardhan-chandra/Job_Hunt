from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime


@dataclass
class Job:
    platform: str
    job_id: str
    title: str
    company: str
    location: str = ""
    url: str = ""
    description: str = ""
    match_score: float = 0.0
    match_reason: str = ""
    cover_letter: str = ""
    status: str = "found"
    applied_at: Optional[datetime] = None


@dataclass
class UserProfile:
    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin_url: str = ""
    github_url: str = ""
    portfolio_url: str = ""
    current_title: str = ""
    years_of_experience: int = 0
    skills: List[str] = field(default_factory=list)
    education: List[Dict[str, str]] = field(default_factory=list)
    work_experience: List[Dict[str, Any]] = field(default_factory=list)
    expected_salary: str = ""

    def to_summary(self) -> str:
        edu_str = "; ".join(
            f"{e.get('degree', '')} from {e.get('institution', '')}"
            for e in self.education[:3]
        )
        exp_str = "; ".join(
            f"{e.get('title', '')} at {e.get('company', '')} ({e.get('duration', '')})"
            for e in self.work_experience[:4]
        )
        return f"""Name: {self.name}
Email: {self.email}
Phone: {self.phone}
Location: {self.location}
Current Title: {self.current_title}
Years of Experience: {self.years_of_experience}
Skills: {', '.join(self.skills[:25])}
Education: {edu_str}
Work Experience: {exp_str}
LinkedIn: {self.linkedin_url}
GitHub: {self.github_url}
Portfolio: {self.portfolio_url}""".strip()
