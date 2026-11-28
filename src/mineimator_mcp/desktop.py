"""A small local companion for approving an MCP project folder.

It never controls Mine-imator's window, mouse, or keyboard. It only shows
project files and writes the access scope consumed by the stdio MCP server.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from .bridge_config import list_projects, read_config, write_config


class BridgeDesktop(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Mine-imator AI Bridge")
        self.minsize(720, 440)
        self.folder = tk.StringVar(value=str(read_config().get("project_root", "")))
        self.status = tk.StringVar()
        self._known: dict[str, int] = {}
        self._build()
        self.refresh()
        self.after(2500, self.watch_changes)

    def _build(self) -> None:
        frame = ttk.Frame(self, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Mine-imator AI Bridge", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        ttk.Label(frame, text="The AI can access only the project folder you approve. This app never controls your mouse, keyboard, or Mine-imator window.", wraplength=660).pack(anchor="w", pady=(4, 14))
        row = ttk.Frame(frame); row.pack(fill="x")
        ttk.Entry(row, textvariable=self.folder).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Choose folder…", command=self.choose_folder).pack(side="left", padx=(8, 0))
        controls = ttk.Frame(frame); controls.pack(fill="x", pady=12)
        ttk.Button(controls, text="Enable MCP", command=self.enable).pack(side="left")
        ttk.Button(controls, text="Disable", command=self.disable).pack(side="left", padx=8)
        ttk.Button(controls, text="Refresh projects", command=self.refresh).pack(side="left")
        ttk.Label(frame, textvariable=self.status).pack(anchor="w", pady=(0, 8))
        self.projects = tk.Listbox(frame, height=14)
        self.projects.pack(fill="both", expand=True)

    def choose_folder(self) -> None:
        selected = filedialog.askdirectory(title="Choose your Mine-imator projects folder", initialdir=self.folder.get() or None)
        if selected:
            self.folder.set(selected)
            self.refresh()

    def enable(self) -> None:
        folder = Path(self.folder.get()).expanduser()
        if not folder.is_dir():
            messagebox.showerror("Folder needed", "Choose an existing folder containing your .miproject files.")
            return
        config = write_config(folder, True)
        self.status.set(f"MCP enabled — AI may access projects under: {folder}\nConfiguration: {config}")
        self.refresh()

    def disable(self) -> None:
        folder = self.folder.get()
        if folder:
            write_config(folder, False)
        self.status.set("MCP disabled — the AI cannot read or change project files.")

    def refresh(self) -> None:
        self.projects.delete(0, tk.END)
        config = read_config()
        if not config.get("enabled"):
            self.status.set("MCP is disabled. Select a project folder and click Enable MCP.")
            return
        try:
            projects = list_projects()
        except ValueError as exc:
            self.status.set(str(exc)); return
        self._known = {str(p["path"]): int(p["modified_ns"]) for p in projects}
        self.status.set(f"MCP enabled — {len(projects)} project(s) approved. Changes are checked every 2.5 seconds.")
        for project in projects:
            self.projects.insert(tk.END, project["relative_path"])

    def watch_changes(self) -> None:
        try:
            config = read_config()
            if config.get("enabled"):
                projects = list_projects()
                current = {str(p["path"]): int(p["modified_ns"]) for p in projects}
                changed = [Path(path).name for path, stamp in current.items() if path in self._known and self._known[path] != stamp]
                if changed:
                    self.status.set("Project changed: " + ", ".join(changed) + ". Reload or reopen it in Mine-imator to see the update.")
                    self._known = current
                    self.projects.delete(0, tk.END)
                    for project in projects: self.projects.insert(tk.END, project["relative_path"])
        except ValueError:
            pass
        self.after(2500, self.watch_changes)


def main() -> None:
    BridgeDesktop().mainloop()


if __name__ == "__main__":
    main()
