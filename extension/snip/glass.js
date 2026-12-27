// The glass of the bar and the magnifier: what is behind, blurred, bent at the edge and with light on the rim.
import Clutter from 'gi://Clutter';
import Cogl from 'gi://Cogl';
import GObject from 'gi://GObject';
import Shell from 'gi://Shell';

const declarations = `
uniform vec2 size;
uniform float radius;
uniform float blur;
uniform float tint;
uniform float grain;
float edge(vec2 p) {
  vec2 q = abs(p) - size * 0.5 + radius;
  return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radius;
}`;

// Distances are in points of the screen, with the origin in the middle of the glass. Clutter paints an effect
// into a texture with two more pixels at the top and left, and one at the bottom and right.
const code = `
vec2 whole = size + 3.0 / grain, start = size * 0.5 + 2.0 / grain;
vec2 p = cogl_tex_coord_in[0].xy * whole - start;
float d = edge(p);
vec2 n = normalize(vec2(edge(p + vec2(1.0, 0.0)) - edge(p - vec2(1.0, 0.0)), edge(p + vec2(0.0, 1.0)) - edge(p - vec2(0.0, 1.0))) + 0.0001);
float bend = smoothstep(-min(radius, 18.0), 0.0, d);
vec2 q = p - n * bend * bend * min(radius, 26.0);
vec3 c = vec3(0.0);
if (blur > 0.0) {
  for (int i = 0; i < 40; i++) {
    float r = sqrt((float(i) + 0.5) / 40.0) * blur, a = float(i) * 2.39996;
    vec2 at = clamp(q + r * vec2(cos(a), sin(a)), 1.0 - size * 0.5, size * 0.5 - 1.0);
    c += texture2D(cogl_sampler0, (at + start) / whole).rgb / 40.0;
  }
  c = clamp(mix(vec3(dot(c, vec3(0.3, 0.59, 0.11))), c, 1.5), 0.0, 1.0);
} else
  c = texture2D(cogl_sampler0, (q + start) / whole).rgb;
c = mix(c, vec3(0.11, 0.11, 0.13), tint);
float light = abs(dot(n, normalize(vec2(-0.45, -0.9))));
c += smoothstep(-2.0, -0.5, d) * (0.10 + 0.42 * light * light) + bend * 0.05;
float cover = clamp(0.5 - d, 0.0, 1.0) * cogl_color_in.a;
cogl_color_out = vec4(c * cover, cover);
`;

// GNOME 51 changed the class that shaders come from.
const Effect = Shell.GLSLEffect
  ? GObject.registerClass(class BonplandGlass extends Shell.GLSLEffect {
    vfunc_build_pipeline() {
      const hook = (Shell.SnippetHook ?? Cogl.SnippetHook).FRAGMENT;
      this.add_glsl_snippet(hook, declarations, code, true);
    }

    put(name, values) {
      this.set_uniform_float(this.get_uniform_location(name), values.length, values);
    }
  })
  : GObject.registerClass(class BonplandGlass extends Clutter.ShaderEffect {
    vfunc_get_static_snippet() {
      const snippet = Cogl.Snippet.new(Cogl.SnippetHook.FRAGMENT, declarations, null);
      snippet.set_replace(code);
      return snippet;
    }

    put(name, values) {
      this.set_uniform_float(name, values.length, values);
    }
  });

// An actor that shows a picture of the whole screen through glass. aim() says which part.
export class Glass {
  constructor(content, {blur = 0, tint = 0, zoom = 1} = {}) {
    this._zoom = zoom;
    this._picture = new Clutter.Actor({content, width: global.stage.width * zoom, height: global.stage.height * zoom});
    if (zoom > 1) this._picture.set_content_scaling_filters(Clutter.ScalingFilter.NEAREST, Clutter.ScalingFilter.NEAREST);
    this.actor = new Clutter.Actor({clip_to_allocation: true});
    this.actor.add_child(this._picture);
    this._effect = new Effect();
    this._effect.put('blur', [blur]);
    this._effect.put('tint', [tint]);
    this.actor.add_effect(this._effect);
    const grain = () => this._effect.put('grain', [Math.ceil(this.actor.get_resource_scale())]);
    this.actor.connect('resource-scale-changed', grain);
    grain();
  }

  shape(width, height, radius) {
    this.actor.set_size(width, height);
    this._effect.put('size', [width, height]);
    this._effect.put('radius', [radius]);
    this._effect.queue_repaint();
  }

  aim(x, y) { // the point of the screen for the top left corner
    this._picture.set_position(-x * this._zoom, -y * this._zoom);
  }
}
