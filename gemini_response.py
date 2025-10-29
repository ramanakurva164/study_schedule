import os
import textwrap
from dotenv import load_dotenv
import google.generativeai as genai

# Load API key
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    raise EnvironmentError("Set GEMINI_API_KEY in your .env file")

# Configure Gemini
genai.configure(api_key=API_KEY)


def _build_prompt(syllabus_text: str, days: int, hours_per_day: float) -> str:
    """
    Build a clean prompt for Gemini to generate a structured study plan in JSON.
    """
    total_hours = days * hours_per_day

    prompt = f"""
You are an expert study planner AI that creates compact, practical study timetables.

Given the syllabus (below), and the study window of {days} days with {hours_per_day} hours available per day,
generate a DAY-WISE study plan that fits into the total available study time ({total_hours} hours).

REQUIREMENTS:
- Output must be **valid JSON only**, no extra commentary.
- Top-level JSON keys: "plan" and "summary".
- "plan" is an array of day objects (exactly {days} items or fewer if recommended), each object:
    - "day": integer (1..{days})
    - "topic": short topic title
    - "hours": number (hours to spend that day)
    - "focus": "High" | "Medium" | "Low"
    - "resources": array of short resource strings (title + real URL)
- "summary" should be a short text with which topics need extra focus and suggestions.

Important:
- Allocate time proportional to topic importance and difficulty.
- If a big topic needs multiple days, split it across consecutive days.
- Ensure the total "hours" ≈ {total_hours}.
- Each day should have 1–3 credible, real-world learning resources.

For resources, use **real, high-quality references** from:
- "https://www.geeksforgeeks.org/"
- "https://huggingface.co/docs/"
- "https://www.tensorflow.org/"
- "https://pytorch.org/tutorials/"
- "https://arxiv.org/"
- "https://www.kaggle.com/"
- "https://www.coursera.org/"

Syllabus:
\"\"\"{syllabus_text}\"\"\"

Return ONLY valid JSON in this format:
{{
  "plan": [
    {{
      "day": 1,
      "topic": "Introduction to AI",
      "hours": 2,
      "focus": "Medium",
      "resources": [
        "GeeksforGeeks - Introduction to AI: https://www.geeksforgeeks.org/introduction-to-artificial-intelligence/",
        "Coursera - AI For Everyone: https://www.coursera.org/learn/ai-for-everyone"
      ]
    }}
  ],
  "summary": "Focus more on Machine Learning and RAG concepts."
}}
"""
    return textwrap.shorten(prompt, width=29000, placeholder="...")


def generate_study_plan_json(syllabus_text: str, days: int, hours_per_day: float):
    """
    Calls Gemini and returns the raw JSON output as text.
    """
    prompt = _build_prompt(syllabus_text, days, hours_per_day)
    model_name = "gemini-2.0-flash"

    try:
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(
            prompt,
            generation_config={
                "max_output_tokens": 5000,
                "temperature": 0.15
            }
        )

        # Safely extract text
        if hasattr(response, "text") and response.text:
            return response.text.strip()
        elif hasattr(response, "candidates") and response.candidates:
            return response.candidates[0].content.parts[0].text.strip()
        else:
            return str(response).strip()

    except Exception as e:
        raise RuntimeError(f"Gemini API call failed: {e}")
