import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

// Allow the same virtual keyboard/pointer as in test/photos.py in this disposable VM.
export default class Driver extends Extension {
  enable() { global.context.unsafe_mode = true; }
  disable() { global.context.unsafe_mode = false; }
}
