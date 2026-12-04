"""Requires TEST_ORACLE_* environment variables and a migrated test schema."""
import os, pytest
pytestmark=pytest.mark.skipif(not os.getenv("TEST_ORACLE_DSN"),reason="Oracle test DB not configured")
def test_oracle_environment_is_explicit(): assert os.getenv("TEST_ORACLE_DSN")
