"""UI tests: run the real Streamlit script with only the Gemini runner stubbed."""

import asyncio
import http.server
import io
import threading
from types import SimpleNamespace

import fitz
import google.adk.runners
import pytest
from google.genai import errors
from PIL import Image
from streamlit.testing.v1 import AppTest
from xhtml2pdf import pisa


def _event(author, *texts):
    parts = [SimpleNamespace(text=t, thought=None) for t in texts]
    return SimpleNamespace(author=author, content=SimpleNamespace(parts=parts))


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
    return at


def generate(app):
    app.button[0].click().run()
    assert not app.exception
    return app


def shown(app):
    return "\n".join(m.value for m in app.markdown)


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
    assert "Invalid Career" in app.status[0].label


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
    assert app.status[0].state == "error"
    assert "Your Personalized Career Plan" not in shown(app)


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
    assert app.status[0].state == "error"


@pytest.mark.parametrize("code", [429, 503])
def test_busy_model_is_explained_without_login_advice(app, pipeline, code):
    pipeline.error = errors.APIError(code, {"error": {"message": "overloaded"}})
    generate(app)
    assert "busy" in app.error[0].value
    assert not app.info


def test_expected_wait_is_shown_outside_the_collapsing_status_box(app):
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
