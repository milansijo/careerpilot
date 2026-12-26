"""UI tests: run the real Streamlit script with only the Gemini runner stubbed."""

import asyncio
import http.server
import io
import re
import threading
from types import SimpleNamespace

import fitz
import google.adk.runners
import pytest
from google.genai import errors
from PIL import Image
from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest
from xhtml2pdf import pisa


def _event(author, *texts):
    parts = [SimpleNamespace(text=t, thought=None) for t in texts]
    return SimpleNamespace(
        author=author,
        content=SimpleNamespace(parts=parts),
        is_final_response=lambda: True,
    )


@pytest.fixture
def pipeline(monkeypatch):
    """Controls what the stubbed agents return: set events, error or delay."""
    fake = SimpleNamespace(
        verdict=("VALID",), events=[], error=None, delay=0, validator_delay=0
    )

    class StubRunner:
        def __init__(self, agent, app_name):
            self.agent = agent
            self.session_service = self

        async def create_session(self, **kwargs):
            return SimpleNamespace(id="session")

        async def run_async(self, **kwargs):
            if self.agent.name == "validator_agent":
                await asyncio.sleep(fake.validator_delay)
                yield _event("validator_agent", *fake.verdict)
                return
            await asyncio.sleep(fake.delay)
            if fake.error:
                raise fake.error
            for event in fake.events:
                yield event

    monkeypatch.setattr(google.adk.runners, "InMemoryRunner", StubRunner)
    return fake


@pytest.fixture
def pdfs(monkeypatch):
    """Collects the PDFs the app really renders."""
    rendered = []
    create_pdf = pisa.CreatePDF

    def spy(src, dest, **kwargs):
        status = create_pdf(src, dest=dest, **kwargs)
        rendered.append(dest.getvalue())
        return status

    monkeypatch.setattr(pisa, "CreatePDF", spy)
    return rendered


@pytest.fixture
def app():
    doc = fitz.open()
    doc.new_page().insert_text((50, 50), "Python, SQL")
    at = AppTest.from_file("../../streamlit_app.py", default_timeout=60).run()
    at.get("file_uploader")[0].upload("resume.pdf", doc.tobytes(), "application/pdf")
    at.selectbox[0].set_value("Data Analyst")
    return at


def generate(app):
    app.button[0].click().run()
    assert not app.exception
    return app


def shown(app):
    return "\n".join(e.value for e in [*app.title, *app.header, *app.markdown])


def pdf_text(pdf):
    return "".join(p.get_text() for p in fitz.open(stream=pdf, filetype="pdf"))


# --- Cut-off plans ---------------------------------------------------------


def test_plan_split_into_parts_is_shown_whole(app, pipeline):
    pipeline.events = [_event("planner_summarizer", "FIRST half, ", "SECOND half")]
    assert "FIRST half, SECOND half" in shown(generate(app))


def test_split_invalid_verdict_is_rejected(app, pipeline):
    pipeline.verdict = ("INV", "ALID")
    pipeline.events = [_event("planner_summarizer", "THE PLAN")]
    generate(app)
    assert "No similar job/career found" in app.error[0].value


# --- False success ---------------------------------------------------------


@pytest.mark.parametrize(
    "events",
    [
        [],
        [_event("planner_summarizer", "  ")],
        [_event("roadmap_generator", "ONLY A ROADMAP")],
    ],
    ids=["no-events", "blank-plan", "stopped-before-planner"],
)
def test_missing_plan_is_an_error_not_success(app, pipeline, events):
    pipeline.events = events
    generate(app)
    assert app.error and "empty" in app.error[0].value
    assert not app.get("download_button")


def test_old_plan_is_not_shown_after_a_failed_run(app, pipeline):
    pipeline.events = [_event("planner_summarizer", "OLD PLAN")]
    assert "OLD PLAN" in shown(generate(app))
    pipeline.events = []
    assert "OLD PLAN" not in shown(generate(app))


# --- Long waits ------------------------------------------------------------


def test_retry_backoff_per_call_is_at_most_a_minute():
    from app.agent import MODEL

    retry = MODEL.retry_options
    assert retry.max_delay, "SDK default lets a single wait reach 60s"
    waits = [min(2**n, retry.max_delay) + 1 for n in range(retry.attempts - 1)]
    assert sum(waits) <= 60


@pytest.mark.parametrize("stage", ["delay", "validator_delay"])
def test_slow_run_stops_at_the_time_limit(app, pipeline, monkeypatch, stage):
    monkeypatch.setenv("CAREERPILOT_TIMEOUT_SECONDS", "1")
    setattr(pipeline, stage, 5)
    pipeline.events = [_event("planner_summarizer", "TOO LATE")]
    generate(app)
    assert app.error and "too long" in app.error[0].value
    assert "TOO LATE" not in shown(app)


@pytest.mark.parametrize("code", [429, 503])
def test_busy_model_is_explained_without_login_advice(app, pipeline, code):
    pipeline.error = errors.APIError(code, {"error": {"message": "overloaded"}})
    generate(app)
    assert "busy" in app.error[0].value
    assert not app.info


def test_the_daily_limit_is_explained(app, pipeline):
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
    generate(app)
    assert "about 13 hours" in app.error[0].value
    assert "SECRET" not in app.error[0].value


def test_expected_wait_is_shown(app):
    assert any("about a minute" in c.value for c in app.caption)


# --- PDF export must not load anything -------------------------------------


@pytest.fixture
def hits():
    paths = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            paths.append(self.path)
            self.send_error(404)

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    paths_and_url = SimpleNamespace(
        paths=paths, url=f"http://127.0.0.1:{server.server_port}/x"
    )
    yield paths_and_url
    server.shutdown()
    server.server_close()


@pytest.mark.parametrize(
    "markup",
    [
        "![badge]({url})",
        "![badge][ref]\n\n[ref]: {url}",
        '<img src="{url}">',
        '<style>body {{ background-image: url("{url}"); }}</style>',
        '<link rel="stylesheet" href="{url}">',
        '<p style="background-image: url({url})">x</p>',
    ],
    ids=["image", "image-ref", "html-img", "style-tag", "link-tag", "inline-style"],
)
def test_pdf_makes_no_network_requests(app, pipeline, pdfs, hits, markup):
    plan = "PLAN TEXT\n\n" + markup.format(url=hits.url)
    pipeline.events = [_event("planner_summarizer", plan)]
    generate(app)
    assert "PLAN TEXT" in pdf_text(pdfs[-1])
    assert hits.paths == []


def test_pdf_does_not_embed_local_files(app, pipeline, pdfs, tmp_path):
    image = tmp_path / "private.png"
    Image.new("RGB", (40, 40), "red").save(image)
    plan = f'PLAN TEXT\n\n<img src="{image}">\n\n![x]({image.as_posix()})'
    pipeline.events = [_event("planner_summarizer", plan)]
    generate(app)
    doc = fitz.open(stream=io.BytesIO(pdfs[-1]), filetype="pdf")
    assert "PLAN TEXT" in doc[0].get_text()
    assert doc[0].get_images() == []


def test_pdf_keeps_normal_formatting(app, pipeline, pdfs):
    plan = (
        "# Title\n\n**bold** [docs](https://example.com)\n\n"
        "| Skill | Why |\n|---|---|\n| Docker | one<br>two |\n\n"
        "```\nprint('a < b')\n```\n"
    )
    pipeline.events = [_event("planner_summarizer", plan)]
    generate(app)
    text = pdf_text(pdfs[-1])
    for expected in ("Title", "bold", "docs", "Docker", "one", "two", "print('a < b')"):
        assert expected in text
    assert "<br" not in text and "**" not in text


# --- The web page must not load images either ------------------------------


@pytest.mark.parametrize(
    "markup",
    [
        "![badge](http://evil.test/x)",
        "!![badge](http://evil.test/x)",
        "![badge][ref]\n\n[ref]: http://evil.test/x",
        "[![badge](http://evil.test/x)](http://evil.test/y)",
    ],
    ids=["inline", "double-bang", "reference", "linked"],
)
def test_page_shows_plan_without_images(app, pipeline, markup):
    pipeline.events = [_event("planner_summarizer", f"PLAN TEXT\n\n{markup}")]
    page = shown(generate(app))
    assert "PLAN TEXT" in page and "badge" in page
    # Every Markdown image starts with "![", and Streamlit escapes raw HTML
    assert "![" not in page


# --- Interface -------------------------------------------------------------


def test_missing_inputs_are_each_explained():
    at = AppTest.from_file("../../streamlit_app.py", default_timeout=60).run()
    generate(at)
    messages = " ".join(e.value for e in at.error)
    assert "resume" in messages and "job" in messages


def test_progress_names_the_step_that_is_running(app, pipeline, monkeypatch):
    running = []
    html = DeltaGenerator.html

    def spy(self, body, **kwargs):
        running.extend(re.findall(r'aria-current="step">([^<]+)', str(body)))
        return html(self, body, **kwargs)

    monkeypatch.setattr(DeltaGenerator, "html", spy)
    agents = ["resume_analyzer", "skill_gap", "course_recommender"]
    agents += ["roadmap_generator", "planner_summarizer"]
    pipeline.events = [_event(name, "text") for name in agents]
    generate(app)
    assert running == [
        "Check the job",
        "Read your resume",
        "Find your skill gaps",
        "Choose courses",
        "Plan your weeks",
        "Write your plan",
    ]


def test_plan_is_split_into_titled_sections(app, pipeline):
    plan = (
        "# 🚀 Your Personalized Career Plan\n\nWelcome!\n\n"
        "## 📋 1. Resume Summary\n\nKnows SQL\n\n```\n## not a heading\n```\n\n"
        "## **5-year outlook**\n\n### Detail\n\nMore"
    )
    pipeline.events = [_event("planner_summarizer", plan)]
    generate(app)
    assert [t.value for t in app.title] == ["Data Analyst plan"]
    assert [h.value for h in app.header] == ["Resume Summary", "5-year outlook"]
    body = "\n".join(m.value for m in app.markdown)
    for expected in ("Welcome!", "Knows SQL", "## not a heading", "### Detail", "More"):
        assert expected in body


def test_dividers_between_sections_are_dropped(app, pipeline):
    plan = "# Plan\n\n---\n\n## A\n\none\n\n---\n\nstill one\n\n---\n\n## B\n\ntwo"
    pipeline.events = [_event("planner_summarizer", plan)]
    generate(app)
    assert [m.value for m in app.markdown] == ["one\n\n---\n\nstill one", "two"]


def test_plan_without_sections_is_shown_whole(app, pipeline):
    pipeline.events = [_event("planner_summarizer", "# Only title\n\nJust text")]
    generate(app)
    assert "Only title" in shown(app) and "Just text" in shown(app)


def test_section_titles_cannot_inject_html(app, pipeline, monkeypatch):
    bodies = []
    html = DeltaGenerator.html
    monkeypatch.setattr(
        DeltaGenerator,
        "html",
        lambda self, body, **kw: (bodies.append(str(body)), html(self, body, **kw))[1],
    )
    plan = "## A <img src=http://evil.test/x>\n\none\n\n## B\n\ntwo"
    pipeline.events = [_event("planner_summarizer", plan)]
    generate(app)
    assert any("&lt;img" in b for b in bodies)
    assert not any("<img" in b for b in bodies)


def test_plan_stays_when_the_job_is_changed_afterwards(app, pipeline):
    pipeline.events = [_event("planner_summarizer", "THE PLAN")]
    generate(app)
    app.selectbox[0].set_value("Web Developer").run()
    assert "THE PLAN" in shown(app)
    assert app.title[0].value == "Data Analyst plan"


# --- PDF appearance --------------------------------------------------------


def render_pdf(app, pipeline, pdfs, plan):
    """Return the text runs of the exported PDF as (text, font, x, y)."""
    pipeline.events = [_event("planner_summarizer", plan)]
    generate(app)
    runs = []
    for number, page in enumerate(fitz.open(stream=pdfs[-1], filetype="pdf")):
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    x, y = span["origin"]
                    runs.append((span["text"], span["font"], x, y + number * 10_000))
    return runs


def position(runs, text):
    return next((x, y) for t, _, x, y in runs if text in t)


def test_pdf_has_the_same_title_and_sections_as_the_page(app, pipeline, pdfs):
    plan = "# 🚀 Your Plan\n\n---\n\n## 📋 1. Summary\n\none\n\n---\n\n## 🎯 2. Goal\n\ntwo"
    render_pdf(app, pipeline, pdfs, plan)
    lines = [line.strip() for line in pdf_text(pdfs[-1]).splitlines()]
    # The page footer comes first in the PDF's reading order
    assert lines[1:6] == ["Data Analyst plan", "Summary", "one", "Goal", "two"]


def test_pdf_shows_page_numbers(app, pipeline, pdfs):
    render_pdf(app, pipeline, pdfs, "\n\n".join(f"Paragraph {i}" for i in range(80)))
    pages = fitz.open(stream=pdfs[-1], filetype="pdf")
    assert len(pages) > 1
    for number, page in enumerate(pages, 1):
        assert f"page {number} of {len(pages)}" in page.get_text()


def test_pdf_drops_emoji_without_leaving_boxes(app, pipeline, pdfs):
    render_pdf(app, pipeline, pdfs, "Go 🚀 now 👩🏽‍💻 with 1️⃣ goal 🗺️")
    assert "Go now with 1 goal" in " ".join(pdf_text(pdfs[-1]).split())


def test_pdf_keeps_ticks_and_crosses(app, pipeline, pdfs):
    plan = "| Skill | Have |\n|---|---|\n| SQL | ✅ |\n| Python | ❌ |"
    runs = render_pdf(app, pipeline, pdfs, plan)
    symbols = [t for t, font, _, _ in runs if "Dingbats" in font]
    assert len(symbols) == 2 and symbols[0] != symbols[1]


def test_pdf_replaces_letters_the_font_lacks(app, pipeline, pdfs):
    render_pdf(app, pipeline, pdfs, "Łukasz Kőszegi, café, step‑by‑step, x ≥ 2, Иван")
    text = pdf_text(pdfs[-1])
    assert "Lukasz Koszegi, café, step-by-step, x ≥ 2, ????" in text


def test_pdf_indents_nested_points(app, pipeline, pdfs):
    plan = "* **Parent**\n  * *Child*\n    * Grandchild\n* Sibling\n\n"
    plan += "1. **First**\n   - Inner\n2. Second " + "word " * 40
    runs = render_pdf(app, pipeline, pdfs, plan)
    x = {t: position(runs, t)[0] for t in ("Parent", "Child", "Grandchild", "Sibling")}
    markers = [t.strip() for t, *_ in runs if t.strip() in ("•", "1.", "2.")]
    assert markers == ["•", "•", "•", "•", "1.", "•", "2."]
    # Wrapped lines start below the text, not below the number
    wrapped = [x for t, _, x, _ in runs if t.startswith("word")]
    assert wrapped == pytest.approx([position(runs, "Second")[0]] * len(wrapped), abs=1)
    assert x["Parent"] == x["Sibling"] < x["Child"] < x["Grandchild"]
    assert position(runs, "First")[0] < position(runs, "Inner")[0]


def test_pdf_keeps_lists_that_follow_text_directly(app, pipeline, pdfs):
    runs = render_pdf(app, pipeline, pdfs, "Do this:\n1. Alpha\n2. Beta\n\nThen:\n- Gamma")
    rows = [position(runs, t)[1] for t in ("Do this", "Alpha", "Beta", "Then", "Gamma")]
    assert rows == sorted(set(rows))


def test_pdf_leaves_code_untouched(app, pipeline, pdfs):
    runs = render_pdf(app, pipeline, pdfs, "```\nx = [\n  - 1,\n]\n```")
    code = [t.replace("\xa0", " ").rstrip() for t, font, *_ in runs if "Courier" in font]
    assert code == ["x = [", "  - 1,", "]"]
