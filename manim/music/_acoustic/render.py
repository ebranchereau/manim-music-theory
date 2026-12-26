"""Offscreen ModernGL passes for the acoustic instrument. No window is opened."""

from __future__ import annotations

from functools import lru_cache

import moderngl as gl
import numpy as np
from scipy.spatial.transform import Rotation

from .model import HOLE, Mesh, guitar, unit

_VERTEX = """
#version 330
uniform mat3 orientation, lightView;
uniform vec3 target;
uniform vec2 size, pan;
uniform float distanceToEye, hand, nod, blink, flatten;
uniform bool shadowPass;
uniform vec2 bounds;
uniform float evenFrets;
in vec3 position, normal, color;
in float material, bone;
out vec3 p, n, base, shadowPos;
out float projectedX;
flat out int kind, part;
mat2 turn(float a) { return mat2(cos(a),sin(a),-sin(a),cos(a)); }
void main() {
    kind=int(material);
    part=int(bone);
    vec3 q=position;
    vec3 norm=normal;
    if (bone==2.) {
        q.xy = turn(hand)*(q.xy-vec2(-42.,18.))+vec2(-42.,18.);
        norm.xy = turn(hand)*norm.xy;
    } else if (bone==3. || bone==4.) {
        if (bone==4.) q.y = 40.+(q.y-40.)*blink;
        q.xy = turn(nod)*(q.xy-vec2(-12.,28.))+vec2(-12.,28.);
        norm.xy = turn(nod)*norm.xy;
    }
    p=q;
    n=norm;
    base=color;
    vec3 shadow=lightView*q * vec3(1./75.,1./75.,-1./120.);
    shadowPos=shadow*.5+.5;
    projectedX=p.x;
    if(shadowPass) {
        gl_Position=vec4(shadow,1.);
    } else {
        float pitch=.72+(32.4-q.x)*.37/64.8;
        float row=q.y/pitch;
        // Move the ends of the wire mesh instead of cutting holes in the wood.
        if(kind==4 && q.x<32.4) row=clamp(row,-2.5,2.5);
        if(kind==10) {
            q.x-=.21*flatten;
            row=clamp(row,-2.5,2.5);
        }
        if(kind==9) row=round(row)+(row-round(row))*.52;
        q.y=mix(q.y,row,flatten);
        if(evenFrets>0.) {
            float t=log(max(.002,(q.x+32.4)/(bounds.x+32.4)))/log((bounds.y+32.4)/(bounds.x+32.4));
            q.x=mix(q.x,mix(bounds.x,bounds.y,t),evenFrets);
        }
        projectedX=q.x;
        vec3 local=orientation*(q-target);
        gl_Position=vec4(2.*local.xy/size,-local.z/160.,1.-local.z/distanceToEye);
        gl_Position.xy+=pan*gl_Position.w;
    }
}
"""

_FRAGMENT = """
#version 330
in vec3 p,n,base,shadowPos;
in float projectedX;
flat in int kind, part;
uniform sampler2DShadow depthMap;
uniform vec3 lightDir, eye;
uniform bool shadowPass;
uniform float grain, isolate, trim, lens;
uniform vec3 brass, ink;
uniform vec2 bounds;
out vec4 frag;
float hash(vec2 p) {
    vec3 a=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
    a+=dot(a,a.yzx+33.33);
    return fract((a.x+a.y)*a.z);
}
float noise(vec2 v) {
    vec2 i=floor(v), f=fract(v); f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x), mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
}
void main() {
    vec2 h=p.xy-vec2(HOLE,0.);
    float d=length(h);
    if(kind==1 && d<4.96) discard;
    if(shadowPass) { frag=vec4(1.); return; }
    vec3 N=normalize(n), V=normalize(eye-p), L=lightDir;
    vec3 b=base;
    float gloss=.025;
    float rough=48.;
    float ao=1.;
    if(kind==1 || kind==2 || kind==3 || kind==5) {
        float a=kind==2 ? p.z+.04*p.y : p.y;
        float u=a+.24*noise(vec2(.048*p.x,a*.36))+.08*sin(.17*p.x+a*.7);
        float wood=.08*(noise(vec2(p.x*.12,u*2.7))-.5)
                  +.22*(noise(vec2(p.x*.29,u*12.))-.5)
                  +.10*(noise(vec2(p.x*1.6,u*28.))-.5);
        b*=1.+grain*wood;
        if(kind==2) {
            b*=1.+grain*(.35*noise(p.xy*.24)-.18);
            gloss=.035; rough=24.;
        }
        if(kind==3) {
            b*=1.+grain*(.35*noise(vec2(p.x*.07,p.y*3.1))-.18);
            gloss=.015;
        }
        if(kind==5) b*=1.+grain*(-.43+1.6*pow(noise(p.xy*.88+noise(p.xy*1.4)),2.));
        if(kind==1) {
            // Two antialiased rings echo the circle-of-fifths line work.
            float aa=max(.01,.56*fwidth(d));
            float inner=1.-smoothstep(.115-aa,.115+aa,abs(d-5.42));
            float outer=1.-smoothstep(.06-aa,.06+aa,abs(d-6.02));
            b=mix(b,brass,inner);
            b=mix(b,ink,outer);
            gloss=.014;
            ao*=.84+.16*smoothstep(4.96,5.45,d);
            ao*=.7+.3*smoothstep(0.,1.4,length(max(abs(p.xy-vec2(-33.,0.))-vec2(2.,6.8),0.)));
            ao*=.8+.2*smoothstep(0.,.9,length(max(abs(p.xy-vec2(-3.,0.))-vec2(9.,2.74),0.)));
        }
    }
    if(kind==11) {
        // A broad softbox reflection follows the camera across the lacquer.
        vec3 reflection=reflect(-V,N);
        float band=dot(reflection,normalize(vec3(.44,.8,.25)));
        b+=ink*(.085*exp(-18.*band*band));
        b*=1.+grain*.12*(noise(vec2(.19*p.x,4.*p.y))-.5);
        gloss=.055;
        rough=19.;
    }
    if(kind==4 || kind==7) {
        float env=dot(reflect(-V,N),normalize(vec3(.12,.88,.4)));
        b*=.83+.14*smoothstep(-.4,.4,env)+.07*pow(abs(env),5.);
        gloss=.15; rough=34.;
        if(kind==7) gloss=.02;
    }
    if(kind==6 || kind==9) b=brass;
    if(kind==8) { gloss=.045; rough=16.; }
    float visibility=0.;
    for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){
        visibility+=texture(depthMap,shadowPos+vec3(float(x)/2048.,float(y)/2048.,-(kind==8?.0028:.00085)));
    }
    visibility/=9.;
    float ndl=max(0.,dot(N,L));
    float edge=pow(1.-max(0.,dot(V,N)),3.);
    vec3 diffuse=vec3(.43,.445,.49)+vec3(.71,.68,.625)*visibility*ndl;
    diffuse+=vec3(.23,.26,.31)*max(0.,dot(N,normalize(vec3(-.84,.12,.48))));
    float shine=pow(max(0.,dot(normalize(L+V),N)),rough)*gloss*visibility;
    vec3 lit=b*diffuse*ao+vec3(1.,.945,.84)*shine;
    lit+=edge*ink*(kind==8?.34:.105)*(.4+.6*max(N.y,0.));
    if(kind==7)lit=mix(lit,base,.75);
    if(kind==3)lit*=.90;
    float mask=1.;
    if(part==0) {
        mask=1.-isolate;
        // The strings beyond the nut pass in front of it. Hidden fragments
        // must not write depth or punch transparent holes in its surface.
        if(mask<=0.) discard;
    }
    if(part==5 && trim>0.) {
        // Feather away the unused frets without cutting through the body.
        float outside=max(bounds.x-projectedX,projectedX-bounds.y-(kind==10?.35:0.));
        float reach=48.*(1.-trim);
        mask=1.-smoothstep(.25*reach,reach+.015,outside);
    }
    if(part==1) mask=smoothstep(-28.,-13.,p.y);
    if(lens>0.) {
        float r=length(gl_FragCoord.xy-vec2(lens));
        mask*=1.-smoothstep(lens-1.6,lens,r);
    }
    frag=vec4(lit,mask);
}
""".replace("HOLE", str(HOLE))


@lru_cache(maxsize=1)
def _context():
    try:
        ctx = gl.create_standalone_context(require=330)
    except Exception as error:
        import sys

        if not sys.platform.startswith("linux"):
            raise RuntimeError(
                "AcousticGuitar needs an offscreen OpenGL 3.3 context"
            ) from error
        ctx = gl.create_standalone_context(require=330, backend="egl")
    ctx.gc_mode = "auto"
    return ctx


@lru_cache(maxsize=2)
def renderer(width, height, samples):
    return _Renderer(width, height, samples)


class _Renderer:
    def __init__(self, width, height, samples):
        self.ctx = c = _context()
        self.prog = c.program(vertex_shader=_VERTEX, fragment_shader=_FRAGMENT)
        self.size = width, height
        self.buffer = c.simple_framebuffer(
            self.size, samples=min(samples, c.max_samples)
        )
        self.output = c.simple_framebuffer(self.size)
        shadow = c.depth_texture((2048, 2048))
        shadow.repeat_x = shadow.repeat_y = False
        shadow.compare_func = "<="
        self.shadow = c.framebuffer(depth_attachment=shadow)
        self.dummy = c.depth_texture((1, 1))
        self.model = None
        self.arm = None
        self.pose = None

    def prepare(self, style, player):
        if self.model == (style, player):
            return
        from manim.utils.color import ManimColor

        self.brass = ManimColor(dict(style)["hardware"]).to_rgb()
        self.ink = ManimColor(dict(style)["binding"]).to_rgb()
        mesh = Mesh()
        guitar(mesh, **dict(style))
        self.guitar_count = sum(a.size for a in mesh.indices)
        if player:
            from .player import musician

            musician(mesh, **dict(player))
        self.batch = self._batch(mesh)
        self.model = (style, player)

    def _batch(self, mesh):
        data, index = mesh.buffers()
        return self.ctx.vertex_array(
            self.prog,
            [
                (
                    self.ctx.buffer(data),
                    "3f 3f 3f 1f 1f",
                    "position",
                    "normal",
                    "color",
                    "material",
                    "bone",
                )
            ],
            self.ctx.buffer(index),
        )

    def _arm(self, player, grip, radius, colors):
        from .player import fretting_arm

        pose = (player, grip, radius, colors)
        if self.pose == pose:
            return
        mesh = Mesh()
        style = dict(player)
        fretting_arm(
            mesh,
            grip,
            shirt=style["shirt"],
            skin=style["skin"],
            radius=radius,
            finger_colors=dict(colors),
        )
        self.arm = self._batch(mesh)
        self.pose = pose

    def draw(
        self,
        style,
        player,
        view,
        *,
        light,
        grain,
        grip=None,
        lens=False,
        radius=0.47,
        colors=(),
        hand=0,
        nod=0,
        blink=1,
        hide_player=False,
        flatten=0,
        isolate=0,
        trim=0,
        bounds=(0, 0),
        pan=(0, 0),
        vertical_span=None,
        even_frets=0,
    ):
        self.prepare(style, player)
        yaw, tilt, roll, span, target, depth = view
        rot = Rotation.from_euler("yxz", [yaw, tilt, roll]).as_matrix()
        L = unit(np.array(light))
        side = unit(np.cross([0, 1, 0] if abs(L[1]) < 0.99 else [1, 0, 0], L))
        self.prog["lightView"].write(
            np.array([side, np.cross(L, side), L], dtype="f4").T.copy()
        )
        self.prog["orientation"].write(rot.T.astype("f4").copy())
        for key, value in {
            "target": target,
            "distanceToEye": depth,
            "evenFrets": even_frets,
            "pan": pan,
            "size": (span, vertical_span or span * self.size[1] / self.size[0]),
            "eye": tuple(rot[2] * depth + target),
            "lightDir": tuple(L),
            "grain": grain,
            "lens": self.size[0] / 2 if lens else 0.0,
            "trim": trim,
            "brass": tuple(self.brass),
            "ink": tuple(self.ink),
            "hand": hand,
            "nod": nod,
            "blink": blink,
            "flatten": flatten,
            "isolate": isolate,
            "bounds": bounds,
        }.items():
            self.prog[key].value = value
        self.ctx.enable_only(gl.DEPTH_TEST)
        count = self.guitar_count if hide_player else -1
        show_arm = player and not hide_player and grip is not None
        if show_arm:
            self._arm(player, grip, radius, colors)
        self.dummy.use(0)
        self.shadow.use()
        self.shadow.clear()
        self.prog["shadowPass"].value = True
        self.batch.render(vertices=count)
        if show_arm:
            self.arm.render()
        self.buffer.use()
        self.buffer.clear()
        self.shadow.depth_attachment.use(0)
        self.prog["shadowPass"].value = False
        self.batch.render(vertices=count)
        if show_arm:
            self.arm.render()
        self.ctx.copy_framebuffer(self.output, self.buffer)
        w, h = self.size
        return (
            np.frombuffer(self.output.read(components=4, alignment=1), np.uint8)
            .reshape(h, w, 4)[::-1]
            .copy()
        )
