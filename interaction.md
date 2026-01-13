# create a GUI aoo for lla-server


ref [perplexity link](https://www.perplexity.ai/search/i-want-to-create-a-python-gui-5JwcAiprR.OPwShKavnK2Q#12)

---

I want to create a python GUI to run llama.cpp server on windows machine.
the app should be slim, graphically appealing and able to:
- run the llama-server.exe as a subprocess
- the subprocess must open a new terminal window
- the app must be able to stop the server, tracking the process ID
- the app must monitor how much RAM the process ID running the llama-server.exe is consuming in real time. 

consider that the llama.cpp binaries are in the same directory of the python application.
the model path must be configurable in a special config file, and can be changed interactively in a special button to get the path

I want also to be able to set the gguf model file in the same config file. on the first run the user must be asked to set it (it will be default in the next runs)

- the user must be able to flag id fast-attention is required (default is true)
- the user can set the context length (default is 8192 tokens). if the number is changed it must be stored in the config file.

given the above requirements, suggest me the best options


---

Here is a self‑contained PySide6 example that meets your requirements and is friendly to PyInstaller packaging.[1][2][3]
It assumes `llama-server.exe` is in the same folder as this script, and it keeps a `llama_gui_config.json` in that folder too.[4][5]

## Full PySide6 example

```python
import json
import os
import sys
import subprocess
from pathlib import Path

import psutil  # pip install psutil
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    QFileDialog,
    QGroupBox,
)


CONFIG_NAME = "llama_gui_config.json"


def resource_path(relative: str) -> str:
    """
    Get absolute path to resource, works for PyInstaller and normal run.
    """
    if hasattr(sys, "_MEIPASS"):
        base_path = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        base_path = Path(__file__).resolve().parent
    return str(base_path / relative)


class LlamaGui(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Llama.cpp Server Control")

        self.app_dir = Path(resource_path(".")).resolve()
        self.config_path = self.app_dir / CONFIG_NAME

        self.server_process: subprocess.Popen | None = None
        self.server_psutil: psutil.Process | None = None

        self.config = self.load_or_init_config()

        self.init_ui()
        self.init_timer()
        self.update_from_config()

    # ---------- Config handling ----------

    def load_or_init_config(self) -> dict:
        cfg = {
            "model_gguf_path": "",
            "fast_attention": True,
            "ctx_size": 8192,
        }

        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    existing = json.load(f)
                cfg.update(existing)
            except Exception:
                pass

        # First run or missing model path: ask user
        if not cfg["model_gguf_path"]:
            QMessageBox.information(
                self,
                "Select model",
                "Please select your GGUF model file for llama.cpp.",
            )
            gguf_path, _ = QFileDialog.getOpenFileName(
                self,
                "Select GGUF model file",
                str(self.app_dir),
                "GGUF files (*.gguf);;All files (*.*)",
            )
            if not gguf_path:
                QMessageBox.critical(
                    self,
                    "No model selected",
                    "A GGUF model file is required. The application will now exit.",
                )
                sys.exit(1)
            cfg["model_gguf_path"] = gguf_path

        self.save_config(cfg)
        return cfg

    def save_config(self, cfg: dict | None = None) -> None:
        if cfg is None:
            cfg = self.config
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
        except Exception as e:
            QMessageBox.warning(self, "Config error", f"Failed to save config:\n{e}")

    # ---------- UI ----------

    def init_ui(self):
        central = QWidget(self)
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # Config group
        cfg_group = QGroupBox("Model configuration")
        cfg_layout = QVBoxLayout(cfg_group)

        # GGUF path
        path_layout = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        btn_browse = QPushButton("Browse model…")
        btn_browse.clicked.connect(self.on_browse_model)
        path_layout.addWidget(QLabel("GGUF file:"))
        path_layout.addWidget(self.path_edit, 1)
        path_layout.addWidget(btn_browse)

        # Fast attention
        self.fast_attn_chk = QCheckBox("Fast attention")
        self.fast_attn_chk.stateChanged.connect(self.on_fast_attention_changed)

        # Context length
        ctx_layout = QHBoxLayout()
        self.ctx_spin = QSpinBox()
        self.ctx_spin.setRange(512, 262144)
        self.ctx_spin.setSingleStep(1024)
        self.ctx_spin.valueChanged.connect(self.on_ctx_changed)
        ctx_layout.addWidget(QLabel("Context length (tokens):"))
        ctx_layout.addWidget(self.ctx_spin)

        cfg_layout.addLayout(path_layout)
        cfg_layout.addWidget(self.fast_attn_chk)
        cfg_layout.addLayout(ctx_layout)

        # Controls group
        ctrl_group = QGroupBox("Server control")
        ctrl_layout = QHBoxLayout(ctrl_group)

        self.btn_start = QPushButton("Start server")
        self.btn_stop = QPushButton("Stop server")
        self.btn_stop.setEnabled(False)

        self.btn_start.clicked.connect(self.on_start_server)
        self.btn_stop.clicked.connect(self.on_stop_server)

        ctrl_layout.addWidget(self.btn_start)
        ctrl_layout.addWidget(self.btn_stop)

        # Status group
        status_group = QGroupBox("Status")
        status_layout = QVBoxLayout(status_group)

        self.status_label = QLabel("Status: Stopped")
        self.status_label.setAlignment(Qt.AlignLeft)

        self.ram_label = QLabel("RAM: 0 MB")
        self.ram_label.setAlignment(Qt.AlignLeft)

        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.ram_label)

        main_layout.addWidget(cfg_group)
        main_layout.addWidget(ctrl_group)
        main_layout.addWidget(status_group)
        main_layout.addStretch(1)

        self.resize(700, 260)

    def update_from_config(self):
        self.path_edit.setText(self.config.get("model_gguf_path", ""))
        self.fast_attn_chk.setChecked(bool(self.config.get("fast_attention", True)))
        self.ctx_spin.setValue(int(self.config.get("ctx_size", 8192)))

    # ---------- Timer for RAM monitoring ----------

    def init_timer(self):
        self.timer = QTimer(self)
        self.timer.setInterval(1000)  # 1 second
        self.timer.timeout.connect(self.update_resource_usage)

    def update_resource_usage(self):
        if self.server_process is None or self.server_psutil is None:
            self.ram_label.setText("RAM: 0 MB")
            return

        if self.server_process.poll() is not None:
            # Process finished
            self.on_server_exited()
            return

        try:
            mem_bytes = self.server_psutil.memory_info().rss
            mem_mb = mem_bytes / (1024 * 1024)
            self.ram_label.setText(f"RAM: {mem_mb:.1f} MB")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            self.on_server_exited()

    def on_server_exited(self):
        self.timer.stop()
        self.server_process = None
        self.server_psutil = None
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.status_label.setText("Status: Stopped")

    # ---------- Slots ----------

    def on_browse_model(self):
        gguf_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select GGUF model file",
            str(self.app_dir),
            "GGUF files (*.gguf);;All files (*.*)",
        )
        if gguf_path:
            self.config["model_gguf_path"] = gguf_path
            self.path_edit.setText(gguf_path)
            self.save_config()

    def on_fast_attention_changed(self, state: int):
        self.config["fast_attention"] = state == Qt.Checked
        self.save_config()

    def on_ctx_changed(self, value: int):
        self.config["ctx_size"] = int(value)
        self.save_config()

    def on_start_server(self):
        if self.server_process is not None and self.server_process.poll() is None:
            QMessageBox.warning(self, "Already running", "The server is already running.")
            return

        gguf_path = self.config.get("model_gguf_path", "")
        if not gguf_path or not Path(gguf_path).exists():
            QMessageBox.warning(
                self,
                "Invalid model",
                "Configured GGUF file does not exist. Please select it again.",
            )
            self.on_browse_model()
            return

        llama_exe = self.app_dir / "llama-server.exe"
        if not llama_exe.exists():
            QMessageBox.critical(
                self,
                "Missing llama-server.exe",
                f"Could not find llama-server.exe in:\n{self.app_dir}",
            )
            return

        ctx_size = int(self.config.get("ctx_size", 8192))
        fast_attn = bool(self.config.get("fast_attention", True))

        # Build command (adjust flags to your llama.cpp build)
        cmd = [
            str(llama_exe),
            "--model",
            gguf_path,
            "--ctx-size",
            str(ctx_size),
        ]

        # Example fast attention flag; change to your actual one if needed.
        # Many builds use flags such as --flash-attn or similar.
        if fast_attn:
            cmd.append("--flash-attn")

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
            QMessageBox.critical(self, "Failed to start", f"Could not start server:\n{e}")
            self.server_process = None
            self.server_psutil = None
            return

        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.status_label.setText(f"Status: Running (PID {self.server_process.pid})")
        self.timer.start()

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

    def closeEvent(self, event):
        # Ensure server is stopped on exit
        if self.server_process is not None and self.server_process.poll() is None:
            reply = QMessageBox.question(
                self,
                "Quit",
                "Stop the llama.cpp server and exit?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.No:
                event.ignore()
                return
            self.on_stop_server()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = LlamaGui()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
```

### llama.cpp version
I used the latest available at the time pof the vibe coding
- [vulkan windows](https://github.com/ggml-org/llama.cpp/releases/download/b7710/llama-b7710-bin-win-vulkan-x64.zip)
- [windows x64](https://github.com/ggml-org/llama.cpp/releases/download/b7710/llama-b7710-bin-win-cpu-x64.zip)

## Packaging to a standalone EXE (PyInstaller)

Basic steps for Windows:[2][3][1]

1. Install dependencies in a virtualenv:  
   - `pip install PySide6 psutil pyinstaller`  
2. From the folder containing `main.py` and `llama-server.exe`, run:  
   - `pyinstaller --onefile --windowed main.py`  
   - `--onefile` creates a single EXE; `--windowed` hides the console window.[3]
3. PyInstaller will create a `dist/main.exe`; place `llama-server.exe` and your GGUF model in the same directory as `main.exe` so the app can find them via `resource_path` and `app_dir` logic.[1][2]

You can later customize the PyInstaller `.spec` file (icon, version metadata, etc.), but the above is enough to get a working standalone launcher.

[1](https://www.pythonguis.com/tutorials/packaging-pyside6-applications-windows-pyinstaller-installforge/)
[2](https://doc.qt.io/qtforpython-6/deployment/deployment-pyinstaller.html)
[3](https://programming.vip/docs/pyinstaller-tutorial-and-using-pyinstaller-to-package-pyside6-program.html)
[4](https://runebook.dev/en/docs/python/library/subprocess/subprocess.CREATE_NEW_CONSOLE)
[5](https://www.reddit.com/r/learnpython/comments/10lx7cc/subprocess_detach_a_process_and_create_new/)
[6](https://www.youtube.com/watch?v=r1shVl9AOlw)
[7](https://www.pythonguis.com/tutorials/packaging-pyqt6-applications-windows-pyinstaller/)
[8](https://www.reddit.com/r/Python/comments/134ob8h/profiling_memory_usage_across_time_with_psutil/)
[9](https://brian0111.com/pyinstaller-pyside6-exe/)
[10](https://www.geeksforgeeks.org/python/how-to-get-current-cpu-and-ram-usage-in-python/)
[11](https://stackoverflow.com/questions/67580979/pyside6-app-packaged-with-pyinstaller-not-starting-with-no-errors)
[12](https://www.geeksforgeeks.org/python/monitoring-memory-usage-of-a-running-python-program/)
[13](https://stackoverflow.com/questions/41342945/python-subprocess-create-new-console-windows-not-closing-on-kill)
[14](https://www.youtube.com/watch?v=uvC0UrEFngk)
[15](https://stackoverflow.com/questions/73673458/how-to-get-accurate-process-cpu-and-memory-usage-with-python)


---

Here is `main.py` updated so that context length is always stored as a multiple of 1024 while still using a QSpinBox.[1][2][3]

```python
import json
import os
import sys
import subprocess
from pathlib import Path

import psutil  # pip install psutil
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    QFileDialog,
    QGroupBox,
)


CONFIG_NAME = "llama_gui_config.json"
CTX_MULTIPLE = 1024


def resource_path(relative: str) -> str:
    """
    Get absolute path to resource, works for PyInstaller and normal run.
    """
    if hasattr(sys, "_MEIPASS"):
        base_path = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        base_path = Path(__file__).resolve().parent
    return str(base_path / relative)


def snap_to_multiple(value: int, multiple: int) -> int:
    # Round to nearest multiple of `multiple`
    return multiple * round(value / multiple)


class LlamaGui(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Llama.cpp Server Control")

        self.app_dir = Path(resource_path(".")).resolve()
        self.config_path = self.app_dir / CONFIG_NAME

        self.server_process: subprocess.Popen | None = None
        self.server_psutil: psutil.Process | None = None

        self.config = self.load_or_init_config()

        self.init_ui()
        self.init_timer()
        self.update_from_config()

    # ---------- Config handling ----------

    def load_or_init_config(self) -> dict:
        cfg = {
            "model_gguf_path": "",
            "fast_attention": True,
            "ctx_size": 8192,
        }

        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    existing = json.load(f)
                cfg.update(existing)
            except Exception:
                pass

        # First run or missing model path: ask user
        if not cfg["model_gguf_path"]:
            QMessageBox.information(
                self,
                "Select model",
                "Please select your GGUF model file for llama.cpp.",
            )
            gguf_path, _ = QFileDialog.getOpenFileName(
                self,
                "Select GGUF model file",
                str(self.app_dir),
                "GGUF files (*.gguf);;All files (*.*)",
            )
            if not gguf_path:
                QMessageBox.critical(
                    self,
                    "No model selected",
                    "A GGUF model file is required. The application will now exit.",
                )
                sys.exit(1)
            cfg["model_gguf_path"] = gguf_path

        # Ensure ctx_size is snapped to multiple of CTX_MULTIPLE
        cfg["ctx_size"] = int(
            snap_to_multiple(int(cfg.get("ctx_size", 8192)), CTX_MULTIPLE)
        )

        self.save_config(cfg)
        return cfg

    def save_config(self, cfg: dict | None = None) -> None:
        if cfg is None:
            cfg = self.config
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
        except Exception as e:
            QMessageBox.warning(self, "Config error", f"Failed to save config:\n{e}")

    # ---------- UI ----------

    def init_ui(self):
        central = QWidget(self)
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # Config group
        cfg_group = QGroupBox("Model configuration")
        cfg_layout = QVBoxLayout(cfg_group)

        # GGUF path
        path_layout = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        btn_browse = QPushButton("Browse model…")
        btn_browse.clicked.connect(self.on_browse_model)
        path_layout.addWidget(QLabel("GGUF file:"))
        path_layout.addWidget(self.path_edit, 1)
        path_layout.addWidget(btn_browse)

        # Fast attention
        self.fast_attn_chk = QCheckBox("Fast attention")
        self.fast_attn_chk.stateChanged.connect(self.on_fast_attention_changed)

        # Context length (multiple of 1024)
        ctx_layout = QHBoxLayout()
        self.ctx_spin = QSpinBox()
        self.ctx_spin.setRange(CTX_MULTIPLE, 262144)
        self.ctx_spin.setSingleStep(CTX_MULTIPLE)
        self.ctx_spin.valueChanged.connect(self.on_ctx_changed)
        ctx_layout.addWidget(QLabel("Context length (tokens):"))
        ctx_layout.addWidget(self.ctx_spin)

        cfg_layout.addLayout(path_layout)
        cfg_layout.addWidget(self.fast_attn_chk)
        cfg_layout.addLayout(ctx_layout)

        # Controls group
        ctrl_group = QGroupBox("Server control")
        ctrl_layout = QHBoxLayout(ctrl_group)

        self.btn_start = QPushButton("Start server")
        self.btn_stop = QPushButton("Stop server")
        self.btn_stop.setEnabled(False)

        self.btn_start.clicked.connect(self.on_start_server)
        self.btn_stop.clicked.connect(self.on_stop_server)

        ctrl_layout.addWidget(self.btn_start)
        ctrl_layout.addWidget(self.btn_stop)

        # Status group
        status_group = QGroupBox("Status")
        status_layout = QVBoxLayout(status_group)

        self.status_label = QLabel("Status: Stopped")
        self.status_label.setAlignment(Qt.AlignLeft)

        self.ram_label = QLabel("RAM: 0 MB")
        self.ram_label.setAlignment(Qt.AlignLeft)

        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.ram_label)

        main_layout.addWidget(cfg_group)
        main_layout.addWidget(ctrl_group)
        main_layout.addWidget(status_group)
        main_layout.addStretch(1)

        self.resize(700, 260)

    def update_from_config(self):
        self.path_edit.setText(self.config.get("model_gguf_path", ""))
        self.fast_attn_chk.setChecked(bool(self.config.get("fast_attention", True)))
        self.ctx_spin.setValue(int(self.config.get("ctx_size", 8192)))

    # ---------- Timer for RAM monitoring ----------

    def init_timer(self):
        self.timer = QTimer(self)
        self.timer.setInterval(1000)  # 1 second
        self.timer.timeout.connect(self.update_resource_usage)

    def update_resource_usage(self):
        if self.server_process is None or self.server_psutil is None:
            self.ram_label.setText("RAM: 0 MB")
            return

        if self.server_process.poll() is not None:
            # Process finished
            self.on_server_exited()
            return

        try:
            mem_bytes = self.server_psutil.memory_info().rss
            mem_mb = mem_bytes / (1024 * 1024)
            self.ram_label.setText(f"RAM: {mem_mb:.1f} MB")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            self.on_server_exited()

    def on_server_exited(self):
        self.timer.stop()
        self.server_process = None
        self.server_psutil = None
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.status_label.setText("Status: Stopped")

    # ---------- Slots ----------

    def on_browse_model(self):
        gguf_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select GGUF model file",
            str(self.app_dir),
            "GGUF files (*.gguf);;All files (*.*)",
        )
        if gguf_path:
            self.config["model_gguf_path"] = gguf_path
            self.path_edit.setText(gguf_path)
            self.save_config()

    def on_fast_attention_changed(self, state: int):
        self.config["fast_attention"] = state == Qt.Checked
        self.save_config()

    def on_ctx_changed(self, value: int):
        snapped = snap_to_multiple(value, CTX_MULTIPLE)
        if snapped != value:
            # Avoid recursion storm: block signals while adjusting
            self.ctx_spin.blockSignals(True)
            self.ctx_spin.setValue(snapped)
            self.ctx_spin.blockSignals(False)
            value = snapped

        self.config["ctx_size"] = int(value)
        self.save_config()

    def on_start_server(self):
        if self.server_process is not None and self.server_process.poll() is None:
            QMessageBox.warning(self, "Already running", "The server is already running.")
            return

        gguf_path = self.config.get("model_gguf_path", "")
        if not gguf_path or not Path(gguf_path).exists():
            QMessageBox.warning(
                self,
                "Invalid model",
                "Configured GGUF file does not exist. Please select it again.",
            )
            self.on_browse_model()
            return

        llama_exe = self.app_dir / "llama-server.exe"
        if not llama_exe.exists():
            QMessageBox.critical(
                self,
                "Missing llama-server.exe",
                f"Could not find llama-server.exe in:\n{self.app_dir}",
            )
            return

        ctx_size = int(self.config.get("ctx_size", 8192))
        fast_attn = bool(self.config.get("fast_attention", True))

        # Build command (adjust flags to your llama.cpp build)
        cmd = [
            str(llama_exe),
            "--model",
            gguf_path,
            "--ctx-size",
            str(ctx_size),
        ]

        # Example fast attention flag; change to your actual one if needed.
        if fast_attn:
            cmd.append("--flash-attn")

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
            QMessageBox.critical(self, "Failed to start", f"Could not start server:\n{e}")
            self.server_process = None
            self.server_psutil = None
            return

        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.status_label.setText(f"Status: Running (PID {self.server_process.pid})")
        self.timer.start()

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

    def closeEvent(self, event):
        # Ensure server is stopped on exit
        if self.server_process is not None and self.server_process.poll() is None:
            reply = QMessageBox.question(
                self,
                "Quit",
                "Stop the llama.cpp server and exit?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.No:
                event.ignore()
                return
            self.on_stop_server()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = LlamaGui()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
```

This version:

- Forces `ctx_size` to be a multiple of 1024 both at load time and whenever the user edits the spinbox.[2][3]
- Keeps the spinbox stepping exactly in 1024‑token increments while still allowing typed input, which is snapped automatically.

[1](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QSpinBox.html)
[2](https://datagy.io/python-round-to-multiple/)
[3](https://www.geeksforgeeks.org/python/pyqt5-qspinbox-blocking-signals/)
[4](https://www.pythonguis.com/tutorials/pyside6-widgets/)
[5](https://www.tutorialspoint.com/pyqt/pyqt_qspinbox_widget.htm)
[6](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QAbstractSpinBox.html)
[7](https://www.qtcentre.org/threads/16649-QSpinBox-QDoubleSpinBox-and-valueChanged-signal)
[8](https://srinikom.github.io/pyside-docs/PySide/QtGui/QSpinBox.html)
[9](https://gist.github.com/OR13/20bc2044e01d512a51d0)
[10](https://inspector.dev/how-to-round-numbers-in-python-fast-tips/)
[11](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QDoubleSpinBox.html)
[12](https://stackoverflow.com/questions/2272149/round-to-5-or-other-number-in-python)
[13](https://stackoverflow.com/questions/34990596/how-to-set-value-of-a-widget-without-triggering-valuechanged-callback-in-pyside)
[14](https://www.w3schools.com/python/ref_func_round.asp)
[15](https://gist.github.com/BigRoy/5ac50208969fdc69a722d66874faf8a2)


---

You need to change how the app finds its own directory so that, in the PyInstaller EXE, it looks next to the executable (where you place `llama-server.exe`).[1][2]
Below is the full `main.py` with that fix plus the 1024‑multiple context and fast‑attention default = True.

```python
import json
import sys
import subprocess
from pathlib import Path

import psutil  # pip install psutil
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    QFileDialog,
    QGroupBox,
)


CONFIG_NAME = "llama_gui_config.json"
CTX_MULTIPLE = 1024


def get_app_dir() -> Path:
    """
    Return the directory where the app should look for files:

    - In normal Python: folder containing this script.
    - In PyInstaller EXE: folder containing the executable.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    else:
        return Path(__file__).resolve().parent


def snap_to_multiple(value: int, multiple: int) -> int:
    # Round to nearest multiple of `multiple`
    return multiple * round(value / multiple)


class LlamaGui(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Llama.cpp Server Control")

        self.app_dir = get_app_dir()
        self.config_path = self.app_dir / CONFIG_NAME

        self.server_process: subprocess.Popen | None = None
        self.server_psutil: psutil.Process | None = None

        self.config = self.load_or_init_config()

        self.init_ui()
        self.init_timer()
        self.update_from_config()

    # ---------- Config handling ----------

    def load_or_init_config(self) -> dict:
        cfg = {
            "model_gguf_path": "",
            "fast_attention": True,  # default ON
            "ctx_size": 8192,
        }

        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    existing = json.load(f)
                cfg.update(existing)
            except Exception:
                pass

        # First run or missing model path: ask user
        if not cfg["model_gguf_path"]:
            QMessageBox.information(
                self,
                "Select model",
                "Please select your GGUF model file for llama.cpp.",
            )
            gguf_path, _ = QFileDialog.getOpenFileName(
                self,
                "Select GGUF model file",
                str(self.app_dir),
                "GGUF files (*.gguf);;All files (*.*)",
            )
            if not gguf_path:
                QMessageBox.critical(
                    self,
                    "No model selected",
                    "A GGUF model file is required. The application will now exit.",
                )
                sys.exit(1)
            cfg["model_gguf_path"] = gguf_path

        # Ensure ctx_size is snapped to multiple of CTX_MULTIPLE
        cfg["ctx_size"] = int(
            snap_to_multiple(int(cfg.get("ctx_size", 8192)), CTX_MULTIPLE)
        )

        self.save_config(cfg)
        return cfg

    def save_config(self, cfg: dict | None = None) -> None:
        if cfg is None:
            cfg = self.config
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
        except Exception as e:
            QMessageBox.warning(self, "Config error", f"Failed to save config:\n{e}")

    # ---------- UI ----------

    def init_ui(self):
        central = QWidget(self)
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)

        # Config group
        cfg_group = QGroupBox("Model configuration")
        cfg_layout = QVBoxLayout(cfg_group)

        # GGUF path
        path_layout = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        btn_browse = QPushButton("Browse model…")
        btn_browse.clicked.connect(self.on_browse_model)
        path_layout.addWidget(QLabel("GGUF file:"))
        path_layout.addWidget(self.path_edit, 1)
        path_layout.addWidget(btn_browse)

        # Fast attention
        self.fast_attn_chk = QCheckBox("Fast attention")
        self.fast_attn_chk.stateChanged.connect(self.on_fast_attention_changed)

        # Context length (multiple of 1024)
        ctx_layout = QHBoxLayout()
        self.ctx_spin = QSpinBox()
        self.ctx_spin.setRange(CTX_MULTIPLE, 262144)
        self.ctx_spin.setSingleStep(CTX_MULTIPLE)
        self.ctx_spin.valueChanged.connect(self.on_ctx_changed)
        ctx_layout.addWidget(QLabel("Context length (tokens):"))
        ctx_layout.addWidget(self.ctx_spin)

        cfg_layout.addLayout(path_layout)
        cfg_layout.addWidget(self.fast_attn_chk)
        cfg_layout.addLayout(ctx_layout)

        # Controls group
        ctrl_group = QGroupBox("Server control")
        ctrl_layout = QHBoxLayout(ctrl_group)

        self.btn_start = QPushButton("Start server")
        self.btn_stop = QPushButton("Stop server")
        self.btn_stop.setEnabled(False)

        self.btn_start.clicked.connect(self.on_start_server)
        self.btn_stop.clicked.connect(self.on_stop_server)

        ctrl_layout.addWidget(self.btn_start)
        ctrl_layout.addWidget(self.btn_stop)

        # Status group
        status_group = QGroupBox("Status")
        status_layout = QVBoxLayout(status_group)

        self.status_label = QLabel("Status: Stopped")
        self.status_label.setAlignment(Qt.AlignLeft)

        self.ram_label = QLabel("RAM: 0 MB")
        self.ram_label.setAlignment(Qt.AlignLeft)

        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.ram_label)

        main_layout.addWidget(cfg_group)
        main_layout.addWidget(ctrl_group)
        main_layout.addWidget(status_group)
        main_layout.addStretch(1)

        self.resize(700, 260)

    def update_from_config(self):
        self.path_edit.setText(self.config.get("model_gguf_path", ""))
        # default to True if key missing
        self.fast_attn_chk.setChecked(bool(self.config.get("fast_attention", True)))
        self.ctx_spin.setValue(int(self.config.get("ctx_size", 8192)))

    # ---------- Timer for RAM monitoring ----------

    def init_timer(self):
        self.timer = QTimer(self)
        self.timer.setInterval(1000)  # 1 second
        self.timer.timeout.connect(self.update_resource_usage)

    def update_resource_usage(self):
        if self.server_process is None or self.server_psutil is None:
            self.ram_label.setText("RAM: 0 MB")
            return

        if self.server_process.poll() is not None:
            # Process finished
            self.on_server_exited()
            return

        try:
            mem_bytes = self.server_psutil.memory_info().rss
            mem_mb = mem_bytes / (1024 * 1024)
            self.ram_label.setText(f"RAM: {mem_mb:.1f} MB")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            self.on_server_exited()

    def on_server_exited(self):
        self.timer.stop()
        self.server_process = None
        self.server_psutil = None
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.status_label.setText("Status: Stopped")

    # ---------- Slots ----------

    def on_browse_model(self):
        gguf_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select GGUF model file",
            str(self.app_dir),
            "GGUF files (*.gguf);;All files (*.*)",
        )
        if gguf_path:
            self.config["model_gguf_path"] = gguf_path
            self.path_edit.setText(gguf_path)
            self.save_config()

    def on_fast_attention_changed(self, state: int):
        self.config["fast_attention"] = state == Qt.Checked
        self.save_config()

    def on_ctx_changed(self, value: int):
        snapped = snap_to_multiple(value, CTX_MULTIPLE)
        if snapped != value:
            # Avoid recursion storm: block signals while adjusting
            self.ctx_spin.blockSignals(True)
            self.ctx_spin.setValue(snapped)
            self.ctx_spin.blockSignals(False)
            value = snapped

        self.config["ctx_size"] = int(value)
        self.save_config()

    def on_start_server(self):
        if self.server_process is not None and self.server_process.poll() is None:
            QMessageBox.warning(self, "Already running", "The server is already running.")
            return

        gguf_path = self.config.get("model_gguf_path", "")
        if not gguf_path or not Path(gguf_path).exists():
            QMessageBox.warning(
                self,
                "Invalid model",
                "Configured GGUF file does not exist. Please select it again.",
            )
            self.on_browse_model()
            return

        llama_exe = self.app_dir / "llama-server.exe"
        if not llama_exe.exists():
            QMessageBox.critical(
                self,
                "Missing llama-server.exe",
                f"Could not find llama-server.exe in:\n{self.app_dir}",
            )
            return

        ctx_size = int(self.config.get("ctx_size", 8192))
        fast_attn = bool(self.config.get("fast_attention", True))

        # Build command (adjust flags to your llama.cpp build)
        cmd = [
            str(llama_exe),
            "--model",
            gguf_path,
            "--ctx-size",
            str(ctx_size),
        ]

        # Example fast attention flag; change if your build uses a different one.
        if fast_attn:
            cmd.append("--flash-attn")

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
            QMessageBox.critical(self, "Failed to start", f"Could not start server:\n{e}")
            self.server_process = None
            self.server_psutil = None
            return

        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.status_label.setText(f"Status: Running (PID {self.server_process.pid})")
        self.timer.start()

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

    def closeEvent(self, event):
        # Ensure server is stopped on exit
        if self.server_process is not None and self.server_process.poll() is None:
            reply = QMessageBox.question(
                self,
                "Quit",
                "Stop the llama.cpp server and exit?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if reply == QMessageBox.No:
                event.ignore()
                return
            self.on_stop_server()
        event.accept()


def main():
    app = QApplication(sys.argv)

    # Optional: app icon (expects app.ico next to the EXE/script)
    icon_path = get_app_dir() / "app.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = LlamaGui()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
```

Now, after building with:

```bash
pyinstaller --onefile --windowed --icon=app.ico main.py
```

place `llama-server.exe`, your GGUF model(s), and `main.exe` in the **same folder**, and the GUI will find `llama-server.exe` correctly.[3][1]

[1](https://pyinstaller.org/en/stable/runtime-information.html)
[2](https://pyinstaller.org/en/v4.2/runtime-information.html)
[3](https://stackoverflow.com/questions/57130875/i-have-bundled-my-app-in-an-exe-but-it-cant-locate-the-other-working-files)

---


the same app buth with tkinter

```python
# main_tk.py
import json
import sys
import subprocess
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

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

        # Ensure ctx_size is snapped to multiple of CTX_MULTIPLE
        cfg["ctx_size"] = int(
            snap_to_multiple(int(cfg.get("ctx_size", 8192)), CTX_MULTIPLE)
        )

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

        # Model configuration group
        cfg_group = ttk.LabelFrame(main, text="Model configuration")
        cfg_group.pack(fill="x", pady=(0, 8))

        # GGUF path
        path_row = ttk.Frame(cfg_group)
        path_row.pack(fill="x", pady=4)

        ttk.Label(path_row, text="GGUF file:").pack(side="left")
        self.model_path_var = tk.StringVar()
        self.model_path_entry = ttk.Entry(path_row, textvariable=self.model_path_var)
        self.model_path_entry.configure(state="readonly")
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
            command=self.on_ctx_changed_spin,  # called on arrows
        )
        self.ctx_spin.pack(side="left", padx=(5, 0))
        # Ensure manual typing is handled on focus-out / Return
        self.ctx_spin.bind("<FocusOut>", self.on_ctx_focus_out)
        self.ctx_spin.bind("<Return>", self.on_ctx_focus_out)

        # Server control group
        ctrl_group = ttk.LabelFrame(main, text="Server control")
        ctrl_group.pack(fill="x", pady=(0, 8))

        self.start_btn = ttk.Button(ctrl_group, text="Start server", command=self.on_start_server)
        self.start_btn.pack(side="left", padx=(4, 4), pady=4)

        self.stop_btn = ttk.Button(ctrl_group, text="Stop server", command=self.on_stop_server)
        self.stop_btn.pack(side="left", padx=(4, 4), pady=4)
        self.stop_btn.state(["disabled"])

        # Status group
        status_group = ttk.LabelFrame(main, text="Status")
        status_group.pack(fill="x")

        self.status_var = tk.StringVar(value="Status: Stopped")
        ttk.Label(status_group, textvariable=self.status_var).pack(anchor="w", pady=(4, 2))

        self.ram_var = tk.StringVar(value="RAM: 0 MB")
        ttk.Label(status_group, textvariable=self.ram_var).pack(anchor="w", pady=(0, 4))

    def update_from_config(self):
        self.model_path_var.set(self.config.get("model_gguf_path", ""))
        self.fast_attn_var.set(bool(self.config.get("fast_attention", True)))
        self.ctx_var.set(int(self.config.get("ctx_size", 8192)))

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
        # Called when arrows are used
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

        cmd = [
            str(llama_exe),
            "--model",
            gguf_path,
            "--ctx-size",
            str(ctx_size),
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
        self.status_var.set(f"Status: Running (PID {self.server_process.pid})")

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
        # schedule again
        self.root.after(1000, self.update_ram_loop)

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
    # Use ttk theme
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

```

you built it with 
```bash
pyinstaller --onefile --icon=logo.ico --name llama_gui_tk main_tk.py
```

I want to add 2 features:
- user can specify the listening port of the llama.cpp server (default is 8080, flag in the terminal is `--port 8080` for example
- after the user clicked on "start server" the GUI must show a countdown of 20 seconds. After that the default browser must open at http://localhost:8080 or the user specified port


Add a port setting to the config/UI and extend the start logic with a 20‑second countdown that ends by opening the browser with `webbrowser.open`. The pattern uses Tkinter’s `after` so the GUI stays responsive.[1][2][3]

Below are just the deltas for `main_tk.py` (Tkinter version).

## 1. Extend config with `port` (default 8080)

In `load_or_init_config`:

```python
def load_or_init_config(self) -> dict:
    cfg = {
        "model_gguf_path": "",
        "fast_attention": True,  # default ON
        "ctx_size": 8192,
        "port": 8080,            # NEW default port
    }
    ...
    # Ensure ctx_size is snapped to multiple of CTX_MULTIPLE
    cfg["ctx_size"] = int(
        snap_to_multiple(int(cfg.get("ctx_size", 8192)), CTX_MULTIPLE)
    )

    # Ensure port is an int and reasonable
    try:
        p = int(cfg.get("port", 8080))
    except Exception:
        p = 8080
    if not (1 <= p <= 65535):
        p = 8080
    cfg["port"] = p

    self.save_config(cfg)
    return cfg
```

And in `update_from_config`:

```python
def update_from_config(self):
    self.model_path_var.set(self.config.get("model_gguf_path", ""))
    self.fast_attn_var.set(bool(self.config.get("fast_attention", True)))
    self.ctx_var.set(int(self.config.get("ctx_size", 8192)))
    self.port_var.set(int(self.config.get("port", 8080)))
```

## 2. Add port widgets in the GUI

In `create_widgets`, after the context length row, add a port row and a countdown label:

```python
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

    # NEW: Port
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
```

In the status group, add a countdown label:

```python
    status_group = ttk.LabelFrame(main, text="Status")
    status_group.pack(fill="x")

    self.status_var = tk.StringVar(value="Status: Stopped")
    ttk.Label(status_group, textvariable=self.status_var).pack(anchor="w", pady=(4, 2))

    self.ram_var = tk.StringVar(value="RAM: 0 MB")
    ttk.Label(status_group, textvariable=self.ram_var).pack(anchor="w", pady=(0, 2))

    # NEW: countdown
    self.countdown_var = tk.StringVar(value="")
    ttk.Label(status_group, textvariable=self.countdown_var).pack(anchor="w", pady=(0, 4))
```

## 3. Port handlers

Add methods to validate and save the port:

```python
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
```

## 4. Use `--port` when starting the server

In `on_start_server`, include the port:

```python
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
```

This matches the llama.cpp CLI (`--port 8080`).[4][5]

## 5. Start a 20‑second countdown and open browser

At the end of `on_start_server` (after setting status and enabling buttons):

```python
        self.start_btn.state(["disabled"])
        self.stop_btn.state(["!disabled"])
        self.status_var.set(f"Status: Running (PID {self.server_process.pid})")

        # NEW: start countdown to open browser
        self.start_browser_countdown(port, seconds=20)
```

Add helpers using `after` and `webbrowser`:

```python
import webbrowser
...
class LlamaTkApp:
    ...
    def start_browser_countdown(self, port: int, seconds: int = 20):
        # Store countdown state
        self._countdown_port = port
        self._countdown_remaining = seconds
        self._schedule_countdown_tick()

    def _schedule_countdown_tick(self):
        # If server already stopped, cancel countdown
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
            f"Opening browser in {self._countdown_remaining} seconds..."
        )
        self._countdown_remaining -= 1
        self.root.after(1000, self._schedule_countdown_tick)
```

And ensure countdown is cleared when the server exits:

```python
    def on_server_exited(self):
        self.server_process = None
        self.server_psutil = None
        self.start_btn.state(["!disabled"])
        self.stop_btn.state(["disabled"])
        self.status_var.set("Status: Stopped")
        self.ram_var.set("RAM: 0 MB")
        self.countdown_var.set("")  # NEW
```

This gives:

- Configurable `port` persisted in the same JSON config.  
- llama.cpp started with `--port PORT`.  
- A visible 20‑second countdown; after it reaches 0, the default browser opens to `http://localhost:<port>`.[2][3][1]

[1](https://stackoverflow.com/questions/27085762/python-tkinter-tk-root-after-delay)
[2](https://stackoverflow.com/questions/9780046/how-do-i-set-the-browser-to-open-localhost-for-webbrowser)
[3](https://koaning.io/posts/python-can-open-a-webbrowser-for-you/)
[4](https://github.com/abetlen/llama-cpp-python/issues/1359)
[5](https://github.com/ggml-org/llama.cpp)
[6](https://www.daniweb.com/programming/software-development/threads/505937/python-tkinter-delay-hangs-using-after-method)
[7](https://www.youtube.com/watch?v=lfVXNiFHPSA)
[8](https://www.youtube.com/watch?v=rpfvlqqNBzQ)
[9](https://stackoverflow.com/questions/74214619/how-to-use-tkinter-after-method-to-delay-a-loop-instead-time-sleep)
[10](https://www.youtube.com/watch?v=fPjMgtlsvnc)
[11](https://www.scribd.com/document/830123678/nodriver-05-Dec24)
[12](https://realpython.com/python-http-server/)
[13](https://www.reddit.com/r/LocalLLaMA/comments/1ml46bu/llamaserver_not_working_with_port_forwarding/)
[14](https://python-forum.io/thread-34564.html)
[15](https://katiekodes.com/python-http-server-windows/)


update UI to show server status and actual listening port.

provide me the entire python program


The Tkinter app can show status plus the actual listening port by keeping a `server_port` value in config, updating a `StringVar` status label, and using the same port when building the llama.cpp command and the browser URL.[1][2]

Below is the full updated `main_tk.py` with:

- Configurable port (default 8080, stored in config).  
- Status line like “Status: Running (PID 1234, port 8080)”.  
- 20‑second countdown after Start, then automatic open of the default browser at `http://localhost:<port>`.  

```python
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
```

To package this Tkinter app as before:

```bash
pyinstaller --onefile --icon=logo.ico --name llama_gui_tk main_tk.py
```

Then place `llama_gui_tk.exe`, `llama-server.exe`, and your GGUF model(s) in the same directory; the GUI will show “Running (PID …, port …)” and open the browser after the 20‑second countdown.[3][4]

[1](https://blog.finxter.com/5-best-ways-to-update-a-python-tkinter-label-widget/)
[2](https://www.pythontutorial.net/tkinter/tkinter-after/)
[3](https://stackoverflow.com/questions/9780046/how-do-i-set-the-browser-to-open-localhost-for-webbrowser)
[4](https://realpython.com/python-http-server/)
[5](https://stackoverflow.com/questions/2603169/update-tkinter-label-from-variable)
[6](https://stackoverflow.com/questions/1918005/making-python-tkinter-label-widget-update)
[7](https://www.reddit.com/r/learnpython/comments/w61xfg/tkinter_label_text_using_a_variable_not_updating/)
[8](https://www.youtube.com/watch?v=VqvDyqARJnc)
[9](https://pythonassets.com/posts/tk-after-function-tkinter/)
[10](https://www.youtube.com/watch?v=Icj1WiEdQHs)
[11](https://koaning.io/posts/python-can-open-a-webbrowser-for-you/)
[12](https://www.tutorialspoint.com/update-tkinter-label-from-variable)
[13](https://www.geeksforgeeks.org/python/python-after-method-in-tkinter/)
[14](https://www.reddit.com/r/learnpython/comments/gi9p7y/dynamically_update_text_in_tkinter_label/)
[15](https://katiekodes.com/python-http-server-windows/)