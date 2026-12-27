-- New game from power-on to the first map, a real save there (its SYSTEM menu), then stop: a card the game can load.
-- (A save made by warping to a save point has an empty slot table, and the load screen answers "Access failed".)
--   emu.py CUE --out DIR --debugger --script tools/debug/play.lua --var "SAVE='..'" --frames 60000 --shot-every 600
-- The card is DIR/memcard1.mcd. SAVE: the route on the map, "frames keys;..".
local MOVIE, TITLE, MAP = 3, 6, 8
local last, saving = nil, false
L.on_frame(function()
  local overlay = PCSX.getMemPtr()[0x2645C]
  if overlay ~= last then L.log(("OVERLAY %d frame %d"):format(overlay, L.frame)) end
  last = overlay
  if saving then
    if L.frame > saving then L.stop() end
    return
  end
  if overlay == MAP then
    saving = L.frame
    for frames, keys in SAVE:gmatch("(%d+) ([^;]+)") do
      L.press(keys, tonumber(frames))
      saving = saving + tonumber(frames)
    end
  elseif L.frame % 40 == 0 then
    local start = overlay == MOVIE or overlay == TITLE and L.frame % 80 == 0
    L.press(start and "start" or "circle", 6)
  end
end)
