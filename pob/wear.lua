-- Puts copied items on a copy of a saved build and works out its new totals. The save itself is never touched.
-- Run like compare.lua. ROE_ITEM holds JSON: [{ "slot": "Ring 1", "item": "text copied in game" }, ...], weapons first.
local pob = dofile(os.getenv("ROE_HOME") .. "/start.lua")
local ok, problem = pcall(function()
	loadBuildFromXML(pob.read(os.getenv("ROE_BUILD")), "wear")
	pob.check()
	local tab = build.itemsTab
	for _, entry in ipairs(assert(pob.json.decode(pob.read(os.getenv("ROE_ITEM"))))) do
		local item = new("Item"):Item((entry.item:gsub("\r", "")))
		if not item.base then
			pob.finish({ error = "Path of Building does not recognise the item for " .. entry.slot .. ". Copy it in game with Ctrl + C and paste all of it." })
			return
		end
		if not (tab.slots[entry.slot] and tab:IsItemValidForSlot(item, entry.slot)) then
			pob.finish({ error = item.name .. " does not fit in " .. entry.slot .. " with what you are wearing." })
			return
		end
		item:BuildModList()
		tab:AddItem(item, true) -- true: do not pick a slot by itself
		tab.slots[entry.slot]:SetSelItemId(item.id)
		tab:PopulateSlots() -- also empties slots that no longer fit, such as the off hand under a staff
	end
	build.buildFlag = true
	runCallback("OnFrame")
	build.calcsTab:BuildOutput()
	local stats = {}
	for name, value in pairs(build.calcsTab.mainOutput) do
		if type(name) == "string" and type(value) == "number" and value == value and math.abs(value) < 1e15 then stats[name] = value end
	end
	local text = build:SaveDB("wear")
	pob.check()
	pob.finish({ xml = text, stats = stats })
end)
if not ok then pob.finish({ error = "Path of Building could not calculate that: " .. tostring(problem):sub(1, 300) }) end
