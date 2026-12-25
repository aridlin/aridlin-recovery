# Interactive profile for the RAM-backed live desktop.
[[ -o interactive ]] || return
export LANG=C.UTF-8 LC_MESSAGES=C.UTF-8 LANGUAGE=en_US:en
export SHELL=/usr/bin/zsh
export EDITOR=nvim VISUAL=nvim
setopt AUTO_CD
HISTSIZE=4000
SAVEHIST=0
unset HISTFILE

bindkey -e
bindkey '^[[1;5C' forward-word
bindkey '^[[1;5D' backward-word
for _map in emacs viins vicmd; do
  bindkey -M "$_map" '^[[3~' delete-char
done
unset _map
if (( ! $+functions[compdef] )); then
  autoload -Uz compinit
  compinit -i
fi
zstyle ':completion:*' matcher-list 'm:{a-z}={A-Z}'

alias cls='clear'
alias ll='ls -lah --color=always'
alias ..='cd ..'
alias grep='grep --color=auto'
alias srcme='source ~/.zshrc'
alias edzsh='nvim ~/.zshrc'
alias edit='nvim'
alias netman='nmtui'
alias smon='btop'
alias matrix='cmatrix -C green'
alias files='lf'
alias explorer='yazi'
alias calc='bc -l <<<'
alias 'cd.'='cd_up'
if (( $+commands[micro] )); then
  alias edzsh='micro ~/.zshrc'
  alias mpad='micro'
fi
if [[ -n $WAYLAND_DISPLAY ]] && (( $+commands[wl-copy] )); then
  alias c='tee >(wl-copy)'
elif [[ -n $DISPLAY ]] && (( $+commands[xclip] )); then
  alias c='tee >(xclip -selection clipboard)'
fi
if (( $+commands[curl] )); then
  alias weather='curl -fsS https://wttr.in'
fi

cd_up() {
  local n=${1:-1} dest=''
  if [[ $n != <1-100> || $# -gt 1 ]]; then
    print -u2 'Usage: cd. [1-100]'
    return 2
  fi
  repeat "$n" dest+='../'
  builtin cd -- "$dest"
}

# Query the actual aliases so edits are reflected after srcme.
ahelp() {
  local key
  for key in ${(ok)aliases}; do
    [[ -z $1 || "$key ${aliases[$key]}" == *"$1"* ]] || continue
    printf '\033[38;5;114m%-13s\033[0m %s\n' "$key" "${aliases[$key]}"
  done
  print 'cd. N   move up N directories     swayhelp   desktop keys'
}

swayhelp() {
  if [[ -n $HYPRLAND_INSTANCE_SIGNATURE ]]; then
    print -P '%F{114}ARIDLIN  /  HYPRLAND%f'
    print 'Super+E       Files'
    print 'Super+Return  Shell'
    print 'Super+J       Change split direction'
    print 'Super+arrows  Focus a tile'
    print 'Super+C       Close window'
    print 'Super+Space   Toggle floating'
    print 'Super+drag    Move (left button) or resize (right button)'
    [[ ! -x /run/arid/disc/Kalwer/kalwer ]] || print 'Alt+Space     Kalwer'
    print 'Alt+Shift     Switch input layout'
  fi
  print 'Alt+Tab       Cycle windows'
  print 'Ctrl+← / →    Move by word in Zsh'
}

random_potato_fact() {
  awk -v width="$((COLUMNS-14))" 'length <= width' "$HOME/.config/zsh/potato-facts.txt" | shuf -n 1
}

# Leave redirected commands, file managers and nested shells quiet.
if [[ -t 1 && -t 0 && -z $ZSH_EXECUTION_STRING && -z $POTATO_BANNER_SHOWN && $TERM != dumb ]]; then
  export POTATO_BANNER_SHOWN=1
  if (( $+commands[fastfetch] && COLUMNS >= 70 && LINES >= 22 )); then
    if (( COLUMNS >= 104 && LINES >= 38 )); then
      fastfetch --logo arch --structure os:kernel:uptime:shell:terminal:cpu:memory
    else
      fastfetch --logo arch_small --structure os:kernel:uptime:shell:memory
    fi
  fi
  print -nP '%F{214}'
  if (( COLUMNS >= 100 && LINES >= 28 )); then
    cat "$HOME/.config/zsh/potato.txt"
  else
    print "POTATO OS    /    use 'ahelp' for aliases"
  fi
  print -P "Potato Fact%f  $(random_potato_fact)"
fi

if [[ -t 0 && -t 1 && -o monitor && -r /usr/share/zsh-theme-powerlevel10k/powerlevel10k.zsh-theme && $TERM != (linux|dumb) ]]; then
  source "$HOME/.p10k.zsh"
  if (( $+functions[p10k] )); then
    p10k reload
  else
    source /usr/share/zsh-theme-powerlevel10k/powerlevel10k.zsh-theme
  fi
else
  PROMPT=$'%F{240}╭─%F{39}%~%f\n%F{240}╰─%f '
  RPROMPT='%(?.%F{70}✔.%F{160}✘ %?)%f  %F{66}%*%f'
fi

if (( ! $+functions[_zsh_autosuggest_start] )) && [[ -r /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh ]]; then
  source /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh
fi
if (( ! $+functions[_zsh_highlight] )) && [[ -r /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh ]]; then
  source /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh
fi
