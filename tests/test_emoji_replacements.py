import unittest
from unittest.mock import patch

from app.utils import allowlist_html, get_emoji_pattern, markdown_to_html


EMOJI_REPLACEMENTS = {
    ':smile:': 'https://example.com/emoji/smile.png',
    ':heart:': 'https://example.com/emoji/heart.png',
}

SMILE_IMG = '<img height="30" loading="lazy" referrerpolicy="no-referrer" src="https://example.com/emoji/smile.png" width="30"/>'
HEART_IMG = '<img height="30" loading="lazy" referrerpolicy="no-referrer" src="https://example.com/emoji/heart.png" width="30"/>'


def render(html, replacements=EMOJI_REPLACEMENTS):
    """Run allowlist_html() on the production path (test_env=False), mocking the DB-backed lookups."""
    with patch('app.utils.get_emoji_replacements', return_value=replacements), \
            patch('app.utils.fediverse_domains', return_value=[]):
        return allowlist_html(html)


class TestEmojiReplacements(unittest.TestCase):
    """Tests for the ':emoji:' -> <img> replacement block in allowlist_html().

    The block only runs when test_env is False, so these tests mock
    get_emoji_replacements() and fediverse_domains() instead of using a database.
    The allowlist preserves the inserted referrerpolicy attribute, and
    loading="lazy" is added to every img.
    """

    def setUp(self):
        """Prevent the module-level pattern cache from leaking between tests."""
        cache_patcher = patch('app.utils._emoji_pattern_cache', (0.0, None, None))
        cache_patcher.start()
        self.addCleanup(cache_patcher.stop)

    def test_basic_emoji_replacement(self):
        """A known :emoji: token is replaced with an img tag"""
        result = render('<p>hello :smile: world</p>')
        self.assertEqual(result, f'<p>hello {SMILE_IMG} world</p>')

    def test_emoji_replacement_case_insensitive(self):
        """Matching is case-insensitive; the lookup lowercases the matched token"""
        result = render('<p>:SMILE: :Smile: :smile:</p>')
        self.assertEqual(result, f'<p>{SMILE_IMG} {SMILE_IMG} {SMILE_IMG}</p>')

    def test_multiple_emojis(self):
        """Different and repeated emoji tokens are all replaced"""
        result = render('<p>:smile: and :heart: and :smile:</p>')
        self.assertEqual(result, f'<p>{SMILE_IMG} and {HEART_IMG} and {SMILE_IMG}</p>')

    def test_unknown_emoji_left_untouched(self):
        """Tokens not in the replacements dict are left as text"""
        result = render('<p>hello :unknown: world</p>')
        self.assertEqual(result, '<p>hello :unknown: world</p>')

    def test_emoji_in_code_not_replaced(self):
        """Emoji tokens inside <code> snippets are stashed before replacement and restored after"""
        result = render('<p><code>:smile:</code></p>')
        self.assertEqual(result, '<p><code>:smile:</code></p>')

    def test_empty_replacements_noop(self):
        """An empty replacements dict skips the replacement entirely"""
        result = render('<p>hello :smile: world</p>', replacements={})
        self.assertEqual(result, '<p>hello :smile: world</p>')

    def test_mixed_case_key_keyerror_swallowed(self):
        """A replacements dict with uppercase keys makes the lowercased lookup raise KeyError,
        which is caught, leaving the html unmodified (no partial substitution)."""
        result = render('<p>hello :smile: world</p>', replacements={':Smile:': 'https://example.com/s.png'})
        self.assertEqual(result, '<p>hello :smile: world</p>')

    def test_test_env_skips_emoji_replacement(self):
        """When test_env is truthy the emoji block is skipped and the DB is never queried"""
        with patch('app.utils.get_emoji_pattern') as mock_pattern:
            result = allowlist_html('<p>hello :smile: world</p>', test_env={'fn_string': 'fn-test'})
        self.assertEqual(result, '<p>hello :smile: world</p>')
        mock_pattern.assert_not_called()

    def test_markdown_to_html_emoji(self):
        """End-to-end: emoji replacement works through markdown_to_html()"""
        with patch('app.utils.get_emoji_replacements', return_value=EMOJI_REPLACEMENTS), \
                patch('app.utils.fediverse_domains', return_value=[]):
            result = markdown_to_html('hello :smile: world')
        self.assertEqual(result, f'<p>hello {SMILE_IMG} world</p>\n')

    def test_markdown_to_html_emoji_in_code(self):
        """End-to-end: emoji tokens in inline and fenced code blocks are not replaced"""
        with patch('app.utils.get_emoji_replacements', return_value=EMOJI_REPLACEMENTS), \
                patch('app.utils.fediverse_domains', return_value=[]):
            result = markdown_to_html('use `:smile:` here')
            self.assertEqual(result, '<p>use <code>:smile:</code> here</p>\n')
            result = markdown_to_html('```\n:smile:\n```')
            self.assertEqual(result, '<pre><code>:smile:\n</code></pre>\n')

    def test_pattern_cache_hit_and_expiry(self):
        """The compiled pattern is reused for 60 seconds, then rebuilt."""
        with patch('app.utils.get_emoji_replacements', return_value=EMOJI_REPLACEMENTS) as mock_replacements, \
                patch('app.utils.time.monotonic', return_value=100.0) as mock_time:
            replacements, pattern = get_emoji_pattern()

            mock_time.return_value = 101.0
            cached_replacements, cached_pattern = get_emoji_pattern()
            self.assertIs(cached_replacements, replacements)
            self.assertIs(cached_pattern, pattern)
            mock_replacements.assert_called_once_with()

            mock_time.return_value = 160.0
            get_emoji_pattern()
            self.assertEqual(mock_replacements.call_count, 2)


if __name__ == '__main__':
    unittest.main()
