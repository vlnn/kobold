local painted, shown, saved = {}, {}, {}
CLOCK = 100
SETTINGS = {}

local function widget() return { extend = function(_, o) o.__index = o; o.new = function(c, i) return setmetatable(i, c) end; return o end } end

local function is_folder(path)
    for known in pairs(FILES) do
        if known:sub(1, #path + 1) == path .. "/" then return true end
    end
    return false
end

local function attributes(path, what)
    local found
    if FILES[path] then
        found = { mode = "file", size = #FILES[path], modification = MTIMES[path] or 0 }
    elseif is_folder(path) then
        found = { mode = "directory" }
    end
    if what then return found and found[what] end
    return found
end

local function children(folder)
    local names, seen = { ".", ".." }, {}
    for known in pairs(FILES) do
        local name = known:sub(1, #folder + 1) == folder .. "/" and known:sub(#folder + 2):match("^[^/]+")
        if name and not seen[name] then
            seen[name] = true
            table.insert(names, name)
        end
    end
    local at = 0
    return function() at = at + 1; return names[at] end
end

local function reader(path)
    local text = FILES[path]
    return text and { read = function() return text end, close = function() end } or nil
end

local function writer(path)
    return {
        write = function(_, text) FILES[path] = text; CLOCK = CLOCK + 1; MTIMES[path] = CLOCK; WRITES = WRITES + 1 end,
        close = function() end,
    }
end

package.preload["ffi/blitbuffer"] = function() return { COLOR_DARK_GRAY = "gray" } end
package.preload["docsettings"] = function() return { getSidecarDir = function(_, file) return (file:gsub("%.[^.]*$", "")) .. ".sdr" end } end
package.preload["ui/widget/infomessage"] = function() return { new = function(_, o) table.insert(shown, o.text); return o end } end
package.preload["ui/size"] = function() return { line = { thick = 2 } } end
package.preload["ui/trapper"] = function() return { dismissableRunInSubprocess = function(_, task) return true, task() end } end
package.preload["ui/uimanager"] = function()
    local nothing = function() end
    return { show = nothing, close = nothing, forceRePaint = nothing, setDirty = nothing, nextTick = function(_, task) task() end }
end
package.preload["ui/widget/container/widgetcontainer"] = widget
package.preload["gettext"] = function() return function(text) return text end end
package.preload["util"] = function() return { makePath = function() end } end
package.preload["ffi/util"] = function()
    return { purgeDir = function(folder)
        for known in pairs(FILES) do
            if known:sub(1, #folder + 1) == folder .. "/" then FILES[known] = nil end
        end
    end }
end
package.preload["libs/libkoreader-lfs"] = function() return { attributes = attributes, dir = children } end
io = { open = function(path, mode) if mode == "wb" then return writer(path) end; return reader(path) end }
G_reader_settings = {
    readSetting = function(_, key) return SETTINGS[key] end,
    saveSetting = function(_, key, value) SETTINGS[key] = value end,
}
return painted, shown, saved
