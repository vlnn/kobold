local core = {}

-- raised when kobold must be able to tell an older plugin on the reader from this one
core.VERSION = 2

function core.trimmed(text)
    return (text:gsub("^%s+", ""):gsub("%s+$", ""))
end

function core.lines(text)
    local found = {}
    for line in (text or ""):gmatch("[^\r\n]+") do
        table.insert(found, line)
    end
    return found
end

function core.parse_terms(text)
    local entries = {}
    for _, line in ipairs(core.lines(text)) do
        local term, headword = line:match("^([^\t]+)\t([^\t]+)$")
        if term then
            table.insert(entries, { term = term, headword = headword })
        end
    end
    return entries
end

function core.is_hidden(name)
    return name:sub(1, 1) == "."
end

function core.bookname(ifo_text)
    return (ifo_text or ""):match("\nbookname=(.-)\r?\n")
end

function core.differs(source, target)
    return target == nil or source.size ~= target.size or source.modification > target.modification
end

function core.holds(list, wanted)
    for _, each in ipairs(list) do
        if each == wanted then
            return true
        end
    end
    return false
end

function core.headwords_by_term(entries)
    local by_term = {}
    for _, entry in ipairs(entries) do
        by_term[entry.term] = entry.headword
    end
    return by_term
end

function core.escaped(term)
    return (term:gsub("[%^%$%.%*%+%?%(%)%[%]%{%}%|\\]", "\\%0"))
end

function core.longest_first(terms)
    local ordered = {}
    for _, term in ipairs(terms) do
        table.insert(ordered, term)
    end
    table.sort(ordered, function(one, other)
        if #one ~= #other then
            return #one > #other
        end
        return one < other
    end)
    return ordered
end

function core.pattern(terms)
    local alternatives = {}
    for _, term in ipairs(core.longest_first(terms)) do
        table.insert(alternatives, core.escaped(term))
    end
    return table.concat(alternatives, "|")
end

function core.bare(text)
    local quoted = (text or ""):gsub("\226\128[\147\148\152\153\156\157\166]", "")
    local angled = quoted:gsub("\194[\171\187]", "")
    return (angled:gsub("[%p%s]", ""))
end

function core.without_possessive(suffix)
    local plain = (suffix or ""):gsub("^'s", "")
    return (plain:gsub("^\226\128\153s", ""))
end

function core.is_whole_word(hit)
    return core.bare(hit.matched_word_prefix) == "" and core.bare(core.without_possessive(hit.matched_word_suffix)) == ""
end

function core.terms_left(entries, marked)
    local terms = {}
    for _, entry in ipairs(entries) do
        if not marked[entry.headword] then
            table.insert(terms, entry.term)
        end
    end
    return terms
end

function core.unmarked(terms, by_term, marked)
    local left = {}
    for _, term in ipairs(terms) do
        if not marked[by_term[term]] then
            table.insert(left, term)
        end
    end
    return left
end

function core.halves(terms)
    local first, second = {}, {}
    for index, term in ipairs(terms) do
        table.insert(index <= #terms / 2 and first or second, term)
    end
    return first, second
end

function core.collect(hits, by_term, marked, marks, counts)
    for _, hit in ipairs(hits) do
        local headword = by_term[hit.matched_text]
        if headword and not marked[headword] and core.is_whole_word(hit) and counts(hit) then
            marked[headword] = true
            table.insert(marks, { headword = headword, pos0 = hit.start, pos1 = hit["end"] })
        end
    end
end

function core.narrower(terms, left)
    if #left > 1 then
        return { core.halves(left) }
    end
    return (#left == 1 and #terms > 1) and { left } or {}
end

function core.everything()
    return true
end

function core.first_mentions(search, entries, max_hits, max_searches, counts)
    local by_term = core.headwords_by_term(entries)
    local marks, marked, searches = {}, {}, 0
    local queue = { core.terms_left(entries, marked) }
    while #queue > 0 and searches < max_searches do
        local terms = core.unmarked(table.remove(queue, 1), by_term, marked)
        if #terms > 0 then
            searches = searches + 1
            local hits = search(core.pattern(terms)) or {}
            core.collect(hits, by_term, marked, marks, counts or core.everything)
            if #hits >= max_hits then
                for _, group in ipairs(core.narrower(terms, core.unmarked(terms, by_term, marked))) do
                    table.insert(queue, group)
                end
            end
        end
    end
    return marks
end

function core.headword_count(entries)
    local seen, count = {}, 0
    for _, entry in ipairs(entries) do
        if not seen[entry.headword] then
            seen[entry.headword] = true
            count = count + 1
        end
    end
    return count
end

function core.report(names, marked, problem, terms)
    local lines = { "connected", "plugin " .. core.VERSION, "names " .. names, "marked " .. marked }
    if terms then
        table.insert(lines, "terms " .. terms)
    end
    if problem then
        table.insert(lines, "problem " .. (problem:gsub("%s+", " ")))
    end
    return table.concat(lines, "\n") .. "\n"
end

function core.still_unexplained(marks, looked_up)
    local unexplained = {}
    for _, mark in ipairs(marks or {}) do
        if not looked_up[mark.headword] then
            table.insert(unexplained, mark)
        end
    end
    return unexplained
end

function core.dashes(x, width, dash)
    local starts = {}
    local at = x
    while at < x + width do
        table.insert(starts, { x = at, w = math.min(dash, x + width - at) })
        at = at + 2 * dash
    end
    return starts
end

return core
