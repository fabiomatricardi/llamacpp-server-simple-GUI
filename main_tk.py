import json
import sys
import subprocess
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import webbrowser

import psutil  # pip install psutil

CONFIG_NAME = "llama_gui_config.json"
CTX_MULTIPLE = 1024


def get_app_dir() -> Path:
    # Folder where the executable (or script) lives
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    else:
        return Path(__file__).resolve().parent


def snap_to_multiple(value: int, multiple: int) -> int:
    return multiple * round(value / multiple)


class LlamaTkApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Llama.cpp Server Control (Tk)")
        self.root.geometry("700x260")

        self.app_dir = get_app_dir()
        self.config_path = self.app_dir / CONFIG_NAME

        self.server_process: subprocess.Popen | None = None
        self.server_psutil: psutil.Process | None = None

        self._countdown_port: int | None = None
        self._countdown_remaining: int = 0

        self.config = self.load_or_init_config()

        self.create_widgets()
        self.update_from_config()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # start RAM update loop
        self.update_ram_loop()

    # ---------- Config ----------

    def load_or_init_config(self) -> dict:
        cfg = {
            "model_gguf_path": "",
            "fast_attention": True,  # default ON
            "ctx_size": 8192,
            "port": 8080,
        }

        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    existing = json.load(f)
                cfg.update(existing)
            except Exception:
                pass

        if not cfg["model_gguf_path"]:
            messagebox.showinfo(
                "Select model",
                "Please select your GGUF model file for llama.cpp.",
                parent=self.root,
            )
            gguf_path = filedialog.askopenfilename(
                parent=self.root,
                title="Select GGUF model file",
                initialdir=str(self.app_dir),
                filetypes=[("GGUF files", "*.gguf"), ("All files", "*.*")],
            )
            if not gguf_path:
                messagebox.showerror(
                    "No model selected",
                    "A GGUF model file is required. The application will now exit.",
                    parent=self.root,
                )
                self.root.destroy()
                sys.exit(1)
            cfg["model_gguf_path"] = gguf_path

        # ctx_size multiple of CTX_MULTIPLE
        cfg["ctx_size"] = int(
            snap_to_multiple(int(cfg.get("ctx_size", 8192)), CTX_MULTIPLE)
        )

        # port sanity
        try:
            p = int(cfg.get("port", 8080))
        except Exception:
            p = 8080
        if not (1 <= p <= 65535):
            p = 8080
        cfg["port"] = p

        self.save_config(cfg)
        return cfg

    def save_config(self, cfg: dict | None = None) -> None:
        if cfg is None:
            cfg = self.config
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
        except Exception as e:
            messagebox.showwarning("Config error", f"Failed to save config:\n{e}", parent=self.root)

    # ---------- UI ----------

    def create_widgets(self):
        root = self.root

        main = ttk.Frame(root, padding=10)
        main.pack(fill="both", expand=True)

        # Model configuration
        cfg_group = ttk.LabelFrame(main, text="Model configuration")
        cfg_group.pack(fill="x", pady=(0, 8))

        # GGUF path
        path_row = ttk.Frame(cfg_group)
        path_row.pack(fill="x", pady=4)

        ttk.Label(path_row, text="GGUF file:").pack(side="left")
        self.model_path_var = tk.StringVar()
        self.model_path_entry = ttk.Entry(path_row, textvariable=self.model_path_var, state="readonly")
        self.model_path_entry.pack(side="left", fill="x", expand=True, padx=(5, 5))
        ttk.Button(path_row, text="Browse…", command=self.on_browse_model).pack(side="left")

        # Fast attention
        self.fast_attn_var = tk.BooleanVar(value=True)
        self.fast_attn_chk = ttk.Checkbutton(
            cfg_group,
            text="Fast attention",
            variable=self.fast_attn_var,
            command=self.on_fast_attention_changed,
        )
        self.fast_attn_chk.pack(anchor="w", pady=4)

        # Context length
        ctx_row = ttk.Frame(cfg_group)
        ctx_row.pack(fill="x", pady=4)

        ttk.Label(ctx_row, text="Context length (tokens):").pack(side="left")
        self.ctx_var = tk.IntVar(value=8192)
        self.ctx_spin = ttk.Spinbox(
            ctx_row,
            from_=CTX_MULTIPLE,
            to=262144,
            increment=CTX_MULTIPLE,
            textvariable=self.ctx_var,
            width=10,
            command=self.on_ctx_changed_spin,
        )
        self.ctx_spin.pack(side="left", padx=(5, 0))
        self.ctx_spin.bind("<FocusOut>", self.on_ctx_focus_out)
        self.ctx_spin.bind("<Return>", self.on_ctx_focus_out)

        # Port
        port_row = ttk.Frame(cfg_group)
        port_row.pack(fill="x", pady=4)

        ttk.Label(port_row, text="Server port:").pack(side="left")
        self.port_var = tk.IntVar(value=8080)
        self.port_spin = ttk.Spinbox(
            port_row,
            from_=1,
            to=65535,
            increment=1,
            textvariable=self.port_var,
            width=8,
            command=self.on_port_changed_spin,
        )
        self.port_spin.pack(side="left", padx=(5, 0))
        self.port_spin.bind("<FocusOut>", self.on_port_focus_out)
        self.port_spin.bind("<Return>", self.on_port_focus_out)

        # Server control
        ctrl_group = ttk.LabelFrame(main, text="Server control")
        ctrl_group.pack(fill="x", pady=(0, 8))

        self.start_btn = ttk.Button(ctrl_group, text="Start server", command=self.on_start_server)
        self.start_btn.pack(side="left", padx=(4, 4), pady=4)

        self.stop_btn = ttk.Button(ctrl_group, text="Stop server", command=self.on_stop_server)
        self.stop_btn.pack(side="left", padx=(4, 4), pady=4)
        self.stop_btn.state(["disabled"])

        # Status
        status_group = ttk.LabelFrame(main, text="Status")
        status_group.pack(fill="x")

        self.status_var = tk.StringVar(value="Status: Stopped")
        ttk.Label(status_group, textvariable=self.status_var).pack(anchor="w", pady=(4, 2))

        self.ram_var = tk.StringVar(value="RAM: 0 MB")
        ttk.Label(status_group, textvariable=self.ram_var).pack(anchor="w", pady=(0, 2))

        self.countdown_var = tk.StringVar(value="")
        ttk.Label(status_group, textvariable=self.countdown_var).pack(anchor="w", pady=(0, 4))

    def update_from_config(self):
        self.model_path_var.set(self.config.get("model_gguf_path", ""))
        self.fast_attn_var.set(bool(self.config.get("fast_attention", True)))
        self.ctx_var.set(int(self.config.get("ctx_size", 8192)))
        self.port_var.set(int(self.config.get("port", 8080)))

    # ---------- Context length handlers ----------

    def apply_ctx_value(self, raw_value: int):
        snapped = snap_to_multiple(raw_value, CTX_MULTIPLE)
        if snapped < CTX_MULTIPLE:
            snapped = CTX_MULTIPLE
        if snapped > 262144:
            snapped = 262144
        self.ctx_var.set(snapped)
        self.config["ctx_size"] = snapped
        self.save_config()

    def on_ctx_changed_spin(self):
        try:
            value = int(self.ctx_var.get())
        except Exception:
            value = 8192
        self.apply_ctx_value(value)

    def on_ctx_focus_out(self, event):
        try:
            value = int(self.ctx_spin.get())
        except Exception:
            value = 8192
        self.apply_ctx_value(value)

    # ---------- Port handlers ----------

    def apply_port_value(self, raw_value: int):
        try:
            p = int(raw_value)
        except Exception:
            p = 8080
        if p < 1 or p > 65535:
            p = 8080
        self.port_var.set(p)
        self.config["port"] = p
        self.save_config()

    def on_port_changed_spin(self):
        self.apply_port_value(self.port_var.get())

    def on_port_focus_out(self, event):
        try:
            value = int(self.port_spin.get())
        except Exception:
            value = 8080
        self.apply_port_value(value)

    # ---------- Callbacks ----------

    def on_browse_model(self):
        gguf_path = filedialog.askopenfilename(
            parent=self.root,
            title="Select GGUF model file",
            initialdir=str(self.app_dir),
            filetypes=[("GGUF files", "*.gguf"), ("All files", "*.*")],
        )
        if gguf_path:
            self.config["model_gguf_path"] = gguf_path
            self.model_path_var.set(gguf_path)
            self.save_config()

    def on_fast_attention_changed(self):
        self.config["fast_attention"] = bool(self.fast_attn_var.get())
        self.save_config()

    # ---------- Server control ----------

    def on_start_server(self):
        if self.server_process is not None and self.server_process.poll() is None:
            messagebox.showwarning("Already running", "The server is already running.", parent=self.root)
            return

        gguf_path = self.config.get("model_gguf_path", "")
        if not gguf_path or not Path(gguf_path).exists():
            messagebox.showwarning(
                "Invalid model",
                "Configured GGUF file does not exist. Please select it again.",
                parent=self.root,
            )
            self.on_browse_model()
            return

        llama_exe = self.app_dir / "llama-server.exe"
        if not llama_exe.exists():
            messagebox.showerror(
                "Missing llama-server.exe",
                f"Could not find llama-server.exe in:\n{self.app_dir}",
                parent=self.root,
            )
            return

        ctx_size = int(self.config.get("ctx_size", 8192))
        fast_attn = bool(self.config.get("fast_attention", True))
        port = int(self.config.get("port", 8080))

        cmd = [
            str(llama_exe),
            "--model",
            gguf_path,
            "--ctx-size",
            str(ctx_size),
            "--port",
            str(port),
        ]
        if fast_attn:
            cmd.extend(["-fa", "on"])

        creation_flags = 0
        if sys.platform == "win32":
            creation_flags |= subprocess.CREATE_NEW_CONSOLE

        try:
            self.server_process = subprocess.Popen(
                cmd,
                cwd=str(self.app_dir),
                creationflags=creation_flags,
            )
            self.server_psutil = psutil.Process(self.server_process.pid)
        except Exception as e:
            messagebox.showerror("Failed to start", f"Could not start server:\n{e}", parent=self.root)
            self.server_process = None
            self.server_psutil = None
            return

        self.start_btn.state(["disabled"])
        self.stop_btn.state(["!disabled"])
        # Show port explicitly in status
        self.status_var.set(
            f"Status: Running (PID {self.server_process.pid}, port {port})"
        )

        # Start browser countdown
        self.start_browser_countdown(port, seconds=20)

    def on_stop_server(self):
        if self.server_process is None:
            return

        try:
            if self.server_psutil is not None:
                self.server_psutil.terminate()
                try:
                    self.server_psutil.wait(timeout=5)
                except psutil.TimeoutExpired:
                    self.server_psutil.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

        self.on_server_exited()

    def on_server_exited(self):
        self.server_process = None
        self.server_psutil = None
        self.start_btn.state(["!disabled"])
        self.stop_btn.state(["disabled"])
        self.status_var.set("Status: Stopped")
        self.ram_var.set("RAM: 0 MB")
        self.countdown_var.set("")

    # ---------- RAM update loop ----------

    def update_ram_loop(self):
        if self.server_process is not None and self.server_psutil is not None:
            if self.server_process.poll() is None:
                try:
                    mem_bytes = self.server_psutil.memory_info().rss
                    mem_mb = mem_bytes / (1024 * 1024)
                    self.ram_var.set(f"RAM: {mem_mb:.1f} MB")
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    self.on_server_exited()
            else:
                self.on_server_exited()
        self.root.after(1000, self.update_ram_loop)

    # ---------- Browser countdown ----------

    def start_browser_countdown(self, port: int, seconds: int = 20):
        self._countdown_port = port
        self._countdown_remaining = seconds
        self._schedule_countdown_tick()

    def _schedule_countdown_tick(self):
        if self.server_process is None or self.server_process.poll() is not None:
            self.countdown_var.set("")
            return

        if self._countdown_remaining <= 0:
            self.countdown_var.set("")
            url = f"http://localhost:{self._countdown_port}"
            try:
                webbrowser.open(url)
            except Exception:
                pass
            return

        self.countdown_var.set(
            f"Opening browser on port {self._countdown_port} in {self._countdown_remaining} seconds..."
        )
        self._countdown_remaining -= 1
        self.root.after(1000, self._schedule_countdown_tick)

    # ---------- Closing ----------

    def on_close(self):
        if self.server_process is not None and self.server_process.poll() is None:
            if not messagebox.askyesno(
                "Quit",
                "Stop the llama.cpp server and exit?",
                parent=self.root,
            ):
                return
            self.on_stop_server()
        self.root.destroy()


def main():
    root = tk.Tk()
    try:
        style = ttk.Style()
        if "clam" in style.theme_names():
            style.theme_use("clam")
    except Exception:
        pass

    app = LlamaTkApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
