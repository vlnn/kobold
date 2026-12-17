local core = {}

local POSSESSIVES = { ["'s"] = true, ["\226\128\153s"] = true }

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

function core.plain_title(title)
    return core.trimmed((title or ""):lower():gsub("[%s%p]+", " "))
end

function core.parse_titles(text)
    local titles = {}
    for _, line in ipairs(core.lines(text)) do
        titles[core.plain_title(line)] = true
    end
    return titles
end

function core.is_listed(title, titles)
    local plain = core.plain_title(title)
    return plain ~= "" and titles[plain] == true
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

function core.is_whole_word(hit)
    local suffix = hit.matched_word_suffix
    return hit.matched_word_prefix == nil and (suffix == nil or POSSESSIVES[suffix] == true)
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

function core.collect(hits, by_term, marked, marks)
    local added = 0
    for _, hit in ipairs(hits) do
        local headword = by_term[hit.matched_text]
        if headword and not marked[headword] and core.is_whole_word(hit) then
            marked[headword] = true
            table.insert(marks, { headword = headword, pos0 = hit.start, pos1 = hit["end"] })
            added = added + 1
        end
    end
    return added
end

function core.first_mentions(search, entries, max_hits, max_passes)
    local by_term = core.headwords_by_term(entries)
    local marks, marked = {}, {}
    for _ = 1, max_passes do
        local terms = core.terms_left(entries, marked)
        if #terms == 0 then
            break
        end
        local hits = search(core.pattern(terms)) or {}
        local added = core.collect(hits, by_term, marked, marks)
        if added == 0 or #hits < max_hits then
            break
        end
    end
    return marks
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
