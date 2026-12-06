"""Unit tests for tools/check_features.py (feature lifecycle rules)."""

import json

import pytest

from tools import check_features as cf


def feat(fid="feat-001", status="not-started", **overrides):
    base = {
        "id": fid,
        "name": "Name",
        "description": "What",
        "why": "Why",
        "scope": {"in": ["a.py"], "out": ["data/"]},
        "acceptance": ["criterion"],
        "plan": [],
        "dependencies": [],
        "status": status,
        "evidence": [],
    }
    return {**base, **overrides}


def test_valid_not_started():
    assert cf.check([feat()]) == []


def test_valid_done_chain():
    features = [
        feat("feat-001", "done", plan=["p"], evidence=["e"]),
        feat("feat-002", "in-progress", plan=["p"], dependencies=["feat-001"]),
    ]
    assert cf.check(features) == []


@pytest.mark.parametrize("field", ["name", "why"])
def test_missing_string_field(field):
    assert cf.check([feat(**{field: " "})]) == [f"feat-001: {field} must be a non-empty string"]


def test_missing_list_field():
    assert cf.check([feat(plan=None)]) == ["feat-001: plan must be a list"]


@pytest.mark.parametrize("scope", [None, {"in": []}, {"in": [], "out": "x"}])
def test_bad_scope(scope):
    assert cf.check([feat(scope=scope)]) == ["feat-001: scope must be {in: [...], out: [...]}"]


def test_unknown_id_label():
    bad = feat(why="")
    del bad["id"]
    assert cf.check([bad])[0].startswith("?: id must be")


def test_bad_status():
    assert "status must be one of" in cf.check([feat(status="wip")])[0]


def test_empty_acceptance():
    assert cf.check([feat(acceptance=[])]) == ["feat-001: acceptance must list at least one testable criterion"]


def test_planned_needs_plan():
    assert cf.check([feat(status="planned")]) == ["feat-001: status 'planned' requires a plan"]


def test_unknown_dependency():
    assert cf.check([feat(dependencies=["feat-999"])]) == ["feat-001: unknown dependency feat-999"]


def test_in_progress_needs_deps_done():
    features = [feat("feat-001"), feat("feat-002", "in-progress", plan=["p"], dependencies=["feat-001"])]
    assert cf.check(features) == ["feat-002: dependency feat-001 not done"]


def test_done_needs_evidence_per_criterion():
    errors = cf.check([feat(status="done", plan=["p"], acceptance=["a", "b"], evidence=["e"])])
    assert errors == ["feat-001: done requires one evidence entry per acceptance criterion"]


def test_main_exit_codes(tmp_path, capsys):
    good = tmp_path / "good.json"
    good.write_text(json.dumps({"features": [feat()]}))
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"features": [feat(status="planned")]}))

    assert cf.main(["x", str(good)]) == 0
    assert cf.main(["x", str(bad)]) == 1
    assert "requires a plan" in capsys.readouterr().err


def test_main_default_path(monkeypatch, tmp_path):
    (tmp_path / cf.DEFAULT_PATH).write_text(json.dumps({"features": [feat()]}))
    monkeypatch.chdir(tmp_path)
    assert cf.main(["x"]) == 0
