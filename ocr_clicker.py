import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
import pyautogui
import pytesseract
from pynput import mouse, keyboard
import threading
import time
import os
from PIL import Image, ImageTk

import json

# Konfiguracja ścieżki do Tesseract (jeśli nie jest w PATH)
# pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

RECORDED_DIR = "recorded"

class OCRClickerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("OCR Clicker Automation - Monolityczna Wersja")
        self.root.geometry("650x800") # Zwiększamy wysokość okna

        # Stan aplikacji
        self.stop_string = tk.StringVar()
        self.scan_region = None  # (left, top, width, height)
        self.click_sequence = []  # Lista krotek (x, y)
        self.intervals = []       # Lista milisekund po każdym kliknięciu
        self.recording_clicks = False
        self.is_automation_running = False
        self.stop_event = threading.Event()

        # Zmienne dla nowych trybów
        self.single_run_mode = tk.BooleanVar()
        self.record_delays_mode = tk.BooleanVar()
        self.last_click_time = None

        # Listenery pynput
        self.mouse_listener = None
        self.key_listener = None
        self.failsafe_listener = None

        self._ensure_recorded_dir()
        self._create_widgets()
        self._setup_failsafe()
        self._refresh_config_list()

    def _ensure_recorded_dir(self):
        if not os.path.exists(RECORDED_DIR):
            os.makedirs(RECORDED_DIR)

    def _setup_failsafe(self):
        # Globalny hotkey dla 'Z' (zatrzymanie wszystkiego)
        self.failsafe_listener = keyboard.GlobalHotKeys({
            'z': self._failsafe_stop,
            'Z': self._failsafe_stop
        })
        self.failsafe_listener.start()

    def _failsafe_stop(self):
        if self.is_automation_running:
            self.stop_event.set()
            self.root.after(0, lambda: self.status_var.set("ZATRZYMANO PRZEZ FAILSAFE (Z)!"))
            print("Failsafe triggered!")

    def _create_widgets(self):
        # 1. Konfiguracja Stop String
        frame_stop = tk.LabelFrame(self.root, text="1. Konfiguracja Stop String", padx=10, pady=10)
        frame_stop.pack(fill="x", padx=10, pady=5)
        
        tk.Label(frame_stop, text="Tekst do wyszukania:").pack(side="left")
        tk.Entry(frame_stop, textvariable=self.stop_string, width=40).pack(side="left", padx=10)

        # 2. Ustawianie zakresu skanowania
        frame_range = tk.LabelFrame(self.root, text="2. Obszar skanowania (OCR)", padx=10, pady=10)
        frame_range.pack(fill="x", padx=10, pady=5)
        
        self.btn_set_range = tk.Button(frame_range, text="Ustaw zakres (Set Range)", command=self._set_range)
        self.btn_set_range.pack(side="left")
        self.lbl_range = tk.Label(frame_range, text="Zakres nieustawiony", fg="red")
        self.lbl_range.pack(side="left", padx=10)

        # 3. Nagrywanie sekwencji kliknięć
        frame_clicks = tk.LabelFrame(self.root, text="3. Sekwencja kliknięć", padx=10, pady=10)
        frame_clicks.pack(fill="both", expand=True, padx=10, pady=5)

        self.btn_record = tk.Button(frame_clicks, text="Nagraj kliknięcia (Set Clickings)", command=self._start_click_recording)
        self.btn_record.pack(anchor="w")
        
        tk.Label(frame_clicks, text="Instrukcja: Kliknij przycisk, klikaj w miejsca ekranu. Wciśnij 'S' aby zakończyć.").pack(anchor="w", pady=2)

        # Tabela interwałów
        columns = ("Step", "Coordinates", "Interval (ms)")
        self.tree = ttk.Treeview(frame_clicks, columns=columns, show="headings", height=5) # Zmniejszona wysokość
        self.tree.heading("Step", text="#")
        self.tree.heading("Coordinates", text="X, Y")
        self.tree.heading("Interval (ms)", text="Pauza po (ms) [Edytuj]")
        
        self.tree.column("Step", width=30, anchor="center")
        self.tree.column("Coordinates", width=100, anchor="center")
        self.tree.column("Interval (ms)", width=120, anchor="center")
        
        self.tree.pack(fill="both", expand=True, pady=5)
        self.tree.bind("<Double-1>", self._on_interval_edit)

        # Nowa sekcja Trybów Pracy
        frame_modes = tk.LabelFrame(self.root, text="Tryby pracy", padx=10, pady=10)
        frame_modes.pack(fill="x", padx=10, pady=5)

        self.chk_single_run = tk.Checkbutton(frame_modes, text="Tryb pojedynczego uruchomienia (ignoruje OCR)", 
                                             variable=self.single_run_mode)
        self.chk_single_run.pack(anchor="w")

        self.chk_record_delays = tk.Checkbutton(frame_modes, text="Zapamiętuj opóźnienia podczas nagrywania",
                                                variable=self.record_delays_mode)
        self.chk_record_delays.pack(anchor="w")

        # 4. Zarządzanie Konfiguracją
        frame_config = tk.LabelFrame(self.root, text="4. Zapisane Konfiguracje", padx=10, pady=10)
        frame_config.pack(fill="x", padx=10, pady=5)

        self.config_listbox = tk.Listbox(frame_config, height=4)
        self.config_listbox.pack(side="left", fill="x", expand=True, padx=5)
        
        config_btn_frame = tk.Frame(frame_config)
        config_btn_frame.pack(side="left", padx=5)

        self.btn_load_config = tk.Button(config_btn_frame, text="Wczytaj", command=self._load_config)
        self.btn_load_config.pack(fill="x", pady=2)
        self.btn_save_config = tk.Button(config_btn_frame, text="Zapisz", command=self._save_config)
        self.btn_save_config.pack(fill="x", pady=2)
        self.btn_delete_config = tk.Button(config_btn_frame, text="Usuń", command=self._delete_config)
        self.btn_delete_config.pack(fill="x", pady=2)

        # 5. Przyciski sterowania
        frame_controls = tk.Frame(self.root, padx=10, pady=10)
        frame_controls.pack(fill="x", padx=10, pady=5)

        self.btn_start = tk.Button(frame_controls, text="START (Automatyzacja)", command=self._start_automation, 
                                   bg="#4CAF50", fg="white", font=("Arial", 12, "bold"))
        self.btn_start.pack(side="left", expand=True, fill="x", padx=5)
        
        self.btn_stop = tk.Button(frame_controls, text="STOP", command=lambda: self.stop_event.set(), 
                                  bg="#f44336", fg="white", font=("Arial", 12, "bold"), state="disabled")
        self.btn_stop.pack(side="left", expand=True, fill="x", padx=5)

        # Status Bar
        self.status_var = tk.StringVar(value="Gotowy. Failsafe: wciśnij 'Z' aby zatrzymać.")
        status_bar = tk.Label(self.root, textvariable=self.status_var, bd=1, relief=tk.SUNKEN, anchor="w", padx=5)
        status_bar.pack(side="bottom", fill="x")

    # --- ZARZĄDZANIE KONFIGURACJĄ ---
    def _refresh_config_list(self):
        self.config_listbox.delete(0, tk.END)
        try:
            files = [f for f in os.listdir(RECORDED_DIR) if f.endswith(".json")]
            for file in sorted(files):
                self.config_listbox.insert(tk.END, file.replace(".json", ""))
        except FileNotFoundError:
            pass # Folder jeszcze nie istnieje

    def _save_config(self):
        name = simpledialog.askstring("Zapisz Konfigurację", "Podaj nazwę dla tej konfiguracji:")
        if not name or not name.strip():
            messagebox.showwarning("Błąd", "Nazwa nie może być pusta.")
            return

        config_data = {
            "stop_string": self.stop_string.get(),
            "scan_region": self.scan_region,
            "click_sequence": self.click_sequence,
            "intervals": self.intervals,
            "single_run_mode": self.single_run_mode.get(),
            "record_delays_mode": self.record_delays_mode.get()
        }

        filepath = os.path.join(RECORDED_DIR, f"{name}.json")
        try:
            with open(filepath, 'w') as f:
                json.dump(config_data, f, indent=4)
            messagebox.showinfo("Sukces", f"Konfiguracja '{name}' została zapisana.")
            self._refresh_config_list()
        except Exception as e:
            messagebox.showerror("Błąd Zapisu", f"Nie udało się zapisać pliku:\n{e}")

    def _load_config(self):
        selected_indices = self.config_listbox.curselection()
        if not selected_indices:
            messagebox.showwarning("Błąd", "Wybierz konfigurację z listy, aby ją wczytać.")
            return
        
        name = self.config_listbox.get(selected_indices[0])
        filepath = os.path.join(RECORDED_DIR, f"{name}.json")

        try:
            with open(filepath, 'r') as f:
                config_data = json.load(f)
            
            # Wczytaj dane do aplikacji
            self.stop_string.set(config_data.get("stop_string", ""))
            self.scan_region = config_data.get("scan_region")
            self.click_sequence = config_data.get("click_sequence", [])
            self.intervals = config_data.get("intervals", [])
            self.single_run_mode.set(config_data.get("single_run_mode", False))
            self.record_delays_mode.set(config_data.get("record_delays_mode", False))

            # Zaktualizuj UI
            if self.scan_region:
                self.lbl_range.config(text=f"Obszar: ({self.scan_region[0]},{self.scan_region[1]}) {self.scan_region[2]}x{self.scan_region[3]}px", fg="green")
            else:
                self.lbl_range.config(text="Zakres nieustawiony", fg="red")
            
            self._update_tree()
            self.status_var.set(f"Wczytano konfigurację: {name}")

        except Exception as e:
            messagebox.showerror("Błąd Odczytu", f"Nie udało się wczytać pliku:\n{e}")

    def _delete_config(self):
        selected_indices = self.config_listbox.curselection()
        if not selected_indices:
            messagebox.showwarning("Błąd", "Wybierz konfigurację z listy, aby ją usunąć.")
            return

        name = self.config_listbox.get(selected_indices[0])
        if not messagebox.askyesno("Potwierdzenie", f"Czy na pewno chcesz usunąć konfigurację '{name}'?"):
            return

        filepath = os.path.join(RECORDED_DIR, f"{name}.json")
        try:
            os.remove(filepath)
            self._refresh_config_list()
            self.status_var.set(f"Usunięto konfigurację: {name}")
        except Exception as e:
            messagebox.showerror("Błąd Usuwania", f"Nie udało się usunąć pliku:\n{e}")

    # --- FUNKCJE OBSZARU SKANOWANIA ---
    def _set_range(self):
        self.root.withdraw()  # Ukryj główne okno
        self.overlay = tk.Toplevel()
        self.overlay.attributes('-fullscreen', True)
        self.overlay.attributes('-alpha', 0.3)
        self.overlay.attributes('-topmost', True)
        self.overlay.config(cursor="cross")
        
        self.canvas = tk.Canvas(self.overlay, cursor="cross", bg="grey")
        self.canvas.pack(fill="both", expand=True)
        
        self.start_x = None
        self.start_y = None
        self.rect = None

        self.canvas.bind("<ButtonPress-1>", self._on_range_press)
        self.canvas.bind("<B1-Motion>", self._on_range_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_range_release)
        self.overlay.bind("<Escape>", lambda e: self._close_overlay())

    def _on_range_press(self, event):
        self.start_x = event.x
        self.start_y = event.y
        self.rect = self.canvas.create_rectangle(self.start_x, self.start_y, 1, 1, outline='red', width=2)

    def _on_range_drag(self, event):
        cur_x, cur_y = (event.x, event.y)
        self.canvas.coords(self.rect, self.start_x, self.start_y, cur_x, cur_y)

    def _on_range_release(self, event):
        end_x, end_y = (event.x, event.y)
        left = min(self.start_x, end_x)
        top = min(self.start_y, end_y)
        width = abs(self.start_x - end_x)
        height = abs(self.start_y - end_y)
        
        if width > 5 and height > 5:
            self.scan_region = (left, top, width, height)
            self.lbl_range.config(text=f"Obszar: ({left},{top}) {width}x{height}px", fg="green")
        
        self._close_overlay()

    def _close_overlay(self):
        self.overlay.destroy()
        self.root.deiconify()

    # --- NAGRYWANIE KLIKNIĘĆ ---
    def _start_click_recording(self):
        self.click_sequence = []
        self.intervals = []
        self.recording_clicks = True
        self.btn_record.config(state="disabled", text="Nagrywanie... (Wciśnij 'S' aby stop)")
        self.status_var.set("NAGRYWANIE... Klikaj LPM w wybrane miejsca. Wciśnij 'S' na klawiaturze, aby zakończyć.")
        
        self.last_click_time = time.time()

        # Tabela
        self.tree.delete(*self.tree.get_children())

        # Start listenerów
        self.mouse_listener = mouse.Listener(on_click=self._on_record_click)
        self.mouse_listener.start()
        
        self.key_listener = keyboard.Listener(on_press=self._on_record_key)
        self.key_listener.start()

    def _on_record_click(self, x, y, button, pressed):
        if pressed and self.recording_clicks and button == mouse.Button.left:
            self.click_sequence.append((x, y))
            
            current_time = time.time()
            if self.record_delays_mode.get() and self.last_click_time:
                delay = int((current_time - self.last_click_time) * 1000)
                self.intervals.append(delay)
            else:
                self.intervals.append(1000) # Domyślnie 1 sekunda
            
            self.last_click_time = current_time
            self.root.after(0, self._update_tree)

    def _on_record_key(self, key):
        try:
            if hasattr(key, 'char') and (key.char == 's' or key.char == 'S'):
                self._stop_recording()
                return False # Zatrzymaj listener klawiatury
        except AttributeError:
            pass

    def _stop_recording(self):
        self.recording_clicks = False
        if self.mouse_listener:
            self.mouse_listener.stop()
        
        self.root.after(0, self._finalize_recording_ui)

    def _finalize_recording_ui(self):
        self.btn_record.config(state="normal", text="Nagraj kliknięcia (Set Clickings)")
        self.status_var.set(f"Zapisano {len(self.click_sequence)} kliknięć. Możesz edytować interwały w tabeli.")

    def _update_tree(self):
        self.tree.delete(*self.tree.get_children())
        for i, (coord, interval) in enumerate(zip(self.click_sequence, self.intervals)):
            self.tree.insert("", "end", iid=i, values=(i+1, f"{coord[0]}, {coord[1]}", interval))

    def _on_interval_edit(self, event):
        selected = self.tree.selection()
        if not selected: return
        item = selected[0]
        idx = int(item)
        
        new_val = simpledialog.askinteger("Edytuj Interwał", f"Podaj czas oczekiwania (ms) po kliknięciu #{idx+1}:", 
                                          initialvalue=self.intervals[idx], minvalue=0)
        if new_val is not None:
            self.intervals[idx] = new_val
            self._update_tree()

    # --- AUTOMATYZACJA ---
    def _start_automation(self):
        if not self.stop_string.get().strip():
            messagebox.showerror("Błąd", "Podaj tekst do wyszukania (Stop String)!")
            return
        if not self.scan_region:
            messagebox.showerror("Błąd", "Ustaw zakres skanowania!")
            return
        if not self.click_sequence:
            messagebox.showerror("Błąd", "Nagraj sekwencję kliknięć!")
            return

        self.is_automation_running = True
        self.stop_event.clear()
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.status_var.set("Automatyzacja uruchomiona... Wciśnij 'Z' aby przerwać.")
        
        threading.Thread(target=self._automation_loop, daemon=True).start()

    def _automation_loop(self):
        target_text = self.stop_string.get().lower()
        
        while not self.stop_event.is_set():
            # 1. Wykonaj sekwencję kliknięć
            for i, (x, y) in enumerate(self.click_sequence):
                if self.stop_event.is_set(): break
                pyautogui.click(x, y)
                # Czekaj zdefiniowany czas (lub do przerwania)
                time_to_wait = self.intervals[i] / 1000.0
                if self.stop_event.wait(timeout=time_to_wait):
                    break
            
            if self.stop_event.is_set() or self.single_run_mode.get():
                break

            # 2. Sprawdź OCR
            try:
                screenshot = pyautogui.screenshot(region=self.scan_region)
                text = pytesseract.image_to_string(screenshot)
                if target_text in text.lower():
                    self.root.after(0, lambda t=text: self._on_automation_complete(f"ZNALEZIONO: {t.strip()}"))
                    break
            except Exception as e:
                print(f"OCR Error: {e}")
            
            # Mała pauza przed kolejną pętlą
            if self.stop_event.wait(timeout=0.5):
                break

        self.is_automation_running = False
        self.root.after(0, self._reset_ui_after_automation)

    def _on_automation_complete(self, msg):
        messagebox.showinfo("Koniec", msg)
        self.status_var.set(msg)

    def _reset_ui_after_automation(self):
        self.btn_start.config(state="normal")
        self.btn_stop.config(state="disabled")
        if not "ZNALEZIONO" in self.status_var.get():
            self.status_var.set("Automatyzacja zatrzymana.")

if __name__ == "__main__":
    # Obsługa DPI na Windows
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except:
        pass

    root = tk.Tk()
    app = OCRClickerApp(root)
    root.mainloop()
