import pytest

from tests.mock_sources import MockSourceServer


@pytest.fixture
def mock_sources(tmp_path):
    with MockSourceServer(tmp_path, http_port=0, ais_port=0) as sources:
        sources.add_image("2026-01-01T10-00-00")
        yield sources
