-- QA tour of a scene pack: shoot every dialogue box once it has finished typing, then press circle. Stack it on the warp
-- (tools/tour.py runs it):
--   emu.py CUE --out D --debugger --script tools/debug/warp.lua --script tools/debug/tour.lua --var "SCENE='P1S020A'"
--     --var OPTION=1 --frames 20000
-- Shots: t_<key>.png, t_<key>_<n>.png just before the box scrolls, c_<key>.png for a choice.
-- Log: "TEXT <key>" for textcover.py, "LOAD <file>" for every file read from ALICE.PAC, END when the scene is over.
-- OPTION: the answer to give (1..4); a question that comes back gets the next one. OPTIONS: {[key] = answers it has}.
-- WANT_DIALOG / WANT_CHOICE: keys to show in place of the ones the scene asks for (the lines no route reaches).
local mem = PCSX.getMemPtr
local function byte(a) return mem()[a % 0x200000] end
local function u16(a) return byte(a) + byte(a + 1) * 256 end
local function u32(a) return u16(a) + u16(a + 2) * 65536 end
local function str(a, n)
  local t = {}
  for i = 0, n - 1 do
    local c = byte(a + i)
    if c == 0 then break end
    t[#t + 1] = string.char(c)
  end
  return table.concat(t)
end

local LOADED, PACK, SCB = 0x8002645C, 0x8009F7F1, 0x800CCDA0
local TYPING, DONE = 0x800CCDCE, 0x800CCDCF -- set and cleared by the text stream's command 0 (ADV 0x80098C84)
local IDLE = IDLE_LIMIT or 1500

-- the archive reader (GG.EXE 0x800299E8) has found and read directory entry [0x80061F80]
-- PICS: {[file] = true}, files worth shots of their own: p_<file>_<frames since it loaded>.png
local pics = {}
L.on_exec(0x80029E38, function()
  local file = str(0x8001040C + 20 * u32(0x80061F80), 12)
  L.log(("LOAD %s frame %d"):format(file, L.frame))
  file = file:upper()
  if PICS and PICS[file] then pics[#pics + 1] = {(file:gsub("%.", "-")), L.frame} end
end)
L.on_frame(function()
  for _, p in ipairs(pics) do
    local age = L.frame - p[2]
    if age == 30 or age % 60 == 0 and age > 0 and age <= 600 then L.shot(("p_%s_%d"):format(p[1], age)) end
  end
end)
if not SCENE:match("^P[1-6CD]S") then return end -- other screens: the file log is all we add

local function inScene()
  return byte(LOADED) == 2 and str(PACK, 5) == SCENE:sub(2, 2) .. SCENE:sub(4)
end
local function known(key)
  local scb = u32(SCB)
  for i = 0, u16(scb + 2) - 1 do if u32(scb + 4 + 16 * i) == key then return true end end
  return false
end

local viewing = WANT_DIALOG ~= nil
local key, choice, since, page, shotAt, typed = nil, false, 0, 0, nil, nil
local swapped, answered = {}, {}
local function ask(list, isChoice)
  if not inScene() then return end
  local r = PCSX.getRegisters().GPR.n
  local k = r.a0 % 2 ^ 32
  if not known(k) then return end
  if viewing then
    if not swapped[k] and #list > 0 then swapped[k] = table.remove(list, 1) end
    k = swapped[k] or k
    r.a0 = k
  end
  -- the scene asks again every frame while a line is up; P5S151A asks a choice with the key of the line before it
  if k == key and isChoice == choice then return end
  key, choice, since, page, shotAt, typed = k, isChoice, L.frame, 0, nil, nil
  L.log(("TEXT %08X frame %d"):format(k, L.frame))
end
L.on_exec(0x80098A24, function() ask(WANT_DIALOG, false) end)
L.on_exec(0x800998F8, function() ask(WANT_CHOICE, true) end)
L.on_exec(0x80098C9C, function() -- command 1: the box is about to scroll
  if key and inScene() then
    page = page + 1
    L.shot(("t_%08X_%d"):format(key, page))
  end
end)

local function finish(why)
  L.log(("END %s frame %d"):format(why, L.frame))
  L.stop()
end
L.on_frame(function()
  if WARP_DONE then return finish("scene") end -- set by warp.lua
  if not key then
    if L.frame > 1200 and L.frame % 90 == 0 then L.press("circle", 6) end
    if L.frame > 6000 then finish("no text") end
    return
  end
  if L.frame - since > IDLE then return finish("idle") end
  if shotAt then -- shot taken: move on, and press again if nothing came of it
    if viewing and #WANT_DIALOG + #WANT_CHOICE == 0 and L.frame > shotAt + 5 then return finish("viewed") end
    if L.route_done() and (L.frame - shotAt) % 80 == 10 then L.press("circle", 6) end
  elseif choice then
    if L.frame - since < 60 then return end
    L.shot(("c_%08X"):format(key))
    local n = (OPTION or 1) + (answered[key] or 0)
    if OPTIONS and OPTIONS[key] then n = (n - 1) % OPTIONS[key] + 1 end
    answered[key] = (answered[key] or 0) + 1
    L.log(("ANSWER %08X %d"):format(key, n))
    L.press("-", 10)
    for _ = 2, n do L.press("down", 6); L.press("-", 14) end
    shotAt = L.frame + 20 * n
  elseif L.frame - since > 3 and byte(TYPING) == 0 and byte(DONE) == 1 then
    typed = typed or L.frame
    if L.frame < typed + 15 then return end -- both flags are up while a quote after the last full stop is still to come
    L.shot(("t_%08X"):format(key))
    shotAt = L.frame
  end
end)
