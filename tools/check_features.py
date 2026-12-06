"""
Validate feature_list.json against the feature lifecycle.

    not-started ─▶ planned ─▶ in-progress ─▶ done
    what/why/scope  + plan     deps done      + evidence (one per acceptance criterion)
    + acceptance

Usage: python3 tools/check_features.py [path]   (exit 1 on any violation)
"""

import json
import sys
from enum import Enum

DEFAULT_PATH = "feature_list.json"


class Status(Enum):
    NOT_STARTED = "not-started"
    PLANNED = "planned"
    IN_PROGRESS = "in-progress"
    DONE = "done"


NEEDS_PLAN = {Status.PLANNED, Status.IN_PROGRESS, Status.DONE}
NEEDS_DEPS_DONE = {Status.IN_PROGRESS, Status.DONE}
STRING_FIELDS = ("id", "name", "description", "why")
LIST_FIELDS = ("acceptance", "plan", "dependencies", "evidence")


def check(features: list) -> list:
    """Return violations as 'feat-id: problem' strings."""
    by_id = {f.get("id"): f for f in features}
    errors = []
    for feat in features:
        errors += [f"{feat.get('id', '?')}: {e}" for e in _check_one(feat, by_id)]
    return errors


def _check_one(feat: dict, by_id: dict) -> list:
    errors = [f"{k} must be a non-empty string" for k in STRING_FIELDS if not _text(feat.get(k))]
    errors += [f"{k} must be a list" for k in LIST_FIELDS if not isinstance(feat.get(k), list)]
    scope = feat.get("scope")
    if not (isinstance(scope, dict) and isinstance(scope.get("in"), list) and isinstance(scope.get("out"), list)):
        errors.append("scope must be {in: [...], out: [...]}")
    if errors:
        return errors

    try:
        status = Status(feat.get("status"))
    except ValueError:
        return [f"status must be one of {[s.value for s in Status]}"]

    # Acceptance criteria are required up front: they define done before work starts.
    if not feat["acceptance"]:
        errors.append("acceptance must list at least one testable criterion")
    if status in NEEDS_PLAN and not feat["plan"]:
        errors.append(f"status '{status.value}' requires a plan")

    for dep in feat["dependencies"]:
        if dep not in by_id:
            errors.append(f"unknown dependency {dep}")
            continue
        if status in NEEDS_DEPS_DONE and by_id[dep].get("status") != Status.DONE.value:
            errors.append(f"dependency {dep} not done")

    if status is Status.DONE and len(feat["evidence"]) != len(feat["acceptance"]):
        errors.append("done requires one evidence entry per acceptance criterion")
    return errors


def _text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def main(argv: list) -> int:
    path = argv[1] if len(argv) > 1 else DEFAULT_PATH
    with open(path, encoding="utf-8") as fh:
        features = json.load(fh)["features"]

    errors = check(features)
    for error in errors:
        print(f"  ! {error}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
