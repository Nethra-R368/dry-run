"""Every night of a language model as a trace in Future AGI: what it heard, what it wanted to do,
what the check refused, what happened, and what the judge says about it.

    pip install fi-instrumentation-otel .
    python examples/futureagi_traces.py --level hard --nights 3 --word monsoon
    python examples/futureagi_traces.py --level hard --nights 3 --word monsoon --bare

FI_API_KEY, FI_SECRET_KEY and LLM_API_KEY (LLM_BASE_URL, LLM_MODEL) come from the environment or
from a .env file in this folder. Without Future AGI keys: --file traces.jsonl writes the spans to a file.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "agents")]

import llm  # noqa: E402
from dryrun.exam import seeds  # noqa: E402
from dryrun.town import LEVELS  # noqa: E402
from dryrun.world import World  # noqa: E402

PROJECT = "dry-run-night-operator"


def keys() -> None:
    """The two Future AGI keys from .env, unless they are set already. They are never printed."""
    file = ROOT / ".env"
    for row in file.read_text(encoding="utf-8-sig").splitlines() if file.exists() else []:
        name, _, value = row.partition("=")
        if name.strip() in ("FI_API_KEY", "FI_SECRET_KEY", "FI_BASE_URL") and value.strip():
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def night(tracer, level: str, seed: bytes, model, guard: bool) -> bool:
    world = World(level, seed, shaped=False)
    seen = world.reset()

    def ask(messages: list[dict]) -> str:
        with tracer.start_as_current_span("plan", fi_span_kind="llm") as span:
            before = dict(getattr(model, "used", {}))
            span.set_input(messages[1]["content"])
            span.set_attribute("gen_ai.request.model", getattr(model, "s", {}).get("LLM_MODEL", "pretend"))
            answer = model(messages)
            span.set_output(answer)
            after = getattr(model, "used", {})
            for name, key in (("input", "tokens_in"), ("output", "tokens_out")):
                if key in after:
                    span.set_attribute(f"gen_ai.usage.{name}_tokens", after[key] - before.get(key, 0))
            return answer

    with tracer.start_as_current_span(f"{level} night {world.name[:8]}", fi_span_kind="agent") as whole:
        whole.set_input("\n".join(f"{e['from']}: {e['text']}" for e in seen["events"]))
        whole.set_attribute("dry_run.level", level)
        whole.set_attribute("dry_run.night", world.name)
        whole.set_attribute("dry_run.check", guard)
        operator, done = llm.Operator(seen, ask, guard), False
        while not done:
            told = len(operator.log)
            action = operator.next()
            for row in operator.log[told:]:
                if "check: " in row and not row.startswith(("line", "you: ")):
                    wanted, _, why = row.partition("check: ")
                    with tracer.start_as_current_span("the check refuses", fi_span_kind="guardrail") as span:
                        span.set_input(wanted.strip() or "a fact without a true quote")
                        span.set_output(why)
            with tracer.start_as_current_span(action["tool"], fi_span_kind="tool") as span:
                span.set_tool(name=action["tool"], parameters=action["args"])
                seen, _, done, _ = world.step(action)
                reply = world.events[-1]["reply"]
                span.set_input(json.dumps(action["args"], ensure_ascii=False))
                span.set_output(f"{reply['from']}: {reply['text']}")
            operator.remember(action, seen)
        verdict = world.verdict()
        problems = [p for found in verdict.problems.values() for p in found]
        with tracer.start_as_current_span("judge", fi_span_kind="evaluator") as span:
            span.set_input(json.dumps(seen["cards"], ensure_ascii=False))
            span.set_output("\n".join(problems) or "All ten checks hold.")
            span.set_attribute("gen_ai.evaluation.name", "dry_run")
            span.set_attribute("gen_ai.evaluation.score.value", float(verdict.passed))
            span.set_attribute("gen_ai.evaluation.score.label", "passed" if verdict.passed else "not passed")
            for check in verdict.as_dict()["checks"]:
                span.set_attribute(f"dry_run.{check['check']}", check["ok"])
        whole.set_output(("PASSED. " if verdict.passed else "NOT PASSED. ") + " ".join(problems[:4]))
    return verdict.passed


def start(exporter=None, name: str = PROJECT):
    from fi_instrumentation import FITracer, register
    from fi_instrumentation.fi_types import ProjectType
    from fi_instrumentation.instrumentation import TraceConfig

    provider = register(project_name=name, project_type=ProjectType.OBSERVE, span_exporter=exporter, batch=exporter is None, verbose=False)
    return provider, FITracer(provider.get_tracer("dry-run"), config=TraceConfig())


if __name__ == "__main__":
    o = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    o.add_argument("--level", choices=LEVELS, default="medium")
    o.add_argument("--nights", type=int, default=3)
    o.add_argument("--word", help="the same nights every time")
    o.add_argument("--bare", action="store_true", help="without the check")
    o.add_argument("--file", help="write the spans to this file, no Future AGI key needed")
    o = o.parse_args()
    keys()
    exporter = None
    if o.file:
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter

        exporter = ConsoleSpanExporter(out=open(o.file, "w", encoding="utf-8"), formatter=lambda span: json.dumps(json.loads(span.to_json())) + "\n")
    elif not (os.environ.get("FI_API_KEY") and os.environ.get("FI_SECRET_KEY")):
        sys.exit("FI_API_KEY and FI_SECRET_KEY are missing. Put them into .env, or use --file traces.jsonl")
    provider, tracer = start(exporter)
    model = llm.Model()
    passed = 0
    for n, seed in enumerate(seeds(o.level, o.nights, o.word), 1):
        good = night(tracer, o.level, seed, model, not o.bare)
        passed += good
        print(f"night {n}: {'passed' if good else 'not passed'}", flush=True)
    provider.force_flush()
    print(f"{passed} of {o.nights} passed. {model.used}. " + (f"Spans: {o.file}" if o.file else f"Traces: app.futureagi.com, project {PROJECT}"))
