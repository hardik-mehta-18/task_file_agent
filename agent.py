import os
import uuid
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from google.cloud import firestore
from mcp import StdioServerParameters

MODEL = os.environ.get("MODEL", "gemini-2.5-flash")


_db = None


def _get_db() -> firestore.Client:
    global _db
    if _db is None:
        try:
            _db = firestore.Client(database=os.environ.get("FIRESTORE_DATABASE", "(default)"))
        except Exception as e:
            raise RuntimeError(
                "Failed to initialize Firestore. "
                "Ensure GOOGLE_APPLICATION_CREDENTIALS is set."
            ) from e
    return _db



def create_task(
    title: str,
    description: str = "",
    due_date: str = "",
    priority: str = "medium",
    user_id: str = "default",
) -> dict:
    """Create a new task in Firestore.

    Args:
        title: The task title.
        description: Optional description of the task.
        due_date: Optional due date in YYYY-MM-DD format.
        priority: Priority level - low, medium, or high.
        user_id: The user who owns this task.

    Returns:
        A dict with the created task details.
    """
    db = _get_db()
    task_id = str(uuid.uuid4())
    task = {
        "task_id": task_id,
        "title": title,
        "description": description,
        "due_date": due_date,
        "priority": priority,
        "status": "pending",
        "user_id": user_id,
        "created_at": datetime.utcnow().isoformat(),
    }
    db.collection("tasks").document(task_id).set(task)
    return {"status": "success", "task": task}


def list_tasks(user_id: str = "default", status: str = "") -> list:
    """List tasks from Firestore, optionally filtered by status.

    Args:
        user_id: The user whose tasks to list.
        status: Optional status filter (pending, in_progress, done).

    Returns:
        A list of task dicts.
    """
    db = _get_db()
    query = db.collection("tasks").where("user_id", "==", user_id)
    if status:
        query = query.where("status", "==", status)
    return [doc.to_dict() for doc in query.stream()]


def update_task(task_id: str, status: str = "", title: str = "", description: str = "") -> dict:
    """Update an existing task.

    Args:
        task_id: The ID of the task to update.
        status: New status (pending, in_progress, done).
        title: New title (if provided).
        description: New description (if provided).

    Returns:
        A dict confirming the update.
    """
    db = _get_db()
    ref = db.collection("tasks").document(task_id)
    updates = {}
    if status:
        updates["status"] = status
    if title:
        updates["title"] = title
    if description:
        updates["description"] = description
    if not updates:
        return {"status": "error", "message": "No fields to update"}
    ref.update(updates)
    return {"status": "success", "task_id": task_id, "updated_fields": list(updates.keys())}


def delete_task(task_id: str) -> dict:
    """Delete a task by ID.

    Args:
        task_id: The ID of the task to delete.

    Returns:
        A dict confirming deletion.
    """
    db = _get_db()
    db.collection("tasks").document(task_id).delete()
    return {"status": "success", "deleted_task_id": task_id}



def create_note(title: str, content: str, tags: str = "", user_id: str = "default") -> dict:
    """Create a new note in Firestore.

    Args:
        title: The note title.
        content: The note content/body.
        tags: Optional comma-separated tags for categorisation.
        user_id: The user who owns this note.

    Returns:
        A dict with the created note details.
    """
    db = _get_db()
    note_id = str(uuid.uuid4())
    note = {
        "note_id": note_id,
        "title": title,
        "content": content,
        "tags": [t.strip() for t in tags.split(",") if t.strip()] if tags else [],
        "user_id": user_id,
        "created_at": datetime.utcnow().isoformat(),
    }
    db.collection("notes").document(note_id).set(note)
    return {"status": "success", "note": note}


def search_notes(query: str, user_id: str = "default") -> list:
    """Search notes by checking if the query appears in the title, content, or tags.

    Args:
        query: The search term.
        user_id: The user whose notes to search.

    Returns:
        A list of matching note dicts.
    """
    db = _get_db()
    docs = db.collection("notes").where("user_id", "==", user_id).stream()
    q = query.lower()
    results = []
    for doc in docs:
        note = doc.to_dict()
        if (
            q in note.get("title", "").lower()
            or q in note.get("content", "").lower()
            or any(q in tag.lower() for tag in note.get("tags", []))
        ):
            results.append(note)
    return results


def delete_note(note_id: str) -> dict:
    """Delete a note by ID.

    Args:
        note_id: The ID of the note to delete.

    Returns:
        A dict confirming deletion.
    """
    db = _get_db()
    db.collection("notes").document(note_id).delete()
    return {"status": "success", "deleted_note_id": note_id}




task_agent = LlmAgent(
    name="task_agent",
    model=MODEL,
    instruction="""You are a task management assistant. You help users create, list,
update, and delete tasks. Tasks are stored in Firestore.

When creating tasks, extract a clear title and optional description, due date
(YYYY-MM-DD), and priority (low/medium/high) from the user's request.
Default priority is medium and default status is pending.""",
    tools=[
        create_task,
        list_tasks,
        update_task,
        delete_task,
    ],
)

notes_agent = LlmAgent(
    name="notes_agent",
    model=MODEL,
    instruction="""You are a note-taking assistant. You help users create, search,
and delete notes. Notes are stored in Firestore.

When creating notes, extract a clear title, content, and any relevant tags from the
user's request.""",
    tools=[
        create_note,
        search_notes,
        delete_note,
    ],
)


import shutil

_sub_agents = [task_agent, notes_agent]
_fs_instruction = ""

if shutil.which("npx"):
    filesystem_agent = LlmAgent(
        name="filesystem_agent",
        model=MODEL,
        instruction="""You are a file management assistant. You can read files, list
directories, search for files, and get file information within the allowed
directories. Use the available tools to help users interact with files on the
server.""",
        tools=[
            McpToolset(
                connection_params=StdioConnectionParams(
                    server_params=StdioServerParameters(
                        command="npx",
                        args=["-y", "--silent", "@modelcontextprotocol/server-filesystem", "/home"],
                    )
                )
            )
        ],
    )
    _sub_agents.append(filesystem_agent)
    _fs_instruction = "\n- **filesystem_agent** — for reading files, listing directories, and searching files."



root_agent = LlmAgent(
    name="root_agent",
    model=MODEL,
    instruction=f"""You are a personal productivity assistant that orchestrates
task management, note management, and file operations. Analyse the user's request
and delegate to the appropriate sub-agent:

- **task_agent** — for creating, listing, updating, or deleting tasks/to-dos.
- **notes_agent** — for creating, searching, or deleting notes.{_fs_instruction}

For complex requests that span multiple domains, delegate to each relevant
sub-agent in sequence and compose a unified response.

Always be concise and helpful.""",
    sub_agents=_sub_agents,
)
