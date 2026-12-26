hl.monitor({output="",mode="preferred",position="auto",scale="auto"})
hl.config({
  general = { layout="dwindle", gaps_in=5, gaps_out=10, border_size=2, resize_on_border=true,
    col={ active_border="rgba(86ee76ff)", inactive_border="rgba(176138ff)" } },
  decoration={rounding=0, shadow={enabled=false}, blur={enabled=false}},
  animations={enabled=true},
  misc={disable_hyprland_logo=true, disable_splash_rendering=true, background_color="rgba(031c10ff)"},
  input={kb_layout="pl,us",kb_options="grp:alt_shift_toggle"},
  ecosystem={no_update_news=true,no_donation_nag=true}
})
hl.curve("arid", {type="bezier",points={{0.22,0.88},{0.28,1.0}}})
hl.animation({leaf="windows",enabled=true,speed=2.2,bezier="arid",style="slide"})
hl.animation({leaf="workspaces",enabled=true,speed=2.4,bezier="arid",style="slide"})
hl.workspace_rule({workspace="w[tv1]",gaps_out=0,gaps_in=0})
hl.window_rule({name="solo",match={float=false,workspace="w[tv1]"},border_size=0})
hl.window_rule({name="utilities",match={class="(?i)^(thunar|.*gparted.*|.*diskutility.*|.*disks.*|.*smartcontrol.*|nm-connection-editor)$"},float=true})
hl.on("hyprland.start", function ()
    hl.exec_cmd("/usr/local/bin/arid-desk")
end)
hl.bind("SUPER + E",hl.dsp.exec_cmd("python /opt/arid/files.py"))
hl.bind("SUPER + C",hl.dsp.window.close())
hl.bind("SUPER + Space",hl.dsp.window.float({action="toggle"}))
hl.bind("ALT + Tab",hl.dsp.window.cycle_next())
hl.bind("SUPER + mouse:272",hl.dsp.window.drag(),{mouse=true})
hl.bind("SUPER + mouse:273",hl.dsp.window.resize(),{mouse=true})
hl.bind("ALT + Space",hl.dsp.exec_cmd("/run/arid/disc/Kalwer/kalwer"))
hl.bind("SUPER + Return",hl.dsp.exec_cmd("python -I /opt/arid/terminal.py"))

-- Windows share the work area. Leave confirmation dialogs floating.
hl.window_rule({name="tile-desktop",match={class="(?i)^(aridconsole|aridfiles|com[.]mitchellh[.]ghostty|foot|xterm)$"},suppress_event="maximize"})
hl.bind("SUPER + J",hl.dsp.layout("togglesplit"))
for _,direction in ipairs({"left","right","up","down"}) do
    hl.bind("SUPER + "..direction,hl.dsp.focus({direction=direction}))
end

-- Place a tiled tool on an adjacent display without dragging it.
for _,direction in ipairs({"left","right","up","down"}) do
    hl.bind("SUPER + SHIFT + "..direction,hl.dsp.window.move({direction=direction}))
end
