import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'mac'))
import run_and_watch as w


class Failures(unittest.TestCase):
    def test_前回より新しい失敗だけ(self):
        r = lambda i, c, s='completed': {'databaseId': i, 'conclusion': c, 'status': s}
        got = w.new_failures([r(5, 'failure'), r(4, 'success'), r(6, '', 'in_progress'), r(3, 'failure'), r(7, 'timed_out')], 3)
        self.assertEqual([x['databaseId'] for x in got], [5, 7])


class Expiry(unittest.TestCase):
    D = w.dt.date

    def test_登録日から60日(self):
        got = w.token_deadline([{'name': 'IG_ACCESS_TOKEN', 'updatedAt': '2026-11-05T05:08:22Z'},
                                {'name': 'GEW_IG_ACCESS_TOKEN', 'updatedAt': '2026-12-24T12:48:39Z'}], 'GEW_IG_ACCESS_TOKEN')
        self.assertEqual(got, self.D(2027, 2, 22))
        self.assertIsNone(w.token_deadline([], 'IG_ACCESS_TOKEN'))

    def test_14日前から7日ごと(self):
        end, D = self.D(2027, 2, 22), self.D
        self.assertFalse(w.should_warn(D(2027, 2, 7), end, None))
        self.assertTrue(w.should_warn(D(2027, 2, 8), end, None))
        self.assertFalse(w.should_warn(D(2027, 2, 14), end, D(2027, 2, 8)))
        self.assertTrue(w.should_warn(D(2027, 2, 15), end, D(2027, 2, 8)))


class Seen(unittest.TestCase):
    def test_途中の実行は次に見る(self):
        r = lambda i, s: {'databaseId': i, 'status': s}
        self.assertEqual(w.seen_until([r(5, 'completed'), r(9, 'completed')]), 9)
        self.assertEqual(w.seen_until([r(5, 'in_progress'), r(9, 'completed')]), 4)
