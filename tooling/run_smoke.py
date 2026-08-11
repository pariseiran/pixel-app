from PyQt6.QtWidgets import QApplication
from main_window import MainWindow

app = QApplication([])
win = MainWindow()
print('WINDOW_CREATED')
widgets = ['dashboard','persons_widget','products_widget','warehouse_widget','sales_widget','purchases_widget','reports_widget','finance_widget','users_widget']
for w in widgets:
    obj = getattr(win, w, None)
    print(w, 'exists', bool(obj))
    if obj is None:
        continue
    if hasattr(obj, 'load_data'):
        try:
            obj.load_data()
            print(w, 'load_data OK')
        except Exception as e:
            print(w, 'load_data ERR', repr(e))
    if hasattr(obj, 'get_add_dialog'):
        try:
            dlg = obj.get_add_dialog()
            print(w, 'get_add_dialog OK', type(dlg))
            try:
                dlg.deleteLater()
            except Exception:
                pass
        except Exception as e:
            print(w, 'get_add_dialog ERR', repr(e))

# Try person dialog directly
try:
    from views.persons_dialog import PersonDialog
    pd = PersonDialog(parent=win)
    print('PersonDialog OK')
    pd.deleteLater()
except Exception as e:
    print('PersonDialog ERR', repr(e))

win.deleteLater()
app.quit()
