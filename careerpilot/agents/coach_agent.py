"""Gap-Coach agent.

Job: zoom out. Instead of looking at one application, it looks at the gaps that
keep showing up across ALL the jobs you've run through CareerPilot, and suggests
what to actually learn or build next to become more competitive.
"""

from collections import Counter

from ..llm import chat_json

COACH_SYSTEM = (
    "You are a warm, practical career mentor for a student. Given the skill gaps "
    "that keep appearing across the jobs they want, you suggest a focused, "
    "encouraging plan - specific skills to learn and small projects to build. "
    "You are realistic and motivating, never overwhelming."
)


class GapCoachAgent:
    def run(self, gaps: list) -> dict:
        if not gaps:
            return {
                "recurring_themes": [],
                "skills_to_learn": [],
                "project_ideas": [],
                "encouragement": "Run a few applications first, then I can spot "
                                 "the patterns in what employers are asking for.",
            }

        # Count which gaps show up most - the model gets the ranked picture.
        common = Counter(g.strip().lower() for g in gaps).most_common(12)
        ranked = "\n".join(f"- {g} (seen {n}x)" for g, n in common)

        prompt = (
            f"Here are the skill gaps that keep coming up across the jobs this "
            f"student is applying to:\n{ranked}\n\n"
            "Give them a focused plan. Return JSON with keys:\n"
            '  "recurring_themes": array of strings (the big patterns),\n'
            '  "skills_to_learn": array of objects {"skill": str, "why": str},\n'
            '  "project_ideas": array of objects {"idea": str, "builds": str},\n'
            '  "encouragement": string (a short, genuine motivating note).'
        )
        data = chat_json(COACH_SYSTEM, prompt, max_tokens=1400)
        return {
            "recurring_themes": data.get("recurring_themes") or [],
            "skills_to_learn": data.get("skills_to_learn") or [],
            "project_ideas": data.get("project_ideas") or [],
            "encouragement": data.get("encouragement", ""),
        }
