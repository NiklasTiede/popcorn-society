"""Check the strict result models against the tool schemas that Java publishes.

The Java suite keeps contracts/java-mcp-tools.json equal to its live tools/list response. Result
models forbid unknown fields, so a field added on the Java side alone breaks every call at runtime.
"""

# The result models are private to their Adapter. This test compares them field by field.
# pyright: reportPrivateUsage=false

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

import pytest

from popcorn_society_agent.adapters import catalog_contract as catalog
from popcorn_society_agent.adapters import personal_tools as personal
from popcorn_society_agent.concierge.tools import WRITE_TOOLS, ToolName

if TYPE_CHECKING:
    from pydantic import BaseModel

type Schema = dict[str, Any]

CONTRACT = Path(__file__).resolve().parents[2] / "contracts" / "java-mcp-tools.json"
JAVA_TOOLS: dict[str, Schema] = {
    tool["name"]: tool for tool in json.loads(CONTRACT.read_text(encoding="utf-8"))
}
# The session handshake is called directly and is never offered to the model as a ToolName.
SESSION_TOOL = "get_my_context"

RESULT_MODELS: dict[str, type[BaseModel]] = {
    SESSION_TOOL: personal.PersonalContext,
    ToolName.SEARCH_MOVIES: catalog._SearchResult,
    ToolName.GET_MOVIE_DETAILS: catalog._DetailsResult,
    ToolName.GET_MOVIE_ENRICHMENT: catalog.EnrichmentResult,
    ToolName.GET_MOVIE_WATCH_PROVIDERS: catalog.WatchProvidersResult,
    ToolName.GET_SIMILAR_MOVIES: catalog._SimilarResult,
    ToolName.GET_TONIGHT_PICKS: catalog._TonightResult,
    ToolName.GET_MY_RATINGS: catalog._RatingsResult,
    ToolName.GET_MY_RECOMMENDATIONS: catalog._PersonalRecommendationsResult,
    ToolName.GET_MY_WATCHLIST: catalog._WatchlistResult,
    ToolName.ADD_MOVIE_TO_MY_WATCHLIST: personal.WatchlistReceipt,
    ToolName.REMOVE_MOVIE_FROM_MY_WATCHLIST: personal.ChangeReceipt,
    ToolName.SET_MY_MOVIE_RATING: personal.ChangeReceipt,
    ToolName.REMOVE_MY_MOVIE_RATING: personal.ChangeReceipt,
}


def resolve(schema: Schema, root: Schema) -> Schema:
    """Follow a local reference and unwrap the null alternative of an optional field."""
    if "$ref" in schema:
        return resolve(root["$defs"][schema["$ref"].rsplit("/", 1)[1]], root)
    if "anyOf" in schema:
        options = [option for option in schema["anyOf"] if option.get("type") != "null"]
        if len(options) == 1:
            return resolve(options[0], root)
    return schema


def mismatches(
    java: Schema, java_root: Schema, model: Schema, model_root: Schema, path: str = "$"
) -> list[str]:
    java, model = resolve(java, java_root), resolve(model, model_root)
    kinds = (java.get("type"), model.get("type"))
    if kinds[0] != kinds[1] and kinds != ("integer", "number"):
        return [f"{path}: Java sends {kinds[0]}, the model expects {kinds[1]}"]
    if kinds[0] == "array":
        return mismatches(java["items"], java_root, model["items"], model_root, f"{path}[]")
    if kinds[0] == "object":
        sent = cast("Schema", java.get("properties", {}))
        accepted = cast("Schema", model.get("properties", {}))
        always_sent = set(java.get("required", ()))
        problems = [
            f"{path}.{name}: unknown to the model" for name in sorted(sent - accepted.keys())
        ]
        problems += [
            f"{path}.{name}: never sent by Java" for name in sorted(accepted - sent.keys())
        ]
        problems += [
            f"{path}.{name}: required by the model but optional in Java"
            for name in sorted((set(model.get("required", ())) & sent.keys()) - always_sent)
        ]
        for name in sorted(sent.keys() & accepted.keys()):
            problems += mismatches(
                sent[name], java_root, accepted[name], model_root, f"{path}.{name}"
            )
        return problems
    if "enum" in java and ("enum" in model or "const" in model):
        unknown = set(java["enum"]) - set(model.get("enum", [model.get("const")]))
        return [f"{path}: model rejects {sorted(unknown)}"] if unknown else []
    return []


def compare(java: Schema, model: type[BaseModel]) -> list[str]:
    schema = model.model_json_schema(by_alias=True)
    return mismatches(java, java, schema, schema)


def test_tool_vocabulary_matches_java() -> None:
    assert {*ToolName, SESSION_TOOL} == JAVA_TOOLS.keys()
    assert RESULT_MODELS.keys() == JAVA_TOOLS.keys()


def test_write_gate_covers_every_tool_java_does_not_mark_read_only() -> None:
    writes = {name for name, tool in JAVA_TOOLS.items() if not tool["annotations"]["readOnlyHint"]}
    assert writes == WRITE_TOOLS


@pytest.mark.parametrize("tool", sorted(RESULT_MODELS))
def test_result_model_accepts_what_java_sends(tool: str) -> None:
    assert compare(JAVA_TOOLS[tool]["outputSchema"], RESULT_MODELS[tool]) == []


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"ranking": {"type": "string"}}, "$.ranking: unknown to the model"),
        ({"moreAvailable": None}, "$.moreAvailable: never sent by Java"),
        (
            {"totalMatches": {"type": "string"}},
            "$.totalMatches: Java sends string, the model expects integer",
        ),
    ],
)
def test_detects_one_sided_changes(change: dict[str, Schema | None], expected: str) -> None:
    schema = json.loads(json.dumps(JAVA_TOOLS[ToolName.SEARCH_MOVIES]["outputSchema"]))
    for name, field in change.items():
        if field is None:
            del schema["properties"][name]
        else:
            schema["properties"][name] = field
    assert expected in compare(schema, RESULT_MODELS[ToolName.SEARCH_MOVIES])
