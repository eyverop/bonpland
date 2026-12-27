// The shortcuts of Windows that GNOME has no setting for. The rest are in settings() of install.sh.
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Shortcut} from './shortcut.js';

function closeWorkspace() { // its windows go to the one on the left; GNOME removes the empty one by itself
  const manager = global.workspace_manager, here = manager.get_active_workspace(), index = here.index();
  if (manager.n_workspaces < 2) return;
  const next = manager.get_workspace_by_index(index ? index - 1 : 1);
  here.list_windows().filter(window => !window.is_on_all_workspaces()).forEach(window => window.change_workspace(next));
  next.activate(global.get_current_time());
}

export class Keys {
  enable() {
    this._shortcuts = [
      new Shortcut('<Super>x', () => Main.panel.statusArea.KiwiMenuButton?.menu.toggle()),
      new Shortcut('<Super><Control>F4', closeWorkspace),
    ];
  }

  disable() {
    this._shortcuts.forEach(shortcut => shortcut.destroy());
    this._shortcuts = null;
  }
}
