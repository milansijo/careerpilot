"""API for the React page.

Start it with: uv run uvicorn app.server:api --port 8000
"""

import asyncio
import json
import logging
import os
import re
from collections.abc import AsyncIterator, Callable

import fitz  # PyMuPDF
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from google.adk import runners
from google.genai import types
from pydantic import ValidationError
from starlette.datastructures import UploadFile
from starlette.staticfiles import StaticFiles

from app.agent import validator_agent
from app.courses import find_course
from app.web_agent import CareerPlan, Resource, web_pipeline

logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_RESUME_CHARS = 40_000
MAX_JOB_CHARS = 80
# Upper limit for one whole run (validation + all agents)
RUN_TIMEOUT_SECONDS = float(os.environ.get("CAREERPILOT_TIMEOUT_SECONDS", "180"))

# The page shows one step per agent, in this order
STEPS = [validator_agent.name, *(agent.name for agent in web_pipeline.sub_agents)]

LEVELS = ["beginner", "intermediate", "advanced"]

# Names that the AI often writes in lower case, although it is told not to
NAMES = {
    name.lower(): name
    for name in (
        "Python JavaScript TypeScript HTML CSS SQL NoSQL PostgreSQL MySQL MongoDB Redis "
        "Excel Tableau NumPy TensorFlow PyTorch FastAPI Docker Kubernetes "
        "Terraform Linux GitHub AWS Azure Kafka MLflow Figma API APIs GraphQL "
        "JSON CSV PDF ETL CI/CD A/B WCAG UX UI CTEs DAX DevOps DOM"
    ).split()
}
NAME = re.compile(rf"(?<![\w./-])({'|'.join(map(re.escape, NAMES))})(?![\w/-]|\.\w)")

api = FastAPI(title="CareerPilot AI", docs_url=None, redoc_url=None, openapi_url=None)


class PlanError(Exception):
    """A problem that can be explained to the user."""


def read_resume(data: bytes) -> str:
    """Return the text of a PDF resume."""
    if b"%PDF-" not in data[:1024]:
        raise PlanError("That file isn't a PDF. Save your resume as a PDF and add it again.")
    try:
        with fitz.open(stream=data, filetype="pdf") as doc:
            text = "\n".join(page.get_text() for page in doc).strip()
    except Exception as e:
        raise PlanError("That PDF couldn't be opened. It may be damaged or need a password. Export it again and retry.") from e
    if not text:
        raise PlanError("No text was found in that PDF. It may be a scan or a photo. Export your resume from the app you wrote it in.")
    return text[:MAX_RESUME_CHARS]


async def run(agent, prompt: str) -> AsyncIterator[tuple[str, str, bool]]:
    """Run an agent and yield (author, text, whether that author is finished)."""
    runner = runners.InMemoryRunner(agent=agent, app_name="app")
    session = await runner.session_service.create_session(app_name="app", user_id="web")
    message = types.Content(role="user", parts=[types.Part(text=prompt)])
    async for event in runner.run_async(
        user_id="web", session_id=session.id, new_message=message
    ):
        parts = (event.content and event.content.parts) or []
        # Gemini may split one reply into several parts
        text = "".join(p.text for p in parts if p.text and not p.thought)
        yield event.author, text, event.is_final_response()


def course_link(course_id: str) -> dict | None:
    course = find_course(course_id)
    return course and {"name": course.name, "by": course.by, "url": course.url}


def with_links(resources: list[Resource]) -> list[dict]:
    links = [(course_link(resource.id), resource.use) for resource in resources]
    return [{**link, "use": fix_names(use)} for link, use in links if link]


def fix_names(value):
    """Correct the spelling of names in every text of a plan."""
    if isinstance(value, str):
        return NAME.sub(lambda match: NAMES[match[0]], value)
    if isinstance(value, list):
        return [fix_names(item) for item in value]
    if isinstance(value, dict):
        return {key: fix_names(item) for key, item in value.items()}
    return value


def finish_plan(plan: CareerPlan, job: str, beginner: bool = False) -> dict:
    """Replace the course ids that the AI chose with real links from the course list."""
    # The AI sometimes puts a beginner week after harder ones
    order = sorted(range(len(plan.weeks)), key=lambda i: LEVELS.index(plan.weeks[i].level))
    weeks = [*(plan.weeks[i] for i in order), plan.final_week]
    result = {
        "job": job,
        "beginner": beginner,
        **fix_names(plan.model_dump(exclude={"final_week"})),
        "weeks": [fix_names(week.model_dump(exclude={"resources", "tasks"})) for week in weeks],
    }
    if beginner:
        result["have"] = []
    for skill in result["learn"]:
        old = min(max(skill["week"], 1), len(weeks)) - 1
        skill["week"] = (order.index(old) if old < len(order) else old) + 1
    result["learn"].sort(key=lambda skill: skill["week"])
    for week, chosen in zip(result["weeks"], weeks, strict=True):
        week["resources"] = with_links(chosen.resources)
        if not week["resources"]:
            raise PlanError("The AI returned an incomplete plan. Try again.")
        main_course = {key: week["resources"][0][key] for key in ("name", "by", "url")}
        week["tasks"] = [
            {"text": fix_names(task.text), "link": course_link(task.resource) or main_course}
            for task in chosen.tasks
        ]
    result["capstone"]["resources"] = (
        with_links(plan.capstone.resources) or result["weeks"][-1]["resources"]
    )
    return result


async def create_plan(
    resume: str | None, job: str, show_step: Callable[[int], None]
) -> dict:
    """Run the agents. Without a resume, the plan is for a complete beginner."""
    show_step(0)
    verdict = ""
    question = f"Is '{job}' a real and valid profession? Answer EXACTLY 'VALID' or 'INVALID'."
    async for _, text, _ in run(validator_agent, question):
        verdict += text
    if "INVALID" in verdict.upper():
        raise PlanError(f"No job called “{job}” was found. Check the spelling, or choose one from the list.")

    show_step(1)
    answer = ""
    if resume is None:
        prompt = (
            f"My target career is: {job}\n\n"
            f"I am a complete beginner. I have no resume, no experience, no projects and "
            f"no skills for this career, so my experience level is Beginner. Generate a "
            f"complete career plan for me that starts from zero."
        )
    else:
        prompt = (
            f"My target career is: {job}\n\n"
            f"Generate a complete personalized career plan for me from my resume:\n\n"
            f"<resume>\n{resume}\n</resume>"
        )
    async for author, text, finished in run(web_pipeline, prompt):
        if author == STEPS[-1]:
            answer += text
        elif finished and author in STEPS:
            show_step(STEPS.index(author) + 1)

    return finish_plan(CareerPlan.model_validate_json(answer), job, resume is None)


def explain(error: Exception) -> str:
    """Turn a failure into something the user can act on."""
    if isinstance(error, PlanError):
        return str(error)
    if isinstance(error, TimeoutError | asyncio.TimeoutError):
        return "This took too long, so it was stopped. The AI service is probably busy. Try again in a minute."
    if getattr(error, "code", None) in (429, 503):
        return "The AI service is busy or its request limit was reached. Try again in a minute."
    if isinstance(error, ValidationError):
        # Without the traceback, which would quote the user's plan
        logger.error("The plan did not match the schema (%d errors)", error.error_count())
        return "The AI returned an incomplete plan. Try again."
    logger.error("Creating a plan failed", exc_info=error)
    return "Something went wrong while creating your plan. Try again."


async def plan_messages(resume: str | None, job: str) -> AsyncIterator[str]:
    """Yield one JSON message per line: each step as it starts, then the plan or an error."""
    queue: asyncio.Queue[dict] = asyncio.Queue()

    async def work() -> None:
        try:
            plan = await asyncio.wait_for(
                create_plan(resume, job, lambda n: queue.put_nowait({"step": n})),
                RUN_TIMEOUT_SECONDS,
            )
            queue.put_nowait({"plan": plan})
        except Exception as e:
            queue.put_nowait({"error": explain(e)})

    task = asyncio.create_task(work())
    try:
        while True:
            message = await queue.get()
            yield json.dumps(message) + "\n"
            if "step" not in message:
                return
    finally:
        # Also reached when the user leaves the page or presses Stop
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@api.post("/api/plans")
async def post_plan(request: Request) -> StreamingResponse:
    # Other websites must not be able to use up the AI quota through a visitor
    if request.headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
        raise HTTPException(403, "Requests from other websites aren't allowed.")
    # Check before reading the body, so that large uploads are never stored
    length = request.headers.get("content-length", "")
    if not length.isdigit():
        raise HTTPException(411, "The upload has no size.")
    if int(length) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "That file is too large. Use a PDF under 10 MB.")

    async with request.form(max_files=1, max_fields=2) as form:
        job, upload = form.get("job"), form.get("resume")
        job = " ".join(job.split()) if isinstance(job, str) else ""
        if not 0 < len(job) <= MAX_JOB_CHARS:
            raise HTTPException(422, f"Enter a job of up to {MAX_JOB_CHARS} characters.")
        beginner = form.get("beginner") == "true"
        if not beginner and not isinstance(upload, UploadFile):
            raise HTTPException(422, "Add your resume as a PDF.")
        data = b"" if beginner else await upload.read()
    try:
        resume = None if beginner else await asyncio.to_thread(read_resume, data)
    except PlanError as e:
        raise HTTPException(422, str(e)) from e
    return StreamingResponse(
        plan_messages(resume, job), media_type="application/x-ndjson"
    )


frontend = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.isdir(frontend):
    api.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
