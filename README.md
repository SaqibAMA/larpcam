# LARP Cam

Upload a selfie, pick a larp, look like you have a life.

```sh
uv run --env-file .env uvicorn main:app --reload
uv run pytest
```

Open http://localhost:8000. To use it from a phone on the same Wi-Fi, add `--host 0.0.0.0`
and open `http://<your Mac's IP>:8000`.

## Settings (`.env`)

| Variable | Default | |
|---|---|---|
| `OPENAI_API_KEY` | required | |
| `LARP_MODE` | `debug` | `debug` shows a Paper/Live switch. **Set `live` when you launch**: hides it, every larp is real |
| `GA_MEASUREMENT_ID` | off | GA4 ID, `G-XXXXXXX` |
| `IMAGE_PROVIDER` | `openai` | A key in `PROVIDERS` |
| `IMAGE_MODEL` | `gpt-image-2.6-flare` | `gpt-image-2.6-sunburst` for more detail |
| `IMAGE_QUALITY` | `low` | `low` to `max` |
| `PER_IP_DAILY` | `10` | Larps per visitor per day |
| `TOTAL_DAILY` | `200` | Spend cap: larps per day across everyone |

**Paper** returns a dummy image for free and skips the daily limits. **Live** calls the image model and costs money.

## Changing things

- **New larp:** add an entry to `LARPS` in `larps.py`. The UI picks it up. "Surprise me" mixes a random one with a line from `QUIRKS`.
- **New image model:** write an `async (photo_bytes, prompt) -> image_bytes` function in `imagegen.py`, add it to `PROVIDERS`, and set `IMAGE_PROVIDER`.

## Deploying

Deploy with `vercel deploy --prod --scope saqib-1406s-projects`. `OPENAI_API_KEY` and `LARP_MODE=live` are set in the Vercel project.

Vercel can run several copies of the app, and each counts `PER_IP_DAILY` and `TOTAL_DAILY` on its own.
Treat them as a soft limit and set a monthly budget in OpenAI as the hard one. Vercel caps requests and
responses at 4.5 MB, so keep generated images below that.

## Analytics events

`photo_uploaded` → `larp_started` → `larp_generated` / `larp_failed` → `share_opened` / `larp_saved` / `larp_redo`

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
