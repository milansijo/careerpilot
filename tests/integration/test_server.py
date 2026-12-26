"""API tests: run the real server with only the Gemini runner stubbed."""

import asyncio
import json
from types import SimpleNamespace

import fitz
import google.adk.runners
import pytest
from fastapi.testclient import TestClient
from google.genai import errors

from app import server
from app.agent import resume_analyzer, root_agent
from app.courses import COURSES
from app.web_agent import web_pipeline

PLAN = {
    "requirement": "Data analysts need no licence.",
    "have": ["Python"],
    "learn": [
        {"skill": "SQL", "why": "Analysts use it daily.", "week": 1},
        {"skill": "Statistics", "why": "It backs up claims.", "week": 20},
    ],
    "weeks": [
        {
            "title": f"Title {n}",
            "goal": "Goal",
            "level": level,
            "resources": [{"id": "sqlbolt", "use": "Do lessons 1 to 6"}],
            "tasks": [
                {"text": "One", "resource": "kaggle-datasets"},
                {"text": "Two", "resource": ""},
                {"text": "Three", "resource": "https://evil.example"},
            ],
        }
        for n, level in enumerate(["beginner"] * 3 + ["intermediate"] * 3 + ["advanced"] * 2, 1)
    ],
    "final_week": {
        "title": "Build the project",
        "goal": "Goal",
        "level": "advanced",
        "resources": [{"id": "kaggle-datasets", "use": "Pick your data"}],
        "tasks": [{"text": "Plan it", "resource": ""}, {"text": "Build it", "resource": ""}],
    },
    "capstone": {
        "title": "Project",
        "brief": "Brief",
        "proves": ["SQL"],
        "resources": [{"id": "kaggle-datasets", "use": "Pick your data"}],
    },
}
AGENTS = ["resume_analyzer", "skill_gap", "course_recommender", "roadmap_generator"]


def _event(author, *texts):
    return SimpleNamespace(
        author=author,
        content=SimpleNamespace(
            parts=[SimpleNamespace(text=t, thought=None) for t in texts]
        ),
        is_final_response=lambda: True,
    )


@pytest.fixture
def pipeline(monkeypatch):
    """Controls what the stubbed agents return, and records what they receive."""
    fake = SimpleNamespace(
        verdict=("VALID",),
        events=[
            *(_event(a, "notes") for a in AGENTS),
            _event("plan_writer", json.dumps(PLAN)),
        ],
        error=None,
        delay=0,
        prompts=[],
        cancelled=False,
    )

    class StubRunner:
        def __init__(self, agent, app_name):
            self.agent = agent
            self.session_service = self

        async def create_session(self, **kwargs):
            return SimpleNamespace(id="session")

        async def run_async(self, new_message, **kwargs):
            fake.prompts.append(new_message.parts[0].text)
            if self.agent.name == "validator_agent":
                yield _event("validator_agent", *fake.verdict)
                return
            try:
                await asyncio.sleep(fake.delay)
            except asyncio.CancelledError:
                fake.cancelled = True
                raise
            if fake.error:
                raise fake.error
            for event in fake.events:
                yield event

    monkeypatch.setattr(google.adk.runners, "InMemoryRunner", StubRunner)
    return fake


def pdf(text="Knows Python and SQL"):
    doc = fitz.open()
    doc.new_page().insert_text((50, 50), text)
    return doc.tobytes()


def post(resume=None, job="data analyst", headers=None):
    files = {"resume": ("cv.pdf", pdf() if resume is None else resume)}
    client = TestClient(server.api)
    return client.post("/api/plans", files=files, data={"job": job}, headers=headers)


def messages(response):
    assert response.status_code == 200, response.text
    return [json.loads(line) for line in response.text.splitlines()]


# --- A plan ----------------------------------------------------------------


def test_reports_each_step_then_the_plan(pipeline):
    *steps, last = messages(post())
    assert steps == [{"step": n} for n in range(6)]
    assert last["plan"]["job"] == "data analyst"
    weeks = last["plan"]["weeks"]
    assert [w["title"] for w in weeks] == [
        *(f"Title {n}" for n in range(1, 9)),
        "Build the project",
    ]
    assert [w["level"] for w in weeks][::7] == ["beginner", "advanced"]


def test_joins_a_plan_that_arrives_in_parts(pipeline):
    text = json.dumps(PLAN)
    pipeline.events = [_event("plan_writer", text[:50], text[50:])]
    assert "plan" in messages(post())[-1]


def test_skills_only_point_to_weeks_that_exist(pipeline):
    learn = messages(post())[-1]["plan"]["learn"]
    assert [skill["week"] for skill in learn] == [1, 9]


def test_links_come_from_the_checked_list_and_not_from_the_ai(pipeline):
    plan = messages(post())[-1]["plan"]
    sqlbolt = COURSES["sqlbolt"]
    assert plan["weeks"][0]["resources"] == [
        {"name": sqlbolt.name, "by": sqlbolt.by, "url": sqlbolt.url, "use": "Do lessons 1 to 6"}
    ]
    links = [task["link"] for task in plan["weeks"][0]["tasks"]]
    datasets = COURSES["kaggle-datasets"]
    main_course = {"name": sqlbolt.name, "by": sqlbolt.by, "url": sqlbolt.url}
    assert links == [
        {"name": datasets.name, "by": datasets.by, "url": datasets.url},
        main_course,
        main_course,
    ]
    assert plan["capstone"]["resources"][0]["url"] == datasets.url
    assert "evil.example" not in json.dumps(plan)


def test_the_final_project_is_always_the_last_week(pipeline):
    plan = messages(post())[-1]["plan"]
    assert len(plan["weeks"]) == len(PLAN["weeks"]) + 1
    assert plan["weeks"][-1]["title"] == "Build the project"
    assert "final_week" not in plan


def test_weeks_go_from_beginner_to_advanced(pipeline):
    plan = json.loads(json.dumps(PLAN))
    # A beginner week that the AI put last, and the skill that it teaches
    plan["weeks"].append(plan["weeks"].pop(1))
    plan["learn"] = [
        {"skill": "Excel", "why": "Why", "week": 8},
        {"skill": "SQL", "why": "Why", "week": 3},
    ]
    pipeline.events = [_event("plan_writer", json.dumps(plan))]
    result = messages(post())[-1]["plan"]
    order = ["beginner", "intermediate", "advanced"]
    levels = [order.index(week["level"]) for week in result["weeks"]]
    assert levels == sorted(levels)
    titles = [week["title"] for week in result["weeks"]]
    assert titles[:4] == ["Title 1", "Title 3", "Title 2", "Title 4"]
    # The skills still point to the weeks that teach them, and are in that order
    assert [(s["skill"], titles[s["week"] - 1]) for s in result["learn"]] == [
        ("Excel", "Title 2"),
        ("SQL", "Title 4"),
    ]


def test_names_are_written_correctly(pipeline):
    plan = json.loads(json.dumps(PLAN))
    plan["weeks"][0]["title"] = "Query sql from python with github"
    plan["weeks"][0]["tasks"][0]["text"] = "Explain an a/b test and the rest to a sqlite user"
    plan["learn"][0]["skill"] = "pytorch"
    pipeline.events = [_event("plan_writer", json.dumps(plan))]
    result = messages(post())[-1]["plan"]
    assert result["weeks"][0]["title"] == "Query SQL from Python with GitHub"
    assert result["weeks"][0]["tasks"][0]["text"] == "Explain an A/B test and the rest to a sqlite user"
    assert result["learn"][0]["skill"] == "PyTorch"


def test_every_task_and_the_project_have_a_link(pipeline):
    plan = json.loads(json.dumps(PLAN))
    plan["capstone"]["resources"] = []
    pipeline.events = [_event("plan_writer", json.dumps(plan))]
    result = messages(post())[-1]["plan"]
    links = [task["link"] for week in result["weeks"] for task in week["tasks"]]
    assert all(links)
    # Without a link of its own, a task gets its week's main course
    assert links[1]["name"] == result["weeks"][0]["resources"][0]["name"]
    assert result["capstone"]["resources"] == result["weeks"][-1]["resources"]


def test_says_when_a_job_needs_a_licence(pipeline):
    assert messages(post())[-1]["plan"]["requirement"] == PLAN["requirement"]


def test_a_week_without_a_known_course_is_an_error(pipeline):
    plan = json.loads(json.dumps(PLAN))
    plan["weeks"][2]["resources"] = [{"id": "made-up-by-the-ai", "use": "Read it"}]
    pipeline.events = [_event("plan_writer", json.dumps(plan))]
    assert "try again" in messages(post())[-1]["error"].lower()


def test_the_choosing_agents_see_the_whole_list():
    agents = {a.name: a for a in web_pipeline.sub_agents}
    for name in ("course_recommender", "plan_writer"):
        assert all(f"{id} |" in agents[name].instruction for id in COURSES)


def test_agents_get_the_resume_text_and_no_file_access(pipeline):
    messages(post(pdf("Knows Fortran")))
    assert "Knows Fortran" in pipeline.prompts[-1]
    assert not any(getattr(a, "tools", None) for a in web_pipeline.sub_agents)


def test_the_streamlit_pipeline_is_unchanged():
    assert [a.name for a in root_agent.sub_agents] == [*AGENTS, "planner_summarizer"]
    assert resume_analyzer.tools and resume_analyzer.parent_agent is root_agent


# --- Without a resume -------------------------------------------------------


def post_beginner(**data):
    return TestClient(server.api).post(
        "/api/plans", data={"job": "data analyst", "beginner": "true", **data}
    )


def test_a_complete_beginner_needs_no_resume(pipeline):
    plan = messages(post_beginner())[-1]["plan"]
    assert plan["beginner"] is True
    assert "complete beginner" in pipeline.prompts[-1]
    assert "<resume>" not in pipeline.prompts[-1]
    # Even if the AI claims otherwise, a beginner starts from zero
    assert PLAN["have"] and plan["have"] == []


def test_a_plan_from_a_resume_is_not_a_beginner_plan(pipeline):
    plan = messages(post())[-1]["plan"]
    assert plan["beginner"] is False
    assert plan["have"] == PLAN["have"]
    assert "complete beginner" not in pipeline.prompts[-1]


def test_a_missing_resume_is_not_taken_for_a_beginner(pipeline):
    response = post_beginner(beginner="")
    assert response.status_code == 422
    assert "resume" in response.json()["detail"]
    assert not pipeline.prompts


# --- Refused before any AI call --------------------------------------------


@pytest.mark.parametrize(
    ("kwargs", "status", "message"),
    [
        ({"resume": b"PK a Word file"}, 422, "PDF"),
        ({"resume": b"%PDF-1.4 broken"}, 422, "PDF"),
        ({"resume": pdf("")}, 422, "text"),
        ({"job": "  "}, 422, "job"),
        ({"job": "x" * 200}, 422, "job"),
        ({"headers": {"Sec-Fetch-Site": "cross-site"}}, 403, ""),
    ],
    ids=["not-pdf", "broken-pdf", "scan", "no-job", "long-job", "other-website"],
)
def test_bad_requests_are_refused(pipeline, kwargs, status, message):
    response = post(**kwargs)
    assert response.status_code == status
    assert message in response.json()["detail"]
    assert not pipeline.prompts


def test_large_uploads_are_refused(pipeline, monkeypatch):
    monkeypatch.setattr(server, "MAX_UPLOAD_BYTES", 100)
    assert post().status_code == 413
    assert not pipeline.prompts


# --- Failures while the agents work ----------------------------------------


def test_split_invalid_verdict_stops_the_run(pipeline):
    pipeline.verdict = ("INV", "ALID")
    assert "data analyst" in messages(post())[-1]["error"]
    assert len(pipeline.prompts) == 1


@pytest.mark.parametrize("text", ["", "not json", '{"have": []}'])
def test_unusable_plan_is_an_error(pipeline, text):
    pipeline.events = [_event("plan_writer", text)]
    assert "try again" in messages(post())[-1]["error"].lower()


@pytest.mark.parametrize("code", [429, 503])
def test_busy_service_is_explained(pipeline, code):
    pipeline.error = errors.APIError(code, {"error": {"message": "SECRET"}})
    error = messages(post())[-1]["error"]
    assert "busy" in error and "SECRET" not in error


def test_the_daily_limit_is_explained(pipeline):
    pipeline.error = errors.APIError(
        429,
        {
            "error": {
                "message": "SECRET",
                "details": [
                    {"violations": [{"quotaId": "GenerateRequestsPerDay-FreeTier"}]},
                    {"retryDelay": "46648s"},
                ],
            }
        },
    )
    error = messages(post())[-1]["error"]
    assert "about 13 hours" in error and "SECRET" not in error


def test_unexpected_errors_are_not_leaked(pipeline):
    pipeline.error = RuntimeError("SECRET")
    error = messages(post())[-1]["error"]
    assert error and "SECRET" not in error


def test_slow_run_is_stopped(pipeline, monkeypatch):
    monkeypatch.setattr(server, "RUN_TIMEOUT_SECONDS", 0.1)
    pipeline.delay = 30
    assert "too long" in messages(post())[-1]["error"]
    assert pipeline.cancelled


def test_leaving_the_page_stops_the_agents(pipeline):
    pipeline.delay = 30

    async def leave():
        stream = server.plan_messages("resume", "data analyst")
        assert json.loads(await anext(stream)) == {"step": 0}
        assert json.loads(await anext(stream)) == {"step": 1}
        await asyncio.sleep(0.05)
        await stream.aclose()

    asyncio.run(leave())
    assert pipeline.cancelled
