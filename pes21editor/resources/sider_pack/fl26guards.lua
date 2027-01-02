-- fl26guards.lua -- built by tools/lbpack.py from fl26nullguard.lua, fl26nullguard2.lua, fl26nullguard4.lua, fl26nullguard5.lua, fl26nullguard7.lua, fl26nullguard8.lua, fl26nullguard9.lua, fl26nullguard10.lua, fl26nullguard11.lua, fl26nullguard12.lua, fl26nullguard13.lua, fl26nullguard14.lua, fl26nullguard15.lua, fl26nullguard16.lua, fl26nullguard17.lua, fl26nullguard18.lua, fl26nullguard19.lua, fl26nullguard20.lua; edit those files, not this one.
-- Each part logs as it always did. Sider's Lua has no pcall, so a part whose init raises
-- stops the ones after it -- the order puts the oldest, most tried guards first.

-- ==== fl26nullguard.lua ====
local part0 = (function()
--[[
fl26caps -- runtime patch applier (nullguard set).

Defensive fix, NOT a capacity patch. Written by hand (not by patchset.py) because it
installs a code-cave trampoline rather than resizing a field; every byte was computed and
verified against the exe before being written here.

Set:     nullguard
Summary: null-check at fn 0x141fea5b0, 2 patches (trampoline + prologue redirect)

The bug: fn 0x141fea5b0 does `mov rdi,[rcx+0x18]` at 0x141fea5ba with no null check, where
rcx is the result of graphics-resource factory 0x141fea410. When the factory returns null
(E_INVALIDARG on the resource create), the deref crashes. This was observed with ZERO of
our patches applied (the `none` set), reached through PES21_Hook.dll -- so it is a stock
game bug that our extra clubs only make more likely to hit.

The fix: overwrite the 10-byte prologue of 0x141fea5b0 with a jump to a trampoline in the
zero padding at the tail of .trace (0x14252e68c, executable, same section we already patch).
The trampoline returns 0 when rcx is null -- identical to the function's own internal
failure paths, which set rbx=0 and return it, an outcome the caller already handles -- and
otherwise runs the original prologue and jumps back to 0x141fea5ba. All-or-nothing: it
verifies every target byte first and writes only if all match.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26caps.lua
  2. add to sider.ini, in the [modules] list:   lua.module = "fl26caps.lua"
  3. start the game and read sider.log -- it says exactly what happened

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

local patches = {
  {va=0x14252e800, old="0000000000000000000000000000000000000000000000", new="4885c9740f48895c2418574883ec40e9a6bdabff31c0c3", why="null-guard trampoline: test rcx,rcx; jz null_ret; <relocated prologue>; jmp 0x141fea5ba; null_ret: xor eax,eax; ret"},
  {va=0x141fea5b0, old="48895c2418574883ec40", new="e94b4254009090909090", why="redirect fn 0x141fea5b0 prologue (10 bytes) to trampoline at 0x14252e68c (jmp rel32 + 5 nop)"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard", n))

  -- pass 1: read only. Nothing is written until every single site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified. "
                      .. "This usually means the exe is a different build than the one "
                      .. "the patch set was generated from.", bad, n))
    return
  end

  -- pass 2: write, then read back, because writing to the code section can silently fail
  -- if the page is not made writable for us. The trampoline (site 1) is written before the
  -- prologue redirect (site 2), so the jump target exists before the jump goes live.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s -> %s  %s",
                        i, n, p.va, p.old, p.new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written, "nullguard: null-check at 0x141fea5b0"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard2.lua ====
local part1 = (function()
--[[
fl26caps -- runtime patch applier (nullguard2 set).

Defensive fix, NOT a capacity patch.  Written by hand, like the first nullguard, because it
installs a code-cave trampoline rather than resizing a field; every byte below was computed
against the exe and disassembled back before being written here.

Set:     nullguard2
Summary: null-check at 0x140fc9238, 2 patches (trampoline + site redirect)

The bug: the function at 0x140fc9210 is handed an id in `dx`, looks it up with
`call 0x141579b90`, and reads the result without checking it:

    140fc922e  call  0x141579b90
    140fc9235  mov   r14, rax
    140fc9238  cmp   dword ptr [rax + 0x3c0], ebp     <-- rax can be 0
    140fc923e  jbe   0x140fc93c6                      <-- nothing to do

On 15 September 2026 that lookup returned null for id 0x405 and killed a season at day 257,
forty-two days into a run -- fault offset 0x140fc9238, a read of address 0x3c0, which is a
null pointer plus the field's own offset rather than a corrupted one.  Unlike 0x1484ed4c0
this is in `.trace`, the game's own code, so it can be reasoned about and guarded.

The fix: the function already has a path for "the list is empty" -- the `jbe` on the very
next line, to the epilogue at 0x140fc93c6.  A null result means there is no list at all,
which is the same outcome, so the guard simply takes that branch.  The six bytes of the
`cmp` are replaced by a jump to a trampoline that tests the pointer, jumps to 0x140fc93c6
when it is null, and otherwise performs the original `cmp` and returns to 0x140fc923e with
the flags it set -- nothing between the `cmp` and the `jbe` touches them.

The trampoline sits in the 26 bytes of zero padding between the date-spread stub's table
(ends 0x14252e7e6) and the first nullguard's trampoline (starts 0x14252e800), verified
empty in the exe.  It is 20 bytes.  All-or-nothing: every target byte is checked first and
nothing is written unless all of them match.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard2.lua
  2. add to sider.ini, in the [modules] list:   lua.module = "fl26nullguard2.lua"
     -- after fl26nullguard.lua, so the two trampolines are written in a fixed order
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

-- The trampoline lives at 0x14252e880, on the 0x20 grid the other guards use above
-- 0x14252e800.  It used to sit at 0x14252e7e8, below that line, where fl26caps' fixture-date
-- table ends -- and that table grows with every league added.  Two spare bytes were all that
-- stood between them.  caps runs first, so once the table reached this address, this module's
-- verify pass would find data where it expected padding and abort itself: the guard silently
-- not installed, with nothing in the log to say the crash it prevents was back.  Anything
-- placed here must stay above 0x14252e800, where .trace's file-backed bytes end and the
-- loader's zero-fill begins.
local patches = {
  {va=0x14252e880, old="0000000000000000000000000000000000000000",
   new="4885c00f843daba9fe39a8c0030000e9aaa9a9fe",
   why="null-guard trampoline: test rax,rax; jz 0x140fc93c6; cmp [rax+0x3c0],ebp; jmp 0x140fc923e"},
  {va=0x140fc9238, old="39a8c0030000", new="e94356560190",
   why="redirect the unchecked deref at 0x140fc9238 to the trampoline (jmp rel32 + nop)"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard2", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified. "
                      .. "If site 1 is the mismatch, another module has taken that padding.",
                      bad, n))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.  The trampoline goes first, so the jump target
  -- exists before the jump does.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s -> %s  %s",
                        i, n, p.va, p.old, p.new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard2: null-check at 0x140fc9238"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard4.lua ====
local part2 = (function()
--[[
fl26caps -- runtime patch applier (nullguard4 set).

Defensive fix, NOT a capacity patch.  Written by hand, like the other nullguards, because it
installs a code-cave trampoline rather than resizing a field; every byte below was computed
against the exe and disassembled back before being written here.

Set:     nullguard4
Summary: null-check at 0x1415720d0, 2 patches (trampoline + prologue redirect)

The bug: the function at 0x1415720d0 takes a coach record in `rdx` (stride 0x258, with a
40-byte id table at +0x220), saves it in rbx, and walks that table without ever checking the
pointer:

    1415720d0  mov    qword ptr [rsp + 0x20], rbx      <-- prologue, 5 bytes
    ...
    141572100  mov    rbx, rdx                         <-- argument 2, the coach record
    ...
    14157211e  lea    r8, [rbx + 0x220]
    141572125  movzx  ecx, byte ptr [r8]               <-- rbx can be 0

The fault is at 0x141572125, a read of address 0x220 -- a null pointer plus the field's own
offset rather than a corrupted one.  The null arrives from the caller at 0x140f143a0, which
passes the result of the coach lookup 0x1414bc780 straight through:

    140f14384  call   0x1414bc780
    ...
    140f1439d  mov    rdx, rax                         <-- unchecked
    140f143a0  call   0x1415720d0

Its sibling at 0x141522a51 does exactly the check that is missing:

    141522a27  call   0x1414bc780
    141522a2c  mov    r13, rax
    141522a2f  test   rax, rax
    141522a32  je     0x141522b3c                      <-- skips the call entirely
    ...
    141522a51  call   0x1415720d0

So the game's own answer for "there is no coach record" is: do not call this function.  The
guard gives 0x1415720d0 that same behaviour from the inside -- when rdx is null it returns
at once, which is what the checked caller already arranges.

The return value is safe to fake.  0x1415720d0 has a single exit (0x14157238d, per .pdata
the function spans 0x1415720d0..0x14157238e) and it never sets rax on the way out; whatever
is in rax is the leftover of the stack-cookie check at 0x14159f3e0.  All seven callers --
0x140f143a0, 0x1412638b5, 0x14126fd69, 0x1413184ec, 0x141522a51, 0x14156adf3, 0x14156e9a2 --
discard rax: each either overwrites it before any use or ignores it outright.  The function
is effectively void, so `xor eax, eax; ret` matches the normal path.

The fix: the first five bytes of the prologue (`mov [rsp+0x20], rbx`) are replaced by a jump
to a trampoline.  The trampoline tests rdx, returns 0 when it is null, and otherwise runs the
relocated prologue and jumps back to 0x1415720d5 -- an instruction boundary (`push rbp`), so
nothing is split.  The relocated `mov` is a home-slot spill only; when the guard returns early
it is skipped along with the epilogue that would have restored it, and rbx itself is untouched.

The trampoline sits at 0x14252e840, in the tail of the last page of .trace: past the raw data
the file ends at (0x14252e800), before .rdata begins (0x14252f000), and after every cave range
this project already uses -- the caps date-spread stub and table at 0x14252e690..0x14252e7e6
(until 0.1.7; since then on a page of its own at 0x163000000),
nullguard2's 20 bytes at 0x14252e880, fl26nullguard.lua's 23 bytes at 0x14252e800, and
nullguard3's 23 bytes at 0x14252e820.  The page is zero-filled there by the loader; because it
is beyond the file's raw data it cannot be confirmed from the exe on disk, so pass 1 confirms
it in the live process instead and refuses to write if anything else has claimed it.  The stub
is 18 bytes, taking 0x14252e840..0x14252e851.  All-or-nothing: every target byte is checked
first and nothing is written unless all of them match.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard4.lua
  2. add to sider.ini, in the [modules] list:   lua.module = "fl26nullguard4.lua"
     -- after fl26nullguard3.lua, so the trampolines are written in a fixed order
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

local patches = {
  {va=0x14252e840, old="000000000000000000000000000000000000",
   new="4885d2740a48895c2420e9863804ff31c0c3",
   why="null-guard trampoline: test rdx,rdx; jz null_ret; mov [rsp+0x20],rbx; jmp 0x1415720d5; null_ret: xor eax,eax; ret"},
  {va=0x1415720d0, old="48895c2420", new="e96bc7fb00",
   why="redirect fn 0x1415720d0 prologue (5 bytes) to the trampoline at 0x14252e840 (jmp rel32)"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard4", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified. "
                      .. "If site 1 is the mismatch, another module has taken that padding.",
                      bad, n))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.  The trampoline goes first, so the jump target
  -- exists before the jump does.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s -> %s  %s",
                        i, n, p.va, p.old, p.new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard4: null-check at 0x1415720d0"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard5.lua ====
local part3 = (function()
--[[
fl26caps -- runtime patch applier (nullguard5 set).

Defensive fix, NOT a capacity patch.  Written by hand, like the other nullguards, because it
installs a code-cave trampoline rather than resizing a field; every byte below was computed
against the exe and disassembled back before being written here.

Set:     nullguard5
Summary: null-check at 0x1414c66c0, 2 patches (trampoline + entry redirect)

The bug.  Minidump thread 3032, c0000005 at 0x1414c674d,
a read of 0x0000000000000004.  0x1414c66c0 is a jump-table field getter --
get(rcx = record, edx = field_id, r8 = out) -- with 108 cases, table at 0x1414c6cdc.  Entry 0
of that table is 0x1414c674d:

    1414c674d  mov    eax, dword ptr [rcx + 4]         <-- rcx = 0, so this reads 0x4
    1414c6750  shr    eax, 0x1c
    1414c6753  mov    dword ptr [r8], eax

A null record plus the field's own offset, not a corrupted pointer (rax 0, rcx 0 in the dump).

Where the null comes from.  The caller is 0x141500ef0 (AI squad/lineup assignment), return
address 0x14150267d.  It does NOT come from a pointer lookup that failed; it comes from an
*index* sentinel used without a range check:

    1415024d5  call   0x141503cc0      ; "find next unassigned candidate"
    1415024da  mov    r15d, eax        ; 0xff when the candidate vector is empty
    ...
    141502649  mov    edx, r15d        ; <-- no range test
    14150264c  mov    r14, qword ptr [rbp - 0x68]
    141502650  mov    rcx, r14
    141502653  call   0x141502e60
    141502658  mov    rsi, rax
    14150265b  mov    edx, r15d
    14150265e  mov    rcx, r14
    141502661  call   0x141502e60      ; returns 0 for index >= 0x28
    141502666  mov    dword ptr [rsp + 0x68], 0xc
    14150266e  lea    r8, [rsp + 0x68]
    141502673  xor    edx, edx         ; field 0
    141502675  mov    rcx, rax         ; <-- 0
    141502678  call   0x1414c66c0      ; crash

0x141503cc0 returns 0xff for "nothing found": at 0x141503cd9 when the vector is empty
(begin == end) and at 0x141503d6a when the cursor runs off the end.  The dump's r15 = 0xff is
exactly that value.  0x141502e60 then rejects it -- `cmp edx, 0x28; jge 0x141502e8e;
xor eax, eax; ret` -- and returns null for any index past the 40-slot scratch array that
0x141504580 allocates fresh for this pass (`mov edx, 0x17c; call 0x14159eff8` at 0x141504604;
0x17c is the player-record stride, 40 slots of it).

That the sentinel is expected here is not a guess.  0x141503cc0 range-checks the same value
against the same bound inside its own body (`cmp r8d, 0x28; jae` at 0x141503d33), and further
down the very same loop the game checks it properly before marking a slot taken:

    1415027ee  cmp    r15d, 0xff
    1415027f5  je     0x141502809                      <-- do not mark the slot
    1415027f7  cmp    r15d, 0x28
    1415027fb  jae    0x141502809
    141502804  mov    byte ptr [rax + rcx + 0x34], 1

That check is downstream of three unguarded dereferences of the same null (0x141502678,
0x14150271e, and 0x14150273a via 0x141502eb0), so on the 0xff path the function faults before
it can reach its own handling.  Shipped bug: none of the eight functions on the crash chain --
0x141500ef0, 0x141504580, 0x1414c66c0, 0x141502e60, 0x141503cc0, 0x141505be0, 0x141571ec0,
0x140f13e90 -- carries a single byte from any fl26caps set.

Why the guard is here and not at 0x141502649.  Redirecting 0x141502649 to one of the loop's
own bail targets (0x14150281c / 0x141502822) was considered and rejected.  Those targets are
reached only from 0x1415026e6 and 0x1415026c5, where ebx has already been reloaded from
[rsp+0x40]; the edge 0x1415024e7 -> 0x141502649 does not reload it, and rsi is reused as a
candidate index at 0x141502507, so esi, ebx, rdx and r15 have different liveness on the two
predecessor edges.  `inc ebx` at 0x14150282c drives the outer loop bound (`cmp ebx, 0xb`), so
a stale ebx there could mis-terminate it.  Jumping into the middle of that function is not
provably safe, and a season limping on a half-updated slot table is worse than a crash.

The fix instead gives the getter the behaviour it already has for a bad request.  Its own
out-of-range path is at 0x1414c6cd8:

    1414c6cd8  xor    al, al
    1414c6cda  ret

-- return false, leave the caller's out buffer untouched.  Every caller already handles that,
because it is the path taken whenever edx > 0x6b.  The guard routes a null rcx to the exact
same two instructions, so a null record reads as "field not available" rather than faulting.
At the three sites in 0x141500ef0 the out slot keeps the 0xc the caller wrote immediately
before the call (0x141502666, 0x14150270c, 0x14150272b), the slot record at [rbp+rbx*4+0x50]
keeps the {0xff, 0xd, 0} the prologue loop at 0x141500f60 initialised it with, and the loop
then falls into the game's own 0xff handling at 0x1415027ee.

Scope.  0x1414c66c0 has 890 call sites, so this guard is broader than nullguard4's.  That
breadth is deliberate: the change is not new behaviour, it is an existing failure path reached
by one more condition, and a null rcx at this function is unconditionally a fault today.  On
any run that does not currently crash here the `je` is never taken and not one byte of
observable state differs.  The cost is that a future null at this getter will be swallowed
instead of dumping, which is the trade this module makes.

The fix: the first nine bytes of 0x1414c66c0 -- `cmp edx, 0x6b` (3) and `ja 0x1414c6cd8` (6),
both whole instructions -- are replaced by a jump to a trampoline plus four nops.  The
trampoline tests rcx, sends null to 0x1414c6cd8, then runs the relocated bounds check and
jumps back to 0x1414c66c9 (`mov eax, edx`), an instruction boundary.  `test rcx, rcx` runs
before the relocated `cmp edx, 0x6b`, so the flags the `ja` reads are the ones it expects.
Nothing jumps into 0x1414c66c0+3..+8: every one of the 108 jump-table targets is >= 0x1414c66df.
The function is a leaf with no prologue, so no unwind data is disturbed.

The trampoline sits at 0x14252e860, in the tail of the last page of .trace: past the raw data
the file ends at (0x14252e800), before .rdata begins (0x14252f000), and after every cave range
this project already uses -- the caps date-spread stub and table at 0x14252e690..0x14252e7e6
(until 0.1.7; since then on a page of its own at 0x163000000),
nullguard2's 20 bytes at 0x14252e880, fl26nullguard.lua's 23 bytes at 0x14252e800, nullguard3's
23 bytes at 0x14252e820, and nullguard4's 18 bytes at 0x14252e840..0x14252e851.  The page is
zero-filled there by the loader; because it is beyond the file's raw data it cannot be confirmed
from the exe on disk, so pass 1 confirms it in the live process instead and refuses to write if
anything else has claimed it.  The stub is 23 bytes, taking 0x14252e860..0x14252e876.
All-or-nothing: every target byte is checked first and nothing is written unless all match.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard5.lua
  2. add to sider.ini, in the [modules] list:   lua.module = "fl26nullguard5.lua"
     -- after fl26nullguard4.lua if that one is ever enabled, so the trampolines are written
     in a fixed order; the two caves do not overlap either way
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

local patches = {
  {va=0x14252e860, old="0000000000000000000000000000000000000000000000",
   new="4885c90f846f84f9fe83fa6b0f876684f9fee9527ef9fe",
   why="null-guard trampoline: test rcx,rcx; je 0x1414c6cd8; cmp edx,0x6b; ja 0x1414c6cd8; jmp 0x1414c66c9"},
  {va=0x1414c66c0, old="83fa6b0f870f060000", new="e99b81060190909090",
   why="redirect fn 0x1414c66c0 entry (9 bytes: cmp+ja) to the trampoline at 0x14252e860 (jmp rel32 + 4 nop)"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard5", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified. "
                      .. "If site 1 is the mismatch, another module has taken that padding.",
                      bad, n))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.  The trampoline goes first, so the jump target
  -- exists before the jump does.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s -> %s  %s",
                        i, n, p.va, p.old, p.new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard5: null-check at 0x1414c66c0"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard7.lua ====
local part4 = (function()
--[[
fl26caps -- runtime patch applier (nullguard7 set).

Defensive fix, NOT a capacity patch.  Like the other nullguards it installs a code-cave
trampoline rather than resizing a field; every byte below was computed against the exe and
disassembled back before being written here.

Set:     nullguard7
Summary: empty-vector check at 0x14128a3a3, 2 patches (trampoline + site redirect)

The bug: the board meeting at the start of a Master League season looks a club up in a
table of (handle, value) pairs and pre-loads the first pair before checking that the table
has anything in it.

    14128a3a3  mov   rax, qword ptr [rbp - 0x50]   ; begin
    14128a3a7  mov   r8d, esi
    14128a3aa  mov   r9d, dword ptr [rax + 4]      <-- faults when begin is null
    14128a3ae  mov   ebx, dword ptr [rsp + 0x40]
    14128a3b2  mov   r11, qword ptr [rbp - 0x48]   ; end
    14128a3b6  cmp   rax, r11
    14128a3b9  je    0x14128a411                   <-- the empty case the function already has

The emptiness test is two instructions too late.  On 17 September 2026 a 39-league season
died here 28 confirmations into the board meeting, dump FL_2026.exe.3756.dmp: rax = 0, the
access violation reading address 4.  Nothing is corrupt -- the table is simply empty.

The function's own answer for "this club is not in the table" is 0x14128a411, `or edi, -1`,
so the fix takes that branch.  The empty path still loads ebx from [rsp+0x40], which the
code after the loop reads back at 0x14128a427.

Eleven bytes at 0x14128a3a3 (the two moves plus the faulting load) are replaced by a jump
to a trampoline that performs both moves, tests the pointer, and either continues into the
original loop at 0x14128a3ae or jumps to the not-found branch.  Six nops pad the rest; the
bytes left behind are unreachable and deliberately untouched.

The trampoline sits at 0x14252e8a0, in the zero-filled tail of the last page of .trace,
after nullguard2's 20 bytes at 0x14252e880 and well before .rdata begins at 0x14252f000.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard7.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard7.lua"
     -- after fl26nullguard.lua, so the trampolines are written in a fixed order
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

local patches = {
  {va=0x14252e8a0, old="000000000000000000000000000000000000000000000000000000000000",
   new="488b45b0448bc64885c07409448b4804e9f9bad5fe8b5c2440e953bbd5fe",
   why="squad-table null-guard trampoline: mov rax,[rbp-0x50]; mov r8d,esi; test rax,rax; "
    .. "jz empty; mov r9d,[rax+4]; jmp 0x14128a3ae; empty: mov ebx,[rsp+0x40]; jmp 0x14128a411"},
  {va=0x14128a3a3, old="488b45b0448bc6448b4804", new="e9f8442a01909090909090",
   why="redirect the unchecked first-element load at 0x14128a3a3 to the trampoline (jmp rel32 + 6 nop)"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard7", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified. "
                      .. "If site 1 is the mismatch, another module has taken that padding.",
                      bad, n))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.  The trampoline goes first, so the jump target
  -- exists before the jump does.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s -> %s  %s",
                        i, n, p.va, p.old, p.new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard7: empty squad table guarded at 0x14128a3a3"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard8.lua ====
local part5 = (function()
--[[
fl26caps -- runtime patch applier (nullguard8 set).

Defensive fix, NOT a capacity patch.  Like the other nullguards it installs a code-cave
trampoline rather than resizing a field; every byte below was computed against the exe and
disassembled back before being written here.

Set:     nullguard8
Summary: negative-position guard at 0x1413236e1, 2 patches (trampoline + site redirect)

The bug: a league position is used as an array index without being checked.
0x1413235a0 walks the twenty standings entries of a competition looking for a club, and
when it finds one it takes the entry's `+4` field -- the club's position in the table --
and indexes a table with it:

    1413235ca  mov    dword ptr [rbp + 0x77], 3        ; the default
    14132366f  mov    dword ptr [rbp + 0x77], r12d     ; = 0 before the loop
    141323682  <loop over r13d = 0x14 = twenty entries>
    1413236b2  test   ecx, 0xffffc000                  ; packed club id, low 14 bits ignored
    1413236c3  mov    eax, dword ptr [r14 + 4]         ; found: the position field
    1413236c7  mov    dword ptr [rbp + 0x77], eax
    1413236e1  mov    eax, dword ptr [rbp + 0x77]
    1413236e4  sub    ecx, dword ptr [r8 + rax*4]      <-- faults

A standings pair that has never been filled in carries -1 in that field, and -1 is exactly
what the read at +4 returns for a club whose competition has produced no results yet.  On
17 September 2026 a fresh 39-league world died here on day 360 of its first season, fault
0x13236e4: rax = rcx = rdx = 0xffffffff, an access violation reading 0x5428e52dc, which is
0x1428e52e0 + 0xffffffff * 4 -- the element one before the start of the table.

The guard does not invent a position.  It skips the subtraction when the index is negative,
which leaves ecx holding the value it was given three instructions earlier (`mov ecx, edx`
at 0x1413236df), i.e. the same result as subtracting zero: an unranked club contributes no
adjustment.  The code immediately after the site (`cmp edx, 5` / `cmp ecx, edx`) reads both
registers and is unaffected by taking the branch.

Seven bytes at 0x1413236e1 -- the load of the position plus the faulting subtraction -- are
replaced by a jump to a trampoline that does both with a sign test between them.  Two nops
pad the rest.

The trampoline sits at 0x14252e8c0.  .trace holds 0x252d800 bytes of virtual data and so
ends at 0x14252e800; everything from there to where .rdata begins at 0x14252f000 is the
zero-filled tail of the last page.  Reading those addresses out of the exe *file* shows
non-zero bytes, because the file offset runs on into .rdata's raw data -- the running
process is the authority there, and the applier verifies the zeros before writing.
nullguard5, 2 and 7 hold 0x14252e860, 0x14252e880 and 0x14252e8a0; this is the next slot.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard8.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard8.lua"
     -- after fl26nullguard7.lua, so the trampolines are written in a fixed order
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

local patches = {
  {va=0x14252e8c0, old="00000000000000000000000000000000",
   new="8b457785c07c04412b0c80e9184edffe",
   why="standings-position guard trampoline: mov eax,[rbp+0x77]; test eax,eax; "
    .. "jl skip; sub ecx,[r8+rax*4]; skip: jmp 0x1413236e8"},
  {va=0x1413236e1, old="8b4577412b0c80", new="e9dab120019090",
   why="redirect the unchecked position index at 0x1413236e1 to the trampoline (jmp rel32 + 2 nop)"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard8", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified. "
                      .. "If site 1 is the mismatch, another module has taken that padding.",
                      bad, n))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.  The trampoline goes first, so the jump target
  -- exists before the jump does.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s -> %s  %s",
                        i, n, p.va, p.old, p.new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard8: negative standings position guarded at 0x1413236e1"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard9.lua ====
local part6 = (function()
--[[
fl26caps -- runtime patch applier (nullguard9 set).

Defensive fix, NOT a capacity patch.  Like the other nullguards it installs a code-cave
trampoline rather than resizing a field; every byte below was computed against the exe and
disassembled back before being written here.

Set:     nullguard9
Summary: empty-schedule guard at 0x140cd6a18, 2 patches (trampoline + site redirect)

The bug: a lookup that finds nothing is used as if it had found something.
0x140cd69cc builds the name "d_schedule_" and hands it to 0x14150d620, which is expected
to fill two out-parameters: an index at [rsp+0x40] and the list it indexes at [rsp+0x48].
The code checks the function's RETURN value and has its own exit for "not found" --
and then indexes the list anyway, without ever checking the list pointer:

    140cd69cc  lea    rdx, [rip + 0x1a5914d]     ; "d_schedule_"
    140cd69f0  call   0x14150d620                ; fills [rsp+0x40] and [rsp+0x48]
    140cd6a07  call   0x140e4cd10
    140cd6a0f  test   rax, rax
    140cd6a12  je     0x140cd6ead                ; the game's own "nothing here" path
    140cd6a18  mov    edx, dword ptr [rsp + 0x40]    ; the index  -- 0
    140cd6a1c  mov    rcx, qword ptr [rsp + 0x48]    ; the list   -- NULL
    140cd6a21  movzx  edx, word ptr [rcx + rdx*4]    <-- faults

On 22 September 2026 a season created from the Master League menu died here during the
board meeting, fault offset 0xcd6a21: rcx = rdx = 0, an access violation reading address
zero.  The world had no schedule entry under that name, so the lookup returned empty.

The guard invents nothing.  When the list pointer is null it takes the branch the game
already has for this case, 0x140cd6ead -- the same place the function goes when the
preceding lookup comes back empty.  When the pointer is real the original three
instructions run unchanged.

Thirteen bytes at 0x140cd6a18 -- the two loads plus the faulting index -- are replaced by
a jump to a trampoline that does all three with a null test between them.  Eight nops pad
the rest.

The trampoline sits at 0x14252e8e0.  .trace holds 0x252d800 bytes of virtual data and so
ends at 0x14252e800; everything from there to where .rdata begins at 0x14252f000 is the
zero-filled tail of the last page.  Reading those addresses out of the exe *file* shows
non-zero bytes, because the file offset runs on into .rdata's raw data -- the running
process is the authority there, and the applier verifies the zeros before writing.
nullguard5, 2, 7 and 8 hold 0x14252e860 .. 0x14252e8c0; this is the next slot.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard9.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard9.lua"
     -- after fl26nullguard8.lua, so the trampolines are written in a fixed order
  3. start the game and read sider.log

FL 2027 (09.11.): its limits set widens the match id (fl26caps.fl27, M4) and has already written
mov edx, dword ptr [rcx+rdx*4] + nop (8b149190) over the movzx at 0x140cd6a21 when this runs. The
guard is the same there: the trampoline then does the widened read, four bytes for four, so both
jumps keep their offsets. Without it the guard refused those bytes and Mod Studio's Home said
"NOT READY" in every FL27 game.

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

local patches = {
  {va=0x14252e8e0,
   old="0000000000000000000000000000000000000000000000000000000000000000",
   new="8b542440488b4c24484885c974090fb71491e92e817afee9b1857afe00000000",
   why="empty-schedule guard trampoline: mov edx,[rsp+0x40]; mov rcx,[rsp+0x48]; "
    .. "test rcx,rcx; je out; movzx edx,word [rcx+rdx*4]; jmp 0x140cd6a25; "
    .. "out: jmp 0x140cd6ead"},
  {va=0x140cd6a18, old="8b542440488b4c24480fb71491",
   new="e9c37e85019090909090909090",
   why="redirect the unchecked schedule read at 0x140cd6a18 to the trampoline "
    .. "(jmp rel32 + 8 nop)"},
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

-- FL 2027: the limits set (fl26caps.fl27, loaded before us) has widened the read to a u32 one
local WIDE_SITE = "8b542440488b4c24488b149190"
local WIDE_TRAMP = "8b542440488b4c24484885c974098b149190e92e817afee9b1857afe00000000"

function m.init(ctx)
  -- this game's two sites, chosen for this init only: the list above is not changed, so an init
  -- again in the same Lua state starts from it again instead of from the last init's choice
  -- (Football4Life, 24.11.2026: after an init that took the u32 layout and was refused, one on
  -- the u16 layout refused bytes that were right). The bytes chosen are the same as before.
  local patches = { patches[1], patches[2] }
  local n = #patches
  if memory.read(patches[2].va, #WIDE_SITE / 2) == unhex(WIDE_SITE) then
    local t, s = patches[1], patches[2]
    patches[1] = { va = t.va, old = t.old, new = WIDE_TRAMP, why = (t.why:gsub("movzx edx,word", "mov edx,dword")) }
    patches[2] = { va = s.va, old = WIDE_SITE, new = s.new, why = s.why }
    log("fl26caps: nullguard9: the match id read is already u32 (FL 2027 limits), guarding that one")
  end
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard9", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified. "
                      .. "If site 1 is the mismatch, another module has taken that padding.",
                      bad, n))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.  The trampoline goes first, so the jump target
  -- exists before the jump does.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s -> %s  %s",
                        i, n, p.va, p.old, p.new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard9: empty schedule list guarded at 0x140cd6a18"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard10.lua ====
local part7 = (function()
--[[
fl26caps -- runtime patch applier (nullguard10 set).

Defensive fix, NOT a capacity patch.  Two jumps get a new target; no trampoline, no spare
code bytes used.

Set:     nullguard10
Summary: endless league-link walk in 0x140caee00 stopped, 2 patches (two jmp targets)

The bug: a loop that never ends.  0x140caee00 goes over every regulation and, for each one,
walks a chain of linked leagues.  It starts from the league named by +0x78 of the record;
when that is 0xffff it starts from +0x7c instead (the league above).  It then follows +0x78
from league to league.  The walk is meant to stop at 0xffff, but the test for 0xffff sits at
the head of the loop, 0x140cafad0, which is also the place that falls back to +0x7c:

    140cafad0  cmp    bx, ax                    ; next league == 0xffff ?
    140cafad3  jne    0x140cafae9
    140cafad5  movzx  ebx, word ptr [r12 + 0x7c]  ; yes: take the league above ... again
    140cafae0  cmp    bx, ax
    140cafae3  je     0x140cafdb1               ; only a missing league above ends it

So for a league whose +0x78 is 0xffff and whose +0x7c is set (a second division pointing
at the first), the walk goes: league above, its +0x78 is 0xffff, back to the league above,
and so on forever.  Two of the three ways back to the head do this:

    140cafc35  jmp 0x140cafac0      ; after "movzx ebx, word [rax+0x78]"
    140cafdac  jmp 0x140cafac5      ; after "movzx ebx, word [rsi+0x78]" and a free

The third, 0x140cafc5f .. 0x140cafc76, already does the right thing: it stores the next
league, ends the walk on 0xffff (je 0x140cafdb1) and only otherwise goes back to 0x140cafad0.
Only a finished competition leads there, so the walk ends as long as the league above has
finished its season.

The two loops differ in what they cost.  One turn of the second one pushes a 32-byte entry
plus a copy of the league's date list into a vector.  On 30 September 2026 a Korea career
(K League 2 pointing up at K League 1, February-December seasons) died on day 30 of its
second year, while the Europa League play-off was being drawn: an out-of-memory write inside
the 12-byte copy 0x140affed0, fault offset 0xaffe1b.  Loading the save from day 356 and
playing on repeated it -- the game grew from 3.4 to more than 8 GB in under a minute on the
same day.  RIP samples during the growth sit in the "is this
competition finished" check 0x14151c300 / 0x14150b860, the regulation lookup 0x1414bb000 and
that copy.  Day 30 of the first year, before any European draw, was fine.

The fix sends both jumps to the existing correct tail instead of the loop head:

    140cafc35  jmp 0x140cafc63      ; store bx; 0xffff -> end; else jmp 0x140cafad0
    140cafdac  jmp 0x140cafc68      ; (bx is stored already)   same test

rbx is callee-saved, so bx survives the free before 0x140cafdac.  Leagues linked by +0x78
(2 -> 3 -> 4 in England) are walked exactly as before; only the step back to +0x7c after
the end of a chain is gone.  The first step from +0x7c (at the start of a walk) is kept.

Verified 2026-09-30 on the same save: with this module day 30 passed at 3.3 GB with no growth,
and on day 41 both Korean leagues joined their new season (33 and 18 matchdays placed).

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard10.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard10.lua"
     -- after fl26nullguard9.lua
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

local patches = {
  {va=0x140cafc35, old="e986feffff", new="e929000000",
   why="league-link walk, plain step: jmp 0x140cafac0 -> jmp 0x140cafc63 (0xffff ends the walk)"},
  {va=0x140cafdac, old="e914fdffff", new="e9b7feffff",
   why="league-link walk, dated step: jmp 0x140cafac5 -> jmp 0x140cafc68 (0xffff ends the walk)"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard10", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified. "
                      .. "If site 1 is the mismatch, another module has taken that padding.",
                      bad, n))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s -> %s  %s",
                        i, n, p.va, p.old, p.new, p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard10: league-link walk ends at the last league (0x140cafc35, 0x140cafdac)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard11.lua ====
local part8 = (function()
--[[
fl26caps -- runtime patch applier (nullguard11 set).

Defensive fix, NOT a capacity patch.  One block of code is rewritten in place; no
trampoline, no cave, no spare bytes anywhere else.

Set:     nullguard11
Summary: a squad entry whose player no longer exists is skipped when a new Master League
         is set up, instead of crashing the game (1 patch, 67 bytes at 0x140f3258e)

The bug.  0x140f32470 runs once when a new Master League is created.  It walks every team of
the Edit block (count at +0xd0bcec, 1,939 on 14.10.2026), fetches the team's squad list with
0x140f2b670 (32-byte records, the player handle in the first qword, flags in the dword at
+0x1c), looks each player up with 0x1414bc9a0(edit block, handle) and sets captain / kicker
bits in the player record at +0x148 according to the flags:

    140f32589  call   0x1414bc9a0            ; rax = player record, or 0 when he is not there
    140f3258e  movups xmm0, [rsp+0x20]       ; the record's second half
    140f32593  psrldq xmm0, 0xc
    140f32598  movd   ecx, xmm0              ; ecx = flags (record +0x1c)
    140f3259c  test   ecx, 0xd0
    140f325a2  jbe    0x140f325ae
    140f325a4  or     dword [rax+0x148], 0x20000   <-- writes through rax, never checked
    ...        two more "test / jbe / or dword [rax+0x148], 0x40000"
    140f325d1  add    rbx, 0x20              ; next record

The lookup returns 0 when the handle names a player who is not in Player.bin, and the
first "or" then writes to address 0x148: access violation at 0x140f325a4.  Seen four times on
14.10.2026 (four crash dumps): team index 11 (Aston Villa, team 107), player
213663 -- a player the previous world had and the rebuilt one numbers differently.  The
squad list that still names him is not in the world's tables (all seven, scanned) but in
the game's own saved state, so a player who installs a rebuilt world over an older one
hits it the moment he starts a Master League; the crash in #beta-chat (Tysonche35) is the
same.  The other two writes at 0x140f325b3 / 0x140f325c7 go through the same rax.

The fix rewrites the 67 bytes 0x140f3258e..0x140f325d1 so that the flags are read straight
from the stack (the dword at [rsp+0x2c] is exactly what psrldq/movd produced) and a null
rax skips the whole record:

    140f3258e  mov    ecx, [rsp+0x2c]
    140f32592  test   rax, rax
    140f32595  je     0x140f325d1             ; no such player: next record
    140f32597  test   cl, 0xd0  / je          ; the three flag tests as before
    140f3259c  or     dword [rax+0x148], 0x20000
    140f325a6  test   cl, 0x50  / je
    140f325ab  or     dword [rax+0x148], 0x40000
    140f325b5  test   cl, 0x20  / je ; test cl, 8 / je
    140f325bf  or     dword [rax+0x148], 0x40000
    140f325c9  8 x nop

"jbe" after "test" is "je" (test clears CF), and "test ecx, 0xd0" only looks at the low
byte, so "test cl, 0xd0" is the same test.  xmm0 is not used after this block (the loop head
reloads it), ecx and rdx are rewritten at the next iteration.  Nothing else changes: a team
whose players all exist gets exactly the bits it got before.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard11.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard11.lua"
     -- after fl26nullguard10.lua (or let fl26guards.lua carry it)
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

local patches = {
  {va=0x140f3258e,
   old="0f10442420660f73d80c660f7ec1f7c1d0000000760a81884801000000000200f6c150760a81884801000000000400f6c120760ff6c108760a81884801000000000400",
   new="8b4c242c4885c0743af6c1d0740a81884801000000000200f6c150740a81884801000000000400f6c1207417f6c1087412818848010000000004009090909090909090",
   why="new Master League squad flags: skip a record whose player lookup returned 0 (was: or dword [rax+0x148] with rax=0)"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard11", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s  %s", i, n, p.va, "rewritten", p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard11: a missing player is skipped at Master League setup (0x140f3258e)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard12.lua ====
local part9 = (function()
--[[
fl26caps -- runtime patch applier (nullguard12 set).

Defensive fix, NOT a capacity patch.  One block of code is rewritten in place; no
trampoline, no cave, no spare bytes anywhere else.

Set:     nullguard12
Summary: a squad entry whose player no longer exists is skipped when the game adds to a 7-bit
         value of every player of a team during a Master League season, instead of crashing
         the game (1 patch, 72 bytes at 0x141321d00)

The bug.  A loop in the Master League calendar code walks the players of a team (count in the
low 7 bits of the word at team+0x426, 8-byte player handles from team+0x14c), looks each one
up with 0x1414bc9a0 -- the same lookup as nullguard11 -- and adds a signed amount (edi) to a
7-bit field of the player record, bits 18..24 of the dword at +0x13c, kept within 0..100:

    141321cf8  mov    rcx, rsi
    141321cfb  call   0x1414bc9a0            ; rax = player record, or 0 when he is not there
    141321d00  mov    ecx, [rax+0x13c]       <-- reads through rax, never checked
    141321d06  ...    field + edi, below 0 -> 0, 100 or more -> 100, else as it is
    141321d2d  mov    [rax+0x13c], ecx  (or edx at 141321d42)
    141321d48  inc    ebx                    ; next player

The lookup returns 0 when the handle names a player who is not in Player.bin: access violation
at 0x141321d00.  Seen 22.10.2026, twice in two new careers on one world (FK Banga, Lithuania;
day 301 of the first, day 75 of the second), with an Edit Data file saved on an older build of
that world in the save folder.  nullguard11 lets the career start past such a squad entry;
the entry is still in the squad, and this loop met it in the season.

The fix rewrites the 72 bytes 0x141321d00..0x141321d48 with the same arithmetic in one path
and a null check in front:

    141321d00  test   rax, rax
    141321d03  je     0x141321d48             ; no such player: next one
    141321d05  mov    ecx, [rax+0x13c]
    141321d0b  mov    edx, ecx / shr edx, 18 / and edx, 0x7f / add edx, edi
    141321d15  jns    +2 ; xor edx, edx       ; below 0 -> 0
    141321d19  cmp    edx, 100 ; jb +5 ; mov edx, 100
    141321d23  and    ecx, 0xfe03ffff ; shl edx, 18 ; or ecx, edx
    141321d2e  mov    [rax+0x13c], ecx
    141321d34  jmp    0x141321d48 ; 18 x nop

The three paths of the original (below 0: field cleared; 100 or more: and 0xff93ffff / or
0x1900000; else the field replaced) all come to "field = clamp(field + edi, 0, 100)", and the
new block gives the same dword for all of them (checked over 200,000 random dwords and amounts).
Nothing outside the block jumps into it; ecx and edx are written before they are read at the
loop head, as before.  A team whose players all exist gets exactly what it got before.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard12.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard12.lua"
     -- after fl26nullguard11.lua (or let fl26guards.lua carry it)
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

local patches = {
  {va=0x141321d00,
   old="8b883c0100008bd1c1ea1283e27f03d7790881e1ffff03feeb1383fa647d02761481e1ffff93ff81c90000900189883c010000eb13c1e21233d181e20000fc0133d189903c010000",
   new="4885c074438b883c01000089cac1ea1283e27f01fa790231d283fa647205ba6400000081e1ffff03fec1e21209d189883c010000eb12909090909090909090909090909090909090",
   why="team players' 7-bit value at +0x13c: skip a squad entry whose player lookup returned 0 (was: read [rax+0x13c] with rax=0)"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard12", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s  %s", i, n, p.va, "rewritten", p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard12: a missing player is skipped when a team's players are updated (0x141321d00)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard13.lua ====
local part10 = (function()
--[[
fl26caps -- runtime patch applier (nullguard13 set).

Defensive fix, NOT a capacity patch.  One block of code is rewritten in place and one jump is
pointed at its new start; no trampoline, no cave, no spare bytes anywhere else.

Set:     nullguard13
Summary: the pick of the clubs of the game's pre-season friendly cup (reg 106) stops when its
         list of candidates runs out, instead of reading below the list and crashing the game
         (2 patches, 55 bytes at 0x14135a379 and the loop's jump at 0x14135a404)

The bug.  Late in December the Master League picks the clubs of next year's pre-season friendly
cup.  0x1413598c0 finds regulation 0x6a (106, "Pre-season friendly Cup", 4 clubs), reads how many
clubs it takes (the low 7 bits at +0x30c) and has 0x141359a60 fill a list with them.  That
function gathers a list of candidates and then takes them from its end until the cup is full:

    14135a379  mov    rax, [rbp-0x39]        ; the candidates' end
    14135a380  add    rax, -4                <-- never compared with their start
    14135a384  mov    edx, [rax]             ; the next candidate
    ...                                      ; already picked? skipped; else pushed
    14135a3f0  mov    [rbp-0x39], rax
    14135a401  cmp    rcx, rbx               ; picked < wanted
    14135a404  jb     0x14135a380

With fewer different candidates than places the loop goes on below the list's start: with no
candidate at all it reads address -4 -- access violation at 0x14135a384.  Seen 24.10.2026 in a
loaded World Modpack career (Sporting FC, Costa Rica, after a sacking at the end of the first
season), three times out of three from the same save, on day 346-348, with the 0.2.5 beta's
module and with the 0.2.5 one alike.

The game already knows what to do with too few: back in 0x1413598c0 a list shorter than the cup
is topped up by 0x1413624c0, and if it is still short the cup is left alone (the function returns
0).  Only the loop never stopped.  The fix gives it the missing test at its head:

    14135a379  mov    rax, [rbp-0x39]
    14135a37d  cmp    rax, [rbp-0x41]        ; the candidates' start
    14135a381  jbe    0x14135a40a            ; none left: out of the loop, as when the cup is full
    14135a387  add    rax, -4
    14135a38b  mov    edx, [rax]             ; ... the rest as it was, 7 bytes on
    14135a3a8  8-byte nop                    ; was 15 bytes of nops aligning 0x14135a3b0
    14135a404  jb     0x14135a37d            ; the loop comes back to the test

0x14135a40a frees the candidate list as before.  Nothing else jumps into the block (checked over
the whole function, 0x141359a60..0x14135a47f).  With enough candidates the clubs picked are the
same, in the same order, and the list's end is left where it was: the block was run in an
emulator against the original over 12,000 random lists of candidates (with duplicates, and with
clubs already picked); with too few, the original crashed and the new block stopped.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard13.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard13.lua"
     -- after fl26nullguard12.lua (or let fl26guards.lua carry it)
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes.
--]]

local m = {}

local patches = {
  {va=0x14135a379,
   old="488b45c70f1f004883c0fc8b108955bb498b4c24084d8b0c244c3bc97445448bda4181e3ff3f00000f1f40006666660f1f840000000000",
   new="488b45c7483b45bf0f86830000004883c0fc8b108955bb498b4c24084d8b0c244c3bc9743e448bda4181e3ff3f00000f1f840000000000",
   why="pre-season friendly cup's pick: stop when the candidates run out (was: read below their start)"},
  {va=0x14135a404,
   old="0f8276ffffff",
   new="0f8273ffffff",
   why="the pick's loop comes back to the new test at 0x14135a37d"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard13", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s  %s", i, n, p.va, "rewritten", p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard13: the pre-season friendly cup's pick stops when its candidates run out (0x14135a379)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard14.lua ====
local part11 = (function()
--[[
fl26caps -- runtime patch applier (nullguard14 set).

Defensive fix, NOT a capacity patch.  One block of code is rewritten in place; no trampoline, no
cave, no spare bytes anywhere else.  FL26 and FL 2027 have the same bytes at the same address.

Set:     nullguard14
Summary: a cup's bracket screen with a field it has no bye layout for (17, 19, 21-23, 25-27, 29,
         31 clubs, or 0/1) hides the empty places at the end instead of reading a NULL table and
         crashing the game (1 patch, 73 bytes at 0x140b344b8)

The bug.  The knockout bracket screen of a cup (Database -> Competition Info -> the cup ->
Fixtures, and the cup's page the game opens after the user's match of a round) puts the cup's
clubs on 32 places.  0x140b344a0 hides the places nobody plays on (the byes): it asks
0x140b33340 for the list of the 32 - n places to hide, n being the cup's club count (+0x30a of
its regulation, copied to +0x94 of the screen):

    140b344b3  call   0x140b33340            ; bye places for n clubs
    140b344b8  mov    rbx, rax               ; NULL unless n is 2-16, 18, 20, 24, 28 or 30
    ...                                      ; the 32 places shown (+0x99..+0xb8 = 1)
    140b344e7  cmp    ecx, 0x20 / je out     ; 32: no byes
    140b344ec  mov    eax, 0x20 / sub eax, ecx / je out
    140b344ff  mov    edi, eax               ; 32 - n places to hide
    140b34501  mov    eax, [rbx]             <-- NULL: access violation

For any other field the list is NULL and the screen crashes the game at 0x140b34501 (above 32 the
count goes negative and it reads NULL as well).  The game fills a country's cup from its leagues
when the season is built, so a top league that ships with fewer clubs than its cup's bracket
gives the cup a field like that: B475 (edln 16.11.2026, FL 2027, Worldpack r12, Boca Juniors):
the world's Liga Profesional (30) has 26 clubs, the Copa Argentina (59) was filled with them,
and the page the game opens after Boca's first-round match of it crashed at 0x140b34501
(Application Error, FL_2027.exe offset 0xb34501), with and without the tester's other modules.
B278 (29.10.) was the same screen; fl26chain only cuts the cups of a world's chained leagues to a
field the screen draws, and a shipped cup like this one is not one of them.

The fix.  The same block, packed tighter (rep stosb for the 32 shown places), keeps every
supported field exactly as it was and gives the others the places from n to 31 to hide: a
0..31 table of dwords the exe already has in .rdata at 0x14260ce80, read from its n-th entry.
So the screen shows the cup's n clubs on the first n places, in the order the game pairs them
for the first round (1 v 2, 3 v 4 ...), and hides the rest -- the places the screen's other
functions walk (0x140b33480 maps a place to a club past the hidden ones, 0x140b34f20 fills the
shown ones) then never ask for a club past the n it has.  A field of 32 or more hides nothing
and returns, as 32 always did:

    140b344b8  mov    [rsp+0x30], rbp        ; saved first now (restored at 0x140b34552)
    140b344bd  mov    [rsp+0x38], rdi
    140b344c2  mov    rbx, rax               ; the game's bye places, or NULL
    140b344c5  lea    rdi, [rsi+0x99]
    140b344cc  mov    ecx, 0x20
    140b344d1  mov    al, 1
    140b344d3  rep stosb                     ; the 32 places shown, as the four stores did
    140b344d5  mov    ecx, [rsi+0x94]        ; n
    140b344db  test   rbx, rbx
    140b344de  jne    0x140b344eb            ; a field the game has a layout for: as before
    140b344e0  lea    rbx, [rip+0x1ad8999]   ; 0x14260ce80: dwords 0, 1, 2 ... 31
    140b344e7  lea    rbx, [rbx+rcx*4]       ; from n: places n..31 hidden
    140b344eb  mov    eax, 0x20
    140b344f0  sub    eax, ecx
    140b344f2  jbe    0x140b34552            ; n >= 32: nothing to hide (rdi/rbp restored there)
    140b344f4  mov    edi, eax
    140b344f6  11 bytes of nop               ; then the game's loop at 0x140b34501 as it was

Nothing else jumps into the block (checked over the function 0x140b344a0..0x140b34566 and every
rel32 jump and call of the exe).  Checked offline (tools/native/test_nullguard14.py): the
function run in an emulator from both exes, original and patched, for every n from 0 to 127 --
the same places shown and the same places hidden for every field the game has a layout for, the
original crashing at 0x140b34501 for the others and the patched one hiding n..31 (nothing past
31), callee-saved registers and the stack as they were.

What it does not do: a cup of 26 still plays as the game makes it (13 first-round ties).  The
field itself is the world's: a top league with fewer clubs than its cup's bracket.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard14.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard14.lua"
     -- after fl26nullguard13.lua (or let fl26guards.lua carry it)
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes, and the table it points at.
--]]

local m = {}

local patches = {
  {va=0x140b344b8,
   old="488bd848b8010101010101010148898699000000488986a1000000488986a9000000488986b10000008b8e9400000083f9207470b8200000002bc1746748896c243048897c24388bf8",
   new="48896c243048897c2438488bd8488dbe99000000b920000000b001f3aa8b8e940000004885db750b488d1d9989ad01488d1c8bb8200000002bc1765e8bf80f1f8400000000000f1f00",
   why="cup bracket screen: a field with no bye layout hides places n..31 (was: read a NULL table at 0x140b34501)"},
}

-- the exe's own dwords 0..31 the new block reads its places from (checked, never written)
local TABLE_VA = 0x14260ce80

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

local function seq32()
  local out = {}
  for i = 0, 31 do
    out[#out + 1] = string.format("%02x000000", i)
  end
  return table.concat(out)
end

function m.init(ctx)
  local n = #patches
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard14", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  local tab = memory.read(TABLE_VA, 128)
  if tab ~= unhex(seq32()) then
    log(string.format("fl26caps: MISMATCH at 0x%x: the table of places 0..31 is not there (found %s...)",
                      TABLE_VA, tohex(tab and string.sub(tab, 1, 16))))
    bad = bad + 1
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n + 1))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s  %s", i, n, p.va, "rewritten", p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard14: a cup's bracket screen draws a field it has no bye layout for (0x140b344b8)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard15.lua ====
local part12 = (function()
--[[
fl26caps -- runtime patch applier (nullguard15 set).

Defensive fix, NOT a capacity patch.  13 bytes are rewritten in place; no trampoline, no cave.

Set:     nullguard15
Summary: the players' value map's lookup (std::map::at, 0x140f59f40) gives 0 for a player key it
         does not hold, instead of throwing std::out_of_range, which nothing catches on the game's
         worker thread (abort -> __fastfail 7 -> c0000409 in msvcp140) (1 patch, 13 bytes at
         0x140f59fb5)

The bug.  B491 (vanni11 17.11.2026, FL 2027 1.1, Become a Legend, an edited Europack world, run
again without his other Lua modules): season 2, the step from 1.7. to 2.7. after
CmnUpdateSeasonEnd ends the game with c0000409.  The dump's C++ exception is std::out_of_range
("invalid map key") thrown on the game's worker thread, and the real unwind (from the exception
CONTEXT, no fl26 module on it) is:

    0x1413007d0  the day loop
    0x140f67630 -> 0x140f2e190 -> 0x140f28240   season update, its handler list
    0x140f9ad40 -> 0x140f9ac70 -> 0x140fb4c00   handlers of a group
    0x140fb4790  a season-end handler, only when mode 3 is on and mode 5 off (0x141576a20) and
                 the team's +0x63c & 0x6000000 == 0x2000000: for the 32-byte entries of a team
                 list (byte +0x18 <= 0x1b) it keeps the player with the highest value, starting
                 from the "none" key 0x14351ae30 with 0
    0x140f56320  the value of a player key {u16 index, u32 id}: the map at +0x78 of the
                 object's +0x140, else +0x148, else +0xa0
    0x140f59f40  std::map<key, u32>::at  -> 0x140f59fb5: _Xout_of_range("invalid map key")

A team-list entry whose key is not in the map (a player gone at the season end, an empty slot --
the "none" key {0xffff, 0} is never in it, ids start above 0 -- or a key whose index word no longer
matches) throws, and the game has no handler for it.  ML does not run this handler.

The fix.  The throw path of 0x140f59f40 returns a pointer to a dword 0 instead (the first entry of
the exe's .rdata table of dwords 0..31 at 0x14260ce80, the one nullguard14 reads too):

    140f59fb5  lea    rax, [rip+0x16b2ec4]   ; 0x14260ce80: dword 0
    140f59fbc  add    rsp, 0x28              ; the function's own frame
    140f59fc0  ret
    140f59fc1  int3

0x140f59f40 has one caller (0x140f56320, which reads the dword and returns it), and that has two:
the handler above (value 0 never beats its start of 0, so a missing player is skipped and an all-
missing list keeps the "none" key, as an empty list does) and 0x140ee7060, which itself gives 0
for the "none" key.  So 0 is the game's own "no player" value at both.  Nothing jumps into the
rewritten bytes but the function's own two branches to 0x140f59fb5.  Checked offline
(tools/native/test_nullguard15.py): 0x140f56320 run in an emulator from the exe, original and
patched, over a map built in memory: every key it holds gives the same value in both, a missing
key (and the "none" key) makes the original reach the throw and the patched one give 0, stack
and callee-saved registers as they were.

What it does not do: it does not put the missing player back in the map.  Whatever made the key
go missing (see B491 in the notes) is not fixed here; only the season end no longer dies of it.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard15.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard15.lua"
  3. start the game and read sider.log

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes, and the dword it points at.
--]]

local m = {}

local patches = {
  {va=0x140f59fb5,
   old="488d0de4f87301ff156e5a5d01",
   new="488d05c42e6b014883c428c3cc",
   why="players' value map lookup: a missing player key gives 0 (was: std::out_of_range, uncaught -> c0000409)"},
}

-- the dword 0 the patched path returns a pointer to (exe .rdata, read only)
local ZERO_VA = 0x14260ce80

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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard15", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  local zero = memory.read(ZERO_VA, 4)
  if zero ~= unhex("00000000") then
    log(string.format("fl26caps: MISMATCH at 0x%x: no dword 0 there (found %s)", ZERO_VA, tohex(zero)))
    bad = bad + 1
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n + 1))
    return
  end

  -- pass 2: write, then read back, because a write into the code section can silently fail
  -- if the page is not writable for us.
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s  %s", i, n, p.va, "rewritten", p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard15: a player key missing from the players' value map gives 0 (0x140f59fb5)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard16.lua ====
local part13 = (function()
--[[
fl26caps -- runtime patch applier (nullguard16 set).

Defensive fix, NOT a capacity patch.  5 bytes rewritten in place, a 38-byte stub on a page this
module allocates at 0x164400000.

Set:     nullguard16
Summary: the day's match loop (0x141333b49..0x141333d7f) no longer simulates a fixture one of whose
         sides is still "to be decided" (team key 0xffffffff): it goes the way the game already
         sends a match it does not play (1 patch at 0x141333ce3 + the stub)

The bug.  FL Testovi 22./23.11.2026, FL 2027 1.1, GigaPack 1.0, Become a Legend with Curico Unido
(Primera B de Chile, cup=68 cupall=1: the game's Copa Chile with the league's clubs in it): on
2.9.2026 Advance ends the game with c0000005 at FL_2027.exe+0x1333485 (dump
FL_2027.exe.21936.dmp, thread 7392).  The stack:

    0x141333b49  the day's match loop: for each of the day's matches
    0x141332dd0  simulate a computer match (0x141331d60 the other branch)
    0x141332f90  build a side's list of scorers' candidates from its line-up (12-byte entries)
    0x141333420  with dl=1 reads five entries of that list without looking whether it has any

The match being simulated (id 68412, Copa Chile round 0x33, 2.9.2026) had home 0xffffffff: the
winner of the tie Curico Unido -- the user's club -- played on 18. and 25.2. (1-0, then 1-0 and
0-2 in extra time) was never written into the next round.  Its round-2 tie (68396/68397, 22.4. and
6.5., against Union Espanola) was left unplayed by the game itself, and the September tie the
winner of that goes to was then simulated with an empty side: no line-up, an empty list, the
null read.  Of the 65464 fixtures in the save that is the only past one with a side still open.

Why April passed and September did not.  The loop asks 0x1414e18f0 for each side's controller
byte (+0x41d of the team; 0xff = the computer).  For a key it cannot find -- 0xffffffff -- it
answers 0, so the loop takes the match for one with a human side and leaves it unplayed, but only
while the byte at +0x17893fc of the game block (lower tail +0x4255b7c with fl26caps) is 0.  When
that byte is set, the match goes to the simulation, empty side and all.

The fix.  The loop's last test before the simulation,

    141333ce3  test sil, sil        ; sil set: leave the match unplayed
    141333ce6  jne  0x141333d4e

becomes a jmp to the stub, which makes the same test and also leaves the match unplayed when
either side's key (match record +0x14 home, +0x18 away) is 0xffffffff, counting those in the
dword at 0x164400040:

    164400000  test sil, sil
    164400003  jne  0x141333d4e                 ; as before
    164400009  cmp  dword [rbx+0x14], -1
    16440000d  je   0x16440001a
    16440000f  cmp  dword [rbx+0x18], -1
    164400013  je   0x16440001a
    164400015  jmp  0x141333ce8                 ; both sides known: simulate, as before
    16440001a  lock inc dword [0x164400040]     ; a side to be decided
    164400021  jmp  0x141333d4e                 ; left unplayed, the April way

0x141333d4e is the loop's own "next match" path, the one a played match (bit 30 of +4) and the
sil case take.  rbx is the match record there (0x1414bc990's answer, read at 0x141333cd9).  The
fixture stays unplayed, as the round-2 one did; nothing of the bracket is invented.

What it does not do: it does not find the user's tie's winner.  Why the result of the user's tie
was not carried into the next round (the user's club, ids past 65535, extra time) is still open
(B513 in the notes); only the crash is fixed here.

Checked offline (tools/native/test_nullguard16.py): the stub run in an emulator (unicorn) from the
bytes below with both sides known, sil set, home or away 0xffffffff, and the site's old bytes and
its only users checked against the exe.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard16.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard16.lua"
  3. start the game and read sider.log
Mod Studio ships it inside fl26guards.lua.  Needs luajit.ext.enabled = 1 (the page).

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes before it writes anything.
--]]

local m = {}

local PAGE = 0x164400000

local patches = {
  {va=0x164400000,
   old="0000000000000000000000000000000000000000000000000000000000000000000000000000",
   new="4084f60f85453df3dc837b14ff740b837b18ff7405e9ce3cf3dcf0ff051f000000e9283df3dc",
   why="stub: the loop's own sil test, then a side 0xffffffff -> unplayed (counted at 0x164400040)"},
  {va=0x141333ce3,
   old="4084f67566",
   new="e918c30c23",
   why="day's match loop 0x141333b49: the last test before the simulation -> the stub at 0x164400000"},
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

local function reserve(page)
  if ffi == nil then
    log("fl26caps: nullguard16: global ffi is nil -- set luajit.ext.enabled = 1 in sider.ini")
    return false
  end
  if not m.cdef then
    -- a name of our own: another module may already have declared VirtualAlloc
    ffi.cdef([[ void* fl26ng16_VirtualAlloc(void*, size_t, uint32_t, uint32_t) asm("VirtualAlloc"); ]])
    m.cdef = true
  end
  local function try(kind)
    local p = ffi.C.fl26ng16_VirtualAlloc(ffi.cast("void*", page), 0x1000, kind, 0x40)
    return p ~= nil and tonumber(ffi.cast("uint64_t", p)) or 0
  end
  local got = try(0x3000)
  if got ~= page then got = try(0x1000) end
  if got ~= page then
    log(string.format("fl26caps: nullguard16: could not get the page at 0x%x (got 0x%x)", page, got))
    return false
  end
  return true
end

function m.init(ctx)
  local n = #patches
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard16", n))
  if not reserve(PAGE) then
    log("fl26caps: ABORTED before verifying. Nothing was written; the game is unmodified.")
    return
  end

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n))
    return
  end

  -- pass 2: write (the stub first, so the jmp never points at an empty page), then read back
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s  %s", i, n, p.va, "rewritten", p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
      break
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard16: a match with a side still to be decided is left unplayed, not simulated (0x141333ce3)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard17.lua ====
local part14 = (function()
--[[
fl26caps -- runtime patch applier (nullguard17 set).

Defensive fix, NOT a capacity patch.  5 bytes rewritten in place, a 24-byte stub on a page this
module allocates at 0x164500000.

Set:     nullguard17
Summary: a new Master League with "ML Players" no longer picks a random player from an empty list
         of the user's club (0x14132a8c6): with nothing to pick it goes the way Real Players goes
         (1 patch at 0x14132a8c6 + the stub)

The bug.  B531 (yongmiss 27.11.2026, FL 2027 1.2, GigaPack): Master League > new career > Choose
Squad Type = ML Players > any club > OK ends the game with c0000005 at FL_2027.exe+0x132a8fe.
0x141329ef0 (called only while a career is created, from 0x1412695b0) takes, for the user's club
when the byte at +0x17893f4 of the game block is 0 (ML Players), the club's players whose +0x150
is 0 into a list and then lowers attribute 0x2d of randomly picked ones:

    14132a8c6  xor  ebx, ebx
    14132a8c8  sub  r12, r13          ; r13 the list's first entry, r12 its end
    14132a8cb  sar  r12, 3            ; the number of entries
    14132a8d0  ...  0x1415149e0       ; a random index below that number (0 for an empty list)
    14132a8fe  mov  rcx, [r13+rdi*8]  ; read before the loop's bound is tested

The loop body runs before its bound is tested, so an empty list is read at [null]. The full dumps
of the rig (01.12., k050j/B531) show the user's club with no players at all: the Master League's
default players never reached it (fl26clubs answered slot 72, the ML Default clubs, with a league
of ours; fixed there). This guard is the second line: whatever leaves the list empty, the game
does not crash on it.

The fix.  The first 5 bytes become a jmp to the stub, which does what they did and leaves the block
when the list is empty, counting that in the dword at 0x164500040:

    164500000  xor  ebx, ebx
    164500002  sub  r12, r13
    164500005  je   0x16450000c              ; empty: nothing to pick
    164500007  jmp  0x14132a8cb             ; as before
    16450000c  lock inc dword [0x164500040]
    164500013  jmp  0x14132a995             ; the path Real Players (the byte at +0x17893f4) takes

0x14132a995 is where the jne at 0x14132a8c0 sends Real Players and where the loop goes when it is
done; it clears the list itself.  An empty list only skips the lowering of attribute 0x2d, which
had no player to act on anyway.

Checked offline (tools/native/test_nullguard17.py): the stub run in an emulator (unicorn) with an
empty list (null and not null) and one of three entries, and the site's old bytes, the code around
it and that no rel32 jump lands inside the rewritten bytes against the exe.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard17.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard17.lua"
  3. start the game and read sider.log
Mod Studio ships it inside fl26guards.lua.  Needs luajit.ext.enabled = 1 (the page).

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes before it writes anything.
--]]

local m = {}

local PAGE = 0x164500000

local patches = {
  {va=0x164500000,
   old="000000000000000000000000000000000000000000000000",
   new="33db4d2be57405e9bfa8e2dcf0ff052d000000e97da9e2dc",
   why="stub: the site's own xor/sub, then an empty list -> 0x14132a995 (counted at 0x164500040)"},
  {va=0x14132a8c6,
   old="33db4d2be5",
   new="e935571d23",
   why="ML Players squad (0x141329ef0): the random pick from the user's club list -> the stub at 0x164500000"},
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

local function reserve(page)
  if ffi == nil then
    log("fl26caps: nullguard17: global ffi is nil -- set luajit.ext.enabled = 1 in sider.ini")
    return false
  end
  if not m.cdef then
    -- a name of our own: another module may already have declared VirtualAlloc
    ffi.cdef([[ void* fl26ng17_VirtualAlloc(void*, size_t, uint32_t, uint32_t) asm("VirtualAlloc"); ]])
    m.cdef = true
  end
  local function try(kind)
    local p = ffi.C.fl26ng17_VirtualAlloc(ffi.cast("void*", page), 0x1000, kind, 0x40)
    return p ~= nil and tonumber(ffi.cast("uint64_t", p)) or 0
  end
  local got = try(0x3000)
  if got ~= page then got = try(0x1000) end
  if got ~= page then
    log(string.format("fl26caps: nullguard17: could not get the page at 0x%x (got 0x%x)", page, got))
    return false
  end
  return true
end

function m.init(ctx)
  local n = #patches
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard17", n))
  if not reserve(PAGE) then
    log("fl26caps: ABORTED before verifying. Nothing was written; the game is unmodified.")
    return
  end

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n))
    return
  end

  -- pass 2: write (the stub first, so the jmp never points at an empty page), then read back
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s  %s", i, n, p.va, "rewritten", p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
      break
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard17: an ML Players squad with no player to pick is left as it is, not read at null (0x14132a8c6)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard18.lua ====
local part15 = (function()
--[[
fl26caps -- runtime patch applier (nullguard18 set).

Defensive fix, NOT a capacity patch.  The 4-byte target of one conditional jump rewritten in place.

Set:     nullguard18
Summary: the team-condition step of a Master League day (offline::mode::Layer4thProcess18, slot 3,
         0x140fb3a80) no longer divides by a team's player count when that count is 0
         (1 patch at 0x140fb3b0c)

The bug.  luiggi223 (02.12.2026, FL 2027 1.2, his own world, a career in its first season):
Continue on day 223 (the Libertadores round of 16, second leg) ends the game with c0000094 (integer
divide by zero) at FL_2027.exe+0xfb3c4c, every time from the same save.  0x140fb3a80 is handed a
context [r12+8] with a team handle and that team's player list (32-byte entries) and works out,
for three thresholds of the team record (+0x64c, +0x652), the share of the list's players:

    140fb3ac3  mov  rsi, [r12+8]          ; the context
    140fb3ac8  mov  rax, [rsi+0x10]
    140fb3acc  sub  rax, [rsi+8]
    140fb3ad0  sar  rax, 5                ; n, the number of players in the list
    140fb3ad4  mov  [rbp-0x30], rax
    140fb3ad8  cmp  eax, 0x23 ; ja 0x140fb3d23   (more than 35: left alone; 0 is not)
    ...
    140fb3b01  mov  r14, [rsi+0x10]
    140fb3b05  mov  rsi, [rsi+8]
    140fb3b09  cmp  rsi, r14
    140fb3b0c  je   0x140fb3bb4           ; empty list: straight to the thresholds
    ...
    140fb3c46  imul eax, [rbx+0x20], 0x64
    140fb3c4a  xor  edx, edx
    140fb3c4c  div  dword [rbp-0x30]      ; count * 100 / n, n = 0

The full dump of the rig (round 5, 02.12.) shows the context's handle 0xffffc2a9: slot 681 of the
game's team table holds a record with the game's own empty-team id 0x3ffff (no name, no data), and
three players of the career (107061 Cristiano da Silva, 91905 Adrian Damasiewicz, 182800 Tristan
Himes; in the world as built at Sporting Cristal, Jagiellonia and Orlando City) name it as their
club.  The game queues the club of those players for the step (0x140f9add0), finds no context
for it and makes a new one (0x140f2b670) with an empty list, so n is 0.  How the three got there is
open; this guard is the line that keeps a career going whatever leaves such a list empty.

The fix.  The je at 0x140fb3b0c, taken exactly when the list is empty (n = 0), now goes to
0x140fb3ca8 instead of 0x140fb3bb4: the way the step leaves when no threshold is crossed (it frees
the work tree in rdi = [rbp-0x20] and returns).  An empty list never reaches the division; a list
with players runs as before.  Nothing is set for the empty team, which has no player to act on.

    old  0f 84 a2 00 00 00   je 0x140fb3bb4
    new  0f 84 96 01 00 00   je 0x140fb3ca8

Checked offline (tools/native/test_nullguard18.py): the site and the code after it run in an
emulator (unicorn) with an empty list and one of three players, against the exe's own bytes, and
the site's old bytes, the code around it and that no jump lands inside the rewritten bytes.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard18.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard18.lua"
  3. start the game and read sider.log
Mod Studio ships it inside fl26guards.lua.  FL 2026 has other bytes there: it logs a mismatch and
writes nothing.

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes before it writes anything.
--]]

local m = {}

local patches = {
  {va=0x140fb3b0c,
   old="0f84a2000000",
   new="0f8496010000",
   why="Layer4thProcess18 team condition (0x140fb3a80): an empty player list leaves the step (0x140fb3ca8), not divided by 0 at 0x140fb3c4c"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard18", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n))
    return
  end

  -- pass 2: write, then read back
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s  %s", i, n, p.va, "rewritten", p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
      break
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard18: a team with an empty player list is left out of the day's team-condition step, not divided by 0 (0x140fb3b0c)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard19.lua ====
local part16 = (function()
--[[
fl26caps -- runtime patch applier (nullguard19 set).

Defensive fix, NOT a capacity patch.  One block of 52 bytes rewritten in place; no trampoline, no
cave, no spare bytes anywhere else.

Set:     nullguard19
Summary: the second team-condition step of a Master League day (0x140fb3d40, the function right
         after nullguard18's 0x140fb3a80) leaves a team with an empty player list alone instead of
         dividing by its player count 0 (1 patch, 52 bytes at 0x140fb3d87)

The bug.  luiggi223 again (02.12.2026, FL 2027 1.2, his world and save, ModStudio candidate k050l
with nullguard18): Skip Match on day 223, then Next on the Libertadores round of 16 screen ends the
game with c0000094 (integer divide by zero) at FL_2027.exe+0xfb3def.  nullguard18 kept the first
step (0x140fb3a80) from its division; the step after it does the same sum for the same empty team
(the record with the empty-team id 0x3ffff that three players of the career name as their club):

    140fb3d87  mov  rbp, [rbx+0x10]
    140fb3d8b  sub  rbp, [rbx+8]
    140fb3d8f  sar  rbp, 5                 ; n, the players in the list (32-byte entries)
    140fb3d93  cmp  ebp, 0x23
    140fb3d96  ja   0x140fb3e63            ; more than 35: leave (0 is not caught)
    140fb3d9c  xor  ecx, ecx
    140fb3d9e  mov  [rsp+0x68], rdi        ; rdi kept in the caller's home space
    140fb3da3  mov  rdi, [rbx+0x10]
    140fb3da7  xor  eax, eax
    140fb3da9  mov  rbx, [rbx+8]
    140fb3dad  mov  [rsp+0x28], ecx
    140fb3db1  mov  [rsp+0x2c], rax
    140fb3db6  cmp  rbx, rdi
    140fb3db9  je   0x140fb3ddd            ; empty: rdi back, then on to the division
    ...
    140fb3de4  imul eax, ecx, 0x64
    140fb3def  div  ebp                    ; count * 100 / n, n = 0  (and again at 0x140fb3e17, 0x140fb3e3f)

The fix.  The block 0x140fb3d87..0x140fb3dbb is written again with the same work in the same order,
except that the bound check is 1..35 instead of 0..35, so an empty list leaves through 0x140fb3e63
(the step's own way out for a list of more than 35, before rdi is touched) and the cmp/je, which
can no longer be taken, is gone:

    mov rbp,[rbx+0x10] ; sub rbp,[rbx+8] ; sar rbp,5
    lea eax,[rbp-1] ; cmp eax,0x22 ; ja 0x140fb3e63        ; n - 1 above 34 (unsigned): n = 0 or n > 35
    xor ecx,ecx ; mov [rsp+0x68],rdi ; mov rdi,[rbx+0x10] ; xor eax,eax ; mov rbx,[rbx+8]
    mov [rsp+0x28],ecx ; mov [rsp+0x2c],rax ; nop (2 bytes)  -> the loop at 0x140fb3dc0 as before

eax is set again (xor eax,eax) before anything reads it.  A list of 1..35 players runs exactly as
before; nothing is set for the empty team, which has no player to act on.  The other functions of
the exe with the same "sar 5 / cmp 0x23" bound (0x140fb38b0, 0x140fb3ec4) divide by nothing.

Checked offline (tools/native/test_nullguard19.py): the block runs in an emulator (unicorn) against
the exe's own bytes for 0, 3, 35 and 36 players (patched and not), with rdi, the home slot and the
zeroed counters compared, and no jump of the exe lands inside the rewritten bytes.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard19.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard19.lua"
  3. start the game and read sider.log
Mod Studio ships it inside fl26guards.lua.  FL 2026 has other bytes there: it logs a mismatch and
writes nothing.

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes before it writes anything.
--]]

local m = {}

local patches = {
  {va=0x140fb3d87,
   old="488b6b10482b6b0848c1fd0583fd230f87c700000033c948897c2468488b7b1033c0488b5b08894c2428488944242c483bdf7422",
   new="488b6b10482b6b0848c1fd058d45ff83f8220f87c400000033c948897c2468488b7b1033c0488b5b08894c2428488944242c6690",
   why="second team condition step (0x140fb3d40): an empty player list leaves at 0x140fb3e63 like one of more than 35, not divided by 0 at 0x140fb3def"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard19", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n))
    return
  end

  -- pass 2: write, then read back
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s  %s", i, n, p.va, "rewritten", p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
      break
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard19: a team with an empty player list is left out of the second team-condition step, not divided by 0 (0x140fb3d87)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

-- ==== fl26nullguard20.lua ====
local part17 = (function()
--[[
fl26caps -- runtime patch applier (nullguard20 set).

Defensive fix, NOT a capacity patch.  Two blocks rewritten in place (13 and 17 bytes); no
trampoline, no cave, no spare bytes anywhere else.

Set:     nullguard20
Summary: two steps of a Master League day that look a club up in a competition's list read the
         list's first entry before they ask whether the list is empty; an empty list now goes the
         steps' own "not in the list" way (rank -1) instead of reading address 4 (2 patches)

The bug (B543).  sacul96 (28.11.2026, FL 2027, GigaPack): the game closes after the first Copa do
Brasil match, while the next day loads; Event Viewer: FL_2027.exe+0x12858a8.  lxd8474 (03.12.,
FL 2027 1.2, Bundesliga, "crashes after the final"): FL_2027.exe+0x128764d.  Both are the same
lookup in two functions the day's step 0x14128c850 calls one after the other (0x141285730, then
0x1412874e0).  0x14127d930 fills a list of the clubs of a competition (8-byte entries); for no
competition (0xffff), or one with no club, the list is empty -- begin = end = 0 -- and the code reads
the first entry's rank before it compares begin with end:

    1412858a1  mov  rcx, [rbp+0x30]           ; begin
    1412858a5  mov  r9d, r12d
    1412858a8  mov  r10d, [rcx+4]             ; <- begin 0: access violation at 4
    1412858ac  mov  rbx, [rbp+0x38]           ; end
    1412858b0  cmp  rcx, rbx
    1412858b3  je   0x141285919               ; empty: [rbp-0x80] = -1, "not in the list"

    141287646  mov  rax, [rbp-0x50]           ; begin (the second list)
    14128764a  xor  r9d, r9d
    14128764d  mov  r10d, [rax+4]             ; <- the same read
    141287651  mov  ecx, [rsp+0x50]
    141287655  mov  rdi, [rbp-0x48]           ; end
    141287659  cmp  rax, rdi
    14128765c  je   0x1412876b6               ; empty: ebx = -1, "not in the list"

The fix.  Each block is written again with the same instructions, the read of the first entry
moved after the je: the compare and the jump first, so an empty list takes the je before anything
reads it.  The je's target is the one the game already takes for a list without the club (the loop
ends without a match and falls to the same -1), so nothing new is reached:

    mov rbx,[rbp+0x38] ; cmp rcx,rbx ; je 0x141285919 ; mov r10d,[rcx+4]
    mov ecx,[rsp+0x50] ; mov rdi,[rbp-0x48] ; cmp rax,rdi ; je 0x1412876b6 ; mov r10d,[rax+4]

r10 is read only inside the loop (the first entry's rank, compared with every next one); ecx and
rdi are still set before the je, as the target reads them.  A list with clubs runs exactly as
before.  Whether that one club then plays in no competition the step can find is the game's own
"-1" case, which both steps already handle.

Checked offline (tools/native/test_nullguard20.py): both blocks run in an emulator (unicorn)
against the exe's own bytes, patched and not, for an empty list at 0 (the crash: the old blocks
fault at address 4, the new ones reach the -1 path) and lists of 1 and 5 clubs (same registers at
the loop as the old blocks), and no jump of the exe lands inside the rewritten bytes.

Install:
  1. copy this file to <game>\SiderAddons\modules\fl26nullguard20.lua
  2. add to sider.ini, in the lua.module list:   lua.module = "fl26nullguard20.lua"
  3. start the game and read sider.log
Mod Studio ships it inside fl26guards.lua.  FL 2026 has other bytes there: it logs a mismatch and
writes nothing.

The exe has no ASLR (DllCharacteristics 0x8120), so the addresses are absolute and stable.
The applier checks that anyway by verifying the bytes before it writes anything.
--]]

local m = {}

local patches = {
  {va=0x1412858a8,
   old="448b5104488b5d38483bcb7464",
   new="488b5d38483bcb7468448b5104",
   why="day step 0x141285730: an empty club list of a competition goes to its -1 path before its first entry is read"},
  {va=0x14128764d,
   old="448b50048b4c2450488b7db8483bc77458",
   new="8b4c2450488b7db8483bc7745c448b5004",
   why="day step 0x1412874e0: the same for its second list"},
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
  log(string.format("fl26caps: set '%s', %d patches, verifying", "nullguard20", n))

  -- pass 1: read only.  Nothing is written until every site has been confirmed.
  local bad = 0
  for i = 1, n do
    local p = patches[i]
    local want = unhex(p.old)
    local cur = memory.read(p.va, #want)
    if cur ~= want then
      log(string.format("fl26caps: MISMATCH at 0x%x: found %s, expected %s  [%s]",
                        p.va, tohex(cur), p.old, p.why))
      bad = bad + 1
    end
  end
  if bad > 0 then
    log(string.format("fl26caps: ABORTED, %d of %d sites did not match. "
                      .. "Nothing was written; the game is unmodified.", bad, n))
    return
  end

  -- pass 2: write, then read back
  local written, failed = 0, 0
  for i = 1, n do
    local p = patches[i]
    local new = unhex(p.new)
    memory.write(p.va, new)
    local back = memory.read(p.va, #new)
    if back == new then
      written = written + 1
      log(string.format("fl26caps: [%d/%d] 0x%x %s  %s", i, n, p.va, "rewritten", p.why))
    else
      failed = failed + 1
      log(string.format("fl26caps: WRITE FAILED at 0x%x (%s) -- read back %s",
                        p.va, p.why, tohex(back)))
      break
    end
  end

  if failed == 0 then
    log(string.format("fl26caps: applied all %d patches -- %s", written,
                      "nullguard20: an empty club list of a competition is not read in the day steps 0x141285730 / 0x1412874e0 (B543)"))
  else
    log(string.format("fl26caps: PARTIAL: %d written, %d failed. The game is now in an "
                      .. "inconsistent state -- quit and report the addresses above.",
                      written, failed))
  end
end

return m
end)()

local PARTS = { { "fl26nullguard", part0 }, { "fl26nullguard2", part1 }, { "fl26nullguard4", part2 }, { "fl26nullguard5", part3 }, { "fl26nullguard7", part4 }, { "fl26nullguard8", part5 }, { "fl26nullguard9", part6 }, { "fl26nullguard10", part7 }, { "fl26nullguard11", part8 }, { "fl26nullguard12", part9 }, { "fl26nullguard13", part10 }, { "fl26nullguard14", part11 }, { "fl26nullguard15", part12 }, { "fl26nullguard16", part13 }, { "fl26nullguard17", part14 }, { "fl26nullguard18", part15 }, { "fl26nullguard19", part16 }, { "fl26nullguard20", part17 } }
local m = {}
function m.init(ctx)
  for _, p in ipairs(PARTS) do
    if type(p[2]) == "table" and p[2].init then
      p[2].init(ctx)          -- no pcall in Sider's Lua (run023, 2026-10-07)
    end
  end
end
return m
