"""Runs one Lua script inside Path of Building's own lua51.dll. Usage: host.py <Path of Building folder> <script>"""
import ctypes
import os
import sys

folder, script = sys.argv[1], sys.argv[2]
os.chdir(folder)
os.add_dll_directory(folder)
os.environ["PATH"] = folder + ";" + os.environ["PATH"]
lua = ctypes.CDLL(os.path.join(folder, "lua51.dll"))
lua.luaL_newstate.restype = ctypes.c_void_p
lua.lua_tolstring.restype = ctypes.c_char_p
lua.luaL_openlibs.argtypes = [ctypes.c_void_p]
lua.luaL_loadfile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
lua.lua_pcall.argtypes = [ctypes.c_void_p] + [ctypes.c_int] * 3
lua.lua_tolstring.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
state = lua.luaL_newstate()
lua.luaL_openlibs(state)
if lua.luaL_loadfile(state, script.encode()) or lua.lua_pcall(state, 0, 0, 0):
    sys.exit((lua.lua_tolstring(state, -1, None) or b"unknown Lua error").decode(errors="replace"))
