"""The rules that decide what may enter the list without a person looking at it, and how channel posts are read."""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build

TODAY = dt.date(2026, 12, 20)
RULES = {"min_stars": 20, "min_age_days": 30}


def accepted(name, text, **other):
    repo = {"name": name, "description": text, "stargazerCount": 100, "isFork": False, "isArchived": False, "primaryLanguage": {"name": "Java"},
            "licenseInfo": {"spdxId": "GPL-3.0"}, "createdAt": "2026-01-01T00:00:00Z", **other}
    return build.is_new_client(repo, RULES, {"ayugramdesktop"}, TODAY)


class Discovery(unittest.TestCase):
    def test_clients_are_accepted(self):
        for name, text in [
            ("quill", "Fast, open-source Telegram desktop client for macOS, Windows and Linux, written in Rust"),
            ("tgt", "TUI client for Telegram written in Rust"),
            ("elitegram", "Open-source Telegram client focused on privacy controls"),
            ("primegram", "PrimeGram - клиент Telegram с модификациями"),
            ("xdesk", "A fork of Telegram Desktop with a compact chat list"),
        ]:
            self.assertTrue(accepted(name, text), name)

    def test_libraries_bots_and_abuse_tools_are_refused(self):
        for name, text in [
            ("Telethon", "Pure Python 3 MTProto API Telegram client library, for bots too!"),
            ("LiveProto", "An async , pure PHP MTProto Telegram client"),
            ("Telegram-Premium", "Telegram client that gives free premium"),
            ("tg-mailer", "Telegram client for mass messages"),
            ("session-stealer", "Steals Telegram client sessions"),
            ("blumtod", "Telegram client, auto claim"),
            ("telegram-mcp", "MCP server for a Telegram client"),
            ("unlim", "Cloud storage in your Telegram client"),
            ("recipes", "Cooking for students"),
        ]:
            self.assertFalse(accepted(name, text), name)

    def test_suspicious_repositories_are_refused(self):
        text = "A native Telegram client"
        self.assertTrue(accepted("new", text))
        for other in ({"primaryLanguage": None}, {"licenseInfo": None}, {"isFork": True}, {"isArchived": True}, {"stargazerCount": 3},
                      {"createdAt": "2026-12-10T00:00:00Z"}, {"name": "AyuGramDesktop"}):
            self.assertFalse(accepted(**{"name": "new", "text": text, **other}), other)


POST = """tgme_widget_message_wrap"><div data-post="chan/12"><div class="tgme_widget_message_document_title accent_color" dir="auto">fruit.plugin</div>
<div class="tgme_widget_message_text js-message_text" dir="auto"><b>[RU]:</b><br/><b>Название:</b> Fruit<br/><b>Автор:</b> <a href="x">@me</a><br/>
<b>Описание:</b> Режь фрукты&#33;<br/><b>Минимальная версия:</b> 13.1.1<br/><b>[EN]:</b><br/><b>Title:</b> Fruit<br/><b>Author:</b> @me<br/>
<b>Description:</b> Slice fruit<br/>and win<br/><b>Categories:</b> Fun, Chats<br/><b>Min.version:</b> 13.1.1<br/><br/><a>#Fun</a></div>
<span class="tgme_reaction"><i class="emoji"><b>x</b></i>31</span><span class="tgme_reaction"><i class="emoji"><b>y</b></i>14.9K</span>
<time datetime="2026-12-19T10:00:00+00:00">"""


class Posts(unittest.TestCase):
    def test_a_post_is_read(self):
        post = list(build.parse_posts(POST, "chan"))[0]
        self.assertEqual((post["name"], post["author"], post["en"], post["ru"], post["min"], post["date"], post["likes"]),
                         ("Fruit", "@me", "Slice fruit and win", "Режь фрукты!", "13.1.1", "2026-12-19", 31))
        self.assertEqual(build.plugin_types("", post["types"]), ["chats", "fun"])


if __name__ == "__main__":
    unittest.main()
