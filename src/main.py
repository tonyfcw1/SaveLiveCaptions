import asyncio
import os
import time
import subprocess
import tkinter as tk
import tkinter.messagebox as msgbox
from tkinter import filedialog

import uiautomation as auto

from function.config import CLOSE_LIVE_CAPTIONS_ON_EXIT
from function.livecaptions import close_live_captions, ensure_live_captions
from function.save import get_save_dir, remember_directory, prepare_output_file
from function.texthook import hook


def run_automation(action):
    with auto.UIAutomationInitializerInThread():
        return action()


def dashboard(loop):
    window = tk.Tk()
    window.title("Save Live Captions")
    window.geometry("372x224+24+24")
    window.resizable(False, False)
    window.overrideredirect(True)
    window.wm_attributes("-topmost", True)

    colors = {
        "background": "#111827",
        "surface": "#1F2937",
        "border": "#334155",
        "primary": "#F43F5E",
        "primary_hover": "#FB7185",
        "recording": "#DC2626",
        "recording_hover": "#EF4444",
        "text": "#F8FAFC",
        "muted": "#94A3B8",
        "ready": "#22C55E",
        "link": "#60A5FA",
        "link_hover": "#93C5FD",
    }

    window.configure(background=colors["border"])
    card = tk.Frame(window, background=colors["background"], padx=1, pady=1)
    card.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)

    header = tk.Frame(card, background=colors["background"], height=42)
    header.pack(fill=tk.X, padx=14, pady=(8, 0))
    header.pack_propagate(False)

    title_label = tk.Label(
        header,
        text="Save Live Captions",
        background=colors["background"],
        foreground=colors["text"],
        font=("Segoe UI", 11, "bold"),
    )
    title_label.pack(side=tk.LEFT)

    close_button = tk.Button(
        header,
        text="×",
        command=lambda: request_close(),
        background=colors["background"],
        foreground=colors["muted"],
        activebackground=colors["surface"],
        activeforeground=colors["text"],
        borderwidth=0,
        relief=tk.FLAT,
        font=("Segoe UI", 14),
        cursor="hand2",
        padx=8,
        pady=0,
    )
    close_button.pack(side=tk.RIGHT)

    status_row = tk.Frame(card, background=colors["background"])
    status_row.pack(fill=tk.X, padx=18, pady=(0, 10))

    status_dot = tk.Label(
        status_row,
        text="●",
        background=colors["background"],
        foreground=colors["ready"],
        font=("Segoe UI", 9),
    )
    status_dot.pack(side=tk.LEFT)

    status_label = tk.Label(
        status_row,
        text="Ready",
        background=colors["background"],
        foreground=colors["muted"],
        font=("Segoe UI", 9),
        anchor="w",
    )
    status_label.pack(side=tk.LEFT, padx=(7, 0), fill=tk.X, expand=True)

    file_panel = tk.Frame(
        card,
        background=colors["surface"],
        highlightbackground=colors["border"],
        highlightthickness=1,
    )
    file_panel.pack(fill=tk.X, padx=18, pady=(0, 10))

    file_header = tk.Frame(file_panel, background=colors["surface"])
    file_header.pack(fill=tk.X, padx=10, pady=(7, 0))

    file_title = tk.Label(
        file_header,
        text="Current transcript",
        background=colors["surface"],
        foreground=colors["muted"],
        font=("Segoe UI", 8),
    )
    file_title.pack(side=tk.LEFT)

    folder_link = tk.Label(
        file_header,
        text="Open folder",
        background=colors["surface"],
        foreground=colors["muted"],
        font=("Segoe UI", 8),
        cursor="arrow",
    )
    folder_link.pack(side=tk.RIGHT)

    file_link = tk.Label(
        file_panel,
        text="No transcript yet",
        background=colors["surface"],
        foreground=colors["muted"],
        font=("Segoe UI", 9),
        anchor="w",
        cursor="arrow",
    )
    file_link.pack(fill=tk.X, padx=10, pady=(2, 8))

    toggle_button = tk.Button(
        card,
        text="●  Start recording",
        command=lambda: toggle_capture(),
        background=colors["primary"],
        foreground="#FFFFFF",
        activebackground=colors["primary_hover"],
        activeforeground="#FFFFFF",
        disabledforeground="#CBD5E1",
        borderwidth=0,
        relief=tk.FLAT,
        font=("Segoe UI", 10, "bold"),
        cursor="hand2",
        pady=10,
    )
    toggle_button.pack(fill=tk.X, padx=18, pady=(0, 16))

    session_filename = None
    hook_task = None
    exit_event = asyncio.Event()
    is_closing = False
    starting = False
    started_at = 0
    microphone_enabled = None
    owned_handle = None

    def change_directory():
        try:
            initial = get_save_dir()
        except (OSError, ValueError):
            initial = None
        directory = filedialog.askdirectory(
            title="Choose a folder for the next recording", parent=window, initialdir=initial,
        )
        if directory:
            try:
                remember_directory(directory)
            except OSError as exc:
                msgbox.showerror("Could not save settings", str(exc), parent=window)

    directory_button = tk.Button(
        header, text="Change folder", command=change_directory, relief=tk.FLAT,
        background=colors["background"], foreground=colors["link"],
        activebackground=colors["surface"], activeforeground=colors["text"],
        font=("Segoe UI", 9), cursor="hand2",
    )
    directory_button.pack(side=tk.RIGHT)

    async def close_application_window():
        if CLOSE_LIVE_CAPTIONS_ON_EXIT and owned_handle:
            try:
                await asyncio.to_thread(run_automation, lambda: close_live_captions(owned_handle))
            finally:
                window.destroy()
        else:
            window.destroy()

    def set_file_link(filename=None):
        if not filename:
            file_link.config(
                text="No transcript yet",
                foreground=colors["muted"],
                font=("Segoe UI", 9),
                cursor="arrow",
            )
            folder_link.config(foreground=colors["muted"], cursor="arrow")
            return

        file_link.config(
            text=os.path.basename(filename),
            foreground=colors["link"],
            font=("Segoe UI", 9, "underline"),
            cursor="hand2",
        )
        folder_link.config(foreground=colors["link"], cursor="hand2")

    def open_current_file(_event=None):
        if not session_filename:
            return
        try:
            os.startfile(os.path.normpath(session_filename))
        except OSError as exc:
            msgbox.showerror("Could not open file", f"Could not open the transcript.\n{exc}", parent=window)

    def show_current_file_in_folder(_event=None):
        if not session_filename:
            return
        try:
            subprocess.Popen(
                ["explorer.exe", f"/select,{os.path.normpath(session_filename)}"]
            )
        except OSError as exc:
            msgbox.showerror("Could not open folder", f"Could not open the recording folder.\n{exc}", parent=window)

    def set_idle_status(message="Ready"):
        toggle_button.config(
            text="●  Start recording",
            state=tk.NORMAL,
            background=colors["primary"],
            activebackground=colors["primary_hover"],
        )
        status_dot.config(foreground=colors["ready"])
        status_label.config(text=message, foreground=colors["muted"])

    def set_recording_status():
        toggle_button.config(
            text="■  Stop recording",
            state=tk.NORMAL,
            background=colors["recording"],
            activebackground=colors["recording_hover"],
        )
        status_dot.config(foreground=colors["primary"])
        status_label.config(text="Recording…", foreground=colors["text"])

    def set_stopping_status():
        toggle_button.config(text="Saving…", state=tk.DISABLED)
        status_dot.config(foreground=colors["muted"])
        status_label.config(text="Saving final captions…", foreground=colors["muted"])

    def report_status(state, written):
        if exit_event.is_set():
            return
        if state == "reconnecting":
            status_dot.config(foreground="#FBBF24")
            status_label.config(text=f"Reconnecting… · {written} saved")
            return
        elapsed = int(time.monotonic() - started_at)
        timer = f"{elapsed // 3600:02}:{elapsed // 60 % 60:02}:{elapsed % 60:02}"
        mic = {True: "Mic on", False: "Check mic", None: "Mic unknown"}
        status_dot.config(foreground=colors["primary"])
        status_label.config(text=f"Recording {timer} · {written} saved · {mic[microphone_enabled]}")

    async def capture_session():
        nonlocal session_filename, starting, started_at, microphone_enabled, owned_handle
        stage = "start Live Captions"
        try:
            ready, mic, handle = await asyncio.to_thread(run_automation, ensure_live_captions)
            if not ready:
                raise RuntimeError("Check that Windows Live Captions and its language pack are installed. Try opening Live Captions manually with Win + Ctrl + L, then try again.")
            if handle:
                microphone_enabled = mic
                owned_handle = handle
            if is_closing:
                return
            stage = "create transcript"
            restarting = session_filename is not None and handle is None
            session_filename = prepare_output_file()
            set_file_link(session_filename)
            starting = False
            started_at = time.monotonic()
            set_recording_status()
            status_label.config(text="Connecting to Live Captions…")
            stage = "record or save captions"
            written = await hook(session_filename, exit_event, report_status, skip_existing=restarting)
            if not is_closing:
                set_idle_status(f"Saved {written} caption{'s' if written != 1 else ''}" if written else "No captions captured")
        except Exception as exc:
            set_idle_status(f"Could not {stage}")
            msgbox.showerror(f"Could not {stage}", str(exc), parent=window)
        finally:
            starting = False
            if is_closing:
                await close_application_window()

    def start_capture():
        nonlocal hook_task, starting
        if is_closing or (hook_task and not hook_task.done()):
            return
        starting = True
        exit_event.clear()
        toggle_button.config(text="Starting…", state=tk.DISABLED)
        status_label.config(text="Starting Windows Live Captions…")
        hook_task = loop.create_task(capture_session())

    def toggle_capture():
        if hook_task and not hook_task.done():
            set_stopping_status()
            exit_event.set()
        else:
            start_capture()

    def request_close():
        nonlocal is_closing
        if is_closing:
            return
        is_closing = True
        close_button.config(state=tk.DISABLED)
        directory_button.config(state=tk.DISABLED)
        if hook_task and not hook_task.done():
            exit_event.set()
            set_stopping_status()
            if starting:
                status_label.config(text="Waiting for startup to finish before closing…")
        else:
            loop.create_task(close_application_window())

    def start_move(event):
        window.drag_x = event.x_root - window.winfo_x()
        window.drag_y = event.y_root - window.winfo_y()

    def do_move(event):
        x = event.x_root - window.drag_x
        y = event.y_root - window.drag_y
        window.geometry(f"+{x}+{y}")

    for draggable in (header, title_label, status_row, status_dot, status_label):
        draggable.bind("<ButtonPress-1>", start_move)
        draggable.bind("<B1-Motion>", do_move)

    def toggle_enter(_event):
        if str(toggle_button["state"]) != tk.NORMAL:
            return
        if hook_task is not None and not hook_task.done():
            toggle_button.config(background=colors["recording_hover"])
        else:
            toggle_button.config(background=colors["primary_hover"])

    def toggle_leave(_event):
        if hook_task is not None and not hook_task.done():
            toggle_button.config(background=colors["recording"])
        else:
            toggle_button.config(background=colors["primary"])

    toggle_button.bind("<Enter>", toggle_enter)
    toggle_button.bind("<Leave>", toggle_leave)
    file_link.bind("<Button-1>", open_current_file)
    file_link.bind(
        "<Enter>",
        lambda _event: session_filename
        and file_link.config(foreground=colors["link_hover"]),
    )
    file_link.bind(
        "<Leave>",
        lambda _event: session_filename and file_link.config(foreground=colors["link"]),
    )
    folder_link.bind("<Button-1>", show_current_file_in_folder)
    folder_link.bind(
        "<Enter>",
        lambda _event: session_filename
        and folder_link.config(foreground=colors["link_hover"]),
    )
    folder_link.bind(
        "<Leave>",
        lambda _event: session_filename
        and folder_link.config(foreground=colors["link"]),
    )
    close_button.bind(
        "<Enter>",
        lambda _event: close_button.config(foreground=colors["text"]),
    )
    close_button.bind(
        "<Leave>",
        lambda _event: close_button.config(foreground=colors["muted"]),
    )
    window.bind("<Escape>", lambda _event: request_close())
    window.protocol("WM_DELETE_WINDOW", request_close)

    def poll_loop():
        loop.call_soon(loop.stop)
        loop.run_forever()
        try:
            if window.winfo_exists():
                window.after(10, poll_loop)
        except tk.TclError:
            pass

    window.update_idletasks()
    # Size the fixed window for English text at the current Windows DPI.
    header_width = sum(w.winfo_reqwidth() for w in header.winfo_children()) + 48
    sample = "Recording 100:00:00 · 100000 saved · Mic unknown"
    status_width = window.tk.call("font", "measure", status_label["font"], sample) + 72
    width = max(372, window.winfo_reqwidth(), header_width, status_width)
    window.geometry(f"{width}x{max(224, window.winfo_reqheight())}+24+24")
    start_capture()
    window.after(10, poll_loop)
    window.mainloop()


def main():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        dashboard(loop)
    finally:
        loop.close()


if __name__ == "__main__":
    main()
