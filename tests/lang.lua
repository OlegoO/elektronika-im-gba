-- Language test, run by tests/run-e2e.ps1 -Script lang.lua -Name lang: first start, every language, saving, changing, cancelling.
local cfg = dofile(TEST_CONFIG); local out = cfg.out; local log = assert(io.open(out .. "/e2e.log", "w"))
local function say(s) log:write(s .. "\n"); log:flush() end
local function wait(n) for _ = 1, n do coroutine.yield() end end
local function press(k, n) emu:setKeys(k); wait(n or 6); emu:setKeys(0); wait(12) end
local function shot(n) emu:screenshot(out .. "/" .. n .. ".png") end
local A, B, SELECT, START, RIGHT, LEFT, UP, DOWN, L = 1, 2, 4, 8, 16, 32, 64, 128, 512
local NAME = {"ru", "en", "es", "de", "fr", "zh"}
local fails = 0
local function check(ok, what) if not ok then fails = fails + 1 end; say((ok and "PASS " or "FAIL ") .. what) end
local function lang() return emu:read32(cfg.lang) end
local function saved() return emu:read8(0x0E007FFE) ~ 0x5A end
local function screen() return emu:readRange(0x06000000, 240*160*2) end
local function test()
  emu:reset(); wait(100); shot("splash"); local art = screen(); wait(100)      -- the script may start late: begin again
  check(art == screen(), "start: the picture stands still"); wait(200)
  local list = screen(); wait(60); check(list == screen() and list ~= art, "start: the picture ends by itself")
  shot("first"); check(saved() > 5, "first start: no language saved yet")
  press(B); local s = screen(); press(DOWN); check(lang() == 1 and screen() ~= s, "first start: the list is open, B does not skip it")
  press(UP); press(UP); check(lang() == 5, "the list wraps around"); press(DOWN)
  local seen, menus = {}, {}
  for i = 1, 6 do
    local id = NAME[i]
    if i > 1 then press(SELECT); press(DOWN) end
    shot(id .. "_choice"); press(A); wait(20)
    check(lang() == i-1 and saved() == i-1, id .. ": chosen and saved")
    press(LEFT); wait(6); local p = screen(); check(not seen[p], id .. ": the game list has its own text"); seen[p] = true      -- the last game: "Hockey" is the same word in three languages
    press(RIGHT); wait(6); shot(id .. "_list")
    local names, all = {}, true
    for g = 2, cfg.games do press(RIGHT); wait(6); shot(id .. "_list" .. g); all = all and emu:read32(cfg.current) == g-1 and not names[screen()]; names[screen()] = true end
    check(all, id .. ": after the choice the list is open and shows every game")
    press(RIGHT); wait(6); p = screen()
    press(START); wait(20); shot(id .. "_about"); local a = screen(); wait(30); check(a ~= p and a == screen() and not menus[a], id .. ": START in the list opens About"); menus[a] = true
    press(START); wait(20); check(screen() == p, id .. ": any button returns to the list"); menus.about = a
    press(A); wait(90); if i == 1 then press(START); wait(60) end          -- a saved unit opens on the menu, a new one in the game
    if i == 1 then press(L) end
    wait(20); p = screen(); check(not menus[p], id .. ": the L menu has its own text"); menus[p] = true; shot(id .. "_menu")
    for _ = 1, 5 do press(DOWN) end; press(A); wait(20); check(screen() == menus.about, id .. ": the L menu opens About"); press(B); wait(20)
    press(DOWN); press(A); wait(20); shot(id .. "_help"); p = screen(); wait(30); check(p == screen(), id .. ": Controls stay on the screen"); press(B); wait(20)      -- Controls, then back in the game
    press(L); wait(20); press(UP); press(A); wait(30)                                -- Choose a game
  end
  local arts, all = {}, true
  for i = 1, 6 do
    press(SELECT); press(DOWN); press(A); wait(20); emu:reset(); wait(100); local p = screen(); all = all and not arts[p]; arts[p] = true
    shot(NAME[lang()+1] .. "_splash"); press(B); wait(30)
  end
  check(all and lang() == 5, "start: the picture carries its line in every language")
  press(SELECT); press(UP); press(B); check(lang() == 5 and saved() == 5, "B leaves the language as it was")
  wait(20); emu:reset(); wait(40); press(B); wait(20); check(lang() == 5, "after power-off the language is kept"); shot("restart")
  local p = screen(); press(RIGHT); wait(10); check(screen() ~= p and lang() == 5, "after power-off the game list opens at once"); press(LEFT); wait(10)
  press(A); wait(90); for _ = 1, 4 do press(DOWN) end; press(A); wait(10); shot("from_menu"); press(DOWN); press(A); wait(20)
  check(lang() == 0 and saved() == 0, "the L menu changes the language"); shot("menu_changed")
  say(fails == 0 and "ALL PASSED" or ("FAILED " .. fails)); log:close()
end
local co = coroutine.create(test); local done = false
callbacks:add("frame", function()
  if done then return end
  local ok, e = coroutine.resume(co)
  if not ok then say("FAIL lua error: " .. tostring(e)); say("FAILED"); done = true elseif coroutine.status(co) == "dead" then done = true end
end)
