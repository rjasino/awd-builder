## Workflow Plan

### Steps

1. **Install dependencies and setup the environment**: This is a manual step and user should do this before running the script. The user will install necessary dependencies such as `python`, `node` , `pyenv` and `git`. Configure virtual environment manually via `venv` and set the project level python version.
2. **Create a plan**: The user will create a plan in YAML format that defines the workflow. The plan will include the agents, skills, commands, and folders needed for the workflow. The user will specify which agentic tool to use (support for Claude Code and OpenCode for the meantime). This is a manual steps that the user will fill it but the workflow should provide the YAML template.
3. **Execute a script**: The user will run a script that will scaffold the workflow.
4. **Under the hood of the script**: The script will install `skill-creator` by antrophic and `command-creator` from `skills.sh`. These skills will be use to create the agents, skills and commands defined in the plan. The script will also create the necesary folders for the workflow such as `docs`, the list of these folders to be created will be in the YAML plan.
5. **Prepare eval**: Create eval routing case in YAML using the `eval-creator` skill provided by this workflow. This is to test the routing of the workflow. The eval should be workflow wide instead of per skill.
6. **Execute the eval script**: The user will run a script that will execute the eval test cases defined in the routing.

-- the next steps is to execute create eval test cases via script that will consume the skill eval-creator
-- simplified the --target argument to just the path instead it can accept `.` for the current cd or the full path of the target project.

## Enhancement Plan

- enhance eval to save results to a file. [done]
- add memory to the agent. [done]
- the agent should always ask the user if the new information discovered, or discuss within the session should be saved to the memory. [done]
- the agent can pick the information from the memory automatically depending on the context of the conversation. [done]
- the memory can also be retrieve manually if the user ask for it. [done]
- the way how memory works is something like this: memory can be remember, recall, forget, compact, export and import. [done]
- the idea is that memory is user only and should not be version controlled, so put it on gitignore. [done]
- memory if portable and can be restore from workstation to workstation via export and import. [done]
- the goal is to make generated workflow more robust and can be use with any agent harness. [done]
- currently both command, scaffold and app supports different agent harness, for scaffold only opencode and claude code while for app the support is based on SpecKit integration. [done]
- i want to consolidate agent harness support the following: [done]
  - opencode
  - claude code
  - codex
  - github copilot
  - pi
  - cursor
- support should collapse under one standard and uses .agents for skill. [done]
- i understand that not all agent harness support .agents folder but for those who do, please use it. [done]
- the workflow-plan.yaml and app-workflow-plan.yaml should support multiple agent harness at once and use a script to sync across all agent harness. [done]
- the idea is to build the workflow in accordance to .agents then run a script to sync across all agent harness. [done]
- this way, we can maintain a single source of truth for the workflow while ensuring compatibility with different agent harnesses. [done]
- how can we incorporate routing in the workflow-plan.yaml as the current setup is to generate the files but routing and evals are different thing that you need to establish post-scaffold. [done]
- remove the override functions. [deferred]
- let the harness handle the enhancement and override can be do directly to harness's settings. [deferred]
- verify the sync command that it blocks updating the workflow because of command will regenerated. [done]
- create a command for enhancing the canonical file to improve the workflow. [done]
- this will require a `plan.md` path to read what needs to do. [done]
- it will use the generator configured harness and model to execute the enhancement. [done]
- with this it will not conflict on the process of syncing as we are targeting the canonical file then once done run sync to update the harness specific files. [done]
