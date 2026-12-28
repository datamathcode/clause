# Results

| arm | model | trials | passed | median turns to green | worst first-submission diagnostics | median tokens to green | first-try passes |
|---|---|---|---|---|---|---|---|
| clause | `deepseek-v4.1-flash:cloud` | 3 | 3/3 | 2 | 1 | 23427 | 1 |
| clause | `glm-5.3:cloud` | 3 | 3/3 | 2 | 1 | 10662 | 1 |
| clause | `gpt-oss:120b-cloud` | 3 | 0/3 | — | 1 | — | 0 |
| clause | `kimi-k3:cloud` | 3 | 3/3 | 1 | 1 | 5578 | 2 |
| clause | `mistral-large-4:cloud` | 3 | 3/3 | 2 | 13 | 14526 | 1 |
| python | `deepseek-v4.1-flash:cloud` | 3 | 3/3 | 1 | — | 4928 | 3 |
| python | `glm-5.3:cloud` | 3 | 3/3 | 1 | — | 1721 | 3 |
| python | `gpt-oss:120b-cloud` | 3 | 3/3 | 1 | — | 1979 | 3 |
| python | `kimi-k3:cloud` | 3 | 3/3 | 1 | — | 1924 | 3 |
| python | `mistral-large-4:cloud` | 3 | 3/3 | 1 | — | 2452 | 3 |

- **clause**: 12/15 trials green; turns to green [1, 2, 3, 1, 2, 3, 1, 2, 1, 2, 2, 1]; tokens 328,524 total
- **python**: 15/15 trials green; turns to green [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1]; tokens 38,765 total
