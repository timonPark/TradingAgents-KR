"""Shared pytest fixtures that prevent CI hangs when API keys are absent."""

import os
import socket

import pytest


def _blank_settings_overlay():
    """Blank every TRADINGAGENTS_* setting before the package is imported.

    The package loads .env on import and folds these variables into
    DEFAULT_CONFIG, so a contributor's own settings would become the defaults
    the suite asserts on. A blank value is still present, so load_dotenv leaves
    it alone, and the overlay reads it as unset. Tests of the overlay set their own.
    """
    from dotenv import dotenv_values, find_dotenv

    names = set(os.environ)
    for filename in (".env", ".env.enterprise"):
        names |= set(dotenv_values(find_dotenv(filename, usecwd=True)))
    for name in names:
        if name.startswith("TRADINGAGENTS_"):
            os.environ[name] = ""


_blank_settings_overlay()


def _own_file_locations():
    """Keep the suite's results, cache and memory log in a directory of its own.

    Set before the package is imported, whose defaults put them in the user's
    home: a test reading the user's cache would see what their runs fetched.
    """
    import tempfile

    home = tempfile.mkdtemp(prefix="tradingagents-tests-")
    os.environ["TRADINGAGENTS_RESULTS_DIR"] = os.path.join(home, "logs")
    os.environ["TRADINGAGENTS_CACHE_DIR"] = os.path.join(home, "cache")
    os.environ["TRADINGAGENTS_MEMORY_LOG_PATH"] = os.path.join(home, "memory", "trading_memory.md")


_own_file_locations()


def pytest_configure(config):
    for marker in ("unit", "integration", "smoke"):
        config.addinivalue_line("markers", f"{marker}: {marker}-level tests")
    # yfinance caches each symbol's time zone on disk, in the home directory
    # by default; the suite keeps it in a directory of its own.
    import tempfile

    import yfinance

    yfinance.set_tz_cache_location(tempfile.mkdtemp(prefix="tradingagents-tests-yf-"))


@pytest.fixture(autouse=True)
def _no_network(request, monkeypatch):
    """Tests do not reach the network; one that must is marked integration."""
    if request.node.get_closest_marker("integration"):
        return

    def refuse(*args, **kwargs):
        raise OSError(f"test tried to reach the network: {args[1:] or kwargs}")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: refuse(None, *a))
    # yfinance's HTTP client is libcurl, which never touches Python's sockets.
    from curl_cffi import requests as curl_requests

    monkeypatch.setattr(curl_requests.Session, "request", refuse)
    monkeypatch.setattr(curl_requests.AsyncSession, "request", refuse)


@pytest.fixture(autouse=True)
def _at_a_terminal(monkeypatch):
    """Tests of the interactive steps run as if at a terminal; pytest's stdin is
    not one. A test of an unattended run sets isatty to False itself."""
    import sys

    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)


@pytest.fixture(autouse=True)
def _own_cli_prefs(tmp_path, monkeypatch):
    """The CLI keeps the last run's selections in the user's home; tests keep theirs apart."""
    monkeypatch.setattr("cli.prefs._PREFS_PATH", tmp_path / "cli_prefs.json")


# Task 2 (#21): 외부 LLM provider API 키 환경변수는 전부 삭제되었습니다 —
# Claude Code 는 OAuth 토큰으로 인증 (ADR-0001). 남은 두 개는:
# - ALPHA_VANTAGE_API_KEY: alpha_vantage vendor 가 아직 유지됨 (Task 6 에서
#   pykrx 로 교체되면 제거 예정).
# - ANTHROPIC_API_KEY: TRADINGAGENTS_CLAUDE_BARE=1 escape hatch 에서만 사용
#   (CLAUDE.md §4.6 참조). 운영 환경에서는 사용 금지.
_API_KEY_ENV_VARS = (
    "ALPHA_VANTAGE_API_KEY",
    "ANTHROPIC_API_KEY",
)


@pytest.fixture(autouse=True)
def _dummy_api_keys(monkeypatch):
    for env_var in _API_KEY_ENV_VARS:
        # `or` not a .get default: an env var present but empty (e.g. a key left
        # blank in a .env copied from .env.example) must still get the placeholder.
        monkeypatch.setenv(env_var, os.environ.get(env_var) or "placeholder")


# Task 11 (#91): opt-in 통합 테스트 공용 헬퍼. API 키 요구 vendor 테스트가
# 환경변수 없을 때 깔끔히 skip 하도록. unit 테스트에는 영향 없음 (autouse 아님).
@pytest.fixture
def dart_api_key():
    """``DART_API_KEY`` 가 없으면 통합 테스트 skip."""
    key = os.environ.get("DART_API_KEY", "").strip()
    if not key:
        pytest.skip("DART_API_KEY 환경변수 필요 — 로컬 .env 에 설정하세요")
    return key


@pytest.fixture
def ecos_api_key():
    """``ECOS_API_KEY`` 가 없으면 통합 테스트 skip."""
    key = os.environ.get("ECOS_API_KEY", "").strip()
    if not key:
        pytest.skip("ECOS_API_KEY 환경변수 필요 — 로컬 .env 에 설정하세요")
    return key


@pytest.fixture
def claude_cli_available():
    """``claude`` CLI 가 PATH 에 없으면 skip."""
    import shutil

    if shutil.which("claude") is None:
        pytest.skip("claude CLI 를 PATH 에서 찾을 수 없음 — @anthropic-ai/claude-code 설치 필요")
    return True


@pytest.fixture
def krx_web(monkeypatch):
    """KRX 호출 수 테스트 준비 (#353). KRX 기능의 호출 수 테스트는 이 fixture 를 쓴다.

    - KRX 로그인을 건너뛴다.
    - pykrx 지수 목록 캐시(``IndexTicker`` 싱글턴)를 비운다.
    - pykrx 웹 조회 층을 MagicMock 으로 바꿔 돌려준다. 테스트는 ``return_value``·``side_effect``
      로 응답을 정하고 ``call_count``·``call_args_list`` 로 호출 수와 인자를 읽는다.

    공개 함수(``pykrx.stock.*``)가 아니라 웹 조회 층을 모의하므로 공개 함수가 안에서 더 보내는
    요청도 센다 (docs/workflow/real-check.md "호출 수 테스트"). 여기 없는 KRX 요청은 autouse
    ``_no_network`` 에 막혀 실패로 드러난다. 종목 일봉(``get_market_ohlcv_by_date``)은 네이버로
    가므로 세지 않는다. 목록에 있는 함수는 값을 정하지 않아도 MagicMock 이 받아 주므로, 호출 수는
    돌려준 모의 전체를 더해 센다 (``sum(m.call_count for m in krx_web.values())``).
    """
    from contextlib import nullcontext
    from unittest.mock import MagicMock

    from pykrx.website.krx.market.ticker import IndexTicker

    monkeypatch.setattr("tradingagents.dataflows.vendors.krx_session.authenticated_pykrx", nullcontext)
    monkeypatch.setattr(IndexTicker, "_instance", None)
    targets = {
        "index_ohlcv": "pykrx.website.krx.get_index_ohlcv_by_date",
        "tickers": "pykrx.website.krx.get_market_ohlcv_by_ticker",
        "classifications": "pykrx.website.krx.get_market_sector_classifications",
        "index_list": "pykrx.website.krx.market.core.전체지수기본정보.fetch",
        "portfolio": "pykrx.website.krx.get_index_portfolio_deposit_file",
    }
    mocks = {name: MagicMock() for name in targets}
    for name, target in targets.items():
        monkeypatch.setattr(target, mocks[name])
    return mocks


@pytest.fixture(autouse=True)
def _isolate_config():
    """Reset the global dataflows config before and after each test.

    ``set_config`` merges (it never clears keys absent from the override), so a
    test that sets e.g. ``tool_vendors`` would otherwise leak into later tests
    and make routing behavior order-dependent. Replace the global outright so
    every test starts from a clean DEFAULT_CONFIG.
    """
    import copy

    import tradingagents.dataflows.config as config_module
    import tradingagents.default_config as default_config

    config_module._config = copy.deepcopy(default_config.DEFAULT_CONFIG)
    yield
    config_module._config = copy.deepcopy(default_config.DEFAULT_CONFIG)
