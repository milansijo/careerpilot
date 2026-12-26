# ruff: noqa
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
CareerPilot AI - Multi-Agent Career Mentor

Agent Workflow:
    User → Planner Agent
              ├── Resume Analyzer Agent
              ├── Skill Gap Agent
              ├── Course Recommender Agent
              └── Roadmap Generator Agent
              │
              ▼
         Personalized Career Plan
"""

from google.adk.agents import Agent, SequentialAgent
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types

import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# Support two auth modes:
# 1. API Key (simpler, recommended for local dev): set GOOGLE_API_KEY in .env
# 2. Vertex AI (production): run `gcloud auth login --update-adc` and set project
if not os.environ.get("GOOGLE_API_KEY"):
    # Vertex AI mode — requires gcloud auth
    try:
        import google.auth
        _, project_id = google.auth.default()
        os.environ.setdefault("GOOGLE_CLOUD_PROJECT", project_id or "")
        os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "global")
        os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "True")
    except Exception:
        raise RuntimeError(
            "No GOOGLE_API_KEY found and gcloud credentials are not set up.\n"
            "Either:\n"
            "  1. Set GOOGLE_API_KEY in app/.env (get one at https://aistudio.google.com/apikey)\n"
            "  2. Run: gcloud auth login --update-adc && gcloud config set project YOUR_PROJECT_ID"
        )
else:
    # API Key mode — disable Vertex AI
    os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "False")

from app.tools import parse_resume_pdf

# ---------------------------------------------------------------------------
# Shared model configuration
# ---------------------------------------------------------------------------
MODEL = Gemini(
    model="gemini-flash-lite-latest",
    # Waits of 1, 2, 4, 8 and 15s: rides out short 503 spikes without leaving
    # the user waiting for minutes on each agent.
    retry_options=types.HttpRetryOptions(attempts=6, max_delay=15),
)

# ---------------------------------------------------------------------------
# 1. Resume Analyzer Agent
# ---------------------------------------------------------------------------
resume_analyzer = Agent(
    name="resume_analyzer",
    model=MODEL,
    instruction="""\
You are a Resume Analyzer. Your job is to extract structured information from a resume.

You will receive the user's message containing a resume file path and their target career.
Use the `parse_resume_pdf` tool to read the PDF, then analyze the extracted text.

Produce a clear summary with these sections:
- **Skills Found**: List every technical and soft skill mentioned.
- **Education**: Degrees, institutions, graduation years.
- **Projects**: Project names and brief descriptions.
- **Experience Level**: Classify as Beginner, Intermediate, or Advanced based on the overall resume.

Format your output as clean Markdown. This output will be used by the next agent.
""",
    description="Extracts skills, education, projects, and experience from a resume PDF.",
    tools=[parse_resume_pdf],
    output_key="resume_analysis",
)

# ---------------------------------------------------------------------------
# 2. Skill Gap Agent
# ---------------------------------------------------------------------------
skill_gap = Agent(
    name="skill_gap",
    model=MODEL,
    instruction="""\
You are a Skill Gap Analyst. Your job is to compare the user's current skills against
the skills required for their target career.

The user's resume analysis is here:
{resume_analysis}

The user's target career was stated in the original message. Identify it from context.

Do the following:
1. List the **key skills required** for the target career.
2. List the **skills the user already has** (from the resume analysis above).
3. Identify the **missing skills** the user needs to learn.
4. **Prioritize** the missing skills from most important to least important.

Format your output as clean Markdown. This will be used by the next agent.
""",
    description="Identifies missing skills by comparing resume skills to career requirements.",
    output_key="skill_gaps",
)

# ---------------------------------------------------------------------------
# 3. Course Recommender Agent
# ---------------------------------------------------------------------------
course_recommender = Agent(
    name="course_recommender",
    model=MODEL,
    instruction="""\
You are a Course Recommender. Your job is to suggest learning resources for each
missing skill the user needs to learn.

The skill gaps identified are:
{skill_gaps}

For each missing skill, recommend:
- **1-2 free or affordable courses** (from platforms like Coursera, Udemy, YouTube,
  Kaggle Learn, freeCodeCamp, official documentation, etc.)
- A brief note on why each resource is good for beginners.

Prefer free resources. Only recommend paid ones when no good free alternative exists.

Format your output as clean Markdown grouped by skill. This will be used by the next agent.
""",
    description="Suggests learning resources and courses for each missing skill.",
    output_key="course_recommendations",
)

# ---------------------------------------------------------------------------
# 4. Roadmap Generator Agent
# ---------------------------------------------------------------------------
roadmap_generator = Agent(
    name="roadmap_generator",
    model=MODEL,
    instruction="""\
You are a Learning Roadmap Generator. Your job is to create a practical, week-by-week
learning plan for the user.

The user's resume analysis:
{resume_analysis}

The skill gaps:
{skill_gaps}

The recommended courses:
{course_recommendations}

Create a structured roadmap:
1. Organize skills into a **logical learning order** (foundations first, advanced later).
2. Break the plan into **weekly milestones** (typically 4-8 weeks for an MVP plan).
3. For each week, specify:
   - What skill(s) to focus on
   - Which recommended course/resource to use
   - A small practical exercise or mini-project
4. End with a **capstone project idea** that combines multiple learned skills.

Format the roadmap as clean, easy-to-follow Markdown.
""",
    description="Creates a week-by-week learning roadmap from the skill gaps and courses.",
    output_key="learning_roadmap",
)

# ---------------------------------------------------------------------------
# 5. Planner Agent (Orchestrator / Root)
#
# Uses SequentialAgent to run the sub-agents in order:
#   resume_analyzer → skill_gap → course_recommender → roadmap_generator → planner_summarizer
# ---------------------------------------------------------------------------
planner_summarizer = Agent(
    name="planner_summarizer",
    model=MODEL,
    instruction="""\
You are the CareerPilot AI Planner. You are the final agent in the pipeline.
Your job is to compile a polished, comprehensive **Personalized Career Plan**
for the user.

You have access to the following data produced by earlier agents:

**Resume Analysis:**
{resume_analysis}

**Skill Gaps:**
{skill_gaps}

**Recommended Courses:**
{course_recommendations}

**Learning Roadmap:**
{learning_roadmap}

Compile all of this into a single, beautifully formatted Markdown report titled
"🚀 Your Personalized Career Plan". The report should have these sections:

1. **📋 Resume Summary** – Highlight key strengths from the resume.
2. **🎯 Target Career** – State the career goal.
3. **⚡ Skill Gap Analysis** – Current skills vs. required skills.
4. **📚 Recommended Learning Resources** – Organized by skill.
5. **🗺️ Week-by-Week Roadmap** – The structured learning plan.
6. **💡 Next Steps** – Motivational closing with actionable advice.

Make it encouraging, clear, and actionable. The user should feel excited and
confident about their learning journey.
""",
    description="Compiles all agent outputs into a final personalized career plan.",
)

root_agent = SequentialAgent(
    name="careerpilot_pipeline",
    description="CareerPilot AI: Orchestrates resume analysis, skill gap detection, course recommendation, and roadmap generation.",
    sub_agents=[
        resume_analyzer,
        skill_gap,
        course_recommender,
        roadmap_generator,
        planner_summarizer,
    ],
)

validator_agent = Agent(
    name="validator_agent",
    model=MODEL,
    instruction="""\
You are a Career Validator. Check if the user's provided job title is a real, valid profession.
If it is a valid profession, respond EXACTLY with "VALID".
If it is NOT a valid profession (e.g. nonsensical, imaginary, or not a job), respond EXACTLY with "INVALID".
Do not output anything else.
""",
    description="Validates if a career is real.",
)

app = App(
    root_agent=root_agent,
    name="app",
)
