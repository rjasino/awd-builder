# Contract: `workflow-plan.yaml` Script Runtime Configuration

**Feature**: `005-script-runtime-option`

## Schema Contract

```yaml
# Optional plan-level default for all scripts (defaults to "shell" if omitted)
script_runtime: shell   # python | node | shell

scripts:
  - name: check-env
    description: Verify required environment variables are present.
    # Omitting runtime inherits plan.script_runtime, or "shell" if omitted

  - name: check-payment
    description: Verify order payment status.
    runtime: python     # Per-script override: python | node | shell
```

## Runtime-to-Entrypoint & Command Mapping

| Runtime | Entrypoint File | Sync Gate / Invocation Command |
| --- | --- | --- |
| `shell` (default) | `.awd-builder/canonical/scripts/<name>/run.sh` | `sh .awd-builder/canonical/scripts/<name>/run.sh` |
| `python` | `.awd-builder/canonical/scripts/<name>/run.py` | `python .awd-builder/canonical/scripts/<name>/run.py` |
| `node` | `.awd-builder/canonical/scripts/<name>/run.js` | `node .awd-builder/canonical/scripts/<name>/run.js` |

## Validation Errors

- Invalid `script_runtime` at plan root: raises `WorkflowError` stating `script_runtime must be one of: python, node, shell`.
- Invalid `runtime` on a script entry: raises `WorkflowError` stating `script '<name>' runtime must be one of: python, node, shell`.
