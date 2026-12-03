"""User-facing error types."""


class WorkflowError(Exception):
    """A problem with the plan, the eval file, or the environment that stops the run."""
