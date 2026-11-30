import copy
import json
from unittest import TestCase, mock
import registry as r

DATA = json.loads((r.HERE / "catalog.json").read_text())


class DirectoryTest(TestCase):
    def test_human_directory_matches(self):
        from index_catalog import render
        self.assertEqual(render(DATA), (r.HERE / "LABS.md").read_text())

    def test_curation(self):
        r.check(DATA)
        for change in (lambda d: d['labs'].append(d['labs'][0]),
                       lambda d: d['labs'][0]['routes'][0].update(exchange_booking='live'),
                       lambda d: d['labs'][0]['routes'][0].update(sources=[])):
            bad = copy.deepcopy(DATA)
            change(bad)
            with self.assertRaises(ValueError):
                r.check(bad)

    def test_offline_discovery(self):
        with mock.patch.object(r, 'fetch', side_effect=OSError):
            r.catalog.cache_clear()
            try:
                query = r.search('powder', 'proposal')
                self.assertEqual(query['source'], 'bundled_snapshot')
                self.assertIn('diamond', [x['id'] for x in query['labs']])
                self.assertEqual(r.search('diamond', 'api')['count'], 0)
                self.assertEqual(len(r.details('ionq')['lab']['routes']), 2)
                with self.assertRaises(ValueError):
                    r.details('missing')
            finally:
                r.catalog.cache_clear()

    def test_only_physical_qpus(self):
        rows = b'| A | A | gate | QPU | arn:q/device/qpu/aqt/a | EU |\n| B | B | gate | Local simulator | n/a | EU |'
        result = r.read_inventory('aqt', lambda url: rows)
        self.assertEqual([x['name'] for x in result['instruments']], ['A'])
        self.assertEqual(result['availability'], 'unknown')

    def test_failure_is_visible(self):
        with mock.patch.object(r, 'read_inventory', side_effect=OSError):
            cached = r.instruments('lco')
            self.assertTrue(cached['observed_at'])
            self.assertEqual(cached['status'], 'last_observation_provider_unavailable')
