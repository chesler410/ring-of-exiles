-- Starts Path of Building 2 without a window. Shared by the other scripts here.
local home = os.getenv("ROE_HOME")
function dofile(name)
	if name == "_SimpleGraphic.def.lua" then name = home .. "/_SimpleGraphic.def.lua" end
	local f = assert(io.open(name, "rb")); local text = f:read("*a"); f:close()
	-- Path of Building's files can start with "#@". LuaJIT from October 2026 on no longer skips that line, so blank it.
	return assert(loadstring((text:gsub("^#[^\n]*", "")), "@" .. name))()
end
io.read = function() return nil end -- the wrapper waits for a key after an error
arg = arg or {}
package.path = "./lua/?.lua;./lua/?/init.lua;" .. package.path
package.cpath = "./?.dll;" .. package.cpath
-- Only text boxes and number formatting use this module. Off Windows it is usually missing, and Lua's own strings will do.
if not pcall(require, "lua-utf8") then package.preload["lua-utf8"] = function() return string end end

local function read(path)
	local f = assert(io.open(path, "rb")); local text = f:read("*a"); f:close(); return text
end
dofile(home .. "/HeadlessWrapper.lua")
local json = require("dkjson")
local function finish(result)
	local f = assert(io.open(os.getenv("ROE_OUT"), "wb")); f:write(json.encode(result)); f:close()
end
local function check()
	if __mainObject__.promptMsg then error(tostring(__mainObject__.promptMsg):gsub("%^%d", ""), 0) end
end
return { home = home, read = read, finish = finish, check = check, json = json }
