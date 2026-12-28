import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import market

GOOD = {
    "name": "Rosé Night 2.0",
    "wallpaper": "nord",
    "colors": {key: "#1a2b3c" for key in market.COLORS},
}


def issue(theme, login="octocat"):
    code = theme if isinstance(theme, str) else json.dumps(theme)
    return {"number": 7, "user": {"login": login}, "body": f"### Theme code\n\n```json\n{code}\n```\n\n### Agreement\n\n- [x] ok"}


def comment(theme, body, login="Owner", role="OWNER"):
    return {"issue": issue(theme), "comment": {"user": {"login": login}, "author_association": role, "body": body}}


class Themes(unittest.TestCase):
    def read(self, theme):
        i = issue(theme)
        return market.read_theme(i["body"], i["user"]["login"])

    def test_good_theme(self):
        theme = self.read(GOOD)
        self.assertEqual(theme["name"], "Rosé Night 2.0")
        self.assertEqual(theme["by"], "octocat")
        self.assertEqual(self.read(json.dumps(GOOD, indent=2).replace("\n", "\r\n")), theme)

    def test_refuses_everything_else(self):
        color = lambda value: {**GOOD, "colors": {**GOOD["colors"], "accent": value}}
        names = ["", " ", " a", "a ", ".", "..", "../x", "a/b", "a\\b", "a:b", 'a"b', "a'b", "a\nb", "a\n", "a`b", "@all",
                 "<img>", "[a](b)", "$(x)", "${{ x }}", "{{x}}", "a;b", "a|b", "a&b", "a%b", "a\u202eb", "a\u200bb", "a\0b",
                 "x" * 41, 5, None, ["a"], {"a": 1}]
        colors = ["", "red", "#12345", "#1234567", "#1A2B3C", "#1a2b3c\n", "#1a2b3g", '#1a2b3c"\nx = "1', "#１２３４５６", 5, None, ["#1a2b3c"]]
        walls = ["", "nope", "../nord", "nord/..", "nord\n", "NORD", "nord\ngruvbox", "C:\\x", "\\\\host\\x", 5, None, ["nord"], {"a": 1}]
        bad = [{**GOOD, "name": n} for n in names] + [color(c) for c in colors] + [{**GOOD, "wallpaper": w} for w in walls]
        bad += [{**GOOD, "by": "someone"}, {**GOOD, "neovim.lua": "os.execute('x')"}, {**GOOD, "vscode": {"extension": "x"}},
                {"name": "a"}, [], "5", "null", "{", "[" * 3000, '{"a":1,"a":2}', "NaN", "1" * 3999,
                {**GOOD, "colors": {}}, {**GOOD, "colors": {**GOOD["colors"], "x": "#1a2b3c"}}, {**GOOD, "colors": []}]
        for theme in bad:
            with self.subTest(theme=str(theme)[:80]), self.assertRaises(market.Refused) as refused:
                self.read(theme)
            self.assertNotIn("execute", str(refused.exception))
        for body in [None, "", "hello", "### Theme code\n\n" + json.dumps(GOOD), "### Theme code\n\n```json\n" + " " * 5000 + "{}\n```"]:
            with self.assertRaises(market.Refused):
                market.read_theme(body, "octocat")
        for login in ["", "a b", "a`b", "x" * 40, "-a", "a[bot]"]:
            with self.assertRaises(market.Refused):
                market.read_theme(issue(GOOD)["body"], login)

    def test_only_the_owner_can_approve_what_they_saw(self):
        code = market.digest(self.read(GOOD))
        self.assertTrue(market.approved(comment(GOOD, f"/approve {code}\n"), "Owner"))
        for event in [
            comment(GOOD, f"/approve {code}", login="octocat", role="NONE"),
            comment(GOOD, f"/approve {code}", login="Owner", role="CONTRIBUTOR"),
            comment(GOOD, f"/approve {code}", login="Own", role="OWNER"),
            comment(GOOD, "looks good"),
            comment(GOOD, f"don't /approve {code}"),
            comment(GOOD, f"> /approve {code}"),
            comment(GOOD, "/approve"),
        ]:
            self.assertIsNone(market.approved(event, "Owner"))
        # Any edit after the review, even one color, needs a new approval.
        edited = {**GOOD, "colors": {**GOOD["colors"], "accent": "#1a2b3d"}}
        for changed in [edited, {**GOOD, "name": "Other"}, {**GOOD, "wallpaper": "gruvbox"}]:
            with self.assertRaises(market.Refused):
                market.approved(comment(changed, f"/approve {code}"), "Owner")

    def test_one_person_cannot_replace_another(self):
        mine, theirs = self.read(GOOD), {**self.read(GOOD), "by": "other"}
        index = market.add(market.add({"themes": []}, mine, 1), theirs, 2)
        self.assertEqual([t["by"] for t in index["themes"]], ["octocat", "other"])
        index = market.add(index, {**mine, "by": "OctoCat", "name": "rosé night 2.0"}, 3)
        self.assertEqual([(t["by"], t["issue"]) for t in index["themes"]], [("other", 2), ("OctoCat", 3)])

    def test_published_list_is_valid(self):
        for theme in json.loads((market.ROOT / "themes.json").read_text("utf-8"))["themes"]:
            number = theme.pop("issue")
            self.assertTrue(type(number) is int and number > 0)
            code = {key: theme[key] for key in ("name", "wallpaper", "colors")}
            self.assertEqual(market.read_theme(issue(code)["body"], theme["by"]), theme)

    def test_whole_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for file in ("market.py", "wallpapers.txt"):
                (tmp / file).write_bytes((market.ROOT / file).read_bytes())
            (tmp / "themes.json").write_text('{"version": 1, "themes": []}')

            def run(action, event):
                (tmp / "event.json").write_text(json.dumps(event), "utf-8")
                (tmp / "reply.md").unlink(missing_ok=True)
                env = {**os.environ, "GITHUB_EVENT_PATH": str(tmp / "event.json"), "REPLY": str(tmp / "reply.md"), "GITHUB_REPOSITORY_OWNER": "Owner"}
                subprocess.run([sys.executable, str(tmp / "market.py"), action], env=env, check=True)
                reply = tmp / "reply.md"
                return reply.read_text("utf-8") if reply.exists() else None

            self.assertIsNone(run("check", {"issue": {**issue(GOOD), "body": "a question"}}))
            checked = run("check", {"issue": issue(GOOD)})
            line = next(l for l in checked.splitlines() if l.startswith("/approve"))
            self.assertIn("can't be published", run("check", {"issue": issue("{")}))
            self.assertIsNone(run("publish", comment(GOOD, line, "octocat", "NONE")))
            self.assertIn('"themes": []', (tmp / "themes.json").read_text())
            self.assertIn("Published", run("publish", comment(GOOD, line)))
            [theme] = json.loads((tmp / "themes.json").read_text("utf-8"))["themes"]
            self.assertEqual((theme["name"], theme["by"], theme["issue"]), ("Rosé Night 2.0", "octocat", 7))


if __name__ == "__main__":
    unittest.main()
