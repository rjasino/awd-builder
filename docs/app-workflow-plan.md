## Workflow Plan

### Steps

1. **Create a plan**: The user will create a plan in YAML format that defines the workflow. `--init` argument will create another YAML template for the application project. The YAML plan will include the integration agent eg. opencode, claude code, codex, copilot, cursor, pi and etc. This part of workflow will use GitHub Spec Kit as the implementation layer. Add extension support for `assess` and `bug` for speckit.
2. **Execute a script**: The user will run a script that will scaffold this application project workflow.
3. **Under the hood of the script**: The script will check if `uv` and GitHub Spec Kit is installed, if `uv` is not installed, install it before proceeding, if speckit is not installed, installed it using `uv` with the latest version. The script will read the YAML plan to create the folders, scaffold speckit workflow on the integration agent of choice. Verify first via `specify integration list` for the list of supported integration agents if the integration agent is not supported, notify the user. Create the necessary folders specified in the YAML plan. Install speckit extension if the YAML plan specified it.
