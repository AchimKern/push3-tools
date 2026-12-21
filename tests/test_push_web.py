"""Tests of push_web with a fake Push: python -m unittest discover tools/push-web"""

import json
import re
import tempfile
import unittest
import urllib.parse
from pathlib import Path

from push3_tools.push_web import COOKIE, PushWeb, PushWebError, TokenStore

PNG = b"\x89PNG\r\n\x1a\nrest"


class FakePush:
    """Answers like the Push 3 web service on 13.0b32."""

    def __init__(self, code="389914", tries=3):
        self.code, self.tries, self.calls = code, tries, []
        self.files = {"User Library/Sample Pusher/old.js": b"old"}   # path -> content

    def __call__(self, method, url, body, headers):
        self.calls.append((method, url.rsplit("/api/v1", 1)[1], body, headers))
        path = url.rsplit("/api/v1", 1)[1]
        if path == "/challenge":
            return 200, {}, b""
        if path == "/challenge-response":
            if json.loads(body)["secret"] == self.code:
                return 200, {}, b'{"token":"abc"}'
            self.tries -= 1
            return 401, {"X-Retries-Left": str(self.tries)}, b""
        if headers.get(COOKIE) != "abc":
            return 401, {}, b'{"error":"Unset credentials"}'
        if path == "/screenshot":
            return 200, {}, PNG
        if path.startswith("/files/"):
            return self._files(method, urllib.parse.unquote(path[len("/files/"):]), body, headers)
        return 404, {}, b""

    def _files(self, method, target, body, headers):
        if method == "GET":
            return (200, {}, self.files[target]) if target in self.files else (404, {}, b"")
        if method == "DELETE":
            gone = [k for k in self.files if k == target or k.startswith(target + "/")]
            for k in gone:
                del self.files[k]
            # as the Push (13.0b32) answers a missing path: 400, not 404
            return (200, {}, b"") if gone else (400, {}, b'{"error":"Couldn\'t delete file or directory. Path does not exist."}')
        if method == "POST":   # multipart: never overwrites, "a/b" names create folders
            assert headers["Content-Type"].startswith("multipart/form-data; boundary=")
            for name, data in re.findall(rb'filename="([^"]+)"\r\n[^\r]*\r\n\r\n(.*?)\r\n--', body, re.S):
                key = f"{target}/{name.decode()}"
                if key in self.files:
                    return 400, {}, b'{"error":"already exists"}'
                self.files[key] = data
            return 200, {}, b'{"files":[]}'
        return 404, {}, b""


class PushWebTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.store = TokenStore(Path(self.dir.name) / "token")
        self.push = FakePush()
        self.web = PushWeb(store=self.store, send=self.push)

    def tearDown(self):
        self.dir.cleanup()

    def test_pair_then_screenshot(self):
        self.web.request_code()
        self.web.pair(" 389914 ")
        self.assertEqual(self.store.read(), "abc")
        self.assertEqual(self.web.screenshot(), PNG)

    def test_wrong_code_says_how_many_tries_are_left_and_keeps_no_key(self):
        with self.assertRaisesRegex(PushWebError, "2 tries left"):
            self.web.pair("111111")
        self.assertIsNone(self.store.read())

    def test_screenshot_before_pairing_says_to_pair(self):
        with self.assertRaisesRegex(PushWebError, "not paired"):
            self.web.screenshot()
        self.assertEqual(self.push.calls, [])

    def paired(self):
        self.store.write("abc")
        return self.web

    def test_replace_makes_the_folder_hold_exactly_the_given_files(self):
        a, b = Path(self.dir.name) / "SamplePusher.amxd", Path(self.dir.name) / "sample-pusher.js"
        a.write_bytes(b"amxd\r\nbytes")
        b.write_bytes(b"js")
        self.paired().replace("User Library/Sample Pusher", [a, b])
        self.assertEqual(self.push.files, {
            "User Library/Sample Pusher/SamplePusher.amxd": b"amxd\r\nbytes",
            "User Library/Sample Pusher/sample-pusher.js": b"js",
        })
        self.paired().replace("User Library/Sample Pusher", [b])   # again: the Push never overwrites
        self.assertEqual(list(self.push.files), ["User Library/Sample Pusher/sample-pusher.js"])
        self.assertIn("/files/User%20Library/Sample%20Pusher", [c[1] for c in self.push.calls])

    def test_replace_makes_a_folder_the_push_does_not_have_yet(self):
        f = Path(self.dir.name) / "MidiProbe.amxd"
        f.write_bytes(b"amxd")
        self.paired().replace("User Library/Midi Probe", [f])
        self.assertEqual(self.push.files["User Library/Midi Probe/MidiProbe.amxd"], b"amxd")

    def test_replace_touches_only_folders_inside_the_user_library(self):
        f = Path(self.dir.name) / "x.js"
        f.write_bytes(b"x")
        for folder in ("User Library", "User Library/", "Sets/My Set", "Remote Scripts/X", "",
                       "User Library/..", "User Library/../Sets", "User Library/./x", "User Library//x",
                       "User Library/a\\..\\.."):
            with self.assertRaises(PushWebError, msg=folder):
                self.paired().replace(folder, [f])
        self.assertEqual(self.push.calls, [])

    def test_remove_deletes_a_folder_and_says_when_it_was_not_there(self):
        self.assertTrue(self.paired().remove("User Library/Sample Pusher"))
        self.assertEqual(self.push.files, {})
        self.assertFalse(self.paired().remove("User Library/Sample Pusher"))

    def test_remove_touches_only_folders_inside_the_user_library(self):
        for folder in ("User Library", "Sets/My Set", "", "User Library/..", "User Library/../Sets"):
            with self.assertRaises(PushWebError, msg=folder):
                self.paired().remove(folder)
        self.assertEqual(self.push.calls, [])

    def test_replace_refuses_two_files_with_the_same_name(self):
        one, two = Path(self.dir.name) / "a", Path(self.dir.name) / "b"
        (one).mkdir()
        (two).mkdir()
        (one / "x.js").write_bytes(b"1")
        (two / "x.js").write_bytes(b"2")
        with self.assertRaises(PushWebError):
            self.paired().replace("User Library/Sample Pusher", [one / "x.js", two / "x.js"])
        self.assertIn("User Library/Sample Pusher/old.js", self.push.files)

    def test_a_failed_upload_says_the_folder_is_gone_and_to_run_again(self):
        f = Path(self.dir.name) / "x.js"
        f.write_bytes(b"x")
        self.push.files["User Library/Sample Pusher/x.js"] = b"stuck"   # the Push refuses the upload
        self.push.files["User Library/Other/x.js"] = b""
        web = self.paired()
        real = self.push._files
        def failing(method, target, body, headers):
            return (500, {}, b"disk full") if method == "POST" else real(method, target, body, headers)
        self.push._files = failing
        with self.assertRaisesRegex(PushWebError, "run replace again"):
            web.replace("User Library/Sample Pusher", [f])

    def test_no_route_climbs_out_of_its_folder(self):
        with self.assertRaises(PushWebError):
            self.paired().read("User Library/../Sets/x.als")
        self.assertEqual(self.push.calls, [])

    def test_read_gives_a_file_and_names_a_missing_one(self):
        self.assertEqual(self.paired().read("User Library/Sample Pusher/old.js"), b"old")
        with self.assertRaisesRegex(PushWebError, "cannot read"):
            self.paired().read("User Library/none.txt")

    def test_an_old_key_asks_to_pair_again(self):
        self.store.write("old")
        with self.assertRaisesRegex(PushWebError, "pair' again"):
            self.web.screenshot()


if __name__ == "__main__":
    unittest.main()
