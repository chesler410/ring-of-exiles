-- Loads a saved build in Path of Building 2 without a window and works out what one item would change.
-- Run by pob/host.py from the Path of Building folder. Reads and writes only the files named in ROE_* variables.
local pob = dofile(os.getenv("ROE_HOME") .. "/start.lua")
local read, finish, check = pob.read, pob.finish, pob.check

local STATS = { "Life", "EnergyShield", "Mana", "ManaRegenRecovery", "Spirit", "SpiritUnreserved", "Armour", "Evasion",
	"FireResist", "ColdResist", "LightningResist", "ChaosResist" }
local SLOTS = { "Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Belt" }

local ok, problem = pcall(function()
	loadBuildFromXML(read(os.getenv("ROE_BUILD")), "compare")
	check()
	pob.fair()
	local item = new("Item"):Item(read(os.getenv("ROE_ITEM")):gsub("\r", ""))
	if not item.base then finish({ error = "Path of Building does not recognise that item. Copy it in game with Ctrl + C and paste all of it." }) return end
	item:BuildModList()
	local result = { name = item.name, raw = item:BuildRaw(), level = item.requirements and item.requirements.level or 0,
		character = build.characterLevel, unread = {}, slots = {} }
	for _, list in ipairs({ item.enchantModLines or {}, item.runeModLines or {}, item.implicitModLines or {}, item.explicitModLines or {} }) do
		for _, line in ipairs(list) do
			if line.extra then table.insert(result.unread, line.line) end
		end
	end
	local function runes(x) return x and #(x.runeModLines or {}) or 0 end
	for _, name in ipairs(SLOTS) do
		if build.itemsTab:IsItemValidForSlot(item, name) then
			local worn = build.itemsTab.items[build.itemsTab.slots[name].selItemId]
			table.insert(result.slots, { slot = name, worn = worn and worn.name, before = {}, after = {}, skills = {}, acts = {},
				runesOnlyOnWorn = runes(worn) > 0 and runes(item) == 0 })
		end
	end
	-- Life and mana flasks: the same sums Path of Building shows in its flask tooltip.
	local function flask(x)
		if not x or not x.flaskData then return nil end
		local data, db, output = x.flaskData, build.calcsTab.mainEnv.modDB, build.calcsTab.mainOutput
		local kind = x.base.flask.mana and "Mana" or "Life"
		local amount = data[kind:lower() .. "Base"] * (1 + db:Sum("INC", nil, "Flask" .. kind .. "Recovery") / 100) * db:More(nil, "Flask" .. kind .. "Recovery")
			* (1 + db:Sum("INC", { actor = "player" }, "FlaskEffect") / 100)
		local instant = math.min(100, data.instantPerc + db:Sum("BASE", nil, "FlaskInstantRecovery", kind .. "FlaskInstantRecovery")) / 100
		local duration = db:Sum("INC", nil, "FlaskDuration") / 100
		local later = amount * (1 - instant) * (1 + duration) * (output[kind .. "RecoveryRateMod"] or 1)
		local used = math.max(1, math.floor(data.chargesUsed * (1 + db:Sum("INC", nil, "FlaskChargesUsed", kind .. "FlaskChargesUsed") / 100)))
		local gain = (data.gainBase + db:Sum("BASE", nil, "FlaskChargesGenerated", kind .. "FlaskChargesGenerated"))
			* data.gainMod * (1 + (data.gainInc + db:Sum("INC", nil, "FlaskChargesGained", kind .. "FlaskChargesGained")) / 100)
		return { total = amount * instant + later, instant = amount * instant, uses = math.floor(data.chargesMax / used),
			seconds = data.duration * (1 + duration) / (1 + db:Sum("INC", nil, "FlaskRecoveryRate") / 100) / (1 + db:Sum("INC", nil, "Flask" .. kind .. "RecoveryRate") / 100),
			refill = gain > 0 and used / gain or nil }
	end
	if item.base.flask and (item.base.flask.life or item.base.flask.mana) then
		build.calcsTab:BuildOutput()
		local name = item.base.flask.mana and "Flask 2" or "Flask 1"
		local worn = build.itemsTab.items[build.itemsTab.slots[name].selItemId]
		table.insert(result.slots, { slot = name, worn = worn and worn.name, flask = { kind = item.base.flask.mana and "Mana" or "Life",
			before = flask(worn), after = flask(item) } })
		check()
		finish(result)
		return
	end
	local function pick(output)
		local t = {}
		for _, stat in ipairs(STATS) do t[stat] = output[stat] end
		return t
	end
	-- Character totals follow the selected skill's weapon set, so read them from a skill that uses the first set.
	local first = 1
	for index, group in ipairs(build.skillsTab.socketGroupList) do
		if group.enabled and group.set1 ~= false then first = index break end
	end
	for index, group in ipairs(build.skillsTab.socketGroupList) do
		build.mainSocketGroup = index
		build.calcsTab:BuildOutput()
		local calc, before = build.calcsTab:GetMiscCalculator()
		local base = calc({})
		if index == first or ((base.TotalDPS or 0) > 0 and (base.ManaCost or 0) > 0) then
			for _, slot in ipairs(result.slots) do
				local after = calc({ repSlotName = slot.slot, repItem = item })
				if index == first then slot.before, slot.after = pick(base), pick(after) end
				if (base.TotalDPS or 0) > 0 and (base.ManaCost or 0) > 0 then
					table.insert(slot.skills, { name = group.displayLabel, dps = { base.TotalDPS, after.TotalDPS or 0 },
						cost = { base.ManaCost, after.ManaCost or 0 }, perSecond = { base.ManaPerSecondCost or 0, after.ManaPerSecondCost or 0 } })
				end
			end
		end
	end
	-- The elemental resistance penalty is 0 in Act 1, then 10 more per act, up to 60 in endgame. Everything above uses the saved one.
	build.mainSocketGroup = first
	for penalty = 0, -60, -10 do
		build.configTab.input.resistancePenalty = penalty
		build.configTab:BuildModList()
		build.calcsTab:BuildOutput()
		local calc = build.calcsTab:GetMiscCalculator()
		local base = calc({})
		for _, slot in ipairs(result.slots) do
			local after = calc({ repSlotName = slot.slot, repItem = item })
			local act = { penalty = penalty }
			for _, stat in ipairs({ "FireResist", "ColdResist", "LightningResist" }) do act[stat] = { base[stat], after[stat] } end
			table.insert(slot.acts, act)
		end
	end
	check()
	finish(result)
end)
if not ok then finish({ error = "Path of Building could not calculate that: " .. tostring(problem):sub(1, 300) }) end
