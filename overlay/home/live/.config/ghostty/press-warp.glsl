// Aridlin Recovery / Dither Press
// An elastic ink stroke follows the text caret. Keep the actual glyphs
// at their original coordinates, including the character under the caret.
float pressDot(vec2 point, float pitch, float radius) {
    vec2 grid = point / pitch;
    grid.x += mod(floor(grid.y), 2.0) * 0.5;
    float d = length(fract(grid) - 0.5) * pitch;
    return 1.0 - smoothstep(radius - 0.5, radius + 0.5, d);
}

void mainImage(out vec4 color, in vec2 pixel) {
    color = texture(iChannel0, pixel / iResolution.xy);

    // Print the shell's furniture entirely in the reserved padding. Pixel
    // coordinates start at the lower left. Keep the 1 px rules on that grid.
    float x = pixel.x;
    float y = iResolution.y - pixel.y;
    float w = iResolution.x;
    float h = iResolution.y;
    vec3 paper = iBackgroundColor;
    vec3 site = vec3(.00273,.02519,.01033);
    vec3 rule = vec3(.0152,.150,.0529);
    vec3 ink = iFocus > 0 ? iCursorColor : vec3(.112,.319,.156);
    float margin = min(x, w - x);
    if (y < 38.0) {
        float rise = clamp(x - min(w * .32, 235.), 0., 8.);
        float edge = 37. - rise;
        float z = w - x - .5 * y;
        vec3 c = y < edge ? site : paper;
        if (abs(edge - y) < .75) c = rule;
        if (y < 29.) {
            float density = smoothstep(min(.44*w,310.),w,x + y*.64);
            c = mix(c,ink, .46 * density * pressDot(pixel,4.,1.43));
            // Three stencil cuts and a reversed prompt cut into the same tab.
            float slant = x + .42 * y;
            if (slant < 66.) c = ink;
            if (slant > 19. && slant < 49. && mod(slant-19.,10.) < 6. &&
                y >= 7. && y < 24.) c = paper;
            if (abs(x - (88.-abs(y-15.))) < 1.8 && abs(y-15.) < 7.) c = ink;
            if (x > 92. && x < 104. && abs(y-21.) < 1.25) c = ink;
            if (z < 54.) c = paper;
            if (z > 7. && z < 40. && y >= 11. && y < 19.) {
                c = mod(z-7.,6.) < 4. ? ink : paper;
            }
        }
        color = vec4(c,1.);
        return;
    }
    if (pixel.y < 13.) {
        float pos = clamp(iCurrentCursor.x / w,0.,1.);
        float u = (x - 16.) / max(w - 32.,1.);
        float dash = mod(x + pixel.y*.5,5.);
        float density = clamp(1.-abs(u-pos)*12.,0.,1.);
        vec3 c = paper;
        if (pixel.y < 3.) c = rule;
        if (u >= 0. && u <= 1. && pixel.y > 4. && pixel.y < 10. && dash < 3.)
            c = mix(rule,ink,density);
        color = vec4(c,1.);
        return;
    }
    if (margin < 10.) {
        float caret = iCurrentCursor.y - iCurrentCursor.w*.5;
        float level = 1. - smoothstep(0.,max(2.*iCurrentCursor.w,25.),abs(caret-pixel.y));
        float hatch = step(mod(margin+pixel.y,5.),2.);
        vec3 c = mix(paper,rule,.65*hatch);
        if (margin < 2.) c = mix(rule,ink,level);
        if (x > w-10. && abs(caret-pixel.y) < margin*.65) c = ink;
        color = vec4(c,1.);
        return;
    }

    float age = iTime - iTimeCursorChange;
    if (iFocus == 0 || iCursorVisible == 0 || age < 0.0 || age >= 0.33 ||
        iCurrentCursor.w <= 0.0 || iPreviousCursor.w <= 0.0) return;

    // Ghostty supplies the upper left corner and positive cell dimensions.
    vec2 delta = iCurrentCursor.xy - iPreviousCursor.xy;
    float travel = length(delta);
    if (travel < 1.0) return; // cursor style changes are not moves
    vec2 center = iCurrentCursor.xy + iCurrentCursor.zw * vec2(0.5, -0.5);
    vec2 local = pixel - center;
    if (all(lessThanEqual(abs(local), iCurrentCursor.zw * 0.5))) return;

    // Let long jumps stretch farther without painting across a full screen.
    float cell = max(iCurrentCursor.w, iCurrentCursor.z * 1.6);
    float duration = mix(0.165, 0.33, smoothstep(0.0, 9.0 * cell, travel));
    float t = age / duration;
    if (t >= 1.0) return;
    vec2 axis = delta / travel;
    float along = -dot(local, axis);
    float across = dot(local, vec2(-axis.y, axis.x));
    float span = min(travel, 12.0 * cell);
    float tail = span * (1.0 - smoothstep(0.04, 1.0, t));
    float head = span * (1.0 - smoothstep(0.0, 0.50, t));
    if (along < head - cell || along > tail + cell || abs(across) > cell) return;

    // The two ends converge at different rates. Dots expand into a solid
    // leading edge and collapse to paper as the tail catches up.
    float u = clamp((along - head) / max(1.0, tail - head), 0.0, 1.0);
    float width = dot(abs(vec2(axis.y,axis.x)), iCurrentCursor.zw);
    float radius = max(1.8, 0.46 * width) * (1.0 - 0.54 * u);
    float endCap = max(0.0, max(head - along, along - tail)) * 1.55;
    float distanceToEdge = length(vec2(endCap, across)) - radius;
    float shape = 1.0 - smoothstep(-0.7, 0.7, distanceToEdge);
    float dots = pressDot(pixel, max(3.0, cell * 0.20), radius * 0.26);
    float coverage = mix(1.0, dots, smoothstep(0.06, 0.86, u));
    float fade = 1.0 - smoothstep(0.48, 1.0, t);
    float darkPixel = 1.0 - smoothstep(0.08, 0.36, length(color.rgb - iBackgroundColor));
    color.rgb = mix(color.rgb, iCursorColor, 0.83 * coverage * shape * fade * darkPixel);
}
