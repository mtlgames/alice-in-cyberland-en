-- Does a battle ever draw the kanji of MOJI00.TIM? Logs entries into BATTLE.EXE's 32x32 kanji routine (0x80121880).
-- Use after warp.lua with SCENE='battle1'..'battle5' and --mash. MOJI_ENTRY proves the battle ran and hooks work: its own
-- entry point (0x801258F4) must be hit. Both only count while the word there is BATTLE.EXE's.
local hits = {}
local function watch(name, addr)
  local mem = PCSX.getMemPtr()
  L.on_exec(addr, function()
    local a = addr % 0x200000
    local word = mem[a] + mem[a + 1] * 256 + mem[a + 2] * 65536 + mem[a + 3] * 16777216
    hits[name] = (hits[name] or 0) + 1
    if hits[name] <= 3 then L.log(("%s %d word %08X frame %d"):format(name, hits[name], word, L.frame)) end
  end)
end
watch("MOJI_DRAW", 0x80121880)
watch("MOJI_ENTRY", 0x801258F4)
