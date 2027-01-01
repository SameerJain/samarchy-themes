# Samarchy themes

![The Samarchy theme picker](docs/picker.png)

Themes made by people who use [Samarchy](https://github.com/SameerJain/samarchy). Open Samarchy and
click **Get themes** to see and install them.

## Share yours

1. In Samarchy, open **My themes**, pick one and click **Share**.
2. Your browser opens a filled-in form here. Look it over and submit it. You need a free GitHub account.
3. A check runs, then the owner of this repository looks at it. Once approved, it shows up in Samarchy.

To change a shared theme, share it again under the same name. To have one removed, or to report one, open an issue.

## What a shared theme can hold

A name, 22 color codes, and the name of a theme that comes with Samarchy, whose wallpapers it uses.
There are no pictures, scripts, links or other files, so there is nothing in a shared theme that could run.

- Everything in an issue is checked by `market.py`, which only copies values that match exactly.
- The check can reply to an issue but can't change the list. Publishing needs a comment by the owner.
- An approval holds a fingerprint of the whole theme. If the issue changes afterwards, it no longer counts.
- Samarchy checks every theme again and skips what doesn't fit, so it doesn't have to trust this repository.

## For the owner

To publish a theme, copy the `/approve` line from the newest `github-actions` comment into a reply. Ignore
`/approve` lines written by anyone else. To remove a theme, delete it from `themes.json`.
