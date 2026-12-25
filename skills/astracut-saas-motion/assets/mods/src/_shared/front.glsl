// How far an effect has come at a place: a front that crosses the target, opens from a point, or all at once.
uniform int front;         // 0 crosses, 1 from a point, 2 everywhere
uniform vec2 front_way;    // per px
uniform vec2 front_from;   // px
uniform float front_long;  // px a front has to go
uniform float front_soft;  // px
uniform float amount;
float come(vec2 at) {
    if (front == 2) { return clamp(amount, 0.0, 1.0); }
    float s = front == 1 ? length(at - front_from) : dot(at - front_from, front_way) + front_long * 0.5;
    return clamp((amount * (front_long + front_soft) - s) / max(front_soft, 0.001), 0.0, 1.0);
}
