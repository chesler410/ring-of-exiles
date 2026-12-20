-- Writes the character totals Path of Building works out for a build. Run by pob/host.py, like compare.lua.
local pob = dofile(os.getenv("ROE_HOME") .. "/start.lua")
local ok, problem = pcall(function()
	loadBuildFromXML(pob.read(os.getenv("ROE_BUILD")), "stats")
	pob.check()
	build.calcsTab:BuildOutput()
	local result = {}
	for name, value in pairs(build.calcsTab.mainOutput) do
		if type(name) == "string" and type(value) == "number" and value == value and math.abs(value) < 1e15 then result[name] = value end
	end
	pob.check()
	pob.finish(result)
end)
if not ok then pob.finish({ error = "Path of Building could not calculate that: " .. tostring(problem):sub(1, 300) }) end
