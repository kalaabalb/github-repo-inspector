# Deploying a public demo

The API is a stateless FastAPI app and the client is a static Flutter Web build, so they deploy
independently. These steps are a guide; adjust to your host.

## 1. API (any container or Python host)

Create a web service from this repository using the root `Dockerfile` (Render, Fly.io, Railway,
Cloud Run, ...) and set:

| Variable | Value |
| --- | --- |
| `GITHUB_TOKEN` | A GitHub token with **no scopes**. Without it GitHub allows only 60 API requests per hour per IP (about 30 inspections), which a public demo exhausts quickly. With it the limit is 5,000. |
| `CORS_ALLOWED_ORIGINS` | The exact origin of the web client, e.g. `https://your-demo.example`. No wildcard. |
| `GEMINI_API_KEY` | Optional. Leave unset to disable AI explanations. |

Put secrets in the host's secret manager, never in a committed file. Confirm
`https://<api-host>/health` returns OK.

A public, unauthenticated endpoint can be abused. Before promoting the demo, consider per-IP
rate limiting at the host or a reverse proxy, and keep an eye on usage of your GitHub token.

## 2. Web client (any static host)

`API_BASE_URL` is a public compile-time value, not a secret. Build with local assets (no CDN):

```bash
cd client
flutter build web --release --no-web-resources-cdn --dart-define=API_BASE_URL=https://<api-host>
```

Upload `client/build/web` to a static host (Vercel, Netlify, Cloudflare Pages, GitHub Pages). If it
is served from a sub-path, add `--base-href /<path>/`.

## 3. After it is live

- Put the URL in the repository's **About > Website** field and in the README.
- Run it against a few well-known repositories and check the results.
- Keep the offline "Try a sample report" button: it works even if the API is down.
