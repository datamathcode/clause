# clause website

Static, zero-build landing page for `clause`: `index.html`, `use-cases.html`,
`styles.css` and `assets/brand/` (logo, mark, favicons, social preview).

`use-cases.html` presents the three built use cases from `use-cases/` (P1
agent tool authorization, P2 destructive action gate, P3 human oversight) and
is linked from the `Use Cases` nav item, whose fanout lists them as anchors:
`#agent-tool-authorization`, `#destructive-action-gate`, `#human-oversight`.
Adding a built use case means adding an anchor section there and a fanout
entry in both pages' header.

Deployed by the Cloudflare Pages project `clause`, connected to this repository
(`datamathcode/clause`), production branch `main`, output directory `site`, with
no build command. Custom domain: <https://clause.datamathcode.dev>.

Edit the files here directly — the pages are hand-written HTML and CSS with a
small copy-to-clipboard script and no external dependencies.
