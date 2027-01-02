-- fl26lateguards.lua -- built by tools/lbpack.py from fl26superguard.lua, fl26resultsguard.lua, fl26ctlguard.lua, fl26kitguard.lua, fl26menukits.lua; edit those files, not this one.
-- Each part logs as it always did. Sider's Lua has no pcall, so a part whose init raises
-- stops the ones after it -- the order puts the oldest, most tried guards first.

-- ==== fl26superguard.lua ====
local part0 = (function()
--[[
fl26superguard -- stop the UEFA Super Cup setup from reading entry -1.

What crashed. 0x1413604a0 prepares the UEFA Super Cup (regulation 7). It walks the season's
entry vector (48-byte records, u16 regulation id first) for the Champions League entry (id 4)
and the Europa League entry (id 6), and indexes both results without checking them: a
missing entry leaves -1, `lea rax,[r8+r8*2]; shl rax,4` turns that into -48, and the read at
0x1413605a9 faults. On 23 September a Master League season in our Montenegrin league went
down exactly there between day 81 and day ~100 (fault offset 0x13605a9), in an August-start
world where one of the two entries was not in the vector. Why it is missing is a separate
question; this module only keeps a missing entry from taking the whole game with it.

What this writes. The 8 bytes at 0x14136059a (lea + shl) become a jmp to a trampoline that
leaves the function through its own epilogue when either lookup came back -1, and otherwise
runs the two original instructions and resumes at 0x1413605a2:

    14252ee20  cmp  r8d, -1            ; Champions League entry not found
    14252ee24  je   out
    14252ee26  cmp  ebx, -1            ; Europa League entry not found
    14252ee29  je   out
    14252ee2b  lea  rax, [r8+r8*2]     ; the original two instructions
    14252ee2f  shl  rax, 4
    14252ee33  jmp  0x1413605a2
    14252ee38  out: jmp 0x141360b0a    ; the function's epilogue

Leaving at 0x141360b0a is what the function already does when regulation 7 is absent: the
local vector at [rbp-0x28] is still empty at that point, so nothing is left allocated. The
cost of taking the exit is a Super Cup without its two entrants for that season -- when both
entries exist, nothing changes.

The trampoline sits at 0x14252ee20, after fl26augseason's (0x14252ee00, 0x15 bytes).

B470 (FL Testovi, GigaPack beta 3, season 2, 17.11.): the Super Cup was never played after the
first summer, and the log could not say whether this exit was the reason -- it was silent. Now
the exit goes through a counter stub before the epilogue, and the module logs when a counter
moves (checked on livecpk_make_key, as fl26joindll's ring is):

    14252ee38  out: jmp 0x14252eed0
    14252eed0  cmp  r8d, -1            ; Champions League entry missing
    14252eed4  jne  +6
    14252eed6  inc  dword [0x14252eef4]
    14252eedc  cmp  ebx, -1            ; Europa League entry missing
    14252eedf  jne  +6
    14252eee1  inc  dword [0x14252eef8]
    14252eee7  jmp  0x141360b0a        ; the function's epilogue, as before

Both counters moving at once means the entry vector was empty. The stub sits after
fl26seasonend's guard (..0x14252eece), the counters after its flag byte (0x14252eef0), all before
fl26ctlguard (0x14252ef00). The game's code writes the counters, so the page is made
PAGE_EXECUTE_READWRITE here (fl26joindll does the same for its ring); with no ffi, or if that
fails, the exit stays the plain jmp to the epilogue and nothing is counted. fl26swiss.dll fills
the Super Cup itself when the game leaves it empty (uefa_scup_fill_days).

Same apply rule as every fl26 module: verify all sites first, write only if all match.
--]]

local m = {}

local TRAMP_PLAIN = "4183f8ff741283fbff740d4b8d044048c1e004e96a17e3fee9cd1ce3fe"    -- out: jmp 0x141360b0a
local TRAMP_COUNT = "4183f8ff741283fbff740d4b8d044048c1e004e96a17e3fee993000000"    -- out: jmp 0x14252eed0
local STUB_VA     = 0x14252eed0
local STUB        = "4183f8ff7506ff051800000083fbff7506ff0511000000e91e1ce3fe"
local CNT_VA      = 0x14252eef4      -- u32 Champions League entry missing, u32 Europa League entry missing
local CAVE_PAGE   = 0x14252e000

local patches = {
  {va=0x14252ee20, old="0000000000000000000000000000000000000000000000000000000000", new=TRAMP_PLAIN, why="Super Cup trampoline: leave 0x1413604a0 through its epilogue when the UCL (4) or UEL (6) entry is missing, else lea/shl and resume at 0x1413605a2"},
  {va=0x14136059a, old="4b8d044048c1e004", new="e981e81c01909090", why="jmp from the unchecked index into the trampoline at 0x14252ee20"},
}
local counted = {
  {va=STUB_VA, old=string.rep("00", #STUB / 2), new=STUB, why="B470: count which entry was missing (UCL at 0x14252eef4, UEL at 0x14252eef8), then the epilogue"},
  {va=CNT_VA, old=string.rep("00", 8), new=string.rep("00", 8), why="B470: the two skip counters, zero"},
}

-- the page the counters are on, writable by the game's code; false without ffi or if it fails
local function page_rwx()
  if ffi == nil then return false end
  ffi.cdef([[ int fl26superguard_VirtualProtect(void*, size_t, uint32_t, uint32_t*) __asm__("VirtualProtect"); ]])
  local old = ffi.new("uint32_t[1]")
  return ffi.C.fl26superguard_VirtualProtect(ffi.cast("void*", CAVE_PAGE), 0x1000, 0x40, old) ~= 0
end

local seen = { 0, 0 }
local ticks = 0
local function poll()
  local s = memory.read(CNT_VA, 8)
  if s == nil or #s ~= 8 then return end
  local c = { memory.unpack("u32", s:sub(1, 4)), memory.unpack("u32", s:sub(5, 8)) }
  if c[1] ~= seen[1] or c[2] ~= seen[2] then
    local what = (c[1] ~= seen[1] and c[2] ~= seen[2]) and "both entries missing (the entry vector is empty)"
              or (c[1] ~= seen[1]) and "the Champions League entry (4) missing"
              or "the Europa League entry (6) missing"
    log(string.format("fl26superguard: Super Cup setup skipped -- %s (UCL missing %d, UEL missing %d time(s) in all)",
                      what, c[1], c[2]))
    seen[1], seen[2] = c[1], c[2]
  end
end
function m.make_key(ctx, filename)
  ticks = ticks + 1
  if ticks % 64 == 0 then poll() end
  return nil
end

local function unhex(s)
  local out = {}
  for i = 1, #s, 2 do
    out[#out + 1] = string.char(tonumber(string.sub(s, i, i + 1), 16))
  end
  return table.concat(out)
end

local function tohex(s)
  if s == nil then return "nil" end
  local out = {}
  for i = 1, #s do
    out[#out + 1] = string.format("%02x", string.byte(s, i))
  end
  return table.concat(out)
end

function m.init(ctx)
  local count = page_rwx()
  if count then
    local ok = true
    for _, p in ipairs(counted) do
      if memory.read(p.va, #p.old / 2) ~= unhex(p.old) then
        ok = false
        log(string.format("fl26superguard: 0x%x is not free (%s) -- the skips are not counted", p.va, p.why))
      end
    end
    count = ok
  else
    log("fl26superguard: no ffi or the cave page stayed read-only -- the skips are not counted")
  end
  if count then
    patches[1].new = TRAMP_COUNT
    for _, p in ipairs(counted) do patches[#patches + 1] = p end
  end
  local n = #patches
  log(string.format("fl26superguard: set '%s', %d patches, verifying", "superguard", n))

  -- pass 1: read only. Nothing is written until every single site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26superguard: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26superguard: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified. "
                      .. "This usually means the exe is a different build than the one "
                      .. "the patch set was generated from.", bad, n))
    return
  end

  -- pass 2: write, then read back, because writing to the code section can silently fail
  -- if the page is not made writable for us. Each site is logged as it goes, so that if a
  -- write throws and Sider stops the module, the log still names the last one that worked.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26superguard: [%d/%d] 0x%x %s -> %s  %s",
                        i, n, p.va, p.old, p.new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26superguard: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  -- The patch has to land before the game allocates the edit block, and the log proves
  -- that it does: everything above is written during module init, which Sider finishes
  -- before it reports "Sider initialization complete", and the first `read_file::` line
  -- comes thousands of lines later. An earlier version of this file also registered a
  -- livecpk_get_filepath handler to re-read the first site at the first file request. It
  -- worked, but it made Sider log "lua ERROR from module_get_filepath" on every single
  -- file lookup -- 27811 of them in one session -- so it is gone. The ordering was never
  -- in doubt; the check was.

  if failed == 0 then
    log(string.format("fl26superguard: applied all %d patches -- %s%s", written, "a missing Champions League or Europa League entry skips the Super Cup setup instead of crashing",
                      count and "; each skip is logged" or ""))
    if count then ctx.register("livecpk_make_key", m.make_key) end
  else
    log(string.format("fl26superguard: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26resultsguard.lua ====
local part1 = (function()
--[[
fl26resultsguard -- keep an empty matchday-results list from ending the game.

What crashed. menu::MatchDayResultsBase (vtable 0x1427215e0) opens the results screen that
follows `Skip Match`. Its slot 0xd8, 0x140ca2060, draws the headline and then picks a page out
of a vector at +0x90 (32-byte entries, each holding a vector of 8-byte items). When the page
index at +0xa8 is out of range it falls back to entry 0 -- and when the vector is empty it
reports "invalid vector<T> subscript" (0x140ca2203), which ends in ucrtbase's fail-fast
0xc0000409 at +0xa527e. The same happens when entry 0's own item vector is empty (0x140ca21db).

On 25 September a Master League career in our world died there twice, both times on day 49
of its third year -- the first leg of the Europa and Conference League knockout play-offs
that fl26swiss puts into regulations 188/189 -- with the same stack (0x14149ff1e ... 0x140e43462
-> 0x140ca2060). A tester hit the same fault (ucrtbase, offset 0xa527e) at the Europa League
knockout in another world (issue #9). Why that screen gets no entries for that day is a
separate question; this module only keeps the empty list from taking the whole game with it.

What this writes. The two `lea rcx, "invalid vector<T> subscript"` in front of the reports
become a jmp to 0x140ca2289, the function's own epilogue (restore rbx/rsi, al = 1, pop rdi,
ret). Nothing else in the function has run yet that needs undoing: the headline has been
set, the page is simply left empty. When the list has entries, nothing changes.

Same apply rule as every fl26 module: verify all sites first, write only if all match.
--]]

local m = {}

local patches = {
  {va=0x140ca21db, old="488d0df6fd8f01", new="e9a90000009090", why="results screen: entry 0 has no items -> leave through the epilogue at 0x140ca2289 instead of reporting a bad subscript"},
  {va=0x140ca2203, old="488d0dcefd8f01", new="e9810000009090", why="results screen: no entries at all -> leave through the epilogue at 0x140ca2289 instead of reporting a bad subscript"},
}

local function unhex(s)
  local out = {}
  for i = 1, #s, 2 do
    out[#out + 1] = string.char(tonumber(string.sub(s, i, i + 1), 16))
  end
  return table.concat(out)
end

local function tohex(s)
  if s == nil then return "nil" end
  local out = {}
  for i = 1, #s do
    out[#out + 1] = string.format("%02x", string.byte(s, i))
  end
  return table.concat(out)
end

function m.init(ctx)
  local n = #patches
  log(string.format("fl26resultsguard: set '%s', %d patches, verifying", "resultsguard", n))

  -- pass 1: read only. Nothing is written until every single site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26resultsguard: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26resultsguard: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified. "
                      .. "This usually means the exe is a different build than the one "
                      .. "the patch set was generated from.", bad, n))
    return
  end

  -- pass 2: write, then read back, because writing to the code section can silently fail
  -- if the page is not made writable for us. Each site is logged as it goes, so that if a
  -- write throws and Sider stops the module, the log still names the last one that worked.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26resultsguard: [%d/%d] 0x%x %s -> %s  %s",
                        i, n, p.va, p.old, p.new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26resultsguard: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26resultsguard: applied all %d patches -- %s", written, "an empty matchday-results list leaves the screen empty instead of crashing"))
  else
    log(string.format("fl26resultsguard: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26ctlguard.lua ====
local part2 = (function()
--[[
fl26ctlguard -- after a club change, give the old club back to the computer.

What went wrong. Byte +0x41d of a team record says who plays it: 0 is the user's pad, 0xff
is the computer. On 25 September a Master League career had two clubs at 0: the one the
manager runs (club C) and club B, the club the manager had been sacked from. The manager
history at block+0x17b5780 shows A -> B -> C. The first move handed A back to the computer
and the second did not.

What that breaks. The hub's "Next" shows the old club's fixtures (through the day schedule,
below), Skip Match lists its
results with the pad icon, the current-match context keeps picking its games, and the save
list names the career after it: the save header takes the FIRST club at 0, and B (row 548)
comes before C (row 1056).

Why it is not fixed at the source. The club change (0x140adde80) finds the old club
through the global at 0x1436f9a60, which 41 menu call sites overwrite through its setter
0x140e40f90. A sacking and a job offer go through several of those menus, so the handle it
builds can name the wrong club. Proving which one needs a sacking, and a sacking cannot be
produced on demand. This guard makes the result right whatever the path was.

What this writes. The day loop's call to 0x1412fd680 at 0x1413071ff (the routine that
writes the match screen's controller sides onto the two match-context teams) goes through
a trampoline at 0x14252ef00. The trampoline makes the original call and then sweeps the team
array:

    user   = [block+0x1798ab0]             the user club's handle (0x1414bb650 reads it)
    only if that club exists and is itself at 0 (a Master League career, and Become a
    Legend too: the player's club is at 0 there as well)
    for every team at 0 that is not the user club:
        skip the two match-context teams, but only when the user club is one of them
        (the match screen may put the pad on the other side of the user's own match)
        skip every national team (bit 2 of byte +0x423 of the team record, set on all 141
        national teams of a loaded career and on none of its 1797 clubs): a manager who
        takes a national job keeps it at 0 (B20, 0.2.5), and so does a Become a Legend
        player's country when it calls him up (B261, BouhMiDov 28.10.2026); handing it to
        the computer drops its friendlies and qualifiers from the user's day schedule, so
        the hub never stops for them and the game plays them without the user. Only a club
        can be the old club of a club change.
        otherwise set it to 0xff, and mark the user's day schedule as stale

The day schedule. The hub's fixture strip ("Next") does not read the controller bytes. It
reads a per-controller table of one entry per day, {match id, competition, round, kind,
team}, at block+0x19115f0 + controller*0x16dc (0x1642a28 before the -calendar set of 0.2.0) (365 entries of 16 bytes after an 8-byte
head whose +4 is the owner club's handle). 0x14158cfb0 files every scheduled match into the
table of each side's controller (0x14151ad90 = the team's +0x41d), so while the old club was
still at 0 its whole season went into the user's table, and it stays there after the byte is
fixed. The day loop (0x1413071e1 -> 0x1413007d0 -> 0x141350650) rebuilds table 0 with
0x14158c820 whenever the owner handle at block+0x19115f4 (was 0x1642a2c) is not the user club. Writing -1
there is how this guard asks for that rebuild; it happens the next day, from the corrected
controller bytes.

Nothing else is touched: other controller values (a second pad = 1, 2, ...) stay as they
are. The teams base and count are read from the relocated lookup 0x1414bca80 after
fl26caps has run, so the guard follows whatever set is installed. This module must be
listed AFTER fl26caps in sider.ini.

Cave 0x14252ef00..0x14252eff9 (0xef bytes used), the last free stretch before .rdata (0x14252f000), after
fl26seasonend's flag byte at 0x14252eef0.

Same apply rule as every fl26 module: verify all sites first, write only if all match.
--]]

local m = {}

local CAVE = 0x14252ef00
-- built for teams at +0x1877070 and the count at +0x3b20880; both are replaced below
local TRAMP = "4883ec28e877e7dcfe488b05006f1d014885c00f84d10000004c8b40484d85c00f84c400000041bbffff"
  .. "ffffbaffffffff4c8b50504d85d2740e458b9a985a0300418b9228610300458b88b08a79014539cb7410"
  .. "4439ca740b41bbffffffffbaffffffff4489c825ff3f00003dfd3f000073774869c090060000498d8c00"
  .. "70708701443909756380b91d04000000755a498d8870708701418b808008b20385c074483d0040000077"
  .. "4180b91d04000000752d448b114539ca74254539da74204139d2741bf68123040000047512c6811d0400"
  .. "00ff41c780f4159101ffffffff4881c190060000ffc875bf4883c428c3"
local TEAMS_LE, COUNT_LE = "70708701", "8008b203"
-- and the user club at +0x1798ab0 and the schedule owner at +0x19115f4 (the 0.3.0 set's)
local USER_LE, OWNER_LE = "b08a7901", "f4159101"

local function unhex(s)
  local out = {}
  for i = 1, #s, 2 do
    out[#out + 1] = string.char(tonumber(string.sub(s, i, i + 1), 16))
  end
  return table.concat(out)
end

local function tohex(s)
  if s == nil then return "nil" end
  local out = {}
  for i = 1, #s do
    out[#out + 1] = string.format("%02x", string.byte(s, i))
  end
  return table.concat(out)
end

function m.init(ctx)
  -- the relocated lookup: `lea rdi,[r8+teams]` at 0x1414bcade, `mov eax,[r8+count]` at 0x1414bcb24
  local lea = memory.read(0x1414bcade, 7)
  local cnt = memory.read(0x1414bcb24, 7)
  if lea == nil or cnt == nil or string.sub(lea, 1, 3) ~= unhex("498db8")
     or string.sub(cnt, 1, 3) ~= unhex("418b80") then
    log(string.format("fl26ctlguard: ABORTED, the team lookup at 0x1414bca80 is not the "
                      .. "expected code (%s / %s); nothing was written", tohex(lea), tohex(cnt)))
    return
  end
  -- the user club and the day schedule's owner word move with the caps set too (the limits set
  -- of FL27 moves both): `lea rcx,[rsi+user]` at 0x140ac8fe3, `movzx r9d,word [rcx+today]` at
  -- 0x140aed7b0, and the owner word is today + 0x10
  local usr = memory.read(0x140ac8fe3, 7)
  local tdy = memory.read(0x140aed7b0, 8)
  if usr == nil or tdy == nil or string.sub(usr, 1, 3) ~= unhex("488d8e")
     or string.sub(tdy, 1, 4) ~= unhex("440fb789") then
    log(string.format("fl26ctlguard: ABORTED, the user club / day counter reads are not the "
                      .. "expected code (%s / %s); nothing was written", tohex(usr), tohex(tdy)))
    return
  end
  local b1, b2, b3, b4 = string.byte(tdy, 5, 8)
  local owner = b1 + b2 * 0x100 + b3 * 0x10000 + b4 * 0x1000000 + 0x10
  local owner_le = string.format("%02x%02x%02x%02x", owner % 0x100, math.floor(owner / 0x100) % 0x100,
                                 math.floor(owner / 0x10000) % 0x100, math.floor(owner / 0x1000000) % 0x100)
  local user_le = tohex(string.sub(usr, 4, 7))
  local teams_le, count_le = tohex(string.sub(lea, 4, 7)), tohex(string.sub(cnt, 4, 7))
  local tramp = string.gsub(TRAMP, TEAMS_LE, teams_le)
  tramp = string.gsub(tramp, COUNT_LE, count_le)
  tramp = string.gsub(tramp, USER_LE, user_le)
  tramp = string.gsub(tramp, OWNER_LE, owner_le)

  local patches = {
    {va=CAVE, old=string.rep("00", #tramp / 2), new=tramp,
     why="trampoline: call 0x1412fd680, then give every club at controller 0 except the user's back to the computer (national teams are never touched)"},
    {va=0x1413071ff, old="e87c64ffff", new="e8fc7c2201",
     why="the day loop's call to 0x1412fd680 -> the trampoline at 0x14252ef00"},
  }
  local n = #patches
  log(string.format("fl26ctlguard: teams at +0x%s, count at +0x%s, user club +0x%s, owner +0x%s, %d patches, verifying",
                    teams_le, count_le, user_le, owner_le, n))

  -- pass 1: read only. Nothing is written until every single site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26ctlguard: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26ctlguard: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n))
    return
  end

  -- pass 2: write, then read back. The trampoline goes first, so the call is never
  -- redirected into a cave that is not there.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26ctlguard: [%d/%d] 0x%x %d bytes  %s", i, n, p.va, #new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26ctlguard: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26ctlguard: applied all %d patches -- only the user's club and the national teams keep the user's controller", written))
  else
    log(string.format("fl26ctlguard: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26kitguard.lua ====
local part3 = (function()
--[[
fl26kitguard -- the Kit Server's goalkeeper pick on a club with no kit of the game.

What went wrong. With "Kits you can edit in the game" (the recipe's editable_kits) a new club
borrows no kit from a club of the game, so it has no licensed kit and ctx.kits.get(team, kit)
answers nil for it. The Kit Server (common\kits.lua) picks the goalkeepers' kits at every
kick-off in choose_gk_kits, which reads p_home.ShirtColor1 off that answer without looking:

    [string "common\kits.lua"]:1143: attempt to index local 'p_home' (a nil value)

and the match never starts (Discord, LumpierTheGunner, 2026-10-07: every match crashed with
the box ticked).

What this does. ctx.kits.get is looked up on every call, so it can be wrapped once here for
every module. Only when the answer is nil AND the caller is choose_gk_kits does the wrapper
hand back a neutral grey kit: that function wants nothing but the two shirt colours, to pick
goalkeeper kits that stand out from them. Every other caller still gets nil, so the Kit
Server's "unlicensed, kits disabled" test (has_kit = ctx.kits.get(team, 0)) and its fallbacks
work as before. Sider has no debug library, so the caller is told apart by the order of calls
instead: choose_gk_kits asks ctx.kits.get_current_kit_id(side) and right away
ctx.kits.get(<that side's team>, <that kit id>). The id is remembered when it is asked and used up
by the next get; get_current_team forgets it, because the licence test in load_configs_for_team is
always reached after a get_current_team or with no kit id asked at all.

Only a kit id that came back for side 0 (home) or 1 (away) is remembered: an ask that fails (no id)
or names another side forgets the one before, so the next get cannot use up an earlier ask's id
(Football4Life, 24.11.2026). An init again wraps nothing twice; it only forgets the id asked.
]]

local m = {}
local GREY = "#808080"
local guarded = {}   -- ctx.kits tables wrapped here -> their state, so an init again wraps nothing twice

function m.init(ctx)
  local k = ctx.kits
  if type(k) ~= "table" or type(k.get) ~= "function" or type(k.get_current_kit_id) ~= "function" then
    log("fl26kitguard: ctx.kits.get not there -- nothing to guard")
    return
  end
  local st = guarded[k]
  if st then
    st.ctx, st.side, st.kit = ctx, nil, nil
    log("fl26kitguard: ctx.kits.get already wrapped -- the kit id asked before is forgotten")
    return
  end
  st = { ctx = ctx, side = nil, kit = nil, count = 0 }
  guarded[k] = st
  local get, cur_kit, cur_team = k.get, k.get_current_kit_id, k.get_current_team
  k.get_current_kit_id = function(side, ...)
    st.side, st.kit = nil, nil
    local id, is_gk = cur_kit(side, ...)
    if id ~= nil and (side == 0 or side == 1) then st.side, st.kit = side, id end
    return id, is_gk
  end
  if type(cur_team) == "function" then
    k.get_current_team = function(...)
      st.side, st.kit = nil, nil
      return cur_team(...)
    end
  end
  k.get = function(team, kit, ...)
    local side, akit = st.side, st.kit
    st.side, st.kit = nil, nil
    local r = get(team, kit, ...)
    if r == nil and side ~= nil and kit == akit then
      local want
      if side == 0 then want = st.ctx.home_team else want = st.ctx.away_team end
      if want ~= nil and team == want then
        st.count = st.count + 1
        if st.count <= 20 then
          log(string.format("fl26kitguard: team %s has no kit of the game (kit %s) -- grey for the goalkeeper pick",
                            tostring(team), tostring(kit)))
        end
        return { ShirtColor1 = GREY, ShirtColor2 = GREY }
      end
    end
    return r
  end
  log("fl26kitguard: ctx.kits.get wrapped -- a club without a kit of the game no longer stops the goalkeeper pick")
end

return m
end)()

-- ==== fl26menukits.lua ====
local part4 = (function()
--[[
fl26menukits -- the kits Mod Studio drew for new clubs, worn in the Master League menus too.

What went wrong (B175 for drawn kits; Michele, GigaPack 1.0, 30.11.2026): the menus (Team info,
Player info, player search) dress a club by its kit definition in the world, and a new club's
definition was a lent club's. Kit Server puts the club's own kit on only at set_kits, so until the
first match of the session the club wore the lent kit there. B506 fixed it for the clubs with real
kits by copying their textures into the world; the kits Mod Studio draws are 3,894 folders in the
GigaPack, 1.7 GB more if copied.

What this does. The Build (tools/mkkits.py --drawn) gives such a club a definition naming the files
of its drawn kit, u<id><var><suffix> (u71763p1, u71763p1_back ...), the names they already have in the
kit library, and lists each club's folder in fl26menukits.txt beside the definitions:
"<team id><TAB><folder within the kit library>". When the game asks for one of those textures, this
module answers with that file in the kit library (content\kits or content\kit-server). A texture it
cannot find there is left to the game (a log line says so), and nothing else is touched: a name that
is not u<id><var> of a listed club is not ours. In a match Kit Server names its own textures
(k<id>p<n>), so the two never ask for the same file.

A line may have a third column, "<TAB><id>": the kit's files carry that id, the one the club had when
the kit was drawn (645 GigaPack kits: Brisbane Roar 72291's are u71734p1 ...; k050k 01.12.2026, its
goalkeeper wore Shandong's kit in Player Info). The game still asks for u72291p1; the file looked for
in the folder is u71734p1.
]]

local m = {}
local SEP = string.char(92)
local TEAM_DIR = "common\\character0\\model\\character\\uniform\\team\\"
local LIBS = { "content\\kits\\", "content\\kit-server\\" }   -- lbservers.SPFL_KITS, KITS

local folder = {}    -- team id -> folder within the kit library
local fileid = {}    -- team id -> the id its kit's files carry, when it is another
local roots = {}     -- the kit libraries there are, full paths ending in a backslash
local found = {}     -- texture file name -> full path, or false
local mine = {}      -- full path -> true: the keys make_key gave
local served, missed, said = 0, 0, 0

local function exists(p)
  local f = io.open(p, "rb")
  if f then f:close(); return true end
  return false
end

local function world_name(dir)
  local f = io.open(dir .. "modules" .. SEP .. "fl26world.txt", "r")
  if not f then return nil end
  local w
  for line in f:lines() do
    w = line:match("^world%s+(.-)%s*$")
    if w then break end
  end
  f:close()
  return w
end

function m.make_key(ctx, filename)
  if not string.find(filename, "#windx11", 1, true) then return nil end
  local fname, tid, var = string.match(filename, "(u(%d+)([pg]%d)[%w_]*%.ftex)$")
  if not fname then return nil end
  local rel = folder[tonumber(tid)]
  if not rel then return nil end
  local p = found[fname]
  if p == nil then
    p = false
    local disk = fname
    local fid = fileid[tonumber(tid)]
    if fid then disk = "u" .. fid .. string.sub(fname, #tid + 2) end
    for _, r in ipairs(roots) do
      local q = r .. rel .. SEP .. var .. SEP .. disk
      if exists(q) then p = q; break end
    end
    found[fname] = p
    if p then
      mine[p] = true
      served = served + 1
    else
      missed = missed + 1
      if said < 20 then
        said = said + 1
        log(string.format("fl26menukits: %s is not in %s -- left to the game", fname, rel))
      end
    end
  end
  return p or nil
end

function m.get_filepath(ctx, filename, key)
  if key and mine[key] then return key end
  return nil
end

function m.key_down(ctx, vkey)
  if vkey == 0x79 then                                  -- F10
    log(string.format("fl26menukits: %d drawn kit texture(s) served, %d not found", served, missed))
  end
end

function m.init(ctx)
  folder, fileid, roots, found, mine = {}, {}, {}, {}, {}
  served, missed, said = 0, 0, 0
  local dir = ctx.sider_dir:gsub("[/" .. SEP .. "]+$", "") .. SEP
  local w = world_name(dir)
  if not w then
    log("fl26menukits: no world switched on -- nothing to serve")
    return
  end
  local f = io.open(dir .. "livecpk" .. SEP .. w .. SEP .. TEAM_DIR .. "fl26menukits.txt", "r")
  if not f then
    log("fl26menukits: " .. w .. " names no drawn kit in its kit definitions -- nothing to serve")
    return
  end
  local n = 0
  for line in f:lines() do
    local t, rel = line:match("^(%d+)\t([^\t\r]+)")
    if t then
      folder[tonumber(t)] = rel
      local fid = line:match("^%d+\t[^\t\r]+\t(%d+)")
      if fid and fid ~= t then fileid[tonumber(t)] = fid end
      n = n + 1
    end
  end
  f:close()
  for _, l in ipairs(LIBS) do
    if exists(dir .. l .. "map.txt") then roots[#roots + 1] = dir .. l end
  end
  if n == 0 or #roots == 0 then
    log(string.format("fl26menukits: %d club(s) listed, %d kit librarie(s) -- nothing to serve", n, #roots))
    return
  end
  ctx.register("livecpk_make_key", m.make_key)
  ctx.register("livecpk_get_filepath", m.get_filepath)
  ctx.register("key_down", m.key_down)
  log(string.format("fl26menukits: %d club(s) of %s wear their drawn kits in the menus (from %s) (F10 = report)",
                    n, w, table.concat(roots, ", ")))
end

return m
end)()

local PARTS = { { "fl26superguard", part0 }, { "fl26resultsguard", part1 }, { "fl26ctlguard", part2 }, { "fl26kitguard", part3 }, { "fl26menukits", part4 } }
local m = {}
function m.init(ctx)
  for _, p in ipairs(PARTS) do
    if type(p[2]) == "table" and p[2].init then
      p[2].init(ctx)          -- no pcall in Sider's Lua (run023, 2026-10-07)
    end
  end
end
return m
