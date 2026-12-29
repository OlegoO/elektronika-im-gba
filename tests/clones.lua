-- End-to-end test of the games with their own firmware (IM-03, IM-04, IM-09, IM-13, IM-23), run by tests/run-e2e.ps1 -Script clones.lua -Name clones.
local cfg = dofile(TEST_CONFIG); local out = cfg.out; local log = assert(io.open(out .. "/e2e.log", "w"))
local function say(s) log:write(s .. "\n"); log:flush() end
local minq = 99
local function wait(n) for _ = 1, n do coroutine.yield()
  local q = emu:read32(cfg.written) - emu:read32(cfg.played); if q < minq then minq = q end end end
local function press(k, n) emu:setKeys(k); wait(n or 6); emu:setKeys(0); wait(8) end
local function shot(n) emu:screenshot(out .. "/" .. n .. ".png") end
local function lit() local s = {}; for i = 0, 71 do s[i+1] = emu:read8(cfg.cpu + 306 + i) ~= 0 and "1" or "0" end; return table.concat(s) end
local START, LEFT, RIGHT, UP, A, L = 8, 32, 16, 64, 1, 512
local FOUR = {UP, 128, A, 2}      -- IM-13: four corners, like IM-02
local SCORE = {kosmicmt=23, taynyoke=23, vespovar=7, auslalom=67, rkosmosa=7}      -- RAM cell with the last score digit
local fails = 0
local function check(ok, what) if not ok then fails = fails + 1 end; say((ok and "PASS " or "FAIL ") .. what) end
local function test()
  emu:reset(); wait(40); press(A); wait(20); press(A); wait(20);      -- skip the start-up picture
      -- first start: the language screen, Russian is selected
  for _ = 1, cfg.egg do press(RIGHT); wait(20) end
  for g = cfg.egg + 1, cfg.games do
    local id = cfg.ids[g]; local cell = assert(SCORE[id], 'no score cell for ' .. tostring(id))
    shot(id .. "_select"); press(A); wait(200); shot(id .. "_demo"); minq = 99
    local base, best, tries, seed = lit(), 0, 0, 1
    press(START); wait(20); check(lit() ~= base, id .. ": Game A starts")
    local function go() if id == "auslalom" then press(A); wait(500) end end      -- IM-23: the car leaves about 8 s after the ZAPUSK button
    go()
    -- each button must change the picture sooner than an idle game does: compare with the same state left alone
    local moved = {}
    local seen = id ~= "auslalom" and lit or function() local s = lit(); return s:sub(9, 9) .. s:sub(21, 21) .. s:sub(23, 23) end   -- IM-23: only the three cars, it starts in the right lane
    for _, k in ipairs(id == "rkosmosa" and FOUR or id == "auslalom" and {LEFT, LEFT, RIGHT} or {RIGHT, RIGHT, LEFT}) do      -- two steps in: near the boat IM-03 may refuse to go back
      local st = emu:saveStateBuffer(); wait(14); local idle = seen(); emu:loadStateBuffer(st); press(k); local now = seen(); moved[k] = moved[k] or now ~= idle; say(string.format('  %s key %d changed %s', id, k, tostring(now ~= idle)))
    end
    if id == "rkosmosa" then local n = 0; for _, k in ipairs(FOUR) do if moved[k] then n = n + 1 end end      -- one corner is already selected when the game starts
      check(n >= 3, id .. ": corner buttons work, " .. n .. " of 4 moved the beam")
    else check(moved[RIGHT] and moved[LEFT], id .. ": right and left buttons work") end
    while best < 3 and tries < 12 do
      tries = tries + 1; if tries > 1 then press(START); wait(20); go() end
      for i = 1, 90 do
        seed = (seed * 1103515245 + 12345) % 2147483648
        if id == "rkosmosa" then      -- four corners: a random player rarely scores, so look one second ahead with each button and keep the one that scores
          local st, old, good = emu:saveStateBuffer(), emu:read8(cfg.cpu + 88 + cell)
          for _, k in ipairs(FOUR) do emu:loadStateBuffer(st); press(k, 5); wait(50); if emu:read8(cfg.cpu + 88 + cell) == old + 1 then good = k; break end end
          if not good then emu:loadStateBuffer(st) end
        end
        press(id == "rkosmosa" and FOUR[1 + seed // 65536 % 4] or (i < 6 or seed // 65536 % 5 > 1) and RIGHT or LEFT, 5); wait(seed // 65536 % 7)
        local d = emu:read8(cfg.cpu + 88 + cell); if d < 10 and d > best then best = d; shot(id .. "_score") end
        if best >= 3 then break end
      end
    end
    check(best >= 3, string.format("%s: scored %d, games played %d", id, best, tries))
    check(minq >= 1, string.format("%s: audio never starved (min queue %d blocks)", id, minq))
    press(L); wait(5); press(UP); press(A); wait(20); press(RIGHT); wait(20)
  end
  say(fails == 0 and "ALL PASSED" or ("FAILED " .. fails)); log:close()
end
local co = coroutine.create(test); local done = false
callbacks:add("frame", function()
  if done then return end
  local ok, e = coroutine.resume(co)
  if not ok then say("FAIL lua error: " .. tostring(e)); say("FAILED"); done = true elseif coroutine.status(co) == "dead" then done = true end
end)
