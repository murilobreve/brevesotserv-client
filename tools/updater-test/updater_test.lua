-- The updater's download step (modules/client_updater/client_updater.lua),
-- run without the client: a clock, an HTTP engine that takes one request at
-- a time or several, and a server that fails in every way seen so far.
--   luajit tools/updater-test/updater_test.lua [path of client_updater.lua]
local path = arg[1] or 'modules/client_updater/client_updater.lua'
local source = assert(io.open(path, 'rb')):read('*a')

local function run(o)
  local rnd = o.seed and math.random or function() return 1 end
  if o.seed then math.randomseed(o.seed) end
  local now, queue, seq = 0, {}, 0
  local w = { installed = {}, log = {}, max = 0, cancelled = 0, requests = 0 }
  local env = setmetatable({}, { __index = _G })
  local function at(ms, fn)
    seq = seq + 1
    local e = { t = now + ms, n = seq, fn = fn }
    function e:cancel() self.dead = true end
    queue[#queue + 1] = e
    return e
  end
  env.scheduleEvent = function(fn, ms) return at(ms, fn) end
  env.cycleEvent = function() return { cancel = function() end } end
  env.removeEvent = function(e) if e then e:cancel() end end
  env.connect, env.disconnect = function() end, function() end
  env.g_clock = { millis = function() return now end }
  env.g_logger = { info = function(m) w.log[#w.log + 1] = m end }
  env.g_settings = { get = function() return 'pt' end }
  env.g_game = { isOnline = function() return false end, isLogging = function() return false end }
  env.g_platform = {}
  env.modules = {}
  env.g_app = { restart = function() w.restarted = true end }
  env.displayErrorBox = function(_, text) w.gaveUp = true w.message = text w.gaveUpAt = now end
  local function widget()
    return setmetatable({}, { __index = function(t, k)
      local child = widget()
      if k:find('^set') or k:find('^is') or k:find('^get') or k == 'show' or k == 'raise' or k == 'focus' or k == 'lock' or k == 'destroy'
        or k:find('^add') or k:find('^resize') or k == 'recursiveGetChildById' then
        return function() return k:find('^getWidth') and 300 or nil end
      end
      rawset(t, k, child)
      return child
    end })
  end
  local box
  env.g_ui = { importStyle = function() end, createWidget = function() box = widget() return box end }
  env.rootWidget = widget()

  -- what the server has and what the client folder has
  local manifest = { versao = 2, canal = 'directx', files = {}, removed = {}, simultaneos = o.simultaneos }
  for i = 1, o.files do
    manifest.files[string.format('data/f%04d', i)] = { sha256 = 'sha' .. i, size = 1000 }
  end
  manifest.files['Mythos DirectX.exe'] = { sha256 = 'exe', size = 44000000 }
  manifest.files['versao.json'] = { sha256 = 'versao', size = 32 }
  local files, disk = {}, {}
  env.g_resources = {
    fileExistsInWorkDir = function(p) return p == 'versao.json' or disk[p] ~= nil end,
    readFileContentsFromWorkDir = function() return 'local' end,
    fileSha256InWorkDir = function(p) return disk[p] or 'old' end,
    readFileContents = function(p) return assert(files[p]) end,
    writeFileContents = function() end, deleteFile = function() end, cleanupOldFilesInWorkDir = function() end,
    installDownloadedFileInWorkDir = function(d, p)
      w.tried = (w.tried or 0) + 1
      if o.refuse and o.refuse(p, w.tried) then return false end
      if o.takeAway and p == 'Mythos DirectX.exe' then at(o.takeAway, function() disk[p] = '' end) end
      disk[p] = files['/downloads/' .. d]
      w.installed[#w.installed + 1] = p
      return disk[p] ~= nil
    end,
    removeFileInWorkDir = function() return true end,
    restoreOldFileInWorkDir = function(p) disk[p] = 'old' w.restored = p return true end,
  }
  env.g_crypt = { sha256 = function(c) return c end }
  env.json = { decode = function() return { canal = 'directx', versao = 1 } end }
  env.os = setmetatable({ getenv = function(n) return n == 'MYTHOS_UPDATE_URL' and 'http://x/' or nil end }, { __index = os })

  -- the engine: one client for everything, and the lanes when it has them
  local parallel, ops, id = 1, {}, 0
  local main = { q = {} }
  local lanes = {}
  local function next_(client)
    local op = client.q[1]
    if not op or op.running then return end
    op.running = true
    local function finish(err, contents)
      if op.over then return end
      op.over = true
      table.remove(client.q, 1)
      w.flying = w.flying - 1
      if not op.cancelled then
        if not err then files['/downloads/' .. op.file] = contents end
        op.cb(op.file, 'crc', err)
      end
      next_(client)
    end
    op.finish = finish
    if op.cancelled then w.flying = w.flying + 1 return finish('canceled') end
    w.flying = (w.flying or 0) + 1
    w.max = math.max(w.max, w.flying)
    if w.sawFailure and w.flying > 1 and op.after then w.crowded = true end
    op.after = w.sawFailure
    local what = o.server and o.server(op, w.requests, rnd) or 'ok'
    local ms = op.sha == 'exe' and (o.exeMs or 3000) or 200
    if what == 'ok' then
      for t = 1000, ms - 1, 1000 do at(t, function() if not op.over and not op.cancelled then op.progress(math.floor(t * 100 / ms), 10) end end) end
      at(ms, function() finish(nil, op.sha) end)
    elseif what == 'wrong' then at(ms, function() w.sawFailure = true finish(nil, 'junk') end)
    elseif what == 'stall' then w.stalls = (w.stalls or 0) + 1
    else at(50, function() w.sawFailure = true finish(what) end) end
  end
  env.g_http = {}
  if o.engine ~= 'old' then
    env.g_http.setParallelDownloads = function(n)
      parallel = math.max(1, math.min(8, n))
      while parallel > 1 and #lanes < parallel do lanes[#lanes + 1] = { q = {} } end
      return parallel
    end
  end
  env.HTTP = {
    timeout = 2,
    getJSON = function(url, cb) at(10, function() cb(manifest) end) return 0 end,
    cancel = function(n)
      local op = ops[n]
      if op and not op.over then
        op.cancelled = true
        w.cancelled = w.cancelled + 1
        if op.finish then w.sawFailure = true op.finish('canceled') end
      end
    end,
    download = function(url, file, cb, progress)
      id = id + 1
      w.requests = w.requests + 1
      local client = main
      if parallel > 1 then
        for _, l in ipairs(lanes) do if client == main or #l.q < #client.q then client = l end end
      end
      local op = { id = id, file = file, sha = url:match('objects/(.*)$'), cb = cb, progress = progress }
      assert(not files['/downloads/' .. file], 'file name used twice')
      ops[id] = op
      client.q[#client.q + 1] = op
      at(0, function() next_(client) end)
      return id
    end,
  }
  local chunk = assert(loadstring(source, '@updater'))
  setfenv(chunk, env)
  chunk()
  env.Updater.init()
  if o.cancelAt then at(o.cancelAt, function() w.cancelledByPlayer = true box.cancelButton.onClick() end) end
  local steps = 0
  while #queue > 0 do
    table.sort(queue, function(a, b) if a.t ~= b.t then return a.t < b.t end return a.n < b.n end)
    local e = table.remove(queue, 1)
    if not e.dead then now = e.t e.fn() end
    steps = steps + 1
    assert(steps < 2000000, 'never ends')
    if w.restarted then break end
  end
  w.ms = now
  w.total = o.files + 2
  w.active = w.flying
  w.disk = disk
  return w
end

local function whole(w, name)
  assert(w.restarted and not w.gaveUp, name .. ': did not finish')
  assert(#w.installed == w.total, name .. ': ' .. #w.installed .. ' of ' .. w.total)
  assert(w.installed[#w.installed] == 'versao.json', name .. ': versao.json must go last')
  local seen = {}
  for _, p in ipairs(w.installed) do assert(not seen[p], name .. ': twice ' .. p) seen[p] = true end
end
local function show(name, w)
  print(string.format('%-46s %6.1f s, up to %d at a time, %d requests', name, (w.gaveUpAt or w.ms) / 1000, w.max, w.requests))
end

local w = run { files = 100, engine = 'old' }
whole(w, 'old exe') assert(w.max == 1) show('an .exe without lanes: one at a time', w)
local slow = w.ms
w = run { files = 100 }
whole(w, 'new') show('side by side', w)
if source:find('PARALLEL', 1, true) then assert(w.max == 6 and w.ms < slow / 3) end
w = run { files = 100, simultaneos = 1 }
whole(w, 'off') assert(w.max == 1) show('switched off in the manifest', w)
w = run { files = 100, exeMs = 600000 }
whole(w, 'slow exe') show('the .exe takes ten minutes', w)
w = run { files = 100, engine = 'old', exeMs = 600000 }
whole(w, 'slow exe, old') show('the same, one at a time', w)

for _, bad in ipairs { 'http_status::429', 'http_status::503', 'http_error_code::1', 'wrong', 'stall' } do
  w = run { files = 60, exeMs = 90000, server = function(op, n) return n == 20 and bad or 'ok' end }
  whole(w, bad) assert(not w.crowded, bad .. ': more than one after the failure') show('one failure: ' .. bad, w)
  -- everything on its way fails at once (the connection dropped), the .exe too
  w = run { files = 60, exeMs = 90000, server = function(op, n) return n <= 6 and bad or 'ok' end }
  whole(w, 'all ' .. bad) assert(not w.crowded) show('the first six at once: ' .. bad, w)
end
-- a server that refuses more than one connection
do
  local count = 0
  w = run { files = 60, server = function(op, n) return n > 1 and n <= 6 and 'http_status::429' or 'ok' end }
  whole(w, 'refuses') show('refuses the other five', w)
end
-- nothing answers: the player gets the message and nothing is installed
w = run { files = 60, server = function() return 'http_error_code::1' end }
assert(w.gaveUp and #w.installed == 0 and w.gaveUpAt < 90000) show('no connection at all: gives up', w)
w = run { files = 60, cancelAt = 900 }
assert(not w.restarted and #w.installed == 0 and w.active == 0) show('the player cancels', w)

-- an antivirus on the computer
do
  local exe = 'Mythos DirectX.exe'
  w = run { files = 60, refuse = function(p, n) return p == exe and n <= 2 end }
  whole(w, 'held') assert(w.installed[1] == exe) show('it holds the program for a moment', w)
  w = run { files = 60, refuse = function(p) return p == exe end }
  assert(w.gaveUp and #w.installed == 0 and w.message:find('antiv')) show('it refuses the program', w)
  w = run { files = 60, takeAway = 1000 }
  assert(w.gaveUp and w.restored == exe and w.disk[exe] == 'old' and #w.installed == 1 and not w.restarted and w.message:find('antiv'))
  show('it takes the program away: the old one is back', w)
  w = run { files = 60, refuse = function(p) return p == 'data/f0030' end }
  assert(w.gaveUp and w.disk['versao.json'] == nil and not w.restarted) show('it refuses one file: not taken as updated', w)
end

-- any mix of failures: whole, or given up with nothing installed
local done, gave = 0, 0
for seed = 1, tonumber(arg[2]) or 600 do
  local rate = (seed % 10) / 50
  w = run { files = 40, seed = seed, exeMs = seed % 3 == 0 and 120000 or 3000, server = function(op, n, rnd)
    if rnd() >= rate then return 'ok' end
    return ({ 'http_status::429', 'http_status::500', 'http_error_code::1', 'wrong', 'stall' })[rnd(5)]
  end }
  if w.restarted then whole(w, 'seed ' .. seed) done = done + 1
  else assert(w.gaveUp and #w.installed == 0, 'seed ' .. seed) gave = gave + 1 end
  assert(not w.crowded, 'seed ' .. seed .. ': more than one after a failure')
end
print(string.format('%d mixes of failures: %d finished whole, %d gave up with nothing touched', done + gave, done, gave))
print('ok')
