# gkc-instagram：@gunma_edu_work の予約投稿

先生向けサイト「ぐんまエデュワーク」のインスタ（@gunma_edu_work）に、承認済みの投稿を決めた日時に自動で出す仕組み。
2026-11 までは @gkc_ht 用だった（リポジトリ名はそのまま）。**今は @gunma_edu_work 以外には出さない。**

## 止め方

| したいこと | やり方 |
|---|---|
| 1件だけ止める | `schedule.json` のその予定を `"approved": false` にしてプッシュ |
| 全部止める | GitHub の Actions → post → 右上「…」→ Disable workflow（コマンドは下） |
| 完全にやめる | 全部止めたうえで、システムユーザー gew_poster のトークンを取り消す |

```bash
gh workflow disable post.yml --repo yotty19911207/gkc-instagram
```

止めている間も Mac の起動が残っていると「起動できません」のメールが届く。長く止めるときは Mac 側も止める：

```bash
launchctl bootout gui/$(id -u)/com.gew.instagram-trigger
```

## 再開のしかた

1. アプリの「設定」→「アカウントステータス」で、警告やロックがないことを確かめる
2. `schedule.json` の日付を先の日時に直す（24時間以上過ぎた予定は出ず、「出し忘れ」として通知される）
3. verify を動かして、つながっているかを確かめる（投稿はしない）
4. workflow と Mac の起動を戻す

```bash
gh workflow run verify.yml --repo yotty19911207/gkc-instagram
```

```bash
gh workflow enable post.yml --repo yotty19911207/gkc-instagram
```

```bash
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.gew.instagram-trigger.plist
```

## 失敗のメールが届いたら

1. **先にアプリで、本当に出ていないかを見る**（出たあとの通信で失敗した場合、やり直すと二重になる）
2. メールのリンクから Actions のログを見る
3. 直し方
   - `status: failed`：出ていなければ、`posted.json` のその記録に `"retry": true` を足し、`schedule.json` の日時を入れ直す
   - `status: missed`（予定から24時間たっても出ていない）：`schedule.json` の日時を入れ直すだけでよい
   - `status: publishing` のまま：途中で止まった。出ていなければ `failed` に書き換えて `"retry": true` を足す
   - 「投稿先が @… ではなく」：Secret が別のアカウントのもの。`check_token.py` で入れ直す
   - `does not exist` / `missing permissions`：アカウントのロックか、トークンの割り当てが外れた。**やり直さず、まずアプリで状態を見る**

## しくみ

```
posts/<投稿ID>/video.mp4 + caption.txt        リール（MP4、H.264/HEVC、+faststart、19MBまで。公開URL（jsDelivr）を Meta に渡す）
posts/<投稿ID>/01.jpg, 02.jpg, … + caption.txt  カルーセル（JPEG、1080×1350、20枚まで）
schedule.json    いつ、どこに、どれを出すか（account・approved が条件を満たすものだけ）
posted.json      投稿した記録（Actions が書き込む）
post.py          投稿スクリプト（標準ライブラリだけ）
check_token.py   トークンを確かめて Secret に入れる
mac/             Mac から毎日 20:05 と 21:35 に起動し、失敗をメールする
tests/           python3 -m unittest discover tests
```

予定の書き方（`thumb_ms` はリールの表紙にする位置、ミリ秒。省略すると先頭）：

```json
{"account": "gunma_edu_work", "date": "2027-01-05", "time": "20:00", "post": "EW5_hoshino-short3", "approved": true, "thumb_ms": 1000}
```

安全のための決まり
- `account` が `gunma_edu_work` で `approved` が `true` の予定しか出ない
- 出す直前に API でアカウント名を確かめ、違えば何もしない
- 1回の実行で1件だけ。日本時間 9〜23時だけ。予定から24時間を過ぎたら出さない
- API を呼ぶ前に「投稿中」と記録する（二重投稿を防ぐ）。失敗しても自動ではやり直さない
- 最初は週1本。急に増やさない（@gkc_ht は 2026-11-13 にロックされた）

**このリポジトリは公開。** 承認された投稿だけを入れる。未承認の下書き、生徒・ご家庭・先生の個人や案件が分かる情報、トークンは入れない。下書きは手元の `先生募集/予約待ち/` に置く。

## ふだんの使い方

1. 手元の `予約待ち/` に動画か画像とキャプションを用意し、内容を確認する
2. 承認したら `posts/` に移し、`schedule.json` に足す
3. `python3 post.py --check` で確かめてからプッシュする

出る日時の確認（投稿はしない）：

```bash
python3 post.py --dry-run --now 2027-01-05T20:05
```

## 起動のしくみ

GitHub の定時実行は遅れや抜けが多いので、Mac の launchd からも起動する（`mac/run_and_watch.py`）。
- Mac が寝ていたら、起きたときに動く。電源が切れていれば GitHub の定時実行に任せる
- 失敗のメールは Mac が送る。GitHub からのメールが届くかは確認できていない（2026-12-24）
- Mac が動いていない間の失敗は、次に Mac が動いたときに届く
- ログ：`~/Library/Logs/gew-instagram-trigger.log`

入れ方：

```bash
cp mac/run_and_watch.py ~/Library/Application\ Support/gkc-instagram/ && cp mac/com.gew.instagram-trigger.plist ~/Library/LaunchAgents/
```

## つなぎ方（最初の1回と、トークンを作り直すとき）

- ビジネスポートフォリオ：ぐんまエデュワーク（@gkc_ht の「群馬県家庭教師センター」とは別）
- アプリ：gew_poster（ユースケース「Instagramでメッセージとコンテンツを管理」）／システムユーザー：gew_poster（従業員）
- 権限：`instagram_basic`、`instagram_content_publish` の2つだけ
- Secret：`GEW_IG_USER_ID`、`GEW_IG_ACCESS_TOKEN`

### 作り直すとき（60日ごと）

トークンの期限は60日しか選べない（2026-12-24 時点）。14日前から7日ごとに、Mac からメールが届く。

1. business.facebook.com/settings で「ぐんまエデュワーク」を開き、「ユーザー」→「システムユーザー」→ gew_poster
2. 「トークンを生成」→ アプリ gew_poster → 期限60日 → 上の2つの権限だけを選ぶ
3. `python3 check_token.py` を動かし、アカウントIDとトークンを入れる（画面には出ず、そのまま Secret に入る）。IDは「Instagramアカウント」で @gunma_edu_work を選んだときのURLの `selected_asset_id`
4. `gh workflow run verify.yml` で、GitHub からもつながるかと、新しい期限を確かめる

### 最初の1回だけ

1. 「アカウント」→「Instagramアカウント」→「追加」で @gunma_edu_work をつなぐ
2. gew_poster の「アセットを割り当てる」で、**アプリ gew_poster と @gunma_edu_work の両方**を割り当てる。忘れると `does not exist` になる（トークンは割り当てた後に作る）

トークンはチャットやファイルに貼らない。

## @gkc_ht（ご家庭向け）

- `post-gkc.yml` が、日本時間 20〜23時に `schedule.json` の `account` が `gkc_ht` の投稿を出す。Mac からも 20:05 と 21:35 に起動する
- 確認だけ：`gh workflow run post-gkc.yml -f mode=verify`
- 止める：`gh workflow disable post-gkc.yml`（Mac からは「起動できません」のメールが届く）。1件だけ止めるなら `approved` を false にする
- 再開：`gh workflow enable post-gkc.yml`。24時間を過ぎた予定は出ないので、日時を入れ直す
- Secret は `IG_USER_ID`、`IG_ACCESS_TOKEN`（ポートフォリオ「群馬県家庭教師センター」のシステムユーザー gkc_poster）。**今のトークンの期限は 2027-03-02 19:58**（2027-01-01 に作り直し）。同じ名前のポートフォリオが2つあるので、システムユーザーに gkc_poster がいる方を開く
- 作り直すとき：「作り直すとき」と同じ手順で、ポートフォリオ「群馬県家庭教師センター」の gkc_poster を使い、`python3 check_token.py gkc` で入れる
