# LARP Cam

Upload a selfie, pick a larp, look like you have a life. Try it at [larpcam.saqibali.com](https://larpcam.saqibali.com).

![Dropping a selfie into LARP Cam and making three larps from it](docs/demo.gif)

One selfie in, three larps out:

| The selfie | Someone else took this | Got into YC | Guest speaker |
|---|---|---|---|
| ![The original selfie](docs/selfie.jpg) | ![The same person, shot by a friend](docs/friend-shot.jpg) | ![Leaning on the Y Combinator sign](docs/yc-sign.jpg) | ![Speaking at a meetup](docs/speaker.jpg) |

## Running it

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
| `TOTAL_DAILY` | `200` | Spend cap: larps per day across everyone |

**Paper** returns a dummy image for free and skips the limits. **Live** calls the image model and costs money.

## Google sign-in

Create an OAuth client (type: Web application) in Google Cloud with these redirect URIs:

- `http://localhost:8000/auth/callback`
- `https://larpcam.saqibali.com/auth/callback`

Every route under `/api` returns 401 without a valid session, including any added later. The backend checks
the signature, issuer, audience, expiry and nonce of Google's token, then sets a signed 7-day cookie holding
only our own user ID.

## Users and activity

Stored in Neon, never photos or twists. Open these in Neon's table view:

- `generations`: who made which larp, when, the result, the model and how long it took
- `users`: who has signed in. `source` is the sign-in method and `source_id` is their ID there
- `events`: every sign-in, sign-out, first visit of the day and larp

Users not seen for 90 days are deleted with all their events, at the next sign-in by anyone. If the database is
down nobody can sign in or make a live larp, visits and sign-outs are lost, and `event lost` appears in the Vercel logs. To set up,
create the `larpcam_app` role, then run `schema.sql` as the owner. That role can add but not change history, and can't read names or emails.

## Larp allowance

Everyone gets 10 larps on their first day and 3 more for each later day they show up (UTC days). Unused larps carry
over. Larps that fail on our side are free, ones the AI refuses are not. The rules are in
`larpcam/domain/allowance.py`.
If the database is down, live larps are blocked, because spending can't be checked. To run the Postgres tests too:

```sh
TEST_DATABASE_URL=postgresql://larpcam_app@localhost/disposable uv run pytest
```

## Layout

Follows [architecture-patterns](https://github.com/SaqibAMA/agents/blob/main/guidelines/architecture-patterns.md).

- `larpcam/domain/`: the rules, with no web or database code (allowance, larps and prompts, photo checks)
- `larpcam/service_layer/`: one function per use case in `services.py`, and what they need from outside in `ports.py`
- `larpcam/adapters/`: Postgres and image providers
- `larpcam/entrypoints/`: routes, Google sign-in, security headers and error messages
- `tests/`: `unit` (services with fakes, most tests), `integration` (Postgres), `e2e` (HTTP)
- `main.py`: where Vercel finds the app

## Changing things

- **New larp:** add an entry to `LARPS` in `larpcam/domain/larps.py` and a `static/icons/<id>.svg`. The UI picks it up. Every larp gets the iPhone look (`SNAPSHOT`) unless it sets its own `look`. "Surprise me" mixes a random one with a line from `QUIRKS`.
- **New image provider:** add a class with `live`, `model` and `edit(photo, prompt)` to `larpcam/adapters/images.py`, add it to `PROVIDERS`, and set `IMAGE_PROVIDER`.

## Deploying

Deploy with `vercel deploy --prod --scope saqib-1406s-projects`. All settings live in the Vercel project.

`TOTAL_DAILY` is counted in the database, so it holds however many copies of the app Vercel runs. Also set a
monthly budget in OpenAI. Vercel caps requests and responses at 4.5 MB, so keep generated images below that.

## Analytics events

The GA4 ID is `GA_ID` in `static/app.js`. It only loads over https, so local testing isn't counted.

`login_clicked` → `login` / `login_failed` (and `logout`) → `photo_uploaded` → `larp_started` → `larp_generated` / `larp_failed` → `share_opened` / `larp_saved` / `larp_redo`

`share_opened` → `share_network_clicked` (which `network` people want) / `larp_shared` (they left for X or picked an app, not proof they posted)

`tab_opened` shows which tabs people explore. Tabs go from small fib to big lie: Brag, Delulu, Outrageous. `larp_number` counts larps per visit, so you can see who comes back for another.

`history_opened` counts visits to My larps.

Photos and twist text are never sent to Google. My larps is stored in the visitor's browser (IndexedDB), not on the server.

## To do

- Real sharing to Instagram, TikTok and WhatsApp. The buttons are placeholders that say "coming soon".

## Privacy promises

The home page promises these, so check them before changing related code:

- The browser shrinks photos and drops EXIF/GPS before upload. The server repeats it.
- The server holds photos in memory only. Don't log photos, prompts or twists.
- Larps are saved in the visitor's browser only.
- OpenAI doesn't train on API data unless data sharing is on for your organization, so keep it off. It can hold inputs for up to 30 days for abuse checks. Approved Zero Data Retention removes most of that.
- If you switch image provider, update the privacy text in `static/index.html`.
