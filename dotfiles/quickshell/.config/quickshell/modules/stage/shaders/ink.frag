#version 440
#extension GL_GOOGLE_include_directive : enable

// A title on the liquid active card, which has the window's colour (melt.frag): the text drawn in `dark` or `light`, whichever
// reads on that colour. Used as a layer effect (Ink.qml). Build: scripts/build-shaders.sh

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float side;
    float at;           // where along the window the text is, 0 to 1
    float texel;
    vec4 baseColor;
    vec4 dark;
    vec4 light;
};
layout(binding = 1) uniform sampler2D source;
layout(binding = 2) uniform sampler2D strip;

#include "edge.glsl"

void main() {
    float lum = dot(pow(edgeColor(strip, side, at, texel, baseColor.rgb), vec3(2.2)), vec3(0.2126, 0.7152, 0.0722));
    fragColor = vec4(lum > 0.18 ? dark.rgb : light.rgb, 1.0) * texture(source, qt_TexCoord0).a * qt_Opacity;
}
