import unittest

from synthetic_app import SCENARIOS, get_response, page


class FixtureTests(unittest.TestCase):
    def test_ground_truth_not_served(self):
        for scenario in SCENARIOS.values():
            with self.subTest(scenario=scenario["id"]):
                status, body = get_response('/?scenario=' + scenario['id'])
                self.assertEqual(status, 200)
                self.assertNotIn(scenario['expected'].encode(), body)
                self.assertIn(b"synthetic_usage", body)

    def test_policy_is_escaped(self):
        scenario = dict(SCENARIOS['conditional'], policy='<script>alert(1)</script>')
        self.assertIn(b'&lt;script&gt;', page(scenario))
        self.assertNotIn(b'<script>alert(1)', page(scenario))

    def test_no_file_routes_or_unknown_scenarios(self):
        for path in ('/fixtures/scenarios.json', '/../outside-fixture.txt', '/.env'):
            self.assertEqual(get_response(path)[0], 404)
        self.assertEqual(get_response('/?scenario=missing')[0], 400)


if __name__ == '__main__':
    unittest.main()
