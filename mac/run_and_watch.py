# -*- coding: utf-8 -*-
"""
Mac から予約投稿の workflow を起動し、失敗していたら自分宛てにメールで知らせる。
launchd（com.gew.instagram-trigger.plist）が毎日 20:05 と 21:35 に呼ぶ。

  python3 run_and_watch.py              起動して結果を見る
  python3 run_and_watch.py --test-mail  メールが届くかだけ確かめる

・Mac が寝ていた間に GitHub 側だけで動いて失敗した分も、次に動いたときに知らせる
・メールの設定は ~/shopify-tools/.env の MAIL_USER / MAIL_APP_PASSWORD を読む（ここには書かない）
"""
import json, os, smtplib, subprocess, sys, time
from email.mime.text import MIMEText

REPO = 'yotty19911207/gkc-instagram'
GH = os.path.expanduser('~/.local/bin/gh')
ENV = os.path.expanduser('~/shopify-tools/.env')
STATE = os.path.expanduser('~/Library/Application Support/gkc-instagram/last_run.json')
README = 'https://github.com/%s#readme' % REPO


def log(msg):
    print('%s %s' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg), flush=True)


def gh(*args):
    r = subprocess.run([GH] + list(args), capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError('gh %s: %s' % (args[0], r.stderr.strip()[:300]))
    return r.stdout


def runs():
    return json.loads(gh('run', 'list', '--repo', REPO, '--workflow', 'post.yml', '--limit', '60',
                         '--json', 'databaseId,status,conclusion,createdAt,url'))


def new_failures(items, last_id):
    """前回までに見た実行より新しくて、失敗で終わったもの"""
    return [r for r in items if r['databaseId'] > last_id and r['status'] == 'completed'
            and r['conclusion'] not in ('success', 'skipped', 'cancelled')]


def mail(subject, body):
    env = {}
    with open(ENV, encoding='utf-8') as f:
        for line in f:
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.strip().split('=', 1)
                env[k.strip()] = v.strip().strip('"\'')
    m = MIMEText(body, 'plain', 'utf-8')
    m['Subject'], m['From'], m['To'] = subject, env['MAIL_USER'], env['MAIL_USER']
    with smtplib.SMTP_SSL(env.get('MAIL_SMTP_HOST', 'smtp.gmail.com'), int(env.get('MAIL_SMTP_PORT', '465')), timeout=60) as s:
        s.login(env['MAIL_USER'], env['MAIL_APP_PASSWORD'])
        s.send_message(m)


def main():
    if '--test-mail' in sys.argv:
        mail('【テスト】エデュワークのインスタ自動投稿', '失敗したときは、このアドレスに届きます。')
        log('テストメールを送りました')
        return
    for _ in range(30):                      # スリープ明けはネットを待つ（最大5分）
        if subprocess.run(['curl', '-s', '-o', '/dev/null', '--max-time', '5', 'https://api.github.com']).returncode == 0:
            break
        time.sleep(10)
    try:
        before = max([r['databaseId'] for r in runs()] or [0])
        last = before
        if os.path.exists(STATE):
            with open(STATE) as f:
                last = json.load(f)['last_id']
        gh('workflow', 'run', 'post.yml', '--repo', REPO)
        log('起動しました')
        items = []
        for _ in range(80):                  # 最大20分待つ
            time.sleep(15)
            items = runs()
            if any(r['databaseId'] > before for r in items) and all(r['status'] == 'completed' for r in items):
                break
        else:
            raise RuntimeError('20分待っても実行が終わりません')
        bad = new_failures(items, last)
    except Exception as e:
        log('起動できませんでした: %s' % e)
        mail('【要確認】エデュワークのインスタ自動投稿を起動できません', '%s\n\n直し方: %s' % (e, README))
        raise SystemExit(1)
    if bad:
        log('失敗 %d件' % len(bad))
        mail('【要確認】エデュワークのインスタ投稿が失敗しました',
             '自動ではやり直しません。先にアプリで、実際に出ていないかを確かめてください。\n\n%s\n\n直し方: %s'
             % ('\n'.join(r['url'] for r in bad), README))
    else:
        log('問題なし')
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, 'w') as f:              # メールを送れたあとに記録する
        json.dump({'last_id': max(r['databaseId'] for r in items)}, f)


if __name__ == '__main__':
    main()
