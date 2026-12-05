-- QA test environment only (never shipped): polls the local web server that
-- served the page for Lua snippets and posts back their results.
QaHook = { origin = nil, event = nil, busy = false }

local function toText(v)
  if type(v) == 'table' then
    local ok, s = pcall(json.encode, v)
    if ok then return s end
  end
  return tostring(v)
end

local function run(cmd)
  local fn, err = loadstring(cmd.code or '', '=qa_eval')
  local ok, res
  if not fn then
    ok, res = false, err
  else
    ok, res = pcall(fn)
    if not ok then res = tostring(res) .. '\n' .. debug.traceback() end
  end
  HTTP.post(QaHook.origin .. '/__qa/result',
            json.encode({ id = cmd.id, ok = ok, result = toText(res) }), function() end, false)
end

local function poll()
  QaHook.event = nil
  if QaHook.busy then return end
  QaHook.busy = true
  HTTP.get(QaHook.origin .. '/__qa/cmd', function(data, err)
    QaHook.busy = false
    if not err and type(data) == 'string' and data:find('^%s*{') then
      local ok, cmd = pcall(json.decode, data)
      if ok and type(cmd) == 'table' then run(cmd) end
    end
    if QaHook.origin then QaHook.event = scheduleEvent(poll, 250) end
  end)
end

function QaHook.init()
  local origin = g_platform.getBrowserOrigin and g_platform.getBrowserOrigin() or ''
  -- inert anywhere but a page served from this machine's 127.0.0.1 (the
  -- test environment of tools/browser-test); never part of the game's package
  if not origin:match('^http://127%.0%.0%.1:?%d*$') then
    return
  end
  QaHook.origin = origin
  g_logger.info('[qa_hook] polling ' .. origin .. '/__qa/cmd')
  QaHook.event = scheduleEvent(poll, 500)
end

function QaHook.terminate()
  QaHook.origin = nil
  if QaHook.event then removeEvent(QaHook.event) QaHook.event = nil end
end
