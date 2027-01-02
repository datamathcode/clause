# terse-2027-01-02 - lines or concepts?

Same task, same eight fixtures, same grader. The only difference is the style the spec
demands: the `terse` arm is told to write the contract in 55 lines or fewer, with one-line
record declarations, no comments, one short sentence per denial reason and no evidence lists,
with an explicit warning that correctness comes first and no check may be dropped.

20 trials a model, temperature 0.2, max_tokens 32000, 2027-01-02.

| model | as written | terse |
|---|---|---|
| deepseek-v4.1-flash | 20/20 | 20/20 |
| glm-5.3 | 14/20 | 2/20 |
| nemotron-3-ultra | 5/20 | 9/20 |
| gpt-oss:120b | 0/20 | 0/20 |
| **aggregate** | **39/80 (49%, CI 38-60)** | **31/80 (39%, CI 29-50)** |

Manipulation check: mean output fell 84 to 41 lines (-51%), so the instruction was obeyed.

## What it shows

Lines are not the causal variable. The earlier 86-line (69%) versus 126-line verbose (46%)
comparison differs in required *concepts* - the verbose task demands evidence structures the
plain one does not - not in formatting.

The three-way split is the finding:

- **deepseek** wrote 30-line contracts and still scored 20/20: brevity is free when the model
  knows the language, and a correct compact contract exists.
- **glm** collapsed to 2/20, with 18 trials that did not compile at all: missing `;` before
  `rule`, `let` outside a block, and `E3001` for a refined field written as plain `Text`.
  Compression bought lines by spending precision.
- **nemotron** improved 5/20 to 9/20: its verbose programs were breaking on their own bulk.
- **gpt-oss** unchanged at 0/20.

Aggregate intervals overlap, so terseness is not established as harmful in general; the
per-model effects are large and point opposite ways. Raw replies are committed under
`replies/` (160 files: 80 as written, 80 terse); re-run `eval/terse_test.py <model> 20` to
reproduce the run.
