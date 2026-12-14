# BreakRank website

The website for [BreakRank](../README.md), live at
https://break-rank.vercel.app. It is a Next.js app with two pages:

- `/` shows the breaking changes of one release of a package, in ranked order.
- `/analyse` takes a pasted `requirements.txt` and shows the changes between
  each pinned version and the newest release BreakRank holds.

The site holds no data of its own. It reads everything from the BreakRank
API, whose address is set in `NEXT_PUBLIC_API_URL`.

## Run it locally

You need Node.js.

```bash
npm install
cp .env.example .env.local   # points the site at the live API
npm run dev
```

Open http://localhost:3000.

`npm run build` makes a production build and `npm run lint` runs ESLint.

For the API, the pipeline and the rest of the project, see the
[root README](../README.md).
