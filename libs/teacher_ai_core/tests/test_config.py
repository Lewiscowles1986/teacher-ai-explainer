"""Tests for environment-driven bind/port resolution (teacher_ai_core.config)."""

from teacher_ai_core.config import resolve_bind


def test_local_defaults():
    assert resolve_bind({}) == ("0.0.0.0", 8000)


def test_local_be_port_wins_over_port():
    assert resolve_bind({"BE_PORT": "9001", "PORT": "9002"}) == ("0.0.0.0", 9001)


def test_local_port_used_when_be_port_absent():
    assert resolve_bind({"PORT": "9002"}) == ("0.0.0.0", 9002)


def test_empty_be_port_falls_back_instead_of_crashing():
    assert resolve_bind({"BE_PORT": ""}) == ("0.0.0.0", 8000)
    assert resolve_bind({"BE_PORT": "", "PORT": "9100"}) == ("0.0.0.0", 9100)


def test_cloud_run_port_wins_over_stale_be_port():
    env = {"K_SERVICE": "teacher-ai", "PORT": "8080", "BE_PORT": "9001"}
    assert resolve_bind(env) == ("0.0.0.0", 8080)


def test_cloud_run_without_port_uses_be_port():
    assert resolve_bind({"K_SERVICE": "teacher-ai", "BE_PORT": "9001"}) == ("0.0.0.0", 9001)


def test_be_host_overrides_bind_address():
    assert resolve_bind({"BE_HOST": "127.0.0.1"}) == ("127.0.0.1", 8000)


def test_empty_be_host_falls_back_to_default():
    assert resolve_bind({"BE_HOST": ""}) == ("0.0.0.0", 8000)
