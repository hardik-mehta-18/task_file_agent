# Multi-Agent AI System — Google ADK + Firestore + MCP

A multi-agent productivity system built with **Google Agent Development Kit (ADK)**, powered by **Gemini LLM**, **Cloud Firestore** for persistent storage, and **MCP (Model Context Protocol)** for filesystem access. Deployed to **Google Cloud Run**.

## What is this?

This project demonstrates a multi-agent architecture where a root orchestrator agent intelligently routes user requests to specialized sub-agents:

```
User -> Cloud Run (ADK Web UI) -> root_agent (Orchestrator)
                                      |-- task_agent       (Firestore CRUD)
                                      |-- notes_agent      (Firestore CRUD)
                                      |-- filesystem_agent  (MCP: server-filesystem)
```

The **root_agent** understands natural language, determines intent, and delegates work to the appropriate sub-agent. It can also handle multi-step requests that span multiple agents.

## Features

### Task Management (task_agent)
- **Create tasks** with title, description, due date, and priority (low/medium/high)
- **List tasks** with optional status filtering (pending, in_progress, done)
- **Update tasks** — change status, title, or description
- **Delete tasks** by ID
- Stored in Cloud Firestore

### Notes Management (notes_agent)
- **Create notes** with title, content, and comma-separated tags
- **Search notes** by keyword across title, content, and tags
- **Delete notes** by ID
- Stored in Cloud Firestore

### File System Access (filesystem_agent — MCP)
- **List directories** — browse files and folders
- **Read files** — view file contents
- **Search files** — find files by name or pattern
- **Get file info** — check file metadata
- Powered by `@modelcontextprotocol/server-filesystem` via MCP stdio

### Multi-Agent Orchestration
- Natural language understanding via Gemini LLM
- Automatic intent detection and routing to the correct sub-agent
- Multi-step workflows (e.g., "Read this file and create a note summarizing it")

## Project Structure

```
multi_agent_system/
|-- __init__.py           # Package init
|-- agent.py              # All agent definitions (ADK convention)
|-- requirements.txt      # Python dependencies
|-- .env.example          # Environment variables template
|-- .env                  # Your actual environment config (not committed)
```

## Prerequisites

- Python 3.11+
- Node.js and npm (for MCP filesystem server)
- Google Cloud project with billing enabled
- Firestore database in **Native Mode**
- Service account with Firestore access
- Vertex AI API enabled

## Setup

### 1. Clone the repository

```bash
git clone <repository-url>
cd multi_agent_system
```

### 2. Create a virtual environment

```bash
python -m venv .venv
source .venv/bin/activate   # Linux/Mac
# .venv\Scripts\activate    # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
npm install -g @modelcontextprotocol/server-filesystem
```

### 4. Configure environment variables

Copy the example env file and fill in your values:

```bash
cp .env.example .env
```

Edit `.env`:

```env
PROJECT_ID=your-gcp-project-id
PROJECT_NUMBER=your-project-number
SA_NAME=your-service-account-name
SERVICE_ACCOUNT=your-sa@your-project.iam.gserviceaccount.com
MODEL=gemini-2.0-flash
GOOGLE_GENAI_USE_VERTEXAI=TRUE
GOOGLE_CLOUD_PROJECT=your-gcp-project-id
GOOGLE_CLOUD_LOCATION=us-central1
FIRESTORE_DATABASE=your-database-name
```

### 5. Set up Firestore

Create a Firestore database in Native Mode:

```bash
gcloud firestore databases create \
  --database=your-database-name \
  --location=us-central1 \
  --type=firestore-native
```

Grant your service account access:

```bash
gcloud projects add-iam-policy-binding your-project-id \
  --member="serviceAccount:your-sa@your-project.iam.gserviceaccount.com" \
  --role="roles/datastore.user"
```

### 6. Enable required APIs

```bash
gcloud services enable firestore.googleapis.com --project=your-project-id
gcloud services enable aiplatform.googleapis.com --project=your-project-id
```

## Running Locally

Run `adk web` from the **parent directory** of the agent package:

```bash
cd ..   # go one level above multi_agent_system/
adk web
```

Open http://127.0.0.1:8000 in your browser.

## Example Prompts

| Prompt | Agent Used |
|--------|-----------|
| "Create a task to review the PR" | task_agent |
| "List all my pending tasks" | task_agent |
| "Mark task \<id\> as done" | task_agent |
| "Create a note about project architecture" | notes_agent |
| "Search notes about deployment" | notes_agent |
| "List files in my home directory" | filesystem_agent |
| "Read the file README.txt" | filesystem_agent |
| "Read this file and create a note summarizing it" | filesystem_agent + notes_agent |
| "Create a task to prepare slides and a note with key talking points" | task_agent + notes_agent |

## Deploying to Cloud Run

```bash
adk deploy cloud_run \
  --project=your-project-id \
  --region=us-central1 \
  --service_name=multi-agent-system \
  --with_ui
```

**Note:** The Cloud Run service name must use lowercase letters, numbers, and dashes only (no underscores).

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Agent Framework | Google ADK (Agent Development Kit) |
| LLM | Gemini (via Vertex AI) |
| Database | Cloud Firestore (Native Mode) |
| File Access | MCP — @modelcontextprotocol/server-filesystem |
| Deployment | Google Cloud Run |
| Auth | Service Account (Vertex AI + Firestore) |

## Troubleshooting

| Issue | Solution |
|-------|---------|
| `cannot import name 'firestore'` | Run `pip install google-cloud-firestore` |
| `429 RESOURCE_EXHAUSTED` | Switch to Vertex AI (`GOOGLE_GENAI_USE_VERTEXAI=TRUE`) |
| `503 UNAVAILABLE` | Model overloaded, try `gemini-2.0-flash` instead |
| `Firestore in Datastore Mode` error | Create a new database with `--type=firestore-native` |
| `No agents found` | Run `adk web` from the parent directory, not inside the agent folder |
| Cloud Run `Invalid resource name` | Use dashes, not underscores in service name |
| Service account permission error | Add `roles/datastore.user` role to your SA |
| MCP `No such file or directory` | Run `npm install -g @modelcontextprotocol/server-filesystem` |
| MCP `Failed to parse JSONRPC` | Add `--silent` flag to npx args to suppress install logs |
| API key leaked error | Remove `GOOGLE_API_KEY`, use Vertex AI auth instead |
