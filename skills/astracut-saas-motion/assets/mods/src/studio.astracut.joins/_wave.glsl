//#include _common.glsl
uniform vec2 mid;            // pixels
uniform float front;         // width of a front
uniform float reach1;        // radius of the tint, outer foot of its front
uniform float reach2;        // radius of the new theme
uniform vec4 tint;
uniform float tint_amount;
uniform float push;
float ring(float reach, float r) { return smoothstep(0.0, 1.0, (reach - r) / front); }
