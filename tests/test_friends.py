import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Obj
from unittest.mock import patch

from PIL import Image

import main
import friend_avatars as avatars


def comment(author="guest", heart="owner", url="https://example.org"):
    reaction = Obj(content="heart", user=Obj(login=heart))
    return Obj(user=Obj(login=author, id=42),
               body=f"名字：Test\n链接：{url}\n描述：hello",
               get_reactions=lambda: [reaction])


def collect(*comments):
    issue = Obj(number=44, get_comments=lambda: comments)
    repo = Obj(owner=Obj(login="owner"), get_issue=lambda n: issue,
               get_issues=lambda **kwargs: [issue])
    return main.collect_friend_links(repo)[1]


def photo(color):
    buf = io.BytesIO()
    Image.new("RGB", (180, 150), color).save(buf, "PNG")
    return io.BytesIO(buf.getvalue())


class FriendTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.now = 1700000000
        self.entries = collect(comment())
        ctx = patch.object(avatars, "urlopen", return_value=photo("red"))
        self.fetch = ctx.start()
        self.addCleanup(ctx.stop)

    def publish(self):
        with patch.object(avatars.time, "time", return_value=self.now):
            avatars.publish_friends(self.entries, self.root)
        index = json.loads((self.root / "index.json").read_text())
        self.assertEqual(index["version"], 1)
        return index["friends"]

    def test_only_owner_heart_approves_including_manual_entries(self):
        self.assertEqual(collect(comment(heart="guest"), comment("owner", "other")), [])
        self.assertEqual(len(self.entries), 1)
        self.assertEqual(self.entries[0][1], 42)
        self.assertEqual(collect(comment("owner", url="https://mrasong.com/"))[0][1], 1849527)
        self.assertIsNone(collect(comment("owner"))[0][1])

    def test_invalid_link_does_not_break_directory(self):
        for url in ("https://", "https://[", "javascript:void(0)"):
            self.assertEqual(collect(comment(url=url)), [])

    def test_incomplete_approval_read_cannot_clear_directory(self):
        before = self.publish()
        with self.assertRaises(OSError):
            main.collect_friend_links(Obj(owner=Obj(login="owner"), get_issue=disabled))
        self.assertEqual(self.publish(), before)

    def test_refresh_and_cache_across_clean_checkouts(self):
        rows = self.publish()
        self.fetch.assert_called_once_with("https://avatars.githubusercontent.com/u/42?v=4&s=144", timeout=10)
        filename = rows[0]["avatar"]
        with Image.open(self.root / filename) as img:
            self.assertEqual((img.format, img.size), ("WEBP", (144, 144)))
        self.now += 30 * 86400 - 1
        self.assertEqual(self.publish(), rows)
        self.assertEqual(self.fetch.call_count, 1)
        self.now += 1
        self.fetch.return_value = photo("red")
        self.assertEqual(self.publish(), rows)
        self.assertEqual(self.fetch.call_count, 2)
        self.fetch.return_value = photo("blue")
        self.now += 30 * 86400
        self.assertNotEqual(self.publish(), rows)
        self.assertFalse((self.root / filename).exists())

    def test_outage_retry_and_account_change(self):
        self.fetch.side_effect = OSError()
        self.assertIsNone(self.publish()[0]["avatar"])
        self.fetch.side_effect = None
        before = self.publish()
        self.assertIsNotNone(before[0]["avatar"])
        self.now += 30 * 86400
        self.fetch.return_value = io.BytesIO(b"invalid")
        self.assertEqual(self.publish(), before)
        self.fetch.return_value = photo("blue")
        self.assertNotEqual(self.publish(), before)
        self.entries = [(self.entries[0][0], 100)]
        self.fetch.side_effect = OSError()
        self.assertIsNone(self.publish()[0]["avatar"])

    def test_revocation_and_shared_avatar(self):
        self.entries *= 2
        self.assertEqual(len(self.publish()), 2)
        self.fetch.assert_called_once()
        self.entries = collect(comment(heart="other"))
        self.assertEqual(self.publish(), [])
        self.assertEqual(list(self.root.glob("*.webp")), [])
        self.assertEqual(json.loads((self.root / "checks.json").read_text()), {})


def disabled(number):
    raise OSError("GitHub unavailable")
