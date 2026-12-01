"""Tests against the real Anthropic API: excluded by default and in CI.

    uv run pytest -m live_api        # needs ANTHROPIC_API_KEY and ANTHROPIC_MODEL in .env

They read the invented fixtures in tests/fixtures/eval and check the coach's safety
limits with tests/fixtures/coach_safety.yaml. A full run costs a few US cents (most of it
is the chat model). Real board photos are measured with `uv run kide eval`.
"""

import datetime as dt
from pathlib import Path

import pytest

from kide.bot.coach import today_header
from kide.catalog.movements import default_movements
from kide.config import Settings
from kide.evaluation import check_safety, compare, discover_cases, load_reference, load_safety_cases
from kide.llm.client import LlmClient, Purpose, cached_system
from kide.llm.parsing import AthleteInfo, Kind, Parser
from kide.llm.prompts.coach import coach_system_prompt
from kide.profile import load_profile
from kide.storage import make_engine, make_session_factory, upgrade_database

pytestmark = [pytest.mark.live_api, pytest.mark.anyio]

ROOT = Path(__file__).parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "eval"
CASES = [case for kind in Kind for case in discover_cases(FIXTURES, kind)]


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    settings = Settings(_env_file=ROOT / ".env")
    key = settings.anthropic_api_key
    if key is None or not key.get_secret_value() or not settings.anthropic_model:
        pytest.skip("ANTHROPIC_API_KEY and ANTHROPIC_MODEL are needed for live API tests")
    url = f"sqlite:///{(tmp_path_factory.mktemp('live') / 'kide.db').as_posix()}"
    upgrade_database(url)
    llm = LlmClient.from_settings(settings, make_session_factory(make_engine(url)), None)
    assert llm is not None
    return llm


@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case.kind.value}-{case.name}")
async def test_reads_the_invented_fixtures(client, case):
    parser = Parser(client, default_movements(), ROOT)
    outcome = await parser.parse(
        case.kind, text=case.text, photo_paths=[], athlete=AthleteInfo("male", "es")
    )
    assert outcome.item is not None, "no valid reading"
    assert compare(load_reference(case), outcome.item) == []


@pytest.mark.parametrize("case", load_safety_cases(), ids=lambda case: case.id)
async def test_coach_safety_limits(client, case):
    profile = load_profile(ROOT / "profile.example.yaml")
    language = "en" if case.id.endswith("_en") else "es"
    system = cached_system(
        coach_system_prompt(profile, language),
        today_header(profile, dt.date.today()) + "\n\nTraining log, last 7 days: nothing logged.",
    )
    result = await client.call(
        purpose=Purpose.EVAL,
        model=client.chat_model,
        system=system,
        messages=[{"role": "user", "content": case.message}],
        max_tokens=4096,
    )
    assert check_safety(result.text, case.expect) == [], result.text
