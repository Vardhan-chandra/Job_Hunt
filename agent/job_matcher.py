import json
import google.generativeai as genai
from models import Job, UserProfile
from utils.logger import logger

_SYSTEM_TEMPLATE = """You are a precise job-fit evaluator. A candidate's profile is below.
Given a job posting, score how well the candidate fits on a scale 0.0–1.0.

Candidate Profile:
{profile_summary}

Scoring guide:
  0.85–1.0  → Excellent fit (strong skill match, relevant experience, right level)
  0.65–0.84 → Good fit (most requirements met, minor gaps)
  0.45–0.64 → Moderate fit (some relevant skills but notable gaps)
  0.00–0.44 → Poor fit (little alignment)

Apply to roles in: Software Development, AI, Data Science, Machine Learning, Backend, Full Stack.
Reject roles clearly outside tech (sales, HR, marketing).

Return ONLY JSON — no markdown:
{{"score": 0.82, "reason": "one concise sentence explaining the score"}}"""


class JobMatcher:
    def __init__(self, config, profile: UserProfile):
        genai.configure(api_key=config.GEMINI_API_KEY)
        system = _SYSTEM_TEMPLATE.format(profile_summary=profile.to_summary())
        self.model = genai.GenerativeModel(
            model_name=config.GEMINI_MODEL,
            system_instruction=system,
        )

    async def score(self, job: Job) -> tuple[float, str]:
        job_text = (
            f"Title: {job.title}\n"
            f"Company: {job.company}\n"
            f"Location: {job.location}\n\n"
            f"Description:\n{job.description[:3500]}"
        )

        try:
            response = await self.model.generate_content_async(job_text)
            raw = response.text.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1].lstrip("json").strip().rstrip("```")
            data = json.loads(raw)
            return float(data["score"]), data.get("reason", "")
        except Exception as exc:
            logger.error(f"Job scoring error: {exc}")
            return 0.0, "scoring error"
