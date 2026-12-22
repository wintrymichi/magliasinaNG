-- Prova: posizione dei nodi delle AI road tlm_39/tlm_238 sul ponte, con overObjects false e true
local M = {}
local OUT = 'traffico_test2/ponteprova2.json'
local done = false
local function zs(r)
  local o = scenetree.findObject(r)
  if not o then return 'non trovato' end
  local t = {}
  for i = 0, o:getNodeCount() - 1 do local p = o:getNodePosition(i) t[#t + 1] = {p.x, p.y, p.z} end
  return t
end
local function run()
  if done then return end
  done = true
  core_jobsystem.create(function(job)
    job.sleep(10)
    local res = {}
    res.before = {tlm_39 = zs('tlm_39'), tlm_238 = zs('tlm_238')}
    for _, r in ipairs({'tlm_39', 'tlm_238'}) do
      local o = scenetree.findObject(r)
      if o then
        res['overObjects_' .. r] = tostring(o:getField('overObjects', ''))
        o:setField('overObjects', 0, 'true')
        pcall(function() o:postApply() end)
        pcall(function() o:regenerate() end)
      end
    end
    job.sleep(2)
    res.after = {tlm_39 = zs('tlm_39'), tlm_238 = zs('tlm_238')}
    pcall(function() map.reset() end)
    job.sleep(5)
    pcall(function()
      local n = map.getMap().nodes
      res.navgraph_after = {}
      for _, k in ipairs({'tlm_2382', 'tlm_391', 'tlm_392', 'tlm_393'}) do
        if n[k] then res.navgraph_after[k] = {n[k].pos.x, n[k].pos.y, n[k].pos.z} end
      end
    end)
    local ok, d = pcall(castRayStatic, vec3(790, -1090, 320), vec3(0, 0, -1), 60)
    res.deck_z_ray = ok and d and (320 - d) or 'n/a'
    jsonWriteFile(OUT, res, true)
    log('I', 'ponteprova', 'DONE ' .. dumps(res))
    job.sleep(1)
    shutdown(0)
  end)
end
M.onWorldReadyState = function(s) if s == 2 then run() end end
return M
