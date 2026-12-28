"""Checks shared Samarchy themes and adds approved ones to themes.json.

Everything in an issue is written by strangers. It is only ever read as data: a name, 22 color
codes and the name of a theme that comes with Samarchy. Nothing else gets into themes.json.
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
COLORS = (
    "background foreground accent cursor selection_background selection_foreground "
    + " ".join(f"color{i}" for i in range(16))
).split()
NAME = re.compile(r"[A-Za-z0-9À-ÖØ-öø-ÿ](?:[A-Za-z0-9À-ÖØ-öø-ÿ ._-]{0,38}[A-Za-z0-9À-ÖØ-öø-ÿ])?")
LOGIN = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
COLOR = re.compile(r"#[0-9a-f]{6}")
CODE = re.compile(r"### Theme code\s+```(?:json)?\n(.{2,4000}?)\n```", re.S)
APPROVE = re.compile(r"/approve ([0-9a-f]{64})")


class Refused(Exception):
    """The message is shown in public, so it never repeats what the stranger wrote."""


def once(pairs):
    if len(dict(pairs)) != len(pairs):
        raise Refused("The theme code has the same entry twice.")
    return dict(pairs)


def read_theme(body, login):
    """Returns the theme in an issue, built again from checked values only."""
    found = CODE.search((body or "").replace("\r\n", "\n"))
    if not found:
        raise Refused("There is no theme code. Use the **Share** button in Samarchy.")
    try:
        data = json.loads(found[1], object_pairs_hook=once)
    except (ValueError, RecursionError):
        raise Refused("The theme code is damaged. Share the theme again from Samarchy.") from None
    if not isinstance(data, dict) or set(data) != {"name", "wallpaper", "colors"}:
        raise Refused("The theme code has missing or extra parts.")
    name, wallpaper, colors = data["name"], data["wallpaper"], data["colors"]
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise Refused("The name can have up to 40 letters, numbers, spaces, dots and dashes.")
    if wallpaper not in (ROOT / "wallpapers.txt").read_text("utf-8").split("\n")[:-1]:
        raise Refused("The wallpaper has to be from a theme that comes with Samarchy.")
    if not isinstance(colors, dict) or set(colors) != set(COLORS):
        raise Refused("The theme needs exactly 22 colors.")
    if not all(isinstance(c, str) and COLOR.fullmatch(c) for c in colors.values()):
        raise Refused("Every color has to look like #1a2b3c.")
    if not LOGIN.fullmatch(login):
        raise Refused("This account can't share themes.")
    return {
        "name": name,
        "by": login,
        "wallpaper": wallpaper,
        "colors": {key: colors[key] for key in COLORS},
    }


def digest(theme):
    """Stands for this exact theme, so an edit after the review can't be approved by mistake."""
    return hashlib.sha256(json.dumps(theme, sort_keys=True).encode()).hexdigest()


def summary(theme):
    colors = " ".join(f"`{theme['colors'][key]}`" for key in COLORS)
    return (
        f"This theme passed the checks.\n\n- Name: `{theme['name']}`\n- By: `{theme['by']}`\n"
        f"- Wallpaper from: `{theme['wallpaper']}`\n- Colors: {colors}\n\n"
        "Only the owner of this repository can publish it, by replying with exactly this line:\n\n"
        f"```\n/approve {digest(theme)}\n```\n"
    )


def add(index, theme, number):
    """A person's theme with the same name is replaced. Other people's are left alone."""
    key = lambda t: (t["by"].lower(), t["name"].lower())
    themes = [t for t in index["themes"] if key(t) != key(theme)]
    return {"version": 1, "themes": [*themes, {**theme, "issue": number}]}


def approved(event, owner):
    """Returns the theme the owner approved, or None when the comment isn't an approval."""
    comment, issue = event["comment"], event["issue"]
    if comment["user"]["login"] != owner or comment["author_association"] != "OWNER":
        return None
    asked = APPROVE.fullmatch((comment["body"] or "").strip())
    if not asked or "pull_request" in issue:
        return None
    theme = read_theme(issue["body"], issue["user"]["login"])
    if digest(theme) != asked[1]:
        raise Refused("The theme changed after it was checked. Look at the newest check above.")
    return theme


def main(action):
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text("utf-8"))
    reply = Path(os.environ["REPLY"])
    try:
        if action == "check":
            issue = event["issue"]
            if "### Theme code" in (issue["body"] or ""):
                reply.write_text(summary(read_theme(issue["body"], issue["user"]["login"])), "utf-8")
            return
        theme = approved(event, os.environ["GITHUB_REPOSITORY_OWNER"])
        if theme:
            file = ROOT / "themes.json"
            index = add(json.loads(file.read_text("utf-8")), theme, int(event["issue"]["number"]))
            file.write_text(json.dumps(index, indent=1, ensure_ascii=False) + "\n", "utf-8", newline="\n")
            reply.write_text("Published. It shows up in Samarchy under **Get themes** in a few minutes.\n", "utf-8")
    except Refused as why:
        reply.write_text(f"This theme can't be published yet. {why}\n", "utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
