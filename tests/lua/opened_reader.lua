function(plugin_class, hits, painted, saved, file)
    local positions = { p1 = 120, p2 = 900 }
    local document = {
        file = file,
        findAllText = function() if BROKEN then error("search broke") end return hits end,
        getCurrentPos = function() return READING_AT or 100 end,
        getVisiblePageCount = function() return 1 end,
        getPosFromXPointer = function(_, pointer) return positions[pointer] end,
        getScreenBoxesFromPositions = function() return { { x = 10, y = 20, w = 10, h = 8 } } end,
    }
    local view = { view_mode = "page", dialog = {}, registerViewModule = function(self, _, module) self.module = module end }
    local dictionary = { data_dir = "/dict", preferred_dictionaries = {}, updateSdcvDictNamesOptions = function() end }
    local ui = {
        rolling = {}, document = document, dimen = { h = 600 }, dictionary = dictionary,
        menu = { registerToMainMenu = function() end },
        doc_settings = { readSetting = function() return nil end, saveSetting = function(_, key, value) saved[key] = value end },
    }
    local plugin = plugin_class:new{ ui = ui, view = view }
    plugin:init()
    plugin:onReaderReady()
    local bb = { paintRect = function(_, x, y, w, h) table.insert(painted, { x = x, y = y, w = w, h = h }) end }
    return plugin, function() while #painted > 0 do table.remove(painted) end; view.module:paintTo(bb, 0, 0); return #painted end
end
