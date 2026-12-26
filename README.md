---
title: CareerPilot AI
emoji: 🚀
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
---
# 🚀 CareerPilot AI — Your Multi-Agent Career Mentor

CareerPilot AI is an AI career mentor. It reads your resume, compares it with the job you want, and writes a week-by-week study plan with courses, tasks and a final project.

Several agents work one after another, built with the **Google Agent Development Kit (ADK)** and **Gemini**. There are two ways to use them:

| | Streamlit app | React page |
|---|---|---|
| **You get** | A written career plan, also as a PDF | An interactive plan with weeks, tasks to tick off and course links |
| **Resume** | Required | Optional: complete beginners only choose a job |
| **Courses** | Suggested by the AI | Chosen from a list of free courses, linked to their own websites |
| **Plans are kept** | Until you close the page, or as a PDF | In your browser |
| **Online and in the Docker image** | No, it runs locally | Yes, on [Hugging Face](https://huggingface.co/spaces/milaa1/careerpilot1) |

---

## 🗺️ Agent Workflow & Architecture

Each agent passes its notes on to the next one:

```mermaid
graph TD
    User([User Resume & Target Career]) --> Validator[🔍 Career Validator Agent]
    Validator -- Valid --> Analyzer[📄 Resume Analyzer Agent]
    Validator -- Invalid --> Error[❌ Halt & Report Error]
    Analyzer --> Gap[⚡ Skill Gap Agent]
    Gap --> Recommender[📚 Course Recommender Agent]
    Recommender --> Roadmap[🗺️ Roadmap Generator Agent]
    Roadmap --> Summarizer[✨ Planner Summarizer Agent]
    Roadmap --> Writer[🧩 Plan Writer Agent]
    Summarizer --> Output([Streamlit app: career plan & PDF])
    Writer --> Page([React page: interactive plan])
```

1. **Career Validator Agent**: Ensures the user's input represents a real, valid profession (rejecting invalid/joke careers like "Superhero" early).
2. **Resume Analyzer Agent**: Parses the uploaded PDF to identify current skills, projects, and education.
3. **Skill Gap Agent**: Cross-references the parsed resume with target career industry standards.
4. **Course Recommender Agent**: Finds learning resources for the missing skills. For the React page, it only chooses from [`app/courses.txt`](app/courses.txt).
5. **Roadmap Generator Agent**: Designs a logical, week-by-week progress path with milestone objectives.
6. **Planner Summarizer Agent** (Streamlit): Turns everything into one Markdown report.
7. **Plan Writer Agent** (React): Returns the plan as structured data, which the server checks before the page shows it.

The Streamlit pipeline is in `app/agent.py`. The React page uses adapted copies of the same agents, in `app/web_agent.py`.

---

## ✨ Features

**Both**
- **Job check**: Stops early if the job isn't a real one.
- **Resume parsing**: Reads the text of a PDF resume. Scans and photos don't work.
- **Live progress**: Shows which agent is working, and stops a run after 3 minutes.

**React page**
- **Beginner to advanced**: Plans for about 8 hours a week, usually 8 to 16 weeks, that end with a final project.
- **Free courses with direct links**: Every course and task links to a site on the checked list. Some sites need a free account.
- **Licence notice**: Says so when a job, such as nursing, also needs a degree or licence.
- **My plans**: Keeps your plans and ticked tasks in this browser. The same resume and job reopen the same plan, and you can ask for a different one.

**Streamlit app**
- **PDF export**: Downloads the plan as a styled PDF, made with `xhtml2pdf`.

### 🔒 Privacy
The text of your resume is sent to Google Gemini to make the plan. The React page and its server don't store the resume: the browser keeps only the plan, the file name and a fingerprint of the file.

---

## 📁 Project Structure

```text
careerpilot/
├── .streamlit/config.toml     # Streamlit colours, fonts and server settings
├── app/
│   ├── .env.example           # Template for your API key
│   ├── agent.py               # Agents of the Streamlit app, and the job check
│   ├── tools.py               # PDF parser tool
│   ├── limits.py              # Explains Gemini's request limits to the user
│   ├── style.css              # Styles of the Streamlit app
│   ├── web_agent.py           # Agents of the React page
│   ├── server.py              # API of the React page
│   ├── courses.txt            # List of free courses, editable by hand
│   └── courses.py             # Reads the list and checks its links
├── frontend/                  # React page (TypeScript, Vite, Tailwind CSS)
├── tests/
│   ├── eval/                  # Agent evaluation datasets and configs
│   ├── integration/           # Streamlit, API and live agent tests
│   └── unit/                  # Unit tests
├── .dockerignore              # Keeps your API key out of the image
├── Dockerfile                 # Image of the React page and its API
├── pyproject.toml             # Python dependencies
└── streamlit_app.py           # Streamlit app
```

---

## 🛠️ Local Development & Installation

### Prerequisites
- [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs Python and the dependencies
- A [Gemini API key](https://aistudio.google.com/apikey)
- [Node.js](https://nodejs.org/) 24, only for the React page

### 1. Clone the repository
```bash
git clone https://github.com/milansijo/careerpilot.git
cd careerpilot
```

### 2. Configure Environment Variables
Copy the secure environment template to create your `.env` file:
```bash
cp app/.env.example app/.env
```
Open `app/.env` and add your Google Gemini API key:
```ini
GOOGLE_API_KEY=your_actual_api_key_here
```
*(Alternatively, you can authenticate using Google Cloud Platform ADC by running `gcloud auth login --update-adc`)*.

### 3. Run the Streamlit app
```bash
uv run streamlit run streamlit_app.py
```
Open **http://localhost:8501**.

### 4. Run the React page
Start the API:
```bash
uv run uvicorn app.server:api --port 8000
```
In a second terminal, start the page:
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173**.

The API can also serve the page by itself, as it does online. Run `npm run build` in `frontend`, restart the API and open **http://localhost:8000**. Build again after each change to the page.

### 5. Run the tests
```bash
uv run pytest tests/
```
This includes one live test that needs your API key and calls Gemini. To skip it, add `--ignore=tests/integration/test_agent.py`.

Tests of the React page:
```bash
cd frontend
npm test
```

### 6. Change the course list
Edit `app/courses.txt`, restart the API, then check that every link still opens:
```bash
uv run python -m app.courses
```
Some sites block automatic checks. The command lists those, so that you can open them in a browser.

---

## ⏱️ Limits

- Each plan takes at least 6 Gemini requests. The free tier limits requests per minute and per day. In December 2026 the daily limit was 500, or about 80 plans, shared by everyone who uses the same key.
- The AI writes every new plan from scratch, so two plans for the same resume can differ.
- `CAREERPILOT_TIMEOUT_SECONDS` changes the 3-minute limit for one plan.

---

## 🐳 Docker Deployment

The image contains the React page and its API, not the Streamlit app. The same image runs on Hugging Face Spaces, where the key belongs in the Space settings, as a secret named `GOOGLE_API_KEY`.

1. **Build the image**:
   ```bash
   docker build -t careerpilot-app .
   ```

2. **Run the container**:
   ```bash
   docker run -p 7860:7860 --env-file app/.env careerpilot-app
   ```
   Open **http://localhost:7860**.

Your key in `app/.env` is not copied into the image, because `.dockerignore` leaves it out. `--env-file` passes it in when the container starts.
