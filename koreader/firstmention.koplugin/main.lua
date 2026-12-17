local Blitbuffer = require("ffi/blitbuffer")
local InfoMessage = require("ui/widget/infomessage")
local Size = require("ui/size")
local Trapper = require("ui/trapper")
local UIManager = require("ui/uimanager")
local WidgetContainer = require("ui/widget/container/widgetcontainer")
local core = require("firstmention_core")
local lfs = require("libs/libkoreader-lfs")
local _ = require("gettext")

local SETTING = "firstmention"
local BOOKS_SUFFIX = "%.books%.txt$"
local TERMS_SUFFIX = ".terms.tsv"
local MAX_HITS = 5000
local MAX_PASSES = 8
local MATCH_ACROSS_TEXT_NODES = 0x0001

local FirstMention = WidgetContainer:extend{
    name = "firstmention",
    is_doc_only = true,
}

local function read_file(path)
    local file = io.open(path, "r")
    if not file then
        return nil
    end
    local text = file:read("*a")
    file:close()
    return text
end

local function files_under(folder, found)
    found = found or {}
    if lfs.attributes(folder, "mode") ~= "directory" then
        return found
    end
    for name in lfs.dir(folder) do
        if name ~= "." and name ~= ".." then
            local path = folder .. "/" .. name
            if lfs.attributes(path, "mode") == "directory" then
                files_under(path, found)
            else
                table.insert(found, path)
            end
        end
    end
    return found
end

function FirstMention:init()
    self.ui.menu:registerToMainMenu(self)
end

function FirstMention:bookTitle()
    local props = self.ui.doc_props or {}
    return props.title or props.display_title
end

function FirstMention:termsFileForThisBook()
    local dictionaries = self.ui.dictionary and self.ui.dictionary.data_dir
    for _, path in ipairs(files_under(dictionaries or "")) do
        if path:match(BOOKS_SUFFIX) and core.is_listed(self:bookTitle(), core.parse_titles(read_file(path))) then
            return (path:gsub(BOOKS_SUFFIX, TERMS_SUFFIX))
        end
    end
end

function FirstMention:signatureOf(path)
    local attributes = lfs.attributes(path) or {}
    return path .. ":" .. tostring(attributes.size) .. ":" .. tostring(attributes.modification)
end

function FirstMention:searchBook(pattern)
    return self.ui.document:findAllText(pattern, false, 0, MAX_HITS, true, MATCH_ACROSS_TEXT_NODES)
end

function FirstMention:findFirstMentions(entries)
    local notice = InfoMessage:new{ text = _("Finding first mentions… (tap to cancel)") }
    UIManager:show(notice)
    UIManager:forceRePaint()
    local completed, marks = Trapper:dismissableRunInSubprocess(function()
        return core.first_mentions(function(pattern) return self:searchBook(pattern) end, entries, MAX_HITS, MAX_PASSES)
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
    self.by_term = core.headwords_by_term(entries)
    local signature = self:signatureOf(terms_file)
    if force or self.settings.signature ~= signature or not self.settings.marks then
        local marks = self:findFirstMentions(entries)
        if marks then
            self:rememberMarks(signature, marks)
        end
    end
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
        UIManager:nextTick(function()
            self:refreshMarks(false)
            self:repaint()
        end)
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
        self:refreshMarks(false)
    end
    self:repaint()
end

function FirstMention:forgetLookups()
    self.settings.looked_up = {}
    self:save()
    self:repaint()
end

function FirstMention:rescan()
    self:refreshMarks(true)
    self:repaint()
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
                text = _("Search this book again"),
                callback = function() self:rescan() end,
            },
        },
    }
end

return FirstMention
