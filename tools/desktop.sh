#!/bin/bash
# Add pinned, offline editor plugins and the packaged Powerlevel10k theme.
set -euo pipefail
root=$(realpath "$1")/root
args=()
if [[ -n ${ARID_EDITOR_PLUGINS:-} ]]; then args+=(--local "$ARID_EDITOR_PLUGINS"); fi
if [[ ${ARID_PERSONAL_THEMES:-0} == 1 ]]; then args+=(--personal-themes); fi
python3 -B editor/stage.py "$root" "${args[@]}"

# Copy only package-owned theme files, never a user's shell configuration.
if pacman -Qq zsh-theme-powerlevel10k >/dev/null 2>&1; then
    while IFS= read -r item; do
        case "$item" in
            /usr/share/zsh-theme-powerlevel10k/*|/usr/share/licenses/zsh-theme-powerlevel10k/*)
                if [[ -f $item && ! -L $item && $item != *.zwc ]]; then
                    install -Dm"$(stat -c %a "$item")" "$item" "$root$item"
                fi ;;
        esac
    done < <(pacman -Qql zsh-theme-powerlevel10k)
fi
