# lounge-update-watch

Checks a Naver Game Lounge board every 5 minutes and sends a push notification
through [ntfy](https://ntfy.sh) when a post is added or edited.

- `watch.py` fetches the board, compares each post with `state.json`, and
  notifies on anything new or changed. Standard library only.
- `.github/workflows/watch.yml` runs it on a schedule and commits `state.json`
  back when it changes.
- The ntfy topic comes from the `NTFY_TOPIC` repository secret.

To send a test notification, run the workflow by hand with `test` checked.
