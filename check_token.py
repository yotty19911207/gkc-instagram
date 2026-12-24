# -*- coding: utf-8 -*-
"""
アクセストークンで投稿できるかを確かめ、そのまま GitHub の Secret に入れる（投稿はしない）。
トークンは画面に表示されない入力欄で聞く。ファイルにも画面にも残さない。

  python3 check_token.py        @gunma_edu_work（ぐんまエデュワーク）用
  python3 check_token.py gkc    @gkc_ht（群馬県家庭教師センター）用
"""
import getpass, json, os, shutil, subprocess, sys, urllib.error, urllib.parse, urllib.request

GKC = sys.argv[1:] == ['gkc']
if sys.argv[1:] and not GKC:
    raise SystemExit('使い方: python3 check_token.py または python3 check_token.py gkc')
ACCOUNT, PREFIX = ('gkc_ht', '') if GKC else ('gunma_edu_work', 'GEW_')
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


def diagnose(token):
    """つながらない原因を絞る（読み取りだけ。トークンは表示しない）。"""
    print('--- 診断 ---')
    ok, me = get('me', {'fields': 'id,name'}, token)
    print('トークンの持ち主: %s' % ('%s（%s）' % (me.get('name'), me.get('id')) if ok else 'NG（%s）' % me))
    ok, d = get('debug_token', {'input_token': token}, token)
    if ok:
        d = d.get('data', {})
        print('アプリ: %s / 種類: %s / 有効: %s / 期限: %s' % (
            d.get('application'), d.get('type'), d.get('is_valid'), d.get('expires_at') or 'なし'))
        print('権限: %s' % (', '.join(d.get('scopes', [])) or 'なし'))
        for g in d.get('granular_scopes', []):
            print('  %s の対象: %s' % (g.get('scope'), ', '.join(map(str, g.get('target_ids', []))) or '指定なし'))
    else:
        print('トークンの詳細: NG（%s）' % d)
    if me and isinstance(me, dict):
        ok, a = get('%s/assigned_instagram_accounts' % me.get('id'), {'fields': 'id,username'}, token)
        print('割り当て済みのInstagram: %s' % (
            (', '.join('@%s（%s）' % (x.get('username'), x.get('id')) for x in a.get('data', [])) or 'なし') if ok
            else '確認できず（%s）' % a))
    print('------------')


def main():
    ig_id = input('@%s のInstagramアカウントID（数字）を貼り付けて Enter: ' % ACCOUNT).strip()
    if not ig_id.isdigit():
        raise SystemExit('数字だけのIDを入れてください（トークンは次に聞きます）')
    token = getpass.getpass('アクセストークンを貼り付けて Enter（画面には出ません）: ').strip()
    ok, res = get(ig_id, {'fields': 'username'}, token)
    print('アカウント: %s' % ('@' + res.get('username', '?') if ok else 'NG（%s）' % res))
    if not ok or res.get('username') != ACCOUNT:
        diagnose(token)
        raise SystemExit('@%s につながりませんでした。「アカウント」から下の表示を Claude に伝えてください（トークンは伝えない）。' % ACCOUNT)
    ok, lim = get(ig_id + '/content_publishing_limit', {}, token)
    print('投稿の権限: %s' % ('OK' if ok else 'NG（%s）' % lim))
    if not ok:
        raise SystemExit('投稿の権限がありません。上の行を Claude に伝えてください（トークンは伝えない）。')
    if input('GitHub の Secret に入れますか？ [y/N]: ').strip().lower() != 'y':
        raise SystemExit('入れずに終わりました')
    for name, value in ((PREFIX + 'IG_USER_ID', ig_id), (PREFIX + 'IG_ACCESS_TOKEN', token)):
        subprocess.run([GH, 'secret', 'set', name, '--repo', REPO], input=value, text=True, check=True)
    print('入れました。Claude に「トークンを入れた」と伝えてください。')


if __name__ == '__main__':
    main()
