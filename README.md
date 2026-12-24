# LARP Cam

Upload a selfie, pick a larp, look like you have a life.

```sh
uv run --env-file .env uvicorn main:app --reload
uv run pytest
```

Open http://localhost:8000. Google sign-in needs `localhost` or an
https domain, so use the deployed site to test on a phone.

## Settings (`.env`)

| Variable | Default | |
|---|---|---|
| `OPENAI_API_KEY` | required | |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | required | From Google Cloud, see below |
| `SESSION_SECRET` | required | Signs the login cookie: `openssl rand -hex 32` |
| `BASE_URL` | required | `http://localhost:8000` locally, the public URL when deployed |
| `DATABASE_URL` | required | Pooled Neon URL for the `larpcam_app` role, with `sslmode=verify-full` |
| `LARP_MODE` | `debug` | `debug` shows a Paper/Live switch. **Set `live` when you launch**: hides it, every larp is real |
| `IMAGE_PROVIDER` | `openai` | A key in `PROVIDERS` |
| `IMAGE_MODEL` | `gpt-image-2.6-flare` | `gpt-image-2.6-sunburst` for more detail |
| `IMAGE_QUALITY` | `low` | `low` to `max` |
| `PER_USER_DAILY` | `10` | Larps per signed-in user per day |
| `TOTAL_DAILY` | `200` | Spend cap: larps per day across everyone |

**Paper** returns a dummy image for free and skips the daily limits. **Live** calls the image model and costs money.

## Google sign-in

Create an OAuth client (type: Web application) in Google Cloud with these redirect URIs:

- `http://localhost:8000/auth/callback`
- `https://larpcam-three.vercel.app/auth/callback`

Every route under `/api` returns 401 without a valid session, including any added later. The backend checks
the signature, issuer, audience, expiry and nonce of Google's token, then sets a signed 7-day cookie holding
the Google user ID, name and email.

## Users and activity

Stored in Neon, never photos or twists. Open these in Neon's table view:

- `user_stats`: one row per user, with sign-in method (`source`), sign-ins, larps made and favourite larp
- `generations`: who made which larp, when, the result, the model and how long it took
- `users` and `events`: the tables behind them. `source_id` is the ID from the sign-in method, here Google. `events` also has sign-ins and sign-outs

Users not seen for 90 days are deleted with all their events, at the next sign-in by anyone. If the database is
down the app keeps working, the event is lost, and `audit write failed` appears in the Vercel logs. To set up,
create the `larpcam_app` role, then run `schema.sql` as the owner. That role can write but can't read names or emails.

## Changing things

- **New larp:** add an entry to `LARPS` in `larps.py`. The UI picks it up. "Surprise me" mixes a random one with a line from `QUIRKS`.
- **New image model:** write an `async (photo_bytes, prompt) -> image_bytes` function in `imagegen.py`, add it to `PROVIDERS`, and set `IMAGE_PROVIDER`.

## Deploying

Deploy with `vercel deploy --prod --scope saqib-1406s-projects`. All settings live in the Vercel project.

Vercel can run several copies of the app, and each counts `PER_USER_DAILY` and `TOTAL_DAILY` on its own.
Treat them as a soft limit and set a monthly budget in OpenAI as the hard one. Vercel caps requests and
responses at 4.5 MB, so keep generated images below that.

## Analytics events

The GA4 ID is `GA_ID` in `static/app.js`. It only loads over https, so local testing isn't counted.

`login_clicked` → `login` / `login_failed` (and `logout`) → `photo_uploaded` → `larp_started` → `larp_generated` / `larp_failed` → `share_opened` / `larp_saved` / `larp_redo`

`share_opened` → `share_network_clicked` (which `network` people want) / `larp_shared`

`tab_opened` shows which tabs people explore. `larp_number` counts larps per visit, so you can see who comes back for another.

`history_opened` counts visits to My larps.

Photos and twist text are never sent to Google. My larps is stored in the visitor's browser (IndexedDB), not on the server.

## To do

- Real sharing to Instagram, TikTok, WhatsApp and X. The buttons are placeholders that say "coming soon".

## Privacy promises

The home page promises these, so check them before changing related code:

- The browser shrinks photos and drops EXIF/GPS before upload. The server repeats it.
- The server holds photos in memory only. Don't log photos, prompts or twists.
- Larps are saved in the visitor's browser only.
- OpenAI doesn't train on API data unless data sharing is on for your organization, so keep it off. It can hold inputs for up to 30 days for abuse checks. Approved Zero Data Retention removes most of that.
- If you switch image provider, update the privacy text in `static/index.html`.
