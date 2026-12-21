import socket
import tempfile
import unittest
from pathlib import Path

from push3_tools.push_address import AddressMemory, PushNotFound, ipv4_of


class LookupThatFails:
    """A name lookup that fails `fails` times, then finds 192.168.2.226. It records the families asked for."""

    def __init__(self, fails: int) -> None:
        self.fails, self.families = fails, []

    def __call__(self, name, port, family, kind):
        self.families.append(family)
        if self.fails:
            self.fails -= 1
            raise socket.gaierror(11001, "getaddrinfo failed")
        return [(socket.AF_INET, kind, 6, "", ("192.168.2.226", 0))]


class PushAddressTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.memory = AddressMemory(Path(self.dir.name) / "push-address.json")

    def tearDown(self):
        self.dir.cleanup()

    def test_asks_for_ipv4_only(self):
        lookup = LookupThatFails(0)
        self.assertEqual(ipv4_of("push.local", lookup=lookup, sleep=lambda s: None, memory=self.memory), "192.168.2.226")
        self.assertEqual(lookup.families, [socket.AF_INET])

    def test_asks_again_while_the_name_does_not_resolve(self):
        pauses = []
        lookup = LookupThatFails(2)
        self.assertEqual(ipv4_of("push.local", lookup=lookup, sleep=pauses.append, memory=self.memory), "192.168.2.226")
        self.assertEqual(len(pauses), 2)

    def test_gives_up_with_a_message_after_its_tries(self):
        lookup = LookupThatFails(99)
        with self.assertRaises(PushNotFound) as caught:
            ipv4_of("push.local", lookup=lookup, sleep=lambda s: None, tries=3, memory=self.memory)
        self.assertEqual(len(lookup.families), 3)
        self.assertIn("push.local", str(caught.exception))

    def test_an_address_stays_as_it_is(self):
        self.assertEqual(ipv4_of("192.168.2.226", memory=self.memory), "192.168.2.226")
        self.assertIsNone(self.memory.get("192.168.2.226"), "an address is not remembered as a name")

    def test_uses_the_last_address_found_when_the_name_stays_unresolved(self):
        ipv4_of("push.local", lookup=LookupThatFails(0), sleep=lambda s: None, memory=self.memory)
        found = ipv4_of("push.local", lookup=LookupThatFails(99), sleep=lambda s: None, tries=2, memory=self.memory)
        self.assertEqual(found, "192.168.2.226")

    def test_a_broken_memory_file_is_ignored(self):
        self.memory.path.write_text("not json", encoding="utf-8")
        self.assertIsNone(self.memory.get("push.local"))
        self.assertEqual(ipv4_of("push.local", lookup=LookupThatFails(0), sleep=lambda s: None, memory=self.memory),
                         "192.168.2.226")
        self.assertEqual(self.memory.get("push.local"), "192.168.2.226", "written fresh")


if __name__ == "__main__":
    unittest.main()
