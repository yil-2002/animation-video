import React, { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  Easing,
  continueRender,
  delayRender,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type { Beat } from "./schema";

// 2.5D parallax: a WebGL shader displaces every pixel by its depth (white = near) while a virtual
// camera dollies / pans, so the foreground moves more than the background – the illustration "breathes".

const VERT = `
attribute vec2 p;
varying vec2 uv;
void main() { uv = p * 0.5 + 0.5; gl_Position = vec4(p, 0.0, 1.0); }`;

const FRAG = `
precision highp float;
varying vec2 uv;
uniform sampler2D img;
uniform sampler2D dep;
uniform float zoom;   // base zoom (>1 = closer)
uniform float dolly;  // extra zoom for near pixels
uniform vec2 off;     // camera shift, applied proportionally to nearness
uniform vec2 focus;   // Ken Burns anchor: the zoom pushes toward the subject, not the frame centre
void main() {
  vec2 c = uv - focus;
  vec2 q = uv;
  float d = texture2D(dep, uv).r;
  // a few fixed-point iterations so we sample the depth of the pixel we actually land on
  for (int i = 0; i < 4; i++) {
    q = focus + c / (zoom * (1.0 + dolly * d)) - off * (d - 0.35);
    d = texture2D(dep, q).r;
  }
  gl_FragColor = texture2D(img, clamp(q, 0.001, 0.999));
}`;

type Cam = { zoom: number; dolly: number; ox: number; oy: number };

// Parallax comes only from the depth dolly (near pixels grow faster than far ones) – no sideways shift,
// it read as the picture sliding off (user feedback 2026-11-18). `k` = 1..1.6 from the vocal accent.
const camera = (motion: Beat["motion"], p: number, k = 1): Cam => {
  switch (motion) {
    case "zoomIn":
      return { zoom: 1.05 + 0.03 * k * p, dolly: 0.07 * k * p, ox: 0, oy: 0 };
    case "zoomOut":
      return { zoom: 1.08 - 0.03 * k * p, dolly: 0.07 * k * (1 - p), ox: 0, oy: 0 };
    case "panLeft":
      return { zoom: 1.1, dolly: 0.02, ox: 0.035 - 0.07 * p, oy: 0 };
    case "panRight":
      return { zoom: 1.1, dolly: 0.02, ox: -0.035 + 0.07 * p, oy: 0 };
    case "panUp":
      return { zoom: 1.1, dolly: 0.02, ox: 0, oy: -0.03 + 0.06 * p };
    default:
      return { zoom: 1.06, dolly: 0.025 * p, ox: 0, oy: 0 };
  }
};

const loadImage = (src: string) =>
  new Promise<HTMLImageElement>((res, rej) => {
    const im = new Image();
    im.crossOrigin = "anonymous";
    im.onload = () => res(im);
    im.onerror = rej;
    im.src = src;
  });

// boost scales the depth effect (dolly + offset); the zoom itself stays, so the frame edges never show.
// focus = Ken Burns anchor (the subject, from the depth map); emph = vocal accent 0..1 -> wider zoom range
export const DepthImage: React.FC<{
  src: string;
  depth?: string;
  motion: Beat["motion"];
  boost?: number;
  focus?: [number, number];
  emph?: number;
}> = ({ src, depth, motion, boost = 1, focus = [0.5, 0.5], emph = 0 }) => {
  const canvas = useRef<HTMLCanvasElement>(null);
  const gl = useRef<{ g: WebGLRenderingContext; prog: WebGLProgram } | null>(null);
  const [handle] = useState(() => delayRender("depth textures"));
  const [ready, setReady] = useState(false);
  const frame = useCurrentFrame();
  const { width, height, durationInFrames } = useVideoConfig();

  useEffect(() => {
    let cancelled = false;
    Promise.all([loadImage(src), depth ? loadImage(depth) : Promise.resolve(null)])
      .then(([im, dm]) => {
        if (cancelled || !canvas.current) return;
        const g = canvas.current.getContext("webgl", { preserveDrawingBuffer: true, antialias: false });
        if (!g) throw new Error("no webgl");
        const sh = (type: number, code: string) => {
          const s = g.createShader(type)!;
          g.shaderSource(s, code);
          g.compileShader(s);
          if (!g.getShaderParameter(s, g.COMPILE_STATUS)) throw new Error(g.getShaderInfoLog(s) || "shader");
          return s;
        };
        const prog = g.createProgram()!;
        g.attachShader(prog, sh(g.VERTEX_SHADER, VERT));
        g.attachShader(prog, sh(g.FRAGMENT_SHADER, FRAG));
        g.linkProgram(prog);
        g.useProgram(prog);
        const buf = g.createBuffer();
        g.bindBuffer(g.ARRAY_BUFFER, buf);
        g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), g.STATIC_DRAW);
        const loc = g.getAttribLocation(prog, "p");
        g.enableVertexAttribArray(loc);
        g.vertexAttribPointer(loc, 2, g.FLOAT, false, 0, 0);
        g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL, true);
        const tex = (unit: number, source: TexImageSource | null, name: string) => {
          const t = g.createTexture();
          g.activeTexture(g.TEXTURE0 + unit);
          g.bindTexture(g.TEXTURE_2D, t);
          if (source) g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, source);
          else g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, 1, 1, 0, g.RGBA, g.UNSIGNED_BYTE, new Uint8Array([90, 90, 90, 255]));
          for (const [k, v] of [
            [g.TEXTURE_MIN_FILTER, g.LINEAR],
            [g.TEXTURE_MAG_FILTER, g.LINEAR],
            [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE],
            [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE],
          ])
            g.texParameteri(g.TEXTURE_2D, k, v);
          g.uniform1i(g.getUniformLocation(prog, name), unit);
        };
        tex(0, im, "img");
        tex(1, dm, "dep");
        gl.current = { g, prog };
        setReady(true);
      })
      .catch((e) => {
        console.error("DepthImage", e);
        setReady(true); // render nothing rather than hang the render
      })
      .finally(() => continueRender(handle));
    return () => {
      cancelled = true;
    };
  }, [src, depth, handle]);

  useLayoutEffect(() => {
    if (!ready || !gl.current) return;
    const { g, prog } = gl.current;
    const p = interpolate(frame, [0, durationInFrames], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.inOut(Easing.sin),
    });
    const c = camera(motion, p, 1 + 0.6 * emph);
    g.viewport(0, 0, width, height);
    g.uniform1f(g.getUniformLocation(prog, "zoom"), c.zoom);
    g.uniform1f(g.getUniformLocation(prog, "dolly"), c.dolly * boost);
    g.uniform2f(g.getUniformLocation(prog, "off"), c.ox * boost, c.oy * boost);
    g.uniform2f(g.getUniformLocation(prog, "focus"), focus[0], 1 - focus[1]); // GL uv: y up
    g.drawArrays(g.TRIANGLE_STRIP, 0, 4);
  }, [frame, ready, motion, boost, width, height, durationInFrames, focus, emph]);

  return <canvas ref={canvas} width={width} height={height} style={{ width: "100%", height: "100%" }} />;
};
