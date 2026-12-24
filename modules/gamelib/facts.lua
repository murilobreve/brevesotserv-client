-- A fact of a window: a small icon and its number, the words in the tooltip
-- (the owner, 2026-12-22: "as descricoes tem que ser bem concisas ou
-- inexistentes ... a interface tem que falar por si so"). One icon for one
-- meaning in every window; a new meaning is an icon of tools/ui-facts.
--
--   Facts.fill(panel, {
--       { 'kills', '50', tip = 'Mate 50' },
--       { 'points', '+5' },
--   }, { center = true })
--
-- The panel is any widget with room; its MythosFact children are kept and
-- updated in place. A false entry is skipped, so `cond and {...}` works.
-- Inside a button pass `phantom = true`: the click is the button's, and so
-- is the tooltip.

Facts = {}

local UI = '/images/ui/facts/'
Facts.ICONS = {
    exp = '/images/icons/icon_experience',
    points = '/images/mythos/currency/hunt_points16',
    charms = '/game_cyclopedia/images/icon_charms',
    gold = '/images/game/cyclopedia/icons/icon-goldcoin',
    rarity = '/images/mythos/currency/rarity_xp16',
}
for _, name in ipairs({ 'kills', 'time', 'box', 'level', 'risk', 'lock', 'done', 'relic', 'boss', 'online', 'party', 'health', 'loot', 'star' }) do
    Facts.ICONS[name] = UI .. name
end

-- (an icon is drawn at its own size, never stretched)
local SIZE = { exp = 9, points = 16, rarity = 16, charms = 12, gold = 9 }
local ICON = 18 -- the icon's room and the gap to its number
local GAP = 12

function Facts.icon(name)
    return Facts.ICONS[name] or name
end

---The side an icon is drawn at (its own size: never stretched).
function Facts.size(name)
    return SIZE[name] or 13
end

---Sets one fact; returns its width.
function Facts.set(widget, entry, phantom)
    local text = entry[2] ~= nil and tostring(entry[2]) or ''
    widget.icon:setImageSource(Facts.icon(entry[1]))
    local size = entry.size or SIZE[entry[1]] or 13
    widget.icon:setSize(tosize(size .. ' ' .. size))
    widget.icon:setOpacity(entry.off and 0.35 or 1)
    widget.value:setText(text)
    widget.value:setColor(entry.color or (entry.off and '#707070' or '#c0c0c0'))
    widget:setTooltip(entry.tip or '')
    widget:setPhantom(phantom or not entry.tip)
    local width = ICON + (text ~= '' and 2 + widget.value:getTextSize().width or -2)
    widget:setWidth(width)
    return width
end

---One fact of a list's row: a MythosRowFact, one widget and not three.
function Facts.put(widget, icon, text, color, tip)
    widget:setIcon(Facts.icon(icon))
    widget:setText(tostring(text))
    if color then
        widget:setColor(color)
    end
    if tip then
        widget:setTooltip(tip)
    end
end

---Fills `panel` with the facts of `list`, side by side; returns their width.
function Facts.fill(panel, list, options)
    options = options or {}
    local gap = options.gap or GAP
    local shown = {}
    for i = 1, table.maxn(list) do
        if list[i] then
            shown[#shown + 1] = list[i]
        end
    end
    local kept = panel:getChildren()
    for i = #shown + 1, #kept do
        kept[i]:destroy()
    end
    local total, widgets = 0, {}
    for i, entry in ipairs(shown) do
        local widget = kept[i] or g_ui.createWidget('MythosFact', panel)
        widgets[i] = widget
        total = total + Facts.set(widget, entry, options.phantom) + (i > 1 and gap or 0)
    end
    local left = 0
    if options.center then
        left = math.max(0, math.floor((panel:getWidth() - panel:getPaddingLeft() - panel:getPaddingRight() - total) / 2))
    elseif options.right then
        left = math.max(0, panel:getWidth() - panel:getPaddingLeft() - panel:getPaddingRight() - total)
    end
    for _, widget in ipairs(widgets) do
        widget:setMarginLeft(left)
        left = left + widget:getWidth() + gap
    end
    return total
end
