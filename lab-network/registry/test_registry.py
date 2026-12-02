import copy
import json
from unittest import TestCase, mock
import registry as r

DATA = json.loads((r.HERE / "catalog.json").read_text())


class DirectoryTest(TestCase):
    def test_human_directory_matches(self):
        from index_catalog import render
        self.assertEqual(render(DATA), (r.HERE / "LABS.md").read_text())

    def test_wet_lab_and_named_provider_discovery(self):
        with mock.patch.object(r, 'catalog', return_value=(DATA, 'test')):
            for term in ('wet lab', 'wetlab', 'wetlabs'):
                ids = {row['id'] for row in r.search(term)['labs']}
                self.assertTrue({'scientist-com', 'science-exchange', 'emerald', 'strateos', 'litmus-science'} <= ids)
            for term, lab_id in [('Kenya soil', 'cropnuts'), ('India water', 'ncess-hydrochemical'),
                                 ('Australia petrography', 'monash-petrographic')]:
                self.assertIn(lab_id, {lab['id'] for lab in r.search(term)['labs']})
            for term in ('Strateos', 'Litmus', 'core facilities'):
                self.assertGreater(r.search(term)['count'], 0)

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


class CoverageTest(TestCase):
    def test_source_counts_and_resolvable_search(self):
        from facilities import cpsc_snapshot, directory_coverage, facility_details, search_facilities
        with mock.patch("facilities.catalog", return_value=(DATA,"bundled_snapshot")):
            totals = directory_coverage()
            self.assertEqual(totals["cpsc_registrations"], totals["cpsc_source_total"])
            rows = cpsc_snapshot()["labs"]
            self.assertEqual(len({r["id"] for r in rows}), len(rows))
            self.assertEqual(sum(totals["cpsc_by_body"].values()), len(rows))
            for roster in DATA["rosters"].values():
                ids = roster["lab_ids"]
                self.assertEqual(len(ids),len(set(ids)))
                self.assertTrue(set(ids) <= {lab["id"] for lab in DATA["labs"]})
            water = search_facilities("commercial water", "elap", limit=2)
            self.assertEqual(water["count"], totals["elap_commercial"])
            self.assertEqual(facility_details(water["results"][0]["id"])["booking"], "discovery_only")
            first = search_facilities("lead XRF","cpsc",limit=1)
            self.assertGreater(first["count"],1)
            second = search_facilities("lead XRF","cpsc",offset=first["next_offset"],limit=1)
            self.assertNotEqual(first["results"][0]["id"],second["results"][0]["id"])
            self.assertTrue(any("XRF" in s for s in facility_details(first["results"][0]["id"])["scopes"]))
            sites = search_facilities("Germany calibration","element")
            self.assertGreater(sites["count"],0)
            self.assertTrue(all(s["country"]=="Germany" for s in sites["results"]))
            self.assertEqual(search_facilities("",limit=1)["count"],totals["elap_registrations"]+len(rows)+totals["directory_entries"]+sum(totals["named_locations_by_supplier"].values()))

    def test_published_snapshot_cannot_hide_newer_local_revision(self):
        older = dict(DATA)
        older.pop("revision")
        with mock.patch.object(r,"fetch",return_value=json.dumps(older).encode()):
            r.catalog.cache_clear()
            try:
                self.assertEqual(r.catalog(0)[1],"newer_bundled_snapshot")
            finally:
                r.catalog.cache_clear()
