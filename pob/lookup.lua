-- Writes every skill and support gem Path of Building 2 knows, with its text at each level, for lookup.py.
-- Run by pob/host.py from the Path of Building folder. With "check" as the item text it instead writes, for every skill,
-- the supports Path of Building's own function accepts, so a test can compare them with lookup.py.
local pob = dofile(os.getenv("ROE_HOME") .. "/start.lua")
local LEVELS = 20 -- higher levels only come from bonuses

local ok, problem = pcall(function()
	local data = data
	local names = {}
	-- Some types have two names, an old one and the game's own, such as Damage and Hit. The later one by letter is the game's.
	for name, number in pairs(SkillType) do if not names[number] or name > names[number] then names[number] = name end end
	local function clean(line) return (tostring(line):gsub("%^x%x%x%x%x%x%x", ""):gsub("%^%d", "")) end
	local function array(list) return setmetatable(list, { __jsontype = "array" }) end
	-- A postfix list keeps its order, a set does not have one.
	local function expression(list)
		local out = {}
		for _, number in ipairs(list or {}) do table.insert(out, names[number] or tostring(number)) end
		return array(out)
	end
	local function keys(set, rename)
		local out = {}
		for key, on in pairs(set or {}) do if on then table.insert(out, rename and (rename[key] or tostring(key)) or key) end end
		table.sort(out)
		return array(out)
	end
	-- The same skills Path of Building makes from a gem in CalcSetup.lua.
	local function active(effect) return not effect.support and not effect.hideFromSideBar and effect.statSets[1] ~= nil end

	local function supporters(gem)
		local out, own = {}, {}
		for _, effect in ipairs(gem.grantedEffectList) do if effect.support then table.insert(own, effect) end end
		for _, effect in ipairs(gem.grantedEffectList) do
			if active(effect) then
				local player = {}
				player.enemy = { player = player }
				local skill = { activeEffect = { grantedEffect = effect, gemData = gem }, actor = player,
					skillTypes = copyTable(effect.skillTypes), minionSkillTypes = effect.minionSkillTypes }
				for _ = 1, #own do -- a gem's own support part can add types
					for _, part in ipairs(own) do
						if calcLib.canGrantedEffectSupportActiveSkill(part, skill) then
							for _, number in pairs(part.addSkillTypes) do skill.skillTypes[number] = true end
						end
					end
				end
				for id, other in pairs(data.gems) do
					if other.grantedEffect.support and calcLib.canGrantedEffectSupportActiveSkill(other.grantedEffect, skill) then out[id] = true end
				end
			end
		end
		return keys(out)
	end

	if pob.read(os.getenv("ROE_ITEM")) == "check" then
		local result = {}
		for id, gem in pairs(data.gems) do
			if not gem.grantedEffect.support then result[id] = supporters(gem) end
		end
		pob.finish(result)
		return
	end

	local function describe(effect, set, level)
		local stats = calcLib.buildSkillInstanceStats({ level = level, quality = 0 }, effect, set)
		local lines = {}
		for _, line in ipairs((data.describeStats(stats, set.statDescriptionScope))) do table.insert(lines, clean(line)) end
		return array(lines)
	end
	local function read(effect, top)
		local levels, parts = {}, {}
		for level = 1, top do
			local row = effect.levels[level]
			if row then
				local cost = {}
				for _, kind in ipairs(data.costs) do
					local amount = row.cost and row.cost[kind.Resource]
					if amount then table.insert(cost, (kind.ResourceString:gsub("{0}", string.format("%g", round(amount / kind.Divisor, 2))))) end
				end
				table.insert(levels, { level = level, needs = row.levelRequirement or 0, cost = cost[1] and table.concat(cost, ", ") or nil,
					spirit = row.spiritReservationFlat, spirit_percent = row.spiritReservationPercent, cost_more = row.manaMultiplier,
					reserve_more = row.reservationMultiplier, cooldown = row.cooldown, uses = row.storedUses, crit = row.critChance,
					speed = row.attackSpeedMultiplier and row.attackSpeedMultiplier + 100, attack_time = row.attackTime and row.attackTime / 1000,
					damage = row.baseMultiplier })
			end
		end
		for _, set in ipairs(effect.statSets) do
			local text, damage, crit = {}, {}, {}
			for level = 1, top do
				if effect.levels[level] then
					local row = set.levels[level] or set.levels[1] or {}
					table.insert(text, describe(effect, set, level))
					table.insert(damage, row.baseMultiplier or false)
					table.insert(crit, row.critChance or false)
				end
			end
			table.insert(parts, { label = set.label or "", text = array(text), damage = array(damage), crit = array(crit) })
		end
		return { id = effect.id, name = effect.name, description = effect.description, support = effect.support or false, active = active(effect),
			types = keys(effect.skillTypes, names), minion_types = keys(effect.minionSkillTypes, names), weapons = keys(effect.weaponTypes),
			require = expression(effect.requireSkillTypes), exclude = expression(effect.excludeSkillTypes), add = expression(effect.addSkillTypes),
			ignore_minion = effect.ignoreMinionTypes or false, no_support = effect.cannotBeSupported or false,
			cast_time = effect.castTime, levels = array(levels), parts = array(parts) }
	end

	local gems = {}
	for id, gem in pairs(data.gems) do
		local main, effects = gem.grantedEffect, {}
		local top = math.min(gem.naturalMaxLevel or 1, LEVELS)
		for _, effect in ipairs(gem.grantedEffectList) do table.insert(effects, read(effect, top)) end
		table.insert(gems, { id = id, game_id = gem.gameId, name = gem.name, type = gem.gemType, tags = gem.tagString or "", tag_ids = keys(gem.tags), tier = gem.Tier or 0,
			main = main.id, support = main.support or false, colour = main.color, weapon = gem.weaponRequirements,
			attributes = { str = gem.reqStr, dex = gem.reqDex, int = gem.reqInt }, families = array(main.gemFamily or {}),
			category = gem.gemFamily, lineage = main.isLineage or false, legacy = main.legacy or false, hidden = main.hidden or false,
			from_item = main.fromItem or false, from_tree = main.fromTree or false, effects = array(effects) })
	end
	table.sort(gems, function(a, b) return a.id < b.id end)
	pob.finish({ gems = array(gems) })
end)
if not ok then pob.finish({ error = "Path of Building could not list its gems: " .. tostring(problem):sub(1, 300) }) end
