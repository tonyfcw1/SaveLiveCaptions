"""Track exact, ordered occurrences in the rolling Live Captions window."""
from difflib import SequenceMatcher

from .config import STABLE_THRESHOLD


class CaptionBuffer:
    def __init__(self) -> None:
        self.previous: list[str] = []
        self.counts: list[int] = []

    def update(self, sentences):
        # Negative counts mark already written occurrences. Never compare
        # against the entire transcript or merge merely similar phrases.
        counts = [1] * len(sentences)
        matcher = SequenceMatcher(None, self.previous, sentences, autojunk=False)
        for old, new, length in matcher.get_matching_blocks():
            for offset in range(length):
                count = self.counts[old + offset]
                counts[new + offset] = count + 1 if count > 0 else -1
        # Preserve a complete phrase even if it disappeared before stability.
        pending = []
        if self.previous and self.counts[-1] > 0 and self.previous[-1][-1] in "，。！？；.!?;":
            if not any(m.size and m.a + m.size == len(self.previous)
                       for m in matcher.get_matching_blocks()):
                pending.append(self.previous[-1])
        self.previous = sentences
        self.counts = counts
        return pending + self.drain()

    def drain(self, final=False):
        ready = []
        for i, sentence in enumerate(self.previous):
            if self.counts[i] < 0:
                continue
            # Only the last phrase is still being dictated. Commit earlier
            # phrases in order before they scroll out of the window.
            if not final and i == len(self.previous) - 1:
                if self.counts[i] < STABLE_THRESHOLD or sentence[-1] not in "，。！？；.!?;":
                    break
            ready.append(sentence)
            self.counts[i] = -1
        return ready
