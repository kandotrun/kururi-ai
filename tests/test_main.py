from pathlib import Path

import pytest

from cli.constants import DEFAULT_DOWNLOAD_TIMEOUT, DEFAULT_MODEL_URL
from cli.main import build_parser, resolve_checkpoint_args


def test_resolve_checkpoint_args_handles_blank_env_and_normalizes_sha(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("KURURI_MODEL_URL", "   ")
    monkeypatch.setenv("KURURI_MODEL_SHA256", "  ABCDEF0123  ")
    monkeypatch.setenv("KURURI_MODEL_TIMEOUT", "  ")

    args = build_parser().parse_args(["predict", "--image", "photo.jpg"])
    checkpoint_path, model_url, model_sha, timeout = resolve_checkpoint_args(args)

    assert checkpoint_path == Path("models/kururi-orient-v1.pth")
    assert model_url == DEFAULT_MODEL_URL
    assert model_sha == "abcdef0123"
    assert timeout == DEFAULT_DOWNLOAD_TIMEOUT


def test_resolve_checkpoint_args_treats_blank_sha_env_as_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("KURURI_MODEL_URL", raising=False)
    monkeypatch.setenv("KURURI_MODEL_SHA256", "   ")
    monkeypatch.delenv("KURURI_MODEL_TIMEOUT", raising=False)

    args = build_parser().parse_args(["predict", "--image", "photo.jpg"])
    _, _, model_sha, _ = resolve_checkpoint_args(args)

    assert model_sha is None


@pytest.mark.parametrize("raw_timeout", ["0", "-5"])
def test_resolve_checkpoint_args_rejects_non_positive_cli_timeout(
    monkeypatch: pytest.MonkeyPatch, raw_timeout: str
) -> None:
    monkeypatch.delenv("KURURI_MODEL_TIMEOUT", raising=False)
    args = build_parser().parse_args(
        ["predict", "--image", "photo.jpg", "--download-timeout", raw_timeout]
    )

    with pytest.raises(ValueError, match="positive integer"):
        resolve_checkpoint_args(args)


@pytest.mark.parametrize("env_timeout", ["0", "-10", "invalid"])
def test_resolve_checkpoint_args_rejects_invalid_env_timeout(
    monkeypatch: pytest.MonkeyPatch, env_timeout: str
) -> None:
    monkeypatch.setenv("KURURI_MODEL_TIMEOUT", env_timeout)
    args = build_parser().parse_args(["predict", "--image", "photo.jpg"])

    with pytest.raises(ValueError, match="positive integer"):
        resolve_checkpoint_args(args)
