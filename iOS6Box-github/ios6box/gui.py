"""Small appliance UI: one big button — 'activate' — boots the embedded iOS 6 firmware.

The firmware is not shipped with the app. The user puts an IPSW into
`firmware/` once; the app identifies it and remembers the choice in
`firmware/active.json`. After that, activation is a single click.
"""

from __future__ import annotations

import json
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import Any

from . import catalog, device, jailbreak, qemu

ROOT = Path(__file__).resolve().parent.parent
FIRMWARE = ROOT / "firmware"
ACTIVE = FIRMWARE / "active.json"


def _py(cmd: list[str]) -> None:
    import subprocess

    subprocess.Popen(cmd, cwd=ROOT)


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("iOS 6 Box")
        self.root.geometry("640x520")
        self.root.resizable(False, False)
        self.vm: qemu.RunningVM | None = None
        self.entry: dict[str, Any] | None = None
        self.plan: jailbreak.JailbreakPlan | None = None
        self._build()
        self.refresh()

    def _build(self) -> None:
        f = ttk.Frame(self.root, padding=16)
        f.pack(fill="both", expand=True)

        ttk.Label(f, text="iOS 6 Box", font=("Segoe UI", 22, "bold")).pack(anchor="w")
        ttk.Label(f, text="Прошивка внутри приложения. Нажмите «Активировать», чтобы запустить iOS.",
                  foreground="#555").pack(anchor="w", pady=(2, 14))

        self.info = tk.Text(f, height=8, width=72, wrap="word", relief="flat", bg="#f4f4f4")
        self.info.pack(fill="x")

        self.button = tk.Button(
            f, text="Активировать iOS", font=("Segoe UI", 16, "bold"),
            bg="#2d8cff", fg="white", activebackground="#1f6fd0",
            height=2, command=self.toggle,
        )
        self.button.pack(fill="x", pady=14)

        row = ttk.Frame(f)
        row.pack(fill="x")
        ttk.Button(row, text=" Выбрать IPSW ", command=self.choose_ipsw).pack(side="left")
        ttk.Button(row, text="Подготовить устройство", command=self.prepare).pack(side="left", padx=6)
        ttk.Button(row, text="Импорт образа", command=self.import_bundle).pack(side="left")
        ttk.Button(row, text="Cydia IPA", command=self.choose_cydia).pack(side="left", padx=6)
        ttk.Button(row, text="Обновить", command=self.refresh).pack(side="left")

        ttk.Label(f, text="Лог", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(14, 4))
        self.log = tk.Text(f, height=10, wrap="word", relief="sunken")
        self.log.pack(fill="both", expand=True)

    def say(self, msg: str) -> None:
        self.log.insert("end", msg + "\n")
        self.log.see("end")

    def refresh(self) -> None:
        self.info.delete("1.0", "end")
        active = self._active_entry()
        self.entry = active
        if not active:
            self.info.insert("end", "Прошивка не установлена.\nПоложите IPSW в папку firmware/ или нажмите «Выбрать IPSW».\n")
            self.button.configure(state="disabled", text="Прошивка не установлена")
            return
        bundle = device.bundle_dir(ROOT, active["id"])
        info = {
            "Оборудование": f"{active['machine']} ({active['product']})",
            "Прошивка": f"iOS {active['version']} ({active['build']})",
            "Статус": "подготовлено" if not device.DeviceBundle(bundle, active["machine"]).validate() else "требует подготовки",
            "Путь образа": str(bundle),
        }
        for k, v in info.items():
            self.info.insert("end", f"{k}: {v}\n")
        ready = not device.DeviceBundle(bundle, active["machine"]).validate()
        self.button.configure(state="normal" if ready else "disabled",
                              text="Активировать iOS" if ready else "Сначала подготовьте устройство")

    def _active_entry(self) -> dict[str, Any] | None:
        if ACTIVE.is_file():
            try:
                eid = json.loads(ACTIVE.read_text(encoding="utf-8")).get("entry")
                if e := catalog.by_id(eid or ""):
                    return e
            except Exception:
                pass
        for p in sorted(FIRMWARE.glob("*.ipsw")):
            if e := catalog.identify(p):
                return e
        return None

    def choose_ipsw(self) -> None:
        from tkinter import filedialog

        path = filedialog.askopenfilename(title="Выберите IPSW", filetypes=[("IPSW", "*.ipsw")])
        if not path:
            return
        e = catalog.identify(path)
        if not e:
            messagebox.showerror("iOS 6 Box", "Неизвестная прошивка: SHA-1 не совпадает ни с одной сборкой iOS 6 в каталоге.")
            return
        FIRMWARE.mkdir(exist_ok=True)
        ACTIVE.write_text(json.dumps({"ipsw": path, "entry": e["id"]}, indent=2), encoding="utf-8")
        self.say(f"Выбрана прошивка {e['id']}: {path}")
        self.refresh()

    def prepare(self) -> None:
        if not self.entry:
            messagebox.showinfo("iOS 6 Box", "Сначала выберите IPSW.")
            return
        data = json.loads(ACTIVE.read_text(encoding="utf-8")) if ACTIVE.is_file() else {}
        ipsw = data.get("ipsw")
        if not ipsw:
            messagebox.showinfo("iOS 6 Box", "В active.json нет пути к IPSW.")
            return
        try:
            result = device.prepare(ipsw, ROOT, entry_id=self.entry["id"])
            self.say(f"Подготовлено ({result.method}): {result.bundle.path}")
        except Exception as exc:
            messagebox.showerror("Подготовка не удалась", str(exc))
            self.say(f"Ошибка подготовки: {exc}")
        self.refresh()

    def import_bundle(self) -> None:
        from tkinter import filedialog

        if not self.entry:
            messagebox.showinfo("iOS 6 Box", "Сначала выберите IPSW.")
            return
        src = filedialog.askdirectory(title="Папка с подготовленным образом (kboot.bin, nand/, nor.bin)")
        if not src:
            return
        try:
            result = device.register_bundle(ROOT, self.entry["id"], src)
            self.say(f"Образ импортирован: {result.bundle.path}")
        except Exception as exc:
            messagebox.showerror("Импорт не удался", str(exc))
        self.refresh()

    def choose_cydia(self) -> None:
        from tkinter import filedialog

        if not self.entry:
            messagebox.showinfo("iOS 6 Box", "Сначала выберите IPSW.")
            return
        path = filedialog.askopenfilename(title="Выберите Cydia IPA", filetypes=[("IPA", "*.ipa")])
        if not path:
            return
        try:
            info = jailbreak.validate_ipa(path)
            bundle = device.bundle_dir(ROOT, self.entry["id"])
            plan = jailbreak.load_plan(bundle / "jailbreak.json") if (bundle / "jailbreak.json").is_file() \
                else jailbreak.make_plan(self.entry)
            plan.cydia_ipa = info["path"]
            jailbreak.write_plan(plan, bundle)
            self.say(f"Cydia подключена: {path} (bundle {info['bundle']})")
            self.say("После загрузки: " + jailbreak.install_cydia_command(plan))
        except Exception as exc:
            messagebox.showerror("Неверный IPA", str(exc))
        self.refresh()

    def toggle(self) -> None:
        if self.vm and self.vm.poll() is None:
            self.vm.stop()
            self.vm = None
            self.button.configure(text="Активировать iOS")
            self.say("iOS выключена.")
            return
        if not self.entry:
            return
        exe = qemu.find_qemu()
        if not exe:
            messagebox.showerror("iOS 6 Box", "qemu-system-arm не найден. См. docs/BUILD-QEMU-WINDOWS.md.")
            return
        bundle = device.DeviceBundle(
            device.bundle_dir(ROOT, self.entry["id"]), self.entry["machine"],
            ram_mib=self.entry["recipe"]["system_mib"],
        )
        plan_path = bundle.path / "jailbreak.json"
        if plan_path.is_file():
            self.plan = jailbreak.load_plan(plan_path)
        else:
            self.plan = jailbreak.make_plan(self.entry)
            jailbreak.write_plan(self.plan, bundle.path)
        cfg = qemu.QemuConfig(qemu=exe, device=bundle, plan=self.plan)
        try:
            self.vm = qemu.launch(cfg, background=True)
        except Exception as exc:
            messagebox.showerror("Запуск не удался", str(exc))
            self.say(f"Ошибка запуска: {exc}")
            return
        self.button.configure(text="Выключить iOS")
        self.say("iOS запускается… Окно экрана появится через несколько секунд.")
        self.say("Команда: " + cfg.command_line())
        self._poll()

    def _poll(self) -> None:
        if self.vm and (code := self.vm.poll()) is not None:
            self.vm = None
            self.button.configure(text="Активировать iOS")
            self.say(f"QEMU завершился с кодом {code}")
        else:
            self.root.after(1000, self._poll)


def main() -> None:
    FIRMWARE.mkdir(exist_ok=True)
    root = tk.Tk()
    App(root)
    root.mainloop()
