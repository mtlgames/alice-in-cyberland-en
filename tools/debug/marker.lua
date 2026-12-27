-- Optional probes for the phase 5 width tour. Use after warp.lua, only on the marker disc.
local function overlay()
  return PCSX.getMemPtr()[0x2645c]
end
if CHOICE_KEY then
  L.on_exec(0x800998F8, function()
    if overlay() ~= 2 then return end
    PCSX.getRegisters().GPR.n.a0 = CHOICE_KEY
    L.log(("CHOICE %08X at %d"):format(CHOICE_KEY, L.frame))
  end)
end
-- Memory card file titles have no in-game viewer. Preview the actual strings using
-- the card message renderer in TITLE, toggling after the first shot.
if PREVIEW_SAVE then
  L.on_exec(0x80046358, function()
    if overlay() ~= 6 or L.frame < 1700 then return end
    local r = PCSX.getRegisters().GPR.n
    local slot = L.frame < 1950 and 60 or 61
    r.a1 = slot == 60 and 0x8008B26C or 0x8008B28C
    if L.frame % 30 == 0 then L.log("SAVE TITLE " .. slot .. " at " .. L.frame) end
  end)
end
