import re

from django.conf import settings
from django.test import SimpleTestCase

from .testing import endpoint_signatures


class ApiDocCoverageTests(SimpleTestCase):
    def documented(self):
        text = (settings.BASE_DIR / 'docs' / 'API.md').read_text(encoding='utf-8')
        return set(re.findall(r'^###\s+([A-Z]+)\s+(/api/\S+)', text, re.MULTILINE))

    def test_every_endpoint_is_documented(self):
        missing = sorted(endpoint_signatures() - self.documented())
        self.assertEqual(missing, [], 'Add these to docs/API.md as "### METHOD /path".')

    def test_the_doc_lists_no_removed_endpoint(self):
        stale = sorted(self.documented() - endpoint_signatures())
        self.assertEqual(stale, [], 'These are in docs/API.md but not in the code.')