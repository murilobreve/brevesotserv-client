-- Unique items: the look of each (the server's scripts/rarity/00_unique_config.lua).
-- WRITTEN BY the server repository's tools/unique_items.lua: change the list there
-- and run it again, never this file. game_shaders registers one shader per entry,
-- "Unique - <key>" (and "... - Doll"), from shaders/fragment/unique_item.frag:
-- `style` is its STYLE (1 ember, 2 void, 3 prism, 4 blood, 5 spectre, 6 venom,
-- 7 glitch, 8 storm), the colours its TONE_LOW, TONE_MID, TONE_HIGH and ACCENT.
UniqueItems = {
    list = {
        { key = 'brasa_viva', name = 'Brasa Viva', base = 3280, style = 1, low = { 0.102, 0.031, 0.031 }, mid = { 0.420, 0.122, 0.078 }, high = { 0.949, 0.620, 0.298 }, accent = { 1.000, 0.420, 0.078 } },
        { key = 'quebra_muralha', name = 'Quebra-Muralha', base = 3281, style = 8, low = { 0.039, 0.059, 0.122 }, mid = { 0.200, 0.282, 0.478 }, high = { 0.702, 0.839, 1.000 }, accent = { 0.451, 0.722, 1.000 } },
        { key = 'pele_do_rei_ferido', name = 'Pele do Rei Ferido', base = 34157, style = 4, low = { 0.122, 0.000, 0.020 }, mid = { 0.549, 0.031, 0.059 }, high = { 0.980, 0.420, 0.361 }, accent = { 1.000, 0.102, 0.122 } },
        { key = 'baluarte_do_cerco', name = 'Baluarte do Cerco', base = 3414, style = 2, low = { 0.071, 0.031, 0.161 }, mid = { 0.361, 0.161, 0.620 }, high = { 0.820, 0.702, 1.000 }, accent = { 0.722, 0.400, 1.000 } },
        { key = 'grevas_do_passo_final', name = 'Grevas do Passo Final', base = 3364, style = 5, low = { 0.200, 0.149, 0.039 }, mid = { 0.702, 0.549, 0.200 }, high = { 1.000, 0.949, 0.780 }, accent = { 1.000, 0.851, 0.400 } },
        { key = 'arco_do_eco', name = 'Arco do Eco', base = 8027, style = 7, low = { 0.059, 0.039, 0.122 }, mid = { 0.800, 0.122, 0.561 }, high = { 0.549, 1.000, 0.949 }, accent = { 1.000, 0.200, 0.722 } },
        { key = 'fenda_do_predador', name = 'Fenda do Predador', base = 22866, style = 2, low = { 0.012, 0.078, 0.102 }, mid = { 0.059, 0.361, 0.400 }, high = { 0.651, 1.000, 0.949 }, accent = { 0.200, 1.000, 0.851 } },
        { key = 'elmo_do_vigia', name = 'Elmo do Vigia', base = 34156, style = 3, low = { 0.102, 0.078, 0.031 }, mid = { 0.651, 0.522, 0.239 }, high = { 1.000, 0.969, 0.878 }, accent = { 1.000, 0.902, 0.600 } },
        { key = 'botas_do_vento_errante', name = 'Botas do Vento Errante', base = 4033, style = 5, low = { 0.039, 0.161, 0.200 }, mid = { 0.302, 0.659, 0.722 }, high = { 0.859, 1.000, 0.980 }, accent = { 0.451, 1.000, 0.922 } },
        { key = 'pavio_curto', name = 'Pavio Curto', base = 3071, style = 1, low = { 0.122, 0.039, 0.000 }, mid = { 0.600, 0.180, 0.000 }, high = { 1.000, 0.851, 0.549 }, accent = { 1.000, 0.722, 0.122 } },
        { key = 'quinta_tempestade', name = 'Quinta Tempestade', base = 16096, style = 8, low = { 0.059, 0.031, 0.141 }, mid = { 0.290, 0.180, 0.600 }, high = { 0.851, 0.780, 1.000 }, accent = { 0.651, 0.502, 1.000 } },
        { key = 'manto_da_chama_fria', name = 'Manto da Chama Fria', base = 826, style = 5, low = { 0.020, 0.141, 0.078 }, mid = { 0.180, 0.600, 0.451 }, high = { 0.820, 1.000, 0.902 }, accent = { 0.302, 1.000, 0.722 } },
        { key = 'livro_dos_ecos', name = 'Livro dos Ecos', base = 8074, style = 7, low = { 0.031, 0.059, 0.122 }, mid = { 0.122, 0.400, 0.800 }, high = { 0.949, 1.000, 0.549 }, accent = { 0.200, 0.839, 1.000 } },
        { key = 'geada_lenta', name = 'Geada Lenta', base = 3067, style = 3, low = { 0.039, 0.102, 0.180 }, mid = { 0.361, 0.600, 0.800 }, high = { 0.949, 0.980, 1.000 }, accent = { 0.749, 0.902, 1.000 } },
        { key = 'raiz_podre', name = 'Raiz Podre', base = 16117, style = 6, low = { 0.039, 0.102, 0.031 }, mid = { 0.220, 0.459, 0.122 }, high = { 0.741, 0.949, 0.302 }, accent = { 0.620, 1.000, 0.122 } },
        { key = 'casca_do_bosque_antigo', name = 'Casca do Bosque Antigo', base = 8041, style = 1, low = { 0.059, 0.078, 0.031 }, mid = { 0.239, 0.302, 0.122 }, high = { 0.780, 0.851, 0.549 }, accent = { 0.549, 1.000, 0.302 } },
        { key = 'passos_do_inverno', name = 'Passos do Inverno', base = 819, style = 8, low = { 0.051, 0.102, 0.149 }, mid = { 0.361, 0.549, 0.702 }, high = { 0.949, 0.984, 1.000 }, accent = { 0.851, 0.949, 1.000 } },
        { key = 'punhos_da_bigorna', name = 'Punhos da Bigorna', base = 17828, style = 1, low = { 0.078, 0.063, 0.051 }, mid = { 0.349, 0.251, 0.200 }, high = { 1.000, 0.722, 0.400 }, accent = { 1.000, 0.549, 0.102 } },
        { key = 'garras_do_sereno', name = 'Garras do Sereno', base = 50162, style = 2, low = { 0.031, 0.051, 0.141 }, mid = { 0.122, 0.239, 0.549 }, high = { 1.000, 0.949, 0.702 }, accent = { 1.000, 0.851, 0.302 } },
        { key = 'kamas_do_fim', name = 'Kamas do Fim', base = 50159, style = 4, low = { 0.078, 0.000, 0.012 }, mid = { 0.400, 0.020, 0.059 }, high = { 0.902, 0.349, 0.302 }, accent = { 1.000, 0.200, 0.251 } },
        { key = 'veste_das_almas_silenciosas', name = 'Veste das Almas Silenciosas', base = 50254, style = 5, low = { 0.102, 0.078, 0.200 }, mid = { 0.478, 0.400, 0.722 }, high = { 0.949, 0.922, 1.000 }, accent = { 0.780, 0.651, 1.000 } },
        { key = 'anel_do_firmamento_partido', name = 'Anel do Firmamento Partido', base = 3006, style = 8, low = { 0.020, 0.039, 0.122 }, mid = { 0.122, 0.251, 0.600 }, high = { 0.749, 0.878, 1.000 }, accent = { 0.302, 0.600, 1.000 } },
        { key = 'amuleto_dos_ossos', name = 'Amuleto dos Ossos', base = 3019, style = 4, low = { 0.102, 0.078, 0.063 }, mid = { 0.478, 0.180, 0.122 }, high = { 0.949, 0.902, 0.820 }, accent = { 0.902, 0.200, 0.149 } },
        { key = 'anel_da_borboleta', name = 'Anel da Borboleta', base = 25698, style = 3, low = { 0.122, 0.039, 0.141 }, mid = { 0.702, 0.302, 0.800 }, high = { 1.000, 0.941, 0.980 }, accent = { 1.000, 0.600, 0.902 } },
    },
}

local byKey = {}
for _, look in ipairs(UniqueItems.list) do
    byKey[look.key] = look
end

-- the look of the unique `key`, nil for one this client does not know
function UniqueItems.look(key)
    return byKey[key]
end

-- its shader's name; `doll`: the piece worn on a paper doll figure
function UniqueItems.shader(key, doll)
    return 'Unique - ' .. key .. (doll and ' - Doll' or '')
end
