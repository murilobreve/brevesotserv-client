-- What a car can wear: the numbers are the server's (scripts/lib/car_workshop.lua,
-- which has the prices), their colours and names are here. g_carSkins
-- (src/client/carskins.cpp) puts each car together from data/cars/<file>.png, so
-- everybody's car is drawn with this whether its workshop was ever opened or not.
--   mount colours of the outfit: head = paint, body = sticker, legs = wheels +
--   16 x neon, feet = roof (1 open); 0 is "as it left the factory"
-- A number once sold keeps its look: add new ones after the last.
Cars = {}

local SILVER = 15 -- the factory's rims, not for sale

-- the colour of a plain paint in the middle, black under it, its shine over it
local function plain(hex, shine)
    local colour = {}
    for i = 1, 3 do
        colour[i] = tonumber(hex:sub(i * 2 - 1, i * 2), 16)
    end
    shine = shine or .38 + .5 * (.3 * colour[1] + .59 * colour[2] + .11 * colour[3]) / 255
    local stops = {}
    for i = 0, 10 do
        local at, stop = i / 10, ''
        for c = 1, 3 do
            local value
            if at <= .5 then
                value = colour[c] * math.min(1, at / .5)
            else
                value = colour[c] + (255 - colour[c]) * math.min(1, (at - .5) / .4) ^ 1.25 * shine
            end
            stop = stop .. string.format('%02x', math.floor(math.min(255, value) + .5))
        end
        stops[i + 1] = stop
    end
    return stops
end

local GOLD = { '1a0e02', '55340a', 'a86f14', 'd99a1c', 'ffcf4a', 'fff0a8', 'ffffff' }
local CHROME = { '0a0c10', '39414d', '8c98a6', 'c9d2db', '7d8896', 'e8eef4', 'ffffff' }
local BRONZE = { '180a02', '43200a', '7c4318', 'b06a2c', 'd8944c', 'f4c890', 'fff0d8' }

-- { portuguese, english, colour } or its own stops from the darkest to the lightest
Cars.paints = {
    { 'Branco', 'White', 'dfe3e8' },
    { 'Prata', 'Silver', 'aab2bd' },
    { 'Cinza', 'Grey', '5c636e' },
    { 'Preto', 'Black', '22232a' },
    { 'Vermelho', 'Red', 'c8161c' },
    { 'Vinho', 'Wine', '7c1424' },
    { 'Marrom', 'Brown', '6b4226' },
    { 'Laranja', 'Orange', 'f0700c' },
    { 'Amarelo', 'Yellow', 'f0b400' },
    { 'Areia', 'Sand', 'd8c49a' },
    { 'Limão', 'Lime', 'a8d400' },
    { 'Verde', 'Green', '3f9a3a' },
    { 'Verde água', 'Sea green', '4fb0a0' },
    { 'Azul claro', 'Light blue', '5b9bd5' },
    { 'Azul', 'Blue', '1f49c4' },
    { 'Azul marinho', 'Navy', '1b2c6e' },
    { 'Roxo', 'Purple', '6a24b0' },
    { 'Rosa', 'Pink', 'e8559a' },
    { 'Preto fosco', 'Matte black', { '08080a', '16171a', '26282c', '34363b', '43464c', '54585f', '666a72' } },
    { 'Verde militar', 'Military green', { '0a0c06', '1a1e10', '2c331b', '3d4726', '4a552f', '59653a', '6b784a' } },
    { 'Pérola', 'Pearl', { '26243c', '5d5a86', 'a9a4cc', 'd9d4ee', 'f6e9f4', 'ffffff', 'ffffff' } },
    { 'Bronze', 'Bronze', BRONZE },
    { 'Gelo', 'Ice', { '0a1c2c', '1f4a68', '4a88ac', '8cc4dc', 'c8ecf6', 'f4fdff', 'ffffff' } },
    { 'Esmeralda', 'Emerald', { '011a10', '04402a', '08784a', '12ac68', '4ce09c', 'c0ffe0', 'ffffff' } },
    { 'Rubi', 'Ruby', { '1a0006', '4a0014', '8c0428', 'd01040', 'ff4c74', 'ffc0d0', 'ffffff' } },
    { 'Cromado', 'Chrome', CHROME },
    { 'Ouro', 'Gold', GOLD },
    { 'Camaleão', 'Chameleon', { '0b0420', '2a1168', '4a2fb4', '3b6fe0', '27c8c4', 'a8f6e0', 'ffffff' } },
    { 'Lava', 'Lava', { '0c0000', '3c0400', '931200', 'e04400', 'ff9410', 'ffe060', 'fff8d0' } },
    { 'Galáxia', 'Galaxy', { '05030d', '170b38', '33197a', '7a34c8', 'e060d8', 'ffc0f0', 'ffffff' } },
}

-- the drawings, in the order of the pictures of data/cars
Cars.stickers = {
    { 'Faixas', 'Stripes' },
    { 'Faixa lateral', 'Side stripe' },
    { 'Saia', 'Two tone' },
    { 'Xadrez', 'Chequered' },
    { 'Número 7', 'Number 7' },
    { 'Chamas', 'Flames' },
    { 'Tribal', 'Tribal' },
    { 'Raio', 'Lightning' },
    { 'Camuflado', 'Camouflage' },
    { 'Rachaduras', 'Cracks' },
    { 'Estrela', 'Star' },
    { 'Respingos', 'Splashes' },
}

Cars.stickerColours = { 'dfe3e8', '22232a', 'c8161c', 'f0700c', 'f0b400', 'a8d400', '3f9a3a', '4fb0a0', '5b9bd5', '1f49c4', '7a30c8', 'e8559a', 'aab2bd', 'd9a520' }

-- the rims, and the white band of an old tyre
Cars.wheels = {
    { 'Pretas', 'Black', '24262c' },
    { 'Brancas', 'White', 'e4e8ec' },
    { 'Grafite', 'Graphite', '5c636e' },
    { 'Vermelhas', 'Red', 'c8161c' },
    { 'Amarelas', 'Yellow', 'f0b400' },
    { 'Azuis', 'Blue', '1f55d4' },
    { 'Verdes', 'Green', '4aa83a' },
    { 'Rosa', 'Pink', 'e8559a' },
    { 'Douradas', 'Gold', GOLD },
    { 'Cromadas', 'Chrome', CHROME },
    { 'Bronze', 'Bronze', BRONZE },
    { 'Violeta', 'Violet', { '10022c', '34108c', '6a30e0', '9c5cff', 'd0a8ff', 'f4e8ff', 'ffffff' } },
    { 'Faixa branca', 'White band', CHROME, 'ffffff' },
    { 'Retrô', 'Retro', 'c8161c', 'ffffff' },
}

Cars.neons = {
    { 'Branco', 'White', 'f4f8ff' },
    { 'Vermelho', 'Red', 'ff2020' },
    { 'Laranja', 'Orange', 'ff7a10' },
    { 'Amarelo', 'Yellow', 'ffd820' },
    { 'Limão', 'Lime', 'b8ff20' },
    { 'Verde', 'Green', '20ff50' },
    { 'Verde água', 'Sea green', '20ffc0' },
    { 'Ciano', 'Cyan', '20e0ff' },
    { 'Azul', 'Blue', '2060ff' },
    { 'Violeta', 'Violet', '6a40ff' },
    { 'Roxo', 'Purple', 'a030ff' },
    { 'Magenta', 'Magenta', 'ff30e0' },
    { 'Rosa', 'Pink', 'ff70b0' },
    { 'Dourado', 'Gold', 'ffb040' },
}

-- by the mount's client id: its number in the server's data/XML/mounts.xml, its name, its picture and its factory look (paint,
-- sticker as the outfit has it). `roof`: where who sits on it goes, from his
-- place in the seat, x and y for north, east, south and west
Cars.models = {
    [2900] = { mount = 237, name = 'Fusca', file = 'fusca', paint = 14 },
    [2901] = { mount = 238, name = 'Uno', file = 'uno', paint = 1 },
    [2902] = { mount = 239, name = 'Gol bolinha', file = 'gol', paint = 5 },
    [2909] = { mount = 246, name = 'Brasília', file = 'brasilia', paint = 9 },
    [2910] = { mount = 247, name = 'Kwid', file = 'kwid', paint = 12 },
    [2911] = { mount = 248, name = 'Kombi', file = 'kombi', paint = 13 },
    [2912] = { mount = 249, name = 'Opala', file = 'opala', paint = 6, sticker = 2 + 0 * 14 + 1 },
    [2913] = { mount = 250, name = 'M3', file = 'm3', paint = 2, sticker = 2 + 6 * 14 + 9 },
    [2914] = { mount = 251, name = 'Supra', file = 'supra', paint = 8 },
    [2915] = { mount = 252, name = 'Skyline', file = 'skyline', paint = 15 },
    [2916] = { mount = 253, name = '911', file = '911', paint = 4 },
    [2917] = { mount = 254, name = 'Lambo', file = 'lambo', paint = 11 },
    [2918] = { mount = 255, name = 'F40', file = 'f40', paint = 5 },
}

local function stopsOf(look)
    return type(look) == 'table' and look or plain(look)
end

Cars.stops = stopsOf -- (tools/cars/chips.py paints the window's little pictures with it)

-- a paint on which black shows better than white
function Cars.isLight(paint)
    local look = Cars.paints[paint][3]
    local middle = type(look) == 'table' and look[math.ceil(#look / 2)] or look
    return .3 * tonumber(middle:sub(1, 2), 16) + .59 * tonumber(middle:sub(3, 4), 16) + .11 * tonumber(middle:sub(5, 6), 16) > 165
end

function Cars.clientOf(mount)
    for client, car in pairs(Cars.models) do
        if car.mount == mount then
            return client
        end
    end
    return nil
end

-- tells the client's dresser all of it
function Cars.load()
    if not g_carSkins then
        return false -- a client from before the cars
    end
    g_carSkins.clear()
    for id, paint in ipairs(Cars.paints) do
        g_carSkins.setPaint(id, stopsOf(paint[3]))
    end
    for index, colour in ipairs(Cars.stickerColours) do
        g_carSkins.setStickerColour(index - 1, plain(colour))
    end
    for id, wheels in ipairs(Cars.wheels) do
        g_carSkins.setWheels(id, stopsOf(wheels[3]), wheels[4] or '')
    end
    g_carSkins.setWheels(SILVER, plain('b9c0c9'), '')
    for id, neon in ipairs(Cars.neons) do
        g_carSkins.setNeon(id, neon[3])
    end
    for mount, car in pairs(Cars.models) do
        g_carSkins.setCar(mount, '/cars/' .. car.file .. '.png', car.paint, car.sticker or 1, SILVER, 0)
        if car.roof then
            g_carSkins.setRoofSeat(mount, car.roof)
        end
    end
    return true
end

-- the sticker's number: 0 the factory's, 1 none, else a drawing (1 to 12) in a
-- colour (0 to 13)
function Cars.sticker(drawing, colour)
    return 2 + (drawing - 1) * #Cars.stickerColours + colour
end

function Cars.stickerParts(number)
    if number < 2 then
        return 0, 0
    end
    return math.floor((number - 2) / #Cars.stickerColours) + 1, (number - 2) % #Cars.stickerColours
end

-- an outfit in that car, in that look
function Cars.wear(outfit, mount, style)
    outfit.mount = mount
    outfit.mountHead = style.paint
    outfit.mountBody = style.sticker
    outfit.mountLegs = style.wheels + 16 * style.neon
    outfit.mountFeet = style.open
    return outfit
end
