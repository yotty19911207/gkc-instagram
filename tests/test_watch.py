import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'mac'))
import run_and_watch as w


class Failures(unittest.TestCase):
    def test_前回より新しい失敗だけ(self):
        r = lambda i, c, s='completed': {'databaseId': i, 'conclusion': c, 'status': s}
        got = w.new_failures([r(5, 'failure'), r(4, 'success'), r(6, '', 'in_progress'), r(3, 'failure'), r(7, 'timed_out')], 3)
        self.assertEqual([x['databaseId'] for x in got], [5, 7])
