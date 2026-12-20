# Contract: Plan File (unchanged public format)

Phase D MUST NOT break existing plan files.

| Field | Before | After |
| --- | --- | --- |
| `model` | Generator model | Accepted; equals `generator_model` |
| `generator_model` | Not read by plans | Accepted |
| `model` + `generator_model` both set, differing | n/a | `WorkflowError`, exit code 2, message on stderr naming both keys |
| `tool` / `integration` | Accepted | Accepted, unchanged semantics |
| File name | `app-workflow-plan.yaml` selected app handling | Any name; kind decided by content |

## CLI contract
- Exit code `0` on success, `2` on `WorkflowError`.
- Error text goes to stderr in the form `error: <message>`; the exact prefix is kept as it is today. Verify this in the D5 characterization test before changing anything.
- No subcommand or flag is added or removed.
