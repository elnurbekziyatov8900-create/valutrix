# elnur.py — Elnur Ziyatov

Personal CV site of a Python backend developer, styled as a live editor session:
file tabs, a line-number gutter, a status bar, `Ctrl K` command palette,
a `stack.toml` where clicking a package greps the projects that use it,
and a `git log` built from real commits of my public repositories.

Live: https://valutrix.vercel.app

## Stack
React 18 · TypeScript · Vite · plain CSS · deployed on Vercel.

## Run locally

```powershell
npm install
npm run dev
```

## Edit content
Everything the site says lives in `src/content.ts` — profile, about, stack,
projects and history. Components only render that data.

## Document CV (`/cv`)
A printable, non-technical résumé lives at `/cv`. Its "Download PDF" button
serves `public/Elnur-Ziyatov-CV.pdf`. After changing CV content, regenerate it
with the dev server running:

```powershell
npm run cv:pdf
```
