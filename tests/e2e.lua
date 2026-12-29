-- End-to-end test, run by tests/run-e2e.ps1 inside mGBA. Plays every game through the console buttons only.
local cfg = dofile(TEST_CONFIG or "build/e2e_config.lua")
local out = cfg.out; local log = assert(io.open(out .. "/e2e.log", "w"))
local function say(s) log:write(s .. "\n"); log:flush() end
local KEY = {A=1,B=2,SELECT=4,START=8,RIGHT=16,LEFT=32,UP=64,DOWN=128,R=256,L=512}
local TRACK = { {KEY.UP,{25,24,26,27,29}}, {KEY.DOWN,{28,30,31,17,16}}, {KEY.A,{57,71,70,68,69}}, {KEY.B,{66,67,64,65,7}} }
local function lit(i) return emu:read8(cfg.cpu + 306 + i) ~= 0 end
local function ram(i) return emu:read8(cfg.cpu + 88 + i) end
local function score() local n = 0; for i = 5, 7 do local d = ram(i); n = n*10 + (d < 10 and d or 0) end; return n end
local minq, late, wav, last = 99, 0, nil, 0
local function frame()
  coroutine.yield()
  local q = emu:read32(cfg.written) - emu:read32(cfg.played)
  if q < minq then minq = q end; if q < 1 then late = late + 1 end
  if wav then local w = emu:read32(cfg.written)
    while last < w do wav:write(emu:readRange(cfg.ring + (last % 16)*512, 512)); last = last + 1 end end
end
local function wait(n) for _ = 1, n do frame() end end
local function press(k, n) emu:setKeys(k); wait(n or 6); emu:setKeys(0); wait(8) end
local function shot(n) emu:screenshot(out .. "/" .. n .. ".png") end
local fails, rec1 = 0, -1
local function check(ok, what) if not ok then fails = fails + 1 end; say((ok and "PASS " or "FAIL ") .. what) end
local arrive = {}
local function pilot(f)
  local best, bs, ba = 0, -1, 0
  for t = 1, 4 do local p = TRACK[t][2]
    for s = 1, 5 do local pin = p[s]; if lit(pin) then arrive[pin] = arrive[pin] or f else arrive[pin] = nil end end
    for s = 5, 1, -1 do if lit(p[s]) then
      if s > bs or (s == bs and arrive[p[s]] < ba) then best, bs, ba = TRACK[t][1], s, arrive[p[s]] end; break end end
  end
  return best
end
local function test()
  emu:reset(); wait(40); press(KEY.A); wait(20); press(KEY.A); wait(20);      -- skip the start-up picture
      -- first start: the language screen, Russian is selected
  shot("00_menu")
  for g = 1, cfg.egg do                  -- games on the IM-02 firmware; the others have their own scripts
    local n = string.format("%d", g)
    if g > 1 then press(KEY.RIGHT); wait(20) end
    if g >= cfg.from and g <= cfg.to then
    shot(n .. "_select"); minq = 99; late = 0
    press(KEY.A); wait(60); shot(n .. "_clock"); wait(150); shot(n .. "_demo"); minq = 99; late = 0
    press(g % 2 == 1 and KEY.START or KEY.SELECT); check(score() == 0, n .. ": new game starts at 0")
    local target, f, stable = (g == 1 and 120 or 30), 0, 0; local caught = false
    while stable < 4 and f < 60*400 do          -- the firmware updates digits one by one: wait for a steady value
      emu:setKeys(pilot(f)); frame(); f = f + 1; stable = score() >= target and stable + 1 or 0
      if score() == 8 and not caught then caught = true; shot(n .. "_play") end
    end
    emu:setKeys(0); shot(n .. "_score")
    check(score() >= target, string.format("%s: autopilot scored %d in %.0f s, penalties %d", n, score(), f/59.73, ram(0x2b)))
    check(late == 0, string.format("%s: audio never starved (min queue %d blocks)", n, minq))
    if g == 1 then
      wait(60*40); shot("1_over"); check(ram(0x2b) >= 3, "1: three penalties end the game")
      rec1 = ram(0x20)*100 + ram(0x21)*10 + ram(0x22); press(KEY.L); wait(10); shot("1_pause"); press(KEY.UP); press(KEY.UP); press(KEY.A); wait(10); shot("1_help"); press(KEY.B)
      press(KEY.L); press(KEY.DOWN); press(KEY.A); wait(60); shot("1_alarm"); check(lit(36), "1: alarm mode shows the bell"); press(KEY.R); wait(60)
    end
    press(KEY.L); wait(5); press(KEY.UP); press(KEY.A); wait(20)
    end
  end
  if cfg.from > 1 then say(fails == 0 and "ALL PASSED" or ("FAILED " .. fails)); log:close(); return end
  shot("99_back"); for _ = cfg.egg, cfg.games do press(KEY.RIGHT); wait(20) end wait(10); press(KEY.A); wait(60); shot("99_resume")
  local function record() return ram(0x20)*100 + ram(0x21)*10 + ram(0x22) end
  check(record() == rec1, "switching games keeps the record: " .. record())
  press(KEY.A); wait(60); emu:reset(); wait(60); press(KEY.B); wait(20); press(KEY.A); wait(60)
  check(record() == rec1 and rec1 >= 120, "power cycle keeps the record: " .. record())
  press(KEY.DOWN); press(KEY.DOWN); press(KEY.A); wait(30); press(KEY.UP); press(KEY.A); press(KEY.A); press(KEY.R); wait(60); shot("99_clock_set")
  check(ram(0x24)*10 + ram(0x25) == 1 and ram(0x26)*10 + ram(0x27) == 2, "ACL + buttons set the clock to 1:02")
  -- hands-off game: processor state + every PCM block, replayed on the reference core by audio_check.py
  press(KEY.START); wait(30)
  while emu:read32(cfg.cpu + 64) % 512 ~= 0 do frame() end
  local st = io.open(out .. "/state.bin", "wb"); st:write(emu:readRange(cfg.cpu, 378)); st:close()
  last = emu:read32(cfg.written); wav = io.open(out .. "/audio.pcm", "wb"); wait(60*30); wav:close(); wav = nil
  say(fails == 0 and "ALL PASSED" or ("FAILED " .. fails)); log:close()
end
local co = coroutine.create(test); local done = false
callbacks:add("frame", function()
  if done then return end
  local ok, e = coroutine.resume(co)
  if not ok then say("FAIL lua error: " .. tostring(e)); say("FAILED"); done = true elseif coroutine.status(co) == "dead" then done = true end
end)
