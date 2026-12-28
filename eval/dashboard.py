#!/usr/bin/env python3
"""Generate eval/results/dashboard.html from the eval JSON.

Every number on the page comes from eval/results/*/summary.json and
eval/results/defects.json; nothing is typed by hand. `--check` exits 1 when the
committed page is stale (CI runs it).

    python3 eval/dashboard.py            # rewrite the page
    python3 eval/dashboard.py --check    # fail if it is out of date
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
OUT = RESULTS / "dashboard.html"

CSS = """
:root {
  color-scheme: light dark;
  --bg: #f6f7f9; --fg: #1b1f24; --muted: #5c6570; --line: #d8dde3;
  --card: #ffffff; --accent: #1f5fbf; --ok: #1c7c54; --bad: #b3261e;
}
@media (prefers-color-scheme: dark) {
  :root { --bg: #101214; --fg: #e6e8eb; --muted: #9aa3ad; --line: #2a2f37;
          --card: #171a1f; --accent: #7aa7ff; --ok: #62d3a0; --bad: #ff8a80; }
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--fg);
       font: 15px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
main { max-width: 980px; margin: 0 auto; padding: 40px 22px 64px; }
.eyebrow { margin: 0; color: var(--muted); font-size: 13px; letter-spacing: .04em;
           text-transform: uppercase; }
h1 { margin: 4px 0 6px; font-size: 30px; letter-spacing: -0.01em; }
h2 { margin: 40px 0 12px; font-size: 19px; }
.lede { margin: 0; max-width: 72ch; color: var(--muted); }
code { font-size: 13px; }
.cards { display: flex; flex-wrap: wrap; gap: 10px; margin: 14px 0 6px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 8px;
        padding: 12px 16px; min-width: 132px; }
.card .num { font-size: 24px; font-weight: 650; }
.card .lbl { color: var(--muted); font-size: 12.5px; }
table { width: 100%; border-collapse: collapse; margin-top: 8px;
        font-size: 13.5px; background: var(--card); }
th, td { text-align: left; padding: 7px 9px; border-bottom: 1px solid var(--line); }
th { font-weight: 600; color: var(--muted); font-size: 12px; text-transform: uppercase;
     letter-spacing: .03em; }
tr:last-child td { border-bottom: 0; }
td.yes { color: var(--ok); font-weight: 600; }
td.no { color: var(--muted); }
.wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 8px; }
.note { background: var(--card); border-left: 3px solid var(--accent); padding: 10px 14px;
        margin: 22px 0 0; }
ul.read { padding-left: 18px; color: var(--muted); }
ul.read li { margin: 6px 0; }
.foot { margin-top: 42px; color: var(--muted); font-size: 12.5px; }
"""


def load_runs(results_dir: Path) -> list[dict]:
    runs = []
    for path in sorted(results_dir.glob("*/summary.json")):
        runs.append({"name": path.parent.name,
                     "summary": json.loads(path.read_text(encoding="utf-8"))})
    return runs


def load_defects(results_dir: Path) -> dict:
    return json.loads((results_dir / "defects.json").read_text(encoding="utf-8"))


def load_suite_summaries(results_dir: Path) -> list[tuple[str, dict]]:
    out = []
    for path in sorted(results_dir.glob("suite-*/summary.json")):
        out.append((path.parent.name, json.loads(path.read_text(encoding="utf-8"))))
    return out


def _suite_section(suites: list[tuple[str, dict]], manifest: dict) -> str:
    tasks = manifest.get("tasks", [])
    tier_names = list(dict.fromkeys(t.get("tier", "?") for t in tasks))
    if not suites:
        return (
            "  <section>\n"
            "    <h2>Multi-task suite</h2>\n"
            f"    <p>The suite is in <code>eval/tasks/</code> — {len(tasks)} tasks across "
            f"{len(tier_names)} tiers ({esc(', '.join(tier_names))}). No model run has been "
            "recorded yet: <code>python3 eval/suite.py --run</code> writes "
            "<code>eval/results/suite-&lt;date&gt;/summary.json</code>, which this section "
            "renders as a solved-rate (pass@1) table.</p>\n"
            "  </section>\n"
        )
    name, summary = suites[-1]
    rows = []
    for g in summary.get("overall", []):
        tiers = ", ".join(f"{t} {v['passed']}/{v['trials']}"
                          for t, v in (g.get("by_tier") or {}).items())
        rows.append(
            "<tr>"
            f"<td>{esc(g['arm'])}</td><td><code>{esc(g['model'])}</code></td>"
            f"<td>{g['trials']}</td>"
            f"<td>{g['passed']}/{g['trials']}</td>"
            f"<td>{g['first_try_passes']}/{g['trials']}</td>"
            f"<td>{esc(tiers)}</td>"
            "</tr>")
    return (
        "  <section>\n"
        f"    <h2>Multi-task suite · {esc(name)}</h2>\n"
        "    <p>Solved within the repair-turn cap and pass@1 (first try), from "
        "<code>eval/suite.py</code>.</p>\n"
        "    <div class=\"wrap\">\n"
        "    <table>\n"
        "      <thead><tr><th>arm</th><th>model</th><th>trials</th>"
        "<th>solved</th><th>pass@1</th><th>by tier</th></tr></thead>\n"
        "      <tbody>\n"
        + "\n".join(rows) + "\n"
        "      </tbody>\n"
        "    </table>\n"
        "    </div>\n"
        "  </section>\n"
    )


def arm_totals(summary: dict, arm: str) -> dict:
    groups = [g for g in summary["groups"] if g["arm"] == arm]
    return {
        "trials": sum(g["trials"] for g in groups),
        "passed": sum(g["passed"] for g in groups),
        "first": sum(g["first_try_passes"] for g in groups),
    }


def fmt(v) -> str:
    return "—" if v is None else html.escape(str(v))


def esc(v) -> str:
    return html.escape(str(v))


def _model_table(summary: dict, models: list[str]) -> str:
    rows = []
    for model in models:
        for arm in ("clause", "python"):
            g = next((g for g in summary["groups"]
                      if g["arm"] == arm and g["model"] == model), None)
            if g is None:
                continue
            rows.append(
                "<tr>"
                f"<td><code>{esc(model)}</code></td><td>{esc(arm)}</td>"
                f"<td>{g['trials']}</td><td>{g['passed']}</td>"
                f"<td>{fmt(g['median_turns_to_green'])}</td>"
                f"<td>{g['first_try_passes']}</td>"
                f"<td>{fmt(g['median_tokens_to_green'])}</td>"
                f"<td>{fmt(g['median_diagnostics_initial'])}</td>"
                "</tr>")
    return "\n".join(rows)


def _defect_rows(defects: dict) -> str:
    out = []
    for r in defects["rows"]:
        clause_compile = "yes" if r["clause"]["compile"] else "no"
        ids = ", ".join(r["clause"].get("compile_ids") or [])
        caught = ", ".join(r["caught_by"]) or "nothing"
        out.append(
            "<tr>"
            f"<td>{esc(r['id'])}</td><td>{esc(r['description'])}</td>"
            f"<td class=\"{'yes' if clause_compile == 'yes' else 'no'}\">"
            f"{clause_compile}{(' (' + esc(ids) + ')') if ids else ''}</td>"
            f"<td>{len(r['clause']['fixture'])}</td>"
            f"<td>{len(r['python']['fixture'])}</td>"
            f"<td>{esc(caught)}</td>"
            "</tr>")
    return "\n".join(out)


def render(results_dir: Path | None = None) -> str:
    results_dir = results_dir or RESULTS
    runs = load_runs(results_dir)
    defects = load_defects(results_dir)
    suites = load_suite_summaries(results_dir)
    manifest = json.loads((results_dir.parent / "tasks" / "manifest.json")
                          .read_text(encoding="utf-8"))
    fixtures = len(json.loads((results_dir.parent / "fixtures" / "verdicts.json").read_text(
        encoding="utf-8"))["fixtures"])

    latest = runs[-1]
    s = latest["summary"]
    models = sorted({g["model"] for g in s["groups"]})
    trials = s["groups"][0]["trials"]
    c = arm_totals(s, "clause")
    p = arm_totals(s, "python")

    run_rows = []
    for run in runs:
        ct = arm_totals(run["summary"], "clause")
        pt = arm_totals(run["summary"], "python")
        run_rows.append(
            "<tr>"
            f"<td><code>{esc(run['name'])}</code></td>"
            f"<td>{run['summary']['trials']}</td>"
            f"<td>{ct['passed']}/{ct['trials']}</td><td>{ct['first']}/{ct['trials']}</td>"
            f"<td>{pt['passed']}/{pt['trials']}</td><td>{pt['first']}/{pt['trials']}</td>"
            "</tr>")

    sources = ", ".join(f"<code>eval/results/{esc(r['name'])}/summary.json</code>"
                        for r in runs) + ", <code>eval/results/defects.json</code>"

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>clause · eval dashboard</title>
<style>{CSS}</style>
</head>
<body>
<main>
  <p class="eyebrow">datamathcode/clause · eval</p>
  <h1>Eval dashboard</h1>
  <p class="lede">Authoring cost across {len(runs)} runs, and what the checker
  catches before any test runs. Generated from the JSON files in
  <code>eval/results/</code> — no number on this page is typed by hand.</p>

  <div class="note">
    <strong>What this is — and is not.</strong> The single-contract eval below
    (HAS-SOP-001, {fixtures} fixtures, {len(models)} models, two arms,
    {trials} trials per cell) measures <em>authoring cost</em> and
    <em>defect detection</em>. The multi-task suite is in <code>eval/tasks/</code>
    ({len(manifest.get('tasks', []))} tasks across {len({t.get('tier') for t in manifest.get('tasks', [])})} tiers) and
    runs through <code>eval/suite.py</code>; its solved-rate table appears below
    when a run exists. Neither is comparable with a 60-problem suite such as
    VeraBench yet.
  </div>

  <section>
    <h2>Latest run · {esc(latest['name'])}</h2>
    <div class="cards">
      <div class="card"><div class="num">{c['passed']}/{c['trials']}</div>
        <div class="lbl">clause green</div></div>
      <div class="card"><div class="num">{p['passed']}/{p['trials']}</div>
        <div class="lbl">python green</div></div>
      <div class="card"><div class="num">{c['first']}/{c['trials']}</div>
        <div class="lbl">clause first-try</div></div>
      <div class="card"><div class="num">{p['first']}/{p['trials']}</div>
        <div class="lbl">python first-try</div></div>
      <div class="card"><div class="num">{s['trials']}</div>
        <div class="lbl">trials</div></div>
    </div>
    <div class="wrap">
    <table>
      <thead><tr><th>model</th><th>arm</th><th>trials</th><th>passed</th>
        <th>median turns to green</th><th>first-try</th>
        <th>median tokens to green</th><th>median first-submission diagnostics</th></tr></thead>
      <tbody>
{_model_table(s, models)}
      </tbody>
    </table>
    </div>
  </section>

  <section>
    <h2>All runs</h2>
    <div class="wrap">
    <table>
      <thead><tr><th>run</th><th>trials</th><th>clause green</th>
        <th>clause first-try</th><th>python green</th><th>python first-try</th></tr></thead>
      <tbody>
{chr(10).join(run_rows)}
      </tbody>
    </table>
    </div>
  </section>

{_suite_section(suites, manifest)}

  <section>
    <h2>Defect detection · {defects['defects']} injected defects</h2>
    <div class="cards">
      <div class="card"><div class="num">{defects['clause_compile_caught']}</div>
        <div class="lbl">rejected by clause check, no fixtures</div></div>
      <div class="card"><div class="num">{defects['clause_fixture_caught']}</div>
        <div class="lbl">caught by the clause fixtures</div></div>
      <div class="card"><div class="num">{defects['python_compile_caught']}</div>
        <div class="lbl">rejected by python, no tests</div></div>
      <div class="card"><div class="num">{defects['python_fixture_caught']}</div>
        <div class="lbl">caught by the python fixtures</div></div>
      <div class="card"><div class="num">{defects['undetected_by_everything']}</div>
        <div class="lbl">caught by nothing</div></div>
    </div>
    <div class="wrap">
    <table>
      <thead><tr><th>defect</th><th>description</th><th>clause check</th>
        <th>clause fixtures</th><th>python fixtures</th><th>caught by</th></tr></thead>
      <tbody>
{_defect_rows(defects)}
      </tbody>
    </table>
    </div>
  </section>

  <section>
    <h2>How to read this</h2>
    <ul class="read">
      <li><strong>Pilot.</strong> One contract, one fixture set, a handful of
      models. The grammar and checker fixes in the later runs were tuned to
      these fixtures — there is no held-out task.</li>
      <li><strong>Cold start.</strong> Every clause arm starts on a ~5.7 KB
      reference and no training data; python starts warm. That asymmetry is the
      question, not a bug.</li>
      <li><strong>Unfinished is not hidden.</strong> A trial that never goes
      green is counted as unfinished, never averaged into a median of the ones
      that passed.</li>
      <li><strong>No leaderboard.</strong> There is no multi-task suite yet.
      When one exists it will get its own section; until then this page shows
      only what was actually measured.</li>
    </ul>
  </section>

  <p class="foot">Generated by <code>eval/dashboard.py</code> from {sources}.
  Regenerate with <code>python3 eval/dashboard.py</code>; CI runs
  <code>--check</code> and fails if this page is stale.</p>
</main>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate the eval dashboard HTML.")
    ap.add_argument("--results", default=str(RESULTS),
                    help="directory holding */summary.json and defects.json")
    ap.add_argument("--out", default=str(OUT), help="HTML file to write")
    ap.add_argument("--check", action="store_true",
                    help="exit 1 when OUT is missing or stale")
    args = ap.parse_args(argv)
    page = render(Path(args.results))
    out = Path(args.out)
    if args.check:
        if not out.exists() or out.read_text(encoding="utf-8") != page:
            print(f"{out} is stale; run: python3 eval/dashboard.py")
            return 1
        return 0
    out.write_text(page, encoding="utf-8")
    print(f"wrote {out} ({len(page)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
