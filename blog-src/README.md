# Blog source

Posts live in `posts/` as Markdown files with a header block. `build.py` turns them into the `blog/` folder, plus `sitemap.xml` and `robots.txt` at the site root.

## Write a post (PowerShell)

```powershell
.\blog-src\new-post.ps1 -Title "Why MQTT retained messages bite" -Theme iiot -Type problem -Tags "MQTT, EMQX"
```

This makes a draft. Edit the file, then preview everything, drafts included:

```powershell
.\blog-src\preview.ps1
```

When it is ready, delete the `status: draft` line, then commit and push. The GitHub Action rebuilds `blog/` and publishes it.

## Header fields

| Field | Needed | Notes |
|---|---|---|
| title | yes | |
| theme | yes | `iiot`, `ai`, `robotics`, `arch` (see `THEMES` in build.py) |
| section | no | A sub-section inside the theme page, for themes that have them (see `SECTIONS` in build.py). IIoT: `protocols`, `devices`, `edge`, `data`. Software Architecture: `timeseries`, `pipelines`, `saas`, `cloud`. Agentic AI: `tools`, `safety`, `evals`, `architecture`, `factory`. Robotics / Embedded: `firmware`, `control`, `ros2`, `hardware`. |
| type | yes | `problem`, `decision`, `teardown`, `lab`, `opinion` |
| date | yes | `2026-12-14`, or `2026-12` for a month. A future date keeps the post hidden until that day. |
| summary | yes | One or two sentences. Used on cards, in search results and for Google and LinkedIn. |
| tags | no | Comma separated. Each tag gets its own page. |
| updated | no | Date of a later revision. |
| status | no | `draft` or `placeholder` keeps the post off the live blog. |

## Scheduling

Write several posts ahead with future dates and no `status` line, and push them together. The Action runs every night at 00:05 India time and publishes the ones whose day has come. You can also run it by hand from the repo's Actions tab.

Post sources in `blog-src/posts/` are visible on GitHub before they publish, because the repo is public.

## Add a sub-section

Add a line under the theme in `SECTIONS` in `build.py`, then put `section: <key>` in each post that belongs there. A theme with sections lists all its posts on one page, grouped under headings. A section with no posts stays hidden, and posts with no section go under "More" at the end.

## Add a category

Add one line to `THEMES` in `build.py`. A drawing in `MOTIFS` with the same key is optional; without one, the architecture drawing is used.

## Build by hand

```powershell
python -m pip install markdown pillow
python blog-src\build.py
```
