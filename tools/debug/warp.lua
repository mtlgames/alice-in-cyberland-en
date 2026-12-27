-- Debug warp: cold boot, then run one story-script op of our choice instead of the first boot movie.
--   emu.py "rom/Alice in Cyberland (Japan).cue" --out work/qa/warp --debugger --script tools/debug/warp.lua
--     --var "SCENE='P1S020A'" --frames 1500 --sheet
-- At the interpreter's dispatch (jalr, 0x80029748) v0 is the op handler and a0 the op byte; swapping the movie handler
-- for ours and writing our arguments after the op byte makes the game call the overlay exactly as SF_01A.GG does
-- (docs/re/engine.md). SCENE: a scene pack (P1S020A, PDS0020...) or a name in SPECIAL. SCENE_OK means the wanted
-- overlay (and, for a pack, that pack's name) is loaded. No SCENE (scene_states.py --sav-cases): flag only.
local mem = PCSX.getMemPtr
local function byte(a) return mem()[a % 0x200000] end
local function u32(a) return byte(a) + byte(a + 1) * 256 + byte(a + 2) * 65536 + byte(a + 3) * 16777216 end
local function str(a, n)
  local t = {}
  for i = 0, n - 1 do t[#t + 1] = string.char(byte(a + i)) end
  return table.concat(t)
end

local OPTABLE, MOVIE_OP, LOADED = 0x800494CC, 3, 0x8002645C
local function u16s(...)
  local s = ""
  for _, v in ipairs({...}) do s = s .. string.char(v % 256, math.floor(v / 256)) end
  return s
end

-- Packs whose script key has 0x20 (not 0x10) in the top byte, as SF_01A.GG calls them.
local TWO = {}
for w in ([[P1S200A P1S270A P1S271A P2S130A P2S190A P2S200A P2S240A P2S250A P2S250B P4S110A P4S170A P5S1300 P5S1301
P5S153A P6S1001 P6S130A PCS1000 PCS1001 PCS1030 PCS1031 PCS1040 PCS1041 PCS106A PCS109A PCS1110 PCS1111 PCS115A
PCS203A PCS207A PCS211A PCS215A PCS4040 PCS4041 PCS4070 PCS4071 PCS4120 PCS4121 PCS415A]]):gmatch("%S+") do TWO[w] = true end

-- name -> {op, overlay index, args}. Argument values are the ones SF_01A.GG passes.
local SPECIAL = {
  title = {6, 6, u16s(1)},
  ending = {7, 7, ""},
  karaoke = {9, 9, ""}, -- stops at the song menu (KARAPRI); KARAOKE.BIN loads once a song is picked
  doka = {0xB, 0xB, ""},
  battle1 = {0xC, 0xC, u16s(2, 0, 0, 0, 0, 1)},
  battle2 = {0xC, 0xC, u16s(4, 3, 1, 1, 0, 0)},
  battle3 = {0xC, 0xC, u16s(7, 11, 3, 3, 4, 0)},
  battle4 = {0xC, 0xC, u16s(1, 12, 3, 3, 4, 1)},
  battle5 = {0xC, 0xC, u16s(1, 13, 3, 3, 4, 0)},
}
for i, args in ipairs({{2, 8, 3, 3, 1, 0}, {4, 10, 3, 3, 3, 2}, {6, 2, 1, 1, 0, 0}, {7, 1, 0, 0, 0, 0}, {7, 4, 2, 2, 2, 0},
                      {7, 5, 3, 3, 3, 0}, {7, 6, 3, 3, 4, 0}, {7, 7, 2, 2, 2, 0}, {7, 9, 3, 3, 1, 0}}) do
  SPECIAL["battle" .. i + 5] = {0xC, 0xC, u16s(unpack(args))}
end
for _, n in ipairs({0, 2, 5, 7, 9, 11, 13, 15, 17, 18, 19, 23}) do SPECIAL["map" .. n] = {8, 8, u16s(0, n)} end
for n = 0, 59 do SPECIAL["event" .. n] = {4, 4, u16s(n)} end -- there is an I_CMDnn.BIN for 0-3, 5-37 and 51-59
for _, n in ipairs({1, 5, 6, 7, 8, 9, 10}) do SPECIAL[("eye%04d"):format(n)] = {5, 5, ("EYE%04d.TIM\0"):format(n)} end
for n = 1, 6 do SPECIAL["sbti0" .. n] = {0xD, 0xD, "SBTI0" .. n .. ".TIM\0"} end
SPECIAL.gameover = {0xD, 0xD, "GOV_0000.TIM\0"}
for w in ([[BANKA BANKB BANKC BANKD OPENING PROLOGUE S0A S0B S0P S1B S1C S1D S2A S2B S5A S5B S6A S6B S6C S6D
S6Z]]):gmatch("%S+") do SPECIAL["movie" .. w] = {3, 3, "\\" .. w .. ".STR;1\0"} end
-- Screens behind the title: the 4th value is a route ({frames, buttons}) played after the warp.
local function title(...)
  local route = {{600, "-"}, {6, "start"}, {200, "-"}}
  for _, key in ipairs({...}) do
    route[#route + 1] = {6, key}
    route[#route + 1] = {60, "-"}
  end
  return {6, 6, u16s(1), route}
end
SPECIAL.title_menu = title()
SPECIAL.load = title("down", "circle")
SPECIAL.config = title("down", "down", "circle")
SPECIAL.sound = title("down", "down", "circle", "down", "down", "down", "down", "circle")

local scene = SCENE ~= "" and SCENE or nil
local op, overlay, args, route
if scene then
  if SPECIAL[scene] then
    op, overlay, args, route = unpack(SPECIAL[scene])
  else
    local ch, id = scene:match("^P([1-6CD])S(%x%x%x%x)$")
    if not ch then error("warp.lua: unknown scene " .. scene) end
    op, overlay = 2, 2
    args = u16s((TWO[scene] and 0x20 or 0x10) + tonumber(ch, 16), tonumber(id, 16))
  end
end

local warped, saved = false, nil
-- Our op has returned: put the script back and run the boot movie's own op, so the game goes on as after power-on.
-- (Returning into the overwritten bytes stopped the emulator at PC 8002804C.)
L.on_exec(0x80029750, function()
  local r = PCSX.getRegisters().GPR.n
  if not saved or r.sp ~= saved.sp then return end -- a nested script's op
  for i = 1, #args do mem()[(saved.at + i) % 0x200000] = saved[i] end
  r.v0 = saved.at
  saved, WARP_DONE = nil, true
  L.log("WARP_DONE " .. scene .. " frame " .. L.frame)
end)
L.on_exec(0x80029748, function()
  local r = PCSX.getRegisters().GPR.n
  if warped or not scene or r.v0 % 2 ^ 32 ~= u32(OPTABLE + 4 * MOVIE_OP) then return end
  local at = (r.a0 % 2 ^ 32 + 1) % 0x200000
  saved = {at = r.a0 % 2 ^ 32, sp = r.sp}
  for i = 1, #args do
    saved[i] = byte(at + i - 1)
    mem()[at + i - 1] = args:byte(i)
  end
  r.v0 = u32(OPTABLE + 4 * op)
  warped = true
  for _, step in ipairs(route or {}) do L.press(step[2], step[1]) end
  L.log("WARP " .. scene .. " frame " .. L.frame)
end)

local last
L.on_frame(function()
  if not SCENE_FLAG then return end
  local ok = not scene or (warped and byte(LOADED) == overlay
    and (op ~= 2 or str(0x8009F7F1, 5) == scene:sub(2, 2) .. scene:sub(4)))
  if ok ~= last then
    L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (scene or "-") .. " frame " .. L.frame)
    last = ok
  end
end)
