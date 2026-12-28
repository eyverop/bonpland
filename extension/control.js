import Clutter from 'gi://Clutter';
import Graphene from 'gi://Graphene';
import Meta from 'gi://Meta';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

// The menu behind the arrow of a switch of Control Center is exactly as wide as the switches, as GNOME does since 51. Before, it
// took the size of the whole popup with its margins, and with a theme that sets none it stuck out on both sides.
export class Control {
  enable() {
    const {_overlay: overlay, _grid: grid, _boxPointer: popup, box} = Main.panel.statusArea.quickSettings.menu;
    const bound = coordinate => overlay.get_constraints().find(one => one instanceof Clutter.BindConstraint && one.coordinate === coordinate);
    const x = bound(Clutter.BindCoordinate.X), width = bound(Clutter.BindCoordinate.WIDTH);
    if (width.source === grid) return;
    width.source = grid;
    this._actors = [grid, box, popup.bin];
    const place = () => global.compositor.get_laters().add(Meta.LaterType.BEFORE_REDRAW, () => {
      if (this._actors) x.offset = grid.apply_relative_transform_to_point(popup, new Graphene.Point3D()).x;
      return false;
    });
    this._actors.forEach(actor => actor.connectObject('notify::x', place, this));
    place();
    this._undo = () => { width.source = popup; x.offset = 0; };
  }

  disable() {
    this._actors?.forEach(actor => actor.disconnectObject(this));
    this._undo?.();
    this._actors = this._undo = null;
  }
}
