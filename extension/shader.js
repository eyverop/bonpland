// GNOME 51 changed the class that shaders come from.
import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import GObject from 'gi://GObject';
import Shell from 'gi://Shell';

export const shader = (GTypeName, declarations, code) => Shell.GLSLEffect
  ? GObject.registerClass({GTypeName}, class extends Shell.GLSLEffect {
    vfunc_build_pipeline() {
      const hook = (Shell.SnippetHook ?? Cogl.SnippetHook).FRAGMENT;
      this.add_glsl_snippet(hook, declarations, code, true);
    }

    put(name, values) {
      this.set_uniform_float(this.get_uniform_location(name), values.length, values);
    }
  })
  : GObject.registerClass({GTypeName}, class extends Clutter.ShaderEffect {
    vfunc_get_static_snippet() {
      const snippet = Cogl.Snippet.new(Cogl.SnippetHook.FRAGMENT, declarations, null);
      snippet.set_replace(code);
      return snippet;
    }

    put(name, values) {
      this.set_uniform_float(name, values.length, values);
    }
  });
