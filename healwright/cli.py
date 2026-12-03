"""Command line: healwright run | plan | export | inspect."""

from __future__ import annotations

import sys
from pathlib import Path

import click

from .llm import LLMError, default_provider
from .planner import export_pytest, plan
from .report import write_html
from .runner import DEFAULT_PROBE_MS, SLOW_STEP_S, Runner, run_file
from .spec import TestSpec

ICONS = {"ok": "PASS ", "resolved": "FOUND", "healed": "HEAL ", "failed": "FAIL "}


def _provider():
    try:
        return default_provider()
    except RuntimeError as e:  # misconfigured env vars -> clean message, no traceback
        raise click.ClickException(str(e)) from e


@click.group()
def main() -> None:
    """Healwright: self-healing Playwright tests written in plain English."""


@main.command()
@click.argument("spec_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--base-url", help="Prefix for relative goto URLs (overrides the spec).")
@click.option("--update", is_flag=True, help="Save found/healed selectors back into the spec (only if the run passes).")
@click.option("--no-llm", is_flag=True, help="Heuristic healing only, even if ANTHROPIC_API_KEY is set.")
@click.option("--headed", is_flag=True, help="Show the browser window.")
@click.option("--report", "report_path", type=click.Path(dir_okay=False), help="Write a JSON report here.")
@click.option("--html", "html_path", type=click.Path(dir_okay=False),
              help="Write a visual HTML report (with screenshots) here.")
@click.option("--probe-ms", type=click.IntRange(0, 60000), default=DEFAULT_PROBE_MS, show_default=True,
              help="How long a saved selector may take to appear before healing starts. "
                   "Lower = faster heals; raise it for slow apps.")
def run(spec_path, base_url, update, no_llm, headed, report_path, html_path, probe_ms) -> None:
    """Run a test spec, healing broken selectors."""
    provider = None if no_llm else _provider()
    click.echo(f"LLM healing: {f'on ({provider.name}, {provider.model})' if provider else 'off'}")
    report = run_file(spec_path, base_url=base_url, update=update, provider=provider, headed=headed,
                      capture=bool(html_path), probe_ms=probe_ms)

    for s in report.steps:
        line = f"[{ICONS[s.status]}] {s.index + 1}. {s.action:<14} {s.intent}"
        if s.status in ("healed", "resolved"):
            line += f"\n           -> {s.selector}  ({s.method}, confidence {s.confidence})"
            if s.old_selector:
                line += f"\n           was {s.old_selector}"
        if s.error:
            line += f"\n           {s.error}"
        if s.duration_s > SLOW_STEP_S:
            line += f"\n           slow: this step took {s.duration_s}s (slow site or network?)"
        click.echo(line)

    click.echo(f"\n{'PASSED' if report.passed else 'FAILED'} in {report.duration_s}s, "
               f"{len(report.healed)} step(s) found/healed")
    if report.passed and report.healed and not update:
        click.echo("Tip: re-run with --update to save the new selectors into the spec.")
    if report_path:
        Path(report_path).write_text(report.to_json(), encoding="utf-8")
    if html_path:
        write_html(report, html_path)
        click.echo(f"HTML report: {Path(html_path).resolve()}")
    sys.exit(0 if report.passed else 1)


@main.command("plan")
@click.argument("description")
@click.option("--url", help="Start URL to open first.")
@click.option("-o", "--out", required=True, type=click.Path(dir_okay=False), help="Spec file to write.")
def plan_cmd(description, url, out) -> None:
    """Turn a plain-English DESCRIPTION into a test spec (needs an LLM; see README)."""
    provider = _provider()
    if not provider:
        raise click.ClickException(
            "No LLM configured. Free option: set GEMINI_API_KEY, or HEALWRIGHT_PROVIDER=ollama. See README.")
    click.echo(f"Using {provider.name} ({provider.model})")
    try:
        spec = plan(description, provider, start_url=url)
    except LLMError as e:
        raise click.ClickException(f"{provider.name} failed: {e}") from e
    except (ValueError, KeyError) as e:  # model replied, but not with usable JSON
        raise click.ClickException(f"{provider.name} gave an answer we couldn't read: {e}") from e
    spec.save(out)
    click.echo(f"Wrote {len(spec.steps)} steps to {out}. Run it with --update to find selectors.")


@main.command()
@click.argument("spec_path", type=click.Path(exists=True, dir_okay=False))
@click.option("-o", "--out", required=True, type=click.Path(dir_okay=False))
@click.option("--base-url", default="")
def export(spec_path, out, base_url) -> None:
    """Export a spec (with selectors) to a plain pytest-playwright file."""
    Path(out).write_text(export_pytest(TestSpec.load(spec_path), base_url), encoding="utf-8")
    click.echo(f"Wrote {out}")


@main.command()
@click.argument("spec_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--step", "step_no", required=True, type=int, help="Step number to inspect (as shown by run).")
@click.option("--base-url", help="Prefix for relative goto URLs (overrides the spec).")
@click.option("--top", default=8, show_default=True, help="How many candidates to list.")
@click.option("--headed", is_flag=True, help="Show the browser window.")
@click.option("--probe-ms", type=click.IntRange(0, 60000), default=DEFAULT_PROBE_MS, show_default=True,
              help="How long a saved selector may take to appear before healing starts. "
                   "Lower = faster heals; raise it for slow apps.")
def inspect(spec_path, step_no, base_url, top, headed, probe_ms) -> None:
    """Show what Healwright sees for one step: candidates, scores and its decision.

    Runs the steps before STEP (nothing is saved, no LLM is called), then lists the
    best-scoring elements for STEP. Use it when a step fails to find its element.
    """
    spec = TestSpec.load(spec_path)
    try:
        info = Runner(headed=headed, probe_ms=probe_ms).inspect(spec, step_no, base_url=base_url, top=top)
    except ValueError as e:
        raise click.ClickException(str(e)) from e
    click.echo(f"Step {step_no}: {info['action']} {info['intent']!r}"
               + (f"  value={info['value']!r}" if info.get("value") else ""))
    for res in info["before"]:
        click.echo(f"  before: [{ICONS[res.status]}] {res.index + 1}. {res.action} {res.intent}")
    if info.get("error"):
        raise click.ClickException(info["error"])
    click.echo(f"Page: {info['url']}")
    if info.get("selector"):
        state = "works" if info["selector_works"] else "BROKEN"
        click.echo(f"Saved selector: {info['selector']}  -> {state} "
                   f"(matches {info['selector_matches']} element(s))")
    else:
        click.echo("Saved selector: none (first run)")
    click.echo(f"\n{info['candidates_total']} candidate element(s). Best matches "
               f"(need >= {info['threshold']:.2f}, and {info['min_margin']:.2f} ahead of the next):")
    if not info["ranked"]:
        click.echo("  (none)")
    for n, r in enumerate(info["ranked"], 1):
        extra = ", ".join(f"{k}={r[k]!r}" for k in ("text", "testid", "aria_label", "placeholder") if r.get(k))
        click.echo(f"  {n}. {r['confidence']:.2f}  {r['selector']}" + (f"   ({extra})" if extra else ""))
    pick = info["heuristic_pick"]
    click.echo(f"\nHeuristic decision: {'picks ' + pick if pick else 'no confident match (would ask the LLM, or fail)'}")


if __name__ == "__main__":
    main()
