-- Tries support gems in each skill of a saved build, one at a time, and writes what Path of Building 2 calculates with and without
-- them. Then it fills the free sockets with the best ones the attributes allow. Run by pob/host.py from the Path of Building folder.
-- The item text is JSON: {"tier": highest support tier to try, "sockets": support sockets in each skill, "gain": the smallest damage
-- gain that counts, "add": [{"id": a skill gem the save does not have yet, "level": its level}]}.
local pob = dofile(os.getenv("ROE_HOME") .. "/start.lua")

local ok, problem = pcall(function()
	local wanted = pob.json.decode(pob.read(os.getenv("ROE_ITEM")))
	loadBuildFromXML(pob.read(os.getenv("ROE_BUILD")), "supports")
	pob.check()
	local data, groups = build.data, build.skillsTab.socketGroupList
	local fast = { nodeAlloc = true, requirementsItems = true, requirementsGems = true, skipEHP = true }
	-- What the sums can show besides damage. A change here is worth telling even when damage stays the same.
	local OTHER = { crit = "CritChance", speed = "Speed", area = "AreaOfEffectRadiusMetres", projectiles = "ProjectileCount", chains = "ChainMax",
		pierce = "PierceCount", duration = "Duration", cooldown = "Cooldown", stun = "EnemyStunDuration", leech = "LifeLeechRate" }
	local function clean(line) return (tostring(line):gsub("%^x%x%x%x%x%x%x", ""):gsub("%^%d", "")) end
	local function array(list) return setmetatable(list, { __jsontype = "array" }) end
	local function pick(o, average)
		local dps = (o.Minion and o.Minion.CombinedDPS) or o.CombinedDPS or 0
		-- Some skills show damage per hit where others show it per second. Attack speed has to count for those too.
		-- A cooldown makes Path of Building switch to per second by itself, and then the number is lower than one hit.
		if average and (o.Speed or 0) > 0 and dps >= (o.AverageDamage or 0) - 1e-6 then dps = dps + (o.AverageDamage or 0) * (o.Speed - 1) end
		local out = { dps = dps, hit = (o.Minion and o.Minion.AverageDamage) or o.AverageDamage or 0,
			cost = o.ManaCost or 0, other = {} }
		for name, key in pairs(OTHER) do if type(o[key]) == "number" and o[key] == o[key] and math.abs(o[key]) < 1e9 then out.other[name] = o[key] end end
		return out
	end
	-- Lines of a support that Path of Building has no sum for, so its numbers say nothing about them.
	local function uncounted(gem)
		local effect, out = gem.grantedEffect, {}
		for _, set in ipairs(effect.statSets) do
			local lines, stats = data.describeStats(calcLib.buildSkillInstanceStats({ level = 1, quality = 0 }, effect, set), set.statDescriptionScope)
			for _, line in ipairs(lines) do
				if not (stats[line] and set.statMap[stats[line]]) then table.insert(out, clean(line)) end
			end
		end
		return array(out)
	end

	local function instance(gem, level)
		return { level = level or 1, quality = 0, count = 1, enabled = true, enableGlobal1 = true, enableGlobal2 = true, gemId = gem.id,
			nameSpec = gem.name, skillId = gem.grantedEffectId, gemData = gem }
	end
	-- Path of Building starts with a level 82 or higher boss as the enemy. A new character misses that most of the time, which makes
	-- accuracy look far better than it is. An ordinary enemy of the character's own level is fairer. Only this copy is changed.
	build.configTab.input.enemyIsBoss = "None"
	build.configTab.input.enemyLevel = build.characterLevel
	build.configTab:BuildModList()
	local added = {}
	for _, new in ipairs(wanted.add or {}) do
		local group = { label = "", enabled = true, gemList = { instance(data.gems[new.id], new.level) } }
		build.skillsTab:ProcessSocketGroup(group)
		table.insert(groups, group)
		added[group] = true
	end
	build.calcsTab:BuildOutput()
	local o = build.calcsTab.mainOutput
	local result = { character = build.characterLevel, mana = o.Mana or 0, regen = o.ManaRegenRecovery or 0, str = o.Str or 0, dex = o.Dex or 0, int = o.Int or 0,
		skills = array({}), tried = 0, enemy = build.calcsTab.mainEnv.enemyLevel, chance = o.HitChance }
	-- Supports of one colour ask for 5 of its attribute each, over all skills together (CalcSetup.lua, "Support Gems").
	local free = { math.floor((o.Str or 0) / 5), math.floor((o.Dex or 0) / 5), math.floor((o.Int or 0) / 5) }
	local used = { 0, 0, 0 }
	local function socket(colour) if used[colour] then free[colour], used[colour] = free[colour] - 1, used[colour] + 1 end end
	for _, group in ipairs(groups) do
		for _, gem in ipairs(group.enabled and group.gemList or {}) do
			local effect = gem.enabled and gem.gemData and gem.gemData.grantedEffect
			if effect and effect.support and not effect.hidden then socket(effect.color) end
		end
	end
	local function same(a, b) -- two versions of one support do not add up
		for _, x in ipairs(a.grantedEffect.gemFamily or {}) do
			for _, y in ipairs(b.grantedEffect.gemFamily or {}) do if x == y then return true end end
		end
		return a == b
	end
	local todo = {}
	for index, group in ipairs(groups) do
		for place, gem in ipairs(group.enabled and group.gemList or {}) do
			local main = gem.enabled and gem.gemData and gem.gemData.grantedEffect
			if main and not main.support and not (gem.gemId or ""):find("PlayerDefault") then
				build.mainSocketGroup = index
				for number, skill in ipairs(group.displaySkillList or {}) do
					if skill.activeEffect.srcInstance == gem and skill.activeEffect.grantedEffect == main then group.mainActiveSkill = number end
				end
				local own, chosen = {}, gem.statSet
				for _, skill in ipairs(group.displaySkillList or {}) do
					if skill.activeEffect.srcInstance == gem then table.insert(own, skill) end
				end
				local entry = { id = gem.gemId, name = gem.nameSpec, level = gem.level, from_item = (group.source or "") ~= "", added = added[group] or false, parts = array({}),
					supports = array({}), tries = array({}) }
				local candidates, held = {}, {}
				for _, other in ipairs(group.gemList) do
					if other.enabled and other.gemData and other.gemData.grantedEffect.support then
						table.insert(entry.supports, other.gemId)
						held[other.gemId] = true
					end
				end
				if not entry.from_item then
					for id, other in pairs(data.gems) do
						local effect = other.grantedEffect
						if effect.support and not effect.hidden and not effect.fromItem and not effect.legacy and (other.Tier or 0) > 0 and other.Tier <= wanted.tier and not held[id] then
							for _, skill in ipairs(own) do
								if calcLib.canGrantedEffectSupportActiveSkill(effect, skill) then table.insert(candidates, { id = id, gem = other }) break end
							end
						end
					end
					table.sort(candidates, function(a, b) return a.id < b.id end)
				end
				for _, candidate in ipairs(candidates) do
					table.insert(entry.tries, { id = candidate.id, uncounted = uncounted(candidate.gem), parts = array({}) })
				end
				-- The numbers of every part of the skill as the group is now, then with each of the candidates.
				local function measure(list, into, tries)
					build.mainSocketGroup = index
					for number, set in ipairs(main.statSets) do
						gem.statSet = { [main.id] = number }
						build.skillsTab:ProcessSocketGroup(group)
						build.calcsTab:BuildOutput()
						local calc = build.calcsTab:GetMiscCalculator()
						local average = build.calcsTab.mainEnv.player.mainSkill.skillData.showAverage
						local before = pick(calc(nil, false, fast), average)
						before.label = set.label or ""
						table.insert(into, before)
						for order, candidate in ipairs(list) do
							table.insert(group.gemList, instance(candidate.gem))
							table.insert(tries[order], pick(calc(nil, false, fast), average))
							table.remove(group.gemList)
							result.tried = result.tried + 1
						end
					end
					gem.statSet = chosen
				end
				local tries = {}
				for order in ipairs(candidates) do tries[order] = entry.tries[order].parts end
				measure(candidates, entry.parts, tries)
				entry.picks = array({})
				entry.open = entry.from_item and 0 or math.max(0, wanted.sockets - #entry.supports)
				table.insert(result.skills, entry)
				table.insert(todo, { entry = entry, group = group, candidates = candidates, measure = measure, tries = tries, now = entry.parts })
			end
		end
	end
	local function total(parts)
		local sum = 0
		for _, part in ipairs(parts) do sum = sum + part.dps end
		return sum
	end
	-- One socket of each skill at a time, so the first skill does not use up all the attributes.
	for round = 1, wanted.sockets do
		for _, job in ipairs(todo) do
			local base, best, gain = total(job.now), nil, wanted.gain
			for order, candidate in ipairs(round <= job.entry.open and base > 0 and job.candidates or {}) do
				local allowed = (free[candidate.gem.grantedEffect.color] or 0) > 0
				for _, other in ipairs(job.group.gemList) do
					if other.enabled and other.gemData and same(candidate.gem, other.gemData) then allowed = false end
				end
				local more = allowed and total(job.tries[order]) / base - 1 or 0
				if more > gain then best, gain = order, more end
			end
			if best then
				local before = job.now
				local chosen = job.candidates[best].gem
				socket(chosen.grantedEffect.color)
				table.insert(job.group.gemList, instance(chosen))
				job.now, job.tries = {}, {}
				for order in ipairs(job.candidates) do job.tries[order] = {} end
				job.measure(round < job.entry.open and job.candidates or {}, job.now, job.tries)
				table.insert(job.entry.picks, { id = chosen.id, gain = gain, before = before[1].cost, after = job.now[1].cost })
			end
		end
	end
	result.used = { str = used[1] * 5, dex = used[2] * 5, int = used[3] * 5 }
	pob.check()
	pob.finish(result)
end)
if not ok then pob.finish({ error = "Path of Building could not try the supports: " .. tostring(problem):sub(1, 300) }) end
