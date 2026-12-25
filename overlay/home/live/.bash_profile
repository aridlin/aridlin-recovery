if [[ $(tty) == /dev/tty1 ]]; then
    export GTK_THEME=Adwaita:dark XCURSOR_THEME=Adwaita XCURSOR_SIZE=24
    export XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=Hyprland
    export QT_QPA_PLATFORM='wayland;xcb'
    export LANG=C.UTF-8
    if ! grep -qw arid.basic /proc/cmdline; then
        start-hyprland > /home/live/compositor.log 2>&1
    fi
    export XDG_SESSION_TYPE=x11 XDG_CURRENT_DESKTOP=Openbox QT_QPA_PLATFORM=xcb
    export LIBGL_ALWAYS_SOFTWARE=1
    exec startx /usr/local/bin/arid-x11 -- :0 vt1 -nolisten tcp > /home/live/fallback.log 2>&1
fi
