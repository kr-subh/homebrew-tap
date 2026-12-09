## What changed

- `README.md`'s kubestellar-console Configuration table gained the two
  `.env` variables the pinned `start.sh` reads but the table omitted:
  `FEEDBACK_GITHUB_TOKEN` (including the `GITHUB_TOKEN` alias the script
  accepts and the non-interactive note it prints when the token is unset)
  and `FRONTEND_URL` (with the console binary's actual default,
  `http://localhost:8080`, not a vague "computed").
- The `.env` heredoc example in the same section gained a commented
  `FEEDBACK_GITHUB_TOKEN` line, so the recipe the README hands a
  `curl | bash` reader now covers issue submission without opening the
  script's source.

## Why

The quick-start pins `v0.4.0` and tells the reader to create the `.env`
file `start.sh` loads, but the table above that instruction listed only
`GITHUB_CLIENT_ID`/`GITHUB_CLIENT_SECRET` while the same file's reader
surface at that tag is four variables: the script reads
`FEEDBACK_GITHUB_TOKEN` (persisting it, accepting `GITHUB_TOKEN` as an
alias, prompting interactively, and printing an add-it-to-`.env` note on
a non-tty run) and the console binary it launches reads `FRONTEND_URL`
(`pkg/api/config.go:210`, default `http://localhost:8080` from
`pkg/api/buildinfo.go`). A reader following the README's own `.env`
recipe could not enable the Contribute / Bug Report dialog without
going to the script's source, which is where the script itself points
them. Fourth instance of the entry-point doc inventory class reported
on the open gate proposal kubestellar-mcp#1448; this is the tap-side
doc repair, independent of that proposal's gate ruling.
