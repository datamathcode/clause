# clause website

Static, zero-build landing page for `clause`: `index.html`, `use-cases.html`,
`styles.css` and `assets/brand/` (logo, mark, favicons, social preview).

## Docs (`/docs/`)

The documentation is a subpath of the same site: `site/docs/` is served at
`clause.datamathcode.dev/docs/` by the same Cloudflare Pages project, no extra
service. Pages are Markdown (`site/docs/*.md`) plus a `site/docs/docs.json`
manifest (groups, titles, descriptions); `scripts/build_docs.py` (stdlib only)
renders them to `site/docs/index.html` and `site/docs/<slug>/index.html`, the
client-side search index (`site/docs/search-index.json`) and `llms.txt`. The
diagnostic and builtin tables are emitted from the compiler's own registry, so
they cannot disagree with `clause errors --json`.

```
python3 scripts/build_docs.py            # regenerate after editing Markdown
python3 scripts/build_docs.py --check    # CI gate (tests/test_docs.py)
```

`docs.css` carries the Context.dev brand styleguide components for the site
(buttons, card, typography scale, spacing, shadow — read from the Brand API for
`clause.datamathcode.dev`) on top of the site's `styles.css` variables.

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
