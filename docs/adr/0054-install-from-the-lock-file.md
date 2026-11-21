# ADR-0054: Install from the lock file in CI, the Docker image and make install

- **Status:** Accepted
- **Date:** 2026-11-21

## Context

DeployDesk is a Python project. `pyproject.toml` lists the libraries it uses, each with a range of
allowed versions, such as pydantic from 2 up to, but not including, 3. `uv.lock` is a **lock
file**, written by uv, a Python package installer. It names one version of every library, and
the hash of each file that uv may download for it.

`make check`, the quality gate that every change must pass, checks that `uv.lock` matches
`pyproject.toml`. But no install read the lock. Three installs used pip, which takes the newest
allowed version on the day it runs:

- **CI**, the check that GitHub runs on every push;
- the **Docker image** that Cloud Run runs;
- the running guide's setup steps, which a developer follows.

So a passing local check said little about CI or the image. On 2026-11-21, CI installed pydantic
2.14.4, while the developer's environment had 2.13.5. mypy, the type checker, then failed in CI
only. An image built earlier the same week had onnxruntime 1.32.0, against 1.30.0 on the
developer's machine.

## Decision

CI, the Docker image and a new `make install` all install the versions that `uv.lock` names.

**What each install does.**

- `make install` installs DeployDesk and its development tools into the virtual environment of
  the `Makefile`'s Python. A virtual environment is a Python environment for one project. It stops
  when that Python isn't in one. It also removes any package that the lock doesn't name for this
  install, apart from pip. So a package that the lock drops can't linger there.
- CI makes a new virtual environment, runs `make install`, then runs `make check`.
- The image installs DeployDesk and the libraries it runs with, without the development tools. It
  keeps them in `/opt/venv`, outside `/app`, the folder that the server's user owns. So the server
  can't change its own packages.

**Safeguards.**

- Each install stops when `uv.lock` doesn't match `pyproject.toml`, and leaves the lock
  unchanged.
- uv checks every file it downloads against the hash in the lock.
- Each install reads uv's own version from the lock. `make lock` then runs the uv that
  `make install` installed.

**How a version changes.** Only through a reviewed change. A developer raises the lowest allowed
version in `pyproject.toml`, runs `make lock`, `make install` and `make check`, and commits the
new lock with the change.

**What stays the same.** `pyproject.toml` keeps its ranges, and `make check` still checks the
lock first. The README's three commands keep `pip install -e ".[dev]"`, so that first try takes
the newest allowed versions.

**Edge cases.**

- A lock that no longer matches: `make install` exits with uv's message that the lock needs
  updating, and leaves `uv.lock` unchanged. Test:
  `tests/test_tooling.py::test_make_install_syncs_development_tools_from_current_lock`, which
  checks that the install passes uv's `--locked`.
- Development tools or a folder the server owns, in the image: the test fails on `--extra`,
  `--all-extras`, or an environment under `/app`. Test:
  `tests/test_container.py::test_dockerfile_syncs_runtime_packages_from_current_lock`.

## Before and after

```mermaid
---
title: Before - where each install takes its library versions from
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: pyproject.toml gives a range of versions for each library, and uv.lock names one version of each. make check's lock check compares the two. The install, pip, reads pyproject.toml and takes the newest allowed versions on the day it runs. It fills a developer's environment, CI's environment and the Docker image.
  pyproject["pyproject.toml: a range<br>of versions for each library"]
  lock["uv.lock: one version<br>and hash for each library"]
  check["make check's lock check"]
  install["The install: pip takes the newest<br>allowed versions on the day"]
  dev["A developer's environment"]
  ci["CI's environment"]
  image["The Docker image"]
  pyproject --> lock
  lock -- "Must match pyproject.toml" --> check
  pyproject --> install
  install --> dev
  install --> ci
  install --> image
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class install focus
  class pyproject,lock,check,dev,ci,image container
```

```mermaid
---
title: After - where each install takes its library versions from
---
%%{init: {"flowchart": {"wrappingWidth": 320}}}%%
flowchart TD
  accDescr: pyproject.toml gives a range of versions for each library, and uv.lock names one version of each. make check's lock check compares the two. The install, uv, reads uv.lock, stops if it doesn't match pyproject.toml, and checks each download against its hash. It fills a developer's environment, CI's environment and the Docker image.
  pyproject["pyproject.toml: a range<br>of versions for each library"]
  lock["uv.lock: one version<br>and hash for each library"]
  check["make check's lock check"]
  install["The install: uv takes the versions<br>in uv.lock and checks each download"]
  dev["A developer's environment"]
  ci["CI's environment"]
  image["The Docker image"]
  pyproject --> lock
  lock -- "Must match pyproject.toml" --> check
  lock -- "Must match pyproject.toml" --> install
  install --> dev
  install --> ci
  install --> image
  classDef focus     fill:#124E8C,stroke:#7DD3FC,stroke-width:2px,color:#ffffff
  classDef container fill:#2073B0,stroke:#BAE6FD,stroke-width:2px,color:#ffffff
  class install focus
  class pyproject,lock,check,dev,ci,image container
```

All three installs now read `uv.lock` instead of taking the newest versions on the day.

## Worked example

### A new library version is out when a developer pushes

This is the case that failed CI on 2026-11-21: a release that `pyproject.toml` allows, but that
nobody chose.

```mermaid
sequenceDiagram
  accDescr: A developer pushes a commit while PyPI offers pydantic 2.14.4. CI makes a new virtual environment and runs make install. make install reads uv's version from uv.lock and installs uv 0.9.21 with pip. uv checks that uv.lock matches pyproject.toml, downloads the versions the lock names, and checks each hash. The install log lists pydantic 2.13.5. CI then runs make check with those versions.
  actor Developer as The developer
  participant CI
  participant Install as make install
  participant UV as uv
  participant PyPI
  Developer->>CI: Push a commit
  CI->>Install: Make a new virtual environment, then make install
  Install->>PyPI: pip installs uv 0.9.21, the version in uv.lock
  Install->>UV: Install the versions in uv.lock
  UV->>UV: Check that uv.lock matches pyproject.toml
  UV->>PyPI: Download the versions the lock names
  PyPI-->>UV: pydantic 2.13.5, not 2.14.4
  UV->>UV: Check each download against its hash
  UV-->>CI: The install log lists + pydantic==2.13.5
  CI->>CI: make check, with the locked versions
```

1. A developer pushes a commit. `uv.lock` names pydantic 2.13.5. PyPI, the public index of Python
   packages, also offers 2.14.4, which `pyproject.toml` allows.
2. CI makes a new virtual environment in `.venv`, and runs `make install`.
3. `make install` reads uv's version from `uv.lock`, 0.9.21, and installs it with pip.
4. uv checks that `uv.lock` matches `pyproject.toml`. It does, so uv downloads the versions the
   lock names, among them pydantic 2.13.5 and onnxruntime 1.30.0. It checks each download against
   its hash.
5. CI's install step lists `+ pydantic==2.13.5`, not 2.14.4.
6. CI runs `make check`. mypy reads pydantic 2.13.5, the version a developer's `make install`
   gives.

Test: `tests/test_tooling.py::test_ci_runs_the_canonical_quality_gate_on_push_and_pull_request`
checks that CI's install step is `python -m venv .venv && make install`. The test reads the
workflow; it runs no install.

## Alternatives considered

- **Lock only CI.** A developer's environment and the image would still take the newest versions,
  so CI would differ from them instead.
- **Pin every version in `pyproject.toml`.** That means every library's own dependencies too, by
  hand, and no hashes. The lock already holds both.
- **Export the lock to a requirements file for pip.** That is a second file to keep in step with
  the lock.
- **Name uv's version in the workflow and the `Dockerfile`.** Then three files would name it.
  Reading it from the lock keeps one.
- **Keep pip and add a daily CI run.** It would find a new release only after it broke something,
  and the image would still differ.

## Consequences

- After `make install`, a local `make check` uses the same library versions as CI. The image uses
  them too, for the libraries it holds. So a green local check predicts CI's.
- New versions, security fixes among them, arrive only when someone changes the lock. Nothing
  says that a new version exists.
- `make install` removes packages that a developer added by hand, apart from pip.
- The README's first try can still get newer versions than CI.
- uv itself installs by version, not by hash. setuptools and wheel, which build DeployDesk's own
  package, aren't in the lock.
- Revisit this when a tool that proposes dependency updates arrives, or when the README's three
  commands change.
