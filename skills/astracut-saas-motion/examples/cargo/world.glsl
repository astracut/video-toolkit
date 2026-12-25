uniform float px;
uniform vec4 cam_a;      // target x, y, zoom, focal length in px
uniform vec4 cam_b;      // yaw, pitch, turn
uniform vec4 cam_va;     // how much of each passes while the shutter is open
uniform vec4 cam_vb;
uniform vec4 box_p[9];   // x, y, lift, turn
uniform vec4 box_s[9];   // half length, half depth, height, shade
uniform float box_v;     // the first box: way in x while the shutter is open
uniform vec4 roll_p;     // x, y, lift, heading
uniform vec4 roll_k;     // tip, spin, gap, radius
uniform vec4 roll_v;     // way of the roll and of the tape's end while the shutter is open: x, y, end A, end B
uniform vec4 tape;       // end A (path length), end B (x), peeled back to x, flood radius
uniform vec4 tape2;      // flood x, B starts at x, B is cut off (1), first corner x
uniform vec4 pill;       // x, y, size, press
uniform vec4 word;       // x, y, shown right of x, on
uniform float word_v;
uniform vec4 says;       // x of the two lines on tape B, which print is loaded (0 opening, 1 board, 2 new tape), line 2 shown up to x
uniform vec4 title;      // x of the opening line and of the late notice (their middles)
uniform vec4 floor_c;
uniform vec4 tape_c;
uniform vec4 back_c;
uniform vec4 hot_c;
uniform vec4 ink_c;
uniform vec4 paper_c;
uniform vec4 kraft_c;
uniform vec4 fresh_c;
uniform float samples;
uniform float sun;
uniform vec4 dim;         // x, y, light reaches, how dark
uniform vec4 pane;        // window: x, y (turned), softness

const float H = 75.0;        // half the tape
const float P = 196.0;       // from row to row
const float LEAD = 2600.0;   // tape in front of the first row

float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
// Smooth reading: a cubic B-spline over 4 x 4 picture points, read at their centres, then a hard edge again. Print stays round close to the lens.
float ink(vec2 u) {
    vec2 q = clamp(u, 0.0, 1.0) * resolution - 0.5, f = fract(q), i = floor(q), a = 1.0 - f;
    vec2 w[4]; w[0] = a * a * a / 6.0; w[3] = f * f * f / 6.0; w[1] = 2.0 / 3.0 - 0.5 * f * f * (2.0 - f); w[2] = 1.0 - w[0] - w[1] - w[3];
    float v = 0.0;
    for (int y = 0; y < 4; y++) { for (int x = 0; x < 4; x++) { v += w[x].x * w[y].y * source((i + vec2(float(x), float(y)) - 0.5) / resolution).r; } }
    return smoothstep(0.29, 0.71, v);
}
float print_at(vec2 at, float band) {              // at: x from the middle of a row, y from its centre line, both in world px
    vec2 u = vec2((at.x + 960.0) / 1920.0, ((at.y + H) * 2.0 + 30.0 + 300.0 * band) / 2160.0);
    return ink(u);
}
// Lines that come close to the lens are printed twice as large. d: world px from the middle of the line, c: its middle in the print, h: half its size.
float big(vec2 d, vec2 c, vec2 h) { return abs(d.x) < h.x && abs(d.y) < h.y ? ink((c + d * 4.0) / vec2(3840.0, 2160.0)) : 0.0; }
bool bars(float k) { return fract(k) < 0.28 + 0.42 * hash(vec2(floor(k), 3.0)); }   // a bar code
float teeth(float v) { float k = fract(v / 11.0); return abs(k - 0.5) * 2.0 * 7.0; }

// ---- light -------------------------------------------------------------
vec3 toLight(vec2 j) { return normalize(vec3(-0.52 + j.x * 0.10, -0.62 + j.y * 0.10, 0.88)); }
float windowLight(vec2 q) {                        // a tall window far away: one patch of four panes, the next one is a room further
    float u = dot(q, vec2(0.80, -0.60)), v = dot(q, vec2(0.60, 0.80));
    float a = (fract((u - pane.x) / 2000.0 + 0.5) - 0.5) * 2000.0, b = (fract((v - pane.y) / 2300.0 + 0.5) - 0.5) * 2300.0;
    float s = pane.z;
    float lit = smoothstep(620.0 + s, 620.0 - s, abs(a)) * smoothstep(840.0 + s, 840.0 - s, abs(b));
    return lit * smoothstep(22.0 - s * 0.35, 22.0 + s, abs(a)) * smoothstep(22.0 - s * 0.35, 22.0 + s, abs(b));
}

// ---- things that stand on the floor ------------------------------------
vec4 hitBox(vec3 ro, vec3 rd, vec4 p, vec4 s) {     // t, side (1 x, 2 y, 3 z, signed)
    float c = cos(p.w), n = sin(p.w);
    vec3 o = ro - vec3(p.x, p.y, p.z + s.z * 0.5);
    o = vec3(c * o.x + n * o.y, -n * o.x + c * o.y, o.z);
    vec3 d = vec3(c * rd.x + n * rd.y, -n * rd.x + c * rd.y, rd.z);
    d += vec3(equal(d, vec3(0.0))) * 1e-6;
    vec3 m = 1.0 / d, h = vec3(s.x, s.y, s.z * 0.5);
    vec3 a = -m * o - abs(m) * h, b = -m * o + abs(m) * h;
    float t0 = max(max(a.x, a.y), a.z), t1 = min(min(b.x, b.y), b.z);
    if (t0 > t1 || t0 < 0.0) { return vec4(1e9, 0.0, 0.0, 0.0); }
    vec3 at = o + d * t0;
    float side = a.x >= a.y && a.x >= a.z ? 1.0 : (a.y >= a.z ? 2.0 : 3.0);
    float sg = side < 1.5 ? -sign(d.x) : (side < 2.5 ? -sign(d.y) : -sign(d.z));
    return vec4(t0, side * sg, at.x, side < 1.5 ? at.y : (side < 2.5 ? at.z : at.y));
}
vec3 roll_axis; vec3 roll_e; vec3 roll_f; vec3 roll_m;
void setRoll(vec2 way) {
    float a = roll_p.w, t = roll_k.x, R = roll_k.w;
    vec3 fwd = vec3(cos(a), sin(a), 0.0), side = vec3(-sin(a), cos(a), 0.0), up = vec3(0.0, 0.0, 1.0);
    roll_axis = side * cos(t) + up * sin(t);
    vec3 fall = up * cos(t) - side * sin(t);
    float s = roll_k.y + dot(way, fwd.xy) / max(R, 1.0);
    roll_e = fwd * cos(s) - fall * sin(s);
    roll_f = fall * cos(s) + fwd * sin(s);
    vec3 foot = vec3(roll_p.xy + way, roll_p.z) - side * H;
    roll_m = foot + roll_axis * H + fall * R;
}
bool inRing(vec3 q) {                              // q: along e, f, axis
    float r = length(q.xy);
    if (r < roll_k.w * 0.47 || r > roll_k.w + 0.01) { return false; }
    return roll_k.z <= 0.0 || abs(atan(q.y, q.x)) > roll_k.z;
}
vec4 hitRoll(vec3 ro, vec3 rd) {                   // t, part (1 outside, 2 face, 3 inside, 4 cut), radius or height
    float R = roll_k.w, r = R * 0.47;
    vec4 no = vec4(1e9, 0.0, 0.0, 0.0);
    if (R < 1.0) { return no; }
    vec3 o = ro - roll_m;
    float far = length(cross(o, rd)); if (far > length(vec2(R, H)) + 2.0) { return no; }
    vec3 a = vec3(dot(o, roll_e), dot(o, roll_f), dot(o, roll_axis));
    vec3 d = vec3(dot(rd, roll_e), dot(rd, roll_f), dot(rd, roll_axis));
    vec4 best = no;
    if (abs(d.z) > 1e-5) {
        float t = (-H * sign(d.z) - a.z) / d.z; vec3 q = a + d * t;
        if (t > 0.0 && inRing(q)) { best = vec4(t, 2.0, length(q.xy), sign(q.z)); }
    }
    float A = dot(d.xy, d.xy), Bq = dot(a.xy, d.xy);
    if (A > 1e-7) {
        float D = Bq * Bq - A * (dot(a.xy, a.xy) - R * R);
        if (D > 0.0) {
            float t = (-Bq - sqrt(D)) / A; vec3 q = a + d * t;
            if (t > 0.0 && t < best.x && abs(q.z) <= H && (roll_k.z <= 0.0 || abs(atan(q.y, q.x)) > roll_k.z)) { best = vec4(t, 1.0, q.z, atan(q.y, q.x)); }
        }
        D = Bq * Bq - A * (dot(a.xy, a.xy) - r * r);
        if (D > 0.0) {
            float t = (-Bq + sqrt(D)) / A; vec3 q = a + d * t;
            if (t > 0.0 && t < best.x && abs(q.z) <= H && (roll_k.z <= 0.0 || abs(atan(q.y, q.x)) > roll_k.z)) { best = vec4(t, 3.0, q.z, atan(q.y, q.x)); }
        }
    }
    if (roll_k.z > 0.0) {
        for (int i = 0; i < 2; i++) {
            float g = i == 0 ? roll_k.z : -roll_k.z;
            vec2 n = vec2(-sin(g), cos(g)); float dn = dot(d.xy, n);
            if (abs(dn) > 1e-6) {
                float t = -dot(a.xy, n) / dn; vec3 q = a + d * t; float w = dot(q.xy, vec2(cos(g), sin(g)));
                if (t > 0.0 && t < best.x && abs(q.z) <= H && w >= r && w <= R) { best = vec4(t, 4.0, w, float(i)); }
            }
        }
    }
    return best;
}
float blocked(vec3 ro, vec3 rd) {
    for (int i = 0; i < 9; i++) {
        if (box_s[i].x > 0.0 && hitBox(ro, rd, box_p[i], box_s[i]).x < 5000.0) { return 1.0; }
    }
    return hitRoll(ro, rd).x < 5000.0 ? 1.0 : 0.0;
}

// ---- the floor and what is stuck to it ---------------------------------
vec3 strip(vec3 below, float sd, float drop, float v, vec3 c, float light) {
    below *= mix(vec3(1.0), vec3(0.60, 0.50, 0.68), 0.55 * (1.0 - smoothstep(-5.0, 9.0, drop)));
    if (sd > 0.0) { return below; }
    float k = v / H;
    vec3 t = c;
    t += (vec3(1.0) - t) * 0.075 * exp(-pow((k + 0.42) / 0.30, 2.0)) * light;
    t += (vec3(1.0) - t) * 0.16 * (1.0 - smoothstep(0.6, 2.2, abs(v + H - 1.6)));
    t *= 1.0 - 0.16 * smoothstep(0.93, 1.0, k);
    return t;
}
bool glows; float wordWay;
vec3 stick(vec2 q, float endA, float endB) {
    glows = false;
    vec3 c = floor_c.rgb;
    float XR = tape2.w, D = 0.70710678;
    vec2 off = vec2(5.0, 6.0);
    float L0 = LEAD + XR, step_ = 2.0 * XR + P;
    if (word.w > 0.0) {
        vec2 u = vec2((q.x - word.x - wordWay) / 1920.0 + 0.5, (q.y - word.y) * 2.0 / 2160.0 + 0.5);
        float up = q.y - word.y, over = max(roll_k.w - 20.0 - length(q - vec2(word.z, word.y)), 0.0);
        if (q.x > word.z && over <= 0.0 && u.x > 0.0 && u.x < 1.0 && abs(u.y - 0.5) < 0.34) { c = mix(c, ink_c.rgb, ink(u) * word.w * mix(1.0, smoothstep(10.0, 130.0, q.x - word.z), smoothstep(80.0, 118.0, abs(up)))); }
    }
    if (abs(q.y) < 4.2 * P && q.x < XR + 2.0 * H) {
        for (int i = 0; i < 7; i++) {
            float k = float(i), dir = i % 2 == 0 ? 1.0 : -1.0, y = (k - 3.0) * P;
            float s0 = i == 0 ? 0.0 : L0 + (k - 1.0) * step_ + P;
            if (endA > s0 && abs(q.y - y) < H + 30.0) {
                float a0 = i == 0 ? -LEAD : -XR;
                float sd = 1e6, dr = 1e6, v = 0.0;
                for (int j = 0; j < 2; j++) {
                    vec2 e = j == 0 ? q : q - off;
                    float a = e.x * dir, b = e.y - y;
                    float s = abs(b) - H;
                    s = max(s, i == 0 ? a0 - a : (b - (a + XR)) * D);
                    if (i < 6) { s = max(s, ((a - XR) - b) * D); }
                    s = max(s, a - (a0 + endA - s0));
                    if (i == 3) { s = max(s, e.x - tape.z); }
                    if (j == 0) { sd = s; v = b; } else { dr = s; }
                }
                vec3 t = tape_c.rgb, w = paper_c.rgb;
                if (i == 3 && abs(q.x - tape2.x) < tape.w - 10.0 * abs(v) / H * 3.0) { t = hot_c.rgb; w = ink_c.rgb; if (sd <= 0.0) { glows = true; } }
                bool shown = abs(q.x) < 955.0 && !(i == 0 && q.x > 150.0) && !(i == 6 && q.x > 236.0) && !(word.w > 0.0) && says.z < 1.5 && !(i > 0 && i < 6 && q.x > -100.0);
                bool hour = i > 0 && i < 6 && q.x > 530.0 && q.x < 744.0 && abs(v) < 36.0 && word.w <= 0.0;                  // the hours are printed large too: two columns of three
                if (i == 3 && glows && q.x > tape2.x) { shown = false; }   // the late notice comes with the colour
                if (sd <= 0.0 && says.z < 0.5) { if (i == 0) { t = mix(t, w, big(vec2(q.x - title.x, v), vec2(1920.0, 930.0), vec2(474.0, 74.0))); } }
                else if (sd <= 0.0 && i == 3 && glows && q.x > tape2.x) { t = mix(t, w, big(vec2(q.x - title.y, v), vec2(3024.0, 180.0), vec2(198.0, 37.0))); }
                else if (sd <= 0.0 && hour && !(i == 3 && glows)) { float j = k - 1.0, col = mod(j, 2.0); t = mix(t, w, ink(vec2(2970.0 + 830.0 * col + (q.x - 740.0) * 3.6, 480.0 + 300.0 * floor(j * 0.5) + v * 3.6) / vec2(3840.0, 2160.0))); }
                else if (sd <= 0.0 && shown) { t = mix(t, w, print_at(vec2(q.x, v), k)); }
                c = strip(c, sd, dr, v, t, 1.0);
            }
            if (i < 6) {
                float s1 = L0 + k * step_;
                if (endA > s1 && abs(q.x - dir * XR) < H + 30.0) {
                    float sd = 1e6, dr = 1e6, v = 0.0;
                    for (int j = 0; j < 2; j++) {
                        vec2 e = j == 0 ? q : q - off;
                        float a = (e.x - dir * XR) * dir, b = e.y - y;
                        float s = max(abs(a) - H, (a - b) * D);
                        s = max(s, (b - P + a) * D);
                        s = max(s, b - (endA - s1));
                        if (i == 2) { s = max(s, e.x - tape.z); }
                        if (j == 0) { sd = s; v = a * dir; } else { dr = s; }
                    }
                    vec3 t = back_c.rgb;
                    if (i == 3 && abs(q.x - tape2.x) + (q.y - y) < tape.w) { t = mix(hot_c.rgb, paper_c.rgb, 0.25); }
                    c = strip(c, sd, dr, v, t, 0.6);
                }
            }
        }
    }
    if (endB > tape2.y) {
        float sd = 1e6, dr = 1e6;
        for (int j = 0; j < 2; j++) {
            vec2 e = j == 0 ? q : q - off;
            float s = max(abs(e.y) - H, tape2.y + teeth(e.y) - e.x);
            s = max(s, e.x - endB + (tape2.z > 0.0 ? teeth(e.y + 5.0) : 0.0));
            if (j == 0) { sd = s; } else { dr = s; }
        }
        vec3 t = fresh_c.rgb;
        if (sd <= 0.0) {
            t = mix(t, paper_c.rgb, big(vec2(q.x - says.x, q.y), vec2(1110.0, 630.0), vec2(274.0, 74.0)));
            if (q.x < says.w) { t = mix(t, paper_c.rgb, big(vec2(q.x - says.y, q.y), vec2(1110.0, 1230.0), vec2(274.0, 74.0))); }
        }
        c = strip(c, sd, dr, q.y, t, 1.0);
    }
    if (pill.z > 0.01) {
        float up = 13.0 * (1.0 - pill.w);
        vec2 e = (q - pill.xy + vec2(0.0, up * 0.4)) / (pill.z * (1.0 - 0.04 * pill.w));
        vec2 w = vec2(118.0, 41.0);
        vec2 z = e - vec2(up * 0.9, up * 1.1 + 2.0);
        float sh = length(vec2(max(abs(z.x) - w.x + w.y, 0.0), z.y)) - w.y;
        c *= mix(vec3(1.0), vec3(0.55, 0.40, 0.50), 0.62 * (1.0 - smoothstep(-6.0, 3.0 + up * 0.9, sh)));
        float sd = length(vec2(max(abs(e.x) - w.x + w.y, 0.0), e.y)) - w.y;
        if (sd < 0.0) {
            vec3 t = paper_c.rgb * (1.0 - 0.10 * smoothstep(0.55, 1.0, e.y / w.y));
            t = mix(t, ink_c.rgb, big(e, vec2(3120.0, 1980.0), vec2(118.0, 37.0)));
            c = t; glows = true;
        }
    }
    return c;
}

vec3 effectAt(vec2 p, float t, vec2 j) {
    vec4 A = cam_a + cam_va * t, Bc = cam_b + cam_vb * t;
    float cy = cos(Bc.x), sy = sin(Bc.x), cp = cos(Bc.y), sp = sin(Bc.y), cr = cos(Bc.z), sr = sin(Bc.z);
    p = vec2(cr * p.x + sr * p.y, -sr * p.x + cr * p.y);
    vec3 right = vec3(cy, sy, 0.0), down = vec3(-sy * cp, cy * cp, -sp), fwd = vec3(sy * sp, -cy * sp, -cp);
    vec3 ro = vec3(A.xy, 0.0) - fwd * (A.w / A.z);
    vec3 rd = normalize(right * p.x + down * p.y + fwd * A.w);
    setRoll(roll_v.xy * t);
    vec3 L = toLight(j);
    float best = rd.z < -1e-4 ? -ro.z / rd.z : 1e8;
    int what = 0; int which = 0; vec4 h = vec4(0.0);
    for (int i = 0; i < 9; i++) {
        if (box_s[i].x > 0.0) {
            vec4 b = box_p[i]; if (i == 0) { b.x += box_v * t; }
            vec4 g = hitBox(ro, rd, b, box_s[i]);
            if (g.x < best) { best = g.x; h = g; what = 1; which = i; }
        }
    }
    vec4 g = hitRoll(ro, rd);
    if (g.x < best) { best = g.x; h = g; what = 2; }
    vec3 at = ro + rd * best, c, n = vec3(0.0, 0.0, 1.0);
    float gloss = 0.0;
    if (what == 0) {
        wordWay = word_v * t;
        c = stick(at.xy, tape.x + roll_v.z * t, tape.y + roll_v.w * t);
    } else if (what == 1) {
        vec4 b = box_p[which], s = box_s[which];
        float w = b.w, side = abs(h.y);
        vec3 l = side < 1.5 ? vec3(sign(h.y), 0.0, 0.0) : (side < 2.5 ? vec3(0.0, sign(h.y), 0.0) : vec3(0.0, 0.0, 1.0));
        n = vec3(cos(w) * l.x - sin(w) * l.y, sin(w) * l.x + cos(w) * l.y, l.z);
        c = kraft_c.rgb * s.w;
        float band = s.y * 0.30;
        if (side > 2.5) {
            float x = h.z, y = h.w;
            float seam = abs(y);
            if (seam < band) { c = mix(tape_c.rgb, vec3(1.0), 0.05 + 0.07 * step(y, -band * 0.35)); }
            vec2 q = vec2(x - s.x * 0.50, y - s.y * 0.66);
            vec2 z = vec2(s.x * 0.36, s.y * 0.24);
            if (abs(q.x) < z.x && abs(q.y) < z.y) {
                c = paper_c.rgb; float u = (q.x + z.x) / (2.0 * z.x), v = (q.y + z.y) / (2.0 * z.y);
                if (v > 0.45 && v < 0.86 && u > 0.10 && u < 0.90 && bars((u - 0.10) / 0.80 * 9.0)) { c = ink_c.rgb; }
                if (v > 0.17 && v < 0.30 && u > 0.10 && u < 0.62) { c = ink_c.rgb; }
            }
            float e = min(s.x - abs(x), s.y - abs(y));
            c += (vec3(1.0) - c) * 0.35 * (1.0 - smoothstep(0.4, 1.8, e));
        } else if (side < 1.5) {
            if (abs(h.w) < band && at.z - b.z > s.z * 0.58) { c = mix(tape_c.rgb, vec3(1.0), 0.03); }
        }
        c *= 1.0 - 0.10 * smoothstep(0.30, 0.0, (at.z - b.z) / s.z) * step(side, 2.5);
    } else {
        vec3 rel = at - roll_m; float z = dot(rel, roll_axis); vec3 rad = rel - roll_axis * z; float r = length(rad);
        if (h.y < 1.5) {
            n = rad / r; c = tape_c.rgb; gloss = 1.0;
            float turn = atan(dot(rad, roll_f), dot(rad, roll_e)), along_ = turn * r;          // a paper label and the loose end: one can see it roll
            vec2 q = vec2(abs(along_) - 46.0, abs(z) - 40.0);
            if (max(q.x, q.y) < 0.0) { c = paper_c.rgb; if (abs(z + 8.0) < 20.0 && abs(along_) < 34.0 && bars((along_ + 34.0) / 68.0 * 11.0)) { c = ink_c.rgb; } if (abs(z - 24.0) < 3.5 && abs(along_ + 12.0) < 22.0) { c = ink_c.rgb; } gloss = 0.25; }
            c = mix(c, vec3(1.0), 0.45 * (1.0 - smoothstep(0.8, 2.4, abs(along_ + 64.0))));
            c += (vec3(1.0) - c) * 0.14 * (1.0 - smoothstep(0.8, 3.0, abs(abs(z) - H + 2.0)));
        } else if (h.y < 2.5) {
            n = roll_axis * h.w; float R = roll_k.w;
            c = mix(tape_c.rgb, back_c.rgb, 0.16);
            float ring = r / R;
            c *= 0.93 + 0.07 * smoothstep(0.25, 0.75, abs(fract(ring * 17.0) - 0.5) * 2.0);
            if (ring < 0.555) {
                c = kraft_c.rgb * (ring < 0.49 ? 1.12 : 1.0);
                float an = atan(dot(rad, roll_f), dot(rad, roll_e)) / 6.2831853;
                if (abs(ring - 0.522) < 0.011 && fract(an * 3.0 + 0.5) < 0.42 && fract(an * 36.0) > 0.4) { c = mix(c, ink_c.rgb, 0.8); }
            }
            else { c *= 0.80 + 0.20 * smoothstep(0.555, 0.60, ring); c += (vec3(1.0) - c) * 0.22 * smoothstep(0.978, 0.992, ring); }
        } else if (h.y < 3.5) { n = -rad / r; c = kraft_c.rgb * 0.80; }
        else {
            float g2 = h.w < 0.5 ? 1.0 : -1.0; float an = g2 * roll_k.z;
            n = -normalize(-roll_e * sin(an) + roll_f * cos(an)) * g2;
            c = r / roll_k.w < 0.555 ? kraft_c.rgb * 0.9 : mix(tape_c.rgb, back_c.rgb, 0.45);
        }
    }
    bool own = (what == 1 && which == 0) || (what == 0 && glows);
    float face = max(dot(n, L), 0.0);
    float dark = 0.0;
    if (what == 0 || face > 0.0) { dark = blocked(at + n * 0.4, L); }
    float lit = what == 0 ? 1.0 - dark : face * 1.36 * (1.0 - dark);
    vec3 shade = c * vec3(0.66, 0.53, 0.60);
    if (what == 0) { shade = c * vec3(0.70, 0.60, 0.76); }
    c = mix(shade, c, min(lit, 1.0));
    float panes = windowLight(at.xy - L.xy / L.z * at.z);
    c *= mix(1.0, 0.955 + 0.10 * panes, sun * (0.35 + 0.65 * lit));
    if (gloss > 0.0) {
        vec3 hv = normalize(L - rd); float s = max(dot(n, hv), 0.0);
        c += (vec3(1.0) - c) * (0.42 * pow(s, 60.0) + 0.16 * pow(s, 9.0)) * (1.0 - dark);
    }
    if (dim.w > 0.0 && !own) { c *= mix(vec3(1.0), vec3(0.30, 0.20, 0.36), dim.w * smoothstep(dim.z - 170.0, dim.z + 10.0, length(at.xy - dim.xy))); }
    return c;
}
vec4 effect(vec2 uv) {
    vec2 p = (uv - 0.5) * resolution;
    float n = samples, turn = hash(p + 7.0);
    vec2 odd = floor(mod(p + 4096.0, 2.0)); float part = (odd.x * 2.0 + abs(odd.x - odd.y)) * 0.25 + 0.125;   // four neighbours look at four moments
    vec3 sum = vec3(0.0);
    int N = int(n + 0.5);
    for (int i = 0; i < N; i++) {
        float k = float(i);
        vec2 sub = fract(vec2(0.5) + k * vec2(0.7548777, 0.5698403)) - 0.5;
        float t = (k + part) / n - 0.5;
        float a = 6.2831853 * fract(turn + k * 0.6180340), r = sqrt((k * 7.0 - floor(k * 7.0 / n) * n + 0.5) / n);
        vec3 c = effectAt((p + sub) / px, t, vec2(cos(a), sin(a)) * r);
        sum += c * c;
    }
    return vec4(sqrt(sum / n), 1.0);
}
