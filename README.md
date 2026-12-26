---
title: CareerPilot AI
emoji: 🚀
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
---
# 🚀 CareerPilot AI — Your Multi-Agent Career Mentor

CareerPilot AI is a modern, polished web application that acts as your personal AI-powered career mentor. By analyzing your resume and comparing it against your desired target profession, CareerPilot AI maps out your exact weekly study plan, resources, and next steps to land the job.

It uses a highly cooperative, sequential multi-agent workflow powered by the **Google Agent Development Kit (ADK)**, **Gemini**, and **Streamlit**.

---

## 🗺️ Agent Workflow & Architecture

The backend coordinates a sequence of dedicated AI agents, passing structured outputs down the line:

```mermaid
graph TD
    User([User Resume & Target Career]) --> Validator[🔍 Career Validator Agent]
    Validator -- Valid --> Analyzer[📄 Resume Analyzer Agent]
    Validator -- Invalid --> Error[❌ Halt & Report Error]
    Analyzer --> Gap[⚡ Skill Gap Agent]
    Gap --> Recommender[📚 Course Recommender Agent]
    Recommender --> Roadmap[🗺️ Roadmap Generator Agent]
    Roadmap --> Summarizer[✨ Planner Summarizer Agent]
    Summarizer --> Output([🚀 Personalized Career Plan & PDF])
```

1. **Career Validator Agent**: Ensures the user's input represents a real, valid profession (rejecting invalid/joke careers like "Superhero" early).
2. **Resume Analyzer Agent**: Parses the uploaded PDF to identify current skills, projects, and education.
3. **Skill Gap Agent**: Cross-references the parsed resume with target career industry standards.
4. **Course Recommender Agent**: Identifies specific free or affordable learning resources for missing skills.
5. **Roadmap Generator Agent**: Designs a logical, week-by-week progress path with milestone objectives.
6. **Planner Summarizer Agent**: Consolidates all data into a polished, encouraging Markdown document.

---

## ✨ Features

- **Double-Agent Safeguard**: Pre-validates user inputs with LLM validation.
- **Smart Parsing**: Automated extraction of text content from PDF files.
- **Tailored Roadmap**: Real week-by-week milestones including free platforms (Coursera, YouTube, freeCodeCamp) and a final capstone project.
- **Interactive UI**: Two-pane Streamlit workspace with live progress, for desktop and phones.
- **PDF Generation**: Live rendering of your generated career plan to a styled PDF using `xhtml2pdf`.
- **Security Hardened**: Path injection protection on file parsing and zero exposure of internal APIs.

---

## 📁 Project Structure

```text
careerpilot/
├── .streamlit/
│   └── config.toml            # Colours, fonts and server settings
├── app/
│   ├── .env.example           # Secure template environment config
│   ├── agent.py               # Root pipeline agent & validator agent
│   ├── style.css              # Page layout and custom UI parts
│   └── tools.py               # PDF parser tool (with path injection protection)
├── tests/
│   ├── eval/                  # Agent evaluation datasets and configs
│   ├── integration/           # Pipeline tests
│   └── unit/                  # Unit tests
├── Dockerfile                 # Multi-stage Docker config for Streamlit
├── pyproject.toml             # Project dependency manifest
└── streamlit_app.py           # Streamlit Web App entrypoint
```

---

## 🛠️ Local Development & Installation

### Prerequisites
Make sure you have [uv](https://docs.astral.sh/uv/getting-started/installation/) installed, which handles dependencies automatically.

### 1. Clone the repository
```bash
git clone https://github.com/YOUR_USERNAME/careerpilot.git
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

### 3. Run the App
Launch the Streamlit server:
```bash
uv run streamlit run streamlit_app.py
```
Open your browser and navigate to **http://localhost:8501**.

### 4. Run Tests
You can run unit and integration tests using pytest:
```bash
uv run pytest tests/
```

---

## 🐳 Docker Deployment

To containerize and run the application locally or deploy it to a container platform (like Google Cloud Run):

1. **Build the image**:
   ```bash
   docker build -t careerpilot-app .
   ```

2. **Run the container**:
   ```bash
   docker run -p 8501:8501 --env-file app/.env careerpilot-app
   ```
   Navigate to **http://localhost:8501**.
