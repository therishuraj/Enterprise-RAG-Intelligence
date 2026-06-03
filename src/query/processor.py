import json
from google import genai
from dataclasses import dataclass
from src.utils.config import GEMINI_API_KEY, GEMINI_ROUTING_MODEL
from src.rbac.engine import RBACContext

_client = None


def get_client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


@dataclass
class QueryContext:
    raw_query: str
    enriched_query: str
    intent: str
    entities: dict
    target_collections: list


INTENT_ROUTING = {
    "financial_query":  ["finance_txt", "finance_csv"],
    "hr_policy_query":  ["hr_txt"],
    "audit_log_query":  ["logs_json"],
    "technical_query":  ["engineering_txt", "logs_json"],
    "compliance_query": ["compliance_txt"],
    "operations_query": ["operations_csv"],
    "general_query":    [],
}


def process_query(raw_query: str, rbac_ctx: RBACContext) -> QueryContext:
    prompt = f"""You are an enterprise query classifier.

Given this user query: "{raw_query}"
User role: {rbac_ctx.user.role}
Available collections: {rbac_ctx.allowed_collections}

Classify the query and return ONLY valid JSON with this exact structure:
{{
  "intent": "<one of: financial_query, hr_policy_query, audit_log_query, technical_query, compliance_query, operations_query, general_query>",
  "enriched_query": "<rewritten query optimized for semantic search>",
  "entities": {{
    "date_range": "<extracted date range or null>",
    "department": "<extracted department name or null>",
    "person_name": "<extracted person name or null>",
    "doc_type": "<extracted document type or null>",
    "amount": "<extracted amount/threshold or null>",
    "severity": "<extracted severity level or null>"
  }},
  "target_collections": ["<list of collection names from available collections that are relevant>"]
}}

Only include collections the user has access to: {rbac_ctx.allowed_collections}
Return ONLY the JSON, no explanation."""

    client = get_client()
    response = client.models.generate_content(
        model=GEMINI_ROUTING_MODEL,
        contents=prompt,
    )
    text = response.text.strip()

    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    text = text.strip()

    parsed = json.loads(text)

    target = parsed.get("target_collections", [])
    if not target:
        intent = parsed.get("intent", "general_query")
        suggested = INTENT_ROUTING.get(intent, [])
        target = [c for c in suggested if c in rbac_ctx.allowed_collections]
    if not target:
        target = rbac_ctx.allowed_collections

    return QueryContext(
        raw_query=raw_query,
        enriched_query=parsed.get("enriched_query", raw_query),
        intent=parsed.get("intent", "general_query"),
        entities=parsed.get("entities", {}),
        target_collections=target,
    )
