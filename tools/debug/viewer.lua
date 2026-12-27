-- String viewer: show a scene pack's .SCB strings in the game's own box, in table order. Stack it on the warp:
--   emu.py ROM --out work/qa/view --debugger --script tools/debug/warp.lua --script tools/debug/viewer.lua
--     --var "SCENE='P1S020A'" --var START=0 --mash 60 --mash-key circle --frames 6000 --shot-every 60
-- Each new text key the scene asks ADV for (0x80098A24, a0 = key) is swapped for the next string from START, so a
-- scene that asks for K boxes shows K strings a run; pass START=K, 2K... until the log says "VIEW_DONE".
local mem = PCSX.getMemPtr
local function byte(a) return mem()[a % 0x200000] end
local function u16(a) return byte(a) + byte(a + 1) * 256 end
local function u32(a) return u16(a) + u16(a + 2) * 65536 end

local nextIndex, map, done = START or 0, {}, false
L.on_exec(0x80098A24, function()
  local r = PCSX.getRegisters().GPR.n
  local key = r.a0 % 2 ^ 32
  local scb = u32(0x800CCDA0)
  local count = u16(scb + 2)
  local known = false
  for i = 0, count - 1 do
    if u32(scb + 4 + 16 * i) == key then known = true break end
  end
  if not known then return end
  if not map[key] then
    if nextIndex >= count then
      if not done then L.log("VIEW_DONE " .. count); done = true end
      return
    end
    map[key] = u32(scb + 4 + 16 * nextIndex)
    L.log(("TEXT %08X %d/%d frame %d"):format(map[key], nextIndex, count, L.frame))
    nextIndex = nextIndex + 1
  end
  r.a0 = map[key]
end)
