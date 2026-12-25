#version 300 es
#define ALLOW_INCLUDES
#extension GL_ARB_shading_language_include : enable

precision         highp float;
in vec2           v_texcoord; // is in 0-1
uniform sampler2D tex;

uniform float     noise;
uniform float     brightness;

#include "defines.h"
#if USE_CM
const int sourceTF = SOURCE_TF;
const int targetTF = TARGET_TF;
#include "CM.glsl"
#endif

#include "blurFinish.glsl"

layout(location = 0) out vec4 fragColor;
void main() {
    vec4 pixColor = texture(tex, v_texcoord);

    // Dither Press rising screen. Fixed output-pixel phase, nine ink levels.
    const int band[8] = int[8](0,4,2,6,1,5,3,7);
    ivec2 site = ivec2(gl_FragCoord.xy);
    float luma = dot(pixColor.rgb,vec3(.2126,.7152,.0722));
    int density = int(clamp(floor(luma * 8.0 + .5),0.,8.));
    bool mark = band[(site.x-site.y)&7] < density;
    vec3 paper = vec3(3.,28.,16.)/255.;
    vec3 leaf = vec3(134.,238.,118.)/255.;
    pixColor.rgb = (mark ? leaf : paper)*pixColor.a;

    fragColor = blurFinish(pixColor, v_texcoord, noise, brightness
#if USE_CM
                           ,
                           sourceTF, targetTF, convertMatrix, srcTFRange, dstTFRange
#endif
    );
}
