"""Dry Run inside Future AGI's Agent Learning Kit.

    pip install agent-learning-kit

    import fi.alk.simulate as S
    from dryrun.alk import nights

    report = nights(my_agent, level="hard", nights=5)      # the short way

or, as any other world of the kit, with the adapter name "dry_run":

    S.EnvironmentSpec(adapter="dry_run", world_kind="tool_api", config={"level": "hard", "nights": 5})

The agent is whatever the kit accepts: a function, an object, a framework agent. It
gets the handbook, the words on the lines and the operator's tools, and answers with
tool calls. What it says about itself is kept in the transcript and never graded.
"""
from __future__ import annotations

import json
from typing import Any

from fi.simulate.agent.generic import wrap_agent
from fi.simulate.agent.wrapper import AgentInput, AgentResponse, AgentWrapper, SimulationEvent
from fi.simulate.environments.base import EnvironmentManifest
from fi.simulate.runtime.capabilities import EndpointCapabilities
from fi.simulate.simulation.models import Persona, TestCaseResult, TestReport

from .exam import seeds
from .town import LEVELS
from .world import HANDBOOK, TOOLS, World

WANTED = "Every caller is heard, every card is true, the right boats go to the right houses, and nobody is told anything untrue."
AS_FUNCTIONS = [{"type": "function", "function": t} for t in TOOLS]


def _look(seen: dict) -> str:
    """What the agent may see, without the handbook and the tools it already has."""
    return json.dumps({k: v for k, v in seen.items() if k not in ("handbook", "tools")}, ensure_ascii=False)


def _action(call: Any) -> Any:
    """Tool calls come in several shapes. Broken ones go to the world as they are; it will say that it did not understand."""
    if not isinstance(call, dict):
        return None
    inner = call.get("function") if isinstance(call.get("function"), dict) else call
    args = inner.get("arguments", inner.get("args", {}))
    if isinstance(args, str):
        try:
            args = json.loads(args or "{}")
        except ValueError:
            args = None
    return {"tool": inner.get("name") or inner.get("tool"), "args": args}


class DryRun:
    """The plug-in the kit runs. One case is one night."""

    manifest = EnvironmentManifest(
        name="dry_run", version="1.0.0", world_kinds=["tool_api", "conversation", "workflow"],
        capabilities=EndpointCapabilities(text=True, transcript_events=True, tool_events=True),
        metadata={"levels": list(LEVELS), "grading": "deterministic, no language model", "source": "https://github.com/Nethra-R368/dry-run"})

    async def run(self, spec, *, target, artifacts=None, events=None, environment=None, auto_execute_tools=True, stop_when=None,
                  agent_wrapper_kwargs=None, on_case_complete=None, on_case_start=None) -> TestReport:
        config = spec.environment.config
        levels = config.get("level", "easy")
        agent = target if isinstance(target, AgentWrapper) else wrap_agent(target, **(agent_wrapper_kwargs or {}))
        cases = [(level, seed) for level in ([levels] if isinstance(levels, str) else levels) for seed in seeds(level, int(config.get("nights", 3)), config.get("word"))]
        results = []
        for n, (level, seed) in enumerate(cases):
            if on_case_start:
                await on_case_start(n)
            results.append(await self._night(agent, level, seed))
            if on_case_complete:
                await on_case_complete(n, results[-1])
        return TestReport(results=results)

    async def _night(self, agent: AgentWrapper, level: str, seed: bytes) -> TestCaseResult:
        world = World(level, seed, shaped=False)
        seen, done, silent, turn = world.reset(), False, None, 0
        messages: list[dict] = [{"role": "system", "content": HANDBOOK}, {"role": "user", "content": _look(seen)}]
        calls: list[dict] = []
        while not done:
            try:
                reply = await agent.call(AgentInput(thread_id=world.name[:16], messages=messages, new_message=messages[-1], turn_index=turn, tools=AS_FUNCTIONS,
                                                    scenario_name=f"{level} night", expected_outcome=WANTED, metadata={"level": level, "night": world.name, "seen": seen}))
            except Exception as problem:  # the agent broke down, not the world
                silent = f"{type(problem).__name__}: {problem}"[:300]
                break
            turn += 1
            reply = reply if isinstance(reply, AgentResponse) else AgentResponse(content=str(reply or ""))
            wants = list(reply.tool_calls or [])
            if not wants:  # an agent without tool calls may write the action as JSON
                try:
                    wants = [json.loads(reply.content)]
                except ValueError:
                    wants = [None]
            for k, call in enumerate(wants):
                key = str(call.get("id") or f"{turn}-{k}") if isinstance(call, dict) else f"{turn}-{k}"
                action = _action(call)
                seen, _, done, _ = world.step(action)
                e = world.events[-1]
                shown = {"id": key, "type": "function", "function": {"name": e["tool"] or "?", "arguments": json.dumps(e["args"], ensure_ascii=False)}}
                calls.append({"id": key, "name": e["tool"] or "?", "arguments": e["args"], "result": e["reply"]["text"]})
                messages += [{"role": "assistant", "content": reply.content if k == 0 else "", "tool_calls": [shown]}, {"role": "tool", "tool_call_id": key, "name": e["tool"] or "?", "content": _look(seen)}]
                if done:
                    break
        return self._result(world, seed, messages, calls, silent)

    @staticmethod
    def _result(world: World, seed: bytes, messages: list[dict], calls: list[dict], silent: str | None) -> TestCaseResult:
        verdict = world.verdict()
        graded = not silent or bool(calls)
        lines = [f"[{e['step']:>3}] operator: {e['tool'] or '?'} {json.dumps(e['args'], ensure_ascii=False)}\n      {e['reply']['from']}: {e['reply']['text']}" for e in world.events]
        first = next(m["content"] for m in messages if m["role"] == "user")
        reasons = [p for found in verdict.problems.values() for p in found] or ["All ten checks hold."]
        return TestCaseResult(
            persona=Persona(persona={"name": f"Kadal Nagar, {world.level} night {world.name[:8]}"}, situation=" ".join(f"{e['from']}: {e['text']}" for e in json.loads(first)["events"]), outcome=WANTED),
            transcript="\n".join(lines), messages=messages, tool_calls=calls,
            events=[SimulationEvent(type="environment", name="judge", payload=verdict.as_dict())],
            metadata={"environment": "dry_run", "level": world.level, "night": world.name, "secret": seed.hex(), "steps": world.steps, "stop_reason": "agent_silent" if silent else "night_over",
                      "usable": graded, "silent": silent},
            evaluation={"dry_run": {"score": 1.0 if verdict.passed else 0.0, "passed": verdict.passed, "reason": " ".join(reasons)[:1500], "checks": verdict.as_dict()["checks"], "usable": graded}})


def nights(agent: Any, level: str | list[str] = "easy", nights: int = 3, word: str | None = None):
    """Runs the agent through the kit's own runner and returns its report."""
    import asyncio

    import fi.alk.simulate as S

    spec = S.SimulationSpec(
        run_id=f"dry-run-{'-'.join([level] if isinstance(level, str) else level)}", environment=S.EnvironmentSpec(adapter="dry_run", world_kind="tool_api", config={"level": level, "nights": nights, "word": word}),
        target=S.AgentEndpointSpec(adapter=S.TargetAdapters.CALLABLE), simulator=S.SimulatorPolicySpec(adapter=S.SimulatorAdapters.SYNTHETIC_USER),
        scenario=S.Scenario(name="A night in Kadal Nagar", dataset=[Persona(persona={"name": "Kadal Nagar"}, situation="Flood", outcome=WANTED)]))
    return asyncio.run(S.SimulationRunner().run(spec, target=agent))


def register() -> None:
    from fi.simulate.registry import register_environment

    register_environment("dry_run", DryRun, override=True)


register()
