import json
import os
from typing import Any, Dict, Optional, Tuple
from pathlib import Path

from openai import OpenAI
from dotenv import load_dotenv

# Load .env from project root (one level up from backend directory)
load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "apply_bold",
            "description": "Apply or remove bold formatting. If the user has selected text (indicated by [Context: ...] in their message), apply bold only to the selected text range. Otherwise apply to the entire paragraph.",
            "parameters": {
                "type": "object",
                "properties": {
                    "paragraph_id": {
                        "type": "integer",
                        "description": "0-based paragraph index (optional if target_text provided).",
                    },
                    "target_text": {
                        "type": "string",
                        "description": "Snippet of text to locate the target paragraph.",
                    },
                    "selection_start": {
                        "type": "integer",
                        "description": "Start character offset for selection-based formatting (0-based, only when user selected text).",
                    },
                    "selection_end": {
                        "type": "integer",
                        "description": "End character offset for selection-based formatting (exclusive, only when user selected text).",
                    },
                    "enable": {"type": "boolean"},
                },
                "required": ["enable"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "apply_italic",
            "description": "Apply or remove italic formatting. If the user has selected text (indicated by [Context: ...] in their message), apply italic only to the selected text range. Otherwise apply to the entire paragraph.",
            "parameters": {
                "type": "object",
                "properties": {
                    "paragraph_id": {
                        "type": "integer",
                        "description": "0-based paragraph index (optional if target_text provided).",
                    },
                    "target_text": {
                        "type": "string",
                        "description": "Snippet of text to locate the target paragraph.",
                    },
                    "selection_start": {
                        "type": "integer",
                        "description": "Start character offset for selection-based formatting (0-based, only when user selected text).",
                    },
                    "selection_end": {
                        "type": "integer",
                        "description": "End character offset for selection-based formatting (exclusive, only when user selected text).",
                    },
                    "enable": {"type": "boolean"},
                },
                "required": ["enable"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "change_font_size",
            "description": "Change font size. If the user has selected text (indicated by [Context: ...] in their message), change size only for the selected text range. Otherwise apply to the entire paragraph.",
            "parameters": {
                "type": "object",
                "properties": {
                    "paragraph_id": {
                        "type": "integer",
                        "description": "0-based paragraph index (optional if target_text provided).",
                    },
                    "target_text": {
                        "type": "string",
                        "description": "Snippet of text to locate the target paragraph.",
                    },
                    "selection_start": {
                        "type": "integer",
                        "description": "Start character offset for selection-based formatting (0-based, only when user selected text).",
                    },
                    "selection_end": {
                        "type": "integer",
                        "description": "End character offset for selection-based formatting (exclusive, only when user selected text).",
                    },
                    "size": {"type": "number"},
                },
                "required": ["size"],
            },
        },
    },
]


def _get_client_and_model() -> Tuple[Optional[OpenAI], Optional[str], Optional[str]]:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    model = os.getenv("OPENROUTER_MODEL", "").strip()
    base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip()
    if not api_key or not model:
        return None, None, None
    return OpenAI(api_key=api_key, base_url=base_url), model, base_url


def llm_configured() -> Dict[str, Optional[str]]:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    model = os.getenv("OPENROUTER_MODEL", "").strip()
    base_url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip()
    return {
        "configured": bool(api_key and model),
        "model": model or None,
        "base_url": base_url or None,
    }


def _build_context(state: Dict[str, Any]) -> str:
    source = state.get("source")
    if source == "docx":
        lines = []
        for para in state.get("paragraphs", []):
            pid = para.get("id")
            text = para.get("text", "").strip()
            if not text:
                continue
            lines.append(f"[{pid}] {text}")
        return "\n".join(lines[:200])

    if source == "pdf":
        markdown = state.get("markdown", "")
        return markdown[:8000]

    return ""


def call_llm(message: str, state: Dict[str, Any]) -> Dict[str, Any]:
    client, model, _ = _get_client_and_model()
    if not client or not model:
        return {
            "assistant_message": "LLM not configured. Set OPENROUTER_API_KEY and OPENROUTER_MODEL.",
            "tool_call": None,
        }

    context = _build_context(state)

    # Check if there's selection context
    selection_context = extract_selection_context(message)
    has_selection = selection_context is not None

    system_prompt = (
        "You are a document formatting assistant. "
        "Use tools to apply formatting changes when requested. "
        "If the user asks a question about the document, answer briefly using the document context. "
        "Prefer target_text over paragraph_id when the user references content.\n\n"
    )

    if has_selection:
        system_prompt += (
            "IMPORTANT: The user has selected text in the document (shown in [Context: ...] format). "
            "When they ask to make formatting changes like 'make this bold' or 'italicize this', "
            "use the formatting tools with selection_start and selection_end parameters "
            "to apply formatting ONLY to the selected text, not the entire paragraph. "
            "The selection offsets are 0-based character positions within the paragraph."
        )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": f"User message: {message}\n\nDocument:\n{context}",
            },
        ],
        tools=TOOLS,
        tool_choice="auto",
    )

    msg = response.choices[0].message
    tool_calls = msg.tool_calls or []
    if tool_calls:
        tool = tool_calls[0]
        args = json.loads(tool.function.arguments or "{}")
        return {
            "assistant_message": msg.content or "",
            "tool_call": {"name": tool.function.name, "args": args},
        }

    return {"assistant_message": msg.content or "", "tool_call": None}


INTENT_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "rewrite_section",
            "description": "Rewrite a named section (e.g., Abstract, Introduction) or selected text.",
            "parameters": {
                "type": "object",
                "properties": {
                    "section_name": {"type": "string"},
                    "paragraph_id": {
                        "type": "integer",
                        "description": "0-based paragraph index, used for sentence-level or selection edits.",
                    },
                    "sentence_index": {
                        "type": "integer",
                        "description": "1-based sentence index within the paragraph.",
                    },
                    "scope": {
                        "type": "string",
                        "enum": ["full", "last_sentence", "sentence", "selection"],
                        "description": "Use 'selection' when user has selected specific text to rewrite.",
                    },
                    "instruction": {"type": "string"},
                },
                "required": ["scope", "instruction"],
            },
        },
    }
]


def extract_selection_context(message: str) -> Optional[Dict[str, Any]]:
    """
    Extract selection context from message.
    Supports single paragraph: [Context: "selected text"]
    Supports multi-paragraph: [Context:
    [PARAGRAPH_1]: "text from paragraph 1"
    [PARAGRAPH_2]: "text from paragraph 2"
    ]

    Returns dict with 'segments' list (each with 'text' and 'index') or single 'text'.
    """
    import re

    # Try multi-paragraph format first
    multi_match = re.search(
        r'\[Context:\s*\n?((?:\[PARAGRAPH_\d+\]:\s*"[^"]*"\s*\n?)+)\]',
        message,
        re.MULTILINE,
    )
    if multi_match:
        content = multi_match.group(1)
        # Parse each paragraph segment
        segments = []
        for match in re.finditer(r'\[PARAGRAPH_(\d+)\]:\s*"([^"]*)"', content):
            segments.append({"index": int(match.group(1)), "text": match.group(2)})
        if segments:
            return {"segments": segments, "is_multi": True}

    # Try single paragraph format
    single_match = re.search(r'\[Context:\s*"([^"]*)"\]', message)
    if single_match:
        return {"text": single_match.group(1), "is_multi": False}

    return None


def parse_intent(message: str, state: Dict[str, Any]) -> Dict[str, Any]:
    client, model, _ = _get_client_and_model()
    if not client or not model:
        return {"assistant_message": "", "tool_call": None}

    context = _build_context(state)
    system_prompt = (
        "You are a document editing assistant. "
        "Identify if the user wants to rewrite a named section. "
        "Return a rewrite_section tool call when applicable. "
        "scope should be 'full' unless the user asks for a specific part like 'last sentence'."
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": f"User message: {message}\n\nDocument:\n{context}",
            },
        ],
        tools=INTENT_TOOLS,
        tool_choice="auto",
    )

    msg = response.choices[0].message
    tool_calls = msg.tool_calls or []
    if tool_calls:
        tool = tool_calls[0]
        args = json.loads(tool.function.arguments or "{}")
        return {
            "assistant_message": msg.content or "",
            "tool_call": {"name": tool.function.name, "args": args},
        }

    return {"assistant_message": msg.content or "", "tool_call": None}


def rewrite_text(section_text: str, instruction: str) -> Optional[str]:
    client, model, _ = _get_client_and_model()
    if not client or not model:
        return None

    system_prompt = (
        "You rewrite document sections. Preserve meaning unless instructed. "
        "Return only the rewritten text with no additional commentary."
    )

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": f"Instruction: {instruction}\n\nText:\n{section_text}",
            },
        ],
    )

    msg = response.choices[0].message
    return (msg.content or "").strip()
