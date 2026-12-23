-- Loads a saved build in Path of Building 2 without a window and works out what each skill gem does, and what levels
-- and supports are worth. Run by pob/host.py from the Path of Building folder. Uses only the files named in ROE_*.
local pob = dofile(os.getenv("ROE_HOME") .. "/start.lua")

local ok, problem = pcall(function()
	loadBuildFromXML(pob.read(os.getenv("ROE_BUILD")), "gems")
	pob.check()
	pob.fair()
	local groups = build.skillsTab.socketGroupList
	local function measure(index)
		build.mainSocketGroup = index
		for _, group in ipairs(groups) do build.skillsTab:ProcessSocketGroup(group) end
		build.calcsTab:BuildOutput()
		local o = build.calcsTab.mainOutput
		return { dps = o.TotalDPS or 0, hit = o.AverageDamage or 0, cost = o.ManaCost or 0, perSecond = o.ManaPerSecondCost or 0,
			speed = o.Speed or 0, cooldown = o.Cooldown, mana = o.Mana or 0, regen = o.ManaRegenRecovery or 0, spirit = o.SpiritUnreserved or 0 }
	end
	local function active(group)
		local found = {}
		for _, gem in ipairs(group.gemList) do
			if gem.enabled and gem.gemId and gem.gemId:find("SkillGem") and not gem.gemId:find("PlayerDefault") and gem.gemData
				and not gem.gemData.grantedEffect.support then table.insert(found, gem) end
		end
		return found
	end
	-- What the gem's own text says at a level, one line per effect.
	local function describe(gem, level)
		local copy, lines = copyTable(gem, true), {}
		copy.level = level
		for _, set in ipairs(gem.gemData.grantedEffect.statSets) do
			local stats = calcLib.buildSkillInstanceStats(copy, gem.gemData.grantedEffect, set)
			for _, line in ipairs((build.data.describeStats(stats, set.statDescriptionScope))) do
				table.insert(lines, (tostring(line):gsub("%^x%x%x%x%x%x%x", ""):gsub("%^%d", "")))
			end
		end
		return lines
	end
	local result = { character = build.characterLevel, skills = {} }
	local base, best = {}, nil
	for index, group in ipairs(groups) do
		if group.enabled and active(group)[1] then
			base[index] = measure(index)
			if not best or base[index].dps > base[best].dps then best = index end
		end
	end
	measure(best or 1)
	local attributes = { Str = build.calcsTab.mainOutput.Str, Dex = build.calcsTab.mainOutput.Dex, Int = build.calcsTab.mainOutput.Int }
	result.best = best and active(groups[best])[1].nameSpec
	for index, group in ipairs(groups) do
		for number, gem in ipairs(base[index] and active(group) or {}) do
			local effect, now = gem.gemData.grantedEffect, gem.level
			local function at(level)
				local row = effect.levels[level]
				if not row then return nil end
				local needs, missing = row.levelRequirement or 0, {}
				for _, stat in ipairs({ "Str", "Dex", "Int" }) do
					local want = calcLib.getGemStatRequirement(needs, gem.gemData["req" .. stat], false)
					if want > (attributes[stat] or 0) then table.insert(missing, want .. " " .. stat) end
				end
				return { needs = needs, missing = missing }
			end
			local function without(x)
				x.enabled = false
				local out = measure(index)
				out.best = index == best and out.dps or measure(best).dps
				x.enabled = true
				return out
			end
			local skill = { name = gem.nameSpec, level = now, quality = gem.quality, now = base[index], best = base[best].dps,
				supports = {}, fromItem = (group.source or "") ~= "", helper = number > 1 }
			local top = now
			while top < (gem.gemData.naturalMaxLevel or 20) and at(top + 1) and at(top + 1).needs <= build.characterLevel
				and #at(top + 1).missing == 0 do top = top + 1 end
			skill.top, skill.following = top, at(top + 1)
			if top > now then
				gem.level = top
				skill.atTop = measure(index)
				skill.atTop.best = index == best and skill.atTop.dps or measure(best).dps
				gem.level = now
				skill.text = { describe(gem, now), describe(gem, top) }
			end
			if number == 1 then
				for _, support in ipairs(group.gemList) do
					if support.enabled and support.gemData and support.gemData.grantedEffect.support then
						table.insert(skill.supports, { name = support.nameSpec, without = without(support) })
					end
				end
			else
				skill.without = without(gem)
			end
			table.insert(result.skills, skill)
		end
	end
	pob.check()
	result.enemy = build.calcsTab.mainEnv.enemyLevel
	pob.finish(result)
end)
if not ok then pob.finish({ error = "Path of Building could not calculate that: " .. tostring(problem):sub(1, 300) }) end
