# Data Model: SOP Blueprint & Workflow Plan

## 1. SOP Blueprint (`blueprint.yaml`)

Represents the domain-facing extraction of an SOP (or interactive Q&A) before any agentic component architecture is chosen.

### Top-Level Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `name` | `string` | Yes | Workflow name |
| `generator` | `string` | Yes | Generator CLI (`claude`, `opencode`, `codex`, `agy`) |
| `harnesses` | `list[string]` | Yes | Target harnesses (at least one from `WORKFLOW_HARNESS_NAMES`) |
| `default_harness` | `string` | No | Default harness (must be in `harnesses`) |
| `model` | `string` | No | Optional generator model |
| `sop` | `mapping` | Yes | Structured domain process extraction |

**Forbidden Top-Level Keys in `blueprint.yaml`**: `agents`, `skills`, `commands`, `scripts`, `gates`.

### `sop` Mapping Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `summary` | `string` | Yes | Non-empty summary of the business process |
| `trigger` | `string` | Yes | Non-empty description of what starts the process |
| `actors` | `list[string]` | No | Roles/people/systems involved |
| `source_file` | `string` | No | Legacy single relative SOP file path |
| `sources` | `list[mapping]` | No | Tracked SOP sources (`path`, `kind`, `sha256`, optional `size_bytes`) |
| `open_questions` | `list[string]` | No | Unresolved questions requiring domain-expert input |
| `clarifications` | `list[mapping]` | No | Answered questions (`question`: `string`, `answer`: `string`) |
| `blueprint_approved` | `boolean` | No | Approval state; cannot be `true` while `open_questions` is non-empty |
| `steps` | `list[mapping]` | Yes | Non-empty ordered list of SOP domain steps |

### `sop.steps[]` Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `id` | `string` | Yes | Unique kebab-case step identifier |
| `title` | `string` | Yes | Short step title |
| `responsibility` | `string` | Yes | What happens in this step |
| `agent_required` | `boolean` | No | Whether judgment/agentic reasoning is needed vs deterministic logic |
| `inputs` | `list[string]` | No | Inputs consumed |
| `outputs` | `list[string]` | No | Outputs produced |
| `rules` | `list[string]` | No | Business rules / constraints |
| `approvals` | `list[string]` | No | Required sign-offs |
| `exceptions` | `list[string]` | No | Exception/escalation paths |
| `rationale` | `string` | No | Optional explanation |

**Forbidden Key in `sop.steps[]`**: `mapping` (`agents`/`skills`/`commands` belong in `workflow-plan.yaml`).

---

## 2. Workflow Plan (`workflow-plan.yaml`)

Represents the agentic workflow architecture derived from `blueprint.yaml` (or a starter `--template`).

### Top-Level Fields

| Field | Type | Required | Description |
| --- | --- | --- | --- |
| `name` | `string` | Yes | Workflow name |
| `generator` | `string` | Yes | Generator CLI |
| `harnesses` | `list[string]` | Yes | Target harnesses |
| `default_harness` | `string` | No | Default harness |
| `model` | `string` | No | Optional generator model |
| `blueprint` | `string` | No | Lightweight provenance path (e.g., `blueprint.yaml`) when synthesized from a blueprint |
| `folders` | `list[string]` | No | Relative project folders created by `scaffold run` and ensured by `sync` |
| `agents` | `list[mapping]` | No* | Agent definitions (`name`, `description`, optional `model`, `sop_steps`) |
| `skills` | `list[mapping]` | No* | Skill definitions (`name`, `description`, optional `sop_steps`) |
| `commands` | `list[mapping]` | No* | Command definitions (`name`, `description`, optional `sop_steps`) |
| `scripts` | `list[mapping]` | No | Deterministic script definitions (optional `sop_steps`) |
| `gates` | `list[mapping]` | No | Gate definitions (optional `sop_steps`) |
| `evals` | `mapping` | No | Eval configuration (`exclude`, etc.; `skill/eval-creator` and configured `external_skills` are excluded by default) |
| `sync` | `mapping` | No | Sync configuration (`exclude`, `external_skills`; `skill/eval-creator` and configured `external_skills` are excluded by default) |

*\*At least one component (`agents`, `skills`, or `commands`) is expected in a runnable `workflow-plan.yaml`.*
**`sop:` section**: Omitted from `workflow-plan.yaml` (lives exclusively in `blueprint.yaml`).

### Provenance Reference (`sop_steps`)

- On any item in `agents`, `skills`, `commands`, `scripts`, or `gates`, optional `sop_steps: list[string]` records the `sop.steps[].id` values from `blueprint.yaml` that the component implements.

---

## 3. State Transitions

1. **SOP Sources (Layer 1, Read-Only)** → `awd-builder scaffold interview` → **`blueprint.yaml` (Draft / Unapproved)**
2. **`blueprint.yaml` (Unapproved / Open Questions)** → Interactive review (`sop.clarifications` populated, `open_questions` cleared) or `--approve` → **`blueprint.yaml` (Approved: `sop.blueprint_approved: true`)**
3. **`blueprint.yaml` (Approved)** → `awd-builder scaffold init` → **`workflow-plan.yaml` (Synthesized)**
4. **`workflow-plan.yaml`** → `awd-builder scaffold run` → **Canonical & Harness Files (Layer 3)**
5. **Modified SOP Sources** → `awd-builder blueprint sync` → **Updated `blueprint.yaml` (`sop:` section reconciled; `workflow-plan.yaml` & SOP sources untouched)**
