from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.security.authentication import hash_access_token
from app.security.authorization import (
    require_scope_access,
    user_can_access_scope,
)


@pytest.fixture
def scope_ids():
    return {
        "org_a": uuid4(),
        "org_b": uuid4(),
        "team_a": uuid4(),
        "team_b": uuid4(),
    }


def make_user(role, organization_id, team_id):
    return SimpleNamespace(
        role=role,
        organization_id=organization_id,
        team_id=team_id,
    )


def test_rep_can_access_own_team(scope_ids):
    user = make_user(
        "rep",
        scope_ids["org_a"],
        scope_ids["team_a"],
    )

    assert user_can_access_scope(
        user,
        scope_ids["org_a"],
        scope_ids["team_a"],
    )


def test_rep_cannot_access_another_team(scope_ids):
    user = make_user(
        "rep",
        scope_ids["org_a"],
        scope_ids["team_a"],
    )

    assert not user_can_access_scope(
        user,
        scope_ids["org_a"],
        scope_ids["team_b"],
    )


def test_manager_cannot_access_another_team(scope_ids):
    user = make_user(
        "manager",
        scope_ids["org_a"],
        scope_ids["team_a"],
    )

    assert not user_can_access_scope(
        user,
        scope_ids["org_a"],
        scope_ids["team_b"],
    )


def test_admin_can_access_teams_in_own_organization(scope_ids):
    user = make_user(
        "admin",
        scope_ids["org_a"],
        None,
    )

    assert user_can_access_scope(
        user,
        scope_ids["org_a"],
        scope_ids["team_a"],
    )
    assert user_can_access_scope(
        user,
        scope_ids["org_a"],
        scope_ids["team_b"],
    )


def test_admin_cannot_access_another_organization(scope_ids):
    user = make_user(
        "admin",
        scope_ids["org_a"],
        None,
    )

    assert not user_can_access_scope(
        user,
        scope_ids["org_b"],
        scope_ids["team_b"],
    )


def test_require_scope_access_rejects_out_of_scope_request(scope_ids):
    user = make_user(
        "rep",
        scope_ids["org_a"],
        scope_ids["team_a"],
    )

    with pytest.raises(HTTPException) as exc_info:
        require_scope_access(
            user,
            scope_ids["org_a"],
            scope_ids["team_b"],
        )

    assert exc_info.value.status_code == 404


def test_access_token_hash_is_consistent():
    token = "test-only-access-token"

    first_hash = hash_access_token(token)
    second_hash = hash_access_token(token)

    assert first_hash == second_hash
    assert first_hash != token
    assert len(first_hash) == 64
