# Evaluation

The design makes a claim that has to be measured: a language built for agents
to write should cost fewer repair turns and tokens than Python for the same
contract. `eval/` is that measurement, plus the defect-detection benchmark and
the multi-task suite.

## What is measured

- **Authoring**: one contract (HAS-SOP-001), two arms (`clause` and `python`),
  same model, same fixtures and the same checker loop; compare turns to green,
  first-try passes and tokens.
- **Defect detection**: how many injected semantic defects `clause check`
  rejects before any fixture runs.
- **Multi-task suite**: small contracts in `eval/tasks/` across smoke, core,
  stretch and frontier tiers, run by `eval/suite.py`.

## Where the numbers live

| file | what it is |
|---|---|
| [`eval/RESULTS.md`](https://github.com/datamathcode/clause/blob/main/eval/RESULTS.md) | what the eval found, with the per-model tables |
| [`eval/results/dashboard.html`](https://github.com/datamathcode/clause/blob/main/eval/results/dashboard.html) | every figure rendered from the JSON results; CI fails if stale |
| [`eval/README.md`](https://github.com/datamathcode/clause/blob/main/eval/README.md) | how the harness runs and what it records |
| [`eval/tasks/`](https://github.com/datamathcode/clause/tree/main/eval/tasks) | the multi-task suite |

Run it from the repository:

```sh
python eval/dashboard.py --check   # the dashboard matches the JSON
python eval/suite.py --selftest    # the task suite validates
```

## Reading the result

The first run's short answer is that Python was cheaper and more reliable for
the same contract, and that the diagnostic loop works: watching models fail
produced grammar and checker fixes that cut the clause arm's repair turns.
The current numbers and their per-model decomposition are in
`eval/RESULTS.md`.
