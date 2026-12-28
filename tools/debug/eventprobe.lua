-- Every voiced line of an EVENT cutscene (docs/re/voices.md). Stack it on warp.lua; tools/voicetour.py runs it:
--   emu.py CUE --out D --debugger --script tools/debug/warp.lua --script tools/debug/eventprobe.lua --var "SCENE='event5'"
--     --var "CLIPSHOTS={['1A44010']={40}}" --var "LAST='1A44070'"
-- Log: "VOICE <id> frame", "SOUND <id> frame", "QUIET <id> frame". Shots: v_<id>_<frames since the clip began to sound>.png.
-- LAST: stop 90 frames after this clip. POISON: fill the RAM from the end of EVENT.BIN (GROWN bytes longer than the
-- original) to the stack, and log at the stop which parts nothing wrote to ("FREE from to").
local mem = PCSX.getMemPtr
local function byte(a) return mem()[a % 0x200000] end
local function str(a)
  local t = {}
  for i = 0, 7 do
    local c = byte(a + i)
    if c == 0 then break end
    t[#t + 1] = string.char(c)
  end
  return table.concat(t)
end
-- BLOCKEND: end of the subtitle block at 801EF000; "CHANGED <id>" = something wrote to it since the first clip.
local FIRST = 0x8009A24C + (GROWN or 0)
local clip, since, state, over, poisoned, first
local function block()
  local t = {}
  for a = 0x801EF000, BLOCKEND - 1 do t[#t + 1] = string.char(byte(a)) end
  return table.concat(t)
end

L.on_exec(0x8002BEF0, function()
  local a = PCSX.getRegisters().GPR.n.a0 % 2 ^ 32
  if a == 0 or byte(a) == 0x5C then return end
  clip, since = str(a), nil
  L.log(("VOICE %s frame %d"):format(clip, L.frame))
end)
L.on_exec(0x80029748, function() -- the story script's dispatch, before the overlay loads
  if not POISON or poisoned then return end
  local sp = PCSX.getRegisters().GPR.n.sp % 0x200000
  local p = mem()
  for a = FIRST % 0x200000, sp - 0x100 do p[a] = 0xA5 end
  poisoned = true
  L.log(("POISON %06x %06x"):format(FIRST % 0x200000, sp - 0x100))
end)
L.on_frame(function(n)
  local s = byte(0x80049654)
  if clip and s ~= state then
    if s == 5 then
      since = n
      L.log(("SOUND %s frame %d"):format(clip, n))
      if BLOCKEND then first = first or block() end
    elseif state == 5 then
      L.log(("QUIET %s frame %d"):format(clip, n))
      if first and block() ~= first then L.log("CHANGED " .. clip) end
      if clip == LAST then over = n + 90 end
    end
  end
  state = s
  if since then
    for _, k in ipairs(CLIPSHOTS and CLIPSHOTS[clip] or {}) do
      if n - since == k then L.shot(("v_%s_%d"):format(clip, k)) end
    end
  end
  if over and n >= over then
    over = nil
    if poisoned then -- what nothing ever wrote to, in runs of 4 KB or more
      local p, from = mem(), nil
      for a = FIRST % 0x200000, 0x1FF000 do
        if p[a] == 0xA5 then
          from = from or a
        elseif from then
          if a - from >= 0x1000 then L.log(("FREE %06x %06x"):format(from, a)) end
          from = nil
        end
      end
    end
    L.log("END frame " .. n)
    L.stop()
  end
end)
