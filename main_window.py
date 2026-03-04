"""PySide6 main window — 3-tab interface for InvokeVault."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal, QSortFilterProxyModel
from PySide6.QtGui import QStandardItemModel, QStandardItem
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSplitter,
    QStatusBar,
    QTabWidget,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from invoke_db import InvokePrompt, DBStats, load_prompts
from vault_bridge import VaultPrompt, load_via_api, load_from_csv
from comparison import ComparisonResult, compare
from export_csv import export


# ── Worker threads ──────────────────────────────────────────────────────


class LoadDBWorker(QThread):
    finished = Signal(list, object)  # prompts, stats
    error = Signal(str)

    def __init__(self, db_path: Path):
        super().__init__()
        self.db_path = db_path

    def run(self):
        try:
            prompts, stats = load_prompts(self.db_path)
            self.finished.emit(prompts, stats)
        except Exception as e:
            self.error.emit(str(e))


class LoadVaultAPIWorker(QThread):
    finished = Signal(list)
    error = Signal(str)

    def run(self):
        try:
            self.finished.emit(load_via_api())
        except Exception as e:
            self.error.emit(str(e))


class LoadVaultCSVWorker(QThread):
    finished = Signal(list)
    error = Signal(str)

    def __init__(self, csv_path: Path):
        super().__init__()
        self.csv_path = csv_path

    def run(self):
        try:
            self.finished.emit(load_from_csv(self.csv_path))
        except Exception as e:
            self.error.emit(str(e))


# ── Main Window ─────────────────────────────────────────────────────────


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("InvokeVault")
        self.resize(1100, 720)

        # State
        self._invoke_prompts: list[InvokePrompt] = []
        self._vault_prompts: list[VaultPrompt] = []
        self._comparison: ComparisonResult | None = None
        self._db_stats: DBStats | None = None
        self._worker: QThread | None = None

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        # ── Top bar: DB file picker ──
        top = QHBoxLayout()
        top.addWidget(QLabel("InvokeAI DB:"))
        self._db_path_edit = QLineEdit()
        self._db_path_edit.setPlaceholderText("Path to invokeai.db")
        top.addWidget(self._db_path_edit, 1)
        browse_btn = QPushButton("Browse…")
        browse_btn.clicked.connect(self._browse_db)
        top.addWidget(browse_btn)
        load_btn = QPushButton("Load")
        load_btn.clicked.connect(self._load_db)
        top.addWidget(load_btn)
        root.addLayout(top)

        # ── Tabs ──
        self._tabs = QTabWidget()
        root.addWidget(self._tabs, 1)

        self._build_tab_invoke()
        self._build_tab_crosscheck()
        self._build_tab_export()

        # ── Status bar ──
        self._progress = QProgressBar()
        self._progress.setMaximumWidth(200)
        self._progress.setRange(0, 0)  # indeterminate
        self._progress.hide()
        sb = QStatusBar()
        sb.addPermanentWidget(self._progress)
        self.setStatusBar(sb)

    # ── Tab 1: InvokeAI Prompts ─────────────────────────────────────────

    def _build_tab_invoke(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)

        # Stats
        self._invoke_stats = QLabel("Load a database to see stats.")
        lay.addWidget(self._invoke_stats)

        # Filter row
        filt = QHBoxLayout()
        filt.addWidget(QLabel("Search:"))
        self._invoke_search = QLineEdit()
        self._invoke_search.setPlaceholderText("Filter prompts…")
        self._invoke_search.textChanged.connect(self._apply_invoke_filter)
        filt.addWidget(self._invoke_search, 1)
        filt.addWidget(QLabel("Mode:"))
        self._invoke_mode_combo = QComboBox()
        self._invoke_mode_combo.addItem("All")
        self._invoke_mode_combo.currentTextChanged.connect(self._apply_invoke_filter)
        filt.addWidget(self._invoke_mode_combo)
        lay.addLayout(filt)

        # Table + detail splitter
        splitter = QSplitter(Qt.Orientation.Vertical)

        self._invoke_model = QStandardItemModel()
        self._invoke_model.setHorizontalHeaderLabels(
            ["Prompt", "Count", "Primary Mode", "Models", "First Used", "Last Used"]
        )
        self._invoke_proxy = QSortFilterProxyModel()
        self._invoke_proxy.setSourceModel(self._invoke_model)
        self._invoke_proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._invoke_proxy.setFilterKeyColumn(0)

        self._invoke_table = QTableView()
        self._invoke_table.setModel(self._invoke_proxy)
        self._invoke_table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self._invoke_table.setSortingEnabled(True)
        self._invoke_table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self._invoke_table.verticalHeader().setVisible(False)
        self._invoke_table.selectionModel().selectionChanged.connect(self._invoke_sel_changed)
        splitter.addWidget(self._invoke_table)

        self._invoke_detail = QPlainTextEdit()
        self._invoke_detail.setReadOnly(True)
        self._invoke_detail.setPlaceholderText("Select a prompt to see full text")
        splitter.addWidget(self._invoke_detail)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)

        lay.addWidget(splitter, 1)
        self._tabs.addTab(tab, "InvokeAI Prompts")

    # ── Tab 2: Cross-Check ──────────────────────────────────────────────

    def _build_tab_crosscheck(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)

        # Vault load buttons
        btn_row = QHBoxLayout()
        api_btn = QPushButton("Load Vault via API")
        api_btn.clicked.connect(self._load_vault_api)
        btn_row.addWidget(api_btn)
        csv_btn = QPushButton("Load Vault from CSV…")
        csv_btn.clicked.connect(self._load_vault_csv)
        btn_row.addWidget(csv_btn)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        # Stats
        self._cc_stats = QLabel("Load InvokeAI DB and Vault to cross-check.")
        lay.addWidget(self._cc_stats)

        # Toggle buttons
        toggle_row = QHBoxLayout()
        self._cc_btn_missing = QPushButton("Missing from Vault")
        self._cc_btn_missing.setCheckable(True)
        self._cc_btn_missing.setChecked(True)
        self._cc_btn_missing.clicked.connect(lambda: self._cc_show("missing"))
        toggle_row.addWidget(self._cc_btn_missing)
        self._cc_btn_both = QPushButton("Already in Vault")
        self._cc_btn_both.setCheckable(True)
        self._cc_btn_both.clicked.connect(lambda: self._cc_show("both"))
        toggle_row.addWidget(self._cc_btn_both)
        self._cc_btn_vault_only = QPushButton("Vault-Only")
        self._cc_btn_vault_only.setCheckable(True)
        self._cc_btn_vault_only.clicked.connect(lambda: self._cc_show("vault_only"))
        toggle_row.addWidget(self._cc_btn_vault_only)
        toggle_row.addStretch()
        lay.addLayout(toggle_row)

        # Table + detail
        splitter = QSplitter(Qt.Orientation.Vertical)

        self._cc_model = QStandardItemModel()
        self._cc_table = QTableView()
        self._cc_table.setModel(self._cc_model)
        self._cc_table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self._cc_table.setSortingEnabled(True)
        self._cc_table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self._cc_table.verticalHeader().setVisible(False)
        splitter.addWidget(self._cc_table)

        self._cc_detail = QPlainTextEdit()
        self._cc_detail.setReadOnly(True)
        splitter.addWidget(self._cc_detail)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 1)
        lay.addWidget(splitter, 1)

        self._tabs.addTab(tab, "Cross-Check")

    # ── Tab 3: Export ───────────────────────────────────────────────────

    def _build_tab_export(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)

        # Radio buttons
        grp = QGroupBox("Export scope")
        grp_lay = QHBoxLayout(grp)
        self._radio_all = QRadioButton("Export All InvokeAI Prompts")
        self._radio_all.setChecked(True)
        self._radio_all.toggled.connect(self._refresh_export_preview)
        grp_lay.addWidget(self._radio_all)
        self._radio_missing = QRadioButton("Export Only Missing from Vault")
        grp_lay.addWidget(self._radio_missing)
        lay.addWidget(grp)

        # Preview table
        self._export_model = QStandardItemModel()
        self._export_model.setHorizontalHeaderLabels(["Title", "Modality", "Tags", "Prompt"])
        self._export_table = QTableView()
        self._export_table.setModel(self._export_model)
        self._export_table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self._export_table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self._export_table.verticalHeader().setVisible(False)
        lay.addWidget(self._export_table, 1)

        # Export button
        self._export_btn = QPushButton("Export to CSV…")
        self._export_btn.clicked.connect(self._do_export)
        lay.addWidget(self._export_btn)

        self._tabs.addTab(tab, "Export")

    # ── Actions ─────────────────────────────────────────────────────────

    def _browse_db(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select InvokeAI Database", "", "SQLite databases (*.db)"
        )
        if path:
            self._db_path_edit.setText(path)

    def _load_db(self):
        path = self._db_path_edit.text().strip()
        if not path:
            return
        self._busy(True)
        w = LoadDBWorker(Path(path))
        w.finished.connect(self._on_db_loaded)
        w.error.connect(self._on_error)
        self._start_worker(w)

    def _on_db_loaded(self, prompts: list[InvokePrompt], stats: DBStats):
        self._invoke_prompts = prompts
        self._db_stats = stats
        self._busy(False)
        self._invoke_stats.setText(
            f"Total images: {stats.total_images:,}  |  "
            f"Unique prompts: {stats.unique_prompts:,}  |  "
            f"With metadata: {stats.images_with_metadata:,}  |  "
            f"NULL metadata: {stats.null_metadata}"
        )
        # Populate mode combo
        modes = sorted({m for p in prompts for m in p.generation_modes})
        self._invoke_mode_combo.blockSignals(True)
        self._invoke_mode_combo.clear()
        self._invoke_mode_combo.addItem("All")
        self._invoke_mode_combo.addItems(modes)
        self._invoke_mode_combo.blockSignals(False)

        self._populate_invoke_table(prompts)
        self._run_comparison_if_ready()
        self._refresh_export_preview()
        self.statusBar().showMessage(f"Loaded {len(prompts):,} unique prompts.", 5000)

    def _populate_invoke_table(self, prompts: list[InvokePrompt]):
        m = self._invoke_model
        m.setRowCount(0)
        for p in prompts:
            row = [
                QStandardItem(p.prompt_text[:120]),
                _int_item(p.generation_count),
                QStandardItem(p.generation_modes[0] if p.generation_modes else ""),
                QStandardItem(", ".join(p.models)),
                QStandardItem(p.first_used[:19]),
                QStandardItem(p.last_used[:19]),
            ]
            # Store full prompt for detail pane
            row[0].setData(p.prompt_text, Qt.ItemDataRole.UserRole)
            row[0].setData(p.negative_prompt, Qt.ItemDataRole.UserRole + 1)
            m.appendRow(row)
        self._invoke_table.resizeColumnsToContents()
        hdr = self._invoke_table.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)

    def _apply_invoke_filter(self):
        text = self._invoke_search.text()
        mode = self._invoke_mode_combo.currentText()
        # Text filter on prompt column
        self._invoke_proxy.setFilterFixedString(text)
        # Mode filter — re-populate if needed
        if mode == "All":
            self._invoke_proxy.setFilterKeyColumn(0)
            self._invoke_proxy.setFilterFixedString(text)
        else:
            # Chain: show only rows where column-2 (Primary Mode) matches,
            # AND column-0 contains search text.  QSortFilterProxyModel only
            # supports one column, so we do a quick manual approach.
            self._invoke_model.setRowCount(0)
            filtered = self._invoke_prompts
            if mode != "All":
                filtered = [p for p in filtered if mode in p.generation_modes]
            self._populate_invoke_table(filtered)
            self._invoke_proxy.setFilterFixedString(text)

    def _invoke_sel_changed(self):
        idxs = self._invoke_table.selectionModel().selectedRows()
        if not idxs:
            return
        src = self._invoke_proxy.mapToSource(idxs[0])
        item = self._invoke_model.item(src.row(), 0)
        full = item.data(Qt.ItemDataRole.UserRole)
        neg = item.data(Qt.ItemDataRole.UserRole + 1)
        detail = full or ""
        if neg:
            detail += f"\n\n--- Negative Prompt ---\n{neg}"
        self._invoke_detail.setPlainText(detail)

    # ── Vault loading ───────────────────────────────────────────────────

    def _load_vault_api(self):
        self._busy(True)
        w = LoadVaultAPIWorker()
        w.finished.connect(self._on_vault_loaded)
        w.error.connect(self._on_error)
        self._start_worker(w)

    def _load_vault_csv(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select Vault CSV", "", "CSV files (*.csv)"
        )
        if not path:
            return
        self._busy(True)
        w = LoadVaultCSVWorker(Path(path))
        w.finished.connect(self._on_vault_loaded)
        w.error.connect(self._on_error)
        self._start_worker(w)

    def _on_vault_loaded(self, prompts: list[VaultPrompt]):
        self._vault_prompts = prompts
        self._busy(False)
        self.statusBar().showMessage(f"Loaded {len(prompts):,} Vault prompts.", 5000)
        self._run_comparison_if_ready()
        self._refresh_export_preview()

    # ── Comparison ──────────────────────────────────────────────────────

    def _run_comparison_if_ready(self):
        if not self._invoke_prompts or not self._vault_prompts:
            return
        self._comparison = compare(self._invoke_prompts, self._vault_prompts)
        c = self._comparison
        self._cc_stats.setText(
            f"In Both: {len(c.in_both):,}  |  "
            f"Missing from Vault: {len(c.invoke_only):,}  |  "
            f"Vault-Only: {len(c.vault_only):,}"
        )
        self._cc_show("missing")

    def _cc_show(self, view: str):
        # Update toggle states
        self._cc_btn_missing.setChecked(view == "missing")
        self._cc_btn_both.setChecked(view == "both")
        self._cc_btn_vault_only.setChecked(view == "vault_only")

        if not self._comparison:
            return

        m = self._cc_model
        m.clear()

        if view == "vault_only":
            m.setHorizontalHeaderLabels(["Title", "Prompt", "Modality", "Tags"])
            for v in self._comparison.vault_only:
                row = [
                    QStandardItem(v.title),
                    QStandardItem(v.concise[:120]),
                    QStandardItem(v.modality),
                    QStandardItem(", ".join(v.tags)),
                ]
                row[1].setData(v.concise, Qt.ItemDataRole.UserRole)
                m.appendRow(row)
        else:
            items = (
                self._comparison.invoke_only if view == "missing"
                else self._comparison.in_both
            )
            m.setHorizontalHeaderLabels(
                ["Prompt", "Count", "Primary Mode", "Models", "First Used"]
            )
            for p in items:
                row = [
                    QStandardItem(p.prompt_text[:120]),
                    _int_item(p.generation_count),
                    QStandardItem(p.generation_modes[0] if p.generation_modes else ""),
                    QStandardItem(", ".join(p.models)),
                    QStandardItem(p.first_used[:19]),
                ]
                row[0].setData(p.prompt_text, Qt.ItemDataRole.UserRole)
                m.appendRow(row)

        self._cc_table.resizeColumnsToContents()
        hdr = self._cc_table.horizontalHeader()
        if m.columnCount():
            hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)

        # Reconnect selection
        try:
            self._cc_table.selectionModel().selectionChanged.disconnect()
        except RuntimeError:
            pass
        self._cc_table.selectionModel().selectionChanged.connect(self._cc_sel_changed)
        self._cc_detail.clear()

    def _cc_sel_changed(self):
        idxs = self._cc_table.selectionModel().selectedRows()
        if not idxs:
            return
        # Full text is stored in UserRole of the first/second column depending on view
        for col in (0, 1):
            item = self._cc_model.item(idxs[0].row(), col)
            full = item.data(Qt.ItemDataRole.UserRole) if item else None
            if full:
                self._cc_detail.setPlainText(full)
                return

    # ── Export ──────────────────────────────────────────────────────────

    def _refresh_export_preview(self):
        prompts = self._get_export_prompts()
        m = self._export_model
        m.setRowCount(0)
        if not prompts:
            return

        from collections import defaultdict
        counters: dict[str, int] = defaultdict(int)
        sorted_p = sorted(prompts, key=lambda p: p.first_used)
        for p in sorted_p:
            mode = p.generation_modes[0] if p.generation_modes else "unknown"
            counters[mode] += 1
            from export_csv import build_tags
            row = [
                QStandardItem(f"{mode}_{counters[mode]:03d}"),
                QStandardItem("Image"),
                QStandardItem(build_tags(p)),
                QStandardItem(p.prompt_text[:120]),
            ]
            m.appendRow(row)
        self._export_table.resizeColumnsToContents()
        hdr = self._export_table.horizontalHeader()
        if m.columnCount():
            hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

    def _get_export_prompts(self) -> list[InvokePrompt]:
        if self._radio_all.isChecked():
            return self._invoke_prompts
        if self._comparison:
            return self._comparison.invoke_only
        return self._invoke_prompts

    def _do_export(self):
        prompts = self._get_export_prompts()
        if not prompts:
            QMessageBox.information(self, "Nothing to export", "No prompts loaded.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", "invoke_prompts.csv", "CSV files (*.csv)"
        )
        if not path:
            return
        count = export(prompts, Path(path))
        QMessageBox.information(
            self, "Export Complete", f"Exported {count:,} prompts to:\n{path}"
        )

    # ── Helpers ─────────────────────────────────────────────────────────

    def _start_worker(self, worker: QThread):
        self._worker = worker
        worker.finished.connect(lambda *_: self._busy(False))
        worker.start()

    def _busy(self, busy: bool):
        self._progress.setVisible(busy)

    def _on_error(self, msg: str):
        self._busy(False)
        QMessageBox.critical(self, "Error", msg)


def _int_item(value: int) -> QStandardItem:
    """QStandardItem that sorts numerically."""
    item = QStandardItem()
    item.setData(value, Qt.ItemDataRole.DisplayRole)
    return item
