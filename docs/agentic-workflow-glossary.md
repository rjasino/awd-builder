# Agentic Workflow Glossary

An overview of the terms used in agentic workflow design. The awd-builder notes reflect how its README uses them.

## 1. Agents / subagents
- An agent is an LLM with a role, instructions, a tool set, and sometimes a chosen model. Examples are `planner` and `reviewer`.
- A subagent is an agent that another agent delegates to. It runs in its own context window, so it keeps long research or noisy work out of the main conversation, and it can have narrower permissions.
- Use agents when you need a persona, isolated context, or restricted tools.

## 2. Skills
- A skill is a packaged, reusable capability. It's a folder with a `SKILL.md` (a description plus instructions) and optional scripts or reference files.
- The model loads a skill on demand when the description matches the task, which keeps the base context small.
- Use skills for procedures like "how we write a changelog" or "how to run our release".

## 3. Commands / slash commands
- A command is a saved prompt that you trigger explicitly, such as `/review src/auth.ts`. Arguments are passed in, for example through `$ARGUMENTS`.
- You decide when it runs, whereas the model decides when to use a skill.
- Use commands for repeatable entry points you want to start deliberately.

## 4. Scripts
- A script is deterministic code (shell, Python or Node) with defined input and output. It's portable across harnesses.
- Use scripts for rules that must never vary, such as validation, eligibility checks, or calculations.

## 5. Gates
- A gate is a checkpoint that must pass before or after an action. It's either a script check or a human approval.
- Its `on_fail` setting decides what happens on failure: block or escalate.
- In awd-builder, gates are injected into agent and command prompts as "Mandatory Gates". Enforcement is prompt-level, not harness-level.

## 6. Hooks
- A hook is a harness-level event trigger, such as before a tool call, after an edit, or at session start or end. The harness runs it automatically and the model can't skip it.
- Use hooks for guaranteed behavior like auto-format, auto-commit, or blocking dangerous commands. They're harness-specific.

## 7. MCPs (Model Context Protocol servers)
- MCP is an open protocol that lets agents connect to external tools and data, such as GitHub, databases, browsers, or internal APIs. An MCP server exposes tools, resources and prompts.
- It works like a plug standard for capabilities, so one server works across many harnesses.
- Use MCPs when the agent needs live access to systems outside the repo.

## 8. Plugins
- A plugin is a distributable bundle that packages several of the above: skills, commands, agents, hooks, and MCP configs. It's installed in one step and shared across teams.
- The exact contents vary by harness. In practice it's the unit of distribution, and the other items are the building blocks.

## 9. Evals
- Evals are automated tests for agent behavior.
- Routing evals check whether a prompt reaches the right agent, skill, or command.
- Outcome evals check that output includes or excludes certain things.
- Negative evals check that a gate blocks what it should.
- Use evals to catch regressions when you change prompts or components.

## 10. Harness
- The harness is the runtime that wraps the model. It runs the loop, calls tools, manages context and permissions, and loads agents, skills, commands, hooks and MCPs.
- Examples are Claude Code, OpenCode, Codex, Cursor, Copilot and Antigravity.
- The model is the engine, and the harness is the car around it. This is why awd-builder keeps one canonical definition and syncs it to each harness's native format.

## How they fit together

| Layer | Terms |
|---|---|
| Runtime | Harness (and the model inside it) |
| Who does the work | Agents, subagents |
| Knowledge and procedures | Skills, commands |
| Determinism and control | Scripts, gates, hooks |
| External reach | MCPs |
| Packaging | Plugins |
| Quality | Evals |

## Hook vs. script

| | Hook | Script |
|---|---|---|
| Answers | When does it run? | What does it do? |
| Triggered by | Harness events | Hook, agent, CI, or a person |
| Portable across harnesses | No | Yes |
| Enforcement | Guaranteed by the harness | Depends on whatever calls it |

For hard guarantees, put the logic in a script and call it from a hook. If you only need it to usually happen, a prompt-level gate that calls the script is enough.
