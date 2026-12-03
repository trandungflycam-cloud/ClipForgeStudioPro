"""Run on GitHub Windows with QT_QPA_PLATFORM=offscreen."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication
from main import Editor
from studio_ui import wheel_rgb
app=QApplication([]);w=Editor();w.show();app.processEvents()
from pathlib import Path
import tempfile
from PySide6.QtGui import QPixmap,QColor
from resolve_ui import PAGE_PROFILES
assert w.workspaces.checkedId()==2
for i,(_,lib,tab,pool,source,where,timeline) in enumerate(PAGE_PROFILES):
    w.workspaces.button(i).click();app.processEvents()
    assert w.inspector.currentIndex()==tab and w.library.currentIndex()==lib
    assert w.source_view.isVisible()==source and w.pool_panel.isVisible()==pool
    assert w.inspector.isVisible()==(where!='hidden') and w.timeline_panel.isVisible()==timeline
    assert w.inspector.parentWidget() is (w.lower_split if where=='lower' else w.top_split)
    assert w.overview.isVisible()==(i==1)
    assert w.workspaces.checkedId()==i
w.switch_workspace(2);app.processEvents();w.source_toggle.click();assert w.source_view.isHidden();w.source_toggle.click();assert w.source_view.isVisible()
with tempfile.TemporaryDirectory() as d:
    path=str(Path(d)/'source.png');pix=QPixmap(320,180);pix.fill(QColor('#526e86'));assert pix.save(path)
    w.source_view.load(path);assert w.source_view.path==path and w.source_view.stack.currentWidget() is w.source_view.still
    assert w.source_view.player is not w.player;w.source_view.clear()
w.switch_workspace(4)
c={'id':'test','type':'image','path':'test.png','start':0.,'duration':4.,'track':0,'in':0.,'source_duration':4.};w.clips=[c];w.select_clip(c);w.refresh();w.apply_effect('Warm');assert c['effect']=='Warm'
w.color_panel.graph.points=[(0,0),(.5,.7),(1,1)];w.color_panel.graph_change();w.color_panel.balance_change(.3,.1);w.color_panel.apply();assert '0.50000/0.70000' in c['curve_master'];assert abs(c['shadow_red']-.3)<1e-5
w.mixer_panel.sliders[2].setValue(80);w.mixer_panel.apply();assert w.export_settings()['track_gains'][2]==.8
w.media_analysis['test.png']={'frames':[],'peaks':[.3]*40,'step':.1};w.timeline.redraw();app.processEvents();assert not w.timeline.grab().isNull();assert not w.grab().isNull()
if os.environ.get('CLIPFORGE_UI_SCREENSHOTS'):
    dest=Path(os.environ['CLIPFORGE_UI_SCREENSHOTS']);dest.mkdir(parents=True,exist_ok=True)
    for i in (1,2,3,4,5,6):
        w.switch_workspace(i);app.processEvents();assert w.grab().save(str(dest/(PAGE_PROFILES[i][0]+'.png')))
# Keyboard mapping integration: persistence, conflicts, dialog and dispatch.
from shortcuts_ui import RESOLVE, CLASSIC, COMMANDS, KeyboardDialog, validated
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtTest import QTest
assert len(COMMANDS)==43
assert validated(RESOLVE)['split']=='Ctrl+B'
assert validated(CLASSIC)['redo']=='Ctrl+Y'
for bad in (dict(RESOLVE,split='Ctrl+S'),dict(RESOLVE,split='Ctrl+Alt+K')):
    try: validated(bad)
    except ValueError: pass
    else: raise AssertionError('Conflicting shortcut accepted')
with tempfile.TemporaryDirectory() as d:
    manager=w.shortcut_manager;manager.settings=QSettings(str(Path(d)/'keys.ini'),QSettings.Format.IniFormat)
    manager.apply(RESOLVE,'DaVinci Style');assert len(manager.shortcuts)==sum(bool(v) for v in RESOLVE.values())
    assert manager.settings.contains('keyboard/map')
    import json
    assert validated(json.loads(manager.settings.value('keyboard/map',type=str)))==validated(RESOLVE)
    dialog=KeyboardDialog(manager);dialog.show();app.processEvents();assert dialog.check()
    dialog.edits['split'].setKeySequence(QKeySequence('Ctrl+S'));assert not dialog.check()
    dialog.load_map(RESOLVE,'DaVinci Style');assert dialog.check()
    dialog.search.setText('Cắt clip');assert sum(not dialog.table.isRowHidden(r) for r in range(dialog.table.rowCount()))==1
    if os.environ.get('CLIPFORGE_UI_SCREENSHOTS'):
        dialog.search.clear();app.processEvents();assert dialog.grab().save(str(dest/'Keyboard-Customization.png'))
    dialog.reject();app.processEvents();w.switch_workspace(2)
    manager.apply(dict(RESOLVE,snap='F6'),'Tùy chỉnh');w.snapbox.setChecked(True)
    manager.focus_changed(None,w.timeline);assert all(s.isEnabled() for s in manager.shortcuts)
    manager.execute('snap');assert not w.snapbox.isChecked()
    manager.focus_changed(None,w.caption);assert not any(s.isEnabled() for s in manager.shortcuts)
    manager.focus_changed(None,w.timeline);manager.execute('page4');assert w.workspaces.checkedId()==4
    manager.apply(RESOLVE,'DaVinci Style',persist=False)
print('PASS: keyboard mappings, duplicate checks, persistence, dialog, and command dispatch')
w.close();print('PASS: eight workspace layouts, source viewer, panel toggles, RGB, effect, mixer, timeline paint')
