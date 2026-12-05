"""Tests for app.cli.parse_communities using the interests.txt data file."""
from pathlib import Path

from app.cli import parse_communities
from app.utils import file_get_contents

REPO_ROOT = Path(__file__).resolve().parent.parent


def _interests():
    return file_get_contents(str(REPO_ROOT / 'interests.txt'))


def test_parse_communities_gaming():
    result = parse_communities(_interests(), 'gaming')
    assert 'https://' in result
    assert result != ''


def test_parse_communities_chilling():
    result = parse_communities(_interests(), 'chilling')
    assert 'https://lemmy.world/c/til' in result


def test_parse_communities_mental_health():
    result = parse_communities(_interests(), 'mental health')
    assert result != ''


def test_parse_communities_unknown_segment_returns_empty():
    result = parse_communities(_interests(), 'nonexistent_segment_xyz')
    assert result == ''
