// A rounded rectangle anywhere on the picture, flat or in perspective. card_x, card_y and card_w turn a picture
// pixel into a pixel on the card, measured from its middle.
uniform vec3 card_x;
uniform vec3 card_y;
uniform vec3 card_w;
uniform vec2 half_box;
uniform float corner;
vec3 on_card(vec2 at) {
    vec3 q = vec3(at, 1.0);
    float w = dot(card_w, q);
    return vec3(dot(card_x, q) / w, dot(card_y, q) / w, w);   // z <= 0: behind the horizon of a tilted card
}
float box(vec2 p) {
    vec2 q = abs(p) - half_box + corner;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - corner;
}
// The way out of the card at p.
vec2 outward(vec2 p) {
    vec2 q = abs(p) - half_box + corner;
    vec2 n = q.x > 0.0 && q.y > 0.0 ? normalize(q) : (q.x > q.y ? vec2(1.0, 0.0) : vec2(0.0, 1.0));
    return n * vec2(p.x < 0.0 ? -1.0 : 1.0, p.y < 0.0 ? -1.0 : 1.0);
}
