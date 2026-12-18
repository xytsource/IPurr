import argparse
import sys
from pathlib import Path
import traceback
import tkinter as tk
from tkinter import messagebox

from ipurr.i18n import tr
from ipurr.model import Record, State, ValidationError
from ipurr.storage import DPAPI, InstanceLock, RecoveryRequired, StorageError, Vault, app_folder, read_settings
from ipurr.ui import App
from ipurr.window import enable_dpi


def demo_state():
    state = State.empty()
    group = state.groups[0].id
    state = state.rename_group(group, "Grupo A")
    state, _ = state.add_group("Grupo B")
    state, _ = state.add_group("Grupo C")
    return state.upsert(Record.create(group, "Ejemplo", "192.0.2.10", 80, "http", "Acceso web"))


def startup_test(report):
    root = None
    app = None
    problems = []
    result = 1

    def callback_error(exc_type, exc, tb):
        problems.append("".join(traceback.format_exception(exc_type, exc, tb)))

    try:
        enable_dpi()
        root = tk.Tk()
        root.withdraw()
        root.report_callback_exception = callback_error
        app = App(root, demo_state(), lambda state: None, demo=True)
        root.update()
        if len(app.tree.get_children()) != 1 or not root.winfo_viewable():
            raise RuntimeError("Initial demo table or window is unavailable")
        port_width = int(app.tree.column("port", "width"))
        if port_width < app.fonts["heading"].measure(app.t("port")) + app.px(20):
            raise RuntimeError("Spanish port heading is clipped")
        if not app.footer.winfo_ismapped() or app.footer.winfo_rooty() + app.footer.winfo_height() > root.winfo_rooty() + root.winfo_height() + 1:
            raise RuntimeError("Footer is clipped")
        if sys.platform == "win32":
            def fail_window(error):
                raise RuntimeError(str(error))
            app.show_error = fail_window
            if not app.custom_chrome or not app.resize_grip.winfo_ismapped():
                raise RuntimeError("Custom window controls are unavailable")
            original = app.window_rect()
            app.toggle_maximize()
            root.update()
            if not app.maximized or app.window_rect() != (app.workarea()[0], app.workarea()[1],
                    app.workarea()[2] - app.workarea()[0], app.workarea()[3] - app.workarea()[1]):
                raise RuntimeError("Maximize did not fit the monitor work area")
            app.toggle_maximize()
            root.update()
            if app.maximized or app.window_rect() != original:
                raise RuntimeError("Window did not restore its original rectangle")
        app.toggle_theme()
        root.update()
        if app.theme != "dark":
            raise RuntimeError("Theme toggle failed")
        app.change_language("en")
        root.update()
        if app.tree.heading("name")["text"] != "Name" or len(app.tree.get_children()) != 1:
            raise RuntimeError("Table failed to rebuild in English")
        if int(app.tree.column("port", "width")) < app.fonts["heading"].measure(app.t("port")) + app.px(20):
            raise RuntimeError("English port heading is clipped")
        app.cat_click()
        line = app.humor.line
        if line is None:
            raise RuntimeError("Mascot click did not select a comment")
        app.render_speech(line)
        root.update()
        if not app.speech.winfo_ismapped() or app.speech.cget("text") != line.en:
            raise RuntimeError("Mascot comment was not shown in English")
        app.change_language("es")
        app.render_speech(line)
        root.update()
        if app.speech.cget("text") != line.es:
            raise RuntimeError("Mascot comment did not switch to Spanish")
        if app.speech.winfo_rooty() + app.speech.winfo_height() > app.cat_label.winfo_rooty():
            raise RuntimeError("Mascot speech overlaps the cat")
        app.toggle_humor()
        root.update()
        if app.speech.winfo_ismapped() or app.humor.enabled:
            raise RuntimeError("Mascot comments could not be muted")
        if problems:
            raise RuntimeError("A Tk callback failed")
        result = 0
    except Exception:
        problems.append(traceback.format_exc())
    finally:
        try:
            if app is not None and not app.closing:
                app.close()
            elif root is not None and root.winfo_exists():
                root.destroy()
        except Exception:
            problems.append(traceback.format_exc())
            result = 1
    if problems:
        result = 1
    Path(report).write_text(("PASS\n" if result == 0 else "FAIL\n" + "\n".join(problems)), encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(prog="IPurr")
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--self-test", metavar="REPORT")
    args = parser.parse_args()
    if args.self_test:
        return startup_test(args.self_test)
    enable_dpi()
    root = tk.Tk()
    root.withdraw()
    lock = None
    lang = "es"
    try:
        if args.demo:
            App(root, demo_state(), lambda state: None, demo=True)
        else:
            folder = app_folder()
            lock = InstanceLock(folder)
            lock.acquire()
            settings = read_settings(folder)
            lang = settings.get("lang") if settings.get("lang") in ("es", "en") else "es"
            vault = Vault(folder, DPAPI())
            try:
                state = vault.load()
            except RecoveryRequired as error:
                if not messagebox.askyesno("IPurr", tr(lang, "restore_prompt"), parent=root):
                    return
                vault.restore(error.backup)
                state = error.backup
            App(root, state, vault.save, folder, settings)
        root.mainloop()
    except (StorageError, ValidationError, OSError) as error:
        key = str(error) if isinstance(error, (StorageError, ValidationError)) else "storage_error"
        messagebox.showerror("IPurr", tr(lang, key), parent=root)
    finally:
        try:
            if root.winfo_exists():
                root.destroy()
        except tk.TclError:
            pass
        if lock:
            lock.close()


if __name__ == "__main__":
    sys.exit(main())


SIGNATURE = "BY XYTSOURCE"
