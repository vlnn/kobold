local Blitbuffer = require("ffi/blitbuffer")
local DocSettings = require("docsettings")
local InfoMessage = require("ui/widget/infomessage")
local Size = require("ui/size")
local Trapper = require("ui/trapper")
local UIManager = require("ui/uimanager")
local WidgetContainer = require("ui/widget/container/widgetcontainer")
local core = require("firstmention_core")
local ffiUtil = require("ffi/util")
local lfs = require("libs/libkoreader-lfs")
local util = require("util")
local _ = require("gettext")

local SETTING = "firstmention"
local SHELF = "kobold"
local SOURCE = "source.txt"
local CONNECTED = "connected.txt"
local DISABLED = "dicts_disabled"
local MAX_HITS = 5000
local MAX_SEARCHES = 24
local MATCH_ACROSS_TEXT_NODES = 0x0001

local FirstMention = WidgetContainer:extend{
    name = "firstmention",
    is_doc_only = true,
}

local function read_file(path)
    local file = io.open(path, "rb")
    if not file then
        return nil
    end
    local text = file:read("*a")
    file:close()
    return text
end

local function write_file(path, text)
    local file = io.open(path, "wb")
    if file then
        file:write(text)
        file:close()
    end
end

local function is_folder(path)
    return lfs.attributes(path, "mode") == "directory"
end

local function names_in(folder)
    local names = {}
    if is_folder(folder) then
        for name in lfs.dir(folder) do
            if name ~= "." and name ~= ".." then
                table.insert(names, name)
            end
        end
    end
    table.sort(names)
    return names
end

local function shown_in(folder)
    local shown = {}
    for _, name in ipairs(names_in(folder)) do
        if not core.is_hidden(name) then
            table.insert(shown, name)
        end
    end
    return shown
end

function FirstMention:init()
    self.ui.menu:registerToMainMenu(self)
end

function FirstMention:carried()
    return DocSettings:getSidecarDir(self.ui.document.file, "doc") .. "/" .. SHELF
end

function FirstMention:stemOf(folder)
    for _, name in ipairs(shown_in(folder)) do
        local stem = name:match("^(.*)%.ifo$")
        if stem then
            return stem
        end
    end
end

function FirstMention:shelf()
    return self.ui.dictionary.data_dir .. "/" .. SHELF
end

function FirstMention:copyChanged(from, to)
    util.makePath(to)
    for _, name in ipairs(shown_in(from)) do
        if name ~= CONNECTED and core.differs(lfs.attributes(from .. "/" .. name), lfs.attributes(to .. "/" .. name)) then
            write_file(to .. "/" .. name, read_file(from .. "/" .. name))
        end
    end
    write_file(to .. "/" .. SOURCE, from)
end

function FirstMention:keepForItsBook(ifo, name)
    local disabled = G_reader_settings:readSetting(DISABLED) or {}
    if not disabled[ifo] then
        disabled[ifo] = true
        G_reader_settings:saveSetting(DISABLED, disabled)
    end
    local dictionary = self.ui.dictionary
    dictionary.preferred_dictionaries = dictionary.preferred_dictionaries or {}
    if name and not core.holds(dictionary.preferred_dictionaries, name) then
        table.insert(dictionary.preferred_dictionaries, 1, name)
    end
    dictionary:updateSdcvDictNamesOptions()
end

function FirstMention:forget(installed)
    local disabled = G_reader_settings:readSetting(DISABLED) or {}
    for _, name in ipairs(names_in(installed)) do
        disabled[installed .. "/" .. name] = nil
    end
    G_reader_settings:saveSetting(DISABLED, disabled)
    ffiUtil.purgeDir(installed)
end

function FirstMention:clearOrphans()
    for _, name in ipairs(names_in(self:shelf())) do
        local installed = self:shelf() .. "/" .. name
        local source = read_file(installed .. "/" .. SOURCE)
        if source and (core.is_hidden(name) or not is_folder(source)) then
            self:forget(installed)
        end
    end
end

function FirstMention:tellKobold()
    if not self.carried_from then
        return
    end
    local mark = self.carried_from .. "/" .. CONNECTED
    local status = self:status()
    if read_file(mark) ~= status then
        write_file(mark, status)
    end
end

function FirstMention:install()
    local carried = self:carried()
    local stem = self:stemOf(carried)
    if not (stem and self.ui.dictionary) then
        return nil
    end
    local installed = self:shelf() .. "/" .. stem
    self:copyChanged(carried, installed)
    self:keepForItsBook(installed .. "/" .. stem .. ".ifo", core.bookname(read_file(carried .. "/" .. stem .. ".ifo")))
    self.carried_from = carried
    return carried .. "/" .. stem .. ".terms.tsv"
end

function FirstMention:termsFileForThisBook()
    if self.ui.dictionary then
        self:clearOrphans()
    end
    return self:install()
end

function FirstMention:signatureOf(path)
    local attributes = lfs.attributes(path) or {}
    return path .. ":" .. tostring(attributes.size) .. ":" .. tostring(attributes.modification)
end

function FirstMention:searchBook(pattern)
    return self.ui.document:findAllText(pattern, false, 0, MAX_HITS, true, MATCH_ACROSS_TEXT_NODES)
end

function FirstMention:isAhead(top)
    return function(hit)
        local at = self.ui.document:getPosFromXPointer(hit.start)
        return at ~= nil and at >= top
    end
end

function FirstMention:findFirstMentions(entries)
    local notice = InfoMessage:new{ text = _("Finding the names ahead… (tap to cancel)") }
    UIManager:show(notice)
    UIManager:forceRePaint()
    local ahead = self:isAhead(self.ui.document:getCurrentPos())
    local completed, marks = Trapper:dismissableRunInSubprocess(function()
        return core.first_mentions(function(pattern) return self:searchBook(pattern) end, entries, MAX_HITS, MAX_SEARCHES, ahead)
    end, notice)
    UIManager:close(notice)
    return completed and marks or nil
end

function FirstMention:rememberMarks(signature, marks)
    self.settings.signature = signature
    self.settings.marks = marks
    self:save()
end

function FirstMention:refreshMarks(force)
    local terms_file = self:termsFileForThisBook()
    if not terms_file then
        self.by_term = {}
        return
    end
    local entries = core.parse_terms(read_file(terms_file))
    self.terms_read = terms_file:match("[^/]+$")
    self.names = core.headword_count(entries)
    self.by_term = core.headwords_by_term(entries)
    local signature = self:signatureOf(terms_file)
    if force or self.settings.signature ~= signature or not self.settings.marks then
        local marks = self:findFirstMentions(entries)
        if marks then
            self:rememberMarks(signature, marks)
        end
    end
end

function FirstMention:status()
    return core.report(self.names or 0, #(self.settings.marks or {}), self.problem, self.terms_read)
end

function FirstMention:refresh(force)
    local ok, problem = pcall(self.refreshMarks, self, force)
    self.problem = not ok and tostring(problem) or nil
    self:tellKobold()
    self:repaint()
end

function FirstMention:save()
    self.ui.doc_settings:saveSetting(SETTING, self.settings)
end

function FirstMention:repaint()
    UIManager:setDirty(self.view.dialog, "ui")
end

function FirstMention:onReaderReady()
    if not self.ui.rolling then
        return
    end
    self.settings = self.ui.doc_settings:readSetting(SETTING) or {}
    self.settings.looked_up = self.settings.looked_up or {}
    self.view:registerViewModule(SETTING, { paintTo = function(_, bb) self:paintMarks(bb) end })
    if not self.settings.disabled then
        UIManager:nextTick(function() self:refresh(false) end)
    end
end

function FirstMention:visibleSpan()
    local top = self.ui.document:getCurrentPos()
    local pages = self.view.view_mode == "page" and self.ui.document:getVisiblePageCount() or 1
    return top, top + pages * self.ui.dimen.h
end

function FirstMention:isOnScreen(mark, top, bottom)
    local starts_at = self.ui.document:getPosFromXPointer(mark.pos0)
    return starts_at ~= nil and starts_at >= top and starts_at <= bottom
end

function FirstMention:underline(bb, box)
    local dash = Size.line.thick * 2
    for _, piece in ipairs(core.dashes(box.x, box.w, dash)) do
        bb:paintRect(piece.x, box.y + box.h - 1, piece.w, Size.line.thick, Blitbuffer.COLOR_DARK_GRAY)
    end
end

function FirstMention:paintMarks(bb)
    if not self.settings or self.settings.disabled then
        return
    end
    local top, bottom = self:visibleSpan()
    for _, mark in ipairs(core.still_unexplained(self.settings.marks, self.settings.looked_up)) do
        if self:isOnScreen(mark, top, bottom) then
            for _, box in ipairs(self.ui.document:getScreenBoxesFromPositions(mark.pos0, mark.pos1, true) or {}) do
                if box.h ~= 0 then
                    self:underline(bb, box)
                end
            end
        end
    end
end

function FirstMention:onWordLookedUp(word)
    local headword = self.by_term and self.by_term[word]
    if headword and self.settings and not self.settings.looked_up[headword] then
        self.settings.looked_up[headword] = true
        self:save()
        self:repaint()
    end
end

function FirstMention:toggle()
    self.settings.disabled = not self.settings.disabled or nil
    self:save()
    if not self.settings.disabled then
        self:refresh(false)
    end
    self:repaint()
end

function FirstMention:forgetLookups()
    self.settings.looked_up = {}
    self:save()
    self:repaint()
end

function FirstMention:rescan()
    self:refresh(true)
end

function FirstMention:showStatus()
    UIManager:show(InfoMessage:new{ text = self:status() })
end

function FirstMention:addToMainMenu(menu_items)
    menu_items.firstmention = {
        text = _("First mentions"),
        sorting_hint = "more_tools",
        enabled_func = function() return self.settings ~= nil end,
        sub_item_table = {
            {
                text = _("Underline first mentions in this book"),
                checked_func = function() return self.settings ~= nil and not self.settings.disabled end,
                callback = function() self:toggle() end,
            },
            {
                text = _("Underline looked-up names again"),
                callback = function() self:forgetLookups() end,
            },
            {
                text = _("Search again from this page"),
                callback = function() self:rescan() end,
            },
            {
                text = _("Status"),
                callback = function() self:showStatus() end,
            },
        },
    }
end

return FirstMention
