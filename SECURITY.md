# Security

## Reporting

Report a vulnerability privately to the repository maintainers through GitHub's private
vulnerability reporting on this repository, or by contacting a maintainer listed in
`CITATION.cff`. Please do not open a public issue for something that could expose people's data.
Expect an acknowledgment within a week.

## Scope

In scope: a file that passes the readers' checks but does not describe its own text (replay or
closed-fit bypass), a way to make a reader accept an unpinned or retracted edition as pinned, a
path by which `import`, `export`, `serve` or `redact` leaks private material outside the paths
documented in `docs/privacy.md`, and resource exhaustion through crafted files within the stated
limits.

Out of scope: the inherent disclosure of indexed text by a `.memory` file (documented), the
limits of regular-expression redaction (documented), and vulnerabilities in client applications
that consume the MCP server.

## Design notes for reviewers

- Readers validate everything before scoring and fail with stable codes.
- No command performs network I/O.
- The MCP server refuses private files without `--allow-private` and marks every result as data.
- Imports default to a 0700 directory in the user's home.
