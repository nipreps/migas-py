# Changelog

## 0.5.0 (2026-12-04)

Requires migas-server >= 0.10.0 for full functionality (REST ingestion, `params`).

#### Breaking Changes
- `add_breadcrumb` sends telemetry to the REST endpoint (`POST /api/breadcrumb`); `check_project` and `get_usage` remain on GraphQL (#56)
- `DEFAULT_ENDPOINT` is now the server base URL (`https://migas.nipreps.org`); endpoints ending in `/graphql` are stripped automatically (#56)
- Internal modules moved: `migas.operations` → `migas.api.operations`, `migas.helpers` → `migas.tracker`. Top-level imports are unchanged (#56, #58)
- Python >= 3.10 is required (#53, #57)

#### New Features
- `migas.track()`: process tracker usable as a context manager, decorator, or standalone (#58, #61)
- `params` keyword for `add_breadcrumb` / `track` to send process parameters (#69)
- `wait` parameter for `add_breadcrumb`; requests otherwise never block the host application (#52)
- Customizable error parsing via `error_handlers` and `ERROR_PRESETS` (#60)
- Persistent user ID, removable with `migas.clear_user_id()` (#64)
- Python 3.14 support

#### Fixes
- `setup()` no longer fails when the current user cannot be resolved (#64, fixes #67)
- `MIGAS_OPTOUT` no longer generates a user ID (#64)
- Security hardening: user-only config file permissions, explicit TLS context, broader path redaction in error reports (#65)

#### Deprecations
- `track_exit` — use `migas.track()` instead (#58)
- `error_funcs` — use `error_handlers` instead (#60)

Full set of changes: [`0.4.0...0.5.0`](https://github.com/nipreps/migas-py/compare/0.4.0...0.5.0)

## 0.4.0 (2023-11-20)

#### New Features
- Improve error description, add handler for NodeExecutionError (#47)
- Limit some traceback sizes (#51)
- Add new operations `migas.operations.add_breadcrumb` & `migas.operations.check_project` (#45)
- Improve same-user detection in Docker environments (#33)
- Add helper function to send breadcrumb on termination (#41)

#### Fixes
- Allow request to handle compressed data (#36)
- Do not accept brotli-compressed responses (#43)

#### Refactors
- Move to pyproject.toml & hatchling packaging (#42)

#### Deprecations
- `add_project` (#45)

#### Other
- Test operations on local server (#32)

Full set of changes: [`0.3.0...0.4.0`](https://github.com/nipreps/migas-py/compare/0.3.0...0.4.0)

## 0.3.0 (2022-10-24)


Full set of changes: [`0.2.1...0.3.0`](https://github.com/nipreps/migas-py/compare/0.2.1...0.3.0)

## 0.2.1 (2022-08-15)


Full set of changes: [`0.2.0...0.2.1`](https://github.com/nipreps/migas-py/compare/0.2.0...0.2.1)

## 0.2.0 (2022-08-10)


Full set of changes: [`0.1.1...0.2.0`](https://github.com/nipreps/migas-py/compare/0.1.1...0.2.0)

## 0.1.1 (2022-07-14)


Full set of changes: [`0.1.0...0.1.1`](https://github.com/nipreps/migas-py/compare/0.1.0...0.1.1)

## 0.1.0 (2022-07-14)


Full set of changes: [`0.0.4...0.1.0`](https://github.com/nipreps/migas-py/compare/0.0.4...0.1.0)

## 0.0.4 (2022-07-11)


Full set of changes: [`0.0.3...0.0.4`](https://github.com/nipreps/migas-py/compare/0.0.3...0.0.4)

## 0.0.3 (2022-07-11)


Full set of changes: [`0.0.2...0.0.3`](https://github.com/nipreps/migas-py/compare/0.0.2...0.0.3)

## 0.0.2 (2022-07-11)


Full set of changes: [`0.0.1...0.0.2`](https://github.com/nipreps/migas-py/compare/0.0.1...0.0.2)

## 0.0.1 (2022-07-08)
