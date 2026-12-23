# Data Model: Phase D

## Component (`sync/components.py`)
| Field | Type | Notes |
| --- | --- | --- |
| kind | `"agent" \| "skill" \| "command"` | |
| name | str | From front matter name, else file stem; kebab-case |
| source | Path | Canonical file path |
| routes | tuple[str, ...] | `kind/name` routes from `component_routes` |
| frontmatter | dict | Parsed YAML front matter |

Rules: names are unique within a kind and, per `validate_plan`, across kinds. Malformed front matter raises `WorkflowError`.

## Plan (`plan/model.py`)
| Field | Type | Notes |
| --- | --- | --- |
| kind | `"app" \| "workflow"` | Derived from content |
| path | Path | |
| harnesses | tuple[str, ...] | Aliases resolved (e.g. `agy` becomes `antigravity`) |
| exclusions | tuple[str, ...] | Route patterns |
| generator | str \| None | Tool for generation (legacy `tool`) |
| generator_model | str \| None | From `generator_model` or legacy `model` |
| raw | dict | Original mapping for fields not yet normalized |

Rules: `model` and `generator_model` with differing values are an error. Legacy `tool` and `integration` map to `generator` and `harnesses` in one function.

## HarnessSpec (`core/harnesses.py`)
| Field | Type | Notes |
| --- | --- | --- |
| name | str | Canonical name |
| aliases | tuple[str, ...] | Must be globally unique |
| uses_agents_dir | bool | Replaces `AGENTS_DIR_HARNESSES` membership |
| hint | str | Replaces `HARNESS_HINTS` entry |
| speckit_key | str \| None | Spec Kit integration key |
| capabilities | mapping | From `HARNESS_CAPABILITIES` |

## Reporter (`core/report.py`)
Methods: `info(msg)`, `warn(msg)`, `step(title)`; flag `quiet`. `warn` writes to stderr.
