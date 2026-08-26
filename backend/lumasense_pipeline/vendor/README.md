# vendor/ — third-party source kept in-tree

Code here is **not ours**. It is copied from upstream projects because
depending on them is not possible or not safe for this system.

## Why anything is here at all

A clinical system NIEPMD must be able to rebuild years from now cannot depend
on a third-party repository still existing, still being reachable, and still
publishing the same artefact. When a dependency is unavailable from a package
index, the honest options are to vendor it or to remove the capability. Silent
reliance on a URL is not one of them.

## Rules

- **Do not edit** the copied source beyond what is recorded in each module's
  provenance note. Every edit makes the next upstream diff harder to read.
- **Every module records** where it came from, which revision, what was changed
  and why.
- **Excluded from ruff, black and mypy.** Reformatting third-party code to our
  house style would obscure exactly the diff that matters, and annotating it
  would mean editing code we did not write and cannot re-verify. The exclusion
  is declared in `pyproject.toml` and applies only to this directory — the
  LumaSense code that _calls_ into it is checked normally.
- **Licences must be checked before release.** Each module names the upstream
  licence as stated by its repository. That is a starting point for NIEPMD's
  review, not a legal clearance, and it has not been reviewed by anyone
  qualified to give one.

## What is here

| Module  | Upstream                                                    | Why vendored                                                                                                                                                                         |
| ------- | ----------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `l2cs/` | [Ahmednull/L2CS-Net](https://github.com/Ahmednull/L2CS-Net) | `l2cs-net` is **not on PyPI in any form**. `pip` reports `no matching distribution`, so the pinned dependency was unsatisfiable on every machine, independently of the GPU question. |
