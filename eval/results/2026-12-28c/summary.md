# Results

| arm | model | trials | passed | median turns to green | worst first-submission diagnostics | median tokens to green | first-try passes |
|---|---|---|---|---|---|---|---|
| clause | `deepseek-v4.1-flash:cloud` | 3 | 3/3 | 1 | — | 11621 | 3 |
| clause | `glm-5.3:cloud` | 3 | 3/3 | 2 | 5 | 12154 | 1 |
| clause | `gpt-oss:120b-cloud` | 3 | 0/3 | — | 1 | — | 0 |
| clause | `kimi-k3:cloud` | 3 | 3/3 | 1 | — | 4488 | 3 |
| clause | `mistral-large-4:cloud` | 3 | 3/3 | 1 | 4 | 6798 | 2 |
| python | `deepseek-v4.1-flash:cloud` | 3 | 3/3 | 1 | — | 4065 | 3 |
| python | `glm-5.3:cloud` | 3 | 3/3 | 1 | — | 1723 | 3 |
| python | `gpt-oss:120b-cloud` | 3 | 3/3 | 1 | — | 1969 | 3 |
| python | `kimi-k3:cloud` | 3 | 3/3 | 1 | — | 1929 | 3 |
| python | `mistral-large-4:cloud` | 3 | 3/3 | 1 | — | 2525 | 3 |

- **clause**: 12/15 trials green; turns to green [1, 1, 1, 3, 2, 1, 1, 1, 1, 1, 1, 2]; tokens 274,688 total
- **python**: 15/15 trials green; turns to green [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]; tokens 36,428 total
