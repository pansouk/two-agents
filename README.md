# Two-Agent Workflow

A demo of a two-agent pipeline built with the Claude Agent SDK. A **Research Agent** analyzes your goal and produces a specification, then an **Implementation Agent** reads that spec and writes the actual files into a local workspace.

## How it works

```
User Goal
   │
   ▼
Research Agent          (reads docs/, queries RAG knowledge base, outputs spec)
   │
   ▼
Implementation Agent    (reads spec, writes files into ./workspace/)
   │
   ▼
workspace/              (generated files live here)
```

1. On startup, all `.txt` and `.pdf` files in `docs/` are loaded into an in-memory RAG knowledge base (keyword-scored chunking, 500 words/chunk).
2. When you enter a goal, the **Research Agent** retrieves the top-5 relevant chunks and produces a concise spec covering what to build, which files to create, and implementation guidelines.
3. The **Implementation Agent** receives that spec and uses the `Write` tool to create 3-5 files in `./workspace/`.

## Requirements

- Python 3.11+
- An Anthropic API key

## Setup

```bash
# Install dependencies (uv recommended)
uv sync

# or with pip
pip install -e .
```

Create a `.env` file in the project root:

```env
ANTHROPIC_API_KEY=your_api_key_here
MODEL=claude-opus-4-6          # or any Claude model ID
```

## Usage

```bash
python two_agent_workflow.py
```

At the prompt, type your goal and press Enter:

```
--> Build a login form with validation in React
```

**Available commands:**

| Command     | Description                        |
|-------------|------------------------------------|
| `workspace` | List files generated so far        |
| `quit` / `exit` / `q` | Exit the program       |

Generated files are written to `./workspace/` relative to where you run the script.

## Adding documentation to the knowledge base

Place `.txt` or `.pdf` files in the `docs/` folder before starting the program. The Research Agent will automatically use them to inform its specification.

```
docs/
├── react-best-practices.txt
├── api-reference.pdf
└── ...
```

## Project structure

```
two-agents/
├── two_agent_workflow.py   # Main script — agents, RAG, and CLI loop
├── docs/                   # Drop reference documents here
├── workspace/              # Generated files appear here (created on startup)
├── pyproject.toml
└── .env                    # API key and model config (not committed)
```

## Dependencies

| Package | Purpose |
|---------|---------|
| `claude-agent-sdk` | Claude Agent SDK client |
| `PyPDF2` | PDF text extraction for the knowledge base |
| `python-dotenv` | Load `.env` configuration |
