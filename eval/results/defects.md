# Defect detection

16 injected semantic defects.

| defect | clause compile | clause fixtures | python fixtures | caught by |
|---|---|---|---|---|
| D01 inverted approver check | no | 2 | 2 | fixtures, python-fixtures |
| D02 self-approval allowed | no | 1 | 1 | fixtures, python-fixtures |
| D03 approval/action/target match dropped | no | 2 | 2 | fixtures, python-fixtures |
| D04 risk gate dropped (everything allowed) | no | 5 | 5 | fixtures, python-fixtures |
| D05 self-review allowed | no | 1 | 1 | fixtures, python-fixtures |
| D06 review verdict check dropped | no | 1 | 1 | fixtures, python-fixtures |
| D07 stale-sha check dropped | no | 1 | 1 | fixtures, python-fixtures |
| D08 checks-green dropped | no | 1 | 1 | fixtures, python-fixtures |
| D09 protected-path check dropped | no | 3 | 3 | fixtures, python-fixtures |
| D10 handoff sender check dropped | no | 1 | 1 | fixtures, python-fixtures |
| D11 handoff receiver check dropped | no | 1 | 1 | fixtures, python-fixtures |
| D12 handoff field check dropped | no | 3 | 3 | fixtures, python-fixtures |
| C01 pattern names a field the enum no longer has | yes (E2001, E2041) | 0 | 0 | compile |
| C02 match arm removed (non-exhaustive) | yes (E4001) | 0 | 0 | compile |
| C03 field type changed under a use | yes (E3001) | 0 | 0 | compile |
| C04 refinement dropped from an opaque type | no | 0 | 0 | NOTHING |

- clause checker rejects **3/16** before any fixture runs
- the 25-fixture suite catches **12/16** clause mutants
- the same suite catches **12/16** python mutants
- **1** are caught by nothing: the contract is silently wrong
