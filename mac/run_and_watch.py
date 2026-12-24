# -*- coding: utf-8 -*-
"""
Mac から予約投稿の workflow（GEW と GKC）を順に起動し、失敗していたら自分宛てにメールで知らせる。
launchd（com.gew.instagram-trigger.plist）が毎日 20:05 と 21:35 に呼ぶ。

  python3 run_and_watch.py              起動して結果を見る
  python3 run_and_watch.py --test-mail  メールが届くかだけ確かめる

・Mac が寝ていた間に GitHub 側だけで動いて失敗した分も、次に動いたときに知らせる
・トークンは60日で切れるので、14日前から7日ごとに知らせる（登録し直した日から自動で数え直す）
・メールの設定は ~/shopify-tools/.env の MAIL_USER / MAIL_APP_PASSWORD を読む（ここには書かない）
"""
import datetime as dt
import json, os, smtplib, subprocess, sys, time
from email.mime.text import MIMEText

REPO = 'yotty19911207/gkc-instagram'
GH = os.path.expanduser('~/.local/bin/gh')
ENV = os.path.expanduser('~/shopify-tools/.env')
STATE = os.path.expanduser('~/Library/Application Support/gkc-instagram/last_run.json')
EXPIRY = os.path.expanduser('~/Library/Application Support/gkc-instagram/expiry_mail.json')
TOKEN_DAYS, WARN_DAYS = 60, 14              # トークンの寿命と、何日前から知らせるか（7日ごと）
WORKFLOWS = ('post.yml', 'post-gkc.yml')     # @gunma_edu_work、@gkc_ht の順
TOKENS = {'GEW_IG_ACCESS_TOKEN': 'エデュワーク', 'IG_ACCESS_TOKEN': '家庭教師センター'}
README = 'https://github.com/%s#readme' % REPO


def log(msg):
    print('%s %s' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg), flush=True)


def gh(*args):
    r = subprocess.run([GH] + list(args), capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError('gh %s: %s' % (args[0], r.stderr.strip()[:300]))
    return r.stdout


def runs(workflow):
    return json.loads(gh('run', 'list', '--repo', REPO, '--workflow', workflow, '--limit', '60',
                         '--json', 'databaseId,status,conclusion,createdAt,url,workflowName'))


def new_failures(items, last_id):
    """前回までに見た実行より新しくて、失敗で終わったもの"""
    return [r for r in items if r['databaseId'] > last_id and r['status'] == 'completed'
            and r['conclusion'] not in ('success', 'skipped', 'cancelled')]


def seen_until(items):
    """ここまでは見終わった、という番号。動いている途中のものがあれば、その手前まで"""
    busy = [r['databaseId'] for r in items if r['status'] != 'completed']
    return min(busy) - 1 if busy else max(r['databaseId'] for r in items)


def token_deadline(secrets, name):
    """Secret を入れた日＋60日。入れ直せば自動で延びる"""
    for s in secrets:
        if s['name'] == name:
            return dt.date.fromisoformat(s['updatedAt'][:10]) + dt.timedelta(days=TOKEN_DAYS)
    return None


def should_warn(today, deadline, last_sent):
    if deadline is None or (deadline - today).days > WARN_DAYS:
        return False
    return last_sent is None or (today - last_sent).days >= 7


def warn_expiry(today):
    secrets = json.loads(gh('secret', 'list', '--repo', REPO, '--json', 'name,updatedAt'))
    sent = {}
    if os.path.exists(EXPIRY):
        with open(EXPIRY) as f:
            sent = json.load(f)
    for name, label in TOKENS.items():
        deadline = token_deadline(secrets, name)
        last = dt.date.fromisoformat(sent[name]) if name in sent else None
        if not should_warn(today, deadline, last):
            continue
        mail('【要対応】%sのインスタのトークンが %d/%d ごろ切れます' % (label, deadline.month, deadline.day),
             'トークンを作り直して登録してください（5分ほど）。切れると自動投稿が止まります。\n\n手順（つなぎ方の「作り直すとき」）: %s' % README)
        sent[name] = today.isoformat()
        with open(EXPIRY, 'w') as f:
            json.dump(sent, f)
        log('トークンの期限を知らせました: %s' % label)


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


def run_workflow(workflow):
    """起動して、終わるまで待つ。直近の実行の一覧を返す"""
    before = max([r['databaseId'] for r in runs(workflow)] or [0])
    gh('workflow', 'run', workflow, '--repo', REPO, *(['-f', 'mode=post'] if workflow == 'post-gkc.yml' else []))
    for _ in range(80):                       # 最大20分待つ
        time.sleep(15)
        items = runs(workflow)
        if any(r['databaseId'] > before for r in items) and all(r['status'] == 'completed' for r in items):
            return items
    raise RuntimeError('20分待っても実行が終わりません')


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
        warn_expiry(dt.date.today())
    except Exception as e:                   # 期限の確認でつまずいても、投稿は進める
        log('トークンの期限を確かめられませんでした: %s' % e)
    last = None
    if os.path.exists(STATE):
        with open(STATE) as f:
            last = json.load(f)['last_id']
    items, errors = [], []
    for wf in WORKFLOWS:                      # 記録の書き込みがぶつからないよう、1つずつ終わるのを待つ
        try:
            items += run_workflow(wf)
            log('%s を起動しました' % wf)
        except Exception as e:                # 片方でつまずいても、もう片方は動かす
            errors.append('%s: %s' % (wf, e))
    if not errors:
        items = [r for wf in WORKFLOWS for r in runs(wf)]   # 待っている間に増えた分も見る
    if errors:
        log('起動できませんでした: %s' % ' / '.join(errors))
        mail('【要確認】インスタの自動投稿を起動できません', '%s\n\n直し方: %s' % ('\n'.join(errors), README))
    if items:
        seen = seen_until(items)
        bad = new_failures(items, seen if last is None else last)
        if bad:
            log('失敗 %d件' % len(bad))
            mail('【要確認】インスタの自動投稿が失敗しました',
                 '自動ではやり直しません。先にアプリで、実際に出ていないかを確かめてください。\n\n%s\n\n直し方: %s'
                 % ('\n'.join('%s %s' % (r['workflowName'], r['url']) for r in bad), README))
        elif not errors:
            log('問題なし')
        if not errors:                        # 見られなかった分があるときは、次にもう一度見る
            os.makedirs(os.path.dirname(STATE), exist_ok=True)
            with open(STATE, 'w') as f:       # メールを送れたあとに記録する
                json.dump({'last_id': seen}, f)
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
