-- Screens behind menus, and the system strings. Stack it on warp.lua (tools/tour.py does).
-- THEN: route ("6 up;60 -;6 circle") played after the warp's own, from frame 900.
-- STRS: {[address] = true}, first bytes of overlay STRS_IN's strings: logs "TEXT <address>" when the game reads one.
-- CYCLE: addresses; from frame CYCLE_AT the message box shows each for HOLD frames, shot as m_<address>.png. While the
-- game retries the card it draws the box only every 95 frames.
local HOLD = 120
local mem = PCSX.getMemPtr
local function overlay() return mem()[0x2645C] end

L.on_frame(function()
  if L.frame ~= 900 then return end
  for frames, keys in (THEN or ""):gmatch("(%d+) ([^;]+)") do L.press(keys, tonumber(frames)) end
end)

if SCENE:match("^event") then -- they last 1,500 to 20,000 frames
  L.on_frame(function() if WARP_DONE then L.stop() end end)
end

local seen = {}
if STRS then
  local lo, hi = 2 ^ 32, 0
  for a in pairs(STRS) do lo, hi = math.min(lo, a), math.max(hi, a) end
  L.on_read(lo, hi, function(a)
    a = a % 0x20000000 + 0x80000000
    if STRS[a] and not seen[a] and overlay() == STRS_IN then
      seen[a] = true
      L.log(("TEXT %08X frame %d"):format(a, L.frame))
    end
  end)
end

-- WATCH = {address, overlay}: logs "TEXT <value>" each time that word changes. WATCH_A0 = {code address, overlay}: logs
-- "TEXT <a0>" the first time the routine is called with it.
if WATCH then
  local last
  L.on_frame(function()
    if overlay() ~= WATCH[2] then return end
    local a = WATCH[1] % 0x200000
    local v = mem()[a] + mem()[a + 1] * 256
    if v ~= last then L.log(("TEXT %08X frame %d"):format(v, L.frame)) end
    last = v
  end)
end
if WATCH_A0 then
  L.on_exec(WATCH_A0[1], function()
    local a = PCSX.getRegisters().GPR.n.a0 % 2 ^ 32
    if overlay() == WATCH_A0[2] and not seen[a] then
      seen[a] = true
      L.log(("TEXT %08X frame %d"):format(a, L.frame))
    end
  end)
end

if CYCLE then
  L.on_exec(0x80046358, function() -- draw a full-width string: a1 = text
    local at = L.frame - CYCLE_AT
    local a = at >= 0 and CYCLE[math.floor(at / HOLD) + 1]
    if overlay() == STRS_IN and a then PCSX.getRegisters().GPR.n.a1 = a end
  end)
  L.on_frame(function()
    local at = L.frame - CYCLE_AT
    local a = at >= 0 and CYCLE[math.floor(at / HOLD) + 1]
    if a and at % HOLD == HOLD - 5 then L.shot(("m_%08X"):format(a)) end
    if at > HOLD * #CYCLE then L.stop() end
  end)
end
