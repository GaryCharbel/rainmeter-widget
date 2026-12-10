"""Tests for the clock's inline styling patterns. Run: python tools/test_clock.py

The patterns live in Clock.ini. Rainmeter trims leading/trailing spaces from every option value,
so the test reads them the same way. v1.3.0 shipped " \\S+$" for AM/PM: trimmed to "\\S+$", it
matched the whole 24-hour time and shrank the clock. These cases keep that from coming back.
"""
import pathlib, re, unittest

CLOCK = pathlib.Path(__file__).resolve().parent.parent / "Skins" / "MascotClock" / "Clock.ini"


def time_meter_patterns():
    """{InlineSetting key: (setting, pattern)} for the [Time] meter, values trimmed like Rainmeter."""
    section, opts = None, {}
    for line in CLOCK.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
            continue
        if section != "Time" or "=" not in line or line.startswith(";"):
            continue
        k, v = line.split("=", 1)
        opts[k.strip()] = v.strip()
    pairs = {}
    for k, v in opts.items():
        m = re.fullmatch(r"InlineSetting(\d*)", k)
        if m:
            pairs[m.group(1)] = (v, opts.get(f"InlinePattern{m.group(1)}", ""))
    return pairs


PATTERNS = time_meter_patterns()


def styled(text, kind):
    """Substrings a setting of this kind ("Size | 48", "Color | #Eye#"...) would style."""
    out = []
    for setting, pattern in PATTERNS.values():
        if setting.replace(" ", "").startswith(kind.replace(" ", "")):
            m = re.search(pattern, text)
            out.append(m.group(0) if m else None)
    return out


class ClockPatterns(unittest.TestCase):
    def test_patterns_found(self):
        self.assertGreaterEqual(len(PATTERNS), 4)
        for setting, pattern in PATTERNS.values():
            self.assertTrue(pattern, f"{setting} has no pattern")
            self.assertFalse(pattern.startswith(" "), "Rainmeter would trim this leading space")

    def test_24_hour_only_seconds_are_styled(self):
        for t in ("22:38:24", "09:05:00", "00:00:59"):
            for setting, pattern in PATTERNS.values():
                m = re.search(pattern, t)
                if m:
                    self.assertEqual(m.group(0), t[-3:], f"{setting} styled {m.group(0)!r} in {t!r}")

    def test_12_hour_without_am_pm_text_keeps_red_seconds(self):
        # many European locales have no AM/PM designator: "%p" is empty, leaving a trailing space
        t = "9:41:07 "
        self.assertIn(":07", styled(t, "Color | #Eye#"))
        self.assertEqual([m for m in styled(t, "Size | 40") if m], [])

    def test_12_hour_seconds_red_and_suffix_small(self):
        for t, suffix in (("9:41:07 PM", "PM"), ("10:31:28 nachm.", "nachm."), ("8:00:00 AM", "AM"),
                          ("9:41:07 p. m.", "p. m.")):
            self.assertIn(":" + t.split(":")[2][:2], styled(t, "Color | #Eye#"))
            self.assertIn(suffix, styled(t, "Size | 40"))
            for setting, pattern in PATTERNS.values():
                m = re.search(pattern, t)
                if m:
                    self.assertLessEqual(len(m.group(0)), len(suffix) + 1, f"{setting} styled too much of {t!r}")


if __name__ == "__main__":
    unittest.main(verbosity=1)
