from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QTableWidgetItem, QHeaderView, QAbstractItemView


RIGHT_VCENTER = Qt.AlignmentFlag(
    int(Qt.AlignmentFlag.AlignAbsolute)
    | int(Qt.AlignmentFlag.AlignRight)
    | int(Qt.AlignmentFlag.AlignVCenter)
)
CENTER_VCENTER = Qt.AlignmentFlag(
    int(Qt.AlignmentFlag.AlignCenter) | int(Qt.AlignmentFlag.AlignVCenter)
)


def create_text_item(text):
    item = QTableWidgetItem(str(text) if text is not None else "")
    item.setTextAlignment(RIGHT_VCENTER)
    return item


def create_number_item(text):
    item = QTableWidgetItem(str(text) if text is not None else "")
    item.setTextAlignment(RIGHT_VCENTER)
    return item


def create_center_item(text):
    item = QTableWidgetItem(str(text) if text is not None else "")
    item.setTextAlignment(CENTER_VCENTER)
    return item


def setup_table(table, column_widths=None, stretch_columns=None):
    table.horizontalHeader().setDefaultAlignment(RIGHT_VCENTER)
    table.setAlternatingRowColors(True)
    configure_table_sizing(
        table, column_widths=column_widths, stretch_columns=stretch_columns
    )


def setup_rtl_table(table):
    table.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    table.horizontalHeader().setDefaultAlignment(RIGHT_VCENTER)


def fill_table_columns(table):
    """عرض ستون‌ها را طوری تنظیم می‌کند که کل عرض جدول پر شود."""
    if table.property("_cols_user_resized"):
        return
    weights = table.property("_col_weights")
    if not weights:
        return
    col_count = table.columnCount()
    if col_count <= 0:
        return

    viewport_w = table.viewport().width()
    if viewport_w < 80:
        # هنوز layout نشده
        return

    total = float(sum(weights)) or 1.0
    raw = [max(50, int(viewport_w * (w / total))) for w in weights[:col_count]]
    while len(raw) < col_count:
        raw.append(80)
    diff = viewport_w - sum(raw) - 2
    widest = max(range(len(raw)), key=lambda i: weights[i] if i < len(weights) else 0)
    raw[widest] = max(50, raw[widest] + diff)

    table._is_filling_cols = True
    try:
        header = table.horizontalHeader()
        for i in range(col_count):
            # Interactive می‌ماند تا کاربر بتواند بکشد
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
            table.setColumnWidth(i, raw[i])
    finally:
        table._is_filling_cols = False


def configure_table_sizing(
    table,
    row_height=30,
    column_widths=None,
    stretch=True,
    stretch_columns=None,
):
    """
    جدول تمام عرض را پر می‌کند؛ نسبت ستون‌ها از column_widths می‌آید.
    کاربر می‌تواند لبه ستون را بکشد؛ بعد از آن دیگر خودکار تغییر نمی‌کند.
    """
    table.verticalHeader().setDefaultSectionSize(row_height)
    table.verticalHeader().setVisible(False)
    table.setWordWrap(False)
    table.setTextElideMode(Qt.TextElideMode.ElideRight)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
    table.setShowGrid(True)

    header = table.horizontalHeader()
    header.setMinimumHeight(34)
    header.setDefaultAlignment(RIGHT_VCENTER)
    header.setCascadingSectionResizes(False)
    header.setMinimumSectionSize(50)
    header.setStretchLastSection(False)
    header.setSectionsMovable(False)

    col_count = table.columnCount()
    if col_count <= 0:
        return

    if not column_widths:
        weights = [100] * col_count
    else:
        weights = [max(40, int(w)) for w in column_widths[:col_count]]
        while len(weights) < col_count:
            weights.append(90)

    table.setProperty("_col_weights", weights)
    table.setProperty("_cols_user_resized", False)
    table._is_filling_cols = False

    for i in range(col_count):
        header.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)
        table.setColumnWidth(i, weights[i])

    def _on_section_resized(index, old, new):
        if getattr(table, "_is_filling_cols", False):
            return
        table.setProperty("_cols_user_resized", True)

    try:
        header.sectionResized.disconnect()
    except Exception:
        pass
    header.sectionResized.connect(_on_section_resized)

    # چند بار تلاش تا بعد از layout واقعی عرض درست شود
    for delay in (0, 20, 50, 100, 200, 400):
        QTimer.singleShot(delay, lambda t=table: fill_table_columns(t))

    if not getattr(table, "_fill_width_hooked", False):
        table._fill_width_hooked = True
        _orig = table.resizeEvent

        def _resize_event(event, _o=_orig, _t=table):
            if _o is not None:
                _o(event)
            if not _t.property("_cols_user_resized"):
                QTimer.singleShot(0, lambda: fill_table_columns(_t))

        table.resizeEvent = _resize_event

        _orig_show = table.showEvent

        def _show_event(event, _o=_orig_show, _t=table):
            if _o is not None:
                _o(event)
            if not _t.property("_cols_user_resized"):
                for d in (0, 50, 150):
                    QTimer.singleShot(d, lambda: fill_table_columns(_t))

        table.showEvent = _show_event
