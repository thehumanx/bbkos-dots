# The bbkOS prompt: sets a command apart from its output. The style and the switches come from the settings app
# (Appearance > Terminal) through ~/.local/state/bbkos/theme/prompt.fish, read again at each prompt, so an open terminal
# follows a change. docs/modules/fish.md. Colours are the terminal's own ANSI names, except the line colour.
#   card     a box around each command       divider  a line above each command    pills  coloured folder and branch
#   chat     a sent command moves right      tag      everything on one line       classic  starship
# fish draws the prompt once more with --final-rendering when a command is sent (fish_transient_prompt); that copy stays.

set -g VIRTUAL_ENV_DISABLE_PROMPT 1            # the venv's name is in the header; its own wrapper breaks --final-rendering
set -g __bbkos_code 0                          # exit code and run time of the last command, shown once
set -g __bbkos_ms 0
set -g __bbkos_ran 0                           # no blank line above the very first prompt
set -g __bbkos_roles fish_color_{normal,command,param,option,quote,valid_path}
for v in $__bbkos_roles
    set -q $v; and set -g __bbkos_saved_$v $$v
end

function __bbkos_load
    set -g __bbkos_p_style card
    set -g __bbkos_p_path 1
    set -g __bbkos_p_duration 1
    set -g __bbkos_p_clock 1
    set -g __bbkos_p_spacing 1
    set -g __bbkos_p_line brblack
    set -l dir $BBKOS_STATE_DIR
    test -n "$dir"; or set dir ~/.local/state/bbkos/theme
    test -r $dir/prompt.fish; and source $dir/prompt.fish
    if test "$__bbkos_p_style" = classic; and not type -q starship
        set -g __bbkos_p_style card
    end
    test "$__bbkos_p_style" = "$__bbkos_style"; and return
    set -g __bbkos_style $__bbkos_p_style
    if test $__bbkos_style = classic
        set -g fish_transient_prompt 0
        for v in $__bbkos_roles
            set -l saved __bbkos_saved_$v
            set -q $saved; and set -g $v $$saved; or set -eg $v
        end
        if not functions -q __bbkos_classic_left
            starship init fish --print-full-init | source
            functions -c fish_prompt __bbkos_classic_left
            functions -c fish_right_prompt __bbkos_classic_right
            __bbkos_define                     # starship's init replaced both functions
        end
    else
        set -g fish_transient_prompt 1
        # The typed command never looks like plain output: its first word is coloured and the rest bold, or in Tag coloured
        # too. Card and Tag have a right prompt and so no bold: its colour reset also ends bold, which fish (4.10) does
        # not notice, and the text typed after it would lose it.
        set -l rest normal --bold
        set -l bold --bold
        switch $__bbkos_style
            case card
                set rest normal
                set bold
            case tag
                set rest brcyan
                set bold
        end
        set -g fish_color_normal $rest
        set -g fish_color_command cyan $bold
        set -g fish_color_param $rest
        set -g fish_color_option $rest
        set -g fish_color_quote yellow $bold
        set -g fish_color_valid_path $bold --underline
    end
end

function __bbkos_remember --on-event fish_postexec
    set -g __bbkos_code $status
    set -g __bbkos_ms $CMD_DURATION
    set -g __bbkos_ran 1
end

function __bbkos_card_bottom --on-event fish_preexec
    test "$__bbkos_style" = card; or return
    set_color $__bbkos_p_line
    printf '╰%s╯\n' (string repeat -n (math "max(1, $COLUMNS - 2)") ─)
    set_color normal
end

function __bbkos_return; return $argv[1]; end

function __bbkos_time -a ms                    # 7300 -> 7s, 65000 -> 1m 5s, 3700000 -> 1h 1m
    set -l s (math -s0 "$ms / 1000")
    if test $s -lt 60
        echo $s's'
    else if test $s -lt 3600
        echo (math -s0 "$s / 60")m (math "$s % 60")s
    else
        echo (math -s0 "$s / 3600")h (math -s0 "$s % 3600 / 60")m
    end
end

# Folder, branch and venv, one per line. The branch is looked up once per prompt, not again when the command is sent.
function __bbkos_where
    test $__bbkos_p_path = 1; or return
    set -l parts (prompt_pwd -d 0 | string shorten -m (math "max(8, floor($COLUMNS / 2))") --left)
    test -n "$__bbkos_branch"; and set -a parts \ue0a0" "(string shorten -m 24 -- $__bbkos_branch)
    test -n "$VIRTUAL_ENV"; and set -a parts "("(path basename -- $VIRTUAL_ENV)")"
    printf '%s\n' $parts
end

# About the last command (failure, run time from 1 s), then the clock; one per line, coloured.
function __bbkos_info
    set -l dim (set_color brblack)
    test $__bbkos_code -ne 0; and echo (set_color red)"✗ $__bbkos_code"
    test $__bbkos_p_duration = 1 -a $__bbkos_ms -ge 1000; and echo $dim"took "(__bbkos_time $__bbkos_ms)
    test $__bbkos_p_clock = 1; and echo $dim(date +%H:%M)
end

# left ─── right over the full width; the right part goes first when the window is too narrow.
function __bbkos_rule -a left right end
    set -l line (set_color $__bbkos_p_line)
    set -l room (math $COLUMNS - (string length --visible -- "$left$end"))
    set -l free (math $room - (string length --visible -- "$right"))
    if test $free -lt 1
        set right ''
        set free $room
    end
    test $free -ge 1; and set -l fill (string repeat -n $free ─)
    printf '%s%s%s%s%s%s%s\n' $left $line "$fill" $right $line $end (set_color normal)
end

function __bbkos_left -a final
    set -l line (set_color $__bbkos_p_line)
    set -l where (__bbkos_where)
    set -l info (__bbkos_info)
    set -l mark (set_color cyan --bold)
    test $__bbkos_code -ne 0; and set mark (set_color red --bold)
    set -l plain (set_color normal)
    set -l tint (set_color cyan) (set_color magenta) (set_color yellow)
    set -l shown
    for i in (seq (count $where))
        set -a shown $tint[$i]$where[$i]
    end
    switch $__bbkos_style
        case divider
            set -l left $line"──"
            test -n "$shown"; and set left $line"── "(string join " $line── " -- $shown)" "
            set -l right
            test -n "$info"; and set right " "(string join " $line── " -- $info)" "
            __bbkos_rule $left "$right" ──
            printf '%s❯ %s' $mark $plain
        case pills
            set -l bg blue magenta yellow
            set -l row
            for i in (seq (count $where))
                if test $i = 1
                    set row (set_color $bg[1])\ue0b6
                else
                    set row $row(set_color $bg[(math $i - 1)] --background=$bg[$i])\ue0b0
                end
                set row $row(set_color black --background=$bg[$i])" $where[$i] "
            end
            test -n "$where"; and set row $row$plain(set_color $bg[(count $where)])\ue0b4" "
            test -n "$row$info"; and printf '%s%s%s\n' "$row" (string join "$plain  " -- $info | string collect) $plain
            printf '%s❯ %s' $mark $plain
        case chat
            if test $final = 1
                set -l text (commandline | string collect)
                set -l pad (math $COLUMNS - (string length --visible -- "$text" | head -1) - 4)
                if test (count (commandline)) -le 1 -a $pad -gt 0
                    printf '%s%s❯ %s' (string repeat -n $pad ' ') $mark $plain
                else
                    printf '%s❯ %s' $mark $plain
                end
            else
                set -l row (string join "$plain  " -- $shown $info | string collect)
                test -n "$row"; and printf '%s%s\n' $row $plain
                printf '%s❯ %s' $mark $plain
            end
        case tag
            set -l bg cyan
            test $__bbkos_code -ne 0; and set bg red
            set -l label "❯"
            test -n "$where"; and set label (string join " " -- $where)
            printf '%s %s %s%s%s ' (set_color black --bold --background=$bg) $label $plain (set_color $bg)\ue0b0 $plain
        case '*'
            set -l left $line"╭─"
            test -n "$shown"; and set left $line"╭─ "(string join " " -- $shown)" "
            set -l right
            test -n "$info"; and set right " "(string join " $line· " -- $info)" "
            __bbkos_rule $left "$right" ─╮
            printf '%s│ %s❯ %s' $line $mark $plain
    end
end

function __bbkos_define
    function fish_prompt
        set -l code $status
        set -l final 0
        contains -- --final-rendering $argv; and set final 1
        if test $final = 0
            __bbkos_load
            if test $__bbkos_style != classic
                set -g __bbkos_branch (git symbolic-ref --short -q HEAD 2>/dev/null; or git rev-parse --short HEAD 2>/dev/null)
            end
        end
        if test $__bbkos_style = classic
            __bbkos_return $code
            __bbkos_classic_left $argv
            return
        end
        test $__bbkos_p_spacing = 1 -a $__bbkos_ran = 1; and echo
        __bbkos_left $final
        if test $final = 1                     # shown once: an empty Enter does not repeat them
            set -g __bbkos_code 0
            set -g __bbkos_ms 0
        end
    end

    function fish_right_prompt
        set -l code $status
        switch "$__bbkos_style"
            case classic
                __bbkos_return $code
                __bbkos_classic_right $argv
            case card
                printf '%s%s│%s' (set_color normal) (set_color $__bbkos_p_line) (set_color normal)
            case tag
                printf '%s%s%s' (set_color normal) (string join "  " -- (__bbkos_info) | string collect) (set_color normal)
        end
    end
end
__bbkos_define
functions -e fish_mode_prompt
