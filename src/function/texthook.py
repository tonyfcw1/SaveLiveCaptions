"""Read the Windows subtitle window without modifying previously saved text."""
import asyncio
import re

from .dedup import CaptionBuffer
from .livecaptions import get_live_captions_window
from .save import save_txt


def split_into_sentences(text):
    text = " ".join(text.split())
    # Keep punctuation inside URLs, addresses, decimals and version numbers.
    tokens = re.compile(
        r"https?://[^\s，。！？；]+|[\w.+-]+@[\w.-]+\.\w+|"
        r"[\w-]+(?:\.[\w-]+)+|(?P<end>[，。！；？.;!?]+)"
    )
    sentences = []
    start = 0
    for match in tokens.finditer(text):
        if match.lastgroup == "end":
            sentences.append(text[start:match.end()].strip())
            start = match.end()
    if text[start:].strip():
        sentences.append(text[start:].strip())
    return sentences


def get_captions_scrollviewer():
    return get_live_captions_window().Control(
        searchDepth=5,
        AutomationId="CaptionsScrollViewer",
        ClassName="ScrollViewer",
    )


async def hook(filename, exit_event, on_status, skip_existing=False):
    buffer = CaptionBuffer()
    viewer = None
    written = 0
    previous = None

    async def append(sentences):
        nonlocal written
        for sentence in sentences:
            await save_txt(filename, sentence)
            written += 1

    while not exit_event.is_set():
        try:
            if viewer is None:
                viewer = get_captions_scrollviewer()
            text = viewer.Name.strip()
        except Exception:
            viewer = None
            on_status("reconnecting", written)
            await asyncio.sleep(0.5)
            continue

        if skip_existing:
            # Snapshot visible history once, including captions from the pause.
            buffer.update(split_into_sentences(text))
            buffer.drain(final=True)
            previous = text
            skip_existing = False
        elif text:
            previous = text
            await append(buffer.update(split_into_sentences(text)))
        elif previous:
            await append(buffer.drain(final=True))
            buffer = CaptionBuffer()
            previous = None
        on_status("recording", written)
        await asyncio.sleep(0.25)

    await append(buffer.drain(final=True))
    return written
