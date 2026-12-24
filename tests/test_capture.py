import asyncio
from pathlib import Path
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import main
from function import save, texthook
from function.dedup import CaptionBuffer


class CaptureTests(unittest.TestCase):
    def test_meaning_and_order(self):
        phrases = ["预算为一百万元。", "预算为两百万元。", "可以上线。", "不可以上线。", "好。", "好。"]
        buffer = CaptionBuffer()
        result = []
        for _ in range(4):
            result.extend(buffer.update(phrases))
        self.assertEqual(result, phrases)
        self.assertEqual(buffer.drain(final=True), [])

    def test_scrolling_and_tail(self):
        buffer = CaptionBuffer()
        result = []
        for frame in [["甲。"], ["乙。", "丙。"], ["丙。", "甲。", "未"], ["甲。", "未说完"]]:
            result.extend(buffer.update(frame))
        result.extend(buffer.drain(final=True))
        self.assertEqual(result, ["甲。", "乙。", "丙。", "甲。", "未说完"])

    def test_split(self):
        self.assertEqual(texthook.split_into_sentences("好。报价3.14元。联系abc@test.com"),
                         ["好。", "报价3.14元。", "联系abc@test.com"])

    def test_default_folder(self):
        def documents(parent, folder, token, flags, output):
            output.value = tmp
            return 0

        with tempfile.TemporaryDirectory() as tmp, patch.object(
            save.ctypes.windll.shell32, "SHGetFolderPathW", documents
        ):
            self.assertEqual(save.get_default_save_dir(), Path(tmp) / "Live Captions")
            legacy = Path(tmp) / "会议转录"
            legacy.mkdir()
            self.assertEqual(save.get_default_save_dir(), legacy)

    def test_directory(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", LOCALAPPDATA=tmp):
            path = Path(tmp) / "自选目录"
            save.remember_directory(path)
            self.assertEqual(save.get_save_dir(), path)
            with patch.object(save.time, "strftime", return_value="stamp"):
                a, b = save.prepare_output_file(), save.prepare_output_file()
            self.assertNotEqual(a, b)
            self.assertTrue(a.exists() and b.exists())

    def test_reconnect(self):
        stop = asyncio.Event()
        status = []

        def report(state, count):
            status.append(state)
            if state == "recording":
                stop.set()

        with patch.object(texthook, "get_captions_scrollviewer",
                          side_effect=[RuntimeError(), Mock(Name="第一句。最后半句")]), \
                patch.object(texthook, "save_txt", new_callable=AsyncMock) as write:
            self.assertEqual(asyncio.run(texthook.hook("test", stop, report)), 2)
            self.assertEqual(status, ["reconnecting", "recording"])
            self.assertEqual([call.args[1] for call in write.await_args_list], ["第一句。", "最后半句"])

    def test_restart_ignores_history(self):
        stop = asyncio.Event()
        frames = iter(["上一段。暂停期间。", "上一段。暂停期间。新内容。"])

        class Viewer:
            @property
            def Name(self):
                text = next(frames)
                if "新内容" in text:
                    stop.set()
                return text

        with patch.object(texthook, "get_captions_scrollviewer", return_value=Viewer()), \
                patch.object(texthook, "save_txt", new_callable=AsyncMock) as write:
            asyncio.run(texthook.hook("test", stop, Mock(), skip_existing=True))
            write.assert_awaited_once_with("test", "新内容。")

    def test_dashboard(self):
        # Exercise real Tk callbacks without launching Live Captions or reading audio.
        root = tk.Tk()
        root.withdraw()
        steps = []

        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)

        def inspect():
            buttons = [w for w in widgets(root) if isinstance(w, tk.Button)]
            toggle = buttons[-1]
            labels = [w["text"] for w in widgets(root) if isinstance(w, tk.Label)]
            if not steps and any("Recording " in text for text in labels):
                steps.append("auto")
                toggle.invoke()
            elif steps == ["auto"] and any("Saved 1 caption" in text for text in labels):
                steps.append("stop")
                root.after(150, toggle.invoke)
            elif steps == ["auto", "stop"] and any("Recording " in text for text in labels):
                steps.append("restart")
                buttons[0].invoke()
                return
            root.after(30, inspect)

        with tempfile.TemporaryDirectory() as tmp, patch.object(main.tk, "Tk", return_value=root), \
                patch.object(main, "ensure_live_captions", return_value=(True, None, None)), \
                patch.object(main, "close_live_captions") as close, \
                patch.object(main.msgbox, "showerror") as error, \
                patch.object(save, "get_save_dir", return_value=Path(tmp)), \
                patch.object(texthook, "get_captions_scrollviewer", return_value=Mock(Name="测试字幕")):
            root.after(30, inspect)
            root.after(5000, root.destroy)
            main.main()
            error.assert_not_called()
            close.assert_not_called()
            self.assertEqual(steps, ["auto", "stop", "restart"])
            files = list(Path(tmp).glob("*.txt"))
            self.assertEqual(len(files), 2)
            self.assertEqual(sum(file.read_text(encoding="utf8").count("测试字幕") for file in files), 1)

    def test_write_error_propagates(self):
        with patch.object(texthook, "get_captions_scrollviewer", return_value=Mock(Name="第一句。第二句。")), \
                patch.object(texthook, "save_txt", side_effect=OSError("full")):
            with self.assertRaises(OSError):
                asyncio.run(texthook.hook("test", asyncio.Event(), Mock()))
