-- Records the README video: python tools/make_video.py runs it through tests/run-e2e.ps1. Every frame goes to a PNG, every PCM block to audio.pcm.
local cfg = dofile(TEST_CONFIG); local out = cfg.out; local log = assert(io.open(out .. "/e2e.log", "w"))
local LANG = tonumber(os.getenv("DEMO_LANG") or "0")
local A, B, SELECT, START, RIGHT, LEFT, UP, DOWN, L = 1, 2, 4, 8, 16, 32, 64, 128, 512
local TRACK = { {UP,{25,24,26,27,29}}, {DOWN,{28,30,31,17,16}}, {A,{57,71,70,68,69}}, {B,{66,67,64,65,7}} }
local n, pcm, last, rec = 0, assert(io.open(out .. "/audio.pcm", "wb")), 0, false
local function mark(s) log:write(string.format("%d %s\n", n, s)); log:flush() end
local function frame()
  coroutine.yield()
  if not rec then return end
  emu:screenshot(string.format("%s/f%05d.png", out, n)); n = n + 1
  local p = emu:read32(cfg.played)
  while last < p do pcm:write(emu:readRange(cfg.ring + (last % 16)*512, 512)); last = last + 1 end      -- blocks already played, still in the ring
end
local function wait(k) for _ = 1, k do frame() end end
local function press(k, w) emu:setKeys(k); wait(6); emu:setKeys(0); wait(w or 20) end
local function lit(i) return emu:read8(cfg.cpu + 306 + i) ~= 0 end
local function ram(i) return emu:read8(cfg.cpu + 88 + i) end
local function score() local v = 0; for i = 5, 7 do local d = ram(i); v = v*10 + (d < 10 and d or 0) end; return v end
local arrive = {}
local function pilot(f)                       -- goes to the track whose egg is the closest to the edge
  local best, bs, ba = 0, -1, 0
  for t = 1, 4 do local p = TRACK[t][2]
    for s = 1, 5 do if lit(p[s]) then arrive[p[s]] = arrive[p[s]] or f else arrive[p[s]] = nil end end
    for s = 5, 1, -1 do if lit(p[s]) then
      if s > bs or (s == bs and arrive[p[s]] < ba) then best, bs, ba = TRACK[t][1], s, arrive[p[s]] end; break end end
  end
  return best
end
local function play(frames) for f = 1, frames do emu:setKeys(pilot(f)); frame() end; emu:setKeys(0); wait(10) end
local current = 0
local function open(id)                       -- from the game list to the running game
  local to; for i, v in ipairs(cfg.ids) do if v == id then to = i - 1 end end
  while current ~= to do press(RIGHT, math.abs(to - current) < 3 and 30 or 9); current = (current + 1) % cfg.games end
  wait(30); press(A, 50); mark(id)
end
local function back() press(L, 45); press(UP, 25); press(A, 30) end
local function film()
  emu:reset(); last = emu:read32(cfg.played); rec = true
  mark("splash"); wait(275); mark("language")
  for _ = 1, LANG do press(DOWN, 14) end; wait(25); press(A, 60); mark("list")
  open("nupogodi"); press(START, 20); play(60*17)
  press(L, 60); mark("menu"); for _ = 1, 6 do press(DOWN, 14) end; press(UP, 10); wait(20); press(DOWN, 10); press(DOWN, 14); press(A, 30)
  open("ehockey"); press(START, 20); play(60*9); back()
  open("krybolov"); press(START, 20); play(60*8); back()
  open("auslalom"); press(START, 20); press(A, 420); for i = 1, 5 do press(i % 2 == 1 and LEFT or RIGHT, 70) end; back()
  open("taynyoke"); press(START, 20); for _, k in ipairs({RIGHT, RIGHT, RIGHT, RIGHT, LEFT, RIGHT, RIGHT, RIGHT, RIGHT, LEFT, LEFT, LEFT}) do press(k, 34) end; back()
  mark("about"); press(START, 150); mark("end"); pcm:close(); log:write("ALL PASSED\n"); log:close()
end
local co = coroutine.create(film); local done = false
callbacks:add("frame", function()
  if done then return end
  local ok, e = coroutine.resume(co)
  if not ok then log:write("lua error: " .. tostring(e) .. "\nFAILED\n"); log:close(); done = true elseif coroutine.status(co) == "dead" then done = true end
end)
