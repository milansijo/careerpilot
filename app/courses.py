"""The free courses that plans are made from, listed in courses.txt.

Check that every link still works with: uv run python -m app.courses
"""

import difflib
from pathlib import Path
from typing import NamedTuple


class Course(NamedTuple):
    id: str
    level: str
    size: str
    name: str
    by: str
    url: str
    covers: str


def _read() -> dict[str, Course]:
    lines = Path(__file__).with_name("courses.txt").read_text(encoding="utf-8").splitlines()
    courses = [
        Course(*(part.strip() for part in line.split("|")))
        for line in lines
        if line.strip() and not line.startswith("#")
    ]
    return {course.id: course for course in courses}


COURSES = _read()

# What the agents see. They get no links, because they only choose by id.
COURSE_LIST = "\n".join(
    f"{c.id} | {c.level} | {c.size} | {c.name}, {c.by} | {c.covers}" for c in COURSES.values()
)


def find_course(course_id: str) -> Course | None:
    """Return the course with this id, allowing for small slips by the AI."""
    course_id = course_id.strip().lower().replace("_", "-")
    match = difflib.get_close_matches(course_id, COURSES, n=1, cutoff=0.9)
    return COURSES[match[0]] if match else None


def check_links() -> int:
    """Open every link, print the ones that need a look, and return their number."""
    from concurrent.futures import ThreadPoolExecutor

    import httpx

    def check(course: Course) -> str:
        try:
            page = client.get(course.url)
        except httpx.HTTPError as e:
            return f"NO ANSWER  {course.id}  {course.url}  ({type(e).__name__})"
        if page.status_code >= 400:
            return f"ERROR {page.status_code}  {course.id}  {course.url}"
        if page.url.host.removeprefix("www.") != httpx.URL(course.url).host.removeprefix("www."):
            return f"MOVED      {course.id}  {course.url}  ->  {page.url}"
        return ""

    headers = {"User-Agent": "Mozilla/5.0 (link check)"}
    with (
        httpx.Client(follow_redirects=True, timeout=20, headers=headers) as client,
        ThreadPoolExecutor(16) as pool,
    ):
        problems = [p for p in pool.map(check, COURSES.values()) if p]
    print("\n".join(problems))
    print(f"{len(COURSES)} links opened, {len(problems)} to look at in a browser.")
    return len(problems)


if __name__ == "__main__":
    raise SystemExit(1 if check_links() else 0)
