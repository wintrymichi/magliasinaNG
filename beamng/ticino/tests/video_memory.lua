-- Outside the game: the preset follows the graphics card's own memory (stream.lua choosePreset) and the kept textures
-- are let go once when it is nearly full (watchMemory).   python3 tests/luajit.py tests/video_memory.lua
EXT = (arg and arg[0] or ''):gsub('[^/]*$', '') .. '../mod/lua/ge/extensions'
package.path = (EXT:match('^%.%.') and 'mod/lua/ge/extensions' or EXT) .. '/?.lua;' .. package.path
local lines = {}
function log(l, _, s) lines[#lines + 1] = l .. ' ' .. s end
local GB = 2 ^ 30
local cards, active
Engine = { Platform = { getGPUInfo = function() return { name = active } end,
                        getGPUAdaptersInfo = function() return cards end } }
local S = require('ticino/stream')
local function card(name, own, used)
  return { name = name, dedicatedVideoMemoryBytes = own * GB, localUsageBytes = (used or 0) * GB }
end

cards, active = { card('i', 0.1), card('a', 8) }, 'a'
assert(S.choosePreset({}) == 'light', 'an 8 GB card')
assert(S.choosePreset({ preset = 'auto' }) == 'light')
assert(S.choosePreset({ preset = 'standard' }) == 'standard', "the player's choice stands")
assert(S.choosePreset({ preset = 'aerial' }) == 'aerial')
assert(S.choosePreset({ preset = 'nonsense' }) == 'light')
cards = { card('a', 4) }
assert(S.choosePreset({}) == 'compact', 'a 4 GB card')
assert(S.choosePreset({ preset = 'light' }) == 'light')
cards = { card('a', 6) }
assert(S.choosePreset({}) == 'compact', 'a 6 GB card')
cards = { card('a', 12) }
assert(S.choosePreset({}) == 'standard', 'a 12 GB card')
cards, active = { card('i', 0.1), card('b', 12) }, 'not in the list'
assert(S.choosePreset({}) == 'standard', 'the name not found: the largest card')
cards = {}
assert(S.choosePreset({}) == 'standard', 'memory not known')
Engine = nil
assert(S.choosePreset({}) == 'standard', 'no such function in the game')

-- the groups a preset caps are the default's too: a table in a preset replaces the whole table
local objects = require('ticino/objects')
for g, r in pairs(objects.GROUP_R) do
  assert((S.PRESETS.light.objects.GROUP_R[g] or 99) <= r, g .. ' is drawn farther with light')
end
for g, r in pairs(S.PRESETS.light.objects.GROUP_R) do
  assert((S.PRESETS.compact.objects.GROUP_R[g] or 99) <= r, g .. ' is drawn farther with compact')
end
print('video memory ok')
