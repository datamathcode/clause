# Evidence under perturbation

25 proven fixture verdicts, contract_sha256 `c395bd729ab96cd8…`.

| edit | kind | compiles | hash moved | semantic diff | verdicts changed | python changed |
|---|---|---|---|---|---|---|
| N01 comment-only edit | neutral | yes | no | no | 0 | — |
| N02 whitespace-only edit | neutral | yes | no | no | 0 | — |
| N03 declaration reorder (two independent opaque types swapped) | neutral | yes | yes | no | 0 | — |
| M01 inverted approver check | meaningful | yes | yes | changed | 2 | 2 |
| M02 self-approval gate dropped | meaningful | yes | yes | changed | 1 | 1 |
| M03 risk gate dropped (everything allowed) | meaningful | yes | yes | changed | 5 | 5 |
| M04 protected-path check dropped | meaningful | yes | yes | changed | 3 | 3 |
| M05 refinement dropped from a brand | meaningful | yes | yes | changed | 0 | — |
| M06 review-verdict check dropped | meaningful | yes | yes | changed | 1 | 1 |

- neutral edits: **0/3** produced a false semantic alarm; **0** previously proven verdicts moved
- meaningful edits: **6/6** reported by the semantic diff, **1** silently invalidating (no fixture verdict moved): M05
- python baseline: **0** of its edits moved no verdict and it has no hash or diff to fall back on: none
