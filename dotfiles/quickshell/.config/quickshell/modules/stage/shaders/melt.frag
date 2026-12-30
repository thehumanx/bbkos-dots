#version 440
#extension GL_GOOGLE_include_directive : enable

// The liquid active card (ActiveMark.qml): a rounded box (the bulge, around the card) melts into the window beside the
// rail. Both are distance fields and their smooth minimum is one shape with round necks, the technique of Caelestia's Blobs
// (github.com/caelestia-dots/shell); the window's own border goes on around it. Only what the bulge adds is drawn: never
// the window's contents, nor the parts of its border the bulge does not touch, which Hyprland draws.
// All lengths are logical pixels in the item. Build: scripts/build-shaders.sh

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float bulgeRadius;
    float windowRadius;     // of the border's outer edge
    float melt;             // the necks' radius
    float line;             // the window border's width
    float px;               // one physical pixel
    float side;             // 1: a left or right rail, 0: top or bottom
    float texel;            // one logical pixel along the strip, as a fraction of it
    vec2 size;
    vec4 bulge;             // x0, y0, x1, y1
    vec4 windowBox;         // the same, the border's outer edge
    vec4 lineColor;
    vec4 baseColor;         // under a translucent window
};
layout(binding = 1) uniform sampler2D strip;   // the window's outermost pixels along the rail

#include "edge.glsl"

float box(vec2 p, vec4 r, float radius) {
    vec2 h = (r.zw - r.xy) * 0.5;
    radius = min(radius, min(h.x, h.y));
    vec2 q = abs(p - (r.xy + r.zw) * 0.5) - h + radius;
    return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radius;
}

// Circular smooth minimum: the neck is a true arc of radius k, tangent to both shapes.
float smin(float a, float b, float k) {
    return max(k, min(a, b)) - length(max(vec2(k) - vec2(a, b), vec2(0.0)));
}

void main() {
    vec2 p = qt_TexCoord0 * size;
    float w = box(p, windowBox, windowRadius);
    float d = smin(box(p, bulge, bulgeRadius), w, max(melt, 0.01));

    float inside = clamp(0.5 - d / px, 0.0, 1.0);
    float edge = line > 0.0 ? inside * clamp(0.5 + (d + line) / px, 0.0, 1.0) : 0.0;
    float added = smoothstep(0.0, 0.25 * px, w - d) * clamp(0.5 + (w + line) / px, 0.0, 1.0);

    float t = side > 0.5 ? (p.y - windowBox.y - line) / (windowBox.w - windowBox.y - 2.0 * line)
                         : (p.x - windowBox.x - line) / (windowBox.z - windowBox.x - 2.0 * line);
    vec3 fill = edgeColor(strip, side, t, texel, baseColor.rgb);

    vec4 c = vec4(fill, 1.0) * (inside - edge) + vec4(lineColor.rgb * lineColor.a, lineColor.a) * edge;
    fragColor = c * added * qt_Opacity;
}
