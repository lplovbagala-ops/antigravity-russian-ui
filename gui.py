"""One-button Russian localization installer for Antigravity Hub on Windows."""

import argparse
import ctypes
import json
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk

import install


APP_VERSION = '1.0.0'


class InstallerWindow:
    def __init__(self, root, restore=False):
        self.root = root
        self.restore = restore
        self.events = queue.Queue()
        self.busy = False
        self.ready = False
        root.title('Antigravity — русский интерфейс')
        root.geometry('580x420')
        root.minsize(540, 420)
        root.configure(bg='#f4f6fb')
        root.protocol('WM_DELETE_WINDOW', self.close)

        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('Main.TFrame', background='#f4f6fb')
        style.configure('Title.TLabel', background='#f4f6fb', foreground='#16233b',
                        font=('Segoe UI Semibold', 23))
        style.configure('Text.TLabel', background='#f4f6fb', foreground='#526078',
                        font=('Segoe UI', 11))
        style.configure('Status.TLabel', background='#f4f6fb', foreground='#263b59',
                        font=('Segoe UI', 10))
        style.configure('Primary.TButton', font=('Segoe UI Semibold', 14), padding=(28, 16),
                        background='#245cbd', foreground='white', borderwidth=0)
        style.map('Primary.TButton', background=[('disabled', '#d2dae8'), ('active', '#174898')],
                  foreground=[('disabled', '#68768c')])
        style.configure('Route.Horizontal.TProgressbar', background='#245cbd',
                        troughcolor='#e5eaf2', borderwidth=0)
        frame = ttk.Frame(root, padding=(30, 25), style='Main.TFrame')
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(3, weight=1)
        ttk.Label(frame, text='Antigravity по-русски', style='Title.TLabel').grid(
            row=0, column=0, sticky='w')
        ttk.Label(frame, text=f'Для Windows · Hub {install.SUPPORTED_VERSION}',
                  style='Text.TLabel').grid(row=1, column=0, sticky='w', pady=(6, 0))
        self.path_text = tk.StringVar(value='Проверяю установленное приложение…')
        ttk.Label(frame, textvariable=self.path_text, wraplength=500, style='Status.TLabel').grid(
            row=2, column=0, sticky='w', pady=(17, 0))
        self.button = ttk.Button(frame, text='Восстановить' if restore else 'Русифицировать',
                                 style='Primary.TButton', command=self.apply, state='disabled')
        self.button.grid(row=3, column=0, pady=(20, 15))
        self.progress = ttk.Progressbar(frame, mode='indeterminate', style='Route.Horizontal.TProgressbar')
        self.progress.grid(row=4, column=0, sticky='ew')
        self.status = tk.StringVar(value='')
        self.status_label = ttk.Label(frame, textvariable=self.status, wraplength=500,
                                      justify='left', style='Status.TLabel')
        self.status_label.grid(row=5, column=0, sticky='w', pady=(12, 0))
        ttk.Label(frame, text='Резервная копия исходного интерфейса сохраняется автоматически.',
                  wraplength=500, style='Status.TLabel').grid(row=6, column=0, sticky='w', pady=(12, 0))
        self.start_worker('inspect', install.get_info)
        root.after(100, self.poll)

    def start_worker(self, operation, function):
        self.busy = True
        self.button.state(['disabled'])
        self.progress.start(12)

        def work():
            try:
                self.events.put((operation, function(), None))
            except PermissionError:
                self.events.put((operation, None, 'Нет доступа к файлам. Запустите установщик от имени администратора.'))
            except FileNotFoundError:
                self.events.put((operation, None, 'Файл приложения или резервной копии не найден.'))
            except Exception as error:
                self.events.put((operation, None, str(error)))

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        try:
            operation, result, error = self.events.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            self.progress.stop()
            if operation == 'inspect':
                self.ready = error is None
                if self.ready:
                    self.path_text.set(f"Найден Antigravity Hub {result['version']}")
                    if self.restore:
                        self.status.set('Закройте Antigravity и нажмите «Восстановить».')
                    elif result['installed']:
                        self.status.set('Закройте Antigravity перед установкой.\n'
                                        'Существующий перевод будет обновлён.')
                    else:
                        self.status.set('Закройте Antigravity и нажмите «Русифицировать».')
                else:
                    self.path_text.set('Приложение не готово к установке перевода.')
            if error:
                self.status_label.configure(foreground='#a33636')
                self.status.set(error)
            elif operation != 'inspect':
                self.status_label.configure(foreground='#19734e')
                self.status.set(result)
            if self.ready:
                self.button.state(['!disabled'])
        self.root.after(100, self.poll)

    def apply(self):
        if self.busy or not self.ready:
            return
        self.status_label.configure(foreground='#263b59')
        self.status.set('Восстанавливаю исходный интерфейс…' if self.restore else
                        'Готовлю перевод и проверяю резервную копию…')
        self.start_worker('apply', install.restore_patch if self.restore else install.install_patch)

    def close(self):
        if self.busy:
            self.status.set('Дождитесь завершения операции.')
            return
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--restore', action='store_true', help='Show the one-button restore mode.')
    parser.add_argument('--smoke-report', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if sys.platform == 'win32':
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('AntigravityRussianUI.Installer')
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except OSError:
            pass
    root = tk.Tk()
    window = InstallerWindow(root, args.restore)
    if args.smoke_report:
        def report():
            if window.busy:
                root.after(100, report)
                return
            args.smoke_report.write_text(json.dumps({
                'version': APP_VERSION, 'title': root.title(), 'button': window.button.cget('text'),
                'button_count': sum(isinstance(w, ttk.Button) for w in window.button.master.winfo_children()),
                'ready': window.ready, 'status': window.status.get(), 'frozen': bool(getattr(sys, 'frozen', False)),
                'resources_ok': all((install.HERE / name).is_file() for name in
                                    ['ru.json', 'overrides.json', 'renderer.js', 'native.js'])
            }, ensure_ascii=False), encoding='utf-8')
            root.destroy()
        root.after(100, report)
    root.mainloop()


if __name__ == '__main__':
    main()
