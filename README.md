
# multiagent-viz

A small example project that demonstrates a LangGraph-based multi-agent workflow for a property search assistant. The project wires multiple small agents (supervisor, summarization, preference extraction, hidden-strategy inference, and neighborhood recommendation) into a StateGraph and compiles it into a runnable workflow.

This README explains what the project does, how the graph is structured, how to run it locally, and how to use the LangGraph development tooling included in the repository.

## What this project does

- Provides a reactive supervisor that inspects the current conversation / scratchpad and decides whether to run one or more specialized agents.
- Agents included:
	- `supervisor_node`: React-style decision maker that chooses which agent to run next (or none).
	- `summarization_node`: Updates/maintains a concise summarization transcript of the user's preferences and changes.
	- `extract_user_preferences_node`: Extracts structured, filterable preferences (quantitative and binary) from the summarization transcript.
	- `hidden_stretegy_node`: Infers hidden strategies / implicit motivations from user data.
	- `summury_output_node`: Formats and returns the summarization + preferences to the user.
	- `neighborhood_node` and `neighborhood_output_node`: A small workflow that produces neighborhood recommendations.

The graph is defined in `app.py` using `langgraph.graph.StateGraph`. The compiled workflow object is exposed as `workflow` in `app.py` and registered in `langgraph.json` as `property_search: ./app.py:workflow`.

Key implementation notes:
- The project uses an Azure-based chat LLM via `AzureChatOpenAI` and expects three env vars: `AZURE_API_BASE`, `AZURE_API_KEY`, and `AZURE_API_VERSION` (see `app.py`).
- The graph's entrypoint and configuration are stored in `langgraph.json` (this file points to the compiled `workflow` in `app.py`).

## Files of interest

- `app.py` — Contains the StateGraph, agent node implementations, and `workflow` variable that represents the compiled graph.
- `langgraph.json` — LangGraph manifest that maps graph names to Python callables; includes `property_search: ./app.py:workflow`.
- `requirements.txt` — Python dependencies used by the project (include LangGraph packages and LangChain integration).
- `main.py` — Minimal script (currently prints a greeting). The true entrypoint for the multi-agent system is the `workflow` in `app.py`.

## Quickstart (Windows PowerShell)

1. Clone or open this repository.
2. Create and activate a virtual environment (recommended):

```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
```

3. Install dependencies:

```powershell
pip install -r requirements.txt
```

4. Create a `.env` file (the `langgraph.json` references `../.env`) or set environment variables in your shell. At minimum set:

```text
AZURE_API_BASE=https://your-azure-openai-endpoint
AZURE_API_KEY=your_api_key
AZURE_API_VERSION=2024-xx-xx
```

Replace the values with your Azure OpenAI / OpenAI-compatible service credentials.

5. Run the project using the LangGraph development tooling (see next section). Alternatively you can run Python directly to import `workflow` from `app.py` in an interactive session.

## Using LangGraph dev

This repository includes a `langgraph.json` manifest that registers the compiled `workflow` under the name `property_search` and points to an `.env` file.

Suggested steps to use the LangGraph CLI in development:

1. Ensure `langgraph-cli` is installed (it is in `requirements.txt`). If not already installed:

```powershell
pip install "langgraph-cli[inmem]"
```

2. Start the LangGraph dev server. The CLI reads `langgraph.json` in the repository root and will expose the graphs registered there. Typical usage is:

```powershell
langgraph dev
```

Notes:
- The exact CLI subcommands and flags depend on the installed `langgraph-cli` version. If `langgraph dev` is not recognized, check the package's documentation or run `langgraph --help` after installation.
- The `langgraph.json` in this repo maps `property_search` to `./app.py:workflow`. The dev server should load that graph automatically from the manifest.

If you prefer to run the graph directly from Python (without LangGraph CLI), open a Python REPL inside the environment and run:

```powershell
python -c "from app import workflow; print('Loaded workflow:', workflow)"
```

From there, you can interact with the compiled `workflow` object according to the LangGraph API (the project currently compiles `workflow` and exposes it as a variable named `workflow` in `app.py`).

## How the conversation/workflow behaves (usage guide)

1. The `supervisor_node` inspects `state` fields such as `user_query`, `agent_scratchpad`, and `summarization_transcript` and issues a structured decision: either run one of the agent nodes (for example `summurization_node` or `neighborhood_node`) or continue normal conversation.
2. If `summurization_node` is selected, it updates `summarization_transcript` to reflect the user's latest preferences.
3. The `extract_user_preferences_node` converts the summarization transcript to structured preferences (quantitative + binary filters) suitable for downstream filtering.
4. `hidden_stretegy_node` infers latent strategies and motivations to improve recommendations.
5. `summury_output_node` aggregates the summarization, structured preferences, and hidden strategies and returns them to the supervisor, which may decide the next step.
6. When `neighborhood_node` is requested, the project runs a compact neighborhood-recommendation flow and returns `recommended_neighborhoods`.

The system uses structured prompts and pydantic parsing to keep the supervisor's output predictable.

## Environment variables

The project reads Azure-specific environment variables in `app.py`. Provide them either in a `.env` file or export them into your shell:

- `AZURE_API_BASE` — Your Azure OpenAI endpoint URL
- `AZURE_API_KEY` — Your Azure OpenAI API key
- `AZURE_API_VERSION` — API version string used by your client library

If you do not have Azure credentials, the graph code will still load but attempts to call the LLM will fail. For local testing without remote LLMs, consider stubbing `llm.invoke` calls or using a local mock LLM.

## Development notes and troubleshooting

- `app.py` expects `workflow` object to be importable — this is how `langgraph.json` references it. If you move or rename the variable, update `langgraph.json` accordingly.
- If `langgraph dev` doesn't pick up the graph, check `langgraph.json` for correct relative paths and ensure you run the CLI from the repository root.
- If you see parsing errors from the Pydantic parser, the code currently falls back to a text-based extraction. Review the model schemas defined in `app.py` and the LLM output.

## Contributing / Extending

- Add new nodes by calling `graph.add_node("your_node", your_function)` where `your_function` accepts the state dictionary and returns partial state updates.
- Add edges with `graph.add_edge(from_node, to_node)` and conditional edges with `graph.add_conditional_edges(node, router_fn)` where `router_fn(state)` returns the next node key.

## Security & Privacy

- Do not commit secrets (like `AZURE_API_KEY`) to source control. Keep them in a local `.env` or your environment variables.
- The sample code sends user transcripts to an LLM — ensure your use-case and data handling comply with privacy requirements.

## Requirements coverage (user request mapping)

- Create a detailed README describing the project: Done
- Include a usage guide and what the project does: Done
- Include instructions for using LangGraph dev: Done (includes CLI guidance and fallback)

If you want, I can:
- Add a small example script that runs `workflow` with a sample `state` to demonstrate a full run. (I can create and test it.)
- Add unit tests for nodes and a CI task to run them.

---
Generated README: last updated automatically by the assistant.

