# 🧠 GitMind

> Ask questions about any GitHub repository in natural language — powered by RAG and exposed as an MCP server.

GitMind lets you chat with a codebase. Point it at any GitHub repo, and it indexes the code into a vector store. You can then query it conversationally — "How does authentication work?", "Where is the database connection initialized?", "What does the `processPayment` function do?" — and get grounded, context-aware answers.

It ships as an **MCP (Model Context Protocol) server**, so it plugs directly into Claude Desktop, VS Code Copilot, and any other MCP-compatible client.

---

## Getting Started

### Prerequisites

- Python 3.10+
- Go 1.21+
- A GitHub repo URL to index
- An embedding API key (OpenAI) or local model (Ollama)

---

### 1. Run the RAG Pipeline

```bash
cd rag-pipeline
pip install -r requirements.txt

# Create virtual environment
python -m venv venv

# Run the server
python main.py
```

---

### 2. Start the MCP Server

```bash
cd mcp-server
go build -o gitmind .
./gitmind
```

The server starts and listens for MCP-compatible clients over stdio (default) or HTTP.

---

Note: Install pgVector and initialize the table

### 3. Connect to Claude Desktop

Add this to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "gitmind": {
      "command": "/path/to/gitmind/mcp-server/gitmind"
    }
  }
}
```

Now ask Claude: _"Using gitmind, explain how the auth middleware works in this repo."_

## MCP Tool Reference

### `search_codebase`

Retrieve relevant code chunks for a given natural language query.

**Input:**

```json
{
  "query": "How is JWT validation handled?",
  "top_k": 5
}
```

**Output:**

```json
{
  "chunks": [
    {
      "file": "middleware/auth.go",
      "lines": "42-78",
      "content": "..."
    }
  ]
}
```

---

## Tech Stack

| Layer        | Tech                         |
| ------------ | ---------------------------- |
| MCP Server   | Go                           |
| RAG Pipeline | Python, FastAPI              |
| Embeddings   | OpenAI                       |
| Vector Store | pgvector                     |
| Protocol     | Model Context Protocol (MCP) |

---
