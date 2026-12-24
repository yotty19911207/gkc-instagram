# -*- coding: utf-8 -*-
"""
アクセストークンで @gunma_edu_work に投稿できるかを確かめ、そのまま GitHub の Secret に入れる（投稿はしない）。
トークンは画面に表示されない入力欄で聞く。ファイルにも画面にも残さない。

  python3 check_token.py
"""
import getpass, json, os, shutil, subprocess, urllib.error, urllib.parse, urllib.request

ACCOUNT = 'gunma_edu_work'
REPO = 'yotty19911207/gkc-instagram'
HOST, VER = 'graph.facebook.com', 'v27.0'
GH = shutil.which('gh') or os.path.expanduser('~/.local/bin/gh')


def get(path, params, token):
    url = 'https://%s/%s/%s?%s' % (HOST, VER, path, urllib.parse.urlencode(dict(params, access_token=token)))
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return True, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode()).get('error', {})
            return False, '%s %s' % (e.code, err.get('message', ''))
        except Exception:
            return False, str(e.code)


def main():
    ig_id = input('@%s のInstagramアカウントID（数字）を貼り付けて Enter: ' % ACCOUNT).strip()
    if not ig_id.isdigit():
        raise SystemExit('数字だけのIDを入れてください（トークンは次に聞きます）')
    token = getpass.getpass('アクセストークンを貼り付けて Enter（画面には出ません）: ').strip()
    ok, res = get(ig_id, {'fields': 'username'}, token)
    print('アカウント: %s' % ('@' + res.get('username', '?') if ok else 'NG（%s）' % res))
    if not ok or res.get('username') != ACCOUNT:
        raise SystemExit('@%s につながりませんでした。上の行を Claude に伝えてください（トークンは伝えない）。' % ACCOUNT)
    ok, lim = get(ig_id + '/content_publishing_limit', {}, token)
    print('投稿の権限: %s' % ('OK' if ok else 'NG（%s）' % lim))
    if not ok:
        raise SystemExit('投稿の権限がありません。上の行を Claude に伝えてください（トークンは伝えない）。')
    if input('GitHub の Secret に入れますか？ [y/N]: ').strip().lower() != 'y':
        raise SystemExit('入れずに終わりました')
    for name, value in (('GEW_IG_USER_ID', ig_id), ('GEW_IG_ACCESS_TOKEN', token)):
        subprocess.run([GH, 'secret', 'set', name, '--repo', REPO], input=value, text=True, check=True)
    print('入れました。Claude に「トークンを入れた」と伝えてください。')


if __name__ == '__main__':
    main()
