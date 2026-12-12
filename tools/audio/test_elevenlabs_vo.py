"""Check the recording script locally without contacting ElevenLabs."""

import unittest

from elevenlabs_vo import build_prompt


class PromptTests(unittest.TestCase):
    def setUp(self):
        self.voice = {
            "style_tag": "[soft]",
            "model_id": "voice_model",
            "effort_prompts": {"HURT": ["[startled] Oh!", "[strained] Ugh!"]},
        }
        self.line = {
            "id": "EXAMPLE-REPLY-01",
            "event": "REPLY",
            "en": "Right behind you.",
            "ru": "Я за тобой.",
            "direction": "[low] [reassuring]",
            "wordless": False,
        }

    def prompt(self, attempt=1):
        return build_prompt(self.line, self.voice, attempt, "default", "fallback")

    def test_existing_scripts_keep_voice_style_and_retry_policy(self):
        self.line["direction"] = "note for the actor"
        self.assertEqual(self.prompt(), ("[soft] Right behind you.", "voice_model"))
        self.assertEqual(self.prompt(2), ("Right behind you.", "voice_model"))
        self.assertEqual(self.prompt(3), ("Right behind you.", "fallback"))

    def test_opt_in_replaces_style_but_keeps_retry_policy(self):
        self.voice["use_script_directions"] = True
        self.assertEqual(self.prompt(), ("[low] [reassuring] Right behind you.", "voice_model"))
        self.assertEqual(self.prompt(2), ("Right behind you.", "voice_model"))
        self.assertEqual(self.prompt(3), ("Right behind you.", "fallback"))

    def test_effort_uses_vocalization_without_reading_a_caption(self):
        self.line.update(event="HURT", en="", ru="", direction="[short gasp] Ah!", wordless=True)
        self.assertEqual(self.prompt(), ("[startled] Oh!", "voice_model"))
        self.voice["use_script_directions"] = True
        self.assertEqual(self.prompt(), ("[short gasp] Ah!", "voice_model"))
        self.assertEqual(self.prompt(2), ("[strained] Ugh!", "voice_model"))

    def test_invalid_instructions_fail_before_generation(self):
        self.voice["use_script_directions"] = True
        for wordless, direction in (
            (False, ""),
            (False, "[quiet] production note"),
            (False, "[[broken]]"),
            (False, "[ ]"),
            (True, "[short grunt] "),
            (True, "Ah!"),
            (True, "[strained] Ah! [another take]"),
        ):
            with self.subTest(direction=direction, wordless=wordless):
                self.line.update(direction=direction, wordless=wordless)
                with self.assertRaisesRegex(ValueError, self.line["id"]):
                    self.prompt()


if __name__ == "__main__":
    unittest.main()
