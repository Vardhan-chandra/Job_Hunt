import google.generativeai as genai
from models import Job, UserProfile
from utils.logger import logger

_SYSTEM_TEMPLATE = """You are an expert cover letter writer who crafts concise, compelling letters.

Candidate Profile:
{profile_summary}

Guidelines:
- 3 tight paragraphs, professional tone
- Paragraph 1: enthusiasm for the role + strongest relevant highlight
- Paragraph 2: two concrete examples of relevant experience/projects
- Paragraph 3: forward-looking close with a call to action
- Start with "Dear Hiring Manager," (no address block, no date)
- Max 300 words — be specific, avoid generic filler phrases
- Tailor to the exact job title and company name"""


class CoverLetterGenerator:
    def __init__(self, config, profile: UserProfile):
        genai.configure(api_key=config.GEMINI_API_KEY)
        system = _SYSTEM_TEMPLATE.format(profile_summary=profile.to_summary())
        self.model = genai.GenerativeModel(
            model_name=config.GEMINI_MODEL,
            system_instruction=system,
        )

    async def generate(self, job: Job) -> str:
        job_context = (
            f"Job Title: {job.title}\n"
            f"Company: {job.company}\n"
            f"Location: {job.location}\n\n"
            f"Job Description (excerpt):\n{job.description[:2500]}"
        )

        try:
            full_text = ""
            async for chunk in await self.model.generate_content_async(
                f"Write a cover letter for this position:\n\n{job_context}",
                stream=True,
            ):
                if chunk.text:
                    full_text += chunk.text
            return full_text.strip()
        except Exception as exc:
            logger.error(f"Cover letter generation error: {exc}")
            return ""
