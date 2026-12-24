# -*- coding: utf-8 -*-
"""post.py のテスト（APIは呼ばない）。 python3 -m unittest discover tests"""
import datetime as dt, json, os, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import post

JST = post.JST
ENV = {'IG_ACCESS_TOKEN': 't', 'IG_USER_ID': '1', 'IMAGE_BASE_URL': 'https://example.com', 'COMMIT_HOOK': ''}


def entry(**kw):
    return dict({'account': 'gunma_edu_work', 'date': '2027-01-05', 'time': '20:00', 'post': 'r1', 'approved': True}, **kw)


def at(s):
    return dt.datetime.strptime(s, '%Y-%m-%d %H:%M').replace(tzinfo=JST)


class Due(unittest.TestCase):
    def test_時間が来たものだけ(self):
        self.assertEqual(post.due_entries([entry()], [], at('2027-01-05 19:59')), [])
        self.assertEqual(len(post.due_entries([entry()], [], at('2027-01-05 20:00'))), 1)

    def test_別アカウントとaccountなしは出さない(self):
        old = entry(); del old['account']
        self.assertEqual(post.due_entries([entry(account='gkc_ht'), old], [], at('2027-01-05 20:05')), [])

    def test_未承認と投稿済みは出さない(self):
        now = at('2027-01-05 20:05')
        self.assertEqual(post.due_entries([entry(approved=False)], [], now), [])
        self.assertEqual(post.due_entries([entry()], [{'post': 'r1', 'status': 'published'}], now), [])

    def test_24時間を過ぎたら出し忘れになる(self):
        now = at('2027-01-06 20:00')
        self.assertEqual(post.due_entries([entry()], [], now), [])
        self.assertEqual(len(post.missed_entries([entry()], [], now)), 1)
        self.assertEqual(post.missed_entries([entry()], [{'post': 'r1', 'scheduled': '2027-01-05 20:00', 'status': 'missed'}], now), [])
        self.assertEqual(post.missed_entries([entry(approved=False), entry(account='gkc_ht')], [], now), [])

    def test_日時を入れ直した予定は出し忘れの記録があっても出る(self):
        rec = [{'post': 'r1', 'scheduled': '2027-01-05 20:00', 'status': 'missed'}]
        self.assertEqual(len(post.due_entries([entry(date='2027-01-07')], rec, at('2027-01-07 20:05'))), 1)


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        d = os.path.join(self.dir, 'posts', 'r1')
        os.makedirs(d)
        with open(os.path.join(d, 'video.mp4'), 'wb') as f:
            f.write(b'\x00\x00\x00\x08ftyp\x00\x00\x00\x08moov\x00\x00\x00\x08mdat')
        with open(os.path.join(d, 'caption.txt'), 'w', encoding='utf-8') as f:
            f.write('本文')
        self.write('schedule.json', [entry()])
        self.write('posted.json', [])
        for p in (mock.patch.object(post, 'HERE', self.dir), mock.patch.dict(os.environ, ENV)):
            p.start(); self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def write(self, n, v):
        with open(os.path.join(self.dir, n), 'w', encoding='utf-8') as f:
            json.dump(v, f)

    def posted(self):
        with open(os.path.join(self.dir, 'posted.json'), encoding='utf-8') as f:
            return json.load(f)

    def run_main(self, now, username='gunma_edu_work', fail_upload=False):
        self.calls = []

        def api(method, path, params, token):
            self.calls.append((method, path, params))
            if params.get('fields') == 'username':
                return {'username': username}
            if params.get('fields') == 'status_code':
                return {'status_code': 'FINISHED'}
            return {'id': '99'}

        up = mock.Mock(side_effect=RuntimeError('だめ') if fail_upload else None)
        with mock.patch.object(post, 'api', api), mock.patch.object(post, 'upload_video', up), \
                mock.patch.object(sys, 'argv', ['post.py', '--now', now]):
            post.main()
        return up

    def test_リールを出す(self):
        up = self.run_main('2027-01-05T20:05')
        media = [c for c in self.calls if c[1].endswith('/1/media')][0][2]
        self.assertEqual((media['media_type'], media['upload_type'], media['caption']), ('REELS', 'resumable', '本文'))
        self.assertEqual(up.call_count, 1)
        self.assertEqual(self.posted()[0]['status'], 'published')

    def test_別アカウントのトークンなら何も出さず記録もしない(self):
        with self.assertRaises(SystemExit):
            self.run_main('2027-01-05T20:05', username='gkc_ht')
        self.assertTrue(all(c[0] == 'GET' for c in self.calls))
        self.assertEqual(self.posted(), [])

    def test_失敗したら記録して異常終了し次の回は出さない(self):
        with self.assertRaises(RuntimeError):
            self.run_main('2027-01-05T20:05', fail_upload=True)
        self.assertEqual(self.posted()[0]['status'], 'failed')
        self.run_main('2027-01-05T20:47')
        self.assertEqual(self.calls, [])

    def test_出し忘れは1回だけ異常終了で知らせる(self):
        with self.assertRaises(SystemExit) as c:
            self.run_main('2027-01-06T20:17')
        self.assertNotIn(c.exception.code, (0, None))
        self.assertEqual(self.posted()[0]['status'], 'missed')
        self.run_main('2027-01-06T20:47')
        self.assertEqual(self.calls, [])


if __name__ == '__main__':
    unittest.main()
