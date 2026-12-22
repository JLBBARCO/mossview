#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MossView GUI - Interface Gráfica Interativa para Análise e Visualização Mössbauer.
Compatível com NORMOS DOS (WDIST/MBPLOT) usando núcleo puro-Python.
"""

import sys
import tempfile
import threading
import webbrowser
from pathlib import Path
from typing import Optional

# Suporte a execução direta do script (ex: python core-app/gui.py)
if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from __init__ import __version__
    from i18n import t
    from logger import get_logger
    from updater import (
        apply_update,
        download_update_asset,
        find_latest_update,
        is_prerelease_version,
        select_windows_asset,
    )
    from lib import (
        ProcessedSpectrum,
        analyze_and_process,
        find_matching_plt,
        format_res_report,
        get_downloads_dir,
        is_protected_install_dir,
        open_files_dialog_native,
        open_in_system_file_manager,
        open_single_file_dialog_native,
        pair_mos_and_job,
        plot_spectrum,
        save_text_with_fallback,
    )
else:
    from . import __version__
    from .i18n import t
    from .logger import get_logger
    from .updater import (
        apply_update,
        download_update_asset,
        find_latest_update,
        is_prerelease_version,
        select_windows_asset,
    )
    from .lib import (
        ProcessedSpectrum,
        analyze_and_process,
        find_matching_plt,
        format_res_report,
        get_downloads_dir,
        is_protected_install_dir,
        open_files_dialog_native,
        open_in_system_file_manager,
        open_single_file_dialog_native,
        pair_mos_and_job,
        plot_spectrum,
        save_text_with_fallback,
    )

logger = get_logger(__name__)

import tkinter as tk
from tkinter import filedialog, messagebox

# Tentativa de inicialização com CustomTkinter para visual moderno
try:
    import customtkinter as ctk

    HAS_CUSTOMTKINTER = True
except ImportError:
    HAS_CUSTOMTKINTER = False
    import tkinter as ctk
    from tkinter import font as tkfont

    class _TkCompatFrame(tk.Frame):
        def __init__(self, master=None, **kwargs):
            if "border_width" in kwargs:
                kwargs["borderwidth"] = kwargs.pop("border_width")
            for name in ("corner_radius", "border_color", "fg_color", "hover_color"):
                kwargs.pop(name, None)
            super().__init__(master, **kwargs)

    class _TkCompatLabel(tk.Label):
        def __init__(self, master=None, **kwargs):
            if "text_color" in kwargs:
                kwargs["fg"] = kwargs.pop("text_color")
            kwargs.pop("fg_color", None)
            kwargs.pop("corner_radius", None)
            super().__init__(master, **kwargs)

    class _TkCompatButton(tk.Button):
        def __init__(self, master=None, **kwargs):
            if "fg_color" in kwargs:
                kwargs["bg"] = kwargs.pop("fg_color")
            kwargs.pop("hover_color", None)
            kwargs.pop("corner_radius", None)
            super().__init__(master, **kwargs)

    class _TkCompatCheckBox(tk.Checkbutton):
        def __init__(self, master=None, **kwargs):
            if "text_color" in kwargs:
                kwargs["fg"] = kwargs.pop("text_color")
            if "fg_color" in kwargs:
                kwargs["selectcolor"] = kwargs.pop("fg_color")
            kwargs.pop("hover_color", None)
            kwargs.pop("corner_radius", None)
            super().__init__(master, **kwargs)

    class _TkCompatTextbox(tk.Text):
        def __init__(self, master=None, **kwargs):
            kwargs.pop("corner_radius", None)
            kwargs.pop("fg_color", None)
            kwargs.pop("text_color", None)
            super().__init__(master, **kwargs)

    class _TkCompatOptionMenu(tk.OptionMenu):
        def __init__(self, master, variable, *values, command=None, **kwargs):
            kwargs.pop("corner_radius", None)
            kwargs.pop("fg_color", None)
            kwargs.pop("button_color", None)
            kwargs.pop("button_hover_color", None)
            super().__init__(master, variable, *values, command=command, **kwargs)

    class _TkCompatTabview(tk.Frame):
        def __init__(self, master=None, **kwargs):
            super().__init__(master, **kwargs)
            self._tabs = {}
            self._active_tab = None

        def add(self, name):
            frame = tk.Frame(self)
            self._tabs[name] = frame
            if self._active_tab is None:
                self._active_tab = name
                frame.pack(fill="both", expand=True)
            return frame

        def set(self, name):
            if name not in self._tabs:
                return
            if self._active_tab is not None:
                self._tabs[self._active_tab].pack_forget()
            self._active_tab = name
            self._tabs[name].pack(fill="both", expand=True)

        def get(self):
            return self._active_tab

    class _TkCompat:
        CTk = tk.Tk
        CTkFrame = _TkCompatFrame
        CTkScrollableFrame = _TkCompatFrame
        CTkLabel = _TkCompatLabel
        CTkButton = _TkCompatButton
        CTkCheckBox = _TkCompatCheckBox
        CTkTextbox = _TkCompatTextbox
        CTkOptionMenu = _TkCompatOptionMenu
        CTkTabview = _TkCompatTabview
        CTkFont = tkfont.Font

    ctk = _TkCompat()

# Tentativa de suporte nativo a Drag and Drop via TkinterDnD2
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES

    HAS_DND = True
except ImportError:
    HAS_DND = False
    DND_FILES = None

# Matplotlib embedding
import matplotlib

matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk

# Definição da classe base com suporte a Drag & Drop
if HAS_CUSTOMTKINTER:
    if HAS_DND:

        class BaseAppWindow(ctk.CTk, TkinterDnD.DnDWrapper):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                try:
                    self.TkdndVersion = TkinterDnD._require(self)
                except Exception:
                    pass

    else:

        class BaseAppWindow(ctk.CTk):
            pass

else:
    if HAS_DND:

        class BaseAppWindow(tk.Tk, TkinterDnD.DnDWrapper):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                try:
                    self.TkdndVersion = TkinterDnD._require(self)
                except Exception:
                    pass

    else:

        class BaseAppWindow(tk.Tk):
            pass


class MossViewGUI(BaseAppWindow):
    """
    Janela Principal do MossView GUI.
    Preserva o layout CustomTkinter e exige seleção explícita de .MOS e .JOB.
    """

    def __init__(self, initial_mos: Optional[str] = None, initial_job: Optional[str] = None):
        super().__init__()

        self.title(t("window_title"))
        self.geometry("1240x820")
        self.minsize(980, 680)

        self.logo_image = None
        self.window_icon_image = None
        self._load_brand_images()
        self._set_window_icon()

        if HAS_CUSTOMTKINTER:
            ctk.set_appearance_mode("Dark")
            ctk.set_default_color_theme("blue")

        # Estado da Aplicação
        self.mos_path: Optional[Path] = None
        self.job_path: Optional[Path] = None
        self.processed: Optional[ProcessedSpectrum] = None
        self.show_corrected: bool = False
        self.fig: Optional[plt.Figure] = None
        self.canvas: Optional[FigureCanvasTkAgg] = None
        self.toolbar: Optional[NavigationToolbar2Tk] = None
        self._job_original_text: str = ""
        self._job_dirty: bool = False

        # Constrói a interface
        self._build_layout()
        self.bind("<Control-s>", self._on_ctrl_s)
        self.bind("<Control-S>", self._on_ctrl_s)
        self._bind_tab_shortcuts(self)
        # self.after(1500, self._check_for_updates)

        # Carrega arquivos iniciais apenas se ambos forem explicitamente fornecidos
        if initial_mos and initial_job:
            self.load_files(Path(initial_mos), Path(initial_job))

    def _check_for_updates(self):
        version = __version__
        channel = "Beta" if is_prerelease_version(version) else "Estável"
        logger.info("GUI iniciada: versão=%s, canal=%s", version, channel)

        def check():
            try:
                update = find_latest_update(version)
            except (OSError, ValueError, KeyError, TypeError) as error:
                logger.exception("Falha ao verificar atualizações no GitHub")
                self.after(
                    0, lambda err=error: self._log(t("log_update_check_error", error=err))
                )
                return
            if update:
                self.after(0, lambda u=update, v=version: self._prompt_update(u, v))

        threading.Thread(target=check, daemon=True).start()

    def _prompt_update(self, update: dict, current_version: str):
        channel = (
            t("update_channel_beta")
            if update.get("prerelease")
            else t("update_channel_stable")
        )
        title = t(
            "update_available_title_beta"
            if update.get("prerelease")
            else "update_available_title_stable"
        )
        if not messagebox.askyesno(
            title,
            t(
                "update_available_message",
                current_version=current_version,
                new_version=update["version"],
                channel=channel,
            ),
            parent=self,
        ):
            logger.info("Atualização %s recusada pelo usuário", update["version"])
            return

        if not getattr(sys, "frozen", False):
            logger.warning(
                "Atualização %s encontrada em modo de desenvolvimento; instalador não será executado",
                update["version"],
            )
            return

        asset = select_windows_asset(update.get("assets", []))
        if asset is None:
            logger.warning("Instalador Windows não encontrado na release %s", update["version"])
            webbrowser.open(update["url"])
            return

        logger.info("Atualização %s confirmada pelo usuário", update["version"])
        self._open_update_window(update, asset)

    def _open_update_window(self, update: dict, asset: dict):
        """Fecha a janela principal e exibe janela dedicada de progresso da atualização."""
        self.withdraw()

        if HAS_CUSTOMTKINTER:
            win = ctk.CTkToplevel(self)
            win.geometry("460x180")
            win.resizable(False, False)
            win.title(t("update_window_title"))
            frame = ctk.CTkFrame(win, fg_color="transparent")
            frame.pack(fill="both", expand=True, padx=24, pady=24)
            title_lbl = ctk.CTkLabel(
                frame,
                text=f"MossView {update['version']}",
                font=ctk.CTkFont(size=16, weight="bold"),
            )
            title_lbl.pack(anchor="w", pady=(0, 8))
            status_lbl = ctk.CTkLabel(frame, text=t("update_status_downloading"))
            status_lbl.pack(anchor="w", pady=(0, 12))
            progress = ctk.CTkProgressBar(frame, width=410)
            progress.pack(fill="x")
            progress.set(0)
        else:
            from tkinter import ttk

            win = tk.Toplevel(self)
            win.geometry("460x180")
            win.resizable(False, False)
            win.title(t("update_window_title"))
            frame = tk.Frame(win)
            frame.pack(fill="both", expand=True, padx=24, pady=24)
            title_lbl = tk.Label(
                frame, text=f"MossView {update['version']}", font=("Segoe UI", 12, "bold")
            )
            title_lbl.pack(anchor="w", pady=(0, 8))
            status_lbl = tk.Label(frame, text=t("update_status_downloading"))
            status_lbl.pack(anchor="w", pady=(0, 12))
            progress = ttk.Progressbar(frame, mode="determinate", maximum=100)
            progress.pack(fill="x")

        def set_status(text: str, ratio: Optional[float] = None):
            def _apply():
                if not win.winfo_exists():
                    return
                if HAS_CUSTOMTKINTER:
                    status_lbl.configure(text=text)
                    if ratio is not None:
                        progress.set(max(0.0, min(1.0, ratio)))
                else:
                    status_lbl.config(text=text)
                    if ratio is not None:
                        progress["value"] = max(0.0, min(100.0, ratio * 100.0))

            self.after(0, _apply)

        def on_close():
            if win.winfo_exists():
                win.destroy()
            self.deiconify()

        win.protocol("WM_DELETE_WINDOW", on_close)

        def worker():
            try:
                def on_progress(downloaded: int, total: int):
                    if total > 0:
                        percent = int(downloaded * 100 / total)
                        if percent // 10 > last_logged_percent[0] // 10:
                            logger.info("Download da atualização: %d%%", percent)
                            last_logged_percent[0] = percent
                        set_status(
                            f"{t('update_status_downloading')} {percent}%",
                            downloaded / total,
                        )

                last_logged_percent = [-1]
                downloaded_path = download_update_asset(
                    asset["url"],
                    "Instalador_MossView_Update.exe",
                    dest_dir=Path(tempfile.gettempdir()),
                    progress_callback=on_progress,
                )
                set_status(t("update_status_applying"), 1.0)

                if apply_update(downloaded_path):
                    self.after(200, self.destroy)
                else:
                    self.after(0, lambda: (webbrowser.open(update["url"]), on_close()))
            except (OSError, ValueError, KeyError, TypeError) as error:
                logger.exception("Falha durante a instalação da atualização")
                self.after(
                    0,
                    lambda err=error: (
                        messagebox.showerror(
                            t("update_window_title"),
                            t("update_error_message", error=err),
                            parent=win,
                        ),
                        on_close(),
                    ),
                )

        threading.Thread(target=worker, daemon=True).start()

    def _load_brand_images(self):
        """Carrega o PNG da marca para uso no cabeçalho e no ícone da janela."""
        try:
            logo_path = Path(__file__).parent / "assets" / "icon" / "mossview-logo.png"
            if not logo_path.exists() and hasattr(sys, "_MEIPASS"):
                logo_path = Path(sys._MEIPASS) / "assets" / "icon" / "mossview-logo.png"
            if not logo_path.exists():
                return

            self.window_icon_image = tk.PhotoImage(file=str(logo_path))
            if HAS_CUSTOMTKINTER:
                from PIL import Image

                pil_logo = Image.open(logo_path)
                self.logo_image = ctk.CTkImage(
                    light_image=pil_logo, dark_image=pil_logo, size=(42, 42)
                )
            else:
                self.logo_image = self.window_icon_image.subsample(4, 4)
        except (OSError, ImportError, tk.TclError):
            self.logo_image = None
            self.window_icon_image = None

    def _set_window_icon(self):
        """Define a imagem da marca como ícone da janela."""
        if self.window_icon_image is not None:
            self.iconphoto(True, self.window_icon_image)
        if sys.platform == "win32":
            app_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
            icon_path = app_dir / "assets" / "icon" / "mossview-logo.ico"
            if icon_path.exists():
                self.iconbitmap(default=str(icon_path))

    def _build_layout(self):
        """Monta o grid principal e os componentes visuais."""
        # Top Bar
        self.top_frame = ctk.CTkFrame(self, height=52, corner_radius=0)
        self.top_frame.pack(side="top", fill="x")

        # Logo / Título
        title_label = ctk.CTkLabel(
            self.top_frame,
            text=t("app_title"),
            image=self.logo_image,
            compound="left",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title_label.pack(side="left", padx=20, pady=8)

        subtitle_label = ctk.CTkLabel(
            self.top_frame,
            text=t("app_subtitle"),
            font=ctk.CTkFont(size=12, slant="italic"),
            text_color="gray70",
        )
        subtitle_label.pack(side="left", padx=0, pady=8)

        # Alternador de Tema (Dark / Light)
        if HAS_CUSTOMTKINTER:
            self.theme_switch = ctk.CTkOptionMenu(
                self.top_frame,
                values=[
                    t("theme_system"),
                    t("theme_dark"),
                    t("theme_light"),
                ],
                command=self._on_theme_change,
                width=100,
            )
            self.theme_switch.set(t("theme_system"))
            self.theme_switch.pack(side="right", padx=16, pady=8)

        # Botão abrir no gerenciador de arquivos
        self.btn_open_folder = ctk.CTkButton(
            self.top_frame,
            text=t("open_in_explorer"),
            width=150,
            command=self.open_current_in_explorer,
        )
        self.btn_open_folder.pack(side="right", padx=10, pady=8)

        # Container Principal Dividido (Esquerda: Controles | Direita: Visualização)
        self.main_container = ctk.CTkFrame(self, corner_radius=0)
        self.main_container.pack(side="top", fill="both", expand=True, padx=8, pady=8)

        # Painel Lateral Esquerdo (Controles e Drag & Drop)
        self.left_panel = ctk.CTkScrollableFrame(
            self.main_container, width=380, corner_radius=8
        )
        self.left_panel.pack(side="left", fill="y", padx=(4, 8), pady=4)

        # Painel Direito (Abas de Gráficos e Resultados)
        self.right_panel = ctk.CTkFrame(self.main_container, corner_radius=8)
        self.right_panel.pack(
            side="right", fill="both", expand=True, padx=(0, 4), pady=4
        )

        self._build_drop_zone()
        self._build_file_info_card()
        self._build_action_buttons()
        self._build_right_tabview()

    def _build_drop_zone(self):
        """Cria a área visual de arrastar e soltar (Drag and Drop) e clique para selecionar."""
        self.drop_frame = ctk.CTkFrame(
            self.left_panel,
            corner_radius=12,
            border_width=2,
            border_color="#3B8ED0" if HAS_CUSTOMTKINTER else "blue",
            fg_color=("gray85", "#20242B"),
        )
        self.drop_frame.pack(fill="x", padx=8, pady=(8, 12), ipady=12)

        self.drop_icon = ctk.CTkLabel(
            self.drop_frame, text="📥", font=ctk.CTkFont(size=36)
        )
        self.drop_icon.pack(pady=(8, 2))

        self.drop_title = ctk.CTkLabel(
            self.drop_frame,
            text=t("drop_title"),
            font=ctk.CTkFont(size=15, weight="bold"),
        )
        self.drop_title.pack(pady=2)

        self.drop_sub = ctk.CTkLabel(
            self.drop_frame,
            text=t("drop_instructions"),
            font=ctk.CTkFont(size=12),
            text_color="gray60",
            justify="center",
        )
        self.drop_sub.pack(pady=2)

        self.btn_select = ctk.CTkButton(
            self.drop_frame,
            text=t("select_mos_job"),
            command=self.browse_files,
            width=180,
            height=32,
        )
        self.btn_select.pack(pady=(8, 6))

        for widget in (self.drop_frame, self.drop_icon, self.drop_title, self.drop_sub):
            widget.bind("<Button-1>", lambda e: self.browse_files())
            try:
                widget.configure(cursor="hand2")
            except Exception:
                pass

        self.drop_frame.bind("<Enter>", self._on_drop_hover_enter)
        self.drop_frame.bind("<Leave>", self._on_drop_hover_leave)

        if HAS_DND:
            self._register_dnd(self)
            self._register_dnd(self.drop_frame)
            self._register_dnd(self.drop_icon)
            self._register_dnd(self.drop_title)
            self._register_dnd(self.drop_sub)

    def _register_dnd(self, widget):
        """Registra widget como receptor de Drag and Drop se suportado."""
        try:
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self._on_dnd_drop)
        except Exception:
            pass

    def _on_drop_hover_enter(self, event):
        try:
            self.drop_frame.configure(border_color="#1F6AA5")
        except Exception:
            pass

    def _on_drop_hover_leave(self, event):
        try:
            self.drop_frame.configure(border_color="#3B8ED0")
        except Exception:
            pass

    def _complete_pair_or_abort(self, paths: list[Path]) -> Optional[tuple[Path, Path]]:
        """Garante seleção explícita de .MOS e .JOB; pede o complementar se faltar um."""
        mos_p, job_p = pair_mos_and_job(paths)
        if mos_p is None and job_p is None:
            messagebox.showwarning(
                t("invalid_selection_title"),
                t("invalid_selection_message"),
            )
            return None

        if mos_p is not None and job_p is None:
            job_p = open_single_file_dialog_native(
                title=t("select_complementary_job"),
                filetypes=[
                    (t("filetype_normos_control"), "*.job *.JOB"),
                    (t("filetype_all"), "*.*"),
                ],
                initial_dir=mos_p.parent,
            )
            if job_p is None:
                self._log(t("log_complementary_job_cancelled"))
                return None

        if job_p is not None and mos_p is None:
            mos_p = open_single_file_dialog_native(
                title=t("select_complementary_mos"),
                filetypes=[
                    (t("filetype_mossbauer_data"), "*.mos *.MOS *.mcs *.MCS"),
                    (t("filetype_all"), "*.*"),
                ],
                initial_dir=job_p.parent,
            )
            if mos_p is None:
                self._log(t("log_complementary_mos_cancelled"))
                return None

        return mos_p, job_p  # type: ignore[return-value]

    def _on_dnd_drop(self, event):
        """Captura arquivos arrastados e solicita o complementar caso falte um."""
        try:
            raw_data = event.data
            if not raw_data:
                return
            files = [Path(f.strip()) for f in self.tk.splitlist(raw_data) if f.strip()]
            pair = self._complete_pair_or_abort(files)
            if pair:
                self.load_files(pair[0], pair[1])
        except Exception as e:
            logger.exception("Falha ao processar arquivos arrastados")
            messagebox.showerror(
                t("error_read_title"), t("error_drop_file", error=e)
            )

    def browse_files(self):
        """Abre seletor múltiplo nativo; se só um arquivo for escolhido, pede o complementar."""
        if self.mos_path:
            initial_dir = self.mos_path.parent
        elif is_protected_install_dir(Path.cwd()):
            initial_dir = get_downloads_dir()
        else:
            initial_dir = Path.cwd()
        selected = open_files_dialog_native(initial_dir=initial_dir)
        if not selected:
            return
        pair = self._complete_pair_or_abort(selected)
        if pair:
            self.load_files(pair[0], pair[1])

    def _build_file_info_card(self):
        """Card informativo com os metadados do arquivo carregado."""
        self.info_card = ctk.CTkFrame(self.left_panel, corner_radius=8)
        self.info_card.pack(fill="x", padx=8, pady=4)

        card_title = ctk.CTkLabel(
            self.info_card,
            text=t("file_info_title"),
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        card_title.pack(anchor="w", padx=10, pady=(8, 4))

        self.lbl_file_name = ctk.CTkLabel(
            self.info_card,
            text=t("no_file_loaded"),
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="gray70",
            anchor="w",
            wraplength=340,
        )
        self.lbl_file_name.pack(fill="x", padx=10, pady=2)

        self.lbl_pair_info = ctk.CTkLabel(
            self.info_card,
            text=t("file_pair_empty"),
            font=ctk.CTkFont(size=11),
            text_color="gray60",
            anchor="w",
            wraplength=340,
        )
        self.lbl_pair_info.pack(fill="x", padx=10, pady=2)

        self.lbl_stats = ctk.CTkLabel(
            self.info_card,
            text=t("file_stats_empty"),
            font=ctk.CTkFont(size=11),
            text_color="gray60",
            anchor="w",
            wraplength=340,
        )
        self.lbl_stats.pack(fill="x", padx=10, pady=(2, 8))

    def _build_action_buttons(self):
        """Monta os controles e botões de ação na barra lateral."""
        self.actions_frame = ctk.CTkFrame(self.left_panel, corner_radius=8)
        self.actions_frame.pack(fill="x", padx=8, pady=6)

        actions_title = ctk.CTkLabel(
            self.actions_frame,
            text=t("actions_title"),
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        actions_title.pack(anchor="w", padx=10, pady=(8, 6))

        # Checkbox Exibir Corrigido/Dobrado
        self.chk_fold_var = tk.BooleanVar(value=False)
        self.chk_fold = ctk.CTkCheckBox(
            self.actions_frame,
            text=t("show_corrected_spectrum"),
            variable=self.chk_fold_var,
            command=self._on_folding_toggle,
        )
        self.chk_fold.pack(anchor="w", padx=10, pady=4)

        self.btn_plot = ctk.CTkButton(
            self.actions_frame,
            text=t("update_plot"),
            command=self.refresh_plot,
            fg_color="#1f77b4",
            hover_color="#185c8c",
        )
        self.btn_plot.pack(fill="x", padx=10, pady=4)

        self.btn_popout = ctk.CTkButton(
            self.actions_frame,
            text=t("open_separate_window"),
            command=self.open_external_plot,
            fg_color="#4a5568",
            hover_color="#2d3748",
        )
        self.btn_popout.pack(fill="x", padx=10, pady=4)

        self.btn_readmcs = ctk.CTkButton(
            self.actions_frame,
            text=t("inspect_detector"),
            command=self.show_details_tab,
            fg_color="#2b6cb0",
            hover_color="#1c4775",
        )
        self.btn_readmcs.pack(fill="x", padx=10, pady=4)

        self.btn_info = ctk.CTkButton(
            self.actions_frame,
            text=t("physical_parameters"),
            command=self.show_details_tab,
            fg_color="#2b6cb0",
            hover_color="#1c4775",
        )
        self.btn_info.pack(fill="x", padx=10, pady=4)

        self.btn_export = ctk.CTkButton(
            self.actions_frame,
            text=t("export_report"),
            command=self.export_res_dialog,
            fg_color="#2f855a",
            hover_color="#22543d",
        )
        self.btn_export.pack(fill="x", padx=10, pady=(4, 10))

    def _build_right_tabview(self):
        """Monta o painel de abas para exibição do gráfico, dados técnicos e logs."""
        self.tabview = ctk.CTkTabview(self.right_panel)
        self.tabview.pack(fill="both", expand=True, padx=4, pady=4)

        self._tab_names = (
            t("tab_spectrum"),
            t("tab_details"),
            t("tab_job"),
            t("tab_log"),
        )
        self.tab_plot = self.tabview.add(self._tab_names[0])
        self.tab_params = self.tabview.add(self._tab_names[1])
        self.tab_job = self.tabview.add(self._tab_names[2])
        self.tab_log = self.tabview.add(self._tab_names[3])

        self.plot_container = ctk.CTkFrame(self.tab_plot, fg_color="transparent")
        self.plot_container.pack(fill="both", expand=True)

        self.placeholder_label = ctk.CTkLabel(
            self.plot_container,
            text=t("plot_placeholder"),
            font=ctk.CTkFont(size=14, slant="italic"),
            text_color="gray60",
        )
        self.placeholder_label.pack(expand=True)

        self.text_params = ctk.CTkTextbox(
            self.tab_params, font=ctk.CTkFont(family="Consolas", size=12)
        )
        self.text_params.pack(fill="both", expand=True, padx=6, pady=6)
        self.text_params.insert(
            "0.0",
            t("details_placeholder"),
        )

        self.job_editor_header = ctk.CTkFrame(self.tab_job, fg_color="transparent")
        self.job_editor_header.pack(fill="x", padx=6, pady=(6, 2))

        self.lbl_job_status = ctk.CTkLabel(
            self.job_editor_header,
            text=t("no_job_loaded"),
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="gray70",
            anchor="w",
        )
        self.lbl_job_status.pack(side="left", padx=4, pady=4)

        self.btn_save_job = ctk.CTkButton(
            self.job_editor_header,
            text=t("save_job"),
            command=self.save_job_file,
            fg_color="#2f855a",
            hover_color="#22543d",
            width=170,
            height=28,
        )

        self.text_job_editor = ctk.CTkTextbox(
            self.tab_job, font=ctk.CTkFont(family="Consolas", size=12)
        )
        self.text_job_editor.pack(fill="both", expand=True, padx=6, pady=(2, 6))
        self.text_job_editor.insert(
            "0.0",
            t("job_editor_placeholder"),
        )
        self.text_job_editor.bind("<KeyRelease>", self._on_job_text_changed)
        self.text_job_editor.bind("<Control-s>", self._on_ctrl_s)
        self.text_job_editor.bind("<Control-S>", self._on_ctrl_s)

        self.text_log = ctk.CTkTextbox(
            self.tab_log, font=ctk.CTkFont(family="Consolas", size=11)
        )
        self.text_log.pack(fill="both", expand=True, padx=6, pady=6)
        for widget in (self.text_params, self.text_job_editor, self.text_log):
            self._bind_tab_shortcuts(widget)
        self._log(t("log_app_started"))

    def _log(self, message: str):
        """Adiciona uma mensagem à aba de log."""
        try:
            self.text_log.insert("end", f"{message}\n")
            self.text_log.see("end")
        except Exception:
            pass

    def _on_theme_change(self, mode: str):
        """Altera o tema visual da janela."""
        if HAS_CUSTOMTKINTER:
            theme_modes = {
                t("theme_system"): "System",
                t("theme_dark"): "Dark",
                t("theme_light"): "Light",
            }
            ctk.set_appearance_mode(theme_modes[mode])
            if self.processed:
                self.refresh_plot()

    def load_files(self, mos_path: Path, job_path: Path):
        """
        Carrega .MOS e .JOB explícitos, plota imediatamente os dados brutos,
        executa validação/correção/dobra e solicita confirmação para atualizar e exportar .res.
        """
        try:
            self._log(t("log_read_mos", path=mos_path))
            self._log(t("log_read_job", path=job_path))

            if not mos_path.exists() or not job_path.exists():
                messagebox.showerror(
                    t("error_title"), t("error_selected_files_missing")
                )
                return

            mos_text = mos_path.read_text(encoding="utf-8", errors="replace")
            job_text = job_path.read_text(encoding="utf-8", errors="replace")
            plt_path = find_matching_plt(mos_path, job_path)
            plt_text = None
            if plt_path is not None:
                plt_text = plt_path.read_text(encoding="utf-8", errors="replace")
                self._log(t("log_read_plt", path=plt_path))

            self.mos_path = mos_path
            self.job_path = job_path
            self._load_job_editor(job_text)
            self.processed = analyze_and_process(mos_text, job_text, plt_text=plt_text)

            # 1. Exibe imediatamente o gráfico com os dados brutos importados
            self.show_corrected = False
            self.chk_fold_var.set(False)
            self._update_info_display()
            self.refresh_plot()
            self._update_details_tab()

            self._log(
                t(
                    "log_raw_data_plotted",
                    filename=mos_path.name,
                    channels=len(self.processed.raw_counts),
                )
            )
            for diag in self.processed.diagnostics:
                self._log(t("log_diagnostic", diagnostic=diag))

            # 2. Se detectar necessidade de correção/ajuste, pergunta ao usuário
            if self.processed.needs_correction:
                resumo = "\n".join(f"• {d}" for d in self.processed.diagnostics)
                msg = (
                    t("correction_prompt", diagnostics=resumo)
                )
                if messagebox.askyesno(t("correction_title"), msg):
                    self.show_corrected = True
                    self.chk_fold_var.set(True)
                    self.refresh_plot()
                    self._export_res_with_fallback()

        except Exception as e:
            logger.exception(
                "Falha ao importar/processar .MOS=%s e .JOB=%s",
                mos_path,
                job_path,
            )
            messagebox.showerror(
                t("error_processing_title"), t("error_processing", error=e)
            )
            self._log(t("log_error", error=e))

    def _export_res_with_fallback(self):
        """Exporta <nome-do-mos>.res na pasta do .MOS ou em Downloads se houver bloqueio."""
        if not self.processed or not self.mos_path or not self.job_path:
            return
        res_filename = f"{self.mos_path.stem}.res"
        report = format_res_report(self.processed, self.mos_path.name, self.job_path.name)
        saved_path, used_fallback = save_text_with_fallback(
            self.mos_path.parent, res_filename, report
        )
        if used_fallback:
            self._log(t("log_export_fallback", path=saved_path))
            messagebox.showinfo(
                t("exported_downloads_title"),
                t("exported_downloads_message", path=saved_path),
            )
        else:
            self._log(t("log_exported", path=saved_path))
            messagebox.showinfo(
                t("exported_title"),
                t("exported_message", path=saved_path),
            )

    def _update_info_display(self):
        """Atualiza os textos do card de informações do arquivo."""
        if not self.processed or not self.mos_path or not self.job_path:
            return

        self.lbl_file_name.configure(
            text=t("file_name", filename=self.mos_path.name)
        )
        self.lbl_pair_info.configure(
            text=t(
                "file_pair",
                mos_filename=self.mos_path.name,
                job_filename=self.job_path.name,
            )
        )
        n_ch = (
            len(self.processed.normalized)
            if self.show_corrected
            else len(self.processed.raw_counts)
        )
        stats_text = t(
            "file_stats",
            channels=n_ch,
            vmax=abs(self.processed.job.vmax),
            background=self.processed.background,
            pfp=self.processed.pfp,
        )
        self.lbl_stats.configure(text=stats_text)

    def _on_folding_toggle(self):
        """Alterna visualização entre dados brutos e espectro corrigido/dobrado."""
        if self.processed:
            self.show_corrected = self.chk_fold_var.get()
            self._update_info_display()
            self.refresh_plot()

    def refresh_plot(self):
        """Renderiza ou atualiza o gráfico científico embutido na aba principal."""
        if not self.processed or not self.mos_path or not self.job_path:
            return

        try:
            self.placeholder_label.pack_forget()

            if self.canvas is not None:
                self.canvas.get_tk_widget().destroy()
                self.canvas = None
            if self.toolbar is not None:
                self.toolbar.destroy()
                self.toolbar = None

            self.fig = plt.Figure(figsize=(9.5, 5.4), dpi=100)

            if self.show_corrected:
                plot_spectrum(
                    self.processed.velocity,
                    self.processed.normalized,
                    title=self.processed.job.title
                    or t("plot_title_corrected", filename=self.mos_path.name),
                    mos_name=self.mos_path.name,
                    job_name=self.job_path.name,
                    is_normalized=True,
                    pfp=self.processed.pfp,
                    geometry_effect=self.processed.geometry_effect,
                    background=self.processed.background,
                    plt_data=self.processed.plt_data,
                    fig=self.fig,
                )
            else:
                plot_spectrum(
                    self.processed.raw_velocity,
                    self.processed.raw_counts,
                    title=self.processed.job.title
                    or t("plot_title_raw", filename=self.mos_path.name),
                    mos_name=self.mos_path.name,
                    job_name=self.job_path.name,
                    is_normalized=False,
                    fig=self.fig,
                )

            self.canvas = FigureCanvasTkAgg(self.fig, master=self.plot_container)
            self.canvas.draw()

            self.toolbar = NavigationToolbar2Tk(self.canvas, self.plot_container)
            self.toolbar.update()
            self.canvas.get_tk_widget().pack(fill="both", expand=True)

            self.tabview.set(self._tab_names[0])
        except Exception as e:
            logger.exception("Falha ao renderizar o gráfico")
            messagebox.showerror(
                t("error_plot_title"), t("error_plot", error=e)
            )
            self._log(t("log_plot_error", error=e))

    def open_external_plot(self):
        """Abre o espectro em uma janela independente do Matplotlib."""
        if not self.processed or not self.mos_path or not self.job_path:
            messagebox.showinfo(
                t("warning_title"), t("no_spectrum_to_display")
            )
            return

        try:
            if self.show_corrected:
                plot_spectrum(
                    self.processed.velocity,
                    self.processed.normalized,
                    title=self.processed.job.title
                    or t("plot_title_corrected", filename=self.mos_path.name),
                    mos_name=self.mos_path.name,
                    job_name=self.job_path.name,
                    is_normalized=True,
                    pfp=self.processed.pfp,
                    geometry_effect=self.processed.geometry_effect,
                    background=self.processed.background,
                    plt_data=self.processed.plt_data,
                    show_gui=True,
                )
            else:
                plot_spectrum(
                    self.processed.raw_velocity,
                    self.processed.raw_counts,
                    title=self.processed.job.title
                    or t("plot_title_raw", filename=self.mos_path.name),
                    mos_name=self.mos_path.name,
                    job_name=self.job_path.name,
                    is_normalized=False,
                    show_gui=True,
                )
        except Exception as e:
            messagebox.showerror(
                t("error_title"), t("error_external_plot", error=e)
            )

    def _update_details_tab(self):
        """Preenche a aba de detalhes com o relatório dos parâmetros físicos e diagnósticos."""
        if not self.processed or not self.mos_path or not self.job_path:
            return

        report = format_res_report(self.processed, self.mos_path.name, self.job_path.name)
        meta = self.processed.mos.meta
        meta_lines = []
        if meta:
            meta_lines.append("-" * 78)
            meta_lines.append(t("mos_xml_metadata_header"))
            for k, v in meta.items():
                meta_lines.append(f"   {k}: {v}")
        full_text = report + ("\n" + "\n".join(meta_lines) if meta_lines else "")

        self.text_params.delete("0.0", "end")
        self.text_params.insert("0.0", full_text)

    def _load_job_editor(self, job_text: str):
        """Carrega conteúdo do .JOB no editor e limpa o indicador de modificação."""
        normalized = job_text.replace("\r\n", "\n")
        self._job_original_text = normalized
        self._job_dirty = False
        self.text_job_editor.delete("0.0", "end")
        self.text_job_editor.insert("0.0", normalized)
        self._refresh_job_dirty_ui()

    def _refresh_job_dirty_ui(self):
        """Atualiza indicador estilo VS Code (●) e visibilidade do botão Salvar."""
        if not self.job_path:
            self.lbl_job_status.configure(
                text=t("no_job_loaded"), text_color="gray70"
            )
            self.btn_save_job.pack_forget()
            return

        if self._job_dirty:
            self.lbl_job_status.configure(
                text=t("job_unsaved", filename=self.job_path.name),
                text_color="#f59e0b",
            )
            if not self.btn_save_job.winfo_ismapped():
                self.btn_save_job.pack(side="right", padx=4, pady=4)
        else:
            self.lbl_job_status.configure(
                text=t("job_saved", filename=self.job_path.name),
                text_color="gray70",
            )
            self.btn_save_job.pack_forget()

    def _on_job_text_changed(self, event=None):
        """Detecta alterações no editor .JOB em relação ao conteúdo salvo."""
        if not self.job_path:
            return
        current = self.text_job_editor.get("0.0", "end-1c").replace("\r\n", "\n")
        dirty = current != self._job_original_text
        if dirty != self._job_dirty:
            self._job_dirty = dirty
            self._refresh_job_dirty_ui()

    def _on_ctrl_s(self, event=None):
        """Atalho Ctrl+S para salvar o .JOB quando houver alterações."""
        if self.job_path and self._job_dirty:
            self.save_job_file()
            return "break"
        return None

    def save_job_file(self):
        """Salva o .JOB editado (com fallback para Downloads) e reprocessa o espectro."""
        if not self.job_path or not self.mos_path:
            return
        content = self.text_job_editor.get("0.0", "end-1c").replace("\r\n", "\n")
        saved_path, used_fb = save_text_with_fallback(
            self.job_path.parent, self.job_path.name, content
        )
        self._job_original_text = content
        self._job_dirty = False
        self._refresh_job_dirty_ui()

        if used_fb:
            self._log(t("log_job_saved_fallback", path=saved_path))
        else:
            self._log(t("log_job_saved", path=saved_path))

        try:
            mos_text = self.mos_path.read_text(encoding="utf-8", errors="replace")
            plt_path = find_matching_plt(self.mos_path, self.job_path)
            plt_text = plt_path.read_text(encoding="utf-8", errors="replace") if plt_path else None
            self.processed = analyze_and_process(mos_text, content, plt_text=plt_text)
            self._update_info_display()
            self.refresh_plot()
            self._update_details_tab()
        except Exception as e:
            logger.exception("Falha ao reprocessar arquivos após salvar .JOB")
            messagebox.showerror(
                t("error_reprocess_title"), t("error_reprocess", error=e)
            )
            self._log(t("log_error", error=e))

    def _bind_tab_shortcuts(self, widget):
        """Registra Ctrl+Tab e Ctrl+Shift+Tab para alternar abas."""
        widget.bind("<Control-Tab>", lambda e: self._cycle_tab(1))
        widget.bind("<Control-Shift-Tab>", lambda e: self._cycle_tab(-1))

    def _cycle_tab(self, step: int) -> str:
        """Alterna entre as abas na ordem (step=1 avança, step=-1 retrocede)."""
        current = self.tabview.get()
        idx = self._tab_names.index(current) if current in self._tab_names else 0
        next_name = self._tab_names[(idx + step) % len(self._tab_names)]
        self.tabview.set(next_name)
        return "break"

    def show_details_tab(self):
        """Muda para a aba de detalhes."""
        if not self.processed:
            messagebox.showinfo(
                t("warning_title"), t("select_files_first")
            )
            return
        self.tabview.set(self._tab_names[1])

    def export_res_dialog(self):
        """Exporta manualmente o relatório .res usando a regra de fallback."""
        if not self.processed:
            messagebox.showinfo(
                t("warning_title"), t("no_data_to_export")
            )
            return
        self._export_res_with_fallback()

    def open_current_in_explorer(self):
        """Abre o arquivo atual no gerenciador de arquivos nativo do SO."""
        if self.mos_path:
            target = self.mos_path
        elif is_protected_install_dir(Path.cwd()):
            target = get_downloads_dir()
        else:
            target = Path.cwd()
        open_in_system_file_manager(target)
        self._log(t("log_opening_folder", path=target))


def main(initial_mos: Optional[str] = None, initial_job: Optional[str] = None):
    """Ponto de entrada da interface gráfica MossView."""
    channel = "Beta" if is_prerelease_version(__version__) else "Estável"
    logger.info("Inicializando GUI MossView versão=%s, canal=%s", __version__, channel)
    if not initial_mos and not initial_job and len(sys.argv) >= 3:
        initial_mos = sys.argv[1]
        initial_job = sys.argv[2]

    try:
        app = MossViewGUI(initial_mos=initial_mos, initial_job=initial_job)
        app.mainloop()
    except Exception:
        logger.exception("Erro fatal na GUI MossView")
        raise
    finally:
        logger.info("Encerrando GUI MossView versão=%s, canal=%s", __version__, channel)


if __name__ == "__main__":
    main()
