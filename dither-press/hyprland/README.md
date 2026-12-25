# Dither Press for Hyprland

Tested with Hyprland 0.57.2 on Intel UHD graphics. The blur finish shader
uses the eight-pixel rising screen from [Dumb-ass Dither](../dumbass.py).
It maps backdrop luminance to nine coverage levels between forest ink and
leaf green. The border shader prints a short diagonal run next to each
corner. Both keep the foreground application content intact.

## Try it for one session

From this directory, check the installed version and load the overrides.
This changes shader selection for the current compositor session.

```sh
hyprctl version
hyprctl reloadshaders "$PWD/shaders"
```

Merge these values into the corresponding Lua settings. Proportional
blending lets the effect follow cut corners and transparent margins. It
affects all apps using blur. The window needs a translucent background.

```lua
hl.config({
    render = { use_shader_blur_blend = true },
    decoration = {
        blur = {
            enabled = true, size = 1, passes = 1,
            brightness = 1.0, contrast = 1.0, noise = 0.0,
            proportional = true, new_optimizations = false,
        },
    },
})
```

This still runs a downsample and upsample before printing the final image.
Larger pass counts increase the GPU work. To keep the default borders, put
just `blurfinish.frag` in a separate directory and load that directory.

Run `hyprctl reloadshaders` with no arguments to reset shader selection.
Restore your old Lua values and reload Hyprland to undo the blur settings.

## Load at login

Copy the two fragment files into `~/.config/hypr/press/`. In your existing
startup handler, run the following command using a shell. The version guard
leaves new compositor versions on their bundled shaders until you check
compatibility.

```sh
case "$(hyprctl version)" in
  'Hyprland 0.57.2 '*) hyprctl reloadshaders "$HOME/.config/hypr/press" ;;
esac
```

The fragment files adapt Hyprland v0.57.2's
[blur finish](https://github.com/hyprwm/Hyprland/blob/v0.57.2/src/render/shaders/glsl/blurfinish.frag)
and [border](https://github.com/hyprwm/Hyprland/blob/v0.57.2/src/render/shaders/glsl/border.frag)
under the [BSD 3-Clause license](LICENSE.hyprland).
