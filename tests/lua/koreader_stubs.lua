local painted, shown, saved = {}, {}, {}
local function widget() return { extend = function(_, o) o.__index = o; o.new = function(c, i) return setmetatable(i, c) end; return o end } end
package.preload["ffi/blitbuffer"] = function() return { COLOR_DARK_GRAY = "gray" } end
package.preload["ui/widget/infomessage"] = function() return { new = function(_, o) table.insert(shown, o.text); return o end } end
package.preload["ui/size"] = function() return { line = { thick = 2 } } end
package.preload["ui/trapper"] = function() return { dismissableRunInSubprocess = function(_, task) return true, task() end } end
package.preload["ui/uimanager"] = function()
    return { show = function() end, close = function() end, forceRePaint = function() end, setDirty = function() end, nextTick = function(_, task) task() end }
end
package.preload["ui/widget/container/widgetcontainer"] = widget
package.preload["gettext"] = function() return function(text) return text end end
package.preload["libs/libkoreader-lfs"] = function()
    return {
        attributes = function(path, what)
            local kind = FILES[path] and "file" or (path == "/dict" and "directory" or nil)
            if what == "mode" then return kind end
            return kind and { size = #(FILES[path] or ""), modification = 7 } or nil
        end,
        dir = function() local names, at = { ".", "..", "claudius.books.txt", "claudius.terms.tsv" }, 0; return function() at = at + 1; return names[at] end end,
    }
end
io = { open = function(path) local text = FILES[path]; return text and { read = function() return text end, close = function() end } or nil end }
return painted, shown, saved
