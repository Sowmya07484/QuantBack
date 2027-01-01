# QuantBack frontend

The Next.js dashboard calls the FastAPI backend through the `/api/*` rewrite
in `next.config.ts`.

## Local setup

Use Node 22.13 or later in the 22.x release line. From this directory, run

```bash
npm ci
cp .env.local.example .env.local
npm run dev
```

Set `NEXT_PUBLIC_USE_SAMPLE_DATA=false` in `.env.local` to use the backend.
Set `NEXT_PUBLIC_API_BASE_URL` to its origin, for example
`http://127.0.0.1:8000`. Open `http://localhost:3000`.

## Production

Run `npm run build` to build and `npm start` to serve the production build.
For Vercel, select `frontend` as the project root and configure the two
environment variables before building. The default sample mode is enabled
unless explicitly set to `false`.
