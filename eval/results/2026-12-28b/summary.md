# Results

| arm | model | trials | passed | median turns to green | worst first-submission diagnostics | median tokens to green | first-try passes |
|---|---|---|---|---|---|---|---|
| clause | `deepseek-v4.1-flash:cloud` | 3 | 3/3 | 2 | 1 | 14620 | 1 |
| clause | `glm-5.3:cloud` | 3 | 3/3 | 2 | 2 | 11620 | 0 |
| clause | `gpt-oss:120b-cloud` | 3 | 0/3 | — | 1 | — | 0 |
| clause | `kimi-k3:cloud` | 3 | 3/3 | 1 | 1 | 4322 | 2 |
| clause | `mistral-large-4:cloud` | 3 | 3/3 | 2 | 1 | 12223 | 1 |
| python | `deepseek-v4.1-flash:cloud` | 3 | 3/3 | 1 | — | 4789 | 3 |
| python | `glm-5.3:cloud` | 3 | 3/3 | 1 | — | 1695 | 3 |
| python | `gpt-oss:120b-cloud` | 3 | 3/3 | 1 | — | 1968 | 3 |
| python | `kimi-k3:cloud` | 3 | 3/3 | 1 | — | 1937 | 3 |
| python | `mistral-large-4:cloud` | 3 | 3/3 | 1 | — | 2412 | 3 |

- **clause**: 12/15 trials green; turns to green [2, 1, 2, 3, 2, 2, 1, 1, 2, 1, 2, 2]; tokens 303,461 total
- **python**: 15/15 trials green; turns to green [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]; tokens 37,727 total
