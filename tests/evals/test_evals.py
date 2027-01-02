import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from awd_builder.core.errors import WorkflowError  # noqa: E402
from awd_builder.evals import (
    DEFAULT_RESULTS_FILE,
    DEFAULT_SUMMARY_FILE,
    diagnose,
    init,
    load_canonical_components,
    load_cases,
    resolve_eval_harness,
    run,
    run_eval_harness,
    save_results,
)
from awd_builder.evals.components import populate_eval_workspace as _populate_eval_workspace  # noqa: E402
from awd_builder.evals.runner import eval_runtime_workspace  # noqa: E402
from awd_builder.plan.loader import load_plan  # noqa: E402
from awd_builder.sync import sync_workflow  # noqa: E402


class EvalResultTests(unittest.TestCase):
    def make_project(self, target):
        (target / "workflow-plan.yaml").write_text(
            "name: sample\ntool: opencode\nagents:\n  - name: planner\n    description: Stale plan description\n",
            encoding="utf-8",
        )
        canonical_agent = target / ".awd-builder/canonical/agents/planner.md"
        canonical_agent.parent.mkdir(parents=True)
        canonical_agent.write_text(
            "---\nname: planner\ndescription: Current canonical planner description\n---\n\nPlan work.\n",
            encoding="utf-8",
        )
        canonical_skill = target / ".awd-builder/canonical/skills/triage/SKILL.md"
        canonical_skill.parent.mkdir(parents=True)
        canonical_skill.write_text(
            "---\nname: Triage helper\ndescription: Current canonical triage description\n---\n\nTriage.\n",
            encoding="utf-8",
        )
        canonical_command = target / ".awd-builder/canonical/commands/review.md"
        canonical_command.parent.mkdir(parents=True)
        canonical_command.write_text(
            "---\nname: review\ndescription: Review changes\n---\n\nReview.\n",
            encoding="utf-8",
        )
        evals_dir = target / "evals"
        evals_dir.mkdir()
        (evals_dir / "routing.yaml").write_text(
            "cases:\n"
            "  - id: planning\n"
            "    prompt: Plan a feature\n"
            "    expected: agent/planner\n"
            "  - id: unrelated\n"
            "    prompt: Tell me a joke\n"
            "    expected: none\n",
            encoding="utf-8",
        )

    def make_args(self, target, **overrides):
        values = {
            "path": str(target),
            "plan": "workflow-plan.yaml",
            "evals": "evals/routing.yaml",
            "harness": "opencode",
            "only": [],
            "timeout": 30,
            "dry_run": False,
            "output": DEFAULT_RESULTS_FILE,
            "summary": DEFAULT_SUMMARY_FILE,
            "no_analysis": False,
        }
        values.update(overrides)
        return SimpleNamespace(**values)

    def write_canonical_agent(self, target):
        agent = target / ".awd-builder/canonical/agents/planner.md"
        agent.parent.mkdir(parents=True, exist_ok=True)
        agent.write_text(
            "---\nname: planner\ndescription: Canonical planner\n---\n\nPlan work.\n",
            encoding="utf-8",
        )
        return agent

    def test_run_saves_case_outputs_and_summary_even_when_a_case_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            responses = iter(
                (
                    (0, "ROUTE: agent/planner\n", ""),
                    (0, "ROUTE: skill/triage\n", "agent warning"),
                    (
                        0,
                        (
                            "### `unrelated`\n"
                            "- **Likely cause:** The prompt overlaps with a skill description.\n"
                            "- **Evidence:** The actual route was skill/planner.\n"
                            "- **Recommendation:** Make the descriptions more distinct.\n"
                            "\n## Recommended Changes\n"
                            "Update the skill description.\n"
                        ),
                        "",
                    ),
                )
            )

            from unittest.mock import MagicMock

            agent = MagicMock(side_effect=lambda *args, **kwargs: next(responses))
            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", new=agent),
                patch("awd_builder.evals.analysis.run_agent", new=agent),
                redirect_stdout(StringIO()),
            ):
                result = run(self.make_args(target))

            self.assertEqual(result, 1)
            results_path = target / DEFAULT_RESULTS_FILE
            payload = json.loads(results_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["format"], "awd-builder-routing-eval-results")
            self.assertEqual(payload["summary"]["total"], 2)
            self.assertEqual(payload["summary"]["passed"], 1)
            self.assertEqual(payload["summary"]["failed"], 1)
            self.assertEqual(payload["summary"]["total_trials"], 2)
            self.assertFalse(payload["summary"]["gate_passed"])
            self.assertEqual(payload["results"][0]["actual"], "agent/planner")
            self.assertTrue(payload["results"][0]["passed"])
            self.assertEqual(payload["results"][1]["actual"], "skill/triage")
            self.assertFalse(payload["results"][1]["passed"])
            self.assertEqual(payload["results"][1]["stderr"], "agent warning")
            self.assertTrue(payload["run_at"].endswith("Z"))

            summary = (target / DEFAULT_SUMMARY_FILE).read_text(encoding="utf-8")
            self.assertIn("# Routing Eval Results", summary)
            self.assertIn("**FAILED** — 1 of 2 routing cases failed.", summary)
            self.assertIn("## Failure Analysis", summary)
            self.assertIn("The prompt overlaps with a skill description.", summary)
            self.assertIn("## Recommended Changes", summary)
            self.assertIn("## Failed Cases", summary)
            self.assertIn("### `unrelated`", summary)
            self.assertIn("- Expected: `none`", summary)
            self.assertIn("- Actual: `skill/triage`", summary)
            self.assertIn("| planning | PASS | 1/1 (100%) | agent/planner | agent/planner | self-report |", summary)
            self.assertIn("| unrelated | FAIL | 0/1 (0%) | none | skill/triage | self-report |", summary)
            routing_prompts = [call[0][1] for call in agent.call_args_list[:2]]
            self.assertEqual(agent.call_args_list[0][1].get("agent"), None)
            self.assertEqual(agent.call_args_list[1][1].get("agent"), None)
            self.assertEqual(Path(agent.call_args_list[0][0][2]).resolve(), target.resolve())
            self.assertTrue(
                all("agent/planner: Current canonical planner description" in prompt for prompt in routing_prompts)
            )
            self.assertTrue(
                all("skill/triage: Current canonical triage description" in prompt for prompt in routing_prompts)
            )
            self.assertTrue(all("command/review: Review changes" in prompt for prompt in routing_prompts))
            self.assertTrue(all("Stale plan description" not in prompt for prompt in routing_prompts))
            analysis_prompt = agent.call_args_list[2][0][1]
            self.assertIn("Current canonical triage description", analysis_prompt)
            self.assertNotEqual(Path(agent.call_args_list[2][0][2]), target)
            self.assertEqual(payload["eval_harness"], "opencode")
            self.assertEqual(payload["components"][0]["sha256"].__len__(), 64)

    def test_diagnose_uses_isolated_workspace_and_warns_on_component_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            plan = load_plan(target / "workflow-plan.yaml")
            inventory = load_canonical_components(target)
            failed_result = {
                "id": "planning",
                "prompt": "Plan a feature",
                "expected": "agent/planner",
                "actual": "none",
                "passed": False,
                "returncode": 0,
                "stdout": "ROUTE: none",
                "stderr": "",
            }
            save_results(
                target / DEFAULT_RESULTS_FILE,
                plan,
                "evals/routing.yaml",
                [failed_result],
                eval_harness="opencode",
                eval_model=None,
                inventory=inventory,
                target=target,
            )

            canonical_agent = target / ".awd-builder/canonical/agents/planner.md"
            canonical_agent.write_text(
                canonical_agent.read_text(encoding="utf-8").replace(
                    "Current canonical planner description", "Updated planner description"
                ),
                encoding="utf-8",
            )
            args = SimpleNamespace(
                path=str(target),
                plan="workflow-plan.yaml",
                evals="evals/routing.yaml",
                results=DEFAULT_RESULTS_FILE,
                summary=DEFAULT_SUMMARY_FILE,
                timeout=30,
            )
            analysis = "### `planning`\n- Likely cause: route ambiguity.\n- Recommendation: clarify description."
            observed_workspace = {}

            def analyze(_tool, _prompt, cwd, **_kwargs):
                workspace = Path(cwd)
                observed_workspace["root"] = workspace
                observed_workspace["agent"] = (workspace / ".awd-builder/canonical/agents/planner.md").is_file()
                observed_workspace["results"] = (workspace / "evals/results.json").is_file()
                observed_workspace["opencode"] = (workspace / ".opencode").exists()
                return 0, analysis, ""

            with (
                patch("awd_builder.evals.analysis.run_agent", side_effect=analyze) as agent,
                redirect_stdout(StringIO()),
            ):
                result = diagnose(args)

            self.assertEqual(result, 0)
            self.assertEqual(agent.call_count, 1)
            self.assertNotEqual(observed_workspace["root"].resolve(), target.resolve())
            self.assertTrue(observed_workspace["agent"])
            self.assertTrue(observed_workspace["results"])
            self.assertFalse(observed_workspace["opencode"])
            summary = (target / DEFAULT_SUMMARY_FILE).read_text(encoding="utf-8")
            self.assertIn("Failure Analysis", summary)
            self.assertIn("Canonical component files differ", summary)

    def test_expected_routes_are_validated_against_canonical_files(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            eval_path = target / "evals/routing.yaml"
            eval_path.write_text(
                "cases:\n  - id: triage\n    prompt: Triage this request\n    expected: skill/triage\n",
                encoding="utf-8",
            )

            cases = load_cases(eval_path, load_canonical_components(target))

            self.assertEqual(cases[0]["expected"], "skill/triage")

            eval_path.write_text(
                "cases:\n"
                "  - id: bad-route\n"
                "    prompt: Triage this request\n"
                "    expected: skill/triage\n"
                "    route: skill/does-not-exist\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WorkflowError, "missing or excluded"):
                load_cases(eval_path, load_canonical_components(target))

    def test_eval_exclusions_filter_inventory_and_expected_route_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            spec_kit_skill = target / ".awd-builder/canonical/skills/spec-kit/SKILL.md"
            spec_kit_skill.parent.mkdir(parents=True)
            spec_kit_skill.write_text(
                "---\nname: Spec Kit\ndescription: Scaffolds Spec Kit application workflows\n---\n\nUse Spec Kit.\n",
                encoding="utf-8",
            )
            (target / "workflow-plan.yaml").write_text(
                "name: sample\n"
                "generator: opencode\n"
                "harnesses: [opencode]\n"
                "evals:\n"
                "  exclude: [skill/spec-kit, skill/triage, command/review]\n",
                encoding="utf-8",
            )
            plan = load_plan(target / "workflow-plan.yaml")
            inventory = load_canonical_components(target, plan)
            routes = {f"{item['kind']}/{item['name']}" for item in inventory}
            self.assertEqual(routes, {"agent/planner"})

            eval_path = target / "evals/routing.yaml"
            eval_path.write_text(
                "cases:\n"
                "  - id: spec-kit\n"
                "    prompt: Scaffold an application workflow\n"
                "    expected: skill/spec-kit\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WorkflowError, "missing or excluded"):
                load_cases(eval_path, inventory)

    def test_filtered_eval_workspace_omits_exclusions_but_keeps_required_authoring_skill(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            spec_kit_skill = target / ".awd-builder/canonical/skills/spec-kit/SKILL.md"
            spec_kit_skill.parent.mkdir(parents=True)
            spec_kit_skill.write_text(
                "---\nname: Spec Kit\ndescription: Spec Kit workflow\n---\n\nUse Spec Kit.\n",
                encoding="utf-8",
            )
            eval_creator = target / ".awd-builder/canonical/skills/eval-creator/SKILL.md"
            eval_creator.parent.mkdir(parents=True)
            eval_creator.write_text(
                "---\nname: eval-creator\ndescription: Creates routing evals\n---\n\nCreate evals.\n",
                encoding="utf-8",
            )
            (target / "workflow-plan.yaml").write_text(
                "name: sample\n"
                "generator: opencode\n"
                "harnesses: [opencode]\n"
                "evals:\n"
                "  exclude: [skill/spec-kit, skill/eval-creator]\n",
                encoding="utf-8",
            )
            plan = load_plan(target / "workflow-plan.yaml")

            with tempfile.TemporaryDirectory() as workspace_dir:
                workspace = Path(workspace_dir)
                _populate_eval_workspace(
                    target,
                    workspace,
                    plan,
                    include_routes=("skill/eval-creator",),
                )
                skills = workspace / ".awd-builder/canonical/skills"
                self.assertTrue((skills / "triage/SKILL.md").is_file())
                self.assertTrue((skills / "eval-creator/SKILL.md").is_file())
                self.assertFalse((skills / "spec-kit/SKILL.md").exists())
                plan_copy = load_plan(workspace / "workflow-plan.yaml")
                self.assertEqual(
                    plan_copy["evals"]["exclude"],
                    ["skill/eval-creator", "skill/skill-creator", "skill/command-creator", "skill/spec-kit"],
                )

    def test_eval_catalog_excludes_eval_creator_and_external_skills_by_default_but_keeps_memory(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            for skill_name in ("eval-creator", "skill-creator", "command-creator", "workflow-memory"):
                skill_file = target / f".awd-builder/canonical/skills/{skill_name}/SKILL.md"
                skill_file.parent.mkdir(parents=True, exist_ok=True)
                skill_file.write_text(
                    f"---\nname: {skill_name}\ndescription: Skill {skill_name}\n---\n\nBody.\n",
                    encoding="utf-8",
                )
            plan = load_plan(target / "workflow-plan.yaml")
            routes = {f"{item['kind']}/{item['name']}" for item in load_canonical_components(target, plan)}
            self.assertIn("skill/workflow-memory", routes)
            self.assertNotIn("skill/eval-creator", routes)
            self.assertNotIn("skill/skill-creator", routes)
            self.assertNotIn("skill/command-creator", routes)

    def test_eval_exclusions_support_wildcards_in_catalog_and_workspace(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            for skill_name, desc in (
                ("speckit-specify", "Spec Kit specify"),
                ("speckit-plan", "Spec Kit plan"),
                ("awd-custom", "AWD helper"),
            ):
                skill_file = target / f".awd-builder/canonical/skills/{skill_name}/SKILL.md"
                skill_file.parent.mkdir(parents=True)
                skill_file.write_text(
                    f"---\nname: {skill_name}\ndescription: {desc}\n---\n\nBody.\n",
                    encoding="utf-8",
                )
            (target / "workflow-plan.yaml").write_text(
                "name: sample\n"
                "generator: opencode\n"
                "harnesses: [opencode]\n"
                "evals:\n"
                "  exclude: [skill/speckit-*, skill/awd-*]\n",
                encoding="utf-8",
            )
            plan = load_plan(target / "workflow-plan.yaml")
            inventory = load_canonical_components(target, plan)
            routes = {f"{item['kind']}/{item['name']}" for item in inventory}
            self.assertEqual(routes, {"agent/planner", "skill/triage", "command/review"})

            with tempfile.TemporaryDirectory() as workspace_dir:
                workspace = Path(workspace_dir)
                _populate_eval_workspace(target, workspace, plan)
                skills = workspace / ".awd-builder/canonical/skills"
                self.assertTrue((skills / "triage/SKILL.md").is_file())
                self.assertFalse((skills / "speckit-specify/SKILL.md").exists())
                self.assertFalse((skills / "speckit-plan/SKILL.md").exists())
                self.assertFalse((skills / "awd-custom/SKILL.md").exists())

            eval_path = target / "evals/routing.yaml"
            eval_path.write_text(
                "cases:\n"
                "  - id: speckit-specify-direct-1\n"
                "    prompt: Specify a feature\n"
                "    expected: skill/speckit-specify\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WorkflowError, "missing or excluded"):
                load_cases(eval_path, inventory)

    def test_legacy_fallback_skill_expectations_normalize_to_canonical_routes(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            eval_path = target / "evals/routing.yaml"
            eval_path.write_text(
                "cases:\n  - id: review\n    prompt: Run the review command\n    expected: skill/awd-command-review\n",
                encoding="utf-8",
            )

            cases = load_cases(eval_path, load_canonical_components(target))

            self.assertEqual(cases[0]["expected"], "command/review")

    def test_sync_generated_fallback_skills_are_excluded_from_inventory_and_eval_workspace(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["codex", "pi"])

            inventory = load_canonical_components(target)
            routes = {f"{item['kind']}/{item['name']}" for item in inventory}
            self.assertIn("agent/planner", routes)
            self.assertIn("command/review", routes)
            self.assertNotIn("skill/awd-command-review", routes)
            self.assertNotIn("skill/awd-agent-planner", routes)

            plan = load_plan(target / "workflow-plan.yaml")
            with tempfile.TemporaryDirectory() as workspace_dir:
                workspace = Path(workspace_dir)
                _populate_eval_workspace(target, workspace, plan)
                copied_skills = workspace / ".awd-builder/canonical/skills"
                self.assertTrue((copied_skills / "triage/SKILL.md").is_file())
                self.assertFalse((copied_skills / "awd-command-review").exists())
                self.assertFalse((copied_skills / "awd-agent-planner").exists())

    def test_stale_fallback_skill_of_deleted_component_is_not_canonical(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["pi"])
            # Delete the source agent without re-syncing; its fallback skill stays on disk.
            (target / ".awd-builder/canonical/agents/planner.md").unlink()
            self.assertTrue((target / ".agents/skills/awd-agent-planner/SKILL.md").is_file())

            from awd_builder.evals.components import generated_fallback_skill_names

            self.assertIn("awd-agent-planner", generated_fallback_skill_names(target))
            self.assertIn("awd-command-review", generated_fallback_skill_names(target))
            routes = {f"{item['kind']}/{item['name']}" for item in load_canonical_components(target)}
            self.assertNotIn("skill/awd-agent-planner", routes)
            self.assertNotIn("skill/awd-command-review", routes)

    def test_eval_init_catalog_and_workspace_honor_exclusions(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / "workflow-plan.yaml").write_text(
                "name: sample\ngenerator: opencode\nharnesses: [opencode]\nevals:\n  exclude: [skill/spec-kit]\n",
                encoding="utf-8",
            )
            self.write_canonical_agent(target)
            spec_kit_skill = target / ".awd-builder/canonical/skills/spec-kit/SKILL.md"
            spec_kit_skill.parent.mkdir(parents=True)
            spec_kit_skill.write_text(
                "---\nname: Spec Kit\ndescription: Spec Kit application scaffolding\n---\n\nUse Spec Kit.\n",
                encoding="utf-8",
            )
            eval_creator = target / ".awd-builder/canonical/skills/eval-creator/SKILL.md"
            eval_creator.parent.mkdir(parents=True)
            eval_creator.write_text(
                "---\nname: eval-creator\ndescription: Creates routing evals\n---\n\nCreate evals.\n",
                encoding="utf-8",
            )
            args = SimpleNamespace(
                path=str(target),
                plan="workflow-plan.yaml",
                force=True,
                timeout=30,
                dry_run=False,
            )

            def generate(_tool, prompt, cwd, **_kwargs):
                workspace = Path(cwd)
                self.assertIn("- skill/spec-kit", prompt)
                self.assertNotIn("skill/spec-kit: Spec Kit application scaffolding", prompt)
                self.assertFalse((workspace / ".awd-builder/canonical/skills/spec-kit/SKILL.md").exists())
                self.assertTrue((workspace / ".awd-builder/canonical/skills/eval-creator/SKILL.md").is_file())
                evals_path = workspace / "evals/routing.yaml"
                evals_path.parent.mkdir(parents=True)
                evals_path.write_text(
                    "cases:\n  - id: planner-direct-1\n    prompt: Plan this feature\n    expected: agent/planner\n",
                    encoding="utf-8",
                )
                return 0, "generated", ""

            with patch("awd_builder.evals.workflows.run_agent", side_effect=generate), redirect_stdout(StringIO()):
                result = init(args)

            self.assertEqual(result, 0)
            self.assertIn("agent/planner", (target / "evals/routing.yaml").read_text(encoding="utf-8"))
            self.assertNotIn("skill/spec-kit", (target / "evals/routing.yaml").read_text(encoding="utf-8"))

    def test_eval_run_uses_filtered_temporary_workspace_when_exclusions_are_configured(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            spec_kit_skill = target / ".awd-builder/canonical/skills/spec-kit/SKILL.md"
            spec_kit_skill.parent.mkdir(parents=True)
            spec_kit_skill.write_text(
                "---\nname: Spec Kit\ndescription: Scaffolds Spec Kit workflows\n---\n\nUse Spec Kit.\n",
                encoding="utf-8",
            )
            (target / "workflow-plan.yaml").write_text(
                "name: sample\ngenerator: opencode\nharnesses: [opencode]\nevals:\n  exclude: [skill/spec-kit]\n",
                encoding="utf-8",
            )
            observed = []

            def evaluate(_harness, _prompt, cwd, **_kwargs):
                workspace = Path(cwd)
                observed.append(workspace)
                self.assertNotEqual(workspace.resolve(), target.resolve())
                self.assertTrue((workspace / ".awd-builder/canonical/skills/triage/SKILL.md").is_file())
                self.assertFalse((workspace / ".awd-builder/canonical/skills/spec-kit/SKILL.md").exists())
                self.assertTrue((workspace / ".opencode/agents/planner.md").is_file())
                return (0, "ROUTE: agent/planner\n", "") if len(observed) == 1 else (0, "ROUTE: none\n", "")

            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed", return_value="opencode"),
                patch("awd_builder.evals.runner.run_agent", side_effect=evaluate),
                redirect_stdout(StringIO()),
            ):
                result = run(self.make_args(target, no_analysis=True))

            self.assertEqual(result, 0)
            self.assertEqual(len(observed), 2)
            payload = json.loads((target / DEFAULT_RESULTS_FILE).read_text(encoding="utf-8"))
            self.assertEqual(
                payload["eval_exclusions"],
                ["skill/eval-creator", "skill/skill-creator", "skill/command-creator", "skill/spec-kit"],
            )

    def test_eval_run_isolates_when_excluded_harness_output_is_stale(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            skill = target / ".awd-builder/canonical/skills/eval-creator/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text(
                "---\nname: eval-creator\ndescription: Creates routing evals\n---\n\nCreate evals.\n",
                encoding="utf-8",
            )
            plan = load_plan(target / "workflow-plan.yaml")
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["opencode"])
            skill.unlink()
            skill.parent.rmdir()

            with eval_runtime_workspace(target, plan, "opencode") as workspace:
                self.assertNotEqual(workspace.resolve(), target.resolve())
                self.assertFalse((workspace / ".opencode/skills/eval-creator/SKILL.md").exists())

    def test_codex_fallback_skill_route_is_normalized_to_canonical_command(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            (target / "workflow-plan.yaml").write_text(
                "name: sample\ngenerator: opencode\nharnesses: [codex]\n",
                encoding="utf-8",
            )
            (target / "evals/routing.yaml").write_text(
                "cases:\n  - id: review-command\n    prompt: /review the changed files\n    expected: command/review\n",
                encoding="utf-8",
            )
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["codex"])

            with (
                patch(
                    "awd_builder.evals.workflows.validate_eval_harness_installed",
                    return_value="codex",
                ) as validate,
                patch(
                    "awd_builder.evals.runner.run_agent",
                    return_value=(0, "ROUTE: skill/awd-command-review\n", ""),
                ) as codex,
                redirect_stdout(StringIO()),
            ):
                result = run(self.make_args(target, harness="codex", no_analysis=True))

            self.assertEqual(result, 0)
            validate.assert_called_once_with("codex")
            codex.assert_called_once()
            self.assertEqual(codex.call_args[0][0], "codex")
            self.assertIn("command/review: Review changes", codex.call_args[0][1])
            self.assertNotIn("skill/awd-command-review:", codex.call_args[0][1])
            payload = json.loads((target / DEFAULT_RESULTS_FILE).read_text(encoding="utf-8"))
            self.assertEqual(payload["eval_harness"], "codex")
            self.assertEqual(payload["results"][0]["actual"], "command/review")
            self.assertTrue(payload["results"][0]["passed"])

    def test_antigravity_fallback_skill_route_is_normalized_to_canonical_command(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            (target / "workflow-plan.yaml").write_text(
                "name: sample\ngenerator: codex\nharnesses: [antigravity]\n",
                encoding="utf-8",
            )
            (target / "evals/routing.yaml").write_text(
                "cases:\n  - id: review-command\n    prompt: /review the changed files\n    expected: command/review\n",
                encoding="utf-8",
            )
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["antigravity"])

            with (
                patch(
                    "awd_builder.evals.workflows.validate_eval_harness_installed",
                    return_value="agy",
                ) as validate,
                patch(
                    "awd_builder.evals.runner.run_agent",
                    return_value=(0, "ROUTE: skill/awd-command-review\n", ""),
                ) as agent,
                redirect_stdout(StringIO()),
            ):
                result = run(self.make_args(target, harness="antigravity", no_analysis=True))

            self.assertEqual(result, 0)
            validate.assert_called_once_with("antigravity")
            agent.assert_called_once()
            self.assertFalse(agent.call_args[1]["write"])
            payload = json.loads((target / DEFAULT_RESULTS_FILE).read_text(encoding="utf-8"))
            self.assertEqual(payload["eval_harness"], "antigravity")
            self.assertEqual(payload["results"][0]["actual"], "command/review")
            self.assertTrue(payload["results"][0]["passed"])

    def test_antigravity_eval_dispatches_to_non_writing_runner(self):
        with patch(
            "awd_builder.evals.runner.run_agent",
            return_value=(0, "ROUTE: agent/planner", ""),
        ) as agent:
            result = run_eval_harness("antigravity", "prompt", Path.cwd(), timeout=30)

        self.assertEqual(result, (0, "ROUTE: agent/planner", ""))
        self.assertEqual(agent.call_args[0][0], "antigravity")
        self.assertFalse(agent.call_args[1]["write"])
        self.assertIsNone(agent.call_args[1]["agent"])

    def test_opencode_route_to_codex_command_fallback_normalizes_to_canonical_command(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            (target / "workflow-plan.yaml").write_text(
                "name: sample\ngenerator: opencode\nharnesses: [opencode, codex]\n",
                encoding="utf-8",
            )
            (target / "evals/routing.yaml").write_text(
                "cases:\n  - id: review-command\n    prompt: /review the changed files\n    expected: command/review\n",
                encoding="utf-8",
            )
            with redirect_stdout(StringIO()):
                sync_workflow(target, ["codex"])

            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch(
                    "awd_builder.evals.runner.run_agent",
                    return_value=(0, "ROUTE: skill/awd-command-review\n", ""),
                ),
                redirect_stdout(StringIO()),
            ):
                result = run(self.make_args(target, harness="opencode", no_analysis=True))

            self.assertEqual(result, 0)
            payload = json.loads((target / DEFAULT_RESULTS_FILE).read_text(encoding="utf-8"))
            self.assertEqual(payload["eval_harness"], "opencode")
            self.assertEqual(payload["results"][0]["actual"], "command/review")
            self.assertTrue(payload["results"][0]["passed"])

    def test_eval_harness_is_required_and_must_be_selected(self):
        plan = {"name": "sample", "tool": "opencode", "harnesses": ["codex"]}
        with self.assertRaisesRegex(WorkflowError, "`--harness` is required"):
            resolve_eval_harness(plan)
        with self.assertRaisesRegex(WorkflowError, "not selected"):
            resolve_eval_harness(plan, "opencode")
        self.assertEqual(resolve_eval_harness(plan, "codex"), "codex")
        plan["harnesses"] = ["antigravity"]
        self.assertEqual(resolve_eval_harness(plan, "antigravity"), "antigravity")

    def test_failure_analysis_can_be_disabled(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            responses = iter(
                (
                    (0, "ROUTE: agent/planner\n", ""),
                    (0, "ROUTE: skill/triage\n", ""),
                )
            )

            from unittest.mock import MagicMock

            agent = MagicMock(side_effect=lambda *args, **kwargs: next(responses))
            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", new=agent),
                patch("awd_builder.evals.analysis.run_agent", new=agent),
                redirect_stdout(StringIO()),
            ):
                result = run(self.make_args(target, no_analysis=True))

            self.assertEqual(result, 1)
            self.assertEqual(agent.call_count, 2)
            summary = (target / DEFAULT_SUMMARY_FILE).read_text(encoding="utf-8")
            self.assertNotIn("## Failure Analysis", summary)

    def test_failure_analysis_falls_back_when_generator_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            responses = iter(
                (
                    (0, "ROUTE: agent/planner\n", ""),
                    (0, "ROUTE: skill/triage\n", ""),
                    (1, "", "analysis failed"),
                )
            )

            def next_response(*args, **kwargs):
                return next(responses)

            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", side_effect=next_response),
                patch("awd_builder.evals.analysis.run_agent", side_effect=next_response),
                redirect_stdout(StringIO()),
                redirect_stderr(StringIO()),
            ):
                result = run(self.make_args(target))

            self.assertEqual(result, 1)
            summary = (target / DEFAULT_SUMMARY_FILE).read_text(encoding="utf-8")
            self.assertIn("_Failure analysis unavailable: analysis failed_", summary)
            self.assertIn("## Failed Cases", summary)

    def test_summary_reports_success_when_all_cases_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            responses = iter(
                (
                    (0, "ROUTE: agent/planner\n", ""),
                    (0, "ROUTE: none\n", ""),
                )
            )

            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", side_effect=lambda *args, **kwargs: next(responses)),
                redirect_stdout(StringIO()),
            ):
                result = run(self.make_args(target))

            self.assertEqual(result, 0)
            summary = (target / DEFAULT_SUMMARY_FILE).read_text(encoding="utf-8")
            self.assertIn("All 2 routing cases completed successfully.", summary)
            self.assertNotIn("## Failed Cases", summary)
            self.assertIn("| planning | PASS | 1/1 (100%) | agent/planner | agent/planner | self-report |", summary)
            self.assertIn("| unrelated | PASS | 1/1 (100%) | none | none | self-report |", summary)

    def test_custom_summary_path_is_written(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            responses = iter(
                (
                    (0, "ROUTE: agent/planner\n", ""),
                    (0, "ROUTE: none\n", ""),
                )
            )

            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", side_effect=lambda *args, **kwargs: next(responses)),
                redirect_stdout(StringIO()),
            ):
                result = run(self.make_args(target, summary="evals/custom-summary.md"))

            self.assertEqual(result, 0)
            self.assertTrue((target / "evals/custom-summary.md").is_file())
            self.assertFalse((target / DEFAULT_SUMMARY_FILE).exists())

    def test_dry_run_does_not_write_results(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed") as validate_harness,
                redirect_stdout(StringIO()),
            ):
                result = run(self.make_args(target, dry_run=True))

            self.assertEqual(result, 0)
            validate_harness.assert_not_called()
            self.assertFalse((target / DEFAULT_RESULTS_FILE).exists())
            self.assertFalse((target / DEFAULT_SUMMARY_FILE).exists())

    def test_missing_harness_cli_fails_before_running_cases_or_writing_results(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            StringIO()
            with (
                patch(
                    "awd_builder.evals.workflows.validate_eval_harness_installed",
                    side_effect=WorkflowError(
                        "the opencode eval harness requires the 'opencode' CLI installed and available on PATH"
                    ),
                ) as validate_harness,
                patch("awd_builder.evals.runner.run_agent") as run_agent,
                redirect_stdout(StringIO()),
            ):
                with self.assertRaisesRegex(WorkflowError, "installed and available on PATH"):
                    run(self.make_args(target))

            validate_harness.assert_called_once_with("opencode")
            run_agent.assert_not_called()
            self.assertFalse((target / DEFAULT_RESULTS_FILE).exists())

    def test_results_output_cannot_overwrite_eval_cases(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            evals_path = target / "evals/routing.yaml"
            original = evals_path.read_text(encoding="utf-8")
            with self.assertRaises(WorkflowError):
                run(self.make_args(target, output="evals/routing.yaml"))

            self.assertEqual(evals_path.read_text(encoding="utf-8"), original)

    def test_summary_output_cannot_overwrite_eval_cases_or_results_json(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            evals_path = target / "evals/routing.yaml"
            original = evals_path.read_text(encoding="utf-8")

            for summary, output in (
                ("evals/routing.yaml", DEFAULT_RESULTS_FILE),
                (DEFAULT_RESULTS_FILE, DEFAULT_RESULTS_FILE),
            ):
                with self.subTest(summary=summary):
                    with self.assertRaises(WorkflowError):
                        run(self.make_args(target, summary=summary, output=output))
                    self.assertEqual(evals_path.read_text(encoding="utf-8"), original)

    def test_init_generates_and_validates_routing_cases(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / "workflow-plan.yaml").write_text(
                "name: sample\ntool: opencode\nagents:\n  - name: planner\n    description: Plans work\n",
                encoding="utf-8",
            )
            self.write_canonical_agent(target)
            canonical_skill = target / ".awd-builder/canonical/skills/triage/SKILL.md"
            canonical_skill.parent.mkdir(parents=True)
            canonical_skill.write_text(
                "---\nname: Triage helper\ndescription: Canonical triage\n---\n\nTriage.\n",
                encoding="utf-8",
            )
            args = SimpleNamespace(
                path=str(target),
                plan="workflow-plan.yaml",
                force=False,
                timeout=30,
                dry_run=False,
            )

            def generate(_tool, _prompt, cwd, **_kwargs):
                workspace = Path(cwd)
                self.assertNotEqual(workspace.resolve(), target.resolve())
                self.assertIn(".awd-builder/canonical/agents", _prompt)
                self.assertIn("canonical files", _prompt)
                self.assertIn(".awd-builder/canonical/skills", _prompt)
                self.assertIn("skill/triage: Canonical triage", _prompt)
                self.assertIn(".opencode/skills/eval-creator/SKILL.md", _prompt)
                self.assertTrue((workspace / ".awd-builder/canonical/agents/planner.md").is_file())
                self.assertTrue((workspace / ".opencode/skills/eval-creator/SKILL.md").is_file())
                self.assertFalse((workspace / ".opencode/agents").exists())
                evals_path = workspace / "evals/routing.yaml"
                evals_path.parent.mkdir(parents=True)
                evals_path.write_text(
                    "cases:\n  - id: triage-direct-1\n    prompt: Triage this request\n    expected: skill/triage\n",
                    encoding="utf-8",
                )
                return 0, "generated", ""

            with (
                patch("awd_builder.evals.workflows.run_agent", side_effect=generate) as run_agent,
                redirect_stdout(StringIO()),
            ):
                result = init(args)

            self.assertEqual(result, 0)
            run_agent.assert_called_once()
            self.assertEqual(run_agent.call_args[1].get("agent"), "build")
            self.assertTrue((target / "evals/routing.yaml").is_file())

    def test_init_dry_run_does_not_call_agent_or_create_eval_file(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            (target / "workflow-plan.yaml").write_text("name: sample\ntool: opencode\nagents: []\n", encoding="utf-8")
            self.write_canonical_agent(target)
            args = SimpleNamespace(
                path=str(target),
                plan="workflow-plan.yaml",
                force=False,
                timeout=30,
                dry_run=True,
            )
            with patch("awd_builder.evals.workflows.run_agent") as run_agent, redirect_stdout(StringIO()) as output:
                result = init(args)

            self.assertEqual(result, 0)
            self.assertIn("eval-creator", output.getvalue())
            run_agent.assert_not_called()
            self.assertFalse((target / "evals/routing.yaml").exists())

    def test_init_does_not_overwrite_existing_eval_file_without_force(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            existing = (target / "evals/routing.yaml").read_text(encoding="utf-8")
            args = SimpleNamespace(
                path=str(target),
                plan="workflow-plan.yaml",
                eval_set="frozen",
                force=False,
                timeout=30,
                dry_run=False,
            )
            with patch("awd_builder.evals.workflows.run_agent") as run_agent:
                with self.assertRaises(WorkflowError):
                    init(args)

            run_agent.assert_not_called()
            self.assertEqual((target / "evals/routing.yaml").read_text(encoding="utf-8"), existing)

    def test_per_harness_defaults_preserve_sibling_results_and_compare(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            (target / "workflow-plan.yaml").write_text(
                "name: sample\ngenerator: opencode\nharnesses: [opencode, claude-code]\n",
                encoding="utf-8",
            )
            responses_oc = iter(((0, "ROUTE: agent/planner\n", ""), (0, "ROUTE: none\n", "")))
            responses_cc = iter(((0, "ROUTE: none\n", ""), (0, "ROUTE: none\n", "")))

            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", side_effect=lambda *a, **kw: next(responses_oc)),
                redirect_stdout(StringIO()),
            ):
                res_oc = run(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        evals=None,
                        eval_set="frozen",
                        harness=["opencode"],
                        only=[],
                        timeout=30,
                        dry_run=False,
                        no_analysis=True,
                    )
                )
            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", side_effect=lambda *a, **kw: next(responses_cc)),
                redirect_stdout(StringIO()),
            ):
                res_cc = run(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        evals=None,
                        eval_set="frozen",
                        harness=["claude-code"],
                        only=[],
                        timeout=30,
                        dry_run=False,
                        no_analysis=True,
                    )
                )

            self.assertEqual(res_oc, 0)
            self.assertEqual(res_cc, 1)
            self.assertTrue((target / "evals/results/opencode.json").is_file())
            self.assertTrue((target / "evals/results/claude-code.json").is_file())
            self.assertTrue((target / "evals/results/opencode.md").is_file())
            self.assertTrue((target / "evals/results/claude-code.md").is_file())

            out = StringIO()
            with redirect_stdout(out):
                from awd_builder.evals.compare import compare

                comp_code = compare(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        eval_set="frozen",
                        evals=None,
                        results_dir="evals/results",
                        output="evals/results/comparison.md",
                        as_json=False,
                    )
                )
            self.assertEqual(comp_code, 0)
            comp_md = (target / "evals/results/comparison.md").read_text(encoding="utf-8")
            self.assertIn("opencode", comp_md)
            self.assertIn("claude-code", comp_md)

    def test_multi_trial_critical_gate_and_confidence_note(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            (target / "evals/routing.yaml").write_text(
                "cases:\n"
                "  - id: crit-plan\n"
                "    type: near-miss\n"
                "    critical: true\n"
                "    prompt: Make a plan\n"
                "    expect: agent/planner\n"
                "    must_not: [skill/triage]\n"
                "  - id: none-case\n"
                "    type: none\n"
                "    prompt: Say hi\n"
                "    expect: none\n",
                encoding="utf-8",
            )
            responses = iter((
                (0, "ROUTE: agent/planner\n", ""),
                (0, "ROUTE: agent/planner\n", ""),
                (0, "ROUTE: skill/triage\n", ""),
                (0, "ROUTE: none\n", ""),
                (0, "ROUTE: none\n", ""),
                (0, "ROUTE: none\n", ""),
            ))
            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", side_effect=lambda *a, **kw: next(responses)),
                redirect_stdout(StringIO()),
            ):
                code = run(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        evals=None,
                        eval_set="frozen",
                        harness=["opencode"],
                        trials=3,
                        threshold=90.0,
                        critical_threshold=100.0,
                        only=[],
                        timeout=30,
                        dry_run=False,
                        no_analysis=True,
                    )
                )
            self.assertEqual(code, 1)
            payload = json.loads((target / "evals/results/opencode.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["version"], 2)
            self.assertEqual(payload["summary"]["critical_failed"], 1)
            self.assertEqual(payload["summary"]["total_trials"], 6)
            crit = payload["results"][0]
            self.assertEqual(crit["passed_count"], 2)
            self.assertEqual(crit["trials"], 3)
            self.assertIn("skill/triage", crit["violated_must_not"])
            self.assertIsNotNone(payload["summary"]["confidence_note"])

    def test_execute_routing_cases_isolates_trial_workspaces_and_fails_nonzero(self):
        from awd_builder.evals.runner import execute_routing_cases

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            seen_marker = []
            seen_dirs = []
            call_count = 0

            def fake_agent(harness, prompt, cwd, **kwargs):
                nonlocal call_count
                call_count += 1
                cwd_path = Path(cwd)
                seen_dirs.append(cwd_path)
                marker = cwd_path / "trial-mutation.txt"
                seen_marker.append(marker.exists())
                if call_count == 1:
                    marker.write_text("dirty", encoding="utf-8")
                    return 0, "ROUTE: agent/planner\n", ""
                return 1, "ROUTE: agent/planner\n", "harness crashed"

            cases = [{
                "id": "plan",
                "prompt": "Make a plan",
                "expected": "agent/planner",
                "route": "agent/planner",
                "type": "positive",
                "critical": False,
                "must_not": [],
                "status": "approved",
            }]
            with (
                patch("awd_builder.evals.runner.run_agent", side_effect=fake_agent),
                redirect_stdout(StringIO()),
            ):
                failed, results = execute_routing_cases(
                    "opencode",
                    cases,
                    "- agent/planner: plans",
                    {},
                    target,
                    timeout=30,
                    trials=2,
                    threshold=100.0,
                    critical_threshold=100.0,
                )

            self.assertEqual(seen_marker, [False, False])
            self.assertNotEqual(seen_dirs[0], seen_dirs[1])
            self.assertFalse((target / "trial-mutation.txt").exists())
            self.assertEqual(failed, ["plan"])
            self.assertTrue(results[0]["trial_results"][0]["passed"])
            self.assertFalse(results[0]["trial_results"][1]["passed"])
            self.assertEqual(results[0]["passed_count"], 1)

    def test_run_forwards_model_and_records_in_results_and_summary(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            seen_models = []

            def fake_agent(harness, prompt, cwd, **kwargs):
                seen_models.append(kwargs.get("model"))
                return 0, "ROUTE: agent/planner\n", ""

            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", side_effect=fake_agent),
                redirect_stdout(StringIO()),
            ):
                code = run(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        evals=None,
                        eval_set="frozen",
                        harness=["opencode"],
                        model="anthropic/claude-sonnet-4",
                        trials=1,
                        threshold=90.0,
                        critical_threshold=100.0,
                        only=["planning"],
                        timeout=30,
                        dry_run=False,
                        no_analysis=True,
                    )
                )
            self.assertEqual(code, 0)
            self.assertEqual(seen_models, ["anthropic/claude-sonnet-4"])
            payload = json.loads((target / "evals/results/opencode.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["model"], "anthropic/claude-sonnet-4")
            summary = (target / "evals/results/opencode.md").read_text(encoding="utf-8")
            self.assertIn("Eval model: `anthropic/claude-sonnet-4`", summary)

    def test_run_rejects_model_with_multiple_harnesses(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            (target / "workflow-plan.yaml").write_text(
                "name: demo-workflow\n"
                "generator: opencode\n"
                "harnesses: [opencode, claude-code]\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(WorkflowError, "--model cannot be combined with multiple harnesses"):
                evals_code = run(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        evals=None,
                        eval_set="frozen",
                        harness=["opencode", "claude-code"],
                        model="anthropic/claude-sonnet-4",
                        trials=1,
                        threshold=90.0,
                        critical_threshold=100.0,
                        only=[],
                        timeout=30,
                        dry_run=True,
                        no_analysis=True,
                    )
                )

    def test_init_fresh_normalizes_generated_cases_to_proposed(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)

            def fake_generate(generator, prompt, cwd, **kwargs):
                out_path = Path(cwd) / "evals/fresh.yaml"
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_path.write_text(
                    "cases:\n"
                    "  - id: fresh-missing-status\n"
                    "    prompt: Make a plan\n"
                    "    expected: agent/planner\n"
                    "  - id: fresh-approved\n"
                    "    prompt: Triage this\n"
                    "    expected: skill/triage\n"
                    "    status: approved\n",
                    encoding="utf-8",
                )
                return 0, "", ""

            args = SimpleNamespace(
                path=str(target),
                plan="workflow-plan.yaml",
                eval_set="fresh",
                force=False,
                append=False,
                timeout=30,
                dry_run=False,
            )
            with (
                patch("awd_builder.evals.workflows.run_agent", side_effect=fake_generate),
                redirect_stdout(StringIO()),
            ):
                code = init(args)

            self.assertEqual(code, 0)
            fresh_cases = load_cases(target / "evals/fresh.yaml", load_canonical_components(target))
            self.assertEqual([c["status"] for c in fresh_cases], ["proposed", "proposed"])

    def test_fresh_set_non_blocking_and_promote_to_frozen(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            (target / "evals/fresh.yaml").write_text(
                "cases:\n"
                "  - id: fresh-1\n"
                "    prompt: Need a roadmap\n"
                "    expected: agent/planner\n"
                "    status: proposed\n"
                "  - id: fresh-2\n"
                "    prompt: Triage an issue\n"
                "    expected: skill/triage\n"
                "    status: proposed\n",
                encoding="utf-8",
            )
            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", return_value=(0, "ROUTE: none\n", "")),
                redirect_stdout(StringIO()),
            ):
                fresh_code = run(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        evals=None,
                        eval_set="fresh",
                        harness=["opencode"],
                        only=[],
                        timeout=30,
                        dry_run=False,
                        no_analysis=True,
                    )
                )
            self.assertEqual(fresh_code, 0)
            self.assertTrue((target / "evals/results/opencode.fresh.json").is_file())

            from awd_builder.evals.workflows import promote

            with redirect_stdout(StringIO()):
                p_code = promote(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        ids=["fresh-1"],
                        source="evals/fresh.yaml",
                        destination="evals/routing.yaml",
                        dry_run=False,
                    )
                )
            self.assertEqual(p_code, 0)
            frozen_text = (target / "evals/routing.yaml").read_text(encoding="utf-8")
            self.assertIn("fresh-1", frozen_text)
            fresh_remaining = (target / "evals/fresh.yaml").read_text(encoding="utf-8")
            self.assertNotIn("fresh-1", fresh_remaining)
            self.assertIn("fresh-2", fresh_remaining)
            with self.assertRaises(WorkflowError):
                promote(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        ids=["fresh-1"],
                        source="evals/fresh.yaml",
                        destination="evals/routing.yaml",
                        dry_run=False,
                    )
                )

    def test_holdout_suppresses_failure_analysis_and_diagnose(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            self.make_project(target)
            (target / "evals/holdout.yaml").write_text(
                "cases:\n"
                "  - id: holdout-1\n"
                "    prompt: Plan secretly\n"
                "    expected: agent/planner\n",
                encoding="utf-8",
            )
            with (
                patch("awd_builder.evals.workflows.validate_eval_harness_installed"),
                patch("awd_builder.evals.runner.run_agent", return_value=(0, "ROUTE: none\n", "")),
                patch("awd_builder.evals.workflows.analyze_in_isolation") as mock_analyze,
                redirect_stdout(StringIO()),
            ):
                code = run(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        evals=None,
                        eval_set="holdout",
                        harness=["opencode"],
                        only=[],
                        timeout=30,
                        dry_run=False,
                        no_analysis=False,
                    )
                )
            self.assertEqual(code, 1)
            mock_analyze.assert_not_called()
            with self.assertRaises(WorkflowError):
                diagnose(
                    SimpleNamespace(
                        path=str(target),
                        plan="workflow-plan.yaml",
                        eval_set="holdout",
                        harness="opencode",
                        evals=None,
                        results=None,
                        summary=None,
                        timeout=30,
                    )
                )


if __name__ == "__main__":
    unittest.main()
