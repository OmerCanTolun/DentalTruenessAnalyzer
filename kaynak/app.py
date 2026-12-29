"""Dental Trueness Analyzer (v1.9)

Akış:
  1. Dosyalar  : Referans (kontrol, ağız dışı tarayıcı) STL ve bir veya daha çok test STL seçilir.
  2. Nesneler  : Referans üzerinde ölçülecek nesneler (tarama gövdesi, abutment, analog, diş, bölge)
                 tıklanarak veya otomatik olarak tanımlanır; ayarlar seçilir.
  3. Sonuçlar  : Her test taraması referansa üst üste bindirilir; yüzey sapma ısı haritası,
                 nesne başına lineer (µm) ve açısal (°) sapmalar; CSV ve PNG otomatik kaydedilir.
"""
from __future__ import annotations

import os
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path

import numpy as np
import pyvista as pv
from PySide6.QtCore import QObject, QSettings, Qt, QThread, Signal
from PySide6.QtGui import QBrush, QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QDoubleSpinBox, QFileDialog, QFormLayout, QLineEdit, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QInputDialog, QListWidget, QListWidgetItem, QMainWindow,
    QMessageBox, QPushButton, QRadioButton, QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)
from pyvistaqt import QtInteractor
from vtkmodules.vtkInteractionStyle import vtkInteractorStyleTrackballCamera
from vtkmodules.vtkRenderingCore import vtkCellPicker

import excel_export
import stats_export
import i18n
import report
import trueness_core as tc
from i18n import tr

APP_NAME = "Dental Trueness Analyzer"
VERSION = "1.9"
SETTINGS_ORG, SETTINGS_APP = "DentalTruenessAnalyzer", "App"
ALIGN_MODES = ["all", "exclude_objects"]
VIEW_MODES = ["heat", "pairs", "overlay", "objects"]
HEAT_SCOPES = ["objects", "all"]


def resource_path(*parts) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base.joinpath(*parts)


def log_dir() -> Path:
    if sys.platform == "darwin":
        d = Path.home() / "Library" / "Logs" / "DentalTruenessAnalyzer"
    elif os.name == "nt":
        d = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DentalTruenessAnalyzer"
    else:
        d = Path.home() / ".dental_trueness_analyzer"
    d.mkdir(parents=True, exist_ok=True)
    return d


class PickAndNavigateStyle(vtkInteractorStyleTrackballCamera):
    """Kısa tıklama = seçim, sürükleme = döndürme."""

    def __init__(self, callback, tol_px: int = 5):
        super().__init__()
        self.callback, self.tol, self._p = callback, tol_px, None
        self.AddObserver("LeftButtonPressEvent", self._press)
        self.AddObserver("LeftButtonReleaseEvent", self._release)

    def _press(self, obj, ev):
        it = self.GetInteractor()
        self._p = tuple(it.GetEventPosition()) if it else None
        self.OnLeftButtonDown()

    def _release(self, obj, ev):
        it = self.GetInteractor()
        r = tuple(it.GetEventPosition()) if it else None
        self.OnLeftButtonUp()
        p, self._p = self._p, None
        if p and r and (r[0] - p[0]) ** 2 + (r[1] - p[1]) ** 2 <= self.tol ** 2:
            self.callback(*r)


class Worker(QObject):
    progress = Signal(str)
    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, kwargs):
        super().__init__()
        self.fn, self.kwargs = fn, kwargs

    def run(self):
        try:
            self.finished.emit(self.fn(progress=self.progress.emit, **self.kwargs))
        except ValueError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(f"{exc}\n\n{traceback.format_exc(limit=5)}")


def _natural_key(path):
    import re
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", Path(path).name)]


def _analyze_all(ref, objects, geoms, test_paths, settings, progress=None, test_info=None):
    """test_info[k] = (group no, cihaz adı, SpecimenNo)."""
    results, errors = [], []
    for k, p in enumerate(test_paths):
        if progress:
            progress(tr("log_test_n", i=k + 1, n=len(test_paths), name=Path(p).name))
        try:
            r = tc.analyze_test(ref, objects, geoms, p, settings, progress=progress)
        except Exception as exc:  # noqa: BLE001
            errors.append((p, str(exc)))
            continue
        g, name, spec = test_info[k] if test_info else (1, tr("device_default", n=1), k + 1)
        r.group_no, r.group_name, r.specimen_no = g, name, spec
        results.append(r)
    return results, errors


INVALID_CHARS = '<>:"/\\|?*'


def safe_name(text: str) -> str:
    t = "".join("_" if ch in INVALID_CHARS or ord(ch) < 32 else ch for ch in text).strip().strip(".")
    return t


class SaveDialog(QDialog):
    """Kayıt yeri, ad ve kaydedilecek çıktıların seçimi."""

    def __init__(self, parent, folder: str, name: str, want_xlsx: bool, items: set):
        super().__init__(parent)
        self.setWindowTitle(tr("save_dlg_title"))
        self.setMinimumWidth(680)
        v = QVBoxLayout(self)
        form = QFormLayout()
        row = QHBoxLayout()
        self.ed_dir = QLineEdit(folder)
        b = QPushButton(tr("browse")); b.clicked.connect(self._browse)
        row.addWidget(self.ed_dir, 1); row.addWidget(b)
        form.addRow(tr("save_dlg_dir"), row)
        self.ed_name = QLineEdit(name)
        form.addRow(tr("save_dlg_name2"), self.ed_name)
        v.addLayout(form)

        g_x = QGroupBox(tr("save_grp_xlsx")); lx = QVBoxLayout(g_x)
        self.chk_xlsx = QCheckBox(tr("item_xlsx")); self.chk_xlsx.setChecked(want_xlsx)
        lx.addWidget(self.chk_xlsx)
        v.addWidget(g_x)
        self.chk = {}
        for grp in ("img", "data"):
            box = QGroupBox(tr("save_grp_" + grp)); lb = QVBoxLayout(box)
            for k, default, gk in OUTPUT_ITEMS:
                if gk != grp:
                    continue
                c = QCheckBox(tr("item_" + k)); c.setToolTip(tr("tip_" + k))
                c.setChecked(k in items)
                lb.addWidget(c)
                self.chk[k] = c
            v.addWidget(box)
        brow = QHBoxLayout()
        for key, fn in (("sel_all", self._all), ("sel_xlsx_only", self._only_xlsx), ("sel_default", self._defaults)):
            bt = QPushButton(tr(key)); bt.clicked.connect(fn); brow.addWidget(bt)
        brow.addStretch(1)
        v.addLayout(brow)
        self.preview = QLabel(); self.preview.setWordWrap(True); self.preview.setStyleSheet("color:#2f6bff;")
        self.preview.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.preview)
        bb = QDialogButtonBox()
        self.btn_ok = bb.addButton(tr("save_dlg_save"), QDialogButtonBox.AcceptRole)
        bb.addButton(tr("save_dlg_skip"), QDialogButtonBox.RejectRole)
        bb.accepted.connect(self._accept); bb.rejected.connect(self.reject)
        v.addWidget(bb)
        for w in (self.ed_dir, self.ed_name):
            w.textChanged.connect(self._update)
        for c in [self.chk_xlsx] + list(self.chk.values()):
            c.toggled.connect(self._update)
        self._update()

    def _set(self, xlsx, keys):
        self.chk_xlsx.setChecked(xlsx)
        for k, c in self.chk.items():
            c.setChecked(k in keys)

    def _all(self):
        self._set(True, ALL_ITEMS)

    def _only_xlsx(self):
        self._set(True, set())

    def _defaults(self):
        self._set(True, {k for k, d, _ in OUTPUT_ITEMS if d})

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, tr("save_dlg_dir"), self.ed_dir.text() or str(Path.home()))
        if d:
            self.ed_dir.setText(d)

    def stem(self) -> str:
        n = safe_name(self.ed_name.text())
        return n[:-5] if n.lower().endswith(".xlsx") else n

    def items(self) -> set:
        return {k for k, c in self.chk.items() if c.isChecked()}

    def want_xlsx(self) -> bool:
        return self.chk_xlsx.isChecked()

    def target(self) -> Path:
        return Path(self.ed_dir.text().strip()) / (self.stem() + ".xlsx")

    def extras_dir(self) -> Path:
        return Path(self.ed_dir.text().strip()) / (self.stem() + tr("extras_suffix"))

    def _update(self):
        ok = bool(self.ed_dir.text().strip()) and bool(self.stem()) and (self.want_xlsx() or bool(self.items()))
        self.btn_ok.setEnabled(ok)
        lines = []
        if bool(self.ed_dir.text().strip()) and bool(self.stem()):
            if self.want_xlsx():
                lines.append(tr("save_dlg_preview_xlsx", path=self.target()))
            if self.items():
                lines.append(tr("save_dlg_preview_extras", path=self.extras_dir()))
        if not (self.want_xlsx() or self.items()):
            lines.append(tr("save_nothing"))
        self.preview.setText("\n".join(lines))

    def _accept(self):
        if self.want_xlsx() and self.target().exists():
            ans = QMessageBox.question(self, tr("save_dlg_title"), tr("save_dlg_file_exists", path=self.target()))
            if ans != QMessageBox.Yes:
                return
        ed = self.extras_dir()
        if self.items() and ed.exists() and any(ed.iterdir()):
            ans = QMessageBox.question(self, tr("save_dlg_title"), tr("save_dlg_exists", path=ed))
            if ans != QMessageBox.Yes:
                return
        try:
            self.target().parent.mkdir(parents=True, exist_ok=True)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, tr("save_dlg_title"), tr("save_failed", err=exc))
            return
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1560, 960)
        self.ref_path = None
        self.ref = None
        self.test_paths = []   # tüm testler (cihaz sırasıyla, düz liste)
        self.test_info = []    # her test için (group no, cihaz adı, SpecimenNo)
        self.devices = [{"name": tr("device_default", n=1), "paths": []}]
        self.cur_dev = 0
        self.objects = []      # tc.ObjectDef
        self.geoms = []        # tc.ObjectGeom
        self.results = []
        self.errors = []
        self.out_dir = None
        self.cur = 0
        self.view_mode = "heat"
        self.sel_obj = None
        self.thread = None
        self._status = ("status_need_ref", {})
        self._cam_saved = None
        self._build_ui()
        self.retranslate()
        self.go_page(0)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        root = QWidget(); self.setCentralWidget(root)
        main = QHBoxLayout(root)
        panel = QWidget(); col = QVBoxLayout(panel)

        header = QHBoxLayout()
        logo = QLabel()
        pm = QPixmap(str(resource_path("assets", "icon_128.png")))
        if not pm.isNull():
            logo.setPixmap(pm.scaled(52, 52, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        title = QLabel(f"<b style='font-size:15px'>{APP_NAME}</b><br><span style='color:gray'>v{VERSION}</span>")
        header.addWidget(logo); header.addWidget(title, 1)
        col.addLayout(header)

        lang_row = QHBoxLayout()
        self.lbl_lang = QLabel(); self.lang = QComboBox()
        for code, name in i18n.LANGUAGES.items():
            self.lang.addItem(name, code)
        self.lang.setCurrentIndex(self.lang.findData(i18n.get_language()))
        self.lang.currentIndexChanged.connect(self.change_language)
        lang_row.addWidget(self.lbl_lang); lang_row.addWidget(self.lang, 1)
        col.addLayout(lang_row)

        self.lbl_steps = QLabel(); self.lbl_steps.setTextFormat(Qt.RichText)
        self.lbl_steps.setStyleSheet("padding:6px 2px; font-size:13px;")
        col.addWidget(self.lbl_steps)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._page_files())
        self.pages.addWidget(self._page_objects())
        self.pages.addWidget(self._page_results())
        col.addWidget(self.pages)

        self.status = QLabel(); self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#444; padding-top:4px;")
        col.addWidget(self.status)
        col.addStretch(1)

        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFixedWidth(470); scroll.setWidget(panel)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.plotter = QtInteractor(self, auto_update=False)
        self.plotter.set_background("#20242b", top="#596273")
        self.plotter.enable_anti_aliasing("fxaa")
        self.pick_style = PickAndNavigateStyle(self.on_pick)
        self.plotter.iren.interactor.SetInteractorStyle(self.pick_style)

        main.addWidget(scroll); main.addWidget(self.plotter.interactor, 1)

    def _page_files(self):
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0)
        self.g_ref = QGroupBox(); lr = QVBoxLayout(self.g_ref)
        self.btn_ref = QPushButton(); self.btn_ref.clicked.connect(self.pick_ref)
        self.lbl_ref = QLabel("—"); self.lbl_ref.setWordWrap(True)
        lr.addWidget(self.btn_ref); lr.addWidget(self.lbl_ref)
        v.addWidget(self.g_ref)

        self.g_tests = QGroupBox(); lt = QVBoxLayout(self.g_tests)
        self.rb_single = QRadioButton(); self.rb_multi = QRadioButton(); self.rb_single.setChecked(True)
        self.mode_group = QButtonGroup(self)
        self.mode_group.addButton(self.rb_single); self.mode_group.addButton(self.rb_multi)
        self.rb_single.toggled.connect(self.on_mode_changed)
        mrow = QHBoxLayout(); mrow.addWidget(self.rb_single); mrow.addWidget(self.rb_multi); mrow.addStretch(1)
        lt.addLayout(mrow)
        drow = QHBoxLayout()
        self.lbl_device = QLabel()
        self.cmb_device = QComboBox(); self.cmb_device.currentIndexChanged.connect(self.on_device_changed)
        self.btn_dev_add = QPushButton(); self.btn_dev_add.clicked.connect(self.add_device)
        self.btn_dev_ren = QPushButton(); self.btn_dev_ren.clicked.connect(self.rename_device)
        self.btn_dev_del = QPushButton(); self.btn_dev_del.clicked.connect(self.delete_device)
        drow.addWidget(self.lbl_device); drow.addWidget(self.cmb_device, 1)
        lt.addLayout(drow)
        drow2 = QHBoxLayout()
        drow2.addWidget(self.btn_dev_add); drow2.addWidget(self.btn_dev_ren); drow2.addWidget(self.btn_dev_del)
        lt.addLayout(drow2)
        self.lbl_dev_summary = QLabel(); self.lbl_dev_summary.setWordWrap(True)
        self.lbl_dev_summary.setTextFormat(Qt.RichText)
        self.list_tests = QListWidget(); self.list_tests.setMinimumHeight(170)
        self.list_tests.setSelectionMode(QAbstractItemView.ExtendedSelection)
        row = QHBoxLayout()
        self.btn_add = QPushButton(); self.btn_add.clicked.connect(self.add_tests)
        self.btn_remove = QPushButton(); self.btn_remove.clicked.connect(self.remove_tests)
        row.addWidget(self.btn_add); row.addWidget(self.btn_remove)
        self.lbl_tests_hint = QLabel(); self.lbl_tests_hint.setWordWrap(True)
        self.lbl_tests_hint.setStyleSheet("color:gray;")
        lt.addWidget(self.list_tests); lt.addLayout(row); lt.addWidget(self.lbl_dev_summary)
        lt.addWidget(self.lbl_tests_hint)
        v.addWidget(self.g_tests)

        self.btn_next = QPushButton(); self.btn_next.setMinimumHeight(42); self.btn_next.setStyleSheet("font-weight:bold;")
        self.btn_next.clicked.connect(lambda: self.go_page(1))
        v.addWidget(self.btn_next)
        return w

    def _page_objects(self):
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0)
        self.g_obj = QGroupBox(); lo = QVBoxLayout(self.g_obj)
        self.lbl_obj_hint = QLabel(); self.lbl_obj_hint.setWordWrap(True); self.lbl_obj_hint.setStyleSheet("color:gray;")
        self.rb_cyl = QRadioButton(); self.rb_reg = QRadioButton(); self.rb_cyl.setChecked(True)
        self.kind_group = QButtonGroup(self); self.kind_group.addButton(self.rb_cyl); self.kind_group.addButton(self.rb_reg)
        rad_row = QHBoxLayout(); self.lbl_radius = QLabel()
        self.spn_radius = QDoubleSpinBox(); self.spn_radius.setRange(1.0, 12.0); self.spn_radius.setSingleStep(0.5)
        self.spn_radius.setDecimals(1); self.spn_radius.setSuffix(" mm"); self.spn_radius.setValue(4.0)
        rad_row.addWidget(self.lbl_radius); rad_row.addWidget(self.spn_radius, 1)
        self.btn_auto = QPushButton(); self.btn_auto.clicked.connect(self.auto_detect)
        self.list_obj = QListWidget(); self.list_obj.setMinimumHeight(160)
        self.list_obj.itemChanged.connect(self.on_obj_renamed)
        self.list_obj.currentRowChanged.connect(self.on_obj_selected)
        r1 = QHBoxLayout()
        self.btn_del = QPushButton(); self.btn_del.clicked.connect(self.delete_object)
        self.btn_clear = QPushButton(); self.btn_clear.clicked.connect(self.clear_objects)
        r1.addWidget(self.btn_del); r1.addWidget(self.btn_clear)
        r2 = QHBoxLayout()
        self.btn_save_obj = QPushButton(); self.btn_save_obj.clicked.connect(self.save_objects)
        self.btn_load_obj = QPushButton(); self.btn_load_obj.clicked.connect(self.load_objects)
        r2.addWidget(self.btn_save_obj); r2.addWidget(self.btn_load_obj)
        for x in (self.lbl_obj_hint, self.rb_cyl, self.rb_reg):
            lo.addWidget(x)
        lo.addLayout(rad_row); lo.addWidget(self.btn_auto); lo.addWidget(self.list_obj); lo.addLayout(r1); lo.addLayout(r2)
        v.addWidget(self.g_obj)

        self.g_set = QGroupBox(); form = QFormLayout(self.g_set)
        self.cmb_align = QComboBox()
        for k in ALIGN_MODES:
            self.cmb_align.addItem("", k)
        self.spn_tol = QDoubleSpinBox(); self.spn_tol.setRange(0.005, 1.0); self.spn_tol.setDecimals(3)
        self.spn_tol.setSingleStep(0.01); self.spn_tol.setValue(0.05); self.spn_tol.setSuffix(" mm"); self.spn_tol.setPrefix("± ")
        self.spn_scale = QDoubleSpinBox(); self.spn_scale.setRange(0.0, 2.0); self.spn_scale.setDecimals(2)
        self.spn_scale.setSingleStep(0.05); self.spn_scale.setValue(0.0); self.spn_scale.setSuffix(" mm"); self.spn_scale.setPrefix("± ")
        self.chk_channel = QCheckBox(); self.chk_channel.setChecked(True)
        self.cmb_scope = QComboBox()
        for k in HEAT_SCOPES:
            self.cmb_scope.addItem("", k)
        self.lbl_align = QLabel(); self.lbl_tol = QLabel(); self.lbl_scale = QLabel(); self.lbl_scope = QLabel()
        form.addRow(self.lbl_align, self.cmb_align)
        form.addRow(self.lbl_scope, self.cmb_scope)
        form.addRow(self.lbl_tol, self.spn_tol)
        form.addRow(self.lbl_scale, self.spn_scale)
        form.addRow(self.chk_channel)
        v.addWidget(self.g_set)

        self.btn_run = QPushButton(); self.btn_run.setMinimumHeight(42); self.btn_run.setStyleSheet("font-weight:bold;")
        self.btn_run.clicked.connect(self.start_analysis)
        self.btn_back_files = QPushButton(); self.btn_back_files.clicked.connect(lambda: self.go_page(0))
        v.addWidget(self.btn_run); v.addWidget(self.btn_back_files)
        return w

    def _page_results(self):
        w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0)
        self.g_res = QGroupBox(); lr = QVBoxLayout(self.g_res)
        test_row = QHBoxLayout(); self.lbl_test = QLabel(); self.cmb_test = QComboBox()
        self.cmb_test.currentIndexChanged.connect(self.on_test_changed)
        test_row.addWidget(self.lbl_test); test_row.addWidget(self.cmb_test, 1)
        self.metrics = QLabel("—"); self.metrics.setWordWrap(True); self.metrics.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.table = QTableWidget(); self.table.setMinimumHeight(220)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.lbl_table_note = QLabel(); self.lbl_table_note.setWordWrap(True); self.lbl_table_note.setStyleSheet("color:gray;")
        lr.addLayout(test_row); lr.addWidget(self.metrics); lr.addWidget(self.table); lr.addWidget(self.lbl_table_note)
        v.addWidget(self.g_res)

        self.g_disp = QGroupBox(); ld = QVBoxLayout(self.g_disp)
        vrow = QHBoxLayout(); self.lbl_view = QLabel(); self.cmb_view = QComboBox()
        for k in VIEW_MODES:
            self.cmb_view.addItem("", k)
        self.cmb_view.currentIndexChanged.connect(self.on_view_changed)
        vrow.addWidget(self.lbl_view); vrow.addWidget(self.cmb_view, 1)
        self.btn_save = QPushButton(); self.btn_save.setStyleSheet("font-weight:bold;")
        self.btn_save.clicked.connect(self.ask_and_save)
        self.btn_folder = QPushButton(); self.btn_folder.clicked.connect(self.open_folder)
        self.btn_png = QPushButton(); self.btn_png.clicked.connect(self.save_png_as)
        ld.addLayout(vrow); ld.addWidget(self.btn_save); ld.addWidget(self.btn_folder); ld.addWidget(self.btn_png)
        v.addWidget(self.g_disp)

        self.btn_back_obj = QPushButton(); self.btn_back_obj.setMinimumHeight(40)
        self.btn_back_obj.clicked.connect(lambda: self.go_page(1))
        self.btn_new = QPushButton(); self.btn_new.clicked.connect(lambda: self.go_page(0))
        v.addWidget(self.btn_back_obj); v.addWidget(self.btn_new)
        return w

    # ------------------------------------------------------------------ metin / dil
    def set_status(self, key, **kw):
        self._status = (key, kw)
        self.status.setText(tr(key, **kw))

    def retranslate(self):
        self.setWindowTitle(tr("app_title"))
        self.lbl_lang.setText(tr("language"))
        self.g_ref.setTitle(tr("grp_ref")); self.btn_ref.setText(tr("btn_ref"))
        self.g_tests.setTitle(tr("grp_tests")); self.btn_add.setText(tr("btn_add_tests"))
        self.btn_remove.setText(tr("btn_remove_tests")); self.lbl_tests_hint.setText(tr("tests_hint_dev"))
        self.rb_single.setText(tr("mode_single")); self.rb_multi.setText(tr("mode_multi"))
        self.lbl_device.setText(tr("lbl_device")); self.btn_dev_add.setText(tr("btn_dev_add"))
        self.btn_dev_ren.setText(tr("btn_dev_ren")); self.btn_dev_del.setText(tr("btn_dev_del"))
        self._fill_devices()
        self.btn_next.setText(tr("btn_next"))
        self.g_obj.setTitle(tr("grp_objects")); self.lbl_obj_hint.setText(tr("objects_hint"))
        self.rb_cyl.setText(tr("kind_cylinder")); self.rb_reg.setText(tr("kind_region"))
        self.lbl_radius.setText(tr("region_radius")); self.btn_auto.setText(tr("btn_auto"))
        self.btn_del.setText(tr("btn_del_obj")); self.btn_clear.setText(tr("btn_clear_obj"))
        self.btn_save_obj.setText(tr("btn_save_obj")); self.btn_load_obj.setText(tr("btn_load_obj"))
        self.g_set.setTitle(tr("grp_settings")); self.lbl_align.setText(tr("lbl_align"))
        for i, k in enumerate(ALIGN_MODES):
            self.cmb_align.setItemText(i, tr("align_" + k))
        self.lbl_tol.setText(tr("lbl_tol")); self.lbl_scale.setText(tr("lbl_scale"))
        self.spn_tol.setToolTip(tr("tol_tip")); self.lbl_tol.setToolTip(tr("tol_tip"))
        self.spn_scale.setToolTip(tr("scale_tip")); self.lbl_scale.setToolTip(tr("scale_tip"))
        self.lbl_scope.setText(tr("lbl_scope"))
        for i, k in enumerate(HEAT_SCOPES):
            self.cmb_scope.setItemText(i, tr("scope_" + k))
        self.spn_scale.setSpecialValueText(tr("scale_auto"))
        self.chk_channel.setText(tr("chk_channel")); self.chk_channel.setToolTip(tr("chk_channel_tip"))

        self.btn_back_files.setText(tr("btn_back_files"))
        self.g_res.setTitle(tr("grp_results")); self.lbl_test.setText(tr("lbl_test"))
        self.lbl_table_note.setText(tr("table_note"))
        self.g_disp.setTitle(tr("grp_display")); self.lbl_view.setText(tr("lbl_view"))
        for i, k in enumerate(VIEW_MODES):
            self.cmb_view.setItemText(i, tr("view_" + k))
        self.btn_save.setText(tr("btn_save_results"))
        self.btn_folder.setText(tr("btn_folder")); self.btn_png.setText(tr("btn_png"))
        self.btn_back_obj.setText(tr("btn_back_obj")); self.btn_new.setText(tr("btn_new"))
        self._update_run_text()
        key, kw = self._status
        self.status.setText(tr(key, **kw))
        self._fill_obj_list()
        if self.results:
            self._fill_test_combo()
            self.show_result()
        else:
            self.redraw()
        self._update_steps()

    def change_language(self):
        code = self.lang.currentData()
        i18n.set_language(code)
        QSettings(SETTINGS_ORG, SETTINGS_APP).setValue("language", code)
        self.retranslate()

    def _update_steps(self):
        cur = self.pages.currentIndex()
        parts = []
        for i, key in enumerate(("step_1", "step_2", "step_3")):
            txt = f"{i + 1}  {tr(key)}"
            if i == cur:
                parts.append(f"<span style='background:#2f6bff;color:white;'><b>&nbsp;{txt}&nbsp;</b></span>")
            elif i < cur:
                parts.append(f"<span style='color:#2f6bff'>{txt}</span>")
            else:
                parts.append(f"<span style='color:#999'>{txt}</span>")
        self.lbl_steps.setText("  ›  ".join(parts))

    def _update_run_text(self):
        self.btn_run.setText(tr("btn_run", n=len(self.test_paths)))

    def go_page(self, i):
        if i == 2 and not self.results:
            return
        self.pages.setCurrentIndex(i)
        self._update_steps()
        self._update_buttons()
        if i == 1:
            self.set_status("status_objects", n=len(self.objects))
        elif i == 0:
            self._files_status()
        self.redraw(reset=True)

    def _files_status(self):
        if not self.ref_path:
            self.set_status("status_need_ref")
        elif not self.test_paths:
            self.set_status("status_need_tests")
        else:
            ng = len({g for g, _, _ in self.test_info})
            self.set_status("status_files_ok_dev", n=len(self.test_paths), g=ng)

    def _update_buttons(self):
        busy = self.thread is not None
        self.btn_next.setEnabled(bool(self.ref is not None and self.test_paths) and not busy)
        self.btn_run.setEnabled(bool(self.ref is not None and self.test_paths and self.objects) and not busy)
        for b in (self.btn_ref, self.btn_add, self.btn_remove, self.btn_auto, self.btn_del, self.btn_clear,
                  self.btn_save_obj, self.btn_load_obj, self.btn_back_files, self.btn_back_obj, self.btn_new):
            b.setEnabled(not busy)
        self.list_obj.setEnabled(not busy)
        if hasattr(self, "btn_save"):
            self.btn_save.setEnabled(bool(self.results) and not busy)
            self.btn_folder.setEnabled(self.out_dir is not None and not busy)

    # ------------------------------------------------------------------ 1) dosyalar
    def _start_dir(self):
        return str(Path(self.ref_path).parent) if self.ref_path else str(Path.home())

    def pick_ref(self):
        fn, _ = QFileDialog.getOpenFileName(self, tr("pick_ref_title"), self._start_dir(), "STL (*.stl *.STL)")
        if not fn:
            return
        self.ref_path = fn
        self.ref = None
        self.objects, self.geoms, self.results = [], [], []
        self.lbl_ref.setText(Path(fn).name)
        self._fill_obj_list()
        self._run(tc.load_scan, dict(path=fn), self.on_ref_loaded)

    def on_ref_loaded(self, scan):
        self.ref = scan
        self.lbl_ref.setText(tr("ref_info", name=Path(self.ref_path).name, n=scan.n_cells,
                                area=float(scan.areas.sum())))
        self._files_status()
        self._update_buttons()
        self.redraw(reset=True)

    # ---- cihazlar (gruplar)
    def _all_paths(self):
        return [p for d in self.devices for p in d["paths"]]

    def _sync_tests(self):
        """Cihaz listesinden düz test listesini ve (group no, ad, SpecimenNo) bilgisini üretir."""
        self.test_paths, self.test_info = [], []
        g = 0
        for d in self.devices:
            if not d["paths"]:
                continue
            g += 1
            for k, p in enumerate(d["paths"], 1):
                self.test_paths.append(p)
                self.test_info.append((g, d["name"], k))

    def _fill_devices(self):
        multi = self.rb_multi.isChecked()
        self.cmb_device.blockSignals(True)
        self.cmb_device.clear()
        for i, d in enumerate(self.devices, 1):
            self.cmb_device.addItem(f"G{i} · {d['name']} ({len(d['paths'])})")
        self.cmb_device.setCurrentIndex(min(self.cur_dev, len(self.devices) - 1))
        self.cmb_device.blockSignals(False)
        for w in (self.btn_dev_add, self.btn_dev_del):
            w.setVisible(multi)
        self.btn_dev_del.setEnabled(len(self.devices) > 1)
        self.cmb_device.setEnabled(multi)
        if multi:
            rows = "".join(f"<tr><td><b>G{i}</b>&nbsp;</td><td>{d['name']}&nbsp;</td>"
                           f"<td align='right'>{len(d['paths'])} STL</td></tr>"
                           for i, d in enumerate(self.devices, 1))
            self.lbl_dev_summary.setText(f"<table>{rows}</table>")
            self.lbl_dev_summary.setVisible(True)
        else:
            self.lbl_dev_summary.setVisible(False)

    def on_mode_changed(self, *_):
        if self.rb_single.isChecked() and len(self.devices) > 1:
            if any(d["paths"] for d in self.devices[1:]):
                ans = QMessageBox.question(self, tr("grp_tests"), tr("single_merge_ask"))
                if ans != QMessageBox.Yes:
                    self.rb_multi.blockSignals(True); self.rb_multi.setChecked(True); self.rb_multi.blockSignals(False)
                    return
            self.devices = self.devices[:1]
            self.cur_dev = 0
        self._fill_devices()
        self._fill_tests()

    def on_device_changed(self, i):
        if i >= 0:
            self.cur_dev = i
            self._fill_tests()

    def add_device(self):
        name, ok = QInputDialog.getText(self, tr("btn_dev_add"), tr("dev_name_prompt"),
                                        text=tr("device_default", n=len(self.devices) + 1))
        if not ok or not name.strip():
            return
        self.devices.append({"name": name.strip(), "paths": []})
        self.cur_dev = len(self.devices) - 1
        self.results = []
        self._fill_devices(); self._fill_tests()

    def rename_device(self):
        d = self.devices[self.cur_dev]
        name, ok = QInputDialog.getText(self, tr("btn_dev_ren"), tr("dev_name_prompt"), text=d["name"])
        if ok and name.strip():
            d["name"] = name.strip()
            self._fill_devices(); self._fill_tests()

    def delete_device(self):
        if len(self.devices) <= 1:
            return
        d = self.devices[self.cur_dev]
        if d["paths"]:
            ans = QMessageBox.question(self, tr("btn_dev_del"), tr("dev_del_ask", name=d["name"], n=len(d["paths"])))
            if ans != QMessageBox.Yes:
                return
        del self.devices[self.cur_dev]
        self.cur_dev = max(0, self.cur_dev - 1)
        self._fill_devices(); self._fill_tests()

    def add_tests(self):
        fns, _ = QFileDialog.getOpenFileNames(self, tr("pick_tests_title_dev", name=self.devices[self.cur_dev]["name"]),
                                              self._start_dir(), "STL (*.stl *.STL)")
        if not fns:
            return
        used = set(self._all_paths())
        dev = self.devices[self.cur_dev]
        skipped = []
        for fn in fns:
            if fn == self.ref_path:
                QMessageBox.information(self, tr("grp_tests"), tr("test_is_ref"))
            elif fn in used:
                skipped.append(Path(fn).name)
            else:
                dev["paths"].append(fn)
                used.add(fn)
        dev["paths"].sort(key=_natural_key)
        if skipped:
            QMessageBox.information(self, tr("grp_tests"), tr("test_dup", files="\n".join(skipped)))
        self.results = []
        self._fill_devices(); self._fill_tests()

    def remove_tests(self):
        dev = self.devices[self.cur_dev]
        rows = sorted({i.row() for i in self.list_tests.selectedIndexes()}, reverse=True)
        if not rows:
            rows = list(range(len(dev["paths"])))[::-1]
        for r in rows:
            del dev["paths"][r]
        self.results = []
        self._fill_devices(); self._fill_tests()

    def _fill_tests(self):
        self._sync_tests()
        self.list_tests.clear()
        for k, p in enumerate(self.devices[self.cur_dev]["paths"], 1):
            self.list_tests.addItem(f"{k:>2}.  {Path(p).name}")
        self._update_run_text()
        self._files_status()
        self._update_buttons()

    # ------------------------------------------------------------------ 2) nesneler
    def _fill_obj_list(self):
        self.list_obj.blockSignals(True)
        self.list_obj.clear()
        for k, (o, g) in enumerate(zip(self.objects, self.geoms)):
            if o.kind == "cylinder":
                info = tr("obj_info_cyl", d=2 * g.radius_fit, L=g.length)
            else:
                info = tr("obj_info_reg", r=o.radius)
            it = QListWidgetItem(f"{o.name}")
            it.setToolTip(info)
            it.setFlags(it.flags() | Qt.ItemIsEditable)
            col = QColor(report.OBJ_COLORS[k % len(report.OBJ_COLORS)])
            it.setForeground(QBrush(col.darker(130)))
            if not g.ok:
                it.setText(f"{o.name}")
                it.setToolTip(info + "\n⚠ " + (g.note or tr("obj_geom_weak")))
                it.setBackground(QBrush(QColor("#fff3cd")))
            self.list_obj.addItem(it)
        if self.sel_obj is not None and self.sel_obj < len(self.objects):
            self.list_obj.setCurrentRow(self.sel_obj)
        self.list_obj.blockSignals(False)
        self._update_buttons()

    def _next_name(self, kind):
        base = tr("name_cyl") if kind == "cylinder" else tr("name_reg")
        used = {o.name for o in self.objects}
        k = 1
        while f"{base}{k}" in used:
            k += 1
        return f"{base}{k}"

    def add_object(self, point, kind=None):
        kind = kind or ("cylinder" if self.rb_cyl.isChecked() else "region")
        obj = tc.ObjectDef(self._next_name(kind), kind, [float(x) for x in point], radius=float(self.spn_radius.value()))
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            g = tc.segment_object(self.ref, obj)
        finally:
            QApplication.restoreOverrideCursor()
        if kind == "cylinder" and not g.ok:
            ans = QMessageBox.question(self, tr("grp_objects"), tr("cyl_failed_ask"))
            if ans != QMessageBox.Yes:
                return
        self.objects.append(obj); self.geoms.append(g)
        self.sel_obj = len(self.objects) - 1
        self.results = []
        self._fill_obj_list()
        self.set_status("status_objects", n=len(self.objects))
        self.redraw()

    def on_obj_renamed(self, item):
        r = self.list_obj.row(item)
        if 0 <= r < len(self.objects):
            name = item.text().strip() or self.objects[r].name
            if name in {o.name for i, o in enumerate(self.objects) if i != r}:
                name = self.objects[r].name
            self.objects[r].name = name
            self.list_obj.blockSignals(True); item.setText(name); self.list_obj.blockSignals(False)
            self.redraw()

    def on_obj_selected(self, row):
        self.sel_obj = row if row >= 0 else None
        if self.pages.currentIndex() == 1:
            self.redraw()

    def delete_object(self):
        r = self.list_obj.currentRow()
        if 0 <= r < len(self.objects):
            del self.objects[r]; del self.geoms[r]
            self.sel_obj = None; self.results = []
            self._fill_obj_list(); self.redraw()
            self.set_status("status_objects", n=len(self.objects))

    def clear_objects(self):
        self.objects, self.geoms, self.results = [], [], []
        self.sel_obj = None
        self._fill_obj_list(); self.redraw()
        self.set_status("status_objects", n=0)

    def auto_detect(self):
        if self.ref is None:
            return
        self._run(tc.auto_detect_cylinders, dict(scan=self.ref), self.on_auto_detected)

    def on_auto_detected(self, found):
        if not found:
            QMessageBox.information(self, tr("grp_objects"), tr("auto_none"))
            self.set_status("status_objects", n=len(self.objects))
            return
        added = 0
        for seed, g in found:
            if any(np.linalg.norm(g.top - g2.top) < 2.0 for g2 in self.geoms):
                continue
            o = tc.ObjectDef(self._next_name("cylinder"), "cylinder", [float(x) for x in seed])
            self.objects.append(o); self.geoms.append(g)
            added += 1
        self.results = []
        self._fill_obj_list()
        self.redraw(reset=True)
        self.set_status("auto_found", n=added)

    def save_objects(self):
        if not self.objects:
            return
        start = str(Path(self._start_dir()) / tr("file_objects_json"))
        fn, _ = QFileDialog.getSaveFileName(self, tr("btn_save_obj"), start, "JSON (*.json)")
        if fn:
            if not fn.lower().endswith(".json"):
                fn += ".json"
            tc.save_objects_json(fn, self.objects)
            self.set_status("saved_to", path=fn)

    def load_objects(self):
        if self.ref is None:
            return
        fn, _ = QFileDialog.getOpenFileName(self, tr("btn_load_obj"), self._start_dir(), "JSON (*.json)")
        if not fn:
            return
        try:
            objs = tc.load_objects_json(fn)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, tr("btn_load_obj"), str(exc))
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.objects = objs
            self.geoms = [tc.segment_object(self.ref, o) for o in objs]
        finally:
            QApplication.restoreOverrideCursor()
        self.results = []; self.sel_obj = None
        self._fill_obj_list(); self.redraw(reset=True)
        self.set_status("status_objects", n=len(self.objects))

    def on_pick(self, x, y):
        if self.thread is not None or self.ref is None or self.pages.currentIndex() != 1:
            return
        picker = vtkCellPicker(); picker.SetTolerance(0.0005)
        if not picker.Pick(x, y, 0, self.plotter.renderer):
            return
        if picker.GetCellId() < 0:
            return
        pos = np.array(picker.GetPickPosition())
        # Tıklanan nokta daha önce tanımlanmış bir nesnenin üzerindeyse onu seç
        cid = int(self.ref.tree.query(pos)[1])
        for k, g in enumerate(self.geoms):
            if np.any(g.cells == cid):
                self.sel_obj = k
                self.list_obj.setCurrentRow(k)
                return
        self.add_object(pos)

    # ------------------------------------------------------------------ 3) analiz
    def _settings(self):
        return tc.Settings(align_mode=self.cmb_align.currentData(), tolerance=float(self.spn_tol.value()),
                           scale_mm=float(self.spn_scale.value()), heat_scope=self.cmb_scope.currentData(),
                           exclude_screw_channel=self.chk_channel.isChecked())

    def start_analysis(self):
        if self.thread is not None or self.ref is None or not self.test_paths or not self.objects:
            return
        self.settings = self._settings()
        self.set_status("analyzing", n=len(self.test_paths))
        self._run(_analyze_all, dict(ref=self.ref, objects=list(self.objects), geoms=list(self.geoms),
                                     test_paths=list(self.test_paths), settings=self.settings,
                                     test_info=list(self.test_info)),
                  self.on_analyzed)

    def on_analyzed(self, out):
        self.results, self.errors = out
        if self.errors:
            QMessageBox.warning(self, tr("analysis_error"),
                                "\n\n".join(f"{Path(p).name}: {e}" for p, e in self.errors))
        if not self.results:
            self.set_status("analysis_failed")
            return
        if self.settings.scale_mm <= 0:
            self.scale = report.auto_scale_for(self.results, self.settings.tolerance)
        else:
            self.scale = self.settings.scale_mm
        self.cur = 0
        self._fill_test_combo()
        self.pages.setCurrentIndex(2)
        self._update_steps(); self._update_buttons()
        self.out_dir = None
        self.show_result(reset=True)
        self._update_buttons()
        self.ask_and_save()

    def _fill_test_combo(self):
        self.cmb_test.blockSignals(True)
        self.cmb_test.clear()
        for r in self.results:
            self.cmb_test.addItem(f"G{r.group_no} · {r.group_name} · #{r.specimen_no} · {Path(r.test_path).name}")
        self.cmb_test.setCurrentIndex(min(self.cur, len(self.results) - 1))
        self.cmb_test.blockSignals(False)

    def on_test_changed(self, i):
        if i < 0:
            return
        self.cur = i
        self.show_result()

    def on_view_changed(self, *_):
        self.view_mode = self.cmb_view.currentData()
        self.redraw()

    def show_result(self, reset=False):
        if not self.results:
            return
        r = self.results[self.cur]
        s = r.surface
        html = tr("metrics_html", scope=tr("scope_name_" + r.scope), rmse=r.align.rmse * 1000, ov=100 * r.align.overlap,
                  rms=s["rms_mm"] * 1000, mean=s["mean_mm"] * 1000, mpos=s["mean_pos_mm"] * 1000,
                  mneg=s["mean_neg_mm"] * 1000, p95=s["p95_abs_mm"] * 1000, tol=self.settings.tolerance * 1000,
                  pct=s["within_tol_percent"], matched=s["matched_area_percent"], t=r.processing_time_s)
        if r.warning:
            html = f"<span style='color:#c0392b'>⚠ {r.warning}</span><br>" + html
        self.metrics.setText(html)
        cols = [tr("col_object"), tr("col_d3d"), tr("col_md"), tr("col_bl"), tr("col_ca"),
                tr("col_lateral"), tr("col_angle"), tr("col_tilt_md"), tr("col_tilt_bl"), tr("col_srms"), tr("col_fit")]
        self.table.clear()
        self.table.setColumnCount(len(cols)); self.table.setRowCount(len(r.objects))
        self.table.setHorizontalHeaderLabels(cols)
        for i, o in enumerate(r.objects):
            vals = [o.name, f"{o.d3d_top * 1000:.1f}", f"{o.md_top * 1000:+.1f}", f"{o.bl_top * 1000:+.1f}",
                    f"{o.ca_top * 1000:+.1f}", f"{o.lateral_top * 1000:.1f}",
                    f"{o.axis_angle_deg:.3f}", f"{o.tilt_md_deg:+.3f}", f"{o.tilt_bl_deg:+.3f}",
                    f"{o.surface_rms * 1000:.1f}" if np.isfinite(o.surface_rms) else "—", f"{o.local_rmse * 1000:.1f}"]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if j:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if o.warning:
                    it.setBackground(QBrush(QColor("#fff3cd")))
                    it.setToolTip("⚠ " + o.warning)
                self.table.setItem(i, j, it)
        self.redraw(reset=reset)

    # ------------------------------------------------------------------ çizim
    def redraw(self, reset=False):
        p = self.plotter
        cam = None if reset else p.camera_position
        p.clear(); p.enable_lightkit()
        page = self.pages.currentIndex()
        if self.ref is None:
            p.add_text(tr("view_empty"), position="upper_left", font_size=11, color="white")
            p.render()
            return
        S, e1, e2 = report.view_frame(self.ref)
        if page == 2 and self.results:
            r = self.results[self.cur]
            if self.view_mode == "heat":
                report.add_scoped_heat(p, self.ref, r, self.scale, self.settings.tolerance, bar_color="white")
                report.add_object_marks(p, self.ref, r, font=14, arrows=False)
                p.add_text(tr("heat_title", name=Path(r.test_path).name), position="upper_left", font_size=11, color="white")
            elif self.view_mode == "pairs":
                p.add_mesh(self.ref.mesh, color=report.REF_COLOR, smooth_shading=True, opacity=0.5)
                for g in self.geoms:
                    p.add_mesh(self.ref.mesh.extract_cells(g.cells), color="#7aa2ff", smooth_shading=True)
                report.add_pair_lines(p, r, font=13)
                p.add_text(tr("pairs_title_3d"), position="upper_left", font_size=11, color="white")
            elif self.view_mode == "overlay":
                p.add_mesh(self.ref.mesh, color=report.REF_COLOR, smooth_shading=True)
                p.add_mesh(r.test_mesh_aligned, color=report.TEST_COLOR, opacity=0.45, smooth_shading=True)
                p.add_text(tr("overlay_legend"), position="upper_left", font_size=11, color="white")
            else:
                p.add_mesh(self._colored_ref(), scalars="rgb", rgb=True, smooth_shading=True, opacity=0.85)
                report.add_object_marks(p, self.ref, r, font=14)
                p.add_text(tr("axes_legend"), position="upper_left", font_size=11, color="white")
        elif page == 1:
            p.add_mesh(self._colored_ref(), scalars="rgb", rgb=True, smooth_shading=True)
            if self.geoms:
                report.add_object_marks(p, self.ref, geoms=self.geoms, names=[o.name for o in self.objects],
                                        font=15, text_color="black")
            p.add_text(tr("view_objects_def"), position="upper_left", font_size=11, color="white")
        else:
            p.add_mesh(self.ref.mesh, color=report.REF_COLOR, smooth_shading=True)
            p.add_text(tr("view_ref"), position="upper_left", font_size=11, color="white")
        if cam is None or reset:
            c = np.asarray(self.ref.mesh.center)
            p.camera.focal_point = c
            p.camera.position = c + S * 150
            p.camera.up = e2
            p.reset_camera()
        else:
            p.camera_position = cam
        p.render()

    def _colored_ref(self):
        m = self.ref.mesh.copy()
        rgb = np.tile(np.array([236, 230, 218], np.uint8), (m.n_cells, 1))
        for k, g in enumerate(self.geoms):
            col = report.OBJ_COLORS[k % len(report.OBJ_COLORS)].lstrip("#")
            c = np.array([int(col[i:i + 2], 16) for i in (0, 2, 4)], np.uint8)
            if self.sel_obj is not None and k != self.sel_obj and self.pages.currentIndex() == 1:
                c = (0.55 * c + 0.45 * np.array([236, 230, 218])).astype(np.uint8)
            rgb[g.cells] = c
        m.cell_data["rgb"] = rgb
        return m

    # ------------------------------------------------------------------ çıktılar
    def ask_and_save(self):
        """Kayıt yerini, adı ve kaydedilecek çıktıları sorar (Excel ve/veya ayrıntılı dosyalar)."""
        if not self.results:
            return
        qs = QSettings(SETTINGS_ORG, SETTINGS_APP)
        default_dir = qs.value("last_out_dir", "") or str(Path(self.ref_path).parent)
        if not Path(default_dir).exists():
            default_dir = str(Path(self.ref_path).parent)
        name = f"{Path(self.ref_path).stem}_{tr('xlsx_name')}_{datetime.now():%Y%m%d_%H%M}"
        saved = qs.value("save_items", None)
        if saved is None:
            items = {k for k, d, _ in OUTPUT_ITEMS if d}
        else:
            items = {x for x in str(saved).split(",") if x in ALL_ITEMS}
        want_xlsx = str(qs.value("save_xlsx", "true")).lower() == "true"
        dlg = SaveDialog(self, default_dir, name, want_xlsx, items)
        if dlg.exec() != QDialog.Accepted:
            self.set_status("not_saved")
            return
        qs.setValue("last_out_dir", str(dlg.target().parent))
        qs.setValue("save_items", ",".join(sorted(dlg.items())))
        qs.setValue("save_xlsx", dlg.want_xlsx())
        try:
            self.save_outputs(dlg.target() if dlg.want_xlsx() else None,
                              dlg.extras_dir() if dlg.items() else None, dlg.items())
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, tr("save_title"), tr("save_failed", err=f"{exc}\n{traceback.format_exc(limit=3)}"))
            return
        self._update_buttons()

    def save_outputs(self, xlsx_path=None, extras_dir=None, items=None):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        saved = []
        try:
            if xlsx_path is not None:
                xlsx_path = Path(xlsx_path)
                excel_export.write_study_xlsx(xlsx_path, self.ref_path, self.results, self.settings)
                self.status.setText(tr("stats_running")); QApplication.processEvents()
                try:
                    stats_export.add_stats_sheet(xlsx_path)
                except Exception as exc:  # noqa: BLE001
                    QMessageBox.warning(self, tr("save_title"), tr("stats_failed", err=exc))
                saved.append(str(xlsx_path))
                self.out_dir = xlsx_path.parent
            if extras_dir is not None and items:
                save_all(extras_dir, self.ref, self.ref_path, self.objects, self.geoms, self.results, self.settings,
                         self.scale, items=items,
                         progress=lambda m: (self.status.setText(m), QApplication.processEvents()))
                saved.append(str(extras_dir))
                self.out_dir = Path(extras_dir)
        finally:
            QApplication.restoreOverrideCursor()
        self.set_status("saved_xlsx", path="\n".join(saved))

    def open_folder(self):
        if not self.out_dir:
            return
        p = str(self.out_dir)
        if sys.platform == "darwin":
            subprocess.Popen(["open", p])
        elif os.name == "nt":
            os.startfile(p)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", p])

    def save_png_as(self):
        fn, _ = QFileDialog.getSaveFileName(self, tr("btn_png"), str(Path(self._start_dir()) / "screen.png"), "PNG (*.png)")
        if not fn:
            return
        if not fn.lower().endswith(".png"):
            fn += ".png"
        s = self.plotter.interactor.size()
        self.plotter.screenshot(fn, window_size=(max(s.width(), 1200) * 2, max(s.height(), 900) * 2))
        QMessageBox.information(self, "PNG", tr("saved_msg", path=fn))

    # ------------------------------------------------------------------ arka plan işi
    def _run(self, fn, kwargs, on_done):
        self.thread = QThread(self)
        self.worker = Worker(fn, kwargs)
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.progress.connect(self.status.setText)
        self._pending = None
        self.worker.finished.connect(lambda res: setattr(self, "_pending", (on_done, res)))
        self.worker.failed.connect(lambda msg: setattr(self, "_pending", (self.on_failed, msg)))
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.thread.finished.connect(self._thread_done)
        self._freeze(True)
        self._update_buttons()
        QApplication.setOverrideCursor(Qt.BusyCursor)
        self.thread.start()

    def _freeze(self, frozen):
        self.plotter.interactor.setUpdatesEnabled(not frozen)
        self.plotter.interactor.setEnabled(not frozen)

    def _thread_done(self):
        self.thread.wait()
        self.thread.deleteLater()
        self.thread = None
        QApplication.restoreOverrideCursor()
        self._freeze(False)
        self._update_buttons()
        pending, self._pending = getattr(self, "_pending", None), None
        if pending:
            fn, arg = pending
            fn(arg)

    def on_failed(self, msg):
        self.set_status("analysis_failed")
        QMessageBox.critical(self, tr("analysis_error"), msg)

    def closeEvent(self, ev):
        self.plotter.close()
        ev.accept()


# ============================================================================
# Çıktıların kaydı (arayüz ve komut satırı ortak)
# ============================================================================

# Kaydedilebilecek ayrıntılı çıktılar: (anahtar, varsayılan, grup)
OUTPUT_ITEMS = [
    ("png_heat", True, "img"), ("png_pairs", True, "img"), ("png_axes", True, "img"), ("png_overlay", False, "img"),
    ("png_def", True, "img"),
    ("csv_test", False, "data"), ("csv_summary", False, "data"), ("matrix", False, "data"),
    ("objects_json", True, "data"), ("aligned_stl", False, "data"), ("cells_csv", False, "data"),
]
ALL_ITEMS = {k for k, _, _ in OUTPUT_ITEMS}
PER_TEST_ITEMS = {"png_heat", "png_pairs", "png_axes", "png_overlay", "csv_test", "matrix", "aligned_stl", "cells_csv"}


def save_all(out_dir, ref, ref_path, objects, geoms, results, settings, scale, save_aligned=True,
             cells_csv=False, png=True, progress=None, prefix="", items=None):
    """Ayrıntılı çıktıları kaydeder. items: kaydedilecek OUTPUT_ITEMS anahtarları (None = eski parametrelerden).
    prefix: üst klasördeki özet dosyalarının başına eklenecek ad (ör. "Calisma1_")."""
    if items is None:
        items = {"csv_test", "csv_summary", "matrix", "objects_json"}
        if png:
            items |= {"png_heat", "png_pairs", "png_axes", "png_overlay", "png_def"}
        if save_aligned:
            items.add("aligned_stl")
        if cells_csv:
            items.add("cells_csv")
    items = set(items)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    say = progress or (lambda m: None)
    if "objects_json" in items:
        tc.save_objects_json(out_dir / (prefix + tr("file_objects_json")), objects)
    obj_rows, surf_rows, pair_rows = [], [], []
    for r in results:
        rows = tc.object_rows(ref_path, r)
        srow = tc.surface_row(ref_path, r, settings)
        prs = [{"reference": Path(ref_path).name, "test": Path(r.test_path).name, **p} for p in r.pairs]
        if hasattr(r, "group_no"):
            extra = {"group_no": r.group_no, "device": r.group_name, "SpecimenNo": r.specimen_no}
            rows = [{**extra, **x} for x in rows]
            srow = {**extra, **srow}
            prs = [{**extra, **x} for x in prs]
        obj_rows += rows
        surf_rows.append(srow)
        pair_rows += prs
        if not (items & PER_TEST_ITEMS):
            continue
        gp = f"G{r.group_no}_{r.specimen_no:02d}_" if hasattr(r, "group_no") else ""
        sub = out_dir / (gp + Path(r.test_path).stem)
        sub.mkdir(exist_ok=True)
        say(tr("saving_png", name=Path(r.test_path).name))
        if "csv_test" in items:
            tc.write_rows(sub / tr("file_obj_csv"), rows)
            tc.write_rows(sub / tr("file_surface_csv"), [srow])
            tc.write_rows(sub / tr("file_pairs_csv"), prs)
        if "matrix" in items:
            tc.write_matrix(sub / tr("file_matrix"), r)
        if "aligned_stl" in items:
            r.test_mesh_aligned.save(str(sub / tr("file_aligned", name=Path(r.test_path).stem)), binary=True)
        if "cells_csv" in items:
            tc.write_cell_csv(sub / tr("file_cells"), ref, r)
        if "png_heat" in items:
            report.render_heatmap_png(sub / tr("file_heat"), ref, r, scale, settings.tolerance, geoms=geoms)
        if "png_pairs" in items and len(r.objects) >= 2:
            report.render_pairs_png(sub / tr("file_pairs_png"), ref, r)
        if "png_overlay" in items:
            report.render_overlay_png(sub / tr("file_overlay"), ref, r)
        if "png_axes" in items:
            report.render_objects_png(sub / tr("file_axes"), ref, r, geoms)
    if "csv_summary" in items:
        tc.write_rows(out_dir / (prefix + tr("file_sum_obj")), obj_rows)
        tc.write_rows(out_dir / (prefix + tr("file_sum_surface")), surf_rows)
        tc.write_rows(out_dir / (prefix + tr("file_sum_pairs")), pair_rows)
        tc.write_rows(out_dir / (prefix + tr("file_sum_stats")), tc.descriptive_stats(obj_rows, surf_rows))
    if "png_def" in items:
        report.render_definition_png(out_dir / (prefix + tr("file_def_png")), ref, objects, geoms)
    return out_dir


# ============================================================================

def selftest(ref_path, test_path):
    """Kurulum doğrulaması: arayüz açmadan otomatik nesne bulma + analiz + rapor."""
    import tempfile
    pv.OFF_SCREEN = True
    ref = tc.load_scan(ref_path, print)
    found = tc.auto_detect_cylinders(ref, print)
    objects = [tc.ObjectDef(f"{tr('name_cyl')}{i + 1}", "cylinder", [float(x) for x in s]) for i, (s, _) in enumerate(found)]
    geoms = [g for _, g in found]
    st = tc.Settings()
    res = tc.analyze_test(ref, objects, geoms, test_path, st, progress=print)
    out = Path(tempfile.mkdtemp(prefix="dta_selftest_"))
    res.group_no, res.group_name, res.specimen_no = 1, "selftest", 1
    save_all(out, ref, ref_path, objects, geoms, [res], st, 0.2, progress=print, prefix="selftest_")
    excel_export.write_study_xlsx(out / "selftest.xlsx", ref_path, [res], st)
    stats_export.add_stats_sheet(out / "selftest.xlsx")
    print(f"SELFTEST OK  objects={len(objects)}  rms={res.surface['rms_mm']:.4f}  out={out}")
    return 0


def main():
    if len(sys.argv) >= 4 and sys.argv[1] == "--selftest":
        return selftest(sys.argv[2], sys.argv[3])
    pv.global_theme.allow_empty_mesh = True
    app = QApplication(sys.argv)
    icon = QIcon()
    for sz in (64, 128, 256, 512):
        f = resource_path("assets", f"icon_{sz}.png")
        if f.exists():
            icon.addFile(str(f))
    app.setWindowIcon(icon)
    app.setApplicationDisplayName(APP_NAME)
    saved = QSettings(SETTINGS_ORG, SETTINGS_APP).value("language", "tr")
    i18n.set_language(saved if saved in i18n.LANGUAGES else "tr")
    w = MainWindow(); w.show()
    return app.exec()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception:
        (log_dir() / "startup_error.log").write_text(traceback.format_exc(), encoding="utf-8")
        raise
