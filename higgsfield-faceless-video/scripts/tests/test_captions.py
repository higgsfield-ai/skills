#!/usr/bin/env python3
"""Check authored caption alignment without downloading a model."""
import importlib.util
from pathlib import Path

path = Path(__file__).resolve().parents[1] / "audio_to_captions.py"
spec = importlib.util.spec_from_file_location("captions", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
groups = [{"n": 1, "speech_start": 0, "speech_end": 2,
           "words": [{"word": "hello", "start": 0.1, "end": 0.5},
                     {"word": "world", "start": 0.6, "end": 1.0}]}]
aligned, score = module.align_blocks_to_script(groups, [["hello", "world"]], minimum_similarity=0.75)
assert score == 1.0 and [word["word"] for word in aligned] == ["hello", "world"]
try:
    module.align_blocks_to_script(groups, [], minimum_similarity=0.75)
except ValueError:
    pass
else:
    raise AssertionError("mismatched blocks were accepted")
print("captions: authored alignment and block count passed")


def check_window(words, tokens, start, end):
    assert [word["word"] for word in words] == tokens
    assert words[0]["start"] == start
    assert words[-1]["end"] == end
    for word in words:
        assert start <= word["start"] <= word["end"] <= end, word
    for previous, following in zip(words, words[1:]):
        assert previous["end"] <= following["start"], (previous, following)


# A short replacement must fit the original word's window, even when the
# authored text has more tokens than Whisper's transcription.
tokens = ["one", "two", "three"]
check_window(module._timed_script_span(tokens, start=1.0, end=1.05), tokens, 1.0, 1.05)
check_window(module._timed_script_span(tokens, start=1.0, end=2.0), tokens, 1.0, 2.0)

# Missing openers and interior words must not overlap the next recognized word.
recognized = [{"word": "hello", "start": 1.0, "end": 1.4},
              {"word": "world", "start": 1.45, "end": 2.0}]
for script, floor in [(["one", "two", "three", "hello", "world"], 0.95),
                      (["hello", "one", "two", "three", "world"], 1.0)]:
    aligned, _ = module.align_words_to_script(recognized, script, span_floor=floor)
    check_window(aligned, script, floor, 2.0)

# A dropped ending must stay inside the block's speech window after clamping.
script = ["hello", "world", "one", "two", "three"]
aligned, _ = module.align_blocks_to_script(
    [{"n": 1, "speech_start": 1.0, "speech_end": 2.05, "words": recognized}],
    [script], minimum_similarity=0.55,
)
check_window(aligned, script, 1.0, 2.05)

# A replacement span uses the same bounded interpolation path.
replacement_words = [*recognized, {"word": "something", "start": 2.0, "end": 2.05}]
aligned, _ = module.align_words_to_script(replacement_words, script, minimum_similarity=0.5)
check_window(aligned, script, 1.0, 2.05)

# No positive gap: fail instead of inventing time over the following word.
try:
    module.align_words_to_script(
        [{"word": "hello", "start": 0.0, "end": 1.0},
         {"word": "world", "start": 1.0, "end": 2.0}],
        ["hello", "missing", "world"],
    )
except ValueError:
    pass
else:
    raise AssertionError("missing word was inserted without an available timing window")

print("captions: short replacement, opener, interior and block-ending windows passed")
