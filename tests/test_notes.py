"""How a note on a film is read: what it asks for more and less of."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pipeline"))
import feelings  # noqa: E402

# (note, liked the film?, expected reading)
NOTES = [
    ("loved how lonely it felt", True, "lonely+"),
    ("hated the violence, but the city at night was gorgeous", True, "violence- night+ beauty+"),
    ("too quirky for me", False, "whimsy-"),
    ("it was so slow and boring", False, "slow-"),
    ("I liked the loneliness but not the jokes", True, "lonely+ silly-"),
    ("way too gory", False, "violence-"),
    ("didn't find it funny", False, "deadpan+"),
    ("the ending wrecked me", True, "ache+"),
    ("nobody in it knows what they're doing with their life", True, "adrift+"),
    ("he's such a creep and you still root for him", True, ""),
    ("pretentious", False, ""),
    ("couldn't stop laughing", True, "silly+"),
    ("not enough jokes", False, "silly+"),
    ("the violence", False, "violence-"),
    ("it's not just sad, it's tender", True, "ache+ tender+"),
    ("wish it had more mystery", False, "puzzle+"),
    ("the dialogue was awful", False, "talk-"),
    ("too slow but gorgeous", False, "slow- beauty+"),
    ("loved it because it isn't romantic", True, "romance-"),
    ("I don't like horror", False, "scare-"),
    ("the friendship, the music, the road trip", True, "friends+ music+ road+"),
    ("less family drama please", False, "family-"),
    ("felt so real it hurt", True, "raw+"),
    ("hated the main guy, loved the soundtrack", False, "music+"),
    ("creepy in a way that stuck with me", True, "scare+"),
    ("no plot, just vibes and I'm here for it", True, "cool+"),
    ("never felt scary", False, "scare+"),
    ("sad but also hilarious", True, "ache+ silly+"),
    ("not sad at all", True, "ache-"),
    ("everyone is miserable and nothing happens", False, "bleak-"),
    ("reminded me of being a teenager", True, "young+"),
]


class Notes(unittest.TestCase):
    def test_readings(self):
        for note, liked, want in NOTES:
            with self.subTest(note=note):
                got = {k + ("+" if s > 0 else "-") for k, s in feelings.from_note(note, liked).items()}
                self.assertEqual(got, set(want.split()))


if __name__ == "__main__":
    unittest.main()
