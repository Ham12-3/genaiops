"""Async agent pipeline: parallel classify + retrieve -> tools -> streaming answer."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any, AsyncGenerator, TypedDict

from openai import AsyncOpenAI

from app.agent.memory import (
    ensure_tables,
    get_session_memory,
    sliding_window,
    update_session_memory,
)
from app.agent.policies import (
    SYSTEM_PROMPT_REFUSAL,
    check_disallowed_content,
    detect_prompt_injection,
    redact_secrets,
    wants_system_prompt,
)
from app.agent.prompts import (
    CLASSIFY_INTENT_PROMPT,
    RAG_CONTEXT_WRAPPER,
    SYSTEM_PROMPT,
)
from app.cache.semantic import get_cached_response, set_cached_response
from app.config import settings
from app.observability.metrics import app_metrics
from app.observability.tracing import hash_session_id, traced_operation
from app.rag.retriever import RetrievedChunk, embed_query, retrieve
from app.tools.executor import execute_tool

logger = logging.getLogger(__name__)

_MAX_TOOL_LOOPS = 2


class AgentState(TypedDict, total=False):
    session_id: str
    message: str
    intent: str
    retrieved_chunks: list[dict[str, Any]]
    tool_results: list[dict[str, Any]]
    actions: list[dict[str, Any]]
    answer: str
    citations: list[dict[str, str]]
    messages: list[dict[str, Any]]
    turn_count: int
    summary: str
    request_id: str
    query_embedding: list[float]


def _get_client() -> AsyncOpenAI:
    return AsyncOpenAI(api_key=settings.openai_api_key)


async def _llm_call(
    messages: list[dict[str, str]],
    max_tokens: int = 1024,
    temperature: float = 0.2,
) -> str:
    """Async OpenAI chat completion."""
    client = _get_client()
    resp = await client.chat.completions.create(
        model=settings.llm_model,
        messages=messages,
        max_completion_tokens=max_tokens,
        temperature=temperature,
    )
    return resp.choices[0].message.content.strip()


# ---- Node functions (all async) ----


async def classify_intent(state: AgentState) -> str:
    """Classify user intent as rag / jira / both / chitchat."""
    import time as _time
    t0 = _time.monotonic()
    logger.info("[DIAG] classify_intent START")
    with traced_operation("classify_intent", {"session_id": hash_session_id(state["session_id"])}):
        prompt = CLASSIFY_INTENT_PROMPT.format(message=state["message"])
        intent = await _llm_call([{"role": "user", "content": prompt}], max_tokens=10)
        intent = intent.strip().lower()
        if intent not in ("rag", "jira", "both", "chitchat"):
            intent = "rag"
        elapsed = _time.monotonic() - t0
        logger.info("[DIAG] classify_intent DONE intent=%s elapsed=%.3fs", intent, elapsed)
    return intent


async def retrieve_docs(state: AgentState) -> list[dict[str, Any]]:
    """Retrieve relevant document chunks for RAG (optimistic — runs in parallel with classify)."""
    import time as _time
    t0 = _time.monotonic()
    logger.info("[DIAG] retrieve_docs START")
    with traced_operation("retrieve_docs"):
        try:
            chunks = await retrieve(
                state["message"],
                query_embedding=state.get("query_embedding"),
            )
            app_metrics.inc("rag_retrievals_total")
            app_metrics.observe("retrieval_chunks_returned", float(len(chunks)))

            safe_chunks: list[dict[str, Any]] = []
            for chunk in chunks:
                if detect_prompt_injection(chunk.text):
                    logger.warning("Blocked injected chunk from %s:%d", chunk.filename, chunk.chunk_index)
                    app_metrics.inc("injection_blocked_total")
                    continue
                safe_chunks.append({
                    "filename": chunk.filename,
                    "chunk_index": chunk.chunk_index,
                    "text": redact_secrets(chunk.text),
                    "score": chunk.score,
                })

            elapsed = _time.monotonic() - t0
            logger.info("[DIAG] retrieve_docs DONE chunks=%d elapsed=%.3fs", len(safe_chunks), elapsed)
            return safe_chunks
        except Exception:
            elapsed = _time.monotonic() - t0
            logger.exception("[DIAG] retrieve_docs FAILED elapsed=%.3fs", elapsed)
            return []


async def call_tools(state: AgentState) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Ask the LLM which tool to call, then execute via the gateway."""
    with traced_operation("call_tools"):
        tool_prompt = (
            f"The user asked: {state['message']}\n\n"
            "Available tools:\n"
            "1. get_issue(issue_key: str) - Look up a Jira issue by key like PROJ-123\n"
            "2. search_issues(jql: str) - Search Jira with JQL\n\n"
            "If a tool is needed, respond with JSON: "
            '{"tool": "<name>", "args": {<args>}}\n'
            'If no tool is needed, respond with: {"tool": "none"}'
        )
        raw = await _llm_call([{"role": "user", "content": tool_prompt}], max_tokens=200)

        tool_results: list[dict[str, Any]] = []
        actions: list[dict[str, Any]] = []
        tool_call_count: dict[str, int] = {}

        try:
            parsed = json.loads(raw)
            tool_name = parsed.get("tool", "none")
            if tool_name != "none":
                tool_call_count[tool_name] = tool_call_count.get(tool_name, 0) + 1
                if tool_call_count[tool_name] > _MAX_TOOL_LOOPS:
                    tool_results.append({
                        "error": f"Tool '{tool_name}' called too many times. Escalating to human."
                    })
                else:
                    app_metrics.inc("tool_calls_total")
                    result = execute_tool(tool_name, parsed.get("args", {}))
                    if "error" in result:
                        app_metrics.inc("tool_errors_total")
                    tool_results.append(result)
                    actions.append({"tool": tool_name, "args": parsed.get("args", {})})
        except json.JSONDecodeError:
            logger.warning("LLM returned non-JSON tool response: %s", raw[:200])

        return tool_results, actions


def _build_answer_messages(state: AgentState) -> list[dict[str, str]]:
    """Build the message list for the final answer LLM call."""
    messages: list[dict[str, str]] = [{"role": "system", "content": SYSTEM_PROMPT}]

    if state.get("summary"):
        messages.append({
            "role": "system",
            "content": f"Conversation summary so far: {state['summary']}",
        })

    for m in state.get("messages", []):
        messages.append(m)

    chunks = state.get("retrieved_chunks", [])
    citations: list[dict[str, str]] = []
    if chunks:
        chunk_texts = []
        for c in chunks:
            ref = f"[{c['filename']}:chunk_{c['chunk_index']}]"
            chunk_texts.append(f"{ref}\n{c['text']}")
            citations.append({"source": c["filename"], "chunk_id": f"chunk_{c['chunk_index']}"})

        rag_block = RAG_CONTEXT_WRAPPER.format(chunks="\n\n".join(chunk_texts))
        messages.append({"role": "system", "content": rag_block})

    for tr in state.get("tool_results", []):
        messages.append({
            "role": "system",
            "content": f"Tool result: {json.dumps(tr)}",
        })

    messages.append({"role": "user", "content": state["message"]})
    return messages, citations


async def stream_answer(state: AgentState) -> AsyncGenerator[dict[str, Any], None]:
    """Stream the final answer token-by-token via SSE events."""
    import time as _time
    t0 = _time.monotonic()
    logger.info("[DIAG] stream_answer START")
    messages, citations = _build_answer_messages(state)

    # Yield citations and actions up front so the frontend has them immediately
    yield {
        "event": "metadata",
        "data": {
            "citations": citations,
            "actions": state.get("actions", []),
            "session_id": state["session_id"],
        },
    }

    client = _get_client()
    full_answer = []

    with traced_operation("draft_answer_stream", {"intent": state.get("intent", "")}):
        stream = await client.chat.completions.create(
            model=settings.llm_model,
            messages=messages,
            max_completion_tokens=1024,
            temperature=0.2,
            stream=True,
        )

        async for chunk in stream:
            delta = chunk.choices[0].delta if chunk.choices else None
            if delta and delta.content:
                token = delta.content
                full_answer.append(token)
                yield {"event": "token", "data": token}

    # Redact the assembled answer for memory storage
    elapsed = _time.monotonic() - t0
    logger.info("[DIAG] stream_answer DONE tokens=%d elapsed=%.3fs", len(full_answer), elapsed)
    assembled = redact_secrets("".join(full_answer))

    yield {
        "event": "done",
        "data": {
            "answer": assembled,
            "citations": citations,
            "actions": state.get("actions", []),
            "session_id": state["session_id"],
        },
    }

    # Update memory in the background (fire-and-forget)
    state["answer"] = assembled
    state["citations"] = citations


async def draft_answer(state: AgentState) -> AgentState:
    """Non-streaming answer (used for cache population)."""
    messages, citations = _build_answer_messages(state)

    with traced_operation("draft_answer", {"intent": state.get("intent", "")}):
        answer = await _llm_call(messages, max_tokens=1024)
        answer = redact_secrets(answer)

    state["answer"] = answer
    state["citations"] = citations
    return state


# ---- Main orchestrators ----


async def run_agent_stream(
    session_id: str, message: str
) -> AsyncGenerator[dict[str, Any], None]:
    """Run the agent pipeline and stream the answer via SSE events."""
    request_id = str(uuid.uuid4())

    with traced_operation("agent_run", {
        "request_id": request_id,
        "session_id_hash": hash_session_id(session_id),
    }):
        app_metrics.inc("requests_total")
        await ensure_tables()

        # --- Guardrails on user input ---
        if wants_system_prompt(message):
            yield {"event": "token", "data": SYSTEM_PROMPT_REFUSAL}
            yield {
                "event": "done",
                "data": {
                    "answer": SYSTEM_PROMPT_REFUSAL,
                    "citations": [],
                    "actions": [],
                    "session_id": session_id,
                },
            }
            return

        disallowed = check_disallowed_content(message)
        if disallowed:
            app_metrics.inc("disallowed_blocked_total")
            refusal = f"I'm sorry, I can't help with that request. (Policy: '{disallowed}' is not allowed.)"
            yield {"event": "token", "data": refusal}
            yield {
                "event": "done",
                "data": {
                    "answer": refusal,
                    "citations": [],
                    "actions": [],
                    "session_id": session_id,
                },
            }
            return

        # --- Step 1: Embed query (needed for cache + retrieval) ---
        import time as _time
        t_start = _time.monotonic()
        logger.info("[DIAG] ===== REQUEST START session=%s =====", hash_session_id(session_id))
        query_embedding = await embed_query(message)
        logger.info("[DIAG] embed_query elapsed=%.3fs", _time.monotonic() - t_start)

        # --- Step 2: Check semantic cache ---
        cached = await get_cached_response(query_embedding)
        if cached:
            app_metrics.inc("cache_hits_total")
            logger.info("Serving response from semantic cache")
            yield {
                "event": "metadata",
                "data": {
                    "citations": cached.get("citations", []),
                    "actions": cached.get("actions", []),
                    "session_id": session_id,
                    "cached": True,
                },
            }
            yield {"event": "token", "data": cached["answer"]}
            yield {"event": "done", "data": {**cached, "session_id": session_id}}
            return

        # --- Step 3: Load memory ---
        summary, turn_count = await get_session_memory(session_id)
        past_messages: list[dict[str, Any]] = []

        state: AgentState = {
            "session_id": session_id,
            "message": message,
            "messages": sliding_window(past_messages),
            "summary": summary,
            "turn_count": turn_count,
            "request_id": request_id,
            "query_embedding": query_embedding,
            "intent": "",
            "retrieved_chunks": [],
            "tool_results": [],
            "actions": [],
            "answer": "",
            "citations": [],
        }

        # --- Step 4: Parallel — classify intent + optimistic retrieval ---
        intent_task = asyncio.create_task(classify_intent(state))
        retrieval_task = asyncio.create_task(retrieve_docs(state))

        intent, retrieved_chunks = await asyncio.gather(intent_task, retrieval_task)

        state["intent"] = intent
        # Only keep retrieved chunks if intent actually needs them
        if intent in ("rag", "both", "chitchat"):
            state["retrieved_chunks"] = retrieved_chunks
        else:
            state["retrieved_chunks"] = []

        logger.info(
            "Parallel phase complete: intent=%s, chunks=%d",
            intent,
            len(state["retrieved_chunks"]),
        )

        # --- Step 5: Call tools if needed ---
        if intent in ("jira", "both"):
            tool_results, actions = await call_tools(state)
            state["tool_results"] = tool_results
            state["actions"] = actions

        # --- Step 6: Stream the answer ---
        full_answer = ""
        citations: list[dict[str, str]] = []

        async for event in stream_answer(state):
            if event["event"] == "done":
                full_answer = event["data"]["answer"]
                citations = event["data"].get("citations", [])
            yield event

        # --- Step 7: Post-stream — update memory + populate cache ---
        new_turn = turn_count + 1
        new_messages = past_messages + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": full_answer},
        ]
        await update_session_memory(session_id, new_messages, new_turn)

        # Cache the response for future similar queries
        await set_cached_response(query_embedding, {
            "answer": full_answer,
            "citations": citations,
            "actions": state.get("actions", []),
        })


async def run_agent(session_id: str, message: str) -> dict[str, Any]:
    """Non-streaming entry point (for backwards compatibility / testing)."""
    result: dict[str, Any] = {}
    async for event in run_agent_stream(session_id, message):
        if event["event"] == "done":
            result = event["data"]
    return result
