import customtkinter as ctk
from PIL import Image, ImageTk


class Snackbar:
    def __init__(self, master):
        self.master = master
        self.frame = ctk.CTkFrame(master, corner_radius=12, height=48)
        self.frame.configure(fg_color=("#1E293B", "#1E293B"))
        self.label = ctk.CTkLabel(
            self.frame, text="", font=ctk.CTkFont(size=13, weight="bold"),
            text_color=("#F8FAFC", "#F8FAFC")
        )
        self.label.pack(side="left", padx=24, pady=10)
        self.icon_label = ctk.CTkLabel(
            self.frame, text="", font=ctk.CTkFont(size=16),
            text_color=("#F8FAFC", "#F8FAFC")
        )
        self.icon_label.pack(side="left", padx=(16, 0))
        self._timer = None
        self._hiding = False

        self.frame.place(relx=0.5, rely=1.05, anchor="s")
        self.frame.lift()

    def show(self, message: str, duration: int = 3200, success: bool = True):
        if self._timer:
            self.master.after_cancel(self._timer)
            self._timer = None

        icon = "\u2714\ufe0f" if success else "\u274c"
        color = "#059669" if success else "#DC2626"

        self.icon_label.configure(text=icon)
        self.label.configure(text=message)
        self.frame.configure(fg_color=color)

        self.frame.place(relx=0.5, rely=1.05, anchor="s")
        self.frame.lift()
        self.frame.update_idletasks()

        self._animate_in(0.0)

        self._timer = self.master.after(duration, self.hide)

    def _animate_in(self, step: float):
        if step >= 1.0:
            return
        rely = 1.05 - (0.12 * step)
        self.frame.place(relx=0.5, rely=rely, anchor="s")
        if step < 1.0:
            self.master.after(12, lambda: self._animate_in(min(step + 0.08, 1.0)))

    def hide(self):
        if self._hiding:
            return
        self._hiding = True
        self._animate_out(1.0)

    def _animate_out(self, step: float):
        if step <= 0.0:
            self.frame.place_forget()
            self._timer = None
            self._hiding = False
            return
        rely = 1.05 - (0.12 * step)
        self.frame.place(relx=0.5, rely=rely, anchor="s")
        if step > 0.0:
            self.master.after(12, lambda: self._animate_out(max(step - 0.08, 0.0)))


class Card(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        kwargs.setdefault("corner_radius", 16)
        kwargs.setdefault("border_width", 1)
        kwargs.setdefault("border_color", ("#E2E8F0", "#1E2D4A"))
        kwargs.setdefault("fg_color", ("#FFFFFF", "#131C31"))
        super().__init__(master, **kwargs)
